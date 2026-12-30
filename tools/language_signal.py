#!/usr/bin/env python3
"""What does a posting say about German? (Linh, 2026-12-11: English-speaking jobs, German a plus.)

  python3 tools/language_signal.py --dir /tmp/job-daily-linh-<date> --date <date> [--days 3] [--max 150]

Fetches the open target-level postings of the last `--days` days (and today's finds) with posting_fetch.py,
which gates the text, and stores `language_class` and `language_quote` on each entry. Classes:

  german-plus      German is called a plus / advantage / not required
  english          an English ad that states no German requirement
  unclear          a German ad that states no level
  german-required  German is asked for as a condition

It is a label for sorting and reading. It never hides, rejects or rescores a posting. Prints counts only.
"""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from level_rule import is_above_target_level
from rank_state import load_state, parse_iso, save_state

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "job_scraper" / "seen_jobs.json"
CLASSES = ("german-plus", "english", "unclear", "german-required")

GERMAN = re.compile(r"\bgerman\b(?!y)|\bdeutsch(?:kenntnisse|\b|-)", re.I)
SOFT = re.compile(
    r"(?:\bplus\b|advantage|nice[- ]to[- ]have|beneficial|helpful|desirable|bonus|preferred|asset|"
    r"not (?:required|necessary|mandatory|a must|needed)|no german|von vorteil|wünschenswert|wuenschenswert|\bpluspunkt)",
    re.I,
)
DEMAND = re.compile(
    r"fluen|proficien|excellent|very good|\bgood\b|strong|solid|business[- ]level|business[- ]fluent|native|required|"
    r"\bmust\b|mandatory|essential|command of|\b[bc][12]\b|written and spoken|spoken and written|"
    r"sufficient|language requirements|speak|kommunikation|sprichst|mind\.|mindestens|fundiert|hervorragend|exzellent|stark|"
    r"fließend|fliessend|verhandlungssicher|sehr gut|\bgute|ausgezeichnet|muttersprach|sicher",
    re.I,
)
# A "plus" that belongs to another language ("French is a plus") must not soften the German demand.
OTHER_PLUS = re.compile(
    r"\((?:[^()]*(?:weitere|additional|other)[^()]*)\)|"
    r"(?:french|spanish|italian|dutch|chinese|mandarin|any other|another|additional|a second|a third|other|weitere)\b[^,;.]*", re.I)
EITHER = re.compile(r"(?:either )?(?:english or german|german or english)|englisch oder deutsch|deutsch oder englisch", re.I)
ENGLISH_WORDS = re.compile(r"\b(?:the|and|you|our|with|will|are|for|your)\b", re.I)
GERMAN_WORDS = re.compile(r"\b(?:und|die|der|du|wir|mit|für|unser\w*|eine|sie|den)\b", re.I)


def sentences(text: str):
    for part in re.split(r"(?<=[.!?])\s+|\n+|•|·|(?<=;)\s*", text):
        part = part.strip(" -*;\t")
        if part:
            yield part


def classify(text: str) -> tuple[str, str]:
    """Return (class, the sentence that decided it or '')."""
    soft = required = ""
    for sentence in sentences(text):
        if not GERMAN.search(sentence):
            continue
        # Judge the clause that names German, so "Fluent English; German is a plus" reads as a plus.
        clauses = [c for c in re.split(r";|\bbut\b|\bwhile\b|\baber\b", sentence) if GERMAN.search(c)] or [sentence]
        for clause in clauses:
            clause = OTHER_PLUS.sub("", EITHER.sub("", clause))
            # The comma part naming German decides; only if it says nothing is the whole clause read.
            parts = [p for p in clause.split(",") if GERMAN.search(p)]
            for part in (parts + [clause] if parts else []):
                if SOFT.search(part):
                    soft = soft or sentence
                    break
                if DEMAND.search(part):
                    required = required or sentence
                    break
    # The ';' split above already separates "English required;" from "German is a plus".
    if required:
        return "german-required", required[:200]
    if soft:
        return "german-plus", soft[:200]
    if len(ENGLISH_WORDS.findall(text)) > len(GERMAN_WORDS.findall(text)):
        return "english", ""
    return "unclear", ""


def wanted(entry: dict, today: date, days: int) -> bool:
    if entry.get("status") not in ("new", "ranked", "unreachable") or entry.get("language_class") in CLASSES:
        return False
    if entry.get("snippet_only") or entry.get("above_target_level", is_above_target_level(entry)):
        return False
    posted = parse_iso(entry.get("posted_date"))
    return entry.get("first_seen") == today.isoformat() or bool(posted and posted >= today - timedelta(days=days))


def fetch_text(url: str, directory: Path, label: str) -> str | None:
    try:
        done = subprocess.run([sys.executable, "tools/posting_fetch.py", url, "--dir", str(directory), "--n", label],
                              cwd=ROOT, capture_output=True, text=True, timeout=200)
        answer = json.loads(done.stdout.strip().splitlines()[-1])
        return Path(answer["text"]).read_text(encoding="utf-8", errors="replace") if answer.get("ok") else None
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError, KeyError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--max", type=int, default=150)
    parser.add_argument("--state", type=Path, default=STATE)
    args = parser.parse_args()

    _, seen = load_state(args.state)
    picked = [(k, e) for k, e in seen.items() if wanted(e, args.date, args.days)]
    picked.sort(key=lambda kv: str(kv[1].get("posted_date") or ""), reverse=True)
    picked.sort(key=lambda kv: {"high": 0, "medium": 1}.get(kv[1].get("fit"), 2))
    chosen = picked[: args.max]
    with ThreadPoolExecutor(max_workers=3) as pool:
        texts = list(pool.map(lambda ik: fetch_text(ik[1][1].get("url") or "", args.dir, f"lang{ik[0]}"),
                              enumerate(chosen)))

    doc, seen = load_state(args.state)
    counts, failed = Counter(), 0
    for (key, _), text in zip(chosen, texts):
        if text is None:
            failed += 1
            continue
        cls, quote = classify(text)
        seen[key]["language_class"] = cls
        seen[key]["language_quote"] = quote
        counts[cls] += 1
    save_state(args.state, doc)
    print(json.dumps({"wanted": len(picked), "checked": len(chosen) - failed, "unfetched": failed,
                      "not_checked_over_max": len(picked) - len(chosen), "classes": dict(counts)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
