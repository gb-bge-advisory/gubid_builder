# Why Python is still present

The database is meant to be **implemented in GUBID**. That is only partly true
today. History of the earlier experiments:
[archive/PythonAndGubid-through-removal.md](archive/PythonAndGubid-through-removal.md).

## What runs in GUBID

Page I/O, journal and recovery, page cache, write set, record pages, allocation
bitmaps and the deep B+tree that stores the records. GUBID programs are graphs;
`scripts/generate_*.py` only construct them, and the compiler turns them into C.
See the layer table in [DatabaseArchitecture.md](DatabaseArchitecture.md#layers).

## What still runs in Python or SQLite

- The compiler, the graph-authoring helper, the build orchestration, library
  loading, the CLI and the tests.
- `gubid/store.py` and `gubid/native_runtime.py`: record encoding, choice of
  allocation segment, chunking of large values, open, recovery and commit order.
- Graph batches: applied and checked on a SQLite copy of the stored program;
  only the changed records are written to the GUBID database.
- Reads, queries and compilation: run on the cached SQLite snapshot.

## Direction

1. Move record coordination from `store.py` into GUBID libraries.
2. Read and validate the graph directly from the trees, so that edits and builds
   no longer need a SQLite snapshot.
3. Make the compiler and helper GUBID programs (self-hosting, a later goal).
4. Keep SQLite for interchange and as a test oracle (new code is kept in the
   GUBID database since 2026-12-29).
