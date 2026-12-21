# Provisional executable integer subset

This is the currently implemented subset, not the complete GUBID language.
The user approved a signed 64-bit first program, overflow errors, return-ghost
semantics, provisional IDs, and direct C generation. Registry version 1 and
its IDs are **provisional**. Schema 3 records the registry version in metadata;
the compiler rejects unknown or mismatched versions. Migrated older databases
are marked unknown until explicitly reviewed. `knowledge/node-kinds.json` is
the source of node-kind and built-in IDs used by the prototype.

## Database representation

- Database schema 3 adds `integer_constants(node_id, value)` for signed 64-bit
  values. A value's node has kind `INTEGER_CONSTANT` and no outgoing edges.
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
| Entry function definition | C prototype, C execution block, C return ghost |
| Entry prototype | C return definitions list with one int64 definition, C empty argument definitions list |
| Return ghost | C prototype |
| Return ghost prototype | C empty return definitions list, C argument definitions list with one int64 argument definition |
| Return/argument definition | R int64 type |
| Execution block | C call to this function's return ghost |
| Function call | R function, C argument list |
| Argument list | C arguments in signature order |
| Argument | R corresponding argument definition, C value expression |
| Value expression | int64 constant or nested call to int64 Add |

Add has two int64 arguments identified by built-in definitions 3 and 4. A
return ghost call takes one int64 argument referencing its own definition.
The entry result is the value of that expression. Calls are expressions;
return exits the function rather than yielding. User-defined function calls,
additional statements, multiple returns/yields, other types and control flow
are not implemented. Expressions are limited to 100 nested levels.

The compiler checks structural references/cycles and this reachable grammar,
types and argument definitions on a single read-only snapshot. It rejects
unsupported or inactive constructs rather than guessing. This is not a full
language validator: unreachable nodes, exports, activation rules and many
other semantics remain unspecified. The C backend rejects databases with
exported functions rather than silently dropping their external interface.

## Generated C

`python3 -m gubid compile-c program.sqlite` writes C99 to standard output.
Build it with a C99 compiler, for example `cc -std=c99 -O2 program.c -o
program`. The executable writes the complete signed decimal result and a
newline to standard output on success and exits 0. Addition evaluates its
arguments in order and checks both overflow directions before using C signed
addition. On overflow it writes `GUBID error: int64 overflow` to standard
error and exits nonzero. This is the current **unhandled** error boundary,
not an implementation of typed exception objects, catches or stack unwinding.

The generated program is native C, not a sandbox. Only compile and run
trusted inputs and use appropriate isolation for generated executables.
File I/O, pointer execution, a full exception mechanism and native backend
optimization beyond the external C compiler remain future work.
