---
name: gubid
description: Work on the GUBID machine-authored language and its code database, helper, and compiler.
---

# GUBID development

Read `Requirements/MainRequirement.md`, `Human-AI/Questions.md`,
`Human-AI/FirstProgram.md`, `Human-AI/ErrorHandling.md`,
`Human-AI/MemoryModels.md`, `Human-AI/Architecture.md`, and
`Human-AI/ImplementationPlan.md`, and `Human-AI/DatabaseArchitecture.md`
before changing the language. User answers
record approved directions and supersede conflicting earlier proposals.
Requirements remain unfinished; unanswered questions and new proposals are
not approved decisions.

## Language requirements currently stated

- Programs are machine-authored databases, not human-oriented source files.
  Program entities have IDs rather than string names. The database and tooling
  can have descriptive column names and documentation.
- Metadata records an entry function ID and externally visible function IDs.
  Drafts and libraries may omit an entry; executables require one.
- A raw node has an ID, numeric node kind, intention text and activation flag.
  The original draft puts parent and order on nodes; the user approved typed
  reference edges and suggested replacing parents with edges ordered per
  relationship. The version-6 prototype explores that representation.
- Children within a block execute in ascending order. How ordering ties,
  shared containment, scopes and inactive descendants behave is open.
- Intention is a description attached to a node, distinct from deactivation.
  Main parts should explain what, why and how when known; do not invent why
  or overwrite authored text. Published libraries disclose reachable private
  intentions as well as public ones: see `Human-AI/Intentions.md`.
  A requested early helper feature is shifting sibling order values to make
  room for insertions; its exact behavior is open.
- Constants are to be stored in type-specific tables keyed by raw node ID.
- Built-in types and functions have toolchain-known IDs and protected ranges.
  `gubid/data/node-kinds.json` assigns provisional node-kind and built-in IDs;
  long-term identity and registry evolution remain open.
- Operations are functions, not operators. Proposed built-ins include
  evaluation, conditional and loop control, exception handling, Boolean
  operations, comparisons and arithmetic. Their precise semantics are open.
- Signed 64-bit addition raises on overflow. The initial C backend propagates
  overflow as a catchable typed exception and reports it if uncaught.
  At least two specialized memory/pointer families are intended: numeric
  buffers and complex objects. Their precise semantics remain open.
- Preserve portability across major desktop operating systems, aim for
  WebAssembly later, and use technologies compatible with free and commercial
  use. Object-oriented programming is out of scope for now.
- When building or enhancing a standard library, pursue classic useful
  operations broadly, not just immediate database needs. Continue incremental
  implementation unless a genuine user decision is needed.
- Backward compatibility is not required unless the user changes that direction;
  breaking changes are permitted, but the resulting implementation must work.
- The database goal is a GUBID engine with its own format, SQLite import/export,
  and both SQL and numeric-ID/graph APIs. Do not replace the existing SQLite
  code database until the migration is validated and explicitly approved.

## Described node shapes

The following captures the current draft, not a complete grammar. Typed
references are approved in principle; edge roles and exact semantics remain
open.

- A unioned type has one or more type children. A block has ordered children.
- A variable has a type child. A variable definition contains a variable;
  its position affects scope. Assignment has a variable at order 0 and a
  function call, variable, or constant value at order 1.
- A pointer has a pointed-to type child, potentially another pointer; pointer
  definition and assignment follow the analogous variable pattern.
- An argument definition and a return definition each contain a type, which
  can be a union. An argument or return contains its definition and a value.
  Definition lists and value lists contain their corresponding entries; an
  argument or return list can be empty.
- A prototype contains a return definitions list followed by an argument
  definitions list. A ghost function contains a prototype and is implemented
  by the toolchain. A function definition contains a prototype, an execution
  block and a return ghost function.
- A function call has exactly two children: a function and an argument list,
  and produces a value. A return ghost terminates its function and returns
  its supplied value. The user also requested a separate multi-return function
  type with a yield ghost; its details remain open. The user
  describes structures as fixed-size, typed indexed elements with built-in
  get/set operations; their detailed representation is not specified.
- The draft describes `EvaluateBool`, `IfThenElse`, `For`, `While`, and
  `TryCatchFinaly` as functions. Conditions, lazy blocks, return/break/continue
  ghost functions, exception behavior, evaluation order and types still need
  precise semantics. Arithmetic and comparison are also functions.
- GUBID libraries declare a numeric library ID and public external function
  IDs; callers bind each `(library ID, external ID)` to a local node ID.
  The user-library ABI supports int64/text/bytes parameters and results with
  build-time manifest signature checks and transitive dependencies. Built-in
  exceptions propagate across libraries; user-defined identities do not yet.
  Foreign-library linkage and general ABI semantics remain open. Do not infer
  a complete set of allowed root kinds.

## Current implementation

The Python/SQLite prototype supports version-6 edges, int64/text constants,
structural profiles, migration, JSON interchange, and C99 generation for a
narrow int64/text/bytes subset with non-recursive user calls, scoped initialized
locals, if/while, loop ghosts, typed catches, finally expressions and scoped
cleanup on exits and errors. Cleanup blocks cannot initiate control transfer.
Bundled text-file operations support UTF-8, create-only
and atomic replacement; bundled byte and binary-file operations are described
in `Human-AI/BinaryData.md`. Bundle 5 adds interim checked mutable int64
buffers and positioned file handles, described in
`Human-AI/MemoryArchitecture.md` and `Human-AI/FileIO.md`. The database engine
and durability remain future work.
Build data belongs in `build/compiled-data/` and uniquely named test
executables in `build/test-versions/`; use `python -m gubid build` and do not
overwrite earlier versions. Exceptions have types and hierarchies but no payloads;
pointer execution and a full editing helper
are not implemented. The numeric handle API does not implement a final pointer
type or object-reference family. Shared and static GUBID libraries and local bindings are
implemented for this subset; see `Human-AI/Libraries.md`. See
`Human-AI/Distribution.md` for the installed CLI, bundled standard library,
and pinned standard import origins; see `Human-AI/FileIO.md` for I/O behavior
and limitations. See
`Human-AI/IntegerSubset.md` for the supported grammar,
`Human-AI/MemoryArchitecture.md` for proposed numeric and object pointer
families, and `Human-AI/Architecture.md` for validation scope. Run
`python -m unittest discover -s tests` for its tests.

When changing a feature or decision, update the requirements/decision record,
this skill, `knowledge/language-graph.json`, architecture and relevant tests
together. Never present an unanswered proposal as an established language
rule. Keep the graph's descriptive strings separate from program entity IDs.
