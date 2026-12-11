#!/usr/bin/env python3
"""Make one WAV per spoken line, time scenes from the measured lengths, and write the narration track.

Usage: narrate.py <script.json> <out-dir> | --self-test
Writes into <out-dir>: lines/<scene>-<n>.wav, narration.wav, timeline.json, explainroo-script.md, manifest.json.
Exit: 0 ok, 1 check failed (input, overflow), 2 bad arguments, 3 missing prerequisite.
"""
import array
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import supertonic  # noqa: E402

RATE = 48000
DEFAULT_VOICE = {"engine": "supertonic", "voice": "F2"}
# Explainroo 0.6.2 scene transitions; none given means the look's own.
TRANSITIONS = ("fade", "slide", "push", "wipe", "zoom", "brush", "cut")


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
    engine = voice.get("engine", "supertonic")
    if engine == "supertonic":
        # plan() synthesized every line in one batch; here the line is only resampled.
        to_wav(stage / "supertonic" / f"{dst.stem}.wav", dst)
    elif engine == "say":
        if not shutil.which("say"):
            raise Missing("macOS `say`가 없습니다. 녹음 파일을 쓰려면 voice.engine을 \"recording\"으로 두세요.")
        name = voice.get("voice", "Yuna")
        installed = subprocess.run(["say", "-v", "?"], check=True, capture_output=True, text=True).stdout
        # `say -v <unknown>` silently falls back to the default voice, so check the list first.
        names = [l.split("  ")[0].strip() for l in installed.splitlines()]
        if not any(n == name or n.startswith(name + " (") for n in names):
            raise Missing(f"macOS 음성 \"{name}\"이 없습니다. 시스템 설정 > 손쉬운 사용 > 읽기 및 말하기에서 받거나 voice.engine을 \"recording\"으로 두세요.")
        aiff = stage / (dst.stem + ".aiff")
        # `--` keeps a line that starts with "-" (e.g. "-3%로", "--dry-run") from being read as a say option.
        subprocess.run(["say", "-v", name, "-o", str(aiff), "--", line["spoken"]], check=True)
        to_wav(aiff, dst)
    elif engine == "recording":
        folder = Path(voice["dir"])
        found = [folder / f"{dst.stem}{ext}" for ext in (".wav", ".m4a", ".mp3", ".aiff", ".flac")]
        found = [p for p in found if p.is_file()]
        if not found:
            raise CheckError(f"녹음 파일이 없습니다: {folder / dst.stem}.(wav|m4a|mp3|aiff|flac)")
        if len(found) > 1:
            raise CheckError(f"같은 줄의 녹음 파일이 여러 개입니다. 하나만 남기세요: {', '.join(p.name for p in found)}")
        to_wav(found[0], dst)
    else:
        raise CheckError(f"voice.engine은 \"supertonic\", \"say\", \"recording\" 중 하나여야 합니다: {engine}")


def plan(script, out_dir):
    if not shutil.which("ffmpeg"):
        raise Missing("ffmpeg가 없습니다. 설치: brew install ffmpeg")
    base = Path(script.get("_base", "."))
    voice = dict(script.get("voice", {}))
    voice.setdefault("engine", DEFAULT_VOICE["engine"])
    if voice["engine"] in ("supertonic", "say"):
        voice.setdefault("voice", DEFAULT_VOICE["voice"] if voice["engine"] == "supertonic" else "Yuna")
    if voice.get("engine") == "recording":
        voice["dir"] = str((base / voice["dir"]).resolve())
    fps = float(script.get("fps", 30))
    lead, hold, gap = (float(script.get(k, d)) for k, d in (("lead", 0.3), ("hold", 0.6), ("gap", 0.25)))
    scenes = script.get("scenes") or []
    if not scenes:
        raise CheckError("scenes가 비어 있습니다")
    ids = [sc.get("id") for sc in scenes]
    # Checked before any synthesis: ids become file names, and a bad line should not cost a model run.
    for sc in scenes:
        i = sc.get("id")
        if not isinstance(i, str) or not i or not i.replace("_", "").isalnum() or not i.isascii():
            raise CheckError(f"장면 id는 영문·숫자·밑줄만 씁니다: {i!r}")
        for n, line in enumerate(sc.get("lines", []), 1):
            if not line.get("caption"):
                raise CheckError(f"{i} {n}번째 줄에 caption(화면 원문)이 없습니다")
        if sc.get("transition") is not None and sc["transition"] not in TRANSITIONS:
            raise CheckError(f"장면 {i}: transition은 {', '.join(TRANSITIONS)} 중 하나입니다: {sc['transition']}")
    # Case-insensitive: on a default macOS disk "Intro-1.wav" and "intro-1.wav" are the same file.
    folded = [i.casefold() if isinstance(i, str) else i for i in ids]
    dup = sorted({str(i) for i, f in zip(ids, folded) if folded.count(f) > 1 and i})
    if dup:
        raise CheckError(f"장면 id가 겹칩니다: {', '.join(dup)}")
    out_dir = Path(out_dir).resolve()
    (out_dir / "lines").mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="nara-narrate-"))
    try:
        if voice["engine"] == "supertonic":
            # One model load for the whole script; loading per line would cost seconds each.
            batch = [{"name": f"{sc.get('id')}-{n}", "text": line.get("spoken") or line.get("caption") or ""}
                     for sc in scenes for n, line in enumerate(sc.get("lines", []), 1)]
            try:
                supertonic.run_synth(batch, stage / "supertonic", voice.get("voice", "F2"),
                                     float(voice.get("speed", 1.05)))
            except supertonic.Missing as e:
                raise Missing(str(e))
            except RuntimeError as e:
                raise CheckError(str(e))
        timeline, captions, t = [], [], 0.0
        for sc in scenes:
            lines, offset = [], lead
            for n, line in enumerate(sc.get("lines", []), 1):
                line = {"caption": line["caption"], "spoken": line.get("spoken") or line["caption"]} | (
                    {"direction": line["direction"]} if line.get("direction") else {})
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
            transition = sc.get("transition")
            timeline.append({"id": sc["id"], "start": round(t, 6), "seconds": round(length, 6), "lines": lines,
                             "picture": sc.get("picture", ""), "transition": transition})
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
            f"# {' '.join(str(script.get('title', 'video')).split())}\n\n" + "".join(
                f"## {sc['id']} {{min={sc['seconds']:.6f}"
                + (f", transition={sc['transition']}" if sc["transition"] else "") + "}\n\n" for sc in timeline), encoding="utf-8")
        # keep_audio: the render's music and effects play under the voice (the assembler ducks them).
        manifest = {"mode": "video", "video": "RENDER.mp4", "captions": captions, "keep_audio": True, "motion_check": True,
                    "narration": {"wav": str(out_dir / "narration.wav"), "synthetic": synthetic,
                                  "engine": voice.get("engine"), "voice": voice.get("voice")}}
        (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        return result
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def self_test():
    tmp = Path(tempfile.mkdtemp(prefix="nara-narrate-selftest-"))
    cwd = os.getcwd()
    try:
        (tmp / "rec").mkdir()
        for name, secs in (("intro-1", 1.5), ("intro-2", 1.0), ("end-1", 2.0)):
            with wave.open(str(tmp / "rec" / f"{name}.wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\x00\x20" * int(22050 * secs))
        script = {"_base": str(tmp), "voice": {"engine": "recording", "dir": "rec"}, "fps": 30,
                  "scenes": [{"id": "intro", "picture": "요청과 캐시 상자",
                              "lines": [{"caption": "250ms", "spoken": "이백오십 밀리초"},
                                        {"caption": "둘", "direction": "숫자가 크게 튄다"}]},
                             {"id": "end", "lines": [{"caption": "끝"}]}]}
        os.chdir(tmp)  # a relative out-dir must still give the assembler an absolute narration path
        r = plan(script, "out")
        os.chdir(cwd)
        intro, end = r["scenes"]
        assert intro["picture"] == "요청과 캐시 상자"
        assert intro["lines"][1]["direction"] == "숫자가 크게 튄다" and "direction" not in intro["lines"][0]
        assert intro["lines"][1]["at"] == round(0.3 + 1.5 + 0.25, 3), intro["lines"][1]
        assert abs(intro["seconds"] - math.ceil((0.3 + 1.5 + 0.25 + 1.0 + 0.6) * 30) / 30) < 1e-6, intro["seconds"]
        assert abs(end["start"] - intro["seconds"]) < 1e-6 and not r["synthetic"]
        m = json.loads((tmp / "out" / "manifest.json").read_text(encoding="utf-8"))
        assert m["captions"][0]["text"] == "250ms" and m["narration"]["synthetic"] is False
        assert m["narration"]["voice"] is None, "a human recording has no synthetic speaker"
        assert Path(m["narration"]["wav"]).is_absolute() and Path(m["narration"]["wav"]).is_file()
        # each line's audio sits exactly at scene start + at, silence elsewhere
        pcm = read_pcm(tmp / "out" / "narration.wav")
        assert abs(len(pcm) / RATE - r["total"]) < 2 / RATE
        for sc in r["scenes"]:
            for l in sc["lines"]:
                s0 = int(round((sc["start"] + l["at"]) * RATE))
                assert pcm[s0 - 10] == 0 and pcm[s0 + 10] != 0, (sc["id"], l["caption"])
        gap0 = int(round((intro["lines"][0]["at"] + intro["lines"][0]["seconds"] + 0.1) * RATE))
        assert pcm[gap0] == 0, "the gap between lines must stay silent"
        heads = (tmp / "out" / "explainroo-script.md").read_text(encoding="utf-8")
        assert "## intro {min=" in heads and "transition" not in heads, heads
        assert m["keep_audio"] is True and m["motion_check"] is True
        # bad input is refused before synthesis: with Supertonic absent, a missing caption is a CheckError, not Missing
        saved = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = str(tmp / "no-cache")
        try:
            plan({"_base": str(tmp), "scenes": [{"id": "x", "lines": [{"spoken": "말만"}]}]}, tmp / "out11")
            raise AssertionError("expected a caption error before synthesis")
        except CheckError as e:
            assert "caption" in str(e), str(e)
        finally:
            if saved is None:
                os.environ.pop("XDG_CACHE_HOME")
            else:
                os.environ["XDG_CACHE_HOME"] = saved
        plan(dict(script, scenes=[dict(script["scenes"][0], transition="push"), script["scenes"][1]]), tmp / "out9")
        assert "transition=push}" in (tmp / "out9" / "explainroo-script.md").read_text(encoding="utf-8")
        try:
            plan(dict(script, scenes=[dict(script["scenes"][0], transition="spin")]), tmp / "out10")
            raise AssertionError("expected failure for an unknown transition")
        except CheckError as e:
            assert "transition" in str(e), str(e)
        # overflow names the last line and the exact excess
        over = dict(script, scenes=[{"id": "intro", "seconds": 2.0, "lines": script["scenes"][0]["lines"]}])
        try:
            plan(over, tmp / "out2")
            raise AssertionError("expected overflow failure")
        except CheckError as e:
            assert "넘습니다" in str(e) and "둘" in str(e) and "1.05초" in str(e), str(e)
        for bad, expect in [(dict(script, scenes=[script["scenes"][1], script["scenes"][1]]), "겹칩니다"),
                            (dict(script, scenes=[script["scenes"][1], dict(script["scenes"][1], id="END")]), "겹칩니다"),
                            (dict(script, scenes=[{"id": "x", "lines": [{"spoken": "말만"}]}]), "caption"),
                            (dict(script, scenes=[dict(script["scenes"][1], id="../x")]), "영문·숫자"),
                            (dict(script, scenes=[dict(script["scenes"][1], id=7)]), "영문·숫자")]:
            try:
                plan(bad, tmp / "out3")
                raise AssertionError(f"expected failure: {expect}")
            except CheckError as e:
                assert expect in str(e), str(e)
        (tmp / "rec" / "end-1.m4a").write_bytes(b"old take")
        try:
            plan(script, tmp / "out4")
            raise AssertionError("expected failure for two takes of one line")
        except CheckError as e:
            assert "여러 개" in str(e), str(e)
        if supertonic.status() == "ready":
            st = {"_base": str(tmp), "scenes": [{"id": "neural", "lines": [{"caption": "-3%로 줄었습니다.",
                                                                          "spoken": "마이너스 삼 퍼센트로 줄었습니다."}]}]}
            n = plan(st, tmp / "out7")
            assert n["voice"]["engine"] == "supertonic" and n["synthetic"], n["voice"]
            assert 0.8 < n["scenes"][0]["lines"][0]["seconds"] < 6, n["scenes"][0]["lines"][0]
            try:
                plan(dict(st, voice={"engine": "supertonic", "voice": "Z9"}), tmp / "out8")
                raise AssertionError("expected failure for an unknown Supertonic voice")
            except CheckError as e:
                assert "unknown voice" in str(e), str(e)
        if shutil.which("say"):
            say = {"_base": str(tmp), "voice": {"engine": "say", "voice": "Yuna"},
                   "scenes": [{"id": "dash", "lines": [{"caption": "-3%로 줄었습니다."}]}]}
            s = plan(say, tmp / "out5")
            assert s["synthetic"] and s["scenes"][0]["lines"][0]["seconds"] > 0.5, s
            try:
                plan(dict(say, voice={"engine": "say", "voice": "NoSuchVoice"}), tmp / "out6")
                raise AssertionError("expected Missing for an unknown voice")
            except Missing as e:
                assert "NoSuchVoice" in str(e), str(e)
        print("self-test ok")
    finally:
        os.chdir(cwd)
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
    except (CheckError, KeyError, ValueError, OSError, subprocess.CalledProcessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"total": r["total"], "scenes": [{"id": s["id"], "start": s["start"], "seconds": s["seconds"],
                                                        "at": [l["at"] for l in s["lines"]]} for s in r["scenes"]]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
