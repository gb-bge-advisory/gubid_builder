# Questions and proposals

The requirements are unfinished. Proposals below are starting points, not
decisions. Please write answers in the answer sections; unanswered questions
must not be treated as approved.

## 1. Product and first milestone

**Question:** What should the first useful end-to-end program do, and should
the first deliverable execute code or only create and inspect code databases?

**Proposal:** Start with a small integer program that returns a result, after
the structural model and references are agreed. Keep the current database
prototype explicitly non-executing.

**Answer:**

## 2. Database and interchange

**Question:** Must the code database be a particular engine? How should code
be exchanged, versioned in Git, and merged by concurrent agents?

**Proposal:** Use SQLite for the first local prototype because it is portable
and requires no database server. Define a deterministic export/import format
and conflict-aware merge later; do not treat a binary database as an adequate
merge strategy.

**Answer:**

## 3. IDs and built-ins

**Question:** What are the ID domain, allocation strategy, and protected
ranges for built-in types and functions? Are IDs stable across programs,
imports, and versions? Are built-ins stored in each database?

**Proposal:** Use positive integer node IDs and zero as the root-parent
sentinel in the prototype. Defer allocation, protected ranges, and built-in
number assignments until a versioned registry is specified.

**Answer:**

## 4. Containment versus references

**Question:** A raw node has one parent, but a function or type can be used
many times. How should a call refer to an existing function, a variable use
refer to its definition, and a type occurrence refer to a built-in type?

**Proposal:** Keep `Parent` for ownership/order and add explicit, typed
reference edges between IDs. This would make the full program a graph while
its containment remains a tree or forest. The precise representation and
whether built-ins need stored nodes require agreement.

**Answer:**

## 5. Node kinds and schema evolution

**Question:** Which numeric node-kind IDs are stable, and how are their
allowed children, arity, ordering, and version changes specified?

**Proposal:** Maintain a versioned machine-readable kind registry and
validation rules. Do not assign kind IDs before the model is agreed.

**Answer:**

## 6. Roots, entry point, and libraries

**Question:** What top-level node kinds are allowed? Is an entry function
mandatory for libraries and incomplete drafts? Can a program have multiple
entry points or exported data?

**Proposal:** Support a nullable entry point while editing, check it before
building an executable, and keep exported functions explicit. Define separate
validation profiles for drafts, executables, and libraries.

**Answer:**

## 7. Ordering and activation

**Question:** Must sibling order values be unique? Are negative or fractional
values allowed? How does activation of a parent affect descendants and
references to them? Can inactive nodes have invalid structure?

**Proposal:** Use integer order values, permit gaps, and offer an atomic
renumbering helper once tie and concurrency behavior are settled. Do not infer
activation semantics in the structural prototype.

**Answer:**

## 8. Constants and basic types

**Question:** Which initial types and constant tables are required? What are
the integer widths, overflow behavior, float semantics, string encoding, date
representation, and treatment of null?

**Proposal:** Specify a small portable core first, with typed constant tables
keyed by raw node ID and explicit encoding and arithmetic rules.

**Answer:**

## 9. Variables, assignment, and scope

**Question:** Is a variable node a declaration, a reference, or both? How are
initialization, mutability, shadowing, lifetime, and scope determined? Can
assignment target arguments and structure fields?

**Proposal:** Distinguish declaration/definition from references and validate
scope and definite initialization before compilation.

**Answer:**

## 10. Arguments, returns, and function calls

**Question:** How are definition/value pairs represented without copying
definition nodes? Does a call have a return list, as one section suggests, or
only a function and argument list? How are multiple returns consumed?

**Proposal:** Use reference edges to definitions and specify an unambiguous
call/result model before building a compiler.

**Answer:**

## 11. Ghost functions and control flow

**Question:** What is the exact control-flow effect of calling return, break,
or continue ghost functions? Where are they in scope? Does a return bypass
finally blocks, and are control-flow built-ins lazy?

**Proposal:** Model control-flow effects explicitly, enforce lexical scope,
and define lazy block/condition evaluation in the language specification.

**Answer:**

## 12. Errors and exceptions

**Question:** What can be thrown or caught? How are errors represented, and
what happens when a catch or finally block itself fails?

**Proposal:** Specify typed errors and unwinding semantics before implementing
`TryCatchFinally`.

**Answer:**

## 13. Pointers and memory

**Question:** Are pointers raw or managed? What are their lifetime, aliasing,
nullability, arithmetic, ownership, and safety rules? How will they work on
WebAssembly?

**Proposal:** Defer pointer execution until an explicit, portable memory model
is decided; the structural design can still represent pointer-related nodes.

**Answer:**

## 14. Union and structure types

**Question:** Are unions tagged runtime values, compile-time alternatives, or
overload constraints? How are structure fields identified, laid out, and
accessed without names?

**Proposal:** Separate type-system alternatives from runtime representation
and define field identity and layout explicitly.

**Answer:**

## 15. External integration

**Question:** What does the unfinished top-level `External` item mean? How are
foreign functions, libraries, dependencies, and ABI names represented while
GUBID entities have no names?

**Proposal:** Use IDs internally and explicitly defined external linkage
metadata only at boundaries, subject to your approval.

**Answer:**

## 16. Helper, knowledge graph, and agent workflow

**Question:** What operations should the coding helper expose first? Should
the knowledge graph describe the language, each program, or both? What
permissions and audit history should agents have?

**Proposal:** Maintain a curated language knowledge graph now; later derive a
separate program graph from database snapshots. Start with read-only
inspection and validation, then add transactional edits and provenance.

**Answer:**

## 17. Portability, optimization, and licensing

**Question:** Which operating systems, architectures, and optimization goals
have priority? Are specific licenses or compiler backends acceptable? What
runtime dependencies may be distributed commercially?

**Proposal:** Target Linux, Windows, and macOS with a portable intermediate
representation; evaluate backends and every dependency's license before
adoption. Treat WebAssembly as a later target.

**Answer:**

## 18. Concurrency and trust

**Question:** Can multiple agents edit the same database simultaneously?
Should all code be considered untrusted, and what execution isolation and
resource limits are required?

**Proposal:** Use atomic transactions and validation; design explicit
concurrency and sandboxing policies before executing generated programs.

**Answer:**
