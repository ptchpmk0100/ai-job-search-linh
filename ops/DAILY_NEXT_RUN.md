# /daily: what to check on the next run, and the open ideas

Written 2026-11-04 after the run of that day failed to do its job. Read `ops/DAILY_COST_NOTES.md` for the history and the numbers before this one.

## 1. What happened on 2026-11-04

1. The timer run started at 11:16:37 (not the usual 06:45) and finished at about 11:19 with `run_status: partial`.
2. The digest said `2 new, 0 scored 60+, nothing scored`.
3. All 3 scorer agents were denied Bash on every call. The denied forms were compound or absolute-path commands:
   1. `D=/tmp/...; python3 tools/fetch_page.py ... | head -5`
   2. `cd /home/... && python3 tools/fetch_page.py ...`
   3. `echo "SP=$SCRATCHPAD"; ...`
   4. `bun run .agents/skills/<portal>/cli/src/cli.ts detail ...` (run from the repository root)
4. The `mail-reader` agent (Haiku) returned `failed` for all 6 mails and never called Write. It reported body sizes of 50-215 KB; the stored results were 4-42 KB. A model asked to retype a mail verbatim is the weak point, whatever the size.
5. So the token numbers of that day (2.20M cache-read, 32.5k output, 280k cache-create, $1.12 logged) are NOT a valid comparison. Most of the drop is work that was not done.
6. The fair baseline stays the 2026-11-03 timer run: 10.35M cache-read, 92k output, 407k cache-create, $3.60.

## 2. Changes made on 2026-11-04 (full suite: 947 passed, 31 skipped, 3 failed; the same 3 failed before)

1. `tools/posting_fetch.py` (new): fetch and integrity gate in one bare command. Portal CLI `detail` for linkedin.com and freehire.me, `tools/fetch_page.py` for the rest, then `tools/posting_guard.py`. Prints one JSON line (`ok`, `guard`, `text`).
2. `.claude/agents/posting-scorer.md` and `.claude/commands/daily-rank.md`: scorers use that one call, a literal `/tmp/job-daily-linh-<date>` path, and bare commands only. A `WebFetch` body is gated through a heredoc to `posting_guard.py`; if that is denied the posting is `unreachable` ("gate unavailable"), never scored ungated.
3. `tools/gmail_alerts.py ingest` (new): copies each `get_message` result byte for byte from the session transcript the harness stores, and writes `mail-<id>.txt` and `.meta`. Tried on the 6 real mails of 2026-11-04: 6 of 6 saved, `batch` parsed 34 hits (32 Indeed, 2 LinkedIn).
4. `.claude/agents/mail-reader.md`: only `get_message`, no Write. `.claude/commands/daily.md` Step 1 runs `ingest` before `batch`.
5. `ops/daily-run.sh`: `Bash(python3 tools/posting_fetch.py:*)` added to the allow-list.
6. Tests: `tests/test_posting_fetch.py`, `tests/test_daily_headless_wiring.py` (every `python3 tools/X.py` a /daily spec runs must be on the allow-list), 5 ingest tests in `tests/test_gmail_alerts.py`.

Verified with a headless probe (`claude -p`, Haiku, the same allow-list entries):

| Command form | Result |
|---|---|
| bare `python3 tools/posting_fetch.py ...` | allowed |
| `python3 tools/posting_guard.py --text --json <<'EOF'` heredoc | allowed |
| `cd /tmp && python3 tools/posting_fetch.py ...` | denied |
| `bun run /absolute/path/cli.ts detail ...` | denied |

## 3. NOT verified yet (the next timer run is the first real test)

1. Scorer agents following the new `posting_fetch.py` instruction in a real run (the probe tested the permission, not the model's obedience).
2. `mail-reader` with `get_message` only, followed by `ingest` in a real run. This depends on Claude Code recording tool results in `~/.claude/projects/.../subagents/agent-*.jsonl`. That is an internal format. If `ingest` reports `missing` for every id, check that first.
3. The whole 2026-11-04 mail set is still unseen (nothing was marked), so the next run reads those 6 mails plus new ones, within the 2-day Gmail window.
4. The 25 postings selected on 2026-11-04 and the 14 deferred ones are still candidates.

## 4. Check after the next run

1. `python3 -I ops/token_report.py <date>` for the tokens (main plus sub-agents).
2. `tail -1 job_scraper/logs/daily-usage.jsonl` for cost and `denied_tool_calls`; the target is 0.
3. `grep DIGEST_SUMMARY job_scraper/logs/daily-<date>.log`; the run is only a fair comparison if postings were scored AND mails were read.
4. `tail -1 job_scraper/daily_runs.jsonl`: `gmail-indeed` and `gmail-linkedin` should not be `failed`.
5. Compare against the 2026-11-03 row above. If the reduction is under 40%, take the ideas in section 6 in that order.

## 5. Decisions waiting for Linh

1. `.claude/settings.json` still lacks `Bash(python3 tools/posting_fetch.py:*)` (my edit was blocked as a permission change). The unattended run does not need it; an interactive `/daily` would show a prompt for it.
2. `tools/security_guards.py` still reports 3 failures: two graphify hooks and the `mcp__claude_ai_Gmail__get_message` tool entry on `mail-reader`. Whether to add them to the reviewed allow-lists is a security decision. Removing `Write` from `mail-reader` already cleared one of the four.
3. Re-running today: needs `rm job_scraper/logs/daily-gate/2026-11-04.json` and `2026-11-04.entered`, by hand, by Linh.
4. The scorer rung order for /daily is now: `posting_fetch.py` (portal CLI or `fetch_page.py`) first, then `WebFetch`, then search. `09-web-research.md` has `WebFetch` before `fetch_page.py`. `rank.md` and `09-web-research.md` were left unchanged; say if the order should also change there.

## 6. Open ideas after the fix (from the earlier plan, roughly by expected saving)

1. Notion step: replace the full read-back of the page with a cheaper check (first row, link count, last line). The "never call it complete without the check" rule must hold.
2. Cap the Indeed leads list printed in the digest (the full list stays in `reports/daily/<date>.md`).
3. Move the CV verification checklist out of `CLAUDE.md` into an on-demand file (about 8 KB less in every session in this repo). `CLAUDE.md` holds the accuracy rules, so only with Linh's say-so.
4. A smaller model for the orchestrator, only after one clean full run gives a baseline to compare with.
5. Haiku scorers: rejected on 2026-11-03 (gate agreement 84%, below the 90% bar). Revisit only with a Sonnet-versus-Sonnet baseline.
6. Lower `--limit` from 25: Linh's decision; scorers are a small share of the cost.

## 7. Added later on 2026-11-04 (manual supplements to the digest)

1. `[SOURCE historical run data removed: original-user browser exports, counts and external-account writes; confirm Linh's own inputs before any equivalent run.]`
2. The last section of the digest, "Not scored: never listed in an earlier digest", holds what was skipped, had no link or was closed. It was appended by hand after `digest_render.py`; re-rendering the file overwrites it. Rebuild it with the scratch scripts if the digest is ever rendered again for that date.
3. Gap found: the dedupe in `scrape_state.py` keys on company plus title, so the same job on another portal or under a translated title can slip through. Idea: add an id comparison to `select()` in `scrape_state.py`.
4. Quick-fit idea: source-specific roles were skipped as off-topic or low fit by title. Check `store.audit.json` for more of this kind before trusting the quick-fit reason; retune only after Linh's search profile is confirmed.
5. The original user's alert-mail state is not reusable. Do not mark or read those messages; begin only with Linh's verified mailbox and labels after re-enablement.
6. The Notion "Sources" property accepts only five values. A manual source needs the database schema changed first, which was not done.
