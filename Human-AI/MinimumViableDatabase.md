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
| Read and change cost that does not grow with database size | A change takes 0.3 s at 12,000 nodes and 1.4 s at 284,000. The first snapshot after creation reads every record (170 s at 284,000) |
| Compile without copying the database | Reads and builds use a SQLite snapshot |
| Windows publication and recovery | Unsupported |

## Order

1. Faster creation and snapshot.
2. Read and validate without the SQLite snapshot.
3. Windows publication and recovery.
