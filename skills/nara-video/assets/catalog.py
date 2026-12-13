#!/usr/bin/env python3
"""Collect every style each renderer offers into one browsable page, and put the agent's picks on top.

Usage: catalog.py <out.html> [options] | catalog.py --list [options] | --self-test
  --list             print whole-video looks one per line (key | engine | name | look | good for | status)
                     for the agent to choose from; blocks are left out, they are scene parts
  --picks <f.json>   {"topic": str, "picks": [{"key": str, "reason": str}]}: these cards move to a first
                     section with the reason shown, in the given order
  --shortlist <f>    also write the picks as a gallery.py shortlist (keys a, b, c ...) for the question
  --query <english>  HyperFrames block search for the topic's key scenes; matches go to their own section
  --json <f>         also write the page spec
  --engines a,b,...  hyperframes, hyperframes-blocks, explainroo, motionmaxxing, stick-figure, stickman, past
  --past <dir>       another folder of finished videos to sample, besides ~/Movies/nara-video (repeatable)
  --offline          no network: skips web previews, the HyperFrames block list and GitHub files
Images come only from each engine's own published previews, its installed files, or the user's past
results under ~/Movies/nara-video (one frame per video, cached). Styles named after a creator or brand
are never listed. Exit: 0 written, 1 failed, 2 bad arguments, 3 Pillow or ffmpeg missing.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gallery  # noqa: E402

CACHE = Path(os.path.expanduser("~/.cache/nara-video/previews"))
PAST_ROOT = Path(os.path.expanduser("~/Movies/nara-video"))
UA = {"User-Agent": "nara-video-catalog"}
ENGINES = ("hyperframes", "hyperframes-blocks", "explainroo", "motionmaxxing", "stick-figure", "stickman", "past")

HF_CLI = ["npx", "--yes", "hyperframes@0.10.40", "catalog", "--json"]
HF_RAW = "https://raw.githubusercontent.com/heygen-com/hyperframes/v0.10.40/skills/hyperframes"
HF_SKILL_DIRS = ("~/.agents/skills/hyperframes", "~/.claude/skills/hyperframes")
HF_BOILERPLATE = ("video-first companion", "the unit is the frame", "composition + frame scale", "composition, frame scale",
                  "motion out of scope", "motion is out of scope")
HF_ENV = {"DO_NOT_TRACK": "1", "HYPERFRAMES_NO_TELEMETRY": "1"}
HF_TEMPLATES = ("biennale-yellow", "blockframe", "blue-professional", "bold-poster", "broadside", "capsule",
                "cartesian", "cobalt-grid", "code-editorial", "coral", "creative-mode", "daisy-days",
                "editorial-forest")
HF_IMG = "https://static.heygen.ai/hyperframes-oss/docs/images"

ANIM_REPO, ANIM_SHA = "artemnovitckii/claude-animation-skills", "53f914f"
ANIM_HOMES = ("~/.cache/nara-video/claude-animation-skills",)
# Panel order inside the repo's own overview images, left to right.
ANIM_PANELS = {"docs/skills.jpg": ("zach-d-films", "stick-figure", "minimalistic-graphics", "map-route", "breakdown", "graph"),
               "docs/five-styles.jpg": ("low-poly", "minecraft", "zach-3d-films", "kurzgesagt", "dan-koe")}
ANIM_EXCLUDED = {"zach-d-films", "zach-3d-films", "kurzgesagt", "dan-koe", "minecraft"}
ANIM_LABELS = {
    "stick-figure": ("만화풍 졸라맨", "방·소품과 효과음, 말에 맞춰 튀어나오는 자막"),
    "minimalistic-graphics": ("검은 바탕 미니멀 그래픽", "문장 하나짜리 템플릿, 내레이션 없음"),
    "map-route": ("지도 위 경로", "문장 하나짜리 템플릿, 내레이션 없음"),
    "breakdown": ("부품 분해도", "문장 하나짜리 템플릿, 내레이션 없음"),
    "graph": ("숫자 그래프", "문장 하나짜리 템플릿, 내레이션 없음"),
    "low-poly": ("로우폴리 3D", "3D 블록 세계"),
}

STICKMAN_REPO, STICKMAN_SHA = "kaomei/stickman-video-director", "c39778a"
STICKMAN_DIRS = ("~/.agents/skills/directing-stickman-videos", "~/.claude/skills/directing-stickman-videos")
STICKMAN_SKILL = "skills/directing-stickman-videos"
STICKMAN_EXCLUDED = {"A8"}  # named after a studio
STICKMAN_ROW = re.compile(r"^\|\s*([AB]\d)\s*\|([^|]+)\|[^|]+\|([^|]+)\|[^|]+\|([^|]+)\|")

EXPLAINROO_THEMES = (
    ("midnight", "어두운 배경에 빛나는 색, 줌 전환", "개발자·기술 설명"),
    ("studio", "밝은 배경에 흰 카드", "밝고 차분한 사내 공유"),
    ("clean", "평평한 카드와 옅은 그림자", "제품·서비스 소개"),
    ("paper", "따뜻한 종이에 마커 그림", "손그림 느낌, 생활·요리"),
    ("editorial", "잡지 같은 세리프 제목과 가는 선", "강의, 읽을거리"),
    ("chalk", "초록 칠판에 분필", "강의"),
    ("blueprint", "파란 설계도에 흰 선", "구조·설계 설명"),
)
SHORTLIST_SIZE = 4  # question options; the rest stay on the catalog page
PAST_SKIP_DIRS = {"work", "proj", "voice", "render", "out", "tmp", "film", "bt", "frames", "audio", "node_modules"}


def fetch(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def cached_download(url):
    dest = CACHE / "downloads" / (hashlib.sha1(url.encode()).hexdigest()[:16] + Path(url).suffix)
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(fetch(url))
    return dest


def cached_text(url):
    return cached_download(url).read_text(encoding="utf-8")


def published(urls, max_age=7 * 86400):
    """Which preview URLs exist; most HyperFrames blocks have none. Cached a week so a rebuild costs nothing."""
    store = CACHE / "published.json"
    try:
        known = json.loads(store.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    now = time.time()
    todo = [u for u in urls if now - known.get(u, {}).get("at", 0) > max_age]

    def head(u):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers=UA), timeout=15) as r:
                return u, r.status == 200
        except OSError:
            return u, False

    with ThreadPoolExecutor(24) as pool:
        for u, ok in pool.map(head, todo):
            known[u] = {"ok": ok, "at": now}
    if todo:
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(known), encoding="utf-8")
    return {u for u in urls if known.get(u, {}).get("ok")}


def github_files(repo, sha, prefix):
    data = json.loads(fetch(f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"))
    return sorted(t["path"] for t in data.get("tree", []) if t.get("path", "").startswith(prefix + "/"))


def first_dir(dirs):
    return next((Path(os.path.expanduser(d)) for d in dirs if Path(os.path.expanduser(d)).is_dir()), None)


def section(title, cards, note=""):
    return {"title": title, "note": note, "candidates": cards}


def frame_description(text):
    """The look sentences of a FRAME.md front-matter description, without the boilerplate every preset shares."""
    m = re.search(r"^description:\s*>?\s*\n((?:[ \t]+.*\n?)+)", text, re.M)
    if not m:
        return ""
    flat = " ".join(line.strip() for line in m.group(1).splitlines())
    flat = re.sub(r"Atoms (are|stay) identical and sacred\s*[—-]\s*", "", flat)
    keep = [x.strip() for x in re.split(r"(?<=\.)\s+", flat)
            if x.strip() and not x.strip().lower().startswith(HF_BOILERPLATE)]
    out = " ".join(keep)
    return out[:260] + ("…" if len(out) > 260 else "")


def hyperframes_templates(offline):
    home = first_dir(HF_SKILL_DIRS)
    cards = []
    for n in HF_TEMPLATES:
        rel = f"assets/frame-presets/{n}/FRAME.md"
        try:
            if home and (home / rel).is_file():
                desc = frame_description((home / rel).read_text(encoding="utf-8"))
            else:
                desc = "" if offline else frame_description(cached_text(f"{HF_RAW}/{rel}"))
        except (OSError, ValueError):
            desc = ""
        cards.append({"key": f"hf-{n}", "label": n.replace("-", " ").title(), "engine": "HyperFrames 디자인 템플릿",
                      "image": "" if offline else f"{HF_IMG}/design-templates/{n}.png", "note": desc,
                      "status": "엔진은 확인함(0.10.40), 이 템플릿은 확인 안 함", "install": "HyperFrames",
                      "link": f"https://hyperframes.studio/design/{n}"})
    return section("HyperFrames 디자인 템플릿", cards, "영상 전체의 색·글꼴·구도를 정하는 틀. 확인한 버전 0.10.40")


def hyperframes_blocks(offline):
    if offline:
        return section("HyperFrames 블록", [], "오프라인이라 목록을 읽지 않았다")
    try:
        proc = subprocess.run(HF_CLI, capture_output=True, text=True, timeout=300, env={**os.environ, **HF_ENV})
        items = json.loads(proc.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError) as e:
        return section("HyperFrames 블록", [], f"카탈로그를 읽지 못했다: {e}")
    cards = []
    for it in items if isinstance(items, list) else []:
        kind = it.get("type")
        name = it.get("name", "")
        if kind not in ("block", "component") or not re.match(r"^[a-z0-9-]+$", name):
            continue
        desc = (it.get("description") or "").strip()
        cards.append({"key": f"hf{kind[0]}-{name}", "label": it.get("title") or name,
                      "engine": f"HyperFrames {'블록' if kind == 'block' else '컴포넌트'}",
                      "image": f"{HF_IMG}/catalog/{kind}s/{name}.png",
                      "link": f"https://hyperframes.heygen.com/catalog/{kind}s/{name}",
                      "tags": it.get("tags", []), "note": desc[:180] + ("…" if len(desc) > 180 else "")})
    have = published([c["image"] for c in cards])
    for c in cards:
        if c["image"] not in have:
            c["image"] = ""
    cards.sort(key=lambda c: not c["image"])
    return section("HyperFrames 블록", cards,
                   "장면 하나에 넣는 부품(전환, 그래프, 자막 꾸밈, 3D). 공개 이미지가 없는 것은 원본 링크에서 움직임을 본다")


def anim_styles(offline):
    home = first_dir(ANIM_HOMES)
    if not home:
        linked = Path(os.path.expanduser("~/.claude/skills/stick-figure"))
        home = linked.resolve().parents[1] if linked.is_dir() else None
    cards = []
    for rel, names in ANIM_PANELS.items():
        image = ""
        if home and (home / rel).is_file():
            image = str(home / rel)
        elif not offline:
            try:
                image = str(cached_download(f"https://raw.githubusercontent.com/{ANIM_REPO}/{ANIM_SHA}/{rel}"))
            except OSError:
                image = ""
        for i, name in enumerate(names):
            if name in ANIM_EXCLUDED:
                continue
            label, note = ANIM_LABELS.get(name, (name, ""))
            card = {"key": f"cas-{name}", "label": label, "engine": f"claude-animation-skills · {name}", "note": note,
                    "status": "확인함" if name == "stick-figure" else "확인 안 함", "install": "claude-animation-skills",
                    "link": f"https://github.com/{ANIM_REPO}/tree/{ANIM_SHA}/skills/{name}"}
            if image:
                card.update(image=image, crop=[round(i / len(names), 4), 0, round((i + 1) / len(names), 4), 1])
            cards.append(card)
    return section("claude-animation-skills", cards, "특정 창작자·브랜드 이름을 단 스타일 5개는 목록에서 뺐다")


def stickman_styles(offline):
    home = first_dir(STICKMAN_DIRS)
    try:
        if home and (home / "references/style-selection.md").is_file():
            text = (home / "references/style-selection.md").read_text(encoding="utf-8")
        else:
            text = "" if offline else cached_text(
                f"https://raw.githubusercontent.com/{STICKMAN_REPO}/{STICKMAN_SHA}/{STICKMAN_SKILL}/references/style-selection.md")
    except (OSError, ValueError):
        text = ""
    cards = []
    for line in text.splitlines():
        m = STICKMAN_ROW.match(line)
        if not m or m.group(1) in STICKMAN_EXCLUDED:
            continue
        sid, name, look, good = (g.strip() for g in m.groups())
        model = sid.startswith("A")
        thumb = f"assets/style-previews/{sid.lower()}.jpg"
        image = str(home / thumb) if home and (home / thumb).is_file() else (
            "" if offline else f"https://raw.githubusercontent.com/{STICKMAN_REPO}/{STICKMAN_SHA}/{STICKMAN_SKILL}/{thumb}")
        status = ("외부 영상 생성 모델(Google Flow 권장)이 그린다. nara-video로 확인 안 함" if model
                  else "확인함(c39778a)" if sid == "B1" else "확인 안 함")
        cards.append({"key": f"sm-{sid.lower()}", "label": f"{sid} {name}",
                      "engine": f"Stickman · {'영상 모델' if model else '코드'} 엔진", "image": image,
                      "note": look, "fits": good, "status": status, "install": "Stickman",
                      "link": f"https://github.com/{STICKMAN_REPO}/blob/main/README.en.md#style-gallery"})
    note = "캐릭터 영상. B는 코드로 그리고, A는 외부 영상 생성 모델이 그린다" + ("" if cards else " (스타일 목록을 읽지 못했다)")
    return section("Stickman Video Director", cards, note)


def video_frame(video):
    st = video.stat()
    out = CACHE / "past" / (hashlib.sha1(f"{video}:{st.st_mtime_ns}".encode()).hexdigest()[:16] + ".jpg")
    if out.is_file():
        return out
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True)
    try:
        at = float(probe.stdout.strip()) * 0.35
    except ValueError:
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1",
                    "-vf", "scale=480:-2", str(out)], capture_output=True)
    return out if out.is_file() else None


def theme_of(video):
    for d in (video.parent, video.parent.parent):
        s = d / "script.json"
        if s.is_file():
            try:
                data = json.loads(s.read_text(encoding="utf-8"))
                look = data.get("look") if isinstance(data, dict) else None
                return look.get("theme") or "" if isinstance(look, dict) else ""
            except (ValueError, OSError):
                return ""
    return ""


def past_videos(root=PAST_ROOT):
    if not root.is_dir():
        return []
    found = []
    for p in sorted(root.glob("*/*.mp4")) + sorted(root.glob("*/*/*.mp4")):
        if PAST_SKIP_DIRS & set(p.relative_to(root).parts[:-1]):
            continue
        found.append(p)
    return found


def past_section(roots=(PAST_ROOT,)):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return section("내가 만든 영상", [], "ffmpeg가 없어 장면을 뽑지 못했다"), {}
    cards, by_theme = [], {}
    found = [(root, v) for root in roots for v in past_videos(root)]
    for i, (root, v) in enumerate(found):
        frame = video_frame(v)
        if not frame:
            continue
        rel = v.relative_to(root)
        theme = theme_of(v)
        card = {"key": "past-" + hashlib.sha1(str(v).encode()).hexdigest()[:6], "label": rel.parts[0],
                "engine": " / ".join(rel.parts[1:]), "image": str(frame),
                "note": f"Explainroo 테마 {theme}" if theme else "", "status": "내가 만든 결과", "install": ""}
        cards.append(card)
        if theme:
            by_theme[theme] = str(frame)
    return section("내가 만든 영상", cards, f"{', '.join(map(str, roots))} 아래 결과에서 한 장면씩 뽑았다"), by_theme


def explainroo_section(by_theme):
    cards = []
    for name, look, fits in EXPLAINROO_THEMES:
        card = {"key": f"er-{name}", "label": look, "engine": f"Explainroo 테마 {name}", "fits": fits,
                "status": "확인함, 추가 설치 없음", "install": ""}
        if name in by_theme:
            card.update(image=by_theme[name], note="내가 만든 영상에서 뽑은 장면")
        cards.append(card)
    return section("Explainroo 테마", cards, "추가 설치 없는 기본 엔진. 공개 미리보기가 없어 이전 결과가 있는 테마만 그림이 나온다")


def motionmaxxing_section():
    card = {"key": "mm-direction", "label": "절제된 브랜드 연출", "engine": "motionmaxxing",
            "note": "고정 스타일 목록 없이 영상마다 세계와 연출을 새로 정한다. 그림은 '내가 만든 영상'에서 본다",
            "fits": "차분한 브랜드·제품 소개. 정보가 많은 설명 영상에는 움직임이 모자랐다",
            "status": "확인함(8c8ec0f)", "install": "motionmaxxing",
            "link": "https://github.com/Tejashmakwana/motionmaxxing"}
    return section("motionmaxxing", [card], "확인한 버전 commit 8c8ec0f")


def collect(engines, offline, past_roots=(PAST_ROOT,)):
    sections = []
    by_theme = {}
    past = None
    if "past" in engines or "explainroo" in engines:
        past, by_theme = past_section(past_roots)
    if "hyperframes" in engines:
        sections.append(hyperframes_templates(offline))
    if "hyperframes-blocks" in engines:
        sections.append(hyperframes_blocks(offline))
    if "explainroo" in engines:
        sections.append(explainroo_section(by_theme))
    if "motionmaxxing" in engines:
        sections.append(motionmaxxing_section())
    if "stick-figure" in engines:
        sections.append(anim_styles(offline))
    if "stickman" in engines:
        sections.append(stickman_styles(offline))
    if "past" in engines and past:
        sections.append(past)
    return [s for s in sections if s["candidates"]], [f"{s['title']}: {s['note']}" for s in sections if not s["candidates"]]


def query_section(query, sections):
    """HyperFrames' own block search; matching cards leave the full block list so no key repeats."""
    try:
        proc = subprocess.run(HF_CLI + ["--query", query], capture_output=True, text=True, timeout=300,
                              env={**os.environ, **HF_ENV})
        names = [f"hf{r['type'][0]}-{r['name']}" for r in json.loads(proc.stdout).get("results", [])
                 if r.get("type") in ("block", "component")]
    except (subprocess.TimeoutExpired, ValueError, OSError, AttributeError, KeyError) as e:
        return section(f"블록 검색: {query}", [], f"검색하지 못했다: {e}")
    picked = take(sections, names)
    return section(f"블록 검색: {query}", picked, "HyperFrames 카탈로그 검색 결과. 장면마다 넣을 부품 후보")


def take(sections, keys):
    """Remove the cards with these keys from their sections and return them in the given order."""
    found = {}
    for sec in sections:
        keep = []
        for c in sec["candidates"]:
            if c["key"] in keys and c["key"] not in found:
                found[c["key"]] = c
            else:
                keep.append(c)
        sec["candidates"] = keep
    return [found[k] for k in keys if k in found]


def apply_picks(picks, sections):
    if not isinstance(picks, dict) or not isinstance(picks.get("picks"), list) or not picks["picks"]:
        raise gallery.Bad('picks 파일은 {"topic": ..., "picks": [{"key": ..., "reason": ...}]} 이어야 한다')
    keys = [x.get("key") for x in picks["picks"] if isinstance(x, dict)]
    reasons = {x.get("key"): x.get("reason", "") for x in picks["picks"] if isinstance(x, dict)}
    known = {c["key"] for sec in sections for c in sec["candidates"]}
    unknown = [k for k in keys if k not in known]
    if unknown:
        raise gallery.Bad(f"카탈로그에 없는 key: {unknown} (--list로 확인)")
    cards = take(sections, keys)
    for i, c in enumerate(cards):
        c["fits"] = f"{i + 1}순위 · {reasons[c['key']]}" if reasons[c["key"]] else f"{i + 1}순위"
        c["recommended"] = i == 0
    topic = picks.get("topic") or "이 영상"
    return section(f"「{topic}」에 추천", cards, "에이전트가 주제와 대본을 보고 고른 순서. 이유는 카드에 있다"), cards


def shortlist(topic, cards):
    out = []
    for key, c in zip(gallery.SHORTLIST_KEYS, cards[:SHORTLIST_SIZE]):
        item = {k: v for k, v in c.items() if k in ("label", "engine", "image", "crop", "note", "link")}
        out.append({**item, "key": key, "fits": c.get("fits", ""), "recommended": key == "a"})
    return {"title": f"{topic} · 화면 분위기", "candidates": out}


def list_lines(sections):
    rows = []
    for sec in sections:
        if sec["title"] == "HyperFrames 블록":
            continue
        for c in sec["candidates"]:
            rows.append(" | ".join([c["key"], c["engine"], c["label"], c.get("note", ""), c.get("fits", ""),
                                    c.get("status", "")]))
    return rows


def self_test():
    import tempfile
    from PIL import Image
    t = hyperframes_templates(offline=True)
    assert len(t["candidates"]) == 13 and t["candidates"][0]["image"] == ""
    sample = ("---\ndescription: >\n  Video-first companion to Coral's design.md. The unit is the frame (1920x1080).\n"
              "  Three surfaces, hard edges. Bebas Neue caps.\nunit: x\n")
    assert frame_description(sample) == "Three surfaces, hard edges. Bebas Neue caps.", frame_description(sample)
    with tempfile.TemporaryDirectory() as d:
        global ANIM_HOMES, CACHE, STICKMAN_DIRS
        saved = ANIM_HOMES, CACHE, STICKMAN_DIRS
        sm = Path(d) / "stickman"
        ANIM_HOMES, CACHE, STICKMAN_DIRS = (d,), Path(d) / "cache", (str(sm),)
        try:
            (Path(d) / "docs").mkdir()
            for rel in ANIM_PANELS:
                Image.new("RGB", (600, 200), (10, 120, 60)).save(Path(d) / rel)
            keys = [c["key"] for c in anim_styles(offline=True)["candidates"]]
            assert "cas-stick-figure" in keys and not any(k[4:] in ANIM_EXCLUDED for k in keys), keys
            (sm / "references").mkdir(parents=True)
            (sm / "references/style-selection.md").write_text(
                "| ID | English | zh | Short | zh | Good for | zh |\n| --- | --- | --- | --- | --- | --- | --- |\n"
                "| A8 | Studio X | x | Painted. | x | Journeys | x |\n"
                "| A1 | Classic | x | Bold lines. | x | Science | x |\n"
                "| B1 | Minimal Line Art | x | Ink on white. | x | Explainers | x |\n", encoding="utf-8")
            smc = stickman_styles(offline=True)["candidates"]
            assert [c["key"] for c in smc] == ["sm-a1", "sm-b1"], smc
            assert "영상 생성 모델" in smc[0]["status"] and smc[1]["status"].startswith("확인함") and smc[1]["fits"] == "Explainers"
            root = Path(d) / "movies"
            (root / "261201-demo" / "work").mkdir(parents=True)
            (root / "261201-demo" / "script.json").write_text('{"look": {"theme": "paper"}}', encoding="utf-8")
            for target in (root / "261201-demo" / "demo.mp4", root / "261201-demo" / "work" / "render.mp4"):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=320x180:d=1", str(target)],
                               check=True)
            past, by_theme = past_section((root,))
            assert [c["label"] for c in past["candidates"]] == ["261201-demo"], past
            assert "paper" in by_theme and Path(by_theme["paper"]).is_file()
            er = explainroo_section(by_theme)
            assert next(c for c in er["candidates"] if c["key"] == "er-paper").get("image")
            sections = [t, anim_styles(offline=True), er, past, stickman_styles(offline=True)]
            total = sum(len(x["candidates"]) for x in sections)
            assert len(list_lines(sections)) == total and all(r.count(" | ") == 5 for r in list_lines(sections))
            top, cards = apply_picks({"topic": "블루투스", "picks": [{"key": "er-paper", "reason": "손그림"},
                                                                    {"key": "sm-b1", "reason": "선 그림"}]}, sections)
            assert [c["key"] for c in cards] == ["er-paper", "sm-b1"] and cards[0]["recommended"]
            assert sum(len(x["candidates"]) for x in sections) == total - 2, "picked cards must leave their sections"
            page = gallery.build({"title": "t", "sections": [top] + sections})
            assert page.count('class="card') == total and "1순위 · 손그림" in page
            sl = shortlist("블루투스", cards)
            assert [c["key"] for c in sl["candidates"]] == ["a", "b"] and gallery.build(sl)
            try:
                apply_picks({"picks": [{"key": "nope"}]}, sections)
                raise AssertionError("unknown pick accepted")
            except gallery.Bad:
                pass
        finally:
            ANIM_HOMES, CACHE, STICKMAN_DIRS = saved
    assert main(["catalog.py"]) == 2 and main(["catalog.py", "x.html", "--engines", "nope"]) == 2
    print("self-test ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    args, opts = [], {}
    rest = argv[1:]
    valued = ("--json", "--engines", "--past", "--picks", "--shortlist", "--query")
    while rest:
        a = rest.pop(0)
        if a in valued:
            if not rest:
                print(__doc__, file=sys.stderr)
                return 2
            value = rest.pop(0)
            if a == "--past":
                opts.setdefault(a, []).append(Path(os.path.expanduser(value)))
            else:
                opts[a] = value
        elif a in ("--offline", "--list"):
            opts[a] = True
        else:
            args.append(a)
    engines = tuple(opts.get("--engines", ",".join(ENGINES)).split(","))
    listing = bool(opts.get("--list"))
    if (len(args) != (0 if listing else 1)) or any(e not in ENGINES for e in engines):
        print(__doc__, file=sys.stderr)
        return 2
    if listing:
        engines = tuple(e for e in engines if e != "hyperframes-blocks")
    sections, empty = collect(engines, bool(opts.get("--offline")), (PAST_ROOT, *opts.get("--past", [])))
    if listing:
        print("\n".join(list_lines(sections)))
        return 0 if sections else 1
    if not sections:
        print("카탈로그 실패: 보여 줄 스타일이 없다\n" + "\n".join(empty), file=sys.stderr)
        return 1
    front = []
    try:
        if "--picks" in opts:
            picks = json.loads(Path(opts["--picks"]).read_text(encoding="utf-8"))
            top, cards = apply_picks(picks, sections)
            front.append(top)
            if "--shortlist" in opts:
                gallery.write(shortlist(picks.get("topic") or "이 영상", cards), opts["--shortlist"])
        if "--query" in opts and not opts.get("--offline"):
            front.append(query_section(opts["--query"], sections))
        spec = {"title": "영상 스타일 전체 보기", "sections": [x for x in front + sections if x["candidates"]]}
        if "--json" in opts:
            Path(opts["--json"]).write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        n = gallery.write(spec, args[0])
    except (OSError, ValueError, gallery.Bad) as e:
        print(f"카탈로그 실패: {e}", file=sys.stderr)
        return 1
    except gallery.Missing as e:
        print(f"준비 안 됨: {e}", file=sys.stderr)
        return 3
    print(f"카탈로그 ok: {args[0]} (스타일 {n}개, 묶음 {len(spec['sections'])}개)")
    if "--shortlist" in opts and "--picks" in opts:
        print(f"추천 후보: {opts['--shortlist']}")
    for line in empty + [f"{x['title']}: {x['note']}" for x in front if not x["candidates"]]:
        print(f"빈 묶음: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
