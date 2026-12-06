#!/usr/bin/env python3
"""Objectivité des pronos : marchés diversifiés, skip si trop mou, copy = sélection."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import predictions as pred

_EMPTY_1X2 = (None, None, None, "")
_EMPTY_OU = (None, None, None)


def _league(
    *,
    home: str = "Arsenal",
    away: str = "Wolves",
    source: str = "eng.1",
    stage: str = "Premier League",
    event_id: str = "1",
) -> dict:
    return {
        "home": home,
        "away": away,
        "source": source,
        "stage": stage,
        "id": event_id,
    }


def _pick(
    match: dict,
    odds: tuple,
    totals: tuple = _EMPTY_OU,
) -> dict | None:
    with patch.object(pred, "_odds_1x2", return_value=odds), patch.object(
        pred, "_odds_totals", return_value=totals
    ):
        return pred._pick_market(match)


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

    def test_skip_friendly_even_if_allowed(self) -> None:
        match = {
            "home": "CD Minera",
            "away": "Ho Chi Minh",
            "source": "club.friendly",
            "stage": "Match amical clubs",
            "id": "1",
        }
        with patch.object(pred, "_pred_cfg", return_value={"allow_friendlies": True}):
            self.assertIsNone(pred._pick_market(match))

    def test_league_without_odds_is_skipped(self) -> None:
        market = _pick(_league(), _EMPTY_1X2, _EMPTY_OU)
        self.assertIsNone(market)

    def test_without_1x2_but_high_ou_is_over_not_btts(self) -> None:
        market = _pick(_league(), _EMPTY_1X2, (3.5, 1.90, 1.90))
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "over_25")
        self.assertEqual(market["selection"], "over_25")
        self.assertIn(market["confidence"], pred._PUBLISHABLE_CONF)
        self.assertNotEqual(market["market"], "btts")

    def test_without_1x2_balanced_25_is_skipped(self) -> None:
        market = _pick(_league(), _EMPTY_1X2, (2.5, 1.91, 1.91))
        self.assertIsNone(market)

    def test_short_home_favorite_is_1x2_home(self) -> None:
        market = _pick(_league(), (1.40, 4.50, 8.00, "ESPN"))
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "1x2")
        self.assertEqual(market["selection"], "home")
        self.assertEqual(market["confidence"], "moyenne")
        self.assertNotEqual(market["market"], "double_chance")
        self.assertNotIn("%", market["confidence"])

    def test_very_short_home_favorite_is_bonne(self) -> None:
        market = _pick(_league(), (1.25, 5.50, 11.00, "ESPN"))
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "1x2")
        self.assertEqual(market["selection"], "home")
        self.assertEqual(market["confidence"], "bonne")

    def test_moderate_home_favorite_is_1x(self) -> None:
        market = _pick(_league(), (1.65, 3.80, 5.50, "ESPN"))
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "double_chance")
        self.assertEqual(market["selection"], "home_or_draw")
        self.assertEqual(market["confidence"], "moyenne")

    def test_short_away_favorite_is_1x2_away(self) -> None:
        market = _pick(
            _league(home="Wolves", away="Arsenal"),
            (6.50, 4.20, 1.40, "ESPN"),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "1x2")
        self.assertEqual(market["selection"], "away")
        self.assertNotEqual(market["market"], "btts")

    def test_moderate_away_favorite_is_x2_not_btts(self) -> None:
        market = _pick(
            _league(home="Wolves", away="Arsenal"),
            (4.80, 3.60, 1.70, "ESPN"),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "double_chance")
        self.assertEqual(market["selection"], "away_or_draw")
        self.assertIn("X2", market["selection_label"])
        self.assertNotEqual(market["market"], "btts")
        self.assertNotEqual(market["selection"], "btts_yes")

    def test_open_game_is_btts_or_over_not_1x(self) -> None:
        market = _pick(
            _league(home="Sevilla", away="Villarreal"),
            (2.40, 3.20, 2.55, "ESPN"),
            (2.5, 1.91, 1.91),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertIn(market["market"], {"btts", "over_25"})
        self.assertNotEqual(market["market"], "double_chance")
        self.assertNotEqual(market["selection"], "home_or_draw")

    def test_open_game_high_line_is_over_25(self) -> None:
        market = _pick(
            _league(home="Bayern", away="Dortmund"),
            (2.35, 3.40, 2.50, "ESPN"),
            (3.5, 1.87, 1.95),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "over_25")
        self.assertEqual(market["selection"], "over_25")

    def test_open_game_low_line_is_under_25(self) -> None:
        market = _pick(
            _league(home="Getafe", away="Celta"),
            (2.45, 3.00, 2.55, "ESPN"),
            (1.5, 1.80, 2.00),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "under_25")
        self.assertEqual(market["selection"], "under_25")

    def test_open_game_under_shorter_on_25_is_under(self) -> None:
        market = _pick(
            _league(home="Espanyol", away="Levante"),
            (2.35, 3.00, 2.50, "ESPN"),
            (2.5, 2.20, 1.69),
        )
        self.assertIsNotNone(market)
        assert market is not None
        self.assertEqual(market["market"], "under_25")

    def test_open_game_without_line_is_skipped(self) -> None:
        market = _pick(
            _league(home="Sevilla", away="Villarreal"),
            (2.40, 3.20, 2.55, "ESPN"),
            _EMPTY_OU,
        )
        self.assertIsNone(market)

    def test_draw_shortest_without_line_is_skipped(self) -> None:
        market = _pick(
            _league(home="Atalanta", away="Roma"),
            (2.90, 2.80, 2.95, "ESPN"),
        )
        self.assertIsNone(market)

    def test_weak_home_favorite_is_skipped(self) -> None:
        market = _pick(_league(), (2.05, 3.40, 3.60, "ESPN"))
        self.assertIsNone(market)

    def test_extra_european_leagues_accepted_with_odds(self) -> None:
        for src, stage in (
            ("tur.1", "Super Lig"),
            ("sco.1", "Scottish Premiership"),
            ("eng.2", "Championship"),
            ("gre.1", "Super League Grèce"),
            ("sui.1", "Super League Suisse"),
            ("aut.1", "Bundesliga Autriche"),
        ):
            match = _league(home="Home", away="Away", source=src, stage=stage, event_id=src)
            self.assertIsNotNone(_pick(match, (1.55, 4.00, 6.00, "ESPN")), src)

    def test_extra_european_without_odds_is_skipped(self) -> None:
        match = _league(home="Home", away="Away", source="tur.1", stage="Super Lig")
        self.assertIsNone(_pick(match, _EMPTY_1X2))

    def test_portugal_league_accepted(self) -> None:
        match = _league(
            home="Benfica", away="Porto", source="por.1", stage="Primeira Liga", event_id="9"
        )
        self.assertIsNotNone(_pick(match, (1.55, 4.00, 6.00, "ESPN")))

    def test_international_tournaments_accepted_with_odds(self) -> None:
        """Compétitions internationales : Nations League, World Cup, Euro, CAN, etc."""
        for src, stage in (
            ("uefa.nations", "Ligue des Nations UEFA"),
            ("fifa.world", "Coupe du Monde FIFA"),
            ("fifa.worldq.uefa", "Qualifications Coupe du Monde UEFA"),
            ("uefa.euro", "Championnat d'Europe UEFA"),
            ("caf.nations", "Coupe d'Afrique des Nations"),
            ("conmebol.america", "Copa América"),
        ):
            match = _league(home="France", away="Belgique", source=src, stage=stage, event_id=src)
            self.assertIsNotNone(_pick(match, (1.85, 3.30, 4.50, "ESPN")), src)

    def test_americas_leagues_accepted_with_odds(self) -> None:
        """Ligues Amériques : MLS, Liga MX, Brasileirão, Argentine."""
        for src, stage in (
            ("usa.1", "MLS"),
            ("mex.1", "Liga MX"),
            ("bra.1", "Brasileirão"),
            ("arg.1", "Liga Profesional Argentina"),
        ):
            match = _league(home="Home", away="Away", source=src, stage=stage, event_id=src)
            self.assertIsNotNone(_pick(match, (1.75, 3.50, 4.80, "ESPN")), src)

    def test_conmebol_competitions_accepted_with_odds(self) -> None:
        """Compétitions CONMEBOL : Libertadores, Sudamericana."""
        for src, stage in (
            ("conmebol.libertadores", "Copa Libertadores"),
            ("conmebol.sudamericana", "Copa Sudamericana"),
        ):
            match = _league(home="Boca", away="River", source=src, stage=stage, event_id=src)
            self.assertIsNotNone(_pick(match, (1.65, 3.80, 5.50, "ESPN")), src)

    def test_youth_side_skipped(self) -> None:
        match = {
            "home": "Ajax U21",
            "away": "PSV",
            "source": "ned.1",
            "stage": "Eredivisie",
            "id": "2",
        }
        self.assertIsNone(pred._pick_market(match))

    def test_no_percent_in_confidence(self) -> None:
        scenarios = [
            ((1.25, 5.0, 10.0, "ESPN"), _EMPTY_OU),
            ((1.40, 4.5, 8.0, "ESPN"), _EMPTY_OU),
            ((1.65, 3.8, 5.5, "ESPN"), _EMPTY_OU),
            ((4.8, 3.6, 1.70, "ESPN"), _EMPTY_OU),
            ((2.40, 3.2, 2.55, "ESPN"), (2.5, 1.91, 1.91)),
        ]
        for odds, totals in scenarios:
            market = _pick(_league(), odds, totals)
            self.assertIsNotNone(market, odds)
            assert market is not None
            self.assertIn(market["confidence"], pred._PUBLISHABLE_CONF)
            self.assertNotIn("%", market["confidence"])
            self.assertNotEqual(market["confidence"], "prudente")


class SettleTests(unittest.TestCase):
    def test_x2_won_on_away_or_draw(self) -> None:
        tip = {"market": "double_chance", "selection": "away_or_draw"}
        self.assertEqual(pred.evaluate_tip(tip, 0, 1), "won")
        self.assertEqual(pred.evaluate_tip(tip, 1, 1), "won")
        self.assertEqual(pred.evaluate_tip(tip, 2, 0), "lost")

    def test_x2_not_settled_as_1x(self) -> None:
        tip = {"market": "double_chance", "selection": "away_or_draw"}
        self.assertEqual(pred.evaluate_tip(tip, 1, 0), "lost")

    def test_under_25(self) -> None:
        tip = {"market": "under_25", "selection": "under_25"}
        self.assertEqual(pred.evaluate_tip(tip, 1, 0), "won")
        self.assertEqual(pred.evaluate_tip(tip, 1, 1), "won")
        self.assertEqual(pred.evaluate_tip(tip, 2, 1), "lost")

    def test_home_1x2(self) -> None:
        tip = {"market": "1x2", "selection": "home"}
        self.assertEqual(pred.evaluate_tip(tip, 2, 1), "won")
        self.assertEqual(pred.evaluate_tip(tip, 1, 1), "lost")
        self.assertEqual(pred.evaluate_tip(tip, 0, 1), "lost")

    def test_legacy_1x_still_home_or_draw(self) -> None:
        tip = {"market": "double_chance", "selection": "home_or_draw"}
        self.assertEqual(pred.evaluate_tip(tip, 1, 0), "won")
        self.assertEqual(pred.evaluate_tip(tip, 1, 1), "won")
        self.assertEqual(pred.evaluate_tip(tip, 0, 1), "lost")

    def test_over_25_and_btts(self) -> None:
        over = {"market": "over_25", "selection": "over_25"}
        btts = {"market": "btts", "selection": "btts_yes"}
        self.assertEqual(pred.evaluate_tip(over, 2, 1), "won")
        self.assertEqual(pred.evaluate_tip(over, 1, 0), "lost")
        self.assertEqual(pred.evaluate_tip(btts, 1, 1), "won")
        self.assertEqual(pred.evaluate_tip(btts, 2, 0), "lost")

    def test_btts_no(self) -> None:
        tip = {"market": "btts", "selection": "btts_no"}
        self.assertEqual(pred.evaluate_tip(tip, 2, 0), "won")
        self.assertEqual(pred.evaluate_tip(tip, 0, 0), "won")
        self.assertEqual(pred.evaluate_tip(tip, 1, 1), "lost")


class CopySurfacesTests(unittest.TestCase):
    def test_caption_is_selection_only(self) -> None:
        tip = {
            "home": "Arsenal",
            "away": "Wolves",
            "competition": "Premier League",
            "date": "2026-09-02",
            "time": "20:00",
            "selection_label": "Victoire Arsenal",
            "confidence": "bonne",
            "why": "Pourquoi : on joue le 1X, pas le score exact.",
            "promo_code": "THD09",
        }
        text = pred._build_caption(tip)
        self.assertIn("Sélection : Victoire Arsenal", text)
        self.assertIn("Arsenal vs Wolves", text)
        self.assertIn("Premier League", text)
        self.assertNotIn("Confiance", text)
        self.assertNotIn("Pourquoi", text)
        self.assertNotIn("prudente", text)
        self.assertNotIn("Mise 1", text)
        self.assertNotIn("85%", text)
        self.assertIn("THD09", text)

    def test_digest_is_selection_only(self) -> None:
        tip = {
            "home": "Racing Santander",
            "away": "Villarreal",
            "competition": "La Liga",
            "date": "2026-08-16",
            "time": "18:00",
            "selection_label": "Double chance 1X (Racing Santander ou nul)",
            "confidence": "moyenne",
            "why": "Pourquoi : les cotes 1 et 2 sont proches. Nul, confiance prudente.",
        }
        with patch.object(pred, "public_tips_today", return_value=[tip]):
            text = pred.build_daily_digest()
        self.assertIn("Racing Santander", text)
        self.assertIn("Double chance 1X", text)
        self.assertNotIn("Victoire Villarreal", text)
        self.assertNotIn("Confiance", text)
        self.assertNotIn("Pourquoi", text)
        self.assertNotIn("prudente", text)
        self.assertNotIn("85%", text)
        self.assertNotIn("Mise 1", text)

    def test_empty_digest_when_no_tips(self) -> None:
        with patch.object(pred, "public_tips_today", return_value=[]):
            self.assertEqual(pred.build_daily_digest(), "")


_NOW = datetime(2026, 8, 20, 8, 0)

_FIXTURES = [
    {
        "id": "1",
        "date": "2026-08-20",
        "time": "19:00",
        "home": "Rayo Vallecano",
        "away": "Alavés",
        "stage": "La Liga",
        "source": "esp.1",
        "score_home": 2,
        "score_away": 1,
        "status": {"completed": True},
    },
    {
        "id": "2",
        "date": "2026-08-20",
        "time": "18:00",
        "home": "Arsenal",
        "away": "Chelsea",
        "stage": "Premier League",
        "source": "eng.1",
        "status": {"completed": False},
    },
    {
        "id": "3",
        "date": "2026-08-21",
        "time": "20:00",
        "home": "PSG",
        "away": "Lyon",
        "stage": "Ligue 1",
        "source": "fra.1",
        "status": {"completed": False},
    },
    {
        "id": "4",
        "date": "2026-08-20",
        "time": "17:00",
        "home": "Ajax U21",
        "away": "PSV",
        "stage": "Eredivisie",
        "source": "ned.1",
        "status": {"completed": False},
    },
]


class DailyMatchesPostTests(unittest.TestCase):
    """Programme du jour : matchs du calendrier, jamais de post creux."""

    def test_lists_today_matches_only(self) -> None:
        with (
            patch.object(pred, "_now", return_value=_NOW),
            patch.object(pred, "_load_fixtures", return_value=_FIXTURES),
        ):
            groups = pred.slate_by_championship()
            text = pred.build_daily_matches_post()
        self.assertEqual([g["stage"] for g in groups], ["Premier League", "La Liga"])
        self.assertEqual(len(groups[0]["matches"]), 1)
        self.assertIn("Premier League", text)
        self.assertIn("La Liga", text)
        self.assertIn("19:00 GMT · Rayo Vallecano vs Alavés", text)
        self.assertIn("18:00 GMT · Arsenal vs Chelsea", text)
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["key"], "eng.1")
        self.assertEqual(groups[1]["key"], "esp.1")
        self.assertNotIn("heure de Lomé", text)
        self.assertNotIn("Un marché par match", text)
        self.assertNotIn("PSG", text)  # match de demain
        self.assertNotIn("Ajax U21", text)  # équipe réserve
        # Premier League (eng.1) prioritaire sur La Liga (esp.1)
        self.assertLess(text.index("Arsenal"), text.index("Rayo Vallecano"))

    def test_empty_when_no_matches(self) -> None:
        with (
            patch.object(pred, "_now", return_value=_NOW),
            patch.object(pred, "_load_fixtures", return_value=[]),
        ):
            self.assertEqual(pred.build_daily_matches_post(), "")
            self.assertEqual(pred.slate_by_championship(), [])

    def test_skips_competitions_with_no_match_today(self) -> None:
        with (
            patch.object(pred, "_now", return_value=_NOW),
            patch.object(pred, "_load_fixtures", return_value=_FIXTURES),
        ):
            groups = pred.slate_by_championship()
        sources = [g["source"] for g in groups]
        self.assertIn("eng.1", sources)
        self.assertIn("esp.1", sources)
        self.assertNotIn("fra.1", sources)  # demain
        self.assertNotIn("ned.1", sources)  # réserve
        self.assertEqual(pred.build_championship_matches_post({"matches": []}), "")

    def test_one_post_per_competition_stays_in_that_league(self) -> None:
        with (
            patch.object(pred, "_now", return_value=_NOW),
            patch.object(pred, "_load_fixtures", return_value=_FIXTURES),
        ):
            groups = pred.slate_by_championship()
            pl = pred.build_championship_matches_post(groups[0])
            liga = pred.build_championship_matches_post(groups[1])
        self.assertIn("Premier League", pl)
        self.assertIn("Arsenal vs Chelsea", pl)
        self.assertNotIn("Rayo Vallecano", pl)
        self.assertNotIn("La Liga", pl)
        self.assertIn("La Liga", liga)
        self.assertIn("Rayo Vallecano vs Alavés", liga)
        self.assertNotIn("Arsenal", liga)
        self.assertIn("Pronos du jour sur le canal à 09:00.", pl)
        # Inscription : pas de lien BetWinner nu (sans s1-s4).
        if "bwredir.com/1HZQ" in pl:
            self.assertIn("s1=", pl)
            self.assertIn("s2=", pl)
        self.assertNotIn("bwredir.com/1HZQ\n", pl)
        self.assertNotIn("bwredir.com/1HZQ ", pl)


class SlateAfficheTests(unittest.TestCase):
    """Programme / pronos : une image, et un logo résolu pour chaque club."""

    def test_programme_resolves_both_crests(self) -> None:
        import affiche
        from PIL import Image

        crest = Image.new("RGBA", (48, 48), (180, 40, 40, 255))
        seen: list[tuple[str, str]] = []

        def _crests(item: dict):
            seen.append((item.get("home") or "", item.get("away") or ""))
            return crest, crest

        matches = [
            {
                "id": "1",
                "home": "Arsenal",
                "away": "Chelsea",
                "home_team_id": "359",
                "away_team_id": "363",
                "home_logo": "https://example.test/arsenal.png",
                "away_logo": "https://example.test/chelsea.png",
                "time": "20:00",
                "stage": "Premier League",
                "source": "eng.1",
            },
            {
                "id": "2",
                "home": "Rayo Vallecano",
                "away": "Alavés",
                "time": "19:00",
                "stage": "La Liga",
                "source": "esp.1",
            },
        ]
        with patch.object(affiche, "_resolve_side_logos", side_effect=_crests):
            path = affiche.render_slate_affiche(
                matches,
                kind="programme",
                title="Programme du jour",
                subtitle="GMT",
                slate_id="test-programme",
            )
        self.assertIsNotNone(path)
        assert path is not None
        self.assertTrue(path.is_file())
        self.assertGreater(path.stat().st_size, 1000)
        self.assertEqual(seen, [("Arsenal", "Chelsea"), ("Rayo Vallecano", "Alavés")])
        path.unlink(missing_ok=True)

    def test_near_black_crest_uses_light_variant(self) -> None:
        import affiche
        from PIL import Image

        dark = Image.new("RGBA", (80, 80), (6, 6, 6, 255))
        light = Image.new("RGBA", (80, 80), (245, 245, 245, 255))
        with patch.object(affiche, "_fetch_logo_image", return_value=light):
            out = affiche._prefer_readable(dark, "318")
        self.assertGreater(affiche._mean_luma(out), 200)

    def test_empty_slate_is_not_an_image(self) -> None:
        import affiche

        self.assertIsNone(affiche.render_slate_affiche([]))

    def test_community_card_is_not_an_image(self) -> None:
        import affiche

        self.assertIsNone(
            affiche.render_community_card(title="Le foot du jour", subtitle="GMT")
        )

    def test_facebook_win_shows_the_pick(self) -> None:
        import affiche

        badge, line = affiche.tip_banner(
            {
                "selection_label": "Victoire Arsenal",
                "when_label": "Aujourd'hui · 20:00 GMT",
                "competition": "Premier League",
            },
            won=True,
            for_facebook=True,
        )
        self.assertEqual(badge, "PRONO VALIDÉ")
        self.assertEqual(line, "VICTOIRE ARSENAL")

    def test_facebook_preview_does_not_show_the_pick(self) -> None:
        import affiche

        badge, line = affiche.tip_banner(
            {
                "selection_label": "Victoire Arsenal",
                "when_label": "Aujourd'hui · 20:00 GMT",
                "competition": "Premier League",
            },
            won=False,
            for_facebook=True,
        )
        self.assertEqual(badge, "MATCH")
        self.assertNotIn("VICTOIRE", line)


class DigestPostedTests(unittest.TestCase):
    def test_mark_digest_posted_remembers_telegram(self) -> None:
        import json
        import tempfile

        tip = {"id": "t1", "status": "pending"}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tips.json"
            path.write_text(json.dumps({"tips": [tip]}), encoding="utf-8")
            with (
                patch.object(pred, "TIPS_PATH", path),
                patch.object(pred, "_now", return_value=_NOW),
            ):
                pred.mark_digest_posted("t1", "telegram")
                saved = json.loads(path.read_text(encoding="utf-8"))["tips"][0]
        self.assertEqual(saved["status"], "posted_tg")
        self.assertEqual(saved["digest_telegram_at"], "2026-08-20 08:00")
        self.assertEqual(saved["telegram_posted_at"], "2026-08-20 08:00")


class DiversifyTests(unittest.TestCase):
    def test_caps_same_selection_at_half_the_day(self) -> None:
        tips = [
            {"selection": "home_or_draw", "market": "double_chance"},
            {"selection": "home_or_draw", "market": "double_chance"},
            {"selection": "home_or_draw", "market": "double_chance"},
            {"selection": "btts_yes", "market": "btts"},
            {"selection": "over_25", "market": "over_25"},
        ]
        chosen = pred.diversify_tips(tips, budget=5, already=[])
        families = [pred._market_family(t) for t in chosen]
        self.assertLessEqual(families.count("home_or_draw"), 2)
        self.assertIn("btts_yes", families)
        self.assertIn("over_25", families)

    def test_does_not_invent_a_market_to_vary(self) -> None:
        tips = [{"selection": "home_or_draw", "market": "double_chance"}] * 5
        chosen = pred.diversify_tips(tips, budget=5, already=[])
        self.assertEqual(len(chosen), 2)
        self.assertTrue(all(t["selection"] == "home_or_draw" for t in chosen))


class FacebookWinTests(unittest.TestCase):
    def _tip(self, **extra: object) -> dict:
        tip = {
            "id": "win-1",
            "status": "posted_tg",
            "date": "2026-08-14",
            "time": "20:00",
            "home": "Arsenal",
            "away": "Chelsea",
            "selection": "home",
            "selection_label": "Victoire Arsenal",
            "source": "eng.1",
            "competition": "Premier League",
            "market": "1x2",
        }
        tip.update(extra)
        return tip

    def _run(self, tips: list[dict], *, now: datetime, fixtures: list[dict] | None = None):
        def summary(tip: dict) -> dict:
            if tip["id"] == "loss-1":
                return {"score_home": 0, "score_away": 1, "stats": None}
            return {"score_home": 2, "score_away": 0, "stats": None}

        posted: list[tuple[str, Path]] = []
        win_path = Path("/tmp/prono-valide.png")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tips.json"
            path.write_text(json.dumps({"tips": tips}), encoding="utf-8")
            with (
                patch.object(pred, "TIPS_PATH", path),
                patch.object(pred, "_now", return_value=now),
                patch.object(pred, "_fetch_espn_summary", side_effect=summary),
                patch.object(pred, "_load_fixtures", return_value=fixtures or []),
                patch.object(pred, "render_affiche", return_value=win_path),
                patch.object(pred, "render_stats_affiche", return_value=Path("/tmp/stats.png")),
                patch.object(
                    pred,
                    "_pred_cfg",
                    return_value={
                        "enabled": True,
                        "facebook_only_wins": True,
                        "share_stats_telegram": False,
                        "share_stats_facebook": True,
                        "tiktok_on_win": False,
                    },
                ),
            ):
                pred.validate_and_promote(
                    post_facebook=lambda caption, image: posted.append((caption, image)),
                    post_photo=None,
                )
        return posted

    def test_only_the_winning_pick_goes_to_facebook(self) -> None:
        posted = self._run(
            [
                self._tip(),
                self._tip(
                    id="loss-1",
                    home="Liverpool",
                    away="Everton",
                    selection_label="Victoire Liverpool",
                ),
            ],
            now=datetime(2026, 8, 14, 23, 0),
        )
        self.assertEqual(len(posted), 1)
        caption, image = posted[0]
        self.assertIn("Victoire Arsenal", caption)
        self.assertIn("Prono gagné", caption)
        self.assertNotIn("Liverpool", caption)
        self.assertEqual(image, Path("/tmp/prono-valide.png"))

    def test_full_time_scoreboard_does_not_wait(self) -> None:
        posted = self._run(
            [self._tip()],
            now=datetime(2026, 8, 14, 21, 10),
            fixtures=[
                {
                    "date": "2026-08-14",
                    "home": "Arsenal",
                    "away": "Chelsea",
                    "status": {"state": "in", "completed": False, "detail": "FT"},
                }
            ],
        )
        self.assertEqual(len(posted), 1)
        self.assertIn("Victoire Arsenal", posted[0][0])

    def test_won_tip_from_yesterday_is_not_retried(self) -> None:
        posted = self._run(
            [
                self._tip(
                    status="won",
                    result="won",
                    date="2026-08-14",
                    facebook_posted_at=None,
                )
            ],
            now=datetime(2026, 8, 15, 10, 0),
        )
        self.assertEqual(posted, [])

    def test_won_tip_from_today_is_retried_when_facebook_missed(self) -> None:
        posted = self._run(
            [
                self._tip(
                    status="won",
                    result="won",
                    date="2026-08-15",
                    time="08:00",
                    facebook_posted_at=None,
                )
            ],
            now=datetime(2026, 8, 15, 12, 0),
        )
        self.assertEqual(len(posted), 1)

    def test_old_win_without_facebook_is_not_replayed(self) -> None:
        posted = self._run(
            [
                self._tip(
                    status="won",
                    result="won",
                    date="2026-07-01",
                    facebook_posted_at=None,
                )
            ],
            now=datetime(2026, 8, 15, 10, 0),
        )
        self.assertEqual(posted, [])

    def test_facebook_error_does_not_mark_the_tip_posted(self) -> None:
        tip = self._tip()
        now = datetime(2026, 8, 14, 23, 0)

        def explode(_caption: str, _image: Path) -> None:
            raise RuntimeError("HTTP 400 — Invalid OAuth access token. — code 190")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tips.json"
            path.write_text(json.dumps({"tips": [tip]}), encoding="utf-8")
            with (
                patch.object(pred, "TIPS_PATH", path),
                patch.object(pred, "_now", return_value=now),
                patch.object(
                    pred,
                    "_fetch_espn_summary",
                    return_value={"score_home": 2, "score_away": 0, "stats": None},
                ),
                patch.object(pred, "_load_fixtures", return_value=[]),
                patch.object(pred, "render_affiche", return_value=Path("/tmp/prono-valide.png")),
                patch.object(pred, "render_stats_affiche", return_value=Path("/tmp/stats.png")),
                patch.object(
                    pred,
                    "_pred_cfg",
                    return_value={
                        "enabled": True,
                        "facebook_only_wins": True,
                        "share_stats_telegram": False,
                        "share_stats_facebook": True,
                        "tiktok_on_win": False,
                    },
                ),
            ):
                pred.validate_and_promote(post_facebook=explode, post_photo=None)
                saved = json.loads(path.read_text(encoding="utf-8"))["tips"][0]
        self.assertEqual(saved["status"], "won")
        self.assertIsNone(saved.get("facebook_posted_at"))

    def test_postponed_or_live_78_fixture_is_not_validated_early(self) -> None:
        for st in (
            {"state": "post", "completed": False, "detail": "Postponed", "name": "STATUS_POSTPONED"},
            {"state": "in", "completed": False, "detail": "78'", "name": "STATUS_SECOND_HALF"},
        ):
            posted = self._run(
                [self._tip()],
                now=datetime(2026, 8, 14, 22, 10),
                fixtures=[
                    {
                        "date": "2026-08-14",
                        "home": "Arsenal",
                        "away": "Chelsea",
                        "status": st,
                    }
                ],
            )
            self.assertEqual(posted, [], st)


if __name__ == "__main__":
    unittest.main()
