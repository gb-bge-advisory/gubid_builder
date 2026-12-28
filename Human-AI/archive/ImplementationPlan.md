# Historical implementation plan (archived)

This historical document is not maintained and its progress and proposed next
steps may be outdated. The current execution order and per-commit progress are
in [AutopilotRoadmap.md](../AutopilotRoadmap.md) and [Progress.md](../Progress.md).
They take precedence over this document.

## Historical progress

- The user approved SQLite for the prototype, typed references, an initial
  integer program, draft/executable/library validation profiles, and a
  versioned node-kind registry. Ordering on edges is being explored.
- The version-7 prototype supports ordered edges, structural profiles,
  version-1 through version-6 migration, integer/text/bytes constants, deterministic JSON interchange,
  and numeric library export/import mappings.
- Native catalog migration defaults to nine tables and rejects byte literals;
  explicit ten-table POSIX migration supports them experimentally.
- Native catalog scans batch keys and values into an 8192-byte buffer per
  shared-view validation; oversized values use separately checked reads.
  Table scans, signed-edge scans and node searches use packed batches; edge
  scans fall back to individual lookups for record-size limits below 56 bytes.
  The low-level full-catalog iterator can limit cumulative physical payload
  bytes, but does not bound validation or total memory. Graph apply and preview,
  native compilation, validation, inspection, export and comparison expose this
  original-payload budget; comparison's SQLite snapshot is not bounded by it.
- Source library 32 and matching Python codecs encode, validate and copy
  provisional byte-constant records. Library 55 stores them in an independent
  experimental tree, and library 35 checks its node references and kinds.
  Library 46 can access a caller-created table 10 with checked byte records;
  library 56 checks its references and kinds. Library 57 combines those checks
  with signed graph validation and a journaled commit for a caller-created
  ten-table view. Library 51 supports byte-table splits and overflow values;
  library 58 validates ten-table file growth and shrinkage. Explicit managed
  ten-table bootstrap, commit, growth, low-level staging and scanning exist;
  managed snapshot import, verification and export exist. Python migration
  planning and publication support explicit ten-table snapshots; the CLI
  accepts `--table-count 10`. Node and graph reads and compiler-subset validation
  and structured edits accept explicit ten-table views. Opt-in SQLite preflight and pinned snapshots
  now include byte records; explicit ten-table record interchange round-trips
  bytes to new SQLite files.
- A provisional int64/Add subset supports user functions with int64 arguments and
  generates C99; the example reports overflow as an unhandled runtime error.
  Build data and uniquely named test executables go in separate directories.
  See `IntegerSubset.md`.
- The prototype implements type-only hierarchical exceptions, catches and
  finally expressions; the user requested specialized numeric and object
  memory. See `ErrorHandling.md` and `MemoryArchitecture.md`.
- Shared or static libraries export typed int64/text/bytes functions; callers
  bind external IDs to local IDs and builds check signatures, transitive
  dependency manifests and built-in typed error propagation. `Libraries.md`
  describes the manifest and limits.
- Registry version 5 adds initialized lexical locals, assignment, comparisons,
  statement if/while, and loop-scoped break/continue ghosts. See `IntegerSubset.md`.
- Registry version 6 adds scoped cleanup on normal exit, exceptions and
  nonlocal control transfer, with explicit limitations in `IntegerSubset.md`.
- Registry version 7 adds checked int64 subtraction, multiplication, division,
  remainder, negation and absolute value, including typed zero-division errors.
- Registry version 9 adds statement-form for loops, scoped initialization,
  break/continue ghosts and a graph helper builder. See `IntegerSubset.md` for
  their provisional scope and cleanup rules.
- Registry version 10 adds int64 Boolean normalization, not and short-circuit and/or,
  including graph builders; their rules remain provisional.
- Registry version 13 adds statement try/catch/finally and a graph helper builder,
  with cleanup on errors and outgoing transfers.
- Experimental source library 63 provides int64 bit counts, searches, reversal
  and checked range extraction/insertion without requiring CPU intrinsics.
- Experimental source library 65 provides signed min/max, clamp, sign,
  saturating arithmetic and floor/ceiling division.
- Local user functions, including library exports, support direct and mutual
  recursion. Native stack exhaustion remains unchecked and is not catchable.
- Bundle 5 adds native checked mutable int64 buffers with explicit release and
  exit cleanup. The full numeric/object memory model remains open.
- Bundle 5 also provides checked file handles, positioned I/O, file sync,
  truncation and nonblocking whole-file locks; see `FileIO.md` for limits.
- Bundle 6 adds no-replace publication and directory synchronization
  primitives; Windows directory synchronization remains unsupported.
- Bundle 7 adds explicitly freed byte buffers and direct positioned I/O
  into them, with partial failure semantics. It also provides POSIX-only
  handle-checked same-directory publication with file and directory sync;
  trusted-directory and uncertain-outcome limitations still apply.
- Experimental source library 7 implements int64 vectors in GUBID using
  library 5, including in-place heapsort, binary-search bounds, sorted counts
  and first matches, and an optional sortedness check.
  It is built explicitly rather than automatically catalog-resolved.
- Experimental source library 9 implements checked fixed-page I/O and a
  provisional checksummed header in GUBID; it is not a transactional pager.
- Experimental source library 10 prepares ordered multi-page temporary journals,
  validates journal metadata, preimages and completion footers, and replays
  locked preimages, including checked resizing. It can publish a prepared
  journal alongside the checked locked database on POSIX. It also offers
  experimental fixed-page commit, header replacement, contiguous growth and
  shrinkage, with checked recovery, discovery and open-lock-recover failure cleanup.
  Windows discovery can detect an absent journal but cannot recover an existing
  one; native Windows tests cover the absent-journal detection path.
  This is not a general pager or transaction manager.
- Experimental source library 11 implements a bounded, read-only page cache
  with explicit invalidation, revalidation and cache generations. It is not a transactional pager.
- Experimental source library 12 provides checked variable-length slotted
  record pages with replacement and compaction. It is not an index or database.
- Experimental source library 13 adds a checked single-page numeric-key map
  with ordered scans and page partition/merge; it is not a multi-page index.
- Experimental source library 14 adds checked routing pages; library 15
  validates and reads a root with map leaves, but does not manage a tree.
- Experimental source library 16 stages leaf put/delete, append-only split
  and split-and-put, and adjacent merge with optional tail relocation in caller-owned
  buffers. It can also stage an empty root and leaf for a header-only file
  and choose a size-aware split pivot. A separate verifier rejects unowned
  pages in the restricted single-tree layout.
  Locking, ownership, journal
  commits and cache coordination remain the caller's responsibility.
- Experimental source library 17 coordinates journaled bootstrap, fixed-page
  and planned split writes, adjacent merges with optional deletion and
  physical-tail relocation, and size-checked automatic deletion for a dedicated
  single-tree file. It is not a general database or transaction manager.
- Experimental source library 18 stages existing non-header page replacements
  with read-your-writes, supports atomic ordered batch removals and staging, and commits a
  bounded journaled batch, including
  caller-supplied contiguous growth or tail shrinkage. It does not allocate
  pages or stage appended pages individually. Cache generation
  checks do not replace continuous locking or caller coordination.
- Experimental source library 19 validates and edits a fixed-root tree over
  that write set, allowing multiple leaf updates in one journaled batch.
  It can choose in-place put or split and choose deletion or a fitting
  adjacent merge, atomically stage resizes, and validate and commit them. General balancing
  and general allocation remain open.
- Experimental source library 20 validates and manipulates checksummed
  overflow-page fragments; library 21 reads bounded chains through a cache or
  write set, checks shared ownership and validates proposed appended images; library 22
  plans contiguous appended chains for journaled growth. General allocation
  and general large-value tree integration remain open.
- Experimental source library 23 encodes tagged inline or referenced values,
  validates chain lengths and can claim overflow ownership. Library 24 uses
  these envelopes in a restricted tree; general map/tree automation remains open.
- Experimental source library 24 verifies a restricted fixed-root tree with
  tagged values and unique, fully accounted overflow ownership, including
  validated journaled growth/shrink, value reads, fixed-leaf inline puts/deletes and
  append-only overflow inserts, plus staged deletion or inline replacement of
  contiguous-tail overflow values, equal-length chain overwrites and bounded
  replacements using existing chain pages, and explicit-pivot inline leaf
  splits with size-aware pivot selection and automatic inline or overflow
  insert split staging and merging with physical-tail leaf reclamation or
  relocation, including reference updates for a tail-overflow fragment and
  automatic relocation selection and atomic inline deletion with automatic
  fitting-neighbor selection. Arbitrary overflow deletion is supported by a
  bounded whole-file compaction, with inline replacement also supported;
  neither is a free-list allocator. Existing overflow chains can also grow
  by rewriting their pages and appending contiguous fragments. Ordered
  next/floor lookups validate the tree and scan all staged leaves. A separate
  verifier, fixed-size journal commit, inline edits and ordered/value reads
  account for one bitmap and free pages. Overflow inserts or inline
  replacements can reuse multiple free pages atomically. Overflow chains within the
  bitmap can be reclaimed on deletion or inline replacement, including reuse
  in the same transaction, including overflow-to-overflow replacement.
  Inline and new overflow puts can automatically split by reusing a free leaf page, and
  adjacent leaves can be merged and reclaimed, including automatic
  fitting-neighbor selection after inline deletion. Caller-planned file
  growth and shrinkage can be validated and journaled with one bitmap.
  Bounded planners stage growth as free pages and shrink a free unstaged tail
  when the bitmap reaches the old file end; automatic insert retry and general
  resizing remain open. A bootstrap planner builds an empty bitmap-backed tree
  and free pages from a header-only file for a journaled growth commit.
  General allocation, scalable reclamation
  and general overflow-value replacement remain open.
- Experimental source library 25 implements validated single-page allocation
  bitmaps, initializing every page as allocated and supporting explicit
  release, claim and lowest-free allocation. It can resize its range, marking
  new entries allocated and refusing to remove allocated entries; a batched
  grow operation can instead mark new entries free. Library 24 can verify and
  commit a fixed-size tree with one bitmap; general allocation and
  transactional reclamation remain open.
- Experimental source library 60 encodes bitmap range descriptors and checks
  pairwise compatibility and matching bitmap metadata. It is not a directory,
  global ownership validator or transactional multi-bitmap allocator.
- Experimental source library 61 validates and searches a caller-owned
  in-memory descriptor sequence, checking sorted disjoint ranges and unique
  bitmap IDs. It does not validate file-wide page ownership or allocate pages.
- Experimental source library 62 checks complete range coverage and bitmap
  page contents and allocation against a stable locked cache or an active
  write set's staged-or-original existing pages. Pending resize images,
  ordinary-page ownership and multi-bitmap transactions remain unsupported.
- Experimental source library 64 stages fixed-size multi-bitmap page claims
  and releases after checking the staged bitmap view. The caller still proves
  ordinary-page ownership and coordinates reference changes and commit.
- Experimental source library 66 checks cached or staged allocation bits
  against a complete caller-supplied ordinary-page inventory and bitmap pages.
  Graph traversal, reference validity and journal atomicity remain separate.
- Experimental source library 67 inventories root, leaf and overflow pages for
  specified staged restricted trees and can feed library 66. Other roots,
  reserved pages, graph semantics and commit still require coordination.
- Experimental source library 68 combines that inventory and multi-bitmap
  ownership validation with an optional fixed-size journal commit. Complete
  root and reservation discovery, graph semantics, persistent bitmap routing,
  resizing and platform durability qualification remain open.
- Experimental source library 69 encodes individual checksummed bitmap
  directory pages with next-page IDs. A bounded Python helper reads
  staged-or-original chains and validates the assembled sequence; another
  composes that reader with tree and bitmap ownership validation, including
  directory pages. A bounded wrapper can also journal that validated staged
  view using library 68; another atomically stages caller-planned directory
  pages. A copy-on-write helper also claims free directory pages before
  staging; another retires a caller-specified old chain and releases its
  pages. Integration of the provisional head with the authoritative catalog,
  complete root/reference discovery and durability qualification remain open.
- Experimental source library 70 encodes a separate root-directory page
  identifying a bitmap-directory head. Bounded helpers derive its roots and
  head for validation and journal commit and can stage a head update or
  copy-on-write directory replacement. A bounded helper stages empty trees
  and a directory into an unpublished, preformatted fixed-size file; another
  adds an empty tree to an existing rooted view, and a bounded helper
  reclaims a retired tree and its overflow pages. Restricted inline value
  inserts and replacements can be staged without leaf splitting, and deletions
  without leaf merging; replacements and deletions support optional cross-range
  overflow reclamation. Overflow inserts and replacements can use
  caller-selected free or reclaimed pages across ranges. Inline staging can
  retry a bounds failure after private-copy leaf compaction, or select a
  size-aware split and free page before retrying atomically. A separate bounded
  leaf split accepts a caller-selected pivot and free page before retrying
  insertion, and a fitting adjacent merge reclaims the right leaf. A bounded
  planner can select currently free pages without reserving them, and an
  overflow staging helpers compose planning, claiming and optional automatic
  leaf splits. Bounded rooted lookup and ordered full-table scan read inline
  and overflow values after ownership validation. A bounded catalog validator
  checks the exact nine- or ten-table layout, canonical records and existing
  SQLite-backed graph/compiler checks; its preflight supports multi-bitmap
  capacity while retaining per-tree routing limits. A wrapper validates the chosen profile before the
  existing fixed-size journal commit; lower-level commits can bypass it.
  A bounded physical-record batch stages ordered puts and deletes on a private
  copy and validates the initial and final catalog views. A bounded adapter
  also stages graph-helper batches through an in-memory SQLite view, with a
  validated journal-commit wrapper. Bounded incoming/outgoing queries and
  paged reads scan the signed-edge partitions but do not provide persistent indexes. This is
  not yet the authoritative coding database. A validated rooted
  view can be exported to a new SQLite file without replacement; a pinned
  SQLite snapshot can be staged into empty preformatted rooted trees and
  compared before a separate commit. General file creation, resize and
  migration publication are not yet integrated. A separate builder produces
  the matched rooted runtime's shared-library dependency closure.
  General balancing and resizing remain open.
  Existing
  single-bitmap catalogs remain unchanged; initialization of graph records,
  table/graph validation, integration and migration remain open.
- Experimental source library 26 atomically stages a bitmap claim with its
  reused page image, or stages a bitmap release, through library 18. Callers
  still own reference updates, ownership validation and the journal commit.
- Experimental source library 27 encodes and validates provisional graph node
  and edge records, including signed 64-bit fields and node intentions.
  Optional text-specific operations validate intention UTF-8; graph
  transactions, indexes and migration remain open.
- Experimental source library 28 validates UTF-8 buffers and decodes and
  encodes individual Unicode scalar values.
- Experimental source library 59 provides scalar-counted text operations and
  naive searching, including borrowed slices and allocated concatenation. It repeatedly scans
  UTF-8, does not normalize or segment graphemes, and still needs native
  Windows/macOS and performance qualification.
- Experimental source library 29 stores checked node records by positive ID
  in one dedicated bitmap-backed tree, with insert/read/delete, atomic
  replacement, ordered ID lookups and overflow reclamation.
- Experimental source library 30 supports analogous positive-ID edge record
  operations in a separate tree. Zero/negative edge IDs, referential integrity,
  adjacency indexes and graph-wide transactions remain open. Both stores
  provide a bounded-by-available-memory full-record validation scan.
- Experimental source library 32 encodes and validates signed int64 and
  UTF-8 text constant records. Libraries 33 and 34 store them in separate
  bounded trees. Library 35 validates their node references and types across
  separately locked staged views; graph transactions and migration remain
  unfinished.
- Experimental source library 36 encodes nullable singleton metadata fields;
  library 37 stores a singleton in a separate restricted tree, and library 38
  validates its entry reference against a locked node view. Atomic graph-wide
  commits and other metadata validation remain unfinished.
- Experimental source library 39 encodes public-export and library-import
  records; libraries 40 and 41 store them in separate restricted trees.
  Library 42 validates references and non-NULL export uniqueness over locked
  staged stores. Enforcement on mutation and atomic graph-wide writes remain
  unfinished.
- Experimental source library 43 validates shared allocation and ownership
  across caller-supplied roots, stages fixed-leaf inline edits, and journals
  them together. Library 44 defines a root directory page; library 45 uses
  it for verified, table-ID-addressed inline edits, fixed-size journal
  commits, header-only bootstrap, value reads and ordered scans. Allocation,
  splits, graph validation and full transactions remain unfinished.
- Experimental source library 46 checks typed code-table records in seven
  shared trees, with staged puts, reads, deletes and ordered scans. It inherits
  fixed-leaf limits and does not enforce graph-wide integrity or support
  nonpositive edge IDs; SQLite remains authoritative.
- Experimental source library 47 scans those staged tables for valid records,
  selected references, constant node kinds, duplicate export IDs and
  containment cycles, and offers a validated fixed-size journal commit.
  Lower-level commits bypass these checks; complete semantics and general
  transaction support remain open.
- Experimental source library 48 stores full signed-int64 edge IDs across
  three trees and offers checked bounded batches in physical-key order.
  Library 49 validates all nine tables, including cycles across
  those trees, and offers a restricted validated commit. It uses binary
  node lookup for edge endpoints, shared-tree node counting, batched node and
  physical edge listing, plus a temporary adjacency queue for cycle checks; underlying
  tree validation and scanning remain expensive and unqualified.
  Allocation, splitting,
  migration, native Windows journal publication and production readiness
  remain open; SQLite remains authoritative.
- Experimental source library 50 stages inline shared-tree puts and
  size-aware leaf splits using free bitmap pages, plus explicit adjacent leaf
  merges with page reclamation and fitting-neighbor selection. These use
  atomic write-set updates and ownership checks. Larger trees remain unfinished.
- Experimental source library 51 applies shared inline puts and overflow
  insertion, replacement and deletion to code-table records and full signed-ID
  edges. Overflow insertion and overflow-to-inline replacement can split a
  full leaf atomically; deletion and fitting-neighbor merge can also be one
  atomic edit. It validates
  records on put, not on deletion, and does not enforce
  graph-wide integrity per edit; library 49 validates before its restricted
  commit.
- Experimental source library 52 journals bounded shared-tree file growth
  with zero-filled free pages and shrinkage of a free, unstaged tail. It does
  not enforce graph semantics, retry insertion automatically or support
  multiple bitmaps.
- Experimental source library 53 validates a nine-table signed-edge graph
  before those restricted resize commits; automatic growth and full language
  semantic checks remain open.
- Experimental source library 54 stages shared multi-page overflow values
  and reclaims or atomically replaces them; library 51 uses those operations
  for checked records. Leaf splitting for overflow remains open.
- Experimental source library 31 validates node and edge records and their
  staged endpoint references and containment cycles across two caller-locked
  stores; it does not provide a shared graph transaction.
- The installable Python CLI bundles provisional int64, text-file, byte and
  binary-file libraries;
  builds discover, compile and cache required standard libraries automatically.
  `Distribution.md` describes toolchain requirements and version pinning.
- Database foundations and a phased roadmap are in `DatabaseArchitecture.md`.
  Bytes, whole-file/range I/O and a restricted page-transaction prototype
  are implemented; the database engine itself, general transactions, SQL,
  proven durability and migration are not.
- The read-only `migration-preflight` command checks a SQLite snapshot for
  selected catalog incompatibilities and reports storage lower bounds; it is
  not a migration or readiness test.
- `iter_catalog_snapshot` encodes sorted provisional records from one SQLite
  snapshot without accumulating the encoded collection; `catalog_snapshot`
  materializes it and `verify_catalog_snapshot` compares an ordered record
  stream against a fresh snapshot. `CatalogSnapshot` pins a read transaction
  across repeated scans and verification. `catalog_records_json` validates supplied
  records and converts them back to canonical SQLite interchange;
  `write_catalog_sqlite` loads them into a temporary database and publishes a
  new SQLite file without replacement. `iter_native_catalog` validates and
  scans a caller-locked native view for those consumers; callers must open,
  recover, lock and maintain the supplied native runtime and handles.
  `stage_native_catalog` stages ordered records into an empty locked native
  view and validates the graph; callers must discard the write set on failure
  and separately bootstrap and commit. `stage_new_native_catalog` creates and
  releases a private write set on failure. `NativeCatalogRuntime` adapts
  caller-loaded shared libraries and provides checked bulk staging and scan copies,
  create-only locked file and header initialization, and restricted bootstrap,
  recovered open and validated journal commit bindings;
  `NativeCatalogCache` manages a cache borrowing a locked file, and
  `RecoveredNativeCatalog` manages a recovered locked file and cache together;
  `NativeCatalogJournal` scopes a private journal without deleting it on error.
  `NativeCatalogWorkspace` sizes and releases catalog work buffers. Callers
  still own file handles, locking, write sets and recovery.
  `bootstrap_native_catalog` manages temporary resources and journals the
  nine empty tables into a caller-locked header-only file.
  `create_native_catalog` creates and bootstraps a private destination without
  replacing existing files; it does not itself publish the completed file.
  `grow_native_catalog` manages graph-validated single-bitmap growth of a
  locked catalog; the caller must choose capacity and handle recovery.
  `import_catalog_snapshot` stages and commits a pinned snapshot to a
  pre-bootstrapped empty locked view; after reopen,
  `verify_native_catalog` compares it with the same pinned snapshot.
  `import_snapshot_to_new_native` composes private creation, import, reopen
  and verification. `publish_verified_native_catalog` re-verifies under lock
  and requests no-replace POSIX hard-link publication with directory sync;
  `import_snapshot_with_growth` retries staged capacity failures using a
  bounded caller-supplied growth plan and returns the successful journal name.
  `migrate_snapshot_to_native` composes those operations through POSIX
  publication. `migration-plan` proposes a bounded budget and deterministic
  names from a preflight lower bound without reserving them. Crash durability,
  Windows support and guaranteed sufficient automatic sizing remain open.
  `export_native_catalog_sqlite` scans a stable native view into a new SQLite
  file without the original snapshot or replacing an existing path, sizing its
  workspace with a shared-tree node count.
  `apply_native_catalog_edits` stages ordered physical record puts and
  deletes, then validates and journals the final graph in a private write set.
  `encode_catalog_row` and `decode_catalog_record` convert individual
  structured rows and provisional physical records.
  `apply_structured_native_catalog_edits` accepts logical rows and signed
  edge IDs, can derive the final node count from a validated original view,
  and uses the same validated private commit.
  `native-edit-preview` stages and validates structured edits without
  publishing them, subject to current free-page and write-set limits;
  recovery can write the catalog and later commits are not guaranteed.
  `native-resize` explicitly adds free pages or removes a contiguous free
  tail using validated journaled growth or shrinkage; it does not relocate
  allocated pages or establish crash durability. `native-capacity` reports
  free pages, free tail and bitmap headroom in a validated locked snapshot;
  its result can become stale as soon as the lock is released.
  `native-resize --trim-free-tail` computes and trims under one lock, with
  optional `--max-pages` and a no-journal no-op when the tail is empty.
  `apply_native_graph_batch` and `native-graph-apply` reuse graph-helper
  builders through an in-memory SQLite staging copy and one bounded native
  commit. Private SQLite triggers capture original touched rows so the diff
  encodes only those rows; an optional distinct touched-row limit stops excess
  batch work but does not bound row sizes or the complete staging copy.
  This is an expensive compatibility bridge, not a native compiler
  backend or a replacement for SQLite.
  `native-graph-preview` reports the staged graph result and physical change
  counts; `--stage-native` also validates a private native write set. Recovery
  may write the catalog; neither mode reserves IDs or proves a commit will succeed.
  Graph apply and preview support an optional top-level operation count limit;
  it does not bound parsed input, nested arguments or staging memory.
  `apply_native_graph_batch_with_growth` retries staged free-page exhaustion
  under one lock with separately journaled growth, explicit attempt names and
  transactions, and phase-specific recovery reporting. Structured native
  edits can use the same mechanism. `native-graph-plan` and `native-edit-plan`
  print deterministic recovery names; `native-apply` and `native-graph-apply` can opt in to retries
  with `--growth-pages`. This does not retry write-set capacity failures or
  make growth atomic with the edit.
  `native-compile-c` generates executable or library C from the same
  full-catalog in-memory staging path; dependency resolution and linking
  remain separate.
  `native-validate` exposes the same compiler-subset check as a JSON success
  result without emitting C, with identical recovery and platform limits.
  `native-function-inspect` provides the existing static call-graph view
  through the same full-catalog in-memory staging bridge. Both function views
  can limit distinct node lookups and edge IDs read, but not staging memory.
  `native-intention-graph` likewise exposes reachable intentions and supplied
  library metadata through the unbounded staging bridge. Both intention views
  support local reachable-node and edge limits; those do not bound supplied
  library metadata, output size or native staging.
  An optional compiler-subset check loads the staged view into in-memory
  SQLite before commit; a read-only variant checks an existing locked view.
  Neither is native semantic validation.
  `get_native_catalog_row` validates the graph and reads a logical key from
  an exclusively locked stable view, returning a structured row or absence.
  Workspace sizing validates the shared tree once and sums leaf counts rather
  than repeating full validation for every node. Structured edits can also
  check sorted requested node keys after the same validation, using buffers proportional
  to the requested keys and per-target leaf-map validation.
  `get_native_catalog_rows` reads a bounded batch of logical keys after one
  graph validation, preserving order and missing rows while reusing duplicate
  lookups.
  `iter_native_catalog_rows` scans logical key ranges, including signed edges
  across their physical trees, while holding the caller's locked view.
  `native_outgoing_edges` and `native_incoming_edges` provide ordered,
  optionally bounded graph queries by scanning the native edges.
  `native-edges` exposes both directions, including virtual-root outgoing
  edges, in a fresh recovered process; it still performs a full scan.
  `inspect_native_nodes` and `native-nodes-inspect` batch node views under one
  lock, full-graph validation and edge scan, with no index.
  `build_native_catalog_libraries` builds the matching bundled shared-library
  dependency closure under a fresh name; callers still own safe loading and
  process isolation. The experimental `native-migrate` CLI builds that closure
  and runs the pinned, planned POSIX migration in a fresh process;
  `native-export` recovers the specified native journal, if present, and writes a new
  SQLite file without replacement. `native-compare` compares a recovered native
  catalog with one pinned SQLite snapshot without an export; recovery may write
  the catalog and the result does not establish durability. `native-apply` applies versioned structured
  edit batches, `native-get` reads logical-key batches, and `native-scan`
  scans bounded result ranges after recovery and graph validation; all remain
  experimental POSIX interfaces.
  Production-ready creation, publication, transactional import and recovery
  remain open.
- The helper can inspect immediate incoming and outgoing references with
  `node-inspect`, batch them within one SQLite snapshot using `nodes-inspect`,
  inspect node intention graphs and resolve explicitly supplied
  library metadata; GUBID-built libraries embed reachable public-function
  graphs. See `Intentions.md` for disclosure, native-library and dependency limits.
- SQLite `edges` offers ordered incoming and outgoing queries with optional
  kind and result-count limits; native `native-edges` exposes the same shapes.
  Both also support cursor pages, including signed edge IDs and tied positions;
  native paging still validates and scans the complete catalog per page.
  `GraphReadSnapshot` pins SQLite node and edge pages in one read transaction.
  `NativeGraphReadSnapshot` builds bounded in-memory adjacency indexes under
  the caller's unchanged lock, avoiding repeated validation and scans across
  pages; persistent adjacency indexes remain unfinished.
  Optional retained node summaries allow node search in the same native view.
  Node-only views can omit adjacency indexes but still scan and count edges.
  `edges-batch` and `native-edges-batch` serve multiple bounded page requests
  under one snapshot, with explicit request and aggregate page-size limits.
  Mixed graph-query batches combine node searches and edge pages in the same
  SQLite or native view, with optional per-node-search consumption limits.
- `nodes-search` and `native-nodes-search` page node summaries by ID with
  optional kind, activation and intention substring filters. Native search
  scans and validates the graph rather than using a search index.
- `function-inspect` summarizes reachable local call graphs, potential
  recursive groups and ordered argument bindings, and `graph-apply`
  applies structurally checked edits atomically, including call, return, binary
  arithmetic, Boolean and all six comparison builders, unary expression, initialized
  local, typed function, variable-reference, argument-reference, assignment,
  if, while, for, cleanup, statement try, exception-type, throw and expression try builders,
  optional call-statement attachment, bidirectional edge shifts and activation
  flag updates, optionally checking the executable compiler subset. See `Architecture.md`;
  additional higher-level builders and complete semantic validation remain future work.
  Inspection also reports raw contained exception constructs without claiming
  their reachability or validating their semantics, and raw variable and
  argument constructs without resolving scope or data flow.
  `ensure_builtins` provisions known built-ins and their argument dependencies
  transactionally without changing the language version.
  SQLite `graph-apply --preview` runs the same checks and rolls back; its
  returned IDs are provisional and it does not reserve a later edit.

## Proposed next steps

1. **Make AI authoring practical.** Extend the initial ID-based inspection and
   atomic graph editor with higher-level builders, dependency views and richer
   type/scope diagnostics. The vector source generator
   currently has to construct low-level nodes and edges manually; use that
   friction to guide helper improvements and propose language changes where
   tooling alone is insufficient. Atomic edge-position shifting and
   single-edge reordering are available; general tie and scope rules remain
   unresolved.
2. **Complete immediate language and library foundations.** Broaden checked
   arithmetic, build on registry-12 bitwise shifts and rotations, error propagation across
   user libraries, and resource handling;
   continue integrating the GUBID vector library, including its checked range
   operations and bulk compaction, and build useful text and serialization facilities.
   Consider specialized types or representations
   when their measured benefits justify their complexity, rather than
   multiplying options without a reason.
3. **Validate real platforms.** Run the prepared opt-in Windows test script
   and examine its result report, including compiler, shared-library and
   file/locking behavior. Continue native Linux testing and seek
   actual macOS execution. Cross-compilation alone is not runtime validation.
4. **Build the pager.** Add required platform primitives such as directory
   sync and journal publication, then implement the page format, rollback
   journal and recovery in GUBID with crash, short-I/O and reopen tests.
   Follow the gates in `DatabaseArchitecture.md`; do not claim durability
   without the specified evidence.
5. **Build the database upward.** Implement ordered storage and records,
   machine-oriented structured graph operations, and SQLite interchange
   incrementally. SQL is not required for current internal use.
   Keep the existing SQLite code database until migration is validated and
   explicitly approved.
6. **Expand and productionize.** Add the remaining language features, full
   semantic validation, resource and error models, optimizations and broader
   platform testing. Pursue a self-hosted compiler and WebAssembly later;
   evaluate licenses and measure performance and memory tradeoffs.

Maintain the skill, knowledge graph, architecture and tests with every change.
Do not add complex concurrency or conflict management without a real need.
Build broad, useful standard libraries rather than only the subset required by
the current database milestone; continue incrementally unless user input is
needed.
