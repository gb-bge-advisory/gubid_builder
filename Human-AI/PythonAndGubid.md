# Why Python is still present

## Short answer

The intended database is **implemented in GUBID**, not a Python database.
That goal is not yet achieved. The current experimental database combines
GUBID-authored native storage libraries with substantial Python coordination,
and several important graph operations still depend on Python and SQLite at
runtime. It would be inaccurate to call it an independently usable GUBID
database today.

Python was used to bootstrap the language, construct graph-form GUBID programs,
test storage components and reuse the existing graph helper while the native
engine was incomplete. During the recent index integration, too much logic
remained in Python. Those steps are useful prototypes and tests, but they are
not the final implementation requested.

## What actually runs in GUBID

GUBID programs are structured graphs, not human-written text files.
Python scripts such as
[`generate_multi_bitmap_transaction.py`](../scripts/generate_multi_bitmap_transaction.py)
construct those graphs; the generated graph is GUBID code, not Python code
executed as the database algorithm. The current Python compiler and build
tools compile GUBID graphs to C and native libraries; see
[`gubid/build.py`](../gubid/build.py). Generated C and platform runtime
primitives are implementation outputs and dependencies, not a claim that the
engine is written entirely in Python.

Examples of GUBID-authored storage pieces are the page cache and write set
(libraries 11 and 18), private batch free-page selection, claims and retirement
(64), multi-bitmap
validation, commit, private inline/deletion/overflow staging and retirement,
and catalog record validation for inline and overflow values (68), adjacency
keys, leaves, routing and tree checks (71-74), manifest and versioned
directory codecs (75-76), and staged index discovery, tree checks, key paging,
limited existing-leaf edits, private leaf splits, endpoint transitions and
primary/index parity checks (77). Python still packs caller-supplied logical
rows and coordinates ownership and the stable view; GUBID library 77 collects
index reservation page IDs, traverses bitmap-directory chains and transfers
reservation IDs into ownership vectors for discovered checks, and libraries 68, 77 and 71 scan catalog edge
trees, extract, sort, encode and validate their index keys.
SQLite-backed indexed staging also uses the GUBID directory reader when
preparing batched index writes; its graph staging remains SQLite-backed.
Library 77:36 combines bounded bitmap-directory collection with scoped
tree/bitmap ownership validation in experimental GUBID draft validation.
Python still provides complete roots and external reservations, holds the
stable view and coordinates discovered-format projections.
Library 77:37 scopes the temporary page and key buffers used by the
version-three index metadata inspector's reservation discovery passes.
Library 77:38 scopes explicit-root primary/index parity, endpoint and
containment checks; explicit-root validators use it after catalog validation.
Library 77:39 similarly scopes discovered-format parity and graph-edge
checks; discovered validators use it after projected catalog validation.
Library 77:40 collects explicit index root and leaf reservations with scoped
workspaces. Indexed validators and graph drafts use it before ownership
checks and refresh reservations after staging.
Library 77:41 composes explicit index reservation collection with directory
and bitmap ownership validation in indexed draft catalog validators.
Library 77:42 scopes explicit indexed draft ownership, catalog validation and
index parity together; explicit-root draft validators use it.
Library 77:43 discovers a present version-three index manifest and scopes
private projection and indexed draft validation in discovered draft validators.
Non-draft discovered validation retains its separate version-three parity path.
Library 77:44 scopes unindexed directory ownership and draft catalog
validation in rooted draft catalog validators.
Library 77:45 scopes private projection and draft validation for discovered
version-three catalogs without an index manifest.
Library 77:46 combines discovered index reservations with directory and
bitmap ownership in version-three metadata inspection.
Library 77:47 scopes versioned metadata discovery, root collection and
ownership validation in metadata inspection.
Library 77:48 composes ownership inspection and directory-page collection,
revalidating ownership on each pass. The inspector uses 77:49 to collect page
IDs from an unchanged 77:47 summary on the same stable exclusive view without
repeating ownership validation.
Library 68:254 finds the greatest physical key at or below a positive bound in
a previously validated staged tree. Library 68:255 plans automatic node IDs,
skipping all supplied explicit requests. Library 68:259 accepts strictly
increasing explicit IDs and scans them linearly. A Python test-facing wrapper
validates version-two drafts and calls 68:264, which sorts unordered requests
in scoped GUBID workspaces and calls 259; planning does not reserve or stage IDs.
Library 68:256 finds the first physical key of a validated staged tree;
68:257 uses the signed-edge partitions to plan automatic edge IDs. Its
bounded plan fails on int64 exhaustion rather than using SQLite's random
rowid fallback. Library 68:261 scans numerically sorted explicit signed IDs
linearly. `plan_rooted_bitmap_edge_ids_gubid` uses 68:265 after version-two
draft validation; 265 sorts unordered requests in GUBID and calls 261. The
plan does not reserve or stage IDs.
Library 68:258 composes both plans under a combined operation limit; 68:260
uses the sorted node planner and 68:262 uses both sorted planners. Library
68:263 sorts unordered requests in scoped GUBID workspaces and calls 262. None
validates the catalog or reserves identities. `plan_rooted_bitmap_graph_ids_gubid`
uses 263 after version-two draft validation.
An unindexed automatic-identity creation draft combines node and edge plans,
using 68:263 and returning edge IDs in input order without publication;
explicit-index and discoverable-index variants also maintain adjacency indexes.
Those indexed variants use 77:50 to combine index ownership, draft validation
and identity planning in GUBID. The caller supplies complete external
non-index reservations and keeps the exclusive view stable; the plan reserves
nothing and both outputs must be discarded on failure.
Indexed auto-node creation drafts use 77:51 for the corresponding validation
and node-only plan; edge identities remain explicit.
Three-phase drafts, including explicit-index and discoverable-index variants,
resolve creation-node aliases in later updates and removals; edge update and
removal IDs can use separate aliases declared on creation edges.
Optional post-phase logical binding inserts also resolve node aliases and
require creation, node-update and constant-update split modes.
In these phase wrappers Python maps names to tokens and collects creation
endpoints, subsequent references and logical binding inserts together. Library
78:3 resolves one namespace to signed IDs, while 78:4 coordinates both. Node
and edge namespaces remain separate. Neither reserves IDs or validates graph
semantics; discard outputs on failure.
Library 78:3 requires sorted binding tokens and uses binary search; 78:2
remains available for unordered bindings.
Library 78:4 composes node and edge resolutions under a shared limit when
both namespaces have requests in a phase draft.
An experimental unindexed auto-node creation-draft wrapper uses the plan and
resolves endpoint tokens with 78:3; edge IDs are explicit and publication is separate.
Automatic-identity creation-only wrappers also use 78:3 for endpoint tokens.
An explicit-index draft wrapper also maintains adjacency indexes while
including their pages in planner reservations.
A discoverable-index wrapper adds a private version-three projection and
reserves its manifest; the result remains an unpublished draft.
Library 68 also provides direct node and signed-edge field encoding, inline
staging, integer/text/byte-constant, metadata and export/import field staging,
private creation of inline integer, text or byte nodes with their constants,
node, text and byte overflow-page staging and linking on private write sets,
bounded rooted-leaf split-pivot selection, split/merge staging, multi-merge compaction and route lookup,
signed-edge deletion, node overflow-page staging and staged node-tree checks for edge endpoints,
node-keyed references, constant node kinds and
metadata entry references, export ID uniqueness and containment cycles over
supplied physical edges, and scans all rooted catalog trees for canonical records
under shared record and byte limits;
operation 51 composes the node-keyed reference and constant-kind checks across
the catalog trees, operation 52 composes edge collection, endpoint and
containment-cycle checks after a bounded sizing scan, and operation 53
composes metadata and public-export ID checks. Operation 54 also handles the
edge sizing scan and temporary edge workspaces in GUBID. Operation 55
composes those draft catalog checks into one GUBID call, and operation 56
manages their temporary scratch buffers;
operation 57 checks the exact catalog table mapping after Python-coordinated
rooted ownership validation;
operation 58 stages packed logical edge fields by encoding records in GUBID;
operations 60–62 similarly handle packed non-constant, integer, text and byte
nodes;
operation 65 stages ordered physical inline puts and deletes on a private set,
without allocation, splitting, overflow reclamation or full graph validation;
operation 66 composes those edits with draft checks;
operation 67 plans logical node, signed-edge, export and import removals;
operations 68–69 encode full edge updates and check sequential position conflicts;
operation 70 resolves ordered partial edge updates;
operation 71 stages ordered node intention and activation updates;
operation 72 resolves and stages ordered metadata updates;
operation 73 stages ordered integer, text and byte constant updates;
operation 74 resolves text and byte constant node kinds;
operation 75 decodes hexadecimal byte constant input;
operation 76 composes logical constant update planning and staging;
operation 77 composes independent property update groups;
operation 78 groups a mixed property stream before staging;
operation 79 composes property batches with partial edge updates;
operation 80 groups a mixed property and edge update stream;
operation 81 composes an update phase with a subsequent removal phase;
operation 82 composes creation, update and removal phases;
operation 83 groups ordered creation entries before those phases;
operation 84 routes and compacts a caller-owned leaf on a private set;
operation 85 compacts caller-selected leaves before the graph draft phases;
operation 86 retries a fragmented inline insertion in GUBID;
operation 87 derives creation-target leaf compactions before graph draft phases;
operation 88 derives update-target leaf compactions before graph update drafts;
operation 89 composes update-target compaction with updates and removals;
operation 90 composes creation and update compaction across all draft phases;
operation 91 composes selected precompaction with automatic update targets;
operation 92 can compact away an old leaf record before inline replacement;
operation 93 uses compacted replacement retries for ordered node updates;
operations 94–95 use compacted replacement retries for ordered constants;
operations 96–97 compose these retries for grouped property updates;
operations 98–100 compose them with graph updates and target compaction;
operations 101–102 add a separately validated removal phase;
operations 103–108 include retries in creation, update and removal phases;
operations 109–110 retire replaced overflow node chains after inline staging;
operations 111–114 similarly retire overflow-backed constants;
operations 115–118 compose overflow retirement with property updates;
operations 119–124 compose overflow retirement with graph updates and optional
update-target compaction;
operations 125–128 add a separately validated removal phase;
operations 129–132 include creation before overflow-aware updates and removals;
operations 133–140 add selected or automatic target compactions to those phases;
operation 141 plans, encodes and links newly allocated overflow node records;
operations 142–145 add opt-in allocation to ordered node updates;
operation 146 plans, encodes and links newly allocated overflow constants;
operations 147–154 add opt-in allocation to physical and logical constant updates;
operations 155–162 compose allocation with grouped property updates;
operations 163–174 extend allocation to mixed graph updates and target compaction;
operations 175–182 follow overflow-allocating updates with a removal phase;
operations 183–190 add a preceding inline creation phase;
operations 191–206 combine three-phase update allocation with target compaction;
operations 207–209 retire overflow chains when deleting physical and graph records;
operations 210–225 compose overflow-aware removals with update phases;
operations 226–241 add inline creation before overflow-aware updates and removals;
operations 242–245 add target compaction with shared runtime-selected overflow modes;
operations 246–248 directly stage new logical nodes and constants with overflow allocation;
operations 249–250 compose overflow-allocating graph creation and draft validation;
operation 251 compacts creation targets before direct overflow graph creation;
operation 252 combines overflow-allocating creation with runtime-selected update
and removal modes in three independently validated phases;
operation 253 coordinates optional creation-target compaction with those phases;
these are not yet complete graph
mutations or index updates.
The standalone creation wrapper can opt in to direct GUBID overflow creation
with optional target compaction. The three-phase wrapper can independently
opt in to overflow creation and creation-target compaction through library 79.
It invokes library 78's bounded ordered-versus-grouped creation stream check
before delegating automatic compaction and the phases to library 68.
Library 79 also provides bounded GUBID planning and staging of rooted leaf
splits, used by experimental split-capable graph creation and update drafts.
Its update-only draft combines node splitting with independently selected
node and constant overflow allocation and reclamation, with optional constant
splitting.
The unindexed update/removal draft also supports these modes and independently
selected removal-chain reclamation, as does the unindexed three-phase draft
with split-capable creations. Indexed node-split three-phase drafts use 80:26
to collect edge pairs and maintain both indexes.
Low-level library 79:28 additionally handles split-capable inline node
replacements that reclaim old overflow records. The standalone node-update
draft uses it, while the unindexed graph-update draft uses 79:29 or 79:30 to
combine it with constant reclamation or allocation and reclamation. Unindexed
multi-phase drafts use 79:31 or 79:32 to add removals and creations.
Low-level 79:33 and 79:34 add new node overflow allocation alongside splits;
the standalone node-update draft uses them. The unindexed graph-update draft
uses 79:35 or 79:36 for node and constant overflow allocation with splits;
79:37 and 79:38 add removals and creations for unindexed multi-phase drafts.
Indexed node-split three-phase drafts use 80:26.
Low-level 79:39–41 combine constant splits with overflow reclamation,
allocation, or both. The standalone constant-update draft uses them;
the unindexed graph-update draft uses 79:42–44 for joint node/constant splits
with those modes. Operations 79:45–46 add removals and creations for unindexed
multi-phase drafts; indexed joint-split drafts without bindings use 80:25.
Low-level 79:47 inserts physical export and import records with bounded
splits; the unindexed binding-insert draft wrapper adds private-copy and draft
validation. It does not validate executable/library semantics or publish.
Low-level 79:48 stages graph phases followed by binding insertion with a shared
operation limit; the unindexed three-phase draft wrapper supports it with all
three split modes enabled through 79:60. Publication remains separate.
Low-level 80:11 collects edge pairs around 79:48 but does not itself maintain
indexes or publish.
Python checks logical export/import dictionaries with explicit node IDs,
including standard imports against the bundled catalog.
Draft wrappers use library 79:49 to encode logical binding frames in GUBID,
including in mixed streams. Python validates logical inputs and packs supplied
physical frames.
Library 79:55 combines ordered node and edge encoding for split-creation
drafts, using 79:54 and 79:50. Library 79:54 encodes node streams via
79:51–53, preserving constant node/value adjacency. Python validates and packs
logical fields.
Library 79:56 composes creation encoding and split-capable staging for the
standalone split-creation draft.
Library 79:57 composes logical creation encoding with graph and binding phases
for the unindexed draft. Library 80:12 collects pre/post edge pairs around
79:57 for indexed drafts, which use 80:2 for index maintenance. Neither
operation publishes.
Library 79:58 sizes logical creation streams for split-creation and
split-capable three-phase drafts.
Library 79:59 combines sizing and split-capable logical creation staging for
the standalone split-creation draft.
Library 79:60 combines creation sizing with graph and binding phases for the
unindexed draft. Library 80:13 collects edge pairs around it without index
maintenance. Neither operation publishes.
Library 79:62 combines creation sizing with split-capable node graph phases
for unindexed drafts. Library 80:15 collects edge pairs around it without index
maintenance. Neither operation publishes.
Library 79:63 combines creation sizing with graph phases without update
splitting for unindexed drafts. Library 80:16 collects edge pairs around it
without index maintenance. Neither publishes.
Library 79:64 sizes, encodes and inserts logical bindings with bounded
splits. The standalone binding draft uses it for all-logical inputs;
physical inputs retain their existing staging path.
Library 79:65 composes self-sized graph phases and logical binding insertion
for unindexed drafts. Library 80:17 collects edge-pair snapshots around it.
Neither operation publishes.
Library 79:66 encodes logical binding fields and interleaves physical
frames under a bounded segment plan.
Library 79:67 sizes, encodes and inserts mixed bindings with bounded
splits; the standalone binding draft uses it for mixed inputs.
Library 79:68 composes self-sized graph phases and mixed binding insertion for
unindexed drafts. Indexed drafts use 80:24 for all binding stream forms to
collect directory descriptors and scope their numeric vector and edge-pair
snapshots in GUBID, then refresh index reservations before draft validation.
Callers discard failed drafts and outputs; publication remains separate.
Library 80:21 sizes and scopes edge-pair snapshots for joint-split graph
phases without bindings and stages both indexes.
Library 80:25 additionally scopes their directory workspaces and is used by
indexed drafts.
Libraries 80:22 and 80:23 do the same for node-split and unsplit-update graph
phases. Libraries 80:26 and 80:27 additionally scope their directory
workspaces and are used by indexed drafts.
Library 79:61 combines creation sizing with split-capable joint graph phases
for unindexed drafts. Library 80:14 collects edge pairs around it without
index maintenance. Neither operation publishes.
The library registry is in
[`gubid/stdlib.py`](../gubid/stdlib.py); detailed contracts and limitations
are in [DatabaseArchitecture.md](DatabaseArchitecture.md). These are
experimental components, not yet a complete independent database engine.

## What still runs in Python or SQLite

- The compiler, graph-authoring helper, test harness, build orchestration,
  native-library loading and CLI are currently Python.
- [`gubid/native_bitmap_directory.py`](../gubid/native_bitmap_directory.py)
  coordinates important database behavior in Python, including versioned
  discovery, index rebuild, graph/index staging, indexed reads, migration
  orchestration and snapshot interchange. Calling GUBID libraries from Python
  does not make that coordinating logic GUBID.
- Physical catalog-edit preflight checks input shapes and budgets in Python
  and delegates individual canonical-record validation to GUBID library 68.
  Final production-path catalog and graph validation still uses Python and
  SQLite. A separate experimental draft validator composes GUBID checks
  without SQLite, but remains unqualified and is not used to authorize a
  database switch or publication.
- In particular, `stage_rooted_bitmap_graph_batch` loads catalog data into
  an **in-memory SQLite database**, runs the existing Python graph helper,
  and translates changes back into native pages. The discovered-index graph
  batch currently builds on that path. Catalog validation and compilation
  paths also use SQLite staging where documented. These are not direct-native
  GUBID graph operations. Experimental single-node staging wrappers invoke
  GUBID for node and constant records but still use SQLite draft validation
  before and after each edit. A single-edge staging wrapper is restricted to
  unindexed catalogs without external reservations and uses the same
  SQLite-backed validation. A create-only explicit-ID batch packs records in
  Python and delegates logical node and edge encoding and staging to GUBID
  operation 63, with nodes first for forward references.
  SQLite validates the initial and final views; it is not a
  replacement for the general graph batch.
- An explicitly experimental create-only variant validates its initial and
  final views around logical creation in GUBID operation 64 without SQLite.
  Python still packs fields and coordinates rooted ownership and table mapping.
  The variant is unqualified,
  does not publish and does not change the authoritative database or the
  SQLite-backed publication validation.
- An experimental physical catalog-edit variant also validates draft views
  without SQLite and stages ordered puts and deletes privately. Python still
  coordinates edits, allocation and ownership; it is unindexed and is not
  a logical graph API or a publication path.
- A separate inline-only experimental variant packs physical edits in Python
  and delegates the ordered batch and draft checks to GUBID operation 66.
  Python still checks ownership and table mapping, and the variant cannot
  edit overflow-backed values, allocate, split or publish.
- An experimental logical removal wrapper packs explicit node, signed-edge
  and binding IDs for GUBID operation 67. Python still checks ownership and
  mapping; this is not the general graph batch or an indexed operation.
- An unindexed remove-before-create draft uses GUBID operation 68:266 to
  validate and stage removals followed by explicit node and edge creations.
  An opt-in variant uses 79:69 for bounded graph-leaf splitting during
  creation; 79:70 additionally supports bounded overflow allocation for
  creations and reclamation for removals. Both drafts must be valid; these
  paths do not maintain indexes or publish.
- Library 68:267 combines graph removal with automatic node and signed-edge
  identity planning against the post-removal draft, optionally reclaiming
  overflow. An unindexed draft wrapper resolves aliases and stages creations
  separately, including optional splitting and overflow allocation; optional
  binding inserts can reference created node aliases and share the operation
  limit. Optional creation-edge aliases are returned in a separate namespace;
  bounded post-creation updates can reference node and edge aliases and share
  that limit. Node-update splitting, constant-update splitting and allocation
  and reclamation of update overflow are bounded options. Constant splitting
  requires node splitting. The unindexed wrapper coordinates creation and
  updates through 79:63, 79:62 or 79:61. Indexed and discoverable
  wrappers combine initial pair capture and identity planning
  in 80:34, and combine final pair capture and adjacency differences in 80:35
  on private copies. Indexed creation uses 80:37 to combine creation and index
  maintenance with directory workspaces when updates are absent; a zero split
  budget preserves non-splitting behavior. Operations 80:38–39 combine
  creation, unsplit updates and index maintenance from the pre-removal pairs;
  80:40–41 support split node updates, and 80:42–43 support both node and
  constant update splitting. Later binding inserts use updated
  index-page reservations. Ownership and final
  parity are validated; none publishes.
- Explicit-index and discoverable-index variants use GUBID 80:29 to stage
  graph changes and adjacency-index differences on private drafts. Python
  validates ownership and parity around staging. Opt-in bounded graph
  creation splitting uses 80:31; 80:33 additionally supports bounded
  creation overflow allocation and removed-overflow reclamation. Publication
  remains unsupported.
- Experimental full-field and partial edge-update wrappers delegate field
  resolution, encoding, sequential position checks and draft validation to
  GUBID. Python packs fields and checks ownership; they remain unindexed and
  cannot publish.
- An experimental node-update wrapper delegates ordered intention and
  activation updates and draft validation to GUBID. Python packs updates and
  checks ownership and mapping; the path remains unindexed, inline-only and
  cannot publish.
- An experimental constant-update wrapper packs fields in Python before
  GUBID resolves node kinds, decodes hex bytes, encodes records and checks the
  draft. It does not use SQLite, but remains unindexed, inline-only and
  non-publishing.
- An experimental metadata-update wrapper packs ordered entry and library-ID
  updates and delegates field resolution, encoding and draft checks to GUBID.
  Python checks ownership; it remains unindexed and non-publishing.
- An experimental mixed-property wrapper groups and packs node, constant and
  metadata updates; one GUBID operation stages the groups on a private copy.
  Graph creation, removals, edge updates and publication remain separate.
- Python reference implementations and SQLite comparisons are useful as
  independent test oracles. They can remain development tools, but a working
  GUBID database must not require them for normal graph storage and edits.

The current authoritative code database is still SQLite, accessed by the
Python compiler and helper. The experimental native database has not passed
the qualification and platform gates, and no switch has been approved.
Windows journal publication/recovery is still unsupported; native Windows
tests that skip those paths do not establish otherwise.

## Direction from here

1. Move versioned directory/manifest discovery, page ownership and indexed
   graph operations into GUBID-authored library interfaces. Python may call
   them temporarily for testing, but should not coordinate their core logic.
2. Replace the SQLite-backed graph-batch staging path with direct GUBID
   catalog and index operations, including reference validation, bounded
   resource handling and atomic failure behavior.
3. Keep Python/SQLite as build tools and reference tests while comparing
   results, then demonstrate ordinary creation, reads, edits and recovery
   through a native GUBID interface without Python or SQLite in the data path.
4. Qualify migration, interrupted recovery, platform durability, performance
   and interoperability; only then request explicit approval to switch the
   authoritative compiler database.

This is a first build: compatibility with earlier experimental formats is not
a user requirement. Keep compatibility only where it materially helps
development, verification or migration; it must not displace the GUBID
implementation goal.
