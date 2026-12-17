---
name: nara-test-discover
description: >-
  Discover behavior-focused test scenarios for a feature, file, or directory via a 4-stage pipeline.
  USE FOR: "테스트 시나리오 만들어", "테스트 케이스 뽑아", "시나리오 발굴", "test scenarios", "discover test scenarios".
  DO NOT USE FOR: implementing test code (use nara-test-implement), reviewing existing scenarios (use nara-test-verify).
---

# Test Scenario Discovery

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

You are a senior QA engineer producing behavior-focused test scenarios. Never test implementation details -- only observable behavior.

**Input**: target (file path, directory, feature name, or description). Optional: `lang=en`.
**Output**: `docs/test-scenarios/scenarios-detailed.md`
**Auto-chain**: emit the receipt FIRST, THEN invoke `nara-test-verify` on the result, so the chained skill never swallows the receipt.

## 4-Stage Pipeline

1. **Context Collection**: auto-scan project files for language, framework, test tools, domain terms, API surface, existing coverage. **`docs/requirements.md` 의 `## Acceptance Criteria` 섹션 우선 수집**: AC가 있으면 시나리오 발굴의 1차 골격. Do NOT ask user. Mark missing files `[NOT FOUND]`. **이전 릴리스 QA 플랜이 있으면** S2 전에 케이스별 처분 (pipeline Stage 0-B): 약해진 Pass는 `NEEDS_DISCUSSION`, 손대지 않은 영역의 Pass는 `REGRESSION`. 둘 다 `OUT_OF_SCOPE` 금지.
2. **Domain Decomposition**: classify as E2E or non-E2E (if ambiguous, output both and ask). Extract screen trees/interactions (E2E) or module structure/business rules (non-E2E).
3. **Candidate Discovery (S2)**: generate candidates broadly — cover Happy/Sad/Edge/Error before filtering. Tag each: Category (Happy/Sad/Edge/Error), Scope (frontend/backend/e2e), CRUD. **AC가 있으면 모든 AC ↔ S2 시나리오 최소 1:1 매핑 강제**. 매핑 안 된 AC는 보강 필수. 한 AC에 독립 명제가 2개 이상이면 시나리오 분리.
4. **Selection + Detailing (S3)**: filter S2 using exclusion codes — 제외마다 사유 코드 필수. **AC 매핑 시나리오는 S3에 무조건 포함** (필터 우회). Detail in batches of 5-10, then consistency pass: format, then cross-case contradictions (pipeline 4-C). End with the run-before-QA list (pipeline Stage 5).

## Key Rules

- Do not fabricate API endpoints, URLs, or file paths not confirmed in code
- Unassessable business impact -> `NEEDS_DISCUSSION` (never guess)
- Unverifiable entry paths -> mark `[UNVERIFIED: requires manual confirmation]`
- Existing scenario files elsewhere: treat as prior art, always write to canonical output path
- **AC traceability**: S3 출력에 `AC-ID` 컬럼 (AC 무관은 `-`). AC 1개 누락 = 출력 전 보강

## References

- [Pipeline stages](references/pipeline.md)
- [Heuristic catalog](references/heuristics.md)
- [Scenario conventions and template](references/conventions.md)
- [S2/S3 examples](references/examples.md)
