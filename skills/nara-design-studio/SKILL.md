---
name: nara-design-studio
description: >-
  Design and prototype product screens on ANY design system via a pluggable pack: brief → Studio candidates → element-comment refine loop → implementer handoff (HTML + layout contract, or Figma when the pack supports it). Renders with the pack's REAL components (anti-drift), not hand-drawn chrome.
  USE FOR: "design a screen", "UI mockup", "wireframe this list", "prototype the flow", "design studio", "studio candidates".
  DO NOT USE FOR: 전용 팩이 따로 있는 디자인시스템 화면 (그 팩 스킬을 쓸 것 — design-studio는 팩-agnostic 엔진), backend/API work, writing specs (use nara-planning), publishing to Confluence (use nara-publish-spec), non-visual tasks.
---

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

This skill is a **pack-agnostic design-studio engine** — it ships no design system of its own. Every product-specific detail (tokens, real components, navigation data, brand rules) comes from a **pack**, resolved via the bootstrap gate below before anything is built. Read `references/pack-contract.md` once at the start of a session to know what a pack provides and how it's consumed; pull in the resolved pack's own docs (its manifest, its `pack.md` if it ships one) as needed.

Default output is **Studio Mode**: a locally-served page with 2–5 candidate directions the user compares, comments on, and exports — a planning/prototyping aid, not a one-shot static file (unless the user explicitly asks for production code).

---

## 1. How this skill runs

`design a <screen>` → load this skill → **resolve the pack (bootstrap gate, §2)** → **fill the brief (§4)** → **BUILD to baseline (§3) at the chosen fidelity (§6)** → **ITERATE by voice (§7)**. Never build before the pack is resolved.

**Build, don't wait for a go.** A local candidate request whose target screen and pack are both known gets candidates built and shown in the same turn — no scope or spec approval first. State the scope you assumed alongside the result. Ask before building only when the target screen can't be identified. Confirmation before anything leaves the machine (a Figma write, publishing) stays.

For **design / options / explore** requests, default to **Studio Mode** (§3): brief → 2–5 candidates (usually 3) → pick → free refine. A plain "just one screen" request still resolves the pack and fills the brief — it just builds a single candidate.

## 2. Bootstrap gate — resolve the pack before building

**Which design system a project builds on is the project's own decision, and it is made once, explicitly.** Inheriting one from another project — because the user happens to have a default set, or a pack sits in a shared directory — is how a new product silently acquires an unrelated company's design language. So exactly one source can settle this without asking:

```
.claude/overrides/nara-design-studio.md  →  pack: <name> | packPath: <path>
  ├─ present → use it. State the pack name + tier in one line and continue; never ask again here.
  └─ absent  → this project has made no decision yet. ASK (below). Never infer one.
```

Two sources supply the **recommended default the question is seeded with** — never a winner on their own:

| Source | Role |
|---|---|
| `references/settings.local.md` → `defaultPackPath` (`packPath` still read as an alias) | the user's usual pack |
| `~/.claude/design-packs/*/` (any dir with a `_ds_manifest.json`) | packs a team or an internal distribution dropped in |

Offer whichever of those exist as the pre-selected option, then these:

```
(a) Build a pack from a design system you already have → [nara-design-pack-builder](../nara-design-pack-builder/SKILL.md) (sibling-installed; if absent, tell the user to install it rather than improvising a pack).
    Source may be a component codebase, an installed npm package (one shipping a UMD/dist build often
    needs no per-component adaptation), a Storybook, or a published CSS/token bundle.
(b) Convert a DESIGN.md → python3 assets/runtime/designmd_to_pack.py --design <DESIGN.md> --out <packDir>
    Mechanical; T2 with a `components:` block, T1 without. Not a fallback — a DESIGN.md's frontmatter
    carries a wider token surface than the starter pack ships.
(c) Point at an existing pack → ask for the path.
(d) Start a new design system → the bundled starter pack (T1, token-only), then §2.1's greenfield path.
```

Record the answer in `.claude/overrides/nara-design-studio.md` (`pack:` for a `~/.claude/design-packs/` entry, since that name is portable across machines; `packPath:` for anything else) so the project is asked exactly once. Always name the tier you are building against (`references/pack-contract.md` §1) — a starter-pack design is visibly T1, never presented as the real product. Never change a recorded pack the user did not ask you to change.

### 2.1 Greenfield check — does the resolved pack carry any IA?

A pack says which components and tokens exist, not what a screen in this product looks like — that is `startingPoints`, which is optional, so even a T3 pack can leave every structural decision open. **Derive this, never ask it:** `startingPoints` non-empty → brownfield, adopt its real IA per §5. Empty or absent → greenfield; say so and follow [references/greenfield.md](references/greenfield.md) (which IA the candidates carry, which is decided outright, and the write-back that converges the project to brownfield).

## 3. Studio Mode — the default for "design / explore / show me options"

1. **Brief.** Take the design source from a planning doc — a local `.md` (auto-use `docs/requirements.md` if present), an external Jira/Confluence/Figma link (localize via MCP first, like nara-ac-draft does), or text pasted in chat. Parse it to pre-fill the Readiness Rubric; fill the gaps per §4, every filled gap stated as an assumption.
2. **Build.** Copy `assets/runtime/studio-template.html` — it already wires `/_studio/studio.css` + `/_studio/studio.js` (the engine chrome) and `/_pack/tokens/tokens.css` + `/_pack/_ds_bundle.js` (plus `/_pack/data.js` for a T3 pack); never hand-wire these paths yourself. Declare **2–5 layout-direction candidates** (default 3 — go up to 5 only when the directions stay genuinely distinct) as `<section class="studio-candidate" data-id="…"><div id="mnt-…"></div></section>` mounts, and a `window.STUDIO_CONFIG` object (`title`, `brief`, a `pack` block copied from the resolved pack's manifest `pack.*` fields plus its `namespace`, `candidates[]` each with an `interactions` list, and `fidelity`). **Render with the pack's REAL components, not hand-drawn chrome:** for a token-only pack (`namespace` is `""`, the bundled starter pack's case), author the candidate body straight from the pack's tokens — nothing to mount. For a T2+ pack, wrap the body in a `<Shell>` built from the pack's actual components read off `window[<namespace>]` (fed the pack's data via `window.STUDIO_PACK_DATA` for a T3 pack) — never hand-build a shell from tokens when the pack already has one. Add `data-studio-label="…"` to every commentable element. **Default `fidelity: "styled"`** (where the page opens; the toolbar flips to a wireframe view of the same markup) and don't ask; build `wireframe` only when the user explicitly requested a structure-only pass — never both in one build; to switch, regenerate. **Do NOT reinvent the studio chrome** — `assets/runtime/studio.js` + `studio.css` own the candidate switcher, fidelity badge, comment mode, Interaction mode, and Export menu.
3. **Serve.** `python3 assets/runtime/serve.py --pack <packPath> --out <outDir>` (add `--runtime <dir>` only when invoking from outside `assets/runtime/`; `--port` to override the default 8917). This resolves three mounts under one HTTP origin: `/_studio/*` → the engine chrome, `/_pack/*` → the resolved pack, `/*` → the generated output (candidate HTML, `out/`, `handoff/`). `file://` is not supported — a screen must be opened through this server for the mounts (and the studio's comment/interaction/spec/capture POSTs) to resolve.
4. **Refine (free, not fixed) — auto-loop.** The user `Select`s a candidate, hovers+clicks elements to attach comments (each captures a precise selector via `data-studio-label`), and hits **Send to Agent** (or **Copy**, which puts the queued comments on the clipboard without sending, for any agent or when nothing is watching). `Select` is saved to `<name>.selection.json` beside the HTML, so whoever reopens the file lands on the same direction. To make this hands-free: **right after emitting the studio, launch `assets/runtime/watch-comments.sh <outDir>` in the BACKGROUND** (your runtime's background-command option). It blocks until the next Send, then exits and wakes you with the new comment line(s) `{candidateLabel, selector, hint, note}` — **you apply them to the exact targeted fragment(s), re-emit the HTML, and re-launch the watcher**, all without the user typing "apply my comments." It resumes from `<outDir>/comments.jsonl.cursor`, so a Send made while you apply reaches the next launch; skip printed lines you already applied by hand. Repeat until they're happy. Save scratch work to `<outDir>/out/<name>.html`; a **finalized handoff → `<outDir>/handoff/<id>-<slug>-<YYYY-MM-DD>.html`**. To reopen a handed-off design later, run **`assets/runtime/open-design.sh <id-or-fragment> <outDir> [packDir] [port]`**.

**Pre-emit checklist (Studio Mode) — verify before you write the file:**
- [ ] The template's `/_studio/*` and `/_pack/*` references are untouched — no hand-wired absolute paths.
- [ ] Every candidate that reuses pack chrome mounts it from `window[<namespace>]` — nothing pre-existing is hand-drawn from tokens.
- [ ] Every actionable element has a `data-studio-label` and, where behavior matters, an `interactions` entry.
- [ ] **Every region an implementer must reproduce carries a `data-studio-label`**, and the template still loads `/_studio/layout-contract.js` — the exported Layout contract is built from those labels, so an unlabeled region drops out silently and the check can't run without the script (`references/pack-contract.md` §6).
- [ ] Only genuinely-new UI is token-built; the output is served through `serve.py` (relative paths resolve).
- [ ] `fidelity` is set once, matches what was asked, and is never toggled live.
- [ ] **Use peak data, then check both ends.** For repeating regions, mock a realistic peak (crowded periods, long labels, many rows) plus zero and one item. Distinguish no data from no matching results or no related records. A one-row table keeps the same columns and actions as the many-row table; hide pagination when there is only one page, unless the reference defines a different pattern.
- [ ] **The screen holds only product UI.** Explanatory marks (source, new/changed) go in the candidate's `note` (`STUDIO_CONFIG.candidates[].note`, the strip above the screen), never drawn inside it — a dashed outline reads as real UI. No labels or shortcuts the request didn't ask for. A pack component's behavior and position (e.g. sidebar collapse) is read from the pack before drawing it.
- [ ] **Shown relations have a basis.** A link or automatic judgement between records names the data and rule it rests on; a rule made up for lack of one is listed first under Assumptions.
- [ ] **Run the adherence gate — this one is not self-graded:** `python3 assets/runtime/check_adherence.py <file.html> --pack <packPath>`. Exit `1` lists every hardcoded hex/px with its line; replace each with a pack token and re-run until it exits `0`. Never serve output that has not passed. (`references/pack-contract.md` §3.5 — a pack may tighten the rules via `adherenceConfig`.)

### Behavior spec (interactions) & export

Seed each candidate's `interactions: [{ target, action }]` (target = a `data-studio-label`); users edit them in Interaction mode. The implementer handoff is the HTML source + its Layout contract; PDF/PNG are for stakeholders; Figma only when the pack ships `figma-export.json`, and confirm the destination file before writing. Full mechanics: [references/studio-export.md](references/studio-export.md).

Before final handoff, exercise the chosen candidate in the browser with the states above. Try the controls the brief includes: apply and clear filters, sort, page or move through time, open a record and return. Open long option lists and reach the last option. A screenshot or count label does not verify behavior. When iterating on a web prototype, apply feedback there before syncing the approved version to Figma.

## 4. Brief — decide every rubric item, ask only what can't be assumed

Pre-fill the **Readiness Rubric** below from the brief, the reference screen and the pack. With the target known (§1), give every still-open item a sensible default and list it under **Assumptions** with the candidates — the comment loop (§3.4) corrects it. Only when the target screen can't be identified, ask in small batches (2–4) until it can.

### Readiness Rubric (the exit condition = the user's 3 criteria, made checkable)

**A. No confusion (clarity)** — for every region that will exist (header, nav, page title, and each content block), the *content* and its *purpose* are specified. No unapproved "TBD" placeholders. Real labels and representative data are known.

**B. No dead-ends (flow completeness)** — every actionable element indicates what it will do before it is used. Define what opens, where it goes, or what changes; for a drill-down, define what stays selected or filtered on return. Decide the screen's entry and exit paths and whether empty, loading, and error states are shown or out of scope.

**C. Clear usage (usability)** — the **primary user** and their **primary task** are named; the **one main action** of the screen is identified; the **success state** ("done looks like…") is described.

Every A/B/C item is answered, stated as an assumption, or (target unknown) asked. Greenfield: status values, default sort and row click are always decided and stated (`references/greenfield.md` §2.2).

### Brief coverage (the axes every brief resolves)

- **Screen type** — list / detail / form / dashboard / modal / flow (multi-step).
- **Fidelity** — never asked; §6 owns it.
- **Core data & states** — what one row, card or chart mark represents; which fields and statuses it shows; and which pack components already represent them. Verify record relationships and multiplicity against the spec or implementation. Mark unverified assumptions rather than presenting them as current behavior.
- **Table and chart controls, when present** — for list and detail tables, decide what can be searched or filtered separately, when filters apply, sortable columns and the default order, and whether paging is needed. For time charts, define the grouping unit and what counts represent, align the date basis of paired views, and check gaps and bursts. State why a control is omitted when users might expect it; don't add controls by default.
- **Primary actions & flow** — the main CTA; what each interactive element leads to; entry and back paths.
- **Empty / loading / error** — shown or skipped for this pass.
- **Refine mechanism** — Studio Mode captures element comments (hover-preview + click) and sends them to the agent; there is no live tweaks panel. Fidelity is picked per pass, not toggled.
- **Copy language & terms** — taken from the reference screen (Figma text, existing code labels, `startingPoints`), never from the language the user chats in: an English reference keeps English labels and its own terms. Name the language and its source with the candidates; with no reference, assume the user's language and say so.
- **Audience & task** — who uses it, what they came to do, what success looks like.
- **Scope** — one screen or a small flow; keep each build to 1–2 screens.

## 5. Baseline constraints — always apply, every build (no need to be told)

- **FROZEN vs DESIGNED — the rule that stops chrome drift.** Anything that already exists as a real component in the resolved pack (an app shell, a table, a status label, an empty state, a pagination control — whatever the pack ships) is **reused verbatim, never invented or restyled**. You design **only genuinely-new UI** — the content this screen actually adds. The mechanism is **component reuse, not token recreation**: mount the pack's real components (`window[<namespace>]`) plus its `KIT` helpers (`pack.kitHelpersPath`, when the pack has one) and feed them the pack's own data. Token-only recreation is the trap — grabbing the pack's CSS variables and hand-drawing a header/table/pill that already exists as a component is precisely what lets a prototype drift from the real product; if a component exists in the pack, use it. When unsure whether an element already exists, assume it does and check the pack (its manifest `components` list, its bundle, its own docs) before authoring. Re-drawing a nav item, a column, a status pill, or an empty state that the pack already provides is a **bug**, not a design choice.
- **Tokens only — no hardcoded brand values.** Use the pack's own CSS custom properties (declared in the files listed under the manifest's `globalCssPaths`) for every color/spacing/radius/type value; never hardcode a hex or px that the pack already tokenizes. For a **portable single file** (saved outside this tree, shared standalone, or opened without `serve.py`), inline the pack's token `:root` block so relative `@import`s don't break.
- **Everything else — layout, spot color budget, card treatment, type scale, icon set, logo usage, status enums — is the resolved pack's own decision, not this engine's.** Read it from the pack's manifest and any docs it ships (its own `pack.md` / component docs); this engine imposes no brand-specific numbers of its own. `references/pack-contract.md` documents exactly which manifest fields carry this information.
- **Starting points = real IA by default.** If the pack declares `startingPoints` (example screens/templates) and the request matches one, read its real structure and adopt its navigation, columns, labels, and statuses. For controls and formatting, compare with the closest shipped screen or pack example: reuse its filter, sort and pagination patterns, headings, and date formats. Deviate only where the user explicitly overrides, and name the reference with the candidates.
- **Editing an existing screen = a diff, not a redesign.** Candidates keep the shipped labels, columns/fields, and their order; renaming or re-ordering what wasn't asked about is a bug. List each added or changed element (by its `data-studio-label`) in the candidate `note` — unchanged ones aren't listed — or the user reads the candidate as a new page. State both with the candidates.

## 6. Fidelity modes

- **Wireframe** — grayscale, no color/shadow; layout skeleton + information hierarchy only (gray bars for text/data, silhouette pills for status). Keep the real region layout and spacing. For fast structure agreement.
- **Styled** — full pack styling: real tokens, real components, real status colors, the pack's own surface/border/radius treatment. For look-and-feel and clickable prototypes.

**Default: styled — and don't ask.** With a token pack styled is essentially free, and the layout-direction candidates already cover structural comparison, so wireframe is **explicit opt-in only** ("wireframe" / "low-fi" / "just structure"). `STUDIO_CONFIG.fidelity` sets where the page opens. The toolbar's Styled/Wireframe switch is a stylesheet over the same markup, so a reviewer can flip it without you; regenerate only when the layout itself should change for a structure-only pass.

## 7. Iteration

- **By voice** — apply only what's asked; leave all other layout/spacing/color/content untouched. ("add a Severity column, P1 in red" → change just that.)
- **No live tweaks** — Studio Mode has no tweaks panel. Any change (density, accent, columns, copy, "make it styled now") goes through element comments → Send to Agent → regenerate.

## 8. Reference index

- `references/getting-started.md` — human-facing quick start.
- `references/greenfield.md` — a pack with no `startingPoints` (§2.1).
- `references/pack-contract.md` — tiers T0–T3, files per tier, manifest fields, serve topology, layout contract (§6).
- `references/studio-export.md` — interactions legend and every export path.
- `references/figma-change-marking.md` — a Figma export that updates an existing screen.
- `references/settings.local.md.example` — template for `defaultPackPath` (§2).
- `assets/runtime/` — the engine: studio chrome, `serve.py`, `studio-template.html`, `designmd_to_pack.py`, `check_adherence.py`, `layout-contract.js` + `check-layout.py`, and the watch/reopen helpers.
- `assets/starter-pack/` — the bundled neutral T1 pack (bootstrap option (d)).
