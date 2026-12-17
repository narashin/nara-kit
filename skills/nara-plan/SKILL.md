---
name: nara-plan
description: >-
  Split a spec or request into independently verifiable VERTICAL work units — each with its own goal, scope, acceptance criteria, and verification — written to docs/plan.md.
  This is the plan step. Never implements code or posts to a remote tracker.
  USE FOR: "plan", "계획 짜줘", "작업 나눠", "수직 분할", "작업 단위로 쪼개", 구현 계획 단계.
  DO NOT USE FOR: 요구사항 정리 (→ nara-ac-draft), 구현 (→ nara-implement), 원격 Jira 티켓 생성 (→ nara-slack-to-jira).
---

# nara-plan — 수직 작업 단위 분할

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

요청이나 스펙을 **독립적으로 검증 가능한 수직 작업 단위**로 나눠 구현 계획을 만든다.

사용자가 소스를 지정하면 그것만 쓴다. 지정이 없을 때만 우선순위: 현재 대화 → `docs/requirements.md` → 요청 → 관련 코드. 구현·원격 게시 안 함.

## 계약

- 요구사항별 **source traceability**를 남긴다 (어느 요구사항 → 어느 작업 단위).
- 각 작업 단위는 독립적인 목표·범위·인수 기준(AC)·검증을 가진 **수직 슬라이스**로 구성한다 (그 동작에 필요한 타입·API·UI·테스트를 한 단위에 포함).
- 동작의 테스트는 해당 단위에 포함한다. **수평적인 type-only / API-only / UI-only / test-only 단위를 만들지 않는다.** 금지는 한 동작을 층별로 쪼갠 단위다. AC가 API로만 관찰되는 동작은 API+테스트 단위도 수직이고, FR이 암시하지만 AC가 없는 화면은 `Unverifiable`. 같은 FR의 제약 AC(중복 거부 등)는 그 동작의 단위에 둔다. 떼면 앞 단위만 배포했을 때 FR을 어긴다.
- 분할 근거가 부족하면 억지로 쪼개지 않고 `Unresolved split report`.
- 출처끼리 충돌하면 `Blocked`, 관찰할 동작·값이 출처에 없으면 `Unverifiable`(요구사항의 Unknown 항목 포함). 둘 다 관련 단위의 범위 제외에도 적고, `T-N` 없이 `## Blocked / Unverifiable` 절에 이유를 적는다. 구현 방식(저장, 경로)은 plan이 정하고 `Decision`.

## 분할 절차

1. **소스 로드** — 우선순위대로 첫 유효 소스 확정. 지정 소스나 요구사항이 없으면 대체 없이 plan.md 없이 `❌ 실패`, next `/nara-ac-draft`.
2. **요구사항 열거** — 각 요구사항/AC를 원자적·관찰 가능한 동작으로 나열. 충돌·빈 값만 빼고 나머지는 단위로.
3. **수직 슬라이스 도출** — 사용자-관찰 가능한 동작 하나 = 후보 단위. 그 동작에 필요한 타입·API·UI·테스트를 **한 단위**로 묶는다. 공유 인프라는 그것을 처음 쓰는 단위에 흡수.
4. **독립 검증성 체크** — 각 단위가 다른 단위 없이 단독으로 빌드·테스트·시연 가능한가? 아니면 병합하거나 `의존성`에 명시.
5. **순서화** — 의존성 위상정렬 후 각 단위에 `T-N` 부여.
6. **emit** — 아래 산출물 형식으로 `docs/plan.md` 작성.

## 산출물

`docs/plan.md`에 `# <Feature> Plan` 형식으로 작성한다 (사용자가 경로를 지정하면 그 경로). 각 작업 단위: `## T-N <제목>` + `목표` / `범위(포함·제외)` / `AC` / `검증` / `의존성` / `요구사항 추적`.

**진행 표식** — 헤딩은 `## T-N <제목>`으로만 쓴다(표식 없음 = 미착수). 완료 표식 `— ✅ done`은 `nara-implement`가 검증 통과 시 **자기 유닛 헤딩에만** 붙이며, `nara-now`가 그걸 읽어 진행 위치와 다음 명령을 제시한다. plan 재생성 시 기존 표식은 보존한다 — 지우면 진행 상황이 사라진다.

**`검증` 필드 계약** — `browser-visible: yes`인 AC를 포함한 단위는 `검증`에 런타임 경로를 명시한다: 대상 URL/환경 · viewport · auth 전략 · 통과 조건 · 실행 주체 `nara-browser-verify`. 필드가 없거나 "UI 확인"처럼 뭉개지면 그 단위는 `Blocked`. 못 찾은 값(주소, viewport, 인증)은 `[UNVERIFIED]`로 적고 진행한다. 상류 태그가 없는 레거시 `requirements.md`는 `unknown`으로 취급해 **중단 없이 진행**하되, 화면 동작이 분명한 AC는 `검증`에 그 사실을 적는다.

## 출력 (receipt)

경로, 상태, 단위 수, 요구사항 추적, 의존성, 화면 AC 검증 주체 `nara-browser-verify`, 증거, 미검증, 미해결 분할 문제. Blocked는 `→ ESCALATE:`. 다음: `/nara-implement <T-N>`. 실패하면 이 목록 대신 `❌ 실패` 블록만 쓴다.
