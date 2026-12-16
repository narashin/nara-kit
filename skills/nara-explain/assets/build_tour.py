#!/usr/bin/env python3
"""Build a nara-explain code tour: one static HTML file, narration beside the real code.

The author writes only the tour JSON (titles, narration, which lines to show). Every
code line on the page is read from git at the pinned commits, so a wrong path or a
line range that does not exist stops the build instead of reaching the reader.

Tour JSON:
  title, overview          page title and the opening paragraph
  base, head               commits to compare; omit base (or null) to tour head only
  project, link            optional label and source URL for the header line
  order?                   "flow" (default: the steps happen in this order) | "set" (independent changes)
  groups?                  {name: "flow" | "set"} for a tour that mixes both; steps name theirs in `group`
  steps[]                  title, cue (2-4 words for the flow strip), text, group?,
                           figure? {title, before{label, svg?}, after{label, svg?}},
                           check? {q, a}, refs[]
  steps[].refs[]           path, side ("new" default | "old"), start, end, note, cue?
  limits?                  {checked: [...], unchecked: [...]}
  langs?                   reader languages, a subset of ko, en, ja in display order (default ["ko"]).
                           With more than one, every text field above is {"ko": ..., "en": ..., "ja": ...}
                           and the reader switches at the top right (CSS radios, no script).
  group_titles?            {group: text} when a group id should read differently per language

`svg` is inner SVG markup for a 96x60 viewBox, stroked in currentColor.
Inline `code` in text and notes uses backticks; a blank line starts a paragraph.

Usage: build_tour.py <tour.json> <out.html> [--repo DIR] [--css FILE]
       build_tour.py --selftest
`--css` appends a stylesheet after the built-in one (a team theme kept outside this repo).

Exit 0 = written, 1 = the tour does not match the repository, 2 = bad usage.
"""
from __future__ import annotations

import html
import itertools
import json
import re
import subprocess
import sys

CONTEXT = 3
KEYWORDS = (
    "abstract as async await break case catch class const continue def default del do elif else enum except "
    "export extends false finally fn for from func function if impl implements import in interface is lambda let "
    "match new nil none not null or package pass private protected pub public raise return self static struct "
    "super switch this throw true try type typeof undefined use val var void while with yield None True False"
).split()
HASH_COMMENT = {"py", "rb", "sh", "yaml", "yml", "toml"}
SLASH_COMMENT = {"js", "jsx", "ts", "tsx", "mjs", "go", "java", "kt", "rs", "c", "h", "cpp", "cs", "swift", "php", "css", "scss"}

LANG_NAMES = {"ko": "한국어", "en": "English", "ja": "日本語"}
UI = {
    "ko": {"before": "변경 전", "after": "변경 후", "lines": "{}행", "order": "코드를 읽는 순서", "check": "이해 확인",
           "answer": "답 보기", "limits": "확인한 것과 못 한 것", "checked": "확인함", "unchecked": "못 함",
           "chapters": "{}장", "refs": "코드 위치 {}곳", "files": "변경 파일 {}개", "toured": "참조 파일 {}개",
           "source": "원본 ↗", "flow": "전체 흐름"},
    "en": {"before": "Before", "after": "After", "lines": "L{}", "order": "Reading order", "check": "Check your understanding",
           "answer": "Show answer", "limits": "What was and wasn't checked", "checked": "Checked", "unchecked": "Not checked",
           "chapters": "{} chapters", "refs": "{} code locations", "files": "{} files changed", "toured": "{} files",
           "source": "Source ↗", "flow": "Overview"},
    "ja": {"before": "変更前", "after": "変更後", "lines": "{}行", "order": "コードを読む順序", "check": "理解度チェック",
           "answer": "答えを見る", "limits": "確認したこと・できなかったこと", "checked": "確認済み", "unchecked": "未確認",
           "chapters": "{}章", "refs": "コード位置 {}か所", "files": "変更ファイル {}件", "toured": "参照ファイル {}件",
           "source": "ソース ↗", "flow": "全体の流れ"},
}

Row = tuple  # (old_no | None, old_text | None, new_no | None, new_text | None)


class TourError(Exception):
    pass


def git(repo: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise TourError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def pair_rows(diff: str) -> list[Row]:
    """Turn one file's full-context unified diff into side-by-side rows."""
    rows: list[Row] = []
    dels: list[tuple[int, str]] = []
    adds: list[tuple[int, str]] = []
    old_no = new_no = 0

    def flush() -> None:
        for d, a in itertools.zip_longest(dels, adds):
            rows.append((d[0] if d else None, d[1] if d else None, a[0] if a else None, a[1] if a else None))
        dels.clear()
        adds.clear()

    in_hunk = False
    for line in diff.split("\n"):
        if line.startswith("@@"):
            flush()
            m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", line)
            if not m:
                raise TourError(f"unreadable hunk header: {line}")
            old_no, new_no, in_hunk = int(m.group(1)), int(m.group(2)), True
        elif not in_hunk or line.startswith("\\"):
            continue
        elif line.startswith("-"):
            dels.append((old_no, line[1:]))
            old_no += 1
        elif line.startswith("+"):
            adds.append((new_no, line[1:]))
            new_no += 1
        elif line.startswith(" "):
            flush()
            rows.append((old_no, line[1:], new_no, line[1:]))
            old_no += 1
            new_no += 1
    flush()
    return rows


def plain_rows(text: str) -> list[Row]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [(None, None, i, line) for i, line in enumerate(lines, 1)]


def file_rows(repo: str, base: str | None, head: str, path: str) -> tuple[list[Row], bool]:
    """Rows for one file and whether it is shown as a diff."""
    if base:
        diff = git(repo, "diff", "-U1000000", "--no-color", base, head, "--", path)
        if diff.strip():
            return pair_rows(diff), True
    return plain_rows(git(repo, "show", f"{head}:{path}")), False


def window(rows: list[Row], side: str, start: int, end: int) -> tuple[int, int, int, int]:
    col = 0 if side == "old" else 2
    hit = [i for i, row in enumerate(rows) if row[col] is not None and start <= row[col] <= end]
    if start > end or not hit or rows[hit[0]][col] != start or rows[hit[-1]][col] != end:
        raise TourError(f"lines {start}-{end} are not on the {side} side")
    return max(0, hit[0] - CONTEXT), min(len(rows), hit[-1] + CONTEXT + 1), hit[0], hit[-1]


class Text:
    """Reader text in one or more languages; missing translations are collected, not guessed."""

    def __init__(self, langs: list[str], problems: list[str]) -> None:
        self.langs = langs
        self.problems = problems

    def get(self, value: object, where: str) -> dict[str, str]:
        if isinstance(value, dict):
            missing = [lang for lang in self.langs if not value.get(lang)]
            if missing:
                self.problems.append(f"{where}: missing {', '.join(missing)}")
            return {lang: str(value.get(lang, "")) for lang in self.langs}
        if value and len(self.langs) > 1:
            self.problems.append(f"{where}: needs one text per language ({', '.join(self.langs)})")
        return {lang: str(value or "") for lang in self.langs}

    def html(self, render, block: bool = False) -> str:
        """render(lang) -> markup; with several languages each copy is tagged so CSS shows one."""
        if len(self.langs) == 1:
            return render(self.langs[0])
        tag = "div" if block else "span"
        return "".join(f'<{tag} class="l" lang="{lang}">{render(lang)}</{tag}>' for lang in self.langs)

    def ui(self, key: str, value: object = None) -> str:
        def one(lang: str) -> str:
            text = esc(UI[lang][key])
            return text.replace("{}", "" if value is None else str(value))
        return self.html(one)


def lanes(tour: dict) -> list[tuple[str, str, list[int]]]:
    """Consecutive steps of one group form a lane: (name, "flow" | "set", step numbers from 1)."""
    groups = tour.get("groups") or {}
    out: list[tuple[str, str, list[int]]] = []
    for n, step in enumerate(tour["steps"], 1):
        name = str(step.get("group") or "")
        if out and out[-1][0] == name:
            out[-1][2].append(n)
            continue
        if any(lane[0] == name for lane in out):
            raise TourError(f"step {n}: group {name!r} is split; keep a group's steps together")
        order = groups.get(name, "flow") if name else tour.get("order", "flow")
        if order not in ("flow", "set"):
            raise TourError(f"group {name or '(none)'}: order must be flow or set, not {order!r}")
        out.append((name, order, [n]))
    if any(not name for name, _, _ in out) and len(out) > 1:
        raise TourError("when steps use groups, every step needs one")
    return out


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def prose(text: str) -> list[str]:
    """Escaped paragraphs with `code` spans."""
    return [
        re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(part.strip())).replace("\n", "<br>")
        for part in re.split(r"\n\s*\n", text or "")
        if part.strip()
    ]


def highlight(line: str, ext: str) -> str:
    # shortcut: per-line regex, so block comments and multi-line strings stay uncolored; swap in a real lexer if that matters
    comment = r"#.*$" if ext in HASH_COMMENT else r"//.*$" if ext in SLASH_COMMENT else None
    if comment is None:
        return esc(line)
    token = re.compile(
        rf"(?P<c>{comment})|(?P<s>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)"
        rf"|(?P<k>\b(?:{'|'.join(KEYWORDS)})\b)|(?P<n>\b\d[\d_.]*\b)"
    )
    out, pos = [], 0
    for m in token.finditer(line):
        out.append(esc(line[pos:m.start()]))
        out.append(f'<span class="t{m.lastgroup}">{esc(m.group())}</span>')
        pos = m.end()
    out.append(esc(line[pos:]))
    return "".join(out)


def code_table(rows: list[Row], is_diff: bool, side: str, lo: int, hi: int, first: int, last: int, ext: str) -> str:
    mark = "ho" if is_diff and side == "old" else "hn"
    out = [f'<div class="scroll"><table class="code{" split" if is_diff else ""}">']
    for i in range(lo, hi):
        old_no, old, new_no, new = rows[i]
        cls = [mark] if first <= i <= last else []
        cls += ["top"] if i == first else []
        cls += ["bot"] if i == last else []
        cells = ""
        if is_diff:
            changed = old != new
            kind = "empty" if old is None else "del" if changed else ""
            cells += f'<td class="no o {kind}">{"" if old_no is None else old_no}</td>'
            cells += f'<td class="c o {kind}">{"" if old is None else highlight(old, ext)}</td>'
            kind = "empty" if new is None else "add" if changed else ""
        else:
            kind = ""
        cells += f'<td class="no n {kind}">{"" if new_no is None else new_no}</td>'
        cells += f'<td class="c n {kind}">{"" if new is None else highlight(new, ext)}</td>'
        out.append(f'<tr class="{" ".join(cls)}">{cells}</tr>')
    out.append("</table></div>")
    return "".join(out)


def tile(T: Text, when: str, data: dict, where: str, cls: str = "") -> str:
    svg = data.get("svg")
    # the label under the pictogram says the same thing, so the drawing stays out of the accessibility tree
    art = f'<svg viewBox="0 0 96 60" aria-hidden="true">{svg}</svg>' if svg else ""
    label = T.get(data.get("label", ""), where)
    return (
        f'<div class="tile {cls}"><span class="when">{T.ui(when)}</span>{art}'
        f'<span class="val">{T.html(lambda lang: esc(label[lang]))}</span></div>'
    )


def figure(T: Text, fig: dict, where: str) -> str:
    title = T.get(fig.get("title", ""), f"{where}.title")
    return (
        f'<figure class="ba"><figcaption>{T.html(lambda lang: esc(title[lang]))}</figcaption>'
        f'{tile(T, "before", fig.get("before", {}), f"{where}.before")}<span class="to" aria-hidden="true">→</span>'
        f'{tile(T, "after", fig.get("after", {}), f"{where}.after", "after")}</figure>'
    )


def build(tour: dict, repo: str, theme: str = "") -> str:
    for key in ("title", "overview", "head", "steps"):
        if not tour.get(key):
            raise TourError(f"tour.{key} is missing")
    head = git(repo, "rev-parse", "--verify", f"{tour['head']}^{{commit}}").strip()
    base = git(repo, "rev-parse", "--verify", f"{tour['base']}^{{commit}}").strip() if tour.get("base") else None
    stats: dict[str, tuple[str, str]] = {}
    if base:
        for line in git(repo, "diff", "--numstat", base, head).splitlines():
            plus, minus, path = line.split("\t", 2)
            stats[path] = (plus, minus)
    cache: dict[str, tuple[list[Row], bool]] = {}
    problems: list[str] = []
    chapters: list[str] = []
    steps = tour["steps"]
    langs = list(tour.get("langs") or ["ko"])
    if not langs or any(lang not in UI for lang in langs) or len(set(langs)) != len(langs):
        raise TourError(f"tour.langs must be distinct values from {', '.join(UI)}")
    T = Text(langs, problems)
    lane_list = lanes(tour)
    lane_start = {numbers[0]: name for name, _, numbers in lane_list if name}
    titles = tour.get("group_titles") or {}
    group_text = {name: T.get(titles.get(name, name), f"group {name}") for name, _, _ in lane_list if name}
    ref_count = 0

    for n, step in enumerate(steps, 1):
        if not step.get("title") or not step.get("cue") or not step.get("refs"):
            problems.append(f"step {n}: title, cue and refs are required")
            continue
        panels: dict[str, list[str]] = {}
        chips: list[str] = []
        for r, ref in enumerate(step["refs"], 1):
            ref_count += 1
            path, side = ref.get("path", ""), ref.get("side", "new")
            try:
                if path not in cache:
                    cache[path] = file_rows(repo, base, head, path)
                rows, is_diff = cache[path]
                if side == "old" and not is_diff:
                    raise TourError("side is old but the file has no diff")
                lo, hi, first, last = window(rows, side, int(ref["start"]), int(ref["end"]))
            except (TourError, KeyError, ValueError) as error:
                problems.append(f"step {n} ref {r} ({path}): {error}")
                continue
            span = f'{ref["start"]}' if ref["start"] == ref["end"] else f'{ref["start"]}–{ref["end"]}'
            note_text = T.get(ref.get("note", ""), f"step {n} ref {r} note")

            def note_html(lang: str, side: str = side, span: str = span, is_diff: bool = is_diff) -> str:
                ui = UI[lang]
                where = (ui["before"] if side == "old" else ui["after"]) + " " if is_diff else ""
                paras = prose(note_text[lang])
                out = f'<p class="note"><span class="where">{esc(where)}{esc(ui["lines"].replace("{}", span))}:</span> '
                out += f'<strong>{paras[0] if paras else ""}</strong></p>'
                return out + "".join(f'<p class="more">{p}</p>' for p in paras[1:])

            note = T.html(note_html, block=True)
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            anchor = f"s{n}r{r}"
            panels.setdefault(path, []).append(
                f'<div class="ref" id="{anchor}">{note}{code_table(rows, is_diff, side, lo, hi, first, last, ext)}</div>'
            )
            if ref.get("cue"):
                cue = T.get(ref["cue"], f"step {n} ref {r} cue")
                chips.append(
                    f'<li><a href="#{anchor}"><span class="cue">{T.html(lambda lang: esc(cue[lang]))}</span>'
                    f'<span class="at">{T.ui("lines", span)}</span></a></li>'
                )

        files, blocks = [], []
        for f, (path, refs) in enumerate(panels.items(), 1):
            folder, _, name = path.rpartition("/")
            label = f'{esc(folder + "/") if folder else ""}<b>{esc(name)}</b>'
            plus, minus = stats.get(path, ("", ""))
            stat = f'<span class="stat"><span class="ins">+{plus}</span> <span class="del">−{minus}</span></span>' if plus else ""
            files.append(f'<li><a href="#s{n}f{f}"><span class="path">{label}</span>{stat}</a></li>')
            blocks.append(
                f'<details class="file" id="s{n}f{f}" open><summary><span class="path">{label}</span>{stat}</summary>{"".join(refs)}</details>'
            )
        text = T.get(step.get("text", ""), f"step {n} text")
        title = T.get(step["title"], f"step {n} title")
        body = T.html(lambda lang: "".join(f"<p>{p}</p>" for p in prose(text[lang])), block=True)
        extra = figure(T, step["figure"], f"step {n} figure") if step.get("figure") else ""
        if len(chips) > 1:
            extra += f'<p class="label">{T.ui("order")}</p><ol class="order">{"".join(chips)}</ol>'
        check = step.get("check") or {}
        quiz = ""
        if check.get("q"):
            q = T.get(check["q"], f"step {n} check.q")
            a = T.get(check.get("a", ""), f"step {n} check.a")
            quiz = (
                f'<p class="label">{T.ui("check")}</p>'
                + T.html(lambda lang: f'<p>{" ".join(prose(q[lang]))}</p>', block=True)
                + f'<details class="answer"><summary>{T.ui("answer")}</summary>'
                + T.html(lambda lang: "".join(f"<p>{p}</p>" for p in prose(a[lang])), block=True)
                + "</details>"
            )
        if n in lane_start:
            name = group_text[lane_start[n]]
            chapters.append(f'<h2 class="lane-title">{T.html(lambda lang: esc(name[lang]))}</h2>')
        chapters.append(
            f'<section class="chapter" id="step-{n}"><div class="narr"><h2>{T.html(lambda lang: esc(title[lang]))}</h2>'
            f'<p class="count">{n:02d} / {len(steps):02d}</p>{body}{extra}{quiz}<ul class="files">{"".join(files)}</ul></div>'
            f'<div class="panels">{"".join(blocks)}</div></section>'
        )

    crumbs = ["DIFF" if base else "EXPLORE"]
    if tour.get("project"):
        crumbs.append(esc(tour["project"]))
    crumbs.append(f'<span class="tok">{base[:7]}..{head[:7]}</span>' if base else f'<span class="tok">{head[:7]}</span>')
    link = str(tour.get("link") or "")
    if link.startswith("https://"):
        crumbs.append(f'<a href="{esc(link)}">{T.ui("source")}</a>')

    def metric(key: str, count: int) -> str:
        return "<li>" + T.html(lambda lang: esc(UI[lang][key]).replace("{}", f"<b>{count}</b>")) + "</li>"

    metrics = [metric("chapters", len(steps)), metric("refs", ref_count)]
    if base:
        plus = sum(int(p) for p, _ in stats.values() if p.isdigit())
        minus = sum(int(m) for _, m in stats.values() if m.isdigit())
        metrics.append(metric("files", len(stats)))
        metrics.append(f'<li><span class="ins">+{plus}</span> <span class="del">−{minus}</span></li>')
    else:
        metrics.append(metric("toured", len(cache)))
    cues = [T.get(step.get("cue", ""), f"step {n} cue") for n, step in enumerate(steps, 1)]
    story = "".join(
        # a one-step lane is already named by its cue
        '<div class="lane">'
        + (f'<span class="lane-name">{T.html(lambda lang, name=name: esc(group_text[name][lang]))}</span>'
           if name and len(numbers) > 1 else "")
        + f'<ol class="storyboard {order}">'
        + "".join(f'<li><a href="#step-{n}">{T.html(lambda lang, n=n: esc(cues[n - 1][lang]))}</a></li>' for n in numbers)
        + "</ol></div>"
        for name, order, numbers in lane_list
    )
    band = "".join(figure(T, s["figure"], f"step {n} figure") for n, s in enumerate(steps, 1) if s.get("figure"))
    limits = tour.get("limits") or {}
    limit_items = ""
    for key in ("checked", "unchecked"):
        for i, item in enumerate(limits.get(key, []), 1):
            item_text = T.get(item, f"limits.{key} {i}")
            limit_items += f'<li><strong>{T.ui(key)}</strong> ' + T.html(lambda lang: " ".join(prose(item_text[lang]))) + "</li>"
    limit_block = f'<section class="limits" id="limits"><h2>{T.ui("limits")}</h2><ul>{limit_items}</ul></section>' if limit_items else ""
    page_title = T.get(tour["title"], "title")
    overview = T.get(tour["overview"], "overview")
    if problems:
        raise TourError("\n".join(problems))

    picks, switch, lang_css = "", "", ""
    if len(langs) > 1:
        picks = "".join(
            f'<input type="radio" name="lang" class="lang-pick" id="lang-{lang}" aria-label="{LANG_NAMES[lang]}"{" checked" if i == 0 else ""}>'
            for i, lang in enumerate(langs)
        )
        switch = '<div class="langs">' + "".join(
            f'<label for="lang-{lang}" lang="{lang}">{LANG_NAMES[lang]}</label>' for lang in langs
        ) + "</div>"
        lang_css = "".join(
            f'#lang-{lang}:checked ~ .page .l:not([lang="{lang}"]) {{ display:none; }}'
            f'#lang-{lang}:checked ~ .page label[for="lang-{lang}"] {{ background:var(--bg); color:var(--fg); box-shadow:0 1px 2px #0002; }}'
            f'#lang-{lang}:focus-visible ~ .page label[for="lang-{lang}"] {{ outline:2px solid var(--accent); }}'
            for lang in langs
        )

    return f"""<!doctype html>
<html lang="{langs[0]}" data-format="tour">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page_title[langs[0]])}</title>
<style>{CSS}{lang_css}{theme}</style>
</head>
<body id="top">
{picks}
<div class="page">
<header>
  <div class="topline"><p class="crumbs">{" / ".join(crumbs)}</p>{switch}</div>
  <h1>{T.html(lambda lang: esc(page_title[lang]))}</h1>
  {T.html(lambda lang: "".join(f'<p class="overview">{p}</p>' for p in prose(overview[lang])), block=True)}
  <ul class="metrics">{"".join(metrics)}</ul>
</header>
<nav class="lanes" aria-label="{esc(UI[langs[0]]["flow"])}">{story}</nav>
{f'<div class="band">{band}</div>' if band else ""}
{"".join(chapters)}
{limit_block}
</div>
</body>
</html>
"""


CSS = """
:root { color-scheme: light dark;
  --bg:#ffffff; --paper:#f3f5f8; --fg:#18243a; --muted:#4d596d; --line:#cbd3df; --accent:#234f9b; --accent-bg:#e8eefb;
  --add:#e5f7ef; --del:#fff0eb; --empty:#f3f5f8; --hl:#efc000; --hl-bg:#fffbe5; --good:#0b7a5c; --bad:#c2361f;
  --tk:#963e79; --ts:#08605b; --tc:#536376; --tn:#1a539c; }
@media (prefers-color-scheme: dark) { :root {
  --bg:#141c29; --paper:#202b3a; --fg:#edf3fc; --muted:#bac8db; --line:#4b607c; --accent:#a9c9ff; --accent-bg:#273547;
  --add:#183a35; --del:#43292e; --empty:#202b3a; --hl:#ffe44a; --hl-bg:#302e1b; --good:#a4efd3; --bad:#ffada1;
  --tk:#f4a4d9; --ts:#8ce6cc; --tc:#b0c0d4; --tn:#9bd1ff; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:13px/1.58 system-ui,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;
  word-break:keep-all; overflow-wrap:anywhere; -webkit-font-smoothing:antialiased; }
.page { max-width:1700px; margin:0 auto; padding:20px clamp(18px,3vw,54px) 80px; }
code, .tok, .crumbs, .count, .where, .at, .path, .stat, table.code { font-family:"SFMono-Regular",ui-monospace,Menlo,Consolas,monospace; }
a { color:var(--accent); } a:focus-visible, summary:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
.crumbs { margin:0; font-size:12px; font-weight:600; color:var(--accent); }
:lang(ja) { word-break:normal; line-break:strict; }
.topline { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px 16px; }
.lang-pick { position:absolute; opacity:0; width:1px; height:1px; pointer-events:none; }
.langs { display:flex; gap:2px; padding:2px; border:1px solid var(--line); border-radius:8px; background:var(--paper); font-size:12px; }
.langs label { padding:4px 10px; border-radius:6px; cursor:pointer; color:var(--muted); font-weight:600; }
h1 { font-size:22px; line-height:1.32; letter-spacing:-.045em; margin:5px 0 8px; text-wrap:balance; }
.overview { max-width:78ch; margin:0 0 6px; line-height:1.62; }
.metrics { display:flex; flex-wrap:wrap; gap:4px 18px; list-style:none; margin:8px 0 12px; padding:0; font-size:12px; font-weight:600; color:var(--muted); }
.metrics b { font-weight:600; } .metrics span.ins, .metrics span.del { font:600 14px/1.4 "SFMono-Regular",Menlo,monospace; }
span.ins { color:var(--good); } span.del { color:var(--bad); }
.lanes { display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:6px 40px; padding:14px 12px;
  border-block:1px solid var(--line); background:var(--paper); }
.lane { display:flex; flex-wrap:wrap; align-items:center; gap:4px 12px; }
.lane + .lane { padding-left:40px; border-left:1px solid var(--line); }
.lane-name { font-size:11px; font-weight:600; color:var(--muted); }
.lane-title { margin:28px 0 -4px; font-size:13px; font-weight:600; color:var(--muted); }
.storyboard { display:flex; flex-wrap:wrap; align-items:center; gap:6px 0; list-style:none; margin:0; padding:0; font-size:13px; font-weight:600; }
.storyboard.set li + li::before { content:"·"; }
.storyboard li + li::before { content:"→"; color:var(--muted); font-weight:400; margin:0 clamp(12px,4vw,56px); }
.storyboard a { color:var(--fg); text-decoration:none; } .storyboard a:hover { color:var(--accent); text-decoration:underline; }
.band { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:1px; background:var(--line); border-bottom:1px solid var(--line); }
.band .ba { border-radius:0; margin:0; }
.ba { display:flex; flex-wrap:wrap; align-items:center; justify-content:center; gap:10px 28px; margin:12px 0; padding:14px; background:var(--paper); border-radius:8px; }
.ba figcaption { flex-basis:100%; text-align:center; font-size:13px; font-weight:650; }
.tile { display:grid; justify-items:center; gap:4px; min-width:96px; color:var(--muted); } .tile.after { color:var(--accent); }
.tile .when { font-size:11px; color:var(--muted); } .tile svg { width:84px; fill:none; stroke:currentColor; stroke-width:2; }
.tile .val { font-size:14px; font-weight:700; line-height:1.4; text-align:center; overflow-wrap:anywhere; } .to { color:var(--muted); font-size:18px; }
.chapter { display:grid; grid-template-columns:minmax(0,36%) minmax(0,1fr); margin-top:16px; border:1px solid var(--line); border-radius:10px; scroll-margin-top:8px; }
.narr { font-size:13px; line-height:1.625; letter-spacing:-.01em; padding:18px 22px 20px; position:sticky; top:0; align-self:start; max-height:100vh; overflow:auto; }
.narr h2 { font-size:15px; font-weight:650; line-height:1.375; letter-spacing:-.02em; margin:0 0 3px; } .count { margin:0 0 12px; font-size:11px; color:var(--muted); }
.narr p { margin:0 0 10px; } .label { font-weight:600; font-size:12px; margin:14px 0 5px !important; }
.order { display:flex; flex-wrap:wrap; gap:8px 4px; list-style:none; margin:0 0 12px; padding:12px; background:var(--paper); border-radius:8px; counter-reset:o; }
.order li { counter-increment:o; flex:1 1 84px; text-align:center; }
.order a { display:grid; justify-items:center; gap:2px; text-decoration:none; font-size:12px; }
.order a::before { content:counter(o, decimal-leading-zero); width:28px; height:28px; display:grid; place-items:center; border:1.5px solid var(--accent);
  border-radius:50%; font:600 11px "SFMono-Regular",Menlo,monospace; }
.order .cue { font-weight:600; } .order .at { color:var(--muted); font-size:11px; }
.files { list-style:none; margin:12px 0 0; padding:0; display:grid; gap:6px; }
.files a, .file > summary { display:flex; justify-content:space-between; align-items:center; gap:10px; font-size:11px; line-height:1.5; }
.files a { padding:6px 10px; border:1px solid var(--line); border-radius:6px; color:var(--fg); text-decoration:none; }
.files a:hover { border-color:var(--accent); background:var(--accent-bg); }
.path { overflow-wrap:anywhere; word-break:normal; } .path b { font-weight:700; } .stat { white-space:nowrap; font-weight:600; }
.panels { border-left:1px solid var(--line); padding:15px 16px 16px; display:grid; grid-template-columns:minmax(0,1fr); gap:14px; min-width:0; align-content:start; }
.file { border:1px solid var(--line); border-radius:7px; overflow:clip; }
.file > summary { padding:7px 12px; background:var(--paper); cursor:pointer; }
.ref { border-top:1px solid var(--line); scroll-margin-top:8px; } .ref:target .note { background:var(--accent-bg); }
.note { margin:0; padding:10px 12px 0; font-size:12.5px; line-height:1.55; } .note strong { font-weight:600; } .where { color:var(--accent); font-weight:600; font-size:11px; }
.more { margin:0; padding:2px 12px 0; font-size:12.5px; line-height:1.625; letter-spacing:-.015em; }
.note code, .more code, .narr code, .overview code { color:var(--accent); font-size:.92em; }
.scroll { overflow-x:auto; margin-top:10px; }
table.code { width:100%; border-collapse:collapse; table-layout:fixed; font-size:12px; line-height:1.75; tab-size:4; font-variant-ligatures:none; word-break:normal; }
table.code.split { min-width:640px; }
td { vertical-align:top; padding:0 8px; white-space:pre-wrap; overflow-wrap:anywhere; --t:0px; --b:0px; --l:0px; --r:0px;
  box-shadow: inset 0 var(--t) var(--hl), inset 0 calc(-1 * var(--b)) var(--hl), inset var(--l) 0 var(--hl), inset calc(-1 * var(--r)) 0 var(--hl); }
td.no { width:5ch; box-sizing:content-box; text-align:right; color:var(--muted); user-select:none; padding:0 6px 0 4px; font-size:.89em; }
td.add { background:var(--add); } td.del { background:var(--del); } td.empty { background:var(--empty); }
td.c.add::before { content:"+ "; color:var(--good); } td.c.del::before { content:"− "; color:var(--bad); }
tr.ho td.o:not(.add):not(.del), tr.hn td.n:not(.add):not(.del) { background:var(--hl-bg); }
tr.ho td.o.no, tr.hn td.n.no { --l:2px; } tr.ho td.o.c, tr.hn td.n.c { --r:2px; }
tr.ho.top td.o, tr.hn.top td.n { --t:2px; } tr.ho.bot td.o, tr.hn.bot td.n { --b:2px; }
.tk { color:var(--tk); font-weight:600; } .ts { color:var(--ts); } .tc { color:var(--tc); font-style:italic; } .tn { color:var(--tn); }
td.c.add::before, td.c.del::before { font-weight:700; }
.answer { border:1px solid var(--line); border-radius:6px; padding:6px 10px; } .answer summary { cursor:pointer; font-weight:600; }
.limits { margin-top:16px; padding:12px 18px; border:1px solid var(--line); border-radius:10px; background:var(--paper); }
.limits h2 { font-size:15px; letter-spacing:-.02em; margin:0 0 6px; } .limits ul { margin:0; padding-left:18px; }
@media (max-width: 860px) { .page { padding:14px 12px 60px; } .chapter { grid-template-columns:minmax(0,1fr); }
  .narr { position:static; max-height:none; } .panels { border-left:0; border-top:1px solid var(--line); }
  .lanes { justify-content:flex-start; } .lane + .lane { padding-left:0; border-left:0; } .storyboard li + li::before { margin:0 8px; } }
"""


def selftest() -> None:
    diff = "--- a/x\n+++ b/x\n@@ -1,4 +1,4 @@\n keep\n-old one\n-old two\n+new one\n tail\n"
    rows = pair_rows(diff)
    assert rows == [(1, "keep", 1, "keep"), (2, "old one", 2, "new one"), (3, "old two", None, None), (4, "tail", 3, "tail")], rows
    assert window(rows, "old", 2, 3) == (0, 4, 1, 2)
    assert window(rows, "new", 3, 3)[2:] == (3, 3)
    try:
        window(rows, "new", 3, 9)
    except TourError:
        pass
    else:
        raise AssertionError("a range past the end of the file must fail")
    assert "<script>" not in highlight('x = "<script>"  # c', "py")
    problems: list[str] = []
    T = Text(["ko", "en"], problems)
    assert T.get({"ko": "가", "en": "a"}, "x") == {"ko": "가", "en": "a"} and not problems
    T.get({"ko": "가"}, "y")
    T.get("가", "z")
    assert problems == ["y: missing en", "z: needs one text per language (ko, en)"], problems
    assert T.html(lambda lang: lang) == '<span class="l" lang="ko">ko</span><span class="l" lang="en">en</span>'
    assert Text(["ja"], []).ui("lines", "3") == "3行"
    mixed = {"groups": {"A": "set", "B": "flow"}, "steps": [{"group": "A"}, {"group": "B"}, {"group": "B"}]}
    assert lanes(mixed) == [("A", "set", [1]), ("B", "flow", [2, 3])]
    assert lanes({"order": "set", "steps": [{}, {}]}) == [("", "set", [1, 2])]
    for bad in ({"steps": [{"group": "A"}, {"group": "B"}, {"group": "A"}]}, {"steps": [{"group": "A"}, {}]}):
        try:
            lanes(bad)
        except TourError:
            continue
        raise AssertionError(f"lanes must reject {bad}")
    print("ok: selftest passed")


def main(argv: list[str]) -> int:
    if argv[1:] == ["--selftest"]:
        selftest()
        return 0
    args = argv[1:]
    repo = "."
    theme = ""
    if "--css" in args:
        i = args.index("--css")
        try:
            with open(args[i + 1], encoding="utf-8") as handle:
                theme = handle.read()
        except (IndexError, OSError) as error:
            print(f"FAIL --css: {error}", file=sys.stderr)
            return 2
        if "</style" in theme.lower():
            print("FAIL --css: the file must be plain CSS", file=sys.stderr)
            return 2
        del args[i:i + 2]
    if "--repo" in args:
        i = args.index("--repo")
        repo = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    if len(args) != 2 or not repo:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as handle:
            tour = json.load(handle)
        page = build(tour, repo, theme)
    except (OSError, json.JSONDecodeError, TourError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    with open(args[1], "w", encoding="utf-8") as handle:
        handle.write(page)
    print(f"ok: wrote {args[1]} ({len(tour['steps'])} steps); every code line was read from git")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
