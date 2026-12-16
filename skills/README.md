# nara-kit skills

하고 싶은 일에 맞춰 **61개 스킬** 중 하나를 고르세요. 어디서 시작할지 모르겠다면 [nara-now](nara-now/README.md)가 현재 상태를 보고 다음 행동을 추천합니다.

← Back to [root README](../README.md).

## Catalog / 카탈로그

### 준비·기획 / Prepare & Plan

요구사항을 로컬화하고, 설계를 찌르고, 작업 단위로 쪼개고, 결정을 문서로 남긴다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-ac-draft` | Write `docs/requirements.md`: localize an external source keeping its AC verbatim, or draft US + Gherkin AC from a one-line intent / 외부 원본(Jira·Confluence·Figma·붙여 넣은 본문) 로컬화 또는 한 줄 의도 → US + Gherkin AC. 원본에 AC가 없을 때만 `[draft]`로 초안 |
| `nara-grill` | Pressure-test an idea/design/plan — fact-first, every answerable decision per round (설계 탐색 단계) / 사실 조사 후 답할 수 있는 결정을 한 라운드에 묻고 의존 질문만 미룸 |
| `nara-research` | Compare external prior art for one pending decision, or distill a source skill/repo into keep/adapt/omit (every source pinned to a revision) → `docs/research/*.md` / 결정 하나를 위한 외부 선행 사례 비교 또는 남의 스킬·repo 증류. 제안만, 적용은 skill-forge·adr |
| `nara-ask-repo` | Answer one concrete question about a repo's behavior — this repo, another checkout, or a remote GitHub repo pinned to a commit — read-only, `path:line` beside every claim / 저장소 동작 질문 하나에 근거로 답한다 (값 출처·존재 여부·영향 범위·책임 위치, 다른 저장소도) |
| `nara-planning` | Own one feature's planning bundle (`docs/product/<slug>/`: PRD, evidence ledger, decision log, conditional policy/flow/IA) and drive it by a coverage table; offers grill/ac-draft/claim-audit in-session on consent / 기능 기획 묶음 소유 + 커버리지 표로 다음 단계 안내·이어 가기 |
| `nara-roadmap` | Turn an unclear situation into a constraint-aware roadmap: frontier-round interview, fixed/negotiable/unknown constraints, milestones with completion evidence, recurring ops apart, no-go is a valid end; chat by default, saved on request / 불분명한 상황 → 제약 기반 로드맵 (repo 없는 기획도). 대화 기본, 요청 시 `docs/plan/roadmap-*.md` |
| `nara-plan` | Split a spec into independently verifiable vertical work units → `docs/plan.md` / 스펙을 독립 검증 가능한 수직 작업 단위로 분할 |
| `nara-rfc` | Write RFC document in Korean Markdown / RFC 문서 작성 |
| `nara-adr` | Architecture Decision Record / 아키텍처 결정 기록 |
| `nara-claim-audit` | Audit numeric claims in a spec against CSV snapshots (script-owned, deterministic) / 기획서 수치 주장을 CSV와 대조 — 스크립트 소유·결정론 |
| `nara-publish-spec` | Publish spec to Confluence wiki / 스펙 → Confluence 게시 |
| `nara-spec-revision` | Revise and version specs with review feedback, append to Confluence / 스펙 리비전 + Confluence 버전 관리 |

### 구현 / Build

코드를 바꾸고, 커밋 메시지를 만들고, 충돌과 장애를 처리한다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-implement` | Gated code implementation (strategy approval → TDD option → verify → stop at staged, never auto-commit) — 구현 단계 / 검증 게이트 구현 (전략 승인·TDD 옵션·자동 커밋 없음) |
| `nara-deliver` | One requirement source (Jira, wiki, URL) → readiness → plan → implement → gap → code-review, stops at staged; `--auto` for scheduled runs / 요구사항 하나를 리뷰된 staged 변경까지 (커밋 없음, 스케줄은 `--auto`) |
| `nara-commit` | Generate conventional commit message with ticket ID / 커밋 메시지 생성 |
| `nara-wt` | Create git worktree for a Jira ticket (`{repo}-{ticket}-{slug}`) — fetches summary, generates slug, asks for git type prefix / Jira 티켓 기반 worktree 생성 |
| `nara-merge-conflict` | Resolve merge/rebase conflicts by reconstructing ours/theirs intent per hunk, human-decided / 머지·리베이스 충돌 의도 기반 해결 |
| `nara-incident` | Structured incident analysis report with red-capable reproduction gate (no code changes) / 재현 게이트 기반 장애 분석 리포트 (코드 수정 없음) |
| `nara-incident-fix` | TDD-based fix from `docs/incident-report.md` / 장애 리포트 기반 TDD 수정 |

### 검증 / Verify

요구사항 대비 진행률, 브라우저 런타임, 테스트 시나리오, 화면 회귀를 확인한다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-gap` | Requirements vs implementation gap analysis → `docs/gap.md` (0-100 score) / 요구사항 vs 구현 갭 분석 |
| `nara-browser-verify` | Judge browser-visible AC against a headless runtime — per-axis verdict from trusted input, network req/res, inspected screenshots / 브라우저 AC 런타임 판정 (축별 증거 기반) |
| `nara-qa-sheet` | Single-file HTML checklist of screens a human must check by hand, for AC automation left `Unverifiable` / 자동 검증이 못 닿은 화면의 수동 QA 체크리스트 (체크·메모 브라우저 저장) |
| `nara-test-discover` | Discover test scenarios for a feature or file / 테스트 시나리오 발굴 |
| `nara-test-verify` | Review and validate test scenarios (one critic, read-only) / 테스트 시나리오 검증 |
| `nara-test-implement` | Implement tests from scenario documents / 시나리오 기반 테스트 구현 |
| `nara-golden-path-discover` | Discover live golden-path E2E scenarios + Playwright-ready export / 라이브 골든패스 E2E 발굴 + Playwright export |
| `nara-ui-diff` | Env-diff visual regression: QA/Prod baseline vs local target computed-style + rect diff (candidates only); figma-diff mode compares a Figma frame and fixes picked rows / 환경 간 UI 회귀 비교 — computed-style·bounding-rect 차이 후보, figma 모드는 시안 대비 차이를 재고 고른 행을 고침 |
| `nara-local-shot` | Screenshots of locally-running web apps (SSO-gated via dummy-cookie bypass) for PR visual comparison / 로컬 앱 스크린샷 캡쳐 |
| `nara-prototype` | Throwaway prototype (2 UI variants or a logic harness) to answer one decision question: hypothesis and criteria first, fake/real boundary, `## Tested` run receipts, `## Confirmed` report, verdict Pass/Fail/Blocked/Unverifiable / 결정 하나를 위한 일회성 프로토타입 + 판정 리포트 |

### 리뷰·PR·릴리즈 / Review, PR & Release

로컬 변경과 원격 PR을 리뷰하고, PR을 열고 대응하고, 릴리즈를 준비해 태그까지 간다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-code-review` | Evidence-based multi-agent review (core 4 + conditional 7, Reviewer→Judge→Fixer→Verifier) / 증거 기반 멀티에이전트 코드 리뷰 |
| `nara-adversarial-review` | Attack an existing review report (refuter / blind hunter / rigor auditor), append-only / 리뷰 리포트 공격 검증 |
| `nara-pr` | Generate PR title and body in Korean / PR 제목 + 본문 생성 |
| `nara-publish-verify` | Verify published GitHub PR assignee, attribution and selected AI commit metadata, read-only / 게시된 PR 담당자·트레일러·선택한 AI 작성 커밋의 메타데이터를 읽기 전용으로 검증 |
| `nara-pr-review` | Remote PR review via gh (code plane + PR plane: description/commits/CI/discussion), approval-gated comments / 원격 PR 리뷰 |
| `nara-pr-respond` | Respond to PR review comments (accept/rebut/hold) / PR 리뷰 코멘트 대응 |
| `nara-release-prep` | One-shot release prep: merged-PR diff → release branch recreate → QA deploy dispatch → Jira Fix Version append / 원샷 릴리즈 준비 (PR 수집 → pre-release 재생성 → QA 배포 → Fix Version) |
| `nara-release-finalize` | Merge PR open + release note draft, then tag + push gated behind explicit confirm (triggers prod deploy). Sister of `release-prep` / 머지 PR + release note 초안, 태그 push는 확인 게이트 (prod 배포 트리거) |

### 디자인 / Design

디자인 시스템 위에서 화면을 만들고, AI가 읽을 디자인 스펙을 유지한다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-design-studio` | Design/prototype product screens on any design system via a pluggable pack: interview → Studio candidates → element-comment refine → implementer handoff (real pack components, anti-drift) / 팩 교체형 디자인 스튜디오 — 인터뷰→후보→코멘트 리파인→핸드오프 |
| `nara-design-pack-builder` | Extract a design-studio DS pack (tokens + standalone component bundle + manifest) from a React design system, guided React-first protocol / React 디자인시스템에서 design-studio 팩 추출(가이드 프로토콜) |
| `nara-design-md` | Adopt, update, or audit a DESIGN.md — AI-readable design spec / AI용 디자인 스펙 생성·갱신·감사 |
| `nara-figma-audit` | Audit a Figma mock against the UI guide, planning doc and itself before handoff; quoted, located findings, read-only on Figma / 시안을 가이드·기획서·자기 자신과 대조해 넘기기 전에 검수 (근거 인용, Figma 읽기만) |

### 글쓰기·설명 / Writing & Explain

남에게 보여줄 글을 만들거나 고친다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-explain` | Shareable explanations for different audiences / 대상별 설명 문서 생성 |
| `nara-eli5-note` | ELI5-or-practitioner note into Obsidian with mandatory HTML/SVG diagrams (never ASCII/mermaid) — tone asked first, vault conventions respected / 쉬운 설명 + HTML/SVG 그림을 Obsidian 노트로 저장 |
| `nara-flow-map` | One system flow as an animated map HTML: facts from code/docs only, layout picked from previews, fixed engine + data block, in-page self-check (overlap, dangling lines, camera framing, unused boxes, playback, jump restore) before showing; split/merge with pair colors; webm save button + mp4 recorder / 시스템 흐름을 애니메이션 지도 HTML로 (자체 검사 통과 후 공개, 영상 export) |
| `nara-presentation` | Presentation notes into ideas, a spoken script, or an offline single-file HTML deck (optional motion) plus an editable PPTX on request; outline and one-slide theme preview confirmed first, delivery gated by overflow, on-screen text contract and hash-ledger checks / 발표 메모를 아이디어·대본·발표 파일(단일 HTML, 요청 시 편집 가능한 PPTX)로 |
| `nara-video` | Create narrated explainers, PR demos from captures, or character animation; trim existing recordings. Exports Korean-captioned MP4 and optional PR GIF / 설명·PR 데모·캐릭터 영상을 만들거나 기존 녹화를 다듬어 한국어 자막 MP4로 출력 (PR용 GIF 선택) |
| `nara-humanizer` | Detect AI writing patterns in Korean text and rewrite as natural prose (KatFishNet 94.88% AUC, 41 patterns) / 한국어 AI 작문 패턴 감지 + 윤문 |
| `naranizer` | Rewrite AI-drafted Korean text into the user's own measured style from a local profile (register auto-detect, fact-preserving) / 실측 프로필 기반 개인 말투 변환 |
| `nara-ko-prose` | Repair Korean prose in shared artifacts — restore dropped particles/endings, complete noun-phrase sentence breaks, replace em-dashes. Applies snflkd/fluent-korean (MIT) by reading the installed rules file; ships no copy / 공유 문서 한국어 명확성 수리 |
| `nara-rewrite` | Meaning-preserving rewrite for a reader without the context (Korean/English): modality, intensity, tense and evidence kept; returns one clean rewrite, `review` mode returns findings / 맥락 모르는 독자용 의미 보존 재작성 (재작성 한 벌만, review는 지적만) |

### 세션·툴킷 / Session & Toolkit

세션의 시작과 끝, 기억의 유지, 그리고 nara-kit 자체를 다듬는다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-now` | Session state assessment + next action / 세션 상황 판단 + 다음 행동 추천 |
| `nara-handoff` | Record where the session stopped into `docs/handoff.md` (merge with the previous one; deleted when nothing is left) — read first by the next `nara-now` / 하다 만 일·열린 질문·검증 상태 인계 |
| `nara-retro` | Session retrospective and skill-incident diagnosis: evidence chain per lesson, smallest prevention routed to its owner (memory write; checks/rules/skills/ADR suggest-only), redacted proposals for nara-kit itself / 세션 회고 + 스킬 장애 진단 → 재발 방지 처분 |
| `nara-grooming` | Audit persistent instructions — memory, CLAUDE.md/rules, skills — for duplicates, conflicts and stale overrides; per-tier approval, backup before touching files outside git / 메모리·규칙·스킬의 중복·충돌·낡은 지침 감사 |
| `nara-skill-forge` | Improve and harden skills via Waza static analysis + EPT subagent execution / Waza+EPT 통합 스킬 개선 |
| `nara-empirical-prompt-tuning` | Iteratively improve prompts via bias-free executor testing — via [@mizchi](https://github.com/mizchi/skills/blob/main/empirical-prompt-tuning/SKILL.md) / 프롬프트 경험적 튜닝 |

### 연동·자동화 / Trackers & Scheduled

Jira·Slack과 주고받거나 주기적으로 돈다. 스케줄 호스트(cron, CronCreate, launchd)는 선택이고 스킬 자체는 호스트 없이도 한 번 실행된다.

| Skill | Description / 설명 |
|-------|---------------------|
| `nara-slack-to-jira` | Turn Slack thread permalinks into Jira tickets (classify Bug/Feature, dedup, draft → approve → create, English content) / 슬랙 스레드 → Jira 티켓 |
| `nara-wip-sweep` | Sweep assigned tickets stuck at an in-progress status, classify each by measured evidence (merged/open PR by word-boundary key match, subtask container, missing AC, days idle), and report cleanup candidates. Never transitions a ticket / In Progress 상태 부채 일괄 분류 → 정리 후보 보고 (전이는 사람) |
| `nara-worklog` | Reduce the hook-collected session-timestamp ledger into per-day Jira worklog entries behind a human confirm gate (idle-split, midnight-split, worktree union, floor-to-minute, watermark idempotency). Needs one-time hook setup / 세션 타임스탬프 → 날짜별 Jira worklog (승인 게이트) |
| `nara-trending-digest` | Crawl GitHub Trending weekly, LLM-filter for AI/LLM + DX tools, post digest to Slack DM + Obsidian / GitHub 트렌딩 주간 크롤 → 필터링 → Slack DM + Obsidian |
| `nara-release-watch` | Two-stage watchlist follow-up: daily **watch** reports what shipped with machine-filtered highlights (no judgment, silent on quiet days) and queues items; weekly **digest** judges the accumulated queue (`이미 있음`/`의존`/`증류 후보`/`무시`, default `의존`, cross-repo patterns allowed). Pairs with `trending-digest` (unknown-repo discovery) / watch=릴리즈 알림+큐 적재, digest=누적 증류 판정 |

## Usage / 사용법

Claude Code에서는 `/nara-<skill>`, Codex에서는 `$nara-<skill>`로 직접 호출합니다. 지원하는 스킬은 "요구사항 정리해줘"처럼 자연어로도 요청할 수 있습니다.

Confluence 문서 게시·개정(`nara-publish-spec`, `nara-spec-revision`), Jira 티켓 생성·작업 시간 기록(`nara-slack-to-jira`, `nara-worklog`), 릴리즈 마무리(`nara-release-finalize`)는 직접 호출해야 합니다.

요구사항 검토부터 구현과 리뷰까지 한 번에 진행하려면 [nara-deliver](nara-deliver/README.md)를 사용하세요. 이 스킬은 변경을 스테이징한 뒤 커밋하지 않고 멈춥니다.

승인 조건, 산출물, 프로젝트별 설정은 각 스킬 문서를 참고하세요. 응답 형식은 [공통 출력 규약](nara-now/references/output-contract.md)에 있습니다.
