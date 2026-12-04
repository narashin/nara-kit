# nara-figma-audit — 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md + references만 로드). 호출·용도 안내.

Audit a Figma mock before handoff: compare the frame against the team's UI guide and planning doc, and against itself, and report numbered findings with the quoted rule and its location. Read-only on Figma; never edits the mock or code.

## 호출

- Claude Code: `/nara-figma-audit`
- Codex: `$nara-figma-audit`
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 언제 쓰나

- **USE FOR:** "시안 검수", "시안이 가이드랑 맞는지", "기획서랑 시안 다른 곳", "figma audit", "시안 넘기기 전에 확인", "mock vs guide", "mock vs spec".
- **DO NOT USE FOR:** comparing a mock with a running screen or fixing code to match it (→ nara-ui-diff figma-diff mode), auditing a DESIGN.md against code tokens (→ nara-design-md), drawing or editing a mock (→ nara-design-studio), reviewing code (→ nara-code-review).

## 설정

소비 저장소에 프로필 폴더(`.agents/figma-audit/` 또는 `.claude/figma-audit/`)가 필요하다. 첫 실행이 서식을 만들고 멈춘다. 가이드 경로와 기획서 위치를 채운 뒤 다시 부르면 규칙표 초안을 만들고, 사람이 확인한 뒤부터 대조한다. 자세한 절차는 [SKILL.md](SKILL.md).

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
