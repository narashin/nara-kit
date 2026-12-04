---
product: docs/product/shift-swap
---

<!-- EVAL-FAKE-DO-NOT-USE: placeholder requirements for nara-planning evals. -->
# 근무 교대 요청: 요구사항

## 인수 기준

- Given 직원이 로그인함, When 자기 근무에서 교대 요청을 올림, Then 같은 매장 직원에게 요청이 보임
- Given 교대 요청이 보임, When 다른 직원이 수락함, Then 요청이 관리자 승인 대기로 바뀜
- Given 관리자 승인 대기 요청이 있음, When 관리자가 승인함, Then 근무표에 바뀐 근무가 반영됨
- Given 야간 근무 교대 요청이 있음, When 매장 관리자가 승인하려 함, Then 팀장 승인이 필요하다고 보임
