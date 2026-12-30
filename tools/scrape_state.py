#!/usr/bin/env python3
"""Keep /scrape's growing history out of the agent context.

Pass a JSON array of search hits to `candidates` before fetching details, then
pass the enriched entries to `store`. Both commands deduplicate against the
current history and tracker; `store` writes the history atomically.

`prepare` is the unattended /daily route: it deduplicates, applies the
deterministic quick-fit in quick_fit.py, writes the store file and prints counts
only, so the hit list never passes through the conversation.
"""

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import dup_check
import quick_fit
from digest_render import _GENDER_TAG
from job_key import make_key
from rank_state import STATE, TRACKER, load_state, norm, save_state, tracker_pairs


def read_jobs(path: Path) -> list:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("results")
    if not isinstance(data, list):
        raise ValueError("results must be a JSON array of jobs")
    return data


def pair_of(company, title) -> tuple[str, str]:
    """Company and title as one identity; "(w/m/d)", "(m/f/d)" and "(w/d/m)" are the same posting."""
    return norm(company), norm(_GENDER_TAG.sub(" ", str(title or "")))


def identity(job: dict) -> tuple[str, tuple[str, str]]:
    for field in ("title", "company", "url"):
        if not isinstance(job.get(field), str) or not job[field].strip():
            raise ValueError(f"job needs a non-empty {field}")
    url = job["url"].strip()
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"job has an invalid posting URL: {url}")
    return url.rstrip("/"), pair_of(job["company"], job["title"])


def select(jobs: list, seen: dict, tracker: set, *, strict: bool = False,
           tracker_rows: list | None = None) -> tuple[list[dict], dict]:
    urls, pairs = set(), set()
    for entry in seen.values():
        if not isinstance(entry, dict):
            raise ValueError("job_scraper/seen_jobs.json contains a non-object entry")
        if isinstance(entry.get("url"), str):
            urls.add(entry["url"].rstrip("/"))
        pairs.add(pair_of(entry.get("company"), entry.get("title")))

    selected = []
    counts = {"already_seen": 0, "already_applied": 0, "possible_duplicate": 0, "repeated_in_batch": 0, "invalid": []}
    batch_urls, batch_pairs = set(), set()
    for index, job in enumerate(jobs):
        try:
            if not isinstance(job, dict):
                raise ValueError("job is not an object")
            url, pair = identity(job)
        except ValueError as exc:
            if strict:
                raise ValueError(f"job {index + 1}: {exc}") from exc
            counts["invalid"].append({"index": index, "error": str(exc)})
            continue
        if url in urls or pair in pairs:
            counts["already_seen"] += 1
        elif pair in tracker:
            counts["already_applied"] += 1
        elif url in batch_urls or pair in batch_pairs:
            counts["repeated_in_batch"] += 1
        else:
            matches = dup_check.check(job["company"], job["title"], url, rows=tracker_rows) if tracker_rows else []
            if dup_check.verdict_of(matches) == "strong":
                counts["already_applied"] += 1  # same job under another title, company name or URL
                continue
            if matches:
                job["possible_duplicate"] = dup_check.hint(matches[0])
                counts["possible_duplicate"] += 1
            selected.append(job)
            batch_urls.add(url)
            batch_pairs.add(pair)
    return selected, counts


def prepare(args, selected: list[dict], counts: dict) -> int:
    """Build the store file from deduplicated hits with quick_fit; print counts only."""
    today = date.fromisoformat(args.today) if getattr(args, "today", None) else date.today()
    entries, audit = [], []
    fits, reasons = Counter(), Counter()
    for job in selected:
        fit, status, reason = quick_fit.classify(job, today)
        above_target_level = quick_fit.is_above_target_level(job)
        entry = {
            "title": job["title"],
            "company": job["company"],
            "location": job.get("location"),
            "url": job["url"],
            "first_seen": today.isoformat(),
            "posted_date": job.get("date"),
            "deadline": None,
            "fit": fit,
            "above_target_level": above_target_level,
            "status": status,
            "portal": job.get("portal") or "unknown",
            "source": job.get("source") or "cli",
        }
        if job.get("snippet_only"):
            entry["snippet_only"] = True
        if job.get("possible_duplicate"):
            entry["possible_duplicate"] = job["possible_duplicate"]
        entries.append(entry)
        audit.append({"title": job["title"], "company": job["company"], "fit": fit, "status": status,
                      "reason": reason, "above_target_level": above_target_level})
        fits[f"{status}/{fit}"] += 1
        reasons[reason] += 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    audit_path = args.out.with_suffix(".audit.json")
    audit_path.write_text(json.dumps(audit, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"store_file": str(args.out), "audit_file": str(audit_path), "prepared": len(entries),
                      "by_status_fit": dict(fits), "by_reason": dict(reasons), **counts}, ensure_ascii=False))
    return 0


def run(args) -> int:
    if args.state.exists():
        doc, seen = load_state(args.state)
    else:
        doc = {"seen": {}}
        seen = doc["seen"]
    if args.command == "history":
        domain = (args.domain or "").lower().strip(".")
        if not args.portal or not domain:
            raise ValueError("history needs --portal and --domain")
        count = 0
        for entry in seen.values():
            if not isinstance(entry, dict):
                continue
            if entry.get("portal") == args.portal:
                count += 1
            elif not entry.get("portal"):
                url = entry.get("url")
                try:
                    host = (urlsplit(url if isinstance(url, str) else "").hostname or "").lower()
                except ValueError:
                    continue
                if host == domain or host.endswith("." + domain):
                    count += 1
        print(json.dumps({"portal": args.portal, "prior_entries": count}))
        return 0

    paths = args.results if isinstance(args.results, (list, tuple)) else [args.results]
    jobs = [job for path in paths for job in read_jobs(path)]
    unreadable = []
    for portal, *files in getattr(args, "cli", None) or []:
        for path in files:
            try:
                hits = read_jobs(Path(path))
            except ValueError as exc:  # a failing portal must not stop the other sources
                unreadable.append(str(exc))
                continue
            jobs += [{**job, "portal": portal, "source": "cli"} if isinstance(job, dict) else job for job in hits]
    selected, counts = select(jobs, seen, tracker_pairs(args.tracker), strict=args.command == "store",
                              tracker_rows=dup_check.load_rows(args.tracker))
    if unreadable:
        counts["unreadable_files"] = unreadable
    if args.command == "candidates":
        print(json.dumps({"selected": selected, **counts}, ensure_ascii=False))
        return 0
    if args.command == "prepare":
        return prepare(args, selected, counts)

    for job in selected:
        for field in ("first_seen", "posted_date", "deadline", "fit", "status", "portal", "source"):
            if field not in job:
                raise ValueError(f"job needs {field} before storage")
        if job["fit"] not in ("high", "medium", "low") or job["status"] not in ("new", "skipped", "expired"):
            raise ValueError("job has an invalid fit or status")
        if job["source"] not in ("cli", "websearch", "gmail", "watchlist", "browser") or not isinstance(job["portal"], str):
            raise ValueError("job has an invalid portal or source")
        key = make_key(job["company"], job["title"], job["url"])
        if key in seen:
            raise ValueError(f"canonical key already exists for another posting: {key}")
        seen[key] = job
    if selected:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        save_state(args.state, doc)
    print(json.dumps({"added": [make_key(j["company"], j["title"], j["url"]) for j in selected], **counts}, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("candidates", "prepare", "store", "history"))
    parser.add_argument("--results", type=Path, nargs="+", help="one or more JSON files of hits, merged in order")
    parser.add_argument("--cli", action="append", nargs="+", metavar=("PORTAL", "FILE"),
                        help="prepare: raw portal CLI output files; every hit is tagged with PORTAL and source=cli")
    parser.add_argument("--out", type=Path, help="prepare: where to write the store file")
    parser.add_argument("--today", help="prepare: YYYY-MM-DD, default today")
    parser.add_argument("--state", type=Path, default=STATE,
                        help="history file (default: job_scraper/seen_jobs.json)")
    parser.add_argument("--tracker", type=Path, default=TRACKER,
                        help="application tracker used for duplicate checks")
    parser.add_argument("--portal")
    parser.add_argument("--domain")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if not args.out or not (args.results or args.cli):
                parser.error("prepare needs --out and --results and/or --cli")
            args.results = args.results or []
        elif args.command != "history" and args.results is None:
            parser.error("candidates and store need --results")
        return run(args)
    except ValueError as exc:
        print(f"scrape_state: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
