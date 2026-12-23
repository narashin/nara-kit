# 렌더러: 장면을 누가 그리나

nara-video는 대본, 한국어 음성, 시간표, 합성 음성 고지, 음량, 검사를 맡는다. 장면 그림은 내장 Explainroo나 외부 엔진이 그린다. 외부 엔진의 코드는 nara-kit에 복사하지 않는다. 사용자 컴퓨터에 그 엔진을 설치하고, 그 엔진의 SKILL.md 절차를 따르되 아래 "넘기는 것"과 "건너뛰는 단계"만 바꾼다.

## 고르는 기준

| 영상 | 후보 | 고를 때 |
|---|---|---|
| 설명·개념·절차 (`explainer`) | Explainroo `0.6.2` | 추가 설치가 없고 가장 많이 돌려 봤다. 테마 8개. 어두운 기술 설명에 강하다 |
| | HyperFrames `0.10.40` | 밝은 평면 일러스트, 휴대폰 화면, 데이터 그래프처럼 다듬은 화면, Three.js 3D 장면과 시뮬레이션. 영상 종류 문서(3D, 설명, 데이터, 캐릭터, 출시), 디자인 템플릿 13개, 블록 약 450개 |
| 차분한 브랜드·제품 소개 (`explainer`) | motionmaxxing `8c8ec0f` | 절제된 연출, 한 화면에 주인공 하나. 정보가 많은 설명 영상에는 움직임이 모자랐다(아래 "알려진 한계") |
| 사람과 물체가 나오는 설명 (`explainer`, 세로만) | claude-animation-skills `zach-d-films` (`53f914f`), 화면 이름 "3D 만화" | three.js로 그린 만화 사람·소품·불·연기, 슬로모션, 말에 맞춰 튀어나오는 자막. 숫자는 3D 막대와 글자판으로 그린다 |
| 캐릭터 이야기 (`character`) | Stickman Video Director `c39778a` | 승인 절차가 있는 졸라맨 연출. 절차는 [character](character.md) |
| | claude-animation-skills `stick-figure` (`53f914f`) | 만화풍 졸라맨과 방·소품, 효과음 합성, 말에 맞춰 튀어나오는 자막 |

추천은 내용으로 정하고, [제작 계획](plan.md)의 화면 분위기 질문에서 후보를 미리보기와 함께 보여 준다. 사용자가 엔진 이름을 말하면 그 엔진을 쓴다. 엔진별 전체 스타일(HyperFrames 영상 종류와 템플릿, Stickman 스타일, claude-animation-skills 스타일, Explainroo 테마, 지난 결과)은 `assets/catalog.py`가 설명·어울리는 주제·확인 상태와 함께 모으고, 에이전트가 그중 이 대본에 맞는 것을 골라 맨 위에 올린다([제작 계획](plan.md) 2절). 아래 엔진별 "미리보기" 항목은 그 스크립트가 쓰는 출처다. HyperFrames 템플릿 설명은 설치본(없으면 `v0.10.40` 태그)의 `FRAME.md`에서, Stickman 스타일 설명과 그림은 설치본(없으면 고정 commit)의 `references/style-selection.md`와 `assets/style-previews/<ID>.jpg`에서 읽는다. Stickman A 묶음은 외부 영상 생성 모델이 그리는 스타일이라 nara-video로 확인하지 않았고, A8은 스튜디오 이름을 단 스타일이라 뺀다.

**목록에 올리지 않는 것:** 이름이 아니라 생김새로 정한다([스타일 추천 기준](style-picking.md) "넣지 않는 것"). 특정 스튜디오나 게임의 화풍을 그대로 따라 한 스타일(claude-animation-skills의 `kurzgesagt`, `minecraft`, HyperFrames `style-sampling`의 시리즈 템플릿)은 후보와 미리보기에 넣지 않는다. 같은 엔진을 다른 이름으로 부르는 별칭(`zach-3d-films`)도 뺀다. 이름에 창작자 이름이 있어도 흔한 표현이면(`zach-d-films`의 3D 만화, `dan-koe`의 흑백 선) 생김새 이름으로 올린다. 사용자가 뺀 스타일을 이름으로 요청하면 그 이유를 한 줄로 말하고 비슷한 후보를 권한다. claude-animation-skills의 `graph`, `map-route`, `breakdown`, `minimalistic-graphics`, `low-poly`, `dan-koe`는 장면 하나짜리 템플릿이고 이 경로로 돌려 보지 않았다. 쓰면 영수증에 "검증하지 않은 렌더러"라고 적는다.

## 공통 넘기기 규칙

1. **음성과 시간표는 nara-video가 만든다.** `script.json` → `narrate.py` → `narration.wav`, `timeline.json`, `manifest.json`. 엔진은 장면을 `timeline.json`의 줄 시각(`start`, `end`)에 맞춰 그린다. 엔진의 음성 합성(Kokoro, ElevenLabs)과 받아쓰기·단어 정렬(Parakeet, whisper)은 건너뛴다. 셋 다 한국어를 못 하거나 틀린다. HyperFrames 받아쓰기는 한국어에서 줄마다 0~0.7초 어긋났고, 말이 없는 끝부분에 없는 문장을 지어냈다(2026-12-13).
2. **단어 시각이 꼭 필요한 엔진**(motionmaxxing `sync.mjs`, stick-figure 자막)에는 추정값을 넘긴다. 줄의 실측 구간 안에서 어절마다 한글 음절 수에 비례해 시간을 나누고, 쉼표·마침표 뒤에 0.22초 쉼을 둔다. 문장 경계는 실측이라 정확하고, 문장 안 어절은 ±0.2초쯤 어긋날 수 있다. 영수증에 "단어 시각 추정"이라고 적는다.
3. **자막은 한 곳에서만 넣는다.** 엔진 자막이 스타일의 일부면(stick-figure의 튀어나오는 자막) 엔진 자막을 쓰고, 조립 manifest에 `"captions_burned": true`를 둔다. 그 밖에는 엔진 화면에 자막을 넣지 않고 `assemble.py`가 줄 자막을 넣는다. 어느 쪽이든 자막 문장은 음성과 같다.
4. **합성 음성 고지는 엔진 화면에 넣지 않는다.** `assemble.py`가 붙인다. 그래서 motionmaxxing `lint.mjs`의 화면 고지 금지 규칙(C1)에 걸리지 않는다.
5. **한글 글꼴:** 엔진 번들 글꼴에 한글이 없으면 엔진이 쓰는 글꼴 이름 그대로 `@font-face`를 하나 더 선언하고 `unicode-range: U+AC00-D7A3, U+1100-11FF, U+3130-318F`로 한글만 받게 한 뒤, `src: local("Apple SD Gothic Neo")`나 Pretendard 파일을 가리킨다. 첫 프레임 전에 `document.fonts.load('700 40px <글꼴>', '한글')`을 기다린다.
6. **조립은 `assemble.py`가 한다.** 엔진 렌더를 narrate.py manifest의 `video`에 넣는다. 엔진 렌더에 음성이 들어 있으면 `"narration": {"embedded": true, ...}`. 고지, -16 LUFS, SRT, sheet, 움직임 검사가 여기서 붙는다. 외부 엔진 렌더를 이 방식으로 조립하는 것은 Stickman 말고는 아직 돌려 보지 않았다 [미검증: 첫 실제 실행에서 확인].
7. **사용 통계와 로그인은 쓰지 않는다.** 엔진이 "사용 기록을 보낼까요"를 묻게 하는 단계(HyperFrames `events`)는 건너뛰고, 로그인이 필요한 기능(HyperFrames 음악·`share`·Pro 템플릿)은 후보에서 뺀다.
8. **확인한 버전이 아니면** 영수증에 "검증하지 않은 <엔진> 버전"이라고 적는다.

## nara-audio로 음악과 효과음 얹기

엔진에 음악이 없거나 사용자가 새 음악, 특정 효과음을 원할 때만 한다. nara-audio 스킬이 없으면 이 절을 건너뛰고 계획에 "배경음악 없음"으로 적는다.

1. [nara-audio](../../nara-audio/SKILL.md)의 준비 점검을 `music sfx mix`로 돌리고, 그 스킬의 음악·효과음 절차대로 파일을 만든다. 음악 길이는 `timeline.json`의 `total`보다 길어야 한다.
2. 음성은 빼고 음악과 효과음만 섞는다. mix JSON의 `duration_s`에 `total`을, 효과음의 `hit_s`에 장면 `start` + 줄 `at`을 넣는다. 음성을 함께 섞으면 조립할 때 두 번 들린다.
3. 엔진 렌더의 소리를 섞은 파일로 바꾼다: `ffmpeg -i render.mp4 -i bed.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k with-bed.mp4`. 렌더에 이미 쓸 효과음이 있으면 2에서 그 소리도 넣는다.
4. narrate.py manifest의 `video`에 이 파일을 넣고 `"keep_audio": true`로 조립한다. 말하는 동안 낮추기와 최종 음량은 `assemble.py`가 한다.

## HyperFrames

- 확인: 2026-12-13, CLI `hyperframes@0.10.40`, "블루투스의 원리" 설명 영상 1편. 프레임 검토에서 세 엔진 중 가장 다듬어 보였다.
- 설치(에이전트, 준비 점검에서 묻는다): `npx --yes skills add heygen-com/hyperframes --skill hyperframes -g -y`. CLI는 실행할 때 `npx --yes hyperframes@0.10.40`로 받는다(npm 약 120MB). Node.js 22.19 이상.
- 모든 CLI 호출에 `DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1`.
- 넘기는 것: `timeline.json` 줄 시각. 컴포지션 길이는 `total`.
- 건너뛰는 단계: Kokoro 음성(한국어 없음), `transcribe`, 음악 추가(로그인 필요). 배경음악은 [nara-audio](#nara-audio로-음악과-효과음-얹기)로 만들어 얹거나, 만들지 않으면 계획에 "없음"으로 적는다.
- 자막: 화면에 넣지 않는다(`assemble.py`가 넣는다).
- 블록: 장면에 넣을 부품(전환, 그래프, 자막 꾸밈, 3D, 약 450개)은 에이전트가 HyperFrames 스킬 절차대로 장면마다 `catalog --query`(영어)로 찾아 고른다. 사용자에게 묻지 않고, 손으로 그리기 전에 먼저 찾는다. 고른 블록은 영수증의 렌더러 줄에 이름만 적는다.
- 미리보기: 디자인 템플릿 이미지 `https://static.heygen.ai/hyperframes-oss/docs/images/design-templates/<이름>.png`. 이름은 `biennale-yellow`, `blockframe`, `blue-professional`, `bold-poster`, `broadside`, `capsule`, `cartesian`, `cobalt-grid`, `code-editorial`, `coral`, `creative-mode`, `daisy-days`, `editorial-forest`. 설치본의 `assets/frame-presets/<이름>/frame-showcase.html`을 열어도 된다.

## motionmaxxing

- 확인: commit `8c8ec0f`, 2026-12-13에 "블루투스의 원리"(가로)와 "실내운동 작심삼일"(세로 쇼츠) 2편.
- 설치(에이전트): `git clone https://github.com/Tejashmakwana/motionmaxxing ~/.cache/nara-video/motionmaxxing && git -C ~/.cache/nara-video/motionmaxxing checkout 8c8ec0f` (약 46MB). 사용자가 이미 `~/.claude/skills/motionmaxxing`에 설치했으면 그것을 쓴다. 렌더에 Google Chrome이 필요하다.
- 넘기는 것: 음성 `narration.wav`, 단어 시각 추정값(공통 규칙 2)을 엔진 `voice.py`의 `words.json` 형식으로. 그 뒤 `voice.py refine`, `split`, `sync.mjs`는 엔진 그대로.
- 건너뛰는 단계: ElevenLabs 음성·음악·효과음(키 필요). 음악이 없으면 문장 사이가 비어 들린다. [nara-audio](#nara-audio로-음악과-효과음-얹기)로 만들어 얹거나, 만들지 않으면 계획의 음향 줄에 그렇게 적는다.
- 자막: 엔진은 말을 전부 자막으로 쓰지 말라고 하지만 nara-video 규칙이 우선한다. 화면에는 넣지 않고 `assemble.py`가 넣는다.
- 알려진 한계: 움직임 평균이 0.8~1.3/255로 엔진 자신의 사람 영상 기준(중앙값 6.8)보다 한참 낮았다. 설명 영상에서는 비어 보였고, 전파 호가 자막 글자 위를 지나가는 겹침이 엔진 검사를 통과한 채 남았다. Homebrew ffmpeg 8에는 `drawtext`가 없어 `look.py`의 시트 생성이 실패한다. 이때 시트 타임코드만 빼고 돌린다.
- 미리보기: 엔진 자체에 스타일 목록이 없다(영상마다 연출을 새로 정한다). 이전 결과의 시트를 쓴다: `~/Movies/nara-video/261213-bluetooth-compare/hyperframes-motionmaxxing/contact-sheet.jpg`처럼 사용자 컴퓨터에 있는 것만.

## claude-animation-skills 3D 만화 (`zach-d-films`)

- 확인: commit `53f914f`, 2026-12-15 "가을에 산불 위험이 커지는 이유" 세로 1편(86초, 24컷). preflight 이름은 `--renderer cartoon-3d`, 모드는 `explainer` 그대로다.
- 설치(에이전트): `stick-figure`와 같은 저장소와 `kit/setup.sh`. 오디오 환경(`kit/.venv`)은 필요 없다. 엔진은 소리 없는 영상만 만들고 음성은 `assemble.py`가 얹는다.
- 화면: 720×1280으로 렌더해 1080×1920으로 키운다. 세로만 된다. 가로가 필요하면 다른 렌더러를 권한다.
- 프로젝트: `cp -R <저장소>/skills/zach-d-films/engine <결과 폴더>/proj && ln -s <저장소>/kit/node_modules <결과 폴더>/proj/node_modules`. 예제 컷(갑옷과 총알)은 지우고 `src/shots.js`를 새로 쓴다. 산불, 연기, 비, 바람, 낙엽, 막대, 글자판처럼 엔진에 없는 소품은 `src/world.js` 같은 파일에 작은 함수로 만든다. 사람은 엔진 `makeHuman`에 갑옷이 없는 이름(`'plain'`)을 넘기고 옷 재질만 바꿔 쓴다.
- 넘기는 것: `timeline.json`. 컷 경계와 소품이 나오는 시각을 줄의 절대 시각(장면 `start` + 줄 `at`)에 맞춘다. 컷은 2~6초, 말 한 줄에 컷 하나가 기준이다.
- 자막: 엔진 자막(1~3어절, 아래 3분의 1)을 쓴다. `captions.py`와 `kit/words.py`(Parakeet, 한국어 불가)는 건너뛰고, 공통 규칙 2의 추정 단어 시각으로 2어절씩 묶은 `CAPTIONS`를 만든다. 조립은 `"captions_burned": true`.
- 한글 글꼴: 자막 글꼴 `Cap`에 공통 규칙 5를 적용한다(`local('Apple SD Gothic Neo Bold')`). 3D 글자판은 canvas에 같은 글꼴로 그리므로, `main.js`의 `window.ready`가 `document.fonts.load('700 50px Cap', '가을')`을 기다리게 한다.
- 세로 화면은 좁다(fov 38에서 가로 약 22°). 첫 스틸 25장 중 9장에서 숫자 글자판, 표지판, 사람이 화면 밖으로 잘렸다. 카메라를 대상에서 6~9m 떨어뜨리고 글자판 높이를 0.3~0.7m로 둔 뒤 다시 스틸을 본다.
- 스틸: `node render.mjs stills <시각,...> stills`로 컷마다 한 장씩 뽑아 한 장의 시트로 이어 보고 고친다.
- 미리보기: 설치본 `docs/skills.jpg`의 첫 번째 칸(`crop: [0, 0, 0.1667, 1]`), 또는 이전 결과의 시트.

## claude-animation-skills `stick-figure`

- 확인: commit `53f914f`, 2026-12-13 "실내운동 작심삼일" 세로 쇼츠 1편(58.4초, 렌더 74초).
- 설치(에이전트): `git clone https://github.com/artemnovitckii/claude-animation-skills ~/.cache/nara-video/claude-animation-skills && git -C ~/.cache/nara-video/claude-animation-skills checkout 53f914f && bash ~/.cache/nara-video/claude-animation-skills/kit/setup.sh`. three.js·Playwright(`kit/node_modules` 약 43MB)와 Chromium(약 450MB)을 받는다. 저장소의 `install.sh`는 돌리지 않는다. 목록에서 뺀 스타일까지 `~/.claude/skills`에 링크하기 때문이다. `setup.sh --voice`도 돌리지 않는다(Kokoro·Parakeet 약 1GB, 둘 다 한국어 불가). 대신 `make.sh`와 `audio.py`가 쓰는 `kit/.venv`를 만든다: `uv venv -p 3.12 kit/.venv && uv pip install --python kit/.venv/bin/python numpy scipy soundfile`.
- 넘기는 것: 엔진 `tools/tts_kokoro.py`와 같은 규약의 파일. 문장 사이 0.12초로 이은 `audio/vo_kokoro.wav`와 `audio/lines.json`을 narrate.py 결과로 만들고, `make.sh`의 `keep` 모드가 그대로 받게 한다. 단어 시각은 공통 규칙 2로 `words_new.json`, `words_ref.json`, `warp.json`, `web/words.js`, `web/warp.js`를 만든다(엔진 `align.py` 출력과 같은 형식).
- 건너뛰는 단계: `tts_kokoro.py`, `align.py`.
- 자막: 엔진 자막(최대 2어절, 13자 묶음)을 쓴다. 조립은 `"captions_burned": true`.
- 한글 글꼴: 자막 글꼴 Poppins에 공통 규칙 5를 적용하고, `engine/tools/render.js`의 글꼴 대기에 한글 한 구절을 더한다.
- 소품: 엔진 예제(해적)는 바꾼다. 이야기에 맞는 소품을 엔진의 `env` 그리기 방식으로 새로 그리고, 캐릭터 리그·카메라·전환·효과음 함수는 엔진 것을 쓴다.
- 미리보기: 설치본 `docs/skills.jpg`의 두 번째 칸(가로 6등분 중 `crop: [0.1667, 0, 0.3333, 1]`), 또는 이전 결과의 시트.
