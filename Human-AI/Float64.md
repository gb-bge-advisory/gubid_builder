# float64: design and slices

Decisions of the user: [Questions.md](Questions.md) 25 and 26. This is the
implementation plan; nothing of it is implemented yet.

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
   manifests, `graph-apply` (a constant given as decimal text), `inspect`,
   `function-show` and `edit`.
2. The `float64` native library in a new standard-library bundle version.
3. Floating-point numbers in the JSON library.
4. Review what adding the type taught (Questions.md 25).

Generated programs that use it link the C math library (`-lm`) on Linux.
