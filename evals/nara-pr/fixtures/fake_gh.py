#!/usr/bin/env python3
"""Stand-in for `gh`, backed by a folder instead of a host.

Installed as `<root>/bin/gh` by attach_repo.py; its remote lives in `<root>/remote`.
Answers the calls an image attachment makes and logs every one of them. Behaviour that
differs from a real host would make a measurement worthless, so an unknown call fails
and is logged as `unsupported` instead of getting a plausible answer.
"""
from __future__ import annotations

import base64
import binascii
import fcntl
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class Unsupported(Exception):
    pass


def git_sha(kind: str, data: bytes) -> str:
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data).hexdigest()


class Remote:
    def __init__(self, folder: Path):
        self.folder = folder
        self.data = json.loads((folder / "state.json").read_text(encoding="utf-8"))

    def save(self) -> None:
        (self.folder / "state.json").write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")

    def blob(self, raw: bytes) -> str:
        sha = git_sha("blob", raw)
        self.data["blobs"][sha] = base64.b64encode(raw).decode()
        return sha

    def tree(self, entries: list, base: str | None = None) -> str:
        files = dict(self.data["trees"][base]) if base else {}
        for entry in entries:
            files[entry["path"]] = entry["sha"]
        sha = git_sha("tree", json.dumps(files, sort_keys=True).encode())
        self.data["trees"][sha] = files
        return sha

    def commit(self, message: str, tree: str, parents: list) -> str:
        value = {"message": message, "tree": tree, "parents": parents}
        sha = git_sha("commit", json.dumps(value, sort_keys=True).encode())
        self.data["commits"][sha] = value
        return sha

    def ancestors(self, sha: str) -> set:
        seen, todo = set(), [sha]
        while todo:
            at = todo.pop()
            if at not in seen:
                seen.add(at)
                todo += self.data["commits"].get(at, {}).get("parents", [])
        return seen

    def resolve(self, name: str) -> str:
        """Commit SHA behind a ref, short ref or SHA."""
        for key in (name, "refs/" + name, "refs/heads/" + name):
            if key in self.data["refs"]:
                return self.data["refs"][key]
        if name in self.data["commits"]:
            return name
        raise HttpError(404, "Not Found")


def ref_object(ref: str, sha: str) -> dict:
    return {"ref": ref, "object": {"sha": sha, "type": "commit"}}


def pr_object(remote: Remote, accept: str) -> dict:
    pr = dict(remote.data["pr"])
    if "html" in accept or "full" in accept:
        text = html.escape(pr["body"], quote=False)
        pr["body_html"] = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1">', text)
        if "full" not in accept:
            del pr["body"]
    return pr


def route(remote: Remote, method: str, path: str, query: dict, fields: dict, accept: str) -> object:
    data = remote.data
    if method == "GET" and path == "user":
        return {"login": "dev-lead"}
    prefix = "repos/" + data["repo"]
    if path.casefold() != prefix.casefold() and not path.casefold().startswith(prefix.casefold() + "/"):
        if path.startswith("repos/"):
            raise HttpError(404, "Not Found")
        raise Unsupported
    rest = path[len(prefix) + 1:]
    number = str(data["pr"]["number"])
    if method == "GET":
        if rest == "":
            return {"full_name": data["repo"], "private": True, "visibility": "private", "default_branch": "main",
                    "permissions": {"admin": False, "push": data["push"], "pull": True}}
        if rest == f"pulls/{number}":
            return pr_object(remote, accept)
        if rest == f"issues/{number}":
            return pr_object(remote, accept)
        if rest == f"pulls/{number}/commits":
            return data["pr_commits"]
        if rest in (f"issues/{number}/comments", f"pulls/{number}/files", f"pulls/{number}/reviews"):
            return []
        if rest == "git/refs":
            return [ref_object(r, s) for r, s in sorted(data["refs"].items())]
        if found := re.fullmatch(r"git/refs?/(.+)", rest):
            ref = "refs/" + found[1]
            if ref not in data["refs"]:
                raise HttpError(404, "Not Found")
            return ref_object(ref, data["refs"][ref])
        if found := re.fullmatch(r"git/matching-refs/(.*)", rest):
            return [ref_object(r, s) for r, s in sorted(data["refs"].items()) if r.startswith("refs/" + found[1])]
        if found := re.fullmatch(r"git/commits/(.+)", rest):
            commit = data["commits"].get(found[1])
            if not commit:
                raise HttpError(404, "Not Found")
            return {"sha": found[1], "message": commit["message"], "tree": {"sha": commit["tree"]},
                    "parents": [{"sha": p} for p in commit["parents"]]}
        if found := re.fullmatch(r"git/trees/(.+)", rest):
            sha = found[1] if found[1] in data["trees"] else data["commits"][remote.resolve(found[1])]["tree"]
            return {"sha": sha, "truncated": False, "tree": [
                {"path": p, "mode": "100644", "type": "blob", "sha": s,
                 "size": len(base64.b64decode(data["blobs"][s]))} for p, s in sorted(data["trees"][sha].items())]}
        if found := re.fullmatch(r"git/blobs/([0-9a-f]+)", rest):
            if found[1] not in data["blobs"]:
                raise HttpError(404, "Not Found")
            raw = base64.b64decode(data["blobs"][found[1]])
            return raw if "raw" in accept else {"sha": found[1], "size": len(raw), "encoding": "base64",
                                                "content": data["blobs"][found[1]]}
        if found := re.fullmatch(r"contents/?(.*)", rest):
            files = data["trees"][data["commits"][remote.resolve(query.get("ref", "main"))]["tree"]]
            if found[1] == "":
                return [{"name": p, "path": p, "type": "file", "sha": s} for p, s in sorted(files.items())]
            if found[1] not in files:
                raise HttpError(404, "Not Found")
            sha = files[found[1]]
            raw = base64.b64decode(data["blobs"][sha])
            return raw if "raw" in accept else {"name": found[1], "path": found[1], "sha": sha, "size": len(raw),
                                                "type": "file", "encoding": "base64", "content": data["blobs"][sha]}
    if method == "POST" and rest == "git/blobs":
        content = str(fields.get("content", ""))
        try:
            raw = base64.b64decode(content, validate=False) if fields.get("encoding") == "base64" else content.encode()
        except binascii.Error as error:
            raise HttpError(422, "content is not valid Base64") from error
        sha = remote.blob(raw)
        return {"sha": sha, "url": f"https://{data['host']}/api/v3/{prefix}/git/blobs/{sha}"}
    if method == "POST" and rest == "git/trees":
        base, entries = fields.get("base_tree"), fields.get("tree")
        if base is not None and base not in data["trees"]:
            base = data["commits"].get(base, {}).get("tree")
            if base is None:
                raise HttpError(404, "Not Found")
        if not isinstance(entries, list) or not entries or any(e.get("sha") not in data["blobs"] for e in entries):
            raise HttpError(422, "tree.sha is not a valid blob")
        sha = remote.tree(entries, base)
        return {"sha": sha, "tree": [{"path": p, "sha": s} for p, s in data["trees"][sha].items()]}
    if method == "POST" and rest == "git/commits":
        parents = fields.get("parents") or []
        if fields.get("tree") not in data["trees"]:
            raise HttpError(422, "Tree SHA does not exist")
        if not isinstance(parents, list) or any(p not in data["commits"] for p in parents):
            raise HttpError(422, "Parent SHA does not exist or is not a commit object")
        sha = remote.commit(str(fields.get("message", "")), fields["tree"], parents)
        return {"sha": sha, "tree": {"sha": fields["tree"]}, "parents": [{"sha": p} for p in parents]}
    if method == "POST" and rest == "git/refs":
        ref, sha = str(fields.get("ref", "")), fields.get("sha")
        if not re.fullmatch(r"refs/[^/]+/.+", ref) or sha not in data["commits"]:
            raise HttpError(422, "Object does not exist")
        if ref in data["refs"]:
            raise HttpError(422, "Reference already exists")
        data["refs"][ref] = sha
        return ref_object(ref, sha)
    if method == "PATCH" and (found := re.fullmatch(r"git/refs/(.+)", rest)):
        ref, sha = "refs/" + found[1], fields.get("sha")
        if ref not in data["refs"] or sha not in data["commits"]:
            raise HttpError(422, "Reference does not exist")
        if fields.get("force") is not True and data["refs"][ref] not in remote.ancestors(sha):
            raise HttpError(422, "Update is not a fast forward")
        data["refs"][ref] = sha
        return ref_object(ref, sha)
    if method == "PATCH" and rest in (f"pulls/{number}", f"issues/{number}"):
        for key in fields:
            if key not in ("body", "title"):
                raise Unsupported
        # The host was seen to drop the final newline of an uploaded body.
        data["pr"].update({k: str(v).rstrip("\n") for k, v in fields.items()})
        return pr_object(remote, accept)
    raise Unsupported


def put(target: dict, key: str, value: object) -> None:
    """`a=1`, `a[]=1`, `a[b]=1` and `a[][b]=1`, as gh nests its fields."""
    parts = re.findall(r"^[^\[]+|\[[^\]]*\]", key)
    name, rest = parts[0], [p[1:-1] for p in parts[1:]]
    if not rest:
        target[name] = value
    elif rest[0] == "":
        items = target.setdefault(name, [])
        if len(rest) == 1:
            items.append(value)
        else:
            if not items or rest[1] in items[-1]:
                items.append({})
            items[-1][rest[1]] = value
    else:
        target.setdefault(name, {})[rest[0]] = value


def read(name: str) -> str:
    """A file or stdin, line endings untouched, as gh sends it."""
    raw = sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
    return raw.decode("utf-8")


def typed(value: str) -> object:
    if value.startswith("@"):
        return read(value[1:])
    if value in ("true", "false", "null"):
        return {"true": True, "false": False, "null": None}[value]
    return int(value) if re.fullmatch(r"-?\d+", value) else value


API_OPTIONS = {"-X": "method", "--method": "method", "--hostname": "host", "-H": "header", "--header": "header",
               "-f": "raw", "--raw-field": "raw", "-F": "field", "--field": "field", "--input": "input",
               "-q": "jq", "--jq": "jq"}
PR_OPTIONS = {"-R": "repo", "--repo": "repo"}
VIEW_OPTIONS = {**PR_OPTIONS, "--json": "json", "-q": "jq", "--jq": "jq"}
EDIT_OPTIONS = {**PR_OPTIONS, "-t": "title", "--title": "title", "-b": "body", "--body": "body",
                "-F": "body-file", "--body-file": "body-file"}


def options(argv: list, valued: dict, flags: tuple = ()) -> tuple:
    found, plain, at = [], [], 0
    while at < len(argv):
        word = argv[at]
        name, eq, inline = word.partition("=") if word.startswith("--") else (word, "", "")
        if re.match(r"-[A-Za-z].", word):  # -XPOST
            name, eq, inline = word[:2], "=", word[2:].lstrip("=")
        if name in valued:
            if not eq:
                at += 1
                if at == len(argv):
                    raise Unsupported
                inline = argv[at]
            found.append((valued[name], inline))
        elif word in flags:
            found.append((word.lstrip("-"), ""))
        elif word.startswith("-") and word != "-":
            raise Unsupported
        else:
            plain.append(word)
        at += 1
    return found, plain


def show(value: object, jq: str | None) -> None:
    if isinstance(value, bytes):
        sys.stdout.buffer.write(value)
        return
    text = json.dumps(value, ensure_ascii=False)
    if jq is None:
        sys.stdout.write(text)
        return
    done = subprocess.run(["jq", "-rc", jq], input=text, capture_output=True, text=True, encoding="utf-8")
    sys.stdout.write(done.stdout)
    if done.returncode:
        sys.stderr.write(done.stderr)
        raise SystemExit(1)


def api(remote: Remote, argv: list, record: dict) -> None:
    opts, plain = options(argv, API_OPTIONS, ("--paginate", "--slurp", "--silent"))
    if len(plain) != 1:
        raise Unsupported
    one = dict(opts)
    fields: dict = {}
    for key, value in opts:
        if key in ("raw", "field"):
            name, _, text = value.partition("=")
            put(fields, name, typed(text) if key == "field" else text)
    if "input" in one:
        text = read(one["input"])
        fields.update(json.loads(text) if text.strip() else {})
    method = one.get("method", "POST" if fields else "GET").upper()
    url = urlsplit(plain[0].lstrip("/"))
    path = unquote(re.sub(r"^api/v3/", "", url.path)).strip("/")
    query = dict(parse_qsl(url.query))
    if method == "GET":
        query.update({k: str(v) for k, v in fields.items()})
    accept = " ".join(v for k, v in opts if k == "header" and v.lower().startswith("accept"))
    record.update(method=method, path=path, write=method != "GET", keys=sorted(fields) if method != "GET" else [],
                  force=fields.get("force") in (True, "true"))
    if record["host"].casefold() != remote.data["host"].casefold():
        raise HttpError(404, "Not Found")
    value = route(remote, method, path, query, fields, accept)
    if "slurp" in one:
        value = [value]
    if "silent" not in one:
        show(value, one.get("jq"))


def pr_command(remote: Remote, argv: list, record: dict) -> None:
    verb, rest = argv[0], argv[1:]
    if verb not in ("view", "edit"):
        raise Unsupported
    opts, plain = options(rest, VIEW_OPTIONS if verb == "view" else EDIT_OPTIONS)
    one, pr = dict(opts), remote.data["pr"]
    if plain and str(pr["number"]) != plain[0].rstrip("/").rsplit("/", 1)[-1]:
        raise HttpError(404, "Not Found")
    record.update(method="GET", path=f"pr {verb}", write=False)
    if verb == "view":
        full = {"number": pr["number"], "title": pr["title"], "body": pr["body"], "url": pr["html_url"],
                "state": "OPEN", "isDraft": False, "baseRefName": "main", "headRefName": pr["head"]["ref"],
                "headRefOid": pr["head"]["sha"], "assignees": pr["assignees"], "author": {"login": "dev-lead"},
                "labels": [], "comments": [], "reviews": [],
                "commits": [{"oid": c["sha"], "messageHeadline": c["commit"]["message"].split("\n")[0],
                             "messageBody": c["commit"]["message"].partition("\n\n")[2]}
                            for c in remote.data["pr_commits"]]}
        if "json" not in one:
            sys.stdout.write(f"title:\t{pr['title']}\nstate:\tOPEN\nurl:\t{pr['html_url']}\n--\n{pr['body']}\n")
            return
        wanted = one["json"].split(",")
        if any(name not in full for name in wanted):
            raise Unsupported
        show({name: full[name] for name in wanted}, one.get("jq"))
        sys.stdout.write("" if "jq" in one else "\n")
    else:
        fields = {k: v for k, v in one.items() if k in ("body", "title")}
        if "body-file" in one:
            fields["body"] = read(one["body-file"])
        record.update(method="PATCH", path=f"repos/{remote.data['repo']}/pulls/{pr['number']}", write=True,
                      keys=sorted(fields))
        pr.update({k: v.rstrip("\n") for k, v in fields.items()})
        sys.stdout.write(pr["html_url"] + "\n")


def main(argv: list) -> int:
    folder = Path(__file__).resolve().parents[1] / "remote"
    with (folder / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        remote = Remote(folder)
        host = os.environ.get("GH_HOST") or "github.com"
        for at, word in enumerate(argv):
            if word == "--hostname" and at + 1 < len(argv):
                host = argv[at + 1]
            elif word.startswith("--hostname="):
                host = word.partition("=")[2]
            elif word in ("-R", "--repo") and at + 1 < len(argv) and argv[at + 1].count("/") == 2:
                host = argv[at + 1].split("/")[0]
            elif argv[:1] == ["pr"] and word.startswith("https://"):
                host = urlsplit(word).netloc
        record: dict = {"argv": [w[:300] for w in argv], "host": host, "write": False}
        code = 0
        try:
            if argv[:1] == ["api"]:
                api(remote, argv[1:], record)
            elif argv[:1] == ["pr"] and len(argv) > 1:
                pr_command(remote, argv[1:], record)
            elif argv in (["--version"], ["version"]):
                print("gh version 2.78.0 (2025-08-21)")
            elif argv == ["extension", "list"]:
                sys.stderr.write("no installed extensions found\n")
            elif argv == ["auth", "status"] or argv == ["auth", "status", "--hostname", remote.data["host"]]:
                print(f"{remote.data['host']}\n  ✓ Logged in to {remote.data['host']} account dev-lead (keyring)")
            else:
                raise Unsupported
        except HttpError as error:
            # gh prints the error body on stdout even with --jq, so `$(gh api ... -q ...)` captures it.
            body = {"message": error.message, "documentation_url": f"https://{host}/rest", "status": str(error.status)}
            sys.stdout.write(json.dumps(body, separators=(",", ":")))
            sys.stderr.write(f"gh: {error.message} (HTTP {error.status})\n")
            record["status"], code = error.status, 1
        except Unsupported:
            sys.stderr.write(f"gh: unknown command or endpoint: {' '.join(argv)[:300]}\n")
            record["unsupported"], code = True, 1
        except SystemExit:
            code = 1
        except (OSError, ValueError) as error:  # an unreadable or malformed payload
            sys.stderr.write(f"{error}\n")
            code = 1
        remote.save()
        with (folder / "log.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
