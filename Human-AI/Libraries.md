# GUBID libraries: initial implementation

This describes the user-built library prototype for the currently supported subset:
functions taking int64, text, bytes or supported fixed aggregates as arguments
and returning one such value. Library-to-library dependencies and propagation of
built-in typed exceptions are supported. Explicit runtime dynamic loading,
package management, external ABI integration, and user-defined exception
identities across library boundaries are not implemented.
Local functions may call themselves or each other recursively; native stack
exhaustion is not checked or converted to a GUBID exception.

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
- A caller's local external-function node can contain a prototype specifying
  one return and any number of int64, text, bytes or aggregate argument definitions.
  Its calls refer to those local definitions. A leaf external-function node
  denotes the original no-argument int64 signature. The build compares every
  used external signature with the supplied manifest before invoking the linker,
  in addition to checking ABI, target and export ID.
- IDs and node kinds are provisional. The user must assign library IDs
  uniquely and coordinate external IDs; changing an existing ID or signature
  can break consumers. There is no registry, dependency solver, or automatic
  version selection.

Schema 6 stores `library_id`, export external IDs, import bindings, and their
origins. Schema 1-5 databases can be migrated; schema-4 imports remain
external, and old exports retain their local IDs but have
`NULL` external IDs until explicitly assigned. Existing language-version-1
programs remain supported. Binding a new import upgrades known versions to the
current version;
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
Pass `--library PATH` for each user-library dependency. Bundled dependencies
are resolved automatically. The manifest records relative dependency manifests
and imported signatures; consumers link the transitive graph and reject cycles,
missing exports, conflicting origins, pinned-bundle mismatches and incompatible
signatures. Shared libraries require shared dependencies. Keep manifests and
their referenced artifacts together for subsequent builds.

The manifest's `errors` lists, for each export, the exception types it can raise
(found by following its calls); `library-info` shows them as `raises`. An error
of a further third-party import appears as `any of library N`.

Callers outside GUBID include the C header `build/test-versions/NAME.h`, which
declares each exported function with its intentions and the errors it may raise,
and lists the error codes.
`int64` and handles are `int64_t`; `text` and `bytes` are a `{data, length}`
struct passed by value; the last parameter receives the result. A shared library
build also copies its shared dependencies into `build/test-versions/`, so that
directory can be linked or loaded (for example with Python `ctypes`) as is.

To bind an export in a caller, use
`python3 -m gubid library-bind caller.sqlite LOCAL_ID LIBRARY_ID EXTERNAL_ID`.
This creates or uses an unbound local external-function node and adds the
binding transactionally; it does not create a call expression. An existing
binding is not overwritten. A call node refers to that local ID and
contains an argument list as described in `IntegerSubset.md`. For a typed user-library function, author its local prototype and argument
definitions, or pass `--manifest PATH` to create the prototype from the
library manifest. The program still needs to create call and argument nodes.
The eventual build validates the manifest, target, dependencies and signature;
the bind command alone does not authenticate a library.
For a bundled function add `--standard`; its catalog entry must exist. Bundled
text-file functions support typed arguments and returns; binding them also
creates their local prototypes. See `FileIO.md`.
Aggregate signatures require an explicitly authored local prototype and a
binding without `--manifest`; the build compares its field shape with the
versioned manifest. See [Aggregates.md](Aggregates.md) for identity and ABI
limitations.
`library-info` shows a database's imports and exports. `graph-apply` supports
setting `library_id`, creating or updating an `export`, and explicitly
adding or removing import and export bindings in an atomic graph batch.
Graph-batch `import` pins standard bundles but does not generate prototypes
or check user-library manifests; its `library_function` operation does both for
a published GUBID library, and `library-info NAME.library.json` shows what one
offers ([AuthoringGuide.md](AuthoringGuide.md#use-a-library-someone-else-built)).
Removal does not cascade to nodes or calls.
See `Architecture.md`.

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

The manifest refers to its library using a relative path. To hand a built
library to another programmer without its source database or generated C, run:

```sh
python3 -m gubid library-package build/compiled-data/library-001.library.json --output library-001-package
```

The folder holds the manifests of the library and of its dependencies, their
binaries and C headers; the command prints the manifest to pass to
`--library` or `library_function`. It can be moved as a whole. A package works
only for the compiler target it was built for. The consumer build compiles its
own standard libraries, which replace the copies in the packages, so packages
built by different toolchains or with different standard functions can be used
together. A standard library named with `--library` is used as it is, and a
package made by another GUBID version may need rebuilding by its author.
The consumer build copies a shared library next to the executable if needed;
include both when distributing the executable. User libraries with typed exports use `gubid-values-v2`, with parameter and
result types for each external ID in the manifest. No-argument int64-only
libraries use `gubid-int64-noargs-v2`. Libraries with aggregate exports use
`gubid-aggregate-values-v1`, or `gubid-aggregate-values-v2` for nested
aggregates. Functions return an int64 error identity
and write their result through an output parameter. Text and bytes are immutable views:
their current backing storage remains valid only according to the existing
process-lifetime rules; there is no new ownership-transfer or resource ABI.
The manifest is not a security or authenticity mechanism. Only link and run
libraries and generated programs from trusted sources.

Experimental GUBID-authored source library 59 provides Unicode-scalar text
counting, indexing, slicing, concatenation, comparison and search. Its slice borrows
the input while concatenation allocates; see [BinaryData.md](BinaryData.md#experimental-scalar-text-library)
for the ABI, complexity and Unicode limitations.
Source library 63 supplies int64 bit-pattern counts, searches, reversal and
range extraction/insertion; see [IntegerSubset.md](IntegerSubset.md#experimental-int64-bit-utilities).
Source library 65 adds signed min/max, clamp, sign, saturating arithmetic and
rounded division; see [IntegerSubset.md](IntegerSubset.md#experimental-signed-int64-utilities).

Newly built GUBID libraries also publish their reachable intention graphs.
Inspect them without loading the binary using `gubid library-intentions`.
This includes reachable private helper intentions, so review them before
distributing a library. See [Intentions.md](Intentions.md).

Built-in typed exceptions propagate from library functions and may be caught
by the caller. User-defined exception identities in libraries remain unsupported. An executable
database with declared exports is currently rejected by `build`; build that
database as a library separately rather than silently dropping its exports.
