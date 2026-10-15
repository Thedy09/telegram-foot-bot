#!/usr/bin/env python3
"""
Génère des posts de promo optimisés via OpenRouter (API gratuite, compatible OpenAI).

Chaque post généré contient OBLIGATOIREMENT :
  - le lien d'inscription
  - le lien de téléchargement direct de l'application mobile
  - le code promo

La clé API est lue depuis la variable d'environnement OPENROUTER_API_KEY.
Crée ta clé gratuite sur https://openrouter.ai/keys
"""

import os
import re
import time
import json
import base64
import logging
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:  # pragma: no cover
    pass

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

log = logging.getLogger("foot-bot.generator")

BASE_DIR = Path(__file__).resolve().parent
CONFIG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))


def _promo_tokens(source: str = "telegram", campaign: str = "ai") -> dict:
    if affiliate_links is not None:
        return affiliate_links.format_tokens(source=source, campaign=campaign)
    return {
        "registration_link": CONFIG["registration_link"],
        "registration_link_secondary": CONFIG.get("registration_link", ""),
        "link_1xbet": CONFIG["registration_link"],
        "link_betwinner": (CONFIG.get("partners") or {}).get("betwinner", {}).get(
            "registration_link", CONFIG.get("registration_link", "")
        ),
        "app_download_link": CONFIG["app_download_link"],
        "promo_code": CONFIG["promo_code"],
        "landing_url": CONFIG.get("telegram_channel_url", ""),
        "primary_partner": "1xbet",
        "telegram_channel_url": CONFIG.get("telegram_channel_url", ""),
        "cta_line_1": f"1xBet : {CONFIG['registration_link']}",
        "cta_line_2": (
            f"BetWinner : "
            f"{(CONFIG.get('partners') or {}).get('betwinner', {}).get('registration_link', '')}"
        ),
    }

# Calendrier officiel des matchs (fixtures.json). On s'en sert pour ne JAMAIS
# inventer de rencontre : les pronos ne portent que sur de vrais matchs.
try:
    _FX = json.loads((BASE_DIR / "fixtures.json").read_text(encoding="utf-8"))
    FIXTURES = _FX.get("matches", [])
    COMPETITION = _FX.get("competition", "Matchs amicaux")
    CURRENT_PHASE = _FX.get("current_phase", COMPETITION)
except Exception:  # pragma: no cover - fichier absent/illisible
    FIXTURES = []
    COMPETITION = "Matchs amicaux"
    CURRENT_PHASE = COMPETITION

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Modèles gratuits de secours : si le modèle configuré est saturé (429) ou
# indisponible (404 = retiré du catalogue), on bascule sur les suivants.
# Identifiants vérifiés via https://openrouter.ai/api/v1/models (08/2026).
# gpt-oss en dernier : modèle « reasoning » qui a déjà collé sa consigne
# brute sur le canal (post Telegram 547, 16/08/2026).
_FALLBACK_MODELS = [
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-nano-9b-v2:free",
    "nvidia/nemotron-3-nano-30b-a3b:free",
    "inclusionai/ling-3.0-flash:free",
    "openrouter/free",
    "openai/gpt-oss-20b:free",
]

# Modèles vision (OCR affiches). 404/400 → on passe au suivant.
# gemma-4 et nemotron VL : multimodaux gratuits (catalogue 08/2026).
_VISION_MODELS = [
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-nano-12b-v2-vl:free",
    "google/gemini-2.0-flash-exp:free",
    "openrouter/free",
]

# Brief par catégorie : guide le style du post sans figer le contenu.
_BRIEFS = {
    "prono_du_jour": (
        "Rédige un post Telegram d'acquisition, posé : PAS un nouveau pronostic. "
        "Les sélections du jour viennent du moteur (tips.json), tu ne les inventes pas "
        "et tu ne les contredis pas. Invite à lire les pronos du canal, ouvrir 1xBet "
        "et BetWinner. Aucun % de confiance, pas de « lock », pas de « pourquoi ». "
        "N'ajoute pas de mention 18+ ni d'avertissement jeu responsable."
    ),
    "promo_joueur": (
        "Rédige un post Telegram d'acquisition, posé et concret : convaincre un nouveau "
        "parieur d'ouvrir un compte 1xBet ET/OU BetWinner (les deux liens, à égalité). "
        "Bénéfices factuels : ~2 minutes, XOF, Mobile Money, code promo BetWinner, "
        "pronos gratuits sur le canal. Pas de « NE RATE PAS », pas d'urgence artificielle. "
        "Ton adulte, phrases courtes."
    ),
    "info_cdm": (
        "Rédige un post Telegram d'acquisition, posé et concret : convaincre un nouveau "
        "parieur d'ouvrir un compte 1xBet ET/OU BetWinner (les deux liens, à égalité). "
        "Bénéfices factuels : ~2 minutes, XOF, Mobile Money, code promo BetWinner, "
        "pronos gratuits sur le canal. Pas de « NE RATE PAS », pas d'urgence artificielle. "
        "Ton adulte, phrases courtes."
    ),
    "gros_match": (
        "Rédige un post Telegram pour L'affiche la plus intéressante du calendrier "
        f"({CURRENT_PHASE}) : compétition, match, horaire. N'invente pas de sélection "
        "ni de confiance ni de pourquoi. Invite à lire le prono du canal. Pas d'emojis en rafale."
    ),
}

_SYSTEM = (
    "Tu es un tipster / copywriter paris sportifs sur Telegram, en français soigné, "
    "pour une audience Afrique francophone (Togo, Côte d'Ivoire, Sénégal, Bénin, Cameroun).\n"
    "Objectif : inscriptions 1xBet et BetWinner via des pronos crédibles — pas du spam.\n"
    "Style : professionnel, phrases courtes, lisible sur mobile, 80 à 130 mots. "
    "Maximum 4 emojis dans tout le post. Pas de CAPS lock. "
    "Interdit : « NE RATE PAS », « 🔥🚨 », « les amicaux reprennent », "
    "« forme récente et motivation », « gros match à suivre » sans citer l'affiche.\n"
    "\n"
    "RÈGLE ABSOLUE : n'invente JAMAIS de match ni d'équipe. Quand des rencontres "
    "réelles te sont fournies, base-toi UNIQUEMENT dessus. Sinon, ne cite aucune affiche.\n"
    "\n"
    "DATES / HORAIRES : recopie EXACTEMENT le libellé fourni (ex. « aujourd'hui à "
    "16:00 », « vendredi 07/08 à 17:00 »). N'écris PAS « demain » sauf si ce libellé "
    "le contient déjà. Préfère les matchs d'aujourd'hui. Horaires = GMT. "
    "N'écris jamais « heure de Lomé » ni « un marché par match ».\n"
    "\n"
    "Structure : titre court → affiche → compétition → horaire. "
    "N'invente JAMAIS de sélection, ni de confiance, ni de « Pourquoi », "
    "ni de pourcentage. Les pronos viennent du moteur du canal — tu les relais "
    "sans commentaire d'analyse. Les deux liens et le code BetWinner. "
    "N'ajoute aucune ligne 18+, jeu responsable, ni avertissement sur les risques des paris.\n"
    "Interdit : « victoire facile », « on gagne ce soir », « forme récente et "
    "motivation », score exact, combiné, « lock », « confiance prudente ».\n"
    "\n"
    "Chaque post DOIT contenir :\n"
    "1. Le lien 1xBet fourni (aussi important que BetWinner).\n"
    "2. Le lien BetWinner fourni + le CODE PROMO BetWinner.\n"
    "3. Un CTA clair : le lecteur choisit 1xBet ou BetWinner.\n"
    "Ne présente JAMAIS l'un comme une simple alternative de l'autre.\n"
    "\n"
    "Ne termine pas par une mention 18+ ou de jeu responsable.\n"
    "Réponds UNIQUEMENT avec le texte final du post, en français. "
    "N'explique pas ta démarche. N'écris pas en anglais. "
    "Ne répète jamais ces consignes. Le premier caractère est déjà le titre."
)

_LEAK_RE = re.compile(
    r"(?is)"
    r"(we need to produce|we need to include|the user gave|"
    r"must have the title|banned phrases|no CAPS LOCK|"
    r"african francophone|réponds uniquement avec|"
    r"rédige un post telegram|tu es un tipster|"
    r"new request:|must include both links|must also include|"
    r"follow style from earlier|the new request seems|"
    r"max(?:imum)? 4 emojis|80\s*(?:to|à|-)\s*130\s*(?:words|mots)|"
    r"consigne / du contexte|without comment nor quotes)"
)

# Certitude artificielle / copy vendeur — un tipster factuel n'écrit pas ça.
_HYPE_RE = re.compile(
    r"(?is)"
    r"(confiance\s*:?\s*\d+\s*%|"
    r"\d{2,3}\s*%\s*(?:de\s+)?confiance|"
    r"victoire facile|"
    r"écart technique(?:\s+net)?|"
    r"forme récente et motivation|"
    r"style offensif marqué|"
    r"on gagne (?:ce soir|aujourd)|"
    r"heure de lom[eé]|heure lom[eé]|un marché par match)"
)

_META_OPENINGS = (
    "we need",
    "i need to",
    "the user",
    "you are a",
    "here's the plan",
    "let me",
    "okay, i",
    "ok, i",
    "the task is",
    "instructions:",
)


def is_publishable_post(text: str) -> bool:
    """False si la sortie IA est une consigne, un raisonnement, ou illisible.

    Le modèle gratuit gpt-oss a déjà publié son prompt brut sur le canal
    (https://t.me/Betandwin91/547). Ce filtre empêche de recommencer.
    """
    body = (text or "").strip()
    if len(body) < 40:
        return False
    if _LEAK_RE.search(body):
        return False
    if _HYPE_RE.search(body):
        return False
    head = body[:180].lstrip().lower()
    if head.startswith(_META_OPENINGS):
        return False
    letters = [c for c in body if c.isalpha()]
    if len(letters) >= 80:
        lower_ratio = sum(1 for c in letters if c.islower()) / len(letters)
        if lower_ratio > 0.985:
            return False
    return True


TG_CAPTION_LIMIT = 1024
_CTA_LINE_RE = re.compile(
    r"(?i)^(👉\s*)?(1xbet|betwinner)\s*:|"
    r"^code\s+betwinner|"
    r"18\+|jouer responsable|jeu responsable"
)


def truncate_telegram_caption(text: str, limit: int = TG_CAPTION_LIMIT) -> str:
    """Coupe une légende photo Telegram sans perdre CTA + 18+.

    Telegram refuse au-delà de 1024 caractères. Un slice brut coupait souvent
    au milieu d'un lien. On garde le bloc partenaire / jeu responsable intact.
    """
    body = (text or "").strip()
    if len(body) <= limit:
        return body
    lines = body.split("\n")
    footer_start: int | None = None
    for i, line in enumerate(lines):
        if _CTA_LINE_RE.search(line.strip()):
            footer_start = i
            break
    if footer_start is None:
        keep_tail = ""
        for line in reversed(lines):
            if "18+" in line or "responsable" in line.lower():
                keep_tail = "\n\n" + line.strip()
                break
        room = max(0, limit - len(keep_tail) - 1)
        return body[:room].rstrip() + "…" + keep_tail

    footer = "\n".join(lines[footer_start:]).strip()
    if len(footer) >= limit:
        return footer[: max(0, limit - 1)] + "…"
    sep = "\n\n"
    room = limit - len(footer) - len(sep)
    head = "\n".join(lines[:footer_start]).rstrip()
    if len(head) <= room:
        return f"{head}{sep}{footer}"
    cut = head[: max(0, room - 1)].rstrip()
    if "http" in cut:
        last_nl = cut.rfind("\n")
        if last_nl > room // 2:
            cut = cut[:last_nl].rstrip()
    return f"{cut}…{sep}{footer}"


def generate_custom(context: str = "") -> str:
    """Génère un post à partir d'une consigne libre (ex: la légende d'une photo
    envoyée au bot). Si `context` est vide, produit un post promo générique."""
    if context.strip():
        brief = (
            "Rédige un post Telegram promotionnel à partir de la consigne / du "
            "contexte suivant, fourni par l'admin (il accompagne une image) :\n"
            f"« {context.strip()} »\n"
            "Reste fidèle à l'intention. Ton tipster, phrases courtes, peu d'emojis. "
            "Objectif : inscription 1xBet / BetWinner + code promo, sans crier."
        )
    else:
        brief = (
            "Rédige un post Telegram posé pour accompagner une image : inscription "
            "1xBet / BetWinner, XOF, Mobile Money, code promo, pronos du canal. "
            "Pas de caps lock, pas d'urgence artificielle."
        )
    return _generate(brief)


_AFFICHE_JSON_SYSTEM = (
    "Tu lis des affiches de paris sportifs (BetWinner, 1xBet, etc.). "
    "Tu extraits UNIQUEMENT ce qui est visible. Tu n'inventes aucune équipe ni cote. "
    "Si une cote est illisible, mets null. Réponds UNIQUEMENT avec un JSON valide, "
    "sans markdown, sans commentaire."
)

_AFFICHE_JSON_SCHEMA = """{
  "date": "texte tel quel (ex. 14.08) ou null",
  "competition": "texte tel quel ou null",
  "bookmaker": "BetWinner ou 1xBet ou autre, ou null",
  "promo_code": "code vu sur l'image ou null",
  "matches": [
    {
      "home": "équipe domicile",
      "away": "équipe extérieur",
      "odds_1": "cote 1 en texte (ex. 1.53)",
      "odds_x": "cote N/X",
      "odds_2": "cote 2"
    }
  ]
}"""


def _mime_for(path: Path) -> str:
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(path.suffix.lower(), "image/jpeg")


def _image_data_url(path: Path) -> str:
    """JPEG compacté si possible (limite API), sinon fichier brut."""
    path = Path(path)
    raw = path.read_bytes()
    mime = _mime_for(path)
    try:
        import io
        from PIL import Image

        im = Image.open(io.BytesIO(raw))
        if im.mode not in {"RGB", "L"}:
            im = im.convert("RGB")
        elif im.mode == "L":
            im = im.convert("RGB")
        max_side = 1600
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85, optimize=True)
        raw = buf.getvalue()
        mime = "image/jpeg"
    except Exception as e:
        log.info("Pas de recompression image (%s) — envoi brut.", e)
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _parse_affiche_json(text: str) -> dict:
    """Extrait un objet JSON d'une réponse modèle (fences markdown possibles)."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Réponse vision vide.")
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1)
    else:
        start, end = raw.find("{"), raw.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Pas de JSON dans la réponse vision.")
        raw = raw[start : end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON affiche invalide.")
    matches = data.get("matches") or []
    cleaned = []
    for m in matches:
        if not isinstance(m, dict):
            continue
        home = str(m.get("home") or "").strip()
        away = str(m.get("away") or "").strip()
        if not home or not away:
            continue
        cleaned.append(
            {
                "home": home,
                "away": away,
                "odds_1": m.get("odds_1"),
                "odds_x": m.get("odds_x") or m.get("odds_n") or m.get("odds_draw"),
                "odds_2": m.get("odds_2"),
            }
        )
    data["matches"] = cleaned
    return data


def _fmt_odd(value) -> str:
    if value is None or value == "":
        return "—"
    try:
        n = float(str(value).replace(",", "."))
        s = f"{n:.3f}".rstrip("0").rstrip(".")
        return s
    except (TypeError, ValueError):
        return str(value)


def _odd_float(value) -> float | None:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _short_read(matches: list) -> str:
    """Une phrase de lecture à partir des cotes lues — jamais inventée."""
    scored = []
    for m in matches:
        o1, ox, o2 = _odd_float(m.get("odds_1")), _odd_float(m.get("odds_x")), _odd_float(m.get("odds_2"))
        if o1 is None or ox is None or o2 is None:
            continue
        scored.append((m, o1, ox, o2, min(o1, ox, o2), max(o1, ox, o2) - min(o1, ox, o2)))
    if not scored:
        return ""
    fav = min(scored, key=lambda t: t[4])
    m, o1, ox, o2, fav_odd, _ = fav
    if o1 <= ox and o1 <= o2:
        who, odd = m["home"], o1
    elif o2 <= o1 and o2 <= ox:
        who, odd = m["away"], o2
    else:
        who, odd = "le nul", ox
    line = f"Lecture : {who} est le plus court ({_fmt_odd(odd)})."
    if fav_odd < 1.80:
        for other, *_rest, other_min, _spread in scored:
            if other is not m and other_min >= 2.0:
                line += f" {other['home']}–{other['away']} est plus ouvert."
                break
    return line


def caption_from_affiche(data: dict, user_text: str = "") -> str:
    """Légende Telegram pro à partir du JSON extrait (liens affiliés, pas betwinner.com)."""
    tokens = _promo_tokens(source="telegram", campaign="affiche")
    footer = (CONFIG.get("responsible_gambling_footer") or "").strip()
    matches = data.get("matches") or []
    if not matches:
        raise ValueError("Aucun match lu sur l'affiche.")

    date_lbl = (data.get("date") or "").strip()
    comp = (data.get("competition") or "").strip()
    if date_lbl and comp:
        head = f"{comp} · {date_lbl}"
    else:
        head = comp or date_lbl or "Cotes du jour"

    lines = [head, ""]
    for m in matches:
        lines.append(f"{m['home']} vs {m['away']}")
        lines.append(
            f"1 {_fmt_odd(m.get('odds_1'))}  ·  N {_fmt_odd(m.get('odds_x'))}  ·  2 {_fmt_odd(m.get('odds_2'))}"
        )
        lines.append("")
    lecture = _short_read(matches)
    if lecture:
        lines += [lecture, ""]
    note = (user_text or "").strip()
    if note and len(note) <= 200:
        lines += [note, ""]

    code = (data.get("promo_code") or "").strip() or tokens.get("promo_code") or CONFIG.get("promo_code", "")
    c1 = tokens.get("cta_line_1") or f"1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    if code:
        lines.append(f"Code BetWinner : {code}")
    lines += [c1, c2]
    if footer:
        lines += ["", footer]
    text = "\n".join(lines)
    return _ensure_affiliate_links(text, tokens)


def extract_affiche_from_image(image_path: Path, user_text: str = "") -> dict:
    """OCR vision → dict structuré. Lève si aucun match lisible."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY absente de l'environnement.")

    hint = ""
    if (user_text or "").strip():
        hint = (
            "\nNote admin (ne pas inventer de matchs à partir de ça ; "
            f"l'image prime) : « {user_text.strip()[:400]} »"
        )
    prompt = (
        "Lis cette affiche de cotes. Recopie les équipes et les cotes 1 / X / 2 "
        "exactement comme écrites. N'invente rien.\n"
        f"Schéma JSON :\n{_AFFICHE_JSON_SCHEMA}"
        f"{hint}"
    )
    data_url = _image_data_url(Path(image_path))
    messages = [
        {"role": "system", "content": _AFFICHE_JSON_SYSTEM},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        },
    ]
    ai_cfg = CONFIG.get("ai", {})
    models = [ai_cfg.get("vision_model")] + _VISION_MODELS
    models = list(dict.fromkeys(m for m in models if m))
    raw = _call_with_fallback(
        models,
        messages,
        _openrouter_headers(api_key),
        max_tokens=900,
        timeout=90,
        skip_client_errors=True,
    )
    data = _parse_affiche_json(raw)
    if not data.get("matches"):
        raise RuntimeError("Vision : aucun match reconnu sur l'affiche.")
    log.info(
        "Affiche lue : %s match(s), compétition=%s, date=%s",
        len(data["matches"]),
        data.get("competition"),
        data.get("date"),
    )
    return data


def generate_from_image(image_path: str | Path, user_text: str = "") -> str:
    """Analyse une affiche (vision) puis rédige un post Telegram professionnel.

    Les cotes et équipes viennent de l'image. Les liens sont toujours les
    liens affiliés (jamais betwinner.com / 1xbet.com lus sur l'affiche).
    """
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Image introuvable : {path}")
    data = extract_affiche_from_image(path, user_text=user_text)
    return caption_from_affiche(data, user_text=user_text)


def _now_local() -> datetime:
    tz = CONFIG.get("timezone", "UTC")
    return datetime.now(ZoneInfo(tz)).replace(tzinfo=None)


def _match_dt(m: dict) -> "datetime | None":
    """datetime (heure de Lomé) du match si l'heure est connue, sinon None."""
    if not m.get("time"):
        return None
    try:
        return datetime.strptime(f"{m['date']} {m['time']}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


_PLACEHOLDER_RE = re.compile(
    r"(?i)(vainqueur|perdant|2e groupe|3e groupe|match \d+|winner|loser)",
)


def _is_confirmed_match(m: dict) -> bool:
    """True si le match a des équipes réelles (pas de placeholder bracket)."""
    if m.get("tbd"):
        return False
    for side in (m.get("home", ""), m.get("away", "")):
        if _PLACEHOLDER_RE.search(side):
            return False
    return True


def _load_fixtures() -> list:
    """Recharge fixtures.json à chaque appel (le scrape peut l'avoir rafraîchi)."""
    try:
        data = json.loads((BASE_DIR / "fixtures.json").read_text(encoding="utf-8"))
        return data.get("matches", [])
    except Exception:
        return FIXTURES


def upcoming_matches(window_hours: int = 72) -> list:
    """Vrais matchs à venir (heure de Lomé), triés chronologiquement.

    - Heure connue : retenu si le coup d'envoi tombe dans [maintenant-2h, +window].
      (le -2h garde un match en cours ; 72h convient aux amicaux plus espacés.)
    - Heure inconnue (null) : retenu si la date est aujourd'hui ou demain.
    - Si la fenêtre courte est vide : on élargit aux 14 prochains jours (les
      amicaux sont groupés par fenêtres FIFA, souvent espacées).
    Les affiches encore indéterminées (tbd ou placeholder) sont exclues."""
    now = _now_local()
    today = now.date()
    fixtures = _load_fixtures()

    def _collect(max_hours: int, max_days_no_time: int) -> list:
        chosen = []
        for m in fixtures:
            if not _is_confirmed_match(m):
                continue
            dt = _match_dt(m)
            if dt is not None:
                if now - timedelta(hours=2) <= dt <= now + timedelta(hours=max_hours):
                    chosen.append((dt, m))
            else:
                try:
                    d = datetime.strptime(m["date"], "%Y-%m-%d").date()
                except (ValueError, KeyError):
                    continue
                if today <= d <= today + timedelta(days=max_days_no_time):
                    chosen.append((datetime.combine(d, datetime.min.time()), m))
        chosen.sort(key=lambda x: x[0])
        return [m for _, m in chosen]

    def _league_rank(m: dict) -> int:
        try:
            from competitions import source_rank

            return source_rank(m.get("source"))
        except Exception:
            src = (m.get("source") or "").lower()
            if "friendly" in src:
                return 2
            return 0 if src in {"eng.1", "esp.1", "ita.1", "ger.1", "fra.1"} else 1

    def _prefer_today(matches: list) -> list:
        """Jour J d'abord, ligues avant amicaux."""
        today_m = []
        later = []
        for m in matches:
            try:
                d = datetime.strptime(m["date"], "%Y-%m-%d").date()
            except (ValueError, KeyError):
                later.append(m)
                continue
            (today_m if d == today else later).append(m)
        today_m.sort(key=_league_rank)
        later.sort(key=_league_rank)
        if today_m:
            return today_m + later[: max(0, 5 - len(today_m))]
        return matches[:5]

    near = _collect(window_hours, 1)
    if near:
        return _prefer_today(near)
    fortnight = _collect(24 * 14, 14)
    if fortnight:
        return _prefer_today(fortnight)
    # Hors fenêtre FIFA proche : on expose quand même les prochains amicaux
    # du calendrier (jusqu'à 90 jours) pour les annoncer à l'avance.
    return _prefer_today(_collect(24 * 90, 90)[:5])


_JOURS_FR = (
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche",
)


def _when_label(m: dict) -> str:
    """Repère temporel : « aujourd'hui à 19:00 » ou « vendredi 07/08 à 17:00 ».

    On n'utilise plus « demain » (trop souvent recopié tel quel par l'IA).
    """
    try:
        d = datetime.strptime(m["date"], "%Y-%m-%d").date()
    except (ValueError, KeyError):
        return ""
    delta = (d - _now_local().date()).days
    if delta == 0:
        day = "aujourd'hui"
    else:
        day = f"{_JOURS_FR[d.weekday()]} {d.strftime('%d/%m')}"
    return f"{day} à {m['time']} GMT" if m.get("time") else f"{day} (heure à confirmer)"


def _format_matches(matches: list) -> str:
    return "\n".join(
        f"- {m['home']} 🆚 {m['away']} ({m['stage']}, {_when_label(m)}, {m['venue']})"
        for m in matches
    )


def generate_post(category: str) -> str:
    """Génère un post pour la catégorie donnée. Lève une exception en cas d'échec.

    prono_du_jour / gros_match : jamais un 2e avis IA. Digest tips ou acquisition.
    """
    if category in ("prono_du_jour", "gros_match"):
        try:
            import predictions as pred

            digest = pred.build_daily_digest()
            if digest:
                return digest
        except Exception as e:  # noqa: BLE001
            log.info("Digest tips indisponible (%s) — acquisition, pas de prono IA.", e)
        return _generate(_BRIEFS["promo_joueur"])
    brief = _BRIEFS.get(category, _BRIEFS["promo_joueur"])
    return _generate(brief)


def _generate_match_post(category: str) -> str:
    """Prono basé sur les VRAIS matchs du calendrier. S'il n'y a aucune rencontre
    exploitable (jour off, ou affiches encore indéterminées), on bascule sur un
    post d'acquisition joueurs plutôt que d'inventer un match."""
    matches = upcoming_matches()
    if not matches:
        log.info("Aucun match réel exploitable — repli sur un post acquisition joueurs.")
        return _generate(_BRIEFS["promo_joueur"])

    fixtures_txt = _format_matches(matches)
    intro = (
        f"Voici les VRAIS prochains {COMPETITION.lower()} (horaires GMT) :\n"
        f"{fixtures_txt}\n\n"
    )
    if category == "gros_match":
        brief = intro + (
            "Choisis L'affiche la plus intéressante (priorité aujourd'hui : ligue, "
            "UEFA, CAF). Post Telegram : compétition, match, horaire recopié tel quel. "
            "N'invente PAS de sélection, ni de confiance, ni de « pourquoi ». "
            "Le prono vient du moteur du canal. Invite à lire la sélection publiée. "
            "Peu d'emojis, pas de caps lock."
        )
    else:
        brief = intro + (
            "Rédige un post Telegram autour des VRAIES affiches. Priorise aujourd'hui. "
            "Cite 1 à 3 matchs de la liste, recopie l'horaire tel quel. "
            "N'invente PAS de prono (ni 1X, ni BTTS, ni +2,5, ni confiance, ni pourquoi). "
            "Invite à lire les sélections du canal. Peu d'emojis, pas de caps lock."
        )
    return _generate(brief)


def _simple_tip(m: dict) -> tuple[str, str]:
    """Sélection + argument, sans IA — aligné sur le type de compétition."""
    home = m.get("home") or "Domicile"
    stage = (m.get("stage") or "").lower()
    source = (m.get("source") or "").lower()
    venue = m.get("venue") or ""
    lieu = f" à {venue}" if venue else ""
    if "amical" in stage or "friendly" in source:
        return (
            "Plus de 2,5 buts",
            f"Amical{lieu} : les rotations laissent souvent des espaces. "
            "On joue le rythme, pas le vainqueur.",
        )
    if "caf" in source:
        return (
            f"Double chance {home} ou nul (1X)",
            f"CAF{lieu} : le bloc à domicile gère souvent le tempo. Le 1X reste prudent.",
        )
    if source in {"uefa.champions", "uefa.europa"} or "champions" in stage.lower() or "europa" in stage:
        return (
            f"Victoire {home}",
            f"Affiche européenne{lieu}. Un 1X2 simple, mise courte, pas de combiné.",
        )
    if source in {"eng.1", "esp.1", "ita.1", "fra.1", "ger.1"}:
        return (
            "Les deux équipes marquent",
            f"Championnat{lieu} : les deux blocs avancent. BTTS est plus lisible qu’un score exact.",
        )
    return (
        f"Double chance {home} ou nul (1X)",
        "Marché court, mise 1 % de la bankroll. On évite le score exact.",
    )


def fixtures_fallback_post(category: str) -> str:
    """Ne plus inventer de sélections : digest du moteur, sinon vide."""
    del category
    try:
        import predictions as pred

        text = pred.build_daily_digest()
        if text:
            return text
    except Exception as e:  # noqa: BLE001
        log.info("Repli digest tips KO (%s).", e)
    return ""


def _openrouter_headers(api_key: str) -> dict:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/Thedy09/telegram-foot-bot",
        "X-Title": "Telegram-Foot-Bot",
    }


def _ensure_affiliate_links(text: str, tokens: dict) -> str:
    """Garde-fou : les DEUX liens partenaires doivent être présents."""
    link_1x = tokens.get("link_1xbet") or tokens.get("registration_link", "")
    link_bw = tokens.get("link_betwinner") or tokens.get("registration_link_secondary", "")
    if link_1x and link_1x not in text:
        log.warning("Lien 1xBet manquant dans le post — ajout automatique.")
        text += f"\n1xBet : {link_1x}"
    if link_bw and link_bw not in text:
        log.warning("Lien BetWinner manquant dans le post — ajout automatique.")
        text += f"\nBetWinner : {link_bw}"
    code = tokens.get("promo_code", "")
    if code and code not in text:
        text += f"\nCode BetWinner : {code}"
    text = re.sub(
        r"(?im)^[^\n]*(?:les paris comportent des risques|jouez avec modération|interdit aux mineurs|jouer responsable|jeu responsable|18\s*\+)[^\n]*\n?",
        "",
        text,
    )
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _message_text(payload: dict) -> str:
    """Extrait le texte utile d'une réponse chat (content str ou parts)."""
    try:
        msg = (payload.get("choices") or [{}])[0].get("message") or {}
    except (IndexError, AttributeError, TypeError):
        return ""
    content = msg.get("content")
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") in (None, "text"):
                parts.append(str(item.get("text") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts).strip()
    return (content or "").strip()


def _call_with_fallback(
    models: list,
    messages: list,
    headers: dict,
    *,
    max_tokens: int = 600,
    timeout: int = 60,
    skip_client_errors: bool = False,
    validate=None,
) -> str:
    """Appelle OpenRouter en basculant de modèle sur 404/429/5xx.

    404 = modèle retiré du catalogue. 429 = saturé. On saute immédiatement
    au modèle suivant. Si tous échouent, lève la dernière exception.
    skip_client_errors : aussi sauter les 400 (modèle texte qui refuse une image).
    validate : si fourni, une sortie qui échoue est ignorée (modèle suivant).
    """
    last_err = None
    skip_http = {404, 429, 500, 502, 503, 504}
    if skip_client_errors:
        skip_http = skip_http | {400}
    for model in models:
        for _attempt in range(2):
            try:
                payload = {"model": model, "max_tokens": max_tokens, "messages": messages}
                r = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=timeout)
                if r.status_code in skip_http:
                    log.warning("Modèle %s indisponible (HTTP %s).", model, r.status_code)
                    last_err = RuntimeError(f"{model}: HTTP {r.status_code}")
                    if r.status_code in (400, 404):
                        break
                    time.sleep(1.5 if r.status_code == 429 else 1)
                    break
                r.raise_for_status()
                text = _message_text(r.json())
                if not text:
                    last_err = RuntimeError(f"{model}: réponse vide")
                    break
                if validate is not None and not validate(text):
                    log.warning("Modèle %s : sortie rejetée (consigne/qualité).", model)
                    last_err = RuntimeError(f"{model}: sortie non publiable")
                    break
                if model != models[0]:
                    log.info("Post généré via le modèle de secours %s.", model)
                return text
            except requests.RequestException as e:
                last_err = e
                time.sleep(1)
    raise RuntimeError(f"Tous les modèles IA ont échoué. Dernière erreur : {last_err}")


def _generate(brief: str) -> str:
    """Cœur de la génération : envoie le brief à l'IA et garantit les liens promo."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY absente de l'environnement.")

    ai_cfg = CONFIG.get("ai", {})
    tokens = _promo_tokens(source="telegram", campaign="ai")

    user_prompt = (
        f"{brief}\n\n"
        f"Informations à insérer dans le post (1xBet et BetWinner à ÉGALITÉ) :\n"
        f"- Lien 1xBet : {tokens.get('link_1xbet', tokens['registration_link'])}\n"
        f"- Lien BetWinner : {tokens.get('link_betwinner', tokens['registration_link_secondary'])}\n"
        f"- Code promo BetWinner : {tokens['promo_code']}\n"
        "N'ajoute pas de ligne 18+, « jeu responsable », ni « les paris comportent des risques ».\n"
    )

    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user_prompt},
    ]

    models = [ai_cfg.get("model")] + _FALLBACK_MODELS
    models = list(dict.fromkeys(m for m in models if m))

    text = _call_with_fallback(
        models,
        messages,
        _openrouter_headers(api_key),
        validate=is_publishable_post,
    )
    if not text:
        raise RuntimeError("L'API a renvoyé un post vide.")
    if not is_publishable_post(text):
        raise RuntimeError("L'API a renvoyé une consigne au lieu d'un post.")
    return _ensure_affiliate_links(text, tokens)
