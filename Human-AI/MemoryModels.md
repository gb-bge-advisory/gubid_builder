# Memory model options

The user requested at least two specialized memory/pointer families for numeric
work and complex objects. Checked handles may be an intermediate choice; the
long-term priority is optimized programs. Registry 16 provides interim typed
checked buffer handles, with aggregate fields in registry 17; the final pointer
model remains unimplemented. Registry 19 also provides checked file handles. See
[MemoryArchitecture.md](MemoryArchitecture.md) for scope and limitations.

## A. Raw native-style pointers

Pointers are addresses, with explicitly specified allocation and deallocation.
Optional pointer arithmetic and invalid dereferences need defined rules.

- **Pros:** Familiar low-level implementation; direct interoperability and
  potentially low runtime overhead.
- **Cons:** Dangling pointers, aliasing and memory corruption; harder analysis
  and portability; unrestricted arithmetic complicates WebAssembly and safety.

## B. Checked handles into managed allocations

A pointer-like value contains an allocation identity and offset; dereference
checks bounds and liveness. Allocation may be explicit or automatic. Native
code may optimize checks only where correctness can be proven.

- **Pros:** Detects invalid access; portable representation; makes object
  identity and lifetime visible to the optimizer and tooling.
- **Cons:** Runtime metadata and potential checks; foreign-function boundary
  conversions; representation and lifetime policy need specification.

## C. Ownership and borrowing

Each allocation has an owner; references have constrained lifetimes and
aliasing. A validator rejects programs that cannot establish safety.

- **Pros:** Many errors caught before execution; potentially minimal runtime
  overhead; explicit aliasing can enable optimization.
- **Cons:** Substantial language and validator complexity; not all safe
  programs are easy to express; interoperability and shared mutable graphs
  require additional rules.

## D. Garbage-collected references

A runtime manages reachable allocations; references are managed rather than
raw addresses. Explicit low-level pointers, if desired, need separate rules.

- **Pros:** Simpler lifetime management; prevents many use-after-free errors.
- **Cons:** Runtime and collection overhead, less predictable pauses and memory
  use; native ABI and WebAssembly runtime integration need design.

## Recommendation for discussion

Do not implement pointers in the first integer milestone. Consider checked
handles (B) as a portable reference semantics, possibly optimizing proven-safe
accesses and introducing ownership concepts (C) later. Whether raw pointers
or foreign-memory access exist remains a separate decision.

**Answer / preferred model:**
Ok lets wait for it. If needed, choose the option B as intermediary if it is easy. For long term choose the solution that is the best optimization as program (the program is the best), we don't care if it is complicated for a human to code.

**Answers on pointer arithmetic, null, allocation and foreign memory:**
Propose an optimized way. I want a memory allocation optimized for numeric work (low level memory for vectorized data managemenet for instance) and for conecptualization of complexe objects.
Lets do a new concept and create 2 pointer and memory management. We can do and we wil do both, it is 2 type of pointers and allocations. If there are event more difference we can create more type of pointers and memory management. There are no limits.