#!/usr/bin/env python3
"""Programme du jour : 08:00 Africa/Lome, un post par compétition, espacé."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token-matchs-du-jour")

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bot as bot_mod  # noqa: E402


_LOME = ZoneInfo("Africa/Lome")
_SLOT = {"time": "08:00", "category": "matchs_du_jour", "telegram": True, "facebook": True}


def _lome(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    """Heure naive déjà convertie en Africa/Lome (comme `_now_local`)."""
    return datetime(year, month, day, hour, minute, tzinfo=_LOME).replace(tzinfo=None)


def _group(key: str, stage: str, home: str, away: str, day: str = "2026-10-26") -> dict:
    match = {
        "id": key,
        "date": day,
        "time": "18:00",
        "home": home,
        "away": away,
        "stage": stage,
        "source": key,
    }
    return {"key": key, "source": key, "stage": stage, "matches": [match]}


class ScheduleConfigTests(unittest.TestCase):
    def test_timezone_is_lome(self) -> None:
        self.assertEqual(bot_mod.bot_timezone_name(), "Africa/Lome")
        self.assertEqual(bot_mod.CONFIG.get("timezone"), "Africa/Lome")

    def test_slot_is_08_00_on_telegram_and_facebook(self) -> None:
        slot = bot_mod.matchs_du_jour_slot()
        self.assertIsNotNone(slot)
        assert slot is not None
        self.assertEqual(slot["time"], "08:00")
        self.assertEqual(slot["category"], "matchs_du_jour")
        self.assertTrue(slot.get("telegram", True))
        self.assertTrue(slot.get("facebook", True))

    def test_spacing_is_a_few_minutes(self) -> None:
        self.assertEqual(bot_mod.programme_spacing_minutes(), 3.0)
        self.assertEqual(bot_mod.programme_max_competitions_per_run(), 4)
        self.assertEqual(
            bot_mod.programme_spacing_minutes(
                {"matchs_du_jour": {"minutes_between_competitions": 5}}
            ),
            5.0,
        )


class SlotDueTests(unittest.TestCase):
    def test_not_due_before_08_00_lome(self) -> None:
        now = _lome(2026, 10, 26, 7, 59)
        self.assertFalse(bot_mod.slot_is_due(_SLOT, now, {}))

    def test_due_at_08_00_lome(self) -> None:
        now = _lome(2026, 10, 26, 8, 0)
        self.assertTrue(bot_mod.slot_is_due(_SLOT, now, {}))

    def test_due_from_08_00_until_10_00(self) -> None:
        """Le programme part à 08:00, 09:42, 10:00 — pas après."""
        self.assertTrue(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 8, 0), {}))
        self.assertTrue(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 9, 42), {}))
        self.assertTrue(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 10, 0), {}))
        self.assertFalse(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 10, 1), {}))
        self.assertFalse(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 11, 0), {}))
        self.assertFalse(bot_mod.slot_is_due(_SLOT, _lome(2026, 10, 26, 13, 0), {}))

    def test_programme_window_is_08_to_10(self) -> None:
        self.assertFalse(bot_mod.in_programme_window(_lome(2026, 10, 26, 7, 59)))
        self.assertTrue(bot_mod.in_programme_window(_lome(2026, 10, 26, 8, 0)))
        self.assertTrue(bot_mod.in_programme_window(_lome(2026, 10, 26, 10, 0)))
        self.assertFalse(bot_mod.in_programme_window(_lome(2026, 10, 26, 10, 1)))

    def test_promo_keeps_six_hour_grace(self) -> None:
        slot = {"time": "16:00", "category": "promo_joueur"}
        self.assertTrue(bot_mod.slot_is_due(slot, _lome(2026, 10, 26, 21, 59), {}))
        self.assertFalse(bot_mod.slot_is_due(slot, _lome(2026, 10, 26, 22, 1), {}))

    def test_already_sent_today_is_not_due(self) -> None:
        now = _lome(2026, 10, 26, 8, 5)
        state = {"08:00|matchs_du_jour": "2026-10-26"}
        with (
            patch.object(bot_mod, "_programme_started_today", return_value=True),
            patch.object(bot_mod, "_programme_still_has_work", return_value=False),
        ):
            self.assertFalse(bot_mod.slot_is_due(_SLOT, now, state))

    def test_ghost_mark_without_todays_programme_is_still_due(self) -> None:
        """Marqué envoyé trop tôt sans aucun post : on republie avant 10:00."""
        now = _lome(2026, 10, 26, 9, 42)
        state = {"08:00|matchs_du_jour": "2026-10-26"}
        with patch.object(bot_mod, "_programme_started_today", return_value=False):
            self.assertTrue(bot_mod.slot_is_due(_SLOT, now, state))

    def test_ghost_mark_after_10_00_is_not_due(self) -> None:
        now = _lome(2026, 10, 26, 10, 1)
        state = {"08:00|matchs_du_jour": "2026-10-26"}
        with patch.object(bot_mod, "_programme_started_today", return_value=False):
            self.assertFalse(bot_mod.slot_is_due(_SLOT, now, state))

    def test_yesterday_state_is_due_again(self) -> None:
        now = _lome(2026, 10, 26, 8, 0)
        state = {"08:00|matchs_du_jour": "2026-10-25"}
        self.assertTrue(bot_mod.slot_is_due(_SLOT, now, state))

    def test_unfinished_programme_stops_after_10_00(self) -> None:
        now = _lome(2026, 10, 26, 10, 1)
        with patch.object(bot_mod, "_programme_started_today", return_value=True):
            self.assertFalse(bot_mod.slot_is_due(_SLOT, now, {}))

    def test_started_but_incomplete_stays_due_before_10_00(self) -> None:
        now = _lome(2026, 10, 26, 9, 50)
        state = {"08:00|matchs_du_jour": "2026-10-26"}
        with (
            patch.object(bot_mod, "_programme_started_today", return_value=True),
            patch.object(bot_mod, "_programme_still_has_work", return_value=True),
        ):
            self.assertTrue(bot_mod.slot_is_due(_SLOT, now, state))


class TickOrderTests(unittest.TestCase):
    def test_finished_scores_are_published_before_pronos(self) -> None:
        """Un match de midi ne doit pas attendre la veille ni un dump à 17 h."""
        order: list[str] = []
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 13, 0)),
            patch.object(bot_mod, "_run_match_stats_pipeline", lambda **_k: order.append("stats")),
            patch.object(bot_mod, "_run_predictions_pipeline", lambda: order.append("pred")),
            patch.object(bot_mod, "_run_odds_pipeline", lambda: None),
            patch.object(bot_mod, "_run_weekly_recap", lambda **_k: None),
            patch.object(bot_mod, "_load_state", return_value=set()),
            patch.object(bot_mod, "run_campaign_tick", lambda *_a, **_k: None),
            patch.object(bot_mod, "_campaign_end", return_value=None),
            patch.object(bot_mod, "_load_recurring_state", return_value={}),
            patch.object(bot_mod, "run_recurring_tick", lambda *_a, **_k: None),
            patch.object(bot_mod, "process_incoming", lambda *_a, **_k: None),
            patch.object(bot_mod, "_load_updates_state", return_value={}),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_once()
        self.assertEqual(order[:2], ["stats", "pred"])

    def test_morning_programme_runs_before_scores(self) -> None:
        """Entre 08:00 et 10:00 le programme part avant le pipeline ESPN."""
        order: list[str] = []
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 0)),
            patch.object(bot_mod, "_run_recurring_if_idle", lambda: order.append("programme")),
            patch.object(bot_mod, "_run_match_stats_pipeline", lambda **_k: order.append("stats")),
            patch.object(bot_mod, "_run_predictions_pipeline", lambda: order.append("pred")),
            patch.object(bot_mod, "_run_odds_pipeline", lambda: None),
            patch.object(bot_mod, "_run_weekly_recap", lambda **_k: None),
            patch.object(bot_mod, "process_incoming", lambda *_a, **_k: None),
            patch.object(bot_mod, "_load_updates_state", return_value={}),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_once()
        self.assertEqual(order[:2], ["programme", "stats"])


class RecurringTickTests(unittest.TestCase):
    def test_fires_matchs_du_jour_at_08_00(self) -> None:
        sent: list[tuple[str, bool, bool]] = []

        def _send(category: str, telegram: bool = True, facebook: bool = True) -> bool:
            sent.append((category, telegram, facebook))
            return True

        rec: dict = {}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 0)),
            patch.object(bot_mod, "send", side_effect=_send),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertIn(("matchs_du_jour", True, True), sent)
        self.assertEqual(rec.get("08:00|matchs_du_jour"), "2026-10-26")

    def test_does_not_fire_before_08_00(self) -> None:
        sent: list[str] = []
        rec: dict = {}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 7, 59)),
            patch.object(bot_mod, "send", side_effect=lambda *a, **k: sent.append("x") or True),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertEqual(sent, [])
        self.assertNotIn("08:00|matchs_du_jour", rec)

    def test_unfinished_slate_is_retried_next_tick(self) -> None:
        rec: dict = {}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 10)),
            patch.object(bot_mod, "send", return_value=False),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertNotIn("08:00|matchs_du_jour", rec)

    def test_late_morning_before_10_00_still_publishes(self) -> None:
        """Un cron à 09:42 doit encore envoyer le programme."""
        sent: list[str] = []
        rec: dict = {}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 9, 42)),
            patch.object(bot_mod, "send", side_effect=lambda cat, **k: sent.append(cat) or True),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "_programme_started_today", return_value=False),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertIn("matchs_du_jour", sent)
        self.assertEqual(rec.get("08:00|matchs_du_jour"), "2026-10-26")

    def test_ghost_mark_still_publishes_before_10_00(self) -> None:
        """État 'envoyé' sans programme_state du jour : on poste avant 10:00."""
        sent: list[str] = []
        rec = {"08:00|matchs_du_jour": "2026-10-26"}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 9, 15)),
            patch.object(bot_mod, "send", side_effect=lambda cat, **k: sent.append(cat) or True),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "_programme_started_today", return_value=False),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertIn("matchs_du_jour", sent)
        self.assertEqual(rec.get("08:00|matchs_du_jour"), "2026-10-26")

    def test_after_10_00_skips_unsent_programme(self) -> None:
        """Après 10:00 on n'envoie plus le programme du jour."""
        sent: list[str] = []
        rec: dict = {}
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 10, 1)),
            patch.object(bot_mod, "send", side_effect=lambda cat, **k: sent.append(cat) or True),
            patch.object(bot_mod, "_save_recurring_state"),
            patch.object(bot_mod, "_programme_started_today", return_value=False),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_recurring_tick(rec)
        self.assertNotIn("matchs_du_jour", sent)
        self.assertEqual(rec.get("08:00|matchs_du_jour"), "2026-10-26")

    def test_programme_once_is_noop_after_10_00(self) -> None:
        sent: list[str] = []
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 13, 0)),
            patch.object(bot_mod, "_run_recurring_if_idle", lambda: sent.append("x")),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_programme_once()
        self.assertEqual(sent, [])

    def test_programme_once_runs_inside_window(self) -> None:
        sent: list[str] = []
        with (
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 5)),
            patch.object(bot_mod, "_run_recurring_if_idle", lambda: sent.append("ok")),
            patch.object(bot_mod, "facebook", None),
        ):
            bot_mod.run_programme_once()
        self.assertEqual(sent, ["ok"])


class SendMatchSlateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.state = self.tmp / "programme_state.json"
        self.slept: list[float] = []
        self.published: list[str] = []
        self.groups = [
            _group("eng.1", "Premier League", "Arsenal", "Chelsea"),
            _group("fra.1", "Ligue 1", "PSG", "Lyon"),
            {"key": "ita.1", "source": "ita.1", "stage": "Serie A", "matches": []},
        ]

    def _run(self, **kwargs) -> bool:
        image = self.tmp / "affiche.png"
        image.write_bytes(b"png")

        def _publish(text, **kw):
            self.published.append(kw.get("log_label") or "")
            return True, True

        with (
            patch.object(bot_mod, "PROGRAMME_STATE_PATH", self.state),
            patch.object(bot_mod.predictions_engine, "slate_by_championship", return_value=self.groups),
            patch.object(
                bot_mod.predictions_engine,
                "build_championship_matches_post",
                side_effect=lambda g: (
                    f"{g.get('stage')} — lundi 26/10\n\n18:00 GMT · "
                    f"{g['matches'][0]['home']} vs {g['matches'][0]['away']}"
                    if g.get("matches")
                    else ""
                ),
            ),
            patch.object(bot_mod.affiche_mod, "render_slate_affiche", return_value=image),
            patch.object(bot_mod, "_publish_channels", side_effect=_publish),
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 0)),
            patch.object(bot_mod, "programme_max_competitions_per_run", return_value=kwargs.get("max_per_run", 4)),
            patch.object(bot_mod, "programme_spacing_minutes", return_value=kwargs.get("gap", 3.0)),
        ):
            return bot_mod.send_match_slate(
                telegram=True,
                facebook=True,
                sleep=self.slept.append,
            )

    def test_one_post_per_competition_skips_empty(self) -> None:
        ok = self._run()
        self.assertTrue(ok)
        self.assertEqual(
            self.published,
            ["matchs_du_jour:eng.1", "matchs_du_jour:fra.1"],
        )
        self.assertNotIn("matchs_du_jour:ita.1", self.published)
        state = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(state["telegram"], ["eng.1", "fra.1"])
        self.assertEqual(state["facebook"], ["eng.1", "fra.1"])

    def test_spaces_competitions_a_few_minutes_apart(self) -> None:
        self._run(gap=3.0)
        self.assertEqual(self.slept, [180.0])

    def test_caps_posts_per_run_and_leaves_the_rest(self) -> None:
        ok = self._run(max_per_run=1)
        self.assertFalse(ok)
        self.assertEqual(self.published, ["matchs_du_jour:eng.1"])
        self.assertEqual(self.slept, [])
        state = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(state["telegram"], ["eng.1"])

        self.published.clear()
        self.slept.clear()
        ok = self._run(max_per_run=1)
        self.assertTrue(ok)
        self.assertEqual(self.published, ["matchs_du_jour:fra.1"])

    def test_facebook_deferred_marks_telegram_only(self) -> None:
        """Telegram est déjà parti : on le marque, Facebook reste à refaire."""

        def _publish(text, **kw):
            del text
            self.published.append(kw.get("log_label") or "")
            raise bot_mod.FacebookDeferred("budget du passage atteint")

        image = self.tmp / "affiche.png"
        image.write_bytes(b"png")
        with (
            patch.object(bot_mod, "PROGRAMME_STATE_PATH", self.state),
            patch.object(bot_mod.predictions_engine, "slate_by_championship", return_value=self.groups),
            patch.object(
                bot_mod.predictions_engine,
                "build_championship_matches_post",
                side_effect=lambda g: (
                    f"{g.get('stage')} — lundi 26/10\n\n18:00 GMT · "
                    f"{g['matches'][0]['home']} vs {g['matches'][0]['away']}"
                    if g.get("matches")
                    else ""
                ),
            ),
            patch.object(bot_mod.affiche_mod, "render_slate_affiche", return_value=image),
            patch.object(bot_mod, "_publish_channels", side_effect=_publish),
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 8, 0)),
            patch.object(bot_mod, "programme_max_competitions_per_run", return_value=4),
            patch.object(bot_mod, "programme_spacing_minutes", return_value=0),
        ):
            ok = bot_mod.send_match_slate(telegram=True, facebook=True, sleep=self.slept.append)
        self.assertFalse(ok)
        self.assertEqual(self.published, ["matchs_du_jour:eng.1"])
        state = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(state["telegram"], ["eng.1"])
        self.assertEqual(state["facebook"], [])

    def test_tips_facebook_deferred_marks_telegram(self) -> None:
        tips = [{"id": "t1"}]
        marked: list[tuple[str, str]] = []
        image = self.tmp / "pronos.png"
        image.write_bytes(b"png")

        def _publish(text, **kw):
            del text, kw
            raise bot_mod.FacebookDeferred("budget du passage atteint")

        with (
            patch.object(bot_mod.predictions_engine, "public_tips_today", return_value=tips),
            patch.object(bot_mod.predictions_engine, "build_daily_digest", return_value="digest"),
            patch.object(bot_mod.predictions_engine, "mark_digest_posted", side_effect=lambda tip_id, channel: marked.append((tip_id, channel))),
            patch.object(bot_mod.affiche_mod, "render_slate_affiche", return_value=image),
            patch.object(bot_mod, "_publish_channels", side_effect=_publish),
            patch.object(bot_mod, "_now_local", return_value=_lome(2026, 10, 26, 9, 0)),
        ):
            ok = bot_mod.send_tips_slate(telegram=True, facebook=True)
        self.assertFalse(ok)
        self.assertEqual(marked, [("t1", "telegram")])

    def test_no_post_when_no_match_today(self) -> None:
        self.groups = []
        ok = self._run()
        self.assertTrue(ok)
        self.assertEqual(self.published, [])
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
