# Error handling options and proposed raw nodes

The user chose typed exceptions and agreed to the proposed node concepts below.
Catch and unwinding semantics are not implemented; detailed cleanup and node
shapes remain to be specified. Names below are documentation labels, not program
identifiers. The initial compiler only reports unhandled integer overflow.

## A. Errors as explicit returned values

A function's result is a success or a typed error value, explicitly examined
by its caller.

- **Pros:** Control flow and possible failures are visible to agents and
  optimizers; no implicit stack unwinding.
- **Cons:** Every caller must propagate or handle errors; multiple-return and
  union representation must be decided first.

## B. Typed exceptions and unwinding

A function may throw a typed error, and `TryCatchFinally` handles matching
types. Return, break, continue and throws interact with finally blocks.

- **Pros:** Concise propagation and close to the existing `TryCatchFinaly`
  concept.
- **Cons:** More complex implicit control flow, runtime support and precise
  cleanup rules; unchecked propagation can be harder to analyze.

## C. Hybrid

Use explicit typed results for expected failures such as file I/O and typed
exceptions for exceptional failures.

- **Pros:** Makes routine failures visible while retaining unwinding.
- **Cons:** Two mechanisms and a potentially ambiguous boundary.

## Candidate raw node kinds

- **Error type definition:** identity and optional typed payload description.
- **Error value construction:** error type plus payload values.
- **Throw:** value to raise, if exceptions are adopted.
- **Catch clause:** accepted error type, optional bound error value and block.
- **Try/catch/finally:** try block, ordered catch clauses and optional finally
  block; this is one possible representation of the requested built-in, not
  an approved replacement for its draft three-argument shape.

Explicit-result alternatives may need no throw/catch nodes. Built-ins versus
special raw-node kinds, subtype matching, payload ownership, fallible
arithmetic, cleanup on return/break/continue and errors inside finally are
open. Define these before implementing execution.

**Answer / preferred option:**
I prefer option B

**Answers on proposed nodes and cleanup behavior:**
Agreed ith proposal