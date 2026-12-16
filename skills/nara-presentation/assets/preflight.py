#!/usr/bin/env python3
"""Check what nara-presentation needs, and say who installs what is missing.

Usage: preflight.py [--json] | --install | --self-test
  --install  run the agent-side install (the runtime below). Run it only after the user said yes.
Prints a table (or JSON with --json): name, ready, who (agent | human), command, size, note.
The runtime (dom-to-pptx 2.1.3, playwright-core, fonts) goes to ~/.cache/nara-presentation, or
$NARA_PRESENTATION_HOME, pinned by assets/package-lock.json. Nothing is installed into the repo.
Exit: 0 all ready, 3 something missing, 1 install failed, 2 bad arguments.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("NARA_PRESENTATION_HOME", Path.home() / ".cache" / "nara-presentation"))
CHROME = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable")
INSTALL = f'mkdir -p "{HOME}" && cp "{HERE}/package.json" "{HERE}/package-lock.json" "{HOME}/" && cd "{HOME}" && PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund'


def item(name, ready, who, command="", size="", note=""):
    return {"name": name, "ready": ready, "who": who, "command": command, "size": size, "note": note}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def node():
    exe = shutil.which("node")
    if not exe:
        return item("Node.js 20 이상", False, "human", "brew install node")
    out = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    major = int(out.split(".")[0]) if out[:1].isdigit() else 0
    return item("Node.js 20 이상", major >= 20, "human", "brew install node", note=f"현재 v{out or '알 수 없음'}")


def chrome():
    return item("Google Chrome", any(Path(p).exists() for p in CHROME), "human", "https://www.google.com/chrome/ 에서 설치",
                note="검사·그림·PPTX 변환이 설치된 Chrome을 쓴다(따로 받지 않는다)")


def runtime():
    # same lockfile as the skill = same versions; a skill update with new pins makes this row not ready again
    ready = (HOME / "node_modules" / "dom-to-pptx").is_dir() and sha(HOME / "package-lock.json") == sha(HERE / "package-lock.json")
    return item("발표 런타임 (dom-to-pptx 2.1.3, playwright-core, 폰트)", ready, "agent", INSTALL, "약 320MB",
                f"npm 레지스트리에서 버전 고정으로 받는다(잠금 파일 해시 검증). 위치: {HOME}. 폰트는 Pretendard, Noto Sans KR, Noto Serif KR, 나눔고딕코딩(모두 OFL)")


def check():
    return [node(), chrome(), runtime()]


def table(rows):
    lines = ["| 항목 | 상태 | 설치하는 쪽 | 명령 | 받는 양 |", "|---|---|---|---|---|"]
    for r in rows:
        who = {"agent": "에이전트", "human": "사람"}[r["who"]]
        if r["ready"]:
            lines.append(f"| {r['name']} | 준비됨 |  |  |  |")
        else:
            lines.append(f"| {r['name']} | 없음 | {who} | `{r['command']}` | {r['size']} |")
    return "\n".join(lines)


def install():
    rows = check()
    if not all(r["ready"] for r in rows if r["who"] == "human"):
        print("사람이 설치할 항목이 먼저 필요합니다:\n" + table([r for r in rows if r["who"] == "human" and not r["ready"]]), file=sys.stderr)
        return 3
    if runtime()["ready"]:
        print("이미 준비됨")
        return 0
    done = subprocess.run(INSTALL, shell=True)
    if done.returncode or not runtime()["ready"]:
        print("설치 실패: 위 출력 끝부분을 확인하세요", file=sys.stderr)
        return 1
    print("설치 완료")
    return 0


def self_test():
    rows = check()
    assert [r["who"] for r in rows] == ["human", "human", "agent"], rows
    assert all(r["command"] for r in rows), "every row must say how to install it"
    assert "npm ci" in INSTALL and "PUPPETEER_SKIP_DOWNLOAD=1" in INSTALL, "puppeteer must not download its own browser"
    t = table([item("x", False, "agent", "do x", "1MB"), item("y", True, "human")])
    assert "| x | 없음 | 에이전트 | `do x` | 1MB |" in t and "| y | 준비됨 |  |  |  |" in t, t
    lock = json.loads((HERE / "package-lock.json").read_text())
    assert lock["packages"]["node_modules/dom-to-pptx"]["version"] == "2.1.3", "engine version is pinned by decision"
    real = shutil.which
    shutil.which = lambda _name: None
    try:
        assert not node()["ready"] and node()["who"] == "human"
    finally:
        shutil.which = real
    assert main(["preflight.py", "nope"]) == 2
    print("self-test ok")


def main(argv):
    args = argv[1:]
    if args == ["--self-test"]:
        self_test()
        return 0
    if args == ["--install"]:
        return install()
    if args not in ([], ["--json"]):
        print(__doc__, file=sys.stderr)
        return 2
    rows = check()
    print(json.dumps(rows, ensure_ascii=False, indent=1) if args else table(rows))
    return 0 if all(r["ready"] for r in rows) else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
