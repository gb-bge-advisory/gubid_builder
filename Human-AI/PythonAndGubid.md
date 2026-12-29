# Why Python is still present

The database is meant to be **implemented in GUBID**. That is only partly true
today. History of the earlier experiments:
[archive/PythonAndGubid-through-removal.md](archive/PythonAndGubid-through-removal.md).

## What runs in GUBID

The `gubid` program (`tool-build`) is a whole GUBID program, authored by
`scripts/generate_gubid.py` into `gubid/data/tools/gubid.json`. It compiles and
builds database directories, including its own. Its `inspect` command lists the
entry and public functions and shows any node with its intention, value and
edges, reading the stored trees itself. Its `edit` command changes intentions
and constant values and adds or removes nodes and edges, each in one native
transaction checked by library 83, under the same directory lock as Python. Its
`graph-apply` command applies the helper's JSON graph batches.

Page I/O, journal and recovery, page cache, write set, record pages, allocation
bitmaps, the deep B+tree and the record store above it (library 82: chunking of
large values, choice of allocation segment, release of freed pages) and the
graph check (library 83: references and containment cycles). GUBID programs are graphs;
`scripts/generate_*.py` only construct them, and the compiler turns them into C.
See the layer table in [DatabaseArchitecture.md](DatabaseArchitecture.md#layers).

## What still runs in Python or SQLite

- The graph-authoring helper, library builds and loading, database creation,
  the CLI and the tests.
- `gubid/store.py`, `gubid/native_runtime.py` and `gubid/migration.py`: row
  encoding, file growth, open, recovery and commit order.
- Graph batches from `python -m gubid`: applied and checked on a SQLite copy of
  the stored program; only the changed records are written to the GUBID database
  (`gubid graph-apply` works on the stored records directly).
- Reads, queries and compilation: run on the cached SQLite snapshot.

## Direction

1. Move record coordination from `store.py` into GUBID libraries (records done;
   growth and commit order remain).
2. Read and validate the graph directly from the trees, so that edits and builds
   no longer need a SQLite snapshot (the structural check is done; applying and
   reading changes is the helper, part of self-hosting).
3. Make the compiler and helper GUBID programs (self-hosting, a later goal).
4. Keep SQLite for interchange and as a test oracle (new code is kept in the
   GUBID database since 2026-12-29).
