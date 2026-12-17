---
name: nara-explain
description: >-
  Generate shareable explanations of code, features, projects, or PRs tailored to a specific audience.
  USE FOR: "explain", "설명해줘", "explain to PM", "온보딩 문서", "이 PR 뭐 바꿨는지 설명해줘", "이 커밋 설명", "diff 설명".
  DO NOT USE FOR: own study notes (use nara-eli5-note), code review, documentation generation, "발표 자료" slides (use nara-presentation).
---

# Explain

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

Generate shareable explanations for others. Unlike `nara-eli5-note` (a study note the user keeps for their own learning), this skill produces content the user delivers to a target audience.

## Step 1: Identify audience and scope

Infer from user message. If not stated, ask.

| Audience | Depth |
|----------|-------|
| Tech peer (팀원, 리뷰어) | Implementation details + design rationale |
| New member (신규, 온보딩) | Project context + file map + entry points |
| Non-tech (PM, 기획자) | Feature purpose + user impact, no code |
| External (발표, 컨퍼런스) | Problem background + approach + results |

| Scope | Strategy |
|-------|----------|
| Project | CLAUDE.md/AGENTS.md/README -> directory structure -> key files |
| Feature | Components/services/routes + data flow |
| Method | Function body + call context + I/O |
| Change (PR, branch, commit, range, working tree) | One self-contained HTML file: [change-html](references/change-html.md) |

Change scope with no stated audience goes to Tech peer without asking (code tour). Otherwise, when the result will be an HTML page whose format is chosen (Step 3), ask the audience and the format in one message, using the table in [formats-by-audience](references/formats-by-audience.md).

## Step 2: Explore code

Read code before explaining — no guessing. If nothing found, report "no results" and stop.

## Step 3: Generate explanation

Use audience-matched format. Default to Tech peer if audience not specified.

- **Brief mode**: when user says "짧게", "슬랙에 올릴", or "한 문단" — max 5 bullet points.
- **Change scope**: HTML file at `docs/explain/<target>.html`. For Tech peer and New member, write a tour JSON and let `assets/build_tour.py` build the page (narration on the left, the real diff on the right), then pass it through `assets/check_explain.py`. If the pinned commits are in no local clone, build the same page with `--gh HOST/OWNER/REPO` (host from the PR URL) (reads both commits through `gh api`); never replace the diff with head-only excerpts or a hand-made page. Only when neither a clone nor `gh` can read the commits, use the change template and say why in the receipt. For Non-tech and External, choose a format from formats-by-audience instead; the checker does not apply and the receipt says so. Change-scope pages then go through the claim check in change-html: always for Non-tech and External, on request otherwise. Markdown only when asked ("md로", "마크다운") or in Brief mode.
- **Other scopes**: Markdown document by default. Save to `docs/explain-<target>.md` when it runs past about 40 lines or the user asks for a file. When the user asks for a page, pictures, or something to share or present ("HTML로", "그림으로", "공유용"), write one HTML page at `docs/explain/<target>.html` in a format chosen from formats-by-audience. `<target>` is the short SHA, `pr-<N>`, or the feature name in kebab-case.
- **Video**: when the user asks for a video ("영상으로", "설명 영상", "내레이션 붙여서"), write no script and no video: `nara-video` writes the script, has the user check it, and makes the video. Hand off as the 영상 section of [formats-by-audience](references/formats-by-audience.md) says.
- **Slides**: a slide deck or PPTX ("발표 자료", "슬라이드", "PPT") is `nara-presentation`'s. Write no deck: hand off, with the explanation as its material when one was already written.
- **Polish**: when the explanation is Korean, pass its prose through [nara-ko-prose](../nara-ko-prose/SKILL.md) in its default mode before the checker and delivery (removes AI writing patterns, then repairs dropped particles). Code, identifiers, quotes and diagrams are out of its scope. Skip when that skill is not installed.
- **Reply**: when a file was written, the reply is a receipt (path, pinned `base..head` for changes, checker result, what was not verified), not the document again.

## Step 4 (optional): Publish

Only when an HTML page was written and `~/.claude/overrides/nara-explain.md` exists: ask once whether to publish it, and follow that file only if the user says yes in this run. A yes never carries over to the next run. Without the file, skip this step and say nothing about publishing.

## Rules

- Only state facts verified from code. Mark uncertain content `[UNVERIFIED]`. Facts taken from docs (CHANGELOG, ADR, README) are allowed when cited as such.
- Non-tech audience: no code snippets.
- Change scope: cite each substantive claim as `path:line` (head lines; deleted code as `base:path:line`). For an External audience the citations go in the receipt, not on the page.

**Load** [references/change-html.md](references/change-html.md) for change scope. **Load** [references/formats-by-audience.md](references/formats-by-audience.md) before writing any HTML page whose format is chosen. **Load** [references/output-formats.md](references/output-formats.md) for the other audience templates (Tech Peer / New Member / Non-tech / External / Brief) and the Markdown change layout used only when Markdown is requested.
