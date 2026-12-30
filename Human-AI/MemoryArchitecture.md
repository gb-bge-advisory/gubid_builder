# Proposed specialized memory and pointer families

The user wants more than one pointer/allocation family: at least numeric work
with efficient vectorized data access and conceptual complex objects. The
long-term memory semantics remain open. Bundle 5 implements the interim
checked int64 buffer API below; it does not establish a final pointer model or
performance guarantee.

## Implemented interim int64 buffers

Standard library ID 5 uses positive int64 handles for contiguous mutable int64
arrays. Its legacy API accepts integers, which may be copied freely; every
operation checks that the handle is currently live.
Allocation zero-initializes elements. `free` invalidates every copy of a handle;
handles are never reused during a process, including after cleanup. Unreleased
buffers are freed on normal program exit or an uncaught GUBID exception.
The runtime is single-threaded; sharing handles across concurrent native
threads is unsupported. It does not expose addresses, alignment contracts,
strides, views, SIMD guarantees, object references, or cross-library ownership.

| External ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | allocate | length | handle |
| 2 | length | handle | element count |
| 3 | get | handle, index | element |
| 4 | set | handle, index, value | 0 |
| 5 | fill | handle, start, count, value | 0 |
| 6 | copy | source handle, start, destination handle, start, count | 0 |
| 7 | free | handle | 0 |
| 8 | resize | handle, length | 0 |

Ranges use zero-based element indexes; empty ranges may start at the end.
Copy permits overlap. Resizing preserves the retained prefix and initializes
new elements to zero; on allocation failure, the old buffer is unchanged.
Invalid or freed handles and invalid indexes/ranges raise bounds exception 16.
Invalid lengths or exhausted handle IDs raise numeric-range exception 18;
allocation failure raises exception 13. Values and operations use int64.
Calls can be bound using `library-bind DB LOCAL_ID 5 EXTERNAL_ID --standard`;
the helper generates the local prototype. The native implementation is a
foundation callable from GUBID, not a GUBID-authored library. Explicit
release is needed for bounded memory in long-running programs.

## Typed checked buffer calls

Registry 16 adds distinct built-in numeric-buffer and byte-buffer handle types
and a `checked_call` graph operation. Bind the existing standard function as
usual, then use `checked_call` in place of `call_inferred`; its arguments have
the same ordered `{"value": ...}` form. The compiler checks the standard
binding and pinned signature, and substitutes the appropriate handle type for
handle arguments and allocator results. Numeric operations are library 5,
external IDs 1-8 in the table above. Byte-buffer operations are library 6,
external IDs 10-17: allocate, length, get, set, fill, copy, resize and free.
Registry 18 adds external ID 20, copying an entire immutable bytes value to a
checked byte buffer at the given offset. An invalid range raises a bounds error
before modifying the buffer.
The helper does not create type built-ins automatically: use
`ensure_builtins` for the handle types.

Handles can be copied, stored in locals and passed between local functions;
free invalidates all copies, and subsequent operations and double free fail
with a bounds exception. The two handle types cannot be mixed or implicitly
converted to or from int64. There is no null handle or checked conversion to
the legacy integer API. Registry 17 permits handles in aggregate fields, with
the same aliasing and invalidation as ordinary handle copies. Exported or
imported signatures containing handles, even nested inside aggregates, require
registry 22 and the ABI in [HandleLibraryABI.md](HandleLibraryABI.md).
Existing untyped standard APIs remain available
and can affect the same runtime allocations, so this is not exclusive ownership,
static lifetime checking, automatic scoped cleanup, thread safety or a final
pointer model. Runtime IDs remain `int64_t`, are not reused during a process,
and keep the existing liveness, bounds and error behavior. Cross-library
static ownership and resource management remain future work. Registry 19 adds a separate positioned-file
handle for checked open, close, read, write, size, truncate, sync, lock,
unlock, buffered read/write and lock-mode operations. File and byte-buffer
handles share the runtime's identity space but are distinct types. Closing
invalidates every copy, including copies in aggregates. Registry 20 also
supports checked journal publication, checking and removal. Checked discovery
returns an optional file handle in registry 21; static file ownership remains
future work. Presence does not establish liveness; see
[FileIO.md](FileIO.md#checked-positioned-file-handles).

The graph helper's `buffer_scope` composes allocation and release for a
lexically scoped checked buffer. It retains a separate copy of the originally
allocated handle for cleanup, including if the body reassigns its exposed
local. Failed acquisition skips the body and release; cleanup runs on normal
completion, errors and control transfers. It does not prevent explicit free,
escaping copies or subsequent graph changes. See
[Architecture.md](Architecture.md#machine-oriented-coding-helper) for fields
and error precedence.

`file_scope` builds the same pattern for a checked positioned-file open and
close, with the same rebinding, escaping and cleanup-error limitations.

## Experimental GUBID int64 vectors

Source library ID 7 implements vector operations in GUBID using the checked
numeric-buffer library, pinned to bundle 5. It is an experimental **user
library**, not yet automatically resolved by `--standard`:

```sh
gubid stdlib-source build/compiled-data/vector.sqlite 7
gubid library-build build/compiled-data/vector.sqlite --name vector-001
gubid library-bind program.sqlite LOCAL_NODE_ID 7 EXTERNAL_ID \
  --manifest build/compiled-data/vector-001.library.json
gubid build program.sqlite --name program-001 \
  --library build/compiled-data/vector-001.library.json
```

Choose unused names. Calls and their argument values must still be authored in
the program database. The shared vector library and its automatically resolved
numeric-buffer dependency are both deployed beside the built executable.

| External ID | Operation | Int64 parameters | Result |
| --- | --- | --- | --- |
| 1 | create | length | zero-initialized handle |
| 2 | length | handle | element count |
| 3 | get | handle, index | element |
| 4 | set | handle, index, value | 0 |
| 5 | push | handle, value | 0 |
| 6 | pop | handle | removed final element |
| 7 | resize | handle, length | 0 |
| 8 | fill | handle, start, count, value | 0 |
| 9 | copy | source handle, start, destination handle, start, count | 0 |
| 10 | free | handle | 0 |
| 11 | clear | handle | 0 |
| 12 | insert | handle, index, value | 0 |
| 13 | remove | handle, index | removed element |
| 14 | sum | handle | checked sum, or zero when empty |
| 15 | minimum | handle | smallest element |
| 16 | maximum | handle | largest element |
| 17 | index_of | handle, value | first index, or -1 if absent |
| 18 | count | handle, value | matching element count |
| 19 | contains | handle, value | 1 if present, otherwise 0 |
| 20 | reverse | handle | 0; reverses in place |
| 21 | lower_bound | handle, value | first index with an element >= value, or length |
| 22 | upper_bound | handle, value | first index with an element > value, or length |
| 23 | is_sorted | handle | 1 if nondecreasing, otherwise 0 |
| 24 | sorted_count | handle, value | matching element count using binary search |
| 25 | sorted_index_of | handle, value | first matching index using binary search, or -1 |
| 26 | sort | handle | 0; sorts in nondecreasing signed order in place |
| 27 | remove_range | handle, start, count | 0; removes the checked range |
| 28 | reverse_range | handle, start, count | 0; reverses the checked range |
| 29 | swap | handle, first index, second index | 0; swaps two elements |
| 30 | compare | first handle, second handle | -1, 0, or 1 in lexicographic signed order |
| 31 | equal | first handle, second handle | 1 if equal, otherwise 0 |
| 32 | remove_all | handle, value | number of matching elements removed |
| 33 | deduplicate_adjacent | handle | number of adjacent duplicates removed |

Empty pop, minimum and maximum, and invalid indexes raise bounds exception 16;
sum raises overflow 7 if any intermediate addition overflows, even if a
later element would bring the mathematical sum back into range. Allocation and size
errors propagate from the numeric-buffer library, and checked length addition
can raise overflow 7. A failed resize leaves the old buffer unchanged. Copy
supports overlapping ranges. Bounds searches use binary search and require a
vector sorted in nondecreasing signed-int64 order; `sorted_count` and
`sorted_index_of` have the same precondition. None checks ordering
and their result is unspecified for unsorted input. `is_sorted` checks this
precondition in linear time and stops at the first inversion. These operations
do not mutate the vector. `sort` uses in-place heapsort with O(n log n)
worst-case comparisons and O(1) auxiliary values; it is not stable. Errors
during sorting can leave elements partially rearranged. Handles are the same untyped numeric handles as
library 5: use only valid handles, do not mix ownership abstractions, and
free once when finished. No operation is thread-safe. Each push and insert
resizes the backing buffer. Removal shifts elements before shrinking; if its
final shrink fails, the vector retains its old length but may have modified
contents. Range removal preserves the retained order, but has the same
partial-modification risk if shrinking fails. Range reversal can be partially
applied if an error occurs while swapping. Both range operations validate the
entire half-open range before changing elements; a zero count is valid at any
position through the length and leaves the vector unchanged. Capacity
management and higher-level collections remain future work. Swap checks both
indexes before writing, but an error during writing can leave a partial swap.
Comparison and equality validate both handles, do not modify either vector,
and compare corresponding signed values before using length to break a
prefix tie. Bulk removal and adjacent deduplication preserve retained order,
scan in O(n) time with O(1) auxiliary values and shrink at most once.
Deduplication removes only consecutive duplicates, so nonadjacent equal values
remain. A scan or final resize error can leave contents partially modified;
the original length remains if the final shrink fails.
The snapshot is changed like every GUBID program
([SessionGuide.md](SessionGuide.md#changing-a-gubid-program)); published function
intentions and dependent GUBID rows are included in the library.

## Numeric buffers and views

Use an explicitly allocated, contiguous, typed buffer with a declared
element type, length, alignment and lifetime. Represent a view with an
allocation identity, offset, shape and strides. Index and size arithmetic must
be overflow-checked; zero length, negative strides, slices and alignment
rules require a specification. The optimizer can vectorize contiguous or
regular-stride loops and exploit alignment and non-aliasing **only when proven
or guaranteed by a checked contract**, not merely assumed.

- **Benefits:** predictable layout, efficient bulk operations, explicit data
  movement, and potential SIMD/cache optimization.
- **Costs:** views, lifetime and alias analysis add complexity; checked
  accesses may cost time until optimization removes them. Alignment and SIMD
  availability differ by target.

## Object graphs and references

Use typed object allocations with ID-addressed fields and references suitable
for heterogeneous structures and cycles. Layout can be selected by the
compiler from observed or declared access patterns, while preserving a
specified logical field model and pointer identity. Consider allocation
regions or checked handles as an initial implementation; ownership and
borrowing are possible later optimizations. Garbage collection is an
alternative when lifetime analysis cannot provide appropriate behavior.

- **Benefits:** supports conceptual structures and flexible graph traversal;
  layout and allocation policies can be tuned for real workloads.
- **Costs:** indirection and metadata may hurt locality; cycles and lifetime
  policy require careful design. Stable references constrain relocation.

## Shared design constraints

Both families require explicit rules for nullability, bounds, lifetime, use
after free, ownership, cross-family references, errors, concurrency and foreign
function interfaces. Native pointers exposed at an ABI boundary must not
silently invalidate the language's guarantees. For WebAssembly, specify how
buffers and references map to linear memory and any runtime-managed handles.
The implementation must measure representative numeric and object workloads
before choosing layouts or claiming an optimization.

## Decisions for discussion

**Proposal:** Start with checked buffer handles and a separate object-reference
family; permit the compiler to eliminate checks proven redundant. Defer pointer
execution until lifetime and interaction rules are specified.

**Questions:** Should numeric allocation be explicitly freed, region-based, or
both? Should object references be stable across relocation? Are null pointers
allowed in either family? Which initial numeric workloads matter most?

**Answer:**
