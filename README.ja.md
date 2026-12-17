<p align="center">
  <img src="assets/nara-kit.gif" width="160" height="160" alt="">
</p>

<h1 align="center">nara-kit</h1>

<p align="center">
  <strong>何を作るか決めるところから、変更内容を仲間に伝えるところまで。</strong><br>
  shinnara が Claude Code と Codex で使うスキル集
</p>

<p align="center">
  <a href="skills/README.md"><img alt="46 skills" src="https://img.shields.io/badge/skills-46-29E89A?style=flat-square&amp;labelColor=202523"></a>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude-Code-29E89A?style=flat-square&amp;labelColor=202523">
  <img alt="OpenAI Codex" src="https://img.shields.io/badge/OpenAI-Codex-29E89A?style=flat-square&amp;labelColor=202523">
</p>

<p align="center">
  <a href="README.md">한국어</a> &nbsp;·&nbsp; <a href="README.en.md">English</a> &nbsp;·&nbsp; <strong>日本語</strong><br>
  <a href="#目的別スキル">目的別スキル</a> &nbsp;·&nbsp; <a href="#クイックスタート">クイックスタート</a> &nbsp;·&nbsp; <a href="CHANGELOG.md">変更履歴</a>
</p>

## 目的別スキル

どこから再開するか迷ったら、[`nara-now`](skills/nara-now/README.md) がブランチ、変更内容、ドキュメントを確認して次の作業を提案する。

| 目的 | 使い方（`nara-` は省略） |
| :--- | :--- |
| 🧭 **準備・企画** | [planning](skills/nara-planning/README.md) · [ac-draft](skills/nara-ac-draft/README.md) · [grill](skills/nara-grill/README.md) · [research](skills/nara-research/README.md) · [plan](skills/nara-plan/README.md) · [rfc](skills/nara-rfc/README.md) · [adr](skills/nara-adr/README.md) · [metric-audit](skills/nara-metric-audit/README.md) · [publish-spec](skills/nara-publish-spec/README.md) |
| 🎨 **デザイン** | [design-studio](skills/nara-design-studio/README.md) · [design-pack-builder](skills/nara-design-pack-builder/README.md) · [design-md](skills/nara-design-md/README.md) · [figma-audit](skills/nara-figma-audit/README.md) |
| 🛠️ **実装** | [implement](skills/nara-implement/README.md) · [incident](skills/nara-incident/README.md) |
| 🧪 **検証** | [gap](skills/nara-gap/README.md) · [browser-verify](skills/nara-browser-verify/README.md) · [qa-sheet](skills/nara-qa-sheet/README.md) · [test-discover](skills/nara-test-discover/README.md) · [test-verify](skills/nara-test-verify/README.md) · [test-implement](skills/nara-test-implement/README.md) · [golden-path-discover](skills/nara-golden-path-discover/README.md) · [ui-diff](skills/nara-ui-diff/README.md) · [local-shot](skills/nara-local-shot/README.md) |
| 🚀 **レビュー・リリース** | [code-review](skills/nara-code-review/README.md) · [adversarial-review](skills/nara-adversarial-review/README.md) · [pr](skills/nara-pr/README.md) · [pr-review](skills/nara-pr-review/README.md) · [pr-respond](skills/nara-pr-respond/README.md) · [release-prep](skills/nara-release-prep/README.md) · [release-finalize](skills/nara-release-finalize/README.md) |
| 💡 **技術解説** | [explain](skills/nara-explain/README.md) · [video](skills/nara-video/README.md) · [flow-map](skills/nara-flow-map/README.md) · [eli5-note](skills/nara-eli5-note/README.md) |
| ✍️ **文書・発表** | [presentation](skills/nara-presentation/README.md) · [naranizer](skills/naranizer/README.md) · [ko-prose](skills/nara-ko-prose/README.md) |
| 🧰 **セッション・ツール** | [now](skills/nara-now/README.md) · [handoff](skills/nara-handoff/README.md) · [retro](skills/nara-retro/README.md) · [gardener](skills/nara-gardener/README.md) · [skill-forge](skills/nara-skill-forge/README.md) |
| ⚡ **連携・自動化** | [slack-to-jira](skills/nara-slack-to-jira/README.md) · [worklog](skills/nara-worklog/README.md) · [release-watch](skills/nara-release-watch/README.md) |

[全スキルの説明と使用例](skills/README.md) · [共通の出力ルール](skills/nara-now/references/output-contract.md)

## クイックスタート

Claude Code と Codex の全プロジェクトで使えるようにインストールする。

```bash
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*'
```

一部だけインストールする場合は、`--skill '*'` の代わりに `--skill nara-explain --skill nara-video` のように指定する。

| 環境 | 実行例 |
| :--- | :--- |
| Claude Code | `/nara-explain このブランチの変更内容を説明して` |
| Codex | `$nara-explain このブランチの変更内容を説明して` |

<details>
<summary>更新とインストールの確認</summary>

インストールコマンドに `-y` を付けて再実行する。廃止されたスキルは自動で削除されないため、[変更履歴](CHANGELOG.md) を確認して手動で削除する。

Claude Code にすべてインストールすると、最初のコマンドは 45 を返す。接頭辞のない `naranizer` は次のコマンドで確認する。

```bash
ls ~/.claude/skills | grep -c '^nara-'
ls ~/.claude/skills/naranizer/SKILL.md
```

</details>
