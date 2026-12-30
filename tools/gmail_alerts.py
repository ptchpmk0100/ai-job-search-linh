#!/usr/bin/env python3
"""Turn job-alert emails (plain text) into scrape hits, and track which messages were already read.

Subcommands:
  parse  --sender ADDR --file PATH [--date YYYY-MM-DD]   print {"hits": [...], "skipped": N}
  unseen --ids ID [ID ...]                               print the ids not yet processed
  mark   --ids ID [ID ...]                               record ids as processed
  ingest --ids ID [ID ...] --dir DIR                     copy the get_message results the mail-reader agent
                                                         fetched (stored verbatim in the session transcripts)
                                                         to DIR/mail-<id>.txt and .meta; print saved / missing
  batch  --dir DIR --out FILE                          guard + parse every DIR/mail-<id>.txt (with its
                                                         mail-<id>.meta {"sender", "date"}), write all hits to FILE,
                                                         print per-source counts and notes

Alert text is untrusted third-party data. Tracking tokens in alert links are personalised, so only a
bare, canonical posting URL is ever kept.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "job_scraper" / "gmail_alerts_state.json"
KEEP_DAYS = 90

INDEED_SENDER = "jobalert.indeed.com"
LINKEDIN_SENDER = "linkedin.com"

INDEED_JK = re.compile(r"[?&]jk=([0-9a-f]{8,32})", re.I)
LINKEDIN_JOB = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)", re.I)
URL_LINE = re.compile(r"^\s*(?:View(?: job)?\s*)?(https?://\S+)\s*$", re.I)
INVISIBLE = re.compile("[­͏​-‏⁠﻿]")

INDEED_HEADER = re.compile(r"^jobs\s+\d+\s*[-–—]\s*\d+\s+(?:of|von)\s+\d+", re.I)
INDEED_FOOTER = re.compile(r"^(geben sie diese e-mail nicht weiter|do not forward this email)", re.I)
AGE_NOW =re.compile(r"^(gerade geschaltet|heute|just posted|today)$", re.I)
AGE_DAYS = re.compile(r"^(?:vor|posted)?\s*(\d+)\s*(\+)?\s*(?:tag(?:en|e)?|days?)(?:\s+ago)?$", re.I)
SKIP_LINES = re.compile(r"^(schnellbewerbung|easy apply|dringend gesucht|urgently hiring|neu|new)$", re.I)


CTA_WORDS = {"apply now", "apply", "view", "view job", "view jobs", "easy apply", "see more", "learn more", "unsubscribe"}


def plausible(title: str, company: str) -> bool:
    """A real hit has a title with letters in it and a company that is not a button label."""
    return len(re.findall(r"[^\W\d_]", title)) >= 3 and clean(company).lower() not in CTA_WORDS and bool(company.strip())


def clean(text: str) -> str:
    return INVISIBLE.sub("", text).strip()


def posted_date(age_line: str, mail_date: date) -> str | None:
    """Return an ISO date for an alert age line, or None when it cannot be stated exactly."""
    line = clean(age_line)
    if AGE_NOW.match(line):
        return mail_date.isoformat()
    match = AGE_DAYS.match(line)
    if match and not match.group(2):  # "30+ Tage" is a lower bound, never an exact date
        return (mail_date - timedelta(days=int(match.group(1)))).isoformat()
    return None


def is_age_line(line: str) -> bool:
    line = clean(line)
    return bool(AGE_NOW.match(line) or AGE_DAYS.match(line))


def split_company_location(line: str) -> tuple[str, str]:
    """'Acme GmbH - Munich' -> ('Acme GmbH', 'Munich'); the location is what follows the last separator."""
    for sep in (" - ", " · "):
        if sep in line:
            company, location = line.rsplit(sep, 1)
            return company.strip(), location.strip()
    return line.strip(), ""


def parse_indeed(text: str, mail_date: date) -> tuple[list[dict], int]:
    hits, skipped = [], 0
    paragraphs = [[clean(l) for l in p.splitlines() if clean(l)] for p in re.split(r"\n\s*\n", text)]
    start = next((i for i, p in enumerate(paragraphs) if p and INDEED_HEADER.match(p[0])), None)
    if start is None:
        return hits, skipped
    for lines in paragraphs[start + 1:]:
        if not lines:
            continue
        if INDEED_FOOTER.match(lines[0]):
            break
        url = URL_LINE.match(lines[-1])
        if not url or "indeed." not in url.group(1):
            continue
        jk = INDEED_JK.search(url.group(1))
        if not jk or len(lines) < 3:
            skipped += 1
            continue
        company, location = split_company_location(lines[1])
        if not plausible(lines[0], company):
            skipped += 1
            continue
        rest = lines[2:-1]
        age = next((r for r in rest if is_age_line(r)), "")
        snippet = " ".join(r for r in rest if r != age and "€" not in r and not SKIP_LINES.match(r))
        hits.append({
            "title": lines[0],
            "company": company,
            "location": location,
            "url": f"https://de.indeed.com/viewjob?jk={jk.group(1).lower()}",
            "date": posted_date(age, mail_date) if age else None,
            "snippet": snippet,
            "source": "gmail",
            "portal": "gmail-indeed",
            "snippet_only": True,  # Indeed disallows automated page fetches
        })
    return hits, skipped


def parse_linkedin(text: str, mail_date: date) -> tuple[list[dict], int]:
    hits, skipped, seen_ids = [], 0, set()
    lines = [clean(raw) for raw in text.splitlines()]
    for i, line in enumerate(lines):
        url = URL_LINE.match(line)
        job = LINKEDIN_JOB.search(url.group(1)) if url else None
        if not job:
            continue
        before = [b for b in lines[max(0, i - 4):i] if b and b.lower() not in ("view", "view job")]
        if len(before) < 2 or job.group(1) in seen_ids:
            skipped += 1
            continue
        seen_ids.add(job.group(1))
        company, location = split_company_location(before[-1])
        if not plausible(before[-2], company):
            skipped += 1
            continue
        hits.append({
            "title": before[-2],
            "company": company,
            "location": location,
            "url": f"https://www.linkedin.com/jobs/view/{job.group(1)}",
            "date": None,
            "snippet": "",
            "source": "gmail",
            "portal": "gmail-linkedin",
            "snippet_only": False,
        })
    return hits, skipped


def parse(sender: str, text: str, mail_date: date) -> tuple[list[dict], int]:
    sender = sender.lower()
    if INDEED_SENDER in sender:
        return parse_indeed(text, mail_date)
    if sender.endswith(LINKEDIN_SENDER):
        return parse_linkedin(text, mail_date)
    raise ValueError(f"no parser for sender {sender!r}; add one only after reading a real sample alert")


def load_state(path: Path = STATE) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"processed": {}}
    if not isinstance(doc, dict) or not isinstance(doc.get("processed"), dict):
        raise ValueError(f"{path} is not a gmail_alerts state file")
    return doc


def save_state(doc: dict, path: Path = STATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, indent=2, sort_keys=True)
    os.replace(tmp, path)


def batch(directory: Path, out: Path) -> dict:
    """Guard and parse every saved alert in one call, so the model never handles them one by one.

    Each mail-<id>.txt must sit beside mail-<id>.meta holding {"sender": ..., "date": "YYYY-MM-DD"}.
    A flagged email is still parsed (the parser keeps only structured fields) and the verdict goes into
    `notes`. A missing .meta or a sender with no parser is a note, never a guess.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from posting_guard import guard  # imported here: parse/unseen/mark must not depend on it

    hits, notes, sources = [], [], {}
    for body in sorted(directory.glob("mail-*.txt")):
        msg_id = body.stem[len("mail-"):]
        try:
            meta = json.loads(body.with_suffix(".meta").read_text(encoding="utf-8"))
            sender, mail_date = str(meta["sender"]), datetime.strptime(meta["date"], "%Y-%m-%d").date()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            notes.append(f"{msg_id}: unusable .meta ({exc.__class__.__name__}), not parsed")
            continue
        text = body.read_text(encoding="utf-8")
        verdict = guard(text, "text")[1]["verdict"]
        if not verdict.startswith("posting_guard: clean"):
            notes.append(f"{msg_id}: {verdict}")
        try:
            found, skipped = parse(sender, text, mail_date)
        except ValueError:
            notes.append(f"no parser for {sender}")
            continue
        source = "gmail-indeed" if INDEED_SENDER in sender.lower() else "gmail-linkedin"
        agg = sources.setdefault(source, {"emails": 0, "hits": 0, "skipped": 0})
        agg["emails"] += 1
        agg["hits"] += len(found)
        agg["skipped"] += skipped
        hits.extend(found)
    out.write_text(json.dumps(hits, ensure_ascii=False), encoding="utf-8")
    return {"hits": len(hits), "sources": sources, "notes": notes, "out": str(out)}


def _tool_result_texts(row: dict):
    """Yield the text of every tool_result block in one transcript row."""
    content = (row.get("message") or {}).get("content")
    if row.get("type") != "user" or not isinstance(content, list):
        return
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_result":
            continue
        inner = block.get("content")
        if isinstance(inner, str):
            yield inner
        elif isinstance(inner, list):
            for part in inner:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    yield part["text"]


def ingest(ids: list[str], directory: Path, projects: Path, max_age_hours: float = 12.0) -> dict:
    """Write mail-<id>.txt and mail-<id>.meta from Gmail `get_message` results the harness already stored.

    The `mail-reader` agent only calls `get_message`; Claude Code records each tool result verbatim in the
    session transcript (~/.claude/projects/<repo>/<session>/subagents/agent-*.jsonl). Copying the body from
    there is byte-exact and costs no model output, unlike asking a model to retype 5-40 KB per mail (the
    2026-11-04 mail-reader refused all six). Only top-level tool_result JSON with a matching `id` counts, so a
    body that quotes another mail's JSON cannot forge an entry. An id not found is reported in `missing`
    and nothing is written for it; the caller then leaves it unmarked so the next run retries it.
    """
    import time

    wanted = set(ids)
    found: dict[str, dict] = {}
    cutoff = time.time() - max_age_hours * 3600
    files = []
    for path in projects.glob("**/*.jsonl"):
        try:
            if path.stat().st_mtime >= cutoff:
                files.append(path)
        except OSError:
            continue
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files:
        pending = wanted - found.keys()
        if not pending:
            break
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "plaintextBody" not in raw or not any(i in raw for i in pending):
            continue
        for line in raw.splitlines():
            if "plaintextBody" not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            for text in _tool_result_texts(row):
                try:
                    doc = json.loads(text)
                except ValueError:
                    continue
                if isinstance(doc, dict) and doc.get("id") in pending and isinstance(doc.get("plaintextBody"), str):
                    found.setdefault(doc["id"], doc)

    saved, problems = [], []
    for msg_id in ids:
        doc = found.get(msg_id)
        if doc is None:
            continue
        sender = doc.get("sender") or next(
            (a.get("emailAddress") for a in doc.get("addressDisplayNames") or [] if isinstance(a, dict) and a.get("emailAddress")), "")
        try:
            mail_date = datetime.fromisoformat(str(doc.get("date", "")).replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            mail_date = ""
        if not sender or not mail_date:
            problems.append(f"{msg_id}: no sender or date in the stored result")
            continue
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"mail-{msg_id}.txt").write_text(doc["plaintextBody"], encoding="utf-8")
        (directory / f"mail-{msg_id}.meta").write_text(
            json.dumps({"sender": str(sender).lower(), "date": mail_date}), encoding="utf-8")
        saved.append(msg_id)
    missing = [i for i in ids if i not in saved]
    return {"saved": saved, "missing": missing, "problems": problems}


def run(args: argparse.Namespace) -> int:
    if args.command == "ingest":
        print(json.dumps(ingest(args.ids, Path(args.dir), Path(args.projects_dir).expanduser(), args.max_age_hours)))
        return 0
    if args.command == "batch":
        print(json.dumps(batch(Path(args.dir), Path(args.out)), ensure_ascii=False))
        return 0
    if args.command == "parse":
        mail_date = datetime.strptime(args.date, "%Y-%m-%d").date() if args.date else date.today()
        hits, skipped = parse(args.sender, Path(args.file).read_text(encoding="utf-8"), mail_date)
        print(json.dumps({"hits": hits, "skipped": skipped}, ensure_ascii=False))
        return 0
    doc = load_state(args.state)
    if args.command == "unseen":
        print(json.dumps({"unseen": [i for i in args.ids if i not in doc["processed"]]}))
        return 0
    today = date.today()
    cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for message_id in args.ids:
        doc["processed"][message_id] = today.isoformat()
    doc["processed"] = {k: v for k, v in doc["processed"].items() if v >= cutoff}
    save_state(doc, args.state)
    print(json.dumps({"marked": len(args.ids), "total": len(doc["processed"])}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_parse = sub.add_parser("parse")
    p_parse.add_argument("--sender", required=True)
    p_parse.add_argument("--file", required=True)
    p_parse.add_argument("--date")
    p_batch = sub.add_parser("batch")
    p_batch.add_argument("--dir", required=True)
    p_batch.add_argument("--out", required=True)
    p_ingest = sub.add_parser("ingest")
    p_ingest.add_argument("--ids", nargs="+", required=True)
    p_ingest.add_argument("--dir", required=True)
    p_ingest.add_argument("--projects-dir", default="~/.claude/projects")
    p_ingest.add_argument("--max-age-hours", type=float, default=12.0)
    for name in ("unseen", "mark"):
        sub.add_parser(name).add_argument("--ids", nargs="+", required=True)
    args = parser.parse_args()
    args.state = STATE
    try:
        return run(args)
    except (ValueError, OSError) as exc:
        print(f"gmail_alerts: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
