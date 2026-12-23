#!/usr/bin/env python3
"""Check everything one nara-video mode needs, and say who installs what is missing.

Usage: preflight.py <evidence|explainer|edit|character> [--renderer NAME] [--recording] [--json] | --self-test
  --renderer   who draws the scenes (references/renderers.md). explainer: explainroo (default), hyperframes,
               motionmaxxing, cartoon-3d. character: stickman (default), stick-figure
  --recording  the explainer has a recorded app scene (needs Playwright's ffmpeg)
Prints a table (or JSON with --json): name, ready, who (agent | human), command, size, note.
Exit: 0 all ready, 3 something missing, 2 bad arguments.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# absolute, not resolve: a linked install must keep its own folder so narrate finds the nara-audio beside the link.
sys.path.insert(0, str(Path(__file__).absolute().parent))
import narrate  # noqa: E402

MODES = ("evidence", "explainer", "edit", "character")
EXPLAINROO = ["npx", "--yes", "explainroo@0.6.2"]
STICKMAN_DIRS = ("~/.agents/skills/directing-stickman-videos", "~/.claude/skills/directing-stickman-videos")
RENDERERS = {"explainer": ("explainroo", "hyperframes", "motionmaxxing", "cartoon-3d"), "character": ("stickman", "stick-figure")}
HYPERFRAMES_DIRS = ("~/.agents/skills/hyperframes", "~/.claude/skills/hyperframes")
MOTIONMAXXING_DIRS = ("~/.cache/nara-video/motionmaxxing", "~/.claude/skills/motionmaxxing")
ANIM_HOME = "~/.cache/nara-video/claude-animation-skills"
CHROME_APPS = ("/Applications/Google Chrome.app", "~/Applications/Google Chrome.app")


def item(name, ready, who, command="", size="", note=""):
    return {"name": name, "ready": ready, "who": who, "command": command, "size": size, "note": note}


def ffmpeg():
    ok = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    return item("ffmpeg/ffprobe", ok, "human", "brew install ffmpeg", note="시스템 패키지라 사람이 설치")


def pillow():
    try:
        import PIL  # noqa: F401
        ok = True
    except ImportError:
        ok = False
    return item("Pillow", ok, "agent", f"{sys.executable} -m pip install --user pillow", "약 10MB",
                "pip가 시스템 Python을 막으면(externally-managed) 사람에게 넘긴다")


def font():
    try:
        import assemble
        assemble.load_font(None, 32)
        return item("한글 글꼴", True, "human")
    except ImportError:
        return item("한글 글꼴", False, "human", "Pillow를 설치한 뒤 다시 점검", note="Pillow가 있어야 글꼴을 확인할 수 있다")
    except Exception as e:  # assemble.Missing: no Hangul font found
        return item("한글 글꼴", False, "human", "Pretendard 설치 또는 NARA_VIDEO_FONT에 .otf/.ttf/.ttc 경로", note=str(e))


def voice():
    try:
        tool = narrate.audio_tool("supertonic.py")
    except narrate.Missing:
        return item("nara-audio 스킬 (음성)", False, "agent",
                    "npx --yes skills add narashin/nara-kit --global --skill nara-audio", "1MB 미만",
                    "설치한 뒤 다시 점검하면 음성 모델이 있는지 나온다")
    state = subprocess.run([sys.executable, "-B", str(tool), "--status"], capture_output=True, text=True).stdout.strip()
    if state == "ready":
        return item("Supertonic 3 음성", True, "agent")
    if not shutil.which("uv") and sys.version_info < (3, 10):
        return item("uv (Supertonic 설치용)", False, "human", "brew install uv",
                    note="Python 3.10 이상이나 uv가 있어야 Supertonic을 설치할 수 있다")
    return item("Supertonic 3 음성", False, "agent", f"python3 {tool} --install",
                "모델 약 410MB + 전용 환경 약 120MB", f"현재 상태: {state}")


def node(floor=(20, 11)):
    name = f"Node.js {floor[0]}.{floor[1]} 이상"
    if not (shutil.which("npx") and shutil.which("node")):
        return item(name, False, "human", "brew install node")
    out = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    parts = [int(x) for x in out.split(".")[:2] if x.isdigit()]
    ok = len(parts) == 2 and tuple(parts) >= floor
    return item(name, ok, "human", "brew install node", note=f"현재 v{out or '알 수 없음'}")


def explainroo(recording):
    try:
        proc = subprocess.run(EXPLAINROO + ["doctor", "--json"] + (["--record"] if recording else []),
                              capture_output=True, text=True, timeout=300)
        rows = json.loads(proc.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError) as e:
        return [item("Explainroo 0.6.2", False, "agent", " ".join(EXPLAINROO + ["doctor"]), note=f"doctor 실행 실패: {e}")]
    checks = rows.get("checks", []) if isinstance(rows, dict) else []
    wanted = {"chrome"} | ({"playwright ffmpeg"} if recording else set())
    found = []
    for c in checks:
        if c.get("name") in wanted:
            ok = bool(c.get("ok")) or c.get("state") == "not needed"
            if c["name"] == "chrome":
                # Explainroo's own hint; doctor --fetch only downloads voice models this skill never uses
                found.append(item("Explainroo chrome", ok, "agent", "npx --yes playwright install chromium-headless-shell",
                                  "약 190MB", c.get("detail", "")))
            else:
                found.append(item(f"Explainroo {c['name']}", True, "agent",
                                  note="없으면 첫 record 실행이 스스로 받는다" if not ok else c.get("detail", "")))
    return found or [item("Explainroo 0.6.2", False, "agent", " ".join(EXPLAINROO + ["doctor"]),
                          note="doctor 출력에서 chrome 항목을 찾지 못함. 출력을 그대로 사용자에게 보인다")]


def first_dir(dirs):
    return next((Path(os.path.expanduser(d)) for d in dirs if Path(os.path.expanduser(d)).is_dir()), None)


def hyperframes():
    home = first_dir(HYPERFRAMES_DIRS)
    return [node((22, 19)),
            item("HyperFrames 스킬", bool(home), "agent",
                 "npx --yes skills add heygen-com/hyperframes --skill hyperframes -g -y",
                 "CLI는 렌더할 때 npx로 약 120MB",
                 str(home) if home else "검증한 CLI는 hyperframes@0.10.40")]


def chrome():
    ok = any(Path(os.path.expanduser(a)).is_dir() for a in CHROME_APPS) or bool(shutil.which("google-chrome"))
    return item("Google Chrome", ok, "human", "https://www.google.com/chrome/ 에서 설치",
                note="motionmaxxing 렌더가 설치된 Chrome을 쓴다")


def motionmaxxing():
    home = first_dir(MOTIONMAXXING_DIRS)
    clone = ("git clone https://github.com/Tejashmakwana/motionmaxxing ~/.cache/nara-video/motionmaxxing"
             " && git -C ~/.cache/nara-video/motionmaxxing checkout 8c8ec0f")
    return [node(), chrome(),
            item("motionmaxxing", bool(home), "agent", clone, "약 46MB",
                 str(home) if home else "검증한 버전은 commit 8c8ec0f")]


def anim_kit():
    home = Path(os.path.expanduser(ANIM_HOME))
    if not home.is_dir():
        linked = Path(os.path.expanduser("~/.claude/skills/stick-figure"))
        if linked.is_dir():
            home = linked.resolve().parents[1]
    kit = home / "kit"
    clone = (f"git clone https://github.com/artemnovitckii/claude-animation-skills {ANIM_HOME}"
             f" && git -C {ANIM_HOME} checkout 53f914f && bash {ANIM_HOME}/kit/setup.sh")
    return kit, item("claude-animation-skills", (kit / "node_modules").is_dir(), "agent", clone,
                     "저장소 + node_modules 약 43MB + Chromium 약 450MB", "install.sh와 --voice는 돌리지 않는다")


def cartoon_3d():
    return [node(), anim_kit()[1]]


def stick_figure():
    kit, repo = anim_kit()
    venv = (f"uv venv -p 3.12 {kit}/.venv && uv pip install --python {kit}/.venv/bin/python numpy scipy soundfile")
    return [node(), repo,
            item("stick-figure 오디오 환경", (kit / ".venv" / "bin" / "python").is_file(), "agent", venv,
                 "numpy·scipy·soundfile 휠", "make.sh와 audio.py가 쓴다. uv가 필요하다")]


def stickman():
    home = first_dir(STICKMAN_DIRS)
    if not home:
        return [item("Stickman Video Director", False, "agent",
                     "npx --yes skills add kaomei/stickman-video-director --skill directing-stickman-videos -g -y",
                     "저장소 약 1.9GB, 스킬 디렉터리 약 570MB", "검증한 버전은 commit c39778a")]
    deps = (home / "node_modules").is_dir()
    return [item("Stickman Video Director", True, "agent", note=str(home)),
            item("Stickman 의존 패키지", deps, "agent", f"cd {home} && npm ci", note="sharp, @napi-rs/canvas를 받는다")]


def check(mode, recording=False, renderer=None):
    rows = [ffmpeg(), pillow(), font()]
    if mode in ("explainer", "character"):
        rows.append(voice())
    renderer = renderer or RENDERERS.get(mode, (None,))[0]
    if renderer == "explainroo":
        rows.append(node())
        rows += explainroo(recording)
    elif renderer == "hyperframes":
        rows += hyperframes()
    elif renderer == "motionmaxxing":
        rows += motionmaxxing()
    elif renderer == "stickman":
        rows.append(node((22, 20)))  # the skills CLI that installs Stickman needs 22.20
        rows += stickman()
    elif renderer == "cartoon-3d":
        rows += cartoon_3d()
    elif renderer == "stick-figure":
        rows += stick_figure()
    return rows


def table(rows):
    lines = ["| 항목 | 상태 | 설치하는 쪽 | 명령 | 받는 양 |", "|---|---|---|---|---|"]
    for r in rows:
        who = {"agent": "에이전트", "human": "사람"}[r["who"]]
        if r["ready"]:
            lines.append(f"| {r['name']} | 준비됨 |  |  |  |")
        else:
            cmd = f"`{r['command']}`" if r["command"] else ""
            lines.append(f"| {r['name']} | 없음 | {who} | {cmd} | {r['size']} |")
    return "\n".join(lines)


def self_test():
    rows = check("evidence")
    assert [r["name"] for r in rows] == ["ffmpeg/ffprobe", "Pillow", "한글 글꼴"], rows
    assert all(r["who"] in ("agent", "human") for r in rows)
    assert all(r["command"] for r in rows if not r["ready"]), "every missing item must say how to install it"
    t = table([item("x", False, "agent", "do x", "1MB"), item("y", True, "human")])
    assert "| x | 없음 | 에이전트 | `do x` | 1MB |" in t and "| y | 준비됨 |  |  |  |" in t, t
    names = [r["name"] for r in check("character")]
    assert "Stickman Video Director" in names and "Node.js 22.20 이상" in names and ("Supertonic 3 음성" in names or "uv (Supertonic 설치용)" in names), names
    assert any(n.startswith("Explainroo chrome") for n in (r["name"] for r in check("explainer"))), "doctor JSON must yield a chrome row"
    # nothing on PATH: system tools go to the human, each with a command
    real = shutil.which
    shutil.which = lambda _name: None
    try:
        gone = {r["name"]: r for r in [ffmpeg(), node()]}
    finally:
        shutil.which = real
    assert not gone["ffmpeg/ffprobe"]["ready"] and gone["ffmpeg/ffprobe"]["who"] == "human", gone
    assert not gone["Node.js 20.11 이상"]["ready"] and gone["Node.js 20.11 이상"]["command"], gone
    f = font()
    assert f["ready"] or f["command"], "a missing font row must say what to do, even without Pillow"
    assert main(["preflight.py", "nope"]) == 2
    hf = [r["name"] for r in check("explainer", renderer="hyperframes")]
    assert "HyperFrames 스킬" in hf and "Node.js 22.19 이상" in hf and not any(n.startswith("Explainroo") for n in hf), hf
    mm = [r["name"] for r in check("explainer", renderer="motionmaxxing")]
    assert "motionmaxxing" in mm and "Google Chrome" in mm, mm
    sf = [r["name"] for r in check("character", renderer="stick-figure")]
    assert "claude-animation-skills" in sf and "Stickman Video Director" not in sf, sf
    c3 = [r["name"] for r in check("explainer", renderer="cartoon-3d")]
    assert "claude-animation-skills" in c3 and "stick-figure 오디오 환경" not in c3, c3
    assert main(["preflight.py", "character", "--renderer", "cartoon-3d"]) == 2
    assert main(["preflight.py", "explainer", "--renderer", "stickman"]) == 2
    assert main(["preflight.py", "evidence", "--renderer", "hyperframes"]) == 2
    assert main(["preflight.py", "explainer", "--renderer"]) == 2
    print("self-test ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    rest = argv[1:]
    renderer = None
    if "--renderer" in rest:
        i = rest.index("--renderer")
        renderer = rest[i + 1] if i + 1 < len(rest) else ""
        rest = rest[:i] + rest[i + 2:]
    args = [a for a in rest if not a.startswith("--")]
    if len(args) != 1 or args[0] not in MODES or (renderer is not None and renderer not in RENDERERS.get(args[0], ())):
        print(__doc__, file=sys.stderr)
        return 2
    rows = check(args[0], "--recording" in rest, renderer)
    print(json.dumps(rows, ensure_ascii=False, indent=1) if "--json" in argv else table(rows))
    return 0 if all(r["ready"] for r in rows) else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
