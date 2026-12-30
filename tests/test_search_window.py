"""The search window covers exactly the days since the last successful search, plus one day of overlap."""

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import search_queries  # noqa: E402
import search_window  # noqa: E402

TODAY = date(2026, 12, 8)


class WindowTests(unittest.TestCase):
    def test_days_are_the_gap_plus_one_for_any_gap(self):
        for last, days in (("2026-11-28", 11), ("2026-12-07", 2), ("2026-12-08", 1), ("2026-11-12", 27)):
            state = {"linkedin": {"li-1": last}}
            self.assertEqual(search_window.linkedin_days(state, "li-1", TODAY), days)

    def test_no_record_uses_30_days_and_long_gaps_stop_at_60(self):
        self.assertEqual(search_window.linkedin_days({}, "li-1", TODAY), 30)
        self.assertEqual(search_window.linkedin_days({"linkedin": {"li-1": "2026-01-01"}}, "li-1", TODAY), 60)

    def test_a_date_in_the_future_still_searches_one_day(self):
        self.assertEqual(search_window.linkedin_days({"linkedin": {"li-1": "2026-12-20"}}, "li-1", TODAY), 1)

    def test_every_query_group_has_a_window(self):
        self.assertEqual(search_window.LINKEDIN_PREFIXES, tuple(f"li-{n}" for n in range(1, len(search_queries.LINKEDIN_QUERIES) + 1)))
        self.assertGreaterEqual(len(search_window.LINKEDIN_PREFIXES), 16)

    def test_a_reworded_or_new_query_has_no_history_and_looks_back_30_days(self):
        known = {"linkedin": {"li-1": "2026-12-07", "li-2": "2026-12-07"}, "queries": {"li-1": search_window.signature("li-1"), "li-2": "old-wording"}}
        self.assertEqual(search_window.linkedin_days(known, "li-1", TODAY), 2)
        self.assertEqual(search_window.linkedin_days(known, "li-2", TODAY), 30)  # wording changed since that search
        self.assertEqual(search_window.linkedin_days(known, "li-3", TODAY), 30)  # never searched
        self.assertEqual(search_window.linkedin_days({"linkedin": {"li-1": "2026-12-07"}, "queries": {}}, "li-1", TODAY), 30)

    def test_first_use_is_seeded_from_the_last_good_run_in_the_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp) / "daily_runs.jsonl"
            ok = {"status": "ok", "hits": 1}
            runs.write_text("\n".join(json.dumps(r) for r in (
                {"date": "2026-11-26", "source_health": {"linkedin-search": ok}},
                {"date": "2026-11-28", "source_health": {"linkedin-search": ok}},
                {"date": "2026-11-29", "source_health": {"linkedin-search": {"status": "failed"}}},
            )) + "\n", encoding="utf-8")
            state = search_window.load(Path(tmp) / "search_state.json", runs)
        self.assertEqual(state["linkedin"]["li-6"], "2026-11-28")
        self.assertNotIn("queries", state)

    def test_first_use_without_a_log_has_no_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = search_window.load(Path(tmp) / "search_state.json", Path(tmp) / "none.jsonl")
        self.assertEqual(state, {"linkedin": {}})


class CommitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "prefetch.json").write_text(json.dumps([
            {"portal": "linkedin-search", "file": "li-1", "status": "ok"},
            {"portal": "linkedin-search", "file": "li-2", "status": "failed"},
            {"portal": "other", "file": "x-1", "status": "ok"},
        ]), encoding="utf-8")
        sig = search_window.signature
        self.old = {"linkedin": {"li-1": "2026-11-28", "li-2": "2026-11-28"}, "queries": {"li-1": sig("li-1"), "li-2": sig("li-2")}}

    def test_a_failed_search_keeps_its_old_date_so_the_next_run_looks_further_back(self):
        state, report = search_window.commit(self.old, self.dir, TODAY)
        self.assertEqual(state["linkedin"], {"li-1": "2026-12-08", "li-2": "2026-11-28"})
        self.assertEqual(state["queries"], self.old["queries"])
        self.assertEqual(report["linkedin_not_advanced"], ["li-2"])
        self.assertEqual(search_window.linkedin_days(state, "li-2", date(2026, 12, 9)), 12)

    def test_a_successful_search_records_the_query_wording_it_used(self):
        state, _ = search_window.commit({"linkedin": {}}, self.dir, TODAY)
        self.assertEqual(state["queries"], {"li-1": search_window.signature("li-1")})
        self.assertEqual(search_window.linkedin_days(state, "li-1", date(2026, 12, 9)), 2)

    def test_without_a_prefetch_record_nothing_moves(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        state, _ = search_window.commit(self.old, empty, TODAY)
        self.assertEqual(state, self.old)


if __name__ == "__main__":
    unittest.main()
