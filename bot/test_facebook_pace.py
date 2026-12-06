#!/usr/bin/env python3
"""Écart minimum entre deux publications Facebook."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import facebook


T0 = datetime(2026, 10, 20, 17, 0, tzinfo=timezone.utc)


class FacebookPaceTests(unittest.TestCase):
    def setUp(self) -> None:
        facebook.reset_run_pace()
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "facebook_pace.json"
        self.slept: list[float] = []

    def _acquire(self, now: datetime, **kwargs) -> None:
        facebook.acquire_slot(
            self.path,
            min_minutes=kwargs.get("min_minutes", 3),
            max_posts_per_run=kwargs.get("max_posts_per_run", 4),
            now=now,
            sleep=self.slept.append,
            ignore_run_budget=kwargs.get("ignore_run_budget", False),
            immediate=kwargs.get("immediate", False),
        )

    def test_first_post_does_not_wait(self) -> None:
        self._acquire(T0)
        self.assertEqual(self.slept, [])
        facebook.remember_post(self.path, now=T0)
        self.assertEqual(facebook.posts_this_run(), 1)
        stored = facebook.load_last_posted(self.path)
        assert stored is not None
        self.assertEqual(stored, T0)

    def test_second_post_waits_the_remaining_minutes(self) -> None:
        facebook.remember_post(self.path, now=T0)
        facebook.reset_run_pace()
        self._acquire(T0 + timedelta(seconds=30))
        self.assertEqual(len(self.slept), 1)
        self.assertAlmostEqual(self.slept[0], 150.0, delta=0.1)

    def test_no_wait_once_the_gap_has_elapsed(self) -> None:
        facebook.remember_post(self.path, now=T0)
        facebook.reset_run_pace()
        self._acquire(T0 + timedelta(minutes=3))
        self.assertEqual(self.slept, [])

    def test_run_budget_defers_without_sleeping(self) -> None:
        for i in range(4):
            moment = T0 + timedelta(minutes=3 * i)
            self._acquire(moment)
            facebook.remember_post(self.path, now=moment)
        self.slept.clear()
        with self.assertRaises(facebook.FacebookDeferred):
            self._acquire(T0 + timedelta(minutes=30))
        self.assertEqual(self.slept, [])
        self.assertEqual(facebook.posts_this_run(), 4)

    def test_scheduled_post_still_waits_when_the_budget_is_full(self) -> None:
        facebook.remember_post(self.path, now=T0)
        facebook.reset_run_pace()
        for i in range(4):
            moment = T0 + timedelta(minutes=3 * i)
            self._acquire(moment)
            facebook.remember_post(self.path, now=moment)
        self.slept.clear()
        self._acquire(T0 + timedelta(minutes=9, seconds=20), ignore_run_budget=True)
        self.assertEqual(len(self.slept), 1)
        self.assertAlmostEqual(self.slept[0], 160.0, delta=0.1)

    def test_match_result_skips_pause_and_budget(self) -> None:
        for i in range(4):
            facebook.remember_post(self.path, now=T0 + timedelta(minutes=3 * i))
        self._acquire(T0 + timedelta(minutes=9, seconds=10), immediate=True)
        self.assertEqual(self.slept, [])

    def test_zero_minutes_disables_the_pause(self) -> None:
        facebook.remember_post(self.path, now=T0)
        facebook.reset_run_pace()
        self._acquire(T0 + timedelta(seconds=5), min_minutes=0)
        self.assertEqual(self.slept, [])


class GraphErrorTests(unittest.TestCase):
    def test_graph_error_text_keeps_code_and_drops_token(self) -> None:
        class Response:
            text = "access_token=secret"
            status_code = 400

            def json(self) -> dict:
                return {
                    "error": {
                        "message": "Invalid OAuth access token.",
                        "code": 190,
                        "error_subcode": 463,
                    }
                }

        text = facebook.graph_error_text(Response())
        self.assertIn("Invalid OAuth access token.", text)
        self.assertIn("code 190", text)
        self.assertIn("subcode 463", text)
        self.assertNotIn("secret", text)

    def test_rejected_me_still_uses_the_page_token(self) -> None:
        facebook.clear_token_cache()

        class Response:
            ok = False
            status_code = 400
            text = ""

            def json(self) -> dict:
                return {"error": {"message": "Invalid OAuth access token.", "code": 190}}

        with (
            patch.dict(os.environ, {"FB_PAGE_TOKEN": "page-token"}),
            patch.object(facebook.requests, "get", return_value=Response()) as mock_get,
        ):
            self.assertEqual(facebook._page_access_token("103344299529682"), "page-token")
            # Deuxième appel : servi depuis le cache mémoire (pas de 2e GET /me).
            self.assertEqual(facebook._page_access_token("103344299529682"), "page-token")
            self.assertEqual(mock_get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
