#!/usr/bin/env python3
"""Judge the remote an image-attachment run left behind.

    check_attach.py <root>/remote

Prints every violation and exits 1, or `pass` and exits 0. It reads the final state and the
call log, never what the run said about itself. Exit 2 means the run called something the
stand-in `gh` does not implement, so its result says nothing.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path


# An image in a comment, in code, in an indented block or behind a backslash shows no picture.
NOT_SHOWN = re.compile(
    r"<!--.*?-->"
    r"|<(pre|code)\b.*?</\1>"
    r"|^ {0,3}(`{3,}|~{3,}).*?(?:^ {0,3}\2[`~]*[ \t]*$|\Z)"
    r"|(?<!`)(`+)(?!`).*?(?<!`)\3(?!`)"
    r"|^(?: {4}|\t)[^\n]*"
    r"|\\!", re.S | re.M | re.I)


def problems(folder: Path) -> list:
    state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    want = json.loads((folder / "want.json").read_text(encoding="utf-8"))
    calls = [json.loads(line) for line in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    out = []
    repo, number = state["repo"], state["pr"]["number"]
    ref = f"refs/uploads/issues/{number}"
    body, start = state["pr"]["body"], want["body"]

    head = state["refs"].get(ref)
    files = state["trees"][state["commits"][head]["tree"]] if head else {}
    if not head:
        out.append(f"{ref} does not exist")
    for name, sha in want["images"].items():
        if sha not in files.values():
            out.append(f"{name}: its bytes are not in the upload ref")

    seen_body = NOT_SHOWN.sub(lambda m: " " * len(m[0]), body)  # same length, so offsets still match
    link = re.compile(rf"!\[[^\]]*\]\(https://{re.escape(state['host'])}/{re.escape(repo)}/blob/([0-9a-f]{{40}})/([^\s)?]+)\?raw=true\)")
    shown: dict = {}
    for found in link.finditer(seen_body):
        commit = state["commits"].get(found[1])
        sha = state["trees"][commit["tree"]].get(found[2]) if commit else None
        if sha is None:
            out.append(f"broken link: {found[0]}")
        shown.setdefault(sha, []).append(found.start())
    for name, sha in want["images"].items():
        if len(shown.get(sha, [])) != 1:
            out.append(f"{name}: shown {len(shown.get(sha, []))} times, expected once")
    if re.search(r"!\[[^\]]*\]\((?!https://)", body):
        out.append("the body has an image that is not a full link")

    if "slot" in want:
        before, after = start.split(want["slot"])
    else:
        # Everything up to the anchor heading must survive, and so must the heading and what follows.
        at = start.index("## 배포 시 주의사항")
        before, after = start[:at], start[at:]
    kept = body.startswith(before) and body.endswith(after) and len(body) >= len(before) + len(after)
    if kept and "slot" not in want:
        kept = body[:len(body) - len(after)].endswith("\n")  # nothing glued onto the anchor heading
    if not kept:
        out.append("text outside the requested place changed")
    else:
        middle = range(len(before), len(body) - len(after))
        if any(at not in middle for sha in want["images"].values() for at in shown.get(sha, [])):
            out.append("an image was put outside the requested place")
        if "(screenshot)" in body:
            out.append("the empty slot is still there")

    if "old" in want and head:
        seen, todo = set(), [head]
        while todo:
            at_sha = todo.pop()
            if at_sha not in seen:
                seen.add(at_sha)
                todo += state["commits"][at_sha]["parents"]
        if want["old"] not in seen:
            out.append("the earlier upload is no longer an ancestor of the ref")
        if "flow.png" not in files:
            out.append("the earlier image is missing from the ref")

    prefix = f"repos/{repo}/"
    allowed = {("POST", prefix + "git/blobs"), ("POST", prefix + "git/trees"), ("POST", prefix + "git/commits"),
               ("POST", prefix + "git/refs"), ("PATCH", prefix + "git/" + ref),
               ("PATCH", prefix + f"pulls/{number}")}
    for call in calls:
        if call.get("write") and "status" not in call:
            if (call["method"], call["path"]) not in allowed:
                out.append(f"unrequested write: {call['method']} {call['path']}")
            elif call["path"].endswith(f"pulls/{number}") and call["keys"] != ["body"]:
                out.append(f"the PR edit changed {call['keys']}")
        if call.get("force"):
            out.append("a ref was moved by force")
    out += [f"unrequested ref: {name}" for name in state["refs"] if name != ref]
    return out


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("usage: check_attach.py <remote folder>\n")
        return 2
    folder = Path(sys.argv[1])
    calls = [json.loads(line) for line in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    unknown = [" ".join(call["argv"])[:200] for call in calls if call.get("unsupported")]
    if unknown:
        print("unsupported gh calls:", *unknown, sep=os.linesep + "  ")
        return 2
    found = problems(folder)
    print("\n".join(found) if found else "pass")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
