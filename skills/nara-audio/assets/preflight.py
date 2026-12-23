#!/usr/bin/env python3
"""Check what nara-audio needs for the chosen jobs, and say who installs what is missing.

Usage: preflight.py [voice] [music] [vocal] [sfx] [mix] [--voices F2,M2] [--json] | --self-test
Exit: 0 all ready, 3 something missing, 2 bad arguments.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

VOICES = [s + str(n) for s in "FM" for n in range(1, 6)]
JOBS = ("voice", "music", "vocal", "sfx", "mix")
UV_HOME = Path.home() / ".cache/nara-audio/uv"
UV_BIN = UV_HOME / "bin"
COMMIT = "56d5c9ca30be31c130d0181c4f1b1af39633425a"  # the tiger-audio revision this skill was run against
VERSION = (0, 0, 4)
PYTHON = "3.12.13"  # tiger-audio's music and sfx runtimes pin this exact build
NARA_VIDEO_VOICE = Path.home() / ".cache/nara-video/supertonic3/snapshots"


def env():
    """PATH with the private uv first, because an old system uv does not know PYTHON."""
    return dict(os.environ, PATH=os.pathsep.join([str(UV_BIN), str(Path.home() / ".local/bin"), os.environ.get("PATH", "")]))


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, env=env(), timeout=90)
    except (OSError, subprocess.TimeoutExpired):
        return None


def item(name, ready, who, command="", size="", note=""):
    return {"name": name, "ready": ready, "who": who, "command": command, "size": size, "note": note}


def version(text):
    found = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(map(int, found.groups())) if found else (0, 0, 0)


def engines(state, jobs, voices):
    """Rows for the engines the jobs use, from `tiger-audio doctor --json`."""
    rows, first = [], "첫 생성 때 스스로 받는다"
    if "voice" in jobs:
        e = state.get("supertonic", {})
        absent = [v for v in voices if v not in e.get("voices", [])]
        reuse = sorted(NARA_VIDEO_VOICE.glob("*/voice_styles"))
        note = f"nara-video 모델 재사용: TIGER_AUDIO_MODEL_SOURCE={reuse[0].parent}" if absent and reuse else ""
        rows.append(item(f"음성 Supertonic 3 ({', '.join(voices)})", not absent, "agent", first, "약 530MB", note))
    if "sfx" in jobs:
        rows.append(item("효과음 Earshot", state.get("earshot", {}).get("status") == "ready", "agent", first, "약 350MB"))
    for job, key, name in (("music", "instrumental_ready", "음악 ACE-Step 1.5"), ("vocal", "vocal_ready", "노래 ACE-Step 1.5")):
        if job in jobs:
            rows.append(item(name, bool(state.get("ace-step", {}).get(key)), "agent", first, "약 2.6GB", "첫 실행에서 Metal 빌드도 한다"))
    return rows


def check(jobs, voices):
    rows = [item("ffmpeg/ffprobe", bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "human", "brew install ffmpeg")]
    if not set(jobs) - {"mix"}:
        return rows
    system = (platform.system(), platform.machine())
    if system not in (("Darwin", "arm64"), ("Linux", "x86_64")):
        return rows + [item("지원하는 컴퓨터", False, "human", note="Apple Silicon Mac이나 Linux x86_64에서만 생성한다. 섞기는 된다")]
    if {"music", "vocal"} & set(jobs):
        tools = run("xcode-select", "-p") if system[0] == "Darwin" else run("cc", "--version")
        rows.append(item("C++ 컴파일러", bool(tools and tools.returncode == 0), "human",
                         "xcode-select --install" if system[0] == "Darwin" else "배포판의 C/C++ 빌드 도구"))
    if not shutil.which("uv", path=env()["PATH"]):
        return rows + [item("uv", False, "human", "brew install uv")]
    known = run("uv", "python", "list", PYTHON)
    rows.append(item(f"uv (Python {PYTHON}을 아는 버전)", bool(known and PYTHON in known.stdout), "agent",
                     f"uv venv {UV_HOME} && uv pip install --python {UV_BIN}/python uv==0.14.0", "약 30MB",
                     "쓰던 uv는 그대로 두고 이 스킬만 쓰는 새 uv를 따로 둔다"))
    cli = run("tiger-audio", "--version")
    ready = bool(cli and cli.returncode == 0 and version(cli.stdout) >= VERSION)
    rows.append(item("tiger-audio 0.0.4 이상", ready, "agent",
                     f"uv tool install git+https://github.com/MTGVim/tiger-audio@{COMMIT} --python 3.12", "수 MB"))
    doctor = run("tiger-audio", "doctor", "--json") if ready else None  # exits 3 while any engine is missing
    try:
        state = json.loads(doctor.stdout)["engines"] if doctor else {}
    except (ValueError, KeyError):
        state = {}
    return rows + engines(state, jobs, voices)


def self_test():
    state = {"supertonic": {"voices": ["F2"]}, "earshot": {"status": "ready"},
             "ace-step": {"instrumental_ready": True, "vocal_ready": False}}
    got = [r["ready"] for r in engines(state, ["voice", "sfx", "music", "vocal"], ["F2", "M2"])]
    assert got == [False, True, True, False], got
    assert engines(state, ["voice"], ["F2"])[0]["ready"]
    assert version("tiger-audio 0.0.10") > VERSION > version("0.0.3") > version("")
    print("ok")


def main(args):
    if args == ["--self-test"]:
        return self_test()
    if set(args) & {"-h", "--help"}:
        return print(__doc__)
    as_json, voices = "--json" in args, ["F2"]
    args = [a for a in args if a != "--json"]
    if "--voices" in args:
        i = args.index("--voices")
        voices = args[i + 1].split(",") if i + 1 < len(args) else []
        del args[i:i + 2]
    unknown = [v for v in voices if v not in VOICES]
    if not voices or unknown or set(args) - set(JOBS):
        if unknown:
            print(f"없는 화자: {', '.join(map(repr, unknown))} (쓸 수 있는 것: {', '.join(VOICES)})", file=sys.stderr)
        print(__doc__, file=sys.stderr)
        return 2
    rows = check(args or ["voice", "music", "sfx", "mix"], voices)
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        print("| 항목 | 상태 | 설치하는 쪽 | 명령 | 크기 | 비고 |\n|---|---|---|---|---|---|")
        for r in rows:
            rest = ["", "", "", ""] if r["ready"] else [{"agent": "에이전트", "human": "사람"}[r["who"]], r["command"], r["size"], r["note"]]
            print("| " + " | ".join([r["name"], "준비됨" if r["ready"] else "없음", *rest]) + " |")
        print(f'\n생성 명령 앞에 붙일 것: PATH="{UV_BIN}:$HOME/.local/bin:$PATH"')
    return 0 if all(r["ready"] for r in rows) else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
