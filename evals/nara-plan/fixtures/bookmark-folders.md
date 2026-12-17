---
sources: [internal-draft]
generated_by: nara-ac-draft
intent: "북마크를 폴더로 정리"
---

# Requirements — 북마크 폴더

읽기 앱 사용자가 저장한 북마크를 폴더로 묶어 정리한다. 기존 북마크 목록 화면(`/bookmarks`)과
북마크 API(`GET/POST /api/bookmarks`)는 이미 있다.

## User Stories

- US-1: 사용자로서 폴더를 만들어 북마크를 주제별로 묶고 싶다.
- US-2: 사용자로서 북마크를 다른 폴더로 옮기고 싶다.
- US-3: 사용자로서 필요 없는 폴더를 지워도 안의 북마크는 잃고 싶지 않다.

## FR

- FR-1: 사용자는 이름을 입력해 폴더를 만들 수 있다. 같은 이름의 폴더는 만들 수 없다.
- FR-2: 사용자는 북마크를 폴더로 옮길 수 있다. 북마크는 한 번에 한 폴더에만 속한다.
- FR-3: 폴더를 지우면 안의 북마크는 `미분류`로 옮겨진다.
- FR-4: 사용자 한 명이 만들 수 있는 폴더는 최대 20개다.

## AC

- AC-1 (FR-1, browser-visible: yes): Given `/bookmarks` 화면, When 사용자가 "새 폴더"를 눌러
  이름 `여행`을 입력하고 저장하면, Then 왼쪽 폴더 목록에 `여행`이 바로 보인다.
- AC-2 (FR-1, browser-visible: no): Given `여행` 폴더가 이미 있을 때, When 같은 이름으로
  `POST /api/folders`를 호출하면, Then 409와 `FOLDER_NAME_TAKEN`을 돌려준다.
- AC-3 (FR-2, browser-visible: no): Given 북마크 B가 폴더 A에 있을 때, When
  `PATCH /api/bookmarks/{id}`로 `folderId`를 C로 바꾸면, Then B는 C에만 속한다.
- AC-4 (FR-3, browser-visible: no): Given 북마크 3개가 든 폴더, When 폴더를 지우면,
  Then 3개 모두 `미분류`에 있고 지워진 북마크는 0개다.
- AC-5 (FR-4, browser-visible: no): Given 폴더 49개를 가진 사용자, When 50번째 폴더를
  만들면, Then 201로 생성된다.

## Unknown / Needs Confirmation

- 폴더 이름 최대 길이는 정해지지 않았다.
