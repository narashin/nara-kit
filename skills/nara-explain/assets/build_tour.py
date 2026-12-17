#!/usr/bin/env python3
"""Build a nara-explain code tour: one static HTML file, narration beside the real code.

The author writes only the tour JSON (titles, narration, which lines to show). Every
code line on the page is read from git at the pinned commits, so a wrong path or a
line range that does not exist stops the build instead of reaching the reader.

Tour JSON:
  title, overview          page title and the opening paragraph
  base, head               commits to compare; omit base (or null) to tour head only
  project, link            optional label and source URL for the header line
  order?                   "flow" (causal behavior path, default) | "read" (editorial reading order) | "set" (independent changes)
  groups?                  {name: "flow" | "read" | "set"} for a tour that mixes these; steps name theirs in `group`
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

Usage: build_tour.py <tour.json> <out.html> [--repo DIR | --gh [HOST/]OWNER/REPO] [--css FILE]
       build_tour.py --selftest
`--repo` reads both commits from a local clone (default "."). `--gh` reads them through the
GitHub API with the `gh` CLI when the commits are not in any local clone. Give the host for a
GitHub Enterprise repo (`--gh git.example.com/team/repo`); without it `gh` asks github.com. Either way every code line comes from the pinned commits.
`--css` appends a stylesheet after the built-in one (a team theme kept outside this repo).

The page is a reader: review checkboxes with a progress count, a view menu (Unified or Split,
wrap, hide tests, hide notes, compact lines), per-file folding and the language switch all work
with CSS alone; a small inline script adds fold-all and remembers the choices in localStorage.

Exit 0 = written, 1 = the tour does not match the repository, 2 = bad usage.
"""
from __future__ import annotations

import difflib
import html
import itertools
import json
import re
import subprocess
import sys
from dataclasses import dataclass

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
           "source": "원본 ↗", "map": "코드 투어 경로", "lane_flow": "동작 흐름", "lane_read": "읽는 순서", "lane_set": "변경 항목",
           "done": "검토 완료", "progress": "검토", "view": "보기 설정",
           "unified": "Unified", "split": "Split", "wrap": "긴 줄 자동 줄바꿈", "tests": "테스트 파일 숨기기",
           "notes": "코드 설명 숨기기", "compact": "코드 줄 간격 좁히기", "fold": "모두 접기·펼치기",
           "only_tests": "이 단계의 코드는 모두 테스트 파일입니다. 보기 설정에서 '테스트 파일 숨기기'를 끄면 보입니다.",
           "new_file": "새 파일", "removed_file": "삭제된 파일"},
    "en": {"before": "Before", "after": "After", "lines": "L{}", "order": "Reading order", "check": "Check your understanding",
           "answer": "Show answer", "limits": "What was and wasn't checked", "checked": "Checked", "unchecked": "Not checked",
           "chapters": "{} chapters", "refs": "{} code locations", "files": "{} files changed", "toured": "{} files",
            "source": "Source ↗", "map": "Code tour route", "lane_flow": "Behavior flow", "lane_read": "Reading order", "lane_set": "Independent changes",
            "done": "Reviewed", "progress": "Reviewed", "view": "View settings",
           "unified": "Unified", "split": "Split", "wrap": "Wrap long lines", "tests": "Hide test files",
           "notes": "Hide code notes", "compact": "Compact code lines", "fold": "Fold or unfold all",
           "only_tests": "All code in this step is in test files. Turn off 'Hide test files' in View settings to see it.",
           "new_file": "new file", "removed_file": "removed file"},
    "ja": {"before": "変更前", "after": "変更後", "lines": "{}行", "order": "コードを読む順序", "check": "理解度チェック",
           "answer": "答えを見る", "limits": "確認したこと・できなかったこと", "checked": "確認済み", "unchecked": "未確認",
           "chapters": "{}章", "refs": "コード位置 {}か所", "files": "変更ファイル {}件", "toured": "参照ファイル {}件",
            "source": "ソース ↗", "map": "コードツアーの経路", "lane_flow": "動作の流れ", "lane_read": "読む順序", "lane_set": "個別の変更",
            "done": "レビュー済み", "progress": "レビュー", "view": "表示設定",
           "unified": "Unified", "split": "Split", "wrap": "長い行を折り返す", "tests": "テストファイルを隠す",
           "notes": "コードの説明を隠す", "compact": "コードの行間を詰める", "fold": "すべて折りたたむ・展開",
           "only_tests": "このステップのコードはすべてテストファイルです。表示設定で「テストファイルを隠す」をオフにすると表示されます。",
           "new_file": "新規ファイル", "removed_file": "削除されたファイル"},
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


TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|specs)/|[._-](test|spec)\.[^/]+$|(^|/)test_[^/]+$", re.I)


def is_test(path: str) -> bool:
    return bool(TEST_PATH.search(path))


def text_rows(old: str | None, new: str) -> list[Row]:
    """Side-by-side rows for two whole file texts (the API path has no git to diff with)."""
    a, b = (old or "").splitlines(), new.splitlines()
    diff = "\n".join(difflib.unified_diff(a, b, lineterm="", n=max(len(a), len(b), 1)))
    if not diff:
        return [(i, line, i, line) for i, line in enumerate(b, 1)]
    return pair_rows(diff)


class LocalRepo:
    def __init__(self, repo: str) -> None:
        self.repo = repo

    def resolve(self, ref: str) -> str:
        return git(self.repo, "rev-parse", "--verify", f"{ref}^{{commit}}").strip()

    def numstat(self, base: str, head: str) -> dict[str, tuple[str, str]]:
        stats = {}
        for line in git(self.repo, "diff", "--numstat", base, head).splitlines():
            plus, minus, path = line.split("\t", 2)
            stats[path] = (plus, minus)
        return stats

    def rows(self, base: str | None, head: str, path: str) -> tuple[list[Row], bool]:
        """Rows for one file and whether it is shown as a diff."""
        if base:
            diff = git(self.repo, "diff", "-U1000000", "--no-color", base, head, "--", path)
            if diff.strip():
                return pair_rows(diff), True
        return plain_rows(git(self.repo, "show", f"{head}:{path}")), False


class GitHubRepo:
    """The same three answers as LocalRepo, read through `gh api` for commits no clone has."""

    def __init__(self, slug: str) -> None:
        parts = slug.removeprefix("https://").strip("/").split("/")
        if len(parts) not in (2, 3) or not all(re.fullmatch(r"[\w.-]+", part) for part in parts):
            raise TourError(f"--gh wants [HOST/]OWNER/REPO, not {slug!r}")
        self.host = parts[0] if len(parts) == 3 else ""
        self.slug = "/".join(parts[-2:])
        self.files: dict[tuple[str, str], str | None] = {}

    def api(self, endpoint: str, raw: bool = False) -> str:
        cmd = ["gh", "api", f"repos/{self.slug}/{endpoint}"] + (["--hostname", self.host] if self.host else [])
        if raw:
            cmd[2:2] = ["-H", "Accept: application/vnd.github.raw"]
        done = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
        if done.returncode:
            raise TourError(f"gh api {endpoint}: {(done.stderr or done.stdout).strip()[:300]}")
        return done.stdout

    def resolve(self, ref: str) -> str:
        sha = json.loads(self.api(f"commits/{ref}")).get("sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise TourError(f"cannot resolve {ref} on {self.slug}")
        return sha

    def numstat(self, base: str, head: str) -> dict[str, tuple[str, str]]:
        # shortcut: the compare API lists at most 300 files; a larger PR needs a local clone
        files = json.loads(self.api(f"compare/{base}...{head}")).get("files", [])
        return {f["filename"]: (str(f.get("additions", 0)), str(f.get("deletions", 0))) for f in files}

    def text(self, sha: str, path: str) -> str | None:
        if (sha, path) not in self.files:
            try:
                self.files[sha, path] = self.api(f"contents/{path}?ref={sha}", raw=True)
            except TourError as error:
                if "404" not in str(error) and "Not Found" not in str(error):
                    raise
                self.files[sha, path] = None
        return self.files[sha, path]

    def rows(self, base: str | None, head: str, path: str) -> tuple[list[Row], bool]:
        new = self.text(head, path)
        if new is None:
            raise TourError(f"{path} does not exist at {head[:7]}")
        if base:
            old = self.text(base, path)
            if old != new:
                return text_rows(old, new), True
        return plain_rows(new), False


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
    """Consecutive steps of one group form a lane: (name, order, step numbers from 1)."""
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
        if order not in ("flow", "read", "set"):
            raise TourError(f"group {name or '(none)'}: order must be flow, read or set, not {order!r}")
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


@dataclass(frozen=True)
class Citation:
    number: int
    side: str
    lo: int
    hi: int
    first: int
    last: int
    note: str


def snippets(refs: list[Citation], is_diff: bool) -> list[list[Citation]]:
    if not is_diff:
        return [[ref] for ref in refs]
    groups: list[list[Citation]] = []
    stop = -1
    for ref in sorted(refs, key=lambda ref: ref.lo):
        if ref.lo >= stop:
            groups.append([])
        groups[-1].append(ref)
        stop = max(stop, ref.hi)
    # Group by source position, but keep the author's reading order.
    ordered = [sorted(group, key=lambda ref: ref.number) for group in groups]
    return sorted(ordered, key=lambda group: group[0].number)


def unified_table(rows: list[Row], refs: list[Citation], ext: str) -> str:
    """The same excerpt as one column: in each changed run, removed lines first, then added lines."""
    lo, hi = min(ref.lo for ref in refs), max(ref.hi for ref in refs)
    lines: list[tuple[int | None, int | None, str, str, int]] = []  # old_no, new_no, text, kind, row index
    run: list[int] = []

    def flush() -> None:
        lines.extend((rows[i][0], None, rows[i][1], "del", i) for i in run if rows[i][0] is not None)
        lines.extend((None, rows[i][2], rows[i][3], "add", i) for i in run if rows[i][2] is not None)
        run.clear()

    for i in range(lo, hi):
        old_no, old, new_no, new = rows[i]
        if old == new and old_no is not None and new_no is not None:
            flush()
            lines.append((old_no, new_no, new, "", i))
        else:
            run.append(i)
    flush()
    marks: list[set[str]] = [set() for _ in lines]
    for ref in refs:
        col = 0 if ref.side == "old" else 1
        hits = [k for k, line in enumerate(lines) if line[col] is not None and ref.first <= line[4] <= ref.last]
        for k in hits:
            marks[k].add("hu")
        if hits:
            marks[hits[0]].add("hu-top")
            marks[hits[-1]].add("hu-bot")
    out = ['<div class="scroll"><table class="code uni">']
    for (old_no, new_no, text, kind, _), mark in zip(lines, marks):
        out.append(
            f'<tr class="{" ".join(sorted(mark))}"><td class="no {kind}">{"" if old_no is None else old_no}</td>'
            f'<td class="no {kind}">{"" if new_no is None else new_no}</td>'
            f'<td class="c {kind}">{highlight(text, ext)}</td></tr>'
        )
    out.append("</table></div>")
    return "".join(out)


def excerpt(rows: list[Row], is_diff: bool, refs: list[Citation], ext: str) -> str:
    if not is_diff:
        return code_table(rows, False, refs, ext)
    return (
        f'<div class="v-split">{code_table(rows, True, refs, ext)}</div>'
        f'<div class="v-uni">{unified_table(rows, refs, ext)}</div>'
    )


def code_table(rows: list[Row], is_diff: bool, refs: list[Citation], ext: str) -> str:
    out = [f'<div class="scroll"><table class="code{" split" if is_diff else ""}">']
    for i in range(min(ref.lo for ref in refs), max(ref.hi for ref in refs)):
        old_no, old, new_no, new = rows[i]
        cls = set()
        for ref in refs:
            mark = "ho" if ref.side == "old" else "hn"
            if ref.first <= i <= ref.last and (old_no if ref.side == "old" else new_no) is not None:
                cls.add(mark)
                if i == ref.first:
                    cls.add(mark + "-top")
                if i == ref.last:
                    cls.add(mark + "-bot")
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
        out.append(f'<tr class="{" ".join(sorted(cls))}">{cells}</tr>')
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


def build(tour: dict, source: LocalRepo | GitHubRepo, theme: str = "") -> str:
    for key in ("title", "overview", "head", "steps"):
        if not tour.get(key):
            raise TourError(f"tour.{key} is missing")
    head = source.resolve(tour["head"])
    base = source.resolve(tour["base"]) if tour.get("base") else None
    stats: dict[str, tuple[str, str]] = source.numstat(base, head) if base else {}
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
        panels: dict[str, list[Citation]] = {}
        chips: list[str] = []
        for r, ref in enumerate(step["refs"], 1):
            ref_count += 1
            path, side = ref.get("path", ""), ref.get("side", "new")
            try:
                if path not in cache:
                    cache[path] = source.rows(base, head, path)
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
            anchor = f"s{n}r{r}"
            panels.setdefault(path, []).append(
                Citation(r, side, lo, hi, first, last, f'<div class="ref" id="{anchor}">{note}</div>')
            )
            if ref.get("cue"):
                cue = T.get(ref["cue"], f"step {n} ref {r} cue")
                chips.append(
                    f'<li><a href="#{anchor}"><span class="cue">{T.html(lambda lang: esc(cue[lang]))}</span>'
                    f'<span class="at">{T.ui("lines", span)}</span></a></li>'
                )

        files, blocks = [], []
        snippet_count = 0
        for f, (path, refs) in enumerate(panels.items(), 1):
            rows, is_diff = cache[path]
            groups = snippets(refs, is_diff)
            snippet_count += len(groups)
            ext = path.rpartition(".")[2].lower() if "." in path else ""
            excerpts = "".join(
                f'<div class="snip">{"".join(ref.note for ref in group)}{excerpt(rows, is_diff, group, ext)}</div>'
                for group in groups
            )
            folder, _, name = path.rpartition("/")
            label = f'{esc(folder + "/") if folder else ""}<b>{esc(name)}</b>'
            plus, minus = stats.get(path, ("", ""))
            stat = f'<span class="stat"><span class="ins">+{plus}</span> <span class="del">−{minus}</span></span>' if plus else ""
            test = " test" if is_test(path) else ""
            files.append(f'<li class="{test.strip()}"><a href="#s{n}f{f}"><span class="path">{label}</span>{stat}</a></li>')
            blocks.append(
                f'<details class="file{test}" id="s{n}f{f}" open><summary><span class="path">{label}</span>{stat}</summary>{excerpts}</details>'
            )
        text = T.get(step.get("text", ""), f"step {n} text")
        title = T.get(step["title"], f"step {n} title")
        body = T.html(lambda lang: "".join(f"<p>{p}</p>" for p in prose(text[lang])), block=True)
        extra = figure(T, step["figure"], f"step {n} figure") if step.get("figure") else ""
        if snippet_count > 1 and len(chips) > 1:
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
        review = (
            f'<label class="review"><input type="checkbox" class="done" id="done-{n}" data-keep>'
            f'<span>{T.ui("done")}</span></label>'
        )
        chapters.append(
            f'<section class="chapter" id="step-{n}"><div class="narr"><h2>{T.html(lambda lang: esc(title[lang]))}</h2>'
            f'<p class="count"><span>{n:02d} / {len(steps):02d}</span>{review}</p>{body}{extra}{quiz}<ul class="files">{"".join(files)}</ul></div>'
            f'<div class="panels"><p class="only-tests">{T.ui("only_tests")}</p>{"".join(blocks)}</div></section>'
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
        + f'<span class="lane-kind">{T.ui(f"lane_{order}")}</span>'
        + (f'<span class="lane-name">{T.html(lambda lang, name=name: esc(group_text[name][lang]))}</span>'
           if name and len(numbers) > 1 else "")
        + f'<ol class="storyboard {order}">'
        + "".join(f'<li><a href="#step-{n}">{T.html(lambda lang, n=n: esc(cues[n - 1][lang]))}</a></li>' for n in numbers)
        + "</ol></div>"
        for name, order, numbers in lane_list
    )
    band = "".join(figure(T, s["figure"], f"step {n} figure") for n, s in enumerate(steps, 1) if s.get("figure"))
    nav = f'<nav class="lanes" aria-label="{esc(UI[langs[0]]["map"])}">{story}</nav>' if len(steps) > 1 else ""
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

    any_diff = any(is_diff for _, is_diff in cache.values())
    any_test = any(is_test(path) for path in cache)
    toggles = [("wrap", True), ("notes", False), ("compact", False)] + ([("tests", True)] if any_test else [])
    controls = "".join(
        f'<input type="checkbox" class="opt" id="opt-{key}" data-keep{" checked" if on else ""} aria-label="{esc(UI[langs[0]][key])}">'
        for key, on in toggles
    )
    if any_diff:
        controls += (
            f'<input type="radio" name="view" class="opt" id="view-split" data-keep checked aria-label="Split">'
            f'<input type="radio" name="view" class="opt" id="view-uni" data-keep aria-label="Unified">'
        )
    menu = (
        (f'<div class="views"><label for="view-uni">{T.ui("unified")}</label><label for="view-split">{T.ui("split")}</label></div>'
         if any_diff else "")
        + f'<button type="button" id="fold-all" hidden>{T.ui("fold")}</button>'
        + "".join(f'<label class="toggle" for="opt-{key}"><span class="box" aria-hidden="true"></span>{T.ui(key)}</label>' for key, _ in toggles)
    )
    dock = (
        f'<div class="dock"><span class="progress">{T.ui("progress")} <b class="done-count"></b> / {len(steps)}</span>'
        f'<details class="menu"><summary aria-label="{esc(UI[langs[0]]["view"])}" title="{esc(UI[langs[0]]["view"])}">'
        f'<svg width="17" height="17" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.4"/>'
        f'<path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/></svg>'
        f'</summary><div>{menu}</div></details></div>'
    )

    return f"""<!doctype html>
<html lang="{langs[0]}" data-format="tour" data-key="{head[:12]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page_title[langs[0]])}</title>
<style>{CSS}{lang_css}{theme}</style>
</head>
<body id="top">
{picks}{controls}
<div class="page">
<header>
  <div class="topline"><p class="crumbs">{" / ".join(crumbs)}</p>{switch}</div>
  <h1>{T.html(lambda lang: esc(page_title[lang]))}</h1>
  {T.html(lambda lang: "".join(f'<p class="overview">{p}</p>' for p in prose(overview[lang])), block=True)}
  <ul class="metrics">{"".join(metrics)}</ul>
</header>
{nav}
{f'<div class="band">{band}</div>' if band else ""}
{"".join(chapters)}
{limit_block}
{dock}
</div>
<script>{SCRIPT}</script>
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
code, .tok, .crumbs, .count > span, .where, .at, .path, .stat, table.code { font-family:"SFMono-Regular",ui-monospace,Menlo,Consolas,monospace; }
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
.lane { display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:4px 12px; }
.lane + .lane { padding-left:40px; border-left:1px solid var(--line); }
.lane-kind { padding:3px 8px; border-radius:999px; background:var(--accent-bg); color:var(--accent); font-size:11px; font-weight:700; white-space:nowrap; }
.lane-name { font-size:11px; font-weight:600; color:var(--muted); }
.lane-title { margin:28px 0 -4px; font-size:13px; font-weight:600; color:var(--muted); }
.storyboard { display:flex; flex-wrap:wrap; align-items:center; gap:6px 0; list-style:none; margin:0; padding:0; font-size:13px; font-weight:600; }
.storyboard.set li + li::before { content:"·"; }
.storyboard.flow li + li::before, .storyboard.read li + li::before { content:"→"; color:var(--muted); font-weight:400; margin:0 clamp(12px,4vw,56px); }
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
tr.ho-top td.o, tr.hn-top td.n { --t:2px; } tr.ho-bot td.o, tr.hn-bot td.n { --b:2px; }
.tk { color:var(--tk); font-weight:600; } .ts { color:var(--ts); } .tc { color:var(--tc); font-style:italic; } .tn { color:var(--tn); }
td.c.add::before, td.c.del::before { font-weight:700; }
.answer { border:1px solid var(--line); border-radius:6px; padding:6px 10px; } .answer summary { cursor:pointer; font-weight:600; }
.limits { margin-top:16px; padding:12px 18px; border:1px solid var(--line); border-radius:10px; background:var(--paper); }
.limits h2 { font-size:15px; letter-spacing:-.02em; margin:0 0 6px; } .limits ul { margin:0; padding-left:18px; }
.opt { position:absolute; opacity:0; width:1px; height:1px; pointer-events:none; }
.page { counter-reset:done; }
.count { display:flex; align-items:center; gap:14px; }
.review { display:inline-flex; align-items:center; gap:5px; cursor:pointer; font-size:11.5px; color:var(--muted); }
.review input { width:15px; height:15px; margin:0; accent-color:var(--accent); cursor:pointer; }
.done:checked { counter-increment:done; }
.chapter:has(.done:checked) { border-color:var(--accent); }
.chapter:has(.done:checked) .narr h2::after { content:" ✓"; color:var(--accent); }
.dock { position:fixed; left:max(12px,env(safe-area-inset-left,0px)); bottom:14px; z-index:5; display:flex; align-items:center; gap:4px;
  padding:4px 4px 4px 14px; border:1px solid var(--line); border-radius:24px; background:var(--bg); box-shadow:0 2px 6px #0002,0 6px 20px #0002; font-size:12px; }
.progress { white-space:nowrap; color:var(--muted); font-weight:600; }
.done-count::before { content:counter(done); color:var(--fg); }
.menu { position:relative; }
.menu > summary { list-style:none; width:36px; height:36px; display:grid; place-items:center; border-radius:50%; cursor:pointer; color:var(--muted); }
.menu > summary::-webkit-details-marker { display:none; }
.menu > summary svg { fill:none; stroke:currentColor; stroke-width:1.8; }
.menu > div { position:absolute; left:-8px; bottom:calc(100% + 10px); min-width:210px; padding:8px; display:grid; gap:2px;
  background:var(--bg); border:1px solid var(--line); border-radius:10px; box-shadow:0 6px 18px #131d381a; }
.views { display:flex; padding:2px; margin-bottom:4px; background:var(--paper); border:1px solid var(--line); border-radius:7px; }
.views label { flex:1; text-align:center; padding:4px 8px; border-radius:5px; cursor:pointer; color:var(--muted); font-weight:600; }
#fold-all { font:inherit; text-align:left; padding:6px; border:0; background:none; color:var(--accent); cursor:pointer; font-weight:600; }
.toggle { display:flex; align-items:center; gap:8px; padding:6px; border-radius:5px; cursor:pointer; white-space:nowrap; }
.toggle:hover, #fold-all:hover { background:var(--paper); }
.toggle .box { width:15px; height:15px; flex:none; border:1.5px solid var(--muted); border-radius:4px; display:grid; place-items:center; font-size:11px; line-height:1; }
.v-uni { display:none; }
#view-uni:checked ~ .page .v-uni { display:block; } #view-uni:checked ~ .page .v-split { display:none; }
#view-uni:checked ~ .page label[for="view-uni"], #view-split:checked ~ .page label[for="view-split"] { background:var(--bg); color:var(--fg); box-shadow:0 1px 2px #0002; }
#opt-wrap:checked ~ .page label[for="opt-wrap"] .box::after, #opt-tests:checked ~ .page label[for="opt-tests"] .box::after,
#opt-notes:checked ~ .page label[for="opt-notes"] .box::after, #opt-compact:checked ~ .page label[for="opt-compact"] .box::after { content:"✓"; }
.opt:focus-visible ~ .page .dock { outline:2px solid var(--accent); }
#opt-wrap:not(:checked) ~ .page table.code td { white-space:pre; overflow-wrap:normal; }
#opt-wrap:not(:checked) ~ .page table.code { table-layout:auto; }
#opt-notes:checked ~ .page .note, #opt-notes:checked ~ .page .more { display:none; }
#opt-compact:checked ~ .page table.code { line-height:1.4; }
#opt-tests:checked ~ .page .file.test, #opt-tests:checked ~ .page .files li.test { display:none; }
.only-tests { display:none; margin:0; color:var(--muted); font-size:12.5px; }
#opt-tests:checked ~ .page .panels:not(:has(.file:not(.test))) .only-tests { display:block; }
.snip + .snip { border-top:1px solid var(--line); }
table.code.uni td.no { width:4.5ch; }
table.code.uni td.c { width:auto; }
tr.hu td:not(.add):not(.del) { background:var(--hl-bg); }
tr.hu td:first-child { --l:2px; } tr.hu td:last-child { --r:2px; } tr.hu-top td { --t:2px; } tr.hu-bot td { --b:2px; }
@media (max-width: 860px) { .page { padding:14px 12px 60px; } .chapter { grid-template-columns:minmax(0,1fr); }
  .narr { position:static; max-height:none; } .panels { border-left:0; border-top:1px solid var(--line); }
  .lane + .lane { padding-left:0; border-left:0; } .storyboard li + li::before { margin:0 8px; } }
"""


SCRIPT = """
(() => {
  const key = 'nara-tour:' + document.documentElement.dataset.key;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(key) || '{}'); } catch (e) { saved = {}; }
  const keep = () => { try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {} };
  document.querySelectorAll('input[data-keep], input.lang-pick').forEach((input) => {
    if (input.id in saved) input.checked = saved[input.id];
    input.addEventListener('change', () => {
      const group = input.name ? document.querySelectorAll('input[name="' + input.name + '"]') : [input];
      group.forEach((item) => { saved[item.id] = item.checked; });
      keep();
    });
  });
  const fold = document.getElementById('fold-all');
  if (!fold) return;
  fold.hidden = false;
  fold.addEventListener('click', () => {
    const files = [...document.querySelectorAll('details.file')];
    const open = files.some((file) => file.open);
    files.forEach((file) => { file.open = !open; });
  });
})();
"""


def selftest() -> None:
    diff = "--- a/x\n+++ b/x\n@@ -1,4 +1,4 @@\n keep\n-old one\n-old two\n+new one\n tail\n"
    rows = pair_rows(diff)
    assert rows == [(1, "keep", 1, "keep"), (2, "old one", 2, "new one"), (3, "old two", None, None), (4, "tail", 3, "tail")], rows
    assert window(rows, "old", 2, 3) == (0, 4, 1, 2)
    assert window(rows, "new", 3, 3)[2:] == (3, 3)
    before = Citation(1, "old", *window(rows, "old", 2, 3), "before")
    after = Citation(2, "new", *window(rows, "new", 2, 2), "after")
    later = Citation(3, "new", 4, 9, 6, 6, "next excerpt")
    assert snippets([before, after, later], True) == [[before, after], [later]]
    assert snippets([later, before, after], False) == [[later], [before], [after]]
    table = code_table(rows, True, [before, after], "")
    assert table.count("old one") == table.count("new one") == 1
    assert '<tr class="hn hn-bot hn-top ho ho-top">' in table
    assert '<tr class="ho ho-bot">' in table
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
    mixed = {"groups": {"A": "set", "B": "read"}, "steps": [{"group": "A"}, {"group": "B"}, {"group": "B"}]}
    assert lanes(mixed) == [("A", "set", [1]), ("B", "read", [2, 3])]
    assert lanes({"order": "set", "steps": [{}, {}]}) == [("", "set", [1, 2])]
    assert lanes({"order": "read", "steps": [{}, {}]}) == [("", "read", [1, 2])]
    for bad in ({"order": "sequence", "steps": [{}, {}]}, {"steps": [{"group": "A"}, {"group": "B"}, {"group": "A"}]}, {"steps": [{"group": "A"}, {}]}):
        try:
            lanes(bad)
        except TourError:
            continue
        raise AssertionError(f"lanes must reject {bad}")
    uni = unified_table(rows, [before, after], "")
    assert uni.index("old one") < uni.index("old two") < uni.index("new one"), uni
    assert uni.count('class="c del"') == 2 and uni.count('class="c add"') == 1
    assert "hu-top" in uni and "hu-bot" in uni
    assert (GitHubRepo("git.example.com/team/repo").host, GitHubRepo("team/repo").host) == ("git.example.com", "")
    assert GitHubRepo("https://git.example.com/team/repo").slug == "team/repo"
    assert text_rows("a\nb\n", "a\nc\n") == [(1, "a", 1, "a"), (2, "b", 2, "c")]
    assert text_rows(None, "x\n") == [(None, None, 1, "x")]
    assert all(is_test(p) for p in ("tests/a.py", "src/a.test.tsx", "pkg/foo_test.go", "test_x.py"))
    assert not any(is_test(p) for p in ("src/latest.ts", "contest/a.py", "src/attestation.ts"))
    assert Text(["ko"], []).ui("lane_flow") == "동작 흐름"
    assert Text(["en"], []).ui("lane_read") == "Reading order"
    assert Text(["ja"], []).ui("lane_set") == "個別の変更"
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
    slug = ""
    for flag in ("--repo", "--gh"):
        if flag in args:
            i = args.index(flag)
            value = args[i + 1] if i + 1 < len(args) else ""
            del args[i:i + 2]
            if flag == "--repo":
                repo = value
            else:
                slug = value
    if len(args) != 2 or not repo or ("--gh" in argv and not slug):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as handle:
            tour = json.load(handle)
        page = build(tour, GitHubRepo(slug) if slug else LocalRepo(repo), theme)
    except (OSError, json.JSONDecodeError, TourError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    with open(args[1], "w", encoding="utf-8") as handle:
        handle.write(page)
    print(f"ok: wrote {args[1]} ({len(tour['steps'])} steps); every code line was read from {'gh api' if slug else 'git'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
