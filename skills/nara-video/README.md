# nara-video — 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md + references만 로드). 호출·용도 안내.

캡처, 녹화, 렌더 같은 화면 재료에 자막과 음성을 붙여 한국어 영상(MP4, PR용 GIF)을 만든다. 설명·소개 영상은 한국어 음성을 먼저 만들고 그 실측 길이에 맞춰 Explainroo로 화면을 렌더한다. 화면 데모는 실제 앱을 브라우저에서 눌러 가며 녹화하고, 포인터·클릭·확대를 나레이션 시각에 맞춰 얹는다. 자막과 합성 음성 고지는 화면에 입히고, 인코딩 전에 자막 길이·겹침·시간을 검사하고, 장면을 한 장에 모은 이미지와 문장 타이밍 표를 영수증에 남긴다.

## 호출

- Claude Code: `/nara-video`
- Codex: `$nara-video`
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 언제 쓰나

- **USE FOR:** "영상 만들어", "설명 영상", "소개 영상", "내레이션 영상", "모션 영상", "데모 영상", "화면 데모 영상", "PR 데모 영상", "PR 증거 영상", "캡처 이어 붙여 영상으로", "녹화에 자막 넣어", "녹화 침묵 잘라", "캐릭터 애니메이션", "졸라맨 영상", "GIF로 만들어", "영상 대본", "대본만 써줘", "nara-video".
- 필요한 것: ffmpeg/ffprobe(`brew install ffmpeg`), Python 3.9 이상(Supertonic 음성은 3.10 이상이나 uv), Pillow(`python3 -m pip install --user pillow`), 한글 글꼴(macOS는 기본 글꼴로 충분). `ffmpeg-full`은 필요 없다(화면 글자는 Pillow로 그린다).
- 준비 점검: 모드를 시작할 때 `python3 assets/preflight.py <모드>`가 필요한 것을 한 번에 확인한다. 에이전트가 설치할 수 있는 것(nara-audio, Supertonic 3, Pillow, Explainroo chrome, Stickman)은 한 번 묻고 설치하고, 사람이 설치할 것(ffmpeg, Node.js, uv, 한글 글꼴)은 명령을 안내한다.
- explainer 추가 준비물: Node 20.11 이상(`npx --yes explainroo@0.6.2`). 음성은 [nara-audio](../nara-audio/README.md) 스킬이 만든다(함께 설치해야 한다). Supertonic 3(로컬 신경망 한국어 음성, 모델과 전용 Python 환경 합쳐 약 530MB), macOS `say`, 사람 녹음 중에서 고르고, 화자를 여럿 두거나 말 속도를 줄마다 바꿀 수 있다.
- character 추가 준비물: Stickman Video Director 설치본(약 570MB, 검증한 버전은 commit `c39778a`)과 그 의존 패키지(`npm ci`). 준비 점검에서 묻고 허락을 받으면 에이전트가 설치한다.
- 가로(16:9)와 세로(9:16, 쇼츠·릴스) 모두 된다. 세로 영상은 자막을 앱 버튼이 덮는 아래쪽보다 조금 위에 둔다.
- 결과 기본 위치: `~/Movies/nara-video/<YYMMDD>-<slug>/`. 같은 이름의 결과가 있으면 덮어쓰지 않는다.
- **DO NOT USE FOR:** 흐름 지도 페이지 녹화 (→ nara-flow-map), 영상 없이 설명 문서·페이지만 (→ nara-explain), 스크린샷 찍기 (→ nara-local-shot), PR 본문에 이미지 첨부 (→ nara-pr), 영상 없이 음성·음악·효과음만 (→ nara-audio).

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
- 조립 입력 형식: [references/manifest.md](references/manifest.md)
- 설명·소개 영상 절차: [references/explainer.md](references/explainer.md)
- 장면 연출 기준: [references/direction.md](references/direction.md)
- 실제 앱 화면 장면(녹화나 캡처): [references/recording-scene.md](references/recording-scene.md)
- 캐릭터 애니메이션 절차: [references/character.md](references/character.md)
