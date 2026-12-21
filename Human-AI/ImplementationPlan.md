# Implementation plan

## Current progress

- The user approved SQLite for the prototype, typed references, an initial
  integer program, draft/executable/library validation profiles, and a
  versioned node-kind registry. Ordering on edges is being explored.
- The version-6 prototype supports ordered edges, structural profiles,
  version-1 through version-5 migration, integer/text constants, deterministic JSON interchange,
  and numeric library export/import mappings.
- A provisional int64/Add subset supports user functions with int64 arguments and
  generates C99; the example reports overflow as an unhandled runtime error.
  Build data and uniquely named test executables go in separate directories.
  See `IntegerSubset.md`.
- The prototype implements type-only hierarchical exceptions, catches and
  finally expressions; the user requested specialized numeric and object
  memory. See `ErrorHandling.md` and `MemoryArchitecture.md`.
- Shared or static libraries can export zero-argument int64 functions; callers bind
  external IDs to local IDs. `Libraries.md` describes the manifest and limits.
- The installable Python CLI bundles provisional int64, text-file, byte and
  binary-file libraries;
  builds discover, compile and cache required standard libraries automatically.
  `Distribution.md` describes toolchain requirements and version pinning.
- Database foundations and a phased roadmap are in `DatabaseArchitecture.md`.
  Bytes and whole-file/range I/O are implemented; the database engine itself,
  SQL, transactions, durability and migration are not.
- The helper can inspect node intention graphs and resolve explicitly supplied
  library metadata; GUBID-built libraries embed reachable public-function
  graphs. See `Intentions.md` for disclosure, native-library and dependency limits.

## Next steps

1. **Advance database foundations.** Follow the acceptance-gated milestones in
   `DatabaseArchitecture.md`, starting with necessary language and portable
   storage primitives. Keep SQLite as the code database until migration is
   explicitly approved and proven.
2. **Broaden executable semantics.** Add library-function arguments and recursion,
   more expressions and types, full semantic validation and portable C lowering incrementally.
   Define registry evolution and compatibility before treating provisional IDs
   as stable.
   Extend libraries to support the resulting signatures, compatibility/version
   management and library dependencies when those semantics are specified.
3. **Extend typed exceptions.** Design payloads and general resource cleanup,
   future control-flow interactions, and user-library ABI propagation.
4. **Implement the editing helper.** Add atomic node/edge updates, graph
   queries, kind-aware diagnostics, and order shifting after tie and scope
   rules are decided. Keep concurrency simple; do not build merge/conflict
   management now.
5. **Extend file I/O.** Add streaming and richer path/metadata support as
   specified, and validate actual Windows and macOS execution. See `FileIO.md`.
6. **Expand the language.** Specify and implement control flow, structures,
   unions, a multi-return/yield function type, specialized pointer families
   and external bindings incrementally, with focused examples and tests. The
   memory model needs further decisions before pointer execution.
7. **Productionize and optimize.** Develop versioned releases and a reliable
   upgrade policy; pursue a self-hosted compiler later. Evaluate portable backends and licenses,
   test Windows, macOS and Linux, measure optimizations, harden untrusted-input
   handling and later target WebAssembly.

Maintain the skill, knowledge graph, architecture and tests with every change.
Do not add complex concurrency or conflict management without a real need.
Build broad, useful standard libraries rather than only the subset required by
the current database milestone; continue incrementally unless user input is
needed.
