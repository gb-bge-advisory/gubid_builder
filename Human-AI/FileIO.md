# Text file I/O

The initial standard file library uses UTF-8 paths and text. Library ID 2 in
bundle 2 exposes these provisional external IDs:

| ID | Function | Signature | Behavior |
| --- | --- | --- | --- |
| 1 | read | `(text path) -> text` | Read the entire file; reject invalid UTF-8. |
| 2 | create | `(text path, text content) -> int64` | Exclusively create a new file, never overwrite an existing one. |
| 3 | replace | `(text path, text content) -> int64` | Write a same-directory temporary file, then atomically replace the destination. |

Both writes return `0` on success. A create failure after opening a new file
may leave partial contents. Replacement does not intentionally modify the
destination until rename succeeds; atomicity depends on filesystem support and
is not a durability guarantee. On POSIX, the replacement file has the
temporary file's restrictive permissions and replaces a symbolic link itself.
No directory or file `fsync` guarantee is provided.

Paths must be nonempty UTF-8 without NUL. Text contents may include NUL; line
endings and UTF-8 BOMs are preserved. Windows paths are converted to UTF-16
and opened using wide APIs. The Windows target is cross-compiled in tests, but
has not been executed on Windows. macOS has not yet been tested.

## Example

From the repository, with Python, a C compiler and archiver:

```sh
python3 -m gubid example-io io.sqlite --output hello.txt --text "Hello from GUBID!"
python3 -m gubid build io.sqlite --name io-001
./build/test-versions/io-001
```

The program creates `hello.txt` relative to the **execution** directory and
prints `0`. If the file exists, it catches the I/O exception and prints `-1`
without overwriting the file. To copy a file instead, use `--input input.txt`
instead of `--text ...`; add `--replace` to opt into atomic replacement.
On Windows, run `build\test-versions\io-001.exe`.

For an existing code database, `library-bind DB LOCAL_ID 2 EXTERNAL_ID
--standard` creates the local external-function node and a typed prototype.
`edges DB LOCAL_ID` locates the prototype; its argument definitions are used
by the call's argument nodes. `stdlib-list` provides signatures and possible
exception IDs. Calls reference the local node, not the external ID directly.

## Text and errors

The provisional `text` type has built-in node ID 5. Schema 6 stores literals in
`text_constants(node_id, value)` as Unicode SQLite text. Text values are
immutable UTF-8 byte sequences with a length, so embedded NUL is preserved.
Text returned from files is retained until the program exits, then released;
this temporary process-lifetime allocation is not the final memory model.

The exception hierarchy and numeric IDs are in
`gubid/data/node-kinds.json`; catalog functions list their possible errors.
`exception` 6 is the root; `io_exception` 8 is the parent of invalid UTF-8 9,
not-found 10, already-exists 11, other I/O error 12, and invalid path 14.
Allocation failure 13 is a separate child of the root. The exception model,
including catching, is described in [ErrorHandling.md](ErrorHandling.md).

The compiler supports text and int64 parameters/results in user functions and
the bundled file library. General user-defined library exports with arguments
or text, exception payloads, strings operations, streaming, and general
resource lifetimes remain future work.
