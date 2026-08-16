"""Lecture des pronos validés depuis bot/state/tips.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TIPS_PATH = ROOT / "bot" / "state" / "tips.json"


@dataclass
class TipView:
    id: str
    home: str
    away: str
    competition: str
    selection_label: str
    confidence: str
    result: str | None
    status: str
    score_label: str | None
    date: str | None
    when_label: str
    validated_at: str | None
    created_at: str | None
    market: str
    match_stats: dict | None = None

    @property
    def won(self) -> bool:
        return (self.result or self.status) == "won"

    @property
    def settled(self) -> bool:
        return (self.result or "") in {"won", "lost", "void"} or self.status in {
            "won",
            "lost",
            "void",
        }


def _load_raw() -> list[dict[str, Any]]:
    if not TIPS_PATH.exists():
        return []
    try:
        data = json.loads(TIPS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(data, list):
        return data
    return list(data.get("tips") or [])


def _to_view(t: dict[str, Any]) -> TipView:
    return TipView(
        id=str(t.get("id") or ""),
        home=str(t.get("home") or "?"),
        away=str(t.get("away") or "?"),
        competition=str(t.get("competition") or "Football"),
        selection_label=str(t.get("selection_label") or t.get("selection") or ""),
        confidence=str(t.get("confidence") or ""),
        result=t.get("result"),
        status=str(t.get("status") or ""),
        score_label=t.get("score_label"),
        date=t.get("date"),
        when_label=str(t.get("when_label") or ""),
        validated_at=t.get("validated_at"),
        created_at=t.get("created_at"),
        market=str(t.get("market") or ""),
        match_stats=t.get("match_stats") if isinstance(t.get("match_stats"), dict) else None,
    )


def list_tips(*, settled_only: bool = False, won_only: bool = False, limit: int = 50) -> list[TipView]:
    tips = [_to_view(t) for t in _load_raw()]
    tips = [t for t in tips if t.id]
    if won_only:
        tips = [t for t in tips if t.won]
    elif settled_only:
        tips = [t for t in tips if t.settled]
    tips.sort(key=lambda t: t.validated_at or t.created_at or t.date or "", reverse=True)
    return tips[:limit]


def list_open_tips_for_day(day: str | None = None, limit: int = 8) -> list[TipView]:
    """Pronos encore ouverts pour un jour (heure Lomé)."""
    if not day:
        try:
            cfg = json.loads((ROOT / "bot" / "config.json").read_text(encoding="utf-8"))
            tz = str(cfg.get("timezone") or "Africa/Lome")
        except Exception:
            tz = "Africa/Lome"
        from datetime import datetime
        from zoneinfo import ZoneInfo

        day = datetime.now(ZoneInfo(tz)).date().isoformat()
    tips = [_to_view(t) for t in _load_raw() if t.get("id")]
    open_tips = [t for t in tips if t.date == day and not t.settled]
    open_tips.sort(key=lambda t: t.when_label or t.date or "")
    return open_tips[:limit]


def get_tip(tip_id: str) -> TipView | None:
    for t in list_tips(limit=500):
        if t.id == tip_id:
            return t
    return None


def results_stats() -> dict[str, Any]:
    tips = list_tips(settled_only=True, limit=500)
    wins = sum(1 for t in tips if t.won)
    losses = sum(1 for t in tips if (t.result or t.status) == "lost")
    settled = wins + losses
    hit = round(100 * wins / settled, 1) if settled else 0.0
    return {
        "n_settled": settled,
        "n_wins": wins,
        "n_losses": losses,
        "hit_rate": hit,
        "recent_wins": list_tips(won_only=True, limit=6),
    }
