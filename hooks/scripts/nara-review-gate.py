#!/usr/bin/env python3
"""
nara-kit review gate (PreToolUse hook).

Blocks a `git commit` that includes source changes when no fresh code-review
artifact exists under docs/review/. Deterministic enforcement of the dev-mode
`code-review` spine step — resistant to the agent rationalizing the gate away
under "small scope" (the failure this hook exists to prevent).

Fires ONLY inside an active nara dev-mode session (repo has docs/gap.md or
docs/plan.md), and ONLY when the staged set touches non-doc / non-test source.
Fails OPEN on any unexpected error (never bricks committing); the one hard-fail
path is "source staged + review missing/stale".

Escape hatch (human only): NARA_SKIP_REVIEW=1 in the environment Claude Code was
started with. The hook reads its own process env, so the agent cannot set it from a
Bash command. There is deliberately no in-command marker: the agent writes the
command, so any marker there would be a bypass the agent can use. The block messages
state that a human decides the skip and do not show how, so they never teach it.
"""
import glob
import json
import os
import re
import shlex
import subprocess
import sys

MSG_NONE = (
    "\n🚧 nara review-gate: source changes are staged but no code review exists.\n"
    "   docs/review/ has no report. Run  /nara-code-review  before committing.\n"
    "   Only a human can skip this: the session must have been started with\n"
    "   NARA_SKIP_REVIEW=1. Nothing in the command can skip it.\n"
)
MSG_STALE = (
    "\n🚧 nara review-gate: staged source is NEWER than the last code review.\n"
    "   The review in docs/review/ predates your latest edits — it is stale.\n"
    "   Re-run  /nara-code-review , then commit.\n"
    "   Only a human can skip this: the session must have been started with\n"
    "   NARA_SKIP_REVIEW=1. Nothing in the command can skip it.\n"
)


def allow():
    sys.exit(0)


def block(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)  # exit 2 = PreToolUse deny; stderr is surfaced to the agent


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


_NON_SOURCE_EXT = (
    # docs / text assets
    ".md", ".mdx", ".txt",
    # images / binaries (e.g. PR screenshots) — not reviewable source
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".pdf",
    # lockfiles / snapshots
    ".lock", ".snap",
)


def is_source(path):
    p = path.lower()
    if p.endswith(_NON_SOURCE_EXT):
        return False
    if p.startswith("docs/") or p.startswith(".claude/"):
        return False
    if p.startswith("tests/") or "/tests/" in p or "/__tests__/" in p:
        return False
    if re.search(r"\.(test|spec)\.[jt]sx?$", p):
        return False
    return True


def mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def staged_mtimes(files, cwd):
    """When each file's staged content was written, from the index's stat record.

    The working-tree mtime answers the wrong question: a file staged before the review
    and edited again afterwards (unstaged) looks newer than the review even though the
    commit carries only the reviewed content. The index records the file's stat at
    `git add` time. It is zero when git could not record one (e.g. a partial `add -p`);
    the caller falls back to the working-tree mtime for those.
    """
    res = run(["git", "ls-files", "--debug", "--"] + files, cwd)
    found = {}
    current = None
    for line in res.stdout.splitlines() if res.returncode == 0 else []:
        if not line.startswith(" "):
            current = line.strip()
        elif current and line.strip().startswith("mtime:"):
            secs, _, nanos = line.split(":", 1)[1].strip().partition(":")
            try:
                found[current] = int(secs) + int(nanos or 0) / 1e9
            except ValueError:
                pass
    return found


# Words that may precede the real command in a segment: assignments are handled
# separately; these are shell keywords and the wrappers people actually type.
_PREFIX_WORDS = {"then", "do", "else", "if", "while", "until", "!", "{"}
# git global options that take their value as the next word.
_GIT_OPTS_WITH_VALUE = {
    "-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix",
}
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# Used only when the command cannot be tokenized (unbalanced quotes, heredoc bodies).
# It over-matches (`git log --grep commit`) on purpose: a parse failure must not open the gate.
_FALLBACK_COMMIT = re.compile(r"\bgit\b[^\n;&|]*\scommit(?=\s|$)")


def _commit_dir(words, cwd):
    """Directory a segment's `git commit` runs in, or None when it is not a real commit."""
    i = 0
    while i < len(words):
        w = words[i]
        if w in _PREFIX_WORDS or _ASSIGNMENT.match(w):
            i += 1
        elif w == "env":
            i += 1
            while i < len(words) and (words[i].startswith("-") or _ASSIGNMENT.match(words[i])):
                i += 2 if words[i] == "-u" else 1
        elif w == "command":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 1
        elif w == "rtk":
            i += 2 if i + 1 < len(words) and words[i + 1] == "proxy" else 1
        else:
            break
    if i >= len(words) or os.path.basename(words[i]) != "git":
        return None
    i += 1
    here = cwd
    while i < len(words) and words[i].startswith("-"):
        if words[i] in _GIT_OPTS_WITH_VALUE:
            if words[i] == "-C" and i + 1 < len(words):
                # Each -C is relative to the previous one, as git resolves it.
                here = os.path.join(here, os.path.expandvars(os.path.expanduser(words[i + 1])))
            i += 2
        else:
            i += 1
    if i >= len(words) or words[i] != "commit":
        return None
    if "--dry-run" in words[i + 1:]:
        return None
    return here


# Innermost `$(...)` or backticks: lifted out and scanned on their own, so the outer
# command keeps one word in their place (e.g. `git -C "$(pwd)" commit`).
_SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")


def commit_dirs(cmd, cwd):
    """Directories of every `git commit` the shell command would run.

    Tokenizes like the shell (quotes kept together), so "git commit" inside an echo
    or a commit message is one word and never matches. Newlines are command
    separators; `#` is left alone because it rarely starts a comment in agent commands.
    """
    inner = []

    def lift(m):
        inner.append(m.group(1) if m.group(1) is not None else m.group(2))
        return "_SUBST_"

    flat = _SUBST.sub(lift, cmd.replace("\\\n", " "))
    dirs = _scan(flat, cwd)
    if dirs is None:
        # Untokenizable (usually a heredoc body): the first line still names the repo.
        head = re.split(r"<<|\n", flat, maxsplit=1)[0]
        dirs = _scan(head, cwd) or ([cwd] if _FALLBACK_COMMIT.search(cmd) else [])
    for part in inner:
        dirs += commit_dirs(part, cwd)
    return dirs


def _scan(cmd, cwd):
    """commit dirs of an already-flattened command, or None when it cannot be tokenized."""
    lex = shlex.shlex(cmd.replace("\n", ";"), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        tokens = list(lex)
    except ValueError:
        return None
    dirs, words = [], []
    for tok in tokens + [";"]:
        if tok and all(c in lex.punctuation_chars for c in tok):
            found = _commit_dir(words, cwd)
            if found:
                dirs.append(found)
            words = []
        else:
            words.append(tok)
    return dirs


def review_block(repo_dir):
    """The block message for a commit run in repo_dir, or None to let it through."""
    root_res = run(["git", "rev-parse", "--show-toplevel"], repo_dir)
    if root_res.returncode != 0:
        return None
    root = root_res.stdout.strip()

    # Only enforce inside an active nara dev-mode session.
    if not (
        os.path.exists(os.path.join(root, "docs", "gap.md"))
        or os.path.exists(os.path.join(root, "docs", "plan.md"))
    ):
        return None

    staged_res = run(["git", "diff", "--cached", "--name-only"], root)
    if staged_res.returncode != 0:
        return None
    staged = [f for f in staged_res.stdout.splitlines() if f.strip()]
    source_files = [f for f in staged if is_source(f)]
    if not source_files:
        return None  # docs/test-only commit — nothing to review-gate

    reviews = glob.glob(os.path.join(root, "docs", "review", "*.md"))
    if not reviews:
        return MSG_NONE

    newest_review = max(mtime(p) for p in reviews)
    # Paths from `git diff --cached --name-only` are root-relative; ask from the root.
    staged_at = staged_mtimes(source_files, root)
    source_mtimes = [
        staged_at.get(f) or mtime(os.path.join(root, f))
        for f in source_files
        if os.path.exists(os.path.join(root, f))
    ]
    newest_source = max(source_mtimes) if source_mtimes else 0.0
    if newest_review < newest_source:
        return MSG_STALE
    return None


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        allow()

    if data.get("tool_name") != "Bash":
        allow()

    cmd = ((data.get("tool_input") or {}).get("command") or "")
    cwd = data.get("cwd") or os.getcwd()
    dirs = commit_dirs(cmd, cwd)
    if not dirs:
        allow()
    if os.environ.get("NARA_SKIP_REVIEW") == "1":
        allow()

    for repo_dir in dict.fromkeys(dirs):
        # shortcut: a -C value the hook cannot resolve (`$R`, `$(...)`) is judged at the
        # session cwd, which is right for `$(git rev-parse --show-toplevel)`, the usual case.
        msg = review_block(repo_dir if os.path.isdir(repo_dir) else cwd)
        if msg:
            block(msg)
    allow()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        # Fail open: a bug in the gate must never block all commits.
        sys.exit(0)
