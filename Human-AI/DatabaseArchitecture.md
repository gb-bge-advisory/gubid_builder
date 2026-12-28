# Database library: architecture and roadmap

## Goal and status

**Proposed working name:** GUBID Loom, reflecting how it will connect code
entities and their relationships. This is a proposal, not an approved name
or a claim that the name is available.

The user wants an embedded, SQLite-like database **implemented incrementally
in GUBID**, using native platform primitives when necessary. It should eventually
support GUBID's own code tables, but the existing Python/SQLite code database
must remain in place until the new engine is independently validated. The
user chose a new native on-disk format, with SQLite import/export rather than
SQLite file-format compatibility. The current priority is GUBID's internal
use through a structured numeric-ID/graph interface; SQL is not required at
this stage and may be reconsidered later.

**Implemented:** immutable bytes, integer/varint serialization, and binary
file operations documented in [BinaryData.md](BinaryData.md). These are native
runtime foundations callable from GUBID, not a database engine.
The compiler also supports initialized locals, if/while and typed user-library
signatures. Checked mutable int64 buffers are available as a native interim
handle API; see [IntegerSubset.md](IntegerSubset.md), [Libraries.md](Libraries.md)
and [MemoryArchitecture.md](MemoryArchitecture.md). Native regular-file handles
provide positioned I/O, file sync, truncation and nonblocking whole-file locks;
their limits are in [FileIO.md](FileIO.md). User libraries can depend on other
libraries, built-in exceptions propagate through their calls, and scoped
cleanup handles ordinary exits and exceptions. User-defined cross-library
error identities and automatic resource ownership remain unfinished.
An experimental GUBID-authored int64 vector library exercises those
dependencies and checked numeric buffers; see [MemoryArchitecture.md](MemoryArchitecture.md).
Bundle 6 adds no-replace publication, removal and directory-sync requests.
POSIX failure paths and concurrent publication are tested; Windows directory
sync is explicitly unsupported. See [FileIO.md](FileIO.md#storage-path-primitives).
Bundle 7 also has a POSIX-only handle-checked same-directory publication
primitive that verifies locked database and journal names, then requests
journal-file and directory sync. It assumes a trusted directory.
Experimental GUBID-authored source library 9 provides checked fixed-page I/O
and a provisional validated header over these foundations. Bundle 7 adds
reusable mutable byte buffers and direct buffered I/O; see
[FileIO.md](FileIO.md#experimental-gubid-page-io).
Experimental source library 10 implements limited rollback-journal commits
and recovery, including file growth and shrinkage, as described below.
Experimental source library 11 implements a bounded read-only page cache.
Experimental source library 12 implements variable-length slotted record
pages in memory; it is not an index or transaction manager.
Experimental source library 13 provides a single-page numeric-key map on
those records; it is not a multi-page index.
Experimental source library 14 adds numeric key-range routing pages, and
library 15 validates and reads a root plus map leaves. Neither manages a tree.
Library 16 stages limited two-level updates in memory; callers still own
locking, page ownership, journal commits and cache coordination.
Library 17 coordinates limited journaled single-tree writes and bootstrap.
Library 18 stages a bounded set of existing page replacements and can commit
them with caller-supplied contiguous growth or shrinkage through the journal.
It is not a general allocator.
Library 19 provides a validated fixed-root tree view over those staged pages.
Library 20 defines checked overflow-page fragments; library 24 uses them in
its restricted tree, but no general allocator exists.
Library 21 reads and validates bounded chains of those existing pages.
Library 22 plans contiguous appended overflow-page images.
Library 23 provides provisional tagged inline and overflow value envelopes.
Library 24 verifies a restricted fixed-root tree with uniquely owned overflow
values.
Library 25 provides a standalone in-memory allocation-bitmap page. Library
26 stages bitmap changes through a bounded write set; library 24 uses both
for restricted single-bitmap trees, not general transaction management.
Library 27 encodes and validates provisional node and edge records; it does
not yet provide a graph store, indexes or transactions.
Library 29 provides restricted insert/read/delete operations for node records
in a dedicated bitmap-backed tree, not a complete graph store.
Library 30 offers analogous operations for positive-ID edge records in a
separate dedicated tree; the two stores do not share graph transactions.
Library 31 checks node and edge records and endpoint references across two
caller-locked stores and can reject containment cycles; it does not make
their commits atomic.
Library 32 encodes integer and UTF-8 text constants, but does not store them
or enforce links to nodes. Libraries 33 and 34 provide separate restricted
integer and text constant stores, without graph-wide integrity or transactions.
Library 35 checks typed constant references across separately locked stores.
Library 36 encodes the singleton metadata row. Library 37 stores it in a
separate restricted tree, without graph-wide transactions or reference checks.
Library 38 checks its entry reference across separate caller-locked stores.
Library 39 encodes public-export and library-import bindings.
Libraries 40 and 41 store them in separate restricted trees.
Library 42 checks binding references and export external-ID uniqueness across
caller-locked stores.
Library 43 checks shared page ownership across multiple staged trees and can
stage restricted inline edits and journal them together.
Library 44 encodes a provisional table-root directory page.
Library 45 uses that directory for restricted shared-tree edits and commits.
Library 46 adds checked provisional code-table records over those trees.
Library 47 checks their staged records and selected cross-table constraints.
Libraries 48 and 49 add a separate full-signed-edge representation and
validated commit over nine shared trees.
Library 50 stages shared-tree inline puts and leaf splits using free pages.
Library 51 applies those puts to checked code-table records and signed edges.
Library 52 journals restricted growth with new shared free pages.
Library 53 validates a signed-edge catalog before that growth commit.
Library 54 stages shared overflow values and reclaims their pages.

**Not implemented:** general overflow-chain allocation and general large-value tree integration, a general transactional pager, complete database format, typed records, indexes, query
execution, SQL, general transactions, database-level locking, full crash recovery, SQLite import/export, or
replacement of the current code database. The layout and algorithms below are
proposals, not an established file-format specification.

## Experimental root directory page

Source library 44 uses library 9 to initialize and check a 4096-byte
checksummed directory page. The provisional layout has magic `GUBIDD01`,
an entry count, a bitmap page ID, a reserved zero field, then up to 253
16-byte `(table ID, root page ID)` entries and the page checksum. Table IDs
are positive and strictly increasing; root IDs are distinct, at least 2 and
different from the bitmap page. The directory is intended for page 1, but
the codec does not read or write files or verify that IDs exist in a database.
The checksum is a non-cryptographic corruption check, not authentication.

Operations 1–8 initialize `(page, bitmap ID)`, validate/count, insert or
replace `(page, table ID, root ID)` returning 0 for insertion or 1 for
replacement, find a root or zero, read table ID by index, read root ID by
index, delete a table returning 1 or 0, and read the bitmap ID. Mutators
validate their inputs before changing the page; duplicate roots, full pages,
and invalid IDs leave it unchanged. The page can be staged via a write set;
library 45 derives a root list from it, but directory changes are not yet
automatically coordinated with page allocation.

## Experimental shared multi-tree operations

Source library 43 operation 1 validates several tagged-value trees in one
write set with a shared allocation bitmap. Build it with libraries 9, 11,
13, 14, 18, 23 and 25. Arguments are `(write set, root list, root page,
leaf page, overflow page, ownership, bitmap page ID, bitmap work)`. The root
list is a nonempty exact array of strictly increasing little-endian positive
page IDs. Work pages are 4096 bytes; ownership is exactly one byte per
physical page. All handles including cache and root list must be distinct.
The caller supplies the complete root list, holds the database lock and keeps
the view stable. The result is the total number of checked keys.

The verifier reserves the header, bitmap, free pages and all roots; claims
all leaves across trees before following any overflow chains; validates
routing bounds and value envelopes; rejects shared ownership and unowned
pages; and verifies overflow-chain lengths.

Operation 2 stages an inline put using `(write set, root list, selected root
ID, positive key, source, source offset, length, root, leaf, overflow,
ownership, bitmap ID, bitmap work, scratch)`. Operation 3 stages an inline
delete using `(write set, root list, selected root ID, positive key, root,
leaf, overflow, ownership, bitmap ID, bitmap work)`; it returns the affected
leaf ID or zero when absent. Both first validate the entire shared view and
require the selected root to be listed. Put uses a page-sized scratch buffer,
accepts up to 4008 source bytes and returns the affected leaf ID. Edits are
restricted to one existing leaf, do not split or allocate, and reject
replacing or deleting an overflow value. Insufficient leaf space, invalid
input, and write-set capacity failures leave the write set unchanged; work
buffers can change.

Operation 4 validates the shared view and delegates a fixed-size journal
commit to library 18. Its arguments are `(write set, journal file,
transaction ID, commit scratch, indexes, replacements, root list, root, leaf,
overflow, ownership, bitmap ID, bitmap work, directory, database name,
temporary name, published name)`. It inherits the journal's lock, trusted
directory, recovery and uncertain-failure requirements; Windows publication
still fails closed. It can commit staged inline edits to multiple trees in
one database file, not transactions spanning the earlier dedicated files.
Operations 5–8 mirror operations 1–4 while reserving page 1 for a root
directory; they do not themselves validate that directory.
Operations 9–13 use that directory-reserving view to check existence,
measure and copy values, and find the next and floor keys for a selected
root. They accept `(write set, roots, root ID, key or bound, root, leaf,
overflow, ownership, bitmap ID, bitmap work)`, with destination and offset
appended for copying. Size and copy require an existing key; use existence
to distinguish absence from an empty value. Copy supports checked overflow
chains, but failed I/O may partially modify its destination. Next and floor
skip leaf ranges that cannot satisfy the bound and stop at the first qualifying
leaf in ascending or descending order respectively. They still validate the
entire shared view before every query; this is not a native cursor or index.
Operation 14 takes `(write set, roots, root ID, root, leaf, overflow, ownership,
bitmap ID, bitmap work)`, validates the directory-reserving shared view once,
then sums live records across the selected root's leaves. It counts records,
not graph nodes specifically, and does not check graph semantics.
Operation 15 adds distinct target and result buffers. The target buffer holds
strictly increasing positive int64 keys encoded as little-endian 8-byte values;
the result buffer has one byte per key, set to 1 when present and 0 otherwise.
It counts the tree and checks these keys after one shared-view validation,
reusing a loaded leaf for adjacent targets. Invalid input fails and may leave
partial result bytes. It checks each selected leaf map and does not establish
graph semantics or qualify performance.

These operations do not derive or persist the root list, distinguish logical
tables, check records or references, split or allocate pages, or validate
growth/shrink. They repeatedly scan bitmap bits and tree pages and are not
performance-qualified. They are foundations for graph transactions, not a
complete transaction manager or migration path.

## Experimental directory-backed shared trees

Source library 45 composes libraries 9, 18, 43 and 44. It loads and validates
the staged directory at page 1, derives a sorted root list, and uses the
directory's bitmap ID for library 43's directory-reserving operations.
The caller supplies a directory page buffer, a root-list buffer of exactly
eight bytes per directory entry, root/leaf/overflow pages, ownership bytes
for every physical page, and a bitmap page buffer. All buffers, the write
set and cache must be distinct. Empty directories are rejected.

Operation 1 validates and counts keys, taking `(write set, directory, roots,
root, leaf, overflow, ownership, bitmap work)`. Operation 2 stages an inline
put by table ID: `(write set, directory, roots, table ID, key, source, source
offset, length, root, leaf, overflow, ownership, bitmap work, scratch)`.
Operation 3 deletes an inline key by table ID with `(write set, directory,
roots, table ID, key, root, leaf, overflow, ownership, bitmap work)`.
Operation 4 validates the directory-backed view and journals it with
`(write set, journal file, transaction ID, commit scratch, indexes, images,
directory, roots, root, leaf, overflow, ownership, bitmap work, directory
path, database name, temporary name, published name)`. Its lock, path and
recovery requirements are those of library 18.

Operation 5 creates a directory-backed layout in a header-only database and
commits the growth in one call. Its arguments are `(write set, journal file,
transaction ID, table IDs, free page count, commit scratch, indexes, images,
directory work, root work, leaf work, bitmap work, directory path, database
name, temporary name, published name)`. The table-ID buffer is a nonempty
strictly increasing array of positive little-endian IDs, at most 253 entries.
The database must have exactly one header page and no staged pages. The
operation creates page 1 as the directory, page 2 as the bitmap, then one
root/leaf pair per table in ID order, followed by the requested free pages.
The bitmap range and all pages must fit one bitmap. Indexes must be exactly
8 bytes; images must be exactly `4096 * (3 + 2 * table_count + free_count)`
bytes. Other work buffers are pages and all handles must be distinct.
It returns the free-page count on success. Invalid inputs are checked before
constructing the images; work buffers may change. It builds the images and
immediately delegates growth to library 18, inheriting its exclusive-lock,
trusted-path, recovery and uncertain-failure rules.

Operations 6–10 check existence, measure, copy, find the next key and find
the floor key by table ID. They take `(write set, directory, roots, table ID,
key or nonnegative bound, root, leaf, overflow, ownership, bitmap work)`,
with destination and offset appended for copy. Missing keys make size and
copy fail; existence distinguishes missing from a zero-length value.
Queries repeatedly validate the complete shared view, and are not indexed
across tables or performance-qualified.
Operation 11 takes `(write set, directory, roots, table ID, root, leaf,
overflow, ownership, bitmap work)` and counts that table's live records using
library 43 operation 14. It validates the shared tree view but not graph
semantics; the caller must keep the locked view stable.
Operation 12 appends the target and result buffers and delegates count and
membership to library 43 operation 15, with the same ordering, isolation and
partial-result requirements.
Operation 13 takes the next-key arguments from operation 9 followed by a
distinct eight-byte output buffer. It delegates to library 43 operation 16,
validates the shared view once, writes the next key in little-endian form and
returns its decoded value length. A zero key and zero length indicate no
successor; a positive key with zero length is a valid empty value. Buffers can
change on failure. The locked view must remain stable; this is not a cursor or
a performance qualification.
Operation 14 takes the same arguments but requires a distinct, nonempty output
buffer whose size is a multiple of 16 bytes. It delegates to library 43
operation 17 and returns the number of ordered entries written, each an
eight-byte little-endian key followed by its eight-byte value length. It scans
strictly after the bound and returns zero at the end. A full buffer does not
prove that more entries exist; continue from the last returned key. Failed
calls can leave partial output, which must be discarded. The caller must keep
the view stable; this batches validation but is not a persistent cursor.
Operation 15 adds a nonnegative maximum record size after the output buffer and
delegates to library 43 operation 18. The distinct buffer must be at least 32
bytes. It returns bytes used, beginning with an eight-byte little-endian count.
Each entry contains an eight-byte key, decoded length and copied length, then
the copied bytes. Equal decoded and copied lengths indicate a complete value,
including an empty value. A positive decoded length with copied length zero
marks the last entry as requiring a separate checked read, or rejection if it
exceeds the caller's size limit. Values above that limit are never copied.
If the next value could fit in a fresh buffer but not in the remaining space,
the operation stops before it; resume after the last returned key. No records
returns an eight-byte zero count. Failure can leave partial output, which must
be discarded. The view and work buffers must remain stable under the lock.
Operation 16 has the same output format and isolation rules, but delegates to
library 43 operation 19 and scans physical keys in descending order. Its bound
is exclusive; zero means start without an upper bound because physical keys are
strictly positive. Continue from the last returned key until the count is zero.
This is a low-level checked scan, not an adjacency index or persistent cursor.

Directory and root-list work buffers may change on failure; failed staging
does not change the write set. Validation rejects orphaned pages, duplicate
ownership, and directory entries pointing to leaves, free pages or the
bitmap. It does not interpret table IDs, enforce graph semantics, allocate
or split pages, manage overflow mutations, or validate resize. The root
directory and bitmap must be mutually consistent. Native Windows journal
publication remains unsupported.

## Experimental shared code-table catalog

Source library 46 composes library 45 with the node, constant, metadata and
binding codecs. Its provisional table IDs are 1 metadata, 2 nodes, 3 edges,
4 integer constants, 5 text constants, 6 exports, 7 imports and 10 byte
constants. Tables 8 and 9 are reserved for signed-edge storage and rejected
by this API. Each table
must already exist in the directory. Keys are positive; metadata uses only
key 1, and an edge record's ID must match its key. Consequently zero and
negative edge IDs supported by the current SQLite representation are not yet
representable. These IDs and the format are not a migration contract.

Operation 1 stages a checked whole-record put with `(write set, directory,
roots, table ID, key, record, root, leaf, overflow, ownership, bitmap work,
scratch)`. Operation 2 reads with the same arguments except scratch; the
destination must have exactly the record size and be distinct from every
work buffer, the write set and cache. It validates the decoded record after
copying, so failure may leave the destination changed. Operations 3 and 4
check existence and delete, while 5 and 6 find next and floor keys; their
arguments are `(write set, directory, roots, table ID, key or bound, root,
leaf, overflow, ownership, bitmap work)`. Return values and bounds follow
library 45. Only put and read validate record contents.

Table 10's record codec accepts arbitrary bytes. Source library 56 operation 1
accepts library 47's eight validation arguments, validates the shared tree
view, then validates every table-10 record and its reference to a node of kind
`BYTES_CONSTANT`. It returns the byte-constant count. It allocates full records,
does not modify the write set, and requires a locked, stable view. Missing
values on draft nodes are allowed. Its dependencies are libraries 27, 45 and 46.

Library 49 operation 3 checks the seven base tables and signed-edge graph in
a ten-table view, but **does not check table 10**; it is not a complete graph
validator. Library 57 operation 1 composes that check with library 56 to
validate the ten-table graph, returning the total record count. Operation 2
uses the same arguments and restrictions as library 49's validated journal
commit, including caller-held exclusive locks and isolated workspaces.
Its dependencies are libraries 45, 49 and 56.

Library 47's seven-table full validator still rejects additional tables, while
its base-only operation 4 ignores them. Library 49 operations 1 and 2 still
require exactly nine tables. Ten-table bootstrap, migration and structured
edits are available. Library 57 alone does not provide a migration path.

The catalog inherits fixed-leaf inline mutation and journal restrictions
from library 45. A POSIX test stages records in all seven tables, commits
them together and reads them after reopening. This is not a validated graph
transaction: it does not itself enforce referential integrity, containment
cycles or export uniqueness. Indexes, allocation, splits, overflow mutation,
migration, and native Windows journal publication remain unsupported.
SQLite remains authoritative.

## Experimental shared catalog validation

Source library 47 operation 1 validates a stable caller-locked shared view
using `(write set, directory, roots, root, leaf, overflow, ownership, bitmap
work)` and returns the total number of checked records. It requires exactly
the seven catalog tables and exactly one metadata record at key 1. It checks every
record with library 46, metadata's optional entry-node reference, edge
endpoints, constant node references and kinds, import/export node
references, and uniqueness of non-NULL export IDs. Root edges may have
source zero. Temporary record buffers are scoped and freed on failure.
The write set is not modified; work buffers may change. The caller must
hold the exclusive lock and keep the view unchanged during validation.

Operation 2 takes the same arguments plus a distinct workspace of exactly
17 bytes per node. It first performs operation 1, then rejects containment
cycles by repeatedly removing zero-indegree nodes. Root edges and
non-containment references do not contribute to the indegree. It returns
the same record count. The workspace may change on failure; the write set
does not.

Operation 3 validates with operation 2 immediately before delegating the
fixed-size journal commit to library 45. It takes library 45 operation 4's
13 integer arguments, followed by the cycle workspace, then its four text
path/name arguments. The workspace must also be distinct from the journal,
commit scratch, indexes and images. A validation failure does not publish a
journal or alter the write set. The caller must exclusively lock the
database and prevent all concurrent access to the staged view and buffers
through validation and commit. Once journal publication starts, library
45's uncertain-failure, path and recovery requirements apply. Linux tests
reject an invalid staged cycle before publication and reopen a successfully
committed catalog. Native Windows journal publication remains unsupported.

Operation 4 checks the seven base tables without requiring that they are the
only tables. It is a partial check for library 49's use, not a complete
graph validation or a safe substitute for operation 1 or 2.

The checks repeatedly scan and validate trees, compare export IDs
quadratically and scan edges for every removed node; they are not
performance-qualified. They do not check complete language semantics,
reverse constant completeness, or guarantee validation remains true after
later mutation. Library 45 and lower-level interfaces can bypass operation
3. These operations inherit library 46's positive-edge-ID and fixed-leaf
limitations and do not make the replacement database ready to use.

## Experimental signed-edge graph catalog

Source library 48 represents every signed int64 edge ID using three physical
trees in a nine-table directory: table 3 stores positive IDs directly, table
8 stores negative IDs except INT64_MIN by their positive magnitude, and
table 9 stores INT64_MIN at key 1 and zero at key 2. Tables 1–7 otherwise
retain library 46's meanings. This provisional layout is not a migration
contract; bootstrap must explicitly create tables 1–9.

Operations 1–4 stage a checked put, read, check existence and delete, using
the library 46 calling convention without its table-ID argument. Put and
read require the record ID to match the requested ID; read requires an exact
edge-sized output buffer. Existence and deletion do not validate record
contents. Operations 5 and 6 take `(write set, directory, roots, signed
bound, output, root, leaf, overflow, ownership, bitmap work)` and return 1
with the checked record for the first ID strictly above the bound or the
greatest ID at or below it, respectively; 0 means no match and leaves output
unchanged. Operation 7 takes the same arguments, ignores the bound and finds
the first signed ID, including INT64_MIN. These separate presence results
avoid confusing edge ID zero with absence.

Operation 8 takes `(write set, directory, roots, physical table, exclusive
physical key, root, leaf, overflow, ownership, bitmap work, output)` and scans
table 3, 8 or 9 in ascending physical-key order. The output must hold at least
88 bytes and must not alias the other handles. It returns the used byte count:
an eight-byte little-endian count followed by entries containing eight-byte
key, decoded length, copied length and a 56-byte edge record. Both lengths
must be 56. Every emitted record and its physical-key/signed-ID mapping are
checked, including the two special keys. Negative IDs consequently appear in
descending logical order. An empty batch uses eight bytes. The view and work
buffers must remain stable under the lock; discard output on error. This is a
bounded physical scan, not a persistent cursor or adjacency index.

Library 49 operation 1 takes the same arguments as library 47 operation 2
and validates exactly nine trees, all base records and references, every
signed edge and endpoint, export uniqueness, the reserved special-key range
and containment cycles across all three edge trees. It returns the total
record count, counting each edge once. It counts nodes with a shared-tree
count operation, then lists node IDs in sorted order and searches them by
binary search. Listing uses a temporary 1024-byte buffer for batches of up to
64 key/length pairs, checks their order and the final count, and releases the
buffer on success or failure. Each batch still validates the shared tree and
measures value lengths. Edge endpoint membership is checked with binary
searches over the listed node IDs, including virtual-root handling, rather
than separate tree lookups for each endpoint.
The cycle check makes two physical-table passes over signed edges using
checked 4096-byte batches of up to 51 records, then uses an in-memory
adjacency index and zero-degree queue. Physical order does not determine
language execution order. Besides the
caller's 17-byte-per-node workspace, it allocates a temporary buffer of
16 bytes per node and per non-root containment edge, plus the fixed node and
edge scan buffers; allocation and size overflow can fail validation.
Underlying tree operations still perform
expensive validation and scans, and the complete path is not yet
performance-qualified. Operation 2 has library 47 operation
3's arguments and performs that validation before the fixed-size journal
commit. Library 47's full validation and commit reject nine-table catalogs;
its operation 4 is deliberately partial and used only as a base check.

Callers must hold the exclusive lock and keep buffers and the staged view
stable throughout validation and commit. Work buffers and read destinations
can change on failure; failed validation does not publish or alter the write
set. Journal failures after publication have the usual uncertain-outcome and
recovery requirements. Linux tests cover signed boundary IDs, sparse ordered
scans, cross-tree cycles, malformed records and validated commit/reopen.
Windows has only cross-compilation for these operations; native publication
remains unsupported. The implementation repeatedly scans complete trees and
is not performance-qualified. Allocation, splitting, overflow mutation,
complete language semantics, SQLite interchange, crash-durability evidence
and production readiness remain open. SQLite remains authoritative.

## Experimental shared-tree leaf splits

Source library 50 operation 1 stages an inline put while splitting the
selected table's leaf, using a free page from the shared bitmap. Arguments
are `(write set, directory, roots, table ID, key, source, source offset,
length, pivot, root, leaf, overflow, ownership, left, right, scratch,
envelope, bitmap work, page work, indexes, images)`. The directory, root,
leaf, overflow, left, right, scratch, bitmap work and page work are each
4096 bytes; indexes is 16 bytes, images is 8192 bytes and envelope is exactly
32 plus the inline value length. Root-list and ownership sizes follow
library 45. All handles, including the source, write set and cache, must be
distinct. The value is limited to 4008 bytes. The pivot must lie strictly
between the selected route's lower and upper bounds; both resulting pages
must fit. Replacing an overflow value is unsupported.

The operation validates the complete shared view, creates both leaf images
and stages the bitmap claim, new leaf, original leaf and modified root in a
private write-set copy. It revalidates ownership before publishing that copy
to the caller's write set. It returns the allocated page ID, or zero when no
free page exists. Failures and no-free-page results leave the original write
set unchanged, although work buffers may change. The caller must exclusively
lock the database and keep inputs stable. Existing library 45 or 49 journal
operations can commit the resulting fixed-size write set.

Linux tests split different trees, check no-free-page and capacity failures,
and journal and reopen the result. Operation 2 omits the pivot argument,
checks whether the inline value fits, and otherwise chooses a size-aware
pivot and invokes operation 1. It returns 0 for an in-place put, the newly
allocated page ID after a split, or -1 if a split needs a free page and
none exists; -1 leaves the write set unchanged. It has the same buffer,
lock and overflow-replacement restrictions. Linux tests cover in-place puts,
replacement, automatic splitting and free-page exhaustion.

Windows cross-compilation is not native runtime validation. Library 50
does not split full routing pages, mutate overflow values or grow the file.
General transactional allocation remains open.

Library 50 operation 3 merges the leaf selected by a positive key with its
immediate right neighbor and frees the right page in the shared bitmap.
Arguments are `(write set, directory, roots, table ID, key, root, left,
right, overflow, ownership, merged, bitmap work)`. Page buffers are 4096
bytes; roots and ownership follow library 45, and all buffers, the write set
and cache must be distinct. It returns the released page ID. The merged
records must fit in one leaf and the selected leaf must have a right
neighbor. The operation validates shared ownership before and after the
change and uses a private write set, so errors leave staged changes intact
although work buffers may change. The caller must hold the exclusive lock.
It preserves overflow references. Operation 4 takes the same arguments,
selects a fitting right neighbor or, failing that, a fitting left neighbor,
and returns the released page ID, or zero when neither fits. It can be
called after a deletion, but those two separate calls are not one atomic edit.

## Experimental growing code-table puts

Source library 51 operation 1 validates a record for tables 1–7 and 10 using the
same checks as library 46, then stages an inline put using library 50
operation 2 or a larger record using library 54 operation 1. Its arguments
are `(write set, directory, roots, table ID, key,
record, root, leaf, overflow, ownership, left, right, scratch, envelope,
bitmap work, page work, indexes, images)`. The envelope size must be
exactly 32 bytes plus the record size for records at most 4008 bytes, or
exactly 32 bytes for larger records. Operation 2 omits the table ID,
accepts any signed edge ID, checks that the edge record matches, and routes
it to the appropriate physical tree in the nine-table layout.
Operations 3 and 4 delete a code-table key or signed edge, respectively.
They take the corresponding library 46 or 48 existence-check arguments,
reclaim overflow pages when necessary, and return 1 if deleted or 0 if
absent. They check keys and storage structure, not the deleted record's
contents or remaining graph references.
Operations 5 and 6 delete a code-table key or signed edge and merge a
fitting adjacent leaf in one atomic staged edit. Their arguments are
`(write set, directory, roots, table ID, key, root, leaf, right, overflow,
ownership, merged, bitmap work)`, omitting the table ID for signed edges.
Buffers follow library 50 operation 4. They return 0 when absent, 1 when
deleted without a merge, and 2 when deleted and merged. Overflow pages
are reclaimed on deletion. Errors leave the write set unchanged; work
buffers may change. These operations do not enforce graph references.

Put operations 1 and 2 return 0 for an in-place put, the new leaf page ID for a
split, the first overflow page ID for a larger record, or -1 without changing
the write set when free pages run out. A larger new or inline-replacement
record can split its leaf to make room for an overflow reference; the split
and chain allocation are staged atomically. Existing overflow values are
atomically replaced using reclaimed pages, or reclaimed and replaced inline,
splitting the leaf if necessary. Locking and
buffer isolation follow libraries 50 and 54. Individual puts do not
check graph-wide references or cycles; validate and commit a nine-table graph
with library 49. Linux tests exercise typed node splitting, multi-page node
records, exhaustion, signed edge placement, validation and reopen. Windows
has cross-compilation only. File growth requires library 52 or 53; SQLite
migration remains unfinished.

## SQLite migration preflight

`python -m gubid migration-preflight PATH` reads one consistent SQLite
snapshot and emits a JSON report. It checks draft structural integrity and
the experimental catalog's constant-node kinds, counts records in the nine
physical tables (including the three signed-edge partitions), and reports
per-table minimum leaf and overflow-page counts. UTF-8 byte lengths are used
for node intentions and text constants. It also reports the cycle workspace
size and detects when the calculated minimum necessarily exceeds one routing
page or bitmap. The command exits 1 when it reports issues and 2 on errors.
The default nine-table preflight rejects byte constant values and byte-literal
nodes even when their value is absent. Python callers may explicitly use
`migration_preflight(..., table_count=10)` to size byte records and check their
node kinds. `CatalogSnapshot(..., table_count=10)` and the corresponding
snapshot/key/row encoders produce ordered ten-table records, including raw
bytes; their defaults remain nine-table. `decode_catalog_record`,
`catalog_records_json` and `write_catalog_sqlite` also accept explicit
`table_count=10` for checked byte-record interchange and new SQLite files.
JSON represents byte values as hexadecimal. Low-level `stage_native_catalog`,
`stage_new_native_catalog` and `iter_native_catalog` also accept explicit
`table_count=10`, using library 57 to validate the full view. Their default
remains nine. A Linux integration test stages a pinned byte snapshot, commits,
reopens, scans and exports it to SQLite. Physical and structured edits, node
counting, batched and ordered row queries, graph edge queries
and compiler-subset validation accept explicit `table_count=10`. The migration
and export CLI commands accept `--table-count 10`; their default remains nine.
`import_catalog_snapshot` and `verify_native_catalog` use the pinned snapshot's
table count; `export_native_catalog_sqlite(..., table_count=10)` explicitly
exports a caller-locked ten-table view. Python migration planning and
publication also use the pinned snapshot's table count. A Linux integration
test plans, publishes, reopens and exports a ten-table byte catalog.
Platform qualification is mandatory before switching backends.

These are necessary checks and lower bounds, not a proof that a catalog fits
or can be migrated: page fragmentation, write-set limits, runtime failures,
complete language semantics, crash safety and platform behavior are not
validated. The report always sets `migration_supported` to false. It does
not write a native-format database or modify SQLite. SQLite remains
authoritative until real migration, validation and explicit approval.

`gubid.migration.iter_catalog_snapshot(path)` encodes the nine provisional
catalog record types from the same read-only SQLite transaction used for
preflight, yielding records ordered by physical table and key without
materializing the encoded record collection. Preflight itself can use memory
proportional to the graph, and individual records are materialized. An error
can occur after earlier records have been yielded; consumers must discard or
roll back partial results. Exhaust or explicitly close the iterator to release
its read transaction. `catalog_snapshot(path)` provides the same records as
an in-memory tuple. Tests compare the bytes
to the GUBID codecs and exercise GUBID bootstrap from a header-only file,
staging, graph validation, journal commit and reopen on Linux. It does not
create or import a native database, stream
all validation, prove catalog capacity, or guarantee a stable interchange format.
Windows journal publication remains unsupported.

`verify_catalog_snapshot(path, records)` compares an ordered record iterator
against a fresh SQLite snapshot, reports the first mismatch and returns the
matching count. It closes its SQLite transaction on success or error but does
not own the supplied iterator. It avoids accumulating encoded records, subject
to the preflight memory limits above. Matching bytes alone do not validate the
source of those records, native storage integrity, or crash durability; the
caller must separately validate and consistently scan the destination.

For a migration that must compare against the same source version it encoded,
`with CatalogSnapshot(path) as snapshot` pins one read-only SQLite transaction.
Its `report`, `records()` and `verify(records)` use that same snapshot even
when a WAL writer commits changes. Exhaust or close record iterators before
closing the session; do not share the session across threads. Close it promptly:
long-lived readers can retain WAL history or block writers in rollback-journal
mode. Errors can occur after records are yielded, and matching a snapshot does
not validate destination storage or prove migration readiness.

`gubid.catalog_interchange.catalog_records_json(records)` performs the reverse
conversion from supplied provisional record bytes to canonical SQLite JSON
interchange. It checks record headers, canonical fields, physical key
placement, UTF-8, SQLite constraints and the same preliminary graph checks.
It rejects duplicate or inconsistent records and uses an in-memory SQLite
database; it does not read native files or establish crash safety or semantic
readiness. A Linux test compares the reopened, graph-validated catalog records
to the source's canonical interchange after scanning all nine tables without
using the source keys. This is not yet a streaming native export or migration
tool.

`write_catalog_sqlite(records, path)` validates supplied records and publishes
a new SQLite file using a same-directory temporary database and a no-replace
hard link. Existing paths are not overwritten. The parent must be trusted and
its filesystem must support hard links; failures before publication leave no
destination. A cleanup error after linking may be reported even though the
destination exists; inspect it before retrying. A process interruption can
leave a temporary directory, and directory synchronization and crash
durability are not promised. It does
not scan or validate native storage itself. Records are loaded individually
into the temporary SQLite database, though graph preflight can use memory
proportional to the graph.

`iter_native_catalog(call, write_set, directory, roots, root, leaf, overflow,
ownership, bitmap, cycle_workspace)` scans a caller-supplied nine-table native
view. The callable dispatches integer-only GUBID library operations and returns
`(error, result)`; the handles must belong to its loaded runtimes. The scanner
first invokes library 49's graph validation, then scans each physical table in
key order via library 45 operation 15, using an 8192-byte private packed-record
buffer until the iterator is exhausted or closed. Values that cannot fit use
operation 8 and a temporary positioned buffer that is released before
yielding `(table, key, bytes)`. It checks
strict key order, record-copy lengths and the final record count. Optionally
set `max_record_bytes` to reject oversized records before allocation, or
`max_records` to reject a validated catalog count before copying any records.
`max_total_record_bytes` bounds the cumulative physical payload lengths
yielded by a complete scan, checking each length before a separate oversized
record read. The fixed packed buffer can already contain record data; this
limit does not bound graph-validation work, metadata, caller-retained results,
or total process memory. Partial results must be discarded on failure.
`NativeCatalogError` reports the library, operation and GUBID error code;
cleanup errors can replace an earlier failure.

The caller must open and recover the database, hold its exclusive lock, and
keep the write set, cache and all work buffers stable until iteration finishes
or is closed. Work buffers can change, and partial results must be discarded
on any error, including a final count mismatch. Native mutation or unlocking
can invalidate the view without detection. The scan still checks the full
shared view once per packed batch, and again for each oversized value that
needs a separate read. Without an optional bulk buffer reader, copying also
requires one runtime call per byte; this is not performance-qualified. Linux integration bootstraps, commits,
reopens and validates all nine tables, then passes this scanner directly to
snapshot verification and SQLite publication. The scanner does not open a
file, build or load libraries, establish a migration transaction, prove
durability, or validate complete language semantics. Successful Windows
journal publication is still unsupported; SQLite remains authoritative.

`stage_native_catalog(call, records, write_set, directory, roots, root, leaf,
overflow, ownership, left, right, scratch, bitmap, page, indexes, images,
cycle_workspace)` provides the complementary staging step. It requires an
empty write set and empty physical tables, and consumes strictly ordered,
unique `(table, positive key, bytes)` records. It maps the three physical edge
tables back to signed IDs, stages each record through library 51, and invokes
library 49's nine-table graph validation after the input ends. It returns the
validated record count; `max_record_bytes` can limit individual allocations.
`NativeCatalogCapacityError` reports insufficient free pages; other GUBID
operation failures raise `NativeCatalogError`.

The caller supplies all handles, the cycle workspace sized for the final
node count, and a stable locked view with adequate bitmap, tree, journal and
write-set capacity. The function neither bootstraps nor commits the database,
owns the input iterator, grows the file, retries allocation, or validates
complete language semantics. **On any failure, discard the entire write
set:** earlier records may have been staged, although temporary record buffers
are released. Cleanup errors can replace the original error. Validation and
the current byte-by-byte source copy are deliberately expensive; this is not
a production import or a durability guarantee. A trusted `write_buffer`
callback can replace byte-by-byte source copying; it must write the supplied
bytes unchanged into the provided buffer and raise on failure. The Linux round trip stages a
pinned SQLite snapshot, commits and reopens it using the existing experimental
journal, then scans and verifies it. Windows successful publication and
automatic recovery remain unsupported.

`stage_new_native_catalog` accepts the same staging inputs except that a cache
and positive write-set capacity replace the supplied write set. It creates a
private write set and releases it on any staging or validation failure; an
error during release may replace the original exception. On success it
returns `(write_set, record_count)` and transfers responsibility for committing
or releasing the set to the caller. It still requires a stable, locked cache
and empty tables, and does not bootstrap, resize, commit or recover a file.

`build_native_catalog_libraries(output_root, name)` in `gubid.native_build`
builds the bundled native catalog source dependency closure as shared
libraries, deploys their standard-library dependencies alongside them, and
returns a library-ID-to-path mapping in dependency order. A C compiler and
archiver are required. The name must be fresh: source databases, generated C,
objects, manifests and libraries are retained, and failures can leave partial
outputs. The build directory and toolchain must be trusted. No concurrent
builds may use the same name.

The caller must load one mutually consistent set, including the returned
positioned-file runtime, and ensure the dynamic loader does not reuse
incompatible libraries already loaded in the process. Use a fresh process for
isolation. Building is not a guarantee of ABI compatibility with arbitrary
libraries, crash safety, cross-platform support or backend readiness.

`NativeCatalogRuntime(libraries)` adapts caller-loaded `ctypes.CDLL` objects
keyed by numeric library ID to the integer-call interface used by both
functions. Its `write_buffer` method uses the positioned runtime's checked
bulk-copy operation and can be passed as the staging callback. Supply matching
library implementations and the same loaded positioned runtime that owns the
handles; this class does not build, load, authenticate or keep file handles
safe. It changes ctypes function signatures and is not thread-safe. Its
`read_buffer` method copies a checked positioned-buffer range into
Python-owned bytes through a dedicated C helper. The caller must use the
matching positioned runtime and keep the buffer alive and unchanged during
the copy. `iter_native_catalog` accepts this optional bulk-read callback and
checks its returned type and length; without it, the scanner retains its
per-byte fallback. Verification and export use the callback when provided by
the dispatch object. The C helper takes a raw destination pointer; native
callers must provide a writable, nonoverlapping region of the requested size.
`create_locked_file(path)` exclusively creates an empty file and locks it,
returning a caller-owned handle; it can prepare a private journal. It does
not sync the file or directory, and a lock failure can leave the file in
place. Paths must be trusted and names must match the journal protocol.
`create_header_file(path,
identity)` exclusively creates a file, locks it, initializes one header page
and requests file sync, returning the locked handle to the caller. It rejects
existing files and invalid identities. Failure after creation may leave an
empty or partial file; the caller must inspect and safely remove it before
retrying. The directory must be trusted, and directory sync and publication
are not performed. File sync alone does not establish crash durability.
Its `commit_catalog` method
adapts library 49 operation 2 by default, or library 57 operation 2 with
`table_count=10`, taking its 14 integer arguments plus four
named Unicode path arguments. It validates paths for NUL before encoding UTF-8;
the library checks the graph and journals the staged pages. The caller must
provide an exclusively locked database and private locked journal, correctly
sized distinct buffers, and stable names in a trusted directory. A commit
failure can leave an uncertain outcome and invalidate the set or cache:
discard them, close, reopen and recover the designated journal before access.
The method does not open files, manage locks, create journals, retry, or
guarantee crash durability. Windows publication remains unsupported.

`create_native_catalog(runtime, ...)` composes create-only locked header
creation, a cache, a private journal and bootstrap. It defaults to nine tables;
`table_count=10` explicitly creates ten empty trees. It accepts a
trusted directory and three distinct simple names, rejects invalid identity,
transaction and size inputs before creation, and closes its handles on
return. It does not replace existing database or temporary paths. Use a
private destination name: this is not final no-replace publication, and
other processes can observe the file before bootstrap finishes. Failures can
leave partial files or a journal with an uncertain outcome; inspect and
recover before access or cleanup. It does not independently sync the creation
directory, prove durability or support Windows journal publication.
Its `bootstrap_catalog` method adapts library 45 operation 5 for a locked
header-only database and a caller-supplied table ID array, work buffers,
private journal and trusted paths. It journals the empty trees and returns the
free-page count; it inherits that operation's size, cache invalidation and
uncertain-outcome rules. `open_recovered` adapts library 10 operation 13: it
opens an existing database, locks it, and recovers the designated journal,
returning a still-open, still-locked handle owned by the caller. It closes the
handle on failure, but recovery may already have changed persistent state.
The supplied directory and names must identify the opened database; they
cannot protect an untrusted directory. These methods do not orchestrate a
complete import or prove crash durability. On Windows the no-journal path can
open, but bootstrap publication and recovery of an existing journal fail closed.

`NativeCatalogCache(call, database, capacity, identity)` is a context manager
that allocates a temporary header scratch buffer, creates a page cache and
releases it on close. Its `handle` is valid only until close. It borrows the
caller-owned exclusively locked, recovered database file, which must remain
open and locked throughout. Release all dependent write sets and workspaces
before closing the cache. Construction and cleanup failures may replace an
earlier error; the class does not recover the file or manage its lock.

`RecoveredNativeCatalog(runtime, path, capacity, identity, ...)` opens and
recovers an existing database under an exclusive lock, then creates its page
cache. Its context manager exposes `database` and `cache` handles and closes
the cache before the database. Release dependent sets and workspaces first;
neither handle is valid after close. The directory and names must identify the
same database and its journal and be trusted. Recovery may change persistent
state even when opening fails, and cleanup errors may replace earlier errors.
It does not publish files or establish crash durability; Windows recovery of
an existing journal remains unsupported.

`NativeCatalogJournal(runtime, path)` creates a private empty locked journal
and closes its handle on context exit. It never unlinks the path: on a failed
commit, the temporary or published journal may be needed for inspection or
recovery. The caller must use a unique trusted path matching the commit names
and remains responsible for recovery and safe orphan cleanup.

`NativeCatalogWorkspace(call, cache, node_count, table_count=9)` owns distinct
positioned buffers for a nine- or ten-table view. It obtains the page count from
the caller's active cache and sizes the root list, ownership bytes, cycle
workspace and page/batch buffers for that view. It is a context manager; close
it before its positioned runtime is cleaned up. Construction failures release
previous allocations, and closing attempts to release every buffer even if one
release fails. Cleanup errors can replace another exception. Do not free or
modify its handles independently or use them after close. The caller must
hold the lock and supply the exact final node count; rebuild the workspace if
the page or node count changes. This only manages memory, not locks, files,
write sets, journal buffers, durability or concurrent mutation.

`bootstrap_native_catalog(runtime, cache, journal, transaction, free_pages,
..., table_count=9)` creates a private write set, encodes the ordered table IDs
(nine by default, or ten when explicitly requested),
allocates the exact bootstrap buffers and journals the empty catalog. It
returns the requested free-page count and releases its temporary resources.
The caller supplies the locked header-only database through its cache, a
private locked journal and trusted paths, and retains those handles. Failures
including cleanup errors can leave an uncertain outcome; close, reopen and
recover before access. This does not create or publish the database file,
automatically choose free space or prove durability. Windows publication
remains unsupported.

`import_catalog_snapshot(runtime, snapshot, cache, journal, transaction,
capacity, ...)` composes those primitives for a **pre-existing empty** native
catalog. It sizes workspaces from the pinned `CatalogSnapshot`, stages its
records in a private write set, validates the graph, allocates correctly sized
commit buffers and calls the restricted journal commit. It returns the record
count and releases its write set and temporary buffers; the snapshot, cache,
file and journal handles remain caller-owned. Cleanup failures can replace
the original exception.

The caller must first create and bootstrap the destination, recover it, hold
the exclusive lock, supply a private locked empty journal and stable trusted
paths, and keep the snapshot open. The bounded single-bitmap, root, free-page,
write-set and journal limits still apply; there is no automatic growth or
retry. After a commit failure or an error after commit, the outcome may be
uncertain: close, reopen and recover before accessing the destination. On
success the caller must reopen and independently scan and compare the
destination against the same pinned snapshot. This is not a no-overwrite
publication protocol, a complete migration command, a durability guarantee
or approval to switch the compiler. Windows journal publication remains
unsupported.

`import_snapshot_to_new_native(runtime, snapshot, ...)` composes private
create-only bootstrap, recovered open, journaled import, a second recovered
open and verification against the same pinned `CatalogSnapshot`. It validates
the five distinct simple path names, sizes and transaction IDs before file
creation, and returns the verified record count. The caller supplies and
continues to own the open snapshot, trusted directory, page and write-set
capacities, and separate transaction IDs. The destination is visible before
verification; it is not final no-replace publication. Any failure may leave a
partial or complete database or journal; inspect and recover before use or
cleanup. There is no automatic growth or retry, full semantic validation,
durability guarantee, Windows journal support, or approval to replace SQLite.

`import_snapshot_with_growth(runtime, snapshot, ..., attempts, capacity)`
imports into an existing recovered, empty private catalog. Each ordered
attempt supplies a distinct import temporary name, journal name and positive
transaction ID; all but the last also supply a distinct growth journal and
transaction and a positive page increment. It validates the whole plan before
opening files. On a staging `NativeCatalogCapacityError` it discards the
private write set, checks that the persisted shared tables are empty, and
uses library 52's storage-validated growth. Graph validation cannot be used
at that point because the empty catalog has no required metadata. It reopens
after growth, retries with the same pinned snapshot, and after success reopens
and verifies the result. Non-capacity errors and exhausted attempts are not
retried; journal or cleanup failures may have uncertain outcomes. Failed
attempts can leave private temporary journals and are never deleted
automatically. It returns `(verified_record_count, successful_journal_name)`
so the caller can reopen using the correct recovery name. All names, locks,
recovery and trusted-directory rules remain
the caller's responsibility. The retry plan is bounded and caller-selected;
it does not overcome write-set or single-bitmap limits, choose sizes, publish
the result, establish durability, or support Windows journal publication.

`publish_verified_native_catalog(runtime, snapshot, ...)` reopens and
recovers a private native database under an exclusive lock, verifies it
against the still-pinned snapshot, and keeps the lock while publishing it
with a same-directory no-replace hard link. It requests directory sync before
linking, after linking, and after unlinking the private name. It requires a
trusted POSIX directory supporting directory-relative operations, hard links
and directory sync; Windows fails closed. It rejects a non-regular private
path. Existing destinations are not replaced. After a publication or cleanup
error, either or both names may remain, including a complete destination:
inspect them before retrying or cleanup. A crash can likewise leave both
names. Other clients must not mutate the file through another name, and the
directory must not be modified by untrusted parties. These sync requests are
not a validated power-loss guarantee and do not authorize a backend switch.
The destination needs its own correctly named journal for future operations.

`migrate_snapshot_to_native(runtime, snapshot, ...)` composes private
bootstrap, the bounded import/growth plan, recovered verification and
no-replace verified publication. It validates all supplied names and
transaction IDs and checks POSIX directory sync support before creating a
file. The snapshot stays pinned throughout. The caller must provide a
trusted directory, a private name, a final destination name, bootstrap
journal names, page sizes, write-set capacity and the complete retry plan.
The operation does not replace an existing destination, but any failure can
leave private files, journals or an already-published destination. Inspect
and recover before retrying or cleanup. It is an experimental Python API,
not a backend switch, complete semantic check or crash-durability guarantee;
Windows publication remains unsupported.

`plan_native_migration(snapshot, ...)` uses preflight's page lower bound to
produce JSON-serializable options for `migrate_snapshot_to_native`: a private
filename, distinct deterministic journal names and transaction IDs, an initial
free-page budget, and a bounded geometric growth plan. It does not create,
reserve or check any paths. The lower bound is not guaranteed sufficient,
and explicit write-set capacity and the single-bitmap limit can still prevent
migration. The import stages all its pages in one write set, so the default
capacity is four times the page lower bound (at least 16); a too small explicit
`--capacity` fails with a bounds error (16) from the write-set library.

**Current size limit.** Each catalog table is a two-level tree: one routing page
with at most 254 leaf entries. In the benchmark (integer constants with a short
intention) `raw_nodes` used 222 entries at 4,000 nodes, so migration fails
with a bounds error (16) between 4,000 and 5,000 nodes, whatever the capacity.
Larger databases need a deeper tree, as used by the
[database directory](#database-directory-layout).

It does not reserve a database identity or transaction IDs; the
caller must do so and choose a trusted directory and unused names.
`python -m gubid migration-plan DB --directory DIR --name NAME --identity ID
--first-transaction ID` prints the plan without writing a native file.
The CLI closes its snapshot after planning; execution must open and keep a
fresh pinned snapshot, and may need a new plan if the source changed. Planning
does not check platform support, establish readiness or authorize a switch.

`python -m gubid native-migrate DB --directory DIR --name NAME --identity ID
--first-transaction ID --build-root BUILD_DIR --build-name FRESH_NAME` builds
the bundled shared libraries, then pins a fresh SQLite snapshot, replans and
performs the same verified POSIX migration. Invoke it in a fresh process with
a trusted environment, build directory and destination directory. The
identity and transaction IDs must be reserved by the caller; generated paths
are not reserved. The command keeps generated build outputs, never switches the
compiler away from SQLite and does not provide production durability.
Failure may leave partial build files, journals, private files or even a
published destination; inspect and recover before retrying. Native Windows
publication remains unsupported.

`python -m gubid native-export NATIVE --output NEW_SQLITE --identity ID
--journal JOURNAL_NAME --build-root BUILD_DIR --build-name FRESH_NAME` builds
the bundled libraries, opens and recovers the native catalog under an
exclusive lock, and exports a validated SQLite file without replacement.
The journal name must match any pending transaction against that catalog;
an incorrect name can bypass needed recovery. After migration, use a separate
consistent journal name for future transactions against the published name.
Use trusted directories and a
fresh process. The output directory must support hard-link publication.
Existing output files are never replaced. Failures may leave partial build
outputs or a published SQLite file, and neither command proves crash durability.
This command currently requires POSIX publication support and rebuilds the
libraries for each fresh build name.

`verify_native_catalog(call, snapshot, cache, capacity)` allocates its own
workspace and read-only write-set view, validates and scans a caller-locked,
recovered native catalog, and compares it with the supplied pinned snapshot.
It returns the matching record count and closes the scan, set and buffers on
success or failure. A mismatch can occur after partial scanning; cleanup
errors can replace it. The caller still owns the snapshot, cache, file and
exclusive lock, and must keep the view stable throughout. An optional maximum
record size bounds individual scan allocations. This checks encoded content
and selected graph/storage invariants, not complete semantics, durability or
safety of subsequent mutations.

`export_native_catalog_sqlite(call, cache, capacity, path)` counts native
nodes with one shared-view validation, then allocates a correctly sized cycle
workspace, validates and scans the nine-table view, and passes the records to
`write_catalog_sqlite`. It
publishes a new SQLite file without replacing an existing path and does not
need a source SQLite snapshot. The caller must exclusively lock the recovered
native database and keep it unchanged throughout both passes. The destination
directory must be trusted and support hard links. The scan is expensive and
an optional maximum record size bounds individual allocations. Errors before
publication do not create a destination; a cleanup error or interruption after
publication can leave the destination present, so inspect it before retrying.
This does not prove complete language semantics or crash durability, and does
not authorize replacing the compiler's SQLite backend.

Both export and comparison support `--max-catalog-records` and
`--max-catalog-bytes` (Python `max_catalog_records` and `max_catalog_bytes`)
for the scanned native view. The byte limit counts physical record payloads,
not total memory, validation work or SQLite overhead. Comparison also
preflights the independent SQLite snapshot, which these limits do not bound.
Recovery can modify the native catalog before either limit is enforced.

`apply_native_catalog_edits(runtime, edits, cache, journal, transaction,
capacity, node_count, ...)` applies ordered physical-table `put` and `delete`
operations in a private bounded write set. Puts require encoded record bytes;
tables 3, 8 and 9 use the same physical signed-edge mapping as migration.
Deletes report whether a key existed. The operation validates the complete
staged graph immediately before journaled commit, using the caller-supplied
exact final node count; an unchanged batch is still validated but not
committed. It returns counts of puts, deleted and missing keys and staged
pages. Any error discards the private set; after any error the caller must
close, reopen and recover before access because a commit outcome may be
uncertain. The caller owns the locked database, stable cache, input iterator,
private locked journal and trusted paths. Record-size, free-page, write-set,
single-bitmap and journal limits remain; no automatic growth or retry occurs.
The checks are not complete language semantics, indexes, or a durability
guarantee, and Windows journal publication remains unsupported.

For either physical or structured edits, `semantic_profile="executable"` or
`"library"` additionally scans the staged graph into an in-memory SQLite
database and runs the current compiler subset before any journaled commit,
including on an unchanged batch. Rejected programs are not committed. This is
an optional bridge, not a native semantic engine: it requires memory for the
entire catalog and compiler state, does not bound total memory, checks only
the current compiler subset and does not resolve or link external libraries.
The stable exclusive lock and recovery requirements still apply.

`validate_native_catalog_semantics(call, cache, capacity, profile=...)` runs
the same compiler-subset check on an existing, exclusively locked stable view
without editing or committing it. It derives the node count when omitted;
otherwise callers must provide the exact count. It validates the graph once
before loading records. It materializes the catalog
in memory, may perform multiple full scans, and does not link external
dependencies or establish complete semantics or durability.
`native-validate NATIVE --profile executable|library --identity ID --journal
PRIOR --build-root DIR --build-name FRESH` exposes this check as a versioned
JSON success result without emitting C. The executable profile is the default.
The compiler still generates C internally, and this is not complete semantic
validation. Recovery can modify the catalog; use the exact pending journal name,
a trusted fresh process and `--table-count 10` when byte literals are present.
The command has the same POSIX, memory and recovery limitations as the native
compiler bridge, and `--max-record-bytes` limits individual records only.

`inspect_native_function` and `native-function-inspect NATIVE FUNCTION_ID
--identity ID --journal PRIOR --build-root DIR --build-name FRESH` return the
same static call graph, bindings, intentions and recursion groups as SQLite
`function-inspect`. They validate and copy the complete locked catalog into
in-memory SQLite; neither the catalog nor result size is bounded. Optional
`--max-nodes` and `--max-edges` limit distinct node lookups and edge IDs read
during inspection, but not the staging copy or output bytes. The helper
does not prove execution, resolve external implementations or perform complete
semantic validation. `--max-record-bytes` limits individual records only, and
byte literals require `--table-count 10`. Exact-journal recovery, continuous
locking and POSIX process limitations remain the same as `native-compile-c`.

`inspect_native_intention_graph` and `native-intention-graph NATIVE NODE_ID
--identity ID --journal PRIOR --build-root DIR --build-name FRESH` return the
same reachable intention graph and external-library metadata resolution as
SQLite `intention-graph`. Optional repeated `--library` paths supply published
metadata without executing library code. They materialize the complete locked
catalog and graph in memory, without a total-memory or result limit.
`--max-record-bytes` limits individual records; byte literals require
`--table-count 10`. Use trusted paths and the exact recovery journal, and
retain the exclusive lock as for the other native staging operations.

`encode_catalog_row(table, row)` converts one structured row using the
interchange table and column names to its provisional physical table, key
and bytes. It handles all signed edge IDs and validates individual fields.
`decode_catalog_record(table, key, data)` performs the reverse conversion and
rejects malformed or noncanonical records. Both operate on one record only:
they do not check references, graph constraints, language semantics or a
database transaction. The snapshot encoder uses the same row encoder.

`apply_structured_native_catalog_edits` accepts ordered row puts
`{"op":"put","table":...,"row":...}` and logical-key deletes
`{"op":"delete","table":...,"key":...}` using interchange table names.
It maps signed edge IDs through `encode_catalog_key`, encodes individual
rows and delegates to the same private validated journal commit. An exact
final node count can be supplied; otherwise it materializes the edit stream,
validates the original graph and derives the final count from ordered node
puts and deletes before staging. `max_edits` can bound that materialization.
The view must stay locked and unchanged across all passes. Explicit counts
permit callers to construct a valid final graph from an initially invalid
view, while automatic counts require a valid original graph. Caller ownership,
failure recovery and capacity limits are unchanged. This remains a
provisional numeric-ID interface, not full language-semantic validation.

`python -m gubid native-apply NATIVE BATCH.json --identity ID
--temporary TEMP --journal JOURNAL --transaction ID
--build-root BUILD_DIR --build-name FRESH_NAME` provides this structured edit
interface in a fresh POSIX process. The batch (or standard input with `-`) is
`{"format":"gubid-native-edits","version":1,"edits":[...]}`. Use the row
and key forms above; byte constant row values are even-length hexadecimal
strings and require `--table-count 10`. It reports put, deleted, missing and
staged-page counts as JSON. Optional `--max-edits` and `--max-record-bytes`
bound the count and individual encoded records, not the input JSON or total
memory; `--semantic-profile` enables the compiler-subset check described above.
By default JOURNAL is used for recovery and the new transaction, allowing a
stable name across invocations. `--recovery-journal PRIOR` overrides the
recovery name when the previous operation used a different one. The recovery
name must be the exact name of any pending journal; an incorrect name can
bypass recovery. The database, temporary and each journal name must be simple;
TEMP must differ from the database and both journal names, and each journal
must differ from the database. TEMP must be unused and JOURNAL must be absent
after recovery. The caller must coordinate names and reserve transaction IDs.
By default the command does not grow or retry, and even an unchanged batch can
leave its private temporary journal. The opt-in `--growth-pages` behavior and
recovery planning are described below. Errors or interruption can leave files or an uncertain
commit; close, inspect, reopen and recover with the correct journal before
reuse. Use trusted directories and a fresh build name. This experimental
command does not establish crash durability or authorize a backend switch.

`apply_native_graph_batch` applies the existing versioned `graph-apply` batch
format to a recovered, exclusively locked native catalog. It validates and
loads the complete native graph into an in-memory SQLite staging database,
runs the same graph builders and optional compiler-subset validation, computes
physical record differences, and submits all deletions and puts to one
validated bounded native journal commit. It returns the graph builder's
aliases and report alongside change and staged-page counts. The original
catalog is not edited if staging, validation or the change limit fails. As
with other native commits, close and recover after errors because failures
during publication or commit have uncertain outcomes.

`apply_native_graph_batch_with_growth` provides bounded retries for a
caller-supplied list of edit and growth attempts, using the same attempt
format as `import_snapshot_with_growth`. Names and transactions must be
distinct, and every planned attempt path must initially be absent. It recovers
the exact supplied prior journal and holds one exclusive lock across all
attempts. Only a staged free-page exhaustion is retried: the write set is
discarded, the original graph is validated, and a separate journaled growth
transaction is committed before retrying. Growth may remain committed even if
the graph edit ultimately fails; the graph edit itself is one transaction.
Write-set exhaustion and all other failures are not retried. The result includes
the final journal name and completed growth counts. `NativeCatalogGraphRetryError`
reports the active phase, recovery journal when known, and completed growth
steps; an uncertain commit or cleanup failure requires closing and recovering
the exact named journal. If paths conflict or a process is interrupted, inspect
all planned names to determine the exact pending journal before opening the
catalog; never recover a guessed name or remove files blindly. The directory
must remain trusted and stable. The validated original graph and batch are
staged once under the lock; retries reuse the resulting physical edits and
original node count, while each attempted commit still validates the graph.
The single bitmap and bounded write set still limit capacity. POSIX
publication is required. A Linux integration test checks that another process
cannot take the database lock before, during or after growth and before retry;
it can acquire the lock after the operation returns.

`apply_structured_native_catalog_edits_with_growth` provides the same retry,
locking, naming and recovery rules for ordered structured edits. It encodes
the edits and derives original and final node counts once, then reuses them
across attempts. `NativeCatalogEditRetryError` reports the same recovery
details as the graph-specific error. Validation of the staged graph and any
requested compiler subset occurs after staging, so a separate growth commit
can persist even when later validation rejects the edit.

`native-edit-preview NATIVE EDITS.json` accepts the same structured edit
document as `native-apply`, stages the edits into a private native write set,
validates the final graph and optionally checks the compiler subset, then
discards the set without publishing it. It reports original and final node
counts, puts, deletes, missing deletes and staged-page count. It requires the
same free-page and write-set capacity for staging, does not grow the file or
reserve capacity, and cannot prove that a later journaled commit will succeed.
The exact supplied prior journal may be recovered, which can modify the catalog;
preview creates no new journal. A later write can invalidate the result. It
inherits POSIX, locking, trusted-directory and record-size limits.

`native-graph-apply NATIVE BATCH.json` wraps this in a fresh POSIX process
with the same identity, journal, transaction, build, capacity and layout
options as `native-apply`; `-` reads the batch from stdin. `--max-changes`
bounds changed physical records, not graph operations, input size, scanned
records, staging copies or total memory. `--max-operations` on graph apply
and preview limits top-level batch operations before native recovery or
staging; the Python graph APIs expose `max_operations` as well. This does not
bound input bytes, nested arguments, generated records, scanned records or
staging memory, and JSON parsing precedes the CLI check. The native graph is
materialized in SQLite; private temporary triggers capture the original value
of each touched row, and only touched rows are encoded and compared afterward.
`--max-touched-rows` optionally bounds distinct logical table/key pairs touched
by the batch, including rows later reverted or deleted; a key change counts
both keys. The batch rolls back in SQLite if the limit is exceeded. The
corresponding Python graph APIs accept `max_touched_rows`. The limit does not
bound row size, parsed input, the SQLite copy or total memory; journal recovery
can still modify the catalog before the batch runs. `--max-changes` separately
bounds net physical edits, not touched rows. `--max-catalog-records` bounds the
original physical record count before copying catalog records into SQLite;
the Python graph APIs expose `max_catalog_records`. An initial node count can
reject early, but the complete graph must otherwise be validated to obtain the
record count. This limit does not bound record sizes, graph validation work,
SQLite overhead, new rows produced by the batch, parsed input or total memory.
`--max-catalog-bytes` (Python `max_catalog_bytes`) separately limits the sum
of original physical record payload sizes copied into SQLite. A scan may already
have copied packed data into its fixed buffer before rejecting a record; it
checks the budget before a separate oversized-record read. This does not bound
graph validation, SQLite overhead, new rows, parsed input or total memory.
Recovery can occur before this limit is checked, and non-growth apply can
already have created a private journal. This is a compatibility bridge, not a
native graph editor or a performance-qualified compiler backend. Large edits
may exceed the bounded write set or available free pages. `--table-count 10`
is required for byte literals.

The same optional `--max-catalog-records` limit is available for
`native-compile-c`, `native-validate`, `native-function-inspect` and
`native-intention-graph`, and their Python APIs. It limits original records
before copying, not graph validation work, record sizes, result size or total
memory. Recovery can still modify the catalog before the limit is checked.
These commands and their Python APIs also accept `--max-catalog-bytes` /
`max_catalog_bytes`, with the same original-payload and memory limitations as
graph staging.

`native-graph-preview NATIVE BATCH.json` validates the original locked native
view, applies the batch to its in-memory SQLite copy, runs its requested
structural and optional compiler checks and migration preflight, and reports
provisional graph IDs, node counts and physical put/delete counts. By default
it does not stage or validate the final native page transaction or check free
pages. `--stage-native` additionally stages and validates the final native
write set without publishing it, subject to current free-page and write-set
capacity; the result includes a `native_staging` summary. Neither mode reserves
IDs or journal paths or proves that a later commit will succeed. It materializes
the catalog and inherits the same memory and record/change limits as graph
staging; record limits do not bound input, SQLite or diff memory. It uses the exact supplied recovery journal and may modify the catalog
while recovering that journal before previewing; it does not apply the proposed
batch to the native file. POSIX and trusted-directory requirements still apply.

`native-compare NATIVE --sqlite SOURCE` compares the validated native catalog
record-by-record with one pinned, preflighted SQLite read snapshot, without
creating an export file. It reports the matching record count and rejects
missing, extra or different records. `--table-count 10` is required for byte
literals. It holds the SQLite snapshot while building the native runtime and
while the recovered native catalog is exclusively locked; concurrent SQLite
changes after the snapshot are not included. It may modify the native catalog
by recovering the exact supplied journal before comparison. The result can
become stale after either lock is released and does not prove complete
language semantics, crash durability or production readiness. It inherits
the native validation, workspace, record-size, POSIX and trusted-directory
limits; use a fresh build name and the exact recovery journal.

For `native-apply` and `native-graph-apply`, optional repeated
`--growth-pages N` enables the bounded growth retry described above; it
requires an explicit, distinct `--recovery-journal`.
Without it, the command does not grow or retry and JOURNAL defaults to the
recovery name. Before an opted-in operation, save the output of the read-only
planner with the same names, transaction and page arguments:

```
python3 -m gubid native-graph-plan NATIVE --recovery-journal PRIOR \
  --temporary TEMP --journal JOURNAL --transaction 100 --growth-pages 2 --growth-pages 4
```

For structured `native-apply` edits, `native-edit-plan` accepts the same
arguments and returns the same attempts with a distinct plan format. Both
planners return all attempt and growth names and transaction IDs without
opening the catalog or reserving any names. For step `i` starting at 1, growth names append
`.growth-i`, retry names append `.retry-i`, and transaction IDs increase by
one for each growth or edit attempt. Save this plan outside the native
directory. A process interruption can leave any planned journal pending:
inspect the plan and directory to identify the exact pending journal before
reopening. A successful opted-in command reports its final `journal_name`,
`growth_steps` and `growth_pages`. The same trusted-directory, temporary-file,
platform, recovery and uncertain-outcome limitations as `native-apply` apply.
SQLite remains the authoritative compiler database.

`compile_native_executable` and `compile_native_library` validate and copy a
stable, exclusively locked native catalog into an in-memory SQLite staging
database, then use the existing compiler and library intention metadata
generation. They return the same source, imports, signatures and other
requested metadata as the corresponding SQLite compiler APIs.
Staging counts nodes to size its workspace, then validates the native graph
once before copying any records; the lock must remain held throughout.
Native node search and inspection similarly count nodes without a separate
validation pass, then validate before reading results. Inspection reuses that
validated locked view for its edge scan.
`native-compile-c NATIVE --profile executable|library --identity ID --journal
PRIOR --build-root DIR --build-name FRESH` outputs the generated C in a fresh
POSIX process. It does not link, resolve dependencies, or produce a binary;
generated programs and their dependencies must be trusted. The full catalog is
materialized and validated multiple times, with no total-memory or performance
guarantee. `--max-record-bytes` limits individual records, and byte literals
require `--table-count 10`. The exact pending journal name, exclusive lock,
platform and recovery limitations remain mandatory. This staging bridge does
not make the compiler a native-database implementation or authorize replacing
SQLite.

`python -m gubid native-get NATIVE BATCH.json --identity ID --journal PRIOR
--build-root BUILD_DIR --build-name FRESH_NAME` reads a batch of logical keys
from a recovered, exclusively locked view. The input (or `-` for stdin) is
`{"format":"gubid-native-lookup","version":1,"keys":[{"table":"raw_nodes","key":1}]}`
and the JSON result contains ordered `rows`, including `null` for missing
keys and duplicate rows for duplicate requests. Byte values are hex and
require `--table-count 10`. `--max-requests` and `--max-record-bytes` limit
request count and individual encoded records, not input or total output
memory. It derives the node count and validates the whole graph once before
the lookup, including for an empty batch; it is not performance-qualified.
Recovery can modify the catalog: PRIOR must be the exact pending journal name.
Use trusted paths and a fresh process. POSIX publication support is required.

`python -m gubid native-scan NATIVE TABLE --identity ID --journal PRIOR
--max-results N --build-root BUILD_DIR --build-name FRESH_NAME` scans logical
keys in ascending order, optionally restricted to `[--lower, --upper)`.
Signed edge IDs retain logical order across physical trees. The command
fails without output if more than N rows match by default; it never silently
truncates. With `--page`, N must be positive and the JSON result additionally
contains `next_lower`, the first unread key or `null` at the end. Pass that
key as the next `--lower` and preserve the other query options. Each command
reopens and locks independently: pages do not form a pinned snapshot, and
concurrent edits can change or omit results between pages. The command reads
one extra row to establish a continuation key.
Byte rows require `--table-count 10` and use hexadecimal values. It validates
the graph once even for an empty range and holds the exclusive lock for the
whole scan; the result is materialized in memory. The row limit does not bound total bytes, and
`--max-record-bytes` limits only individual encoded records. Recovery,
platform, build and performance limitations are the same as `native-get`.

`inspect_native_node(call, cache, capacity, node_id)` returns the same
node-inspection JSON structure as the SQLite helper, including constant
values, entry/export/import bindings and ordered immediate edges. The caller
holds the recovered catalog's exclusive lock across all passes. Optional
`max_edges` limits incoming and outgoing results combined, while
`max_record_bytes` limits individual records; neither bounds total memory.
It validates the complete graph once and collects both edge
directions in one full edge scan; it has no reverse-edge index and is not
performance-qualified. `python -m gubid native-node-inspect
NATIVE NODE_ID --identity ID --journal PRIOR --build-root BUILD_DIR
--build-name FRESH_NAME` wraps this view in a fresh POSIX process. PRIOR must
be the exact pending journal name; recovery can modify the catalog. Use
`--table-count 10` for byte constants. These checks do not prove language
semantics, durability or readiness to replace SQLite.

`inspect_native_nodes(call, cache, capacity, node_ids)` performs a batch of
the same inspections under one exclusive lock, preserving request order and
duplicates while looking up each unique node once and collecting all requested
edges in one full scan. An empty batch returns immediately without validating
the catalog. Missing nodes fail the whole batch. `max_nodes` limits requests
including duplicates; `max_edges` limits incoming plus outgoing edges per node,
with self-edges counted twice. These are result-count limits, not byte or
whole-process memory limits. The graph is validated once per nonempty batch and
the operation remains unindexed and not performance-qualified. The
`native-nodes-inspect NATIVE ID [ID ...]` CLI accepts the same recovery, build
and layout options as `native-node-inspect`, plus `--max-nodes`, and returns a
versioned object with a `nodes` array. The exact pending journal name and
continuous lock are still essential; this is not a cross-command snapshot.
Both inspection forms accept `max_scanned_edges` (`--max-scanned-edges` in the
CLI), a nonnegative limit on edge records consumed by their shared edge scan,
including nonmatches. The first excess decoded edge rejects the whole result.

`search_native_nodes` and the `native-nodes-search` CLI return ordered raw-node
summaries filtered by optional kind, activation and literal case-sensitive
intention substring, with a positive result limit and an inclusive continuation
ID. The caller must keep the recovered file locked. Search validates the graph
and scans unindexed native node records, including nonmatches; the record-size
limit applies to each scanned record. Neither result limits nor pagination
bound total scan work or memory. The optional `max_scanned_nodes` /
`--max-scanned-nodes` counts consumed node records in the requested key range,
including nonmatches, and rejects on the first excess decoded record rather
than returning a partial page. The search must inspect the first unread match
to produce a continuation, so a small budget can reject an otherwise full page.
The limit does not bound initial graph validation, packed-buffer prefetch, the
extra record needed to detect excess, or total time or memory. Separate CLI
pages reopen and recover independently, so they are not a pinned snapshot.
Use the exact pending journal name; recovery may change the database. SQLite
remains authoritative.

`count_native_catalog_nodes(call, cache, capacity)` counts nodes in a stable
locked view and validates the graph with a correctly sized workspace. It
uses one shared-view validation and leaf-count pass to size the workspace,
then validates the graph. It no longer needs one full tree validation per
node. Structured edits also check their distinct requested node keys in one
shared-view validation, using buffers proportional to the requested keys;
selected leaf maps are still checked per target. These paths remain expensive
and do not establish language semantics, performance qualification or durability.

`get_native_catalog_row(call, cache, capacity, node_count, table, key)`
validates a stable locked nine-table view, maps the logical key, reads and
decodes one canonical record, and returns its structured row or `None`.
The caller supplies the exact node count and must hold the exclusive lock
and keep the view unchanged. An optional maximum record size bounds the
allocation. Each lookup currently validates the entire graph and is not
performance-qualified; it does not prove complete semantics or durability.

`get_native_catalog_rows(call, cache, capacity, node_count, keys)` performs
ordered logical-key lookups after validating the locked graph once. It returns
a row or `None` per `(table, key)`, preserving duplicate requests. Repeated
keys reuse their first lookup within the stable view; returned rows are
independent dictionaries. The request iterable and results are materialized;
`max_requests` bounds request count and
`max_record_bytes` bounds each record, not total memory. As with individual
lookups, callers must hold a stable exclusive lock and supply the exact node
count. Each request combines successor discovery and size measurement in one
shared-view validation; present values require a second validation to copy.
Missing keys do not enforce the size limit on a later unrelated record. It is
not a secondary graph index.

`iter_native_catalog_rows(call, cache, capacity, node_count, table, ...)`
validates a stable locked view and yields structured rows in logical key
order, with optional inclusive `lower` and exclusive `upper` bounds.
For edges it merges the three physical trees into signed-int64 order,
including `INT64_MIN` and zero; other tables use positive keys. Reversed or
equal bounds produce no rows. Positive-key scans use the bounded packed-record
batch operation and separately read values that do not fit. Signed-edge scans
batch the minimum and zero special keys, descending negative magnitudes and
ascending positive keys in logical order; they use individual lookups when
the record-size limit is below the 56-byte edge-record size to preserve
existing limit behavior. Positive-key bounded scans stop at their exclusive
upper key without enforcing the record-size limit on excluded rows. The
caller must keep the database exclusively
locked and unchanged, supply the exact node count, exhaust or close the
iterator, and discard partial output on errors. Optional record-size limits
bound allocations. The scan is not performance-qualified and does not
establish full language semantics or durability.

`native_outgoing_edges` returns a node's outgoing edges ordered by position
and signed ID, matching the SQLite helper's shape; source 0 denotes the
virtual root. `native_incoming_edges` returns incoming edges ordered by
source, position and signed ID. Both support an optional kind filter and
maximum result count, reject missing non-root nodes and require the caller's
stable exclusive lock and exact node count. They scan all edges and sort
matching results in memory after one full-graph validation shared by node
lookup and edge scanning; no adjacency index exists yet, so set a result
limit for untrusted or large graphs. They validate graph storage, not full
language semantics or durability.
`native-edges NATIVE NODE --direction outgoing|incoming` exposes these queries
in a fresh POSIX process with the same identity, exact journal, build, capacity
and layout options as `native-get`. Direction defaults to outgoing; node 0 is
only valid for outgoing root edges. Optional `--kind` filters edge kind and
`--max-edges` rejects excess matches rather than truncating them. The result
includes the direction and ordered edges; it has the same full-scan, locking,
recovery and memory limits as the Python queries.
`native_graph_edges_page` and `native-edges --page --max-edges N` instead
return at most N rows and an inclusive `next_cursor` for the first unread
match, with N between 1 and 2^63-2. Outgoing cursors contain position and signed edge ID; incoming cursors
also include the source ID first. Page selection retains up to N+1 matches
plus the current decoded record, but still validates and scans every edge. Every CLI page
reopens and relocks the catalog, so concurrent edits can change the sequence;
Python callers may retain the stable lock across pages. Cursors require the
same node, direction and filter on continuation. These bounds do not limit
validation work, record size, prefetch, execution time or total memory.
`NativeGraphReadSnapshot(call, cache, capacity, node_count, max_nodes=N,
max_edges=E)` builds in-memory adjacency indexes for repeated `edges_page`
calls on the same caller-locked, unchanged native view. It validates the
complete graph once, scans nodes and edges, then sorts outgoing and incoming
indexes; queries binary-search the cursor and filter indexed edges. The
required limits bound consumed node and edge counts, not bytes, graph
validation, workspaces, prefetch or execution time. An optional
`max_record_bytes` bounds individual scanned records. Closing the snapshot
releases its Python indexes; the caller owns the native cache and lock. Do not
modify the catalog while using the snapshot. This is not a persistent index,
durability guarantee, performance qualification or native Windows recovery.
With `include_nodes=True`, the snapshot also retains node summaries and offers
`nodes_page` with the same filters and inclusive continuation as native node
search. It returns independent row dictionaries. Its optional
`max_scanned_nodes` counts in-range summaries consumed, including nonmatches
and the first unread match; it does not bound snapshot construction,
validation, record bytes or memory. The optional `max_node_intention_bytes`
limits the sum of UTF-8 encoded intention lengths of all retained summaries,
including nonmatches. It is checked as records are decoded and requires
`include_nodes=True`; it does not limit record decoding, validation, prefetch,
Python object overhead or total memory. Node summaries are not retained by default.
`native-edges-batch` serves multiple page requests from one recovered lock and
one `NativeGraphReadSnapshot`. Required `--max-nodes` and `--max-edges` bound
the indexed record counts; required `--max-requests` and `--max-total-results`
bound request count and the sum of requested page sizes. The entire JSON input,
record bytes, validation, prefetch and total output bytes are not bounded.
Each edge request may set `max_scanned_edges`, counting adjacent records
consumed from the cursor, including kind nonmatches and the first unread match.
This per-page budget does not bound snapshot construction. Unlike the
single-page native API's physical-table scan budget, it does not count
unrelated edges.
Failures emit no partial JSON. See `Architecture.md` for the request format and
the corresponding SQLite `edges-batch` command.
`native-graph-query-batch` optionally mixes node searches and edge pages in
one native snapshot with retained node summaries, under the same required
count and request limits. `--max-node-intention-bytes` optionally limits the
UTF-8 intention bytes retained in those summaries. The SQLite `graph-query-batch` uses one pinned
SQLite read transaction. Each node request can set `max_scanned_nodes` to limit
consumed in-range summaries, including nonmatches and the first unread match.
This does not bound snapshot construction, native validation, SQLite query
work, prefetch, total memory or execution time. See `Architecture.md` for the
format and limitations.
The optional `max_scanned_edges` / `--max-scanned-edges` budget also counts
nonmatching edge records and rejects on the first excess decoded edge. This
budget and the node-inspection equivalent do not bound initial full-graph
validation, point reads, packed-buffer prefetch, the extra record needed to
detect excess, or total time or memory. Recovery may already have modified the
catalog; discard partial results on failure.

## Experimental shared-tree file growth

Source library 52 operation 1 validates the current directory-backed shared
view, expands its single bitmap to cover a contiguous zero-filled free tail,
and journals the growth together with the staged pages. Arguments are
`(write set, journal, transaction ID, new page count, scratch, indexes,
images, directory, roots, root, leaf, overflow, ownership, bitmap work,
directory path, database name, temporary name, published name)`. All buffer
handles, the write set and cache must be distinct; sizes for directory and
validation work follow library 45, and scratch is one page. If `n` pages
are staged, `b` is 1 when the bitmap is already staged and 0 otherwise, and
`d` is the number of appended pages, indexes must be `(n + 2 - b) * 8` bytes
and images `(n + 2 - b + d) * 4096` bytes. Growth must fit the current
bitmap's range capacity and the journal's limits.

The bitmap range must end at the current file end. The operation copies the
write set privately, stages the enlarged bitmap, prepares the header and
zero-filled appended images, then delegates to library 18's growth journal.
It returns the number of appended free pages. Before journal commit,
validation and staging errors leave the original write set unchanged;
work buffers can change. Once commit starts, the cache and original write
set can be invalidated even on failure, and the journal's uncertain-outcome,
locking, trusted-path and recovery rules apply. This lower-level operation
checks shared page ownership, not graph semantics; a caller must validate a
graph and hold the lock and staged view stable throughout the operation.

Linux tests cover staged records, already-staged bitmap pages, insufficient
capacity and repeated growth with reopen. Windows has only
cross-compilation; native journal publication remains unsupported. Automatic
growth on insert, multiple bitmaps, general shrinkage, complete
semantic validation and migration remain unfinished.

Source library 52 operation 2 uses the same arguments to shrink a free,
unstaged contiguous file tail. The bitmap must end at the old file end, and
the new file must retain its bitmap and at least one covered page. Every
removed page must be free, and no removed page may have a staged image.
If `n` pages are staged, `b` is 1 when the bitmap is already staged and
`d` pages are removed, indexes must be `(n + 2 - b + d) * 8` bytes and
images `(n + 2 - b) * 4096` bytes. The operation returns `d`; it journals
all removed-page preimages. Validation and staging errors leave the write
set unchanged, while journal failures retain the same uncertain-outcome and
cache invalidation rules as growth. It validates storage ownership, not graph
semantics; caller locking and stable inputs remain mandatory.

Source library 53 operations 1 and 2 add library 49's nine-table record, reference,
export-uniqueness and containment-cycle checks immediately before library 52
operations 1 and 2, respectively. Their arguments are library 52's 14 integer arguments, followed
by the distinct cycle workspace, then its four text path/name arguments.
The workspace is exactly 17 bytes per node and must also differ from the
commit scratch, indexes and images. A validation failure does not alter the
write set or publish the journal. The caller must exclusively lock the
database and keep the view and buffers unchanged throughout validation and
commit; subsequent journal failures have the same uncertain-outcome rules
as library 52. Linux tests reject a cross-tree cycle before publication and
reopen successfully grown and shrunk signed-edge catalogs. They inherit all
library 52 and 49 limitations and do not check complete language semantics.

Source library 58 operations 1 and 2 have the same arguments and restrictions
but use library 57 to validate a ten-table byte graph before growth or
shrinkage. Linux tests reject an invalid byte-node reference before publication
and reopen successfully resized graphs. It does not supply bootstrap or
high-level migration.

`grow_native_catalog(runtime, cache, journal, transaction, additional_pages,
node_count, ...)` manages a private empty write set and distinct validation
and journal buffers, and calls library 53 operation 1 by default or library 58
operation 1 with `table_count=10`. It checks the
single-bitmap size bound and returns the number of pages appended. The exact
node count, exclusively locked stable cache, private locked journal and trusted
paths remain caller responsibilities. After a successful growth the caller
must rebuild any page-count-dependent workspaces; after any failure it must
close, reopen and recover before access because the result may be uncertain.
Cleanup errors can replace the original exception. It does not choose a
growth size, retry inserts, handle multiple bitmaps, or establish durability.
Windows journal publication remains unsupported.

`shrink_native_catalog` manages the same locked resources for library 53 or
58 operation 2, allocating journal index space for every removed-page
preimage. It removes only a caller-selected contiguous free tail; it does not
relocate allocated pages or discover a safe size. It returns the number of
pages removed and has the same exact-node-count, cache, failure and recovery
requirements. `native-resize` exposes either `--add-pages N` or
`--remove-pages N` in a fresh POSIX process. It validates the original graph,
derives its node count, holds the exclusive lock through the resize and
reports the journal name in JSON. The caller must supply a fresh temporary
name, the exact prior recovery journal, a published journal name and a
transaction ID; errors may leave an uncertain transaction requiring recovery
with that exact published name. Linux tests exercise both layouts, reopen and
compare their graphs, and reject removal of allocated tail pages. Windows
publication and durability remain unqualified.

`inspect_native_capacity` and `native-capacity` validate a locked catalog and
report total pages, free pages, the contiguous free tail permitted by the
bitmap layout, bitmap headroom and node count. Neither tail size nor bitmap
headroom guarantees that a resize fits the journal or write-set limits. CLI results describe only
the locked snapshot; another writer can change the tail after the lock is
released, so `native-resize` always revalidates it. The inspection scans and
validates the graph and is not performance-qualified. Linux tests cover holes
versus free tails and real nine- and ten-table catalogs.
The optional `include_routing=True` / `native-capacity --routing` also reports
each physical table's root page, current routing-entry count, maximum entries
and remaining entry slots. These slots describe root headroom, not the number
of records or inserts available: a record may fit an existing leaf, while a
split or overflow allocation can fail for other reasons. This does not lift
the single-level routing limit or predict journal, free-page or write-set
capacity. The default omits routing details.

`native-resize --trim-free-tail` derives the current free tail and shrinks it
without releasing the database lock. Optional `--max-pages N` bounds removal
in that transaction; the bitmap tail alone does not guarantee that the
transaction fits resource or journal limits. If no tail is free, the command
performs no commit or journal creation and returns zero pages and the prior
recovery journal name. As with other resize operations, actual failures may
have uncertain outcomes and require exact-journal recovery.

## Experimental shared-tree overflow values

Source library 54 operation 1 stages a nonempty overflow value across one or
more free bitmap pages. Its arguments are `(write set, directory, roots,
table ID, key, source, source offset, length, root, leaf, overflow,
ownership, scratch, envelope, bitmap work, page work, indexes, images)`.
Page work buffers are 4096 bytes, the envelope is 32 bytes, indexes is 16
bytes and images is 8192 bytes; directory, roots and ownership follow library
45. All buffer handles, source, write set and cache must be distinct. It
returns the first overflow page ID, or zero when free pages run out.

The operation builds the chain and bitmap claims in a private write set,
stages the leaf reference, validates the complete shared ownership view and
only then updates the caller's write set. Operation 2 deletes an existing
overflow value and reclaims its pages using `(write set, directory, roots,
table ID, key, root, leaf, overflow, ownership, bitmap work)`; it
returns the reclaimed page count. Operation 3 has operation 1's arguments
and atomically replaces an existing overflow value using its reclaimed
pages and any other free pages. It returns the new first page ID, or zero
when there are too few pages. Operation 4 replaces an existing overflow value
inline and returns the reclaimed page count; it takes `(write set,
directory, roots, table ID, key, source, source offset, length, root, leaf,
overflow, ownership, scratch, bitmap work)`.
Operation 5 takes operation 2's arguments and returns 1 for an overflow
value, or 0 for an inline or absent value.

All four leave the original write set unchanged on errors and on allocation
failure, though work buffers may change. Replacement uses a private write
set so reclamation and insertion cannot become visible separately. The
caller must hold the exclusive lock and keep inputs stable.

Linux tests cover multi-page values, failed allocation and replacement,
cross-tree ownership, delete and reuse, and journaled reopen. Windows has
only cross-compilation. These operations do not split a full leaf, grow the
file, validate typed records or enforce graph semantics. Library 51 uses
them for checked insertion and replacement. Migration remains open.

## Experimental binding record codecs

Source library 39 uses the library 9 page-I/O manifest. Its provisional
24-byte export record contains `GUBIDP01`, a presence byte, a sign byte,
six zero reserved bytes, and an eight-byte little-endian magnitude. It
represents a nullable external ID over the full signed int64 range; negative
`n` uses magnitude `-(n + 1)`. A missing value requires zero sign and
magnitude. Operation 1 encodes `(present, external ID, output)`, with zero
as the input value when absent. Operations 2–4 validate, read presence, and
read the value (zero when absent).

Its 40-byte import record contains `GUBIDL01`, a source byte, an equal
bundle-presence byte, six zero reserved bytes, and three nonnegative
little-endian fields for library ID, external ID and bundle version.
Library and external IDs are positive. Source 0 requires a zero bundle
version, representing NULL; source 1 requires a positive bundle version.
Operation 5 encodes `(library ID, external ID, source, bundle version,
output)`; 6 validates; 7–10 return those fields. Both encoders require
exactly sized output and check all arguments before mutation. The associated
local node ID is a separate storage key. The codecs do not check node
references or export uniqueness, or define a stable format.

## Experimental binding stores

Source libraries 40 and 41 store library 39 export and import records in
separate bitmap-backed trees keyed by positive local node ID. They use the
same tree dependencies, operations 1–9, signatures and locking requirements
as library 29, with library 39 replacing the graph record codec. Whole-store
validation checks each binding record. These stores do not check node
references, uniqueness of non-NULL export external IDs, or cross-table
transactions; callers must not treat them as equivalent to the SQLite schema.

## Experimental binding validation

Source library 42 operation 1 validates a node store and export store and
requires every export key to reference a node and every non-NULL external ID
to be unique. Multiple NULL external IDs are allowed. Operation 2 validates
a node store and import store and requires each import key to reference a
node. Each accepts the seven store-validation arguments from library 29
followed by the seven from library 40 or 41, and returns the binding count.
Build with libraries 18, 29, 39, 40 and 41. All write sets, caches and work
buffers must be distinct; the caller must lock and stabilize both views.
Write sets remain unchanged, but work buffers may change.

The export uniqueness check repeatedly scans and validates the tree and is
not performance-qualified. Validation does not enforce constraints during
later edits or make separate stores atomic. It checks node existence, not
function kinds or library resolution. It does not replace SQLite.

## Experimental metadata record codec

Source library 36 requires the library 9 page-I/O manifest. Its provisional
40-byte singleton record contains magic `GUBIDM01`, three Boolean presence
bytes, three sign bytes, two zero reserved bytes, and three little-endian
nonnegative 64-bit magnitudes. Fields are entry function ID, language
version and library ID. Negative values use `-(n + 1)` as their magnitude;
library ID, when present, must be positive. Absent fields must have zero
sign and magnitude. Entry and language values retain SQLite's full signed
int64 range; encoding does not validate entry-function existence.

Operation 1 encodes `(entry present, entry, language present, language,
library present, library, output)`, requiring zero values for absent fields
and an exactly sized output; invalid inputs leave it unchanged. Operation 2
validates the record. Operations 3–5 read presence flags and 6–8 read the
corresponding values, returning zero for absent fields. It is not a
referential check, a stable format, or a migration mechanism.

## Experimental metadata store

Source library 37 stores library 36 records in a dedicated bitmap-backed tree.
It uses the same dependencies, signatures, work buffers and operations 1–9
as library 29, plus library 36 instead of the graph record codec. The only
permitted record key is 1; whole-store validation rejects any other key.
As with other stores, an empty tree is allowed, so callers must separately
require a metadata row for a complete database. Staging and replacement
share the node store's bounded write-set and locking restrictions.
The store does not check the entry function, coordinate graph-wide commits,
or validate exports and imports. It cannot replace SQLite.

## Experimental metadata reference validation

Source library 38 takes the seven store-validation arguments from library 29
followed by the seven from library 37. Build it with libraries 18, 29, 36
and 37. Both operations validate both stores, require exactly one metadata
row and check that a present entry ID references an existing node. Operation 1
permits an absent entry for a draft or library; operation 2 requires one for
an executable. Both return zero on success. A zero or negative entry ID is
rejected because node IDs must be positive. The check matches the SQLite
structural validator's existence check; it does not check node kind, function
semantics, exports, imports or language version.

All write sets, caches and work-buffer handles must be distinct, and callers
must lock and stabilize both views throughout. Work buffers may change but
write sets do not. This does not coordinate commits or prevent later invalid
edits; SQLite remains authoritative.

## Experimental constant record codecs

Source library 32 is imported with `gubid stdlib-source DB 32` and built
with the library 9 page-I/O and library 28 UTF-8 manifests. It defines
provisional records, not a complete constant table or stable disk format.
Integer records are exactly 24 bytes: `GUBIDI01`, a sign byte, seven zero
reserved bytes, and an eight-byte little-endian nonnegative magnitude.
Negative `n` stores `-(n + 1)`, including the minimum signed int64.
Text records contain `GUBIDT01`, an eight-byte nonnegative little-endian
byte length, and exactly that many valid UTF-8 bytes; empty text and NUL
characters are valid.
Byte records contain `GUBIDB01`, an eight-byte nonnegative little-endian
length, and exactly that many arbitrary bytes. Empty and non-UTF-8 values are
valid. Python's `encode_byte_constant_record` and `decode_byte_constant_record`
implement the same provisional representation.

Operations 1 and 2 encode and decode integers; 3 encodes text from a source
buffer slice; 4 validates text and returns its Unicode scalar count; 5
returns its byte length; 6 copies a checked byte slice, which need not lie
on scalar boundaries. Operations 7 and 8 encode and validate byte records,
and 9 copies a checked byte slice. Encoding requires an exactly sized output; text input
and output must be distinct handles, as must the record and destination for
copying. Invalid arguments are checked before mutation. These codecs do not
provide uniqueness, referential integrity, transactions or migration.

## Experimental constant stores

Source libraries 33, 34 and 55 use the same tree dependencies, operation
signatures, result conventions and caller responsibilities as library 29,
but validate library 32 integer, text and byte records respectively. Import and
build library 32 and its dependencies as well as the tree dependencies.
Each library manages a separate dedicated bitmap-backed tree keyed by
positive node ID. Operations 1–9 insert, read, check existence, delete,
replace, measure, find next, find floor and validate all stored records.
Replacement uses a private write-set copy, and large text or bytes can use overflow
pages subject to the same bounded capacity and tree restrictions as nodes.

These stores do not themselves check that a corresponding node exists, its kind,
or whether another constant store has the same ID. Their writes and graph edits cannot
be committed atomically together. Whole-store validation repeatedly scans the
tree and allocates an entire record, so it is not performance-qualified.
These stores are not a complete code database or a SQLite migration path.

## Experimental constant reference validation

Source library 35 takes the seven store-validation arguments from library 29
followed by the seven from library 33 (operation 1), 34 (operation 2), or
55 (operation 3). Build it with the manifests for libraries 18, 27, 29, 33,
34 and 55. It validates
both stores, then requires each constant's key to reference a node of kind
`INTEGER_CONSTANT`, `TEXT_CONSTANT`, or `BYTES_CONSTANT`, respectively, and
returns the constant count. Missing values on constant nodes are permitted for drafts. This is
stricter than the SQLite structural validator, which checks existence but
not the node kind. All write sets, caches and work-buffer handles must be
distinct; the caller must lock and stabilize both views throughout the call.
Work buffers may change; write sets do not.

The check allocates a complete node record per constant and repeatedly scans
and validates trees. It does not validate edges, require every constant node
to have a value, coordinate commits, prevent later invalid edits, or enable
migration. It is not performance-qualified.

## Experimental graph record codecs

Source library 27 provides byte-buffer codecs for raw nodes and edges. Import
with `gubid stdlib-source DB 27` and build with the page-library manifest.
Also provide the source library 28 UTF-8 manifest.
This provisional representation is not the final database schema.

Node records use magic `GUBIDN01`, a signed kind, a Boolean activation flag,
an intention byte length and the intention bytes. The node ID is supplied
separately as the storage key. Edge records use magic `GUBIDE01` and store
signed edge ID and position, nonnegative source ID, positive target ID and
kind 1 or 2; source 0 requires kind 1. Signed values use a sign byte and an
eight-byte nonnegative magnitude: negative `n` stores `-(n + 1)`, supporting
the entire signed 64-bit range. Numeric fields are little-endian, reserved
bytes must be zero and lengths must match exactly. Intention bytes are not
validated as UTF-8 by the byte-oriented operations; the text-specific
operations below validate it explicitly.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | encode node | kind, activated, source, offset, length, record | 0 |
| 2 | validate node | record | intention byte length |
| 3–4 | node kind / activation | record | field value |
| 5 | copy intention | record, source offset, destination, destination offset, length | bytes copied |
| 6 | encode edge | ID, source, target, kind, position, record | 0 |
| 7 | validate edge | record | 0 |
| 8–12 | edge ID / source / target / kind / position | record | field value |
| 13 | validate node text | record | intention Unicode scalar count |
| 14 | encode text node | kind, activated, source, offset, length, record | 0; validates UTF-8 first |

Encoding validates fields, ranges, buffer sizes and isolation before writing;
invalid input leaves the output unchanged. Record validation rejects malformed
magic, flags, reserved bytes and numeric fields. The codecs neither check node
existence nor maintain adjacency indexes and have no independent checksum.
They can be stored as values by a numeric-key map, but that is not a graph
transaction or a validated SQLite migration.

## Experimental node store

Source library 29 uses libraries 13, 14, 18, 23, 24 and 27. Import their source
databases and provide the corresponding dependency manifests when building it.
It treats one dedicated bitmap-backed tagged tree as a node-ID-to-record map.
IDs must be positive; inserted and returned records must have valid UTF-8
intentions. The caller supplies distinct work buffers, maintains the exclusive
lock, owns the write set and commits through library 24 operation 34.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | insert | write set, ID, record, root, leaf, overflow, ownership, left, right, scratch, bitmap ID, bitmap work, target work, indexes, images | 1 staged; 0 insufficient free pages |
| 2 | read | write set, ID, root, leaf, overflow, ownership, exact-size output, bitmap ID, bitmap work | record byte length, or 0 if absent |
| 3 | exists | write set, ID, root, leaf, overflow, ownership, bitmap ID, bitmap work | 1 or 0 |
| 4 | delete | write set, ID, root, leaf, right leaf, overflow, ownership, scratch, bitmap ID, bitmap work | 1 removed or 0 absent |
| 5 | replace | same as insert | 1 staged; 0 insufficient free pages |
| 6 | size | same as exists | record byte length, or 0 if absent |
| 7–8 | next / floor | write set, nonnegative bound, root, leaf, overflow, ownership, bitmap ID, bitmap work | node ID or 0 if none |
| 9 | validate records | write set, root, leaf, overflow, ownership, bitmap ID, bitmap work | validated node count |

Insertion rejects duplicate IDs and invalid node records before staging. It
chooses inline storage for records up to 4008 bytes and overflow storage for
larger records, splitting when supported by the underlying tree. Deletion
reclaims overflow pages or merges a fitting inline neighbor. Insufficient
space and errors leave the write set unchanged; work buffers may change. The
read output can change before a malformed stored record is rejected. Node
replacement requires an existing node and uses a private write-set copy to
delete and insert atomically, allowing old overflow pages to be reused. The
intermediate deletion and insertion must fit write-set capacity, and work
buffers may change on failure. The node store does not maintain edges, referential integrity,
transaction manager or graph indexes. Ordered lookups validate tree ownership
and scan leaves; they do not validate every node record. Operation 9 scans
every record and validates node structure and UTF-8. It allocates a complete
buffer per record and repeatedly validates the tree, so it is not intended
as an efficient large-store check. Certain arrangements cannot be split into
only two leaves even when free pages exist. It is not a migration-ready graph
database, and SQLite remains authoritative.

## Experimental edge store

Source library 30 uses the same dependencies, signatures and result
conventions as library 29, but stores library 27 edge records in a dedicated
bitmap-backed tree. It requires a positive edge ID and checks that the ID
inside every inserted, replaced or read record matches its tree key. Edge
records are fixed-size and stored inline. Operations 1–8 respectively insert,
read, check existence, delete, replace, measure, find next and find floor.
All tree, buffer and transaction restrictions of library 29 apply.

This store does not check whether source or target nodes exist and does not
maintain adjacency indexes. It cannot represent zero or negative edge IDs as
tree keys even though the SQLite prototype and record codec can represent
them. Operation 9 validates every edge record and checks its ID against its
key, with the same full-record allocation and repeated tree scans as the node
store. Node and edge stores are not yet coordinated by one transaction and
cannot replace SQLite or provide safe graph-wide edits or migration.

## Experimental graph endpoint validation

Source library 31 operation 1 accepts the seven store-validation arguments
from library 29, then the seven from library 30, then a distinct 56-byte edge
record work buffer. It validates every stored record and checks that every
edge target and every nonzero source refers to a node in the supplied staged
node view. Source zero is allowed for containment edges. It returns the edge
count or raises an error and does not change either write set. All buffers,
both write sets and their caches must be distinct.

The caller must hold appropriate locks and keep both views stable throughout
validation. This check is not a shared transaction or snapshot, does not
detect containment cycles, validate metadata or constants, maintain indexes,
or enforce references during later edits. It repeatedly scans and validates
both stores and is not performance-qualified.

Operation 2 takes the same arguments plus a distinct byte workspace of
exactly 17 times the number of nodes. After endpoint validation it performs
an iterative topological elimination of containment edges, ignoring root
source zero and reference edges. It raises a binary-format error on a
containment cycle and otherwise returns the edge count. Workspace contents
are modified, including on failure; neither write set is changed. The
algorithm repeatedly scans both trees and linearly searches workspace, so it
is a correctness prototype rather than a scalable graph validator. It still
does not validate metadata, constants, semantic node kinds or transactions.

## Experimental deep B+tree

Library 81 (`scripts/generate_deep_tree.py`) is a positive-int64-keyed tree of
any depth. The database directory uses it; the two-level catalog does not.

- The root page number never changes. Routing pages are library 14 pages (at
  most 254 entries, byte 5 `I`); leaves are library 13 page maps (byte 5 `S`)
  with values of at most 1,024 bytes.
- `put` splits full pages on the way down and restarts from the root. A full
  root is copied to a new child, so the tree grows without moving the root.
  New pages are claimed from one allocation bitmap through 26:1.
- Operations: 1 `init`, 2 `get`, 3 `put`, 4 `delete`, 5 `next` (smallest key
  above a bound), 6 `verify` (full check, returns the key count). Parameter and
  return meanings are stored as intentions in the library.
- `put` stages several pages; on an error, discard the whole write set.

Limits: emptied or sparse leaves are not merged or returned to the allocator;
one bitmap covers about 32,000 pages; bitmap page numbers start at 2.

## Database directory layout

`store-create` (`gubid/store.py`, format version 2) writes `code.gubid`, a
`gubid-store.json` state file (identity, last journal name, next transaction),
and a cached SQLite snapshot named by the content hash of `code.gubid`.

| Page | Content |
|------|---------|
| 0 | Database header |
| 1 | Unused |
| 2 | Allocation bitmap for the first segment, pages 14 onwards |
| 3 to 12 | Roots of the ten record trees (one per SQLite table), keyed as in the interchange records |
| 13 | Root of the chunk tree |

A bitmap covers 32,480 pages. Each further segment begins with its own bitmap
page. A put takes its pages from one bitmap that still has at least eight free.

- A tree value is `0` followed by the record bytes, or, above 1,023 bytes, `1`,
  the length and the first chunk key. Chunks of 1,024 bytes have consecutive
  keys; chunk key 1 holds the next unused key.
- A graph batch is applied to a copy of the snapshot, checked there, and its
  changed records are committed as one library 18 transaction. When free pages
  may not suffice, the file first grows in its own transaction.
- The journal name is saved in the state file before the journal exists, so the
  next open recovers an interrupted commit.
- `store-check` verifies every tree and rebuilds the snapshot, which checks the
  records and graph storage rules.

## Design and alternatives

SQLite separates its SQL compiler/virtual machine, B-tree, pager and OS
interface ([architecture](https://www.sqlite.org/arch.html)); its documented
[file format](https://www.sqlite.org/fileformat2.html) is not our target. Its
[atomic commit](https://www.sqlite.org/atomiccommit.html) and
[WAL](https://www.sqlite.org/wal.html) descriptions are useful references for
failure and concurrency requirements, not proof that our proposed design has
their properties.

```mermaid
flowchart TD
  SQL[Optional future SQL interface] -.-> Engine[Structured execution]
  API[Numeric-ID and graph API] --> Engine
  Engine --> Records[Typed records and indexes]
  Records --> Tree[Ordered index and cursors]
  Tree --> Pager[Pages, cache, transactions and recovery]
  Pager --> OS[Native file, sync and lock primitives]
  Import[SQLite import and export] --> Engine
```

The graph API and any future SQL interface must share the same transaction
manager and constraints; neither may bypass the pager. For graph operations, benchmark primary lookup
by node ID and adjacency indexes by `(source, kind, position, edge_id)` and
`(target, kind, source, edge_id)`, plus ordered scans, edge updates and
attribute/constant-table access. Treat graph indexes as ordinary transactional
indexes, not separate authoritative copies. Stable numeric IDs are data;
human-readable SQL/diagnostic labels are not program identities.

| Storage option | Advantages | Costs and decision |
| --- | --- | --- |
| Fixed-size pages and B+ trees | Ordered scans, compact random reads, familiar embedded design | Splits, free-space reuse and crash recovery are complex. **Leading prototype**, not final until benchmarked and crash-tested. |
| Log-structured / LSM | Fast sequential ingest and writes | Compaction, read amplification and space spikes complicate small embedded installations and consistent graph scans. Benchmark if writes dominate. |
| Whole-file snapshots | Simple initial inspection and atomic file replacement | O(database size) rewrites, memory and concurrency costs; useful only for tiny prototypes, not the intended engine. |

The page-I/O prototype has a versioned header, checked byte order, page count
and a non-cryptographic checksum, but does not yet have page identity/type,
a root directory, or free-space metadata. Determine page size, large-value
overflow, checksum algorithm, collation, key encoding and format upgrades by
prototype measurements and compatibility tests before stabilizing the format.
The provided LEB128/ZigZag utilities are general-purpose; they do not choose
the eventual database format.

## Experimental allocation bitmap pages

Source library 25 uses library 9 and bundle 7 positioned buffers. Import with
`gubid stdlib-source DB 25` and build with the page-library manifest. Each
4096-byte page has magic `GUBIDA01`, little-endian first managed page at byte
8, range length at byte 16, free count at byte 24, 4060 bitmap bytes at byte
32 and the library 9 checksum in the last four bytes. Bits are low-to-high:
one means allocated, zero means free. A page covers 1 to 32480 consecutive
page IDs beginning at 2 or above; padding bits are always allocated. The
entire bitmap and free count are validated on each operation. Validation
processes uniform bytes together and counts mixed-byte bits with bitwise
operations, including the boundary between managed pages and padding. It uses
checked-count shifts to select bits; the format is unchanged. Library 25 now
requires language registry 12.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | initialize | bitmap, first page, range length | 0; all pages allocated |
| 2 | validate | bitmap | free count |
| 3 | claim | bitmap, page ID | 0; fails if already allocated |
| 4 | release | bitmap, page ID | 0; fails if already free |
| 5 | is free | bitmap, page ID | 1 if free, otherwise 0 |
| 6 | allocate | bitmap | lowest free ID, or 0 if full |
| 7 | capacity | none | 32480 |
| 8 | resize range | bitmap, new range length | 0; removed pages must be free |
| 9 | grow free | bitmap, new range length | 0; added pages marked free |

This is a **page codec, not a transactional allocator**. It does not know
whether a page is live, belongs to another bitmap, is within the actual file,
or contains allocator metadata. The caller must enforce unique ownership,
protect reserved/metadata pages, keep ranges disjoint, hold the appropriate
lock, and journal bitmap changes atomically with every allocation, release and
reference update. Initialization and newly added range entries are allocated
deliberately; releasing one or growing with free entries without proving the
corresponding pages are unused can corrupt data. Operation 9 validates once
and updates the new range in a single pass rather than validating once per page.
It clears whole bytes in bulk and handles boundary bits individually.
Shrinking checks the entire removed range before changing bits, rejects any
allocated removed page, and restores padding using whole-byte writes where possible.
Errors during validation leave the page unchanged. Library 24 accepts one
bitmap and validates caller-planned file resizes. The implementation scans the
full bitmap for validation and linearly searches for a free bit, skipping fully
allocated bytes; it has not been performance-qualified.

Source library 26 stages bitmap edits using library 18. Operation 1 takes a
write set, bitmap page ID, new-page image, bitmap work page, target work page,
16-byte index buffer and 8192-byte image buffer. It claims the lowest free
page and atomically stages the bitmap and supplied image as a sorted batch,
returning the page ID or zero if full. The chosen page must not already be
staged. Operation 2 takes a write set, bitmap page ID, page ID to release and
bitmap work page; it stages the bitmap and returns 1 for a new staged image
or 0 for a replacement. Both require distinct buffers, an in-file bitmap and
managed range, and reject a free bitmap page or releasing the bitmap itself.
Failures leave the write set unchanged, though work buffers may change.

The caller still proves that free pages are unreferenced and that all metadata
and bitmap ranges are protected. Release does not remove any references or
staged page images. The caller must stage those changes and commit the entire
write set together; directly committing an inconsistent batch can corrupt
data. Library 26 does not establish a general allocator, concurrency control,
multi-bitmap ownership validation, or compatibility with library 24's
ordinary allocation and resize operations. Library 24 has separate
validation, commit, inline-edit and read operations for a fixed-size tree
with one bitmap.

## Experimental bitmap range descriptors

Source library 60 is a GUBID-authored **tree-value codec**, not a
fixed-capacity directory. Import with `gubid stdlib-source DB 60` and build
with matching library 9 and 25 manifests. The provisional 32-byte value has
magic `GUBIDBR1`, followed at offsets 8, 16 and 24 by little-endian checked
nonnegative 64-bit first managed physical page, managed page count and bitmap
physical page ID. The first page and bitmap ID are at least 2 and less than
library 9's `MAX_PAGES`; count is 1 through library 25's capacity and at
most `MAX_PAGES - first`. The range is half-open. The descriptor has no
checksum; surrounding storage must provide any required corruption detection.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | encode | output buffer, first, count, bitmap ID | 0 |
| 2 | validate | descriptor | 0 |
| 3–5 | get first, count, bitmap ID | descriptor | requested field |
| 6 | contains | descriptor, page ID | 1 if in range, else 0 |
| 7 | compatible | two descriptors | 1 if ranges do not overlap and bitmap IDs differ, else 0 |
| 8 | matches bitmap | descriptor, loaded bitmap buffer | 1 if validated bitmap's first and count match, else 0 |

Encoding checks the exact output size and all inputs before writing; invalid
arguments raise bounds errors without modifying the buffer. Descriptor reads
require exactly 32 bytes and reject malformed fields or magic as binary-format
errors. Membership requires a physical page ID in the same allowed ID range.
Bitmap matching validates the entire supplied page with library 25 first;
that library's buffer-size errors and malformed-page errors propagate. The
caller must establish that the buffer was actually read from the descriptor's
bitmap page ID: its image does not encode that physical identity. Callers must
keep buffers live and unchanged throughout each operation. Compatibility
accepts the same descriptor twice (and returns 0); a descriptor cannot also be
the bitmap buffer because the required buffer sizes differ.

Pairwise compatibility is **not global ownership validation**: it does not
protect metadata, prove that bitmap pages are allocated or reserved, or
check a complete set of descriptors. No operation checks actual file bounds,
opens a file, manages transactions or allocation, or implements a
multi-bitmap catalog. Existing storage continues to use its restricted
single-bitmap layout.

## Experimental in-memory bitmap descriptor sequences

Source library 61 validates and searches a caller-owned **in-memory byte
buffer**, not a new on-disk directory. Import with `gubid stdlib-source DB 61`
and build with matching library 7, 9, 25 and 60 manifests. The source is
exactly zero or more consecutive 32-byte library 60 descriptors. There is
no fixed entry limit beyond representable buffer lengths and available memory.
An empty sequence is valid.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | validate/count | source, descriptor scratch, ID vector | descriptor count |
| 2 | lookup | source, descriptor scratch, ID vector, physical page ID | 0-based index, or -1 if absent |

Both operations validate every descriptor with library 60, require strictly
increasing starts and nonoverlapping half-open ranges (touching is allowed),
and reject duplicate bitmap page IDs anywhere in the sequence. Lookup
validates the whole sequence before searching; its page ID must be at least 2
and less than `MAX_PAGES`. Invalid handles, workspace sizes, source/scratch
aliasing and page IDs raise bounds errors; a truncated sequence or malformed,
unordered, overlapping or duplicate record raises a binary-format error.

The descriptor scratch is a live library 6 byte buffer of **exactly 32 bytes**,
distinct from the source byte buffer. The caller-owned library 7 int64 vector
must have **exactly one element per descriptor**, including zero for an empty
sequence. Byte-buffer and numeric-vector handles use separate registries, so
equal numeric handle values across those registries do not imply aliasing.
The source is never written. Scratch is overwritten with descriptor copies;
the vector is overwritten with bitmap IDs and sorted in place. Either
workspace may be partially modified on failure, including when a lookup's page
argument is invalid after validation. Callers must keep all buffers live and
unchanged by other code throughout each call.

Validation uses library 7's in-place heapsort and adjacent duplicate scan:
O(n log n) comparisons and O(n) caller-supplied vector elements plus 32 bytes
of scratch. Lookup adds O(log n) descriptor probes after that full validation.
Underlying checked handle operations have their own costs; this is not
performance-qualified. It does not check bitmap page contents, file bounds,
global page or metadata ownership, concurrent writes, allocation or
transactions, and does not provide a persistent multi-bitmap catalog.

## Experimental cached and staged bitmap range verification

Source library 62 verifies a caller-locked file through library 11's active
cache and an in-memory library 61 sequence. Import with `gubid stdlib-source
DB 62` and build with matching libraries 7, 9, 11, 18, 25, 60 and 61 and
their dependencies. Both operations return the descriptor count on success:

| ID | Int64 parameters | Page view |
| --- | --- | --- |
| 1 | cache, sequence, descriptor scratch, ID vector, page scratch | cached file |
| 2 | write set, sequence, descriptor scratch, ID vector, page scratch | staged-or-original existing pages |

It calls library 61 validation once, including global bitmap-ID uniqueness,
then requires consecutive ranges covering exactly `[2, cache page_count)`.
Each bitmap ID must be in that file. Library 11 loads each bitmap and library
60 checks its complete library 25 validation and range metadata. For every
bitmap page ID, a binary search of the already validated sequence finds the
range responsible for that ID; its bitmap must mark the page allocated. This
also checks non-self-hosted bitmap pages. Operation 2 obtains the borrowed
cache using library 18 operation 9 and uses its checked operation 4 for both
the range-metadata and ownership passes, so an owner's staged bitmap controls
its allocation checks. Library 18 checks that the write set is active and
still bound to its original cache generation. Both operations use that cache's
unchanged physical page count. An empty sequence succeeds only for a
two-page file. Invalid handles, workspace sizes and byte-buffer aliases
raise bounds errors; malformed sequences, missing or excess coverage,
out-of-file bitmap IDs, inconsistent or corrupt bitmaps and free bitmap pages
raise binary-format errors. Cache and I/O errors propagate.

The sequence is a library 6 byte buffer of exactly `32*n` bytes; descriptor
scratch is exactly 32 bytes, page scratch exactly 4096 bytes, and the library 7
int64 vector has exactly `n` elements. The cache, sequence and both byte
scratch handles must all be distinct. For operation 2 the write set must also
be distinct from each of these byte buffers. Numeric vector handles use a separate
registry and can have the same numeric value as a byte handle. The sequence
and file are never written; operation 2 does not modify the write set. Both scratch buffers, the vector and the cache
contents/replacement state may change even on error. Keep all handles live,
the sequence and write set stable, and the file exclusively locked and unchanged throughout;
use a correctly refreshed cache for that same locked file. Do not concurrently
read, invalidate, refresh or otherwise change the cache. Operation 1 does not
pin or compare its generation; operation 2 relies on library 18's binding
checks. Both rely on the cache's previously validated file length rather than
rechecking it. The cache cannot detect unobserved
external writes.

For `n` descriptors, `s` cache slots and bitmap page size `B`, verification
uses O(n log n + n(s + B)) comparisons/scanning and O(n) caller vector
elements plus fixed scratch. On success it requests 2n cache reads; each scans
the slots and copies a page, and misses read the file. Operation 2 requests
2n checked write-set reads instead: each validates and scans its `t` staged
entries, and unstaged pages use the cache. Its bound is
O(n log n + n(t + s + B)). Bitmap validation
rechecks complete page contents, including on the ownership pass. Handle
lookup and I/O costs are additional; it is not performance-qualified.
This does not validate ownership of ordinary allocated data pages, persistent
directories, page-reference graphs, transactional allocation, writes or
journal atomicity, and does not change existing catalog behavior. Operation 2
is a fixed-size validation primitive, not a commit or allocator: pending
growth/shrink and appended images are outside its view and scope.

## Experimental multi-bitmap staging

`build_rooted_catalog_libraries(output_root, name, cc=..., ar=...)` in
`gubid.native_build` builds and deploys a matched shared-library dependency
closure for the rooted multi-bitmap helpers, including recovery and standard
runtimes. It returns library IDs mapped to deployed paths for
`NativeCatalogRuntime`. A fresh build name is required and existing builds
are not overwritten; failed builds may leave partial artifacts. Inputs and
build directories must be trusted. Linux fresh-process loading and Windows
cross-compilation have been tested; native Windows execution remains pending.

Source library 64 stages fixed-size allocation edits using an active library 18
write set and the complete library 61 range sequence. Import with `gubid
stdlib-source DB 64` and build explicitly with the transitive manifests for
libraries 9, 18, 25, 26, 60, 61 and 62. It returns int64 values:

| ID | Parameters | Result |
| --- | --- | --- |
| 1 | write set, sequence, descriptor scratch, vector, verify scratch, page ID, input image, bitmap scratch, target scratch, index batch, image batch | claimed page ID |
| 2 | write set, sequence, descriptor scratch, vector, verify scratch, input image, bitmap scratch, target scratch, index batch, image batch | lowest claimed free page ID, or zero when full |
| 3 | write set, sequence, descriptor scratch, vector, verify scratch, page ID, bitmap scratch, target scratch, index batch, image batch | number of newly staged pages (0 or 1) |
| 4 | private write set, sequence, descriptor scratch, vector, verify scratch, input image, bitmap scratch, target scratch, index batch, image batch, packed page-ID output, staged-page limit | count selected, possibly short if no free pages remain |
| 5 | private write set, sequence, descriptor scratch, vector, verify scratch, input image, bitmap scratch, target scratch, index batch, image batch, packed page-ID input | number of claimed pages |
| 6 | private write set, sequence, descriptor scratch, vector, verify scratch, bitmap scratch, target scratch, index batch, image batch, packed page-ID input | number of retired pages |
| 7 | private write set, sequence, descriptor scratch, vector, verify scratch, bitmap scratch, target scratch, index batch, image batch, page-ID vector | number of retired pages |
| 8 | private write set, sequence, packed page-ID output, staged-page limit | count selected, possibly short if no free pages remain |
| 9 | write set, sequence, packed page-ID output, staged-page limit | count planned, possibly short if no free pages remain |

Descriptor scratch is 32 bytes; all page and image buffers are exactly 4096
bytes. Claim operations require a 16-byte index batch and an 8192-byte image
batch; release requires 8 and 4096 bytes respectively. Every byte-buffer
handle, including the borrowed cache and write set, must be distinct; vector
handles use a separate registry. Keep handles, sequence and write set stable,
and use a correctly refreshed cache for the same exclusively locked, unchanged
file. No concurrent cache or workspace changes are permitted.

Every call first verifies complete staged-or-original bitmap coverage and
bitmap-page allocation through library 62. Explicit claims and releases also
reject every bitmap page, including cross-range owners, and require the target
to have no staged image. Find-claim fails rather than skipping the lowest free
page if it has a staged image. A claim atomically stages its bitmap and page
image together; a release stages only the bitmap. On error, the file, sequence,
input image and write set are unchanged for operations 1–3; scratch buffers, vector
and cache state may change. Operation 4 incrementally claims lowest free pages
and writes 8-byte little-endian IDs into the output. Its output length specifies
the requested count. On a short result or any error, discard its private write
set and output, which may have changed; the file and input remain unchanged.
Operation 5 similarly claims each packed 8-byte little-endian page ID in a
private write set; discard that write set on failure. It does not prove that
the requested pages are unreferenced or unreserved.
Operation 6 removes each specified staged page image and releases its page
on a private write set. The caller must retire all references first; discard
the private set after failure. Operation 7 has the same retirement semantics
for an input numeric vector distinct from the bitmap workspace vector.
`release_rooted_bitmap_tree` uses operation 7 after inventorying the tree.
Operation 8 supplies operation 4's temporary vector, zero-filled page and
scratch buffers with scoped cleanup. Its private write set and output must be
discarded after failure or short selection; it does not establish ownership.
Operation 9 allocates and cleans up its own write-set copy before calling
operation 8. Its source write set remains unchanged, but output must be
discarded after failure or short selection. Planned pages are not reserved.

The caller must prove claimed pages are genuinely free and unreserved, and
released pages have no live or staged references and are not reserved; this
library protects bitmap pages but does not validate other page ownership.
Callers must coordinate reference changes and commit the complete consistent
write set. It supports neither file growth/shrink, persistent range directories,
general transaction validation nor commit and does not change existing catalog
behavior. Each call revalidates the range sequence and bitmaps; find-claim may
scan all ranges. It is not performance-qualified.

## Experimental bitmap ownership inventory checking

Source library 66 compares every managed allocation bit against a caller's
complete ordinary-page ownership inventory and the bitmap-page IDs. Import
with `gubid stdlib-source DB 66` and build explicitly with the transitive
manifests for libraries 7, 11, 18, 60 and 62. Both operations take
`(view, sequence, descriptor scratch, bitmap-ID vector, page scratch,
inventory vector, ownership vector)` and return the inventory count.
Operation 1 uses a locked cache; operation 2 uses an active write set's
staged-or-original existing pages.

The inventory is an unordered int64 vector of all owned ordinary physical page
IDs. Descriptor scratch is 32 bytes, page scratch is 4096 bytes, the bitmap-ID
vector has one element per range, and the ownership vector has exactly the
inventory length plus the range count. All byte handles, including the hidden
cache in operation 2, must be distinct; the three numeric vector handles must
be distinct from each other but may numerically equal byte handles. The caller
must keep all handles, the sequence, inventory and write set stable and use a
correctly refreshed cache for the same exclusively locked, unchanged file.

The verifier first checks library 62's complete coverage, bitmap contents and
cross-range bitmap-page allocation. It copies bitmap IDs and inventory IDs to
the ownership vector, sorts them, rejects duplicates and out-of-file IDs, and
compares each managed bit to the sorted owners. Missing owners, owners of free
pages and inventory entries that duplicate bitmap pages are rejected. The
sequence, inventory, file and write set remain unchanged on failure; scratch
buffers, vectors and cache state may change. It scans `p` managed pages and
sorts `n+r` owners in O(p + (n+r) log(n+r)) work and O(n+r) caller vector
space, beyond the verifier's and cache/write-set lookup costs. It is not
performance-qualified.

The caller must independently obtain a complete, correctly classified
inventory from validated graph traversal. Equality with this inventory alone
does not prove references, reachability, semantic correctness or journal
atomicity. Resizing, persistent range routing and transaction commit are
outside scope; this does not change existing catalog behavior.

## Experimental staged tree ownership inventory

Source library 67 traverses specified restricted shared tagged-value trees
and inventories their staged-or-original root, leaf and overflow pages.
Import with `gubid stdlib-source DB 67` and build explicitly with the
transitive manifests for libraries 7, 9, 11, 13, 14, 18 and 23:

| ID | Parameters | Result |
| --- | --- | --- |
| 1 | write set, roots, root scratch, leaf scratch, overflow scratch, markers | number of owned ordinary pages |
| 2 | same parameters, output vector | count; fills the vector with ascending owned page IDs |

Roots is a nonempty array of strictly increasing little-endian 64-bit physical
page IDs. Each page scratch is exactly 4096 bytes; markers has one byte per
physical page. All byte handles, including the borrowed cache and write set,
must be distinct. The vector uses a separate numeric-handle registry and must
have exactly the count returned by operation 1. Operation 2 repeats the
traversal and validation before writing; discard its output after any error.
Keep all handles, the root list and write set stable under the same exclusive
file lock and correctly refreshed cache across count, fill and subsequent
bitmap checks. The file, write set and roots are unchanged on failure; scratch
and cache may change.

The traversal reserves physical pages 0 and 1, claims all supplied roots before
their leaves, then checks routing and key bounds, slotted maps, tagged value
envelopes and overflow chains. Duplicate page claims are rejected across
roots, leaves and overflow chains. Bitmap pages are not preclaimed: use
library 66 on the resulting inventory to check bitmap-page conflicts and all
allocation bits. Include any other owned ordinary pages separately.

This only inventories the supplied roots; the caller must establish that no
other roots or reserved pages were omitted and validate graph references and
semantics separately. It does not implement resizing, journal validation,
transaction commit or an integrated native catalog. Its marker space is one
byte per physical page and each count or fill repeats the traversal; it is not
performance-qualified.

## Proposed discoverable adjacency metadata

The current `GUBIDD02` directory reserves byte 24 as zero; do not reinterpret
it. A future incompatible `GUBIDD03` directory can use that field as the page
ID of an optional adjacency manifest, with zero meaning no indexes. Old
`GUBIDD02` readers reject the new magic rather than silently ignoring indexes.
An upgrade must preserve the table roots and bitmap head and atomically stage
the new directory, manifest, both indexes and allocation changes in one
journal transaction. No existing creation, migration, editing or read path
for catalog records supports this proposed version yet.

Experimental GUBID source library 76 provides the separate `GUBIDD03`
directory page codec. Its operations mirror library 70 and add reading and
setting or clearing the optional manifest page ID. It rejects conflicts with
the bitmap-directory head or table roots, and libraries 70 and 76 reject
each other's magic. These are page-buffer operations only: a successful
pointer update neither allocates nor validates the pointed-to page and must
not be used as an independently committed catalog update.
Operation 12 validates a `GUBIDD02` page and copies it into a distinct
`GUBIDD03` destination with no manifest, then reseals the checksum. It checks
both buffers and aliasing before copying; unexpected failures after copying
begins can partially change the destination. This converts only an in-memory
page, not an on-disk catalog or its transaction protocol.

The standalone Python `gubid.adjacency_manifest` codec defines a candidate
4096-byte `GUBIDM01` manifest: outgoing and incoming root IDs at offsets 8
and 16, little-endian; zero bytes from offset 24 through 4091; and the same
little-endian Adler-32 page checksum used by library 9. Both IDs are distinct
and within the page-I/O range. This is a corruption check, not authentication.
Experimental GUBID source library 75 initializes and validates the same format
and reads each root. Both codecs leave ownership, page existence and index
contents to the caller; neither is connected to a catalog. There is
deliberately no half-index state. Library 75 validates inputs before
initialization, but an unexpected write failure after mutation begins can
partially change the destination.

`inspect_rooted_bitmap_index_metadata` is a separate read-only staged-view
inspection for `GUBIDD02` and `GUBIDD03`. It validates the appropriate root
directory, follows an optional checked manifest and both direction-correct
adjacency trees, and checks all discovered pages against bitmap ownership
and caller-supplied reservations. The caller must hold the exclusive lock and
keep the cache and staged view unchanged. GUBID library 77 reads a version 3
directory, optional manifest and both direction-checked roots using four
distinct 4096-byte scratch buffers; it rejects aliases, excessive child counts
and selected root conflicts. Scratch contents may change on failure, but the
write set is not modified. Operation 1
alone does not validate leaf pages, complete ownership or index parity. The
rooted runtime bundle includes it. This inspection does not validate catalog
records, graph semantics or primary/index parity, and it cannot authorize a
mutation or commit. Ordinary catalog paths still reject `GUBIDD03`.

Library 77 operation 16 discovers the version-three manifest and validates both
adjacency trees before counting or collecting their reservations. Its packed
eight-byte page IDs are ordered as manifest, outgoing root and children,
incoming root and children; no manifest yields an empty result. It requires a
stable exclusive view, distinct output and scratch buffers, bounded children
and reservations, and an empty count buffer or exactly sized collection buffer.
Discard output and scratch after failure; the write set is not modified. The
inspector retains Python bounds and direction diagnostics; 77:47 coordinates
reservation collection and the complete bitmap ownership check, including
caller-supplied reservations. Collection alone does not establish ownership,
cross-tree disjointness or index parity.

Library 77 operation 17 follows a bounded bitmap-directory chain in the staged
view, checking page envelopes, file bounds and cycles. Its first pass counts
pages and descriptors; its second collects page IDs and descriptor bytes and
validates the complete descriptor sequence. It needs a stable exclusive view,
distinct byte workspaces, a byte per file page for cycle markers and a numeric
vector per collected descriptor. Output and scratch must be discarded on
failure; the write set is not modified. The discovered-index ownership
inspector uses this traversal; the general directory reader remains available
without library 77. Neither traversal establishes coverage, allocation or
ownership by itself.
Library 77 operation 34 wraps operation 17 with scoped GUBID page, cycle-marker,
descriptor and numeric-vector workspaces. It retains the two-pass, exact-output
contract and the caller's independent ownership and stable-view obligations;
`read_bitmap_directory_gubid` invokes it for both passes. Standard catalog
validation retains the Python directory reader. Update/removal and three-phase
GUBID draft staging use the GUBID-backed reader for descriptor preparation,
as does the indexed coordinator when preparing index staging. SQLite-backed
indexed staging with batched index writes also uses the GUBID-backed reader.
Python still handles external reservations and discovered-format projections.
Library 77 operation 35 validates tree and bitmap ownership using scoped native
buffers and vectors. It accepts a complete descriptor sequence and packed
reservations; the caller must establish their completeness, keep the view
stable and validate graph semantics. Experimental GUBID draft validation and
graph drafts invoke it through 77:36.
Library 77 operation 36 composes the bounded directory passes and scoped
ownership validation, adding directory pages to caller-supplied external
reservations. The caller supplies complete roots and reservations and
validates graph semantics. Experimental GUBID draft validation and graph
drafts use it; Python supplies the external reservations.
Library 77 operation 37 wraps version-three index reservation discovery in
scoped page and key buffers. Count mode requires an empty output; collection
requires an exactly sized output after counting under a stable exclusive view.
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
revalidating ownership on each pass. The inspector instead uses 77:49 to
collect directory page IDs from the unchanged result of a successful 77:47
inspection on the same stable exclusive view. Operation 49 does not validate
ownership independently; its output must be discarded on failure.
Library 68:254 finds the greatest positive physical key at or below a bound in
a previously validated staged tree, returning zero when absent. It reads
backwards through routed leaves with scoped buffers; the caller must keep the
exclusive view stable and validate tree routing and ownership separately. It
does not interpret signed edge IDs or allocate graph identities.
Library 68:255 plans automatic node IDs above both the current maximum and the
reserved node range, skipping every supplied explicit ID. It rejects duplicate
or nonpositive requests, enforces a combined count limit and detects int64
exhaustion. The caller must supply all explicit IDs, validate the node tree,
requested IDs and ownership, and hold the exclusive view stable through
staging. Plans are not reservations; discard output on failure. Edge IDs,
aliases, graph staging and publication remain separate.
Library 68:259 has the same planning and failure contract but requires strictly
increasing positive explicit IDs and scans them linearly. The version-two
`plan_rooted_bitmap_node_ids_gubid` uses 68:264 after GUBID ownership and
catalog validation. Operation 264 sorts unordered requests in scoped GUBID
workspaces and calls 259 without changing the input. It does not check whether explicitly
requested IDs already exist.
`stage_rooted_bitmap_auto_node_batch_gubid_draft` plans missing node IDs,
maps names to tokens in Python, resolves them with 78:3 and stages the resulting
unindexed creation batch through the existing private GUBID draft path. Edge IDs must be explicit;
this is not a general graph batch or publication interface. The exclusive
view must remain stable, and the original write set must be discarded after
an unexpected final-copy failure.
Library 68:256 finds the least positive key in a previously validated staged
tree, or zero when empty. Library 68:257 plans signed edge IDs from the three
validated edge partitions: above the greatest signed existing ID, or from one
if empty. It skips every distinct supplied explicit ID and rejects malformed
inputs and int64 exhaustion. Packed IDs use a 16-byte pair of unsigned sign
(zero or one) and complemented magnitude (negative values encode `-id-1`).
Unlike SQLite, exhaustion does not try random row IDs. The caller validates
tree routing, ownership and requested IDs, supplies all explicit IDs, keeps
the view stable through staging and discards outputs on failure. The plan is
not a reservation and does not stage or publish.
Library 68:258 composes the node and signed-edge planners with a combined
limit on all explicit and automatic IDs and distinct input/output workspaces.
It inherits both planners' validated-tree and stable-view requirements; either
output may be changed on failure and both must be discarded. Library 68:260
instead uses 68:259 and requires strictly increasing explicit node IDs.
Library 68:261 requires strictly increasing numerical signed edge IDs and
scans them linearly; 68:262 combines both sorted planners. Library 68:263
copies unordered explicit IDs into scoped numeric vectors, sorts them and
uses 262 with private encoded streams. Inputs remain unchanged; both outputs
must be discarded on failure.
`plan_rooted_bitmap_graph_ids_gubid` uses 263 after version-two GUBID draft
validation. It does not check whether explicit IDs
already exist or reserve the planned IDs.
`plan_rooted_bitmap_edge_ids_gubid` validates a version-two draft without
SQLite, packs explicit signed IDs and uses 68:265. Operation 265 sorts
unordered requests in scoped GUBID workspaces and calls 261 without changing
the input. It does not check whether explicitly requested IDs already exist.
Library 68:267 removes explicit graph records on a disposable draft, optionally
reclaims removed overflow and plans identities against the validated
post-removal view using 68:263. Removals and all identity requests share one
operation limit. The caller supplies complete explicit IDs and reservations,
validates ownership and mapping, keeps the exclusive view stable and discards
the draft and all outputs on failure. Plans do not reserve IDs; index
maintenance, creation and publication remain separate.
`stage_rooted_bitmap_remove_auto_identity_gubid_draft` composes 68:267,
alias resolution and explicit creation staging on private write sets.
Automatic identities are selected after removals, so removed IDs can be
reused. Optional creation splitting, creation overflow allocation and removed
overflow reclamation are bounded. Optional logical or physical binding inserts
follow creation, share the operation limit, and can refer to newly created node
aliases. Creation edges can have unique aliases, returned in `edge_aliases`
when supplied; their namespace is separate from node aliases. Optional
post-creation updates precede binding inserts, share the operation limit, and
can refer to created node and edge aliases. Optional bounded node-update
splitting, constant-update splitting and update overflow allocation and
reclamation are independent except that constant splitting requires node
splitting. The unindexed wrapper delegates creation and updates together to
79:63, 79:62 or 79:61, with zero split budgets when disabled.
Every graph phase must be valid; this wrapper does not publish.
The indexed and discoverable-index variants retain complete index and
external page reservations during the same private graph phases. They collect
initial primary-edge pairs and plan post-removal identities with 80:34, collect
final pairs and apply index differences with 80:35, and validate final
graph/index parity before copying the private draft.
Indexes are transiently stale only inside disposable drafts. This composition
does not publish and requires the same stable exclusive view and failure
discard rules. Operation 80:34 itself combines initial pair capture with
68:267; it leaves creation and index maintenance to later phases. Operation
80:35 combines final pair capture and index differences. Both require all
outputs and the private draft to be discarded on failure.
For indexed creation, 80:36 combines creation, final edge collection and
index maintenance using pre-removal pairs; 80:37 collects directory workspaces
for that path when there are no post-creation updates. The removal stream must
be empty because removals and identity planning have already completed. When
splitting is disabled the split budget is zero. Operations 80:38–39 combine
creation, bounded unsplit updates and index maintenance using pre-removal
pairs; 80:40–41 support split node updates, and 80:42–43 support both node and
constant update splitting.
Their removal streams must also be empty. Optional binding inserts then use
freshly collected index-page reservations.
`stage_rooted_bitmap_auto_identity_batch_gubid_draft` combines both planners
through 68:263 with the unindexed version-two creation path. It returns edge IDs in input
order, skips all explicit edge IDs and resolves node alias tokens with 78:3.
Plans and staging require the same stable exclusive view and do not publish.
`stage_rooted_bitmap_remove_create_gubid_draft` supports a separate unindexed
remove-before-create sequence using GUBID 68:266. It packs explicit node,
edge and binding removals and explicit node and edge creations, checks one
shared operation limit and verifies ownership around a private write set.
Library 68:266 validates the intermediate removal draft and final creation
draft. Opt-in bounded creation splitting uses 79:69 instead, with logical
creation streams and scoped bitmap workspaces; removal still precedes
creation and each phase must leave a valid draft. This enables reusing an
identity after removal but is not a general ordered transaction. Operation
79:70 optionally allocates overflow for creations and reclaims removed
overflow chains with bounded page limits. These unindexed paths do not
maintain indexes or publish. Hold the exclusive view stable and discard the
original after an unexpected final-copy failure;
discard the private set and both
outputs on any native failure.
Library 80:28 combines 68:266 with pre/post edge-pair collection and
adjacency-index difference staging. Operation 80:29 supplies scoped bitmap
directory workspaces. The explicit-index and discoverable-index
remove-before-create wrappers validate ownership and index parity around
private drafts; the discoverable variant reserves its manifest while using a
version-two projection. Operations 80:30–31 additionally support bounded
graph creation splits through 79:69, and 80:32–33 support bounded creation
overflow allocation and removed-overflow reclamation through 79:70. Both
graph phases must be valid. Publication remains unsupported.
Callers supply complete external reservations, maintain a stable exclusive
view, and discard private outputs on failure or the original after a failed
final copy.
Library 77:50 validates the indexed version-two draft, complete ownership and
index parity using 77:42, then plans identities using 68:263. It takes complete
non-index reservations and explicit index roots, checks distinct caller
buffers and uses scoped workspaces. Indexed automatic-identity creation and
phase wrappers use it; discoverable variants use it on a private version-two
projection with the manifest reserved. Explicit IDs still require staging-time
existence checks, and both outputs must be discarded on failure.
Library 77:51 similarly validates an indexed draft and plans only node IDs
using 68:264. Indexed and discoverable auto-node creation wrappers use it;
edge IDs remain explicit. Discard its output on failure.
`stage_rooted_bitmap_auto_identity_phases_gubid_draft` extends unindexed
automatic-identity drafts to separately validated creation, update and removal
phases. Creation-node aliases can be used in later node references; edge
creations can also define separate aliases for later edge updates and removals.
Node and edge aliases have separate namespaces. The draft retains private-copy,
stable-view and final-copy requirements and does not publish.
Optional logical export/import binding inserts resolve creation-node aliases
and run after the graph phases; all three split modes are required. Explicit
physical binding frames remain supported without alias substitution.
These phase wrappers map names to numeric tokens in Python and use libraries
78:3 and 78:4 to resolve creation endpoints, later references and logical
binding inserts. Automatic-node and automatic-identity creation-only wrappers also use
78:3 for endpoints. Wrappers submit only aliases actually requested in each
resolution call, assigning increasing tokens and sharing one for repeated requests.
Creation endpoints, updates, removals and logical binding inserts share one
78:4 resolution when both namespaces are needed; a single namespace uses 78:3.
The automatic-identity phase wrappers reject an excessive combined count of
creations, updates, removals and binding inserts before planning or staging.
Library 78:2's distinct byte buffers hold
24-byte `(positive token, sign, complemented magnitude)` bindings, 8-byte
positive request tokens, and exactly 16 output bytes per request. Numbers
are little-endian catalog numbers; sign is zero or one and negative IDs use
magnitude `-id-1`. Binding tokens must be unique, requests may repeat, and
the nonnegative limit bounds bindings plus requests. Invalid framing, alias
buffers, malformed numbers, duplicate bindings and missing tokens fail.
Duplicate checks and lookup scan bindings linearly, so this bound does not
make the work linear; this prototype is not large-batch performance-qualified.
Discard output on failure: it may be partially written. This operation does
not validate graph semantics, allocate or reserve IDs, stage or publish.
Library 78:3 has the same framing, distinct-buffer, limit and failure-discard
contract, but requires strictly increasing binding tokens. It validates their
order in one pass and binary-searches them for each request. Request order and
repetitions are unrestricted. The draft wrappers use 78:3.
Library 78:4 composes two 78:3 calls for separate node and edge namespaces.
Its arguments are `(node bindings, node requests, node output, edge bindings,
edge requests, edge output, combined limit)`. All six buffers must be distinct;
the nonnegative limit bounds bindings plus requests across both namespaces.
It returns the total number of requests. Either or both outputs can be
partially written on failure and must be discarded. It validates no graph
semantics, reserves no IDs and does not stage or publish. Phase wrappers use
it when both namespaces have requests.
Explicit-index and discoverable-index auto-identity phase variants also stage
adjacency changes with the graph and reserve index and manifest pages as
applicable. They retain the same phase-validity and publication restrictions.
`stage_rooted_bitmap_indexed_auto_node_batch_gubid_draft` extends automatic
node creation to explicitly located adjacency indexes. It validates index
parity, includes index pages in planner reservations and stages index changes
with the graph on a private draft. Node alias tokens are resolved with 78:3; edge
IDs remain explicit. It does not publish or reserve planned IDs.
`stage_discoverable_rooted_bitmap_auto_node_batch_gubid_draft` projects a
version-three indexed draft privately, reserves the discovered manifest,
stages the same indexed creation path and validates the restored draft before
copying it back. It has the same stable-view and final-copy requirements.
The indexed and discoverable `auto_identity` draft wrappers also plan edge IDs,
using 68:263 and including index pages and the discovered manifest in planner reservations.
They retain the same publication, stable-view and final-copy limitations and
currently repeat validation across the composed planner and staging calls.
Callers must supply complete roots and external reservations, separately
validate graph semantics, and discard output on failure. Collection alone
does not validate ownership.

Library 77 operation 18 validates packed ordinary page IDs against the file
page count and transfers them to an exactly sized numeric vector. The
discovered-index inspector uses it to populate the ownership workspace.
It validates all IDs before writing, but does not detect duplicates or prove
ownership; those remain the responsibility of the complete ownership check.
Discard the destination after an unexpected write failure.

Library 77 operation 2 validates an explicitly supplied root in the stable
staged view, reads its referenced leaves directly, and checks canonical pages,
directions, nonempty leaves, separator minima, nonoverlapping ranges and the
child limit. It uses two page-sized and three direction-sized, distinct scratch
buffers and returns the total key count. The write set is not modified;
scratch buffers may change on failure. Rooted adjacency reads use this GUBID
validation, while Python still gathers page images and verifies bitmap
ownership. This operation alone does not establish ownership, cross-tree
disjointness, graph semantics or primary/index parity.

Library 77 operation 3 finds an inclusive lower-bound key in a staged
adjacency tree, including across child boundaries. It validates the complete
tree first and requires distinct query, output and scratch buffers. Exhaustion
leaves the output unchanged; an unexpected failure during the final copy may
partially change it. The caller must keep the staged view stable and separately
establish ownership and parity. This primitive is not yet used by graph edge
pagination and is not performance-qualified.

Library 77 operation 4 copies a bounded inclusive page of staged adjacency
keys plus at most one continuation key, validating the complete tree each time.
Output can be partially modified by an unexpected failure after copying starts.
One-shot explicit and discovered indexed graph reads use this operation in
bounded chunks, with Python still fetching and filtering catalog records and
enforcing the scanned-key limit. Reusable indexed read views retain their
Python-cached page path. Neither is performance-qualified.

Library 77 operation 5 stages an insertion or deletion in an existing nonempty
adjacency leaf, updating its routing separator when the minimum changes. It
checks the complete staged tree, a staged-page budget and distinct scratch
buffers, then uses library 18's private-copy batch staging for the one or two
changed pages. It rejects a full leaf or deletion of its last key: allocation,
splitting and reclamation remain separate. The caller must establish ownership
and coordinate primary edges, both indexes and journal publication. Rooted
index helpers use this GUBID path for eligible edits; allocation and reclamation
remain in Python. Scratch may change on
failure; an unexpected failure during the underlying final copy requires
discarding the write set.

Library 77 operation 6 splits a private routed adjacency leaf at a supplied
pivot, inserts a missing key into the appropriate half and updates the routing
separators using a caller-selected unused child ID. Its buffers can change on
failure and must be discarded; it does not allocate, stage, validate global
ownership or coordinate graph/index parity. Rooted insertion uses this GUBID
operation for full leaves after Python validates ownership and selects a free
page; Python still claims the page and privately stages the resulting images.

Library 77 operations 7 and 8 initialize the first private leaf or remove a
private leaf's sole key and routing entry. Rooted helpers use them before
Python claims or releases the page and stages the resulting tree. These
operations do not themselves alter the write set, prove bitmap ownership or
coordinate graph/index parity; discard private buffers after failure.

Library 77 operation 9 validates both staged trees against packed 56-byte
outgoing/incoming key pairs in strict signed edge-ID order. It checks matching
pair fields, directions, counts and membership, using distinct input and scratch
buffers under the same exclusive stable view. The rooted parity helpers
validate ownership in Python. For catalog parity, GUBID library 68 operation
19 scans the three supplied edge trees in count and collection passes using
operations 18 and 17 to collect records and extract primary rows.
Library 77 operation 12 composes these scans with sorting, encoding and
index comparison; Python allocates bounded workspaces between the two passes.
Library 77 operation 19 separately counts staged edges or collects encoded
key pairs in signed edge-ID order without requiring the indexes to match.
The caller validates ownership and graph semantics, maintains a stable view
and discards workspaces on failure. It does not update indexes or publish.
Indexed graph staging uses this collector before and after graph changes and
passes the resulting native buffers directly to the difference operation.
Library 77 operation 20 compares two strictly edge-ID-ordered pair streams,
counting or collecting outgoing/incoming deletions and insertions. It checks
pair-field agreement and ordering; callers establish key validity and discard
outputs on failure. It does not stage index edits or publish.
Python still stages index mutations by default.
Library 77 operation 21 sorts bounded packed 24- or 32-byte keys in unsigned
lexicographic order using a distinct equally sized workspace. Callers validate
key semantics and discard both buffers on failure.
Library 77 operation 22 stages ordered deletions followed by insertions into
existing nonempty leaves, bounded by key and staged-page limits. It cannot
split, allocate or remove a leaf's last key. The caller validates ownership
and graph/index parity and discards the private write set on failure; this
primitive does not publish.
Explicit-root and discovered indexed graph wrappers and their apply variants
offer a later coordinator as an opt-in restricted mode. Default staging remains unchanged and
supports allocation, splits and leaf retirement; platform publication rules
are unchanged. Batch mode hands the sorted native key buffers directly to
operation 33 without copying keys through Python.
Library 77 operation 23 combines ordered-pair differencing and lexicographic
key sorting in a two-pass interface. Callers validate input keys and discard
outputs and workspaces on failure; it does not edit indexes or publish.
Indexed graph staging invokes this coordinator.
Library 77 operation 24 coordinates existing-leaf edit batches for both
adjacency indexes under one operation budget. The caller validates ownership
and graph/index parity and discards the private write set after failure; the
split, allocation, last-key and publication restrictions of operation 22
remain.
Library 77 operation 25 removes a sole adjacency key, stages the updated root
and releases its leaf through the bitmap allocator. The caller validates
ownership, complete reservations and graph/index parity and discards the
private write set on failure; it does not publish. The rooted adjacency
deletion wrapper invokes it on a validated private copy for last-key removal.
Library 77 operation 26 extends bounded one-index batches with last-key leaf
retirement. Insertions still require existing nonempty leaves and cannot
split; callers validate ownership and graph/index parity and discard failed
private drafts.
Library 77 operation 27 coordinates retirement-aware batches for both indexes
under one operation limit, with the same insertion restrictions and caller
validation and failure-disposal duties.
Library 77 operation 28 plans and claims the lowest free page, creates its
leaf and stages the first key in an empty adjacency tree. Callers validate
ownership, complete reservations and graph/index parity, maintain the stable
exclusive view and discard failed private drafts. The rooted adjacency
insertion wrapper invokes it on a validated private copy; it does not publish.
Library 77 operation 29 batches one index with last-leaf retirement and
first-leaf allocation, but cannot split full leaves. Callers validate
ownership, reservations and graph/index parity and discard failed private
drafts; wrapper integration and publication are not provided.
Library 77 operation 30 coordinates these batches across both indexes under
one operation budget, with the same full-leaf split, caller validation and
failure-disposal restrictions.
Library 77 operation 31 stages a full adjacency leaf split and missing-key
insertion, including planning and claiming the lowest free page. Callers
validate ownership, reservations and graph/index parity and discard failed
private drafts. The rooted insertion wrapper invokes it on a validated private
copy; it does not publish or resize the file.
Library 77 operation 32 extends one-index batches with full-leaf splits,
first-leaf allocation and last-leaf retirement. Caller validation and failure
disposal remain mandatory.
Library 77 operation 33 coordinates these split-capable batches across both
indexes under one operation budget; caller validation and disposal remain
mandatory. The opt-in indexed wrappers invoke it on a validated private draft.
`validate_rooted_bitmap_catalog_adjacency_gubid_draft` combines GUBID draft
catalog validation, ownership and both index parity checks without SQLite.
It is experimental, does not validate executable/library semantics, and
does not authorize publication or a database switch.
`stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft` captures
pre- and post-phase edge pairs and passes both outputs to 80:2 index maintenance.
Python packs operations, sizes the output, validates ownership and reserves index pages; experimental
GUBID draft validation and index parity checks run without SQLite. Each graph
phase must be valid. Optional update overflow allocation and replacement-chain
reclamation use 80:27 with zero update split limits, 80:26 for node-only
splitting, and 80:25 for joint splitting without bindings. Binding inserts use 80:24.
Publication remains separate.
Library 80:2 combines 77:23 key differences and 77:33 dual-index staging with
scoped native workspaces. It is a low-level private-draft operation;
the caller supplies both ordered pair streams and validates ownership and parity.
`stage_discoverable_rooted_bitmap_create_edit_remove_gubid_draft` extends this
to version 3 discovered indexes through a private version 2 projection,
reserving the manifest and restoring the version 3 directory before final
validation. It does not publish.
`validate_discovered_rooted_bitmap_catalog_gubid_draft` validates version 2
and version 3 drafts and any discovered indexes without SQLite. It is not
executable/library validation and does not authorize publication.
Caller-supplied logical rows are still packed in Python. Library 77 operation
11 sorts those rows and operation 10 encodes their key pairs using library 71.
Operation 10 accepts fixed 40-byte rows in supplied order: two 63-bit
little-endian node IDs, position and edge sign bytes, six reserved zero bytes,
and two 63-bit little-endian magnitudes (negative values encode `-value-1`).
Input, 56-byte-per-row output and 24- and 32-byte workspaces must be distinct.
The output and scratch must be discarded on failure; the caller bounds the
rows. Operation 11 performs a stable bottom-up merge sort by signed edge ID
in place using a second equally sized, distinct buffer. Both buffers must be
discarded on failure. Duplicate IDs remain adjacent and operation 9 rejects
them. Operation 9 does not establish graph semantics,
ownership or durability; scratch may change on failure. Lookup reuses the
validated tree under the stable-view assumption, but repeated routing and
leaf validation are not performance-qualified.

Operation 12 counts staged edges in mode zero, or scans, sorts, encodes and
validates both index trees in mode one. Count mode requires distinct empty
physical, primary, sorting and key-pair buffers; validation mode requires
exactly 72, 40, 40 and 56 bytes per edge respectively. The caller supplies
all five owned roots and distinct scratch buffers, keeps the exclusive view
stable across passes, and separately establishes ownership and graph
semantics. Discard workspaces after failure. Library 77 now depends on 68.
Operation 13 discovers the version-three directory, manifest and all five
roots before running operation 12 against the original staged view. The
caller still proves complete ownership and graph semantics and keeps the view
stable across the count and validation passes; all discovery and parity
workspaces must be distinct and discarded after failure.
Operation 14 constructs a version-two directory from a validated version-three
directory and stages it on a caller-supplied private write set. The write set,
borrowed cache and both 4096-byte workspaces must be distinct; discard the
private set after failure. The projection preserves table roots and bitmap
head but omits the index manifest and does not publish or migrate a catalog.
Operation 15 validates a version-two or version-three directory and writes its
root page IDs in ascending order to a distinct, exactly sized packed buffer.
It does not establish ownership or uniqueness; discard the output on failure.
Rooted ownership helpers use it in place of Python root collection and sorting.

`validate_discovered_rooted_bitmap_catalog` additionally validates catalog
records and, when a manifest is present, primary-edge/index parity in the
same caller-held stable view. For version 3 it reconstructs a version 2 root
directory using GUBID operation 14 only in a private write-set copy and reserves
the manifest for catalog validation. Parity is checked against the original version-three
view through library 77 operation 13. It never publishes the copy.
The copy is limited by `max_write_set_bytes` and must have room to stage page
1 if it was not already staged. No manifest means there is no index parity
claim; the result reports `edges` as `None`.

`stage_discoverable_rooted_bitmap_indexes` builds indexes from a validated
version 2 catalog, claims a manifest page, converts the root directory and
validates version 3 ownership and parity on a private write set before copying
it back. Failures before the final copy preserve the original staged view;
discard it after an unexpected final-copy failure. This only stages a change.

`commit_discoverable_rooted_bitmap_catalog` separately validates version 3
ownership, catalog records and index parity, then journals the real staged
pages with the discovered index and manifest pages reserved. The lock and
view must remain stable throughout; exact-journal and uncertain-outcome
rules apply. POSIX commit/reopen and simulated rollback of a partially applied
migration have been tested. Windows journal publication remains unsupported,
and ordinary legacy commit and mutation paths remain fail-closed.

`stage_discoverable_rooted_bitmap_graph_batch` validates a version 3 indexed
catalog, privately projects its root to version 2, reserves the manifest,
and applies the existing coordinated graph/index batch. It restores the
version 3 root and checks final ownership and parity before copying back.
It stages only; the exclusive lock and all external reservations must remain
stable, and an unexpected final-copy failure requires discarding the original
write set. Other version 3 mutation paths remain fail-closed.

`apply_discoverable_rooted_bitmap_graph_batch` composes that staged edit and
the version 3 validated journal commit. It rejects unsupported Windows
publication before staging; after staging, a commit failure may require
exact-journal recovery. POSIX commit/reopen and simulated rollback of a
partially applied graph/index transaction have been tested.
POSIX fork/SIGKILL tests also exercise recovery from a published journal
before writes and after partial/full graph-page writes, with repeated recovery.
These process-termination tests do not establish power-loss durability.
A seeded staged-view regression also compares discovered indexed graph
additions, updates, removals and incoming/outgoing pages with SQLite.
`verify_discovered_rooted_bitmap_catalog_snapshot` validates a stable version
2 or 3 catalog and compares all records against a pinned SQLite snapshot;
version 3 parity is checked before a private projection is scanned.
`export_discovered_rooted_bitmap_catalog_sqlite` similarly validates and
exports to a new SQLite file without replacement. Both are currently Python
interchange orchestration, not GUBID-authored database operations.

`discovered_rooted_bitmap_indexed_graph_edges_page` validates the complete
catalog and index parity, then seeks a discovered index and resolves primary
rows through a private root projection. The caller must keep the exclusive
view stable across continuation pages. Whole-graph validation on each page
means this read is not performance-qualified.
`DiscoveredRootedIndexedGraphReadView` instead retains a bounded private
projection and validated index pages for repeated reads; close the view to
release its buffer. The exclusive view and reservations must remain unchanged
for its entire lifetime. It is not a performance qualification.
The experimental `rooted-discovered-edges` and
`rooted-discovered-graph-preview`/`-apply` CLI commands expose discovered
reads and coordinated edits via recovered POSIX views without requiring root
IDs. Separate invocations do not share a snapshot, and Windows recovery
remains unsupported.
`rooted-discovered-migrate-preview` and `rooted-discovered-migrate-apply`
likewise expose version 2 conversion and index rebuilding through recovered
POSIX views, either without publication or with a validated journal commit.
`rooted-discovered-compare` exposes versioned snapshot comparison through a
recovered POSIX view, including index parity when a manifest is present.

Integration must validate the manifest ID, its allocation, the two distinct
roots, all children, ownership disjointness and primary/index parity under
one stable lock. All supported graph edits must update both indexes; ordinary
catalog edit/import/compaction paths must maintain or reject indexed catalogs
before changing pages. Rebuild, retirement, migration and rollback must
atomically update the manifest and directory with allocation and index pages;
corrupt-index repair needs a separate safe ownership strategy. Old/new
format compatibility, injected failure and recovered
journal tests, and native platform qualification remain necessary before
this design can be used or SQLite replaced.

## Experimental bitmap-directory page codec

Source library 70 defines a separate provisional root-directory format with
magic `GUBIDD02`. Its layout matches library 44 except that the field at byte
16 identifies the first bitmap-directory page rather than a single bitmap.
Operations 1-8 parallel library 44; operation 9 changes the head after
checking its range and rejecting tree-root conflicts. Root entries are still
ordered by table ID and unique. The codec does not follow the head or prove
page bounds, ownership, required tables or graph semantics. Its distinct
magic makes it incompatible with the existing `GUBIDD01` catalog; no migration
or production format is implied.

`validate_rooted_bitmap_directory` loads staged-or-original page 1, derives
all of its tree roots and its bitmap-directory head, and applies the bounded
directory, tree and allocation checks. `stage_bitmap_directory_head` stages a
head update; `commit_rooted_bitmap_directory` derives the same information
and journals the validated fixed-size write set. The caller must stage the
referenced chain, retire obsolete pages, enforce required table identities,
include any other reserved ordinary pages and validate graph semantics. Keep
the lock and view stable throughout, and follow the exact-journal recovery
and uncertain-outcome rules. Loading each root currently revalidates the
root page; this is not performance-qualified. These helpers do not migrate or
integrate the existing catalog.

`replace_rooted_bitmap_directory` claims a caller-selected new chain, stages
the root-page head update, retires the old chain and validates the resulting
rooted ownership on a private write-set copy. It requires the descriptor
sequence to be unchanged and imposes explicit workspace limits. Only after
all checks succeed is the original set replaced; a pre-replacement failure
leaves it unchanged, although cache state may change. Discard the set after
an unexpected failure during replacement. The caller must ensure there are
no other references to the retired chain and validate table requirements and
graph semantics before journal commit. This does not resize or migrate a
catalog; repeated traversal and private copies are not performance-qualified.

`bootstrap_rooted_bitmap_directory` stages an initial root page, empty
restricted trees and a bitmap-directory chain on a private write-set copy.
It requires an unpublished fixed-size file with a zero page 1, an empty
write set, and already initialized bitmaps marking the selected tree and
directory pages free. The caller supplies ordered table/root/leaf triples,
directory pages, any other reservations, and explicit limits. The helper
claims pages, validates resulting rooted ownership and only then replaces the
original set. It does not initialize graph records, create or grow the file,
publish it, migrate a catalog, or validate graph semantics. Failures before
replacement leave the original set unchanged; cache may change. Discard the
set after an unexpected replacement failure. Commit remains separate and
inherits its existing lock, recovery and platform limitations.

`create_empty_rooted_bitmap_catalog` creates a new, exclusively locked private
file, initializes fixed-size bitmap ranges with one bitmap page per range,
bootstraps nine or ten empty trees and commits the rooted directory. It
selects the lowest available ordinary pages and enforces explicit page,
range, ownership, write-set and staged-page limits. The file may be sparse.
It is not a valid graph catalog until metadata and other records are imported;
it does not publish a completed database, resize it, or independently sync the
containing directory. Names must be distinct and the directory trusted.
Failure after creation can leave a partial private file or journal requiring
inspection and exact-journal recovery; do not blindly remove or reuse them.
Journal publication remains fail-closed on Windows.
`rooted-create` exposes this private bootstrap through the CLI, building a
fresh matching runtime first. Follow it with `rooted-import` before treating
the file as a valid catalog. Failed builds or creation can leave artifacts;
the command does not publish an authoritative database.
`inspect_rooted_bitmap_capacity` and `rooted-capacity` validate rooted page
ownership and report the free count of every bitmap range. This also works on
an empty bootstrapped catalog; it does not validate graph semantics or prove
that a particular edit, split or transaction will fit. The CLI recovers first,
which may write the file, and retains the existing Windows restrictions.

`stage_rooted_bitmap_tree` adds a new empty restricted tree to an existing
rooted view. It claims caller-selected free root and leaf pages, updates the
root directory and validates final ownership on a private write-set copy.
Table IDs must be new; limits apply to directory traversal, ownership, file
pages, write-set bytes and staged pages. The caller validates table and graph
semantics and commits separately. Failures before replacement leave the
original set unchanged, though cache may change; discard it after an
unexpected final replacement failure. It does not initialize table records or
modify the existing catalog format.

`stage_rooted_bitmap_inline` inserts or replaces a fitting inline tagged value
in a selected rooted tree, using a private write-set copy and GUBID library 68
operation 3 for routing, encoding and leaf staging. It validates rooted
ownership before and after the edit, bounds input and workspaces, and returns
1 for an inserted key or 0 for a replacement. A full leaf fails rather than
splitting, and the helper does not allocate overflow pages. By default an
unaccounted overflow chain left by replacement fails ownership validation;
`reclaim_overflow=True` releases the old chain across bitmap ranges.
The caller supplies other reservations and validates table and graph semantics;
commit remains separate. A pre-replacement failure leaves the original set
unchanged, though cache may change; discard it after an unexpected replacement
failure. This is not a general native graph-editing interface.

`stage_rooted_bitmap_inline_compact` first attempts the same inline edit and
retries after compacting the routed leaf when its map put reports a bounds
error. It uses a private write-set copy for compaction and retry, returning the
same insertion/replacement result. Failure before the final replacement leaves
the original write set unchanged; cache state may change. Discard the set
after an unexpected final replacement failure. It can still fail if the
compacted leaf has insufficient space, including for a growing replacement;
it does not split, allocate, commit or validate graph semantics. The caller
must maintain the same lock, cache, view, reservations and limits as for
`stage_rooted_bitmap_inline`. Multiple copies can be live at once, so the
write-set byte limit is not a bound on total memory. This is not
performance-qualified.

`compact_rooted_bitmap_tree` greedily examines adjacent leaves from the start
of one tree and merges pairs whose live entries fit in one page, returning
released page IDs. Explicit pair and merge limits can stop it before the end;
repeated limited calls restart at the beginning and may not reach later pairs.
It stages all selected merges on a private write-set copy, requires stable
locking and reservations, and does not commit or validate graph semantics.
Failures before the final replacement preserve the original write set, though
cache state may change; discard it after an unexpected replacement failure.
It does not run automatically during edits, resize the file, redistribute
records, or qualify as general balancing. Its limits do not bound all
validation work or memory.
`compact_rooted_bitmap_tree_page` adds a positive pair and merge budget and
an inclusive starting key. It reports examined pairs, released page IDs and
the next key, or `None` when no pair remains. After a merge the continuation
can point to the same left leaf so it can merge again; after a non-fitting
pair it advances. Resume against the same locked, stable staged view; unrelated
mutations or separate commits between pages can change routing and results.
Like the nonpaged helper, it stages but does not commit or validate graph
semantics, and the per-page budgets do not bound all validation work.
`rooted-compact-preview` and `rooted-compact-apply` recover and exclusively
lock the catalog, validate the chosen profile before and after consolidation,
and report released physical page IDs and a physical-key continuation for a
specified physical table. Preview does not commit; apply commits with a
private journal. Recovery can still write before preview or rejection, and
commit failure may require exact-journal recovery. Separate CLI calls do not
hold a shared snapshot, so their continuations do not guarantee stable results
if the catalog changes; preview continuation describes an uncommitted view.
The commands do not resize the file and remain fail-closed on Windows.

`get_rooted_bitmap_value` validates the complete rooted ownership view and
reads one table/key from staged-or-original pages. It returns `None` for an
absent key and bytes for a present value, including an empty value. Inline and
overflow values are supported; a required `max_value_bytes` limit is checked
before allocating the output. The caller must hold the exclusive lock and keep
the cache, staged view and other reservations stable. The helper does not
validate table-record or graph semantics, and it may update cache state. It
revalidates the full ownership view on each read and is not
performance-qualified.

`scan_rooted_bitmap_values` returns the complete selected table as ascending
`(key, bytes)` pairs, including staged values. Explicit record-count,
per-value and total-value-byte limits are checked before returning any result.
It inherits the lookup's locking, ownership and graph-semantics limitations.
The scan validates the directory once, reads values directly from each
visited leaf, including bounded overflow reads, and materializes results in
Python. Byte limits do not bound Python object overhead or all native
workspaces. It is not a streaming cursor or a performance-qualified reader.

`rooted_bitmap_values_page` reads a bounded page in ascending physical-key
order starting at an inclusive key. It seeks the routed leaf, returns at most
`max_results` pairs and the first unread key as an inclusive continuation, and
checks per-value and per-page total byte limits before returning. Empty values
are distinct from missing keys. To avoid duplicates or omissions, callers must
hold the same exclusive lock and keep the cache, staged view and reservations
unchanged across pages. Each call validates the complete ownership view; the
result limits do not bound that validation, Python object overhead or all
native workspace costs. This is a physical-table API, not a persistent graph
index, a logical signed-edge cursor or a performance qualification.
`rooted_bitmap_values_reverse_page` provides the analogous descending
physical-key page, starting at an inclusive key and returning the first
unread key. The same lock, validation and resource limitations apply.

`validate_rooted_bitmap_catalog` requires exactly catalog tables 1–9 or 1–10,
scans their bounded records, checks canonical physical encodings and runs the
existing SQLite-backed catalog preflight. The `draft` profile checks its
record and graph-reference constraints; `executable` or `library` also runs
the current compiler's semantic validation, but not linking. Record count,
per-record and total-record-byte limits apply across all tables. The caller
must keep the exclusive lock, cache, staged view and reservations stable.
Ownership is validated once for the full catalog, then reused for its
individual table scans within that stable view.
Records stream into in-memory SQLite without a separate Python record list;
SQLite, preflight and compiler state still materialize data, so limits do not
bound all memory or time. Multi-bitmap mode skips the single-bitmap capacity
check but retains the single-routing-page limit for each tree. Validation
does not commit or make this catalog the authoritative store, and the path
is not performance-qualified.

`python -m gubid rooted-validate` builds a matching runtime under a fresh
build name, opens and exclusively locks an existing rooted catalog, recovers
the exact named journal and validates the resulting on-disk view. It requires
explicit directory, page and record limits, the expected identity and all
additional reserved pages. Recovery can modify the file before validation,
including on validation failure; use the actual recovery journal name, not a
guessed name. A failed runtime build can leave partial build artifacts. The
command inherits the validator's time and memory limitations and currently
fails closed on Windows; it does not switch the authoritative SQLite store.
`rooted-export` uses the same recovered locked view and limits to publish a
validated SQLite copy without replacing an existing destination. The
destination's parent must be trusted and support same-filesystem hard links;
the export does not promise crash durability. It rejects the catalog and
recovery journal as destination paths, but recovery may already have modified
the catalog if a later export step fails.
`verify_rooted_bitmap_catalog_snapshot` validates a locked rooted view and
compares its ordered physical records incrementally and exactly with one
pinned SQLite snapshot.
It inherits the validation and scan budgets, materialization costs and stable
view requirements. Comparison does not publish or switch databases.
`rooted-compare` exposes this check for an existing recovered catalog and a
separately pinned SQLite snapshot. Recovery may write the native file before
the snapshot opens or comparison fails; neither independent database is
locked as a coordinated cross-store transaction.
Export and comparison reuse the validated ownership view during subsequent
record scans while the caller maintains the required lock and stable view.
`get_rooted_bitmap_catalog_rows` and `rooted-get` perform ordered structured
logical-key lookups after full rooted catalog validation, including signed
edge IDs and optional bytes constants. Duplicates reuse lookup work and
return independent rows; missing records are null. The validated ownership
view is reused for the entire lookup batch. The command renders bytes as hex.
Recovery may write, and validation and lookups are not performance-qualified;
request limits do not bound all work or memory.
`scan_rooted_bitmap_catalog_rows` and `rooted-scan` return logical rows in key
order, merging all signed-edge partitions and optionally returning an
inclusive next key. Paged reads seek physical keys after full catalog
validation. Signed-edge pages visit the minimum-ID sentinel, the negative
partition in descending physical order, the zero-ID sentinel and the positive
partition in ascending order, returning the first unread logical ID.
Nonpaged reads process physical records incrementally and fail without a
partial result as soon as the matching rows exceed the result limit; they
retain and sort at most that many logical rows. The result limit does not
bound catalog validation.
Separate CLI pages do not retain a snapshot and may observe concurrent changes.
`RootedCatalogReadView` validates once and reuses that validated view for
multiple structured lookups, logical table scans, node inspections and bounded
graph edge pages. Node inspections still scan all edges within an explicit
scanned-edge limit.
Each graph edge page still scans all signed-edge partitions and counts scanned
edges against its own limit; no persistent adjacency index is used.
It does not acquire a lock or copy the catalog: the caller must retain
the exclusive lock and keep the underlying file, cache, staged write set and
reservations unchanged from construction until close. Use it as a context
manager and do not read from it after closing. A violated stability contract
can invalidate results; there is no automatic detection. Initial validation
still loads the whole catalog into SQLite, and neither this view nor its
individual scans are performance-qualified.
`rooted-catalog-query-batch` uses this view for a JSON batch of structured
lookups and logical table pages after recovery under one exclusive lock. Its
input has `format: "gubid-rooted-catalog-query-requests"`, `version: 1` and
`requests`: each is either `{"type":"get","table":"raw_nodes","key":1}` or
`{"type":"scan","table":"edges","max_results":10}` with optional inclusive
`lower` and exclusive `upper` bounds. The command requires `--max-requests`
and `--max-total-results`: each lookup counts as one requested result and each
scan contributes its requested page size, even if fewer rows exist. Results
preserve request order; lookup rows contain one value or null, and scans return
`rows` and the inclusive `next_lower` or null. Byte constants are hex.
Instead of `lower`, a scan may specify `lower_from` as the zero-based index
of an earlier scan of the same table with the same upper bound. It uses that
scan's `next_lower`; if the earlier scan is exhausted, this scan returns an
empty page without restarting. An inspection request such as
`{"type":"inspect_nodes","node_ids":[1,1],"max_edges":10,"max_scanned_edges":100}`
returns `nodes` in request order. Duplicate IDs count toward requested results,
and `max_edges` applies per node, counting a self-edge in both directions.
An edge request such as
`{"type":"edges","node_id":1,"max_results":10,"max_scanned_edges":100}`
returns `edges` and an inclusive `next_cursor`; optional `direction`, `kind`
and `cursor` follow the graph edge-page API. Instead of `cursor`, it may use
`continue_from` to reference an earlier edge request with the same node,
direction and kind. An exhausted chain stays empty. Each edge page scans the
edge tables independently against its own required `max_scanned_edges` limit.
Optional `--max-total-scanned-edges` bounds the sum of edge-page and node
inspection scan limits before opening the catalog; exhausted continuations and
empty node requests still count conservatively. Nested inspection edges do not
count toward `--max-total-results`.
Continuations still count against both request and result limits.
Separate invocations recover and lock separately and may see changes.
Input/output bytes and full catalog validation work are not bounded by the
request/result limits.
`inspect_rooted_bitmap_nodes` and `rooted-nodes-inspect` return ordered node
inspections with constants, bindings and immediate incoming/outgoing edges.
Duplicate requests produce independent results; missing nodes fail the batch.
Per-node edge and total scanned-edge limits do not bound prior validation or
lookup work. The path validates once, streams all edges and retains only
edges adjacent to requested nodes up to the per-node limit; it is not
performance-qualified.
`publish_verified_rooted_bitmap_catalog` recovers and locks a private rooted
file, compares it against a pinned SQLite snapshot and publishes it without
replacement using a hard link, directory sync, private-name unlink and a
second directory sync. It requires a trusted POSIX directory and filesystem
support for those operations; it is not a durability proof. Recovery may write,
and after a failure either or both names may remain, or exact-journal recovery
may be required. Publishing this experimental file does not switch the
authoritative SQLite database.
`migrate_snapshot_to_rooted_bitmap_catalog` composes private fixed-size
creation, pinned snapshot import, journal commit and snapshot-verified
no-replace publication. It prechecks record budgets, names and transactions,
but does not automatically resize or retry. Failures after creation may leave
private files or journals; after publication begins the destination may exist
even if the operation reports an error. Inspect state and recover the exact
journal before retrying. It inherits the platform, memory and durability
limitations above and does not change the authoritative store.
`rooted-migrate` exposes that operation through the CLI and pins the SQLite
snapshot while building the runtime and migrating. This can delay SQLite
writers or WAL checkpoints. It requires explicitly chosen names, transactions,
fixed file size and resource limits; it does not switch the compiler database.
`rooted-edges` exposes the rooted graph edge scan with incoming/outgoing
direction, kind filtering and optional inclusive-cursor pages. Every call
recovers, locks and validates the whole catalog and scans the edge partitions;
the scanned-edge limit does not bound recovery or validation. Separate CLI
pages do not retain a snapshot, so concurrent changes can alter results.
This is not a persistent adjacency index and is not performance-qualified.
`RootedGraphReadSnapshot` materializes bounded node IDs and, optionally,
node summaries and incoming/outgoing adjacency maps from a stable locked
rooted view. Repeated node and edge pages reuse those maps. Node, edge and
optional intention-byte limits apply while building; disabling adjacency
still scans and bounds edge records. Validation, scans and Python object
overhead are not fully bounded by those counts. The caller must keep the
catalog view stable during construction and close the snapshot when done;
the in-memory snapshot does not track later writes and is not a persistent
index. Both the edge scan and snapshot construction reuse the catalog's
validated ownership view for their node and edge reads; this requires the lock,
staged view and page reservations to remain unchanged throughout the operation.
Those result reads process physical records incrementally, closing their
temporary buffers on success or error; the earlier whole-catalog validation
still loads SQLite, and snapshots still retain their selected maps.
`rooted-graph-query-batch` serves mixed node and edge page requests from one
such recovered snapshot. It validates request count and requested page sizes,
plus node, edge and optional intention-byte limits. Node-only batches omit
adjacency maps but still scan and limit edges. Recovery may write before query
execution; request limits do not bound input/output bytes, validation time or
total memory.
`rooted-function-inspect` recovers and locks the catalog, validates it and
streams its records into an in-memory SQLite database before returning the same
function-inspection structure as `function-inspect`, including signature
intentions. `--max-nodes` and `--max-edges` bound distinct inspected nodes and
edges, not the preceding whole-catalog validation, staging, output bytes or
total memory. SQLite and the compiler still materialize data. Record and byte
limits apply separately to the catalog scan.
Recovery can write before inspection; the command does not compile directly
from rooted storage or make it authoritative. The corresponding Python API
requires the caller to keep the locked view and reservations stable.
`rooted-intention-graph` uses the same staging bridge and accepts optional
published intention metadata via `--library`. Its node and edge limits do
not bound library metadata, output bytes or the preceding catalog staging.
`rooted-compile-c --profile executable|library` also validates and stages the
complete catalog in memory and writes generated C to standard output. The
Python APIs return the existing compiler result tuples. Catalog record and
byte limits do not bound SQLite staging, compiler work or output size. The
executable API can include signatures; the library API can include signatures,
dependency information and a bundle version, matching the native staging API. Recovery
may write first; this bridge is not a switch to direct-native compilation.
`rooted-graph-apply` recovers a locked rooted catalog, stages a bounded graph
batch and validates its final view before creating the private journal and
committing. Its initial staging scans reuse the validated original ownership
view. Snapshot import likewise reuses its initial validated view to check
empty tables and its validated private view for post-import comparison; the
caller must keep the respective views and reservations stable between checks.
It requires explicit operation, touched-row, edit, page and byte
limits and distinct private/published journal names. The recovery name can
equal the new published journal name. Limits do not bound all validation,
SQLite staging or memory. Recovery can write before a staging failure; after
the native commit starts, failure can leave an uncertain outcome requiring
inspection and recovery of the exact published journal. A failed journal
creation or commit may leave private artifacts; do not blindly remove them.
This path remains experimental, fixed-size and fail-closed on Windows.
`rooted-graph-preview` stages and validates the same graph batch without
creating a private journal or committing it. It reports staged pages and
graph results, but recovery may still write the file before staging, and a
later apply may see a changed catalog or fail during publication.
`rooted-edit-preview` and `rooted-edit-apply` accept a `gubid-native-edits`
version 1 document of logical table puts and deletes, with hexadecimal byte
constant values. They validate both the original and final catalog against
the selected profile, allowing ordered cross-table edits whose intermediate
views need not be valid. The preview reports per-edit results and staged
pages; apply reports those results and committed pages. The explicit edit
byte limit counts encoded put values, not the input JSON, and other limits do
not bound all validation work or memory. Recovery may write before a preview
or failed edit; apply has the same journal and uncertain-outcome caveats as
graph apply. Later apply may see a different catalog. These commands neither
resize the file nor make the rooted catalog authoritative.
One Linux recovery regression kills a forked writer after it manually publishes
a real rollback journal and writes one complete and one partial page. The
surviving process recovers the exact original file and verifies SQLite parity.
This tests abrupt process termination and lock release at that controlled
point, not interruption of the full commit routine, repeated recovery
interruption, a power loss, or filesystem durability.
`rooted-import` stages a pinned SQLite snapshot into an already bootstrapped,
empty rooted catalog, verifies the staged records and commits them with a
private journal. It does not create, resize or publish that catalog. Recovery
occurs before opening the source snapshot and may write even if import later
fails. Journal failure and resource limits have the same caveats as
`rooted-graph-apply`; SQLite remains authoritative.

`commit_rooted_bitmap_catalog` runs that validation immediately before the
existing rooted fixed-size journal commit. Validation failure does not start
the commit; the caller must keep the exclusive lock, cache, staged view and
reservations stable across both steps. Once the journal operation begins, its
existing exact-journal recovery and uncertain-outcome rules apply. This
wrapper can be bypassed by lower-level commits, inherits the preflight's
routing limits, and does not establish production durability. Windows
journal publication remains fail-closed.

`export_rooted_bitmap_catalog_sqlite` validates a locked staged catalog and
exports it to a new SQLite file without replacement. It streams a re-scan of
the same stable view into the existing SQLite interchange publisher; the parent
must be trusted and support same-filesystem hard links. Failed validation
does not publish the destination. The same profile, record limits,
routing preflight limits, materialization costs and lack of
performance qualification apply. Publication does not claim crash durability
or switch the authoritative database.

`import_snapshot_to_rooted_bitmap_catalog` stages a pinned
`CatalogSnapshot` into already bootstrapped, empty rooted catalog trees on a
private write-set copy. It requires the exact source table layout, validates
canonical source records and explicit count, byte and workspace limits,
stages inline or overflow records, then validates and compares the entire
result with the pinned snapshot before replacing the original set. Failures
before replacement leave the original set unchanged; cache state may change.
Discard it after an unexpected replacement failure. The caller retains the
snapshot and the same exclusive lock, stable cache, view and reservations
throughout; commit remains separate. It does not create, resize, publish or
automatically migrate a file. Input records stream into the private write set,
and final comparison streams against the still-pinned snapshot. Use
`CatalogSnapshot(..., multi_bitmap=True)` to omit the single-bitmap
source-capacity check; the default retains it. Routing and free-page planning
limits remain, validation still loads SQLite, and the path is not
performance-qualified.

`stage_rooted_bitmap_catalog_edits` applies an ordered batch of
`('put', table, key, canonical_record_bytes)` and `('delete', table, key)`
edits to a private write set. The original and final views must pass the
selected catalog profile, but intermediate edits may temporarily violate
references. It returns one insertion/replacement or presence result per
edit, automatically stages inline or overflow values and reclaims replaced
or deleted overflow chains. Explicit edit-count, edit-byte, record, value,
workspace and ownership limits apply. Failure before final replacement leaves
the original set unchanged; cache state may change. Discard the set after an
unexpected replacement failure. The caller holds the lock and keeps the view
and reservations stable; commit is separate. Python checks edit shapes and
limits and invokes library 68 operation 12 for each put's canonical record;
the final catalog and graph validation still uses the Python/SQLite path.
Free-page planning remains
conservative about reclaimed overflow pages, and repeated scans and private
copies are not performance-qualified. This is a bounded physical-record
interface, not the existing graph helper API or an authoritative database.

`stage_rooted_bitmap_graph_batch` streams the validated rooted records into
an in-memory SQLite staging copy and applies the existing graph-helper batch
format. It
tracks touched rows, encodes the resulting physical edits, stages those on a
private rooted write set, and checks the requested final semantics before
replacement. Explicit operation, touched-row, edit, record, byte and
workspace limits apply. Failure before replacement leaves the original set
unchanged; cache state may change. Discard it after an unexpected replacement
failure. The caller retains the exclusive lock and stable view and commits
separately. This path repeatedly materializes and validates both databases;
it is not performance-qualified, does not integrate a persistent adjacency
index or resizing, and does not change SQLite's authoritative role.

`apply_rooted_bitmap_graph_batch` composes that stage with the validated
rooted catalog journal commit, returning graph results, change counts and
committed page count. It rejects invalid transaction IDs and path arguments
before staging. A pre-replacement staging failure leaves the original set
unchanged; after staging succeeds, a commit failure can change the set or
file and the exact journal may require recovery. The caller retains the
exclusive lock, stable cache, view and reservations throughout and follows
the journal's trusted-directory and uncertain-outcome rules. This does not
implement automatic resize or production durability; Windows publication
remains fail-closed.

`rooted_bitmap_graph_edges` returns a node's incoming or outgoing edges from
the staged rooted catalog, optionally filtered by kind. It validates the
catalog and node, scans all three signed-edge partitions under explicit
scanned/result and catalog limits, and uses the existing graph ordering:
outgoing by `(position, id)` and incoming by `(source, position, id)`.
Source zero is permitted for outgoing queries. The caller must retain the
exclusive lock and a stable view. This repeatedly scans and validates; it is
not a persistent adjacency index, cursor or performance-qualified query.

`rooted_bitmap_graph_edges_page` provides the same ordered results with a
bounded page size and inclusive continuation cursor, using the existing graph
cursor format. Keep the same exclusively locked view stable across pages.
Each page still scans all edge records up to the scanned limit but retains
only the smallest page-size-plus-one matching edges after the cursor. Whole
catalog validation still loads SQLite; this is not a persistent index or a
performance qualification.

For future persistent adjacency indexes, `gubid.adjacency_key` provides an
experimental Python key codec. Outgoing keys contain `(source, position,
edge ID)` and incoming keys contain `(target, source, position, edge ID)`.
Eight-byte big-endian unsigned node IDs and biased signed int64 fields preserve
the current graph ordering under bytewise comparison, including root source
zero and signed extremes. Node prefixes have exclusive upper bounds, including
the maximum valid node ID. Experimental GUBID source library 71 encodes the
same outgoing and incoming keys into exact-size 24- and 32-byte buffers,
respectively, using the existing integer buffer-handle ABI. It checks node IDs
and buffer sizes before writing. It also compares equal-size key buffers in
unsigned lexicographic byte order; comparison checks sizes but does not validate
the keys' semantic contents. Its field reader checks node prefixes, length
and field bounds before decoding signed positions or edge IDs. Seeded and boundary tests compare compiled
GUBID output with Python and check invalid-input preservation; Windows
cross-compilation is not native execution. This codec is not stored in the current format: the
rooted tree accepts positive integer keys, not composite byte keys. A usable
index still requires a versioned GUBID composite-key tree,
atomic primary/index updates, rebuild and consistency validation, migration,
recovery and performance qualification.

`gubid.adjacency_leaf` is a Python reference for a proposed fixed-size
composite-key leaf, not a persisted format. Its 4096-byte canonical page has
magic `GUBIDA01`, a direction byte (1 outgoing, 2 incoming), a zero reserved
byte, a little-endian 16-bit count and four reserved zero bytes. Sorted unique
24- or 32-byte keys begin at offset 16; the unused tail is zero. It validates
key node prefixes and ordering and supports lower-bound lookup, private-copy
insertion and deletion. Full leaves fail without changing their input.
Experimental GUBID source library 72 initializes and validates the same
page format, returning the key count on successful validation. It checks
canonical tails, key node prefixes and strict ordering. Its lower-bound search
validates the page and query key before binary-searching the sorted entries;
full-page validation still dominates its work. It does not mutate individual
keys during search. A checked slot-read copies an existing key into a
key-sized caller buffer. It also inserts or deletes individual keys in the supplied
page buffer, returning whether the page changed; duplicates and missing keys
are no-ops, and a full insertion fails before mutation. A split operation
partitions a populated leaf at an explicit pivot into two nonempty leaves;
the destination must be distinct, empty and of the same direction. It does
not allocate a page or update a parent. A merge moves the keys of a distinct
same-direction right leaf into the left and empties the right; it rejects
overlapping ranges and combined contents exceeding capacity before mutation.
It does not reclaim the right page or update a parent. The caller must keep
the page and key buffers live and unchanged by other operations throughout.
This buffer mutation is not a transaction and unexpected runtime failures
during writes can leave a partially changed buffer. Linux tests compare its compiled behavior against the Python
reference and cross-compile it for Windows; native Windows execution is pending.
There are no sibling links, automatic split planning, allocator, journaling or transactional
coupling to edge rows. This is not an integrated or approved on-disk format.

`gubid.adjacency_root` models a proposed 4096-byte composite-key routing
page. It uses magic `GUBIDR01` and the same direction, count
and reserved-byte conventions as the leaf, followed by ordered pairs of a
24- or 32-byte minimum key and a positive little-endian 64-bit child page ID.
Keys and child IDs must each be unique; unused bytes are zero. Routing chooses
the greatest separator at or below the query, or the first child when the
query precedes all separators; an empty page has no child. Insert/delete
return private copies. Child identity and separators are not checked against
actual pages, so callers must maintain them atomically with allocation and
leaf mutations. Experimental GUBID source library 73 initializes and validates
the same page format, including duplicate child IDs; its duplicate-ID check
is quadratic in entry count and is not performance-qualified. Its route
operation validates the complete page and query before binary-searching the
separators; it returns zero for an empty page or the selected positive child
ID, without loading or validating that child. It inserts unique separator/child
pairs and deletes separators in caller-owned page buffers, rejecting duplicate
keys or child IDs, invalid IDs and full pages before writing. Checked slot
reads return a child ID or copy a separator into a key-sized buffer. These mutations
are not transactional: callers must keep buffers stable and discard a buffer
after an unexpected write failure. The format is
not integrated into persistent storage.

`gubid.adjacency_tree.validate_tree` checks an explicitly supplied two-level
routing page and complete Python child mapping. Experimental GUBID source
library 74 operation 1 validates the corresponding complete view in distinct
live buffers: the root, packed little-endian child IDs and concatenated leaves
in root order, one page-sized scratch buffer, three direction-sized key scratch
buffers and a nonnegative maximum child count. It returns the total key count.
Both reject missing or extra children, empty or wrong-direction leaves,
separators unequal to leaf minima and overlapping adjacent ranges. Source
buffers must remain stable and are unchanged; scratch buffers may change even
on failure. The GUBID implementation validates the root once before reading
its entries directly; duplicate-ID checking still takes quadratic work in
child count and it is not performance-qualified. Linux
compiled tests and Windows cross-compilation passed; native Windows execution
remains pending. Neither validator checks allocator ownership, actual file
identities, indexes against primary edges, mutation atomicity or recovery;
neither is an authoritative catalog validator.
Library 74 operation 2 checks exact membership for a distinct, canonical query
buffer, first validating the complete view and then routing and searching the
selected leaf. It returns one or zero, leaves source and query buffers
unchanged and may modify scratch buffers even on failure. It inherits the
validator's cost and requires the entire ordered leaf sequence in memory; it
is not a persistent indexed lookup or a performance qualification. Operation 3
copies the first key not less than a canonical query into a distinct
key-sized output buffer, including across leaf boundaries; it returns zero
without changing that buffer when no key qualifies. Inputs must remain stable.
Unexpected runtime failure during the final output copy can partially modify
the output buffer; discard it after such a failure.
Operation 4 copies a bounded inclusive page of packed keys and at most one
extra key: if the returned count exceeds the requested limit, the extra key
is the inclusive lower bound for the next page. A zero limit can probe for a
continuation. The output must hold at least `limit + 1` keys; only the returned
prefix is written. As with other operations, the caller must keep the entire
view unchanged between pages, and discard output after an unexpected copy
failure. Each call validates the complete in-memory view again.

`gubid.adjacency_tree.insert_tree` is a private-copy Python reference for
insertion into this explicit view. The caller supplies an unused positive child
ID when creating the first leaf or splitting a full leaf. The operation
updates separators, chooses a midpoint split and rejects a full root or missing
child ID without modifying the inputs; duplicates are no-ops. It validates
the whole supplied tree before each insertion. It does not allocate or free
pages, persist changes, synchronize concurrent users or make primary/index
updates atomic. `delete_tree` similarly returns a private updated view,
updating the separator when the minimum changes and returning an emptied child
ID for caller-managed reclamation. It leaves nonempty underfull leaves in
place rather than merging or rebalancing them.
`validate_indexes` compares complete explicit outgoing and incoming trees
against bounded supplied primary-edge rows, rejecting duplicate edge IDs and
missing or extra index keys. It materializes key sets and validates only the
provided views: the caller must establish a stable shared snapshot, and node
existence, ownership, file identity, transactions and recovery remain outside
its scope. This Python reference is not connected to the catalog.
`stage_indexed_edge` models one primary-row put or delete and both corresponding
index edits in private copies, checking initial parity and requiring disjoint
child ownership across the two supplied trees. It returns newly used and
released child IDs; a leaf emptied during replacement can be reused within its
index. Row dictionaries are shallow-copied. Caller-supplied unused child IDs
are not reserved, and the function does not validate node existence or edge
semantics, stage a write set, publish changes, or establish snapshot isolation.
It is a reference for transactional integration, not a transaction itself.
`read_rooted_bitmap_adjacency_tree` reads a caller-specified adjacency root and
its bounded leaf set from a stable rooted write-set/cache view, validates the
page relationships and checks bitmap ownership while including all caller-
supplied other reserved pages. It does not change the write set. The caller
must hold the exclusive view stable and supply complete reservations; this
experimental root has no catalog pointer and is not maintained by graph edits.
The read does not check primary-edge parity or establish crash consistency.
`validate_rooted_bitmap_adjacency_indexes` reads both explicitly located
trees from the same stable rooted view, validates their combined bitmap
ownership and compares both against bounded caller-supplied edge rows. The
caller must supply rows from that same snapshot and all other reservations;
the function does not discover index roots, read primary rows itself or check
node and edge semantics.
`validate_rooted_bitmap_catalog_adjacency` validates a rooted graph catalog,
then streams its actual edge rows and checks exact parity with both explicitly
located adjacency trees. It includes both trees in the complete bitmap
ownership check and applies explicit catalog and edge-scan limits. The caller
must hold the view stable and supply all other reservations; index root
discovery and maintenance remain unimplemented. Catalog validation still
materializes SQLite state, and parity checking builds in-memory key sets.
`build_rooted_bitmap_adjacency_indexes` creates a new pair from a validated
catalog on a private write set: it plans and claims two root pages, inserts
all bounded primary-edge projections, and verifies final catalog/index parity
before copying back. The caller must retain the returned root IDs, supply
complete reservations and commit separately; this does not replace or retire
existing indexes or install discoverable root pointers. It repeatedly validates
the catalog/tree and is not performance-qualified. Unexpected final-copy
failure requires discarding the original write set.
`stage_rooted_bitmap_indexed_graph_batch` validates initial catalog/index
parity, stages the graph batch on a private write set, compares bounded
before/after primary-edge projections, and stages the necessary deletions and
insertions in both explicitly located indexes. It revalidates final catalog
semantics, combined ownership and index parity before copying back. All
reservations and the exclusive view must remain stable. This repeatedly scans
and validates the catalog and trees, materializes key sets, and is not
performance-qualified. It does not publish or commit; unexpected failure
during the final write-set copy requires discarding the original. Ordinary
unindexed graph staging does not maintain these indexes.
`commit_rooted_bitmap_indexed_catalog` validates actual graph/index parity
and combined ownership before passing all discovered index pages as
reservations to the existing journal commit. A POSIX test verified rejection
before journal publication and successful commit/reopen; commit errors still
have the existing exact-journal recovery and uncertain-outcome rules. Native
Windows publication remains unsupported, and index roots are caller-supplied.
`apply_rooted_bitmap_indexed_graph_batch` composes indexed staging and
validated journal commit, checking transaction, names and platform support
before staging. Stage failures before replacement preserve the original
write set; later commit failures can leave a staged or partially published
outcome and require exact-journal recovery. It does not publish or discover
index roots, and it does not change the ordinary graph-batch path.
`rooted_bitmap_indexed_graph_edges_page` validates catalog/index parity, seeks
the caller-located adjacency tree by node prefix and inclusive cursor, and
looks up primary rows for candidate keys. It matches existing incoming and
outgoing page ordering and optional kind filtering, with separate bounds for
the full parity scan and candidate index keys. The caller must keep the same
exclusive view stable across pages. Each page still validates the entire
catalog and both indexes, so it is not a performance qualification.
`rooted-indexed-edges` exposes these pages with explicit outgoing and incoming
root IDs and separate bounds for parity scanning and candidate keys. Each CLI
invocation recovers and locks independently, so a cursor is only reliable
across invocations if the catalog and its indexes have not changed. Recovery
may write before a later read failure, and Windows recovery remains unsupported.
`rooted-indexed-graph-preview` stages a graph batch with both explicitly
located indexes and discards it; `rooted-indexed-graph-apply` validates and
journals the coordinated changes. Both require all other reservations and
explicit limits. Recovery can write even during a preview, and an apply
failure after staging can require exact-journal recovery. Ordinary unindexed
graph and catalog edits do not maintain these indexes and must not be used as
a substitute for indexed graph edits.
`RootedIndexedGraphReadView` validates catalog/index parity once, retains
copies of the bounded index pages and serves repeated indexed pages against
the live primary write-set view. The caller must keep the exclusive lock,
cache, write set and reservations unchanged until the view is closed; the
copied indexes are not an independent snapshot of primary rows. Per-page
candidate limits still apply, and construction still scans/materializes the
catalog and both indexes.
`replace_rooted_bitmap_adjacency_tree` validates the currently owned tree and
stages changed same-direction root/leaf images with exactly the same child IDs
on a private write set. It checks staged-page and write-set budgets, validates
the resulting view and copies it back only after successful staging. The
caller must coordinate primary-edge edits, keep all reservations stable and
commit separately; allocations, reclamation and root-directory pointers are
not handled. Unexpected failure during the final write-set copy requires the
caller to discard the original write set.
`stage_rooted_bitmap_adjacency_tree` additionally handles a caller-selected
change in child IDs: on a private write set it stages modified retained pages,
releases removed leaf allocations and claims added leaves in the bitmap,
then verifies the resulting tree and complete supplied ownership before
copying back. Intermediate private states need not form a valid tree; no
other code may observe them. It does not choose free pages, change the index
root pointer, coordinate primary edges or commit. A POSIX test journaled and
reopened an explicit staged tree; native Windows journal publication remains
unsupported, and this is not recovery or durability qualification.
`insert_rooted_bitmap_adjacency_key` composes the Python tree reference,
lowest-free-page planning and private-write-set staging. It claims a new leaf
for an empty tree or midpoint split as needed. Its deletion counterpart
releases emptied leaves but does not merge underfull ones. These operations
require an explicitly located root and complete caller reservations, do not
update primary edges, and do not commit. The user must hold the exclusive view
stable across planning and staging; failures before final write-set copying
leave the original unchanged. Unexpected final-copy failure requires discarding
the original write set.
`drop_rooted_bitmap_adjacency_indexes` validates a caller-located pair against
the graph, privately releases all its root and leaf pages, and revalidates the
remaining catalog and caller-supplied reservations before copying back. It
does not update a catalog pointer or commit. Corrupt index pairs cannot be
retired through this fail-closed operation; a repair policy remains open.

`stage_rooted_bitmap_inline_auto` composes that attempt with a bounded
split-and-retry on a private write set when compaction still reports a map-put
bounds error. It returns `(inserted, new_leaf)`, where `new_leaf` is zero if
no split was needed. It scans the existing leaf and selects a legal pivot
minimizing the larger projected page, including temporary space needed by a
growing replacement. It plans the lowest currently free page and then stages
the split and edit together. The original set is unchanged on failures before
final replacement; discard it after an unexpected replacement failure.
The caller must hold the same exclusive lock and keep the cache, view and
reservations stable, validate table and graph semantics, and commit separately.
It cannot grow the file, split a full root, or handle values that cannot fit a
leaf after one split. Planning does not anticipate overflow reclamation and can
fail conservatively. It repeatedly validates and copies bounded workspaces and
is not performance-qualified.

`delete_rooted_bitmap_value` deletes a key from a selected rooted tree on a
private write-set copy, using GUBID library 68 operation 4 to route and stage
the deletion. It returns 1 when present and 0 without staging changes when
absent, and validates rooted ownership and explicit workspace budgets.
By default it does not reclaim overflow pages, so deletion leaving an
unaccounted chain fails final validation. With `reclaim_overflow=True`, it
uses GUBID library 68 operation 6 to remove staged chain images and release
their allocation bits on the private copy, including chains spanning bitmap
ranges. It does not merge leaves or
validate table or graph semantics. The same lock, commit and failure rules
apply as for inline insertion; reservations must be complete and accurate.

`stage_rooted_bitmap_overflow` inserts or replaces a value using a bounded
caller-selected chain of free pages, in caller-specified order. GUBID library
68 operation 5 encodes and claims the overflow pages in the private set. It may
optionally reclaim the old overflow chain first, allowing those pages to be
reused. It validates rooted ownership before and after the private staged
edit, but does not choose pages, split leaves, resize, commit, or validate
table and graph semantics. The same lock, reservation, failure and recovery
rules apply as for the inline helper.

`split_rooted_bitmap_leaf` splits the routed leaf at a caller-selected pivot
using a caller-selected free page, preserving its tagged values and overflow
references. It stages the root, old leaf, new leaf and allocation bitmap on a
private copy and validates final ownership. Either resulting leaf may be empty;
the root has a fixed number of routing entries. This primitive does not select
the pivot, insert a value, rebalance, resize, commit, or validate graph
semantics; the caller can retry an insertion separately in the same write set.

`plan_rooted_bitmap_pages` validates the rooted view in Python and uses library
64 operation 9 to select lowest free pages through temporary claims on a
GUBID-managed write-set copy, with workspaces managed in GUBID. It does not reserve pages in the original set or anticipate reclamation,
and requires enough write-set capacity and staged-page and ownership budget
for those temporary claims. It fails if insufficient free pages exist or a
candidate already has a staged image. Keep the same exclusive lock, cache
and write set stable between planning and actual claims; otherwise the result
is stale.

`stage_rooted_bitmap_overflow_auto` composes free-page planning and overflow
staging while the caller maintains that lock and view. It returns the insert
result and selected page IDs, and leaves the write set unchanged on failures
before the final private-copy replacement. Planning uses only currently free
pages and the current ownership budget even when old overflow pages will be
reclaimed, so it may fail where a caller-planned replacement could succeed.
It does not split a full leaf, resize, commit, or validate graph semantics.

`stage_rooted_bitmap_overflow_auto_split` adds a private-copy split-and-retry
when the overflow envelope does not fit the routed leaf. It returns
`(inserted, overflow_page_ids, new_leaf)`, with zero for `new_leaf` if no
split was needed. It chooses a size-aware legal pivot and plans all required
pages together before staging the split and chain. Planning considers only
currently free pages, even if an old chain will be reclaimed. Failures before
final replacement leave the original set unchanged; cache state may change.
Discard the set after an unexpected replacement failure. The caller maintains
the exclusive lock, view and reservations, validates graph semantics, and
commits separately. It cannot grow the file or split a full root; repeated
validation and copying are not performance-qualified.

`merge_rooted_bitmap_leaves` merges the leaf selected by a caller-supplied key
with its right neighbor if their records fit, then releases the right page on
a private write-set copy. Tagged values and overflow references are retained;
rooted ownership is checked before and after the edit. The caller chooses the
neighbor, coordinates deletion or other changes, validates graph semantics and
commits separately. It does not automatically rebalance or resize.

`release_rooted_bitmap_tree` inventories one specified staged tree, removes its
root-directory entry, and reclaims its root, leaf and overflow pages on a
private write-set copy. It requires at least one tree to remain, validates the
resulting rooted ownership and uses explicit page, owner and write-set
budgets. The caller must retire all references and validate table and graph
semantics before committing. A pre-replacement failure leaves the original set
unchanged, though cache may change; discard it after an unexpected replacement
failure. This does not provide general tree editing or graph-aware deletion.

Source library 69 encodes a provisional, checksummed page of bitmap range
descriptors. Import with `gubid stdlib-source DB 69` and provide library 61
and its transitive dependencies when building. The 4096-byte page contains
magic `GUBIDBD1`, an unsigned little-endian descriptor count at byte 8, an
optional next-page ID at byte 16, a zero reserved field at byte 24, up to 126
32-byte library 60 descriptors from byte 32, zero padding and the library 9
checksum in the last four bytes. A next-page ID is zero or between 2 and
`MAX_PAGES - 1`. The checksum detects some accidental corruption; it is not
authentication. The representation is provisional and is not yet a catalog
format or compatibility promise.

| ID | Parameters | Result |
| --- | --- | --- |
| 1 | page, sequence, descriptor scratch, bitmap-ID vector, next page | descriptor count |
| 2 | page, sequence output, descriptor scratch, bitmap-ID vector | next page ID |
| 3 | page | descriptor count for sizing; validates the envelope, not descriptors |

The sequence buffer has exactly 32 bytes per descriptor, scratch is exactly
32 bytes and the vector has one element per descriptor. The three byte handles
must be distinct; numeric handles use a separate registry. Encoding validates
the whole local sequence before modifying the page; scratch and vector may
change on failure. Decoding validates the envelope and then the local
sequence; discard output and scratch after any failure. Operation 3 checks the
checksum, magic, count, next ID, reserved field and padding but does not
validate descriptor contents.

This codec neither traverses nor writes a chain. A caller must check page
bounds, cycles and ownership, concatenate and globally validate all sequences,
establish full coverage and bitmap allocation, and atomically stage any
updates. Locally valid pages can have overlapping ranges or repeated bitmap
IDs across pages. No catalog, resize, graph or crash-durability guarantee is
provided; SQLite remains authoritative.

`stage_bitmap_directory` validates a complete descriptor sequence, partitions
it into nonempty pages (at most 126 descriptors each), and stages the sorted
caller-supplied page IDs in one library 18 atomic batch. Explicit page and
range limits bound the batch; its result counts newly staged pages. The caller
must choose and allocate the directory pages, maintain the authoritative head
reference, remove or release obsolete pages, and validate final ownership
and references before commit. This does not claim pages, resize the file or
modify the catalog. Input or batch validation failure leaves the write set
unchanged; scratch and cache may change.

`claim_and_stage_bitmap_directory` composes library 64's private batch claims and
directory staging on a private copy of the active write set, then replaces
the original set only after all steps succeed. Its descriptor sequence must
describe the existing staged bitmap layout. Page IDs must be free, ordered,
and not already staged. Explicit page, range and write-set byte limits apply.
The helper does not establish a directory head, release old pages, resize,
validate roots or references, or commit; the caller must coordinate those
steps. Validation and staging failures before replacement leave the original
write set unchanged, although cache state may change. Discard the write set
after an unexpected failure during the final replacement. Each claim repeats
bitmap-range validation and uses a private staging copy; it is not
performance-qualified.

`release_bitmap_directory` discovers a complete old chain, removes any of its
staged page images and stages bitmap releases on a private write-set copy.
Only after all releases succeed does it replace the original set. It uses
explicit page, range and write-set byte limits and returns the number of
released directory pages. The caller must first retire every reference to the
old chain and then validate the new directory, remaining ownership and graph
semantics before commit. Failures before replacement leave the original set
unchanged; cache may change. Discard the set after an unexpected replacement
failure. This does not update a catalog head or guarantee crash durability.

`gubid.native_bitmap_directory.read_bitmap_directory` reads a bounded
staged-or-original chain using libraries 18, 61 and 69. It checks page bounds
and cycles, enforces caller-supplied positive page and range limits, validates
each page and the concatenated sequence, and returns descriptor bytes and
ordered directory page IDs. Temporary native buffers and vectors are released.
The caller must hold the file lock and keep the cache and write set stable;
the helper may update cache state and holds the returned descriptors in Python
memory. Limits bound directory page and descriptor counts, not elapsed time or
all runtime memory. It does not check complete file coverage, bitmap bits,
ownership of the directory pages, graph semantics or commit any pages.
An integration test supplies the returned directory IDs as library 68's other
ordinary-page inventory, rejects an omitted directory page, then journals and
reopens the staged directory and trees on POSIX. This is a caller-coordinated
prototype, not an integrated catalog or crash-durability qualification.
`validate_bitmap_directory` composes that reader with library 68 operation 1,
automatically including every discovered directory page in the supplied
ordinary-page reservations. It allocates and releases its workspaces and
requires explicit limits for directory pages, ranges, physical file pages and
ordinary owners. These limits do not bound elapsed time or all memory. The
caller still supplies complete roots and other reservations, independently
validates graph references and keeps the locked view stable. It does not
commit or reserve anything, so results do not guarantee a later commit.
`commit_bitmap_directory` uses the same workspace and directory discovery with
library 68 operation 2, sizing the journal buffers under a separate
`max_staged_pages` limit. The caller supplies and retains the locked journal
and its trusted directory and names. It returns the committed staged-page
count. Native operation errors are reported as `BitmapDirectoryCommitError`,
including the exact journal name; inspect and recover that journal as needed
before further access. A failed native commit may have changed the file,
cache or write set, even when it reports an error. Empty sets commit without
publishing a journal. Windows publication remains fail-closed. Neither helper
establishes complete roots, reservations or graph semantics, and neither
integrates this layout into the existing catalog.

## Experimental multi-bitmap transaction validation

Source library 68 combines staged restricted-tree inventory, multi-bitmap
ownership checking, the fixed-size library 18 journal commit and a separate
private inline-value staging primitive.
Import with `gubid stdlib-source DB 68` and provide the transitive manifests for
libraries 7, 9, 11, 13, 14, 18, 20, 23, 27, 28, 32, 36, 39, 64, 66 and 67
when building.

| ID | Parameters | Result |
| --- | --- | --- |
| 1 | write set, roots, root scratch, leaf scratch, overflow scratch, markers, sequence, descriptor scratch, bitmap IDs, bitmap scratch, tree IDs, other IDs, inventory, owners | number of ordinary pages |
| 2 | same parameters, journal file, transaction ID, commit page, indexes, images, directory, database name, temporary name, published name | committed staged-page count |
| 3 | private write set, root page ID, key, value, root scratch, leaf scratch, leaf workspace, envelope scratch | insertion flag, or -1 on leaf bounds failure |
| 4 | private write set, root page ID, key, root scratch, leaf scratch | deletion flag |
| 5 | private write set, sequence, descriptor scratch, bitmap IDs, verify scratch, value, packed page IDs, overflow, bitmap, target, indexes, images | number of overflow pages staged |
| 6 | private write set, sequence, descriptor scratch, bitmap IDs, verify scratch, first page, page limit, overflow, bitmap, target, indexes, images, markers | number of overflow pages retired |
| 7 | private write set, node root page ID, node ID, node record, root scratch, leaf scratch, leaf workspace, envelope scratch | insertion flag, or -1 on leaf bounds failure |
| 8 | private write set, edge root page ID, physical key, edge record, root scratch, leaf scratch, leaf workspace, envelope scratch, physical edge table | insertion flag, or -1 on leaf bounds failure |
| 9 | private write set, sequence, descriptor scratch, bitmap IDs, verify scratch, node record, packed page IDs, overflow, bitmap, target, indexes, images | number of overflow pages staged |
| 10 | private write set, catalog root page ID, key, record, root scratch, leaf scratch, leaf workspace, envelope scratch, table ID | insertion flag, or -1 on leaf bounds failure |
| 11 | private write set, sequence, descriptor scratch, bitmap IDs, verify scratch, constant record, packed page IDs, overflow, bitmap, target, indexes, images, table ID | number of overflow pages staged |
| 12 | table count, table ID, key, record | zero after successful canonical record validation |
| 13 | private write set, positive/negative/special roots, edge ID, source, target, kind, position, record, root scratch, leaf scratch, leaf workspace, envelope scratch | insertion flag, or -1 on leaf bounds failure |
| 14 | private write set, node root, node ID, kind, activation, intention buffer, offset, length, record, root scratch, leaf scratch, leaf workspace, envelope scratch, table count | insertion flag, or -1 on leaf bounds failure |
| 15 | private write set, sequence, descriptor scratch, bitmap IDs, verify scratch, kind, activation, intention buffer, offset, length, record, packed page IDs, overflow, bitmap, target, indexes, images, table count | number of overflow pages staged |
| 16 | private write set, positive/negative/special roots, edge ID, root scratch, leaf scratch | deletion flag |
| 17 | packed physical edge records, packed primary rows, record scratch | number of edge records extracted |
| 18 | write set, edge root, table, record limit, mode, output offset, output, root, leaf, overflow, two envelope workspaces, record scratch | number of edge records scanned |
| 19 | write set, three edge roots, total limit, mode, physical output, primary output, root, leaf, overflow, two envelope workspaces, record scratch | number of edge records scanned |
| 20 | write set, node root, packed physical edges, node root scratch, node leaf scratch, edge record scratch | number of edges with present required endpoints |
| 21 | write set, node root, reference root, record limit, node root/leaf scratch, reference root/leaf scratch | number of node-keyed references checked |
| 22 | write set, node root, reference root, record limit, value byte limit, required kind, node root/leaf scratch, reference root/leaf scratch, overflow scratch | number of matching node kinds |
| 23 | write set, node root, metadata root, node root/leaf scratch, metadata root/leaf scratch, overflow, two envelope workspaces, metadata record scratch | entry presence flag |
| 24 | packed physical edges, edge record scratch, cycle workspace | number of edges checked |
| 25 | write set, export root, record limit, mode, numeric IDs, root/leaf/overflow scratch, two envelope workspaces, export record scratch | number of non-null external IDs |
| 26 | write set, catalog root, table count, table ID, record limit, value byte limit, root/leaf/overflow scratch | number of canonical records scanned |

Use library 67 operation 1 to size the tree IDs vector. Other IDs lists all
other reserved ordinary pages. Inventory must have exactly the combined tree
and other ID count; owners must have that count plus the number of bitmap
ranges, and bitmap IDs must have one element per range. All five numeric
vectors must be distinct. All byte handles, including the borrowed cache,
write set and commit buffers, must be pairwise distinct; numeric handles
belong to a separate registry. Workspace sizes and all locking, cache,
write-set and journal requirements of libraries 18, 66 and 67 still apply.

Operations 1 and 2 validate the supplied trees and allocation ownership before
operation 2 attempts its commit. Validation can change scratch, output
vectors and cache, even on failure; roots, sequence, other IDs, file and write
set are unchanged. Discard scratch outputs after an error. Once commit begins,
the file, cache and write set may change even if it fails; library 18's
trusted-directory and exact-journal recovery rules and uncertain-outcome
handling apply. Windows journal publication remains fail-closed.

Operation 3 routes a key, encodes the inline value and stages its leaf. The
value, root, leaf, work, envelope, write set and cache buffers must be distinct.
The envelope is exactly 32 bytes longer than the value; root, leaf and work
buffers are 4096 bytes. A leaf bounds failure returns -1 without staging the
leaf, preserving the caller's ability to compact or split; other failures raise.
Scratch may change even on failure. The caller must validate ownership,
coordinate reclamation of any previous overflow value, and discard the private
write set on failure. Operation 3 does not check graph semantics or commit.
Operation 4 routes and deletes a key, staging its leaf only when found. Its
root, leaf, write set and cache buffers must be distinct; the same ownership,
overflow-reclamation, private-set and graph-semantics limitations apply.
Operation 5 encodes the supplied nonempty value into 4060-byte fragments and
claims the packed page IDs in chain order. The page count must exactly match
the value length. All byte handles, including the borrowed cache, must be
distinct. The caller must establish that pages are free and unreserved, update
the owning record and discard the private set on failure; earlier pages may
already be staged. It does not reclaim an old chain, prove ownership or commit.
Operation 6 follows a bounded retired overflow chain, detects cycles with a
scratch marker byte per file page, removes staged images and releases pages.
The caller must first retire every reference and establish ownership. On
failure, discard the private set; earlier pages may already be released.
Operation 7 validates a canonical node record with library 27 before invoking
operation 3. Inline node puts through the rooted catalog-edit helper use it;
it does not resolve
references or establish graph semantics. Operation 9 validates a node record
before invoking operation 5 to stage its overflow pages; rooted catalog edits
use it for larger node records.
Operation 8 validates an edge record and checks that its signed ID matches
the physical key in table 3, 8 or 9 before invoking operation 3. Inline signed
edge puts through the rooted catalog-edit helper use it. It does not validate
endpoints, indexes, ownership or graph-wide semantics.
Operation 10 validates inline metadata, integer, text, bytes, export and
import records for their selected table before invoking operation 3. Rooted
catalog edits use it for these inline puts; cross-record references and graph
semantics remain separately validated.
Operation 11 validates overflow text or byte constant records before invoking
operation 5. Rooted catalog edits use it for those records; ownership,
references and final graph semantics remain separate.
Operation 12 checks a record and its physical key for a nine- or ten-table
catalog without modifying the record. It rejects byte constants and byte
constant nodes in nine-table catalogs, checks signed-edge key mapping, and
enforces positive present export IDs. Rooted catalog-edit preflight uses it;
it does not establish ownership, cross-record references or graph semantics.
Operation 13 encodes the supplied edge fields with library 27, selects the
positive, negative or special tree and physical key, then stages the inline
record. All byte handles, including the borrowed cache, must be distinct; the
record and envelope workspaces are 56 and 88 bytes. The caller supplies the
correct roots, proves ownership, reclaims any previous overflow value and
maintains references and both adjacency indexes. Discard the private set
after a failure; this primitive neither splits nor commits.
Operation 14 validates the intention's UTF-8 slice and activation, encodes a
node and stages its inline record. It rejects nonpositive node IDs, invalid
table counts and byte-constant nodes in nine-table catalogs. All byte handles,
including the intention source and borrowed cache, must be distinct; the
record workspace is 32 bytes longer than the intention and the envelope is
32 bytes longer than the record. The caller still establishes ownership,
reclaims previous overflow values and validates references and semantics.
Discard the private set after failure; this primitive neither splits nor commits.
Operation 15 validates and encodes node fields before staging a caller-supplied
overflow chain. Its input, record, cache and byte workspaces must be distinct.
The caller proves pages free and unreserved, supplies the stable bitmap
descriptors and separately updates the owning record and validates graph
references. A failure can leave partial claims in the private set: discard it.
Operation 16 selects the signed edge's tree and physical key and deletes it
on the private set. Missing IDs return zero without staging a leaf. The caller
establishes ownership, reclaims any old overflow value, and updates indexes
and references separately; discard the private set after failure.
Operation 17 validates packed physical edge records and extracts the source,
target, position and ID fields into library 77's 40-byte primary rows. Each
72-byte input entry contains a 63-bit little-endian table ID and physical key,
followed by a 56-byte edge record. The input, output and 56-byte record
workspace must be distinct; discard output and workspace on failure. This
checks the record and key mapping, not references or index membership.
Operation 18 counts or collects records from a caller-selected staged edge
tree, validating each edge and physical key and supporting inline and
overflow values. Count mode requires an empty output; collection writes
72-byte entries starting at the requested entry offset. All byte handles,
including the borrowed cache, must be distinct. The caller supplies the
correct owned root, keeps the exclusive view stable across count and
collection, and separately validates ownership, references and indexes.
Output and scratch must be discarded on failure.
Operation 19 composes operations 18 and 17 across the positive, negative and
special edge trees. Count mode requires distinct empty output buffers;
collection requires exact 72- and 40-byte-per-edge outputs. The same
ownership, stable-view and failure rules apply, including across both passes.
Operation 20 validates each supplied physical edge and checks its nonzero
source and required target against the caller-validated node tree; source zero
is allowed only for a canonical root edge. It requires the caller to establish
tree ownership and completeness and to keep the view and input stable.
It changes only scratch and cache, not the write set or input. Rooted catalog
adjacency validation invokes it after collecting staged edge records, in
addition to the existing SQLite-backed catalog validation. It does not check
other references, graph semantics or index parity by itself.
Operation 21 scans a caller-validated node-keyed tree and checks every key
against the caller-validated node tree, subject to a record limit. It does not
read reference values, check node kinds or validate ownership. Rooted catalog
validation applies it to constants, exports and imports after the existing
SQLite-backed validator. The exclusive view must remain stable; scratch and
cache may change, but the write set does not.
Operation 22 first checks references with operation 21, then reads each
referenced inline or overflow node record within the supplied byte limit and
checks its kind. Scoped temporary buffers are released on error. Rooted catalog
validation uses it for integer, text and byte constants; exports and imports
continue to use operation 21. It does not replace SQLite-backed validation,
prove ownership or check other graph semantics.
Operation 23 reads metadata key 1 from a caller-validated tree, validates its
inline or overflow record, and checks a present entry ID against the
caller-validated node tree. It returns zero for an absent entry and one for a
valid present entry. Rooted catalog validation calls it after SQLite-backed
validation; it does not establish that no other metadata records exist, prove
ownership, or verify executable semantics. Scratch and cache may change, but
the stable write set does not.
Operation 24 checks canonical physical edges for containment cycles using a
34-byte-per-edge workspace and repeated scans. Root edges and non-containment
edges do not create containment dependencies. The caller must supply the
complete edge list and independently validate endpoint references and
ownership. Rooted catalog validation calls it after scanning all three
signed-edge partitions and checking endpoints; indexed adjacency validation
also checks the edge list used for parity. SQLite-backed graph validation
remains in place. Input is unchanged; scratch must be discarded on failure.
This repeated-scan algorithm is not performance-qualified.
Operation 25 scans a caller-validated public-export tree, validating inline
or overflow records and counting non-null external IDs. Collection requires an
exactly sized numeric vector, which it sorts to reject duplicate IDs; multiple
null IDs are permitted. Count mode does not check uniqueness. Rooted catalog
validation runs both passes after SQLite-backed validation. The view must stay
stable; caller establishes ownership and node references, and discards scratch
and vector on failure. The write set is unchanged.
Operation 26 scans a caller-validated rooted catalog tree, reads bounded inline
or overflow values, and validates each physical key and record with operation
12. Scoped record buffers are released on error.
The caller supplies stable, owned trees and separately checks cross-record
references and semantics; scratch and cache may change but the write set does
not. Repeated validation and allocation are not performance-qualified.
Operation 27 additionally bounds and reports cumulative record bytes in a
distinct eight-byte output. Operation 28 also bounds and reports the logical
leaf footprint used by SQLite migration preflight: 56 bytes per record plus
its length when at most 4008 bytes, regardless of its physical storage. Rooted
catalog validation uses operation 45 to apply operation 28 across all required
tables with global record and byte budgets, enforces the per-tree reference
routing capacity and compares record counts and bytes with the SQLite scan.
This footprint is a reference-model lower-bound calculation, not a measurement
of actual allocated pages or a performance guarantee.
Operation 45 requires a caller-validated directory and owned stable trees; it
does not validate their mapping, ownership, cross-record references or graph
semantics. Discard its outputs and scratch on failure.
Operation 46 stages a new inline integer-constant node and its integer value
as two records on a disposable private write set. Both records must be new;
discard the entire set on any error, including a full leaf or a later failed
insert. The caller establishes ownership and budgets, and validates final graph
semantics; the operation does not allocate, split, update indexes or commit.
`stage_rooted_bitmap_integer_node` wraps operation 46 in a private-copy staging
boundary with initial and final SQLite-backed draft catalog validation and a
staged-page limit. It is an experimental single-node interface, not the
general graph-batch path or a durable publication operation.
Operation 47 similarly stages a new inline text or byte-constant node and
its value. Text must be valid UTF-8; byte constants require a ten-table
catalog. It has the same private-set discard, ownership, budget, graph
validation, split and publication limitations as operation 46.
`stage_rooted_bitmap_constant_node` supplies the same private-copy and
SQLite-backed draft-validation boundary for operation 47 as the integer
wrapper provides for operation 46.
`stage_rooted_bitmap_node` uses operation 14 with that boundary to create a
non-constant node; constant kinds use the separate node-and-value interfaces.
All three interfaces require a new node ID and do not split or publish.
`stage_rooted_bitmap_edge` stages a new signed-ID edge with operation 13,
checking the initial and final SQLite-backed draft catalogs on a private copy.
It supports only unindexed catalogs with no external page reservations:
ownership validation must account for every allocated page through the rooted
catalog. It does not update adjacency indexes, split leaves or publish.
`stage_rooted_bitmap_create_batch` stages explicit-ID node, integer,
text/byte constant and edge creations on a private copy for the same unindexed,
no-external-reservations case. It stages nodes before edges, allowing an edge
to refer to a node appearing later in the input. Python encodes and packs the
logical node, constant and edge fields; GUBID operation 63 composes operations
60–62 and 58 to encode and stage them.
SQLite draft validation runs initially and after the full batch.
A failure discards the batch; no aliases, split, allocation,
indexed updates or commit are provided. The operation bound does not bound
the cost of repeated whole-catalog validation.
`stage_rooted_bitmap_create_batch_gubid_draft` uses the same private-copy
staging and GUBID operation 64 to experimentally validate initial and final
draft views around creation without SQLite. Python checks rooted ownership
and table mapping before and after the operation.
It remains unqualified and does not authorize publication or a database
switch; the SQLite-backed interface and publication checks are unchanged.
`stage_rooted_bitmap_catalog_edits_gubid_draft` experimentally stages ordered
physical catalog puts and deletes on a private copy without SQLite, checking
the initial and final draft with the GUBID validator. Python coordinates
each edit, allocation and ownership checks. It supports overflow records but
requires an unindexed catalog with no external reservations. It does not
provide logical graph edits, executable validation, publication or approval
to switch databases; the SQLite-backed path remains authoritative.
Library 68 operation 65 stages an ordered packed stream of physical inline
catalog puts and deletes on a disposable private set. It validates each put,
returns one result per edit, enforces edit, value and staged-page limits, and
rejects edits of overflow-backed values. It cannot allocate, split, reclaim
overflow, validate ownership or validate the full draft graph. Callers must
validate the initial and final views and discard the private set on failure.
Operation 66 composes operation 65 with initial and final GUBID draft checks
and scoped scratch. `stage_rooted_bitmap_inline_catalog_edits_gubid_draft`
packs physical edits and validates unindexed rooted ownership and table mapping
before and after that operation on a private copy. It rejects overflow-backed
edits and does not split, allocate, publish or authorize a database switch.
The general catalog edit interfaces retain their existing behavior.
Library 68 operation 67 plans explicit node, signed-edge, export and import
removals as physical deletes and invokes operation 66. It removes a node's
constant records, rejects missing targets and reserved node IDs, and validates
the whole final draft. `stage_rooted_bitmap_remove_batch_gubid_draft` packs
logical IDs and checks ownership and table mapping in Python; it returns node,
edge and combined binding counts. Referencing edges and bindings can be removed
in the same batch. The unindexed, inline-only, no-publication restrictions apply.
Library 68 operation 68 encodes full logical edge updates and stages them with
draft checks. Operation 69 checks that each edge exists and simulates prior
updates to reject source-position collisions in sequence; endpoint existence
is checked on the final draft, allowing transient missing endpoints. It
scans the bounded edge view and may take work proportional to edges times
updates. Operation 70 resolves ordered partial updates in GUBID against a
bounded staged edge view, then invokes operation 68. The experimental
`stage_rooted_bitmap_edge_updates_gubid_draft` and
`stage_rooted_bitmap_partial_edge_updates_gubid_draft` interfaces pack fields
and check ownership and table mapping in Python. They are unindexed and
inline-only and do not authorize publication or a switch.
Operation 71 stages ordered node intention and activation updates against
existing inline records, preserving their other fields and validating the
initial and final drafts. `stage_rooted_bitmap_node_updates_gubid_draft`
packs updates and checks ownership and table mapping in Python. It bounds
operation count and cumulative intention bytes, rejects overflow-backed nodes
and indexed catalogs, and cannot allocate, split or publish. It is an
experimental interface, not an authorization to switch away from SQLite.
Library 68 operation 73 stages ordered integer, text and byte constant fields
and checks the initial and final drafts. Operation 74 resolves string constant
node kinds, including overflow-backed nodes, and operation 75 decodes bounded
hexadecimal byte values. Operation 76 composes kind resolution, hex decoding,
encoding, staging and draft validation for ordered logical constant updates.
The experimental `stage_rooted_bitmap_constant_updates_gubid_draft` packs
fields in Python without SQLite; GUBID checks integer node kinds in the final
draft. Operation 76 allocates a planning buffer proportional to its input
length, which it bounds using the operation and encoded-byte limits.
Its update-byte limit counts encoded records, including headers. It is an
unindexed, inline-only path and cannot allocate, split, reclaim overflow or
publish.
Library 68 operation 72 resolves ordered entry and library-ID updates and
stages metadata with initial and final draft checks.
`stage_rooted_bitmap_metadata_updates_gubid_draft` packs fields and checks
ownership and table mapping in Python without SQLite.
References may be temporarily absent, but the final entry must exist. The
unindexed, inline-only, no-publication restrictions apply.
Library 68 operation 77 composes the independent node, constant and metadata
property groups, preserves order within each family and enforces a shared
operation limit. Operation 78 accepts one input-ordered stream, checks each
entry and groups the families in exact-sized, scoped buffers before invoking
operation 77. Group buffers together use the packed payload size, excluding
entry headers; callers must keep the source stable during both passes.
`stage_rooted_bitmap_property_batch_gubid_draft` packs fields
in Python and invokes operation 78 on one private copy. It can combine
transient metadata references with other property changes, but does not
support graph creation, removal or edge mutations. The same experimental
restrictions apply.
Operation 79 composes this property planner with ordered partial edge updates
under one shared operation limit. `stage_rooted_bitmap_graph_updates_gubid_draft`
packs input fields in Python; operation 80 checks and groups the input-ordered
stream in GUBID before operation 79 stages and validates the private draft.
It preserves
order within each family, not a global intermediate graph state. The same
ownership, inline-only, unindexed and non-publication restrictions apply.
Operation 81 composes the mixed update planner with a subsequent removal
phase under one shared count limit.
`stage_rooted_bitmap_updates_and_removals_gubid_draft` accepts these as
separate phases: the updated intermediate draft and the final post-removal
draft must both validate. It is not an arbitrary interleaved graph batch and
inherits the same restrictions.
Operation 82 adds a preceding explicit-ID creation phase, with nodes staged
before edges, then updates and removals. Each intermediate draft must validate;
Operation 83 groups a single bounded creation stream into node and edge
streams before invoking operation 82. The caller must keep it stable during
both passes. `stage_rooted_bitmap_create_edit_remove_gubid_draft` packs the
separate phases and checks ownership and table mapping in Python. Its update-byte limits apply
to updates, while creation records are bounded individually by the value and
inline limits. This is not a general ordered graph transaction.
Operation 84 routes and compacts a caller-owned leaf on a disposable write
set under a staged-page limit. Python still validates rooted ownership and
coordinates the private copy; this does not split, allocate, validate graph
semantics or publish.
Operation 85 optionally compacts bounded caller-selected `(table, key)` leaves
before operation 83's graph phases. The Python wrapper validates ownership and
table mapping and stages everything on a private copy. Compaction entries
have a separate limit and are not counted as graph operations. The caller must
select the leaves; compaction does not ensure a later insertion fits. On
failure the private set and outputs must be discarded. This remains unindexed,
inline-only and non-publishing.
Operation 86 validates the optional catalog-record type and attempts an inline
insertion, then reloads and compacts its routed leaf and retries if the first
attempt does not fit. It stages the compacted leaf only after a successful
retry. `stage_rooted_bitmap_inline_compact` uses it on a Python-owned private
copy; Python still checks ownership, coordinates overflow reclamation and
validates the resulting directory. Failure must discard the private set.
Compaction does not guarantee fit, split a leaf, allocate or publish.
Operation 87 scans a stable, framed creation stream to compact each node,
constant and signed-edge target leaf before invoking operation 83. The
`auto_compact_creations` wrapper option selects this path instead of explicit
compaction pairs. Its separate compaction limit counts each target, including
duplicate leaves; graph operation counts exclude them. It does not derive
targets for updates or removals, guarantee fit or split leaves. Inputs must
remain stable, and the private write set and outputs must be discarded on
failure. Ownership and mapping remain Python responsibilities. Both the
create-only and create/edit/remove draft wrappers expose this opt-in path;
their default paths remain unchanged.
Operation 88 scans an update-only stream and compacts its node, metadata,
constant and signed-edge target leaves before operation 80. Text versus byte
constant targets are resolved from the existing node in GUBID. The update
wrapper exposes this as an opt-in; its independent compaction limit counts
every update, including duplicate targets. It does not cover updates following
creations in operation 87, guarantee fit or split. The caller must keep inputs
stable and discard the private set and output on failure.
Operation 89 applies the same bounded update-target planning before an update
phase followed by a removal phase. Its wrapper is opt-in; the intermediate and
final drafts must each validate. Removal operations do not consume the separate
compaction limit, and neither phase gains splitting or publication.
Operation 90 compacts creation targets, stages and validates creations, then
resolves and compacts update targets against that created draft before updates
and removals. The opt-in wrapper takes separate creation and update
compaction limits. The limits count targets
including duplicates, independently of the shared logical-operation limit.
Caller-owned private state and outputs must be discarded on failure; this
remains inline-only, unindexed and non-publishing.
Operation 91 supports update-target compaction independently of automatic
creation compaction, optionally preceded by caller-selected leaf compactions.
Creation is staged and validated before update targets are resolved; selected
and update compactions use separate limits.
Operation 92 optionally retries an inline replacement after removing the old
map record from a private leaf image and compacting it. It stages that image
only when the new value fits, and returns replacement status rather than
insertion status. The map slot can change; callers must not depend on its
identity. `stage_rooted_bitmap_inline_compact` and
`stage_rooted_bitmap_inline_auto` expose this through the
`reclaim_replaced_inline` opt-in, separate from overflow-page reclamation.
Python coordinates any requested overflow reclamation and verifies ownership.
Failure requires discarding the private set; no split or publication occurs.
Operation 93 applies that replacement retry within an ordered node intention
and activation update stream. The node-update draft wrapper exposes it with
`reclaim_replaced_inline`, disabled by default. Each update sees preceding
updates, including repeated growth of one node. The same ownership, validation
and private-discard requirements apply; overflow-backed node updates, splits,
indexes and publication remain unsupported.
Operations 94 and 95 apply the same opt-in retry to ordered physical and
logical constant updates. Logical string kinds and hexadecimal byte inputs
are resolved in GUBID; the constant-update draft wrapper enables retries with
`reclaim_replaced_inline`, disabled by default. This applies only to inline
records, can change map slots, and does not reclaim overflow pages, split
leaves, update indexes or publish. Callers must discard failed private drafts.
Operations 96 and 97 compose node and constant replacement retries with
independently ordered property groups and mixed property batches. The property
batch wrapper exposes the same default-off `reclaim_replaced_inline` flag.
Operations 98–100 compose the same retry with independent partial edge
updates, optionally preceded by automatic update-target compaction. The graph
update wrapper exposes `reclaim_replaced_inline`, independently of its
precompaction option and limit. Operations 101–102 add a subsequent removal
phase, and their wrapper exposes the same flag with or without update-target
precompaction. Operations 103–108 compose the retry across the creation,
update and removal phases, including selected or automatic creation
precompaction and automatic update precompaction. The create/edit/remove
wrapper exposes the same default-off flag. Each phase must still validate
independently, and private-failure requirements remain unchanged.
Operations 109–110 optionally read an existing overflow-backed node, stage
an inline replacement, and then retire its old overflow chain using the
caller-validated bitmap descriptor sequence. The node-update draft wrapper
exposes `reclaim_overflow`, disabled by default and independent of
`reclaim_replaced_inline`. The replacement must fit inline; an activation-only
edit cannot preserve an intention that is too large to fit. Retirement and
all updates occur on a private draft, discarded on any failure. This does not
allocate new overflow pages, split, maintain indexes or publish.
Operations 111–114 similarly stage inline integer, text or byte replacements
before retiring old overflow constant chains. The standalone constant-update
wrapper offers separate default-off `reclaim_overflow` and compacted
replacement flags. The same ownership, bounded retirement and private-draft
requirements apply; this does not allocate new overflow values, split,
maintain indexes or publish.
Operations 115–118 compose those node and constant retirements with grouped
property updates. The property draft wrapper exposes the same default-off
`reclaim_overflow` flag, independently of compacted replacement. Each group
validates its draft; a later failure requires discarding the private set.
Operations 119–124 compose overflow retirement with mixed graph updates and
optional automatic update-target compaction. The graph-update draft wrapper
exposes the same independent default-off flag. Partial edge updates and
property groups still require final catalog validation, and a failure
requires discarding the private draft. Operations 125–128 combine overflow-aware graph
updates with a subsequent, separately validated removal phase, optionally
precompacting update targets. Their wrapper exposes the same independent
default-off flag. Operations 129–132 extend retirement to the creation,
update and removal phases. The create/update/remove wrapper exposes the flag
independently of compacted replacement. Operations 133–140 combine those
phases with selected or automatic creation-target compactions and optional
automatic update-target compactions, preserving their independent limits.
Replacements must fit inline, and these operations do not allocate overflow
pages, split leaves, maintain indexes or publish.
Operation 141 independently plans currently free pages in GUBID, encodes a
node's fields, stages its new overflow chain and links its reference into a
caller-owned tree on a disposable draft. It bounds page selection and staged
pages and cleans up its workspaces; the caller must prove ownership and
reservations, retire any replaced chain, validate graph semantics and discard
the draft on failure or a minus-one fit result. It cannot split, resize or
publish.
Operations 142–145 add ordered node updates that can allocate new overflow
chains. The node-update wrapper exposes `allocate_overflow`, disabled by
default and independent of `reclaim_overflow` and inline-replacement
compaction. Without reclamation, updates to old overflow-backed nodes still
fail. Planning uses currently free pages before retiring an old chain and can
fail under free-page or staged-page limits; repeated updates can reuse pages
retired by an earlier update. The caller must discard failed private drafts.
This path does not split, resize, update indexes or publish.
Operation 146 likewise plans, encodes and links newly allocated overflow text
or byte constants. Its caller must prove ownership and reservations, retire
any replaced old chain, validate graph semantics and discard the draft on
failure or a minus-one fit result. Operations 147–154 add physical and
logical constant updates with independently opt-in overflow allocation,
retirement and inline replacement compaction. The constant-update wrapper
exposes `allocate_overflow`, disabled by default. Without reclamation,
updates to old overflow-backed constants still fail. New pages are selected
before an old chain is retired, while later updates may reuse retired pages.
These unindexed drafts do not split, resize or publish.
Operations 155–162 compose allocation with grouped node, constant and metadata
property updates. The property draft wrapper exposes `allocate_overflow`
independently of reclamation and compacted replacement, all defaulting off.
Groups validate independently; Python validates ownership before and after the
private draft and discards it on failure. Free pages are planned before an old
chain is retired. Operations 163–174 extend this allocation to mixed property
and partial-edge updates, including optional bounded target compaction. Their
wrapper exposes the same independent default-off allocation flag. Operations
175–182 compose these updates with a separately validated removal phase,
optionally compacting update targets. The update/removal wrapper exposes the
same independent default-off flag. Those operations reject removal of an
overflow-backed record, including one just allocated by the update phase;
failures discard the whole private draft. Operations 183–190 add a preceding,
separately validated creation phase; creation records still must fit inline.
The three-phase wrapper exposes update allocation independently of replacement
reclamation and compacted replacement, all defaulting off. Operations 191–206
also support selected or automatic creation-target and automatic update-target
compactions with independently bounded limits. No splitting, index maintenance
or publication is performed.
Operations 207–209 add bounded retirement of overflow chains when physical
records are deleted and compose it with draft validation and graph removals.
The physical-edit and standalone graph-removal wrappers expose a default-off
`reclaim_overflow` flag. Physical puts still reject an existing overflow-backed
record. Python validates ownership before and after the private draft, and
failures discard it. Operations 210–225 combine this deletion with separately
validated update/removal phases, including optional update allocation,
replacement-chain retirement and target compaction. The update/removal wrapper
exposes `reclaim_removed_overflow` independently, defaulting off. Operations
226–241 add inline creation before overflow-aware updates and removals. The
three-phase wrapper exposes the same separate default-off removal flag.
Operations 242–245 combine it with selected or automatic target compaction;
three checked runtime flags select existing allocation, replacement-retirement
and compacted-replacement modes without duplicating each compaction body. No
splitting, index maintenance or publication occurs.
The standalone GUBID-draft creation wrapper also offers default-off
`allocate_overflow`. Operation 250 performs the complete creation and
initial/final draft validation directly in GUBID; Python checks ownership
before and after the private draft. After validating the initial draft,
optional operation 251 compacts bounded creation-target leaves before
operation 250 on that same private copy. Optional `allocate_creation_overflow`
on the three-phase wrapper independently enables oversized creations. Operation
252 composes creation, updates and removals in GUBID with runtime-selected
update and removal flags; each phase validates separately. Operation 253
coordinates selected or automatic bounded creation-target compaction and
operation 252 in one call.
Neither path guarantees fit, splits leaves, maintains indexes or publishes.
Operations 246–248 separately stage packed non-constant, integer, text or byte
logical nodes directly in GUBID, allocating overflow pages for oversized
intentions and text/byte values. The caller must validate ownership and graph
semantics and discard the private write set on failure, including duplicate
keys. They do not stage edges or a validated complete creation batch.
Operations 249–250 compose those nodes with logical edges and, respectively,
with separately scoped initial and final draft validation. Record and input
limits still apply; the caller checks ownership, complete mapping and indexes.
Operation 251 inspects bounded ordered creation entries and compacts their
target leaves without staging records or validating graph semantics.
Operation 252 counts bounded logical creations, validates their physical
record count and invokes existing update and removal operations after creation.
Its caller validates ownership and mapping and discards the private set and
outputs on failure.
Operation 253 validates the initial draft before compaction and requires its
caller to keep automatic-compaction targets consistent with the creation
streams; the Python wrapper constructs them from the same operations.
Separate library 78 operation 1 checks ordered entry framing and exact grouped
node/edge stream equality with explicit entry and compared-byte limits. It
does not validate graph semantics. Library 79 operation 1 applies this check
before calling operation 253 for automatic compaction; the Python wrapper
uses library 79 and supplies a byte-work limit. Both libraries are included
in rooted native builds.
Library 79 operation 2 chooses a pivot for a proposed envelope, plans one free
page and stages a rooted leaf split within a staged-page budget. Its caller
establishes complete ownership, mapping and reservations and discards the
private write set and scratch on failure. It does not insert the pending record;
automatic graph-creation splitting remains future work.
`split_rooted_bitmap_leaf_gubid_auto` wraps this primitive with a private copy
and complete rooted ownership checks before and after the split. The caller
still maintains the locked stable view and validates graph semantics.
The inline and overflow auto-split helpers can opt in to this planner with
`gubid_split_planning`; their original planners remain the default. Python
still coordinates the failed insertion, split and retry on a private copy.
Library 79 operation 3 composes inline insertion, compaction, split planning
and retry in GUBID for one new physical record. Callers establish ownership
and discard the private set on failure; this does not stage overflow values or
validate a complete graph batch.
Library 79 operation 4 applies a bounded stream of new physical node,
constant and signed-edge inline records using operation 3. Record count,
aggregate bytes, staged pages and leaf splits are bounded; the caller owns
and validates the complete private graph draft. Overflow allocation, graph
phase coordination, persistent indexes and publication remain outside it.
The experimental logical create-batch wrapper can opt in with
`auto_split_creations` and an explicit `max_splits` budget. Python packs
logical fields and validates the initial and final private graph; GUBID
stages the physical stream. Overflow allocation is separately opt-in, while
separate creation-target precompaction cannot be combined with this mode.
The three-phase draft wrapper can separately opt in to creation splits
with `max_creation_splits`; the split-capable GUBID coordinator stages all
three phases on a private copy. Python packs logical fields and
checks ownership before and after; node-update splitting is separately opt-in, while other
updates, removal splitting and publication remain unsupported.
Library 79 operation 5 probes whether a proposed new envelope fits directly,
after compaction or not at all, using only scratch pages and leaving the write
set unstaged. It rejects existing keys and is a building block for planning
overflow insertion before allocating pages.
Library 79 operation 6 uses that probe to compact or split first, then allocates
and links one oversized node, text constant or byte constant on a disposable
private draft. It enforces staged-page and per-record overflow-page limits;
complete graph semantics, ownership and failure disposal remain caller duties.
Library 79 operation 7 combines inline and overflow insertion for bounded
physical creation streams with per-record overflow and total split budgets.
The caller still validates the complete graph and owns the private draft.
Library 79 operation 8 composes initial graph validation, split-capable
physical creation and the independently validated update/removal phases in
one GUBID call. It counts logical creations from physical node and signed-edge
records and requires each constant-kind node to be followed by its matching
constant; callers still prove ownership and discard failed private drafts.
Library 79 operation 9 stages one existing inline replacement, compacting and
retrying after a bounded split when needed. It can temporarily remove the old
record in the private draft before replanning; a replacement requiring multiple
splits still fails. Ownership, old overflow reclamation, graph validation and
disposal of a failed draft remain caller duties; this
primitive does not update indexes, coordinate graph updates or publish.
The experimental `replace_rooted_bitmap_inline_gubid_auto` wrapper adds
private-copy isolation and pre/post ownership validation; it rejects missing
keys and overflow-backed existing values. The existing automatic insertion
and replacement wrapper is unchanged.
Library 79 operation 10 stages an ordered physical replacement stream in one
tree with bounded record count, bytes and leaf splits. It does not validate
whole-graph semantics or handle old overflow chains; a failed batch must be
discarded and indexes and publication remain separate.
The experimental `replace_rooted_bitmap_inline_batch_gubid_auto` wrapper
checks ownership on a private copy and rejects missing or overflow-backed
old values. Repeated keys are processed in order; graph and index validation
remain caller responsibilities.
Library 79 operation 11 resolves ordered logical node intention and activation
updates against the staged node tree and retries inline replacements with
bounded splits. It preserves node kinds and rejects overflow-backed old or
oversized new nodes. The caller validates graph semantics and ownership
before and after and discards the draft on failure; indexes and publication
are unsupported.
The experimental node-update wrapper can opt in to operation 11 with
`auto_split_updates` and `max_splits`. It validates graph and ownership on a
private copy; overflow allocation and reclamation cannot be combined with this
mode. Existing default behavior remains unchanged.
Library 79 operation 12 combines split-aware node updates with the other
independent graph-update families, preserving order within each family and
enforcing a shared operation budget. It validates the initial and final graph
but not ownership or indexes, and does not allocate/reclaim overflow or publish.
The experimental graph-update wrapper exposes operation 12 behind
`auto_split_node_updates`, with private-copy ownership checks. Update
precompaction, compacted replacement of other families and overflow modes
cannot be combined with this option; the default path is unchanged.
Library 79 operation 13 composes split-node graph updates and removals,
validating both phases under one logical operation budget. Callers must still
prove ownership and discard failed private drafts and outputs; indexed
mutations, overflow reclamation and publication remain unsupported.
The experimental update/removal wrapper offers operation 13 via
`auto_split_node_updates` and `max_node_splits`, with pre/post ownership
checks. It excludes graph precompaction and overflow modes; defaults remain
unchanged.
Library 79 operation 14 coordinates split-capable inline/overflow creations,
split-capable inline node updates and validated removals on a disposable
private draft. Creation and node-update splits have separate budgets; the
logical operation budget is shared. Callers prove ownership and discard failed
drafts; update overflow modes, indexes and publication remain unsupported.
The three-phase draft wrapper invokes operation 14 when both creation and node
update splitting are opted in, checking ownership on the private copy.
Creation overflow can be enabled separately; update/removal overflow and
update precompaction cannot be combined with this mode.
Library 79 operation 15 applies a bounded ordered physical replacement stream
across catalog trees, validating each record and sharing one leaf-split budget.
The caller coordinates old overflow reclamation, validates ownership and graph
semantics, and discards a failed private draft. Indexes and publication remain
outside the operation.
The experimental catalog replacement wrapper invokes operation 15 on a private
copy with pre/post ownership and draft-graph validation. It rejects missing
or overflow-backed old values and does not maintain indexes or publish.
Library 79 operation 16 resolves logical integer, text and hexadecimal byte
constant updates and stages inline records with a shared split budget. Existing
overflow-backed constants and oversized replacements are rejected. The caller
checks ownership and graph semantics and discards a failed private draft;
indexed updates and publication remain separate.
The experimental constant-update wrapper enables this with
`auto_split_updates` and `max_splits`, validating the draft and ownership on
a private copy. Update overflow allocation and reclamation are incompatible
with this mode.
Library 79 operation 17 coordinates split-capable node and constant updates
with metadata and edge updates, sharing an operation limit while retaining
separate split budgets. Node updates precede constants and other families;
graph validation occurs at phase boundaries. The caller validates ownership
and discards failed private drafts. Overflow updates, indexes and publication
remain unsupported.
The graph-update wrapper uses operation 17 when both node and constant
splitting are opted in, with independent split limits and private-copy
ownership checks.
Library 79 operation 18 composes these split updates with a separately
validated removal phase under one operation budget. Callers validate
ownership and discard failed private drafts and outputs; overflow modes,
indexes and publication remain unsupported.
The update/removal wrapper offers operation 18 when both node and constant
splitting are enabled, with independent split budgets and private-copy
ownership checks; it uses operation 20 when removed-overflow reclamation is
also enabled.
Library 79 operation 19 combines split-capable inline/overflow creations,
split node and constant updates and validated removals with independent split
budgets and one shared logical operation budget. Callers validate ownership
and discard failed private drafts and outputs. Update overflow modes, indexes
and publication remain unsupported.
The three-phase wrapper invokes operation 19 when creation, node update and
constant update splitting are enabled, validating ownership around a private
copy.
Library 79 operation 20 combines split-capable inline node and constant
updates with bounded reclamation of removed overflow chains. Callers validate
ownership and discard failed private drafts and outputs. Update overflow,
indexes and publication remain unsupported.
Library 79 operation 21 adds split-capable inline/overflow creations before
operation 20, under a shared operation budget and independent split and
overflow limits. The unindexed three-phase wrapper uses it for split updates
with removal-chain reclamation.
Library 79 operation 22 stages split-capable inline node updates before other
graph updates that may allocate and reclaim constant overflow chains. The
streams exclude node updates from the latter phase; constants cannot split.
The caller validates ownership and mapping and discards the private draft and
outputs on failure. The update-only graph draft supports this combination
when constant splitting is disabled. Indexed updates and publication remain
separate.
Library 79 operations 23 and 24 provide allocation-only and reclamation-only
variants, respectively. They reject old or new constant overflow records
when the corresponding reclamation or allocation mode is disabled; the
update-only graph draft supports these modes with node splitting.
Library 79 operation 25 adds a removal phase with independently selected
removal-chain reclamation. The unindexed update/removal draft uses it for
these modes when constant splitting is disabled; each phase must be valid.
Library 79 operation 26 adds split-capable creation before those phases; the
unindexed three-phase draft uses it with the same constant-splitting restriction.
Library 79 operation 27 retires a bounded overflow chain using scoped
workspaces. Operation 28 stages split-capable inline node replacements and
reclaims old overflow-backed node records; new node records must remain inline.
Both require caller-validated ownership, a stable exclusive view and disposal
of failed private drafts. They do not publish or maintain indexes, and the
standalone node-update draft uses operation 28 when both splitting and old
overflow reclamation are enabled. Operations 29 and 30 combine it with
reclamation-only or allocation-plus-reclamation constant updates in the
unindexed graph-update draft. Operations 31 and 32 add removals and
split-capable creations respectively; unindexed multi-phase drafts use them
when update reclamation is enabled. Library 80:8 collects edge-pair snapshots
around 79:32; indexed node-split drafts now use 80:26. New node overflow allocation with
splitting is available at low level in 79:33 (reject old overflow) and 79:34
(reclaim old overflow). They require caller-validated ownership and disposal of
failed private drafts. The standalone node-update draft uses them when
allocation and splitting are enabled. Operations 35 and 36 combine node and
constant overflow allocation with splits, without or with old-chain
reclamation respectively, in the unindexed graph-update draft. Operations 37
and 38 add removals and creations respectively for unindexed multi-phase
drafts; indexed node-split drafts use 80:26.
Low-level 79:39–41 combine split-capable constant replacements with old-chain
reclamation, new overflow allocation, or both. Callers validate ownership
and discard failed private drafts. The standalone constant-update draft uses
these operations. Operations 79:42–44 combine node and constant splits with
allocation, reclamation, or both in the unindexed graph-update draft.
Operations 79:45–46 add removals and creations for unindexed multi-phase
drafts; indexed joint-split drafts without bindings use 80:25.
Low-level 79:47 inserts physical export and import records with bounded
splits. It rejects existing keys; callers validate references, binding
semantics, ownership and reservations and discard failed private drafts.
The unindexed binding-insert draft wrapper calls 79:47 on a private copy and
validates the draft before and after insertion. It does not publish or validate
executable/library semantics.
Low-level 79:48 coordinates validated graph phases followed by binding
insertion with an independent binding split limit and a shared operation
limit. Callers discard failed drafts and outputs; publication remains separate.
The unindexed three-phase draft wrapper supports
physical binding inserts when creation, node and constant split modes are enabled.
Low-level 80:11 collects exact pre/post edge-pair snapshots around 79:48;
callers validate parity and discard failed drafts and outputs. It does not
itself maintain indexes or publish.
Binding inserts also accept logical export/import dictionaries with explicit
node IDs. Python checks standard imports against the bundled
catalog; draft validation does not establish executable/library semantics.
Library 79:49 separately converts fixed-width logical binding fields into
79:47 physical insertion frames using GUBID record codecs. It bounds binding
count and record bytes, but does not insert, publish, check standard-catalog
membership, reserved IDs, references or executable/library semantics.
Each 48-byte input is six little-endian checked fields: table (6 export or
7 import), node ID, external ID, library ID, source and bundle version.
Exports require zero for the last three fields. Imports use source 0 with
version 0 or source 1 with a positive version. The distinct output buffer
must fit the resulting frames, and callers must discard it after failure.
Binding-insert and three-phase draft wrappers use 79:49 for logical inputs,
including mixed logical and physical streams. Python checks input fields and
bundled standard-catalog membership, and packs supplied physical frames.
Library 79:50 separately converts fixed-width logical edge fields into 79:4
or 79:7 physical creation frames, preserving signed edge-ID partitions and
positions. Each 56-byte input contains seven checked little-endian fields:
ID sign and magnitude, source, target, kind, and position sign and magnitude;
negative values use negative-one-minus-magnitude. It bounds count, record
bytes and output capacity. It neither stages nor checks ownership, endpoints,
cycles or index parity, and callers discard output on failure. Split-creation
and three-phase draft wrappers use it indirectly through 79:55.
Library 79:51 converts bounded logical non-constant node fields into 79:4 or
79:7 creation frames. Each input record contains checked little-endian node
ID, kind, activation and intention-byte length followed by UTF-8 bytes.
It bounds count, total record bytes, individual record size and output
capacity; callers validate ownership, graph semantics and indexes and discard
output after failure. It does not stage or publish. The ordered-stream encoder
uses it for non-constant nodes.
Library 79:52 converts bounded logical integer nodes into adjacent 79:4 or
79:7 node and integer frames. Each input record contains checked
little-endian node ID, activation, value sign and magnitude and
intention-byte length followed by UTF-8 bytes; negative values use
negative-one-minus-magnitude. It bounds count, total record bytes, individual
record size and output capacity. Callers validate ownership, graph semantics
and indexes and discard output after failure. It does not stage or publish.
The ordered-stream encoder uses it for integers, preserving
node/value adjacency.
Library 79:53 converts bounded logical text or byte nodes into adjacent 79:4
or 79:7 node/value frames. Each input contains checked little-endian node ID,
activation, table, intention length and value length followed by the
intention and value bytes. Text and intentions must be UTF-8; byte constants
require ten tables. It bounds count, total record bytes, individual record
size and output capacity. Callers validate ownership, graph semantics and
indexes and discard failed outputs. It does not stage or publish; the
ordered-stream encoder uses it for text and byte constants.
Library 79:54 encodes an ordered logical node stream using 79:51–53. Each
entry has a checked little-endian tag and payload length followed by that
codec's logical fields; tags 0, 1 and 2 mean non-constant, integer and
text/byte respectively. It bounds logical count, record bytes, individual
record size and output capacity, and allocates temporary buffers per entry.
Callers validate ownership, graph semantics and indexes and discard output on
failure. It does not stage or publish; split-creation and three-phase draft
wrappers use it indirectly through 79:55.
Library 79:55 combines ordered logical node and edge streams using 79:54 and
79:50. It writes ordered node frames followed by ordered edge frames, bounds
their counts and record bytes separately, checks individual record limits and
output capacity, and uses temporary buffers. Callers validate ownership,
graph semantics and indexes and discard output on failure. It does not stage
or publish; standalone split-creation uses it through 79:56, graph-and-binding
drafts through 79:57, and other split-capable three-phase drafts directly.
Library 79:56 composes 79:55 encoding with 79:7 split-capable creation staging
on a disposable private write set, with optional overflow allocation. The
caller supplies the exact physical stream size, checks ownership, mapping and
reservations and validates graph semantics and indexes; discard private state
after failure. This operation does not maintain indexes or publish; the
standalone split-creation draft uses it through 79:59.
Library 79:57 combines 79:55 encoding with 79:48 graph and binding phases.
Callers supply the exact physical stream size, validate ownership, reservations
and executable/library semantics, and discard private drafts and outputs on
failure. It does not maintain indexes or publish; the unindexed split-capable
graph-and-binding draft uses it through 79:60.
Library 80:12 collects pre- and post-phase edge-pair snapshots around 79:57.
It does not edit indexes or publish; callers validate graph/index parity and
discard private state and outputs after failure.
Library 79:58 computes exact physical creation-stream size from tagged node
and fixed-width edge framing, plus node frame/record bytes and node counts.
It checks framing and count/byte limits but not field semantics, ownership,
references or indexes. Discard its outputs after failure; it does not encode,
stage or publish. Split-creation and split-capable three-phase drafts use it.
Library 79:59 composes 79:58 sizing with 79:56 logical creation staging,
including optional overflow. Callers validate ownership, mapping, reservations,
graph semantics and indexes and discard private state on failure. It does not
maintain indexes or publish; the standalone split-creation draft uses it.
Library 79:60 composes 79:58 sizing with 79:57 graph and binding phases.
Callers validate ownership, reservations and executable/library semantics
and discard private drafts and outputs after failure. It does not maintain
indexes or publish; the unindexed graph-and-binding draft uses it.
Library 80:13 collects pre/post edge-pair snapshots around 79:60 without
index maintenance or publication. Callers validate graph/index parity and
discard failed private drafts and outputs.
Library 79:61 sizes and encodes logical creations before split-capable joint
graph phases, selecting 79:19, 79:21 or 79:46 according to update and removal
overflow modes. Callers validate ownership and reservations and discard failed
private drafts and outputs. No index edits or publication; unindexed joint
split-capable graph drafts use it.
Library 80:14 collects pre/post edge-pair snapshots around 79:61 without index
maintenance or publication. Callers validate graph/index parity and discard
failed private drafts and outputs.
Library 79:62 sizes and encodes logical creations before split-capable node
graph phases, selecting 79:14, 79:26, 79:32 or 79:38 for the requested update
and removal overflow modes. Callers validate ownership and reservations and
discard failed private drafts and outputs. No index edits or publication;
unindexed node-split graph drafts use it.
Library 80:15 collects pre/post edge-pair snapshots around 79:62 without index
maintenance or publication. Callers validate graph/index parity and discard
failed private drafts and outputs.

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
Library 80 operation 6 collects pre- and post-phase edge pairs around 79:21.
The caller supplies exact-sized buffers, validates ownership and parity, and
discards failed drafts; indexed joint-split wrappers without bindings use 80:25.
Neither operation publishes.
Library 80 operation 7 similarly collects edge pairs around 79:26; indexed
node-split wrappers now use 80:26.
Operation 48 accepts packed 72-byte physical edge records, caller-validated
roots and a staged-page budget. It rejects replacements, malformed records,
aliases and overflowing limits. It does not establish ownership, endpoints,
cycles or index parity; discard the private set on any failure.
Operation 49 stages packed variable-length node and constant records with
bounded record size, count and staged pages. It releases temporary buffers on
failure but the caller must discard the private write set and independently
validate ownership and graph semantics.
Operation 50 composes both record-staging operations on a disposable private
set. It does not independently validate ownership, graph semantics or
indexes; callers must discard the set after failure.
Operation 51 composes node-keyed reference and constant-kind checks for all
applicable catalog trees. It requires a caller-validated directory and stable
view; ownership, canonical records, metadata, edges and indexes remain
separate checks.
Operation 52 collects staged physical edge records and validates endpoints
and containment cycles in one call. The caller sizes the output and cycle
workspaces from a prior bounded count and validates ownership, complete roots,
other catalog semantics and indexes separately.
Operation 53 validates singleton metadata and checks public-export ID
uniqueness, using scoped temporary vectors for its two export scans.
Ownership, canonical records, other graph semantics and indexes are separate.
Operation 54 performs the bounded edge sizing scan and invokes operation 52
with scoped temporary output and cycle buffers. It still requires a stable,
caller-validated view and does not establish ownership or index parity.
Operation 55 composes canonical-record, node-keyed, metadata, export and edge
checks for the experimental draft validator. It assumes complete,
caller-validated roots and ownership; index parity, executable semantics and
publication remain separate. Its outputs must be discarded on failure.
Operation 56 supplies operation 55's scratch buffers using scoped cleanup;
the caller still provides a distinct totals buffer and establishes the same
ownership, stability and validation boundaries.
Operation 57 checks that a checksummed root directory has exactly the ordered
nine or ten catalog table IDs. Python invokes it after rooted ownership
validation; it does not independently establish ownership or graph semantics.
Operation 58 encodes and stages bounded logical edge fields from packed
56-byte rows. ID and position use a sign and a nonnegative magnitude, with
negative values represented as negative one minus the magnitude. It requires
a disposable private write set; ownership, endpoints, cycles, indexes,
splitting and publication remain separate.
Operation 59 composes packed node/constant record staging with logical edge
encoding and staging. It inherits the private-set discard and independent
ownership, graph, index and publication requirements.
Operation 60 encodes packed non-constant logical nodes with UTF-8 intentions
and stages them on a disposable private set. It bounds nodes, record bytes and
staged pages and uses scoped temporary buffers; ownership, graph semantics,
splitting and publication remain separate.
Operation 61 similarly encodes packed logical integer nodes and constants.
Integer values use a sign and negative-one-minus-magnitude representation;
the same private-set discard and independent validation requirements apply.
Operation 62 similarly encodes packed logical text or byte nodes and constants.
It validates UTF-8 where required and uses scoped buffers; byte constants require
a ten-table catalog.
Operation 63 stages logical nodes in input order before logical edges, using
bounded tagged node payloads and scoped temporary buffers. It returns the
physical record count and requires the caller to validate ownership, graph
semantics and indexes and discard the private set on failure.
Operation 64 composes the initial and final GUBID draft checks with logical
graph creation on a disposable private set. Ownership and complete table
mapping must be established before and after, and index parity separately;
it does not authorize publication.
Operation 29 encodes a signed integer value and stages its inline constant
record in a caller-supplied tree. The caller must establish ownership, handle
any old overflow value, and validate the referenced node and its kind. It
does not split, update indexes, commit or validate a graph transaction.
Workspaces may change on failure; discard the private write set if it fails.
Operations 30 and 31 similarly encode and stage public-export and library-import
fields. The caller must separately establish ownership and node references,
check export-ID uniqueness, reclaim any old overflow value and validate the
transaction. These operations do not split, update indexes or commit.
Operation 32 encodes nullable singleton metadata fields and stages the record
at key 1. The caller must establish ownership, validate any entry reference
and reclaim any replaced overflow record. This does not commit or validate
executable semantics.
Operation 33 encodes a source slice as a UTF-8 text or arbitrary byte
constant and stages the inline record. Byte constants require the ten-table
catalog; the caller checks the node reference and kind, establishes ownership
and reclaims replaced overflow. It does not split, commit or stage overflow.
Operation 34 encodes the same source slices and stages a caller-supplied
overflow chain. The caller must prove pages free and unreserved, update the
owning record and validate references; a failed attempt can change the private
write set and must be discarded. It does not commit or validate graph semantics.
Operation 35 stages an overflow-reference envelope in a caller-owned tree.
The caller proves the chain and ownership, validates its value and graph
semantics, and reclaims any replaced chain. A leaf bounds failure returns
minus one without staging that leaf; the caller must discard the private set
after an error. This operation does not allocate, split or commit.
Operation 36 composes text/byte record encoding, overflow-page staging and
reference linking on one private write set. The caller supplies and proves
free the complete overflow chain, validates node references and kinds, and
reclaims any old chain. Discard the private write set on every error **or
minus-one leaf-bounds result**, since overflow pages may already be staged.
There is no automatic split, graph transaction or commit.
Operation 37 composes node-field encoding, overflow-page staging and linking
with the same private-set discard rule, including on a minus-one leaf-bounds
result. The caller proves the pages are free and unreserved, checks graph
references and reclaims any replaced overflow chain.
Operation 38 chooses the lowest size-balanced fitting pivot for a staged
rooted leaf, considering existing entries and the requested replacement or
insertion envelope. The rooted automatic split helpers now use it instead of
scanning and selecting pivots in Python. It does not allocate or reserve a
page, split the leaf, establish ownership or validate graph semantics; the
stable exclusively locked view remains the caller's responsibility.
Operation 39 measures the compacted size of two adjacent caller-validated
rooted leaves. Rooted compaction now delegates this scan to GUBID; ownership,
the merge itself and stable locking remain separate responsibilities.
Operation 40 locates a positive key's zero-based route index in a validated
routing page without modifying it. Rooted split, merge and compaction use it
instead of scanning child IDs in Python.
Operation 41 composes routing, leaf splitting, allocation-bitmap claim and
staging of the two leaves and root on a private write set. The caller supplies
and proves ownership of the new free page, validates the final view and graph
semantics, and discards the private set on failure. It does not choose the
pivot or page, rebalance further or commit.
Operation 42 composes adjacent-leaf merge, right-page release and staging of
the merged leaf and root on a private write set. The caller establishes page
ownership, checks the final view and graph semantics, and discards the private
set on failure. It does not choose the pair or commit.
Operation 43 scans a bounded sequence of adjacent pairs and returns the first
fitting index plus the number examined. Operation 44 uses it to select each
pair. The stable view must not change during the scan.
Operation 44 composes bounded pair selection and merges on a
private write set, reporting released pages, examined pairs and the resulting
route index. The caller must establish ownership before the call, validate the
final view and graph semantics, and discard the private set and outputs on
failure. Rooted compaction now calls it on a Python-owned private copy, checks
the initial and final ownership views and copies back only after success.

`validate_rooted_bitmap_catalog_gubid_draft` experimentally composes the
ownership, record, reference, kind, export and graph checks without SQLite.
The caller must hold a stable exclusive view and provide complete external
reservations. It does not check executable or library semantics, index parity,
publication or durability; differential testing is incomplete and it is not
qualified as a substitute for the SQLite-backed validator.

The caller must establish that roots and other reserved pages are complete
and validate graph references and semantics. This is not a persistent bitmap
directory, catalog integration, resize implementation or production durability
guarantee. SQLite remains authoritative.

## Experimental overflow pages

Source library 20 uses library 9 and bundle 7 positioned buffers. Import with
`gubid stdlib-source DB 20` and build with the matching page-library manifest.
Each provisional 4096-byte page contains magic `GUBIDO01`, an unsigned
63-bit little-endian next-page index at byte 8 (zero terminates), payload
length at byte 16, a zero reserved field at byte 24, up to 4060 payload
bytes from byte 32, and the library 9 Adler-32 check in the final four bytes.
The check detects some accidental corruption, not intentional modification.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | initialize | page, next index, source, source offset, length | 0 |
| 2 | validate | page | payload length |
| 3 | next | page | next index or 0 |
| 4 | read | page, payload offset, destination, destination offset, length | bytes copied |
| 5 | set next | page, next index | 0 |
| 6 | capacity | none | 4060 |

Page and source/destination buffers must be distinct; offsets and lengths are
checked before copying. Initialization validates inputs before modification,
zeros unused bytes and seals the page. Updating the next index validates and
reseals it. Input validation failures do not modify the page; discard it after
any later unexpected failure. Validation checks the checksum, format, length
and index representation, but cannot establish page ownership, bounds against
an actual file, termination, or absence of cycles. Empty fragments are allowed.
This codec does not allocate or journal chains, and existing maps still cannot
store overflow values. The format is experimental and may change.

Source library 21 reads existing overflow chains through library 11's cache;
build with the cache, library 18 and library 20 manifests. Operation 1 takes a cache, first
page index and 4096-byte work buffer, returning the total payload length.
Operation 2 additionally takes a distinct destination and offset, validates
the whole chain, then copies it and returns its length. A first index of zero
represents an empty chain. Traversal checks each fragment, file bounds and a
maximum of `page_count - 1` visits, rejecting cycles and malformed links.
These checks do not prove exclusive page ownership. Both passes require the
caller's continuous exclusive lock and no mutation of the file or cache.
The work buffer may change on failure; a second-pass I/O or consistency error
may also leave a partially modified destination. General chain allocation, editing and tree integration are not implemented.
Operation 3 takes the cache, first page, work buffer and a distinct ownership
buffer with one byte per physical page. It validates each fragment and sets
its previously zero ownership byte to 1, returning the total payload length;
any nonzero byte is already owned. Premark headers, tree pages and other
reserved pages, and reuse the buffer across chains to reject sharing and
cycles. On failure it can leave earlier claims in the buffer, so discard or
rebuild that ownership view. It only checks chains passed to it; callers must
separately account for every other page.
Operations 4, 5 and 6 mirror operations 1, 2 and 3 but take a library 18
write set in place of the cache and read staged existing pages first. They
inherit the write set's binding and continuous-lock requirements. Appended
pages cannot be read through the set before a growth commit.
Operation 7 takes the write set, proposed page count, library 18 growth
replacements, first index, work buffer and ownership buffer. It validates and
claims a chain spanning staged existing pages and caller-supplied appended
images. Buffers must be distinct and the replacements and ownership buffers
must match the proposed sizes exactly. It does not validate the replacement
header or any other pages. After changing the set or images, rebuild the
ownership view and validate again before commit.

Source library 22 plans contiguous append-only chains, using library 20.
Operation 1 takes a payload length and returns the number of pages required.
Operation 2 takes the first page index, source buffer, source offset, length
and distinct output buffer; it returns the count and fills exactly
`count * 4096` bytes with linked, sealed page images. For an empty payload it
returns zero and requires an empty output; zero is the empty-chain index.
The caller supplies and owns the contiguous page range, and must ensure it
does not overlap live pages. It can place these images after the staged
existing-page images in library 18's growth commit; this has been exercised
with journaled growth and the chain reader on Linux. Input errors are checked
before modifying output; discard output after later errors. This planner does
not allocate or reuse pages, publish changes, track ownership or update tree
records.

Source library 23 encodes explicit value envelopes for storage as map values.
Its 32-byte header contains `GUBIDV01`, a little-endian 63-bit kind (0 inline,
1 overflow), the value length and the first overflow page. Inline payload
follows the header and uses first page zero; an overflow reference has no
inline payload and requires a positive length and first page. Operation 1
encodes an inline source slice into an exactly sized destination; operation 2
encodes a reference into a 32-byte destination. Operations 3–5 validate and
return kind, length and first page; operation 6 copies an inline slice.
Operations 7 and 8 validate a reference and its declared length against a
chain read through a cache or write set, respectively. Operations 9–11 also
claim the referenced pages in an ownership buffer, through a cache, write set
or proposed growth images. The ownership buffer can be partially modified on
failure, including a declared-length mismatch. All relevant buffers must be
distinct. Input errors are checked before encoding; discard output on later
errors. Callers must still account for every other page.

The envelope can be stored in a library 13 map, but existing map and tree
operations do not automatically encode, interpret or enforce it. Existing raw
values are not silently reinterpreted. General allocation, reclamation and atomic value updates remain unfinished.

Source library 24 verifies a dedicated fixed-root tree whose leaf values are
all library 23 envelopes. Build with matching page, cache, map, routing,
envelope, overflow-writer, allocation-bitmap and bitmap-staging manifests.
Operation 1 takes a write set, three distinct 4096-byte
root, leaf and overflow work buffers, and a distinct ownership buffer with
one byte per physical page. It returns the number of keys. It claims the
header, fixed root and all uniquely routed leaves first, then validates every
key range and envelope, claims every referenced staged or original overflow
chain, checks its declared length, and rejects any unowned physical page.
It clears and rebuilds the ownership buffer and may modify work buffers on
failure. The write set and cache remain borrowed and require the continuous
exclusive lock and coordination documented for library 18.

Operation 2 takes the write set, new page count, library 18 growth replacements
and the same four work/ownership buffers. It validates the replacement header
and the complete resulting tree, including staged pages and appended leaves or
overflow fragments. Operation 3 takes the write set, journal, transaction ID,
scratch, indexes, replacements, new page count, the four work/ownership buffers
and the four journal path arguments; it runs operation 2 before library 18's
growth commit. All these buffers must be distinct. Validation failures leave
the set active; later failures follow library 18's fail-closed recovery rules.
Operation 4 takes the write set, key, source, source offset and length, root,
leaf, overflow, ownership, scratch and exactly sized inline-envelope buffers.
It validates the tree and atomically stages an inline insertion or replacement
that fits the current leaf. It rejects replacement of an overflow reference;
operation 13 supports a restricted replacement. Operation 5 takes the write set,
journal, transaction ID, scratch, indexes, replacements, the four
root/leaf/overflow/ownership buffers and the four journal path arguments; it
validates the full tree before a fixed-size journal commit. All input and work
buffers for these operations must be distinct. Work buffers can change on
failure; failed inline edits leave the write set unchanged.
Operation 6 takes the write set, key and four root/leaf/overflow/ownership
buffers and returns the logical value length. Operation 7 additionally takes
a distinct destination and offset and reads either inline bytes or the
staged/original overflow chain. Both validate the whole tree first; an absent
key fails. A later chain-read failure can partially modify the destination.
Operation 8 takes the same arguments as operation 4, except that the envelope
buffer is exactly 32 bytes and a final buffer holds contiguous overflow images.
It stages a reference in the leaf and returns the positive number of appended
pages, starting at the current page count. The caller sizes the image buffer
using library 22, creates the growth header and replacement buffer, copies
the images after the header and staged-page slots, then validates and commits
with operations 2 and 3. It rejects replacement of an existing overflow
reference. A failed operation leaves the write set
unchanged but may modify work and image buffers. After success, ordinary tree
operations cannot validate the staged reference until growth is committed.
Operation 9 takes the write set, key and the four root/leaf/overflow/ownership
buffers. It stages deletion of an inline value and returns its leaf page, or
zero if absent. Deletion of an overflow reference is rejected by this
operation; no merge is attempted.
Operations 10 and 11 validate and commit shrinkage with the same argument
layouts as operations 2 and 3. The ownership buffer must still have one byte
per **original** page: validation reserves the removed tail, rejects staged
or still-referenced tail pages, and verifies all retained pages. The caller
must size the journal index buffer and prepare the replacement header according
to library 18's shrink contract.
Operation 12 takes the write set, key and four root/leaf/overflow/ownership
buffers. It validates the existing tree and stages deletion of an overflow
value only when its chain comprises the contiguous physical tail, after its
leaf; chain links may visit those pages in any order. It atomically unstages any tail images and stages the edited
leaf, returning the retained page count. The caller must then prepare and
commit the shrink with operations 10 and 11; until then the staged tree cannot
pass ordinary full-tree validation. Failure leaves the write set unchanged,
though work buffers can change. Absent or inline keys, non-tail chains and
insufficient staging or journal capacity are rejected.
Operation 13 takes the same arguments as operation 12, followed by source,
source offset, length, scratch page and exactly sized inline-envelope buffer.
It stages inline replacement rather than deletion, with the same tail and
subsequent shrink requirements. All handles must be distinct; invalid input or
a replacement that does not fit leaves the write set unchanged.
Operation 14 takes the write set, key, four work/ownership buffers, source,
offset and length. It atomically stages an equal-length overwrite of an
overflow value; the chain may visit pages in any order, and the pages need
not be contiguous or at the file tail. It preserves fragment boundaries and
links, checks staging capacity and leaves the write set unchanged on failure.
Commit with operation 5. All handles must be distinct. Length changes are rejected.
Operation 15 accepts the same arguments but replaces an overflow value with
any positive length that fits its existing pages. It redistributes the bytes
across the chain, retains all pages (including empty fragments), and stages the
updated leaf and chain together. The write-set capacity must accommodate the
leaf and every chain page. Failures leave the write set unchanged; commit with
operation 5. This does not allocate or reclaim pages.
Operation 16 stages an inline put and a leaf split using a caller-supplied
pivot. Its arguments are write set, key, source, offset, length, pivot, root,
leaf, overflow, ownership, left-leaf output, right-leaf output, scratch page
and exact inline-envelope buffer. All handles must be distinct. It returns the
new right leaf's page ID, equal to the original page count. The caller copies
the right-leaf output after the header and staged-page images in a
growth-replacement buffer, then validates and commits with operations 2 and 3.
It refuses overflow replacement and leaves the write set unchanged on
failure. Work and output buffers may change; after staging, ordinary verification
cannot succeed until the growth commit.
Operation 17 takes the write set, key, proposed inline payload length and
root/leaf/overflow/ownership buffers. It validates the existing tree and
chooses a pivot that fits both resulting leaves while minimizing the larger
compacted leaf. It rejects overflow replacement, a full root or a split with
no fitting pivot and does not change the write set. Pass the pivot to
operation 16, which independently validates the actual input and split.
Operation 18 takes the operation 16 arguments without the pivot. It checks
whether the inline put fits the compacted leaf and stages it in place if so,
returning zero. Otherwise it chooses a pivot and stages the split, returning
the new right-leaf page ID. The split path requires the same caller-prepared
growth commit as operation 16. All buffers must be distinct, and failures
leave the write set unchanged. Overflow replacement remains unsupported.
Operation 19 takes operation 16's arguments and an additional overflow-images
buffer. It stages an append-only overflow put and leaf split with the supplied
pivot, returning the total number of appended pages. The new right leaf is the
first appended page, followed by the contiguous overflow images. The caller
copies them in that order into the growth-replacement buffer and validates
and commits with operations 2 and 3. Operation 17 can choose the pivot using
an inline payload length of zero, because both encoded entries occupy 32
bytes. Existing overflow references cannot be replaced. On failure the write
set is unchanged, but work and image buffers may change.
Operation 20 takes operation 19's arguments without the pivot and chooses
between operations 8 and 19. It returns the total appended page count.
Compare this with library 22's page count for the payload: equal means only
overflow images were appended; one more means the right leaf precedes them.
Build and commit the corresponding growth replacement as above. It rejects
existing overflow replacement and leaves the write set unchanged on failure.
Operation 21 takes the write set, a key routing to the left leaf of an
adjacent pair, root, left leaf, right leaf, overflow, ownership and merged
leaf buffers. When either leaf is the physical tail and both leaves fit in
one page, it atomically stages the root and retained leaf and unstages the
tail. It returns the reduced page count for operations 10 and 11. The caller
can first delete an inline value with operation 9. All buffers must be
distinct; failures leave the write set unchanged. It does not merge when the
tail is an overflow page or an unrelated leaf.
Operation 22 takes the same arguments plus a distinct tail-leaf buffer. It
merges the selected adjacent pair when the physical tail is a different
routed leaf, relocating that leaf into the removed right leaf's page. It
atomically stages the root, merged leaf and relocated leaf, unstages the
tail, and returns the reduced page count for operations 10 and 11. It rejects
an overflow tail or a tail in the merged pair; use operation 21 for the latter.
Failure leaves the write set unchanged.
Operation 23 takes the write set, root, leaf, overflow, ownership and a
distinct 24-byte output buffer. It validates the full tree and locates the
unique owner of the physical-tail overflow page. It returns the tail page ID
and writes three little-endian 64-bit integers: owning leaf, key and
predecessor page (zero if the tail is the first fragment). It rejects a
non-overflow tail, leaves the write set unchanged and writes the output only
after a successful lookup. This is a lookup, not a relocation.
Operation 24 takes the operation 22 arguments, followed by distinct 24-byte
owner-info, page-sized auxiliary and scratch buffers, and a 32-byte envelope
buffer. It merges the adjacent pair when the physical tail is an overflow
fragment, relocates that fragment into the removed right leaf's page, and
atomically updates its owning envelope or predecessor link. It returns the
reduced page count for operations 10 and 11. The write set needs capacity for
the root, merged leaf, relocated fragment and, where needed, an additional
owner or predecessor page. Failures leave the write set unchanged; all work
buffers may change.
Operation 25 accepts the same arguments as operation 24 and selects
operation 21, 22 or 24 based on the physical-tail owner. It returns the new
page count and has the same atomic staging and caller-supplied shrink
requirements. It does not choose which adjacent pair to merge.
Operation 26 takes the operation 25 arguments with an additional delete key
after the left-route key. It requires an existing inline key in the selected
pair, deletes it and stages the merge on a private write-set copy, then
publishes the whole staged edit to the caller's write set. Any failure leaves
the caller's write set unchanged. The private intermediate deletion must fit
the existing write-set capacity even if the final merge would free a slot.
The caller still prepares and commits the shrink with operations 10 and 11.
Operation 27 takes operation 25's arguments with the delete key in place of
the left-route key. It returns zero if absent, one for an in-place inline
deletion, or the reduced page count if it selects and stages a merge. It
tries the right neighbor, then the left, based on compacted size; if neither
fits it deletes in place. A selected merge uses operation 26 and can still
fail on capacity or journal limits without changing the write set. Operation
27 itself rejects overflow deletion.
Operation 28 takes the write set, key, root, leaf, overflow, ownership and
scratch-page buffers. It validates the complete tree, deletes any uniquely
owned overflow chain, and compacts retained pages by moving tail pages into
the holes. It updates routing, envelope and overflow links and atomically
stages the resulting images, returning the new page count. The caller must
then prepare and commit shrinkage with operations 10 and 11. All handles
must be distinct; failures leave the write set unchanged, though work buffers
may change. This conservative implementation stages **every** retained
non-header page and journals every original page: capacity must cover all
retained pages and the original page count must fit the journal-entry limit.
It uses memory proportional to the file size and is not a general free-list
allocator. Operation 12 remains the cheaper restricted tail-only path.
Operation 29 takes operation 28's arguments followed by a distinct source,
offset, length and exactly sized inline-envelope buffer. It replaces the
overflow value with that inline value during the same bounded compaction.
The replacement must fit its compacted leaf. Failure leaves the write set
unchanged. Operation 13 remains the cheaper restricted tail-only path.
Operation 30 takes the write set, key, root, leaf, overflow, ownership,
source, offset, length, scratch page, envelope buffer and appended-images
buffer. It replaces an existing overflow value longer than its current chain
capacity by rewriting that chain and appending contiguous fragments. The
images buffer must exactly fit the appended pages; all handles must be
distinct. The write set must hold the rewritten chain and leaf, and leave
room for the header in the journal. It returns the number of appended pages;
the caller must prepare and commit growth using operations 2 and 3. Failure
leaves the write set unchanged, but work and output buffers may change.
Operations 31 and 32 take the write set, a nonnegative bound, and the root,
leaf, overflow and ownership buffers. After validating the entire staged
tree, they return respectively the least key strictly above the bound and
the greatest key at or below it, or zero when no key qualifies. They scan
all leaves and include staged edits; they are not efficient range cursors.

Operation 33 takes operation 1's arguments followed by a bitmap page ID and a
distinct 4096-byte bitmap buffer. It validates one in-file bitmap and reserves
the bitmap page and every free page before claiming tree pages; it rejects
free pages referenced by the tree, a free bitmap page, and allocated pages
not otherwise owned by the tree. Operation 34 takes operation 5's integer
arguments, followed by the bitmap page ID and buffer, then its four path
arguments. It validates using operation 33 immediately before a fixed-size
journal commit. Caller-staged reference, bitmap and page-image changes must
all be present in the same write set. Neither operation handles growth,
shrinkage, multiple bitmaps, or another tree.
Operations 35 and 36 are bitmap-aware counterparts to inline put and delete
(operations 4 and 9); operations 37–40 are bitmap-aware next, floor, size
and read (operations 31, 32, 6 and 7). They append the bitmap page ID and
distinct bitmap work buffer to the corresponding original arguments.
They validate before acting, include staged changes, and do not allocate or
release pages. Operation 41 takes a write set, key, source, offset, length,
root, leaf, overflow, ownership, scratch, envelope, bitmap ID, bitmap work
page, target work page, 16-byte index buffer and 8192-byte image buffer. It
atomically stages an inline-to-overflow replacement or a new overflow value
using one free page, returning its page ID, or zero when no free page exists.
The value length must be 1–4060 bytes and the leaf must fit the envelope.
An existing overflow value is rejected. The staged bitmap, overflow image
and leaf must all fit the write set. Failures leave the write set unchanged,
though work buffers may change; operation 34 validates and commits it.
File resize requires the separate bitmap-aware verification and commit
operations described below.
Operation 42 takes a write set, key, root, leaf, overflow, ownership, scratch,
bitmap ID and bitmap work page. It deletes an overflow value and atomically
releases every fragment in its chain, returning the number released.
Operation 43 adds source, offset, length and an exactly sized inline-envelope
buffer to replace the value inline instead. Every fragment must lie in the
bitmap range, and the replacement must fit its leaf. Freed fragments are
removed from the write set before release, allowing reuse in the same
transaction. The operations validate the resulting ownership and leave the
original write set unchanged on failure; work buffers may change. Commit
the resulting fixed-size transaction with operation 34.
Operation 44 takes the same arguments as operation 41 and accepts any
positive source length. It builds a chain backwards over individually claimed
free pages and stages all fragments, the bitmap and the leaf atomically.
It returns the first fragment, or zero if there are too few free pages;
insufficient write-set capacity raises an error. Both cases leave the original
write set unchanged. All pages must fit the one bitmap and the bounded write
set; no append or split is performed. Existing overflow values are rejected.
Operation 45 takes the same arguments as operation 44 but requires an
existing overflow value. It reclaims the old chain and stages a new chain
using those pages and any other free pages, atomically in a private write
set. It returns the new first page, or zero when too few pages are free;
errors and insufficient space leave the original write set unchanged. Both
the old and new chains must be covered by the single bitmap.
Operation 46 extends operation 17's size-aware inline pivot selection with a
bitmap page ID and work buffer. Operation 47 takes operation 16's arguments
followed by bitmap page ID, bitmap work page, target work page, 16-byte
index buffer and 8192-byte image buffer. It splits a leaf around the supplied
pivot, using a free page for the right leaf, and atomically stages the bitmap,
both leaves and root. It returns the allocated page ID or zero if none is
free. All modified pages must fit the bounded write set; errors leave the
write set unchanged. Commit with operation 34.
Operation 48 takes operation 47's arguments without the pivot. It stages an
inline put in place when it fits, returning zero; otherwise it selects a
pivot and splits into a free leaf, returning the page ID. It returns -1 when
a split is needed but no free page exists, leaving the write set unchanged.
Operation 49 takes a write set, left-range key, root, left leaf, right leaf,
overflow, ownership and merged-page work buffers, bitmap page ID and bitmap
work buffer. It merges the selected leaf and its right neighbor, releases
the right page to the bitmap, and returns that page ID. The compacted merge
must fit one page and the removed page must be in the bitmap range. It
unstages the removed leaf so it can be reused in the same transaction. The
root, merged leaf and bitmap must fit the write set; errors leave the write
set unchanged. Commit with operation 34.
Operation 50 takes operation 49's arguments with a deletion key in place of
the range key. It deletes an inline value and selects a fitting managed right
neighbor, then a fitting left neighbor, or deletes in place when neither can
be reclaimed. It returns zero if absent, one for an in-place deletion, or two
for a staged merge. Overflow deletion uses operation 42 instead. A chosen
merge is atomic, but the intermediate deletion must fit the write-set capacity.
Operation 51 takes operation 47's arguments and stages an overflow insertion
or inline-to-overflow replacement with the supplied split pivot. Operation 52
takes operation 51's arguments without the pivot and chooses an in-place put
or a split. Both return the first overflow page, or zero when too few free
pages exist. They reject existing overflow values, require all affected pages
to fit the bounded write set, and leave the write set unchanged on failure.
The split and fragment allocation use a private working copy; work buffers
may change even when no pages are staged.
Operations 53 and 55 validate proposed growth and shrinkage respectively.
They take the corresponding operation 2 or 10 arguments, followed by the
bitmap page ID and work buffer. Operations 54 and 56 validate and journal
the corresponding resize, taking operation 3 or 11's integer arguments
followed by bitmap page ID and work buffer, then its four path arguments.
The bitmap must be a retained page or, for growth, an appended image, and its
range must fit the resulting file. Growth can also append the root when the
original file contains only a header. Callers prepare and stage its resized image and all
reference changes, provide the header and appended images, and maintain the
lock. Appended free pages can be marked free in the staged bitmap; allocated
pages must be owned by the resulting tree. Shrinkage rejects staged tail
pages and references into the removed tail. These are bounded, caller-planned
resizes, not automatic growth on insert or general multi-bitmap allocation.
Operation 57 prepares a restricted growth transaction. It takes a write set,
new page count, replacement-images buffer, root, leaf, overflow, old-size
ownership, new-size ownership, bitmap page ID and bitmap work buffer. The
validated bitmap range must end at the old file end and be large enough for
the proposed extension. It stages a resized bitmap with all appended pages
free, initializes the new header and zero-filled appended images, validates
the resulting tree, and returns the number of appended pages. The replacement
buffer must hold one header, every resulting staged page and every appended
page; commit it with operation 54. On error the write set is unchanged, but
the replacement and work buffers may change. It does not automatically retry
an insert, commit the transaction or extend beyond one bitmap's capacity.
Operation 58 prepares a restricted shrink transaction, taking a write set,
new page count, replacement-images buffer, root, leaf, overflow, old-size
ownership, bitmap page ID and bitmap work buffer. The bitmap must reach the
old file end, remain nonempty and be retained. Every removed page must be
free and unstaged. The operation stages the shortened bitmap and prepares the
new header, validates the result and returns the number of removed pages.
The replacement buffer holds one header and every resulting staged page;
commit with operation 56 and enough journal index space for the removed
tail as well as the staged pages and header. Failures leave the write set
unchanged, although output and work buffers may change.
Operation 59 prepares an empty bitmap-backed tree in a header-only database.
It takes a write set, new page count, replacement-images buffer, root, leaf,
overflow, ownership and bitmap work buffers. It builds a root at page 1, an
empty leaf at page 2 and a bitmap at page 3; any remaining pages are free.
The count must be between 4 and 32482, the ownership buffer must have that
many bytes and the images buffer that many pages. It validates the complete
proposed tree and returns the free-page count without changing the write set.
Commit with operation 54. This creates a restricted tree, not the complete
database schema or migration mechanism.

The original verifier and editing operations accept neither free pages nor other trees in the same file. They
does not allocate from free pages, efficiently reclaim arbitrary chains or automatically integrate
with library 19. Raw legacy map values fail envelope validation. It does not
by itself prove durability or establish safe concurrent access. Linux tests
cover inline edits, staged overflow, appended leaves and overflow, journaled growth, range
violations, malformed values, shared, leaf-referenced and unowned pages, plus
Windows cross-compilation; native Windows execution remains pending.
An additional deterministic reference-model test commits repeated inline
inserts and deletes with an overflow value, exercises growth and shrinkage,
and verifies the final values after reopening on POSIX. It is not a
power-loss or concurrency test.

Linux tests cover
boundaries, noncontiguous chains, cycles, corruption and Windows
cross-compilation; native Windows execution remains pending.

For durability, first prototype a rollback journal and single-writer locking;
compare WAL later when concurrent readers justify its additional recovery and
checkpoint complexity. Specify write ordering and actual file **and directory**
sync behavior per platform, advisory-lock assumptions, torn writes, filesystem
and power-loss limitations before making guarantees. Existing binary
replacement only offers filesystem-dependent rename atomicity; it is **not**
a transactional or durable pager primitive.

## Initial pager implementation plan

The following protocol is a prototype target, not a durability guarantee.
The POSIX primitives can request directory sync and publish without replacement;
Windows directory sync remains unsupported. Establish and test equivalent
platform behavior before claiming crash durability there. The positioned-file
API alone cannot establish that journal creation or removal survives a crash.

1. Define a versioned database header and bounded fixed-size pages, with
   explicit endian encoding and integrity checks. Reject malformed, truncated
   or incompatible files before exposing data. Reserve identifiers and record
   the original file length so recovery can undo file growth.
2. Under a single-writer lock, collect the preimages of every original page
   that will be modified. Write a complete journal with database identity,
   original length, page IDs, page contents, integrity checks and a completion
   marker to a unique temporary file. Sync it, publish it as the sole recovery
   journal without replacement, then sync the parent directory. Do not write
   database pages until all these operations succeed.
3. Write the new pages and header, then sync the database. Only after that
   succeeds, remove the journal and sync its parent directory. A successful
   commit is reported only after these operations complete. Any failure leaves
   the outcome uncertain and requires closing and reopening for recovery.
4. On open, acquire the writer lock before inspecting a published journal.
   Validate its identity, completeness, bounds and checksums; reject ambiguous
   or corrupt journals rather than guessing. Restore all preimages, truncate
   to the original length, sync the database, remove the journal and sync the
   directory. Recovery must be idempotent if interrupted at any point.

Readers need a locking protocol preventing observation of partially written
pages; an initial prototype can serialize readers with writers. Do not reuse
the above as a multi-process guarantee until the OS locking semantics are
verified. Test each filesystem operation with short I/O and injected failures,
and terminate processes before and after each persistence boundary. Reopen
repeatedly during interrupted recovery and check against complete old/new
reference states. Validate same-directory rename and directory sync on real
Linux, Windows and macOS systems; document filesystems and power-loss models.

## Experimental read-only page cache

Source library ID 11 is implemented in GUBID and depends explicitly on
source library 9 and bundle 7. Import it with `gubid stdlib-source
build/compiled-data/page-cache.sqlite 11` and build it with `gubid
library-build`, passing the page-library manifest with `--library`.
Linkage must match the page library. It is not automatically bound by the
standard-library catalog.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | create | database file, capacity, expected identity, scratch buffer | cache handle |
| 2 | release | cache | 0 |
| 3 | read | cache, page index, destination buffer | 1 on hit, 0 on miss |
| 4 | refresh | cache, scratch buffer | 0 |
| 5 | capacity | cache | number of slots |
| 6 | page count | cache | last validated database page count |
| 7 | invalidate | cache | 0 |
| 8 | database handle | cache | bound file handle |
| 9 | database identity | cache | validated database identity |
| 10 | generation | cache | current positive generation |

Creation requires an already opened, exclusively locked database that has
been recovered, a positive capacity and identity, and a 4096-byte scratch
buffer. It validates the header, identity and physical length. The cache owns
one private byte buffer of `64 + capacity * 4104` bytes and borrows the file
handle; releasing the cache does not close the file. The file, cache, scratch
and destination handles must belong to the same loaded positioned-file runtime.
Do not access or modify the cache's underlying buffer directly.
Operations 8 through 10 require an active cache and the bound file's exclusive
lock. The returned file handle is borrowed, not a new handle or lock.
Invalidation and refresh advance the generation; exhaustion disables the
cache and fails rather than wrapping. The generation detects observed cache
invalidation, not direct file mutations or an unlock and relock.

Reads require the bound file still to hold its exclusive lock and use a
distinct 4096-byte destination. Hits copy from the cache; misses read through
page library 9, then copy into a round-robin replacement slot. Lookup scans
the slots linearly; replacement is not LRU. A failed disk read does not evict
an existing slot, but may partially modify the destination. The cache is
single-threaded, read-only and nonpersistent: it has no dirty-page tracking,
writeback, allocation policy or automatic journal coordination.

The caller **must invalidate every cache bound to the file before any file
mutation or before releasing its lock**, then refresh after a successful
change and before reading. After validating the cache handle, refresh keeps the
cache invalid on failure, including an invalid scratch buffer or failed header,
length, identity or lock validation; it clears old entries and updates the page
count only on success. A cache cannot detect unobserved writes or an unlock
and relock between calls. After an uncertain transaction or recovery failure,
discard the cache, reopen and recover the database, and create a new cache.
These requirements are not enforced across independent processes or cache
instances. This is a cache building block, not a transactional pager.

Linux tests cover randomized reference reads, replacement order, invalidation,
failed refresh and read, multiple cache instances, and coordinated journaled
writes and growth, with static and shared GUBID consumers. The user reported
that native Windows validation passed for this milestone. Journal publication
and automatic recovery still fail closed on Windows.

## Experimental slotted record pages

Source library 12 provides an in-memory page format for variable-length byte
records. Import it with `gubid stdlib-source PATH 12` and build it with the
library 9 manifest; its positioned-buffer handles must come from the same
loaded runtime. It is not automatically bound by the standard catalog.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | initialize | page | 0 |
| 2 | validate | page | live record count |
| 3 | insert | page, source, source offset, length | slot ID |
| 4 | size | page, slot ID | record length |
| 5 | read | page, slot ID, destination, destination offset | bytes copied |
| 6 | delete | page, slot ID | 0 |
| 7 | compact | page, scratch page | 0 |
| 8 | slots | page | allocated slot count |
| 9 | free | page | contiguous free bytes |
| 10 | replace | page, slot ID, source, source offset, length | 0 |
| 11 | is live | page, slot ID | 1 if live, 0 if vacant |

Pages and compaction scratch buffers are exactly 4096 bytes; source and
destination buffers must be distinct from the page. A 32-byte header contains
the `GUBIDS01` marker, slot count, live count and data boundary. Each 16-byte
slot contains nonnegative little-endian int64 offset and length; offset zero denotes a
vacant slot. The directory grows upward and data downward. Empty records are
valid. Validation checks bounds, counts, vacant slots and pairwise overlap of
nonempty records, with quadratic worst-case work across at most 254 slots.

Slot IDs survive replacement and compaction but are reused after deletion:
they are not durable identities or generation-checked references. Iterate
allocated IDs using `slots` and `is live`; out-of-range IDs are errors. Deletion and
shorter replacement leave holes; compaction reclaims them using a distinct
scratch page. Free space excludes potential reclamation and a new slot needs
16 bytes of directory space, though a vacant slot can be reused. A growing
replacement needs contiguous space for the entire new record, even if its old
space could otherwise be reclaimed. Delete and compaction do not promise
secure erasure.

The page has no checksum, schema, overflow records, ordering or index. All
operations are single-threaded and work only on caller-owned buffers; they do
not write files or provide atomicity, crash recovery or cache coordination.
Before persisting a modified page, invalidate every bound cache and use an
appropriate journaled transaction. As with other experimental formats, do not
use it to replace the SQLite code store. Linux tests exercise malformed pages,
slot boundaries, randomized insert/replace/delete/compact sequences, direct
page-I/O reopen, a journaled update with cache invalidation, and static/shared
consumers. The user reported native Windows validation passed for this library
and the single-page map milestone (`20261222-130118-b428c115`).

## Experimental single-page numeric-key map

Source library 13 implements a checked map using library 12's slotted record
format. Import it with `gubid stdlib-source PATH 13` and build it with the
library 12 manifest and its transitive dependencies. It is not automatically
bound by the standard catalog. All buffers must belong to the same loaded
positioned-file runtime.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | validate | page | key count |
| 2 | find | page, key | slot ID, or -1 if absent |
| 3 | size | page, key | value length |
| 4 | read | page, key, destination, destination offset | bytes copied |
| 5 | put | page, key, source, source offset, length, scratch | 1 if inserted, 0 if replaced |
| 6 | delete | page, key | 1 if deleted, 0 if absent |
| 7 | next | page, lower bound | least key strictly above bound, or 0 |
| 8 | compact | page, scratch | 0 |
| 9 | floor | page, upper bound | greatest key at or below bound, or 0 |
| 10 | initialize | page | 0 |
| 11 | partition | source, left, right, positive pivot | number of keys on left |
| 12 | merge | left, right, output | number of merged keys |

Keys are positive signed int64 values; zero is reserved as the iteration
sentinel. Values are arbitrary bytes and may be empty. `next(page, 0)` starts
ascending iteration. Descending iteration can start at `floor(page,
INT64_MAX)`, then use `floor(page, previous_key - 1)` until zero. `find`
returns an implementation slot, not a durable identity; slots can be reused.
`size` and `read` reject missing keys. Page and scratch are 4096-byte buffers;
put's page, source and scratch must be distinct, and read's destination must
differ from the page. Put stages the key and value in scratch before modifying
the page; scratch contents can change even if insertion subsequently fails.

Each map record consists of an eight-byte little-endian positive int64 key
followed by value bytes. Map validation checks the slotted page, minimum record
length, positive keys and duplicates. It is a view over the record-page format:
empty record pages have no separate map type tag, and direct record operations
can create records that are invalid maps. Lookup and ordered iteration scan
slots rather than maintaining a sorted directory; validation itself can take
quadratic time. Consequently repeated iteration is expensive and this is
neither a B-tree nor a multi-page index. Record-page fragmentation, slot reuse,
compaction and growth limitations apply.

Partition copies keys at or below the pivot to the left output and greater keys
to the right; either side may be empty. Merge accepts two valid maps with
disjoint keys whose combined records fit one page. It checks conflicts and
capacity before changing its output. Inputs and outputs must all be distinct
4096-byte buffers; input maps are unchanged. Outputs are overwritten, and
callers must discard them after an unexpected failure during copying. These
operations do not allocate disk pages, choose tree separators, update parent
indexes or make multi-page changes atomic.

There is no schema, checksum, concurrency control, transaction or automatic
cache coordination. The caller must invalidate all bound caches and use the
existing journal protocol before persisting changes. Linux tests compare
randomized operations and bidirectional bounds with a reference map, reject
corrupt keys, test partition/merge boundaries, exercise journaled updates,
partition growth and merge shrink, and recover deliberately interrupted growth
and shrink. Static/shared consumers are tested. These simulated interruptions
do not establish power-loss durability. The user reported native Windows
validation passed for this milestone (`20261222-130118-b428c115`); journal
publication and automatic recovery remain unsupported there.

## Experimental key-range routing pages

Source library 14 is built with the source-library 9 manifest. It represents
one routing page in a caller-owned 4096-byte buffer; it does not allocate or
read its child pages.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | initialize | page, initial child | 0 |
| 2 | validate | page | entry count |
| 3 | route | page, positive key | child page index |
| 4 | upper | page, entry index | inclusive upper key |
| 5 | child | page, entry index | child page index |
| 6 | split | page, entry index, pivot, new right child | 0 |
| 7 | merge | page, left entry index | removed right child |
| 8 | replace child | page, entry index, new child | previous child |

The page has marker `GUBIDI01`, a little-endian entry count and two reserved
zero int64 fields in its 32-byte header. Each 16-byte entry stores an inclusive
upper key and a positive child page index. Up to 254 entries partition the
positive int64 key space: the first lower bound is zero, upper bounds increase
strictly, and the final bound is `INT64_MAX`. Child indexes are unique and
bounded by the page-I/O maximum, but routing-page validation alone does not
check physical file length, child contents, self-reference or cycles.

Split replaces one range with `(old lower, pivot]` using its original child
and `(pivot, old upper]` using the new child; both ranges must be nonempty.
Merge combines adjacent ranges, retains the left child and returns the
removed right child. The caller must partition or merge the child contents
consistently and journal all affected pages; these operations change only the
in-memory routing page. Replace rejects a child already used by another entry.
Validation is quadratic in the number of entries, and there is no checksum,
allocation policy, balancing or automatic transaction coordination.

## Experimental checked two-level reader

Source library 15 composes libraries 9, 11, 13 and 14. It requires a recovered,
exclusively locked database and a valid page cache, following the cache
invalidation and handle-runtime rules. Build it with matching cache, map and
routing manifests and their transitive dependencies.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | verify | cache, root page, root buffer, leaf buffer | total key count |
| 2 | find | cache, root page, key, root buffer, leaf buffer | child page, or 0 if absent |
| 3 | size | cache, root page, key, root buffer, leaf buffer | value length |
| 4 | read | cache, root page, key, root buffer, leaf buffer, destination, offset | bytes copied |
| 5 | next | cache, root page, lower bound, root buffer, leaf buffer | least greater key, or 0 |
| 6 | floor | cache, root page, upper bound, root buffer, leaf buffer | greatest key at or below bound, or 0 |

The root is a nonzero routing page and every child must be an in-file map page
distinct from the root. Verification checks the root, every referenced map,
and every leaf key against its routing range, including leaves unrelated to a
requested lookup. Empty leaves are valid. Unreferenced pages, global ownership,
external metadata and checksums are not validated. Root and leaf buffers must
be distinct 4096-byte buffers, distinct from the private cache buffer; a read
destination must differ from all three. Scratch buffers and cache entries may
change even if an operation fails. Missing `size` and `read` requests fail;
zero is reserved as the `find` and scan sentinel.

Every operation validates all referenced pages; scans then revisit the leaves,
so this is intentionally expensive, not a production tree implementation. It
has no persistent root catalog, updates, allocation, balancing, multi-level
traversal or automatic transaction coordination. The caller must prevent
concurrent mutation and unlock/relock and invalidate every cache before
changes. Linux tests exercise randomized lookups and ordered scans, invalid
ranges and children, a journaled leaf split and cache refresh, and
static/shared consumers. The user reported native Windows validation passed
for this milestone (`20261222-131758-3c60b0f3`).

## Experimental staged two-level updates

Source library 16 composes libraries 9, 11, 13, 14 and 15. Import it with
`gubid stdlib-source DB 16` and build it with the reader manifest and all
required transitive source-library manifests, using matching linkage. It
prepares caller-owned page buffers only: it never writes a file, reserves a
page, commits a journal or updates a cache.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | put | cache, root page, key, source, source offset, length, root buffer, leaf buffer, staged leaf, scratch | affected leaf page |
| 2 | delete | cache, root page, key, root buffer, leaf buffer, staged leaf | affected leaf page, or 0 if absent |
| 3 | split | cache, root page, key, pivot, new child, root buffer, leaf buffer, left output, right output, root output | original leaf page |
| 4 | merge | cache, root page, key, root buffer, left buffer, right buffer, root output, leaf output | retained left child |
| 5 | split and put | cache, root page, key, source, source offset, length, pivot, new child, root buffer, leaf buffer, left output, right output, root output, scratch | original leaf page |
| 6 | merge and delete | cache, root page, range key, root buffer, left buffer, right buffer, root output, leaf output, delete key | retained left child |
| 7 | initialize | cache, root output, leaf output | root page 1 |
| 8 | choose split pivot | cache, root page, key, value length, root buffer, leaf buffer | inclusive pivot |
| 9 | verify complete fixed-root tree | cache, root buffer, leaf buffer | total key count |
| 10 | fits put | cache, root page, key, value length, root buffer, leaf buffer | 1 if it fits after compaction, otherwise 0 |
| 11 | merge with relocation | cache, root page, range key, root, left, right, tail, root output, merged output | original right child |
| 12 | merge and delete with relocation | operation 11 arguments, delete key | original right child |
| 13 | fits merge after delete | cache, root page, range key, delete key, root, left, right | 1 if it fits after deletion, otherwise 0 |

Operations 1–6 and 8–13 first verify the entire root and its referenced leaves
using library 15. Put removes any previous value from a copy of the routed leaf,
then compacts the copy before inserting the new value. It can still fail if
the new value does not fit, and does not automatically split. Delete returns
0 when absent. Split
partitions the selected leaf at an inclusive pivot and updates a root copy;
the new right child must equal the current file page count. Merge combines the
selected leaf and its immediate right neighbor, retaining the left child; the
right child must be the physical final page and both maps must fit in one
page. Split and put prepares the split and its triggering insert or
replacement in the same outputs, so the caller can include all changes in one
growth commit. Its pivot is chosen by the caller; an unbalanced selection can
still leave insufficient space. Merge and delete removes an existing positive
delete key from either selected leaf before merging, so its space can be
reclaimed, and prepares both changes for one shrink commit. A missing delete
key, including one outside the selected pair, is an error. Empty leaves are
valid. The selection key determines a range and need not be present for split
or merge.

Initialize requires an active, exclusively locked cache for a dedicated
header-only database with exactly one page. It stages an empty routing root
for page 1 and empty map leaf for page 2; it does not reserve or write those
pages. The caller must journal a growth from one to three pages with the new
header and both outputs before using the tree. Root page 1 is a bootstrap
convention, not an on-disk root catalog or evidence of exclusive ownership.

Choose split pivot considers the proposed insert or replacement and compacted
record sizes, selects a valid separator that minimizes the larger resulting
page, and chooses the smallest pivot on ties. Empty sides are permitted. It
rejects an unsplittable range, full routing root, exhausted append limit, or
an update that cannot fit either page. The caller must still supply valid
source and output buffers and use split-and-put under the same lock and stable
database state. The planner verifies the whole tree and repeatedly scans the
leaf; it is deliberately expensive and is not general tree balancing.

Verify complete fixed-root tree validates the root at page 1 and every
referenced leaf, then requires their distinct page indexes to account for every
page except the header and root. It rejects orphan pages and is suitable only
for this dedicated single-tree layout. It cannot establish that external
metadata or another file does not refer to these pages, and is not a general
catalog or allocator. Other staging operations do not invoke this stricter
check automatically.

Fits put computes the required compacted space, including retained slot
directory entries and reuse of vacant slots. It validates the value length but
does not validate a source buffer or reserve space. Its result is only valid
while the database and lock remain stable.

Relocating merge combines the selected left range with its right neighbor.
If either is the physical tail, it retains the other page. Otherwise it stages
the tail leaf in the tail buffer and updates the staged root to move that
leaf to the original right page. The merged output is written to the retained
page; operation 11 returns the original right page whether or not that page is
ultimately retained. Operation 12 first deletes a key from either leaf and
requires it to exist. Both require all six page buffers to be distinct. They
stage changes only: callers must establish complete page ownership and journal
the header, root, affected retained pages and removed tail together.
Operation 13 measures the compacted live records of a selected adjacent pair
without changing it. The delete key must exist in the pair; a missing key and
other bounds violations raise the same bounds error. Its result is valid only
while the locked database remains stable.

All listed page and scratch buffers must be distinct 4096-byte buffers and
distinct from the cache's private buffer. The source of put or split and put
must also be distinct from those buffers and the cache buffer. Use handles
from the same runtime.
Buffers and cache entries may be modified even on failure; discard all staged
outputs on failure.

The caller must hold the required exclusive database lock continuously from
verification and staging through commit. It must ensure that the root and
affected pages are exclusively owned by this tree and that removing the tail
cannot invalidate another structure: verification does not check unreferenced
pages or global ownership. Do not change the database or relevant buffers
between staging and commit. There is no generation check or automatic
coordination with other caches.

To persist changes, explicitly prepare library 10's journal inputs and
replacement pages, including the updated header for growth or shrinkage.
Invalidate **every** cache before mutating the database or unlocking; commit
the affected pages with the appropriate fixed-page, growth or shrink operation,
then refresh caches after success. Follow the journal's locking, trusted
directory and failure rules below. After an uncertain outcome, discard caches,
reopen and recover before reading again. Journal publication and automatic
recovery of an existing journal fails closed on Windows; the no-journal
discovery path passed native Windows tests.

Linux tests cover staged and journaled updates, split and put in one growth
commit, merge and delete in one shrink commit, empty-tree bootstrap and reopen,
space-aware pivot selection, orphan detection, capacity and alias failures,
repeated reopen against a reference map, static and shared consumers, and
simulated interrupted growth and shrink recovery. These are not power-loss
durability proofs. Native Windows staging tests passed; journal-dependent
success and recovery tests were skipped. This is not a full B-tree, allocator, root catalog, pager or
transaction manager; verification remains deliberately expensive.

## Experimental journaled single-tree coordinator

Source library 17 composes libraries 9, 10, 11 and 16 and their transitive
dependencies. Import it with `gubid stdlib-source DB 17` and build it with
matching staging and journal manifests. It operates on one dedicated fixed-root
tree, rooted at page 1, using caller-supplied handles and work buffers.

In the table, `C` is the int64 prefix `(cache, database file, journal file,
database identity, transaction ID)`; `P` is the text suffix `(directory,
database name, temporary journal name, published journal name)`. All
remaining arguments are int64 handles, lengths or keys.

| ID | Operation | Parameters between C and P | Result |
| --- | --- | --- | --- |
| 1 | put | key, source, offset, length, page, root, leaf, staged leaf, scratch, index8 | affected leaf |
| 2 | delete | key, page, root, leaf, staged leaf, index8 | affected leaf, or 0 if absent |
| 3 | split and put | key, source, offset, length, page, root, leaf, left output, right output, root output, scratch, index24, replacement16k | original leaf |
| 4 | merge and delete | range key, delete key, page, root, left, right, root output, leaf output, index32, replacement12k | retained leaf |
| 5 | initialize | page, root output, leaf output, index8, replacement12k | root page 1 |
| 6 | automatic put | key, source, offset, length, page, root, leaf, staged/left output, right output, root output, scratch, index8, index24, replacement16k | original leaf |
| 7 | merge and delete with relocation | range key, delete key, page, root, left, right, tail, root output, merged output, index32, index40, replacement12k, replacement16k | retained leaf |
| 8 | merge with relocation | range key, page, root, left, right, tail, root output, merged output, index32, index40, replacement12k, replacement16k | retained leaf |
| 9 | automatic delete | delete key, page, root, left, right, tail, root output, merged output, index8, index32, index40, replacement12k, replacement16k | affected leaf, or 0 if absent |

Initialization requires a dedicated header-only file and journals growth to
three pages. The other operations validate the complete single-tree layout,
including absence of orphan pages. Put and delete journal one existing leaf.
Split and put chooses a size-aware pivot and journals root, leaf, header and
one appended leaf in a single growth commit. Merge and delete journals the
root, retained leaf, header and final physical leaf in one shrink commit;
the range key must select the left neighbor of that final leaf. Operations 7
and 8 allow any adjacent pair: they journal the tail preimage and, when needed,
copy the final leaf into the vacated page while shrinking the file.
The merged leaves must fit on one page after any deletion. Automatic put
uses the fit check to choose the fixed-page or split path. It does not catch
unrelated errors as capacity failures. A missing delete returns 0 without
using the journal or invalidating the cache.
Automatic delete tries the right neighbor first and then the left if necessary,
and merges only if the result fits; a single leaf or oversized neighbors use
fixed-page deletion. It returns the leaf retaining the deleted key's range,
or 0 if absent. This is not general tree rebalancing.

Page and scratch buffers are exactly 4096 bytes; index buffers are exactly
8, 24, 32 or 40 bytes as named, and replacement buffers are exactly three or four
pages. Every buffer, including the source and private cache, must be distinct
and come from the same runtime. The file handles must be distinct and exclusively locked;
the database handle and identity must match the active cache. The caller must
recover before starting, provide a unique private empty temporary journal and
stable designated journal name in a trusted directory, and invalidate all
*other* caches before invoking a mutating operation. There must be no concurrent
changes. Library 17 invalidates its own cache just before journal publication
and refreshes it after success. On a journal or refresh error the outcome may
be uncertain: discard caches, close and reopen, and perform journal recovery
before access. The caller still owns all handles and buffers.

Linux tests cover bootstrap, fixed and automatic writes, split and merge
commits, repeated reopen against a reference map, mismatched handles and
identities, aliases, orphan pages, publication failure, interrupted relocation and
static/shared consumers. Relocating merge tests exercise every ordering of
the tail and merged pages and randomized explicit and automatic
multi-merge/reopen sequences.
Windows cross-compilation is tested; journal publication and
automatic recovery fail closed on Windows, so native Windows writes are not
supported. These limited operations do not constitute a general pager,
multi-operation transaction manager, arbitrary allocator, balanced multi-level
tree, typed record store or migration-ready code database. They do not prove
power-loss durability.

## Experimental bounded page write set

Source library 18 composes libraries 9, 10 and 11. Import with `gubid
stdlib-source DB 18` and build with matching journal and cache manifests,
including their transitive dependencies. It borrows an active cache and
stages a bounded number of existing non-header pages, without writing the
database until commit. Resize commits accept a caller-supplied header and,
for growth, complete appended page images; new pages are not individually
readable or stageable through the write set before commit.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | create | cache, capacity | write-set handle |
| 2 | release/abort | write set | 0 |
| 3 | count | write set | number of staged pages |
| 4 | read | write set, page index, destination | 1 if staged, 0 if original |
| 5 | stage | write set, page index, source | 1 if inserted, 0 if replaced |
| 6 | unstage | write set, page index | 1 if removed, 0 if absent |
| 7 | commit | write set, journal file, transaction ID, scratch, indexes, replacements, directory, database name, temporary name, published name | committed page count |
| 8 | capacity | write set | maximum staged pages |
| 9 | cache | write set | borrowed active cache handle |
| 10 | commit growth | write set, journal file, transaction ID, scratch, indexes, replacements, new page count, directory, database name, temporary name, published name | staged existing-page count |
| 11 | commit shrink | same as growth | staged existing-page count |
| 12 | stage batch | write set, indexes, images | number of newly staged pages |
| 13 | update batch | write set, removal indexes, indexes, images | resulting staged-page count |

Capacity and transaction ID must be positive. The private write-set buffer
uses `72 + capacity * 4104` bytes and must not be modified by callers. Page
indices must be in `1..page_count-1`, and source and destination buffers must
be exactly 4096 bytes and distinct from the cache and write set. Staging
copies the image; repeated staging replaces it, and unstage discards it.
Reads fall back to the cache and may modify the destination on failure.
Release aborts without closing the cache.

Batch staging takes a nonempty, strictly increasing list of 64-bit page
indices and an equally ordered array of page images, exactly eight and 4096
bytes per entry respectively. The buffers must be distinct from each other,
the cache and the write set. Replacements and insertions are applied to a
private copy; invalid input or insufficient capacity leaves the original set
unchanged. Batch staging temporarily allocates another full write-set buffer
and one 4096-byte page. It does not publish to the database.
Batch update uses the same isolation and memory requirements, first removing
the strictly increasing removal IDs and then staging the ordered images.
Both lists may be empty individually, but not together; their buffers must
all be distinct. Removing an unstaged valid page is a no-op, and an ID may
appear in both lists to replace it. Any validation or capacity failure leaves
the original set unchanged.

For a nonempty commit, scratch is exactly 4096 bytes, indexes exactly eight
bytes per staged page, and replacements exactly 4096 bytes per staged page.
These buffers, the cache and the write set must be distinct and from the
same positioned-file runtime. The journal and database file handles must be
distinct and exclusively locked. The caller supplies the same trusted,
stable path names and private temporary journal required by library 10.
An empty commit requires a positive transaction ID but does not use or
validate the journal, buffers or paths. Either successful commit consumes
the set; release it afterward.

For growth, the new page count must exceed the original count. Indexes must
hold `8 * (1 + staged_count)` bytes; replacements must hold
`4096 * (1 + staged_count + new_count - old_count)` bytes. The caller
preloads a valid replacement header in the first page and contiguous appended
page images after the header and staged-page slots. For shrink, the new count
must be positive and smaller than the original. No staged page may be in the
removed tail. Indexes must hold `8 * (1 + staged_count + old_count - new_count)`
bytes, and replacements must hold `4096 * (1 + staged_count)` bytes; preload
the replacement header. In both operations the header must declare the new
count and the original identity. The implementation fills the indexes and
staged-page slots, preserving growth images; shrinking journals every removed
tail page. Journal entry and page limits apply. Resize always uses the journal,
even when no existing non-header page is staged.

The caller must recover first, hold the exclusive database lock continuously,
prevent all direct or concurrent mutation, and invalidate every other cache
before committing. The set binds the cache handle, file handle, identity,
page count and generation; invalidation or refresh makes the old set stale.
These checks cannot detect a direct write or an unlock/relock without cache
invalidation. For a nonempty commit, the set becomes inactive before cache
invalidation and journal publication; the cache refreshes only after success.
After a failure at or after this point, discard caches, close and reopen, and
recover before access. Buffer contents can change even on earlier failure.
Linux tests cover staging, abort, randomized operations, fixed and resize
commits, interrupted recovery and static/shared consumers. Earlier native
Windows staging, abort and fail-closed tests passed; the new resize and batch
staging operations still need native validation. Successful commit and recovery tests are skipped.
Windows journal publication and existing-journal recovery remain
unsupported. This is not a general transaction manager or durability proof.

## Experimental write-set-aware fixed-root tree

Source library 19 composes libraries 9, 11, 13, 14 and 18. Import it with
`gubid stdlib-source DB 19` and build it with matching write-set, map and
routing manifests and their transitive dependencies. It reads staged pages
before original pages and supports multiple fixed-leaf edits in one write
set. It can select a size-aware split pivot, plan a split-and-put and validate
and commit staged split or merge resizes; it does not allocate pages.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | verify | write set, root buffer, leaf buffer | total keys |
| 2 | find | write set, key, root buffer, leaf buffer | leaf page, or 0 if absent |
| 3 | read | write set, key, root buffer, leaf buffer, destination, offset | bytes copied |
| 4 | put | write set, key, source, offset, length, root buffer, leaf buffer, scratch | affected leaf page |
| 5 | delete | write set, key, root buffer, leaf buffer | affected leaf page, or 0 if absent |
| 6 | size | write set, key, root buffer, leaf buffer | value length |
| 7 | next | write set, lower bound, root buffer, leaf buffer | least greater key, or 0 |
| 8 | floor | write set, upper bound, root buffer, leaf buffer | greatest key at or below bound, or 0 |
| 9 | commit | write set, journal file, transaction ID, scratch, indexes, replacements, root buffer, leaf buffer, directory, database name, temporary name, published name | committed page count |
| 10 | verify resize | write set, new page count, root buffer, leaf buffer, replacements | total resulting keys |
| 11 | commit resize | write set, journal file, transaction ID, scratch, indexes, replacements, new page count, root buffer, leaf buffer, directory, database name, temporary name, published name | staged existing-page count |
| 12 | plan split and put | write set, key, source, offset, length, pivot, root, leaf, left output, right output, scratch | original leaf page |
| 13 | choose split pivot | write set, key, value length, root, leaf | inclusive pivot |
| 14 | plan merge | write set, range key, root, left, right, tail, merged | original right leaf page |
| 15 | plan merge and delete | write set, range key, root, left, right, tail, merged, delete key | original right leaf page |
| 16 | fits put | write set, key, value length, root, leaf | 1 if it fits after compaction, otherwise 0 |
| 17 | fits merge after delete | write set, range key, delete key, root, left, right | 1 if it fits after deletion, otherwise 0 |
| 18 | stage split and put | write set, key, source, offset, length, root, leaf, left, right, scratch, indexes, images | original leaf page |
| 19 | stage merge and delete | write set, range key, root, left, right, tail, merged, delete key | original right leaf page |
| 20 | automatic put | same as operation 18 | 0 for an in-place put, 1 for a staged split |
| 21 | automatic delete | write set, key, root, left, right, tail, merged | 0 if absent, 1 for in-place delete, 2 for a staged merge |

Every operation validates the complete staged fixed-root tree: the root is
page 1, all remaining non-header pages are uniquely owned leaves, and every
leaf key is within its root range. Keys are positive; scan bounds may be zero.
Root, leaf and put
scratch buffers must be distinct 4096-byte buffers; source or destination
must also be distinct from them and from the write set and cache. All handles
must belong to the same runtime. Work buffers can be modified on failure.
Put compacts a private leaf image before staging it; an oversized value or
full write set fails without publishing that leaf. Delete of an absent key
does not stage a page. Repeated edits to a leaf see previous staged edits.

The caller controls the write set and must satisfy its locking, cache,
ownership and failure rules. Operation 9 validates the tree immediately
before calling library 18 commit, with the same buffer, path and uncertain
outcome requirements. Empty commits still validate the tree. Direct library
18 writes can violate tree invariants; library 18 commit does not validate
them. The exclusive lock must remain held
throughout, and all other caches must be invalidated before commit. This
prototype uses expensive full-tree validation on each operation; ordinary
put/delete operations must fit existing leaves.

For resize, stage the resulting root and any changed retained leaves in the
write set. Prepare the replacement header and, for growth, appended leaf pages
in the library 18 resize layout. Operation 10 validates the proposed page
count, header, complete resulting tree and key ranges, reading new leaves from
the replacement buffer. Operation 11 performs that validation before calling
the appropriate resize commit. In addition to library 18's buffer rules,
root, leaf, scratch, indexes and replacements must be mutually distinct.
The shrink commit rejects staged pages in the removed tail, even though
operation 10 alone does not check the staged tail. This interface cannot
stage or read appended pages individually or allocate pages.
Operation 13 picks a size-aware pivot using the staged leaf and proposed value.
Operation 12 plans a split and put from
the current staged tree into caller-owned root, left and right buffers without
modifying the write set. The caller stages the root and left image, places
the right image in the appended-page slot, then uses operation 11 to validate
and commit. The appended page index is the original page count. All source
and work buffers must be distinct from each other, the set and the cache.
Planning may modify work buffers on failure; staged pages remain unchanged.
Operation 18 chooses the pivot and plans a split-and-put, then atomically
stages the root and left image using library 18 operation 12. Its distinct
batch buffers must be exactly 16 and 8192 bytes. The right buffer contains the
appended leaf for a growth commit. Before that commit, the staged root refers
to a page beyond the current file, so ordinary tree operations cannot validate
the incomplete tree; use the resize verifier and commit. If planning or
staging fails, the write set is unchanged, but work buffers may be modified.
Operation 20 first checks whether the put fits the existing leaf and stages it
in place if possible; otherwise it uses operation 18. The left, right and
batch buffers are unused for an in-place put. A return of 1 requires the
growth-commit workflow above; a return of 0 can use the normal fixed-size commit.
Operations 14 and 15 plan an adjacent merge with optional deletion, reading
all leaves—including any physical tail to relocate—through the write set.
They mutate only the supplied buffers, not the set, and return the original
right leaf page. Let `L` and `R` be the original left and right pages and `T`
the original last physical page. Stage the resulting root and merged leaf at
`R` if `L == T`, otherwise at `L`. If neither leaf was `T`, also stage the
tail buffer at `R`. Unstage `T` if it was previously staged, since the shrink
commit rejects staged pages in the removed tail. Library 18 operation 13 can
apply that removal and the resulting retained-page images atomically, so a
capacity or validation failure cannot leave a partially staged merge. Then
prepare the shrink buffers and use operation 11. Operation 19 performs this
merge-and-delete staging automatically, including tail removal and relocation.
It allocates temporary batch buffers as well as the write-set copy used by
library 18. The resulting staged tree describes a smaller file and must be
completed using the resize verifier and shrink commit. All work buffers must
be distinct; failures may modify them without changing the set.
Operation 21 tries the right neighbor first, then the left if necessary, and
merges the first pair that fits after deletion. A result of 2 requires the shrink
commit workflow; 0 or 1 requires no resize. Buffers not used on the selected
path are not validated.

Linux tests exercise randomized
read-your-writes, capacity and corruption failures, batch commit and reopen,
simulated interrupted batch recovery, caller-staged split/merge commits,
automatic edit sequences with growth, shrink and reopen against a reference
map, static/shared consumers and Windows cross-compilation. Native Windows
staging, validation, fail-closed commit and consumer tests passed for the
earlier fixed-size operations. Resize operations still need native Windows
validation; successful journal publication is unsupported there.

## Experimental journal preparation, validation and limited replay

Source library ID 10 is implemented in GUBID and depends explicitly on
source library 9 and bundle 7. Import it with `gubid stdlib-source
build/compiled-data/journal.sqlite 10`; build it with `gubid library-build`
and `--library` pointing to the page-library manifest. Linkage must match
the page library. The format and transaction operations remain provisional.

The file is a header page, then one or more pairs of descriptor and original
data pages, followed by a completion footer. Header, descriptor and footer
pages have magic `GUBIDJ01`, `GUBIDR01` and `GUBIDE01`, respectively; bytes
8–11 hold the little-endian page size, bytes 12–15 and 48–4091 are zero,
and the final four bytes contain an Adler-32 check of the first 4092 bytes.
Four nonnegative little-endian int64 fields occupy bytes 16–47:

| Page | Four fields |
| --- | --- |
| Header and footer | Database identity, original page count, transaction ID, entry count |
| Descriptor | Database identity, transaction ID, original page index, checksum of the entire original data page |

Database identity and transaction ID must be positive. The original page
count is bounded by the maximum representable file length; entry count is
positive, no greater than the original page count or `(MAX_PAGES - 2) / 2`.
Descriptors must have strictly increasing page indexes below the original
page count. The footer must match the header; the exact file length must be
`2 + 2 * entry_count` pages. A descriptor's checksum covers all 4096 bytes
of its data page, including its last four bytes. Adler-32 is a non-cryptographic
accidental-corruption check, not authentication or a guarantee against all
corruption; caller-supplied identities are not guaranteed unique.

| ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | initialize header | buffer, identity, original pages, transaction, entries | 0 |
| 2 | initialize descriptor | buffer, identity, transaction, page index, data checksum | 0 |
| 3 | initialize footer | buffer, identity, original pages, transaction, entries | 0 |
| 4 | checksum preimage | buffer | Adler-32 over all 4096 bytes |
| 5 | validate journal | journal file, buffer, expected identity | entry count |
| 6 | limited replay | database file, journal file, buffer, expected identity | 0 after file sync |
| 7 | prepare one preimage | database file, empty journal file, buffer, expected identity, transaction, page index | 0 after journal-file sync |
| 8 | prepare ordered preimages | database file, empty journal file, page buffer, expected identity, transaction, index buffer | 0 after journal-file sync |
| 9 | prepare and publish | operation 8 arguments, directory, database name, temporary name, published name | 0 after publication and directory sync |
| 10 | recover journal | database file, journal file, page buffer, expected identity, directory, database name, journal name | 0 after replay, database sync, removal and directory sync |
| 11 | commit fixed pages | operation 8 arguments, replacement buffer, directory, database name, temporary name, published name | 0 after publication, page writes, database sync, removal and directory sync |
| 12 | discover and recover | locked database file, page buffer, expected identity, directory, database name, journal name | 1 if recovered, 0 if absent |
| 13 | open and recover | database path, page buffer, expected identity, directory, database name, journal name | open, exclusively locked database handle |
| 14 | validate original header | locked journal file, page buffer, expected identity | original page count |
| 15 | replay header and resize | locked database file, locked journal file, page buffer, expected identity | 0 after restoration, resizing and database sync |
| 16 | prepare header journal | database file, empty journal file, page buffer, expected identity, transaction, index buffer | 0 after validation and journal sync |
| 17 | publish header journal | operation 16 arguments, directory, database name, temporary name, published name | 0 after publication and directory sync |
| 18 | commit header and growth | operation 16 arguments, replacement buffer, new page count, directory, database name, temporary name, published name | 0 after database sync, journal removal and directory sync |
| 19 | commit header and shrink | operation 16 arguments, replacement buffer, new page count, directory, database name, temporary name, published name | 0 after database sync, journal removal and directory sync |

The caller supplies a reusable 4096-byte buffer and must prevent concurrent
changes to both files throughout validation and replay. Operation 6 checks that
both handles record exclusive locks, validates the entire journal before
writing, and revalidates each preimage as it is loaded. It requires an intact
database header with the expected identity, the same actual and declared
page count as the journal's original count, and **no header-page preimage**.
It restores only existing non-header pages, then requests database-file sync.
It does not grow, truncate, initialize, or modify page zero; it rejects such
journals before writing. An invalid or partial journal is never applied.

Any I/O failure during replay may leave partially restored data. Leave the
journal intact, retain or reacquire exclusive locks, and retry with the same
files; repeated replay is tested. The operation never deletes the journal,
syncs a directory, publishes a journal, or establishes a commit point.
Locks are advisory on POSIX and runtime-recorded lock state does not protect
against noncooperating processes or path substitution. Linux tests inject
partial writes, an actual process exit during replay, and sync failure; they
do not prove power-loss durability. Fixed-page replay has also passed native
Windows tests, but publication and automatic recovery fail closed there.

The preparation operation also requires exclusive locks on both handles, an
intact database with the expected identity, a non-header page within its
unchanged length, and a distinct empty journal file. The caller must ensure
that the journal is a new, private temporary file, not another handle to the
database, and must prevent path substitution. It writes one preimage,
validates the completed file, and requests journal-file sync; it never
modifies the database. It does **not** publish the file or sync its directory.
On an error, the temporary journal may be partial or complete but unsynced;
discard it rather than publishing it. Linux tests inject partial writes,
process exit and sync failure during preparation as well.

Operation 8 extends preparation to multiple original pages. Its index buffer
contains a nonempty sequence of 8-byte little-endian unsigned integers with
the high bit clear. Page indexes must be strictly increasing, greater than
zero and below the validated page count. The page and index buffers must be
distinct; the caller must keep the index buffer unchanged throughout the
call. The entire list is checked before any journal write, then all
preimages are written and the completed journal is validated and synced.
As with operation 7, a failed call may leave a partial or unsynced temporary
journal; discard it. Linux tests exercise failures and process exits during
header, preimage, descriptor and footer writes, as well as a sync failure.
These tests do not establish publication safety or power-loss durability.

Operation 9 combines operation 8 with the handle-checked publication
primitive. It validates and syncs the completed journal before publishing,
checks that the database and temporary journal names in the supplied
directory correspond to the locked handles, publishes without replacement,
and requests directory sync. It does not modify the database. The caller
chooses the published name and must enforce its association with the
database, keep files and directory entries stable, and obey the trusted
directory assumptions in [FileIO.md](FileIO.md#reusable-byte-buffers).
On failure, the temporary journal may be partial or complete, and the
published name may already exist; do not write database pages. Inspect and
recover the uncertain outcome under the same locking protocol. Windows
fails closed before publication. Linux tests exercise partial writes,
sync/link/unlink failures and process exits, but do not prove power-loss
durability.

Operation 10 checks both locked file names and validates the journal before
dispatching based on its first page index: non-header journals use operation 6,
while page-zero journals use operation 15. It then rechecks the names,
removes the journal and requests directory sync after replay's database sync. If
replay fails, leave the journal intact and retry. If removal or directory
sync fails, the journal may already be absent; the recovered database was
synced before removal. A restart must inspect the designated journal name
under the database lock and retry recovery when it exists. This operation
does not itself discover or open files or clean orphaned temporary names.

Operation 11 implements an experimental, fixed-length transaction for
existing non-header pages only. The index buffer has the format required by
operation 8; the replacement buffer contains one 4096-byte page per index
in the same order. The page, index and replacement buffers must be distinct.
The caller must keep both input buffers unchanged, hold exclusive database
and journal locks, serialize readers, use a unique private empty temporary
file and a stable designated journal name, recover any existing published
journal before starting, and ensure the trusted directory cannot change.
The operation validates inputs, prepares and publishes the
preimages, writes replacements, requests database sync, removes the checked
journal name and requests directory sync. The header and file length are
never changed. Any failure makes the outcome uncertain: close and reopen,
then recover the designated journal if present before accessing the
database. A published journal can remain alongside an orphaned temporary
hard link if publication is interrupted; temporary-file cleanup requires
separate coordination.

Linux tests compare randomized page replacements with a reference image,
inject short writes and sync/link/unlink failures, and terminate processes at
publication, database-write, synchronization and removal boundaries.
Interrupted commits are reopened and replayed when a journal remains.
These tests do not model power loss or prove filesystem durability. Windows
fails closed before publication; this has passed native Windows tests.

Operation 12 discovers the designated journal relative to the directory of
an already opened and exclusively locked database, locks it if present,
performs operation 10 and closes the journal even when recovery fails. It
then validates the database header and expected identity. A corrupt,
unopenable or locked journal is an error, not absence. The return value
distinguishes recovery from a missing journal. Call it before accessing
pages after opening and locking the database. It cannot infer the correct
journal name, create or lock the database, clean orphaned temporary names,
or protect against an untrusted directory.
On Windows it now permits the checked no-journal case but fails closed when a
journal exists; native validation of the new path is pending. Linux tests
inject interruption and retry recovery.

Operation 13 takes a database path, scratch buffer, expected database identity,
directory, database name and designated journal name. It opens the existing
database read/write, acquires its nonblocking exclusive lock and performs
operation 12. On success it returns the still-open, still-locked database
handle; the caller owns it and must close it. On failure it closes the database
handle, including when locking or recovery fails. A cleanup error may replace
the original error. Recovery can have changed persistent state before an error,
so close, reopen and retry as appropriate. The directory/name must identify
the opened database, and all operation 12 limitations and trusted-directory
assumptions apply. On Windows, absence can now be checked before opening
successfully, but an existing journal still fails closed and closes the
database. Native validation of the new no-journal path is pending.

These operations are not a general transaction manager, allocation scheme,
or database engine.

Operations 14 and 15 support experimental header-changing and resizing
transactions. Operation 14 requires an
exclusively locked journal, validates every record and its footer, and
requires the first preimage to be page zero containing a valid database
header with the same identity and original page count as the journal. It
does not inspect or authenticate a database file. Operation 15 requires
distinct, exclusively locked database and journal handles and performs that
validation before writing. If the database is shorter than its original
length, it also verifies that the journal contains **every** missing page,
including any partially missing page, before modifying the database.
It revalidates and restores each journaled original page, restores the
original length, and requests database-file sync. A damaged current header
is permitted; identity is checked against the journal and original header,
not against the damaged current header.

The caller must independently associate the journal with the correct database
and keep both files stable; the handles alone do not prove that association.
IDs are not guaranteed unique and checksums are not authentication. A failure
can leave a partly restored database; retain the journal and retry under the
same locks. Linux tests exercise short writes, process exits, truncation and
sync failures, with repeat replay. Operation 15 itself neither publishes nor
removes the journal or syncs its directory.

Operations 16 and 17 prepare and publish journals like operations 8 and 9,
but require the strictly increasing index list to begin with page zero and
allow every original page to be included. Operation 16 also verifies the
resulting original header preimage. A failed preparation can leave a partial
temporary file that must not be published.

Operation 18 commits a header-changing transaction with optional contiguous
growth. The replacement buffer contains one full page per listed original
index, followed by every appended page in order. The first replacement must
be a valid database header with the expected identity and requested new page
count. The new count may equal or exceed the original count; use operation 19
for shrinking. Page, index and replacement buffers must be distinct and the
caller must keep the inputs unchanged. It validates the header and buffer
dimensions, prepares and publishes all original preimages, writes the
replacements and appended pages, syncs the database, removes the checked
journal and syncs the directory. All locking, trusted-directory and uncertain
outcome requirements of operation 11 apply. Operation 13 detects and recovers
either journal form on reopen. A published journal may still have an orphan
temporary hard link, requiring separately coordinated cleanup.

Operation 19 commits a strictly smaller positive page count. Its sorted index
buffer begins with page zero and must include every page in the removed tail,
as well as each retained page being changed. The replacement buffer contains
only the retained selected pages, in index order; removed pages have preimages
but no replacement. It validates complete tail coverage, input dimensions and
the new header before publication; then it publishes the journal, writes the
retained replacements, truncates the file, syncs it, removes the journal and
syncs the directory. All operation 18 locking, stable-buffer, path and
uncertain-outcome requirements apply. The journal-entry limit can prevent
shrinking a very large tail in one operation.

Linux tests compare randomized growth and shrink commits with reference images and inject
partial writes, link/unlink, sync and truncation failures and process exits,
including every short-write boundary in representative fixed-size, growth and
shrink commits, repeated interruption during automatic recovery of a truncated
file, and repeated interruption during recovery-on-open of a fixed-size
commit. They do not model power loss
or establish durability. Earlier native Windows tests cover header validation
and direct resize replay, as well as fail-closed publication and discovery.
Native Windows tests also cover the no-journal discovery path.
Successful publication and automatic recovery remain unsupported on Windows.
This is not a general transaction manager or pager.

Windows publication also needs a handle-sharing design that permits renaming
and removing the still-locked journal without losing identity checks. The
current CRT-opened handles do not establish that capability. Microsoft's
[`MoveFileExW`](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw)
documentation describes `MOVEFILE_WRITE_THROUGH` and explicitly discusses
flushing for copy-and-delete moves; it does not by itself establish the
crash-durability guarantees needed for this journal protocol. Do not treat
cross-compilation or a successful rename as proof of durability.

## Milestones and acceptance gates

1. **Foundation (started).** Binary values, positioned handle I/O, truncate,
   file sync and nonblocking locks exist. Add streaming, directory sync,
   richer metadata and cleanup semantics; verify Linux, Windows and macOS.
   Define interruption, path and permission behavior. Platform APIs may be
   native; do not describe them as GUBID-implemented logic.
2. **Language and standard libraries (started).** Extend loops/branching and
   typed user-library arguments and interim numeric buffers with scoped
   lifetime/resource cleanup, records, error propagation, and sufficient collections, text, integer and
   serialization functions for an actual GUBID engine. Recursive local calls
   are supported, but use an unchecked native stack; process-lifetime bytes
   and the remaining language and resource limitations are not sufficient.
3. **Pager and recovery.** Write and test an explicit versioned page format,
   page cache, allocation/free list, bounded positioned I/O and checks; then
   journal, locking and recovery. Inject crashes and short/failed I/O at every
   persistence boundary; reopen and assert either the complete old or complete
   new committed state, including sync failures and process termination.
4. **Ordered storage.** Implement B+ tree insertion, lookup, range cursor,
   delete/rebalance, overflow records and transactional indexes in GUBID.
   Differentially test randomized workloads against a simple reference model,
   including reopen, corruption and large files.
5. **Records and structured API.** Typed values and nullable fields, schema
   catalog and constraints, numeric identifiers, graph traversal/indexes,
   prepared operations and transactions. Test graph mutations and indexes
   together against a reference model.
6. **Optional future SQL.** If needed later: lexer/parser, binding, planning, execution and diagnostics;
   incrementally specify types, expressions, DDL, DML, joins, aggregates,
   indexes, constraints and transactions. Measure and document SQLite
   compatibility and deviations rather than claiming unrestricted parity.
7. **Interchange and migration.** Stream SQLite import/export through a
   separately licensed SQLite binding or external tool; define mappings for
   NULL, blobs, integers, floats, text, schema, constraints and unsupported
   features. Import into a new destination transactionally, validate counts,
   IDs, ordered edges and canonical semantic snapshots, and support rollback.
   Never overwrite the source. Compare representative code-database workloads
   and only switch the compiler after explicit approval and recovery testing.
8. **Release readiness.** Benchmarks against SQLite on small and large graph
   workloads, memory and disk usage, random and sequential access; fuzzing,
   corrupt-input handling, fault injection, real Windows/macOS/Linux runs,
   upgrade/downgrade policy, documentation and reproducible packages.

Each milestone must include focused tests, format/API documentation and
explicitly marked limitations. Broaden useful standard-library operations
when their library is implemented; do not confuse a foundation with a
production-quality database or promise durability without evidence.
