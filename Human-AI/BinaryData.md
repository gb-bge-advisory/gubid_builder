# Binary data and file libraries

Bundle 3 introduced provisional `bytes` built-in type ID 15 and standard libraries
3 (`bytes`) and 4 (`binary-file`); bundle 4 adds published intention summaries.
`gubid stdlib-list` lists every external
ID, signature and possible exception; bind an external ID to a local node
with `gubid library-bind DB LOCAL_ID LIBRARY_ID EXTERNAL_ID --standard`.
Calls reference the local node. Older bundle 1, 2 and 3 bindings remain pinned.

For a complete example that decodes the first four bytes as big-endian u32:

```sh
python3 -m gubid example-binary binary.sqlite --hex 12345678
python3 -m gubid build binary.sqlite --name binary-001
./build/test-versions/binary-001
```

It prints `305419896`. On Windows run
`build\test-versions\binary-001.exe`.

Bytes are immutable length-delimited sequences, including NUL and non-UTF-8
data. Registry 8 byte literals are stored as SQLite blobs and compiled into
static byte sequences; JSON interchange and `graph-apply` use hexadecimal.
Experimental POSIX native migration supports byte literals with explicit
`--table-count 10`; the default nine-table layout rejects them. SQLite remains
authoritative. Bytes can also be constructed from hex or UTF-8 text, sliced, concatenated,
compared, indexed, copied with a changed byte, and filled by repetition.
Conversion to text validates UTF-8. Integer codecs cover unsigned 8/16/32-bit
and signed 32/64-bit values with explicit endianness; inputs and reads are
checked. Unsigned variable-length integers use canonical unsigned LEB128
within `0..INT64_MAX`; signed integers use ZigZag followed by unsigned LEB128,
covering all int64 values. The length function validates the encoding and
returns the bytes consumed. Truncated encodings raise bounds exception 16,
noncanonical or overflowed 64-bit encodings raise binary-format exception 17,
and values outside a function's numeric range raise exception 18.

Binary-file library operations:

| ID | Signature | Behavior |
| --- | --- | --- |
| 1 | `read(text) -> bytes` | Read all bytes, preserving arbitrary binary data. |
| 2 | `create(text, bytes) -> int64` | Exclusively create; never overwrite. |
| 3 | `replace(text, bytes) -> int64` | Write a same-directory temporary file and rename over the destination. |
| 4 | `read_at(text, int64 offset, int64 count) -> bytes` | Read exactly count bytes; negative or out-of-file ranges raise bounds exception 16. A zero-length read at EOF succeeds, beyond EOF fails. |
| 5 | `size(text) -> int64` | Report file size in bytes. |

Writes return 0 on success. A failed create may leave a partial new file;
failed replacement attempts to remove its temporary file and does not
intentionally modify the destination before rename. Rename atomicity depends
on the filesystem; neither operation promises sync or crash durability. Range
reads are not snapshots in the presence of concurrent modification. Paths use
the same conventions and limitations as [FileIO.md](FileIO.md). Windows
cross-compilation is tested; actual Windows and macOS execution is not yet
verified.

Byte-returning native calls currently retain allocations until executable exit;
slices and UTF-8 views borrow existing data. This is a provisional,
single-process lifetime strategy, not the intended mutable numeric-buffer
memory model. Streaming and automatic byte ownership remain unimplemented;
positioned file handles and other experimental storage primitives are
documented in [FileIO.md](FileIO.md).

## Experimental UTF-8 buffer library

Source library 28 provides checked UTF-8 operations on mutable byte-buffer
handles. Import with `gubid stdlib-source DB 28` and build it explicitly.
It validates Unicode scalar values, rejects overlong forms, surrogates,
truncation and values above U+10FFFF, and accepts embedded NUL. It does not
normalize text, segment graphemes or reject Unicode noncharacters.

| ID | Operation | Parameters | Result |
| --- | --- | --- | --- |
| 1 | validate | buffer, offset, length | scalar count |
| 2 | decode first | buffer, offset, length | scalar * 8 + encoded width |
| 3 | decode first scalar | buffer, offset, length | Unicode scalar |
| 4 | first width | buffer, offset, length | byte count from 1 to 4 |
| 5 | encode scalar | scalar, buffer, offset | bytes written |

Validation accepts an empty range; decoding requires a nonempty sequence and
validates only the first scalar. Encoding checks the scalar and complete
destination range before writing. Bounds, malformed UTF-8 and invalid scalar
inputs raise the corresponding checked exceptions. Buffers remain caller-owned.

## Experimental scalar text library

Source library 59 is GUBID-authored and can be imported with
`gubid stdlib-source DB 59`, built as a static or shared library, and bound
through its manifest. It uses standard bytes library 3 and validates UTF-8,
including embedded NUL, at its typed ABI boundary.

| ID | Signature | Behavior |
| --- | --- | --- |
| 1 | `scalar_count(text) -> int64` | Count Unicode scalar values. |
| 2 | `byte_count(text) -> int64` | Count UTF-8 bytes. |
| 3 | `scalar_at(text, int64 index) -> int64` | Return the Unicode scalar at a zero-based index. |
| 4 | `slice(text, int64 start, int64 count) -> text` | Return a scalar range; an empty range at the end is allowed. |
| 5 | `concat(text, text) -> text` | Concatenate texts. |
| 6 | `equal(text, text) -> int64` | Return 1 if identical, otherwise 0. |
| 7 | `compare(text, text) -> int64` | Return -1, 0 or 1 in Unicode scalar order. |
| 8 | `starts_with(text, text) -> int64` | Return 1 when the first text starts with the second, otherwise 0. |
| 9 | `ends_with(text, text) -> int64` | Return 1 when the first text ends with the second, otherwise 0. |
| 10 | `contains(text, text) -> int64` | Return 1 when the first text contains the second, otherwise 0. |
| 11 | `find(text, text) -> int64` | Return the first matching scalar index, or -1. |
| 12 | `find_from(text, text, int64 start) -> int64` | Find from a scalar index, including the end, or return -1. |

Negative or out-of-range indices and ranges raise bounds exception 16.
Malformed UTF-8 raises exception 9; negative index/range checks can raise
bounds first. Slice results borrow the input's storage; concatenations use
bytes-library allocation and remain valid until its runtime cleanup. Callers
must preserve borrowed storage. Counts and ranges are Unicode scalars, not
grapheme clusters. An empty search text matches at the requested start, and
empty prefixes and suffixes match. There is no normalization or locale
collation. Indexing and slicing repeatedly scan UTF-8; search uses a naive
candidate scan with worst-case quadratic behavior. Neither is
performance-qualified; native Windows and macOS execution still require
validation.
