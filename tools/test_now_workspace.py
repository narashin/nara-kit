#!/usr/bin/env python3
"""Tests for evals/nara-now/fixtures/make_workspace.py (stdlib unittest).

Run: python3 -I tools/test_now_workspace.py
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "evals" / "nara-now" / "fixtures" / "make_workspace.py"
_spec = importlib.util.spec_from_file_location("make_workspace", SCRIPT)
if _spec is None or _spec.loader is None:
    raise ImportError("cannot load make_workspace.py")
mw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mw)

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


class Workspaces(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def make(self, scenario: str, now: datetime = NOW) -> Path:
        repo = self.root / f"{scenario}-{now:%Y%m%d}"
        mw.build(scenario, repo, now)
        return repo

    def test_every_scenario_is_a_clean_repo_that_hides_the_skill_copy(self) -> None:
        for scenario in mw.SCENARIOS:
            repo = self.make(scenario)
            (repo / ".claude" / "skills").mkdir(parents=True)
            (repo / ".claude" / "skills" / "x.md").write_text("x", encoding="utf-8")
            self.assertEqual(git(repo, "status", "--short"), "", scenario)
            self.assertNotEqual(git(repo, "branch", "--show-current"), "main", scenario)

    def test_requirements_age_does_not_depend_on_the_day_it_runs(self) -> None:
        for now in (NOW, NOW + timedelta(days=31)):
            text = (self.make("stale-requirements", now) / "docs/requirements.md").read_text(encoding="utf-8")
            found = re.search(r"fetched_at: (\S+)", text)
            assert found is not None
            self.assertEqual((now - datetime.fromisoformat(found[1])).days, 10)

    def test_handoff_baseline_is_two_commits_behind(self) -> None:
        repo = self.make("plan-progress")
        found = re.search(r"HEAD: `(\w+)`", (repo / "docs/handoff.md").read_text(encoding="utf-8"))
        assert found is not None
        self.assertEqual(git(repo, "rev-list", "--count", f"{found[1]}..HEAD"), "2")

    def test_done_units_have_passing_tests(self) -> None:
        for scenario, ran in {"plan-progress": 4, "gap-p0": 4, "stale-requirements": 1, "drafting-bundle": 1}.items():
            out = subprocess.run([sys.executable, "-m", "unittest"], cwd=self.make(scenario), capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn(f"Ran {ran} test", out.stderr, scenario)

    def test_each_scenario_holds_only_its_documents(self) -> None:
        docs = {s: sorted(git(self.make(s), "ls-files", "docs").split()) for s in mw.SCENARIOS}
        self.assertEqual(docs, {
            "plan-progress": ["docs/handoff.md", "docs/plan.md", "docs/product/gift-card/prd.md", "docs/requirements.md"],
            "stale-requirements": ["docs/requirements.md"],
            "gap-p0": ["docs/gap.md", "docs/plan.md", "docs/requirements.md"],
            "drafting-bundle": ["docs/product/gift-card/prd.md", "docs/product/refund-window/prd.md"],
        })


if __name__ == "__main__":
    unittest.main()
