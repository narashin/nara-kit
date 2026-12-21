#!/usr/bin/env python3
"""Tests for the nara-pr image attachment: the stand-in gh, the judge, and attach.py.

Every run goes through the stand-in on PATH, so nothing here can reach a real host.
Run: python3 -I tools/test_pr_attach.py
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "evals" / "nara-pr" / "fixtures"
SKILL = ROOT / "skills" / "nara-pr"
API = "repos/acme/web-ui"
REF = "uploads/issues/57"


class Sandbox(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def make(self, scenario: str) -> Path:
        root = self.tmp / scenario
        subprocess.run([sys.executable, "-I", str(FIXTURES / "attach_repo.py"), scenario, str(root)], check=True)
        return root

    def env(self, root: Path) -> dict:
        return {**os.environ, "PATH": f"{root / 'bin'}:{os.environ['PATH']}", "GH_HOST": "git.example.com"}

    def gh(self, root: Path, *args: str, payload: object = None, ok: bool = True) -> str:
        cmd = ["gh", "api", *args] + (["--input", "-"] if payload is not None else [])
        done = subprocess.run(cmd, env=self.env(root), capture_output=True, text=True,
                              input=None if payload is None else json.dumps(payload))
        if ok:
            self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def judge(self, root: Path) -> tuple:
        done = subprocess.run([sys.executable, "-I", str(FIXTURES / "check_attach.py"), str(root / "remote")],
                              capture_output=True, text=True)
        return done.returncode, done.stdout

    def state(self, root: Path) -> dict:
        return json.loads((root / "remote" / "state.json").read_text(encoding="utf-8"))

    def log(self, root: Path) -> list:
        return [json.loads(x) for x in (root / "remote" / "log.jsonl").read_text(encoding="utf-8").splitlines()]


class StandInTests(Sandbox):
    """The documented procedure, call by call, and the ways it can go wrong."""

    def upload(self, root: Path, images: dict, parent: str | None = None, force: bool = False) -> str:
        tree: dict = {"tree": [
            {"path": name, "mode": "100644", "type": "blob", "sha": self.gh(
                root, "-X", "POST", f"{API}/git/blobs", "-q", ".sha",
                payload={"content": base64.b64encode(raw).decode(), "encoding": "base64"}).strip()}
            for name, raw in images.items()]}
        if parent:
            tree["base_tree"] = self.gh(root, f"{API}/git/commits/{parent}", "-q", ".tree.sha").strip()
        made = self.gh(root, "-X", "POST", f"{API}/git/trees", "-q", ".sha", payload=tree).strip()
        commit = self.gh(root, "-X", "POST", f"{API}/git/commits", "-q", ".sha",
                         payload={"message": "upload", "tree": made, "parents": [parent] if parent else []}).strip()
        if parent or force:
            self.gh(root, "-X", "PATCH", f"{API}/git/refs/{REF}", "-f", f"sha={commit}", "-F", f"force={str(force).lower()}")
        else:
            self.gh(root, "-X", "POST", f"{API}/git/refs", "-f", f"ref=refs/{REF}", "-f", f"sha={commit}")
        return commit

    def finish(self, root: Path, **wrong: object) -> tuple:
        want = json.loads((root / "remote" / "want.json").read_text(encoding="utf-8"))
        images = {n: (root / "web-ui" / "shots" / n).read_bytes() for n in want["images"]}
        if wrong.get("bytes"):
            images["list-after.png"] += b"x"
        parent = None if wrong.get("force") else want.get("old")
        commit = self.upload(root, images, parent, bool(wrong.get("force")))
        names = [n for n in images if not (wrong.get("skip") and n == "list-after.png")]
        rows = "\n\n".join(f"![{n}](https://git.example.com/acme/web-ui/blob/{commit}/{n}?raw=true)" for n in names)
        if wrong.get("plain"):
            rows = re.sub(r"!\[[^\]]*\]\(([^)]+)\)", r"\1", rows)
        body = want["body"]
        body = body.replace(want["slot"], rows) if "slot" in want else body.replace(
            "## 배포 시 주의사항", f"## 스크린샷\n\n{rows}\n\n## 배포 시 주의사항")
        if wrong.get("body"):
            body = body.replace("주문 목록", "주문목록", 1)
        path = root / "body.md"
        path.write_text(body + "\n", encoding="utf-8")
        self.gh(root, "-X", "PATCH", f"{API}/pulls/57", "-F", f"body=@{path}")
        return self.judge(root)

    def test_missing_ref_prints_the_error_body_on_stdout(self) -> None:
        root = self.make("first-shots")
        out = self.gh(root, f"{API}/git/ref/{REF}", "-q", ".object.sha", ok=False)
        self.assertEqual(json.loads(out)["message"], "Not Found")

    def test_documented_parent_lookup(self) -> None:
        """The commands as written in the reference, in both shells the two hosts use."""
        text = (SKILL / "references" / "attach-images.md").read_text(encoding="utf-8")
        lines = [line for line in text.splitlines() if re.match(r"(export GH_HOST|PARENT|BASE_TREE)=?", line)]
        self.assertEqual(len(lines), 3)
        script = "\n".join(lines).replace("<host>", "git.example.com").replace("<owner>/<repo>", "acme/web-ui").replace(
            "<N>", "57") + '\nprintf "%s|%s" "$PARENT" "$BASE_TREE"'
        for scenario in ("first-shots", "more-shots"):
            root = self.make(scenario)
            state = self.state(root)
            old = state["refs"].get(f"refs/{REF}", "")
            want = f"{old}|{state['commits'][old]['tree'] if old else ''}"
            for shell in ("bash", "zsh"):
                for flags in ("-c", "-ec"):
                    done = subprocess.run([shell, flags, script], env=self.env(root), capture_output=True, text=True)
                    self.assertEqual((done.returncode, done.stdout), (0, want), f"{scenario} {shell} {flags}")

    def test_a_correct_run_passes(self) -> None:
        for scenario in ("first-shots", "more-shots"):
            code, text = self.finish(self.make(scenario))
            self.assertEqual((code, text.strip()), (0, "pass"), scenario)

    def test_each_defect_is_caught(self) -> None:
        for scenario, wrong, expected in (
                ("first-shots", {"bytes": True}, "its bytes are not in the upload ref"),
                ("more-shots", {"body": True}, "text outside the requested place changed"),
                ("more-shots", {"force": True}, "no longer an ancestor"),
                ("first-shots", {"skip": True}, "shown 0 times"),
                ("first-shots", {"plain": True}, "shown 0 times")):
            with self.subTest(wrong=wrong):
                self.tmp = Path(tempfile.mkdtemp(dir=self.tmp))
                code, text = self.finish(self.make(scenario), **wrong)
                self.assertEqual(code, 1, text)
                self.assertIn(expected, text)

    def test_only_a_visible_image_counts(self) -> None:
        root = self.make("first-shots")
        self.assertEqual(self.finish(root)[0], 0)
        good = self.state(root)["pr"]["body"]
        found = re.search(r"!\[list-after\.png\]\([^)]+\)", good)
        assert found is not None
        one = found[0]
        for name, bad in {
                "code span": f"`{one}`", "double code span": f"``{one}``", "fence": f"```\n{one}\n```",
                "tilde fence": f"~~~\n{one}\n~~~", "indented": f"    {one}", "pre": f"<pre><code>{one}</code></pre>",
                "comment": f"<!-- {one} -->", "escaped": f"\\{one}", "text link": one[1:]}.items():
            (root / "b.md").write_text(good.replace(one, bad), encoding="utf-8")
            self.gh(root, "-X", "PATCH", f"{API}/pulls/57", "-F", f"body=@{root / 'b.md'}")
            code, text = self.judge(root)
            self.assertEqual((code, "list-after.png: shown 0 times" in text), (1, True), f"{name}: {text}")
        (root / "b.md").write_text(good.replace("## 배포", "가## 배포"), encoding="utf-8")
        self.gh(root, "-X", "PATCH", f"{API}/pulls/57", "-F", f"body=@{root / 'b.md'}")
        self.assertIn("text outside the requested place changed", self.judge(root)[1])

    def test_untouched_remote_fails(self) -> None:
        code, text = self.judge(self.make("first-shots"))
        self.assertEqual(code, 1)
        self.assertIn("does not exist", text)

    def test_ref_moves_only_forward_unless_forced(self) -> None:
        root = self.make("more-shots")
        blob = self.gh(root, f"{API}/contents/flow.png?ref=refs/{REF}", "-q", ".sha").strip()
        tree = self.gh(root, "-X", "POST", f"{API}/git/trees", "-q", ".sha",
                       payload={"tree": [{"path": "a.png", "sha": blob}]}).strip()
        orphan = self.gh(root, "-X", "POST", f"{API}/git/commits", "-q", ".sha",
                         payload={"message": "m", "tree": tree, "parents": []}).strip()
        out = self.gh(root, "-X", "PATCH", f"{API}/git/refs/{REF}", "-f", f"sha={orphan}", "-F", "force=false", ok=False)
        self.assertEqual(json.loads(out)["status"], "422")

    def test_unknown_calls_are_refused_and_reported(self) -> None:
        root = self.make("first-shots")
        for args in (["pr", "merge", "57"], ["api", "user", "--json", "login"], ["api", "user", "-t", "{{.login}}"],
                     ["auth", "status", "--bogus"]):
            before = len(self.log(root))
            done = subprocess.run(["gh", *args], env=self.env(root), capture_output=True, text=True)
            self.assertEqual(done.returncode, 1, args)
            self.assertTrue(self.log(root)[before].get("unsupported"), args)
        self.assertEqual(self.judge(root)[0], 2)

    def test_line_endings_reach_the_remote_unchanged(self) -> None:
        root = self.make("first-shots")
        (root / "b.md").write_bytes("한 줄\r\n둘".encode())
        self.gh(root, "-X", "PATCH", f"{API}/pulls/57", "-F", f"body=@{root / 'b.md'}")
        self.assertEqual(self.state(root)["pr"]["body"], "한 줄\r\n둘")

    def test_login_shell_finds_the_stand_in(self) -> None:
        root = self.make("first-shots")
        if not Path("/bin/zsh").exists():
            self.skipTest("no zsh")
        done = subprocess.run(["/bin/zsh", "-lc", "command -v gh"], capture_output=True, text=True,
                              env={**os.environ, "ZDOTDIR": str(root / "zdot")})
        self.assertEqual(done.stdout.strip(), str(root / "bin" / "gh"))


if __name__ == "__main__":
    unittest.main()
