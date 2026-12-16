# 덱 명세 (deck.json)

승인된 구성안을 그대로 옮긴 JSON이다. `build.mjs`와 `preview.mjs`가 읽는다. 화면에 올라가는 글자는 이 파일의 문자열이 전부다. 검사가 덱에서 이 문자열을 지우고 남는 글자가 있으면 실패시킨다(예외는 쪽 번호와 단계·요청의 순번 숫자). 모델은 CSS나 HTML을 쓰지 않는다. 배치는 테마가 정한다.

## 덱

| 키 | 필수 | 뜻 |
|---|---|---|
| `title` | 예 | 표지 제목. 바닥글이 있는 테마는 매 장 아래에도 쓴다 |
| `subtitle`, `date`, `author` | 아니요 | 표지의 부제, 날짜, 발표자·팀 |
| `theme` | 예 | 사용자가 고른 테마 id. 목록은 `assets/themes.mjs` |
| `motion` | 아니요 | `true`면 동적 HTML. 사용자가 움직이는 발표자료를 요청했을 때만 |
| `slides` | 예 | 본문 장 목록. 표지는 자동으로 1장이 된다 |

## 장 (slides[])

모든 장에 `type`, `title`이 필요하다. 줄을 직접 나누려면 문자열에 `\n`을 넣는다.

| 키 | 뜻 |
|---|---|
| `nav` | 짧은 이름. 옆 목차와 바닥글이 있는 테마만 쓴다 |
| `section` | 묶음 이름(최대 5개). 노트북 탭 테마가 탭으로 쓴다 |
| `notes` | 발표자 노트. 핵심 문장과 말할 순서만. PPTX 노트와 HTML의 `N` 키 화면으로 간다 |
| `sources` | `[{"text": "출처 짧은 이름", "url": "https://..."}]`. 인용한 장에 링크로 붙는다. 사용자가 열어 볼 수 있는 원문 주소만 쓴다 |
| `motion` | 덱의 `motion`이 `true`일 때만. 아래 표 |

## 유형별 키

개수 범위는 21개 테마 시험을 통과한 범위다. 넘으면 검증이 실패하니 장을 나누거나 항목을 합친다.

| `type` | 키 | 개수 |
|---|---|---|
| `summary` | `items: [{"text", "tag"?}]`. `tag`는 오른쪽 강조 수치 | 2~4 |
| `bignum` | `before`, `after`(예: `"42분"`, `"11분"`), `text`?, `note`? | |
| `bar` | `bars: [{"label", "value", "text"?, "estimate"?}]`, `unit`?, `highlight`?(강조할 막대 순번, 0부터), `note`? | 3~8 |
| `steps` | `items: [{"name", "text"?}]` | 3~5 |
| `compare` | `columns: [{"title", "items": [...]}, {...}]`. 앞이 이전, 뒤가 이후 | 2열, 열마다 1~5 |
| `table` | `head: [...]`, `rows: [[...], ...]`, `note`? | 열 2~6, 행 1~7 |
| `cards` | `items: [{"name", "text"?}]` | 2~4 |
| `plan` | `items: [{"when", "text"}]` | 2~4 |
| `ask` | `items: ["요청 문장", ...]`, `note`? | 1~3 |

추정치 막대는 `"estimate": true`로 표시한다. 네 면 점선으로 그려지고, `highlight`로 강조할 수 없다(검증이 실패시킨다). 실측 최신값을 강조한다.

## 모션 (동적 HTML)

| `motion` | 움직임 | 쓸 수 있는 유형 |
|---|---|---|
| `sequence` | 항목이 차례로 나타남 | summary, steps, compare, table, cards, plan, ask, bar |
| `count` | 큰 숫자가 올라감 | bignum |
| `draw` | 연결선·구분선이 그려짐 | steps, plan, compare, bignum |
| `grow` | 막대가 자람. 추정치 막대는 마지막 | bar |

애니메이션은 보이는 장에서만 돌고 2초 안에 끝나며, 끝난 화면은 모션을 끈 화면과 같아야 한다. 검사가 세 조건과 "표시하지 않은 장은 움직이지 않음"을 확인한다. 테마에 따라 선이 없는 장이 있다(본문이 좁은 테마의 단계 장). 그때 `draw`는 실패하니 `sequence`를 쓴다. PPTX와 인쇄는 모션을 끈 화면을 쓴다.

## 예시

```json
{
  "title": "사내 스터디 모임 1년 회고",
  "subtitle": "2026년 개발 문화 분과",
  "date": "2026. 12. 20.",
  "author": "스터디 운영진",
  "theme": "white",
  "slides": [
    { "type": "bignum", "title": "참여 인원이 세 배로 늘었다", "before": "12명", "after": "37명",
      "text": "격주 모임을 매주로 바꾸고 발표 부담을 나눴다", "notes": "숫자부터 말하고 원인은 다음 장에서" },
    { "type": "bar", "title": "분기별 모임 횟수", "unit": "단위: 회",
      "bars": [{ "label": "1분기", "value": 6 }, { "label": "2분기", "value": 11 }, { "label": "3분기", "value": 13 }, { "label": "4분기", "value": 14, "estimate": true }],
      "highlight": 2, "note": "4분기는 12월 셋째 주까지의 실적으로 낸 예상치" },
    { "type": "ask", "title": "내년에 필요한 것", "items": ["회의실 정기 예약 권한", "외부 강사 초청 예산 분기 1회"] }
  ]
}
```
