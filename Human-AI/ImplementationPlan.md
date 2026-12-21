# Initial implementation plan

This plan is a draft; unanswered questions in `Questions.md` can change its
order and scope. The current prototype implements only the first structural
slice.

1. **Agree on the model.** Resolve containment versus references, ID
   allocation/built-ins, node kinds, roots, executable versus library metadata,
   and initial behavior. Record decisions and examples.
2. **Specify a versioned code database.** Define tables for nodes, metadata,
   references and typed constants, integrity rules, migration, transaction
   boundaries, deterministic interchange and conflict handling. Preserve
   arbitrary write order.
3. **Build the helper.** Provide atomic editing, ordered-child operations,
   inspection, reference traversal, structural diagnostics and provenance.
   Specify activation and order-shifting behavior before implementing them.
4. **Build semantic validation.** Add node-kind rules, type and scope checks,
   function signatures, built-ins and control-flow checks. Separate draft,
   executable and library validation.
5. **Implement a minimal executable subset.** After agreement, specify integer
   constants, function calls, return and arithmetic; lower to a documented IR
   and execute or compile a small example. Define overflow and errors first.
6. **Expand the language.** Add branching and loops, structures, unions,
   pointers, exceptions, external interfaces and other types only as their
   semantics and tests are agreed.
7. **Productionize and optimize.** Evaluate portable backends and their
   licenses, test native platforms, measure optimization on representative
   programs, harden untrusted-input handling, and plan WebAssembly.

At every stage, maintain the coding skill, architecture/decision records,
knowledge graph and helper alongside the implementation. Add tests for each
new invariant and run cross-platform checks when infrastructure exists.
