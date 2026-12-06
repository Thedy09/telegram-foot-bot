#!/usr/bin/env python3
"""Tests smoke (sans publication) : parse ESPN, dédup, éligibilité, scrape windows."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import match_stats as ms
import update_fixtures as uf


ESPN_SUMMARY = {
    "boxscore": {
        "teams": [
            {
                "homeAway": "home",
                "statistics": [
                    {"name": "totalShots", "displayValue": "14"},
                    {"name": "shotsOnTarget", "displayValue": "6"},
                    {"name": "wonCorners", "displayValue": "5"},
                    {"name": "foulsCommitted", "displayValue": "11"},
                    {"name": "yellowCards", "displayValue": "2"},
                    {"name": "redCards", "displayValue": "0"},
                    {"name": "possessionPct", "displayValue": "58.0"},
                ],
            },
            {
                "homeAway": "away",
                "statistics": [
                    {"name": "totalShots", "displayValue": "9"},
                    {"name": "shotsOnTarget", "displayValue": "3"},
                    {"name": "wonCorners", "displayValue": "4"},
                    {"name": "foulsCommitted", "displayValue": "13"},
                    {"name": "yellowCards", "displayValue": "3"},
                    {"name": "redCards", "displayValue": "1"},
                    {"name": "possessionPct", "displayValue": "42.0"},
                ],
            },
        ]
    }
}


def _match(**kwargs) -> dict:
    base = {
        "id": "401000001",
        "date": "2026-08-14",
        "time": "20:00",
        "home": "Arsenal",
        "away": "Chelsea",
        "stage": "Premier League",
        "source": "eng.1",
        "tbd": False,
        "status": {"state": "post", "completed": True, "detail": "Full Time"},
        "score_home": 2,
        "score_away": 1,
    }
    base.update(kwargs)
    return base


class ParseStatsTests(unittest.TestCase):
    def test_parse_rows_and_totals(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        keys = [r["key"] for r in parsed["rows"]]
        self.assertIn("shots", keys)
        self.assertIn("corners", keys)
        self.assertIn("yellow_cards", keys)
        self.assertIn("possession", keys)
        shots = next(r for r in parsed["rows"] if r["key"] == "shots")
        self.assertEqual(shots["home"], 14)
        self.assertEqual(shots["away"], 9)
        self.assertEqual(shots["total"], 23)
        poss = next(r for r in parsed["rows"] if r["key"] == "possession")
        self.assertEqual(poss["home"], 58.0)
        self.assertIsNone(poss["total"])

    def test_parse_missing_boxscore(self) -> None:
        self.assertIsNone(ms.parse_match_stats({}))
        self.assertIsNone(ms.parse_match_stats({"boxscore": {"teams": []}}))

    def test_format_block_contains_labels(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        assert parsed is not None
        lines = ms.format_stats_block("Arsenal", "Chelsea", parsed)
        text = "\n".join(lines)
        self.assertIn("Tirs", text)
        self.assertIn("Corners", text)
        self.assertIn("Arsenal", text)
        self.assertNotIn("Σ", text)


class CaptionTests(unittest.TestCase):
    def test_caption_has_partners_and_footer(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        payload = {
            "id": "stats-test",
            "competition": "Premier League",
            "home": "Arsenal",
            "away": "Chelsea",
            "when_label": "Aujourd'hui · 20:00 (heure Lomé)",
            "score_label": "Arsenal 2-1 Chelsea",
            "match_stats": parsed,
            "promo_code": "THD09",
        }
        caption = ms.build_stats_caption(payload, for_facebook=False)
        self.assertIn("1xBet", caption)
        self.assertIn("BetWinner", caption)
        self.assertIn("THD09", caption)
        self.assertNotIn("Les paris comportent des risques", caption)
        self.assertNotIn("Interdit aux mineurs", caption)
        self.assertNotIn("Sélection", caption)
        self.assertIn("Arsenal 2-1 Chelsea", caption)


class DedupeTests(unittest.TestCase):
    def test_skip_tipped_stats_already_posted(self) -> None:
        match = _match()
        tips = [
            {
                "event_id": "401000001",
                "date": "2026-08-14",
                "home": "Arsenal",
                "away": "Chelsea",
                "telegram_stats_posted_at": "2026-08-14 22:00",
                "facebook_posted_at": "2026-08-14 22:01",
            }
        ]
        tg, fb = ms.channels_already_posted(match, tips=tips, posts=[])
        self.assertTrue(tg)
        self.assertTrue(fb)

    def test_skip_state_file(self) -> None:
        match = _match()
        posts = [
            {
                "id": "401000001",
                "event_id": "401000001",
                "date": "2026-08-14",
                "home": "Arsenal",
                "away": "Chelsea",
                "telegram_posted_at": "2026-08-14 22:05",
            }
        ]
        tg, fb = ms.channels_already_posted(match, tips=[], posts=posts)
        self.assertTrue(tg)
        self.assertFalse(fb)

    def test_tip_without_stats_post_not_fully_done(self) -> None:
        match = _match()
        tips = [{"event_id": "401000001", "date": "2026-08-14", "home": "Arsenal", "away": "Chelsea"}]
        tg, fb = ms.channels_already_posted(match, tips=tips, posts=[])
        self.assertFalse(tg)
        self.assertFalse(fb)


class EligibleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 8, 14, 23, 0)
        self.cfg = {
            "post_friendlies": False,
            "lookback_days": 0,
            "require_boxscore": True,
            "minutes_after_kickoff": 105,
            "share_telegram": True,
            "share_facebook": True,
        }

    def test_yesterday_not_eligible(self) -> None:
        m = _match(date="2026-08-13", time="20:00")
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_yesterday_facebook_miss_is_not_retried(self) -> None:
        m = _match(date="2026-08-13", time="20:00")
        posts = [
            {
                "id": "401000001",
                "event_id": "401000001",
                "date": "2026-08-13",
                "home": "Arsenal",
                "away": "Chelsea",
            }
        ]
        cands = ms.eligible_matches([m], tips=[], posts=posts, now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_yesterday_not_eligible_even_with_lookback_cfg(self) -> None:
        cfg = {**self.cfg, "lookback_days": 1}
        m = _match(date="2026-08-13", time="20:00")
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=cfg)
        self.assertEqual(cands, [])

    def test_tomorrow_not_eligible(self) -> None:
        m = _match(date="2026-08-15", time="18:00")
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_completed_match_is_eligible_right_after_full_time(self) -> None:
        m = _match(time="16:00")
        just_after = datetime(2026, 8, 14, 17, 50)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=just_after, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_full_time_label_posts_before_the_late_window(self) -> None:
        """ESPN laisse souvent state=in avec le détail FT. On ne garde pas le match."""
        m = _match(
            time="20:00",
            status={"state": "in", "completed": False, "detail": "FT"},
        )
        now = datetime(2026, 8, 14, 21, 20)  # 80 min après le coup d'envoi
        cands = ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_live_clock_is_not_eligible_early(self) -> None:
        m = _match(
            time="20:00",
            status={"state": "in", "completed": False, "detail": "67'"},
        )
        now = datetime(2026, 8, 14, 21, 20)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_completed_match_waits_until_late_hour(self) -> None:
        cfg = {**self.cfg, "publish_from": "23:00"}
        m = _match(time="16:00")
        early = datetime(2026, 8, 14, 18, 30)
        self.assertEqual(
            ms.eligible_matches([m], tips=[], posts=[], now=early, cfg=cfg),
            [],
        )
        late = datetime(2026, 8, 14, 23, 0)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=late, cfg=cfg)
        self.assertEqual(len(cands), 1)

    def test_default_does_not_hold_results_until_23h(self) -> None:
        """Un match fini l'après-midi part au tick suivant, pas dans la soirée."""
        m = _match(
            time="16:00",
            status={"state": "in", "completed": False, "detail": "FT"},
        )
        afternoon = datetime(2026, 8, 14, 17, 50)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=afternoon, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_espn_ft_detail_is_final_even_if_description_says_second_half(self) -> None:
        st = {
            "state": "in",
            "completed": False,
            "description": "Second Half",
            "detail": "FT",
            "name": "STATUS_SECOND_HALF",
        }
        self.assertTrue(ms.status_is_final(st))

    def test_extra_time_is_not_eligible_before_aet(self) -> None:
        m = _match(
            time="20:00",
            status={"state": "in", "completed": False, "detail": "105'"},
        )
        now = datetime(2026, 8, 14, 21, 50)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_late_tick_today_still_eligible(self) -> None:
        m = _match(date="2026-08-14", time="20:00")
        now = datetime(2026, 8, 14, 23, 50)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_after_midnight_yesterday_not_eligible(self) -> None:
        m = _match(date="2026-08-14", time="20:00")
        now = datetime(2026, 8, 15, 0, 1)
        cands = ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_extra_league_included(self) -> None:
        m = _match(source="tur.1", stage="Super Lig")
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_completed_league_included(self) -> None:
        cands = ms.eligible_matches(
            [_match()],
            tips=[],
            posts=[],
            now=self.now,
            cfg=self.cfg,
        )
        self.assertEqual(len(cands), 1)

    def test_in_play_still_early_excluded(self) -> None:
        m = _match(time="22:40", status={"state": "in", "completed": False, "detail": "45'"})
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_stale_in_play_after_full_time_is_checked(self) -> None:
        m = _match(time="20:00", status={"state": "in", "completed": False, "detail": "90'"})
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(len(cands), 1)

    def test_not_yet_kicked_off_excluded(self) -> None:
        m = _match(time="23:30", status={"state": "pre", "completed": False})
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_most_recent_kickoff_is_published_first(self) -> None:
        early = _match(id="early", time="18:00", home="Liverpool", away="Everton")
        late = _match(id="late", time="21:00", home="Arsenal", away="Chelsea")
        cands = ms.eligible_matches(
            [early, late], tips=[], posts=[], now=self.now, cfg=self.cfg
        )
        self.assertEqual([m["id"] for m in cands], ["late", "early"])

    def test_friendly_excluded_by_default(self) -> None:
        m = _match(source="club.friendly", stage="Match amical clubs")
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(cands, [])

    def test_international_tournament_eligible_for_stats(self) -> None:
        """Compétitions internationales (Nations League, World Cup, etc.) éligibles."""
        m = _match(
            source="uefa.nations",
            stage="Ligue des Nations UEFA",
            home="France",
            away="Allemagne",
        )
        cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
        self.assertEqual(len(cands), 1)
        self.assertEqual(cands[0]["source"], "uefa.nations")

    def test_non_european_league_excluded_from_results(self) -> None:
        """Pas de résultats hors Europe (Brésil, CONMEBOL, CAF)."""
        for source, stage, home, away in (
            ("bra.1", "Brasileirão", "Flamengo", "Palmeiras"),
            ("conmebol.libertadores", "Copa Libertadores", "Boca", "River"),
            ("caf.champions", "Ligue des champions CAF", "Al Ahly", "Wydad"),
            ("usa.1", "MLS", "Miami", "Atlanta"),
        ):
            m = _match(source=source, stage=stage, home=home, away=away)
            cands = ms.eligible_matches([m], tips=[], posts=[], now=self.now, cfg=self.cfg)
            self.assertEqual(cands, [], source)

    def test_already_posted_excluded(self) -> None:
        posts = [
            {
                "id": "401000001",
                "event_id": "401000001",
                "telegram_posted_at": "2026-08-14 22:00",
                "facebook_posted_at": "2026-08-14 22:00",
            }
        ]
        cands = ms.eligible_matches(
            [_match()], tips=[], posts=posts, now=self.now, cfg=self.cfg
        )
        self.assertEqual(cands, [])

    def test_tipped_stats_excluded(self) -> None:
        tips = [
            {
                "event_id": "401000001",
                "telegram_stats_posted_at": "2026-08-14 22:00",
                "facebook_posted_at": "2026-08-14 22:00",
            }
        ]
        cands = ms.eligible_matches(
            [_match()], tips=tips, posts=[], now=self.now, cfg=self.cfg
        )
        self.assertEqual(cands, [])

    def test_leagues_sorted_before_other(self) -> None:
        other = _match(id="9", source="uefa.europa", stage="Ligue Europa", home="A", away="B")
        pl = _match(id="1", source="eng.1")
        cands = ms.eligible_matches(
            [other, pl], tips=[], posts=[], now=self.now, cfg=self.cfg
        )
        self.assertEqual(cands[0]["source"], "eng.1")


class SummaryFallbackTests(unittest.TestCase):
    def _fetch(
        self,
        match: dict,
        summary: dict,
        *,
        now: datetime | None = None,
    ) -> dict | None:
        tmp = Path(tempfile.mkdtemp())
        old = ms.FIXTURES_PATH
        ms.FIXTURES_PATH = tmp / "fixtures.json"
        ms.FIXTURES_PATH.write_text(
            json.dumps({"matches": [match]}),
            encoding="utf-8",
        )
        try:
            with patch("match_stats.requests.get") as get:
                get.return_value.raise_for_status.return_value = None
                get.return_value.json.return_value = summary
                return ms.fetch_espn_summary(
                    match,
                    now=now or datetime(2026, 8, 14, 21, 20),
                    minutes_after=95,
                )
        finally:
            ms.FIXTURES_PATH = old

    def test_live_summary_uses_scoreboard_full_time(self) -> None:
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {
                                "state": "in",
                                "completed": False,
                                "detail": "90'+2'",
                            }
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "0"},
                            {"homeAway": "away", "score": "0"},
                        ],
                    }
                ]
            }
        }
        match = _match(
            status={"state": "in", "completed": False, "detail": "FT"},
            score_home=2,
            score_away=1,
        )
        result = self._fetch(match, summary)
        assert result is not None
        self.assertEqual((result["score_home"], result["score_away"]), (2, 1))

    def test_summary_full_time_while_scoreboard_still_live(self) -> None:
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {
                                "state": "in",
                                "completed": False,
                                "name": "STATUS_FULL_TIME",
                                "detail": "FT",
                            }
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "3"},
                            {"homeAway": "away", "score": "1"},
                        ],
                    }
                ]
            },
            "boxscore": ESPN_SUMMARY["boxscore"],
        }
        match = _match(
            status={"state": "in", "completed": False, "detail": "90'"},
            score_home=0,
            score_away=0,
        )
        result = self._fetch(match, summary)
        assert result is not None
        self.assertEqual((result["score_home"], result["score_away"]), (3, 1))
        self.assertTrue(result["stats"]["rows"])

    def test_both_still_live_returns_none(self) -> None:
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {"state": "in", "completed": False, "detail": "45'"}
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "1"},
                            {"homeAway": "away", "score": "0"},
                        ],
                    }
                ]
            }
        }
        match = _match(
            status={"state": "in", "completed": False, "detail": "45'"},
            score_home=1,
            score_away=0,
        )
        self.assertIsNone(self._fetch(match, summary))

    def test_stale_in_play_after_window_uses_fixture_score(self) -> None:
        """ESPN reste sur « Second Half » : on publie dès la fin théorique, pas à 23h."""
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {
                                "state": "in",
                                "completed": False,
                                "description": "Second Half",
                                "detail": "90'+3'",
                            }
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "0"},
                            {"homeAway": "away", "score": "0"},
                        ],
                    }
                ]
            }
        }
        match = _match(
            time="20:00",
            status={
                "state": "in",
                "completed": False,
                "description": "Second Half",
                "detail": "90'+3'",
            },
            score_home=2,
            score_away=1,
        )
        result = self._fetch(match, summary, now=datetime(2026, 8, 14, 21, 40))
        assert result is not None
        self.assertEqual((result["score_home"], result["score_away"]), (2, 1))

    def test_extra_time_clock_is_not_published_early(self) -> None:
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {
                                "state": "in",
                                "completed": False,
                                "detail": "105'",
                            }
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "1"},
                            {"homeAway": "away", "score": "1"},
                        ],
                    }
                ]
            }
        }
        match = _match(
            time="20:00",
            status={"state": "in", "completed": False, "detail": "105'"},
            score_home=1,
            score_away=1,
        )
        self.assertIsNone(self._fetch(match, summary, now=datetime(2026, 8, 14, 21, 50)))


class BoxscoreGateTests(unittest.TestCase):
    def test_has_boxscore_requires_rows(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        self.assertTrue(ms.has_boxscore({"score_home": 1, "score_away": 0, "stats": parsed}))
        self.assertFalse(ms.has_boxscore({"score_home": 1, "score_away": 0, "stats": None}))
        self.assertFalse(ms.has_boxscore({"score_home": 1, "score_away": 0, "stats": {"rows": []}}))
        self.assertFalse(ms.has_boxscore(None))

    def test_is_local_today_midnight(self) -> None:
        match = _match(date="2026-08-14")
        self.assertTrue(ms.is_local_today(match, datetime(2026, 8, 14, 23, 59)))
        self.assertFalse(ms.is_local_today(match, datetime(2026, 8, 15, 0, 1)))
        self.assertFalse(ms.is_local_today(_match(date=""), datetime(2026, 8, 14, 12, 0)))


class _FakeAffiche:
    """Rendu stats local : un fichier image, sans réseau ni Pillow."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.calls = 0

    def render_stats_affiche(self, payload: dict, **_kwargs) -> Path | None:
        rows = (payload.get("match_stats") or {}).get("rows") or []
        has_score = payload.get("score_home") is not None and payload.get("score_away") is not None
        if not rows and not has_score:
            return None
        self.calls += 1
        path = self.folder / f"stats-{self.calls}.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n")
        return path


_PUBLISH_CFG = {
    "enabled": True,
    "post_friendlies": False,
    "lookback_days": 0,
    "require_boxscore": True,
    "minutes_after_kickoff": 105,
    "share_telegram": True,
    "share_facebook": True,
    "max_posts_per_tick": 8,
    "weekend_max_posts": 12,
}


class PublishDryRunTests(unittest.TestCase):
    def _run_isolated(
        self,
        *,
        fixture_match: dict,
        fetch_fn,
        now: datetime,
        cfg: dict | None = None,
    ) -> tuple[dict, dict | None, list[str]]:
        tmp = Path(tempfile.mkdtemp())
        old_state = ms.STATE_PATH
        old_fix = ms.FIXTURES_PATH
        old_tips = ms.TIPS_PATH
        old_affiche = ms.affiche_mod
        calls: list[str] = []
        try:
            ms.affiche_mod = _FakeAffiche(tmp)
            ms.STATE_PATH = tmp / "match_stats.json"
            ms.FIXTURES_PATH = tmp / "fixtures.json"
            ms.TIPS_PATH = tmp / "tips.json"
            ms.FIXTURES_PATH.write_text(
                json.dumps({"matches": [fixture_match]}),
                encoding="utf-8",
            )
            ms.TIPS_PATH.write_text(json.dumps({"tips": []}), encoding="utf-8")

            result = ms.publish_finished_match_stats(
                post_photo=lambda *_a, **_k: calls.append("photo") or True,
                post_text=lambda t: calls.append("text") or True,
                post_facebook=lambda c, p: calls.append("fb"),
                dry_run=False,
                fetch_summary=fetch_fn,
                cfg=cfg or _PUBLISH_CFG,
                now=now,
            )
            state = None
            if ms.STATE_PATH.exists():
                state = json.loads(ms.STATE_PATH.read_text(encoding="utf-8"))
            return result, state, calls
        finally:
            ms.STATE_PATH = old_state
            ms.FIXTURES_PATH = old_fix
            ms.TIPS_PATH = old_tips
            ms.affiche_mod = old_affiche

    def test_yesterday_match_not_published(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 15, 0, 1)
        result, state, calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
            now=now,
        )
        self.assertEqual(result["candidates"], 0)
        self.assertEqual(result["posted_telegram"], 0)
        self.assertFalse(calls)
        self.assertTrue(state is None or not (state.get("posts") or []))

    def test_score_posts_before_boxscore_when_allowed(self) -> None:
        now = datetime(2026, 8, 14, 23, 0)
        cfg = {**_PUBLISH_CFG, "require_boxscore": False}
        result, state, calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {"score_home": 2, "score_away": 1, "stats": None},
            now=now,
            cfg=cfg,
        )
        self.assertEqual(result["posted_telegram"], 1)
        self.assertEqual(result["skipped_no_boxscore"], 0)
        self.assertIn("photo", calls)
        assert state is not None
        self.assertTrue(state["posts"][0].get("telegram_posted_at"))

    def test_today_without_boxscore_not_posted(self) -> None:
        now = datetime(2026, 8, 14, 23, 0)
        result, state, calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {"score_home": 2, "score_away": 1, "stats": None},
            now=now,
        )
        self.assertEqual(result["posted_telegram"], 0)
        self.assertEqual(result["posted_facebook"], 0)
        self.assertEqual(result["skipped_no_boxscore"], 1)
        self.assertFalse(calls)
        self.assertTrue(state is None or not (state.get("posts") or []))

    def test_today_empty_boxscore_rows_not_marked_posted(self) -> None:
        now = datetime(2026, 8, 14, 23, 0)
        result, state, _calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {
                "score_home": 1,
                "score_away": 0,
                "stats": {"home": {}, "away": {}, "totals": {}, "rows": []},
            },
            now=now,
        )
        self.assertEqual(result["skipped_no_boxscore"], 1)
        self.assertTrue(state is None or not (state.get("posts") or []))

    def test_today_with_boxscore_is_posted(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 14, 23, 0)
        result, state, calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
            now=now,
        )
        self.assertEqual(result["posted_telegram"], 1)
        self.assertIn("photo", calls)
        self.assertNotIn("text", calls)
        assert state is not None
        self.assertEqual(len(state["posts"]), 1)
        self.assertTrue(state["posts"][0].get("telegram_posted_at"))
        self.assertTrue(state["posts"][0].get("match_stats"))

    def test_missing_image_never_posts_text(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 14, 23, 0)
        tmp = Path(tempfile.mkdtemp())
        old_state = ms.STATE_PATH
        old_fix = ms.FIXTURES_PATH
        old_tips = ms.TIPS_PATH
        old_affiche = ms.affiche_mod
        calls: list[str] = []
        try:
            ms.affiche_mod = None
            ms.STATE_PATH = tmp / "match_stats.json"
            ms.FIXTURES_PATH = tmp / "fixtures.json"
            ms.TIPS_PATH = tmp / "tips.json"
            ms.FIXTURES_PATH.write_text(
                json.dumps({"matches": [_match(date="2026-08-14", time="20:00")]}),
                encoding="utf-8",
            )
            ms.TIPS_PATH.write_text(json.dumps({"tips": []}), encoding="utf-8")
            result = ms.publish_finished_match_stats(
                post_photo=lambda *_a, **_k: calls.append("photo") or True,
                post_text=lambda _t: calls.append("text") or True,
                post_facebook=lambda _c, _p: calls.append("fb"),
                dry_run=False,
                fetch_summary=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
                cfg=_PUBLISH_CFG,
                now=now,
            )
            self.assertEqual(result["posted_telegram"], 0)
            self.assertEqual(result["posted_facebook"], 0)
            self.assertEqual(result["skipped_no_image"], 1)
            self.assertEqual(calls, [])
            self.assertFalse(ms.STATE_PATH.exists())
        finally:
            ms.STATE_PATH = old_state
            ms.FIXTURES_PATH = old_fix
            ms.TIPS_PATH = old_tips
            ms.affiche_mod = old_affiche

    def test_facebook_only_skips_telegram(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 14, 23, 0)
        cfg = {**_PUBLISH_CFG, "share_telegram": False, "share_facebook": True}
        result, state, calls = self._run_isolated(
            fixture_match=_match(date="2026-08-14", time="20:00"),
            fetch_fn=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
            now=now,
            cfg=cfg,
        )
        self.assertEqual(result["posted_telegram"], 0)
        self.assertEqual(result["posted_facebook"], 1)
        self.assertEqual(calls, ["fb"])
        assert state is not None
        self.assertTrue(state["posts"][0].get("facebook_posted_at"))
        self.assertFalse(state["posts"][0].get("telegram_posted_at"))

    def test_facebook_pause_leaves_the_next_match_for_later(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 14, 23, 0)
        cfg = {**_PUBLISH_CFG, "share_telegram": False, "share_facebook": True}
        first = _match(id="401000001", home="Arsenal", away="Chelsea")
        second = _match(id="401000002", home="Liverpool", away="Everton", time="18:00")
        tmp = Path(tempfile.mkdtemp())
        old_state = ms.STATE_PATH
        old_fix = ms.FIXTURES_PATH
        old_tips = ms.TIPS_PATH
        old_affiche = ms.affiche_mod
        calls: list[str] = []
        try:
            ms.affiche_mod = _FakeAffiche(tmp)
            ms.STATE_PATH = tmp / "match_stats.json"
            ms.FIXTURES_PATH = tmp / "fixtures.json"
            ms.TIPS_PATH = tmp / "tips.json"
            ms.FIXTURES_PATH.write_text(
                json.dumps({"matches": [first, second]}),
                encoding="utf-8",
            )
            ms.TIPS_PATH.write_text(json.dumps({"tips": []}), encoding="utf-8")

            def post_fb(_caption: str, _path) -> None:
                calls.append("fb")
                if len(calls) >= 2:
                    raise ms.FacebookDeferred("budget du passage atteint")

            result = ms.publish_finished_match_stats(
                post_photo=lambda *_a, **_k: True,
                post_text=lambda _t: True,
                post_facebook=post_fb,
                dry_run=False,
                fetch_summary=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
                cfg=cfg,
                now=now,
            )
            self.assertEqual(result["posted_facebook"], 1)
            self.assertTrue(result.get("facebook_deferred"))
            self.assertEqual(calls, ["fb", "fb"])
            state = json.loads(ms.STATE_PATH.read_text(encoding="utf-8"))
            posted_ids = {p["id"] for p in state["posts"] if p.get("facebook_posted_at")}
            self.assertEqual(posted_ids, {"stats-401000001"})
        finally:
            ms.STATE_PATH = old_state
            ms.FIXTURES_PATH = old_fix
            ms.TIPS_PATH = old_tips
            ms.affiche_mod = old_affiche

    def test_skip_without_boxscore_can_retry_same_day(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        now = datetime(2026, 8, 14, 23, 0)
        match = _match(date="2026-08-14", time="20:00")
        tmp = Path(tempfile.mkdtemp())
        old_state = ms.STATE_PATH
        old_fix = ms.FIXTURES_PATH
        old_tips = ms.TIPS_PATH
        old_affiche = ms.affiche_mod
        try:
            ms.affiche_mod = _FakeAffiche(tmp)
            ms.STATE_PATH = tmp / "match_stats.json"
            ms.FIXTURES_PATH = tmp / "fixtures.json"
            ms.TIPS_PATH = tmp / "tips.json"
            ms.FIXTURES_PATH.write_text(
                json.dumps({"matches": [match]}),
                encoding="utf-8",
            )
            ms.TIPS_PATH.write_text(json.dumps({"tips": []}), encoding="utf-8")

            result1 = ms.publish_finished_match_stats(
                post_photo=lambda *_a, **_k: True,
                post_text=lambda _t: True,
                post_facebook=lambda _c, _p: None,
                dry_run=False,
                fetch_summary=lambda _m: {"score_home": 2, "score_away": 1, "stats": None},
                cfg=_PUBLISH_CFG,
                now=now,
            )
            self.assertEqual(result1["skipped_no_boxscore"], 1)
            self.assertEqual(result1["posted_telegram"], 0)
            self.assertFalse(ms.STATE_PATH.exists())

            result2 = ms.publish_finished_match_stats(
                post_photo=lambda *_a, **_k: True,
                post_text=lambda _t: True,
                post_facebook=lambda _c, _p: None,
                dry_run=False,
                fetch_summary=lambda _m: {"score_home": 2, "score_away": 1, "stats": parsed},
                cfg=_PUBLISH_CFG,
                now=now,
            )
            self.assertEqual(result2["posted_telegram"], 1)
            self.assertTrue(ms.STATE_PATH.exists())
            state = json.loads(ms.STATE_PATH.read_text(encoding="utf-8"))
            self.assertTrue(state["posts"][0].get("telegram_posted_at"))
        finally:
            ms.STATE_PATH = old_state
            ms.FIXTURES_PATH = old_fix
            ms.TIPS_PATH = old_tips
            ms.affiche_mod = old_affiche

    def test_publish_mocked_no_network_writes_state(self) -> None:
        parsed = ms.parse_match_stats(ESPN_SUMMARY)
        tmp = Path(tempfile.mkdtemp())
        old_state = ms.STATE_PATH
        old_fix = ms.FIXTURES_PATH
        old_tips = ms.TIPS_PATH
        old_affiche = ms.affiche_mod
        try:
            ms.affiche_mod = _FakeAffiche(tmp)
            ms.STATE_PATH = tmp / "match_stats.json"
            ms.FIXTURES_PATH = tmp / "fixtures.json"
            ms.TIPS_PATH = tmp / "tips.json"
            ms.FIXTURES_PATH.write_text(
                json.dumps({"matches": [_match(date=ms._now().strftime("%Y-%m-%d"), time="00:05")]}),
                encoding="utf-8",
            )
            ms.TIPS_PATH.write_text(json.dumps({"tips": []}), encoding="utf-8")

            calls: list[str] = []

            def fake_fetch(match: dict) -> dict:
                return {"score_home": 2, "score_away": 1, "stats": parsed}

            def fake_photo(path, caption: str) -> bool:
                calls.append("photo")
                return True

            result = ms.publish_finished_match_stats(
                post_photo=fake_photo,
                post_text=lambda t: calls.append("text") or True,
                post_facebook=lambda c, p: calls.append("fb"),
                dry_run=False,
                fetch_summary=fake_fetch,
                cfg=_PUBLISH_CFG,
            )
            self.assertEqual(result["posted_telegram"], 1)
            self.assertTrue(ms.STATE_PATH.exists())
            state = json.loads(ms.STATE_PATH.read_text(encoding="utf-8"))
            self.assertEqual(len(state["posts"]), 1)
            self.assertTrue(state["posts"][0].get("telegram_posted_at"))
            self.assertTrue(state["posts"][0].get("match_stats"))
            self.assertTrue(state["posts"][0]["match_stats"].get("rows"))
            self.assertIn("photo", calls)
            self.assertNotIn("text", calls)

            result2 = ms.publish_finished_match_stats(
                post_photo=fake_photo,
                post_text=lambda t: calls.append("text") or True,
                post_facebook=lambda c, p: calls.append("fb"),
                dry_run=False,
                fetch_summary=fake_fetch,
                cfg=_PUBLISH_CFG,
            )
            self.assertEqual(result2["posted_telegram"], 0)
            self.assertEqual(result2["posted_facebook"], 0)
        finally:
            ms.STATE_PATH = old_state
            ms.FIXTURES_PATH = old_fix
            ms.TIPS_PATH = old_tips
            ms.affiche_mod = old_affiche


class ScraperWindowTests(unittest.TestCase):
    def test_day_by_day_blocks(self) -> None:
        start = date(2026, 8, 14)
        end = date(2026, 8, 16)
        blocks = uf._iter_scan_blocks(start, end, daily_scan_days=3)
        self.assertEqual(blocks, [(start, start), (date(2026, 8, 15), date(2026, 8, 15)), (end, end)])

    def test_friendly_window_shorter(self) -> None:
        today = uf._today_local()
        start = today - timedelta(days=2)
        end = today + timedelta(days=14)
        league = {"slug": "eng.1", "tier": "league"}
        friendly = {"slug": "club.friendly", "tier": "friendly"}
        self.assertEqual(uf._source_scan_window(league, start, end), (start, end))
        f_start, f_end = uf._source_scan_window(friendly, start, end)
        self.assertGreaterEqual(f_start, today - timedelta(days=1))
        self.assertLessEqual(f_end, today + timedelta(days=3))
        self.assertLess((f_end - f_start).days, (end - start).days)

    def test_sources_leagues_first(self) -> None:
        slugs = [s["slug"] for s in uf._sources()]
        self.assertEqual(slugs[0], "eng.1")
        self.assertIn("club.friendly", slugs)
        self.assertGreater(slugs.index("club.friendly"), slugs.index("fra.1"))
        for slug in (
            "por.1",
            "ned.1",
            "bel.1",
            "tur.1",
            "sco.1",
            "eng.2",
            "gre.1",
            "sui.1",
            "aut.1",
            "eng.fa",
            "por.taca.portugal",
            "ned.cup",
            "sco.tennents",
            "sco.cis",
        ):
            self.assertIn(slug, slugs)
        self.assertLess(slugs.index("bel.1"), slugs.index("tur.1"))
        self.assertLess(slugs.index("aut.1"), slugs.index("eng.fa"))
        self.assertLess(slugs.index("eng.fa"), slugs.index("club.friendly"))

    def test_tick_budget_weekend(self) -> None:
        cfg = {"max_posts_per_tick": 8, "weekend_max_posts": 12}
        fri = datetime(2026, 8, 14, 23, 0)  # vendredi
        sat = datetime(2026, 8, 15, 23, 0)
        self.assertEqual(ms.tick_post_budget(cfg, now=fri), 8)
        self.assertEqual(ms.tick_post_budget(cfg, now=sat), 12)

    def test_espn_status_keeps_ft_detail(self) -> None:
        event = {
            "id": "401000001",
            "date": "2026-08-14T20:00:00Z",
            "competitions": [
                {
                    "status": {
                        "type": {
                            "state": "in",
                            "completed": False,
                            "name": "STATUS_SECOND_HALF",
                            "description": "Second Half",
                            "detail": "FT",
                            "shortDetail": "FT",
                        }
                    },
                    "venue": {},
                    "competitors": [
                        {
                            "homeAway": "home",
                            "score": "2",
                            "team": {"id": "359", "displayName": "Arsenal"},
                        },
                        {
                            "homeAway": "away",
                            "score": "1",
                            "team": {"id": "363", "displayName": "Chelsea"},
                        },
                    ],
                }
            ],
        }
        parsed = uf._parse_espn_event(event, "Africa/Lome", "Premier League")
        assert parsed is not None
        self.assertEqual(parsed["status"]["detail"], "FT")
        self.assertTrue(ms.status_is_final(parsed["status"]))
        self.assertFalse(ms.status_is_final({"state": "in", "detail": "67'"}))


class ImportSmokeTests(unittest.TestCase):
    def test_predictions_imports_fetch(self) -> None:
        import predictions as pred

        self.assertTrue(callable(pred._fetch_espn_summary))


class StatusSafetyTests(unittest.TestCase):
    """Non-régression : matchs reportés (0-0) et matchs encore en jeu (78')."""

    def test_postponed_and_canceled_are_never_final_or_eligible(self) -> None:
        now = datetime(2026, 8, 14, 23, 0)
        cfg = {
            "post_friendlies": False,
            "require_boxscore": False,
            "minutes_after_kickoff": 120,
            "share_telegram": True,
            "share_facebook": True,
        }
        for st in (
            {"state": "post", "completed": False, "detail": "Postponed", "name": "STATUS_POSTPONED"},
            {"state": "post", "completed": False, "detail": "Canceled", "name": "STATUS_CANCELED"},
            {"state": "post", "completed": False, "detail": "Abandoned"},
            {"state": "in", "completed": False, "detail": "Suspended"},
            {"state": "pre", "completed": False, "detail": "Delayed"},
        ):
            self.assertTrue(ms.status_is_not_played(st), st)
            self.assertFalse(ms.status_is_final(st), st)
            m = _match(time="18:00", score_home=0, score_away=0, status=st)
            self.assertFalse(ms.scores_ready_to_publish(m, now=now, minutes_after=120), st)
            self.assertEqual(ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=cfg), [], st)

    def test_live_78_minute_is_not_published_even_after_minutes_after(self) -> None:
        """Régression Como vs Venezia (78' à +98 min) : ne jamais poster avant la fin."""
        now = datetime(2026, 8, 14, 22, 10)  # +130 min après 20:00 (retard de coup d'envoi)
        cfg = {
            "post_friendlies": False,
            "require_boxscore": False,
            "minutes_after_kickoff": 120,
            "share_telegram": True,
            "share_facebook": True,
        }
        for st in (
            {"state": "in", "completed": False, "detail": "78'", "name": "STATUS_SECOND_HALF"},
            {"state": "in", "completed": False, "detail": "88'", "description": "Second Half"},
            {"state": "in", "completed": False, "detail": "HT", "name": "STATUS_HALFTIME"},
            {"state": "in", "completed": False, "detail": "45'+2'", "name": "STATUS_FIRST_HALF"},
        ):
            self.assertTrue(ms.still_in_regulation_play(st), st)
            m = _match(time="20:00", score_home=1, score_away=0, status=st)
            self.assertFalse(ms.scores_ready_to_publish(m, now=now, minutes_after=120), st)
            self.assertEqual(ms.eligible_matches([m], tips=[], posts=[], now=now, cfg=cfg), [], st)

    def test_fetch_summary_rejects_postponed_even_if_fixture_missing_status(self) -> None:
        summary = {
            "header": {
                "competitions": [
                    {
                        "status": {
                            "type": {
                                "state": "post",
                                "completed": False,
                                "detail": "Postponed",
                                "name": "STATUS_POSTPONED",
                            }
                        },
                        "competitors": [
                            {"homeAway": "home", "score": "0"},
                            {"homeAway": "away", "score": "0"},
                        ],
                    }
                ]
            }
        }
        m = _match(time="18:00", score_home=0, score_away=0, status={"state": "pre"})
        with patch("match_stats.requests.get") as get:
            get.return_value.raise_for_status.return_value = None
            get.return_value.json.return_value = summary
            self.assertIsNone(
                ms.fetch_espn_summary(m, now=datetime(2026, 8, 14, 22, 0), minutes_after=120)
            )

    def test_tip_status_string_does_not_crash_and_espn_dict_still_gates(self) -> None:
        """Un prono « posted_tg » ne doit pas faire planter le job scores."""
        now = datetime(2026, 8, 14, 23, 0)
        self.assertFalse(ms.status_is_not_played("posted_tg"))
        self.assertFalse(ms.status_is_final("posted_tg"))
        self.assertEqual(ms._status_blob("posted_tg"), "")
        self.assertFalse(ms.still_in_extra_time("posted_tg"))
        self.assertFalse(ms.still_in_regulation_play("pending"))

        postponed = {
            "state": "post",
            "completed": False,
            "detail": "Postponed",
            "name": "STATUS_POSTPONED",
        }
        self.assertTrue(ms.status_is_not_played(postponed))
        self.assertFalse(ms.status_is_final(postponed))
        self.assertFalse(
            ms.scores_ready_to_publish(
                _match(time="18:00", score_home=0, score_away=0, status=postponed),
                now=now,
                minutes_after=120,
            )
        )

        ft = {"state": "post", "completed": True, "detail": "FT", "name": "STATUS_FULL_TIME"}
        self.assertTrue(ms.status_is_final(ft))
        self.assertTrue(
            ms.scores_ready_to_publish(
                _match(status=ft, score_home=2, score_away=1),
                now=now,
                minutes_after=120,
            )
        )

        summary_ft = {
            "header": {
                "competitions": [
                    {
                        "status": {"type": ft},
                        "competitors": [
                            {"homeAway": "home", "score": "2"},
                            {"homeAway": "away", "score": "1"},
                        ],
                    }
                ]
            }
        }
        tip = _match(status="posted_tg", event_id="401000001", score_home=None, score_away=None)
        tmp = Path(tempfile.mkdtemp())
        old = ms.FIXTURES_PATH
        ms.FIXTURES_PATH = tmp / "fixtures.json"
        ms.FIXTURES_PATH.write_text(json.dumps({"matches": []}), encoding="utf-8")
        try:
            with patch("match_stats.requests.get") as get:
                get.return_value.raise_for_status.return_value = None
                get.return_value.json.return_value = summary_ft
                published = ms.fetch_espn_summary(tip, now=now, minutes_after=120)
            self.assertIsNotNone(published)
            assert published is not None
            self.assertEqual((published["score_home"], published["score_away"]), (2, 1))

            ms.FIXTURES_PATH.write_text(
                json.dumps(
                    {"matches": [_match(status=postponed, score_home=0, score_away=0)]}
                ),
                encoding="utf-8",
            )
            with patch("match_stats.requests.get") as get:
                get.return_value.raise_for_status.return_value = None
                get.return_value.json.return_value = summary_ft
                self.assertIsNone(ms.fetch_espn_summary(tip, now=now, minutes_after=120))

            with patch("match_stats.requests.get") as get:
                get.return_value.raise_for_status.return_value = None
                get.return_value.json.return_value = summary_ft
                self.assertIsNone(
                    ms.fetch_espn_summary(
                        _match(status=postponed, score_home=0, score_away=0),
                        now=now,
                        minutes_after=120,
                    )
                )

            ft_match = _match(status=ft, score_home=2, score_away=1)
            with patch("match_stats.requests.get") as get:
                get.return_value.raise_for_status.return_value = None
                get.return_value.json.return_value = summary_ft
                finished = ms.fetch_espn_summary(ft_match, now=now, minutes_after=120)
            self.assertIsNotNone(finished)
            assert finished is not None
            self.assertEqual((finished["score_home"], finished["score_away"]), (2, 1))
        finally:
            ms.FIXTURES_PATH = old


class RefreshTodayScoresTests(unittest.TestCase):
    """Non-régression : upsert des matchs absents + pas d'écriture inutile."""

    def test_inserts_missing_match_and_skips_noop_write(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        old_fix = uf.FIXTURES_PATH
        uf.FIXTURES_PATH = tmp / "fixtures.json"
        uf.FIXTURES_PATH.write_text(
            json.dumps({"matches": [], "matches_today": 0, "last_updated": "2026-08-14T05:00:00Z"}),
            encoding="utf-8",
        )
        fresh_match = {
            "id": "401999999",
            "date": "2026-08-14",
            "time": "17:00",
            "home": "Bayern",
            "away": "Dortmund",
            "source": "ger.1",
            "stage": "Bundesliga",
            "tbd": False,
            "score_home": 2,
            "score_away": 1,
            "status": {"state": "post", "completed": True, "detail": "FT"},
            "odds_snapshot": {"book": "espn", "home": 1.8},
        }
        try:
            with (
                patch.object(uf, "_today_local", return_value=date(2026, 8, 14)),
                patch.object(
                    uf,
                    "_sources",
                    return_value=[{"slug": "ger.1", "label": "Bundesliga", "url": "https://example.test"}],
                ),
                patch.object(uf, "_fetch_espn_range", return_value=([dict(fresh_match)], True)),
            ):
                rc1 = uf.refresh_today_scores()
                self.assertEqual(rc1, 0)
                saved = json.loads(uf.FIXTURES_PATH.read_text(encoding="utf-8"))
                self.assertEqual(len(saved["matches"]), 1)
                self.assertEqual(saved["matches"][0]["id"], "401999999")
                self.assertNotIn("odds_snapshot", saved["matches"][0])
                first_stamp = saved["last_updated"]

                # Second passage identique : aucun changement -> fichier inchangé.
                rc2 = uf.refresh_today_scores()
                self.assertEqual(rc2, 0)
                saved2 = json.loads(uf.FIXTURES_PATH.read_text(encoding="utf-8"))
                self.assertEqual(saved2["last_updated"], first_stamp)
        finally:
            uf.FIXTURES_PATH = old_fix

    def test_creates_fixtures_file_when_missing(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        old_fix = uf.FIXTURES_PATH
        uf.FIXTURES_PATH = tmp / "fixtures.json"
        fresh_match = {
            "id": "401888888",
            "date": "2026-08-14",
            "time": "19:00",
            "home": "PSG",
            "away": "OM",
            "source": "fra.1",
            "stage": "Ligue 1",
            "tbd": False,
            "score_home": 3,
            "score_away": 0,
            "status": {"state": "post", "completed": True, "detail": "FT"},
        }
        try:
            with (
                patch.object(uf, "_today_local", return_value=date(2026, 8, 14)),
                patch.object(
                    uf,
                    "_sources",
                    return_value=[{"slug": "fra.1", "label": "Ligue 1", "url": "https://example.test"}],
                ),
                patch.object(uf, "_fetch_espn_range", return_value=([fresh_match], True)),
            ):
                rc = uf.refresh_today_scores()
                self.assertEqual(rc, 0)
                self.assertTrue(uf.FIXTURES_PATH.exists())
                saved = json.loads(uf.FIXTURES_PATH.read_text(encoding="utf-8"))
                self.assertEqual(len(saved["matches"]), 1)
        finally:
            uf.FIXTURES_PATH = old_fix


class AdaptivePollingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = {
            "post_friendlies": False,
            "share_telegram": False,
            "share_facebook": True,
        }

    def test_60s_in_finishing_window(self) -> None:
        m = _match(time="15:00", status={"state": "in", "completed": False, "detail": "82'"})
        now = datetime(2026, 8, 14, 16, 40)  # +100 min
        self.assertEqual(
            ms.compute_next_poll_interval(matches=[m], tips=[], posts=[], now=now, cfg=self.cfg),
            60,
        )

    def test_60s_when_final_and_unposted(self) -> None:
        m = _match(time="15:00", status={"state": "post", "completed": True, "detail": "FT"})
        now = datetime(2026, 8, 14, 17, 10)
        self.assertEqual(
            ms.compute_next_poll_interval(matches=[m], tips=[], posts=[], now=now, cfg=self.cfg),
            60,
        )

    def test_180s_during_first_half(self) -> None:
        m = _match(time="15:00", status={"state": "in", "completed": False, "detail": "25'"})
        now = datetime(2026, 8, 14, 15, 25)
        self.assertEqual(
            ms.compute_next_poll_interval(matches=[m], tips=[], posts=[], now=now, cfg=self.cfg),
            180,
        )

    def test_300s_before_kickoff(self) -> None:
        m = _match(time="20:00", status={"state": "pre", "completed": False})
        now = datetime(2026, 8, 14, 15, 0)
        self.assertEqual(
            ms.compute_next_poll_interval(matches=[m], tips=[], posts=[], now=now, cfg=self.cfg),
            300,
        )

    def test_600s_when_all_posted_or_postponed(self) -> None:
        posted_m = _match(id="1", time="15:00")
        postponed_m = _match(
            id="2",
            time="18:00",
            status={"state": "post", "completed": False, "detail": "Postponed"},
        )
        posts = [{"id": "1", "event_id": "1", "facebook_posted_at": "2026-08-14 17:00"}]
        now = datetime(2026, 8, 14, 19, 30)
        self.assertEqual(
            ms.compute_next_poll_interval(
                matches=[posted_m, postponed_m], tips=[], posts=posts, now=now, cfg=self.cfg
            ),
            600,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
