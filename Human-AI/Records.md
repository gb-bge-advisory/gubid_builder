# Records and variants: design and slices

Decisions of the user: [Questions.md](Questions.md) 29 and 30. Starting point:
[Aggregates.md](Aggregates.md), where a field is known only by its index, so
programs compute offsets and indices by hand (the main obstacle left open by
the [evaluations](../evaluation/results.md)). All three slices are implemented;
variants cannot yet cross library boundaries.

## Design

- Field: new node kind `RECORD_FIELD`. Its value is the field name (stored in
  `text_constants`), it has one reference edge to its type, and an intention.
  No new table or store record.
- An `AGGREGATE_TYPE` edge may target a type, as today, or a field. Names are
  unique within one type.
- `aggregate_get` and `aggregate_set` take as index an integer constant, as
  today, or a reference to a field of the value's type. The compiler turns the
  field into its position, so the generated C does not change.
- Existing programs stay valid and compile to the same C.
- In a graph batch, an entry of `aggregate_type.fields` may be
  `{"as": "price_field", "name": "price", "type": 128, "intention": "..."}`;
  `"index": "price_field"` then names the field.
- `function-show` prints the field as `.price`; `inspect` shows the name.
- Variants (language version 26): `VARIANT_TYPE` has `RECORD_FIELD`-like case
  nodes, `VARIANT_VALUE` builds one case, and the `MATCH` statement with its
  `MATCH_ARM` nodes is accepted only when every case is handled exactly once. An
  optional value is a variant with two cases. A variant compiles to a tag and a
  union. It cannot yet be an aggregate field or cross a library boundary.

## Slices

Each slice is a whole feature in both compilers and both `graph-apply`
(unless [Questions.md](Questions.md) later says otherwise) and passes the full
suite.

1. Language version 25: named fields, as above, with validation, interchange,
   both viewers and the authoring guide.
2. Records across libraries: the manifest carries field names and intentions,
   and `library_function` with a manifest creates the local record types, so an
   importing program no longer declares matching prototypes by hand. The names
   travel in the intentions compiled into the library; manifest signatures and
   the ABI are unchanged. The native `gubid graph-apply` imports only scalar
   signatures; importing records still needs `python3 -m gubid graph-apply`.
3. Variants and `match`, including optional values.
