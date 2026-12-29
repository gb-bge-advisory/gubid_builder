"""Author the edit command of the `gubid` program (self-hosting stage 3).

The command changes a GUBID database directory without Python or SQLite: it takes
the directory lock, recovers an interrupted change, grows the file when needed,
stages the new records, saves the journal name in the state file and commits
through library 18. A change of nodes or edges is committed only after the graph
check of library 83 passes. `generate_gubid.py` assembles the program.

    gubid edit DIRECTORY intention NODE TEXT
    gubid edit DIRECTORY value NODE VALUE
    gubid edit DIRECTORY add-node KIND INTENTION
    gubid edit DIRECTORY add-edge SOURCE TARGET KIND POSITION
    gubid edit DIRECTORY remove-edge EDGE
    gubid edit DIRECTORY remove-node NODE
"""

from gubid.migration import MIN_EDGE_ID
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.store import DATABASE, STATE, VERSION, _BITMAP, _FIRST_MANAGED, _RESERVE, _SEGMENT
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, mul, sub, t

BITMAP, FIRST_MANAGED, RESERVE, SEGMENT = _BITMAP, _FIRST_MANAGED, _RESERVE, _SEGMENT
STANDARD = {  # name: library, operation, parameters
    "count": (84, 1, 0), "argument": (84, 2, 1), "output": (84, 3, 1), "error": (84, 4, 1),
    "format": (84, 6, 1), "parse": (84, 7, 1), "read_file": (4, 1, 1), "replace_file": (4, 3, 2),
    "length": (3, 3, 1), "get": (3, 4, 2), "slice": (3, 5, 3), "concat": (3, 6, 2), "equals": (3, 8, 2),
    "bytes_of": (3, 10, 1), "text_of": (3, 11, 1),
    "open_file": (6, 1, 2), "close_file": (6, 2, 1), "lock_file": (6, 8, 2), "allocate": (6, 10, 1),
    "byte": (6, 12, 2), "resize": (6, 16, 2), "copy_bytes": (6, 20, 3), "fill": (6, 14, 4), "copy": (6, 15, 5),
    "word": (6, 28, 2),
}
IMPORTED = {  # name: library, operation
    "make_header": (9, 10), "open_recovered": (10, 13), "cache_create": (11, 1),
    "release_cache": (11, 2), "page_count": (11, 6),
    "write_set_create": (18, 1), "release_write_set": (18, 2), "staged_pages": (18, 3),
    "read_page": (18, 4), "write_page": (18, 5), "commit_pages": (18, 7), "commit_growth": (18, 10),
    "bitmap_new": (25, 1), "bitmap_free": (25, 2), "bitmap_release": (25, 4), "bitmap_grow": (25, 9),
    "next_leaf": (81, 7), "put_record": (82, 2), "delete_record": (82, 3), "read_record": (82, 4),
    "flush": (82, 5), "graph_work_size": (83, 1), "graph_problem": (83, 2),
    "store_word": (9, 15),
}
# The commands, numbered from 1, with their argument counts. The first three take a text.
COMMANDS = (("intention", 4), ("value", 4), ("add-node", 4), ("add-edge", 6), ("remove-edge", 3),
            ("remove-node", 3))
TEXT_COMMANDS = 3
USAGE = "".join(f"{'usage: ' if not index else '       '}gubid edit DIRECTORY {line}\n" for index, line in enumerate((
    "intention NODE TEXT", "value NODE VALUE", "add-node KIND INTENTION",
    "add-edge SOURCE TARGET KIND POSITION", "remove-edge EDGE", "remove-node NODE")))
EDGE_TABLES = (3, 8, 9)


def _text_bytes(value):
    return call("bytes_of", t(value))


def _join(*parts):
    """Concatenate byte strings; literal strings are converted."""
    result = None
    for part in parts:
        part = _text_bytes(part) if isinstance(part, str) else part
        result = part if result is None else call("concat", result, part)
    return result


def _decimal(value):
    return call("bytes_of", call("format", value))


def _refuse(block, *parts):
    """Write an error and return the empty message from a change function."""
    block.do("error", call("text_of", _join(*parts, "\n")))
    block.give(_text_bytes(""))


def _done(block, verb, value):
    """Return the success message of a change function."""
    block.give(_join(verb + " ", _decimal(value), "\n"))


def _argument(index):
    """Return argument `index` of `gubid edit`, counted after the word edit."""
    return call("argument", i(index + 1))


def _argument_bytes(index):
    return call("bytes_of", _argument(index))


def _changes(p):
    """Author one function per command; each stages records and returns its success message, empty when refused."""
    context = ("context", INT, "Context buffer of the record session.")
    record = ("record", INT, "Buffer receiving records.")
    session = (context, record)
    changed = {"result": BYTES, "result_intention": "Message of the change, or empty when refused."}

    b = p.function("set_intention", "Set the intention of a node.", session, **changed)
    node = b.local("node", call("parse", _argument(2)), "Node to change.")
    absent, _ = b.when(less(call("load", arg("context"), arg("record"), i(2), node), i(0)))
    _refuse(absent, "No such node")
    intention = b.local("intention", _argument_bytes(3), "New intention as UTF-8.", BYTES)
    length = b.local("text_length", call("length", intention), "Bytes of the new intention.")
    new_size = b.local("new_size", add(length, i(32)), "Length of the new record.")
    b.do("resize", arg("record"), new_size)
    b.do("store_word", arg("record"), i(24), length)
    b.do("copy_bytes", arg("record"), i(32), intention)
    b.do("put_record", arg("context"), i(2), node, arg("record"), new_size, i(0))
    _done(b, "Updated node", node)

    b = p.function("set_value", "Set the value of an integer, float64 or text constant.", session, **changed)
    node = b.local("node", call("parse", _argument(2)), "Node to change.")
    absent, _ = b.when(less(call("load", arg("context"), arg("record"), i(2), node), i(0)))
    _refuse(absent, "No such node")
    kind = b.local("kind", call("word", arg("record"), i(16)), "Kind of the node.")
    whole = equal(kind, i(int(NodeKind.INTEGER_CONSTANT)))
    fractional = equal(kind, i(int(NodeKind.FLOAT64_CONSTANT)))
    numeric, other = b.when({"or": [whole, fractional]})
    number = numeric.local("number", i(0), "Value, or the IEEE 754 bits of a float64.")
    integer, floating = numeric.when(whole)
    integer.assign(number, call("parse", _argument(3)))
    parsed, refused = floating.attempt(BUILTINS["numeric_range_exception"])
    parsed.assign(number, call("float_bits", call("parse_float64", _argument(3))))
    _refuse(refused, "float64 constant must be a finite number or decimal text")
    sign = numeric.local("sign", i(0), "1 for a negative value.")
    magnitude = numeric.local("magnitude", number, "Stored magnitude.")
    negative, _ = numeric.when(less(number, i(0)))
    negative.assign(sign, i(1))
    negative.assign(magnitude, sub(i(-1), number))
    numeric.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDI01"))
    numeric.do("store_word", arg("record"), i(8), sign)
    numeric.do("store_word", arg("record"), i(16), magnitude)
    numeric.do("put_record", arg("context"), i(4), node, arg("record"), i(24), i(0))
    _done(numeric, "Updated node", node)
    textual = {"or": [equal(kind, i(int(NodeKind.TEXT_CONSTANT))), equal(kind, i(int(NodeKind.RECORD_FIELD)))]}
    unsupported, _ = other.when({"not": textual})
    _refuse(unsupported, "The node is not an integer, float64 or text constant")
    value = b.local("value", _argument_bytes(3), "New text as UTF-8.", BYTES)
    length = b.local("text_length", call("length", value), "Bytes of the new text.")
    size = b.local("size", add(length, i(16)), "Length of the record.")
    b.do("resize", arg("record"), size)
    b.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDT01"))
    b.do("store_word", arg("record"), i(8), length)
    b.do("copy_bytes", arg("record"), i(16), value)
    b.do("put_record", arg("context"), i(5), node, arg("record"), size, i(0))
    _done(b, "Updated node", node)

    b = p.function("last_key", "Return the largest key of a table.",
                   (context, ("table", INT, "Record table.")), result_intention="The key, or 0 when empty.")
    last = b.local("last", i(0), "Largest key seen.")
    key = b.local("key", call("first_key_after", arg("context"), arg("table"), i(0)), "Next key.")
    more = b.loop(key)
    more.assign(last, key)
    more.assign(key, call("first_key_after", arg("context"), arg("table"), key))
    b.give(last)

    b = p.function("add_node", "Add a node with a kind and an intention.", session, **changed)
    kind = b.local("kind", call("parse", _argument(2)), "Kind of the new node.")
    unknown, _ = b.when({"or": [less(kind, i(1)), less(i(int(max(NodeKind))), kind)]})
    _refuse(unknown, "Unknown node kind")
    node = b.local("node", call("last_key", arg("context"), i(2)), "Largest node ID.")
    reserved, _ = b.when(less(node, i(RESERVED_NODE_ID_MAX)))
    reserved.assign(node, i(RESERVED_NODE_ID_MAX))
    b.assign(node, add(node, i(1)))
    intention = b.local("intention", _argument_bytes(3), "Intention as UTF-8.", BYTES)
    length = b.local("text_length", call("length", intention), "Bytes of the intention.")
    size = b.local("size", add(length, i(32)), "Length of the record.")
    b.do("resize", arg("record"), size)
    b.do("fill", arg("record"), i(0), i(32), i(0))
    b.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDN01"))
    # A positive kind has sign byte 0; the byte after it says the node is activated.
    b.do("store_word", arg("record"), i(8), i(256))
    b.do("store_word", arg("record"), i(16), kind)
    b.do("store_word", arg("record"), i(24), length)
    b.do("copy_bytes", arg("record"), i(32), intention)
    b.do("put_record", arg("context"), i(2), node, arg("record"), size, i(1))
    _done(b, "Added node", node)

    b = p.function("position_used", "Say whether a source already has an edge at a position.",
                   session + (("source", INT, "Source node."), ("position", INT, "Edge position.")),
                   result_intention="1 when the position is taken, else 0.")
    for table in EDGE_TABLES:
        key = b.local(f"key{table}", call("first_key_after", arg("context"), i(table), i(0)), "Edge record.")
        more = b.loop(key)
        more.do("load", arg("context"), arg("record"), i(table), key)
        same, _ = more.when({"and": [equal(call("word", arg("record"), i(24)), arg("source")),
                                     equal(call("signed", arg("record"), i(9), i(48)), arg("position"))]})
        same.give(i(1))
        more.assign(key, call("first_key_after", arg("context"), i(table), key))
    b.give(i(0))

    b = p.function("add_edge", "Add an edge from a source node to a target node.", session, **changed)
    source = b.local("source", call("parse", _argument(2)), "Source node, or 0 for the root.")
    target = b.local("target", call("parse", _argument(3)), "Target node.")
    kind = b.local("kind", call("parse", _argument(4)), "1 for containment, 2 for reference.")
    position = b.local("position", call("parse", _argument(5)), "Position among the source's edges.")
    invalid, _ = b.when({"or": [less(source, i(0)), less(target, i(1))]})
    _refuse(invalid, "Invalid source or target node")
    wrong, _ = b.when({"or": [{"or": [less(kind, i(1)), less(i(2), kind)]},
                              {"and": [equal(source, i(0)), {"not": equal(kind, i(1))}]}]})
    _refuse(wrong, "Invalid edge kind for source")
    taken, _ = b.when(call("position_used", arg("context"), arg("record"), source, position))
    _refuse(taken, "Node ", _decimal(source), " already has an edge at position ", _decimal(position))
    edge = b.local("edge", add(call("last_key", arg("context"), i(3)), i(1)), "ID of the new edge.")
    sign = b.local("sign", i(0), "Sign byte of the position, in the second byte of its word.")
    magnitude = b.local("magnitude", position, "Stored position.")
    negative, _ = b.when(less(position, i(0)))
    negative.assign(sign, i(256))
    negative.assign(magnitude, sub(i(-1), position))
    b.do("resize", arg("record"), i(56))
    b.do("fill", arg("record"), i(0), i(56), i(0))
    b.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDE01"))
    b.do("store_word", arg("record"), i(8), sign)
    b.do("store_word", arg("record"), i(16), edge)
    b.do("store_word", arg("record"), i(24), source)
    b.do("store_word", arg("record"), i(32), target)
    b.do("store_word", arg("record"), i(40), kind)
    b.do("store_word", arg("record"), i(48), magnitude)
    b.do("put_record", arg("context"), i(3), edge, arg("record"), i(56), i(1))
    _done(b, "Added edge", edge)

    b = p.function("remove_edge", "Remove an edge.", session, **changed)
    edge = b.local("edge", call("parse", _argument(2)), "Edge to remove.")
    table = b.local("table", i(3), "Table holding the edge.")
    key = b.local("key", edge, "Record key.")
    negative, _ = b.when(less(edge, i(0)))
    negative.assign(table, i(8))
    negative.assign(key, sub(i(0), edge))
    zero, _ = b.when(equal(edge, i(0)))
    zero.assign(table, i(9))
    zero.assign(key, i(2))
    minimum, _ = b.when(equal(edge, i(MIN_EDGE_ID)))
    minimum.assign(table, i(9))
    minimum.assign(key, i(1))
    absent, _ = b.when(less(call("load", arg("context"), arg("record"), table, key), i(0)))
    _refuse(absent, "No such edge")
    b.do("delete_record", arg("context"), table, key)
    _done(b, "Removed edge", edge)

    b = p.function("remove_node", "Remove a node and its constant value.", session, **changed)
    node = b.local("node", call("parse", _argument(2)), "Node to remove.")
    reserved, _ = b.when(less(node, i(RESERVED_NODE_ID_MAX + 1)))
    _refuse(reserved, "Reserved nodes cannot be removed")
    absent, _ = b.when(less(call("load", arg("context"), arg("record"), i(2), node), i(0)))
    _refuse(absent, "No such node")
    b.do("delete_record", arg("context"), i(2), node)
    for table in (4, 5, 10):
        present, _ = b.when(less(i(-1), call("load", arg("context"), arg("record"), i(table), node)))
        present.do("delete_record", arg("context"), i(table), node)
    _done(b, "Removed node", node)

    b = p.function("check_graph", "Verify references and containment of the staged graph.", (context,),
                   result_intention="0 when sound, else 1 after describing the problem.")
    work = b.local("work", call("allocate", call("graph_work_size", arg("context"))), "Work of the check.")
    entries = b.local("entries", call("allocate", i(4096)), "Entries of one leaf.")
    result = b.local("result", call("allocate", i(24)), "First problem found.")
    code = b.local("code", call("graph_problem", arg("context"), entries, work, result), "0 when sound.")
    sound, _ = b.when(equal(code, i(0)))
    sound.give(i(0))
    key = b.local("key", call("word", result, i(16)), "Record of the problem.")
    for number, parts in ((2, ("the entry function would not exist",)),
                          (3, ("a record would refer to missing node ", _decimal(key))),
                          (4, ("an edge would have a missing source",)),
                          (5, ("an edge would have a missing target",)),
                          (6, ("containment cycle at node ", _decimal(key)))):
        found, _ = b.when(equal(code, i(number)))
        found.do("error", call("text_of", _join("Refused: ", *parts, "\n")))
    other, _ = b.when({"or": [less(code, i(2)), less(i(6), code)]})
    other.do("error", t("Refused: invalid graph\n"))
    b.give(i(1))


def editor_functions(p):
    """Author the functions of the edit command."""
    b = p.function("path_in", "Return the path of a file of the database directory.",
                   (("directory", BYTES, "Database directory."), ("name", TEXT, "File name.")),
                   result=TEXT, result_intention="The path.")
    b.give(call("text_of", _join(arg("directory"), "/", call("bytes_of", arg("name")))))

    _changes(p)

    b = p.function("journal_name", "Return the journal file name of a transaction.",
                   (("number", INT, "Number of the transaction."), ("suffix", TEXT, "File name suffix.")),
                   result=TEXT, result_intention="The file name.")
    b.give(call("text_of", _join("tx-", _decimal(arg("number")), call("bytes_of", arg("suffix")))))

    b = p.function("start_journal", "Name the journal of a transaction in the state file and create it.",
                   (("directory", BYTES, "Database directory."), ("identity", INT, "Database identity."),
                    ("number", INT, "Number of this transaction.")),
                   result_intention="Locked handle of the unpublished journal.")
    # The journal name is recorded before the file exists, so an interrupted commit is recovered.
    saved = _join('{"format": "gubid-store", "version": ', _decimal(i(VERSION)), ', "identity": ',
                  _decimal(arg("identity")), ', "journal": "',
                  call("bytes_of", call("journal_name", arg("number"), t(".journal"))),
                  '", "transaction": ', _decimal(add(arg("number"), i(1))), "}")
    b.do("replace_file", call("path_in", arg("directory"), t(STATE)), saved)
    journal = b.local("journal", call("open_file", call("path_in", arg("directory"),
                                                        call("journal_name", arg("number"), t(".tmp"))), i(2)),
                      "New journal file.")
    b.do("lock_file", journal, i(2))
    b.give(journal)

    b = p.function("commit", "Commit the staged pages in one transaction.",
                   (("directory", BYTES, "Database directory."), ("identity", INT, "Database identity."),
                    ("number", INT, "Number of this transaction."),
                    ("write_set", INT, "Write set holding the staged pages.")))
    journal = b.local("journal", call("start_journal", arg("directory"), arg("identity"), arg("number")),
                      "Journal file.")
    staged = b.local("staged", call("staged_pages", arg("write_set")), "Pages to commit.")
    page = b.local("journal_page", call("allocate", i(4096)), "Journal header buffer.")
    indexes = b.local("indexes", call("allocate", mul(staged, i(8))), "Staged page numbers.")
    images = b.local("images", call("allocate", mul(staged, i(4096))), "Staged page images.")
    b.do("commit_pages", arg("write_set"), journal, arg("number"), page, indexes, images,
         call("text_of", arg("directory")), t(DATABASE), call("journal_name", arg("number"), t(".tmp")),
         call("journal_name", arg("number"), t(".journal")))
    b.do("close_file", journal)
    b.give(i(0))

    b = p.function("last_bitmap", "Return the last allocation bitmap page of a database of this size.",
                   (("pages", INT, "Pages in the database."),), result_intention="Bitmap page number.")
    last = b.local("last", i(BITMAP), "Last bitmap page found.")
    page = b.local("bitmap_page", i(FIRST_MANAGED + SEGMENT), "Next bitmap page.")
    more = b.loop(less(page, arg("pages")))
    more.assign(last, page)
    more.assign(page, add(page, i(SEGMENT + 1)))
    b.give(last)

    b = p.function("first_covered", "Return the first page a bitmap covers.",
                   (("bitmap_page", INT, "Bitmap page number."),), result_intention="Page number.")
    first, _ = b.when(equal(arg("bitmap_page"), i(BITMAP)))
    first.give(i(FIRST_MANAGED))
    b.give(add(arg("bitmap_page"), i(1)))

    b = p.function("free_pages", "Count the free pages usable by a change.",
                   (("write_set", INT, "Write set handle."), ("bitmap", INT, "Page buffer."),
                    ("pages", INT, "Pages in the database.")),
                   result_intention="Free pages, less a reserve in each bitmap.")
    # A bitmap may keep a remainder too small for another record.
    b.do("read_page", arg("write_set"), i(BITMAP), arg("bitmap"))
    total = b.local("total", sub(call("bitmap_free", arg("bitmap")), i(RESERVE)), "Usable free pages.")
    page = b.local("counted_page", i(FIRST_MANAGED + SEGMENT), "Next bitmap page.")
    more = b.loop(less(page, arg("pages")))
    more.do("read_page", arg("write_set"), page, arg("bitmap"))
    more.assign(total, add(total, sub(call("bitmap_free", arg("bitmap")), i(RESERVE))))
    more.assign(page, add(page, i(SEGMENT + 1)))
    b.give(total)

    b = p.function("grow", "Append free pages to the database in their own transaction.",
                   (("directory", BYTES, "Database directory."), ("identity", INT, "Database identity."),
                    ("number", INT, "Number of this transaction."),
                    ("write_set", INT, "Write set with nothing staged."),
                    ("pages", INT, "Pages in the database."), ("added", INT, "Pages wanted."),
                    ("bitmap", INT, "Page buffer.")))
    total = b.local("new_pages", add(arg("pages"), arg("added")), "Pages after growth.")
    # A bitmap page must cover at least one page after itself.
    end = b.local("end_bitmap", call("last_bitmap", total), "Last bitmap after growth.")
    short, _ = b.when({"and": [less(i(BITMAP), end), less(total, add(end, i(2)))]})
    short.assign(total, add(total, i(1)))
    last = b.local("old_bitmap", call("last_bitmap", arg("pages")), "Last bitmap before growth.")
    base = b.local("old_base", call("first_covered", last), "First page it covers.")
    count = b.local("old_count", sub(total, base), "Pages it covers after growth.")
    full, _ = b.when(less(i(SEGMENT), count))
    full.assign(count, i(SEGMENT))
    extended, _ = b.when(less(sub(arg("pages"), base), count))
    extended.do("read_page", arg("write_set"), last, arg("bitmap"))
    extended.do("bitmap_grow", arg("bitmap"), count)
    extended.do("write_page", arg("write_set"), last, arg("bitmap"))
    staged = b.local("staged", call("staged_pages", arg("write_set")), "Changed pages before the new ones.")
    size = b.local("size", mul(add(add(staged, i(1)), sub(total, arg("pages"))), i(4096)),
                   "Bytes of all page images.")
    header = b.local("header", call("allocate", i(4096)), "New header page.")
    indexes = b.local("indexes", call("allocate", mul(add(staged, i(1)), i(8))), "Staged page numbers.")
    images = b.local("images", call("allocate", size), "Page images.")
    b.do("fill", images, i(0), size, i(0))
    b.do("make_header", header, arg("identity"), total)
    b.do("copy", header, i(0), images, i(0), i(4096))
    # New bitmaps lie among the appended pages, which follow the staged ones.
    page = b.local("new_bitmap", i(FIRST_MANAGED + SEGMENT), "Bitmap page being prepared.")
    more = b.loop(less(page, total))
    new, _ = more.when(less(sub(arg("pages"), i(1)), page))
    covered = new.local("covered", sub(total, add(page, i(1))), "Pages the new bitmap covers.")
    large, _ = new.when(less(i(SEGMENT), covered))
    large.assign(covered, i(SEGMENT))
    new.do("bitmap_new", arg("bitmap"), add(page, i(1)), i(1))
    new.do("bitmap_release", arg("bitmap"), add(page, i(1)))
    several, _ = new.when(less(i(1), covered))
    several.do("bitmap_grow", arg("bitmap"), covered)
    new.do("copy", arg("bitmap"), i(0), images, mul(add(add(staged, i(1)), sub(page, arg("pages"))), i(4096)),
           i(4096))
    more.assign(page, add(page, i(SEGMENT + 1)))
    journal = b.local("journal", call("start_journal", arg("directory"), arg("identity"), arg("number")),
                      "Journal file.")
    b.do("commit_growth", arg("write_set"), journal, arg("number"), header, indexes, images, total,
         call("text_of", arg("directory")), t(DATABASE), call("journal_name", arg("number"), t(".tmp")),
         call("journal_name", arg("number"), t(".journal")))
    b.do("close_file", journal)
    b.give(i(0))

    b = p.function("open_change", "Lock a database directory and open a write session on it, growing the file "
                   "when it has too few free pages.",
                   (("directory", BYTES, "Database directory."), ("capacity", INT, "Write set capacity in pages.")),
                   result_intention="Words: identity, transaction number, write set, record session, record "
                                    "buffer; 0 for an unsupported directory.")
    # The directory lock serializes writers, including the Python tools.
    guard = b.local("guard", call("open_file", call("path_in", arg("directory"), t("lock")), i(1)), "Lock file.")
    b.do("lock_file", guard, i(2))
    state = b.local("state", call("read_file", call("path_in", arg("directory"), t(STATE))),
                    "Contents of the state file.", BYTES)
    version, _ = b.when({"not": equal(call("number_after", state, _text_bytes('"version": ')), i(VERSION))})
    version.do("error", t("Unsupported GUBID database directory\n"))
    version.give(i(0))
    identity = b.local("identity", call("number_after", state, _text_bytes('"identity": ')),
                       "Database identity.")
    last = b.local("journal", call("string_after", state, _text_bytes('"journal": "')),
                   "Journal of the last transaction.", TEXT)
    scratch = b.local("scratch", call("allocate", i(4096)), "Buffer for recovery and the header page.")
    database = b.local("database", call("path_in", arg("directory"), t(DATABASE)), "Database file path.", TEXT)
    opened = call("open_recovered", database, scratch, identity, call("text_of", arg("directory")), t(DATABASE))
    file = b.local("file", {"call": "open_recovered", "args": opened["args"] + [last]},
                   "Recovered and locked database file.")
    # Every lookup scans all slots, so a small cache is faster than a large one.
    cache = b.local("cache", call("cache_create", file, i(16), identity, scratch), "Page cache.")
    write_set = b.local("write_set", call("write_set_create", cache, arg("capacity")), "Write set.")
    session = b.local("session", call("context_new", write_set, call("page_count", cache)),
                      "Record session.")
    record = b.local("record", call("allocate", i(4096)), "Record buffer.")
    number = b.local("transaction", call("number_after", state, _text_bytes('"transaction": ')),
                     "Number of the next transaction.")
    # Page operations need a buffer of exactly one page; the record buffer grows.
    bitmap = b.local("bitmap", call("allocate", i(4096)), "Bitmap page buffer.")
    free = b.local("free", call("free_pages", write_set, bitmap, call("page_count", cache)), "Free pages.")
    wanted = b.local("wanted", sub(arg("capacity"), i(32)), "Free pages the change may use.")
    crowded, _ = b.when(less(free, wanted))
    crowded.do("grow", arg("directory"), identity, number, write_set, call("page_count", cache),
               add(sub(wanted, free), i(64)), bitmap)
    # The page count changed, so the change goes through a freshly opened database.
    crowded.do("release_write_set", write_set)
    crowded.do("release_cache", cache)
    crowded.do("close_file", file)
    published = crowded.local("published", call("journal_name", number, t(".journal")), "Growth journal.",
                              TEXT)
    crowded.assign(file, {"call": "open_recovered", "args": opened["args"] + [published]})
    crowded.assign(cache, call("cache_create", file, i(16), identity, scratch))
    crowded.assign(write_set, call("write_set_create", cache, arg("capacity")))
    crowded.assign(session, call("context_new", write_set, call("page_count", cache)))
    crowded.assign(number, add(number, i(1)))
    opened_change = b.local("change", call("allocate", i(40)), "Handles of the change.")
    for index, value in enumerate((identity, number, write_set, session, record)):
        b.do("store_word", opened_change, i(8 * index), value)
    b.give(opened_change)

    b = p.function("edit_command", "Run edit DIRECTORY COMMAND ...: change the database.",
                   result_intention="Exit status.")
    arguments = b.local("arguments", call("count"), "Number of arguments.")
    code = b.local("code", i(0), "Number of the command, or 0 when unknown.")
    enough, _ = b.when(less(i(3), arguments))
    command = enough.local("command", _argument_bytes(1), "Requested change.", BYTES)
    for number_of_command, (name, total) in enumerate(COMMANDS, 1):
        match, _ = enough.when({"and": [call("equals", command, _text_bytes(name)),
                                        equal(arguments, i(total + 1))]})
        match.assign(code, i(number_of_command))
    wrong, _ = b.when(equal(code, i(0)))
    wrong.do("error", t(USAGE))
    wrong.give(i(2))
    directory = b.local("directory", _argument_bytes(0), "Database directory.", BYTES)
    text = b.local("text", _text_bytes(""), "Text given to the command, if any.", BYTES)
    textual, _ = b.when(less(code, i(TEXT_COMMANDS + 1)))
    textual.assign(text, _argument_bytes(3))
    # One staged page per KiB of text is ample, plus room for the tree path and bitmaps.
    capacity = b.local("capacity", add(i(64), {"divide": [add(call("length", text), i(1023)), i(1024)]}),
                       "Write set capacity in pages.")
    large, _ = b.when(less(i(4096), capacity))
    large.do("error", t("The new text is too long\n"))
    large.give(i(1))
    change = b.local("change", call("open_change", directory, capacity), "Handles of the change.")
    unsupported, _ = b.when({"not": change})
    unsupported.give(i(1))
    identity = b.local("identity", call("word", change, i(0)), "Database identity.")
    number = b.local("transaction", call("word", change, i(8)), "Number of this transaction.")
    write_set = b.local("write_set", call("word", change, i(16)), "Write set.")
    session = b.local("session", call("word", change, i(24)), "Record session.")
    record = b.local("record", call("word", change, i(32)), "Record buffer.")
    message = b.local("message", _text_bytes(""), "Message of the change.", BYTES)
    for number_of_command, (name, _) in enumerate(COMMANDS, 1):
        chosen, _ = b.when(equal(code, i(number_of_command)))
        function = {"value": "set_value", "intention": "set_intention"}.get(name, name.replace("-", "_"))
        chosen.assign(message, call(function, session, record))
    refused, _ = b.when(call("equals", message, _text_bytes("")))
    refused.give(i(1))
    b.do("flush", session)
    # A change of nodes or edges is committed only when the graph stays sound.
    structural, _ = b.when(less(i(2), code))
    broken, _ = structural.when(call("check_graph", session))
    broken.give(i(1))
    b.do("commit", directory, identity, number, write_set)
    b.do("output", call("text_of", message))
    b.give(i(0))
