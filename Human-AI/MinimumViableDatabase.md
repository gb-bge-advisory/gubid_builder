# Minimum viable database

Scope for step 1 of the vertical slice (P6). Its purpose: the helper and compiler
keep a real GUBID program in the GUBID database. Since the approved switch of
2026-12-29 it is the normal place for new code.

## Required operations

Everything the helper and compiler do with SQLite today, and nothing more.

| Need | Used by | Database directory today |
|------|---------|--------------------------|
| Create a database | authoring | `store-init`, or `store-create` from SQLite |
| Return to SQLite | switching back | `store-export` |
| Node, edges, constants, exports, imports, search | all | helper commands, on the cached snapshot |
| Atomic graph batch with preview | authoring | `graph-apply` |
| Set intention, library ID, export and binding | authoring | Same commands, one transaction each |
| Draft and executable validation, compile, inspection | build | `validate`, `compile-c`, `build`, on the snapshot |
| Verify the stored database | qualification | `store-check` |

Schema migration of old SQLite files and raw SQL are outside the scope. There is
one format; the earlier `native-*` and `rooted-*` families were removed.

## Gap

| Requirement | Today |
|-------------|-------|
| Hold the project's own libraries, the largest about 284,000 nodes | Held and tested |
| Read and change cost that does not grow with database size | Both still grow. At 100,000 nodes and 100,000 edges a change takes 0.22 s and rebuilding the snapshot 2.4 s |
| Compile without copying the database | Reads and builds use a SQLite snapshot |
| Windows publication and recovery | Implemented; native Windows batch passed. Durability there is not crash-tested |
| Survive interrupted writes | `scripts/qualify_store.py`: killed processes and recoveries leave the old or new state. Power loss is not tested |
| Return freed space | Emptied leaves are unlinked and their pages reused. Sparse leaves are not merged; the file does not shrink |

## Order

1. Done: faster creation, Windows publication and recovery, interrupted-write
   qualification, reuse of emptied leaves, bulk record reads (81 op 7) and
   faster changes.
2. Done: the user approved the switch from SQLite on 2026-12-29. The derived
   SQLite read snapshot may stay until the helper and compiler are GUBID
   programs (it is rebuilt from the trees and holds no authoritative data).
3. Now: language features (roadmap phase 3).

```console
python3 scripts/qualify_store.py --rounds 400 --seed 2
```
