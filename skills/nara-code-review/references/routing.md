# Phase 3: Routing — Core + Conditional Reviewers

Not every change needs every lens. 4 core reviewers always run; conditional
reviewers run only when their trigger matches the manifest + diff content — or,
for spec-fidelity, when a written requirement exists.

## Core (always run)

| Agent | Responsibility |
|---|---|
| [behavior-state](agents/behavior-state.md) | 비즈니스 로직, 상태 전이, 경계값, 순서 의존성, 이전 동작과의 차이 |
| [contracts-compatibility](agents/contracts-compatibility.md) | 타입, nullability, API·DTO·serialization 계약, 하위 호환성 |
| [resilience-data-integrity](agents/resilience-data-integrity.md) | 예외, retry, timeout, transaction, idempotency, race, 데이터 정합성 |
| [tests-regression](agents/tests-regression.md) | 변경 동작의 테스트 충분성, 잘못된 assertion, 누락된 회귀 테스트, flaky |

## Conditional (trigger-matched)

| Agent | Run when the diff touches |
|---|---|
| [security-privacy](agents/security-privacy.md) | 인증·인가, 외부 입력, 파일·네트워크·SQL, secret, 개인정보, dependency manifest |
| [performance-resources](agents/performance-resources.md) | 반복문 내 I/O, DB query, 대량 처리, hot path(startup/request/render), React render, 메모리·connection 관리 |
| [architecture-reuse](agents/architecture-reuse.md) | 새 모듈·추상화·dependency 추가, 여러 레이어 동시 변경, 공통 코드 중복 |
| [frontend-ux-a11y](agents/frontend-ux-a11y.md) | `*.tsx` `*.jsx` `*.css` `*.scss`, `components/`, `pages/`, styles |
| [database-migration](agents/database-migration.md) | schema, entity, repository, migration, query |
| [operations-config](agents/operations-config.md) | config, logging, metrics, Dockerfile/Helm/CI, feature flag, env, rollback, deployment docs, 신규 failure path(새 catch/error branch, 새 외부 호출) |

## Conditional (spec-matched)

| Agent | Run when |
|---|---|
| [spec-fidelity](agents/spec-fidelity.md) | context map(2b)이 **문서로 된 요구사항**을 찾았을 때: `docs/requirements.md`, `docs/plan.md`의 해당 작업 단위, spec/PRD 파일, 연결된 티켓의 AC |

Commit messages, test names, and the user's request wording alone do NOT trigger it —
they say what was done, not what was asked. When it does not run, the report header
records `fidelity: skipped (no written requirement)`; never silently omit it.

Routing decisions go in the report header: which conditional agents ran and which
triggers fired. When in doubt on a trigger, run the agent — false-positive routing
costs tokens; false-negative routing costs coverage.

## Launch rules

- Before dispatching, ask once: **"판단 역할(리뷰어·Judge·Fixer)에 쓸 모델을 고르세요."**
  Build the options from the runtime, never from a fixed list:
  1. `현재 세션 모델 유지 (권장)` — omit the model argument; subagents inherit the
     session model. Name the session model in the label when it is known.
  2. Up to two model names the subagent tool itself declares it accepts (an enum or
     list in its model parameter, e.g. Claude Code's Agent `model`). Offer none when
     the tool declares no list; do not guess names from memory.
  3. `모델 직접 지정` — the user types a name their runtime accepts.

  Use the runtime's own question tool if it has one, otherwise ask in chat. Save the
  answer as `$JUDGMENT_MODEL` (`session` for option 1); do not ask again in re-review
  rounds. `--model=<name>` sets it and skips the question.
- `$VERIFIER_MODEL`: `--verifier-model=<name>` if given; otherwise the cheapest name
  the subagent tool declares that is not a small/fast tier (Claude Code: `sonnet`);
  otherwise `session`. Do not ask for it separately.
- Dispatch all selected reviewers concurrently as parallel subagents (one batch),
  each with the model argument set to `$JUDGMENT_MODEL` (omitted when `session`).
- **Reviewer agent type** (Claude Code): when the Agent tool lists
  `code-reviewer-lite`, launch every reviewer with it, in re-review rounds too. It
  carries only Bash and file reading, so each reviewer starts with less than half the
  tokens. When it is not listed, or a spawn answers that the type is not found, use
  `general-purpose` and go on; never stop, install the file, or ask. The Judge, Fixer
  and Verifier keep `general-purpose`. Codex has no such type: skip this rule.
- **Wait for every return in the same turn.** Launch reviewers, the Judge, the Fixer
  and the Verifier as blocking calls that still run side by side (Claude Code: all
  Agent calls in one message with `run_in_background: false`; Codex: `spawn_agent`
  for each, then `wait`). Never launch them in the background and end the turn to
  wait for a notification: when this skill itself runs as a subagent, ending the turn
  hands control back to its caller, the reviewers' results land in the caller's
  session, and adjudication, fixing and verification never run.
  If the runtime rejects the name (Codex's `spawn_agent` fails with "Unknown model"
  and lists the names it accepts), do not substitute a different model: re-dispatch
  with the model argument omitted, record `session fallback (<rejected name>)` in the
  report header, and show the accepted list in the receipt so the user can rerun with
  `--model=`. The same rule applies to `$VERIFIER_MODEL`.
- Reviewers, the Judge and the Verifier start without the orchestrating thread's
  conversation: when the subagent tool can hand the caller's history to the child,
  turn that off (Codex: `spawn_agent` with `fork_turns="none"`; Claude Code: any
  agent type except `fork`) and pass only the inputs each role's phase lists
  (reviewer prompt below, Judge blindness rules in [adjudication](adjudication.md),
  Verifier round snapshot in [verification](verification.md)).
  An inherited thread multiplies every spawn's input tokens and carries the
  reviewers' `confidence` and `suggested_fix` to the Judge, which breaks the
  blindness rules in [adjudication](adjudication.md).
- **Partial refusal** (a usage guard, concurrency cap, or quota refuses some spawns
  in the batch): do not drop or replace those reviewers. Tell the user right away —
  before waiting on the started ones — which perspectives were refused and why, and
  that they will be re-dispatched when slots free. Re-dispatch only the refused ones,
  within the limit the refusal stated. Every time the dispatch state changes (refusal,
  re-dispatch, last return) print the one status block below, so the user never has
  to infer it from scrolled-past refusal messages:

  ```
  리뷰어 현황: 완료 {n} / 대기 {n} / 거절 {n}
  - 완료: <리뷰어>, …            (accepted return)
  - 대기: <리뷰어>, …            (started, not yet returned)
  - 거절: <리뷰어>, … (<사유>)   (refused, not yet re-dispatched)
  - 거절 → 재실행: <리뷰어> (완료|대기|거절), …
  ```

  Each selected reviewer is in exactly one of 완료/대기/거절; the 거절 → 재실행 line
  is history, not a fourth state. If the user asks to run reviewers that already
  ran, answer with this block instead of dispatching again. A reviewer still
  refused after one re-dispatch is `unverifiable` (as below), never zero findings.
- No subagent tool at all (the runtime cannot dispatch subagents): stop before Flow 4
  with `→ ESCALATE:` naming that; the main session does not play the reviewers.
- Each reviewer prompt = [reviewer-contract](reviewer-contract.md)
  + its own `agents/<name>.md` + relevant [stack-specific](stack-specific.md) section
  + project override block (if loaded) + manifest + diff + context map (code context
  and the **requested** bundle only — the claimed bundle is withheld, see
  [context-map](context-map.md) 2b).
- **A launched reviewer is not a result.** Accept a return only when it shows the
  bound target was read: findings that cite manifest paths and symbols, or the
  `coverage:` list the contract requires. A bare "no issues", an empty completion, or
  an answer about something else is not a clean pass. Launch one fresh substitute;
  if that also fails, record that reviewer as `unverifiable` in the report and never
  count it as zero findings. The main session does not fill the seat itself.
- Do NOT inject other agents' checklists or any shared cross-cutting checklist —
  orthogonality is the point. The only shared text is the reviewer contract.
- `--focus=<agent>` runs exactly that reviewer (legacy aliases in [scope](scope.md)).
