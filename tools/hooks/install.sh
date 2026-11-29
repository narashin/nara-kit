#!/bin/sh
# Link the commit gates into this clone and, when the name list is missing, write it from
# $NARA_EXAMPLE_PATTERNS (one ERE per line). Run from the repo root in any fresh clone:
# a cloud agent's setup step, a Multica workspace, or a new laptop. Idempotent.
set -eu
root=$(git rev-parse --show-toplevel)
G=$(git rev-parse --git-common-dir)
mkdir -p "$G/hooks" "$G/info"
for h in pre-commit commit-msg; do
  chmod +x "$root/tools/hooks/$h"
  ln -sf "$root/tools/hooks/$h" "$G/hooks/$h"
done
P="$G/info/example-value-patterns"
if [ ! -s "$P" ] && [ -n "${NARA_EXAMPLE_PATTERNS:-}" ]; then
  # Drop blank lines: an empty ERE matches everything and would block every commit.
  printf '%s\n' "$NARA_EXAMPLE_PATTERNS" | grep -v '^[[:space:]]*$' > "$P"
fi
if [ -s "$P" ]; then
  echo "commit gates installed; name list has $(wc -l < "$P" | tr -d ' ') patterns"
else
  # Hooks stay linked and fail closed: every commit blocks until the list exists.
  echo "commit gates installed, but $P is missing: commits will block until NARA_EXAMPLE_PATTERNS is set and this runs again" >&2
fi
