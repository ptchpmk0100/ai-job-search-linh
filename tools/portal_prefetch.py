#!/usr/bin/env python3
"""Run /daily's portal searches (Step 2) without the model: one call, raw results to files, counts out.

  python3 tools/portal_prefetch.py --dir /tmp/job-daily-linh-<date>

Writes li-<n>.json / li-<n>.err (linkedin-search) in
DIR, exactly where /daily Step 3's `scrape_state.py prepare` expects them, then DIR/prefetch.json with
the per-call status. Prints one JSON line: per portal `calls`, `ok`, `hits` and the failed calls.
Idempotent: a call whose output file already parses as JSON with a `results` list is not run again.

The query groups are in tools/search_queries.py (strategy, consulting, project, operations, supply chain,
finance, ESG, risk, data and corporate functions; see search-queries.md) and the flags in .claude/commands/daily.md Step 2. Each LinkedIn query asks for the days since it last succeeded plus one
(tools/search_window.py), so a gap between two runs is searched too. Raw results never enter the
model's context.
"""

import argparse
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import daily_gate
import search_queries
import search_window

ROOT = Path(__file__).resolve().parent.parent
LINKEDIN_CLI = ".agents/skills/linkedin-search/cli/src/cli.ts"
TIMEOUT_S = 120

LINKEDIN_QUERIES = search_queries.LINKEDIN_QUERIES


def commands(bun: str, windows: dict | None = None) -> list[dict]:
    """windows: days to search per LinkedIn prefix (search_window); without it no date filter is sent."""
    jobs = []
    for n, query in enumerate(LINKEDIN_QUERIES, 1):
        age = ["--jobage", str(windows[f"li-{n}"])] if windows else []
        jobs.append({"portal": "linkedin-search", "prefix": f"li-{n}",
                     "argv": [bun, "run", LINKEDIN_CLI, "search", "--location", "Germany", "--limit", "20",
                              "--format", "json", *age, "--query", query]})
    return jobs


def count_results(path: Path) -> int | None:
    """Number of results if the file is a valid CLI answer, else None."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    results = doc.get("results") if isinstance(doc, dict) else None
    return len(results) if isinstance(results, list) else None


def run_one(job: dict, directory: Path) -> dict:
    out, err = directory / f"{job['prefix']}.json", directory / f"{job['prefix']}.err"
    cached = count_results(out)
    if cached is not None:
        return {**_public(job), "status": "ok", "hits": cached, "cached": True}
    try:
        with out.open("wb") as fo, err.open("wb") as fe:
            proc = subprocess.run(job["argv"], cwd=ROOT, stdout=fo, stderr=fe, timeout=TIMEOUT_S)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        return {**_public(job), "status": "failed", "hits": 0, "error": f"timeout after {TIMEOUT_S}s"}
    hits = count_results(out)
    if rc != 0 or hits is None:
        tail = err.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1:] or ["no stderr"]
        return {**_public(job), "status": "failed", "hits": 0, "error": f"exit {rc}: {tail[0][:160]}"}
    return {**_public(job), "status": "ok", "hits": hits}


def _public(job: dict) -> dict:
    return {"portal": job["portal"], "file": job["prefix"]}


def summarise(results: list[dict]) -> dict:
    """Per portal: calls, ok, hits and the failed calls."""
    summary: dict[str, dict] = {}
    for r in results:
        s = summary.setdefault(r["portal"], {"calls": 0, "ok": 0, "hits": 0, "failed": []})
        s["calls"] += 1
        s["hits"] += r["hits"]
        if r["status"] == "ok":
            s["ok"] += 1
        else:
            s["failed"].append({"file": r["file"], "error": r.get("error")})
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, required=True)
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)

    bun = shutil.which("bun")
    if bun is None:
        print(json.dumps({"error": "bun not found: use the WebSearch fallback in .claude/skills/job-scraper/SKILL.md Step 1c"}))
        return 2
    state, today = search_window.load(), date.fromisoformat(daily_gate.today())
    windows = {p: search_window.linkedin_days(state, p, today) for p in search_window.LINKEDIN_PREFIXES}
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda j: run_one(j, args.dir), commands(bun, windows)))
    (args.dir / "prefetch.json").write_text(json.dumps(results, indent=1), encoding="utf-8")

    summary = summarise(results)
    summary["linkedin_days"] = windows
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
