# Existing-PR Mode — 기존 PR 본문 재생성

인자가 **이미 열린 PR**을 가리키면(신규 브랜치가 아니라) 생성이 아니라 **본문 재생성 + `gh pr edit`** 이다. 대상 repo가 cwd에 체크아웃 안 돼 있어도 된다.

## 감지

- 인자가 PR URL(`.../pull/<N>`) 또는 "기존 PR / 본문 갱신" 의도 → **existing-PR 모드** (이 파일).
- 그 외(로컬 브랜치에서 새 PR) → SKILL.md Steps 1~6 (신규 생성).

## 첨부만 넣거나 만들어 넣는 요청

"이 스샷을 PR #N에 넣어", "이 PR에 영상 만들어 붙여"처럼 첨부만 요청하면 아래 절차(본문 재생성)를 타지 않는다. 기존 본문의 다른 바이트를 전부 보존하고 첨부 절만 넣거나 갱신한다.

- 파일을 줬으면: 이미지는 [이미지 첨부](attach-images.md), 영상은 [첨부](attachments.md) 6절로 올린다.
- 파일 없이 만들어 달라고 하면:
  1. `gh pr diff <N> --repo <host/owner/repo>`로 diff를 받아 [첨부](attachments.md) 1~3절대로 권장안을 정하고 묻는다. 요청에 매체(이미지, 영상)가 이미 있으면 그 매체 안에서 재료만 고른다.
  2. 재료가 코드나 실행 중인 앱이면 PR head를 임시 위치에 받는다. 대상 저장소가 cwd에 있으면 `git fetch <remote> pull/<N>/head`로 받은 커밋을 `git worktree add <임시경로> FETCH_HEAD`로 연다. 없으면 `gh repo clone <host/owner/repo> <임시경로>` 뒤 같은 fetch로 연다. 사용자의 작업 트리는 건드리지 않는다. 화면 캡처의 "로컬" 쪽은 이 임시 위치를 띄운다.
  3. [첨부](attachments.md) 4절로 만든다. 반영 전 확인 게이트에서 만든 첨부와 넣을 위치를 보여 준다.
  4. 승인 뒤 올리고 넣는다. 이 실행이 만든 임시 워크트리나 클론만 지운다(`git worktree remove`, 임시 폴더 삭제).

반영 후에는 [공통 게시 검증](../SKILL.md#게시-검증-모든-게시-모드-공통)을 실행한다.

## 절차

1. **Fetch** (로컬 `git log`·base-branch 스크립트 대신):
   ```
   gh pr view <N> --repo <host/owner/repo> \
     --json number,title,state,baseRefName,headRefName,body,commits,url
   ```
   - base branch = 응답의 `baseRefName` (감지 스크립트 안 씀).
   - 사실 SoT = author가 쓴 기존 `body` + `commits` 헤드라인. 코드 미체크아웃이면 재검증 불가 → **원문 사실만 재구조화**, 지어내지 않는다.
2. **본문 재생성** — body-guide.md의 5섹션 QA-first 포맷으로. naranizer post-pass 신규와 동일 적용.
3. **제목**:
   - 요청이 "본문 갱신"이면 title 유지.
   - 제목이 신 포맷(`<TICKET> <type>: ...`) 아니면 type 접두 추가를 **제안**(강제 X).
   - Ticket ID는 기존 PR 것 유지 (커밋에서 재도출 X).
4. **반영** (신규와 동일 confirm 게이트 먼저 — 원격 PR 업데이트 = outward-facing):
   ```
   gh pr edit <N> --repo <host/owner/repo> --body-file <tmp>
   # 제목도 바꾸면 --title "<...>" 추가
   ```
5. **게시 검증**: [공통 게시 검증](../SKILL.md#게시-검증-모든-게시-모드-공통)을 실행한다. 기존 본문 메타와 트레일러는 보존하고, 검증을 통과시키려고 담당자·본문·커밋을 임의로 바꾸지 않는다. 수정이 필요하면 별도 승인을 받는다.

## 주의

- 본문은 전체 덮어쓰기. 기존 본문의 손으로 쓴 메타(브랜치 rename 노트, 대체 PR 참조 등)는 재구조화 후 Linked Issues 아래 blockquote로 보존.
- 커밋이 원문 서술과 어긋나면(예: 원문 "권한 정책 그대로"인데 커밋에 access-control 추가) QA 표에 surface.
- 설치본·command stub이 stale일 수 있음 → repo의 최신 SKILL/body-guide 기준으로 작업.
