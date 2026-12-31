# Current state

Read this first in a new session. It is short on purpose: update it when the
status changes, and keep history elsewhere.

## Status

- Development follows [EnhancementPlan.md](EnhancementPlan.md): phases A to D
  are done. A GUBID database directory works with the helper and compiler
  (`store-create`, `gubid/store.py`), and library 28 is authored through it.
- Done: one database format (deep B+trees of library 81, several bitmaps,
  trusted commits, `store-check`); the `native-*`, `rooted-*` and old
  two-level/value-tree libraries are removed.
- The switch from SQLite is approved and made (2026-12-29): new code is kept in
  a GUBID database directory (`store-init`; `store-export` is the way back).
- Phase 3 language features done: `require` node (registry 23) and development
  builds with empty function bodies (`--allow-unimplemented`).
- Graph operations in GUBID: record handling (library 82) and the structural
  graph check used by `store-check` (library 83) are done. Applying changes and
  queries is the helper itself, so it moves with self-hosting.
- Now: priority A (self-hosting), in the stages approved by the user: (1)
  command-line programs through the `process` library (84), done; (2) a
  read-only inspector written in GUBID, done; (3) applying
  graph changes in GUBID, done: the editor changes intentions and constant
  values, adds and removes nodes and edges with the library 83 check, and grows
  the file; `graph-apply`, `export` and `import` work too; (4) the compiler in
  GUBID: required for the first release (user, 2026-12-29,
  [Questions.md](Questions.md) 19), in slices of
  [CompilerInGubid.md](CompilerInGubid.md); all 10 slices done: it compiles
  itself and `bootstrap/` builds it without Python (`tool-build` still uses
  Python). The parts form one executable, `gubid`, with the commands
  `store-init`, `check`, `compile`, `build`, `inspect`, `functions`,
  `function-show`, `edit`, `graph-apply` and `library-build`; `gubid build` writes and compiles an
  executable without Python and links user libraries (`--library`). A JSON reader and writer
  is written in GUBID ([JsonLibrary.md](JsonLibrary.md), [Questions.md](Questions.md) 23).
  `float64`, records, variants with `match` and `gubid test` are done. Python
  is frozen at language version 26 and the generators are removed
  ([PythonFreeze.md](PythonFreeze.md)): the committed JSON programs are the
  source. Function values (language version 27) are done in GUBID only
  ([FunctionValues.md](FunctionValues.md)), and lists (version 28) and maps
  (version 29) too ([Collections.md](Collections.md)), with sorting, filtering
  and mapping of lists by function values, and `owned`, which releases a list
  or map at the end of a block. Closures are done. Records, lists and maps
  cross library boundaries
  ([StructuredDataAcrossLibraries.md](StructuredDataAcrossLibraries.md));
  variants and function values do not. The ordered items of
  [AutopilotRoadmap.md](AutopilotRoadmap.md) are done; new work comes from
  trials with fresh agents ([how to run one](FreshAgentTrials.md)) and from the
  user.
  Priority B is in good shape:
  three evaluation rounds, the last passed by all three models, and a fourth on
  using a library without its source, also passed by all three
  ([results](../evaluation/results.md)); programs are written using
  [AuthoringGuide.md](AuthoringGuide.md). Language items stay need-driven
  ([plan](CodingInGubid.md#language-evolution-plan)).
- Questions waiting for the user: `autopilot_piloting/questions/`.
- An AI must be able to understand existing code from the database and helpers
  alone.
- Every code push runs the full suite on native Linux, Windows and macOS
  (`gh run list -w Tests`); all three pass. Durability on Windows and macOS is
  not crash-tested.
- Priority after the database (user, 2026-12-29): B measure and improve AI
  authoring and understanding (evaluations may spend a few agents per round,
  with different models, one of them small), then A self-hosting, then C
  performance. The first release compiles and edits GUBID without Python
  (user, 2026-12-29). License: all rights reserved for now; ask again when
  others could start coding in GUBID.
- Target (user, 2026-12-29): programmers can use third-party GUBID libraries.
  Any compiled library is discovered with `library-info` and imported with the
  `library_function` builder. `library-package` hands a built library to
  another programmer without its sources. Library 82 is not published: it is
  internal storage machinery, not a usable record API.
- Speed (measured 2026-12-29): a numeric program runs close to hand-written C
  and database operations take milliseconds; no optimizer work is needed now.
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
| How to write GUBID code; language plan | [CodingInGubid.md](CodingInGubid.md) |
| Testing and challenging GUBID with fresh agents | [FreshAgentTrials.md](FreshAgentTrials.md), `evaluation/` |
| Database scope for the helper and compiler | [MinimumViableDatabase.md](MinimumViableDatabase.md) |
| Compiler and helper | `gubid/` |
| GUBID programs (the source) | `gubid/data/stdlib/*.json` (libraries), `gubid/data/tools/gubid.json` and `json.json`; `bootstrap/` is their C |
| User messages | `autopilot_piloting/` (move read files to `history/`) |
| Older notes | [archive/](archive/) |

## Build and test

```text
python3 scripts/run_tests.py --affected            # during a step
python3 scripts/run_tests.py                       # full suite, before a Windows batch
python3 scripts/run_tests.py --write-hints         # now and then: CI shards balance by these
python3 scripts/benchmark.py --nodes 100 1000      # Linux, native database timings
python3 scripts/make_bootstrap.py                  # after changing a program or library
python3 scripts/generate_library_reference.py      # after changing a library
python3 -m gubid --help                            # command-line interface
```

## Changing a GUBID program

```sh
cc -std=c99 -O2 -o gubid @bootstrap/sources.txt -lm   # once, from the repository root
gubid import work gubid/data/tools/gubid.json         # or a library JSON
gubid graph-apply work batch.json                     # "replace_body" rewrites a function
gubid export work gubid/data/tools/gubid.json
python3 scripts/make_bootstrap.py
```

`gubid` embeds the C of the native libraries: after changing
`gubid/data/stdlib/NAME.c`, make the batch with
`python3 scripts/embed_source.py ID`. Its library signature tables are graph
data too and change the same way.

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
- CI results count as native validation. A manual Windows batch is only for a
  milestone or a Windows-specific doubt:
  `Windows-Validation/<batch>/validate.ps1`, one for several steps. Copy the newest launcher (it uses `--autopilot-message` and reports a
  missing Python), record its path and result in `Progress.md`. The user runs
  it and the result arrives in the inbox.

## Documentation

Update this file, `Progress.md` and the reference with a step. Update design
documents and the skill at the end of a milestone, or when behaviour they
describe changes.

After extending a library, also run its export inventory test.
