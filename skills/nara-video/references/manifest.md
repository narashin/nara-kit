# 조립 manifest

`assets/assemble.py`가 읽는 JSON 한 장이다. 상대 경로는 manifest 파일이 있는 폴더 기준이다.

```bash
python3 <skill>/assets/assemble.py <manifest.json> <out-dir> [--name <이름>]
python3 <skill>/assets/assemble.py --self-test
```

종료 코드: 0 성공, 1 검사 실패(입력·시간·배치), 2 인자 오류, 3 준비 안 됨(ffmpeg, Pillow, 한글 글꼴). 실패 메시지는 stderr에 `❌`로 시작한다. 같은 이름의 결과가 이미 있으면 덮어쓰지 않고 실패한다.

## 필드

| 필드 | 필수 | 뜻 |
|---|---|---|
| `mode` | 예 | `frames`(이미지 여러 장을 순서대로) 또는 `video`(영상 파일 하나) |
| `frames` | frames일 때 | `[{"path": "a.png", "seconds": 2.5}]`. 장마다 보일 시간. 프레임 단위로 올림 |
| `size` | 아니요 | frames의 출력 크기 `[가로, 세로]`. 없으면 첫 장 크기. 다른 크기의 장은 비율을 지켜 흰 여백으로 맞춤 |
| `video` | video일 때 | 렌더나 녹화 파일(mp4, webm, mov). 길이·크기·fps를 유지 |
| `keep_audio` | 아니요 | video의 원래 소리를 살림. `narration`이 있으면 무시 |
| `narration` | 아니요 | `{"wav": "n.wav", "synthetic": true, "engine": "say", "voice": "Yuna"}`. 영상 시작에 맞춰 이미 시간이 짜인 WAV 하나. 영상보다 길면 실패. video 모드에서 영상 안에 이미 음성이 들어 있으면 `wav` 대신 `"embedded": true`(원래 소리를 그대로 쓰고 고지만 붙임) |
| `captions` | 아니요 | `[{"start": 0.3, "end": 4.6, "text": "화면에 보일 원문"}]`. 시간순, 겹침 없음, 영상 길이 안. 한 자막은 두 줄까지 |
| `fps` | 아니요 | frames의 fps. 기본 30. video는 원본 값을 씀 |
| `gif` | 아니요 | `true`면 같은 내용의 GIF(10fps, 가로 960 이하)를 함께 만듦 |
| `font` | 아니요 | 한글 글꼴 경로. 없으면 `NARA_VIDEO_FONT` 환경 변수, Pretendard, Apple SD Gothic Neo, Noto Sans CJK 순으로 찾음 |
| `crf` | 아니요 | H.264 품질. 기본 20 |
| `name` | 아니요 | 결과 파일 이름. `--name`이 우선 |

`synthetic`은 기본 `true`다. 사람이 녹음한 음성만 `false`로 둔다. `true`면 "이 음성은 AI로 합성되었습니다." 고지가 영상 전 구간에 들어가고 끌 수 없다. 고지 자리는 오른쪽 위, 왼쪽 위, 오른쪽 아래, 왼쪽 아래 중 자막과 겹치지 않는 첫 자리다.

`captions[].text`에는 화면에 보일 원문을 쓴다. `250ms`를 `이백오십 밀리초`로 바꿔 넣지 않는다. 낭독용 원고는 음성을 만들 때만 쓴다.

## 결과

`<out-dir>`에 `<이름>.mp4`, 자막이 있으면 `<이름>.srt`, `<이름>.sheet.jpg`(처음, 자막마다 중간, 끝 프레임을 모은 한 장), `gif`면 `<이름>.gif`, 그리고 `<이름>.receipt.json`이 생긴다.

receipt 필드: `files`, `duration`, `size`, `fps`, `captions`(문장 번호, 시작, 끝, 다음까지 쉼, 문장), `disclosure`(고지 모서리 또는 null), `font`, `checks`(이름, 통과 여부, 내용), `human_action`(`listen`은 음성이 있을 때, `look`은 항상), `status`(`ready` | `failed`).

검사 항목: 영상 길이가 기대값과 한 프레임 안, 음성이 있으면 음성 트랙 존재, GIF면 10MB 이하(GitHub 이미지 첨부 한도). 자막 순서·겹침·영상 길이 초과, 두 줄 초과, 고지 자리 없음, 음성이 영상보다 김은 인코딩 전에 실패한다.
