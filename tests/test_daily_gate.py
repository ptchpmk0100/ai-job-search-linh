"""tools/daily_gate.py: the automatic /daily pipeline runs once per Europe/Berlin day."""

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import daily_gate  # noqa: E402

BERLIN = ZoneInfo("Europe/Berlin")


def at(y, mo, d, h, mi):
    return datetime(y, mo, d, h, mi, tzinfo=BERLIN)


class GateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def test_first_claim_wins_second_is_refused(self):
        ok, _ = daily_gate.claim("scheduler", os.getpid(), at(2026, 11, 2, 6, 45), self.root)
        self.assertTrue(ok)
        ok, stamp = daily_gate.claim("interactive", None, at(2026, 11, 2, 23, 59), self.root)
        self.assertFalse(ok)
        self.assertEqual(stamp["owner"], "scheduler")

    def test_resets_at_midnight_berlin_not_utc(self):
        # 23:30 Berlin on 2 Nov is 22:30 UTC; 00:05 Berlin on 3 Nov is 23:05 UTC on 2 Nov.
        self.assertTrue(daily_gate.claim("scheduler", None, at(2026, 11, 2, 23, 30), self.root)[0])
        self.assertFalse(daily_gate.claim("scheduler", None, at(2026, 11, 2, 23, 59), self.root)[0])
        self.assertTrue(daily_gate.claim("scheduler", None, at(2026, 11, 3, 0, 5), self.root)[0])

    def test_day_follows_berlin_across_summer_time_change(self):
        self.assertEqual(daily_gate.today(at(2026, 3, 29, 0, 30)), "2026-03-29")
        self.assertEqual(daily_gate.today(at(2026, 10, 25, 23, 59)), "2026-10-25")
        self.assertEqual(daily_gate.today(at(2026, 10, 26, 0, 0)), "2026-10-26")

    def test_failed_run_does_not_release_the_day(self):
        daily_gate.claim("scheduler", 999999999, at(2026, 11, 2, 6, 45), self.root)
        self.assertFalse(daily_gate.claim("scheduler", os.getpid(), at(2026, 11, 2, 7, 0), self.root)[0])

    def test_enter_requires_live_scheduler_claim_and_is_single_use(self):
        now = at(2026, 11, 2, 6, 45)
        self.assertFalse(daily_gate.enter(now, self.root)[0], "no claim at all")
        daily_gate.claim("interactive", os.getpid(), now, self.root)
        self.assertFalse(daily_gate.enter(now, self.root)[0], "claim owned by an interactive run")

    def test_enter_scheduler(self):
        now = at(2026, 11, 3, 6, 45)
        daily_gate.claim("scheduler", os.getpid(), now, self.root)
        self.assertTrue(daily_gate.enter(now, self.root)[0])
        self.assertFalse(daily_gate.enter(now, self.root)[0], "second entry refused")

    def test_enter_refused_when_wrapper_is_dead(self):
        now = at(2026, 11, 4, 6, 45)
        daily_gate.claim("scheduler", 2**22 + 12345, now, self.root)
        self.assertFalse(daily_gate.enter(now, self.root)[0])

    def test_cli_exit_codes(self):
        env = dict(os.environ, JOB_REPO=self.root)
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tools" / "daily_gate.py"), *a], capture_output=True, text=True, env=env)
        first = run("claim", "--owner", "interactive")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = run("claim", "--owner", "interactive")
        self.assertEqual(second.returncode, 3)
        self.assertTrue(second.stdout.startswith("REFUSED"))
        self.assertEqual(run("status").returncode, 0)
        self.assertEqual(run("enter").returncode, 3)


if __name__ == "__main__":
    unittest.main()
