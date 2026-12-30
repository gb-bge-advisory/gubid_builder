# Lists and maps: design

Decisions of the user: [Questions.md](Questions.md) 30 and 33. Written once, in
GUBID ([PythonFreeze.md](PythonFreeze.md)). Lists and maps are implemented.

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
| `MAP_TYPE` | 43 | references: 0 the key type, 1 the value type | A map type |
| `COLLECTION_CALL` | 44 | reference: 0 the collection type; containment: 1 an operation code, 2..n the arguments | One list or map operation |

List operation codes: 0 new, 1 push, 2 get, 3 set, 4 length, 5 remove, 6 copy,
7 release, 8 sort, 9 filter, 10 map, 11 split, 12 join. Map operation codes: 0 new, 1 set, 2 get,
3 contains, 4 length, 5 remove, 6 copy, 7 release, 8 key_at. Codes 0 to 7 of the
two tables are aligned so that one rule gives the exceptions of both; `sort`,
`filter` and `map` also raise what a function named by a value may raise. `key_at` replaces the planned `keys`: it
needs no list type for the keys and costs constant time.

## C

The runtime is written as C text into the program that has a list type. A list
value is a pointer to a store plus its generation; released stores are reused
and a stale handle raises `bounds`. Elements are stored as fixed-size byte
blocks, so one runtime serves every element type; the compiler emits one
`typedef` per list type.

A map is a hash table with linear probing over entries kept dense in two arrays
(keys, values), so `key_at` is an index. Removal shifts back the following
slots and moves the last entry into the freed place. A key is passed to the
runtime by value, as a number or as the bytes of a text.

`filter` and `map` are loops written at the place of the operation, which call
the function value like any value call. `sort` is a bottom-up merge sort over a
copy of the elements: the runtime returns the next two elements to compare, the
program calls `before` and gives back the answer, so the function needs no
adapter. The list is replaced only when the sort ends.

`split` and `join` work on lists of text and are runtime functions. The pieces
of `split` point into the text split. The texts that `join` makes are freed when
the program ends.

## Slices

1. Runtime and lists, with `graph-apply` operations, `function-show` and cases.
   **Done** (language version 28; [AuthoringGuide.md](AuthoringGuide.md)).
2. Maps. **Done** (language version 29).
3. Sorting, filtering and mapping with function values. **Done** for lists, with
   the same nodes, so the language version stays 29.
4. Releasing in a way that is easy for an AI to get right
   ([Questions.md](Questions.md) 34): `owned` releases a list or map when its
   block ends. **Done.** It is a `graph-apply` builder over the existing
   `scoped_cleanup` statement, so no new node kind and no language change.
5. Closures (see [FunctionValues.md](FunctionValues.md)): handles released
   explicitly or with `owned`. **Done.**
6. Text `split` and `join` ([Questions.md](Questions.md) 36). **Done**, with the
   same nodes, so the language version stays 29.
