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
    "Ligue des Nations CONCACAF": "Liga das Nações CONCACAF",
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
    "Scottish League Cup": "Copa da Liga Escocesa",
    "Super Lig": "Süper Lig",
    "Pro League Belgique": "Pro League (Bélgica)",
    "Super League Grèce": "Super League (Grécia)",
    "Bundesliga Autriche": "Bundesliga (Áustria)",
    "Eredivisie": "Eredivisie",
    "DFB-Pokal": "DFB-Pokal",
    "KNVB Beker": "KNVB Beker",
    "Liga Profesional Argentina": "Liga Profissional Argentina",
    "Brasileirão": "Brasileirão",
    "Coppa Italia": "Coppa Italia",
    "Liga MX": "Liga MX",
    "Taça de Portugal": "Taça de Portugal",
    "MLS": "MLS",
    "FA Cup": "FA Cup",
    "Coupe de France": "Copa da França",
}

_COUNTRY_SUFFIX_PT = {
    "Belgique": "Bélgica",
    "Grèce": "Grécia",
    "Autriche": "Áustria",
    "France": "França",
    "Italie": "Itália",
    "Espagne": "Espanha",
    "Allemagne": "Alemanha",
    "Pays-Bas": "Países Baixos",
    "Portugal": "Portugal",
    "Turquie": "Turquia",
    "Angleterre": "Inglaterra",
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
    kickoff_sort: str  # absolute ISO for chronological sort (not SP clock string)
    published_label: str | None  # HH:MM or "DD/MM/AAAA às HH:MM" when cross-day
    published_display: str | None  # full « Publicado … » phrase, or None if not posted
    telegram_posted: bool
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
        """Public result badge — only for tips actually posted to the channel."""
        if not self.telegram_posted:
            return None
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
        if text.endswith("Z"):
            return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(LOME_TZ)
        return datetime.fromisoformat(text).astimezone(LOME_TZ)
    except ValueError:
        return None


def _fmt_sp_time(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(SP_TZ).strftime("%H:%M")


def telegram_posted_at(raw: dict[str, Any]) -> str | None:
    """Return the raw telegram_posted_at string when present and non-empty."""
    value = raw.get("telegram_posted_at")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def is_telegram_posted(raw: dict[str, Any]) -> bool:
    return telegram_posted_at(raw) is not None


def competition_pt(name: str) -> str:
    raw = (name or "").strip()
    if not raw:
        return "Football"
    if raw in _COMP_PT:
        return _COMP_PT[raw]
    for fr, pt in _COUNTRY_SUFFIX_PT.items():
        suffix = f" {fr}"
        if raw.endswith(suffix):
            stem = raw[: -len(suffix)]
            # "Coupe de France" — country is part of the title, not a qualifier
            if stem.endswith((" de", " du", " des", " da", " d'")):
                return raw
            return f"{stem} ({pt})"
    return raw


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
    if m == "btts" or s in {"btts_yes", "btts_no", "btts"}:
        if s in {"btts_no", "no"}:
            return "Ambas não marcam"
        if s in {"btts_yes", "yes", "btts"}:
            return "Ambas marcam"
        # Unknown btts selection — do not invent "yes"
        return fallback or s or m
    return fallback or s or m


def reference_odd_from_payload(
    *,
    market: str,
    selection: str,
    odds: dict[str, Any] | None,
) -> float | None:
    """Return a stored decimal odd for the tip selection — never invent one.

    Over/under 2.5 tips only use odds.over/under when totals_line is missing or 2.5.
    """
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

    is_ou = m in {"over_25", "under_25", "over", "under"} or s in {"over_25", "under_25"}
    if is_ou:
        line_raw = odds.get("totals_line")
        if line_raw is not None:
            try:
                if abs(float(line_raw) - 2.5) > 1e-9:
                    return None
            except (TypeError, ValueError):
                return None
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
    """Only channel publication time — never fall back to created_at."""
    return _parse_lome_naive(telegram_posted_at(raw))


def _published_label(*, published: datetime | None, tip_date_iso: str) -> str | None:
    if published is None:
        return None
    local = published.astimezone(SP_TZ)
    time_part = local.strftime("%H:%M")
    try:
        tip_day = date.fromisoformat(tip_date_iso[:10])
    except ValueError:
        tip_day = None
    if tip_day is not None and local.date() != tip_day:
        return f"{local.strftime('%d/%m/%Y')} às {time_part}"
    return time_part


def _published_display(label: str | None) -> str | None:
    if not label:
        return None
    if " às " in label:
        return f"Publicado em {label}"
    return f"Publicado às {label}"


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
    posted = is_telegram_posted(raw)
    pub_label = _published_label(published=published, tip_date_iso=view.date) if posted else None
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
        kickoff_sort=kick.isoformat() if kick else f"{view.date}T99:99:99",
        published_label=pub_label,
        published_display=_published_display(pub_label),
        telegram_posted=posted,
        reference_odd=odd,
        status=view.status,
        result=view.result,
        score_label=view.score_label if posted else None,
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
    out.sort(key=lambda c: (c.kickoff_sort, c.home, c.away, c.id))
    return out


def list_history_days(*, exclude_day: date | str | None = None, max_days: int = 7) -> list[DayHistory]:
    """Past days only, and only tips actually posted to Telegram."""
    if exclude_day is None:
        exclude_iso = today_sp().isoformat()
    elif isinstance(exclude_day, date):
        exclude_iso = exclude_day.isoformat()
    else:
        exclude_iso = str(exclude_day)[:10]

    by_day: dict[str, list[PalpiteCard]] = {}
    for raw in _load_raw():
        d = raw.get("date")
        if not d or str(d) >= exclude_iso:
            continue
        if not is_telegram_posted(raw):
            continue
        card = _to_card(raw)
        if card is None:
            continue
        by_day.setdefault(str(d), []).append(card)

    days_sorted = sorted(by_day.keys(), reverse=True)[:max_days]
    history: list[DayHistory] = []
    for d in days_sorted:
        tips = sorted(by_day[d], key=lambda c: (c.kickoff_sort, c.home, c.id))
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
    """Settled won/lost tally for tips posted to Telegram only."""
    end_d = end or today_sp()
    start_d = end_d - timedelta(days=days - 1)
    n_won = 0
    n_lost = 0
    for raw in _load_raw():
        if not is_telegram_posted(raw):
            continue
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
