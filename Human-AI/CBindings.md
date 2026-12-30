# C bindings

A GUBID library can call C functions. The call is stored in the database with
its intentions; programs use the library like any other, and never see C
([Questions.md](Questions.md) 29 and 37). Language version 30.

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
its exports. A complete math library, a SQLite library and programs using them
are in [tests/test_c_bindings.py](../tests/test_c_bindings.py).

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

A handle is an `int64` that carries the C type. Using a released handle, or a
handle of another type, raises `bounds`. A library that wraps something that
must be released exports a function for it that uses `close:TYPE`.

## Limits

- `c_call` and linking the libraries are in the native `gubid` only; the Python
  tools, frozen at language version 26, do not have them. The native
  `graph-apply` cannot import a library yet, so a program imports with
  `python3 -m gubid graph-apply` and is built with `gubid build`.
- No structs, callbacks, variadic functions or raw pointers, and no pointer
  result through an argument other than `out_handle`.
- The C function must not keep a `text` or `data_length` pointer after it
  returns (with SQLite, pass `const:SQLITE_TRANSIENT`).
- When a `status` call with an `out_handle` fails, an object it may still have
  allocated is not released (`sqlite3_open` does this).
- The C compiler must find the header and libraries; the manifest lists the
  libraries (`link`) and `build` links them.
