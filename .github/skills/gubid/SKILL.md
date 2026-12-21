---
name: gubid
description: Work on the GUBID machine-authored language and its code database, helper, and compiler.
---

# GUBID development

Read `Requirements/MainRequirement.md`, `Human-AI/Questions.md`,
`Human-AI/Architecture.md`, and `Human-AI/ImplementationPlan.md` before
changing the language. Requirements are unfinished; questions and
architecture proposals are not approved decisions.

## Language requirements currently stated

- Programs are machine-authored databases, not human-oriented source files.
  Program entities have IDs rather than string names. The database and tooling
  can have descriptive column names and documentation.
- Metadata records an entry function ID and externally visible function IDs.
  The detailed distinction between executable, library and draft is open.
- The raw code table contains an ID, numeric node kind, parent, sibling order,
  intention text and activation flag. A raw node is one table row.
- A node's parent defines containment; children within a block execute in
  ascending order. How ties and inactive descendants behave is open.
- Intention is a description attached to a node, distinct from deactivation.
  A requested early helper feature is shifting sibling order values to make
  room for insertions; its exact behavior is open.
- Constants are to be stored in type-specific tables keyed by raw node ID.
- Built-in types and functions have toolchain-known IDs with large protected
  ranges; the actual IDs and ranges and whether built-ins are stored are not
  decided.
- Operations are functions, not operators. Proposed built-ins include
  evaluation, conditional and loop control, exception handling, Boolean
  operations, comparisons and arithmetic. Their precise semantics are open.
- Preserve portability across major desktop operating systems, aim for
  WebAssembly later, and use technologies compatible with free and commercial
  use. Object-oriented programming is out of scope for now.

## Described node shapes

The following captures the current draft, not a complete or internally
consistent grammar. Shared definitions cannot be represented simply by
reparenting a single node; the reference model remains an open question.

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
- A function call is described as containing a function definition and an
  argument list, while another passage also mentions a return list on every
  call; resolve this discrepancy rather than assuming either interpretation.
  Structures are suggested, but not specified.
- The draft describes `EvaluateBool`, `IfThenElse`, `For`, `While`, and
  `TryCatchFinaly` as functions. Conditions, lazy blocks, return/break/continue
  ghost functions, exception behavior, evaluation order and types still need
  precise semantics. Arithmetic and comparison are also functions.
- The document's final top-level `External` item is incomplete. Do not infer
  a complete set of allowed root kinds from it.

## Current implementation

The Python/SQLite prototype is only a structural experiment. It does not
compile or execute GUBID and does not implement references, constant tables,
built-in IDs, semantic validation or a full editing helper. See
`Human-AI/Architecture.md` for its precise validation scope. Run
`python -m unittest discover -s tests` for its tests.

When changing a feature or decision, update the requirements/decision record,
this skill, `knowledge/language-graph.json`, architecture and relevant tests
together. Never present an unanswered proposal as an established language
rule. Keep the graph's descriptive strings separate from program entity IDs.
