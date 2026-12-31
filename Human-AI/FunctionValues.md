# Function values: design

Decision of the user: [Questions.md](Questions.md) 29, 30 and 33. The first
feature written only in GUBID ([PythonFreeze.md](PythonFreeze.md)). Language
version 27; databases without the new kinds do not change. Slices 1 and 2 and
all of slice 3 are done, including sorting, filtering and mapping lists
([Collections.md](Collections.md)). Slice 4, closures, is done too.

## Nodes

| Kind | ID | Edges by position | Meaning |
|------|----|-------------------|---------|
| `FUNCTION_TYPE` | 39 | references: 0 the result type, 1..n the parameter types | A type usable for locals, parameters, results, record fields and variant cases |
| `FUNCTION_VALUE` | 40 | references: 0 a function definition, 1 a function type | The function as a value; its signature must equal the type |
| `VALUE_CALL` | 41 | containment: 0 the callee expression, 1..n the argument values | Calls the value |

## Rules

- A value names one function. If that function reads outer variables, the value
  is a [closure](#closures).
- The exceptions a value call may raise are those of any function of the
  program that could be named (conservative).
- Types are checked at compile time. A function value cannot be compared,
  converted or stored in a buffer.
- A function named by a value is compiled even if nothing calls it directly.
- An error thrown by the called function propagates like from a direct call.
- Function values cross library boundaries in the compiler written in GUBID,
  with the signature written `{"function":[result, p1, ...]}` in manifests; the
  Python reference compiler refuses them in an exported or imported signature.

## C

Every GUBID function already returns an error code and writes its result
through a pointer, so a value call uses the same error handling as a direct
call. Each function type gets a `typedef` of the value struct described under
[Closures](#closures).

## Slices

1. Compiler: the three kinds with the generic `node` and `edge` operations;
   cases in `tests/cases` for calls, refusals and errors passed through.
2. `graph-apply` operations to declare a function type, name a function and
   call a value; `function-show` and `inspect` render them.
3. Records and variants holding function values; then lists use them for
   filtering, mapping and sorting.
4. Closures (Questions.md 35): a function whose body reads variables or
   arguments of another function. Done, see [Closures](#closures).

## Closures

There is no new node kind or language version: a closure is an ordinary
function that refers to the locals or arguments of another one.

- `function_value` copies the captured values when it is evaluated. Later
  assignments to the variable are not seen. A captured list, map or closure is
  a handle, so its contents are shared, not copied.
- Captured variables are read-only; assigning one is refused.
- What an inner function captures from further out is captured by each function
  in between.
- A capturing function can only be used as a value, not called directly. The
  entry function and exported functions cannot capture.
- A captured variable must be in scope where the value is made.
- A closure that captures something holds memory: release it with `list`
  `release`, or declare it `owned`. Calling a released one raises `bounds`;
  making one may raise `allocation`. Releasing a value that captures nothing
  does nothing. Releasing a closure does not release what it captured.

In C a function value is a struct of a code pointer and a handle to the
captured values. Each function named by a value gets a small adapter that
unpacks them and passes them as extra arguments. Cases:
[tests/cases/closures.json](../tests/cases/closures.json).
