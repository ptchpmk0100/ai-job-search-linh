#!/usr/bin/env bash
# Run the daily job digest headlessly and raise a desktop notification with the result.
# Manual trigger only (2026-11-08): job-daily.timer is disabled. Start only on Linh's explicit
# request; skipped days need no catch-up. Keep --scheduled and owner scheduler below as the
# existing wrapper/gate handshake, including for manual starts.
#
#   ops/daily-run.sh                         account-free local digest
#   DAILY_ARGS="--dry-run" ops/daily-run.sh  same local-only path
#
# Permissions are an explicit allow-list (no --dangerously-skip-permissions): anything not listed
# below is denied in a headless run.
set -uo pipefail

REPO="${JOB_REPO:-$HOME/Downloads/ai-job-search-linh}"
CLAUDE_BIN="${CLAUDE_BIN:-$HOME/.local/bin/claude}"
export PATH="$HOME/.local/bin:$HOME/.bun/bin:/usr/local/bin:/usr/bin:/bin"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}"

# The day is the Europe/Berlin day (rolls over at 00:00 German time), not the machine's local day.
DAY="$(python3 "$REPO/tools/daily_gate.py" today)" || { echo "daily_gate.py failed" >&2; exit 1; }
LOG_DIR="$REPO/job_scraper/logs"
LOG="$LOG_DIR/daily-$DAY.log"

notify() { # notify <message> <urgency>
  notify-send -a "Job digest" -u "${2:-normal}" "Job digest $DAY" "$1" 2>/dev/null || true
}

cd "$REPO" || { notify "Repo not found: $REPO" critical; exit 1; }
mkdir -p "$LOG_DIR"

# ONCE A DAY, no exceptions: the first start of a Berlin day claims it and every later start (timer,
# systemctl, by hand, --dry-run included) is refused here, before anything is created or any token
# is spent. A claim is never released, even if the run fails. Only Linh may delete the stamp
# (job_scraper/logs/daily-gate/<date>.json) to allow another run.
if ! GATE_MSG="$(python3 tools/daily_gate.py claim --owner scheduler --pid "$$")"; then
  echo "$(date -Is) $GATE_MSG" >>"$LOG_DIR/daily-refused.log"
  notify "Skipped: $GATE_MSG" normal
  exit 0
fi
# Scratch space for /daily lives outside the repo; creating it here and granting it with --add-dir
# means an unattended run never needs a permission prompt for it.
SCRATCH="/tmp/job-daily-linh-$DAY"
mkdir -p "$SCRATCH"

# One pipeline at a time per day: a second start (or an interactive /daily, which checks .running)
# would share the scratch dir and seen_jobs.json and race on it.
exec 9>"/tmp/job-daily-linh-$DAY.lock"
if ! flock -n 9; then
  notify "Daily digest is already running; this start was skipped." normal
  exit 0
fi
echo "$$" >"$SCRATCH/.running"
trap 'rm -f "$SCRATCH/.running"' EXIT

ALLOWED=(
  "Agent" "Read" "Glob" "Grep" "WebFetch" "WebSearch"
  "Edit(//tmp/job-daily-linh-*/**)"
  "Read(//tmp/job-daily-linh-*/**)"
  "Bash(date:*)"
  "Bash(mkdir -p /tmp/job-daily-linh-*)"
  "Bash(ls /tmp/job-daily-linh-*)"
  "Bash(bun --version)"
  "Bash(bun run .agents/skills/linkedin-search/cli/src/cli.ts:*)"
  "Bash(python3 tools/watchlist.py:*)"
  "Bash(python3 tools/digest_render.py:*)"
  "Bash(python3 tools/portal_prefetch.py:*)"
  "Bash(python3 tools/search_window.py:*)"
  "Bash(python3 tools/language_signal.py:*)"
  "Bash(python3 tools/build_rubric.py:*)"
  "Bash(python3 tools/scrape_state.py:*)"
  "Bash(python3 tools/rank_state.py:*)"
  "Bash(python3 tools/daily_gate.py:*)"
  "Bash(python3 tools/job_key.py:*)"
  "Bash(python3 tools/posting_guard.py:*)"
  "Bash(python3 tools/posting_fetch.py:*)"
  "Bash(python3 tools/fetch_page.py:*)"
  "Bash(python3 tools/robots_check.py:*)"
)

# Deterministic work the model should not spend turns on: the portal searches (raw results to files in
# the scratch dir) and the scorer rubric. /daily Step 2 and daily-rank.md rerun both idempotently, so a
# failure here only means the model does it itself.
python3 tools/portal_prefetch.py --dir "$SCRATCH" >"$SCRATCH/prefetch.out" 2>&1 || true
python3 tools/build_rubric.py --out "$SCRATCH/rubric.md" >"$SCRATCH/rubric.out" 2>&1 || true

# Account-backed mail, calendar, Drive, Notion and signed-in browser steps are intentionally absent.
echo "Skipped: email, calendar, Drive, Notion and signed-in browser sources are disabled; using public sources." >>"$LOG"

# --output-format json returns one object with the final text plus token usage and cost; the usage goes
# to job_scraper/logs/daily-usage.jsonl (one line per run) so cost changes show up as numbers.
RAW="$SCRATCH/claude-run.json"
# shellcheck disable=SC2086  # DAILY_ARGS is deliberately word-split into flags
timeout 3300 "$CLAUDE_BIN" -p "/daily --scheduled ${DAILY_ARGS:-}" --output-format json --add-dir "$SCRATCH" \
  --allowedTools "${ALLOWED[@]}" >"$RAW" 2>"$LOG" 9>&-
RC=$?
if jq -e . "$RAW" >/dev/null 2>&1; then
  jq -r '.result // ""' "$RAW" >>"$LOG"
  jq -c --arg day "$DAY" --arg rc "$RC" '{day: $day, logged_at: (now | todate), exit: ($rc | tonumber), cost_usd: .total_cost_usd,
    turns: .num_turns, duration_s: ((.duration_ms // 0) / 1000 | floor), usage: (.usage | {input_tokens, output_tokens,
    cache_creation_input_tokens, cache_read_input_tokens}), denied_tool_calls: ((.permission_denials // []) | length),
    subagents: (.subagent_stats.spawned // 0)}' "$RAW" >>"$LOG_DIR/daily-usage.jsonl"
else
  cat "$RAW" >>"$LOG"
fi

SUMMARY="$(grep '^DIGEST_SUMMARY:' "$LOG" | tail -1 | sed 's/^DIGEST_SUMMARY: *//')"
if [ "$RC" -ne 0 ] || [ -z "$SUMMARY" ]; then
  REASON="$(grep -v '^[[:space:]]*$' "$LOG" | tail -1 | cut -c1-120)"
  notify "Daily digest did not finish (exit $RC): ${REASON:-no output}. Log: job_scraper/logs/daily-$DAY.log" critical
  exit "${RC:-1}"
fi
notify "$SUMMARY" normal
