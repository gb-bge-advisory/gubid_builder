# Error handling options and proposed raw nodes

The user chose typed exceptions, type hierarchies, and replacement of a pending
exception by a new exception from `finally`. Names below are documentation
labels, not program identifiers. The initial executable subset implements
type-only exceptions, ordered catches and `finally` expressions as described
below; it does not yet implement payloads or bound exception variables.

## Implemented expression grammar

`R` denotes a reference edge, `C` a containment edge; positions determine
order. All result expressions in a try and its handlers must have the same
type. Supported types are int64, text and bytes.

| Node | Ordered edges |
| --- | --- |
| `EXCEPTION_TYPE` | Optional R parent type; an omitted parent means root exception 6. Built-in types have the parents recorded in the registry. Cycles are rejected. |
| `THROW` | R exception type, R expression result type. |
| `REQUIRE` | C int64 condition, R exception type (registry version 23). Int64 expression with value 0, or a block statement; throws the type when the condition is 0. |
| `TRY_CATCH_FINALLY` | C protected expression, C `CATCH_LIST`, C finally expression. |
| `CATCH_LIST` | One or more C catch clauses. |
| `CATCH` | R exception type, C handler expression. |

The first matching catch handles that type and its descendants. If no catch
matches, the error propagates through user calls. Finally runs after success,
handling, or an uncaught error; its result is discarded. If it throws, its
exception replaces the prior one. An uncaught exception terminates the
executable; overflow retains its existing diagnostic. I/O errors are catchable
through this mechanism. Text read allocations are released at program exit.
Built-in exception identities propagate through user-library ABI boundaries
and may be caught by callers. User-defined exception identities cannot cross
these boundaries yet: library code using them is rejected. Expression-form
finally completes before its enclosing statement transfers control. Registry
version 6 adds scoped statement cleanup during errors and transfers; see
`IntegerSubset.md`. Cleanup errors replace pending errors or transfers.
Transfers originating in a cleanup block are not supported.
Registry version 13 adds statement-form `try_statement` with protected,
ordered handler and finally blocks. Handler errors bypass later catches;
finally runs on errors and outgoing control transfers and may replace them
with its own error. It cannot initiate a control transfer. See
`IntegerSubset.md` for the precise graph and scope rules.

Across the C interface of a library, every function returns 0 on success and
sets `*result`; otherwise it returns 1 for int64 overflow or the node ID of the
exception type: 7 overflow, 8 io, 9 invalid UTF-8, 10 not found, 11 already
exists, 12 other io, 13 allocation, 14 invalid path, 16 bounds, 17 binary
format, 18 numeric range, 49 division by zero. A `catch` of overflow matches
both 1 and 7. The generated header of a library repeats this list.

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

Payload ownership and interaction with future control-flow constructs remain open.

**Answer / preferred option:**
I prefer option B

**Answers on proposed nodes and cleanup behavior:**
Agreed ith proposal