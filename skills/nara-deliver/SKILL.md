---
name: nara-deliver
description: >-
  Take one requirement source (Jira ticket, Confluence/wiki page, URL, pasted spec) end to end in one session: readiness check → code check → plan → implement → gap verify → code review → commit. Never pushes or opens a PR. Without --auto it asks where a human must decide; --auto (scheduled runs) fills decision gaps with recommendations marked unconfirmed.
  USE FOR: "deliver", "/nara-deliver PROJ-123", "이 티켓 끝까지 해줘", "티켓 넣으면 구현까지", "요구사항부터 리뷰까지 쭉", "위키 문서대로 구현해서 리뷰까지", 스케줄 실행 (--auto).
  DO NOT USE FOR: 요구사항 정리만 (→ nara-ac-draft), 계획만 (→ nara-plan), 승인된 계획 구현만 (→ nara-implement), 원인 불명 장애 분석 (→ nara-incident), PR (→ nara-pr).
---

# nara-deliver: 요구사항 하나를 리뷰된 변경까지

> 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 이 줄은 건너뛴다.

요구사항 원본 하나를 받아 기존 스킬을 순서대로 같은 세션에서 실행하고, 리뷰를 통과한 변경을 커밋하고 멈춘다. PR은 열지 않는다. 이 스킬이 직접 하는 일은 readiness 판정, 단계 사이의 게이트, 최종 보고뿐이다. 각 단계의 규칙은 그 스킬의 것을 따르고 여기서 다시 쓰지 않는다.

## 인자

- `<원본>`: `nara-ac-draft`가 받는 것 전부(티켓 키, Jira·Confluence·Figma·기타 URL, 붙여 넣은 기획 본문). 없으면 한 질문만 하고 멈춘다.
- `--auto`: 사람에게 묻지 않고 끝까지 간다. **스케줄 실행은 반드시 `--auto`로 부른다.** 옵션 없이 스케줄로 돌면 첫 질문에서 멈춘 채 끝난다.

## 흐름

0. **Pre-flight**: `nara-ac-draft`, `nara-grill`, `nara-plan`, `nara-implement`, `nara-gap`, `nara-code-review` 중 설치되지 않은 것이 있으면 `❌ 실패:`로 그 이름을 적고 멈춘다. 작업 트리에 이 원본과 무관한 변경(staged·unstaged·untracked)이 있으면 멈춘다. 마지막 커밋에 남의 변경이 섞이기 때문이다.
1. **요구사항**: `/nara-ac-draft <원본>`. `docs/requirements.md`가 이미 있고 frontmatter `sources`가 같은 원본이면 새로 쓰지 않고 이어 간다(재실행 = 재개). 다른 원본이면 옵션 없이는 ac-draft의 덮어쓰기 확인을 그대로 거치고, `--auto`에서는 덮어쓰지 않고 멈춘다.
2. **readiness**: [readiness](references/readiness.md)로 `ready | needs-spec`을 판정한다. `needs-spec`이면 옵션 없이는 질문하고 멈추고, `--auto`에서는 권고안을 채택해 표시를 남기고 계속한다.
3. **코드 확인**: 각 AC가 닿는 코드(화면·엔드포인트·함수)를 찾아 `경로:라인`을 잡는다. 못 찾은 대상은 readiness의 첫 기준이 빠진 것으로 보고 2단계 처리로 돌아간다.
4. **계획과 전략**: `/nara-plan`으로 `docs/plan.md`를 만든다. 유닛마다 `nara-implement`의 실행 모드(direct·delegated)와 TDD 여부를 정한다. 버그픽스는 재현 테스트로 red를 먼저 보는 TDD를 권고한다. 옵션 없이는 계획 요약과 전략을 **한 번에** 보여 주고 승인을 기다린다(정상 흐름에서 유일하게 서는 곳). `--auto`에서는 권고대로 정하고 implement에 모드와 TDD를 명시해 넘긴다. implement는 요청에 명시된 전략을 승인으로 받는다.
5. **구현**: 유닛 순서대로 `/nara-implement`. 커밋은 리뷰 뒤에 하므로 implement에 커밋을 모아 달라고 전한다(유닛은 staged에서 멈춘다). 한 유닛이라도 `Fail | Blocked | Unverifiable`이면 멈춘다.
6. **검증**: `/nara-gap` (생성 모드). 점수가 80 미만이면 P0 Missing만 `/nara-implement`로 한 번 보완하고 `/nara-gap --verify`. 그래도 80 미만이면 멈춘다. `browser-visible: yes` AC는 여기서 돌리지 않고 receipt에 미검증으로 적는다.
7. **리뷰**: `/nara-code-review --staged` (기본 `--fix=safe`). `--staged`인 이유는 기본 범위가 untracked까지 넣어 `docs/` 산출물을 리뷰하기 때문이다. Verifier가 증명한 수정은 다시 stage한다. 미해결 critical·major finding이나 `MISMATCH`가 남으면 멈춘다.
8. **커밋**: 리뷰가 통과하면 staged 변경을 커밋 하나로 남긴다. 메시지 형식은 `nara-implement`의 커밋 규칙과 같고, 원본이 티켓이면 그 키를 쓴다. 커밋 훅이 실패하면 `--no-verify`로 넘기지 않고 staged로 둔 채 멈춘다.
9. **보고**: 아래 Receipt.

## 두 모드 모두에서 멈추는 것

`--auto`가 넘기지 않는다: 원본을 못 읽음, 원본 본문이 비어 있음, 무관한 변경이 섞인 작업 트리, 다른 원본의 `docs/requirements.md`, 구현에 필요한 사실이 원본에도 코드에도 없음, implement 실패, gap 보완 후에도 80 미만, 리뷰 미해결 결함. 멈추면 어디까지 됐는지와 사유를 적는다. 다시 부르면 산출물(`requirements.md`, `plan.md`의 `✅ done`, `gap.md`)을 읽고 그다음 단계부터 이어 간다.

**하지 않는 것**: push, PR, merge, 원본(Jira·Confluence)에 쓰기. 특히 PR은 사용자가 여는 때를 정한다. 결과물은 로컬 커밋 하나와 `docs/` 산출물뿐이다.

## Receipt

출력 계약 4요소에 더해:

- 단계별 결과 한 줄씩(readiness 판정, 유닛별 implement 상태, gap 점수, 리뷰 status 블록 요약).
- `--auto`로 채택한 결정 목록(`[auto: 권장안 채택, 미확인]` 전부). 없으면 "없음".
- 미검증으로 남은 `browser-visible: yes` AC와 `[draft]` AC.
- readiness가 질문을 냈으면 [원본 보강안](references/readiness.md#원본-보강안) 블록.
- 커밋 해시와 제목.
- 다음: 미검증 화면 AC가 있으면 `/nara-browser-verify`, 없으면 `/nara-pr`(사용자가 부른다).

마지막 줄은 스케줄러가 읽을 수 있게 고정 형식으로 쓴다: `DELIVER_RESULT: committed <해시>` 또는 `DELIVER_RESULT: STOPPED <단계 번호>: <사유>`.
