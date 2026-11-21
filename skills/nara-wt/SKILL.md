---
name: nara-wt
description: >-
  Create a git worktree for a Jira ticket. Fetches the ticket summary, generates a kebab-case slug,
  asks the user for a git type prefix (never auto-mapped from Jira issue type), and invokes the shell
  `wt` helper to create the worktree at `../{repo}-{ticket}-{slug}`.
  USE FOR: "wt", "/nara-wt TICKET-ID", "worktree 만들어", "워크트리 생성", "create worktree from ticket".
  DO NOT USE FOR: switching worktrees (use `cd`), removing worktrees (use `git worktree remove`),
  creating branches without a ticket (use plain `wt <branch>` in shell), or PR creation (use `/nara-pr`).
---

# wt — Worktree from Jira Ticket

> 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 이 줄은 건너뛴다.

Bridges Jira ticket → branch name → shell `wt` helper, producing a worktree with the canonical
`{repo}-{ticket}-{slug}` directory layout.

## Arguments

`<ticket-id> [type-prefix]`

- `<ticket-id>` (required): Jira key, e.g. `PROJ-346`.
- `[type-prefix]` (optional): git branch type. Allowed: `feature`, `fix`, `hotfix`, `chore`, `release`, `test`, or `none`. If omitted, the skill asks the user (step 5). **Never auto-derive from Jira issue type.**

## Steps

1. **Parse args** into `TICKET` and optional `TYPE`.
2. **Verify git repo**: run `git rev-parse --show-toplevel`. If it fails, abort and ask the user to `cd` into the repo first.
3. **Fetch ticket** via `mcp__jira__jira_get_issue` with `issue_key=<TICKET>`, `fields=summary,status,issuetype`.
4. **Generate slug** from the summary:
   - lowercase kebab-case
   - 2–4 words max
   - drop articles (a/an/the), filler (just/really/basically), prepositions when removable without losing meaning
   - preserve technical terms (API names, acronyms) verbatim
   - example: `"Add CSV Export to Report List"` → `add-csv-export`
   - if summary is empty / TBD / single ambiguous word → present 2–3 slug candidates and ask the user to pick, **do not guess**.
5. **Resolve type prefix**:
   - If `TYPE` provided as 2nd arg → use it as-is.
   - If omitted → ask with options: `feature`, `fix`, `hotfix`, `chore`, `release`, `test`, `none (no prefix)`, and stop until answered. Use the runtime's option-question tool if it has one and it fits seven options; otherwise ask in chat.
6. **Compose branch name**:
   - With prefix: `<TYPE>/<TICKET>-<slug>` (e.g. `feature/PROJ-346-add-csv-export`)
   - With `none`: `<TICKET>-<slug>` (e.g. `PROJ-346-add-csv-export`)
7. **Show plan** as a single line: `branch: <branch>  →  dir: ../<repo>-<TICKET>-<slug>`. Wait for explicit confirm (`ok`/`yes`/`go`). If the user proposes a different slug, regenerate and re-confirm.
8. **Execute via Bash**:
   ```bash
   wt <branch>
   ```
   The shell `wt` helper (defined in `~/.zshrc`) creates the worktree, strips the type prefix when forming the directory name, and `cd`s into it. **Do not call `git worktree add` directly** — always go through `wt`.
9. **Report** the resulting worktree path (`pwd`) and current branch (`git branch --show-current`).

## Constraints

- **No Jira-issue-type → git-prefix mapping.** Issue type (Story/Bug/Task/Sub-task) is not a reliable signal for branch type in this team. Always defer prefix choice to the user.
- **If the branch already exists**, `wt` reuses it. State this in the report.
- **Auto mode**: even in auto mode, the slug confirm and prefix selection steps are mandatory — naming is a decision the user must own. Skip confirm only if the user explicitly opts out for this session.
- **Never call the `EnterWorktree` native tool** — places worktree under `.claude/worktrees/`, which violates the `{repo}-{ticket}-{slug}` sibling convention.

## Examples

User: `/nara-wt PROJ-346 feature`
- Summary: "Add CSV Export to Report List"
- Slug: `add-csv-export`
- Plan: `branch: feature/PROJ-346-add-csv-export  →  dir: ../web-ui-PROJ-346-add-csv-export`
- Confirm → `wt feature/PROJ-346-add-csv-export` → ready at `../web-ui-PROJ-346-add-csv-export`

User: `/nara-wt PROJ-432 fix`
- Summary: "Pin Node version to prevent CI build failure"
- Slug: `pin-node-version`
- Plan: `branch: fix/PROJ-432-pin-node-version  →  dir: ../web-ui-PROJ-432-pin-node-version`

User: `/nara-wt PROJ-346`
- Summary: "Add CSV Export to Report List"
- Skill asks: pick prefix (feature/fix/hotfix/chore/release/test/none).
- User picks `feature` → continues as above.

User: `/nara-wt PROJ-999 feature`
- Summary: "TBD"
- Skill asks user for a manual slug — does not guess.
