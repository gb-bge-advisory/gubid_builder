# Writing programs in GUBID

For an AI that reads, writes or changes a GUBID program. It does not cover
changing GUBID itself. Every command below is the `gubid` program; it needs a C
compiler (`cc` or `gcc`) and `ar` to build.

## The model

A program is a database of numbered nodes joined by ordered edges. There are no
names and no source files. Each node has a kind and an *intention*: the text
that says what it is for. Give one to every function, parameter, result and
variable.

- A **library** has a library ID and exports functions by **external ID**.
- A **function** has typed parameters, one result, a body **block** and its own
  **return ghost**. Returning means calling that ghost with the result.
- A **block** holds statements at integer positions, run in ascending order.
- Everything else is a call. `if`, `while` and arithmetic are built-in functions.

Types are `1` int64, `5` text and `15` bytes. Int64 arithmetic is checked.
Conditions are int64: 0 is false, any other value is true. `and` and `or`
evaluate their second value only when the first does not decide the result.
`equal` compares int64 values; text and bytes have their own comparison
functions.

Every function body ends with `return`, after any `if`, `while` or `match`. A
`return` inside one of those leaves the function at once, but it does not replace
the final one.

An alias names an expression, not a stored value. An operation without `block`
(a `list`, `call` or other value named with `as`) runs again **each time** its
alias is referenced: two references to a `split` or `new` give two different
lists, and two references to a call make two calls. To use the result more than
once, store it in a `local` and refer to the variable.

`bit_shift_right` fills with zero bits (`bit_shift_right_arithmetic` keeps the
sign), bits shifted out by `bit_shift_left` are dropped without an overflow
error, and a shift count outside 0-63 raises `numeric_range`.

## Read a program

```text
gubid outline PROGRAM                       # types, imports and function signatures
gubid find PROGRAM "total price"            # intentions and texts that mention something
gubid uses PROGRAM f1000027                 # where a function, type, field or variable is used
gubid functions PROGRAM                     # one line per function
gubid function-show PROGRAM                 # all exports and what they call
gubid function-show PROGRAM --export 3      # one export
gubid function-show PROGRAM f1000027 --ids  # one function with every node ID
gubid inspect PROGRAM 1000027               # one node: its value and edges, with edge IDs
gubid check PROGRAM                         # verify the whole database
```

A program stores no names, so start with `find` (words of an intention) or
`outline`, then show only the functions you need. `outline` also gives each
record type with its fields and the functions that call each function. `uses`
takes `f`, `type`, `p`, `v` and field node numbers, and `Lnn:n` for an import.

In the output, `fN` is function node `N`, `pN` the parameter definition `N`,
`vN` the variable `N`, `L5:3` an imported library function, and `[N]` the node
of a statement. `--ids` adds `@N` to each expression, `# block N` lines and
the position of each statement in its block, as `[N at P]`. Positions can have
gaps after statements are removed.
`raises:` lists what a function or import can raise, including through the
functions it calls and excluding what it catches itself. A third-party import
does not publish its errors and shows `any of library N`.
`PROGRAM` is a GUBID database directory; `store-init DIRECTORY` creates one. The
commands keep their own caches inside it (`runtime/`, `snapshot/`); leave them.
If a command reports that the database needs recovery, a change was interrupted:
`gubid check PROGRAM` restores the last committed state.

## Change a program

`graph-apply PROGRAM BATCH.json` applies a list of operations as one atomic
change: all succeed or nothing changes. An error names the failing operation
and its missing or unknown fields. When the whole program is then found wrong,
the message names a node, and the functions of the batch are listed with their
node IDs; IDs are given in the order of the operations. Add `--preview` to try it without saving, and
`--brief` to print only the named IDs.

`"as"` names what an operation creates. Later or earlier operations of the same
batch use that name; existing nodes are written as their numeric ID. The result
lists the ID given to each name.

### Expressions

Wherever an operation takes a value (arguments, `initial`, `condition`,
`length`, assigned or returned `value`, the `target` of an `edge`), give a node
ID, a name, or write the expression in place:

| Write | Meaning |
|---|---|
| `{"int": 5}`, `{"float": "1.5"}`, `{"text": "a"}` | constant |
| `{"var": X}` | read variable `X` |
| `{"arg": X}` | read parameter definition `X` |
| `{"add": [a, b]}` | also `subtract`, `multiply`, `divide`, `remainder`, `less`, `less_equal`, `equal`, `not_equal`, `greater`, `greater_equal`, `and`, `or`, `bit_and`, `bit_or`, `bit_xor`, `bit_shift_left`, `bit_shift_right` |
| `{"not": a}` | also `negate`, `absolute`, `bit_not`; float64 names are [below](#use-floating-point-numbers) |
| `{"call": F, "args": [...]}` | call a function of the program or an ordinary import |
| `{"list": T, "do": "get", "args": [...]}` | the value of a [list](#lists) operation on list type `T`; `{"map": T, ...}` for [maps](#maps) |
| `{"checked_call": F, "args": [...]}` | like `call`, for a buffer or file operation (library 5 operations 1-8, library 6 operations 10-17) whose handle is kept in a typed handle variable, as `buffer_scope` does. A program that keeps handles as `int64` uses `call` |

### Statements

Write statements inside the thing that contains them. A `function` takes a
`body` list, and a block field takes a list of statements in the order they run:

```text
{"op":"function","as":"main","result_type":1,"arguments":[],"intention":"Entry.","body":[
  {"op":"local","as":"total","type":1,"initial":{"int":0}},
  {"op":"local","as":"i","type":1,"initial":{"int":0}},
  {"op":"while","condition":{"less":[{"var":"i"},{"int":10}]},"body":[
    {"op":"assign","variable":"i","value":{"add":[{"var":"i"},{"int":1}]}},
    {"op":"if","condition":{"greater":[{"var":"i"},{"int":4}]},"then":[
      {"op":"assign","variable":"total","value":{"add":[{"var":"total"},{"var":"i"}]}}]}]},
  {"op":"return","value":{"var":"total"}}]}
```

- Block fields are `body`, `then`, `else`, `before`, `after`, `finally`, a
  `match` case's `body` and a `catches` entry's `block`.
- A nested statement takes no `block` or `position`, and needs `as` only if
  something refers to it. A nested `return` needs no `ghost` or `definition`.
- `else` may be left out when `then` is a list. `break_as` and `continue_as`
  are needed only to break or continue. `cleanup` may leave out `finally`.
- `body_as` and `return_as` are not needed with a `body` list.
- Nesting can go to any depth. Names are still unique in the batch.

The long form below stays valid: a statement outside any block is attached with
`"block"` and a free `"position"`.

| Operation | Fields besides `op` and `as` |
|---|---|
| `local` | `type`, `initial`, `block`, `position`, `intention` |
| `assign` | `variable`, `value`, `block`, `position` |
| `require` | `condition`, `exception`, `block`, `position` |
| `return` | `ghost`, `definition`, `value`, `block`, `position` |
| `call_inferred`, `checked_call` | `function`, `arguments` as `[{"value": ...}]`, `block`, `position` |
| `if` | `condition`, `then` block, `else` block, `block`, `position` |
| `while` | `condition`, `body` block, `break_as`, `continue_as`, `block`, `position` |
| `for` | `before` block, `condition`, `after` block, `body` block, `break_as`, `continue_as`, `block`, `position`; `before` runs once, `after` after each pass |
| `buffer_scope` | `family` (`numeric`), `allocate`, `free`, `length`, `body` block, `resource_as`, `value_as`, `block`, `position` |
| `owned` | `type` (list or map type), `body` block, `block`, `position`; optional `initial`, `intention` ([below](#owned-lists-and-maps)) |

A new block is `{"op": "node", "as": "name", "kind": 4}`. To leave a loop, call
its ghost: `{"op":"call","as":"x","function":"stop","arguments":[],"block":...,"position":...}`.

`require` raises when its condition is 0. To raise inside an expression, use
`{"op": "throw", "as": "missing", "exception": 10, "result_type": 1}` and use
`"missing"` as a value, for example as the value of a `return` inside an `if`.
In the long form every field in the table is required, so an `if` without an
alternative still names an empty `else` block.

A program made with an older language version is upgraded when a batch uses a
builder that needs a newer one (`require`, `checked_call`, ...); the result then
reports `language_version`. Upgrading never changes what existing code does.

Built-in nodes (types, exceptions, `if`, `while`, record operations, float
operations) are created when a batch first refers to them by ID, so no
`ensure_builtins` is needed. The type IDs are `1` int64 and `5` text; the
built-in exception IDs are:

| ID | Exception | ID | Exception |
|---|---|---|---|
| `6` | any (parent of all) | `12` | other input/output |
| `7` | int64 overflow | `13` | allocation |
| `8` | input/output (parent of 9-12, 14) | `14` | invalid path |
| `9` | invalid UTF-8 | `16` | bounds |
| `10` | not found | `17` | binary format |
| `11` | already exists | `18` | numeric range (parsing, conversions) |
| `49` | division by zero | | |

An exception of your own is
`{"op":"exception_type","as":"bad_amount","parent":6,"intention":"..."}`; use
its name wherever an exception ID goes. Catching a parent also catches its
children. `throw` needs a built-in `result_type`; a function returning a record
or variant uses `require` (condition `{"int":0}`) to raise instead.

The value `main` returns is the exit status of the program. There is no call
that ends the program from another function: `require` or `throw` an exception
and catch it in `main`.

Inside a block list, an operation whose `as` name is used elsewhere in the same
function (an `aggregate_value`, `aggregate_get` or `list` `new`, for example) is
a value and is not run as a statement; all others run in order.

### Records

A record is an aggregate type with named fields. Declare the fields inside
`aggregate_type`; each field's `as` then serves as the `index` of
`aggregate_get` and `aggregate_set`, so no program counts positions:

```text
{"op":"ensure_builtins","ids":[1,5,113,116]}
{"op":"aggregate_type","as":"item","intention":"One stock line.","fields":[
  {"as":"item_name","name":"name","type":5,"intention":"Product name."},
  {"as":"item_count","name":"count","type":1,"intention":"Units in stock."}]}
{"op":"aggregate_value","as":"first","type":"item","values":["some_text","some_int"]}
{"op":"aggregate_get","as":"held","value":"first","index":"item_count"}
{"op":"aggregate_set","as":"changed","value":"first","index":"item_count","field":"other_int"}
```

`values` follow the order of the fields, and `field` is the new value. Names are
unique within one type. In a later batch, give a field by its node ID;
`gubid edit ... value` or the `constant` operation renames it.
`function-show` prints the field as `.count`. Named fields need language
version 25.

### Variants and `match`

A variant value is exactly one of the named cases of its type; a case may carry
data of one type. An optional value is a variant with two cases:

```text
{"op":"ensure_builtins","ids":[1,113,116]}
{"op":"variant_type","as":"maybe","intention":"A count, or nothing.","cases":[
  {"as":"none_case","name":"none","intention":"No count."},
  {"as":"some_case","name":"some","type":1,"intention":"The count."}]}
{"op":"variant_value","as":"empty","type":"maybe","case":"none_case"}
{"op":"variant_value","as":"full","type":"maybe","case":"some_case","value":"some_int"}
{"op":"match","as":"read","value":"full","block":"main_body","position":1,"cases":[
  {"case":"none_case","body":"on_none"},
  {"case":"some_case","body":"on_some","as":"held","type":1}]}
```

`match` is a statement. It needs one entry for every case of the type, each
with its own `block` as `body`; `as` and `type` name the case's data inside
that block. The compiler refuses a `match` that misses or repeats a case, so
adding a case shows every place to update. Variants can be parameters and
results of functions of the program, but cannot yet cross library boundaries or
be aggregate fields. Variants need language version 26.

### Function values

A function type names a signature; a function value names a function with that
signature, so it can be passed, returned, stored in a local, record field or
variant case, and called:

```text
{"op":"function_type","as":"binary","parameters":[1,1],"result":1,"intention":"Combine two numbers."}
{"op":"function_value","as":"plus_value","function":"plus","type":"binary"}
{"op":"call_value","as":"applied","value":{"var":"chosen"},"args":[{"var":"a"},{"var":"b"}]}
```

Use the function type's alias or ID as a `type`. `call_value` is an expression:
put it where a value is expected, such as the `initial` of a `local`. The
function may raise what it raises; `try_statement` catches it as usual. Function
values cannot be compared. They cross library boundaries in the compiler written
in GUBID ([libraries](#libraries)). They need
language version 27. Examples:
[tests/cases/functions.json](../tests/cases/functions.json).

A function that reads a `local` or argument of another function is a closure:
declare it as usual and refer to the outer variable by its name. Making the
value copies what it reads (lists and maps stay shared); it cannot assign it,
and it can only be used through a value, not called directly. The variable must
be in scope where the value is made. Release a capturing value with
`{"op":"list","do":"release","type":<function type>,...}` or declare it `owned`.
Examples:
[tests/cases/closures.json](../tests/cases/closures.json).

### Lists

A list type names its element type. Each operation is one `list` operation,
used as an expression or, with `block` and `position`, as a statement:

```text
{"op":"list_type","as":"numbers","element":1,"intention":"Numbers."}
{"op":"list","as":"made","do":"new","type":"numbers","args":[]}
{"op":"local","as":"values","type":"numbers","initial":"made","block":"body","position":0,"intention":"Values."}
{"op":"list","as":"add","do":"push","type":"numbers","args":[{"var":"values"},{"int":7}],"block":"body","position":1}
{"op":"list","as":"head","do":"get","type":"numbers","args":[{"var":"values"},{"int":0}]}
```

A value can also be written where it is used, without a name:
`{"less":[{"var":"i"},{"list":"numbers","do":"length","args":[{"var":"values"}]}]}`.

| `do` | `args` | Value |
|------|--------|-------|
| `new` | none | an empty list |
| `push` | list, element | 0 |
| `get` | list, index | the element |
| `set` | list, index, element | 0 |
| `length` | list | number of elements |
| `remove` | list, index | 0 |
| `copy` | list | a new list with the same elements |
| `release` | list | 0 |
| `sort` | list, function `before(a, b)` returning int64 | 0; sorts the list itself |
| `filter` | list, function `keep(x)` returning int64 | a new list of the elements for which `keep` is not 0 |
| `map` | list, function | a new list of the function's results |
| `split` | text, separator | a new list of the pieces between separators |
| `join` | list, separator | the elements as one text, separator between them |

`split` and `join` take a list of text type as `type`. `split` keeps empty
pieces, so an empty text gives one empty piece; an empty separator raises
`bounds`. The list it returns follows the
[automatic release](#lists-and-maps-that-are-released-automatically) rules. Its pieces are views of the text split,
not copies. `join` makes a new text that lasts until the program ends.

```text
{"op":"list_type","as":"words","element":5,"intention":"Words."}
{"op":"list","as":"cut","do":"split","type":"words","args":[{"arg":"line"},{"text":";"}]}
{"op":"local","as":"parts","type":"words","initial":"cut","block":"body","position":0,"intention":"Fields."}
{"op":"list","as":"joined","do":"join","type":"words","args":[{"var":"parts"},{"text":", "}]}
```

`sort`, `filter` and `map` take a function value. `before(a, b)` returns a
value other than 0 when `a` must come first; the sort is stable. For `filter`
and `sort`, `type` is the type of the list given. For `map`, `type` is the type
of the **result** list, whose element type is the function's result type; the
function's parameter is the element type of the list given. The lists that
`filter` and `map` return follow the
[automatic release](#lists-and-maps-that-are-released-automatically) rules. An error raised by the function propagates; a
failed `sort` leaves the list unchanged, and a failed `filter` or `map` returns
no list.

```text
{"op":"function_type","as":"order","parameters":[1,1],"result":1,"intention":"Order."}
{"op":"function_value","as":"by_size","function":"smaller","type":"order"}
{"op":"list","as":"sorted","do":"sort","type":"numbers","args":[{"var":"values"},"by_size"],"block":"body","position":2,"intention":"Ascending."}
```

Indexes start at 0. An index outside the list, or any use of a released list,
raises `bounds` (`16`). Assigning or passing a list shares it; `copy` is shallow,
so lists inside are still shared. Release each list you create when done with
it. Elements may be numbers, booleans, text, bytes, records, variants,
function values, lists or maps, never file or buffer handles. Lists cross library
boundaries in the compiler written in GUBID (see
[libraries](#libraries)); the Python reference compiler refuses that. They need
language version 28. Examples: [tests/cases/lists.json](../tests/cases/lists.json),
[tests/cases/list_functions.json](../tests/cases/list_functions.json) and
[tests/cases/text_lists.json](../tests/cases/text_lists.json).

### Maps

A map type names its key type, int64 (`1`) or text (`5`), and its value type.
Each operation is one `map` operation:

```text
{"op":"map_type","as":"counts","key":5,"value":1,"intention":"Count by word."}
{"op":"map","as":"made","do":"new","type":"counts","args":[]}
{"op":"local","as":"words","type":"counts","initial":"made","block":"body","position":0,"intention":"Words."}
{"op":"map","as":"add","do":"set","type":"counts","args":[{"var":"words"},{"text":"bolt"},{"int":1}],"block":"body","position":1}
{"op":"map","as":"held","do":"get","type":"counts","args":[{"var":"words"},{"text":"bolt"}]}
```

| `do` | `args` | Value |
|------|--------|-------|
| `new` | none | an empty map |
| `set` | map, key, value | 0; adds the key or replaces its value |
| `get` | map, key | the value |
| `contains` | map, key | 1 or 0 |
| `length` | map | number of keys |
| `remove` | map, key | 0 |
| `copy` | map | a new map with the same entries |
| `release` | map | 0 |
| `key_at` | map, index | the key at that index, from 0 |

A missing key in `get` or `remove`, an index outside `key_at`, or any use of a
released map raises `bounds` (`16`). To visit every entry, loop over `key_at`
from 0 to `length` - 1. The order is unspecified, and `remove` may change it, so
do not remove inside such a loop unless the loop runs from the last index down.
Sharing, `copy`, `release`, the allowed values and the library boundary are as
for lists. Maps need language version 29. Examples:
[tests/cases/maps.json](../tests/cases/maps.json).

### Lists and maps that are released automatically

Most local lists and maps need no `release`. The compiler releases one when its
function returns or an error leaves it, if all of these hold:

- the variable starts as `new`, `copy`, `filter`, `map` or `split`;
- it is only read as the list or map that an operation works on (`push`, `get`,
  `for ... in` and so on), or copied into another local that is used the same way;
- it is not assigned again, and no inner function reads it.

A list or map that is returned, passed to a function, stored in a record or
another collection, captured, assigned or released by hand is left as before.
In a loop, each round releases the value of the previous round. Do not add
`release` only for tidiness.

### Owned lists and maps

For the other cases, prefer `owned` to `release`: the value is released when its block ends, also
when an error, `break`, `continue` or `return` leaves it, so it cannot be
forgotten.

```text
{"op":"node","as":"work","kind":4}
{"op":"owned","as":"values","type":"numbers","body":"work","block":"body","position":1,"intention":"Values."}
... statements in "work" read {"var":"values"} ...
```

`as` names the variable, visible in the `body` block. Without `initial` it
starts as a new empty list or map. An `initial` value is **taken over**, and
released too: give it only a value nothing else uses afterwards, such as the
result of `copy`, `filter`, `map` or of a function that returns a new one.
Do not also `release` it. A `list` `new` given only an `as` name is a
value, not a variable: every reference makes another empty list, so use `owned`
to keep one. Returning the variable is refused; a value stored
elsewhere or assigned to an outer variable is released all the same, and using
it there raises `bounds`. `function-show` renders it as two `scope` statements.
Examples: [tests/cases/owned.json](../tests/cases/owned.json).

### Functions, exports and imports

- `function`: `as`, `body_as`, `return_as` (the ghost), `return_argument_as`,
  `result_type`, `arguments` as `[{"as","type","intention"}]`, `intention`,
  `result_intention`, `return_argument_intention`.
- `library_id`: `value`. `export`: `node`, `external_id`.
- `library_function`: `as`, `external_id`, and `manifest` or `library_id`.
  `library_exception`: `as`, `manifest`, `id` (see "Use a library someone else
  built").
- `standard_function`: `as`, `library_id`, `external_id`, `parameters` (one
  intention each), `result`. It imports a bundled function; the operations are
  listed in [LibraryReference.md](LibraryReference.md). A program that already
  imports it shows the node ID in `function-show`; reuse that ID.
- `c_call` (libraries only, `gubid graph-apply`): call a C function;
  arguments and modes in [CBindings.md](CBindings.md).
- `intention`: `node`, `value`. `signature_intentions`: `function`,
  `parameters`, `result`. `constant`: `node`, `value` (replaces the stored
  value of a constant or field node).
- `replace_body` (`gubid graph-apply` only): `function` (its ID), `body_as`;
  optional `return_as`, `return_argument_as` and `arguments` (one alias per
  parameter). It deletes the statements of the function's body so that the
  same batch can write new ones into `body_as`. The function keeps its ID,
  parameters, return ghost and callers. It refuses when a node outside the body,
  as stored before the batch, refers to one inside.

To check behaviour, put the batch in a case file and run `gubid test FILE`
(examples in [tests/cases](../tests/cases)):

```text
{"libraries": ["build/compiled-data/cli.library.json"],
 "batch": "program.json",
 "cases": [
  {"name": "greets", "input": "Ada\n", "arguments": ["--loud"],
   "files": {"data/notes.txt": "kept\n"}, "output": "Name? Hello Ada\n"},
  {"name": "rejects", "batch": {"format": "gubid-graph-batch", "...": "..."}, "refused": "expected"}]}
```

A case gives the `output` and exit `status` (default 0) its program must give,
or `refused`, part of the message with which the batch or its build must be
refused. `batch` is the batch itself or the path of its file; a `batch` beside
`cases` is used by every case that has none. `libraries` beside `cases` are the
manifests given to `build`. Both paths are relative to where `gubid test` runs.

The program runs in the folder of its case. `input` is its standard input (empty
by default), `arguments` its command-line arguments, and `files` maps names
created in that folder to their text. An unknown key is an error.

To check what a program keeps, `expect_files` maps names to the text each file
must hold afterwards (carriage returns ignored), and `then` lists later runs of
the same built program in the same folder. A later run has its own `input`,
`arguments`, `output` (required), `status` and `expect_files`:

```text
{"name": "remembers", "arguments": ["add", "milk"], "output": "added\n",
 "expect_files": {"list.txt": "milk\n"},
 "then": [{"arguments": ["show"], "output": "milk\n"}]}
```

Each case gets a new database and folder under `build/test-runs` (`--output`
changes `build`; `--cc` picks the C compiler). `output` is standard output and
standard error together, without carriage returns. It prints one line per case
and returns 1 when a case fails.

## Write and change code as text

Writing batches by hand is long. `gubid` also accepts a compact text form close
to what `function-show` prints, and turns it into a batch. The database stays
the source: the text is only a way to say what to change.

```text
gubid text-apply PROGRAM change.gub --preview   # check a change
gubid text-apply PROGRAM change.gub             # apply it
gubid text-batch program.gub                    # print the batch of a new program
gubid text-batch PROGRAM change.gub             # print the batch of a change
```

`-` instead of a file reads standard input. A new program, applied to a directory
made by `gubid store-init PROGRAM`:

```text
program
type action = fn() -> int64  # Give a number.

fn main  # Run.
    out int64  # Status.
    let base: int64 = 10  # Base.
    fn add_one  # Add one to the base.
        out int64  # Sum.
        return add(base, 1)
    let act: action = &add_one  # Adder.
    print(int_to_text(invoke(act)))
    return 0

entry main
```

Each line is a declaration or a statement, indentation makes blocks, everything
is a call (there are no operators), names are local to their function, an inner
function also sees the names of the functions around it, and a `# comment` is
the intention of what the line defines.

```text
library 7300
use "out/compiled-data/widgets.library.json"
    import add_label = 6
    import add_button = 7 (_, _, _, action)
std format = 84:6 ("Number.") -> "Text."
type words = list[text]  # Captions.

fn greet  # Add one label per name.
    in u: ui  # User interface.
    in names: words  # Names.
    out int64  # Count.
    let at: int64 = 0  # Name.
    while less(at, words.length(names)):
        add_label(u, 0, words.get(names, at))
        at = add(at, 1)
    return at

export 1 greet
```

- Expressions: numbers, `"texts"` (JSON escapes), names, `f(a, b)`, operations
  such as `add` and `less`, `T.push(x, v)` for a list or map type `T`,
  `new T(a, b)` for a record and `new T()` for an empty list or map, `x.field`,
  `set(x, T.field, v)`, `&f:T` for a function value, `invoke(f, a)` to call one
  and `c_call<type>(...)`. `x.field = v` is the statement
  `x = set(x, T.field, v)` for a variable `x`, and `abs(x)` is `absolute` or
  `absolute_float64` by the type of `x`.
- Standard helpers also need no declaration: `min(a, b)` and `max(a, b)`
  (int64 or float64), and on texts `text_length`, `starts_with`, `ends_with`,
  `find(text, wanted)` (byte position or -1), `substring(text, start, count)`
  and `trim`. The first use adds an ordinary GUBID function (`std_min`, ...) to
  the program; later texts reuse it. A function or `std` name of your own with
  the same name wins. Positions are UTF-8 bytes.
- Standard operations need no declaration: call them by name, and
  `function-show` prints the same names. A `std name = L:N` line is only needed
  to give one another name. Integer, float and buffer names are:
  - language: `int64_minimum`, `int64_maximum`, `read_text_file`,
    `create_text_file`, `replace_text_file`;
  - bytes: `from_hex`, `to_hex`, `byte_length`, `byte_at`, `byte_slice`,
    `concat`, `byte_set`, `same_bytes`, `compare_bytes`, `to_bytes`, `to_text`,
    `byte_repeat`, `read_u16_le` ... `encode_i64_be`, `encode_u8`,
    `encode_uvarint`, `decode_uvarint`, `encode_svarint`, `decode_svarint`,
    `varint_length`;
  - files: `read_file`, `create_file`, `replace_file`, `read_file_at`,
    `file_size`, `file_open`, `file_close`, `file_write_at` and the other
    `file_*`, `buffer_*` and `numbers_*` names, `sync_directory`,
    `publish_no_replace`, `remove_file`, `make_directory`, `create_directory`;
  - programs: `argument_count`, `argument`, `print`, `print_error`,
    `read_input`, `read_line`, `read_key`, `int_to_text`, `text_to_int`,
    `float_to_text`, `text_to_float`, `run`, `run_output`, `run_capture`,
    `run_fed`, `environment`, `random`, `current_directory`, `executable_path`,
    `full_screen`, `terminal_size`, `child_start`, `child_write`,
    `child_read_line`, `child_close`;
  - math: `square_root`, `floor`, `ceiling`, `round`, `truncate_float`,
    `sine`, `cosine`, `tangent`, `arc_sine`, `arc_cosine`, `arc_tangent`,
    `arc_tangent2`, `exponential`, `logarithm`, `logarithm10`, `power`,
    `float_remainder`, `float_to_bits`, `float_from_bits`.
- `add`, `equal`, `not_equal`, `less`, `greater`, `less_equal` and
  `greater_equal` also work on texts (join and compare; the order is that of
  the UTF-8 bytes, and `function-show` prints it as `compare_bytes`). Where
  neither operand is plainly a text, `function-show` prints `text_add` and
  `text_equal`.
- Statements: `let`, `x = e`, `owned x: T`, `if`/`elif`/`else`, `while`, `for`,
  `break`, `continue`, `return`, `require e else bounds`,
  `try`/`catch name`/`finally`, and `json {op}` for any other batch operation.
  `for x in range(n):` and `for x in range(start, end):` count up (the bounds
  are read once); `for x in items:` visits the elements of a list in order, or
  the keys of a map in key order. The length is read again before each element.
  The loop variable exists only inside the loop. `add BLOCK --at N` counts the
  statements that are written, as `function-show` prints them.
  `owned x: T` covers the rest of its block, and `owned x: T:` an indented body;
  use the body form in a function's top block, which must end with `return`.
  `owned x: T = value` starts with an existing list or map, such as the result
  of `T.split`.
- Types: `int64`, `text`, `float64`, `list[T]`, `map[K, V]` and
  `fn(T, ...) -> T`, named with `type name = ...`.
- `catch` takes an exception name: `exception` (any), `overflow`, `io`,
  `invalid_utf8`, `not_found`, `already_exists`, `other_io`, `allocation`,
  `invalid_path`, `bounds`, `binary_format`, `numeric_range`,
  `division_by_zero`, or one the program declares. A `try` needs at least one
  `catch`, also when it has a `finally:`.
- `function-show` lists the functions and closures used as `&f` apart from the
  calls.

To change functions, take the `function-show` text, edit it and apply it:

```text
gubid function-show PROGRAM 1000027 > f.gub
gubid text-apply PROGRAM f.gub
```

A header `fN` (`fn fN` and `replace fN` mean the same) is followed by the parameters, the result and the
new body; existing nodes are named `fN`, `pN`, `vN`, `typeN` and `L7212:1`, and
imported operations keep the `Lnn:n` form (standard operations show their names).
The function keeps its ID and callers. Its body is replaced, so statements and
variables get new IDs; inner functions that read its variables are rewritten
with it. A change file declares under `use` only functions the database does not
import yet (each declaration adds an import). `delete fN` removes a function that nothing else calls (delete its inner
functions too if they read variables the new code drops). A function with owned
lists shows them as `scope:` and `cleanup:` blocks, which change the same way.

To add fields to a record, declare it again with its old fields followed by the
new ones, and include every function that makes one with `new typeN`:

```text
type type1000012 = record  # A point.
    x: int64  # Across.
    y: int64  # Down.
    z: int64  # Height.
```

To read a whole program as text, render it:

```text
gubid text-render PROGRAM > program.gub
gubid text-render PROGRAM --library build/compiled-data/dates.library.json > program.gub
```

`text-render` writes a complete `library` or `program` file that `text-apply`
accepts on an empty directory: types are `typeK`, functions `fN`, and
`--library` (once per imported library) names the manifest in the `use` line.
Applying the rendered text and rendering again gives the same text. This is the
form to commit and review; the database stays the working source.

## Change code one step at a time

Small changes need no text file. Each command makes one change, checks it, and
prints the new IDs:

```text
gubid create PROGRAM "Halve a number." --in int64 "Number." --out int64 "Half."
gubid add PROGRAM 1000090 "return divide(p1000101, 2)"
gubid add PROGRAM 1000016 "let n: int64 = 0" "Count." --at 0
gubid remove PROGRAM 1000079
```

- `create` makes a function with an empty body and prints its ID (`created`) and
  parameter IDs (`created.a0`, ...). It does not build until its body returns.
- `add BLOCK "statement" ["intention"] [--at N]` writes a statement of the
  text form into a block. `BLOCK` is a `# block` number of `function-show --ids`,
  or a function ID for its body. Without `--at` it goes at the end, before a
  final `return` of a function body. Name variables and functions by their
  `vN`, `pN` and `fN` IDs. A `let` needs an intention.
- `remove STATEMENT` deletes one statement (the number in `[N at P]`) and what
  only it contains. A variable that other statements use cannot be removed.

`text-apply` also takes these steps as lines of a text, applied together.
Every kept node keeps its ID:

```text
add 1000016 at 2
    let total: int64 = add(v1000030, 1)  # One more.
    print(int_to_text(total))

replace 1000037
    print("new line")

condition 1000047 and(greater(v1000030, 2), less(p1000023, 10))

parameter f1000012 limit: int64 = 100  # Largest accepted value.
```

- `add BLOCK [at N]` takes several statements; a later one may use a variable
  the earlier one declares. The answer's `aliases` give the new IDs
  (`1000012.total`).
- `replace STATEMENT` deletes the statement and writes the indented ones in its
  place. It is refused when the old one declares a variable still in use.
- `condition STATEMENT value` changes the condition of an `if`, `elif` or
  `while` and keeps its blocks.
- `value STATEMENT expression` gives a `let`, an assignment or a `return` a new
  value and keeps its variable.
- `parameter fN name: type = value  # intention` adds a last parameter and
  passes `value` at every call that stays, written for the caller. Calls that the
  same text writes or rewrites pass the new argument themselves, and `value` may
  use a variable the same text declares in the caller. A function used as a value
  cannot change this way.
- `field TYPE.name: type = value  # intention` adds a last field to a record
  type and passes `value` to every `new` of it that stays.
- `result fN type  # intention` changes the result type of a function. Change
  each `return` with a `value` step in the same text; callers that use the
  result as the old type are refused by the check, so rewrite them too.
- `before STATEMENT`, `after STATEMENT`, `into STATEMENT` (end of the block of
  an `if`, `while` or `for`) and `else STATEMENT` put statements there. They
  need only the `[N]` numbers of plain `function-show`, not `--ids`.
- `parameter fN remove pM` drops a parameter and the argument every remaining
  caller passes. The remaining body must not use it.
- One text may edit the same block many times. Every `at N` and every statement
  number means the listing you read before the text, so nothing shifts while you
  write. Edits at the same place keep the order of the text, and a statement can
  be replaced or removed only once.
- A name declared with `let` in one `add` is visible in the later steps of the
  same function in the same text. Names are not kept after the text: a later
  text writes the `vN` that `function-show` prints.

## Write in the order you think

A text need not be written from top to bottom. Leave a `here NAME` line where
statements will go and write them later, anywhere in the same text, under
`more NAME`. `more FUNCTION` adds statements to the end of a function of the
text (before its final `return`), so you can start it, write a helper, and come
back:

```text
program
fn main  # Run.
    out int64  # Status.
    let total: int64 = 0  # Sum.
    for n in range(4):  # Number.
        here body
    here report
    return 0

more report
    print(int_to_text(total))

fn twice  # Double a number.
    in value: int64  # Value.
    out int64  # Double.
    return multiply(value, 2)

more body
    total = add(total, twice(n))

entry main
```

- The lines of `more NAME` are placed where `here NAME` is, as if written there:
  they see the variables declared above that place.
- A `more NAME` section may contain its own `here` lines. Several `more NAME`
  sections are joined in order.
- Each `here NAME` needs a `more NAME`, and each `more` needs a `here` line or a
  function of that name, so a misspelled name is reported.
- A function may call one written later in the text.
- `here` also works inside `add` and `replace` sections.

To understand code without reading it all:

```text
gubid calls PROGRAM f1000012   # the tree of functions it calls
gubid flow PROGRAM v1000024    # the lines that read or write a variable, under their conditions
```

## Handle an error

Catch what a statement block raises with `try_statement`. It adds its own
built-ins; `finally` is an optional block that always runs. `catches` needs at
least one entry, also when there is a `finally`; to only release a list or map
on every way out, declare it `owned` instead. There is no rethrow: after
handling, raise the type again, for example
`{"op": "require", "condition": {"int": 0}, "exception": 10}`.

```text
{"op": "try_statement",
 "body": [{"op": "assign", "variable": "content",
           "value": {"call": "read", "args": [{"text": "none.txt"}]}}],
 "catches": [{"type": 10, "block": [
   {"op": "assign", "variable": "content", "value": {"text": "missing\n"}}]}]}
```

In the long form, `body` and each `block` name blocks
(`{"op": "node", "as": "protected", "kind": 4}`) and the statement takes
`block` and `position`.

A catch `type` is a built-in exception ID (`6` matches any), the node of an
exception type of the program, or a library's exception type named with
`library_exception` (see "Use a library someone else built"). To know what a
call can raise, read `raises:` in `function-show`, or `raises` in
`library-info` for a library. A variable declared before the statement carries
the result out of the blocks.

## Use floating-point numbers

`float64` is a separate type (ID `128`): nothing converts to or from `int64`
without `int64_to_float64` or `float64_to_int64`. Write constants inline as
`{"float": "1.5"}` (text) and the operations by name:

| Operations (comparisons give `int64` 0 or 1) |
|---|
| `add`, `subtract`, `multiply`, `divide` `_float64` |
| `negate_float64`, `absolute_float64` |
| `less`, `equal`, `not_equal` `_float64` |
| `less_equal`, `greater`, `greater_equal` `_float64` |
| `int64_to_float64`, `float64_to_int64` |

```text
{"op": "local", "as": "limit", "type": 128, "initial": {"float": "1.5"}},
{"op": "if", "condition": {"greater_float64": [{"var": "x"}, {"var": "limit"}]},
 "then": [{"op": "return", "value": {"float64_to_int64": {"var": "x"}}}]}
```

The other inline operators, such as `{"add": ...}`, are int64 only.

A zero divisor raises `division_by_zero`; an infinite result, or a conversion
that does not fit `int64`, raises `numeric_range`.

Other operations are standard functions, declared like any other
([LibraryReference.md](LibraryReference.md)). Library 85 has square root,
rounding, trigonometry, exponential, logarithms, power, remainder and the bit
conversions; a result that is not finite raises `numeric_range`. Process
functions 13 and 14 turn a float64 into its shortest exact text and read it
back.

## Work with text

Text is UTF-8. `split` and `join` are list operations; the rest are library 3
functions on `bytes`: turn text into bytes with 3:10 and back with 3:11,
concatenate with 3:6, take the length with 3:3 and a byte with 3:4, take a part
with 3:5 `(bytes, start, length)`, test equality with 3:8 (1 or 0) and order with 3:9 (-1, 0 or 1).

For everyday text work, build [libraries/text.gub](../libraries/text.gub)
(written in GUBID) with `--name text`; positions and sizes are UTF-8 bytes:

| Operation | Function |
|---|---|
| 1 | `join(first, second) -> text` |
| 2 | `equals(first, second) -> int64` 1 or 0 |
| 3 | `length(text) -> int64` |
| 4 | `part(text, start, count) -> text` |
| 5 | `find(text, wanted, from) -> int64` position, or -1 |
| 6 | `trim(text) -> text` without surrounding spaces, tabs and line ends |
| 7, 8 | `lower(text)`, `upper(text)` ASCII letters only |
| 9 | `replace(text, old, new) -> text` every occurrence |
| 10 | `number(text) -> float64`, spaces around allowed |
| 11 | `whole(text) -> int64`, spaces around allowed |
| 12 | `fixed(number float64, decimals) -> text`, for example `2.50` |
| 13 | `read(path) -> text` whole file: UTF-8, or else Windows-1252 (covers Latin-1), without a byte order mark |
| 14 | `write_latin1(path, text) -> int64` create or replace a file in Windows-1252 |
| 15 | `cents(text) -> int64` an amount such as `12.5` in hundredths, exactly (`1250`) |
| 16 | `money(cents int64) -> text`, for example `-0.05` |

For money, keep hundredths in `int64` (`cents`, `money`), not float64.
`cents` accepts an optional `-`, digits, and at most two decimals after a point,
with spaces around; anything else raises `numeric_range`.

`part` and `replace` with an empty `old` raise `bounds`; a part that cuts a
character raises `invalid_utf8`; `number`, `whole` and `write_latin1` (a
character Windows-1252 does not have) raise `numeric_range`. `join` takes two
texts; to join many pieces, push them into a list and use the list's `join`
with the separator `""`. Without this library, `standard_function` 2:1 reads a
UTF-8 file and 2:3 `(path, text)` writes one, creating it when it is missing.

## Write a command-line program

An executable program starts at its entry function, which takes no arguments and
returns `int64`: `{"op": "entry", "node": "main"}`. Check such a batch with
`"profile": "executable", "semantic": true` and build it with
`gubid build PROGRAM --name NEW-NAME`.

Arguments, standard streams and decimal numbers are the `process` library (84),
imported with `standard_function`:

| Operation | Function |
|---|---|
| 1 | `() -> int64` number of arguments after the program name |
| 2 | `(int64) -> text` argument at a zero-based index |
| 3, 4 | `(text) -> int64` write to standard output / standard error |
| 5 | `() -> text` all of standard input |
| 6 | `(int64) -> text` decimal form of a number |
| 7 | `(text) -> int64` number read from decimal text |
| 17 | `() -> text` next line of standard input, with its `\n`; empty text at the end of input |
| 18 | `(int64) -> int64` full-screen mode on (1) or off (0); returns 1 when input is a terminal |
| 19 | `() -> text` one key press; empty text at the end of input |
| 20 | `(int64) -> int64` rows (0) or columns (1) of the terminal, 24 or 80 without one |
| 21 | `(text) -> int64` start a program, its name and arguments one per line; returns a handle |
| 22 | `(text, int64) -> int64` send a text to the program's standard input |
| 23 | `(int64) -> text` next line the program writes, with its `\n`; empty text at the end |
| 24 | `(int64) -> int64` close its input, wait for it and return its exit status |

Operations 21 to 24 keep a program running and exchange lines with it; 8 and 11
only run one to its end. No shell is used, and the program's error output is
this program's. Make the other program flush each line it writes, or 23 waits
for ever; a handle belongs to the thread that started the program.

In full-screen mode each key is read at once and not echoed, and the program
draws on the terminal's second screen; the previous screen returns with 18 (0),
at exit and on Ctrl-C. A key is the character typed or one of the names `up`,
`down`, `left`, `right`, `home`, `end`, `page_up`, `page_down`, `delete`,
`backspace`, `enter`, `tab`, `escape`, `ctrl-a` to `ctrl-z`, `unknown`. Draw
with ANSI escape sequences written with 3. Piped input is decoded the same way,
so a full-screen program can be tested with a file of keys.

An interactive program writes its prompt with 3, reads with 17 until the text
is empty, and drops the last byte (`\n`) of a line with 3:5. A line without one
can only be the last of a piped input.

Without this library the program prints the value its entry returns. A program
that imports it writes its own output, and the value returned is its exit
status (0 to 255). An uncaught exception exits 1 and prints its ID, its name,
the call that failed and the functions it left, innermost first:

```text
GUBID error: exception 16 (bounds) at list_get in function 1000000, called from 1000053
GUBID error: exception 9 (not found) at library 7210 operation 9 in function 1000000
```

The failed call is a library operation, by the numbers of the tables in this
guide, or a built-in such as `add` or `list_get`. It is absent when the
innermost function raised the exception itself (`raise`, `require`). The other
numbers are function nodes: the `graph-apply` result maps each `as` name to
its node, and `function-show DIR 1000000` renders one. At most eight are listed,
and an exception raised inside a `spawn` task lists the functions from its
`wait`.
Text is UTF-8 and streams are written without newline translation.

## Use a library someone else built

A compiled GUBID library is its `.library.json` manifest, the files it names and
the intentions compiled into it. `library-build` writes the manifest to
`build/compiled-data/NAME.library.json`; it names the library file and standard
library files by paths inside that `build` folder, so copy the whole `build`
folder to hand a library over. No source database is needed.

```text
gubid library-info PATH/NAME.library.json
gubid build PROGRAM --name NEW-NAME --library PATH/NAME.library.json
```

`library-info` lists each export with its intention, parameter and result types,
and in `raises` the errors it can raise. A record type is shown as
`{"aggregate": [field types], "names": [field names]}`.
In a batch, `{"op": "library_function", "as": "name", "manifest":
"PATH/NAME.library.json", "external_id": 1}` imports one export with the
publisher's intentions; call it like any function (`{"call": "name",
"args": [...]}`). The path is relative to the current folder. Give `--library`
to `build` (or `library-build`) for each library the program imports;
`library-build --link static|shared` must use the same kind for a library and
the libraries it imports. Only use libraries you trust: their code runs inside
your program.

`library-info` also lists `exceptions`: each exception type the library
publishes, with its node `id` in that manifest, its parent and its intention.
`{"op": "library_exception", "as": "short", "manifest":
"PATH/NAME.library.json", "id": 1000001}` names one; use `"short"` wherever an
exception type is expected (`catches`, `require`, `throw`, or the `parent` of
your own type). Catching a type also catches its subtypes. A library that
passes on another library's type lists it with its own `id`, so take the `id`
from the manifest named in the operation. The compiler written in GUBID
(`gubid`) provides this; the Python reference compiler refuses exception types
in libraries. A library with its own exception types needs a library ID below
2147483648, because a caller receives them as `library ID * 2^32 + node ID`.

A record in an imported signature becomes a record type of the program; a
library record with the same field names and types reuses the type already
there. To build or read such records, name the types in the operation:

```text
{"op":"library_function","as":"pack","manifest":"build/compiled-data/shop.library.json",
 "external_id":1,"result_type_as":"box"}
{"op":"library_function","as":"units","manifest":"build/compiled-data/shop.library.json",
 "external_id":2,"parameter_types_as":["box"]}
```

`parameter_types_as` has one name or `null` for each parameter. The name is then
a record type, each field is `box.FIELD` (usable as the `index` of
`aggregate_get`), and the type of a record field is `box.FIELD:type`. A library
with record exports that was built by an earlier `gubid` must be built again.

Lists and maps also cross library boundaries, with any elements a list or map may
hold except variants.
`result_type_as` and `parameter_types_as` name their types the same way: the
name is the list or map type. When a list's element is a record, list or map,
`NAME:element` is its type (for a map's value, `NAME:value`), and
`NAME:element.FIELD` is a field of a record element. Nothing
is copied: the library receives the same list or map as the caller, and its
changes are seen on both sides. Either side may release it, once. By convention a
returned list or map belongs to the caller and an argument stays the caller's;
a function that behaves otherwise must say so in its intention. A library with
list or map signatures has its own ABI name, so an older compiler refuses it.

```text
{"op":"library_function","as":"make","manifest":"build/compiled-data/shop.library.json",
 "external_id":1,"result_type_as":"words"}
```

Function values cross too, as parameters, results, record fields and list or map
elements, so a library can take callbacks. A closure stays usable on the other
side and is released like any other function value. An error raised by a
callback propagates through the library to the caller. The list of exceptions
`library-info` shows for a function covers only the library's own code; those of
a callback are the caller's. Name the imported function type with
`parameter_types_as` or `result_type_as` and use that name in `function_value`:
a function type declared by the program in the same batch is a different type.

```text
{"op":"library_function","as":"apply","manifest":"build/compiled-data/shop.library.json",
 "external_id":1,"parameter_types_as":["unary",null]}
{"op":"function_value","as":"twice_value","function":"twice","type":"unary"}
```

Limits: variants cannot cross, alone or in a list or map. Only the compiler
written in GUBID (`gubid`) passes lists, maps and function values.

## Write an interactive command line

The command-line library, written in GUBID, reads and splits what the user types
and aligns output. Build it once, from its text
[libraries/cli.gub](../libraries/cli.gub):

```text
gubid store-init cli-source
gubid text-apply cli-source libraries/cli.gub
gubid library-build cli-source --name cli
```

Then import what the program needs and give the manifest to `build`:

```text
{"op":"library_function","as":"command","manifest":"build/compiled-data/cli.library.json","external_id":1}
gubid build PROGRAM --name NEW-NAME --library build/compiled-data/cli.library.json
```

| ID | Function | Result |
|---|---|---|
| 1 | `command(prompt)` | the line typed after the prompt; `quit` at the end of input |
| 2 | `ask(question)` | the answer; empty text at the end of input |
| 3 | `word_count(line)` | the number of words |
| 4 | `word(line, index)` | one word from 0, or empty text |
| 5 | `option(line, name)` | the value given as `name=value`, `--name=value`, `--name value` or `-n value`, or empty text |
| 6 | `table(rows)` | rows (newlines) of cells (tabs) aligned in columns |
| 7 | `flag(line, name)` | 1 when the option is present, with or without a value, else 0 |
| 8 | `arguments_line()` | the program's arguments as such a line, for `option`, `flag` and `word` |

For the options a program was started with, call `arguments_line` once and read
the line: `option(line, "input")`. It quotes an argument that is empty or has
spaces, and raises `bounds` for one that contains a double quote; read such an
argument with process function 2.

`-n value` is for one-letter names. The last occurrence wins. A following word
is the value unless it starts with `-` and is not a number such as `-5`. These
spellings are still words for `word` and `word_count`, so put positional words
first.

Words are separated by spaces or tabs; double quotes keep spaces in a word, as
in `name="John Smith"`. The program decides what each command does: loop while
the command is not `quit`, and compare `word(line, 0)` with the command names
using bytes operation `8` (`equals`), or keep a map from name to function.

## Download from the internet and call web services

The HTTP library, written in GUBID, calls `libcurl`. Building it, or a program
that imports it, needs the `libcurl` development files: `libcurl4-openssl-dev`
on Debian and Ubuntu, `mingw-w64-ucrt-x86_64-curl` in MSYS2; macOS has them.
Build it from [libraries/http.gub](../libraries/http.gub) as the command-line
library above (`--name http`).

| ID | Function | Result |
|---|---|---|
| 1 | `download(url, path)` | 0; writes the answer to the file, replacing it |
| 2 | `read_text(path)` | the whole UTF-8 file |
| 3 | `get(url)` | the answer as text |
| 4 | `send(method, url, headers, body)` | an answer (text) to read with 5 to 7 |
| 5 | `status(answer)` | the status, such as `200` or `404` |
| 6 | `header(answer, name)` | a response header, in any case; empty when absent |
| 7 | `body(answer)` | the body of the answer |
| 8 | `post(url, content_type, body)` | the body answered to a POST |
| 9 | `read_any(path)` | the file as text, UTF-8 or else Windows-1252 (covers Latin-1), without a byte order mark |
| 10 | `get_any(url)` | the answer of `get`, decoded the same way |

`method` is `GET`, `POST`, `PUT`, `PATCH`, `DELETE` or `HEAD`; `headers` is
lines such as `Accept: text/csv` separated by newlines, or empty; an empty
`body` sends none. Redirects are followed. A network error or a file that cannot
be written raises `other_io` (`12`). An HTTP error status raises it for
`download`, `get` and `post`, not for `send`: test `status`. A failed
`download` may leave a partial file. `get`, `get_any`, `send` and `post` need a
writable current folder, and answers must be text without NUL, in UTF-8 except
for `get_any` (use `download` for binary files). On Windows, give `download` an
ASCII path.

## Run work on other threads

A task runs one `function(text) -> text` on its own thread. Tasks and channels
are built in: each operation is one `task` operation, used as an expression or,
with `block` and `position`, as a statement. Ensure builtin `5` (text).

```text
{"op":"function_type","as":"job","parameters":[5],"result":5,"intention":"Work of a task."}
{"op":"function_value","as":"fetch_value","function":"fetch","type":"job"}
{"op":"task","as":"started","do":"start","args":["fetch_value",{"text":"a.csv"}]}
{"op":"local","as":"first","type":1,"initial":"started","block":"body","position":0,"intention":"Task."}
{"op":"task","as":"got","do":"wait","args":[{"var":"first"}]}
```

| `do` | `args` | Value |
|------|--------|-------|
| `start` | a `function_value` node, input text | a task (integer); the function runs on a new thread |
| `wait` | task | the function's text; raises here what the function raised |
| `channel` | none | a new channel (integer), a queue of texts without limit |
| `send` | channel, text | 0; `bounds` when the channel is closed |
| `receive` | channel | the oldest text, waiting for one; `bounds` when closed and empty |
| `close` | channel | 0; no more texts can be sent |
| `pending` | channel | number of texts not yet received |

- The first argument of `start` is the `function_value` node itself, not a
  variable holding one. The function may read numbers, texts, bytes and records
  or variants of them from around it; it gets copies made at the start. Reading a
  list, map or function value is refused when the program is built.
- Channel numbers are integers, so a task reads them like any number. Tasks share
  nothing else: exchange texts.
- Wait for a task once; waiting again, or for an unknown task, raises `bounds`.
  When the program ends, every channel is closed and the tasks not waited for are
  waited for, so a task blocked in `receive` gets `bounds`.
- Handles of the number, file and map libraries, lists and maps belong to the
  thread that made them; another thread cannot use them. Memory that library
  operations allocate in a task stays until the program ends.
- Tasks and channels belong to one compiled program or library.
- Nothing detects a deadlock, such as two tasks each waiting to receive from the
  other.

Examples: [tests/cases/tasks.json](../tests/cases/tasks.json).

## Read and write JSON

The JSON library, written in GUBID, reads and writes strict JSON (RFC 8259) and
needs no C library. Its source is a database export,
[libraries/json.json](../gubid/data/tools/json.json), so import it (this creates
the database) instead of applying it:

```text
gubid import json-source libraries/json.json
gubid library-build json-source --name json
```

Then import the functions and give `build/compiled-data/json.library.json` to
`build --library`. A `document` is a handle from `json_parse` or `json_create`;
release it with `json_free`. A `node` is an integer inside a document; 0 means
none. Kinds are 0 null, 1 false, 2 true, 3 number, 4 string, 5 array, 6 object.
Names and texts are `bytes` (convert with 3:10 and 3:11).

| ID | Function | Result |
|---|---|---|
| 1 | `json_parse(bytes)` | a document; check `json_error` before using it |
| 2, 3, 4 | `json_error(document)`, `json_error_line(document)`, `json_error_column(document)` | 0 when parsing succeeded, else the reason, line and byte column |
| 27 | `json_error_message(document) -> bytes` | the reason in English |
| 5, 6 | `json_create()`, `json_free(document)` | an empty document; release |
| 7, 8 | `json_root(document)`, `json_set_root(document, node)` | the root node; make a detached node the root |
| 9, 10 | `json_kind(document, node)`, `json_size(document, node)` | kind; number of elements or members |
| 11, 12 | `json_first(document, node)`, `json_next(document, node)` | first element or member; the one after `node`; 0 at the end |
| 13, 14 | `json_element(document, node, index)`, `json_member(document, node, name)` | a node, or 0 |
| 15, 16 | `json_key(document, node)`, `json_text(document, node)` | `bytes`: a member's name; the text of a string or number |
| 17, 18 | `json_is_int(document, node)`, `json_int(document, node)` | whether it is an int64; its value |
| 28 | `json_float(document, node) -> float64` | the number |
| 19 | `json_new(document, kind)` | a new detached node (a number is 0) |
| 20 | `json_set_string(document, node, bytes)` | make it a string |
| 21, 29 | `json_set_int(document, node, int64)`, `json_set_float(document, node, float64)` | make it a number |
| 22 | `json_set_kind(document, node, kind)` | make it null, false, true, an empty array or object |
| 23, 24 | `json_append(document, array, node)`, `json_put(document, object, name, node)` | add a detached node |
| 25 | `json_remove(document, parent, child)` | detach it |
| 26 | `json_write(document, node, indent) -> bytes` | JSON text; indent -1 is compact |

A repeated member name keeps the last value. Numbers keep their text, so they
are written back unchanged; `json_int` and `json_float` raise `numeric_range`
for another kind of value or a number that does not fit. A wrong node, or a node
that is already attached, raises `bounds`. [applications/json_report.gub](../applications/json_report.gub)
is a complete program that reads an array of orders and prints a JSON summary.

## Read CSV and work with tables

The table library, written in GUBID, needs no C library. Build it from
[libraries/table.gub](../libraries/table.gub) as the command-line library
above (`--name table`). A table is text: rows end with a newline, cells are
separated by tabs, and the first row names the columns, so `table(rows)` of the
command-line library displays it as it is.

| ID | Function | Result |
|---|---|---|
| 1 | `from_csv(csv, separator)` | the table of CSV text |
| 2 | `rows(table)` | the number of rows, names excluded |
| 3 | `columns(table)` | the column names joined by `,` |
| 4 | `cell(table, row, column)` | one cell; rows count from 0 |
| 5 | `select(table, columns)` | the columns listed as `"a,b"` |
| 6 | `filter(table, column, operator, value)` | the rows that match |
| 7 | `sort(table, column)` | the rows in ascending order |
| 8 | `head(table, count)` | the first rows |
| 9 | `cross_join(left, right)` | every left row joined to every right row |
| 10 | `summarize(table, column, by)` | count, sum, mean, min and max of a column |
| 11 | `to_csv(table)` | the table as comma-separated CSV, quoted where needed |
| 12 | `compute(table, name, left, operator, right)` | the table with one more column, `left operator right` |
| 13 | `join_on(left, right, column)` | the rows of both tables that share a value of `column` |
| 14 | `sort_by(table, columns)` | the rows ordered by `"a,-b"`; `-` sorts that column descending |
| 15 | `distinct(table, columns)` | the first row of each distinct value of the columns, or of whole rows when empty |
| 16 | `group_by(table, columns, aggregates)` | one row per group, with the grouping columns and one column per aggregate |
| 17 | `left_join(left, right, column)` | like `join_on`, but every left row is kept |
| 18 | `rename(table, column, name)` | the table with a column renamed |
| 19 | `drop(table, columns)` | the table without the columns listed |
| 20 | `slice_rows(table, start, count)` | `count` rows from row `start` |
| 21 | `stack_tables(first, second)` | the rows of both tables, cells matched by column name |

`aggregates` lists `count` and `count:column`, `sum:column`, `mean:column`,
`min:column` or `max:column`, separated by commas; the result columns are named
`count`, `sum_column` and so on. `count` alone counts rows; the others count
only cells that are numbers. An empty `columns` makes one group of all rows.

`left_join` leaves the right cells empty when a left row has no match.
`stack_tables` keeps the columns of `first`; a column that `second` lacks is
left empty, and a column of `second` that `first` lacks raises `not_found`.
`rename` raises `already_exists` when the new name is used by another column.
`sort_by` puts numbers before texts, so a descending column starts with texts.

`compute` takes a column name or a number for `left` and `right`, and `+`, `-`,
`*` or `/`. The new cell is float64 text, or empty when either side is not a
number and for a division by zero. A name already used raises `already_exists`
(`11`).

`join_on` compares the texts of the column, which both tables must have, and
keeps it once. Rows come in left table order, then right table order; a row
whose key is empty or has no match is left out. Other right column names already
used on the left get `_2`.

`summarize` gives one row for the whole table when `by` is empty, else one row
for each value of the `by` column, in order of first appearance. Only cells that
are numbers are counted; without any, mean, min and max are empty. Sum, mean,
min and max are float64 text, such as `10.0`.

`from_csv` takes a one-byte separator, or an empty one to take the most frequent
of tab, `;` and `,` outside quotes on the first non-blank line (ties in that
order, so `price;city, area` is split on `;`). It honors double quotes and doubled quotes,
skips a leading byte order mark and blank lines, and pads or cuts each row to the
number of names; a tab or newline inside a field becomes a space. The `filter` operators are `=`, `!=`,
`<`, `<=`, `>`, `>=` and `contains`; two numbers are compared by value, two
texts as bytes, and `<`, `<=`, `>`, `>=` never match a number against a text
(so `qty > 9` skips empty cells). `sort` keeps equal rows in order and puts
numbers before other texts. `cross_join` adds `_2` to a right column name
already used on the left.

An unknown column or operator raises `not_found` (`10`); a row that does not
exist or a longer separator raises `bounds` (`16`). A comma cannot be part of a
name given to `select`.

## Tables and JSON

[libraries/table_json.gub](../libraries/table_json.gub) is a library written
in GUBID that uses the JSON library. Build the JSON library first, then give its
manifest to the build of this one and both manifests to the program:

```text
gubid store-init table_json-source
gubid text-apply table_json-source libraries/table_json.gub
gubid library-build table_json-source --name table_json --library build/compiled-data/json.library.json
```

| ID | Function | Result |
|---|---|---|
| 1 | `from_json(text)` | the table of a JSON array of objects, or of one object |
| 2 | `to_json(table)` | a JSON array with one object per row |
| 3 | `is_table_json(text)` | 1 when the text is a JSON array or object |

Columns are the member names in the order first seen. `null` and missing members
are empty cells; arrays and objects stay as compact JSON; tabs and newlines in
texts and names become spaces. Text that is not such JSON raises
`invalid_argument` (`16`). `to_json` writes a cell that reads as a number, or
`true` or `false`, without quotes, an empty cell as `null` and any other cell as
a string.

## Dates and times

Build [libraries/dates.gub](../libraries/dates.gub) with `--name dates`. All
three kinds are `int64`, so compare them with `less` and `equal`, and keep in a
name which kind a value is: the compiler does not.

| Kind | Meaning |
|---|---|
| date | days since 1970-01-01; add days with `add` |
| datetime | microseconds on a calendar with no time zone |
| timestamp | microseconds since 1970-01-01 UTC |

| Operation | Function |
|---|---|
| 1 | `date_of_parts(year, month, day) -> date` |
| 2, 3, 4 | `year_of(date)`, `month_of(date)`, `day_of(date)` |
| 5 | `weekday_of(date)`: 1 Monday to 7 Sunday |
| 6 | `add_months(date, months)`: January 31 plus one month is the end of February |
| 7, 8 | `parse_date(text)`, `format_date(date)`: `2024-03-05` |
| 9 | `datetime_of_parts(date, hour, minute, second, microsecond)` |
| 10, 11 | `date_of(datetime)`, `time_of(datetime)`: microseconds after midnight |
| 12, 13 | `parse_datetime(text)`, `format_datetime(datetime)`: `2024-03-05T14:30:00` |
| 14 | `parse_timestamp(text)`: `2024-03-05T14:30:00+02:00` or ending in `Z` |
| 15 | `format_timestamp(timestamp, offset)`: offset from UTC in minutes |
| 16 | `now() -> timestamp`, to the second |
| 17 | `kind_of(text) -> int64`: 1 date, 2 datetime, 3 timestamp, 0 none |

Parsing accepts a space or `T` before the time, optional seconds and up to six
decimals. Years run from 1 to 9999. Text or parts that are no date raise
`numeric_range` (18). To read a timestamp in the calendar of an offset, add
`offset * 60000000` and use it as a datetime.

### Time zones

Named zones such as `Europe/Paris`, with summer time and history. A zone is a
`bytes` value: load it once and pass it around.

| Operation | Function |
|---|---|
| 18 | `load_zone(name) -> zone` |
| 19 | `zone_offset(zone, timestamp) -> int64`: seconds ahead of UTC |
| 20 | `to_local(zone, timestamp) -> datetime` |
| 21 | `from_local(zone, datetime) -> timestamp` |
| 22 | `zone_abbreviation(zone, timestamp) -> text`, such as `CEST` |
| 23 | `format_in_zone(zone, timestamp) -> text`: `2024-07-01T12:00:00+02:00` |

`from_local` gives the first instant for a time the clocks show twice, and uses
the offset before the change for a time they skip. `format_in_zone` writes the
offset in whole minutes (only old local mean times have seconds); the text
still means the same instant.

`load_zone` reads compiled zone files. When the variable `TZDIR` is set it reads
only that folder. Otherwise it looks for `zoneinfo/` beside the program, then
two folders above it (the release folder, for a program in
`build/test-versions`), then in `/usr/share/zoneinfo` and the other system
folders, then in MSYS2 (`C:\msys64\ucrt64\share\zoneinfo`). Linux and macOS
have these files. The Windows release of GUBID ships them in `zoneinfo/`; to give
a Windows program to someone else, put that folder beside it. An unknown name
raises `not_found` (10), a name with `..`, `:`, `\` or a leading `/` raises
`invalid_path` (14), and a file that is no zone raises `binary_format` (17).

## Typed data frames

[libraries/frame.gub](../libraries/frame.gub) holds a table whose columns have
a type, for data analysis (the `table` library keeps text only). It needs the
`dates` library:

```
gubid store-init dates-source
gubid text-apply dates-source libraries/dates.gub --brief
gubid library-build dates-source --name dates
gubid store-init frame-source
gubid text-apply frame-source libraries/frame.gub --brief
gubid library-build frame-source --name frame --library build/compiled-data/dates.library.json
```

Build your program with both `--library` manifests. Import `read_csv` with
`"result_type_as":"frame"`, so that your program can name the type of a frame.
Name a list parameter the same way, for example
`"parameter_types_as":[null,"names"]` on `select` or `distinct` (`pivot` takes
`[null,"names",null,null,null]`), and make your lists with that
name.

Column kinds are 1 text, 2 integer, 3 number (`float64`), 4 date, 5 datetime and
6 timestamp. `read_csv` gives each column the narrowest kind that fits all its
cells; empty cells are missing. Numbers with a needless leading zero (`007`) and
integers of more than 18 characters stay text, as does a column with no value at
all (a header-only file, for example). Rows are
numbered from 0.

| Operation | Function |
|---|---|
| 1 | `read_csv(text, separator, decimal, order) -> frame`: separator `""` finds `;`, tab or comma; decimal `.` or `,`; order `ymd` or `dmy` for `31/01/2024` |
| 2 | `write_csv(frame, separator, decimal, order) -> text` |
| 3 | `rows(frame)` |
| 4 | `column_names(frame) -> list<text>` |
| 5 | `kind_of_column(frame, name)` |
| 6 | `cell_text(frame, name, row) -> text` |
| 7 | `is_missing(frame, name, row)` |
| 8 | `get_int(frame, name, row)`: integers, and the value of a date or time |
| 9 | `get_number(frame, name, row) -> float64`: integer or number columns |
| 10 | `with_texts(frame, name, list<text>)`: `""` is missing |
| 11 | `with_ints(frame, name, kind, list<int64>)`: kind 2, 4, 5 or 6 |
| 12 | `with_numbers(frame, name, list<float64>)` |
| 13, 14 | `select(frame, names)`, `rename(frame, old, new)` |
| 15 | `filter(frame, name, operator, value)`: `== != < <= > >=`, `contains` (text), `missing`, `present`; the value is text with a decimal point and ISO dates |
| 16 | `sort(frame, names)`: a name with `-` in front sorts downwards; missing values come last |
| 17 | `slice_rows(frame, start, count)` |
| 18 | `take(frame, list<int64>)`: rows in that order, `-1` gives a row of missing cells |
| 19 | `group_by(frame, keys, wanted)`: wanted holds `count`, `count:C`, `sum:C`, `mean:C`, `min:C`, `max:C`, `first:C`; the columns are named `sum_C` and so on |
| 20 | `join(left, right, keys, how)`: `inner`, `left` or `outer` (unmatched rows of `right` come last); a repeated name from the right gets `_2` |
| 21 | `concat_rows(first, second)` |
| 22 | `to_table(frame) -> text`: the text form of the `table` library |
| 23 | `release(frame)` |
| 24 | `with_missing(frame, name, list<int64>)`: the cells of those rows lose their value |
| 25 | `move_columns(frame, other)`: moves the columns of `other` to the end of `frame` and releases `other`; no cell is copied |
| 26 | `compute(frame, name, left, operator, right)`: adds or replaces `name` with `+ - * /` of a column and a column or number (`"2"`, `"1.5"`). Two integers give an integer, except with `/`; a date minus a date of the same kind is an integer (days for dates), and a date plus or minus an integer keeps its kind. A missing cell or division by zero gives a missing cell |
| 27 | `convert(frame, name, kind)`: changes the kind of a column, through the text of each cell (decimal point, ISO dates); a number becomes an integer only when whole |
| 28 | `fill_missing(frame, name, value)`: the value is text with a decimal point and ISO dates |
| 29 | `distinct(frame, names)`: the first row of each combination of these columns; no names means all columns |
| 30 | `date_part(frame, name, new, part)`: `year`, `month`, `day`, `weekday` (1 Monday to 7), `hour`, `minute` or `second` of a date or time column |
| 31 | `round_to(frame, name, digits)`: a number column rounded half away from zero to 0 to 12 decimals; integers stay as they are |
| 32 | `format_to(frame, name, digits)`: the column as text with that many decimals, such as `12.50` |
| 33 | `describe(frame)`: for each integer and number column, `column, count, missing, mean, std, min, median, max` (`std` is the sample one, missing below two values) |
| 34 | `pivot(frame, index, column, values, how)`: one row for each combination of `index` and one column for each value of `column`, holding `count`, `sum`, `mean`, `min`, `max` or `first` of `values` |

Every operation except 23 and 25 returns a new frame and leaves the given ones
unchanged, so release each one. `filter` drops missing cells unless it asks for
them. The `sum` of no values is 0; the `mean`, `min`, `max` or `first` of no
values is missing. An unknown column or operator raises `not_found` (10), a kind that does
not fit and an unclosed quote raise `bounds` (16), and a name already used
raises `already_exists` (11). For other computations, read the values with
`get_int` or `get_number`, fill a list and add it with `with_ints` or
`with_numbers`.

To save a frame with its kinds and missing cells, build
[libraries/frame_pack.gub](../libraries/frame_pack.gub) with
`--name frame_pack` and the manifests of `frame`, `pack` and `dates`, and give
all four manifests to your program. Operation 1 is `to_bytes(frame) -> bytes`
and operation 2 is `from_bytes(bytes) -> frame`; bytes that are no frame raise
`binary_format` (17). Write the bytes to a file with library 6.

## Save values as bytes

Build [libraries/pack.gub](../libraries/pack.gub) with `--name pack`. It
writes a tree of nulls, booleans, integers, floats, texts, bytes, lists and
maps with text keys into one `bytes` value and reads it back, like a small
binary JSON. Reading checks all the data first and never crashes on damaged
input. Write the result to a file with library 6.

| Operation | Function |
|---|---|
| 1 | `pack_start()` a writer handle |
| 2-7 | `pack_null(w)`, `pack_bool(w, 0 or 1)`, `pack_int(w, n)`, `pack_float(w, x)`, `pack_text(w, t)`, `pack_bytes(w, b)` |
| 8, 9 | `pack_list(w, count)`, `pack_map(w, count)`: the next `count` values are the items (for a map, `count` pairs of a text key and a value) |
| 10 | `pack_finish(w) -> bytes` releases the writer; an incomplete list or map raises `binary_format` |
| 11 | `unpack_start(data) -> reader`; damaged data raises `binary_format` (17) |
| 12 | `next_kind(r)`: 0 end, 1 null, 2 bool, 3 int, 4 float, 5 text, 6 bytes, 7 list, 8 map |
| 13-18 | `unpack_null`, `unpack_bool`, `unpack_int`, `unpack_float`, `unpack_text`, `unpack_bytes`; another kind raises `binary_format` |
| 19, 20 | `unpack_list(r)`, `unpack_map(r)` return the count; then read the items |
| 21, 22 | `unpack_skip(r)` skips one whole value, `unpack_finish(r)` releases the reader |

A library that collects output in a byte buffer (library 6 operations 10-20)
can turn a range of it into `bytes` with 6:29 `(buffer, start, count)`. Every
`bytes` value an operation creates is kept until its thread or program ends, so
collect many small pieces in a byte buffer instead of concatenating them one by
one.

## Compute with numerical arrays

The array library, written in GUBID, needs no C library. Build it from
[libraries/array.gub](../libraries/array.gub) as the command-line library
above (`--name array`). An array is an int64 handle on a fixed number of
float64 elements; positions count from 0.

| ID | Function | Result |
|---|---|---|
| 1 | `array(count)` | a new array of zeros |
| 2 | `length_of(a)` | the number of elements |
| 3 | `get_at(a, index)` | one element |
| 4 | `set_at(a, index, value)` | changes one element |
| 5 | `release(a)` | frees the array |
| 6 | `range(start, step, count)` | `start`, `start + step`, ... |
| 7 | `from_text(text, separator)` | the numbers of a text; an empty piece is missing, an empty text has no elements, a piece that is not a number raises `numeric_range` (`18`) |
| 8 | `to_text(a, separator)` | the numbers in their shortest exact form; missing ones are empty |
| 9–12 | `add_arrays`, `subtract_arrays`, `multiply_arrays`, `divide_arrays` `(a, b)` | element by element |
| 13–14 | `add_number`, `multiply_number` `(a, number)` | the number applied to every element |
| 15–18 | `sum`, `mean`, `minimum`, `maximum` `(a)` | one number |
| 19 | `dot(a, b)` | the sum of the element products |
| 20 | `deviation(a)` | the population standard deviation |
| 21 | `cumulative_sum(a)` | running totals |
| 22 | `slice(a, start, count)` | a copy of consecutive elements |
| 23 | `sorted(a)` | a copy in ascending order |
| 24 | `mask(a, operator, number)` | 1 where `element operator number` is true, else 0 (`=`, `!=`, `<`, `<=`, `>`, `>=`) |
| 25 | `select(a, mask)` | the elements where the mask is not 0 |
| 26 | `apply(a, name)` | `negate`, `abs`, `sqrt`, `exp`, `log`, `floor`, `ceiling` or `round` on every element |
| 27 | `column(table, name)` | a column of a table of the table library; cells that are not numbers are missing |
| 28 | `add_column(table, name, a)` | the table with one more column; missing elements are empty cells |
| 29 | `present(a)` | 1 where the element is not missing, else 0 |
| 30–31 | `variance(a)`, `median(a)` | population variance; middle value |
| 32 | `quantile(a, part)` | the value below which the fraction `part` (0 to 1) lies, interpolated between neighbours |
| 33–34 | `arg_min(a)`, `arg_max(a)` | position of the first smallest or largest element |
| 35 | `reversed(a)` | a copy in the opposite order |
| 36 | `concat_arrays(a, b)` | the elements of `a`, then those of `b` |
| 37 | `differences(a)` | each element minus the one before (one element fewer) |
| 38 | `cumulative_product(a)` | running products |
| 39 | `unique(a)` | the distinct numbers, ascending |
| 40 | `correlation(a, b)` | Pearson correlation of the positions where both have a number |
| 41 | `transpose(a, columns)` | the matrix with rows and columns exchanged |
| 42 | `matrix_multiply(a, b, inner)` | matrix product; `inner` is the columns of `a` and rows of `b` |
| 43 | `identity(size)` | the identity matrix |
| 44 | `solve(matrix, right)` | `x` such that `matrix * x = right`, for a square matrix |
| 45 | `column_sums(a, columns)` | one sum for each column, skipping missing elements |

A matrix is an array holding its rows one after the other: with 2 columns,
`from_text("1,2,3,4", ",")` is the rows 1 2 and 3 4. A length that does not fit
the columns raises `bounds` (`16`), a missing element in `matrix_multiply` or
`solve` raises `numeric_range` (`18`), and a matrix that `solve` cannot solve
(singular) raises `division_by_zero`, as `correlation` does when a column never
changes.

An element can be missing, like an empty cell. Element-by-element operations
keep it missing, `sum`, `mean`, `minimum`, `maximum`, `dot` and `deviation` skip
it, `mask` gives 0 for it, `sorted` puts it last and `get_at` raises
`numeric_range` (`18`). `select(a, present(a))` removes the missing elements.
So a new column is, for example,
`add_column(table, "total", multiply_arrays(column(table, "price"), column(table, "qty")))`.

Every function that returns an array makes a new one; release it when it is no
longer used. A position outside the array, two arrays of different lengths, or
a column of the wrong length raises `bounds` (`16`), as do `mean`, `minimum` and
`maximum` without any number. An unknown column, operator or function name
raises `not_found` (`10`), an existing column name `already_exists` (`11`), and
`sqrt` or `log` outside their domain raise as the float64 functions do.

## Write a full-screen program

[libraries/screen.gub](../libraries/screen.gub) is written in GUBID on the
terminal operations of `process`; it needs no C library. Build it with
`--name screen`. Import its operations with `library_function`:

| Operation | Function |
|---|---|
| 1 | `open() -> int64` start full-screen mode; 1 when a person is at the keyboard |
| 2 | `close() -> int64` show the previous screen again |
| 3 | `clear() -> int64` |
| 4 | `put(row, column, text) -> int64` write at a position, both from 0 |
| 5 | `styled(text, style) -> text` `bold`, `dim`, `underline`, `reverse`, `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white` |
| 6 | `key() -> text` one key press, named as for `process` 19 |
| 7, 8 | `rows()`, `columns() -> int64` size of the terminal |
| 9 | `menu(title, items) -> int64` pick one of the newline-separated items with the arrows; its position from 0, or -1 |
| 10 | `view(text, header_lines) -> int64` scroll through lines; the first `header_lines` stay at the top |

Call 3 to 10 between `open` and `close`. `menu` and `view` replace control
characters in what they show, so text from a file or the network is safe there;
`put` writes its text as it is. Positions count characters, so a wide character
(such as a Chinese one) takes more room than counted.
`view(align(table), 1)` with `align` of the command-line library is a table
viewer. A test drives a program by piping the keys into it; a script has no
terminal, so `open` returns 0 and a program can print its result instead.

## Open windows

[libraries/window.gub](../libraries/window.gub) is written in GUBID; build it
with `--name window`. It calls the Tcl C library and loads Tk when a window
opens, so both the computer that builds and the one that runs the program need
Tcl/Tk 8.6:

- Debian or Ubuntu: `apt install tcl-dev tk`
- MSYS2 (UCRT64): `pacman -S mingw-w64-ucrt-x86_64-tk`; outside the MSYS2
  terminal a window program starts only with `C:\msys64\ucrt64\bin` on `PATH`
- macOS: `brew install tcl-tk@8`, then build with
  `CPATH="$(brew --prefix tcl-tk@8)/include/tcl-tk"` and
  `LIBRARY_PATH="$(brew --prefix tcl-tk@8)/lib"`

| Operation | Function |
|---|---|
| 1 | `open(title) -> int64` open a window and return it |
| 2 | `label(window, name, text)` a line of text |
| 3 | `button(window, name, text)` |
| 4 | `entry(window, name, text)` one-line input field |
| 5 | `list(window, name, lines)` scrolling list, one item per line |
| 6 | `row(window)` put the next widgets below |
| 7 | `get(window, name) -> text` text of a widget, or the chosen item of a list |
| 8 | `set(window, name, text)` replace it (all items of a list) |
| 9 | `wait(window) -> text` name of the next event |
| 10 | `select(window, name, position)` choose a list item as a user would |
| 11 | `press(window, name)` give a widget's event as a user would |
| 12 | `close(window) -> int64` close and release it, 0 when all went well |

Widgets are placed left to right and are known by their names. A program adds
them, then repeats `wait`: it returns the name of a pressed button, of an input
field where Enter was pressed or of a list whose choice changed, and `close`
when the user closes the window (call `close` then). Nothing happens between
two `wait` calls, so do long work in pieces or show a message first. Text is
passed as data, never run as Tcl. When the window cannot be opened (no Tk or no
screen) the program prints the reason and raises `other_io`; a wrong
widget name raises `bounds`. Operations 10 and 11 let a test drive the program
(`press(window, "close")` closes the window); on Linux without a screen run it
under `xvfb-run`.

[applications/expenses.gub](../applications/expenses.gub) is a complete window
program: input fields, a button, a list, a running total in whole cents and a
message when the amount is not a number. Build the libraries as `window` and
`text`, then:

```text
gubid store-init expenses-source
gubid text-apply expenses-source applications/expenses.gub
gubid build expenses-source --name expenses --library build/compiled-data/window.library.json --library build/compiled-data/text.library.json
```

## Draw and read input

[libraries/graphics.gub](../libraries/graphics.gub) is the first stage of the
GUBID graphics toolkit: one window, drawing, images and
input events. Build it with `--name graphics`. It calls SDL3 (3.4 or newer)
through the small header `gubid_gfx.h` beside it, so `CPATH` must name the
folder of that header, as an absolute path:

- Windows (MSYS2 UCRT64): `pacman -S mingw-w64-ucrt-x86_64-sdl3`; a program
  needs `SDL3.dll` on `PATH`, for example `C:\msys64\ucrt64\bin`
- macOS: `brew install sdl3`, and add `$(brew --prefix sdl3)/include` to `CPATH`
  and `$(brew --prefix sdl3)/lib` to `LIBRARY_PATH`
- Linux: the SDL3 development package of the system, or SDL3 built from source
  (Ubuntu 24.04 has no package). For an SDL3 outside the system folders, add its
  `include` folder to `CPATH` and its `lib` folder to `LIBRARY_PATH` to build,
  and to `LD_LIBRARY_PATH` to run

```text
export CPATH="$PWD/libraries"
gubid store-init graphics-source
gubid text-apply graphics-source libraries/graphics.gub
gubid library-build graphics-source --name graphics
```

| Operation | Function |
|---|---|
| 1 | `open(title, width, height) -> int64` the window; only one at a time |
| 2 | `close(window)` |
| 3 | `next_event(window, timeout) -> event` wait up to `timeout` milliseconds (-1: no limit, 0: only what is queued) |
| 4 | `post_event(window, event)` queue an event as if the user had made it, for tests |
| 5 | `clear(window, color)` |
| 6, 7 | `fill_rect`, `draw_rect(window, x, y, width, height, color)` |
| 8 | `line(window, x1, y1, x2, y2, color)` |
| 9 | `fill_circle(window, x, y, radius, color)` |
| 10 | `draw_text(window, x, y, text, color, size)` one line in the embedded Inter font, top left at (x, y); `size` is the pixels of one em, such as 14 |
| 11 | `present(window)` show what was drawn |
| 12, 13 | `width(window)`, `height(window)` |
| 14 | `pixel(window, x, y) -> int64` the color drawn there, -1 outside |
| 15 | `save_png(window, path)` |
| 16 | `load_png(window, path) -> int64` an image |
| 17, 18 | `image_width`, `image_height(image)` |
| 19 | `draw_image(window, image, x, y, width, height)` |
| 20 | `free_image(image)` |
| 21 | `ticks() -> int64` milliseconds since SDL started |
| 22 | `text_width(text, size) -> int64` pixels `draw_text` would use |
| 23 | `line_height(size) -> int64` pixels from one line to the next |
| 24 | `fill_round_rect(window, x, y, width, height, radius, color)` smooth round corners |
| 25 | `clip(window, x, y, width, height)` draw only inside; a negative width removes the limit |
| 26, 27 | `set_clipboard(text)`, `get_clipboard() -> text` the system clipboard; a window must be open |
| 28 | `wrap_line(text, from, width, size) -> int64` where the line after `from` starts when wrapped to `width` pixels; the text length when the rest fits |
| 29 | `span_width(text, from, to, size) -> int64` pixels of the bytes `from` to `to` |
| 30 | `span_index(text, from, to, size, x) -> int64` the character boundary nearest to `x` pixels after `from`, before a line break |
| 31 | `draw_span(window, x, y, text, from, to, color, size)` draw those bytes |
| 32 | `shade(window, x, y, width, height, color, alpha)` lay a color over what is drawn; `alpha` 0 clear to 255 solid |
| 33 | `path() -> int64` an empty vector path; release it with `free_path` |
| 34, 35 | `move_to`, `line_to(path, x, y)` start a figure, add a straight line |
| 36 | `quad_to(path, cx, cy, x, y)` a curve with one control point |
| 37 | `cubic_to(path, x1, y1, x2, y2, x, y)` a curve with two control points |
| 38 | `close_path(path)` join the figure back to its start |
| 39 | `ellipse(path, x, y, rx, ry)` an ellipse around a center, as its own figure |
| 40 | `arc(path, x, y, radius, start, sweep)` part of a circle; degrees clockwise from three o'clock |
| 41 | `add_round_rect(path, x, y, width, height, radius)` a rectangle with round corners |
| 42 | `fill_path(window, path, color, alpha)` fill, anti-aliased |
| 43 | `fill_gradient(window, path, x1, y1, color1, x2, y2, color2)` fill with colors blending between two points |
| 44 | `stroke_path(window, path, width, color, alpha)` a wide anti-aliased line with round joins and ends |
| 45 | `free_path(path)` |
| 46 | `limit(window, x, y, width, height)` keep all drawing, even after `clip`, inside a rectangle; width -1 removes the limit |
| 47 | `move_path(path, dx, dy)` shift every point of a path |
| 48 | `scale_path(path, percent_x, percent_y, cx, cy)` scale around a point; a negative percent mirrors |
| 49 | `rotate_path(path, degrees, cx, cy)` turn clockwise around a point |
| 50 | `text_path(path, x, y, text, size)` add the letter outlines of one line, top left at (x, y), so text can be transformed and filled like a shape |
| 51 | `draw_image_rotated(window, image, x, y, width, height, degrees)` |
| 52 | `open_scene3d(window, width, height) -> int64` a 3D picture drawn by the graphics card (Direct3D 12, Vulkan or Metal); `other_io` (12) without a usable one |
| 53 | `close_scene3d(scene)` |
| 54 | `new_mesh() -> int64` an empty list of triangles, in no scene |
| 55 | `free_mesh(mesh)` |
| 56 | `add_vertex(mesh, x, y, z, nx, ny, nz, u, v)` one corner (float64: position, the direction the surface faces, texture position 0 to 1); three corners make a triangle |
| 57 | `clear_scene3d(scene, color)` start a picture; color -1 is transparent |
| 58 | `camera(scene, x, y, z, target_x, target_y, target_z, field_of_view)` float64; y is up, the angle is in degrees |
| 59 | `set_light(scene, dx, dy, dz, ambient)` float64 direction the light travels; ambient 0 to 1 |
| 60 | `load_texture(scene, path) -> int64` a PNG wrapped on meshes |
| 61 | `draw_mesh(scene, mesh, x, y, z, turn_x, turn_y, turn_z, scale, color, texture, lit)` float64 place, turns in degrees and scale; texture 0 none; lit 1 shaded by the light |
| 62 | `render_scene3d(window, scene, x, y)` draw the picture into the window; then draw 2D over it and `present` |

Positions in 28 to 31 are byte positions, and no copy of the text is made.
Tabs are four spaces wide; line breaks draw nothing.

The font covers Latin, Greek, Cyrillic, currency signs, arrows and common
symbols (Inter, SIL Open Font License, embedded in `gubid_font.h`).

Colors are `0xRRGGBB` integers. Call `pixel` and `save_png` after drawing and
before `present`. An event is a record `kind, x, y, button, key` (`key` is
text), named in the importing program with `"result_type_as": "event"` on
`next_event` (and `"parameter_types_as": [null, "event"]` on `post_event`);
its fields are then `event.kind` and so on. The kinds are 0 none (time ran
out), 1 close request, 2 key down, 3 key up (`key` is a name such as `A`,
`Return`, `Escape` or `Left`), 4 typed text (`key` holds the text), 5 mouse
moved, 6 button down, 7 button up (`button` 1 left, 2 middle, 3 right), 8 wheel
(`button` is the steps, up positive), 9 resized (`x`, `y` the new size) and 10
file dropped (`key` is its path, `x`, `y` where). For
key events `button` holds the modifiers held, added up: 1 Shift, 2 Ctrl or
Command, 4 AltGr (test with `bit_and`).

A program usually draws everything, calls `present`, then `next_event` with -1
and redraws. Opening a second window raises an exception. `post_event` raises
`other_io` (12) for an unknown kind, key name or mouse button. `save_png`
replaces an existing file. For tests without a
screen set `SDL_VIDEO_DRIVER=dummy` and `SDL_RENDER_DRIVER=software`, post
events and check pixels.

## Draw in 3D

[libraries/three.gub](../libraries/three.gub) (ID 7223, written in GUBID) makes
the meshes that graphics functions 52-62 draw. Build it after `graphics` and
`text`:

```text
gubid store-init three-source
gubid text-apply three-source libraries/three.gub
gubid library-build three-source --name three --library build/compiled-data/graphics.library.json \
    --library build/compiled-data/text.library.json
```

| Operation | Function |
|---|---|
| 1 | `box(width, height, depth) -> mesh` centered on the origin |
| 2 | `floor(width, depth) -> mesh` flat, facing up |
| 3 | `ball(radius, slices) -> mesh` |
| 4 | `cylinder(radius, height, slices) -> mesh` upright and closed |
| 5 | `load_obj(path) -> mesh` a Wavefront `.obj` file: `v`, `vt`, `vn` and `f` lines; larger faces become triangles, faces without normals are flat, materials are ignored |
| 6 | `load_obj_fitted(path, size) -> mesh` the same, centered on the origin with the largest side of its box `size` (0 keeps the file's coordinates) |

Sizes are float64, slices an int64 of 3 or more. Release meshes with graphics
`free_mesh`. A loop normally calls `clear_scene3d`, `camera`, `set_light`,
`draw_mesh` for each object, `render_scene3d`, then `present`.
[applications/viewer3d.gub](../applications/viewer3d.gub) is an example: turning
shapes, or an `.obj` file dropped on the window (fitted to the view, and the
view follows the window size); `--shot picture.png [file.obj]` saves one picture.

## Build a window of widgets

[libraries/widgets.gub](../libraries/widgets.gub) is the second stage of the
toolkit, written in GUBID on the graphics library: labels, buttons, text fields,
check boxes, radio buttons, list boxes, drop-down lists, text areas, menus and
dialogs, laid out in rows, columns and grids, with the mouse,
the keyboard (Tab, Shift+Tab, Enter, Space, arrows) and a light and a dark theme.
Build it after `graphics`, in the same folder:

```text
export CPATH="$PWD/libraries"
gubid store-init widgets-source
gubid text-apply widgets-source libraries/widgets.gub
gubid library-build widgets-source --name widgets --library build/compiled-data/graphics.library.json
```

A program names both libraries when it builds:
`--library build/compiled-data/widgets.library.json --library build/compiled-data/graphics.library.json`.

| Operation | Function |
|---|---|
| 1 | `new_ui(title, width, height) -> ui` open the window; it is container 0 |
| 2 | `close_ui(ui)` close and release; callbacks stay yours |
| 3, 4 | `column`, `row(ui, parent) -> int64` containers |
| 5 | `grid(ui, parent, columns)` cells filled left to right |
| 6 | `label(ui, parent, text)` |
| 7 | `button(ui, parent, text, action)` |
| 8 | `field(ui, parent, text, action)` one line; the action runs on Enter |
| 9 | `checkbox(ui, parent, text, checked, action)` |
| 10 | `listbox(ui, parent, items, action)` the rows are a list of texts, copied |
| 11, 12 | `get_text(ui, id)` (the chosen row of a list box or drop-down list, else empty), `set_text(ui, id, text)`; setting a table replaces its data and keeps the sorting |
| 13, 14 | `get_value`, `set_value(ui, id, value)` checked (0, 1) or selected row (-1 none); the action is not run |
| 15 | `set_items(ui, id, items)` replace the rows of a list box, drop-down list or table; nothing is selected afterwards |
| 16, 17, 18 | `set_enabled`, `set_visible`, `set_stretch(ui, id, on)` |
| 19 | `draw(ui)` draw and present |
| 20 | `handle(ui, event) -> int64` react to one event; 0 after quit or close |
| 21 | `run(ui)` draw and handle events until quit or close |
| 22 | `quit(ui)` make `run` return |
| 23 | `bounds(ui, id, which) -> int64` 0 left, 1 top, 2 width, 3 height |
| 24 | `set_theme(ui, dark)` |
| 25 | `win(ui) -> int64` the window, for graphics operations |
| 26, 27 | `get_focus(ui)`, `set_focus(ui, id)` |
| 28 | `save_picture(ui, path)` draw the window and save it as a PNG (use it instead of graphics `save_png`, which cannot read a window already presented) |
| 29 | `radio(ui, parent, text, checked, action)` checking one unchecks the others of the same container; the action runs when the user checks it |
| 30 | `combobox(ui, parent, items, selected, action)` drop-down list; `selected` is a row or -1; the action runs when the user chooses another row |
| 31 | `textarea(ui, parent, text, action)` several lines, wrapped and scrollable; the action runs after the user changes the text |
| 32 | `menu(ui, parent, title, items, action)` a title that opens a list of commands; the action runs when one is chosen, and `get_value` is its row |
| 33 | `dialog(ui, title) -> int64` a container shown over the window, only while open |
| 34, 35 | `open_dialog(ui, id)`, `close_dialog(ui)` |
| 36 | `table(ui, parent, data, action)` rows under column titles; `data` is text, a title line then one line per row, cells separated by tabs (the output of the table library); the action runs when a row is chosen |
| 37 | `table_cell(ui, id, row, column) -> text` as shown; row -1 is the titles, a missing cell is empty |
| 38 | `sort_table(ui, id, column, descending)` |
| 39 | `set_color(ui, role, light, dark)` replace a color of the look (`0xRRGGBB`, or -1 for the usual one) in each theme |
| 40 | `tree(ui, parent, text, action)` one node per line of `text`, indented by one tab per level; all closed at first; the action runs when a node is chosen |
| 41, 42 | `tree_selected(ui, id) -> int64` (-1 none), `tree_select(ui, id, node)` opening the nodes above it (-1 none) |
| 43 | `tree_open(ui, id, node, open)` |
| 44 | `tree_label(ui, id, node) -> text` without its tabs |
| 45 | `edit_table(ui, id, action)` let the user change the cells of a table; the action runs after a cell changed |
| 46 | `table_column(ui, id) -> int64` the current column of an editable table |
| 47 | `set_cell(ui, id, row, column, text)` |
| 48 | `table_data(ui, id) -> text` titles and rows as shown, in the format `table` takes |
| 49 | `canvas(ui, parent, paint)` an area the program draws itself |
| 50 | `progress(ui, parent, value) -> int64` a bar filled from 0 to 100; `set_value` moves it |
| 51 | `slider(ui, parent, low, high, value, action)` a value chosen by dragging, clicking, or the arrow, Home and End keys; the action runs when the user changes it |
| 52 | `tabs(ui, parent, action) -> int64` a row of page titles; `get_value`/`set_value` give and choose the page; the action runs when the user chooses another one; titles wider than the window scroll with `<` and `>` |
| 53 | `tab(ui, tabs, title) -> int64` a new page (a column) to add widgets to; the first one is shown |
| 54 | `spinbox(ui, parent, low, high, value, action)` a number changed by its arrows, the wheel, or the arrow, Page, Home and End keys; it stays within `low..high` |
| 55 | `split(ui, parent, side, size) -> int64` two panes with a divider to drag (or move with the arrow keys); `side` 1 puts them side by side, 0 one above the other; `size` is the pixels of the first |
| 56 | `pane(ui, split, which) -> int64` the column of pane 0 or 1, to add widgets to |
| 57 | `set_tip(ui, id, text)` help shown under a widget while the pointer is on it |
| 58 | `set_draggable(ui, list, on)` let the rows of a list be dragged |
| 59 | `set_drop(ui, id, action)` accept dragged rows and files dropped from the desktop; the action receives the target |
| 60 | `drop_text(ui) -> text` in a drop action, the dragged row or the file path |
| 61 | `drop_info(ui, which) -> int64` in a drop action: 0 source list (0 for a file), 1 source row, 2 row under the pointer in the target list (-1 none), 3 column, 4 line |
| 62 | `set_pointer(ui, id, action)` tell a widget, usually a canvas, about presses and the wheel |
| 63 | `pointer(ui, which) -> int64` in a pointer action: 0 column, 1 line, 2 button (0 for the wheel), 3 wheel steps (positive away from you), 4 phase (0 press or wheel, 1 move, 2 release) |
| 64 | `tint(ui, role) -> int64` a color of the current theme, for a canvas (3 text, 5 accent, 7 pointed at) |
| 65 | `add_timer(ui, interval, action) -> int64` run the action every `interval` milliseconds while `run` or `pump` runs; 0 stops it |
| 66 | `set_timer(ui, timer, interval)` change or stop (0) a timer |
| 67 | `set_follow(ui, id, on)` after a press, also tell the widget's pointer action when the pointer moves and when the left button is released |
| 68 | `pump(ui, wait) -> bool` handle pending input and due timers, then redraw; waits up to `wait` milliseconds; false once the window is closed |
| 69 | `set_model(ui, table, titles, count, row, action)` make a table ask `row(index) -> text` (cells separated by tabs) for its `count` rows only when they are shown; `action` runs after the user sorts |
| 70 | `get_sort(ui, table) -> int64` the sorted column plus 1, negative when descending, 0 when unsorted |
| 71 | `set_rows(ui, table, count)` give a model table a new row count; nothing is selected and it scrolls to the top |
| 72 | `group(ui, parent, title) -> int64` a framed container with a title, stacking its widgets |
| 73 | `scroll_area(ui, parent) -> int64` a container that stacks its widgets and scrolls them with the wheel, its scroll bar or Tab |
| 74 | `image(ui, parent, path) -> int64` a picture from a PNG file, scaled to its room without distortion; an unreadable file raises `other_io` (12) |
| 75 | `set_image(ui, id, path)` show another PNG file; a bad file raises and keeps the old picture |
| 76 | `set_icon(ui, button, icon)` draw an icon before the caption; empty removes it |
| 77 | `tool(ui, parent, icon, tip, action) -> int64` a square button showing only an icon, for tool bars |
| 78 | `set_multi(ui, id, on)` let a list box or table select several rows |
| 79 | `is_selected(ui, id, row) -> int64` 1 when the row is selected |
| 80 | `select_range(ui, id, first, last, on)` select (`on` 1) or unselect rows; the action is not run |
| 81 | `status(ui, parent, text) -> int64` a status line with a rule above it; change it with `set_text` |
| 82 | `dock(ui, parent) -> int64` an area, 480 by 320 at least and growing, that arranges panels at its four sides and center |
| 83 | `panel(ui, dock, title, side, size) -> int64` a container with a title bar in a dock; `side` 0 left, 1 right, 2 top, 3 bottom, 4 center; `size` is the width or height of that side, 0 for the default |
| 84 | `move_panel(ui, panel, side)` move a panel to another side and show it, also after it was closed |
| 85 | `panel_side(ui, panel) -> int64` its side, -1 when closed |

Panels on the same side share it and are picked by their titles; only the chosen
one shows. The × of the title bar closes the chosen panel, dragging the inner
edge of a side resizes it, and dragging a title to the left, right, top or
bottom quarter, or the center, of the dock moves the panel there. A hidden or
closed panel's side is given to the center. Panels cannot float outside the
window.

With several rows allowed, Ctrl+click (Command on macOS) toggles a row,
Shift+click and Shift with the arrows select from the last chosen row, and
Ctrl+A selects all. `get_value` is the current row, which may be unselected, so
ask `is_selected` for each row. Marks follow their rows when a table is sorted by
a title; `set_items`, `set_rows`, `set_model` and a model sort clear them.

An icon is a built-in name (`new`, `open`, `save`, `close`, `add`, `remove`,
`edit`, `delete`, `copy`, `search`, `check`, `refresh`, `play`, `pause`,
`stop`, `home`, `left`, `right`, `up`, `down`, `info`, `warning`, `settings`)
or a drawing on a 16 by 16 grid, stroked in the text color: `M x y` move,
`L x y` line, `Q cx cy x y` and `C ax ay bx by x y` curves, `O cx cy r`
circle, `A cx cy r start sweep` arc in degrees, `Z` close. Numbers are whole
and may be negative. A tool bar is a `row` of tool buttons.

Widgets inside a scroll area are drawn and clicked only where they show, and Tab
scrolls to the focused one. A wheel over a list, table, text area or other widget
that scrolls moves that widget, not the area around it.

A model table holds no rows, so it can show millions. It does not sort by itself:
clicking a title keeps the choice for `get_sort` and runs `action`, which orders
the program's data. Column widths come from the titles and the first 200 rows.
`edit_table` and `set_cell` do not apply to a model table, and `set_text` makes it
an ordinary table again.
[applications/explorer.gub](../applications/explorer.gub) explores a CSV file
this way, with a filter, a summary page and a chart
(`explorer [file.csv] [--filter "column op value"] [--sort [-]column]
[--page 0|1|2] [--shot picture.png]`; it needs the `text`, `charts`, `dates` and
`frame` libraries).

The tab bar shows one page at a time by showing and hiding the pages, so
`set_visible` on a page is overridden at the next choice. A focused tab bar
changes page with Left, Right, Home and End.

[applications/showcase.gub](../applications/showcase.gub) uses every widget,
one page per family, and opens the file dialog from its File menu (it also needs
the `text`, `charts`, `files`, `picker`, `dates`, `calendar` and `richtext`
libraries).

A canvas takes no input and no focus. Its action runs at every redraw, clipped
to the canvas: draw with graphics operations on `win(ui)` inside the rectangle
that `bounds(ui, id, 0..3)` gives. The window is redrawn after every event, so
the canvas follows the data the action reads. It starts at 320 by 200 pixels and
grows with the window. The action must not add widgets or turn clipping off and
then draw outside.

The color roles are 0 window, 1 control, 2 border, 3 text, 4 faint text,
5 accent, 6 text on the accent, 7 pointed at and 8 pressed. A program sets its
own look by calling `set_color` after `new_ui`.

A table is sorted by clicking a title (again to reverse): numbers before texts,
texts by bytes (capitals first), empty cells last, and the selected row stays
selected. Numbers align right. Row numbers, as in `get_value` and `table_cell`,
follow the order shown. Left and Right scroll by columns, Up, Down, Home and End
move the selection. [applications/table_view.gub](../applications/table_view.gub)
shows a CSV file this way (it also needs the `text` and `table` libraries).

In an editable table one cell of the selected row is current. A second click on
it, F2, Enter or typing edits it (typing replaces the text). Enter and Down keep
the text and move down, Up moves up, Tab and Shift+Tab move to the next or
previous column, Escape drops the change, and clicking elsewhere keeps it. Delete
empties the cell; Left and Right change the current column. Enter therefore does
not run the table's own action, and changing a cell does not sort the rows
again. Tabs and line breaks typed or passed to `set_cell` become spaces. In the
edit action, `get_value` and `table_column` give the changed cell. `set_cell`
does not run it.

A tree node is named by its line in the text, counted from 0, whether it is
shown or not; `set_text` replaces all the nodes. Clicking the arrow of a node
opens or closes it without choosing it. Up, Down, Home and End move the
selection, Right opens a node or goes to its first child, Left closes it or goes
to its parent, and Space opens or closes. When a closing node hides the
selected one, the closed node becomes selected. A tree shows eight rows.

A menu bar is a row of menus. An item `-` is a separator, and `Save\tCtrl+S` (a
tab before the shortcut) shows the shortcut and also chooses the item when the
keys are pressed: `Ctrl+` (Command on macOS) with a key, `Ctrl+Shift+` with a
key, or a function key such as `F5`. A shortcut is taken before the field with
the focus, so avoid `Ctrl+A`, `C`, `X` and `V`. F10 opens the first menu;
Left and Right move along the bar, Up and Down through the items, Enter or
Space chooses, Escape closes. Menus do not take the focus.

Put widgets into a dialog as into any column. While it is open the rest of the
window is dimmed and takes no input (menus and their shortcuts included), Tab
stays inside, and Escape closes it. Buttons close it by calling `close_dialog`
in their action, which gives the focus back. One dialog shows at a time:
opening another replaces it.

Fields hold one line. Shift with Left, Right, Home or End, Shift+click and
dragging select; typing replaces the selection. Ctrl (Command on macOS) with A,
C, X and V selects all, copies, cuts and pastes; pasted line breaks and tabs
become spaces.

A text area has the same editing keys. Enter starts a new line (lines end with
a line feed; pasted carriage returns are removed), Up, Down, Page Up and Page
Down move by shown lines, Home and End go to the ends of the shown line, and
with Ctrl to the ends of the text. Long lines wrap at spaces. It grows with the
window, scrolls with the wheel, and shows a draggable scroll bar, as do list
boxes. Tab moves to the next widget. `set_text` puts the cursor at the start.

A closed drop-down list moves its selection with Up, Down, Home and End and
opens with a click, Enter or Space. Open, it shows at most 8 rows (the wheel
scrolls), takes the keyboard and the mouse, and closes on a choice, Escape, Tab
or a click outside, which does nothing else.

Layout: a column or row that has too little room narrows its widest (or
tallest) entries first, so fields and list boxes give way before buttons and
labels; a window much too small clips captions. List box rows are 24 pixels
high; a click selects a row, and Up, Down, Home and End move the selection.

Functions adding a widget return its id. Name the types when importing:
`"result_type_as": "ui"` on `new_ui`, and on a function taking a callback
`"parameter_types_as": [null, null, null, "action"]` (for `button`). An `action`
is a function of the widget id returning `int64`. It gets only the id, so make
it a closure that reads the `ui` local and the ids it needs; those locals must
exist before its `function_value` (give containers an id first, then fill them):

```text
{"op":"local","as":"screen","type":"ui","initial":{"call":"new_ui", ...}}
{"op":"local","as":"status","type":1,"initial":{"call":"label","args":[{"var":"screen"},{"int":0},{"text":""}]}}
{"op":"function","as":"pressed", ... "body":[{"op":"return","value":{"call":"set_text",
  "args":[{"var":"screen"},{"var":"status"},{"text":"Pressed"}]}}]}
{"op":"function_value","as":"pressed_value","function":"pressed","type":"action"}
{"op":"local", ... "initial":{"call":"button","args":[{"var":"screen"},{"int":0},{"text":"Go"},"pressed_value"]}}
```

[applications/notes.gub](../applications/notes.gub) is a complete small
program (`notes --shot picture.png` saves the window without waiting for input).
To test without a screen, set the SDL dummy drivers as above, post events with
graphics `post_event`, and pass each one from `next_event` to `handle`; events
are the graphics `event` record.

## Ask with ready-made dialogs

[libraries/dialogs.gub](../libraries/dialogs.gub) (ID 7220) builds message,
input and color dialogs from widgets. Build it after `graphics`, `widgets` and
`text`, and name all four with `--library`. A dialog is made once (before
`run`) and shown many times; its action receives the dialog id and runs after
the dialog closes, unless it was cancelled with Escape or Cancel.

| Operation | Function |
|---|---|
| 1 | `message_box(ui, title, message, buttons, action) -> int64` a message with one button per word of the list `buttons` |
| 2 | `message_choice(ui, dialog) -> text` the caption chosen |
| 3 | `input_dialog(ui, title, prompt, action) -> int64` a question with a text field |
| 4 | `show_input(ui, dialog, text)` open it with this first text |
| 5 | `input_text(ui, dialog) -> text` what was typed |
| 6 | `color_dialog(ui, title, action) -> int64` red, green and blue sliders with a hexadecimal field and a preview |
| 7 | `show_color(ui, dialog, color)` open it on this color (0xRRGGBB) |
| 8 | `chosen_color(ui, dialog) -> int64` the color accepted |

Open a message box with the widgets operation `open_dialog`. Import
`message_box` with `"parameter_types_as": [null, null, null, "words", "action"]`
and the other dialog makers with their `action` parameter named the same way.

## Work with files and choose one

[libraries/files.gub](../libraries/files.gub) (ID 7215) reads folders. It has
no dependency: put `libraries` on `CPATH` and build it like `charts`.

| Operation | Function |
|---|---|
| 1 | `list(folder) -> text` one name per line, folders first with a final `/` |
| 2 | `kind(path)` 0 missing, 1 file, 2 folder, 3 something else |
| 3 | `size(path)` bytes of a file, -1 when it is not one |
| 4, 5 | `make_folder(path)`, `remove(path)` a file or an empty folder |
| 6 | `rename(from, to)` never replaces an existing path |
| 7 | `current_folder() -> text` |
| 8 | `join(folder, name) -> text` a full `name` stands for itself |
| 9 | `parent(path) -> text` the folder holding it |

Paths are UTF-8 and may use `/` on every system. A call that cannot be done
raises `other_io`. Names that are not UTF-8 or hold a line break are not listed.

[libraries/picker.gub](../libraries/picker.gub) (ID 7216) is a file dialog of
the widget toolkit. It needs the `graphics`, `widgets`, `text` and `files`
libraries.

| Operation | Function |
|---|---|
| 1 | `file_dialog(ui, title, button, action) -> int64` make the hidden dialog once; `button` is a caption such as `Open` or `Save` |
| 2 | `show_folder(ui, dialog, folder)` open it there; an empty text is the current folder |
| 3 | `chosen_path(ui, dialog) -> text` the chosen file, for use in the action |

The action receives the dialog. The chosen file need not exist, so the same
dialog serves to save; ask before replacing one (`kind`).

[libraries/calendar.gub](../libraries/calendar.gub) (ID 7217) is a month view
to choose a date. It needs the `graphics`, `widgets` and `dates` libraries;
dates are days since 1970-01-01.

| Operation | Function |
|---|---|
| 1 | `calendar(ui, parent, date, action) -> int64` add it; the arrows change the month, a click chooses a day and runs the action, which receives the calendar |
| 2 | `calendar_date(ui, calendar) -> int64` the chosen date |
| 3 | `calendar_show(ui, calendar, date)` choose a date and show its month, without running the action |

[libraries/richtext.gub](../libraries/richtext.gub) (ID 7218) shows a
scrolling text with a small Markdown subset: `# ` and `## ` headings, `- `
bullets, `**bold**`, `` `code` `` and links written as in Markdown (a label in
square brackets followed by an address in parentheses). It needs the
`graphics` and `widgets` libraries.

| Operation | Function |
|---|---|
| 1 | `richtext(ui, parent, markup, action) -> int64` add it; a click on a link runs the action, which receives the rich text |
| 2 | `richtext_set(ui, richtext, markup)` show another text, from its start |
| 3 | `richtext_link(ui, richtext) -> text` the address of the clicked link |

## Draw a scene that moves

[libraries/scene.gub](../libraries/scene.gub) (ID 7219) is a canvas of items
that can be clicked, dragged and animated. Build it after `graphics` and
`widgets`:

```text
gubid store-init scene-source
gubid text-apply scene-source libraries/scene.gub
gubid library-build scene-source --name scene --library build/compiled-data/widgets.library.json \
    --library build/compiled-data/graphics.library.json
```

| Operation | Function |
|---|---|
| 1 | `new_scene(ui, parent, action) -> scene` add a scene to a container; the action runs after a click or a drop, with the item |
| 2 | `add_rect(scene, x, y, width, height, color) -> int64` add a rectangle and return the item |
| 3 | `add_circle(scene, x, y, radius, color) -> int64` centered at `x`, `y` |
| 4 | `add_line(scene, x1, y1, x2, y2, color) -> int64` |
| 5 | `add_text(scene, x, y, text, color) -> int64` |
| 6 | `move_item(scene, item, x, y)` |
| 7 | `item_get(scene, item, which) -> int64` 0 x, 1 y, 2 width or radius, 3 height, 4 color |
| 8 | `set_item_color(scene, item, color)` |
| 9 | `remove_item(scene, item)` |
| 10 | `item_at(scene, x, y) -> int64` the topmost item there, 0 for none |
| 11 | `set_item_draggable(scene, item, on)` let the user drag it |
| 12 | `animate(scene, item, x, y, milliseconds)` glide there, starting and ending slowly |
| 13 | `moving(scene, item) -> bool` still gliding |
| 14 | `scene_canvas(scene) -> int64` its widget, for sizing |
| 15 | `set_item_text(scene, item, text)` |
| 16 | `scene_step(scene)` move gliding items now (a timer already does) |
| 17 | `scene_info(scene, which) -> int64` about the last click or drop: 0 kind (1 click, 2 drop), 1 column, 2 line |

Coordinates are pixels inside the canvas, colors `0xRRGGBB`. Items are drawn in
the order they were added, and stay where they are put until moved. Animations
run while `run` or `pump` runs.

## Draw charts

[libraries/charts.gub](../libraries/charts.gub) draws bar, line and pie charts
in a window of the graphics library. Build it after `graphics`:

```text
export CPATH="$PWD/libraries"
gubid store-init charts-source
gubid text-apply charts-source libraries/charts.gub
gubid library-build charts-source --name charts --library build/compiled-data/graphics.library.json
```

| Operation | Function |
|---|---|
| 1 | `chart(window, x, y, width, height, data, kind, dark) -> int64` draw in that rectangle and return the number of series |

`data` is the text `table` takes: a title line, then one line per row, cells
separated by tabs (the output of the table library). The first column names the
rows; every other column holding at least one number is a series. Cells that are
not numbers are left out. A table of one column is one series, and its cells also
name the rows. `kind` is 0 for grouped bars, 1 for lines, 2 for a pie of the
positive values of the first series; `dark` is 1 for a dark background. Names too
long for their room are cut, and with many rows only some are named. Width must
be at least 120 and height at least 80, or `bounds` is raised.

[applications/chart.gub](../applications/chart.gub) shows a CSV file or a
sample in a canvas of the widget library, with a choice of chart
(`chart data.csv`, `chart data.csv --shot picture.png`); it needs the `graphics`,
`widgets`, `charts`, `text` and `table` libraries.

## Write PDF documents

[libraries/pdf.gub](../libraries/pdf.gub) (ID 7221) writes PDF files without any
external library. It uses [libraries/compress.gub](../libraries/compress.gub)
(ID 7222), so build that one first and give both manifests to the build.
Coordinates are points (72 per inch, A4 is 595 by 842) measured from the top
left. Fonts are 0 Helvetica, 1 Helvetica-Bold and 2 Courier; text is
Windows-1252, so characters outside it show as `?`. Colors are `0xRRGGBB`.

| Export | Function |
|---|---|
| 1 | `new_document(width, height)`: a document with one empty page |
| 2 | `add_page(doc)`: new pages receive what follows; returns the page count |
| 3 | `draw_text(doc, x, y, text, size, font, color)` |
| 4 | `text_width(text, size, font)` in points |
| 5 | `paragraph(doc, x, y, width, text, size, font, color)`: wraps at spaces and line feeds, returns the y below |
| 6 | `line(doc, x1, y1, x2, y2, color)` |
| 7 | `rectangle(doc, x, y, width, height, color, filled)` |
| 8 | `table_row(doc, x, y, widths, cells, size, font)`: bordered cells with wrapped text (`widths` a list of integers, `cells` a list of texts), returns the y below |
| 9 | `image(doc, x, y, width, height, path)`: PNG (transparency kept, not interlaced, up to 8 bits) or JPEG; width or height 0 keeps proportions, both 0 use one point per pixel |
| 10 | `save(doc, path)`: writes the file, returns its size |
| 11 | `open_file(path)`: shows it in the system's viewer, from which it can be printed |
| 12 | `render(doc)`: the PDF as bytes |

Pages are not created automatically when text reaches the bottom: check the
returned y and call `add_page`.

The `compress` library exports `inflate` (1, raw DEFLATE), `unzlib` (2) and
`zlib` (3); damaged input raises `binary_format`.

## Read and write SQLite databases

[libraries/sql.gub](../libraries/sql.gub) (ID 7224, written in GUBID) uses the
system's SQLite (Debian `libsqlite3-dev`; MSYS2
`mingw-w64-ucrt-x86_64-sqlite3`; included with macOS). Build it like the other
libraries and give its manifest to the program's build.

| Export | Function |
|---|---|
| 1 | `open(path) -> db`: opens or creates a database file; `":memory:"` keeps it in memory |
| 2 | `close(db)` |
| 3 | `error(db) -> text`: what went wrong in the last failed call |
| 4 | `execute(db, sql, values) -> int64`: one statement; `values` (a list of texts) fill the `?` in order; returns the rows changed |
| 5 | `script(db, sql)`: several statements separated by `;` |
| 6 | `query(db, sql, values) -> text`: the rows as a table (names, then one line per row, cells separated by tabs), as the `table` library and widget `table` take; NULL is empty, tabs and line ends inside a value become spaces |
| 7 | `insert(db, name, rows) -> int64`: adds a table-format text, creating the table when missing; columns of numbers compare as numbers, codes with a leading zero stay text, empty cells are NULL; all rows or none |

A failed call raises `other_io`; `error(db)` then says why. Put values in `?`
rather than in the SQL text. To read a CSV file into a database, pass the
`table` library's `from_csv` result to `insert`.

## Read and write Parquet files

[libraries/parquet.gub](../libraries/parquet.gub) (ID 7225, written in GUBID,
no system dependency) reads and writes Parquet tables. It uses the `compress`
library: build `compress` first, build `parquet` with
`--library build/compiled-data/compress.library.json`, and give both manifests
to the program's build.

| Export | Function |
|---|---|
| 1 | `write(path, table) -> int64`: saves a table-format text (names, then one line per row, cells separated by tabs); returns the number of rows |
| 2 | `read(path) -> text`: the file's rows as a table-format text |

The writer makes one uncompressed row group; each column is stored as integers,
numbers or text according to its cells, codes with a leading zero stay text and
empty cells are null. The reader takes flat tables: uncompressed, Snappy or
gzip; plain or dictionary encoded; data pages of both versions; booleans,
integers, floats, texts, dates, timestamps and decimals stored as integers.
Nulls read as empty cells, and tabs and line ends inside a value become spaces.
Zstandard, nested or repeated columns, `INT96` and fixed-length values raise
`binary_format`; a damaged file raises an error.

## A complete application: the data shell

[applications/data_shell.gub](../applications/data_shell.gub) is a program
written in GUBID that uses the libraries above: it loads CSV or JSON from the web
or from files (separator and UTF-8 or Windows-1252 encoding detected; `sep=;`
forces a separator), explores it from a command line (including `join ... on=COLUMN`
and `compute`), groups and reshapes tables (`group`, `distinct`, `rename`,
`drop`, `leftjoin`, `append`, `sort` on several columns), measures columns
(`describe NAME COLUMN`, `correlate NAME COLUMN COLUMN`), shows a whole table
full screen with `view NAME` and saves results with `save NAME FILE` (JSON for a
`.json` file, else CSV). Type `help` for all commands. Build the libraries as
`cli`, `http`, `table`, `screen`, `array`, `json` and `table_json`, then in the
same folder:

```text
gubid store-init shell-source
gubid text-apply shell-source applications/data_shell.gub
gubid build shell-source --name shell --library build/compiled-data/cli.library.json --library build/compiled-data/http.library.json --library build/compiled-data/table.library.json --library build/compiled-data/screen.library.json --library build/compiled-data/array.library.json --library build/compiled-data/json.library.json --library build/compiled-data/table_json.library.json
```

The program is `build/test-versions/shell`:

```text
data> load p https://raw.githubusercontent.com/mwaskom/seaborn-data/master/penguins.csv
p: 344 rows, columns species,island,bill_length_mm,bill_depth_mm,flipper_length_mm,body_mass_g,sex
data> filter p body_mass_g > 6000 as=heavy
heavy: 2 rows
data> select heavy species,island,body_mass_g
species  island  body_mass_g
Gentoo   Biscoe  6300
Gentoo   Biscoe  6050
(2 rows)
data> help
```

## Build for WebAssembly

The same programs run as WebAssembly (WASI), under Node or another WASI
runtime. Install the compiler once with `pip install ziglang`, then give the
wrappers in the repository's `scripts` folder to `library-build` and `build`
(on Windows, `scripts\wasm-cc.cmd` and `scripts\wasm-ar.cmd`; not yet tried
there by hand). Libraries must be static:

```sh
gubid library-build frame-source --name frame --link static \
    --cc scripts/wasm-cc --ar scripts/wasm-ar --library build/compiled-data/dates.library.json
gubid build app --name app --cc scripts/wasm-cc \
    --library build/compiled-data/dates.library.json --library build/compiled-data/frame.library.json
node scripts/run_wasm.mjs build/test-versions/app data.csv
```

`run_wasm.mjs` gives the program its arguments, the environment and the
current directory as `/`, so relative paths work. Native manifests cannot be
reused: build every library again with the wrappers, in its own `--output`
folder if you also keep native builds.

Not available in WebAssembly: running other programs, which raises `io_error`
(12); full-screen terminal mode (`screen` sees no terminal); and the libraries
built on libcurl (`http`) or SDL3 (`graphics`, `widgets` and what uses them).
As natively, building `files` needs `libraries` on `CPATH`.

### Run it in a web page

[applications/web_page.gub](../applications/web_page.gub), written in GUBID,
puts a WebAssembly program in one HTML file that runs by double-click:

```sh
gubid store-init page-source
gubid text-apply page-source applications/web_page.gub
gubid build page-source --name web_page
build/test-versions/web_page scripts/web/page.html build/test-versions/app app.html
```

The page has fields for the arguments and the input and lets the reader choose
files, which the program finds in its current directory. Run shows the output,
the exit status and links to the files the program wrote. An address ending
`#args=a%20b&input=text&run` fills the fields and starts at once. The program
runs once from start to end: it cannot wait for the reader to type more, and
the page does not respond while it runs.

## A complete example

In an empty database (`store-init program`), this batch creates a library that
exports one function using a temporary buffer.

```json
{"format": "gubid-graph-batch", "version": 1, "profile": "library", "semantic": true,
 "operations": [
  {"op": "library_id", "value": 7001},
  {"op": "ensure_builtins", "ids": [1, 18, 23]},

  {"op": "standard_function", "as": "allocate", "library_id": 5, "external_id": 1,
   "parameters": ["Number of elements."], "result": "New buffer handle."},
  {"op": "standard_function", "as": "get", "library_id": 5, "external_id": 3,
   "parameters": ["Buffer handle.", "Element index."], "result": "The element."},
  {"op": "standard_function", "as": "set", "library_id": 5, "external_id": 4,
   "parameters": ["Buffer handle.", "Element index.", "Value to store."], "result": "Always 0."},
  {"op": "standard_function", "as": "free", "library_id": 5, "external_id": 7,
   "parameters": ["Buffer handle."], "result": "Always 0."},

  {"op": "function", "as": "squares", "body_as": "body", "return_as": "return",
   "return_argument_as": "returned", "result_type": 1,
   "arguments": [{"as": "count", "type": 1, "intention": "Number of squares, not negative."}],
   "intention": "Sum the squares of 1 to count by first storing them in a buffer.",
   "result_intention": "The sum.", "return_argument_intention": "The sum."},
  {"op": "export", "node": "squares", "external_id": 1},

  {"op": "require", "as": "check", "condition": {"greater_equal": [{"arg": "count"}, {"int": 0}]},
   "exception": 18, "block": "body", "position": 0},
  {"op": "local", "as": "total", "type": 1, "initial": {"int": 0}, "block": "body", "position": 1,
   "intention": "Sum of the squares read back."},
  {"op": "node", "as": "work", "kind": 4},
  {"op": "buffer_scope", "as": "scope", "resource_as": "buffer", "value_as": "buffer_value",
   "family": "numeric", "allocate": "allocate", "free": "free",
   "length": {"add": [{"arg": "count"}, {"int": 1}]}, "body": "work", "block": "body", "position": 2},
  {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
   "value": {"var": "total"}, "block": "body", "position": 3},

  {"op": "local", "as": "i", "type": 1, "initial": {"int": 1}, "block": "work", "position": 0,
   "intention": "Number being processed."},
  {"op": "node", "as": "loop_body", "kind": 4},
  {"op": "while", "as": "loop", "condition": {"less_equal": [{"var": "i"}, {"arg": "count"}]},
   "body": "loop_body", "break_as": "stop", "continue_as": "next", "block": "work", "position": 1},
  {"op": "checked_call", "as": "store", "function": "set",
   "arguments": [{"value": {"var": "buffer"}}, {"value": {"var": "i"}},
                 {"value": {"multiply": [{"var": "i"}, {"var": "i"}]}}],
   "block": "loop_body", "position": 0},
  {"op": "assign", "as": "accumulate", "variable": "total", "block": "loop_body", "position": 1,
   "value": {"add": [{"var": "total"}, {"checked_call": "get", "args": [{"var": "buffer"}, {"var": "i"}]}]}},
  {"op": "assign", "as": "advance", "variable": "i", "value": {"add": [{"var": "i"}, {"int": 1}]},
   "block": "loop_body", "position": 2}
 ]}
```

## Change existing code

- **Insert a statement** before position `P` of a block: first
  `{"op":"shift_edges","source":BLOCK,"start":P,"delta":1}`, then add the
  statement at position `P`. `function-show --ids` names the blocks and the
  position of each statement.
- **Replace an expression** of a node: find its edge ID with
  `gubid inspect PROGRAM NODE` (lines `edge ID kind K position P -> node N`),
  then `{"op":"remove_edge","id":EDGE}` and
  `{"op":"edge","source":NODE,"target":{"int":7},"kind":1,"position":SAME}`.
  For a call argument, inspect the call: position 1 is its argument list.
  Inspecting the list gives one node per argument, and inspecting that node gives
  the value at position 1.
- **Remove a statement**: `remove_edge` on the block's edge to it.
- **Call a different function**: replace the call's `kind 2` edge (position 0)
  with one to the new function, and in each argument node replace its `kind 2`
  edge, which names a parameter of the old function, with one to the matching
  parameter definition (`pN`) of the new one.

End a change batch with `"profile": "library", "semantic": true` to have types,
scopes and control flow checked before anything is saved.

## Build and call

```text
gubid library-build PROGRAM --name NEW-NAME --link shared
```

It writes `build/test-versions/gubid-lib-ID-NAME.so` (`.dll`, `.dylib`), the
libraries it needs beside it, and `NAME.h`. Each export `E` is
`int64_t gubid_lib_ID_fn_E(parameters..., int64_t *result)`. It returns 0 on
success, 1 for int64 overflow, otherwise the ID of the raised exception type.
Names are never overwritten: use a new one for each build. `--output DIR` writes
under `DIR` instead of `./build`. A `text` parameter is passed by value as
`{const unsigned char *data; size_t length;}` (UTF-8, not NUL-terminated); the
header declares it. From Python:

```python
import ctypes
library = ctypes.CDLL("build/test-versions/gubid-lib-7001-stats.so")
result = ctypes.c_int64()
status = library.gubid_lib_7001_fn_1(ctypes.c_int64(3), ctypes.byref(result))
print(status, result.value)  # 0 14
```
