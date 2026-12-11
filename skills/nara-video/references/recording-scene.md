# 녹화 장면: explainer 장면을 실제 앱 화면으로 채운다

explainer 영상의 한 장면에 그린 그림 대신 실제 앱 화면을 넣을 때 따른다. PR에서 바뀐 화면을 보여 주는 영상이 대표적이다. Explainroo `record`가 진짜 브라우저에서 앱을 눌러 가며 녹화하고, `s.recording`이 그 녹화를 브라우저 테두리 안에서 포인터, 클릭 링, 확대와 함께 재생한다.

대본, 음성, 렌더, 조립은 [explainer](explainer.md)와 같다. 나레이션과 배경음악도 explainer처럼 기본으로 켜고, 사용자가 "소리 없이", "음악 빼고"라고 하면 그것만 끈다. 소리 없이 만들면 음성 대신 장면 길이를 직접 정하고, 조립 manifest의 `narration`을 뺀다. 이 문서는 녹화 장면 때문에 달라지는 것만 적는다.

## 1. 대본

[explainer](explainer.md) 1단계와 같다. PR 화면 영상이면 장면은 보통 둘이다.

- `intro`: 무엇이 바뀌었는지 한 문장. 화면에는 제목 카드를 둔다.
- `screen`: 녹화 장면. 줄마다 그 줄을 말하는 동안 일어날 동작 하나를 `direction`에 적는다(예: "상세 보기 클릭", "합계로 확대").

동작 설명은 실제로 녹화할 단계와 1:1로 맞춘다. 화면에 없는 버튼이나 결과를 대본에 쓰지 않는다. 숫자는 화면 원문 그대로 자막에 두고 낭독 원고만 읽는 형태로 쓴다.

## 2. 음성과 시간표

[explainer](explainer.md) 2단계대로 `narrate.py`를 돌린다. `timeline.json`의 녹화 장면 줄마다 `at`(장면 안 시작 시각)과 `seconds`가 나온다.

## 3. 녹화

앱이 이 컴퓨터에서 떠 있어야 한다. PR이면 그 브랜치를 띄운다(nara-pr이 부를 때는 임시 워크트리). 기준 환경이나 운영 화면은 녹화하지 않는다.

`<work>/proj/recordings/<이름>.json`에 단계를 쓴다. 형식과 단계 종류는 `npx --yes explainroo@0.6.2 docs product-demos`의 "Recording the real app"에 있다.

```json
{
  "url": "http://localhost:3000/orders/42",
  "viewport": { "width": 1120, "height": 468 },
  "steps": [
    { "do": "wait", "seconds": 1 },
    { "do": "click", "text": "환불 요청" },
    { "do": "zoom", "selector": "#refund-status" },
    { "do": "wait", "seconds": 2 },
    { "do": "zoom" }
  ],
  "blur": [{ "selector": ".email" }]
}
```

- 단계의 `text`와 `selector`는 짐작하지 않는다. `npx --yes explainroo@0.6.2 record <work>/proj --inspect <url> --viewport 1120x468`가 보여 준 값을 그대로 쓴다.
- viewport는 `check`가 권하는 모양으로 한다. 1280×720 같은 기본 크기는 16:9 영상의 브라우저 틀 안에서 16px 글자가 24px 아래로 작아져 경고가 난다. 1120×468에서 경고가 없었다.
- 사람 이름, 이메일, 전화번호, 고객 식별자가 보이는 곳은 `blur`로 가린다. 가릴 수 없으면 녹화하지 않고 알린다.

```bash
cd <work>/proj && npx --yes explainroo@0.6.2 record . <이름>
```

`build/record/<이름>/step-<n>.png`를 열어 단계마다 맞는 요소를 찾았는지 본다. 틀린 요소를 찾아도 녹화는 끝까지 되기 때문이다.

## 4. 장면과 렌더

`<work>/proj/`의 나머지 파일은 [explainer](explainer.md) 3단계와 같다(`video.json`, `script.md`, `motion.js`). 테마는 사내 공유면 `studio`, 제품 소개면 `clean`. `music`은 켠다.

`scenes.js`의 녹화 장면은 녹화를 재생하고, 단계를 대사 시각에 묶는다.

```js
screen(s) {
  s.recording('<이름>', {
    frame: 'browser', url: '<보일 주소>',
    from: <녹화 로그 첫 단계의 start>,
    cues: { <단계 번호>: <초>, ... },
    speed: 'fit',
  });
}
```

- `from`: `assets/recordings/<이름>.log.json`의 첫 단계 `start`. 페이지가 뜨는 동안의 빈 화면을 건너뛴다.
- `cues`: 동작 단계마다 그 동작을 말하는 줄의 `at + min(1.3, seconds / 2)`초. 말이 시작되고 조금 뒤에 클릭이나 확대가 일어난다. 확대를 푸는 마지막 `zoom` 단계는 장면 끝 1.5초 전.
- `speed: 'fit'`: 녹화가 장면보다 길면 빠르게 재생해 장면 안에 끝낸다. `check`가 "cut off" 경고를 내면 이것부터 넣는다.

`check`(경고 0), `sheet`, `render`는 explainer 3단계와 같다.

## 5. 조립

`voice/manifest.json`의 `"video"`를 렌더 경로로 바꾸고, `"motion_check": false`로 둔다. 화면 움직임 검사는 그린 장면이 계속 움직이도록 만든 기준이라, 동작 사이에 멈춰 있는 앱 녹화는 정상이어도 떨어진다(시험 영상: 움직이는 구간 29%, 기준 50%). 그다음 `assemble.py`로 조립한다. 음악과 클릭 효과음은 음성 밑에 깔리고 말하는 동안 낮아진다.

sheet를 열어 클릭과 확대가 말하는 줄과 같은 장면 모음 칸에 있는지 보고, 음성은 사람이 들어야 한다. PR에 붙이려면 MP4 경로를 `nara-pr`에 넘긴다.
