#!/usr/bin/env python3
"""Cut long silences and given time ranges out of a recording. The source file is never modified.

Usage: cut.py <recording> <out-dir> [--silence SEC] [--keep SEC] [--threshold DB] [--cut START-END ...] [--name NAME]
       cut.py --self-test
--silence: shortest pause to shorten (default 1.0). --keep: seconds of each pause left in (default 0.3).
--threshold: loudness below which audio counts as silence (default -35 dB). --cut: extra range to drop, repeatable.
Exit: 0 ok, 1 check failed, 2 bad arguments, 3 missing prerequisite.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class CheckError(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path):
    data = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
                                      "-of", "json", str(path)], check=True, capture_output=True, text=True).stdout)
    kinds = {s["codec_type"] for s in data["streams"]}
    return float(data["format"]["duration"]), "video" in kinds, "audio" in kinds


def silences(path, threshold, min_len):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={threshold}dB:d={min_len}",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", err)]
    return list(zip(starts, ends))


def merge(ranges):
    out = []
    for s, e in sorted(r for r in ranges if r[1] > r[0]):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def cut(src, out_dir, silence=1.0, keep=0.3, threshold=-35.0, ranges=(), name=None):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise FileNotFoundError("ffmpeg/ffprobe가 없습니다. 설치: brew install ffmpeg")
    src = Path(src).resolve()
    if not src.is_file():
        raise CheckError(f"입력이 없습니다: {src}")
    before = sha256(src)
    duration, has_video, has_audio = probe(src)
    removed = []
    if silence > 0:
        if not has_audio:
            raise CheckError("소리가 없는 파일이라 침묵을 찾을 수 없습니다. --silence 0 과 --cut 만 쓰세요.")
        for s, e in silences(src, threshold, silence):
            if e - s > keep:
                removed.append((s + keep / 2, e - keep / 2, "침묵"))
    for s, e in ranges:
        if not (0 <= s < e <= duration + 0.001):
            raise CheckError(f"자를 구간이 영상 길이 {duration:.3f}초 밖입니다: {s}-{e}")
        removed.append((s, e, "지정"))
    drop = merge([(s, e) for s, e, _ in removed])
    keep_segments, t = [], 0.0
    for s, e in drop:
        if s > t:
            keep_segments.append((t, s))
        t = e
    if t < duration:
        keep_segments.append((t, duration))
    keep_segments = [(a, b) for a, b in keep_segments if b - a >= 0.04]
    if not drop:
        raise CheckError("자를 구간이 없습니다. --silence를 낮추거나 --cut을 주세요.")
    if not keep_segments:
        raise CheckError("남는 구간이 없습니다")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{name or src.stem + '.cut'}.mp4"
    if out.exists() or out.resolve() == src:
        raise CheckError(f"이미 있는 파일을 덮어쓰지 않습니다: {out}")
    chain, labels = [], ""
    for i, (a, b) in enumerate(keep_segments):
        if has_video:
            chain.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}]")
            labels += f"[v{i}]"
        if has_audio:
            chain.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}]")
            labels += f"[a{i}]"
    n = len(keep_segments)
    chain.append(f"{labels}concat=n={n}:v={int(has_video)}:a={int(has_audio)}"
                 + ("[v]" if has_video else "") + ("[a]" if has_audio else ""))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", ";".join(chain)]
    if has_video:
        cmd += ["-map", "[v]", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p"]
    if has_audio:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    subprocess.run(cmd + ["-movflags", "+faststart", str(out)], check=True, capture_output=True, text=True)
    new_duration = probe(out)[0]
    expected = sum(b - a for a, b in keep_segments)
    receipt = {
        "source": str(src), "output": str(out),
        "removed": [{"start": round(s, 3), "end": round(e, 3), "why": why} for s, e, why in sorted(removed)],
        "duration_before": round(duration, 3), "duration_after": round(new_duration, 3),
        "checks": [{"name": "결과 길이", "ok": abs(new_duration - expected) <= 0.1,
                    "detail": f"기대 {expected:.3f}초, 결과 {new_duration:.3f}초"},
                   {"name": "원본 보존", "ok": sha256(src) == before, "detail": f"sha256 {before[:16]}"}],
        "human_action": ["listen", "look"],
    }
    receipt["status"] = "ready" if all(c["ok"] for c in receipt["checks"]) else "failed"
    out.with_suffix(".receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
    return receipt


def self_test():
    tmp = Path(tempfile.mkdtemp(prefix="nara-cut-selftest-"))
    try:
        rec = tmp / "talk.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:d=12",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
                        "-af", "volume='if(between(t,2,5)+between(t,7,10),0,1)':eval=frame",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(rec)], check=True)
        r = cut(rec, tmp / "out")
        assert r["status"] == "ready", r["checks"]
        assert len([x for x in r["removed"] if x["why"] == "침묵"]) == 2, r["removed"]
        assert abs(r["duration_after"] - (12 - 2 * (3 - 0.3))) < 0.25, r["duration_after"]
        r2 = cut(rec, tmp / "out", silence=0, ranges=[(1.0, 3.0)], name="ranged")
        assert abs(r2["duration_after"] - 10.0) < 0.1, r2["duration_after"]
        try:
            cut(rec, tmp / "out", silence=0, ranges=[(11.0, 30.0)], name="bad")
            raise AssertionError("expected range failure")
        except CheckError as e:
            assert "밖입니다" in str(e)
        print("self-test ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    args, opts, ranges = [], {}, []
    it = iter(argv[1:])
    try:
        for a in it:
            if a == "--cut":
                s, e = next(it).split("-")
                ranges.append((float(s), float(e)))
            elif a in ("--silence", "--keep", "--threshold"):
                opts[a[2:]] = float(next(it))
            elif a == "--name":
                opts["name"] = next(it)
            else:
                args.append(a)
    except (StopIteration, ValueError):
        print(__doc__, file=sys.stderr)
        return 2
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        r = cut(args[0], args[1], ranges=ranges, **opts)
    except FileNotFoundError as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, subprocess.CalledProcessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
