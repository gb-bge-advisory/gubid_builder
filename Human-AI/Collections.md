# Lists and maps: design

Decisions of the user: [Questions.md](Questions.md) 30 and 33. Written once, in
GUBID ([PythonFreeze.md](PythonFreeze.md)). Lists are implemented; maps are
not yet.

## Semantics

- `list of T` and `map of K to V` are types, checked at compile time. `T` and
  `V` are integers, floats, booleans, text, bytes, records, variants, function
  values, lists and maps, never file or buffer handles. `K` is integer or text.
- A value is a handle: assignment shares the content, `release` frees it, and
  use after release raises an error.
- `copy` makes a new outer collection; inner collections stay shared.
- The order of map keys is unspecified.
- An index outside a list, or a missing map key, raises `bounds`.

## Nodes

Kinds, so that each new operation costs no new kind:

| Kind | ID | Edges by position | Meaning |
|------|----|-------------------|---------|
| `LIST_TYPE` | 42 | references: 0 the element type | A list type |
| `MAP_TYPE` | 43 | references: 0 the key type, 1 the value type | A map type (not implemented) |
| `COLLECTION_CALL` | 44 | reference: 0 the collection type; containment: 1 an operation code, 2..n the arguments | One list or map operation |

List operation codes: 0 new, 1 push, 2 get, 3 set, 4 length, 5 remove, 6 copy,
7 release. Map operations (planned): new, set, get, contains, remove, length,
keys (a list), copy, release.

## C

The runtime is written as C text into the program that has a list type. A list
value is a pointer to a store plus its generation; released stores are reused
and a stale handle raises `bounds`. Elements are stored as fixed-size byte
blocks, so one runtime serves every element type; the compiler emits one
`typedef` per list type.

## Slices

1. Runtime and lists, with `graph-apply` operations, `function-show` and cases.
   **Done** (language version 28; [AuthoringGuide.md](AuthoringGuide.md)).
2. Maps.
3. Sorting, filtering and mapping with function values.
4. Closures (see [FunctionValues.md](FunctionValues.md)): handles released
   explicitly ([Questions.md](Questions.md) 34). Design first a way of releasing
   lists, maps and closures that is easy for an AI to get right, for example a
   release tied to the end of a block.
