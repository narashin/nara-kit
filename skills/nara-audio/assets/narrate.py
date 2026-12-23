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
    voice.resolve(job(s))
    return s


def job(s, speeds=None):
    """The part voice.py speaks: the script without its pauses, with speeds replacing its own when given."""
    kept = {k: v for k, v in s.items() if k not in PAUSES and k != "fit_s"}
    lines = [{k: v for k, v in line.items() if k != "gap_s"} for line in s["lines"]]
    if speeds:
        lines = [dict(line, speed=v) for line, v in zip(lines, speeds)]
    return {"lufs": -18, **kept, "lines": lines}


def schedule(lengths, lines, lead, gap):
    t, times = lead, []
    for length, line in zip(lengths, lines):
        times.append((t, t + length))
        t += length + line.get("gap_s", gap)
    return times


def fit(speak, pauses, target):
    """Speak, then change every speed by one ratio until pauses + speech is target. Pauses stay as written.

    A line stops at the natural range and the others make up the rest; a line the script put outside it is not pushed further.
    """
    spoken = speak(None)
    first = [x["speed"] for x in spoken]
    limits = [(min(NATURAL[0], v), max(NATURAL[1], v)) for v in first]

    def scaled(ratio):
        return [round(min(high, max(low, v * ratio)), 3) for v, (low, high) in zip(first, limits)]

    def length(speeds):
        return pauses + sum(x["seconds"] * x["speed"] / v for x, v in zip(spoken, speeds))

    for _ in range(3):
        if abs(pauses + sum(x["seconds"] for x in spoken) - target) <= max(.1, target * .01):
            break
        slow, fast = .3, 3.0
        longest, shortest = length(scaled(slow)), length(scaled(fast))
        if not shortest <= target <= longest:
            raise ValueError(f"{target:g}초에 맞출 수 없습니다. 자연스러운 빠르기({NATURAL[0]}~{NATURAL[1]})로 되는 길이는 약 "
                             f"{shortest:.1f}~{longest:.1f}초입니다. 문장이나 쉬는 시간을 고치세요")
        for _ in range(30):
            middle = (slow + fast) / 2
            slow, fast = (middle, fast) if length(scaled(middle)) > target else (slow, middle)
        spoken = speak(scaled(slow))
    return spoken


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

        def speak(speeds):
            return voice.make(job(script, speeds), work / "lines", base)

        pauses = lead + tail + sum(line.get("gap_s", gap) for line in lines[:-1])
        spoken = fit(speak, pauses, script["fit_s"]) if "fit_s" in script else speak(None)
        times = schedule([x["seconds"] for x in spoken], lines, lead, gap)
        if "fit_s" in script:  # re-spoken lines land within about 1 %; the closing silence takes the rest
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
                   "lines": [{"n": n, "who": x["who"], "engine": x["engine"], "voice": x["voice"], "speed": x["speed"],
                              "start": round(a, 3), "end": round(b, 3), "text": x["text"], "wav": f"lines/{Path(x['wav']).name}",
                              "warnings": x["warnings"]} for n, (x, (a, b)) in enumerate(zip(spoken, times), 1)]}
        (work / "timeline.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (work / "narration.srt").write_text(srt(receipt["lines"]), encoding="utf-8")
        work.rename(out)
    return receipt


def self_test():
    assert schedule([1, 2], [{"gap_s": .5}, {}], .3, .4) == [(.3, 1.3), (1.8, 3.8)]
    assert srt([{"n": 1, "start": 3661.5, "end": 3662, "text": "가"}]) == "1\n01:01:01,500 --> 01:01:02,000\n가\n"

    def speak(speeds):  # each line has .1 s that no speed shrinks
        return [{"speed": v, "seconds": 5.9 / v + .1} for v in speeds or (1.0, 1.4)]
    for target in (10.5, 12, 14):
        done = fit(speak, 2, target)
        assert abs(2 + sum(x["seconds"] for x in done) - target) <= .15, (target, done)
        assert all(.9 <= x["speed"] <= 1.5 for x in done), done
    assert fit(speak, 2, 14.2)[0]["speed"] == .9, "a line stops at the natural range while the other keeps slowing"
    for target in (1, 5, 30):
        try:
            fit(speak, 2, target)
            raise AssertionError(target)
        except ValueError as e:
            assert "맞출 수 없습니다" in str(e), e
    with tempfile.TemporaryDirectory() as tmp:
        p, ok = Path(tmp) / "s.json", {"who": "a", "text": "x"}
        p.write_text(json.dumps({"voices": {"a": "F2"}, "lines": [ok]}))
        assert load(p)["lines"] == [ok]
        for change, line in (({}, {"who": "b"}), ({}, {"gap_s": -.5}), ({}, {"name": "x"}), ({"lead_s": -1}, {}), ({"gap_s": "0.4"}, {}),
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
