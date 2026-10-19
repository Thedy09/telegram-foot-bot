#!/usr/bin/env python3
"""La légende Facebook ne doit plus porter de signaux de paris."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import facebook_copy as fc

TG = "https://t.me/betandwin91"


class FacebookCaptionTests(unittest.TestCase):
    def test_strips_bookmaker_disclaimer_without_a_question(self) -> None:
        text = (
            "Premier League\n"
            "Arsenal vs Chelsea\n"
            "Aujourd'hui · 20:00\n\n"
            "Sélection : Victoire Arsenal\n"
            "1xBet : https://example.com/1x\n"
            "BetWinner : https://example.com/bw\n"
            "Code BetWinner : THD09\n"
            "⚠️ 18+ | Les paris comportent des risques. "
            "Jouez avec modération. Interdit aux mineurs.\n"
            "18+ · Jouer responsable."
        )
        out = fc.facebook_caption(text, TG)
        self.assertIn("Arsenal vs Chelsea", out)
        self.assertIn("20:00", out)
        self.assertNotIn("1xBet", out)
        self.assertNotIn("BetWinner", out)
        self.assertNotIn("THD09", out)
        self.assertNotIn("18+", out)
        self.assertIn("Sélection : Victoire Arsenal", out)
        self.assertNotIn("paris comportent", out)
        self.assertIn(TG, out)
        self.assertNotIn("Quel score", out)
        self.assertNotIn("Tu vois", out)
        self.assertNotIn("Tu suis", out)
        self.assertNotIn("commentaire", out.lower())
        again = fc.facebook_caption(out, TG)
        self.assertEqual(again.count(TG), 1)
        self.assertNotIn("?", again)

    def test_keeps_paris_saint_germain(self) -> None:
        out = fc.facebook_caption("Paris Saint-Germain vs Marseille\nLigue 1", TG)
        self.assertIn("Paris Saint-Germain", out)
        self.assertNotIn("1xBet", out)

    def test_keeps_winning_pick(self) -> None:
        text = (
            "Prono gagné — stats du match\n\n"
            "Premier League\n"
            "Arsenal vs Chelsea\n"
            "Sélection : Victoire Arsenal\n"
            "Score : Arsenal 2-0 Chelsea\n"
            "1xBet : https://example.com/1x\n"
        )
        out = fc.facebook_caption(text, TG)
        self.assertIn("Prono gagné", out)
        self.assertIn("Victoire Arsenal", out)
        self.assertIn("2-0", out)
        self.assertNotIn("1xBet", out)
        self.assertNotIn("example.com", out)


if __name__ == "__main__":
    unittest.main()
