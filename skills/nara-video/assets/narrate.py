#!/usr/bin/env python3
"""Make one WAV per spoken line, time scenes from the measured lengths, and write the narration track.

Usage: narrate.py <script.json> <out-dir> | --check <script.json> | --self-test
The nara-audio skill, installed next to this one, speaks the lines (its assets/voice.py); this file times the scenes.
Writes into <out-dir>: lines/<scene>-<n>.wav, narration.wav, timeline.json, explainroo-script.md, manifest.json.
--check runs only the script shape rules (no synthesis), for before the script table is shown.
Exit: 0 ok, 1 check failed (input, overflow, shape), 2 bad arguments, 3 missing prerequisite.
"""
import array
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

RATE = 48000
SPEAKER_LUFS = -18  # several speakers are matched to one loudness; the assembler sets the final level
# Explainroo 0.6.2 scene transitions; none given means the look's own.
TRANSITIONS = ("fade", "slide", "push", "wipe", "zoom", "brush", "cut")

# Shape rules. Calibrated 2026-12-12 on one prompt run twice: Claude Code wrote 26 lines in 7 scenes (113.5 s),
# Codex 7 lines in 7 scenes (34.6 s), and Codex's how-it-works video put a title in caption and a sentence in spoken.
# Rules in prose did not move Codex; failing checks did, so these live in code.
LENGTH_TOLERANCE = 0.15   # measured length vs target_seconds
ESTIMATE_TOLERANCE = 0.20  # --check estimate is ~9% short of measured, so it gets more room
CHARS_PER_SECOND = 6.9     # F2 at SPEED, spaces removed (explainer.md)
SPEED = 1.05               # nara-audio's default
LINE_SECONDS = 4.5         # one caption = one beat; the reference video changes captions every 2.5-4 s
# Spoken syllables a caption's non-Hangul characters may turn into: "36" -> "서른여섯", "0.43%" -> "영 점 사삼 퍼센트",
# "API" -> "에이피아이". Per-character room, because Sino and native numerals share syllables with ordinary words.
ROOM_PER_DIGIT, ROOM_PER_LETTER, ROOM_PER_SIGN, ROOM_ENDING = 2.5, 1.5, 4, 3
READ_SIGNS = set("%×÷+=~/→<>≥≤&@#$*^")


class CheckError(Exception):
    pass


class Missing(Exception):
    pass


def audio_tool(name):
    """A script of the nara-audio skill next to this one: beside the real files (repo, symlink) or beside the link."""
    here = Path(__file__)
    for skills in dict.fromkeys((here.resolve().parents[2], here.absolute().parents[2])):
        tool = skills / "nara-audio" / "assets" / name
        if tool.is_file():
            return tool
    raise Missing("음성을 만드는 nara-audio 스킬이 없습니다. 설치: npx --yes skills add narashin/nara-kit --global --skill nara-audio")


def speak(job, out_dir, base):
    """One WAV per line from nara-audio. A subprocess, because both skills have a narrate.py and a preflight.py."""
    tool = audio_tool("voice.py")
    # Run from the script's folder, where a relative recording folder starts.
    done = subprocess.run([sys.executable, "-B", str(tool), "-", "--out", str(out_dir)], cwd=base,
                          input=json.dumps(job, ensure_ascii=False), capture_output=True, encoding="utf-8")
    if done.returncode == 3:
        raise Missing(done.stderr.strip().removeprefix("준비 안 됨: "))
    if done.returncode:
        raise CheckError(f"음성: {done.stderr.strip()[-600:]}")
    return {line["name"]: line for line in json.loads(done.stdout)}


def speaker(script, line):
    """The settings one line is spoken with: its own speaker's, or the script's."""
    raw = (script.get("voices") or {}).get(line.get("who"), script.get("voice", {}))
    return raw if isinstance(raw, dict) else {"voice": raw}


def field_problems(script):
    """Wrong types in the voice fields, reported before anything computes with them."""
    voices = script.get("voices", {})
    if not isinstance(voices, dict):
        return ["voices는 {이름: 화자} 객체여야 합니다"]
    found = ["말 속도는 voice 안에 적습니다: \"voice\": {\"speed\": 1.2}"] if "speed" in script else []
    lines = [(f"{sc.get('id')} {n}번째 줄", l) for sc in script.get("scenes") or [] for n, l in enumerate(sc.get("lines", []), 1)]
    for where, spec in [*((f"voices {k}", v) for k, v in voices.items() if isinstance(v, dict)), *lines]:
        if "speed" in spec and (type(spec["speed"]) not in (int, float) or not spec["speed"] > 0):
            found.append(f"{where}: speed는 0보다 큰 숫자여야 합니다: {spec['speed']!r}")
        if "who" in spec and (not isinstance(spec["who"], str) or spec["who"] not in voices):
            found.append(f"{where}: who \"{spec['who']}\"가 voices에 없습니다")
    return found


def line_speed(script, line):
    voice = script.get("voice", {})
    for spec in (line, speaker(script, line), voice if isinstance(voice, dict) else {}):
        if "speed" in spec:
            return float(spec["speed"])
    return SPEED


def caption_mismatch(caption, spoken):
    """Why the caption is not the spoken sentence in its written form, or None.

    The caption's Hangul must appear in the spoken line in order; what the spoken line adds must fit the room its
    digits, Latin letters and signs give, plus a few syllables of ending ("원" -> "원입니다").
    """
    cap, said = re.findall(r"[가-힣]", caption), re.findall(r"[가-힣]", spoken)
    i, extra = 0, []
    for ch in said:
        if i < len(cap) and ch == cap[i]:
            i += 1
        else:
            extra.append(ch)
    if i < len(cap):
        return f"화면 원문의 \"{''.join(cap[i:i + 10])}\"가 낭독 원고에 없습니다"
    room = (ROOM_ENDING + ROOM_PER_DIGIT * len(re.findall(r"[0-9]", caption))
            + ROOM_PER_LETTER * len(re.findall(r"[A-Za-z]", caption)) + ROOM_PER_SIGN * sum(c in READ_SIGNS for c in caption))
    if len(extra) > room:
        return f"낭독 원고에만 있는 말이 {len(extra)}자입니다(허용 {int(room)}자: \"{''.join(extra[:12])}\")"
    return None


def scene_padding(script, count):
    lead, hold, gap = (float(script.get(k, d)) for k, d in (("lead", 0.3), ("hold", 0.6), ("gap", 0.25)))
    return lead + hold + gap * max(0, count - 1)


def shape(script):
    """Script shape problems found without synthesis: length target, beats per scene, caption = spoken."""
    problems = field_problems(script)
    if problems:
        return problems
    scenes = script.get("scenes") or []
    target = script.get("target_seconds")
    if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
        problems.append("target_seconds(목표 길이, 초)가 없습니다. 사용자가 길이를 말했으면 그 값을, 아니면 "
                        "explainer.md 1단계의 목적별 기본 길이를 적으세요")
        target = None
    single = [sc.get("id") for sc in scenes if len(sc.get("lines", [])) == 1]
    allowed = max(1, len(scenes) // 4)
    if len(single) > allowed:
        problems.append(f"한 줄짜리 장면이 {len(single)}개입니다(허용 {allowed}개: {', '.join(map(str, single))}). "
                        "장면은 주제 하나, 줄은 그 안의 박자 하나입니다. 장면을 합치거나 줄을 나누세요")
    # 2026-12-12: a video that stopped on a how-to step "ended suddenly"; the last line must close the story.
    last = ((scenes[-1].get("lines") or [{}])[-1]) if scenes else {}
    if scenes and last.get("angle") != "맺음":
        problems.append("마지막 줄이 맺음말이 아닙니다. 처음의 '왜'로 돌아가 영상을 닫는 줄을 끝에 두고 "
                        "\"angle\": \"맺음\"을 다세요. 설명 도중의 문장에서 끝나면 영상이 갑자기 끊긴 것처럼 들립니다")
    for sc in scenes:
        for n, line in enumerate(sc.get("lines", []), 1):
            if line.get("caption") and line.get("spoken"):
                why = caption_mismatch(line["caption"], line["spoken"])
                if why:
                    problems.append(f"{sc.get('id')} {n}번째 줄: {why}. 화면 원문은 읽는 문장 그대로이고, "
                                    "숫자·단위·영문만 원래 표기로 둡니다")
    if target and all(speaker(script, l).get("engine") != "recording" for sc in scenes for l in sc.get("lines", [])):
        guess = sum(max(1.0, scene_padding(script, len(sc.get("lines", []))) + sum(
            len(re.sub(r"\s", "", l.get("spoken") or l.get("caption") or ""))
            / (CHARS_PER_SECOND * line_speed(script, l) / SPEED) for l in sc.get("lines", [])))
            for sc in scenes)
        if abs(guess - target) > target * ESTIMATE_TOLERANCE:
            problems.append(f"예상 길이 약 {guess:.0f}초가 목표 {target:g}초와 {ESTIMATE_TOLERANCE:.0%} 넘게 다릅니다. "
                            + ("각도를 더하거나 줄을 늘리세요" if guess < target else "원고를 줄이세요"))
    return problems


def pace(script, result):
    """Shape problems only the measured audio shows: a line too long for one beat, total off target."""
    problems = []
    for sc in result["scenes"]:
        for n, l in enumerate(sc["lines"], 1):
            if l["engine"] != "recording" and l["seconds"] > LINE_SECONDS:
                problems.append(f"{sc['id']} {n}번째 줄이 {l['seconds']:.1f}초입니다(최대 {LINE_SECONDS:g}초). "
                                f"쉼표나 마침표 자리에서 두 줄로 나누세요: {l['caption']}")
    target = script.get("target_seconds")
    if isinstance(target, (int, float)) and target > 0 and abs(result["total"] - target) > target * LENGTH_TOLERANCE:
        problems.append(f"실측 길이 {result['total']:.1f}초가 목표 {target:g}초와 {LENGTH_TOLERANCE:.0%} 넘게 다릅니다")
    return problems


def read_pcm(path):
    with wave.open(str(path)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise CheckError(f"{path}: 48kHz 모노 16bit가 아닙니다")
        return array.array("h", w.readframes(w.getnframes()))


def plan(script, out_dir):
    if not shutil.which("ffmpeg"):
        raise Missing("ffmpeg가 없습니다. 설치: brew install ffmpeg")
    base = Path(script.get("_base", "."))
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
    job = {k: script[k] for k in ("voice", "voices", "readings") if script.get(k)}
    if isinstance(job.get("voice"), dict):
        # Scripts from before nara-audio: other keys were ignored, and speed did nothing to a recording or `say`.
        kept = {k: v for k, v in job["voice"].items() if k in ("engine", "voice", "speed", "tone", "lang", "dir")}
        if "speed" in kept:
            kept["speed"] = float(kept["speed"])
        if kept.get("engine", "supertonic") != "supertonic":
            kept.pop("speed", None)
        job["voice"] = kept
    if "voices" in job:
        job |= {"voice": job.get("voice", "F2"), "lufs": SPEAKER_LUFS}
    job["lines"] = [{"name": f"{sc['id']}-{n}", "text": line["caption"], **({"read": line["spoken"]} if line.get("spoken") else {}),
                     **{k: line[k] for k in ("who", "speed", "tone", "take") if k in line}}
                    for sc in scenes for n, line in enumerate(sc.get("lines", []), 1)]
    said = speak(job, out_dir / "lines", base) if job["lines"] else {}
    timeline, captions, t = [], [], 0.0
    for sc in scenes:
        lines, offset = [], lead
        for n, line in enumerate(sc.get("lines", []), 1):
            voice = said[f"{sc['id']}-{n}"]
            line = {"caption": line["caption"], "spoken": voice["said"]} | {k: line[k] for k in ("direction", "who") if line.get(k)}
            secs = len(read_pcm(voice["wav"])) / RATE
            lines.append(line | {k: voice[k] for k in ("wav", "engine", "voice", "speed", "warnings")}
                         | {"at": round(offset, 3), "seconds": round(secs, 3)})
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
    synthetic = any(v["synthetic"] for v in said.values())
    engines, voices = ("+".join(dict.fromkeys(v[k] for v in said.values() if v[k])) or None for k in ("engine", "voice"))
    result = {"fps": fps, "lead": lead, "hold": hold, "gap": gap, "total": round(t, 6), "scenes": timeline,
              "engine": engines, "voice": voices, "synthetic": synthetic}
    (out_dir / "timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "explainroo-script.md").write_text(
        f"# {' '.join(str(script.get('title', 'video')).split())}\n\n" + "".join(
            f"## {sc['id']} {{min={sc['seconds']:.6f}"
            + (f", transition={sc['transition']}" if sc["transition"] else "") + "}\n\n" for sc in timeline), encoding="utf-8")
    # keep_audio: the render's music and effects play under the voice (the assembler ducks them).
    manifest = {"mode": "video", "video": "RENDER.mp4", "captions": captions, "keep_audio": True, "motion_check": True,
                "narration": {"wav": str(out_dir / "narration.wav"), "synthetic": synthetic,
                              "engine": engines, "voice": voices}}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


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
        script["voice"] |= {"speed": 1.2, "note": "예전 대본의 메모"}  # neither may change a recording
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
        # without the nara-audio skill beside this one: bad input still fails first, good input says what to install
        lone = tmp / "skills" / "nara-video" / "assets"
        lone.mkdir(parents=True)
        shutil.copy(__file__, lone / "narrate.py")
        for name, caption, code, expect in (("bad", {"spoken": "말만"}, 1, "caption"), ("good", {"caption": "끝"}, 3, "nara-audio")):
            doc = tmp / f"{name}.json"
            doc.write_text(json.dumps({"target_seconds": 1, "scenes": [{"id": "x", "lines": [dict(caption, angle="맺음")]}]}), encoding="utf-8")
            got = subprocess.run([sys.executable, "-B", str(lone / "narrate.py"), str(doc), str(tmp / "out11")], capture_output=True, text=True)
            assert got.returncode == code and expect in got.stderr, (got.returncode, got.stderr)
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
        if subprocess.run([sys.executable, "-B", str(audio_tool("supertonic.py")), "--status"], capture_output=True).returncode == 0:
            st = {"_base": str(tmp), "scenes": [{"id": "neural", "lines": [{"caption": "-3%로 줄었습니다.",
                                                                          "spoken": "마이너스 삼 퍼센트로 줄었습니다."}]}]}
            n = plan(st, tmp / "out7")
            assert n["engine"] == "supertonic" and n["voice"] == "F2" and n["synthetic"], n
            assert 0.8 < n["scenes"][0]["lines"][0]["seconds"] < 6, n["scenes"][0]["lines"][0]
            try:
                plan(dict(st, voice={"engine": "supertonic", "voice": "Z9"}), tmp / "out8")
                raise AssertionError("expected failure for an unknown Supertonic voice")
            except CheckError as e:
                assert "없는 화자" in str(e), str(e)
            (tmp / "rec" / "mix-1.wav").write_bytes((tmp / "rec" / "intro-2.wav").read_bytes())
            mix = plan({"_base": str(tmp), "voices": {"사람": {"engine": "recording", "dir": "rec"}, "답": {"voice": "M2", "speed": 1.3}},
                        "readings": {"API": "에이피아이"}, "scenes": [{"id": "mix", "lines": [
                            {"caption": "물음", "who": "사람"}, {"caption": "API가 답합니다.", "who": "답"}]}]}, tmp / "out12")
            one, two = mix["scenes"][0]["lines"]
            assert mix["synthetic"] and (mix["engine"], mix["voice"]) == ("recording+supertonic", "M2"), mix
            assert two["spoken"] == "에이피아이가 답합니다." and two["speed"] == 1.3 and one["who"] == "사람", (one, two)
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
        # caption = spoken in written form; a title over a different sentence fails
        assert caption_mismatch("누적 베팅액 1,000만 원이면, 기대 수익은 약 4만 3,000원.",
                                "누적 베팅액 천만 원이면, 기대 수익은 약 사만 삼천 원입니다.") is None
        assert caption_mismatch("룰렛에는 0부터 36까지 37칸이 있습니다.", "룰렛에는 영부터 서른여섯까지, 서른일곱 칸이 있습니다.") is None
        assert caption_mismatch("Explainroo가 화면을 그립니다.", "익스플레인루가 화면을 그립니다.") is None
        assert "없습니다" in caption_mismatch("입력마다 네 가지 제작 경로",
                                              "캡처, 녹화, 주제, 이야기 중 무엇을 주느냐에 따라 네 가지 경로로 나뉩니다.")
        assert "낭독 원고에만" in caption_mismatch("재시도", "외부 API가 실패하면 잠시 기다렸다가 재시도합니다.")
        beat = {"caption": "주문이 들어옵니다."}
        close = {"caption": "그래서 주문은 사라지지 않습니다.", "angle": "맺음"}
        good = {"target_seconds": 6, "scenes": [{"id": "a", "lines": [beat, beat]}, {"id": "b", "lines": [close]}]}
        assert shape(good) == [], shape(good)
        assert any("맺음말" in p for p in shape(dict(good, scenes=[good["scenes"][0]]))), "a script must end on a closing line"
        flat = dict(good, scenes=[{"id": f"s{k}", "lines": [beat]} for k in range(4)])
        assert any("한 줄짜리 장면이 4개" in p for p in shape(flat)), shape(flat)
        assert any("target_seconds" in p for p in shape({k: v for k, v in good.items() if k != "target_seconds"}))
        assert any("예상 길이" in p for p in shape(dict(good, target_seconds=60)))
        assert shape(dict(good, target_seconds=60, voice={"engine": "recording", "dir": "rec"})) == [], "no estimate for recordings"
        fast = {"voices": {"a": {"speed": 2.0}}, "voice": {"speed": 1.2}}
        assert [line_speed(fast, x) for x in ({"who": "a", "speed": 0.9}, {"who": "a"}, {})] == [0.9, 2.0, 1.2]
        assert line_speed({"voice": "M2"}, {}) == SPEED
        for bad in ({"voices": ["F2"]}, {"speed": 1.5}, {"voices": {"a": {"speed": None}}}, {"scenes": [{"id": "a", "lines": [dict(beat, speed=0)]}]},
                    {"scenes": [{"id": "a", "lines": [dict(beat, who=["a"])]}]}):
            assert shape(dict(good, **bad)), bad
        assert any("voices에 없습니다" in p for p in shape(dict(good, scenes=[{"id": "a", "lines": [beat, dict(close, who="b")]}])))
        measured = {"total": 10.0, "scenes": [{"id": "a", "lines": [{"seconds": 2.0, "caption": "짧다", "engine": "supertonic"},
                                                                   {"seconds": 5.2, "caption": "길다", "engine": "supertonic"}]}]}
        p = pace({"target_seconds": 10}, measured)
        assert len(p) == 1 and "a 2번째 줄이 5.2초" in p[0], p
        assert any("실측 길이" in q for q in pace({"target_seconds": 20}, measured))
        measured["scenes"][0]["lines"][1]["engine"] = "recording"
        assert pace({"target_seconds": 10}, measured) == []
        print("self-test ok")
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[1:] == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        path = Path(argv[2 if argv[1] == "--check" else 1]).resolve()
        script = json.loads(path.read_text(encoding="utf-8")) | {"_base": str(path.parent)}
        problems = shape(script)
        if problems:
            raise CheckError("대본 모양\n- " + "\n- ".join(problems))
        if argv[1] == "--check":
            print("대본 모양 ok")
            return 0
        r = plan(script, argv[2])
        problems = pace(script, r)
        if problems:
            raise CheckError("실측 음성\n- " + "\n- ".join(problems))
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (CheckError, KeyError, ValueError, OSError, subprocess.CalledProcessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"total": r["total"], "scenes": [{"id": s["id"], "start": s["start"], "seconds": s["seconds"],
                                                        "at": [l["at"] for l in s["lines"]]} for s in r["scenes"]],
                      "listen_for": [f"{s['id']} {n}번째 줄: {w}" for s in r["scenes"] for n, l in enumerate(s["lines"], 1)
                                     for w in l["warnings"]]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
