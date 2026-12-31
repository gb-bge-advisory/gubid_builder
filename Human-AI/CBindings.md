# C bindings

A GUBID library can call C functions. The call is stored in the database with
its intentions; programs use the library like any other, and never see C.
Language version 30.

## `c_call`

A `graph-apply` operation that makes an expression:

```text
{"op":"c_call","as":"opened","type":1,"intention":"Open the database.","args":[
  {"text":"sqlite3.h"},
  {"text":"sqlite3"},
  {"text":"sqlite3_open"},
  {"text":"status"},
  {"text":"text"}, {"arg":"path"},
  {"text":"out_handle:sqlite3"}]}
```

`type` is the GUBID type of the result. `args` are: the header, the libraries to
link separated by spaces (may be empty), the C function, the result mode, then
one entry for each argument of the C function, in order. A mode that takes a
value is followed by the GUBID expression giving it. Use the node as a value
(here the `value` of a `return`); `block` and `position` make it a statement.

`c_call` is refused outside a library: a program imports the library and calls
its exports.

## Names that differ between systems

- Header: alternatives separated by `|`, for example `tcl8.6/tcl.h|tcl.h`. The
  first one the C compiler finds is included; the last one is used otherwise.
- Libraries: a name may start with `linux:`, `windows:` or `macos:`, for example
  `linux:tcl8.6 windows:tcl86 macos:tcl9.0`. `library-build` keeps the names of
  the system the C compiler builds for (cross-compilation included) and the
  names without a prefix; the manifest lists them without prefixes.

Headers or libraries outside the compiler's default folders are found through
the C compiler's variables `CPATH` and `LIBRARY_PATH`.

## Argument modes

| Mode | GUBID value | C argument |
|---|---|---|
| `value` | `int64` or `float64` | the number |
| `value:TYPE` | `int64` | cast to `TYPE`; a value that does not fit raises `numeric_range` |
| `text` | `text` | NUL-terminated copy, freed after the call; text containing NUL raises `binary_format` |
| `data_length` | `text` or `bytes` | two arguments: the pointer and the length as `int` (longer raises `bounds`) |
| `handle:TYPE` | handle | `TYPE *` of a live handle |
| `close:TYPE` | handle | the same, and the handle is released after the call |
| `out_handle:TYPE` | none | `TYPE **` receiving a new handle, which is the result |
| `const:X` | none | the C constant `X`, for example `const:0`, `const:-1` or `const:SQLITE_TRANSIENT` |
| `result_length` | `int64` | not passed to C: the length of a `bytes` result |

## Result modes

| Mode | Result type | Meaning |
|---|---|---|
| `value` | `int64` or `float64` | what the function returns |
| `status` | `int64` | a return other than 0 raises `other_io` (12); the result is 0, or the `out_handle` |
| `handle:TYPE` | `int64` (handle) | the returned pointer; NULL raises `other_io` |
| `text` | `text` | a copy of the returned string (NULL gives empty text), checked to be UTF-8 |
| `bytes` | `bytes` | a copy of `result_length` bytes |
| `void` | `int64` | 0, or the `out_handle` |

`TYPE` is a C type name, or `struct NAME` for a structure without a `typedef`
(`handle:struct curl_slist`).

A handle is an `int64` that carries the C type. Using a released handle, or a
handle of another type, raises `bounds`. A library that wraps something that
must be released exports a function for it that uses `close:TYPE`.

A `value` result that is infinite or not a number raises `numeric_range`.

## Limits

- `graph-apply` imports these libraries with `library_function` (scalar
  signatures only).
- No structs, callbacks, variadic functions or raw pointers, and no pointer
  result through an argument other than `out_handle`.
- The C function must not keep a `text` or `data_length` pointer after it
  returns (with SQLite, pass `const:SQLITE_TRANSIENT`).
- When a `status` call with an `out_handle` fails, an object it may still have
  allocated is not released (`sqlite3_open` does this).
- The C compiler must find the header and libraries; the manifest lists the
  libraries (`link`) and `build` links them.
