"""Matchs du jour : fixtures ESPN + cotes cache + stats post-match."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
FIXTURES_PATH = ROOT / "bot" / "fixtures.json"
ODDS_PATH = ROOT / "bot" / "state" / "odds.json"
TIPS_PATH = ROOT / "bot" / "state" / "tips.json"
STATS_PATH = ROOT / "bot" / "state" / "match_stats.json"
CONFIG_PATH = ROOT / "bot" / "config.json"

_JOURS_FR = (
    "Lundi",
    "Mardi",
    "Mercredi",
    "Jeudi",
    "Vendredi",
    "Samedi",
    "Dimanche",
)

FRIENDLY_SLUGS = frozenset({"fifa.friendly", "club.friendly"})
_SOURCE_ORDER = (
    "eng.1",
    "esp.1",
    "ita.1",
    "ger.1",
    "fra.1",
    "por.1",
    "ned.1",
    "bel.1",
    "tur.1",
    "sco.1",
    "eng.2",
    "gre.1",
    "sui.1",
    "aut.1",
    "uefa.champions",
    "uefa.europa",
    "uefa.europa.conf",
    "caf.champions",
    "eng.fa",
    "eng.league_cup",
    "esp.copa_del_rey",
    "ita.coppa_italia",
    "ger.dfb_pokal",
    "fra.coupe_de_france",
    "por.taca.portugal",
    "ned.cup",
    "sco.tennents",
    "sco.cis",
)

STAT_LABELS: list[tuple[str, str]] = [
    ("shots", "Tirs"),
    ("shots_on_target", "Tirs cadrés"),
    ("corners", "Corners"),
    ("fouls", "Fautes"),
    ("throw_ins", "Touches"),
    ("yellow_cards", "Cartons jaunes"),
    ("red_cards", "Cartons rouges"),
    ("offsides", "Hors-jeu"),
    ("saves", "Arrêts"),
    ("possession", "Possession %"),
]


@dataclass
class OddsBook:
    book: str
    label: str
    partner: bool
    home: float | None
    draw: float | None
    away: float | None
    over_25: float | None = None
    under_25: float | None = None
    provider: str | None = None

    @property
    def has_1x2(self) -> bool:
        return self.home is not None or self.draw is not None or self.away is not None


@dataclass
class MatchView:
    id: str
    home: str
    away: str
    competition: str
    date: str
    time: str
    when_label: str
    venue: str
    source: str
    status_state: str
    completed: bool
    score_home: int | None
    score_away: int | None
    score_label: str | None
    home_logo: str
    away_logo: str
    books: list[OddsBook] = field(default_factory=list)
    stats_rows: list[dict[str, Any]] = field(default_factory=list)
    tip_id: str | None = None
    tip_label: str | None = None
    tip_confidence: str | None = None
    is_friendly: bool = False

    @property
    def kickoff_started(self) -> bool:
        return self.status_state in {"in", "post"} or self.completed

    @property
    def display_book(self) -> OddsBook | None:
        partners = [b for b in self.books if b.partner and b.has_1x2]
        if partners:
            return partners[0]
        indicative = [b for b in self.books if b.has_1x2]
        return indicative[0] if indicative else None

    @property
    def has_partner_odds(self) -> bool:
        return any(b.partner and b.has_1x2 for b in self.books)

    @property
    def can_compare_partners(self) -> bool:
        keys = {b.book for b in self.books if b.partner and b.has_1x2}
        return bool(keys & {"onexbet", "1xbet"}) and "betwinner" in keys


def _tz() -> str:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return str(cfg.get("timezone") or "Africa/Lome")
    except Exception:
        return "Africa/Lome"


def today_local() -> str:
    return datetime.now(ZoneInfo(_tz())).date().isoformat()


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _load_matches_raw() -> list[dict[str, Any]]:
    data = _load_json(FIXTURES_PATH)
    items = data.get("matches") or []
    return items if isinstance(items, list) else []


def _odds_index() -> dict[str, list[OddsBook]]:
    data = _load_json(ODDS_PATH)
    matches = data.get("matches") or {}
    out: dict[str, list[OddsBook]] = {}
    if not isinstance(matches, dict):
        return out
    for eid, row in matches.items():
        books = []
        for b in (row or {}).get("books") or []:
            if not isinstance(b, dict):
                continue
            books.append(
                OddsBook(
                    book=str(b.get("book") or ""),
                    label=str(b.get("label") or b.get("book") or "Cote"),
                    partner=bool(b.get("partner")),
                    home=_float(b.get("home")),
                    draw=_float(b.get("draw")),
                    away=_float(b.get("away")),
                    over_25=_float(b.get("over_25")),
                    under_25=_float(b.get("under_25")),
                    provider=b.get("provider"),
                )
            )
        if books:
            out[str(eid)] = books
    return out


def _float(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _int(v: Any) -> int | None:
    if v is None or v == "":
        return None
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _stats_from_payload(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not payload:
        return []
    rows = payload.get("rows")
    if isinstance(rows, list) and rows:
        return [r for r in rows if isinstance(r, dict)]
    home = payload.get("home") or {}
    away = payload.get("away") or {}
    totals = payload.get("totals") or {}
    out = []
    for key, label in STAT_LABELS:
        if key not in home and key not in away:
            continue
        out.append(
            {
                "key": key,
                "label": label,
                "home": home.get(key),
                "away": away.get(key),
                "total": totals.get(key),
            }
        )
    return out


def _tips_index() -> dict[str, dict[str, Any]]:
    data = _load_json(TIPS_PATH)
    tips = data.get("tips") if isinstance(data.get("tips"), list) else []
    by_event: dict[str, dict[str, Any]] = {}
    for t in tips:
        if not isinstance(t, dict):
            continue
        eid = str(t.get("event_id") or "").strip()
        if not eid:
            continue
        prev = by_event.get(eid)
        if prev is None or (t.get("match_stats") and not prev.get("match_stats")):
            by_event[eid] = t
    return by_event


def _stats_index() -> dict[str, dict[str, Any]]:
    data = _load_json(STATS_PATH)
    posts = data.get("posts") if isinstance(data.get("posts"), list) else []
    out: dict[str, dict[str, Any]] = {}
    for p in posts:
        if not isinstance(p, dict):
            continue
        eid = str(p.get("event_id") or p.get("id") or "").strip()
        if eid:
            out[eid] = p
    return out


def _when_label(date_s: str, time_s: str) -> str:
    if not date_s:
        return ""
    try:
        dt = datetime.strptime(f"{date_s} {time_s or '00:00'}", "%Y-%m-%d %H:%M")
    except ValueError:
        return date_s
    today = datetime.now(ZoneInfo(_tz())).replace(tzinfo=None).date()
    delta = (dt.date() - today).days
    if delta == 0:
        day = "Aujourd'hui"
    elif delta == 1:
        day = "Demain"
    elif delta == -1:
        day = "Hier"
    else:
        day = f"{_JOURS_FR[dt.weekday()]} {dt.strftime('%d/%m')}"
    if time_s:
        return f"{day} · {time_s} (heure Lomé)"
    return day


def _to_view(
    m: dict[str, Any],
    *,
    odds: dict[str, list[OddsBook]],
    tips: dict[str, dict[str, Any]],
    stats: dict[str, dict[str, Any]],
) -> MatchView:
    eid = str(m.get("id") or m.get("event_id") or "").strip()
    st = m.get("status") if isinstance(m.get("status"), dict) else {}
    sh = _int(m.get("score_home"))
    sa = _int(m.get("score_away"))
    home = str(m.get("home") or "?")
    away = str(m.get("away") or "?")
    completed = bool(st.get("completed"))
    state = str(st.get("state") or "pre")
    score_label = None
    if sh is not None and sa is not None and state in {"in", "post"}:
        score_label = f"{home} {sh}-{sa} {away}"

    tip = tips.get(eid) or {}
    st_post = stats.get(eid) or {}
    rows = _stats_from_payload(tip.get("match_stats") or st_post.get("match_stats"))
    if not score_label:
        score_label = tip.get("score_label") or st_post.get("score_label")

    source = str(m.get("source") or "")
    return MatchView(
        id=eid,
        home=home,
        away=away,
        competition=str(m.get("stage") or "Football"),
        date=str(m.get("date") or ""),
        time=str(m.get("time") or ""),
        when_label=_when_label(str(m.get("date") or ""), str(m.get("time") or "")),
        venue=str(m.get("venue") or ""),
        source=source,
        status_state=state,
        completed=completed,
        score_home=sh,
        score_away=sa,
        score_label=score_label,
        home_logo=str(m.get("home_logo") or ""),
        away_logo=str(m.get("away_logo") or ""),
        books=odds.get(eid) or [],
        stats_rows=rows,
        tip_id=str(tip.get("id") or "") or None,
        tip_label=str(tip.get("selection_label") or "") or None,
        tip_confidence=str(tip.get("confidence") or "") or None,
        is_friendly=source in FRIENDLY_SLUGS or "friendly" in source,
    )


def _league_rank(source: str) -> int:
    try:
        return _SOURCE_ORDER.index(source)
    except ValueError:
        return 80 if "friendly" in source else 50


def list_matches(
    *,
    day: str | None = None,
    include_friendlies: bool = True,
    with_odds_only: bool = False,
    limit: int = 80,
) -> list[MatchView]:
    day = day or today_local()
    odds = _odds_index()
    tips = _tips_index()
    stats = _stats_index()
    views = [
        _to_view(m, odds=odds, tips=tips, stats=stats)
        for m in _load_matches_raw()
        if str(m.get("date") or "") == day and not m.get("tbd")
    ]
    if not include_friendlies:
        views = [v for v in views if not v.is_friendly]
    if with_odds_only:
        views = [v for v in views if v.display_book]
    views.sort(key=lambda v: (_league_rank(v.source), v.time or "99:99", v.home))
    return views[:limit]


def get_match(event_id: str) -> MatchView | None:
    eid = (event_id or "").strip()
    if not eid:
        return None
    odds = _odds_index()
    tips = _tips_index()
    stats = _stats_index()
    for m in _load_matches_raw():
        if str(m.get("id") or "") == eid:
            return _to_view(m, odds=odds, tips=tips, stats=stats)
    tip = tips.get(eid)
    st = stats.get(eid)
    src = tip or st
    if not src:
        return None
    raw = {
        "id": eid,
        "home": src.get("home") or "?",
        "away": src.get("away") or "?",
        "stage": src.get("competition") or src.get("stage") or "Football",
        "date": src.get("date") or "",
        "time": src.get("time") or "",
        "venue": src.get("venue") or "",
        "source": src.get("source") or "",
        "home_logo": src.get("home_logo") or "",
        "away_logo": src.get("away_logo") or "",
        "score_home": src.get("score_home"),
        "score_away": src.get("score_away"),
        "status": {
            "state": "post" if (src.get("score_label") or src.get("match_stats")) else "pre",
            "completed": bool(src.get("score_label") or src.get("match_stats")),
        },
    }
    return _to_view(raw, odds=odds, tips=tips, stats=stats)


def nearby_days(center: str | None = None) -> list[dict[str, str]]:
    """Hier / aujourd'hui / demain pour les onglets."""
    tz = ZoneInfo(_tz())
    today = datetime.now(tz).date()
    center_d = today
    if center:
        try:
            center_d = datetime.strptime(center, "%Y-%m-%d").date()
        except ValueError:
            center_d = today
    out = []
    labels = {-1: "Hier", 0: "Aujourd'hui", 1: "Demain"}
    for delta in (-1, 0, 1):
        d = today + timedelta(days=delta)
        out.append(
            {
                "iso": d.isoformat(),
                "label": labels[delta],
                "active": d == center_d,
            }
        )
    return out


def odds_meta() -> dict[str, Any]:
    data = _load_json(ODDS_PATH)
    sources = list(data.get("sources") or [])
    has_1x_book = False
    has_bw_book = False
    for row in (data.get("matches") or {}).values():
        for b in (row or {}).get("books") or []:
            key = str(b.get("book") or "")
            if key in {"onexbet", "1xbet"}:
                has_1x_book = True
            if key == "betwinner":
                has_bw_book = True
        if has_1x_book and has_bw_book:
            break
    return {
        "updated_at": data.get("updated_at"),
        "sources": sources,
        "has_1xbet_live": has_1x_book,
        "has_betwinner_live": has_bw_book,
        "notes": data.get("notes") or [],
    }


def featured_today(limit: int = 4) -> list[MatchView]:
    """Ligues d'abord, pour le bandeau accueil."""
    league = list_matches(include_friendlies=False, limit=limit)
    if len(league) >= limit:
        return league[:limit]
    extra = [m for m in list_matches(include_friendlies=True, limit=20) if m.is_friendly]
    return (league + extra)[:limit]
