"""The account-free /daily run only allows commands that match its explicit allow-list."""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = (REPO / "ops" / "daily-run.sh").read_text(encoding="utf-8")
DAILY = (REPO / ".claude" / "commands" / "daily.md").read_text(encoding="utf-8")
RANK = (REPO / ".claude" / "commands" / "daily-rank.md").read_text(encoding="utf-8")
SCORER = (REPO / ".claude" / "agents" / "posting-scorer.md").read_text(encoding="utf-8")

ALLOWED_TOOLS = set(re.findall(r'"Bash\(python3 (tools/\w+\.py):\*\)"', SCRIPT))


class AllowList(unittest.TestCase):
    def test_every_python_tool_the_daily_specs_run_is_allowed(self):
        """A line-leading `python3 tools/X.py` in a /daily spec (or an inline one in the scorer) must be on the list."""
        used = set()
        for text in (DAILY, RANK):
            used |= set(re.findall(r"python3 (tools/\w+\.py)", text))
        used |= set(re.findall(r"`python3 (tools/\w+\.py)", SCORER))
        self.assertEqual(sorted(used - ALLOWED_TOOLS), [], "a spec runs a tool the headless allow-list would deny")

    def test_new_tools_are_on_the_list(self):
        for tool in (
            "tools/posting_fetch.py",
            "tools/posting_guard.py",
            "tools/fetch_page.py",
            "tools/portal_prefetch.py",
            "tools/watchlist.py",
        ):
            self.assertIn(tool, ALLOWED_TOOLS)
        self.assertNotIn("tools/gmail_alerts.py", ALLOWED_TOOLS)


class ScorerUsesBareCommands(unittest.TestCase):
    def test_daily_rank_and_scorer_name_the_one_call_fetch_and_gate(self):
        for name, text in (("daily-rank.md", RANK), ("posting-scorer.md", SCORER)):
            with self.subTest(spec=name):
                self.assertIn("tools/posting_fetch.py", text)
                self.assertIn("--dir /tmp/job-daily-linh-<date>", text)

    def test_daily_rank_forbids_the_compound_forms_that_were_denied(self):
        self.assertRegex(RANK, r"Bare commands only")
        for form in ("pipe", "cd", "$SCRATCHPAD"):
            self.assertIn(form, RANK)

    def test_webfetch_text_is_never_scored_ungated(self):
        for text in (RANK, SCORER):
            self.assertIn("gate unavailable", text)

    def test_search_text_is_never_scoring_input(self):
        rule = ("Web-search snippets or search-tool page text are never scoring input. "
                "If `posting_fetch.py` fails and no employer-own page is fetched by a repo tool, "
                "the posting stays `unreachable`.")
        for name, text in (("daily-rank.md", RANK), ("posting-scorer.md", SCORER)):
            with self.subTest(spec=name):
                self.assertIn(rule, text)

    def test_daily_web_search_hits_are_fetch_checked_before_prepare(self):
        step2 = DAILY.split("## Step 2:", 1)[1].split("## Step 2b:", 1)[0]
        self.assertIn("run `posting_fetch.py` before keeping a web-search hit", step2)
        self.assertIn("record it as `unchecked`", step2)
        self.assertIn("do not pass it to `scrape_state.py prepare`", step2)


class AccountBackedSourcesStayDisabled(unittest.TestCase):
    def test_daily_step1_skips_account_sources_without_helpers(self):
        step1 = DAILY.split("## Step 1")[1].split("## Step 2")[0]
        self.assertIn("Skipped: email, calendar, Drive and signed-in browser", step1)
        self.assertIn("Notion is a Step 6 destination", step1)
        self.assertNotIn("gmail_alerts.py", step1)
        self.assertIn("Do not call Gmail helpers", step1)
        self.assertIn("Never write a mail file yourself", step1)


if __name__ == "__main__":
    unittest.main()
