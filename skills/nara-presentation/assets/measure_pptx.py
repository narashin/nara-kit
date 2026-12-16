#!/usr/bin/env python3
"""Measure how editable a .pptx is: a proxy for what stays editable after a Google Slides import.

Usage: measure_pptx.py <deck.pptx> [--expected expected.json] [--json out.json]
expected.json ({"slide_count", "fonts", "slides": [{"n", "kind", "must": [...]}]}) is written by build.mjs from the deck spec.
       measure_pptx.py --self-test
Stdlib only. Reads ppt/presentation.xml, slide parts in presentation order, their rels and the first theme.
The numbers are the result; there is no pass/fail. Exit: 0 measured, 2 bad arguments or unreadable file.
"""
import json
import posixpath
import re
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}
P, A, R, REL, MC = ("{%s}" % NS[k] for k in ("p", "a", "r", "rel", "mc"))
HANGUL = re.compile(r"[ᄀ-ᇿ㄰-㆏가-힣]")
# Arrows, bullets and light punctuation a builder may legitimately draw as a shape or restyle.
DROP = re.compile(r"[\s→➜➔▶►▸·•ㆍ∙\-–—:;,()\[\]\"'“”‘’]")


def norm(s):
    return DROP.sub("", unicodedata.normalize("NFC", s or ""))


def rels(z, part):
    path = posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")
    if path not in z.namelist():
        return {}
    out = {}
    for r in ET.fromstring(z.read(path)).iter(REL + "Relationship"):
        target = r.get("Target", "")
        if r.get("TargetMode") != "External":
            target = posixpath.normpath(posixpath.join(posixpath.dirname(part), target)).lstrip("/")
        out[r.get("Id")] = target
    return out


def box(xf, t):
    if xf is None:
        return None
    off, ext = xf.find(A + "off"), xf.find(A + "ext")
    if off is None or ext is None:
        return None
    sx, sy, tx, ty = t
    return (int(off.get("x", 0)) * sx + tx, int(off.get("y", 0)) * sy + ty,
            int(ext.get("cx", 0)) * sx, int(ext.get("cy", 0)) * sy)


def group_t(xf, t):
    """Compose a group's child-space mapping onto the parent transform (rotation ignored)."""
    if xf is None:
        return t
    off, ext, cho, che = (xf.find(A + k) for k in ("off", "ext", "chOff", "chExt"))
    if off is None or ext is None or cho is None or che is None:
        return t
    kx = int(ext.get("cx", 0)) / (int(che.get("cx", 0)) or 1)
    ky = int(ext.get("cy", 0)) / (int(che.get("cy", 0)) or 1)
    sx, sy, tx, ty = t
    return (sx * kx, sy * ky,
            tx + sx * (int(off.get("x", 0)) - int(cho.get("x", 0)) * kx),
            ty + sy * (int(off.get("y", 0)) - int(cho.get("y", 0)) * ky))


def text_of(el):
    return "".join(t.text or "" for t in el.iter(A + "t"))


def walk(parent, t, items, depth=0):
    for el in list(parent):
        tag = el.tag
        if tag == MC + "AlternateContent":
            ch = el.find(MC + "Choice")
            if ch is None:
                ch = el.find(MC + "Fallback")
            if ch is not None:
                walk(ch, t, items, depth)
        elif tag == P + "grpSp":
            items.append({"kind": "group", "box": box(el.find(P + "grpSpPr/" + A + "xfrm"), t), "depth": depth})
            walk(el, group_t(el.find(P + "grpSpPr/" + A + "xfrm"), t), items, depth + 1)
        elif tag == P + "sp":
            text = text_of(el)
            items.append({"kind": "text" if text.strip() else "shape", "el": el, "text": text, "depth": depth,
                          "box": box(el.find(P + "spPr/" + A + "xfrm"), t),
                          "ph": el.find(P + "nvSpPr/" + P + "nvPr/" + P + "ph") is not None,
                          "cust": el.find(P + "spPr/" + A + "custGeom") is not None})
        elif tag == P + "cxnSp":
            items.append({"kind": "shape", "el": el, "text": "", "depth": depth, "cust": False, "ph": False,
                          "box": box(el.find(P + "spPr/" + A + "xfrm"), t)})
        elif tag == P + "pic":
            blip = el.find(P + "blipFill/" + A + "blip")
            items.append({"kind": "pic", "el": el, "depth": depth, "box": box(el.find(P + "spPr/" + A + "xfrm"), t),
                          "rid": blip.get(R + "embed") if blip is not None else None})
        elif tag == P + "graphicFrame":
            gd = el.find(A + "graphic/" + A + "graphicData")
            uri = gd.get("uri", "") if gd is not None else ""
            kind = ("table" if uri.endswith("/table") else "chart" if uri.endswith("/chart")
                    else "smartart" if "diagram" in uri else "frame-other")
            items.append({"kind": kind, "el": el, "text": text_of(el), "depth": depth, "box": box(el.find(P + "xfrm"), t),
                          "rows": len(el.findall(".//" + A + "tr")), "cols": len(el.findall(".//" + A + "gridCol"))})


def area_frac(b, w, h):
    if not b:
        return 0.0
    x0, y0, x1, y1 = max(b[0], 0), max(b[1], 0), min(b[0] + b[2], w), min(b[1] + b[3], h)
    return max(0, x1 - x0) * max(0, y1 - y0) / float(w * h)


def overlap(a, b):
    x = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    y = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    small = min(a[2] * a[3], b[2] * b[3])
    return (x * y / small) if x > 0 and y > 0 and small > 0 else 0.0


def theme_fonts(z):
    names = sorted(n for n in z.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n))
    if not names:
        return {}
    root = ET.fromstring(z.read(names[0]))
    out = {}
    for key in ("majorFont", "minorFont"):
        f = root.find(".//" + A + key)
        if f is None:
            continue
        hang = [x.get("typeface") for x in f.findall(A + "font") if x.get("script") == "Hang"]
        out[key] = {"latin": (f.find(A + "latin").get("typeface") if f.find(A + "latin") is not None else ""),
                    "ea": (f.find(A + "ea").get("typeface") if f.find(A + "ea") is not None else ""),
                    "hang": hang[0] if hang else ""}
    return out


def measure_slide(z, part, w, h, n):
    root = ET.fromstring(z.read(part))
    tree = root.find(P + "cSld/" + P + "spTree")
    items = []
    if tree is not None:
        walk(tree, (1.0, 1.0, 0.0, 0.0), items)
    rel = rels(z, part)
    count = {k: sum(1 for i in items if i["kind"] == k) for k in
             ("text", "shape", "pic", "table", "chart", "smartart", "frame-other", "group")}
    pics = [i for i in items if i["kind"] == "pic"]
    pic_fracs = [area_frac(i["box"], w, h) for i in pics]
    bg = root.find(P + "cSld/" + P + "bg")
    bg_image = bg is not None and bg.find(".//" + A + "blip") is not None
    faces, sizes, hangul_runs, hangul_no_ea, runs_no_sz = {}, [], 0, 0, 0
    for r in root.iter(A + "r"):
        txt = r.find(A + "t")
        txt = txt.text if txt is not None and txt.text else ""
        if not txt.strip():
            continue
        rpr = r.find(A + "rPr")
        if rpr is not None and rpr.get("sz"):
            sizes.append(int(rpr.get("sz")) / 100.0)
        else:
            runs_no_sz += 1
        ea = rpr.find(A + "ea") if rpr is not None else None
        if HANGUL.search(txt):
            hangul_runs += 1
            if ea is None or not ea.get("typeface"):
                hangul_no_ea += 1
    for tag in ("latin", "ea", "cs"):
        for f in root.iter(A + tag):
            name = f.get("typeface", "")
            if name:
                faces[tag + ":" + name] = faces.get(tag + ":" + name, 0) + 1
    texty = [i for i in items if i["kind"] in ("text", "table") and i["box"]]
    overlaps = sum(1 for a in range(len(texty)) for b in range(a + 1, len(texty))
                   if overlap(texty[a]["box"], texty[b]["box"]) > 0.2)
    off = sum(1 for i in items if i["kind"] != "group" and i.get("box") and
              (i["box"][0] < -0.02 * w or i["box"][1] < -0.02 * h or
               i["box"][0] + i["box"][2] > 1.02 * w or i["box"][1] + i["box"][3] > 1.02 * h))
    all_text = "".join(i.get("text", "") for i in items)
    text_items = [i for i in items if i["kind"] == "text"]
    return {
        "n": n, "part": part, "count": count, "bg_image": bg_image,
        "pic_area_max": round(max(pic_fracs), 3) if pic_fracs else 0.0,
        "pic_area_sum": round(sum(pic_fracs), 3),
        "pic_ext": sorted({posixpath.splitext(rel.get(i["rid"], ""))[1].lower() for i in pics if i.get("rid")}),
        "svg_blips": len(re.findall(rb"svgBlip", z.read(part))),
        "custgeom": sum(1 for i in items if i.get("cust")),
        "custgeom_no_text": sum(1 for i in items if i.get("cust") and i["kind"] == "shape"),
        "placeholders": sum(1 for i in items if i.get("ph")),
        "text_chars": len(re.sub(r"\s", "", all_text)),
        "chars_per_text_shape": round(sum(len(re.sub(r"\s", "", i["text"])) for i in text_items) / len(text_items), 1) if text_items else 0,
        "faces": faces, "min_pt": min(sizes) if sizes else None, "runs_no_sz": runs_no_sz,
        "hangul_runs": hangul_runs, "hangul_runs_no_ea": hangul_no_ea,
        "norm_autofit": len(list(root.iter(A + "normAutofit"))), "sp_autofit": len(list(root.iter(A + "spAutoFit"))),
        "timing": root.find(P + "timing") is not None, "transition": b"<p:transition" in z.read(part),
        "off_slide": off, "text_box_overlaps": overlaps, "_text": all_text,
    }


def measure(path, expected=None):
    z = zipfile.ZipFile(path)
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    sz = pres.find(P + "sldSz")
    w, h = int(sz.get("cx")), int(sz.get("cy"))
    prel = rels(z, "ppt/presentation.xml")
    parts = [prel[s.get(R + "id")] for s in pres.iter(P + "sldId")]
    slides = [measure_slide(z, part, w, h, k + 1) for k, part in enumerate(parts)]
    tot = {k: sum(s["count"][k] for s in slides) for k in slides[0]["count"]} if slides else {}
    editable = tot.get("text", 0) + tot.get("shape", 0) + tot.get("table", 0)
    locked = tot.get("pic", 0) + tot.get("chart", 0) + tot.get("smartart", 0) + tot.get("frame-other", 0) + sum(s["bg_image"] for s in slides)
    faces = {}
    for s in slides:
        for k, v in s["faces"].items():
            faces[k] = faces.get(k, 0) + v
    out = {
        "file": str(path), "slide_size_emu": [w, h], "slides": len(slides), "totals": tot,
        "editable_objects": editable, "locked_objects": locked,
        "editable_object_ratio": round(editable / float(editable + locked), 3) if editable + locked else None,
        "slides_with_big_picture": [s["n"] for s in slides if s["pic_area_max"] >= 0.5 or s["bg_image"]],
        "custgeom_no_text": sum(s["custgeom_no_text"] for s in slides),
        "faces": faces, "theme_fonts": theme_fonts(z),
        "hangul_runs": sum(s["hangul_runs"] for s in slides), "hangul_runs_no_ea": sum(s["hangul_runs_no_ea"] for s in slides),
        "min_pt": min([s["min_pt"] for s in slides if s["min_pt"]], default=None),
        "norm_autofit": sum(s["norm_autofit"] for s in slides), "sp_autofit": sum(s["sp_autofit"] for s in slides),
        "animated_slides": [s["n"] for s in slides if s["timing"] or s["transition"]],
        "off_slide": sum(s["off_slide"] for s in slides), "text_box_overlaps": sum(s["text_box_overlaps"] for s in slides),
        "media": sorted(posixpath.basename(n) for n in z.namelist() if n.startswith("ppt/media/")),
        "chart_parts": sum(1 for n in z.namelist() if re.match(r"ppt/charts/chart\d+\.xml$", n)),
        "per_slide": slides,
    }
    if expected:
        allowed = set(expected.get("fonts", []))
        out["faces_not_allowed"] = sorted(k for k in faces if k.split(":", 1)[1] not in allowed and not k.split(":", 1)[1].startswith("+"))
        norms = [norm(s["_text"]) for s in slides]
        found = total = 0
        misses = []
        for spec in expected["slides"]:
            here = norms[spec["n"] - 1] if spec["n"] <= len(norms) else ""
            miss = []
            for tok in spec["must"]:
                total += 1
                if norm(tok) in here:
                    found += 1
                else:
                    elsewhere = [k + 1 for k, t in enumerate(norms) if norm(tok) in t]
                    miss.append(tok + (" (다른 장에 있음: %s)" % elsewhere if elsewhere else ""))
            if miss:
                misses.append({"n": spec["n"], "kind": spec["kind"], "missing": miss})
            if spec["n"] <= len(slides):
                slides[spec["n"] - 1]["tokens"] = [len(spec["must"]) - len(miss), len(spec["must"])]
        out["text_coverage"] = round(found / float(total), 3)
        out["tokens_found"], out["tokens_total"], out["missing"] = found, total, misses
        out["slide_count_ok"] = len(slides) == expected.get("slide_count", len(slides))
    for s in slides:
        s.pop("_text", None)
    return out


def report(m):
    lines = ["# %s" % m["file"],
             "슬라이드 %d장 · 크기 %.2f×%.2f in" % (m["slides"], m["slide_size_emu"][0] / 914400.0, m["slide_size_emu"][1] / 914400.0)]
    if "text_coverage" in m:
        lines.append("브리프 문구가 편집 가능한 글자로 들어간 비율: %d/%d = %.1f%%" % (m["tokens_found"], m["tokens_total"], m["text_coverage"] * 100))
    lines.append("객체: 글상자·글 든 도형 %(text)d · 글 없는 도형 %(shape)d · 표 %(table)d · 그림 %(pic)d · 네이티브 차트 %(chart)d · SmartArt %(smartart)d · 기타 틀 %(frame-other)d · 그룹 %(group)d" % m["totals"])
    lines.append("편집 가능 객체 비율(글·도형·표 / 전체): %s · 큰 그림(절반 이상)이나 배경 그림이 있는 장: %s" % (m["editable_object_ratio"], m["slides_with_big_picture"] or "없음"))
    lines.append("폰트 지정: %s" % (", ".join("%s×%d" % kv for kv in sorted(m["faces"].items())) or "없음(테마 상속)"))
    lines.append("테마 폰트: %s" % json.dumps(m["theme_fonts"], ensure_ascii=False))
    lines.append("한글 run %d개 중 ea 폰트 지정 없는 것 %d개 · 가장 작은 글자 %s pt · 자동 맞춤 normAutofit %d / spAutoFit %d" % (
        m["hangul_runs"], m["hangul_runs_no_ea"], m["min_pt"], m["norm_autofit"], m["sp_autofit"]))
    lines.append("슬라이드 밖으로 나간 객체 %d · 글 든 상자끼리 겹침(눈으로 확인 필요) %d · 글 없는 자유 도형(custGeom) %d · 애니메이션·전환 있는 장 %s" % (
        m["off_slide"], m["text_box_overlaps"], m["custgeom_no_text"], m["animated_slides"] or "없음"))
    if m.get("faces_not_allowed"):
        lines.append("허용 밖 폰트: %s" % ", ".join(m["faces_not_allowed"]))
    lines.append("")
    lines.append("| 장 | 문구 | 글 | 도형 | 표 | 그림 | 차트 | 그림 면적 최대 | 글상자당 글자 | 겹침 | 밖 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for s in m["per_slide"]:
        c = s["count"]
        tok = "%d/%d" % tuple(s["tokens"]) if "tokens" in s else "-"
        lines.append("| %d | %s | %d | %d | %d | %d | %d | %.0f%%%s | %s | %d | %d |" % (
            s["n"], tok, c["text"], c["shape"], c["table"], c["pic"], c["chart"], s["pic_area_max"] * 100,
            " +배경" if s["bg_image"] else "", s["chars_per_text_shape"], s["text_box_overlaps"], s["off_slide"]))
    for miss in m.get("missing", []):
        lines.append("- %d장(%s) 빠진 문구: %s" % (miss["n"], miss["kind"], " / ".join(miss["missing"])))
    return "\n".join(lines)


def self_test():
    ns = 'xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"' % (NS["p"], NS["a"], NS["r"])
    xf = '<a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
    slide = ('<p:sld %s><p:cSld><p:spTree>'
             '<p:sp><p:nvSpPr><p:cNvPr id="2" name="t"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>%s</p:spPr>'
             '<p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:p><a:r><a:rPr sz="1800"><a:latin typeface="Noto Sans KR"/><a:ea typeface="Noto Sans KR"/></a:rPr><a:t>안녕 </a:t></a:r>'
             '<a:r><a:rPr sz="900"><a:latin typeface="Arial"/></a:rPr><a:t>42분</a:t></a:r></a:p></p:txBody></p:sp>'
             '<p:sp><p:nvSpPr><p:cNvPr id="3" name="r"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>%s<a:custGeom/></p:spPr></p:sp>'
             '<p:pic><p:nvPicPr><p:cNvPr id="4" name="i"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="rId1"/></p:blipFill><p:spPr>%s</p:spPr></p:pic>'
             '<p:graphicFrame><p:xfrm><a:off x="0" y="0"/><a:ext cx="100" cy="100"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
             '<a:tbl><a:tblGrid><a:gridCol w="1"/><a:gridCol w="1"/></a:tblGrid><a:tr h="1"><a:tc><a:txBody><a:bodyPr/><a:p><a:r><a:t>셀 값</a:t></a:r></a:p></a:txBody></a:tc></a:tr></a:tbl></a:graphicData></a:graphic></p:graphicFrame>'
             '<p:graphicFrame><p:xfrm><a:off x="0" y="0"/><a:ext cx="100" cy="100"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"/></a:graphic></p:graphicFrame>'
             '<p:grpSp><p:nvGrpSpPr><p:cNvPr id="9" name="g"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="1000" y="1000"/><a:ext cx="2000" cy="2000"/><a:chOff x="0" y="0"/><a:chExt cx="1000" cy="1000"/></a:xfrm></p:grpSpPr>'
             '<p:sp><p:nvSpPr><p:cNvPr id="10" name="gt"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>%s</p:spPr><p:txBody><a:bodyPr/><a:p><a:r><a:t>그룹 → 글자</a:t></a:r></a:p></p:txBody></p:sp></p:grpSp>'
             '</p:spTree></p:cSld></p:sld>') % (ns, xf % (0, 0, 5000, 5000), xf % (0, 0, 10, 10), xf % (0, 0, 9000, 9000), xf % (500, 500, 500, 500))
    pres = '<p:presentation %s><p:sldIdLst><p:sldId id="256" r:id="rId7"/></p:sldIdLst><p:sldSz cx="10000" cy="10000"/></p:presentation>' % ns
    rel = '<Relationships xmlns="%s"><Relationship Id="%s" Type="x" Target="%s"/></Relationships>'
    tmp = Path(tempfile.mkdtemp(prefix="measure-pptx-")) / "t.pptx"
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr("ppt/presentation.xml", pres)
        z.writestr("ppt/_rels/presentation.xml.rels", rel % (NS["rel"], "rId7", "slides/slide9.xml"))
        z.writestr("ppt/slides/slide9.xml", slide)
        z.writestr("ppt/slides/_rels/slide9.xml.rels", rel % (NS["rel"], "rId1", "../media/image1.png"))
        z.writestr("ppt/media/image1.png", b"x")
    exp = {"slide_count": 1, "fonts": ["Noto Sans KR"],
           "slides": [{"n": 1, "kind": "t", "must": ["안녕 42분", "셀 값", "그룹 글자", "없는 문구"]}]}
    m = measure(tmp, exp)
    s = m["per_slide"][0]
    assert m["slides"] == 1 and s["part"] == "ppt/slides/slide9.xml", m
    assert s["count"] == {"text": 2, "shape": 1, "pic": 1, "table": 1, "chart": 1, "smartart": 0, "frame-other": 0, "group": 1}, s["count"]
    assert m["tokens_found"] == 3 and m["missing"][0]["missing"] == ["없는 문구"], m["missing"]
    assert abs(s["pic_area_max"] - 0.81) < 1e-6 and m["slides_with_big_picture"] == [1], s
    assert m["editable_objects"] == 4 and m["locked_objects"] == 2, (m["editable_objects"], m["locked_objects"])
    assert m["faces_not_allowed"] == ["latin:Arial"] and m["min_pt"] == 9.0, (m["faces_not_allowed"], m["min_pt"])
    assert m["hangul_runs"] == 4 and m["hangul_runs_no_ea"] == 3, (m["hangul_runs"], m["hangul_runs_no_ea"])
    assert s["custgeom_no_text"] == 1 and m["norm_autofit"] == 1 and s["pic_ext"] == [".png"], s
    # the grouped text box maps to (1000+500*2, ...) with size 1000: it sits inside the first text box, so one overlap
    assert s["text_box_overlaps"] >= 1, s["text_box_overlaps"]
    report(m)
    print("self-test ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    args = argv[1:]
    if not args or args[0].startswith("--"):
        print(__doc__, file=sys.stderr)
        return 2
    expected = out_json = None
    if "--expected" in args:
        expected = json.loads(Path(args[args.index("--expected") + 1]).read_text(encoding="utf-8"))
    if "--json" in args:
        out_json = args[args.index("--json") + 1]
    try:
        m = measure(args[0], expected)
    except (OSError, KeyError, zipfile.BadZipFile, ET.ParseError) as e:
        print("❌ 실패: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 2
    if out_json:
        Path(out_json).write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(report(m))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
