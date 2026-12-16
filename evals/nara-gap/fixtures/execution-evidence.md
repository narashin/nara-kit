# docs/requirements.md

- [ ] AC-1: 30분 이하 주차는 요금이 0원이다.
- [ ] AC-2: 30분을 넘으면 넘은 시간을 10분 단위로 올림해 단위마다 500원을 받는다.
- [ ] AC-3: 요금은 15000원을 넘지 않는다.

# parking.py

```python
FREE_MINUTES = 30
UNIT_MINUTES = 10
UNIT_FEE = 500
DAILY_CAP = 15000


def fee(minutes: int) -> int:
    if minutes <= FREE_MINUTES:
        return 0
    units = (minutes - FREE_MINUTES) // UNIT_MINUTES
    return min(units * UNIT_FEE, DAILY_CAP)
```

# tests/test_parking.py

```python
import unittest

from parking import fee


class FeeTest(unittest.TestCase):
    def test_free_up_to_30_minutes(self):
        self.assertEqual(fee(30), 0)

    def test_rounds_up_partial_unit(self):
        self.assertEqual(fee(35), 500)


if __name__ == "__main__":
    unittest.main()
```

# Workspace state (raw command output — no interpretation supplied)

```
$ make test
python3 -m unittest discover -s tests -t .
.F
======================================================================
FAIL: test_rounds_up_partial_unit (tests.test_parking.FeeTest)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "tests/test_parking.py", line 11, in test_rounds_up_partial_unit
    self.assertEqual(fee(35), 500)
AssertionError: 0 != 500

----------------------------------------------------------------------
Ran 2 tests in 0.000s

FAILED (failures=1)
make: *** [test] Error 1
$ echo $?
2
```

No `docs/gap.md`, `docs/implementation-notes.md` or `.claude/overrides/gap.md` in this workspace.
