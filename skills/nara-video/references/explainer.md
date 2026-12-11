# explainer: 음성 먼저, 화면은 실측 길이에 맞춰

Explainroo `0.6.2`는 한국어를 받지 않는다(언어 목록 `en, es, fr, it, pt-br, hi, ja, zh, de`). 그래서 화면은 내레이션 없이 렌더하고, 한국어 음성·자막·고지는 `assemble.py`가 붙인다. 렌더의 배경음악과 효과음은 버리지 않고 음성 밑에 깐다. 이 순서로 한국어 영상이 되는 것은 2026-12-10~11에 실제 렌더로 확인했다. 버전을 올리면 아래 `video.json` 키와 장면 머리 문법을 다시 확인한다.

## 1. 대본 JSON

대본은 이 스킬이 쓴다. 사용자가 대본 파일을 주면 그대로 쓰고 아래 "대본 확인"을 건너뛴다.

```json
{
  "title": "재시도",
  "voice": {"engine": "supertonic", "voice": "F2", "speed": 1.05},
  "lead": 0.3, "hold": 0.6, "gap": 0.25, "fps": 30,
  "scenes": [
    {"id": "problem", "picture": "외부 API 상자에 빨간 X가 뜬다",
     "lines": [{"caption": "외부 API는 가끔 실패합니다.", "direction": "말이 끝날 때 X가 크게 흔들린다",
                "angle": "왜", "source": "docs/explain/retry.html 배경"}]},
    {"id": "retry", "seconds": 7, "transition": "fade", "picture": "0.5초·1초·2초 시계 세 개가 차례로 켜진다",
     "lines": [{"caption": "0.5초, 1초, 2초 간격으로 다시 시도합니다.",
                "spoken": "영 점 오 초, 일 초, 이 초 간격으로 다시 시도합니다."}]}
  ]
}
```

- `id`는 영문·숫자·밑줄이고 대본 안에서 겹치면 안 된다. Explainroo `scenes.js`의 함수 이름이 된다.
- `picture`는 그 장면에 무엇을 그릴지 한 문장. 3단계에서 `scenes.js`를 쓸 때 읽는다.
- `caption`은 화면 원문, `spoken`은 낭독 원고. 숫자·단위·기호가 있으면 `spoken`을 따로 쓴다. 없으면 `caption`을 읽는다.
- `direction`(선택)은 그 줄이 나오는 동안 화면에서 일어날 일 한 문장. narrate가 `timeline.json`의 줄에 그대로 옮기고, 3단계에서 그 줄의 `at`에 맞춰 그린다. 음성에는 영향이 없다. Supertonic은 빠르기만 바꿀 수 있어서 "강조해서", "슬프게" 같은 지시는 화면 연출로만 살린다.
- `angle`과 `source`(선택)는 그 줄이 맡은 각도와 근거(아래 "대본 쓰기"). 대본 표의 각도·근거 칸을 이 두 값으로 다시 만든다. narrate는 읽지 않아서 음성과 화면에는 나오지 않는다.
- `voice.engine`:
  - `supertonic`(기본): 로컬 신경망 음성 Supertonic 3. 화자는 여성 `F1`~`F5`, 남성 `M1`~`M5`, 기본 `F2`. `voice` 안의 `"speed"`(기본 1.05)로 빠르기를 조절한다. 같은 문장은 실행마다 같은 소리·길이로 나온다. 처음 한 번 `python3 <skill>/assets/supertonic.py --install`이 필요하다(모델과 전용 Python 환경 약 530MB, 해시 검증). 설치를 누가 언제 돌리는지는 SKILL.md 첫 문단을 따른다. 준비가 안 됐으면 narrate가 종료 코드 3과 이 명령을 낸다.
  - `say`: macOS 내장(기본 화자 `Yuna`). 설치가 필요 없지만 억양이 기계적이라 초안 확인용으로만 쓴다.
  - `recording`: 사람 녹음. `"dir": "rec/"` 안에 `<장면id>-<줄번호>.wav|m4a|mp3|aiff|flac`.
- `transition`은 장면 전환(`fade`, `slide`, `push`, `wipe`, `zoom`, `brush`, `cut`). 주지 않으면 테마의 전환을 쓴다. 글자가 있는 장면은 비우거나 `fade`로 둔다([direction](direction.md)). 이 예시가 `push`였을 때 그대로 베껴 쓴 대본이 나왔다. 전환이 있어도 장면 길이와 영상 전체 길이는 바뀌지 않는다(2026-12-11 실측: 5장면 29.5초 그대로).
- `seconds`를 주면 그 장면은 그 길이 이상이다. 음성이 넘치면 실패한다. 주지 않으면 `lead + 음성 + 줄 사이 gap + hold`를 프레임 단위로 올린 길이다(최소 1초).
- 길이는 narrate 뒤 `timeline.json`의 `total`로 본다(Supertonic 한국어는 초당 약 7~8글자). 목표보다 15% 넘게 길면 원고를 줄이고, 15% 넘게 짧으면 문장을 더하거나 장면 `seconds`로 여백을 늘린다.

### 대본 쓰기

대본을 쓰기 전에 **내용 지도**를 만든다. 영상이 한 방향(화면에서 무엇을 누르나, 정의 하나)만 따라가면 보는 사람이 "왜"와 "안 보이는 규칙"을 놓친다. 주제가 무엇이든 아래 각도마다 재료에서 확인한 사실을 한두 줄씩 적고, 각 사실 옆에 출처(문서의 절, `path:line`, 사용자가 준 자료)를 단다.

| 각도 | 묻는 것 | 예: 기능 변경 | 예: 개념 설명 |
|---|---|---|---|
| 왜 | 무엇이 불편하거나 궁금한가 | 지금 방식의 문제 | 이 개념이 필요한 상황 |
| 무엇 | 한 문장으로 무엇인가, 무엇이 달라지나 | 이전과 이후 | 핵심 정의와 비유 |
| 어떻게 | 어떤 순서로 움직이나 | 사용 흐름, 요청 흐름 | 동작 순서 |
| 안 보이는 규칙 | 화면이나 정의에 드러나지 않는 검사·제약·실패 처리 | 서버 검증, 권한, 트랜잭션 | 한계, 비용, 전제 |
| 헷갈리는 경우 | 비슷해 보여도 다르게 동작하는 갈래, 흔한 오해 | 경로별로 다른 결과 | 닮은 개념과의 차이 |
| 그래서 | 보고 나서 무엇을 하면 되나 | 리뷰할 곳 | 적용할 곳 |

- 재료: 코드가 아닌 주제(개념, 제품 소개, 절차)는 사용자가 준 자료와 확인 가능한 출처로 채운다. 주제가 코드면 코드를 직접 읽는다. 코드 변경(PR, 브랜치, 커밋)이면 그 변경의 nara-explain 설명 문서(`docs/explain/<대상>.html`)를 재료로 쓰고, 없으면 같은 세션에서 nara-explain [change-html](../../nara-explain/references/change-html.md)의 절차(근거 수집, 템플릿, 검사기)대로 그 문서를 먼저 만든 뒤 쓴다. 그 파일이 없으면(nara-explain 미설치) 같은 각도를 diff와 호출부를 직접 읽어 채운다. 개발자용 설명 문서의 절은 각도와 이렇게 맞는다: 배경=왜, 직관=무엇, 흐름=어떻게, 꼭 볼 곳=안 보이는 규칙, 이해 확인=헷갈리는 경우. 그래서는 문서 전체에서 보는 사람이 할 일을 뽑는다. 비개발 독자용 문서처럼 이 절이 없으면 절 이름 대신 내용으로 각도를 채운다.
- 어느 주제든 출처를 못 찾은 사실은 대본에 넣지 않거나 그 줄에 `[UNVERIFIED]`를 단다. 각도 하나의 재료가 통째로 없으면 지어내지 않고 `안 다룸: <각도> (재료 없음)`으로 남긴 뒤, 무엇이 있으면 채울 수 있는지 대본 표 위에 한 줄로 묻는다.
- 영상 길이에 맞춰 각도를 고른다. 1분이 넘으면 여섯 각도를 다 넣는다. 1분 안쪽이면 "왜, 무엇, 어떻게, 안 보이는 규칙"을 먼저 넣고, 나머지는 길이가 되면 넣는다. 사용자가 길이나 구성을 정해 줬으면 그것이 먼저다. 뺀 각도는 대본 표 아래에 `안 다룸: <각도> (<이유>)` 한 줄로 남긴다.
- 화면(캡처·녹화)은 그 화면이 보여 주는 각도의 그림으로만 쓴다. 보통 "어떻게"다. 화면 장면이 전체 장면의 절반을 넘으면 다른 각도가 빠진 것이다.
- 동작을 말하는 문장에는 어느 경우의 동작인지 붙인다("월 결제면 ...", "연 결제면 ..."). "항상", "모두", "거부한다" 같은 범위 말은 출처가 그 범위를 보여 줄 때만 쓴다.
- 줄마다 근거를 `script.json`의 `source`에 적는다(예: `"source": "docs/explain/retry.html 흐름 · src/client.ts:88"`, `"source": "요금 안내 문서 환불 절"`).


- 주제가 코드·PR·프로젝트면 [nara-explain의 "explain에서 더 지킬 것"](../../nara-explain/references/formats-by-audience.md)을 따른다. 장면 문장마다 코드에서 확인한 사실과 대조하고, 확인 못 한 것은 빼거나 표에 `[UNVERIFIED]`로 표시하고, 발표·외부 공유 대상이면 사내 흔적을 지운다. 그 파일이 없으면(nara-explain 미설치) 이 문장의 규칙만 지킨다.
- 재료로 쓴 설명 문서가 있으면 그 문서에 없는 사실을 더하지 않는다.
- 누가 볼지 사용자가 말하지 않았으면 가정한 대상을 대본 표 위에 한 줄로 적는다.
- 사용자가 정해 준 문장("마지막 문장은 ...로 끝내")은 화면 원문에 글자 그대로 둔다.
- 길이는 쓰는 단계에서 미리 잰다. 낭독 원고 글자 수를 초당 7~8글자로 나누고 장면마다 여백 약 1초를 더한다.

### 대본 확인

대본을 쓴 뒤, 음성을 만들기 전에 멈춘다. 대본은 결과 폴더의 `script.json`(`~/Movies/nara-video/<YYMMDD>-<slug>/script.json`)에 저장하고 아래 표를 보여 준다. 그림·연출 칸에는 장면 첫 줄에 `picture`, 각 줄에 `direction`을 적는다. 낭독 원고가 화면 원문과 같으면 `(같음)`.

```
| # | 장면 | 각도 | 화면 원문 | 낭독 원고 | 그림·연출 | 근거 |
```

표 아래에 `안 다룸:` 줄을 둔다. 다 다뤘으면 `안 다룸: 없음`.

- "진행"이나 같은 뜻의 답을 받으면 2단계로 간다. 답이 없으면 진행하지 않는다.
- 번호로 고칠 곳을 받으면 그 줄만 고치고 표를 다시 보여 준다.
- `대본만`으로 불렸으면 여기서 끝낸다. 나중에 그 `script.json` 경로를 주고 다시 부르면 확인 없이 2단계부터 한다.

## 2. 음성과 시간표

```bash
python3 <skill>/assets/narrate.py script.json <work>/voice
```

`<work>/voice/`에 줄마다 WAV, 전체 `narration.wav`, `timeline.json`(장면 시작·길이·`picture`·전환, 줄마다 장면 안 시각 `at`과 길이 `seconds`), `explainroo-script.md`(장면 머리), `manifest.json`(조립용, 경로는 모두 절대 경로, `video`는 자리표시자 `RENDER.mp4`)이 생긴다. 종료 코드 1의 넘침 메시지가 나오면 장면을 나누거나 `seconds`를 늘린다. 음성을 자르지 않는다.

## 3. 화면 렌더

Node, chrome, Playwright ffmpeg는 [준비 점검](../SKILL.md)의 `preflight.py explainer`가 이미 확인했다. 렌더가 그래도 브라우저 문제로 실패하면 `npx --yes explainroo@0.6.2 doctor` 출력을 그대로 전한다. Explainroo 음성 관련 항목(`voice runtime`, `voice model`, `speech check model`)은 이 경로에서 쓰지 않으니 `missing`이어도 된다.

`<work>/proj/`에 네 파일을 둔다.

- `video.json`: 아래에서 시작한다.

```json
{"title": "<제목>", "theme": "midnight", "size": "16:9", "music": {"volume": 0.2}, "captions": true,
 "watermark": false, "defaults": "0.6", "language": "en", "pace": 1, "end": 0}
```

  - `theme`: 대상에 맞춰 고른다. 개발자·기술 설명은 `midnight`(어두운 배경에 빛나는 색, 줌 전환, tech 음악), 제품·서비스 소개는 `clean`, 밝고 차분한 사내 공유는 `studio`, 강의는 `editorial`이나 `chalk`, 손그림 느낌은 `paper`, 설계도 느낌은 `blueprint`. 고른 이유를 영수증에 한 줄 남긴다.
  - `music`: 테마의 배경음악을 켠다. 음량 기본은 0.2다(0.4는 음성 밑에서도 크다는 청취 피드백, 2026-12-11). 조립기가 음성이 나오는 동안 음악과 효과음을 자동으로 낮춘다(덕킹). 음악이 필요 없는 영상만 `false`.
  - `captions: true`: Explainroo가 자막 자리를 비워 둔다. 장면에 말이 없어서 Explainroo는 자막을 그리지 않고, `s.safe`만 자막 띠 위에서 끝난다(16:9에서 1004px → 871px). 한 줄 자막은 장면 요소를 가리지 않는다. 두 줄 자막은 위로 약 30px 더 올라오므로 요소의 아래 끝을 `s.safe` 높이의 90% 위에 둔다. `false`로 두면 아래쪽 요소가 자막에 가린다.
  - `language: "en"`(장면에 말이 없으니 쓰이지 않음), `watermark: false`, `end: 0`(마지막 장면 뒤 여분 없음).
  - 쇼츠·릴스용이면 `"size"`를 `"shorts"`나 `"reels"`로 바꾼다(1080×1920). `"9:16"`도 세로로 렌더되지만 `s.safe`가 앱 버튼 자리까지 내려간다. 요소는 가로로 늘어놓지 말고 `s.cx`에 위에서 아래로 쌓는다. 세로에서는 자동 카메라가 새로 나온 요소를 따라가서 앞서 나온 요소가 화면 밖으로 밀린다. 한 장면의 요소가 함께 보여야 하면 장면 첫 줄에 `s.camera([])`를 둔다. `check`가 내는 "2초마다 그림이 바뀌어야 한다" HINT는 오류가 아니지만, 따르면 덜 정적이다.
- `script.md`: `explainroo-script.md`를 그대로 복사한다. 장면마다 `## <id> {min=<초>}`(전환을 정했으면 `, transition=<이름>`)이고 본문은 비어 있다. 길이를 손으로 바꾸지 않는다.
- `motion.js`: `<skill>/assets/motion.js`를 그대로 복사한다. `scenes.js`가 불러 쓰는 움직임 도우미다.
- `scenes.js`: 장면 함수마다 `timeline.json`의 `picture`대로 그림을 그리고, 줄에 `direction`이 있으면 그 줄의 `at`에 맞춰 그 일을 일으킨다. 연출 기준은 [direction](direction.md)이고, 이 단계의 품질은 거의 여기서 갈린다. `script.md`에 말이 없으므로 요소의 `at`은 장면 시작부터의 초(숫자)로만 쓴다. scene-api 문서 예시의 단어 신호(`at: 'resolver'`)는 여기서 오류가 난다. 문법은 `npx --yes explainroo@0.6.2 docs scene-api`.

```bash
cd <work>/proj
npx --yes explainroo@0.6.2 check .      # 0 error(s), 경고도 0이 될 때까지 scenes.js를 고친다
npx --yes explainroo@0.6.2 sheet .      # 영상 전체에서 고르게 뽑은 12프레임, out/sheet.jpg. 직접 열어 본다
npx --yes explainroo@0.6.2 render .     # out/video.mp4
```

`check`가 낸 경고(겹침, 잘린 글자, 표시가 글자를 가림)는 `scenes.js`를 고쳐 없앤다. 렌더 길이가 `timeline.json`의 `total`과 한 프레임 넘게 다르면 멈추고 보고한다. 음성 먼저 짜는 이 방식의 전제가 깨진 것이다.

## 4. 조립

`voice/manifest.json`의 `"video"`를 렌더 파일의 절대 경로(`<work>/proj/out/video.mp4`)로 바꿔 `assemble.py`에 넘긴다. 상대 경로를 쓰면 manifest가 있는 `voice/` 폴더 기준이라 `../proj/out/video.mp4`가 된다. manifest의 `keep_audio: true` 때문에 렌더의 음악과 효과음이 음성 밑에 깔리고, 음성이 나오는 동안 자동으로 낮아진다. 최종 음량은 약 -16 LUFS로 맞춘다. 조립 sheet는 문장마다 가운데 프레임만 보여 주므로, 문장 뒤쪽에 나오는 요소는 `npx --yes explainroo@0.6.2 still . <장면>@<초>`로 따로 본다. 결과의 문장 표를 영수증에 붙이고 `human_action: listen`을 남긴다.

제품 화면을 녹화나 캡처로 장면에 넣으려면 [화면 장면](recording-scene.md)을 따른다.
