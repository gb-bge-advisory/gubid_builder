#!/usr/bin/env python3
"""Author the compiler written in GUBID.

The compiler reads the stored trees of a database directory and writes C that is
byte for byte what gubid/compiler.py writes. What it cannot compile yet is
refused with the node ID, before the output file is created. It is authored with
graph-apply operations and written to gubid/data/tools/compiler.json.
"""

from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gubid.compiler import (ARITHMETIC, ARITHMETIC_HELPERS, BITWISE, BOOLEAN, COMPARISONS, BIT_SHIFTS,
                            CHECKED_BUFFER_OPERATIONS, CHECKED_FILE_OPERATIONS, HANDLE_TYPES)
from gubid.spec import BUILTINS, REGISTRY, RESERVED_NODE_ID_MAX, NodeKind as K
from gubid.stdlib import catalog
from scripts.generate_inspector import (
    BYTES, IMPORTED, INT, STANDARD, TEXT, add, arg, call, equal, i, less, mul, open_session,
    shared_functions, sub, t, write)

OUTPUT = Path(__file__).resolve().parents[1] / "gubid" / "data" / "tools" / "compiler.json"
LIBRARIES = (7, 11, 18, 81, 82)

COMPILER_STANDARD = {
    **STANDARD,
    "close": (6, 2, 1), "copy_range": (6, 15, 5), "write_range": (6, 19, 5), "copy_bytes": (6, 20, 3),
}
COMPILER_IMPORTED = {
    **IMPORTED,
    "vector": (7, 1), "size": (7, 2), "item": (7, 3), "push": (7, 5), "truncate": (7, 7), "release": (7, 10),
    "insert": (7, 12), "holds": (7, 19), "lower_bound": (7, 21),
}

# Helper functions of the C program, in the order the Python compiler writes them.
HELPERS = ("add", *sorted(ARITHMETIC))
HELPER_SOURCES = {
    "add": "\nstatic int gubid_add(int64_t a, int64_t b, int64_t *result) {\n"
           "    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;\n"
           "    *result = a + b;\n    return 0;\n}\n",
    **{name: text.replace("DIVISION_BY_ZERO_ID", str(BUILTINS["division_by_zero_exception"]))
       for name, text in ARITHMETIC_HELPERS.items()},
}
SHIFT_EXPRESSIONS = {
    "bit_shift_left": "{bits} << {shift}",
    "bit_shift_right": "{bits} >> {shift}",
    "bit_shift_right_arithmetic": "({bits} >> {shift}) | (({bits} & (UINT64_C(1) << 63)) ? "
                                  "(UINT64_MAX << (64 - {shift})) : UINT64_C(0))",
    "bit_rotate_left": "({bits} << {shift}) | ({bits} >> (64 - {shift}))",
    "bit_rotate_right": "({bits} >> {shift}) | ({bits} << (64 - {shift}))",
}

# Slots of the state buffer shared by all functions of the compiler.
(SESSION, RECORD, SOURCES, TARGETS, KINDS, POSITIONS, FUNCTIONS, BODIES, TEMPORARIES, NESTING,
 LOCALS, DECLARED, BREAK_GHOST, CONTINUE_GHOST, LOOP_NUMBER, LOOP_DEPTH, LABEL_KIND, LABEL_NUMBER,
 FRAMES, FRAME_DEPTH, FRAME_KIND, FRAME_NUMBER, IN_CLEANUP, TYPE, EXTERNS, EXTERN_LINES, USES_CATCH,
 PARENTS, PARENT_VALUES, AGGREGATES, KNOWN_AGGREGATES, KNOWN_SIZES, USES) = range(33)
SLOTS = USES + len(HELPERS)
# Values that belong to the function being compiled.
OWN_SLOTS = (LOCALS, DECLARED, BREAK_GHOST, CONTINUE_GHOST, LOOP_NUMBER, LOOP_DEPTH, LABEL_KIND,
             LABEL_NUMBER, FRAMES, FRAME_DEPTH, FRAME_KIND, FRAME_NUMBER, IN_CLEANUP)
# The innermost cleanup frame: its actions, the number of frames, its kind and its number.
FRAME_SLOTS = (FRAMES, FRAME_DEPTH, FRAME_KIND, FRAME_NUMBER)

# Labels that receive an error, by label kind; each is followed by a number.
LABELS = ("function_error_", "catch_", "finally_", "after_finally_", "scope_body_error_",
          "scope_cleanup_error_", "statement_catch_", "statement_catch_error_", "statement_finally_error_")
(FUNCTION_ERROR, CATCH, FINALLY, AFTER_FINALLY, BODY_ERROR, CLEANUP_ERROR, STATEMENT_CATCH,
 STATEMENT_CATCH_ERROR, STATEMENT_FINALLY_ERROR) = range(len(LABELS))
# Names of the two kinds of cleanup frames.
FRAME_NAMES = ("scope_", "statement_")
EXCEPTION_PARENTS = sorted((BUILTINS[child], BUILTINS[parent] if parent else 0)
                           for child, parent in REGISTRY["exception_parents"].items())

CONTAINMENT, REFERENCE = 1, 2
INT64_TYPE = BUILTINS["int64_type"]
TEXT_TYPE, BYTES_TYPE = BUILTINS["text_type"], BUILTINS["bytes_type"]
# Value types: C name and the digit used in a signature code.
VALUE_TYPES = {INT64_TYPE: ("int64_t", 1), TEXT_TYPE: ("gubid_text", 2), BYTES_TYPE: ("gubid_bytes", 3)}
NESTING_LIMIT = 100
FIELD_LIMIT = 100_000
HANDLES = tuple(sorted(HANDLE_TYPES))

# Checked calls: the digit of each type, and the C ABI type of each digit (handles are int64).
CHECKED_DIGITS = {"int64": 1, "text": 2, "bytes": 3, "numeric_buffer_handle": 4, "byte_buffer_handle": 5,
                  "positioned_file_handle": 6, "optional_positioned_file_handle": 7}
CHECKED_ABI = {digit: name if digit < 4 else "int64" for name, digit in CHECKED_DIGITS.items()}
CHECKED_TYPES = {digit: BUILTINS[f"{name}_type"] for name, digit in CHECKED_DIGITS.items()}


def checked_rules():
    """Return the type code of every checked standard function, by library and external ID.

    The digits, in base 8, are the result type followed by the parameter types.
    """
    rules = {}
    for (library, external), (handle, positions, returns_handle, count) in CHECKED_BUFFER_OPERATIONS.items():
        names = ["bytes" if (library, external, index) == (6, 20, 2) else "int64" for index in range(count)]
        name = handle.removesuffix("_type")
        rules[(library, external)] = (
            [name if index in positions else parameter for index, parameter in enumerate(names)],
            name if returns_handle else "int64")
    for external, (parameters, result) in CHECKED_FILE_OPERATIONS.items():
        rules[(6, external)] = (list(parameters), result)
    declared = {(entry["library_id"], function["external_id"]): function
                for entry in catalog()["libraries"] for function in entry["functions"]}
    codes = {}
    for key, (parameters, result) in rules.items():
        digits = [CHECKED_DIGITS[name] for name in (result, *parameters)]
        abi = [CHECKED_ABI[digit] for digit in digits]
        if key not in declared or [declared[key]["result"], *declared[key]["parameters"]] != abi:
            continue
        codes[key] = sum(digit * 8 ** position for position, digit in enumerate(digits))
    return codes

PROCESS_LIBRARY = 84
# Standard libraries with resources to release, in the order of the Python compiler.
CLEANUPS = {2: "io", 3: "bytes", 4: "binary_file", 5: "numeric_buffer", 6: "positioned_file",
            PROCESS_LIBRARY: "process"}
UNTYPED_LIBRARY = 1


def catalog_signatures():
    """Return the signature code of every typed standard function, by library and external ID."""
    codes = {name: code for name, code in (("int64", 1), ("text", 2), ("bytes", 3))}
    signatures = {}
    for entry in catalog()["libraries"]:
        if entry.get("abi"):
            for function in entry["functions"]:
                code = codes[function["result"]]
                for position, parameter in enumerate(function["parameters"]):
                    code += codes[parameter] * 4 ** (position + 1)
                signatures[(entry["library_id"], function["external_id"])] = code
    return signatures

STATE = ("s", INT, "State buffer of the compiler.")
NODE = ("node", INT, "Node ID.")
PARAMETERS = ("parameters", INT, "Argument definition list of the current function.")
OUT = ("out", INT, "Text buffer receiving the lines of the current function.")
FUNCTION = ("function", INT, "Node ID of the current function.")
DEPTH = ("depth", INT, "Nesting depth of the expression or block.")
GHOST = ("ghost", INT, "Return function of the current function.")
RETURNED = ("returned", INT, "Argument definition of the return function.")
GIVEN = ("given", INT, "Argument list of the call.")
TARGET = ("target", INT, "Called built-in operation.")
FIRST = ("first", INT, "Definition of the first argument.")
SECOND = ("second", INT, "Definition of the second argument, or 0 when there is one argument.")
PLACE = (PARAMETERS, OUT, FUNCTION, DEPTH)


def slot(index):
    return call("word", arg("s"), i(8 * index))


def set_slot(b, index, value):
    b.do("store_word", arg("s"), i(8 * index), value)


def puts(b, buffer, text):
    b.do("put", buffer, call("bytes_of", t(text)))


def number(b, buffer, value):
    b.do("put", buffer, call("bytes_of", call("format", value)))


def template(b, buffer, text, **values):
    """Write text in which each {name} is written by the function given for that name."""
    for position, part in enumerate(re.split(r"\{([a-z]+)\}", text)):
        if position % 2:
            values[part](b, buffer)
        elif part:
            puts(b, buffer, part)


def place():
    """Pass the parameters of the current expression on."""
    return arg("parameters"), arg("out"), arg("function"), arg("depth")


def refuse(b, node, reason):
    b.do("refuse", node, t(reason))


def require(b, condition, node, reason):
    """Refuse the node unless the condition holds."""
    _, otherwise = b.when(condition)
    refuse(otherwise, node, reason)


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def not_(value):
    return {"not": value}


def text_functions(p):
    b = p.function("refuse", "Report a node that cannot be compiled and stop.",
                   (NODE, ("reason", TEXT, "Why the node is refused.")))
    b.do("error", t("gubid-compile: node "))
    b.do("error", call("format", arg("node")))
    b.do("error", t(": "))
    b.do("error", arg("reason"))
    b.do("error", t("\n"))
    p.op("throw", **{"as": "refused"}, exception=10, result_type=INT)
    b.give("refused")

    buffer = ("buffer", INT, "Text buffer: the used length, then the bytes.")
    b = p.function("reserve", "Make room for more bytes in a text buffer and return its used length.",
                   (buffer, ("count", INT, "Bytes to add.")), result_intention="Used length before the call.")
    used = b.local("used", call("word", arg("buffer"), i(0)), "Bytes used.")
    needed = b.local("needed", add(add(used, arg("count")), i(8)), "Capacity required.")
    short, _ = b.when(less(call("length_of_buffer", arg("buffer")), needed))
    short.do("resize", arg("buffer"), add(needed, needed))
    b.do("store_word", arg("buffer"), i(0), add(used, arg("count")))
    b.give(used)

    b = p.function("put", "Append bytes to a text buffer.",
                   (buffer, ("data", BYTES, "Bytes appended.")))
    used = b.local("put_at", call("reserve", arg("buffer"), call("length", arg("data"))), "Write position.")
    b.do("copy_bytes", arg("buffer"), add(used, i(8)), arg("data"))
    b.give(i(0))

    b = p.function("repeat", "Append the text of one buffer to another and keep it.",
                   (buffer, ("source", INT, "Text buffer appended.")))
    count = b.local("repeated_count", call("word", arg("source"), i(0)), "Bytes appended.")
    used = b.local("repeated_at", call("reserve", arg("buffer"), count), "Write position.")
    b.do("copy_range", arg("source"), i(8), arg("buffer"), add(used, i(8)), count)
    b.give(i(0))

    b = p.function("append", "Append the text of one buffer to another and release it.",
                   (buffer, ("tail", INT, "Text buffer appended and released.")))
    count = b.local("tail_count", call("word", arg("tail"), i(0)), "Bytes appended.")
    used = b.local("append_at", call("reserve", arg("buffer"), count), "Write position.")
    b.do("copy_range", arg("tail"), i(8), arg("buffer"), add(used, i(8)), count)
    b.do("free", arg("tail"))
    b.give(i(0))

    b = p.function("text_buffer", "Create an empty text buffer.", result_intention="Buffer handle.")
    b.give(call("allocate", i(64)))


def tree_functions(p):
    b = p.function("load_edge", "Add one edge record to the edge vectors, ordered by source and position.",
                   (STATE, ("table", INT, "Edge table."), ("key", INT, "Record key.")))
    record = b.local("edge_record", slot(RECORD), "Record buffer.")
    b.do("load", slot(SESSION), record, arg("table"), arg("key"))
    source = b.local("source", call("word", record, i(24)), "Source node.")
    position = b.local("position", call("signed", record, i(9), i(48)), "Position among the edges.")
    sources = b.local("sources", slot(SOURCES), "Edge sources.")
    at = b.local("edge_at", call("lower_bound", sources, source), "Insertion index.")
    searching = b.local("searching", i(1), "Whether a later index may be needed.")
    loop = b.loop(searching)
    inside, outside = loop.when(less(at, call("size", sources)))
    outside.assign(searching, i(0))
    earlier, later = inside.when(both(equal(call("item", sources, at), source),
                                      less(call("item", slot(POSITIONS), at), position)))
    earlier.assign(at, add(at, i(1)))
    later.assign(searching, i(0))
    b.do("insert", sources, at, source)
    b.do("insert", slot(TARGETS), at, call("word", record, i(32)))
    b.do("insert", slot(KINDS), at, call("word", record, i(40)))
    b.do("insert", slot(POSITIONS), at, position)
    b.give(i(0))

    b = p.function("first_edge", "Return the index of the first edge of a node.", (STATE, NODE),
                   result_intention="Index into the edge vectors.")
    b.give(call("lower_bound", slot(SOURCES), arg("node")))

    b = p.function("edge_count", "Return the number of edges that leave a node.", (STATE, NODE),
                   result_intention="Number of edges.")
    b.give(sub(call("lower_bound", slot(SOURCES), add(arg("node"), i(1))),
               call("first_edge", arg("s"), arg("node"))))

    index = ("index", INT, "Index of the edge among those of the node.")
    b = p.function("child", "Return the target of an edge of a node.", (STATE, NODE, index),
                   result_intention="Target node.")
    b.give(call("item", slot(TARGETS), add(call("first_edge", arg("s"), arg("node")), arg("index"))))

    b = p.function("kind_of", "Read a node record and return its kind.", (STATE, NODE),
                   result_intention="Node kind.")
    size = b.local("node_length", call("load", slot(SESSION), slot(RECORD), i(2), arg("node")),
                   "Length of the node record.")
    require(b, less(i(0), size), arg("node"), "the node does not exist")
    b.give(call("signed", slot(RECORD), i(8), i(16)))

    b = p.function("check_node", "Refuse a node that does not have the expected kind or is inactive.",
                   (STATE, NODE, ("kind", INT, "Expected node kind.")))
    require(b, equal(call("kind_of", arg("s"), arg("node")), arg("kind")), arg("node"),
            "this node is not supported here yet")
    require(b, call("byte", slot(RECORD), i(9)), arg("node"), "inactive nodes are not supported")
    b.give(i(0))

    b = p.function("check_edge", "Refuse an edge of the wrong kind or tied with the previous one.",
                   (STATE, NODE, index, ("kind", INT, "Expected edge kind.")))
    at = b.local("checked_at", add(call("first_edge", arg("s"), arg("node")), arg("index")), "Edge index.")
    require(b, equal(call("item", slot(KINDS), at), arg("kind")), arg("node"), "unsupported edge shape")
    later, _ = b.when(less(i(0), arg("index")))
    require(later, not_(equal(call("item", slot(POSITIONS), at),
                              call("item", slot(POSITIONS), sub(at, i(1))))),
            arg("node"), "tied edge positions")
    b.give(i(0))

    b = p.function("shape", "Check a node with up to three edges of given kinds; kind 0 means no edge.",
                   (STATE, NODE, ("kind", INT, "Expected node kind."),
                    ("first", INT, "Kind of the first edge."), ("second", INT, "Kind of the second edge."),
                    ("third", INT, "Kind of the third edge.")))
    b.do("check_node", arg("s"), arg("node"), arg("kind"))
    count = b.local("expected_edges", i(0), "Edges expected.")
    for position, name in enumerate(("first", "second", "third")):
        present, _ = b.when(arg(name))
        present.assign(count, i(position + 1))
    require(b, equal(call("edge_count", arg("s"), arg("node")), count), arg("node"), "unsupported edge shape")
    for position, name in enumerate(("first", "second", "third")):
        present, _ = b.when(arg(name))
        present.do("check_edge", arg("s"), arg("node"), i(position), arg(name))
    b.give(i(0))

    b = p.function("list_shape", "Check a list node whose edges are all containment.",
                   (STATE, NODE, ("kind", INT, "Expected node kind.")), result_intention="Number of edges.")
    b.do("check_node", arg("s"), arg("node"), arg("kind"))
    count = b.local("list_count", call("edge_count", arg("s"), arg("node")), "Number of edges.")
    at = b.local("list_at", i(0), "Edge being checked.")
    loop = b.loop(less(at, count))
    loop.do("check_edge", arg("s"), arg("node"), at, i(CONTAINMENT))
    loop.assign(at, add(at, i(1)))
    b.give(count)


def declaration_functions(p):
    TYPED = ("type", INT, "Type node.")
    b = p.function("type_of", "Return the type a definition or variable refers to.", (STATE, NODE),
                   result_intention="Type node.")
    b.give(call("child", arg("s"), arg("node"), i(0)))

    b = p.function("type_code", "Return the signature digit of a value type, or 0 for another type.", (TYPED,),
                   result_intention="Digit.")
    code = b.local("code", i(0), "Digit.")
    for type_id, (_, digit) in VALUE_TYPES.items():
        chosen, _ = b.when(equal(arg("type"), i(type_id)))
        chosen.assign(code, i(digit))
    b.give(code)

    b = p.function("is_handle", "Return whether a type is a resource handle.", (TYPED,))
    found = b.local("handle", i(0), "Whether it is a handle.")
    for type_id in HANDLES:
        chosen, _ = b.when(equal(arg("type"), i(type_id)))
        chosen.assign(found, i(1))
    b.give(found)

    b = p.function("is_aggregate", "Return whether a checked type is an aggregate.", (TYPED,))
    b.give(less(i(RESERVED_NODE_ID_MAX), arg("type")))

    b = p.function("type_name", "Write the C name of a checked type.", (OUT, TYPED))
    for type_id, (name, _) in VALUE_TYPES.items():
        chosen, _ = b.when(equal(arg("type"), i(type_id)))
        puts(chosen, arg("out"), name)
    handle, _ = b.when(call("is_handle", arg("type")))
    puts(handle, arg("out"), "int64_t")
    aggregate, _ = b.when(call("is_aggregate", arg("type")))
    puts(aggregate, arg("out"), "gubid_aggregate_")
    number(aggregate, arg("out"), arg("type"))
    b.give(i(0))

    b = p.function("check_type", "Check a type and record the aggregate types it needs, fields first.",
                   (STATE, TYPED, DEPTH), result_intention="Number of fields it holds, nested ones included.")
    plain, _ = b.when(either(call("type_code", arg("type")), call("is_handle", arg("type"))))
    plain.do("shape", arg("s"), arg("type"), i(int(K.BUILTIN_TYPE)), i(0), i(0), i(0))
    plain.give(i(0))
    require(b, equal(call("kind_of", arg("s"), arg("type")), i(int(K.AGGREGATE_TYPE))), arg("type"),
            "this type is not supported")
    known = b.local("known_types", slot(KNOWN_AGGREGATES), "Aggregate types checked, sorted.")
    at = b.local("known_at", call("lower_bound", known, arg("type")), "Index of the type.")
    present, _ = b.when(less(at, call("size", known)))
    found, _ = present.when(equal(call("item", known, at), arg("type")))
    size = found.local("known_size", call("item", slot(KNOWN_SIZES), at), "Depth and field count.")
    require(found, less(add(arg("depth"), {"divide": [size, i(1000000)]}), i(101)), arg("type"),
            "aggregate type nesting exceeds the limit of 100")
    found.give({"remainder": [size, i(1000000)]})
    # A recursive definition also ends here.
    require(b, less(arg("depth"), i(100)), arg("type"), "aggregate type nesting exceeds the limit of 100")
    b.do("check_node", arg("s"), arg("type"), i(int(K.AGGREGATE_TYPE)))
    count = b.local("field_count", call("edge_count", arg("s"), arg("type")), "Number of fields.")
    expanded = b.local("expanded", count, "Fields, nested ones included.")
    deepest = b.local("deepest", i(0), "Depth of the deepest aggregate field.")
    at = b.local("field_at", i(0), "Field being checked.")
    loop = b.loop(less(at, count))
    loop.do("check_edge", arg("s"), arg("type"), at, i(REFERENCE))
    field = loop.local("field_type", call("child", arg("s"), arg("type"), at), "Field type.")
    inner = loop.local("inner", call("check_type", arg("s"), field, add(arg("depth"), i(1))), "Nested fields.")
    loop.assign(expanded, add(expanded, inner))
    nested, _ = loop.when(call("is_aggregate", field))
    field_size = nested.local("field_size", call("item", slot(KNOWN_SIZES), call(
        "lower_bound", slot(KNOWN_AGGREGATES), field)), "Depth and field count of the field.")
    deeper, _ = nested.when(less(deepest, {"divide": [field_size, i(1000000)]}))
    deeper.assign(deepest, {"divide": [field_size, i(1000000)]})
    loop.assign(at, add(at, i(1)))
    require(b, less(expanded, i(FIELD_LIMIT + 1)), arg("type"),
            "the aggregate type exceeds the expanded field limit")
    index = b.local("new_at", call("lower_bound", known, arg("type")), "Insertion index.")
    b.do("insert", known, index, arg("type"))
    b.do("insert", slot(KNOWN_SIZES), index, add(mul(add(deepest, i(1)), i(1000000)), expanded))
    b.do("push", slot(AGGREGATES), arg("type"))
    b.give(expanded)

    b = p.function("value_type", "Check the type of a definition or variable and return it.", (STATE, NODE),
                   result_intention="Type node.")
    found = b.local("found_type", call("type_of", arg("s"), arg("node")), "Type node.")
    b.do("check_type", arg("s"), found, i(0))
    b.give(found)

    b = p.function("value_definition", "Check an argument or return definition and return its type.",
                   (STATE, NODE, ("kind", INT, "Expected node kind.")), result_intention="Type node.")
    b.do("shape", arg("s"), arg("node"), arg("kind"), i(REFERENCE), i(0), i(0))
    b.give(call("value_type", arg("s"), arg("node")))

    b = p.function("int64_definition", "Check an argument definition of a built-in operation.",
                   (STATE, NODE, ("kind", INT, "Expected node kind.")))
    require(b, equal(call("value_definition", arg("s"), arg("node"), arg("kind")), i(INT64_TYPE)), arg("node"),
            "the built-in operation expects int64")
    b.give(i(0))

    b = p.function("parameter_list", "Return the argument definition list of a checked function.",
                   (STATE, NODE), result_intention="Argument definition list.")
    b.give(call("child", arg("s"), call("child", arg("s"), arg("node"), i(0)), i(1)))

    b = p.function("result_type", "Return the type of the result of a checked prototype.", (STATE, NODE),
                   result_intention="Type node.")
    returns = b.local("result_list", call("child", arg("s"), arg("node"), i(0)), "Return definition list.")
    b.give(call("type_of", arg("s"), call("child", arg("s"), returns, i(0))))

    b = p.function("definitions", "Check a list of definitions and return how many it holds.",
                   (STATE, NODE, ("list_kind", INT, "Kind of the list node."),
                    ("item_kind", INT, "Kind of the definitions.")),
                   result_intention="Number of definitions.")
    count = b.local("defined", call("list_shape", arg("s"), arg("node"), arg("list_kind")), "Definitions.")
    at = b.local("defined_at", i(0), "Definition being checked.")
    loop = b.loop(less(at, count))
    definition = loop.local("definition", call("child", arg("s"), arg("node"), at), "Definition node.")
    loop.do("value_definition", arg("s"), definition, arg("item_kind"))
    other = loop.local("other", i(0), "Earlier definition.")
    earlier = loop.loop(less(other, at))
    require(earlier, not_(equal(call("child", arg("s"), arg("node"), other), definition)), definition,
            "duplicate definition")
    earlier.assign(other, add(other, i(1)))
    loop.assign(at, add(at, i(1)))
    b.give(count)

    b = p.function("prototype", "Check a function prototype and return its argument definition list.",
                   (STATE, NODE, ("returns", INT, "Expected number of results.")),
                   result_intention="Argument definition list.")
    b.do("shape", arg("s"), arg("node"), i(int(K.FUNCTION_PROTOTYPE)), i(CONTAINMENT), i(CONTAINMENT), i(0))
    results = b.local("results", call("child", arg("s"), arg("node"), i(0)), "Return definition list.")
    arguments = b.local("declared", call("child", arg("s"), arg("node"), i(1)), "Argument definition list.")
    count = b.local("result_count", call(
        "definitions", arg("s"), results, i(int(K.RETURN_DEFINITIONS_LIST)), i(int(K.RETURN_DEFINITION))),
        "Number of results.")
    require(b, equal(count, arg("returns")), arg("node"), "unsupported signature")
    b.do("definitions", arg("s"), arguments, i(int(K.ARGUMENT_DEFINITIONS_LIST)),
         i(int(K.ARGUMENT_DEFINITION)))
    b.give(arguments)


def operator_functions(p):
    b = p.function("new_temporary", "Return the number of a new temporary.", (STATE,),
                   result_intention="Temporary number.")
    temporary = b.local("issued", slot(TEMPORARIES), "Number issued.")
    set_slot(b, TEMPORARIES, add(temporary, i(1)))
    b.give(temporary)

    b = p.function("named", "Write a C name made of a prefix and a number.",
                   (OUT, ("prefix", TEXT, "Start of the name."), ("count", INT, "Number.")))
    b.do("put", arg("out"), call("bytes_of", arg("prefix")))
    number(b, arg("out"), arg("count"))
    b.give(i(0))

    b = p.function("name_text", "Return a C name made of a prefix and a number.",
                   (("prefix", TEXT, "Start of the name."), ("count", INT, "Number.")),
                   result_intention="Text buffer.")
    out = b.local("made", call("text_buffer"), "C text.")
    b.do("named", out, arg("prefix"), arg("count"))
    b.give(out)

    b = p.function("label", "Write the name of a label that receives an error.",
                   (OUT, ("kind", INT, "Label kind."), ("number", INT, "Number of the label.")))
    for position, name in enumerate(LABELS):
        chosen, _ = b.when(equal(arg("kind"), i(position)))
        puts(chosen, arg("out"), name)
    number(b, arg("out"), arg("number"))
    b.give(i(0))

    b = p.function("jump_to_error", "Write a jump to where errors currently go.", (STATE, OUT))
    puts(b, arg("out"), "goto ")
    b.do("label", arg("out"), slot(LABEL_KIND), slot(LABEL_NUMBER))
    b.give(i(0))

    b = p.function("send_errors", "Set where errors go from here on.",
                   (STATE, ("kind", INT, "Label kind."), ("number", INT, "Number of the label.")))
    set_slot(b, LABEL_KIND, arg("kind"))
    set_slot(b, LABEL_NUMBER, arg("number"))
    b.give(i(0))

    b = p.function("checked_call", "Write a call that may fail and return the temporary holding its result.",
                   (STATE, ("callee", INT, "Text of the call up to the result pointer; released."), OUT,
                    ("type", INT, "Type of the result.")), result_intention="Text buffer.")
    temporary = b.local("result_number", call("new_temporary", arg("s")), "Temporary.")
    puts(b, arg("out"), "    ")
    b.do("type_name", arg("out"), arg("type"))
    puts(b, arg("out"), " v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), ";\n    if ((gubid_error = ")
    b.do("append", arg("out"), arg("callee"))
    puts(b, arg("out"), "&v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), "))) ")
    b.do("jump_to_error", arg("s"), arg("out"))
    puts(b, arg("out"), ";\n")
    b.give(call("name_text", t("v"), temporary))

    b = p.function("operator_arguments", "Check a built-in operation and the argument list of its call.",
                   (STATE, TARGET, GIVEN, FIRST, SECOND))
    b.do("shape", arg("s"), arg("target"), i(int(K.BUILTIN_FUNCTION)), i(0), i(0), i(0))
    b.do("int64_definition", arg("s"), arg("first"), i(int(K.ARGUMENT_DEFINITION)))
    expected = b.local("operands", i(1), "Number of arguments of the operation.")
    binary, _ = b.when(arg("second"))
    binary.do("int64_definition", arg("s"), arg("second"), i(int(K.ARGUMENT_DEFINITION)))
    binary.assign(expected, i(2))
    count = b.local("operand_count", call("list_shape", arg("s"), arg("given"), i(int(K.ARGUMENT_LIST))),
                    "Arguments given.")
    require(b, equal(count, expected), arg("given"), "incorrect argument count")
    b.give(i(0))

    b = p.function("operand", "Compile one argument of a call.",
                   (STATE, GIVEN, ("index", INT, "Position of the argument."),
                    ("definition", INT, "Definition the argument must refer to."), *PLACE),
                   result_intention="Text buffer with the value.")
    b.give(call("argument_value", arg("s"), call("child", arg("s"), arg("given"), arg("index")),
                arg("definition"), *place()))

    operation = (STATE, TARGET, GIVEN, FIRST, SECOND)

    def operands(b):
        b.do("operator_arguments", arg("s"), arg("target"), arg("given"), arg("first"), arg("second"))
        return b.local("left", call("operand", arg("s"), arg("given"), i(0), arg("first"), *place()),
                       "First operand.")

    def second_operand(b):
        return call("operand", arg("s"), arg("given"), i(1), arg("second"), *place())

    b = p.function("checked_operator", "Compile a checked addition or arithmetic operation.",
                   (*operation, ("name", TEXT, "Name of the C helper."),
                    ("used", INT, "State slot recording that the helper is used."), *PLACE),
                   result_intention="Text buffer.")
    left = operands(b)
    text = b.local("helper_call", call("text_buffer"), "Call of the helper.")
    puts(b, text, "gubid_")
    b.do("put", text, call("bytes_of", arg("name")))
    puts(b, text, "(")
    b.do("append", text, left)
    puts(b, text, ", ")
    binary, _ = b.when(arg("second"))
    binary.do("append", text, second_operand(binary))
    puts(binary, text, ", ")
    b.do("store_word", arg("s"), mul(arg("used"), i(8)), i(1))
    b.give(call("checked_call", arg("s"), text, arg("out"), i(INT64_TYPE)))

    b = p.function("comparison", "Compile a comparison.",
                   (*operation, ("operator", TEXT, "C operator."), *PLACE), result_intention="Text buffer.")
    left = operands(b)
    right = b.local("right", second_operand(b), "Second operand.")
    temporary = b.local("compared", call("new_temporary", arg("s")), "Temporary.")
    puts(b, arg("out"), "    int64_t v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), " = (")
    b.do("append", arg("out"), left)
    puts(b, arg("out"), " ")
    b.do("put", arg("out"), call("bytes_of", arg("operator")))
    puts(b, arg("out"), " ")
    b.do("append", arg("out"), right)
    puts(b, arg("out"), ");\n")
    b.give(call("name_text", t("v"), temporary))

    b = p.function("boolean", "Compile a boolean operation; the second operand is evaluated only if needed.",
                   (*operation, ("comparison", TEXT, "C comparison of the first operand with 0."),
                    ("negated", INT, "Whether the second operand is needed when the first is false."), *PLACE),
                   result_intention="Text buffer.")
    left = operands(b)
    temporary = b.local("truth", call("new_temporary", arg("s")), "Temporary.")
    puts(b, arg("out"), "    int64_t v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), " = (")
    b.do("append", arg("out"), left)
    puts(b, arg("out"), " ")
    b.do("put", arg("out"), call("bytes_of", arg("comparison")))
    puts(b, arg("out"), " 0);\n")
    binary, _ = b.when(arg("second"))
    puts(binary, arg("out"), "    if (")
    negated, _ = binary.when(arg("negated"))
    puts(negated, arg("out"), "!")
    binary.do("named", arg("out"), t("v"), temporary)
    puts(binary, arg("out"), ") {\n")
    right = binary.local("alternative", second_operand(binary), "Second operand.")
    puts(binary, arg("out"), "    v")
    number(binary, arg("out"), temporary)
    puts(binary, arg("out"), " = (")
    binary.do("append", arg("out"), right)
    puts(binary, arg("out"), " != 0);\n    }\n")
    b.give(call("name_text", t("v"), temporary))

    b = p.function("from_bits", "Write the conversion of unsigned bits to a signed temporary.",
                   (OUT, ("count", INT, "Temporary number.")))
    bits = lambda block, out: block.do("named", out, t("bits"), arg("count"))
    template(b, arg("out"), "    int64_t v{number} = {bits} <= (uint64_t)INT64_MAX ? (int64_t){bits} : "
                            "INT64_MIN + (int64_t)({bits} - (UINT64_C(1) << 63));\n",
             number=lambda block, out: number(block, out, arg("count")), bits=bits)
    b.give(i(0))

    b = p.function("bitwise", "Compile a bit operation.",
                   (*operation, ("operator", TEXT, "C operator."), *PLACE), result_intention="Text buffer.")
    left = operands(b)
    text = b.local("bit_operation", call("text_buffer"), "C expression.")
    binary, unary = b.when(arg("second"))
    puts(binary, text, "(uint64_t)")
    binary.do("append", text, left)
    puts(binary, text, " ")
    binary.do("put", text, call("bytes_of", arg("operator")))
    puts(binary, text, " (uint64_t)")
    binary.do("append", text, second_operand(binary))
    puts(unary, text, "~(uint64_t)")
    unary.do("append", text, left)
    temporary = b.local("combined", call("new_temporary", arg("s")), "Temporary.")
    puts(b, arg("out"), "    uint64_t bits")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), " = ")
    b.do("append", arg("out"), text)
    puts(b, arg("out"), ";\n")
    b.do("from_bits", arg("out"), temporary)
    b.give(call("name_text", t("v"), temporary))

    b = p.function("shift", "Compile a bit shift or rotation with a checked count.",
                   (*operation, ("variant", INT, "Which shift: its position in the list of shifts."), *PLACE),
                   result_intention="Text buffer.")
    left = operands(b)
    count = b.local("shift_count", second_operand(b), "Shift count.")
    temporary = b.local("shifted", call("new_temporary", arg("s")), "Temporary.")
    bits = lambda block, out: block.do("named", out, t("bits"), temporary)
    shift = lambda block, out: block.do("named", out, t("shift"), temporary)
    template(b, arg("out"), "    uint64_t {bits} = (uint64_t){value};\n    int64_t {shift} = {count};\n"
                            "    if ({shift} < 0 || {shift} > 63) { gubid_error = INT64_C({error}); {jump}; }\n"
                            "    if ({shift} != 0) {bits} = ",
             bits=bits, shift=shift,
             value=lambda block, out: block.do("append", out, left),
             count=lambda block, out: block.do("append", out, count),
             error=lambda block, out: number(block, out, i(BUILTINS["numeric_range_exception"])),
             jump=lambda block, out: block.do("jump_to_error", arg("s"), out))
    for position, name in enumerate(BIT_SHIFTS):
        chosen, _ = b.when(equal(arg("variant"), i(position)))
        template(chosen, arg("out"), SHIFT_EXPRESSIONS[name], bits=bits, shift=shift)
    puts(b, arg("out"), ";\n")
    b.do("from_bits", arg("out"), temporary)
    b.give(call("name_text", t("v"), temporary))

    b = p.function("builtin_call", "Compile a call of a built-in operation.",
                   (STATE, TARGET, GIVEN, *PLACE),
                   result_intention="Text buffer, or 0 when the target is not a built-in operation.")

    def operation_case(name, function, arguments, *extra):
        chosen, _ = b.when(equal(arg("target"), i(BUILTINS[f"{name}_int64"])))
        definitions = [i(BUILTINS[argument]) for argument in arguments]
        chosen.give(call(function, arg("s"), arg("target"), arg("given"), definitions[0],
                         definitions[1] if len(definitions) > 1 else i(0), *extra, *place()))

    for name in HELPERS:
        arguments = ARITHMETIC.get(name, ("add_left_argument", "add_right_argument"))
        operation_case(name, "checked_operator", arguments, t(name), i(USES + HELPERS.index(name)))
    for name, operator in COMPARISONS.items():
        operation_case(name, "comparison", (f"{name}_left_argument", f"{name}_right_argument"), t(operator))
    for name, arguments in BOOLEAN.items():
        operation_case(name, "boolean", arguments, t("==" if name == "not" else "!="), i(int(name == "or")))
    for name, (operator, arguments) in BITWISE.items():
        operation_case(name, "bitwise", arguments, t(operator))
    for position, name in enumerate(BIT_SHIFTS):
        operation_case(name, "shift", (f"{name}_left_argument", f"{name}_right_argument"), i(position))
    b.give(i(0))


def expression_functions(p):
    b = p.function("constant", "Return the C text of an integer constant.", (STATE, NODE),
                   result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.INTEGER_CONSTANT)), i(0), i(0), i(0))
    record = b.local("constant_record", slot(RECORD), "Record buffer.")
    size = b.local("constant_length", call("load", slot(SESSION), record, i(4), arg("node")), "Record length.")
    require(b, less(i(0), size), arg("node"), "the constant has no value")
    value = b.local("value", call("signed", record, i(8), i(16)), "Constant value.")
    out = b.local("constant_text", call("text_buffer"), "C text.")
    negative, positive = b.when(less(value, i(0)))
    minimum, other = negative.when(equal(value, sub(i(-9223372036854775807), i(1))))
    puts(minimum, out, "INT64_MIN")
    puts(other, out, "(-INT64_C(")
    number(other, out, sub(i(0), value))
    puts(other, out, "))")
    puts(positive, out, "INT64_C(")
    number(positive, out, value)
    puts(positive, out, ")")
    b.give(out)

    b = p.function("octal", "Write a byte as a C escape of three octal digits.",
                   (OUT, ("value", INT, "Byte.")))
    puts(b, arg("out"), "\\")
    number(b, arg("out"), {"divide": [arg("value"), i(64)]})
    number(b, arg("out"), {"remainder": [{"divide": [arg("value"), i(8)]}, i(8)]})
    number(b, arg("out"), {"remainder": [arg("value"), i(8)]})
    b.give(i(0))

    b = p.function("literal", "Return the C value of a text or bytes constant.",
                   (STATE, NODE, ("kind", INT, "Expected node kind."), ("table", INT, "Record table."),
                    ("type", INT, "Type of the value.")), result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), arg("kind"), i(0), i(0), i(0))
    record = b.local("literal_record", slot(RECORD), "Record buffer.")
    size = b.local("literal_record_size", call("load", slot(SESSION), record, arg("table"), arg("node")),
                   "Record length.")
    require(b, less(i(0), size), arg("node"), "the constant has no value")
    length = b.local("literal_length", call("word", record, i(8)), "Bytes of the value.")
    out = b.local("literal_text", call("text_buffer"), "C text.")
    puts(b, out, "((")
    b.do("type_name", out, arg("type"))
    puts(b, out, "){(const unsigned char *)\"")
    at = b.local("literal_at", i(0), "Byte being written.")
    loop = b.loop(less(at, length))
    loop.do("octal", out, call("byte", record, add(i(16), at)))
    loop.assign(at, add(at, i(1)))
    puts(b, out, "\", ")
    number(b, out, length)
    puts(b, out, "})")
    set_slot(b, TYPE, arg("type"))
    b.give(out)

    b = p.function("catalog_signature", "Return the signature code of a standard function, or 0 when unknown.",
                   (("key", INT, "Library ID times 1000 plus external ID."),), result_intention="Code.")
    code = b.local("signature_code", i(0), "Code.")
    for (library, external), value in sorted(catalog_signatures().items()):
        chosen, _ = b.when(equal(arg("key"), i(library * 1000 + external)))
        chosen.assign(code, i(value))
    b.give(code)

    b = p.function("external_prefix", "Write the C name of a library function and an opening parenthesis.",
                   (OUT, ("library", INT, "Library ID."), ("external", INT, "External function ID.")))
    puts(b, arg("out"), "gubid_lib_")
    number(b, arg("out"), arg("library"))
    puts(b, arg("out"), "_fn_")
    number(b, arg("out"), arg("external"))
    puts(b, arg("out"), "(")
    b.give(i(0))

    b = p.function("external_call", "Compile a call of a standard-library function.",
                   (STATE, TARGET, GIVEN, *PLACE), result_intention="Text buffer.")
    b.do("check_node", arg("s"), arg("target"), i(int(K.EXTERNAL_FUNCTION)))
    record = b.local("import_record", slot(RECORD), "Record buffer.")
    size = b.local("import_size", call("load", slot(SESSION), record, i(7), arg("target")), "Record length.")
    require(b, less(i(0), size), arg("target"), "the external function has no library binding")
    require(b, call("byte", record, i(8)), arg("target"), "imports of user libraries are not supported yet")
    library = b.local("library", call("word", record, i(16)), "Library ID.")
    external = b.local("external", call("word", record, i(24)), "External function ID.")
    key = b.local("import_key", add(mul(library, i(1000)), external), "Sort key of the import.")

    name = b.local("external_name", call("text_buffer"), "C name followed by an opening parenthesis.")
    b.do("external_prefix", name, library, external)
    line = b.local("prototype_line", call("text_buffer"), "C declaration of the external function.")
    puts(b, line, "extern int64_t ")
    b.do("external_prefix", line, library, external)

    definitions = b.local("external_parameters", i(0), "Argument definition list, or 0.")
    result = b.local("external_result", i(INT64_TYPE), "Result type.")
    total = b.local("external_count", i(0), "Number of arguments.")
    untyped, typed = b.when(equal(library, i(UNTYPED_LIBRARY)))
    require(untyped, equal(call("edge_count", arg("s"), arg("target")), i(0)), arg("target"),
            "this standard function does not support a typed prototype")
    expected = typed.local("expected_code", call("catalog_signature", key), "Signature of the catalog.")
    require(typed, expected, arg("target"), "unknown standard function")
    require(typed, equal(call("edge_count", arg("s"), arg("target")), i(1)), arg("target"),
            "unsupported edge shape")
    typed.do("check_edge", arg("s"), arg("target"), i(0), i(CONTAINMENT))
    prototype = typed.local("external_prototype", call("child", arg("s"), arg("target"), i(0)), "Prototype.")
    typed.assign(definitions, call("prototype", arg("s"), prototype, i(1)))
    typed.assign(result, call("result_type", arg("s"), prototype))
    typed.assign(total, call("edge_count", arg("s"), definitions))
    code = typed.local("actual_code", call("type_code", result), "Signature of the prototype.")
    weight = typed.local("weight", i(4), "Weight of the next digit.")
    at = typed.local("parameter_index", i(0), "Parameter being declared.")
    loop = typed.loop(less(at, total))
    kind = loop.local("parameter_type", call("type_of", arg("s"), call("child", arg("s"), definitions, at)),
                      "Parameter type.")
    loop.assign(code, add(code, mul(call("type_code", kind), weight)))
    loop.assign(weight, mul(weight, i(4)))
    loop.do("type_name", line, kind)
    puts(loop, line, ", ")
    loop.assign(at, add(at, i(1)))
    require(typed, equal(code, expected), arg("target"), "the external function has an incompatible signature")
    b.do("type_name", line, result)
    puts(b, line, " *result);\n")

    b.do("register_external", arg("s"), key, line)

    given = b.local("external_given", call("list_shape", arg("s"), arg("given"), i(int(K.ARGUMENT_LIST))),
                    "Arguments given.")
    require(b, equal(given, total), arg("given"), "incorrect argument count")
    at = b.local("external_at", i(0), "Argument being compiled.")
    loop = b.loop(less(at, total))
    loop.do("append", name, call(
        "argument_value", arg("s"), call("child", arg("s"), arg("given"), at),
        call("child", arg("s"), definitions, at), *place()))
    puts(loop, name, ", ")
    loop.assign(at, add(at, i(1)))
    value = b.local("external_value", call(
        "checked_call", arg("s"), name, arg("out"), result), "Result temporary.")
    set_slot(b, TYPE, result)
    b.give(value)

    b = p.function("parameter", "Return the C name of the argument an argument value refers to.",
                   (STATE, NODE, PARAMETERS), result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.ARGUMENT_VALUE)), i(REFERENCE), i(0), i(0))
    definition = b.local("referred", call("child", arg("s"), arg("node"), i(0)), "Argument definition.")
    count = b.local("parameter_count", call("edge_count", arg("s"), arg("parameters")), "Parameters.")
    found = b.local("index", i(-1), "Index of the parameter.")
    at = b.local("parameter_at", i(0), "Parameter being compared.")
    loop = b.loop(less(at, count))
    same, _ = loop.when(equal(call("child", arg("s"), arg("parameters"), at), definition))
    same.assign(found, at)
    loop.assign(at, add(at, i(1)))
    require(b, less(i(-1), found), arg("node"), "argument value out of scope")
    out = b.local("name", call("text_buffer"), "C text.")
    puts(b, out, "p")
    number(b, out, found)
    set_slot(b, TYPE, call("type_of", arg("s"), definition))
    b.give(out)

    b = p.function("argument_value", "Compile an argument node that must refer to a definition.",
                   (STATE, NODE, ("definition", INT, "Definition the argument must refer to."),
                    PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer with the value.")
    b.give(call("argument_as", arg("s"), arg("node"), arg("definition"),
                call("type_of", arg("s"), arg("definition")), *place()))

    b = p.function("argument_as", "Compile an argument node whose value must have a given type.",
                   (STATE, NODE, ("definition", INT, "Definition the argument must refer to."),
                    ("expected", INT, "Required type of the value."), PARAMETERS, OUT, FUNCTION, DEPTH),
                   result_intention="Text buffer with the value.")
    b.do("shape", arg("s"), arg("node"), i(int(K.ARGUMENT)), i(REFERENCE), i(CONTAINMENT), i(0))
    require(b, equal(call("child", arg("s"), arg("node"), i(0)), arg("definition")), arg("node"),
            "the argument refers to the wrong definition")
    value = b.local("argument_result", call(
        "expression", arg("s"), call("child", arg("s"), arg("node"), i(1)), arg("parameters"),
        arg("out"), arg("function"), arg("depth")), "Value.")
    require(b, equal(slot(TYPE), arg("expected")), arg("node"), "the argument has an incompatible type")
    b.give(value)

    b = p.function("call_value", "Compile a call: write its lines and return the temporary holding the result.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    target = b.local("callee", call("child", arg("s"), arg("node"), i(0)), "Called function.")
    given = b.local("given", call("child", arg("s"), arg("node"), i(1)), "Argument list.")
    for position, name in enumerate(("aggregate_get", "aggregate_set")):
        chosen, _ = b.when(equal(target, i(BUILTINS[name])))
        chosen.give(call("aggregate_access", arg("s"), target, given, i(position), *place()))
    for position, name in enumerate(("optional_file_present", "optional_file_get")):
        chosen, _ = b.when(equal(target, i(BUILTINS[name])))
        chosen.give(call("optional_file", arg("s"), target, given, i(position), *place()))
    operation = b.local("operation", call("builtin_call", arg("s"), target, given, *place()),
                        "Value of a built-in operation, or 0.")
    known, _ = b.when(operation)
    set_slot(known, TYPE, i(INT64_TYPE))
    known.give(operation)
    kind = b.local("target_kind", call("kind_of", arg("s"), target), "Kind of the called function.")
    library, _ = b.when(equal(kind, i(int(K.EXTERNAL_FUNCTION))))
    library.give(call("external_call", arg("s"), target, given, *place()))
    require(b, equal(kind, i(int(K.FUNCTION_DEFINITION))), target,
            "calls of this function are not supported yet")
    b.do("compile_function", arg("s"), target)
    definitions = b.local("target_parameters", call(
        "prototype", arg("s"), call("child", arg("s"), target, i(0)), i(1)), "Definitions of the callee.")
    total = b.local("argument_count", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(b, equal(total, call("edge_count", arg("s"), definitions)), given, "incorrect argument count")
    text = b.local("call_text", call("text_buffer"), "C text of the call, up to the result pointer.")
    puts(b, text, "gubid_fn_")
    number(b, text, target)
    puts(b, text, "(")
    at = b.local("argument_at", i(0), "Argument being compiled.")
    loop = b.loop(less(at, total))
    loop.do("append", text, call(
        "argument_value", arg("s"), call("child", arg("s"), given, at), call("child", arg("s"), definitions, at),
        *place()))
    puts(loop, text, ", ")
    loop.assign(at, add(at, i(1)))
    result = b.local("call_type", call("result_type", arg("s"), call("child", arg("s"), target, i(0))),
                     "Result type of the callee.")
    value = b.local("call_result", call(
        "checked_call", arg("s"), text, arg("out"), result), "Result temporary.")
    set_slot(b, TYPE, result)
    b.give(value)

    b = p.function("expression", "Compile an expression: write its lines and return its C value.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer.")
    require(b, less(arg("depth"), i(101)), arg("node"), "expression nesting exceeds the limit of 100")
    kind = b.local("expression_kind", call("kind_of", arg("s"), arg("node")), "Node kind.")
    literal, _ = b.when(equal(kind, i(int(K.INTEGER_CONSTANT))))
    set_slot(literal, TYPE, i(INT64_TYPE))
    literal.give(call("constant", arg("s"), arg("node")))
    for node_kind, table, type_id in ((K.TEXT_CONSTANT, 5, TEXT_TYPE), (K.BYTES_CONSTANT, 10, BYTES_TYPE)):
        chosen, _ = b.when(equal(kind, i(int(node_kind))))
        chosen.give(call("literal", arg("s"), arg("node"), i(int(node_kind)), i(table), i(type_id)))
    value, _ = b.when(equal(kind, i(int(K.ARGUMENT_VALUE))))
    value.give(call("parameter", arg("s"), arg("node"), arg("parameters")))
    variable, _ = b.when(equal(kind, i(int(K.VARIABLE_VALUE))))
    variable.give(call("variable_value", arg("s"), arg("node")))
    for node_kind, function in ((K.REQUIRE, "require_value"), (K.THROW, "throw_value"),
                                (K.TRY_CATCH_FINALLY, "try_value"), (K.CHECKED_FUNCTION_CALL, "checked_value"),
                                (K.AGGREGATE_VALUE, "aggregate_value")):
        chosen, _ = b.when(equal(kind, i(int(node_kind))))
        chosen.give(call(function, arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"),
                         add(arg("depth"), i(1))))
    require(b, equal(kind, i(int(K.FUNCTION_CALL))), arg("node"), "this expression is not supported yet")
    b.give(call("call_value", arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"),
                add(arg("depth"), i(1))))


def aggregate_functions(p):
    TYPED = ("type", INT, "Type node.")
    arguments = (STATE, NODE, *PLACE)

    def child(index):
        return call("child", arg("s"), arg("node"), i(index))

    def evaluate(b, node):
        return call("expression", arg("s"), node, arg("parameters"), arg("out"), arg("function"), arg("depth"))

    def declare(b, type_id, temporary):
        puts(b, arg("out"), "    ")
        b.do("type_name", arg("out"), type_id)
        puts(b, arg("out"), " v")
        number(b, arg("out"), temporary)

    def set_field(b, temporary, index, value):
        puts(b, arg("out"), "    v")
        number(b, arg("out"), temporary)
        puts(b, arg("out"), ".f")
        number(b, arg("out"), index)
        puts(b, arg("out"), " = ")
        b.do("append", arg("out"), value)
        puts(b, arg("out"), ";\n")

    b = p.function("aggregate_value", "Compile the construction of an aggregate.", arguments,
                   result_intention="Text buffer.")
    b.do("check_node", arg("s"), arg("node"), i(int(K.AGGREGATE_VALUE)))
    edges = b.local("value_edges", call("edge_count", arg("s"), arg("node")), "Type and field values.")
    require(b, edges, arg("node"), "the aggregate value has no type")
    b.do("check_edge", arg("s"), arg("node"), i(0), i(REFERENCE))
    at = b.local("checked_field", i(1), "Edge being checked.")
    loop = b.loop(less(at, edges))
    loop.do("check_edge", arg("s"), arg("node"), at, i(CONTAINMENT))
    loop.assign(at, add(at, i(1)))
    built = b.local("built_type", child(0), "Aggregate type.")
    b.do("check_type", arg("s"), built, i(0))
    require(b, call("is_aggregate", built), arg("node"), "an aggregate type is required")
    count = b.local("built_count", call("edge_count", arg("s"), built), "Number of fields.")
    require(b, equal(add(count, i(1)), edges), arg("node"), "incorrect field count")
    temporary = b.local("built", call("new_temporary", arg("s")), "Temporary.")
    declare(b, built, temporary)
    puts(b, arg("out"), ";\n")
    empty, _ = b.when(equal(count, i(0)))
    puts(empty, arg("out"), "    v")
    number(empty, arg("out"), temporary)
    puts(empty, arg("out"), "._empty = 0;\n")
    at = b.local("built_at", i(0), "Field being set.")
    loop = b.loop(less(at, count))
    value = loop.local("field_value", evaluate(loop, call("child", arg("s"), arg("node"), add(at, i(1)))),
                       "Field value.")
    require(loop, equal(slot(TYPE), call("child", arg("s"), built, at)), arg("node"),
            "a field has an incompatible type")
    set_field(loop, temporary, at, value)
    loop.assign(at, add(at, i(1)))
    set_slot(b, TYPE, built)
    b.give(call("name_text", t("v"), temporary))

    control = (STATE, TARGET, GIVEN, ("writing", INT, "Whether a field is replaced."), *PLACE)
    b = p.function("aggregate_access", "Compile reading or replacing a field of an aggregate.", control,
                   result_intention="Text buffer.")
    count = b.local("access_count", add(i(2), arg("writing")), "Number of arguments.")
    b.do("control_list", arg("s"), arg("target"), arg("given"), count)

    def operand(b, name, position, definition):
        return b.local(name, call("control_argument", arg("s"), arg("given"), i(position), definition),
                       "Argument value node.")

    definitions = {}
    for position, field in enumerate(("value", "index")):
        definitions[field] = b.local(
            f"{field}_definition", i(BUILTINS[f"aggregate_get_{field}_argument"]), "Argument definition.")
    definitions["field"] = i(BUILTINS["aggregate_set_field_argument"])
    writing, _ = b.when(arg("writing"))
    for field, variable in list(definitions.items())[:2]:
        writing.assign(variable, i(BUILTINS[f"aggregate_set_{field}_argument"]))
    source = operand(b, "source", 0, definitions["value"])
    index_node = operand(b, "index_node", 1, definitions["index"])
    replacement = b.local("replacement", i(0), "New field value node.")
    writing, _ = b.when(arg("writing"))
    writing.assign(replacement, call("control_argument", arg("s"), arg("given"), i(2), definitions["field"]))
    value = b.local("accessed", evaluate(b, source), "Aggregate value.")
    accessed = b.local("accessed_type", slot(TYPE), "Type of the value.")
    require(b, call("is_aggregate", accessed), arg("given"), "an aggregate value is required")
    b.do("shape", arg("s"), index_node, i(int(K.INTEGER_CONSTANT)), i(0), i(0), i(0))
    record = b.local("index_record", slot(RECORD), "Record buffer.")
    size = b.local("index_length", call("load", slot(SESSION), record, i(4), index_node), "Record length.")
    require(b, less(i(0), size), index_node, "the aggregate index has no value")
    index = b.local("field_index", call("signed", record, i(8), i(16)), "Field index.")
    require(b, both(less(i(-1), index), less(index, call("edge_count", arg("s"), accessed))), index_node,
            "no field at this index")
    field = b.local("accessed_field", call("child", arg("s"), accessed, index), "Field type.")
    temporary = b.local("access_result", call("new_temporary", arg("s")), "Temporary.")
    replaced, read = b.when(arg("writing"))
    declare(replaced, accessed, temporary)
    puts(replaced, arg("out"), " = ")
    replaced.do("append", arg("out"), value)
    puts(replaced, arg("out"), ";\n")
    new_value = replaced.local("new_value", evaluate(replaced, replacement), "New field value.")
    require(replaced, equal(slot(TYPE), field), arg("given"), "a field has an incompatible type")
    set_field(replaced, temporary, index, new_value)
    set_slot(replaced, TYPE, accessed)
    declare(read, field, temporary)
    puts(read, arg("out"), " = ")
    read.do("append", arg("out"), value)
    puts(read, arg("out"), ".f")
    number(read, arg("out"), index)
    puts(read, arg("out"), ";\n")
    set_slot(read, TYPE, field)
    b.give(call("name_text", t("v"), temporary))

    control = (STATE, TARGET, GIVEN, ("taking", INT, "Whether the handle is taken."), *PLACE)
    b = p.function("optional_file", "Compile the test or the use of an optional file handle.", control,
                   result_intention="Text buffer.")
    b.do("control_list", arg("s"), arg("target"), arg("given"), i(1))
    definition = b.local("optional_definition",
                         i(BUILTINS["optional_file_present_value_argument"]), "Argument definition.")
    taking, _ = b.when(arg("taking"))
    taking.assign(definition, i(BUILTINS["optional_file_get_value_argument"]))
    source = b.local("optional_source", call(
        "control_argument", arg("s"), arg("given"), i(0), definition), "Argument value node.")
    value = b.local("optional_value", evaluate(b, source), "Optional handle.")
    require(b, equal(slot(TYPE), i(BUILTINS["optional_positioned_file_handle_type"])), arg("given"),
            "an optional file handle is required")
    temporary = b.local("optional_result", call("new_temporary", arg("s")), "Temporary.")
    taking, testing = b.when(arg("taking"))
    taking.do("check_type", arg("s"), i(BUILTINS["positioned_file_handle_type"]), i(0))
    puts(taking, arg("out"), "    if (!")
    taking.do("repeat", arg("out"), value)
    puts(taking, arg("out"), f") {{ gubid_error = INT64_C({BUILTINS['bounds_exception']}); ")
    taking.do("jump_to_error", arg("s"), arg("out"))
    puts(taking, arg("out"), "; }\n    int64_t v")
    number(taking, arg("out"), temporary)
    puts(taking, arg("out"), " = ")
    taking.do("append", arg("out"), value)
    puts(taking, arg("out"), ";\n")
    set_slot(taking, TYPE, i(BUILTINS["positioned_file_handle_type"]))
    puts(testing, arg("out"), "    int64_t v")
    number(testing, arg("out"), temporary)
    puts(testing, arg("out"), " = (")
    testing.do("append", arg("out"), value)
    puts(testing, arg("out"), " != 0);\n")
    set_slot(testing, TYPE, i(INT64_TYPE))
    b.give(call("name_text", t("v"), temporary))

    b = p.function("checked_rule", "Return the type code of a checked standard function, or 0.",
                   (("key", INT, "Library ID times 1000 plus external ID."),), result_intention="Code.")
    code = b.local("rule_code", i(0), "Code.")
    for (library, external), value in sorted(checked_rules().items()):
        chosen, _ = b.when(equal(arg("key"), i(library * 1000 + external)))
        chosen.assign(code, i(value))
    b.give(code)

    for function, types, intention in (("checked_type", CHECKED_TYPES, "Type of a checked call digit."),
                                       ("abi_type", {digit: BUILTINS[f"{name}_type"]
                                                     for digit, name in CHECKED_ABI.items()},
                                        "C ABI type of a checked call digit.")):
        b = p.function(function, intention, (("digit", INT, "Digit of the type."),),
                       result_intention="Type node.")
        chosen_type = b.local(f"{function}_id", i(0), "Type node.")
        for digit, type_id in types.items():
            chosen, _ = b.when(equal(arg("digit"), i(digit)))
            chosen.assign(chosen_type, i(type_id))
        b.give(chosen_type)

    b = p.function("register_external", "Record the C declaration of an external function once.",
                   (STATE, ("key", INT, "Sort key of the import."),
                    ("line", INT, "Declaration text; released when known.")))
    externs = b.local("externs", slot(EXTERNS), "Keys of the imports used, sorted.")
    index = b.local("import_at", call("lower_bound", externs, arg("key")), "Index of the import.")
    new = b.local("new_import", i(1), "Whether this import is used for the first time.")
    present, _ = b.when(less(index, call("size", externs)))
    known, _ = present.when(equal(call("item", externs, index), arg("key")))
    known.assign(new, i(0))
    first, again = b.when(new)
    first.do("insert", externs, index, arg("key"))
    first.do("insert", slot(EXTERN_LINES), index, arg("line"))
    again.do("free", arg("line"))
    b.give(i(0))

    b = p.function("checked_value", "Compile a checked call of a buffer or file function.", arguments,
                   result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.CHECKED_FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    target = b.local("checked_target", child(0), "Called function.")
    given = b.local("checked_given", child(1), "Argument list.")
    b.do("check_node", arg("s"), target, i(int(K.EXTERNAL_FUNCTION)))
    record = b.local("checked_record", slot(RECORD), "Record buffer.")
    size = b.local("checked_size", call("load", slot(SESSION), record, i(7), target), "Record length.")
    require(b, both(less(i(0), size), call("byte", record, i(8))), arg("node"),
            "a checked call requires a standard function")
    library = b.local("checked_library", call("word", record, i(16)), "Library ID.")
    external = b.local("checked_external", call("word", record, i(24)), "External function ID.")
    key = b.local("checked_key", add(mul(library, i(1000)), external), "Sort key of the import.")
    code = b.local("rule", call("checked_rule", key), "Type code of the rule.")
    require(b, code, arg("node"), "this function cannot be called checked")
    require(b, equal(call("edge_count", arg("s"), target), i(1)), target, "unsupported edge shape")
    b.do("check_edge", arg("s"), target, i(0), i(CONTAINMENT))
    prototype = b.local("checked_prototype", call("child", arg("s"), target, i(0)), "Prototype.")
    definitions = b.local("checked_parameters", call("prototype", arg("s"), prototype, i(1)), "Definitions.")
    total = b.local("checked_count", call("edge_count", arg("s"), definitions), "Number of parameters.")
    result = b.local("result_digit", {"remainder": [code, i(8)]}, "Digit of the result.")
    name = b.local("checked_name", call("text_buffer"), "C name followed by an opening parenthesis.")
    b.do("external_prefix", name, library, external)
    line = b.local("checked_line", call("text_buffer"), "C declaration of the external function.")
    puts(b, line, "extern int64_t ")
    b.do("external_prefix", line, library, external)
    rest = b.local("remaining", {"divide": [code, i(8)]}, "Digits of the parameters left.")
    at = b.local("checked_at", i(0), "Parameter being checked.")
    loop = b.loop(less(at, total))
    require(loop, rest, arg("node"), "the checked function has an incompatible prototype")
    abi = loop.local("abi", call("abi_type", {"remainder": [rest, i(8)]}), "Type of the parameter.")
    require(loop, equal(call("type_of", arg("s"), call("child", arg("s"), definitions, at)), abi),
            arg("node"), "the checked function has an incompatible prototype")
    loop.do("type_name", line, abi)
    puts(loop, line, ", ")
    loop.assign(rest, {"divide": [rest, i(8)]})
    loop.assign(at, add(at, i(1)))
    require(b, equal(rest, i(0)), arg("node"), "the checked function has an incompatible prototype")
    result_abi = b.local("result_abi", call("abi_type", result), "C type of the result.")
    require(b, equal(call("result_type", arg("s"), prototype), result_abi), arg("node"),
            "the checked function has an incompatible prototype")
    b.do("type_name", line, result_abi)
    puts(b, line, " *result);\n")
    result_type = b.local("checked_result_type", call("checked_type", result), "Type of the result.")
    given_count = b.local("checked_given_count", call(
        "list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Arguments given.")
    require(b, equal(given_count, total), given, "incorrect argument count")
    # The handle types of the call must exist in the program.
    b.do("check_type", arg("s"), result_type, i(0))
    rest = b.local("handle_digits", {"divide": [code, i(8)]}, "Digits of the parameters left.")
    loop = b.loop(rest)
    loop.do("check_type", arg("s"), call("checked_type", {"remainder": [rest, i(8)]}), i(0))
    loop.assign(rest, {"divide": [rest, i(8)]})
    rest = b.local("argument_digits", {"divide": [code, i(8)]}, "Digits of the parameters left.")
    at = b.local("argument_index", i(0), "Argument being compiled.")
    loop = b.loop(less(at, total))
    loop.do("append", name, call(
        "argument_as", arg("s"), call("child", arg("s"), given, at), call("child", arg("s"), definitions, at),
        call("checked_type", {"remainder": [rest, i(8)]}), *place()))
    puts(loop, name, ", ")
    loop.assign(rest, {"divide": [rest, i(8)]})
    loop.assign(at, add(at, i(1)))
    b.do("register_external", arg("s"), key, line)
    value = b.local("checked_result", call(
        "checked_call", arg("s"), name, arg("out"), result_type), "Result temporary.")
    set_slot(b, TYPE, result_type)
    b.give(value)


def exception_functions(p):
    b = p.function("exception_type", "Check an exception type and record its parent for the matcher.",
                   (STATE, NODE, ("steps", INT, "Parents already followed.")))
    require(b, less(arg("steps"), i(101)), arg("node"), "cyclic or too deep exception type hierarchy")
    b.do("check_node", arg("s"), arg("node"), i(int(K.EXCEPTION_TYPE)))
    known = b.local("parents", slot(PARENTS), "Exception types with a known parent, sorted.")
    count = b.local("parent_edges", call("edge_count", arg("s"), arg("node")), "Edges of the type.")
    reserved, _ = b.when(less(arg("node"), i(RESERVED_NODE_ID_MAX + 1)))
    require(reserved, call("holds", known, arg("node")), arg("node"), "a reserved ID is used incorrectly")
    require(reserved, equal(count, i(0)), arg("node"), "unsupported edge shape")
    reserved.give(i(0))
    require(b, less(count, i(2)), arg("node"), "exception types support at most one parent")
    parent = b.local("parent", i(BUILTINS["exception"]), "Parent exception type.")
    own, _ = b.when(count)
    own.do("check_edge", arg("s"), arg("node"), i(0), i(REFERENCE))
    own.assign(parent, call("child", arg("s"), arg("node"), i(0)))
    builtin, user = b.when(both(less(parent, i(RESERVED_NODE_ID_MAX + 1)), call("holds", known, parent)))
    present, _ = builtin.when(less(i(0), call("load", slot(SESSION), slot(RECORD), i(2), parent)))
    present.do("exception_type", arg("s"), parent, add(arg("steps"), i(1)))
    user.do("exception_type", arg("s"), parent, add(arg("steps"), i(1)))
    at = b.local("parent_at", call("lower_bound", known, arg("node")), "Index of the type.")
    recorded = b.local("recorded", i(0), "Whether the parent is already recorded.")
    inside, _ = b.when(less(at, call("size", known)))
    inside.assign(recorded, equal(call("item", known, at), arg("node")))
    add_it, _ = b.when(not_(recorded))
    add_it.do("insert", known, at, arg("node"))
    add_it.do("insert", slot(PARENT_VALUES), at, parent)
    b.give(i(0))

    arguments = (STATE, NODE, PARAMETERS, OUT, FUNCTION, DEPTH)

    def evaluate(b, node, out=None):
        return call("expression", arg("s"), node, arg("parameters"), arg("out") if out is None else out,
                    arg("function"), arg("depth"))

    def child(position):
        return call("child", arg("s"), arg("node"), i(position))

    def constant_text(b, name, text):
        out = b.local(name, call("text_buffer"), "C text.")
        puts(b, out, text)
        return out

    b = p.function("require_value", "Compile a requirement: raise the exception when the condition is 0.",
                   arguments, result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.REQUIRE)), i(CONTAINMENT), i(REFERENCE), i(0))
    condition = b.local("condition", child(0), "Condition.")
    raised = b.local("raised", child(1), "Exception type.")
    b.do("exception_type", arg("s"), raised, i(0))
    value = b.local("required_value", evaluate(b, condition), "Value of the condition.")
    require(b, equal(slot(TYPE), i(INT64_TYPE)), condition, "the condition must be int64")
    puts(b, arg("out"), "    if (!(")
    b.do("append", arg("out"), value)
    puts(b, arg("out"), ")) { gubid_error = INT64_C(")
    number(b, arg("out"), raised)
    puts(b, arg("out"), "); ")
    b.do("jump_to_error", arg("s"), arg("out"))
    puts(b, arg("out"), "; }\n")
    set_slot(b, TYPE, i(INT64_TYPE))
    b.give(constant_text(b, "required", "INT64_C(0)"))

    b = p.function("throw_value", "Compile a throw expression.", arguments, result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.THROW)), i(REFERENCE), i(REFERENCE), i(0))
    raised = b.local("thrown", child(0), "Exception type.")
    result = b.local("thrown_type", child(1), "Type of the expression.")
    b.do("exception_type", arg("s"), raised, i(0))
    require(b, call("type_code", result), arg("node"), "this type is not supported yet")
    b.do("shape", arg("s"), result, i(int(K.BUILTIN_TYPE)), i(0), i(0), i(0))
    puts(b, arg("out"), "    gubid_error = INT64_C(")
    number(b, arg("out"), raised)
    puts(b, arg("out"), "); ")
    b.do("jump_to_error", arg("s"), arg("out"))
    puts(b, arg("out"), ";\n")
    set_slot(b, TYPE, result)
    integer, _ = b.when(equal(result, i(INT64_TYPE)))
    integer.give(constant_text(integer, "no_number", "INT64_C(0)"))
    out = b.local("no_value", call("text_buffer"), "C text.")
    puts(b, out, "((")
    b.do("type_name", out, result)
    puts(b, out, "){NULL, 0})")
    b.give(out)

    b = p.function("try_value", "Compile a try expression with its handlers and final expression.", arguments,
                   result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.TRY_CATCH_FINALLY)), i(CONTAINMENT), i(CONTAINMENT),
         i(CONTAINMENT))
    tried = b.local("tried", child(0), "Tried expression.")
    catches = b.local("catches", child(1), "Catch list.")
    final = b.local("final", child(2), "Final expression.")
    count = b.local("catch_count", call("list_shape", arg("s"), catches, i(int(K.CATCH_LIST))), "Clauses.")
    require(b, count, arg("node"), "try requires at least one catch clause")
    n = b.local("try_number", call("new_temporary", arg("s")), "Number of the try.")
    outer_kind = b.local("outer_kind", slot(LABEL_KIND), "Error label kind around the try.")
    outer_number = b.local("outer_number", slot(LABEL_NUMBER), "Error label number around the try.")
    b.do("send_errors", arg("s"), i(CATCH), n)
    inner = b.local("tried_lines", call("text_buffer"), "Lines of the tried expression.")
    value = b.local("tried_value", evaluate(b, tried, inner), "Tried value.")
    result = b.local("try_type", slot(TYPE), "Type of the result.")

    def with_number(b, out, text):
        template(b, out, text, n=lambda block, target: number(block, target, n))

    puts(b, arg("out"), "    ")
    b.do("type_name", arg("out"), result)
    with_number(b, arg("out"), " v{n}")
    integer, other = b.when(either(equal(result, i(INT64_TYPE)), call("is_handle", result)))
    puts(integer, arg("out"), " = 0")
    text, _ = other.when(not_(call("is_aggregate", result)))
    puts(text, arg("out"), " = {NULL, 0}")
    with_number(b, arg("out"), "; if (0) goto catch_{n}; if (0) goto after_finally_{n};\n")
    b.do("append", arg("out"), inner)
    with_number(b, arg("out"), "    v{n} = ")
    b.do("append", arg("out"), value)
    with_number(b, arg("out"), ";\n    goto finally_{n};\n    catch_{n}: ;\n")
    set_slot(b, USES_CATCH, i(1))
    at = b.local("catch_at", i(0), "Clause being compiled.")
    loop = b.loop(less(at, count))
    clause = loop.local("clause", call("child", arg("s"), catches, at), "Catch clause.")
    loop.do("shape", arg("s"), clause, i(int(K.CATCH)), i(REFERENCE), i(CONTAINMENT), i(0))
    caught = loop.local("caught", call("child", arg("s"), clause, i(0)), "Caught exception type.")
    handler = loop.local("handler", call("child", arg("s"), clause, i(1)), "Handler expression.")
    loop.do("exception_type", arg("s"), caught, i(0))
    puts(loop, arg("out"), "    if (gubid_is_a(gubid_error, INT64_C(")
    number(loop, arg("out"), caught)
    puts(loop, arg("out"), "))) {\n    gubid_error = 0;\n")
    loop.do("send_errors", arg("s"), i(FINALLY), n)
    handled = loop.local("handled", evaluate(loop, handler), "Handler value.")
    require(loop, equal(slot(TYPE), result), handler, "the catch result type does not match")
    with_number(loop, arg("out"), "    v{n} = ")
    loop.do("append", arg("out"), handled)
    with_number(loop, arg("out"), ";\n    goto finally_{n};\n    }\n")
    loop.assign(at, add(at, i(1)))
    with_number(b, arg("out"), "    finally_{n}: ;\n    int64_t previous_{n} = gubid_error;\n"
                               "    gubid_error = 0;\n")
    b.do("send_errors", arg("s"), i(AFTER_FINALLY), n)
    finished = b.local("finished", evaluate(b, final), "Final value.")
    puts(b, arg("out"), "    (void)(")
    b.do("append", arg("out"), finished)
    with_number(b, arg("out"), ");\n    after_finally_{n}: ;\n    if (!gubid_error) gubid_error = previous_{n};\n"
                               "    if (gubid_error) goto ")
    b.do("label", arg("out"), outer_kind, outer_number)
    puts(b, arg("out"), ";\n")
    b.do("send_errors", arg("s"), outer_kind, outer_number)
    set_slot(b, TYPE, result)
    b.give(call("name_text", t("v"), n))


def cleanup_functions(p):
    CODE = ("code", INT, "Transfer: 0 returns, 2n+1 leaves loop n, 2n+2 continues it.")

    b = p.function("frame_name", "Write the name of a variable or label of a cleanup frame.",
                   (OUT, ("kind", INT, "Kind of the frame."), ("part", TEXT, "What is named."),
                    ("number", INT, "Number of the frame.")))
    for position, name in enumerate(FRAME_NAMES):
        chosen, _ = b.when(equal(arg("kind"), i(position)))
        puts(chosen, arg("out"), name)
    b.do("put", arg("out"), call("bytes_of", arg("part")))
    number(b, arg("out"), arg("number"))
    b.give(i(0))

    b = p.function("transfer_statement", "Write the C statement of a transfer of control.", (OUT, CODE))
    leaves, _ = b.when(not_(arg("code")))
    puts(leaves, arg("out"), "return 0;")
    leaves.give(i(0))
    breaks, continues = b.when({"remainder": [arg("code"), i(2)]})
    puts(breaks, arg("out"), "goto loop_break_")
    puts(continues, arg("out"), "goto loop_continue_")
    number(b, arg("out"), {"divide": [sub(arg("code"), i(1)), i(2)]})
    puts(b, arg("out"), ";")
    b.give(i(0))

    b = p.function("transfer", "Transfer control, first through the cleanups that are being left.",
                   (STATE, OUT, CODE, ("target", INT, "Number of cleanup frames around the destination.")))
    puts(b, arg("out"), "    ")
    crossing, direct = b.when(less(arg("target"), slot(FRAME_DEPTH)))
    direct.do("transfer_statement", arg("out"), arg("code"))
    puts(direct, arg("out"), "\n")
    actions = crossing.local("actions", slot(FRAMES), "Transfers of the innermost frame, in order.")
    key = crossing.local("action_key", add(mul(arg("code"), i(1000)), arg("target")), "Transfer and target.")
    found = crossing.local("action", call("size", actions), "Index of the transfer.")
    at = crossing.local("action_at", i(0), "Transfer being compared.")
    loop = crossing.loop(less(at, call("size", actions)))
    same, _ = loop.when(equal(call("item", actions, at), key))
    same.assign(found, at)
    loop.assign(at, add(at, i(1)))
    new, _ = crossing.when(equal(found, call("size", actions)))
    new.do("push", actions, key)
    crossing.do("frame_name", arg("out"), slot(FRAME_KIND), t("flow_"), slot(FRAME_NUMBER))
    puts(crossing, arg("out"), " = ")
    number(crossing, arg("out"), add(found, i(1)))
    puts(crossing, arg("out"), "; goto ")
    crossing.do("frame_name", arg("out"), slot(FRAME_KIND), t("finish_"), slot(FRAME_NUMBER))
    puts(crossing, arg("out"), ";\n")
    b.give(i(0))

    b = p.function("frame_end", "Write what follows the final block of a cleanup frame.",
                   (STATE, OUT, ("kind", INT, "Kind of the frame."), ("number", INT, "Number of the frame."),
                    ("actions", INT, "Transfers that went through the frame; released."),
                    ("failed", INT, "Label kind for errors of the final block.")))

    def outer_jump(b):
        puts(b, arg("out"), "goto ")
        b.do("label", arg("out"), slot(LABEL_KIND), slot(LABEL_NUMBER))

    def previous(b):
        b.do("frame_name", arg("out"), arg("kind"), t("previous_error_"), arg("number"))

    puts(b, arg("out"), "    }\n    ")
    b.do("label", arg("out"), arg("failed"), arg("number"))
    puts(b, arg("out"), ": ;\n    if (gubid_error) ")
    outer_jump(b)
    puts(b, arg("out"), ";\n    if (")
    previous(b)
    puts(b, arg("out"), ") { gubid_error = ")
    previous(b)
    puts(b, arg("out"), "; ")
    outer_jump(b)
    puts(b, arg("out"), "; }\n    (void)")
    b.do("frame_name", arg("out"), arg("kind"), t("flow_"), arg("number"))
    puts(b, arg("out"), ";\n")
    at = b.local("end_at", i(0), "Transfer being resumed.")
    loop = b.loop(less(at, call("size", arg("actions"))))
    key = loop.local("resumed", call("item", arg("actions"), at), "Transfer and target.")
    puts(loop, arg("out"), "    if (")
    loop.do("frame_name", arg("out"), arg("kind"), t("flow_"), arg("number"))
    puts(loop, arg("out"), " == ")
    number(loop, arg("out"), add(at, i(1)))
    puts(loop, arg("out"), ") {\n")
    loop.do("transfer", arg("s"), arg("out"), {"divide": [key, i(1000)]}, {"remainder": [key, i(1000)]})
    puts(loop, arg("out"), "    }\n")
    loop.assign(at, add(at, i(1)))
    puts(b, arg("out"), "    }\n")
    b.do("release", arg("actions"))
    b.give(i(0))


CONTEXT = (PARAMETERS, OUT, FUNCTION, GHOST, RETURNED, DEPTH)


def context(depth=None):
    """Pass on what statements need to know about the current function."""
    return (arg("parameters"), arg("out"), arg("function"), arg("ghost"), arg("returned"),
            arg("depth") if depth is None else depth)


def statement_functions(p):
    b = p.function("variable_in_scope", "Refuse a variable that is not in scope.", (STATE, NODE,
                   ("variable", INT, "Variable node.")))
    require(b, call("holds", slot(LOCALS), arg("variable")), arg("node"), "the variable is out of scope")
    b.give(i(0))

    b = p.function("variable_value", "Return the C name of the variable a variable value refers to.",
                   (STATE, NODE), result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.VARIABLE_VALUE)), i(REFERENCE), i(0), i(0))
    variable = b.local("used_variable", call("child", arg("s"), arg("node"), i(0)), "Variable.")
    b.do("variable_in_scope", arg("s"), arg("node"), variable)
    set_slot(b, TYPE, call("type_of", arg("s"), variable))
    b.give(call("name_text", t("local_"), variable))

    def use(b, variable):
        puts(b, arg("out"), "    (void)")
        b.do("named", arg("out"), t("local_"), variable)
        puts(b, arg("out"), ";\n")

    b = p.function("declare", "Compile a variable definition.", (STATE, NODE, PARAMETERS, OUT, FUNCTION))
    b.do("shape", arg("s"), arg("node"), i(int(K.VARIABLE_DEFINITION)), i(CONTAINMENT), i(CONTAINMENT), i(0))
    variable = b.local("defined_variable", call("child", arg("s"), arg("node"), i(0)), "Variable.")
    initial = b.local("initializer", call("child", arg("s"), arg("node"), i(1)), "Initial value.")
    b.do("shape", arg("s"), variable, i(int(K.VARIABLE)), i(REFERENCE), i(0), i(0))
    kind = b.local("variable_type", call("value_type", arg("s"), variable), "Type of the variable.")
    require(b, not_(call("holds", slot(DECLARED), variable)), variable, "the variable is declared twice")
    value = b.local("initial_value", call(
        "expression", arg("s"), initial, arg("parameters"), arg("out"), arg("function"), i(0)), "Value.")
    require(b, equal(slot(TYPE), kind), initial, "the initial value has an incompatible type")
    b.do("push", slot(DECLARED), variable)
    b.do("push", slot(LOCALS), variable)
    puts(b, arg("out"), "    ")
    b.do("type_name", arg("out"), kind)
    puts(b, arg("out"), " ")
    b.do("named", arg("out"), t("local_"), variable)
    puts(b, arg("out"), " = ")
    b.do("append", arg("out"), value)
    puts(b, arg("out"), ";\n")
    use(b, variable)
    b.give(i(0))

    b = p.function("assign", "Compile a variable assignment.", (STATE, NODE, PARAMETERS, OUT, FUNCTION))
    b.do("shape", arg("s"), arg("node"), i(int(K.VARIABLE_ASSIGNMENT)), i(REFERENCE), i(CONTAINMENT), i(0))
    variable = b.local("assigned", call("child", arg("s"), arg("node"), i(0)), "Variable.")
    b.do("variable_in_scope", arg("s"), arg("node"), variable)
    value = b.local("new_value", call(
        "expression", arg("s"), call("child", arg("s"), arg("node"), i(1)), arg("parameters"), arg("out"),
        arg("function"), i(0)), "Value.")
    require(b, equal(slot(TYPE), call("type_of", arg("s"), variable)), arg("node"),
            "the value has an incompatible type")
    puts(b, arg("out"), "    ")
    b.do("named", arg("out"), t("local_"), variable)
    puts(b, arg("out"), " = ")
    b.do("append", arg("out"), value)
    puts(b, arg("out"), ";\n")
    use(b, variable)
    b.give(i(0))

    b = p.function("block", "Compile the statements of a block.",
                   (STATE, NODE, *CONTEXT, ("body", INT, "Whether this is the body of a function."),
                    ("keep", INT, "Whether variables declared here stay in scope.")))
    require(b, less(arg("depth"), i(101)), arg("node"), "block nesting exceeds the limit of 100")
    count = b.local("statement_count", call("list_shape", arg("s"), arg("node"), i(int(K.BLOCK))), "Count.")
    body, _ = b.when(arg("body"))
    require(body, less(i(0), count), arg("node"), "the function body is empty")
    last = body.local("last", call("child", arg("s"), arg("node"), sub(count, i(1))), "Last statement.")
    body.do("shape", arg("s"), last, i(int(K.FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    require(body, equal(call("child", arg("s"), last, i(0)), arg("ghost")), arg("node"),
            "the block must end with its function's return")
    kept = b.local("kept", call("size", slot(LOCALS)), "Variables in scope before the block.")
    at = b.local("statement_at", i(0), "Statement being compiled.")
    loop = b.loop(less(at, count))
    loop.do("statement", arg("s"), call("child", arg("s"), arg("node"), at), *context())
    loop.assign(at, add(at, i(1)))
    leave, _ = b.when(not_(arg("keep")))
    leave.do("truncate", slot(LOCALS), kept)
    b.give(i(0))

    b = p.function("control_argument", "Check an argument of a control statement and return its value node.",
                   (STATE, ("list", INT, "Argument list."), ("index", INT, "Position of the argument."),
                    ("definition", INT, "Definition the argument must refer to.")),
                   result_intention="Value node.")
    b.do("shape", arg("s"), arg("definition"), i(int(K.ARGUMENT_DEFINITION)), i(0), i(0), i(0))
    argument = b.local("control", call("child", arg("s"), arg("list"), arg("index")), "Argument.")
    b.do("shape", arg("s"), argument, i(int(K.ARGUMENT)), i(REFERENCE), i(CONTAINMENT), i(0))
    require(b, equal(call("child", arg("s"), argument, i(0)), arg("definition")), argument,
            "the argument refers to the wrong definition")
    b.give(call("child", arg("s"), argument, i(1)))

    b = p.function("control_list", "Check a control built-in and the number of arguments of its call.",
                   (STATE, TARGET, GIVEN, ("count", INT, "Expected number of arguments.")))
    b.do("shape", arg("s"), arg("target"), i(int(K.BUILTIN_FUNCTION)), i(0), i(0), i(0))
    require(b, equal(call("list_shape", arg("s"), arg("given"), i(int(K.ARGUMENT_LIST))), arg("count")),
            arg("given"), "incorrect argument count")
    b.give(i(0))

    def arguments(b, target, names):
        b.do("control_list", arg("s"), arg("target"), arg("given"), i(len(names)))
        return [b.local(f"{target}_{position}", call(
            "control_argument", arg("s"), arg("given"), i(position), i(BUILTINS[name])), "Argument value node.")
            for position, name in enumerate(names)]

    def nested(b, node, keep=0):
        b.do("block", arg("s"), node, *context(add(arg("depth"), i(1))), i(0), i(keep))

    control = (STATE, TARGET, GIVEN, *CONTEXT)

    b = p.function("control_if", "Compile an if statement.", control)
    condition, then, otherwise = arguments(b, "if", (
        "if_condition_argument", "if_then_argument", "if_else_argument"))
    value = b.local("if_value", call(
        "expression", arg("s"), condition, arg("parameters"), arg("out"), arg("function"), i(0)), "Condition.")
    require(b, equal(slot(TYPE), i(INT64_TYPE)), condition, "the condition must be int64")
    puts(b, arg("out"), "    if (")
    b.do("append", arg("out"), value)
    puts(b, arg("out"), " != 0) {\n")
    nested(b, then)
    puts(b, arg("out"), "    } else {\n")
    nested(b, otherwise)
    puts(b, arg("out"), "    }\n")
    b.give(i(0))

    b = p.function("loop_ghost", "Check the break or continue function of a loop.",
                   (STATE, NODE, ("other", INT, "The other function of the loop."), GHOST))
    require(b, both(not_(equal(arg("node"), arg("other"))), not_(equal(arg("node"), arg("ghost")))),
            arg("node"), "loop functions must be distinct")
    require(b, both(not_(equal(arg("node"), slot(BREAK_GHOST))), not_(equal(arg("node"), slot(CONTINUE_GHOST)))),
            arg("node"), "loop functions must be distinct")
    b.do("shape", arg("s"), arg("node"), i(int(K.GHOST_FUNCTION)), i(CONTAINMENT), i(0), i(0))
    taken = b.local("loop_parameters", call(
        "prototype", arg("s"), call("child", arg("s"), arg("node"), i(0)), i(0)), "Arguments.")
    require(b, equal(call("edge_count", arg("s"), taken), i(0)), arg("node"), "unsupported signature")
    b.give(i(0))

    b = p.function("loop_condition", "Compile the condition that ends a loop.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION))
    value = b.local("loop_value", call(
        "expression", arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"), i(0)),
        "Condition.")
    require(b, equal(slot(TYPE), i(INT64_TYPE)), arg("node"), "the condition must be int64")
    puts(b, arg("out"), "    if (")
    b.do("append", arg("out"), value)
    puts(b, arg("out"), " == 0) break;\n")
    b.give(i(0))

    def labels(b, text, loop_number):
        template(b, arg("out"), text, n=lambda block, out: number(block, out, loop_number))

    def enter_loop(b, broken, continued, loop_number):
        changed = (BREAK_GHOST, CONTINUE_GHOST, LOOP_NUMBER, LOOP_DEPTH)
        saved = [b.local(f"saved_{index}", slot(index), "Value for the enclosing loop.") for index in changed]
        for index, value in zip(changed, (broken, continued, loop_number, slot(FRAME_DEPTH))):
            set_slot(b, index, value)
        return saved

    def leave_loop(b, saved):
        for index, value in zip((BREAK_GHOST, CONTINUE_GHOST, LOOP_NUMBER, LOOP_DEPTH), saved):
            set_slot(b, index, value)

    head = "    if (0) goto loop_continue_{n};\n    if (0) goto loop_break_{n};\n    for (;;) {\n"

    b = p.function("control_while", "Compile a while loop.", control)
    condition, body, broken, continued = arguments(b, "while", (
        "while_condition_argument", "while_body_argument", "while_break_argument",
        "while_continue_argument"))
    b.do("loop_ghost", arg("s"), broken, continued, arg("ghost"))
    b.do("loop_ghost", arg("s"), continued, broken, arg("ghost"))
    loop_number = b.local("while_number", call("new_temporary", arg("s")), "Number of the loop.")
    labels(b, head + "    loop_continue_{n}: ;\n", loop_number)
    b.do("loop_condition", arg("s"), condition, arg("parameters"), arg("out"), arg("function"))
    saved = enter_loop(b, broken, continued, loop_number)
    nested(b, body)
    leave_loop(b, saved)
    labels(b, "    }\n    loop_break_{n}: ;\n", loop_number)
    b.give(i(0))

    b = p.function("control_for", "Compile a for loop.", control)
    before, after, condition, body, broken, continued = arguments(b, "for", (
        "for_before_argument", "for_after_argument", "for_condition_argument", "for_body_argument",
        "for_break_argument", "for_continue_argument"))
    b.do("loop_ghost", arg("s"), broken, continued, arg("ghost"))
    b.do("loop_ghost", arg("s"), continued, broken, arg("ghost"))
    loop_number = b.local("for_number", call("new_temporary", arg("s")), "Number of the loop.")
    puts(b, arg("out"), "    {\n")
    kept = b.local("for_kept", call("size", slot(LOCALS)), "Variables in scope before the loop.")
    nested(b, before, keep=1)
    labels(b, head, loop_number)
    b.do("loop_condition", arg("s"), condition, arg("parameters"), arg("out"), arg("function"))
    saved = enter_loop(b, broken, continued, loop_number)
    nested(b, body)
    set_slot(b, BREAK_GHOST, i(0))
    set_slot(b, CONTINUE_GHOST, i(0))
    labels(b, "    loop_continue_{n}: ;\n", loop_number)
    nested(b, after)
    leave_loop(b, saved)
    labels(b, "    }\n    loop_break_{n}: ;\n    }\n", loop_number)
    b.do("truncate", slot(LOCALS), kept)
    b.give(i(0))

    def enter_frame(b, kind, number_):
        saved = [b.local(f"outer_{index}", slot(index), "Value for the enclosing cleanup.")
                 for index in FRAME_SLOTS]
        actions = b.local("frame_actions", call("vector", i(0)), "Transfers that go through the frame.")
        for index, value in zip(FRAME_SLOTS, (actions, add(slot(FRAME_DEPTH), i(1)), i(kind), number_)):
            set_slot(b, index, value)
        return saved, actions

    def leave_frame(b, saved):
        for index, value in zip(FRAME_SLOTS, saved):
            set_slot(b, index, value)

    def outer_label(b):
        return (b.local("around_kind", slot(LABEL_KIND), "Error label kind around the statement."),
                b.local("around_number", slot(LABEL_NUMBER), "Error label number around the statement."))

    def numbered(b, text, frame_number):
        template(b, arg("out"), text, n=lambda block, out: number(block, out, frame_number))

    def final_block(b, node, failed, frame_number):
        b.do("send_errors", arg("s"), i(failed), frame_number)
        cleaning = b.local("was_cleaning", slot(IN_CLEANUP), "Whether already in a final block.")
        set_slot(b, IN_CLEANUP, i(1))
        nested(b, node)
        set_slot(b, IN_CLEANUP, cleaning)

    b = p.function("control_scope", "Compile a block with a cleanup that always runs.", control)
    body, final = arguments(b, "scope", ("scoped_body_argument", "scoped_finally_argument"))
    n = b.local("scope_number", call("new_temporary", arg("s")), "Number of the scope.")
    around_kind, around_number = outer_label(b)
    saved, actions = enter_frame(b, 0, n)
    numbered(b, "    {\n    int64_t scope_previous_error_{n} = 0; int scope_flow_{n} = 0;\n"
                "    if (0) goto scope_body_error_{n};\n    if (0) goto scope_finish_{n};\n"
                "    if (0) goto scope_cleanup_error_{n};\n    {\n", n)
    b.do("send_errors", arg("s"), i(BODY_ERROR), n)
    nested(b, body)
    leave_frame(b, saved)
    numbered(b, "    }\n    goto scope_finish_{n};\n    scope_body_error_{n}: ;\n"
                "    scope_previous_error_{n} = gubid_error; gubid_error = 0;\n"
                "    scope_finish_{n}: ;\n    {\n", n)
    final_block(b, final, CLEANUP_ERROR, n)
    b.do("send_errors", arg("s"), around_kind, around_number)
    b.do("frame_end", arg("s"), arg("out"), i(0), n, actions, i(CLEANUP_ERROR))
    b.give(i(0))

    b = p.function("control_try", "Compile a try statement with its handlers and final block.", control)
    body, catches, final = arguments(b, "try", (
        "try_body_argument", "try_catches_argument", "try_finally_argument"))
    count = b.local("clause_count", call("list_shape", arg("s"), catches, i(int(K.CATCH_LIST))), "Clauses.")
    require(b, count, catches, "try requires at least one catch clause")
    n = b.local("statement_number", call("new_temporary", arg("s")), "Number of the try.")
    around_kind, around_number = outer_label(b)
    saved, actions = enter_frame(b, 1, n)
    numbered(b, "    {\n    int64_t statement_previous_error_{n} = 0; int statement_flow_{n} = 0;\n"
                "    if (0) goto statement_catch_{n};\n    if (0) goto statement_catch_error_{n};\n"
                "    if (0) goto statement_finish_{n};\n    if (0) goto statement_finally_error_{n};\n"
                "    {\n", n)
    b.do("send_errors", arg("s"), i(STATEMENT_CATCH), n)
    nested(b, body)
    numbered(b, "    }\n    goto statement_finish_{n};\n    statement_catch_{n}: ;\n", n)
    set_slot(b, USES_CATCH, i(1))
    at = b.local("handler_at", i(0), "Clause being compiled.")
    loop = b.loop(less(at, count))
    clause = loop.local("statement_clause", call("child", arg("s"), catches, at), "Catch clause.")
    loop.do("shape", arg("s"), clause, i(int(K.CATCH)), i(REFERENCE), i(CONTAINMENT), i(0))
    caught = loop.local("caught_type", call("child", arg("s"), clause, i(0)), "Caught exception type.")
    handler = loop.local("handler_block", call("child", arg("s"), clause, i(1)), "Handler block.")
    loop.do("exception_type", arg("s"), caught, i(0))
    puts(loop, arg("out"), "    if (gubid_is_a(gubid_error, INT64_C(")
    number(loop, arg("out"), caught)
    puts(loop, arg("out"), "))) {\n    gubid_error = 0;\n    {\n")
    loop.do("send_errors", arg("s"), i(STATEMENT_CATCH_ERROR), n)
    nested(loop, handler)
    numbered(loop, "    }\n    goto statement_finish_{n};\n    }\n", n)
    loop.assign(at, add(at, i(1)))
    numbered(b, "    statement_catch_error_{n}: ;\n"
                "    statement_previous_error_{n} = gubid_error; gubid_error = 0;\n"
                "    statement_finish_{n}: ;\n    {\n", n)
    leave_frame(b, saved)
    final_block(b, final, STATEMENT_FINALLY_ERROR, n)
    b.do("send_errors", arg("s"), around_kind, around_number)
    b.do("frame_end", arg("s"), arg("out"), i(1), n, actions, i(STATEMENT_FINALLY_ERROR))
    b.give(i(0))

    b = p.function("statement", "Compile one statement.", (STATE, NODE, *CONTEXT))
    kind = b.local("statement_kind", call("kind_of", arg("s"), arg("node")), "Node kind.")
    for name, node_kind in (("declare", K.VARIABLE_DEFINITION), ("assign", K.VARIABLE_ASSIGNMENT)):
        chosen, _ = b.when(equal(kind, i(int(node_kind))))
        chosen.do(name, arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"))
        chosen.give(i(0))
    needs, _ = b.when(either(equal(kind, i(int(K.REQUIRE))), equal(kind, i(int(K.CHECKED_FUNCTION_CALL)))))
    checked = needs.local("checked", call(
        "expression", arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"), i(0)), "Value.")
    puts(needs, arg("out"), "    (void)(")
    needs.do("append", arg("out"), checked)
    puts(needs, arg("out"), ");\n")
    needs.give(i(0))
    require(b, equal(kind, i(int(K.FUNCTION_CALL))), arg("node"), "this statement is not supported yet")
    b.do("shape", arg("s"), arg("node"), i(int(K.FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    target = b.local("target", call("child", arg("s"), arg("node"), i(0)), "Called function.")
    given = b.local("statement_arguments", call("child", arg("s"), arg("node"), i(1)), "Argument list.")

    gives, _ = b.when(equal(target, arg("ghost")))
    require(gives, not_(slot(IN_CLEANUP)), arg("node"), "a final block cannot return or leave a loop")
    amount = gives.local("result_amount", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(gives, equal(amount, i(1)), given, "incorrect argument count")
    value = gives.local("result", call(
        "argument_value", arg("s"), call("child", arg("s"), given, i(0)), arg("returned"),
        arg("parameters"), arg("out"), arg("function"), i(0)), "Returned value.")
    puts(gives, arg("out"), "    *result = ")
    gives.do("append", arg("out"), value)
    puts(gives, arg("out"), ";\n")
    gives.do("transfer", arg("s"), arg("out"), i(0), i(0))
    gives.give(i(0))

    jumps, _ = b.when(either(equal(target, slot(BREAK_GHOST)), equal(target, slot(CONTINUE_GHOST))))
    require(jumps, not_(slot(IN_CLEANUP)), arg("node"), "a final block cannot return or leave a loop")
    amount = jumps.local("jump_amount", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(jumps, equal(amount, i(0)), given, "incorrect argument count")
    continuing = jumps.local("continuing", not_(equal(target, slot(BREAK_GHOST))), "Whether it continues.")
    jumps.do("transfer", arg("s"), arg("out"), add(add(mul(slot(LOOP_NUMBER), i(2)), i(1)), continuing),
             slot(LOOP_DEPTH))
    jumps.give(i(0))

    require(b, not_(equal(call("kind_of", arg("s"), target), i(int(K.GHOST_FUNCTION)))), target,
            "the control function is out of scope")
    for name, function in (("if_then_else", "control_if"), ("while_loop", "control_while"),
                           ("for_loop", "control_for"), ("scoped_cleanup", "control_scope"),
                           ("try_statement", "control_try")):
        chosen, _ = b.when(equal(target, i(BUILTINS[name])))
        chosen.do(function, arg("s"), target, given, *context())
        chosen.give(i(0))
    evaluated = b.local("evaluated", call(
        "expression", arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"), i(0)), "Value.")
    puts(b, arg("out"), "    (void)(")
    b.do("append", arg("out"), evaluated)
    puts(b, arg("out"), ");\n")
    b.give(i(0))


def function_functions(p):
    b = p.function("signature", "Write the C declaration of a function, without a terminator.",
                   (STATE, OUT, FUNCTION))
    puts(b, arg("out"), "static int64_t gubid_fn_")
    number(b, arg("out"), arg("function"))
    puts(b, arg("out"), "(")
    definitions = b.local("signature_parameters", call("parameter_list", arg("s"), arg("function")),
                          "Definitions.")
    count = b.local("signature_count", call("edge_count", arg("s"), definitions), "Number of arguments.")
    at = b.local("declared_at", i(0), "Argument being declared.")
    loop = b.loop(less(at, count))
    loop.do("type_name", arg("out"), call("type_of", arg("s"), call("child", arg("s"), definitions, at)))
    puts(loop, arg("out"), " p")
    number(loop, arg("out"), at)
    puts(loop, arg("out"), ", ")
    loop.assign(at, add(at, i(1)))
    b.do("type_name", arg("out"), call(
        "result_type", arg("s"), call("child", arg("s"), arg("function"), i(0))))
    puts(b, arg("out"), " *result)")
    b.give(i(0))

    b = p.function("compile_function", "Compile a function and the functions it calls, once.",
                   (STATE, NODE))
    functions = b.local("functions", slot(FUNCTIONS), "Compiled function IDs, sorted.")
    at = b.local("function_at", call("lower_bound", functions, arg("node")), "Index of the function.")
    present, _ = b.when(less(at, call("size", functions)))
    known, _ = present.when(equal(call("item", functions, at), arg("node")))
    known.give(i(0))
    nesting = b.local("nesting", slot(NESTING), "Functions being compiled.")
    require(b, less(nesting, i(NESTING_LIMIT)), arg("node"), "function call nesting exceeds the limit of 100")
    set_slot(b, NESTING, add(nesting, i(1)))
    b.do("shape", arg("s"), arg("node"), i(int(K.FUNCTION_DEFINITION)), i(CONTAINMENT), i(CONTAINMENT),
         i(CONTAINMENT))
    prototype = b.local("own_prototype", call("child", arg("s"), arg("node"), i(0)), "Prototype.")
    block = b.local("body_block", call("child", arg("s"), arg("node"), i(1)), "Body.")
    ghost = b.local("return_ghost", call("child", arg("s"), arg("node"), i(2)), "Return function.")
    parameters = b.local("own_parameters", call("prototype", arg("s"), prototype, i(1)), "Definitions.")
    count = b.local("own_count", call("edge_count", arg("s"), parameters), "Number of arguments.")
    b.do("shape", arg("s"), ghost, i(int(K.GHOST_FUNCTION)), i(CONTAINMENT), i(0), i(0))
    returns = b.local("return_parameters", call(
        "prototype", arg("s"), call("child", arg("s"), ghost, i(0)), i(0)), "Return arguments.")
    require(b, equal(call("edge_count", arg("s"), returns), i(1)), ghost, "unsupported signature")
    returned = b.local("return_argument", call("child", arg("s"), returns, i(0)), "Returned definition.")
    require(b, less(i(RESERVED_NODE_ID_MAX), returned), returned,
            "the return function must have its own argument definition")
    require(b, equal(call("type_of", arg("s"), returned),
                     call("result_type", arg("s"), prototype)), returned,
            "the return function has an incompatible type")

    out = b.local("body", call("text_buffer"), "C text of the function.")
    b.do("insert", functions, at, arg("node"))
    b.do("insert", slot(BODIES), at, out)
    saved = [b.local(f"caller_{index}", slot(index), "Value for the function being compiled before.")
             for index in OWN_SLOTS]
    for index in OWN_SLOTS:
        set_slot(b, index, call("vector", i(0)) if index in (LOCALS, DECLARED) else i(0))
    b.do("send_errors", arg("s"), i(FUNCTION_ERROR), arg("node"))
    b.do("signature", arg("s"), out, arg("node"))
    puts(b, out, " {\n    int64_t gubid_error = 0; if (0) goto function_error_")
    number(b, out, arg("node"))
    puts(b, out, ";\n")
    unused = b.local("unused", i(0), "Argument being marked as used.")
    loop = b.loop(less(unused, count))
    puts(loop, out, "    (void)p")
    number(loop, out, unused)
    puts(loop, out, ";\n")
    loop.assign(unused, add(unused, i(1)))
    b.do("block", arg("s"), block, parameters, out, arg("node"), ghost, returned, i(0), i(1), i(0))
    puts(b, out, "    function_error_")
    number(b, out, arg("node"))
    puts(b, out, ": return gubid_error;\n}\n")
    b.do("release", slot(LOCALS))
    b.do("release", slot(DECLARED))
    for index, value in zip(OWN_SLOTS, saved):
        set_slot(b, index, value)
    set_slot(b, NESTING, nesting)
    b.give(i(0))


def program_functions(p):
    b = p.function("imports", "Return whether a function of a library is used.",
                   (STATE, ("library", INT, "Library ID.")))
    externs = b.local("used_imports", slot(EXTERNS), "Keys of the imports used, sorted.")
    first = b.local("library_key", mul(arg("library"), i(1000)), "Smallest key of the library.")
    at = b.local("library_at", call("lower_bound", externs, first), "Index of the first import of it.")
    used = b.local("library_used", i(0), "Whether it is used.")
    present, _ = b.when(less(at, call("size", externs)))
    present.assign(used, less(call("item", externs, at), add(first, i(1000))))
    b.give(used)

    b = p.function("cleanups", "Write the calls that release the resources of the standard libraries.",
                   (STATE, OUT, ("indent", TEXT, "Indentation.")))
    for library, name in CLEANUPS.items():
        chosen, _ = b.when(call("imports", arg("s"), i(library)))
        chosen.do("put", arg("out"), call("bytes_of", arg("indent")))
        puts(chosen, arg("out"), f"gubid_{name}_cleanup();\n")
    b.give(i(0))

    b = p.function("translation_unit", "Assemble the C program from the compiled functions.",
                   (STATE, ("entry", INT, "Entry function.")), result_intention="Text buffer.")
    out = b.local("unit", call("text_buffer"), "C text.")
    puts(b, out, "#include <stdint.h>\n#include <stddef.h>\n#include <inttypes.h>\n#include <stdio.h>\n"
                 "typedef struct { const unsigned char *data; size_t length; } gubid_text;\n"
                 "typedef struct { const unsigned char *data; size_t length; } gubid_bytes;\n")
    aggregates = b.local("aggregates", slot(AGGREGATES), "Aggregate types, fields before their users.")
    declared_type = b.local("aggregate_at", i(0), "Type being declared.")
    loop = b.loop(less(declared_type, call("size", aggregates)))
    type_id = loop.local("aggregate", call("item", aggregates, declared_type), "Aggregate type.")
    puts(loop, out, "typedef struct { ")
    count = loop.local("member_count", call("edge_count", arg("s"), type_id), "Number of fields.")
    empty, _ = loop.when(equal(count, i(0)))
    puts(empty, out, "unsigned char _empty;")
    member = loop.local("member_at", i(0), "Field being declared.")
    fields = loop.loop(less(member, count))
    between, _ = fields.when(member)
    puts(between, out, " ")
    fields.do("type_name", out, call("child", arg("s"), type_id, member))
    puts(fields, out, " f")
    number(fields, out, member)
    puts(fields, out, ";")
    fields.assign(member, add(member, i(1)))
    puts(loop, out, " } gubid_aggregate_")
    number(loop, out, type_id)
    puts(loop, out, ";\n")
    loop.assign(declared_type, add(declared_type, i(1)))
    for position, name in enumerate(HELPERS):
        helper, _ = b.when(slot(USES + position))
        puts(helper, out, HELPER_SOURCES[name])
    catching, _ = b.when(slot(USES_CATCH))
    puts(catching, out, "static int gubid_is_a(int64_t value, int64_t expected) {\n    if (value == 1) value = "
                        f"INT64_C({BUILTINS['overflow_exception']});\n"
                        "    while (value) {\n        if (value == expected) return 1;\n"
                        "        switch (value) {\n")
    children = catching.local("matched", slot(PARENTS), "Exception types, sorted.")
    child = catching.local("case_at", i(0), "Case being written.")
    loop = catching.loop(less(child, call("size", children)))
    puts(loop, out, "        case INT64_C(")
    number(loop, out, call("item", children, child))
    puts(loop, out, "): value = INT64_C(")
    number(loop, out, call("item", slot(PARENT_VALUES), child))
    puts(loop, out, "); break;\n")
    loop.assign(child, add(child, i(1)))
    puts(catching, out, "        default: return 0;\n        }\n    }\n    return 0;\n}\n")
    puts(b, out, "\n")
    lines = b.local("extern_lines", slot(EXTERN_LINES), "Declarations of the external functions.")
    declared = b.local("extern_at", i(0), "Declaration being written.")
    loop = b.loop(less(declared, call("size", lines)))
    loop.do("append", out, call("item", lines, declared))
    loop.assign(declared, add(declared, i(1)))
    for library, name in CLEANUPS.items():
        chosen, _ = b.when(call("imports", arg("s"), i(library)))
        puts(chosen, out, f"extern void gubid_{name}_cleanup(void);\n")
    functions = b.local("unit_functions", slot(FUNCTIONS), "Function IDs, sorted.")
    count = b.local("unit_count", call("size", functions), "Number of functions.")
    at = b.local("unit_at", i(0), "Prototype being written.")
    loop = b.loop(less(at, count))
    loop.do("signature", arg("s"), out, call("item", functions, at))
    puts(loop, out, ";\n")
    loop.assign(at, add(at, i(1)))
    puts(b, out, "\n")
    body = b.local("body_at", i(0), "Function being written.")
    loop = b.loop(less(body, count))
    between, _ = loop.when(body)
    puts(between, out, "\n")
    loop.do("append", out, call("item", slot(BODIES), body))
    loop.assign(body, add(body, i(1)))
    puts(b, out, "\nint main(void) {\n    int64_t result;\n    int64_t error = gubid_fn_")
    number(b, out, arg("entry"))
    puts(b, out, "(&result);\n    if (error) {\n        if (error == 1 || error == INT64_C(")
    number(b, out, i(BUILTINS["overflow_exception"]))
    puts(b, out, "))\n            fputs(\"GUBID error: int64 overflow\\n\", stderr);\n"
                 "        else fprintf(stderr, \"GUBID error: exception %\" PRId64 \"\\n\", error);\n")
    b.do("cleanups", arg("s"), out, t("        "))
    puts(b, out, "        /* gubid dependency cleanup */\n        return 1;\n    }\n")
    # A program that imports the process library writes its own output;
    # its result is the exit status instead of being printed.
    command, plain = b.when(call("imports", arg("s"), i(PROCESS_LIBRARY)))
    puts(command, out, "    if (result < 0 || result > 255) {\n"
                       "        fprintf(stderr, \"GUBID error: exit status %\" PRId64 "
                       "\" is outside 0..255\\n\", result);\n"
                       "        result = 1;\n    }\n")
    puts(plain, out, "    printf(\"%\" PRId64 \"\\n\", result);\n")
    b.do("cleanups", arg("s"), out, t("    "))
    puts(b, out, "    /* gubid dependency cleanup */\n")
    command, plain = b.when(call("imports", arg("s"), i(PROCESS_LIBRARY)))
    puts(command, out, "    return (int)result;\n}\n")
    puts(plain, out, "    return 0;\n}\n")
    b.give(out)


def _functions(p):
    """Author the functions of the compiler; `main` is the entry."""
    shared_functions(p)
    text_functions(p)
    tree_functions(p)
    declaration_functions(p)
    operator_functions(p)
    expression_functions(p)
    aggregate_functions(p)
    exception_functions(p)
    cleanup_functions(p)
    statement_functions(p)
    function_functions(p)
    program_functions(p)

    b = p.function("main", "Compile a GUBID database directory to a new C file.",
                   result_intention="Exit status.")
    wrong, _ = b.when(not_(equal(call("count"), i(2))))
    wrong.do("error", t("usage: compiler DIRECTORY OUTPUT.c\n"))
    wrong.give(i(2))
    session, record = open_session(b, "the compiler")
    s = b.local("state_buffer", call("allocate", i(8 * SLOTS)), "State of the compiler.")
    b.do("store_word", s, i(8 * SESSION), session)
    b.do("store_word", s, i(8 * RECORD), record)
    for index in (SOURCES, TARGETS, KINDS, POSITIONS, FUNCTIONS, BODIES, EXTERNS, EXTERN_LINES, PARENTS,
                  PARENT_VALUES, AGGREGATES, KNOWN_AGGREGATES, KNOWN_SIZES):
        b.do("store_word", s, i(8 * index), call("vector", i(0)))
    for child, parent in EXCEPTION_PARENTS:
        b.do("push", call("word", s, i(8 * PARENTS)), i(child))
        b.do("push", call("word", s, i(8 * PARENT_VALUES)), i(parent))

    size = b.local("metadata_length", call("load", session, record, i(1), i(1)), "Metadata length.")
    require(b, less(i(0), size), i(0), "the database has no metadata")
    require(b, both(call("byte", record, i(9)), less(i(11), call("word", record, i(24)))), i(0),
            "language registry versions below 12 are not supported")
    require(b, call("byte", record, i(8)), i(0), "the program has no entry function")
    entry = b.local("entry_function", call("word", record, i(16)), "Entry function.")
    exported = b.local("exported", call("first_key_after", session, i(6), i(0)), "An exported node, or 0.")
    library, _ = b.when(exported)
    refuse(library, exported, "libraries are not supported yet")

    for table in (3, 8, 9):
        key = b.local("edge_key", call("first_key_after", session, i(table), i(0)), "Edge record.")
        loop = b.loop(key)
        loop.do("load_edge", s, i(table), key)
        loop.assign(key, call("first_key_after", session, i(table), key))

    b.do("compile_function", s, entry)
    require(b, equal(call("edge_count", s, call("parameter_list", s, entry)), i(0)), entry,
            "the entry function must take no arguments")
    require(b, equal(call("result_type", s, call("child", s, entry, i(0))), i(INT64_TYPE)), entry,
            "the entry function must return int64")
    unit = b.local("program", call("translation_unit", s, entry), "C text.")
    target = b.local("output_file", call("open_file", call("argument", i(1)), i(2)), "New C file.")
    b.do("write_range", target, i(0), unit, i(8), call("word", unit, i(0)))
    b.do("close", target)
    b.give(i(0))


PROGRAM = {"libraries": LIBRARIES, "functions": _functions, "standard": COMPILER_STANDARD,
           "imported": COMPILER_IMPORTED}

if __name__ == "__main__":
    write(OUTPUT, **PROGRAM)
