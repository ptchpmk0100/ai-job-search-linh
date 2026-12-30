"""posting_fetch.py fetches one posting and runs the integrity gate in a single bare command (headless /daily)."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import posting_fetch  # noqa: E402

BODY = "Praktikum Robotik. " * 30  # well over MIN_CHARS


def done(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr=stderr)


def run_main(argv, fake_run):
    out = io.StringIO()
    with mock.patch.object(posting_fetch, "run", side_effect=fake_run), contextlib.redirect_stdout(out):
        code = posting_fetch.main(argv)
    return code, out.getvalue()


class PortalRouting(unittest.TestCase):
    def test_only_the_two_portal_hosts_use_a_cli(self):
        self.assertEqual(posting_fetch.portal_for("de.linkedin.com")[0], "linkedin-cli")
        self.assertEqual(posting_fetch.portal_for("freehire.me")[0], "freehire-cli")
        self.assertIsNone(posting_fetch.portal_for("notlinkedin.com"))
        self.assertIsNone(posting_fetch.portal_for("example.com"))


class Arguments(unittest.TestCase):
    def test_usage_errors_exit_2_and_fetch_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for argv in (
                ["ftp://x.y/z", "--dir", tmp, "--n", "1"],
                ["https://example.com", "--dir", tmp, "--n", "../x"],
                ["https://example.com", "--dir", str(ROOT), "--n", "1"],
                ["https://example.com", "--dir", str(ROOT / "tools"), "--n", "1"],
                ["https://example.com", "--dir", tmp + "/missing", "--n", "1"],
            ):
                with self.subTest(argv=argv):
                    code, _ = run_main(argv, lambda argv_: self.fail("must not fetch"))
                    self.assertEqual(code, 2)


class FetchPageRoute(unittest.TestCase):
    def fake(self, tmp, status=200, html=BODY, guard_ok=True):
        calls = []

        def fake_run(argv):
            calls.append(argv)
            script = Path(argv[1]).name
            if script == "fetch_page.py":
                Path(argv[argv.index("--out") + 1]).write_text(html, encoding="utf-8")
                return done(f"ALLOWED\nHTTP {status} size={len(html)} saved=x")
            if script == "posting_guard.py":
                if not guard_ok:
                    return done("", 2, "boom")
                Path(argv[argv.index("--out") + 1]).write_text(html, encoding="utf-8")
                return done("posting_guard: clean\n--- findings ---\n{}\nsaved=x")
            raise AssertionError(argv)

        return fake_run, calls

    def test_success_runs_fetch_then_gate_in_html_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_run, calls = self.fake(tmp)
            code, out = run_main(["https://example.com/job/1", "--dir", tmp, "--n", "3"], fake_run)
            result = json.loads(out)
            self.assertEqual(code, 0)
            self.assertTrue(result["ok"])
            self.assertEqual((result["route"], result["http"], result["guard"]), ("fetch_page", 200, "posting_guard: clean"))
            self.assertEqual(result["text"], str(Path(tmp).resolve() / "post-3.txt"))
            self.assertEqual([Path(c[1]).name for c in calls], ["fetch_page.py", "posting_guard.py"])
            self.assertIn("--html", calls[1])
            self.assertTrue(Path(result["text"]).is_file())

    def test_http_error_stops_before_the_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_run, calls = self.fake(tmp, status=404)
            _, out = run_main(["https://example.com/gone", "--dir", tmp, "--n", "1"], fake_run)
            result = json.loads(out)
            self.assertEqual((result["ok"], result["http"], result["error"]), (False, 404, "HTTP 404"))
            self.assertEqual(len(calls), 1)

    def test_robots_refusal_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, out = run_main(["https://example.com/x", "--dir", tmp, "--n", "1"],
                              lambda argv: done("REFUSED by robots.txt", 1))
            result = json.loads(out)
            self.assertFalse(result["ok"])
            self.assertIn("robots", result["error"])

    def test_a_page_shell_is_not_ok_but_keeps_the_gate_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_run, _ = self.fake(tmp, html="Enable JavaScript")
            _, out = run_main(["https://example.com/spa", "--dir", tmp, "--n", "1"], fake_run)
            result = json.loads(out)
            self.assertFalse(result["ok"])
            self.assertEqual(result["guard"], "posting_guard: clean")
            self.assertIn("page shell", result["error"])

    def test_a_gate_that_did_not_run_leaves_nothing_to_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_run, _ = self.fake(tmp, guard_ok=False)
            _, out = run_main(["https://example.com/job/1", "--dir", tmp, "--n", "1"], fake_run)
            result = json.loads(out)
            self.assertFalse(result["ok"])
            self.assertIn("integrity gate did not run", result["error"])
            self.assertNotIn("text", result)


class PortalRoute(unittest.TestCase):
    def test_linkedin_uses_the_cli_detail_and_gates_in_text_mode(self):
        calls = []

        def fake_run(argv):
            calls.append(argv)
            if argv[1] == "run":
                return done(BODY)
            Path(argv[argv.index("--out") + 1]).write_text(BODY, encoding="utf-8")
            return done("posting_guard: clean\n--- findings ---\n{}")

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(posting_fetch.shutil, "which", return_value="/usr/bin/bun"):
            _, out = run_main(["https://de.linkedin.com/jobs/view/123", "--dir", tmp, "--n", "2"], fake_run)
            result = json.loads(out)
        self.assertEqual((result["ok"], result["route"]), (True, "linkedin-cli"))
        self.assertEqual(calls[0][1:4], ["run", ".agents/skills/linkedin-search/cli/src/cli.ts", "detail"])
        self.assertIn("--text", calls[1])

    def test_missing_bun_is_a_clean_failure(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(posting_fetch.shutil, "which", return_value=None):
            _, out = run_main(["https://de.linkedin.com/jobs/view/123", "--dir", tmp, "--n", "1"],
                              lambda argv: self.fail("must not run"))
        self.assertEqual(json.loads(out), {"ok": False, "route": "linkedin-cli", "error": "bun not found"})


if __name__ == "__main__":
    unittest.main()
