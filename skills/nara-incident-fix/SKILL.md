---
name: nara-incident-fix
description: >-
  Implement a TDD fix (Red-Green-Refactor) based on docs/incident-report.md analysis.
  USE FOR: "incident-fix", "장애 수정", "버그 고쳐", "fix the incident", "incident 수정 구현".
  DO NOT USE FOR: incident analysis (use /nara-incident), general bug investigation, code review.
---

# incident-fix — 장애 리포트 기반 수정 구현

> 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 이 줄은 건너뛴다.

`docs/incident-report.md`를 SoT로 삼아 TDD 방식으로 수정을 구현한다.

## 전제조건

`docs/incident-report.md` 존재 필수. 없으면 `/nara-incident` 먼저 실행 안내 후 중단.

## Fix Plan (승인을 기다리지 않는다)

incident-report.md를 읽은 직후 아래를 출력하고 바로 Phase 1로 간다. 진행과 멈춤의 기준은 [진행과 증명 계약](../nara-now/references/proceed-and-prove.md)을 따른다. 파일이 없으면(단독 설치) 이 본문만 따른다.

- Proposed Fix 핵심 (1-2줄)
- 영향 파일 목록 (Proposed Fix + Similar Patterns)
- 작성할 실패 테스트 시나리오 한 줄 요약
- Side Effects 검증 대상 경로

멈추고 묻는 경우는 둘뿐이다. 리포트의 전제가 코드와 어긋날 때(`/nara-incident` 재실행 안내)와, Proposed Fix대로 하면 지금 있는 다른 동작이 사라질 때다.

## 실행 (3-Phase TDD)

### Phase 1: RED — 실패 테스트 작성
- incident-report.md의 Proposed Fix + Test Gap 섹션 읽기
- 현재 실패하는 테스트 작성 (재현 조건 기반)
- 테스트 실행 → 실패 확인

### Phase 2: GREEN — 최소 수정 구현
- Proposed Fix 섹션 기준으로 최소한의 코드 수정
- 테스트 통과 확인
- Similar Patterns 섹션 항목도 동시 수정

### Phase 3: Side Effects 검증
- incident-report.md의 Side Effects 섹션 확인
- 영향 경로별 기존 테스트 실행
- 신규 회귀 없음 확인

### Phase 4: 독립 검증과 커밋
- 코드를 쓰지 않은 새 서브에이전트에게 리포트의 재현 조건과 기대 동작, diff를 얻는 명령, 테스트를 찾을 곳만 넘긴다. Fix Plan과 Phase 1~3 결과는 넘기지 않는다
- 검증자는 재현 조건을 직접 돌려 조건마다 `proven | broken | unverifiable`을 실행 증거(명령, 종료 상태, 출력 줄)와 함께 낸다
- `broken`이면 고치고 새 검증자를 한 번 더 띄운다. 또 `broken`이면 `Fail`로 보고하고 커밋하지 않는다
- 전부 `proven`이면 수정과 테스트를 한 커밋으로 묶는다. push와 PR은 하지 않는다. 서브에이전트를 띄울 수 없으면 `Pass (독립 검증 없음)`으로 적는다

## Examples

```bash
# Phase 1: 실패 테스트 실행
npx jest --testPathPattern="order-cancel" --no-coverage

# Phase 2: 수정 후 통과 확인
npx jest --testPathPattern="order-cancel" --no-coverage

# Phase 3: 전체 회귀 검증
npx jest --no-coverage
```

## Error Handling

- report 없음 → `/nara-incident` 안내 후 중단
- Phase 1 테스트 이미 통과 → 재현 조건 재검토
- Phase 2 기존 테스트 깨짐 → Proposed Fix 범위 재확인
- Phase 3 회귀 → Side Effects 기반 원인 분석 후 보고

## 규칙

- incident-report.md 수정 금지 — 읽기 전용 SoT. 분석이 틀렸으면 `/nara-incident` 재실행.
- 범위 밖 수정 금지. Proposed Fix + Similar Patterns 범위만.
- Phase별 완료 후 검증 통과 확인 필수. 통과 주장에는 돌린 명령과 출력 줄을 붙인다.
