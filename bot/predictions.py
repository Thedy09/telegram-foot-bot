#!/usr/bin/env python3
"""
Moteur de pronostics :
  1) Veille matchs (fixtures.json multi-compétitions)
  2) Crée un prono (Telegram seulement avec affiche ; digest 09:00 illustré)
  3) Vérifie le résultat ESPN + stats boxscore (tirs, corners, fautes…)
  4) Facebook : affiche « PRONO VALIDÉ » seulement si le prono est gagné
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

try:
    import affiche as affiche_mod
except Exception:  # pragma: no cover
    affiche_mod = None

try:
    from facebook import FacebookDeferred
except Exception:  # pragma: no cover
    class FacebookDeferred(Exception):
        """Repli si le module facebook est indisponible."""

try:
    import links as affiliate_links
except Exception:  # pragma: no cover
    affiliate_links = None

from competitions import (
    is_european_source,
    is_friendly_source,
    is_stats_source,
    source_rank,
)
from match_stats import (
    fetch_espn_summary,
    status_is_final,
    status_is_not_played,
    still_in_extra_time,
    still_in_regulation_play,
)

log = logging.getLogger("foot-bot.predictions")

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
FIXTURES_PATH = BASE_DIR / "fixtures.json"
TIPS_PATH = BASE_DIR / "state" / "tips.json"


def _cfg() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _pred_cfg() -> dict:
    return _cfg().get("predictions", {})


def _tz() -> str:
    return _cfg().get("timezone", "Africa/Lome")


def _now() -> datetime:
    return datetime.now(ZoneInfo(_tz())).replace(tzinfo=None)


def _load_tips() -> list[dict]:
    if not TIPS_PATH.exists():
        return []
    try:
        data = json.loads(TIPS_PATH.read_text(encoding="utf-8"))
        return data.get("tips", [])
    except Exception:
        return []


def _save_tips(tips: list[dict]) -> None:
    TIPS_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tips": tips,
    }
    TIPS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _load_fixtures() -> list[dict]:
    try:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        return data.get("matches", [])
    except Exception:
        return []


def _match_dt(m: dict) -> datetime | None:
    if not m.get("date") or not m.get("time"):
        return None
    try:
        return datetime.strptime(f"{m['date']} {m['time']}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _tip_id(m: dict, market: str) -> str:
    raw = f"{m.get('id') or ''}|{m.get('date')}|{m.get('home')}|{m.get('away')}|{market}"
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-")[:80]
    return safe or f"tip-{int(datetime.now(timezone.utc).timestamp())}"


def _already_tipped(tips: list[dict], match: dict) -> bool:
    mid = match.get("id") or ""
    key = (match.get("date"), match.get("home"), match.get("away"))
    for t in tips:
        if mid and t.get("event_id") == mid:
            return True
        if (t.get("date"), t.get("home"), t.get("away")) == key:
            return True
    return False


_B_SIDE_RE = re.compile(
    r"(?i)(?:^|\s|\()(u-?1[89]|u-?2[0-3]|ii|équipe\s*b)(?:\s|\)|$)|(?:\sB)$"
)
_PUBLISHABLE_CONF = ("moyenne", "bonne")


def is_reserve_or_youth(match: dict) -> bool:
    for side in (match.get("home") or "", match.get("away") or ""):
        if _B_SIDE_RE.search(str(side).strip()):
            return True
    return False


def _float_odd(value: Any) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if n > 1.0 else None


def _books_for_match(match: dict) -> list[dict]:
    """Livres du cache odds.json — lecture seule, jamais de scrape 1xBet/BetWinner."""
    eid = str(match.get("id") or match.get("event_id") or "").strip()
    if not eid:
        return []
    try:
        import odds as odds_mod

        books = odds_mod.get_books_for_event(eid)
    except Exception:
        return []
    return [b for b in books if isinstance(b, dict)]


def _odds_1x2(match: dict) -> tuple[float | None, float | None, float | None, str]:
    """Cotes réelles du cache, jamais inventées. source = label book ou ''."""
    ordered = sorted(_books_for_match(match), key=lambda b: (0 if b.get("partner") else 1))
    for book in ordered:
        home = _float_odd(book.get("home"))
        draw = _float_odd(book.get("draw"))
        away = _float_odd(book.get("away"))
        if home or draw or away:
            label = "1xBet" if book.get("partner") else str(book.get("label") or "ESPN")
            return home, draw, away, label
    return None, None, None, ""


def _odds_totals(
    match: dict,
) -> tuple[float | None, float | None, float | None]:
    """Ligne O/U + cotes over/under du cache ESPN. Jamais inventées.

    Retourne ``(totals_line, over, under)``. ``over_25`` n'est renseigné
    dans le cache que si la ligne vaut 2.5 ; on lit aussi ``over`` / ``under``.
    """
    books = _books_for_match(match)
    ordered = sorted(
        books,
        key=lambda b: (
            0 if b.get("totals_line") is not None else 1,
            0 if b.get("over") or b.get("over_25") else 1,
            0 if b.get("partner") else 1,
        ),
    )
    for book in ordered:
        raw_line = book.get("totals_line")
        try:
            line = float(raw_line) if raw_line is not None else None
        except (TypeError, ValueError):
            line = None
        over = _float_odd(book.get("over")) or _float_odd(book.get("over_25"))
        under = _float_odd(book.get("under")) or _float_odd(book.get("under_25"))
        if line is not None or over or under:
            return line, over, under
    return None, None, None


def _market(
    market: str,
    selection: str,
    label: str,
    confidence: str,
) -> dict:
    conf = confidence if confidence in _PUBLISHABLE_CONF else "moyenne"
    return {
        "market": market,
        "selection": selection,
        "selection_label": label,
        "confidence": conf,
    }


def _goals_conf(*, line: float | None, price: float | None, high_goals: bool) -> str:
    """Bonne seulement si la ligne (ou la cote) est clairement penchée."""
    if high_goals:
        if (line is not None and line >= 3.0) or (price is not None and price <= 1.60):
            return "bonne"
        return "moyenne"
    if (line is not None and line <= 2.0) or (price is not None and price <= 1.60):
        return "bonne"
    return "moyenne"


def _pick_goals_market(
    *,
    line: float | None,
    over: float | None,
    under: float | None,
    allow_btts: bool,
) -> dict | None:
    """Over/under 2.5 ou BTTS selon la ligne ESPN. Pas de cote inventée.

    Ligne basse (< 2.5, ou 2.5 avec under plus court) → under 2.5.
    Ligne haute (> 2.5, ou 2.5 avec over plus court) → over 2.5.
    Ligne 2.5 équilibrée + match ouvert → BTTS si autorisé.
    Sans ligne ni cote O/U → None (skip).
    """
    if line is None and over is None and under is None:
        return None
    under_short = bool(under and over and under + 0.05 < over)
    over_short = bool(over and under and over + 0.05 < under)
    low_line = line is not None and line < 2.5
    high_line = line is not None and line > 2.5
    line_25 = line is not None and abs(line - 2.5) < 1e-6

    if low_line or (line_25 and under_short) or (under and not over and (line is None or line <= 2.5)):
        return _market(
            "under_25",
            "under_25",
            "Moins de 2.5 buts",
            _goals_conf(line=line, price=under, high_goals=False),
        )
    if high_line or (line_25 and over_short) or (over and not under and (line is None or line >= 2.5)):
        return _market(
            "over_25",
            "over_25",
            "Plus de 2.5 buts",
            _goals_conf(line=line, price=over, high_goals=True),
        )
    if line_25 or (line is None and over and under):
        if allow_btts:
            return _market("btts", "btts_yes", "Les deux équipes marquent", "moyenne")
        return None
    if line is not None and line <= 2.5:
        return _market(
            "under_25",
            "under_25",
            "Moins de 2.5 buts",
            _goals_conf(line=line, price=under, high_goals=False),
        )
    if line is not None and line > 2.5:
        return _market(
            "over_25",
            "over_25",
            "Plus de 2.5 buts",
            _goals_conf(line=line, price=over, high_goals=True),
        )
    return None


def _pick_market(match: dict) -> dict | None:
    """Un marché simple, ou None = SKIP. Confiance interne moyenne/bonne, jamais un %.

    Situation                          → marché
    -----------------------------------+--------------------------------
    Réserves / jeunes / amical / hors  → SKIP
    Sans cotes 1X2, ligne O/U ESPN     → O/U 2.5 (moyenne/bonne) ; sinon SKIP
    Sans cotes 1X2, pas de ligne       → SKIP (plus de 1X automatique)
    Domicile ≤ ~1.40 + écart net       → victoire 1 (bonne si ≤ 1.30)
    Domicile ~1.40–1.85                → double chance 1X
    Extérieur ≤ ~1.50                  → victoire 2
    Extérieur favori, a ≤ 1.90         → double chance X2 (pas BTTS)
    Match ouvert + ligne ≤ 2.5         → under 2.5
    Match ouvert + ligne ≥ 2.5         → over 2.5 ou BTTS (selon la ligne)
    Nul le plus court / 1-2 serrés     → SKIP (ticket trop mou)
    Léger favori sans lock             → SKIP
    """
    home = match.get("home") or "Domicile"
    away = match.get("away") or "Extérieur"
    if is_reserve_or_youth(match):
        return None
    if is_friendly_source(match.get("source")) or "amical" in (match.get("stage") or "").lower():
        return None
    if not is_stats_source(match.get("source")):
        return None

    h_raw, d_raw, a_raw, _src = _odds_1x2(match)
    line, over, under = _odds_totals(match)

    if h_raw is None and a_raw is None:
        return _pick_goals_market(
            line=line, over=over, under=under, allow_btts=False
        )

    h = h_raw or 99.0
    a = a_raw or 99.0
    d = d_raw or 99.0
    spread = abs(h - a)
    open_game = spread < 0.40 and min(h, a) >= 2.25

    if h <= 1.40 and h <= a and h <= d and (a - h) >= 0.80:
        conf = "bonne" if h <= 1.30 else "moyenne"
        return _market("1x2", "home", f"Victoire {home}", conf)
    if a <= 1.50 and a < h and a <= d:
        conf = "bonne" if a <= 1.35 else "moyenne"
        return _market("1x2", "away", f"Victoire {away}", conf)
    if h <= 1.85 and h <= a:
        conf = "bonne" if h <= 1.50 else "moyenne"
        return _market(
            "double_chance",
            "home_or_draw",
            f"Double chance 1X ({home} ou nul)",
            conf,
        )
    if a < h and a <= 1.90:
        conf = "bonne" if a <= 1.60 else "moyenne"
        return _market(
            "double_chance",
            "away_or_draw",
            f"Double chance X2 (nul ou {away})",
            conf,
        )

    if open_game:
        return _pick_goals_market(
            line=line, over=over, under=under, allow_btts=True
        )
    return None


_JOURS_FR = (
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche",
)


def _when_label(match: dict) -> str:
    """Libellé horaire. « Aujourd'hui » seulement le jour J — jamais « Demain »
    (figé trop tôt dans tips.json et répété partout dans les posts)."""
    dt = _match_dt(match)
    if not dt:
        return match.get("date", "")
    now = _now()
    delta = (dt.date() - now.date()).days
    if delta == 0:
        day = "Aujourd'hui"
    else:
        day = f"{_JOURS_FR[dt.weekday()]} {dt.strftime('%d/%m')}"
    return f"{day} · {dt.strftime('%H:%M')} GMT"


def _format_stats_block(tip: dict) -> list[str]:
    """Bloc texte stats clubs — sans totaux « Σ — »."""
    ms = tip.get("match_stats") or {}
    rows = ms.get("rows") or []
    if not rows:
        return []
    home = tip.get("home", "Domicile")
    away = tip.get("away", "Extérieur")
    lines = [f"{home} — {away}"]
    for row in rows:
        h, a = row.get("home"), row.get("away")
        if h is None and a is None:
            continue
        hv = "—" if h is None else h
        av = "—" if a is None else a
        label = row.get("label", row.get("key", ""))
        lines.append(f"{label} : {hv} – {av}")
    return lines


def _build_caption(tip: dict, *, for_facebook: bool = False) -> str:
    tokens = (
        affiliate_links.format_tokens(
            source="facebook" if for_facebook else "telegram",
            campaign=tip.get("id", "prono"),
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
    if tip.get("result") == "won":
        status_line = "Prono gagné — stats du match"
    elif tip.get("result") == "lost":
        status_line = "Prono perdu — stats du match"
    elif tip.get("match_stats") or tip.get("score_label"):
        status_line = "Résultat et statistiques"
    else:
        status_line = "Prono du jour"
    # Toujours recalculer (évite un « Demain » figé la veille).
    when = _when_label(tip)
    tip["when_label"] = when
    lines = [
        status_line,
        "",
        f"{tip.get('competition', '')}",
        f"{tip['home']} vs {tip['away']}",
        when,
        "",
        f"Sélection : {tip.get('selection_label', '')}",
        "",
    ]
    if tip.get("score_label"):
        lines += [f"Score : {tip['score_label']}", ""]
    stats_lines = _format_stats_block(tip)
    if stats_lines:
        lines += stats_lines + [""]
    if for_facebook:
        tg = tokens.get("telegram_channel_url", "")
        if tg:
            lines += [f"Pronos du canal : {tg}", ""]
    c1 = tokens.get("cta_line_1") or f"1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    code = tip.get("promo_code") or tokens.get("promo_code") or ""
    lines += [c1, c2]
    if code:
        lines += ["", f"Code BetWinner : {code}"]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)


def _tg_caption(text: str) -> str:
    try:
        from generator import truncate_telegram_caption

        return truncate_telegram_caption(text)
    except Exception:
        return (text or "")[:1024]


def public_tips_today() -> list[dict]:
    """Tips du jour encore ouverts — source unique pour le créneau 09:00."""
    today = _now().strftime("%Y-%m-%d")
    open_tips = []
    for tip in _load_tips():
        if tip.get("date") != today:
            continue
        if tip.get("result") in {"won", "lost", "void"}:
            continue
        open_tips.append(tip)
    open_tips.sort(key=lambda t: (t.get("time") or "99:99", t.get("home") or ""))
    return open_tips


def build_tip_caption(tip: dict) -> str:
    """Légende d'un prono (sélection + match). Facebook la filtre ensuite."""
    return _build_caption(tip, for_facebook=False)


def mark_digest_posted(tip_id: str, channel: str) -> None:
    """Mémorise qu'un prono a déjà sa publication du créneau 09:00."""
    field = {
        "telegram": "digest_telegram_at",
        "facebook": "digest_facebook_at",
    }.get(channel)
    if not field or not tip_id:
        return
    tips = _load_tips()
    now = _now().strftime("%Y-%m-%d %H:%M")
    found = False
    for tip in tips:
        if tip.get("id") != tip_id:
            continue
        tip[field] = now
        if channel == "telegram":
            tip["telegram_posted_at"] = tip.get("telegram_posted_at") or now
            if tip.get("status") == "pending":
                tip["status"] = "posted_tg"
        found = True
        break
    if found:
        _save_tips(tips)


def _cta_block(campaign: str, source: str = "telegram") -> list[str]:
    """Lignes CTA partenaires + code promo (communes aux posts).

    ``source`` alimente le tracking (telegram/facebook) ; les liens d'inscription
    passent par ``links.format_tokens`` (jamais un bwredir nu sans s1-s4).
    """
    tokens = (
        affiliate_links.format_tokens(source=source, campaign=campaign)
        if affiliate_links is not None
        else {
            "cta_line_1": f"1xBet : {_cfg().get('registration_link', '')}",
            "cta_line_2": (
                f"BetWinner : "
                f"{(_cfg().get('partners') or {}).get('betwinner', {}).get('registration_link', '')}"
            ),
            "promo_code": _cfg().get("promo_code", ""),
        }
    )
    footer = (_cfg().get("responsible_gambling_footer") or "").strip()
    lines = [tokens.get("cta_line_1") or "", tokens.get("cta_line_2") or ""]
    code = tokens.get("promo_code") or ""
    if code:
        lines += ["", f"Code BetWinner : {code}"]
    if footer:
        lines += ["", footer]
    return lines


def build_daily_digest(*, max_tips: int = 5) -> str:
    """Relais des vrais tips du moteur. Vide si aucun — jamais un 2e avis."""
    tips = public_tips_today()
    if not tips:
        return ""
    lines = [
        "Pronos du jour",
        "",
    ]
    for tip in tips[:max_tips]:
        lines += [
            f"{tip.get('home')} vs {tip.get('away')}",
            f"{tip.get('competition')} · {_when_label(tip)}",
            f"Sélection : {tip.get('selection_label')}",
            "",
        ]
    lines += _cta_block("digest")
    return "\n".join(lines)


def _fixtures_for_day(day: str) -> list[dict]:
    """Matchs du calendrier pour une date, triés ligues d'abord puis horaire."""
    out = []
    for m in _load_fixtures():
        if m.get("date") != day or m.get("tbd"):
            continue
        if not m.get("home") or not m.get("away"):
            continue
        if is_reserve_or_youth(m):
            continue
        out.append(m)
    out.sort(
        key=lambda m: (
            source_rank(m.get("source")),
            m.get("time") or "99:99",
            m.get("home") or "",
        )
    )
    return out


def slate_matches() -> list[dict]:
    """Matchs du programme du jour (même sélection que la légende et l'affiche)."""
    matches = _fixtures_for_day(_now().strftime("%Y-%m-%d"))
    leagues = [m for m in matches if is_stats_source(m.get("source"))]
    return leagues or matches


def slate_by_championship() -> list[dict]:
    """Un groupe par compétition, dans l'ordre de priorité des ligues."""
    groups: dict[str, dict] = {}
    order: list[str] = []
    for match in slate_matches():
        key = str(match.get("source") or match.get("stage") or "football").strip() or "football"
        if key not in groups:
            groups[key] = {
                "key": key,
                "source": match.get("source") or "",
                "stage": match.get("stage") or "Football",
                "matches": [],
            }
            order.append(key)
        groups[key]["matches"].append(match)
    return [groups[key] for key in order]


def build_championship_matches_post(group: dict) -> str:
    """Légende d'un seul championnat. Vide s'il n'y a aucun match."""
    matches = list(group.get("matches") or [])
    if not matches:
        return ""
    now = _now()
    stage = str(group.get("stage") or "Football")
    day_label = f"{_JOURS_FR[now.weekday()]} {now.strftime('%d/%m')}"
    lines = [
        f"{stage} — {day_label}",
        "",
    ]
    for match in matches:
        kick = match.get("time") or "À confirmer"
        lines.append(f"{kick} GMT · {match['home']} vs {match['away']}")
    lines += ["", "Pronos du jour sur le canal à 09:00.", ""]
    lines += _cta_block("programme", source="telegram")
    return "\n".join(lines)


def build_daily_matches_post(*, max_matches: int = 18) -> str:
    """Aperçu du jour, un bloc par championnat.

    La publication envoie un post séparé par compétition.
    ``max_matches`` reste accepté pour les appelants existants.
    """
    del max_matches
    chunks = [
        build_championship_matches_post(group)
        for group in slate_by_championship()
    ]
    return "\n\n".join(chunk for chunk in chunks if chunk)




def candidates_for_tips(matches: list[dict], tips: list[dict]) -> list[dict]:
    """Matchs confirmés dans la fenêtre pré-match, pas encore tippés.

    Priorité forte au jour J : s'il reste des matchs aujourd'hui, on ignore
    ceux de demain (sinon tous les posts disent « demain »).
    """
    pc = _pred_cfg()
    min_h = float(pc.get("min_hours_before_kickoff", 1))
    max_h = float(pc.get("max_hours_before_kickoff", 36))
    now = _now()
    today = now.date()
    out = []
    for m in matches:
        if m.get("tbd"):
            continue
        if (m.get("status") or {}).get("completed"):
            continue
        dt = _match_dt(m)
        if not dt:
            continue
        hours = (dt - now).total_seconds() / 3600
        if hours < min_h or hours > max_h:
            continue
        if _already_tipped(tips, m):
            continue
        out.append(m)

    same_day = [m for m in out if (_match_dt(m) or now).date() == today]
    if same_day:
        out = same_day

    allow_friendlies = bool(pc.get("allow_friendlies", False))
    leagues = [m for m in out if is_stats_source(m.get("source"))]
    friendlies = [m for m in out if is_friendly_source(m.get("source"))]
    if leagues:
        out = leagues
    elif allow_friendlies:
        out = friendlies
    else:
        out = []

    def sort_key(m: dict):
        dt = _match_dt(m) or now
        return (source_rank(m.get("source")), dt)

    out.sort(key=sort_key)
    return out


def _market_family(tip: dict) -> str:
    sel = str(tip.get("selection") or "").strip()
    if sel:
        return sel
    return str(tip.get("market") or "other")


def diversify_tips(
    candidates: list[dict],
    *,
    budget: int,
    already: list[dict] | None = None,
    max_share: float = 0.5,
) -> list[dict]:
    """Cap ~40–50 % du jour sur la même sélection. Ne change pas le marché honnête."""
    if budget <= 0:
        return []
    counts: dict[str, int] = {}
    posted = list(already or [])
    for t in posted:
        fam = _market_family(t)
        counts[fam] = counts.get(fam, 0) + 1
    day_n = max(budget + len(posted), 1)
    if day_n <= 2:
        max_same = day_n
    else:
        max_same = max(2, int(day_n * max_share))
    chosen: list[dict] = []
    for tip in candidates:
        if len(chosen) >= budget:
            break
        fam = _market_family(tip)
        if counts.get(fam, 0) >= max_same:
            continue
        chosen.append(tip)
        counts[fam] = counts.get(fam, 0) + 1
    return chosen


def create_tip(match: dict) -> dict | None:
    market = _pick_market(match)
    if market is None:
        return None
    if market.get("confidence") not in _PUBLISHABLE_CONF:
        return None
    h, d, a, odds_src = _odds_1x2(match)
    line, over, under = _odds_totals(match)
    odds_payload: dict[str, Any] | None = None
    if h or d or a or line is not None:
        odds_payload = {"home": h, "draw": d, "away": a, "source": odds_src}
        if line is not None:
            odds_payload["totals_line"] = line
        if over:
            odds_payload["over"] = over
        if under:
            odds_payload["under"] = under
    partners = _cfg().get("partners") or {}
    tip = {
        "id": _tip_id(match, market["market"]),
        "event_id": match.get("id") or "",
        "source": match.get("source") or "",
        "competition": match.get("stage") or "Football",
        "date": match.get("date"),
        "time": match.get("time"),
        "home": match["home"],
        "away": match["away"],
        "home_team_id": match.get("home_team_id") or "",
        "away_team_id": match.get("away_team_id") or "",
        "home_logo": match.get("home_logo") or "",
        "away_logo": match.get("away_logo") or "",
        "when_label": _when_label(match),
        "market": market["market"],
        "selection": market["selection"],
        "selection_label": market["selection_label"],
        "confidence": market["confidence"],
        "odds": odds_payload,
        "brand": _cfg().get("brand_name") or "BetandWin",
        "partners": ["1xBet", "BetWinner"],
        "promo_code": (
            (partners.get("betwinner") or {}).get("promo_code")
            or _cfg().get("promo_code")
            or ""
        ),
        "footer_short": "",
        "status": "pending",  # pending | posted_tg | won | lost | void
        "result": None,
        "score_home": None,
        "score_away": None,
        "score_label": None,
        "affiche_path": None,
        "affiche_win_path": None,
        "telegram_posted_at": None,
        "facebook_posted_at": None,
        "created_at": _now().strftime("%Y-%m-%d %H:%M"),
    }
    return tip


def hashlib_sha(s: str) -> str:
    import hashlib

    return hashlib.sha256(s.encode()).hexdigest()


def render_affiche(tip: dict, *, won: bool = False, for_facebook: bool = False) -> Path | None:
    if affiche_mod is None:
        log.warning("Module affiche indisponible (Pillow ?).")
        return None
    shown = dict(tip)
    shown["when_label"] = _when_label(shown)
    path = affiche_mod.render_tip_affiche(shown, won=won, for_facebook=for_facebook)
    return path


def evaluate_tip(tip: dict, score_home: int, score_away: int) -> str:
    """Retourne won | lost | void. Sélection d'abord (X2 ≠ 1X)."""
    total = score_home + score_away
    sel = tip.get("selection")
    market = tip.get("market")
    if sel == "home":
        return "won" if score_home > score_away else "lost"
    if sel == "away":
        return "won" if score_away > score_home else "lost"
    if sel == "draw":
        return "won" if score_home == score_away else "lost"
    if sel == "home_or_draw":
        return "won" if score_home >= score_away else "lost"
    if sel == "away_or_draw":
        return "won" if score_away >= score_home else "lost"
    if sel == "over_25" or market == "over_25":
        return "won" if total > 2.5 else "lost"
    if sel == "under_25" or market == "under_25":
        return "won" if total < 2.5 else "lost"
    if sel == "btts_no":
        return "won" if score_home == 0 or score_away == 0 else "lost"
    if sel == "btts_yes" or market == "btts":
        return "won" if score_home > 0 and score_away > 0 else "lost"
    if market == "double_chance":
        # Tips historiques 1X (sélection parfois absente).
        return "won" if score_home >= score_away else "lost"
    return "void"


def _fixture_status(tip: dict) -> dict:
    """Statut scoreboard du jour pour ce prono (ou {} si absent)."""
    event_id = str(tip.get("event_id") or "").strip()
    for match in _load_fixtures():
        same_id = event_id and str(match.get("id") or "") == event_id
        same_teams = (
            match.get("date") == tip.get("date")
            and match.get("home") == tip.get("home")
            and match.get("away") == tip.get("away")
        )
        if same_id or same_teams:
            status = match.get("status")
            return status if isinstance(status, dict) else {}
    return {}


def _fixture_is_final(tip: dict) -> bool:
    """True si le scoreboard du jour a déjà le score définitif de ce prono."""
    return status_is_final(_fixture_status(tip))


def _minutes_after_kickoff() -> int:
    ms = _cfg().get("match_stats") or {}
    return int(ms.get("minutes_after_kickoff", 120))


def _fetch_espn_summary(tip: dict) -> dict[str, Any] | None:
    """Score final + stats boxscore via ESPN summary (fixtures en repli score)."""
    return fetch_espn_summary(tip)


def _fetch_espn_result(tip: dict) -> tuple[int, int] | None:
    """Compat : score final uniquement."""
    summary = _fetch_espn_summary(tip)
    if not summary:
        return None
    return int(summary["score_home"]), int(summary["score_away"])


def render_stats_affiche(tip: dict, *, for_facebook: bool = False) -> Path | None:
    if affiche_mod is None or not hasattr(affiche_mod, "render_stats_affiche"):
        return None
    return affiche_mod.render_stats_affiche(tip, for_facebook=for_facebook)


def publish_new_tips(
    *,
    post_photo: Callable[[Path, str], bool],
    post_text: Callable[[str], bool] | None = None,
) -> list[dict]:
    """Crée les nouveaux pronos. Telegram uniquement avec affiche (jamais de texte seul)."""
    pc = _pred_cfg()
    if not pc.get("enabled", True):
        return []
    _ = post_text  # texte seul interdit : une publication de prono exige une affiche

    tips = _load_tips()
    matches = _load_fixtures()
    cands = candidates_for_tips(matches, tips)
    max_day = int(pc.get("max_tips_per_day", 5))
    min_day = int(pc.get("min_tips_per_day", 2))
    busy_min = int(pc.get("busy_day_min_candidates", 8))
    # Jours chargés → viser 5 ; sinon 3–4 selon le volume de matchs éligibles
    n_cands = len(cands)
    if n_cands >= busy_min:
        target = max_day
    elif n_cands >= 5:
        target = min(max_day, 4)
    else:
        target = min(max_day, max(min_day, n_cands))
    today = _now().strftime("%Y-%m-%d")
    posted_today = [
        t
        for t in tips
        if (t.get("created_at") or t.get("telegram_posted_at") or "").startswith(today)
    ]
    already_today = len(posted_today)
    budget = max(0, target - already_today)
    if budget <= 0:
        log.info("Quota quotidien de pronos atteint (cible %s / max %s).", target, max_day)
        return []
    log.info(
        "Pronos : %s candidats, cible %s, déjà %s, budget %s",
        n_cands, target, already_today, budget,
    )

    honest: list[dict] = []
    for match in cands:
        tip = create_tip(match)
        if tip is None:
            log.info(
                "Match sauté (incertitude / hors périmètre) : %s vs %s",
                match.get("home"),
                match.get("away"),
            )
            continue
        honest.append(tip)
    selected = diversify_tips(honest, budget=budget, already=posted_today)

    post_tg = bool(pc.get("post_affiche_on_telegram", True))
    published = []
    for tip in selected:
        tip["when_label"] = _when_label(tip)
        if post_tg:
            path = render_affiche(tip, won=False)
            caption = _build_caption(tip, for_facebook=False)
            caption_tg = _tg_caption(caption.replace("*", ""))
            if path is None:
                log.error(
                    "Affiche manquante (logos / rendu) — publication annulée pour %s",
                    tip["id"],
                )
                continue
            tip["affiche_path"] = str(path)
            ok = post_photo(path, caption_tg)
            if not ok:
                log.error("Échec publication Telegram pour %s", tip["id"])
                continue
            tip["status"] = "posted_tg"
            tip["telegram_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
            log.info(
                "Prono TG publié : %s vs %s → %s",
                tip["home"], tip["away"], tip["selection_label"],
            )
        else:
            tip["status"] = "pending"
            log.info(
                "Prono enregistré (pas d'affiche TG) : %s vs %s → %s",
                tip["home"], tip["away"], tip["selection_label"],
            )
        tips.append(tip)
        published.append(tip)

    if published:
        _save_tips(tips)
    return published


def _facebook_retry_due(tip: dict, *, share_stats_fb: bool, only_wins: bool) -> bool:
    """Prono du jour déjà validé dont le post Facebook n'est pas parti.

    Uniquement la date du jour. Les matchs d'hier ne sont pas rejoués.
    """
    if not share_stats_fb or tip.get("facebook_posted_at"):
        return False
    result = str(tip.get("result") or "")
    if result not in {"won", "lost"}:
        return False
    if only_wins and result != "won":
        return False
    day = str(tip.get("date") or "")
    return day == _now().strftime("%Y-%m-%d")


def validate_and_promote(
    *,
    post_facebook: Callable[[str, Path | None], None],
    post_photo: Callable[[Path, str], bool] | None = None,
) -> list[dict]:
    """Vérifie les pronos ; partage score + stats sur TG et Facebook (chaque match)."""
    pc = _pred_cfg()
    if not pc.get("enabled", True):
        return []
    share_stats_tg = pc.get("share_stats_telegram", True)
    # Par défaut : stats de CHAQUE match sur Facebook (followers informés)
    share_stats_fb = pc.get("share_stats_facebook", True)
    tips = _load_tips()
    changed = False
    promoted = []
    only_wins = bool(pc.get("facebook_only_wins", True))

    for tip in tips:
        retry_fb = _facebook_retry_due(
            tip, share_stats_fb=share_stats_fb, only_wins=only_wins
        )
        if tip.get("status") not in {"posted_tg", "pending"} and not retry_fb:
            continue
        if tip.get("facebook_posted_at") and tip.get("telegram_stats_posted_at"):
            continue
        # Attendre la fin du match (+15 min de marge)
        dt = None
        if tip.get("date") and tip.get("time"):
            try:
                dt = datetime.strptime(f"{tip['date']} {tip['time']}", "%Y-%m-%d %H:%M")
            except ValueError:
                dt = None
        if dt and _now() < dt:
            continue
        fx_status = _fixture_status(tip)
        if status_is_not_played(fx_status):
            continue
        # FT / post : validation immédiate dès le coup de sifflet final.
        # Sinon on attend la fin théorique (120 min) et on ne coupe jamais un match
        # encore en jeu (< 90' / mi-temps / prolongation).
        if not status_is_final(fx_status):
            if still_in_regulation_play(fx_status) or still_in_extra_time(fx_status):
                continue
            if dt and _now() < dt + timedelta(minutes=_minutes_after_kickoff()):
                continue

        summary = _fetch_espn_summary(tip)
        if summary is None:
            continue
        sh, sa = int(summary["score_home"]), int(summary["score_away"])
        result = evaluate_tip(tip, sh, sa)
        tip["score_home"] = sh
        tip["score_away"] = sa
        tip["score_label"] = f"{tip['home']} {sh}-{sa} {tip['away']}"
        tip["result"] = result
        tip["status"] = result
        tip["validated_at"] = _now().strftime("%Y-%m-%d %H:%M")
        if summary.get("stats"):
            tip["match_stats"] = summary["stats"]
        changed = True
        log.info("Prono %s → %s (%s)", tip["id"], result, tip["score_label"])
        if not is_european_source(tip.get("source")):
            log.info(
                "Résultat hors Europe, non publié : %s vs %s",
                tip.get("home"),
                tip.get("away"),
            )
            continue

        stats_path = None
        try:
            stats_path = render_stats_affiche(tip)
            if stats_path:
                tip["affiche_stats_path"] = str(stats_path)
        except Exception as e:  # noqa: BLE001
            log.warning("Affiche stats non générée : %s", e)

        # Affiche win en complément (badge PRONO VALIDÉ) — utile si pas de stats
        win_path = None
        if result == "won":
            try:
                win_path = render_affiche(tip, won=True)
                if win_path:
                    tip["affiche_win_path"] = str(win_path)
            except Exception as e:  # noqa: BLE001
                log.warning("Affiche win non générée : %s", e)

        # Telegram : stats dès que le match est bouclé
        if (
            share_stats_tg
            and stats_path
            and post_photo is not None
            and not tip.get("telegram_stats_posted_at")
        ):
            caption_tg = _tg_caption(_build_caption(tip, for_facebook=False).replace("*", ""))
            try:
                if post_photo(stats_path, caption_tg):
                    tip["telegram_stats_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
                    log.info("Stats TG publiées : %s", tip["id"])
            except Exception as e:  # noqa: BLE001
                log.warning("Publication stats TG échouée pour %s : %s", tip["id"], e)

        # Facebook : le prono gagnant, avec la sélection et le score.
        # Les autres résultats restent sur l'affiche stats du match (match_stats).
        if share_stats_fb and not tip.get("facebook_posted_at"):
            if only_wins and result != "won":
                log.info(
                    "Facebook : %s n'est pas gagné — pas d'affiche prono.",
                    tip["id"],
                )
                continue
            fb_image = None
            try:
                if result == "won":
                    fb_image = render_affiche(tip, won=True, for_facebook=True)
                if fb_image is None:
                    fb_image = render_stats_affiche(tip, for_facebook=True)
            except Exception as e:  # noqa: BLE001
                log.warning("Affiche Facebook non générée : %s", e)
                fb_image = None
            if fb_image is None:
                log.warning(
                    "Facebook ignoré pour %s : affiche du prono indisponible.",
                    tip["id"],
                )
            else:
                caption = _build_caption(tip, for_facebook=True).replace("*", "")
                try:
                    post_facebook(caption, fb_image)
                    tip["facebook_posted_at"] = _now().strftime("%Y-%m-%d %H:%M")
                    promoted.append(tip)
                    log.info(
                        "Stats Facebook publiées (%s) : %s",
                        result,
                        tip["id"],
                    )
                except FacebookDeferred as e:
                    log.info(
                        "Facebook en pause (%s). Les pronos restants partent au prochain passage.",
                        e,
                    )
                    break
                except Exception as e:  # noqa: BLE001
                    log.warning("Facebook échoué pour %s : %s", tip["id"], e)

        # Clip TikTok local (upload manuel) quand un prono est gagné
        if result == "won" and pc.get("tiktok_on_win", True) and not tip.get("tiktok_path"):
            try:
                import tiktok_video as tv

                tip["tiktok_path"] = str(tv.render_tip_tiktok(tip, won=True))
                log.info("Clip TikTok généré : %s", tip["tiktok_path"])
            except Exception as e:  # noqa: BLE001
                log.warning("Clip TikTok non généré : %s", e)

    if changed:
        _save_tips(tips)
    return promoted


def run_prediction_cycle(
    *,
    post_photo: Callable[[Path, str], bool],
    post_text: Callable[[str], bool] | None,
    post_facebook: Callable[[str, Path | None], None],
) -> dict[str, Any]:
    """Cycle complet veille→prono TG→validation→FB (+ stats)."""
    new_tips = publish_new_tips(post_photo=post_photo, post_text=post_text)
    wins = validate_and_promote(post_facebook=post_facebook, post_photo=post_photo)
    return {
        "new_tips": len(new_tips),
        "validated_to_facebook": len(wins),
        "tips": [t["id"] for t in new_tips],
        "wins": [t["id"] for t in wins],
    }
