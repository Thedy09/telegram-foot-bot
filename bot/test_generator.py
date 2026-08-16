#!/usr/bin/env python3
"""Filtre anti-fuite : l'IA ne doit jamais publier sa consigne (post 547)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import generator as gen

LEAK_547 = (
    "We need to produce a Telegram post in French, for African Francophone "
    "audience, length 80-130 words, max 4 emojis, no CAPS LOCK, no spam, "
    "no banned phrases. Must have the title short, then provide the real "
    "match info? The user gave new request: they want a post that convinces "
    "a new bettor to open an account 1xBet AND/OR BetWinner (both links, "
    "at equality). Benefits: ~2 minutes, XOF, Mobile Money, code promo "
    "BetWinner, pronos gratuits on the channel. No NE RATE PAS, no "
    "artificial urgency. Adult tone, short sentences.\n\n"
    "We need to include both links exactly as provided. Must include code "
    "promo BetWinner THD09. Must also include the responsible gambling "
    "mention at end."
)

PRO_POST = (
    "Nouveau compte — bonus bienvenue\n\n"
    "Pas encore de bookmaker ? Compte en environ 2 minutes, devise XOF, "
    "Mobile Money selon le pays.\n\n"
    "1xBet et BetWinner : mêmes marchés, cotes à comparer.\n"
    "Code BetWinner : THD09\n\n"
    "1xBet : https://example.com/1x\n"
    "BetWinner : https://example.com/bw\n\n"
    "18+ · Jouer responsable."
)


class PublishablePostTests(unittest.TestCase):
    def test_real_leak_from_channel_is_rejected(self) -> None:
        self.assertFalse(gen.is_publishable_post(LEAK_547))

    def test_instruction_opening_rejected(self) -> None:
        self.assertFalse(
            gen.is_publishable_post(
                "The user gave new request: write a promo. Must include both links."
            )
        )

    def test_all_lowercase_dump_rejected(self) -> None:
        blob = (
            "sélection du jour\n"
            "liverpool vs como\n"
            "match amical clubs aujourd'hui à 10:30 victoire de liverpool "
            "le club joue dans ses bases pour préparer la saison confiance "
            "85 pourcent mise 1 pourcent bankroll nottingham forest vs brest"
        )
        self.assertFalse(gen.is_publishable_post(blob))

    def test_empty_or_short_rejected(self) -> None:
        self.assertFalse(gen.is_publishable_post(""))
        self.assertFalse(gen.is_publishable_post("ok"))

    def test_professional_french_post_accepted(self) -> None:
        self.assertTrue(gen.is_publishable_post(PRO_POST))

    def test_bank_promo_templates_accepted(self) -> None:
        sample = (
            "Inscription en 3 étapes\n\n"
            "1. Choisis 1xBet ou BetWinner\n"
            "2. Pays + devise locale (XOF au Togo)\n"
            "3. Dépôt Mobile Money, puis active le bonus\n\n"
            "Code BetWinner : THD09\n"
            "Les pronos du canal restent gratuits."
        )
        self.assertTrue(gen.is_publishable_post(sample))

    def test_invented_confidence_percent_rejected(self) -> None:
        blob = (
            "Prono du jour\n\n"
            "Racing Santander vs Villarreal\n"
            "Victoire Villarreal, confiance 85% mise 1% bankroll.\n"
            "1xBet : https://example.com/1x\n"
            "BetWinner : https://example.com/bw\n"
            "18+ · Jouer responsable."
        )
        self.assertFalse(gen.is_publishable_post(blob))

    def test_easy_win_hype_rejected(self) -> None:
        blob = (
            "Affiche à suivre\n\n"
            "Victoire facile de Liverpool, écart technique net.\n"
            "On gagne ce soir sans forcer.\n"
            "1xBet : https://example.com/1x\n"
            "BetWinner : https://example.com/bw\n"
            "18+ · Jouer responsable."
        )
        self.assertFalse(gen.is_publishable_post(blob))

    def test_truncate_keeps_cta_and_footer(self) -> None:
        body = "Analyse " + ("x" * 1100)
        text = (
            f"{body}\n\n"
            "1xBet : https://example.com/1x\n"
            "BetWinner : https://example.com/bw\n"
            "18+ · Jouer responsable."
        )
        out = gen.truncate_telegram_caption(text, limit=1024)
        self.assertLessEqual(len(out), 1024)
        self.assertIn("1xBet", out)
        self.assertIn("BetWinner", out)
        self.assertIn("18+", out)


if __name__ == "__main__":
    unittest.main()
