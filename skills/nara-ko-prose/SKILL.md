---
name: nara-ko-prose
description: >-
  Polish Korean prose that other people will read (PR, RFC, ADR, Confluence, Slack, review comments): remove Korean AI writing patterns (41 patterns, KatFishNet-based), then restore dropped particles and endings and complete noun-phrase sentence breaks using the installed snflkd/fluent-korean (MIT) rules.
  USE FOR: "ko-prose", "한국어 다듬어", "AI 티 빼줘", "AI 티 제거", "윤문", "한국어 자연스럽게", "humanize", "humanizer", "문장 완결해", "조사 빠진 것 고쳐", "공유 문서 한국어 정리".
  DO NOT USE FOR: 내 말투로 바꾸기·Slack 초안을 내 말투로 (naranizer), 커밋 메시지·변수명·주석·로그, 영어 텍스트, 사실 교정, 코드 리뷰 (nara-code-review).
license: MIT
---

# ko-prose — 남이 읽을 한국어 다듬기

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

여러 사람이 읽을 한국어를 두 단계로 다듬는다. 방향이 반대인 두 작업이다.

- **빼기**: AI가 쓴 티(쉼표 과다, 유행어, 번역투, 단조로운 구조 등)를 덜어 낸다. 규칙은 이 스킬의 [humanize.md](references/humanize.md)와 패턴 파일에 있어 늘 돈다.
- **채우기**: 압축·전보체로 빠진 조사·어미를 되돌리고 명사로 끊긴 문장을 완결한다. 규칙 출처는 [snflkd/fluent-korean](https://github.com/snflkd/fluent-korean) (MIT)이고, 사본을 배포하지 않고 설치된 원문을 읽는다. 원문 `## 상황과 목표` 절이 지침의 요약을 권장하지 않으므로 축약본을 만들지 않는다. 원문이 없으면 채우기만 건너뛴다.

내 말투로 바꾸는 일은 `naranizer`가 한다. naranizer도 말투를 입히기 전에 이 스킬의 빼기 규칙을 읽어 쓴다.

## Steps

1. **대상 텍스트 확보.** 인자·파일 경로·호출한 스킬이 넘긴 초안. 한국어 부분만 대상. 영어 구간은 원형 유지.
2. **모드 판별.** 아래 Modes 표.
3. **빼기** (`repair` 모드가 아니면). [humanize.md](references/humanize.md)의 흐름(스캔 → 교정 → 의미 보존 6항 → 변경률 가드)대로 한다. 카테고리별 패턴 파일은 그 패턴이 감지될 때만 읽는다.
4. **채우기.** 아래 Rule Source 순서로 규칙 원문을 찾는다. 찾으면 원문 전문(예시 포함)을 읽은 상태에서 모드에 배정된 조항만 적용한다([clause-map.md](references/clause-map.md)). 못 찾으면 이 단계는 `채우기 skipped: fluent-korean 미설치`로 적고 넘어간다. 추측으로 대신하지 않는다.
5. **자체 검증 게이트 통과 후 출력.** Verification 절을 점검하고 trailing status를 붙인다.

## Rule Source (채우기)

탐색 순서. 앞에서 찾으면 뒤는 보지 않는다.

```bash
# 1) 인자로 경로를 받은 경우 그 경로
# 2) marketplace clone
ls ~/.claude/plugins/marketplaces/fluent-korean/plugins/fluent-korean/output-styles/fluent-korean.md
# 3) versioned cache (여러 버전이면 가장 높은 버전)
ls -d ~/.claude/plugins/cache/fluent-korean/fluent-korean/*/output-styles/fluent-korean.md | sort -V | tail -1
# 4) Codex plugin cache (Codex can install Claude marketplaces)
find ~/.codex/plugins -path '*fluent-korean*/output-styles/fluent-korean.md' 2>/dev/null | sort -V | tail -1
# 5) a copy installed as an Agent Skill (same rule body under SKILL.md frontmatter)
ls ~/.agents/skills/fluent-korean/SKILL.md ~/.codex/skills/fluent-korean/SKILL.md 2>/dev/null | head -1
```

다섯 곳 다 없으면 미설치다. 5)는 frontmatter를 뺀 본문이 원문이다. 설치 안내(Claude Code): `/plugin marketplace add snflkd/fluent-korean` 이후 `/plugin install fluent-korean@fluent-korean`. upstream에 Codex 설치 경로는 없으니 Codex에서는 규칙 파일 경로를 인자로 넘기라고 안내한다.

## Modes

| 모드 | 언제 | 빼기 | 채우기 |
|------|------|------|--------|
| 기본 | 사용자 직접 호출, 그리고 naranizer를 거치지 않은 글의 post-pass | O | repair 조항 |
| `repair` | naranizer를 거친 글의 post-pass (naranizer가 이미 빼기를 했다) | X | repair 조항 |
| `full` | 사용자가 `full`을 붙여 직접 호출 | O | 원문 전 조항 |

채우기의 repair 조항이 원문의 부분집합인 이유는 분량 절약이 아니라 **말투와의 공존**이다. 원문 `## 동작 범위` 4항(사용자 어조 모방 금지)을 그대로 적용하면 naranizer가 입힌 개인 말투가 통째로 취소되고, 구 단위 2항(한자어 적극 활용)은 빼기의 "한자어 과다" 교정을 되돌린다. 조항별 근거는 clause-map.md에 있다. `full`에서 두 규칙이 부딪히면 원문(채우기)을 따른다.

## Scope

| 대상 | 처리 |
|------|------|
| 헤더·목록 항목 | 채우기의 종결어미 완결을 적용하지 않는다 (원문 `## 문장 단위` 2항이 스스로 제외한다). 빼기는 목록 항목에도 적용한다 |
| 산문 문장의 절반 이상이 명사형으로 끝나는 문서("~임", "~함", "~셈") | 저자가 고른 개조식이므로 종결어미를 바꾸지 않는다. 절반 미만이면 섞여 든 것으로 보고 채운다 |
| 커밋 메시지·변수명·코드 주석·로그 문자열 | 적용 금지 (원문 `## 동작 범위` 2항). 프로젝트 관례를 따른다 |
| 코드 블록·인용 | 원형 유지 |
| 영어·혼합 텍스트 | 한국어 구간만 |
| 고유명사·기술 용어 | 정착된 번역어·음차가 있으면 사용, 없으면 원어 유지 |

설정처럼 항목 하나에 값 하나가 대응하면 줄글 대신 `- 항목: 값`으로 적는다(예: `- 설정 시간: 6 * * *`). 값 뒤에 종결어미를 붙이지 않고, 이유·조건·주의점만 필요할 때 별도 문장으로 설명한다. 형식 변경 요청이 없으면 기존 산문을 목록으로 바꾸지 않는다.

## Verification

빼기는 humanize.md의 의미 보존 6항과 변경률 가드를 통과해야 한다. 채우기는 출력 전 4항을 점검한다. 위반이 있으면 수정하고 다시 점검한다.

- [ ] 원본의 명사·고유명사·수치·날짜가 결과에 모두 보존되었다
- [ ] 부정·인과 방향이 반전되지 않았다
- [ ] 채우기에서 어휘를 교체하거나 문장 순서를 바꾸지 않았다 (`full` 제외)
- [ ] 격식 수준이 원본과 같다

## Output

nara-kit 표준 receipt 형식을 쓰지 않는다. 다듬은 글이 곧 산출물이다.

- **사용자 직접 호출**: humanize.md의 출력 형식을 쓰고, 채우기에서 바꾼 것을 조항별로 덧붙인다. 절 제목 `## 분석 결과`, `## 자연스러운 버전`, `## 주요 변경 사항`은 글의 종류(공지, PR 본문 등)에 맞춰 바꾸지 않고 이 이름 그대로 쓴다. 다듬은 글이 어디서 시작하는지 사람과 도구가 이 제목으로 찾는다.
- **다른 스킬의 post-pass**: 다듬은 텍스트만 넘긴다. 분석 결과는 출력하지 않는다.

마지막 줄은 trailing status다.

```
✓ ko-prose: mode=<기본|repair|full> · 빼기 <S1 n, S2 n | skipped> · 채우기 <조항 목록 | skipped: fluent-korean 미설치> · 검증 통과
```

파일 경로가 입력이면 Edit으로 제자리 교체를 제안하고, 사용자 동의 후에만 쓴다.

## Examples

채우기(repair 조항). 어휘를 바꾸지 않고 빠진 문법 재료만 되돌린다.

```
입력:  토큰 카운트 함수 오류 수정. 지출 비용 추론 시 음수 반환 — 캐시 히트 케이스 누락 원인.
출력:  토큰 카운트 함수의 오류를 수정했습니다. 지출한 비용을 추론할 때 음수가 반환되었고,
       원인은 캐시 히트 케이스가 누락된 것입니다.
```

적용 조항: 문장 단위 1(성분 복원), 문장 단위 2(종결어미 완결), 구 단위 1(조사 복원), 구 단위 4(엠대시 치환). `countTokens` 같은 식별자와 "캐시 히트" 같은 기술 용어는 그대로 둔다.

목록 항목은 종결어미를 강제하지 않는다.

```
입력:  - `countTokens()` 캐시 분기 추가
출력:  - `countTokens()` 캐시 분기 추가        (변경 없음 — 원문 문장 단위 2항이 목록을 제외)
```

## Error Handling

- 채우기 규칙 원문 미발견 → 채우기만 건너뛰고 빼기 결과를 낸다. status에 `채우기 skipped: fluent-korean 미설치`를 적고, 사용자 직접 호출이면 설치 명령을 한 줄 안내한다.
- 대상 텍스트가 한국어를 포함하지 않음 → 대상 아님을 밝히고 종료.
- 원본이 이미 기준을 충족 → 변경 없음을 밝히고 원본을 그대로 반환한다. 과교정 금지.
- `full` 모드에서 `naranizer` 결과를 덮게 되는 경우 → 덮는다는 사실을 먼저 알리고 사용자 확인을 받는다.
