#!/usr/bin/env python3
"""Append a signature ending to a finished video: its sound and picture fade out, 1.2 s of black, then the signature.

Usage: outro.py <video.mp4> <out-dir> --style full|sign [--name NAME] [--config PATH] | --self-test
  full  a character rises in, punches the glass in front of it, the glass shatters, a small signature is written
  sign  only the small signature, written in the bottom-right corner
The config (default ~/.config/nara-video/signature.json) holds {"sign": "<text>", "image": "<png on black>"};
"image" is needed only for full. Nothing personal ships with the skill: the user keeps both on their machine.
Exit: 0 ok, 1 check failed, 2 bad arguments, 3 missing prerequisite.
"""
import array
import json
import math
import random
import shutil
import sys
import tempfile
import wave
from pathlib import Path

from assemble import CheckError, Missing, check_name, probe, publish, require_pillow, run

BLACK = 1.2                     # seconds of black between the video and the signature
TAIL = 1.0                      # longest fade-out of the video's own sound and picture
FULL, SIGN_ONLY = 2.4, 1.6      # length of each signature after the black
T_IN, T_PUNCH, T_HIT, T_FALL, T_FADE, T_SIGN = 0.15, 0.85, 1.0, 1.25, 2.0, 1.5
FIST = (0.26, 0.64)             # where the fist sits in a square character image, as fractions
SR = 48000
CONFIG = Path("~/.config/nara-video/signature.json").expanduser()
SIGN_FONTS = ["/System/Library/Fonts/Supplemental/SnellRoundhand.ttc", "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
              "~/Library/Fonts/Pretendard-SemiBold.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"]


def ease_out(p):
    return 1 - (1 - max(0.0, min(1.0, p))) ** 3


def load_config(path):
    if not path.exists():
        raise Missing(f"시그니처 설정이 없습니다: {path}. 예: {{\"sign\": \"이름\", \"image\": \"~/.config/nara-video/signature.png\"}}")
    cfg = json.loads(path.read_text())
    if not isinstance(cfg.get("sign"), str) or not cfg["sign"].strip():
        raise CheckError(f"{path}에 \"sign\"(사인 글자)이 없습니다.")
    return cfg


def sign_font(size):
    from PIL import ImageFont
    for cand in SIGN_FONTS:
        p = Path(cand).expanduser()
        if p.exists():
            return ImageFont.truetype(str(p), size, index=1 if p.suffix == ".ttc" else 0)
    raise Missing("사인에 쓸 글꼴이 없습니다: " + ", ".join(SIGN_FONTS))


def draw_sign(img, text, p):
    """Write the text left to right in the bottom-right corner, small, like an artist's signature."""
    from PIL import Image, ImageDraw
    W, H = img.size
    font = sign_font(int(min(W, H) * 0.05))
    l, t, r, b = font.getbbox(text)
    layer = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((4 - l, 4 - t), text, font=font, fill=(240, 236, 228, 235))
    reveal = Image.new("L", layer.size, 0)
    ImageDraw.Draw(reveal).rectangle((0, 0, int(layer.width * ease_out(p)), layer.height), fill=255)
    layer.putalpha(Image.composite(layer.getchannel("A"), Image.new("L", layer.size, 0), reveal))
    m = int(min(W, H) * 0.045)
    # tall frames keep it above the buttons Shorts and Reels draw over the bottom
    y = H - layer.height - (int(H * 0.22) if H > W else m)
    img.paste(layer, (W - layer.width - m, y), layer)


def clean_character(path):
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    # a near-black background becomes exact 0, so the image edge never shows on the black ending
    for seed in ((0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)):
        ImageDraw.floodfill(im, seed, (0, 0, 0), thresh=12)
    return im


def char_box(W, H):
    return (int(W * 0.7), H * 0.42) if H > W else (int(H * 0.82), H * 0.52)


def shards(cx, cy, diag, rng):
    rays = []
    for j in range(13):
        base = 2 * math.pi * j / 13 + rng.uniform(-0.18, 0.18)
        k, amp = rng.uniform(0.004, 0.012), rng.uniform(0.04, 0.1)
        rays.append(lambda r, b=base, k=k, a=amp: (cx + r * math.cos(b + a * math.sin(r * k)), cy + r * math.sin(b + a * math.sin(r * k))))
    rings = [0, diag * 0.07, diag * 0.18, diag * 0.36, diag * 1.2]
    out = []
    for j in range(13):
        ra, rb = rays[j], rays[(j + 1) % 13]
        for i in range(4):
            rs = [rings[i] + (rings[i + 1] - rings[i]) * q / 4 for q in range(5)]
            poly = [ra(r) for r in rs] + [rb(r) for r in reversed(rs)]
            c = (sum(p[0] for p in poly) / 10, sum(p[1] for p in poly) / 10)
            out.append({"poly": poly, "c": c, "v": (rng.uniform(0.6, 1.4), rng.uniform(-0.6, 0.6)),
                        "spin": rng.uniform(-3, 3), "delay": i * 0.05 + rng.uniform(0, 0.12)})
    return out


def full_frame(t, W, H, char, glass, sign, rng):
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGB", (W, H))
    ch, cy0 = char_box(W, H)
    rise = ease_out((t - T_IN) / 0.4)
    punch = ease_out((t - T_PUNCH) / (T_HIT - T_PUNCH)) if t >= T_PUNCH else 0.0
    scale = (0.9 + 0.1 * rise) * (1 + 0.28 * punch)
    shake = (1 - (t - T_HIT) / 0.25) * W * 0.012 if T_HIT <= t < T_HIT + 0.25 else 0.0
    wind = math.sin((t - 0.55) * 40) * W * 0.003 if 0.55 <= t < T_PUNCH else 0.0
    if t >= T_IN:
        s = int(ch * scale)
        fx, fy = W / 2 + (FIST[0] - 0.5) * ch, cy0 + (FIST[1] - 0.5) * ch
        x = fx - FIST[0] * s + wind + rng.uniform(-shake, shake)
        y = fy - FIST[1] * s + (1 - rise) * H * 0.5 + rng.uniform(-shake, shake)
        img.paste(char.resize((s, s), Image.LANCZOS), (int(x), int(y)))
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    if t < T_HIT:
        d.rectangle((0, 0, W, H), fill=(200, 230, 255, 14))
        for off in (0.18, 0.3):
            x0 = W * off
            d.polygon([(x0, 0), (x0 + W * 0.06, 0), (x0 - W * 0.25, H), (x0 - W * 0.31, H)], fill=(255, 255, 255, 16))
    else:
        drawn = []
        for sh in glass:
            ft = t - T_FALL - sh["delay"]
            pts, alpha = sh["poly"], 255
            if ft > 0:
                (cx, cy), (vx, vy) = sh["c"], sh["v"]
                dx, dy = vx * (cx - W / 2) * 0.6 * ft, (vy * H * 0.2 + 1.1 * H * ft) * ft
                ca, sa = math.cos(sh["spin"] * ft), math.sin(sh["spin"] * ft)
                pts = [(cx + (px - cx) * ca - (py - cy) * sa + dx, cy + (px - cx) * sa + (py - cy) * ca + dy) for px, py in pts]
                alpha = int(255 * max(0.0, 1 - ft / 0.7))
            if alpha > 0:
                drawn.append((pts, alpha))
        # ImageDraw replaces RGBA pixels instead of blending, so fills go first and crack lines on top
        for pts, alpha in drawn:
            d.polygon(pts, fill=(210, 235, 255, int(26 * alpha / 255)))
        for pts, alpha in drawn:
            d.line(pts + [pts[0]], fill=(235, 245, 255, int(200 * alpha / 255)), width=max(2, W // 400))
        flash = max(0.0, 1 - (t - T_HIT) / 0.15)
        if flash > 0:
            d.rectangle((0, 0, W, H), fill=(255, 255, 255, int(150 * flash)))
    img = Image.alpha_composite(img.convert("RGBA"), over.filter(ImageFilter.GaussianBlur(0.6))).convert("RGB")
    if t >= T_FADE:
        img = Image.blend(img, Image.new("RGB", (W, H)), min(1.0, (t - T_FADE) / (FULL - T_FADE - 0.1)))  # fully black for the last 0.1 s
    if t >= T_SIGN:
        draw_sign(img, sign, min(1.0, (t - T_SIGN) / 0.6))
    return img


def sign_frame(t, W, H, sign):
    from PIL import Image
    img = Image.new("RGB", (W, H))
    if t >= 0.2:
        draw_sign(img, sign, min(1.0, (t - 0.2) / 0.6))
    return img


def glass_sound(path, seconds):
    """Whoosh, thud, crash and falling-shard tinkles, synthesized so no sound file has to ship."""
    n, rng = int(SR * seconds), random.Random(7)
    a = [0.0] * n
    w0, h = int(SR * 0.7), int(SR * T_HIT)
    acc, win = 0.0, []
    for i in range(w0, h):  # whoosh: low-passed noise rising into the hit
        v = rng.gauss(0, 1)
        win.append(v)
        acc += v
        if len(win) > 30:
            acc -= win.pop(0)
        a[i] += acc / 30 * ((i - w0) / (h - w0)) ** 2 * 0.5
    prev = [0.0] * 8
    for i in range(h, n):
        tt = (i - h) / SR
        v = rng.gauss(0, 1)
        prev = prev[1:] + [v]
        a[i] += math.sin(2 * math.pi * 70 * tt) * math.exp(-tt * 25) * 0.9 + (v - sum(prev) / 8) * math.exp(-tt * 7) * 0.7
    for _ in range(40):
        s = h + int(SR * rng.uniform(0.05, 1.0))
        f, dk, g = rng.uniform(2500, 7500), rng.uniform(25, 60), rng.uniform(0.08, 0.25)
        for k in range(min(n - s, int(SR * 0.25))):
            a[s + k] += math.sin(2 * math.pi * f * k / SR) * math.exp(-k / SR * dk) * g
    peak = max(abs(v) for v in a) or 1.0
    pcm = array.array("h", (int(v / peak * 0.5 * 32767) for v in a for _ in (0, 1)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def silence(path, seconds):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(b"\0\0\0\0" * int(SR * seconds))


def fade_window(video, duration):
    """Fade the music out after the last spoken sentence, so the narration is never cut and the ending is not abrupt."""
    start = duration - 0.6
    receipt = video.with_suffix(".receipt.json")
    if receipt.exists():
        caps = json.loads(receipt.read_text()).get("captions") or []
        if caps:
            start = max(duration - TAIL, min(duration - 0.3, float(caps[-1]["end"])))
    return start, duration - start


def build(video, out_dir, style, name=None, config=CONFIG):
    require_pillow()
    cfg = load_config(Path(config).expanduser())
    video, out_dir = Path(video), Path(out_dir).expanduser()
    info = probe(video)
    if not info["audio"]:
        raise CheckError(f"소리 트랙이 없는 영상입니다: {video}. assemble.py로 조립한 결과에 붙이세요.")
    W, H, fps = info["width"], info["height"], round(info["fps"])
    name = name or f"{video.stem}-signature"
    check_name(name)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="nara-outro-"))
    try:
        seconds = BLACK + (FULL if style == "full" else SIGN_ONLY)
        if style == "full":
            if not cfg.get("image"):
                raise CheckError("full 스타일에는 설정의 \"image\"(검은 배경 캐릭터 PNG)가 필요합니다. 사인만 넣으려면 --style sign.")
            char = clean_character(Path(cfg["image"]).expanduser())
            ch, cy0 = char_box(W, H)
            glass = shards(W / 2 + (FIST[0] - 0.5) * ch, cy0 + (FIST[1] - 0.5) * ch, math.hypot(W, H), random.Random(5))
            rng = random.Random(3)
            make = lambda t: full_frame(t, W, H, char, glass, cfg["sign"], rng)  # noqa: E731
            sound_len = FULL
        else:
            make = lambda t: sign_frame(t, W, H, cfg["sign"])  # noqa: E731
            sound_len = SIGN_ONLY
        for k in range(int(round((seconds - BLACK) * fps))):
            make(k / fps).save(tmp / f"f{k:04d}.png")
        if style == "full":
            glass_sound(tmp / "s.wav", sound_len)
        else:
            silence(tmp / "s.wav", sound_len)
        # the black lead and the ending are one clip; the crash sits below the -16 LUFS narration
        ending = tmp / "ending.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={fps}:d={BLACK}",
             "-framerate", str(fps), "-i", str(tmp / "f%04d.png"), "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo:d={BLACK}",
             "-i", str(tmp / "s.wav"), "-filter_complex",
             "[0:v][1:v]concat=n=2:v=1:a=0,format=yuv420p[v];[3:a]loudnorm=I=-22:TP=-3,aresample=48000[s];[2:a][s]concat=n=2:v=0:a=1[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-c:a", "aac", "-ar", "48000", str(ending)], timeout=600)
        fade_at, fade = fade_window(video, info["duration"])
        joined = tmp / "joined.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(ending), "-filter_complex",
             f"[0:v]setsar=1,format=yuv420p,fade=t=out:st={fade_at:.3f}:d={fade:.3f}[v0];[1:v]setsar=1,format=yuv420p[v1];"
             f"[0:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st={fade_at:.3f}:d={fade:.3f}[a0];[1:a]aresample=48000,aformat=channel_layouts=stereo[a1];"
             "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(joined)], timeout=900)
        got = probe(joined)["duration"]
        expected = info["duration"] + seconds
        if abs(got - expected) > 0.15:
            raise CheckError(f"붙인 영상 길이가 맞지 않습니다: 기대 {expected:.3f}초, 결과 {got:.3f}초")
        target = out_dir / f"{name}.mp4"
        publish({"mp4": joined}, {"mp4": target})
        return {"mp4": str(target), "style": style, "black_seconds": BLACK, "ending_seconds": round(seconds, 3),
                "duration": round(got, 3), "size": [W, H], "status": "ready", "human_action": ["listen", "look"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def mean_db(path, start, length):
    import subprocess
    err = subprocess.run(["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(length), "-i", str(path), "-vn",
                          "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    line = next(l for l in err.splitlines() if "mean_volume" in l)
    return float(line.split("mean_volume:")[1].split("dB")[0])


def self_test():
    from PIL import Image, ImageDraw
    tmp = Path(tempfile.mkdtemp(prefix="nara-outro-test-"))
    try:
        char = Image.new("RGB", (200, 200))
        ImageDraw.Draw(char).ellipse((40, 40, 160, 160), fill=(255, 200, 150), outline=(255, 255, 255), width=6)
        char.save(tmp / "c.png")
        (tmp / "cfg.json").write_text(json.dumps({"sign": "test", "image": str(tmp / "c.png")}))
        for size, style in (("320x180", "full"), ("180x320", "sign")):
            src = tmp / f"in-{style}.mp4"
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s={size}:r=30:d=1", "-f", "lavfi",
                 "-i", "sine=f=440:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)])
            r = build(src, tmp / "out", style, config=tmp / "cfg.json")
            assert abs(r["duration"] - (1 + BLACK + (FULL if style == "full" else SIGN_ONLY))) < 0.15, r
            assert mean_db(r["mp4"], 0.0, 0.3) - mean_db(r["mp4"], 0.9, 0.08) > 12, "the video's own sound must fade out"
            frame = tmp / f"black-{style}.png"
            run(["ffmpeg", "-y", "-v", "error", "-ss", "1.6", "-i", r["mp4"], "-frames:v", "1", str(frame)])
            assert max(Image.open(frame).convert("L").getextrema()) < 30, "the lead after the video must be black"
            last = tmp / f"last-{style}.png"
            run(["ffmpeg", "-y", "-v", "error", "-sseof", "-0.1", "-i", r["mp4"], "-frames:v", "1", str(last)])
            im = Image.open(last).convert("L")
            w, h = im.size
            assert im.crop((w // 2, h // 2, w, h)).getextrema()[1] > 120, "the signature must show bottom-right"
            assert im.crop((0, 0, w // 2, h // 2)).getextrema()[1] < 40, "nothing but the signature at the end"
        try:
            build(tmp / "in-sign.mp4", tmp / "out", "sign", config=tmp / "cfg.json")
            raise AssertionError("an existing result was overwritten")
        except CheckError as err:
            assert "덮어쓰지" in str(err), str(err)
        print("self-test ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    args = argv[1:]
    if args == ["--self-test"]:
        self_test()
        return 0
    opts = {"--style": None, "--name": None, "--config": str(CONFIG)}
    pos = []
    while args:
        a = args.pop(0)
        if a in opts and args:
            opts[a] = args.pop(0)
        else:
            pos.append(a)
    if len(pos) != 2 or opts["--style"] not in ("full", "sign"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        receipt = build(pos[0], pos[1], opts["--style"], opts["--name"], opts["--config"])
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, KeyError, ValueError, OSError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
