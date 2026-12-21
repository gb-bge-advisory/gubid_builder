# Proposed specialized memory and pointer families

The user wants more than one pointer/allocation family: at least numeric work
with efficient vectorized data access and conceptual complex objects. The
actual memory semantics remain open; this page is a design proposal, not
implemented behavior or a performance guarantee.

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
