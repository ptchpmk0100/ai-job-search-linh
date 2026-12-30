# Workflow Guide — What to Run, and When

This is the practical "what do I actually type" guide for Linh. It doesn't repeat what each
command does in depth — see `README.md`'s Commands table for that, and `ops/DAILY_PIPELINE.md`
for the daily pipeline's full procedure and troubleshooting. This file is about **cadence**:
daily vs. as-needed vs. one-time, and in what order.

All commands are typed in a Claude Code session opened inside this repo
(the TARGET working directory).

---

## When you request the daily digest

Run `/daily` only when you want the full pipeline. The systemd timer (`job-daily.timer`) is
disabled (2026-11-08); do not re-enable it unless Linh explicitly asks. It gathers new
postings (Gmail alerts, LinkedIn, freehire), scores them, and writes one page to Linh's Notion
`[LINH_DAILY_DIGEST_PAGE]` (falls back to `reports/daily/<date>.md` if Notion is unreachable).

**Strictly at most once per day** (German time, Europe/Berlin; resets at 00:00). Days without
a run are valid, with no automatic catch-up. A second `/daily`,
`--dry-run` or `systemctl start` on the same day is refused by `tools/daily_gate.py`. `/scrape`,
`/rank`, `/apply` and the other individual commands are not limited. Details: `ops/DAILY_PIPELINE.md`
section K.

**After a requested run:** open Linh's Notion `[LINH_DAILY_DIGEST_PAGE]`. If it's missing, see
`ops/DAILY_PIPELINE.md` section G.

## After a digest run — about 10 minutes

1. Open today's row in Linh's Notion digest (or `reports/daily/<date>.md`).
2. Read the blue summary callout, then the **Top picks** table (score 60+).
3. Read every ⚠ flag on a posting you care about — a Work-rights flag means the hours/duration
   need confirming before you'd actually be able to take the role.
4. Skim "Also scored today" and "Indeed leads" (unscored — check language/work-rights by hand).
5. Found something worth pursuing? → go to **"When you want to apply"** below.
6. Tick the `Read` checkbox on the Notion row.

## When you want to apply to something

1. `/apply <posting URL or pasted text>` — evaluates fit first, then drafts a tailored CV,
   cover letter, and motivational letter, compiles all three PDFs, and runs the verification
   checklist. Nothing is invented; gaps are shown, not papered over.
2. Review the output yourself. **You submit it** — the tool never sends an application.
3. `/notion-sync` or add the row by hand to move it into `[LINH_APPLICATIONS_DATABASE]` in
   `job_search_tracker.csv` (the digest never writes there itself).

## Before an interview

- `/interview` — builds a stage-specific prep pack from the actual submitted CV/cover letter,
  researches the company, maps likely questions to your real examples, and can run a mock
  interview.

## After you hear back (or don't)

- `/outcome` — record the result (interview stage, offer, rejection). Archives the submitted
  documents.
- `/outcome followup` — if an application has gone quiet (~10 days), drafts a short follow-up
  for you to review (never sends automatically).

## Keeping the pipeline fed manually (optional — `/daily` already does this every morning)

- `/scrape` — a one-off manual search if you don't want to wait for tomorrow's automatic run.
- `/rank` — batch-scores whatever `/scrape` found into a ranked shortlist. (This is the same
  step `/daily` runs automatically; you only need it by hand after a manual `/scrape`.)

## Weekly-ish housekeeping

- `/gmail-sync` — pulls status signals (interview invites, rejections, offers) out of Gmail and
  proposes tracker updates for you to approve.
- `/notion-sync` — pushes a live, read-only view of your whole pipeline to Notion (separate from
  the daily digest page).
- `/html-report` — regenerates the offline dashboard (`reports/`) from `job_search_tracker.csv`.
  Re-run after a batch of `/apply`/`/outcome` changes.

## Occasional — as your situation changes

- `/upskill` — shows which skill gaps show up most across tracked/ranked postings and builds a
  learning plan. Good to run between application bursts.
- `/expand` — re-scans your linked GitHub/portfolio/Scholar profiles for competencies to add.
- `/setup` — re-run after `/upskill` teaches you something new, or after enough real interview
  outcomes exist to recalibrate the fit framework.

## One-time / rare

- `/add-template` — register a different CV/cover-letter template.
- `/add-portal` — add a new job board's search skill for a different market.
- `/reset` — wipe profile data or generated documents. Destructive; make sure first.

## If a requested daily run looks broken

Don't debug by hand — go straight to `ops/DAILY_PIPELINE.md` section G ("Check that it ran and
fix problems"): `systemctl --user status job-daily.service`, the log in
`job_scraper/logs/daily-<date>.log`, and what each failure mode means (quota error, usage-limit
reset, partial source failure).

## Reference tool — not part of the job pipeline itself

- `/graphify query "<question>"` — ask the local code-knowledge graph about this repo's own
  tooling (`tools/*.py`, skill specs, command specs) instead of grepping files by hand. Built
  2026-10-31, scoped by `.graphifyignore` to infra only — it never touches your CVs, postings,
  tracker, or any personal data. After editing any tool/skill code, run
  `/graphify . --update` to keep it current (no API cost, local AST only).

---

## Quick reference table

| Command | Cadence | Purpose |
|---|---|---|
| `/daily` | only on explicit request, at most once per Berlin day | Full gather, rank, Notion digest and alerts; timer disabled |
| `/apply` | as needed | Evaluate fit + draft CV/cover/motivational letter for one posting |
| `/interview` | before an interview | Build prep pack, run mock interview |
| `/outcome` | after you hear back | Record result, archive documents, draft follow-ups |
| `/scrape` | optional, as needed | Manual one-off posting search |
| `/rank` | optional, as needed | Batch-score a manual `/scrape` batch |
| `/gmail-sync` | weekly-ish | Pull application-status signals from Gmail |
| `/notion-sync` | weekly-ish | Push live pipeline view to Notion |
| `/html-report` | weekly-ish | Regenerate the offline dashboard |
| `/upskill` | occasional | Skill-gap heatmap + learning plan |
| `/expand` | occasional | Pull new competencies from linked profiles |
| `/setup` | occasional | Rebuild/recalibrate the profile |
| `/add-template` | rare | Register a new CV/cover-letter template |
| `/add-portal` | rare | Add a new job-board search skill |
| `/reset` | rare | Wipe profile data or documents |
| `/graphify query "..."` | reference only | Ask the repo's own code/tooling knowledge graph |
