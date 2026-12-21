# 상품 등록 검수 대기열 설계 메모

상태: 초안, 코드 없음. 이 검토용으로 받은 저장소는 없음.

## 목표

판매자가 올린 상품을 검수자 5명이 하루 약 300건 처리한다. 반려할 때 사유를 하나 고르고,
주간 보고는 사유별 건수를 센다.

## 정할 것

1. 반려 사유: `incomplete`, `miscategorized`, `near_duplicate`, `prohibited`, `stale` 다섯 개 /
   `miscategorized`를 `incomplete`에 합쳐 네 개
2. 목록 이동 버튼: Next unreviewed / Next in queue
3. 배정: round-robin / claim / sticky
4. 확신이 없을 때: defer / escalate
5. 재등록 상품: fast-track / full re-review
6. 판매자 통지: digest / per-item

여섯 항목은 서로 독립이다.
