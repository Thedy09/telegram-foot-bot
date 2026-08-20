#!/usr/bin/env python3
"""Objectivité des pronos : skip amicaux, barème, pas de 2e avis."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import predictions as pred


class PickMarketTests(unittest.TestCase):
    def test_skip_friendly_by_default(self) -> None:
        match = {
            "home": "CD Minera",
            "away": "Ho Chi Minh",
            "source": "club.friendly",
            "stage": "Match amical clubs",
            "id": "1",
        }
        with patch.object(pred, "_pred_cfg", return_value={"allow_friendlies": False}):
            self.assertIsNone(pred._pick_market(match))

    def test_league_without_odds_is_1x_prudente(self) -> None:
        match = {
            "home": "Arsenal",
            "away": "Chelsea",
            "source": "eng.1",
            "stage": "Premier League",
            "id": "1",
        }
        with patch.object(pred, "_odds_1x2", return_value=(None, None, None, "")):
            market = pred._pick_market(match)
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "double_chance")
        self.assertEqual(market["confidence"], "prudente")
        self.assertNotIn("%", market["confidence"])

    def test_short_home_favorite_is_bonne(self) -> None:
        match = {
            "home": "Arsenal",
            "away": "Wolves",
            "source": "eng.1",
            "stage": "Premier League",
            "id": "1",
        }
        with patch.object(pred, "_odds_1x2", return_value=(1.40, 4.50, 8.00, "ESPN")):
            market = pred._pick_market(match)
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "double_chance")
        self.assertEqual(market["confidence"], "bonne")

    def test_extra_european_leagues_accepted(self) -> None:
        for src, stage in (
            ("tur.1", "Super Lig"),
            ("sco.1", "Scottish Premiership"),
            ("eng.2", "Championship"),
            ("gre.1", "Super League Grèce"),
            ("sui.1", "Super League Suisse"),
            ("aut.1", "Bundesliga Autriche"),
        ):
            match = {
                "home": "Home",
                "away": "Away",
                "source": src,
                "stage": stage,
                "id": src,
            }
            with patch.object(pred, "_odds_1x2", return_value=(None, None, None, "")):
                self.assertIsNotNone(pred._pick_market(match), src)

    def test_portugal_league_accepted(self) -> None:
        match = {
            "home": "Benfica",
            "away": "Porto",
            "source": "por.1",
            "stage": "Primeira Liga",
            "id": "9",
        }
        with patch.object(pred, "_odds_1x2", return_value=(None, None, None, "")):
            self.assertIsNotNone(pred._pick_market(match))

    def test_youth_side_skipped(self) -> None:
        match = {
            "home": "Ajax U21",
            "away": "PSV",
            "source": "ned.1",
            "stage": "Eredivisie",
            "id": "2",
        }
        self.assertIsNone(pred._pick_market(match))


class DigestTests(unittest.TestCase):
    def test_empty_digest_when_no_tips(self) -> None:
        with patch.object(pred, "public_tips_today", return_value=[]):
            self.assertEqual(pred.build_daily_digest(), "")

    def test_digest_relays_engine_selection(self) -> None:
        tip = {
            "home": "Racing Santander",
            "away": "Villarreal",
            "competition": "La Liga",
            "date": "2026-08-16",
            "time": "18:00",
            "selection_label": "Match nul",
            "confidence": "prudente",
        }
        with patch.object(pred, "public_tips_today", return_value=[tip]):
            text = pred.build_daily_digest()
        self.assertIn("Match nul", text)
        self.assertIn("Racing Santander", text)
        self.assertNotIn("Victoire Villarreal", text)
        self.assertNotIn("85%", text)
        self.assertNotIn("Pourquoi", text)


class CaptionTests(unittest.TestCase):
    """Les posts publient la sélection sans justification du choix."""

    def _tip(self) -> dict:
        return {
            "id": "test-tip",
            "home": "Arsenal",
            "away": "Chelsea",
            "competition": "Premier League",
            "date": "2026-08-16",
            "time": "18:00",
            "selection_label": "Double chance 1X (Arsenal ou nul)",
            "confidence": "moyenne",
            "odds": {"home": 1.80, "draw": 3.60, "away": 4.20, "source": "1xBet"},
        }

    def test_caption_has_no_reason_line(self) -> None:
        for for_facebook in (False, True):
            text = pred._build_caption(self._tip(), for_facebook=for_facebook)
            self.assertIn("Sélection :", text)
            self.assertIn("Confiance :", text)
            self.assertNotIn("Pourquoi", text)


if __name__ == "__main__":
    unittest.main()
