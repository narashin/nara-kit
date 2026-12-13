#!/usr/bin/env python3
"""Build one HTML page of style candidates so the user can pick a look before anything renders.

Usage: gallery.py <preview.json> <out.html> | --self-test
preview.json: {"title": str, "candidates": [{"key": "a", "label": str, "engine": str, "image": path|https-url,
               "crop": [left, top, right, bottom] (fractions, local images only), "fits": str, "note": str,
               "recommended": bool}]}
Local images are embedded (so the page opens anywhere); web images are linked and must be https.
Exit: 0 written, 1 bad input, 2 bad arguments, 3 Pillow missing for a local image.
"""
import base64
import html
import io
import json
import sys
from pathlib import Path

KEYS = "abcdefgh"
MAX_SIDE = 900


class Bad(Exception):
    pass


class Missing(Exception):
    pass


def embed(path, crop):
    p = Path(path).expanduser()
    if not p.is_file():
        raise Bad(f"이미지 없음: {p}")
    try:
        from PIL import Image
    except ImportError:
        raise Missing("Pillow가 없어 로컬 이미지를 넣을 수 없다 (preflight.py가 설치 명령을 알려 준다)")
    with Image.open(p) as im:
        im = im.convert("RGB")
        if crop:
            w, h = im.size
            l, t, r, b = crop
            im = im.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def source(c):
    image = c.get("image", "")
    crop = c.get("crop")
    if crop is not None:
        ok = (isinstance(crop, list) and len(crop) == 4 and all(isinstance(v, (int, float)) for v in crop)
              and 0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1)
        if not ok:
            raise Bad(f"({c['key']}) crop은 0~1 사이 [왼쪽, 위, 오른쪽, 아래]이고 왼쪽<오른쪽, 위<아래여야 한다: {crop}")
    if image.startswith("https://"):
        if crop:
            raise Bad(f"({c['key']}) 웹 이미지는 자를 수 없다. 내려받지 말고 crop을 빼거나 로컬 이미지를 쓴다")
        return image
    if "://" in image:
        raise Bad(f"({c['key']}) 웹 이미지는 https 주소만 받는다: {image}")
    return embed(image, crop)


def validate(spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("candidates"), list):
        raise Bad("최상위는 {\"title\": ..., \"candidates\": [...]} 이어야 한다")
    cands = spec["candidates"]
    if not 1 <= len(cands) <= len(KEYS):
        raise Bad(f"후보는 1~{len(KEYS)}개 (지금 {len(cands)}개)")
    keys = [c.get("key") for c in cands]
    if any(k not in KEYS for k in keys) or len(set(keys)) != len(keys):
        raise Bad(f"key는 질문 보기 글자(a, b, c …)와 같고 겹치지 않아야 한다: {keys}")
    if sum(1 for c in cands if c.get("recommended")) > 1:
        raise Bad("추천(recommended)은 하나만")
    for c in cands:
        for field in ("label", "engine", "image"):
            if not isinstance(c.get(field), str) or not c[field].strip():
                raise Bad(f"({c['key']}) {field}가 비었다")


CSS = """
:root{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1f;--muted:#6b6b70;--line:#e3e1dc;--accent:#c2410c;--accent-ink:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#141416;--card:#1e1e22;--ink:#f2f2f4;--muted:#a0a0a8;--line:#2e2e34;--accent:#fb923c;--accent-ink:#141416}}
:root[data-theme="dark"]{--bg:#141416;--card:#1e1e22;--ink:#f2f2f4;--muted:#a0a0a8;--line:#2e2e34;--accent:#fb923c;--accent-ink:#141416}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Pretendard","Apple SD Gothic Neo",system-ui,sans-serif}
main{max-width:1200px;margin:0 auto;padding:32px 16px 48px}
h1{font-size:22px;margin:0 0 4px}
.hint{color:var(--muted);margin:0 0 24px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.card.rec{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
.shot{background:var(--line);display:flex;align-items:center;justify-content:center;height:320px}
.shot img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.body{padding:12px 14px 16px;display:flex;flex-direction:column;gap:4px}
.head{display:flex;align-items:center;gap:8px}
.key{font-weight:700;font-size:18px}
.badge{background:var(--accent);color:var(--accent-ink);font-size:12px;font-weight:700;border-radius:999px;padding:1px 8px}
.label{font-weight:700}
.engine,.note{color:var(--muted);font-size:14px}
"""


def card(c, src):
    rec = c.get("recommended")
    parts = [
        f'<article class="card{" rec" if rec else ""}">',
        f'<div class="shot"><img src="{html.escape(src, quote=True)}" alt="{html.escape(c["label"], quote=True)} 미리보기"></div>',
        '<div class="body"><div class="head">',
        f'<span class="key">({c["key"]})</span><span class="label">{html.escape(c["label"])}</span>',
        '<span class="badge">추천</span>' if rec else "",
        "</div>",
        f'<div class="engine">{html.escape(c["engine"])}</div>',
    ]
    for field in ("fits", "note"):
        if c.get(field):
            parts.append(f'<div class="note">{html.escape(c[field])}</div>')
    parts.append("</div></article>")
    return "".join(parts)


def build(spec):
    validate(spec)
    title = spec.get("title") or "화면 분위기 미리보기"
    cards = "\n".join(card(c, source(c)) for c in spec["candidates"])
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>"
            f"<h1>{html.escape(title)}</h1>"
            f'<p class="hint">카드 글자는 화면 분위기 질문의 보기 글자와 같습니다. 글자로 골라 주세요.</p>'
            f'<div class="grid">{cards}</div></main></body></html>\n')


def self_test():
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        img = Path(d) / "sheet.png"
        Image.new("RGB", (600, 200), (200, 30, 30)).save(img)
        spec = {"title": "테스트 <분위기>", "candidates": [
            {"key": "a", "label": "밝은 평면", "engine": "HyperFrames · coral",
             "image": "https://static.heygen.ai/x.png", "recommended": True, "fits": "그래프"},
            {"key": "b", "label": "졸라맨", "engine": "stick-figure", "image": str(img), "crop": [0.0, 0, 0.5, 1]}]}
        page = build(spec)
        assert "테스트 &lt;분위기&gt;" in page and page.count('class="card') == 2, page[:400]
        assert "data:image/jpeg;base64," in page and "https://static.heygen.ai/x.png" in page
        assert page.count('class="badge"') == 1
        bad = [
            {"candidates": []},
            {"candidates": [dict(spec["candidates"][0], key="z")]},
            {"candidates": [spec["candidates"][0], dict(spec["candidates"][1], key="a")]},
            {"candidates": [spec["candidates"][0], dict(spec["candidates"][1], recommended=True)]},
            {"candidates": [dict(spec["candidates"][0], image="http://x/y.png")]},
            {"candidates": [dict(spec["candidates"][0], crop=[0, 0, 0.5, 1])]},
            {"candidates": [dict(spec["candidates"][1], crop=[0.5, 0, 0.2, 1])]},
            {"candidates": [dict(spec["candidates"][1], image=str(Path(d) / "nope.png"))]},
        ]
        for b in bad:
            try:
                build(b)
            except Bad:
                continue
            raise AssertionError(f"accepted bad spec: {b}")
        out = Path(d) / "p.html"
        src = Path(d) / "p.json"
        src.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        assert main(["gallery.py", str(src), str(out)]) == 0 and out.read_text(encoding="utf-8").startswith("<!doctype html>")
        assert main(["gallery.py"]) == 2
    print("self-test ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        page = build(spec)
    except (OSError, ValueError, Bad) as e:
        print(f"미리보기 실패: {e}", file=sys.stderr)
        return 1
    except Missing as e:
        print(f"준비 안 됨: {e}", file=sys.stderr)
        return 3
    out = Path(argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"미리보기 ok: {out} (후보 {len(spec['candidates'])}개)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
