"""The watchlist emits each offer once, respects refusals, and treats page text as untrusted."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import watchlist  # noqa: E402

PAGE = "https://uni.test/chair/jobs"
TODAY = date(2026, 10, 30)

HTML = """
<html><body>
<a href="/jobs/investment-praktikum">Praktikum Investment Management</a>
<a href="/jobs/graduate-finance#apply">Graduate Finance Analyst</a>
<a href="/jobs/hiwi">HiWi / wissenschaftliche Hilfskraft Robotik</a>
<a href="mailto:chair@uni.test">Kontakt Praktikum</a>
<a href="/about">About the chair</a>
<a href="/jobs/investment-praktikum">Praktikum Investment Management</a>
<a href="https://ats.test/p/9">Junior Risk Analyst <b>(m/w/d)</b></a>
<a href="/x">Prak</a>
</body></html>
"""


def fetcher_for(html, status="ok"):
    return lambda url: (status, html if status == "ok" else "")


def config(**page):
    return {"pages": [{"name": "Uni Chair", "url": PAGE, **page}]}


class ExtractTests(unittest.TestCase):
    def test_default_terms_cover_finance_levels_and_exclude_disallowed_student_types(self):
        html = """
        <a href='/a'>Junior Investment Analyst</a>
        <a href='/b'>Graduate Corporate Banking Programme</a>
        <a href='/c'>Finance Trainee</a>
        <a href='/d'>Voluntary Internship Asset Management</a>
        <a href='/e'>Werkstudent Finance</a>
        <a href='/f'>Pflichtpraktikum Finance</a>
        """
        got, _ = watchlist.extract(
            html,
            "https://jobs.example/",
            watchlist.DEFAULT_INCLUDE,
            watchlist.DEFAULT_EXCLUDE,
        )
        self.assertEqual([row["title"] for row in got], [
            "Junior Investment Analyst",
            "Graduate Corporate Banking Programme",
            "Finance Trainee",
            "Voluntary Internship Asset Management",
        ])

    def test_keeps_matching_absolute_links_once_and_drops_hiwi_mailto_and_short_text(self):
        links, anchors = watchlist.extract(HTML, PAGE, watchlist.DEFAULT_INCLUDE, watchlist.DEFAULT_EXCLUDE)
        self.assertEqual([l["url"] for l in links], [
            "https://uni.test/jobs/investment-praktikum",
            "https://uni.test/jobs/graduate-finance",  # fragment removed
            "https://ats.test/p/9",
        ])
        self.assertEqual(links[2]["title"], "Junior Risk Analyst (m/w/d)")
        self.assertEqual(anchors, 8)

    def test_hostile_link_text_is_stripped_and_capped(self):
        html = '<a href="/j/1">Praktikum \x00‮​' + "A" * 500 + "\n\n</a>"
        links, _ = watchlist.extract(html, PAGE, ["praktikum"], [])
        title = links[0]["title"]
        self.assertLessEqual(len(title), watchlist.MAX_TITLE)
        self.assertNotRegex(title, r"[\x00-\x1f‮​]")

    def test_offer_url_pattern_drops_navigation_and_blog_links(self):
        html = """
        <a href='/about/investment'>Investment profile</a>
        <a href='/blog/finance-careers'>Finance careers blog</a>
        <a href='/job/123'>Junior Investment Analyst</a>
        """
        links, _ = watchlist.extract(
            html, "https://careers.example/", watchlist.DEFAULT_INCLUDE, [],
            offer_url_contains=["/job/"],
        )
        self.assertEqual([row["url"] for row in links], ["https://careers.example/job/123"])


class CheckTests(unittest.TestCase):
    def test_first_check_is_capped_then_only_new_links_are_emitted(self):
        first = watchlist.check_pages(config(max_first=2), {"pages": {}}, fetcher_for(HTML), TODAY)
        self.assertEqual(len(first["hits"]), 2)
        self.assertEqual(len(first["state_update"][PAGE]), 3)  # every matching link is marked, not just the 2 emitted
        self.assertIn("first check: 2 of 3", first["pages"]["Uni Chair"]["note"])
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            watchlist.commit(first, state_path, TODAY)
            state = watchlist.load_json(state_path, {})
            again = watchlist.check_pages(config(max_first=2), state, fetcher_for(HTML), TODAY)
            self.assertEqual(again["hits"], [])
            newer = HTML + '<a href="/jobs/new-one">Trainee Corporate Finance</a>'
            third = watchlist.check_pages(config(max_first=2), state, fetcher_for(newer), TODAY)
            self.assertEqual([h["url"] for h in third["hits"]], ["https://uni.test/jobs/new-one"])

    def test_hit_has_the_fields_scrape_state_needs(self):
        hit = watchlist.check_pages(config(), {"pages": {}}, fetcher_for(HTML), TODAY)["hits"][0]
        for field in ("title", "company", "url", "location", "date", "source", "portal"):
            self.assertIn(field, hit)
        self.assertEqual((hit["company"], hit["source"], hit["portal"]), ("Uni Chair", "watchlist", "watchlist"))
        self.assertIsNone(hit["date"])

    def test_check_does_not_write_state_until_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            watchlist.check_pages(config(), {"pages": {}}, fetcher_for(HTML), TODAY)
            self.assertFalse(state_path.exists())

    def test_refused_page_is_reported_and_left_alone(self):
        result = watchlist.check_pages(config(), {"pages": {}}, fetcher_for("", "refused"), TODAY)
        self.assertEqual(result["hits"], [])
        self.assertEqual(result["pages"]["Uni Chair"]["status"], "refused")
        self.assertEqual(result["state_update"], {})

    def test_portals_that_forbid_automation_are_never_fetched(self):
        def must_not_fetch(url):
            raise AssertionError(f"fetched {url}")
        for url in ("https://de.indeed.com/jobs?q=praktikum", "https://www.stepstone.de/jobs/robotik",
                    "https://www.xing.com/jobs/search", "https://www.linkedin.com/jobs/search"):
            result = watchlist.check_pages({"pages": [{"name": "Blocked", "url": url}]}, {"pages": {}},
                                           must_not_fetch, TODAY)
            self.assertEqual(result["pages"]["Blocked"]["status"], "refused")
            self.assertIn("public web search", result["pages"]["Blocked"]["note"])
            self.assertEqual(result["hits"], [])

    def test_failed_fetch_is_an_error_not_an_empty_page(self):
        result = watchlist.check_pages(config(), {"pages": {}}, fetcher_for("", "error"), TODAY)
        self.assertEqual(result["pages"]["Uni Chair"]["status"], "error")

    def test_page_without_links_is_flagged_as_possibly_javascript(self):
        result = watchlist.check_pages(config(), {"pages": {}}, fetcher_for("<html><div id=app></div></html>"), TODAY)
        self.assertEqual(result["pages"]["Uni Chair"]["status"], "empty")
        self.assertIn("JavaScript", result["pages"]["Uni Chair"]["note"])

    def test_per_page_include_and_exclude_override_the_defaults(self):
        result = watchlist.check_pages(config(include=["graduate"], exclude=["finance"]), {"pages": {}},
                                       fetcher_for(HTML), TODAY)
        self.assertEqual(result["hits"], [])
        result = watchlist.check_pages(config(include=["graduate"]), {"pages": {}}, fetcher_for(HTML), TODAY)
        self.assertEqual([h["url"] for h in result["hits"]], ["https://uni.test/jobs/graduate-finance"])


class CommitTests(unittest.TestCase):
    def test_old_links_are_pruned_and_new_ones_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            watchlist.save_json(state_path, {"pages": {PAGE: {"seen": {"deadbeef00000000": "2020-01-01"}}}})
            result = {"checked": "2026-10-30", "state_update": {PAGE: ["https://uni.test/jobs/a"]}}
            watchlist.commit(result, state_path, TODAY)
            seen = watchlist.load_json(state_path, {})["pages"][PAGE]["seen"]
            self.assertNotIn("deadbeef00000000", seen)
            self.assertIn(watchlist.link_id("https://uni.test/jobs/a"), seen)


if __name__ == "__main__":
    unittest.main()
