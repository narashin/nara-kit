#!/usr/bin/env python3
"""Make one WAV per spoken line, time scenes from the measured lengths, and write the narration track.

Usage: narrate.py <script.json> <out-dir> | --self-test
Writes into <out-dir>: lines/<scene>-<n>.wav, narration.wav, timeline.json, explainroo-script.md, manifest.json.
Exit: 0 ok, 1 check failed (input, overflow), 2 bad arguments, 3 missing prerequisite.
"""
import array
import json
import math
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

RATE = 48000


class CheckError(Exception):
    pass


class Missing(Exception):
    pass


def to_wav(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", str(RATE), "-ac", "1",
                    "-sample_fmt", "s16", str(dst)], check=True)


def read_pcm(path):
    with wave.open(str(path)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise CheckError(f"{path}: 48kHz 모노 16bit가 아닙니다")
        return array.array("h", w.readframes(w.getnframes()))


def synthesize(line, voice, dst, stage):
    engine = voice.get("engine", "say")
    if engine == "say":
        if not shutil.which("say"):
            raise Missing("macOS `say`가 없습니다. 녹음 파일을 쓰려면 voice.engine을 \"recording\"으로 두세요.")
        aiff = stage / (dst.stem + ".aiff")
        subprocess.run(["say", "-v", voice.get("voice", "Yuna"), "-o", str(aiff), line["spoken"]], check=True)
        to_wav(aiff, dst)
    elif engine == "recording":
        folder = Path(voice["dir"])
        found = [p for p in sorted(folder.glob(dst.stem + ".*")) if p.suffix.lower() in (".wav", ".m4a", ".mp3", ".aiff", ".flac")]
        if not found:
            raise CheckError(f"녹음 파일이 없습니다: {folder / dst.stem}.(wav|m4a|mp3|aiff|flac)")
        to_wav(found[0], dst)
    else:
        raise CheckError(f"voice.engine은 \"say\" 또는 \"recording\"이어야 합니다: {engine}")


def plan(script, out_dir):
    if not shutil.which("ffmpeg"):
        raise Missing("ffmpeg가 없습니다. 설치: brew install ffmpeg")
    base = Path(script.get("_base", "."))
    voice = dict(script.get("voice", {"engine": "say", "voice": "Yuna"}))
    if voice.get("engine") == "recording":
        voice["dir"] = str((base / voice["dir"]).resolve())
    fps = float(script.get("fps", 30))
    lead, hold, gap = (float(script.get(k, d)) for k, d in (("lead", 0.3), ("hold", 0.6), ("gap", 0.25)))
    scenes = script.get("scenes") or []
    if not scenes:
        raise CheckError("scenes가 비어 있습니다")
    out_dir = Path(out_dir)
    (out_dir / "lines").mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="nara-narrate-"))
    try:
        timeline, captions, t = [], [], 0.0
        for sc in scenes:
            if not sc.get("id") or not sc["id"].replace("_", "").isalnum() or not sc["id"].isascii():
                raise CheckError(f"장면 id는 영문·숫자·밑줄만 씁니다: {sc.get('id')!r}")
            lines, offset = [], lead
            for n, line in enumerate(sc.get("lines", []), 1):
                if not line.get("caption"):
                    raise CheckError(f"{sc['id']} {n}번째 줄에 caption(화면 원문)이 없습니다")
                line = {"caption": line["caption"], "spoken": line.get("spoken") or line["caption"]}
                wav = out_dir / "lines" / f"{sc['id']}-{n}.wav"
                synthesize(line, voice, wav, stage)
                secs = len(read_pcm(wav)) / RATE
                lines.append(line | {"wav": str(wav), "at": round(offset, 3), "seconds": round(secs, 3)})
                offset += secs + gap
            speech_end = offset - gap if lines else lead
            need = max(1.0, speech_end + hold)
            if sc.get("seconds") is not None:
                if speech_end > float(sc["seconds"]):
                    worst = max(lines, key=lambda l: l["at"] + l["seconds"])
                    raise CheckError(f"장면 {sc['id']}: 음성이 지정 길이 {float(sc['seconds']):.2f}초를 "
                                     f"{speech_end - float(sc['seconds']):.2f}초 넘습니다 (마지막 문장: {worst['caption']}). "
                                     "음성을 자르지 말고 장면 길이를 늘리거나 문장을 줄이세요.")
                need = max(need, float(sc["seconds"]))
            length = math.ceil(need * fps - 1e-9) / fps
            for l in lines:
                captions.append({"start": round(t + l["at"], 3), "end": round(t + l["at"] + l["seconds"], 3), "text": l["caption"]})
            timeline.append({"id": sc["id"], "start": round(t, 6), "seconds": round(length, 6), "lines": lines})
            t += length
        total = int(round(t * RATE))
        pcm = array.array("h", bytes(2 * total))
        for sc in timeline:
            for l in sc["lines"]:
                data = read_pcm(l["wav"])
                s = int(round((sc["start"] + l["at"]) * RATE))
                pcm[s:s + len(data)] = data[:max(0, total - s)]
        with wave.open(str(out_dir / "narration.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())
        synthetic = voice.get("engine") != "recording"
        result = {"fps": fps, "lead": lead, "hold": hold, "gap": gap, "total": round(t, 6), "scenes": timeline,
                  "voice": voice, "synthetic": synthetic}
        (out_dir / "timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        (out_dir / "explainroo-script.md").write_text(
            f"# {script.get('title', 'video')}\n\n" + "".join(
                f"## {sc['id']} {{min={sc['seconds']:.6f}, transition=cut}}\n\n" for sc in timeline), encoding="utf-8")
        manifest = {"mode": "video", "video": "RENDER.mp4", "captions": captions,
                    "narration": {"wav": str(out_dir / "narration.wav"), "synthetic": synthetic,
                                  "engine": voice.get("engine"), "voice": voice.get("voice")}}
        (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        return result
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def self_test():
    tmp = Path(tempfile.mkdtemp(prefix="nara-narrate-selftest-"))
    try:
        (tmp / "rec").mkdir()
        for name, secs in (("intro-1", 1.5), ("intro-2", 1.0), ("end-1", 2.0)):
            with wave.open(str(tmp / "rec" / f"{name}.wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\x00\x20" * int(22050 * secs))
        script = {"_base": str(tmp), "voice": {"engine": "recording", "dir": "rec"}, "fps": 30,
                  "scenes": [{"id": "intro", "lines": [{"caption": "250ms", "spoken": "이백오십 밀리초"}, {"caption": "둘"}]},
                             {"id": "end", "lines": [{"caption": "끝"}]}]}
        r = plan(script, tmp / "out")
        intro, end = r["scenes"]
        assert intro["lines"][1]["at"] == round(0.3 + 1.5 + 0.25, 3), intro["lines"][1]
        assert abs(intro["seconds"] - math.ceil((0.3 + 1.5 + 0.25 + 1.0 + 0.6) * 30) / 30) < 1e-6, intro["seconds"]
        assert abs(end["start"] - intro["seconds"]) < 1e-6 and not r["synthetic"]
        m = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
        assert m["captions"][0]["text"] == "250ms" and m["narration"]["synthetic"] is False
        with wave.open(str(tmp / "out" / "narration.wav")) as w:
            assert abs(w.getnframes() / RATE - r["total"]) < 1 / RATE * 2
        assert "{min=" in (tmp / "out" / "explainroo-script.md").read_text(encoding="utf-8")
        script["scenes"][1]["seconds"] = 1.0
        try:
            plan(script, tmp / "out2")
            raise AssertionError("expected overflow failure")
        except CheckError as e:
            assert "넘습니다" in str(e) and "끝" in str(e), str(e)
        print("self-test ok")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        path = Path(argv[1]).resolve()
        script = json.loads(path.read_text(encoding="utf-8")) | {"_base": str(path.parent)}
        r = plan(script, argv[2])
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, KeyError, ValueError, subprocess.CalledProcessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"total": r["total"], "scenes": [{"id": s["id"], "start": s["start"], "seconds": s["seconds"],
                                                        "at": [l["at"] for l in s["lines"]]} for s in r["scenes"]]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
