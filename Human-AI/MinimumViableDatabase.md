# Minimum viable database

Scope for step 1 of the vertical slice (P6). Its purpose: the helper and compiler
keep a real GUBID program in the GUBID database. SQLite stays the reference until
the gates of [AutopilotRoadmap.md](AutopilotRoadmap.md) pass.

## Required operations

Everything the helper and compiler do with SQLite today, and nothing more.

| Need | Used by | Native today |
|------|---------|--------------|
| Create an empty database | `init` | `native-migrate` from an empty snapshot |
| Node by ID with kind, activation, intention | all | `native-get`, `native-node-inspect` |
| Ordered outgoing edges; incoming edges | compiler, inspection | `native-edges`, `native-node-inspect` |
| Constants, exports, library imports, metadata | compiler | `native-get`, `native-scan` |
| Ordered node scan and filtered search | helper search, ID allocation | `native-nodes-search` |
| Atomic graph batch with preview | authoring | `native-graph-apply`, `native-graph-preview` |
| Draft and executable validation | authoring, compiler | `native-validate` |
| Compile, function inspection, intention graph | build | native commands, through an in-memory SQLite copy |
| Export to and compare with SQLite | qualification | `native-export`, `native-compare` |

Schema migration of old SQLite files, raw SQL, and every `rooted-*` command and
older catalog format are outside the scope.

## One format, one code path

The scope is the signed-graph catalog used by the `native-*` commands. The
`rooted-*` bitmap-directory family is a second implementation of the same need:
it is frozen (no new features or optimizations) and is a candidate for removal
once the `native-*` path meets the gates.

## Gap

| Requirement | Today |
|-------------|-------|
| Hold the project's own libraries: about 920,000 nodes, the largest 284,000 | About 4,500 small nodes (two-level trees); 26 of 75 libraries are larger |
| Read and change cost that does not grow with database size | A database directory trusts committed pages: library 35 (2,271 nodes) changes in under 1 s (was 14 s). The snapshot still reads every record; `native-*` commands still validate the whole graph on open |
| Compile without copying the database | The catalog is copied into in-memory SQLite |
| Windows publication and recovery | Unsupported |

## Order

1. With libraries small enough for the current format, make the helper and
   compiler work through the GUBID database and compare with SQLite (P6.3).
2. Author one such library incrementally and stop regenerating it (P6.4).
3. Format change for size and cost (accepted): trees of any depth, and
   validation of what a transaction changes instead of the whole graph. The
   database directory already skips whole-graph validation on open and commit;
   `native-validate` checks the whole graph on request.
4. Windows publication and recovery.
