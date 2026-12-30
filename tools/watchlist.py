#!/usr/bin/env python3
"""Watch public company career pages for finance roles; turn new links into scrape hits.

  python3 tools/watchlist.py check  --config job_scraper/watchlist.json --out result.json --hits-out hits.json
  python3 tools/watchlist.py commit --result result.json

`check` fetches each page through tools/fetch_page.py (robots.txt enforced; a refusing page is reported
and left alone), keeps the links whose text or address matches the include words and none of the
exclude words, applies the allowed-level rules, and emits the ones not seen
before as hits for scrape_state.py. It does not change the state file: `commit` does, after the hits
were stored, so a run that fails midway loses nothing.

A page's first check has no history. It emits at most `max_first` links (default 15) and marks every
matching link as seen, so a long list of old offers cannot flood the digest.

Link text is untrusted third-party data: it is stripped of control characters and capped. Pages that
build their list with JavaScript show no links to this tool; that is reported, never guessed around.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "job_scraper" / "watchlist.json"
STATE = ROOT / "job_scraper" / "watchlist_state.json"
FETCH_PAGE = Path(__file__).resolve().parent / "fetch_page.py"

DEFAULT_INCLUDE = [
    "investment", "asset", "wealth", "portfolio", "bank", "finance", "financial", "m&a", "merger",
    "private equity", "venture capital", "credit", "treasury", "controlling", "fp&a", "account", "audit",
    "tax", "risk", "compliance", "aml", "kyc", "fraud", "insurance", "fintech", "payment", "esg",
    "sustainable", "valuation", "due diligence", "business analyst", "data analyst", "business intelligence",
    "transformation", "consult", "regulatory reporting", "procurement", "analyst", "associate", "controller",
    "advisor", "berater", "operations", "finance systems", "product", "junior", "entry level", "graduate",
    "trainee", "praktikum", "praktikant", "internship", "intern",
]
DEFAULT_EXCLUDE = []
WORKING_STUDENT = re.compile(r"werkstudent|working student", re.I)
INTERNSHIP = re.compile(r"praktik|\binterns?\b|internship", re.I)
MANDATORY = re.compile(r"pflichtpraktik|mandatory internship", re.I)
VOLUNTARY = re.compile(r"freiwillig|voluntary", re.I)
# Portals whose terms forbid automated access (see documents/session-logs/2026-10-28-job-search-summary.md).
# They are covered by public web-search queries, a suitable installed CLI, or the manual list; never by this scanner.
BLOCKED_HOSTS = ("indeed.com", "stepstone.de", "stepstone.com", "xing.com", "linkedin.com")
MAX_FIRST = 15
MAX_TITLE = 200
KEEP_DAYS = 180
CONTROL = re.compile(r"[\x00-\x1f\x7f​-‏  ‪-‮⁠﻿]")


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text)))
            self._href = None


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", CONTROL.sub(" ", text)).strip()[:MAX_TITLE]


def link_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def extract(
    html: str,
    base_url: str,
    include: list[str],
    exclude: list[str],
    stats: dict[str, int] | None = None,
    offer_url_contains: list[str] | None = None,
) -> tuple[list[dict], int]:
    """Return (matching links in page order, total anchor count)."""
    parser = LinkParser()
    parser.feed(html)
    found, seen = [], set()
    for href, text in parser.links:
        if not href:
            continue
        url = urldefrag(urljoin(base_url, href.strip()))[0]
        if urlsplit(url).scheme not in ("http", "https") or url in seen:
            continue
        if offer_url_contains and not any(part in url for part in offer_url_contains):
            continue
        title = clean(text)
        haystack = f"{title} {urlsplit(url).path}".lower()
        if len(title) < 6 or not any(word in haystack for word in include):
            continue
        if WORKING_STUDENT.search(haystack) and not INTERNSHIP.search(haystack):
            if stats is not None:
                stats["working_student_only"] = stats.get("working_student_only", 0) + 1
            continue
        if MANDATORY.search(haystack) and not VOLUNTARY.search(haystack):
            if stats is not None:
                stats["mandatory_internship_only"] = stats.get("mandatory_internship_only", 0) + 1
            continue
        if any(word in haystack for word in exclude):
            continue
        seen.add(url)
        found.append({"title": title, "url": url})
    return found, len(parser.links)


def fetch(url: str) -> tuple[str, str]:
    """Fetch through fetch_page.py. Returns (status, html); status is ok, refused or error."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "page.html"
        done = subprocess.run([sys.executable, str(FETCH_PAGE), url, "--out", str(out)],
                              capture_output=True, text=True, timeout=120)
        if done.returncode == 1:
            return "refused", ""
        if done.returncode != 0 or not out.exists():
            return "error", ""
        return "ok", out.read_text(encoding="utf-8", errors="replace")


def check_pages(config: dict, state: dict, fetcher, today: date) -> dict:
    include = [w.lower() for w in config.get("default_include", DEFAULT_INCLUDE)]
    exclude = [w.lower() for w in config.get("default_exclude", DEFAULT_EXCLUDE)]
    hits, pages, update = [], {}, {}
    for page in config.get("pages", []):
        name, url = page["name"], page["url"]
        host = (urlsplit(url).hostname or "").lower()
        if any(host == blocked or host.endswith("." + blocked) for blocked in BLOCKED_HOSTS):
            pages[name] = {"status": "refused", "links": 0, "new": 0,
                           "note": "this site's terms forbid automated access; use public web search or the manual list"}
            continue
        status, html = fetcher(url)
        if status != "ok":
            pages[name] = {"status": status, "links": 0, "new": 0,
                           "note": "robots.txt does not allow this page" if status == "refused" else "fetch failed"}
            continue
        excluded = {"working_student_only": 0, "mandatory_internship_only": 0}
        links, anchors = extract(html, url, [w.lower() for w in page.get("include", include)],
                                 [w.lower() for w in page.get("exclude", exclude)], excluded,
                                 page.get("offer_url_contains"))
        known = state.get("pages", {}).get(url, {}).get("seen", {})
        baseline = url not in state.get("pages", {})
        new = [link for link in links if link_id(link["url"]) not in known]
        emitted = new[: int(page.get("max_first", MAX_FIRST))] if baseline else new
        for link in emitted:
            hits.append({"title": link["title"], "company": name, "location": "", "url": link["url"],
                         "date": None, "snippet": "", "source": "watchlist", "portal": "watchlist",
                         "snippet_only": False})
        update[url] = [link["url"] for link in links]
        note = ""
        if anchors == 0:
            note = "no links found; the list may be built with JavaScript"
        elif not links:
            note = "page has links but none match the include words"
        elif baseline:
            note = f"first check: {len(emitted)} of {len(links)} matching links emitted"
        pages[name] = {"status": "empty" if not links else "ok", "links": len(links), "new": len(emitted),
                       "excluded": excluded, "note": note}
    return {"hits": hits, "pages": pages, "state_update": update, "checked": today.isoformat()}


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def save_json(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, indent=2, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def commit(result: dict, state_path: Path, today: date) -> int:
    state = load_json(state_path, {"pages": {}})
    cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for url, links in result.get("state_update", {}).items():
        entry = state["pages"].setdefault(url, {"seen": {}})
        for link in links:
            entry["seen"].setdefault(link_id(link), result["checked"])
        entry["seen"] = {k: v for k, v in entry["seen"].items() if v >= cutoff}
        entry["last_checked"] = result["checked"]
    save_json(state_path, state)
    return len(result.get("state_update", {}))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check")
    p_check.add_argument("--config", type=Path, default=CONFIG)
    p_check.add_argument("--out", type=Path, required=True)
    p_check.add_argument("--hits-out", type=Path, required=True)
    p_check.add_argument("--state", type=Path, default=STATE)
    p_commit = sub.add_parser("commit")
    p_commit.add_argument("--result", type=Path, required=True)
    p_commit.add_argument("--state", type=Path, default=STATE)
    args = parser.parse_args()
    try:
        if args.command == "check":
            config = load_json(args.config, None)
            if config is None:
                raise ValueError(f"{args.config} not found; copy ops/watchlist.example.json there and add your pages")
            result = check_pages(config, load_json(args.state, {"pages": {}}), fetch, date.today())
            save_json(args.out, result)
            save_json(args.hits_out, result["hits"])
            print(json.dumps({"pages": result["pages"], "hits": len(result["hits"])}, ensure_ascii=False))
        else:
            n = commit(json.loads(args.result.read_text(encoding="utf-8")), args.state, date.today())
            print(json.dumps({"committed_pages": n}))
    except (ValueError, OSError, KeyError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(f"watchlist: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
