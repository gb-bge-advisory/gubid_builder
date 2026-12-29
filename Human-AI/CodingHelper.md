# Coding GUBID through the helper

## Purpose

The coding helper is the API between an AI author and a GUBID code database.
It supplies structured operations and inspection rather than requiring an
agent to edit SQL tables or arrange human-oriented source files. Programs
contain numeric node IDs and ordered edges; intentions explain meaning to an
agent unfamiliar with the program. New code is kept in a GUBID database
directory (`store-init`); the same commands also work on a SQLite database.

## What works now

The Python API `gubid.helper.apply_batch(path, document)` and CLI
`python -m gubid graph-apply DB BATCH.json` apply versioned graph batches in
one SQLite transaction. Use `-` for a JSON batch on stdin. The helper allocates
IDs for aliases, creates nodes before resolving references so aliases may be
used before their definitions, applies operations and validates the final
view. Failure rolls back the batch. Aliases are local to the batch; returned
IDs identify the persistent nodes and edges.

For example, after `python -m gubid init program.sqlite`:

```python
from gubid.helper import apply_batch
from gubid.spec import NodeKind

batch = {
    "format": "gubid-graph-batch",
    "version": 1,
    "operations": [
        {"op": "node", "as": "answer", "kind": int(NodeKind.INTEGER_CONSTANT),
         "value": 42, "intention": "The example's answer."},
        {"op": "edge", "source": 0, "target": "answer", "kind": 1, "position": 0},
    ],
}
preview = apply_batch("program.sqlite", batch, preview=True)
result = apply_batch("program.sqlite", batch)
print(result["aliases"]["answer"])
```

Preview executes the same checks and rolls back; its IDs are provisional and
not reserved. A later apply may see changed data or allocate different IDs.
`max_operations` bounds top-level operations, not nested expansion, bytes,
memory or runtime. The default draft profile checks structural constraints,
not complete semantics. An executable or library profile with `semantic=true`
also invokes current compiler-subset validation; it is not a full language
specification or link check.

The batch API supports lower-level node, edge and constant edits and
higher-level builders for functions, calls (including prototype-derived
`call_inferred`), return and loop ghosts, conditionals, loops, locals,
assignments, exceptions and scoped buffer/file cleanup. It also supports
intention, activation, import and export edits. These builders cover the
implemented subset, not every desired language feature. For operation fields,
ordering, examples and limitations, see
[Architecture.md: machine-oriented coding helper](Architecture.md#machine-oriented-coding-helper)
and `tests/test_helper.py`.
The function builder accepts `intention`, `result_intention`,
`return_argument_intention` and an `intention` on each argument entry, so
an agent can describe the interface when creating it.

`function-show DATABASE [FUNCTION_ID ...]` renders functions, everything they
call and the imported signatures as pseudocode, with intentions and the node ID
of each statement. Without IDs it shows all exports and the entry; `--export N`
selects by external ID and `--ids` adds `@ID` to every expression. The output is
a reading view, not an input language.

For reading, `node-inspect`/`nodes-inspect`, `nodes-search`, `edges`,
`graph-query-batch` and `function-inspect` expose IDs, intentions, references,
ordered edges and static function structure. Function inspection includes
intentions for each signature argument and return definition, and reports
function-contained and body-contained ghost definitions with their prototype
arguments and intentions. Containment scope alone does not classify the ghost
or validate its control-flow use. The Python `GraphReadSnapshot`
keeps multiple node/edge pages on one SQLite read snapshot. Each independent
CLI invocation has its own snapshot; cursors are not stable across arbitrary
concurrent edits. Within `graph-query-batch`,
`continue_from` can reference the zero-based index of an earlier page with the
same query filters. A completed chain returns empty pages rather than restarting;
all requested page sizes count toward the batch result limit.
`intention-graph` can combine local reachable information with
provided library metadata. Limits often bound counts, not all bytes, work or
memory; inspection is not proof of semantic correctness.

These commands also accept a GUBID database directory. There `graph-apply`,
`intention-set`, `library-id`, `library-export` and `library-bind` each commit
one database transaction, and `store-export` writes the program back to SQLite.
Platform and recovery limits are in
[DatabaseArchitecture.md](DatabaseArchitecture.md).

## Target

An agent should discover and understand unfamiliar code through structured,
bounded graph queries, clear intentions and function-level dependencies, then
author incrementally using typed, composable operations. It should be able
to introduce prototypes and implement them later, without deciding a file
layout or creation order. Function-specific return ghosts and loop-specific
break/continue ghosts should remain explicitly traceable. Improve builders,
type/scope diagnostics, validation and inspection together as features mature.

Eventually the coding database itself must be implemented in GUBID and
optimized for code editing and understanding. Migration, transactions,
recovery and indexes must meet the roadmap gates before any approved SQLite
switch. A warning-oriented development compilation mode for unimplemented
prototypes, richer provenance and cross-function ghost transfer are
exploratory, not implemented guarantees. See [LanguageVision.md](LanguageVision.md),
[AutopilotRoadmap.md](AutopilotRoadmap.md), and [Progress.md](Progress.md).
