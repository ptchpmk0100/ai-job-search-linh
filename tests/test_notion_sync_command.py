"""Guards for Linh's fixed /notion-sync binding and schema."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

try:
    import yaml  # noqa: F401
    _HAVE_YAML = True
except ImportError:
    _HAVE_YAML = False

REPO = Path(__file__).resolve().parent.parent
COMMAND = REPO / ".claude" / "commands" / "notion-sync.md"
DAILY = REPO / ".claude" / "commands" / "daily.md"
SETTINGS = REPO / ".claude" / "settings.json"
GITIGNORE = REPO / ".gitignore"


class NotionSyncCommandSpec(unittest.TestCase):
    def test_command_file_exists_with_lint_compliant_header(self):
        self.assertTrue(COMMAND.is_file())
        self.assertTrue(COMMAND.read_text(encoding="utf-8").splitlines()[0].startswith("# /notion-sync"))

    def test_personal_state_files_are_gitignored(self):
        text = GITIGNORE.read_text(encoding="utf-8")
        self.assertIn("job_scraper/notion_sync.json", text)
        self.assertIn("job_scraper/daily_digest.json", text)

    def test_commands_pin_only_linhs_ids_and_forbid_search(self):
        sync = COMMAND.read_text(encoding="utf-8")
        daily = DAILY.read_text(encoding="utf-8")
        self.assertIn("collection://42621c37-4363-8117-b9a2-000b572c96f6", sync)
        self.assertIn("42621c37-4363-814b-81f4-f2613c1e8f24", sync)
        self.assertIn("collection://42621c37-4363-8142-9286-000b4c7834ec", daily)
        self.assertIn("42621c37-4363-81e3-834b-f72be60d615e", daily)
        for text in (sync, daily):
            self.assertIn("never search, read or write any other Notion page", text)
            self.assertIn("stop if an ID is missing", text)

    def test_existing_pipeline_schema_is_exact(self):
        text = COMMAND.read_text(encoding="utf-8")
        properties = (
            "Position (title)", "Status", "Priority", "Type", "Applied On",
            "Company (select)", "Deadline", "Main Keywords", "Location",
            "Contact", "Last Update", "Next Action", "Next Action Date",
            "JD Link", "Notes",
        )
        for prop in properties:
            self.assertIn(f"| {prop} |", text)
        self.assertIn("never create a property or select option", text)

    def test_status_and_type_options_match_existing_database(self):
        text = COMMAND.read_text(encoding="utf-8")
        for value in (
            "Interested", "Preparing", "Applied", "Interview", "Offer",
            "Ongoing", "Rejected", "Declined", "Withdrawn",
            "Full-time", "Trainee / Graduate", "Voluntary Internship",
        ):
            self.assertIn(value, text)

    def test_privacy_and_expired_update_only_rules_remain(self):
        text = COMMAND.read_text(encoding="utf-8")
        self.assertIn("never upload, attach, or embed", text)
        self.assertIn("entries with status `expired` join the sync set regardless of score as update-only candidates", text)
        self.assertIn("if the job is an expired-only entry, skip it - do not create a page", text)

    def test_only_notion_was_removed_from_settings_deny(self):
        deny = json.loads(SETTINGS.read_text(encoding="utf-8"))["permissions"]["deny"]
        self.assertFalse(any("Notion" in entry or "mcp__notion__" in entry for entry in deny))
        for service in ("Gmail", "Google_Calendar", "Google_Drive"):
            self.assertTrue(any(service in entry for entry in deny))

    def test_daily_sources_are_closed_enumeration(self):
        text = DAILY.read_text(encoding="utf-8")
        self.assertIn("exactly `linkedin-search`, `web-search`, and `watchlist`", text)

    @unittest.skipUnless(_HAVE_YAML, "PyYAML not installed")
    def test_lint_skills_passes(self):
        result = subprocess.run(
            [sys.executable, str(REPO / "tools" / "lint_skills.py")],
            cwd=REPO,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
