#!/usr/bin/env python3
"""Korean neural narration with Supertonic 3 (local, CPU), pinned to one reviewed model revision.

Usage: supertonic.py --install          create the venv and download the pinned model (~410MB), verifying every hash
       supertonic.py --status           print ready | missing <reason>; exit 0 when ready, 3 otherwise
       supertonic.py --synth <batch.json> <out-dir>   (internal: runs inside the venv; use voice.py)
                                        batch.json: [{"name", "text", "voice", "speed", "lang", "take"}] -> <out-dir>/<name>.wav
       supertonic.py --self-test
The model is OpenRAIL-M and its upstream is archived; synthesized speech must carry the AI-voice notice.
Pins and the synthesis loop follow tiger-kit tk-tts (MTGVim/tiger-kit 69b696c, MIT).
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

REPO = "supertone-oss-archive/supertonic-3"
REVISION = "aafc6e32416a594460b32413efc49d7fe4ce6d46"
CODE_REVISION = "1e9799e964ea4c0dad7cde993b65c3c813a7b373"
DEPENDENCIES = {"numpy": "2.2.6", "soundfile": "0.13.1", "onnxruntime": "1.23.1"}
# Their dependencies, pinned too so a reinstall never floats to a newer release. Versions only, not wheel hashes.
SUBDEPENDENCIES = {"cffi": "2.1.1", "coloredlogs": "15.0.1", "flatbuffers": "25.12.19", "humanfriendly": "10.1",
                   "mpmath": "1.3.0", "packaging": "26.4", "protobuf": "7.37.0", "pycparser": "3.12", "sympy": "1.14.0"}
# F1, F2, the model and runtime hashes match tiger-kit's reviewed manifest; F3-F5 and M1-M5 were pinned on first download.
FILES = {
    "LICENSE": "0d944a9110fed9a9602d60e0423a272903e7bd21ab060490774efc77c2275e9f",
    "README.md": "d414e4b085fb9989ebfd2b64f868ff861694022b4bdb805b09e702386dbdc7d5",
    "onnx/duration_predictor.onnx": "c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db",
    "onnx/text_encoder.onnx": "c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff",
    "onnx/tts.json": "42078d3aef1cd43ab43021f3c54f47d2d75ceb4e75f627f118890128b06a0d09",
    "onnx/unicode_indexer.json": "9bf7346e43883a81f8645c81224f786d43c5b57f3641f6e7671a7d6c493cb24f",
    "onnx/vector_estimator.onnx": "883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c",
    "onnx/vocoder.onnx": "085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba",
    "voice_styles/F1.json": "bbdec6ee00231c2c742ad05483df5334cab3b52fda3ba38e6a07059c4563dbc2",
    "voice_styles/F2.json": "7c722c6a72707b1a77f035d67f0d1351ba187738e06f7683e8c72b1df3477fc6",
    "voice_styles/F3.json": "12f6ef2573baa2defa1128069cb59f203e3ab67c92af77b42df8a0e3a2f7c6ab",
    "voice_styles/F4.json": "c2fa764c1225a76dfc3e2c73e8aa4f70d9ee48793860eb34c295fff01c2e032b",
    "voice_styles/F5.json": "45966e73316415626cf41a7d1c6f3b4c70dbc1ba2bee5c1978ef0ce33244fc8d",
    "voice_styles/M1.json": "e35604687f5d23694b8e91593a93eec0e4eca6c0b02bb8ed69139ab2ea6b0a5b",
    "voice_styles/M2.json": "b76cbf62bac707c710cf0ae5aba5e31eea1a6339a9734bfae33ab98499534a50",
    "voice_styles/M3.json": "ea1ac35ccb91b0d7ecad533a2fbd0eec10c91513d8951e3b25fbba99954e159b",
    "voice_styles/M4.json": "ca8eefad4fcd989c9379032ff3e50738adc547eeb5e221b82593a6d7b3bac303",
    "voice_styles/M5.json": "dd22b92740314321f8ae11c5e87f8dd60d060f15dd3a632b5adf77f471f77af2",
    "runtime/helper.py": "b14b1da8a018aa4db6ca8cbb927c32590bfc889b49116ea344c56e8351d94279",
    "runtime/LICENSE": "0dfe0d0ba84416fe3879d9a34f4909d8d0137c78d1e95834177b0414ac096fa2",
}
VOICES = sorted(Path(f).stem for f in FILES if f.startswith("voice_styles/"))
RATE = 44100
LANGS = ("en", "ko", "ja", "ar", "bg", "cs", "da", "de", "el", "es", "et", "fi", "fr", "hi", "hr", "hu", "id", "it", "lt", "lv",
         "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sv", "tr", "uk", "vi", "na")
STEPS = 8


class Missing(Exception):
    pass


def root():
    # The XDG spec treats an empty value as unset; a relative root would land in the cwd.
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    # nara-video owned this engine first; keeping its folder spares everyone who has the model a second download.
    return Path(base).expanduser().resolve() / "nara-video" / "supertonic3"


def snapshot():
    return root() / "snapshots" / REVISION


def venv_python():
    return root() / "venv" / "bin" / "python"


def url(name):
    if name.startswith("runtime/"):
        upstream = {"runtime/helper.py": "py/helper.py", "runtime/LICENSE": "LICENSE"}[name]
        return f"https://raw.githubusercontent.com/supertone-oss-archive/supertonic/{CODE_REVISION}/{upstream}"
    return f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stamp():
    return snapshot() / ".verified"


def stamp_value():
    # Tied to the pins too: correcting a hash under the same revision forces a re-verify.
    return REVISION + " " + hashlib.sha256(json.dumps(FILES, sort_keys=True).encode()).hexdigest()[:16]


def check_root():
    """The cache runs code (venv, helper.py); refuse one another user could have written."""
    base = root()
    for path in [base, *base.parents][:3]:
        if path.exists():
            st = path.stat()
            if st.st_uid != os.getuid() or st.st_mode & 0o022:
                raise Missing(f"캐시 폴더를 다른 사용자가 쓸 수 있어 쓰지 않습니다: {path}")


def status():
    """Cheap readiness check; full hashing happens once in install()."""
    if not venv_python().is_file():
        return "missing venv"
    if not stamp().is_file() or stamp().read_text().strip() != stamp_value():
        return "missing verified model"
    lost = [f for f in FILES if not (snapshot() / f).is_file()]
    if lost:
        return f"missing {lost[0]}"
    probe = "import importlib.util as u, sys; sys.exit(0 if all(u.find_spec(m) for m in ('numpy', 'soundfile', 'onnxruntime')) else 1)"
    if subprocess.run([str(venv_python()), "-c", probe], capture_output=True).returncode != 0:
        return "missing python packages"
    return "ready"


def install():
    if not shutil.which("uv") and sys.version_info < (3, 10):
        raise Missing("Python 3.10 이상이나 uv가 필요합니다(numpy·onnxruntime 휠이 3.10~3.13만 있음). 설치: brew install uv")
    check_root()
    snap = snapshot()
    snap.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        dst = snap / name
        if dst.is_file() and sha256(dst) == digest:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        part = dst.with_name(dst.name + ".part")
        print(f"download {name}", file=sys.stderr)
        with urllib.request.urlopen(url(name), timeout=60) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        if sha256(part) != digest:
            part.unlink()
            raise RuntimeError(f"hash mismatch, refusing {name}")
        part.replace(dst)
    py = venv_python()
    # Wheels only: a source build would run package code at install time.
    pins = ["--only-binary", ":all:", *(f"{k}=={v}" for k, v in (DEPENDENCIES | SUBDEPENDENCIES).items())]
    if py.is_file():
        old = subprocess.run([str(py), "-c", "import sys; print(sys.version_info >= (3, 10))"], capture_output=True, text=True)
        if old.stdout.strip() != "True":
            # A venv left by a failed install on an old Python would fail every rerun; start it over.
            shutil.rmtree(py.parent.parent)
    if not py.is_file():
        if shutil.which("uv"):
            subprocess.run(["uv", "venv", "-q", "--python", "3.12", str(py.parent.parent)], check=True)
        else:
            subprocess.run([sys.executable, "-m", "venv", str(py.parent.parent)], check=True)
    if shutil.which("uv"):
        subprocess.run(["uv", "pip", "install", "-q", "--python", str(py), *pins], check=True)
    else:
        # A venv made earlier by uv has no pip.
        subprocess.run([str(py), "-m", "ensurepip", "-q"], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", *pins], check=True)
    stamp().write_text(stamp_value())
    return status()


def seed(chunk, voice, speed, lang, take):
    # The Korean first take keeps the key it had before lang and take existed, so old scripts sound the same.
    extra = ("" if lang == "ko" else f"|{lang}") + ("" if take == 1 else f"|take{take}")
    return int(hashlib.sha256(f"{voice}|{speed}|{STEPS}{extra}|{chunk}".encode()).hexdigest()[:8], 16)


def synth(batch_path, out_dir):
    """Runs inside the venv. One model load for the whole batch."""
    import numpy as np
    import soundfile

    # Re-hash the code we are about to run and compile it from source, so neither an edited file nor a planted .pyc runs.
    source = (snapshot() / "runtime" / "helper.py").read_bytes()
    if hashlib.sha256(source).hexdigest() != FILES["runtime/helper.py"]:
        raise ValueError("runtime/helper.py changed since install; run --install again")
    helper = types.ModuleType("_nara_supertonic_helper")
    exec(compile(source, str(snapshot() / "runtime" / "helper.py"), "exec"), helper.__dict__)
    model = helper.load_text_to_speech(str(snapshot() / "onnx"), use_gpu=False)
    if model.sample_rate != RATE:
        raise ValueError(f"unexpected sample rate {model.sample_rate}")
    styles = {}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for item in json.loads(Path(batch_path).read_text(encoding="utf-8")):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(item.get("name", ""))):
            raise ValueError(f"name must be letters, digits, _ or -: {item.get('name')!r}")
        voice, speed, lang, take = item["voice"], float(item["speed"]), item.get("lang", "ko"), int(item.get("take", 1))
        if voice not in VOICES:
            raise ValueError(f"unknown voice {voice}; choose from {', '.join(VOICES)}")
        if voice not in styles:
            styles[voice] = helper.load_voice_style([str(snapshot() / "voice_styles" / f"{voice}.json")])
        pieces = []
        for chunk in helper.chunk_text(item["text"], max_len=120 if lang in ("ko", "ja") else 300):
            # The model starts from random noise; seeding by the text makes a line sound and last the same on every run,
            # so re-narrating after one edited line leaves the other lines' timing untouched.
            # Now and then a very short line ("네.") comes out silent; another seed speaks it.
            for attempt in range(6):
                np.random.seed(seed(chunk, voice, speed, lang, take + 100 * attempt))
                audio, duration = model.batch([chunk], [lang], styles[voice], total_step=STEPS, speed=speed)
                samples = np.asarray(audio, dtype=np.float32)
                if (np.abs(samples) > 0.01).any():
                    break
            else:
                raise ValueError(f"silent audio for {item['name']}: {chunk}")
            frames = int(float(np.asarray(duration).reshape(-1)[0]) * RATE)
            if samples.ndim != 2 or not 0 < frames <= samples.shape[1] or not np.isfinite(samples).all():
                raise ValueError(f"bad audio for {item['name']}")
            if pieces:
                pieces.append(np.zeros(round(0.3 * RATE), dtype=np.float32))
            # Crop to the predicted duration so decoder padding never reaches the next chunk.
            pieces.append(samples[0, :frames])
        if not pieces:
            raise ValueError(f"no speech for {item['name']}")
        wav = np.concatenate(pieces)
        loud = np.flatnonzero(np.abs(wav) > 0.01)
        # The model leaves ~0.6 s of silence after each line; keep a 0.15 s decay so lead/hold/gap set the pauses.
        if loud.size:
            wav = wav[max(0, loud[0] - round(0.02 * RATE)):loud[-1] + round(0.15 * RATE)]
        soundfile.write(str(out_dir / f"{item['name']}.wav"), wav, RATE, subtype="PCM_16")
        results.append({"name": item["name"], "seconds": round(len(wav) / RATE, 3)})
    return results


def run_synth(items, out_dir):
    """Called from voice.py with the system Python: re-enters this file under the venv."""
    check_root()
    state = status()
    if state != "ready":
        raise Missing(f"Supertonic 3이 준비되지 않았습니다({state}). 설치: python3 {Path(__file__).resolve()} --install "
                      "(모델과 전용 Python 환경 약 530MB, 해시 검증)")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
    try:
        proc = subprocess.run([str(venv_python()), "-B", str(Path(__file__).resolve()), "--synth", f.name, str(out_dir)],
                              capture_output=True, text=True, timeout=max(300, 30 * len(items)))
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Supertonic 3 합성이 {max(300, 30 * len(items))}초 안에 끝나지 않았습니다")
    finally:
        os.unlink(f.name)
    if proc.returncode != 0:
        raise RuntimeError(f"Supertonic 3 합성 실패: {proc.stderr.strip()[-400:]}")
    return json.loads(proc.stdout)


def self_test():
    assert all(len(d) == 64 and int(d, 16) >= 0 for d in FILES.values())
    assert "F2" in VOICES and len(VOICES) == 10
    assert url("runtime/helper.py").endswith(f"{CODE_REVISION}/py/helper.py")
    assert seed("가", "F2", 1.05, "ko", 1) == int(hashlib.sha256("F2|1.05|8|가".encode()).hexdigest()[:8], 16)
    state = status()
    if state != "ready":
        print(f"self-test ok (synthesis skipped: {state})")
        return
    base = Path(tempfile.mkdtemp(prefix="nara-st-selftest-"))
    out = base / "out"  # its own parent, so the "../b" check never sees another run's leftovers
    try:
        line = {"name": "a", "text": "안녕하세요. 짧은 시험 문장입니다.", "voice": "F2", "speed": 1.05}
        r = run_synth([line], out)
        assert r[0]["name"] == "a" and 1.0 < r[0]["seconds"] < 8.0, r
        first = (out / "a.wav").read_bytes()
        many = run_synth([dict(line, name="z", voice="M2"), line, dict(line, name="slow", speed=0.9),
                          dict(line, name="fast", speed=1.4), dict(line, name="again", take=2)], out)
        assert (out / "a.wav").read_bytes() == first, "the same line must come out the same, whatever comes before it"
        length = {x["name"]: x["seconds"] for x in many}
        assert length["slow"] > length["a"] > length["fast"], length
        assert len({(out / f"{n}.wav").read_bytes() for n in ("a", "z", "again")}) == 3, "voice and take must change the sound"
        import wave
        with wave.open(str(out / "a.wav")) as w:
            assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (RATE, 1, 2)
            frames = w.readframes(w.getnframes())
        assert any(frames[i] for i in range(0, len(frames), 97)), "speech must not be silent"
        for bad, expect in [({"voice": "Z9"}, "unknown voice"), ({"name": "../b"}, "name must be")]:
            try:
                run_synth([dict(line, **bad)], out)
                raise AssertionError(f"expected failure: {expect}")
            except RuntimeError as e:
                assert expect in str(e), str(e)
        assert not (base / "b.wav").exists()
        print("self-test ok")
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main(argv):
    args = argv[1:]
    try:
        if args == ["--install"]:
            print(install())
            return 0
        if args == ["--status"]:
            state = status()
            print(state)
            return 0 if state == "ready" else 3
        if args == ["--self-test"]:
            self_test()
            return 0
        if len(args) == 3 and args[0] == "--synth":
            # The upstream helper prints progress to stdout; keep stdout for the JSON result only.
            with contextlib.redirect_stdout(sys.stderr):
                result = synth(args[1], args[2])
            print(json.dumps(result, ensure_ascii=False))
            return 0
    except Missing as e:
        print(f"❌ 준비 안 됨: {e}", file=sys.stderr)
        return 3
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
        print(f"❌ 실패: {e}", file=sys.stderr)
        return 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
