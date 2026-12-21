# Compiler distribution and standard libraries

## Current prototype

GUBID's compiler is an installable Python CLI which accepts a SQLite code
database, generates C99, and invokes a system C compiler to produce a native
executable. Building libraries additionally needs a compatible `ar`. Install
Python 3.9 or later and run `python -m pip install .` from the repository.
This installs `gubid` and its registry and standard-library data; no checkout
is needed at runtime. Python and the toolchain are needed for compilation,
but not to run a generated executable. Normal OS and C runtime libraries may
still be required. This is not yet a standalone compiler installer.

The user intends a self-hosting compiler later, while accepting a system C
compiler for now. Target-specific builds require the corresponding C compiler
and archiver. Platform releases, signed packages, a stable compatibility policy
and a library package manager are future work.

## Discovery and use

`gubid stdlib-list` displays the current bundled catalog. Bundle 3 contains
library ID 1 (`int64`):

| External ID | Function | Signature |
| --- | --- | --- |
| 1 | minimum | `() -> int64` |
| 2 | maximum | `() -> int64` |

Bundle 3 also contains text-file library ID 2; see [FileIO.md](FileIO.md)
for its three functions and signatures. Byte library ID 3 and binary-file
library ID 4 are described in [BinaryData.md](BinaryData.md). These are not a complete standard
library; IDs and signatures remain provisional.

To generate and build a program using the maximum:

```sh
gubid example-consumer standard-example.sqlite --library-id 1 --external-id 2 --standard
gubid library-info standard-example.sqlite
gubid build standard-example.sqlite --name standard-001
./build/test-versions/standard-001
```

It prints `9223372036854775807`. On Windows run
`build\test-versions\standard-001.exe` and supply `--cc gcc --ar ar` if
needed. On Linux, to cross-build for Windows x64, use a distinct name and add
`--cc x86_64-w64-mingw32-gcc --ar x86_64-w64-mingw32-ar --windows`.

For an existing database, `gubid library-bind DB LOCAL_ID 1 2 --standard`
creates the local-to-external binding; the program's call graph must still
refer to `LOCAL_ID`. Standard imports are explicitly marked and pin the
current bundle version. Existing external imports remain external even when
their numeric library ID matches a standard one. An unavailable pinned bundle
version is an error; no silent upgrade or fallback occurs.

Builds automatically compile and link required bundled libraries on first use,
then reuse them from
`build/compiled-data/stdlib/<compiler-target>/bundle-<version>/library-<id>/`.
The generated program C is in `build/compiled-data/` and its executable in
`build/test-versions/`, relative to the current working directory. Build names
cannot overwrite previous versions. The linker selects libraries, not
necessarily individual functions. Artifacts and cache are trusted local data;
the manifest is not an authenticity check. Rebuild the cache if it is damaged.
Changing bundled library contents requires a new bundle version. Bundles 1
and 2 remain available alongside bundle 3; imports are not automatically upgraded.
