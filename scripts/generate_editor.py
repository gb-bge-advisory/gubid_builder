"""Generate the database editor written in GUBID (self-hosting stage 3).

The program changes a GUBID database directory without Python or SQLite: it takes
the directory lock, recovers an interrupted change, stages the new record, saves
the journal name in the state file and commits through library 18. Its first
operation sets the intention of a node. It is authored with graph-apply
operations and written to gubid/data/tools/editor.json.

    editor DIRECTORY intention NODE TEXT
"""

from gubid.store import DATABASE, STATE, VERSION
from scripts.generate_inspector import (BYTES, INT, ROOT, TEXT, add, arg, call, equal, i, less, mul,
                                        shared_functions, t, write)

OUTPUT = ROOT / "gubid" / "data" / "tools" / "editor.json"
LIBRARIES = (10, 11, 18, 81, 82)
STANDARD = {  # name: library, operation, parameters
    "count": (84, 1, 0), "argument": (84, 2, 1), "output": (84, 3, 1), "error": (84, 4, 1),
    "format": (84, 6, 1), "parse": (84, 7, 1), "read_file": (4, 1, 1), "replace_file": (4, 3, 2),
    "length": (3, 3, 1), "get": (3, 4, 2), "slice": (3, 5, 3), "concat": (3, 6, 2), "equals": (3, 8, 2),
    "bytes_of": (3, 10, 1), "text_of": (3, 11, 1),
    "open_file": (6, 1, 2), "close_file": (6, 2, 1), "lock_file": (6, 8, 2), "allocate": (6, 10, 1),
    "resize": (6, 16, 2), "copy_bytes": (6, 20, 3),
}
IMPORTED = {  # name: library, operation
    "open_recovered": (10, 13), "cache_create": (11, 1), "page_count": (11, 6),
    "write_set_create": (18, 1), "staged_pages": (18, 3), "commit_pages": (18, 7),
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
                    ("intention", BYTES, "New intention as UTF-8.")),
                   result_intention="1 when the node exists and was staged, else 0.")
    size = b.local("old_size", call("load", arg("context"), arg("record"), i(2), arg("node")),
                   "Length of the node record.")
    missing, _ = b.when(less(size, i(0)))
    missing.give(i(0))
    length = b.local("text_length", call("length", arg("intention")), "Bytes of the new intention.")
    new_size = b.local("new_size", add(length, i(32)), "Length of the new record.")
    b.do("resize", arg("record"), new_size)
    b.do("store_word", arg("record"), i(24), length)
    b.do("copy_bytes", arg("record"), i(32), arg("intention"))
    b.do("put_record", arg("context"), i(2), arg("node"), arg("record"), new_size, i(0))
    b.give(i(1))

    b = p.function("commit", "Commit the staged pages through a journal named in the state file.",
                   (("directory", BYTES, "Database directory."), ("state", BYTES, "State file contents."),
                    ("write_set", INT, "Write set holding the staged pages.")))
    identity = b.local("identity", call("number_after", arg("state"), _text_bytes('"identity": ')),
                       "Database identity.")
    number = b.local("transaction", call("number_after", arg("state"), _text_bytes('"transaction": ')),
                     "Number of this transaction.")
    name = b.local("journal_base", _join("tx-", _decimal(number)), "Journal name without suffix.", BYTES)
    journal_name = b.local("journal_name", call("text_of", _join(name, ".journal")), "Published journal.",
                           TEXT)
    temporary = b.local("temporary_name", call("text_of", _join(name, ".tmp")), "Unpublished journal.",
                        TEXT)
    # The journal name is recorded before the file exists, so an interrupted commit is recovered.
    saved = _join('{"format": "gubid-store", "version": ', _decimal(i(VERSION)), ', "identity": ',
                  _decimal(identity), ', "journal": "', call("bytes_of", journal_name),
                  '", "transaction": ', _decimal(add(number, i(1))), "}")
    b.do("replace_file", call("path_in", arg("directory"), t(STATE)), saved)
    journal = b.local("journal", call("open_file", call("path_in", arg("directory"), temporary), i(2)),
                      "New journal file.")
    b.do("lock_file", journal, i(2))
    staged = b.local("staged", call("staged_pages", arg("write_set")), "Pages to commit.")
    page = b.local("journal_page", call("allocate", i(4096)), "Journal header buffer.")
    indexes = b.local("indexes", call("allocate", mul(staged, i(8))), "Staged page numbers.")
    images = b.local("images", call("allocate", mul(staged, i(4096))), "Staged page images.")
    b.do("commit_pages", arg("write_set"), journal, number, page, indexes, images,
         call("text_of", arg("directory")), t(DATABASE), temporary, journal_name)
    b.do("close_file", journal)
    b.give(i(0))

    b = p.function("main", "Change a GUBID database directory as the command line says.",
                   result_intention="Exit status.")
    wrong, _ = b.when({"not": equal(call("count"), i(4))})
    usage = t("usage: editor DIRECTORY intention NODE TEXT\n")
    wrong.do("error", usage)
    wrong.give(i(2))
    other, _ = b.when({"not": call("equals", call("bytes_of", call("argument", i(1))),
                                   _text_bytes("intention"))})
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
    file = b.local("file", call("open_recovered", call("path_in", directory, t(DATABASE)), scratch,
                                identity, call("text_of", directory), t(DATABASE), last),
                   "Recovered and locked database file.")
    cache = b.local("cache", call("cache_create", file, i(1024), identity, scratch), "Page cache.")
    intention = b.local("intention", call("bytes_of", call("argument", i(3))), "New intention.", BYTES)
    # One staged page per KiB of text is ample, plus room for the tree path and bitmaps.
    capacity = b.local("capacity", i(64), "Write set capacity in pages.")
    remaining = b.local("remaining", call("length", intention), "Text bytes not yet covered.")
    grow = b.loop(less(i(0), remaining))
    grow.assign(capacity, add(capacity, i(1)))
    grow.assign(remaining, add(remaining, i(-1024)))
    large, _ = b.when(less(i(4096), capacity))
    large.do("error", t("The intention is too long\n"))
    large.give(i(1))
    write_set = b.local("write_set", call("write_set_create", cache, capacity), "Write set.")
    session = b.local("session", call("context_new", write_set, call("page_count", cache)),
                      "Record session.")
    record = b.local("record", call("allocate", i(4096)), "Record buffer.")
    found = b.local("found", call("set_intention", session, record, node, intention), "Whether it exists.")
    missing, present = b.when(equal(found, i(0)))
    missing.do("error", t("No such node\n"))
    missing.give(i(1))
    present.do("flush", session)
    present.do("commit", directory, state, write_set)
    b.do("output", call("text_of", _join("Updated intention for node ", _decimal(node), "\n")))
    b.give(i(0))


def authoring():
    """Return the arguments that make the shared tool builder author the editor."""
    return {"libraries": LIBRARIES, "functions": _functions, "standard": STANDARD, "imported": IMPORTED}


if __name__ == "__main__":
    write(OUTPUT, **authoring())
