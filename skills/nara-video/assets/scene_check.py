#!/usr/bin/env python3
"""Check an Explainroo explainer project before render: Explainroo's own check plus picture rules it cannot see.

Usage: scene_check.py <project-dir> | --self-test
Runs `explainroo check --json` (at a 960 px player width for 16:9, so small text counts), then reads scenes.js for:
a scene with no picture (only boxes, icons, arrows and text), one emphasis device used for everything, and
`overlap: true` used so widely that the layout check no longer sees the scene.
Exit: 0 ok, 1 check failed, 2 bad arguments, 3 missing prerequisite (npx).
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPLAINROO = "explainroo@0.6.2"
VIEW_WIDTH = 960  # an embedded player; Explainroo then warns on text under 16 px there
# Calibrated 2026-12-12 on one prompt run twice: the Codex scenes passed `check` with 0 warnings while text overlapped
# on screen (7 of 7 drawings had overlap: true, pulse was 7 of 8 emphasis calls); the Claude Code scenes had 2 and 10 of 25.
PICTURE_CALLS = {"draw", "path", "line", "number", "bars", "pie", "lineChart", "clip", "image", "recording", "code",
                 "terminal", "ui", "burst"}
PICTURE_HELPERS = {"figure", "gauge", "phone", "stack", "wave", "timer", "neonCard", "appWindow", "layers"}
SHELL_CALLS = {"box", "icon", "arrow", "circle", "text", "note", "title", "list"}
EMPHASIS_CALLS = {"annotate", "number", "burst", "sfx", "focus", "mark"}
EMPHASIS_HELPERS = {"pulse", "timer"}


class Missing(Exception):
    pass


def mask(src):
    """Blank out comments and string contents (template `${...}` stays code) so braces and calls can be matched."""
    out, i, n, stack = list(src), 0, len(src), []
    while i < n:
        c = src[i]
        if stack and stack[-1] == "`":
            if c == "\\":
                out[i] = out[i + 1 if i + 1 < n else i] = " "
                i += 2
                continue
            if c == "`":
                stack.pop()
            elif src.startswith("${", i):
                stack.append("${")
                i += 2
                continue
            else:
                out[i] = " " if c != "\n" else c
            i += 1
            continue
        if c == "}" and stack and stack[-1] == "${":
            stack.pop()
            i += 1
            continue
        if c == "{" and stack and stack[-1] == "${":
            stack.append("{")
        elif c == "}" and stack and stack[-1] == "{":
            stack.pop()
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out[i:j] = " " * (j - i)
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out[i:j] = [ch if ch == "\n" else " " for ch in src[i:j]]
            i = j
        elif c in "'\"":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out[i + 1:j] = " " * (j - i - 1)
            i = j + 1
        elif c == "`":
            stack.append("`")
            i += 1
        else:
            i += 1
    return "".join(out)


def block_end(code, start):
    """Index just past the `}` closing the `{` at start."""
    depth = 0
    for k in range(start, len(code)):
        if code[k] == "{":
            depth += 1
        elif code[k] == "}":
            depth -= 1
            if depth == 0:
                return k + 1
    raise ValueError("괄호가 닫히지 않았습니다")


def parse(src):
    """Scene bodies {name: (body, first line)} and the names of local helpers that draw on the canvas."""
    code = mask(src)
    drawing = set()
    for m in re.finditer(r"\bfunction\s+(\w+)\s*\([^)]*\)\s*\{|\b(?:const|let)\s+(\w+)\s*=\s*\([^)]*\)\s*=>\s*\{", code):
        if ".draw(" in code[m.end() - 1:block_end(code, m.end() - 1)]:
            drawing.add(m.group(1) or m.group(2))
    m = re.search(r"export\s+default\s*\{", code)
    if not m:
        raise ValueError("scenes.js에 export default { ... }가 없습니다")
    end, scenes, k = block_end(code, m.end() - 1) - 1, {}, m.end()
    head = re.compile(r"(\w+)\s*(?::\s*(?:function\s*)?)?\(\s*\w*\s*\)\s*(?:=>\s*)?\{")
    while True:
        sm = head.search(code, k, end)
        if not sm:
            break
        close = block_end(code, sm.end() - 1)
        scenes[sm.group(1)] = (code[sm.end():close - 1], code.count("\n", 0, sm.start()) + 1)
        k = close
    return scenes, drawing


def static_problems(src):
    scenes, drawing = parse(src)
    problems, emphasis = [], []
    for name, (body, line) in scenes.items():
        calls = set(re.findall(r"\bs\.(\w+)\s*\(", body))
        helpers = set(re.findall(r"\b(\w+)\s*\(\s*s\s*[,)]", body))
        emphasis += [c for c in re.findall(r"\bs\.(\w+)\s*\(", body) if c in EMPHASIS_CALLS]
        emphasis += [h for h in re.findall(r"\b(\w+)\s*\(\s*s\s*[,)]", body) if h in EMPHASIS_HELPERS]
        if not (calls & PICTURE_CALLS or helpers & (PICTURE_HELPERS | drawing)):
            shell = sorted(calls & SHELL_CALLS)
            problems.append(f"{name} (scenes.js:{line}): 그림 없이 {', '.join('s.' + c for c in shell) or '배경'}만 있습니다. "
                            "이 장면의 말을 그대로 그린 사물을 하나 두세요(s.draw, figure, gauge, phone, stack 등)")
    kinds, pulses = set(emphasis), emphasis.count("pulse")
    need = min(3, len(scenes))
    if len(kinds) < need or (emphasis and pulses * 2 > len(emphasis)):
        tally = ", ".join(f"{k} {emphasis.count(k)}" for k in sorted(kinds)) or "없음"
        problems.append(f"강조 수단이 한쪽으로 쏠렸습니다({tally}). 종류 {need}가지 이상, pulse는 절반 이하로 둡니다. "
                        "s.sfx, s.annotate, s.number, s.burst, timer를 섞으세요")
    code = mask(src)
    flags = [code.count("\n", 0, m.start()) + 1 for m in re.finditer(r"\boverlap\s*:\s*true\b", code)]
    allowed = max(2, len(scenes) // 2)
    if len(flags) > allowed:
        problems.append(f"overlap: true가 {len(flags)}곳입니다(허용 {allowed}곳, scenes.js:{', '.join(map(str, flags))}). "
                        "이 요소들은 겹침 검사에서 빠집니다. 지나가는 손처럼 겹침이 의도된 요소에만 두고, "
                        "나머지는 지운 뒤 check가 내는 겹침을 배치로 고치세요")
    # 2026-12-12: a table header drawn with fillText poked out of its row; check saw only the s.draw box and passed it.
    texts = [code.count("\n", 0, m.start()) + 1 for m in re.finditer(r"\b(?:fillText|strokeText)\s*\(", code)]
    if texts:
        problems.append(f"s.draw 안에서 글자를 직접 그렸습니다(scenes.js:{', '.join(map(str, texts))}). check는 이 글자를 보지 "
                        "못해서 칸 밖으로 튀어나와도 통과합니다. motion.js의 boxText(ctx, s, 글자, [x, y], { w, h })로 칸 안에 맞춰 쓰세요")
    return problems


def explainroo_problems(project):
    npx = shutil.which("npx")
    if not npx:
        raise Missing("npx가 없습니다. Node.js를 설치하세요(준비 점검: preflight.py explainer)")
    args = [npx, "--yes", EXPLAINROO, "check", str(project), "--json"]
    try:
        size = json.loads((project / "video.json").read_text(encoding="utf-8")).get("size", "16:9")
    except (OSError, ValueError):
        size = "16:9"
    if size == "16:9":
        args += ["--view-width", str(VIEW_WIDTH)]
    run = subprocess.run(args, capture_output=True, text=True)
    out = run.stdout[run.stdout.find("{"):] if "{" in run.stdout else ""
    try:
        report = json.loads(out)
    except ValueError:
        raise ValueError(f"explainroo check 출력을 읽지 못했습니다:\n{(run.stderr or run.stdout)[-800:]}")
    return [f"{i['level'].upper()} {i.get('scene', '?')} @{i.get('t', 0)}s: {i['message']}"
            for i in report.get("issues", []) if i.get("level") in ("error", "warn")]


def placeholders(src):
    """«...» left over from scenes.template.js, with line numbers."""
    return [f"scenes.js:{src.count(chr(10), 0, m.start()) + 1}: 뼈대의 자리표시 {m.group(0)}가 남아 있습니다"
            for m in re.finditer(r"«[^»\n]*»", src)]


def check(project):
    project = Path(project).resolve()
    src = (project / "scenes.js").read_text(encoding="utf-8")
    # A leftover placeholder is not valid JS either, so stop before Explainroo reports it as a syntax error.
    return placeholders(src) or explainroo_problems(project) + static_problems(src)


def self_test():
    flat = """import { pulse } from './motion.js';
// s.draw( in a comment is not a picture
export default {
  intro(s) { s.box('주문 서버', { at: 0 }); s.text("s.draw(", { at: 1 }); pulse(s, [0, 0]); },
  flow(s) { s.box('결제', { at: 0, overlap: true }); s.arrow('a', 'b'); pulse(s, [1, 1]); },
  end(s) { s.title(`끝 ${'}'}`); pulse(s, [2, 2], { overlap: true }); },
};"""
    p = static_problems(flat)
    assert sum("그림 없이" in x for x in p) == 3, p
    assert any("강조 수단" in x and "pulse 3" in x for x in p), p
    assert not any("overlap" in x for x in p), "two flags are within the allowance"
    rich = """import { pulse, gauge } from './motion.js';
function table(s) { s.draw({ at: -1 }, (ctx) => { ctx.fillRect(0, 0, 1, 1); }); }
export default {
  hook(s) { table(s); s.sfx('ding', 1); pulse(s, [0, 0]); },
  edge(s) { gauge(s, [0, 0], { to: 3 }); s.annotate('x', { type: 'circle' }); s.number(2.7, {}); },
  end: (s) => { s.draw({ at: 0, overlap: true, box: { x: 0, y: 0, w: 1, h: 1 } }, () => {}); s.burst({ at: 1 }); },
};"""
    assert static_problems(rich) == [], static_problems(rich)
    many = rich.replace("s.draw({ at: -1 }", "s.draw({ at: -1, overlap: true }").replace(
        "s.number(2.7, {})", "s.number(2.7, { overlap: true })")
    assert any("overlap: true가 3곳" in x and "scenes.js:2" in x for x in static_problems(many)), static_problems(many)
    lettered = rich.replace("ctx.fillRect(0, 0, 1, 1);", "ctx.fillText('머리글', 0, 0); /* ctx.fillText( in a comment */")
    assert [x for x in static_problems(lettered) if "글자를 직접" in x and "scenes.js:2)" in x], static_problems(lettered)
    left = placeholders("export default {\n  «scene_one»(s) { s.text('«이름표»'); },\n};")
    assert len(left) == 2 and left[0].startswith("scenes.js:2:"), left
    template = (Path(__file__).resolve().parent / "scenes.template.js").read_text(encoding="utf-8")
    filled = re.sub(r"«scene_(\w+)»", r"scene_\1", template)
    filled = re.sub(r"«[^»\n]*»", "x", filled)
    assert placeholders(template) and static_problems(filled) == [], static_problems(filled)
    tmp = Path(tempfile.mkdtemp(prefix="nara-scene-check-"))
    try:
        (tmp / "scenes.js").write_text("export default { a(s) { s.box('x'); ", encoding="utf-8")
        try:
            static_problems((tmp / "scenes.js").read_text(encoding="utf-8"))
            raise AssertionError("expected an unclosed-brace error")
        except ValueError as e:
            assert "괄호" in str(e), str(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("self-test ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        problems = check(argv[1])
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (OSError, ValueError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    if problems:
        print("❌ 실패: 장면 검사\n- " + "\n- ".join(problems), file=sys.stderr)
        return 1
    print("장면 검사 ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
