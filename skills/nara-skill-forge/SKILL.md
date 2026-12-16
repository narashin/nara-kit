---
name: nara-skill-forge
description: >-
  Improve, harden, or benchmark an agent skill or other agent-facing prompt:
  static check + eval graders (or a scenario checklist for a prompt) + fresh
  subagent execution with a working-tree regression ratchet.
  USE FOR: "skill 개선해줘", "스킬 개선해줘", "스킬 강화", "improve skill", "harden skill",
  "benchmark skill", "forge skill", "프롬프트 튜닝", "EPT", "prompt tuning",
  "improve prompt". DO NOT USE FOR: toolkit friction reports (use nara-retro),
  one-off throwaway prompts, authoring a brand-new skill from scratch.
---

# Skill Forge

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

`check → scaffold → execute → grade → fix (ratchet) → converge` — no fix ships
that makes the skill worse.

## Prerequisites

- Target skill has SKILL.md (`evals/` scaffolding is Phase 1's job)
- No external eval tool. Grading rules are in Phase 3; a repo that ships
  `tools/eval-fixture.py` (nara-kit does) runs them as a command.

**Prompt target.** When the target is not a skill (a CLAUDE.md section, a rules
file, a subagent or system prompt), run the same phases with scenarios and a
checklist instead of eval tasks and graders: [prompt-target.md](references/prompt-target.md).

## Phase 0: Static Analysis + Gates

Run without user input:

```bash
wc -c skills/<name>/SKILL.md skills/<name>/references/*.md   # size baseline
test -f tools/check-docs.py && python3 tools/check-docs.py   # repo catalog check, when the repo has one
```

Then audit by reading: frontmatter `name` equals the directory, `description`
states purpose + USE FOR + DO NOT USE FOR, every relative link target exists.
Record: size in bytes, violations found. Report only what you ran or read.

**Runtime-neutrality gate** — nara-kit ships the same SKILL.md to Claude Code and
Codex; scan for single-runtime lock: [runtime-gate.md](references/runtime-gate.md).
Any hit → Phase 4 round-1 P0 fix.

## Phase 1: Scaffold or Verify Eval

- No `evals/<name>/` → create `eval.yaml` + `tasks/` + `fixtures/` by copying the
  shape of an existing suite in the repo.
- No tasks yet → author 2-4 task yamls yourself from the skill body (happy path
  + one edge/scope case), deterministic text/code graders only — never LLM-judge
  graders.
- Tasks exist → check each loads as YAML and has a unique `id`.

**Validate every grader before trusting it** (graders are the ratchet's only
truth — a hollow one makes every later score meaningless). For each grader, hand
it one plausibly-correct output and one plausibly-wrong output: it MUST pass the
first and fail the second. A grader that passes both (too loose) or fails both
(too strict, e.g. exact-string / wrong-language / rejects an answer for quoting a
rule) is a false proxy — fix or drop it before Phase 2.

## Phase 2: EPT Execute

For each task in `evals/<name>/tasks/*.yaml`:

1. Read task `inputs.prompt`.
2. Dispatch a fresh subagent per run in a copied workspace, with the task prompt
   as an ordinary user request and the graders withheld: the
   [executor contract](references/executor-contract.md). Run each task **twice**
   (two fresh subagents) — one run is noisy signal; if the two disagree on any
   grader, treat that task as unresolved, not passed.
3. Collect per run: output text, `tool_uses`, `duration_ms`, and the unclear points
   + discretionary fills from the contract's notes turn. Metrics come from the
   result's usage metadata; without it (e.g. Codex), use the notes turn's tool-call
   count and `duration_ms: 0` noted as `duration: unmeasured`.
4. In the first iteration, run each task once more the same way with the target left
   out (no copy in the workspace; where the dispatch tool allows it, an agent without
   the runtime's skill mechanism, otherwise the Grading trace check catches it).
   Skip this for tasks that check the skill declines (should-not-trigger): a missing
   target always declines. A task the no-target run passes cannot show what the
   target adds: mark it `no-discrimination` and leave it out of Phase 5 and the
   ratchet. The mark comes off only when, after its graders are tightened by the
   Phase 1 rules, a new no-target run fails it; that task's ratchet baseline then
   restarts.

Save each run's outputs as `results/forge-iter-N-run{1,2}.json` and the no-target
outputs as `results/forge-iter-1-notarget.json`: one JSON object mapping task id to
the output text. Grade each file with the Phase 3 command.

## Phase 3: Grade

```bash
python3 tools/eval-fixture.py grade <name> --outputs results/forge-iter-N-run1.json
```

It prints every failed check per task. Where the repo has no such tool, apply the
same rules by hand and show the command behind each verdict (`grep -ci`, `grep -E`):

- `expected.output_contains` / `output_not_contains`: literal substrings, case ignored.
- `text` grader: every `regex_match` matches, no `regex_not_match` matches.
- `code` grader: every assertion over `output` holds.
- A task passes when every check passes, eval-level graders included.

Combine objective (grader pass/fail) with qualitative (unclear
points, discretionary fills). Record per-task scores as the ratchet baseline.

🛑 Benchmark-only — if the user asked not to modify, in ANY phrasing ("벤치마크만",
"고치지 마", "평가만", "benchmark only"), STOP here: report Phases 0-3, mark
Fix/Convergence lines `N/A — benchmark-only`, change nothing.

Otherwise print the baseline report + planned fix themes and go straight to
Phase 4. Do not wait for approval: the ratchet restores any fix that regresses.

## Phase 4: Fix (Ratcheted)

Snapshot the SKILL.md, apply ONE theme, re-grade with a fresh subagent, then
keep-or-restore. Full mechanics + exception table: [ratchet.md](references/ratchet.md).

Fix priority:

1. Failed graders → body teaches the wrong behavior
2. Unclear points → wording is ambiguous
3. Discretionary fills → skill is silent where it should guide
4. Phase 0 findings → structural / compliance issues

One theme per iteration.

## Phase 5: Converge

- **Converged** (stop): 2 consecutive iterations with all graders pass + 0 new
  unclear + no new Phase 0 violations.
- **Diverged** (escalate): 3+ iterations without grader improvement.
- **Cutoff**: ship when at least 80% of tasks pass on both runs but improvement
  plateaus.

All three count only measured tasks: `no-discrimination` and `unmeasurable` tasks
leave both the numerator and the denominator. With none left, the loop cannot
converge; tighten graders first and report that.

🛑 STOP at verdict — present the final SKILL.md diff + per-iteration ratchet log
(kept/restored). Commit only the converged result after the verdict; never commit
mid-loop, because the ratchet restores from the working tree.

## Reporting

Print the per-iteration report after every iteration; format block +
step-by-step worked example: [reporting.md](references/reporting.md).

## Example

`"nara-plan 강화해줘"` → the full six-phase trace (check → converge) is walked
step by step in [reporting.md](references/reporting.md#worked-example).

## Troubleshooting

| Trigger | First fix | Still fails → fallback |
|---|---|---|
| Fix regresses another task | ratchet restores the snapshot | next-lowest theme; never retry the same one |
| Re-grade subagent times out | retry once, fresh subagent | mark `dry_run`; never keep a fix on dry-grade |
| `grade` reports an unknown task id | fix the id in the outputs file | grade by hand with the Phase 3 rules |
| Fix grows the skill's size | restore — bloat is a regression | offload prose to a `references/*.md` module |

## Anti-Patterns

- Do NOT reuse subagents across iterations — fresh agent each time.
- Do NOT batch unrelated fixes per iteration.
- Do NOT skip the Phase 0 check even if graders pass — structural issues matter.
- Do NOT keep a regressing or size-growing fix — the ratchet restores it.
- Do NOT hardcode a single runtime in the body ([runtime-gate.md](references/runtime-gate.md)).
