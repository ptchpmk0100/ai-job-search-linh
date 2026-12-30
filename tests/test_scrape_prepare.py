"""/daily's scripted quick-fit: quick_fit.classify, scrape_state prepare and rank_state --by-fit."""

import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import quick_fit  # noqa: E402
import scrape_state  # noqa: E402

TODAY = date(2026, 11, 1)


def job(title, **over):
    base = {"title": title, "company": "Acme", "url": f"https://jobs.test/{abs(hash(title))}", "date": "2026-10-30"}
    base.update(over)
    return base


class ClassifyTests(unittest.TestCase):
    def check(self, hit, fit, status, reason=None):
        got = quick_fit.classify(hit, TODAY)
        self.assertEqual(got[:2], (fit, status), got)
        if reason:
            self.assertEqual(got[2], reason)

    def test_finance_roles_and_included_levels_are_kept(self):
        self.check(job("Junior Investment Analyst"), "high", "new")
        self.check(job("Graduate Programme Corporate Banking"), "high", "new")
        self.check(job("Trainee Controlling"), "high", "new")
        self.check(job("Internship Investment Management", snippet="Voluntary internship"), "high", "new")

    def test_german_compound_investment_titles_are_high(self):
        for title in ("Junior Investmentmanager (w/d/m)", "Einsteiger in die Vermögensverwaltung (m/w/d)",
                      "(Junior) Asset Manager*in", "Junior Portfoliomanager", "Trainee Fondsmanagement"):
            with self.subTest(title=title):
                self.check(job(title), "high", "new")

    def test_working_student_and_mandatory_only_roles_are_excluded(self):
        self.check(job("Werkstudent Investment Management"), "low", "skipped", "working-student-only")
        self.check(job("Finance Internship", snippet="Pflichtpraktikum only"), "low", "skipped", "mandatory-internship-only")
        self.check(job("Finance Internship", snippet="Pflichtpraktikum oder freiwilliges Praktikum"), "high", "new")

    def test_unspecified_internship_is_kept_for_manual_check(self):
        self.check(job("Praktikum Finance"), "high", "new", "internship-type-check")

    def test_non_finance_senior_role_is_kept_visible_with_low_fit(self):
        self.check(job("Senior Robotics Engineer"), "low", "new", "outside-business-scope-visible")

    def test_related_risk_and_adjacent_finance_roles_are_kept(self):
        self.check(job("Junior Fraud Analyst"), "high", "new")
        self.check(job("Finance Transformation Analyst"), "high", "new")
        self.check(job("Treasury Analyst"), "high", "new")

    def test_finance_and_banking_are_the_core_since_2026_12_11(self):
        for title in ("ESG Data Analyst", "Junior Risk Analyst", "KYC / AML Analyst", "Associate Infrastructure Investments (m/w/d)",
                      "Junior Controller", "Graduates - Lending Solutions (f/d/m)", "Financial Analyst", "Trainee Firmenkundenbank"):
            with self.subTest(title=title):
                self.check(job(title), "high", "new")

    def test_other_business_roles_stay_visible_as_medium(self):
        for title in ("Strategy Analyst (m/w/d)", "Junior Business Analyst", "Project Coordinator", "PMO Analyst",
                      "Corporate Development Analyst", "Production Planner", "Supply Chain Analyst", "Junior Buyer / Einkäufer",
                      "Operations Analyst", "Reporting Analyst", "Marketing Analyst", "HR Business Partner Assistant",
                      "Trainee People & Culture (all genders)", "Praktikum Unternehmensberatung"):
            with self.subTest(title=title):
                self.check(job(title), "medium", "new")

    def test_unrelated_technical_roles_stay_visible_with_low_fit(self):
        for title in ("Junior Software Engineer", "Elektroniker (m/w/d)", "Praktikum Softwareentwicklung"):
            with self.subTest(title=title):
                self.check(job(title), "low", "new", "outside-business-scope-visible")

    def test_posting_older_than_60_days_is_dropped_but_unknown_date_is_kept(self):
        self.check(job("Praktikum Investment Management", date="2026-08-01"), "low", "new", "posting-age-flag")
        self.check(job("Praktikum Investment Management", date="2026-09-02"), "high", "new")  # exactly 60 days
        self.check(job("Praktikum Investment Management", date=None), "high", "new")
        self.check(job("Praktikum Investment Management", date="ASAP"), "high", "new")

    def test_undeclared_language_requirement_overrides_a_good_match(self):
        self.check(job("Investment Internship", snippet="Fluent French is required."), "high", "new", "language-requirement-flag")

    def test_german_requirement_is_not_an_override(self):
        self.check(job("Investment Internship", snippet="Fließend Deutsch erforderlich."), "high", "new")

    def test_indeed_snippet_leads_are_never_new_but_keep_their_fit_hint(self):
        self.check(job("Investment Internship", snippet_only=True), "high", "skipped")

    def test_above_target_level_titles_are_marked_without_being_excluded(self):
        for title in ("Senior Finance Analyst", "Lead Risk Analyst", "Head of Treasury", "Principal Consultant",
                      "Finance Director", "Tax Partner", "Leiter Finance", "Teamleiter Controlling"):
            with self.subTest(title=title):
                self.assertTrue(quick_fit.is_above_target_level(job(title)))
                self.assertNotEqual(quick_fit.classify(job(title), TODAY)[1], "skipped")

    def test_manager_needs_several_years_and_exceptions_stay_on_target(self):
        self.assertTrue(quick_fit.is_above_target_level(
            job("Finance Manager", snippet="Requires at least 5 years of professional experience")))
        self.assertTrue(quick_fit.is_above_target_level(
            job("Finance Manager", snippet="Requires 3-5 years of relevant experience")))
        for hit in (
            job("Finance Manager", snippet="1 year of experience is helpful"),
            job("Trainee Manager Programme", snippet="Several years of experience welcome"),
            job("Investment Analyst (Senior)"),
        ):
            with self.subTest(title=hit["title"]):
                self.assertFalse(quick_fit.is_above_target_level(hit))


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "seen_jobs.json"
        self.tracker = self.root / "tracker.csv"
        self.out = self.root / "scratch" / "store.json"

    def run_prepare(self, results=None, cli=None):
        args = argparse.Namespace(
            command="prepare", results=results or [], cli=cli, out=self.out, today=TODAY.isoformat(),
            state=self.state, tracker=self.tracker,
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(scrape_state.run(args), 0)
        return json.loads(buf.getvalue())

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_prepare_writes_a_store_file_the_store_command_accepts_and_prints_counts_only(self):
        raw = self.write("li-1.json", {"meta": {"count": 3}, "results": [
            {"title": "Junior Investment Analyst", "company": "A", "url": "https://jobs.test/a", "date": "2026-10-30"},
            {"title": "Werkstudent Finance", "company": "B", "url": "https://jobs.test/b", "date": "2026-10-30"},
            {"title": "Pflichtpraktikum Risk", "company": "C", "url": "https://jobs.test/c", "date": "2026-10-30"},
        ]})
        gmail = self.write("gmail-hits.json", [
            {"title": "Finance Internship", "company": "D", "url": "https://jobs.test/d", "date": "2026-10-31",
             "source": "gmail", "portal": "gmail-indeed", "snippet_only": True},
        ])
        out = self.run_prepare(results=[gmail], cli=[["linkedin-search", str(raw)]])
        self.assertEqual(out["prepared"], 4)
        self.assertEqual(out["by_status_fit"], {"new/high": 1, "skipped/low": 2, "skipped/high": 1})
        self.assertNotIn("Junior Investment Analyst", json.dumps(out))
        entries = json.loads(self.out.read_text(encoding="utf-8"))
        by_title = {e["title"]: e for e in entries}
        self.assertEqual(by_title["Junior Investment Analyst"]["portal"], "linkedin-search")
        self.assertEqual(by_title["Junior Investment Analyst"]["source"], "cli")
        self.assertFalse(by_title["Junior Investment Analyst"]["above_target_level"])
        self.assertEqual(by_title["Finance Internship"]["snippet_only"], True)
        self.assertTrue(Path(out["audit_file"]).exists())
        # The store command must accept the file as is.
        store = argparse.Namespace(command="store", results=[self.out], state=self.state, tracker=self.tracker)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(scrape_state.run(store), 0)
        self.assertEqual(len(json.loads(self.state.read_text(encoding="utf-8"))["seen"]), 4)

    def test_prepare_skips_hits_already_in_history(self):
        raw = self.write("fh-1.json", {"results": [{"title": "Werkstudent Robotik", "company": "A", "url": "https://jobs.test/a"}]})
        self.run_prepare(cli=[["freehire-search", str(raw)]])
        store = argparse.Namespace(command="store", results=[self.out], state=self.state, tracker=self.tracker)
        with contextlib.redirect_stdout(io.StringIO()):
            scrape_state.run(store)
        again = self.run_prepare(cli=[["freehire-search", str(raw)]])
        self.assertEqual((again["prepared"], again["already_seen"]), (0, 1))


    def test_an_unreadable_portal_file_is_reported_and_does_not_stop_the_other_sources(self):
        good = self.write("li-1.json", {"results": [{"title": "Werkstudent Robotik", "company": "A", "url": "https://jobs.test/a"}]})
        bad = self.root / "fh-1.json"
        bad.write_text("not json", encoding="utf-8")
        out = self.run_prepare(cli=[["linkedin-search", str(good)], ["freehire-search", str(bad)]])
        self.assertEqual(out["prepared"], 1)
        self.assertEqual(len(out["unreadable_files"]), 1)


class ByFitTests(unittest.TestCase):
    def test_by_fit_orders_target_level_before_above_level_then_by_fit(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "seen_jobs.json"
            seen = {
                "a": {"title": "A", "company": "x", "url": "https://t/a", "status": "new", "fit": "low", "posted_date": "2026-10-30"},
                "b": {"title": "B", "company": "x", "url": "https://t/b", "status": "new", "fit": "high", "posted_date": "2026-10-01", "above_target_level": True},
                "c": {"title": "C", "company": "x", "url": "https://t/c", "status": "new", "fit": "high", "posted_date": "2026-10-29"},
                "d": {"title": "D", "company": "x", "url": "https://t/d", "status": "new", "fit": "medium", "posted_date": "2026-10-31"},
            }
            state.write_text(json.dumps({"seen": seen}), encoding="utf-8")

            def keys(*extra):
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "tools" / "rank_state.py"), "candidates", "--state", str(state),
                     "--tracker", str(Path(tmp) / "none.csv"), *extra],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                rows = json.loads(proc.stdout)["selected"]
                self.assertTrue(all("_fit" not in row for row in rows))
                return [row["key"] for row in rows]

            self.assertEqual(keys(), ["a", "b", "c", "d"])
            self.assertEqual(keys("--by-fit"), ["c", "d", "a", "b"])
            self.assertEqual(keys("--by-fit", "--limit", "2"), ["c", "d"])


if __name__ == "__main__":
    unittest.main()


class LevelRuleTests(unittest.TestCase):
    def test_experience_and_senior_titles_are_above_target_level(self):
        for hit in (
            job("Junior Finance Manager", snippet="Requires 5 years of experience"),
            job("Junior Controller", snippet="2+ years of experience in controlling"),
            job("Vice President Investment Banking"),
            job("Stellvertretender Geldwäschebeauftragter (w/m/d)"),
            job("Analyst", snippet="Mindestens 2 Jahre Berufserfahrung"),
        ):
            with self.subTest(title=hit["title"]):
                self.assertTrue(quick_fit.is_above_target_level(hit))

    def test_entry_roles_and_ranges_stay_on_target(self):
        for hit in (
            job("Junior Controller", snippet="0-2 years of experience"),
            job("Praktikant Finance", snippet="up to 2 years of experience"),
            job("Trainee Controlling", snippet="3 years of experience welcome"),
            job("Assistant to the Managing Director"),
            job("Leadership Development Graduate Programme"),
        ):
            with self.subTest(title=hit["title"]):
                self.assertFalse(quick_fit.is_above_target_level(hit))
