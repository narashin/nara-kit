# Prompt target (non-skill instructions)

Use this when the target is agent-facing text that is not a skill: a CLAUDE.md or
AGENTS.md section, a rules file, a subagent prompt, a system prompt. The loop is
the same as for a skill (fresh executor, one theme per fix, ratchet, converge);
only the measuring stick changes, because a prompt has no `evals/` suite.

Method from @mizchi's empirical-prompt-tuning.

## What replaces each phase

| Phase | Skill target | Prompt target |
|---|---|---|
| 0 | catalog check, frontmatter audit | Read what the text claims to cover against what its body actually covers; reconcile before iter 1, or the executor reinterprets the body to match the claim |
| 1 | eval tasks + graders | 2-3 scenarios (1 median + 1-2 edge, realistic) and a requirements checklist per scenario: 3-7 items, at least one `[critical]`, fixed before the first run and never shown to the executor |
| 2 | fresh subagent per task, twice | fresh subagent per scenario with the [executor contract](executor-contract.md); scenarios may run in parallel |
| 3 | graders | success = every `[critical]` item met; accuracy = checklist score (full 1, partial 0.5, miss 0), scored by the caller from the deliverable; the notes turn adds unclear points, never a score. Axes and how to read them: [evaluation-axes](evaluation-axes.md) |
| 4 | ratchet on SKILL.md | ratchet on the target file; before each fix, check the [failure pattern ledger](ledger.md) and state which checklist item the fix is meant to move |
| 5 | grader-based convergence | 2 consecutive rounds with zero new unclear points and the thresholds in [evaluation-axes](evaluation-axes.md#iteration-stopping-criteria); add one hold-out scenario at convergence to catch overfitting |

Qualitative signals (unclear points, discretionary fill-ins) lead; time and step
counts only support them. Never shrink a scenario to make an unclear point go away.

## Metrics without usage metadata

Some runtimes (e.g. Codex) return only the report. Take step count from the
notes turn's tool-call count and duration from the caller's wall clock (dispatch to
result). Tag them `(self-reported)` / `(wall-clock)`, and compare scenarios only when
every value comes from the same source. With parallel dispatch the wall clock
measures the slowest run, so record duration as `n/a` there.

## No subagent available

Do not reread the text yourself and call it an evaluation: the author cannot read
their own text cold. Report `empirical evaluation skipped: dispatch unavailable`, or
ask the user to run the executor in a separate session.
