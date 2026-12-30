# Threads

Separate memory per thread and message passing (step 8 of the language
evolution; [Questions.md](Questions.md) 38). Usage is in
[AuthoringGuide.md](AuthoringGuide.md#run-work-on-other-threads).

## Design

- Tasks and channels are built-in operations of the `task` builder (`start`,
  `wait`, `channel`, `send`, `receive`, `close`, `pending`), stored as collection
  call nodes like the list operations. They need no new node kind.
- The only messages are texts, copied when they cross threads. A task gets copies
  of the numbers, texts, bytes and records its function reads; anything that could
  be shared is refused when the program is built.
- The runtime is C written in [gubid/data/runtime](../gubid/data/runtime):
  `channels.c`, emitted when a program uses any task operation, and `tasks.c`,
  emitted when it uses `start`. The compiler stores both as text constants. They
  use `pthread` on Linux and macOS and Win32 threads on Windows.
- The global variables of the list runtime and of the native libraries are
  thread-local. Errors already travel through return values.
- The end of a program closes every channel and waits for the remaining tasks,
  so libraries are cleaned up after the last thread.

## Testing

[tests/cases/tasks.json](../tests/cases/tasks.json) covers results, captures,
channels, errors and refusals. The generated programs were also run with
ThreadSanitizer and AddressSanitizer.

## Possible later work

- A text queue has no limit; bounded channels and waiting on several channels
  would need new operations.
- Release at the end of a task what its library calls allocated.
- The data shell could download several datasets at once.
