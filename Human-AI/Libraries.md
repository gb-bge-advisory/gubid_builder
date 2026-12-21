# GUBID libraries: initial implementation

This describes the user-built library prototype for the currently supported subset:
non-recursive functions taking no arguments and returning one signed 64-bit
integer. Other signatures, library-to-library dependencies, explicit runtime dynamic loading,
package management, external ABI integration, and general typed exception
propagation from user-built libraries are not implemented.

## Identity and bindings

- Each library database has a positive integer `library_id` in metadata.
- A public function maps a **local function node ID** to a positive
  **external function ID** in `public_functions`. External IDs are unique
  within a library. One external ID per local function is currently supported.
- A caller has a separate local `EXTERNAL_FUNCTION` node. Its
  `library_imports` row maps that local ID to `(library_id, external_id)`.
  Calls in the caller refer to the local node, not the library's local ID.
- Imports record whether their origin is external or standard. Standard
  imports pin the bundle version and are resolved automatically during builds;
  external imports still require an explicit manifest.
- The caller and library currently agree on one fixed signature:
  no arguments, one int64 result. The linker checks the manifest's ABI and
  compiler target, and verifies that every used external ID is exported.
- IDs and node kinds are provisional. The user must assign library IDs
  uniquely and coordinate external IDs; changing an existing ID or signature
  can break consumers. There is no registry, dependency solver, automatic
  version selection, or library-to-library linking yet.

Schema 6 stores `library_id`, export external IDs, import bindings, and their
origins. Schema 1-5 databases can be migrated; schema-4 imports remain
external, and old exports retain their local IDs but have
`NULL` external IDs until explicitly assigned. Existing language-version-1
programs remain supported. Binding a new import upgrades versions 1, 2 or 3 to 4;
databases with unknown versions must be reviewed first.

## Manage a library

For an existing database, set its library ID, then publish an existing active
local function. These operations update the database:

```sh
python3 -m gubid library-id library.sqlite 100
python3 -m gubid library-export library.sqlite 1000000 7
python3 -m gubid library-info library.sqlite
python3 -m gubid library-build library.sqlite --name library-001
```

`library-build` validates the supported function grammar and emits C, an
object file, and a JSON manifest to `build/compiled-data/`; its shared
library goes to `build/test-versions/`. Only explicitly exported functions
get public C symbols. Build names cannot overwrite earlier outputs.
Pass `--link static` to generate a static archive instead.

To bind an export in a caller, use
`python3 -m gubid library-bind caller.sqlite LOCAL_ID LIBRARY_ID EXTERNAL_ID`.
This creates or uses an unbound local external-function node and adds the
binding transactionally; it does not create a call expression. An existing
binding is not overwritten. A call node refers to that local ID and
contains an empty argument list as described in `IntegerSubset.md`.
For a bundled function add `--standard`; its catalog entry must exist. Bundled
text-file functions support typed arguments and returns; binding them also
creates their local prototypes. See `FileIO.md`.
`library-info` shows a database's imports and exports. The current helper does
not yet provide a general graph-editing CLI.

## End-to-end example

From the repository directory, with Python 3, a C99 compiler, and `ar`:

```sh
python3 -m gubid example-library library.sqlite --library-id 100 --external-id 7
python3 -m gubid library-build library.sqlite --name library-001
python3 -m gubid example-consumer caller.sqlite --library-id 100 --external-id 7
python3 -m gubid build caller.sqlite --name caller-001 --library build/compiled-data/library-001.library.json
./build/test-versions/caller-001
```

The program prints `42`. On Windows use `py -3`, a compatible GCC/`ar` pair,
and run `build\\test-versions\\caller-001.exe`. To build Windows x64 versions
on Linux, pass `--cc x86_64-w64-mingw32-gcc --ar x86_64-w64-mingw32-ar` to
`library-build`, and `--cc x86_64-w64-mingw32-gcc --windows` to `build`.
Use distinct names for native and Windows versions.

The manifest refers to its library using a relative path, so keep the
`compiled-data` and `test-versions` layout together when moving artifacts.
The consumer build copies a shared library next to the executable if needed;
include both when distributing the executable. Existing static manifests
remain supported.
The manifest is not a security or authenticity mechanism. Only link and run
libraries and generated programs from trusted sources.

Newly built GUBID libraries also publish their reachable intention graphs.
Inspect them without loading the binary using `gubid library-intentions`.
This includes reachable private helper intentions, so review them before
distributing a library. See [Intentions.md](Intentions.md).

Overflow propagates from a library function and may be caught by the caller.
General typed exceptions from user-built libraries remain unsupported. An executable
database with declared exports is currently rejected by `build`; build that
database as a library separately rather than silently dropping its exports.
