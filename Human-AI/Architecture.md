# Initial architecture

The requirements in [`MainRequirement.md`](../Requirements/MainRequirement.md)
and the answers in [`Questions.md`](Questions.md), [FirstProgram.md](FirstProgram.md),
[ErrorHandling.md](ErrorHandling.md) and [MemoryModels.md](MemoryModels.md) describe the intended
language. Later answers supersede conflicting earlier proposals. Remaining
questions and experimental choices below are not finalized language rules.

## Direction and components

GUBID programs are machine-authored databases, with IDs rather than names for
program entities. Human-facing documentation, graph labels, tool commands and
database columns may use descriptive text. The first executable milestone is
a small integer program; text-file read/write functions follow it.

```mermaid
flowchart LR
  Agent[Agent or client] --> Helper[Coding helper]
  Helper --> DB[(SQLite code tables)]
  Helper --> Validator[Validator]
  DB --> Validator
  DB --> Graph[Derived program graph]
  KB[Language knowledge graph] --> Helper
  DB --> Export[Deterministic JSON interchange]
  Validator --> Compiler[Compiler and optimizer]
  DB --> Compiler
  Compiler --> Native[Native targets]
  Compiler -. later .-> WASM[WebAssembly]
```

SQLite is approved for the local prototype. Deterministic interchange is
implemented; automatic merge/conflict management is deliberately deferred.
A narrow C99 backend now handles the first integer program; the eventual full
backend and language semantics still need work. Review dependencies and
distribution licenses. Target major desktop systems, then WebAssembly.
The current backend supports direct and mutual recursion through local calls;
native stack exhaustion is unchecked and is not a catchable GUBID error.

The approved direction uses typed edges for shared references; the user also
proposed placing ordering on edges and possibly removing parent columns.
Versions 2 through 7 explore this idea: containment and reference edges are separate,
ordered per edge, and nodes have no parent column. It is an experiment, not a
final decision that all containment may be shared or that every context has
the same activation and scope.

## Prototype database version 7

`raw_nodes` stores `id`, numeric `kind`, `intention` and `activated`.
`metadata` holds a nullable entry ID, registry version, and library ID.
`public_functions` maps local node IDs to external IDs; `library_imports` maps
caller-local IDs to library/external IDs. Imports also record their external or
standard origin; standard imports
pin a bundle version so that an existing external library ID cannot silently
resolve to a bundled library. `integer_constants` stores int64
values keyed by node ID; `text_constants` stores Unicode text literals and
`bytes_constants` stores binary literals.
`edges` stores an internal edge ID, source, target, numeric kind and
integer position. Prototype edge kind 1 is containment and 2 is reference;
these are **not** assigned language node-kind or built-in IDs. Source 0 is a
virtual root for containment edges only, preserving version-1 root positions.
Positions can have gaps and ties; the edge ID provides a stable inspection
tie-breaker, **not** a defined execution order for ties. Sharing a child
between parents is structurally permitted. The final ownership, scope,
activation and root rules are open.

Endpoints are not SQL foreign keys: drafts can be written in arbitrary order.
The validator reports missing endpoints, constants without nodes and containment cycles; reference
cycles are allowed structurally. It checks metadata entry/export existence and
requires an entry ID for the executable profile. Draft and library profiles
do not require an entry ID. These profiles do not check entry/export kinds,
reachable code, node arity, scopes, type correctness, activation, ordering
ties, execution safety or complete program semantics. Passing does **not**
establish that a GUBID program is valid.

`python -m gubid init PATH` creates a new database without overwriting.
`validate PATH --profile draft|executable|library` checks one read-only
snapshot; `edges PATH SOURCE_ID` prints outgoing edges sorted by position then
edge ID (`SOURCE_ID` 0 inspects root edges). `migrate PATH` atomically upgrades
version-1 through version-6 prototype schemas in place, retaining metadata, node
contents, and edges; for version 1 it preserves each old parent and order,
including root order and unresolved references.
It refuses modified node schemas and dependent custom objects rather than
discarding them; back up valuable databases before migration.

`export PATH` writes canonical JSON to standard output; `import PATH JSON_PATH`
validates the interchange shape and database constraints, then creates a new
database without overwriting. The JSON is a versioned database snapshot,
including invalid/incomplete draft references; run validation separately.
It preserves edge IDs and all fields in the eight prototype tables. It is not a semantic
canonicalization across differently numbered programs, nor a merge system.
Version-2 through version-6 JSON snapshots import into version 7. Version-4
imports remain external; version-5 import origins and pins are preserved.
Missing library IDs or export IDs are not invented.
Other unsupported versions are rejected.

The prototype uses Python's standard library and SQLite. `example PATH`
creates a database returning 42, and `compile-c PATH` validates the supported
subset and emits portable C99. `build PATH --name NAME` puts generated C in
`build/compiled-data/` and a uniquely named test executable in
`build/test-versions/`, relative to the working directory. Existing versions
are not overwritten; failed builds may leave C source for inspection.
`--cc` selects the C compiler and `--windows` requires Windows PE output.
An external C compiler builds the executable;
it prints the result or reports an unhandled error. See
[IntegerSubset.md](IntegerSubset.md) for precise semantics and limitations.
Node-kind and built-in IDs in `gubid/data/node-kinds.json` are provisional;
new databases record registry version 22. Schema 1/2 migrations and version-2 JSON
imports have an unknown (`NULL`) registry version and cannot compile until
their node IDs and meanings are reviewed and the version is explicitly set.
Version-3 migration retains its recorded language version. Language versions
1 to 22 are supported; imported library functions require version 2,
user-function arguments require version 3, and byte values and their errors
require version 4. Scoped initialized locals, comparisons and statement-form
if/while require version 5; scoped cleanup requires version 6; checked
arithmetic beyond addition requires version 7; byte literals require version 8;
statement-form for loops require version 9; short-circuit Boolean operations
require version 10; bitwise int64 operations require version 11; checked-count
shifts and rotations require version 12; statement try/catch requires version 13;
fixed aggregate values require version 14, nested aggregates version 15,
typed checked buffer calls version 16, aggregate handle fields version 17,
checked immutable-byte copies version 18, checked positioned files version 19,
checked journal operations version 20, optional file handles version 21, and
the explicit handle-library ABI version 22; see
[IntegerSubset.md](IntegerSubset.md).
Full semantic rules, program graph indexes and editing APIs remain future work.

## Machine-oriented coding helper

`python -m gubid node-inspect DB NODE_ID` reports one SQLite node, its constant
values, entry/export/import bindings and immediate incoming and outgoing
edges from a single read snapshot. Byte values use hexadecimal. Outgoing edges
are ordered by position and ID; incoming edges by source, position and ID.
Self-edges appear in both lists. `--max-edges N` limits the combined list
length, rejecting excess results rather than truncating; it does not bound
constant size or total memory. This inspection neither traverses the graph
nor validates semantics. `python -m gubid nodes-inspect DB ID [ID ...]`
and `inspect_nodes` return a batch from one SQLite read snapshot, preserving
request order and duplicates. `--max-nodes` limits requests, including
duplicates; `--max-edges` applies per node. Missing nodes or excess edges
fail the batch. Results are materialized and these limits do not bound total
bytes. An empty Python batch returns immediately without opening the database.
The experimental `native-node-inspect` command
provides the same result from a recovered locked native catalog; see
`DatabaseArchitecture.md` for its platform and performance limitations.
`native-nodes-inspect` batches these views under one lock and one edge scan,
preserving order and duplicates with optional per-node edge and request limits.

`edges DB NODE_ID --page --max-edges N` and `native-edges` with the same
options return ordered pages instead of rejecting excess matches. N must be
between 1 and 2^63-2. The
`next_cursor` is the first unread key, or null; pass its components as
`--cursor` to continue. Outgoing cursors are position and signed edge ID;
incoming cursors are source ID, position and signed edge ID. Positions may
tie, including at the signed-int64 boundaries. Keep direction, node and kind
filter unchanged across pages. Each CLI page is a separate snapshot or lock;
concurrent edits can change results or cause skips or repeats. Native pages
validate and scan the whole graph on each request; page selection retains up
to N+1 matches plus the current decoded record. `--max-scanned-edges` limits consumed
edge records, not validation, prefetch, time or total memory.

Python callers needing a consistent SQLite view across node and edge pages
can use `with GraphReadSnapshot(path) as snapshot`, then call
`snapshot.nodes_page(...)` and `snapshot.edges_page(...)`. The read transaction
is pinned when the object is created and released on exit or `close()`;
continuation filters must still remain unchanged. A long-lived read transaction
can block writers in rollback-journal mode or delay WAL checkpointing. This
does not validate graph semantics or bound query work, bytes or snapshot lifetime.

For repeated native edge pages, `NativeGraphReadSnapshot` validates the
caller-locked native view once and builds bounded in-memory outgoing and
incoming indexes. It requires `max_nodes` and `max_edges`; callers must keep
the catalog locked and unchanged while relying on the view. This is not a
persistent adjacency index or a direct-native compiler; see
`DatabaseArchitecture.md` for memory, validation and platform limits.
Pass `include_nodes=True` to retain node summaries and use `nodes_page` in
the same snapshot; this increases memory use. With `include_edges=False`,
node-only snapshots do not retain adjacency indexes; `edges_page` is unavailable.
The edge scan and its `max_edges` limit still apply. `max_node_intention_bytes`
optionally limits the total UTF-8 length of retained intentions, not memory
or decoding. Its `max_scanned_nodes` limits
node summaries consumed during the in-memory search, including nonmatches.

`edges-batch DB REQUESTS --max-requests N --max-total-results M` executes
multiple pages in one SQLite snapshot. `native-edges-batch` uses one locked
native adjacency snapshot and additionally requires `--max-nodes` and
`--max-edges`. The request file, or `-` for stdin, has this shape:

```json
{"format":"gubid-edge-page-requests","version":1,"requests":[
  {"node_id":0,"max_results":10},
  {"node_id":42,"direction":"incoming","kind":1,"max_results":5,
   "cursor":[0,-1,7]}
]}
```

Direction defaults to outgoing; kind, inclusive cursor and `max_scanned_edges`
are optional. The scan budget counts adjacent edges from the cursor, including
nonmatching kinds and the first unread match; exceeding it fails the batch.
The SQLite `edges --page` command accepts the corresponding
`--max-scanned-edges` option; it is rejected without `--page`.
Results preserve request order and include the request, edges and next cursor.
Limits apply to request count and the sum of requested page sizes. Errors
produce no partial JSON. These limits do not bound input/output bytes, SQLite
query work or native graph validation and workspace memory.

`graph-query-batch` and `native-graph-query-batch` similarly combine node
search and edge pages in one snapshot. They use the same required limits and
native options as the edge-only commands. For example:

```json
{"format":"gubid-graph-query-requests","version":1,"requests":[
  {"type":"nodes","intention":"resource","max_results":10},
  {"type":"edges","node_id":42,"max_results":5}
]}
```

Node requests accept `lower`, `upper`, `kind`, `activated`, `intention`,
`max_results` and optional `max_scanned_nodes` as in `nodes-search`; edge requests use the edge-page fields
above. Results preserve request order and include the normalized request and
its page, with `next_lower` or `next_cursor`. Native batches retain node
summaries and, when an edge page is requested, adjacency indexes; node-only
batches still scan and limit edges. `--max-node-intention-bytes`
optionally bounds their aggregate UTF-8 intention lengths. Counts do not bound input,
output, per-record bytes, validation, total memory or execution time.
The edge scan budget bounds records consumed from a snapshot page, not SQLite
query work or native snapshot construction.

`nodes-search DB --max-results N` searches SQLite node summaries by optional
signed `--kind`, `--activated 0|1`, case-sensitive Unicode `--intention`
substring and half-open node ID range `--lower`/`--upper`. The result includes
`nodes` ordered by ID and `next_lower`, the first unread matching ID or null.
Pass it as `--lower` to continue. The limit must be positive, bounds results
rather than scan work or bytes, and never silently truncates. Each page uses
one SQLite snapshot, but separate pages are not a pinned snapshot and may
change under concurrent edits. Matching is literal, without normalization.
Both `nodes-search` and `native-nodes-search` accept `--max-scanned-nodes` to
limit consumed in-range matches and nonmatches, rejecting the first excess
record. SQLite applies kind and activation filtering after consumption when
this limit is set. The budget does not bound SQLite query work or prefetch,
native validation, total memory or time; see `DatabaseArchitecture.md` for
native recovery and performance limits.

The experimental `native-graph-apply` command accepts the same graph batch
format as `graph-apply`, staging it through an in-memory SQLite copy and
committing the changed records in one bounded native journal transaction.
Its full-catalog memory use, exact-journal recovery requirements and platform
limits are described in `DatabaseArchitecture.md`; it is not a backend switch.
`native-compile-c` similarly generates executable or library C through an
in-memory SQLite staging copy; it does not link the generated source.
`native-validate` exposes the same compiler-subset check as JSON without
emitting C, subject to the same recovery, platform and memory limits.
`native-function-inspect` provides the SQLite function-inspection view from
the same full-catalog staging bridge; it does not switch the compiler backend.
Both function-inspection commands accept `--max-nodes` to fail when the number
of distinct nodes looked up exceeds the limit, and `--max-edges` limits
distinct edge IDs read, even when an edge is revisited. Neither limit bounds
output bytes or the native staging copy.
`native-intention-graph` exposes the existing intention and dependency view
through full-catalog staging, with the same trusted-library and recovery limits.
Intention traversal queries only reachable SQLite nodes and outgoing edges;
native staging still copies the complete catalog first. Both
`intention-graph` and `native-intention-graph` accept `--max-nodes` and
`--max-edges` limits on the local reachable graph. These do not bound supplied
library metadata, output bytes, SQLite sorting or native staging memory.

`python -m gubid function-inspect DB FUNCTION_ID` returns JSON with the
function's ID-based signature, contained calls, intentions, activation and
imports. Each signature parameter and return includes its definition ID,
intention and referenced type IDs. It follows explicit calls to local functions and groups calls by
containing function; it is a static graph view, not a control-flow or
side-effect analysis. It queries only reached nodes. For published external
intention graphs, use `intention-graph` with the relevant `--library` files.
Each call also reports contained argument lists and their argument nodes in
edge-position/edge-ID order, including edge IDs, positions, definition
references and value children. Multiple or missing bindings are preserved as
arrays rather than interpreted as valid; this does not perform type checking
or define execution order for ties. Calls still require exactly one target.
Each function's `exception_constructs` also lists contained throws, catch
lists, catches, expression tries and statement-try calls, with activation,
intention, ordered reference IDs and ordered containment IDs. These raw
arrays and the ordered `edges` entries (ID, target, kind and signed position)
preserve missing or ambiguous draft edges; they do not prove exception
reachability, handler selection or valid exception semantics.
Each function's `value_constructs` similarly reports contained local-variable
definitions, variables, assignments, variable values and argument values,
with ordered raw edges. It preserves inactive and malformed draft constructs;
it does not resolve lexical scope, check types or determine data flow.
The `recursive_groups` array lists sorted strongly connected groups of local
function IDs, including a one-function group for a self-call. It describes
potential cycles in the inspected static graph, including inactive or
unreachable-at-runtime calls; it does not follow external implementations,
prove a cycle can execute, or validate the program. Function groups and IDs
are deterministically ordered, and large call graphs are traversed iteratively.

`python -m gubid edges DB NODE` returns outgoing edges in position and signed-ID
order; `--direction incoming` returns incoming edges in source, position and
signed-ID order. Node 0 is valid only for outgoing virtual-root edges. Optional
`--kind 1|2` filters edge kind and `--max-edges N` rejects excess matches instead
of truncating them. Queries use one SQLite read snapshot but do not validate the
entire graph. The Python `outgoing_edges` and `incoming_edges` APIs offer the
same filters and ordering.

`python -m gubid graph-apply DB BATCH.json` applies a JSON batch atomically;
use `-` instead of the filename to read standard input. Add `--preview` to
execute the same structural and optional semantic checks, then roll back and
return a result marked `"preview": true`. The SQLite database must still be
writable and the preview holds a write reservation while it runs. Returned
IDs are provisional, not reserved; later edits or concurrent writers can
change them or make a later application fail. This option applies to SQLite,
not `native-graph-apply`. `--max-operations N` rejects batches with more than
N top-level operations before opening the database. It does not bound input
bytes, nested arguments, generated records or memory; JSON is parsed first.
The native graph apply and preview commands support the same limit. Example:

```json
{
  "format": "gubid-graph-batch",
  "version": 1,
  "profile": "executable",
  "semantic": true,
  "operations": [
    {"op": "constant", "node": 1000019, "value": 22}
  ]
}
```

`node` operations require a numeric `kind` and either an explicit numeric `id`
or a transaction-local `as` alias for an automatically allocated ID. Optional
fields are `intention`, `activated` and `value` for a typed constant.
For byte constants, `value` is an even-length hexadecimal string.
`edge` operations require `source`, `target`, numeric `kind` (1 containment,
2 reference), and signed int64 `position`; source 0 denotes the virtual root.
Node references may use numeric IDs or aliases, even before their creating
operation. Aliases are temporary batch references, not program identifiers.
Nodes from `node`, `ensure_builtins`, `function`, `call`, `if`, `while`, `for`, `cleanup`, `try_statement`, `local`, `local_ref`,
`argument_ref`, `assign`, `binary`, `unary`, `return`, `exception_type`, `throw` and `try` are created before other operations, which then
execute in order.
The response contains the allocated node and edge IDs.
`{"op":"ensure_builtins","ids":[83,109]}` creates the requested known
built-in nodes if absent. For numeric and control functions it also creates
their argument-definition nodes; numeric definitions reference the int64
type, which is created if needed. Other requested built-ins are added
individually. Existing nodes must be active and have the expected kind and
outgoing shape; incompatible nodes fail the entire batch. The operation is
idempotent and reports newly created nodes and edges. It does not change the
recorded language version; semantic compilation still checks version support.
Native staging's touched-row budget counts the generated rows.
`{"op":"remove_edge","id":ID}` accepts any existing signed-int64 edge ID,
including zero and negative IDs imported from SQLite or native interchange.
`{"op":"update_edge","id":ID,...}` changes one or more of `source`,
`target`, `kind` and `position` while preserving the edge ID. Sources and
targets accept forward node aliases. As with insertion, the destination
source/position must not collide with another edge; root edges must be
containment edges. Final structural and optional compiler checks still apply.
`{"op":"move_edge","id":ID,"position":POSITION}` moves an existing signed-ID
edge within its current source, including the virtual root. Moving to a lower
position adds one to each other position in `[POSITION, old_position)`;
moving higher subtracts one from positions in `(old_position, POSITION]`.
Positions are not renumbered densely; other edge fields and IDs do not change,
and moving to the same position is a no-op. Existing ties anywhere on that
source reject the batch. The operation includes all edge kinds, remains atomic
with the batch, and does not define general language semantics for ties.
`{"op":"remove_node","node":ID}` deletes an existing non-reserved node and
its owned integer, text or byte constant row. It does not delete edges,
metadata, exports or imports: the completed batch must remove or redirect all
such references, or it rolls back. The node may be a batch alias, including
a forward alias. Result `nodes` and `aliases` report creations, even if a
subsequent operation in the same batch removes one.
`{"op":"remove_export","node":ID}` and
`{"op":"remove_import","node":ID}` remove existing public-function and
library-import bindings respectively, without deleting their node or edges.
They can be combined with `remove_node` in either order; absent bindings
reject the batch. Compiler-subset validation is optional and still needed
to detect uses incompatible with a removed binding.
`{"op":"library_id","value":123}` sets a positive library ID, and
`{"op":"export","node":ID,"external_id":7}` creates or updates an export
for an active function definition. The library ID must already be set earlier
in the batch or database, and external IDs must be positive and unique.
Function nodes can use forward aliases. These operations do not establish
complete function semantics; use the optional compiler-subset check.
`{"op":"import","node":ID,"library_id":123,"external_id":7}` binds an
existing non-reserved external-function node, including a forward alias.
`"standard":true` validates the bundled function and pins the current bundle;
otherwise this is an unresolved user-library binding. It rejects existing
bindings, requires a known language version and updates that version to the
current registry. Unlike `library-bind --standard` or `--manifest`, this
low-level operation does not generate a prototype or validate a user-library
manifest. Author the prototype separately and validate/link before use.

`{"op":"activation","node":1000001,"value":0}` deactivates an existing
node; value 1 reactivates it. The node may also be a batch-local alias,
including a forward alias. Only integer 0 and 1 are accepted. This edits
the stored flag without defining activation semantics; optional compiler
validation still rejects inactive nodes it reaches.

`{"op":"shift_edges","source":1000001,"start":5,"delta":10}`
atomically shifts every outgoing edge position at or above `start` by a
nonzero signed-int64 `delta`, preserving their relative order. Positive
shifts make space; negative shifts can close a gap.
The source can be an alias or the virtual root 0. Existing ties on that source,
unknown sources, int64 overflow and collisions with unshifted edges are
rejected; the entire batch rolls back. The response's `shifts` array reports
each source and number shifted.
This helper does not establish a general execution rule for tied positions.

The `function` operation builds a function definition with a typed prototype,
body, return ghost and typed return-ghost argument:

```json
{"op":"function", "as":"identity", "body_as":"identity_body",
 "return_as":"identity_return", "return_argument_as":"identity_result",
 "result_type":1, "arguments":[{"as":"input", "type":1}]}
```

These aliases expose the function, body, return ghost, return-ghost argument
and each ordered argument definition. Types must reference existing or
batch-created built-in type nodes. The builder creates exactly one return
definition; it does not add a return call, entry point or export. Use
`argument_ref` and `call` to populate the body and invoke the return ghost.
Optional `prototype_as`, `returns_as`, `arguments_as` and
`return_definition_as` expose the function's prototype, return list, argument
list and return definition. `ghost_prototype_as`, `ghost_returns_as` and
`ghost_arguments_as` expose the corresponding return-ghost nodes.
Optional `intention` documents the function, `result_intention` documents
its return definition, and `return_argument_intention` documents the
return ghost's argument. Each entry in `arguments` can include an `intention`
for its argument definition. These strings default to empty; non-strings
reject and roll back the batch.
Alternatively `{"op":"return", "as":"done", "ghost":"identity_return",
"definition":"identity_result", "value":"input", "block":"identity_body",
"position":0}` constructs and attaches that single-argument ghost call. The
references accept forward aliases and optional `intention`; the builder checks
the ghost and argument-definition node kinds but requires compiler-subset checking to validate
that the return ghost, argument, value and containing function match.
Semantic validation checks supported types, signatures, control flow and
scope; the whole batch rolls back if any check fails.

`exception_type`, `throw` and `try` build typed exceptions and expressions:

```json
{"op":"exception_type", "as":"custom", "parent":10}
{"op":"throw", "as":"failure", "exception":"custom", "result_type":1}
{"op":"try", "as":"guarded", "body":"failure", "catch_list_as":"handlers",
 "catches":[{"as":"io_handler", "type":8, "value":"fallback"}], "finally":"cleanup"}
```

Exception types and result types reference existing or batch-created nodes.
An exception type without `parent` implicitly derives from the built-in
exception type; semantic checking detects invalid or cyclic hierarchies.
The ordered, nonempty catches each specify an exception type and handler
expression; `finally` is always an expression. All three expressions can use
forward aliases. Semantic checking enforces supported result types and
matching body/handler types. These builders do not add exception payloads.

For statement blocks, `try_statement` attaches a call with a nonempty ordered
list of typed block handlers:

```json
{"op":"try_statement", "as":"guarded", "body":"protected",
 "catches":[{"type":8, "block":"handler"}], "finally":"cleanup",
 "block":"parent", "position":0}
```

Block and exception-type references accept forward aliases. The built-in
`try_statement` and its three argument-definition nodes must already exist
or be added in the batch. Semantic checking verifies scopes and control flow.
Both try builders accept an optional `catch_list_as` and an optional `as` on
each catch entry to expose the created nodes as unique forward-referenceable
batch aliases.

The higher-level `call` operation constructs a call, its argument list and
argument nodes, in the supplied order. For example:

```json
{"op": "call", "as": "sum", "function": 2, "arguments_as": "sum_args",
 "arguments": [{"as": "left_arg", "definition": 3, "value": "left"},
               {"as": "right_arg", "definition": 4, "value": "right"}],
 "intention": "Compute the combined value."}
```

Function, definition and value references must already exist or be created
in the batch. Optional `block` and `position` fields, supplied together,
attach the call to a block at a free signed-int64 position. They accept a
forward alias for the block. The operation does not infer a signature or
create built-ins. It supports aliases and semantic checking like other batch
operations; all generated node and edge IDs appear in the result. Optional
`arguments_as` and each argument's optional `as` expose the generated list
and argument nodes as unique forward-referenceable aliases. The `return`
shorthand supports `arguments_as` and `argument_as` for the same nodes.

`call_inferred` accepts the same call fields but each argument supplies only
`value` and optional `as`:

```json
{"op":"call_inferred", "as":"result", "function":"reader",
 "arguments":[{"value":"file"}, {"value":"offset"}]}
```

It resolves a function, external function or ghost's prototype and its ordered
argument definitions from the final graph in the batch, so the function and
its prototype may appear later in the batch. It requires exactly one prototype
and argument-definitions list, unique positions and definitions, valid list
entries and matching arity. Failures roll back the batch, including in preview.
It does not infer built-in signatures or create built-ins; use `call`, `binary`
or `unary` for those. This structural check does not validate all prototype
structure, argument types, activation or scope; request semantic checking for
the compiler-supported subset. Native graph staging uses the same builder.

Registry 16 adds `checked_call`, with the same fields as `call_inferred`, for
standard numeric-buffer library 5 operations 1-8 and positioned byte-buffer
library 6 operations 10-17. It derives definitions from the bound standard
prototype; compiler checking substitutes distinct numeric-buffer and
byte-buffer handle types at the documented positions. Create the required
handle built-ins with `ensure_builtins`. See [MemoryArchitecture.md](MemoryArchitecture.md)
for lifetime, ABI and ownership limitations. Registry 18 also permits checked
library 6 operation 20, which copies an immutable bytes value into a byte buffer.
Registry 19 adds a distinct positioned-file handle and checked library 6
operations 1-9, 18-19 and 21, including typed file/buffer I/O.
Registry 20 adds checked journal operations 22-24. Registry 21 adds operation
25 with a distinct optional-file-handle result. `optional_file_present` and
`optional_file_get` build the corresponding presence and unwrap expressions;
ensure their built-ins and the optional type before use. Unwrapping an absent
value raises bounds; presence checks do not establish that a copied handle is
still live. See [FileIO.md](FileIO.md#checked-positioned-file-handles).

`buffer_scope` constructs an allocated, checked numeric or byte-buffer local
and a scoped release around an existing body block:

```json
{"op":"buffer_scope", "as":"scope", "resource_as":"buffer",
 "value_as":"buffer_value", "family":"bytes", "allocate":1000100,
 "free":1000200, "length":"size", "body":"work",
 "block":"parent", "position":0}
```

`allocate` and `free` must be bound to standard functions 5:1 and 5:7 for
`numeric`, or 6:10 and 6:17 for `bytes`. The builder ensures the type and
cleanup built-ins, and expands to checked calls, locals and nested cleanup
blocks; compiler semantic validation still checks the complete graph. The
exposed resource local is in scope only inside `work`. Cleanup retains its own
copy of the original handle, so rebinding the exposed local does not change
which allocation is released. It runs on normal completion, errors and control
transfers; failed allocation runs neither body nor release. The generated
internal aliases appear in batch results and may change if input names collide.
The operation limit counts this as one top-level operation, not its expansion.
Native staging uses the same builder.

`file_scope` provides the analogous checked open/close pattern:

```json
{"op":"file_scope", "as":"scope", "resource_as":"file",
 "value_as":"file_value", "open":1000100, "close":1000200,
 "path":"path_value", "mode":"mode_value", "body":"work",
 "block":"parent", "position":0}
```

`open` and `close` must be bound to standard functions 6:1 and 6:2. Failed
open skips the body and close. A successful open is closed on normal, error
and control-transfer paths, even if the body rebinds its exposed local.

This is not static ownership or escape analysis. Manually freeing the original
buffer or closing the original file leads to a second release during cleanup;
returning or saving a copy leaves a stale handle after cleanup. Rebound
resources remain the caller's responsibility. Cleanup errors take precedence
over a pending body error or control transfer; later graph edits can also
invalidate the generated pattern.

`{"op":"binary", "as":"sum", "operator":"add", "left":"a", "right":"b"}`
builds the corresponding two-argument built-in call as an expression. Supported
operators are `add`, `subtract`, `multiply`, `divide`, `remainder`, `less`,
`less_equal`, `equal`, `not_equal`, `greater`, `greater_equal`, `and`, `or`,
`bit_and`, `bit_or`, `bit_xor`, `bit_shift_left`, `bit_shift_right`,
`bit_shift_right_arithmetic`, `bit_rotate_left` and `bit_rotate_right`.
Boolean operations use the short-circuit rules in `IntegerSubset.md`; bitwise
calls evaluate both operands. Operands
accept forward node aliases and `intention` is optional.
Optional `arguments_as`, `left_as` and `right_as` expose the argument list
and operand argument nodes. `unary` likewise supports `arguments_as` and
`argument_as`.
The relevant built-in function and argument-definition nodes must already exist
or be created in the batch; this builder neither creates them nor changes their
semantics. Request compiler-subset checking to validate types and language version.

`{"op":"unary", "as":"negative", "operator":"negate", "value":"operand"}`
similarly builds a built-in call for `negate`, `absolute`, Boolean `not`,
`evaluate_bool` or `bit_not`. It accepts
forward operand aliases and optional `intention`; the corresponding built-in
function and argument-definition nodes must already exist or be created in the
batch. Use compiler-subset checking to validate types and language version.

The `local` operation constructs a typed initialized variable, its declaration
and a variable-value reference, and attaches the declaration to a block:

```json
{"op":"local", "as":"buffer", "value_as":"buffer_value", "definition_as":"buffer_declaration", "type":1,
 "initial":"allocated_buffer", "block":"body", "position":0}
```

`as` identifies the variable; `value_as` identifies its value reference.
Optional `definition_as` identifies its declaration. All are unique,
batch-local aliases and may be referenced earlier in the batch. `type`, `initial` and `block` accept numeric
IDs or aliases. The block position must be free; `shift_edges` can make room.
This only builds graph structure; request semantic validation to check the
initializer's type and lexical scope for the supported compiler subset.

`local_ref` creates an additional variable-value node, and `assign` builds and
attaches an assignment statement. Both accept forward aliases for `variable`;
the target must be an existing or batch-created variable. Assignment values
and blocks accept numeric IDs or aliases. For example:

```json
{"op":"local_ref", "as":"later_value", "variable":"buffer"}
{"op":"assign", "as":"update", "variable":"buffer",
 "value":"new_value", "block":"body", "position":1}
```

Each reference is a separate node. These operations validate structure, not
types or scope; use `semantic: true` when the compiler subset supports them.

`argument_ref` creates an argument-value node referencing an existing or
batch-created argument definition:

```json
{"op":"argument_ref", "as":"input_value", "definition":"input_definition"}
```

The definition can be a forward alias. This checks the target node kind, not
whether it is a parameter of the containing function; use semantic validation
to check scope for the supported compiler subset.

`if`, `while` and `for` construct statement-form control-flow calls and attach them
to a block. All referenced blocks must be existing or batch-created blocks:

```json
{"op":"if", "as":"branch", "condition":"test", "then":"yes_block",
 "else":"no_block", "block":"body", "position":1}
{"op":"while", "as":"loop", "condition":"test", "body":"loop_body",
 "break_as":"stop", "continue_as":"again", "block":"body", "position":2}
{"op":"for", "as":"loop2", "before":"setup", "after":"step",
 "condition":"test2", "body":"loop_body2", "break_as":"stop2",
 "continue_as":"again2", "block":"body", "position":3}
```

Each loop creates distinct empty-prototype break and continue ghosts, exposed
through the supplied aliases for ordinary no-argument `call` operations.
The relevant control-flow built-ins and their argument-definition nodes must
exist; these builders do not create them. Optional `intention` describes the
generated call. Aliases may be forward references. Request semantic checking
to validate condition types, ghost scope and the supported compiler grammar;
the builders do not add new control-flow semantics.
The optional `arguments_as` exposes the argument-list node. Argument nodes can
also be aliased with `condition_argument_as`, `then_argument_as` and
`else_argument_as` for `if`; `condition_argument_as`, `body_argument_as`,
`break_argument_as` and `continue_argument_as` for `while`; and
`before_argument_as`, `after_argument_as`, `condition_argument_as`,
`body_argument_as`, `break_argument_as` and `continue_argument_as` for `for`.

`cleanup` constructs the existing scoped-cleanup statement:

```json
{"op":"cleanup", "as":"scope", "body":"work_block", "finally":"cleanup_block",
 "block":"body", "position":3}
```
`cleanup` also accepts `arguments_as`, `body_argument_as` and
`finally_argument_as`.

The scoped-cleanup built-in and its two argument-definition nodes must exist.
All three block references accept forward aliases. The supported compiler
checks cleanup scope and rejects control transfer from the cleanup block;
the builder itself does not change those rules.

Other operations are `remove_edge` with an edge `id`; `intention` and
`constant` with `node` and `value`; and `entry` with a node or null. Reserved
node IDs must match their built-in kind, and inserting a duplicate edge
position is rejected. Each batch validates the resulting whole graph using
`draft`, `executable`, or `library` structural checks. `semantic: true`
additionally runs the currently supported compiler checks inside the same
transaction for executable or library profiles; it does not compile native
code, link dependencies, or validate the complete language. Any failure rolls
back all operations. Existing unsupported constructs and open ordering
semantics are not silently reinterpreted.

## Decisions and open topics

| Topic | Status |
| --- | --- |
| Identity | Positive prototype IDs, virtual root 0, and a provisional reserved range; long-term allocation remains open. |
| Intentions | Author-supplied node comments; reachable intention graphs are published in GUBID libraries. See [Intentions.md](Intentions.md) for disclosure and limitations. |
| Calls | A call has a function and argument list and produces a value; return exits the function. User calls and library exports support int64/text/bytes; entry remains no-argument int64. |
| Structures | Fixed-size typed indexed elements proposed by the user; representation and access semantics open. |
| GUBID libraries | Shared or static libraries export external IDs; consumers bind them to local IDs. See [Libraries.md](Libraries.md) for the supported signature and limits. |
| Distribution | Installable Python CLI or packaged compiler application, system C compiler, and automatically built bundled libraries. See [Distribution.md](Distribution.md) for packaging status. |
| Errors and memory | Type-only hierarchical catches, finally expressions and scoped cleanup are implemented. Interim checked int64 buffers exist; specialized pointer families remain open. See [MemoryArchitecture.md](MemoryArchitecture.md). |
| Security/concurrency | No execution sandbox; use ordinary transactions without building complex concurrency management. |
| Portability | Python/SQLite APIs are portable; cross-platform CI has not yet run. |
| Database direction | Native format and structured graph APIs, incrementally implemented in GUBID; SQL is optional. [DatabaseArchitecture.md](DatabaseArchitecture.md) distinguishes foundations from future work. |

When a decision or feature changes, update the relevant decision record, agent
skill, knowledge graph, architecture and tests together. Do not present an
unanswered question or experimental implementation choice as an approved
language rule.
