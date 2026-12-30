"""The /daily scorer rubric is a verbatim subset of the two source files, and a source rewrite cannot silently drop a gate."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_rubric  # noqa: E402


class RubricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rubric = build_rubric.build()
        cls.evaluation = build_rubric.EVALUATION.read_text(encoding="utf-8")

    def test_gates_and_scoring_sections_are_verbatim(self):
        for keep in ("## Work-rights Gate", "## Language Gate", "## Eligibility Gate"):
            body = build_rubric.extract(self.evaluation, (keep,))
            self.assertIn(body.strip(), self.rubric, f"{keep} must appear unchanged")
        self.assertIn("## Weighting", self.rubric)
        self.assertIn("## Thresholds", self.rubric)

    def test_triage_leaves_out_what_it_never_uses(self):
        self.assertNotIn("## Output Format", self.rubric)
        self.assertNotIn("## Company Research Cache", self.rubric)
        self.assertNotIn("### 6. Salary Benchmark", self.rubric)
        self.assertNotIn("## References", self.rubric)

    def test_profile_part_keeps_the_honesty_sections(self):
        self.assertIn("Currently learning / planned (never write as done)", self.rubric)
        self.assertIn("## Technical Skills", self.rubric)

    def test_a_renamed_heading_fails_the_build(self):
        broken = self.evaluation.replace("## Work-rights Gate", "## Work Rights")
        with self.assertRaises(SystemExit):
            build_rubric.extract(broken, build_rubric.EVALUATION_KEEP, build_rubric.EVALUATION_DROP)


if __name__ == "__main__":
    unittest.main()
