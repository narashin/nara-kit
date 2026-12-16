# Reporting Format

Print this block after EVERY iteration as it completes — never withhold interim
results until convergence.

```
## Forge Iteration N
### Static: Size {bytes} (baseline {bytes}) · Violations {list}
### Execution (EPT): | Task | Pass | No-target | Discarded | Score | Steps | Duration | Unclear |
### Qualitative: Unclear {list} · Discretionary {list}
### Fix: {theme} → ratchet {kept | restored}
(Convergence: {N}/2 consecutive clears)
```

For a benchmark-only run, print Phases 0-3 only and set the Fix/Convergence lines
to `N/A — benchmark-only`.

## Worked example

`"nara-plan 강화해줘"` → Phase 0 check + gate → author 3 tasks → EPT run (task-2
grader fails) → snapshot, add one rule, re-grade with a fresh subagent, others
hold → kept → iter 2 clean → converged → 🛑 STOP, present diff, commit the converged result.
