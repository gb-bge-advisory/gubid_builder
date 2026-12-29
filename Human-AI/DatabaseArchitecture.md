# GUBID database architecture

The description of the earlier experimental formats (two-level `native-*`
catalog, `rooted-*` bitmap directory and their libraries) is history:
[archive/DatabaseArchitecture-through-removal.md](archive/DatabaseArchitecture-through-removal.md).

## Goal and status

The user wants an embedded database **implemented incrementally in GUBID**,
with native platform primitives when necessary, for GUBID's own code tables. It
has its own on-disk format with SQLite import and export, and a structured
numeric-ID and graph interface; SQL is not required now.

One format exists: the **database directory**. It works with the helper and
compiler and is the normal place for new code: the user approved the switch on
2026-12-29, after a passing native Windows batch, and accepted the derived
SQLite read snapshot. SQLite remains the interchange format and test oracle.

`store-init DIRECTORY` creates an empty database, `store-create` imports a
SQLite database and `store-export DIRECTORY NEW.sqlite` is the way back.
`graph-apply`, `intention-set`, `library-id`, `library-export` and
`library-bind` each commit one transaction.

## Database directory layout

`store-create` (`gubid/store.py`, format version 2) writes `code.gubid`, a
`gubid-store.json` state file (identity, last journal name, next transaction),
and a cached SQLite snapshot named by the content hash of `code.gubid`.

| Page | Content |
|------|---------|
| 0 | Database header |
| 1 | Unused |
| 2 | Allocation bitmap for the first segment, pages 14 onwards |
| 3 to 12 | Roots of the ten record trees (one per SQLite table) |
| 13 | Root of the chunk tree |

A bitmap covers 32,480 pages. Each further segment begins with its own bitmap
page. A put takes its pages from one bitmap that still has at least eight free.

- A tree value is `0` followed by the record bytes, or, above 1,023 bytes, `1`,
  the length and the first chunk key. Chunks of 1,024 bytes have consecutive
  keys; chunk key 1 holds the next unused key.
- Library 82 (`scripts/generate_record_store.py`) reads, writes and removes
  records in these trees. A session passes it one context buffer holding its
  work buffers, the page and segment sizes, the current bitmap and the list of
  freed pages. Operations: 1 `initialize`, 2 `put`, 3 `delete`, 4 `get`,
  5 release freed pages (just before commit), 6 verify all trees.
- A change is applied to a copy of the snapshot, checked there, and its
  changed records are committed as one library 18 transaction. When free pages
  may not suffice, the file first grows in its own transaction.
- Opening trusts committed pages, and a commit relies on the graph rules checked
  on the snapshot.
- The journal name is saved in the state file before the journal exists, so the
  next open recovers an interrupted commit.
- `store-check` verifies every tree, checks references and containment cycles
  directly on the trees (library 83), then rebuilds the snapshot, which checks
  the record encoding.

## Deep B+tree (library 81)

`scripts/generate_deep_tree.py` is a positive-int64-keyed tree of any depth.

- The root page number never changes. Routing pages are library 14 pages (at
  most 254 entries, byte 5 `I`); leaves are library 13 page maps (byte 5 `S`)
  with values of at most 1,024 bytes.
- `put` splits full pages on the way down and restarts from the root. A full
  root is copied to a new child, so the tree grows without moving the root.
- Operations: 1 `init`, 2 `get`, 3 `put`, 4 `delete`, 5 `next` (smallest key
  above a bound), 6 `verify` (full check, returns the key count), 7 `scan`
  (all entries of the next leaf in one call, used to read every record).
  Parameter and return meanings are stored as intentions in the library.
- `put` stages several pages; on an error, discard the whole write set.
- `delete` unlinks a leaf it empties and shortens the tree. It lists the pages
  that left; library 82 releases them in their bitmaps just before commit,
  because a page already staged in a transaction cannot be claimed again.
  The file itself does not shrink; freed pages are reused.

## Layers

| Layer | Written in | Where |
|-------|------------|-------|
| Page I/O, journal and recovery, page cache, write set | GUBID | libraries 9, 10, 11, 18 |
| Record pages, page maps, routing pages | GUBID | libraries 12, 13, 14 (and dependencies) |
| Allocation bitmap | GUBID | libraries 25, 26 |
| Record and chunk trees | GUBID | library 81 |
| Record put, get and delete, chunking, choice of bitmap, release of freed pages | GUBID | library 82 |
| Reference and containment-cycle check of the stored graph | GUBID | library 83 (`scripts/generate_graph_check.py`) |
| Row encoding, file growth, open and commit coordination | Python | `store.py`, `native_runtime.py`, `migration.py` |
| Graph rules of changes, queries, compiler | Python over the SQLite snapshot | `helper.py`, `build.py` |

`STORE_LIBRARIES` in `gubid/native_build.py` lists what is built. The other
experimental source libraries in [LibraryReference.md](LibraryReference.md) are
not part of the database.

## Limits and open work

- Windows publication uses write-through renames instead of directory sync;
  its durability is not crash-tested.
- Sparse leaves are not merged; only empty ones are returned to the allocator.
- Creation and changes grow with database size. On a graph of 100,000 nodes and
  100,000 edges: creation 19 s, snapshot rebuild 2.4 s, one change 0.22 s.
  Reads and builds use a SQLite snapshot.
- Graph validation and queries still depend on Python and SQLite
  ([PythonAndGubid.md](PythonAndGubid.md)).
- Platform durability, interrupted-write and randomized qualification remain.

`scripts/benchmark.py` measures import, read, create, update and delete. Linux,
seconds, at 5,000 nodes: 1.9, 0.34, 0.036, 0.021, 0.021.

Page validation costs stay low because the runtime recalls a page's validation
notes (record, map and routing pages) whenever identical content reappears in a
page buffer, and import uses a 512-page write set across several transactions.
