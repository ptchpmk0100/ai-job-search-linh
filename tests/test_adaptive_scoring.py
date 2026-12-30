"""Between 10 and 20 postings are scored: every `high` title up to 20, filled with the next labels to 10.

Above-target-level postings are never scored (CLAUDE.md, Search focus); they are counted so the digest can list them.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rank_state import RankStateCase, entry  # noqa: E402

TODAY = "2026-12-08"


def job(title, fit, first_seen=TODAY, **over):
    return entry(title=title, fit=fit, first_seen=first_seen, posted_date=first_seen, **over)


class Adaptive(RankStateCase):
    def pick(self):
        return self.run_tool("candidates", "--adaptive", "10", "20", "--tracker", str(self.tmp / "none.csv"), today=TODAY)

    def titles(self, out):
        return [row["title"] for row in out["selected"]]

    def test_every_high_title_is_scored_up_to_20_and_nothing_else_is_added(self):
        seen = {f"h{i}": job(f"Investment Analyst Intern {i}", "high") for i in range(23)}
        seen["m"] = job("Praktikum Controlling", "medium")
        self.write_state(seen)
        out = self.pick()
        self.assertEqual(len(out["selected"]), 20)
        self.assertNotIn("Praktikum Controlling", self.titles(out))
        self.assertEqual(out["deferred"], 4)

    def test_a_short_day_is_filled_to_10_with_medium_before_low(self):
        seen = {f"h{i}": job(f"Investment Analyst Intern {i}", "high") for i in range(3)}
        seen.update({f"m{i}": job(f"Praktikum Controlling {i}", "medium") for i in range(5)})
        seen.update({f"l{i}": job(f"Praktikum Marketing {i}", "low") for i in range(6)})
        self.write_state(seen)
        titles = self.titles(self.pick())
        self.assertEqual(len(titles), 10)
        self.assertEqual(sum("Controlling" in t for t in titles), 5)
        self.assertEqual(sum("Marketing" in t for t in titles), 2)

    def test_above_target_level_postings_are_counted_and_never_scored(self):
        self.write_state({
            "a": job("Senior Investment Manager", "high"),
            "b": job("Head of Asset Management", "high"),
            "c": job("Junior Investment Analyst", "high"),
        })
        out = self.pick()
        self.assertEqual(self.titles(out), ["Junior Investment Analyst"])
        self.assertEqual(out["above_level_not_scored"], 2)

    def test_todays_finds_come_before_older_ones_within_a_label(self):
        self.write_state({
            "old": job("Investment Analyst Intern old", "high", first_seen="2026-11-28"),
            "new": job("Investment Analyst Intern new", "high"),
        })
        self.assertEqual(self.titles(self.pick())[0], "Investment Analyst Intern new")

    def test_an_old_posting_is_not_dropped_for_its_age(self):
        self.write_state({"aged": job("Investment Analyst Intern", "high", first_seen="2026-09-01")})
        self.assertEqual(self.titles(self.pick()), ["Investment Analyst Intern"])

    def test_the_selection_can_be_saved(self):
        self.write_state({"h": job("Investment Analyst Intern", "high")})
        saved = self.tmp / "candidates.json"
        self.run_tool("candidates", "--adaptive", "10", "20", "--save", str(saved),
                      "--tracker", str(self.tmp / "none.csv"), today=TODAY)
        self.assertIn("Investment Analyst Intern", saved.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
