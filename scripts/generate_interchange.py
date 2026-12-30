"""Author the `export` command of the `gubid` program.

    gubid export DIRECTORY OUTPUT.json

It writes the interchange JSON of a database directory to a new file, with the
same bytes as `python3 -m gubid export` (`gubid/interchange.py`). Rows of a table
follow their IDs. `generate_gubid.py` assembles the program.
"""

from gubid.database import SCHEMA_VERSION
from gubid.interchange import FORMAT, FORMAT_VERSION
from gubid.migration import MIN_EDGE_ID
from gubid.spec import BUILTINS
from scripts.generate_compiler import puts
from scripts.generate_inspector import INT, TEXT, add, arg, call, equal, i, less, open_session, sub, t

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


def interchange_functions(p):
    """Author every function of the export command."""
    row_functions(p)
    table_functions(p)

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
