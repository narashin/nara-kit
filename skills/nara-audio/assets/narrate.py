#!/usr/bin/env python3
"""Speak a script with one or more voices and join it into one track, with the time of every line and subtitles.

Usage: narrate.py script.json --out NEW_DIR | --self-test
{"voices": {"질문": {"voice": "M2", "tone": "phone"}, "설명": "F2"}, "speed": 1.1, "readings": {"API": "에이피아이"},
 "lead_s": 0.3, "gap_s": 0.4, "tail_s": 0.5, "lufs": -18, "fit_s": 30,
 "lines": [{"who": "질문", "text": "3.2GB면 충분해?", "read": "삼 점 이 기가면 충분해?", "speed": 1.0, "gap_s": 0.6}]}
text is the caption, read (optional) is what the voice says, gap_s is the pause after the line.
voice, voices, speed, tone, take, readings and recordings: see voice.py --help. With one speaker, use "voice" and drop who.
lead_s and tail_s are the silence before and after the speech: raise them to leave room for a music intro and ending.
fit_s speeds every line up or down (0.9 to 1.5) until the whole track, pauses included, is that long.
Writes into NEW_DIR: narration.wav, narration.srt, timeline.json, lines/<n>.wav.
OUT must be a new folder inside an existing one.
Exit: 0 ok, 1 bad input or failed synthesis, 2 bad arguments, 3 something is not installed.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import voice
from voice import Missing, NATURAL, RATE, known, number

PAUSES = {"lead_s": .3, "gap_s": .4, "tail_s": .5}


def load(path):
    s = json.loads(path.read_text(encoding="utf-8"))
    known(s, {"voice", "voices", "speed", "lang", "readings", "lines", "lufs", "fit_s", *PAUSES}, "대본")
    for key, default in PAUSES.items():
        number(s, key, default, 0, 600)
    if "fit_s" in s:
        number(s, "fit_s", 0, 1, 3600)
    if not isinstance(s.get("lines"), list) or not s["lines"]:
        raise ValueError("lines가 필요합니다")
    for n, line in enumerate(s["lines"], 1):
        known(line, {"who", "text", "read", "gap_s", "speed", "tone", "take"}, f"{n}번 줄")
        number(line, "gap_s", 0, 0, 600)
        if isinstance(line.get("text"), str) and len(line["text"].splitlines()) != 1:
            raise ValueError(f"{n}번 줄: text는 자막 한 줄이어야 합니다")
    voice.resolve(job(s))
    return s


def job(s):
    """The part voice.py speaks: the script without its pauses."""
    kept = {k: v for k, v in s.items() if k not in PAUSES and k != "fit_s"}
    lines = [{k: v for k, v in line.items() if k != "gap_s"} for line in s["lines"]]
    return {"lufs": -18, **kept, "lines": lines}


def schedule(lengths, lines, lead, gap):
    t, times = lead, []
    for length, line in zip(lengths, lines):
        times.append((t, t + length))
        t += length + line.get("gap_s", gap)
    return times


def fit(spoken, pauses, target):
    """The ratio that brings each line's speed to where pauses + speech = target.

    All speeds change by one ratio; a line stops at the natural range and the others make up the rest.
    """
    first = [x["speed"] for x in spoken]
    # A line the script put outside the natural range is not pushed further.
    limits = [(min(NATURAL[0], v), max(NATURAL[1], v)) for v in first]

    def ratios(change):
        return [min(high, max(low, v * change)) / v for v, (low, high) in zip(first, limits)]

    def length(change):
        return pauses + sum(x["seconds"] / r for x, r in zip(spoken, ratios(change)))

    slow, fast = .3, 3.0
    longest, shortest = length(slow), length(fast)
    if not shortest <= target <= longest:
        advice = (f"쉬는 시간(gap_s, lead_s, tail_s)을 모두 합쳐 {target - longest:.1f}초 넘게 늘리세요" if target > longest
                  else f"문장이나 쉬는 시간을 {shortest - target:.1f}초 넘게 줄이세요")
        raise ValueError(f"{target:g}초에 맞출 수 없습니다. 자연스러운 빠르기({NATURAL[0]}~{NATURAL[1]})로 되는 길이는 "
                         f"{math.ceil(shortest * 10) / 10:.1f}~{math.floor(longest * 10) / 10:.1f}초입니다. {advice}")
    for _ in range(40):
        middle = (slow + fast) / 2
        slow, fast = (middle, fast) if length(middle) > target else (slow, middle)
    return ratios(slow)


def srt(lines):
    def stamp(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{x['n']}\n{stamp(x['start'])} --> {stamp(x['end'])}\n{x['text']}\n" for x in lines)


def narrate(script, out, base):
    lines = script["lines"]
    lead, gap, tail = (script.get(k, d) for k, d in PAUSES.items())
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".narrate-") as tmp:
        work = Path(tmp) / "out"
        spoken = voice.make(job(script), work / "lines", base)
        if "fit_s" in script:
            pauses = lead + tail + sum(line.get("gap_s", gap) for line in lines[:-1])
            spoken = [voice.stretch(x, r) for x, r in zip(spoken, fit(spoken, pauses, script["fit_s"]))]
            for x, notes in zip(spoken, voice.review(spoken)):
                x["warnings"] = notes
        times = schedule([x["seconds"] for x in spoken], lines, lead, gap)
        if "fit_s" in script:  # only the rounding of a few milliseconds is left
            tail = max(0, script["fit_s"] - times[-1][1])
        sound = bytearray(round((times[-1][1] + tail) * RATE) * 2)
        for (start, _), x in zip(times, spoken):
            with wave.open(x["wav"]) as w:
                pcm = w.readframes(w.getnframes())
            at = round(start * RATE) * 2
            sound[at:at + len(pcm)] = pcm
        with wave.open(str(work / "narration.wav"), "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", ""))
            w.writeframes(sound)
        synthetic = any(x["synthetic"] for x in spoken)
        receipt = {"file": str(out / "narration.wav"), "duration_s": round(len(sound) / 2 / RATE, 3), "synthetic": synthetic,
                   "notice": "AI 합성 음성" if synthetic else None,
                   "lines": [{"n": n, "who": x["who"], "engine": x["engine"], "voice": x["voice"], "speed": round(x["speed"], 3),
                              "start": round(a, 3), "end": round(b, 3), "text": x["text"], "wav": f"lines/{Path(x['wav']).name}",
                              "heard": x["heard"], "warnings": x["warnings"]} for n, (x, (a, b)) in enumerate(zip(spoken, times), 1)]}
        (work / "timeline.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (work / "narration.srt").write_text(srt(receipt["lines"]), encoding="utf-8")
        work.rename(out)
    return receipt


def self_test():
    assert schedule([1, 2], [{"gap_s": .5}, {}], .3, .4) == [(.3, 1.3), (1.8, 3.8)]
    assert srt([{"n": 1, "start": 3661.5, "end": 3662, "text": "가"}]) == "1\n01:01:01,500 --> 01:01:02,000\n가\n"

    two = [{"speed": 1.0, "seconds": 6}, {"speed": 1.4, "seconds": 6 / 1.4}]
    for target in (10, 12, 14, 15.3):
        assert abs(2 + sum(x["seconds"] / r for x, r in zip(two, fit(two, 2, target))) - target) < .01, target
    first, second = fit(two, 2, 14.2)
    assert abs(first - .9) < 1e-9 and .9 / 1.4 < second < .9, "a line stops at the natural range while the other keeps slowing"
    for target, advice in ((1, "줄이세요"), (5, "줄이세요"), (30, "늘리세요")):
        try:
            fit(two, 2, target)
            raise AssertionError(target)
        except ValueError as e:
            assert "10.0~15.3초" in str(e) and advice in str(e), e
    with tempfile.TemporaryDirectory() as tmp:
        p, ok = Path(tmp) / "s.json", {"who": "a", "text": "x"}
        p.write_text(json.dumps({"voices": {"a": "F2"}, "lines": [ok]}))
        assert load(p)["lines"] == [ok]
        for change, line in (({}, {"who": "b"}), ({}, {"gap_s": -.5}), ({}, {"name": "x"}), ({}, {"text": "x\ny"}), ({"lead_s": -1}, {}), ({"gap_s": "0.4"}, {}),
                             ({"fit_s": 0}, {}), ({"gaps": 3}, {}), ({"voices": {"a": "../F2"}}, {}), ({"lines": []}, {})):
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
        print(json.dumps(narrate(load(args.script), out, args.script.resolve().parent), ensure_ascii=False, indent=1))
    except Missing as reason:
        parser.exit(3, f"준비 안 됨: {reason}\n")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as reason:
        parser.exit(1, f"{reason}\n")


if __name__ == "__main__":
    main()
