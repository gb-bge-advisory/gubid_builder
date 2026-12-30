"""Author the `store-init`, `check`, `functions` and `function-show` commands of the `gubid` program.

`function-show` renders the same pseudocode as the Python module `gubid.show`; keep both aligned.
"""

from pathlib import Path
import tempfile

from gubid.database import initialize
from gubid.migration import CatalogSnapshot
from gubid.show import _BUILTIN_RAISES, _MAX_DEPTH
from gubid.spec import BUILTINS, NodeKind as K
from gubid.stdlib import catalog, library_entry
from gubid.store import (DATABASE, TABLES, _FIRST_MANAGED, _SEGMENT, _bitmaps, _pages_for, _usable_size)
from scripts.generate_compiler import (
    CONTAINMENT, EDGE_IDS, EXCEPTION_PARENTS, KINDS, POSITIONS, RECORD, SESSION, SLOTS, SOURCES, STATE,
    TARGETS, number, puts, slot)
from scripts.generate_inspector import (
    BYTES, CONTEXT, INT, TEXT, add, arg, call, equal, i, less, open_session, sub, t)

VIEW_STANDARD = {
    "random": (84, 10, 0), "truncate_file": (6, 6, 2), "sync": (6, 7, 1), "create_directory": (8, 6, 1),
    "format_float64": (84, 13, 1), "float_from_bits": (85, 19, 1),
}
VIEW_IMPORTED = {
    "init_roots": (82, 1), "check_records": (82, 6), "bitmap_free": (25, 2),
}

# Slots of the state buffer after those of the compiler, whose edge vectors the views share.
DEFINITIONS, RAISES, CALLED, GHOSTS, SHOW_IDS = range(SLOTS, SLOTS + 5)

NODE = ("node", INT, "Node ID.")
OUT = ("out", INT, "Text buffer written.")
DEPTH = ("depth", INT, "Nesting depth.")


def _text(value):
    return call("bytes_of", t(value))


def _child(node, index):
    return call("show_child", arg("s"), node, index if isinstance(index, dict) else i(index))


def _count(node):
    return call("edge_count", arg("s"), node)


def _kind(node):
    return call("show_kind", arg("s"), node)


def _new_vector():
    return call("vector", i(0))


def _each(block, name, total):
    """Loop over the indexes below a total; returns the body and the index."""
    index = block.local(name, i(0), "Index.")
    bound = block.local(f"{name}_end", total, "Number of items.")
    body = block.loop(less(index, bound))
    return body, index


def _next(body, index):
    body.assign(index, add(index, i(1)))


def _empty_database():
    """Return the single record of a new database."""
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary) / "empty.sqlite"
        initialize(source)
        with CatalogSnapshot(source, table_count=len(TABLES)) as snapshot:
            records = list(snapshot.records())
    [(table, key, data)] = records
    return table, key, data


def store_functions(p):
    """Author the store-init and check commands."""
    table, key, data = _empty_database()
    free = _pages_for([{"data": data}])
    total = _FIRST_MANAGED + free
    total = _usable_size(total + len(_bitmaps(total)) - 1)
    [(bitmap_page, first)] = _bitmaps(total)

    b = p.function("create_store", "Create an empty database directory and release it.",
                   (("directory", TEXT, "Database directory."),),
                   result_intention="0 when created, 1 when the directory exists.")
    directory = arg("directory")
    made, exists = b.attempt(BUILTINS["already_exists_exception"])
    made.do("create_directory", directory)
    exists.do("error", call("text_of", call("concat", call("concat", _text("Error: "),
                                                          call("bytes_of", directory)),
                                            _text(" already exists\n"))))
    exists.give(i(1))
    path = call("bytes_of", directory)

    def inside(name):
        return call("text_of", call("concat", path, _text(f"/{name}")))

    identity = b.local("identity", call("random"), "Identity of the database.")
    page = b.local("page", call("allocate", i(4096)), "Page being written.")
    file = b.local("file", call("open_file", inside(DATABASE), i(2)), "New database file.")
    b.do("make_header", page, identity, i(total))
    b.do("write_range", file, i(0), page, i(0), i(4096))
    b.do("fill", page, i(0), i(4096), i(0))
    b.do("bitmap_new", page, i(first), i(1))
    b.do("bitmap_release", page, i(first))
    b.do("bitmap_grow", page, i(min(_SEGMENT, total - first)))
    b.do("write_range", file, i(bitmap_page * 4096), page, i(0), i(4096))
    b.do("truncate_file", file, i(total * 4096))
    b.do("sync", file)
    b.do("close", file)

    record = b.local("record", call("allocate", i(4096)), "The metadata record.")
    b.do("fill", record, i(0), i(4096), i(0))
    for offset, value in enumerate(data):
        if value:
            b.do("set_byte", record, i(offset), i(value))
    scratch = b.local("scratch", call("allocate", i(4096)), "Buffer for the header page.")
    opened = call("open_recovered", inside(DATABASE), scratch, identity, directory, t(DATABASE))
    database = b.local("database", {"call": "open_recovered", "args": opened["args"] + [t("tx-0.journal")]},
                       "Locked database file.")
    cache = b.local("cache", call("cache_create", database, i(16), identity, scratch), "Page cache.")
    write_set = b.local("write_set", call("write_set_create", cache, i(64)), "Write set.")
    session = b.local("session", call("context_new", write_set, call("page_count", cache)), "Record session.")
    b.do("init_roots", session)
    b.do("put_record", session, i(table), i(key), record, i(len(data)), i(1))
    b.do("flush", session)
    b.do("commit", path, identity, i(1), write_set)
    lock = b.local("lock", call("open_file", inside("lock"), i(2)), "Lock file of the writers.")
    b.do("close", lock)
    b.do("release_write_set", write_set)
    b.do("release_cache", cache)
    b.do("close_file", database)
    b.give(i(0))

    b = p.function("store_init_command", "Run store-init DIRECTORY: create an empty database directory.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(2))})
    wrong.do("error", t("usage: gubid store-init DIRECTORY\n"))
    wrong.give(i(2))
    directory = b.local("directory", call("argument", i(1)), "Database directory.", TEXT)
    failed, _ = b.when(call("create_store", directory))
    failed.give(i(1))
    b.write("Created GUBID database: ", directory, "\n")
    b.give(i(0))

    b = p.function("check_command", "Run check DIRECTORY: verify the trees and the whole graph.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(2))})
    wrong.do("error", t("usage: gubid check DIRECTORY\n"))
    wrong.give(i(2))
    session, _ = open_session(b, "the checker", call("argument", i(1)), counted=True)
    keys = b.local("keys", call("check_records", session), "Stored keys.")
    broken, _ = b.when(call("check_graph", session))
    broken.give(i(1))
    pages = b.local("pages", call("word", session, i(8 * CONTEXT.index("pages"))), "Pages.")
    write_set = b.local("write_set", call("word", session, i(8 * CONTEXT.index("write_set"))), "Write set.")
    bitmap = b.local("bitmap", call("allocate", i(4096)), "Bitmap page buffer.")
    b.do("read_page", write_set, i(bitmap_page), bitmap)
    free_count = b.local("free_count", call("bitmap_free", bitmap), "Free pages.")
    further = b.local("further", i(_FIRST_MANAGED + _SEGMENT), "Next bitmap page.")
    loop = b.loop(less(further, pages))
    loop.do("read_page", write_set, further, bitmap)
    loop.assign(free_count, add(free_count, call("bitmap_free", bitmap)))
    loop.assign(further, add(further, i(_SEGMENT + 1)))
    b.write('{\n  "format": "gubid-store-check-result",\n  "version": 1,\n  "keys": ')
    b.number(keys)
    b.write(',\n  "pages": ')
    b.number(pages)
    b.write(',\n  "free_pages": ')
    b.number(free_count)
    b.write("\n}\n")
    b.give(i(0))


def graph_functions(p):
    """Author the access to the graph and the names shown for nodes."""
    b = p.function("show_load", "Load the edges of a database for viewing.",
                   (("session", INT, "Record session context."), ("record", INT, "Record buffer.")),
                   result_intention="State buffer of the view.")
    s = b.local("state_buffer", call("allocate", i(8 * (SHOW_IDS + 1))), "State.")
    b.do("fill", s, i(0), i(8 * (SHOW_IDS + 1)), i(0))
    b.do("store_word", s, i(8 * SESSION), arg("session"))
    b.do("store_word", s, i(8 * RECORD), arg("record"))
    for index in (SOURCES, TARGETS, KINDS, POSITIONS, EDGE_IDS, DEFINITIONS, RAISES, CALLED, GHOSTS):
        b.do("store_word", s, i(8 * index), _new_vector())
    for table in (3, 8, 9):
        key = b.local("edge_key", call("first_key_after", arg("session"), i(table), i(0)), "Edge record.")
        loop = b.loop(key)
        loop.do("load_edge", s, i(table), key)
        loop.assign(key, call("first_key_after", arg("session"), i(table), key))
    b.give(s)

    b = p.function("show_has", "Return whether a table has a record of a node, and load it.",
                   (STATE, ("table", INT, "Record table."), NODE))
    b.give(less(i(-1), call("load", slot(SESSION), slot(RECORD), arg("table"), arg("node"))))

    b = p.function("show_kind", "Return the kind of a node, or 0 when there is no such node.", (STATE, NODE))
    found, _ = b.when(call("show_has", arg("s"), i(2), arg("node")))
    found.give(call("signed", slot(RECORD), i(8), i(16)))
    b.give(i(0))

    b = p.function("show_child", "Return the target of an edge of a node, or 0 when there are fewer edges.",
                   (STATE, NODE, ("index", INT, "Index of the edge.")))
    present, _ = b.when(less(arg("index"), _count(arg("node"))))
    present.give(call("child", arg("s"), arg("node"), arg("index")))
    b.give(i(0))

    b = p.function("show_value", "Return the value node of an argument of an argument list, or 0.",
                   (STATE, ("list", INT, "Argument list."), ("index", INT, "Position of the argument.")))
    b.give(_child(_child(arg("list"), arg("index")), 1))

    b = p.function("show_bytes", "Return a range of a byte buffer as bytes.",
                   (("buffer", INT, "Byte buffer."), ("start", INT, "First byte."), ("count", INT, "Bytes.")),
                   result=BYTES, result_intention="The bytes.")
    none, _ = b.when(equal(arg("count"), i(0)))
    none.give(_text(""))
    one, _ = b.when(equal(arg("count"), i(1)))
    one.give(call("u8", call("byte", arg("buffer"), arg("start"))))
    half = b.local("half", {"divide": [arg("count"), i(2)]}, "Bytes of the first half.")
    b.give(call("concat", call("show_bytes", arg("buffer"), arg("start"), half),
                call("show_bytes", arg("buffer"), add(arg("start"), half), sub(arg("count"), half))))

    b = p.function("show_print", "Write a text buffer to standard output and release it.", (OUT,))
    b.write(call("text_of", call("show_bytes", arg("out"), i(8), call("word", arg("out"), i(0)))))
    b.do("free", arg("out"))
    b.give(i(0))

    b = p.function("show_number", "Append a decimal number.", (OUT, ("value", INT, "Number.")))
    number(b, arg("out"), arg("value"))
    b.give(i(0))

    b = p.function("builtin_name", "Return the name of a built-in node, or empty bytes.", (NODE,),
                   result=BYTES, result_intention="The name.")
    for name, node_id in BUILTINS.items():
        found, _ = b.when(equal(arg("node"), i(node_id)))
        found.give(_text(name))
    b.give(_text(""))

    b = p.function("put_builtin", "Append the name of a built-in without a suffix; return whether it is one.",
                   (OUT, NODE, ("suffix", TEXT, "Suffix left out.")))
    name = b.local("name", call("builtin_name", arg("node")), "Name.", BYTES)
    size = b.local("size", call("length", name), "Its length.")
    none, _ = b.when(equal(size, i(0)))
    none.give(i(0))
    suffix = b.local("ending", call("bytes_of", arg("suffix")), "Suffix.", BYTES)
    cut = b.local("cut", sub(size, call("length", suffix)), "Length without the suffix.")
    long_enough, _ = b.when(less(i(-1), cut))
    ends, _ = long_enough.when(call("equals", call("slice", name, cut, call("length", suffix)), suffix))
    ends.assign(size, cut)
    b.do("put", arg("out"), call("slice", name, i(0), size))
    b.give(i(1))

    for function, prefix, suffix in (("put_type", "type", "_type"), ("put_exception", "exception",
                                                                   "_exception")):
        b = p.function(function, f"Append the name of a {prefix}.", (OUT, NODE))
        _, other = b.when(call("put_builtin", arg("out"), arg("node"), t(suffix)))
        puts(other, arg("out"), prefix)
        other.do("show_number", arg("out"), arg("node"))
        b.give(i(0))

    b = p.function("put_function", "Append the name of a called function.", (STATE, OUT, NODE))
    imported, local = b.when(call("show_has", arg("s"), i(7), arg("node")))
    record = imported.local("record", slot(RECORD), "Record buffer.")
    puts(imported, arg("out"), "L")
    imported.do("show_number", arg("out"), call("word", record, i(16)))
    puts(imported, arg("out"), ":")
    imported.do("show_number", arg("out"), call("word", record, i(24)))
    _, user = local.when(call("put_builtin", arg("out"), arg("node"), t("_int64")))
    puts(user, arg("out"), "f")
    user.do("show_number", arg("out"), arg("node"))
    b.give(i(0))

    b = p.function("put_words", "Append the intention of a node with single spaces, after a prefix, if it "
                   "has one.", (STATE, OUT, NODE, ("prefix", TEXT, "Text before the intention.")))
    data = b.local("data", slot(RECORD), "Record buffer.")
    length = b.local("size", i(0), "Bytes of the intention.")
    present, _ = b.when(call("show_has", arg("s"), i(2), arg("node")))
    present.assign(length, call("word", data, i(24)))
    words = b.local("words", call("text_buffer"), "Words separated by single spaces.")
    at = b.local("at", i(0), "Byte being read.")
    pending = b.local("pending", i(0), "Whether a space separates the next word.")
    loop = b.loop(less(at, length))
    decoded = loop.local("decoded", call("code_point", data, add(i(32), at)), "Character and its size.")
    size = loop.local("width", {"remainder": [decoded, i(8)]}, "Its bytes.")
    blank, solid = loop.when(call("is_space", {"divide": [decoded, i(8)]}))
    blank.assign(pending, less(i(0), call("word", words, i(0))))
    spaced, _ = solid.when(pending)
    spaced.do("put_byte", words, i(32))
    spaced.assign(pending, i(0))
    copied = solid.local("copied", i(0), "Bytes of the character written.")
    copy = solid.loop(less(copied, size))
    copy.do("put_byte", words, call("byte", data, add(add(i(32), at), copied)))
    copy.assign(copied, add(copied, i(1)))
    loop.assign(at, add(at, size))
    some, none = b.when(call("word", words, i(0)))
    some.do("put", arg("out"), call("bytes_of", arg("prefix")))
    some.do("append", arg("out"), words)
    none.do("free", words)
    b.give(i(0))


def raise_functions(p):
    """Author the computation of the exceptions functions can raise.

    A set is a sorted vector of exception nodes; a user library, whose errors are not
    published, is the negated library ID.
    """
    standard = {}
    for bundle in range(1, catalog()["bundle_version"] + 1):
        for library in {item["library_id"] for item in catalog()["libraries"]}:
            entry = library_entry(library, bundle)
            for function in entry["functions"] if entry else ():
                key = library * 1000 + function["external_id"]
                mask = sum(1 << error for error in set(function.get("throws", ())))
                standard.setdefault(key, (bundle, mask))

    b = p.function("standard_throws", "Return the exceptions of a standard function as bits, or -1.",
                   (("key", INT, "Library ID times 1000 plus function ID."),
                    ("bundle", INT, "Library bundle version.")))
    for key, (bundle, mask) in sorted(standard.items()):
        found, _ = b.when(equal(arg("key"), i(key)))
        since, _ = found.when(less(i(bundle - 1), arg("bundle")))
        since.give(i(mask))
    b.give(i(-1))

    result = ("set", INT, "Set of exceptions, extended.")
    b = p.function("import_raises", "Add the exceptions of an imported function to a set.",
                   (STATE, NODE, result))
    present, _ = b.when(call("show_has", arg("s"), i(7), arg("node")))
    record = present.local("record", slot(RECORD), "Record buffer.")
    library = present.local("library", call("word", record, i(16)), "Library ID.")
    mask = present.local("mask", i(-1), "Exceptions as bits, or -1 when unknown.")
    standard_one, _ = present.when(call("byte", record, i(8)))
    standard_one.assign(mask, call("standard_throws",
                                   add({"multiply": [library, i(1000)]}, call("word", record, i(24))),
                                   call("word", record, i(32))))
    unknown, known = present.when(equal(mask, i(-1)))
    unknown.do("add_sorted", arg("set"), sub(i(0), library))
    error = known.local("error", i(0), "Exception node of the lowest bit left.")
    loop = known.loop(mask)
    odd, _ = loop.when({"remainder": [mask, i(2)]})
    odd.do("add_sorted", arg("set"), error)
    loop.assign(mask, {"divide": [mask, i(2)]})
    loop.assign(error, add(error, i(1)))
    b.give(i(0))

    b = p.function("parent_exception", "Return the parent of an exception type.", (STATE, NODE))
    name = b.local("name", call("builtin_name", arg("node")), "Name of a built-in.", BYTES)
    above = b.local("above", i(0), "Declared parent.")
    builtin, user = b.when(call("length", name))
    for child, parent in EXCEPTION_PARENTS:
        if parent:
            found, _ = builtin.when(equal(arg("node"), i(child)))
            found.give(i(parent))
    builtin.give(arg("node"))
    user.assign(above, _child(arg("node"), 0))
    none, _ = user.when(equal(above, i(0)))
    none.give(i(BUILTINS["exception"]))
    b.give(above)

    b = p.function("covers", "Return whether catching one exception type also catches another.",
                   (STATE, ("caught", INT, "Caught type."), ("raised", INT, "Raised type.")))
    seen = b.local("seen", _new_vector(), "Types already tried.")
    current = b.local("current", arg("raised"), "Type being compared.")
    result = b.local("found", i(0), "Whether it is caught.")
    loop = b.loop(call("add_sorted", seen, current))
    same, other = loop.when(equal(current, arg("caught")))
    same.assign(result, i(1))
    other.assign(current, call("parent_exception", arg("s"), current))
    b.do("release", seen)
    b.give(result)

    into = ("into", INT, "Set receiving the exceptions.")
    b = p.function("add_set", "Add the members of one set to another.",
                   (("source", INT, "Set added."), into))
    loop, index = _each(b, "member", call("size", arg("source")))
    loop.do("add_sorted", arg("into"), call("item", arg("source"), index))
    _next(loop, index)
    b.give(i(0))

    clauses = ("clauses", INT, "Catch clause list.")
    b = p.function("add_uncaught", "Add the exceptions that no catch clause stops.",
                   (STATE, ("source", INT, "Exceptions of the protected part."), clauses, into))
    loop, index = _each(b, "error_at", call("size", arg("source")))
    error = loop.local("error", call("item", arg("source"), index), "Exception.")
    stopped = loop.local("stopped", i(0), "Whether a clause catches it.")
    inner, clause = _each(loop, "clause_at", _count(arg("clauses")))
    caught = inner.local("caught", _child(_child(arg("clauses"), clause), 0), "Caught type.")
    every, typed = inner.when(equal(caught, i(BUILTINS["exception"])))
    every.assign(stopped, i(1))
    builtin, _ = typed.when(less(i(0), error))
    covered, _ = builtin.when(call("covers", arg("s"), caught, error))
    covered.assign(stopped, i(1))
    _next(inner, clause)
    passed, _ = loop.when({"not": stopped})
    passed.do("add_sorted", arg("into"), error)
    _next(loop, index)
    b.give(i(0))

    b = p.function("add_handlers", "Add the exceptions of every catch handler.",
                   (STATE, clauses, into, DEPTH))
    loop, index = _each(b, "handler_at", _count(arg("clauses")))
    loop.do("add_raised", arg("s"), _child(_child(arg("clauses"), index), 1), arg("into"), arg("depth"))
    _next(loop, index)
    b.give(i(0))

    b = p.function("add_protected", "Add the exceptions of a try: body, catch clauses and final part.",
                   (STATE, ("body", INT, "Protected part."), clauses, ("final", INT, "Final part."), into,
                    DEPTH))
    inside = b.local("inside", _new_vector(), "Exceptions of the body.")
    b.do("add_raised", arg("s"), arg("body"), inside, arg("depth"))
    b.do("add_uncaught", arg("s"), inside, arg("clauses"), arg("into"))
    b.do("release", inside)
    b.do("add_raised", arg("s"), arg("final"), arg("into"), arg("depth"))
    b.do("add_handlers", arg("s"), arg("clauses"), arg("into"), arg("depth"))
    b.give(i(0))

    b = p.function("add_call", "Add the exceptions of a call; return whether its arguments are covered too.",
                   (STATE, NODE, into, DEPTH))
    target = b.local("target", _child(arg("node"), 0), "Called function.")
    listing = b.local("listing", _child(arg("node"), 1), "Argument list.")
    trying, _ = b.when(equal(target, i(BUILTINS["try_statement"])))
    three, _ = trying.when(equal(_count(listing), i(3)))
    three.do("add_protected", arg("s"), call("show_value", arg("s"), listing, i(0)),
             call("show_value", arg("s"), listing, i(1)), call("show_value", arg("s"), listing, i(2)),
             arg("into"), arg("depth"))
    three.give(i(1))
    imported, local = b.when(call("show_has", arg("s"), i(7), target))
    imported.do("import_raises", arg("s"), target, arg("into"))
    user, builtin = local.when(equal(_kind(target), i(int(K.FUNCTION_DEFINITION))))
    definitions = user.local("definitions", slot(DEFINITIONS), "Known functions.")
    at = user.local("at", call("lower_bound", definitions, target), "Index of the function.")
    listed, _ = user.when(less(at, call("size", definitions)))
    same, _ = listed.when(equal(call("item", definitions, at), target))
    same.do("add_set", call("item", slot(RAISES), at), arg("into"))
    for name, raised in _BUILTIN_RAISES.items():
        found, _ = builtin.when(equal(target, i(BUILTINS[name])))
        for error in raised:
            found.do("add_sorted", arg("into"), i(BUILTINS[error]))
    b.give(i(0))

    b = p.function("add_raised", "Add the exceptions a statement or expression can raise to a set.",
                   (STATE, NODE, into, DEPTH))
    deep, _ = b.when(less(i(_MAX_DEPTH), arg("depth")))
    deep.give(i(0))
    kind = b.local("kind", _kind(arg("node")), "Node kind.")
    missing, _ = b.when(equal(kind, i(0)))
    missing.give(i(0))
    depth = b.local("next", add(arg("depth"), i(1)), "Depth of the children.")
    tried, _ = b.when(equal(kind, i(int(K.TRY_CATCH_FINALLY))))
    tried.do("add_protected", arg("s"), _child(arg("node"), 0), _child(arg("node"), 1),
             _child(arg("node"), 2), arg("into"), depth)
    tried.give(i(0))
    required, _ = b.when(equal(kind, i(int(K.REQUIRE))))
    required.do("add_sorted", arg("into"), _child(arg("node"), 1))
    thrown, _ = b.when(equal(kind, i(int(K.THROW))))
    thrown.do("add_sorted", arg("into"), _child(arg("node"), 0))
    for call_kind in (K.FUNCTION_CALL, K.CHECKED_FUNCTION_CALL):
        calling, _ = b.when(equal(kind, i(int(call_kind))))
        done, _ = calling.when(call("add_call", arg("s"), arg("node"), arg("into"), depth))
        done.give(i(0))
    loop, index = _each(b, "edge", _count(arg("node")))
    edge = loop.local("edge_at", add(call("first_edge", arg("s"), arg("node")), index), "Edge.")
    contained, _ = loop.when(equal(call("item", slot(KINDS), edge), i(CONTAINMENT)))
    contained.do("add_raised", arg("s"), call("item", slot(TARGETS), edge), arg("into"), depth)
    _next(loop, index)
    b.give(i(0))

    b = p.function("first_of_kind", "Return the first child of a node with a kind, or 0.",
                   (STATE, NODE, ("kind", INT, "Wanted kind.")))
    loop, index = _each(b, "edge", _count(arg("node")))
    target = loop.local("target", _child(arg("node"), index), "Child.")
    found, _ = loop.when(equal(_kind(target), arg("kind")))
    found.give(target)
    _next(loop, index)
    b.give(i(0))

    b = p.function("find_raises", "Compute the exceptions of the functions reachable from the chosen ones.",
                   (STATE, ("chosen", INT, "Vector of the chosen functions.")))
    visited = b.local("visited", _new_vector(), "Nodes found.")
    pending = b.local("pending", _new_vector(), "Nodes to visit.")
    definitions = b.local("definitions", slot(DEFINITIONS), "Functions found.")
    loop, index = _each(b, "root", call("size", arg("chosen")))
    loop.do("push", pending, call("item", arg("chosen"), index))
    _next(loop, index)
    loop = b.loop(call("size", pending))
    top = loop.local("top", sub(call("size", pending), i(1)), "Index of the last node to visit.")
    node = loop.local("reached", call("item", pending, top), "Node.")
    loop.do("truncate", pending, top)
    new, _ = loop.when(call("add_sorted", visited, node))
    function, _ = new.when(equal(_kind(node), i(int(K.FUNCTION_DEFINITION))))
    function.do("add_sorted", definitions, node)
    follow, index = _each(new, "leaving", _count(node))
    follow.do("push", pending, call("child", arg("s"), node, index))
    _next(follow, index)
    b.do("release", visited)
    b.do("release", pending)
    loop, index = _each(b, "function_at", call("size", definitions))
    loop.do("push", slot(RAISES), _new_vector())
    _next(loop, index)
    changed = b.local("changed", i(1), "Whether a set grew in the last pass.")
    passes = b.loop(changed)
    passes.assign(changed, i(0))
    loop, index = _each(passes, "solved", call("size", definitions))
    body = loop.local("body", call("first_of_kind", arg("s"), call("item", definitions, index),
                                   i(int(K.BLOCK))), "Body.")
    found = loop.local("found", call("item", slot(RAISES), index), "Exceptions of the function.")
    before = loop.local("before", call("size", found), "Size before this pass.")
    loop.do("add_raised", arg("s"), body, found, i(0))
    grew, _ = loop.when(less(before, call("size", found)))
    grew.assign(changed, i(1))
    _next(loop, index)
    b.give(i(0))


def expression_functions(p):
    """Author the rendering of expressions."""
    b = p.function("put_hex", "Append bytes of the record buffer as hexadecimal digits.",
                   (OUT, ("record", INT, "Record buffer."), ("start", INT, "First byte."),
                    ("count", INT, "Number of bytes.")))
    digits = b.local("digits", _text("0123456789abcdef"), "The sixteen digits.", BYTES)
    loop, index = _each(b, "at", arg("count"))
    value = loop.local("value", call("byte", arg("record"), add(arg("start"), index)), "Byte.")
    loop.do("put", arg("out"), call("slice", digits, {"divide": [value, i(16)]}, i(1)))
    loop.do("put", arg("out"), call("slice", digits, {"remainder": [value, i(16)]}, i(1)))
    _next(loop, index)
    b.give(i(0))

    b = p.function("put_quoted", "Append UTF-8 bytes of the record buffer as a JSON string.",
                   (OUT, ("record", INT, "Record buffer."), ("count", INT, "Number of bytes at offset 16.")))
    puts(b, arg("out"), '"')
    loop, index = _each(b, "at", arg("count"))
    value = loop.local("value", call("byte", arg("record"), add(i(16), index)), "Byte.")
    done = loop.local("done", i(0), "Whether the byte has been written.")
    for code, escape in ((34, '\\"'), (92, "\\\\"), (8, "\\b"), (9, "\\t"), (10, "\\n"), (12, "\\f"),
                         (13, "\\r")):
        special, _ = loop.when(equal(value, i(code)))
        puts(special, arg("out"), escape)
        special.assign(done, i(1))
    plain, _ = loop.when({"not": done})
    control, printable = plain.when(less(value, i(32)))
    puts(control, arg("out"), "\\u00")
    control.do("put_hex", arg("out"), arg("record"), add(i(16), index), i(1))
    printable.do("put_byte", arg("out"), value)
    _next(loop, index)
    puts(b, arg("out"), '"')
    b.give(i(0))

    b = p.function("put_values", "Append expressions separated by commas.",
                   (STATE, ("list", INT, "Argument list, or aggregate value."),
                    ("arguments", INT, "Whether the list holds arguments."), OUT, DEPTH))
    first = b.local("first", i(0), "First item shown.")
    plain, _ = b.when({"not": arg("arguments")})
    plain.assign(first, i(1))
    loop, index = _each(b, "at", sub(_count(arg("list")), first))
    later, _ = loop.when(index)
    puts(later, arg("out"), ", ")
    value = loop.local("value", _child(arg("list"), add(index, first)), "Item.")
    wrapped, _ = loop.when(arg("arguments"))
    wrapped.assign(value, _child(value, 1))
    loop.do("show_expression", arg("s"), value, arg("out"), arg("depth"))
    _next(loop, index)
    b.give(i(0))

    b = p.function("show_constant", "Append a constant value; return whether the node is a constant.",
                   (STATE, NODE, ("kind", INT, "Node kind."), OUT))
    record = b.local("record", slot(RECORD), "Record buffer.")
    integer, _ = b.when(equal(arg("kind"), i(int(K.INTEGER_CONSTANT))))
    found, absent = integer.when(call("show_has", arg("s"), i(4), arg("node")))
    found.do("show_number", arg("out"), call("signed", record, i(8), i(16)))
    puts(absent, arg("out"), "?")
    integer.give(i(1))
    floating, _ = b.when(equal(arg("kind"), i(int(K.FLOAT64_CONSTANT))))
    found, absent = floating.when(call("show_has", arg("s"), i(4), arg("node")))
    text_value = call("format_float64", call("float_from_bits", call("signed", record, i(8), i(16))))
    found.do("put", arg("out"), call("bytes_of", text_value))
    puts(absent, arg("out"), "?")
    floating.give(i(1))
    text, _ = b.when(equal(arg("kind"), i(int(K.TEXT_CONSTANT))))
    found, absent = text.when(call("show_has", arg("s"), i(5), arg("node")))
    found.do("put_quoted", arg("out"), record, call("word", record, i(8)))
    puts(absent, arg("out"), '"?"')
    text.give(i(1))
    field, _ = b.when(equal(arg("kind"), i(int(K.RECORD_FIELD))))
    puts(field, arg("out"), ".")
    field.do("put_name", arg("s"), arg("node"), arg("out"))
    field.give(i(1))
    binary, _ = b.when(equal(arg("kind"), i(int(K.BYTES_CONSTANT))))
    puts(binary, arg("out"), "0x")
    found, _ = binary.when(call("show_has", arg("s"), i(10), arg("node")))
    found.do("put_hex", arg("out"), record, i(16), call("word", record, i(8)))
    binary.give(i(1))
    b.give(i(0))

    b = p.function("put_name", "Append the name of a field or case, or a question mark.", (STATE, NODE, OUT))
    record = b.local("record", slot(RECORD), "Record buffer.")
    found, absent = b.when(call("show_has", arg("s"), i(5), arg("node")))
    copied = found.local("name_copied", i(0), "Bytes of the name written.")
    copy = found.loop(less(copied, call("word", record, i(8))))
    copy.do("put_byte", arg("out"), call("byte", record, add(i(16), copied)))
    copy.assign(copied, add(copied, i(1)))
    puts(absent, arg("out"), "?")
    b.give(i(0))

    b = p.function("show_call", "Append a call expression.", (STATE, NODE, OUT, DEPTH))
    target = b.local("target", _child(arg("node"), 0), "Called function.")
    kind = b.local("kind", _kind(target), "Its kind.")
    for followed in (K.FUNCTION_DEFINITION, K.EXTERNAL_FUNCTION):
        found, _ = b.when(equal(kind, i(int(followed))))
        found.do("add_sorted_call", slot(CALLED), target)
    checked, _ = b.when(equal(_kind(arg("node")), i(int(K.CHECKED_FUNCTION_CALL))))
    puts(checked, arg("out"), "checked ")
    b.do("put_function", arg("s"), arg("out"), target)
    puts(b, arg("out"), "(")
    b.do("put_values", arg("s"), _child(arg("node"), 1), i(1), arg("out"), arg("depth"))
    puts(b, arg("out"), ")")
    b.give(i(0))

    b = p.function("show_try", "Append a try expression.", (STATE, NODE, OUT, DEPTH))
    puts(b, arg("out"), "try(")
    b.do("show_expression", arg("s"), _child(arg("node"), 0), arg("out"), arg("depth"))
    catches = b.local("catches", _child(arg("node"), 1), "Catch clause list.")
    loop, index = _each(b, "at", _count(catches))
    clause = loop.local("clause", _child(catches, index), "Catch clause.")
    puts(loop, arg("out"), ", catch ")
    loop.do("put_exception", arg("out"), _child(clause, 0))
    puts(loop, arg("out"), ": ")
    loop.do("show_expression", arg("s"), _child(clause, 1), arg("out"), arg("depth"))
    _next(loop, index)
    puts(b, arg("out"), ", finally: ")
    b.do("show_expression", arg("s"), _child(arg("node"), 2), arg("out"), arg("depth"))
    puts(b, arg("out"), ")")
    b.give(i(0))

    b = p.function("show_expression", "Append an expression of a function.", (STATE, NODE, OUT, DEPTH))
    kind = b.local("kind", _kind(arg("node")), "Node kind.")
    unshown, _ = b.when({"or": [less(i(_MAX_DEPTH), arg("depth")), equal(kind, i(0))]})
    puts(unshown, arg("out"), "?")
    unshown.do("show_number", arg("out"), arg("node"))
    unshown.give(i(0))
    depth = b.local("next", add(arg("depth"), i(1)), "Depth of the children.")
    done = b.local("done", call("show_constant", arg("s"), arg("node"), kind, arg("out")),
                   "Whether the expression has been written.")
    for named, letter in ((K.VARIABLE_VALUE, "v"), (K.ARGUMENT_VALUE, "p")):
        value, _ = b.when(equal(kind, i(int(named))))
        puts(value, arg("out"), letter)
        value.do("show_number", arg("out"), _child(arg("node"), 0))
        value.assign(done, i(1))
    for call_kind in (K.FUNCTION_CALL, K.CHECKED_FUNCTION_CALL):
        calling, _ = b.when(equal(kind, i(int(call_kind))))
        calling.do("show_call", arg("s"), arg("node"), arg("out"), depth)
        calling.assign(done, i(1))
    required, _ = b.when(equal(kind, i(int(K.REQUIRE))))
    puts(required, arg("out"), "require ")
    required.do("show_expression", arg("s"), _child(arg("node"), 0), arg("out"), depth)
    puts(required, arg("out"), " else ")
    required.do("put_exception", arg("out"), _child(arg("node"), 1))
    required.assign(done, i(1))
    thrown, _ = b.when(equal(kind, i(int(K.THROW))))
    puts(thrown, arg("out"), "throw ")
    thrown.do("put_exception", arg("out"), _child(arg("node"), 0))
    thrown.assign(done, i(1))
    aggregate, _ = b.when(equal(kind, i(int(K.AGGREGATE_VALUE))))
    puts(aggregate, arg("out"), "aggregate")
    typed, untyped = aggregate.when(_count(arg("node")))
    typed.do("show_number", arg("out"), _child(arg("node"), 0))
    puts(untyped, arg("out"), "?")
    puts(aggregate, arg("out"), "(")
    some, _ = aggregate.when(_count(arg("node")))
    some.do("put_values", arg("s"), arg("node"), i(0), arg("out"), depth)
    puts(aggregate, arg("out"), ")")
    aggregate.assign(done, i(1))
    variant, _ = b.when(equal(kind, i(int(K.VARIANT_VALUE))))
    puts(variant, arg("out"), "type")
    variant.do("show_number", arg("out"), _child(arg("node"), 0))
    puts(variant, arg("out"), ".")
    variant.do("put_name", arg("s"), _child(arg("node"), 1), arg("out"))
    data, _ = variant.when(less(i(2), _count(arg("node"))))
    puts(data, arg("out"), "(")
    data.do("show_expression", arg("s"), _child(arg("node"), 2), arg("out"), depth)
    puts(data, arg("out"), ")")
    variant.assign(done, i(1))
    tried, _ = b.when(equal(kind, i(int(K.TRY_CATCH_FINALLY))))
    tried.do("show_try", arg("s"), arg("node"), arg("out"), depth)
    tried.assign(done, i(1))
    other, _ = b.when({"not": done})
    puts(other, arg("out"), "?")
    other.do("show_number", arg("out"), kind)
    ids, _ = b.when(slot(SHOW_IDS))
    puts(ids, arg("out"), "@")
    ids.do("show_number", arg("out"), arg("node"))
    b.give(i(0))

    b = p.function("add_sorted_call", "Remember a called function, in the order of the calls.",
                   (("called", INT, "Vector of called functions."), NODE))
    loop, index = _each(b, "at", call("size", arg("called")))
    same, _ = loop.when(equal(call("item", arg("called"), index), arg("node")))
    same.give(i(0))
    _next(loop, index)
    b.do("push", arg("called"), arg("node"))
    b.give(i(0))


def statement_functions(p):
    """Author the rendering of statements and blocks."""
    indent = ("indent", INT, "Spaces before the line.")
    b = p.function("put_indent", "Append spaces.", (OUT, indent))
    loop, _ = _each(b, "at", arg("indent"))
    loop.do("put_byte", arg("out"), i(32))
    _next(loop, _)
    b.give(i(0))

    b = p.function("put_line", "Append an indented line of fixed text.",
                   (OUT, indent, ("text", TEXT, "The line.")))
    b.do("put_indent", arg("out"), arg("indent"))
    b.do("put", arg("out"), call("bytes_of", arg("text")))
    puts(b, arg("out"), "\n")
    b.give(i(0))

    b = p.function("line_end", "End a statement line with its activation and node ID.", (STATE, NODE, OUT))
    record = b.local("record", slot(RECORD), "Record buffer.")
    present, _ = b.when(call("show_has", arg("s"), i(2), arg("node")))
    inactive, _ = present.when({"not": call("byte", record, i(9))})
    puts(inactive, arg("out"), " (inactive)")
    puts(b, arg("out"), "  [")
    b.do("show_number", arg("out"), arg("node"))
    puts(b, arg("out"), "]\n")
    b.give(i(0))

    place = (STATE, NODE, indent, OUT, DEPTH)

    def here():
        return arg("s"), arg("node"), arg("indent"), arg("out"), arg("depth")

    def nested(block, node):
        block.do("show_block", arg("s"), node, add(arg("indent"), i(4)), arg("out"),
                 add(arg("depth"), i(1)))

    def value(index):
        return call("show_value", arg("s"), _child(arg("node"), 1), i(index))

    def shown(block, node):
        block.do("show_expression", arg("s"), node, arg("out"), i(0))

    def emit(block, text, node=None, after=""):
        """Write one statement line: fixed text, an optional expression and more fixed text."""
        block.do("put_indent", arg("out"), arg("indent"))
        puts(block, arg("out"), text)
        if node is not None:
            shown(block, node)
        if after:
            puts(block, arg("out"), after)
        block.do("line_end", arg("s"), arg("node"), arg("out"))

    def line(block, text):
        block.do("put_line", arg("out"), arg("indent"), t(text))

    b = p.function("ghost_word", "Return 1 for the return of the function, 2 for a break, 3 for a continue, "
                   "0 otherwise.", (STATE, ("target", INT, "Called function.")))
    ghosts = b.local("ghosts", slot(GHOSTS), "Pairs of ghost function and code, innermost last.")
    at = b.local("at", sub(call("size", ghosts), i(2)), "Pair being compared.")
    loop = b.loop(less(i(-1), at))
    found, _ = loop.when(equal(call("item", ghosts, at), arg("target")))
    found.give(call("item", ghosts, add(at, i(1))))
    loop.assign(at, sub(at, i(2)))
    b.give(i(0))

    b = p.function("show_loop_body", "Render a loop body, in which its break and continue are words.",
                   (STATE, NODE, ("body", INT, "Loop body."), ("leave", INT, "Break function."),
                    ("again", INT, "Continue function."), indent, OUT, DEPTH))
    ghosts = b.local("ghosts", slot(GHOSTS), "Known ghost functions.")
    size = b.local("size", call("size", ghosts), "Pairs before the loop.")
    for name, code in (("leave", 2), ("again", 3)):
        b.do("push", ghosts, arg(name))
        b.do("push", ghosts, i(code))
    nested(b, arg("body"))
    b.do("truncate", ghosts, size)
    b.give(i(0))

    def loop_body(block, body, leave, again):
        block.do("show_loop_body", arg("s"), arg("node"), body, leave, again, arg("indent"), arg("out"),
                 arg("depth"))

    b = p.function("show_definition", "Render a variable definition.", place)
    variable = b.local("variable", _child(arg("node"), 0), "Variable.")
    b.do("put_indent", arg("out"), arg("indent"))
    puts(b, arg("out"), "let v")
    b.do("show_number", arg("out"), variable)
    puts(b, arg("out"), ": ")
    b.do("put_type", arg("out"), _child(variable, 0))
    puts(b, arg("out"), " = ")
    shown(b, _child(arg("node"), 1))
    b.do("put_words", arg("s"), arg("out"), variable, t("  # "))
    b.do("line_end", arg("s"), arg("node"), arg("out"))
    b.give(i(0))

    b = p.function("show_jump", "Render a return, break or continue.",
                   (*place, ("code", INT, "1 return, 2 break, 3 continue.")))
    b.do("put_indent", arg("out"), arg("indent"))
    for code, word in ((1, "return"), (2, "break"), (3, "continue")):
        chosen, _ = b.when(equal(arg("code"), i(code)))
        puts(chosen, arg("out"), word)
    listing = b.local("listing", _child(arg("node"), 1), "Argument list.")
    loop, index = _each(b, "at", _count(listing))
    puts(loop, arg("out"), " ")
    shown(loop, call("show_value", arg("s"), listing, index))
    _next(loop, index)
    b.do("line_end", arg("s"), arg("node"), arg("out"))
    b.give(i(0))

    b = p.function("show_if", "Render an if statement.", place)
    emit(b, "if ", value(0), ":")
    nested(b, value(1))
    otherwise = b.local("otherwise", value(2), "Else block.")
    some, _ = b.when(_count(otherwise))
    line(some, "else:")
    nested(some, otherwise)
    b.give(i(0))

    b = p.function("show_while", "Render a while loop.", place)
    emit(b, "while ", value(0), ":")
    loop_body(b, value(1), value(2), value(3))
    b.give(i(0))

    b = p.function("show_for", "Render a for loop.", place)
    emit(b, "for:")
    nested(b, value(0))
    b.do("put_indent", arg("out"), arg("indent"))
    puts(b, arg("out"), "while ")
    shown(b, value(2))
    puts(b, arg("out"), ":\n")
    loop_body(b, value(3), value(4), value(5))
    line(b, "after each iteration:")
    nested(b, value(1))
    b.give(i(0))

    b = p.function("show_scope", "Render a block with a cleanup.", place)
    emit(b, "scope:")
    nested(b, value(0))
    line(b, "cleanup:")
    nested(b, value(1))
    b.give(i(0))

    b = p.function("show_protected", "Render a try statement.", place)
    emit(b, "try:")
    nested(b, value(0))
    catches = b.local("catches", value(1), "Catch clause list.")
    loop, index = _each(b, "at", _count(catches))
    clause = loop.local("clause", _child(catches, index), "Catch clause.")
    loop.do("put_indent", arg("out"), arg("indent"))
    puts(loop, arg("out"), "catch ")
    loop.do("put_exception", arg("out"), _child(clause, 0))
    puts(loop, arg("out"), ":\n")
    nested(loop, _child(clause, 1))
    _next(loop, index)
    final = b.local("final", value(2), "Final block.")
    some, _ = b.when(_count(final))
    line(some, "finally:")
    nested(some, final)
    b.give(i(0))

    b = p.function("show_match", "Render a match and its arms.", place)
    emit(b, "match ", _child(arg("node"), 0), ":")
    at = b.local("arm_at", i(1), "Arm being rendered.")
    loop = b.loop(less(at, _count(arg("node"))))
    arm = loop.local("arm", _child(arg("node"), at), "Arm.")
    parts = loop.local("parts", _count(arm), "Case, variable and body.")
    loop.do("put_indent", arg("out"), arg("indent"))
    puts(loop, arg("out"), "case ")
    loop.do("put_name", arg("s"), _child(arm, 0), arg("out"))
    bound, _ = loop.when(equal(parts, i(3)))
    puts(bound, arg("out"), " v")
    bound.do("show_number", arg("out"), _child(arm, 1))
    puts(loop, arg("out"), ":\n")
    nested(loop, _child(arm, sub(parts, i(1))))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("show_statement", "Render one statement.", place)
    kind = b.local("kind", _kind(arg("node")), "Node kind.")
    matching, _ = b.when(equal(kind, i(int(K.MATCH))))
    matching.do("show_match", *here())
    matching.give(i(0))
    defined, _ = b.when(equal(kind, i(int(K.VARIABLE_DEFINITION))))
    defined.do("show_definition", *here())
    defined.give(i(0))
    assigned, _ = b.when(equal(kind, i(int(K.VARIABLE_ASSIGNMENT))))
    assigned.do("put_indent", arg("out"), arg("indent"))
    puts(assigned, arg("out"), "v")
    assigned.do("show_number", arg("out"), _child(arg("node"), 0))
    puts(assigned, arg("out"), " = ")
    shown(assigned, _child(arg("node"), 1))
    assigned.do("line_end", arg("s"), arg("node"), arg("out"))
    assigned.give(i(0))
    calling, _ = b.when(equal(kind, i(int(K.FUNCTION_CALL))))
    target = calling.local("target", _child(arg("node"), 0), "Called function.")
    count = calling.local("count", _count(_child(arg("node"), 1)), "Arguments.")
    code = calling.local("code", call("ghost_word", arg("s"), target), "Jump, or 0.")
    jump, _ = calling.when(code)
    jump.do("show_jump", *here(), code)
    jump.give(i(0))
    for builtin, arity, renderer in (("if_then_else", 3, "show_if"), ("while_loop", 4, "show_while"),
                                     ("for_loop", 6, "show_for"), ("scoped_cleanup", 2, "show_scope"),
                                     ("try_statement", 3, "show_protected")):
        chosen, _ = calling.when({"and": [equal(target, i(BUILTINS[builtin])), equal(count, i(arity))]})
        chosen.do(renderer, *here())
        chosen.give(i(0))
    emit(b, "", arg("node"))
    b.give(i(0))

    b = p.function("show_block", "Render the statements of a block.", place)
    wrong, _ = b.when({"or": [less(i(_MAX_DEPTH), arg("depth")),
                              {"not": equal(_kind(arg("node")), i(int(K.BLOCK)))}]})
    wrong.do("put_indent", arg("out"), arg("indent"))
    puts(wrong, arg("out"), "?block ")
    wrong.do("show_number", arg("out"), arg("node"))
    puts(wrong, arg("out"), "\n")
    wrong.give(i(0))
    ids, _ = b.when(slot(SHOW_IDS))
    ids.do("put_indent", arg("out"), arg("indent"))
    puts(ids, arg("out"), "# block ")
    ids.do("show_number", arg("out"), arg("node"))
    puts(ids, arg("out"), "\n")
    loop, index = _each(b, "at", _count(arg("node")))
    loop.do("show_statement", arg("s"), _child(arg("node"), index), arg("indent"), arg("out"), arg("depth"))
    _next(loop, index)
    b.give(i(0))


def view_functions(p):
    """Author the function, the list and the commands that show them."""
    b = p.function("text_before", "Return whether one text buffer sorts before another.",
                   (("left", INT, "Text buffer."), ("right", INT, "Text buffer.")))
    left = b.local("left_size", call("word", arg("left"), i(0)), "Bytes of the first.")
    right = b.local("right_size", call("word", arg("right"), i(0)), "Bytes of the second.")
    at = b.local("at", i(0), "Byte being compared.")
    going = b.local("going", i(1), "Whether the texts agree so far.")
    loop = b.loop(going)
    inside, outside = loop.when({"and": [less(at, left), less(at, right)]})
    outside.assign(going, i(0))
    first = inside.local("first", call("byte", arg("left"), add(i(8), at)), "Byte of the first.")
    second = inside.local("second", call("byte", arg("right"), add(i(8), at)), "Byte of the second.")
    agree, differ = inside.when(equal(first, second))
    agree.assign(at, add(at, i(1)))
    differ.give(less(first, second))
    b.give(less(left, right))

    b = p.function("raise_names", "Return the names of a set of exceptions in order.",
                   (("set", INT, "Set of exceptions."),), result_intention="Vector of text buffers.")
    names = b.local("names", _new_vector(), "Names in order.")
    loop, index = _each(b, "member", call("size", arg("set")))
    error = loop.local("error", call("item", arg("set"), index), "Exception.")
    name = loop.local("name", call("text_buffer"), "Its name.")
    library, typed = loop.when(less(error, i(0)))
    puts(library, name, "any of library ")
    library.do("show_number", name, sub(i(0), error))
    typed.do("put_exception", name, error)
    at = loop.local("at", i(0), "Insertion place.")
    searching = loop.local("searching", i(1), "Whether a later place may be needed.")
    search = loop.loop(searching)
    inside, outside = search.when(less(at, call("size", names)))
    outside.assign(searching, i(0))
    later, here = inside.when(call("text_before", name, call("item", names, at)))
    later.assign(searching, i(0))
    here.assign(at, add(at, i(1)))
    loop.do("insert", names, at, name)
    _next(loop, index)
    b.give(names)

    b = p.function("put_raises", "Append the line naming the exceptions of a function, if any.",
                   (OUT, ("set", INT, "Set of exceptions.")))
    names = b.local("names", call("raise_names", arg("set")), "Names in order.")
    some, _ = b.when(call("size", names))
    puts(some, arg("out"), "    raises: ")
    loop, index = _each(some, "written", call("size", names))
    later, _ = loop.when(index)
    puts(later, arg("out"), ", ")
    loop.do("append", arg("out"), call("item", names, index))
    _next(loop, index)
    puts(some, arg("out"), "\n")
    b.do("release", names)
    b.give(i(0))

    b = p.function("put_head", "Append the first line of a function: its name, export and intention.",
                   (STATE, NODE, OUT, ("entry", INT, "Entry function to mark, or 0.")))
    imported, local = b.when(call("show_has", arg("s"), i(7), arg("node")))
    imported.do("put_function", arg("s"), arg("out"), arg("node"))
    puts(imported, arg("out"), " (import, node ")
    imported.do("show_number", arg("out"), arg("node"))
    puts(imported, arg("out"), ")")
    puts(local, arg("out"), "f")
    local.do("show_number", arg("out"), arg("node"))
    public, _ = local.when(call("show_has", arg("s"), i(6), arg("node")))
    record = public.local("record", slot(RECORD), "Record buffer.")
    named, _ = public.when(call("byte", record, i(8)))
    puts(named, arg("out"), " (export ")
    named.do("show_number", arg("out"), call("signed", record, i(9), i(16)))
    puts(named, arg("out"), ")")
    main, _ = local.when(equal(arg("node"), arg("entry")))
    puts(main, arg("out"), " (entry)")
    b.do("put_words", arg("s"), arg("out"), arg("node"), t("  # "))
    puts(b, arg("out"), "\n")
    b.give(i(0))

    b = p.function("show_definitions", "Append the parameters or the result of a function.",
                   (STATE, ("list", INT, "Definition list."), ("label", TEXT, "Line start."),
                    ("named", INT, "Whether parameters are named."), OUT))
    loop, index = _each(b, "at", _count(arg("list")))
    definition = loop.local("definition", _child(arg("list"), index), "Definition.")
    loop.do("put", arg("out"), call("bytes_of", arg("label")))
    named, _ = loop.when(arg("named"))
    puts(named, arg("out"), "p")
    named.do("show_number", arg("out"), definition)
    puts(named, arg("out"), ": ")
    loop.do("put_type", arg("out"), _child(definition, 0))
    loop.do("put_words", arg("s"), arg("out"), definition, t("  # "))
    puts(loop, arg("out"), "\n")
    _next(loop, index)
    b.give(i(0))

    b = p.function("show_function", "Append the pseudocode of one function.", (STATE, NODE, OUT))
    prototype = b.local("prototype", call("first_of_kind", arg("s"), arg("node"),
                                          i(int(K.FUNCTION_PROTOTYPE))), "Prototype.")
    imported = b.local("imported", call("show_has", arg("s"), i(7), arg("node")), "Whether imported.")
    b.do("put_head", arg("s"), arg("node"), arg("out"), i(0))
    named = b.local("named", {"not": imported}, "Whether parameters are named.")
    typed, _ = b.when(prototype)
    typed.do("show_definitions", arg("s"), _child(prototype, 1), t("    in  "), named, arg("out"))
    typed.do("show_definitions", arg("s"), _child(prototype, 0), t("    out "), i(0), arg("out"))
    errors = b.local("errors", _new_vector(), "Exceptions of the function.")
    external, own = b.when(imported)
    external.do("import_raises", arg("s"), arg("node"), errors)
    definitions = own.local("definitions", slot(DEFINITIONS), "Known functions.")
    at = own.local("at", call("lower_bound", definitions, arg("node")), "Index of the function.")
    listed, _ = own.when(less(at, call("size", definitions)))
    same, _ = listed.when(equal(call("item", definitions, at), arg("node")))
    same.do("add_set", call("item", slot(RAISES), at), errors)
    b.do("put_raises", arg("out"), errors)
    b.do("release", errors)
    body, _ = b.when(named)
    block = body.local("block", call("first_of_kind", arg("s"), arg("node"), i(int(K.BLOCK))), "Body.")
    empty = body.local("empty", i(0), "Whether there is no statement.")
    present, _ = body.when(block)
    present.assign(empty, {"not": _count(block)})
    unimplemented, written = body.when(empty)
    puts(unimplemented, arg("out"), "    (unimplemented)\n")
    ghosts = written.local("ghosts", slot(GHOSTS), "Ghost functions.")
    written.do("truncate", ghosts, i(0))
    written.do("push", ghosts, call("first_of_kind", arg("s"), arg("node"), i(int(K.GHOST_FUNCTION))))
    written.do("push", ghosts, i(1))
    written.do("show_block", arg("s"), block, i(4), arg("out"), i(0))
    b.give(i(0))

    b = p.function("exports_by_id", "Return the exported functions, ordered by external ID.",
                   (STATE, ("externals", INT, "Empty vector receiving the external IDs.")),
                   result_intention="Vector of the functions.")
    nodes = b.local("nodes", _new_vector(), "Exported functions.")
    node = b.local("exported", call("first_key_after", slot(SESSION), i(6), i(0)), "Exported node.")
    loop = b.loop(node)
    loop.do("show_has", arg("s"), i(6), node)
    record = loop.local("record", slot(RECORD), "Record buffer.")
    named, _ = loop.when(call("byte", record, i(8)))
    external = named.local("external", call("signed", record, i(9), i(16)), "External ID.")
    at = named.local("at", call("lower_bound", arg("externals"), external), "Place by external ID.")
    named.do("insert", arg("externals"), at, external)
    named.do("insert", nodes, at, node)
    loop.assign(node, call("first_key_after", slot(SESSION), i(6), node))
    b.give(nodes)

    b = p.function("entry_of", "Return the entry function, or 0.", (STATE,))
    record = b.local("record", slot(RECORD), "Record buffer.")
    present, _ = b.when(less(i(0), call("load", slot(SESSION), record, i(1), i(1))))
    set_entry, _ = present.when(call("byte", record, i(8)))
    set_entry.give(call("word", record, i(16)))
    b.give(i(0))

    b = p.function("show_chosen", "Write the chosen functions and everything they call; imports come last.",
                   (STATE, ("chosen", INT, "Vector of functions, extended with the called ones.")))
    b.do("find_raises", arg("s"), arg("chosen"))
    done = b.local("done", _new_vector(), "Functions already shown.")
    imports = b.local("imports", _new_vector(), "Imports to show last.")
    written = b.local("written", i(0), "Number of functions written.")
    pending = b.local("pending", i(0), "Function being shown.")
    loop = b.loop(less(pending, call("size", arg("chosen"))))
    node = loop.local("node", call("item", arg("chosen"), pending), "Function.")
    loop.assign(pending, add(pending, i(1)))
    new, _ = loop.when(call("add_sorted", done, node))
    external, own = new.when(call("show_has", arg("s"), i(7), node))
    external.do("push", imports, node)
    called = own.local("called", slot(CALLED), "Functions called by it.")
    own.do("truncate", called, i(0))
    out = own.local("out", call("text_buffer"), "Its pseudocode.")
    later, _ = own.when(written)
    puts(later, out, "\n")
    own.do("show_function", arg("s"), node, out)
    own.do("show_print", out)
    own.assign(written, add(written, i(1)))
    follow, index = _each(own, "at", call("size", called))
    follow.do("push", arg("chosen"), call("item", called, index))
    _next(follow, index)
    loop, index = _each(b, "import_at", call("size", imports))
    out = loop.local("text", call("text_buffer"), "Its description.")
    later, _ = loop.when(written)
    puts(later, out, "\n")
    loop.do("show_function", arg("s"), call("item", imports, index), out)
    loop.do("show_print", out)
    loop.assign(written, add(written, i(1)))
    _next(loop, index)
    empty, _ = b.when({"not": written})
    empty.write("\n")
    b.give(i(0))

    usage = "usage: gubid function-show DIRECTORY [NODE...] [--export N]... [--ids]\n"
    b = p.function("function_show_command", "Run function-show DIRECTORY [NODE...] [--export N] [--ids].",
                   result_intention="Exit status.")
    count = b.local("count", call("count"), "Number of arguments.")
    short, _ = b.when(less(count, i(2)))
    short.do("error", t(usage))
    short.give(i(2))
    chosen = b.local("chosen", _new_vector(), "Functions to show.")
    wanted = b.local("wanted", _new_vector(), "External IDs to show.")
    ids = b.local("ids", i(0), "Whether node IDs follow expressions.")
    at = b.local("at", i(2), "Argument being read.")
    loop = b.loop(less(at, count))
    word = loop.local("word", call("argument", at), "Argument.", TEXT)
    data = loop.local("data", call("bytes_of", word), "Its bytes.", BYTES)
    taken = loop.local("taken", i(0), "Whether it has been read.")
    flag, _ = loop.when(call("equals", data, _text("--ids")))
    flag.assign(ids, i(1))
    flag.assign(taken, i(1))
    export, _ = loop.when(call("equals", data, _text("--export")))
    export.assign(at, add(at, i(1)))
    missing, given = export.when(equal(at, count))
    missing.do("error", t(usage))
    missing.give(i(2))
    given.do("push", wanted, call("parse", call("argument", at)))
    export.assign(taken, i(1))
    node, _ = loop.when({"not": taken})
    node.do("push", chosen, call("parse", word))
    loop.assign(at, add(at, i(1)))
    session, record = open_session(b, "the viewer", call("argument", i(1)))
    s = b.local("view", call("show_load", session, record), "State of the view.")
    b.do("store_word", s, i(8 * SHOW_IDS), ids)
    externals = b.local("externals", _new_vector(), "External IDs in order.")
    exports = b.local("exports", call("exports_by_id", s, externals), "Exported functions.")
    loop, index = _each(b, "export_at", call("size", wanted))
    external = loop.local("external", call("item", wanted, index), "External ID.")
    place = loop.local("place", call("lower_bound", externals, external), "Its index.")
    found = loop.local("found", i(0), "Whether it is exported.")
    inside, _ = loop.when(less(place, call("size", externals)))
    same, _ = inside.when(equal(call("item", externals, place), external))
    same.do("push", chosen, call("item", exports, place))
    same.assign(found, i(1))
    absent, _ = loop.when({"not": found})
    absent.do("error", call("text_of", call("concat", call("concat",
              _text("Error: No exported function has external ID "), call("bytes_of", call("format", external))),
              _text("\n"))))
    absent.give(i(1))
    _next(loop, index)
    default, _ = b.when({"not": call("size", chosen)})
    entry = default.local("entry", call("entry_of", s), "Entry function.")
    listed = default.local("listed", i(0), "Whether the entry is exported.")
    loop, index = _each(default, "public_at", call("size", exports))
    public = loop.local("public", call("item", exports, index), "Exported function.")
    loop.do("push", chosen, public)
    same, _ = loop.when(equal(public, entry))
    same.assign(listed, i(1))
    _next(loop, index)
    first, _ = default.when({"and": [{"not": listed}, {"not": equal(entry, i(0))}]})
    first.do("insert", chosen, i(0), entry)
    loop, index = _each(b, "check_at", call("size", chosen))
    target = loop.local("target", call("item", chosen, index), "Chosen node.")
    wrong, _ = loop.when({"not": equal(call("show_kind", s, target), i(int(K.FUNCTION_DEFINITION)))})
    wrong.do("error", call("text_of", call("concat", call("concat", _text("Error: Node "),
             call("bytes_of", call("format", target))), _text(" is not a function definition\n"))))
    wrong.give(i(1))
    _next(loop, index)
    b.do("show_chosen", s, chosen)
    b.give(i(0))

    b = p.function("functions_command", "Run functions DIRECTORY: list every function with its intention.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(2))})
    wrong.do("error", t("usage: gubid functions DIRECTORY\n"))
    wrong.give(i(2))
    session, record = open_session(b, "the viewer", call("argument", i(1)))
    s = b.local("view", call("show_load", session, record), "State of the view.")
    entry = b.local("entry", call("entry_of", s), "Entry function.")
    imports = b.local("imports", _new_vector(), "Imports, listed last.")
    node = b.local("node", call("first_key_after", session, i(2), i(0)), "Node.")
    loop = b.loop(node)
    function, other = loop.when(equal(call("show_kind", s, node), i(int(K.FUNCTION_DEFINITION))))
    out = function.local("out", call("text_buffer"), "Its line.")
    function.do("put_head", s, node, out, entry)
    function.do("show_print", out)
    external, _ = other.when(call("show_has", s, i(7), node))
    external.do("push", imports, node)
    loop.assign(node, call("first_key_after", session, i(2), node))
    loop, index = _each(b, "import_at", call("size", imports))
    out = loop.local("text", call("text_buffer"), "Its line.")
    loop.do("put_head", s, call("item", imports, index), out, i(0))
    loop.do("show_print", out)
    _next(loop, index)
    b.give(i(0))


def views_functions(p):
    """Author every function of the store-init, check, functions and function-show commands."""
    store_functions(p)
    graph_functions(p)
    raise_functions(p)
    expression_functions(p)
    statement_functions(p)
    view_functions(p)
