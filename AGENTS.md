# GUBID project guidance

Read `.github/skills/gubid/SKILL.md` and the referenced requirements and
decision records before changing language semantics.

The user prefers broad, useful standard libraries: when adding or extending a
library, implement the classic useful operations supported by the language,
not only the immediate database use case. Work incrementally, document
limitations honestly, and continue implementation without pausing unless a
decision genuinely requires the user's input.

Preserve generated compiler data in `build/compiled-data/` and uniquely named
test executables in `build/test-versions/`. Do not overwrite existing builds.
