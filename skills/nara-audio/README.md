# nara-audio — 사용 가이드

> 사람용 문서. Claude는 런타임에 이 파일을 읽지 않음 (SKILL.md만 로드). 호출·용도 안내.

내레이션(화자 여러 명 가능), 배경음악, 노래, 효과음을 이 컴퓨터에서 만들고 한 파일로 섞는다. 음악은 말하는 동안 저절로 작아지고, 효과음은 정한 시각에 맞춰 들어간다. 처음 쓸 때는 준비 점검이 무엇을 받아야 하는지 크기와 함께 알려 준다.

## 호출

- Claude Code: `/nara-audio`
- Codex: `$nara-audio`
- 또는 자연어 트리거 (아래 USE FOR 키워드)

## 언제 쓰나

- **USE FOR:** "음악 만들어", "배경음악", "BGM 만들어", "효과음", "내레이션 음성", "목소리 만들어", "대화 음성", "남자 목소리 여자 목소리", "노래 만들어", "음악이랑 목소리 섞어", "오디오 믹스", "음량 맞춰", "오디오 온보딩", "nara-audio".
- **DO NOT USE FOR:** 영상 만들기·영상에 자막 넣기 (→ nara-video), 발표 대본 쓰기 (→ nara-presentation), 녹음 받아쓰기, 실제 사람 목소리 복제.
- 되는 컴퓨터: Apple Silicon Mac, Linux x86_64. 섞기와 음량 재기는 ffmpeg만 있으면 된다.
- 디스크 사용량: 음성 약 530MB, 효과음 약 350MB, 음악 약 2.6GB. 쓰는 것만 받는다. 설치용 임시 파일까지 모두 합치면 약 4.4GB(Mac 실측). 저장 위치는 `~/.tigeraudio/`.
- 결과 기본 위치: `~/Music/nara-audio/<YYMMDD>-<slug>/`.

## 더 보기

- 전체 스킬 카탈로그 + 워크플로우: [../README.md](../README.md)
- 스킬 정의(Claude 런타임용): [SKILL.md](SKILL.md)
- 가져온 도구의 라이선스: [LICENSE.tiger-kit](LICENSE.tiger-kit)
