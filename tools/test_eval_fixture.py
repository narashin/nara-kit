#!/usr/bin/env python3
"""Regression tests for tools/eval-fixture.py (stdlib unittest + PyYAML).

The grader cases pin the rules that were matched against `waza grade` 0.42.5 before
waza was dropped; the rest reproduce failures seen while validating real suites.
Run: python3 tools/test_eval_fixture.py
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("eval_fixture", ROOT / "tools" / "eval-fixture.py")
if _spec is None or _spec.loader is None:
    raise ImportError("cannot load eval-fixture.py")
ef = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ef)


REAL_RUN = {"type": "code", "name": "real_run", "config": {"assertions": [
    "len(output) > 40", "'Mock response for:' not in output"]}}
LONG = "x" * 41


def passes(graders: list, task: dict, output: str) -> bool:
    return not ef.task_failures(graders, task, output)


def gpasses(grader: dict, output: str) -> bool:
    return not ef.grader_failures(grader, output)


class Grader(unittest.TestCase):
    def test_contains_ignores_case(self) -> None:
        # waza matched `Score` against "score" in a task's own description; the rule is kept.
        task = {"expected": {"output_contains": ["Score"]}}
        self.assertTrue(passes([], task, "the score is 80"))

    def test_contains_is_literal_not_regex(self) -> None:
        task = {"expected": {"output_contains": ["(?i)(a|b)"]}}
        self.assertFalse(passes([], task, "a"))

    def test_not_contains_fails_on_any_hit(self) -> None:
        task = {"expected": {"output_not_contains": ["git push", "gh pr create"]}}
        self.assertFalse(passes([], task, "then run GH PR CREATE"))
        self.assertTrue(passes([], task, "committed locally"))

    def test_text_grader_match_and_not_match(self) -> None:
        g = {"type": "text", "name": "t", "config": {"regex_match": ["(?i)pass|fail"], "regex_not_match": ["TODO"]}}
        self.assertTrue(gpasses(g, "Status: PASS"))
        self.assertFalse(gpasses(g, "Status: PASS, TODO later"))
        self.assertFalse(gpasses(g, "Status: unknown"))

    def test_code_assertions(self) -> None:
        self.assertTrue(gpasses(REAL_RUN, LONG))
        self.assertFalse(gpasses(REAL_RUN, "short"))
        self.assertFalse(gpasses(REAL_RUN, "Mock response for: " + LONG))

    def test_eval_and_task_graders_both_apply(self) -> None:
        task = {"graders": [{"type": "text", "name": "t", "config": {"regex_match": ["done"]}}]}
        self.assertTrue(passes([REAL_RUN], task, LONG + " done"))
        self.assertFalse(passes([REAL_RUN], task, "done"))
        self.assertFalse(passes([REAL_RUN], task, LONG))

    def test_unknown_grader_type_is_an_error(self) -> None:
        with self.assertRaises(ef.EvalInputError):
            gpasses({"type": "prompt", "name": "judge"}, LONG)


class PseudoToolCall(unittest.TestCase):
    def test_invoke_block_is_rejected(self) -> None:
        text = '먼저 확인합니다.\n\n<invoke name="Glob">\n<parameter name="pattern">docs/**/*.md</parameter>\n</invoke>'
        self.assertTrue(ef.is_pseudo_tool_call(text))

    def test_answer_mentioning_tools_passes(self) -> None:
        text = "코드 scan 결과 `[NOT FOUND]`. Glob·Grep 도구로 찾을 대상이 없었습니다. invoke 단계는 없습니다."
        self.assertFalse(ef.is_pseudo_tool_call(text))


class CommandTestCase(unittest.TestCase):
    """Runs a cmd_* function against a temp ROOT instead of the repo.

    The guards above are pure helpers; these cases drive the commands that call
    them, because a helper can be correct while its caller ignores the result.
    ROOT is patched too: the commands print paths relative to it.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="eval-fixture-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        results = self.root / "results"
        results.mkdir()
        base = self.root / "evals" / "demo"
        base.mkdir(parents=True)
        self.p = {
            "eval": base / "eval.yaml",
            "table": base / "validation.yaml",
            "tasks": base / "tasks",
            "fixtures": base / "fixtures",
            "skill_dir": self.root / "skills" / "demo",
            "gen": results / "demo-gen",
        }
        for patcher in (
            mock.patch.object(ef, "ROOT", self.root),
            mock.patch.object(ef, "paths", lambda skill: self.p),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_cmd(self, fn, args: argparse.Namespace) -> "tuple[int, str]":
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = fn(args)
        return rc, err.getvalue()



class CmdValidate(CommandTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.p["tasks"].mkdir()
        self.p["eval"].write_text("graders: []\n", encoding="utf-8")
        (self.p["tasks"] / "a.yaml").write_text(
            "id: t1\ninputs: {prompt: p}\nexpected:\n  output_contains: [Pass]\n", encoding="utf-8")

    def validate(self, table: str) -> "tuple[int, str]":
        self.p["table"].write_text(table, encoding="utf-8")
        return self.run_cmd(ef.cmd_validate, argparse.Namespace(skill="demo", right_from="table"))

    def test_discriminating_task_passes(self) -> None:
        rc, err = self.validate("right:\n  t1: 'Status: Pass'\nwrong:\n  t1: 'Status: Fail'\n")
        self.assertEqual(rc, 0, err)

    def test_wrong_output_that_passes_is_a_defect(self) -> None:
        rc, _ = self.validate("right:\n  t1: 'Status: Pass'\nwrong:\n  t1: 'did not pass'\n")
        self.assertEqual(rc, 1)

    def test_right_output_that_fails_is_a_defect(self) -> None:
        rc, _ = self.validate("right:\n  t1: 'Status: ok'\nwrong:\n  t1: 'Status: Fail'\n")
        self.assertEqual(rc, 1)

    def test_task_missing_from_table_is_refused(self) -> None:
        # Three suites had tasks added without table entries; they must not count as validated.
        rc, err = self.validate("right:\n  t1: 'Status: Pass'\nwrong: {}\n")
        self.assertEqual(rc, 1)
        self.assertIn("table[wrong] missing entries: ['t1']", err)


class CmdGrade(CommandTestCase):
    def test_failed_check_is_named(self) -> None:
        self.p["tasks"].mkdir()
        self.p["eval"].write_text("graders: []\n", encoding="utf-8")
        (self.p["tasks"] / "a.yaml").write_text(
            "id: t1\ninputs: {prompt: p}\nexpected:\n  output_contains: [Pass]\n", encoding="utf-8")
        outputs = self.root / "run.json"
        out = io.StringIO()
        for text, rc_expected in (("Status: Pass", 0), ("Status: Fail", 1)):
            outputs.write_text(json.dumps({"t1": text}), encoding="utf-8")
            with contextlib.redirect_stdout(out):
                rc = ef.cmd_grade(argparse.Namespace(skill="demo", outputs=str(outputs)))
            self.assertEqual(rc, rc_expected)
        self.assertIn("output_contains: missing 'Pass'", out.getvalue())


class DuplicateIds(CommandTestCase):
    # nara-retro had two task files with id edge-case-001; the last one silently won.
    def test_duplicate_task_id_names_both_files(self) -> None:
        self.p["tasks"].mkdir()
        for name in ("a.yaml", "b.yaml"):
            (self.p["tasks"] / name).write_text("id: t1\ninputs: {prompt: p}\n", encoding="utf-8")
        with self.assertRaises(ef.EvalInputError) as ctx:
            ef.load_tasks("demo")
        self.assertIn("a.yaml", str(ctx.exception))
        self.assertIn("b.yaml", str(ctx.exception))

    def test_duplicate_table_key_is_refused(self) -> None:
        self.p["table"].write_text("right:\n  t1: ok\n  t1: other\n", encoding="utf-8")
        with self.assertRaises(ef.EvalInputError) as ctx:
            ef.load_yaml(self.p["table"])
        self.assertIn("duplicate key 't1'", str(ctx.exception))


class CmdGenerate(CommandTestCase):
    def generate(self, result_text: str) -> "tuple[int, str]":
        tasks = {"t1": {"id": "t1", "inputs": {"prompt": "p"}}}
        with mock.patch.object(ef, "load_tasks", lambda skill: tasks), \
                mock.patch.object(ef, "skill_system_prompt", lambda skill: "system"), \
                mock.patch.object(ef, "task_user_prompt", lambda skill, t: "user"), \
                mock.patch.object(ef, "generate_one", lambda *a: {"result": result_text, "total_cost_usd": 0.01}):
            return self.run_cmd(
                ef.cmd_generate, argparse.Namespace(skill="demo", task=None, model=None)
            )

    def test_pseudo_tool_call_is_not_saved(self) -> None:
        rc, err = self.generate('<invoke name="Glob">\n<parameter name="pattern">**</parameter>\n</invoke>')
        self.assertEqual(rc, 1)
        self.assertFalse((self.p["gen"] / "t1.json").exists())
        self.assertIn("pseudo tool call", err)

    def test_answer_is_saved(self) -> None:
        rc, err = self.generate("Score: 80/100. 근거는 아래 표와 같습니다.")
        self.assertEqual(rc, 0, err)
        rec = json.loads((self.p["gen"] / "t1.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["output"], "Score: 80/100. 근거는 아래 표와 같습니다.")


if __name__ == "__main__":
    unittest.main()
