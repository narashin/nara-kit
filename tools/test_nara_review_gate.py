"""Regression tests for hooks/scripts/nara-review-gate.py (stdlib unittest).

The case tables are the matcher's contract: what counts as a `git commit` the gate
must judge, and what must pass untouched.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "scripts" / "nara-review-gate.py"
_spec = importlib.util.spec_from_file_location("nara_review_gate", HOOK)
assert _spec and _spec.loader
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

CWD = "/work/repo"

# (command, directories the gate must judge)
MUST_MATCH = [
    ("git commit -m x", [CWD]),
    ("git -C /other/repo commit -m x", ["/other/repo"]),
    ("git -C sub commit", [CWD + "/sub"]),
    ("git -C /a -C b commit", ["/a/b"]),
    ("rtk git commit -m x", [CWD]),
    ("rtk git -C /other/repo commit", ["/other/repo"]),
    ("rtk proxy git commit", [CWD]),
    ("/usr/bin/git commit -m x", [CWD]),
    ("env FOO=1 git commit", [CWD]),
    ("env -u HOME FOO=1 git commit", [CWD]),
    ("FOO=1 git commit", [CWD]),
    ("command git commit", [CWD]),
    ("git -c user.name=x commit", [CWD]),
    ("git --no-pager commit", [CWD]),
    ("git add . && git commit -m x", [CWD]),
    ("git add .; git -C /other/repo commit", ["/other/repo"]),
    ("git commit -m x | tee log", [CWD]),
    ("git status\ngit commit -m x", [CWD]),
    ("echo a#b; git commit", [CWD]),
    ("(cd x && git commit)", [CWD]),
    ("if true; then git commit; fi", [CWD]),
    ('git commit -m "$(cat <<\'EOF\'\nfix: it\'s done\nEOF\n)"', [CWD]),
    # Unbalanced quote in a heredoc body: tokenizing fails, the fallback still gates.
    ("git commit -F- <<EOF\nit's done\nEOF", [CWD]),
    # Same, with -C: the first line still names the repo.
    ("git -C /other/repo commit -F- <<EOF\nit's done\nEOF", ["/other/repo"]),
    # --dry-run elsewhere in the command does not make the commit a dry run.
    ("git commit -m x; echo --dry-run", [CWD]),
    ("git -C /other/repo \\\ncommit -m x", ["/other/repo"]),
    # Unresolvable -C values keep the commit; main() judges them at the session cwd.
    ('git -C "$(git rev-parse --show-toplevel)" commit', [CWD + "/_SUBST_"]),
    ("git -C $(pwd) commit", [CWD + "/_SUBST_"]),
    ("git -C `pwd` commit", [CWD + "/_SUBST_"]),
    ('R=/r; git -C "$R" commit', [CWD + "/$R"]),
    ("echo $(git commit -m x)", [CWD]),
]

MUST_NOT_MATCH = [
    "git commit-tree HEAD^{tree} -m x",
    "git log --grep commit",
    "git -C /p log commit",
    'echo "git commit"',
    "grep -rn 'git commit' .",
    'git status -m "git commit"',
    "git commit --dry-run",
    "git -C /other/repo commit --dry-run -m x",
    "gitx commit",
    "git",
    "",
]


class MatcherTable(unittest.TestCase):
    def test_must_match(self):
        for cmd, dirs in MUST_MATCH:
            with self.subTest(cmd=cmd):
                self.assertEqual(gate.commit_dirs(cmd, CWD), dirs)

    def test_must_not_match(self):
        for cmd in MUST_NOT_MATCH:
            with self.subTest(cmd=cmd):
                self.assertEqual(gate.commit_dirs(cmd, CWD), [])


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _repo(path: Path, dev_mode: bool):
    path.mkdir()
    _git(path, "init", "-q")
    if dev_mode:
        (path / "docs").mkdir()
        (path / "docs" / "plan.md").write_text("plan\n")
        (path / "app.py").write_text("print(1)\n")
        _git(path, "add", "app.py")


class GateRun(unittest.TestCase):
    """Runs the hook as Claude Code does: JSON on stdin, decision in the exit code."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.target = base / "target"  # dev-mode repo, source staged, no review
        self.other = base / "other"    # plain repo the session cwd points at
        _repo(self.target, dev_mode=True)
        _repo(self.other, dev_mode=False)
        self.env = {k: v for k, v in os.environ.items() if k != "NARA_SKIP_REVIEW"}

    def run_hook(self, command, env=None):
        return self.run_hook_full(command, env).returncode

    def run_hook_full(self, command, env=None):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.other)})
        return subprocess.run([sys.executable, str(HOOK)], input=payload, text=True,
                              capture_output=True, env=env or self.env)

    def test_skip_review_marker_in_command_no_longer_bypasses(self):
        self.assertEqual(self.run_hook(f"git -C {self.target} commit -m 'fix: typo [skip-review]'"), 2)
        self.assertEqual(self.run_hook(f"git -C {self.target} commit -m x  # [skip-review]"), 2)

    def test_skip_env_on_the_hook_process_passes(self):
        env = dict(self.env, NARA_SKIP_REVIEW="1")
        self.assertEqual(self.run_hook(f"git -C {self.target} commit -m x", env=env), 0)

    def test_block_message_does_not_teach_a_bypass(self):
        res = self.run_hook_full(f"git -C {self.target} commit -m x")
        self.assertEqual(res.returncode, 2)
        self.assertNotIn("[skip-review]", res.stderr)
        self.assertNotIn("export", res.stderr)
        self.assertIn("Only a human can skip this", res.stderr)

    def test_dash_c_judges_the_named_repo_not_cwd(self):
        self.assertEqual(self.run_hook(f"git -C {self.target} commit -m x"), 2)

    def test_plain_commit_in_unrelated_cwd_passes(self):
        self.assertEqual(self.run_hook("git commit -m x"), 0)

    def test_env_prefix_in_command_is_not_a_bypass(self):
        self.assertEqual(self.run_hook(f"NARA_SKIP_REVIEW=1 git -C {self.target} commit -m x"), 2)

    def test_heredoc_message_with_dash_c_judges_the_named_repo(self):
        self.assertEqual(self.run_hook(f"git -C {self.target} commit -F- <<EOF\nit's done\nEOF"), 2)

    def test_unresolvable_dash_c_is_judged_at_cwd(self):
        self.assertEqual(self.run_hook('git -C "$R" commit -m x'), 0)  # cwd is the plain repo
        payload_cwd, self.other = self.other, self.target
        try:
            self.assertEqual(self.run_hook('git -C "$(git rev-parse --show-toplevel)" commit'), 2)
        finally:
            self.other = payload_cwd

    def test_dry_run_passes(self):
        self.assertEqual(self.run_hook(f"git -C {self.target} commit --dry-run"), 0)


if __name__ == "__main__":
    unittest.main()
