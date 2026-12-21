# Initial architecture

Status: exploratory. The source of requirements is
[`MainRequirement.md`](../Requirements/MainRequirement.md); the questions in
[`Questions.md`](Questions.md) take precedence over any unapproved proposal
here. No compiler or execution semantics are implemented yet.

## Goals and boundaries

GUBID is a machine-authored language whose program representation is a
database, not human-oriented source files. Program entities are identified by
IDs rather than names. A human-facing explanation, graph label, database
column name, or tooling command is not a name for a program entity.

Programs should eventually run on Windows, Linux and macOS, with WebAssembly
later. Optimization and machine understanding matter more than human source
syntax. Technologies and distributed products must permit free and commercial
use; review each dependency and distribution separately.

## Proposed components

```mermaid
flowchart LR
  Agent[Agent or client] --> Helper[Coding helper API]
  Helper --> DB[(Program code tables)]
  Helper --> Validator[Structural and semantic validator]
  DB --> Validator
  DB --> Index[Derived program graph and indexes]
  KB[Curated language knowledge graph] --> Helper
  KB --> Validator
  Validator --> Compiler[Compiler and optimizer]
  DB --> Compiler
  Compiler --> Native[Native targets]
  Compiler -. later .-> WASM[WebAssembly]
```

- **Code tables:** authoritative program data, including metadata, raw nodes,
  and eventually typed constants. An initial SQLite schema is an experiment,
  not a finalized file format.
- **Helper:** transaction-oriented access, discovery and explanation,
  inspection, validation, and eventually safe edits. The initial CLI only
  initializes and structurally validates a database.
- **Containment and references:** `parent_id` and `order` express containment;
  propose separate typed references for shared definitions and other
  non-containment relationships. Reference representation is not settled.
- **Knowledge graph:** `knowledge/language-graph.json` records curated
  requirements, concepts, proposals, and open questions; it is not program
  code. A future derived program graph must be rebuildable from code tables.
- **Compiler:** validate a coherent snapshot, lower to an explicitly specified
  intermediate representation, optimize without changing defined behavior,
  and emit target code. Backend choice and runtime model are open.
- **Agent guidance:** `.github/skills/gubid/SKILL.md` describes current
  requirements and boundaries. It must evolve alongside language changes.

## Initial prototype contract

Python's standard library and SQLite offer a small, serverless, cross-platform
experiment with no additional dependencies. This is not a decision on the
production implementation or a claim that all Python/SQLite distributions have
been reviewed for every commercial deployment.

`python -m gubid init PATH` creates a **new** database with a singleton metadata
row, a public-function ID list, and a raw-node table. `parent_id = 0` denotes a
root. Node IDs are positive integers; node-kind codes and order values are
integers. These are prototype choices, not a protected-ID allocation scheme.
Intentions are text; activation defaults to true. A null entry point permits
drafts, not necessarily valid executables. No constants, references, built-in
registry, or editing API are implemented.

`python -m gubid validate PATH` opens an existing database read-only and
checks only the current prototype schema version, missing containment
parents, containment cycles, and whether non-null entry/export IDs exist.
It does not check node kinds, activation semantics, type correctness, call
signatures, ordering ties, executable completeness, or safety. A successful
result **does not mean** the program is valid GUBID. Parent and metadata
references are checked after editing rather than enforced as foreign keys, so
nodes may be written in any order inside an editing transaction.

Database schema version 1 identifies this experiment only; migration,
compatibility, ID allocation, concurrent editing, and import/export are
future work. SQL database and tooling identifiers are not GUBID entity names.

## Key decisions and open items

| Topic | Current status |
| --- | --- |
| Database | SQLite selected for prototype only; production and interchange open. |
| Identity | Positive integer prototype IDs; ranges, allocation and cross-database identity open. |
| Graph | Containment forest implemented; typed references proposed, not implemented. |
| Language semantics | Requirements incomplete; no execution or compiler implemented. |
| Built-ins | Reserved ranges requested; actual ranges and IDs not assigned. |
| Portability | Prototype uses standard Python and SQLite APIs; cross-platform CI not yet run. |
| Knowledge | Curated graph is manually maintained, not an automatically complete specification. |
| Security | Prototype does not execute programs or provide a sandbox. |

## Maintenance rule

Whenever a language decision or feature changes, update the requirements or
record the decision, the agent skill, relevant graph nodes/edges, the
architecture and tests in the same change. Do not silently turn a proposal
into an approved requirement.
