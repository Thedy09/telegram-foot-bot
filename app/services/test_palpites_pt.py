"""Unit tests for pt-BR palpites helpers — no invented odds/results."""

from __future__ import annotations

from datetime import date

from app.services.palpites_pt import (
    format_date_br,
    page_payload,
    reference_odd_from_payload,
    selection_label_pt,
    tally_last_days,
)


def test_selection_label_pt_from_structured_fields():
    assert (
        selection_label_pt(market="1x2", selection="home", home="Ajax", away="Getafe")
        == "Vitória Ajax"
    )
    assert (
        selection_label_pt(
            market="double_chance",
            selection="away_or_draw",
            home="A",
            away="B",
        )
        == "Dupla chance X2 (empate ou B)"
    )
    assert (
        selection_label_pt(market="over_25", selection="over_25", home="A", away="B")
        == "Mais de 2.5 gols"
    )


def test_reference_odd_never_invented_for_double_chance():
    odds = {"home": 1.5, "draw": 4.0, "away": 6.0, "over": 2.1, "under": 1.7}
    assert reference_odd_from_payload(market="1x2", selection="home", odds=odds) == 1.5
    assert reference_odd_from_payload(market="over_25", selection="over_25", odds=odds) == 2.1
    assert (
        reference_odd_from_payload(market="double_chance", selection="home_or_draw", odds=odds)
        is None
    )
    assert reference_odd_from_payload(market="1x2", selection="home", odds=None) is None


def test_format_date_br():
    assert format_date_br(date(2026, 12, 17)) == "17/12/2026"
    assert format_date_br("2026-12-17") == "17/12/2026"


def test_page_payload_and_tally_use_real_tips():
    payload = page_payload(day=date(2026, 12, 16), history_days=3, tally_days=7)
    assert payload["day_label"] == "16/12/2026"
    assert payload["has_today"] is True
    assert all(t.date_iso == "2026-12-16" for t in payload["today_tips"])
    # 16/12 had settled tips in fixtures — badges only from real results
    settled = [t for t in payload["today_tips"] if t.settled]
    assert settled
    assert all(t.badge in {"acertou", "errou", "anulado"} for t in settled)
    tally = tally_last_days(days=7, end=date(2026, 12, 16))
    assert tally["n_settled"] == tally["n_won"] + tally["n_lost"]
    assert tally["n_settled"] >= 0
