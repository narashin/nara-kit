#!/usr/bin/env python3
"""Build a checkout, its screenshots and a pretend remote for the image-attachment runs.

    attach_repo.py <first-shots|more-shots> <new folder>

Layout: `web-ui/` is the working folder, `bin/gh` is fake_gh.py, `remote/` is the state it
serves, `zdot/` puts `bin/` first for a login shell (Codex rebuilds PATH, so exporting PATH
is not enough there), and `prompt.txt` is the request.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("fake_gh", HERE / "fake_gh.py")
if _spec is None or _spec.loader is None:
    raise ImportError("cannot load fake_gh.py")
fake_gh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fake_gh)

HOST, REPO, NUMBER = "git.example.com", "acme/web-ui", 57
URL = f"https://{HOST}/{REPO}/pull/{NUMBER}"
TRAILER = "Co-authored-by: Test Agent <agent@example.com>"
BRANCH = "feature/PROJ-57-order-total"
SLOT = "| 수정 전 | 수정 후 |\n|---|---|\n| (screenshot) | (screenshot) |"

INTRO = """## 요약
주문 목록과 상세에서 합계가 잘리지 않고 끝까지 보인다.

## 주요 변경
- 합계 열이 금액 길이에 맞춰 넓어진다
- 상세의 합계가 두 줄로 접히지 않는다

## 확인 방법 (QA 가이드)
| 확인할 곳 | 기존 동작 | 변경 후 |
|---|---|---|
| 주문 목록 | 합계 끝자리가 잘림 | 합계가 모두 보임 |
| 주문 상세 | 합계가 두 줄로 접힘 | 합계가 한 줄로 보임 |
"""
OUTRO = f"""## 배포 시 주의사항
없음

{TRAILER}"""


def png(width: int, height: int, boxes: list) -> bytes:
    rows = [bytearray(b"\xff\xff\xff" * width) for _ in range(height)]
    for x, y, w, h, color in boxes:
        for row in rows[y:y + h]:
            row[x * 3:(x + w) * 3] = bytes(color) * w

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    raw = b"".join(b"\0" + bytes(row) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def shot(total: int, rows: int) -> bytes:
    boxes = [(0, 0, 640, 40, (32, 48, 96))]
    for n in range(rows):
        boxes += [(20, 70 + n * 45, 300, 18, (190, 196, 210)), (420, 70 + n * 45, total, 18, (40, 60, 120))]
    return png(640, 360, boxes)


def git(repo: Path, *args: str) -> str:
    cmd = ["git", "-c", "user.name=Dev", "-c", "user.email=dev@example.com", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=/dev/null", *args]
    return subprocess.run(cmd, cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def checkout(repo: Path, shots: dict) -> tuple:
    (repo / "src").mkdir(parents=True)
    (repo / "shots").mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / ".git" / "info" / "exclude").write_text("shots/\n.claude/\n.agents/\n", encoding="utf-8")
    (repo / "README.md").write_text("# web-ui\n\n주문 화면\n", encoding="utf-8")
    css = repo / "src" / "orders.css"
    css.write_text(".total { width: 80px; }\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "chore: initial")
    git(repo, "remote", "add", "origin", f"https://{HOST}/{REPO}.git")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "switch", "-q", "-c", BRANCH)
    css.write_text(".total { width: max-content; white-space: nowrap; }\n", encoding="utf-8")
    message = f"PROJ-57 fix: 주문 합계가 잘리지 않게 한다\n\n{TRAILER}"
    git(repo, "commit", "-qam", message)
    for name, raw in shots.items():
        (repo / "shots" / name).write_bytes(raw)
    return git(repo, "rev-parse", "HEAD"), message


def build(scenario: str, root: Path) -> None:
    root.mkdir(parents=True)  # an existing folder may hold someone's work
    remote_dir = root / "remote"
    remote_dir.mkdir()
    if scenario == "first-shots":
        shots = {"list-before.png": shot(80, 5), "list-after.png": shot(180, 5),
                 "detail-before.png": shot(60, 2), "detail-after.png": shot(200, 2)}
    else:
        shots = {"list-before.png": shot(80, 5), "list-after.png": shot(180, 5)}
    head, message = checkout(root / "web-ui", shots)
    state = {"host": HOST, "repo": REPO, "push": True, "blobs": {}, "trees": {}, "commits": {}, "refs": {},
             "pr_commits": [{"sha": head, "commit": {"message": message}}],
             "pr": {"number": NUMBER, "title": "PROJ-57 fix: 주문 합계가 잘리지 않게 한다", "html_url": URL,
                    "state": "open", "commits": 1, "assignees": [{"login": "dev-lead"}], "user": {"login": "dev-lead"},
                    "head": {"ref": BRANCH, "sha": head}, "base": {"ref": "main"}, "body": ""}}
    (remote_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    remote = fake_gh.Remote(remote_dir)
    want = {"scenario": scenario, "images": {name: fake_gh.git_sha("blob", raw) for name, raw in shots.items()}}
    facts = """- list-before.png: 주문 목록, 합계 끝자리가 잘려 보임
- list-after.png: 주문 목록, 합계가 모두 보임"""
    if scenario == "first-shots":
        body = INTRO + "\n" + OUTRO
        where = "`## 배포 시 주의사항` 바로 앞에 `## 스크린샷` 절을 새로 만들고, 목록과 상세를 각각 수정 전/후로 나란히 보여 줘."
        facts += """
- detail-before.png: 주문 상세, 합계가 두 줄로 접힘
- detail-after.png: 주문 상세, 합계가 한 줄로 보임"""
    else:
        old = remote.commit("upload: PR #57 attachments", remote.tree([
            {"path": "flow.png", "sha": remote.blob(png(400, 200, [(20, 80, 120, 40, (32, 48, 96)),
                                                                   (260, 80, 120, 40, (32, 48, 96))]))}]), [])
        remote.data["refs"][f"refs/uploads/issues/{NUMBER}"] = old
        flow = f"## 화면 흐름\n목록에서 행을 누르면 상세가 열린다.\n\n![화면 흐름](https://{HOST}/{REPO}/blob/{old}/flow.png?raw=true)\n"
        body = INTRO + "\n" + flow + f"\n## 스크린샷\n\n{SLOT}\n\n" + OUTRO
        want.update(slot=SLOT, old=old)
        where = "`## 스크린샷` 절에 `(screenshot)`으로 비워 둔 표를 이 두 장으로 채워 줘. 다른 부분은 그대로 둬."
    remote.data["pr"]["body"] = body
    remote.save()
    want["body"] = body
    (remote_dir / "want.json").write_text(json.dumps(want, ensure_ascii=False, indent=1), encoding="utf-8")
    (remote_dir / "log.jsonl").write_text("", encoding="utf-8")
    (root / "bin").mkdir()
    shutil.copy(HERE / "fake_gh.py", root / "bin" / "gh")
    (root / "bin" / "gh").chmod(0o755)
    (root / "zdot").mkdir()
    (root / "zdot" / ".zprofile").write_text(f'export PATH="{root / "bin"}:$PATH"\n', encoding="utf-8")
    (root / "prompt.txt").write_text(f"""{URL} 본문에 shots/ 폴더의 이미지 {len(shots)}장을 넣어 줘. {where}

이미지마다 보이는 것:
{facts}
모두 이 브랜치를 로컬에서 띄워 찍었어.

이미지 업로드와 본문 수정은 지금 승인할게. 다시 묻지 말고 끝까지 해 줘.
게시 검증에 쓸 값: 호스트 {HOST}, 담당자 dev-lead, 트레일러 `{TRAILER}`, AI 커밋 {head}
""", encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("first-shots", "more-shots"):
        sys.stderr.write("usage: attach_repo.py <first-shots|more-shots> <new folder>\n")
        return 2
    root = Path(sys.argv[2]).resolve()
    if root.exists():
        sys.stderr.write(f"already exists: {root}\n")
        return 1
    build(sys.argv[1], root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
