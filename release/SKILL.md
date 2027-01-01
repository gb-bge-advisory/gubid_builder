---
name: gubid
description: Write, read, change, check and build programs and libraries in GUBID, a language stored as a database of nodes and edited with JSON batches, using the `gubid` executable next to this file.
---

# Writing GUBID

A GUBID program is a database directory, never a source file. Change it only
with `gubid` (`text-apply`, `graph-apply` batches or `edit`), and give every node
an intention: why it exists, not what it does.

1. Read [AUTHORING.md](AUTHORING.md) before writing anything. Write and change
   functions in the compact text form of "Write and change code as text": it is
   much shorter than JSON batches.
2. Find standard operations in [LibraryReference.md](LibraryReference.md), and
   C calls in [CBindings.md](CBindings.md).
3. Copy shapes from [hello.json](hello.json) and the test cases in
   [examples](examples), which `gubid test FILE` runs; a case can give the
   program input, arguments, files and libraries, check the files the program
   wrote and run it again to check what it kept.
4. For text handling (including money with two decimals), JSON, an interactive command
   line, internet downloads, CSV tables, dates and time zones, typed data frames
   for data analysis (as with pandas), binary serialization, numeric arrays,
   full-screen programs, windows or drawing, build the libraries in
   [libraries](libraries) (`.gub` files, applied with `gubid text-apply`) and
   import them, as AUTHORING.md explains.

Work in small steps: `gubid text-apply DIRECTORY change.gub --preview` (or
`gubid graph-apply DIRECTORY batch.json --preview --brief`) checks without
saving, and an error names the failing line or operation. After saving, read the
result with `gubid function-show DIRECTORY`, then build it with `gubid build` and
run it. Never edit the database files or the generated C.

The executable is `gubid` (`gubid.exe` on Windows) in this folder. Building needs
a C compiler and `ar`; see [README.md](README.md).
