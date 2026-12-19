---
product: docs/product/parcel-inquiry
---

<!-- EVAL-FAKE-DO-NOT-USE: placeholder requirements for nara-planning evals. -->
# 택배 문의 응대: 요구사항

## 인수 기준

- Given 상담원이 로그인함, When 문의 목록을 엶, Then 접수 시각이 최신인 문의가 위에 보임
- Given 맡은 상담원이 없는 답변 전 문의가 있음, When 상담원이 그 문의를 엶, Then 그 상담원이 맡은 상담원으로 기록되고 목록에 이름이 보임
- Given 상담원이 맡은 답변 전 문의가 있음, When 그 상담원이 답변을 보냄, Then 문의 상태가 답변 완료로 바뀜
- Given 다른 상담원이 맡은 문의가 있음, When 상담원이 그 문의를 엶, Then 답변 입력란 대신 맡은 상담원 이름이 보임
