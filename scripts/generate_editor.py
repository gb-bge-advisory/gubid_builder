"""Generate the database editor written in GUBID (self-hosting stage 3).

The program changes a GUBID database directory without Python or SQLite: it takes
the directory lock, recovers an interrupted change, grows the file when needed,
stages the new record, saves the journal name in the state file and commits
through library 18. It sets the intention of a node or the value of an integer
or text constant. It is authored with graph-apply operations and written to
gubid/data/tools/editor.json.

    editor DIRECTORY intention NODE TEXT
    editor DIRECTORY value NODE VALUE
"""

from gubid.spec import NodeKind
from gubid.store import DATABASE, STATE, VERSION, _BITMAP, _FIRST_MANAGED, _RESERVE, _SEGMENT
from scripts.generate_inspector import (BYTES, INT, ROOT, TEXT, add, arg, call, equal, i, less, mul,
                                        shared_functions, sub, t, write)

BITMAP, FIRST_MANAGED, RESERVE, SEGMENT = _BITMAP, _FIRST_MANAGED, _RESERVE, _SEGMENT
OUTPUT = ROOT / "gubid" / "data" / "tools" / "editor.json"
LIBRARIES = (10, 11, 18, 25, 81, 82)
STANDARD = {  # name: library, operation, parameters
    "count": (84, 1, 0), "argument": (84, 2, 1), "output": (84, 3, 1), "error": (84, 4, 1),
    "format": (84, 6, 1), "parse": (84, 7, 1), "read_file": (4, 1, 1), "replace_file": (4, 3, 2),
    "length": (3, 3, 1), "get": (3, 4, 2), "slice": (3, 5, 3), "concat": (3, 6, 2), "equals": (3, 8, 2),
    "bytes_of": (3, 10, 1), "text_of": (3, 11, 1),
    "open_file": (6, 1, 2), "close_file": (6, 2, 1), "lock_file": (6, 8, 2), "allocate": (6, 10, 1),
    "resize": (6, 16, 2), "copy_bytes": (6, 20, 3), "fill": (6, 14, 4), "copy": (6, 15, 5),
    "word": (6, 28, 2),
}
IMPORTED = {  # name: library, operation
    "make_header": (9, 10), "open_recovered": (10, 13), "cache_create": (11, 1),
    "release_cache": (11, 2), "page_count": (11, 6),
    "write_set_create": (18, 1), "release_write_set": (18, 2), "staged_pages": (18, 3),
    "read_page": (18, 4), "write_page": (18, 5), "commit_pages": (18, 7), "commit_growth": (18, 10),
    "bitmap_new": (25, 1), "bitmap_free": (25, 2), "bitmap_release": (25, 4), "bitmap_grow": (25, 9),
    "next_leaf": (81, 7), "put_record": (82, 2), "read_record": (82, 4), "flush": (82, 5),
    "store_word": (9, 15),
}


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


def _functions(p):
    """Author the functions of the editor; `main` is the entry."""
    shared_functions(p)
    b = p.function("path_in", "Return the path of a file of the database directory.",
                   (("directory", BYTES, "Database directory."), ("name", TEXT, "File name.")),
                   result=TEXT, result_intention="The path.")
    b.give(call("text_of", _join(arg("directory"), "/", call("bytes_of", arg("name")))))

    b = p.function("set_intention", "Stage a node record that carries a new intention.",
                   (("context", INT, "Context buffer of the record session."),
                    ("record", INT, "Buffer receiving records."), ("node", INT, "Node ID."),
                    ("intention", BYTES, "New intention as UTF-8.")))
    b.do("load", arg("context"), arg("record"), i(2), arg("node"))
    length = b.local("text_length", call("length", arg("intention")), "Bytes of the new intention.")
    new_size = b.local("new_size", add(length, i(32)), "Length of the new record.")
    b.do("resize", arg("record"), new_size)
    b.do("store_word", arg("record"), i(24), length)
    b.do("copy_bytes", arg("record"), i(32), arg("intention"))
    b.do("put_record", arg("context"), i(2), arg("node"), arg("record"), new_size, i(0))
    b.give(i(0))

    constant = (("context", INT, "Context buffer of the record session."),
                ("record", INT, "Buffer receiving records."), ("node", INT, "Constant node."))
    b = p.function("set_integer", "Stage the record of an integer constant.",
                   constant + (("number", INT, "New value."),))
    sign = b.local("sign", i(0), "1 for a negative value.")
    magnitude = b.local("magnitude", arg("number"), "Stored magnitude.")
    negative, _ = b.when(less(arg("number"), i(0)))
    negative.assign(sign, i(1))
    negative.assign(magnitude, sub(i(-1), arg("number")))
    b.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDI01"))
    b.do("store_word", arg("record"), i(8), sign)
    b.do("store_word", arg("record"), i(16), magnitude)
    b.do("put_record", arg("context"), i(4), arg("node"), arg("record"), i(24), i(0))
    b.give(i(0))

    b = p.function("set_text", "Stage the record of a text constant.",
                   constant + (("value", BYTES, "New text as UTF-8."),))
    length = b.local("text_length", call("length", arg("value")), "Bytes of the new text.")
    size = b.local("size", add(length, i(16)), "Length of the record.")
    b.do("resize", arg("record"), size)
    b.do("copy_bytes", arg("record"), i(0), _text_bytes("GUBIDT01"))
    b.do("store_word", arg("record"), i(8), length)
    b.do("copy_bytes", arg("record"), i(16), arg("value"))
    b.do("put_record", arg("context"), i(5), arg("node"), arg("record"), size, i(0))
    b.give(i(0))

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

    b = p.function("main", "Change a GUBID database directory as the command line says.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(4))})
    usage = t("usage: editor DIRECTORY intention NODE TEXT\n       editor DIRECTORY value NODE VALUE\n")
    wrong.do("error", usage)
    wrong.give(i(2))
    command = b.local("command", call("bytes_of", call("argument", i(1))), "Requested change.", BYTES)
    valued = b.local("valued", call("equals", command, _text_bytes("value")), "Whether a constant changes.")
    other, _ = b.when({"not": {"or": [valued, call("equals", command, _text_bytes("intention"))]}})
    other.do("error", usage)
    other.give(i(2))
    node = b.local("node", call("parse", call("argument", i(2))), "Node to change.")
    directory = b.local("directory", call("bytes_of", call("argument", i(0))), "Database directory.", BYTES)
    # The directory lock serializes writers, including the Python tools.
    guard = b.local("guard", call("open_file", call("path_in", directory, t("lock")), i(1)), "Lock file.")
    b.do("lock_file", guard, i(2))
    state = b.local("state", call("read_file", call("path_in", directory, t(STATE))),
                    "Contents of the state file.", BYTES)
    version, _ = b.when({"not": equal(call("number_after", state, _text_bytes('"version": ')), i(VERSION))})
    version.do("error", t("Unsupported GUBID database directory\n"))
    version.give(i(1))
    identity = b.local("identity", call("number_after", state, _text_bytes('"identity": ')),
                       "Database identity.")
    last = b.local("journal", call("string_after", state, _text_bytes('"journal": "')),
                   "Journal of the last transaction.", TEXT)
    scratch = b.local("scratch", call("allocate", i(4096)), "Buffer for recovery and the header page.")
    database = b.local("database", call("path_in", directory, t(DATABASE)), "Database file path.", TEXT)
    opened = call("open_recovered", database, scratch, identity, call("text_of", directory), t(DATABASE))
    file = b.local("file", {"call": "open_recovered", "args": opened["args"] + [last]},
                   "Recovered and locked database file.")
    cache = b.local("cache", call("cache_create", file, i(1024), identity, scratch), "Page cache.")
    intention = b.local("intention", call("bytes_of", call("argument", i(3))), "New intention or value.",
                        BYTES)
    # One staged page per KiB of text is ample, plus room for the tree path and bitmaps.
    capacity = b.local("capacity", add(i(64), {"divide": [add(call("length", intention), i(1023)), i(1024)]}),
                       "Write set capacity in pages.")
    large, _ = b.when(less(i(4096), capacity))
    large.do("error", t("The new text is too long\n"))
    large.give(i(1))
    write_set = b.local("write_set", call("write_set_create", cache, capacity), "Write set.")
    session = b.local("session", call("context_new", write_set, call("page_count", cache)),
                      "Record session.")
    record = b.local("record", call("allocate", i(4096)), "Record buffer.")
    absent, _ = b.when(less(call("load", session, record, i(2), node), i(0)))
    absent.do("error", t("No such node\n"))
    absent.give(i(1))
    # A value is checked before anything is written.
    kind = b.local("kind", call("word", record, i(16)), "Kind of the node.")
    integral = b.local("integral", equal(kind, i(int(NodeKind.INTEGER_CONSTANT))), "Whether it is an integer.")
    number_value = b.local("number_value", i(0), "New integer value.")
    checked, _ = b.when(valued)
    typed, textual = checked.when(integral)
    typed.assign(number_value, call("parse", call("argument", i(3))))
    unsupported, _ = textual.when({"not": equal(kind, i(int(NodeKind.TEXT_CONSTANT)))})
    unsupported.do("error", t("The node is not an integer or text constant\n"))
    unsupported.give(i(1))
    number = b.local("transaction", call("number_after", state, _text_bytes('"transaction": ')),
                     "Number of the next transaction.")
    # Page operations need a buffer of exactly one page; the record buffer grows.
    bitmap = b.local("bitmap", call("allocate", i(4096)), "Bitmap page buffer.")
    free = b.local("free", call("free_pages", write_set, bitmap, call("page_count", cache)), "Free pages.")
    wanted = b.local("wanted", sub(capacity, i(32)), "Free pages the change may use.")
    crowded, _ = b.when(less(free, wanted))
    crowded.do("grow", directory, identity, number, write_set, call("page_count", cache),
               add(sub(wanted, free), i(64)), bitmap)
    # The page count changed, so the change goes through a freshly opened database.
    crowded.do("release_write_set", write_set)
    crowded.do("release_cache", cache)
    crowded.do("close_file", file)
    published = crowded.local("published", call("journal_name", number, t(".journal")), "Growth journal.",
                              TEXT)
    crowded.assign(file, {"call": "open_recovered", "args": opened["args"] + [published]})
    crowded.assign(cache, call("cache_create", file, i(1024), identity, scratch))
    crowded.assign(write_set, call("write_set_create", cache, capacity))
    crowded.assign(session, call("context_new", write_set, call("page_count", cache)))
    crowded.assign(number, add(number, i(1)))
    constant_change, intention_change = b.when(valued)
    integer_change, text_change = constant_change.when(integral)
    integer_change.do("set_integer", session, record, node, number_value)
    text_change.do("set_text", session, record, node, intention)
    intention_change.do("set_intention", session, record, node, intention)
    b.do("flush", session)
    b.do("commit", directory, identity, number, write_set)
    b.do("output", call("text_of", _join("Updated node ", _decimal(node), "\n")))
    b.give(i(0))


def authoring():
    """Return the arguments that make the shared tool builder author the editor."""
    return {"libraries": LIBRARIES, "functions": _functions, "standard": STANDARD, "imported": IMPORTED}


if __name__ == "__main__":
    write(OUTPUT, **authoring())
