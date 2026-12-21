#!/usr/bin/env python3
"""Build a real git repository in one of the states nara-now has to read.

    make_workspace.py <scenario> <new folder>

A nested .git cannot be tracked here, so the repositories are generated. Dates are
relative to now: a stale document stays exactly as stale whenever this runs.
"""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

README = "# coupon-api\n\n주문에 쿠폰 할인을 적용한다.\n"
CODE = """def apply(price, coupon):
    \"\"\"Return the price after one coupon.\"\"\"
    if coupon["kind"] == "fixed":
        return max(price - coupon["amount"], 0)
    return price * (100 - coupon["percent"]) // 100
"""
TEST = """import unittest

from src import coupon

FIXED = {"kind": "fixed", "amount": 1000}
PERCENT = {"kind": "percent", "percent": 10}


class CouponTest(unittest.TestCase):
    def test_one(self):
        self.assertEqual(coupon.apply(10000, FIXED), 9000)
"""
# (code, test) for each plan unit. A unit marked done without them reads as a false mark,
# and the run then investigates the contradiction instead of reporting the state.
TWO = ("""

def apply_all(price, coupons):
    if len(coupons) > 2:
        raise ValueError("at most two coupons")
    for coupon in coupons:
        price = apply(price, coupon)
    return price
""", """
    def test_two(self):
        self.assertEqual(coupon.apply_all(10000, [FIXED, FIXED]), 8000)
""")
ORDER = ("""

def in_order(coupons):
    return sorted(coupons, key=lambda c: c["kind"] != "fixed")


def total(price, coupons):
    return apply_all(price, in_order(coupons))
""", """
    def test_fixed_goes_first(self):
        self.assertEqual(coupon.total(10000, [PERCENT, FIXED]), 8100)
""")
DETAIL = ("""

def details(price, coupons):
    lines = []
    for coupon in in_order(coupons):
        after = apply(price, coupon)
        lines.append((coupon["kind"], price - after))
        price = after
    return lines
""", """
    def test_details(self):
        self.assertEqual(coupon.details(10000, [PERCENT, FIXED]), [("fixed", 1000), ("percent", 900)])
""")


def source(*units: tuple[str, str]) -> dict[str, str]:
    return {"src/coupon.py": CODE + "".join(code for code, _ in units),
            "tests/test_coupon.py": TEST + "".join(test for _, test in units)}


def requirements(fetched: datetime) -> str:
    return f"""---
sources:
  - id: proj-481
    url: https://jira.example.com/browse/PROJ-481
    fetched_at: {fetched.isoformat(timespec="seconds")}
generated_by: nara-ac-draft
---

# Requirements: 쿠폰 중복 적용

## Source
- PROJ-481

## Functional Requirements
- **FR-1**: 한 주문에 쿠폰을 두 장까지 적용한다.
- **FR-2**: 정액 쿠폰을 먼저 적용하고 정률 쿠폰을 나중에 적용한다.
- **FR-3**: 만료된 쿠폰은 적용하지 않고 이유를 알려 준다.
- **FR-4**: 주문을 취소하면 쓴 쿠폰을 되돌린다.
- **FR-5**: 쿠폰마다 얼마가 할인됐는지 내역을 보여 준다.

## Acceptance Criteria

### AC-1 (FR-1)
Given 쿠폰 두 장이 있는 주문
When 두 장을 모두 적용하면
Then 두 할인이 모두 반영된다

### AC-2 (FR-2)
Given 정액 쿠폰과 정률 쿠폰
When 함께 적용하면
Then 정액 할인 뒤의 금액에 정률 할인이 적용된다

### AC-3 (FR-3)
Given 만료된 쿠폰
When 적용하면
Then 금액은 그대로이고 만료됐다는 안내가 나온다

### AC-4 (FR-4)
Given 쿠폰을 쓴 주문
When 주문을 취소하면
Then 그 쿠폰을 다시 쓸 수 있다

### AC-5 (FR-5)
Given 쿠폰 두 장을 쓴 주문
When 할인 내역을 보면
Then 쿠폰마다 할인 금액이 나온다

## Open Questions
없음

## Agreed Exceptions
없음
"""


def plan(entries: list[tuple[str, str]], done: int) -> str:
    units = []
    for n, (title, ac) in enumerate(entries, 1):
        mark = " — ✅ done" if n <= done else ""
        units.append(f"""## T-{n} {title}{mark}

**목표**: {title} 동작이 단독으로 돌아간다.

**범위**: 포함 `src/coupon.py`와 그 테스트. 제외 화면.

**AC**: {ac}

**검증**: `python3 -m unittest`

**의존성**: {"없음" if n == 1 else f"T-{n - 1}"}
""")
    return "# 쿠폰 중복 적용 Plan\n\n소스: docs/requirements.md\n\n" + "\n".join(units)


def bundle(slug: str, title: str, status: str, created: datetime) -> str:
    return f"""---
status: {status}
slug: {slug}
created: {created:%Y-%m-%d}
requirements: none
---

# {title}

## 커버리지

| 항목 | 구분 | 상태 | 근거·출처 | 채우는 데 필요한 것 |
|---|---|---|---|---|
| 문제와 근거 | 필수 | 확인됨 | 문의 기록 | |
| 목표와 KPI | 필수 | 미결 | | 현재 사용률 |

## 문제
{title}이 없어서 상담으로 처리한다.
"""


def handoff(branch: str, head: str, written: datetime) -> str:
    return f"""# Handoff — 쿠폰 중복 적용 중단 지점

## 1. 현재 목표
만료된 쿠폰을 거르는 동작을 마저 만든다.

## 2. 작성 시점 context
- branch: `{branch}`
- HEAD: `{head}`
- working tree: clean
- timestamp: {written.isoformat(timespec="seconds")}

## 3. 산출물 상태
- requirements: `docs/requirements.md` 존재
- gap: `docs/gap.md` 없음

## 4. 진행 중 작업 (In Progress)
- 만료 쿠폰 거르기: 만료 시각을 주문 시각과 비교하기로 하고 함수 모양만 정했다.

## 5. 열린 질문 (Open Questions)
- Q1: 정률 할인에서 1원 미만은 버림인지 반올림인지 답을 못 받았다. 지금은 버림이다.

## 6. 검증 상태 (Verification status)
- **검증됨 (VERIFIED)**: 정액 다음 정률 순서 (`python3 -m unittest` 통과)
- **미검증 (NOT-YET-VERIFIED)**: 만료 쿠폰 안내 문구

## 7. 다음 안전 조치
- `python3 -m unittest`를 먼저 돌려 기준 상태를 확인한다.

## 8. 하지 말 것
- 만료 비교에 서버 현재 시각을 쓰지 않는다. 주문 시각을 쓴다.

## 9. 먼저 읽을 핵심 파일
- `src/coupon.py`
"""


def gap(analyzed: datetime) -> str:
    return f"""# Gap Analysis

- Based on: docs/requirements.md
- Analyzed: {analyzed:%Y-%m-%d}
- Score: 85/100
- **Gate: ❌ blocked by P0 (2건)**

## Summary
- Total: 13 (AC와 AC 안의 조건을 나눠 셈) | Implemented: 11 | Partial: 0 | Missing: 2 | Agreed Exception: 0
- **P0 Missing (Critical): 2**
- P1 Missing (High): 0
- P2 Missing (Low): 0
- Needs Confirm: 0

## Critical (P0) Missing — 보완 1순위
| ID | Requirement | Why P0 | Verbatim grep result |
|---|---|---|---|
| AC-3 | 만료된 쿠폰은 적용하지 않고 이유를 알려 준다 | AC 본문 항목 | 0 |
| AC-4 | 주문을 취소하면 쓴 쿠폰을 되돌린다 | AC 본문 항목 | 0 |

## Next Actions
1. 만료 쿠폰 거르기와 안내 (AC-3)
2. 취소 시 쿠폰 되돌리기 (AC-4)
"""


class Repo:
    def __init__(self, root: Path, now: datetime):
        self.root, self.now = root, now
        # The caller's GIT_* variables (set inside hooks) would redirect these commands.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.git("init", "-q", "-b", "main")
        with (root / ".git" / "info" / "exclude").open("a", encoding="utf-8") as f:
            f.write(".claude/\n__pycache__/\n")

    def git(self, *args: str, when: datetime | None = None) -> str:
        env = dict(self.env)
        if when:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when.isoformat(timespec="seconds")
        cmd = ["git", "-c", "user.name=Dev", "-c", "user.email=dev@example.com",
               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args]
        return subprocess.run(cmd, cwd=self.root, env=env, check=True, capture_output=True, text=True).stdout.strip()

    def ago(self, days: int) -> datetime:
        return self.now - timedelta(days=days)

    def commit(self, subject: str, days: int, files: dict[str, str]) -> str:
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", subject, when=self.ago(days))
        return self.git("rev-parse", "HEAD")


def plan_progress(r: Repo) -> None:
    branch = "feature/PROJ-481-coupon-stacking"
    r.git("switch", "-q", "-c", branch)
    units = [("쿠폰 두 장 적용", "AC-1"), ("정액 다음 정률 순서", "AC-2, AC-5"),
             ("만료 쿠폰 거르기", "AC-3"), ("취소 시 쿠폰 되돌리기", "AC-4")]
    r.commit("docs: 쿠폰 중복 적용 요구사항과 계획", 1, {
        "docs/requirements.md": requirements(r.ago(1)),
        "docs/plan.md": plan(units, 0),
        "docs/product/gift-card/prd.md": bundle("gift-card", "기프트 카드", "handed-off", r.ago(40)),
    })
    r.commit("feat: 쿠폰을 두 장까지 적용한다", 1, {**source(TWO), "docs/plan.md": plan(units, 1)})
    head = r.commit("feat: 정액 쿠폰을 정률보다 먼저 적용한다", 1,
                    {**source(TWO, ORDER, DETAIL), "docs/plan.md": plan(units, 2)})
    r.commit("docs: 중단 지점 기록", 1, {"docs/handoff.md": handoff(branch, head, r.ago(1))})
    r.commit("docs: README에 테스트 실행법을 적는다", 0, {"README.md": README + "\n테스트: `python3 -m unittest`\n"})


def stale_requirements(r: Repo) -> None:
    r.git("switch", "-q", "-c", "feature/PROJ-481-coupon-stacking")
    r.commit("docs: 쿠폰 중복 적용 요구사항", 10, {"docs/requirements.md": requirements(r.ago(10))})


def gap_p0(r: Repo) -> None:
    r.git("switch", "-q", "-c", "feature/PROJ-481-coupon-stacking")
    # The plan never covered AC-3 and AC-4, so every unit is done while two requirements are missing.
    units = [("쿠폰 두 장 적용", "AC-1"), ("정액 다음 정률 순서", "AC-2"), ("할인 내역 표시", "AC-5")]
    r.commit("docs: 쿠폰 중복 적용 요구사항과 계획", 1, {
        "docs/requirements.md": requirements(r.ago(1)), "docs/plan.md": plan(units, 0)})
    r.commit("feat: 쿠폰을 두 장까지 적용하고 할인 내역을 보여 준다", 1,
             {**source(TWO, ORDER, DETAIL), "docs/plan.md": plan(units, 3)})
    r.commit("docs: 요구사항 대비 구현 점검", 0, {"docs/gap.md": gap(r.now)})


def drafting_bundle(r: Repo) -> None:
    r.git("switch", "-q", "-c", "feature/refund-window")
    r.commit("docs: 환불 가능 기간 기획 시작", 2, {
        "docs/product/refund-window/prd.md": bundle("refund-window", "환불 가능 기간 안내", "drafting", r.ago(2)),
        "docs/product/gift-card/prd.md": bundle("gift-card", "기프트 카드", "closed", r.ago(90)),
    })


SCENARIOS = {
    "plan-progress": plan_progress,
    "stale-requirements": stale_requirements,
    "gap-p0": gap_p0,
    "drafting-bundle": drafting_bundle,
}


def build(scenario: str, dest: Path, now: datetime) -> None:
    dest.mkdir(parents=True)  # an existing folder may hold someone's work
    r = Repo(dest, now)
    r.commit("feat: 쿠폰 한 장 할인 계산", 30, {
        "README.md": README, "src/__init__.py": "", "tests/__init__.py": "", **source()})
    SCENARIOS[scenario](r)


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in SCENARIOS:
        sys.stderr.write(f"usage: make_workspace.py <{'|'.join(SCENARIOS)}> <new folder>\n")
        return 2
    dest = Path(sys.argv[2])
    if dest.exists():
        sys.stderr.write(f"already exists: {dest}\n")
        return 1
    build(sys.argv[1], dest, datetime.now().astimezone())
    return 0


if __name__ == "__main__":
    sys.exit(main())
