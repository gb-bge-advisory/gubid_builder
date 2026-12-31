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
--standard`. The legacy API accepts positive int64 values; registry 19 also
supports a distinct positioned-file handle type via `checked_call`. All
operations validate liveness. `close` invalidates every copy, and handles
are not reused during the process. Remaining files and read buffers are
released on normal exit or an uncaught GUBID exception.

Checked calls cover operations 1-9, buffered operations 18-19 and lock-mode
operation 21. Registry 20 adds journal publication, checking and removal
operations 22-24, and registry 21 adds discovery operation 25. Buffered
operations require a file handle and a distinct
checked byte-buffer handle at their respective positions; journal operations
22-24 require two file handles, while discovery requires the database handle.
Discovery returns a distinct optional file handle: `optional_file_present`
returns int64 0 or 1, and `optional_file_get` unwraps a present value or raises
bounds exception 16 if absent. Presence is not a liveness test: after closing a
copied handle, the optional remains present and unwrap succeeds, but subsequent
file operations reject the stale handle. There is no general optional type or
integer-to-optional conversion. These values follow the same aggregate and
versioned library-boundary rules as other handles.

The checked subset does not provide implicit file ownership. File
handles can be copied or used in aggregates, with alias invalidation on close;
registry 22 permits them in versioned imported or exported signatures, including
nested aggregates. Existing integer APIs remain available, so this is not static
ownership, exclusive access or thread safety.
Typed calls do not change journal locking, path verification or platform
durability guarantees; see operations 22-25 below for each platform.

The graph helper's `file_scope` explicitly constructs checked open and
scoped close, including error and control-transfer paths. Failed open skips
body and close. It retains the original handle even if the body rebinds its
local, but cannot prevent manual close or escaped stale copies. See
[Architecture.md](Architecture.md#machine-oriented-coding-helper).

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

## Reusable byte buffers

Bundle 7 extends positioned-file library 6 with explicitly released, mutable
byte buffers. The legacy API uses integer handles; registry 16 also provides a
distinct checked byte-buffer handle type, not a final GUBID pointer type.
Registry 18 permits checked calls to the immutable-bytes copy operation.
They share an ID counter with file handles; other libraries' numeric handles
are unrelated and must not be mixed with them. Handles are never reused in a
process. Cleanup releases remaining buffers; explicit free is required to
bound memory during a long-running process. No operation is thread-safe.

| ID | Operation | Int64 parameters, except where noted | Result |
| --- | --- | --- | --- |
| 10 | allocate | length | zeroed buffer handle |
| 11 | length | buffer | byte count |
| 12 | get | buffer, index | unsigned byte |
| 13 | set | buffer, index, byte | 0 |
| 14 | fill | buffer, start, count, byte | 0 |
| 15 | copy | source, start, destination, start, count | 0 |
| 16 | resize | buffer, length | 0 |
| 17 | free | buffer | 0 |
| 18 | read into buffer | file, offset, buffer, start, count | 0 |
| 19 | write from buffer | file, offset, buffer, start, count | 0 |
| 20 | copy immutable bytes | buffer, start, bytes | 0 |
| 21 | lock mode | file | 0 unlocked, 1 shared, 2 exclusive |
| 22 | publish locked journal | database file, journal file, directory text, database name text, temporary name text, published name text | 0 after journal-file and directory sync requests |
| 23 | check locked journal names | database file, journal file, directory text, database name text, journal name text | 0 if both names match the locked handles |
| 24 | remove locked journal | database file, journal file, directory text, database name text, journal name text | 0 after unlink and directory sync request |
| 25 | discover locked journal | database file, directory text, database name text, journal name text | 0 if absent; otherwise a file handle locked like the database (shared or exclusive; recovery needs exclusive) |

Ranges are checked; empty ranges can start at the buffer's end, and copy
supports overlap. Values must be 0–255. Resize preserves the retained prefix,
zeroes new bytes and leaves the old allocation intact on allocation failure.
Free invalidates every copy of a handle. A failed or short read may partially
modify the destination buffer; a failed write may partially modify the file.
Discard or reload affected data after an error. Operations 18 and 19 do not
allocate process-lifetime byte values and do not sync. Conversion from an
immutable byte value copies; no borrowed buffer view is exposed.
Lock mode reports what this runtime recorded for that handle, not a proof
that unrelated processes cooperate or the filesystem enforces the lock.
File and buffer handles belong to one loaded instance of the positioned-file
runtime. Do not pass them across separately loaded runtime copies, even if
their bundle versions match: numeric IDs can coincide and refer to different
objects. Linked libraries sharing handles must use the same runtime instance.

Operation 22 is a publication building block for a trusted
directory. It requires distinct, writable, exclusively locked database and
journal handles and three single-component names (neither empty, `.`, `..`,
nor containing a slash, backslash or NUL). Names are resolved against one
opened directory. The database and temporary names must be non-symlink
regular files whose file identity matches their respective handles, and the
two files must be distinct. On POSIX the operation requests journal-file sync,
creates the destination as a hard link without replacement, unlinks the
temporary name, then requests directory sync. On Windows it refuses an existing
destination, requests journal-file sync, then renames with
`MoveFileEx(..., MOVEFILE_WRITE_THROUGH)`. It does not validate journal
contents or select the correct published name for the database. The caller
must prevent changes to directory entries and file contents during the
operation, and must validate the journal's association with the database
separately. These checks are not protection against path-substitution races
by an untrusted process.

An error before the link leaves this operation's names unchanged; after the
link, an error or process exit can leave both names or only the published
name. Treat the outcome as uncertain; do not write database pages based on a
failed call. Filesystem semantics can weaken sync guarantees. Windows has no
directory sync here: durability rests on NTFS write-through renames, which have
not been crash-tested. Linux tests cover concurrent no-replace publication,
injected sync/link/unlink failures and process exit at publication boundaries;
the injected-failure tests are POSIX only. This is not a transaction or
recovery protocol by itself.

Operations 23 and 24 check the same lock, file-identity, non-symlink and
same-directory conditions as operation 22. Operation 23 checks only names,
not journal contents. Operation 24 unlinks only the matching journal name
and requests directory sync. If unlink succeeds but sync or close fails, the
name may already be gone: treat the outcome as uncertain. The file handles
remain open and locked until explicitly released. On Windows, operation 24
first renames the journal write-through to `<name>.retired`, then deletes that
leftover, so a crash can only leave a junk file behind. The trusted-directory
and path-race limits above apply.

Operation 25 requires a writable, exclusively locked database handle whose
name in the supplied directory refers to that file. On POSIX it returns 0
only when the designated journal name is absent; otherwise it opens a
distinct regular file without following a final-component symlink, verifies
its identity and acquires a nonblocking exclusive lock. The caller must close
the returned positive handle, including on errors in later work. Invalid paths,
mismatched names, non-regular files and lock conflicts fail rather than being
treated as absence. The operation assumes a trusted, stable directory and
does not validate contents. POSIX platforms without `O_NOFOLLOW` fail closed.

On Windows, operation 25 behaves the same way: it checks the locked database's
file identity, rejects reparse points, and opens and locks a present journal.
It fails closed if the journal's existence cannot be determined or if the
filesystem cannot supply 128-bit file IDs (the query requires Windows 8 or
later). Windows database and
journal names are restricted to ASCII letters, digits, underscores, hyphens
and dots. A single leading dot is permitted for generated journal names;
trailing dots, multiple leading dots and reserved device basenames remain
rejected. The directory may use UTF-8. These checks assume a trusted, stable
directory. Publication and recovery pass the test suite under Wine; native
Windows results are recorded in [Progress.md](Progress.md).

## Experimental GUBID page I/O

Source library ID 9 implements fixed-size page operations in GUBID. Import it
with `python -m gubid stdlib-source page.sqlite 9`, build it with
`python -m gubid library-build`, and explicitly bind its manifest in callers.
It depends on bundle 7 libraries 3 and 6.

| ID | Operation | Signature | Behavior |
| --- | --- | --- | --- |
| 1 | page_size | `() -> int64` | Return the provisional page size, 4096 bytes. |
| 2 | read_page | `(handle, index) -> bytes` | Read one complete page. |
| 3 | write_page | `(handle, index, bytes) -> int64` | Write one complete page, returning 0. |
| 4 | page_count | `(handle) -> int64` | Count pages; reject a partial final page. |
| 5 | read_into | `(file, index, buffer) -> int64` | Read a page into an exactly 4096-byte buffer. |
| 6 | write_from | `(file, index, buffer) -> int64` | Write a page from an exactly 4096-byte buffer. |
| 7 | checksum | `(buffer) -> int64` | Adler-32 of the first 4092 bytes. |
| 8 | seal | `(buffer) -> int64` | Store the checksum in the last four bytes, little-endian. |
| 9 | verify | `(buffer) -> int64` | Reject a mismatched checksum. |
| 10 | initialize_header | `(buffer, identity, pages) -> int64` | Initialize and seal an experimental header. |
| 11 | validate_header | `(buffer) -> int64` | Validate a header and return its declared page count. |
| 12 | header_identity | `(buffer) -> int64` | Validate a header and return its identity. |
| 13 | validate_file_header | `(file, buffer) -> int64` | Read page zero, validate its header and compare file page count. |
| 14 | decode_u63 | `(buffer, offset) -> int64` | Read a nonnegative little-endian 64-bit field. |
| 15 | encode_u63 | `(buffer, offset, value) -> int64` | Write a nonnegative little-endian 64-bit field. |
| 16 | typed_read_into | `(positioned-file-handle, index, byte-buffer-handle) -> int64` | Read a page into an exactly 4096-byte buffer. |
| 17 | typed_write_from | `(positioned-file-handle, index, byte-buffer-handle) -> int64` | Write a page from an exactly 4096-byte buffer. |

Indexes are zero-based; checked int64 multiplication computes the byte
offset, and positioned-file bounds and exact-read checks still apply. Wrong
write lengths and invalid ranges raise bounds exception 16; arithmetic
overflow raises overflow exception 7 (reported as ABI error 1), and an unaligned file raises binary-format
exception 17. Writes may extend a file, and reads or writes can partially
modify their destination on an I/O error. Returned immutable bytes use the
existing process-lifetime allocation; operations 5 and 6 use reusable buffers.
Operations 16 and 17 have the same transfer behavior as 5 and 6 but use
checked handle types and the `gubid-handle-values-v1` library ABI. They do
not acquire, close or free either handle. Their callers must bind explicit
matching prototypes and share the same live standard runtime instance, as
described in [HandleLibraryABI.md](HandleLibraryABI.md). Operations 1–15
retain their scalar signatures; the library manifest now uses the handle ABI.
Operations 14 and 15 accept a buffer of any length and require eight bytes at
the specified offset. Decode rejects a set high bit as a format error; encode
rejects negative values before modifying the buffer.

The experimental header is one 4096-byte page: bytes 0–7 are ASCII
`GUBIDPG1`; bytes 8–11 are the little-endian page size; bytes 12–15 are zero;
bytes 16–23 are a positive, caller-chosen signed-int64 identity; bytes 24–31
are the positive signed-int64 page count, at most `INT64_MAX / 4096`; bytes
32–4091 are zero; and bytes 4092–4095 contain the little-endian Adler-32 of
bytes 0–4091. Validation checks all these fields. The file-checking operation
also rejects an unaligned file or a declared count different from its actual
count. It neither validates other pages nor acquires a lock: callers must
serialize competing changes and manage recovery. The supplied identity is
not guaranteed unique. Adler-32 detects some accidental corruption, not
intentional modification, and does not detect every corruption.

This format is provisional and may change. These operations are not a cache,
transactional pager, or crash-recovery mechanism; they make no durability
guarantee.
