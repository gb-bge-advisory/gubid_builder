"""Author the `export` and `import` commands of the `gubid` program.

    gubid export DIRECTORY OUTPUT.json
    gubid import DIRECTORY INPUT.json

`export` writes the interchange JSON of a database directory to a new file, with
the same bytes as `python3 -m gubid export` (`gubid/interchange.py`). `import`
creates a new database directory from such a document; it checks the whole
document before creating anything. Only the current schema version is read.
`generate_gubid.py` assembles the program.
"""

from gubid.database import SCHEMA_VERSION
from gubid.interchange import FORMAT, FORMAT_VERSION
from gubid.spec import BUILTINS, NodeKind
from scripts.generate_compiler import puts
from scripts.generate_inspector import (BYTES, INT, TEXT, add, arg, call, equal, i, less, mul, open_session, sub,
                                        t, var)
from scripts.generate_json import throw

INTERCHANGE_IMPORTED = {"write_set_cache": (18, 9)}

SESSION = ("session", INT, "Record session context.")
RECORD = ("record", INT, "Record buffer.")
OUT = ("out", INT, "Text buffer written.")
KEY = ("key", INT, "Record key.")
ROW = (SESSION, RECORD, OUT, KEY)
# The record table of each table of the document, and the writer of one of its rows.
TABLES = {"bytes_constants": (10, "row_of_bytes"), "integer_constants": (4, "row_of_integer"),
          "library_imports": (7, "row_of_import"), "metadata": (1, "row_of_metadata"),
          "public_functions": (6, "row_of_public"), "raw_nodes": (2, "row_of_node"),
          "text_constants": (5, "row_of_text")}


def _bytes(text):
    return call("bytes_of", t(text))


def _field(b, column, *, first=False, row="      "):
    puts(b, arg("out"), ("" if first else ",\n") + f'{row}"{column}": ')


def _number(b, value):
    b.do("show_number", arg("out"), value)


def _word(offset):
    return call("word", arg("record"), i(offset))


def _signed(sign, at):
    return call("signed", arg("record"), i(sign), i(at))


def _nullable(b, present, value):
    some, none = b.when(present)
    _number(some, value)
    puts(none, arg("out"), "null")


def _string(b, at, length):
    b.do("json_string", arg("out"), arg("record"), i(at), length)


def _row(p, name, intention, table):
    """Start a function that loads one record and writes its row without the closing brace."""
    b = p.function(name, intention, ROW)
    b.do("load", arg("session"), arg("record"), i(table) if isinstance(table, int) else table, arg("key"))
    puts(b, arg("out"), "{\n")
    return b


def _close_row(b):
    puts(b, arg("out"), "\n    }")
    b.give(i(0))


def row_functions(p):
    b = _row(p, "row_of_bytes", "Write the row of a bytes constant.", 10)
    _field(b, "node_id", first=True)
    _number(b, arg("key"))
    _field(b, "value")
    puts(b, arg("out"), '"')
    b.do("put_hex", arg("out"), arg("record"), i(16), _word(8))
    puts(b, arg("out"), '"')
    _close_row(b)

    b = _row(p, "row_of_integer", "Write the row of an integer constant.", 4)
    _field(b, "node_id", first=True)
    _number(b, arg("key"))
    _field(b, "value")
    _number(b, _signed(8, 16))
    _close_row(b)

    b = _row(p, "row_of_import", "Write the row of an imported function.", 7)
    _field(b, "bundle_version", first=True)
    _nullable(b, call("byte", arg("record"), i(8)), _word(32))
    _field(b, "external_id")
    _number(b, _word(24))
    _field(b, "library_id")
    _number(b, _word(16))
    _field(b, "local_node_id")
    _number(b, arg("key"))
    _field(b, "source")
    _number(b, call("byte", arg("record"), i(8)))
    _close_row(b)

    b = _row(p, "row_of_metadata", "Write the row of the metadata.", 1)
    for index, column in enumerate(("entry_function_id", "language_version", "library_id")):
        _field(b, column, first=not index)
        _nullable(b, call("byte", arg("record"), i(8 + index)), _signed(11 + index, 16 + 8 * index))
    _field(b, "singleton")
    _number(b, arg("key"))
    _close_row(b)

    b = _row(p, "row_of_public", "Write the row of an exported function.", 6)
    _field(b, "external_id", first=True)
    _nullable(b, call("byte", arg("record"), i(8)), _signed(9, 16))
    _field(b, "node_id")
    _number(b, arg("key"))
    _close_row(b)

    b = _row(p, "row_of_node", "Write the row of a node.", 2)
    _field(b, "activated", first=True)
    _number(b, call("byte", arg("record"), i(9)))
    _field(b, "id")
    _number(b, arg("key"))
    _field(b, "intention")
    _string(b, 32, _word(24))
    _field(b, "kind")
    _number(b, _signed(8, 16))
    _close_row(b)

    b = _row(p, "row_of_text", "Write the row of a text constant.", 5)
    _field(b, "node_id", first=True)
    _number(b, arg("key"))
    _field(b, "value")
    _string(b, 16, _word(8))
    _close_row(b)

    b = p.function("export_edge", "Write the row of an edge.", ROW + (("table", INT, "Edge table."),))
    b.do("load", arg("session"), arg("record"), arg("table"), arg("key"))
    puts(b, arg("out"), "{\n")
    _field(b, "id", first=True)
    _number(b, _signed(8, 16))
    _field(b, "kind")
    _number(b, _word(40))
    _field(b, "position")
    _number(b, _signed(9, 48))
    _field(b, "source_id")
    _number(b, _word(24))
    _field(b, "target_id")
    _number(b, _word(32))
    _close_row(b)


def table_functions(p):
    b = p.function("export_between", "Write what precedes a row of a list, and return the rows written.",
                   (OUT, ("count", INT, "Rows before this one.")), result_intention="Rows including this one.")
    later, first = b.when(arg("count"))
    puts(later, arg("out"), ",\n    ")
    puts(first, arg("out"), "\n    ")
    b.give(add(arg("count"), i(1)))

    b = p.function("export_end", "Close a list of rows.", (OUT, ("count", INT, "Rows written.")))
    some, _ = b.when(arg("count"))
    puts(some, arg("out"), "\n  ")
    puts(b, arg("out"), "]")
    b.give(i(0))

    for column, (table, writer) in TABLES.items():
        b = p.function(f"export_{column}", f"Write the list of {column}.", (SESSION, RECORD, OUT))
        puts(b, arg("out"), f'  "{column}": [')
        count = b.local("count", i(0), "Rows written.")
        key = b.local("key", call("first_key_after", arg("session"), i(table), i(0)), "Record key.")
        loop = b.loop(key)
        loop.assign(count, call("export_between", arg("out"), count))
        loop.do(writer, arg("session"), arg("record"), arg("out"), key)
        loop.assign(key, call("first_key_after", arg("session"), i(table), key))
        b.do("export_end", arg("out"), count)
        b.give(i(0))

    # Table 9 holds the smallest edge ID under key 1 and edge 0 under key 2; table 8 holds the
    # other negative IDs by magnitude, so it is written backwards.
    b = p.function("export_special_edge", "Write one of the two edges of table 9, if present.",
                   (SESSION, RECORD, OUT, KEY, ("count", INT, "Rows before this one.")),
                   result_intention="Rows written so far.")
    present, _ = b.when(less(i(-1), call("load", arg("session"), arg("record"), i(9), arg("key"))))
    total = present.local("total", call("export_between", arg("out"), arg("count")), "Rows with this one.")
    present.do("export_edge", arg("session"), arg("record"), arg("out"), arg("key"), i(9))
    present.give(total)
    b.give(arg("count"))

    b = p.function("export_edges", "Write the list of edges in the order of their IDs.", (SESSION, RECORD, OUT))
    puts(b, arg("out"), '  "edges": [')
    count = b.local("count", call("export_special_edge", arg("session"), arg("record"), arg("out"), i(1), i(0)),
                    "Rows written.")
    negative = b.local("negative", call("vector", i(0)), "Keys of the negative edges.")
    key = b.local("key", call("first_key_after", arg("session"), i(8), i(0)), "Record key.")
    loop = b.loop(key)
    loop.do("push", negative, key)
    loop.assign(key, call("first_key_after", arg("session"), i(8), key))
    at = b.local("at", call("size", negative), "Negative edges left.")
    loop = b.loop(at)
    loop.assign(at, sub(at, i(1)))
    loop.assign(count, call("export_between", arg("out"), count))
    loop.do("export_edge", arg("session"), arg("record"), arg("out"), call("item", negative, at), i(8))
    b.do("release", negative)
    b.assign(count, call("export_special_edge", arg("session"), arg("record"), arg("out"), i(2), count))
    b.assign(key, call("first_key_after", arg("session"), i(3), i(0)))
    loop = b.loop(key)
    loop.assign(count, call("export_between", arg("out"), count))
    loop.do("export_edge", arg("session"), arg("record"), arg("out"), key, i(3))
    loop.assign(key, call("first_key_after", arg("session"), i(3), key))
    b.do("export_end", arg("out"), count)
    b.give(i(0))


IMP = ("imp", INT, "Import context.")
ROW_NODE = ("row", INT, "Row object.")
NAME = ("name", TEXT, "Column name.")
TABLE = ("table", TEXT, "Table name.")
# Words of the import context. SESSION is 0 while the document is only checked.
(IMP_DOC, IMP_SESSION, IMP_RECORD, IMP_BYTES, IMP_LARGEST, *IMP_VECTORS) = range(17)
(IMP_NODES, IMP_KINDS, IMP_SOURCES, IMP_TARGETS, IMP_EDGES, IMP_INTEGERS, IMP_TEXTS, IMP_BLOBS, IMP_PUBLIC,
 IMP_IMPORTS, IMP_EXTERNALS, _SPARE) = IMP_VECTORS
NULL, NUMBER, STRING, ARRAY, OBJECT = 0, 3, 4, 5, 6


def _set(b, slot, value):
    b.do("store_word", arg("imp"), i(8 * slot), value)


def _ctx_word(slot):
    return call("word", arg("imp"), i(8 * slot))


def _join(*parts):
    result = None
    for part in parts:
        part = _bytes(part) if isinstance(part, str) else part
        result = part if result is None else call("concat", result, part)
    return result


def _named(name):
    return call("bytes_of", name)


def _decimal(value):
    return call("bytes_of", call("format", value))


def _refuse(b, condition, *parts):
    """Stop the import when the condition holds."""
    bad, _ = b.when(condition)
    bad.do("import_refuse", _join(*parts))


def _doc():
    return _ctx_word(IMP_DOC)


def _record(b, length):
    """Return the record buffer, resized and zeroed."""
    buffer = b.local("buffer", _ctx_word(IMP_RECORD), "Record buffer.")
    b.do("resize", buffer, length)
    b.do("fill", buffer, i(0), length, i(0))
    return buffer


def _magnitude(b, value, prefix=""):
    """Return the sign and the stored magnitude of a signed number."""
    sign = b.local(f"{prefix}sign", i(0), "1 for a negative value.")
    magnitude = b.local(f"{prefix}magnitude", value, "Stored magnitude.")
    negative, _ = b.when(less(value, i(0)))
    negative.assign(sign, i(1))
    negative.assign(magnitude, sub(i(-1), value))
    return sign, magnitude


def import_helpers(p):
    b = p.function("import_refuse", "Report an invalid document and stop.", (("message", BYTES, "What is wrong."),))
    b.do("error", call("text_of", _join("Error: ", arg("message"), "\n")))
    throw(p, b, BUILTINS["binary_format_exception"])

    b = p.function("import_member", "Return the member of a row, or refuse the row.",
                   (IMP, ROW_NODE, NAME, TABLE), result_intention="Member node.")
    found = b.local("found", call("json_find", _doc(), arg("row"), call("bytes_of", arg("name"))), "Member.")
    _refuse(b, equal(found, i(0)), "Invalid ", _named(arg("table")), " row")
    b.give(found)

    b = p.function("import_int", "Return an integer column of a row.", (IMP, ROW_NODE, NAME, TABLE),
                   result_intention="The integer.")
    node = b.local("node", call("import_member", arg("imp"), arg("row"), arg("name"), arg("table")), "Member.")
    bad = ("Invalid value for ", _named(arg("table")), ".", _named(arg("name")))
    _refuse(b, {"not": equal(call("json_kind", _doc(), node), i(NUMBER))}, *bad)
    _refuse(b, {"not": call("json_is_int", _doc(), node)}, *bad)
    b.give(call("json_int", _doc(), node))

    b = p.function("import_string", "Return a string column of a row.", (IMP, ROW_NODE, NAME, TABLE),
                   result=BYTES, result_intention="The UTF-8 bytes.")
    node = b.local("node", call("import_member", arg("imp"), arg("row"), arg("name"), arg("table")), "Member.")
    _refuse(b, {"not": equal(call("json_kind", _doc(), node), i(STRING))}, "Invalid value for ",
            _named(arg("table")), ".", _named(arg("name")))
    b.give(call("json_text", _doc(), node))

    b = p.function("import_present", "Say whether a nullable column of a row has a value.",
                   (IMP, ROW_NODE, NAME, TABLE), result_intention="1 when not null.")
    node = b.local("node", call("import_member", arg("imp"), arg("row"), arg("name"), arg("table")), "Member.")
    null, _ = b.when(equal(call("json_kind", _doc(), node), i(NULL)))
    null.give(i(0))
    b.give(i(1))

    b = p.function("import_unique", "Add a key to a sorted vector, refusing a repeated one.",
                   (("keys", INT, "Sorted vector."), ("key", INT, "Key."), TABLE))
    added = b.local("added", call("add_sorted", arg("keys"), arg("key")), "1 when new.")
    _refuse(b, {"not": added}, "Duplicate key in ", _named(arg("table")), ": ", _decimal(arg("key")))
    b.give(i(0))

    b = p.function("import_node", "Return the index of a node, or -1.", (IMP, ("id", INT, "Node ID.")),
                   result_intention="Index among the sorted IDs.")
    nodes = b.local("nodes", _ctx_word(IMP_NODES), "Node IDs.")
    index = b.local("index", call("lower_bound", nodes, arg("id")), "Index.")
    inside, _ = b.when(less(index, call("size", nodes)))
    found, _ = inside.when(equal(call("item", nodes, index), arg("id")))
    found.give(index)
    b.give(i(-1))

    b = p.function("import_reference", "Return the kind of a referenced node, refusing a missing one.",
                   (IMP, ("id", INT, "Node ID."), TABLE), result_intention="Node kind.")
    index = b.local("index", call("import_node", arg("imp"), arg("id")), "Index.")
    _refuse(b, equal(index, i(-1)), "A ", _named(arg("table")), " record references missing node ",
            _decimal(arg("id")))
    b.give(call("item", _ctx_word(IMP_KINDS), index))

    b = p.function("import_put", "Count a record and, while writing, store it.",
                   (IMP, ("table", INT, "Record table."), KEY, ("length", INT, "Record bytes."),
                    ("new", INT, "1 when the key is absent.")))
    _set(b, IMP_BYTES, add(_ctx_word(IMP_BYTES), add(arg("length"), i(32))))
    need = b.local("need", add({"divide": [arg("length"), i(2048)]}, i(1)), "Pages the record may stage.")
    larger, _ = b.when(less(_ctx_word(IMP_LARGEST), need))
    _set(larger, IMP_LARGEST, need)
    session = b.local("session", _ctx_word(IMP_SESSION), "Record session, or 0.")
    writing, _ = b.when(session)
    writing.do("put_record", session, arg("table"), arg("key"), _ctx_word(IMP_RECORD), arg("length"),
               arg("new"))
    b.give(i(0))


def import_rows(p):
    # Every row function holds its table name in this local.
    row_table = var("table")

    def row(name, intention, columns):
        b = p.function(name, intention, (IMP, ROW_NODE))
        table = b.local("table", t(name[len("import_"):]), "Table name.", TEXT)
        bad = {"not": equal(call("json_kind", _doc(), arg("row")), i(OBJECT))}
        _refuse(b, bad, "Invalid ", _named(table), " row")
        _refuse(b, {"not": equal(call("json_size", _doc(), arg("row")), i(columns))}, "Invalid ",
                _named(table), " row")
        return b

    def local_int(b, variable, column):
        return b.local(variable, call("import_int", arg("imp"), arg("row"), t(column), row_table),
                       f"Column {column}.")

    def invalid(b, condition, column):
        _refuse(b, condition, "Invalid value for ", _named(row_table), ".", column)

    def unique(b, keys, key):
        checking, _ = b.when({"not": _ctx_word(IMP_SESSION)})
        checking.do("import_unique", keys, key, row_table)

    def reference(b, key):
        return call("import_reference", arg("imp"), key, row_table)

    b = row("import_raw_nodes", "Check, and while writing store, a node row.", 4)
    node = local_int(b, "id", "id")
    invalid(b, less(node, i(1)), "id")
    kind = local_int(b, "kind", "kind")
    active = local_int(b, "activated", "activated")
    invalid(b, {"or": [less(active, i(0)), less(i(1), active)]}, "activated")
    text = b.local("intention", call("import_string", arg("imp"), arg("row"), t("intention"), row_table),
                   "Intention.", BYTES)
    checking, _ = b.when({"not": _ctx_word(IMP_SESSION)})
    nodes = checking.local("nodes", _ctx_word(IMP_NODES), "Node IDs.")
    at = checking.local("index", call("lower_bound", nodes, node), "Where the ID goes.")
    inside, _ = checking.when(less(at, call("size", nodes)))
    _refuse(inside, equal(call("item", nodes, at), node), "Duplicate key in raw_nodes: ", _decimal(node))
    checking.do("insert", nodes, at, node)
    checking.do("insert", _ctx_word(IMP_KINDS), at, kind)
    length = b.local("length", call("length", text), "Bytes.")
    total = b.local("total", add(length, i(32)), "Record length.")
    buffer = _record(b, total)
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDN01"))
    sign, magnitude = _magnitude(b, kind)
    b.do("store_word", buffer, i(8), add(sign, mul(active, i(256))))
    b.do("store_word", buffer, i(16), magnitude)
    b.do("store_word", buffer, i(24), length)
    b.do("copy_bytes", buffer, i(32), text)
    b.do("import_put", arg("imp"), i(2), node, total, i(1))
    b.give(i(0))

    b = row("import_metadata", "Check, and while writing store, the metadata row.", 4)
    singleton = local_int(b, "singleton", "singleton")
    invalid(b, {"not": equal(singleton, i(1))}, "singleton")
    buffer = _record(b, i(40))
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDM01"))
    for index, column in enumerate(("entry_function_id", "language_version", "library_id")):
        present = b.local(f"present_{index}", call("import_present", arg("imp"), arg("row"), t(column),
                                                   row_table), "1 when not null.")
        given, _ = b.when(present)
        value = local_int(given, f"value_{index}", column)
        if index == 2:
            invalid(given, less(value, i(1)), column)
        if index == 0:
            given.do("import_reference", arg("imp"), value, t("entry function"))
        sign, magnitude = _magnitude(given, value)
        given.do("set_byte", buffer, i(8 + index), i(1))
        given.do("set_byte", buffer, i(11 + index), sign)
        given.do("store_word", buffer, i(16 + 8 * index), magnitude)
    b.do("import_put", arg("imp"), i(1), i(1), i(40), i(0))
    b.give(i(0))

    b = row("import_edges", "Check, and while writing store, an edge row.", 5)
    edge = local_int(b, "id", "id")
    source = local_int(b, "source_id", "source_id")
    target = local_int(b, "target_id", "target_id")
    kind = local_int(b, "kind", "kind")
    position = local_int(b, "position", "position")
    invalid(b, {"and": [{"not": equal(kind, i(1))}, {"not": equal(kind, i(2))}]}, "kind")
    invalid(b, less(source, i(0)), "source_id")
    invalid(b, {"and": [equal(source, i(0)), equal(kind, i(2))]}, "kind")
    unique(b, _ctx_word(IMP_EDGES), edge)
    checking, _ = b.when({"not": _ctx_word(IMP_SESSION)})
    to = checking.local("to", call("import_node", arg("imp"), target), "Target index.")
    _refuse(checking, equal(to, i(-1)), "Edge ", _decimal(edge), " has a missing target ", _decimal(target))
    rooted, _ = checking.when(source)
    start = rooted.local("start", call("import_node", arg("imp"), source), "Source index.")
    _refuse(rooted, equal(start, i(-1)), "Edge ", _decimal(edge), " has a missing source ", _decimal(source))
    contained, _ = rooted.when(equal(kind, i(1)))
    contained.do("push", _ctx_word(IMP_SOURCES), start)
    contained.do("push", _ctx_word(IMP_TARGETS), to)
    buffer = _record(b, i(56))
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDE01"))
    sign, magnitude = _magnitude(b, edge)
    position_sign, position_magnitude = _magnitude(b, position, "position_")
    b.do("store_word", buffer, i(8), add(sign, mul(position_sign, i(256))))
    b.do("store_word", buffer, i(16), magnitude)
    b.do("store_word", buffer, i(24), source)
    b.do("store_word", buffer, i(32), target)
    b.do("store_word", buffer, i(40), kind)
    b.do("store_word", buffer, i(48), position_magnitude)
    b.do("import_put", arg("imp"), call("ga_edge_table", edge), call("ga_edge_key", edge), i(56), i(1))
    b.give(i(0))

    def constant(name, keys, columns_kinds, description):
        b = row(name, f"Check, and while writing store, {description} row.", 2)
        node = local_int(b, "node_id", "node_id")
        unique(b, _ctx_word(keys), node)
        kind = b.local("kind", reference(b, node), "Node kind.")
        unlike = [{"not": equal(kind, i(int(allowed)))} for allowed in columns_kinds]
        _refuse(b, unlike[0] if len(unlike) == 1 else {"and": unlike},
                _named(row_table), " node ", _decimal(node), " has incompatible kind ", _decimal(kind))
        return b, node

    b, node = constant("import_integer_constants", IMP_INTEGERS,
                       (NodeKind.INTEGER_CONSTANT, NodeKind.FLOAT64_CONSTANT), "an integer constant")
    value = local_int(b, "value", "value")
    buffer = _record(b, i(24))
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDI01"))
    sign, magnitude = _magnitude(b, value)
    b.do("store_word", buffer, i(8), sign)
    b.do("store_word", buffer, i(16), magnitude)
    b.do("import_put", arg("imp"), i(4), node, i(24), i(1))
    b.give(i(0))

    for name, table, keys, kinds, magic, binary in (
            ("import_text_constants", 5, IMP_TEXTS, (NodeKind.TEXT_CONSTANT, NodeKind.RECORD_FIELD), "GUBIDT01",
             False),
            ("import_bytes_constants", 10, IMP_BLOBS, (NodeKind.BYTES_CONSTANT,), "GUBIDB01", True)):
        b, node = constant(name, keys, kinds, "a bytes constant" if binary else "a text constant")
        value = b.local("value", call("import_string", arg("imp"), arg("row"), t("value"), row_table),
                        "Value.", BYTES)
        if binary:
            invalid(b, {"not": call("ga_hex", value)}, "value")
            value = b.local("data", call("from_hex", call("text_of", value)), "Decoded bytes.", BYTES)
        length = b.local("length", call("length", value), "Bytes.")
        total = b.local("total", add(length, i(16)), "Record length.")
        buffer = _record(b, total)
        b.do("copy_bytes", buffer, i(0), _bytes(magic))
        b.do("store_word", buffer, i(8), length)
        b.do("copy_bytes", buffer, i(16), value)
        b.do("import_put", arg("imp"), i(table), node, total, i(1))
        b.give(i(0))

    b = row("import_public_functions", "Check, and while writing store, an exported function row.", 2)
    node = local_int(b, "node_id", "node_id")
    unique(b, _ctx_word(IMP_PUBLIC), node)
    b.do("import_reference", arg("imp"), node, row_table)
    buffer = _record(b, i(24))
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDP01"))
    present = b.local("present", call("import_present", arg("imp"), arg("row"), t("external_id"),
                                      row_table), "1 when not null.")
    given, _ = b.when(present)
    external = local_int(given, "external", "external_id")
    invalid(given, less(external, i(1)), "external_id")
    unique(given, _ctx_word(IMP_EXTERNALS), external)
    given.do("set_byte", buffer, i(8), i(1))
    given.do("store_word", buffer, i(16), external)
    b.do("import_put", arg("imp"), i(6), node, i(24), i(1))
    b.give(i(0))

    b = row("import_library_imports", "Check, and while writing store, an imported function row.", 5)
    node = local_int(b, "local_node_id", "local_node_id")
    library = local_int(b, "library_id", "library_id")
    invalid(b, less(library, i(1)), "library_id")
    external = local_int(b, "external_id", "external_id")
    invalid(b, less(external, i(1)), "external_id")
    standard = local_int(b, "source", "source")
    invalid(b, {"or": [less(standard, i(0)), less(i(1), standard)]}, "source")
    present = b.local("present", call("import_present", arg("imp"), arg("row"), t("bundle_version"),
                                      row_table), "1 when not null.")
    invalid(b, {"not": equal(present, standard)}, "bundle_version")
    bundle = b.local("bundle", i(0), "Bundle version, or 0.")
    given, _ = b.when(present)
    given.assign(bundle, call("import_int", arg("imp"), arg("row"), t("bundle_version"), row_table))
    invalid(given, less(bundle, i(1)), "bundle_version")
    unique(b, _ctx_word(IMP_IMPORTS), node)
    b.do("import_reference", arg("imp"), node, row_table)
    buffer = _record(b, i(40))
    b.do("copy_bytes", buffer, i(0), _bytes("GUBIDL01"))
    b.do("store_word", buffer, i(8), mul(standard, i(257)))
    b.do("store_word", buffer, i(16), library)
    b.do("store_word", buffer, i(24), external)
    b.do("store_word", buffer, i(32), bundle)
    b.do("import_put", arg("imp"), i(7), node, i(40), i(1))
    b.give(i(0))


def import_checks(p):
    b = p.function("import_acyclic", "Refuse a containment cycle.", (IMP,))
    nodes = b.local("nodes", call("size", _ctx_word(IMP_NODES)), "Number of nodes.")
    sources = b.local("sources", _ctx_word(IMP_SOURCES), "Parent of each containment edge.")
    targets = b.local("targets", _ctx_word(IMP_TARGETS), "Child of each containment edge.")
    edges = b.local("edges", call("size", sources), "Number of containment edges.")
    heads = b.local("heads", call("allocate", add(mul(nodes, i(8)), i(8))), "Last edge of each parent, plus 1.")
    b.do("fill", heads, i(0), add(mul(nodes, i(8)), i(8)), i(0))
    parents = b.local("parents", call("allocate", add(mul(nodes, i(8)), i(8))), "Parents left of each node.")
    b.do("fill", parents, i(0), add(mul(nodes, i(8)), i(8)), i(0))
    links = b.local("links", call("allocate", add(mul(edges, i(8)), i(8))), "Previous edge of the parent.")
    at = b.local("at", i(0), "Edge linked.")
    loop = b.loop(less(at, edges))
    source = loop.local("source", call("item", sources, at), "Parent.")
    target = loop.local("target", call("item", targets, at), "Child.")
    loop.do("store_word", links, mul(at, i(8)), call("word", heads, mul(source, i(8))))
    loop.do("store_word", heads, mul(source, i(8)), add(at, i(1)))
    loop.do("store_word", parents, mul(target, i(8)), add(call("word", parents, mul(target, i(8))), i(1)))
    loop.assign(at, add(at, i(1)))
    queue = b.local("queue", call("vector", i(0)), "Nodes without remaining parents.")
    node = b.local("node", i(0), "Node examined.")
    loop = b.loop(less(node, nodes))
    root, _ = loop.when(equal(call("word", parents, mul(node, i(8))), i(0)))
    root.do("push", queue, node)
    loop.assign(node, add(node, i(1)))
    done = b.local("done", i(0), "Nodes removed.")
    loop = b.loop(less(done, call("size", queue)))
    edge = loop.local("edge", call("word", heads, mul(call("item", queue, done), i(8))), "Child edge.")
    children = loop.loop(edge)
    child = children.local("child", call("item", targets, sub(edge, i(1))), "Child.")
    left = children.local("left", sub(call("word", parents, mul(child, i(8))), i(1)), "Parents left.")
    children.do("store_word", parents, mul(child, i(8)), left)
    free, _ = children.when(equal(left, i(0)))
    free.do("push", queue, child)
    children.assign(edge, call("word", links, mul(sub(edge, i(1)), i(8))))
    loop.assign(done, add(done, i(1)))
    cyclic, _ = b.when(less(done, nodes))
    node2 = cyclic.local("stuck", i(0), "A node left on or below a cycle.")
    seek = cyclic.loop(equal(call("word", parents, mul(node2, i(8))), i(0)))
    seek.assign(node2, add(node2, i(1)))
    cyclic.do("import_refuse", _join("Containment cycle: node ",
                                     _decimal(call("item", _ctx_word(IMP_NODES), node2)),
                                     " is on or below a cycle"))
    b.give(i(0))


def import_passes(p):
    b = p.function("import_commit", "Commit the staged records and open the next transaction.",
                   (IMP, ("directory", BYTES, "Database directory."), ("change", INT, "Handles of the change."),
                    ("capacity", INT, "Pages of the write set.")))
    write_set = b.local("write_set", call("word", arg("change"), i(16)), "Write set.")
    number = b.local("number", call("word", arg("change"), i(8)), "Transaction number.")
    # A committed write set is inactive, so its cache is read first.
    cache = b.local("cache", call("write_set_cache", write_set), "Page cache.")
    b.do("flush", call("word", arg("change"), i(24)))
    b.do("commit", arg("directory"), call("word", arg("change"), i(0)), number, write_set)
    b.do("release_write_set", write_set)
    fresh = b.local("fresh", call("write_set_create", cache, arg("capacity")), "New write set.")
    session = b.local("session", call("context_new", fresh, call("page_count", cache)), "Record session.")
    b.do("store_word", arg("change"), i(8), add(number, i(1)))
    b.do("store_word", arg("change"), i(16), fresh)
    b.do("store_word", arg("change"), i(24), session)
    _set(b, IMP_SESSION, session)
    b.give(i(0))

    b = p.function("import_tables", "Check, and while writing store, every row of the document.",
                   (IMP, ("directory", BYTES, "Database directory."), ("change", INT, "Handles of the change, or 0."),
                    ("capacity", INT, "Pages of the write set.")))
    root = b.local("root", call("json_root", _doc()), "Document object.")
    for name in ("raw_nodes", "metadata", "edges", "integer_constants", "text_constants", "bytes_constants",
                 "public_functions", "library_imports"):
        rows = b.local(f"{name}_rows", call("json_find", _doc(), root, _bytes(name)), f"The {name}.")
        _refuse(b, {"not": equal(call("json_kind", _doc(), rows), i(ARRAY))}, name, " must be a list")
        if name == "metadata":
            _refuse(b, {"not": equal(call("json_size", _doc(), rows), i(1))}, "Expected exactly one metadata row")
        row = b.local(f"{name}_row", call("json_first", _doc(), rows), "Row.")
        loop = b.loop(row)
        loop.do(f"import_{name}", arg("imp"), row)
        writing, _ = loop.when(arg("change"))
        staged = writing.local("staged", call("staged_pages", call("word", arg("change"), i(16))), "Staged.")
        full, _ = writing.when(less(sub(sub(arg("capacity"), i(64)), _ctx_word(IMP_LARGEST)), staged))
        full.do("import_commit", arg("imp"), arg("directory"), arg("change"), arg("capacity"))
        loop.assign(row, call("json_next", _doc(), row))
    b.give(i(0))

    b = p.function("import_header", "Check the format and the fields of the document.", (IMP,))
    root = b.local("root", call("json_root", _doc()), "Document.")
    _refuse(b, {"not": equal(call("json_kind", _doc(), root), i(OBJECT))}, "Invalid interchange document fields")
    fields = ("format", "format_version", "schema_version", "edges", *TABLES)
    _refuse(b, {"not": equal(call("json_size", _doc(), root), i(len(fields)))},
            "Invalid interchange document fields")
    for name in fields:
        _refuse(b, {"not": call("json_find", _doc(), root, _bytes(name))}, "Invalid interchange document fields")
    wrong = "Unsupported interchange format or schema version"
    form = b.local("form", call("json_find", _doc(), root, _bytes("format")), "Format.")
    _refuse(b, {"not": equal(call("json_kind", _doc(), form), i(STRING))}, wrong)
    _refuse(b, {"not": call("equals", call("json_text", _doc(), form), _bytes(FORMAT))}, wrong)
    for name, expected in (("format_version", FORMAT_VERSION), ("schema_version", SCHEMA_VERSION)):
        value = b.local(name, call("json_find", _doc(), root, _bytes(name)), "Version.")
        _refuse(b, {"not": equal(call("json_kind", _doc(), value), i(NUMBER))}, wrong)
        _refuse(b, {"not": call("json_is_int", _doc(), value)}, wrong)
        _refuse(b, {"not": equal(call("json_int", _doc(), value), i(expected))}, wrong)
    b.give(i(0))

    b = p.function("import_context", "Create the context of an import.", (("doc", INT, "Parsed document."),),
                   result_intention="Context.")
    size = 8 * (IMP_VECTORS[-1] + 1)
    imp = b.local("context", call("allocate", i(size)), "Context.")
    b.do("fill", imp, i(0), i(size), i(0))
    b.do("store_word", imp, i(8 * IMP_DOC), arg("doc"))
    b.do("store_word", imp, i(8 * IMP_RECORD), call("allocate", i(4096)))
    for slot in IMP_VECTORS[:-1]:
        b.do("store_word", imp, i(8 * slot), call("vector", i(0)))
    b.give(imp)

    b = p.function("import_command", "Run import DIRECTORY INPUT.json: create a database directory from "
                   "interchange JSON.", result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(3))})
    wrong.do("error", t("usage: gubid import DIRECTORY INPUT.json\n"))
    wrong.give(i(2))
    directory = b.local("directory", call("argument", i(1)), "Database directory.", TEXT)
    text = b.local("text", call("read_file", call("argument", i(2))), "Document bytes.", BYTES)
    doc = b.local("doc", call("json_parse", text), "Parsed document.")
    broken, _ = b.when(call("json_error", doc))
    broken.do("error", call("text_of", _join(
        "Error: ", call("json_error_message", doc), ": line ", _decimal(call("json_error_line", doc)),
        " column ", _decimal(call("json_error_column", doc)), "\n")))
    broken.give(i(2))
    status = b.local("status", i(2), "Exit status.")
    body, _ = b.attempt(BUILTINS["binary_format_exception"])
    imp = body.local("imp", call("import_context", doc), "Context.")
    body.do("import_header", imp)
    body.do("import_tables", imp, call("bytes_of", directory), i(0), i(0))
    body.do("import_acyclic", imp)
    failed, _ = body.when(call("create_store", directory))
    failed.give(i(1))
    # The write set holds one chunk; the file is grown once to hold every record.
    pages = body.local("pages", add(i(96), {"divide": [call("word", imp, i(8 * IMP_BYTES)), i(1024)]}),
                       "Pages wanted.")
    largest = body.local("largest", call("word", imp, i(8 * IMP_LARGEST)), "Pages of the largest record.")
    capacity = body.local("capacity", add(i(512), largest), "Pages of one chunk.")
    wanted = body.local("wanted", pages, "Pages to reserve.")
    small, _ = body.when(less(wanted, capacity))
    small.assign(wanted, capacity)
    change = body.local("change", call("open_change", call("bytes_of", directory), add(wanted, i(32))),
                        "Handles of the change.")
    unsupported, _ = body.when({"not": change})
    unsupported.give(i(1))
    first = body.local("first_set", call("word", change, i(16)), "Write set reserving the pages.")
    cache = body.local("cache", call("write_set_cache", first), "Page cache.")
    body.do("release_write_set", first)
    fresh = body.local("fresh", call("write_set_create", cache, capacity), "Write set of a chunk.")
    session = body.local("session", call("context_new", fresh, call("page_count", cache)), "Record session.")
    body.do("store_word", change, i(16), fresh)
    body.do("store_word", change, i(24), session)
    body.do("store_word", imp, i(8 * IMP_SESSION), session)
    body.do("import_tables", imp, call("bytes_of", directory), change, capacity)
    body.do("import_commit", imp, call("bytes_of", directory), change, capacity)
    body.write("Imported GUBID database: ", directory, "\n")
    body.assign(status, i(0))
    b.give(status)


def interchange_functions(p):
    """Author every function of the export and import commands."""
    row_functions(p)
    table_functions(p)
    import_helpers(p)
    import_rows(p)
    import_checks(p)
    import_passes(p)

    b = p.function("export_command", "Run export DIRECTORY OUTPUT.json: write the interchange JSON.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(3))})
    wrong.do("error", t("usage: gubid export DIRECTORY OUTPUT.json\n"))
    wrong.give(i(2))
    session, record = open_session(b, "the exporter", call("argument", i(1)))
    out = b.local("out", call("text_buffer"), "The document.")
    puts(b, out, "{\n")

    def table(name):
        b.do(f"export_{name}", session, record, out)
        puts(b, out, ",\n")

    table("bytes_constants")
    table("edges")
    puts(b, out, f'  "format": "{FORMAT}",\n  "format_version": {FORMAT_VERSION},\n')
    for name in ("integer_constants", "library_imports", "metadata", "public_functions", "raw_nodes"):
        table(name)
    puts(b, out, f'  "schema_version": {SCHEMA_VERSION},\n')
    b.do("export_text_constants", session, record, out)
    puts(b, out, "\n}\n")
    path = b.local("path", call("argument", i(2)), "File to create.", TEXT)
    written, exists = b.attempt(BUILTINS["already_exists_exception"])
    written.do("write_file", path, out)
    exists.do("error", call("text_of", call("concat", call("concat", _bytes("Error: "), call("bytes_of", path)),
                                            _bytes(" already exists\n"))))
    exists.give(i(1))
    b.give(i(0))
