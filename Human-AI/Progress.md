# Development progress

This is the human-facing status for [AutopilotRoadmap.md](AutopilotRoadmap.md).
Update the relevant step and add or amend a checkpoint **before every project
commit**. Comments describe what is included and actually verified; use
`pending` for results not yet obtained. Do not mark the database ready or
switch away from SQLite without the roadmap's gates and explicit approval.

| Step | Status | Comment |
| --- | --- | --- |
| 0. Finish current work and fix Windows validation | Done | Native Windows validation passed on 2026-12-24: 836 tests, 113 skipped. |
| 1. Language foundations for database work | In progress | Diagnostics, aggregate values, checked file/buffer handles, scope helpers and an explicit handle ABI are implemented and used for typed page transfers. Static ownership, broader database adoption and validation remain. |
| 2. Complete and qualify the database | Planned | Catalog integration, graph transactions/indexes, allocation/resizing, platform recovery, migration and qualification remain. SQLite is authoritative. |
| 2. Approve and perform database switch | Blocked | Requires phase 2 gates and explicit user approval. |
| 3. Continue broader language implementation | Planned | Resume after the database switch is qualified and approved. |

## Commit checkpoints

| Step | Status | Comment |
| --- | --- | --- |
| 0. Windows regression and roadmap | Done | SQLite cleanup and ASCII-safe CLI JSON fixes passed native Windows validation `20261224-060114-9274a4bf`: 836 tests, 113 skipped. |
| 1. Type and scope diagnostics | Verified locally | Compiler diagnostics identify type mismatches and invalid scope references with IDs; 147 Linux compiler, control-flow, helper and database tests passed. Native Windows validation of this change is pending. |
| 1. Prototype-derived graph calls | Verified locally | `call_inferred` supports forward function and ghost prototypes, ordered arguments, preview and atomic failure; 53 Linux helper/native-staging tests passed. Native Windows validation is pending. |
| 1. Aggregate design | Designed | Documented fixed heterogeneous values, indexed get/set, evaluation, type identity and ABI constraints before implementation. |
| 1. Aggregate value subset | Verified locally | Registry 14 supports nominal scalar-field aggregate values, checked indexed get/copy-set, locals and local calls. Focused aggregate/native-staging checks and 167 Linux compiler/helper/control-flow/library/database tests passed; the optional full Linux suite was stopped after more than 20 minutes and native Windows validation is pending. |
| 1. Heterogeneous aggregate fields | Verified locally | Added C99 compile/run coverage for text and bytes fields alongside integer copy updates; two focused aggregate tests passed on Linux. |
| 1. Database aggregate adoption | Verified locally | Source library 36 groups metadata presence flags and values in internal aggregates without changing its public ABI or record format. Three metadata-codec tests passed, including Windows cross-compilation, and two dependent metadata-validation tests passed on Linux. Native Windows execution remains pending. |
| 1. Aggregate library ABI | Verified locally | Added versioned aggregate manifests and explicit local prototype bindings, with direct static/shared and transitive interoperability, mismatch rejection and Windows cross-compilation. 170 targeted Linux tests passed; native Windows execution remains pending. |
| 1. Nested aggregates | Verified locally | Registry 15 and the aggregate V2 ABI support nested values, with recursive-type, depth and expanded-field limits; 173 Linux tests and Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Checked buffer handles | Verified locally | Registry 16 adds distinct numeric and byte handle types with checked standard calls, runtime liveness checks and explicit limitations. 262 compiler/helper/control-flow/database/library/staging tests and 35 buffer/stdlib tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Handle aggregate fields | Verified locally | Registry 17 permits nested checked handles in internal aggregate values with alias invalidation, while rejecting handle-bearing imports and exports. 263 compiler/helper/control-flow/database/library/staging tests and five metadata codec/validation tests passed on Linux; Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Scoped checked buffers | Verified locally | Added a `buffer_scope` graph builder that retains and releases the original checked buffer on normal, error and return paths, and skips cleanup on failed allocation. 265 compiler/helper/control-flow/database/library/staging tests and 21 buffer-runtime tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Checked byte copies | Verified locally | Registry 18 adds type-checked immutable-bytes-to-buffer copies with range-error handling. 265 compiler/helper/control-flow/database/library/staging tests and 44 bytes/stdlib tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Checked positioned files | Verified locally | Registry 19 adds distinct file handles and checked file, lock and byte-buffer I/O, with close invalidation and unsupported library boundaries. 266 compiler/helper/control-flow/database/library/staging tests and 48 file/buffer/stdlib tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Scoped checked files | Verified locally | Added a `file_scope` graph builder that closes the original file on normal, error and return paths and skips close on failed open. 267 compiler/helper/control-flow/database/library/staging tests and 21 file/buffer-runtime tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending. |
| 1. Checked journal calls | Verified locally | Registry 20 adds typed publication, checking and removal calls; discovery was then untyped. 268 compiler/helper/control-flow/database/library/staging tests and 50 positioned-file/journal tests passed on Linux (one skipped); Windows cross-compilation passed. Windows journal operations remain fail-closed and native Windows execution is pending. |
| 1. Optional file handles | Verified locally | Registry 21 adds checked journal discovery and explicit optional presence/unwrap operations, including absent and stale-copy behavior. 269 compiler/helper/control-flow/database/library/staging tests and 64 positioned-file/journal/stdlib tests passed on Linux (one skipped); Windows cross-compilation passed. Native Windows execution remains pending and recovery remains fail-closed. |
| 1. Handle library ABI design | Designed | Documented explicit handle kinds, aliasing and runtime-identity requirements, versioned manifests and verification gates. |
| 1. Handle library ABI | Verified locally | Registry 22 supports explicit handle-bearing signatures, including nested aggregates, with transitive dependency and signature checks. Static/shared Linux interoperability, stale aliases, conflicting bundles and mixed-runtime rejection passed; 274 compiler/helper/control-flow/database/library/build/staging tests and 35 runtime tests passed (one skipped). Windows cross-compilation passed; native Windows execution remains pending. |
| 1. Typed page I/O adoption | Verified locally | Source library 9 adds typed page transfers while preserving legacy exports; scoped static/shared consumers, invalid handle mixing and Windows cross-compilation passed. 58 page, journal, cache and metadata tests, 100 write-set/migration tests (one skipped), and 94 helper/library/build tests passed on Linux. Native Windows execution remains pending. |
