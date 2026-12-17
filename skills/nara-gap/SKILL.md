---
name: nara-gap
description: >-
  Analyze gap between docs/requirements.md and codebase, producing docs/gap.md with a score (0-100).
  USE FOR: "gap", "gap 분석", "구현 얼마나 됐어", "요구사항 대비 진행률", "--verify".
  DO NOT USE FOR: writing requirements (use /nara-ac-draft), code implementation, code review.
---

# gap — 요구사항 vs 구현 갭 분석

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

`docs/requirements.md`와 현재 코드베이스를 비교하여 갭을 분석한다.

## 모드 (`$ARGUMENTS`)

- (없음) → 전체 갭 분석 + gap.md 생성
- `--verify` → 기존 gap.md 기준 재검증 (경량)
- `--score` → gap.md에서 점수만 산출

**호출 시점** (ADR-0001): 구현 후 **verify 단계**에서 인자 없이 1회 호출해 `gap.md` 생성과 판정을 함께 한다. `--verify`는 그 이후 반복 재검증용이며 `gap.md` 존재가 전제다 — gap.md가 없는데 `--verify`로 들어오면 생성 모드로 안내한다. spine 진입 전(구현 전) 호출은 greenfield에서 score ~0의 무정보 산출물이므로 하지 않는다. **예외**: brownfield 인수인계·진행률 파악이 먼저 필요하면 사용자가 직접 호출한다.

**담당 범위**: 코드에서 확인 가능한 AC. `browser-visible: yes` AC의 런타임 판정은 `nara-browser-verify` 몫이며, 여기서는 grep 근거가 없으면 `Unknown`으로 두고 갭으로 단정하지 않는다.

## 생성 모드

전제: `docs/requirements.md` 존재 필수. 없으면 "/nara-ac-draft 먼저 실행" 안내 후 중단.

판정 룰은 [references/gap-rubric.md](references/gap-rubric.md) 기계 적용. LLM 자의 판단 금지.

1. requirements.md 읽기
2. **Verbatim pre-scan** (자동):
   - requirements.md에서 따옴표/백틱/코드블록 안 모든 텍스트 추출
   - 각 텍스트에 대해 `git grep -F` 실행 → 0건이면 rubric §1에 따라 **Missing 강제**
   - LLM 판단 거치지 않음
3. 각 요구사항별 코드베이스 구현 상태 확인 (Grep/Glob, 핵심 로직만)
4. rubric §3 Evidence 강제 룰 적용 → Implemented 주장 중 매핑 불가 항목 Partial 강등
4-bis. rubric §3-bis 적용 → 다수면 요구사항 중 일부 수면만 구현·권한/보안 테스트 부재 항목 Partial 강등, 수면 간 불일치는 Missing 강제
4-ter. rubric §3-ter 적용 → producer(backend/API/serializer/DTO) 부재 주장이 consumer-side 단서뿐이면 Missing 확정 금지, `Needs Confirm` "missing producer evidence"로 강등
4-quater. rubric §3-sexies 적용 → 프로젝트 테스트를 한 번 돌려 `Implemented` 항목마다 `[run]`/`[static]`을 붙이고, 다루는 테스트가 실패한 항목은 Partial 강등
5. Agreed Exceptions 반영 (갭에서 제외)
6. `[UNVERIFIED]` 항목 → Agreed Exceptions로 분류
7. rubric §4 정족수 판정 → 누적 의심 < 정족수일 때만 부족분 표집. 재표집 금지
8. **Priority Classification** (rubric §6): 모든 항목을 P0/P1/P2로 분류. 근거 1줄 trace 출력 필수. `.claude/overrides/gap.md` 존재 시 격상만 적용
9. **Gate 판정**: P0 Missing 카운트 + 테스트가 실패한 P0 카운트 + score로 `✅ review-ready` / `❌ blocked by P0` / `⚠️ score < 80` 결정
10. gap.md 생성. Follow template in [references/gap-template.md](references/gap-template.md).
11. **Score history append** (`docs/gap-history.md`): 이번 실행 결과 1행 append (파일 없으면 헤더 + 생성). gap.md는 매 실행 덮어써지므로 점수 추이는 이 파일에 누적 (§Score History).

### 점수 산출
```
Scoreable = Total - Agreed Exceptions          # 평가 대상 요구사항
Score     = (Implemented + Partial*0.5) / Scoreable * 100
```

- **분모 가드**: `Scoreable == 0` (전 항목이 Agreed Exception) → 점수 `N/A ("평가할 요구사항 없음")` 출력, div-by-zero 금지. Gate만 보고.
- **분자 구성 명시** (silent deflation 금지): `Needs Confirm`·`Unknown`은 Implemented로 안 세므로 분모엔 남고 분자엔 안 들어가 점수를 낮춘다 — 이는 **의도된 conservative 처리** (미확인 = 미구현 취급). gap.md에 `Scoreable / Implemented / Partial / Needs Confirm / Unknown` 카운트를 나열해 점수 근거를 투명하게 보인다.

**점수는 진행률 신호. P0 게이트와 독립.** 가중 점수 X — 단일 점수 + 카테고리 분리.

### Score History (`docs/gap-history.md`)

gap.md는 매 실행 덮어써지는 스냅샷이므로 점수 추이는 append-only `docs/gap-history.md`에 보존한다. `/nara-now`의 추세 파악과 `--verify` 반복 시 직전 점수 소실 방지가 목적이다. 스키마와 작성 룰은 [references/gap-template.md](references/gap-template.md) §Score History.

## 검증 모드 (`--verify`)

**코드 재확인** 대상은 기존 gap.md의 Missing/Partial 항목이다. 아래 룰은 이월 후보 **전 항목**에 적용한다 → gap.md 업데이트 + 점수 재산출.
§3-quater 좌표 감사는 **전 항목**. §3-sexies 테스트 실행도 매번 다시 한다(이전 실행의 `[run]`은 이월하지 않는다). Verbatim pre-scan·§3 내용 심사는 재확인 대상 + 이동분 한정(rubric §3 `--verify` 범위). §3 계열 확정 후 §4. `Confirm Log` 먼저 읽어 이월.
점수 재산출 후 `docs/gap-history.md`에 `verify` 행 append (§Score History) — 재검증마다 추이 누적.
**예외 — 권한·보안 항목**: rubric §3-bis에 따라 이전 Implemented여도 실제 각 수면(서버·클라이언트·테스트) 재확인. gap.md 캐시 상태로 complete 이월 금지.

### Notes Reconciliation (필수)

`docs/implementation-notes.md` 존재 시:

1. **읽기**: 5섹션 모두 추출
   - 4섹션 (Design decisions / Deviations / Tradeoffs / Open questions) → 매칭 대상
   - `## Reconciliation Log` (5섹션, 없으면 빈 표) → 이미 박힌 Note ID 목록 추출
   - Log에 이미 있는 Note ID는 매칭 대상에서 **skip** (멱등성)
2. **매칭**: 미처리 entry를 gap.md의 Missing/Partial/Implemented 항목과 매핑
   - Deviations entry ↔ Missing/Partial 항목 (의도된 갭 후보)
   - Design decisions entry ↔ Implemented 항목 (evidence 보강)
   - Open questions [revise] entry → gap.md `## Spec Revise Candidates` 섹션에 surface
3. **사용자 확인**: 매칭된 항목을 한 번의 질문으로 일괄 제시하고 답을 기다린다(런타임에 선택지 질문 도구가 있으면 그것으로, 없으면 채팅으로)
   - "이 N개를 `Agreed Exceptions`로 처리?" — 응답 YES/SELECT/NO
4. **반영**: 확정된 항목 `Agreed Exceptions`로 이동. 점수 재산출
5. **Notes log 갱신** (필수): 확정된 entry를 `implementation-notes.md` `## Reconciliation Log` 표에 append (섹션 없으면 생성). 컬럼: Note ID / Mapped Gap Item / Resolution / Date / Source. 4섹션 원본은 **수정 금지** — Log만 append
6. **rubric §7 Notes Reconciliation** 룰 따름

자세한 매칭 룰: [references/gap-rubric.md](references/gap-rubric.md) §7.

implementation-notes.md 없으면 이 단계 skip.

## 규칙

- Agreed Exceptions 항목은 갭으로 보고하지 않음
- 구현 여부 확인 불가 시 `Unknown (코드 접근 불가)` 표기
- **Gate는 P0 Missing 기반.** 점수만 보고 분기 금지:
  - P0 Missing 0 AND score ≥ 80: "리뷰 단계 진입 가능"
  - P0 Missing ≥ 1, 또는 P0 항목을 다루는 테스트가 실패: "P0 보완 1순위 (점수 무관)"
  - P0 Missing 0 AND score < 80: "P1 보완 권장"
  - score `N/A` (Scoreable 0 — 전 항목 Agreed Exception): P0 Missing 0이 자명 → "리뷰 단계 진입 가능 (평가 대상 요구사항 없음)"
- Evidence는 `파일경로:라인번호` 형식. 코드 내용 인라인 출력 금지
- `파일:라인`은 존재의 증거다. 동작의 증거는 이번 실행에서 통과한 테스트뿐이며(`[run]`), 돌리지 않은 것을 돌렸다고 적지 않는다
- 모든 판정은 [references/gap-rubric.md](references/gap-rubric.md) 기준 따름. "비슷하다" 식 자의 판단 금지
- Verbatim 항목(따옴표/백틱/코드블록 안 텍스트)은 의미 무관 exact match. grep 0건이면 Missing 강제
- Implemented 판정에 evidence 없으면 자동 Partial 강등
- **모든 항목 P0/P1/P2 분류 필수.** 모호 시 conservative — P0로. rubric §6 신호 기반, 근거 1줄 trace

**다음**: P0 Missing 있으면 보완 후 `/nara-gap --verify`. 없으면 `/nara-code-review`.
