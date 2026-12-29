# float64: design and slices

Decisions of the user: [Questions.md](Questions.md) 25 and 26. All slices are
done.

## Design

- Type: builtin node `float64_type`, C `double`, allowed wherever `int64` is
  (arguments, results, variables, aggregates, library signatures).
- Constant: node kind `FLOAT64_CONSTANT`, whose 64 IEEE 754 bits are stored in
  `integer_constants`. No new table or store record; the compilers emit the bits
  and parse no decimal text.
- Built-in operations, as for int64: add, subtract, multiply, divide, negate,
  absolute, the six comparisons, and explicit conversion to and from int64.
- Errors: `division_by_zero_exception` for a zero divisor;
  `numeric_range_exception` for an infinite or not-a-number result and for a
  conversion to int64 that does not fit.
- Everything else is a new native standard library (`float64`): square root,
  floor, ceiling, round, trigonometry, exponential, logarithm, power, and the
  shortest round-trip text in both directions. This keeps builtin IDs and
  compiler changes small.

## Slices

Each slice passes the full suite before the next.

1. Language version 24: type, constant and built-in operations in both
   compilers (`gubid/compiler.py`, `scripts/generate_compiler.py`) in one
   commit, because databases carry the version and both must accept it.
   Includes validation, interchange and migration, library signatures and
   manifests, and in the Python tools `graph-apply`, `inspect` and
   `function-show`. `gubid graph-apply` declares the float built-ins too.
2. Done: the `float64` native library (85) and the text conversions (process
   functions 13 and 14), added to standard-library bundle 7 because no release
   uses it yet. Both builders link `-lm` on Linux and macOS. `gubid
   graph-apply` and `gubid edit` accept float constants, and `gubid
   function-show` and `gubid inspect` show them, as the Python tools do.
3. Done: `json_float` and `json_set_float` in the [JSON library](JsonLibrary.md).
4. Done: the review below (Questions.md 25).

In a graph batch, a float constant is a `node` of kind 33 whose `value` is a
finite number or decimal text.

## What adding the type taught

- A new builtin operation is listed separately in the Python compiler, the
  GUBID compiler generator, both `graph-apply`, and the editor and viewers.
  Change: one table of builtin types and operations that the generators and the
  Python tools read. Do it first when function values or records add builtins.
- Native libraries are listed separately in the standard-library registry, the
  builders, the compiler and the bootstrap script, which missed `float64.c`.
  Fixed for the bootstrap, which now takes every `.c` file of the standard
  library; one registry for the others goes into the same change.
- C runtimes differ: MinGW's `strtod` rounded wrongly. Keep comparing native
  results with Python on large random samples, on all three systems.
- Regenerating `gubid` and its bootstrap seed takes about five minutes and is
  the slowest step of a language change. Write all operations of a feature
  before regenerating once.
