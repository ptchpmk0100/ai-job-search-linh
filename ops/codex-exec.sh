#!/usr/bin/env bash
# Manager -> executor bridge: Claude (manager) hands one task at a time to Codex (executor).
#
#   ops/codex-exec.sh <YYYY-MM-DD> <task-file>
#
# The first call for a day starts a Codex session and stores its thread id in
# /tmp/job-daily-linh-<date>/codex-session.id. Every later call for that day resumes the same session, so
# Codex keeps what it did in earlier steps. Per call it writes, into the scratch directory:
#   codex-<n>.task    copy of the task given
#   codex-<n>.jsonl   Codex event stream
#   codex-<n>.last    Codex's final message (also printed to stdout)
#
# Sandbox: workspace-write on the repo plus the day's scratch directory, network on (the portal CLIs
# and posting fetches need it). No --dangerously-bypass-approvals-and-sandbox.
set -uo pipefail

REPO="${JOB_REPO:-$HOME/Downloads/ai-job-search-linh}"
export PATH="$HOME/.local/bin:$HOME/.bun/bin:/usr/local/bin:/usr/bin:/bin"

DAY="${1:-}"
TASK="${2:-}"
if [ -z "$DAY" ] || [ -z "$TASK" ] || [ ! -f "$TASK" ]; then
  echo "usage: ops/codex-exec.sh <YYYY-MM-DD> <task-file>" >&2
  exit 2
fi

SCRATCH="/tmp/job-daily-linh-$DAY"
mkdir -p "$SCRATCH"
SESSION_FILE="$SCRATCH/codex-session.id"
N=$(( $(ls "$SCRATCH"/codex-*.task 2>/dev/null | wc -l) + 1 ))
cp "$TASK" "$SCRATCH/codex-$N.task"
JSONL="$SCRATCH/codex-$N.jsonl"
LAST="$SCRATCH/codex-$N.last"

cd "$REPO" || { echo "repo not found: $REPO" >&2; exit 1; }

NET=(-c sandbox_workspace_write.network_access=true)
if [ -s "$SESSION_FILE" ]; then
  # resume takes -c overrides but not -s / --add-dir / -C, so state them as config.
  timeout 3000 codex exec resume --json "${NET[@]}" \
    -c 'sandbox_mode="workspace-write"' \
    -c "sandbox_workspace_write.writable_roots=[\"$SCRATCH\"]" \
    -o "$LAST" "$(cat "$SESSION_FILE")" - <"$SCRATCH/codex-$N.task" >"$JSONL" 2>"$SCRATCH/codex-$N.err"
else
  timeout 3000 codex exec --json -C "$REPO" -s workspace-write "${NET[@]}" --add-dir "$SCRATCH" \
    -o "$LAST" - <"$SCRATCH/codex-$N.task" >"$JSONL" 2>"$SCRATCH/codex-$N.err"
fi
RC=$?

if [ ! -s "$SESSION_FILE" ]; then
  jq -r 'select(.type=="thread.started") | .thread_id' "$JSONL" 2>/dev/null | head -1 >"$SESSION_FILE"
fi

echo "codex_exit=$RC step=$N session=$(cat "$SESSION_FILE" 2>/dev/null)"
jq -c 'select(.type=="turn.completed") | .usage' "$JSONL" 2>/dev/null | tail -1
echo "--- last message ---"
cat "$LAST" 2>/dev/null
exit "$RC"
