# 조립 manifest

`assets/assemble.py`가 읽는 JSON 한 장이다. 상대 경로는 manifest 파일이 있는 폴더 기준이다.

```bash
python3 <skill>/assets/assemble.py <manifest.json> <out-dir> [--name <이름>]
python3 <skill>/assets/assemble.py --self-test
```

종료 코드: 0 성공, 1 검사 실패(입력·시간·배치·읽을 수 없는 파일), 2 인자 오류, 3 준비 안 됨(ffmpeg, Pillow, 한글 글꼴). 실패 메시지는 stderr에 `❌`로 시작한다. 만들 결과(mp4, srt, sheet, gif, receipt) 중 하나라도 같은 이름이 이미 있으면 아무것도 쓰지 않고 실패한다. 시작할 때 한 번, 다 만든 뒤 옮길 때 한 번 더 확인하므로 같은 이름으로 동시에 돌린 작업끼리도 서로 덮어쓰지 않는다. 작업은 `<out-dir>` 안의 숨은 임시 폴더에서 하고 끝나면 지우므로, 중간에 실패해도 반쯤 쓴 파일이 남지 않는다. ffmpeg 호출마다 시간 제한이 있고(기본 5분, GIF처럼 길이에 비례하는 작업은 그보다 길게), 넘으면 실패로 끝낸다.

## 필드

| 필드 | 필수 | 뜻 |
|---|---|---|
| `mode` | 예 | `frames`(이미지 여러 장을 순서대로) 또는 `video`(영상 파일 하나) |
| `frames` | frames일 때 | `[{"path": "a.png", "seconds": 2.5}]`. 장마다 보일 시간. 프레임 단위로 올림. 이미지로 열리지 않는 파일은 인코딩 전에 실패 |
| `size` | 아니요 | frames의 출력 크기 `[가로, 세로]`. 없으면 첫 장 크기. 다른 크기의 장은 비율을 지켜 흰 여백으로 맞춤 |
| `video` | video일 때 | 렌더나 녹화 파일(mp4, webm, mov). 길이·크기·fps를 유지. 길이 정보가 없는 녹화(일부 webm)는 실패하고 `ffmpeg -c copy`로 다시 싸는 명령을 알려 준다 |
| `keep_audio` | 아니요 | video의 원래 소리를 살림. `narration`이 있으면 원래 소리(음악·효과음)를 음성 밑에 깔고, 음성이 나오는 동안 자동으로 낮춘다(덕킹) |
| `narration` | 아니요 | `{"wav": "n.wav", "synthetic": true, "engine": "supertonic", "voice": "F2"}`. 영상 시작에 맞춰 이미 시간이 짜인 WAV 하나. 영상보다 길면 실패. video 모드에서 영상 안에 이미 음성이 들어 있으면 `wav` 대신 `"embedded": true`(원래 소리를 그대로 쓰고 고지만 붙임) |
| `captions` | 아니요 | `[{"start": 0.3, "end": 4.6, "text": "화면에 보일 원문"}]`. 시간순, 겹침 없음, 영상 길이 안. 한 자막은 두 줄까지 |
| `motion_check` | 아니요 | `true`면 화면이 얼마나 움직이는지 재서 검사에 넣는다. video 모드는 자막 입히기 전 원본을 잰다. 움직이는 구간(0.25초 단위, 160×90 회색조 평균 차이 0.5 초과) 50% 이상, 가장 긴 정지 3초 이하. 설명 영상용(narrate가 켬). 캡처 슬라이드에는 켜지 않는다 |
| `captions_burned` | 아니요 | `true`면 자막이 이미 영상에 그려져 있다는 뜻. 다시 그리지 않고 SRT, 문장 표, 장면 모음만 만든다(외부 도구가 자막까지 그린 렌더용) |
| `fps` | 아니요 | frames의 fps. 기본 30. video는 원본 값을 씀 |
| `gif` | 아니요 | `true`면 같은 내용의 GIF(10fps, 긴 변 960 이하)를 함께 만듦 |
| `font` | 아니요 | 한글 글꼴 경로. 없으면 `NARA_VIDEO_FONT` 환경 변수, Pretendard, Apple SD Gothic Neo, Noto Sans CJK 순으로 찾음. 한글을 그리지 못하는 글꼴은 준비 안 됨(3)으로 거절 |
| `crf` | 아니요 | H.264 품질. 기본 20 |
| `name` | 아니요 | 결과 파일 이름(기본 `video`). `--name`이 우선. `/`, `\`, 맨 앞 `.`은 거절(결과가 `<out-dir>` 밖으로 나가지 않게) |

음성이 있는 결과는 약 -16 LUFS(온라인 영상의 흔한 기준, 한 번에 맞추는 방식이라 ±1 정도 오차)로 음량을 맞춘다. 영상 안에 이미 든 음성(`embedded`)도 같다.

`synthetic`은 기본 `true`다. 사람이 녹음한 음성만 `false`로 둔다. `true`면 "이 음성은 AI로 합성되었습니다." 고지가 영상 전 구간에 들어가고 끌 수 없다. 고지 자리는 오른쪽 위, 왼쪽 위, 오른쪽 아래, 왼쪽 아래 중 자막과 겹치지 않는 첫 자리다.

자막 글자 크기는 화면의 짧은 변을 기준으로 잡아서 가로·세로 영상에서 같은 비율로 보인다. 세로 영상(높이가 가로보다 큼)에서는 자막 아래 끝을 화면 높이의 80% 지점에 두어, 쇼츠·릴스 앱의 아래쪽 버튼과 설명 글을 피한다. 가로 영상은 92% 지점이다.

`captions[].text`에는 화면에 보일 원문을 쓴다. `3.2GB`를 `삼 점 이 기가바이트`로 바꿔 넣지 않는다. 낭독용 원고는 음성을 만들 때만 쓴다.

## 결과

`<out-dir>`에 `<이름>.mp4`, 자막이 있으면 `<이름>.srt`, `<이름>.sheet.jpg`(처음, 자막마다 중간, 끝 프레임을 모은 한 장. 자막이 많으면 처음과 끝을 지키고 가운데를 고르게 솎아 12장까지), `gif`면 `<이름>.gif`, 그리고 `<이름>.receipt.json`이 생긴다.

receipt 필드: `files`, `duration`, `size`, `fps`, `captions`(문장 번호, 시작, 끝, 다음까지 쉼, 문장), `disclosure`(고지 모서리 또는 null), `disclosure_rect`(고지 상자의 픽셀 좌표 `[왼쪽, 위, 오른쪽, 아래]` 또는 null), `captions_burned`, `audio`(`voice over ducked render audio` | `voice`(따로 준 WAV나 영상 안 음성) | `render audio` | `none`), `font`, `narration`(음성이 있을 때 엔진·화자·WAV 절대 경로), `checks`(이름, 통과 여부, 내용), `human_action`(`listen`은 음성이 있을 때, `look`은 항상), `status`(`ready` | `failed`).

검사 항목: 영상 길이가 기대값과 한 프레임 안, 음성이 있으면 음성 트랙 존재, GIF면 10MB 이하(GitHub 이미지 첨부 한도). 자막 순서·겹침·영상 길이 초과, 두 줄 초과, 고지 자리 없음, 음성이 영상보다 김은 인코딩 전에 실패한다.
