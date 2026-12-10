#!/usr/bin/env python3
"""Assemble frames or a rendered video, a pre-timed narration WAV and captions into MP4 (and GIF).

Usage: assemble.py <manifest.json> <out-dir> [--name NAME] | --self-test
Exit: 0 ok, 1 check failed (input, timing, layout), 2 bad arguments, 3 missing prerequisite.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

DISCLOSURE = "이 음성은 AI로 합성되었습니다."
FONT_CANDIDATES = [
    "~/Library/Fonts/Pretendard-SemiBold.otf",
    "~/Library/Fonts/Pretendard-Regular.otf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


class CheckError(Exception):
    pass


class Missing(Exception):
    pass


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
               "-of", "json", str(path)])
    data = json.loads(out)
    info = {"duration": float(data["format"]["duration"]), "audio": False}
    for s in data["streams"]:
        if s["codec_type"] == "video" and "width" not in info:
            num, den = s["r_frame_rate"].split("/")
            info.update(width=s["width"], height=s["height"], fps=float(num) / float(den))
        elif s["codec_type"] == "audio":
            info["audio"] = True
    return info


def load_font(manifest_font, size):
    try:
        from PIL import ImageFont
    except ImportError:
        raise Missing("Pillow가 없습니다. 설치: python3 -m pip install --user pillow")
    paths = [manifest_font, os.environ.get("NARA_VIDEO_FONT")] + FONT_CANDIDATES
    for p in filter(None, paths):
        p = os.path.expanduser(p)
        if not os.path.isfile(p):
            continue
        for index in range(12 if p.endswith(".ttc") else 1):
            try:
                font = ImageFont.truetype(p, size, index=index)
            except OSError:
                break
            # prefer a medium-to-bold face inside a collection; any face with Hangul is acceptable
            if font.getbbox("가")[2] > 0 and (index == 0 or "Bold" in font.getname()[1] or "Medium" in font.getname()[1]):
                return font, p, index
    raise Missing("한글 글꼴을 찾지 못했습니다. manifest의 \"font\" 또는 환경 변수 NARA_VIDEO_FONT에 .otf/.ttf/.ttc 경로를 주세요.")


def wrap(text, font, max_width):
    lines, line = [], ""
    for word in text.split(" "):
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= max_width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    lines.append(line)
    if len(lines) > 2 or any(font.getlength(l) > max_width for l in lines):
        raise CheckError(f"자막이 화면 폭 안에서 두 줄을 넘습니다. 나누거나 줄이세요: {text}")
    return "\n".join(lines)


def caption_png(path, text, font, width, height):
    from PIL import Image, ImageDraw
    pad = font.size // 2
    probe_img = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = probe_img.multiline_textbbox((0, 0), text, font=font, align="center", spacing=pad // 2)
    w, h = math.ceil(r - l) + 2 * pad, math.ceil(b - t) + 2 * pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=pad, fill=(0, 0, 0, 150))
    d.multiline_text((pad - l, pad - t), text, font=font, fill=(255, 255, 255, 255), align="center", spacing=pad // 2)
    img.save(path)
    x, y = (width - w) // 2, int(height * 0.92) - h
    return (x, y, x + w, y + h)


def disclosure_png(path, font):
    from PIL import Image, ImageDraw
    l, t, r, b = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), DISCLOSURE, font=font, stroke_width=1)
    img = Image.new("RGBA", (math.ceil(r - l), math.ceil(b - t)), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((-l, -t), DISCLOSURE, font=font, fill=(235, 235, 235, 255),
                             stroke_width=1, stroke_fill=(40, 40, 40, 255))
    img.save(path)
    return img.size


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def place_disclosure(size, margin, width, height, caption_rects):
    w, h = size
    corners = {"top-right": (width - w - margin, margin), "top-left": (margin, margin),
               "bottom-right": (width - w - margin, height - h - margin), "bottom-left": (margin, height - h - margin)}
    for name, (x, y) in corners.items():
        rect = (x, y, x + w, y + h)
        if x >= 0 and not any(overlaps(rect, c) for c in caption_rects):
            return name, rect
    raise CheckError("합성 음성 고지를 자막과 겹치지 않는 모서리에 둘 수 없습니다.")


def check_captions(captions, duration, fps):
    frame = 1.0 / fps
    prev_end = 0.0
    for i, c in enumerate(captions, 1):
        if not (0 <= c["start"] < c["end"]):
            raise CheckError(f"자막 {i}: 시작이 끝보다 앞서야 합니다 ({c['start']}~{c['end']})")
        if c["start"] < prev_end - 1e-6:
            raise CheckError(f"자막 {i}: 앞 자막과 시간이 겹칩니다")
        if c["end"] > duration + frame:
            raise CheckError(f"자막 {i}: 영상 길이 {duration:.3f}초를 넘습니다 (끝 {c['end']:.3f}초)")
        prev_end = c["end"]


def wav_seconds(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def srt_time(sec):
    ms = int(round(sec * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def sentence_table(captions):
    rows = []
    for i, c in enumerate(captions):
        gap = round(captions[i + 1]["start"] - c["end"], 3) if i + 1 < len(captions) else None
        rows.append({"n": i + 1, "start": round(c["start"], 3), "end": round(c["end"], 3),
                     "gap_to_next": gap, "text": c["text"]})
    return rows


def build(manifest_path, out_dir, name=None):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise Missing("ffmpeg/ffprobe가 없습니다. 설치: brew install ffmpeg")
    m = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    base = Path(manifest_path).parent
    resolve = lambda p: (base / os.path.expanduser(p)).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = name or m.get("name") or "video"
    mp4 = out_dir / f"{name}.mp4"
    if mp4.exists():
        raise CheckError(f"이미 있는 결과를 덮어쓰지 않습니다: {mp4}")
    captions = m.get("captions", [])
    narration = m.get("narration")
    fps = float(m.get("fps", 30))
    stage = Path(tempfile.mkdtemp(prefix="nara-video-"))
    try:
        inputs, chain = [], []
        if m.get("mode") == "frames":
            frames = m["frames"]
            if not frames:
                raise CheckError("frames가 비어 있습니다")
            from PIL import Image
            for f in frames:
                if not resolve(f["path"]).is_file() or float(f["seconds"]) <= 0:
                    raise CheckError(f"프레임 입력이 잘못됐습니다: {f}")
            width, height = m.get("size") or Image.open(resolve(frames[0]["path"])).size
            width, height = width // 2 * 2, height // 2 * 2
            duration = sum(math.ceil(float(f["seconds"]) * fps) / fps for f in frames)
            for i, f in enumerate(frames):
                inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{math.ceil(float(f['seconds']) * fps) / fps:.6f}",
                           "-i", str(resolve(f["path"]))]
                chain.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                             f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1,fps={fps}[f{i}]")
            chain.append("".join(f"[f{i}]" for i in range(len(frames))) + f"concat=n={len(frames)}:v=1:a=0[base]")
            source_audio = False
            if narration and narration.get("embedded"):
                raise CheckError("narration.embedded는 video 모드에서만 씁니다")
        elif m.get("mode") == "video":
            src = resolve(m["video"])
            if not src.is_file():
                raise CheckError(f"영상 입력이 없습니다: {src}")
            info = probe(src)
            width, height, duration, fps = info["width"] // 2 * 2, info["height"] // 2 * 2, info["duration"], info["fps"]
            inputs += ["-i", str(src)]
            chain.append(f"[0:v]crop={width}:{height}:0:0,setsar=1[base]")
            embedded = bool(narration and narration.get("embedded"))
            if embedded and not info["audio"]:
                raise CheckError("narration.embedded인데 영상에 소리가 없습니다")
            source_audio = info["audio"] and (embedded or (bool(m.get("keep_audio")) and not narration))
        else:
            raise CheckError('mode는 "frames" 또는 "video"여야 합니다')

        check_captions(captions, duration, fps)
        audio_index = None
        if narration and not narration.get("embedded"):
            wav = resolve(narration["wav"])
            secs = wav_seconds(wav)
            if secs > duration + 1.0 / fps:
                raise CheckError(f"음성({secs:.3f}초)이 영상({duration:.3f}초)보다 깁니다. 영상을 늘리거나 음성을 자르지 말고 장면을 다시 짜세요.")
            inputs += ["-i", str(wav)]
            audio_index = sum(1 for x in inputs if x == "-i") - 1

        synthetic = bool(narration and narration.get("synthetic", True))
        font, font_path, font_index = (None, None, None)
        caption_rects, last = [], "base"
        if captions or synthetic:
            font, font_path, font_index = load_font(m.get("font"), round(height * 0.045))
        for i, c in enumerate(captions):
            text = wrap(c["text"], font, width * 0.86)
            png = stage / f"cap{i}.png"
            rect = caption_png(png, text, font, width, height)
            caption_rects.append(rect)
            inputs += ["-i", str(png)]
            idx = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"[{last}][{idx}:v]overlay={rect[0]}:{rect[1]}:enable='between(t,{c['start']:.3f},{c['end']:.3f})'[c{i}]")
            last = f"c{i}"
        disclosure = None
        if synthetic:
            from PIL import ImageFont
            dsize = max(18, round(min(width, height) * 0.032))
            dfont = ImageFont.truetype(font_path, dsize, index=font_index)
            png = stage / "disclosure.png"
            corner, drect = place_disclosure(disclosure_png(png, dfont), dsize, width, height, caption_rects)
            inputs += ["-i", str(png)]
            idx = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"[{last}][{idx}:v]overlay={drect[0]}:{drect[1]}[d]")
            last, disclosure = "d", corner

        cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain), "-map", f"[{last}]"]
        if audio_index is not None:
            cmd += ["-map", f"{audio_index}:a", "-c:a", "aac", "-b:a", "96k", "-ac", "1", "-af", "apad"]
        elif source_audio:
            cmd += ["-map", "0:a", "-c:a", "aac", "-b:a", "128k"]
        cmd += ["-c:v", "libx264", "-crf", str(m.get("crf", 20)), "-pix_fmt", "yuv420p", "-r", f"{fps}",
                "-t", f"{duration:.6f}", "-movflags", "+faststart", str(mp4)]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as e:
            raise CheckError(f"ffmpeg 실패: {e.stderr.strip()[-600:]}")

        out = probe(mp4)
        checks = [{"name": "영상 길이", "ok": abs(out["duration"] - duration) <= 1.0 / fps,
                   "detail": f"기대 {duration:.3f}초, 결과 {out['duration']:.3f}초"}]
        if narration:
            checks.append({"name": "음성 트랙", "ok": out["audio"], "detail": "있음" if out["audio"] else "없음"})
        files = {"mp4": str(mp4)}
        if captions:
            srt = out_dir / f"{name}.srt"
            srt.write_text("".join(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n\n"
                                   for i, c in enumerate(captions, 1)), encoding="utf-8")
            files["srt"] = str(srt)
        times = [0.0] + [(c["start"] + c["end"]) / 2 for c in captions] + [max(0.0, out["duration"] - 2.0 / fps)]
        if len(times) < 6:  # no or few captions: sample evenly so the sheet still shows the middle
            times += [out["duration"] * k / 6 for k in range(1, 6)]
        times = sorted(set(round(t, 3) for t in times))[:12]
        sheet = out_dir / f"{name}.sheet.jpg"
        cols = min(4, len(times))
        for i, t in enumerate(times):
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t}", "-i", str(mp4), "-frames:v", "1",
                 "-vf", "scale=480:-2", str(stage / f"s{i:02d}.png")])
        run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "1", "-i", str(stage / "s%02d.png"),
             "-vf", f"tile={cols}x{math.ceil(len(times) / cols)}:padding=4:color=black", "-frames:v", "1", str(sheet)])
        files["sheet"] = str(sheet)
        if m.get("gif"):
            gif = out_dir / f"{name}.gif"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                 "fps=10,scale='min(960,iw)':-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer",
                 str(gif)])
            files["gif"] = str(gif)
            checks.append({"name": "GIF 크기", "ok": gif.stat().st_size <= 10 * 1024 * 1024,
                           "detail": f"{gif.stat().st_size / 1048576:.1f}MB (GitHub 이미지 첨부 한도 10MB)"})
        receipt = {
            "files": files, "duration": round(out["duration"], 3), "size": [out["width"], out["height"]],
            "fps": round(out["fps"], 3), "captions": sentence_table(captions), "disclosure": disclosure,
            "font": f"{font_path}#{font_index}" if font_path else None, "checks": checks,
            "human_action": (["listen"] if narration else []) + ["look"],
            "status": "ready" if all(c["ok"] for c in checks) else "failed",
        }
        if narration:
            receipt["narration"] = dict(narration) | ({"wav": str(resolve(narration["wav"]))} if narration.get("wav") else {})
        (out_dir / f"{name}.receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
        return receipt
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def self_test():
    from PIL import Image
    tmp = Path(tempfile.mkdtemp(prefix="nara-video-selftest-"))
    try:
        for i, color in enumerate(["#e8f0ff", "#fff0e0", "#e8ffe8"]):
            Image.new("RGB", (1280, 720), color).save(tmp / f"f{i}.png")
        rate = 16000
        with wave.open(str(tmp / "n.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(b"\x00\x10" * int(rate * 5.5))
        manifest = {"mode": "frames", "fps": 30, "gif": True,
                    "frames": [{"path": f"f{i}.png", "seconds": 2} for i in range(3)],
                    "narration": {"wav": "n.wav", "synthetic": True, "engine": "test"},
                    "captions": [{"start": 0.2, "end": 1.8, "text": "첫 화면입니다."},
                                 {"start": 2.2, "end": 3.8, "text": "응답 시간은 250ms입니다."},
                                 {"start": 4.2, "end": 5.8, "text": "끝입니다."}]}
        (tmp / "m.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        r = build(tmp / "m.json", tmp / "out", "t")
        assert r["status"] == "ready", r["checks"]
        assert abs(r["duration"] - 6.0) <= 1 / 30, r["duration"]
        assert r["size"] == [1280, 720] and r["disclosure"] and "listen" in r["human_action"]
        assert "250ms" in Path(r["files"]["srt"]).read_text(encoding="utf-8")
        assert all(Path(p).is_file() for p in r["files"].values())
        assert r["captions"][0]["gap_to_next"] == 0.4 and r["captions"][-1]["gap_to_next"] is None
        (tmp / "e.json").write_text(json.dumps({"mode": "video", "video": "out/t.mp4",
                                                 "narration": {"embedded": True, "synthetic": True}}), encoding="utf-8")
        e = build(tmp / "e.json", tmp / "out", "embedded")
        assert e["status"] == "ready" and e["disclosure"] and abs(e["duration"] - 6.0) <= 1 / 30, e
        for bad, expect in [({"captions": [{"start": 0, "end": 1, "text": "아주 긴 자막 " * 30}]}, "두 줄"),
                            ({"captions": [{"start": 0, "end": 9, "text": "넘침"}]}, "영상 길이"),
                            ({"narration": {"wav": "long.wav"}}, "보다 깁니다")]:
            if "narration" in bad:
                with wave.open(str(tmp / "long.wav"), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(b"\x00\x10" * rate * 7)
            (tmp / "bad.json").write_text(json.dumps(manifest | bad, ensure_ascii=False), encoding="utf-8")
            try:
                build(tmp / "bad.json", tmp / "out", f"bad{len(expect)}")
                raise AssertionError(f"expected failure: {expect}")
            except CheckError as e:
                assert expect in str(e), str(e)
        print("self-test ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) not in (3, 5) or (len(argv) == 5 and argv[3] != "--name"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        receipt = build(argv[1], argv[2], argv[4] if len(argv) == 5 else None)
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, KeyError, ValueError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, ensure_ascii=False, indent=1))
    return 0 if receipt["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
