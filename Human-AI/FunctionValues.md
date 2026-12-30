# Function values: design

Decision of the user: [Questions.md](Questions.md) 29, 30 and 33. The first
feature written only in GUBID ([PythonFreeze.md](PythonFreeze.md)). Language
version 27; databases without the new kinds do not change. Slices 1 and 2 and
all of slice 3 are done, including sorting, filtering and mapping lists
([Collections.md](Collections.md)). Closures come next.

## Nodes

| Kind | ID | Edges by position | Meaning |
|------|----|-------------------|---------|
| `FUNCTION_TYPE` | 39 | references: 0 the result type, 1..n the parameter types | A type usable for locals, parameters, results, record fields and variant cases |
| `FUNCTION_VALUE` | 40 | references: 0 a function definition, 1 a function type | The function as a value; its signature must equal the type |
| `VALUE_CALL` | 41 | containment: 0 the callee expression, 1..n the argument values | Calls the value |

## Rules

- A value names one function. Closures, which capture variables, are decided
  but not built yet (slice 4). Until then extra data is passed as an argument.
- The exceptions a value call may raise are those of any function of the
  program that could be named (conservative).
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
4. Closures: a function value that carries captured values, built on the same
   C function pointer plus a data pointer. To be designed.
