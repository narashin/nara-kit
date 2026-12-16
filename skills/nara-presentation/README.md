# nara-presentation 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md + references만 로드). 호출·용도 안내.

발표용 메모를 아이디어, 대본, 발표 파일 중 요청한 단계까지 발전시킨다. 파일은 오프라인에서 열리는 단일 HTML(전체 화면, 방향키, 요청 시 모션)이고, 요청하면 글자·표·막대가 그림이 아니라 고칠 수 있는 객체로 들어간 PPTX도 만든다. 구성안과 핵심 본문 한 장의 테마 미리보기를 확인받은 뒤 전체 덱을 만들고, 넘침, 구성안 밖 문구, PPTX 편집 가능 여부, 마지막 렌더와의 일치를 스크립트가 검사해 통과해야 전달한다.

## 호출

- Claude Code: `/nara-presentation`
- Codex: `$nara-presentation`
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 언제 쓰나

- **USE FOR:** "발표 자료", "발표자료 만들어", "발표 준비", "슬라이드 만들어", "PPT 만들어", "PPTX", "구글 슬라이드", "발표 대본", "발표 아이디어", "발표 목차", "nara-presentation".
- 필요한 것: Node.js 20 이상, Google Chrome. 변환 런타임(dom-to-pptx 2.1.3, playwright-core, 글꼴 패키지, 약 320MB)은 처음 파일을 만들 때 묻고 에이전트가 `~/.cache/nara-presentation`에 설치한다. 저장소에는 아무것도 설치하지 않는다.
- 테마: 중립 테마 21개 중에서 사용자가 고른다. 전체 목록은 `~/.cache/nara-presentation/gallery/gallery.html`(처음 미리보기 때 만든다).
- 결과 기본 위치: `~/Documents/nara-presentation/<YYMMDD>-<slug>/`. 같은 이름의 폴더가 있으면 덮어쓰지 않는다.
- **DO NOT USE FOR:** 코드·PR·기능 설명 문서나 페이지 (→ nara-explain), 영상 (→ nara-video), 개인 학습 노트 (→ nara-eli5-note), 기획서 (→ nara-planning).

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
- 덱 명세 형식: [references/spec.md](references/spec.md)
