# explainer: 음성 먼저, 화면은 실측 길이에 맞춰

Explainroo `0.6.2`는 한국어를 받지 않는다(언어 목록 `en, es, fr, it, pt-br, hi, ja, zh, de`). 그래서 화면만 내레이션 없이 렌더하고, 한국어 음성·자막·고지는 `assemble.py`가 붙인다. 근거와 실측은 ADR-0004에 있다. 버전을 올리면 아래 `video.json` 키와 장면 머리 문법을 다시 확인한다.

## 1. 대본 JSON

```json
{
  "title": "재시도",
  "voice": {"engine": "say", "voice": "Yuna"},
  "lead": 0.3, "hold": 0.6, "gap": 0.25, "fps": 30,
  "scenes": [
    {"id": "problem", "picture": "외부 API 상자에 빨간 X가 뜬다",
     "lines": [{"caption": "외부 API는 가끔 실패합니다."}]},
    {"id": "retry", "seconds": 7, "picture": "0.5초·1초·2초 시계 세 개가 차례로 켜진다",
     "lines": [{"caption": "0.5초, 1초, 2초 간격으로 다시 시도합니다.",
                "spoken": "영 점 오 초, 일 초, 이 초 간격으로 다시 시도합니다."}]}
  ]
}
```

- `id`는 영문·숫자·밑줄이고 대본 안에서 겹치면 안 된다. Explainroo `scenes.js`의 함수 이름이 된다.
- `picture`는 그 장면에 무엇을 그릴지 한 문장. 3단계에서 `scenes.js`를 쓸 때 읽는다. 대본이 `nara-explain`에서 왔으면 코드로 확인한 사실만 담겨 있으니 그대로 따른다.
- `caption`은 화면 원문, `spoken`은 낭독 원고. 숫자·단위·기호가 있으면 `spoken`을 따로 쓴다. 없으면 `caption`을 읽는다.
- `voice.engine`: `say`(macOS 내장, 기본 화자 `Yuna`, 합성 음성) 또는 `recording`(사람 녹음, `"dir": "rec/"` 안에 `<장면id>-<줄번호>.wav|m4a|mp3|aiff|flac`).
- `seconds`를 주면 그 장면은 그 길이 이상이다. 음성이 넘치면 실패한다. 주지 않으면 `lead + 음성 + 줄 사이 gap + hold`를 프레임 단위로 올린 길이다(최소 1초).
- 쓰기 전에 낭독 원고의 예상 길이를 본다. 목표 길이보다 15% 이상 길면 원고를 먼저 줄인다.

## 2. 음성과 시간표

```bash
python3 <skill>/assets/narrate.py script.json <work>/voice
```

`<work>/voice/`에 줄마다 WAV, 전체 `narration.wav`, `timeline.json`(장면 시작·길이·`picture`, 줄마다 장면 안 시각 `at`), `explainroo-script.md`(장면 머리), `manifest.json`(조립용, 경로는 모두 절대 경로, `video`는 자리표시자 `RENDER.mp4`)이 생긴다. 종료 코드 1의 넘침 메시지가 나오면 장면을 나누거나 `seconds`를 늘린다. 음성을 자르지 않는다.

## 3. 화면 렌더

먼저 `npx --yes explainroo@0.6.2 doctor`로 `chrome`이 `ready`인지 본다. Node(20.11 이상)나 npx가 없거나 chrome이 준비 안 됐으면 영상을 만들지 않고 그 사실과 doctor 출력을 전한다. 음성 모델(`voice runtime`, `voice model`)은 이 경로에서 쓰지 않으니 `missing`이어도 된다.

`<work>/proj/`에 세 파일을 둔다.

- `video.json`: 아래 그대로. `captions: false`(자막은 조립기가 입힘), `watermark: false`, `end: 0`(마지막 장면 뒤 여분 없음), `language: "en"`(장면에 말이 없으니 언어는 쓰이지 않음). 쇼츠·릴스용이면 `"size"`를 `"shorts"`나 `"reels"`로 바꾼다(1080×1920). `"9:16"`도 세로로 렌더되지만 `s.safe`가 화면 아래까지 내려가서, 조립기가 입히는 자막(화면 높이 70~80% 띠)이 아래쪽 요소를 가린다. 플랫폼 크기를 주면 `s.safe`가 앱 버튼과 자막 자리 위에서 끝난다. 요소는 가로로 늘어놓지 말고 `s.cx`에 위에서 아래로 쌓는다. 세로에서는 자동 카메라가 새로 나온 요소를 따라가서 앞서 나온 요소가 화면 밖으로 밀린다. 한 장면의 요소가 함께 보여야 하면 요소마다 `camera: false`를 준다. 세로에서 `check`가 내는 "2초마다 그림이 바뀌어야 한다" HINT는 오류가 아니다. 문장 하나가 길면 그 사이에 요소를 하나 더 띄우거나 `s.short.punch`로 화면을 움직인다.

```json
{"title": "<제목>", "theme": "studio", "size": "16:9", "music": false, "captions": false,
 "watermark": false, "defaults": "0.6", "language": "en", "pace": 1, "end": 0}
```

- `script.md`: `explainroo-script.md`를 그대로 복사한다. 장면마다 `## <id> {min=<초>, transition=cut}`이고 본문은 비어 있다. 길이를 손으로 바꾸지 않는다.
- `scenes.js`: 장면 함수마다 `timeline.json`의 `picture`대로 그림을 그린다. 요소의 `at`은 `timeline.json`에서 그 장면의 줄 `at`을 보고, 그 문장이 가리키는 것이 말과 함께 나타나게 정한다. 첫 장면의 첫 요소는 `at: -1`로 두어 첫 프레임이 비지 않게 한다. 문법은 `npx --yes explainroo@0.6.2 docs scene-api`.

```bash
cd <work>/proj
npx --yes explainroo@0.6.2 check .    # 0 error(s)여야 렌더
npx --yes explainroo@0.6.2 render .   # out/video.mp4
```

`check`가 낸 문제(겹침, 잘린 글자)는 `scenes.js`를 고쳐 없앤다. 렌더 길이가 `timeline.json`의 `total`과 한 프레임 넘게 다르면 멈추고 보고한다(ADR-0004의 뒤집을 조건).

## 4. 조립

`voice/manifest.json`의 `"video"`를 렌더 파일의 절대 경로(`<work>/proj/out/video.mp4`)로 바꿔 `assemble.py`에 넘긴다. 상대 경로를 쓰면 manifest가 있는 `voice/` 폴더 기준이라 `../proj/out/video.mp4`가 된다. Explainroo가 넣은 효과음 트랙은 내레이션이 있으면 쓰지 않는다. 결과의 문장 표를 영수증에 붙이고 `human_action: listen`을 남긴다.

제품 화면을 실제로 녹화해 보여 주고 싶으면 Explainroo `record`와 `s.recording`(포인터, 클릭, 확대)을 같은 장면 안에서 쓴다. 절차는 `npx --yes explainroo@0.6.2 docs product-demos`.
