#!/usr/bin/env python3
"""Render one day's job digest as Notion-flavoured markdown, and print the page properties as JSON.

  python3 tools/digest_render.py --date YYYY-MM-DD [--run run.json] --body-out digest.md [--save-listed]

Reads job_scraper/seen_jobs.json (never through the conversation). Every title, company, location and
gap line is untrusted third-party text and is escaped before it reaches a table cell.

job_scraper/digest_listed.json is the digest's memory: every posting a page shows (and the identity of its
repost under another URL or title) is written there, and no later page lists it again. A posting stored
between two runs (for example by a manual /scrape) is listed once, on the next page, so nothing falls into
the gap. Without that file, every posting first seen before today counts as already shown. A posting that was
listed unscored and is scored later appears once more, in the scored tables, because the score is new.

run.json (written by /daily): {"sources": {"<portal>": {"status": "ok|failed|empty", "hits": N, "note": "..."}},
                               "notes": ["..."]}
"""

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlsplit

from level_rule import effective_above_level

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "job_scraper" / "seen_jobs.json"
LISTED = ROOT / "job_scraper" / "digest_listed.json"
LISTED_KEEP_DAYS = 90

STRONG_GOOD = 60
TOP_N = 5
CLOSING_DAYS = 7
STALE_DAYS = 60
FLAG_CHARS = 110  # table cells stay readable; the full gap text is in the bullets under the table
FIT_ORDER = {"high": 0, "medium": 1, "low": 2}
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def above_level(entry: dict) -> bool:
    return effective_above_level(entry)


def esc(value) -> str:
    """Make untrusted text safe inside a pipe-table cell."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text = text.replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("[", "(").replace("]", ")").replace("`", "'")
    text = re.sub(r"([*_~])", r"\\\1", text)
    # Notion turns a bare "3D.aero" or "alerts.py" into a link and ignores a backslash escape, so a
    # zero-width space after the dot stops it reading as a domain without changing how the text looks.
    return re.sub(r"(?<=\w)\.(?=[A-Za-z]{2,})", ".​", text)


def link(url) -> str:
    try:
        parts = urlsplit(str(url or ""))
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    return f"[Link]({quote(str(url), safe=':/?&=%#+@,;~-._')})"


def parse_day(value) -> date | None:
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def short(value, limit: int) -> str:
    """Shorten at a word boundary so a table cell never ends mid-word or inside an open bracket."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ;,:(-")
    if cut.count("(") > cut.count(")"):
        cut = cut.rsplit("(", 1)[0].rstrip(" ;,:-")
    return cut + "…"


def dup_mark(entry: dict) -> str:
    """Warning when scraping found a similar tracker row (a strong match is never stored)."""
    hint = entry.get("possible_duplicate")
    if not isinstance(hint, dict):
        return ""
    return "⚠ possible duplicate of tracker row: " + esc(short(
        f"{hint.get('company', '')} - {hint.get('role', '')} ({hint.get('status') or 'no status'})", FLAG_CHARS))


def flags(entry: dict, today: date) -> list[str]:
    marks = []
    deadline = parse_day(entry.get("deadline"))
    if deadline and today <= deadline <= today + timedelta(days=CLOSING_DAYS):
        marks.append("🔥 closes " + deadline.isoformat())
    if entry.get("location_verdict") == "FAIL":
        marks.append("⚠ outside Germany (outside your focus)")
    if entry.get("location_verdict") == "FLAG":
        marks.append("⚠ location")
    if entry.get("language_gate") == "FLAG":
        marks.append("⚠ language: " + esc(short(entry.get("language_note", ""), FLAG_CHARS)))
    gaps = entry.get("gaps") or []
    if gaps and str(gaps[0]).startswith("Work-rights FLAG:"):
        marks.append("⚠ " + esc(short(gaps[0], FLAG_CHARS)))
    if entry.get("guard") not in (None, "", "clean"):
        marks.append("⚠ posting flagged by guard")
    if above_level(entry):
        marks.append("⚠ above target level")
    posted = parse_day(entry.get("posted_date"))
    if posted and (today - posted).days > STALE_DAYS:
        marks.append(f"⚠ posted {posted.isoformat()}")
    dup = dup_mark(entry)
    if dup:
        marks.append(dup)
    return marks


def urgency_key(entry: dict, today: date):
    deadline = parse_day(entry.get("deadline"))
    soon = bool(deadline and today <= deadline <= today + timedelta(days=CLOSING_DAYS))
    return (1 if above_level(entry) else 0, -(entry.get("rank_score") or 0), 0 if soon else 1)


def table(header: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def ranked_row(i: int, e: dict, today: date) -> list[str]:
    return [
        str(i), str(e.get("rank_score", "")), esc(e.get("rank_verdict", "")), esc(e.get("posted_date") or "-"),
        esc(e.get("title")),
        esc(e.get("company")), esc(e.get("location")), german(e), esc(e.get("deadline") or "-"),
        "; ".join(flags(e, today)) or "-", link(e.get("url")),
    ]


RANKED_HEADER = ["#", "Score", "Verdict", "Posted", "Title", "Company", "Location", "German", "Deadline", "Flags", "Posting"]
RECENT_DAYS = 3
RECENT_HEADER = ["Posted", "Fit", "Title", "Company", "Location", "German", "Flags", "Posting"]
# language_signal.py classes: label shown, and the order within one posting day
LANGUAGE = {"german-plus": ("a plus / not needed", 0), "english": ("not mentioned (English ad)", 0),
            "unclear": ("unclear (German ad)", 1), "german-required": ("required", 3)}


def german(entry: dict) -> str:
    return LANGUAGE.get(entry.get("language_class"), ("not checked", 2))[0]


def german_order(entry: dict) -> int:
    return LANGUAGE.get(entry.get("language_class"), ("not checked", 2))[1]


_GENDER_TAG = re.compile(r"\(?\b(?:[mwfdxg]\s*[/|:*]\s*)+[mwfdxg]\b\)?|\bgn\b|\ball\s+genders\b|[:*]in\b", re.I)


def _norm(text) -> str:
    text = _GENDER_TAG.sub(" ", str(text or ""))
    return re.sub(r"[^a-z0-9]+", " ", text.lower().encode("ascii", "ignore").decode()).strip()


def identities(entry: dict) -> list[str]:
    """Every identity a posting answers to: its portal id, and company, title and city (a repost gets a new id)."""
    ids = []
    match = re.search(r"linkedin\.com/jobs/view/(\d+)$", posting_url(entry))
    if match:
        ids.append("sig:li:" + match.group(1))
    city = _norm(str(entry.get("location") or "").split(",")[0])
    ids.append("sig:ct:" + "|".join((_norm(entry.get("company")), _norm(entry.get("title")), city)))
    return ids


def shown_before(key: str, entry: dict, today: date, listed: dict | None) -> bool:
    """Whether an earlier page already listed this posting (a rerun on the same day does not count)."""
    iso = today.isoformat()
    if listed is None:
        return str(entry.get("first_seen") or "") < iso
    for ident in [key, *identities(entry)]:
        when = listed.get(ident)
        if when is not None and str(when) < iso:
            return True
    return False


def remember(listed: dict | None, key: str, entry: dict, today: date, scored: bool = False) -> None:
    if listed is None:
        return
    iso = today.isoformat()
    for ident in [key, *identities(entry)]:
        listed.setdefault(ident, iso)
    if scored:
        listed.setdefault("scored:" + key, iso)


def recent(entries: dict, today: date, keys: set | None = None) -> list[dict]:
    """Open target-level postings (among `keys`) dated within the last RECENT_DAYS days, newest first."""
    rows = []
    for key, e in entries.items():
        if keys is not None and key not in keys:
            continue
        posted = parse_day(e.get("posted_date"))
        if (posted and 0 <= (today - posted).days <= RECENT_DAYS and e.get("status") in ("ranked", "new", "unreachable")
                and not e.get("snippet_only") and not above_level(e) and e.get("location_verdict") != "FAIL"):
            rows.append(e)
    rows.sort(key=lambda e: (german_order(e), -(e.get("rank_score") or 0), FIT_ORDER.get(e.get("fit"), 3),
                             str(e.get("title") or "").casefold()))
    rows.sort(key=lambda e: str(e.get("posted_date")), reverse=True)
    return rows

COMPACT_HEADER = ["Title", "Company", "Location", "German", "Link"]
EXCLUDED_HEADER = ["Title", "Company", "Location", "Reason", "Link"]
NUMBER_WORDS = {
    "no": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def posting_url(entry: dict) -> str:
    """Return the stable public URL used in compact visibility tables."""
    url = str(entry.get("url") or "")
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    host = (parts.hostname or "").lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        match = re.search(r"(?:^|-)(\d+)$", parts.path.rstrip("/").rsplit("/", 1)[-1])
        if match:
            return f"https://www.linkedin.com/jobs/view/{match.group(1)}"
    return url


def compact_cell(entry: dict, field: str, limit: int) -> str:
    value = re.sub(r"\s+", " ", str(entry.get(field) or "")).strip()
    return esc(short(value, limit - 1) if len(value) > limit else value)


def excluded_reason(entry: dict) -> str:
    reason = entry.get("reason") or entry.get("skip_reason")
    if reason:
        return str(reason).replace("_", "-")
    text = str(entry.get("title") or "")
    if re.search(r"pflichtpraktik|mandatory internship", text, re.I):
        return "mandatory-internship-only"
    if re.search(r"werkstudent|working student|studentische[rn]?\s+(?:hilfskraft|mitarbeiter)|student\s+assistant", text, re.I):
        return "working-student-only"
    return "role-type choice"


def compact_row(entry: dict, *, mark_above: bool = False) -> list[str]:
    title = compact_cell(entry, "title", 70)
    if mark_above and above_level(entry):
        title += " ⚠ above target level"
    return [title, compact_cell(entry, "company", 35), compact_cell(entry, "location", 30),
            link(posting_url(entry))]


def excluded_row(entry: dict) -> list[str]:
    row = compact_row(entry)
    return row[:3] + [esc(excluded_reason(entry)), row[3]]


def _count_from_note(note: str) -> int:
    match = re.search(
        r"\b(\d+|no|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b"
        r"[^.;]*\bexcluded by watchlist\b",
        str(note or ""), re.I,
    )
    if not match:
        return 0
    value = match.group(1).lower()
    return int(value) if value.isdigit() else NUMBER_WORDS[value]


def _as_posting_list(value) -> list[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        for key in ("postings", "links", "rows"):
            if isinstance(value.get(key), list):
                return [item for item in value[key] if isinstance(item, dict)]
    return []


def watchlist_exclusions(run: dict) -> tuple[list[dict], int]:
    """Return linked watchlist exclusions and the additional count whose links were not retained."""
    linked = _as_posting_list(run.get("watchlist_excluded"))
    root = run.get("watchlist_excluded")
    root_total = root.get("count") if isinstance(root, dict) else None
    missing = max(0, int(root_total) - len(linked)) if isinstance(root_total, int) else 0

    for name, source in run.get("sources", {}).items():
        if not (name == "watchlist" or name.startswith("watchlist:")) or not isinstance(source, dict):
            continue
        rows = _as_posting_list(source.get("excluded_postings") or source.get("excluded_links"))
        linked.extend(rows)
        excluded = source.get("excluded")
        if isinstance(excluded, dict):
            total = sum(value for value in excluded.values() if isinstance(value, int))
            missing += max(0, total - len(rows))
        elif isinstance(excluded, int):
            missing += max(0, excluded - len(rows))
        elif not rows:
            missing += _count_from_note(source.get("note", ""))

    unique = []
    seen = set()
    for row in linked:
        identity = posting_url(row) or (str(row.get("title")), str(row.get("company")))
        if identity in seen:
            continue
        seen.add(identity)
        unique.append(row)
    return unique, missing


def new_pool(entries: dict, today: date, listed: dict | None) -> dict:
    """Postings no earlier page has listed, one per identity (a repost under another URL or title is the same one).

    `unreachable` postings (page could not be fetched) are listed once like any other and stay in the state file
    until they are fetched and scored.
    """
    pool, claimed = {}, set()
    for key, e in sorted(entries.items(), key=lambda kv: (str(kv[1].get("first_seen") or ""), kv[0])):
        if e.get("status") not in ("new", "unreachable", "ranked"):
            continue
        if shown_before(key, e, today, listed):
            continue
        sigs = identities(e)
        if claimed.intersection(sigs):
            continue
        claimed.update(sigs)
        pool[key] = e
    return pool


def scored_today(entries: dict, today: date, listed: dict | None) -> dict:
    """Postings scored today whose score no earlier page has shown, one per identity."""
    iso, rows, claimed = today.isoformat(), {}, set()
    for key, e in entries.items():
        if e.get("status") != "ranked":
            continue
        if listed is None:
            if e.get("rank_date") != iso:
                continue
        elif str(listed.get("scored:" + key, iso)) < iso:
            continue
        sigs = identities(e)
        if claimed.intersection(sigs):
            continue
        claimed.update(sigs)
        rows[key] = e
    return rows


def visibility_sections(entries: dict, today: date, run: dict, listed: dict | None = None,
                        skip: set | None = None, scored_above: list | None = None) -> str:
    """Render the compact tables that keep every posting visible in a daily digest.

    `listed` ({key: date}) is updated with the postings shown here; None means first-seen-today only. `skip` holds
    keys another table of the same page already shows.
    """
    skip = skip or set()
    pool = [(k, e) for k, e in new_pool(entries, today, listed).items()
            if k not in skip and e.get("status") in ("new", "unreachable")]
    for key, e in pool:
        remember(listed, key, e, today)
    order = lambda e: (FIT_ORDER.get(e.get("fit"), 3), german_order(e), str(e.get("title") or "").casefold(),  # noqa: E731
                       str(e.get("company") or "").casefold())
    deferred = sorted((e for _, e in pool if not above_level(e)), key=order)
    outside_focus = sorted([e for _, e in pool if above_level(e)] + list(scored_above or []), key=order)
    stored_excluded = []
    for k, e in entries.items():
        if (e.get("status") == "skipped" and e.get("first_seen") == today.isoformat()
                and excluded_reason(e) in ("working-student-only", "mandatory-internship-only")
                and not shown_before(k, e, today, listed)):
            stored_excluded.append(e)
            remember(listed, k, e, today)
    watchlist_linked, watchlist_missing = watchlist_exclusions(run)

    seen_urls = {posting_url(e) for e in stored_excluded if posting_url(e)}
    linked_extra = [e for e in watchlist_linked if not posting_url(e) or posting_url(e) not in seen_urls]
    excluded = stored_excluded + linked_extra
    excluded.sort(key=lambda e: (excluded_reason(e), str(e.get("title") or "").casefold()))
    total_excluded = len(excluded) + watchlist_missing

    sections = [f"## Not scored yet ({len(deferred)})"]
    sections.append(table(COMPACT_HEADER, [compact_row(e)[:3] + [german(e), compact_row(e)[3]] for e in deferred])
                    if deferred else "No postings are waiting to be scored.")
    if outside_focus:
        sections.append(f"## Outside your focus ({len(outside_focus)})")
        sections.append("Senior, lead, head, director, partner and manager titles asking for several years of "
                        "experience. They are not scored; the links stay here so you can still look.")
        sections.append(table(EXCLUDED_HEADER, [compact_row(e)[:3] + ["above target level", compact_row(e)[3]]
                                                for e in outside_focus]))
    sections.append(f"## Excluded by your role-type choice ({total_excluded})")
    if excluded:
        sections.append(table(EXCLUDED_HEADER, [excluded_row(e) for e in excluded]))
    elif not watchlist_missing:
        sections.append("No postings were excluded by the selected role types.")
    if watchlist_missing:
        noun = "exclusion was" if watchlist_missing == 1 else "exclusions were"
        sections.append(f"{watchlist_missing} additional watchlist {noun} recorded without links in the run record.")
    return "\n\n".join(sections) + "\n"


def build(entries: dict, today: date, run: dict, listed: dict | None = None) -> tuple[str, dict]:
    iso = today.isoformat()
    pool = new_pool(entries, today, listed)
    scored = scored_today(entries, today, listed)
    ranked = list(scored.values())
    # Scored but above Linh's level (the scorer saw it in the full text): outside the focus, never a top pick.
    scored_above = [e for e in ranked if above_level(e)]
    shortlist = sorted((e for e in ranked if not above_level(e)), key=lambda e: urgency_key(e, today))
    leads = sorted((e for e in entries.values() if e.get("snippet_only") and e.get("first_seen") == iso),
                   key=lambda e: (1 if above_level(e) else 0, FIT_ORDER.get(e.get("fit"), 3)))
    closing_all = sorted(
        ((k, e) for k, e in entries.items()
         if e.get("status") in ("ranked", "new") and not e.get("snippet_only")
         and (d := parse_day(e.get("deadline"))) and today <= d <= today + timedelta(days=CLOSING_DAYS)),
        key=lambda kv: kv[1]["deadline"],
    )
    # A deadline is a reminder, not a second listing: only postings an earlier page already showed come back here.
    closing = [e for _, e in closing_all]
    closing_reminders = [e for k, e in closing_all if shown_before(k, e, today, listed)]
    new_today = [e for e in entries.values() if e.get("first_seen") == iso]
    repeats = sum(1 for k, e in entries.items() if e.get("first_seen") == iso and k not in pool
                  and e.get("status") in ("new", "unreachable", "ranked"))
    strong_good = [e for e in shortlist if (e.get("rank_score") or 0) >= STRONG_GOOD]
    sources = run.get("sources", {})
    failed = [name for name, s in sources.items() if s.get("status") == "failed"]
    empty = [name for name, s in sources.items() if s.get("status") == "empty"]
    run_status = "failed" if sources and len(failed) == len(sources) else ("partial" if failed else "ok")

    top = shortlist[0] if shortlist else None
    top_pick = f"{top['title']} - {top['company']} ({top.get('rank_score')})" if top else ""

    body = []
    summary = (
        f"<callout icon=\"📬\" color=\"blue_bg\">\n"
        f"{len(new_today)} new postings seen, {len(ranked)} scored, {len(strong_good)} scored {STRONG_GOOD} or higher, "
        f"{len(leads)} Indeed leads to check by hand, {len(closing)} closing within {CLOSING_DAYS} days. "
        f"Each posting is listed once, on the first page that shows it"
        + (f"; {repeats} found again today as a repost of a listed posting were left out" if repeats else "")
        + f". Triage scores come from posting text and the profile only; /apply re-evaluates before anything is drafted.\n"
        f"</callout>"
    )
    body.append(summary)
    if failed or empty:
        body.append("<callout icon=\"⚠️\" color=\"yellow_bg\">\nSource problems: "
                    + "; ".join([f"{esc(n)} failed" for n in failed] + [f"{esc(n)} returned nothing" for n in empty])
                    + "\n</callout>")

    scored_keys = set(scored)
    fresh = recent(entries, today, {k for k in pool if k not in scored_keys})
    body.append(f"## Posted in the last {RECENT_DAYS} days ({len(fresh)})")
    if fresh:
        since = (today - timedelta(days=RECENT_DAYS)).isoformat()
        body.append(f"New postings dated {since} or later that this page lists for the first time, newest first; "
                    "within a day, those that do not require German come first. German column: read from the "
                    "posting text, so check it before you apply. Scored postings are in Top picks and Also scored, "
                    "never listed twice.")
        body.append(table(RECENT_HEADER, [[
            esc(e.get("posted_date")), esc(e.get("rank_verdict") or e.get("fit")),
            compact_cell(e, "title", 70), compact_cell(e, "company", 35), compact_cell(e, "location", 30), german(e),
            "; ".join(flags(e, today)) or "-", link(posting_url(e))] for e in fresh]))
    else:
        body.append("No new posting dated in this window.")

    body.append("## Top picks")
    body.append(table(RANKED_HEADER, [ranked_row(i, e, today) for i, e in enumerate(shortlist[:TOP_N], 1)])
                if shortlist else "No scored postings today.")
    for e in shortlist[:TOP_N]:
        points = [f"**{esc(e.get('title'))} - {esc(e.get('company'))}**"]
        points += [f"- Strength: {esc(s)}" for s in (e.get("strengths") or [])[:3]]
        points += [f"- Gap: {esc(g)}" for g in (e.get("gaps") or [])[:3]]
        body.append("\n".join(points))

    if closing_reminders:
        body.append("## Closing within 7 days (reminder)")
        body.append("These were listed on an earlier page and close soon. A new posting that closes soon is marked "
                    "🔥 in its own row instead.")
        body.append(table(["Deadline", "Title", "Company", "Posting"],
                          [[esc(e["deadline"]) + " 🔥", esc(e.get("title")), esc(e.get("company")), link(e.get("url"))]
                           for e in closing_reminders]))
    rest = shortlist[TOP_N:]
    if rest:
        body.append("## Also scored today")
        body.append(table(RANKED_HEADER, [ranked_row(i, e, today) for i, e in enumerate(rest, TOP_N + 1)]))
    if leads:
        body.append("## Indeed leads (not scored)")
        body.append("These come from alert emails only. Indeed does not allow automated page fetches, so nothing here "
                    "has been read in full or checked against the work-rights and language gates. Open the link first.")
        body.append(table(["Fit hint", "Title", "Company", "Location", "Posted", "Posting"],
                          [[esc(e.get("fit", "")), esc(e.get("title")) + (" " + dup_mark(e) if dup_mark(e) else ""),
                            esc(e.get("company")), esc(e.get("location")),
                            esc(e.get("posted_date") or "unknown"), link(e.get("url"))] for e in leads]))

    shown = set(scored_keys) | {k for k, e in pool.items() if e in fresh or e.get("snippet_only")}
    for key in scored_keys:
        remember(listed, key, entries[key], today, scored=True)
    for key, e in pool.items():
        if key in shown:
            remember(listed, key, e, today)
    body.append(visibility_sections(entries, today, run, listed, skip=shown, scored_above=scored_above).rstrip())
    body.append("## Source health")
    if sources:
        body.append(table(["Source", "Status", "Hits", "Note"],
                          [[esc(n), esc(s.get("status")), str(s.get("hits", "")), esc(s.get("note", ""))]
                           for n, s in sorted(sources.items())]))
    else:
        body.append("No run summary was supplied.")
    for note in run.get("notes", []):
        body.append(f"- {esc(note)}")

    listed_rows = "\n".join(body).count("[Link](")
    body.insert(1, f"This page lists {listed_rows} postings, each once ({len(new_today)} new in the run; "
                   "the rest were scored today for the first time or were stored between runs).")
    notion_sources = []
    if sources.get("linkedin-search", {}).get("status") != "failed" and "linkedin-search" in sources:
        notion_sources.append("linkedin-search")
    if sources.get("web-search", {}).get("status") != "failed" and "web-search" in sources:
        notion_sources.append("web-search")
    if any(name == "watchlist" or name.startswith("watchlist:")
           for name, source in sources.items() if source.get("status") != "failed"):
        notion_sources.append("watchlist")

    props = {
        "name": f"{iso} {WEEKDAYS[today.weekday()]}",
        "date": iso,
        "new_postings": len(new_today),
        "strong_good": len(strong_good),
        "closing_within_7_days": len(closing),
        "top_pick": top_pick,
        "sources": notion_sources,
        "run_status": run_status,
    }
    return "\n\n".join(body) + "\n", props


MIGRATED = "_migrated"


def load_listed(path: Path, today: date, entries: dict) -> dict:
    """What earlier pages showed: posting keys, repost identities ("sig:") and scored marks ("scored:").

    With no file, or a file written before the repost identities existed (no migration marker), every posting
    first seen before today counts as shown and every posting scored before today as scored. This runs once.
    """
    iso = today.isoformat()
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        listed = {}
    cutoff = (today - timedelta(days=LISTED_KEEP_DAYS)).isoformat()
    listed = {k: v for k, v in listed.items() if str(v) >= cutoff or k == MIGRATED}
    if MIGRATED not in listed:
        for key, e in entries.items():
            seen_on = str(e.get("first_seen") or "")
            if seen_on and seen_on < iso:
                for ident in [key, *identities(e)]:
                    listed.setdefault(ident, seen_on)
            if e.get("status") == "ranked" and str(e.get("rank_date") or iso) < iso:
                listed.setdefault("scored:" + key, str(e.get("rank_date")))
        listed[MIGRATED] = iso
    return listed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", required=True)
    parser.add_argument("--state", type=Path, default=STATE,
                        help="job state file (default: job_scraper/seen_jobs.json)")
    parser.add_argument("--run", type=Path)
    parser.add_argument("--body-out", type=Path, required=True)
    parser.add_argument("--visibility-only", action="store_true",
                        help="write only the two compact visibility sections")
    parser.add_argument("--log", type=Path, help="append one JSON line per run (counts and per-source health)")
    parser.add_argument("--listed", type=Path, default=LISTED, help="file remembering the unscored postings shown")
    parser.add_argument("--save-listed", action="store_true",
                        help="remember what this page showed (leave out on a dry run)")
    args = parser.parse_args()
    try:
        today = datetime.strptime(args.date, "%Y-%m-%d").date()
        entries = {}
        if args.state.exists():
            entries = json.loads(args.state.read_text(encoding="utf-8")).get("seen", {})
        run = json.loads(args.run.read_text(encoding="utf-8")) if args.run else {}
        listed = load_listed(args.listed, today, entries)
        body, props = build(entries, today, run, listed)
        if args.visibility_only:
            body = visibility_sections(entries, today, run)
        if args.save_listed:
            args.listed.parent.mkdir(parents=True, exist_ok=True)
            args.listed.write_text(json.dumps(listed, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(f"digest_render: {exc}", file=sys.stderr)
        return 1
    args.body_out.parent.mkdir(parents=True, exist_ok=True)
    args.body_out.write_text(body, encoding="utf-8")
    if args.log:
        args.log.parent.mkdir(parents=True, exist_ok=True)
        record = {"logged_at": datetime.now().astimezone().isoformat(timespec="seconds"), **props,
                  "source_health": run.get("sources", {})}
        with args.log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(props, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
