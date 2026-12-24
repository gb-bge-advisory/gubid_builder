# Development progress

This is the human-facing status for [AutopilotRoadmap.md](AutopilotRoadmap.md).
Update the relevant step and add or amend a checkpoint **before every project
commit**. Comments describe what is included and actually verified; use
`pending` for results not yet obtained. Do not mark the database ready or
switch away from SQLite without the roadmap's gates and explicit approval.

| Step | Status | Comment |
| --- | --- | --- |
| 0. Finish current work and fix Windows validation | In progress | Previous overflow planning is committed. SQLite cleanup and ASCII-safe CLI JSON fixes pass 54 Linux helper/harness tests; native Windows rerun is pending. |
| 1. Language foundations for database work | Planned | Prioritize graph tooling, typed aggregates and handles, and scoped resource management; verify them in real database code. |
| 2. Complete and qualify the database | Planned | Catalog integration, graph transactions/indexes, allocation/resizing, platform recovery, migration and qualification remain. SQLite is authoritative. |
| 2. Approve and perform database switch | Blocked | Requires phase 2 gates and explicit user approval. |
| 3. Continue broader language implementation | Planned | Resume after the database switch is qualified and approved. |

## Commit checkpoints

| Step | Status | Comment |
| --- | --- | --- |
| 0. Windows regression and roadmap | Verified locally | Closed the test SQLite connection, escaped CLI JSON, reproduced and fixed the legacy-encoding failure, and added the ordered roadmap. 54 Linux helper/harness tests pass; native Windows rerun pending. |
