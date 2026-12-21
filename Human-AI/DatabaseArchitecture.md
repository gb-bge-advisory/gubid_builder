# Database library: architecture and roadmap

## Goal and status

The user wants an embedded, SQLite-like database **implemented incrementally
in GUBID**, using native platform primitives when necessary. It should eventually
support GUBID's own code tables, but the existing Python/SQLite code database
must remain in place until the new engine is independently validated. The
user chose a new native on-disk format, with SQLite import/export rather than
SQLite file-format compatibility, and both a SQLite-like SQL interface and a
structured numeric-ID/graph interface.

**Implemented:** immutable bytes, integer/varint serialization, and binary
file operations documented in [BinaryData.md](BinaryData.md). These are native
runtime foundations callable from GUBID, not a database engine.

**Not implemented:** a page store, database format, records, indexes, query
execution, SQL, transactions, locks, crash recovery, SQLite import/export, or
replacement of the current code database. The layout and algorithms below are
proposals, not an established file-format specification.

## Design and alternatives

SQLite separates its SQL compiler/virtual machine, B-tree, pager and OS
interface ([architecture](https://www.sqlite.org/arch.html)); its documented
[file format](https://www.sqlite.org/fileformat2.html) is not our target. Its
[atomic commit](https://www.sqlite.org/atomiccommit.html) and
[WAL](https://www.sqlite.org/wal.html) descriptions are useful references for
failure and concurrency requirements, not proof that our proposed design has
their properties.

```mermaid
flowchart TD
  SQL[SQL parser and planner] --> Engine[Relational execution]
  API[Numeric-ID and graph API] --> Engine
  Engine --> Records[Typed records and indexes]
  Records --> Tree[Ordered index and cursors]
  Tree --> Pager[Pages, cache, transactions and recovery]
  Pager --> OS[Native file, sync and lock primitives]
  Import[SQLite import and export] --> Engine
```

The graph API and SQL must share the same transaction manager and constraints;
neither may bypass the pager. For graph operations, benchmark primary lookup
by node ID and adjacency indexes by `(source, kind, position, edge_id)` and
`(target, kind, source, edge_id)`, plus ordered scans, edge updates and
attribute/constant-table access. Treat graph indexes as ordinary transactional
indexes, not separate authoritative copies. Stable numeric IDs are data;
human-readable SQL/diagnostic labels are not program identities.

| Storage option | Advantages | Costs and decision |
| --- | --- | --- |
| Fixed-size pages and B+ trees | Ordered scans, compact random reads, familiar embedded design | Splits, free-space reuse and crash recovery are complex. **Leading prototype**, not final until benchmarked and crash-tested. |
| Log-structured / LSM | Fast sequential ingest and writes | Compaction, read amplification and space spikes complicate small embedded installations and consistent graph scans. Benchmark if writes dominate. |
| Whole-file snapshots | Simple initial inspection and atomic file replacement | O(database size) rewrites, memory and concurrency costs; useful only for tiny prototypes, not the intended engine. |

Use explicit byte order and bounds-checked encodings, a magic/versioned header,
page identity/type, a root directory, free-space metadata and corruption
detection in a future specification. Determine page size, large-value
overflow, checksum algorithm, collation, key encoding and format upgrades by
prototype measurements and compatibility tests before stabilizing the format.
The provided LEB128/ZigZag utilities are general-purpose; they do not choose
the eventual database format.

For durability, first prototype a rollback journal and single-writer locking;
compare WAL later when concurrent readers justify its additional recovery and
checkpoint complexity. Specify write ordering and actual file **and directory**
sync behavior per platform, advisory-lock assumptions, torn writes, filesystem
and power-loss limitations before making guarantees. Existing binary
replacement only offers filesystem-dependent rename atomicity; it is **not**
a transactional or durable pager primitive.

## Milestones and acceptance gates

1. **Foundation (started).** Binary values and file APIs; add streaming,
   positioned writes, flush/sync, truncate, file and directory metadata,
   locking and cleanup on Linux, Windows and macOS. Define safe handle
   lifetimes, interruption, path and permission behavior. Platform APIs may
   be native; do not describe them as GUBID-implemented logic.
2. **Language and standard libraries.** Implement loops/branching, mutable
   numeric buffers, scoped lifetime/resource cleanup, records and user library
   arguments, error propagation, and sufficient collections, text, integer and
   serialization functions for an actual GUBID engine. The current immutable
   process-lifetime bytes and non-recursive functions are not sufficient.
3. **Pager and recovery.** Write and test an explicit versioned page format,
   page cache, allocation/free list, bounded positioned I/O and checks; then
   journal, locking and recovery. Inject crashes and short/failed I/O at every
   persistence boundary; reopen and assert either the complete old or complete
   new committed state, including sync failures and process termination.
4. **Ordered storage.** Implement B+ tree insertion, lookup, range cursor,
   delete/rebalance, overflow records and transactional indexes in GUBID.
   Differentially test randomized workloads against a simple reference model,
   including reopen, corruption and large files.
5. **Records and structured API.** Typed values and nullable fields, schema
   catalog and constraints, numeric identifiers, graph traversal/indexes,
   prepared operations and transactions. Test graph mutations and indexes
   together against a reference model.
6. **SQL.** Lexer/parser, binding, planning, execution and diagnostics;
   incrementally specify types, expressions, DDL, DML, joins, aggregates,
   indexes, constraints and transactions. Measure and document SQLite
   compatibility and deviations rather than claiming unrestricted parity.
7. **Interchange and migration.** Stream SQLite import/export through a
   separately licensed SQLite binding or external tool; define mappings for
   NULL, blobs, integers, floats, text, schema, constraints and unsupported
   features. Import into a new destination transactionally, validate counts,
   IDs, ordered edges and canonical semantic snapshots, and support rollback.
   Never overwrite the source. Compare representative code-database workloads
   and only switch the compiler after explicit approval and recovery testing.
8. **Release readiness.** Benchmarks against SQLite on small and large graph
   workloads, memory and disk usage, random and sequential access; fuzzing,
   corrupt-input handling, fault injection, real Windows/macOS/Linux runs,
   upgrade/downgrade policy, documentation and reproducible packages.

Each milestone must include focused tests, format/API documentation and
explicitly marked limitations. Broaden useful standard-library operations
when their library is implemented; do not confuse a foundation with a
production-quality database or promise durability without evidence.
