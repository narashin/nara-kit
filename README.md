# nara-kit

> **Note:** Personal skill collection by shinnara. Workflows and conventions reflect personal preferences — use as reference or fork to adapt.
>
> 개인 워크플로우 스킬 모음. 개인 취향이 반영되어 있으므로 참고용 또는 포크해서 커스터마이즈.

Personal workflow toolkit in the [Agent Skills](https://github.com/vercel-labs/skills) format — **60 skills** for structured software development and documentation work. Skills are invoked directly; `nara-now` reads the session state and names the next command. Works with Claude Code and Codex.

Agent Skills 포맷 워크플로우 툴킷 — 개발·문서화 작업을 위한 **60개 스킬**. 스킬을 직접 호출하고, 다음에 뭘 할지는 `nara-now`가 알려준다. Claude Code + Codex 지원.

## Install / 설치

```bash
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*'
```

- `--global`: 모든 프로젝트에서 사용. 특정 스킬만: `--skill nara-gap --skill nara-code-review`
- 호출: `/nara-<skill>` (예: `/nara-ac-draft PROJ-1234`), Codex는 `$nara-<skill>`, 또는 자연어 트리거
- **Update**: 위 `add` 명령에 `-y`를 붙여 다시 실행한다. `npx skills update`는 `--global` 설치를 갱신하지 않는다("No project skills to update"). **제거된 스킬은 어느 명령으로도 지워지지 않아** 직접 삭제해야 한다
- 검증: `ls ~/.claude/skills | grep -c '^nara-'` → 59 (+ `naranizer` = 60)

### v0.29.0 업그레이드 (breaking)

Multica에 묶인 스킬 5개(`jira-triage`, `jira-drain`, `review-reminder`, `review-queue`, `pr-activity-reminder`)가 제거됐다. 티켓 하나를 끝까지 진행하는 일은 새 스킬 `nara-deliver`가 맡는다. 설치 명령은 삭제를 반영하지 않으므로 먼저 지운다.

```bash
for s in jira-triage jira-drain review-reminder review-queue pr-activity-reminder; do
  rm -rf ~/.agents/skills/nara-$s ~/.claude/skills/nara-$s
done
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*' -y
```

### v0.21.0 업그레이드 (breaking)

워크플로 메타 스킬 4종이 제거됐다. `npx skills update`는 삭제를 반영하지 않으므로 **수동 정리가 필요하다** — 남겨두면 존재하지 않는 흐름을 가리키는 지침이 계속 로드된다.

```bash
rm -rf ~/.claude/skills/nara-workflow-*     # 심링크 설치면 실타겟(~/.agents/skills/...)도 함께
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*'
```

대체: `orchestrator`/`dev-mode`/`doc-mode` → 개별 스킬 직접 호출 + `nara-now`의 다음 행동 추천 · `viz` → 대체 없음 · Implementation Notes Gate → `nara-implement`.

### 플러그인에서 이전 / Migrating from the plugin

v0.16까지는 Claude Code 플러그인으로 배포. 스킬 포맷 전환에 따라 기존 플러그인 제거 후 위 명령으로 재설치:

```
/plugin uninstall nara-kit@nara-kit
/plugin marketplace remove nara-kit
```

- 캐시 정리(선택): `rm -rf ~/.claude/plugins/cache/nara-kit/`
- 호출 이름 변경: `/nara-kit:<skill>` → `/nara-<skill>` — CronCreate 등 자동화에 등록한 프롬프트도 새 이름으로 재등록
- SessionStart hook(memory-audit)은 스킬 포맷에 없어 제거됨 — memory-audit/memory-archive 스킬 자체도 폐기

## What's inside / 구성

| 위치 | 내용 |
|------|------|
| **[skills/README.md](skills/README.md)** | 60개 스킬 카탈로그 + 권장 흐름(mermaid) + Gates + Artifacts + Override 규약 |
| **[CHANGELOG.md](CHANGELOG.md)** | 버전별 변경. 각 git tag = 여기 한 섹션 (breaking은 업그레이드 절차 포함) |
| **[skills/nara-now/references/output-contract.md](skills/nara-now/references/output-contract.md)** | 모든 스킬이 따르는 공통 출력 규약 (영수증 형식, 상태 라벨, 격상 신호) |
| `docs/`, `evals/` | per-project 작업물·평가 (gitignore — 설치 대상 아님) |

스킬 한눈에 보기 + 워크플로우 다이어그램 → **[skills/README.md](skills/README.md)**.

### Skills by intent / 묶음별 스킬

하고 싶은 일로 찾는다. 각 묶음의 설명은 [skills/README.md](skills/README.md#catalog--카탈로그)에 있다.

| 묶음 | 스킬 (`nara-` 생략) |
|------|---------------------|
| 준비·기획 | roadmap · planning · ac-draft · grill · research · ask-repo · plan · rfc · adr · claim-audit · publish-spec · spec-revision |
| 구현 | deliver · implement · commit · wt · merge-conflict · incident · incident-fix |
| 검증 | gap · browser-verify · qa-sheet · test-discover · test-verify · test-implement · golden-path-discover · ui-diff · local-shot · prototype |
| 리뷰·PR·릴리즈 | code-review · adversarial-review · pr · publish-verify · pr-review · pr-respond · release-prep · release-finalize |
| 디자인 | design-studio · design-pack-builder · design-md · figma-audit |
| 글쓰기·설명 | explain · eli5-note · flow-map · video · rewrite · humanizer · `naranizer` · ko-prose |
| 세션·툴킷 | now · handoff · retro · grooming · skill-forge · empirical-prompt-tuning |
| 연동·자동화 | slack-to-jira · wip-sweep · worklog · trending-digest · release-watch |

## My Setup / 내 설정

nara-kit과 함께 쓰는 플러그인:

| Plugin | Source | Purpose |
|--------|--------|---------|
| `engram` | `Gentleman-Programming/engram` | Persistent memory across sessions (worktree 지원 — claude-mem 대체) |
| `claude-hud` | `jarrodwatts/claude-hud` | Token/session HUD overlay |
| `plannotator` | `backnotprop/plannotator` | Plan annotation and analysis |
| `codex` | `openai/codex-plugin-cc` | Codex integration (adversarial review, rescue) |

## Inspired By / 영감

- [empirical-prompt-tuning](https://github.com/mizchi/skills/blob/main/empirical-prompt-tuning/SKILL.md) by @mizchi
- [superpowers](https://github.com/obra/superpowers) by @obra

## Configuration / 설정

`nara-publish-spec` 사용 시 `~/.claude/confluence.local.md` 생성:

```yaml
---
confluence_base_url: https://your-confluence.example.com
default_space_key: YOUR_SPACE
default_parent_page_id: "YOUR_PAGE_ID"
default_parent_page_name: Development
---
```
