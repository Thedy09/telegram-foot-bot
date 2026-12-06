#!/usr/bin/env python3
"""
Bot Telegram — publication automatique sur TON canal.
Matchs amicaux + acquisition joueurs ⚽️

Ce bot publie UNIQUEMENT sur ton propre canal (où le bot est admin).
Il ne poste pas dans des groupes tiers.
"""

import os
import re
import json
import time
import random
import logging
import argparse
from datetime import datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import requests
import schedule

# ---------------------------------------------------------------------------
# Configuration & logs
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
POSTS = json.loads((BASE_DIR / "posts.json").read_text(encoding="utf-8"))

POSTER_DIR = BASE_DIR / "Poster"
_posters_path = BASE_DIR / "posters.json"
POSTERS = json.loads(_posters_path.read_text(encoding="utf-8")) if _posters_path.exists() else []

# Campagne datée (optionnelle). Chaque élément est posté une seule fois, à sa
# date/heure. Vide hors campagne spéciale — le planning récurrent prend le relais.
# L'état des envois est persisté pour survivre à un redémarrage du bot.
_campaign_path = BASE_DIR / "campaign.json"
CAMPAIGN = json.loads(_campaign_path.read_text(encoding="utf-8")) if _campaign_path.exists() else []

# L'état des envois est persisté dans le dossier state/. En hébergement
# GitHub Actions, ce dossier est re-commité après chaque exécution pour
# survivre d'une exécution à l'autre (le système de fichiers est éphémère).
STATE_DIR = BASE_DIR / "state"
STATE_DIR.mkdir(exist_ok=True)
STATE_PATH = STATE_DIR / "campaign_state.json"
FACEBOOK_PACE_PATH = STATE_DIR / "facebook_pace.json"
RECURRING_STATE_PATH = STATE_DIR / "recurring_state.json"
PROGRAMME_STATE_PATH = STATE_DIR / "programme_state.json"
# Index de rotation (posters + banque de textes). Persisté car en mode --tick
# chaque exécution est un process neuf : sans ça, la rotation repartirait de zéro
# à chaque fois et publierait toujours le même poster.
ROTATION_STATE_PATH = STATE_DIR / "rotation_state.json"

# Le générateur IA est optionnel : si l'import ou la clé API échoue,
# le bot retombe automatiquement sur la banque posts.json.
try:
    import generator
except Exception:  # pragma: no cover - dépend de l'environnement
    generator = None

# La publication Facebook est optionnelle (best effort) : si le module ou le
# token manque, Telegram fonctionne quand même normalement.
try:
    import facebook
    from facebook import FacebookDeferred
except Exception:  # pragma: no cover
    facebook = None

    class FacebookDeferred(Exception):
        """Repli si le module facebook est indisponible."""

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

try:
    import predictions as predictions_engine
except Exception:  # pragma: no cover
    predictions_engine = None

try:
    import match_stats as match_stats_engine
except Exception:  # pragma: no cover
    match_stats_engine = None

try:
    import odds as odds_engine
except Exception:  # pragma: no cover
    odds_engine = None

try:
    import affiche as affiche_mod
except Exception:  # pragma: no cover
    affiche_mod = None

try:
    import recap as recap_engine
except Exception:  # pragma: no cover
    recap_engine = None

try:
    import tiktok_video as tiktok_engine
except Exception:  # pragma: no cover
    tiktok_engine = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("foot-bot")

# Le token est lu en priorité depuis l'environnement (secret GitHub Actions /
# variable d'env sur un serveur), avec repli sur config.json pour un usage local.
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or CONFIG.get("bot_token", "")
if not BOT_TOKEN:
    raise SystemExit(
        "Aucun token Telegram. Définis la variable d'environnement "
        "TELEGRAM_BOT_TOKEN (recommandé) ou le champ 'bot_token' dans config.json."
    )

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
TG_FILE_API = f"https://api.telegram.org/file/bot{BOT_TOKEN}"
TG_SEND_PHOTO = f"{TG_API}/sendPhoto"
TG_GET_UPDATES = f"{TG_API}/getUpdates"
TG_GET_FILE = f"{TG_API}/getFile"
TG_GET_CHAT_ADMINS = f"{TG_API}/getChatAdministrators"

# État des photos reçues (dernier update Telegram traité), persisté comme le reste.
UPDATES_STATE_PATH = STATE_DIR / "updates_state.json"
# Dossier temporaire pour les photos téléchargées le temps de les republier.
INBOX_DIR = BASE_DIR / "inbox"

def _load_rotation() -> dict:
    """État de rotation persisté : {'poster': int, 'bank': {category: int}}."""
    if ROTATION_STATE_PATH.exists():
        try:
            return json.loads(ROTATION_STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"poster": -1, "bank": {}}


def _save_rotation(state: dict) -> None:
    ROTATION_STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def build_message(category: str) -> str:
    """Génère un post. Les pronos 09:00 relaient tips.json — jamais un 2e avis."""
    if category == "matchs_du_jour":
        if predictions_engine is not None:
            try:
                return predictions_engine.build_daily_matches_post()
            except Exception as e:  # noqa: BLE001
                log.warning("Programme du jour indisponible (%s)", e)
        return ""
    if category in ("prono_du_jour", "gros_match"):
        if predictions_engine is not None:
            try:
                digest = predictions_engine.build_daily_digest()
                if digest:
                    return digest
            except Exception as e:  # noqa: BLE001
                log.warning("Digest tips indisponible (%s)", e)
        log.info("Pas de prono moteur aujourd'hui — post acquisition (pas de 2e avis).")
        return _build_from_bank("promo_joueur")

    use_api = CONFIG.get("ai", {}).get("use_api", False)
    if use_api and generator is not None:
        try:
            text = generator.generate_post(category)
            if text and generator.is_publishable_post(text):
                return text
            log.warning("Post IA rejeté (consigne/qualité) — repli local [%s]", category)
        except Exception as e:
            log.warning("Génération IA indisponible (%s) — repli local", e)

    return _build_from_bank(category)


def _match_copy_tokens() -> dict:
    """Affiche réelle pour la banque de textes — évite les posts « amicaux génériques »."""
    empty = {
        "match_line": "Les affiches du moment (championnats, UEFA, CAF, amicaux) sont sur le canal.",
        "match_hook": "le match du jour",
        "when_line": "avant le prochain coup d’envoi (GMT)",
        "venue_line": "",
        "top_match": "le match du jour",
    }
    if generator is None:
        return empty
    try:
        matches = generator.upcoming_matches()
    except Exception:
        return empty
    if not matches:
        return empty
    top = matches[0]
    when = generator._when_label(top)
    line = f"{top['home']} vs {top['away']}\n{top.get('stage', '')} · {when}"
    extras = matches[1:3]
    if extras:
        others = " · ".join(f"{m['home']}–{m['away']}" for m in extras)
        line += f"\nAussi : {others}"
    venue = top.get("venue") or ""
    return {
        "match_line": line,
        "match_hook": f"{top['home']} vs {top['away']}",
        "when_line": when,
        "venue_line": f"\n{venue}" if venue else "",
        "top_match": f"{top['home']} vs {top['away']}",
    }


def _affiliate_tokens(source: str, campaign: str) -> dict:
    if affiliate_links is not None:
        return affiliate_links.format_tokens(source=source, campaign=campaign)
    bw = (CONFIG.get("partners") or {}).get("betwinner") or {}
    link_1x = CONFIG.get("registration_link", "")
    link_bw = bw.get("registration_link", link_1x)
    return {
        "registration_link": link_1x,
        "registration_link_secondary": link_bw,
        "link_1xbet": link_1x,
        "link_betwinner": link_bw,
        "app_download_link": CONFIG.get("app_download_link", ""),
        "promo_code": CONFIG.get("promo_code", ""),
        "landing_url": CONFIG.get("telegram_channel_url", ""),
        "primary_partner": "1xbet",
        "telegram_channel_url": CONFIG.get("telegram_channel_url", ""),
        "cta_line_1": f"1xBet : {link_1x}",
        "cta_line_2": f"BetWinner : {link_bw}",
    }


def _build_from_bank(category: str) -> str:
    """Construit le texte d'un post à partir de la banque posts.json."""
    items = POSTS.get(category, [])
    if not items:
        return ""

    # rotation séquentielle persistée : on avance d'un cran à chaque envoi pour
    # ne pas republier le même post (l'état survit au mode --tick).
    rot = _load_rotation()
    last = rot.get("bank", {}).get(category, -1)
    idx = (last + 1) % len(items)
    rot.setdefault("bank", {})[category] = idx
    _save_rotation(rot)

    post = items[idx]
    tokens = {**_affiliate_tokens("telegram", category), **_match_copy_tokens()}
    try:
        title = post["title"].format(**tokens)
        body = post["body"].format(**tokens)
    except KeyError:
        title = post["title"]
        body = post["body"]
    footer = CONFIG.get("responsible_gambling_footer", "")

    parts = [f"*{title}*", "", body]
    if footer:
        parts += ["", footer]
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Primitives d'envoi Telegram — photo uniquement
# ---------------------------------------------------------------------------
def _post_photo(image_path: Path, caption: str) -> bool:
    if not image_path.exists():
        log.error("Image introuvable : %s", image_path)
        return False
    data = {"chat_id": CONFIG["channel_id"], "caption": _tg_caption(caption)}
    try:
        with open(image_path, "rb") as img:
            r = requests.post(
                TG_SEND_PHOTO, data=data, files={"photo": img}, timeout=60
            )
        r.raise_for_status()
        return True
    except requests.RequestException as e:
        log.error("Échec d'envoi photo %s : %s", image_path.name, e)
        if getattr(e, "response", None) is not None:
            log.error("Réponse Telegram : %s", e.response.text)
        return False


def _caption_for(file_name: str) -> str:
    """Récupère la légende d'un poster depuis posters.json (vide si absente)."""
    for p in POSTERS:
        if p.get("file") == file_name:
            return p.get("caption", "")
    return ""


# ---------------------------------------------------------------------------
# Publication Facebook (best effort — ramène les gens vers Telegram)
# ---------------------------------------------------------------------------
_GAMBLING_FOOTER_RE = re.compile(
    r"(?im)^[^\n]*(?:les paris comportent des risques|jouez avec modération|"
    r"interdit aux mineurs|jouer responsable|jeu responsable|18\s*\+)[^\n]*\n?"
)


def _strip_gambling_footer(text: str) -> str:
    """Retire l'avertissement 18+ collé en bas des posts."""
    cleaned = _GAMBLING_FOOTER_RE.sub("", text or "")
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _tg_caption(text: str) -> str:
    text = _strip_gambling_footer(text)
    if generator is not None and hasattr(generator, "truncate_telegram_caption"):
        return generator.truncate_telegram_caption(text)
    return (text or "")[:1024]


def facebook_caption(text: str) -> str:
    from facebook_copy import facebook_caption as _caption

    return _caption(text, CONFIG.get("telegram_channel_url") or "")


def _facebook_from_telegram(text: str) -> str:
    """Version Facebook : discussion de match, pas une pub bookmaker."""
    return facebook_caption(text)


def _usable_image(image_path: Path | None) -> Path | None:
    """Fichier image réel, ou None. Une publication sans ce fichier est interdite."""
    if image_path is None:
        return None
    path = Path(image_path)
    if path.is_file() and path.stat().st_size > 0:
        return path
    return None


def publish_facebook(
    fb_text: str,
    image_path: Path = None,
    *,
    ignore_run_budget: bool = False,
    immediate: bool = False,
) -> None:
    """Publie une photo sur la page Facebook. Jamais de post texte seul.

    Deux posts de planning sont séparés de ``min_minutes_between_posts``.
    Au-delà de ``max_posts_per_run``, FacebookDeferred est levée : l'appelant
    laisse le post pour le prochain tick. ``ignore_run_budget`` (créneau du
    planning, récap) attend quand même l'écart, puis publie.
    ``immediate`` poste un résultat de match tout de suite, sans pause ni quota.
    """
    fb_cfg = CONFIG.get("facebook", {})
    if not fb_cfg.get("enabled") or facebook is None:
        return
    page_id = fb_cfg.get("page_id", "")
    if not page_id or page_id.startswith("TON_ID"):
        log.warning("Facebook activé mais page_id non configuré — post FB ignoré.")
        return
    image = _usable_image(image_path)
    if image is None:
        log.warning("Facebook ignoré : publication sans image interdite.")
        return
    if image.name.endswith("_club.png"):
        log.warning("Facebook ignoré : affiche vide (carte sans match).")
        return
    min_minutes = float(fb_cfg.get("min_minutes_between_posts", 3) or 0)
    max_posts = int(fb_cfg.get("max_posts_per_run", 4) or 0)
    facebook.acquire_slot(
        FACEBOOK_PACE_PATH,
        min_minutes=min_minutes,
        max_posts_per_run=max_posts,
        ignore_run_budget=ignore_run_budget,
        immediate=immediate,
    )
    try:
        facebook.post_photo(page_id, image, facebook_caption(fb_text))
        facebook.remember_post(FACEBOOK_PACE_PATH)
        log.info("Publié sur Facebook ✅")
    except Exception as e:
        detail = facebook.describe_http_error(e)
        log.warning(
            "Facebook indisponible (%s) — publication non enregistrée.",
            detail,
        )
        raise RuntimeError(detail) from e


# ---------------------------------------------------------------------------
# Envoi récurrent (planning quotidien classique)
# ---------------------------------------------------------------------------
def _publish_channels(
    text: str,
    *,
    image_path: Path | None = None,
    facebook_image: Path | None = None,
    telegram: bool = True,
    facebook: bool = True,
    markdown: bool = True,
    log_label: str = "",
) -> tuple[bool, bool]:
    """Publie photo + légende. Sans fichier image, rien ne part.

    Retourne (telegram_ok, facebook_ok). Un canal non demandé compte comme réussi.
    Un échec Facebook n'est pas un succès : l'appelant ne doit pas le mémoriser.

    Facebook ne reçoit jamais l'image Telegram si elle porte un bookmaker :
    passer facebook_image, sinon le post Facebook est ignoré.
    """
    del markdown  # les posts photo n'utilisent pas le Markdown Telegram
    image = _usable_image(image_path)
    if image is None and telegram:
        log.warning("Publication annulée [%s] : image obligatoire.", log_label)
        return False, False
    tg_ok = True
    fb_ok = True
    if telegram:
        if image is None:
            log.warning("Publication annulée [%s] : image obligatoire.", log_label)
            return False, False
        tg_ok = _post_photo(image, text)
        if tg_ok:
            log.info("Publié [%s] sur %s", log_label, CONFIG["channel_id"])
        else:
            if facebook:
                log.warning("Facebook ignoré [%s] : échec Telegram.", log_label)
            return False, False
    if facebook:
        fb_image = _usable_image(facebook_image)
        if fb_image is None:
            log.warning(
                "Facebook ignoré [%s] : image club (sans bookmaker) manquante.",
                log_label,
            )
            fb_ok = False
        else:
            try:
                publish_facebook(text, image_path=fb_image, ignore_run_budget=True)
            except FacebookDeferred:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning(
                    "Facebook non publié [%s] (%s) — nouvel essai au prochain tick.",
                    log_label,
                    e,
                )
                fb_ok = False
    return tg_ok, fb_ok


def send(category: str, telegram: bool = True, facebook: bool = True) -> bool:
    """Toute publication part avec une image. False = échec à retenter."""
    if category == "poster":
        return send_poster(telegram=telegram, facebook=facebook)
    if category == "fb_club":
        return send_facebook_community()
    if category in ("promo_joueur", "bonus"):
        return send_promo(category, telegram=telegram, facebook=facebook)
    if category == "matchs_du_jour":
        return send_match_slate(telegram=telegram, facebook=facebook)
    if category in ("prono_du_jour", "gros_match"):
        return send_tips_slate(category, telegram=telegram, facebook=facebook)
    return send_promo(category, telegram=telegram, facebook=facebook)


def _slate_meta() -> dict:
    partners = CONFIG.get("partners") or {}
    bw = partners.get("betwinner") or {}
    return {
        "brand": CONFIG.get("brand_name") or "BetandWin",
        "footer": (CONFIG.get("responsible_gambling_footer") or "").strip(),
        "promo_code": bw.get("promo_code") or CONFIG.get("promo_code") or "",
    }


def send_facebook_community() -> bool:
    """Facebook : les matchs du jour, un championnat par post."""
    return send_match_slate(telegram=False, facebook=True)


def bot_timezone_name(config: dict | None = None) -> str:
    """Fuseau du bot (heure de Lomé par défaut)."""
    cfg = CONFIG if config is None else config
    return str(cfg.get("timezone") or "Africa/Lome")


def matchs_du_jour_slot(config: dict | None = None) -> dict | None:
    """Créneau quotidien du programme des matchs (08:00 Africa/Lome)."""
    cfg = CONFIG if config is None else config
    for slot in cfg.get("schedule") or []:
        if slot.get("category") == "matchs_du_jour":
            return dict(slot)
    return None


def programme_spacing_minutes(config: dict | None = None) -> float:
    """Écart en minutes entre deux championnats. Défaut : 3 min (comme Facebook)."""
    cfg = CONFIG if config is None else config
    mdj = cfg.get("matchs_du_jour") or {}
    if mdj.get("minutes_between_competitions") is not None:
        return max(0.0, float(mdj["minutes_between_competitions"]))
    fb = cfg.get("facebook") or {}
    return max(0.0, float(fb.get("min_minutes_between_posts", 3) or 3))


def programme_max_competitions_per_run(config: dict | None = None) -> int:
    """Combien de championnats partir au plus sur un tick (timeout Actions / FB)."""
    cfg = CONFIG if config is None else config
    mdj = cfg.get("matchs_du_jour") or {}
    if mdj.get("max_competitions_per_run") is not None:
        return max(1, int(mdj["max_competitions_per_run"]))
    fb = cfg.get("facebook") or {}
    return max(1, int(fb.get("max_posts_per_run", 4) or 4))


def slot_is_due(
    slot: dict,
    now: datetime,
    rec_state: dict,
    *,
    grace_hours: float | None = None,
) -> bool:
    """True si le créneau récurrent doit partir maintenant (heure locale du bot)."""
    hours = slot_grace_hours(slot) if grace_hours is None else grace_hours
    key = f"{slot.get('time')}|{slot.get('category')}"
    today = now.strftime("%Y-%m-%d")
    if _recurring_already_done(slot, rec_state, today):
        return False
    try:
        slot_dt = datetime.strptime(f"{today} {slot['time']}", "%Y-%m-%d %H:%M")
    except (KeyError, TypeError, ValueError):
        return False
    if now < slot_dt:
        return False
    if (now - slot_dt).total_seconds() > float(hours) * 3600:
        return False
    return True


def _programme_started_today(day: str) -> bool:
    state = _programme_state(day)
    return bool(state.get("telegram") or state.get("facebook"))


def _programme_state(day: str) -> dict[str, list[str]]:
    """Championnats déjà publiés ce jour-là, par canal."""
    empty = {"telegram": [], "facebook": []}
    if not PROGRAMME_STATE_PATH.exists():
        return empty
    try:
        data = json.loads(PROGRAMME_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return empty
    if data.get("date") != day:
        return empty
    legacy = [str(key) for key in data.get("posted") or []]
    return {
        "telegram": [str(key) for key in data.get("telegram") or legacy],
        "facebook": [str(key) for key in data.get("facebook") or legacy],
    }


def _programme_done(day: str, channel: str) -> set[str]:
    return set(_programme_state(day).get(channel) or [])


def _mark_programme_done(day: str, key: str, channel: str) -> None:
    state = _programme_state(day)
    posted = set(state.get(channel) or [])
    posted.add(key)
    state[channel] = sorted(posted)
    PROGRAMME_STATE_PATH.write_text(
        json.dumps({"date": day, **state}, indent=2),
        encoding="utf-8",
    )


def _programme_has_remaining(
    groups: list[dict],
    day: str,
    *,
    telegram: bool,
    facebook: bool,
) -> bool:
    """True s'il reste au moins un championnat à publier sur un canal demandé."""
    tg_done = _programme_done(day, "telegram") if telegram else set()
    fb_done = _programme_done(day, "facebook") if facebook else set()
    for group in groups:
        if not (group.get("matches") or []):
            continue
        key = str(group.get("key") or group.get("stage") or "football")
        if telegram and key not in tg_done:
            return True
        if facebook and key not in fb_done:
            return True
    return False


def send_match_slate(
    *,
    telegram: bool = True,
    facebook: bool = True,
    sleep: Callable[[float], None] | None = None,
) -> bool:
    """Programme du jour : un post par compétition, espacés de quelques minutes.

    Les championnats sans match aujourd'hui sont ignorés (pas de post vide).
    Un tick envoie au plus ``max_competitions_per_run`` posts ; la suite part
    au passage suivant. ``sleep`` est injectable pour les tests.
    """
    pause = time.sleep if sleep is None else sleep
    if affiche_mod is None or predictions_engine is None:
        log.warning("Affiche programme indisponible — publication annulée.")
        return False
    groups = predictions_engine.slate_by_championship()
    if not groups:
        log.info("Aucun match aujourd'hui — programme non publié.")
        return True
    meta = _slate_meta()
    day = _now_local().strftime("%Y-%m-%d")
    for group in groups:
        first = (group.get("matches") or [None])[0] or {}
        if first.get("date"):
            day = str(first["date"])
            break
    tg_done = _programme_done(day, "telegram") if telegram else set()
    fb_done = _programme_done(day, "facebook") if facebook else set()
    failed = False
    posted_this_run = 0
    max_per_run = programme_max_competitions_per_run()
    gap_minutes = programme_spacing_minutes()
    for group in groups:
        key = str(group.get("key") or group.get("stage") or "football")
        stage = str(group.get("stage") or "Football")
        need_tg = telegram and key not in tg_done
        need_fb = facebook and key not in fb_done
        if not need_tg and not need_fb:
            continue
        matches = group.get("matches") or []
        text = predictions_engine.build_championship_matches_post(group)
        if not text or not matches:
            continue
        if posted_this_run and gap_minutes > 0:
            log.info(
                "Pause de %s min avant le prochain championnat (%s).",
                gap_minutes,
                stage,
            )
            pause(gap_minutes * 60.0)
        slate_id = f"programme-{day}-{key}"
        try:
            image_path = None
            if need_tg:
                image_path = affiche_mod.render_slate_affiche(
                    matches,
                    kind="programme",
                    title=stage,
                    subtitle="GMT",
                    brand=meta["brand"],
                    footer=meta["footer"],
                    promo_code=meta["promo_code"],
                    slate_id=slate_id,
                )
            fb_image = None
            if need_fb:
                fb_image = affiche_mod.render_slate_affiche(
                    matches,
                    kind="programme",
                    title=stage,
                    subtitle="GMT",
                    brand=meta["brand"],
                    footer="",
                    promo_code="",
                    slate_id=slate_id,
                    for_facebook=True,
                )
        except Exception as e:  # noqa: BLE001
            log.warning("Affiche programme %s KO (%s).", stage, e)
            failed = True
            continue
        if need_tg and image_path is None:
            log.warning("Affiche programme vide pour %s.", stage)
            failed = True
            continue
        if need_fb and fb_image is None:
            log.warning("Affiche Facebook vide pour %s.", stage)
            failed = True
            if not need_tg:
                continue
        try:
            tg_ok, fb_ok = _publish_channels(
                text,
                image_path=image_path,
                facebook_image=fb_image,
                telegram=need_tg,
                facebook=need_fb and fb_image is not None,
                log_label=f"matchs_du_jour:{key}",
            )
        except FacebookDeferred as e:
            # Telegram est déjà parti dans _publish_channels. Sans cette
            # marque, le tick suivant renverrait le même championnat.
            log.info("Programme Facebook reporté (%s).", e)
            if need_tg:
                _mark_programme_done(day, key, "telegram")
                tg_done.add(key)
            return False
        if need_tg and not tg_ok:
            return False
        if need_tg and tg_ok:
            _mark_programme_done(day, key, "telegram")
            tg_done.add(key)
        if need_fb and fb_image is not None and fb_ok:
            _mark_programme_done(day, key, "facebook")
            fb_done.add(key)
        elif need_fb and not fb_ok:
            return False
        log.info("Programme publié : %s (%s matchs).", stage, len(matches))
        posted_this_run += 1
        if (
            posted_this_run >= max_per_run
            and _programme_has_remaining(
                groups, day, telegram=telegram, facebook=facebook
            )
        ):
            log.info(
                "Programme : %s championnat(s) sur ce passage. La suite au prochain tick.",
                posted_this_run,
            )
            return False
    return not failed


def send_tips_slate(
    category: str = "prono_du_jour", *, telegram: bool = True, facebook: bool = True
) -> bool:
    """Tous les pronos du jour sur une seule affiche. Sans tip, affiche promo."""
    tips: list[dict] = []
    if predictions_engine is not None:
        try:
            tips = predictions_engine.public_tips_today()[:5]
        except Exception as e:  # noqa: BLE001
            log.warning("Tips du jour indisponibles (%s).", e)
    if not tips:
        text = build_message(category)
        if not text:
            log.warning("Aucun post pour la catégorie '%s'", category)
            return True
        return send_promo(category, telegram=telegram, facebook=facebook, text=text)
    need_tg = telegram and any(not tip.get("digest_telegram_at") for tip in tips)
    need_fb = facebook and any(not tip.get("digest_facebook_at") for tip in tips)
    if not need_tg and not need_fb:
        return True
    if affiche_mod is None or predictions_engine is None:
        log.warning("Affiche prono indisponible — publication annulée.")
        return False

    text = ""
    try:
        text = predictions_engine.build_daily_digest()
    except Exception as e:  # noqa: BLE001
        log.warning("Digest pronos indisponible (%s).", e)
    if not text:
        text = build_message(category)
    if not text:
        log.warning("Aucun texte pour les pronos du jour.")
        return True

    meta = _slate_meta()
    day = _now_local().strftime("%Y-%m-%d")
    try:
        image_path = None
        if need_tg:
            image_path = affiche_mod.render_slate_affiche(
                tips,
                kind="pronos",
                title="Pronos du jour",
                subtitle="GMT",
                brand=meta["brand"],
                footer=meta["footer"],
                promo_code=meta["promo_code"],
                slate_id=f"pronos-{day}",
            )
        fb_image = None
        if need_fb:
            fb_image = affiche_mod.render_slate_affiche(
                tips,
                kind="pronos",
                title="Pronos du jour",
                subtitle="GMT",
                brand=meta["brand"],
                footer="",
                promo_code="",
                slate_id=f"pronos-{day}",
                for_facebook=True,
            )
    except Exception as e:  # noqa: BLE001
        log.warning("Affiche pronos KO (%s).", e)
        return False
    if need_tg and image_path is None:
        log.warning("Affiche pronos vide — publication annulée.")
        return False
    if need_fb and fb_image is None:
        log.warning("Affiche Facebook pronos vide.")
        if not need_tg:
            return False
    try:
        tg_ok, fb_ok = _publish_channels(
            text,
            image_path=image_path,
            facebook_image=fb_image,
            telegram=need_tg,
            facebook=need_fb and fb_image is not None,
            log_label=category,
        )
    except FacebookDeferred as e:
        log.info("Pronos Facebook reportés (%s).", e)
        if need_tg and predictions_engine is not None:
            for tip in tips:
                predictions_engine.mark_digest_posted(str(tip.get("id") or ""), "telegram")
        return False
    if need_tg and not tg_ok:
        return False
    for tip in tips:
        tip_id = str(tip.get("id") or "")
        if need_tg and tg_ok:
            predictions_engine.mark_digest_posted(tip_id, "telegram")
        if need_fb and fb_image is not None and fb_ok:
            predictions_engine.mark_digest_posted(tip_id, "facebook")
    if need_fb and fb_image is not None and not fb_ok:
        log.warning("Pronos du jour : Facebook non publié — nouvel essai au prochain tick.")
        return False
    log.info("Pronos du jour publiés sur une affiche (%s).", len(tips))
    return True


def _promo_affiche_payload(category: str) -> dict:
    """Données pour l'affiche promo (1xBet + BetWinner, code BetWinner)."""
    code = CONFIG.get("promo_code", "")
    partners = CONFIG.get("partners") or {}
    bw = partners.get("betwinner") or {}
    if bw.get("promo_code"):
        code = bw["promo_code"]
    return {
        "id": f"promo-{category}",
        "brand": CONFIG.get("brand_name") or "BetandWin",
        "headline": "Bonus & inscription",
        "home": "1xBet",
        "away": "BetWinner",
        "when_label": "Offre du moment",
        "offer": "BONUS BIENVENUE",
        "tagline": "1xBet & BetWinner — inscris-toi avec le code",
        "promo_code": code,
        "footer_short": "",
    }


def send_promo(
    category: str = "promo_joueur",
    *,
    telegram: bool = True,
    facebook: bool = True,
    text: str | None = None,
) -> bool:
    """Publie une affiche promo. Sans image, rien n'est envoyé."""
    if text is None:
        text = build_message(category)
    if not text:
        log.warning("Aucun post pour la catégorie '%s'", category)
        return True
    if affiche_mod is None:
        log.warning("Affiche promo indisponible — publication annulée.")
        return False
    try:
        image_path = affiche_mod.render_promo_affiche(_promo_affiche_payload(category))
    except Exception as e:  # noqa: BLE001
        log.warning("Affiche promo indisponible (%s) — publication annulée.", e)
        return False
    if facebook:
        log.info(
            "Facebook promo ignorée : une affiche sans match ne part pas."
        )
    tg_ok, _fb_ok = _publish_channels(
        text,
        image_path=image_path,
        facebook_image=None,
        telegram=telegram,
        facebook=False,
        log_label=category,
    )
    return tg_ok


def _poster_caption(raw: str, campaign: str = "poster") -> str:
    """Formate la légende poster avec liens trackés (1xBet + BetWinner)."""
    tokens = {**_affiliate_tokens("telegram", campaign), **_match_copy_tokens()}
    try:
        return raw.format(**tokens)
    except Exception:
        return raw


def send_poster(*, telegram: bool = True, facebook: bool = True) -> bool:
    """Envoie un poster (image + légende). Facebook ne reçoit pas une carte sans match."""
    if facebook and not telegram:
        return send_facebook_community()
    if not POSTERS:
        log.warning("Aucun poster défini dans posters.json — repli affiche promo.")
        return send_promo("promo_joueur", telegram=telegram, facebook=facebook)
    rot = _load_rotation()
    idx = (rot.get("poster", -1) + 1) % len(POSTERS)
    rot["poster"] = idx
    _save_rotation(rot)
    poster = POSTERS[idx]
    image_path = POSTER_DIR / poster["file"]
    caption = _poster_caption(poster.get("caption", ""), campaign=f"poster-{idx}")

    if not image_path.is_file():
        log.warning("Poster manquant %s — génération affiche promo.", image_path.name)
        if affiche_mod is None:
            log.warning("Affiche promo indisponible — publication poster annulée.")
            return False
        try:
            image_path = affiche_mod.render_promo_affiche(
                {**_promo_affiche_payload("poster"), "id": f"poster-fallback-{idx}"}
            )
        except Exception as e:  # noqa: BLE001
            log.warning("Affiche promo KO (%s) — publication poster annulée.", e)
            return False

    if facebook:
        log.info("Facebook poster ignoré : une affiche sans match ne part pas.")
    tg_ok, _fb_ok = _publish_channels(
        caption,
        image_path=image_path,
        facebook_image=None,
        telegram=telegram,
        facebook=False,
        log_label=f"poster:{image_path.name}",
    )
    return tg_ok


# ---------------------------------------------------------------------------
# Moteur de campagne datée
# ---------------------------------------------------------------------------
# Au-delà de ce délai, un élément manqué (bot éteint) est marqué comme envoyé
# sans être posté, pour éviter un déversement de posts périmés au redémarrage.
GRACE_HOURS = 6
# Pronos 09:00 : un cron un peu en retard vaut mieux qu'une journée sans tips.
# Programme 08:00 : publication uniquement entre 08:00 et 10:00 (Lomé).
MORNING_GRACE_HOURS = 10.0
PROGRAMME_GRACE_HOURS = 2.0


def slot_grace_hours(slot: dict) -> float:
    """Fenêtre de rattrapage du créneau (heures après l'horaire prévu)."""
    if slot.get("category") == "matchs_du_jour":
        return PROGRAMME_GRACE_HOURS
    if slot.get("category") == "prono_du_jour":
        return MORNING_GRACE_HOURS
    return float(GRACE_HOURS)


def in_programme_window(now: datetime | None = None) -> bool:
    """True entre 08:00 et 10:00 Africa/Lome (fenêtre max du programme).

    ``programme.yml`` s'arrête à la même minute : après 10:00 le job ne
    tourne plus à vide.
    """
    current = _now_local() if now is None else now
    minutes = current.hour * 60 + current.minute
    return 8 * 60 <= minutes <= 10 * 60


def _recurring_already_done(slot: dict, rec_state: dict, today: str) -> bool:
    """True si le créneau est réellement clos aujourd'hui.

    Une marque récurrente seule ne suffit pas pour le programme : le cron a
    déjà tagué 08:00 comme envoyé sans aucun championnat (grâce trop courte
    ou job annulé). ``programme_state`` est la source de vérité.
    """
    key = f"{slot.get('time')}|{slot.get('category')}"
    marked = rec_state.get(key) == today
    if slot.get("category") != "matchs_du_jour":
        return marked
    if not _programme_started_today(today):
        return False
    if not marked:
        return False
    return not _programme_still_has_work(today)


def _programme_still_has_work(today: str) -> bool:
    """True s'il reste au moins un championnat du jour à publier."""
    if predictions_engine is None:
        return False
    try:
        groups = predictions_engine.slate_by_championship()
    except Exception:
        return False
    if not groups:
        return False
    return _programme_has_remaining(groups, today, telegram=True, facebook=True)


def _load_state() -> set:
    if STATE_PATH.exists():
        try:
            return set(json.loads(STATE_PATH.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def _save_state(sent: set) -> None:
    STATE_PATH.write_text(json.dumps(sorted(sent)), encoding="utf-8")


def _load_recurring_state() -> dict:
    """État du planning récurrent : {slot_key: 'YYYY-MM-DD' du dernier envoi}."""
    if RECURRING_STATE_PATH.exists():
        try:
            return json.loads(RECURRING_STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_recurring_state(state: dict) -> None:
    RECURRING_STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _load_updates_state() -> dict:
    if UPDATES_STATE_PATH.exists():
        try:
            return json.loads(UPDATES_STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_updates_state(state: dict) -> None:
    UPDATES_STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _item_id(index: int, item: dict) -> str:
    return f"{index}|{item['datetime']}"


def _now_local():
    return datetime.now(ZoneInfo(bot_timezone_name())).replace(tzinfo=None)


def _send_campaign_item(item: dict) -> bool:
    if item.get("type") == "poster":
        file_name = item["file"]
        image_path = POSTER_DIR / file_name
        caption = item.get("caption") or _caption_for(file_name)
        if not image_path.is_file():
            log.warning("Campagne poster %s sans fichier — publication annulée.", file_name)
            return False
        ok = _post_photo(image_path, caption)
        if ok:
            log.info("Campagne [poster] %s publié", file_name)
            log.info("Facebook campagne ignorée : une affiche sans match ne part pas.")
        return ok

    text = item.get("text", "")
    if not text:
        return False
    if affiche_mod is None:
        log.warning("Campagne sans image — publication annulée.")
        return False
    try:
        image_path = affiche_mod.render_promo_affiche(
            {**_promo_affiche_payload("campaign"), "id": f"campaign-{item.get('datetime', 'item')}"}
        )
    except Exception as e:  # noqa: BLE001
        log.warning("Affiche campagne KO (%s) — publication annulée.", e)
        return False
    ok = _post_photo(image_path, text)
    if ok:
        log.info("Campagne [image] %s publié", item.get("datetime"))
        log.info("Facebook campagne ignorée : une affiche sans match ne part pas.")
    return ok


def run_campaign_tick(sent: set) -> None:
    """Publie les éléments de campagne arrivés à échéance (une seule fois)."""
    now = _now_local()
    for index, item in enumerate(CAMPAIGN):
        item_id = _item_id(index, item)
        if item_id in sent:
            continue
        due = datetime.strptime(item["datetime"], "%Y-%m-%d %H:%M")
        if now < due:
            continue
        # Trop en retard (bot éteint longtemps) : on ne poste pas un post périmé.
        if (now - due).total_seconds() > GRACE_HOURS * 3600:
            log.info("Campagne %s ignoré (périmé de plus de %sh)", item["datetime"], GRACE_HOURS)
            sent.add(item_id)
            _save_state(sent)
            continue
        if _send_campaign_item(item):
            sent.add(item_id)
            _save_state(sent)


def run_recurring_tick(rec_state: dict) -> None:
    """Publie les créneaux récurrents du jour arrivés à échéance (un seul par jour).

    Conçu pour le mode one-shot (GitHub Actions, cron) : au lieu de s'appuyer sur
    la librairie `schedule` qui suppose un processus permanent, on compare l'heure
    courante aux créneaux du jour et on déduplique via l'état persisté.
    """
    now = _now_local()
    today = now.strftime("%Y-%m-%d")
    for slot in CONFIG.get("schedule", []):
        key = f"{slot['time']}|{slot['category']}"
        if _recurring_already_done(slot, rec_state, today):
            continue  # déjà publié aujourd'hui
        try:
            slot_dt = datetime.strptime(f"{today} {slot['time']}", "%Y-%m-%d %H:%M")
        except (KeyError, TypeError, ValueError):
            continue
        use_tg = bool(slot.get("telegram", True))
        use_fb = bool(slot.get("facebook", True))
        if not use_tg and not use_fb:
            rec_state[key] = today
            _save_recurring_state(rec_state)
            continue
        # Trop en retard (cron sauté) : on marque sans publier.
        # Le programme 08:00 n'est plus dû après 10:00.
        grace = slot_grace_hours(slot)
        expired = now >= slot_dt and (now - slot_dt).total_seconds() > grace * 3600
        if expired and not slot_is_due(slot, now, rec_state, grace_hours=grace):
            log.info("Récurrent %s ignoré (périmé de plus de %sh)", key, grace)
            rec_state[key] = today
            _save_recurring_state(rec_state)
            continue
        if not slot_is_due(slot, now, rec_state, grace_hours=grace):
            continue
        posted_before = facebook.posts_this_run() if facebook is not None else 0
        if send(slot["category"], telegram=use_tg, facebook=use_fb):
            rec_state[key] = today
            _save_recurring_state(rec_state)
        else:
            log.warning("Créneau %s non marqué — nouvel essai au prochain tick.", key)
        if facebook is not None and facebook.posts_this_run() > posted_before:
            log.info(
                "Un post Facebook sur ce passage. Les autres créneaux attendent le prochain tick."
            )
            break


def test_facebook() -> None:
    """Publie UN post de test sur la page Facebook et affiche le résultat brut.

    Sert à valider le token / les permissions. Contrairement à publish_facebook,
    on laisse remonter l'erreur détaillée de l'API pour faciliter le diagnostic.
    """
    if facebook is None:
        raise SystemExit("Module facebook indisponible.")
    fb_cfg = CONFIG.get("facebook", {})
    page_id = fb_cfg.get("page_id", "")
    if not page_id or page_id.startswith("TON_ID"):
        raise SystemExit("page_id non configuré dans config.json.")

    tokens = _affiliate_tokens("facebook", "test")
    url = tokens.get("telegram_channel_url", "")
    message = (
        "Arsenal vs Chelsea\n"
        "Premier League · aujourd'hui\n\n"
        f"La suite des matchs : {url}"
    )
    if affiche_mod is None:
        raise SystemExit("Affiche indisponible — pas de publication Facebook sans image.")
    try:
        image_path = affiche_mod.render_slate_affiche(
            [
                {
                    "home": "Arsenal",
                    "away": "Chelsea",
                    "time": "20:00",
                    "stage": "Premier League",
                }
            ],
            kind="programme",
            title="Premier League",
            subtitle="GMT",
            brand=CONFIG.get("brand_name") or "BetandWin",
            slate_id="facebook-test",
            for_facebook=True,
        )
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"Affiche de test indisponible ({e}) — pas de publication sans image.")
    if image_path is None:
        raise SystemExit("Affiche de test vide — pas de publication sans match.")
    try:
        res = facebook.post_photo(page_id, image_path, message)
        log.info("✅ Post Facebook publié ! Réponse API : %s", res)
    except Exception as e:
        resp = getattr(e, "response", None)
        if resp is not None:
            log.error("❌ Échec Facebook : %s | Détail API : %s", e, resp.text)
        else:
            log.error("❌ Échec Facebook : %s", e)
        raise SystemExit(1)


# ---------------------------------------------------------------------------
# Réception de photos envoyées au bot -> génération IA -> canal + Facebook
# ---------------------------------------------------------------------------
def _explicit_admin_ids() -> set:
    """IDs autorisés définis à la main : env ADMIN_USER_IDS (ids séparés par des
    virgules) et/ou config photo_intake.admin_user_ids. Sert de source fiable si
    getChatAdministrators échoue ou ne renvoie pas ton compte."""
    ids = set()
    env = os.environ.get("ADMIN_USER_IDS", "")
    for tok in env.replace(";", ",").split(","):
        tok = tok.strip()
        if tok.isdigit():
            ids.add(int(tok))
    for v in CONFIG.get("photo_intake", {}).get("admin_user_ids", []):
        try:
            ids.add(int(v))
        except (TypeError, ValueError):
            continue
    return ids


def _authorized_user_ids() -> set:
    """IDs Telegram autorisés à faire publier le bot via photo.

    = admins du canal (récupérés via l'API) ∪ allow-list explicite. L'allow-list
    garantit que la réception fonctionne même si l'appel API échoue.
    Empêche que n'importe qui envoyant une photo au bot ne publie sur le canal.
    """
    explicit = _explicit_admin_ids()
    channel = set()
    try:
        r = requests.get(
            TG_GET_CHAT_ADMINS, params={"chat_id": CONFIG["channel_id"]}, timeout=20
        )
        r.raise_for_status()
        admins = r.json().get("result", [])
        channel = {a["user"]["id"] for a in admins if not a["user"].get("is_bot")}
    except requests.RequestException as e:
        log.error("Impossible de récupérer les admins du canal : %s", e)
        if getattr(e, "response", None) is not None:
            log.error("Réponse Telegram : %s", e.response.text)

    ids = explicit | channel
    log.info(
        "Autorisés à publier via photo : %s (admins canal=%s, allow-list=%s)",
        ids or "aucun", channel or "—", explicit or "—",
    )
    return ids


def _download_telegram_photo(file_id: str) -> "Path | None":
    """Télécharge une photo Telegram à partir de son file_id. Renvoie le chemin local."""
    try:
        r = requests.get(TG_GET_FILE, params={"file_id": file_id}, timeout=20)
        r.raise_for_status()
        file_path = r.json()["result"]["file_path"]
        content = requests.get(f"{TG_FILE_API}/{file_path}", timeout=60)
        content.raise_for_status()
    except (requests.RequestException, KeyError) as e:
        log.error("Échec du téléchargement de la photo %s : %s", file_id, e)
        return None

    INBOX_DIR.mkdir(exist_ok=True)
    suffix = Path(file_path).suffix or ".jpg"
    dest = INBOX_DIR / f"{file_id}{suffix}"
    dest.write_bytes(content.content)
    return dest


def _generic_promo_caption() -> str:
    """Légende promo posée (repli quand l'IA est indisponible)."""
    footer = CONFIG.get("responsible_gambling_footer", "")
    tokens = {**_affiliate_tokens("telegram", "photo"), **_match_copy_tokens()}
    c1 = tokens.get("cta_line_1") or f"1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    hook = tokens.get("match_hook") or "le prochain coup d’envoi"
    lines = [
        f"Nouveau compte avant {hook}.",
        "",
        "Inscription ~2 minutes. Devise XOF. Mobile Money selon le pays.",
        "1xBet et BetWinner : compare la cote sur le même marché.",
        f"Code BetWinner : {tokens.get('promo_code', '')}",
        "",
        c1,
        c2,
        "",
        f"Pronos : {tokens.get('telegram_channel_url', '')}",
    ]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)


def _caption_for_user_photo(user_text: str, image_path: "Path | None" = None) -> str:
    """Légende d'une photo reçue : d'abord lecture de l'affiche (vision), puis repli.

    - generate_caption=true : vision (équipes + cotes) → post pro. Si échec,
      consigne admin via IA, sinon légende posée (calendrier réel si possible).
    - generate_caption=false : le texte de l'admin EST la légende publiée.
    """
    cfg = CONFIG.get("photo_intake", {})
    generate = cfg.get("generate_caption", True)
    read_image = cfg.get("read_image", True)

    if generate and generator is not None and read_image and image_path is not None:
        try:
            caption = generator.generate_from_image(image_path, user_text)
            if generator.is_publishable_post(caption):
                return caption
            raise RuntimeError("légende vision non publiable")
        except Exception as e:
            log.warning("Lecture affiche indisponible (%s) — repli texte.", e)

    if generate and generator is not None:
        try:
            if user_text.strip():
                caption = generator.generate_custom(user_text)
                if generator.is_publishable_post(caption):
                    return caption
                raise RuntimeError("légende IA non publiable")
        except Exception as e:
            log.warning("Génération IA indisponible (%s) — repli légende posée.", e)
        if user_text.strip():
            footer = CONFIG.get("responsible_gambling_footer", "")
            tokens = _affiliate_tokens("telegram", "photo")
            c1 = tokens.get("cta_line_1") or ""
            c2 = tokens.get("cta_line_2") or ""
            parts = [user_text.strip(), "", c1, c2]
            if footer:
                parts += ["", footer]
            return _tg_caption("\n".join(p for p in parts if p is not None))
        return _generic_promo_caption()

    footer = CONFIG.get("responsible_gambling_footer", "")
    parts = [user_text.strip()] if user_text.strip() else []
    if footer:
        parts += ["", footer]
    return "\n".join(parts) or _generic_promo_caption()


def _publish_user_photo(image_path: Path, user_text: str) -> None:
    """Photo admin sur Telegram. Facebook reçoit une carte club, pas la capture bookmaker."""
    caption = _caption_for_user_photo(user_text, image_path=image_path)
    if _post_photo(image_path, caption):
        log.info("Photo reçue publiée sur le canal %s", CONFIG["channel_id"])
        log.info("Facebook photo reçue ignorée : une affiche sans match ne part pas.")


def process_incoming(state: dict) -> None:
    """Relève les photos envoyées au bot (depuis le dernier tick) et les publie.

    Conçu pour le mode cron : on interroge getUpdates avec un offset persisté,
    on ne traite que les photos venant d'un admin du canal, puis on confirme
    les updates pour ne pas les retraiter.
    """
    cfg = CONFIG.get("photo_intake", {})
    if not cfg.get("enabled"):
        return

    # Sécurité : on détermine d'abord qui a le droit de publier. Si on n'y arrive
    # pas (réseau/API), on s'abstient totalement pour ne JAMAIS publier sur ordre
    # d'un inconnu — on réessaiera au prochain tick (offset non consommé).
    authorized = _authorized_user_ids()
    if not authorized:
        log.warning("Liste d'admins vide/indisponible — réception de photos ignorée ce tick.")
        return

    offset = state.get("last_update_id", 0)
    params = {"timeout": 0, "allowed_updates": json.dumps(["message"])}
    if offset:
        params["offset"] = offset + 1
    try:
        r = requests.get(TG_GET_UPDATES, params=params, timeout=30)
        r.raise_for_status()
        updates = r.json().get("result", [])
    except requests.RequestException as e:
        log.error("getUpdates a échoué : %s", e)
        return

    if not updates:
        log.info("Aucune nouvelle photo à traiter (getUpdates vide).")
        return

    log.info("%d update(s) reçue(s) à examiner.", len(updates))
    for upd in updates:
        state["last_update_id"] = upd["update_id"]
        _save_updates_state(state)

        msg = upd.get("message") or {}
        sender = (msg.get("from") or {}).get("id")

        # On accepte la photo compressée OU un fichier image envoyé « en document ».
        file_id = None
        if msg.get("photo"):
            file_id = msg["photo"][-1]["file_id"]  # la plus grande taille
        else:
            doc = msg.get("document") or {}
            if str(doc.get("mime_type", "")).startswith("image/"):
                file_id = doc.get("file_id")

        if not file_id:
            if sender in authorized and (msg.get("text") or msg.get("document")):
                log.info("Message non-image de l'admin %s ignoré (envoie une PHOTO).", sender)
            continue

        if sender not in authorized:
            log.warning("Photo ignorée : l'expéditeur %s n'est pas autorisé.", sender)
            continue

        user_text = msg.get("caption", "") or ""
        log.info("Photo reçue de %s (légende: %r) — traitement…", sender, user_text[:60])

        image_path = _download_telegram_photo(file_id)
        if image_path is None:
            continue
        _publish_user_photo(image_path, user_text)


def test_generation() -> None:
    """Teste la génération IA (utile pour vérifier les modèles OpenRouter)."""
    if generator is None:
        raise SystemExit("Module generator indisponible.")
    log.info("Test de génération IA…")
    text = generator.generate_custom(
        "Attire de nouveaux joueurs autour des matchs amicaux, gros bonus 200%"
    )
    log.info("✅ Post généré :\n%s", text)


def test_image_caption(image_path: str) -> None:
    """Analyse une affiche en local et affiche la légende — ne publie rien."""
    if generator is None:
        raise SystemExit("Module generator indisponible.")
    path = Path(image_path)
    if not path.is_file():
        raise SystemExit(f"Image introuvable : {path}")
    if not os.environ.get("OPENROUTER_API_KEY"):
        log.warning("OPENROUTER_API_KEY absente — encodage image seulement, pas d’appel vision.")
        data_url = generator._image_data_url(path)
        log.info("Image encodée (%s caractères). Vision non appelée.", len(data_url))
        print("Clé OpenRouter absente : pas d’analyse vision. L’encodage image est OK.")
        return
    log.info("Analyse affiche (vision) : %s", path)
    text = generator.generate_from_image(path)
    log.info("Légende (non publiée) :\n%s", text)
    print(text)


def diag_facebook() -> None:
    """Diagnostique le token Facebook (type, identité, permissions, accès page)."""
    if facebook is None:
        raise SystemExit("Module facebook indisponible.")
    page_id = CONFIG.get("facebook", {}).get("page_id", "")
    if not page_id or page_id.startswith("TON_ID"):
        raise SystemExit("page_id non configuré dans config.json.")
    facebook.diagnose(page_id)


def _run_predictions_pipeline() -> None:
    """Veille → prono Telegram → validation → stats Facebook (chaque match)."""
    if predictions_engine is None:
        log.warning("Module predictions indisponible — pipeline pronos ignoré.")
        return
    if not CONFIG.get("predictions", {}).get("enabled", True):
        return

    def post_fb(caption: str, image_path: Path = None) -> None:
        publish_facebook(caption, image_path=image_path, immediate=True)

    result = predictions_engine.run_prediction_cycle(
        post_photo=_post_photo,
        post_text=None,
        post_facebook=post_fb,
    )
    log.info(
        "Pipeline pronos : %s nouveau(x) TG · %s stats/résultats → Facebook",
        result.get("new_tips"),
        result.get("validated_to_facebook"),
    )


def _run_validate_tips_pipeline() -> None:
    """Valide les pronos terminés et publie les wins immédiatement (sans créer de tips)."""
    if predictions_engine is None:
        return
    if not CONFIG.get("predictions", {}).get("enabled", True):
        return

    def post_fb(caption: str, image_path: Path = None) -> None:
        publish_facebook(caption, image_path=image_path, immediate=True)

    promoted = predictions_engine.validate_and_promote(
        post_facebook=post_fb,
        post_photo=_post_photo,
    )
    if promoted:
        log.info("Validation pronos express : %s win(s) → Facebook", len(promoted))


def _run_scores_pipeline() -> None:
    """Pipeline résultats temps réel : pronos gagnants d'abord, puis stats de chaque match."""
    if facebook is not None:
        facebook.reset_run_pace()
    _run_validate_tips_pipeline()
    _run_match_stats_pipeline(dry_run=False)


def _run_match_stats_pipeline(*, dry_run: bool = False) -> None:
    """Stats ESPN de chaque match terminé (hors pronos déjà postés)."""
    if match_stats_engine is None:
        log.warning("Module match_stats indisponible — stats matchs ignorées.")
        return
    if not CONFIG.get("match_stats", {}).get("enabled", True):
        return

    def post_fb(caption: str, image_path: Path = None) -> None:
        publish_facebook(caption, image_path=image_path, immediate=True)

    result = match_stats_engine.publish_finished_match_stats(
        post_photo=_post_photo,
        post_text=None,
        post_facebook=None if dry_run else post_fb,
        dry_run=dry_run,
    )
    log.info(
        "Stats matchs : %s candidat(s) · TG=%s · FB=%s%s",
        result.get("candidates"),
        result.get("posted_telegram"),
        result.get("posted_facebook"),
        " (dry-run)" if dry_run else "",
    )
    for line in result.get("dry_run") or []:
        log.info("  • %s", line)


def _run_odds_pipeline(*, force: bool = False) -> None:
    """Cache cotes ESPN (+ The Odds API si ODDS_API_KEY) pour le site."""
    if odds_engine is None:
        log.warning("Module odds indisponible — cotes site ignorées.")
        return
    if not CONFIG.get("odds", {}).get("enabled", True):
        return
    try:
        cache = odds_engine.refresh_odds(force=force, persist=True)
        log.info("Cotes site : %s match(s) en cache.", len(cache.get("matches") or {}))
    except Exception as e:  # noqa: BLE001
        log.warning("Collecte cotes ignorée : %s", e)


def _run_weekly_recap(*, force: bool = False) -> None:
    if recap_engine is None:
        log.warning("Module recap indisponible.")
        return

    def post_fb(caption: str, image_path: Path = None) -> None:
        publish_facebook(caption, image_path=image_path, ignore_run_budget=True)

    result = recap_engine.publish_weekly_recap(
        post_photo=_post_photo,
        post_facebook=post_fb,
        force=force,
        with_tiktok=True,
    )
    log.info("Récap hebdo : %s", result)


def _seed_demo_wins() -> None:
    """Injecte des wins fictifs pour tester récap + TikTok."""
    tips_path = BASE_DIR / "state" / "tips.json"
    now = _now_local()
    demos = [
        {
            "id": "demo-win-1",
            "competition": "Premier League",
            "home": "Arsenal",
            "away": "Chelsea",
            "selection_label": "Plus de 2.5 buts",
            "score_label": "Arsenal 3-1 Chelsea",
            "result": "won",
            "status": "won",
            "validated_at": now.strftime("%Y-%m-%d %H:%M"),
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "date": now.strftime("%Y-%m-%d"),
        },
        {
            "id": "demo-win-2",
            "competition": "Ligue 1",
            "home": "PSG",
            "away": "Lyon",
            "selection_label": "Victoire PSG",
            "score_label": "PSG 2-0 Lyon",
            "result": "won",
            "status": "won",
            "validated_at": (now.replace(hour=max(now.hour - 2, 0))).strftime("%Y-%m-%d %H:%M"),
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "date": now.strftime("%Y-%m-%d"),
        },
        {
            "id": "demo-win-3",
            "competition": "Ligue des Champions",
            "home": "Real Madrid",
            "away": "Bayern",
            "selection_label": "Les deux équipes marquent",
            "score_label": "Real Madrid 2-2 Bayern",
            "result": "won",
            "status": "won",
            "validated_at": now.strftime("%Y-%m-%d %H:%M"),
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "date": now.strftime("%Y-%m-%d"),
        },
        {
            "id": "demo-loss-1",
            "competition": "Serie A",
            "home": "Inter",
            "away": "Milan",
            "selection_label": "Match nul",
            "score_label": "Inter 1-0 Milan",
            "result": "lost",
            "status": "lost",
            "validated_at": now.strftime("%Y-%m-%d %H:%M"),
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "date": now.strftime("%Y-%m-%d"),
        },
    ]
    tips_path.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if tips_path.exists():
        try:
            existing = json.loads(tips_path.read_text(encoding="utf-8")).get("tips", [])
        except Exception:
            existing = []
    ids = {t.get("id") for t in existing}
    for d in demos:
        if d["id"] not in ids:
            existing.append(d)
    payload = {
        "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tips": existing,
    }
    tips_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log.info("Demo wins injectés (%d tips au total) → %s", len(existing), tips_path)


def run_programme_once() -> None:
    """Uniquement le programme par championnat (08:00–10:00), sans scores."""
    log.info("=== Programme du jour (mode --programme) ===")
    log.info(
        "Fuseau : %s | Heure : %s",
        CONFIG.get("timezone", "UTC"),
        _now_local().strftime("%Y-%m-%d %H:%M"),
    )
    if facebook is not None:
        facebook.reset_run_pace()
    if not in_programme_window():
        log.info("Hors fenêtre 08:00–10:00 — aucun programme publié.")
        return
    _run_recurring_if_idle()


def run_once() -> None:
    """Exécute UN tick du planificateur puis rend la main (mode cron/one-shot)."""
    log.info("=== Tick unique (mode --tick) ===")
    log.info("Fuseau : %s | Heure : %s",
             CONFIG.get("timezone", "UTC"), _now_local().strftime("%Y-%m-%d %H:%M"))
    if facebook is not None:
        facebook.reset_run_pace()

    morning = in_programme_window()
    if morning:
        # 08:00–10:00 : le programme part avant les scores, sinon un dump
        # ESPN mange la fenêtre et les posts arrivent après 10 h.
        _run_recurring_if_idle()
    else:
        # Scores d'abord hors fenêtre matin : un match de midi ne doit pas
        # attendre la veille pronos ni un dump à 17 h.
        _run_match_stats_pipeline()
        _run_predictions_pipeline()
        _run_odds_pipeline()
        _run_weekly_recap(force=False)
        _run_recurring_if_idle()

    if morning:
        _run_match_stats_pipeline()
        _run_predictions_pipeline()
        _run_odds_pipeline()
        _run_weekly_recap(force=False)

    # Photos envoyées au bot depuis le dernier tick (toujours traité).
    process_incoming(_load_updates_state())


def _run_recurring_if_idle() -> None:
    """Campagne datée d'abord, puis créneaux 08:00 / 09:00 / 16:00."""
    sent = _load_state()
    run_campaign_tick(sent)
    campaign_end = _campaign_end()
    if campaign_end is None or _now_local() > campaign_end:
        rec_state = _load_recurring_state()
        run_recurring_tick(rec_state)
    else:
        log.info(
            "Campagne encore active (jusqu'au %s) — planning récurrent en pause.",
            campaign_end.strftime("%Y-%m-%d %H:%M"),
        )


def _campaign_end() -> "datetime | None":
    if not CAMPAIGN:
        return None
    return max(datetime.strptime(i["datetime"], "%Y-%m-%d %H:%M") for i in CAMPAIGN)


def setup_schedule() -> None:
    for slot in CONFIG["schedule"]:
        schedule.every().day.at(slot["time"]).do(
            send,
            category=slot["category"],
            telegram=bool(slot.get("telegram", True)),
            facebook=bool(slot.get("facebook", True)),
        )
        log.info(
            "Planning récurrent : %s -> %s (tg=%s fb=%s)",
            slot["time"],
            slot["category"],
            slot.get("telegram", True),
            slot.get("facebook", True),
        )


def main() -> None:
    log.info("=== Bot Foot — Matchs amicaux démarré ===")
    log.info("Canal cible : %s", CONFIG["channel_id"])

    sent = _load_state()
    campaign_end = _campaign_end()
    setup_schedule()

    tz = CONFIG.get("timezone", "UTC")
    log.info("Fuseau : %s | Heure actuelle : %s", tz, _now_local().strftime("%Y-%m-%d %H:%M"))
    if campaign_end:
        log.info("Campagne active jusqu'au %s (%d posts programmés)",
                 campaign_end.strftime("%Y-%m-%d %H:%M"), len(CAMPAIGN))
    log.info("En attente. (Ctrl+C pour arrêter)")

    upd_state = _load_updates_state()
    last_pred = 0.0
    while True:
        # 0) Pipeline pronos toutes les ~15 min
        now_ts = time.time()
        if now_ts - last_pred >= 900:
            if facebook is not None:
                facebook.reset_run_pace()
            _run_match_stats_pipeline()
            _run_predictions_pipeline()
            _run_odds_pipeline()
            last_pred = now_ts
        # 1) La campagne datée a la priorité tant qu'elle n'est pas terminée.
        run_campaign_tick(sent)
        # 2) Le planning récurrent ne prend le relais qu'APRÈS la fin de la campagne,
        #    pour éviter de doubler les publications pendant le compte à rebours.
        if campaign_end is None or _now_local() > campaign_end:
            schedule.run_pending()
        # 3) Photos envoyées au bot -> génération + publication canal/Facebook.
        process_incoming(upd_state)
        time.sleep(20)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bot Telegram Foot — Matchs amicaux")
    parser.add_argument(
        "--tick",
        action="store_true",
        help="Exécute un seul tick puis quitte (pour cron / GitHub Actions).",
    )
    parser.add_argument(
        "--programme",
        action="store_true",
        help="Publie uniquement le programme 08:00–10:00 (pas de scores).",
    )
    parser.add_argument(
        "--test-fb",
        action="store_true",
        help="Publie un post de test sur Facebook pour valider le token.",
    )
    parser.add_argument(
        "--diag-fb",
        action="store_true",
        help="Diagnostique le token Facebook (type, permissions, accès page).",
    )
    parser.add_argument(
        "--intake",
        action="store_true",
        help="Relève uniquement les photos envoyées au bot et les publie.",
    )
    parser.add_argument(
        "--test-gen",
        action="store_true",
        help="Teste la génération IA et affiche le post (ne publie rien).",
    )
    parser.add_argument(
        "--test-image",
        metavar="PATH",
        help="Analyse une affiche (vision) et affiche la légende. Ne publie rien.",
    )
    parser.add_argument(
        "--predictions",
        action="store_true",
        help="Lance uniquement le pipeline pronos (TG + validation FB).",
    )
    parser.add_argument(
        "--match-stats",
        action="store_true",
        help="Publie les stats ESPN de chaque match terminé (hors pronos déjà postés).",
    )
    parser.add_argument(
        "--scores",
        action="store_true",
        help="Validation express des pronos terminés + publication immédiate des scores/stats.",
    )
    parser.add_argument(
        "--match-stats-dry",
        action="store_true",
        help="Liste les matchs éligibles aux stats sans publier.",
    )
    parser.add_argument(
        "--odds",
        action="store_true",
        help="Rafraîchit le cache cotes (ESPN + Odds API optionnelle) pour le site.",
    )
    parser.add_argument(
        "--test-affiche",
        action="store_true",
        help="Génère une affiche chic de démo (ne publie rien).",
    )
    parser.add_argument(
        "--test-stats",
        action="store_true",
        help="Génère une affiche stats (ESPN) de démo (ne publie rien).",
    )
    parser.add_argument(
        "--recap",
        action="store_true",
        help="Force le récap hebdo (TG + FB + vidéo TikTok).",
    )
    parser.add_argument(
        "--tiktok",
        action="store_true",
        help="Génère uniquement la vidéo TikTok du récap (ne publie pas).",
    )
    parser.add_argument(
        "--seed-demo-wins",
        action="store_true",
        help="Injecte 3 wins de démo dans state/tips.json (pour tester récap/TikTok).",
    )
    args = parser.parse_args()

    if args.seed_demo_wins:
        _seed_demo_wins()
    elif args.tiktok:
        if recap_engine is None or tiktok_engine is None:
            raise SystemExit("Modules recap/tiktok indisponibles.")
        stats = recap_engine.collect_week_stats()
        if stats["n_wins"] == 0:
            log.warning("Aucun win cette semaine — lance --seed-demo-wins d'abord.")
        path = tiktok_engine.render_weekly_tiktok(stats)
        log.info("Vidéo TikTok : %s", path)
    elif args.recap:
        _run_weekly_recap(force=True)
    elif args.test_affiche:
        if predictions_engine is None and affiche_mod is None:
            raise SystemExit("Module affiche/predictions indisponible.")
        demo = {
            "id": "demo-affiche",
            "competition": "Match amical clubs",
            "home": "Galatasaray",
            "away": "Venezia",
            "home_team_id": "432",
            "away_team_id": "17530",
            "home_logo": "https://a.espncdn.com/i/teamlogos/soccer/500/432.png",
            "away_logo": "https://a.espncdn.com/i/teamlogos/soccer/500/17530.png",
            "event_id": "401886548",
            "when_label": "Aujourd'hui · 18:00 GMT",
            "selection_label": "Victoire Galatasaray",
            "confidence": "prudente",
            "brand": "BetandWin",
            "promo_code": CONFIG.get("promo_code", "THD09"),
            "footer_short": "",
        }
        if predictions_engine is not None:
            path = predictions_engine.render_affiche(demo, won=False)
            path_w = predictions_engine.render_affiche({**demo, "result": "won"}, won=True)
        else:
            path = affiche_mod.render_tip_affiche(demo, won=False)
            path_w = affiche_mod.render_tip_affiche({**demo, "result": "won"}, won=True)
        promo_path = None
        if affiche_mod is not None:
            promo_path = affiche_mod.render_promo_affiche(_promo_affiche_payload("promo_joueur"))
        log.info("Affiches générées : %s | %s | promo=%s", path, path_w, promo_path)
    elif args.test_stats:
        if predictions_engine is None or affiche_mod is None:
            raise SystemExit("Modules predictions/affiche indisponibles.")
        demo_tip = {
            "id": "demo-stats",
            "event_id": "401886548",
            "source": "club.friendly",
            "competition": "Match amical clubs",
            "home": "Galatasaray",
            "away": "Venezia",
            "home_team_id": "432",
            "away_team_id": "17530",
            "selection_label": "Victoire Galatasaray",
            "confidence": "bonne",
            "brand": CONFIG.get("brand_name") or "BetandWin",
            "promo_code": CONFIG.get("promo_code", "THD09"),
            "footer_short": "",
            "result": "lost",
        }
        summary = predictions_engine._fetch_espn_summary(demo_tip)
        if not summary or not summary.get("stats"):
            raise SystemExit("Impossible de récupérer les stats ESPN de démo.")
        demo_tip["score_home"] = summary["score_home"]
        demo_tip["score_away"] = summary["score_away"]
        demo_tip["score_label"] = (
            f"{demo_tip['home']} {summary['score_home']}-{summary['score_away']} {demo_tip['away']}"
        )
        demo_tip["match_stats"] = summary["stats"]
        path = affiche_mod.render_stats_affiche(demo_tip)
        caption = predictions_engine._build_caption(demo_tip, for_facebook=False)
        log.info("Affiche stats : %s\n%s", path, caption)
    elif args.predictions:
        _run_predictions_pipeline()
    elif args.match_stats_dry:
        _run_match_stats_pipeline(dry_run=True)
    elif args.match_stats:
        _run_match_stats_pipeline(dry_run=False)
    elif args.scores:
        _run_scores_pipeline()
    elif args.odds:
        _run_odds_pipeline(force=True)
    elif args.test_gen:
        test_generation()
    elif args.test_image:
        test_image_caption(args.test_image)
    elif args.intake:
        process_incoming(_load_updates_state())
    elif args.diag_fb:
        diag_facebook()
    elif args.test_fb:
        test_facebook()
    elif args.programme:
        run_programme_once()
    elif args.tick:
        run_once()
    else:
        main()
