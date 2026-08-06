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
import logging
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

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
        "app_download_link": CONFIG["app_download_link"],
        "promo_code": CONFIG["promo_code"],
        "landing_url": CONFIG.get("telegram_channel_url", ""),
        "primary_partner": "1xbet",
        "telegram_channel_url": CONFIG.get("telegram_channel_url", ""),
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
_FALLBACK_MODELS = [
    "openai/gpt-oss-20b:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-nano-9b-v2:free",
    "nvidia/nemotron-3-nano-30b-a3b:free",
    "inclusionai/ling-3.0-flash:free",
    "openrouter/free",
]

# Brief par catégorie : guide le style du post sans figer le contenu.
_BRIEFS = {
    "prono_du_jour": (
        "Rédige un post Telegram court et accrocheur de PRONOSTIC FOOT du jour "
        f"sur les matchs amicaux (nations + clubs, contexte : {CURRENT_PHASE}). "
        "Mets un match réel de la liste fournie, un pari simple "
        "(ex: plus de 2,5 buts, victoire d'une équipe) et une cote estimée réaliste. "
        "Pousse clairement le lecteur à s'inscrire pour jouer le prono."
    ),
    "promo_joueur": (
        "Rédige un post Telegram d'ACQUISITION JOUEURS : convaincre un nouveau "
        "parieur de créer un compte sur 1xBet OU BetWinner (les deux sont "
        "également importants — affiche les DEUX liens partenaires fournis). "
        "Mentionne le code promo BetWinner. Mets en avant le bonus bienvenue, "
        "la simplicité d'inscription (Afrique de l'Ouest / XOF), les retraits "
        "rapides et les pronos gratuits. Ton direct, bénéfice clair, CTA fort."
    ),
    # Alias historique (ancienne catégorie CDM) → même brief acquisition.
    "info_cdm": (
        "Rédige un post Telegram d'ACQUISITION JOUEURS : convaincre un nouveau "
        "parieur de créer un compte sur 1xBet OU BetWinner (les deux sont "
        "également importants — affiche les DEUX liens partenaires fournis). "
        "Mentionne le code promo BetWinner. Mets en avant le bonus bienvenue, "
        "la simplicité d'inscription (Afrique de l'Ouest / XOF), les retraits "
        "rapides et les pronos gratuits. Ton direct, bénéfice clair, CTA fort."
    ),
    "gros_match": (
        "Rédige un post Telegram pour annoncer LE gros match amical du moment "
        f"({CURRENT_PHASE}), avec une mini-analyse de 2-3 lignes et un "
        "pari coup de cœur. Incite fortement à s'inscrire pour placer le pari."
    ),
}

_SYSTEM = (
    "Tu es un copywriter spécialisé dans la promotion de paris sportifs sur Telegram, "
    "en français, pour une audience francophone (Afrique de l'Ouest notamment).\n"
    "Objectif n°1 : ATTIRER DE NOUVEAUX JOUEURS (inscriptions) via les matchs "
    "amicaux et les bonus — plus de promo Coupe du Monde.\n"
    "Style : punchy, emojis foot pertinents, 80 à 130 mots maximum, facile à lire sur mobile.\n"
    "\n"
    "RÈGLE ABSOLUE : n'invente JAMAIS de match ni d'équipe. Quand des rencontres "
    "réelles te sont fournies dans le brief, base-toi UNIQUEMENT dessus. Sinon, ne "
    "cite aucune affiche précise.\n"
    "\n"
    "DATES / HORAIRES : recopie EXACTEMENT le libellé fourni (ex. « aujourd'hui à "
    "16:00 », « vendredi 07/08 à 17:00 »). N'écris PAS le mot « demain » sauf si "
    "ce libellé contient déjà « demain ». Préfère les matchs d'aujourd'hui.\n"
    "\n"
    "Chaque post DOIT impérativement contenir, intégrés naturellement :\n"
    "1. Le lien 1xBet fourni (aussi important que BetWinner).\n"
    "2. Le lien BetWinner fourni + le CODE PROMO BetWinner.\n"
    "3. Un CTA clair : le lecteur choisit 1xBet ou BetWinner.\n"
    "Ne présente JAMAIS l'un comme une simple alternative de l'autre.\n"
    "\n"
    "Termine toujours par la mention de jeu responsable fournie.\n"
    "Réponds UNIQUEMENT avec le texte final du post, sans commentaire ni guillemets."
)


def generate_custom(context: str = "") -> str:
    """Génère un post à partir d'une consigne libre (ex: la légende d'une photo
    envoyée au bot). Si `context` est vide, produit un post promo générique."""
    if context.strip():
        brief = (
            "Rédige un post Telegram promotionnel à partir de la consigne / du "
            "contexte suivant, fourni par l'admin (il accompagne une image) :\n"
            f"« {context.strip()} »\n"
            "Reste fidèle à l'intention, rends-le accrocheur et adapté au foot / "
            "aux matchs amicaux. Objectif : convertir le lecteur en nouveau joueur "
            "(inscription + code promo)."
        )
    else:
        brief = (
            "Rédige un post Telegram promotionnel accrocheur pour attirer de "
            "nouveaux joueurs autour des matchs amicaux (bonus, inscription, "
            "pronos gratuits) pour accompagner une image."
        )
    return _generate(brief)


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

    def _prefer_today(matches: list) -> list:
        """Jour J d'abord — évite que l'IA ne parle que de « demain »."""
        today_m = []
        later = []
        for m in matches:
            try:
                d = datetime.strptime(m["date"], "%Y-%m-%d").date()
            except (ValueError, KeyError):
                later.append(m)
                continue
            (today_m if d == today else later).append(m)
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
    return f"{day} à {m['time']}" if m.get("time") else f"{day} (heure à confirmer)"


def _format_matches(matches: list) -> str:
    return "\n".join(
        f"- {m['home']} 🆚 {m['away']} ({m['stage']}, {_when_label(m)}, {m['venue']})"
        for m in matches
    )


def generate_post(category: str) -> str:
    """Génère un post pour la catégorie donnée. Lève une exception en cas d'échec."""
    if category in ("prono_du_jour", "gros_match"):
        return _generate_match_post(category)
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
        f"Voici les VRAIS prochains {COMPETITION.lower()} (horaires en heure "
        f"de Lomé) :\n{fixtures_txt}\n\n"
    )
    if category == "gros_match":
        brief = intro + (
            "Choisis LE match amical le plus attractif de cette liste (priorité "
            "aujourd'hui) et rédige un post Telegram pour l'annoncer : mini-analyse "
            "de 2-3 lignes et un pari coup de cœur réaliste. Utilise UNIQUEMENT un "
            "match de la liste, recopie son libellé horaire tel quel (sans écrire "
            "« demain » si ce n'est pas dans le libellé), et pousse à s'inscrire."
        )
    else:
        brief = intro + (
            "Rédige un post Telegram de PRONOSTIC FOOT court et accrocheur basé sur ces "
            "matchs amicaux. Priorise les matchs d'aujourd'hui. Choisis 1 à 3 affiches "
            "de la liste, propose un pari simple par match (ex: plus de 2,5 buts, "
            "victoire d'une équipe, double chance) et une cote estimée réaliste. "
            "Utilise UNIQUEMENT des matchs de la liste, recopie leur libellé horaire "
            "tel quel (n'invente pas « demain »), et invite clairement à s'inscrire."
        )
    return _generate(brief)


def fixtures_fallback_post(category: str) -> str:
    """Prono SANS IA, construit directement depuis le calendrier réel. Sert de repli
    quand l'API IA est indisponible, pour ne jamais retomber sur un faux match."""
    matches = upcoming_matches()
    if not matches:
        return ""

    footer = CONFIG.get("responsible_gambling_footer", "")
    tokens = _promo_tokens(source="telegram", campaign=category)
    if category == "gros_match":
        m = matches[0]
        head = "🌟 LE GROS MATCH AMICAL (heure de Lomé)"
        lines = [
            f"⚡️ {m['home']} 🆚 {m['away']}",
            f"🗓️ {_when_label(m)}",
            f"🏟️ {m['stage']} · {m['venue']}",
        ]
    else:
        head = "⚽️ PRONOS DU JOUR — Matchs amicaux"
        lines = ["🏆 Les affiches amicales à suivre (heure de Lomé) :"]
        for m in matches[:3]:
            lines.append(f"• {m['home']} 🆚 {m['away']} — {_when_label(m)}")

    parts = [
        f"*{head}*",
        "",
        "\n".join(lines),
        "",
        tokens.get("cta_line_1") or f"👉 1xBet : {tokens.get('link_1xbet', tokens['registration_link'])}",
        tokens.get("cta_line_2") or f"👉 BetWinner : {tokens.get('link_betwinner', tokens['registration_link_secondary'])}",
    ]
    if footer:
        parts += ["", "—", footer]
    return "\n".join(parts)


def _call_with_fallback(models: list, messages: list, headers: dict) -> str:
    """Appelle OpenRouter en basculant de modèle sur 404/429/5xx.

    404 = modèle retiré du catalogue. 429 = saturé. On saute immédiatement
    au modèle suivant. Si tous échouent, lève la dernière exception.
    """
    last_err = None
    for model in models:
        for _attempt in range(2):
            try:
                payload = {"model": model, "max_tokens": 600, "messages": messages}
                r = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=60)
                if r.status_code in (404, 429, 500, 502, 503, 504):
                    log.warning("Modèle %s indisponible (HTTP %s).", model, r.status_code)
                    last_err = RuntimeError(f"{model}: HTTP {r.status_code}")
                    # 404 : modèle mort → pas la peine de réessayer.
                    if r.status_code == 404:
                        break
                    time.sleep(1.5 if r.status_code == 429 else 1)
                    break
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"].strip()
                if text:
                    if model != models[0]:
                        log.info("Post généré via le modèle de secours %s.", model)
                    return text
                last_err = RuntimeError(f"{model}: réponse vide")
                break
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
        f"- Mention de jeu responsable (à mettre à la fin) : "
        f"{CONFIG.get('responsible_gambling_footer', '')}\n"
    )

    messages = [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user_prompt},
    ]
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/Thedy09/telegram-foot-bot",
        "X-Title": "Telegram-Foot-Bot",
    }

    # On essaie le modèle configuré d'abord, puis les modèles de secours.
    models = [ai_cfg.get("model")] + _FALLBACK_MODELS
    models = list(dict.fromkeys(m for m in models if m))  # dédoublonne, garde l'ordre

    text = _call_with_fallback(models, messages, headers)
    if not text:
        raise RuntimeError("L'API a renvoyé un post vide.")

    # Garde-fou : les DEUX liens partenaires doivent être présents.
    link_1x = tokens.get("link_1xbet") or tokens.get("registration_link", "")
    link_bw = tokens.get("link_betwinner") or tokens.get("registration_link_secondary", "")
    if link_1x and link_1x not in text:
        log.warning("Lien 1xBet manquant dans le post IA — ajout automatique.")
        text += f"\n👉 1xBet : {link_1x}"
    if link_bw and link_bw not in text:
        log.warning("Lien BetWinner manquant dans le post IA — ajout automatique.")
        text += f"\n👉 BetWinner : {link_bw}"
    code = tokens.get("promo_code", "")
    if code and code not in text:
        text += f"\n🎁 Code BetWinner : {code}"

    return text
