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

## Running tests

```text
python3 scripts/run_tests.py --affected      # during a step: tests touched by uncommitted changes
python3 scripts/run_tests.py                 # full suite, before a Windows batch
python3 scripts/run_tests.py test_helper     # selected modules, classes or methods
```

`--affected` accepts a revision (`--affected HEAD~3`). A change to shared Python or
test support selects everything; a change to a library selects the modules seen to
build it in earlier runs, so run the full suite once on a fresh checkout.
The runner spreads the tests over up to 12 processes (`--jobs`) and reuses compiler
outputs from `build/compile-cache` (`GUBID_BUILD_CACHE`). The Windows harness runs
in parallel too, with a new cache for every run. A test class must therefore not
depend on the order of its tests or on state left by another class.
After large changes in test durations, refresh the committed scheduling hints with
`--write-hints`.

## Phase A measurements (Linux, 24 cores)

| Change | Full suite |
|--------|-----------|
| Before | 3,337 s (serial) |
| Constant-time handles and parallel runner | 575 s |
| Faster compiler and catalog lookups, compile cache, cold | 385 s |
| Same, warm cache | 278 s |

The three largest test files are spread over processes by the runner instead of
being split. Reducing linkage variants was not needed to reach the target.
