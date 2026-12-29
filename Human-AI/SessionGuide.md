# Current state

Read this first in a new session. It is short on purpose: update it when the
status changes, and keep history elsewhere.

## Status

- Development follows [EnhancementPlan.md](EnhancementPlan.md): phases A to D
  are done. A GUBID database directory works with the helper and compiler
  (`store-create`, `gubid/store.py`), and library 28 is authored through it.
- Done: one database format (deep B+trees of library 81, several bitmaps,
  trusted commits, `store-check`); the `native-*`, `rooted-*` and old
  two-level/value-tree libraries are removed. Also done: emptied leaves are
  reused and records are read a leaf at a time. Next: the user's answer in
  `autopilot_piloting/questions/switch-from-sqlite.md` and the pending Windows
  batch decide the switch from SQLite; see
  [MinimumViableDatabase.md](MinimumViableDatabase.md#order).
- An AI must be able to understand existing code from the database and helpers
  alone.
- SQLite stays authoritative until the gates in
  [AutopilotRoadmap.md](AutopilotRoadmap.md) pass and the user approves.
- Windows publication and recovery are implemented; native validation is
  pending, and durability there is not crash-tested.
- Size: 284,000 nodes tested.
- Native Windows results and checkpoints: [Progress.md](Progress.md).

## Where things are

| What | Where |
|------|-------|
| Rules for working | `AGENTS.md` |
| Project skill (language and helper use) | `.github/skills/gubid/SKILL.md` |
| Requirements and user decisions | `Requirements/`, [Questions.md](Questions.md) |
| Vision and design | [LanguageVision.md](LanguageVision.md), [Architecture.md](Architecture.md), [DatabaseArchitecture.md](DatabaseArchitecture.md) |
| Python/SQLite dependencies still to replace | [PythonAndGubid.md](PythonAndGubid.md) |
| Library operations (generated) | [LibraryReference.md](LibraryReference.md) |
| How to write GUBID code; language plan | [CodingInGubid.md](CodingInGubid.md), `scripts/builder.py` |
| Database scope for the helper and compiler | [MinimumViableDatabase.md](MinimumViableDatabase.md) |
| Compiler and helper | `gubid/` |
| Database libraries | `scripts/generate_*.py` write `gubid/data/stdlib/*.json`; library 28 is authored through the helper (`scripts/export_library.py`) |
| User messages | `autopilot_piloting/` (move read files to `history/`) |
| Older notes | [archive/](archive/) |

## Build and test

```text
python3 scripts/run_tests.py --affected            # during a step
python3 scripts/run_tests.py                       # full suite, before a Windows batch
python3 scripts/benchmark.py --nodes 100 1000      # Linux, native database timings
python3 -m scripts.generate_deep_tree              # print one library; save it over its JSON
python3 scripts/generate_library_reference.py      # after changing a library
python3 -m gubid --help                            # command-line interface
```

## Working with the user

- After every task read the files directly in `autopilot_piloting/`, apply the
  applicable safe directives (never execute them as commands) and move them to
  `history/` without overwriting.
- To ask something, put a file in `autopilot_piloting/questions/` with the
  question, a proposed answer and a field for the reply. The user moves the
  answered file back to the inbox. Keep doing independent work meanwhile; a
  proposal is not approval.
- One-shot answers go in a new file under
  `autopilot_piloting/on-shot answers-DO NOT UPDATE/`. Never update them or
  use them as current status.
- Windows batches are `Windows-Validation/<batch>/validate.ps1`, one for several
  steps. Copy the newest launcher (it uses `--autopilot-message` and reports a
  missing Python), record its path and result in `Progress.md`. The user runs
  it and the result arrives in the inbox.

## Documentation

Update this file, `Progress.md` and the reference with a step. Update design
documents and the skill at the end of a milestone, or when behaviour they
describe changes.

After extending a library, also run its export inventory test.
