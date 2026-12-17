<p align="center">
  <img src="assets/nara-kit.gif" width="160" height="160" alt="">
</p>

<h1 align="center">nara-kit</h1>

<p align="center">
  <strong>From deciding what to build to explaining what changed.</strong><br>
  A personal collection of skills for Claude Code and Codex by shinnara
</p>

<p align="center">
  <a href="skills/README.md"><img alt="46 skills" src="https://img.shields.io/badge/skills-46-29E89A?style=flat-square&amp;labelColor=202523"></a>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude-Code-29E89A?style=flat-square&amp;labelColor=202523">
  <img alt="OpenAI Codex" src="https://img.shields.io/badge/OpenAI-Codex-29E89A?style=flat-square&amp;labelColor=202523">
</p>

<p align="center">
  <a href="README.md">한국어</a> &nbsp;·&nbsp; <strong>English</strong> &nbsp;·&nbsp; <a href="README.ja.md">日本語</a><br>
  <a href="#skills-by-task">Skills by task</a> &nbsp;·&nbsp; <a href="#quick-start">Quick start</a> &nbsp;·&nbsp; <a href="CHANGELOG.md">Changelog</a>
</p>

## Skills by task

Not sure where to pick up? [`nara-now`](skills/nara-now/README.md) checks your branch, changes, and docs to suggest the next step.

| Task | Guides (`nara-` prefix omitted) |
| :--- | :--- |
| 🧭 **Planning** | [planning](skills/nara-planning/README.md) · [ac-draft](skills/nara-ac-draft/README.md) · [grill](skills/nara-grill/README.md) · [research](skills/nara-research/README.md) · [plan](skills/nara-plan/README.md) · [rfc](skills/nara-rfc/README.md) · [adr](skills/nara-adr/README.md) · [metric-audit](skills/nara-metric-audit/README.md) · [publish-spec](skills/nara-publish-spec/README.md) |
| 🎨 **Design** | [design-studio](skills/nara-design-studio/README.md) · [design-pack-builder](skills/nara-design-pack-builder/README.md) · [design-md](skills/nara-design-md/README.md) · [figma-audit](skills/nara-figma-audit/README.md) |
| 🛠️ **Build** | [implement](skills/nara-implement/README.md) · [incident](skills/nara-incident/README.md) |
| 🧪 **Verification** | [gap](skills/nara-gap/README.md) · [browser-verify](skills/nara-browser-verify/README.md) · [qa-sheet](skills/nara-qa-sheet/README.md) · [test-discover](skills/nara-test-discover/README.md) · [test-verify](skills/nara-test-verify/README.md) · [test-implement](skills/nara-test-implement/README.md) · [golden-path-discover](skills/nara-golden-path-discover/README.md) · [ui-diff](skills/nara-ui-diff/README.md) · [local-shot](skills/nara-local-shot/README.md) |
| 🚀 **Review & release** | [code-review](skills/nara-code-review/README.md) · [adversarial-review](skills/nara-adversarial-review/README.md) · [pr](skills/nara-pr/README.md) · [pr-review](skills/nara-pr-review/README.md) · [pr-respond](skills/nara-pr-respond/README.md) · [release-prep](skills/nara-release-prep/README.md) · [release-finalize](skills/nara-release-finalize/README.md) |
| 💡 **Technical explanations** | [explain](skills/nara-explain/README.md) · [video](skills/nara-video/README.md) · [flow-map](skills/nara-flow-map/README.md) · [eli5-note](skills/nara-eli5-note/README.md) |
| ✍️ **Writing & slides** | [presentation](skills/nara-presentation/README.md) · [naranizer](skills/naranizer/README.md) · [ko-prose](skills/nara-ko-prose/README.md) |
| 🧰 **Sessions & tools** | [now](skills/nara-now/README.md) · [handoff](skills/nara-handoff/README.md) · [retro](skills/nara-retro/README.md) · [gardener](skills/nara-gardener/README.md) · [skill-forge](skills/nara-skill-forge/README.md) |
| ⚡ **Automation** | [slack-to-jira](skills/nara-slack-to-jira/README.md) · [worklog](skills/nara-worklog/README.md) · [release-watch](skills/nara-release-watch/README.md) |

[Full catalog and examples](skills/README.md) · [Output conventions](skills/nara-now/references/output-contract.md)

## Quick start

Install the skills globally for Claude Code and Codex.

```bash
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*'
```

To install only selected skills, replace `--skill '*'` with, for example, `--skill nara-explain --skill nara-video`.

| Agent | Try it |
| :--- | :--- |
| Claude Code | `/nara-explain Explain what changed on this branch` |
| Codex | `$nara-explain Explain what changed on this branch` |

<details>
<summary>Update and verify</summary>

Run the install command again with `-y`. Check the [changelog](CHANGELOG.md) and manually remove any retired skills.

After a full Claude Code install, the first command should print 45. The second checks for `naranizer`, which has no prefix.

```bash
ls ~/.claude/skills | grep -c '^nara-'
ls ~/.claude/skills/naranizer/SKILL.md
```

</details>
