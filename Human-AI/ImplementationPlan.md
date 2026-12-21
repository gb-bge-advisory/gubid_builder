# Implementation plan

## Current progress

- The user approved SQLite for the prototype, typed references, an initial
  integer program, draft/executable/library validation profiles, and a
  versioned node-kind registry. Ordering on edges is being explored.
- The version-5 prototype supports ordered edges, structural profiles,
  version-1/2/3/4 migration, integer constants, deterministic JSON interchange,
  and numeric library export/import mappings.
- A provisional int64/Add subset supports no-argument user functions and
  generates C99; the example reports overflow as an unhandled runtime error.
  Build data and uniquely named test executables go in separate directories.
  See `IntegerSubset.md`.
- The user chose typed exceptions and requested specialized numeric and
  object memory. See `ErrorHandling.md` and `MemoryArchitecture.md`.
- Static libraries can export zero-argument int64 functions; callers bind
  external IDs to local IDs. `Libraries.md` describes the manifest and limits.
- The installable Python CLI bundles a provisional int64 standard library;
  builds discover, compile and cache required standard libraries automatically.
  `Distribution.md` describes toolchain requirements and version pinning.

## Next steps

1. **Broaden executable semantics.** Add user-function arguments and recursion,
   more expressions and types, full semantic validation and portable C lowering incrementally.
   Define registry evolution and compatibility before treating provisional IDs
   as stable.
   Extend libraries to support the resulting signatures, compatibility/version
   management and library dependencies when those semantics are specified.
2. **Implement typed exceptions.** Specify the approved exception-node shapes,
   cleanup and unwinding semantics, then implement catching and propagation.
   The current overflow path is unhandled only.
3. **Implement the editing helper.** Add atomic node/edge updates, graph
   queries, kind-aware diagnostics, and order shifting after tie and scope
   rules are decided. Keep concurrency simple; do not build merge/conflict
   management now.
4. **Add file I/O.** Specify portable text encoding, errors, path behavior and
   interfaces before implementing read/write text functions.
5. **Expand the language.** Specify and implement control flow, structures,
   unions, a multi-return/yield function type, specialized pointer families
   and external bindings incrementally, with focused examples and tests. The
   memory model needs further decisions before pointer execution.
6. **Productionize and optimize.** Develop versioned releases and a reliable
   upgrade policy; pursue a self-hosted compiler later. Evaluate portable backends and licenses,
   test Windows, macOS and Linux, measure optimizations, harden untrusted-input
   handling and later target WebAssembly.

Maintain the skill, knowledge graph, architecture and tests with every change.
Do not add complex concurrency or conflict management without a real need.
