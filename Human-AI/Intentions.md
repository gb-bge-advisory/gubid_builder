# Code intentions and published explanations

`raw_nodes.intention` is an optional, author-supplied comment about a node's
purpose. It is separate from the activation flag and does not change execution.
For main functions and significant operations, describe **what** is done,
**why**, and **how** when known. Do not invent a rationale that cannot be
derived from the requirements or author; an empty intention means it has not
been provided, not that there is no purpose. Existing authored intentions
must not be overwritten by generated guesses.

The generated examples now provide intentions for their major operations.
Bundle 4's GUBID int64 library documents the intent of its public functions
and important nodes; bundles 1-3 keep their original code data. Bundle 4's
native C standard libraries publish authored summaries for each function,
but have no GUBID raw-code graph: native summaries are not presented as
GUBID implementation nodes.

## Editing and inspecting a code database

```sh
gubid intention-set code.sqlite 1000000 "What: ... Why: ... How: ..."
gubid intention-graph code.sqlite 1000000
gubid intention-graph code.sqlite 1000000 --library path/to/library.dll
```

The graph includes every node reachable through containment or reference
edges, their IDs, kinds, activation and intention, and ordered edges. Shared
nodes and cycles remain references, so this is a graph, not a duplicated tree.
Imports report their local and external IDs; `--library` can be repeated to
resolve published descriptions against the same library ID and, for standard
libraries, pinned bundle version. Unprovided or mismatched libraries are
marked unresolved rather than guessed. The helper does not discover binaries
automatically, and user-library-to-library dependencies are not yet supported
by the compiler.

`--max-nodes` limits distinct reachable local nodes and `--max-edges` limits
their outgoing edges; exceeding either fails without partial output. These
limits also apply to `native-intention-graph`, but do not bound supplied
library metadata, output bytes, SQLite sorting or native full-catalog staging.

## Library publication

Building a GUBID library embeds a JSON intention graph in the
library artifact from the same database snapshot used for compilation. It
starts at all published functions and follows their reachable nodes, including
private helper functions. Other, unreachable nodes are excluded. Exported
function external IDs map to their local node IDs. The graph deliberately
omits integer and text constant-table values; intentions may describe values
when the author chooses. Empty comments remain visibly empty.

For JSON up to 16 MiB, the exported C symbol `gubid_lib_<library-id>_intentions_v1` accepts a
`size_t *` and returns a pointer to a static read-only envelope and its byte
length. The envelope contains the marker `\0GUBID.INTENTIONS.V1\0`, an
unsigned 64-bit little-endian JSON byte length, then UTF-8 JSON. This is a
provisional metadata ABI, independent of the function-call ABI.

Larger graphs, up to 64 MiB uncompressed, use
`gubid_lib_<library-id>_intentions_v2` with the marker
`\0GUBID.INTENTIONS.V2\0`, a little-endian 64-bit compressed byte length,
and a zlib-compressed UTF-8 JSON document. The compressed input and
decompressed output are each limited to 64 MiB. The reader rejects truncated,
oversized and trailing compressed data. Older readers cannot inspect the V2
envelope; libraries small enough for V1 retain their existing envelope and
symbol. Compression reduces artifact size but does not bound graph collection
or JSON parsing memory, and neither envelope authenticates its contents.

To inspect a library without loading or executing its machine code:

```sh
gubid library-intentions path/to/library.dll
```

This works for DLLs, shared objects and GUBID-built static archives on other
host platforms too. Older libraries may not contain metadata and must be
rebuilt; native standard-library metadata is currently embedded in bundle 4
shared libraries, not their static archives. Metadata is informational and
not authenticated; only use trusted descriptions for decisions.

**Publication is disclosure:** every reachable intention and graph edge,
including those in private helper functions, becomes readable by anyone who
receives the library. Do not place secrets, private data or confidential
reasoning in intentions intended for distribution. Omitting constant tables
does not make the executable or metadata confidential.
