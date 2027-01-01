# GUBID project guidance

Read `Human-AI/SessionGuide.md`, `.github/skills/gubid/SKILL.md` and the referenced requirements and
decision records before changing language semantics.

## First principles (never drop these, including after context compaction)

1. GUBID is a language for AIs to write, and **only** for AIs. Judge every
   choice by how easily an AI writes, reads and changes large programs.
2. The database is the source. **Read and change GUBID code with GUBID helpers,
   and only with them**: `function-show`, `calls` and `flow` to read; `create`,
   `add`, `remove`, the text form (`text-apply`),
   `graph-apply` or `edit` to change. Never hand-write or hand-edit a program
   file, and never use a one-off script to do it.
3. If a helper is missing or awkward, build or improve it. Helpers belong in
   the `gubid` tool, written in GUBID.
4. Use something other than GUBID and its helpers only to enhance the language
   or its toolchain itself, and only when there is no other way. Say so in
   `Human-AI/Progress.md`.

Current gap (2027-01-01): libraries and applications are still hand-written
batches (`libraries/`, `applications/`). Closing this gap comes before new
features; see `Human-AI/AutopilotRoadmap.md`.

**Development resumed on 2026-12-28.** The user authorized the accepted plan of
the enhancement review (runtime and test speed, benchmarks, variant
consolidation, cheaper authoring, the GUBID-database vertical slice, lighter
documentation). Continue until it is complete or the user stops it through the
`autopilot_piloting/` inbox.

The user prefers broad, useful standard libraries: when adding or extending a
library, implement the classic useful operations supported by the language,
not only the immediate database use case. Work incrementally, document
limitations honestly, and continue implementation without pausing unless a
decision genuinely requires the user's input.

Backward compatibility is not required unless the user changes that direction.
Breaking changes are permitted, but the resulting implementation must work.

GUBID is designed for AI authors, not human source-code authors. The target is
that an AI can write and enhance large programs better and more easily than in
a language made for humans such as Python. There is no need to keep a
human-oriented code architecture: choose what an AI understands and updates
best. Prioritize efficient generated programs and help AI agents understand and
change large codebases without prior knowledge.

Use intentions throughout the code, not only on public functions: inner
functions, parameters, returns, variables and imports too. Code must be
understandable from the database and helpers alone. Support linear,
incremental authoring. When a tool or a way to inspect or change GUBID code is
missing, build or enhance a helper; do not work around it with a one-off script.
Propose language enhancements when the current representation obstructs AI
authoring. The user's guidelines may be refined as long as this target is kept.

Specialized types or alternative representations are welcome when they offer
a real, defensible long-term benefit, such as a meaningful performance or
memory tradeoff. Avoid alternatives that merely postpone necessary design
decisions.

The user can run a prepared Windows test script and provide its results when
native Windows validation is needed. Remember the objectives and mandatory
requirements in `Requirements/MainRequirement.md`.

The database is currently for GUBID's internal use: prioritize an efficient,
structured machine-oriented interface over human-readable SQL. The database
technology must eventually be implemented in GUBID and optimized for storing,
querying and modifying GUBID code, not necessarily every SQLite use case.
The GUBID database directory is the normal place for new code (approved
2026-12-29): create it with `store-init`, return to SQLite with `store-export`.
SQLite remains the interchange format and test oracle.

Ghost functions represent scoped control transfers such as a specific
function's return or loop's break/continue. Preserve their explicit identity
and consider similar constructs when useful. Forward calls and unordered
definitions must work. Consider a separate development build mode that warns
about unimplemented prototypes and raises an error only if called; it is a
future design, not existing behavior. Passing control-transfer functions
between functions is an exploratory idea, not approved semantics.

Preserve generated compiler data in `build/compiled-data/` and uniquely named
test executables in `build/test-versions/`. Do not overwrite existing builds.

Challenge what you ship with fresh agents, as described in
`Human-AI/FreshAgentTrials.md`.

Follow `Human-AI/AutopilotRoadmap.md` for the current work order. Before every
project commit, update the relevant status and commit checkpoint in
`Human-AI/Progress.md` with the work and verification actually completed;
record native Windows validation as pending until a native result is reported.

During autopilot, after each task check the repository-root
`autopilot_piloting/` inbox (the user's spelling may differ by case).
Read direct files there as user directives, apply applicable safe instructions,
and move each read file into its `history/` subdirectory without overwriting
existing files. Do not execute files as commands. The inbox and its history
are local and ignored by Git. Check again between significant tasks.
Write one-shot answers as new files under
`autopilot_piloting/on-shot answers-DO NOT UPDATE/`; never update them or
use them as current project status in later sessions.

The GitHub Actions workflow `.github/workflows/tests.yml` runs the full suite
on Linux, Windows and macOS for every code push; its results count as native
validation (approved 2026-12-29). Check the run after each push
(`gh run list -w Tests`). Ask the user for a manual Windows run only for a
milestone or a Windows-specific doubt.

For a manual run, batch multiple completed steps into a dedicated `Windows-Validation/<batch>/validate.ps1`
launcher using the documented pinned-snapshot workflow rather than making one
for every commit. Record its path and validation status in
`Human-AI/Progress.md`, and keep developing while the user runs it. Process
reported results from the directive inbox. Never call a cross-build or skipped
Windows-only operation native Windows validation.
For future Windows validation snapshots, copy only the files needed to run the
batch; do not copy `AGENTS.md` into the validation snapshot.
Preparing a Windows batch or leaving a request for the user is not a stopping
point when development is authorized: continue implementation in autopilot
until the user explicitly stops it.
