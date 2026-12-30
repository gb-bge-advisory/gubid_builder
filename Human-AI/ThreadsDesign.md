# Threads: proposed design

Status: proposal, nothing implemented. Accepted direction: separate memory per
thread and message passing (step 8 of the language evolution).

## Operations (new native library 86, `tasks`)

| Operation | Meaning |
|---|---|
| `start(f, input) -> task` | run `f`, a `function(text) -> text`, on a new thread |
| `wait(task) -> text` | wait for the result; raise here what `f` raised; free the task |

The only messages are the input and the result, both immutable texts. A closure
given to `start` may only have read `int64`, `float64`, `text` and records made
of them; lists, maps, buffers and files are refused when the program is built.
Channels between running tasks can be added later without changing these two.

## What has to change

- The self-hosted compiler only (the Python compiler is frozen): accept a
  function value as an argument of a native operation, and check the capture rule.
- Runtime: the native libraries keep their allocations and handles in global
  variables (`bytes.c`, `text-file.c`, `binary-file.c`, `process.c`,
  `numeric-buffer.c`, `positioned-file.c`); they become thread-local. The code the
  compiler emits for lists, maps and closures must be checked for shared state.
  Errors already travel through return values, not global variables.
- Threads are `pthread` on Linux and macOS and Win32 threads on Windows.
- Tests: results, errors and many tasks at once, also with ThreadSanitizer.

## First use

The data shell could download several datasets at once.
