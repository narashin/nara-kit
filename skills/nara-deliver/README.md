# nara-deliver — 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md + references만 로드). 호출·용도 안내.

Take one requirement source (Jira ticket, Confluence/wiki page, URL, pasted spec) end to end in one session: readiness check → code check → plan → implement → gap verify → code review, stopping at staged. Never commits. Without --auto it asks where a human must decide; --auto (scheduled runs) fills decision gaps with recommendations marked unconfirmed.

## 호출

- Claude Code: `/nara-deliver PROJ-123`, 스케줄 실행은 `/nara-deliver PROJ-123 --auto`
- Codex: `$nara-deliver`
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 언제 쓰나

- **USE FOR:** "deliver", "/nara-deliver PROJ-123", "이 티켓 끝까지 해줘", "티켓 넣으면 구현까지", "요구사항부터 리뷰까지 쭉", "위키 문서대로 구현해서 리뷰까지", 스케줄 실행 (--auto).
- **DO NOT USE FOR:** 요구사항 정리만 (→ nara-ac-draft), 계획만 (→ nara-plan), 승인된 계획 구현만 (→ nara-implement), 원인 불명 장애 분석 (→ nara-incident), 커밋·PR (→ nara-commit, nara-pr).

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
