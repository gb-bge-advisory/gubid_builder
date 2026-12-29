# Coding in GUBID

How to write GUBID code that stays small, checkable and cheap to test, and how
the language should evolve. Semantics: [IntegerSubset.md](IntegerSubset.md),
[Aggregates.md](Aggregates.md), [ErrorHandling.md](ErrorHandling.md).

## Rules

Size matters: a graph node costs storage, validation and compile time, and one
database holds a limited number of them.

1. **Make repeated code a function.** A Python loop that copies a body copies it
   into the graph. Emit the body once as an internal function (no export) and
   call it.
2. **One operation per family.** Variants become thin exports that call one
   internal operation with a flag or a kind. A new option does not create a new
   exported function without a stated reason.
3. **Check with the `require` node** (registry 23, helper op `require`): one
   node holds the condition and the exception type. In libraries that declare an
   older registry, make `require` a function instead of repeating an inline
   block, branch and throw.
4. **Use the existing operators** (`and`, `or`, `not`, `<=`, `>=`, `!=`) instead
   of emulating them. Each needs a minimum language registry version
   (`and`/`or`/`not`: 10); libraries currently declare 7.
5. **Use records for values that travel together and are read rarely.** A field
   read is a call with two arguments and an index constant, about six nodes,
   against one node for an argument. Records make long signatures safer to
   author; they do not make the graph smaller.
6. **Write intentions** everywhere, so that the database and the helper are
   enough to understand the code, without source files or other libraries:
   - a function, public or internal, says what it checks or returns, and
     differs from its siblings;
   - each parameter and return says which value or handle it is;
   - each import says what the called operation does, not only its number.

   `intention-gaps DATABASE` lists what is missing, unclear or duplicated, with
   the owning function and position. The `signature_intentions` graph operation
   sets a function's parameter and return intentions together.
7. **Test at the public boundary**, table-driven, comparing with SQLite; keep
   focused tests for failure and rollback paths. While functions are missing,
   leave their bodies empty and build with `--allow-unimplemented`.
8. **Extend the helper, do not write one-off scripts.** A missing way to
   inspect or change code becomes a helper command or graph operation, so the
   next AI finds it.

## Shared builder

Generators use `scripts/builder.py` (`Builder`, extending the shared `Graph`):

| Helper | Use |
|--------|-----|
| `import_source`, `source_call`, `import_buffer`, `scoped_cleanup` | Declare and call imports |
| `export`, `helper` | Exported or internal int64 function; the body returns its result |
| `Block.declare`, `require`, `when`, `loop`, `cleanup` | Ordered statements |
| `distinct_handles` | Reject aliased handles once, not per variant |
| `c`, `v`, `a`, `values`, `eq`, `less`, `differs` | Expressions |

Change a generator to this style when the library is changed for another reason,
or when it must fit the database. Do not rewrite libraries only for style.

## Libraries authored through the helper

`utf8.json` (library 28) is not generated: the database is its source and the
JSON is its export. `scripts/export_library.py` shows the commands. Change such
a library with graph batches in a GUBID database directory, not by editing the
JSON.

Only the deep tree (library 81) has no intention gaps. The other libraries
still lack most parameter and return intentions; fill them when a library is
next changed or moved to authoring through the helper.

## Trial result

Constant and metadata validation (libraries 35 and 38), same public ABI and
tests:

| Library | Nodes before | Nodes after | Edges before | Edges after |
|---------|--------------|-------------|--------------|-------------|
| Constant validation | 5,891 | 2,271 | 10,582 | 3,821 |
| Metadata validation | 3,918 | 1,903 | 6,997 | 3,165 |

The saving comes from rules 1 to 3. Both libraries now fit the native database.

## Language evolution plan

The target is that an AI authors and changes a large program inside the
database. A feature is added only when a real library shows the need, with its
registry version, compiler, helper, validation and tests in one step.

| Order | Change | Why | When |
|-------|--------|-----|------|
| 1 | `require` node: condition and exception type | Removes the helper function and records intent | Done (registry 23) |
| 2 | Direct record field read node, like a variable value | Makes records as cheap as arguments (rule 5) | Before records replace long signatures |
| 3 | Named constants | Layout sizes and limits get one definition and an intention | Already expressible: give one constant node an intention and use it everywhere |
| 4 | Records crossing library boundaries without local redeclaration | Context records between libraries | After item 2 |
| 5 | Incomplete-prototype development mode ([IntegerSubset.md](IntegerSubset.md#development-builds-with-unimplemented-functions)) | Incremental authoring of a program that does not compile yet | Done (`--allow-unimplemented`) |

Not planned: human-readable source syntax, or features only the Python
generators would use.
