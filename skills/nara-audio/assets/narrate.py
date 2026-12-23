#!/usr/bin/env python3
"""Speak a script with one or more voices and join it into narration.wav plus the time of every line.

Usage: narrate.py script.json --out NEW_DIR | --self-test
{"lead_s": 0.3, "gap_s": 0.4, "tail_s": 0.5, "lufs": -18, "voices": {"질문": "M2", "설명": "F2"},
 "lines": [{"who": "질문", "text": "3.2GB면 충분해?", "read": "삼 점 이 기가면 충분해?", "gap_s": 0.6}]}
text is the caption, read (optional) is what the voice says, gap_s is the pause after the line.
lead_s and tail_s are the silence before and after the speech: raise them to leave room for a music intro and ending.
OUT must be a new folder inside an existing one.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from measure_audio import HOP, levels
from preflight import VOICES, env

RATE = 48_000
QUIET_DB = 40  # below the loudest hop of the line; quieter ends are trimmed


def number(item, key, default, low, high):
    value = item.get(key, default)
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{key}는 {low}에서 {high} 사이 숫자여야 합니다: {value!r}")
    return value


def known(item, allowed, name):
    if not isinstance(item, dict):
        raise ValueError(f"{name}: JSON 객체여야 합니다")
    extra = sorted(item.keys() - allowed)
    if extra:
        raise ValueError(f"{name}: 모르는 필드 {', '.join(extra)} (쓸 수 있는 것: {', '.join(sorted(allowed))})")


def load(path):
    s = json.loads(path.read_text(encoding="utf-8"))
    known(s, {"voices", "lines", "lang", "lead_s", "gap_s", "tail_s", "lufs"}, "대본")
    voices, lines = s.get("voices"), s.get("lines")
    if not isinstance(voices, dict) or not isinstance(lines, list) or not lines:
        raise ValueError("voices와 lines가 필요합니다")
    for who, voice in voices.items():
        if voice not in VOICES:
            raise ValueError(f"{who}: 없는 화자 {voice!r} (쓸 수 있는 것: {', '.join(VOICES)})")
    for key, default in (("lead_s", .3), ("gap_s", .4), ("tail_s", .5)):
        number(s, key, default, 0, 600)
    number(s, "lufs", -18, -40, -5)
    for n, line in enumerate(lines, 1):
        known(line, {"who", "text", "read", "gap_s"}, f"{n}번 줄")
        if line.get("who") not in voices:
            raise ValueError(f"{n}번 줄: who가 voices에 없습니다: {line.get('who')}")
        number(line, "gap_s", 0, 0, 600)
        for key in ("text", "read"):
            said = line.get(key, line.get("text"))
            if not isinstance(said, str) or len(said.splitlines()) != 1 or not any(c.isalnum() for c in said):
                raise ValueError(f"{n}번 줄: {key}는 읽을 글자가 있는 한 줄이어야 합니다")
    return s


def edges(db):
    """Seconds where the sound starts and ends, with a little air so consonants survive."""
    on = [i for i, v in enumerate(db) if v > max(db) - QUIET_DB]
    return max(0, on[0] * HOP - .03), min(len(db), on[-1] + 1) * HOP + .08


def schedule(lengths, lines, lead, gap):
    t, times = lead, []
    for length, line in zip(lengths, lines):
        times.append((t, t + length))
        t += length + line.get("gap_s", gap)
    return times


def speak(script, voice, picked, folder):
    text = folder / f"{voice}.txt"
    text.write_text("\n".join(script["lines"][i].get("read") or script["lines"][i]["text"] for i in picked) + "\n", encoding="utf-8")
    done = subprocess.run(["tiger-audio", "tts", "--file", str(text), "--split", "--voice", voice,
                           "--lang", script.get("lang", "ko"), "-o", str(folder / voice), "--json"],
                          stdout=subprocess.PIPE, text=True, env=env())
    if done.returncode:
        raise ValueError(f"tiger-audio 실패 (화자 {voice}): {done.stdout.strip()[-400:]}")
    files = {f["line"]: Path(f["path"]) for f in json.loads(done.stdout)["files"]}
    return {i: files[n] for n, i in enumerate(picked, 1)}


def cut(source, target_lufs):
    """Trimmed mono PCM at RATE, moved to the target loudness without clipping."""
    db, (loudness, peak), _ = levels(source)
    a, b = edges(db)
    gain = 0 if loudness is None else target_lufs - loudness
    if peak is not None:
        gain = min(gain, -1.5 - peak)
    out = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-af",
                          f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,volume={gain:.2f}dB,afade=t=in:d=0.01,aresample={RATE}",
                          "-ac", "1", "-f", "s16le", "-"], capture_output=True, check=True)
    return out.stdout


def narrate(script, out):
    lines, voices = script["lines"], script["voices"]
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".narrate-") as tmp:
        clips = {}
        for voice in dict.fromkeys(voices[line["who"]] for line in lines):
            clips.update(speak(script, voice, [i for i, line in enumerate(lines) if voices[line["who"]] == voice], Path(tmp)))
        pcm = [cut(clips[i], script.get("lufs", -18)) for i in range(len(lines))]
    times = schedule([len(p) / 2 / RATE for p in pcm], lines, script.get("lead_s", .3), script.get("gap_s", .4))
    total = times[-1][1] + script.get("tail_s", .5)
    sound = bytearray(round(total * RATE) * 2)
    for (start, _), p in zip(times, pcm):
        at = round(start * RATE) * 2
        sound[at:at + len(p)] = p
    out.mkdir()
    with wave.open(str(out / "narration.wav"), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(sound)
    receipt = {"file": str(out / "narration.wav"), "duration_s": round(len(sound) / 2 / RATE, 3), "synthetic": True,
               "engine": "supertonic", "notice": "AI 합성 음성",
               "lines": [{"n": n, "who": line["who"], "voice": voices[line["who"]], "start": round(a, 3), "end": round(b, 3),
                          "text": line["text"]} for n, (line, (a, b)) in enumerate(zip(lines, times), 1)]}
    (out / "timeline.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return receipt


def self_test():
    assert schedule([1, 2], [{"gap_s": .5}, {}], .3, .4) == [(.3, 1.3), (1.8, 3.8)]
    a, b = edges([-80] * 10 + [-20] * 5 + [-80] * 20)
    assert abs(a - .07) < 1e-9 and abs(b - .23) < 1e-9, (a, b)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "s.json"
        ok = {"who": "a", "text": "x"}
        p.write_text(json.dumps({"voices": {"a": "F2"}, "lines": [ok]}))
        assert load(p)["lines"] == [ok]
        for change, line in (({}, {"who": "b"}), ({}, {"text": "x\ny"}), ({}, {"read": "  "}), ({}, {"text": "..."}), ({}, {"text": 10}),
                             ({}, {"reed": "x"}), ({}, {"gap_s": -.5}), ({"lead_s": -1}, {}), ({"gap_s": "0.4"}, {}),
                             ({"gaps": 3}, {}), ({"voices": {"a": "../F2"}}, {})):
            bad = {"voices": {"a": "F2"}, "lines": [dict(ok, **line)], **change}
            p.write_text(json.dumps(bad))
            try:
                load(p)
            except ValueError:
                continue
            raise AssertionError(bad)
    print("ok")


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("script", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="new folder")
    args = parser.parse_args()
    out = args.out.expanduser().resolve()
    try:
        if out.exists():
            raise ValueError(f"이미 있는 폴더입니다: {out}")
        if not out.parent.is_dir():
            raise ValueError(f"윗 폴더가 없습니다: {out.parent}")
        print(json.dumps(narrate(load(args.script), out), ensure_ascii=False, indent=1))
    except (ValueError, OSError, subprocess.SubprocessError) as reason:
        parser.exit(1, f"{reason}\n")


if __name__ == "__main__":
    main()
