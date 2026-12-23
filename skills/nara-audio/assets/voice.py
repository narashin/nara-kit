#!/usr/bin/env python3
"""Speak each line into its own WAV and measure it. narrate.py and nara-video both get their voices here.

Usage: voice.py <job.json | - for stdin> --out <dir> | --self-test
{"voice": "F2", "voices": {"질문": {"voice": "M2", "speed": 1.0, "tone": "phone"}}, "speed": 1.05, "lufs": -18,
 "readings": {"API": "에이피아이"},
 "lines": [{"name": "intro-1", "who": "질문", "text": "3.2GB면 충분해?", "read": "삼 점 이 기가면 충분해?"}]}
voice, and each entry of voices, is a speaker name (F1-F5, M1-M5) or {"engine", "voice", "speed", "tone", "lang", "dir"}.
  engine: supertonic (default) | say (macOS) | recording (a person's files: <dir>/<line name>.wav|m4a|mp3|aiff|flac)
Relative dirs start at the job file, or at the working folder for stdin. A line may set speed, tone, take. Speed: the line, then its speaker, then voice, then the job, then 1.05.
A recording or say changes speed only when its own line or speaker entry says so.
take 2, 3... reads the same line differently. tone: phone | pa. lufs also trims the ends and matches loudness across lines.
Writes <dir>/<name>.wav (48 kHz mono) and prints JSON: name, wav, seconds, engine, voice, speed, synthetic, heard, warnings.
heard is what this Mac's own speech recognition made of the line (Korean, macOS 26 with Xcode tools; otherwise null).
Exit: 0 ok, 1 bad input or failed synthesis, 2 bad arguments, 3 something is not installed.
"""
import difflib
import hashlib
import json
import platform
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
from supertonic import LANGS, Missing, VOICES

RATE = 48_000
QUIET_DB = 40  # below the loudest hop of the line; quieter ends are trimmed
SPEED_MIN, SPEED_MAX = 0.7, 2.0
NATURAL = (0.9, 1.5)
# Above this the model drops words. Korean, 10 lines x 3 voices x 2 takes, transcribed (2026-12-23): lines lost or cut were
# 0/60 at 0.95 and 1.05, 1/60 at 1.15, 8/60 at 1.3, 40/60 at 1.5. Faster speech is this take shortened with its pitch kept.
MODEL_MAX = 1.15
ENGINES = ("supertonic", "say", "recording")
TONES = {"phone": "highpass=f=300,highpass=f=300,lowpass=f=3400,lowpass=f=3400,acompressor=threshold=-24dB:ratio=4",
         "pa": "highpass=f=350,lowpass=f=5500,aecho=0.8:0.6:90|180:0.25|0.12"}
RECORDED = (".wav", ".m4a", ".mp3", ".aiff", ".flac")


LETTER = r"[^\W가-힣]"  # any letter or digit but Hangul, which attaches to a word ("API가")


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
    if spec["engine"] == "say" and not isinstance(spec.setdefault("voice", "Yuna"), str):
        raise ValueError(f"{name}: voice는 macOS 음성 이름이어야 합니다: {spec['voice']!r}")
    if spec["engine"] == "recording" and not isinstance(spec.get("dir"), str):
        raise ValueError(f"{name}: recording에는 녹음 폴더 dir이 필요합니다")
    return spec


def pronounce(line, readings):
    """What the voice says: read as given, otherwise text with the reading list applied.

    A key matches whole Latin words and numbers ("API" in "API가", not in "RAPID"; "3" not in "13.3").
    """
    if line.get("read"):
        return line["read"]
    if not readings:
        return line["text"]
    keys = "|".join(re.escape(k) for k in sorted(readings, key=len, reverse=True))
    return re.sub(rf"(?<!{LETTER})(?<!\d[.,])(?:{keys})(?!{LETTER})(?![.,]\d)", lambda m: readings[m[0]], line["text"])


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
    # Where a Hangul word ends cannot be told ("이" in "종이", "3개" in "3개월"), so it is refused rather than guessed.
    plain = [k for k in readings if re.match("[가-힣]", k) or re.search("[가-힣]$", k)]
    if plain:
        raise ValueError(f"readings에는 영문·숫자로 시작하고 끝나는 낱말만 적습니다. 나머지는 그 줄의 read에 적으세요: {', '.join(plain)}")
    if "lufs" in job:
        number(job, "lufs", -18, -40, -5)
    if not isinstance(job.get("lines"), list) or not job["lines"]:
        raise ValueError("lines가 필요합니다")
    done, names = [], set()
    for n, line in enumerate(job["lines"], 1):
        known(line, {"name", "who", "text", "read", "speed", "tone", "take"}, f"{n}번 줄")
        name, who = line.get("name", f"{n:02d}"), line.get("who")
        # Case-insensitive: on a default macOS disk "A.wav" and "a.wav" are the same file.
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name) or name.casefold() in names:
            raise ValueError(f"{n}번 줄: name은 겹치지 않는 영문·숫자·_·-입니다: {name!r}")
        names.add(name.casefold())
        if who is not None and (not isinstance(who, str) or who not in cast):
            raise ValueError(f"{n}번 줄: who가 voices에 없습니다: {who}")
        if who is None and cast and "voice" not in job:
            raise ValueError(f"{n}번 줄: who가 없습니다 (voices: {', '.join(cast)})")
        for key in ("text", "read"):
            if not isinstance(line.get(key, ""), str):
                raise ValueError(f"{n}번 줄: {key}는 문장이어야 합니다: {line[key]!r}")
        said = pronounce(line, readings) if "text" in line else ""
        if not any(c.isalnum() for c in said):
            raise ValueError(f"{n}번 줄: 읽을 글자가 없습니다")
        spec = cast[who] if who is not None else base
        natural = 1.05 if spec["engine"] == "supertonic" else 1.0
        given = (line, spec, base, job) if spec["engine"] == "supertonic" else (line, spec)
        inherited = [s["speed"] for s in given if "speed" in s]
        speed = number({"speed": (inherited or [natural])[0]}, "speed", natural, SPEED_MIN, SPEED_MAX)
        tone, take = line.get("tone", spec.get("tone")), line.get("take", 1)
        lang = spec.get("lang", base.get("lang", job.get("lang", "ko")))
        if lang not in LANGS:
            raise ValueError(f"{n}번 줄: 없는 언어 {lang!r} (쓸 수 있는 것: {', '.join(LANGS)})")
        if tone is not None and tone not in list(TONES):
            raise ValueError(f"{n}번 줄: tone은 {', '.join(TONES)} 중 하나입니다: {tone!r}")
        if type(take) is not int or not 1 <= take <= 99:
            raise ValueError(f"{n}번 줄: take는 1에서 99 사이 정수입니다: {take!r}")
        if take > 1 and spec["engine"] != "supertonic":
            raise ValueError(f"{n}번 줄: take는 supertonic에서만 됩니다")
        done.append({"name": name, "who": who, "text": line["text"], "said": said, "engine": spec["engine"],
                     "voice": spec.get("voice"), "speed": speed, "tone": tone, "take": take,
                     "lang": lang, "dir": spec.get("dir")})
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


def tempo(ratio):
    """ffmpeg filters that change speed and keep pitch. One atempo cannot go below half speed."""
    return [f"atempo={ratio:.6f}"] if ratio >= .5 else [f"atempo={ratio ** .5:.6f}"] * 2


def finish(source, dst, line, lufs, stage):
    """Tempo and tone, then (with lufs) trimmed ends and matched loudness, peaks held at -2 dB."""
    # Supertonic already spoke at up to MODEL_MAX; the rest, and other sources, are stretched here with their pitch kept.
    ratio = line["speed"] / (min(line["speed"], MODEL_MAX) if line["engine"] == "supertonic" else 1)
    chain = tempo(ratio) if ratio != 1 else []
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


def letters(text):
    return re.sub(r"[^가-힣a-z0-9]", "", text.lower())


def missing(line):
    """What the transcript lacks: the longest run of script letters with nothing in its place, and the overall match."""
    heard = letters(line["heard"])
    # The caption and the reading spell numbers differently, and the transcript may follow either.
    match, best = max(((m.ratio(), m) for m in (difflib.SequenceMatcher(None, letters(line[k]), heard, autojunk=False)
                                                for k in ("said", "text"))), key=lambda x: x[0])
    lost = max((best.a[a:b] for op, a, b, _, _ in best.get_opcodes() if op == "delete"), key=len, default="")
    return match, lost


def transcribe(paths):
    """What this Mac hears in each file, or None for all of them when it cannot listen. Optional, so it never fails a run."""
    if platform.system() != "Darwin" or int(platform.mac_ver()[0].split(".")[0] or 0) < 26 or not paths:
        return [None] * len(paths)
    source = Path(__file__).resolve().with_name("transcribe.swift")
    tool = Path.home() / ".cache/nara-audio" / f"transcribe-{hashlib.sha256(source.read_bytes()).hexdigest()[:12]}"
    try:
        if not tool.is_file():
            subprocess.run(["xcode-select", "-p"], check=True, capture_output=True)  # swiftc alone would pop up an install dialog
            tool.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=tool.parent) as tmp:
                subprocess.run(["swiftc", "-parse-as-library", "-O", str(source), "-o", f"{tmp}/tool"], check=True,
                               capture_output=True, timeout=180)
                Path(f"{tmp}/tool").replace(tool)
        done = subprocess.run([str(tool), *map(str, paths)], check=True, capture_output=True, encoding="utf-8", timeout=60 + 5 * len(paths))
    except (OSError, subprocess.SubprocessError):
        return [None] * len(paths)
    heard = done.stdout.split("\n")[:-1]
    return heard if len(heard) == len(paths) else [None] * len(paths)


def review(lines):
    """Things a person should listen for. The agent cannot hear, so a line that ran oddly long or short is the best hint."""
    notes, pace = [[] for _ in lines], {}
    for i, line in enumerate(lines):
        if line["engine"] == "recording":
            continue
        if line.get("heard") is not None:
            match, lost = missing(line)
            if match < .8 or len(lost) >= 2:
                notes[i].append(f"받아쓰면 \"{line['heard']}\"{f' (안 들린 말: {lost})' if len(lost) >= 2 else ''}. 빠지거나 다르게 읽힌 말이 있는지 듣고, 이상하면 take를 바꾸기")
        if not NATURAL[0] <= line["speed"] <= NATURAL[1]:
            notes[i].append(f"빠르기 {line['speed']:.2f}은 자연스러운 범위({NATURAL[0]}~{NATURAL[1]}) 밖")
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


def stretch(line, ratio):
    """Shorten a finished line by ratio with its pitch kept: or lengthen it, for ratio below 1."""
    path = Path(line["wav"])
    done = path.with_suffix(".stretched.wav")
    with wave.open(str(path)) as w:
        frames = round(w.getnframes() / ratio)
    # atempo ends up to 20 ms off; cutting to the exact length keeps the error from adding up over many lines.
    ffmpeg("-i", path, "-af", ",".join([*tempo(ratio), f"apad=whole_len={frames}", f"atrim=end_sample={frames}"]), "-c:a", "pcm_s16le", done)
    done.replace(path)
    return dict(line, seconds=frames / RATE, speed=line["speed"] * ratio)


def make(job, out, base=Path(".")):
    lines, out = resolve(job), Path(out)
    files = {line["name"]: recorded(line, base) for line in lines if line["engine"] == "recording"}
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="nara-voice-") as tmp:
        stage = Path(tmp)
        neural = [line for line in lines if line["engine"] == "supertonic"]
        if neural:
            supertonic.run_synth([{"name": x["name"], "text": x["said"], "speed": min(x["speed"], MODEL_MAX),
                                    **{k: x[k] for k in ("voice", "lang", "take")}}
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
        korean = [x for x in lines if x["synthetic"] and x["lang"] == "ko"]
        for x in korean:  # speech that starts or ends with the file loses its edge syllables in the transcript
            ffmpeg("-i", x["wav"], "-af", "adelay=300,apad=pad_dur=0.6", stage / f"{x['name']}.heard.wav")
        for x, heard in zip(korean, transcribe([stage / f"{x['name']}.heard.wav" for x in korean])):
            x["heard"] = heard
    for line, notes in zip(lines, review(lines)):
        line.setdefault("heard", None)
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
    person = {"engine": "recording", "dir": "r"}
    assert [x["speed"] for x in resolve({"speed": 1.3, "voices": {"p": person, "q": dict(person, speed=1.1)}, "voice": {"speed": 1.2},
                                         "lines": [dict(ok, who="p"), dict(ok, who="q"), ok]})] == [1.0, 1.1, 1.2]
    assert pronounce({"text": "3개, 13.3, 3.5, 3"}, {"3": "삼"}) == "삼개, 13.3, 3.5, 삼"
    words = {"API": "에이피아이", "API v2": "에이피아이 이 판", "Caf": "x"}
    assert pronounce({"text": "API가 API v2를, RAPID Café"}, words) == "에이피아이가 에이피아이 이 판를, RAPID Café"
    assert pronounce({"text": "API", "read": "그대로"}, words) == "그대로"
    for change, line in (({}, {"who": "b"}), ({}, {"who": ["a"]}), ({}, {"tone": ["phone"]}), ({}, {"read": "..."}), ({"lang": "xx"}, {}), ({"lang": []}, {}),
                         ({"readings": {"이": "둘"}}, {}), ({"readings": {"3개": "세 개"}}, {}), ({}, {"name": 1}), ({"readings": {"x": "..."}}, {}), ({"voice": {"engine": "say", "voice": 3}}, {}), ({}, {"text": "..."}), ({}, {"text": 10}),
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
    even = {"engine": "supertonic", "speed": 1.0, "lang": "ko", "said": "가나다라마바사아자차", "text": "가나다라마바사아자차", "seconds": 1.5}
    assert review([even] * 3) == [[], [], []]
    assert "느리게" in review([even, even, even, dict(even, seconds=3.0)])[3][0]
    assert "받아쓰면" in review([dict(even, heard="가나다라")])[0][0] and review([dict(even, heard="가나다라 마바사아자차.")]) == [[]]
    late = dict(even, said="아직 지원하지 않습니다", text="아직 지원하지 않습니다")
    assert "안 들린 말: 아직" in review([dict(late, heard="지원하지 않습니다")])[0][0] and review([dict(late, heard="아직 지언하지 않습니다")]) == [[]]
    assert review([dict(even, said="밤 열 시까지입니다", text="밤 10시까지입니다", heard="밤 10시까지입니다.")]) == [[]]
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
        for ratio in (.45, 1.37):
            assert abs(stretch(dict(fast), ratio)["seconds"] - fast["seconds"] / ratio) < .001
            fast = make(dict(person, lufs=-18), tmp / "two", tmp)[0]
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
    sys.stdout.reconfigure(encoding="utf-8")  # the caller reads UTF-8 whatever the locale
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
