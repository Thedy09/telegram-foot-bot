"""Palpites do dia (pt-BR) — views built only from bot/state/tips.json."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.services.tips_store import _load_raw, _to_view

SP_TZ = ZoneInfo("America/Sao_Paulo")
LOME_TZ = ZoneInfo("Africa/Lome")

_COMP_PT: dict[str, str] = {
    "Match amical clubs": "Amistoso de clubes",
    "Ligue des Champions": "Liga dos Campeões",
    "Ligue Europa": "Liga Europa",
    "Ligue Conférence": "Liga Conferência",
    "Ligue des Nations UEFA": "Liga das Nações UEFA",
    "Ligue 1": "Ligue 1",
    "La Liga": "La Liga",
    "Premier League": "Premier League",
    "Serie A": "Serie A",
    "Bundesliga": "Bundesliga",
    "Primeira Liga": "Primeira Liga",
    "Championship": "Championship",
    "EFL Cup": "EFL Cup",
    "Copa del Rey": "Copa del Rey",
    "Scottish Premiership": "Scottish Premiership",
    "Super Lig": "Süper Lig",
}


@dataclass
class PalpiteCard:
    id: str
    home: str
    away: str
    competition: str
    market: str
    selection: str
    selection_label_pt: str
    kickoff_label: str | None
    published_label: str | None
    reference_odd: float | None
    status: str
    result: str | None
    score_label: str | None
    date_iso: str
    date_label: str

    @property
    def settled(self) -> bool:
        return (self.result or "") in {"won", "lost", "void"} or self.status in {
            "won",
            "lost",
            "void",
        }

    @property
    def badge(self) -> str | None:
        outcome = self.result or self.status
        if outcome == "won":
            return "acertou"
        if outcome == "lost":
            return "errou"
        if outcome == "void":
            return "anulado"
        return None


@dataclass
class DayHistory:
    date_iso: str
    date_label: str
    tips: list[PalpiteCard]
    n_won: int
    n_lost: int


def today_sp() -> date:
    return datetime.now(SP_TZ).date()


def format_date_br(d: date | str) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return d.strftime("%d/%m/%Y")


def _parse_lome_naive(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).replace(tzinfo=LOME_TZ)
        except ValueError:
            continue
    try:
        # ISO with Z
        if text.endswith("Z"):
            return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(LOME_TZ)
        return datetime.fromisoformat(text).astimezone(LOME_TZ)
    except ValueError:
        return None


def _fmt_sp_time(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(SP_TZ).strftime("%H:%M")


def _fmt_sp_datetime_short(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    local = dt.astimezone(SP_TZ)
    return local.strftime("%d/%m/%Y · %H:%M")


def competition_pt(name: str) -> str:
    return _COMP_PT.get(name, name)


def selection_label_pt(*, market: str, selection: str, home: str, away: str, fallback: str = "") -> str:
    m = (market or "").strip()
    s = (selection or "").strip()
    if m == "1x2":
        if s == "home":
            return f"Vitória {home}"
        if s == "away":
            return f"Vitória {away}"
        if s == "draw":
            return "Empate"
    if m == "double_chance":
        if s == "home_or_draw":
            return f"Dupla chance 1X ({home} ou empate)"
        if s == "away_or_draw":
            return f"Dupla chance X2 (empate ou {away})"
        if s == "home_or_away":
            return f"Dupla chance 12 ({home} ou {away})"
    if m in {"over_25", "over"} or s == "over_25":
        return "Mais de 2.5 gols"
    if m in {"under_25", "under"} or s == "under_25":
        return "Menos de 2.5 gols"
    if m == "btts" or s in {"btts_yes", "btts"}:
        return "Ambas marcam"
    return fallback or s or m


def reference_odd_from_payload(
    *,
    market: str,
    selection: str,
    odds: dict[str, Any] | None,
) -> float | None:
    """Return a stored decimal odd for the tip selection — never invent one."""
    if not isinstance(odds, dict):
        return None
    m = (market or "").strip()
    s = (selection or "").strip()

    def _f(key: str) -> float | None:
        raw = odds.get(key)
        try:
            if raw is None:
                return None
            val = float(raw)
            return val if val > 1.0 else None
        except (TypeError, ValueError):
            return None

    if m == "1x2":
        if s == "home":
            return _f("home")
        if s == "draw":
            return _f("draw")
        if s == "away":
            return _f("away")
    if m in {"over_25", "over"} or s == "over_25":
        return _f("over")
    if m in {"under_25", "under"} or s == "under_25":
        return _f("under")
    # double_chance / btts: no combined odd stored → omit
    return None


def _kickoff_dt(raw: dict[str, Any]) -> datetime | None:
    d = raw.get("date")
    t = raw.get("time")
    if not d or not t:
        return None
    try:
        return datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M").replace(tzinfo=LOME_TZ)
    except ValueError:
        try:
            return datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=LOME_TZ)
        except ValueError:
            return None


def _published_dt(raw: dict[str, Any]) -> datetime | None:
    return _parse_lome_naive(raw.get("telegram_posted_at")) or _parse_lome_naive(raw.get("created_at"))


def _to_card(raw: dict[str, Any]) -> PalpiteCard | None:
    view = _to_view(raw)
    if not view.id or not view.date:
        return None
    odd = reference_odd_from_payload(
        market=view.market,
        selection=str(raw.get("selection") or ""),
        odds=raw.get("odds") if isinstance(raw.get("odds"), dict) else None,
    )
    kick = _kickoff_dt(raw)
    published = _published_dt(raw)
    return PalpiteCard(
        id=view.id,
        home=view.home,
        away=view.away,
        competition=competition_pt(view.competition),
        market=view.market,
        selection=str(raw.get("selection") or ""),
        selection_label_pt=selection_label_pt(
            market=view.market,
            selection=str(raw.get("selection") or ""),
            home=view.home,
            away=view.away,
            fallback=view.selection_label,
        ),
        kickoff_label=_fmt_sp_time(kick),
        published_label=_fmt_sp_time(published),
        reference_odd=odd,
        status=view.status,
        result=view.result,
        score_label=view.score_label,
        date_iso=view.date,
        date_label=format_date_br(view.date),
    )


def list_palpites_for_day(day: date | str | None = None) -> list[PalpiteCard]:
    if day is None:
        day_iso = today_sp().isoformat()
    elif isinstance(day, date):
        day_iso = day.isoformat()
    else:
        day_iso = str(day)[:10]
    cards = [_to_card(t) for t in _load_raw() if t.get("date") == day_iso]
    out = [c for c in cards if c is not None]
    out.sort(key=lambda c: (c.kickoff_label or "", c.home, c.away, c.id))
    return out


def list_history_days(*, exclude_day: date | str | None = None, max_days: int = 7) -> list[DayHistory]:
    if exclude_day is None:
        exclude_iso = today_sp().isoformat()
    elif isinstance(exclude_day, date):
        exclude_iso = exclude_day.isoformat()
    else:
        exclude_iso = str(exclude_day)[:10]

    by_day: dict[str, list[PalpiteCard]] = {}
    for raw in _load_raw():
        d = raw.get("date")
        if not d or d == exclude_iso:
            continue
        card = _to_card(raw)
        if card is None:
            continue
        by_day.setdefault(str(d), []).append(card)

    days_sorted = sorted(by_day.keys(), reverse=True)[:max_days]
    history: list[DayHistory] = []
    for d in days_sorted:
        tips = sorted(by_day[d], key=lambda c: (c.kickoff_label or "", c.home, c.id))
        n_won = sum(1 for t in tips if (t.result or t.status) == "won")
        n_lost = sum(1 for t in tips if (t.result or t.status) == "lost")
        history.append(
            DayHistory(
                date_iso=d,
                date_label=format_date_br(d),
                tips=tips,
                n_won=n_won,
                n_lost=n_lost,
            )
        )
    return history


def tally_last_days(*, days: int = 7, end: date | None = None) -> dict[str, int]:
    """Running tally from real settled tips only (won/lost), last N calendar days ending at end."""
    end_d = end or today_sp()
    start_d = end_d - timedelta(days=days - 1)
    n_won = 0
    n_lost = 0
    for raw in _load_raw():
        d = raw.get("date")
        if not d:
            continue
        try:
            tip_day = date.fromisoformat(str(d)[:10])
        except ValueError:
            continue
        if tip_day < start_d or tip_day > end_d:
            continue
        outcome = raw.get("result") or raw.get("status")
        if outcome == "won":
            n_won += 1
        elif outcome == "lost":
            n_lost += 1
    return {
        "days": days,
        "n_won": n_won,
        "n_lost": n_lost,
        "n_settled": n_won + n_lost,
        "start_iso": start_d.isoformat(),
        "end_iso": end_d.isoformat(),
    }


def page_payload(*, day: date | None = None, history_days: int = 7, tally_days: int = 7) -> dict[str, Any]:
    day_d = day or today_sp()
    today_tips = list_palpites_for_day(day_d)
    history = list_history_days(exclude_day=day_d, max_days=history_days)
    tally = tally_last_days(days=tally_days, end=day_d)
    return {
        "day": day_d,
        "day_iso": day_d.isoformat(),
        "day_label": format_date_br(day_d),
        "today_tips": today_tips,
        "has_today": bool(today_tips),
        "history": history,
        "tally": tally,
    }
