#!/usr/bin/env bash
#
# Block until the studio POSTs a NEW batch of "Send to Agent" comments, print it, exit.
#
# The coding agent runs this in the BACKGROUND. When the user hits "Send to Agent" in the
# browser, serve.py appends a line to <outDir>/comments.jsonl; this script detects the growth,
# prints the new line(s), and exits — which wakes Claude Code to apply them automatically
# (no "apply my comments" message needed). Claude then re-launches it for the next round.
#
# It resumes from <outDir>/comments.jsonl.cursor (the last line it printed), so a Send that lands
# while the agent is applying the previous batch is printed by the next launch, and no line is
# printed twice. With no cursor yet it starts from the file's current end, as before.
# The cursor moves when a line is printed, not when the agent finishes it: a batch the agent dies
# on is not replayed (it is still in comments.jsonl; the user can say "apply my comments").
#
# Usage:  watch-comments.sh [outDir] [timeout-seconds]
#   defaults: outDir=./out, timeout=600s
#   watches:  <outDir>/comments.jsonl  (cursor: <outDir>/comments.jsonl.cursor)
set -euo pipefail

OUT_DIR="${1:-./out}"
FILE="$OUT_DIR/comments.jsonl"
CURSOR="$FILE.cursor"
TIMEOUT="${2:-600}"

mkdir -p "$(dirname "$FILE")"
touch "$FILE"
now="$(wc -l < "$FILE" | tr -d ' ')"
before="$(cat "$CURSOR" 2>/dev/null || true)"
case "$before" in ''|*[!0-9]*) before="$now" ;; esac
# A cursor past the end means the file was cleared, so everything in it now is unseen.
# shortcut: a file cleared and refilled past the old cursor is undetectable; add an inode/size check if that happens.
[ "$before" -gt "$now" ] && before=0
echo "$before" > "$CURSOR"

waited=0
while :; do
  now="$(wc -l < "$FILE" | tr -d ' ')"
  if [ "$now" -gt "$before" ]; then
    # Print exactly lines before+1..now; a line appended after the wc waits for the next launch.
    sed -n "$((before + 1)),${now}p" "$FILE"
    echo "$now" > "$CURSOR"
    exit 0
  fi
  if [ "$waited" -ge "$TIMEOUT" ]; then
    echo "__WATCH_TIMEOUT__ no new comments in ${TIMEOUT}s"
    exit 0
  fi
  sleep 1
  waited=$((waited + 1))
done
