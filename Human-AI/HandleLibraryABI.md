# Proposed checked-handle library ABI

Status: design only. Handle-bearing imported and exported signatures remain
rejected until the implementation and verification below are complete.

## Purpose and semantics

Database libraries need to pass file and buffer handles without converting
them to untyped integers. Introduce a versioned manifest ABI that describes
numeric-buffer, byte-buffer, positioned-file and optional positioned-file
handles, including inside nested aggregates. Existing scalar and aggregate
ABIs retain their current meaning.

Passing or returning a handle copies its identity; it does not transfer or
duplicate ownership. Any explicit free or close invalidates every copy,
including copies held by another library. Optional presence checks do not
validate liveness. A callee must document whether it frees or closes a passed
handle. This ABI does not introduce borrow checking, automatic release,
thread safety or protection against a dishonest native library.

## Representation and compatibility

The proposed `gubid-handle-values-v1` manifest uses the existing recursive
aggregate shape with distinct symbolic handle type names. It includes all
scalar signatures of a library that exports at least one handle-bearing
signature. Local aggregate identities remain nominal within each program;
cross-library checks compare explicit local prototype shapes and handle kinds.
The loader must reject missing, malformed, incompatible or legacy-ABI handle
signatures. Do not silently reinterpret an int64 signature as a handle.
Handle-bearing imports require explicitly authored prototypes; automatic
manifest binding must not invent aggregate identities.

Generated C currently uses `int64_t` handle IDs and aggregate structs. Producer
and consumer must use compatible C compilers, target ABIs and options. Handles
are meaningful only in the same live runtime instance of their corresponding
standard library. Builds must validate transitive dependency identities and
reject incompatible bundle versions, duplicate runtime instances and mixed
static/shared dependencies when they would create independent runtimes.
Confirm that the existing dependency and deployment machinery actually enforces
this for each supported link mode; otherwise fail closed rather than assuming
matching numeric IDs imply matching allocations. Manifest files are not
authenticity proofs, and independently loaded foreign modules are outside this
contract.

## Delivery gates

1. Implement version-gated compiler and manifest support, retaining legacy
   manifest validation and rejecting handle signatures under older ABIs.
2. Verify static and shared direct and transitive calls, both handle families,
   optional and nested aggregate values, allocation in one component and
   access/free in another, stale aliases, and mismatched types and bundles.
3. Verify that runtime dependency conflicts and inconsistent linkage fail
   before executing, and exercise Windows cross-builds. Native Windows and
   macOS execution remain separate qualification gates.
4. Apply the ABI to a representative GUBID-authored storage component and
   compare its existing behavior and failure cleanup. Do not switch the
   authoritative database as a consequence of this change.
