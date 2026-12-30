#!/usr/bin/env python3
"""Fetch one posting AND run the integrity gate on it, as a single bare command.

  python3 tools/posting_fetch.py '<URL>' --dir /tmp/job-daily-linh-<date> --n <label>

Why this exists: an unattended /daily run only allows commands that match an allow-list prefix, so a
compound command (a pipe, `cd x && ...`, `VAR=...; cmd`, a `$VAR` expansion) is denied. On 2026-11-04 all
three scorer agents were denied that way and nothing was scored. Fetching a portal posting and gating it
needs a pipe (CLI output into posting_guard.py), so the scorer cannot do it with bare commands. This tool
does the same two steps itself, with the same two programs, and prints one JSON line.

Route (the first rungs of 09-web-research.md that can be gated without a pipe):
  * linkedin.com URL   -> `bun run .agents/skills/linkedin-search/cli/src/cli.ts detail <url> --format plain`
  * freehire.me URL    -> the same with the freehire CLI
  * any other URL      -> `tools/fetch_page.py <url> --out <raw>` (robots.txt enforced there)
Then `tools/posting_guard.py --in <raw> --html|--text --json --out <dir>/post-<n>.txt`. Nothing is skipped
and the guard is never bypassed: the cleaned text only exists after the guard has run.

Files in DIR: post-<n>.raw (as fetched) and post-<n>.txt (cleaned text the scorer reads).

Output, one JSON line: ok, route, http (fetch_page route only), guard (the verdict line, verbatim),
chars, text (path of the cleaned text), error (only when ok is false). `ok` is false for a refused robots
policy, an HTTP status of 400 or more, a failed CLI call or a page with almost no text; the scorer then
goes to the next rung (WebFetch, WebSearch). Exit 0 whatever the outcome; 2 for a usage error.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
PORTALS = {
    "linkedin.com": ("linkedin-cli", ".agents/skills/linkedin-search/cli/src/cli.ts"),
    "freehire.me": ("freehire-cli", ".agents/skills/freehire-search/cli/src/cli.ts"),
}
TIMEOUT_S = 90
MIN_CHARS = 200  # below this the page is a shell (JS-only, cookie wall), not a posting


def portal_for(host: str):
    host = host.lower().split(":")[0]
    for suffix, route in PORTALS.items():
        if host == suffix or host.endswith("." + suffix):
            return route
    return None


def run(argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=TIMEOUT_S)


def fail(route: str, error: str, **extra) -> dict:
    return {"ok": False, "route": route, "error": error, **extra}


def fetch(url: str, raw: Path):
    """Return (route, mode, info) on success, or (route, None, failure dict)."""
    portal = portal_for(urlparse(url).hostname or "")
    if portal:
        route, cli = portal
        bun = shutil.which("bun")
        if not bun:
            return route, None, fail(route, "bun not found")
        try:
            done = run([bun, "run", cli, "detail", url, "--format", "plain"])
        except subprocess.TimeoutExpired:
            return route, None, fail(route, f"timeout after {TIMEOUT_S}s")
        if done.returncode != 0 or not done.stdout.strip():
            err = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["empty answer"]
            return route, None, fail(route, f"cli exit {done.returncode}: {err[0][:200]}")
        raw.write_text(done.stdout, encoding="utf-8")
        return route, "--text", {}

    route = "fetch_page"
    try:
        done = run([sys.executable, "tools/fetch_page.py", url, "--out", str(raw)])
    except subprocess.TimeoutExpired:
        return route, None, fail(route, f"timeout after {TIMEOUT_S}s")
    if done.returncode == 1:
        return route, None, fail(route, "refused by robots policy: " + (done.stdout.strip().splitlines() or [""])[-1][:160])
    match = re.search(r"HTTP (\d+) size=(\d+)", done.stdout)
    if done.returncode != 0 or not match:
        return route, None, fail(route, "fetch error: " + ((done.stderr or done.stdout).strip().splitlines() or ["no output"])[-1][:200])
    status = int(match.group(1))
    if status >= 400:
        return route, None, fail(route, f"HTTP {status}", http=status)
    return route, "--html", {"http": status}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="posting_fetch.py", description="Fetch one posting and gate it; see module docstring.")
    parser.add_argument("url")
    parser.add_argument("--dir", required=True, help="scratch directory, outside the repo")
    parser.add_argument("--n", required=True, help="label for the output files (letters, digits, - and _)")
    args = parser.parse_args(argv)

    parsed = urlparse(args.url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        print("posting_fetch: only http(s) URLs are fetched", file=sys.stderr)
        return 2
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", args.n):
        print("posting_fetch: --n may only contain letters, digits, - and _", file=sys.stderr)
        return 2
    out_dir = Path(args.dir).resolve()
    if not out_dir.is_dir() or out_dir == ROOT or ROOT in out_dir.parents:
        print("posting_fetch: --dir must be an existing directory outside the repo", file=sys.stderr)
        return 2

    raw, text = out_dir / f"post-{args.n}.raw", out_dir / f"post-{args.n}.txt"
    route, mode, info = fetch(args.url, raw)
    if mode is None:
        print(json.dumps(info, ensure_ascii=False))
        return 0

    guard = run([sys.executable, "tools/posting_guard.py", "--in", str(raw), mode, "--json", "--out", str(text)])
    verdict = (guard.stdout.splitlines() or [""])[0].strip()
    if guard.returncode != 0 or not verdict.startswith("posting_guard:") or not text.is_file():
        # No cleaned text exists, so nothing can be scored from this body.
        print(json.dumps(fail(route, "integrity gate did not run: " + (guard.stderr.strip()[:160] or "no verdict"), **info), ensure_ascii=False))
        return 0

    chars = len(text.read_text(encoding="utf-8", errors="replace").strip())
    result = {"ok": chars >= MIN_CHARS, "route": route, **info, "guard": verdict, "chars": chars, "text": str(text)}
    if chars < MIN_CHARS:
        result["error"] = f"only {chars} characters of text (page shell, not a posting)"
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
