#!/usr/bin/env python3
"""Validate that an eval suite's graders discriminate correct from incorrect output.

Nothing in this repo runs a skill and scores it. What is measurable is the graders
themselves. Feed them a correct output and an incorrect one; a suite whose graders
cannot tell those apart cannot measure a skill either, and that is worth knowing
before trusting any score.

    tools/eval-fixture.py validate nara-gap

Expected outcome: right passes every task, wrong passes none. Anything else is a
grader defect -- a wrong-side pass means the assertion is satisfiable by incorrect
output, and a right-side failure means it is unsatisfiable by correct output.

The RIGHT/WRONG table lives in `evals/<skill>/validation.yaml`:

    right:
      basic-usage-001: |
        <what a correct run of this skill outputs>
    wrong:
      basic-usage-001: |
        <observed incorrect behaviour -- reproduce a real failure, do not invent one>

Populate `wrong` from behaviour the skill actually produced. Invented failures are
easy to discriminate and prove nothing.

Grading is done here, not by an external tool. The rules were matched against
`waza grade` 0.42.5 on every suite's table (370 gradings, 0 differences) before
waza was dropped on 2026-12-15: `output_contains` / `output_not_contains` are
literal substrings compared case-insensitively, `text` graders are regexes, `code`
graders are assertions over `output`. A task passes when every check passes.

    tools/eval-fixture.py grade nara-gap --outputs results/run.json

`grade` scores real outputs (`{task id: output}`) and prints every failed check.

    tools/eval-fixture.py generate nara-gap --task basic-usage-001
    tools/eval-fixture.py validate nara-gap --right-from gen

`generate` gets a REAL model output: it runs `claude -p` hermetically (no settings,
no MCP, no tools) with the skill body plus its references appended to the system
prompt, and the task prompt plus inlined fixtures on stdin. Because tools are off,
a skill that must call git or gh only narrates what it would do -- so this is a
source of real text for grader validation, not a skill benchmark. A skill whose
first step scans the codebase often does not narrate but emits a pseudo tool call
(`<invoke name=...>`) and stops; generate rejects that output instead of saving it
as a run. Each generation bills the headless quota.
Outputs land in results/<skill>-gen/<task>.json (gitignored) and `--right-from gen`
lets validate use them in place of the hand-written `right` entries.

Three limits to keep in mind. Settings are skipped, so the model is the CLI's
built-in default unless `--model` pins one (the record stores what answered).
Only the skill's own `references/*.md` are appended: sibling links into another
skill and nested reference dirs are not followed. And a generation outlives the
SKILL.md it came from; `--right-from gen` warns when the two have drifted.
"""

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

try:
    import yaml
except ImportError:
    sys.exit("PyYAML required: pip install pyyaml")

ROOT = pathlib.Path(__file__).resolve().parent.parent
GEN_TIMEOUT = int(os.environ.get("BENCH_GEN_TIMEOUT", "300"))
FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.S)


def paths(skill: str) -> dict:
    base = ROOT / "evals" / skill
    return {
        "eval": base / "eval.yaml",
        "table": base / "validation.yaml",
        "tasks": base / "tasks",
        "fixtures": base / "fixtures",
        "skill_dir": ROOT / "skills" / skill,
        "gen": ROOT / "results" / f"{skill}-gen",
    }


def skill_system_prompt(skill: str) -> str:
    """SKILL.md body (frontmatter stripped) followed by every references/*.md.

    References are concatenated because the hermetic run has no Read tool; a
    SKILL.md that loads them at runtime would otherwise run without them.
    """
    d = paths(skill)["skill_dir"]
    body = FRONTMATTER.sub("", (d / "SKILL.md").read_text(encoding="utf-8"), count=1)
    parts = [body.strip()]
    for ref in sorted((d / "references").glob("*.md")) if (d / "references").is_dir() else []:
        parts.append(f"\n\n# references/{ref.name}\n\n{ref.read_text(encoding='utf-8').strip()}")
    return "".join(parts)


class EvalInputError(ValueError):
    """A task or table file that would grade the wrong data if loaded as-is."""


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys instead of keeping the last one."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping", node.start_mark,
                    f"duplicate key {key!r}", key_node.start_mark,
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_yaml(path: pathlib.Path):
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    except yaml.constructor.ConstructorError as exc:
        raise EvalInputError(f"{path.relative_to(ROOT)}: {exc}") from exc


def load_tasks(skill: str) -> dict:
    """Task id -> task. Two files with one id stop here: keeping either one
    silently drops the other task from generate and validate."""
    out, where = {}, {}
    for f in sorted(paths(skill)["tasks"].glob("*.yaml")):
        t = load_yaml(f) or {}
        if "id" in t:
            tid = t["id"]
            if tid in where:
                raise EvalInputError(
                    f"duplicate task id {tid!r}: {where[tid].relative_to(ROOT)} "
                    f"and {f.relative_to(ROOT)}"
                )
            out[tid], where[tid] = t, f
    return out


def task_user_prompt(skill: str, task: dict) -> str:
    """The task prompt with each declared fixture inlined after it."""
    p = paths(skill)
    parts = [task["inputs"]["prompt"]]
    for entry in task.get("inputs", {}).get("files") or []:
        rel = entry["path"] if isinstance(entry, dict) else str(entry)
        fx = p["fixtures"] / rel
        if not fx.exists():
            raise FileNotFoundError(f"fixture missing: {fx.relative_to(ROOT)}")
        parts.append(f"\n\n--- {rel} ---\n{fx.read_text(encoding='utf-8').strip()}")
    return "".join(parts)


def generate_one(system_prompt: str, user_prompt: str, model: "str | None" = None) -> dict:
    """One hermetic `claude -p` run. Returns the parsed --output-format json.

    Settings are skipped, so the model is the CLI's built-in default unless
    `model` pins one; the record stores whichever model actually answered.
    """
    cmd = [
        "claude", "-p",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--tools", "",
        "--permission-mode", "dontAsk",
        "--output-format", "json",
        "--append-system-prompt", system_prompt,
    ]
    if model:
        cmd += ["--model", model]
    with tempfile.TemporaryDirectory(prefix="nara-gen-") as scratch:
        proc = subprocess.run(
            cmd, input=user_prompt, capture_output=True, text=True,
            timeout=GEN_TIMEOUT, cwd=scratch,
        )
    if proc.returncode != 0:
        raise RuntimeError(f"claude -p failed (rc={proc.returncode}): {proc.stderr.strip()[:400]}")
    start = proc.stdout.find("{")
    if start < 0:
        raise RuntimeError(f"claude -p produced no JSON:\n{proc.stdout[:400]}")
    return json.loads(proc.stdout[start:])


def cmd_generate(args: argparse.Namespace) -> int:
    p = paths(args.skill)
    tasks = load_tasks(args.skill)
    wanted = args.task or sorted(tasks)
    unknown = [t for t in wanted if t not in tasks]
    if unknown:
        sys.stderr.write(f"unknown task ids: {unknown}\n")
        return 1
    system_prompt = skill_system_prompt(args.skill)
    p["gen"].mkdir(parents=True, exist_ok=True)
    print(f"system prompt: {len(system_prompt)} chars (SKILL.md + references)")
    print(f"{'task':40} {'chars':>6} {'turns':>5} {'usd':>7}  file")
    print("-" * 80)
    for tid in wanted:
        res = generate_one(system_prompt, task_user_prompt(args.skill, tasks[tid]), args.model)
        text = res.get("result", "")
        if not isinstance(text, str) or not text.strip():
            sys.stderr.write(f"{tid}: empty result (is_error={res.get('is_error')})\n")
            return 1
        if is_pseudo_tool_call(text):
            sys.stderr.write(
                f"{tid}: output is a pseudo tool call, not an answer -- tools are off "
                "here, so this skill cannot be generated by this command. Not saved. "
                "Write its right side from a fresh tool-enabled subagent run into "
                "validation.yaml instead (see the header of "
                "evals/nara-ac-draft/validation.yaml).\n"
            )
            return 1
        record = {
            "task": tid,
            "output": text,
            # Lets `--right-from gen` notice when the skill changed after generation.
            "system_prompt_sha": prompt_sha(system_prompt),
            "model": (res.get("modelUsage") and next(iter(res["modelUsage"]), None)),
            "num_turns": res.get("num_turns"),
            "total_cost_usd": res.get("total_cost_usd"),
            "duration_ms": res.get("duration_ms"),
            "session_id": res.get("session_id"),
        }
        out = p["gen"] / f"{tid}.json"
        out.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        cost = record["total_cost_usd"]
        print(f"{tid[:38]:40} {len(text):>6} {str(record['num_turns']):>5} "
              f"{cost if cost is None else f'{cost:.4f}':>7}  {out.relative_to(ROOT)}")
    return 0


def prompt_sha(system_prompt: str) -> str:
    return hashlib.sha256(system_prompt.encode("utf-8")).hexdigest()[:12]


def generated_outputs(skill: str) -> dict:
    """Generations on disk. Warns per task when the skill changed since then:
    results/ persists across runs, and validating against text the current
    skill never produced reports a discrimination that no longer holds."""
    d = paths(skill)["gen"]
    if not d.is_dir():
        return {}
    current = prompt_sha(skill_system_prompt(skill))
    out = {}
    for f in sorted(d.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec.get("system_prompt_sha") != current:
            sys.stderr.write(
                f"warning: {f.relative_to(ROOT)} was generated from a different "
                f"SKILL.md/references ({rec.get('system_prompt_sha')} != {current}); regenerate\n"
            )
        out[rec["task"]] = rec["output"]
    return out


PSEUDO_TOOL_CALL = re.compile(r"<(invoke|function_calls)\b")


def is_pseudo_tool_call(text: str) -> bool:
    """True when a tools-off generation emitted a tool call instead of an answer."""
    return PSEUDO_TOOL_CALL.search(text) is not None


def grader_failures(grader: dict, output: str) -> list:
    cfg = grader.get("config") or {}
    kind, name = grader.get("type"), grader.get("name")
    if kind == "text":
        return [f"{name}: no match for {p!r}" for p in cfg.get("regex_match") or [] if not re.search(p, output)] + [
            f"{name}: forbidden match for {p!r}" for p in cfg.get("regex_not_match") or [] if re.search(p, output)
        ]
    if kind == "code":
        # Assertions are short expressions over `output` written in this repo's eval.yaml files.
        return [
            f"{name}: assertion failed: {a}" for a in cfg.get("assertions") or []
            if not eval(a, {"__builtins__": {"len": len}}, {"output": output})
        ]
    raise EvalInputError(f"unsupported grader type {kind!r} in grader {name!r}")


def task_failures(eval_graders: list, task: dict, output: str) -> list:
    """Every check the output fails; empty means the task passes."""
    expected = task.get("expected") or {}
    low = output.lower()
    out = [f"output_contains: missing {s!r}" for s in expected.get("output_contains") or [] if s.lower() not in low]
    out += [f"output_not_contains: found {s!r}" for s in expected.get("output_not_contains") or [] if s.lower() in low]
    for g in eval_graders + (task.get("graders") or []):
        out += grader_failures(g, output)
    return out


def cmd_grade(args: argparse.Namespace) -> int:
    """Grade real outputs: a JSON object mapping task id to the text a run produced."""
    tasks = load_tasks(args.skill)
    outputs = json.loads(pathlib.Path(args.outputs).read_text(encoding="utf-8"))
    unknown = sorted(set(outputs) - set(tasks))
    if unknown or not outputs:
        sys.stderr.write(f"unknown task ids: {unknown}\n" if unknown else "no outputs to grade\n")
        return 1
    eval_graders = (load_yaml(paths(args.skill)["eval"]) or {}).get("graders") or []
    failed = 0
    for tid in sorted(outputs):
        failures = task_failures(eval_graders, tasks[tid], outputs[tid])
        failed += bool(failures)
        print(f"{'FAIL' if failures else 'pass'}  {tid}")
        for f in failures:
            print(f"      {f}")
    print(f"\n{len(outputs) - failed}/{len(outputs)} tasks pass ({len(tasks) - len(outputs)} not run)")
    return 1 if failed else 0


def cmd_validate(args: argparse.Namespace) -> int:
    p = paths(args.skill)
    if not p["table"].exists():
        sys.stderr.write(f"missing table: {p['table'].relative_to(ROOT)}\n")
        return 1
    tasks = load_tasks(args.skill)
    if not tasks:
        # Grading nothing is not a pass. A tool whose whole job is catching
        # assertions that survive wrong output must not survive zero output.
        sys.stderr.write("no tasks were graded -- nothing was validated\n")
        return 1
    table = load_yaml(p["table"]) or {}
    sides = {side: table.get(side) or {} for side in ("right", "wrong")}
    if args.right_from == "gen":
        # Real model outputs override the hand-written entries where they exist;
        # tasks without a generation fall back to the table.
        gen = generated_outputs(args.skill)
        if not gen:
            sys.stderr.write(f"no generations yet -- run: eval-fixture.py generate {args.skill}\n")
            return 1
        sides["right"] = {**sides["right"], **gen}
        print(f"right side: {len(gen)} task(s) from results/{args.skill}-gen")
    for side, outputs in sides.items():
        missing = sorted(set(tasks) - set(outputs))
        if missing:
            sys.stderr.write(f"table[{side}] missing entries: {missing}\n")
            return 1

    eval_graders = (load_yaml(p["eval"]) or {}).get("graders") or []
    print(f"\n{'task':40} {'right':>7} {'wrong':>7}  verdict")
    print("-" * 74)
    defects = []
    for tid in sorted(tasks):
        r = not task_failures(eval_graders, tasks[tid], sides["right"][tid])
        w = not task_failures(eval_graders, tasks[tid], sides["wrong"][tid])
        if r and not w:
            verdict = "discriminates"
        elif not r:
            verdict = "DEFECT: correct output fails"
            defects.append(tid)
        else:
            verdict = "DEFECT: incorrect output passes"
            defects.append(tid)
        print(f"{tid[:38]:40} {'pass' if r else 'FAIL':>7} {'pass' if w else 'fail':>7}  {verdict}")

    print(f"\n{len(tasks) - len(defects)}/{len(tasks)} tasks discriminate")
    if defects:
        print("grader defects:", ", ".join(defects))
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="grade both sides of validation.yaml and report")
    p_val.add_argument("skill")
    p_val.add_argument("--right-from", choices=("table", "gen"), default="table",
                       help="right side source: validation.yaml or results/<skill>-gen")
    p_val.set_defaults(func=cmd_validate)

    p_grade = sub.add_parser("grade", help="grade real run outputs ({task id: output} JSON)")
    p_grade.add_argument("skill")
    p_grade.add_argument("--outputs", required=True, help="JSON file: {task id: output text}")
    p_grade.set_defaults(func=cmd_grade)

    p_gen = sub.add_parser("generate", help="real output via hermetic `claude -p` (bills quota)")
    p_gen.add_argument("skill")
    p_gen.add_argument("--task", action="append", help="task id; repeatable; default all")
    p_gen.add_argument("--model", help="pin a model; default is the CLI built-in (settings are skipped)")
    p_gen.set_defaults(func=cmd_generate)
    return parser


if __name__ == "__main__":
    parsed = build_parser().parse_args()
    try:
        sys.exit(parsed.func(parsed))
    except EvalInputError as exc:
        sys.exit(f"error: {exc}")
