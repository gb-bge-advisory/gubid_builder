# Typed aggregate implementation design

Status: an initial executable subset is implemented in registry version 14.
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

`AGGREGATE_TYPE` has ordered reference edges to its field types.
`AGGREGATE_VALUE` has a reference to its aggregate type followed by contained
field expressions. Built-ins 113 and 116 are get and set, respectively, and
their reserved argument-definition IDs are 114-115 and 117-119. Registry
versions before 14 reject these constructs when inspected by the compiler.
The compiler rejects nested or unsupported field types in this subset.

The graph helper supports forward aliases for these operations:

```json
{"op":"aggregate_type", "as":"page_type", "fields":[1, 15]}
{"op":"aggregate_value", "as":"page", "type":"page_type", "values":["number", "data"]}
{"op":"aggregate_get", "as":"number_read", "value":"page", "index":"zero"}
{"op":"aggregate_set", "as":"page_changed", "value":"page", "index":"zero", "field":"new_number"}
{"op":"ensure_builtins", "ids":[113, 116]}
```

`index` refers to an integer constant node, not an inline number. The get and
set built-ins and their definitions must exist or be added with
`ensure_builtins`; required scalar type nodes must also exist. Request semantic
validation for type, field-count, index, activation and scope checking. The
same builders are available in SQLite and native graph staging; native storage
continues to have its separately documented experimental limitations.

Lower values to C99 structs with fixed fields and no exposed layout or padding
guarantee. Emit explicit temporaries so field construction and updates
evaluate left-to-right even when expressions fail or have side effects. An
empty aggregate needs a portable nonempty C representation. Never use a
partially constructed value after an exception. Continue using the existing
error/cleanup paths; aggregate support must not weaken scope checking.

## Library boundary

Aggregate exports use the `gubid-aggregate-values-v1` manifest ABI. Each
aggregate signature type is encoded as `{"aggregate":["int64","text"]}`,
including an empty list for an empty aggregate. Field shape and order are
checked during builds, including transitive requirements. Scalar-only
libraries continue using their existing ABIs; a library with aggregate
exports may also export scalars.

Local graph type IDs are not cross-library identities. An importing program
must explicitly author an external-function prototype using its own aggregate
types, then bind the function without `--manifest`. That prototype is the
intentional local mapping at the boundary. The build compares its field shapes
against the library manifest; nominal distinctions are enforced inside each
program, not shared globally between programs. `library-bind --manifest`
rejects aggregate signatures rather than inventing local type identity.
Generated C uses compatible untagged structures, passed by value with the
existing error return and output-pointer convention. Producer and consumer
must use compatible C compilers, target ABIs and options; matching the recorded
target triple alone does not establish all of those properties. The manifest
is not an authenticity check. Text and bytes keep their existing lifetime
rules across the boundary.

## Delivery and verification

1. Implemented: versioned graph constructs and helper builders, with focused
   malformed-input and version-gate tests.
2. In progress: the initial scalar-field subset implements type checking,
   construction, indexed get/set and C lowering. Tests exercise calls, locals,
   copy updates, empty values, invalid types and indices, and caught errors.
   The GUBID-authored metadata-record codec (source library 36) now groups each
   nullable field's presence flag and value in an aggregate before validating
   and encoding it. Its public scalar ABI and on-disk format are unchanged.
   Expand evaluation-order, cleanup and native-platform validation.
3. Implemented for scalar-field aggregates: versioned manifest and explicit
   prototype binding with static, shared and transitive library tests,
   mismatches and existing scalar manifests. Automatic aggregate prototype
   creation remains unsupported; native Windows execution remains unverified.
4. Add nested types and relevant handle fields only with explicit cycle,
   lifetime and ownership rules. Validate Linux and native Windows separately.

The database and broader roadmap remain incomplete until their own gates pass.
