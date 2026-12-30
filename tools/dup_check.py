#!/usr/bin/env python3
"""Duplicate-application checker: has this job already been through the pipeline?

The tracker (`job_search_tracker.csv`) is the single record of every job that
was drafted, applied for, answered or closed. This tool compares one posting
(company, role title, URL) against every tracker row and reports where in the
pipeline the earlier application stands. It only reads; it never edits the
tracker, `seen_jobs.json` or any other file.

Match layers, strongest first:

  url       the posting URL or its portal job id equals the URL of a tracker row
            (a URL shared by several rows is a listing page and never counts)
  exact     same company and same role title after normalisation
  strong    same company (legal suffixes ignored) and the same role in other
            words: one title contains the other, or the word overlap is high
  related   a company name that contains the other ("Example Mobility" and
            "Example Mobility North America") needs a near-identical title
  possible  similar enough that Linh should look, not enough to block

Verdicts: `none`, `possible`, `strong`. `exact`, `url` and `strong` matches all
give the verdict `strong`: /apply stops on it. `possible` only warns.

Exit codes: 0 none, 1 possible, 2 strong, 3 unusable input or tracker.

Usage:
  python3 tools/dup_check.py --company "Acme GmbH" --role "Robotics Intern" --url https://...
  python3 tools/dup_check.py --company "Acme GmbH" --role "Robotics Intern" --json
  python3 tools/dup_check.py --audit        # pairs of tracker rows that look like the same job
"""

import argparse
import csv
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "job_search_tracker.csv"

# Where each status sits in the pipeline, in words Linh can act on.
STAGES = {
    "drafted": "Drafted: CV and letter written, not submitted yet",
    "applied": "Applied: submitted, no answer recorded yet",
    "interview": "Interview stage",
    "offer": "Offer received",
    "hired": "Hired",
    "rejected": "Closed: rejected",
    "no_response": "Closed: no response",
    "offer_declined": "Closed: offer declined",
    "withdrawn": "Closed: withdrawn",
}
# Legacy space spellings are the same statuses (see /outcome "Tracker status vocabulary").
STATUS_ALIASES = {"no response": "no_response", "offer declined": "offer_declined"}

COMPANY_FILLER = {
    "gmbh", "ag", "se", "kg", "kgaa", "co", "mbh", "ug", "ev", "group", "gruppe", "holding",
    "inc", "ltd", "llc", "corp", "corporation", "plc", "sa", "nv", "bv", "the", "and", "und",
}
TITLE_STOP = {
    "and", "und", "the", "der", "die", "das", "for", "fur", "fuer", "im", "in", "of", "with", "mit",
    "zur", "zum", "von", "bei", "ab", "an", "at", "a", "to", "or", "oder", "as", "am", "bereich",
    "gn", "all", "genders", "divers", "diverse",
    "januar", "februar", "maerz", "april", "mai", "juni", "juli", "august", "september", "oktober",
    "november", "dezember", "january", "february", "march", "may", "june", "july", "october",
    "december",
}
STRONG_SIM = 0.8
POSSIBLE_SIM = 0.55
IDENTICAL_TITLE_MIN_CHARS = 50  # an identical title this long, at another company name, is worth a look
IDENTICAL_TITLE_MIN_TOKENS = 4

_GERMAN = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "ae", "Ö": "oe", "Ü": "ue", "ß": "ss"})
_ID_PARAMS = {"id", "jk", "jobid", "job_id", "gh_jid", "currentjobid", "reqid", "req_id", "jid"}
_ID_PATTERNS = [
    re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),  # UUID (Personio, Teamtailor)
    re.compile(r"(?<![0-9a-f])[0-9a-f]{32,40}(?![0-9a-f])"),                      # hash ids (SuccessFactors-style)
    re.compile(r"\d{5,}"),                                                          # numeric ids (LinkedIn, Workday)
]


def fold(text) -> str:
    """Lowercase ASCII with German transliteration, so 'Besäumen' equals 'Besaeumen'."""
    text = str(text or "").translate(_GERMAN)
    text = unicodedata.normalize("NFKD", text)
    return text.encode("ascii", "ignore").decode("ascii").lower()


def ident(text) -> str:
    """Case- and punctuation-blind identity that keeps non-Latin letters (fold() would erase them)."""
    text = unicodedata.normalize("NFC", str(text or "").casefold())
    return "".join(c for c in text if c.isalnum() or unicodedata.category(c).startswith("M"))


def lossy(text) -> bool:
    """True when fold() would erase letters (Devanagari, CJK, Cyrillic): tokens would under-identify the text."""
    return any(c.isalpha() and not fold(c) for c in str(text or ""))


def tokens(text, drop: set[str]) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", fold(text)) if t and len(t) > 1 and t not in drop]


def company_tokens(company) -> frozenset[str]:
    return frozenset(tokens(company, COMPANY_FILLER))


def title_tokens(role) -> frozenset[str]:
    return frozenset(
        t for t in tokens(role, TITLE_STOP) if not re.fullmatch(r"(19|20)\d\d", t)
    )


def title_ids(role) -> set[str]:
    """Requisition-like numbers inside a title ('ID 2606'); years do not count."""
    return {n for n in re.findall(r"\d{4,}", fold(role)) if not re.fullmatch(r"(19|20)\d\d", n)}


def canonical_status(value) -> str:
    status = str(value or "").strip().lower()
    return STATUS_ALIASES.get(status, status)


# --- URLs -------------------------------------------------------------------

def _domain(host: str) -> str:
    labels = [p for p in host.lower().split(".") if p and p != "www"]
    return ".".join(labels[-2:]) if len(labels) >= 2 else ".".join(labels)


def url_parts(url) -> tuple[str, str, set[str]] | None:
    """(domain, canonical form without tracking noise, set of job ids) or None."""
    text = str(url or "").strip()
    if not text:
        return None
    parsed = urlsplit(text if "://" in text else "https://" + text)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
        return None
    path = parsed.path.rstrip("/")
    params = [(k.lower(), v) for k, v in parse_qsl(parsed.query) if k.lower() in _ID_PARAMS]
    ids = set()
    haystack = fold(path) + " " + " ".join(v for _, v in params)
    for pattern in _ID_PATTERNS:
        ids.update(pattern.findall(haystack.lower()))
    canon = parsed.netloc.lower().removeprefix("www.") + path.lower()
    if params:
        canon += "?" + "&".join(f"{k}={v}" for k, v in sorted(params))
    return _domain(parsed.netloc), canon, ids


# --- Tracker ----------------------------------------------------------------

@dataclass
class Row:
    line: int
    company: str
    role: str
    status: str
    date: str = ""
    channel: str = ""
    deadline: str = ""
    source: str = ""
    cv_file: str = ""
    cover_letter_file: str = ""
    shared_url: bool = False
    c_tokens: frozenset = field(default_factory=frozenset)
    t_tokens: frozenset = field(default_factory=frozenset)


def load_rows(path: Path = TRACKER) -> list[Row]:
    """Tracker rows with a company or role. A missing file is an empty tracker."""
    if not Path(path).is_file():
        return []
    rows = []
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        for index, rec in enumerate(csv.DictReader(fh), start=2):
            company, role = (rec.get("company") or "").strip(), (rec.get("role") or "").strip()
            if not company and not role:
                continue
            rows.append(Row(
                line=index, company=company, role=role,
                status=canonical_status(rec.get("status")),
                date=(rec.get("date") or "").strip(), channel=(rec.get("channel") or "").strip(),
                deadline=(rec.get("deadline") or "").strip(), source=(rec.get("source") or "").strip(),
                cv_file=(rec.get("cv_file") or "").strip(),
                cover_letter_file=(rec.get("cover_letter_file") or "").strip(),
                c_tokens=company_tokens(company), t_tokens=title_tokens(role),
            ))
    counts: dict[str, int] = {}
    for row in rows:
        parts = url_parts(row.source)
        if parts:
            counts[parts[1]] = counts.get(parts[1], 0) + 1
    for row in rows:
        parts = url_parts(row.source)
        row.shared_url = bool(parts and counts[parts[1]] > 1)
    return rows


# --- Matching ---------------------------------------------------------------

def company_relation(a: frozenset, b: frozenset) -> str:
    if not a or not b:
        return "different"
    if a == b:
        return "same"
    if a < b or b < a:
        return "related"
    return "different"


def title_relation(a: frozenset, b: frozenset) -> str:
    if not a or not b:
        return "different"
    if a == b:
        return "identical"
    inter = len(a & b)
    if min(len(a), len(b)) >= 3 and inter == min(len(a), len(b)):
        return "contained"
    # Word overlap only: a character-level ratio rates "software engineering" and
    # "machine learning" as alike, which is how a different role became a "duplicate".
    sim = inter / len(a | b)
    if sim >= STRONG_SIM:
        return "very_similar"
    if sim >= POSSIBLE_SIM:
        return "similar"
    return "different"


@dataclass
class Match:
    verdict: str          # strong | possible
    match_type: str       # url | exact | strong | related | possible
    reason: str
    row: Row

    def to_dict(self, root: Path = ROOT) -> dict:
        row = self.row
        stage = STAGES.get(row.status, f"Status '{row.status or 'empty'}' (not in the status vocabulary)")
        files = {}
        for label, rel in (("cv_file", row.cv_file), ("cover_letter_file", row.cover_letter_file)):
            if rel:
                files[label] = {"path": rel, "exists": (root / rel).is_file()}
        return {
            "verdict": self.verdict, "match_type": self.match_type, "reason": self.reason,
            "tracker_line": row.line, "company": row.company, "role": row.role,
            "status": row.status, "stage": stage, "date": row.date, "channel": row.channel,
            "deadline": row.deadline, "source": row.source, "files": files,
        }


def compare(company, role, url, row: Row) -> Match | None:
    """The strongest match between one posting and one tracker row, or None."""
    mine = url_parts(url)
    theirs = url_parts(row.source)
    if mine and theirs and not row.shared_url and mine[0] == theirs[0]:
        if mine[1] == theirs[1] and (mine[2] or mine[1].count("/") >= 2):
            return Match("strong", "url", "same posting URL", row)
        if mine[2] & theirs[2]:
            return Match("strong", "url", f"same job id {sorted(mine[2] & theirs[2])[0]} on {mine[0]}", row)

    c_rel = company_relation(company_tokens(company), row.c_tokens)
    if lossy(company) or lossy(row.company):
        c_rel = "same" if ident(company) == ident(row.company) else "different"
    mine_t, theirs_t = title_tokens(role), row.t_tokens
    t_rel = title_relation(mine_t, theirs_t)
    if lossy(role) or lossy(row.role):
        t_rel = "identical" if ident(role) == ident(row.role) else "different"
    ids_a, ids_b = title_ids(role), title_ids(row.role)
    id_conflict = bool(ids_a and ids_b and not (ids_a & ids_b))

    verdict = match_type = reason = None
    if ident(role) and ident(company) == ident(row.company) and ident(role) == ident(row.role):
        verdict, match_type, reason = "strong", "exact", "same company and same role title"
    elif c_rel == "same":
        if t_rel in ("identical", "contained", "very_similar"):
            verdict, match_type = "strong", "strong"
            reason = {"identical": ("same company (names differ only by a legal suffix), same role title"
                                    if fold(role) == fold(row.role)
                                    else "same company, same role words in another order or spelling"),
                      "contained": "same company, one title contains the other",
                      "very_similar": "same company, role title nearly identical"}[t_rel]
        elif t_rel == "similar":
            verdict, match_type, reason = "possible", "possible", "same company, similar role title"
    elif c_rel == "related":
        if t_rel == "identical":
            verdict, match_type, reason = "strong", "related", "company name contains the other, same role title"
        elif t_rel in ("contained", "very_similar"):
            verdict, match_type, reason = "possible", "related", "company name contains the other, similar role title"
    elif (t_rel == "identical" and len(mine_t) >= IDENTICAL_TITLE_MIN_TOKENS
          and len(fold(role).strip()) >= IDENTICAL_TITLE_MIN_CHARS):
        verdict, match_type, reason = "possible", "possible", "identical long role title under a different company name"

    if verdict is None:
        return None
    if id_conflict and verdict == "strong":
        verdict, reason = "possible", reason + "; but the requisition numbers differ"
    return Match(verdict, match_type, reason, row)


def check(company, role, url="", rows: list[Row] | None = None, tracker: Path = TRACKER) -> list[Match]:
    """All matches for one posting, strong ones first, then by tracker line."""
    rows = load_rows(tracker) if rows is None else rows
    found = [m for row in rows if (m := compare(company, role, url, row))]
    found.sort(key=lambda m: (m.verdict != "strong", m.row.line))
    return found


def hint(match: Match) -> dict:
    """The short form stored on a scraped entry: enough for the digest to name the row."""
    return {"company": match.row.company, "role": match.row.role, "status": match.row.status,
            "match_type": match.match_type}


def verdict_of(matches: list[Match]) -> str:
    if any(m.verdict == "strong" for m in matches):
        return "strong"
    return "possible" if matches else "none"


def audit(rows: list[Row]) -> list[tuple[Match, Row]]:
    """Pairs of tracker rows that look like the same job (earlier row first)."""
    pairs = []
    for i, later in enumerate(rows):
        for earlier in rows[:i]:
            m = compare(later.company, later.role, later.source, earlier)
            if m:
                pairs.append((m, later))
    return pairs


# --- CLI --------------------------------------------------------------------

def render_text(company, role, url, matches: list[Match]) -> str:
    verdict = verdict_of(matches)
    if verdict == "none":
        return f"NO DUPLICATE: nothing in the tracker matches {company} - {role}."
    head = ("STOP - ALREADY IN THE PIPELINE" if verdict == "strong"
            else "WARNING - POSSIBLE DUPLICATE")
    lines = [f"{head}: {company} - {role}"]
    for m in matches:
        d = m.to_dict()
        lines.append(f"- [{d['match_type']}] {d['reason']}")
        lines.append(f"  tracker line {d['tracker_line']}: {d['company']} - {d['role']}")
        lines.append(f"  pipeline stage: {d['stage']} (status `{d['status'] or 'empty'}`, row dated {d['date'] or 'unknown'})")
        for label, info in d["files"].items():
            lines.append(f"  {label}: {info['path']} ({'on disk' if info['exists'] else 'not on disk'})")
    return "\n".join(lines)


def _utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8")


def main() -> int:
    _utf8()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--company")
    ap.add_argument("--role")
    ap.add_argument("--url", default="")
    ap.add_argument("--tracker", type=Path, default=TRACKER)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--audit", action="store_true", help="list tracker rows that duplicate an earlier row")
    args = ap.parse_args()

    try:
        rows = load_rows(args.tracker)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        print(f"cannot read tracker {args.tracker}: {exc}", file=sys.stderr)
        return 3

    if args.audit:
        pairs = audit(rows)
        if args.json:
            print(json.dumps([{"later": {"line": later.line, "company": later.company, "role": later.role},
                               "earlier": m.to_dict()} for m, later in pairs], ensure_ascii=False, indent=2))
        else:
            for m, later in pairs:
                print(f"[{m.verdict}/{m.match_type}] line {later.line} ({later.status}) {later.company} - {later.role}")
                print(f"    looks like line {m.row.line} ({m.row.status}) {m.row.company} - {m.row.role}: {m.reason}")
            print(f"{len(pairs)} pair(s) in {len(rows)} tracker rows")
        return 2 if any(m.verdict == "strong" for m, _ in pairs) else (1 if pairs else 0)

    if not args.company or not args.role:
        ap.error("give --company and --role (and --url when known), or --audit")
    matches = check(args.company, args.role, args.url, rows=rows)
    verdict = verdict_of(matches)
    if args.json:
        print(json.dumps({"verdict": verdict, "company": args.company, "role": args.role,
                          "matches": [m.to_dict() for m in matches]}, ensure_ascii=False, indent=2))
    else:
        print(render_text(args.company, args.role, args.url, matches))
    return {"none": 0, "possible": 1, "strong": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
