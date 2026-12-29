"""Generate the read-only inspector of a GUBID database directory, written in GUBID.

The program reads the stored trees itself with the database libraries (file,
page cache, write set, B+tree and record store); no Python or SQLite runs when it
does. It holds the writer's exclusive lock, never writes, and refuses a database
with a leftover journal, which the Python tools recover. It is authored with
graph-apply operations and written to gubid/data/tools/inspector.json.

    inspector DIRECTORY          the library, entry and public functions
    inspector DIRECTORY NODE     one node, its value and its outgoing edges
"""

import json
from pathlib import Path
import tempfile

from gubid.helper import apply_batch
from gubid.interchange import export_json
from gubid.database import initialize
from gubid.native_build import _build_catalog_libraries
from scripts.generate_record_store import CONTEXT, FIRST_ROOT

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "gubid" / "data" / "tools" / "inspector.json"
LIBRARIES = (11, 18, 81, 82)

INT, TEXT, BYTES = 1, 5, 15
STANDARD = {  # name: library, operation, parameters, intention
    "count": (84, 1, 0), "argument": (84, 2, 1), "output": (84, 3, 1), "error": (84, 4, 1),
    "format": (84, 6, 1), "parse": (84, 7, 1), "read_file": (4, 1, 1),
    "length": (3, 3, 1), "get": (3, 4, 2), "slice": (3, 5, 3), "concat": (3, 6, 2), "equals": (3, 8, 2),
    "bytes_of": (3, 10, 1), "text_of": (3, 11, 1), "u8": (3, 24, 1),
    "allocate": (6, 10, 1), "byte": (6, 12, 2), "resize": (6, 16, 2), "word": (6, 28, 2),
    "open_file": (6, 1, 2), "lock_file": (6, 8, 2), "find_journal": (6, 25, 4),
}
IMPORTED = {  # name: library, operation
    "cache_create": (11, 1), "write_set_create": (18, 1),
    "next_leaf": (81, 7), "read_record": (82, 4), "store_word": (9, 15),
}


def i(value):
    return {"int": value}


def t(value):
    return {"text": value}


def var(name):
    return {"var": name}


def arg(name):
    return {"arg": name}


def call(function, *values):
    return {"call": function, "args": list(values)}


def add(left, right):
    return {"add": [left, right]}


def sub(left, right):
    return {"subtract": [left, right]}


def mul(left, right):
    return {"multiply": [left, right]}


def less(left, right):
    return {"less": [left, right]}


def equal(left, right):
    return {"equal": [left, right]}


class Program:
    def __init__(self):
        self.operations = []
        self.names = 0
        self.scope = {}

    def name(self, prefix):
        self.names += 1
        return f"{prefix}{self.names}"

    def declare(self, name):
        """Give a variable or parameter of the current function a batch-unique alias."""
        self.scope[name] = self.name(f"{name}_")
        return self.scope[name]

    def resolve(self, value):
        if isinstance(value, list):
            return [self.resolve(item) for item in value]
        if not isinstance(value, dict):
            return value
        if set(value) in ({"var"}, {"arg"}):
            return {key: self.scope[name] for key, name in value.items()}
        return {key: self.resolve(item) for key, item in value.items()}

    def op(self, operation, **fields):
        if "variable" in fields:
            fields["variable"] = self.scope[fields["variable"]]
        self.operations.append({"op": operation, **{key: self.resolve(item) for key, item in fields.items()}})

    def function(self, name, intention, parameters=(), result=INT, result_intention="Always 0."):
        body, ghost, returned = self.name("body"), self.name("ghost"), self.name("returned")
        self.scope = {}
        self.op("function", **{"as": name}, body_as=body, return_as=ghost, return_argument_as=returned,
                result_type=result, intention=intention, result_intention=result_intention,
                return_argument_intention=result_intention,
                arguments=[{"as": self.declare(item), "type": kind, "intention": text}
                           for item, kind, text in parameters])
        return Block(self, body, (ghost, returned))


class Block:
    def __init__(self, program, name, result):
        self.program, self.name, self.result = program, name, result
        self.position = 0

    def statement(self, operation, **fields):
        self.program.op(operation, block=self.name, position=self.position, **fields)
        self.position += 1

    def new_block(self):
        name = self.program.name("block")
        self.program.op("node", **{"as": name}, kind=4)
        return Block(self.program, name, self.result)

    def local(self, name, initial, intention, kind=INT):
        # The initial value is resolved before the new name becomes visible.
        initial = self.program.resolve(initial)
        self.program.operations.append(
            {"op": "local", "as": self.program.declare(name), "type": kind, "intention": intention,
             "initial": initial, "block": self.name, "position": self.position})
        self.position += 1
        return var(name)

    def assign(self, variable, value):
        self.statement("assign", **{"as": self.program.name("set")}, variable=variable["var"], value=value)

    def do(self, function, *values):
        self.statement("call_inferred", **{"as": self.program.name("do")}, function=function,
                       arguments=[{"value": value} for value in values])

    def when(self, condition):
        then, otherwise = self.new_block(), self.new_block()
        self.statement("if", **{"as": self.program.name("if")}, condition=condition,
                       then=then.name, **{"else": otherwise.name})
        return then, otherwise

    def loop(self, condition):
        body = self.new_block()
        self.statement("while", **{"as": self.program.name("loop")}, condition=condition, body=body.name,
                       break_as=self.program.name("stop"), continue_as=self.program.name("next"))
        return body

    def attempt(self, *exceptions):
        """Return the protected block followed by one handler block per exception type."""
        body = self.new_block()
        handlers = [self.new_block() for _ in exceptions]
        self.statement("try_statement", **{"as": self.program.name("try")}, body=body.name,
                       catches=[{"type": kind, "block": handler.name}
                                for kind, handler in zip(exceptions, handlers)])
        return (body, *handlers)

    def give(self, value):
        ghost, returned = self.result
        self.statement("return", **{"as": self.program.name("return")}, ghost=ghost, definition=returned,
                       value=value)

    def write(self, *parts):
        for part in parts:
            self.do("output", t(part) if isinstance(part, str) else part)

    def number(self, value):
        self.write(call("format", value))


def shared_functions(p):
    """Author the functions that find, read and open records, used by every database tool."""
    data = ("data", BYTES, "Bytes to search.")
    b = p.function("find", "Return the position just after the first occurrence of a key in bytes.",
                   (data, ("key", BYTES, "Bytes searched for.")),
                   result_intention="Position after the key; raises not found when it is absent.")
    size = b.local("size", call("length", arg("key")), "Length of the key.")
    at = b.local("at", i(0), "Candidate start.")
    loop = b.loop(less(at, add(sub(call("length", arg("data")), size), i(1))))
    found, _ = loop.when(call("equals", call("slice", arg("data"), at, size), arg("key")))
    found.give(add(at, size))
    loop.assign(at, add(at, i(1)))
    p.op("throw", **{"as": "missing"}, exception=10, result_type=INT)
    b.give("missing")

    b = p.function("number_after", "Read the decimal number that follows a key in the state file.",
                   (data, ("key", BYTES, "Text just before the number.")), result_intention="The number.")
    at = b.local("number_at", call("find", arg("data"), arg("key")), "Digit being read.")
    value = b.local("number", i(0), "Number read so far.")
    more = b.local("number_more", i(1), "Whether the next byte may be a digit.")
    loop = b.loop(more)
    inside, outside = loop.when(less(at, call("length", arg("data"))))
    outside.assign(more, i(0))
    digit = inside.local("digit", sub(call("get", arg("data"), at), i(48)), "Value of the byte as a digit.")
    valid, invalid = inside.when({"and": [less(i(-1), digit), less(digit, i(10))]})
    valid.assign(value, add(mul(value, i(10)), digit))
    valid.assign(at, add(at, i(1)))
    invalid.assign(more, i(0))
    b.give(value)

    b = p.function("string_after", "Return the text after a key up to the next double quote.",
                   (data, ("key", BYTES, "Text just before the value, with its opening quote.")),
                   result=TEXT, result_intention="The quoted value.")
    start = b.local("string_at", call("find", arg("data"), arg("key")), "First byte of the value.")
    end = b.local("string_end", start, "Byte being examined.")
    loop = b.loop({"not": equal(call("get", arg("data"), end), i(34))})
    loop.assign(end, add(end, i(1)))
    b.give(call("text_of", call("slice", arg("data"), start, sub(end, start))))

    b = p.function("context_new", "Allocate the work buffers of the record store for a write set.",
                   (("write_set", INT, "Write set handle."), ("pages", INT, "Pages in the database.")),
                   result_intention="Context buffer of the record session.")
    context = b.local("context", call("allocate", i(8 * len(CONTEXT))), "Context buffer.")
    sizes = {"images": 8192, "header": 16, "scratch": 16}
    for index, name in enumerate(CONTEXT):
        value = {"write_set": arg("write_set"), "pages": arg("pages"), "segment": i((4096 - 36) * 8),
                 "current": i(0), "headroom": i(0), "freed_count": i(0),
                 # A transaction frees a page at most once, so one word per page is enough.
                 "freed": call("allocate", add(mul(arg("pages"), i(8)), i(8)))}.get(name)
        b.do("store_word", context, i(8 * index), value or call("allocate", i(sizes.get(name, 4096))))
    b.give(context)

    context = ("context", INT, "Context buffer of the record session.")
    record = ("record", INT, "Buffer receiving records; it grows when needed.")
    b = p.function("load", "Read a record into the record buffer.",
                   (context, record, ("table", INT, "Record table."), ("key", INT, "Record key.")),
                   result_intention="Record length, or -1 when absent.")
    size = b.local("loaded", call("read_record", arg("context"), arg("table"), arg("key"), arg("record")),
                   "Length of the record.")
    large, _ = b.when(less(call("length_of_buffer", arg("record")), size))
    large.do("resize", arg("record"), size)
    large.assign(size, call("read_record", arg("context"), arg("table"), arg("key"), arg("record")))
    b.give(size)

    b = p.function("signed", "Decode a signed field stored as a sign byte and a magnitude.",
                   (record, ("sign", INT, "Offset of the sign byte."), ("at", INT, "Offset of the magnitude.")),
                   result_intention="The signed value.")
    value = b.local("magnitude", call("word", arg("record"), arg("at")), "Stored magnitude.")
    negative, _ = b.when(call("byte", arg("record"), arg("sign")))
    negative.give(sub(i(-1), value))
    b.give(value)

    b = p.function("first_key_after", "Return the first key of a table above a bound.",
                   (context, ("table", INT, "Record table."), ("bound", INT, "Exclusive lower bound.")),
                   result_intention="The key, or 0 when there is none.")
    page = b.local("leaf_page", call("allocate", i(4096)), "Tree page buffer.")
    scratch = b.local("leaf_scratch", call("allocate", i(16)), "Leaf upper key.")
    entries = b.local("entries", call("allocate", i(4096)), "Entries of one leaf.")
    write_set = b.local("leaf_set", call("word", arg("context"), i(0)), "Write set of the session.")
    found = b.local("found", call("next_leaf", write_set, add(arg("table"), i(FIRST_ROOT - 1)), arg("bound"),
                                  page, scratch, entries), "Entries copied.")
    key = b.local("first", i(0), "First key above the bound.")
    some, _ = b.when(less(i(0), found))
    some.assign(key, call("word", entries, i(0)))
    for name in (page, scratch, entries):
        b.do("free", name)
    b.give(key)


def _functions(p):
    """Author the functions of the inspector; `main` is the entry."""
    shared_functions(p)
    context = ("context", INT, "Context buffer of the record session.")
    record = ("record", INT, "Buffer receiving records; it grows when needed.")

    b = p.function("print_text", "Write UTF-8 bytes of a buffer to standard output.",
                   (record, ("start", INT, "Offset of the first byte."), ("count", INT, "Number of bytes.")))
    pending = b.local("pending", call("bytes_of", t("")), "Bytes of the character being collected.", BYTES)
    index = b.local("index", i(0), "Byte being collected.")
    loop = b.loop(less(index, arg("count")))
    loop.assign(pending, call("concat", pending,
                              call("u8", call("byte", arg("record"), add(arg("start"), index)))))
    loop.assign(index, add(index, i(1)))
    complete = loop.local("complete", i(1), "Whether a whole character has been collected.")
    inside, _ = loop.when(less(index, arg("count")))
    following = inside.local("following", call("byte", arg("record"), add(arg("start"), index)),
                             "Next byte.")
    # Continuation bytes are 128 to 191.
    continued, _ = inside.when({"and": [less(i(127), following), less(following, i(192))]})
    continued.assign(complete, i(0))
    ready, _ = loop.when(complete)
    ready.write(call("text_of", pending))
    ready.assign(pending, call("bytes_of", t("")))
    b.give(i(0))

    b = p.function("print_intention", "Write the intention of a node, or a note when the node is missing.",
                   (context, record, ("node", INT, "Node ID.")))
    size = b.local("node_size", call("load", arg("context"), arg("record"), i(2), arg("node")),
                   "Length of the node record.")
    missing, present = b.when(less(size, i(0)))
    missing.write("(no such node)")
    present.do("print_text", arg("record"), i(32), call("word", arg("record"), i(24)))
    b.give(i(0))

    b = p.function("list_program", "Write the library ID, entry and public functions.", (context, record))
    size = b.local("metadata", call("load", arg("context"), arg("record"), i(1), i(1)), "Metadata length.")
    library, _ = b.when(call("byte", arg("record"), i(10)))
    library.write("library ")
    library.number(call("word", arg("record"), i(32)))
    library.write("\n")
    entry, _ = b.when(call("byte", arg("record"), i(8)))
    function = entry.local("entry_node", call("word", arg("record"), i(16)), "Entry function.")
    entry.write("entry: node ")
    entry.number(function)
    entry.write(" - ")
    entry.do("print_intention", arg("context"), arg("record"), function)
    entry.write("\n")
    node = b.local("export_node", call("first_key_after", arg("context"), i(6), i(0)), "Exported node.")
    loop = b.loop(node)
    loop.do("load", arg("context"), arg("record"), i(6), node)
    named, _ = loop.when(call("byte", arg("record"), i(8)))
    named.write("export ")
    named.number(call("signed", arg("record"), i(9), i(16)))
    named.write(": node ")
    named.number(node)
    named.write(" - ")
    named.do("print_intention", arg("context"), arg("record"), node)
    named.write("\n")
    loop.assign(node, call("first_key_after", arg("context"), i(6), node))
    b.give(i(0))

    b = p.function("print_edges", "Write the edges of one edge table that leave a node.",
                   (context, record, ("source", INT, "Node ID."), ("table", INT, "Edge table.")))
    key = b.local("edge_key", call("first_key_after", arg("context"), arg("table"), i(0)), "Edge record.")
    loop = b.loop(key)
    loop.do("load", arg("context"), arg("record"), arg("table"), key)
    mine, _ = loop.when(equal(call("word", arg("record"), i(24)), arg("source")))
    target = mine.local("target", call("word", arg("record"), i(32)), "Target node.")
    mine.write("edge kind ")
    mine.number(call("word", arg("record"), i(40)))
    mine.write(" position ")
    mine.number(call("signed", arg("record"), i(9), i(48)))
    mine.write(" -> node ")
    mine.number(target)
    mine.write(": ")
    mine.do("print_intention", arg("context"), arg("record"), target)
    mine.write("\n")
    loop.assign(key, call("first_key_after", arg("context"), arg("table"), key))
    b.give(i(0))

    b = p.function("print_hex", "Write bytes of a buffer as hexadecimal digits.",
                   (record, ("start", INT, "Offset of the first byte."), ("count", INT, "Number of bytes.")))
    digits = b.local("digits", call("bytes_of", t("0123456789abcdef")), "The sixteen digits.", BYTES)
    index = b.local("hex_index", i(0), "Byte being written.")
    loop = b.loop(less(index, arg("count")))
    value = loop.local("hex_byte", call("byte", arg("record"), add(arg("start"), index)), "Byte value.")
    high = loop.local("high", i(0), "First digit of the byte.")
    low = loop.local("low", value, "Second digit of the byte, once reduced.")
    reduce = loop.loop(less(i(15), low))
    reduce.assign(low, sub(low, i(16)))
    reduce.assign(high, add(high, i(1)))
    loop.write(call("text_of", call("slice", digits, high, i(1))))
    loop.write(call("text_of", call("slice", digits, low, i(1))))
    loop.assign(index, add(index, i(1)))
    b.give(i(0))

    b = p.function("show_node", "Write a node, its constant value and its outgoing edges.",
                   (context, record, ("node", INT, "Node ID.")),
                   result_intention="Exit status: 0, or 1 when there is no such node.")
    size = b.local("shown", call("load", arg("context"), arg("record"), i(2), arg("node")), "Node length.")
    missing, _ = b.when(less(size, i(0)))
    missing.do("error", t("No such node\n"))
    missing.give(i(1))
    b.write("node ")
    b.number(arg("node"))
    b.write(" kind ")
    b.number(call("signed", arg("record"), i(8), i(16)))
    inactive, _ = b.when(equal(call("byte", arg("record"), i(9)), i(0)))
    inactive.write(" (inactive)")
    b.write("\nintention: ")
    b.do("print_text", arg("record"), i(32), call("word", arg("record"), i(24)))
    b.write("\n")
    imported, _ = b.when(less(i(-1), call("load", arg("context"), arg("record"), i(7), arg("node"))))
    imported.write("import: library ")
    imported.number(call("word", arg("record"), i(16)))
    imported.write(" function ")
    imported.number(call("word", arg("record"), i(24)))
    imported.write("\n")
    integer, _ = b.when(less(i(-1), call("load", arg("context"), arg("record"), i(4), arg("node"))))
    integer.write("value: ")
    integer.number(call("signed", arg("record"), i(8), i(16)))
    integer.write("\n")
    text, _ = b.when(less(i(-1), call("load", arg("context"), arg("record"), i(5), arg("node"))))
    text.write("value: \"")
    text.do("print_text", arg("record"), i(16), call("word", arg("record"), i(8)))
    text.write("\"\n")
    binary, _ = b.when(less(i(-1), call("load", arg("context"), arg("record"), i(10), arg("node"))))
    binary.write("value: bytes ")
    binary.do("print_hex", arg("record"), i(16), call("word", arg("record"), i(8)))
    binary.write("\n")
    for table in (3, 8, 9):
        b.do("print_edges", arg("context"), arg("record"), arg("node"), i(table))
    b.give(i(0))

    b = p.function("main", "Inspect a GUBID database directory given on the command line.",
                   result_intention="Exit status.")
    arguments = b.local("arguments", call("count"), "Number of arguments.")
    wrong, _ = b.when({"or": [less(arguments, i(1)), less(i(2), arguments)]})
    wrong.do("error", t("usage: inspector DIRECTORY [NODE]\n"))
    wrong.give(i(2))
    session, buffer = open_session(b, "the inspector")
    status = b.local("status", i(0), "Exit status.")
    every, one = b.when(equal(arguments, i(1)))
    every.do("list_program", session, buffer)
    one.assign(status, call("show_node", session, buffer, call("parse", call("argument", i(1)))))
    b.give(status)


def open_session(b, tool, path_argument=None):
    """Author statements that open a database for reading; the first argument names it by default.

    Returns the record session and a record buffer.
    """
    directory = b.local("directory", path_argument or call("argument", i(0)), "Database directory.", TEXT)
    path = call("bytes_of", directory)
    state = b.local("state", call("read_file", call("text_of", call(
        "concat", path, call("bytes_of", t("/gubid-store.json"))))), "Contents of the state file.", BYTES)
    identity = b.local("identity", call("number_after", state, call("bytes_of", t('"identity": '))),
                       "Database identity.")
    journal = b.local("journal", call("string_after", state, call("bytes_of", t('"journal": "'))),
                      "Name of the current journal.", TEXT)
    database = call("text_of", call("concat", path, call("bytes_of", t("/code.gubid"))))
    # The journal check requires a writable handle (mode 1) under an exclusive lock (2);
    # the tool itself never writes the database.
    file = b.local("file", call("open_file", database, i(1)), "Database file.")
    b.do("lock_file", file, i(2))
    leftover = b.local("leftover", call("find_journal", file, directory, t("code.gubid"), journal),
                       "Journal of an interrupted commit, or 0.")
    interrupted, _ = b.when(leftover)
    interrupted.do("error", t("The database needs recovery: open it once with the Python tools "
                              "(python3 -m gubid store-check)\n"))
    interrupted.give(i(1))
    scratch = b.local("scratch", call("allocate", i(4096)), "Buffer for the header page.")
    # Every lookup scans all slots, so a small cache is faster than a large one.
    cache = b.local("cache", call("cache_create", file, i(16), identity, scratch), "Page cache.")
    write_set = b.local("write_set", call("write_set_create", cache, i(64)), "Empty write set.")
    # The header page declares the page count; reading records never allocates.
    session = b.local("session", call("context_new", write_set, i(0)), "Record session.")
    buffer = b.local("buffer", call("allocate", i(4096)), "Record buffer.")
    return session, buffer


def operations(manifests, functions=None, standard=None, imported=None):
    """Return the batch operations of a database tool; `manifests` maps library IDs to their manifests."""
    p = Program()
    p.op("ensure_builtins", ids=[INT, 10, 19, 23])
    for name, (library, operation, count) in (standard or STANDARD).items():
        p.op("standard_function", **{"as": name}, library_id=library, external_id=operation,
             parameters=["Input."] * count, result="Result.")
    p.op("standard_function", **{"as": "length_of_buffer"}, library_id=6, external_id=11,
         parameters=["Buffer handle."], result="Size in bytes.")
    p.op("standard_function", **{"as": "free"}, library_id=6, external_id=17,
         parameters=["Buffer handle."], result="Always 0.")
    for name, (library, operation) in (imported or IMPORTED).items():
        p.op("library_function", **{"as": name}, manifest=str(manifests[library]), external_id=operation)
    (functions or _functions)(p)
    p.op("entry", node="main")
    return p.operations


def build(work, *, cc="cc", ar="ar", libraries=LIBRARIES, **program):
    """Author a tool in a new database under `work` and return its interchange JSON.

    `program` holds the arguments of `operations`; the default is the inspector.
    """
    work = Path(work)
    _build_catalog_libraries(work, "tool", libraries, cc=cc, ar=ar)
    manifests = {library: work / "compiled-data" / f"tool-{library}.library.json"
                 for library in (9, *libraries)}
    database = work / "tool.sqlite"
    initialize(database)
    apply_batch(str(database), {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                                "semantic": True, "operations": operations(manifests, **program)})
    return export_json(str(database))


def write(output, **options):
    """Author a tool and store it as `output`."""
    with tempfile.TemporaryDirectory() as temporary:
        document = build(temporary, **options)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8", newline="\n")
    print(f"Wrote {output}")


if __name__ == "__main__":
    write(OUTPUT)
