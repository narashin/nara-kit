<p align="center">
  <img src="assets/nara-kit.gif" width="160" height="160" alt="">
</p>

<h1 align="center">nara-kit</h1>

<p align="center">
  <strong>무엇을 만들지 정하는 순간부터, 만든 것을 동료에게 설명할 때까지.</strong><br>
  Claude Code와 Codex에서 쓰는 shinnara의 개인 스킬 모음
</p>

<p align="center">
  <a href="skills/README.md"><img alt="46 skills" src="https://img.shields.io/badge/skills-46-29E89A?style=flat-square&amp;labelColor=202523"></a>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude-Code-29E89A?style=flat-square&amp;labelColor=202523">
  <img alt="OpenAI Codex" src="https://img.shields.io/badge/OpenAI-Codex-29E89A?style=flat-square&amp;labelColor=202523">
</p>

<p align="center">
  <strong>한국어</strong> &nbsp;·&nbsp; <a href="README.en.md">English</a> &nbsp;·&nbsp; <a href="README.ja.md">日本語</a><br>
  <a href="#작업별-스킬">작업별 스킬</a> &nbsp;·&nbsp; <a href="#빠른-시작">빠른 시작</a> &nbsp;·&nbsp; <a href="CHANGELOG.md">변경 이력</a>
</p>

## 작업별 스킬

어디서 이어갈지 막막할 땐 [`nara-now`](skills/nara-now/README.md)가 현재 브랜치와 변경 사항, 문서를 보고 다음 작업을 추천한다.

| 작업 | 사용 가이드 (`nara-` 생략) |
| :--- | :--- |
| 🧭 **준비·기획** | [planning](skills/nara-planning/README.md) · [ac-draft](skills/nara-ac-draft/README.md) · [grill](skills/nara-grill/README.md) · [research](skills/nara-research/README.md) · [plan](skills/nara-plan/README.md) · [rfc](skills/nara-rfc/README.md) · [adr](skills/nara-adr/README.md) · [metric-audit](skills/nara-metric-audit/README.md) · [publish-spec](skills/nara-publish-spec/README.md) |
| 🎨 **디자인** | [design-studio](skills/nara-design-studio/README.md) · [design-pack-builder](skills/nara-design-pack-builder/README.md) · [design-md](skills/nara-design-md/README.md) · [figma-audit](skills/nara-figma-audit/README.md) |
| 🛠️ **구현** | [implement](skills/nara-implement/README.md) · [incident](skills/nara-incident/README.md) |
| 🧪 **검증** | [gap](skills/nara-gap/README.md) · [browser-verify](skills/nara-browser-verify/README.md) · [qa-sheet](skills/nara-qa-sheet/README.md) · [test-discover](skills/nara-test-discover/README.md) · [test-verify](skills/nara-test-verify/README.md) · [test-implement](skills/nara-test-implement/README.md) · [golden-path-discover](skills/nara-golden-path-discover/README.md) · [ui-diff](skills/nara-ui-diff/README.md) · [local-shot](skills/nara-local-shot/README.md) |
| 🚀 **리뷰·PR·릴리즈** | [code-review](skills/nara-code-review/README.md) · [adversarial-review](skills/nara-adversarial-review/README.md) · [pr](skills/nara-pr/README.md) · [pr-review](skills/nara-pr-review/README.md) · [pr-respond](skills/nara-pr-respond/README.md) · [release-prep](skills/nara-release-prep/README.md) · [release-finalize](skills/nara-release-finalize/README.md) |
| 💡 **기술 이해·설명** | [explain](skills/nara-explain/README.md) · [video](skills/nara-video/README.md) · [flow-map](skills/nara-flow-map/README.md) · [eli5-note](skills/nara-eli5-note/README.md) |
| ✍️ **문서·발표** | [presentation](skills/nara-presentation/README.md) · [naranizer](skills/naranizer/README.md) · [ko-prose](skills/nara-ko-prose/README.md) |
| 🧰 **세션·툴킷** | [now](skills/nara-now/README.md) · [handoff](skills/nara-handoff/README.md) · [retro](skills/nara-retro/README.md) · [gardener](skills/nara-gardener/README.md) · [skill-forge](skills/nara-skill-forge/README.md) |
| ⚡ **연동·자동화** | [slack-to-jira](skills/nara-slack-to-jira/README.md) · [worklog](skills/nara-worklog/README.md) · [release-watch](skills/nara-release-watch/README.md) |

[전체 스킬 설명과 호출 예시](skills/README.md) · [공통 출력 규약](skills/nara-now/references/output-contract.md)

## 빠른 시작

Claude Code와 Codex의 모든 프로젝트에서 쓸 수 있도록 설치한다.

```bash
npx skills add narashin/nara-kit --global --agent claude-code --agent codex --skill '*'
```

일부만 설치하려면 `--skill '*'` 대신 `--skill nara-explain --skill nara-video`처럼 이름을 지정한다.

| 환경 | 첫 호출 예시 |
| :--- | :--- |
| Claude Code | `/nara-explain 이 브랜치에서 뭐가 바뀌었는지 설명해줘` |
| Codex | `$nara-explain 이 브랜치에서 뭐가 바뀌었는지 설명해줘` |

<details>
<summary>업데이트와 설치 확인</summary>

위 설치 명령에 `-y`를 붙여 다시 실행한다. 이전 버전에서 사라진 스킬은 자동으로 지워지지 않으므로 [변경 이력](CHANGELOG.md)을 확인해 직접 정리한다.

Claude Code에 전체를 설치했다면 첫 명령의 결과는 45다. 접두사가 없는 `naranizer`는 두 번째 명령으로 확인한다.

```bash
ls ~/.claude/skills | grep -c '^nara-'
ls ~/.claude/skills/naranizer/SKILL.md
```

</details>
