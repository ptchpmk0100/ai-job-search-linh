"""The daily digest shows gate flags, never hides a failed source, and escapes untrusted text."""

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import digest_render  # noqa: E402
import digest_verify  # noqa: E402

TODAY = date(2026, 10, 30)


def ranked(title, score, **extra):
    entry = {
        "title": title, "company": "Acme", "location": "Munich", "url": "https://jobs.test/" + title.replace(" ", "-"),
        "status": "ranked", "rank_date": "2026-10-30", "rank_score": score, "rank_verdict": "Good Fit",
        "location_verdict": "PASS", "language_gate": "PASS", "first_seen": "2026-10-30",
        "deadline": None, "strengths": ["ROS 2 project"], "gaps": ["No C++ in a project"], "guard": "clean",
    }
    entry.update(extra)
    return entry


class DigestTests(unittest.TestCase):
    def test_empty_day_still_renders_and_reports_ok(self):
        body, props = digest_render.build({}, TODAY, {})
        self.assertIn("No scored postings today.", body)
        self.assertEqual(props["new_postings"], 0)
        self.assertEqual(props["name"], "2026-10-30 Fri")
        self.assertEqual(props["run_status"], "ok")

    def test_shortlist_orders_by_score_and_picks_the_top(self):
        entries = {"a": ranked("Low One", 50), "b": ranked("High One", 80)}
        body, props = digest_render.build(entries, TODAY, {})
        self.assertLess(body.index("High One"), body.index("Low One"))
        self.assertEqual(props["top_pick"], "High One - Acme (80)")
        self.assertEqual(props["strong_good"], 1)

    def test_target_level_ranks_before_higher_scoring_above_level_and_marker_is_visible(self):
        entries = {
            "target": ranked("Graduate Analyst", 60),
            "above": ranked("Finance Director", 95, above_target_level=True),
        }
        body, props = digest_render.build(entries, TODAY, {})
        self.assertLess(body.index("Graduate Analyst"), body.index("Finance Director"))
        self.assertIn("above target level", body)
        self.assertEqual(props["top_pick"], "Graduate Analyst - Acme (60)")

    def test_legacy_senior_entry_without_marker_is_still_ordered_as_above_level(self):
        entries = {"target": ranked("Graduate Analyst", 60), "legacy": ranked("Senior Analyst", 95)}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertLess(body.index("Graduate Analyst"), body.index("Senior Analyst"))

    def test_gate_flags_are_visible_and_never_hide_postings(self):
        entries = {
            "w": ranked("Werkstudent Role", 70, gaps=["Work-rights FLAG: 25 h/week exceeds the 20 h limit"]),
            "l": ranked("German Role", 65, language_gate="FLAG", language_note="fluent German required, declared A2"),
            "x": ranked("French Role", 90, language_gate="FAIL", language_note="requires French"),
        }
        body, props = digest_render.build(entries, TODAY, {})
        self.assertIn("Work-rights FLAG: 25 h/week", body)
        self.assertIn("fluent German required", body)
        self.assertIn("French Role", body)
        self.assertNotIn("## Excluded by gates", body)
        self.assertEqual(props["top_pick"], "French Role - Acme (90)")

    def test_failed_source_is_reported_not_hidden(self):
        run = {"sources": {"linkedin-search": {"status": "failed", "hits": 0, "note": "exit 1"},
                           "web-search": {"status": "ok", "hits": 3}}}
        body, props = digest_render.build({}, TODAY, run)
        self.assertIn("linkedin-search failed", body)
        self.assertEqual(props["run_status"], "partial")
        self.assertEqual(props["sources"], ["web-search"])

    def test_notion_sources_use_only_the_fixed_options(self):
        run = {"sources": {
            "account-backed sources": {"status": "ok", "hits": 0},
            "linkedin-search": {"status": "ok", "hits": 2},
            "web-search": {"status": "ok", "hits": 1},
            "watchlist: Acme": {"status": "ok", "hits": 3},
            "watchlist: Broken": {"status": "failed", "hits": 0},
        }}
        _, props = digest_render.build({}, TODAY, run)
        self.assertEqual(props["sources"], ["linkedin-search", "web-search", "watchlist"])

    def test_all_sources_failed_is_failed(self):
        run = {"sources": {"a": {"status": "failed"}}}
        self.assertEqual(digest_render.build({}, TODAY, run)[1]["run_status"], "failed")

    def test_untrusted_text_cannot_break_the_table_or_inject_markup(self):
        entries = {"h": ranked("Evil | <b>bold</b> [x](http://evil.test) *star*", 70, url="javascript:alert(1)")}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertNotIn("<b>", body)
        self.assertNotIn("](http://evil.test)", body)
        self.assertNotIn("javascript:", body)
        row = next(l for l in body.splitlines() if "Evil" in l and l.startswith("| 1"))
        self.assertEqual(row.replace("\\|", "").count("|"), len(digest_render.RANKED_HEADER) + 1)

    def test_snippet_only_leads_are_separate_and_labelled_unscored(self):
        lead = {"title": "Robotics Intern", "company": "Example Capital AG", "location": "Hamburg", "fit": "medium",
                "url": "https://de.indeed.com/viewjob?jk=fabe0008911b75f7", "status": "skipped",
                "snippet_only": True, "first_seen": "2026-10-30", "posted_date": None}
        body, props = digest_render.build({"k": lead}, TODAY, {})
        self.assertIn("## Indeed leads (not scored)", body)
        self.assertIn("viewjob?jk=fabe0008911b75f7", body)
        self.assertIn("No scored postings today.", body)
        self.assertEqual(props["new_postings"], 1)

    def test_closing_soon_lists_upcoming_deadlines_only(self):
        entries = {"s": ranked("Soon", 70, deadline="2026-11-02"),
                   "p": ranked("Past", 70, deadline="2026-10-01", rank_date="2026-10-01"),
                   "f": ranked("Far", 70, deadline="2026-12-31")}
        listed = {"s": "2026-10-28", "p": "2026-10-01", "f": "2026-10-28"}
        body, props = digest_render.build(entries, TODAY, {}, listed)
        closing = body.split("## Closing within 7 days")[1].split("##")[0]
        self.assertIn("Soon", closing)
        self.assertNotIn("Past", closing)
        self.assertNotIn("Far", closing)
        self.assertEqual(props["closing_within_7_days"], 1)

    def test_long_flags_are_cut_at_a_word_and_never_inside_a_bracket(self):
        note = "Posting requires 'Gute Deutsch- und Englischkenntnisse in Wort und Schrift' (good German and English, spoken and written) against German A2"
        text = digest_render.short(note, 110)
        self.assertTrue(text.endswith("…"))
        self.assertEqual(text.count("("), text.count(")"))
        self.assertNotIn(" ,", text)
        self.assertEqual(digest_render.short("short text", 110), "short text")
        entries = {"b": ranked("Long", 70, language_gate="FLAG", language_note=note)}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertNotIn("spoken and written)", body.split("## Source health")[0].split("**Long")[0])

    def test_dotted_company_names_are_not_left_to_notion_to_autolink(self):
        self.assertEqual(digest_render.esc("3D.aero GmbH"), "3D.​aero GmbH")
        self.assertEqual(digest_render.esc("G & B Automatisierungstechnik GmbH & Co.KG"),
                         "G & B Automatisierungstechnik GmbH & Co.​KG")
        self.assertEqual(digest_render.esc("alerts.py"), "alerts.​py")
        self.assertEqual(digest_render.esc("Version 3.5 stable. Next"), "Version 3.5 stable. Next")

    def test_indeed_leads_are_sorted_best_fit_first(self):
        def lead(title, fit):
            return {"title": title, "company": "Co", "location": "X", "fit": fit, "status": "skipped",
                    "url": "https://de.indeed.com/viewjob?jk=" + title[:8].lower().ljust(8, "0"),
                    "snippet_only": True, "first_seen": "2026-10-30", "posted_date": None}
        entries = {"l": lead("Low-One", "low"), "h": lead("High-One", "high"), "m": lead("Med-One", "medium")}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertLess(body.index("High-One"), body.index("Med-One"))
        self.assertLess(body.index("Med-One"), body.index("Low-One"))

    def test_a_location_outside_germany_is_flagged(self):
        entries = {"z": ranked("Praktikum Zuerich", 50, location_verdict="FAIL")}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertIn("outside Germany", body)

    def test_stale_posting_is_flagged_with_its_date(self):
        entries = {"o": ranked("Old", 70, posted_date="2026-05-01")}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertIn("posted 2026-05-01", body)

    def test_not_scored_section_orders_quick_fit_then_above_level_and_keeps_cells_compact(self):
        ids = iter(range(1234567890, 1234567899))

        def deferred(title, fit, **extra):
            entry = {
                "title": title, "company": "Company | Name", "location": "A very long location name beyond limit",
                "url": f"https://de.linkedin.com/jobs/view/role-at-company-{next(ids)}?tracking=remove",
                "status": "new", "first_seen": "2026-10-30", "fit": fit,
                "above_target_level": False,
            }
            entry.update(extra)
            return entry

        entries = {
            "low": deferred("Low fit", "low"),
            "above": deferred("Director role", "high", above_target_level=True),
            "high": deferred("H" * 71 + " | unsafe", "high"),
            "medium": deferred("Medium fit", "medium"),
        }
        body, _ = digest_render.build(entries, TODAY, {})
        section = body.split("## Not scored yet (3)", 1)[1].split("## Outside your focus", 1)[0]
        high_title = next(line for line in section.splitlines() if line.startswith("| H")).split(" | ")[0][2:]
        self.assertEqual(high_title, "H" * 69 + "…")
        self.assertLess(section.index("Medium fit"), section.index("Low fit"))
        self.assertNotIn("Director role", section)
        self.assertIn("Company \\| Name", section)
        self.assertIn("A very long location name…", section)
        self.assertIn("https://www.linkedin.com/jobs/view/12345678", section)
        self.assertNotIn("tracking=remove", section)
        outside = body.split("## Outside your focus (1)", 1)[1].split("## Excluded by your role-type choice", 1)[0]
        self.assertIn("Director role", outside)
        self.assertIn("above target level", outside)
        self.assertIn("https://www.linkedin.com/jobs/view/12345678", outside)

    def test_an_older_unlisted_posting_is_shown_once_and_then_remembered(self):
        def waiting(title, first_seen):
            return {"title": title, "company": "Acme", "location": "Berlin", "url": "https://jobs.test/" + title,
                    "status": "new", "first_seen": first_seen, "fit": "medium", "above_target_level": False}

        entries = {"today": waiting("Today", "2026-10-30"), "between": waiting("Between", "2026-10-25"),
                   "shown": waiting("Shown", "2026-10-20")}
        listed = {"shown": "2026-10-20"}
        body, _ = digest_render.build(entries, TODAY, {}, listed)
        self.assertIn("## Not scored yet (2)", body)
        self.assertIn("Between", body)
        self.assertNotIn("| Shown", body)
        self.assertEqual(listed["between"], "2026-10-30")
        again, _ = digest_render.build(entries, date(2026, 11, 2), {}, listed)
        self.assertNotIn("| Between", again)

    def test_a_posting_whose_page_could_not_be_fetched_stays_visible(self):
        entries = {"u": {"title": "Unreachable Role", "company": "Acme", "location": "Berlin",
                         "url": "https://jobs.test/u", "status": "unreachable", "first_seen": "2026-10-30",
                         "fit": "high", "above_target_level": False}}
        body, _ = digest_render.build(entries, TODAY, {})
        self.assertIn("## Not scored yet (1)", body)
        self.assertIn("Unreachable Role", body)

    def test_without_a_listed_file_everything_before_today_counts_as_shown(self):
        entries = {"a": {"first_seen": "2026-10-25"}, "b": {"first_seen": "2026-10-30"}}
        listed = digest_render.load_listed(ROOT / "none-listed.json", TODAY, entries)
        self.assertEqual(listed["a"], "2026-10-25")
        self.assertIn("2026-10-30", listed["_migrated"])
        self.assertTrue(any(k.startswith("sig:") for k in listed))

    def test_role_type_exclusions_show_links_and_count_only_watchlist_fallback(self):
        entries = {
            "working": {
                "title": "Working Student Finance", "company": "Acme", "location": "Berlin",
                "url": "https://de.linkedin.com/jobs/view/working-student-finance-at-acme-9876543210",
                "status": "skipped", "first_seen": "2026-10-30", "fit": "low",
            }
        }
        run = {"sources": {
            "watchlist: linked": {
                "status": "ok", "hits": 0,
                "excluded_postings": [{
                    "title": "Mandatory Intern", "company": "Watch Co", "location": "Munich",
                    "url": "https://watch.test/job/1", "reason": "mandatory-internship-only",
                }],
            },
            "watchlist: count only": {
                "status": "ok", "hits": 0,
                "excluded": {"working_student_only": 2, "mandatory_internship_only": 1},
            },
        }}
        body, _ = digest_render.build(entries, TODAY, run)
        section = body.split("## Excluded by your role-type choice (5)", 1)[1].split("## Source health", 1)[0]
        self.assertIn("working-student-only", section)
        self.assertIn("Mandatory Intern", section)
        self.assertIn("mandatory-internship-only", section)
        self.assertIn("3 additional watchlist exclusions were recorded without links", section)
        self.assertLess(body.index("## Not scored yet (0)"), body.index("## Excluded by your role-type choice (5)"))
        self.assertLess(body.index("## Excluded by your role-type choice (5)"), body.index("## Source health"))


class RecentTable(unittest.TestCase):
    def job(self, title, posted, **over):
        return {"title": title, "company": "C", "url": "https://t.test/" + title.replace(" ", "-"), "status": "new",
                "fit": "high", "first_seen": posted, "posted_date": posted, **over}

    def test_last_three_days_are_on_top_newest_first_then_german_not_required(self):
        entries = {
            "a": self.job("Older Required", "2026-12-09", language_class="german-required"),
            "b": self.job("Older Plus", "2026-12-09", language_class="german-plus"),
            "c": self.job("Newest", "2026-12-11"),
            "d": self.job("Too Old", "2026-12-07"),
            "e": self.job("Senior Boss", "2026-12-11"),
        }
        body, _ = digest_render.build(entries, date(2026, 12, 11), {}, {})
        top = body[body.index("## Posted in the last 3 days (3)"):body.index("## Top picks")]
        self.assertLess(top.index("Newest"), top.index("Older Plus"))
        self.assertLess(top.index("Older Plus"), top.index("Older Required"))
        self.assertNotIn("Too Old", top)
        self.assertNotIn("Senior Boss", top)
        self.assertIn("a plus / not needed", top)

class ListedOnce(unittest.TestCase):
    def job(self, title, url, **over):
        return {"title": title, "company": "Bank AG", "location": "Frankfurt, Germany", "url": url, "status": "new",
                "fit": "high", "first_seen": "2026-12-11", "posted_date": "2026-12-11", **over}

    def test_a_posting_is_listed_on_one_page_only_and_never_again(self):
        entries = {"a": self.job("Junior Analyst", "https://www.linkedin.com/jobs/view/4500000001")}
        listed = {}
        first, _ = digest_render.build(entries, date(2026, 12, 11), {}, listed)
        self.assertEqual(first.count("4500000001"), 1)
        again_same_day, _ = digest_render.build(entries, date(2026, 12, 11), {}, listed)
        self.assertEqual(again_same_day.count("4500000001"), 1)  # a rerun redraws the same page
        later, props = digest_render.build(entries, date(2026, 12, 12), {}, listed)
        self.assertNotIn("4500000001", later)

    def test_a_repost_under_another_url_or_title_spelling_is_the_same_posting(self):
        entries = {
            "a": self.job("Junior Analyst (m/w/d)", "https://www.linkedin.com/jobs/view/4500000001"),
            "b": self.job("Junior Analyst (m/f/d)", "https://www.linkedin.com/jobs/view/4500000002"),
            "c": self.job("Junior Analyst", "https://www.linkedin.com/jobs/view/4500000003", location="Munich, Germany"),
        }
        body, _ = digest_render.build(entries, date(2026, 12, 11), {}, {})
        listed_links = body.count("/jobs/view/450000000")
        self.assertEqual(listed_links, 2)  # Frankfurt once, Munich once
        self.assertIn("1 found again today as a repost", body)

    def test_a_scored_posting_is_in_one_table_only(self):
        entries = {"a": ranked("Intern Finance", 70, posted_date="2026-10-30")}
        body, _ = digest_render.build(entries, TODAY, {}, {})
        self.assertEqual(body.count("jobs.test/Intern-Finance"), 1)

    def test_rank_later_adds_the_score_once(self):
        entries = {"a": self.job("Junior Analyst", "https://www.linkedin.com/jobs/view/4500000001")}
        listed = {}
        digest_render.build(entries, date(2026, 12, 11), {}, listed)
        entries["a"].update(status="ranked", rank_date="2026-12-12", rank_score=61, rank_verdict="Good Fit")
        day2, _ = digest_render.build(entries, date(2026, 12, 12), {}, listed)
        self.assertEqual(day2.count("4500000001"), 1)
        day3, _ = digest_render.build(entries, date(2026, 12, 13), {}, listed)
        self.assertNotIn("4500000001", day3)


if __name__ == "__main__":
    unittest.main()


class VerifyPublished(unittest.TestCase):
    def test_a_short_version_fails_and_the_whole_report_passes(self):
        import digest_verify
        entries = {f"k{i}": {"title": f"Role {i}", "company": f"Co {i}", "location": "Berlin", "status": "new",
                             "url": f"https://www.linkedin.com/jobs/view/45000000{i:02d}", "fit": "high",
                             "first_seen": "2026-12-11", "posted_date": "2026-12-11", "above_target_level": False}
                   for i in range(30)}
        body, _ = digest_render.build(entries, date(2026, 12, 11), {}, {})
        self.assertEqual(digest_verify.facts(body)["links"], 30)
        self.assertEqual(digest_verify.facts(body), digest_verify.facts(body))
        short = "\n".join(body.splitlines()[:40])
        self.assertNotEqual(digest_verify.facts(body)["links"], digest_verify.facts(short)["links"])
