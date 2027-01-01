# GUBID

GUBID is an experimental language written by machines. A program is not a source
file: it is a database of numbered nodes, each with its intention, that an AI
changes in a compact text form or with JSON batches. The `gubid` program checks
the database, shows it as pseudocode and compiles it to native code through C.

## In this archive

| File | Content |
|---|---|
| `gubid` (`gubid.exe`) | The whole toolchain, standard libraries included |
| `SKILL.md` | The skill that lets an AI write GUBID |
| `AUTHORING.md` | How to read, write, check and build programs |
| `LibraryReference.md` | The standard library operations |
| `CBindings.md` | Calling C functions from a GUBID library |
| `hello.json`, `examples/` | Batches and test cases |
| `libraries/` | Libraries written in GUBID (`.gub` text, applied with `text-apply`): text, JSON, command line, HTTP, CSV and JSON tables, dates, typed data frames, binary serialization, numeric arrays, full screen, windows and graphics |
| `applications/` | Programs written in GUBID: the interactive data shell, an expense window and a JSON report |
| `zoneinfo/` (Windows only) | Time zone files for the dates library (IANA, public domain) |
| `LICENSE`, `NOTICE` | Apache License 2.0 |

## Requirements

`gubid` itself needs nothing else. Building a GUBID program needs a C compiler
and `ar`:

- Linux: GCC or Clang with binutils.
- macOS: the Xcode command line tools (`xcode-select --install`).
- Windows: MinGW-w64 GCC, for example from MSYS2 (UCRT64), with its `bin` folder
  on `PATH`.

Programs that use the HTTP library also need `libcurl`, and programs that open
windows need Tcl/Tk 8.6 with its development files; the graphics library needs
SDL 3.4 or newer (see `AUTHORING.md`).

## First program

```sh
./gubid store-init program
./gubid graph-apply program hello.json
./gubid function-show program
./gubid build program --name hello
./build/test-versions/hello
```

The last command prints `42`. On Windows, write `gubid.exe` and
`build\test-versions\hello.exe`. Builds never replace a file: use a new name for
each one.

To give an AI the toolkit, add this folder to its workspace and ask it to read
`SKILL.md`.

## Check your download

The binaries are not signed. Compare the archive with the published `.sha256`
file (`sha256sum -c`, `shasum -a 256 -c`, or `Get-FileHash` on Windows). If
macOS refuses to start `gubid`, run `xattr -d com.apple.quarantine gubid`; on
Windows, choose "More info" and "Run anyway" in the SmartScreen dialog.
