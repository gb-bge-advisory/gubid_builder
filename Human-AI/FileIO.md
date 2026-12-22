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

The compiler supports int64, text and bytes parameters/results in user functions
and user-built libraries. Exception payloads, string operations, streaming,
and general resource lifetimes remain future work.

## Checked positioned-file handles

Bundle 5 standard library ID 6 provides native, single-threaded regular-file
handles. Bind functions with `library-bind DB LOCAL_ID 6 EXTERNAL_ID
--standard`. Handles are positive int64 values, not a distinct language type;
all operations validate liveness. `close` invalidates every copy, and handles
are not reused during the process. Remaining files and read buffers are
released on normal exit or an uncaught GUBID exception.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | open | text path, int64 mode | handle |
| 2 | close | handle | 0 |
| 3 | read_at | handle, offset, count | bytes |
| 4 | write_at | handle, offset, bytes | 0 |
| 5 | size | handle | int64 bytes |
| 6 | truncate | handle, byte length | 0 |
| 7 | sync | handle | 0 |
| 8 | lock | handle, mode | 0 |
| 9 | unlock | handle | 0 |

Open modes are 0 for existing read-only, 1 for existing read/write, and 2
for exclusively creating a read/write file. An open rejects non-regular
files. Offsets and lengths are nonnegative int64; an exact read that reaches
EOF early raises bounds exception 16. A zero-byte read is permitted even
past EOF. Read bytes remain valid until process cleanup, including after
the file is closed. Writes may extend files and **may partially modify them
before an error**. An unsuccessful create can leave an empty file; close
invalidates the handle even if the OS reports a close error. Truncate and sync
require suitable OS permissions. A sync
requests `fsync` on POSIX or `_commit` on Windows; it does not sync the parent
directory or establish a transactional or power-loss guarantee.
POSIX fault-injection tests cover short reads and writes, interruption retries,
partial writes followed by errors, and sync failure. These tests do not model
a power failure or prove filesystem durability.

Lock modes are 1 for shared and 2 for exclusive, whole-file and nonblocking.
A conflict or other lock failure raises I/O exception 12; calling lock twice
without unlocking or unlocking an unlocked handle also fails. Close releases
the handle's lock. POSIX uses advisory `flock`; all cooperating processes must
use compatible locking and filesystem support varies. Windows uses
`LockFileEx`. POSIX reads/writes use `pread`/`pwrite`; Windows uses seek plus
read/write. Concurrent use from native threads is unsupported. Crash recovery,
directory sync, lock upgrades, interruption guarantees, and a database pager
are not implemented. Linux execution and Windows cross-compilation are tested;
actual Windows and macOS execution remain unverified.

## Storage path primitives

Bundle 6 library ID 8 provides native path operations for future recovery
code. Each returns int64 0 on success; calls use UTF-8 text paths.

| ID | Operation | Arguments | Behavior |
| --- | --- | --- | --- |
| 1 | sync_directory | directory path | Request synchronization of a directory's entries. |
| 2 | publish_no_replace | source path, destination path | Publish a regular source file under a destination that must not exist. |
| 3 | remove_file | file path | Remove a file name; missing paths raise not-found 10. |
| 4 | directory_sync_supported | none | Return 1 when implemented for the platform, otherwise 0. |

On POSIX, publication uses an atomic no-replace hard-link operation followed
by source unlink. The source must be a regular file, not a symlink; hard links
require suitable filesystem support. If source unlink fails after the link
succeeds, the call reports error 12 but **both names may exist**; callers must
treat the outcome as uncertain. Publication does not sync file contents or
directories. Use same-directory paths for the proposed journal protocol.

POSIX directory sync opens the directory and requests `fsync`; filesystems may
reject it or provide weaker guarantees. The availability flag only indicates
that an implementation exists, not that a particular filesystem supports it.
Windows publication uses a non-replacing move, but directory sync is
deliberately unsupported: the availability flag is 0 and the sync call returns
I/O error 12. Do not claim Windows crash durability based on these primitives.
Windows paths use UTF-16 conversion. Source checks assume a trusted directory
and do not prevent path substitution races. Atomicity and durability depend
on the operating system and filesystem; neither operation implements a journal.

## Experimental GUBID page I/O

Source library ID 9 implements fixed-size page operations in GUBID. Import it
with `python -m gubid stdlib-source page.sqlite 9`, build it with
`python -m gubid library-build`, and explicitly bind its manifest in callers.
It depends on bundle 6 libraries 3 and 6.

| ID | Operation | Signature | Behavior |
| --- | --- | --- | --- |
| 1 | page_size | `() -> int64` | Return the provisional page size, 4096 bytes. |
| 2 | read_page | `(handle, index) -> bytes` | Read one complete page. |
| 3 | write_page | `(handle, index, bytes) -> int64` | Write one complete page, returning 0. |
| 4 | page_count | `(handle) -> int64` | Count pages; reject a partial final page. |

Indexes are zero-based; checked int64 multiplication computes the byte
offset, and positioned-file bounds and exact-read checks still apply. Wrong
write lengths and invalid ranges raise bounds exception 16; arithmetic
overflow raises overflow exception 7 (reported as ABI error 1), and an unaligned file raises binary-format
exception 17. Writes may extend a file, and can partially modify it on an
I/O error. Returned bytes use the existing process-lifetime allocation.
This is not a page format, cache, transactional pager, or crash-recovery
mechanism, and it makes no durability guarantee.
