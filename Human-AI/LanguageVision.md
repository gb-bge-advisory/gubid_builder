# GUBID language direction

The objective is to build the GUBID language: AI agents should be able to
understand an unfamiliar, potentially large codebase and author or change it
efficiently. GUBID code lives in a structured database rather than source
files; agents should be able to work incrementally without first arranging a
human-oriented file architecture. Generated-program performance remains a
major objective. "Never easiness to code" in the original requirements refers
to human source syntax, not to making AI authoring unnecessarily difficult.

The database technology must eventually be implemented in GUBID and optimized
for storing, inspecting and editing GUBID code. It need not outperform or
replace SQLite for unrelated workloads. The GUBID database became the normal
place for new code on 2026-12-29; SQLite remains for interchange and tests.

Intentions should be understandable to an AI with no prior knowledge;
document definitions and prototype arguments and returns clearly. Ghost
functions give explicit identity and scope to transfers such as each
function's return and each loop's break/continue. Calls must not depend on
the order in which definitions were created in the database.

A distinct development build (`--allow-unimplemented`) permits unimplemented
functions with warnings and produces an error only if one is
executed; see
[IntegerSubset.md](IntegerSubset.md#development-builds-with-unimplemented-functions).
Passing a function's return ghost to another function as a nonlocal
transfer capability is an idea for later analysis, not a defined feature.
The existing strict compilation and control-transfer semantics remain in
effect until an alternative is designed and implemented.

The [implementation roadmap](AutopilotRoadmap.md) gives work order and gates;
[progress](Progress.md) records completed checkpoints and Windows results.
The original [requirements](../Requirements/MainRequirement.md), approved
decisions and the [project skill](../.github/skills/gubid/SKILL.md) contain
the detailed semantics and open questions.
