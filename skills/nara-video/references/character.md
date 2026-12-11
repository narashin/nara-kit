# character: Stickman Video Director 렌더에 한국어 음성 붙이기

캐릭터 애니메이션은 [Stickman Video Director](https://github.com/kaomei/stickman-video-director)(MIT)가 그린다. nara-video는 한국어 음성과 자막 시간표를 만들어 넘기고, 렌더된 영상에 합성 음성 고지를 붙여 마무리한다. 2026-12-10에 고정 commit `c39778a`의 B1 스타일로 이 경로를 실제로 돌려 봤다.

## 0. 설치 확인

설치본(`directing-stickman-videos` 스킬)의 디렉터리를 찾는다. 보통 `~/.agents/skills/directing-stickman-videos` 또는 `~/.claude/skills/directing-stickman-videos`다. 없으면 [준비 점검](../SKILL.md)에서 설치할지 묻고, 허락을 받으면 아래 명령으로 설치한다(저장소 약 1.9GB, 스킬 디렉터리 약 570MB).

```bash
npx --yes skills add kaomei/stickman-video-director --skill directing-stickman-videos -g -y
```

이 경로를 실제로 돌려 본 것은 commit `c39778a`이고, 위 명령은 그 시점의 main을 받는다. 설치본이 다른 버전이면 영수증에 "검증하지 않은 Stickman 버전"이라고 적는다.

설치본에 `node_modules`가 없으면 그 디렉터리의 `npm ci`가 필요하다. 의존 패키지(sharp, @napi-rs/canvas)를 내려받는 설치라 준비 점검에서 Stickman과 함께 묻는다. 준비가 되면 `node scripts/autopilot.mjs doctor`로 `node`, `ffmpeg`, `canvas`, `fonts`가 모두 `true`인지 본다.

## 1. 음성과 자막 시간표

[explainer](explainer.md)의 대본 JSON 형식 그대로 쓰고 `narrate.py`를 돌린다. 장면 하나에 줄을 여러 개 둬도 된다. Stickman B1 기본값에 맞춰 `"lead": 0.15, "hold": 0.35`를 권한다. 결과의 `narration.wav`를 Stickman 프로젝트 폴더에 복사하고, `manifest.json`의 `captions`를 Stickman `project.json`의 `captions`에 그대로 넣는다. Stickman 자막은 한 줄만 받으니 줄마다 한 줄 안에 들어가게 쓴다.

## 2. Stickman 프로젝트

설치본 디렉터리에서 `node scripts/autopilot.mjs init <프로젝트>`로 만든 뒤(B1 기본, 다른 스타일은 `--style B2|B3`), 그 스킬의 `SKILL.md`와 `references/autopilot-runtime.md`를 읽고 따른다. 한국어 때문에 따로 넣어야 하는 것은 셋이다.

- `voice`: `{"path": "narration.wav", "lead": 0, "tail": 0}`. 여백은 narrate.py가 이미 넣었다.
- `captionFont`와 `caption_override`: 번들 Noto Sans에 한글이 없어서 필요하다. macOS 예시는 `"captionFont": "/System/Library/Fonts/Supplemental/AppleGothic.ttf"`, `"caption_override": {"kind": "language_fallback", "language": "ko", "reason": "번들 글꼴에 한글 글리프가 없음"}`.
- `ambience`: B1은 잔잔한 환경음 한 줄이 없으면 검증에서 막힌다. 번들 라이브러리(`assets/b-audio-library/audio/`)의 환경음을 gain 0.02~0.05로 깐다.

샷은 음성 전체 길이(`timeline.json`의 `total`)를 빈틈없이 덮어야 하고, 2.5초 넘게 움직임이 없으면 실패한다. `validate` → `preview` 순서로 돌린다. 전체 `render`는 Stickman의 검토·승인 절차(`approve`)를 요구하니, 그 절차는 Stickman 문서를 따르고 건너뛰지 않는다. 승인 전 결과물은 `preview.mp4`이고 영수증에 "Stickman 시각 승인 대기"로 적는다.

## 3. 마무리

Stickman 결과에는 음성과 자막이 이미 들어 있다. 조립 manifest에는 narrate.py `manifest.json`의 `captions`를 그대로 넣고 `"captions_burned": true`로 둔다. 자막은 다시 그리지 않고 SRT와 문장 번호 표만 만들어져서, 청취 피드백을 번호로 받을 수 있다. 경로는 절대 경로로 쓴다.

```json
{"mode": "video", "video": "/abs/<프로젝트>/output/preview.mp4",
 "captions": [{"start": 0.15, "end": 2.32, "text": "..."}], "captions_burned": true,
 "narration": {"embedded": true, "synthetic": true, "engine": "supertonic", "voice": "F2"}}
```

사람이 녹음한 음성이면 `"synthetic": false`로 두고, 그러면 고지가 붙지 않는다.
