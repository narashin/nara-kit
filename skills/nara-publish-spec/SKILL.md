---
name: nara-publish-spec
description: >-
  Publish a local spec/plan markdown file to Confluence wiki via dry-run, confirm, and publish flow.
  USE FOR: "publish", "wiki에 올려", "confluence에 게시", "publish-spec", "스펙 게시".
  DO NOT USE FOR: creating requirements from scratch (use nara-ac-draft), editing existing Confluence pages directly.
disable-model-invocation: true
---

# Publish Spec to Confluence

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

Convert a local markdown spec/plan to the **APP Confluence RfC template** (7 mandatory sections) and publish. Strict dry-run -> confirm -> publish flow.

## Execution Flow

0. **Metric gate**: 마커 있으면 `nara-metric-audit` 먼저 (미확인 수치 → 거부)
1. **Collect info**: spec file path, Jira ticket ID (required -- ask if missing), publish location
2. **Template conversion (dry-run)**: restructure into 7-section template, save as `confluence-draft.md`, show preview
3. **User confirmation**: single question "게시할까?" -- Publish or Cancel
4. **Publish**: convert to Confluence storage format (XHTML), create page via MCP
5. **Post-publish**: output page URL on success, or draft path on failure

## Critical Rules

- **Always dry-run first** -- never publish without preview
- **Never overwrite** existing pages without explicit confirmation
- **7-section compliance required** -- block publish if template not followed
- **No code-level references in Confluence** (file names, type names, function names) -- those belong in local spec.md only
- **Storage format required**: `content_format: "storage"` (XHTML), not markdown
- **Language**: dry-run preview in Korean OK; Confluence body in English unless user specifies Korean. **When the body is Korean**, run a `nara-ko-prose` post-pass in its default mode on it before the Step 2 preview (remove AI writing patterns, then repair; skip if the skill is not installed). English bodies are out of scope
- **Multilingual tabs**: source is a `nara-rfc` RFC (`docs/rfc/*-rfc.md`) or the user asks for 한국어/English/日本語 tabs → follow [multilingual-tabs.md](references/multilingual-tabs.md) instead of the language default above. Re-read the page after publishing; if the tab macro is unavailable, stop instead of publishing plain body
- **[UNVERIFIED] markers**: warn if present before publishing

## Safety

- Title collision -> ask update or create new
- MCP unavailable -> REST API fallback -> XHTML local export
- Network error -> keep `confluence-draft.md` locally

## References

- [7-section body template and mapping guide](references/template.md)
- [Storage format conversion rules and MCP API](references/storage-format.md)
- [Step-by-step procedure, config, error handling](references/procedure.md)
- [Korean / English / Japanese tab publishing](references/multilingual-tabs.md)
