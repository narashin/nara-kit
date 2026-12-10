# Test Discover Pipeline

## Stage 0: Context Collection

Automatically scan the project to build execution context. Do NOT ask the user.

| Target | What to extract |
|--------|----------------|
| `package.json`, `pyproject.toml`, `pom.xml` | Language, framework, test tools |
| `__tests__/`, `tests/`, `e2e/`, `cypress/`, `playwright/` | Existing test patterns, naming conventions |
| `openapi.yaml`, `*.graphql`, GraphQL schema files | API endpoints, entities, request/response shapes |
| `README.md`, `docs/` | Domain terms, feature descriptions |
| `.env.example` | Runtime env vars, external dependencies |
| `docs/test-scenarios/*.md` | Existing scenarios (avoid duplication) |
| Prior-release QA plan with results (attached, linked, or under `docs/`) | Per case: expected result, result (Pass / Fail / manual) |

If a scan target does not exist, mark `[NOT FOUND]` -- do not infer contents.

Output (internal): language/framework, test tooling, domain terms, API surface, existing coverage, prior-release baseline.

## Stage 0-B: Prior-Release Baseline

Runs only when a prior-release plan with results exists. Before S2, give every prior case exactly one disposition and show it in the output (an index column or a table):

| Disposition | When | What happens |
|---|---|---|
| `CARRIED` | The new SoT keeps the behavior or restates it | Becomes an S2 candidate with the prior expectation |
| `REPLACED` | The new SoT states a different, concrete expectation for the same behavior | Use the new expectation; cite the prior case |
| `WEAKENED` | A prior **Pass** expectation is dropped or loosened by the new SoT ("no longer required", "not an acceptance criterion", a vaguer sentence) | `NEEDS_DISCUSSION` quoting both sentences. Never adopt the weaker wording as the expected result, never exclude it as `OUT_OF_SCOPE` |
| `REGRESSION` | A prior **Pass** case whose area the new SoT does not touch | Goes to the regression set section, tagged `REGRESSION`. Never excluded as `OUT_OF_SCOPE`: "unchanged" is exactly what a regression set protects |

Silence is not weakening. A case whose area the new SoT touches, but whose behavior no sentence restates, drops or loosens, is `CARRIED` with its prior expectation; a scope line such as "everything else is unchanged" confirms it. `WEAKENED` needs a new sentence you can quote next to the old one. A prior case holding two independent expectations takes one disposition per expectation (split it as `{case}a`, `{case}b`).

Why `WEAKENED` is not a judgment call: a new spec that stops requiring behavior that used to pass is also how a regression gets written into the expected result. Only a human can say which one it is.

A prior Pass is not evidence for the new release. It decides what must be re-run, not what the result will be.

## Stage 1: Domain Decomposition

### Decision Sequence

1. Does the target contain UI components, page routes, or browser-facing code?
2. Does the project include cypress/playwright/selenium or other E2E tools?
3. Did the user explicitly specify E2E, unit, or integration scope?
4. If all unclear -> default to non-E2E, tag E2E candidates separately.

### E2E Decomposition Output

- **Screen tree**: page hierarchy with routes
- **Interaction inventory**: per-screen user actions (click, input, navigate, upload, etc.)
- **User journeys**: end-to-end flows crossing multiple screens
- **Permission x screen matrix**: which roles access which screens/actions
- **UI-observable state machine**: states visible to user (loading, empty, error, success, disabled)

### Non-E2E Decomposition Output

- **Module/package structure**: key files and responsibilities
- **Function/method signatures**: public API surface
- **Input/output domains**: valid/invalid ranges, expected output shapes
- **External dependencies**: DB, APIs, message queues, file system
- **Business rules/invariants**: domain constraints that must hold

If ambiguous between E2E and non-E2E, output BOTH and ask user to select.

## Stage 2: Scenario Candidate Discovery (S2)

Generate candidates broadly — cover Happy/Sad/Edge/Error paths before filtering. There is no count target.

Tag each candidate: **Category** (`Happy`|`Sad`|`Edge`|`Error`), **Scope** (`frontend`|`backend`|`e2e`), **CRUD** (`Create`|`Read`|`Update`|`Delete`|`N/A`).

Internal format:
```
S2-001 [Happy] [backend] [Create] description
S2-002 [Sad]   [backend] [Create] description
```

## Stage 3: Selection (S2 -> S3)

### Selection Sequence

1. Remove DUPLICATE (overlapping verification area)
2. Remove LOWER_LAYER_BETTER (unit test sufficient)
3. Remove OUT_OF_SCOPE (outside change boundary)
4. Apply IMPACT x FEASIBILITY matrix to remaining
5. NEEDS_DISCUSSION items -> the exclusion table, with the question in the reason column (conventions template)

### Exclusion Reason Codes

| Code | Meaning |
|------|---------|
| `LOWER_LAYER_BETTER` | Unit/integration test covers this more efficiently |
| `DUPLICATE` | Another scenario already verifies this behavior |
| `LOW_IMPACT` | Business impact too low |
| `INFEASIBLE` | Cannot prepare environment/data |
| `RARE_PATH` | Occurrence frequency extremely low |
| `OUT_OF_SCOPE` | Outside target feature's change boundary |
| `NEEDS_DISCUSSION` | Cannot determine without human judgment |

Every excluded candidate carries one reason code. There is no target selection ratio: the selected count follows from the codes and the AC mapping.

If business impact cannot be assessed, classify as `NEEDS_DISCUSSION` -- never guess impact.

## Stage 4: Batch Detailing + Consistency Pass

### 4-A: Batch Detailing

Process S3 scenarios in chunks of 5-10. See references/conventions.md for mandatory fields and step conventions.

### 4-B: Consistency Pass

After all chunks, scan for:
- Inconsistent ID numbering
- Mismatched dependency references
- Missing verification markers
- Inconsistent data token prefixes
- Missing wait times on E2E scenarios

Auto-fix obvious issues. Flag ambiguous items with `[REVIEW: ...]`.

### 4-C: Cross-Case Semantic Check

Format checks miss two scenarios that each read fine but disagree. Build an actor x object x state table from every expected result, including `CARRIED` and `REGRESSION` cases from the prior plan, for these relations:

- Listed in a list ⇔ can open its detail
- Access revoked ⇔ access retained, after the same ending event
- Resulting state after the same event

A cell with two different answers is a contradiction. Report it as `NEEDS_DISCUSSION` naming both sources (AC IDs or prior case numbers), and hold the pass/fail expectation of every scenario that depends on that cell until it is resolved.

If entry path or URL cannot be confirmed from code, mark with `[UNVERIFIED: requires manual confirmation]`.

## Stage 5: Run-Before-QA Handoff

A written scenario that nobody runs catches nothing. End the output with a list of what a human must run before release QA:

- Scenarios marked manual, or ones automation cannot judge (mail, external-service notification, sandbox limits)
- Every `REGRESSION` case

This list is the hand-off itself; put its count in the receipt. Only manual items whose expected result comes from an AC can also go to `nara-qa-sheet`: its rows need an AC or diff source, so `REGRESSION` cases stay on this list and are not sent there. If `nara-qa-sheet` is not installed, skip that pointer.

With no prior plan and nothing manual, omit this section and the 4-C table; one receipt line saying so is enough.
