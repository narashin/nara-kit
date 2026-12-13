#!/usr/bin/env python3
"""Build one HTML page of style cards so the user can pick a look before anything renders.

Usage: gallery.py <spec.json> <out.html> | --self-test
spec.json, shortlist (the screen-mood question):
  {"title": str, "candidates": [card, ...]}            keys a..h, the question's option letters
spec.json, full catalog (catalog.py writes it):
  {"title": str, "sections": [{"title": str, "note": str, "candidates": [card, ...]}]}
card: {"key": str, "label": str, "engine": str, "image": path | https-url (optional), "crop": [l, t, r, b]
       (fractions, local images only), "link": https-url, "tags": [str], "fits": str, "note": str,
       "status": str, "recommended": bool}
Local images are embedded so the page opens anywhere; web images are linked and must be https.
A catalog page gets a search box and section filters, and lazy-loads web images.
Exit: 0 written, 1 bad input, 2 bad arguments, 3 Pillow missing for a local image.
"""
import base64
import html
import io
import json
import re
import sys
from pathlib import Path

SHORTLIST_KEYS = "abcdefgh"
CATALOG_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
MAX_CARDS = 800
GIF_EMBED_LIMIT = 1_500_000


class Bad(Exception):
    pass


class Missing(Exception):
    pass


def embed(path, crop, side):
    p = Path(path).expanduser()
    if not p.is_file():
        raise Bad(f"이미지 없음: {p}")
    if p.suffix.lower() == ".gif" and not crop and p.stat().st_size <= GIF_EMBED_LIMIT:
        return "data:image/gif;base64," + base64.b64encode(p.read_bytes()).decode()
    try:
        from PIL import Image
    except ImportError:
        raise Missing("Pillow가 없어 로컬 이미지를 넣을 수 없다 (preflight.py가 설치 명령을 알려 준다)")
    with Image.open(p) as im:
        im = im.convert("RGB")  # a large GIF keeps only its first frame
        if crop:
            w, h = im.size
            l, t, r, b = crop
            im = im.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
        im.thumbnail((side, side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def source(c, side):
    image = c.get("image") or ""
    crop = c.get("crop")
    if crop is not None:
        ok = (isinstance(crop, list) and len(crop) == 4 and all(isinstance(v, (int, float)) for v in crop)
              and 0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1)
        if not ok:
            raise Bad(f"({c['key']}) crop은 0~1 사이 [왼쪽, 위, 오른쪽, 아래]이고 왼쪽<오른쪽, 위<아래여야 한다: {crop}")
    if not image:
        if crop:
            raise Bad(f"({c['key']}) 이미지 없이 crop만 있다")
        return ""
    if image.startswith("https://"):
        if crop:
            raise Bad(f"({c['key']}) 웹 이미지는 자를 수 없다. 내려받아 로컬 경로로 주거나 crop을 뺀다")
        return image
    if "://" in image:
        raise Bad(f"({c['key']}) 웹 이미지는 https 주소만 받는다: {image}")
    return embed(image, crop, side)


def sections_of(spec):
    if not isinstance(spec, dict):
        raise Bad("최상위는 JSON 객체여야 한다")
    if isinstance(spec.get("candidates"), list):
        return [{"title": "", "candidates": spec["candidates"]}], False
    if isinstance(spec.get("sections"), list) and spec["sections"]:
        if not all(isinstance(s, dict) and isinstance(s.get("candidates"), list) for s in spec["sections"]):
            raise Bad("sections의 항목마다 candidates 목록이 있어야 한다")
        return spec["sections"], True
    raise Bad("최상위에 candidates(추천 후보) 또는 sections(전체 카탈로그)가 있어야 한다")


def validate(spec):
    sections, catalog = sections_of(spec)
    cards = [c for s in sections for c in s["candidates"]]
    if not all(isinstance(c, dict) for c in cards):
        raise Bad("후보는 JSON 객체여야 한다")
    limit = MAX_CARDS if catalog else len(SHORTLIST_KEYS)
    if not 1 <= len(cards) <= limit:
        raise Bad(f"후보는 1~{limit}개 (지금 {len(cards)}개)")
    keys = [c.get("key") for c in cards]
    if catalog:
        if any(not isinstance(k, str) or not CATALOG_KEY.match(k) for k in keys):
            raise Bad("카탈로그 key는 소문자·숫자·하이픈이다 (예: hf-coral)")
    elif any(k not in SHORTLIST_KEYS for k in keys):
        raise Bad(f"추천 후보 key는 질문 보기 글자(a, b, c …)다: {keys}")
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise Bad(f"key가 겹친다: {dup}")
    if sum(1 for c in cards if c.get("recommended")) > 1:
        raise Bad("추천(recommended)은 하나만")
    for c in cards:
        for field in ("label", "engine"):
            if not isinstance(c.get(field), str) or not c[field].strip():
                raise Bad(f"({c['key']}) {field}가 비었다")
        if c.get("link") and not str(c["link"]).startswith("https://"):
            raise Bad(f"({c['key']}) link는 https 주소만 받는다")
    return sections, catalog


CSS = """
:root{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1f;--muted:#6b6b70;--line:#e3e1dc;--accent:#c2410c;--accent-ink:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#141416;--card:#1e1e22;--ink:#f2f2f4;--muted:#a0a0a8;--line:#2e2e34;--accent:#fb923c;--accent-ink:#141416}}
:root[data-theme="dark"]{--bg:#141416;--card:#1e1e22;--ink:#f2f2f4;--muted:#a0a0a8;--line:#2e2e34;--accent:#fb923c;--accent-ink:#141416}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Pretendard","Apple SD Gothic Neo",system-ui,sans-serif}
main{max-width:1280px;margin:0 auto;padding:32px 16px 48px}
h1{font-size:22px;margin:0 0 4px}
h2{font-size:18px;margin:32px 0 2px}
.hint,.snote{color:var(--muted);margin:0 0 16px}
.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 8px;position:sticky;top:0;background:var(--bg);padding:8px 0;z-index:1}
.tools input{flex:1 1 220px;min-width:0;font:inherit;padding:8px 12px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink)}
.chip{font:inherit;font-size:14px;padding:4px 10px;border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--ink);cursor:pointer}
.chip[aria-pressed="true"]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.count{color:var(--muted);font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(var(--min,260px),1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.card.rec{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
.shot{background:var(--line);display:flex;align-items:center;justify-content:center;height:var(--shot,320px);color:var(--muted);font-size:14px;text-align:center;padding:0 12px}
.shot img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.body{padding:12px 14px 16px;display:flex;flex-direction:column;gap:4px}
.head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.key{font-weight:700;font-size:16px;font-family:ui-monospace,Menlo,monospace}
.badge{background:var(--accent);color:var(--accent-ink);font-size:12px;font-weight:700;border-radius:999px;padding:1px 8px}
.label{font-weight:700}
.engine,.note,.tags{color:var(--muted);font-size:14px}
.note{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
a{color:var(--accent)}
[hidden]{display:none!important}
"""

JS = """
const q=document.getElementById('q'),chips=[...document.querySelectorAll('.chip')],count=document.getElementById('count');
let on=new Set();
function apply(){const t=q.value.trim().toLowerCase();let n=0;
document.querySelectorAll('section[data-sec]').forEach(s=>{let m=0;const show=!on.size||on.has(s.dataset.sec);
s.querySelectorAll('.card').forEach(c=>{const ok=show&&(!t||c.dataset.s.includes(t));c.hidden=!ok;if(ok)m++;});
s.hidden=!m;n+=m;});count.textContent=n+'개';}
q.addEventListener('input',apply);
chips.forEach(b=>b.addEventListener('click',()=>{const k=b.dataset.sec;on.has(k)?on.delete(k):on.add(k);b.setAttribute('aria-pressed',on.has(k));apply();}));
document.querySelectorAll('.shot img').forEach(i=>i.addEventListener('error',()=>{const s=i.parentElement;s.textContent='공개 미리보기 이미지 없음';}));
apply();
"""


def card(c, src, catalog, lazy):
    rec = c.get("recommended")
    key = c["key"] if catalog else f'({c["key"]})'
    search = " ".join([c["key"], c["label"], c["engine"], c.get("fits", ""), c.get("note", "")] + list(c.get("tags", []))).lower()
    if src:
        lazy_attr = ' loading="lazy"' if lazy and src.startswith("https://") else ""
        shot = f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(c["label"], quote=True)} 미리보기"{lazy_attr}>'
    else:
        shot = "미리보기 이미지 없음"
    parts = [
        f'<article class="card{" rec" if rec else ""}" data-s="{html.escape(search, quote=True)}">',
        f'<div class="shot">{shot}</div>',
        '<div class="body"><div class="head">',
        f'<span class="key">{html.escape(key)}</span><span class="label">{html.escape(c["label"])}</span>',
        '<span class="badge">추천</span>' if rec else "",
        "</div>",
        f'<div class="engine">{html.escape(c["engine"])}</div>',
    ]
    for field in ("fits", "note"):
        if c.get(field):
            parts.append(f'<div class="note">{html.escape(c[field])}</div>')
    if c.get("status"):
        parts.append(f'<div class="tags">{html.escape(c["status"])}</div>')
    if c.get("tags"):
        parts.append(f'<div class="tags">{html.escape(" · ".join(c["tags"][:6]))}</div>')
    if c.get("link"):
        parts.append(f'<a href="{html.escape(c["link"], quote=True)}" target="_blank" rel="noopener">원본에서 보기</a>')
    parts.append("</div></article>")
    return "".join(parts)


def build(spec):
    sections, catalog = validate(spec)
    side = 480 if catalog else 900
    total = sum(len(s["candidates"]) for s in sections)
    title = spec.get("title") or ("스타일 전체 보기" if catalog else "화면 분위기 미리보기")
    body = []
    for i, s in enumerate(sections):
        cards = "\n".join(card(c, source(c, side), catalog, catalog) for c in s["candidates"])
        head = ""
        if s.get("title"):
            head = f'<h2>{html.escape(s["title"])} <span class="count">{len(s["candidates"])}개</span></h2>'
        if s.get("note"):
            head += f'<p class="snote">{html.escape(s["note"])}</p>'
        body.append(f'<section data-sec="{i}">{head}<div class="grid">{cards}</div></section>')
    if catalog:
        hint = "카드의 이름(예: hf-coral)으로 골라 주세요. 검색은 이름, 설명, 태그에서 찾습니다."
        chips = "".join(f'<button class="chip" type="button" data-sec="{i}" aria-pressed="false">'
                        f'{html.escape(s.get("title") or str(i + 1))}</button>' for i, s in enumerate(sections))
        tools = (f'<div class="tools"><input id="q" type="search" placeholder="검색 (예: chart, 손그림, 3d)" '
                 f'aria-label="스타일 검색">{chips}<span class="count" id="count">{total}개</span></div>')
        style = ":root{--min:220px;--shot:200px}"
        script = f"<script>{JS}</script>"
    else:
        hint = "카드 글자는 화면 분위기 질문의 보기 글자와 같습니다. 글자로 골라 주세요."
        tools = style = script = ""
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{CSS}{style}</style></head><body><main>"
            f'<h1>{html.escape(title)}</h1><p class="hint">{hint}</p>{tools}{"".join(body)}'
            f"</main>{script}</body></html>\n")


def self_test():
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        img = Path(d) / "sheet.png"
        Image.new("RGB", (600, 200), (200, 30, 30)).save(img)
        gif = Path(d) / "a.gif"
        Image.new("RGB", (40, 40), (0, 90, 200)).save(gif)
        a = {"key": "a", "label": "밝은 평면", "engine": "HyperFrames · coral",
             "image": "https://static.heygen.ai/x.png", "recommended": True, "fits": "그래프"}
        b = {"key": "b", "label": "졸라맨", "engine": "stick-figure", "image": str(img), "crop": [0.0, 0, 0.5, 1]}
        page = build({"title": "테스트 <분위기>", "candidates": [a, b]})
        assert "테스트 &lt;분위기&gt;" in page and page.count('class="card') == 2, page[:400]
        assert "data:image/jpeg;base64," in page and "https://static.heygen.ai/x.png" in page
        assert page.count('class="badge"') == 1 and 'id="q"' not in page and 'loading="lazy"' not in page
        cat = {"title": "전체", "sections": [
            {"title": "HyperFrames", "candidates": [dict(a, key="hf-coral", tags=["chart"], link="https://x.y/z")]},
            {"title": "Stickman", "note": "설치본", "candidates": [
                {"key": "sm-b1", "label": "B1", "engine": "Stickman", "image": str(gif)},
                {"key": "sm-b2", "label": "B2", "engine": "Stickman"}]}]}
        page = build(cat)
        assert 'id="q"' in page and page.count('class="chip"') == 2 and 'loading="lazy"' in page, page[:600]
        assert "data:image/gif;base64," in page and "미리보기 이미지 없음" in page and "원본에서 보기" in page
        bad = [
            {"candidates": []},
            {"candidates": [dict(a, key="z")]},
            {"candidates": [a, dict(b, key="a")]},
            {"candidates": [a, dict(b, recommended=True)]},
            {"candidates": [dict(a, image="http://x/y.png")]},
            {"candidates": [dict(a, crop=[0, 0, 0.5, 1])]},
            {"candidates": [dict(b, crop=[0.5, 0, 0.2, 1])]},
            {"candidates": [dict(b, image=str(Path(d) / "nope.png"))]},
            {"sections": [{"candidates": [dict(a, key="HF Coral")]}]},
            {"sections": [{"candidates": [dict(a, key="x")]}, {"candidates": [dict(b, key="x")]}]},
            {"sections": [{"candidates": [dict(a, key="x", link="http://a")]}]},
            {"sections": []},
        ]
        for spec in bad:
            try:
                build(spec)
            except Bad:
                continue
            raise AssertionError(f"accepted bad spec: {spec}")
        out = Path(d) / "p.html"
        src = Path(d) / "p.json"
        src.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
        assert main(["gallery.py", str(src), str(out)]) == 0 and out.read_text(encoding="utf-8").startswith("<!doctype html>")
        assert main(["gallery.py"]) == 2
    print("self-test ok")


def write(spec, out):
    page = build(spec)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    sections, _ = sections_of(spec)
    return sum(len(s["candidates"]) for s in sections)


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        n = write(json.loads(Path(argv[1]).read_text(encoding="utf-8")), argv[2])
    except (OSError, ValueError, Bad) as e:
        print(f"미리보기 실패: {e}", file=sys.stderr)
        return 1
    except Missing as e:
        print(f"준비 안 됨: {e}", file=sys.stderr)
        return 3
    print(f"미리보기 ok: {argv[2]} (카드 {n}개)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
