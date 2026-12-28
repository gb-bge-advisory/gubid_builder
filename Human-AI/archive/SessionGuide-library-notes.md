# New-session guide (archived library notes)

Archived; relative links are relative to `Human-AI/`. The current guide is
[SessionGuide.md](../SessionGuide.md).

Development resumed on 2026-12-28. The current work order is
[EnhancementPlan.md](EnhancementPlan.md). Check the `autopilot_piloting/` inbox
and progress first.
SQLite remains authoritative until the qualification gates and explicit
approval; Windows journal publication and recovery remain unsupported.

Start with [LanguageVision.md](LanguageVision.md), `AGENTS.md`, the
[project skill](../.github/skills/gubid/SKILL.md), and the original
[requirements](../Requirements/MainRequirement.md). User decisions and
clarifications supersede earlier proposals. [AutopilotRoadmap.md](AutopilotRoadmap.md)
sets the work order; [Progress.md](Progress.md) is the human-facing checkpoint
and native-validation record.
See [PythonAndGubid.md](PythonAndGubid.md) for the current Python/SQLite
dependencies and the required transition to GUBID-authored database operations.

The `GUBIDD03` page codec
and buffer-only conversion from `GUBIDD02` are not catalog migration.
The read-only `inspect_rooted_bitmap_index_metadata` discovers versioned
directory and manifest pointers and validates their page ownership. Separate
`validate_discovered_rooted_bitmap_catalog` validates catalog records through
a GUBID-staged private projection and discovered primary/index parity on the original view.
GUBID library 77 discovers version 3 directory, manifest and routing-root
metadata and validates explicitly located staged adjacency trees. The inspector
uses 77:47 and 77:49 for ownership checks and directory-page collection. Library 77 also
supports staged-tree lower-bound and bounded key-page operations; one-shot
indexed graph reads now use the latter, while cached views retain Python pages.
The GUBID-backed bitmap-directory reader uses 77:34 scoped native workspaces
for both bounded collection passes; Python allocates the exact outputs and
checks the counts. Update/removal and three-phase GUBID draft staging, indexed descriptor preparation and SQLite-backed indexed
staging with batched index writes also use the GUBID-backed reader. The standard
validation path retains the Python directory reader, and Python still supplies
external reservations and coordinates projections.
Library 77:35 provides the scoped tree/bitmap ownership check used by
experimental GUBID draft validation and graph drafts via 77:36.
Library 77:36 combines bounded directory collection with scoped ownership
validation and is used in experimental GUBID draft validation and graph drafts.
Library 77:37 scopes the scratch buffers for bounded version-three index
reservation discovery and is used by the index metadata inspector.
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
IDs from an unchanged 77:47 ownership summary under the same stable exclusive
view, without repeating ownership validation.
Low-level 68:254 finds a staged tree's greatest physical key at or below a
positive bound, using a previously validated tree and stable exclusive view.
Library 68:255 uses it to plan automatic node IDs while skipping explicit
requests. Library 68:259 requires strictly increasing explicit IDs and scans
them linearly; 68:264 sorts unordered requests in scoped GUBID workspaces and
calls 259. `plan_rooted_bitmap_node_ids_gubid` uses 264 on validated
version-two drafts. Library 68:256 finds the first key in a validated tree;
68:257 plans signed edge IDs across all three partitions, failing closed at
int64 exhaustion rather than using SQLite's random-rowid fallback. Library
68:261 requires numerically sorted distinct signed IDs and scans them linearly;
68:265 sorts unordered signed requests in scoped GUBID workspaces and calls 261.
68:258 composes node and edge plans with a combined operation limit; 68:260
uses the sorted node planner, and 68:262 uses both sorted planners. Callers
discard both outputs on failure. Library 68:263 sorts unordered requests in
scoped GUBID workspaces and calls 262; `plan_rooted_bitmap_graph_ids_gubid`
uses it on validated version-two drafts.
`plan_rooted_bitmap_edge_ids_gubid` exposes this on validated version-two
drafts; requested IDs still require separate existence checks.
`stage_rooted_bitmap_auto_identity_batch_gubid_draft` plans both node and edge
IDs with 68:263 for an unindexed creation draft and returns edge IDs in input order;
indexed and discoverable counterparts also maintain adjacency indexes.
For indexed automatic-identity creation and phase drafts, library 77:50
validates the explicit index roots, complete ownership and draft graph before
planning through 68:263 in one GUBID call. The plan reserves and publishes
nothing; callers maintain the stable exclusive view and discard both outputs on failure.
Automatic-identity phases wrappers resolve creation-node aliases in later
updates and removals, including for indexed and discoverable drafts; edge
creations can declare separate aliases for subsequent edge updates and removals.
Optional post-phase logical bindings resolve node aliases when all three split
modes are enabled.
`stage_rooted_bitmap_auto_node_batch_gubid_draft` uses
the plan for unindexed creation drafts, resolving alias tokens with 78:3 while
requiring explicit edge IDs. The indexed auto-node draft wrapper also maintains
explicitly located adjacency indexes; its discoverable counterpart supports
indexed version-three drafts. They use 77:51 to validate the indexed draft
and plan node IDs with 68:264 in one GUBID call. None of these paths reserves
IDs or publishes; discard the planning output on failure.
Library 68:266 stages explicit removals before explicit creations on a private
unindexed draft, validating both phases under one operation budget. The
`stage_rooted_bitmap_remove_create_gubid_draft` wrapper verifies ownership
and copies the private draft back. Optional creation splitting and overflow
handling use 79:69–70; the unindexed wrapper does not maintain indexes or
publish.
Library 68:267 plans identities against a validated post-removal draft.
Remove-before-create identity wrappers resolve separate node and edge aliases,
and optionally stage bounded post-creation updates and binding inserts under
one operation budget. Every graph phase must be valid; node and constant update
splitting and update overflow allocation and reclamation are optional and
bounded. Constant splitting requires node splitting.
The unindexed wrapper coordinates creation and updates with 79:63, 79:62 or 79:61.
Indexed and discoverable variants capture pre-removal
pairs with 80:34 and validate final parity. With updates, 80:39 combines
creation, unsplit updates and index maintenance; 80:41 supports split node
updates, and 80:43 supports joint node and constant splitting. Without updates,
80:37 combines creation and index maintenance.
Bindings use recollected index
reservations. These private drafts do not publish; hold the exclusive
view stable and discard failed private drafts and outputs.
Eligible inserts and deletes in existing nonempty index leaves now use GUBID
batch staging. Full-leaf split and insertion also use GUBID on private pages;
first-leaf creation and last-key removal now do as well. GUBID also validates
both staged indexes against packed primary-edge key pairs. GUBID libraries 77
and 71 sort and encode their keys in a batch; library 68 scans staged edge
trees and extracts fields from physical records. GUBID also collects and
sorts directory roots for ownership checks. Python still coordinates ownership, allocation, staging and
graph edits.
The experimental unindexed three-phase draft wrapper uses GUBID library
79:63 for split-capable inline/overflow creations followed by validated
updates and removals, 79:62 when node-update splitting is also enabled,
or 79:61 when constant-update splitting is additionally enabled.
Python still packs inputs and validates ownership
around a private copy; this does not maintain indexes or publish.
Low-level library 79:20 combines inline node/constant update splitting with
removed-overflow reclamation; 79:21 adds split-capable creations before those
phases, and 80:6 adds edge-pair snapshots. The unindexed update/removal wrapper
uses 79:20; the unindexed and indexed three-phase wrappers reach the applicable
coordinator through 79:61 and 80:25 for joint split updates without bindings.
Library 79:22 combines inline node splitting with overflow allocation and
reclamation for constant updates; 79:23 and 79:24 provide allocation-only
and reclamation-only variants. The update-only graph draft supports these
combinations when constant splitting is disabled. Library 79:25 adds an
independently overflow-aware removal phase, used by the unindexed
update/removal draft when constant splitting is disabled. Library 79:26
adds split-capable creations before those phases and is selected by 79:62
for the unindexed three-phase draft under the same restriction.
Low-level 79:27 scopes overflow-chain retirement workspaces, and 79:28
combines inline node replacement splits with reclamation of old overflow-backed
nodes. Callers remain responsible for ownership, failed-draft disposal and
publication. The standalone node-update draft uses 79:28 for splitting with
old overflow reclamation. The unindexed graph-update draft uses 79:29 or 79:30
to combine this with constant reclamation or allocation and reclamation;
79:31 and 79:32 add removals and creations for unindexed multi-phase drafts.
Node-split three-phase drafts now use 79:62 or indexed 80:26 to select the
appropriate underlying coordinator.
Low-level 79:33 and 79:34 additionally allocate overflow for oversized node
replacements while allowing other node updates to split; only 79:34 reclaims
old chains. The standalone node-update draft uses these operations. The
unindexed graph-update draft uses 79:35 or 79:36 for combined node and constant
overflow allocation with splits; 79:37 and 79:38 add removals and creations
for unindexed multi-phase drafts. Node-split indexed drafts use 80:26.
Low-level 79:39–41 combine constant splits with old overflow reclamation,
new overflow allocation, or both. The standalone constant-update draft uses
them. The unindexed graph-update draft uses 79:42–44 for joint node/constant
splits with those modes; 79:45–46 add removals and creations for unindexed
multi-phase drafts. Joint-split indexed drafts without bindings use 80:25.
Low-level 79:47 adds split-capable physical export/import insertion; callers
validate binding semantics and ownership. The unindexed binding-insert draft
wrapper adds private-copy and draft validation without publication.
Low-level 79:48 coordinates graph phases followed by binding inserts; the
unindexed three-phase draft wrapper reaches it through 79:60.
Low-level 80:11 collects pre/post edge pairs around 79:48 without index edits
or publication.
Binding-insert inputs may be logical export/import dictionaries with explicit
node IDs; Python checks standard imports against the bundle.
Library 79:49 offers bounded GUBID encoding of logical fields to physical
binding frames; draft wrappers use it for logical inputs, including mixed
streams. Python packs supplied physical frames and checks standard catalog
membership; draft validation is not executable/library validation.
Library 79:50 encodes bounded signed logical edges into physical creation
frames, without staging or graph/index validation. Split-creation and
three-phase draft wrappers use it indirectly through 79:55; discard its output
after failure.
Library 79:51 encodes bounded logical non-constant nodes into creation frames;
79:52 encodes integer nodes and values into adjacent frames; 79:53 encodes text
or byte node/value frames with UTF-8 and table-count checks. Library 79:54
encodes ordered tagged node streams via 79:51–53, without staging or
graph/index validation. Library 79:55 combines node and edge encoding with
separate limits; it does not stage or validate graph/index semantics.
Split-creation and three-phase draft wrappers use 79:55.
Library 79:56 composes logical creation encoding and split-capable staging,
with optional overflow allocation. The standalone split-creation draft uses it.
Library 79:57 combines creation encoding with graph and binding phases for
the unindexed draft. Library 80:12 collects edge pairs around 79:57 for indexed
drafts, which use 80:2 for index maintenance. Neither operation publishes.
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
Library 79:58 sizes logical creation streams without encoding, staging or
graph validation; split-creation and split-capable three-phase drafts use it.
Library 79:59 combines sizing and split-capable logical creation staging for
the standalone split-creation draft.
Library 79:60 combines creation sizing with graph and binding phases for the
unindexed draft. Library 80:13 collects edge pairs around it without index
maintenance. Neither operation publishes.
The experimental explicit-root and discovered indexed three-phase wrappers
coordinate graph phases and index maintenance on private copies, checking
initial and final parity. Update overflow allocation and replacement-chain
reclamation use 80:27 when update split limits are zero. Node-only and joint
split updates without bindings use 80:26 and 80:25 respectively, selecting the existing
underlying overflow coordinators.
Python still packs operations and validates ownership; experimental draft
catalog and index validation runs without SQLite. Publication is separate.
Library 78:3 resolves bounded numeric alias requests to signed ID pairs in the
automatic-node and automatic-identity draft wrappers; Python maps user-facing
names to tokens. The resolver requires
distinct buffers and unique binding tokens, permits repeated requests and
requires discarding output on failure. It reserves no IDs.
It requires strictly increasing binding tokens and uses binary search;
78:2 remains available for unordered bindings.
Library 78:4 composes two sorted namespaces under a shared limit; phase
wrappers collect creation endpoints and later references together, use 78:4
when both namespaces have requests and discard both outputs on failure.
Explicit-root and discovered draft validators do not authorize a switch.
Experimental library 80:4 combines pre-phase adjacency key collection with
graph phases and post-phase key collection on a private write set. It uses
scoped native workspaces and exactly sized caller-provided pair buffers. The
explicit-root and discovered indexed draft wrappers pass those buffers to 80:2,
which combines sorted pair differences and split-capable dual-index staging
with scoped native workspaces. Python still packs inputs, sizes the output
and validates ownership, reservations and parity; publication is separate.
Indexed graph staging uses GUBID 77:19 to collect primary edge key pairs
before and after mutation and 77:23 to find and sort key changes; Python
still stages index edits by default.
Explicit-root and discovered indexed graph wrappers and their apply variants
optionally batch edits through 77:33, including first-leaf allocation,
full-leaf splitting and last-key retirement.
It keeps the existing private-copy and parity checks.
Rooted adjacency deletion uses 77:25 to remove and release a last-key leaf
on a validated private copy.
Rooted adjacency insertion uses 77:28 to plan and claim the first leaf of an
empty tree on a validated private copy.
Library 77:29 combines first-leaf allocation and last-leaf retirement in a
one-index batch; 77:30 coordinates both indexes without full-leaf splits.
Rooted insertion uses 77:31 to stage full-leaf splits and claim their new
pages. Library 77:32 supports splits in one-index batches and 77:33 coordinates
both indexes.
Neither helper enables ordinary catalog operations on `GUBIDD03`.
Free-page planning, directory-page batch claims and directory/tree retirement
use GUBID library 64 on a private write set; Python still validates ownership
and coordinates allocation.
Inline rooted-value staging and deletion now route and edit the leaf in GUBID
library 68, which also stages and retires overflow-page chains. Python still
handles ownership and graph coordination. Library 68 also encodes and stages
node and edge fields and node overflow pages on private write sets. Rooted
catalog edit preflight validates canonical records in GUBID. The standard
catalog validation and graph-batch path still depend on Python/SQLite; the
separate explicit-ID GUBID draft graph interfaces are experimental and cannot
publish.
The newest pinned Windows launcher
`Windows-Validation/20261228-joint-update-splitting/validate.ps1`
covers joint node/constant update splitting and earlier work in its introducing
commit. Native execution is pending. A launcher tests its pinned committed
snapshot, not later changes; a later full pass covers earlier functionality
only insofar as its tests exercise it, and skipped features remain unqualified.
Snapshot `7113115` passed 1,054 tests on Windows, with 132 skipped; the later
split-update coordination and joint-splitting snapshots remain unqualified.
Native Windows snapshot `3957eb5` failed one
knowledge-graph source-file check because the minimal snapshot omitted referenced
documents. Native Windows snapshot `a079882` passed 950 tests with 131 skipped,
including the snapshot fix. Native Windows snapshot `d6741c1` later passed
953 tests with 131 skipped; snapshot `84ee387` passed 986 tests with 131
skipped; snapshot `be73809` passed 990 tests with 131 skipped.
Native Windows snapshot `6ba6343` passed 1,006 tests with 131 skips.
The older overflow-creation launcher snapshot `19527c0` also passed 1,006
tests with 131 skips. The split-index-batches snapshot `1d158a6` passed 1,029
tests with 132 skips and no failures or errors. Indexed overflow snapshot
`b069898` also passed 1,029 tests with 132 skips and no failures or errors.
Combined directory/ownership snapshot `e168148` passed 1,029 tests with 132
skips and no failures or errors.
Snapshot `1ec14e7` also passed 1,029 tests with 132 skips.
Native Windows snapshot `a756352` passed 1,037 tests with 132 skips and no
failures or errors; later snapshots remain pending.
Snapshot `21bf27d` also passed 1,037 tests with 132 skips and no failures or
errors; later snapshots remain pending.
Snapshot `0d1c96c` passed 1,037 tests with 132 skips and no failures or errors;
later snapshots remain pending.
Snapshot `534d1a1` passed 1,039 tests with 132 skips and no failures or errors;
later snapshots remain pending.
These results do not qualify later commits. Native validation of newer snapshots remains pending. POSIX-only
publication and recovery remain skipped or unsupported on Windows.
Native Windows snapshot `0176b5c` passed 943 tests with 130 skipped, including
the fix for six earlier SQLite cleanup failures.

`stage_discoverable_rooted_bitmap_indexes` stages the conversion, manifest
and rebuilt indexes in a private copy, with final parity validation.
`commit_discoverable_rooted_bitmap_catalog` validates and journals the staged
view; POSIX commit/reopen and a simulated interrupted rollback were tested.
`stage_discoverable_rooted_bitmap_graph_batch` stages graph edits and both
discovered indexes together in a private view, with parity validation before
copying it back. `apply_discoverable_rooted_bitmap_graph_batch` stages and
journals these edits; POSIX commit/reopen and simulated rollback were tested.
POSIX SIGKILL tests also exercise recovery after journal publication and
partial graph-page writes; they do not establish power-loss durability.
A seeded staged-view test compares discovered indexed edits and edge pages
against SQLite. `verify_discovered_rooted_bitmap_catalog_snapshot` also
compares every catalog record with a pinned snapshot while checking parity.
Native Windows validation of these tests is pending.
`discovered_rooted_bitmap_indexed_graph_edges_page` reads bounded pages from
discovered indexes, validating the whole catalog and parity on each call.
`DiscoveredRootedIndexedGraphReadView` validates at construction and reuses a
private projection while the caller maintains an unchanged exclusive view.
`rooted-discovered-edges` and `rooted-discovered-graph-preview`/`-apply`
expose discovered reads and edits through recovered CLI views on POSIX; each
invocation is separate and Windows recovery is unsupported.
`rooted-discovered-migrate-preview`/`-apply` expose version 2 to indexed
version 3 conversion through the same POSIX recovery and journal workflow.
`rooted-discovered-compare` compares either version with a SQLite snapshot.
Continue integrating and
moving core discovery, validation and indexed graph mutation into GUBID
without requiring Python or SQLite in the database runtime. Test coordinated
mutation under one lock, and ensure unindexed
mutations fail closed or maintain indexes. More atomic migration,
recovery and failure-injection tests must cover all updated pages. Current
catalog operations use library 70 and reject `GUBIDD03`; do not simply
change the magic or permit mutations without index coordination.

The compiler and coding helper currently use SQLite schema 7 and registry 22.
GUBID libraries implement substantial experimental storage primitives, while
Python coordinates native runtimes and catalog operations. The experimental
rooted multi-bitmap format supports bounded creation, SQLite snapshot
interchange, graph queries and edits, journaling on supported POSIX systems,
bounded leaf consolidation and physical-key page reads under a stable lock. It
is not the authoritative compiler store.
[DatabaseArchitecture.md](DatabaseArchitecture.md) describes the contracts and
limitations; the [archived implementation plan](archive/ImplementationPlan.md)
is historical, is not maintained and does not override the current roadmap.
[CodingHelper.md](CodingHelper.md) explains how AI authors use the current
helper and the intended direction. Rooted function and intention inspection
and C emission use validated whole-catalog SQLite staging, not direct-native
compilation.

Open database work includes persistent adjacency indexes, complete allocation,
resizing and balancing, migration and rollback qualification, interrupted
recovery, filesystem durability, performance measurement and supported
platforms. Windows journal publication and recovery remain fail-closed;
macOS needs native validation. A Windows test pass includes skips and does not
qualify skipped features. The user must approve a switch from SQLite after
the roadmap gates.

Experimental ordered adjacency-key codecs exist in Python and GUBID source
library 71. They support the explicitly located adjacency indexes described
below; the ordinary rooted catalog tree still has integer keys and does not
automatically discover or maintain those indexes.
`gubid.adjacency_leaf` models canonical fixed-size leaves; GUBID library 72
initializes, validates, searches, reads, mutates, splits and merges page buffers.
These standalone page codecs do not themselves provide allocation or transactions.
`gubid.adjacency_root` models composite-key routing pages; GUBID library 73
initializes, validates, searches, reads and mutates them. These standalone
page codecs do not validate real child pages.
`gubid.adjacency_tree.validate_tree` and experimental GUBID library 74 check
consistency of an explicitly supplied two-level page mapping; rooted integration
provides additional ownership and parity checks. Library 74 uses caller-owned
scratch buffers, supports exact membership, lower-bound lookup and bounded
continuation pages on a complete view, and can take quadratic work in the
number of root children.
The Python `insert_tree` reference plans a midpoint split and returns a private
updated view given an explicitly supplied unused child ID; it does not
allocate pages or persist or atomically publish changes. `delete_tree` returns
emptied child IDs for caller-managed reclamation without merging underfull
leaves. `validate_indexes` compares both explicit trees with bounded supplied
primary-edge rows, but does not establish a shared storage snapshot or validate
allocator ownership or node existence. `stage_indexed_edge` models one
coordinated primary/index edit in private Python copies; it does not reserve
pages, stage a write set or publish a transaction.
`read_rooted_bitmap_adjacency_tree` can read an explicitly located adjacency
tree from a stable rooted write set and check its bitmap ownership, but it does
not itself discover catalog pointers, coordinate primary edits or commit.
`replace_rooted_bitmap_adjacency_tree` stages images privately for an already
owned tree without changing direction or its child IDs; it does not allocate
pages, coordinate primary edits or commit.
`stage_rooted_bitmap_adjacency_tree` can also claim caller-selected new leaf
IDs and release removed leaves on a private write set, with ownership
revalidation. POSIX journal commit/reopen has been tested; it does not choose
free pages or coordinate primary-edge edits.
`insert_rooted_bitmap_adjacency_key` plans and stages first-leaf creation and
midpoint splits using the lowest free page; `delete_rooted_bitmap_adjacency_key`
stages deletion and releases empty leaves. Neither operation updates primary
edges, maintains catalog pointers or commits.
`validate_rooted_bitmap_adjacency_indexes` checks combined ownership and
compares both explicitly located trees against caller-supplied edge rows from
the same snapshot; it does not load primary rows or validate graph semantics.
`validate_rooted_bitmap_catalog_adjacency` instead validates a rooted catalog
and compares its actual bounded edge scan against both supplied index roots.
It still uses SQLite-backed catalog validation and requires a stable view.
`build_rooted_bitmap_adjacency_indexes` stages a new index pair from existing
catalog edges and returns their root IDs; callers must retain them and commit.
`drop_rooted_bitmap_adjacency_indexes` privately releases a valid index pair;
it cannot retire a corrupt pair or update catalog pointers.
`stage_rooted_bitmap_indexed_graph_batch` stages graph edits and both supplied
indexes together on a private write set with final parity validation; it does
not commit or add catalog root discovery, and the ordinary graph batch remains
unindexed.
`commit_rooted_bitmap_indexed_catalog` checks catalog/index parity before
journaling a write set; POSIX commit/reopen was tested, but Windows publication
remains unsupported.
`apply_rooted_bitmap_indexed_graph_batch` composes indexed staging and
validated journal commit; commit failures can require exact-journal recovery.
`rooted_bitmap_indexed_graph_edges_page` seeks an explicitly supplied index
and resolves primary rows, but validates the full catalog and index parity
on every page.
`RootedIndexedGraphReadView` reuses that validation and bounded index-page
copies for repeated reads while the caller keeps the live view unchanged.
`rooted-indexed-edges` exposes indexed pages through a recovered CLI view
with explicit root IDs. Separate invocations do not share a snapshot.
`rooted-indexed-graph-preview` and `rooted-indexed-graph-apply` expose
coordinated graph/index staging and POSIX journal commit. Ordinary graph and
catalog edit commands do not maintain the indexes.
`gubid.adjacency_manifest` and GUBID source library 75 implement only a
proposed versioned manifest codec; no catalog persists or discovers it yet. The future
`GUBIDD03` plan and required atomicity and compatibility gates are in
`DatabaseArchitecture.md`. Library 76 implements its standalone directory
page codec and a validated buffer-only legacy conversion, not catalog
migration or integration.

Language work includes broader types, semantics and libraries. Intentions
should explain definitions and argument/return nodes to an unfamiliar AI.
Scoped return and loop ghosts are explicit control-transfer identities.
Forward definitions must remain independent of creation order. A warning-only
development build for unimplemented prototypes and transferable return ghosts
are future design investigations, not implemented promises.

During autopilot, inspect the ignored repository-root `autopilot_piloting/`
inbox after every task, follow applicable safe directives, and move read files
into `history/` without overwriting. Before each commit update Progress.
When human input is needed, put a file in `autopilot_piloting/questions/`
containing the question, a proposed answer or approach, and a field for the
human's answer. The user will move the answered file to the
`autopilot_piloting/` inbox; read and archive it like other directives.
Answer one-shot questions in a new file under
`autopilot_piloting/on-shot answers-DO NOT UPDATE/`. These are historical
answers: never update them or use them as a source of current project status
in a later session.
When development is authorized, continue independent implementation while
waiting; do not treat a proposal as approved or perform a change that requires
explicit approval without it.
During a step run `python3 scripts/run_tests.py --affected`; run the full suite
(the same command without arguments) once per Windows batch. See
[EnhancementPlan.md](EnhancementPlan.md#running-tests).
Combine related unittest selectors in one invocation when they share costly
class setup; rerun when changes, failures or unresolved concerns warrant it.
`MultiBitmapTransactionTests` uses the checked native bulk-buffer reader for
test snapshots rather than byte-at-a-time calls. Its parity test retains
independent byte-read coverage; the positioned-file test covers range and
lifetime errors.
After extending a generated GUBID library, run the corresponding export
inventory test as well as behavior regressions. Verify committed identity
prefixes and compare the complete native export list against the generated
inventory before preparing a Windows batch.
Batch multiple completed steps in a committed `Windows-Validation/<batch>/validate.ps1`;
record its path and results in Progress. The launcher tests its own committed
snapshot without changing the live checkout. Native results can arrive through the inbox.
New launchers should use `--autopilot-message` with `windows_step_validation.py`
and include the missing-Python fallback from
`Windows-Validation/20261225-gubid-phased-updates/validate.ps1`. The launcher
atomically places a uniquely named message with the snapshot, exit status,
report and test output in the live `autopilot_piloting/` inbox. Failure to write
the message is reported as an error. Older launchers do not request this option.
Preserve unrelated work and existing build artifacts.
