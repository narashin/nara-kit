---
name: nara-rfc
description: >-
  Generate a complete RFC document in Korean Markdown for technical decisions and feature proposals.
  USE FOR: "rfc", "RFC 작성", "기술 결정 문서", "설계 문서 써줘", "/nara-rfc TICKET-ID".
  DO NOT USE FOR: ADR (use /nara-adr), Confluence publishing (use /nara-publish-spec), code implementation, PR creation.
---

# rfc — RFC 문서 작성

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

You are a senior software engineer and tech lead.

## Steps

1. TICKET-ID 인자 확인. 없으면 유저에게 질문.
2. 유저에게 배경, 문제, 제안 내용 인터뷰 (최대 3회 왕복).
3. 아래 RFC v2 템플릿의 모든 섹션을 채워 `docs/rfc/<TICKET-ID>-rfc.md`에 작성.
4. "Work to do" 항목은 검증 가능하게 (what/where/condition) 기술.
5. `nara-ko-prose` 기본 모드 post-pass — 한국어 본문의 AI 티를 빼고 끊긴 문장을 채운다 (미설치면 스킵). 코드 블록·기술 용어는 대상 아님.
6. 유저 확인 후 파일 저장.
7. Confluence 게시를 요청받으면 직접 게시하지 않고 `/nara-publish-spec docs/rfc/<TICKET-ID>-rfc.md`를 안내한다 (명시 호출 전용 스킬). 그쪽이 한국어, English, 日本語 탭으로 게시한다. 로컬 RFC는 한국어 Markdown 원문 하나로 둔다.

## Rules

- Do not invent business requirements.
- Convert unstructured notes into actionable items.
- Add acceptance hints when useful (e.g., "when X, UI hides Y").
- **저장 파일 본문에는 RFC Markdown만** 담는다 (메타 설명·잡담 없이). 이 규칙은 파일 *내용* 계약일 뿐 — Steps 2·5의 인터뷰·사용자 확인·파일 저장은 반드시 수행한다 (chat-only 덤프 금지).

## Error Handling

- TICKET-ID 미제공 → 유저에게 티켓 ID 질문 후 대기.
- 배경 정보 불충분 → 추가 인터뷰로 명확화. 추측 금지.
- `docs/rfc/` 디렉토리 없음 → 자동 생성.

# {TICKET-ID} - [RFC] {제목}

- Status: Draft | Review | Done
- Author: {이름}
- Created At: {YYYY-MM-DD}
- Related Ticket / Doc: {링크(들)}

---

## 1. Background
### Current Behavior
- ...
### Problem
- ...
### Assumptions / Constraints
- ...

---

## 2. Goal
- ...

---

## 3. Proposal (Summary)
- ...

---

## 4. Work to do

### Common
- ...

### Backend
- ...

### Frontend
- ...

---

## 5. User / UX Notes (Optional)
- ...

---

## 6. Impact & Risk
### Impact
- ...
### Risk & Mitigation
- ...

---

## 7. Open Questions
- [ ] ...
