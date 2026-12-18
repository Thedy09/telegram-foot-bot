"""Unit tests for pt-BR palpites helpers — no invented odds/results."""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

from app.services.palpites_pt import (
    competition_pt,
    format_date_br,
    list_history_days,
    list_palpites_for_day,
    page_payload,
    reference_odd_from_payload,
    selection_label_pt,
    tally_last_days,
    _to_card,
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
    assert (
        selection_label_pt(market="btts", selection="btts_yes", home="A", away="B")
        == "Ambas marcam"
    )
    assert (
        selection_label_pt(market="btts", selection="btts_no", home="A", away="B")
        == "Ambas não marcam"
    )


def test_reference_odd_never_invented_for_double_chance_or_wrong_line():
    odds = {"home": 1.5, "draw": 4.0, "away": 6.0, "over": 2.1, "under": 1.7}
    assert reference_odd_from_payload(market="1x2", selection="home", odds=odds) == 1.5
    assert reference_odd_from_payload(market="over_25", selection="over_25", odds=odds) == 2.1
    assert (
        reference_odd_from_payload(market="double_chance", selection="home_or_draw", odds=odds)
        is None
    )
    assert reference_odd_from_payload(market="1x2", selection="home", odds=None) is None
    # Price belongs to totals_line 3.5 — must not be shown as 2.5
    wrong_line = {"over": 2.05, "under": 1.77, "totals_line": 3.5}
    assert (
        reference_odd_from_payload(market="over_25", selection="over_25", odds=wrong_line)
        is None
    )
    ok_line = {"over": 1.9, "under": 1.9, "totals_line": 2.5}
    assert reference_odd_from_payload(market="over_25", selection="over_25", odds=ok_line) == 1.9


def test_format_date_br():
    assert format_date_br(date(2026, 12, 17)) == "17/12/2026"
    assert format_date_br("2026-12-17") == "17/12/2026"


def test_competition_pt_french_country_suffixes():
    assert competition_pt("Pro League Belgique") == "Pro League (Bélgica)"
    assert competition_pt("Super League Grèce") == "Super League (Grécia)"
    assert competition_pt("Bundesliga Autriche") == "Bundesliga (Áustria)"
    assert competition_pt("Ligue Conférence") == "Liga Conferência"
    assert competition_pt("Coupe de France") == "Copa da França"
    # Unmapped "… de <pays>" keeps the French title (no "Coupe de (França)")
    assert competition_pt("Championnat de France") == "Championnat de France"


def test_published_label_only_from_telegram_posted_at():
    base = {
        "id": "t1",
        "date": "2026-12-17",
        "time": "20:00",
        "home": "A",
        "away": "B",
        "competition": "Ligue 1",
        "market": "1x2",
        "selection": "home",
        "selection_label": "Victoire A",
        "status": "pending",
        "result": None,
        "created_at": "2026-12-17 00:01",
    }
    unposted = _to_card(base)
    assert unposted is not None
    assert unposted.telegram_posted is False
    assert unposted.published_label is None
    assert unposted.published_display is None

    posted = _to_card({**base, "telegram_posted_at": "2026-12-17 09:02"})
    assert posted is not None
    assert posted.telegram_posted is True
    assert posted.published_label == "06:02"  # 09:02 Lomé → 06:02 São Paulo
    assert posted.published_display == "Publicado às 06:02"

    # Posted the evening before match day → include the calendar date
    prior = _to_card({**base, "telegram_posted_at": "2026-12-16 22:30"})
    assert prior is not None
    assert prior.published_display == "Publicado em 16/12/2026 às 19:30"


def test_unposted_settled_tip_has_no_public_badge():
    card = _to_card(
        {
            "id": "settled-unposted",
            "date": "2026-12-17",
            "time": "20:00",
            "home": "A",
            "away": "B",
            "competition": "Ligue 1",
            "market": "1x2",
            "selection": "home",
            "status": "won",
            "result": "won",
            "score_label": "A 2-0 B",
            "created_at": "2026-12-17 00:01",
            "telegram_posted_at": None,
        }
    )
    assert card is not None
    assert card.telegram_posted is False
    assert card.badge is None
    assert card.score_label is None
    assert card.published_display is None


def test_kickoff_sort_uses_absolute_datetime_not_sp_clock():
    early_lome = _to_card(
        {
            "id": "early",
            "date": "2026-12-17",
            "time": "01:00",
            "home": "Early",
            "away": "B",
            "competition": "Ligue 1",
            "market": "1x2",
            "selection": "home",
            "status": "pending",
            "telegram_posted_at": "2026-12-16 09:00",
        }
    )
    late_lome = _to_card(
        {
            "id": "late",
            "date": "2026-12-17",
            "time": "20:00",
            "home": "Late",
            "away": "B",
            "competition": "Ligue 1",
            "market": "1x2",
            "selection": "home",
            "status": "pending",
            "telegram_posted_at": "2026-12-16 09:00",
        }
    )
    assert early_lome and late_lome
    # 01:00 Lomé → 22:00 previous evening SP; still sorts before 20:00 Lomé
    assert early_lome.kickoff_sort < late_lome.kickoff_sort
    assert early_lome.kickoff_label == "22:00"
    assert late_lome.kickoff_label == "17:00"


def test_history_and_tally_exclude_unposted_and_future_days():
    tips = [
        {
            "id": "past-posted",
            "date": "2026-12-16",
            "time": "18:00",
            "home": "X",
            "away": "Y",
            "competition": "La Liga",
            "market": "1x2",
            "selection": "home",
            "status": "won",
            "result": "won",
            "telegram_posted_at": "2026-12-16 09:00",
            "created_at": "2026-12-16 03:00",
        },
        {
            "id": "past-unposted",
            "date": "2026-12-16",
            "time": "19:00",
            "home": "U",
            "away": "V",
            "competition": "La Liga",
            "market": "1x2",
            "selection": "away",
            "status": "lost",
            "result": "lost",
            "telegram_posted_at": None,
            "created_at": "2026-12-16 03:00",
        },
        {
            "id": "future-posted",
            "date": "2026-12-20",
            "time": "18:00",
            "home": "F",
            "away": "G",
            "competition": "La Liga",
            "market": "1x2",
            "selection": "home",
            "status": "pending",
            "result": None,
            "telegram_posted_at": "2026-12-17 09:00",
            "created_at": "2026-12-17 00:01",
        },
        {
            "id": "today-unposted",
            "date": "2026-12-17",
            "time": "20:00",
            "home": "T",
            "away": "W",
            "competition": "Ligue Conférence",
            "market": "1x2",
            "selection": "home",
            "status": "pending",
            "result": None,
            "telegram_posted_at": None,
            "created_at": "2026-12-17 00:01",
        },
    ]
    with patch("app.services.palpites_pt._load_raw", return_value=tips):
        today = list_palpites_for_day(date(2026, 12, 17))
        assert len(today) == 1
        assert today[0].id == "today-unposted"
        assert today[0].published_label is None
        assert today[0].telegram_posted is False

        history = list_history_days(exclude_day=date(2026, 12, 17), max_days=7)
        assert len(history) == 1
        assert history[0].date_iso == "2026-12-16"
        assert [t.id for t in history[0].tips] == ["past-posted"]

        tally = tally_last_days(days=7, end=date(2026, 12, 17))
        assert tally["n_won"] == 1
        assert tally["n_lost"] == 0
        assert tally["n_settled"] == 1


def test_page_payload_and_tally_use_real_tips():
    payload = page_payload(day=date(2026, 12, 16), history_days=3, tally_days=7)
    assert payload["day_label"] == "16/12/2026"
    assert payload["has_today"] is True
    assert all(t.date_iso == "2026-12-16" for t in payload["today_tips"])
    # Only posted tips count in history/tally helpers; today's list may include unposted
    for day in payload["history"]:
        assert all(t.telegram_posted for t in day.tips)
        assert day.date_iso < "2026-12-16"
    settled = [t for t in payload["today_tips"] if t.settled and t.telegram_posted]
    if settled:
        assert all(t.badge in {"acertou", "errou", "anulado"} for t in settled)
    tally = tally_last_days(days=7, end=date(2026, 12, 16))
    assert tally["n_settled"] == tally["n_won"] + tally["n_lost"]
    assert tally["n_settled"] >= 0
