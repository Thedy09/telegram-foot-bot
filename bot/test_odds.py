#!/usr/bin/env python3
"""Tests unitaires cotes : conversion, parse ESPN, merge, pas d'invention."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import odds as od


ESPN_ODDS = {
    "provider": {"id": "100", "name": "DraftKings", "displayName": "DraftKings"},
    "drawOdds": {"moneyLine": 255},
    "overUnder": 2.5,
    "moneyline": {
        "home": {"close": {"odds": "+215"}},
        "away": {"close": {"odds": "+120"}},
        "draw": {"close": {"odds": "+255"}},
    },
    "total": {
        "over": {"close": {"line": "o2.5", "odds": "-130"}},
        "under": {"close": {"line": "u2.5", "odds": "+105"}},
    },
}


class DecimalTests(unittest.TestCase):
    def test_american_plus(self) -> None:
        self.assertEqual(od.american_to_decimal(215), 3.15)
        self.assertEqual(od.to_decimal("+215"), 3.15)

    def test_american_minus(self) -> None:
        self.assertEqual(od.american_to_decimal(-130), 1.77)
        self.assertEqual(od.to_decimal("-130"), 1.77)

    def test_already_decimal(self) -> None:
        self.assertEqual(od.to_decimal(2.15), 2.15)
        self.assertEqual(od.to_decimal("1.90"), 1.90)

    def test_empty(self) -> None:
        self.assertIsNone(od.to_decimal(None))
        self.assertIsNone(od.to_decimal(""))
        self.assertIsNone(od.to_decimal(0))


class EspnParseTests(unittest.TestCase):
    def test_snapshot_1x2_and_totals(self) -> None:
        snap = od.snapshot_from_espn_competition({"odds": [ESPN_ODDS]})
        self.assertIsNotNone(snap)
        assert snap is not None
        self.assertEqual(snap["book"], "espn")
        self.assertFalse(snap["partner"])
        self.assertEqual(snap["home"], 3.15)
        self.assertEqual(snap["away"], 2.20)
        self.assertEqual(snap["draw"], 3.55)
        self.assertEqual(snap["over_25"], 1.77)
        self.assertEqual(snap["under_25"], 2.05)
        self.assertIn("DraftKings", snap["label"])

    def test_null_odds(self) -> None:
        self.assertIsNone(od.snapshot_from_espn_competition({"odds": None}))
        self.assertIsNone(od.snapshot_from_espn_competition({"odds": []}))
        self.assertIsNone(od.snapshot_from_espn_competition({}))

    def test_never_invents_partner_books(self) -> None:
        snap = od.snapshot_from_espn_competition({"odds": [ESPN_ODDS]})
        assert snap is not None
        self.assertNotIn(snap["book"], {"onexbet", "1xbet", "betwinner"})
        self.assertFalse(snap["partner"])


class MergeTests(unittest.TestCase):
    def test_ingest_and_partner_compare(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        old = od.STATE_PATH
        try:
            od.STATE_PATH = tmp / "odds.json"
            matches = [
                {
                    "id": "401",
                    "home": "Racing Santander",
                    "away": "Villarreal",
                    "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "source": "esp.1",
                    "odds_snapshot": od.snapshot_from_espn_competition({"odds": [ESPN_ODDS]}),
                }
            ]
            cache = od.ingest_snapshots(matches, persist=True)
            books = cache["matches"]["401"]["books"]
            self.assertEqual(len(books), 1)
            self.assertFalse(od.partner_compare_available(books))
            books.append(
                {
                    "book": "onexbet",
                    "label": "1xBet",
                    "partner": True,
                    "home": 3.10,
                    "draw": 3.40,
                    "away": 2.25,
                }
            )
            self.assertFalse(od.partner_compare_available(books))
            books.append(
                {
                    "book": "betwinner",
                    "label": "BetWinner",
                    "partner": True,
                    "home": 3.05,
                    "draw": 3.50,
                    "away": 2.30,
                }
            )
            self.assertTrue(od.partner_compare_available(books))
        finally:
            od.STATE_PATH = old

    def test_names_match(self) -> None:
        self.assertTrue(od.names_match("Villarreal", "Villarreal CF"))
        self.assertFalse(od.names_match("Arsenal", "Chelsea"))


class OddsApiDisabledTests(unittest.TestCase):
    def test_no_key_returns_empty(self) -> None:
        with patch.dict("os.environ", {"ODDS_API_KEY": ""}, clear=False):
            with patch.object(od, "_odds_cfg", return_value={}):
                self.assertEqual(od.fetch_odds_api(), [])


class EspnOddsDayByDayTests(unittest.TestCase):
    def test_queries_single_day_never_range(self) -> None:
        seen_dates: list[str] = []

        class FakeResp:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "events": [
                        {
                            "id": "501",
                            "date": "2026-12-06T18:00:00Z",
                            "competitions": [
                                {
                                    "odds": [ESPN_ODDS],
                                    "competitors": [
                                        {"homeAway": "home", "team": {"displayName": "Arsenal"}},
                                        {"homeAway": "away", "team": {"displayName": "Chelsea"}},
                                    ],
                                }
                            ],
                        }
                    ]
                }

        class FakeSession:
            def get(self, _url: str, *, params: dict, **_kwargs):
                seen_dates.append(str(params.get("dates") or ""))
                return FakeResp()

        with (
            patch.object(
                od,
                "_league_sources",
                return_value=[{"slug": "eng.1", "url": "https://example.test/eng.1/scoreboard"}],
            ),
            patch.object(od, "get_thread_session", return_value=FakeSession()),
        ):
            rows = od.fetch_espn_odds(lookahead_days=2)

        self.assertEqual(len(seen_dates), 3)
        for d in seen_dates:
            self.assertNotIn("-", d)
            self.assertEqual(len(d), 8)
        # Même event id sur 3 jours -> dédupliqué
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "501")


if __name__ == "__main__":
    unittest.main()
