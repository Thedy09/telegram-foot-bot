#!/usr/bin/env python3
"""Écart minimum entre deux publications Facebook."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
