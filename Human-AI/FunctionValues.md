# Function values: design

Decision of the user: [Questions.md](Questions.md) 29 and 30. The first
feature written only in GUBID ([PythonFreeze.md](PythonFreeze.md)). Language
version 27; databases without the new kinds do not change.

## Nodes

| Kind | ID | Edges | Meaning |
|------|----|-------|---------|
| `FUNCTION_TYPE` | 39 | references: each parameter type in order; containment: the result type reference | A type usable for locals, parameters, results, record fields and variant cases |
| `FUNCTION_VALUE` | 40 | reference: a function definition; reference: a function type | The function as a value; its signature must equal the type |
| `VALUE_CALL` | 41 | reference: an expression of function type; containment: argument values | Calls the value |

Exact edge positions are fixed with the first implementation slice.

## Rules

- No captured variables: a value names one function. Extra data is passed as an
  argument (open question, `autopilot_piloting/questions/`).
- Types are checked at compile time. A function value cannot be compared,
  converted or stored in a buffer.
- A function named by a value is compiled even if nothing calls it directly.
- An error thrown by the called function propagates like from a direct call.
- Function values do not cross library boundaries in the first version; the
  compiler refuses them in an exported or imported signature.

## C

Every GUBID function already returns an error code and writes its result
through a pointer, so a function value is a plain C function pointer of a
`typedef` per function type, and a call uses the same error handling as a
direct call.

## Slices

1. Compiler: the three kinds with the generic `node` and `edge` operations;
   cases in `tests/cases` for calls, refusals and errors passed through.
2. `graph-apply` operations to declare a function type, name a function and
   call a value; `function-show` and `inspect` render them.
3. Records and variants holding function values; then lists use them for
   filtering, mapping and sorting.
