# Proposed specialized memory and pointer families

The user wants more than one pointer/allocation family: at least numeric work
with efficient vectorized data access and conceptual complex objects. The
long-term memory semantics remain open. Bundle 5 implements the interim
checked int64 buffer API below; it does not establish a final pointer model or
performance guarantee.

## Implemented interim int64 buffers

Standard library ID 5 uses positive int64 handles for contiguous mutable int64
arrays. These are **not** a distinct language pointer type: integers may be
copied freely, and every operation checks that the handle is currently live.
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
