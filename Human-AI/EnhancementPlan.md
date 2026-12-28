# Accepted enhancement plan

The user accepted all proposals of the 2026-12-28 review. This plan is the current
work order; [AutopilotRoadmap.md](AutopilotRoadmap.md) still defines the gates
(notably: SQLite stays authoritative until the gates pass and the user approves).

| Phase | Content | Done when |
|-------|---------|-----------|
| A | Constant-time runtime handles; faster tests; `test_signed_edges` bug | Full Linux run near 5 minutes; Windows batch passes and its time is recorded |
| B | Performance benchmarks for generated programs; lighter documentation | Benchmarks recorded; short current-state file in use |
| C | Minimum viable database scope; coding guide and language plan; one family consolidated and written the cheaper way | Scope written; trial family smaller and green |
| D | Helper and compiler use a GUBID database; one library authored incrementally | A GUBID program is authored and stored through the GUBID database |

## Working rules introduced by the plan

- A new option does not create a new exported function without a stated reason.
- Prefer larger coherent steps (a whole operation family), tested at the public
  boundary with table-driven and randomized comparisons against SQLite. Keep
  focused tests for failure and rollback paths.
- During a step run the affected tests; run the full suite once per Windows batch.
- Optimizations outside the minimum viable database wait until phase D is done.
- Design documents are updated per milestone, not per step.
