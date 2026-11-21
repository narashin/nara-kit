# nara-kit hooks

## review-gate (PreToolUse → `nara-review-gate.py`)

Deterministic enforcement of the dev-mode `code-review` spine step. Blocks a
`git commit` that stages **source** changes when no fresh code-review artifact
exists under `docs/review/`.

### Why

Prose instructions ("don't skip the review gate") are weak against
completion-momentum bias — the agent rationalizes the gate away under "small
scope" and commits unreviewed source. This hook is model-independent: the commit
simply cannot proceed, so the bias has nothing to act on.

### When it fires

All of these must hold, else it silently allows:

1. The Bash command runs `git commit` in some segment of the command (split on
   `;` `&&` `||` `|` newlines and subshell parentheses). The segment may start with
   `VAR=val`, `env`, `command`, `rtk` / `rtk proxy`, a path such as `/usr/bin/git`, and
   git global options such as `-C <path>` or `-c key=val`. With `-C <path>` the gate
   judges the repo at that path, not the session cwd. Quoted text (`echo "git commit"`),
   `git commit-tree`, `git log --grep commit` and `git commit --dry-run` are ignored.
   The case table lives in `tools/test_nara_review_gate.py`.
2. The repo is in an active nara dev-mode session — `docs/gap.md` or
   `docs/plan.md` exists at the repo root.
3. The staged set touches non-doc, non-test **source** (excludes `*.md`,
   `docs/`, `.claude/`, `tests/`, `*.test.*`, `*.spec.*`).

Then it blocks if `docs/review/` has **no** report, or the newest report is
**older** than the newest staged source file (stale review).

### Escape hatch (human only)

Start Claude Code with `NARA_SKIP_REVIEW=1` in its environment. The hook reads its
own process environment, so a `NARA_SKIP_REVIEW=1` prefix inside a Bash command does
nothing, and the agent cannot open the gate itself.

There is no marker you can put in the commit command or message. The agent writes
the command, so a marker there would be a bypass the agent could use, which is the
rationalization this hook exists to stop. The old `[skip-review]` marker was removed
for that reason. The block messages say that a human must make the skip, without
showing how.

Fails **open** on any unexpected error — a bug in the gate must never brick
committing. The one hard-fail path is "source staged + review missing/stale".

### Install

**As a plugin**: `hooks/hooks.json` wires it via `${CLAUDE_PLUGIN_ROOT}`.

**Standalone (user settings)**: copy `hooks/scripts/nara-review-gate.py` to
`~/.claude/hooks/` and add to `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "python3 ~/.claude/hooks/nara-review-gate.py", "timeout": 10 }
        ]
      }
    ]
  }
}
```

### Roadmap

- **v2 — sha freshness**: instead of mtime, have `nara-code-review` stamp a
  `reviewed-diff-sha256` of `git diff HEAD` into its report, and have the gate
  compare against the current diff. Robust against mtime churn (formatters,
  branch switches) at the cost of a small skill change.
- **PR gate**: extend to `gh pr create` (diff = `base...HEAD`).
