"""Tests for tools/dup_check.py - the duplicate-application checker.

The rule: one job position is applied for once. The tracker
is the record; the checker reports every row that looks like the posting and
the pipeline stage that row is in. These pin the match layers, the cases that
must NOT match (a different role at the same company), the CLI exit codes that
/apply's Step 0b stops on, and where the check is wired into the commands.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "dup_check.py"
sys.path.insert(0, str(REPO / "tools"))

import dup_check  # noqa: E402

HEADER = "date,company,sector,role,role_type,channel,status,contact_person,fit_rating,notes,cv_file,cover_letter_file,source,deadline"


def tracker_text(*rows):
    """rows: (company, role, status, source) tuples."""
    import csv
    import io

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    out.write(HEADER + "\n")
    for company, role, status, source in rows:
        writer.writerow(["2026-11-03", company, "", role, "", "portal", status, "", "", "", "cv/x.tex", "", source, ""])
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def tracker(self, *rows):
        path = self.dir / "tracker.csv"
        path.write_text(tracker_text(*rows), encoding="utf-8")
        return path

    def check(self, company, role, url="", rows=()):
        return dup_check.check(company, role, url, tracker=self.tracker(*rows))

    def verdict(self, *args, **kw):
        return dup_check.verdict_of(self.check(*args, **kw))

    def cli(self, *args, rows=None):
        path = self.tracker(*rows) if rows is not None else self.dir / "missing.csv"
        proc = subprocess.run([sys.executable, str(TOOL), "--tracker", str(path), *args],
                              capture_output=True, text=True, encoding="utf-8")
        return proc.returncode, proc.stdout, proc.stderr


class MatchLayers(Base):
    def test_exact_company_and_role(self):
        found = self.check("Acme", "Robotics Intern", rows=[("Acme", "Robotics Intern", "applied", "")])
        self.assertEqual([m.match_type for m in found], ["exact"])
        self.assertEqual(dup_check.verdict_of(found), "strong")

    def test_legal_suffix_gender_marker_and_umlaut_do_not_hide_a_repeat(self):
        rows = [("Example Mobility AG", "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027", "applied", "")]
        self.assertEqual(self.verdict("Example Mobility", "Praktikum im Bereich Machine Learning und Robotik ab Februar 2027 (m/w/d)", rows=rows), "strong")
        self.assertEqual(self.verdict("ACME Systems GmbH", "Werkstudent Fertigungsautomatisierung (m/f/d)",
                                      rows=[("ACME Systems", "Werkstudent Fertigungsautomatisierung", "drafted", "")]), "strong")
        self.assertEqual(self.verdict("Example Components", "Besäumen von PUR Bauteilen Praktikum",
                                      rows=[("Example Components", "Praktikum Besaeumen von PUR Bauteilen", "applied", "")]), "strong")

    def test_location_suffix_is_the_same_job(self):
        rows = [("Example Automation", "Data Operator Intern (Teleops)(human)", "applied", "")]
        self.assertEqual(self.verdict("Example Automation", "Data Operator Intern (Teleops)(human) - Aachen", rows=rows), "strong")

    def test_different_role_at_the_same_company_is_not_a_duplicate(self):
        rows = [("Example Imaging GmbH", "Working Student - Software Engineering in Robotics", "applied", "")]
        self.assertEqual(self.verdict("Example Imaging", "Working Student - Machine Learning in Robotics", rows=rows), "none")
        rows = [("Example Components AG", "Studentisches Praktikum / Abschlussarbeit - Automatisiertes Besaeumen von PUR Bauteilen", "applied", "")]
        self.assertEqual(self.verdict("Example Components AG", "Studentisches Praktikum / Abschlussarbeit - Humanoide Robotik", rows=rows), "none")

    def test_same_short_title_at_another_company_is_not_a_duplicate(self):
        rows = [("Acme", "Werkstudent Softwareentwicklung", "applied", "")]
        self.assertEqual(self.verdict("Other GmbH", "Werkstudent Softwareentwicklung", rows=rows), "none")

    def test_company_name_that_contains_the_other_needs_the_same_title(self):
        rows = [("Example Mobility AG", "Praktikum im Bereich Machine Learning und Robotik", "applied", "")]
        self.assertEqual(self.verdict("Example Mobility North America", "Praktikum im Bereich Machine Learning und Robotik", rows=rows), "strong")
        self.assertEqual(self.verdict("Example Mobility North America", "Praktikum Finance Controlling", rows=rows), "none")

    def test_identical_long_title_under_a_different_company_name_is_only_possible(self):
        title = "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027"
        found = self.check("Own Retail", title, rows=[("Example Mobility AG", title, "applied", "")])
        self.assertEqual(dup_check.verdict_of(found), "possible")

    def test_differing_requisition_numbers_cap_the_verdict_at_possible(self):
        rows = [("Example University Lab", "Thesis topic (ID 2606): Gaze Behaviour in Triadic Interaction", "applied", "")]
        self.assertEqual(self.verdict("Example University Lab", "Thesis topic (ID 2607): Gaze Behaviour in Triadic Interaction", rows=rows), "possible")
        self.assertEqual(self.verdict("Example University Lab", "Thesis topic (ID 2606): Gaze Behaviour in Triadic Interaction", rows=rows), "strong")


class Urls(Base):
    ROW = ("Example Consulting", "Robotics Intern", "applied", "https://www.linkedin.com/jobs/view/4474866258")

    def test_same_url_with_tracking_noise_matches_even_when_the_title_changed(self):
        found = self.check("Example Consulting", "Something Else Entirely", "https://de.linkedin.com/jobs/view/4474866258/?trk=abc&utm_source=x", rows=[self.ROW])
        self.assertEqual([m.match_type for m in found], ["url"])

    def test_same_job_id_in_a_different_slug_matches(self):
        row = ("Acme", "Robotics Intern", "applied", "https://www.linkedin.com/jobs/view/robotics-intern-at-acme-4474866258")
        self.assertEqual(self.verdict("Acme", "Zzz", "https://www.linkedin.com/jobs/view/4474866258", rows=[row]), "strong")

    def test_uuid_and_query_id_match(self):
        row = ("Example Automation", "Intern", "applied", "https://jobs.example.com/offer/x/86f02cac-fdc3-49a3-9859-ca7f98a7bb63?s=1")
        self.assertEqual(self.verdict("Example Automation", "Other", "https://jobs.example.com/offer/y/86f02cac-fdc3-49a3-9859-ca7f98a7bb63", rows=[row]), "strong")
        row = ("Example Mobility", "Intern", "applied", "https://careers.example.org/index.php?ac=jobad&id=426477")
        self.assertEqual(self.verdict("Example Mobility", "Other", "https://careers.example.org/index.php?id=426477&ac=jobad&utm=1", rows=[row]), "strong")

    def test_different_job_id_on_the_same_site_does_not_match(self):
        self.assertEqual(self.verdict("Zeta", "Different Job", "https://www.linkedin.com/jobs/view/999999999", rows=[self.ROW]), "none")

    def test_a_url_shared_by_two_rows_is_a_listing_page_and_is_ignored(self):
        listing = "https://research.example.edu/research/research-projects/"
        rows = [("Example University Lab", "Project A about endoscopes", "applied", listing),
                ("Example University Lab", "Project B about reconstruction", "applied", listing)]
        self.assertEqual(self.verdict("Someone", "Project C", listing, rows=rows), "none")


class StageReport(Base):
    def test_the_stage_of_each_status_is_reported(self):
        for status, words in (("drafted", "not submitted"), ("applied", "submitted"), ("interview", "Interview"),
                              ("rejected", "rejected"), ("no response", "no response")):
            found = self.check("Acme", "Robotics Intern", rows=[("Acme", "Robotics Intern", status, "")])
            self.assertIn(words, found[0].to_dict()["stage"])

    def test_files_on_disk_are_reported(self):
        d = self.check("Acme", "Robotics Intern", rows=[("Acme", "Robotics Intern", "applied", "")])[0].to_dict()
        self.assertEqual(d["files"]["cv_file"]["path"], "cv/x.tex")
        self.assertFalse(d["files"]["cv_file"]["exists"])

    def test_missing_tracker_is_an_empty_tracker(self):
        self.assertEqual(dup_check.check("A", "B", tracker=self.dir / "nope.csv"), [])


class Cli(Base):
    ROWS = [("Acme", "Robotics Intern", "applied", "")]

    def test_exit_codes_none_possible_strong(self):
        code, out, _ = self.cli("--company", "Zed", "--role", "Chef", rows=self.ROWS)
        self.assertEqual(code, 0)
        self.assertIn("NO DUPLICATE", out)
        title = "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027"
        code, out, _ = self.cli("--company", "Own Retail", "--role", title, rows=[("Example Mobility", title, "applied", "")])
        self.assertEqual(code, 1)
        self.assertIn("POSSIBLE DUPLICATE", out)
        code, out, _ = self.cli("--company", "Acme", "--role", "Robotics Intern", rows=self.ROWS)
        self.assertEqual(code, 2)
        self.assertIn("STOP - ALREADY IN THE PIPELINE", out)
        self.assertIn("pipeline stage: Applied", out)

    def test_json_output_names_the_stage(self):
        code, out, _ = self.cli("--company", "Acme", "--role", "Robotics Intern", "--json", rows=self.ROWS)
        doc = json.loads(out)
        self.assertEqual((code, doc["verdict"], doc["matches"][0]["status"]), (2, "strong", "applied"))

    def test_unreadable_tracker_fails_closed(self):
        path = self.dir / "bad.csv"
        path.write_bytes(b"date,company,role,status\n2026,Caf\xe9,Intern,applied\n")
        proc = subprocess.run([sys.executable, str(TOOL), "--tracker", str(path), "--company", "A", "--role", "B"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 3)

    def test_audit_lists_rows_that_repeat_an_earlier_row_and_never_edits(self):
        path = self.tracker(("Acme", "Robotics Intern", "applied", ""), ("ACME GmbH", "Robotics Intern (m/f/d)", "drafted", ""),
                            ("Acme", "Controls Engineer", "applied", ""))
        before = path.read_bytes()
        proc = subprocess.run([sys.executable, str(TOOL), "--tracker", str(path), "--audit"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("1 pair(s) in 3 tracker rows", proc.stdout)
        self.assertEqual(path.read_bytes(), before)


class Pipeline(Base):
    """/scrape and /daily use the same check, so a renamed repeat is not queued again."""

    def jobs(self):
        title = "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027"
        return [
            {"title": title, "company": "Example Mobility", "url": "https://a.example/job/1"},          # renamed repeat
            {"title": title, "company": "Own Retail", "url": "https://a.example/job/2"},             # possible
            {"title": "Werkstudent Controlling", "company": "Zeta", "url": "https://a.example/job/3"},  # unrelated
        ]

    def test_select_drops_a_strong_match_and_flags_a_possible_one(self):
        import scrape_state

        title = "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027"
        rows = dup_check.load_rows(self.tracker(("Example Mobility AG", title, "applied", "")))
        selected, counts = scrape_state.select(self.jobs(), {}, set(), tracker_rows=rows)
        self.assertEqual(counts["already_applied"], 1)
        self.assertEqual(counts["possible_duplicate"], 1)
        self.assertEqual([j["company"] for j in selected], ["Own Retail", "Zeta"])
        self.assertEqual(selected[0]["possible_duplicate"]["status"], "applied")
        self.assertNotIn("possible_duplicate", selected[1])

    def test_digest_names_the_tracker_row_for_a_possible_duplicate(self):
        import digest_render

        entry = {"possible_duplicate": {"company": "Example Mobility AG", "role": "Praktikum ML", "status": "applied"}}
        mark = digest_render.dup_mark(entry)
        self.assertIn("possible duplicate of tracker row", mark)
        self.assertIn("Example Mobility AG", mark)
        self.assertIn("applied", mark)
        self.assertEqual(digest_render.dup_mark({}), "")

    def test_rank_candidates_skip_a_job_that_was_stored_before_the_tracker_row_existed(self):
        title = "Praktikum im Bereich Machine Learning und Robotik ab Januar 2027"
        state = self.dir / "seen.json"
        state.write_text(json.dumps({"seen": {
            "example-mobility_x": {"title": title, "company": "Example Mobility", "url": "https://a.example/job/1",
                                "status": "new", "fit": "high", "first_seen": "2026-11-24", "deadline": None},
            "zeta_y": {"title": "Werkstudent Controlling", "company": "Zeta", "url": "https://a.example/job/3",
                       "status": "new", "fit": "high", "first_seen": "2026-11-24", "deadline": None},
        }}), encoding="utf-8")
        tracker = self.tracker(("Example Mobility AG", title, "applied", ""))
        proc = subprocess.run([sys.executable, str(REPO / "tools" / "rank_state.py"), "candidates",
                               "--state", str(state), "--tracker", str(tracker), "--compact"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["excluded_by_tracker"], 1)
        self.assertEqual(doc["eligible"], 1)


class Wiring(unittest.TestCase):
    """The spec files must call the check where the gate is promised."""

    def section(self, path, heading):
        text = path.read_text(encoding="utf-8")
        start = text.index(heading)
        rest = text[start + len(heading):]
        import re
        end = re.search(r"^## ", rest, re.MULTILINE)
        return rest[: end.start()] if end else rest

    def test_apply_stops_on_a_strong_match_before_any_evaluation(self):
        apply_md = REPO / ".claude" / "commands" / "apply.md"
        text = apply_md.read_text(encoding="utf-8")
        self.assertLess(text.index("## Step 0b: Duplicate gate"), text.index("## Step 1: DRAFTER"))
        gate = self.section(apply_md, "## Step 0b: Duplicate gate")
        for needle in ("python3 tools/dup_check.py", "Exit 2", "stop here", "pipeline stage", "fail closed", "explicit reply"):
            self.assertIn(needle, gate)
        self.assertIn("Do not search Gmail", gate)

    def test_apply_rechecks_before_writing_and_audits_after(self):
        text = (REPO / ".claude" / "commands" / "apply.md").read_text(encoding="utf-8")
        record = text[text.index("### Step 6b: Record the Application"):]
        self.assertIn("1b. **Second duplicate check", record)
        self.assertIn("dup_check.py --audit", record)

    def test_outcome_checks_before_adding_a_row(self):
        text = (REPO / ".claude" / "commands" / "outcome.md").read_text(encoding="utf-8")
        step1 = text[text.index("## Step 1: Load State"):text.index("## Tracker status vocabulary")]
        self.assertIn("python3 tools/dup_check.py", step1)
        self.assertIn("do not add a second row", step1)


if __name__ == "__main__":
    unittest.main()
