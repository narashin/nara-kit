# Test Scenario Conventions & Output Format

## Mandatory Fields Per Scenario

- `#### [{ID}] {behavior-based title}` -- title reads like a spec
- `**진입경로**:` -- exact entry path (URL, menu, API endpoint, or `Module.method (file:line)`)
- `**실행역할**:` -- Create | Read | Update | Delete | N/A
- `**실행독립**:` -- 가능 | 불가 (serial: {preceding ID})
- `**선행 생성**:` -- only when dependent on another scenario's output
- `**데이터 힌트**:` -- data token format `{PREFIX}-{YYYYMMDD-HHmm}`

**UI 문구와 진입 경로는 본 것만 쓴다.** 기존 화면의 라벨은 언어·대소문자·문장부호·띄어쓰기까지 그대로 인용한다. 진입 경로는 메뉴 단계마다 실제로 확인한 것만 안내문으로 쓴다. 라우트·컴포넌트명·식별자·i18n 키·티켓 문구는 라벨의 증거가 아니다. 확인 못 한 라벨은 지어내지 않는다. 아는 라우트만 적고 `code-only`로 표시한 뒤, 무엇이 빠졌고 무엇을 받으면 채울 수 있는지(스크린샷 한 장 등) 남긴다. 수집 방법은 [ui-evidence](../../nara-browser-verify/references/ui-evidence.md) (같이 설치된 스킬 파일. 없으면 이 문단만으로 진행).

## Step Conventions

- Steps numbered from 0
- Action steps: plain text
- Verification steps: prefixed with `-> 확인:` (Korean) or `-> Verify:` (English)
- Wait times explicit for E2E: `0.5초 대기`, `1초 대기`, `3초 대기`
- Pre-action state checked before action, post-action state checked after

## Structural Conventions

- Group scenarios by CRUD operation (use "N/A" group for non-CRUD like validation, init, logging)
- Serial dependencies declared with `serial:` in 실행독립 field
- Independent scenarios can run in any order
- ID format: `[{SCOPE}-{FEATURE}-{NNN}]` (e.g., `[E2E-PEM-001]`, `[API-ORD-001]`)

## Output File

Write to: `docs/test-scenarios/scenarios-detailed.md`

Create directory if it does not exist. If scenario files exist elsewhere, treat as prior art for gap analysis but do NOT merge/overwrite. Always write to canonical path.

## Template

```markdown
# {Project} {Feature} 테스트 시나리오

- Project: {name}
- Feature: {feature}
- Version: V1
- Selection: S3 {n} of S2 {m} ({m-n} excluded, each with a reason code)

## 공통 사전조건

- 실행 URL: {url or [UNVERIFIED]}
- 계정: {account or [UNVERIFIED]}
- 기본 실행 persona: {role}
- 실패 조건: {global failure conditions}

## 이전 릴리스 처분
| 이전 # | 케이스 | 이전 결과 | 처분 | 근거 (두 문장 인용) | 이어진 곳 |
|---|---|---|---|---|---|

## 시나리오 의존 체인

### Serial 블록
- [{ID}] title -> [{ID}] title -> ...

### 독립 실행 가능
- [{ID}], [{ID}], ...

## 시나리오 제목 인덱스
| ID | 제목 | 분류 | AC-ID | 출처 (S2, 이전 #) |
|---|---|---|---|---|

## 시나리오

### Create

#### [{ID}] {behavior-based title}

**진입경로**: ...
**실행역할**: Create
**실행독립**: 가능
**데이터 힌트**: `{PREFIX}-{YYYYMMDD-HHmm}`

0. ...
1. ...
2. -> 확인: ...

### Read
...
### Update
...
### Delete
...

## 회귀 세트 (REGRESSION)
(scenarios in the same format as above)

## 교차 점검
| 행위자 | 대상 | 상태·사건 | 관계 | 출처별 답 | 판정 |
|---|---|---|---|---|---|

## QA 전 실행 목록
| ID | 이유 | AC 출처 |
|---|---|---|

## 제외한 후보
| S2 | 후보 | 코드 | 사유 |
|---|---|---|---|
| S2-{nnn} | {description} | {EXCLUSION_CODE} | {one line} |
```

`NEEDS_DISCUSSION` 항목도 이 표에 넣고, 사람이 정할 질문을 사유 칸에 쓴다.

`이전 릴리스 처분`, `회귀 세트`, `교차 점검`, `QA 전 실행 목록`은 내용이 있을 때만 쓰고, 쓸 때는 위 제목을 그대로 쓴다. 실행마다 이름이 바뀌면 읽는 사람이 매번 자리를 다시 찾아야 한다.

## Language Support

- Default: Korean
- `lang=en`: switch all labels to English (`-> Verify:`, `Entry path`, `Execution role`, `Independent execution`, `Preceding creation`, `Data hint`, `Common Preconditions`)
- Code identifiers, URLs, technical terms remain in original form
