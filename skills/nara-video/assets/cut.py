#!/usr/bin/env python3
"""Cut long silences and given time ranges out of a recording. The source file is never modified.

Usage: cut.py <recording> <out-dir> [--silence SEC] [--keep SEC] [--threshold DB] [--cut START-END ...] [--name NAME]
       cut.py --self-test
--silence: shortest pause to shorten (default 1.0; 0 turns it off). --keep: seconds of each pause left in (default 0.3).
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble import CheckError, Missing, check_name, contact_sheet, probe, publish, run, sheet_times  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def silences(path, threshold, min_len):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", f"silencedetect=n={threshold}dB:d={min_len}",
                          "-f", "null", "-"], capture_output=True, text=True, timeout=600).stderr
    return parse_silences(err)


def parse_silences(err):
    # Pair events in the order ffmpeg prints them; a start can be slightly negative when audio begins before 0.
    out, start = [], None
    for kind, value in re.findall(r"silence_(start|end): (-?[0-9.]+(?:e-?[0-9]+)?)", err):
        if kind == "start":
            start = max(0.0, float(value))
        elif start is not None:
            out.append((start, float(value)))
            start = None
    return out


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
        raise Missing("ffmpeg/ffprobe가 없습니다. 설치: brew install ffmpeg")
    src = Path(src).resolve()
    if not src.is_file():
        raise CheckError(f"입력이 없습니다: {src}")
    before = sha256(src)
    info = probe(src)
    if "width" not in info:
        raise CheckError(f"영상이 없는 파일입니다. edit 모드는 화면 녹화를 다룹니다: {src}")
    duration, has_audio = info["duration"], info["audio"]
    fps = info.get("fps") or 30.0
    removed = []
    if silence > 0 and has_audio:
        for s, e in silences(src, threshold, silence):
            if e - s > keep:
                removed.append((s + keep / 2, e - keep / 2, "침묵"))
    elif silence > 0 and not ranges:
        raise CheckError("소리가 없는 파일이라 침묵을 찾을 수 없습니다. 자를 구간을 --cut 으로 주세요.")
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
    name = name or f"{src.stem}.cut"
    check_name(name)
    out_dir = Path(out_dir).resolve()
    targets = {"mp4": out_dir / f"{name}.mp4", "sheet": out_dir / f"{name}.sheet.jpg",
               "receipt": out_dir / f"{name}.receipt.json"}
    taken = [str(p) for p in targets.values() if p.exists()]
    if taken or targets["mp4"] == src:
        raise CheckError(f"이미 있는 파일을 덮어쓰지 않습니다: {', '.join(taken) or src}")
    chain, labels = [], ""
    for i, (a, b) in enumerate(keep_segments):
        chain.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}]")
        labels += f"[v{i}]"
        if has_audio:
            chain.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}]")
            labels += f"[a{i}]"
    n = len(keep_segments)
    chain.append(f"{labels}concat=n={n}:v=1:a={int(has_audio)}[v]" + ("[a]" if has_audio else ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".nara-cut-", dir=out_dir))
    try:
        tmp_mp4 = stage / "out.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", ";".join(chain),
               "-map", "[v]", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p"]
        if has_audio:
            cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
        run(cmd + ["-movflags", "+faststart", str(tmp_mp4)], timeout=max(600, int(duration * 30)))
        new_duration = probe(tmp_mp4)["duration"]
        expected = sum(b - a for a, b in keep_segments)
        # Each trimmed piece snaps to a frame boundary, so the allowed drift grows with the piece count.
        tolerance = 0.1 + len(keep_segments) / fps
        made = {"mp4": tmp_mp4, "sheet": stage / "out.sheet.jpg"}
        contact_sheet(tmp_mp4, sheet_times(new_duration, [], fps), made["sheet"], stage)
        receipt = {
            "source": str(src), "output": str(targets["mp4"]),
            "files": {k: str(targets[k]) for k in made},
            "removed": [{"start": round(s, 3), "end": round(e, 3), "why": why} for s, e, why in sorted(removed)],
            "duration_before": round(duration, 3), "duration_after": round(new_duration, 3),
            "checks": [{"name": "결과 길이", "ok": abs(new_duration - expected) <= tolerance,
                        "detail": f"기대 {expected:.3f}초, 결과 {new_duration:.3f}초 (허용 {tolerance:.3f}초)"},
                       {"name": "원본 보존", "ok": sha256(src) == before, "detail": f"sha256 {before[:16]}"}],
            "human_action": (["listen"] if has_audio else []) + ["look"],
        }
        receipt["status"] = "ready" if all(c["ok"] for c in receipt["checks"]) else "failed"
        made["receipt"] = stage / "out.receipt.json"
        made["receipt"].write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
        publish(made, targets)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return receipt


def frame_rgb(video, t):
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
                           "-vf", "scale=8:8", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          check=True, capture_output=True).stdout


def self_test():
    # ffmpeg prints a slightly negative start when audio begins before 0, and exponents for tiny values
    assert parse_silences("silence_start: -0.000204\nsilence_end: 3.04 | silence_duration: 3.04\n"
                          "silence_start: 5.5\nsilence_end: 7e+00 | silence_duration: 1.5\n") == [(0.0, 3.04), (5.5, 7.0)]
    tmp = Path(tempfile.mkdtemp(prefix="nara-cut-selftest-"))
    try:
        def recording(path, seconds, silent_spans, video="testsrc2=size=640x360:rate=30"):
            quiet = "+".join(f"between(t,{a},{b})" for a, b in silent_spans) or "0"
            cmd = ["ffmpeg", "-y", "-loglevel", "error"]
            if video:
                cmd += ["-f", "lavfi", "-i", f"{video}:d={seconds}"]
            cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    "-af", f"volume='if({quiet},0,1)':eval=frame"]
            if video:
                cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
            subprocess.run(cmd + ["-c:a", "aac", "-shortest", str(path)], check=True)

        rec = tmp / "talk.mp4"
        recording(rec, 12, [(2, 5), (7, 10)])
        r = cut(rec, tmp / "out")
        assert r["status"] == "ready", r["checks"]
        assert len([x for x in r["removed"] if x["why"] == "침묵"]) == 2, r["removed"]
        assert abs(r["duration_after"] - (12 - 2 * (3 - 0.3))) < 0.25, r["duration_after"]
        assert Path(r["files"]["sheet"]).is_file() and r["human_action"] == ["listen", "look"]
        # the given range is the one removed: the frame at 1.0s of the output is the source's 3.0s frame
        r2 = cut(rec, tmp / "out", silence=0, ranges=[(1.0, 3.0)], name="ranged")
        assert r2["status"] == "ready" and abs(r2["duration_after"] - 10.0) < 0.1, r2
        dist = lambda x, y: sum(abs(i - j) for i, j in zip(x, y))
        got = frame_rgb(r2["output"], 1.0)
        assert dist(got, frame_rgb(rec, 3.0)) < dist(got, frame_rgb(rec, 1.0)), "output 1.0s must match source 3.0s"
        # many pauses: frame snapping must not turn a good cut into a failure
        long = tmp / "long.mp4"
        recording(long, 60, [(k * 4 + 2.5, k * 4 + 4) for k in range(15)])
        r3 = cut(long, tmp / "out")
        assert r3["status"] == "ready" and len(r3["removed"]) >= 14, (r3["checks"], len(r3["removed"]))
        # a screen recording without sound still accepts explicit ranges
        mute = tmp / "mute.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:d=6",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mute)], check=True)
        r4 = cut(mute, tmp / "out", ranges=[(1.0, 2.0)])
        assert r4["status"] == "ready" and abs(r4["duration_after"] - 5.0) < 0.1 and r4["human_action"] == ["look"], r4
        # an audio-only file is not a recording to edit
        voice = tmp / "voice.m4a"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=4", str(voice)], check=True)
        try:
            cut(voice, tmp / "out", ranges=[(1.0, 2.0)])
            raise AssertionError("expected failure: audio-only input")
        except CheckError as e:
            assert "영상이 없는" in str(e), str(e)
        # refusals: same name again, a range past the end, a name with a path
        for kwargs, expect in [({"name": "ranged", "silence": 0, "ranges": [(1.0, 3.0)]}, "덮어쓰지"),
                               ({"name": "bad", "silence": 0, "ranges": [(11.0, 30.0)]}, "밖입니다"),
                               ({"name": "../escape", "silence": 0, "ranges": [(1.0, 2.0)]}, "경로 구분자")]:
            try:
                cut(rec, tmp / "out", **kwargs)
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
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, KeyError, ValueError, OSError, subprocess.SubprocessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
