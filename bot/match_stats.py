#!/usr/bin/env python3
"""Stats boxscore ESPN pour CHAQUE match terminé (pas seulement les pronos).

- Uniquement le jour J local (timezone config, ex. Africa/Lome) : pas hier, pas demain
- Score dès le libellé final (FT, Full Time, AET) ou le scoreboard « post »,
  sans attendre que le summary ESPN quitte l'état « in ». Les stats partent avec si elles sont déjà là.
- Image obligatoire (affiche avec logos) : pas de repli texte
- Un skip sans boxscore ne marque pas le match comme posté (réessai le même jour)
- Dédup persistée dans state/match_stats.json (et vs tips déjà postés)
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import requests

from competitions import (
    STATS_SLUGS,
    is_european_source,
    is_friendly_source,
    is_stats_source,
    source_rank,
)
from espn_client import ESPN_HEADERS, get_thread_session, summary_url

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

log = logging.getLogger("foot-bot.match_stats")

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
FIXTURES_PATH = BASE_DIR / "fixtures.json"
TIPS_PATH = BASE_DIR / "state" / "tips.json"
STATE_PATH = BASE_DIR / "state" / "match_stats.json"

LEAGUE_SLUGS = STATS_SLUGS

# Stats boxscore ESPN → clés FR (touches = throw-ins, souvent absent chez ESPN)
STAT_ROWS: list[tuple[str, str, str, str]] = [
    # espn_name, key, label_fr, mode: sum | avg | none
    ("totalShots", "shots", "Tirs", "sum"),
    ("shotsOnTarget", "shots_on_target", "Tirs cadrés", "sum"),
    ("wonCorners", "corners", "Corners", "sum"),
    ("foulsCommitted", "fouls", "Fautes", "sum"),
    ("throwIns", "throw_ins", "Touches", "sum"),
    ("yellowCards", "yellow_cards", "Cartons jaunes", "sum"),
    ("redCards", "red_cards", "Cartons rouges", "sum"),
    ("offsides", "offsides", "Hors-jeu", "sum"),
    ("saves", "saves", "Arrêts", "sum"),
    ("possessionPct", "possession", "Possession %", "none"),
]

_JOURS_FR = (
    "Lundi",
    "Mardi",
    "Mercredi",
    "Jeudi",
    "Vendredi",
    "Samedi",
    "Dimanche",
)

# Match reporté, annulé, interrompu ou retardé : JAMAIS considéré comme terminé
# (ESPN met souvent state="post", completed=False, detail="Postponed", score 0-0).
_NOT_PLAYED_RE = re.compile(
    r"(?i)(?:\bpostponed\b|\bcancell?ed\b|\babandoned\b|\bsuspended\b|"
    r"\bforfeit\b|\bdelayed\b|\bawarded\b|\bwalkover\b|"
    r"status_postponed|status_cancell?ed|status_abandoned|"
    r"status_suspended|status_delayed|status_forfeit|"
    r"\breport[ée]e?\b|\bannul[ée]e?\b|\bsuspendue?\b|\binterrompue?\b)"
)

# « FT » / STATUS_FULL_TIME alors que state est encore « in » : le score est déjà final.
# Halftime, 90'+4' et « in progress » ne matchent pas.
_FINAL_RE = re.compile(
    r"(?i)(?:\bft\b|full[\s_-]?time|\baet\b|\bfinal\b|"
    r"après\s+prolongation|after\s+extra\s+time|penalt\w*|tirs?\s+au\s+but|termin[ée]e?)"
)
# Prolongations / tirs au but encore en cours : on n'utilise pas le repli horaire.
_ET_IN_PLAY_RE = re.compile(
    r"(?i)(?:\bet\b|\bextra\s*time\b|\bprolongation\b|"
    r"\b(?:9[1-9]|1[01]\d|120)(?:\+\d+)?'|"
    r"\bpen(?:alty|alt))"
)
# Temps réglementaire clairement en cours (1re mi-temps, mi-temps ou horloge < 90') :
# ne jamais publier prématurément un score à la 78e minute.
_HALFTIME_OR_FIRST_HALF_RE = re.compile(
    r"(?i)(?:\bht\b|\bhalftime\b|\bhalf[\s_-]?time\b|\bmi-temps\b|"
    r"first[\s_-]?half|status_first_half|status_halftime)"
)
_CLOCK_MINUTE_RE = re.compile(r"\b(\d{1,3})(?:\+\d+)?'")

DEFAULT_MINUTES_AFTER_KICKOFF = 120


def _as_status_dict(status: Any) -> dict:
    """Dict statut ESPN. Un statut string de prono (« posted_tg ») n'en est pas un."""
    return status if isinstance(status, dict) else {}


def _status_blob(status: Any) -> str:
    st = _as_status_dict(status)
    if not st:
        return ""
    return " ".join(
        str(st.get(key) or "")
        for key in ("name", "description", "detail", "shortDetail")
    )


def status_is_not_played(status: Any) -> bool:
    """True si le match est reporté, annulé, interrompu, retardé ou forfait.

    Un statut non-dict (prono « posted_tg », « pending ») n'est pas un statut
    ESPN reporté : False, sans lever.
    """
    if not isinstance(status, dict) or not status:
        return False
    return bool(_NOT_PLAYED_RE.search(_status_blob(status)))


def status_is_final(status: Any) -> bool:
    """True si le scoreboard ou le summary a déjà le score définitif."""
    st = _as_status_dict(status)
    if not st or status_is_not_played(st):
        return False
    state = str(st.get("state") or "").lower()
    if state == "post" or bool(st.get("completed")):
        return True
    return bool(_FINAL_RE.search(_status_blob(st)))


def still_in_extra_time(status: Any) -> bool:
    """True si le match est encore en prolongation / tirs au but."""
    if not isinstance(status, dict):
        return False
    if status_is_final(status) or status_is_not_played(status):
        return False
    return bool(_ET_IN_PLAY_RE.search(_status_blob(status)))


def still_in_regulation_play(status: Any) -> bool:
    """True si ESPN indique explicitement un match en cours avant la 90e min."""
    st = _as_status_dict(status)
    if not st or status_is_final(st) or status_is_not_played(st):
        return False
    if str(st.get("state") or "").lower() != "in":
        return False
    blob = _status_blob(st)
    if _HALFTIME_OR_FIRST_HALF_RE.search(blob):
        return True
    minutes = [int(m) for m in _CLOCK_MINUTE_RE.findall(blob)]
    if minutes and max(minutes) < 90:
        return True
    return False


def kickoff_window_elapsed(
    match: dict,
    now: datetime | None = None,
    minutes_after: int | None = None,
) -> bool:
    """True une fois le délai post-coup d'envoi atteint (fin théorique du match)."""
    dt = _match_dt(match)
    if dt is None:
        return False
    wait = int(
        minutes_after
        if minutes_after is not None
        else _ms_cfg().get("minutes_after_kickoff", DEFAULT_MINUTES_AFTER_KICKOFF)
    )
    return (now or _now()) >= dt + timedelta(minutes=wait)


def scores_ready_to_publish(
    match: dict,
    *,
    now: datetime | None = None,
    minutes_after: int | None = None,
) -> bool:
    """True dès que le score est publiable : FT ESPN, ou fin théorique sans ET."""
    if match.get("score_home") is None or match.get("score_away") is None:
        return False
    st = _as_status_dict(match.get("status"))
    if status_is_not_played(st):
        return False
    if status_is_final(st):
        return True
    if still_in_extra_time(st) or still_in_regulation_play(st):
        return False
    return kickoff_window_elapsed(match, now, minutes_after)


def _cfg() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _ms_cfg() -> dict:
    return _cfg().get("match_stats", {})


def _tg_caption(text: str) -> str:
    try:
        from generator import truncate_telegram_caption

        return truncate_telegram_caption(text)
    except Exception:
        return (text or "")[:1024]


def _tz() -> str:
    return _cfg().get("timezone", "Africa/Lome")


def _now() -> datetime:
    return datetime.now(ZoneInfo(_tz())).replace(tzinfo=None)


def _load_json_list(path: Path, key: str) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.get(key, [])
        return items if isinstance(items, list) else []
    except Exception:
        return []


def _load_tips() -> list[dict]:
    return _load_json_list(TIPS_PATH, "tips")


def _load_fixtures() -> list[dict]:
    return _load_json_list(FIXTURES_PATH, "matches")


def _load_state() -> list[dict]:
    return _load_json_list(STATE_PATH, "posts")


def _save_state(posts: list[dict], *, now: datetime | None = None) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    cutoff = ((now or _now()) - timedelta(days=60)).strftime("%Y-%m-%d")
    kept = [p for p in posts if str(p.get("date") or "9999") >= cutoff]
    payload = {
        "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "posts": kept,
    }
    STATE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def match_post_id(match: dict) -> str:
    mid = str(match.get("id") or match.get("event_id") or "").strip()
    if mid:
        return mid
    raw = f"{match.get('date')}|{match.get('home')}|{match.get('away')}"
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-")[:80]
    return safe or f"stats-{int(datetime.utcnow().timestamp())}"


def _match_dt(m: dict) -> datetime | None:
    if not m.get("date") or not m.get("time"):
        return None
    try:
        return datetime.strptime(f"{m['date']} {m['time']}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def is_local_today(match: dict, now: datetime | None = None) -> bool:
    """True si la date locale du match (fixtures, TZ config) est le jour civil de `now`.

    Les fixtures stockent déjà date/heure en timezone bot (Africa/Lome).
    À 23h59 c'est encore aujourd'hui ; à 00h01 le match d'hier ne l'est plus.
    """
    now = now or _now()
    date_s = str(match.get("date") or "").strip()
    if not date_s:
        return False
    return date_s == now.date().isoformat()


def has_boxscore(summary: dict | None) -> bool:
    """True si le summary ESPN a des lignes de boxscore (tirs, corners, etc.)."""
    if not isinstance(summary, dict):
        return False
    stats = summary.get("stats")
    if not isinstance(stats, dict):
        return False
    rows = stats.get("rows")
    return isinstance(rows, list) and len(rows) > 0


def when_label(match: dict) -> str:
    dt = _match_dt(match)
    if not dt:
        return str(match.get("date") or "")
    now = _now()
    delta = (dt.date() - now.date()).days
    if delta == 0:
        day = "Aujourd'hui"
    else:
        day = f"{_JOURS_FR[dt.weekday()]} {dt.strftime('%d/%m')}"
    return f"{day} · {dt.strftime('%H:%M')} GMT"


def _stat_number(raw: Any) -> int | float | None:
    if raw is None or raw == "":
        return None
    try:
        if isinstance(raw, str) and "." in raw:
            return round(float(raw), 1)
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def _team_stats_map(statistics: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for s in statistics or []:
        name = s.get("name")
        if not name:
            continue
        raw = s.get("displayValue") if s.get("displayValue") not in (None, "") else s.get("value")
        out[name] = _stat_number(raw)
    return out


def parse_match_stats(summary: dict) -> dict[str, Any] | None:
    """Extrait stats home/away + totaux depuis un summary ESPN."""
    teams = (summary.get("boxscore") or {}).get("teams") or []
    if len(teams) < 2:
        return None
    by_side: dict[str, dict[str, Any]] = {}
    for t in teams:
        side = t.get("homeAway")
        if side not in {"home", "away"}:
            continue
        by_side[side] = _team_stats_map(t.get("statistics") or [])
    if "home" not in by_side or "away" not in by_side:
        return None

    home: dict[str, Any] = {}
    away: dict[str, Any] = {}
    totals: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    for espn_name, key, label, mode in STAT_ROWS:
        hv = by_side["home"].get(espn_name)
        av = by_side["away"].get(espn_name)
        if hv is None and av is None:
            continue
        home[key] = hv
        away[key] = av
        total = None
        if mode == "sum" and hv is not None and av is not None:
            total = hv + av
            if isinstance(hv, int) and isinstance(av, int):
                total = int(total)
        totals[key] = total
        rows.append(
            {
                "key": key,
                "label": label,
                "home": hv,
                "away": av,
                "total": total,
            }
        )
    if not rows:
        return None
    return {"home": home, "away": away, "totals": totals, "rows": rows}


def format_stats_block(home: str, away: str, match_stats: dict) -> list[str]:
    """Bloc texte stats clubs — lisible mobile, sans totaux « Σ — »."""
    rows = (match_stats or {}).get("rows") or []
    if not rows:
        return []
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


def _score_from_fixtures(
    match: dict,
    *,
    now: datetime | None = None,
    minutes_after: int | None = None,
) -> tuple[int, int] | None:
    event_id = str(match.get("event_id") or match.get("id") or "").strip()
    key = (match.get("date"), match.get("home"), match.get("away"))
    for m in _load_fixtures():
        same_id = event_id and str(m.get("id") or "") == event_id
        same_teams = (
            m.get("date") == key[0]
            and m.get("home") == key[1]
            and m.get("away") == key[2]
        )
        if not (same_id or same_teams):
            continue
        if not scores_ready_to_publish(m, now=now, minutes_after=minutes_after):
            return None
        return int(m["score_home"]), int(m["score_away"])
    return None


def _summary_status(data: dict) -> dict:
    header = data.get("header") or {}
    competitions = header.get("competitions") or []
    if not competitions or not isinstance(competitions[0], dict):
        return {}
    raw = competitions[0].get("status") or {}
    if not isinstance(raw, dict):
        return {}
    typed = raw.get("type") or {}
    return typed if isinstance(typed, dict) else {}


def _match_espn_status(match: dict) -> dict:
    """Statut ESPN du scoreboard. Le statut string d'un prono est ignoré."""
    own = match.get("status")
    if isinstance(own, dict):
        return own
    event_id = str(match.get("event_id") or "").strip()
    if not event_id and not isinstance(own, str):
        event_id = str(match.get("id") or "").strip()
    key = (match.get("date"), match.get("home"), match.get("away"))
    for fixture in _load_fixtures():
        same_id = bool(event_id) and str(fixture.get("id") or "") == event_id
        same_teams = (
            fixture.get("date") == key[0]
            and fixture.get("home") == key[1]
            and fixture.get("away") == key[2]
        )
        if same_id or same_teams:
            return _as_status_dict(fixture.get("status"))
    return {}


def _summary_is_final(data: dict) -> bool:
    """Le summary dit parfois encore « in » alors que le détail est déjà FT."""
    return status_is_final(_summary_status(data))


def _espn_scores(data: dict) -> tuple[int | None, int | None]:
    header = data.get("header") or {}
    competitions = header.get("competitions") or []
    if not competitions:
        return None, None
    score_home = score_away = None
    for c in competitions[0].get("competitors", []):
        try:
            sc = int(c.get("score"))
        except (TypeError, ValueError):
            sc = None
        if c.get("homeAway") == "home":
            score_home = sc
        else:
            score_away = sc
    return score_home, score_away


def fetch_espn_summary(
    match: dict,
    *,
    now: datetime | None = None,
    minutes_after: int | None = None,
    session: requests.Session | None = None,
) -> dict[str, Any] | None:
    """Score final + stats boxscore. None si match pas terminé / reporté / introuvable."""
    event_id = str(match.get("event_id") or match.get("id") or "").strip()
    slug = (match.get("source") or "").strip()
    data = None
    getter = session.get if session is not None else requests.get
    if event_id and slug:
        try:
            r = getter(
                summary_url(slug),
                params={"event": event_id},
                timeout=20,
                headers=ESPN_HEADERS,
            )
            r.raise_for_status()
            data = r.json()
        except (requests.RequestException, ValueError) as e:
            log.warning("ESPN summary échoué pour %s : %s", event_id, e)

    score_home = score_away = None
    stats = None
    summary_status = _summary_status(data) if data else {}
    # Jamais match["status"] brut : sur un prono c'est "posted_tg" / "pending".
    board_status = _match_espn_status(match)
    if status_is_not_played(summary_status) or status_is_not_played(board_status):
        return None
    if data and _summary_is_final(data):
        score_home, score_away = _espn_scores(data)
        stats = parse_match_stats(data)

    # Scoreboard du tick déjà FT / fin théorique : on ne reste pas bloqué si
    # le summary ESPN dit encore « Second Half ».
    if score_home is None or score_away is None:
        fx = _score_from_fixtures(match, now=now, minutes_after=minutes_after)
        if fx is not None:
            score_home, score_away = fx
            if stats is None and data:
                stats = parse_match_stats(data)

    if (score_home is None or score_away is None) and data:
        sh, sa = _espn_scores(data)
        if (
            sh is not None
            and sa is not None
            and not still_in_extra_time(summary_status)
            and not still_in_regulation_play(summary_status)
            and kickoff_window_elapsed(match, now, minutes_after)
        ):
            score_home, score_away = sh, sa
            if stats is None:
                stats = parse_match_stats(data)

    if score_home is None or score_away is None:
        return None

    return {
        "score_home": int(score_home),
        "score_away": int(score_away),
        "stats": stats,
    }


def _affiliate_tokens(campaign: str, *, for_facebook: bool) -> dict[str, str]:
    source = "facebook" if for_facebook else "telegram"
    if affiliate_links is not None:
        return affiliate_links.format_tokens(source=source, campaign=campaign)
    cfg = _cfg()
    partners = cfg.get("partners") or {}
    bw = partners.get("betwinner") or {}
    return {
        "registration_link": cfg.get("registration_link", ""),
        "registration_link_secondary": bw.get("registration_link", cfg.get("registration_link", "")),
        "promo_code": bw.get("promo_code") or cfg.get("promo_code", ""),
        "telegram_channel_url": cfg.get("telegram_channel_url", ""),
        "cta_line_1": f"👉 1xBet : {cfg.get('registration_link', '')}",
        "cta_line_2": f"👉 BetWinner : {bw.get('registration_link', '')}",
    }


def build_stats_caption(payload: dict, *, for_facebook: bool = False) -> str:
    """Légende FR stats (sans sélection prono) — factuelle, 1xBet & BetWinner."""
    tokens = _affiliate_tokens(payload.get("id") or "stats", for_facebook=for_facebook)
    footer = (_cfg().get("responsible_gambling_footer") or "").strip()
    when = when_label(payload) if payload.get("date") else str(payload.get("when_label") or "")
    when = (
        when.replace("(heure de Lomé)", "GMT")
        .replace("(heure Lomé)", "GMT")
        .replace("heure de Lomé", "GMT")
        .replace("heure Lomé", "GMT")
    )
    lines = [
        "Statistiques du match",
        "",
        f"{payload.get('competition', '')}",
        f"{payload.get('home', '')} vs {payload.get('away', '')}",
        when,
        "",
    ]
    if payload.get("score_label"):
        lines += [f"Score : {payload['score_label']}", ""]
    stats_lines = format_stats_block(
        payload.get("home", "Domicile"),
        payload.get("away", "Extérieur"),
        payload.get("match_stats") or {},
    )
    if stats_lines:
        lines += stats_lines + [""]
    elif payload.get("score_label"):
        lines += ["Score final.", ""]
    if for_facebook:
        tg = tokens.get("telegram_channel_url", "")
        if tg:
            lines += [f"Pronos du canal : {tg}", ""]
    c1 = tokens.get("cta_line_1") or f"1xBet : {tokens.get('link_1xbet', tokens.get('registration_link', ''))}"
    c2 = tokens.get("cta_line_2") or f"BetWinner : {tokens.get('link_betwinner', tokens.get('registration_link_secondary', ''))}"
    code = payload.get("promo_code") or tokens.get("promo_code") or ""
    lines += [c1, c2]
    if code:
        lines += ["", f"Code BetWinner : {code}"]
    if footer:
        lines += ["", footer]
    return "\n".join(lines)


def _payload_from_match(match: dict, summary: dict) -> dict[str, Any]:
    cfg = _cfg()
    partners = cfg.get("partners") or {}
    bw = partners.get("betwinner") or {}
    sh, sa = int(summary["score_home"]), int(summary["score_away"])
    home = match.get("home", "Domicile")
    away = match.get("away", "Extérieur")
    return {
        "id": f"stats-{match_post_id(match)}",
        "event_id": str(match.get("id") or match.get("event_id") or ""),
        "source": match.get("source") or "",
        "competition": match.get("stage") or "Football",
        "date": match.get("date"),
        "time": match.get("time"),
        "home": home,
        "away": away,
        "home_team_id": match.get("home_team_id") or "",
        "away_team_id": match.get("away_team_id") or "",
        "home_logo": match.get("home_logo") or "",
        "away_logo": match.get("away_logo") or "",
        "when_label": when_label(match),
        "brand": cfg.get("brand_name") or "BetandWin",
        "promo_code": bw.get("promo_code") or cfg.get("promo_code") or "",
        "footer_short": "",
        "score_home": sh,
        "score_away": sa,
        "score_label": f"{home} {sh}-{sa} {away}",
        "match_stats": summary.get("stats"),
        "result": None,
    }


def _find_tip_for_match(match: dict, tips: list[dict]) -> dict | None:
    event_id = str(match.get("id") or "").strip()
    key = (match.get("date"), match.get("home"), match.get("away"))
    for t in tips:
        if event_id and str(t.get("event_id") or "") == event_id:
            return t
        if (t.get("date"), t.get("home"), t.get("away")) == key:
            return t
    return None


def _find_state_post(match: dict, posts: list[dict]) -> dict | None:
    pid = match_post_id(match)
    event_id = str(match.get("id") or "").strip()
    key = (match.get("date"), match.get("home"), match.get("away"))
    for p in posts:
        if str(p.get("id") or p.get("event_id") or "") == pid:
            return p
        if event_id and str(p.get("event_id") or "") == event_id:
            return p
        if (p.get("date"), p.get("home"), p.get("away")) == key:
            return p
    return None


def channels_already_posted(
    match: dict,
    *,
    tips: list[dict],
    posts: list[dict],
) -> tuple[bool, bool]:
    """(tg_done, fb_done) si déjà publié via prono ou via ce module."""
    tg_done = fb_done = False
    tip = _find_tip_for_match(match, tips)
    if tip:
        if tip.get("telegram_stats_posted_at"):
            tg_done = True
        if tip.get("facebook_posted_at"):
            fb_done = True
    post = _find_state_post(match, posts)
    if post:
        if post.get("telegram_posted_at"):
            tg_done = True
        if post.get("facebook_posted_at"):
            fb_done = True
    return tg_done, fb_done


def _league_rank(slug: str | None) -> int:
    return source_rank(slug)


def _publish_from_reached(now: datetime, cfg: dict | None) -> bool:
    """False avant l'heure locale `publish_from` (HH:MM). Clé absente = pas de report."""
    raw = str((cfg or {}).get("publish_from") or "").strip()
    if not raw:
        return True
    try:
        hour_s, minute_s = raw.split(":", 1)
        hour, minute = int(hour_s), int(minute_s)
    except ValueError:
        log.warning("publish_from invalide (%s) — stats non reportées.", raw)
        return True
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return True
    return (now.hour, now.minute) >= (hour, minute)


def tick_post_budget(cfg: dict | None = None, now: datetime | None = None) -> int:
    """Plus de posts le week-end (journées chargées), sans spammer un tick."""
    ms = cfg or _ms_cfg()
    now = now or _now()
    weekday = int(ms.get("max_posts_per_tick", 8))
    weekend = int(ms.get("weekend_max_posts", 12))
    return weekend if now.weekday() >= 5 else weekday


def eligible_matches(
    matches: list[dict],
    *,
    tips: list[dict],
    posts: list[dict],
    now: datetime | None = None,
    cfg: dict | None = None,
) -> list[dict]:
    """Matchs terminés du jour J local encore à publier.

    Fenêtre = date locale du match == aujourd'hui (timezone config).
    ``lookback_days`` est ignoré : pas les matchs d'hier, pas ceux de demain.
    Si ``publish_from`` est défini, rien ne part avant cette heure locale.
    Un match encore en cours avant la fin théorique n'est pas éligible.
    Passé ce délai, un statut « in » périmé est revérifié chez ESPN.
    """
    ms = cfg or _ms_cfg()
    now = now or _now()
    if not _publish_from_reached(now, ms):
        return []
    post_friendlies = bool(ms.get("post_friendlies", False))
    minutes_after = int(ms.get("minutes_after_kickoff", DEFAULT_MINUTES_AFTER_KICKOFF))
    out: list[dict] = []
    for m in matches:
        if m.get("tbd"):
            continue
        if not is_local_today(m, now):
            continue
        slug = m.get("source") or ""
        if not is_stats_source(slug) or not is_european_source(slug):
            continue
        if not post_friendlies and is_friendly_source(slug):
            continue
        st = _as_status_dict(m.get("status"))
        if status_is_not_played(st):
            continue
        dt = _match_dt(m)
        if dt and now < dt:
            continue
        # FT / post : publication immédiate. Sinon, après la fin théorique,
        # un statut « in » périmé (90'+) est revérifié chez ESPN — sauf si le
        # match est encore en jeu (< 90', mi-temps) ou en prolongation.
        if not status_is_final(st):
            if still_in_extra_time(st) or still_in_regulation_play(st):
                continue
            if dt is None or now < dt + timedelta(minutes=minutes_after):
                continue
        share_tg = ms.get("share_telegram", True)
        share_fb = ms.get("share_facebook", True)
        tg_done, fb_done = channels_already_posted(m, tips=tips, posts=posts)
        if (not share_tg or tg_done) and (not share_fb or fb_done):
            continue
        out.append(m)

    # Le match qui vient de se terminer (coup d'envoi le plus récent) part en premier.
    out.sort(
        key=lambda m: (_match_dt(m) or datetime.min, -_league_rank(m.get("source"))),
        reverse=True,
    )
    return out


def render_stats_affiche(payload: dict, *, for_facebook: bool = False) -> Path | None:
    if affiche_mod is None or not hasattr(affiche_mod, "render_stats_affiche"):
        return None
    has_rows = bool((payload.get("match_stats") or {}).get("rows"))
    has_score = payload.get("score_home") is not None and payload.get("score_away") is not None
    if not has_rows and not has_score:
        return None
    return affiche_mod.render_stats_affiche(payload, for_facebook=for_facebook)


def _upsert_state_post(posts: list[dict], payload: dict, **flags: Any) -> list[dict]:
    pid = match_post_id(payload)
    existing = _find_state_post(payload, posts)
    row = existing or {
        "id": pid,
        "event_id": payload.get("event_id") or pid,
        "date": payload.get("date"),
        "home": payload.get("home"),
        "away": payload.get("away"),
        "source": payload.get("source"),
        "competition": payload.get("competition"),
    }
    row["score_label"] = payload.get("score_label")
    row["has_boxscore"] = bool((payload.get("match_stats") or {}).get("rows"))
    if payload.get("match_stats"):
        row["match_stats"] = payload["match_stats"]
    for key in ("score_home", "score_away", "home_logo", "away_logo", "time"):
        if payload.get(key) not in (None, ""):
            row[key] = payload[key]
    row.update(flags)
    if existing is None:
        posts.append(row)
    return posts


def publish_finished_match_stats(
    *,
    post_photo: Callable[[Path, str], bool],
    post_text: Callable[[str], bool] | None = None,
    post_facebook: Callable[[str, Path | None], None] | None = None,
    dry_run: bool = False,
    fetch_summary: Callable[[dict], dict | None] | None = None,
    cfg: dict | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Publie les stats des matchs terminés du jour J (un post par match, dédup)."""
    ms = cfg or _ms_cfg()
    if not ms.get("enabled", True):
        return {"posted_telegram": 0, "posted_facebook": 0, "skipped": "disabled"}

    _ = post_text  # texte seul interdit : stats publiées seulement avec affiche
    share_tg = bool(ms.get("share_telegram", True))
    share_fb = bool(ms.get("share_facebook", True))
    now_val = now or _now()
    max_tick = tick_post_budget(ms, now=now_val)
    require_boxscore = bool(ms.get("require_boxscore", False))

    if not _publish_from_reached(now_val, ms):
        log.info(
            "Stats matchs : reportées jusqu'à %s (heure locale).",
            ms.get("publish_from"),
        )
        return {
            "candidates": 0,
            "posted_telegram": 0,
            "posted_facebook": 0,
            "skipped": "too_early",
            "dry_run": [],
            "posted": [],
        }

    tips = _load_tips()
    posts = _load_state()
    matches = _load_fixtures()
    explicit_now = now is not None
    now = now or _now()
    cands = eligible_matches(matches, tips=tips, posts=posts, cfg=ms, now=now)
    fetch = fetch_summary or fetch_espn_summary
    minutes_after = int(ms.get("minutes_after_kickoff", DEFAULT_MINUTES_AFTER_KICKOFF))

    result: dict[str, Any] = {
        "candidates": len(cands),
        "posted_telegram": 0,
        "posted_facebook": 0,
        "skipped_in_play": 0,
        "skipped_no_summary": 0,
        "skipped_no_boxscore": 0,
        "skipped_no_image": 0,
        "dry_run": [],
        "posted": [],
    }

    if not cands:
        log.info("Stats matchs : aucun match éligible.")
        return result

    log.info("Stats matchs : %s candidat(s), budget %s / tick.", len(cands), max_tick)

    # Pré-chargement parallèle des summaries ESPN lors d'une vague de fins de match.
    prefetched: dict[str, dict[str, Any] | None] = {}
    if not dry_run and fetch_summary is None and len(cands) > 1:
        batch = cands[:max_tick]
        workers = min(6, len(batch))

        def _fetch_one(m: dict) -> tuple[str, dict[str, Any] | None]:
            return match_post_id(m), fetch_espn_summary(
                m,
                now=now,
                minutes_after=minutes_after,
                session=get_thread_session(),
            )

        with ThreadPoolExecutor(max_workers=workers) as pool:
            for pid, summ in pool.map(_fetch_one, batch):
                prefetched[pid] = summ

    changed = False
    published_n = 0
    for match in cands:
        if not dry_run and published_n >= max_tick:
            break

        tg_done, fb_done = channels_already_posted(match, tips=tips, posts=posts)
        need_tg = share_tg and not tg_done
        need_fb = share_fb and not fb_done
        if not need_tg and not need_fb:
            continue

        if dry_run:
            label = (
                f"{match.get('date')} {match.get('time')} "
                f"{match.get('home')} vs {match.get('away')} "
                f"[{match.get('stage') or match.get('source')}]"
            )
            result["dry_run"].append(label)
            published_n += 1
            continue

        pid = match_post_id(match)
        if pid in prefetched:
            summary = prefetched[pid]
        elif fetch_summary is None:
            summary = fetch_espn_summary(
                match,
                now=now,
                minutes_after=minutes_after,
                session=get_thread_session(),
            )
        else:
            summary = fetch(match)
        if summary is None:
            result["skipped_no_summary"] += 1
            log.info(
                "Stats : match pas encore bouclé / summary KO — %s vs %s",
                match.get("home"),
                match.get("away"),
            )
            continue

        if require_boxscore and not has_boxscore(summary):
            result["skipped_no_boxscore"] += 1
            log.info(
                "Stats : boxscore ESPN indisponible — on laisse pour plus tard — %s vs %s",
                match.get("home"),
                match.get("away"),
            )
            continue

        payload = _payload_from_match(match, summary)
        tip = _find_tip_for_match(match, tips)
        if tip and tip.get("result") == "won" and not tip.get("facebook_posted_at"):
            payload["result"] = "won"
            payload["selection_label"] = tip.get("selection_label") or ""
        stats_path = None
        fb_path = None
        try:
            if need_tg:
                stats_path = render_stats_affiche(payload)
            if need_fb:
                fb_path = render_stats_affiche(payload, for_facebook=True)
        except Exception as e:  # noqa: BLE001
            log.warning("Affiche stats non générée : %s", e)

        if need_tg and stats_path is None:
            result["skipped_no_image"] += 1
            log.warning(
                "Stats non publiées (%s) : image obligatoire (logos des deux clubs).",
                payload["id"],
            )
            continue
        if need_fb and not need_tg and fb_path is None:
            result["skipped_no_image"] += 1
            log.warning(
                "Stats Facebook non publiées (%s) : image club indisponible.",
                payload["id"],
            )
            continue

        stamp_now = now if explicit_now else _now()
        posted_at = stamp_now.strftime("%Y-%m-%d %H:%M")
        caption_tg = build_stats_caption(payload, for_facebook=False).replace("*", "")
        ok_tg = True
        if need_tg:
            ok_tg = post_photo(stats_path, _tg_caption(caption_tg))
            if ok_tg:
                result["posted_telegram"] += 1
                posts = _upsert_state_post(
                    posts,
                    payload,
                    telegram_posted_at=posted_at,
                )
                changed = True
                log.info("Stats TG : %s", payload["score_label"])
            else:
                log.error("Échec publication stats TG pour %s", payload["id"])

        fb_ok = False
        if need_fb and post_facebook is not None and fb_path is not None and (ok_tg or not need_tg):
            caption_fb = build_stats_caption(payload, for_facebook=True).replace("*", "")
            try:
                post_facebook(caption_fb, fb_path)
                fb_ok = True
                result["posted_facebook"] += 1
                posts = _upsert_state_post(
                    posts,
                    payload,
                    facebook_posted_at=posted_at,
                )
                changed = True
                log.info("Stats FB : %s", payload["score_label"])
            except FacebookDeferred as e:
                log.info(
                    "Stats Facebook en pause (%s). Les matchs restants partent au prochain passage.",
                    e,
                )
                result["facebook_deferred"] = True
                break
            except Exception as e:  # noqa: BLE001
                log.warning("Facebook stats échoué pour %s : %s", payload["id"], e)

        if (need_tg and ok_tg) or fb_ok:
            result["posted"].append(payload["id"])
            published_n += 1
            if changed:
                _save_state(posts, now=now)
                changed = False

    if changed:
        _save_state(posts, now=now)
    return result


def compute_next_poll_interval(
    *,
    matches: list[dict] | None = None,
    tips: list[dict] | None = None,
    posts: list[dict] | None = None,
    now: datetime | None = None,
    cfg: dict | None = None,
    fast_seconds: int = 60,
    live_early_seconds: int = 180,
    upcoming_seconds: int = 300,
    idle_seconds: int = 600,
) -> int:
    """Calcule l'intervalle optimal (en secondes) avant le prochain scan scores.

    - ``fast_seconds`` (60 s) dès qu'un match européen non publié est terminé,
      en prolongation, en fin de 2e mi-temps (>= 75 min), ou dans la fenêtre
      de coup de sifflet final (+85 à +165 min après coup d'envoi).
    - ``live_early_seconds`` (180 s) pendant la 1re mi-temps / début 2e mi-temps,
      avec réveil au plus tard à coup d'envoi + 85 min.
    - ``upcoming_seconds`` (300 s) s'il reste des matchs prévus aujourd'hui.
    - ``idle_seconds`` (600 s) lorsqu'il n'y a plus de match européen en attente.
    """
    ms = cfg or _ms_cfg()
    now = now or _now()
    matches = matches if matches is not None else _load_fixtures()
    tips = tips if tips is not None else _load_tips()
    posts = posts if posts is not None else _load_state()
    post_friendlies = bool(ms.get("post_friendlies", False))
    share_tg = bool(ms.get("share_telegram", True))
    share_fb = bool(ms.get("share_facebook", True))

    best: int | None = None

    def _consider(seconds: int) -> None:
        nonlocal best
        clamped = max(fast_seconds, int(seconds))
        if best is None or clamped < best:
            best = clamped

    for m in matches:
        if m.get("tbd") or not is_local_today(m, now):
            continue
        slug = m.get("source") or ""
        if not is_stats_source(slug) or not is_european_source(slug):
            continue
        if not post_friendlies and is_friendly_source(slug):
            continue
        st = _as_status_dict(m.get("status"))
        if status_is_not_played(st):
            continue
        tg_done, fb_done = channels_already_posted(m, tips=tips, posts=posts)
        if (not share_tg or tg_done) and (not share_fb or fb_done):
            continue

        if status_is_final(st) or still_in_extra_time(st):
            return fast_seconds

        dt = _match_dt(m)
        if dt is None:
            continue
        elapsed_min = (now - dt).total_seconds() / 60.0
        state = str(st.get("state") or "").lower()

        if (state == "in" and elapsed_min >= 75.0) or (85.0 <= elapsed_min <= 165.0):
            return fast_seconds
        if state == "in" or (0.0 <= elapsed_min < 85.0):
            until_finish = int((dt + timedelta(minutes=85) - now).total_seconds())
            _consider(min(live_early_seconds, max(fast_seconds, until_finish)))
        elif elapsed_min < 0.0:
            until_kickoff = int((dt - now).total_seconds())
            _consider(min(upcoming_seconds, max(fast_seconds, until_kickoff)))
        else:
            # Match très en retard (> 165 min) sans statut final : polling modéré.
            _consider(upcoming_seconds)

    # Pronos du jour encore en attente de validation / publication Facebook
    today_iso = now.date().isoformat()
    for t in tips:
        if str(t.get("date") or "") != today_iso:
            continue
        if not is_european_source(t.get("source")):
            continue
        status = str(t.get("status") or "")
        need_val = status in {"posted_tg", "pending"}
        need_fb_retry = status == "won" and not t.get("facebook_posted_at")
        if not need_val and not need_fb_retry:
            continue
        if need_fb_retry:
            return fast_seconds
        dt = _match_dt(t)
        if dt is None:
            continue
        elapsed_min = (now - dt).total_seconds() / 60.0
        if 85.0 <= elapsed_min <= 165.0:
            return fast_seconds
        if 0.0 <= elapsed_min < 85.0:
            until_finish = int((dt + timedelta(minutes=85) - now).total_seconds())
            _consider(min(live_early_seconds, max(fast_seconds, until_finish)))

    return best if best is not None else idle_seconds


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Publie les statistiques ESPN de chaque match terminé."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Liste les matchs éligibles sans publier ni appeler ESPN summary.",
    )
    parser.add_argument(
        "--next-poll",
        action="store_true",
        help="Affiche uniquement le délai optimal (en secondes) avant le prochain scan.",
    )
    args = parser.parse_args()
    if args.next_poll:
        print(compute_next_poll_interval())
        return 0
    result = publish_finished_match_stats(
        post_photo=lambda *_a, **_k: False,
        post_text=lambda *_a, **_k: False,
        post_facebook=None,
        dry_run=args.dry_run,
    )
    if args.dry_run:
        print(f"\n{result.get('candidates', 0)} match(s) éligible(s) (max { _ms_cfg().get('max_posts_per_tick', 5)} / tick) :")
        for line in result.get("dry_run") or []:
            print(f"  • {line}")
        if not result.get("dry_run"):
            print("  (aucun dans la fenêtre / déjà postés / amicaux exclus)")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
