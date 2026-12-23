---
name: nara-audio
description: >-
  Make audio files on this computer: Korean narration with one or several voices, background music, songs from given lyrics, sound effects, and a mix that lowers the music under speech and lands effects on exact times. Starts with a readiness check that says what the agent installs and what the person installs, then measures every file before handing it over.
  USE FOR: "음악 만들어", "배경음악", "BGM 만들어", "효과음", "내레이션 음성", "목소리 만들어", "대화 음성", "남자 목소리 여자 목소리", "노래 만들어", "음악이랑 목소리 섞어", "오디오 믹스", "음량 맞춰", "오디오 온보딩", "nara-audio".
  DO NOT USE FOR: 영상 만들기·영상에 자막 넣기 (→ nara-video), 발표 대본 쓰기 (→ nara-presentation), 녹음 받아쓰기, 실제 사람 목소리 복제.
---

# Audio

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

음성, 음악, 효과음을 이 컴퓨터에서 만들고 한 파일로 섞는다. 생성은 [tiger-audio](https://github.com/MTGVim/tiger-audio) 0.0.4가 하고, 받은 모델은 `~/.tigeraudio/`에 남는다. 대본과 설명은 밖으로 보내지 않는다.

| 작업 | 엔진 | 쓰는 명령 |
|---|---|---|
| `voice` 내레이션, 여러 화자의 대화 | Supertonic 3 | `assets/narrate.py` |
| `music` 배경음악 | ACE-Step 1.5 | `tiger-audio music` |
| `vocal` 가사가 있는 노래 | ACE-Step 1.5 | `tiger-audio music --lyrics-file` |
| `sfx` 효과음, 환경음 | Earshot | `tiger-audio sfx` |
| `mix` 섞기, 음량 맞추기 | ffmpeg | `assets/mix_audio.py` |

## 준비 점검 (첫 단계)

1. 이번에 할 작업만 골라 `python3 -B <skill>/assets/preflight.py voice music sfx mix`를 돌린다. 화자가 여럿이면 `--voices F2,M2`를 붙인다. 종료 코드 0이면 바로 만든다.
2. 없는 것이 있으면 표를 그대로 보여 주고 `에이전트`가 설치할 것과 `사람`이 설치할 것을 나눠 말한다. 표의 디스크 크기를 합쳐서 적고 "제가 설치할까요?"라고 한 번만 묻는다. 요청에 분위기나 길이가 없으면 설치 뒤 만들 기본값도 한 줄로 적는다(묻는 것은 설치 하나다). 사용자가 이미 설치하라고 했으면 묻지 않고 알리기만 한다.
3. 답을 기다릴 때는 `human_action: read`, `status: waiting`으로 멈춘다. 허락을 받으면 명령을 표 순서대로 돌리고 점검을 다시 한다. "첫 생성 때 스스로 받는다"인 항목은 짧은 샘플을 하나 만들어 받는다(음악은 8초, 효과음은 한 개).
4. 표 아래에 나온 `PATH=...`를 직접 부르는 `tiger-audio` 명령 앞에 붙인다(`narrate.py`는 스스로 넣는다). 시스템의 낡은 uv는 엔진이 요구하는 Python을 몰라서 설치 도중 실패한다.
5. 거절하면 `status: blocked`로 멈추고, ffmpeg만으로 되는 일(있는 파일 섞기, 음량 재기)은 할 수 있다고 덧붙인다.

"온보딩"만 요청받았으면 여기까지 하고, 만든 샘플의 경로를 준다.

받는 중이거나 만드는 중에는 백그라운드로 돌린다. 음악 모델은 약 2.6GB라 회선에 따라 몇 분이 걸린다. 엔진 하나를 두 명령이 동시에 받으면 뒤의 것은 앞이 끝날 때까지 기다린다.

## 음성

영상을 만들어 달라는 요청이면 여기서 음성을 만들지 말고 바로 `nara-video`로 넘어간다.

대본을 JSON으로 쓰고 한 번에 만든다. 형식은 `narrate.py --help`에 있다.

```json
{"voices": {"손님": "M2", "직원": "F2"}, "gap_s": 0.4,
 "lines": [{"who": "손님", "text": "2개 주세요.", "read": "두 개 주세요."},
           {"who": "직원", "text": "네, 바로 준비할게요."}]}
```

```bash
python3 -B <skill>/assets/narrate.py <작업 폴더>/script.json --out <작업 폴더>/voice
```

- 화자는 여성 `F1`~`F5`, 남성 `M1`~`M5`다. 정해진 것이 없으면 혼자 말할 때 `F2`, 둘이 말할 때 `M2`와 `F2`를 쓰고 고른 값을 알린다.
- `text`는 자막에 쓸 원문이고, 숫자·영어·기호의 발음이 다르면 `read`에 읽는 말을 적는다.
- 결과는 `narration.wav`와, 줄마다 시작·끝 시각이 든 `timeline.json`이다. 화자끼리 음량을 맞추고 줄 앞뒤의 빈 소리를 잘라 놓는다. 영상에 쓸 때는 두 파일을 `nara-video`에 넘긴다.
- 작업 폴더를 먼저 만들고, `--out`에는 그 안의 아직 없는 폴더를 준다. 음악이 먼저 들리다 말이 나오게 하려면 이때 `lead_s`와 `tail_s`를 늘린다. 섞을 때는 바꿀 수 없다.
- 실제 인물의 목소리를 흉내 내지 않는다.

## 음악

```bash
tiger-audio music "warm ambient piano, soft pads, calm, no vocals" --duration 40 --bpm 96 --seed 1 -o <새 파일>.wav --json
```

- 설명은 영어로 장르, 분위기, 악기를 적는다. 특정 가수나 곡 이름은 넣지 않는다.
- 시드를 바꿔 두세 개를 만들고, `measure_audio.py`로 끝까지 소리가 나는지 잰 뒤 고른다. 곡은 요청한 길이보다 일찍 끝난다. 40초를 요청하면 35초쯤, 12초를 요청하면 6초쯤에서 조용해졌다(2026-12-23 실측 8곡). 30초보다 짧게 쓸 곡은 필요한 길이의 두 배로 요청하고 앞부분을 쓴다.
- 박자에 맞춰 쓸 때는 `--bpm`을 준 값으로 재서 첫 박 위치를 얻는다.
- 노래는 사용자가 준 가사나 새로 쓴 가사만 쓴다. `--lyrics-file 가사.txt --lang ko`.

## 효과음

설명으로 찾거나(`tiger-audio sfx "deep cinematic impact" -o ...`), 목록의 이름으로 만든다(`--sound page/turn`). 이어지는 환경음은 `--loop --duration 20`. 맞는 소리가 없어서 거절되면 가까운 후보를 알리고 고르게 한다. 요청한 소리인 척 넘기지 않는다.

## 섞기

시간표를 JSON으로 적는다. 필드와 기본값은 `mix_audio.py --help`에 있다.

```json
{"duration_s": 40, "lufs": -16, "voice": {"path": "narration.wav"},
 "music": {"path": "music.wav", "gain_db": -10, "duck_db": 8, "fade_out_s": 1.5},
 "effects": [{"path": "impact.wav", "hit_s": 12.5, "gain_db": -6}]}
```

```bash
python3 -B <skill>/assets/mix_audio.py mix.json --out <새 파일>.wav
```

- `hit_s`는 효과음에서 가장 큰 순간을 그 시각에 놓고, `start_s`는 파일의 시작을 놓는다.
- 결과의 `voice_over_music_db`는 10~15를 목표로 한다. 10보다 작으면 말이 묻히고, 20을 넘으면 음악이 거의 안 들린다. `gain_db`와 `duck_db`를 바꿔 새 이름으로 다시 섞는다.
- `music_ends_s`가 `duration_s`보다 1초 넘게 짧으면 음악이 중간에 끊긴 것이다. 더 긴 곡으로 바꾼다. 효과음도 `duration_s`를 넘는 꼬리는 말없이 잘리므로 길이를 재서 확인한다. `limited_db`가 3을 넘으면 겹친 효과음을 줄인다.
- 음량은 영상용 `-16`, 정한 곳이 따로 있으면 그 값을 쓴다.

## 검사와 전달

1. 넘길 파일마다 `python3 -B <skill>/assets/measure_audio.py <파일들>`을 돌려 길이, 음량, 최대값, 무음 구간을 본다. 원치 않는 무음이나 -1 dBTP를 넘는 값이 있으면 고친다.
2. 에이전트는 소리를 듣지 못한다. 재서 확인한 것과 사람이 들어야 아는 것(발음, 음색, 음악의 느낌)을 나눠 적고 `human_action: listen`을 남긴다.
3. 합성 음성이 들어간 파일에는 `AI 합성 음성`이라고 함께 적는다. 노래도 같다. 음성 모델(Supertonic 3, OpenRAIL-M)은 상업 이용에도 사용 제한과 합성 고지가 붙는다. 외부에 쓸 거라고 하면 [엔진별 조건](https://github.com/MTGVim/tiger-audio/blob/main/THIRD_PARTY.md)을 알려 준다.
4. 결과는 저장소 밖에 둔다. 기본 위치는 `~/Music/nara-audio/<YYMMDD>-<slug>/`이고, 있는 파일은 덮어쓰지 않는다.

```
오디오 완료 (recorded only).
- 만든 것: 음성 2화자 6줄 · 음악 40초 96BPM seed 1 · 효과음 1개
- 검사: 41.2초 · -16.0 LUFS · -1.5 dBTP · 음성이 음악보다 12.3dB 큼
- 파일: ~/Music/nara-audio/261223-intro/mix.wav (+ voice/narration.wav, voice/timeline.json)
- 고지: AI 합성 음성
- next: 직접 듣고 고칠 줄 번호나 음악 느낌을 말하기

human_action: listen
status: ready
```

사람이 할 일은 결과를 넘길 때 `listen`, 답을 기다릴 때 `read`다. `status`는 `ready`, `waiting`, `blocked`, `failed` 중 하나다.

Provenance: 준비, 측정, 섞기의 흐름과 `assets/measure_audio.py`, `assets/mix_audio.py`는 tiger-kit `tk-audio`(MTGVim/tiger-kit `76d02ef`, MIT, [고지](LICENSE.tiger-kit))에서 가져왔다. 준비 점검과 여러 화자 합성은 여기서 새로 썼다.
