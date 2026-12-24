# GUBID project guidance

Read `.github/skills/gubid/SKILL.md` and the referenced requirements and
decision records before changing language semantics.

The user prefers broad, useful standard libraries: when adding or extending a
library, implement the classic useful operations supported by the language,
not only the immediate database use case. Work incrementally, document
limitations honestly, and continue implementation without pausing unless a
decision genuinely requires the user's input.

Backward compatibility is not required unless the user changes that direction.
Breaking changes are permitted, but the resulting implementation must work.

GUBID is designed for AI authors, not human source-code authors. Prioritize
efficient generated programs and help AI agents understand and change large
codebases. Add or improve the coding helper when it is needed, and propose
language enhancements when the current representation makes authoring or
understanding code unnecessarily difficult.

Specialized types or alternative representations are welcome when they offer
a real, defensible long-term benefit, such as a meaningful performance or
memory tradeoff. Avoid alternatives that merely postpone necessary design
decisions.

The user can run a prepared Windows test script and provide its results when
native Windows validation is needed. Remember the objectives and mandatory
requirements in `Requirements/MainRequirement.md`.

The database is currently for GUBID's internal use: prioritize an efficient,
structured machine-oriented interface over human-readable SQL. SQL may be
considered later, but is not required for this stage.

Preserve generated compiler data in `build/compiled-data/` and uniquely named
test executables in `build/test-versions/`. Do not overwrite existing builds.

Follow `Human-AI/AutopilotRoadmap.md` for the current work order. Before every
project commit, update the relevant status and commit checkpoint in
`Human-AI/Progress.md` with the work and verification actually completed;
record native Windows validation as pending until a native result is reported.
