---
name: nara-figma-audit
description: >-
  Audit a Figma mock before handoff: compare the frame against the team's UI guide and planning doc, and against itself, and report numbered findings with the quoted rule and its location. Read-only on Figma; never edits the mock or code.
  USE FOR: "시안 검수", "시안이 가이드랑 맞는지", "기획서랑 시안 다른 곳", "figma audit", "시안 넘기기 전에 확인", "mock vs guide", "mock vs spec".
  DO NOT USE FOR: comparing a mock with a running screen or fixing code to match it (→ nara-ui-diff figma-diff mode), auditing a DESIGN.md against code tokens (→ nara-design-md), drawing or editing a mock (→ nara-design-studio), reviewing code (→ nara-code-review).
---

# figma-audit (시안 검수)

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

시안 프레임을 팀의 UI 가이드, 기획서, 그리고 시안 자기 자신과 대조해서 **어긋나는 곳만** 번호를 붙여 보고한다. 화면이 아직 없어도 된다. 코드와 실제 화면을 비교하는 일은 nara-ui-diff의 figma-diff 모드가 한다.

## 규칙

1. **찾은 것은 후보다.** 시안이 틀렸는지 문서가 낡았는지 판정하지 않는다. 양쪽을 나란히 보여 주고 사람이 정한다.
2. **근거는 인용이다.** 가이드·기획서 쪽 근거는 원문을 그대로 인용하고 파일과 줄(또는 문서 제목과 절)을 적는다. 요약하거나 바꿔 말한 규칙으로 판정하지 않는다.
3. **잴 수 있는 것만 판정한다.** 문서 문장 중 값으로 확인할 수 없는 규칙은 판정하지 않고 "확인 안 한 규칙"으로 개수와 목록만 남긴다. 스크린샷을 눈으로 읽어 값을 지어내지 않는다. 못 잰 값은 `[UNVERIFIED]`.
4. **Figma는 읽기 도구만 쓴다.** `get_metadata`, `get_design_context`, `get_variable_defs`, `get_screenshot`. 플러그인 스크립트(`use_figma`)는 쓰지 않는다. 편집 권한이 없는 사람과 데스크톱 연결에서도 같은 결과가 나와야 하기 때문이다. 주석, 댓글, 수정 모두 하지 않는다.
5. **대조 전에 규칙표를 만들고 멈춘다.** 문서에서 확인할 규칙과 기획 항목을 뽑아 프로필에 초안으로 적고, 사람이 확인한 뒤에야 대조한다. 매번 문서를 새로 해석하면 실행마다 결과가 달라진다.
6. **보고 먼저, 그리고 멈춤.** 고치는 일은 시안 담당자가 한다.

## 인자

`nara-figma-audit <Figma 프레임 주소> [--screen <name>]`

Figma 주소의 `node-id`가 검수할 화면 프레임이다. 주소의 `-`를 `:`로 바꿔 노드 번호로 쓴다(`1-2` → `1:2`). 주소가 페이지만 가리키면 프레임을 묻는다. `<name>`은 화면 설정 파일 이름이다. 없으면 프레임 이름을 소문자와 `-`로 바꾼 것을 제안하고 확인받는다.

Figma MCP 서버가 파일 도구 전에 요구하는 준비(세션 만들기 등)는 해도 된다. 파일을 바꾸지 않는다.

## 프로필 폴더 고르기

`.agents/figma-audit/`가 있으면 그것, `.claude/figma-audit/`가 있으면 그것을 쓴다. 둘 다 없으면 `git check-ignore -q .claude/figma-audit/profile.md`로 `.claude/`가 무시되는지 보고, 무시되면 `.agents/figma-audit/`, 아니면 `.claude/figma-audit/`에 만든다. 규칙표와 기획 항목은 팀이 같이 써야 하니 커밋되는 쪽이어야 한다. 구조와 서식은 [references/profile.md](references/profile.md).

## 상태별로 하는 일

매번 아래 표를 위에서부터 보고, 처음 맞는 줄 하나만 하고 멈춘다. 대조는 마지막 줄에서만 한다.

| 상태 | 하는 일 | 보고 |
|---|---|---|
| 프로필 폴더 없음 | `templates/profile.md`와 `templates/rules.md`로 만든다. Figma와 문서는 읽지 않는다 | 서식 만듦 |
| `profile.md`에 `<…>` 칸이 남음 | 아무것도 바꾸지 않는다 | 채울 칸 안내 |
| `rules.md`에 규칙 줄이 없거나(서식의 `<…>` 자리표시 줄만 있으면 없는 것) `screens/<name>.md`가 없음 | 초안을 만든다 (아래 "초안 만들기") | 초안 만듦 |
| 둘 다 내용이 있지만 맨 위 `확인:` 줄이 비어 있음 | 아무것도 바꾸지 않는다. 사람이 고친 내용이 있을 수 있으니 다시 뽑아 덮어쓰지 않는다 | 확인 대기 |
| 둘 다 `확인:` 줄이 채워짐 | 대조한다 (아래 "대조") | 대조 완료 |

문서가 바뀌어 초안을 다시 뽑으려면 사람이 해당 파일을 지우고 다시 부른다.

### 초안 만들기

1. `profile.md`의 가이드 파일과 기획서를 읽는다. 기획서를 읽을 도구가 없으면(외부 문서인데 연결이 없음) `screens/<name>.md`의 표 대신 `기획 항목: 재지 못함 (<이유>)` 한 줄을 적는다. 사람이 그 상태로 확인하면 대조 단계에서 기획 대조만 `재지 못함`으로 두고 나머지는 한다. 사용자가 기획서 원문을 붙여 주면 그걸로 뽑는다.
2. [references/checks.md](references/checks.md)의 "규칙 뽑기"대로 `rules.md`와 `screens/<name>.md`를 채운다. 줄마다 원문 인용과 위치를 붙이고, `확인:` 줄은 비워 둔다. 화면 프레임 이름이 필요하면 `get_metadata`만 한 번 부른다.

### 대조

1. **시안 읽기**: 프레임에 `get_metadata`를 한 번 부른다. `get_design_context`는 규칙이나 기획 항목이 가리키는 노드에만, 노드마다 한 번 부르고 실행 폴더에 파일로 저장해 다시 쓴다. 화면 프레임 전체에는 부르지 않는다. 응답이 커서 한 번에 30초 넘게 걸리고, 반복하면 실행이 20분을 넘는다.
2. **대조**: [references/checks.md](references/checks.md)의 세 갈래를 차례로 한다. 가이드 규칙, 기획 항목, 시안 자체 일관성.
3. 결과를 실행 폴더(`<프로필>/runs/<name>/report.md`, 커밋 안 함)에 남기고 보고한다.

## 보고

서식 만듦, 채울 칸 안내, 초안 만듦, 확인 대기는 같은 틀을 쓴다.

```
figma-audit <서식 만듦 | 채울 칸 안내 | 초안 만듦 | 확인 대기> (no audit yet)
- 프로필: <경로>
- 만들거나 바꾼 파일: <경로들> | 없음
- 재지 못함: <출처와 이유> | 없음
- next: <사람이 할 일 한 가지. 예: profile.md의 가이드 경로와 기획서 위치를 채우고 다시 부르기 / rules.md와 screens/<name>.md를 검토하고 맨 위 확인: 줄 채우기>
```

초안 만듦 보고에는 뽑은 규칙 수, 기획 항목 수, "확인 안 한 규칙" 수를 함께 적는다.

대조 완료:

```
figma-audit 완료 (recorded only)
- 화면: <name> · 프레임: <노드> · Figma: read only
- 대조한 규칙: 가이드 <N>개 · 기획 항목 <N>개 · 시안 자체 <N>종
- 확인 안 한 규칙: <N>개 (값으로 잴 수 없음) | 재지 못함: <출처와 이유>
- 결과 파일: <프로필>/runs/<name>/report.md
- next: 시안 담당자가 번호별로 시안을 고칠지, 문서를 고칠지 정함
```

| # | 갈래 | 위치 (노드) | 시안 | 기준 (인용) | 출처 |
|---|------|-------------|------|-------------|------|
| 1 | 가이드 | 기간 버튼 선택 상태 | `#3f3f3f` | "선택된 기간 버튼은 대표색" | ui-guide.md:42 |
| 2 | 기획 | 결과 표 | Feedback 칸 없음 | "Feedback 열을 표시한다" | 목록 기획 > 표 |
| 3 | 시안 자체 | 표 1행 | 칸 글자 높이 고정 | 2~3행은 칸 높이에 맞춤 | 같은 부품 3개 중 1개 |

문서끼리 서로 다른 곳(가이드와 기획서가 다른 값)을 찾으면 표 아래에 따로 적는다. 시안 문제로 세지 않는다.

## Hallucination & Safety Guards

- 문서에 없는 규칙을 만들지 않는다. 인용과 위치가 없는 행은 표에 넣지 않는다.
- Figma 쓰기 도구, 주석, 댓글을 쓰지 않는다. 이 스킬이 만드는 파일은 프로필 폴더 안의 초안과 실행 결과뿐이다.
- "버그다", "시안이 틀렸다"고 단정하지 않는다. "시안 값 X, 문서 값 Y"만 적는다.
