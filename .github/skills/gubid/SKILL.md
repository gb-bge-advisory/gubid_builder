---
name: gubid
description: Work on the GUBID machine-authored language and its code database, helper, and compiler.
---

# GUBID development

Read `Requirements/MainRequirement.md`, `Human-AI/LanguageVision.md`, `Human-AI/CodingHelper.md`, `Human-AI/Questions.md`,
`Human-AI/FirstProgram.md`, `Human-AI/ErrorHandling.md`,
`Human-AI/MemoryModels.md`, `Human-AI/Architecture.md`, and
`Human-AI/DatabaseArchitecture.md`
before changing the language. User answers
record approved directions and supersede conflicting earlier proposals.
Requirements remain unfinished; unanswered questions and new proposals are
not approved decisions.
Follow `Human-AI/AutopilotRoadmap.md` and update `Human-AI/Progress.md`
before every project commit; append new progress table entries at the bottom.
Follow `Human-AI/SessionGuide.md` for the
autopilot inbox and question/answer file protocol.

## Language requirements currently stated

- Programs are machine-authored databases, not human-oriented source files.
  Program entities have IDs rather than string names. The database and tooling
  can have descriptive column names and documentation.
- Prioritize AI understanding and incremental authoring: write meaningful
  intentions for definitions and argument/return nodes. The database is
  ultimately GUBID-authored and specialized for GUBID code, not necessarily
  a general SQLite replacement. See `Human-AI/LanguageVision.md` for scoped
  ghost functions and the exploratory incomplete-prototype build mode.
  The helper `function` builder accepts argument `intention`,
  `result_intention` and `return_argument_intention` fields. Function
  inspection reports argument and return-definition intentions in signatures,
  plus contained ghost definitions and their prototype intentions.
- The shared `scripts.generate_page_io.Graph` generator accepts explicit
  parameter, result and return-ghost-argument intentions. The typed page
  transfers, signed-edge scans and multi-bitmap transaction definitions
  document their arguments and results; other generated signatures may still
  lack intentions.
- CLI JSON escapes non-ASCII characters so redirected output works with legacy
  encodings; JSON decoding preserves the original Unicode values.
- `rooted-validate` builds a fresh matching runtime and recovers and validates
  an experimental multi-bitmap catalog under an exclusive lock with explicit
  page and record limits. Recovery may write before validation, limits do not
  bound all work or memory, and Windows remains fail-closed. `rooted-export`
  uses the same view to publish a no-replace SQLite copy in a trusted
  hard-link-capable directory, without a crash-durability guarantee.
  `verify_rooted_bitmap_catalog_snapshot` compares all rooted records against
  a pinned SQLite snapshot without publishing either database; `rooted-compare`
  exposes it for independent recovered native and SQLite views.
  `publish_verified_rooted_bitmap_catalog` checks that comparison before
  no-replace publication in a trusted POSIX directory; failures may leave
  names or require recovery and do not switch the authoritative store.
  `migrate_snapshot_to_rooted_bitmap_catalog` composes private creation,
  pinned import and verified publication without automatic resize or retry.
  `rooted-migrate` exposes this path and holds the SQLite snapshot during the
  runtime build; it can delay writers and does not switch the compiler store.
  `rooted-get` performs bounded ordered structured lookups, including signed
  edges and bytes constants, after full catalog validation.
  `rooted-scan` pages logical table rows with inclusive continuation keys;
  paged reads seek physical keys after full catalog validation, including
  reversed negative-edge IDs; separate CLI pages may differ.
  `RootedCatalogReadView` reuses one catalog validation across multiple
  lookups, table pages, node inspections and graph edge pages while the caller maintains an
  exclusive lock and an unchanged file, cache, staged write set and
  reservations. Node inspections and graph pages still scan the edge tables. It is
  not a copied snapshot and must be closed before changing the view.
  `rooted-catalog-query-batch` serves bounded structured lookups and logical
  table pages, node inspections and bounded graph edge pages under one recovered locked view.
  Graph edge requests require `max_scanned_edges` per page and can chain with
  `continue_from` for matching node, direction and kind. An optional
  `--max-total-scanned-edges` caps graph-page and node-inspection scan limits.
  A scan can use `lower_from` to
  continue an earlier same-table, same-upper scan in the batch; exhausted
  chains stay exhausted. Request/result limits do not bound validation or
  JSON bytes, and later invocations may differ.
  `rooted_bitmap_values_page` and `rooted_bitmap_values_reverse_page` seek and
  page physical keys under one stable caller-held lock; ownership validation
  still covers the full view.
  `rooted-nodes-inspect` returns node details, constants, bindings and
  immediate edges in request order with explicit count limits.
- `rooted-edges` scans incoming or outgoing edges from a recovered rooted
  catalog, with bounded results and optional inclusive-cursor pages. Each CLI
  call has a separate snapshot and still validates and scans the catalog;
  automatic adjacency index discovery and maintenance remain unimplemented.
  `gubid.adjacency_key` and experimental GUBID source library 71 encode
  bytewise-ordered adjacency keys; library 71 also compares key buffers and
  validates and decodes their fields.
  They are used in explicitly located rooted adjacency indexes.
  `gubid.adjacency_leaf` models proposed canonical sorted leaf pages; GUBID
  source library 72 initializes, validates, searches, reads, mutates and explicitly
  splits and merges page buffers. Buffer mutation is not transactional. Neither implements a
  persistent index, automatic split planning, allocation or journal integration.
  `gubid.adjacency_root` models a proposed composite-key routing page;
  GUBID source library 73 initializes, validates, searches, reads and mutates page
  buffers, with quadratic duplicate-ID checking. Neither validates child
  pages by itself; standalone page mutations are not transactional.
  `gubid.adjacency_tree.validate_tree` and GUBID library 74 check an explicitly
  supplied two-level root/leaf mapping, not allocator ownership or primary-edge
  parity. Library 74 also checks exact membership, lower-bound keys and
  bounded inclusive-continuation pages using mutable scratch buffers. It may
  take quadratic work in root child count and revalidates the full view.
  `gubid.adjacency_tree.insert_tree` is a private-copy insertion and midpoint
  split reference with an explicitly supplied child ID, not an allocator or
  persistent transaction. `delete_tree` returns emptied child IDs to the
  caller, but does not merge underfull leaves. `validate_indexes` compares
  explicit outgoing/incoming trees with bounded primary-edge rows; it does not
  establish a shared snapshot or check allocator ownership.
  `stage_indexed_edge` models private-copy primary and two-index edits, not
  allocator reservations, persisted write sets or transactions.
  `read_rooted_bitmap_adjacency_tree` reads a caller-located tree and checks
  bitmap ownership with all supplied reservations in a stable rooted view; it
  does not add a catalog pointer or primary/index integration.
  `replace_rooted_bitmap_adjacency_tree` stages already-owned same-direction
  tree images on a private write set, without changing child IDs or committing.
  `stage_rooted_bitmap_adjacency_tree` additionally claims caller-selected
  added leaves and releases removed leaves privately; it does not choose
  pages, coordinate primary edges or commit.
  `insert_rooted_bitmap_adjacency_key` plans lowest-free-page creation/splits;
  `delete_rooted_bitmap_adjacency_key` releases empty leaves. Both stage only
  an explicitly located index and must be coordinated with primary-edge edits.
  `validate_rooted_bitmap_adjacency_indexes` checks both trees' combined
  ownership and compares them with caller-supplied same-snapshot edge rows.
  `validate_rooted_bitmap_catalog_adjacency` validates a rooted catalog and
  compares its bounded actual edge scan with both explicitly located trees.
  `build_rooted_bitmap_adjacency_indexes` privately builds a new index pair
  from catalog edges and returns caller-managed root IDs; it does not commit.
  `drop_rooted_bitmap_adjacency_indexes` privately retires a valid pair, but
  does not repair corrupt indexes, update root pointers or commit.
  `stage_rooted_bitmap_indexed_graph_batch` stages graph edits and updates both
  supplied indexes on one private write set; it validates parity but does not
  commit or make the ordinary graph-batch path index-aware.
  `commit_rooted_bitmap_indexed_catalog` validates parity and reserves all
  discovered index pages before the existing journal commit.
  `apply_rooted_bitmap_indexed_graph_batch` composes indexed staging and that
  commit with early platform/name checks and existing journal recovery rules.
  `rooted_bitmap_indexed_graph_edges_page` seeks explicit adjacency indexes but
  still validates the full catalog and parity for every page.
  `RootedIndexedGraphReadView` reuses parity validation and copied index pages
  under an unchanged caller-held exclusive view.
  `rooted-indexed-edges` and the indexed graph preview/apply CLI commands use
  caller-supplied roots; ordinary graph and catalog edits do not maintain the
  indexes. Library 75 and `gubid.adjacency_manifest` implement a proposed
  checksummed index-root manifest. Library 76 implements the separate
  `GUBIDD03` directory codec and buffer-only conversion from `GUBIDD02`;
  discovered-format validation and staging are experimental; ordinary catalog
  operations do not yet support version 3. See
  `Human-AI/DatabaseArchitecture.md` for required ownership, atomic migration
  and fail-closed mutation gates.
  `inspect_rooted_bitmap_index_metadata` separately reads version 2 or 3
  directory metadata, follows the optional manifest and both index trees,
  and validates their combined bitmap ownership under the caller's stable
  exclusive lock. It does not validate graph records or primary/index parity
  and does not permit catalog mutations. GUBID library 77 additionally reads
  the version 3 directory, manifest and routing roots with bounded child
  counts and basic root conflict checks. The inspector uses 77:47 and 77:49
  for ownership validation and directory-page collection. Library 77 operation 2 validates
  an explicitly located two-level tree by reading leaves directly from the
  staged view; rooted tree reads use it for leaf/range consistency. Python
  still collects pages and validates ownership; neither operation validates
  catalog semantics or primary/index parity. The rooted runtime bundle
  includes it; ordinary catalog paths still reject version 3.
  Library 77 operation 34 wraps bounded directory-chain counting or
  collection in scoped GUBID workspaces. It needs exact output buffers and
  separate ownership validation; `read_bitmap_directory_gubid` invokes it
  for both passes. Standard catalog validation retains the Python reader. The
  update/removal and three-phase GUBID drafts and indexed coordinator use the
  GUBID-backed reader when preparing descriptors, as does SQLite-backed indexed
  staging with batched index writes. Python still coordinates ownership and
  handles projections.
  Library 77 operation 35 scopes the tree and bitmap ownership workspaces and
  validates a caller-supplied descriptor sequence and packed reservations.
  Callers must supply complete roots and reservations and retain the stable
  exclusive view. Experimental GUBID draft validation and graph drafts invoke
  it indirectly through 77:36; Python packs external reservations.
  Library 77 operation 36 composes directory collection and scoped ownership
  validation; experimental GUBID draft validation and graph drafts use it.
  Library 77 operation 37 scopes the temporary buffers for version-three index
  reservation discovery; the index metadata inspector performs the count and
  collection passes.
  Library 77:38 scopes explicit-root primary/index parity, endpoint and
  containment checks; explicit-root validators use it after catalog validation.
  Library 77:39 similarly scopes discovered-format parity and graph-edge
  checks; discovered validators use it after projected catalog validation.
  Library 77:40 collects explicit index root and leaf reservations with
  scoped workspaces. Indexed validators and graph drafts use it before
  ownership checks and refresh reservations after staging.
  Library 77:41 composes explicit index reservation collection with
  directory and bitmap ownership validation in indexed draft catalog validators.
  Library 77:42 scopes explicit indexed draft ownership, catalog validation
  and index parity together; explicit-root draft validators use it.
  Library 77:43 discovers a present version-three index manifest and scopes
  private projection and indexed draft validation in discovered draft validators.
  Library 77:44 scopes unindexed directory ownership and draft catalog
  validation in rooted draft catalog validators.
  Library 77:45 scopes private projection and draft validation for
  discovered version-three catalogs without an index manifest.
  Library 77:46 combines discovered index reservations with directory and
  bitmap ownership in version-three metadata inspection.
  Library 77:47 scopes versioned metadata discovery, root collection and
  ownership validation in metadata inspection.
  Library 77:48 composes ownership inspection and directory-page collection,
  revalidating ownership on each pass. The inspector instead uses 77:49 to
  collect pages from an unchanged 77:47 summary under the same stable
  exclusive view without repeating ownership validation.
  Low-level 68:254 finds the greatest physical tree key at or below a positive
  bound. It requires a previously validated tree and stable exclusive view;
  it does not allocate identities or validate ownership.
  Library 68:255 plans automatic node IDs above the existing and reserved
  IDs while skipping complete, distinct explicit requests. Library 68:259
  requires strictly increasing positive explicit IDs and scans them linearly.
  Library 68:264 sorts unordered requests in scoped GUBID workspaces and calls
  259 without changing the input. The version-two draft wrapper
  `plan_rooted_bitmap_node_ids_gubid` uses 264 after ownership and draft catalog
  validation. The plan reserves and stages nothing and requires the same stable
  exclusive view.
  Library 68:256 finds the first physical key in a previously validated staged
  tree. Library 68:257 plans signed edge IDs above the existing signed maximum
  (or from 1 when empty), skipping supplied explicit IDs. It fails on int64
  exhaustion rather than using SQLite's random-rowid fallback. Both require
  stable validated trees; plans do not reserve or stage IDs.
  Library 68:261 requires strictly increasing numerical signed IDs and scans
  them linearly. Library 68:265 sorts unordered requests in scoped GUBID
  workspaces and calls 261 without changing the input.
  `plan_rooted_bitmap_edge_ids_gubid` uses 265 after version-two draft
  validation without SQLite.
  Library 68:258 composes node and signed-edge plans under one combined
  operation limit; 68:260 uses 68:259 and requires sorted explicit node IDs,
  while 68:262 uses both sorted planners. Library 68:263 sorts unordered
  requests in scoped GUBID workspaces and calls 262 without changing inputs.
  Callers must discard both outputs on failure.
  `plan_rooted_bitmap_graph_ids_gubid` uses 263 after version-two draft
  validation without SQLite.
  `stage_rooted_bitmap_auto_node_batch_gubid_draft` uses this plan for an
  unindexed version-two creation draft, resolving node alias tokens with 78:3.
  `stage_rooted_bitmap_indexed_auto_node_batch_gubid_draft` also maintains
  explicitly located adjacency indexes on a private version-two draft.
  `stage_discoverable_rooted_bitmap_auto_node_batch_gubid_draft` supports
  indexed version-three drafts using the discovered manifest.
  The indexed and discoverable auto-node wrappers use 77:51 to validate
  indexed ownership, graph and parity before 68:264 plans node identities.
  Supply complete non-index reservations, keep the exclusive view stable and
  discard output on failure. These wrappers still require explicit edge IDs.
  `stage_rooted_bitmap_auto_identity_batch_gubid_draft` also plans edge IDs
  for unindexed version-two creation drafts; indexed and discoverable
  auto-identity wrappers maintain both adjacency indexes. Library 77:50
  validates indexed ownership, graph and index parity before calling 68:263
  for identity planning. Supply complete non-index reservations, keep the
  exclusive view stable and discard both outputs on failure; plans reserve
  nothing. Publication and SQLite authority are unchanged.
  Library 68:267 removes explicit graph records and plans automatic node and
  edge IDs against the validated post-removal draft, optionally reclaiming
  removed overflow. Removals and identity requests share one budget. Supply
  complete explicit IDs and reservations, maintain a stable exclusive view,
  and discard the private draft and all outputs on failure; planning does not
  reserve IDs or stage creations, indexes or publication.
  `stage_rooted_bitmap_remove_auto_identity_gubid_draft` composes that
  operation with alias resolution and creation staging on private unindexed
  drafts. Automatic IDs are planned after removals; splitting and overflow
  handling are optional and bounded. Optional binding inserts can reference
  created node aliases and share the operation limit. Optional edge aliases
  are returned separately from node aliases. Post-creation updates can refer
  to these aliases and share the limit. Node and constant update splitting
  and update overflow allocation and reclamation are bounded options; constant
  splitting requires node splitting. The unindexed wrapper coordinates creation
  and updates with 79:63, 79:62 or 79:61. All graph
  phases must be valid; it does not publish. Indexed and discoverable
  variants capture initial edge pairs and plan post-removal identities using
  80:34, then capture final pairs and stage index differences using 80:35 on
  private copies. They require complete
  non-index reservations and validate final graph/index parity. Creation uses
  80:37 to combine creation and index updates using the pre-removal pairs when
  post-creation updates are absent; the removal stream must be empty. Splitting
  disabled means a zero split budget. Subsequent binding inserts use freshly
  collected index-page reservations. With updates, 80:39 combines creation,
  unsplit updates and index maintenance using pre-removal pairs; 80:41 supports
  split node updates, and 80:43 supports joint node and constant splitting.
  Subsequent bindings use freshly collected index-page reservations.
  `stage_rooted_bitmap_remove_create_gubid_draft` uses 68:266 to remove
  explicit graph records before creating explicit nodes and edges. Both
  phases must be valid. Opt-in bounded creation-leaf splitting uses 79:69.
  Operation 79:70 additionally supports bounded creation overflow allocation
  and removed-overflow reclamation. These private unindexed drafts do not
  maintain indexes or publish. Hold the exclusive view stable and discard
  the original after a failed final copy.
  `stage_rooted_bitmap_indexed_remove_create_gubid_draft` and
  `stage_discoverable_rooted_bitmap_remove_create_gubid_draft` use 80:29 to
  stage the same sequence and adjacency-index differences on private drafts.
  Opt-in bounded graph creation splitting uses 80:31; 80:33 also supports
  bounded creation overflow allocation and removed-overflow reclamation.
  Both graph phases must be valid. Supply complete external reservations,
  hold the exclusive view stable and discard private outputs on failure or
  the original after a failed final copy. Publication remains unsupported.
  `stage_rooted_bitmap_auto_identity_phases_gubid_draft` additionally stages
  unindexed updates and removals, resolving node aliases in those phases;
  explicit-index and discoverable-index variants maintain adjacency indexes.
  Creation edges may have separate aliases for later updates and removals.
  Optional post-phase logical binding inserts accept node aliases and require
  all three split modes.
  These phase wrappers map names to numeric tokens in Python and resolve
  creation endpoints, later references and logical binding inserts together
  using library 78:3 or 78:4. Node and edge token namespaces remain separate. Binding
  tokens must be unique, request tokens may repeat, and output must be
  discarded on failure. The resolver does not validate graph semantics or
  reserve IDs. Automatic-node and automatic-identity creation-only wrappers
  also resolve endpoint tokens with 78:3.
  Library 78:3 accepts strictly increasing binding tokens and uses binary
  search; it has the same buffer, limit and failure-discard contract as 78:2.
  Draft wrappers assign increasing tokens before invoking it.
  Library 78:4 composes two 78:3 resolutions for distinct node and edge
  namespaces under a combined limit. All six buffers must be distinct and
  both outputs must be discarded on failure. Phase wrappers use it when both
  namespaces have requests and use 78:3 for a single namespace.
  Callers supply complete roots and external reservations. It does not validate
  graph semantics or publish.
  Library 77 operation 3 returns an inclusive lower-bound key from a staged
  tree after full validation; it is a low-level building block, not yet used
  directly by graph edge pagination. Operation 4 returns bounded packed key
  pages with one continuation key. One-shot indexed graph reads use it after
  catalog/parity validation; cached read views still use Python page copies.
  Neither path is performance-qualified.
  Operation 5 atomically stages insertion or deletion in an existing nonempty
  owned leaf, updating its routing minimum as needed. Rooted index helpers use
  it for edits that need neither a split nor leaf reclamation. It does not
  claim pages, update primary edges or commit; Python still validates ownership
  and coordinates the larger graph transaction.
  Operation 6 splits a private routed leaf and inserts a missing key while
  updating routing separators. The rooted insertion helper uses it for full
  leaves, but Python still selects and claims the new page and stages the
  resulting images. Discard its private buffers after an error.
  Operations 7 and 8 construct the first leaf or remove a leaf's last key on
  private page buffers; later operations coordinate the associated allocation
  and staging.
  Operation 19 counts staged primary edges or collects their encoded
  outgoing/incoming key pairs in signed edge-ID order without index parity
  validation. The caller validates ownership and graph semantics and discards
  outputs on failure. Indexed graph staging uses it before and after the
  graph phase and keeps the resulting native buffers alive for comparison.
  Operation 20 compares two strictly edge-ID-ordered pair streams and counts
  or collects outgoing/incoming deletions and insertions. It checks matching
  pair fields and ordering; callers establish key validity and discard
  outputs on failure. Python still stages index mutations by default;
  publication is separate.
  Operation 21 sorts packed 24- or 32-byte keys in unsigned lexicographic
  order using a distinct equally sized workspace. Callers establish key
  validity and discard both buffers on failure.
  Operation 22 stages ordered deletions then insertions into existing
  nonempty adjacency leaves on a disposable private write set. It cannot
  split, allocate or remove a leaf's last key; callers validate ownership
  and graph/index parity and discard the private set on failure. The
  explicit-root and discovered indexed graph wrappers and their apply
  variants offer a dual-index coordinator as an opt-in restricted mode;
  defaults continue to support allocation, splits and retirement.
  Operation 23 combines ordered pair differencing and lexicographic sorting
  into a bounded two-pass interface. Indexed staging invokes this coordinator.
  Callers establish key validity and discard outputs and workspaces after failure.
  Operation 24 stages both outgoing and incoming existing-leaf edit streams
  under one operation budget on a disposable private write set. Its split,
  allocation, last-key, validation and publication restrictions match 22.
  Operation 25 removes a sole adjacency key, stages the updated root and
  releases its leaf through the bitmap allocator on a disposable private
  write set. The caller validates ownership, complete reservations and
  graph/index parity and discards failures; this does not publish. The rooted
  adjacency deletion wrapper uses it for last-key retirement.
  Operation 26 extends bounded one-index batches with last-key leaf
  retirement. Insertions still require existing nonempty leaves and cannot
  split; callers validate ownership and graph/index parity and discard failed
  private drafts.
  Operation 27 coordinates retirement-aware batches for both indexes under
  one operation limit, with the same insertion restrictions and caller duties.
  Operation 28 plans and claims the lowest free page and stages the first key
  in an empty adjacency tree. It requires validated ownership and complete
  reservations, a stable exclusive view, and disposal of the private write set
  on failure. The rooted adjacency insertion wrapper invokes it on a validated
  private copy; it does not publish.
  Operation 29 batches one index with last-leaf retirement and first-leaf
  allocation. It cannot split full leaves; callers validate ownership,
  reservations and graph/index parity and discard failures. Wrapper
  integration and publication are not provided.
  Operation 30 coordinates these allocation-aware batches across both indexes
  under one operation budget; the same split, validation and disposal
  restrictions apply.
  Operation 31 stages a full-leaf split, plans and claims the lowest free
  page and inserts a missing key. Callers validate ownership, reservations
  and graph/index parity and discard failures. The rooted insertion wrapper
  invokes it on a validated private copy; it does not publish or resize.
  Operation 32 adds full-leaf splits to one-index batches with first-leaf
  allocation and last-leaf retirement. Callers validate ownership,
  reservations and graph/index parity and discard failed private drafts.
  It does not publish.
  Operation 33 coordinates split-capable batches for both indexes under one
  operation limit. Caller validation and failure-disposal requirements are
  unchanged. The opt-in indexed wrappers pass sorted native key buffers
  directly to this coordinator.
  `validate_rooted_bitmap_catalog_adjacency_gubid_draft` validates the draft
  catalog, ownership and both index trees without SQLite. It is experimental,
  does not validate executable/library semantics and does not authorize
  publication or a database switch.
  `validate_discovered_rooted_bitmap_catalog` separately validates records
  and, if a manifest exists, primary/index parity using a private version 2
  projection of the version 3 staged view. It needs capacity to stage page 1,
  never publishes that projection, and requires the same stable exclusive
  view; no manifest means no parity claim.
  `stage_discoverable_rooted_bitmap_indexes` privately builds the indexes,
  claims a manifest, converts the directory and validates parity before
  copying the staged result back. It does not publish or commit version 3;
  discard the original after an unexpected final-copy failure.
  `commit_discoverable_rooted_bitmap_catalog` validates and journals the
  actual version 3 staged view under the same lock. POSIX commit/reopen and
  simulated interrupted rollback have been tested; Windows publication and
  ordinary version 3 mutation remain unsupported.
  `stage_discoverable_rooted_bitmap_graph_batch` stages coordinated graph
  and discovered-index edits using a private projection, restores version 3
  metadata and validates parity before copying back. Publication is separate;
  discard the original after an unexpected final-copy failure.
  `apply_discoverable_rooted_bitmap_graph_batch` composes that staging with
  validated journal publication. POSIX commit/reopen and simulated rollback
  have been tested; Windows publication fails closed before staging.
  POSIX SIGKILL recovery tests cover publication before and during graph-page
  writes, but do not establish power-loss durability.
  A seeded staged-view regression compares indexed graph additions, updates,
  removals and incoming/outgoing edge pages with SQLite.
  `verify_discovered_rooted_bitmap_catalog_snapshot` compares all records of
  a stable versioned catalog with a pinned SQLite snapshot after validation.
  `export_discovered_rooted_bitmap_catalog_sqlite` validates and exports a
  versioned catalog without replacing an existing SQLite destination.
  `discovered_rooted_bitmap_indexed_graph_edges_page` reads bounded pages
  using discovered indexes, but validates full graph/index parity per call;
  hold the exclusive view stable across pages.
  `DiscoveredRootedIndexedGraphReadView` validates at construction and reuses
  a private projection for repeated reads; close it and keep the exclusive
  source view and reservations unchanged throughout its lifetime.
  `rooted-discovered-edges` and `rooted-discovered-graph-preview`/`-apply`
  expose discovered reads and edits through POSIX recovery; separate CLI
  invocations do not share a snapshot.
  `rooted-discovered-migrate-preview`/`-apply` stage or journal conversion
  from version 2 to indexed version 3 through the POSIX recovery workflow.
  `rooted-discovered-compare` compares a recovered versioned catalog with a
  pinned SQLite snapshot and validates any discovered indexes.
  The current graph/index orchestration still depends on Python and SQLite;
  it is not the finished GUBID database. Prioritize direct GUBID-authored
  discovery and graph operations as explained in `Human-AI/PythonAndGubid.md`.
  `RootedGraphReadSnapshot` builds bounded in-memory adjacency and optional
  node summaries for repeated pages in one stable rooted view.
  `rooted-graph-query-batch` serves mixed node and edge pages from one such
  snapshot; node-only batches still scan and bound edge records. Graph query
  batches across SQLite, native and rooted stores support `continue_from`
  references to prior pages with matching filters in the same snapshot.
  `rooted-function-inspect` stages the validated whole catalog through
  SQLite for function inspection; node and edge limits do not bound staging.
  `rooted-intention-graph` uses the same bridge and resolves supplied library
  intention metadata.
  `rooted-compile-c` emits executable or library C via that staging bridge;
  it does not switch the compiler to direct-native storage.
- `rooted-graph-apply` stages and validates a bounded graph batch before
  creating a private journal and committing. Recovery may write first, and
  a commit failure may need exact-journal recovery; Windows remains fail-closed.
  `rooted-graph-preview` stages without committing, but recovery may still
  write and later apply results or feasibility are not guaranteed.
  `rooted-edit-preview` and `rooted-edit-apply` accept structured logical
  catalog puts/deletes and validate initial and final profiles; they share
  the same recovery, fixed-size and journal caveats.
- `rooted-import` imports a pinned SQLite snapshot into an existing empty
  bootstrapped rooted catalog and journal-commits it. It does not create or
  resize the catalog and inherits the same recovery caveats.
- `create_empty_rooted_bitmap_catalog` creates an unpublished fixed-size
  multi-bitmap catalog with empty trees. It is not a valid graph until records
  are imported; failures can leave partial files or journals. `rooted-create`
  exposes it through the CLI with a fresh matching runtime build.
  `rooted-capacity` reports validated free-page counts across bitmap ranges,
  not whether a particular graph edit or transaction will fit.
  `compact_rooted_bitmap_tree` can stage bounded greedy adjacent-leaf merges
  to reclaim pages; it is not automatic balancing or a journaled commit.
  `compact_rooted_bitmap_tree_page` provides a continuation for the same
  stable staged view, avoiding starvation of later leaf pairs.
  `rooted-compact-preview` and `rooted-compact-apply` expose profile-validated
  preview and journaled compaction; separate CLI calls are separate views.
- Compiler-subset type and scope errors identify relevant node and type IDs.
  They report the first encountered failure, not complete semantic validation.
- Optimize for generated-program performance and for agents understanding and
  changing large programs, not for convenient human source syntax. Improve the
  coding helper as needed and propose language enhancements when the current
  representation obstructs AI authoring or comprehension.
  `node-inspect` reports a SQLite node, constants, bindings and immediate
  incoming/outgoing edges from one read snapshot, optionally bounded by edge
  count; it does not traverse or validate semantics. `nodes-inspect` batches
  views from one SQLite snapshot, preserving request order and duplicates.
  `native-node-inspect`
  provides the same view from a recovered locked native catalog through
  an expensive full-graph validation and scan; it is not performance-qualified.
  `native-edges` exposes ordered incoming or outgoing native edges, including
  virtual-root outgoing edges; it validates and scans the full catalog.
  SQLite `edges` supports the same directions, kind filter and result limit
  in a read snapshot without validating the whole graph.
  Both commands offer `--page --max-edges N` and an inclusive `--cursor`:
  outgoing cursors contain position and edge ID; incoming add source ID first.
  Separate pages do not retain one snapshot; native pages still scan and
  validate the graph.
  Python `GraphReadSnapshot` pins SQLite node and edge pages across calls;
  close it promptly to avoid blocking writers or delaying WAL checkpoints.
  `NativeGraphReadSnapshot` builds count-bounded in-memory adjacency indexes
  once for repeated pages; the caller must keep the locked catalog unchanged.
  Its count limits do not bound bytes or validation; it is not a persistent index.
  Opt in to retained node summaries with `include_nodes=True` to page node
  searches in the same view; `max_node_intention_bytes` optionally limits their
  aggregate UTF-8 intention lengths, not total memory or decoding. The optional search budget counts consumed
  summaries, not validation or construction memory.
  `include_edges=False` omits adjacency indexes for node-only native snapshots;
  edge requests then fail, but the edge scan and `max_edges` limit still apply.
  `edges-batch` and `native-edges-batch` serve multiple page requests in one
  snapshot with required request and total-page-size limits. Native also
  requires node and edge count limits; these limits do not bound input/output
  bytes, native validation or total memory. Per-page `max_scanned_edges`
  counts adjacent records consumed after the cursor, including nonmatches;
  SQLite `edges --page` also accepts `--max-scanned-edges`.
  `graph-query-batch` and `native-graph-query-batch` also mix node searches and
  edge pages in one snapshot; native retains node summaries and supports
  `--max-node-intention-bytes`. Native node-only batches omit adjacency indexes
  but still scan edges and enforce `--max-edges`. Node requests
  may set `max_scanned_nodes` to limit consumed in-range matches and nonmatches.
  `native-nodes-inspect` batches those views in order under one lock and one
  validation and edge scan, with optional per-node edge and total request limits.
  Native edge queries and node inspections also offer `--max-scanned-edges`
  for consumed edge records, including nonmatches; it does not bound earlier
  graph validation, packed prefetch, recovery, time or total memory.
  Batched native point reads reuse duplicate key lookups within the locked view
  and return independent row dictionaries.
  `nodes-search` and `native-nodes-search` page node summaries by kind,
  activation and literal intention substring. Pages are independent snapshots,
  and native search performs full validation and unindexed scanning. Both
  commands offer `--max-scanned-nodes` for consumed in-range matches and
  nonmatches; it does not bound query work, native validation, prefetch,
  recovery, time or total memory.
  `native-graph-apply` accepts graph-helper batches through an in-memory
  SQLite staging copy and one bounded native commit. Private temporary triggers
  track touched original rows for the diff, but it still materializes the
  complete catalog and is not a native compiler backend. An optional limit
  counts distinct touched logical rows, not their bytes or staging memory.
  An optional original-catalog record limit rejects before copying records into
  SQLite, but does not bound validation work, record bytes, new rows or memory;
  recovery and private-journal creation may already have occurred.
  Graph apply and preview, native compilation, validation, inspection, export
  and comparison also accept a cumulative native-record payload budget; it
  does not bound validation, SQLite overhead, new rows or total memory.
  Comparison's independent SQLite snapshot is not bounded by it.
  The same original-catalog record limit is available for native compilation,
  compiler-subset validation and function/intention inspection.
  `native-graph-preview` reports that staged result; `--stage-native` also
  validates a private native write set. Recovery can still write the catalog,
  and IDs and commit feasibility are not guaranteed.
  `native-compare` verifies the recovered native records against a pinned
  SQLite snapshot; recovery may write the catalog and comparison is not a
  durability or complete semantic check.
  Graph apply and preview accept an optional top-level operation limit; it
  does not bound parsed input, nested arguments, generated records or memory.
  Graph batches can build checked unary `negate` and `absolute` calls using
  existing built-in function and argument-definition nodes.
  The graph `return` builder attaches a single-argument return-ghost call to
  a block and checks node kinds; compiler-subset checking validates their
  semantic relationship.
  `function-inspect` and its native staging equivalent report contained
  exception constructs with ordered reference and containment IDs and raw
  edge IDs, kinds and positions; these preserve draft ambiguity and do not
  analyze exception reachability. Their `value_constructs` likewise expose
  raw variables, declarations, assignments and variable/argument references;
  they do not resolve scope, types or data flow.
  The `local` graph builder can expose its declaration through optional
  `definition_as`, in addition to the variable and value aliases.
  Expression and statement try builders can expose the catch list using
  `catch_list_as` and individual catch nodes using each catch's `as`.
  Calls can expose the argument list with `arguments_as` and arguments with
  their own `as`; return shorthand uses `arguments_as` and `argument_as`.
  Unary and binary builders also accept `arguments_as` and operand aliases
  (`argument_as`, or `left_as` and `right_as`).
  `if`, `while`, `for` and `cleanup` can expose `arguments_as` and their
  named `*_argument_as` aliases; see `Human-AI/Architecture.md` for fields.
  Function builders can also expose prototype, list, return-definition and
  return-ghost component aliases; see the same architecture document.
  Int64 vector library 7 offers binary-search bounds, counts and first matches
  for nondecreasing vectors; callers must check sortedness when needed. It
  also provides an in-place, non-stable heapsort and checked range removal and
  reversal, element swapping, lexicographic comparison and equality, and
  stable bulk value removal and adjacent deduplication.
  Removal can leave modified contents if its final resize fails; reversal and
  swapping can leave partial swaps on errors.
  `native-edit-preview` stages and validates structured native edits without
  publishing them. It requires current capacity; recovery can still write.
  The Python `apply_native_graph_batch_with_growth` retries free-page
  exhaustion with separate journaled growth while retaining the lock. Growth
  can persist if the edit fails, and exact-journal recovery remains mandatory.
  `native-graph-plan` prints deterministic retry names, and repeated
  `native-graph-apply --growth-pages` opts into the same retry behavior.
  `native-edit-plan` plans structured edits with the same names without
  opening the catalog or reserving paths. Structured edits and `native-apply --growth-pages` use the same recovery
  rules; growth can persist before later structural or semantic rejection.
  `native-resize` explicitly journals free-page growth or free-tail shrinkage;
  it does not relocate allocated pages or establish durability.
  `native-capacity` reports a validated free-tail and bitmap snapshot, which
  can become stale as soon as its lock is released. Optional `--routing`
  reports per-physical-table root-entry headroom, not remaining insert counts
  or a guarantee that a split or transaction will succeed.
  `native-resize --trim-free-tail` computes and trims under the same lock,
  optionally bounded by `--max-pages`; an empty tail creates no journal.
  `native-compile-c` generates executable or library C through the same
  staging approach; it does not resolve or link dependencies.
  `native-validate` checks the executable or library compiler subset and
  emits JSON rather than C; it still compiles in memory and is not full
  semantic or durability validation.
  `native-function-inspect` uses full-catalog staging to provide the SQLite
  static function and call-graph view. Both function-inspection commands can
  limit distinct node lookups with `--max-nodes` and edge IDs read with
  `--max-edges`; neither bounds output bytes or the native staging copy.
  `native-intention-graph` exposes reachable intentions and supplied library
  metadata through the same unbounded full-catalog staging approach.
  Intention graph traversal itself uses indexed SQLite lookups for reachable
  nodes and edges instead of loading unrelated rows. Both intention commands
  support local `--max-nodes` and `--max-edges` limits; these do not bound
  supplied library metadata, output size or native staging memory.
  Source library 49 uses binary search over sorted node IDs during signed-graph
  validation and an in-memory adjacency queue for cycle checks. Node counting
  uses a shared-tree operation; listing uses a 1024-byte key/length batch.
  Edge endpoint membership uses the listed node IDs. Each batch still validates
  the tree and measures value lengths. Both edge passes use checked 4096-byte
  physical batches, not logical execution order. Its temporary
  buffer uses 16 bytes per node and per non-root containment edge; underlying
  tree operations remain expensive and not performance-qualified. Library 43
  skips irrelevant leaf ranges for next/floor queries, but still validates the
  complete shared view on every query. Shared-tree leaf counting and sorted
  target checks size native graph workspaces without a full validation per
  node; membership still validates each selected leaf map. SQLite export uses
  the shared-tree node count before validating and scanning the catalog.
  Directory-tree operation 13 combines finding the next key and measuring its
  value after one shared-view validation; operation 14 batches ordered keys and
  sizes after one validation, and operation 15 batches packed records.
  Catalog scans use an 8192-byte buffer and perform separately checked reads
  for oversized values; they are not persistent cursors or performance-qualified.
  The low-level full-catalog iterator can cap cumulative physical payload
  bytes, but not validation work or total memory; staging consumers expose it.
  Native table scans and node searches also use packed batches, including
  signed edges via reverse negative-key scans; edge scans fall back to
  individual lookups when the record-size limit is below 56 bytes.
  Point lookups combine successor discovery and size measurement, then
  separately validate and copy present values.
  Signed-edge library 48 operation 8 validates bounded physical batches; its
  negative-key order is the reverse of logical signed-ID order, and callers
  must discard output on failure.
- Specialized types or alternative representations may coexist when they
  provide a real long-term benefit, such as a demonstrated performance/memory
  tradeoff. Avoid unnecessary alternatives that evade design decisions.
- Metadata records an entry function ID and externally visible function IDs.
  Drafts and libraries may omit an entry; executables require one.
- A raw node has an ID, numeric node kind, intention text and activation flag.
  The original draft puts parent and order on nodes; the user approved typed
  reference edges and suggested replacing parents with edges ordered per
  relationship. The version-7 prototype explores that representation.
- Children within a block execute in ascending order. How ordering ties,
  shared containment, scopes and inactive descendants behave is open.
- Intention is a description attached to a node, distinct from deactivation.
  Main parts should explain what, why and how when known; do not invent why
  or overwrite authored text. Published libraries disclose reachable private
  intentions as well as public ones: see `Human-AI/Intentions.md`.
  The helper can atomically shift outgoing edge positions in either direction
  to make or close gaps; it rejects existing ties and new collisions rather
  than defining tie semantics. `remove_edge` accepts every signed-int64 edge
  ID, including zero and negative imported IDs. `remove_node` deletes a
  non-reserved node and its constant row but never cascades graph or binding
  references; final structural validation rejects dangling references.
  `remove_export` and `remove_import` explicitly remove bindings without
  deleting nodes or edges and can be batched with node removal.
  `library_id` and `export` can set library identity and declare active
  function exports in the same graph batch. `import` binds an existing
  external-function node, pins standard bundles and does not create a
  prototype or validate user-library manifests.
  `update_edge` changes edge fields without replacing its signed ID, checks
  for position collisions and participates in the same atomic validation.
  `move_edge` reorders an edge within its existing source by shifting the
  intervening positions by one, rejecting existing ties. It includes all edge
  kinds and virtual-root edges; it does not define tied-position semantics.
  `graph-apply --preview` validates a SQLite batch then rolls it back; returned
  IDs are provisional, and the preview does not reserve a later edit.
  The `binary` graph operation constructs supported arithmetic/comparison
  calls with forward operand aliases, including all six int64 comparisons
  short-circuit Boolean and/or, eager `bit_and`, `bit_or`, `bit_xor`,
  bit shifts and rotations with checked counts;
  unary `not`, `evaluate_bool` and `bit_not` are also available.
  Built-in nodes must exist: `ensure_builtins` with numeric `ids` creates known
  functions and their argument definitions transactionally, including the
  int64 type needed by numeric arguments. It rejects inactive or incompatible
  existing nodes and does not change the language version.
  `graph-apply` builds single-result typed functions with argument definitions,
  body and return ghost, statement-form `if`, `while`, `for`, `cleanup` and
  registry-13 `try_statement` calls,
  and typed exception hierarchies, `throw` and ordered `try`/catch/finally expressions;
  loop builders expose fresh break/continue ghost aliases. Semantic checking
  is needed for types and control scope.
  `call_inferred` derives ordered argument definitions from a function,
  external function or ghost prototype in the final batch graph, including
  forward aliases; it checks arity and relevant structural ambiguity but not
  types or full semantics. Built-ins still use explicit or dedicated builders.
  Registry 14 supports nominal, fixed aggregate values with int64/text/bytes
  fields, compile-time indexed get and value-copy set. `aggregate_type`,
  `aggregate_value`, `aggregate_get` and `aggregate_set` graph operations
  build them; `ensure_builtins` creates the get/set definitions. Registry 15
  supports nested by-value aggregates, rejects cycles and limits nesting to
  100 levels and 100,000 expanded field slots. The `gubid-aggregate-values-v1` library ABI supports flat
  aggregates, and `gubid-aggregate-values-v2` supports nested aggregates, with
  manually authored importing prototypes and build-time structural signature checks. See
  `Human-AI/Aggregates.md` for representation, ABI limitations and remaining work.
  Before authoring or generating library graphs, follow the size rules in
  `Human-AI/CodingInGubid.md` (shared helpers in `scripts/builder.py`).
  `store-create SOURCE DIRECTORY` turns a SQLite code database into a GUBID
  database directory (POSIX). Read and build commands and `graph-apply` accept
  that directory; `graph-apply` is the only way to change it (`gubid/store.py`).
  Opening and committing trust the stored pages and check graph rules on the
  snapshot; `store-check DIRECTORY` verifies the whole stored database. The
  limit is about 133 MB (284,000 nodes fit); creating a database that large
  takes minutes, as does the first read after it.
  Library 35 (`constant-validation.json`) is authored this way, not generated
  (`scripts/export_library.py`). Intentions must make the code understandable
  from the database and helpers alone, including inner functions, parameters,
  returns, variables and imports. Check with `intention-gaps DATABASE [--lower
  ID] [--max-results N]` (SQLite or directory). Set a function's parameter and
  return intentions with `{"op":"signature_intentions","function":ID,
  "parameters":[...],"result":"..."}`: one text per parameter in order, null
  keeps the current one. When a way to inspect or change code is missing, add
  it to the helper instead of writing a one-off script.
  Source library 36 uses aggregate values internally for nullable metadata
  descriptors while preserving its existing scalar exports and record format.
  Registry 16 adds distinct numeric- and byte-buffer handle types and
  `checked_call` for standard library 5 operations 1-8 and library 6 operations
  10-17; registry 18 adds library 6 operation 20 for immutable bytes copies.
  It derives argument definitions like `call_inferred`, but checks
  handle positions and allocator results. Ensure handle built-ins explicitly.
  Copies alias, and freeing invalidates all copies; there is no static ownership
  or automatic scoped cleanup. Registry 17 permits handle fields in aggregates:
  copying the aggregate copies aliasing handles, and free invalidates every copy.
  Registry 22 permits imported and exported signatures containing handles,
  including nested aggregate fields, using the explicit handle ABI; legacy untyped APIs remain available. See
  `Human-AI/MemoryArchitecture.md` for the complete limitations.
  `buffer_scope` builds a checked numeric or byte-buffer allocation and scoped
  release, retaining the original handle if the body rebinds its local. The
  scope releases on normal, error and control-transfer paths; allocation failure
  skips body and release. It does not prevent manual free or escaping stale
  copies. See `Human-AI/Architecture.md` for its fields and cleanup precedence.
  Registry 19 adds a distinct checked positioned-file handle and checked
  standard library 6 operations 1-9, 18-19 and 21. File/buffer operations
  require their corresponding distinct types; close invalidates all copies.
  Registry 20 checks both file handles for journal operations 22-24; registry 21
  returns an optional file handle from checked discovery operation 25.
  `optional_file_present` tests presence, not liveness, and `optional_file_get`
  unwraps or raises bounds on absence. Static file ownership remains
  unsupported. `file_scope` explicitly constructs checked
  open and scoped close; it shares `buffer_scope`'s error and ownership limitations. See
  `Human-AI/FileIO.md` for the runtime limitations.
  `Human-AI/HandleLibraryABI.md` documents the handle-library ABI and
  runtime-identity contract. Handle-bearing imports require explicitly
  authored prototypes; sharing a compatible live runtime is essential.
- Constants are to be stored in type-specific tables keyed by raw node ID.
  Schema 7 stores byte literals as blobs; registry 8 compiles them and JSON
  and graph batches use even-length hex. The default nine-table native layout
  rejects byte literals; explicit ten-table migration is experimental.
  Library 32 operations 7-9 and Python codecs support the provisional native
  byte-record format; library 55 stores it in an independent tree, and library
  35 operation 3 checks node references and kinds. Library 46 offers checked
  low-level access to a caller-created byte table 10; library 56 checks that
  table's records and node references. Library 57 validates and journal-commits
  a caller-created ten-table graph. Library 51 supports split and overflow
  writes to its byte table; library 58 validates ten-table file growth and
  shrinkage. Managed bootstrap, workspace, commit and growth support explicit
  `table_count=10`; low-level staging and scanning also accept that explicit
  option. Managed snapshot import and verification use the snapshot's table
  count; managed SQLite export accepts `table_count=10`. Python migration
  planning and publication support explicit ten-table snapshots, and the CLI
  accepts `--table-count 10`. Validated reads, structured edits and
  compiler-subset checks accept explicit ten-table views.
  SQLite preflight and pinned snapshot encoding also accept explicit
  `table_count=10`, as do record decoding and SQLite/JSON interchange.
  The ten-table migration path remains experimental and requires qualification.
- Built-in types and functions have toolchain-known IDs and protected ranges.
  `gubid/data/node-kinds.json` assigns provisional node-kind and built-in IDs;
  long-term identity and registry evolution remain open.
- Operations are functions, not operators. Proposed built-ins include
  evaluation, conditional and loop control, exception handling, Boolean
  operations, comparisons and arithmetic. Their precise semantics are open.
- Signed 64-bit addition raises on overflow. The initial C backend propagates
  overflow as a catchable typed exception and reports it if uncaught.
  At least two specialized memory/pointer families are intended: numeric
  buffers and complex objects. Their precise semantics remain open.
- Preserve portability across major desktop operating systems, aim for
  WebAssembly later, and use technologies compatible with free and commercial
  use. The user can run a prepared Windows test script and provide results
  when native Windows execution is needed. Object-oriented programming is out
  of scope for now.
- When building or enhancing a standard library, pursue classic useful
  operations broadly, not just immediate database needs. Continue incremental
  implementation unless a genuine user decision is needed.
- Backward compatibility is not required unless the user changes that direction;
  breaking changes are permitted, but the resulting implementation must work.
- The database goal is a GUBID engine with its own format and SQLite
  import/export. For current internal use, prioritize a structured
  numeric-ID/graph API rather than human-readable SQL; SQL is optional for
  this stage. Do not replace the existing SQLite code database until the
  migration is validated and explicitly approved.
  `migration-preflight` reports selected SQLite snapshot incompatibilities and
  storage lower bounds; it neither migrates data nor establishes readiness.
  `gubid.migration.iter_catalog_snapshot` yields sorted provisional records
  from a single SQLite read transaction; close it if not exhausted and discard
  partial results on failure. `catalog_snapshot` materializes those records.
  Neither writes a native database or establishes migration readiness.
  `verify_catalog_snapshot` compares an ordered stream but does not validate
  its source storage or durability.
  Use `CatalogSnapshot` as a context manager to scan and compare against the
  same pinned SQLite version; close iterators before closing the session.
  `gubid.catalog_interchange.catalog_records_json` validates supplied
  provisional records and produces canonical interchange, not native-file export.
  `write_catalog_sqlite` loads supplied records into a temporary SQLite file
  before no-replace publication; it does not scan native files or prove durability.
  `iter_native_catalog` validates and scans a caller-locked native nine-table
  write-set view using supplied GUBID library dispatch and work buffers. It does
  not open or recover files; discard partial results on failure, maintain the
  lock and stable view throughout, and do not infer durability or readiness.
  `stage_native_catalog` stages ordered records into an empty native view and
  validates the resulting graph. Discard its entire write set on any failure;
  it does not bootstrap, commit, grow files, or establish migration readiness.
  `stage_new_native_catalog` creates a private write set and releases it on
  failure; on success the caller owns the returned set.
  `build_native_catalog_libraries` prepares the bundled shared-library
  dependency closure under a fresh build name, retaining partial failures;
  callers must isolate and load a consistent set in a trusted process.
  Native edit APIs optionally check the staged graph with the current compiler
  via in-memory SQLite before commit; this is not full or native semantics and
  can consume memory proportional to the entire catalog.
  `validate_native_catalog_semantics` applies the same check without edits
  under a caller-held exclusive lock, and does not link external dependencies.
  `get_native_catalog_rows` batches logical key reads under one graph
  validation; callers keep the view exclusively locked and can bound requests.
  `NativeCatalogRuntime` adapts caller-loaded shared libraries and supports
  checked bulk buffer reads and writes, create-only locked file and header initialization,
  restricted bootstrap, recovered open and the restricted validated journal
  commit. Header initialization may leave a partial file on failure and does
  not sync the directory or publish a complete catalog.
  `create_locked_file` can create a private empty journal, but does not sync
  it or the directory and may leave the file behind if locking fails.
  The caller must use matching runtimes and handles and follow lock, path and
  recovery rules; Windows journal publication remains unsupported.
  `NativeCatalogCache` owns a page cache but borrows the locked file; release
  dependent resources before closing it. It does not lock or recover files.
  `RecoveredNativeCatalog` owns a recovered locked file and cache; release
  dependent resources first and use matching trusted database/journal paths.
  `NativeCatalogJournal` closes its private journal handle, but never removes
  failed or orphaned journals; inspect and recover before safe cleanup.
  `NativeCatalogWorkspace` allocates and frees the view's distinct buffers;
  rebuild it when the page or node count changes and close it before runtime cleanup.
  `bootstrap_native_catalog` manages temporary resources to journal nine empty
  tables into a caller-locked header-only file; callers own paths and recovery.
  `create_native_catalog` composes private create-only file and catalog
  bootstrap, not safe final publication; preserve partial files on errors.
  `grow_native_catalog` journals validated single-bitmap growth, but does not
  choose space or retry inserts; rebuild workspaces after page-count changes.
  `import_catalog_snapshot` stages and journals a pinned snapshot into a
  pre-bootstrapped empty locked view; callers own paths, handles and recovery,
  must reopen and verify, and must not treat it as no-overwrite publication.
  `import_snapshot_to_new_native` creates a private catalog and verifies it
  after reopen against the pinned snapshot; it does not publish or retry.
  `import_snapshot_with_growth` retries staging capacity failures into an
  empty private catalog using a bounded explicit growth plan. It retains
  failed temporary journals, returns the successful journal name, and does
  not retry uncertain commit failures.
  `publish_verified_native_catalog` re-verifies and no-replace publishes under
  lock on supported POSIX filesystems. Errors or crashes can leave either or
  both names; use a trusted directory and inspect before retrying or cleanup.
  `migrate_snapshot_to_native` composes these steps with caller-supplied names
  and growth plan. It remains experimental and does not authorize switching
  the compiler backend.
  `migration-plan` proposes deterministic names and a bounded growth budget;
  its lower bound is not guaranteed sufficient and it reserves nothing.
  Its write-set `capacity` scales with that bound because the import is one
  transaction; a too small explicit value fails with a bounds error (16).
  A table holds at most 254 leaf pages (about 4,500 small nodes); beyond that
  migration fails with error 16 whatever the capacity.
  The CLI closes its snapshot, so repin and replan as needed before execution.
  `native-migrate` builds the bundled libraries and replans against a fresh
  pinned snapshot before POSIX migration. Run it in a fresh trusted process;
  failures can leave partial build and database files or a published destination.
  `native-export` similarly builds the libraries and exports to a new SQLite
  file; callers must supply the exact name of any pending recovery journal.
  `native-apply` takes a versioned structured JSON edit batch, recovers under
  lock and journal-commits the validated result on POSIX. Byte values use hex
  and require `--table-count 10`. It defaults recovery to the same stable
  `--journal` name used for the edit; `--recovery-journal` overrides it for
  a different prior name. Supply the exact pending name, distinct temporary
  and database names, reserved transaction IDs and a fresh build; failures
  and even unchanged batches can leave files. Limits do not bound total JSON memory.
  `native-get` reads an ordered batch of logical keys under a recovered lock;
  missing rows are null and byte values use hex. It requires the exact pending
  journal name, validates the entire graph and is not performance-qualified.
  `native-scan` reads a logical key range, including signed edges, under the
  same rules. Its required result limit rejects excess rows rather than
  truncating unless `--page` is specified; paged scans return the first unread
  key as `next_lower` or null. Separate pages are not a pinned snapshot.
  Results are materialized and do not have a total-byte bound.
  `verify_native_catalog` checks a recovered locked view against the pinned
  snapshot without asserting durability or complete language semantics.
  `export_native_catalog_sqlite` scans a stable recovered locked view to a
  new no-replace SQLite file; it requires a trusted hard-link-capable directory.
  `apply_native_catalog_edits` stages encoded physical puts/deletes privately
  and validates the final graph before journaled commit. Supply the exact final
  node count and recover after errors; this is not full semantic validation.
  `encode_catalog_row` and `decode_catalog_record` translate individual rows
  and provisional physical records; neither validates the surrounding graph.
  `apply_structured_native_catalog_edits` accepts logical row puts and
  logical-key deletes, including signed edge IDs, with the same commit rules.
  It can derive the final node count from a valid locked original view; use
  `max_edits` to bound the materialized batch.
  `get_native_catalog_row` validates the graph then returns a structured row
  or `None`; hold the lock and supply the exact node count.
  `iter_native_catalog_rows` scans a half-open logical-key range in order;
  close or exhaust it while holding the lock and discard partial results on error.
  `native_outgoing_edges` and `native_incoming_edges` scan and sort graph edges;
  use a result limit when appropriate and keep the view exclusively locked.

## Described node shapes

The following captures the current draft, not a complete grammar. Typed
references are approved in principle; edge roles and exact semantics remain
open.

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
- A function call has exactly two children: a function and an argument list,
  and produces a value. A return ghost terminates its function and returns
  its supplied value. The user also requested a separate multi-return function
  type with a yield ghost; its details remain open. The user
  describes structures as fixed-size, typed indexed elements with built-in
  get/set operations; their detailed representation is not specified.
- The draft describes `EvaluateBool`, `IfThenElse`, `For`, `While`, and
  `TryCatchFinaly` as functions. Conditions, lazy blocks, return/break/continue
  ghost functions, exception behavior, evaluation order and types still need
  precise semantics. Arithmetic and comparison are also functions.
- GUBID libraries declare a numeric library ID and public external function
  IDs; callers bind each `(library ID, external ID)` to a local node ID.
  The user-library ABI supports int64/text/bytes parameters and results with
  build-time manifest signature checks and transitive dependencies. Built-in
  exceptions propagate across libraries; user-defined identities do not yet.
  Foreign-library linkage and general ABI semantics remain open. Do not infer
  a complete set of allowed root kinds.

## Current implementation

The Python/SQLite prototype supports schema-7 edges and registry-13 statement try/catch/finally, int64/text/bytes constants,
structural profiles, migration, JSON interchange, and C99 generation for a
narrow int64/text/bytes subset with direct and mutual recursive user calls, scoped initialized
locals, if/while/for, loop ghosts, typed catches, finally expressions and scoped
cleanup on exits and errors. Cleanup blocks cannot initiate control transfer.
Statement try handlers are ordered; errors from handlers bypass later catches.
Finally runs on outgoing transfers and its errors replace pending actions.
The `try_statement` graph builder takes `body`, nonempty `catches` of
`{type, block}`, `finally`, enclosing `block` and `position`.
For-loop before-block locals are scoped to the loop; its own break/continue
ghosts are available only in the body, and continue executes the after block.
Boolean values are int64 zero/nonzero; and/or short-circuit and return 0 or 1.
Bitwise int64 operations use 64-bit two's-complement patterns and evaluate
their operands eagerly. Shifts and rotations accept counts 0–63; invalid
counts raise numeric-range exception 18. Shifts discard bits without overflow.
Source library 63 offers population/zero counts, bit reversal, set-bit
indexes and checked extraction/insertion; see `Human-AI/IntegerSubset.md`.
Source library 65 provides signed min/max, clamp, sign, saturating arithmetic
and floor/ceiling division; zero division and non-saturating overflow propagate.
Recursion uses the native stack without a checked depth limit or catchable
stack-exhaustion error; compile-time active-function nesting remains bounded.
Bundled text-file operations support UTF-8, create-only
and atomic replacement; bundled byte and binary-file operations are described
in `Human-AI/BinaryData.md`. Bundle 5 adds interim checked mutable int64
buffers and positioned file handles, described in
`Human-AI/MemoryArchitecture.md` and `Human-AI/FileIO.md`. The database engine
and durability remain future work.
Bundle 6 adds no-replace publication and directory sync requests; Windows
directory sync is unsupported. See `Human-AI/FileIO.md`.
Bundle 7 adds explicitly freed byte buffers and positioned I/O into them;
failed transfers may partially modify their destination. Its POSIX-only
handle-checked publication requests file and directory sync but assumes a
trusted directory and is not a transaction protocol; Windows fails closed.
Experimental source library 7 is a GUBID-authored int64 vector implemented
on the checked numeric-buffer library; import it with `stdlib-source` and link
its manifest explicitly. Its lower/upper bounds require sorted input and do
not validate it; `is_sorted` checks that precondition separately.
See `Human-AI/MemoryArchitecture.md` for its limits.
Experimental source library 9 provides checked fixed-page I/O and a
provisional header with a non-cryptographic corruption check, not a pager.
Exports 16 and 17 read and write pages using checked positioned-file and
byte-buffer handles; exports 1–15 retain scalar signatures. The manifest uses
the handle ABI, so typed imports need explicit matching prototypes and a shared
live standard runtime. Neither typed transfer releases its handles;
see `Human-AI/FileIO.md` for its limits.
Experimental source library 10 prepares ordered multi-page temporary journals
and validates rollback-journal files. Under trusted-directory assumptions it
supports POSIX publication, experimental fixed-page and header-changing
growth/shrink commits, and opening and exclusively locking an existing
database before recovery. It does not implement general transactions or a pager.
Experimental source library 11 provides a bounded read-only page cache; callers
must invalidate it before file mutations or unlocking and refresh it before
reading again. Cache generations detect observed invalidation or refresh, not
unobserved writes or unlocking. It does not automatically coordinate with transactions.
See `Human-AI/DatabaseArchitecture.md`.
Experimental source library 12 implements checked slotted record pages in
caller-owned buffers, without transactions or an index; slot IDs can be reused
after deletion. See `Human-AI/DatabaseArchitecture.md`.
Experimental source library 13 adds a single-page numeric-key map with ordered
scans and partition/merge on those records; it does not implement a B-tree or transactions.
Library 14 adds routing pages, and library 15 validates and reads one routing
root with map leaves. Neither manages a full index or transactions.
Library 16 stages limited two-level leaf updates, append-only split and
split-and-put, and adjacent merge with optional tail relocation in caller buffers.
It can also stage an empty root and leaf for a header-only database and choose
a size-aware split pivot. A separate verifier checks complete page ownership
only in the restricted single-tree layout.
The caller must enforce locking and exclusive page ownership,
coordinate every cache and explicitly journal changes; it is not a pager or
transaction manager. See `Human-AI/DatabaseArchitecture.md`.
Library 17 coordinates bounded journaled single-tree writes and bootstrap,
including planned splits and automatic deletion with adjacent tail-relocating
merges; callers still own locks, handles and other caches.
Library 18 stages a bounded set of existing non-header pages and can commit
them with caller-supplied growth or tail shrinkage in one journal transaction.
Its ordered batch operations copy the write set and publish only on success;
operation 13 combines removals and staging atomically.
Appended pages cannot be staged individually. It is not a general pager,
allocator or tree transaction manager; callers must hold the exclusive lock
continuously and coordinate all caches.
Library 19 validates and edits the fixed-root tree through a write set, with
read-your-writes and fixed-leaf batched mutations. It can choose a size-aware
split pivot, plan split-and-put and validate/commit caller-staged resizes;
it can atomically stage a split-and-put while returning the appended leaf, or
stage a merge-and-delete with tail relocation. Automatic put chooses an
in-place edit or split; automatic delete checks both neighbors for a fitting merge. The
caller still commits. General balancing and
allocation remain open.
Its commit validates immediately before journal publication; raw write-set
commits do not enforce tree invariants.
Windows journal publication remains unsupported. See
`Human-AI/DatabaseArchitecture.md` for its safety and failure requirements.
Windows journal discovery can detect an absent journal and has native Windows
tests. It now accepts generated single-dot-prefixed names; those new cases
still need native Windows testing. Existing journals still fail closed.
Library 20 provides provisional checksummed overflow-page fragments; library
21 validates, reads and checks ownership of chains through a cache or write
set, including proposed appended images, under the caller's lock; library 22
plans contiguous appended chains. They do not provide a general allocator;
library 24 uses them for a restricted tagged-value tree.
Library 23 encodes tagged inline and overflow references and can validate
their chain lengths and claim ownership. Existing map/tree APIs still treat
values as raw bytes.
Library 24 verifies a dedicated fixed-root tree whose values all use those
envelopes, accounting for every page, and can read both value kinds, stage inline edits and validate
and commit fixed-size changes, growth or caller-staged shrinkage. Inline edits include deletion. It can stage append-only overflow
inserts, stage deletion or inline replacement of a contiguous overflow tail
for a subsequent shrink commit, and stage replacements that fit existing
overflow chains. It can automatically choose and stage splits for inline
and append-only overflow inserts and merge adjacent leaves when the physical
tail is a leaf, including relocation of an unrelated tail leaf.
It can automatically choose tail relocation during a merge, including updating
the owning envelope or predecessor of a tail overflow page.
It can atomically stage an inline deletion and select a fitting adjacent merge.
It can delete arbitrary overflow chains or replace them inline by bounded
whole-file compaction, with write-set and journal space for the whole file.
It can grow an existing overflow value by rewriting its chain and appending
fragments, but cannot allocate free pages or perform all replacement forms.
Its next/floor key lookups validate ownership and scan every leaf. It does
not replace library 19's raw-value interface. Operations 33–40 verify,
commit, read and edit inline values in a fixed-size tree with one bitmap and
free pages. Operation 41 reuses one free page for a new overflow value or
inline replacement; operation 44 supports multiple free pages. Operations 42
and 43 reclaim bitmap-owned overflow chains when deleting or replacing inline.
Operation 45 atomically replaces an overflow chain using reclaimed and free
pages. Operations 46–48 select an inline split pivot, reuse a leaf page and
automatically choose between in-place insertion and splitting. Operations 49
and 50 merge adjacent leaves explicitly or after inline deletion. Operations
51 and 52 insert overflow values with explicit or automatic bitmap-backed
splits. Operations 53–56 validate and journal caller-planned bitmap-backed
file growth or shrinkage; operations 57 and 58 prepare bounded growth with
free appended pages and shrinkage of a free, unstaged tail. Automatic insert
retry and general resizing remain unsupported. Operation 59 prepares a new
bitmap-backed tree from a header-only file for a growth commit.
Library 25 provides a standalone checked allocation bitmap, initially all
allocated, with range growth, batched growth as free and free-only shrink.
It requires registry 12. Validation checks the full bitmap bytewise, including
padding and free counts, and uses bitwise counts for mixed bytes;
lowest-free allocation skips fully allocated bytes, free growth clears whole
bytes in bulk, and shrink validates all removed pages before bulk writes.
It is not a transactional allocator and does not verify ownership,
or protect metadata pages; library 24 integrates it in a restricted tree.
Source library 60 encodes individual bitmap-range descriptors and checks
pairwise compatibility or agreement with a loaded bitmap; it does not prove
global ownership or implement multi-bitmap allocation or transactions.
Source library 61 validates an in-memory sequence of these descriptors for
ascending disjoint ranges and unique bitmap page IDs, and finds a page's
range. It uses caller-owned mutable scratch and vector buffers, validates
the whole sequence on each call, and does not check page contents, file bounds,
global page ownership or transactions; see `Human-AI/DatabaseArchitecture.md`.
Source library 62 checks complete file-range coverage, bitmap contents and
allocation of every bitmap page, including cross-range ownership, using either
the cache or a write set's staged-or-original existing pages. It requires an
unchanged sequence, stable write set and correctly refreshed, exclusively
locked cache. It does not validate ordinary-page ownership, pending resize
images or transaction atomicity.
Source library 64 stages specific or lowest-free claims and releases across a
verified fixed-size range sequence. It protects bitmap pages but callers must
prove ordinary-page ownership and coordinate reference changes and commit;
pending resize images and persistent range routing are unsupported.
Source library 66 compares all cached or staged allocation bits with bitmap
pages and a complete caller-supplied ordinary-page ownership inventory. It
does not derive that inventory or validate reachability, references, resizing
or journal atomicity.
Source library 67 counts or fills a sorted inventory of root, leaf and overflow
pages for specified staged restricted trees; library 66 can compare it against
multi-bitmap allocation. The caller must account for omitted roots and other
reserved pages and validate graph semantics and commit separately.
Source library 68 combines staged tree inventory and multi-bitmap ownership
validation with an optional fixed-size journal commit. Callers must establish
complete roots and other reservations, validate graph semantics and observe
library 18's recovery and uncertain-commit rules; Windows publication fails
closed. It does not implement resizing or persistent bitmap routing.
Operation 45 scans canonical records across nine or ten caller-validated
catalog trees under shared record and byte limits and a per-tree footprint
limit. It does not establish ownership, table completeness or graph semantics;
discard outputs and scratch on failure. SQLite-backed validation remains
authoritative for the existing publication path.
Operation 46 stages a new inline integer node and its value together on a
disposable private set. Discard the set on any error; ownership, limits,
splitting, graph validation and commit remain caller responsibilities.
`stage_rooted_bitmap_integer_node` wraps it with a private copy and initial and
final SQLite-backed draft validation, not a general graph batch or commit.
Operation 47 similarly creates an inline text or byte node and value on a
disposable private set; byte constants require a ten-table catalog.
`stage_rooted_bitmap_constant_node` wraps operation 47 using the same
SQLite-backed validation and private-copy boundary as the integer wrapper.
`stage_rooted_bitmap_node` uses operation 14 with that boundary for a new
non-constant node; it does not split, update indexes or commit.
`stage_rooted_bitmap_edge` stages one new edge on a private copy with SQLite
draft validation, only for unindexed catalogs with no external reservations.
It never maintains adjacency indexes, splits or commits.
`stage_rooted_bitmap_create_batch` packs explicit-ID creations on a private
copy and uses GUBID operation 63 to compose operations 60–62 and 58, staging
nodes before edges for forward references, only without indexes or external
reservations. Python packs logical fields; GUBID encodes their records.
SQLite validates the initial and final views; this is not the general graph batch.
`stage_rooted_bitmap_create_batch_gubid_draft` is an experimental SQLite-free
validation variant with the same staging limits. GUBID operation 64 composes
draft checks and creation; Python checks ownership and table mapping around
it. It does not authorize publication or replace the SQLite-backed path.
Its default-off `allocate_overflow` uses operation 250 for direct GUBID graph
creation and draft validation; operation 251 optionally compacts creation
targets first on the same private copy. The three-phase wrapper's independent
default-off `allocate_creation_overflow` uses library 79 operation 1 to coordinate
optional creation-target compaction and all three validated GUBID phases on one
private copy, with runtime-selected update and removal overflow modes.
Separate library 78 operation 1 checks that ordered creation entries exactly
match grouped node and edge streams under explicit entry and byte-work limits.
Library 79 applies that check before delegating automatic compaction and graph
phases to library 68 operation 253.
Library 79 operation 2 plans a free leaf, chooses a fitting pivot and stages a
bounded private split; it does not insert the pending record. Callers validate
ownership and reservations and discard the private set and scratch on failure.
`split_rooted_bitmap_leaf_gubid_auto` adds the ownership checks and private-copy
boundary around this primitive; it still does not insert, update indexes or publish.
The inline and overflow auto-split helpers can opt in to this split planner
through `gubid_split_planning`; their default remains the existing planner.
Library 79 operation 3 inserts one inline record with compact-and-split retry
on a disposable private set. It rejects replacements and does not validate
whole-graph semantics, stage overflow values, update indexes or publish.
Operation 4 applies a bounded stream of new physical node, constant and
signed-edge inline records using that primitive. It enforces record, byte,
split and staged-page limits; the caller owns the private draft and validates
the complete graph, ownership and reservations.
`stage_rooted_bitmap_create_batch_gubid_draft` can opt in to bounded inline
creation splitting with `auto_split_creations` and `max_splits`. Python packs
logical fields and validates the initial and final private graph; this
mode can separately opt in to overflow allocation but not precompaction.
The experimental three-phase wrapper also offers this creation mode through
`auto_split_creations` and `max_creation_splits`; GUBID coordinates it with
update/removal stages on a private copy. Node-update splitting is a separate
opt-in; other updates and removals cannot split. Failed drafts must be discarded.
Library 79 operation 5 probes whether a new leaf envelope fits directly,
after compaction, or not at all without staging the write set. It rejects
existing keys and does not establish ownership or allocate overflow pages.
Operation 6 uses that probe to compact or split before allocating and linking
one oversized node, text constant or byte constant on a disposable draft.
It is a physical-record primitive, not complete graph-batch coordination.
Operation 7 stages a bounded physical creation stream containing both inline
and oversized node or constant records, with per-record overflow-page and
overall split budgets. The caller validates and owns the complete draft.
Operation 8 validates the initial graph, stages split-capable physical
creations and invokes the validated update/removal phases in one GUBID call.
Its physical stream requires each constant-kind node to be immediately
followed by its matching constant. The split-creation wrapper reaches it
through 79:63 when node-update splitting is disabled; Python packs logical
fields and performs pre/post ownership checks.
Operation 9 replaces one existing inline record with compact-and-split retry.
When needed, it temporarily removes the old record from the disposable draft
before replanning the split. Callers coordinate old overflow reclamation,
ownership and graph validation, and discard the private draft on failure.
It does not update indexes or publish.
`replace_rooted_bitmap_inline_gubid_auto` exposes this primitive with a
private-copy boundary and pre/post ownership checks; it rejects missing keys
and overflow-backed old values. Graph and index validation remain separate.
Operation 10 stages an ordered bounded stream of inline replacements for one
tree with a shared split budget. Each key must exist when visited; the caller
handles old overflow chains and discards the private draft on any failure.
`replace_rooted_bitmap_inline_batch_gubid_auto` exposes it on a private copy,
checking ownership and requiring existing inline values. Repeated keys retain
their stream order; graph and index validation and publication remain separate.
Operation 11 resolves ordered node intention and activation updates and
stages inline replacements with a shared split budget. It rejects old and new
overflow nodes. The caller validates the graph and ownership around the
private draft; it does not maintain indexes or publish.
`stage_rooted_bitmap_node_updates_gubid_draft` can opt in with
`auto_split_updates` and `max_splits`; the wrapper checks graph semantics and
ownership before and after. This mode cannot allocate or reclaim overflow.
Operation 12 combines split-capable node updates with other graph-update
families on a private draft, using a shared operation budget and validating
graph semantics. Its other-update stream must exclude node-family entries;
ownership, indexes and publication remain separate.
`stage_rooted_bitmap_graph_updates_gubid_draft` offers this through
`auto_split_node_updates` and `max_node_splits`. This mode excludes update
precompaction, compacted replacement of other families, and overflow modes.
Operation 13 follows split-node graph updates with a separately validated
removal phase under one operation budget. Failed private drafts and outputs
must be discarded; overflow reclamation and publication remain unsupported.
`stage_rooted_bitmap_updates_and_removals_gubid_draft` can opt in through
`auto_split_node_updates` and `max_node_splits`, with private-copy ownership
checks. Update precompaction and overflow modes cannot be combined with it.
Operation 14 combines split-capable inline/overflow creations with
split-capable inline node updates and validated removals, using separate
split budgets and a shared logical operation budget. Callers must validate
ownership and discard failed private drafts; indexed mutation and publication
remain unsupported.
The three-phase draft wrapper uses 79:62 for node-only split phases, including
the case formerly routed directly to operation 14.
Operation 15 stages an ordered physical replacement stream across catalog
trees with a shared split budget, validating each record for the catalog
version. The caller coordinates old overflow reclamation and validates
ownership, graph semantics and indexes; failed private drafts are discarded.
`stage_rooted_bitmap_catalog_replacements_gubid_draft` adds private-copy
ownership and draft-graph checks, and rejects missing and overflow-backed
old values. It remains unindexed and non-publishing.
Operation 16 stages ordered logical integer, text and hexadecimal byte
constant updates with a shared split budget. It rejects overflow-backed old
constants and oversized new records. Callers validate ownership and graph
semantics and discard failed private drafts; indexes and publication remain
unsupported.
`stage_rooted_bitmap_constant_updates_gubid_draft` offers this with
`auto_split_updates` and `max_splits`, validating the draft and ownership
on a private copy. Overflow allocation and reclamation cannot be combined
with this mode.
Operation 17 coordinates split-capable node and constant updates followed by
metadata and edge updates, with separate split budgets and one shared
operation limit. It groups updates by family, validates the graph, and
requires caller-owned private drafts and ownership checks. Overflow updates,
indexes and publication are unsupported.
The graph-update wrapper invokes operation 17 when both
`auto_split_node_updates` and `auto_split_constant_updates` are enabled;
`max_node_splits` and `max_constant_splits` are independent.
Operation 18 follows these updates with validated removals under a shared
logical operation budget. Callers validate ownership and discard failed
private drafts and outputs; overflow modes, indexes and publication remain
unsupported.
The update/removal wrapper invokes operation 18 when both node and constant
splitting are enabled, with independent split limits and private-copy
ownership checks; with removal-chain reclamation it invokes operation 20.
Operation 19 combines split-capable inline/overflow creations, split node
and constant updates, and validated removals, with three independent split
budgets and one shared logical operation budget. Callers validate ownership
and discard failed private drafts and outputs; update overflow modes, indexes
and publication remain unsupported.
The three-phase wrapper uses 79:61 for these joint split phases, validating
ownership around a private copy.
Operation 20 combines split-capable inline node and constant updates with
removal-chain overflow reclamation under one operation budget. It is a
low-level private-draft operation: callers validate ownership and discard
failed drafts and outputs. Update overflow, indexes and publication remain
unsupported.
Operation 21 adds split-capable inline/overflow creations before operation 20,
with independent split and overflow limits. The unindexed three-phase
wrapper reaches it through 79:61 when applicable; callers still require
ownership validation.
Operation 22 combines inline node splitting with constant overflow allocation
and reclamation; operations 23 and 24 provide allocation-only and
reclamation-only variants. The update-only graph draft supports these modes.
Constant splitting, indexed changes and publication remain unsupported.
Operation 25 adds a validated removal phase and independent removal-chain
reclamation; the unindexed update/removal draft supports these combinations
when constant splitting is disabled.
Operation 26 adds split-capable creations before those phases; the unindexed
three-phase draft supports this combination when constant splitting is disabled.
Operation 27 retires a bounded overflow chain using scoped workspaces.
Operation 28 combines split-capable inline node replacements with reclamation
of old overflow-backed node records. These low-level operations require
caller-validated ownership, a stable exclusive view and failed-draft disposal;
the standalone node-update draft uses operation 28 when splitting and old
overflow reclamation are enabled. Operations 29 and 30 combine this with
reclamation-only and allocation-plus-reclamation constant updates,
respectively, in the unindexed graph-update draft. Operations 31 and 32 add
removals and split-capable creations respectively; unindexed multi-phase drafts
use them when update reclamation is enabled. Library 80:8 collects edge-pair snapshots
around 79:32; indexed node-split drafts now use 80:26. New node overflow allocation with splitting
is available at low level in 79:33 (reject old overflow) and 79:34 (reclaim
old overflow). The standalone node-update draft uses these when allocation and
splitting are enabled. Operations 35 and 36 combine node and constant overflow
allocation with splitting, without or with old-chain reclamation respectively;
the unindexed graph-update draft uses them. Operations 79:37 and 79:38 add
removals and creations respectively for unindexed multi-phase drafts. The
node-split three-phase draft selects 79:38 through 79:62 when appropriate;
indexed drafts use 80:26. None publishes.
Low-level operations 79:39–41 combine split-capable constant replacements
with old-chain reclamation, new overflow allocation, or both. Callers validate
ownership and discard failed private drafts; the standalone constant-update
draft uses these operations. Operations 79:42–44 combine node and constant
splits with allocation, reclamation, or both in the unindexed graph-update
draft. Operations 79:45–46 add removals and creations for unindexed
multi-phase drafts; indexed joint-split drafts without bindings use 80:25.
Low-level 79:47 inserts physical export and import records with bounded
splits. The caller validates references, binding semantics, ownership and
reservations and discards a failed private draft. The unindexed
`stage_rooted_bitmap_binding_inserts_gubid_draft` wrapper validates the
experimental draft before and after insertion; it does not publish.
Low-level 79:48 stages validated graph phases before bounded binding inserts
under one shared operation limit. The unindexed three-phase draft wrapper
supports physical binding inserts with all three split modes enabled. Callers
discard failed private drafts; publication remains separate.
Low-level 80:11 captures pre/post edge-pair snapshots around 79:48; it does
not maintain indexes or publish.
Binding-insert inputs may be physical tuples or logical `export`/`import`
dictionaries with explicit node IDs. Standard imports are checked against the
bundled catalog; draft validation is not executable/library validation.
Library 79:49 encodes bounded fixed-width logical binding fields into 79:47
physical frames using GUBID codecs. It does not stage records or validate
catalog membership, reserved IDs, references or executable/library semantics;
discard its output after failure. The binding-insert and three-phase draft
wrappers use it for logical inputs, including mixed logical and physical
streams. Python validates standard imports and packs supplied physical frames.
Library 79:50 encodes bounded logical signed edges into physical creation
frames, including the zero and minimum-ID special keys. It does not stage,
validate graph references or indexes, or publish; discard output on failure.
The combined creation encoder uses it for edge creations.
Library 79:51 encodes bounded logical non-constant nodes into physical
creation frames, validating UTF-8. It does not stage or validate graph/index
semantics; discard output on failure. The ordered-stream encoder uses it for
non-constant nodes.
Library 79:52 encodes bounded logical integer nodes into adjacent node and
integer creation frames. It does not stage or validate graph/index semantics;
discard output on failure. The ordered-stream encoder uses it for integers.
Library 79:53 encodes bounded text or byte nodes into adjacent node/value
creation frames, checking UTF-8 and requiring ten tables for bytes. It does
not stage or validate graph/index semantics; discard output on failure.
The ordered-stream encoder uses it for text and bytes.
Library 79:54 encodes an ordered tagged stream of logical nodes into
creation frames, preserving adjacent constant node/value pairs. It allocates
temporary buffers per node, does not stage or validate graph/index semantics,
and requires output disposal on failure. The combined creation encoder uses
it for ordered node streams.
Library 79:55 combines ordered node and edge streams through 79:54 and 79:50,
writing node frames before edge frames. It bounds the streams separately,
uses temporary buffers and does not stage, publish or validate ownership,
graph semantics or indexes. Discard its output after failure; the standalone
split-creation draft uses it through 79:56, graph-and-binding drafts through
79:57 and split-capable three-phase drafts through their respective coordinators.
Library 79:56 composes logical creation encoding and split-capable physical
staging on a disposable private write set. The caller supplies the exact
physical stream size and validates ownership, mapping, reservations,
graph semantics and indexes; discard private state on failure. It does not
maintain indexes or publish. The standalone split-creation draft uses it
through 79:59.
Library 79:57 composes logical creation encoding with split-capable graph and
binding phases. Callers supply the exact physical stream size and validate
ownership, reservations and executable/library semantics; discard private
drafts and outputs after failure. It neither maintains indexes nor publishes. The
unindexed split-capable graph-and-binding draft uses it through 79:60.
Library 80:12 collects pre- and post-phase edge pairs around 79:57. It neither
maintains indexes nor publishes; callers validate parity and discard failed
private drafts and outputs.
Library 79:58 sizes ordered logical creation streams, reporting node frame and
record bytes and logical and physical node counts. It checks framing and
budgets, not field or graph semantics; discard outputs on failure. Draft
split-creation and split-capable three-phase wrappers use it directly or
through their coordinators.
Library 79:59 composes sizing, encoding and split-capable creation staging on
a disposable private write set. Callers validate ownership, reservations,
graph semantics and indexes and discard private state on failure. It does not
maintain indexes or publish; the standalone split-creation draft uses it.
Library 79:60 combines logical creation sizing with graph and binding phases.
Callers validate ownership, reservations and executable/library semantics and
discard private drafts and outputs on failure. It does not maintain indexes or
publish; the unindexed graph-and-binding draft uses it.
Library 80:13 collects pre/post edge-pair snapshots around 79:60. It does not
maintain indexes or publish; callers validate parity and discard failed private
drafts and outputs.
Library 79:61 sizes and encodes logical creations before split-capable joint
graph phases, selecting existing coordinators for the requested overflow
modes. Callers validate ownership and reservations and discard private drafts
and outputs after failure. No index edits or publication; unindexed joint
split-capable graph drafts use it.
Library 80:14 collects edge-pair snapshots around 79:61. It does not maintain
indexes or publish; callers validate parity and discard failed private drafts
and outputs.
Library 79:62 sizes and encodes logical creations before split-capable node
graph phases, selecting existing coordinators for the requested overflow
modes. Callers validate ownership and reservations and discard private drafts
and outputs after failure. No index edits or publication; unindexed node-split
graph drafts use it.
Library 80:15 collects edge-pair snapshots around 79:62. It does not maintain
indexes or publish; callers validate parity and discard failed private drafts
and outputs.
Library 79:63 sizes and encodes logical creations before graph phases without
update splitting. Callers validate ownership and reservations and discard
failed private drafts and outputs. It does not maintain indexes or publish;
unindexed drafts use it.
Library 80:16 collects pre/post edge-pair snapshots around 79:63. It does not
maintain indexes or publish; callers validate parity and discard failed
private drafts and outputs.
Library 79:64 sizes and encodes logical binding fields before split-capable
insertion. Callers validate standard-catalog membership, references,
semantics, ownership and reservations and discard failed private drafts.
It does not publish; the standalone binding draft uses it for all-logical
inputs. Physical inputs retain their existing staging path.
Library 79:65 sizes and encodes logical bindings before self-sized graph and
binding phases. Callers validate standard-catalog membership, references,
semantics, ownership and reservations and discard failed private drafts.
It does not maintain indexes or publish; unindexed graph drafts use it for
all-logical bindings.
Library 80:17 collects pre/post edge-pair snapshots around 79:65. Callers
validate parity and discard failed private drafts and outputs. It does not
maintain indexes or publish. Unindexed physical binding streams use 79:60.
Library 79:66 encodes logical binding fields and interleaves them with
physical frames according to a bounded segment plan. It checks framing and
limits, not physical record semantics, standard-catalog membership or graph
references. Python still packs fields and the segment plan; callers discard
failed outputs.
Library 79:67 sizes, encodes and inserts mixed bindings with bounded splits.
Callers validate standard-catalog membership, references, semantics,
ownership and reservations and discard failed private drafts. It does not
publish; the standalone binding draft uses it for mixed inputs.
Library 79:68 sizes and encodes mixed bindings before self-sized graph and
binding phases. Callers validate standard-catalog membership, references,
semantics, ownership and reservations and discard failed private drafts.
Unindexed graph drafts use it for mixed inputs. It does not maintain indexes
or publish.
Library 80:18 collects pre- and post-phase edge-pair snapshots around 79:68.
The caller validates graph/index parity, discards failed private drafts and
outputs, and separately applies index edits and publishes. Indexed graph
drafts can use it with 80:2.
Library 80:19 composes 80:18 with 80:2 on a disposable private write set.
Callers validate ownership, reservations, graph semantics and initial/final
index parity and discard failed drafts and outputs. It does not publish or
resize.
Library 80:20 sizes and scopes its own pre/post edge-pair snapshots before
staging both indexes around mixed graph-binding phases. Callers validate
ownership, reservations, graph semantics and initial/final index parity and
discard failed drafts and outputs. No publication or catalog resize.
Library 80:21 sizes and scopes edge-pair snapshots for joint-split graph phases
without bindings and stages both indexes. Callers validate ownership, reservations,
graph semantics and initial/final index parity and discard failed drafts and
outputs. No publication or catalog resize.
Libraries 80:22 and 80:23 respectively size and scope pair snapshots for
node-split and unsplit-update graph phases, then stage both indexes. Callers
validate ownership, reservations, graph semantics and initial/final index parity
and discard failed drafts and outputs. No publication or catalog resize.
Library 80:24 collects bitmap directory descriptors and scopes their numeric
vector in GUBID around 80:20. Callers validate ownership, reservations, graph
semantics and initial/final index parity and discard failed drafts and outputs.
Indexed drafts use it for physical, logical, mixed and empty binding streams
and refresh index reservations. No publication or catalog resize.
Library 80:25 similarly scopes directory workspaces around 80:21. Indexed
joint-split drafts without bindings use it and refresh index reservations.
Libraries 80:26 and 80:27 similarly scope directory workspaces around 80:22
and 80:23. Indexed drafts use them and refresh index reservations.
Library 80:6 collects exact-sized pre/post edge-pair snapshots around 79:21;
it does not maintain indexes or publish.
`stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft` stages graph
phases and index maintenance on private copies. Python packs inputs,
validates ownership and reserves both indexes; experimental
GUBID draft validation and index parity checks run without SQLite. Every graph
phase must be valid. With creation splitting but no node-update splitting, indexed phases use
80:27 and unindexed phases use 79:63. Node-only and joint update splitting use
80:26 and 80:25 respectively for indexed drafts without bindings; their underlying graph
coordinators select the appropriate overflow modes.
Publication is separate.
Library 80:2 combines sorted edge-pair differences and split-capable dual-index
staging on a private write set using scoped native workspaces. It does not
validate graph/index parity or publish; callers discard failed drafts.
`stage_discoverable_rooted_bitmap_create_edit_remove_gubid_draft` applies the
same approach to version 3 discovered indexes through a private version 2
projection, reserving the manifest and restoring the version 3 directory
before final validation.
`validate_discovered_rooted_bitmap_catalog_gubid_draft` validates version 2
or version 3 drafts and any discovered indexes without SQLite; it does not
validate executable/library semantics or authorize publication.
Operations 246–248 separately stage new logical nodes and constants directly,
and operation 249 composes them with edges. Callers validate ownership and
semantics and discard failed private sets.
Operation 51 composes bounded node-keyed reference and constant-kind checks
across the catalog trees; ownership, records and other graph checks remain
separate. The experimental draft validator calls it without replacing the
SQLite-backed publication validation.
Operation 52 collects staged physical edges and checks their endpoints and
containment cycles in one call after a bounded sizing scan; ownership, other
catalog checks and indexes remain separate.
Operation 53 composes metadata validation and public-export ID uniqueness
checks with scoped temporary vectors. It does not validate ownership or
replace the other catalog checks.
Operation 54 counts and validates staged graph edges using scoped temporary
buffers; ownership and index parity remain separate.
Operation 55 composes canonical-record and draft graph checks. Python still
establishes rooted ownership; this experimental path does not authorize
publication, index parity or a database switch.
Operation 56 supplies its scratch buffers with scoped cleanup. The caller
still provides the totals buffer and establishes the same safety boundaries.
Operation 57 checks the exact nine- or ten-table directory mapping; rooted
ownership, catalog records and graph semantics are separate checks.
Operation 58 encodes packed logical edge fields and stages new edges on a
disposable private set. Negative ID and position values use a sign and
negative-one-minus-magnitude encoding. Graph checks, indexes and publication
remain caller responsibilities.
Operation 60 encodes and stages packed non-constant logical nodes with scoped
record buffers; ownership, graph semantics and publication remain separate.
Operation 61 similarly stages packed logical integer nodes and constants;
negative values use negative-one-minus-magnitude.
Operation 62 similarly stages packed logical text or byte nodes and constants,
validating UTF-8; byte constants require ten tables.
Source library 69 encodes individual checksummed bitmap-directory pages with
locally validated descriptors and a next-page ID. It does not traverse chains,
validate cross-page ordering or ownership, or integrate with the catalog.
`read_bitmap_directory` reads a bounded stable staged chain and validates its
assembled sequence, but does not check coverage or page ownership.
`validate_bitmap_directory` also validates the staged trees and bitmap
ownership, automatically including discovered directory pages. Its caller
must supply all roots and other reservations and validate graph references;
it does not commit or reserve anything.
`commit_bitmap_directory` composes that discovery with library 68's journal
commit and a staged-page budget. Its native errors name the exact journal for
recovery; callers must handle uncertain outcomes and retain the same locks.
`stage_bitmap_directory` atomically stages a validated descriptor sequence in
caller-selected directory pages. Callers must coordinate allocation, head
references, obsolete pages and final ownership before committing.
`claim_and_stage_bitmap_directory` claims free directory pages and stages
their images on a private write-set copy, leaving the original unchanged on
pre-replacement failure. Head references, old-page reclamation and final
ownership and graph validation remain caller responsibilities.
`release_bitmap_directory` retires a caller-specified chain and stages its
bitmap releases on a private copy. Callers must remove references and validate
the replacement, ownership and graph before commit.
Source library 70 encodes provisional `GUBIDD02` root pages referencing a
bitmap-directory head. It is not compatible with existing `GUBIDD01` catalogs
and does not itself follow or validate the chain.
Rooted validation and commit helpers derive roots and head from staged page 1;
callers must still validate required tables, graph semantics and reservations.
`replace_rooted_bitmap_directory` stages a new chain, head update and old
chain release on a private write-set copy and validates final ownership. It
requires unchanged bitmap descriptors and does not commit or validate graph
semantics or other references to the old chain.
`bootstrap_rooted_bitmap_directory` stages empty trees and a directory in an
unpublished fixed-size file with preinitialized bitmaps and a zero page 1.
It does not initialize graph records, grow or publish the file, or migrate a
catalog; commit and semantic validation are separate.
`stage_rooted_bitmap_tree` claims pages and adds an empty tree and root entry
using a private write-set copy; record initialization, graph semantics and
commit remain separate.
`release_rooted_bitmap_tree` reclaims a specified tree's root, leaf and
overflow pages on a private copy, retaining at least one tree. Callers retire
references and validate graph semantics before commit.
`stage_rooted_bitmap_inline` stages a fitting inline tree value with rooted
ownership checks. `reclaim_overflow=True` releases a replaced overflow chain.
It does not split leaves, allocate overflow pages or validate graph semantics.
`stage_rooted_bitmap_inline_compact` retries a bounds-failed inline put after
compacting its leaf on a private copy; it does not split or commit.
`stage_rooted_bitmap_inline_auto` additionally chooses a size-aware split and
currently free leaf on a private copy. It does not grow the file, commit or
validate graph semantics.
`get_rooted_bitmap_value` reads a bounded inline or overflow value from a
validated rooted view, returning `None` for absence and bytes for presence.
`scan_rooted_bitmap_values` materializes all key/value pairs in ascending
order with explicit count and byte limits; it revalidates for every value.
`validate_rooted_bitmap_catalog` checks required nine- or ten-table layouts,
canonical records and SQLite-backed draft or compiler semantics. Its
multi-bitmap preflight retains per-tree routing limits; it does not commit.
`commit_rooted_bitmap_catalog` validates the selected profile before the
rooted journal commit; lower-level commits can bypass this validation.
`export_rooted_bitmap_catalog_sqlite` validates a locked rooted view and
publishes a new SQLite database without replacement using a same-filesystem
hard link in a trusted directory.
`import_snapshot_to_rooted_bitmap_catalog` privately stages a pinned SQLite
snapshot into an empty bootstrapped rooted catalog and validates and compares
the result before replacing its write set; use `CatalogSnapshot` with
`multi_bitmap=True` for sources exceeding one bitmap. Creation and commit are separate.
`stage_rooted_bitmap_catalog_edits` atomically stages bounded ordered physical
record puts/deletes, validating the initial and final catalog profiles.
`stage_rooted_bitmap_graph_batch` stages the graph-helper batch format through
an in-memory SQLite view and private rooted write set; commit remains separate.
`gubid.native_build.build_rooted_catalog_libraries` builds a matching shared
runtime bundle for rooted helpers under a fresh build name.
`apply_rooted_bitmap_graph_batch` stages and commits the validated batch in one
call; journal errors can require exact-journal recovery.
`rooted_bitmap_graph_edges` reads bounded incoming or outgoing edges in graph
order by scanning all signed-edge partitions; it is not an adjacency index.
`rooted_bitmap_graph_edges_page` adds a continuation cursor but still scans
and materializes the matching edges on every page.
`delete_rooted_bitmap_value` stages a key deletion with rooted ownership checks,
or leaves the write set unchanged if absent. `reclaim_overflow=True` releases
the deleted chain across bitmap ranges. It does not merge leaves or validate
table and graph semantics.
`stage_rooted_bitmap_overflow` stages a value on caller-selected free or
explicitly reclaimed pages with rooted ownership checks. It does not select
pages, split leaves, resize, commit or validate table and graph semantics.
`split_rooted_bitmap_leaf` stages a caller-planned pivot and free-page split;
insert retries, pivot selection, balancing and graph validation are separate.
`plan_rooted_bitmap_pages` selects lowest free pages on a private copy without
reserving them; retain the stable lock and view until claiming those pages.
`stage_rooted_bitmap_overflow_auto` plans currently free pages and stages an
overflow value; it cannot plan pages reclaimed from the value being replaced.
`stage_rooted_bitmap_overflow_auto_split` additionally plans a leaf and stages
a size-aware split when the envelope cannot fit; it does not resize or commit.
`merge_rooted_bitmap_leaves` merges a selected leaf with its fitting right
neighbor and reclaims that page; graph validation and commit remain separate.
Library 26 can stage bitmap claims with page images and stage releases in a
write set; the caller must coordinate reference changes, ownership and commit.
Library 27 encodes provisional graph node and edge records, including full
signed 64-bit fields. Operations 13 and 14 validate intention UTF-8; the
byte-oriented operations do not. Graph indexes, transactions and migration
are not implemented.
Library 28 validates UTF-8 byte-buffer ranges and encodes or decodes Unicode
scalars; it does not normalize or perform grapheme segmentation.
Source library 59 counts, indexes, slices, concatenates, compares and searches UTF-8 text
by Unicode scalar. Slices borrow input storage; concatenations use bytes
runtime allocations. It repeatedly scans with naive substring search, does not normalize or collate by
locale, and is not performance-qualified; see `Human-AI/BinaryData.md`.
Library 29 inserts, reads, deletes, atomically replaces and scans IDs of node
records in a dedicated bitmap-backed tree; it is not a graph database.
Library 30 provides analogous positive-ID edge operations in a separate
tree, without referential integrity, adjacency indexes or graph transactions.
Both stores offer a full-record validation scan, which repeatedly scans the
tree and allocates each complete record.
Library 32 provides provisional signed-int64, UTF-8 text and byte constant
record codecs. Libraries 33, 34 and 55 store them in separate restricted trees,
without graph-wide transactions. Library 35 checks their node references and kinds
across stable locked views; see
`Human-AI/DatabaseArchitecture.md`.
Library 36 encodes provisional singleton metadata records and library 37
stores them in a separate restricted tree, without reference checks or
graph-wide transactions. Library 38 checks entry references across locked
views but does not check function semantics; see `Human-AI/DatabaseArchitecture.md`.
Library 39 provides provisional export/import codecs; libraries 40 and 41
store bindings in separate restricted trees without reference checks or
export uniqueness enforcement. Library 42 checks both across stable locked
views but does not enforce them during later edits.
Library 43 validates ownership across multiple caller-supplied roots, stages
fixed-leaf inline edits and can journal them together. It does not persist
roots, allocate, split, or enforce graph constraints.
Library 44 provides a provisional checksummed table-root directory page;
library 45 derives roots from it for verified inline shared-tree edits and
fixed-size journal commits, can bootstrap empty shared trees, and reads or
scans values by table ID. Allocation and graph constraints remain open.
Library 46 checks typed records over seven provisional shared code tables;
it inherits fixed-leaf limits and does not enforce graph integrity or support
nonpositive edge IDs. SQLite remains authoritative.
Library 47 validates shared catalog records, selected references, constant
kinds, export ID uniqueness and containment cycles against a stable locked
view, with a restricted validated journal commit; lower-level operations
can bypass it and general transaction support remains open.
Libraries 48 and 49 represent all signed edge IDs in three trees and validate
the resulting nine-table graph before a restricted commit. Library 47 rejects
that layout except for its explicitly partial operation 4. Allocation,
splitting, migration and native Windows journal publication remain open.
Library 50 stages inline puts, automatic leaf splits and fitting adjacent
leaf merges using shared bitmap pages. Library 51 also offers atomic
deletion-and-merge for catalog records. It checks typed records and signed edges on
put, can split a leaf for a new overflow record or inline replacement, and
reclaims overflow pages on deletion. Library 52
journals bounded shared-tree growth and free, unstaged tail shrinkage;
library 53 validates the signed-edge graph before either resize.
Neither retries inserts. Routing-page splits and overflow mutations remain
open except for library 54's shared overflow insertion, reclamation and
replacement, which library 51 uses for checked records.
Library 31 validates edge endpoints against a separately locked node store;
its second operation also rejects containment cycles using a caller workspace.
It does not provide a shared transaction or semantic validation.
Build data belongs in `build/compiled-data/` and uniquely named test
executables in `build/test-versions/`; use `python -m gubid build` and do not
overwrite earlier versions. Exceptions have types and hierarchies but no payloads;
pointer execution and a full editing helper
are not implemented. The initial `graph-apply` command supports atomic
ID-based graph batches with optional compiler-subset validation and builds
initialized locals, additional variable and argument references, and assignments.
The `call` builder can attach a call to a block using `block` and `position`.
Its `activation` operation updates a node's stored 0/1 flag; inactive-node
execution semantics remain unsupported.
`function-inspect` summarizes local call graphs, argument bindings and
intentions, including potential recursive groups in the static graph.
These groups include inactive calls and do not resolve external implementations.
See `Human-AI/Architecture.md` for limits.
The numeric handle API does not implement a final pointer type or
object-reference family. Shared and static GUBID libraries and local bindings are
implemented for this subset; see `Human-AI/Libraries.md`. See
`Human-AI/Distribution.md` for the installed CLI, bundled standard library,
and pinned standard import origins; see `Human-AI/FileIO.md` for I/O behavior
and limitations. See
`Human-AI/IntegerSubset.md` for the supported grammar,
`Human-AI/MemoryArchitecture.md` for proposed numeric and object pointer
families, and `Human-AI/Architecture.md` for validation scope. Run
`python -m unittest discover -s tests` for its tests.

When changing a feature or decision, update the requirements/decision record,
this skill, `knowledge/language-graph.json`, architecture and relevant tests
together. Never present an unanswered proposal as an established language
rule. Keep the graph's descriptive strings separate from program entity IDs.
