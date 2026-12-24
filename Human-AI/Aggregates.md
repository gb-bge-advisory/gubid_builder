# Typed aggregate implementation design

Status: design for roadmap phase 1; aggregates are not yet executable.
Structures are fixed-size heterogeneous lists accessed by index, as described
in the answer to question 14 in [Questions.md](Questions.md). They are not a
replacement for either of the future pointer and allocation families.

## Initial value model

- An aggregate type has an ordered, fixed sequence of field types. A field
  index is zero-based in that sequence, not a graph node ID or edge position.
  Graph edge positions order fields and may have gaps; tied positions are
  invalid. The initial implementation supports existing int64, text and
  bytes values; nested aggregate values can be added once cycle and layout
  checks are implemented.
- Aggregate values are independent values. Construction evaluates each field
  expression in order. A get operation yields the indexed field. A set operation
  yields a copy with one field replaced; assigning that result to a variable
  makes the update visible through that variable. This avoids silently
  introducing mutable aliases or pointer-lifetime rules. Text and bytes retain
  their existing immutable-value and storage-lifetime behavior.
- The field index in the initial get/set operations is a compile-time integer
  literal: heterogeneous fields can have different types, so a dynamic index
  would require a separately defined union or dispatch result. Negative or
  out-of-range indices are compile errors. Empty aggregates can be created
  but have no valid field access.
- Aggregate type nodes are nominal within one program: separately declared
  types are distinct even if their field types match. Constructors and field
  updates must match the declared field types. Type diagnostics should report
  the type, expression and field index involved.

## Graph and lowering

Represent type fields with ordered reference edges to type nodes. Represent
construction as a typed value expression with ordered contained field
expressions. Provide indexed get/set as built-in calls rather than adding
human-language operators. Specify reserved IDs, node kinds and version
requirements before enabling them; old registry versions must continue to
reject the new constructs.

Lower values to C99 structs with fixed fields and no exposed layout or padding
guarantee. Emit explicit temporaries so field construction and updates
evaluate left-to-right even when expressions fail or have side effects. An
empty aggregate needs a portable nonempty C representation. Never use a
partially constructed value after an exception. Continue using the existing
error/cleanup paths; aggregate support must not weaken scope checking.

## Library boundary

Do not silently treat local graph IDs as cross-library type IDs. Before
exporting or importing aggregates, define a versioned manifest representation
of field shapes and an explicit binding to the consumer's local nominal type.
Verify shape, order and component ABI at binding and build time. Generated C
types must be compatible across separately compiled translation units, with
matching compiler and target ABI assumptions documented. Existing manifests
and scalar exports must remain compatible. Until that is implemented, reject
aggregate library signatures explicitly instead of producing an unchecked ABI.

## Delivery and verification

1. Add versioned graph constructs and helper builders, with malformed-shape
   and version-gate tests.
2. Implement type checking, construction, indexed get/set and C lowering;
   test ordinary calls, locals, assignments, empty values, invalid types and
   indices, evaluation order, exceptions and cleanup. Exercise the feature in
   a database-related GUBID program.
3. Implement and validate the cross-library manifest and binding ABI; test
   separate compilation, round trips, mismatches and old manifests.
4. Add nested types and relevant handle fields only with explicit cycle,
   lifetime and ownership rules. Validate Linux and native Windows separately.

The database and broader roadmap remain incomplete until their own gates pass.
