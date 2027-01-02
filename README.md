# GUBID builder

An early exploration of GUBID, a machine-authored programming language whose
programs are stored in a database. The requirements are unfinished.

- [Writing programs in GUBID](Human-AI/AuthoringGuide.md) — start here to read,
  write or change a GUBID program
- [Graphics library](Human-AI/GraphicsLibrary.md) — windows, drawing and widgets
  from a GUBID program
- [JSON library](Human-AI/JsonLibrary.md) — read, change and write JSON from
  a GUBID program
- [Requirements](Requirements/MainRequirement.md)
- [Questions and proposals](Human-AI/Questions.md)
- [Initial architecture](Human-AI/Architecture.md)
- [Historical implementation plan (archived)](Human-AI/archive/ImplementationPlan.md)
- [First program decisions](Human-AI/FirstProgram.md)
- [Memory-model options](Human-AI/MemoryModels.md)
- [Specialized memory design](Human-AI/MemoryArchitecture.md)
- [Error-handling options](Human-AI/ErrorHandling.md)
- [Implemented integer subset](Human-AI/IntegerSubset.md)
- [Coding in GUBID and language evolution](Human-AI/CodingInGubid.md)
- [Building and using libraries](Human-AI/Libraries.md)
- [Calling C functions from a library](Human-AI/CBindings.md)
- [Code intentions and published library graphs](Human-AI/Intentions.md)
- [Distribution and standard libraries](Human-AI/Distribution.md)
- [Text file I/O and exceptions](Human-AI/FileIO.md)
- [Binary data and file libraries](Human-AI/BinaryData.md)
- [Database architecture and roadmap](Human-AI/DatabaseArchitecture.md)
- [Language knowledge graph](knowledge/language-graph.json)
- [Agent skill](.github/skills/gubid/SKILL.md)

The experimental Python/SQLite helper creates and structurally checks a code
database, and emits C99 for a narrow integer subset. It is not a full language
compiler or validator. With Python 3 and a C99 compiler installed:

```sh
python3 -m gubid example example.sqlite --user-function
python3 -m gubid validate example.sqlite --profile executable
python3 -m gubid build example.sqlite --name test-001
./build/test-versions/test-001
python3 scripts/run_tests.py
```

The example prints `42`. Generated C is stored in `build/compiled-data/` and
test executables in `build/test-versions/`. Each build name must be new; build
outputs are not tracked by Git. A failed build may leave its generated C for
inspection.

New code is kept in a GUBID database directory (Linux, Windows and macOS; a C
compiler and `ar` are required). `validate`, `compile-c`, `build`, inspection,
search and the authoring commands accept the directory:

```sh
python3 -m gubid store-init program                    # or: store-create example.sqlite program
python3 -m gubid graph-apply program batch.json
python3 -m gubid store-export program program.sqlite   # back to SQLite
```

A change is one GUBID database transaction. `python3 -m gubid store-check
program` verifies the whole stored database.

The `gubid` program is written in GUBID. One executable has the commands that
work without Python or SQLite. `tool-build` compiles it from the C in
`bootstrap/`, as `cc -std=c99 -O2 -o gubid @bootstrap/sources.txt -lm` does
without Python:

```sh
python3 -m gubid tool-build --output build/tool
build/tool/test-versions/gubid store-init program         # new empty database
build/tool/test-versions/gubid check program              # verify the whole database
build/tool/test-versions/gubid functions program          # one line per function
build/tool/test-versions/gubid function-show program      # exports and entry as pseudocode
build/tool/test-versions/gubid function-show program 1000000 --ids
build/tool/test-versions/gubid inspect program            # entry and public functions
build/tool/test-versions/gubid inspect program 1000027    # one node, its value and edges
```

`store-init`, `check` and `function-show` give the same database, result and
text as `python3 -m gubid store-init`, `store-check` and `function-show`.
`functions`, `function-show` and `inspect` never write. They fail if another
process holds the database, and refuse a database left by an interrupted change.
`check` recovers such a database (as `graph-apply`, `edit` and `import` also do
before they write), then verifies it.

`export` writes a database as interchange JSON to a new file, with the same bytes
as `python3 -m gubid export`; this is the form programs take in Git. `import`
builds a database directory from such a file and refuses a document that is not
valid (unknown fields, duplicate keys, missing targets, containment cycles):

```sh
build/tool/test-versions/gubid export program program.json
build/tool/test-versions/gubid import copy program.json
```

`import` reads only schema version 7, the current one.

`edit` changes the stored database itself. It sets intentions and the values of
integer, float64 or text constants, and adds or removes nodes and edges:

```sh
build/tool/test-versions/gubid edit program intention 1000027 "What this node is for."
build/tool/test-versions/gubid edit program value 1000031 -42
build/tool/test-versions/gubid edit program add-node 15 "A constant."   # KIND INTENTION
build/tool/test-versions/gubid edit program add-edge 1000027 1000040 2 0  # SOURCE TARGET KIND POSITION
build/tool/test-versions/gubid edit program remove-edge 1000050
build/tool/test-versions/gubid edit program remove-node 1000040
```

A change that would leave a missing reference or a containment cycle is refused
and nothing is written. It takes the same lock as the Python tools, recovers an interrupted change and
commits one transaction, first growing the database file in its own transaction
when there are too few free pages.

`graph-apply` applies a batch written for `python3 -m gubid graph-apply` (from
a file, or `-` for standard input) with the same operations, options, result and
database changes:

```sh
build/tool/test-versions/gubid graph-apply program batch.json --preview --brief
build/tool/test-versions/gubid graph-apply program batch.json
```

It accepts `--preview`, `--brief` and `--max-operations N`. Some refusals are
worded differently (semantic errors report `gubid: node N: …`, and the failing
operation is always named). `allow_unimplemented` is not supported yet.
`replace_body`, which rewrites a function in place
([Authoring guide](Human-AI/AuthoringGuide.md)), exists only here.

`test` runs behaviour cases ([tests/cases](tests/cases)). A case is a batch with
the `output` and exit `status` (default 0) its program must give, or `refused`,
part of the message with which the batch or its build must be refused:

```sh
build/tool/test-versions/gubid test tests/cases/language.json
```

```json
{"cases": [{"name": "sum", "output": "42\n", "batch": {"format": "gubid-graph-batch", "...": "..."}}]}
```

Each case gets a new database, build and working directory under
`build/test-runs` (`--output` changes `build`; `--cc` picks the C compiler).
`output` is standard output and standard error together, without carriage
returns. The command prints one line per case and returns 1 when a case fails.

`compile` writes C ([plan](Human-AI/CompilerInGubid.md)). It compiles programs and
libraries of int64 and text/bytes values, calls, arguments, constants,
variables, `if`, loops, the integer operators, typed exceptions (`throw`,
`require`, both `try` forms and scoped cleanup), aggregates, resource handles,
checked calls, standard-library and user-library functions, and refuses the
programs that the Python compiler refuses. A second output path compiles a
library and its C header:

```sh
build/tool/test-versions/gubid compile program program.c
build/tool/test-versions/gubid compile library library.c library.h
```

The program compiles itself, and its generated C is committed, so a C compiler
alone builds it, and it then builds executables from database directories:

```sh
cc -std=c99 -O2 -o gubid @bootstrap/sources.txt -lm
./gubid build program --name demo
```

Add `--library MANIFEST` to link a user library, built with
`./gubid library-build program --name demo` (add `--link shared` for a shared
library).

Release archives hold that program with the documents an AI needs to use it
without this repository ([release/README.md](release/README.md)). Build the one
for this platform with `python3 scripts/package_release.py --verify` (under
`build/release/`); the "Release archives" workflow builds all five. GUBID is
licensed under [Apache-2.0](LICENSE).

The committed JSON programs under `gubid/data` are the source of `gubid` and its
libraries; see [changing a GUBID program](Human-AI/SessionGuide.md#changing-a-gubid-program).

For initialized locals and a while loop, run `python3 -m gubid example-control
control.sqlite`, then build that database as above. It prints `4`; see
[Integer subset](Human-AI/IntegerSubset.md) for graph shapes and limitations.

To install the experimental compiler and its bundled standard-library data,
run `python3 -m pip install .` from this directory. The `gubid` command is
then available outside the repository. It still needs Python, a system C
compiler and `ar`; generated executables do not need Python.

The CLI builds shared libraries by default and puts them next to the generated
executable; distribute those files together. Use `--link static` for static
standard libraries. See [Distribution](Human-AI/Distribution.md) for packaging the
compiler as an application and the remaining system-toolchain requirements.

For example, discover and use the provisional int64 library:

```sh
gubid stdlib-list
gubid example-consumer standard-example.sqlite --library-id 1 --external-id 2 --standard
gubid build standard-example.sqlite --name standard-001
./build/test-versions/standard-001
```

The program prints `9223372036854775807`. The build automatically prepares
and links the referenced standard library. The local binding is explicit;
see [Distribution](Human-AI/Distribution.md) for the cache and limitations.

Text-file examples are available through `python3 -m gubid example-io`;
see [Text file I/O](Human-AI/FileIO.md) for commands, error behavior, and
safe create versus atomic replace.

On Windows, use `python` or `py -3` instead of `python3`, and provide a C99
compiler such as GCC with `--cc gcc`. The executable is
`build\test-versions\test-001.exe`. To cross-compile from Linux using MinGW,
use `--cc x86_64-w64-mingw32-gcc --windows`.

Existing prototype version-1 through version-5 databases can be upgraded with
`python3 -m gubid migrate example.sqlite`; back up valuable files first.