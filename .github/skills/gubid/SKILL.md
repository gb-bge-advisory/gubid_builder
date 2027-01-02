---
name: gubid
description: Work on the GUBID machine-authored language and its code database, helper, and compiler.
---

# GUBID development

GUBID is written by AIs only, with GUBID helpers only: read with
`function-show`, change with the text form (`text-apply`), `graph-apply` or
`edit`. Never hand-write a program file or script around a missing helper:
build the helper (`AGENTS.md`, First principles).

To read, write or change a GUBID *program* (not GUBID itself), read only
`Human-AI/AuthoringGuide.md`. The rest of this skill is for developing GUBID.

Read `Requirements/MainRequirement.md`, `Human-AI/LanguageVision.md`,
`Human-AI/CodingHelper.md`, `Human-AI/Questions.md`,
`Human-AI/FirstProgram.md`, `Human-AI/ErrorHandling.md`,
`Human-AI/MemoryModels.md`, `Human-AI/Architecture.md` and
`Human-AI/DatabaseArchitecture.md` before changing the language. User answers
record approved directions and supersede conflicting earlier proposals.
Requirements remain unfinished; unanswered questions and new proposals are not
approved decisions.

Follow `Human-AI/AutopilotRoadmap.md`, and update `Human-AI/Progress.md` before
every project commit (append new table entries at the bottom). Follow
`Human-AI/SessionGuide.md` for the autopilot inbox and question/answer files.

## Language requirements

- Programs are machine-authored databases, not human-oriented source files.
  Entities have numeric IDs, not string names; database columns, tooling and
  documentation may be descriptive.
- The target is that an AI writes and enhances large programs better than in a
  language made for humans. Optimize for generated-program performance and for
  AI understanding and incremental authoring, not source syntax. Propose
  language enhancements when the representation obstructs AI authoring.
- Intentions are required throughout: functions, inner functions, parameters,
  returns, variables and imports. They explain what, why and how when known; do
  not invent why or overwrite authored text. Code must be understandable from
  the database and helpers alone. Published libraries disclose reachable
  private intentions (`Human-AI/Intentions.md`).
- Operations are functions, not operators, including conditions, loops and
  exception handling. Signed 64-bit addition raises a typed overflow error.
- Ghost functions are scoped control transfers (a function's return, a loop's
  break and continue). Keep their explicit identity. Forward calls and unordered
  definitions must work. A development build mode for unimplemented prototypes
  and passing ghosts between functions are exploratory, not approved.
- At least two specialized memory families are intended: numeric buffers and
  complex objects. Specialized types are welcome only for a real long-term
  benefit.
- Constants live in type-specific tables keyed by node ID. Built-in types and
  functions have toolchain-known IDs (`gubid/data/node-kinds.json`).
- Metadata records an entry function ID and externally visible function IDs.
  Libraries may omit an entry; executables require one. A library call binds
  `(library ID, external ID)` to a local node ID.
- Preserve portability across desktop systems, aim for WebAssembly later, use
  technology compatible with free and commercial use. No object-oriented
  programming for now. Backward compatibility is not required; breaking changes
  are allowed but must work.
- When building a standard library, cover the classic useful operations.
- The database goal is a GUBID engine with its own format and SQLite import and
  export, with a structured numeric-ID and graph interface (SQL optional).
  The user approved the switch on 2026-12-29: new code is kept in a GUBID
  database directory; SQLite is the interchange format and test oracle.

## Described node shapes

A draft, not a complete grammar. Typed references are approved in principle;
edge roles and exact semantics remain open.

- A node has an ID, numeric kind, intention and activation flag. Relations are
  typed edges ordered per relationship. A block's children execute in ascending
  order; ties, sharing and inactive descendants are open.
- A unioned type has one or more type children.
- A variable has a type child. A variable definition contains a variable; its
  position affects scope. Assignment has a variable at order 0 and a call,
  variable or constant value at order 1.
- A pointer has a pointed-to type; pointer definition and assignment follow the
  variable pattern.
- Argument and return definitions contain a type (possibly a union). An argument
  or return contains its definition and a value. Lists can be empty.
- A prototype contains a return definition list, then an argument definition
  list. A ghost function contains a prototype and is implemented by the
  toolchain. A function definition contains a prototype, an execution block and
  a return ghost.
- A call has exactly two children: a function and an argument list. A
  multi-return function type with a yield ghost is requested; details are open.
- `EvaluateBool`, `IfThenElse`, `For`, `While` and `TryCatchFinaly` are drafted
  as functions.

## Current implementation

The Python/SQLite prototype uses schema 7 and compiles a subset to C99:
int64, text and bytes, checked arithmetic, Boolean and bit operations,
recursion (unchecked native stack), locals, if/while/for, typed exceptions,
`require` checks and try/catch/finally, scoped cleanup, aggregates, buffer and file handles, and
shared or static GUBID libraries. Registry versions and exact grammar:
`Human-AI/IntegerSubset.md`, `Aggregates.md`, `ErrorHandling.md`,
`Libraries.md`, `HandleLibraryABI.md`, `MemoryArchitecture.md`, `FileIO.md`,
`BinaryData.md`. Library operations: `Human-AI/LibraryReference.md`.

## Using the helper

- `python -m gubid --help` lists commands. Read code with
  `function-show DATABASE [FUNCTION_ID ...]` (readable pseudocode with intentions
  and statement node IDs; `--export N`, `--ids` for every expression ID).
  Inspect with `node-inspect`,
  `nodes-inspect`, `nodes-search`, `edges`, `graph-query-batch`,
  `function-inspect` and `intention-graph`; edit with `graph-apply` (atomic,
  `--preview` to roll back). Operations and fields: `Human-AI/Architecture.md`.
- Builders cover functions, locals, control flow, calls (`call_inferred`,
  `checked_call`), unary and binary operations, aggregates, `buffer_scope`,
  `file_scope`, `ensure_builtins`, activation, edge moves, library bindings.
- Keep new code in a GUBID database directory: `store-init DIRECTORY` creates an
  empty one, `store-create SOURCE DIRECTORY` imports SQLite and
  `store-export DIRECTORY NEW.sqlite` writes it back. Read, build and authoring
  commands (`graph-apply`, `intention-set`, `library-id`, `library-export`,
  `library-bind`, `library-info`, `function-show`) accept it; `store-check DIRECTORY` verifies it.
- To build a program that is still being written, leave missing function bodies
  empty and use `build --allow-unimplemented` (graph batches:
  `"allow_unimplemented":true` with semantic executable validation).
- Check intentions with `intention-gaps DATABASE`. Set a function's parameter
  and return intentions with
  `{"op":"signature_intentions","function":ID,"parameters":[...],"result":"..."}`.
- A library build writes the C header `build/test-versions/NAME.h` (signatures,
  intentions, error codes) and, when shared, the dependencies beside the library.
- When a way to inspect or change code is missing, add it to the helper instead
  of writing a one-off script.

## Authoring libraries

Read a database with `gubid find`, `gubid outline`, `gubid uses`, `gubid calls`
(call tree) and `gubid flow` (lines that touch a variable), then
`gubid function-show` only what you need. Make small changes with `gubid create`,
`gubid add BLOCK "statement"` and `gubid remove STATEMENT`, or with
`add`, `before`/`after`/`into`/`else STATEMENT`, `replace STATEMENT`,
`condition STATEMENT value`, `value STATEMENT expression`,
`field TYPE.name: type = value`, `result fN type` and
`parameter fN name: type = value` or `parameter fN remove pM` steps in one
`gubid text-apply` text (`Human-AI/AuthoringGuide.md`). One text can carry a
whole change request: new parameters and fields together with the code that uses
them. Write a text in the order
you think: `here NAME` marks a place filled later by `more NAME`, `more FUNCTION`
comes back to a function, and one text may edit the same block several times
(numbers always mean the listing you read). The answer's `aliases` give the
number of every variable the text declared (`main.total: 1000027`): use `v1000027`
in later texts without reading the function again. `min`, `max`, `trim`, `find`,
`substring`, `starts_with`, `ends_with` and `text_length` work without any
declaration. Follow the size rules in `Human-AI/CodingInGubid.md`. `gubid text-render`
writes a whole program as text (to read or review it). The libraries and
programs in `libraries/` and `applications/` are committed as that `.gub` text:
build a database with `gubid store-init` and `gubid text-apply`, change it with
helpers, then rewrite the file with
`gubid text-render DATABASE [--library MANIFEST]... > libraries/NAME.gub`
(run from the repository root; manifests are `build/compiled-data/...`, named as
the file's `use` lines). The committed JSON
programs (`gubid/data/stdlib`, `gubid/data/tools`) are the source: `gubid import`,
`gubid text-apply` (write and change functions as text) or `gubid graph-apply`
(`replace_body` rewrites a function, `delete_body` empties one before
`remove_node`), `gubid export`, then
`python3 scripts/make_bootstrap.py` (`Human-AI/SessionGuide.md`). After
changing a library, also run `scripts/generate_library_reference.py`.

## Build and test

```text
python3 scripts/run_tests.py --affected
python3 scripts/run_tests.py
python3 scripts/benchmark.py --nodes 100 1000
python3 -m gubid build DATABASE --name NEW-NAME
```

Build data goes in `build/compiled-data/`, executables in
`build/test-versions/`; never overwrite earlier builds. Record native Windows
validation as pending until the user reports a result.

When changing a feature or decision, update the decision record, this skill,
`knowledge/language-graph.json`, the design documents and tests together. Never
present an unanswered proposal as an established rule.
