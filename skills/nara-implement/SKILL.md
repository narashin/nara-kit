---
name: nara-implement
description: >-
  Implement a code change without waiting for strategy approval, have a verifier that did not write it prove it by running it, then commit the unit — never push or open a PR.
  Supports a TDD option (red→green) and direct/delegated execution. Verdict: Pass | Fail | Blocked | Unverifiable.
  USE FOR: "구현", "implement", "execute", "이 계획대로 짜줘", "작업 단위 구현", 구현 실행 단계, "장애 수정", "incident-fix", "장애 리포트대로 고쳐".
  DO NOT USE FOR: 테스트 코드만 생성 (→ nara-test-implement), 원인 불명 버그·장애 분석 (→ nara-incident).
---

# nara-implement — 검증 게이트 구현

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

실행 방법은 묻지 않고 정해서 진행한다. 그 대신 통과 판정은 코드를 쓰지 않은 검증자가 실행 증거로 낸다. 두 규칙의 전문은 [진행과 증명 계약](../nara-now/references/proceed-and-prove.md)에 있다. 파일이 없으면(단독 설치) 이 본문의 규칙만 따른다. 순서를 지킨다:

```text
understand → inspect → strategy → implement → verify → independent verify → commit → report
```

실제로 읽지 않은 출처나 실행하지 않은 검증을 "통과했다"고 보고하지 않는다. 무엇을 만들지는 현재 요청 → 확정된 결정 → `docs/plan.md` → `docs/requirements.md` → CLAUDE.md 순으로 따르고, 지금 동작이 어떤지는 코드가 문서·메모보다 우선한다.

## 1. 전략 (승인을 기다리지 않는다)

수정 전 관련 코드·테스트·상태를 **비파괴적으로** 조사한다(저장소 밖 임시 파일까지 파일 생성·수정·삭제 금지, 에이전트 실행 금지). 돌려 볼 코드는 파일 없이 표준 입력으로 실행한다(`python3 - <<'EOF'`). 조사가 끝나면 실행 모드(`direct`|`delegated`)와 TDD 여부를 정하고, 이유와 함께 `## Strategy`에 적은 뒤 바로 구현한다. "이 전략으로 진행할까요?"라고 묻지 않는다. 요청이 모드나 TDD를 명시했으면 그대로 따른다.

**사람이 정할 결정만 수정 전에 묻는다.** 계획의 전제가 코드와 어긋나거나, 계획대로면 기존 동작이 사라지거나, 구현에 필요한 사실이 요청에도 코드에도 없을 때다. 한 번에 번호를 붙여 묻고 답을 기다린다. 멈춘 보고도 4절 형식이다(`## Strategy`는 결정 뒤 확정할 곳을 표시, `## Receipt` 상태 `Blocked`). 질문은 다른 절에 흩지 않고 `## Receipt`의 마지막 블록 `→ ESCALATE:` 아래에 모은다. 돌려 보면 가려지는 것은 묻지 않고 돌려 본다. 판단 기준·형식은 [실행 세부](references/execution-detail.md).

**장애 리포트가 입력이면** (요청이 장애 수정이고 `docs/incident-report.md`가 있을 때):

- 무엇을 만들지는 리포트가 정한다. 범위는 Proposed Fix와 Similar Patterns까지이고, 리포트는 읽기만 한다.
- TDD로 고정한다. 리포트의 재현 조건을 실패 테스트로 먼저 쓰고 red를 관찰한다. 다 고친 뒤 Side Effects 절의 경로마다 기존 테스트를 돌린다.
- 독립 검증자에게 넘기는 완료 조건은 리포트의 재현 조건과 기대 동작이다. Proposed Fix 중 이 저장소 밖의 일(다른 저장소의 호출부 등)은 완료 조건에서 빼고, `## Remaining risks`와 next에 사람이 할 일로 적는다.
- 리포트의 전제가 코드와 어긋나면 고치지 않고 멈추고 `/nara-incident` 재실행을 안내한다.
- 장애 수정 요청인데 리포트가 없으면 아무것도 쓰지 않고 `/nara-incident`를 먼저 안내한다.

## 2. Implementation Notes Gate (scope-scaled)

execute 진입 시 scope를 먼저 판정한다. `small`(1-2 files, 단일 관심사)은 **전체 skip**하고 verify에 "small scope — notes skipped" 1줄만 남긴다. `medium`/`large`는 `docs/implementation-notes.md`를 생성(pre-flight)하고, 코드 변경 응답마다 trailing `📝 notes:`를 붙이며, verify 진입 시 파일 미존재·4섹션 전부 공백이면 **reject**한다. 계약 전문·파일 구조·카테고리 정의는 [implementation-notes](references/implementation-notes.md).

`nara-gap --verify`가 이 파일의 `## Reconciliation Log`를 쓰고 `nara-retro`와 `nara-handoff`가 그걸 읽으므로, **경로와 섹션명을 바꾸지 않는다.**

## 3. 구현과 검증

정한 모드로 가장 작은 일관 단위씩 구현하고 focused verification을 반복한다. TDD를 골랐으면 **실제 실행해 red를 관찰한 뒤** 최소 구현으로 green — 사후에 테스트를 붙여 TDD라 부르지 않는다. non-TDD에서도 검증을 생략하지 않는다. 완료 후 가장 넓은 관련 검증을 한 번 실행하고 실패를 `change-related`/`pre-existing`/`environment`/`unverifiable`로 분류한다. 고위험 변경에만 독립 reviewer 1회(review→fix→regression). 상세: [실행 세부](references/execution-detail.md).

**독립 검증.** 위 검증은 구현자가 한 것이라 후보다. 동작이 바뀌는 변경이면 새 서브에이전트 하나를 검증자로 띄운다. 검증자에게는 유닛의 완료 조건 원문, diff를 얻는 명령, 검증 명령을 찾을 곳만 넘기고 구현자의 보고는 넘기지 않는다. 검증자는 조건마다 `proven | broken | unverifiable`을 실행 증거(명령, 종료 상태, 출력)와 함께 돌려준다. `broken`이면 고치고 **새** 검증자를 한 번 더 띄우며, 그래도 남으면 `Fail`이다. 문구·주석·문서처럼 동작이 안 바뀌는 변경은 건너뛰고 그 사실을 한 줄로 적는다. 서브에이전트를 띄울 수 없으면 상태를 `Pass (독립 검증 없음)`으로 적는다. 검증자 계약은 [실행 세부](references/execution-detail.md#독립-검증자).

## 4. 커밋과 보고 (PR은 열지 않는다)

**push·PR·merge·tag·release·publish 금지.** 특히 PR은 사용자가 여는 때를 정한다. 여기서 열지 않는다.

상태가 `Pass`면 이 유닛의 변경을 커밋한다. 유닛 하나에 커밋 하나다.

- 이 유닛이 바꾼 파일만 stage한다. 작업 트리에 있던 다른 변경은 건드리지 않는다.
- 메시지 형식은 프로젝트 규칙(CLAUDE.md·AGENTS.md)이 정하면 그것을 따르고, 없으면 `<티켓 키> <type>: <subject>` 한 줄로 쓴다(type은 feat·fix·docs·refactor·perf·test·chore 중 하나, 72자 이내, 파일 경로가 아니라 목적을 적는다). 티켓 키는 요청에 있으면 그것을, 없으면 계획이나 요구사항의 소스 줄에 적힌 것을 쓰고, 어디에도 없으면 뺀다.
- 커밋 훅이 실패하면 `--no-verify`로 넘기지 않는다. 변경을 staged로 두고 훅 출력을 보고에 옮긴다.
- 사용자나 호출한 스킬이 커밋을 모아 달라고 했으면 커밋하지 않고 staged에서 멈춘다.
- `Fail`·`Blocked`·`Unverifiable`이면 커밋하지 않는다.

`docs/plan.md`의 유닛을 구현했고 상태가 `Pass`면, **그 유닛 헤딩에만** `— ✅ done`을 붙이고 같은 커밋에 넣는다 (`## T-2 …` → `## T-2 … — ✅ done`). 다른 유닛·본문은 건드리지 않는다. 이게 `nara-now`가 진행 위치를 추측 없이 읽는 유일한 근거다. `Fail`·`Blocked`·`Unverifiable`이면 표식을 붙이지 않는다. 다른 사용자 호출형 스킬도 자동 실행하지 않는다.

change-related 실패가 남으면 `Fail`, 입력·권한·결정이 없으면 `Blocked`, 검증했으나 증거를 못 얻으면 `Unverifiable`. 이 상태를 완료로 보고하지 않는다. **`Pass`는 검증자가 `proven`으로 돌려준 실행 증거로만** — 구현자가 성공을 자기선언(self-adjudicate)하지 않는다. `경로:라인`은 코드가 있다는 증거이지 동작한다는 증거가 아니다. 못 얻으면 `Pass`가 아니라 `Unverifiable`.

`## Strategy`(고른 모드·TDD와 이유) / `## Changed`(동작 설명) / `## Verification`(구현자 검증: 명령·결과·실패 분류. 이어서 독립 검증: 조건별 판정과 명령·출력) / `## Remaining risks` / `## Receipt`(상태 `Pass|Fail|Blocked|Unverifiable`, 커밋 해시 또는 staged로 둔 이유, Evidence는 동작이면 명령과 출력, 위치면 `파일:라인`)로 보고한다. 제목은 번역하지 않고 이 이름 그대로 쓴다.
