# Plan: the compiler in GUBID

Required for the first release (user decision, [Questions.md](Questions.md) 19):
GUBID programs are compiled and edited without Python.

## Design

- `gubid compile DIRECTORY OUTPUT.c` is a GUBID program. It reads the stored
  trees itself, like the inspector, and writes
  C to a new file. The C compiler stays an external tool.
- Oracle: for every program it accepts, the output is byte for byte the output
  of `gubid/compiler.py` (`compile_c`). Anything it cannot compile yet is
  refused with the node ID, before the output file is created.
- It keeps the structure of the Python compiler (functions found from the entry,
  temporaries numbered in traversal order, functions written in node order), so
  that the two can be compared while both exist.
- Text is collected in growable byte buffers (library 6); edges and compiled
  functions are sorted vectors (library 7).
- It is one executable, `gubid`, with the commands `compile`, `build`, `inspect`,
  `edit` and `graph-apply`, committed as `gubid/data/tools/gubid.json` and
  built from `bootstrap/`. The paragraphs below that name `generate_*.py` describe
  how these parts were authored; since the freeze they change in the database.

## Slices

Each slice ends with a test that compares both compilers on programs using
exactly what the slice adds.

| # | Content |
|---|---------|
| 1 | Entry function, integer constants, `add`, return; program and `main` text |
| 2 | Calls between functions, arguments, recursion |
| 3 | Variables, `if`, `while`, `for`, comparisons |
| 4 | Checked arithmetic, boolean, bit operations and shifts |
| 5 | Text and bytes constants, standard-library imports |
| 6 | `throw`, `require`, `try`/`catch`, scoped cleanup |
| 7 | Aggregates and resource handles |
| 8 | Libraries: exports, C header, manifest, imports of user libraries |
| 9 | Refusal of invalid programs (the checks of the Python compiler) |
| 10 | Compile itself; commit the generated C as the bootstrap seed |

After slice 10: the build orchestration (running the C compiler and archiver),
graph batches, views (`function-show`) and database creation move to GUBID, then
Python is no longer needed to program. Recovery of a damaged database,
migration and test scripts may stay in Python (user, 2026-12-29,
[Questions.md](Questions.md) 21). A missing C compiler must be reported with an
error that an AI can act on.

## Status

Slices 1 to 10 are done (`tests/test_compiler_in_gubid.py`,
`tests/test_bootstrap.py`). The compiler compiles its own database to the same C
as the Python compiler. That C and the C of its libraries are committed in
`bootstrap/`, so the compiler builds without Python, from the repository root:

```sh
cc -std=c99 -O2 -o gubid @bootstrap/sources.txt -lm
```

After a change to the program, a library it uses or the C generation, run
`python3 scripts/make_bootstrap.py` (a test fails while the seed is stale).
Compiling its own database takes about 2 s.

The process library now has a `run` function (another program, no shell), and
`gubid` builds executables itself:

```sh
gubid build DATABASE_DIR --name NAME [--library MANIFEST]... [--output build] [--cc CC]
```

It writes `compiled-data/NAME.c` and `test-versions/NAME` under the output
folder, never replacing a version, and links the standard libraries whose C is
embedded in the compiler. The C compiler is `--cc`, else `GUBID_CC`, else the
first of `cc`, `gcc`, `clang` that starts; a missing one is reported with the
ways to install or name one.

`--library` links a built user library, static or shared, from its manifest.
`scripts/generate_linking.py` authors the port of the Python checks: nested
dependencies, signatures, error requirements, cycles and the target of the C
compiler. A standard library provided by the libraries' dependencies is linked
from there; shared libraries are copied beside the executable.

`gubid library-build DIRECTORY --name NAME [--link static|shared]
[--library MANIFEST]... [--output ROOT] [--cc CC] [--ar AR]` builds a user
library, its manifest and C header, as `python3 -m gubid library-build` does
(`scripts/generate_library_build.py`). It builds the standard libraries it needs
into `ROOT/compiled-data/stdlib`, the cache the Python builder also uses.
`tests/test_gubid_link.py` compares manifests and headers with Python's and
links libraries built by either tool with either builder.

## Database creation and views

`gubid store-init`, `check`, `functions` and `function-show` are authored by
`scripts/generate_views.py`. `tests/test_views.py` compares them with the Python
commands.

## Graph batches

`gubid graph-apply DIRECTORY BATCH.json|- [--preview] [--brief]
[--max-operations N]` is a port of the Python helper, authored by
`scripts/generate_graph_apply.py` and `scripts/graph_apply_*.py`. It reads the
batch with the JSON library, loads the edges, changes the stored records in one
transaction, checks references, containment and scopes, and compiles the result
in memory when `semantic` is set. `tests/test_graph_apply.py` compares its
result and exported tables with the Python tool. Differences: semantic refusals
use the wording of the GUBID compiler, the failing operation is always named,
and `allow_unimplemented` is not supported yet.

Next: `float64`.

Slice 9 makes the same accept or refuse decision as the Python compiler for the
language version, standard-library versions, database structure, types,
signatures and nesting limits. It was compared on random mutations of the test
programs and on programs written to break single rules; this is strong evidence,
not a proof.
The C file of a library carries the intention metadata, from which the Python
build tools derive the manifest; metadata above 16 MiB is refused because the
GUBID compiler does not compress it.

Decided for slice 9 (user, 2026-12-29): the GUBID compiler makes the same
accept or refuse decision as the Python compiler and reports the node ID with a
short reason of its own; the message texts need not be identical. After slice 10,
one process function (a program and its argument list, no shell, returns the
exit status) is added so that the build can run the C compiler and archiver.
