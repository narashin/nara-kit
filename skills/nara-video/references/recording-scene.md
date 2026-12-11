# 화면 장면: explainer 장면을 실제 앱 화면(녹화나 캡처)으로 채운다

explainer 영상의 한 장면에 그린 그림 대신 실제 앱 화면을 넣을 때 따른다. PR에서 바뀐 화면을 보여 주는 영상이 대표적이다. 재료는 둘 중 하나다. 앱이 이 컴퓨터에서 뜨면 Explainroo `record`로 진짜 브라우저에서 눌러 가며 녹화하고, `s.recording`이 그 녹화를 브라우저 테두리 안에서 포인터, 클릭 링, 확대와 함께 재생한다(3~4절). 사용자가 캡처 이미지만 주면 캡처를 장면 재료로 쓰고 확대와 강조 표시를 얹는다(아래 "캡처로 만들 때"). 앱을 띄울 수 없거나 캡처에 가려야 할 값(이메일, 토큰, QR)이 많거나 여러 화면을 한 흐름으로 잇고 싶으면, 캡처나 화면 코드를 보고 화면을 다시 그린다(아래 "다시 그려서 만들 때"). 어느 쪽이든 캡처를 그대로 이어 붙이지 않는다. 그건 evidence 모드다.

대본, 음성, 렌더, 조립은 [explainer](explainer.md)와 같다. 나레이션과 배경음악도 explainer처럼 기본으로 켜고, 사용자가 "소리 없이", "음악 빼고"라고 하면 그것만 끈다. 소리 없이 만들면 음성 대신 장면 길이를 직접 정하고, 조립 manifest의 `narration`을 뺀다. 이 문서는 녹화 장면 때문에 달라지는 것만 적는다.

## 1. 대본

[explainer](explainer.md) 1단계와 같다. 내용 지도를 먼저 만들고, 화면 장면은 그 화면이 보여 주는 각도(보통 "어떻게")에만 둔다. 화면 장면만으로 영상을 채우지 않는다. 화면 장면에서는 줄마다 그 줄을 말하는 동안 일어날 동작 하나를 `direction`에 적는다(예: "상세 보기 클릭", "합계로 확대").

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

## 캡처로 만들 때

녹화 대신 캡처 PNG를 받으면 3절(녹화)을 건너뛰고, 캡처를 `<work>/proj/assets/`에 복사한다. 실제 사람 이름, 이메일, 전화번호, 고객 식별자, QR, 개인 링크가 보이면 복사하기 전에 Pillow로 그 영역을 흐리게 만든다.

캡처를 쓰는 장면은 캡처 한 장이 장면 하나다. 캡처가 없는 각도는 [explainer](explainer.md)의 내용 지도대로 그림 장면으로 채운다. 캡처 장면의 줄마다 그 캡처에서 볼 곳 하나를 `direction`에 적는다(예: "오류 문구로 확대", "잠금 안내에 동그라미"). 볼 곳의 위치는 캡처를 직접 열어 픽셀 좌표로 잰다. 짐작하지 않는다.

```js
// scenes.js. 캡처 크기가 다르면 장면마다 FW, FH를 그 파일의 픽셀 크기로 넘긴다
function shot(s, file, FW = 1440, FH = 900) {
  const box = s.image(`assets/${file}`, { h: 600, y: s.safe.top + s.safe.h * 0.47, frame: 'browser', url: '<보일 주소>', enter: 'fade' });
  // box는 브라우저 막대까지 포함한 가운데·크기라서 그림은 box 아래쪽에 붙여 계산한다
  const map = (x0, y0, x1, y1) => {
    const k = box.w / FW, left = box.x - box.w / 2, top = box.y + box.h / 2 - FH * k;
    return { x: left + ((x0 + x1) / 2) * k, y: top + ((y0 + y1) / 2) * k, w: (x1 - x0) * k, h: (y1 - y0) * k };
  };
  return map;
}
export default {
  // 볼 곳으로 카메라를 당기고, 말이 그곳을 가리킬 때 표시한다
  error(s) {
    const r = shot(s, '02-error.png')(555, 470, 865, 505);
    s.focus(r, { at: 0.4 });
    s.annotate(r, { type: 'box', color: 'red', padding: 6, at: 1.2 });
  },
};
```

- `h: 600`에 `y`를 `s.safe` 높이의 0.47로 두면 16:9에서 브라우저 틀이 자막 띠 위에 들어가고 `check` 경고가 없다. `h: 680`은 첫 프레임부터 자막 띠에 걸려 "runs into the caption band" 경고가 났다. 강조한 곳이 자막에 가리지 않는지는 sheet로 본다.
- 세로로 긴 캡처(대화상자, 모바일 화면)는 그대로 두면 화면 가운데 작게 놓여 글자가 읽히지 않는다. 장면 시작 1초 안에 첫 볼 곳 둘레로 `s.focus(map(...), { at, out })`를 걸고, 볼 곳이 바뀔 때마다 다음 `focus`로 옮긴다.
- 표시는 `s.annotate`의 `box`(입력 칸, 문구)와 `circle`(결과 상자)로 고르고, 결과를 말하는 장면에는 그 뜻의 아이콘 하나를 곁에 둔다(잠금이면 `lock`). `highlight`는 캡처 위에서 보이지 않는다(2026-12-11 PR 영상에서 경고 문구와 남은 시간 표시가 둘 다 안 보였다).
- 붙어 있는 두 곳을 차례로 표시하면 앞 상자와 뒤 상자의 테두리가 겹쳐 보인다. 앞 표시에 다음 표시의 `at` 직전 `out`을 주고 `padding: 6`으로 줄여 한 번에 상자 하나만 남긴다.
- 첫 장면(보통 "왜")에 무엇에 대한 영상인지 한 줄을 둔다. 캡처로 바로 시작하면 무엇에 대한 영상인지 모른다.
- 좌표가 맞는지는 렌더 전에 `npx --yes explainroo@0.6.2 still . <장면>@<초>`로 확인한다. 표시가 한 줄 위나 아래에 그려지면 브라우저 막대 계산을 빼먹은 것이다.

## 다시 그려서 만들 때

캡처 대신 Explainroo `s.ui`로 앱 화면을 그린다. 문법은 `npx --yes explainroo@0.6.2 docs product-demos`의 "Rebuilding the screens with s.ui"와 "The s.ui reference"에 있다. 사용자가 보여 준 참고 영상이 이 방식이었다(화면이 실제와 닮았는데 군더더기가 없고, 카메라가 화면 사이를 옮겨 다녀 집중이 잘 된다는 평). 2026-12-11 PR 영상의 캡처 두 장면(PC 대화상자, 휴대폰 등록 화면)을 이렇게 바꿔 본 뒤 스킬에 넣기로 했다.

- 배치는 참고 자료(캡처나 화면 코드)를 그대로 옮긴다: 요소 순서, 버튼 위치, 칸 이름, 화면 원문 글자. 설명문은 줄이거나 `u.lines`(회색 막대)로 바꾼다. 값은 가짜만 쓴다: QR은 `s.rand`로 만든 고정 무늬, 링크는 `https://…/register-••••`. 화면에 없는 버튼이나 알림(`u.toast`)을 지어 넣지 않는다.
- PC 화면은 `u.browser(x, y, w, h, { url })`, 휴대폰은 `u.panel`. 안쪽은 `u.text`, `u.para`, `u.input`, `u.select`, `u.button({ press: u.press(at) })`. 누르는 동작은 `u.cursor`의 `{ at, x, y }` 이동과 `{ at, click: true }`로 말하는 시각에 맞춘다.
- **한 판:** 이어지는 장면들이 같은 화면 함수(예: `pcDialog(s, opts)`, `phoneScreen(s, opts)`)를 같은 판 좌표에 그리고, 두 화면을 `s.line(..., { dashed: true })`로 잇는다. 장면마다 `s.camera([...])` 키로 볼 곳을 옮기되, 첫 키는 앞 장면의 마지막 키와 같은 자리, 마지막 키는 다음 장면이 볼 화면 쪽이다. 그러면 장면이 바뀌어도 한 판 위를 카메라가 계속 날아가는 것처럼 보인다.
- **좌표:** 카메라 확대 1, 중심 `(cx, cy)`일 때 판 좌표 = 프레임 좌표 + `(cx − 960, cy − 540)`(16:9). `still`로 한 장 찍어 칸과 버튼의 판 좌표를 잰 뒤 커서, 강조, 카메라 키를 맞춘다. 어림한 좌표로는 커서가 버튼 옆을 눌렀다.
- **크기와 간격:** 확대 1에서 화면 패널은 판 y 60~860 안에 둔다(16:9 자막 띠 위). 폼은 칸과 칸 사이를 90~100px 띄운다(입력 50px과 이름표). 70px이면 강조 상자가 위아래 이름표에 닿았다. 강조는 `s.annotate`의 `box`에 `padding: 4`를 준다.
- **자막 띠 경고:** 카메라가 확대하며 움직이는 짧은 순간에는 폼 아래 칸이 자막 띠를 지나가며 "caption band" 경고가 난다(시험: 5개, 모두 이동 중). 카메라가 멈춘 동안 볼 곳이 띠 위에 있으면 이 경고는 남겨 두고, 영수증에 개수와 이유를 적는다. 멈춘 동안 나는 띠 경고는 카메라 중심을 고쳐 없앤다. 캡처 장면도 같은 상황이었는데, 캡처는 그림이라 검사가 잡지 못했을 뿐이다.

## 5. 조립

`voice/manifest.json`의 `"video"`를 렌더 경로로 바꾸고, `"motion_check": false`로 둔다. 화면 움직임 검사는 그린 장면이 계속 움직이도록 만든 기준이라, 동작 사이에 멈춰 있는 앱 녹화는 정상이어도 떨어진다(시험 영상: 움직이는 구간 29%, 기준 50%). 그다음 `assemble.py`로 조립한다. 음악과 클릭 효과음은 음성 밑에 깔리고 말하는 동안 낮아진다.

sheet를 열어 클릭과 확대가 말하는 줄과 같은 장면 모음 칸에 있는지 보고, 음성은 사람이 들어야 한다. PR에 붙이려면 MP4 경로를 `nara-pr`에 넘긴다.
