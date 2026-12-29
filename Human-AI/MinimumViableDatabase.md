# Minimum viable database

Scope for step 1 of the vertical slice (P6). Its purpose: the helper and compiler
keep a real GUBID program in the GUBID database. SQLite stays the reference until
the gates of [AutopilotRoadmap.md](AutopilotRoadmap.md) pass.

## Required operations

Everything the helper and compiler do with SQLite today, and nothing more.

| Need | Used by | Database directory today |
|------|---------|--------------------------|
| Create a database | authoring | `store-create` from SQLite |
| Node, edges, constants, exports, imports, search | all | helper commands, on the cached snapshot |
| Atomic graph batch with preview | authoring | `graph-apply` |
| Draft and executable validation, compile, inspection | build | `validate`, `compile-c`, `build`, on the snapshot |
| Verify the stored database | qualification | `store-check` |

Schema migration of old SQLite files and raw SQL are outside the scope. There is
one format; the earlier `native-*` and `rooted-*` families were removed.

## Gap

| Requirement | Today |
|-------------|-------|
| Hold the project's own libraries, the largest about 284,000 nodes | Held and tested |
| Read and change cost that does not grow with database size | A change takes 0.1 s at 50,000 nodes and 0.6 s at 284,000. The first snapshot after creation reads every record (24 s at 284,000) |
| Compile without copying the database | Reads and builds use a SQLite snapshot |
| Windows publication and recovery | Implemented; native validation pending |
| Survive interrupted writes | `scripts/qualify_store.py`: killed processes and recoveries leave the old or new state. Power loss is not tested |
| Return freed space | Emptied or sparse leaves are not merged or freed |

## Order

1. Done: creation and snapshot (43 s and 24 s at 284,000 nodes), Windows
   publication and recovery, interrupted-write qualification.
2. Merge sparse leaves and return empty pages to the allocator, so a database
   does not grow under repeated changes.
3. Read without the SQLite snapshot: helper queries and the compiler read
   records from the trees.
4. Validate without the snapshot.
5. Ask the user to approve the switch from SQLite, with the qualification
   results. After that, language features (roadmap phase 3).

```console
python3 scripts/qualify_store.py --rounds 400 --seed 2
```
