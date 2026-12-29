# JSON library

A JSON reader and writer written in GUBID, authored by
`scripts/generate_json.py` and committed as `gubid/data/tools/json.json`
(library ID 1000, 29 exports). It needs only native standard libraries, and
`gubid` uses its integer part for graph batches.

```sh
python3 -m gubid import json.sqlite gubid/data/tools/json.json
python3 -m gubid library-build json.sqlite --name json
python3 -m gubid library-info json.sqlite          # exports and intentions
```

Import it into your program like any user library (`library_function` with
`build/compiled-data/json.library.json`), see
[AuthoringGuide.md](AuthoringGuide.md).

## Use

`json_parse(bytes)` returns a document handle. Check `json_error` (0 means
success; `json_error_line`, `json_error_column` and `json_error_message`
describe a failure), then start at `json_root`. Release with `json_free`.
`json_create` makes an empty document.

Values are node numbers; 0 means none. `json_kind`: 0 null, 1 false, 2 true,
3 number, 4 string, 5 array, 6 object.

| Task | Functions |
|---|---|
| Navigate | `json_size`, `json_first`, `json_next`, `json_element`, `json_member`, `json_key` |
| Read | `json_text`, `json_is_int`, `json_int`, `json_float` |
| Create | `json_new`, `json_set_string`, `json_set_int`, `json_set_float`, `json_set_kind` |
| Change | `json_append`, `json_put`, `json_remove`, `json_set_root` |
| Write | `json_write(document, node, indent)`; indent -1 is compact |

## Behaviour

- Strict JSON (RFC 8259) in UTF-8: no comments, trailing commas, `NaN` or lone
  surrogates; at most 500 nested arrays and objects.
- A repeated member name keeps the last value at the first position, like Python.
- Numbers keep their text, so any number is written back unchanged.
  `json_int` raises numeric range (18) unless the text is an integer that fits
  int64. `json_float` returns the nearest `float64` and raises 18 for another
  kind of value or a number too large. `json_set_float` writes the shortest text
  that reads back as the same value.
- A wrong node, a wrong kind of parent, a child that is already attached or a
  cycle raises bounds (16).
- Columns are counted in bytes.
- Text returned as `bytes` stays allocated until the program ends.
