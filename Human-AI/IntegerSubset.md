# Provisional executable integer subset

This is the currently implemented subset, not the complete GUBID language.
The user approved a signed 64-bit first program, overflow errors, return-ghost
semantics, provisional IDs, and direct C generation. Registry versions 1 to 4
and their IDs are **provisional**. The schema records the registry version in metadata;
the compiler rejects unknown or mismatched versions. Schema 1/2 migrations are
marked unknown until reviewed; schema 3 retains its language version.
`gubid/data/node-kinds.json` is
the source of node-kind and built-in IDs used by the prototype.

## Database representation

- Database schema 3 adds `integer_constants(node_id, value)` for signed 64-bit
  values. A value's node has kind `INTEGER_CONSTANT` and no outgoing edges.
- Schema 6 adds `text_constants(node_id, value)`. Text values are UTF-8;
  built-in text type node 5 and text constants require registry version 3.
- Registry version 4 adds immutable byte values (built-in type node 15);
  byte literals do not yet have a constant table.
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
| Execution block | C call to this function's return ghost |
| Function call | R function, C argument list |
| Argument list | C arguments in signature order |
| Argument | R corresponding argument definition, C value expression |
| Argument value | R argument definition of the current function (registry version 3) |
| Value expression | int64/text constant, argument value, call, throw, or try/catch/finally expression; byte values come from calls |

Add has two int64 arguments identified by built-in definitions 3 and 4. A
return ghost call takes one argument referencing its own definition.
The entry result is the value of that expression. Calls are expressions;
return exits the function rather than yielding. User-defined functions can take
int64/text/bytes arguments and return one int64/text/bytes; their argument values refer only to their
own definitions. The entry and user library exports still take no arguments;
the bundled file library has typed arguments. Recursive calls, additional statements,
multiple returns/yields, other types, branching and loops are not implemented.
Expression and function-call nesting are
each limited to 100 levels.

The compiler checks structural references/cycles and this reachable grammar,
types and argument definitions on a single read-only snapshot. It rejects
unsupported or inactive constructs rather than guessing. This is not a full
language validator: unreachable nodes, exports, activation rules and many
other semantics remain unspecified. Executable builds reject databases with
exported functions rather than silently dropping their external interface.
Library builds and local-to-external binding are documented in `Libraries.md`.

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
