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

**Executor agent type** (Claude Code): when the Agent tool lists `workspace-worker`,
launch executors with it. It carries only shell and file tools, so each run starts
with less than half the tokens.

- Use `general-purpose` when the task or the target may use any tool beyond shell and
  files (an MCP server, web access, a subagent), even with a fallback, and whenever
  `workspace-worker` is not listed or a spawn answers that the type is not found.
  Never stop, install the file, or ask. Another skill the task needs is copied into
  the workspace, not a reason to switch.
- Pick the type per task before its first run and keep it for every run of that task:
  baseline, no-target and re-grade. The ratchet compares those runs, so a type that
  changes in between would show up as a change in the target. If it has to change,
  first rerun that task's baseline (both runs, on the last kept version of the
  target, not the edited one) and its no-target run with the new type.
- Name the type used per task in the iteration report.
- Codex has no such type: skip this rule.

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
tool calls that:

- a skill-target run with the target present opened the workspace copy of its
  SKILL.md. One that never did measured the model, not the skill. A target the
  runtime injects itself (a `CLAUDE.md` section, a system prompt) skips this check;
- it never opened a path outside the workspace;
- it never invoked a skill through the runtime's skill mechanism (Claude Code: the
  Skill tool) and never read an installed copy, wherever the runtime installs skills
  (`npx skills add` puts them under `~/.agents/skills`). This holds for every run: a
  run with the target that loads the installed copy measures an older version.

A run that fails any of these is discarded and rerun. After three discards for one
task and run kind, record that task `unmeasurable` (with the reason) and stop
rerunning it. Report the discarded count per task next to its result (`2 runs,
1 discarded: no-target read installed copy`), so a clean score that took five
attempts does not read like one that took two. Claude Code keeps the calls in the
session's `subagents/agent-<agentId>.jsonl` (`tool_use` entries). A run with no
trace is reported `checks: not run`, not as clean.

Take `tool_uses` / `duration_ms` from the result's usage metadata. Without it, the
notes turn's tool-call count stands in (fallback rules in
[prompt-target](prompt-target.md#metrics-without-usage-metadata)).
