"""portal_prefetch.py runs /daily's portal searches without the model; failures are recorded, never raised."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import portal_prefetch  # noqa: E402
import search_queries  # noqa: E402
import search_window  # noqa: E402


def fake_job(code: str) -> dict:
    return {"portal": "linkedin-search", "prefix": "li-1", "argv": [sys.executable, "-c", code]}


class PrefetchTests(unittest.TestCase):
    def test_public_linkedin_calls_are_80_percent_finance_20_percent_banking(self):
        jobs = portal_prefetch.commands("bun")
        self.assertEqual([j["prefix"] for j in jobs], list(search_window.LINKEDIN_PREFIXES))
        self.assertEqual(search_queries.BANKING_GROUPS * 5, len(jobs))
        banking = " ".join(j["argv"][-1] for j in jobs[-4:]).lower()
        finance = " ".join(j["argv"][-1] for j in jobs[:-4]).lower()
        for term in ("investment analyst", "private equity", "financial analyst", "controlling", "sfdr", "treasury"):
            self.assertIn(term, finance)
        for term in ("commercial banking", "investment banking", "kyc"):
            self.assertIn(term, banking)
        self.assertGreaterEqual(sum("German is a plus" in j["argv"][-1] for j in jobs), 5)
        for job in jobs:
            self.assertIn("Berufseinsteiger", job["argv"][-1])
        for job in jobs:
            self.assertIn("--format", job["argv"])
            query = job["argv"][-1]
            self.assertIn('-"Werkstudent"', query)
            self.assertIn('-"working student"', query)
            self.assertIn('-"Pflichtpraktikum"', query)
        self.assertTrue(all(j["portal"] == "linkedin-search" for j in jobs))

    def test_each_linkedin_query_asks_for_its_own_window(self):
        windows = {p: n + 10 for n, p in enumerate(search_window.LINKEDIN_PREFIXES, 1)}
        for n, job in enumerate(portal_prefetch.commands("bun", windows), 1):
            argv = job["argv"]
            self.assertEqual(argv[argv.index("--jobage") + 1], str(n + 10))
        self.assertTrue(all("--jobage" not in j["argv"] for j in portal_prefetch.commands("bun")))

    def test_summary_counts_calls_hits_and_failures_per_portal(self):
        results = [{"portal": "linkedin-search", "file": "li-1", "status": "ok", "hits": 3},
                   {"portal": "linkedin-search", "file": "li-2", "status": "failed", "hits": 0, "error": "x"}]
        summary = portal_prefetch.summarise(results)["linkedin-search"]
        self.assertEqual((summary["calls"], summary["ok"], summary["hits"]), (2, 1, 3))
        self.assertEqual(summary["failed"], [{"file": "li-2", "error": "x"}])

    def test_a_good_answer_is_counted_and_a_rerun_is_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            job = fake_job('import json;print(json.dumps({"meta":{"count":2},"results":[{},{}]}))')
            first = portal_prefetch.run_one(job, d)
            self.assertEqual((first["status"], first["hits"]), ("ok", 2))
            again = portal_prefetch.run_one(fake_job("raise SystemExit(5)"), d)
            self.assertEqual((again["status"], again["hits"], again.get("cached")), ("ok", 2, True))

    def test_a_crash_and_a_non_json_answer_are_recorded_as_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            crash = portal_prefetch.run_one(fake_job("import sys;sys.stderr.write('boom');sys.exit(3)"), d)
            self.assertEqual(crash["status"], "failed")
            self.assertIn("exit 3: boom", crash["error"])
            junk = portal_prefetch.run_one(fake_job("print('not json')"), d)
            self.assertEqual(junk["status"], "failed")


if __name__ == "__main__":
    unittest.main()
