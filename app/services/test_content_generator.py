"""Regression: Championship (eng.2) ne doit pas être étiqueté Ligue des Champions."""

from __future__ import annotations

from app.services.content_generator import _FixturePick, _bucket, _context_line


def test_bucket_championship_is_league_not_ucl() -> None:
    assert _bucket("Championship", "eng.2") == "league"
    assert _bucket("Championship", "") == "league"
    assert _bucket("EFL Championship", "eng.2") == "league"


def test_bucket_true_ucl_still_ucl() -> None:
    assert _bucket("Ligue des Champions", "uefa.champions") == "ucl"
    assert _bucket("UEFA Champions League", "uefa.champions") == "ucl"
    assert _bucket("Champions League", "") == "ucl"


def test_bucket_caf_champions_stays_caf() -> None:
    assert _bucket("CAF Champions League", "caf.champions") == "caf"


def test_context_line_championship_not_ucl_copy() -> None:
    fx = _FixturePick(
        league="Championship",
        country="eng.2",
        home="Watford",
        away="Preston North End",
        date_label="2026-09-08 18:45",
        venue="Watford / Vicarage Road",
        source="eng.2",
    )
    line = _context_line(fx, "08/09 à 18:45 (heure de Lomé)")
    assert "Ligue des Champions" not in line
    assert "Intensité européenne" not in line
    assert "Championship" in line
    assert "Match de championnat" in line
