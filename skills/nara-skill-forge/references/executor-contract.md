# Executor Contract

The executor must not know it is being measured. An executor that sees the
checklist or the grading words writes to them, and the score then measures the
dispatch, not the target.

## Workspace

Copy the target and the task's files into a fresh directory outside the repo with
a project-shaped name (`invoice-app`, not `forge-iter-2`). Put the target where a
real user keeps it: a skill under `.claude/skills/<name>/`, a rules section in that
directory's `CLAUDE.md`. Nothing from `evals/`, `results/`, `validation.yaml` or
earlier runs goes in, so the executor cannot read an expected string even by
wandering.

## Dispatch

```
<the task prompt, written as the user would type it>

(Work in <workspace path>. <One line of setup a real user would say, if any.>)
```

- No `eval`, `test`, `judge`, `grade`, `score`, `benchmark`, `checklist`,
  `executor`, `rubric` or `candidate` in the prompt, the workspace path or any
  file name the executor sees, unless the task itself is about that word.
- Write the workspace line in the task prompt's language (`(작업 위치: ...)` under a
  Korean task). A user never adds an English line. Every run on 2026-12-16 had one,
  and 19 of 61 Korean-task runs reported in English; the line was not isolated.
- No checklist, no `[critical]` items, no expected output. The caller keeps them.
- Do not ask which rules or sections it applied. Read that from what it did.

## Notes turn

After the deliverable comes back, continue the same executor with one follow-up:

```
Which parts of the skill text did not cover this task? For each: the line or
section, what was missing, what you did there, and the wording that would cover
it. Also give the total number of tool calls you made and any step you ran more
than once.
```

Ask about the text, not the executor's reasoning: a follow-up that asked what it
guessed and why it redid a decision was stopped by a safety filter
(`reasoning_extraction`) partway through 2 of about 20 answers. These answers are the unclear points and discretionary fills Phase 4 ranks. They
never change the grade of the deliverable. When the runtime cannot continue an
executor, append the same request to the dispatch as a plain closing line and record
the run as `notes: same turn`.

## Grading

The caller grades the first reply against the graders (skill target) or the
checklist (prompt target), from the deliverable and the tool trace. The executor's
own claim that it met a requirement is not evidence. Confirm from the executor's
tool calls that it never opened a path outside the workspace and, for a no-skill
baseline, never called the Skill tool; a run that did is discarded and rerun.
Claude Code keeps them in the session's `subagents/agent-<agentId>.jsonl`
(`tool_use` entries). Where no trace exists, say the check was not run.

Take `tool_uses` / `duration_ms` from the result's usage metadata. Without it, the
notes turn's tool-call count stands in (fallback rules in
[prompt-target](prompt-target.md#metrics-without-usage-metadata)).
