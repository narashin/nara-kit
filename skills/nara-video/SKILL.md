---
name: nara-video
description: >-
  Make a Korean MP4 (and a PR-ready GIF) from screenshots, a screen recording, or a narrated explainer (whose scenes can be drawn or a real app recorded in a browser with pointer, clicks and zooms) whose speech is synthesized first and whose scenes are timed to the measured audio, with captions and a synthetic-voice notice burned in, a pre-encode layout check, a contact sheet and a sentence timing table in the receipt.
  USE FOR: "영상 만들어", "설명 영상", "소개 영상", "내레이션 영상", "모션 영상", "데모 영상", "화면 데모 영상", "PR 데모 영상", "PR 증거 영상", "캡처 이어 붙여 영상으로", "녹화에 자막 넣어", "녹화 침묵 잘라", "캐릭터 애니메이션", "졸라맨 영상", "GIF로 만들어", "영상 대본", "대본만 써줘", "nara-video".
  DO NOT USE FOR: 흐름 지도 페이지 녹화 (→ nara-flow-map), 영상 없이 설명 문서·페이지만 (→ nara-explain), 스크린샷 찍기 (→ nara-local-shot), PR 본문에 이미지 첨부 (→ nara-pr), 영상 없이 음성·음악·효과음만 (→ nara-audio).
---

# Video

> 보고는 사용자가 요청을 쓴 언어로 쓴다. 출력 형식은 [nara-kit 출력 계약](../nara-now/references/output-contract.md)을 따른다. 이 본문이 다르게 정한 곳은 본문이 우선한다. 파일이 없으면(단독 설치) 계약 참조만 건너뛴다.

화면 재료(캡처, 녹화, 렌더)에 자막과 음성을 붙여 영상 한 편을 만든다. 조립은 [assets/assemble.py](assets/assemble.py) 하나가 하고, 입력 형식은 [manifest](references/manifest.md)에 있다. 필요한 것은 ffmpeg/ffprobe, Python 3.9 이상, Pillow, 한글 글꼴이다. 목소리는 옆에 설치된 [nara-audio](../nara-audio/SKILL.md) 스킬이 만들고(기본 Supertonic 3, 로컬 신경망 한국어 음성), 이 스킬은 그 길이에 장면을 맞춘다. nara-audio가 없으면 음성이 있는 모드(`explainer`, `character`)는 준비 점검에서 설치를 안내하고 멈추며, `evidence`와 `edit`은 그대로 된다. 음성 모델은 처음 한 번 설치가 필요하다(Python 3.10 이상이나 uv. macOS 기본 `/usr/bin/python3`은 3.9라 uv가 없으면 설치가 거절된다). 무엇이 있고 없는지는 모드 절차 전에 [준비 점검](#준비-점검-모든-모드의-첫-단계)이 한 번에 확인하고, 에이전트가 설치할 것과 사람이 설치할 것을 나눠 안내한다.

가로(16:9)와 세로(9:16, 쇼츠·릴스) 모두 된다. 조립기는 입력 크기를 그대로 쓰고, 자막 크기는 화면의 짧은 변을 기준으로 잡는다. 세로 화면에서는 앱 버튼이 덮는 아래쪽을 피해 자막을 조금 위에 둔다. explainer를 세로로 렌더할 때의 크기 값은 [explainer](references/explainer.md) 3단계에 있다.

## 모드

| 모드 | 사람에게 부르는 이름 | 입력 | 결과 |
|---|---|---|---|
| `evidence` | 화면 그대로 영상 | 캡처 PNG 여러 장, 또는 녹화 파일 하나를 꾸밈 없이 이어 붙일 때 | 자막 붙은 MP4. PR이 대상이면 GIF도 |
| `explainer` | 설명 영상 | 주제, 또는 한국어 대본 파일 | 그림이 말에 맞춰 나오는 설명·소개 MP4 |
| `edit` | 녹화 다듬기 | 이미 찍은 녹화 하나 | 긴 침묵과 지정 구간을 뺀 새 MP4 (원본은 그대로) |
| `character` | 캐릭터 애니메이션 | 이야기, 또는 한국어 대본 파일 | 캐릭터 애니메이션 MP4 |

영상 대본과 화면 글자에서 모드를 말할 때는 "사람에게 부르는 이름"만 쓴다. 영어 모드 이름이나 이 문서의 설명을 줄인 말("캡처 잇기")은 보는 사람이 알아듣지 못한다(2026-12-12 두 에이전트가 같은 줄임말을 썼다).

캡처나 녹화를 주면서 "PR 영상", "데모 영상", "설명 영상"을 원하면 `explainer`다. 그 화면을 장면 재료로 쓰고 확대, 강조 표시, 내레이션, 배경음악을 얹는다([화면 장면](references/recording-scene.md)). `evidence`는 꾸밈 없는 결과를 원할 때만 쓴다. 신호는 "그대로 이어 붙여", "순서대로 이어서", "장마다 2.5초씩"처럼 장마다 시간을 정해 주는 말(explainer는 장면 길이를 음성이 정해서 이걸 지킬 수 없다), "증거용", 리뷰 근거로 쓸 전·후 비교다. 애매하면 evidence로 좁히지 말고 explainer로 간다.

캐릭터가 주인공인 이야기 영상("졸라맨 영상", "캐릭터 애니메이션")은 `character`다. 그리는 엔진이 설치돼 있지 않으면 준비 점검에서 설치할지 묻되, explainer의 막대 인물로도 만들 수 있다는 것을 한 줄로 덧붙여 사용자가 고르게 한다. 설명 영상 안에 인물이 잠깐 나오는 정도면 explainer의 막대 인물을 쓴다.

장면을 그리는 엔진(렌더러)은 내용에 맞춰 고른다. 설명 영상은 Explainroo(기본, 추가 설치 없음), HyperFrames, motionmaxxing, claude-animation-skills 3D 만화(`zach-d-films`, 세로만), 캐릭터 영상은 Stickman, claude-animation-skills `stick-figure`다. 고르는 기준, 엔진마다 넘기는 것과 건너뛰는 단계, 한글 글꼴 처리, 목록에 올리지 않는 스타일은 [렌더러](references/renderers.md)에 있다. 외부 엔진은 그 엔진의 절차를 따르되 음성·시간표·고지·음량·검사는 이 스킬이 맡는다. 고른 엔진은 [제작 계획](references/plan.md)에서 미리보기와 함께 확인받는다.

## 준비 점검 (모든 모드의 첫 단계)

1. `python3 <skill>/assets/preflight.py <모드>`를 돌린다. 녹화 장면이 있는 explainer면 `--recording`을 붙인다. 기본이 아닌 렌더러를 쓰면 `--renderer hyperframes|motionmaxxing|cartoon-3d|stick-figure`를 붙인다. 렌더러가 제작 계획에서 바뀌면 그때 다시 돌린다. 종료 코드 0이면 바로 모드 절차로 간다.
2. 없는 것이 있으면 표를 그대로 보여 주고 두 묶음으로 나눠 말한다.
   - **에이전트가 설치할 것**(`설치하는 쪽: 에이전트`): nara-audio 스킬, Supertonic 3, Pillow, Explainroo chrome과 Playwright ffmpeg, Stickman과 그 의존 패키지(`npm ci`), 고른 외부 렌더러(HyperFrames, motionmaxxing, claude-animation-skills, 받는 곳과 크기는 [렌더러](references/renderers.md)). 받는 양과 받는 곳을 함께 적는다. Supertonic은 huggingface.co의 모델(파일마다 해시 검증), github.com의 helper.py(해시 검증), PyPI 패키지 12개(버전 고정, 휠만)를 받고, uv가 Python 3.12를 받을 수 있다. Stickman은 github.com 저장소와 npm 패키지(sharp, @napi-rs/canvas)를 받는다. 그리고 "제가 설치할까요?"라고 한 번 묻는다.
   - **사람이 설치할 것**(`설치하는 쪽: 사람`): ffmpeg, Node.js, uv, 한글 글꼴. 시스템 패키지 관리자나 글꼴 라이선스가 걸려서 에이전트가 돌리지 않는다. 명령만 주고 "설치하고 알려 주세요"라고 한다.
3. 답을 기다리며 멈춘다. `video: none (준비 대기)`, `status: waiting`, `human_action: read`. 침묵이나 다른 주제의 답은 허락이 아니다.
4. 설치하라는 답을 받으면 에이전트 항목의 명령을 표 순서대로 돌린다. 하나가 실패하면 멈추고 출력 끝부분을 보여 준다. Pillow 설치가 `externally-managed-environment`로 막히면 그 항목을 사람 쪽으로 넘긴다.
5. 에이전트 설치가 끝나고 사람이 "설치했어요"라고 하면 preflight를 다시 돌린다. 모두 준비됐으면 원래 요청으로 돌아가고, 아직 없는 것이 있으면 2로 돌아간다.
6. 설치를 거절하면 `status: blocked`로 멈춘다. character에서 Stickman을 거절했으면 explainer의 막대 인물로 만들 수 있다고 덧붙인다.

## 공통 규칙

- **화면 자막과 음성은 같은 문장이다.** 숫자·단위·식별자만 화면에 원래 표기(`3.2GB`, `v2.4.0`)로 두고, 읽는 형태(`삼 점 이 기가바이트`)는 음성을 만들 때만 쓴다. 자막에 제목이나 요약을 따로 쓰지 않는다.
- **음성이 장면보다 길면 장면을 다시 짠다.** 오디오를 자르거나 영상을 늘려서 맞추지 않는다. 조립기도 이 경우 실패한다.
- **합성 음성에는 고지가 항상 들어간다.** manifest의 `narration.synthetic`이 기본 `true`이고 끌 수 없다. 사람이 녹음한 음성만 `false`.
- **결과는 저장소 밖에 둔다.** 기본 위치는 `~/Movies/nara-video/<YYMMDD>-<slug>/`. 사용자가 경로를 주면 그쪽. 같은 이름의 결과(mp4, srt, sheet, gif, receipt 중 하나라도)가 있으면 새 이름을 쓴다(스크립트는 덮어쓰지 않는다).
- **디코딩 성공은 확인이 아니다.** 조립기가 `ready`를 내도 sheet 이미지를 직접 열어 보고, 음성이 있으면 사람이 들어야 한다. 영수증에 그 일을 남긴다.

## evidence: 캡처·녹화를 영상으로

1. 재료를 모은다. 캡처가 아직 없으면 `nara-local-shot`(로컬 앱 스크린샷)이나 `nara-browser-verify`의 캡처를 쓴다. 이 스킬은 화면을 직접 찍지 않는다.
2. 장마다 보일 시간과 자막 원문을 정한다. 자막이 무엇을 보라는지 한 문장으로 말하게 쓴다. 대상이 PR이면 `"gif": true`(영상 업로드가 안 될 때 대신 붙일 파일).
3. manifest를 쓰고 조립한다. 녹화 파일은 `"mode": "video"`, 원래 소리를 살리려면 `"keep_audio": true`.
4. 종료 코드가 1이면 메시지를 읽고 원인대로 고친다(자막·시간, 입력 파일, 경로). 3이면 준비 안 된 것을 사용자에게 알리고 멈춘다.
5. `<이름>.sheet.jpg`를 열어 자막이 화면을 가리지 않는지, 읽히는지 본다. 문제가 있으면 자막을 줄이거나 시간을 바꿔 다시 조립한다.
6. PR에 붙일 때는 `nara-pr`에 MP4 경로를 넘기고 GIF 경로를 대신 쓸 파일로 함께 적는다. MP4는 PR 본문에서 재생기로 보이고 GIF보다 선명하다. nara-pr이 영상을 올리지 못하면(브라우저 도구나 로그인이 없을 때) GIF를 이미지로 붙인다. 이 스킬은 PR에 직접 올리지 않는다.

## explainer: 대본으로 설명·소개 영상

절차 전문은 [explainer](references/explainer.md)에 있다. 시작 전에 읽는다. 순서는 바꾸지 않는다.

1. 내용 지도(왜, 무엇, 어떻게, 안 보이는 규칙, 헷갈리는 경우, 그래서, 맺음)를 재료에서 먼저 채우고, 그걸로 대본 JSON을 쓰고 멈춘다. 줄마다 화면 원문(`caption`)과 낭독 원고(`spoken`), 필요하면 연출 지시(`direction`)를 두고, 그 줄의 각도(`angle`)와 근거(`source`)를 단다. 사실 대조와 길이 어림은 [explainer](references/explainer.md) 1단계의 "대본 쓰기"를 따른다. 장면은 주제 하나, 줄은 그 안의 박자 하나라서 한 장면에 보통 2~6줄을 둔다. 목표 길이(`target_seconds`)를 적고, 화면 테마와 배경음악(`look`)도 내용에 맞춰 골라 함께 적는다. 결과 폴더에 `script.json`으로 저장하고 `python3 <skill>/assets/narrate.py --check script.json`이 `대본 모양 ok`를 낼 때까지 고친 뒤, [제작 계획](references/plan.md)대로 제작 계획, 대본 표, 이 대본에 맞게 고른 스타일 추천과 미리보기(`assets/catalog.py`), 질문을 보여 주고 멈춘다. 승인을 받아야 2단계로 간다. 답이 없으면 음성을 만들지 않는다. 사용자가 대본 파일을 줬으면 대본 표만 빼고 같은 확인을 받는다. "묻지 말고", "바로 만들어"라고 했거나 스케줄 실행이면 추천대로 진행하고 영수증에 남긴다. `대본만`으로 불렸으면 계획과 표를 보여 주고 끝낸다.
2. `assets/narrate.py`로 줄마다 음성을 먼저 만든다(기본 Supertonic 3, 화자 `F2`). 장면 길이는 실측 음성 길이에서 나온다. 여러 화자, 줄마다 다른 말 속도는 [explainer](references/explainer.md) 1단계의 `voices`와 `speed`로 적는다. 출력의 `listen_for`는 말이 빠졌거나 다르게 읽힌 것 같은 줄이다. 읽는 말(`spoken`)을 고치거나 `take`를 바꿔 다시 만들고, 그래도 남으면 영수증에 사람이 들을 줄로 적는다.
3. 렌더러가 Explainroo가 아니면 이 단계 대신 [렌더러](references/renderers.md)의 그 엔진 절을 따라 화면을 렌더하고 4단계로 간다. Explainroo면 `0.6.2`로 화면만 내레이션 없이 렌더한다. 테마·배경음악·자막 자리 설정은 [explainer](references/explainer.md) 3단계, 장면 연출은 [direction](references/direction.md)을 따른다. 상자와 글자만 띄운 장면은 실패로 본다. 모든 장면에 `assets/motion.js`의 움직임(배경 입자, 흐르는 점, 퍼지는 고리)을 깐다. `python3 <skill>/assets/scene_check.py .`이 `장면 검사 ok`를 내고(`explainroo check`를 대신한다), `sheet`를 직접 본 뒤 렌더한다.
4. narrate.py가 만든 manifest에 렌더 경로를 넣어 `assets/assemble.py`로 조립한다. 렌더의 음악과 효과음은 음성 밑에 깔리고 음성이 나오는 동안 낮아진다. 최종 음량은 -16 LUFS.
5. 영수증에 문장 표를 붙이고 `human_action: listen`을 남긴다. 사용자가 문장 번호로 고칠 곳을 말하면 그 줄만 고쳐 2단계부터 다시 한다. 문장은 맞는데 읽은 느낌이 어색하면 그 줄에 `"take": 2`를 넣어 다르게 읽힌다. Supertonic은 같은 문장을 늘 같은 소리·길이로 만들어서, 고치지 않은 줄의 시각은 그대로다. 고친 줄이 든 장면과 그 뒤 장면의 시작만 밀리므로 `scenes.js`는 그 장면들의 `at`만 다시 본다.


장면에 그린 그림 대신 실제 앱 화면을 넣으려면(PR에서 바뀐 화면을 보여 주는 영상 등) [화면 장면](references/recording-scene.md)을 따른다(예전 이름 "녹화 장면"). 앱을 띄울 수 있으면 Explainroo `record`로 녹화하고 클릭과 확대를 대사 시각에 묶고, 캡처만 있으면 캡처마다 볼 곳으로 확대하고 강조 표시를 얹는다. 앱을 띄울 수 없거나 캡처에 가릴 값이 많으면 캡처를 보고 화면을 `s.ui`로 다시 그려 한 판 위에 두고 카메라가 화면 사이를 옮겨 다니게 한다. 화면 움직임 검사는 끈다(`"motion_check": false`). 앱 녹화는 동작 사이에 멈춰 있어서 그 기준에 맞지 않는다. `evidence`는 캡처나 녹화를 꾸밈없이 이어 붙인다. 리뷰 근거용 전·후 비교면 evidence, 동작을 보여 주는 영상이면 녹화 장면이다.
## edit: 녹화 다듬기

[assets/cut.py](assets/cut.py)가 소리 크기로 침묵을 찾아 줄이고(기본: 1초 이상인 침묵을 0.3초만 남김), `--cut 시작-끝`으로 준 구간을 뺀다. 말 단위로 자르지는 않는다. 한국어 음성 인식이 없어서다.

```bash
python3 <skill>/assets/cut.py <녹화> <out-dir> [--silence 1.0] [--keep 0.3] [--threshold -35] [--cut 12.5-15.0 ...]
```

1. 처음에는 기본값으로 돌리고 영수증의 `removed`(잘린 구간과 이유)를 사용자에게 보여 준다.
2. 말끝이 잘렸으면 `--keep`을 늘리고, 배경 소음 때문에 침묵을 못 찾으면 `--threshold`를 올린다(예: -30). 원본은 바뀌지 않으니 새 `--name`으로 다시 돌려도 된다. 소리 없는 화면 녹화는 침묵 찾기를 건너뛰고 `--cut` 구간만 자른다. 영상이 없는 파일(음성 녹음만)은 거절한다.
3. 다듬은 영상에 자막을 넣으려면 그 MP4를 evidence 모드의 `"mode": "video"`로 조립한다.

## character: 캐릭터 애니메이션

Stickman 절차 전문은 [character](references/character.md)에, `stick-figure` 절차는 [렌더러](references/renderers.md)에 있다. 시작 전에 고른 쪽을 읽는다. 아래 3~5는 Stickman 기준이고, `stick-figure`는 렌더러 문서의 그 절을 따른 뒤 4처럼 조립한다.

1. 고른 엔진의 설치본과 의존 패키지는 준비 점검이 확인하고, 없으면 거기서 설치할지 묻는다.
2. explainer 1단계처럼 대본을 쓰고 제작 계획과 질문으로 승인을 받은 뒤, 그 대본으로 `narrate.py`를 돌려 한국어 음성과 자막 시간표를 만든다.
3. Stickman 프로젝트에 그 음성과 자막을 넣고, 한글 글꼴 대체와 환경음을 더해 Stickman 절차대로 렌더한다.
4. 렌더 결과를 `"narration": {"embedded": true, ...}`와 narrate.py의 `captions`, `"captions_burned": true`를 담은 manifest로 조립한다. 고지가 붙고, 자막은 다시 그리지 않은 채 SRT와 문장 표만 만들어진다.
5. Stickman 시각 승인을 거치지 않은 프리뷰면 영수증에 그렇게 적는다.

## 시그니처 마무리 (요청할 때만)

"시그니처", "사인 넣어"라고 할 때만 조립된 MP4에 `python3 <skill>/assets/outro.py <mp4> <결과 폴더> --style full|sign`을 돌린다. 둘 다 본편의 소리와 화면이 마지막 문장 뒤에서 페이드아웃되고, 검은 화면 1.2초 뒤에 나온다. `full`은 캐릭터가 유리를 깨고 사인이 써지고, `sign`은 오른쪽 아래 작은 사인만이다. 스타일을 말하지 않았으면 묻는다. 캐릭터 이미지와 사인 글자는 `~/.config/nara-video/signature.json`(`sign`, `full`이면 `image`)에서 읽고, 없으면(종료 코드 3) 물어서 만든다. 저장소에는 넣지 않는다. 결과는 새 파일 `<이름>-signature.mp4`이고 영수증 `video:`가 이 파일을 가리킨다.

## Output (receipt)

```
영상 완료 (recorded only).
- 모드: evidence · 12.0초 · 1440×900 · 자막 4 · 고지 없음
- 검사: 영상 길이 ok · GIF 1.3MB ok
- 파일: ~/Movies/nara-video/261212-upload-progress/upload.mp4 (+ .gif, .srt, .sheet.jpg)
- 사람 확인: sheet 이미지 봄
- next: PR에 붙이려면 /nara-pr에 upload.mp4 경로 전달 (영상 업로드가 안 되면 upload.gif)
```

대본 확인에서 멈출 때는 영상 영수증 대신 아래를 낸다. 표는 [explainer](references/explainer.md)의 "대본 확인" 형식이고, 그 위에 [제작 계획](references/plan.md) 블록, 아래에 미리보기 경로와 질문이 붙는다.

```
대본 작성 (recorded only).
- 대상: PM (가정) · 장면 4 · 줄 5 · 예상 약 16초
- 파일: ~/Movies/nara-video/261212-upload-progress/script.json
모양: 테마 studio (사내 공유라 밝고 차분하게) · 음악 upbeat · 음량 0.05
다른 후보: 테마 midnight · clean · paper · editorial · chalk · blueprint · 단색 / 음악 warm · calm · tech · playful · 없음
| # | 장면 | 각도 | 화면 원문 | 낭독 원고 | 그림·연출 | 근거 |
- next: 고칠 줄 번호, 바꿀 테마·음악을 말하거나 "진행"
```

explainer와 character 영수증은 `- 모드:` 줄에 음성(엔진과 화자)을, 그 아래 줄에 렌더러와 고른 모양, 이유 한 줄을 더한다. explainer는 `- 테마:`(Explainroo 테마, 다른 렌더러면 `- 렌더러:` 엔진과 템플릿), character는 `- 스타일:`(엔진과 스타일). 검증하지 않은 렌더러·버전, 단어 시각 추정, 확인 없이 추천대로 진행한 것은 그 줄 끝에 적는다.

음성이 있으면 문장 번호별 `시작 | 끝 | 다음까지 쉼 | 문장` 표를 영수증 아래에 붙인다. 값은 receipt.json의 `captions`에서 옮긴다. 청취 피드백은 이 번호로 받는다.

## Trailing status (필수)

```
video: <mp4 절대 경로> | none (<사유>)
mode: evidence | explainer | edit | character
checks: N (ok a / fail b)
human_action: listen, look | listen | look | read
status: ready | failed | blocked | waiting
```

`status: waiting`은 대본 확인이나 준비 점검에서 답을 기다리며 멈춘 경우다. 대본 확인이면 `video: none (대본 확인 대기)`, 준비 점검이면 `video: none (준비 대기)`이고, 둘 다 `checks: 0`, `human_action: read`. `status: blocked`는 준비물이 없는 채로 끝난 경우에 쓴다. 사용자가 설치를 거절했거나, 준비 점검을 거쳤는데도 스크립트가 종료 코드 3(준비 안 됨)을 낸 경우다. 이때도 만든 영상이 없으니 `video: none (<무엇이 없는지>)`, `human_action: read`. 그 밖의 실패는 `failed`다. 조립기가 `ready`를 내도 sheet를 보지 않았으면 `human_action`에서 `look`을 지우지 않는다.

## Error Handling (if-then)

| 트리거 | 대응 |
|---|---|
| 종료 코드 3 (ffmpeg, Pillow, 글꼴 없음) | 준비 점검을 다시 돌려 표로 보여 주고 그 절차대로 한다 |
| 종료 코드 3 (nara-audio나 Supertonic 3 준비 안 됨) | 준비 점검으로 돌아가 설치할지 묻는다. 거절하면 `status: blocked`. nara-audio가 있으면 `"voice": {"engine": "say"}`로 초안만 만들 수 있다고 덧붙인다 |
| narrate 종료 코드 1, `대본 모양` | 항목마다 대본을 고친다: 한 줄짜리 장면이 많으면 장면을 합치거나 박자를 더하고, 자막과 낭독이 다르면 자막을 읽는 문장 그대로 쓰고, 길이가 어긋나면 각도·줄을 더하거나 줄인다. 대본 표를 이미 보여 줬으면 고친 표를 다시 보여 준다 |
| narrate 종료 코드 1, `실측 음성` | 4.5초 넘는 줄은 쉼표나 마침표 자리에서 나누고, 길이가 목표와 15% 넘게 다르면 원고를 늘리거나 줄여 2단계를 다시 돌린다 |
| scene_check 종료 코드 1 | 항목마다 `scenes.js`를 고친다: 그림 없는 장면엔 그 말의 사물을 그리고, 강조가 쏠렸으면 `s.sfx`·`s.annotate`·`s.number`를 섞고, `overlap: true`는 지나가는 손처럼 겹침이 의도된 요소에만 남긴다. 작은 글자 경고는 글자를 키운다 |
| 종료 코드 1, 자막 두 줄 초과 | 자막을 나누거나 줄여 다시 조립한다 |
| 종료 코드 1, 음성이 영상보다 김 | 장면 시간을 늘려 다시 짠다. 음성을 자르지 않는다 |
| 종료 코드 1, 고지 자리 없음 | 자막 위치가 아니라 자막 길이를 줄인다 |
| 종료 코드 1, 이미지로 읽을 수 없는 프레임·길이 정보 없는 영상 | 그 파일을 다시 캡처하거나 메시지의 `ffmpeg -c copy` 명령으로 다시 싸서 넣는다 |
| 검사 `화면 움직임` 실패 | 멈춘 구간이 긴 장면에 큰 움직임을 더한다: 등장 간격을 2초 안팎으로, 큰 `pulse` 고리, 숫자 세기, 막대. `s.camera([])`를 뺄 수 있으면 뺀다. 배경 입자만 늘려서는 안 넘는다. 일부러 차분한 영상이면 `motion_check: false`와 이유 |
| GIF가 10MB 초과 | GIF를 빼고 MP4만 nara-pr에 넘긴다. 영상 업로드가 안 되는 환경이면 길이를 줄여 GIF를 다시 만든다 |
