# nara-ko-prose — 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md + references만 로드). 호출·용도 안내.

남이 읽을 한국어(PR 본문, RFC, ADR, Confluence, Slack, 리뷰 코멘트)를 두 단계로 다듬는다.

- **빼기**: AI가 쓴 티를 덜어 낸다. 한국어 AI 작문 패턴 42개를 찾아 고친다. 13개는 한국어 LLM 글을 잰 논문에 나오고 29개는 출처 없는 경험칙이다. 고친 양은 `scripts/measure.py`가 센다. 규칙은 이 스킬의 references에 있어 늘 돈다.
- **채우기**: 빠진 조사·어미를 되돌리고, 명사구로 끊긴 문장을 종결어미로 맺고, 엠대시를 바꾼다. 규칙은 스킬에 함께 들어 있는 fluent-korean 원문을 읽는다.

## 채우기 규칙 출처

채우기 규칙은 [snflkd/fluent-korean](https://github.com/snflkd/fluent-korean) (MIT)의 것이다. 원문 본문을 고치지 않고 [references/fluent-korean.md](references/fluent-korean.md)에 옮겨 두었고, 파일 맨 위에 원본 커밋과 MIT 라이선스 문구가 있다. 그래서 플러그인을 따로 설치하지 않아도 채우기가 돈다. 원문 `## 상황과 목표` 절이 지침의 요약을 권장하지 않으므로 축약본은 두지 않는다. nara-kit이 저작한 것은 호출 계약과 조항별 모드 배정([references/clause-map.md](references/clause-map.md))이다.

원문이 바뀌면 그 파일의 주석 아래를 새 원문으로 통째로 바꾸고 주석의 커밋을 고친다.

## 호출

- Claude Code: `/nara-ko-prose`
- Codex: `$nara-ko-prose`
- 자동: `nara-pr`, `nara-rfc`, `nara-adr`, `nara-publish-spec`, `nara-pr-review`, `nara-pr-respond`, `nara-explain`, `nara-incident`, `nara-planning`이 초안을 쓴 뒤 post-pass로 부른다. `naranizer`는 말투를 입히기 전에 빼기 규칙을 읽어 쓴다
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 모드

- 기본: 빼기 → 채우기(repair 조항). 사용자가 직접 부르거나, naranizer를 거치지 않은 글의 post-pass.
- `repair`: 채우기만. naranizer를 거친 글(이미 빼기를 했다)의 post-pass. 어휘와 말투를 건드리지 않는다.
- `full`: 빼기 → 채우기(원문 전 조항). 문체까지 원문 기준으로 맞춘다.

## 언제 쓰나

- **USE FOR:** "ko-prose", "한국어 다듬어", "AI 티 빼줘", "AI 티 제거", "윤문", "한국어 자연스럽게", "humanize", "humanizer", "문장 완결해", "조사 빠진 것 고쳐", "공유 문서 한국어 정리".
- **DO NOT USE FOR:** 내 말투로 바꾸기·Slack 초안을 내 말투로 (use naranizer), 커밋 메시지·변수명·주석·로그 문자열 (규약상 대상 아님), 영어 텍스트, 사실·수치 교정, 코드 리뷰 (use nara-code-review).

## naranizer와의 구분

| | 하는 일 |
|---|---|
| `nara-ko-prose` | 남이 읽을 글을 제대로 된 한국어로: AI 티 빼기 + 빠진 문법 채우기. 말투는 그대로 |
| `naranizer` | 내 말투로: AI 티 빼기(이 스킬의 규칙) + 개인 프로필 적용 |

한자어에서 두 단계가 정면으로 어긋난다. 빼기는 "한자어 과다"를 결함으로 검출하고, fluent-korean 구 단위 2항은 한자어 적극 활용을 요구한다. 그래서 기본과 `repair`의 채우기는 그 조항을 적용하지 않는다.

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
