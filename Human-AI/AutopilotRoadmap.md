# Ordered implementation roadmap

The current work order is the accepted [EnhancementPlan.md](EnhancementPlan.md);
this roadmap defines the longer-term order and gates.
Current state and pending Windows validation are in
[SessionGuide.md](SessionGuide.md) and [Progress.md](Progress.md).

This roadmap sets the order for future autonomous development. Track each
significant step in [Progress.md](Progress.md) before committing it. Update
the skill, architecture, knowledge graph, helper and tests when applicable.
Keep changes incremental and commit and push significant verified steps.
The clarified language objectives and exploratory ideas are recorded in
[LanguageVision.md](LanguageVision.md). The database is
purpose-built for GUBID code and ultimately implemented in GUBID; it need not
be a general-purpose SQLite replacement.

After each autopilot task, process the ignored `autopilot_piloting/` inbox and
move read directives into its `history/` without overwriting existing files.
Put questions for the user in `autopilot_piloting/questions/` with a proposal
and an answer field; the user moves answered files to the inbox. Continue
independent work while waiting, without assuming approval.
Write one-shot answers as new files in
`autopilot_piloting/on-shot answers-DO NOT UPDATE/`; do not update them or
read them as current project status in later sessions.
Batch multiple completed steps into a pinned Windows validation launcher
instead of making one for every commit; record its path and result in
[Progress.md](Progress.md). When development is authorized, keep working while
Windows runs; a reported pass qualifies only the tested snapshot and skips
remain explicit.

## Current order to the first release

The first release compiles and edits GUBID without Python
([Questions.md](Questions.md) 19, 22-24). Next, in this order:

1. Done: `graph-apply` in GUBID, using the JSON library
   (`gubid graph-apply`). Left: `allow_unimplemented`.
2. Done: `store-init`, `function-show`, the function list and `check`
   (`gubid store-init`, `function-show`, `functions`, `check`).
3. Done: user libraries (`gubid library-build`, `gubid build --library`).
4. Done: a floating-point type `float64` with explicit conversions and typed
   errors ([Questions.md](Questions.md) 24, 25), in both compilers, and JSON
   number values as floating point. Design, slices and what it taught:
   [Float64.md](Float64.md).
5. Core language for the first release ([Questions.md](Questions.md) 29, 30):
   records made easy (named fields, records across libraries, variants with
   exhaustive handling, optional values; [Records.md](Records.md)), with the
   small tool fixes found by the evaluations; function values without captured
   variables; a collections library (typed list and map handles with copy
   functions, text split, find, join and format, directories, time). Before the
   first step that adds builtins, make one table of builtins and one registry
   of native libraries ([Float64.md](Float64.md)).
6. Release artifacts for Linux, macOS and Windows. Ask the user before
   releasing. Each archive must be enough
   for an AI to code in GUBID with nothing else but a C compiler
   ([Questions.md](Questions.md) 28): a `SKILL.md` and all documents it refers
   to, describing only commands of the released `gubid` (no Python, no
   repository). Verify it with an evaluation in which fresh agents receive only
   the unpacked archive.
7. C bindings behind GUBID libraries are done ([CBindings.md](CBindings.md),
   done before the release, Questions.md 35). The CLI, HTTP and table libraries
   and the data shell that loads, filters and joins datasets from the internet
   (the user's target program) are done. Next, in this order
   ([Questions.md](Questions.md) 38): threads ([done](ThreadsDesign.md)), a
   numerical array library and typed table columns (done), a user interface
   (full-screen command line and Tcl/Tk window library, done), HTTP POST, headers and status
   code (done), CSV separator detection and Latin-1 (done), Unix-style options
   (`--name value`, `-n 5`, keeping `name=value`; done), and a compact `gubid.json`
   with one record per line (done). After these, a core text library
   (`libraries/text.json`, done). Do not ask about a release until the user raises it.

## Current order (2026-12-31)

The items above are done. Next, one verified step at a time, each challenged by
[fresh agents](FreshAgentTrials.md):

1. Broader libraries for the target program: the table library (grouping,
   multi-column and descending sort, distinct, column operations, left join,
   JSON), the array library (matrices and more statistics) and the data shell
   commands that use them; list slices. Done: the table operations (ids 14-21)
   and their data shell commands, the array statistics and matrices (ids 30-45)
   with `describe` and `correlate`, and JSON tables. List slices are left until a
   library needs them: a loop does them today.
2. Done: dates for data analysis, the `dates` library (date, datetime and
   timestamp as `int64`, parsing, formatting, calendar arithmetic). Add core
   types only if that proves unclear or unsafe.
3. Done: the binary serialization library `pack` (like Python's `pickle`, but
   reading a file never runs code), taken from a two-agent trial. It was clearly
   harder to write in GUBID than in Python (4 to 20 times more tool calls, 5 to
   6 times more text), though the result ran about 4 times faster.
4. Done: function values across library boundaries (callbacks, returned
   closures, and function values in records, lists and maps).
5. Done: named time zones with summer time in the `dates` library (operations
   18-23), reading the standard zone files (TZif and their footer rules) in
   GUBID. The Windows release ships the compiled zone files (user's choice).
6. A data analysis library (like pandas) on the table and array libraries:
   typed columns (text, integer, number, date, datetime, timestamp, missing
   values), select, filter, sort, group, aggregate, join, reading and saving
   CSV, then the binary format of item 3. Done: the `frame` library (ID 7210,
   operations 1-34, including distinct, date parts, rounding and fixed
   decimals, `describe`, `pivot` and outer join), built on the `dates` library, and `frame_pack` (ID 7211)
   for binary save and load.
7. Faster `import` and `build` of large programs. First step done: the paged
   store runtime (ID 6) reads an `int64` with one load and identifies a page
   once, from a sample of it. On the compiler program itself, `import` went
   from 35 s to 23 s, `compile` from 14 s to 8 s, `export` from 9 s to 4 s and
   `check` from 1.4 s to 0.8 s (Linux, best of 3). What is left is mostly the
   number of checked buffer accesses made by the GUBID code of the store.
   Second step done: loading large libraries (`graph-apply`) is about 7 times
   faster (the page write set scanned its staged pages on every read).
   Third step done: intention metadata is written as 64-bit words instead of a
   byte list, so `library-build` of `widgets` takes about 6 s instead of 14 to
   22 s (its C file is 18 MB instead of 22 MB).
8. The [graphics library](GraphicsLibrary.md), stage by stage. Stage 1
   (window, drawing, events: library `graphics`, ID 7212) is built and passed
   its fresh-agent trial. Widgets with menus and dialogs, sorted and editable
   tables, a tree, a file dialog and a calendar (libraries `widgets`, ID 7213,
   `files`, 7215, `picker`, 7216, `calendar`, 7217, and `richtext`, 7218, with
   drag and drop) and charts with a canvas
   (library `charts`, ID 7214) are built; the graphics document lists what
   stages 3 to 6 still lack.

Order after stage 5 (user's answer): toolkit breadth toward Qt, then comfort for
an AI writing GUBID (runtime errors that name the failing call, number formats,
freeing temporaries), then the data side (SQL and Parquet connectors), then
WebAssembly.

Graphics as wide and complex as Qt (user's answers, 2027-01-01): first widgets
and desktop comfort (dialogs, tool bar, status bar, docking, icons,
multi-selection, style colors), then a free PDF writer in GUBID (printing by
opening the PDF), then 2D transforms and animations; start 3D with the SDL3 GPU
interface when possible. Accessibility (screen readers) comes later. Done so
far: the `dialogs` library (message box, input, color chooser), icons on
buttons with a tool button, multi-selection, a status line, dock
panels, the PDF writer (libraries `pdf` and `compress`) and 2D transforms
(graphics exports 47-51; scenes already glide with easing) and 3D (graphics
exports 52-62, library `three`, application `viewer3d`) and tab rows that
scroll with `<` and `>` when they are wider than their window.
Joining texts already works with `add`, and the text form keeps no infix
operators. Data connectors are done: SQLite (library `sql`) and Parquet
(library `parquet`, written in GUBID). Next: WebAssembly in the browser (a host
page, then graphics), unless question file `data-connectors.md` says otherwise.

Priority before the rest of that list (user's answer, 2027-01-01): a compact
text form of GUBID, close to what `function-show` prints, turned into batches by
the helper, and the database as the source, changed one function in place
instead of rebuilt from files. First measured step: convert one library's
functions and compare size, errors and tool calls.

Done: `gubid text-apply` and `text-batch`, written in GUBID (see
[AuthoringGuide.md](AuthoringGuide.md)); signature changes and `delete fN`
included. All libraries converted to text give identical functions and are
20-47% of the JSON size. Not yet: changing functions with owned lists, and
turning `libraries/` and `applications/` into helper-exported database programs.

3D shaders (user's answer): a fixed set (flat color, lit mesh, textured),
compiled by us and shipped inside the library header.

Long term, after item 6: connectors to other formats and stores, such as
Parquet and SQL databases through ODBC.

WebAssembly (mandatory requirement 4): programs and libraries without libcurl
or SDL3 build for WASI and run under Node or, once put in a page by
`applications/web_page.gub`, in a browser. Next (user's answers, question file
`webassembly-browser.md`): interactive web programs are written as an event
function instead of a loop; `window` and `graphics` draw on an HTML canvas
through one JavaScript file (2D first, 3D later); widgets applications
(showcase, notes, expenses) come first; `http` later through the browser's
`fetch`.

The phases below are the earlier, longer-term order.

## Working-in-GUBID trials: complexity and language gaps

Trial of 2027-01-02 (bank ledger program, GUBID against Python, same hidden
checks, one fresh agent each; record in
[FreshAgentTrials.md](FreshAgentTrials.md)):

| | GUBID | Python |
| --- | --- | --- |
| Write: checks passed | 11/11 | 11/11 |
| Write: tool calls, lines, time | 17, 168, 87 s | 5, 95, 27 s |
| Change in place: checks passed | 19/19 | 19/19 |
| Change: tool calls, time, errors | about 55, 240 s, 12 | 20, 74 s, 2 |

Writing is more verbose but not more complex: the concepts map one to one.
Changing code in place was clearly harder, mostly because editing commands
were missing, not because of the language. Function and node IDs were kept
throughout.

Done after the trial (all keep the IDs of what stays):

- `add` takes several statements;
- `replace STATEMENT`, `condition STATEMENT value` and
  `parameter fN name: type = value` (updates every caller);
- `less`, `greater` and the like on texts; `int64_maximum()` and
  `int64_minimum()`.

Done after that (linear authoring: an AI writes in the order it reads the
requirement):

- `here NAME` / `more NAME` and `more FUNCTION` sections in any order;
- many edits of one block in one text, all numbered as listed, with new names
  shared between the sections of a function;
- `before`, `after`, `into` and `else STATEMENT`, so plain `function-show` is
  enough;
- `parameter fN remove pM`, updating the callers.

Done after the [second comparison](FreshAgentTrials.md) (writing passed with no
failed apply; the change needed 22 calls instead of about 55):

- `parameter` combines with the other steps of a text (new and rewritten calls,
  variables added for the passed value);
- `value STATEMENT expression` and `field TYPE.name: type = value`;
- the wrong-number-of-values message gives both numbers.

Done after that:

- `min`, `max`, `text_length`, `starts_with`, `ends_with`, `find`, `substring`
  and `trim` without a `use` line, added to the program as GUBID functions on
  first use (`split` was already a list operation);
- `result fN type`.

Still missing, in order of expected value:

1. Report every error of a text at once, not only the first.
2. Variable numbers: applying a text already returns them; declaring ahead of
   the value is asked in `autopilot_piloting/questions/variable-ids.md`.
3. Steps on a function by what the code says instead of node numbers.
4. `catch` added to an existing `try`, and moving an expression into a variable.
5. Reordering parameters (no effect on behaviour, low value).
6. A stub for a function not written yet, so a program can be built and tried
   while parts are missing, without writing a dummy `return`.
7. One command to build and run with given input, and runtime errors that name
   the statement.
8. Live sessions (call and patch a running program), after the editing work
   (approved by the user). No coding server for tool calls alone (user agreed).

Scale requirement from the user: programs of thousands and thousands of
functions, a professional language meant to replace Python and Java. Commands
that read one function must therefore stop loading the whole program (measured:
1.5 to 3.3 s per call on a 67 MB database). Measure before and after, and plan
this before live sessions.

Memory is a second limit: applying a 141-line GUI program that uses the widgets
library takes 56 s and 3.4 GB (measured 2027-01-03, same before and after the
editing work). It killed one test in a parallel full run. Find where
`text-apply` spends it before programs grow.

## 0. Stabilize the current work

1. Finish any partially implemented change; test it and either complete it
   or document a genuine blocker without abandoning unverified code.
2. Process any pending native Windows validation results and address reported
   failures. The previous SQLite cleanup failure was fixed and validated; later
   snapshots require their own native results. Cross-compilation or Linux
   execution does not replace native Windows validation.

Exit: no unfinished changes for this phase, focused tests pass, and the
Windows result is recorded separately as passed, failed or pending.

## 1. Language foundations needed by the database

Implement only features with a concrete database use case first, keeping the
machine-oriented graph representation and the no-operator requirement.

1. Identify repetitive and error-prone database authoring patterns and
   improve graph builders and inspections, including type and scope diagnostics.
   Maintain informative intentions for definitions, argument and return nodes,
   so an AI can understand them without prior project knowledge.
2. Design and implement typed aggregate records and field access suitable for
   page descriptors, workspace groups and structured arguments. Define
   semantics, validation, representation, compiler lowering and library ABI;
   exercise the feature in GUBID-authored database code. The initial design and
   staged delivery are recorded in [Aggregates.md](Aggregates.md).
3. Implement distinct typed handles or references and check invalid mixing,
   lifetimes and relevant ownership boundaries. Preserve the chosen portable
   memory model and measure significant performance and memory tradeoffs.
4. Improve scoped resource management and error propagation so file, buffer
   and transaction resources are safely released on normal and exceptional
   paths. Add missing standard-library operations and helper support as needed.
5. Apply the features to a representative existing storage component and
   validate equivalent behavior, generated builds, diagnostics and platforms.

Each feature must include registry/schema compatibility as applicable,
compiler support, graph helper support, tests, documentation and skill and
knowledge updates. Resolve a design question autonomously when requirements
permit; record genuinely blocking decisions for the user.

Exit: representative database code can use these foundations end-to-end;
remaining language features not needed by the database stay in phase 3.

## 2. Finish the database and qualify the switch

The switch is done: the user approved it on 2026-12-29 after a passing native
Windows batch. Items below that are still open (GUBID-side graph operations,
power-loss testing) continue as improvements and do not block phase 3. macOS
is tested by CI since 2026-12-29.

The user confirmed this is a first build: compatibility with experimental
formats is optional, not a goal in itself. Prioritize moving database
coordination and graph operations from Python/SQLite into GUBID-authored
libraries; [PythonAndGubid.md](PythonAndGubid.md) distinguishes current
components from the intended runtime.

1. Done: one format, the database directory with deep B+trees, several
   allocation bitmaps and large values
   ([DatabaseArchitecture.md](DatabaseArchitecture.md)).
2. Complete atomic graph-wide mutations, reference and semantic validation,
   adjacency access, page reclamation and merging in GUBID. Replace the
   Python-coordinated, SQLite-backed graph staging path rather than treating it
   as the finished engine.
3. Complete recovery and journal publication on supported platforms, including
   the Windows handle-sharing, identity and durability design. Preserve
   fail-closed behavior until a platform implementation is verified.
4. Complete SQLite interchange and migration, including consistent snapshots,
   round trips, validation, failure cleanup, compatibility and rollback.
5. Qualify with reference-model and randomized tests, interrupted-write and
   recovery tests, native Linux and Windows runs, actual macOS validation when
   available, and representative performance and resource measurements.
   Record filesystem and durability assumptions and any unverified platforms.
6. Document results and obtain explicit user approval before changing the
   authoritative compiler/coding database away from SQLite.

Exit: the approved replacement passes the relevant functional, migration,
recovery and platform gates; the switch is explicit and reversible. A prototype,
cross-build or Linux-only success does not satisfy this gate.

## 3. Continue the language implementation

Once the database switch is qualified and approved, resume the broader
language roadmap: remaining types and operations, memory and error models,
semantic validation, libraries, optimizer, tooling and platform support.
Retain forward references and scoped ghost identities. The warning-oriented
development build for unimplemented prototypes is done (see
[IntegerSubset.md](IntegerSubset.md#development-builds-with-unimplemented-functions)).
Treat cross-function transfer capabilities as exploratory.
Self-hosting and WebAssembly remain later goals. Continue updating the helper,
skill, knowledge graph, tests and progress table with each significant step.
