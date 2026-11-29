# retro: 소유자 충돌 tiebreaker와 실패 처리

본문(`SKILL.md`)에서 분리한 조건부 규칙. **충돌이 났을 때**, **실패했을 때**만 필요하다.
매 세션 발동하는 계약(🔴 CHECKPOINT preview, dual-store, 추천 lane 금지어)은 본문에 남아 있다 — 여기로 옮기지 말 것.

## 타깃 충돌 tiebreaker

한 학습이 2개 lane에 걸칠 때:

- **미래 세션/팀 동작을 기계로 판정할 수 있는 rule** ("gap<80이면 PR 차단", "커밋 전 식별자 스캔") → **설계 또는 결정적 검사가 우선**이다. 지침 파일에는 쓰지 않는다. 검사가 생기기 전까지 임시로 한 줄이 필요하면, 그 줄에 검사로 옮길 자리를 같이 적는다.
- **판단이 필요해 기계로 판정할 수 없는 rule·가이드라인** ("PR 본문은 독자가 겪는 변화로 쓴다") → **지침 파일 suggest-only 우선** (repo=팀, user=개인). 지침 파일은 `CLAUDE.md`(Claude Code)와 `AGENTS.md`(Codex 등) 중 그 repo·사용자가 실제로 쓰는 쪽이다. 둘 다 있으면 한쪽이 다른 쪽을 import하는지 보고 원본에 추천한다. 이하 `CLAUDE.md`는 이 지침 파일을 가리킨다.
  지침 파일은 매 세션 context에 로드되고 repo는 git으로 공유됨 — recall-on-search인 memory보다 rule 전파에 맞다.
  그 rule이 *왜* 생겼는지가 코드·rule 텍스트만으로 복원 불가할 때만 memory에도 이유를 별도 write (2개 타깃 허용 예외).
  - **판별선**: 규범(prescriptive — "앞으로 X 해라") → CLAUDE.md. 서술(descriptive — "이 코드/시스템은 이렇게 동작한다"는 사실·주의사항) → auto-memory. 둘 다면 위 예외로 양쪽.
- 그 외 모든 충돌 (일회성 결정·발견 등) → 처분 표의 **위쪽 행 우선** (설계 > 결정적 검사·hook > auto-memory > CLAUDE.md > ADR > skill).

## skill 추천 트리거 (고정밀 — 노이즈 방지)

**둘 다** 만족할 때만 skill 후보로 표면화. 아니면 침묵.

1. **절차형** — 재실행 가능한 multi-step 루틴 (결정→ADR, 사실→memory, **절차→skill**)
2. **반복** — 이번 세션 2회+ 수동 반복 OR 관련 memory 이미 존재(재발)

드물게·믿을 만하게 > 매번·무시됨. 무차별 추천은 안 눌린다.

## 실패 처리 (if-then)

| 트리거 조건 | 일차 대응 | 여전히 실패 시 |
|---|---|---|
| memory dir / 타 repo `CLAUDE.md` grep 불가 | `duplicate_status: unknown` 표시 | CREATE/UPDATE 결정을 사용자 확인으로 위임 (단정 금지) |
| memory MCP 도구 검색 0건 | 더 짧은 명사 키워드로 재시도 | `duplicate_status: unknown` 표시 → CREATE/UPDATE를 사용자 확인으로 위임 (0건을 부재로 단정 금지) |
| memory MCP 도구 미설치·호출 실패 | dual-store skip, 파일 층만 write | receipt에 `store: file-only (<사유>)` 명시 — 조용히 넘어가지 않음 |
| `audit.sh` 부재(부분 설치)·`jq`/`git` 없음 | health check skip | receipt에서 그 줄 생략. 실패가 아니다. retro는 grooming에 의존하지 않는다 |
| 학습에 세션 근거(파일·커밋·발언) 못 댐 | 해당 후보 discard | 사유를 라우팅 표 `근거` 열에 명시 |
| 외부 스킬(`skill-development`·`hook-development`) 부재 | 수동 fallback 안내 (CLAUDE.md "When Adding a New Skill") | 추천 lane 유지. retro가 대신 만들지 않는다 |
| 하다 만 일·열린 질문이 보임 | 쓰지 않음 | receipt에 `handoff 후보` 한 줄 → `/nara-handoff` |
| implementation-notes.md resolved entry와 중복 | 해당 entry skip | 애매하면 후보로 올리되 근거에 "중복 의심" 표기 |
