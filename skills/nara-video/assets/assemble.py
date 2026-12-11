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
SHEET_MAX = 12


class CheckError(Exception):
    pass


class Missing(Exception):
    pass


def run(cmd, timeout=300):
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout).stdout
    except subprocess.CalledProcessError as e:
        raise CheckError(f"{cmd[0]} 실패: {(e.stderr or '').strip()[-600:]}")
    except subprocess.TimeoutExpired:
        raise CheckError(f"{cmd[0]}가 {timeout}초 안에 끝나지 않았습니다. 입력 파일이 손상됐을 수 있습니다.")


def probe(path):
    data = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                           "stream=codec_type,width,height,r_frame_rate,duration:format=duration",
                           "-of", "json", str(path)]))
    info = {"audio": False}
    durations = [data.get("format", {}).get("duration")] + [s.get("duration") for s in data.get("streams", [])]
    durations = [float(d) for d in durations if d not in (None, "N/A")]
    for s in data.get("streams", []):
        if s["codec_type"] == "video" and "width" not in info:
            num, den = s["r_frame_rate"].split("/")
            info.update(width=s["width"], height=s["height"], fps=float(num) / float(den))
        elif s["codec_type"] == "audio":
            info["audio"] = True
    if not durations:
        raise CheckError(f"길이 정보가 없는 파일입니다: {path}. `ffmpeg -i <입력> -c copy <새이름>.mkv`로 다시 싸서 넣으세요.")
    info["duration"] = max(durations) if data.get("format", {}).get("duration") in (None, "N/A") else float(data["format"]["duration"])
    return info


def require_pillow():
    try:
        import PIL  # noqa: F401
    except ImportError:
        raise Missing("Pillow가 없습니다. 설치: python3 -m pip install --user pillow")


def has_hangul(font):
    # A missing glyph still has a box (.notdef) with width, so compare against an unassigned code point.
    from PIL import Image, ImageDraw

    def glyph(ch):
        img = Image.new("L", (font.size * 2, font.size * 2))
        ImageDraw.Draw(img).text((0, 0), ch, font=font, fill=255)
        return img.tobytes()
    return font.getbbox("가")[2] > 0 and glyph("가") != glyph("￿")


def load_font(manifest_font, size):
    from PIL import ImageFont
    chosen = [p for p in (manifest_font, os.environ.get("NARA_VIDEO_FONT")) if p]
    for p in chosen + FONT_CANDIDATES:
        p = os.path.expanduser(p)
        if not os.path.isfile(p):
            continue
        for index in range(12 if p.endswith(".ttc") else 1):
            try:
                font = ImageFont.truetype(p, size, index=index)
            except OSError:
                break
            # prefer a medium-to-bold face inside a collection; any face with Hangul is acceptable
            if has_hangul(font) and (index == 0 or "Bold" in font.getname()[1] or "Medium" in font.getname()[1]):
                return font, p, index
        if p in [os.path.expanduser(c) for c in chosen]:
            raise Missing(f"지정한 글꼴에 한글이 없습니다: {p}. 한글 글꼴 경로를 manifest의 \"font\"나 NARA_VIDEO_FONT에 주세요.")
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
    # Shorts/Reels draw their own buttons over the bottom of a tall frame, so captions sit higher there.
    bottom = 0.80 if height > width else 0.92
    x, y = (width - w) // 2, int(height * bottom) - h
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
    try:
        with wave.open(str(path)) as w:
            return w.getnframes() / w.getframerate()
    except (OSError, wave.Error) as e:
        raise CheckError(f"음성 파일을 WAV로 읽을 수 없습니다: {path} ({e})")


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


def sheet_times(duration, captions, fps):
    """First frame, caption midpoints (evenly thinned past the tile limit), last frame."""
    first, last = 0.0, max(0.0, duration - 2.0 / fps)
    mids = [(c["start"] + c["end"]) / 2 for c in captions]
    room = SHEET_MAX - 2
    if len(mids) > room:
        mids = [mids[round(k * (len(mids) - 1) / (room - 1))] for k in range(room)]
    if len(mids) < 4:  # few or no captions: sample evenly so the sheet still shows the middle
        mids += [duration * k / 6 for k in range(1, 6)]
    middle = sorted(set(round(t, 3) for t in mids if first < t < last))[:room]
    return [first] + middle + [last]


def motion(video, duration):
    """Share of quarter-seconds where the picture changes, and the longest still stretch, at 160x90 gray."""
    try:
        proc = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-vf", "fps=4,scale=160:90,format=gray",
                               "-f", "rawvideo", "-"], capture_output=True, timeout=max(300, int(duration * 10)))
    except subprocess.TimeoutExpired:
        raise CheckError("화면 움직임을 재는 ffmpeg가 시간 안에 끝나지 않았습니다")
    if proc.returncode != 0:
        raise CheckError(f"화면 움직임을 잴 수 없습니다: {proc.stderr.decode(errors='replace').strip()[:300]}")
    raw = proc.stdout
    n = 160 * 90
    frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    diffs = [sum(abs(a - b) for a, b in zip(frames[i], frames[i - 1])) / n for i in range(1, len(frames))]
    run = longest = 0
    for d in diffs:
        run = run + 1 if d <= 0.5 else 0
        longest = max(longest, run)
    return (sum(1 for d in diffs if d > 0.5) / len(diffs) if diffs else 0.0), longest / 4


def contact_sheet(video, times, sheet, stage):
    for i, t in enumerate(times):
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
             "-vf", "scale=480:-2", str(stage / f"sheet{i:02d}.png")])
    cols = min(4, len(times))
    run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "1", "-i", str(stage / "sheet%02d.png"),
         "-vf", f"tile={cols}x{math.ceil(len(times) / cols)}:padding=4:color=black", "-frames:v", "1", str(sheet)])


def check_name(name):
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise CheckError(f"결과 이름에는 경로 구분자나 앞 점을 쓸 수 없습니다: {name!r}")


def publish(made, targets):
    # O_EXCL reserves every name atomically first, so a run racing on the same name fails instead of overwriting.
    reserved = []
    try:
        for key in made:
            os.close(os.open(targets[key], os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            reserved.append(targets[key])
    except FileExistsError as err:
        for p in reserved:
            p.unlink()
        raise CheckError(f"이미 있는 결과를 덮어쓰지 않습니다: {err.filename}")
    for key, src in made.items():
        os.replace(src, targets[key])


def build(manifest_path, out_dir, name=None):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise Missing("ffmpeg/ffprobe가 없습니다. 설치: brew install ffmpeg")
    require_pillow()
    from PIL import Image, ImageFont
    m = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    base = Path(manifest_path).resolve().parent
    resolve = lambda p: (base / os.path.expanduser(p)).resolve()
    out_dir = Path(out_dir).resolve()
    name = name or m.get("name") or "video"
    check_name(name)
    targets = {k: out_dir / f"{name}{ext}" for k, ext in
               (("mp4", ".mp4"), ("srt", ".srt"), ("sheet", ".sheet.jpg"), ("gif", ".gif"), ("receipt", ".receipt.json"))}
    taken = [str(p) for p in targets.values() if p.exists()]
    if taken:
        raise CheckError(f"이미 있는 결과를 덮어쓰지 않습니다: {', '.join(taken)}")
    captions = m.get("captions", [])
    burned = bool(m.get("captions_burned"))
    narration = m.get("narration")
    fps = float(m.get("fps", 30))
    out_dir.mkdir(parents=True, exist_ok=True)
    # Staging inside out_dir keeps the final os.replace a same-filesystem rename.
    stage = Path(tempfile.mkdtemp(prefix=".nara-video-", dir=out_dir))
    try:
        inputs, chain = [], []
        if m.get("mode") == "frames":
            frames = m["frames"]
            if not frames:
                raise CheckError("frames가 비어 있습니다")
            for f in frames:
                p = resolve(f["path"])
                if not p.is_file() or float(f["seconds"]) <= 0:
                    raise CheckError(f"프레임 입력이 잘못됐습니다: {f}")
                try:
                    with Image.open(p) as img:
                        img.verify()
                except Exception as e:
                    raise CheckError(f"이미지로 읽을 수 없는 프레임입니다: {p} ({e})")
            width, height = m.get("size") or Image.open(resolve(frames[0]["path"])).size
            width, height = width // 2 * 2, height // 2 * 2
            counts = [math.ceil(float(f["seconds"]) * fps - 1e-9) for f in frames]
            duration = sum(counts) / fps
            for i, (f, n) in enumerate(zip(frames, counts)):
                # One decode per still; `-loop 1` would re-read and re-decode it for every output frame.
                inputs += ["-i", str(resolve(f["path"]))]
                chain.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                             f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1,format=yuv420p,"
                             f"loop=loop={n - 1}:size=1:start=0,settb=1/{fps},setpts=N[f{i}]")
            chain.append("".join(f"[f{i}]" for i in range(len(frames))) + f"concat=n={len(frames)}:v=1:a=0[base]")
            source_audio = embedded = False
            if narration and narration.get("embedded"):
                raise CheckError("narration.embedded는 video 모드에서만 씁니다")
        elif m.get("mode") == "video":
            src = resolve(m["video"])
            if not src.is_file():
                raise CheckError(f"영상 입력이 없습니다: {src}")
            info = probe(src)
            if "width" not in info:
                raise CheckError(f"영상 스트림이 없습니다: {src}")
            width, height, duration, fps = info["width"] // 2 * 2, info["height"] // 2 * 2, info["duration"], info["fps"]
            inputs += ["-i", str(src)]
            chain.append(f"[0:v]crop={width}:{height}:0:0,setsar=1[base]")
            embedded = bool(narration and narration.get("embedded"))
            if embedded and not info["audio"]:
                raise CheckError("narration.embedded인데 영상에 소리가 없습니다")
            source_audio = info["audio"] and (embedded or bool(m.get("keep_audio")))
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
        if (captions and not burned) or synthetic:
            font, font_path, font_index = load_font(m.get("font"), round(min(width, height) * 0.045))
        for i, c in enumerate([] if burned else captions):
            text = wrap(c["text"], font, width * 0.86)
            png = stage / f"cap{i}.png"
            rect = caption_png(png, text, font, width, height)
            caption_rects.append(rect)
            inputs += ["-i", str(png)]
            idx = sum(1 for x in inputs if x == "-i") - 1
            # frame-number window: a between(t, ...) window switched captions 2 frames late at slide boundaries
            chain.append(f"[{last}][{idx}:v]overlay={rect[0]}:{rect[1]}:enable='gte(n,{round(c['start'] * fps)})*lt(n,{round(c['end'] * fps)})'[c{i}]")
            last = f"c{i}"
        disclosure, drect = None, None
        if synthetic:
            dsize = max(18, round(min(width, height) * 0.032))
            dfont = ImageFont.truetype(font_path, dsize, index=font_index)
            png = stage / "disclosure.png"
            corner, drect = place_disclosure(disclosure_png(png, dfont), dsize, width, height, caption_rects)
            inputs += ["-i", str(png)]
            idx = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"[{last}][{idx}:v]overlay={drect[0]}:{drect[1]}[d]")
            last, disclosure = "d", corner

        mp4 = stage / "out.mp4"
        mixed = audio_index is not None and source_audio
        if mixed:
            # The render's music and effects stay under the voice: the narration keys a compressor on them (ducking).
            chain.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo[bed]")
            chain.append(f"[{audio_index}:a]aresample=48000,aformat=channel_layouts=stereo,apad,asplit=2[nar][key]")
            chain.append("[bed][key]sidechaincompress=threshold=0.015:ratio=10:attack=15:release=450:makeup=1[duck]")
            chain.append("[duck][nar]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[mix]")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain), "-map", f"[{last}]"]
        if mixed:
            cmd += ["-map", "[mix]", "-c:a", "aac", "-b:a", "160k"]
        elif audio_index is not None:
            # -16 LUFS is the common target for online video; a quiet TTS voice otherwise plays far below other clips.
            cmd += ["-map", f"{audio_index}:a", "-c:a", "aac", "-b:a", "96k", "-ac", "1",
                    "-af", "apad,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"]
        elif source_audio:
            cmd += ["-map", "0:a", "-c:a", "aac", "-b:a", "128k"]
            if embedded:
                cmd += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"]
        cmd += ["-c:v", "libx264", "-crf", str(m.get("crf", 20)), "-pix_fmt", "yuv420p", "-r", f"{fps}",
                "-t", f"{duration:.6f}", "-movflags", "+faststart", str(mp4)]
        run(cmd, timeout=max(600, int(duration * 30)))

        out = probe(mp4)
        checks = [{"name": "영상 길이", "ok": abs(out["duration"] - duration) <= 1.0 / fps,
                   "detail": f"기대 {duration:.3f}초, 결과 {out['duration']:.3f}초"}]
        if narration:
            checks.append({"name": "음성 트랙", "ok": out["audio"], "detail": "있음" if out["audio"] else "없음"})
        made = {"mp4": mp4}
        if captions:
            made["srt"] = stage / "out.srt"
            made["srt"].write_text("".join(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n\n"
                                           for i, c in enumerate(captions, 1)), encoding="utf-8")
        if m.get("motion_check"):
            # Measured on the render, before captions: caption changes would count as motion.
            # Calibration (2026-12-11): a reference explainer the user called rich 76%, ours judged dull 35-42%, reworked 91%.
            share, still = motion(src if m.get("mode") == "video" else mp4, out["duration"])
            checks.append({"name": "화면 움직임", "ok": share >= 0.5 and still <= 3.0,
                           "detail": f"움직이는 구간 {share * 100:.0f}% (기준 50% 이상), 가장 긴 정지 {still:.1f}초 (기준 3초 이하)"})
        made["sheet"] = stage / "out.sheet.jpg"
        contact_sheet(mp4, sheet_times(out["duration"], captions, fps), made["sheet"], stage)
        if m.get("gif"):
            made["gif"], palette = stage / "out.gif", stage / "palette.png"
            # Two passes: a one-pass split/palettegen holds every frame in memory until the palette exists.
            # Cap the long side: a 960-wide portrait GIF is 1.8x the pixels of a landscape one.
            fit = "'min(960,iw)':-2" if width >= height else "-2:'min(960,ih)'"
            scale = f"fps=10,scale={fit}:flags=lanczos"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf", f"{scale},palettegen=max_colors=128",
                 str(palette)], timeout=max(600, int(duration * 30)))
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-i", str(palette), "-lavfi",
                 f"{scale}[x];[x][1:v]paletteuse=dither=bayer", str(made["gif"])], timeout=max(600, int(duration * 30)))
            size = made["gif"].stat().st_size
            checks.append({"name": "GIF 크기", "ok": size <= 10 * 1024 * 1024,
                           "detail": f"{size / 1048576:.1f}MB (GitHub 이미지 첨부 한도 10MB)"})
        receipt = {
            "files": {k: str(targets[k]) for k in made}, "duration": round(out["duration"], 3),
            "size": [out["width"], out["height"]], "fps": round(out["fps"], 3),
            "captions": sentence_table(captions), "captions_burned": burned,
            "audio": "voice over ducked render audio" if mixed else "voice" if audio_index is not None or embedded else
                     "render audio" if source_audio else "none",
            "disclosure": disclosure, "disclosure_rect": list(drect) if drect else None,
            "font": f"{font_path}#{font_index}" if font_path else None, "checks": checks,
            "human_action": (["listen"] if narration else []) + ["look"],
            "status": "ready" if all(c["ok"] for c in checks) else "failed",
        }
        if narration:
            receipt["narration"] = dict(narration) | ({"wav": str(resolve(narration["wav"]))} if narration.get("wav") else {})
        made["receipt"] = stage / "out.receipt.json"
        made["receipt"].write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
        publish(made, targets)
        return receipt
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def pixels(video, t, rect):
    x0, y0, x1, y1 = rect
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
                           "-vf", f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          check=True, capture_output=True).stdout


def self_test():
    from PIL import Image
    tmp = Path(tempfile.mkdtemp(prefix="nara-video-selftest-"))
    try:
        colors = [(232, 240, 255), (255, 240, 224), (232, 255, 232)]
        for i, color in enumerate(colors):
            Image.new("RGB", (1280, 720), color).save(tmp / f"f{i}.png")
        rate = 16000
        with wave.open(str(tmp / "n.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(b"\x00\x10" * int(rate * 5.5))
        caps = [{"start": 0.2, "end": 0.8, "text": "첫 화면입니다."},
                {"start": 1.2, "end": 2.8, "text": "응답 시간은 250ms입니다."},
                {"start": 3.2, "end": 5.8, "text": "끝입니다."}]
        manifest = {"mode": "frames", "fps": 30, "gif": True,
                    "frames": [{"path": f"f{i}.png", "seconds": s} for i, s in enumerate([1, 2, 3])],
                    "narration": {"wav": "n.wav", "engine": "test"}, "captions": caps}
        (tmp / "m.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        r = build(tmp / "m.json", tmp / "out", "t")
        mp4 = Path(r["files"]["mp4"])
        assert r["status"] == "ready", r["checks"]
        assert abs(r["duration"] - 6.0) <= 1 / 30, r["duration"]
        assert r["size"] == [1280, 720] and "listen" in r["human_action"]
        assert r["disclosure"], "synthetic must default to true and draw the notice"
        assert "250ms" in Path(r["files"]["srt"]).read_text(encoding="utf-8")
        assert r["captions"][0]["gap_to_next"] == 0.4 and r["captions"][-1]["gap_to_next"] is None
        # each still shows for its own seconds (1, 2, 3)
        for t, color in ((0.5, colors[0]), (1.5, colors[1]), (2.9, colors[1]), (3.1, colors[2]), (5.5, colors[2])):
            px = pixels(mp4, t, (10, 360, 12, 362))[:3]
            assert all(abs(a - b) <= 6 for a, b in zip(px, color)), (t, tuple(px), color)
        # captions only inside their window
        cap_box = (600, 600, 680, 640)
        assert pixels(mp4, 1.5, cap_box) != pixels(mp4, 3.0, cap_box), "caption 2 must show at 1.5s and not at 3.0s"
        # captions switch on their exact frame: 1.2s at 30fps is frame 36 (time-based enable lagged 2 frames)
        def nth(k):
            return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(mp4), "-vf",
                                   f"select=eq(n\\,{k}),crop=80:40:600:600", "-frames:v", "1", "-f", "rawvideo",
                                   "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
        def dist(a, b):
            return sum(abs(x - y) for x, y in zip(a, b)) / len(a)
        before, first, later = nth(35), nth(36), nth(40)
        # silent stills keep every frame: the PNG input's time base dropped one frame before settb
        (tmp / "q.json").write_text(json.dumps({"mode": "frames", "fps": 30, "frames": [
            {"path": f"f{i}.png", "seconds": 2.5} for i in range(3)]}), encoding="utf-8")
        q = build(tmp / "q.json", tmp / "out", "quiet")
        count = run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                     "stream=nb_read_frames", "-of", "csv=p=0", q["files"]["mp4"]]).strip()
        assert count == "225", f"7.5s at 30fps must be 225 frames, got {count}"
        assert dist(before, first) > 20 and dist(first, later) < 5, "caption 2 must appear exactly at frame 36"
        # the notice is actually drawn, and absent when the voice is a human recording
        manifest_h = manifest | {"narration": {"wav": "n.wav", "synthetic": False}}
        (tmp / "h.json").write_text(json.dumps(manifest_h, ensure_ascii=False), encoding="utf-8")
        h = build(tmp / "h.json", tmp / "out", "human")
        assert h["disclosure"] is None and h["human_action"] == ["listen", "look"]
        drect = r["disclosure_rect"]
        assert pixels(mp4, 1.0, drect) != pixels(Path(h["files"]["mp4"]), 1.0, drect), "notice must be visible"
        # GIF has the same length and the 960px cap
        g = json.loads(run(["ffprobe", "-v", "error", "-show_entries", "stream=width:format=duration", "-of", "json",
                            r["files"]["gif"]]))
        assert abs(float(g["format"]["duration"]) - 6.0) < 0.2 and g["streams"][0]["width"] <= 960, g
        # sheet keeps first and last frames when captions exceed the tile limit
        many = [{"start": round(0.1 + k * 0.4, 2), "end": round(0.3 + k * 0.4, 2), "text": f"{k}"} for k in range(14)]
        times = sheet_times(6.0, many, 30)
        assert len(times) == SHEET_MAX and times[0] == 0.0 and times[-1] > 5.9, times
        # embedded narration keeps the source audio and still adds the notice
        # burned captions are not drawn again: a window where the source has no caption stays caption-free
        caps_e = [{"start": 0.9, "end": 1.1, "text": "다시 그리면 보임"}] + caps[1:]
        (tmp / "e.json").write_text(json.dumps({"mode": "video", "video": str(mp4),
                                                 "narration": {"embedded": True, "synthetic": True},
                                                 "captions": caps_e, "captions_burned": True},
                                                ensure_ascii=False), encoding="utf-8")
        e = build(tmp / "e.json", tmp / "out", "embedded")
        assert e["status"] == "ready" and e["disclosure"] and abs(e["duration"] - 6.0) <= 1 / 30, e
        assert len(e["captions"]) == 3 and "srt" in e["files"] and e["captions_burned"], e
        assert e["audio"] == "voice", e["audio"]
        a, b = pixels(mp4, 1.0, cap_box), pixels(Path(e["files"]["mp4"]), 1.0, cap_box)
        assert max(abs(x - y) for x, y in zip(a, b)) <= 16, "burned captions must not be drawn again"
        # render audio (music, effects) stays but ducks under the voice: 200 Hz bed, 2 kHz voice from 1 to 3 s
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:d=4",
             "-f", "lavfi", "-i", "sine=frequency=200:d=4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
             "-shortest", str(tmp / "bed.mp4")])
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=2000:d=2", "-af",
             "adelay=1000,apad=whole_dur=4", "-ar", "48000", "-ac", "1", str(tmp / "voice.wav")])
        (tmp / "mix.json").write_text(json.dumps({"mode": "video", "video": "bed.mp4", "keep_audio": True,
                                                  "narration": {"wav": "voice.wav", "synthetic": False}}), encoding="utf-8")
        mx = build(tmp / "mix.json", tmp / "out", "mixed")
        # the motion check passes a moving picture and fails a slideshow
        moving = json.loads((tmp / "mix.json").read_text()) | {"motion_check": True}
        (tmp / "mv.json").write_text(json.dumps(moving), encoding="utf-8")
        mv = [c for c in build(tmp / "mv.json", tmp / "out", "moving")["checks"] if c["name"] == "화면 움직임"]
        assert len(mv) == 1 and mv[0]["ok"], mv
        (tmp / "still.json").write_text(json.dumps(manifest | {"motion_check": True}, ensure_ascii=False), encoding="utf-8")
        sl = build(tmp / "still.json", tmp / "out", "still")
        assert sl["status"] == "failed" and not [c for c in sl["checks"] if c["name"] == "화면 움직임"][0]["ok"], sl["checks"]
        assert mx["audio"] == "voice over ducked render audio", mx["audio"]
        def band(t, dur, f):
            err = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(t), "-t", str(dur), "-i", mx["files"]["mp4"], "-vn",
                                  "-af", f, "-f", "null", "-"], capture_output=True, text=True).stderr
            return float(err.split("mean_volume:")[1].split("dB")[0])
        bed_alone, bed_ducked = band(0.2, 0.6, "lowpass=f=400,volumedetect"), band(1.6, 1.0, "lowpass=f=400,volumedetect")
        assert bed_alone > -40, f"render audio must stay audible: {bed_alone} dB"
        assert bed_alone - bed_ducked >= 6, f"render audio must duck under the voice: {bed_alone} -> {bed_ducked} dB"
        assert band(1.6, 1.0, "highpass=f=1500,volumedetect") > -30, "the voice must be in the mix"
        # portrait (Shorts/Reels): a 26-character caption fits and sits above the bottom fifth
        Image.new("RGB", (720, 1280), colors[0]).save(tmp / "p.png")
        (tmp / "p.json").write_text(json.dumps({"mode": "frames", "frames": [{"path": "p.png", "seconds": 2}],
                                                 "captions": [{"start": 0.2, "end": 1.8,
                                                               "text": "세로 영상에서도 자막이 두 줄 안에 들어가야 합니다."}],
                                                 "gif": True},
                                                ensure_ascii=False), encoding="utf-8")
        p = build(tmp / "p.json", tmp / "out", "portrait")
        assert p["status"] == "ready" and p["size"] == [720, 1280], p
        pg = probe(Path(p["files"]["gif"]))
        assert max(pg["width"], pg["height"]) <= 960, pg
        # refusals: overwrite, path in name, broken frame, long caption, caption past the end, long voice
        (tmp / "out" / "onlysrt.srt").write_text("left from an earlier run", encoding="utf-8")
        # a name taken after the up-front check (a racing run): nothing is overwritten and no name is left half-claimed
        race, dst = tmp / "race", tmp / "race-out"
        race.mkdir(); dst.mkdir()
        (race / "a").write_text("new"); (race / "b").write_text("new"); (dst / "x.b").write_text("theirs")
        try:
            publish({"a": race / "a", "b": race / "b"}, {"a": dst / "x.a", "b": dst / "x.b"})
            raise AssertionError("expected failure: racing name")
        except CheckError as err:
            assert "덮어쓰지" in str(err), str(err)
        assert (dst / "x.b").read_text() == "theirs" and not (dst / "x.a").exists()
        for args, expect in [((tmp / "m.json", tmp / "out", "t"), "덮어쓰지"),
                             ((tmp / "m.json", tmp / "out", "onlysrt"), "덮어쓰지"),
                             ((tmp / "m.json", tmp / "out", "../escape"), "경로 구분자"),
                             ((tmp / "m.json", tmp / "out", "sub/name"), "경로 구분자")]:
            try:
                build(*args)
                raise AssertionError(f"expected failure: {expect}")
            except CheckError as err:
                assert expect in str(err), str(err)
        (tmp / "broken.png").write_text("not an image")
        with wave.open(str(tmp / "long.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(b"\x00\x10" * rate * 7)
        for n, (bad, expect) in enumerate([({"frames": [{"path": "broken.png", "seconds": 1}]}, "읽을 수 없는 프레임"),
                                           ({"captions": [{"start": 0, "end": 1, "text": "아주 긴 자막 " * 30}]}, "두 줄"),
                                           ({"captions": [{"start": 0, "end": 9, "text": "넘침"}]}, "영상 길이"),
                                           ({"narration": {"wav": "long.wav"}}, "보다 깁니다"),
                                           ({"narration": {"wav": "nope.wav"}}, "WAV로 읽을 수 없습니다")]):
            (tmp / "bad.json").write_text(json.dumps(manifest | bad, ensure_ascii=False), encoding="utf-8")
            try:
                build(tmp / "bad.json", tmp / "out", f"bad{n}")
                raise AssertionError(f"expected failure: {expect}")
            except CheckError as err:
                assert expect in str(err), str(err)
        latin = "/System/Library/Fonts/Supplemental/Arial.ttf"
        if os.path.isfile(latin):
            (tmp / "f.json").write_text(json.dumps(manifest | {"font": latin}, ensure_ascii=False), encoding="utf-8")
            try:
                build(tmp / "f.json", tmp / "out", "latin")
                raise AssertionError("expected Missing for a font without Hangul")
            except Missing as err:
                assert "한글이 없습니다" in str(err), str(err)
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
    except (CheckError, KeyError, ValueError, OSError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, ensure_ascii=False, indent=1))
    return 0 if receipt["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
