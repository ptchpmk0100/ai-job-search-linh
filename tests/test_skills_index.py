import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "tools" / "skills_index.py"


def load_module():
    spec = importlib.util.spec_from_file_location("skills_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ParseFrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()

    def parse(self, body):
        return self.mod.parse_frontmatter("---\n" + body + "\n---\n\n# Body\n")

    def test_literal_block_is_flattened(self):
        fm = self.parse("name: a\ndescription: |\n  First line.\n  Second line.\nlicense: MIT")
        self.assertEqual(fm["description"], "First line. Second line.")
        self.assertEqual(fm["license"], "MIT")

    def test_folded_block_is_flattened(self):
        fm = self.parse("name: a\ndescription: >\n  Folded text\n  continues here.\n")
        self.assertEqual(fm["description"], "Folded text continues here.")

    def test_quoted_value(self):
        fm = self.parse('name: a\ndescription: "Quoted: with colon."')
        self.assertEqual(fm["description"], "Quoted: with colon.")

    def test_trailing_comment_is_dropped_from_plain_scalar(self):
        fm = self.parse("name: a\nenabled: false  # Danish demo portal - opt-in")
        self.assertEqual(fm["enabled"], "false")

    def test_lists_and_nested_maps_are_ignored(self):
        fm = self.parse("name: a\nallowed-tools:\n  - Read\n  - Bash(ls)\nhooks:\n  PreToolUse:\n    - x: y\ndescription: d")
        self.assertNotIn("allowed-tools", fm)
        self.assertNotIn("hooks", fm)
        self.assertEqual(fm["description"], "d")

    def test_no_frontmatter(self):
        self.assertEqual(self.mod.parse_frontmatter("# just a heading\n"), {})


class IndexRepoFixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        (self.root / "tools").mkdir()
        shutil.copy(SCRIPT, self.root / "tools" / "skills_index.py")
        self.write(".claude/commands/setup.md", "# /setup - Profile Onboarding\n\nBody.\n")
        self.write(
            ".claude/skills/alpha/SKILL.md",
            "---\nname: alpha\ndescription: |\n  Does alpha things. Triggers on: alpha, first.\n---\n# alpha\n",
        )
        self.write(
            ".agents/skills/off-portal/SKILL.md",
            "---\nname: off-portal\nenabled: false  # opt-in\ndescription: >\n  A disabled portal.\n---\n",
        )

    def write(self, rel, text, base=None):
        path = (base or self.root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_tool(self, *args, stdin=None):
        env = dict(os.environ, HOME=str(self.home))
        return subprocess.run(
            [sys.executable, str(self.root / "tools" / "skills_index.py"), *args],
            capture_output=True, text=True, input=stdin, env=env, cwd=self.root,
        )

    def index(self):
        return (self.root / "SKILLS_INDEX.md").read_text(encoding="utf-8")


class GenerateTests(IndexRepoFixture):
    def test_lists_commands_skills_and_portals(self):
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.index()
        self.assertIn("| `/setup` | Profile Onboarding |", text)
        self.assertIn("| `alpha` | Does alpha things. | alpha, first. |", text)
        self.assertIn("| `off-portal` | disabled |", text)

    def test_second_run_changes_nothing(self):
        self.run_tool()
        before = self.index()
        result = self.run_tool()
        self.assertIn("unchanged", result.stdout)
        self.assertEqual(before, self.index())

    def test_check_passes_after_write_and_fails_after_a_new_skill(self):
        self.run_tool()
        self.assertEqual(self.run_tool("--check").returncode, 0)
        self.write(".claude/skills/beta/SKILL.md", "---\nname: beta\ndescription: Beta skill.\n---\n")
        stale = self.run_tool("--check")
        self.assertEqual(stale.returncode, 1)
        self.assertIn("out of date", stale.stdout)
        self.run_tool()
        self.assertEqual(self.run_tool("--check").returncode, 0)

    def test_check_fails_when_index_is_missing(self):
        self.assertEqual(self.run_tool("--check").returncode, 1)

    def test_folder_name_mismatch_is_noted(self):
        self.write(".claude/skills/job-scraper/SKILL.md", "---\nname: scrape\ndescription: Scrapes.\n---\n")
        self.run_tool()
        self.assertIn("`scrape`: lives in the folder `job-scraper`.", self.index())

    def test_missing_description_is_noted(self):
        self.write(".claude/skills/bare/SKILL.md", "---\nname: bare\n---\n")
        self.run_tool()
        self.assertIn("`bare`: no description", self.index())

    def test_user_skills_are_excluded_by_default_and_ignored_by_check(self):
        self.write(".claude/skills/mine/SKILL.md", "---\nname: mine\ndescription: A personal skill.\n---\n", base=self.home)
        self.run_tool()
        self.assertNotIn("`mine`", self.index())
        self.assertEqual(self.run_tool("--check").returncode, 0)
        shutil.rmtree(self.home / ".claude")  # user skills changed: check must still pass
        self.assertEqual(self.run_tool("--check").returncode, 0)

    def test_include_user_flag_adds_the_machine_specific_block(self):
        self.write(".claude/skills/mine/SKILL.md", "---\nname: mine\ndescription: Personal.\n---\n", base=self.home)
        self.run_tool("--include-user")
        self.assertIn("| `mine` | Personal. |", self.index())

    def test_help_prints_usage_without_writing_an_index(self):
        result = self.run_tool("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", result.stdout.lower())
        self.assertIn("--include-user", result.stdout)
        self.assertFalse((self.root / "SKILLS_INDEX.md").exists())


class HookTests(IndexRepoFixture):
    def payload(self, path, tool="Write"):
        return json.dumps({"tool_name": tool, "tool_input": {"file_path": str(path)}})

    def test_hook_refreshes_when_a_skill_file_is_written(self):
        self.run_tool()
        new = self.write(".claude/skills/gamma/SKILL.md", "---\nname: gamma\ndescription: Gamma skill.\n---\n")
        result = self.run_tool("--hook", stdin=self.payload(new))
        self.assertEqual(result.returncode, 0)
        self.assertIn("`gamma`", self.index())

    def test_hook_refreshes_for_a_command_file(self):
        self.run_tool()
        new = self.write(".claude/commands/fresh.md", "# /fresh - Brand new command\n")
        self.run_tool("--hook", stdin=self.payload(new, "Edit"))
        self.assertIn("`/fresh`", self.index())

    def test_hook_never_adds_a_user_level_skill_by_default(self):
        self.run_tool()
        new = self.write(".claude/skills/solo/SKILL.md", "---\nname: solo\ndescription: Solo.\n---\n", base=self.home)
        self.run_tool("--hook", stdin=self.payload(new))
        self.assertNotIn("`solo`", self.index())

    def test_hook_can_include_user_skills_only_with_explicit_opt_in(self):
        self.run_tool()
        new = self.write(".claude/skills/solo/SKILL.md", "---\nname: solo\ndescription: Solo.\n---\n", base=self.home)
        self.run_tool("--hook", "--include-user", stdin=self.payload(new))
        self.assertIn("`solo`", self.index())

    def test_hook_ignores_unrelated_files(self):
        self.run_tool()
        self.write(".claude/skills/delta/SKILL.md", "---\nname: delta\ndescription: Delta.\n---\n")
        other = self.write("notes/readme.md", "# hello\n")
        self.run_tool("--hook", stdin=self.payload(other))
        self.assertNotIn("`delta`", self.index())  # not refreshed: the written file was not a skill file

    def test_hook_ignores_files_deeper_than_a_skill_file(self):
        self.run_tool()
        self.write(".claude/skills/eps/SKILL.md", "---\nname: eps\ndescription: Eps.\n---\n")
        deep = self.write(".claude/skills/eps/references/SKILL.md", "x")
        self.run_tool("--hook", stdin=self.payload(deep))
        self.assertNotIn("`eps`", self.index())

    def test_hook_never_fails_on_bad_input(self):
        for bad in ("", "not json", "[]", json.dumps({"tool_input": None})):
            with self.subTest(stdin=bad):
                self.assertEqual(self.run_tool("--hook", stdin=bad).returncode, 0)


class RealRepoTests(unittest.TestCase):
    def test_committed_index_is_up_to_date(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True)
        self.assertEqual(
            result.returncode, 0,
            "SKILLS_INDEX.md is stale. Run: python3 tools/skills_index.py\n" + result.stdout,
        )


if __name__ == "__main__":
    unittest.main()
