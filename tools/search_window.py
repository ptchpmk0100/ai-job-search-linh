#!/usr/bin/env python3
"""How far back /daily searches: the days since the last successful search, plus one day of overlap.

  python3 tools/search_window.py show   --today YYYY-MM-DD
  python3 tools/search_window.py commit --today YYYY-MM-DD --dir /tmp/job-daily-linh-<date>

`show` prints the window each LinkedIn query will use. `commit` runs after the hits are stored: a query moves
its date forward only when its own call worked. A call that failed keeps its old date, so the next run looks
further back and no day between two runs is lost. Runs are not daily (Linh asks for one when she wants it),
so the window grows with the gap: after 10 quiet days it is 11 days. The state also keeps a fingerprint of each
query's wording (`queries`): when a query group is reworded or replaced, its old date no longer applies and it
looks back 30 days, so widening the search never leaves the new topics with a one-day window.

Email is not a source for Linh, so only LinkedIn has a window. The company watchlist remembers the links it
already emitted (watchlist_state.json) and needs none. The public web-search route has no date filter; its
results are deduplicated against the seen jobs.
"""

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import search_queries

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "job_scraper" / "search_state.json"
RUNS = ROOT / "job_scraper" / "daily_runs.jsonl"
LINKEDIN_PREFIXES = search_queries.LINKEDIN_PREFIXES
OVERLAP_DAYS = 1
NO_RECORD_DAYS = 30  # no earlier successful search on record
MAX_DAYS = 60  # postings older than this are not wanted (quick_fit.MAX_AGE_DAYS)


def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def window_days(last, today: date) -> int:
    """Days to search for a query last searched on `last`: the gap plus the overlap, at least 1, at most 60."""
    day = parse_day(last)
    if day is None:
        return NO_RECORD_DAYS
    return max(1, min(MAX_DAYS, (today - day).days + OVERLAP_DAYS))


def signature(prefix: str) -> str:
    """Short fingerprint of a query's text: a query whose wording changed has no search history."""
    query = search_queries.LINKEDIN_QUERIES[LINKEDIN_PREFIXES.index(prefix)]
    return hashlib.sha1(query.encode("utf-8")).hexdigest()[:10]


def linkedin_days(state: dict, prefix: str, today: date) -> int:
    """Days to search for one query. A state that records query fingerprints only vouches for the queries it
    names with the same wording; any other query is new and looks back the default 30 days."""
    recorded = state.get("queries")
    if recorded is not None and prefix in LINKEDIN_PREFIXES and recorded.get(prefix) != signature(prefix):
        return NO_RECORD_DAYS
    return window_days(state.get("linkedin", {}).get(prefix), today)


def seed(runs: Path) -> dict:
    """First use: take the last good date from the run log, so a gap before this file existed is not lost."""
    state: dict = {"linkedin": {}}
    try:
        lines = runs.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return state
    for line in lines:
        try:
            record = json.loads(line)
            status, day = record["source_health"]["linkedin-search"]["status"], record["date"]
        except (ValueError, KeyError, TypeError):
            continue
        if status in ("ok", "empty") and parse_day(day):
            state["linkedin"] = {prefix: day for prefix in LINKEDIN_PREFIXES}
    return state


def load(path: Path = STATE, runs: Path = RUNS) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return seed(runs)


def _read_list(path: Path) -> list | None:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, list) else None


def commit(state: dict, directory: Path, today: date) -> tuple[dict, dict]:
    """Move each LinkedIn query's date to today if its call succeeded in this run (prefetch.json)."""
    linkedin = dict(state.get("linkedin", {}))
    queries = dict(state.get("queries", {}))
    advanced, not_advanced = [], []
    for call in _read_list(directory / "prefetch.json") or []:
        if call.get("portal") != "linkedin-search":
            continue
        if call.get("status") == "ok":
            linkedin[call["file"]] = today.isoformat()
            if call["file"] in LINKEDIN_PREFIXES:
                queries[call["file"]] = signature(call["file"])
            advanced.append(call["file"])
        else:
            not_advanced.append(call.get("file"))
    new_state = {"linkedin": linkedin, "queries": queries} if queries or "queries" in state else {"linkedin": linkedin}
    return new_state, {"linkedin_advanced": advanced, "linkedin_not_advanced": not_advanced}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("show", "commit"))
    parser.add_argument("--today", required=True, type=date.fromisoformat)
    parser.add_argument("--dir", type=Path)
    args = parser.parse_args()
    try:
        state = load()
        if args.command == "show":
            print(json.dumps({"linkedin_days": {p: linkedin_days(state, p, args.today) for p in LINKEDIN_PREFIXES}}))
            return 0
        if args.dir is None:
            parser.error("commit needs --dir")
        state, report = commit(state, args.dir, args.today)
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report))
        return 0
    except (ValueError, OSError) as exc:
        print(f"search_window: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
