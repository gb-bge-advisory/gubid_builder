# Provisional executable integer subset

This is the currently implemented subset, not the complete GUBID language.
The user approved a signed 64-bit first program, overflow errors, return-ghost
semantics, provisional IDs, and direct C generation. Registry versions 1 to 22
and their IDs are **provisional**. The schema records the registry version in metadata;
the compiler rejects unknown or mismatched versions. Schema 1/2 migrations are
marked unknown until reviewed; schema 3 retains its language version.
`gubid/data/node-kinds.json` is
the source of node-kind and built-in IDs used by the prototype.

Compiler-subset diagnostics include relevant node IDs and, for checked type
mismatches, the expression and expected and actual type IDs. Scope errors
identify the referenced variable or argument definition. These messages
describe the first encountered error; they are not complete semantic analysis.

## Database representation

- Database schema 3 adds `integer_constants(node_id, value)` for signed 64-bit
  values. A value's node has kind `INTEGER_CONSTANT` and no outgoing edges.
- Schema 6 adds `text_constants(node_id, value)`. Text values are UTF-8;
  built-in text type node 5 and text constants require registry version 3.
- Registry version 4 adds immutable byte values (built-in type node 15).
- Schema 7 and registry version 8 add `bytes_constants(node_id, value)` for
  arbitrary byte literals, including empty values and embedded NUL. JSON
  interchange and `graph-apply` encode their values as hexadecimal strings.
  The nine-table native catalog cannot store these literals; experimental POSIX
  migration can use the explicit ten-table layout.
- Registry version 5 adds local variables, assignment, comparisons and
  statement-form if/while calls, with scoped break and continue ghosts.
- Registry version 6 adds the `scoped_cleanup` statement and its two argument IDs.
- Registry version 7 adds checked subtraction, multiplication, division,
  remainder, negation, absolute value and a division-by-zero exception.
- Registry version 9 adds statement-form `for` calls and their argument IDs.
- Registry version 10 adds short-circuit int64 Boolean operations.
- Registry version 11 adds eager bitwise int64 operations.
- Registry version 12 adds checked-count int64 shifts and rotations.
- Registry version 13 adds statement-form typed try/catch/finally.
- Registry version 14 adds fixed heterogeneous aggregate values and indexed
  get/copy-set for scalar fields, including explicitly bound aggregate library
  signatures; see [Aggregates.md](Aggregates.md).
- Registry version 15 supports nested by-value aggregates, rejecting cycles
  and limiting nesting to 100 levels and 100,000 expanded field slots.
- Registry version 16 adds typed checked numeric and byte buffer handles and
  calls; see [MemoryArchitecture.md](MemoryArchitecture.md).
- Registry version 17 permits those handles in aggregate fields, while keeping
  handle-bearing library signatures unsupported.
- Registry version 18 adds checked immutable-bytes-to-buffer copies.
- Registry version 19 adds checked positioned-file handles and buffered I/O.
- Registry version 20 adds checked journal publication, name checking and
  removal calls.
- Registry version 21 adds optional file handles and checked journal discovery.
- Registry version 22 permits handle-bearing library signatures under an
  explicit versioned ABI; see [HandleLibraryABI.md](HandleLibraryABI.md).
- Registry version 23 adds the `REQUIRE` node; see
  [ErrorHandling.md](ErrorHandling.md).
- Registry version 24 adds the `float64` type, constants and operations; see
  [Float64.md](Float64.md).
- Node IDs 1-999999 are provisionally reserved. Built-in node 1 is the int64
  type, 2 is int64 Add, and 3 and 4 are the left and right Add argument
  definitions. All four must be present in a database that calls Add. The
  int64 and Add nodes have no outgoing edges; each argument definition has a
  reference edge to the int64 type. User-created nodes start at 1000000.
- Kind IDs and built-in node IDs are separate namespaces. Names in the registry
  are documentation/tooling labels, not program entity names.
- Edges are sorted by position. Positions may have gaps; the compiler rejects
  ties on every node it inspects. `C` below means containment and `R` reference.
- All inspected nodes must be active. This restriction avoids inventing
  semantics for inactive nodes; it is not the final activation rule.

## Supported grammar

Each list below is in increasing edge-position order:

| Node | Required outgoing edges |
| --- | --- |
| Function definition | C prototype, C execution block, C return ghost |
| Function prototype | C return definitions list with one int64/text/bytes definition, C int64/text/bytes argument definitions list |
| Return ghost | C prototype |
| Return ghost prototype | C empty return definitions list, C argument definitions list with one definition matching the function result |
| Return/argument definition | R int64, text or bytes type |
| Function execution block | C ordered statements ending with a call to this function's return ghost |
| Function call | R function, C argument list |
| Argument list | C arguments in signature order |
| Argument | R corresponding argument definition, C value expression |
| Argument value | R argument definition of the current function (registry version 3) |
| Value expression | int64/text/bytes constant, argument value, variable value, call, throw, require, or try/catch/finally expression |

Add has two int64 arguments identified by built-in definitions 3 and 4. A
return ghost call takes one argument referencing its own definition.
The entry result is the value of that expression. Calls are expressions;
return exits the function rather than yielding. User-defined functions can take
int64/text/bytes arguments and return one int64/text/bytes; their argument values refer only to their
own definitions. The entry takes no arguments and returns int64. User library
exports and imports support int64, text and bytes signatures; see `Libraries.md`.
Direct and mutual calls to local functions may be recursive, including inside
libraries. Arguments, results, errors and scoped cleanup follow the ordinary
call rules on each invocation. Runtime recursion uses the native C stack;
there is no depth check, guaranteed tail-call optimization, or catchable
stack-exhaustion error. Unbounded recursion can terminate or crash the process.
Expression nesting and compile-time traversal of distinct active functions are
each limited to 100 levels; these are not runtime recursion limits.
Multiple returns/yields and other types are not implemented.

## Checked arithmetic (version 7)

`subtract_int64`, `multiply_int64`, `divide_int64`, and `remainder_int64`
take two int64 arguments; `negate_int64` and `absolute_int64` take one.
Each argument has its own built-in definition ID in the registry and is
evaluated in order. All return int64. Unrepresentable results raise the same
catchable overflow exception as addition. Division truncates toward zero;
remainder has the dividend's sign and satisfies `a = (a / b) * b + a % b`
mathematically. `INT64_MIN / -1` overflows, while `INT64_MIN % -1` is zero.
Both division and remainder by zero raise `division_by_zero_exception`
(ID 49), a direct child of the root exception. These are provisional semantics.

## Bitwise operations (version 11)

`bit_and_int64`, `bit_or_int64` and `bit_xor_int64` take two int64
arguments; `bit_not_int64` takes one. Arguments are evaluated in order,
including the right argument even if the left determines the result. Interpret
each value as its 64-bit two's-complement bit pattern, apply the named
operation, and interpret the resulting pattern as a signed int64. These
operations do not raise overflow. They are distinct from the normalized,
short-circuit Boolean operations.

## Bit shifts and rotations (version 12)

`bit_shift_left_int64`, `bit_shift_right_int64`,
`bit_shift_right_arithmetic_int64`, `bit_rotate_left_int64` and
`bit_rotate_right_int64` take an int64 value and an int64 count, evaluated in
order. Counts outside 0 through 63 raise `numeric_range_exception` (ID 18).
Treat the value as a 64-bit two's-complement pattern: left and logical-right
shifts fill with zero bits; arithmetic-right shift fills with the sign bit;
rotations wrap bits around. A count of zero preserves the input. The output
pattern is interpreted as signed int64. These are bit-pattern operations,
not checked multiplication or division; bits shifted out do not raise overflow.

## Experimental int64 bit utilities

Source library 63 requires registry 12 and is imported with
`gubid stdlib-source DB 63`; build it explicitly and bind through its manifest.
All inputs and results are int64; values are treated as 64-bit patterns.

| ID | Operation |
| --- | --- |
| 1 | Count set bits. |
| 2, 3 | Count leading or trailing zero bits; zero returns 64. |
| 4 | Reverse all 64 bits. |
| 5 | Extract `(value, start, length)` as a low-aligned pattern. |
| 6 | Replace `(destination, source, start, length)` with the source's low bits. |
| 7 | Return 1 when exactly one bit is set, otherwise 0. |
| 8, 9 | Return the highest or lowest set-bit index, or -1 for zero. |

Ranges require `0 <= start <= 64` and `0 <= length <= 64 - start`;
invalid ranges raise numeric-range exception 18. An empty extraction is zero;
an empty insertion preserves the destination. A 64-bit range preserves the
complete signed bit pattern. Counts use portable loops and bytewise population
counting; they are not performance-qualified and do not require CPU intrinsics.

## Experimental signed int64 utilities

Source library 65 requires registry 7 and is imported with
`gubid stdlib-source DB 65`; build it explicitly and bind through its manifest.
All inputs and results are signed int64.

| ID | Operation |
| --- | --- |
| 1, 2 | Minimum or maximum of two values. |
| 3 | Clamp `(value, lower, upper)` to an inclusive interval. |
| 4 | Sign: -1, 0 or 1. |
| 5 | Absolute value, saturating at the maximum. |
| 6, 7, 8 | Saturating addition, subtraction or multiplication. |
| 9, 10 | Division rounded toward negative or positive infinity. |

An inverted clamp interval raises `numeric_range_exception` (18).
Saturating operations return the nearest int64 endpoint on arithmetic
overflow. Rounded division raises `division_by_zero_exception` (49) for a
zero divisor and overflow for minimum int64 divided by -1. This is a portable
GUBID implementation, not a performance-qualified intrinsic.

## Variables and control flow (version 5)

The following are provisional executable rules, not a complete specification
of all scope, boolean or resource behavior. `C` and `R` have the meanings above.
All conditions are int64: zero is false, every nonzero value is true.

| Node | Ordered edges |
| --- | --- |
| `VARIABLE` | R int64, text or bytes type |
| `VARIABLE_DEFINITION` | C variable, C initializer expression of its type |
| `VARIABLE_ASSIGNMENT` | R variable, C expression of its type |
| `VARIABLE_VALUE` | R variable |

Declarations are statements. An initializer is evaluated before the variable
enters scope; there are no uninitialized locals. Scope starts after the
declaration and ends at the containing block's end. Nested blocks may read and
assign outer variables; nested declarations do not escape. A variable node
may be declared only once per function, including in separate branches.
Arguments are not assignable. Both arms are checked regardless of which runs.

`less_int64`, `less_equal_int64`, `equal_int64`, `not_equal_int64`,
`greater_int64`, and `greater_equal_int64` are ordinary built-in calls whose
two argument definitions reference int64. They return int64 0 or 1. Their IDs
and argument IDs are in `gubid/data/node-kinds.json`.

`if_then_else` and `while_loop` are **statement** function calls using the
ordinary call/argument/list structure. Their special argument-definition nodes
are leaves and are referenced in this order:

- `if_condition_argument` contains an int64 expression; `if_then_argument`
  and `if_else_argument` each contain a block. Only the chosen block runs.
- `while_condition_argument` contains an int64 expression; `while_body_argument`
  contains a block; `while_break_argument` and `while_continue_argument`
  each contain a distinct ghost function. Each ghost contains a prototype with
  empty return and argument definition lists. The condition is evaluated
  before every iteration. Calls to these no-argument ghosts in the loop body
  break or continue the **innermost** loop; outer ghosts are not in scope
  inside an inner loop.

Blocks can also contain ordinary function-call statements whose result is
discarded and calls to the current function's return ghost, including inside
branches and loops. A function's outermost block must end with an unconditional
return ghost call, even if an earlier statement returns. Expression-form
try/catch/finally completes before its containing statement transfers control.
Conditions and other expressions propagate exceptions normally.

## For loops (version 9)

`for_loop` is a statement call whose argument definitions are, in order:
`for_before_argument` (block), `for_after_argument` (block),
`for_condition_argument` (int64 expression), `for_body_argument` (block),
`for_break_argument` and `for_continue_argument` (distinct empty-prototype
ghosts). The before block runs once. Its top-level locals are visible to the
condition, body and after block, but not after the loop. The condition is
evaluated before every iteration; zero ends the loop. The after block runs
after a normal body or continue, but not after break. The loop's own ghosts
are in scope only in its body; as with while, an inner loop body hides outer
loop ghosts. The before and after blocks do not expose this loop's ghosts.
These are provisional subset rules, not a complete language specification.
Exceptions and scoped cleanup follow the existing control-transfer rules.

## Boolean operations (version 10)

`and_int64`, `or_int64`, `not_int64` and `evaluate_bool_int64` are expression calls. Zero is false
and every nonzero int64 is true; results are normalized to 0 or 1. Arguments
have typed int64 definition nodes. `and_int64` evaluates its left argument
first and evaluates its right only if the left is nonzero; `or_int64` evaluates
its right only if the left is zero. `not_int64` evaluates and negates its one
argument; `evaluate_bool_int64` evaluates and normalizes its one argument.
Errors propagate only from evaluated expressions. Both operands must pass
semantic and type checking even when runtime short-circuiting skips one.
These evaluation and Boolean rules are provisional.

## Scoped cleanup (version 6)

The `scoped_cleanup` statement is a built-in call with
`scoped_body_argument` and `scoped_finally_argument`, each containing a block.
The cleanup block runs on normal completion, exceptions and return/break/continue
leaving the body. Nested cleanup blocks run inside-out. Return values are
evaluated before cleanup; if cleanup throws, its error replaces any pending
error or control transfer. Otherwise an error or transfer resumes afterward.
The body and cleanup have separate lexical scopes, so resources needed by
cleanup must be declared outside the scope. Return, break and continue inside
a cleanup block are rejected. This is a cleanup primitive, not statement-form
catch handling or automatic resource management.

## Statement try/catch/finally (version 13)

`try_statement` is a statement call whose ordered argument definitions are
`try_body_argument`, `try_catches_argument` and `try_finally_argument`.
They contain a protected block, a nonempty `CATCH_LIST` and a finally block.
Each ordered `CATCH` references an exception type and contains a handler
block. The first matching type or ancestor handles an error from the protected
block. Errors from a handler are not tested by later catches.

Finally runs on normal completion, handled and unhandled errors, and
return/break/continue leaving the protected or handler block. Its error
replaces any pending error or control transfer; otherwise the pending action
resumes. Return values are evaluated before finally. Body, handler and finally
blocks have separate scopes. As with scoped cleanup, control transfer from
finally is rejected; nested cleanup runs inside-out. Exceptions remain
type-only, without payloads or a bound catch variable.

For a complete code-database example:

```sh
python3 -m gubid example-control build/compiled-data/control.sqlite
python3 -m gubid build build/compiled-data/control.sqlite --name control-001
./build/test-versions/control-001
```

It prints `4`. Choose unused database and build names; generated files are not
overwritten.

The compiler checks structural references/cycles and this reachable grammar,
types and argument definitions on a single read-only snapshot. It rejects
unsupported or inactive constructs rather than guessing. This is not a full
language validator: unreachable nodes, exports, activation rules and many
other semantics remain unspecified. Executable builds reject databases with
exported functions rather than silently dropping their external interface.
Library builds and local-to-external binding are documented in `Libraries.md`.

## Development builds with unimplemented functions

For incremental authoring, a function with a valid prototype and return ghost
but an **empty body block** is unimplemented. Strict builds (the default)
reject it. `build` and `compile-c` with `--allow-unimplemented` compile it to a
stub and print one warning, with the function's intention, for each
unimplemented function reachable from the entry. If the stub is called, the
program prints an error and exits with status 1. This is not a GUBID exception:
no catch handles it and cleanup blocks do not run. Partly written bodies,
libraries and `library-build` stay strict. A graph batch with
`"profile":"executable", "semantic":true, "allow_unimplemented":true` checks
the finished parts and returns the `unimplemented` function IDs.

## Generated C

`python3 -m gubid build program.sqlite --name test-001` stores generated C
under `build/compiled-data/` and the executable under `build/test-versions/`.
Alternatively, `compile-c` writes C99 to standard output for manual compilation.
The executable writes the complete signed decimal result and a
newline to standard output on success and exits 0. Addition evaluates its
arguments in order and checks both overflow directions before using C signed
addition. On overflow it writes `GUBID error: int64 overflow` to standard
error and exits nonzero if uncaught. Overflow propagates through supported
user-function calls and can be caught by its exception type or an ancestor.
See `ErrorHandling.md` for the supported type-only exception subset.

The generated program is native C, not a sandbox. Only compile and run
trusted inputs and use appropriate isolation for generated executables.
Pointer execution, a full exception mechanism and native backend
optimization beyond the external C compiler remain future work.
