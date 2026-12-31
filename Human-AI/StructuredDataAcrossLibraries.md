# Structured data across libraries: design

Status: **steps 1 and 2 done** in the compiler written in GUBID (records, then
lists and maps in signatures), and function values too (below). The user chose A
in `autopilot_piloting/history/`. Step 3 (variants) waits for a library that
needs one. The table below describes the state before this work.

Function values were first not proposed, because they carry captured variables
of the module that made them. Callbacks needed them: a value is a code pointer
and a handle, so it crosses like a list, and a published signature writes it as
`{"function":[result, parameter, ...]}`.

A library that keeps a stock list cannot hand it to its caller. The program
passes it as text and the library parses it again, which costs code, speed and
a second set of errors.

## What crossed a boundary before this work

| Type | Python reference | Compiler written in GUBID (`gubid`) |
|------|------------------|-------------------------------------|
| int64, float64, text, bytes | yes | yes |
| records (also nested) | yes | yes (step 1) |
| file and buffer handles | yes, with their own ABI | compiles them |
| lists, maps | refused | refused |
| variants, function values | refused | refused |

## Why lists and maps are cheap to add

A list value in the generated C is a small structure (a pointer to the store and
a generation number), not an index into a table of one module. The store holds
its element size and is allocated with `calloc` and `realloc`. A library and its
caller generate the same runtime code, so the structure can cross by value:
nothing is converted or copied, and use after release is still detected.

## Proposal

1. **Records in `gubid graph-apply`** (closes a gap, no new language). The
   native `library_function` creates the local record types, field names and
   intentions from the manifest, as the Python command does.
2. **Lists and maps in signatures**, including lists of records, of lists and
   maps of records.
   - The manifest describes each signature type recursively (`list` of element,
     `map` of key and value, record of fields). `library_function` creates the
     local types; two imports with the same description share one type.
   - Sharing is what it is inside one program: the callee receives the same
     list, and its changes are seen by the caller. Nothing is copied.
   - Whoever creates a list says in the parameter or result intention who
     releases it. The default convention in the guide: a returned list belongs
     to the caller; an argument stays the caller's.
   - A new ABI name in the manifest, so an older compiler refuses the library
     with a message instead of building a wrong program.
   - The C header declares the two structures, so a C host can hold and pass a
     list but cannot read it. Reading it from C would need exported functions
     and is not proposed.
3. **Variants** later, only when a library needs one.

## Risks and how they are checked

- A list released by another module than the one that allocated it needs both
  to use the same C runtime heap. Static linking does; shared libraries on
  Windows are built with the runtime option that the checks must verify. The
  Windows job runs a test that releases across a shared boundary both ways. If
  it fails, `release` calls a function of the creating module, stored in the
  store structure.
- Text inside a list follows the lifetime rules that text results already follow
  across a boundary; a test stores a library's text in the caller's list and
  reads it after further calls.
- Threads: a list is still used by one thread at a time, as inside a program.

## Effort

Step 1 is one session step. Step 2 is two: signatures and import, then headers,
shared linking and Windows. Each ends with a test that runs a program using a
library built in GUBID, and a fresh-agent trial of the inventory task that
exposed the problem.
