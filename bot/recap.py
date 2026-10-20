#!/usr/bin/env python3
"""Récap hebdomadaire des pronos validés (wins) — affiche + texte TG/FB."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from competitions import is_european_source

try:
    import affiche as affiche_mod
except Exception:  # pragma: no cover
    affiche_mod = None

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

log = logging.getLogger("foot-bot.recap")

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
TIPS_PATH = BASE_DIR / "state" / "tips.json"
RECAP_STATE_PATH = BASE_DIR / "state" / "recap_state.json"


def _cfg() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _tz() -> str:
    return _cfg().get("timezone", "Africa/Lome")


def _now() -> datetime:
    return datetime.now(ZoneInfo(_tz())).replace(tzinfo=None)


def week_key(d: datetime | None = None) -> str:
    d = d or _now()
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def week_bounds(d: datetime | None = None) -> tuple[datetime, datetime]:
    """Lundi 00:00 → dimanche 23:59:59 (semaine ISO locale)."""
    d = d or _now()
    monday = d - timedelta(days=d.weekday())
    start = monday.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=7) - timedelta(seconds=1)
    return start, end


def _load_tips() -> list[dict]:
    if not TIPS_PATH.exists():
        return []
    try:
        return json.loads(TIPS_PATH.read_text(encoding="utf-8")).get("tips", [])
    except Exception:
        return []


def _load_recap_state() -> dict:
    if not RECAP_STATE_PATH.exists():
        return {}
    try:
        return json.loads(RECAP_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_recap_state(state: dict) -> None:
    RECAP_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECAP_STATE_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _parse_tip_moment(tip: dict) -> datetime | None:
    for key in ("validated_at", "telegram_posted_at", "created_at"):
        raw = tip.get(key)
        if not raw:
            continue
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw[:16] if fmt.endswith("%H:%M") else raw[:10], fmt)
            except ValueError:
                continue
    if tip.get("date"):
        try:
            return datetime.strptime(tip["date"], "%Y-%m-%d")
        except ValueError:
            return None
    return None


def collect_week_stats(ref: datetime | None = None) -> dict[str, Any]:
    start, end = week_bounds(ref)
    tips = _load_tips()
    in_week = []
    for t in tips:
        moment = _parse_tip_moment(t)
        if moment is None:
            continue
        if start <= moment <= end:
            in_week.append(t)

    in_week = [
        t
        for t in in_week
        if not t.get("source") or is_european_source(t.get("source"))
    ]
    wins = [t for t in in_week if t.get("result") == "won" or t.get("status") == "won"]
    losses = [t for t in in_week if t.get("result") == "lost" or t.get("status") == "lost"]
    pending = [
        t
        for t in in_week
        if t.get("status") in {"posted_tg", "pending"} and t.get("result") is None
    ]
    settled = len(wins) + len(losses)
    hit_rate = round(100 * len(wins) / settled, 1) if settled else 0.0

    brand = _cfg().get("brand_name") or "BetandWin"
    promo_code = (
        (_cfg().get("partners") or {}).get("betwinner", {}).get("promo_code")
        or _cfg().get("promo_code")
        or ""
    )
    return {
        "week_key": week_key(ref or _now()),
        "start": start.strftime("%d/%m"),
        "end": end.strftime("%d/%m"),
        "brand": brand,
        "promo_code": promo_code,
        "total": len(in_week),
        "wins": wins,
        "losses": losses,
        "pending": pending,
        "n_wins": len(wins),
        "n_losses": len(losses),
        "n_pending": len(pending),
        "hit_rate": hit_rate,
        "highlights": wins[:5],
    }


def build_recap_caption(stats: dict[str, Any], *, for_facebook: bool = False) -> str:
    tokens = (
        affiliate_links.format_tokens(
            source="facebook" if for_facebook else "telegram",
            campaign=f"recap-{stats['week_key']}",
        )
        if affiliate_links is not None
        else {
            "registration_link": _cfg().get("registration_link", ""),
            "registration_link_secondary": _cfg().get("registration_link", ""),
            "promo_code": _cfg().get("promo_code", ""),
            "telegram_channel_url": _cfg().get("telegram_channel_url", ""),
        }
    )
    footer = (_cfg().get("responsible_gambling_footer") or "").strip()
    lines = [
        f"Récap semaine {stats['week_key']}",
        f"{stats['start']} → {stats['end']}",
        "",
        f"Validés : {stats['n_wins']}",
        f"Perdus : {stats['n_losses']}",
        f"En cours : {stats['n_pending']}",
        f"Taux de réussite : {stats['hit_rate']} %",
        "",
    ]
    if stats["highlights"]:
        lines.append("Tickets gagnants :")
        for t in stats["highlights"]:
            score = t.get("score_label") or ""
            lines.append(
                f"• {t.get('home')} vs {t.get('away')} — {t.get('selection_label', '')}"
                + (f" ({score})" if score else "")
            )
        lines.append("")
    else:
        lines += ["Pas de ticket gagnant cette semaine. On reste sur des mises courtes.", ""]

    if for_facebook:
        tg = tokens.get("telegram_channel_url", "")
        if tg:
            lines += [f"Pronos du canal : {tg}", ""]

    c1 = tokens.get("cta_line_1") or f"👉 1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"👉 BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    lines += [c1, c2]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)


def render_recap_affiche(stats: dict[str, Any], *, for_facebook: bool = False) -> Path | None:
    if affiche_mod is None:
        log.warning("Module affiche indisponible.")
        return None
    return affiche_mod.render_weekly_recap(stats, for_facebook=for_facebook)


def should_auto_publish(stats: dict[str, Any]) -> bool:
    """Dimanche à l'heure configurée uniquement (une fois), jamais toute la soirée."""
    cfg = _cfg().get("weekly_recap", {})
    if not cfg.get("enabled", True):
        return False
    now = _now()
    # weekday: Mon=0 … Sun=6
    publish_day = int(cfg.get("weekday", 6))  # dimanche
    publish_hour = int(cfg.get("hour", 18))
    # Fenêtre stricte = l'heure pile (ex. 18:00–18:59), pas « à partir de 18h »
    if now.weekday() != publish_day or now.hour != publish_hour:
        return False
    state = _load_recap_state()
    if state.get("last_week_key") == stats["week_key"]:
        return False
    # Au moins 1 prono settled ou 1 win pour éviter un recap vide inutile
    if stats["n_wins"] == 0 and stats["n_losses"] == 0 and not cfg.get("publish_if_empty", False):
        return False
    return True


def mark_published(week: str, *, telegram: bool, facebook: bool, video: str | None) -> None:
    state = _load_recap_state()
    state["last_week_key"] = week
    state["last_published_at"] = _now().strftime("%Y-%m-%d %H:%M")
    state["telegram"] = telegram
    state["facebook"] = facebook
    state["video_path"] = video
    _save_recap_state(state)


def publish_weekly_recap(
    *,
    post_photo: Callable[[Path, str], bool],
    post_facebook: Callable[[str, Path | None], None],
    force: bool = False,
    with_tiktok: bool = True,
) -> dict[str, Any]:
    """Génère + publie le récap (TG toujours, FB si wins, vidéo TikTok locale)."""
    stats = collect_week_stats()
    if not force and not should_auto_publish(stats):
        return {
            "status": "skipped",
            "week_key": stats["week_key"],
            "reason": "pas le créneau ou déjà publié / vide",
            "n_wins": stats["n_wins"],
        }

    affiche = render_recap_affiche(stats)
    affiche_fb = render_recap_affiche(stats, for_facebook=True)
    caption_tg = build_recap_caption(stats, for_facebook=False)
    caption_fb = build_recap_caption(stats, for_facebook=True)

    tg_ok = False
    if affiche is not None:
        tg_ok = post_photo(affiche, caption_tg[:1024])
    else:
        log.warning("Pas d'affiche récap — publication annulée (image obligatoire).")

    fb_ok = False
    cfg = _cfg().get("weekly_recap", {})
    if affiche_fb is not None and cfg.get("post_facebook", True) and (stats["n_wins"] > 0 or force):
        try:
            post_facebook(caption_fb, affiche_fb)
            fb_ok = True
        except Exception as e:  # noqa: BLE001
            name = type(e).__name__
            if name == "FacebookDeferred":
                log.info("Récap Facebook reporté (%s).", e)
            else:
                log.warning("Récap Facebook échoué : %s", e)
    elif cfg.get("post_facebook", True) and affiche_fb is None:
        log.warning("Récap Facebook ignoré : aucune image.")

    video_path = None
    if with_tiktok and cfg.get("generate_tiktok", True):
        try:
            import tiktok_video as tv

            video_path = str(tv.render_weekly_tiktok(stats))
        except Exception as e:  # noqa: BLE001
            log.warning("Vidéo TikTok non générée : %s", e)

    mark_published(stats["week_key"], telegram=tg_ok, facebook=fb_ok, video=video_path)
    return {
        "status": "published",
        "week_key": stats["week_key"],
        "n_wins": stats["n_wins"],
        "n_losses": stats["n_losses"],
        "hit_rate": stats["hit_rate"],
        "affiche": str(affiche) if affiche else None,
        "telegram": tg_ok,
        "facebook": fb_ok,
        "tiktok_video": video_path,
    }
