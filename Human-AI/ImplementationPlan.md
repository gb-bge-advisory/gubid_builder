# Implementation plan

## Current progress

- The user approved SQLite for the prototype, typed references, an initial
  integer program, draft/executable/library validation profiles, and a
  versioned node-kind registry. Ordering on edges is being explored.
- The version-3 prototype supports ordered edges, structural profiles,
  version-1/2 migration, integer constants and deterministic JSON interchange.
- A provisional int64/Add subset generates C99; the example runs after C
  compilation and reports overflow as an unhandled runtime error. See
  `IntegerSubset.md`.
- The user chose typed exceptions and requested specialized numeric and
  object memory. See `ErrorHandling.md` and `MemoryArchitecture.md`.

## Next steps

1. **Broaden executable semantics.** Add user functions, more expressions and
   types, full semantic validation and portable C lowering incrementally.
   Define registry evolution and compatibility before treating provisional IDs
   as stable.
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
6. **Productionize and optimize.** Evaluate portable backends and licenses,
   test Windows, macOS and Linux, measure optimizations, harden untrusted-input
   handling and later target WebAssembly.

Maintain the skill, knowledge graph, architecture and tests with every change.
Do not add complex concurrency or conflict management without a real need.
