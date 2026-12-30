# /daily cost notes

Written 2026-11-02 after the first optimisation round. Purpose: a starting point for the next round, so no one re-derives where the tokens go.

## Baseline (2026-11-01 timer run, session `63ec617b`)

| Part | Turns | Output tok | Cache-read tok | Cache-create tok |
|---|---|---|---|---|
| Orchestrator (Sonnet) | 47 | 74.6k | 7.83M | 305k |
| 5 sub-agent transcripts | 63 | 73.5k | 2.88M | 315k |

Orchestrator context: 52k on turn 0, 123k by turn 8, 325k at the end. Cache-read dominates because every turn re-reads the whole context, so anything that enters context early is paid for on every later turn.

Fixed base context in this repo is about 34k (trivial Haiku probe): about 20k for the system prompt and tools, plus `CLAUDE.md` and skill lists. `--setting-sources project` saves about 9k but drops user settings (model pin, permissions); `--strict-mcp-config` saves about 5k but would remove Gmail and Notion. Neither was applied.

Largest tool results in the baseline orchestrator context: Reads about 420k chars (`04-job-evaluation.md`, `SKILL.md`, `rank.md`, raw `fh-*.json` / `li-*.json`), Gmail `get_message` about 140k chars, Agent results about 37k, Bash about 32k.

## Done in round 1 (2026-11-02)

1. `tools/quick_fit.py` plus `scrape_state.py prepare`: the model no longer reads or hand-writes the hit list; it sees counts only. Reasons per hit are in `store.audit.json`.
2. Main-context posting detail fetch removed; scorer agents fetch once.
3. `.claude/commands/daily-rank.md` (5KB) replaces reading `rank.md` (24KB); queries inlined in `daily.md`; `SKILL.md` and `search-queries.md` no longer read.
4. CLI output redirected to scratch files, never read into context.
5. `rank_state.py candidates --by-fit`: the 25-job limit goes to high-fit postings first.
6. Scorer batch about 8 postings per agent (was 5).
7. `ops/daily-run.sh`: flock plus `.running` marker (stops timer/interactive overlap), `--scheduled`, and `job_scraper/logs/daily-usage.jsonl` (cost per run).
8. No-change rerun skips the Notion rewrite and read-back.

Result of the dry run on 2026-11-01 evening (not like for like: no new Gmail bodies that day): orchestrator plus agents about 3.0M cache-read and 50k output vs 10.7M and 148k at baseline; cost $1.98.

First real run on the new code (2026-11-02 00:36, full publish to Notion plus comment): orchestrator and agents together 3.32M cache-read, 62.8k output, 320k cache-create, cost $2.30, 26 new postings, 5 scored 60+. That is 69% / 58% / 48% below the 2026-11-01 baseline. Still not like for like (no new Gmail bodies that day), so the 2026-11-03 timer run is the first fair comparison. 18 of 19 unreachable postings were StepStone listings the scorers cannot fetch (an idea for later: do not send StepStone URLs to scorers).

## Open ideas, roughly by expected saving

1. **Gmail bodies** (about 140k chars, and the model re-emits each one through Write, so output tokens too). Options: cap unseen mails per run below 15, try another `messageFormat`, or have `gmail_alerts.py` read mail itself if an API credential is ever set up. Trade-off: a lower cap can lose leads that fall out of the 2-day window.
2. **`04-job-evaluation.md` (27KB) + `01-candidate-profile.md` read by the orchestrator** only to build the scorer rubric. A generated compact rubric file (built by a script from those two files, so it cannot drift) would remove about 9k tokens from every later turn. Accuracy-critical: the Work-rights and Language gates must stay verbatim.
3. **Haiku for `posting-scorer`** (`model:` in `.claude/agents/posting-scorer.md`). Scorers did about 30% of baseline cost. Accept only after a side-by-side on the same 10 postings with verdict bands and gate flags within one band.
4. **Notion step**: the digest body is written once and read back whole. A cheaper check (first row, link count, last line only) would cut input tokens; the "never call it complete without the check" rule must hold.
5. **Lower `--limit` from 25** (changes how much is scored; user decision).
6. **Cap the Indeed-leads list** printed in the digest (the full list stays in `reports/daily/<date>.md`).
7. **Move the CV verification checklist out of `CLAUDE.md`** into an on-demand file (about 8KB less in every session in this repo). `CLAUDE.md` holds the accuracy rules, so only with the user's say-so.
8. Quick-fit tuning: the script agreed with the model's hand-written choices on 24 of 34 stored hits. It is stricter on role type (a non-student title is skipped) and looser on duplicate postings. Revisit if good postings show up in `store.audit.json` as `not-a-student-role`.

## Gotchas

- `daily-usage.jsonl` token fields cover only the last turn segment when a run resumes after a background task (the dry run logged `turns: 1`). Cost looked right; for exact numbers tally the transcripts as below.
- `tests/test_python_command_specs.py` requires exactly one Windows note in any spec that runs `python3` at line start, and none in a spec that does not. `daily-rank.md` has none on purpose (no line-leading `python3`).
- Three tests failed before round 1 and still do: two in `test_reset_command.py`, one in `test_security_guards.py`.
- `skipped` is permanent for the daily flow (`rank_state.py --all` ignores it), so quick-fit rules should err towards `new` when unsure.

## Measuring a run

Transcripts are in `~/.claude/projects/<encoded-target-repo-path>/<session>.jsonl`, sub-agents in `<session>/**/*.jsonl`. Sum `message.usage` over distinct `message.id` (each id repeats once per content block). The timer run's session is the one whose last write matches `job_scraper/logs/daily-<date>.log`.

## Round 2 (2026-11-03): first fair measurement and what changed

Measured with `python3 -I ops/token_report.py <date>` (new; sums `message.usage` over distinct message ids, main plus sub-agents).

| Run | Orchestrator turns | Output | Cache-create | Cache-read | Logged cost |
|---|---|---|---|---|---|
| 2026-11-01 baseline | 47 | 148k | 620k | 10.71M | n/a |
| 2026-11-02 00:36 (no new mail bodies) | 27 | 63k | 320k | 3.32M | $2.30 |
| 2026-11-02 10:11 (4 mail bodies) | 41 | 75k | 410k | 8.07M | $3.44 |
| 2026-11-03 10:36 timer (7 mail bodies) | 52 | 92k | 407k | 10.35M | $3.60 |

Finding: round 1 cut output by 38% and cache-create by 34% against baseline on a day with fresh mail, but cache-read is only 3% lower. The 2026-11-02 00:36 figure was a no-mail day and overstated the gain.

Where the 2026-11-03 tokens went (orchestrator): context 42k at turn 0, 143k at turn 6, 304k at the end; average 191k re-read on each of 52 turns. The jump at turn 6 (+92k) is seven Gmail bodies (118k chars) plus `04-job-evaluation.md`, `01-candidate-profile.md` and the freehire `SKILL.md` (about 50k chars). The model then re-emitted the bodies through Write (14.7k output on turn 8), ran 7 guard/parse calls and wrote `gmail-hits.json` by hand (6.4k output on turn 22). 47 Bash calls in total; 14 permission denials, all compound shell commands, each a wasted turn. 24 of the 25 scoring slots went to StepStone postings that policy forbids fetching (167 of 205 eligible entries are StepStone).

Changes in round 2 (tests: 6 new, full suite 953 run, same 3 failures as before; the end-to-end behaviour of the `mail-reader` agent and the edited specs is NOT yet run, the first run on this code is the next timer run):

1. `.claude/agents/mail-reader.md` (Haiku): reads the Gmail bodies and writes `mail-<id>.txt` and `.meta`; bodies never enter the orchestrator context.
2. `gmail_alerts.py batch`: guard, parse and merge of all saved mails in one call (replaces about 10 model turns and the hand-written `gmail-hits.json`). Checked on the 7 real mails of 2026-11-03: 29 hits, same count as the model's manual result.
3. `rank_state.py candidates --skip-hosts stepstone.de,stepstone.com --compact`: StepStone never takes a scoring slot; entries stay untouched for `/apply`.
4. `rank_state.py apply --brief`: one line per job, no strengths/gaps/URLs (15.9k chars before).
5. Portal CLI flags inlined in `daily.md`: the 14k-char freehire `SKILL.md` is no longer read.

Estimate (not measured): orchestrator cache-read falls by roughly 25-35% from items 1-2 (about 30k tokens less context on about 46 turns, plus about 12 fewer turns). Item 3 will raise sub-agent work, because real postings are scored instead of dead StepStone fetches; that is value, not waste.

Still open, needs a decision or an A/B run: compact generated rubric (idea 2 above), Haiku scorers (idea 3), lower `--limit`, cap Indeed mails per run (Indeed leads are never scored, only listed), orchestrator on a smaller model, and moving the portal queries plus `prepare`/`store` into `ops/daily-run.sh` before the model starts.

## Round 3 (2026-11-03, later): rubric file, portal prefetch, and the Haiku scorer A/B

Applied:

1. `tools/build_rubric.py`: writes the scorer rubric (Eligibility, Work-rights and Language gates, dimensions, weights, thresholds, candidate profile) as verbatim extracts of `04-job-evaluation.md` and `01-candidate-profile.md`; fails if a source heading is renamed. The orchestrator no longer reads those two files (about 34k chars) or retypes the rubric into three agent prompts; each scorer reads `/tmp/job-daily-linh-<date>/rubric.md`. The file is only 20% smaller than its sources (27k chars): the saving is the orchestrator context and the re-emitted output, not the file size.
2. `tools/portal_prefetch.py`: all 8 portal searches in one call (real run: 40 LinkedIn + 31 freehire hits in 0.5 s). `ops/daily-run.sh` runs it and `build_rubric.py` before the model starts; `daily.md` Step 2 reruns it (cached) so an interactive `/daily` still works.
3. `daily.md`: "run every command bare" rule (14 permission denials on 2026-11-03 were compound commands).
4. Tests: 960 run, the same 3 failures as before (two in `test_reset_command`, one in `test_security_guards`).

Not applied, on purpose:

- Cap on Indeed mails: the `mail-reader` agent already keeps the bodies out of the orchestrator context, so the remaining saving is small and a cap loses leads.
- Lower `--limit`: scorers are about 4% of the run; with StepStone skipped only 38 reachable postings are eligible anyway.
- Orchestrator on Haiku: needs a full pipeline run to test and the gate allows one per day. No evidence, so Sonnet stays.

Haiku vs Sonnet for `posting-scorer` (decision rule from Linh: switch only if more than 90% sure, otherwise stay on Sonnet). Same 30 postings, same prompt and rubric file, 4 Sonnet and 4 Haiku agents, run through `ops/scorer_ab_compare.py`. Nothing was written to `seen_jobs.json`.

| Measure | Result |
|---|---|
| Both models returned a score (19 postings): band differs | 4 of 19 (79% agree), each one band apart |
| Same 19: gate verdict differs (language or location) | 3 of 19 (84% agree): Example A language FLAG vs PASS, Example B language PASS vs FLAG, Example C location PASS vs FLAG |
| Status differs (scored / unreachable / expired) | 5 of 30 (83% agree) |
| Mean absolute difference of the overall score | 5.0 points, maximum 13.6 (anonymized source posting: Sonnet 57.1, Haiku 43.5) |
| Work-rights FLAG present or absent | identical on all 19 |
| Subagent tokens (sum of 4 agents) | Haiku 327k, Sonnet 262k |

Decision: keep Sonnet. Gate agreement is 84%, below the 90% bar, and a wrong language gate is the one error the digest cannot afford. Part of the status gap is fetch variance (each agent fetched independently), and there is no Sonnet-vs-Sonnet baseline, so some of the disagreement may be noise both models share; that does not lift Haiku above 90%. Haiku also used more tokens in this test, so the per-token price advantage did not show up as a saving.

Not yet run end to end: `mail-reader` (Haiku, copy-only), the edited specs, the wrapper prefetch. The first run on this code is the next timer run; check it with `python3 -I ops/token_report.py <date>`.

## Round 4 (2026-11-04)

The 2026-11-04 timer run scored nothing (scorer Bash denials, mail-reader refused all mails), so its token numbers are not a valid comparison. Cause, fixes, what is not yet verified and the open ideas are in `ops/DAILY_NEXT_RUN.md`.
