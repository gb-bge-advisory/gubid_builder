# Checked-handle library ABI

Status: implemented for registry 22 and versioned manifests. Native Windows
and macOS execution remain unverified.

## Purpose and semantics

Database libraries can pass file and buffer handles without converting
them to untyped integers. A versioned manifest ABI describes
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

The `gubid-handle-values-v1` manifest uses the existing recursive aggregate
shape and the names `numeric-buffer-handle`, `byte-buffer-handle`,
`positioned-file-handle` and `optional-positioned-file-handle`. It includes all
scalar signatures of a library that exports at least one handle-bearing
signature. Local aggregate identities remain nominal within each program;
cross-library checks compare explicit local prototype shapes and handle kinds.
The build rejects missing, malformed, incompatible or legacy-ABI handle
signatures; an int64 signature is not silently reinterpreted as a handle.
Handle-bearing imports require explicitly authored prototypes; automatic
manifest binding must not invent aggregate identities.

Generated C currently uses `int64_t` handle IDs and aggregate structs. Producer
and consumer must use compatible C compilers, target ABIs and options. Handles
are meaningful only in the same live runtime instance of their corresponding
standard library. The build validates transitive dependency identities, rejects
conflicting bundle versions or runtime artifacts for a library ID, and
requires shared dependencies for shared libraries. Within a build-managed
dependency closure, the static and shared interoperability tests exercise
allocation, use and release through a common runtime. This does not prove that
arbitrarily loaded modules, loader overrides or dishonest native binaries share
a runtime. Manifests are not authenticity proofs; those cases are outside this
contract.

## Delivery gates

1. Implemented: version-gated compiler and manifest support, with legacy ABI
   validation and rejection of handle signatures under older ABIs.
2. Verified on Linux: direct and transitive static/shared calls, both buffer
   families, optional and file handles, nested aggregates, stale copies,
   incompatible signatures and bundles, and mixed-runtime rejection.
   Windows cross-compilation passed; native Windows and macOS remain pending.
3. Implemented for source library 9: typed page read/write exports use checked
   file and byte-buffer handles while preserving the original scalar exports.
   Scoped consumers and legacy dependent libraries have been exercised on
   Linux; Windows cross-compilation passed but native Windows remains pending.
   Broader database adoption and qualification remain. This does not switch the
   authoritative database.
