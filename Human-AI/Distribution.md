# Compiler distribution and standard libraries

## How it works

GUBID's compiler reads a SQLite code database, checks the supported graph and
generates C99. A system C compiler then turns that C into a native executable.
Calls refer to local numeric IDs bound to `(library ID, external ID)`;
standard-library imports also pin a bundle version. The linker resolves those
IDs to exported native symbols.

The CLI now defaults to **shared libraries**: Windows `.dll`, Linux `.so` or
macOS `.dylib`. It builds the necessary bundled libraries on first use and
places copies alongside the executable, without overwriting conflicting files.
The generated program refers to these files at runtime; distribute the
executable **and** its libraries together. Linux uses `$ORIGIN` and macOS
`@loader_path`; Windows uses the application's directory. Normal OS loader
search and environment settings still apply. Only run executables and
libraries from trusted locations.

The int64 library is authored as a GUBID code database. Text I/O, bytes and
binary-file operations, positioned file handles and checked numeric buffers
currently use native C implementations behind the same
GUBID numeric-ID binding; they are not yet written in GUBID. They are
provisional libraries, not a complete standard library.

`--link static` selects embedded static standard libraries. Explicit user
libraries follow their supplied manifest, whether static or shared. The Python
`build` and `build_library` APIs retain their existing static defaults; pass
`linkage="shared"` to select shared libraries.

## Compiler installation and packaging

The development CLI is Python 3.9+; install it with `python -m pip install .`
and run `gubid`. No Python installation is needed for compiled GUBID programs.
For an application-style compiler without an installed Python interpreter, on
**each target OS** run:

```sh
python -m pip install ".[distribution]"
python scripts/package_compiler.py
```

Keep the whole `build/distribution/gubid/` directory together. Its compiler
is `gubid.exe` on Windows, `gubid` on Linux/macOS, with a bundled Python
runtime and bundled standard-library source data. The compiler application
still needs a compatible **system C compiler** on `PATH` (`gcc` and `ar` on
Windows, or an explicitly selected `--cc`/`--ar`); it is not yet a
self-hosted compiler or a complete bundled toolchain. Generated applications
need no Python. A Windows package must be built on Windows; cross-compiling a
GUBID application from Linux does not cross-build the Python compiler.
`.github/workflows/compiler-package.yml` packages the compiler on Linux, Windows
and macOS, runs a program it builds, builds the `gubid` program from
`bootstrap/` and checks that both read the other's database, and keeps
each package as a workflow artifact. Linux packages depend on a
compatible OS and glibc. Review third-party dependency licenses and toolchain
redistribution terms before publishing a release.

## Native Windows validation

From a repository checkout on Windows with Python 3, GCC and `ar` on `PATH`,
run `.\scripts\windows-validation.ps1` in PowerShell, or
`python scripts/windows_validation.py`. The offline runner executes the test
suite, including native executable/shared-library builds and positioned-file
and cross-process locking tests. It creates a new directory under
`build/windows-validation/` containing `report.json` and `test-output.txt`;
its `work/` subdirectory is used for Python, compiler and subprocess temporary
files instead of the operating system's temporary directory. The PowerShell
launcher also sets its temporary directory inside `build/windows-validation/`
before starting Python. Custom `--output` directories must be inside the
repository. Temporary files managed by tests are normally removed; the report
and its work directory remain. These environment settings are not an OS
sandbox: third-party tools that ignore them may still write elsewhere.
The runner never overwrites an existing report or uploads data. Check the report for
skipped tests and review both files for local paths before sharing them.
Missing tools or test failures produce a failed report and nonzero exit.
For a batch of development steps, run its dedicated
`Windows-Validation/<batch>/validate.ps1` after the launcher has been committed.
It locates the last commit containing that launcher, rejects uncommitted changes
to the launcher, and exports that exact Git revision into a new directory under
`build/ws/`. The shorter path reduces Windows path-length pressure. It runs
the full native validation there, isolated from later worktree changes. Git,
Python, GCC and `ar` must be on PATH.
New snapshots include the runtime, scripts, tests, language graph, its
referenced source files and package metadata needed for validation, not the
entire project; `AGENTS.md` files are excluded. Launchers use the
snapshot-preparation code in the live checkout.
The `20261224-batched-validation` launcher also accepts `-ToolchainBin` pointing
to the directory containing the C compiler and `ar`, for example
`.\Windows-Validation\20261224-batched-validation\validate.ps1 -ToolchainBin 'C:\path\to\compiler\bin'`.
Alternatively set `GUBID_TOOLCHAIN_BIN` before launching it. Replace the
example path with the installed toolchain's actual bin directory; the option
prepends it only to the validation child process's PATH. Earlier pinned
launchers do not support this option. If the tools are absent, validation fails
before running tests.
The output reports the snapshot revision and the validation report directory;
`step.json` records the revision. Snapshots and reports remain on disk and may
be large. A pass applies only to that revision and does not qualify skipped
features. Run the separate PowerShell launcher from the live checkout, not a
snapshot; snapshots do not contain Git metadata.
The snapshot uses a short `s` directory, with `w` for the report and its work
directory, to reduce Windows compiler path-length failures. A very deeply
nested checkout can still exceed toolchain path limits.
The user reported a successful native Windows run for the two-level reader
milestone (`20261222-131758-3c60b0f3`); Linux runs also exercise the harness.

## Discovery and use

`gubid stdlib-list` displays the current bundled catalog. Bundle 5 contains
library ID 1 (`int64`):

| External ID | Function | Signature |
| --- | --- | --- |
| 1 | minimum | `() -> int64` |
| 2 | maximum | `() -> int64` |

Bundle 5 also contains text-file library ID 2; see [FileIO.md](FileIO.md)
for its three functions and signatures. Byte library ID 3 and binary-file
library ID 4 are described in [BinaryData.md](BinaryData.md). Numeric-buffer
library ID 5 is described in [MemoryArchitecture.md](MemoryArchitecture.md),
and positioned-file library ID 6 in [FileIO.md](FileIO.md). These are not a complete standard
library; IDs and signatures remain provisional.
An additional experimental GUBID-authored vector source library is installed
with the compiler and can be imported and built explicitly; see
[MemoryArchitecture.md](MemoryArchitecture.md#experimental-gubid-int64-vectors).
Experimental page I/O, journal, page-cache, record, map, routing,
two-level-reader, staged-update, single-tree coordinator, bounded page
write-set and staged-tree sources are installed as library IDs 9 through 19; they must be imported and built
explicitly with their matching dependency manifests. See
[DatabaseArchitecture.md](DatabaseArchitecture.md).
Bundle 6 also includes storage-path library ID 8; see [FileIO.md](FileIO.md#storage-path-primitives).
Bundle 7 adds reusable byte buffers and direct buffered I/O to library 6.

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
`build/compiled-data/stdlib/<compiler-target>/toolchain-v8/bundle-<version>/shared-library-<id>/`
(or `library-<id>/` for static builds).
The generated program C is in `build/compiled-data/` and its executable in
`build/test-versions/`, relative to the current working directory. Build names
cannot overwrite previous versions. The linker selects libraries, not
necessarily individual functions. Artifacts and cache are trusted local data;
the manifest is not an authenticity check. Rebuild the cache if it is damaged.
Changing bundled library contents requires a new bundle version. Bundles 1
through 6 remain available alongside bundle 7; imports are not automatically upgraded.
Runtime filenames include the toolchain ABI, bundle and library IDs so pinned bundles can
coexist. A different file already using a required runtime name is an error,
not silently replaced. Cached and runtime libraries are provisional and have
no established cross-release ABI compatibility policy.
