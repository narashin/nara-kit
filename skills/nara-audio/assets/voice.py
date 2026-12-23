#!/usr/bin/env python3
"""Speak each line into its own WAV and measure it. narrate.py and nara-video both get their voices here.

Usage: voice.py <job.json | - for stdin> --out <dir> | --self-test
{"voice": "F2", "voices": {"질문": {"voice": "M2", "speed": 1.0, "tone": "phone"}}, "speed": 1.05, "lufs": -18,
 "readings": {"API": "에이피아이"},
 "lines": [{"name": "intro-1", "who": "질문", "text": "3.2GB면 충분해?", "read": "삼 점 이 기가면 충분해?"}]}
voice, and each entry of voices, is a speaker name (F1-F5, M1-M5) or {"engine", "voice", "speed", "tone", "lang", "dir"}.
  engine: supertonic (default) | say (macOS) | recording (a person's files: <dir>/<line name>.wav|m4a|mp3|aiff|flac)
Relative dirs start at the job file, or at the working folder for stdin. A line may set speed, tone, take. Speed: the line, then its speaker, then voice, then the job, then 1.05 (say, recording: 1).
take 2, 3... reads the same line differently. tone: phone | pa. lufs also trims the ends and matches loudness across lines.
Writes <dir>/<name>.wav (48 kHz mono) and prints JSON: name, wav, seconds, engine, voice, speed, synthetic, warnings.
Exit: 0 ok, 1 bad input or failed synthesis, 2 bad arguments, 3 something is not installed.
"""
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import supertonic
from measure_audio import HOP, levels
from supertonic import Missing, VOICES

RATE = 48_000
QUIET_DB = 40  # below the loudest hop of the line; quieter ends are trimmed
SPEED_MIN, SPEED_MAX = 0.7, 2.0
NATURAL = (0.9, 1.5)  # the range Supertonic's own guide recommends (py/README.md at the pinned revision)
ENGINES = ("supertonic", "say", "recording")
TONES = {"phone": "highpass=f=300,highpass=f=300,lowpass=f=3400,lowpass=f=3400,acompressor=threshold=-24dB:ratio=4",
         "pa": "highpass=f=350,lowpass=f=5500,aecho=0.8:0.6:90|180:0.25|0.12"}
RECORDED = (".wav", ".m4a", ".mp3", ".aiff", ".flac")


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


def speaker(raw, name):
    spec = {"voice": raw} if isinstance(raw, str) else raw
    known(spec, {"engine", "voice", "speed", "tone", "lang", "dir"}, name)
    spec = dict(spec, engine=spec.get("engine", "supertonic"))
    if spec["engine"] not in ENGINES:
        raise ValueError(f"{name}: engine은 {', '.join(ENGINES)} 중 하나입니다: {spec['engine']!r}")
    if spec["engine"] == "supertonic" and spec.setdefault("voice", "F2") not in VOICES:
        raise ValueError(f"{name}: 없는 화자 {spec['voice']!r} (쓸 수 있는 것: {', '.join(VOICES)})")
    if spec["engine"] == "say":
        spec.setdefault("voice", "Yuna")
    if spec["engine"] == "recording" and not isinstance(spec.get("dir"), str):
        raise ValueError(f"{name}: recording에는 녹음 폴더 dir이 필요합니다")
    return spec


def pronounce(line, readings):
    """What the voice says: read as given, otherwise text with the reading list applied to whole words."""
    if line.get("read"):
        return line["read"]
    if not readings:
        return line["text"]
    keys = "|".join(re.escape(k) for k in sorted(readings, key=len, reverse=True))
    return re.sub(rf"(?<![A-Za-z0-9])(?:{keys})(?![A-Za-z0-9])", lambda m: readings[m[0]], line["text"])


def resolve(job):
    """Every line with its speaker's settings applied. Raises ValueError on anything unusable, before any synthesis."""
    known(job, {"voice", "voices", "speed", "lang", "readings", "lufs", "lines"}, "대본")
    base = speaker(job.get("voice", {}), "voice")
    if not isinstance(job.get("voices", {}), dict):
        raise ValueError("voices는 {이름: 화자} 객체여야 합니다")
    cast = {who: speaker(raw, who) for who, raw in job.get("voices", {}).items()}
    readings = job.get("readings", {})
    if not isinstance(readings, dict) or not all(k and isinstance(v, str) and v.strip() for k, v in readings.items()):
        raise ValueError("readings는 {원래 표기: 읽는 말} 객체여야 합니다")
    if "lufs" in job:
        number(job, "lufs", -18, -40, -5)
    if not isinstance(job.get("lines"), list) or not job["lines"]:
        raise ValueError("lines가 필요합니다")
    done, names = [], set()
    for n, line in enumerate(job["lines"], 1):
        known(line, {"name", "who", "text", "read", "speed", "tone", "take"}, f"{n}번 줄")
        name, who = line.get("name", f"{n:02d}"), line.get("who")
        # Case-insensitive: on a default macOS disk "A.wav" and "a.wav" are the same file.
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(name)) or name.casefold() in names:
            raise ValueError(f"{n}번 줄: name은 겹치지 않는 영문·숫자·_·-입니다: {name!r}")
        names.add(name.casefold())
        if who is not None and who not in cast:
            raise ValueError(f"{n}번 줄: who가 voices에 없습니다: {who}")
        if who is None and cast and "voice" not in job:
            raise ValueError(f"{n}번 줄: who가 없습니다 (voices: {', '.join(cast)})")
        for key in ("text", "read"):
            said = line.get(key, line.get("text"))
            if not isinstance(said, str) or len(said.splitlines()) != 1 or not any(c.isalnum() for c in said):
                raise ValueError(f"{n}번 줄: {key}는 읽을 글자가 있는 한 줄이어야 합니다")
        spec = cast[who] if who is not None else base
        natural = 1.05 if spec["engine"] == "supertonic" else 1.0
        inherited = [s["speed"] for s in (line, spec, base, job) if "speed" in s]
        speed = number({"speed": (inherited or [natural])[0]}, "speed", natural, SPEED_MIN, SPEED_MAX)
        tone, take = line.get("tone", spec.get("tone")), line.get("take", 1)
        if tone is not None and tone not in TONES:
            raise ValueError(f"{n}번 줄: tone은 {', '.join(TONES)} 중 하나입니다: {tone!r}")
        if type(take) is not int or not 1 <= take <= 99:
            raise ValueError(f"{n}번 줄: take는 1에서 99 사이 정수입니다: {take!r}")
        if take > 1 and spec["engine"] != "supertonic":
            raise ValueError(f"{n}번 줄: take는 supertonic에서만 됩니다")
        done.append({"name": name, "who": who, "text": line["text"], "said": pronounce(line, readings), "engine": spec["engine"],
                     "voice": spec.get("voice"), "speed": round(speed, 3), "tone": tone, "take": take,
                     "lang": spec.get("lang", base.get("lang", job.get("lang", "ko"))), "dir": spec.get("dir")})
    return done


def ffmpeg(*args):
    try:
        return subprocess.run(["ffmpeg", "-y", "-v", "error", "-nostdin", *map(str, args)], check=True, capture_output=True)
    except FileNotFoundError:
        raise Missing("ffmpeg가 없습니다. 설치: brew install ffmpeg")
    except subprocess.CalledProcessError as e:
        raise ValueError(f"ffmpeg 실패: {e.stderr.decode(errors='replace').strip()[-300:]}")


def say(lines, folder):
    if not shutil.which("say"):
        raise Missing('macOS `say`가 없습니다. 녹음 파일을 쓰려면 engine을 "recording"으로 두세요.')
    listed = subprocess.run(["say", "-v", "?"], check=True, capture_output=True, text=True).stdout
    # `say -v <unknown>` silently falls back to the default voice, so check the list first.
    names = [row.split("  ")[0].strip() for row in listed.splitlines()]
    for line in lines:
        if not any(n == line["voice"] or n.startswith(line["voice"] + " (") for n in names):
            raise Missing(f"macOS 음성 \"{line['voice']}\"이 없습니다. 시스템 설정 > 손쉬운 사용 > 읽기 및 말하기에서 받거나 "
                          'engine을 "recording"으로 두세요.')
        # `--` keeps a line that starts with "-" (e.g. "-3%로") from being read as a say option.
        subprocess.run(["say", "-v", line["voice"], "-o", str(folder / f"{line['name']}.aiff"), "--", line["said"]], check=True)


def recorded(line, base):
    folder = (base / line["dir"]).resolve()
    found = [p for p in (folder / f"{line['name']}{ext}" for ext in RECORDED) if p.is_file()]
    if not found:
        raise ValueError(f"녹음 파일이 없습니다: {folder / line['name']}.(wav|m4a|mp3|aiff|flac)")
    if len(found) > 1:
        raise ValueError(f"같은 줄의 녹음 파일이 여러 개입니다. 하나만 남기세요: {', '.join(p.name for p in found)}")
    return found[0]


def edges(db):
    """Seconds where the sound starts and ends, with a little air so consonants survive."""
    on = [i for i, v in enumerate(db) if v > max(db) - QUIET_DB]
    return max(0, on[0] * HOP - .03), min(len(db), on[-1] + 1) * HOP + .08


def finish(source, dst, line, lufs, stage):
    """Tempo and tone, then (with lufs) trimmed ends and matched loudness, peaks held at -2 dB."""
    # Supertonic already spoke at its speed; other sources are stretched here with their pitch kept.
    chain = [f"atempo={line['speed']}"] if line["engine"] != "supertonic" and line["speed"] != 1 else []
    chain += [TONES[line["tone"]]] if line["tone"] else []
    if lufs is not None:
        shaped = stage / f"{line['name']}.shaped.wav"
        ffmpeg("-i", source, "-af", ",".join(chain) or "anull", "-ar", RATE, "-ac", 1, "-c:a", "pcm_f32le", shaped)
        db, (loudness, peak), _ = levels(shaped)
        a, b = edges(db)
        gain = 0 if loudness is None else lufs - loudness
        if peak is not None:
            gain = min(gain, 6 - 2 - peak)  # the limiter below may shave at most 6 dB
        source, chain = shaped, [f"atrim={a:.3f}:{b:.3f}", "asetpts=PTS-STARTPTS", f"volume={gain:.2f}dB",
                                 "alimiter=limit=-2dB:level=false:latency=true", "afade=t=in:d=0.01"]
    ffmpeg("-i", source, "-af", ",".join(chain) or "anull", "-ar", RATE, "-ac", 1, "-c:a", "pcm_s16le", dst)
    with wave.open(str(dst)) as w:
        return w.getnframes() / RATE


def review(lines):
    """Things a person should listen for. The agent cannot hear, so a line that ran oddly long or short is the best hint."""
    notes, pace = [[] for _ in lines], {}
    for i, line in enumerate(lines):
        if line["engine"] == "recording":
            continue
        if not NATURAL[0] <= line["speed"] <= NATURAL[1]:
            notes[i].append(f"빠르기 {line['speed']}은 자연스러운 범위({NATURAL[0]}~{NATURAL[1]}) 밖")
        raw = re.findall(r"[A-Za-z0-9]+", line["said"]) if line["lang"] == "ko" else []
        if raw:
            notes[i].append(f"숫자·영문을 그대로 읽힘: {', '.join(raw)} (read나 readings에 읽는 말을 적기)")
        syllables = len(re.findall(r"[가-힣]", line["said"]))
        if syllables >= 8 and not raw:
            pace[i] = syllables / line["seconds"] / line["speed"]
    if len(pace) >= 3:
        usual = statistics.median(pace.values())
        for i, v in pace.items():
            if not 1 / 1.4 <= v / usual <= 1.4:
                notes[i].append(f"다른 줄보다 {'빨리' if v > usual else '느리게'} 나옴(같은 빠르기에서 {v / usual:.1f}배). 빠지거나 되풀이된 말이 없는지 듣고, 이상하면 take를 바꾸기")
    return notes


def make(job, out, base=Path(".")):
    lines, out = resolve(job), Path(out)
    files = {line["name"]: recorded(line, base) for line in lines if line["engine"] == "recording"}
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="nara-voice-") as tmp:
        stage = Path(tmp)
        neural = [line for line in lines if line["engine"] == "supertonic"]
        if neural:
            supertonic.run_synth([{"name": x["name"], "text": x["said"], **{k: x[k] for k in ("voice", "speed", "lang", "take")}}
                                  for x in neural], stage)
            files.update({x["name"]: stage / f"{x['name']}.wav" for x in neural})
        spoken = [line for line in lines if line["engine"] == "say"]
        if spoken:
            say(spoken, stage)
            files.update({x["name"]: stage / f"{x['name']}.aiff" for x in spoken})
        for line in lines:
            line["wav"] = str((out / f"{line['name']}.wav").resolve())
            line["seconds"] = round(finish(files[line["name"]], line["wav"], line, job.get("lufs"), stage), 3)
            line["synthetic"] = line["engine"] != "recording"
    for line, notes in zip(lines, review(lines)):
        line["warnings"] = notes
        del line["dir"]
    return lines


def self_test():
    a, b = edges([-80] * 10 + [-20] * 5 + [-80] * 20)
    assert abs(a - .07) < 1e-9 and abs(b - .23) < 1e-9, (a, b)
    ok = {"text": "x"}
    # speed: line, speaker, voice, job, default
    job = {"voice": {"speed": 1.1}, "voices": {"q": {"voice": "M2", "speed": 1.2}, "a": "F1"}, "speed": 1.3,
           "lines": [dict(ok, who="q", speed=1.4), dict(ok, who="q"), dict(ok, who="a"), ok]}
    assert [x["speed"] for x in resolve(job)] == [1.4, 1.2, 1.1, 1.1]
    assert [x["voice"] for x in resolve(job)] == ["M2", "M2", "F1", "F2"]
    assert resolve({"speed": 1.3, "lines": [ok]})[0]["speed"] == 1.3
    assert resolve({"voice": {"engine": "say"}, "lines": [ok]})[0]["speed"] == 1.0
    words = {"API": "에이피아이", "API 키": "에이피아이 열쇠"}
    assert pronounce({"text": "API가 API 키를, RAPID"}, words) == "에이피아이가 에이피아이 열쇠를, RAPID"
    assert pronounce({"text": "API", "read": "그대로"}, words) == "그대로"
    for change, line in (({}, {"who": "b"}), ({}, {"text": "x\ny"}), ({}, {"read": "  "}), ({}, {"text": "..."}), ({}, {"text": 10}),
                         ({}, {"reed": "x"}), ({}, {"speed": 3}), ({}, {"speed": "1"}), ({}, {"tone": "radio"}), ({}, {"take": 0}),
                         ({}, {"name": "../a"}), ({"gaps": 3}, {}), ({"voice": "../F2"}, {}), ({"voices": {"a": "F2"}}, {}),
                         ({"voice": {"engine": "recording"}}, {}), ({"voice": {"engine": "x"}}, {}), ({"readings": {"a": 1}}, {}),
                         ({"lines": [dict(ok, name="A"), dict(ok, name="a")]}, {})):
        bad = {"lines": [dict(ok, **line)], **change}
        if "who" in line:
            bad["voices"] = {"a": "F2"}
        try:
            resolve(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    even = {"engine": "supertonic", "speed": 1.0, "lang": "ko", "said": "가나다라마바사아자차", "seconds": 1.5}
    assert review([even] * 3) == [[], [], []]
    assert "느리게" in review([even, even, even, dict(even, seconds=3.0)])[3][0]
    assert "그대로" in review([dict(even, said="3개")])[0][0] and "범위" in review([dict(even, speed=1.8)])[0][0]
    if not shutil.which("ffmpeg"):
        return print("ok (sound skipped: no ffmpeg)")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "rec").mkdir()
        ffmpeg("-f", "lavfi", "-i", "sine=f=1000:d=2", tmp / "rec/a.wav")
        ffmpeg("-f", "lavfi", "-i", "sine=f=100:d=2", tmp / "rec/b.wav")
        person = {"voice": {"engine": "recording", "dir": "rec"}, "lines": [dict(ok, name="a"), dict(ok, name="b", tone="phone")]}
        plain = make(person, tmp / "one", tmp)
        assert plain[0]["seconds"] == 2.0 and not plain[0]["synthetic"], plain
        loud = [levels(Path(x["wav"]))[1][1] for x in plain]
        assert loud[1] < loud[0] - 20, f"phone must remove a 100 Hz tone: {loud}"
        person["lines"] = [dict(ok, name="a", speed=1.25)]
        fast = make(dict(person, lufs=-18), tmp / "two", tmp)[0]
        assert abs(fast["seconds"] - 1.6) < .15, fast
        assert abs(levels(Path(fast["wav"]))[1][0] + 18) < 1, "lufs must be matched"
        (tmp / "rec/a.m4a").write_bytes(b"old take")
        for name, expect in (("a", "여러 개"), ("c", "없습니다")):
            try:
                make(dict(person, lines=[dict(ok, name=name)]), tmp / "three", tmp)
                raise AssertionError(expect)
            except ValueError as e:
                assert expect in str(e), e
        if shutil.which("say"):
            dash = make({"voice": {"engine": "say"}, "lines": [{"text": "-3%로 줄었습니다."}]}, tmp / "four")
            assert dash[0]["seconds"] > .5 and dash[0]["synthetic"], dash
            try:
                make({"voice": {"engine": "say", "voice": "NoSuchVoice"}, "lines": [ok]}, tmp / "four")
                raise AssertionError("expected Missing for an unknown macOS voice")
            except Missing as e:
                assert "NoSuchVoice" in str(e), e
    print("ok")


def main(argv):
    if argv[1:] == ["--self-test"]:
        return self_test()
    if set(argv[1:]) & {"-h", "--help"}:
        return print(__doc__)
    if len(argv) != 4 or argv[2] != "--out":
        print(__doc__, file=sys.stderr)
        return 2
    try:
        path = None if argv[1] == "-" else Path(argv[1]).resolve()
        job = json.loads(path.read_text(encoding="utf-8") if path else sys.stdin.buffer.read().decode())
        print(json.dumps(make(job, argv[3], path.parent if path else Path.cwd()), ensure_ascii=False))
    except Missing as e:
        print(f"준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
