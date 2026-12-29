#!/usr/bin/env python3
"""Author the compiler written in GUBID.

The compiler reads the stored trees of a database directory and writes C that is
byte for byte what gubid/compiler.py writes. What it cannot compile yet is
refused with the node ID, before the output file is created. It is authored with
graph-apply operations and written to gubid/data/tools/compiler.json.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gubid.spec import BUILTINS, RESERVED_NODE_ID_MAX, NodeKind as K
from scripts.generate_inspector import (
    BYTES, IMPORTED, INT, STANDARD, TEXT, add, arg, call, equal, i, less, open_session,
    shared_functions, sub, t, write)

OUTPUT = Path(__file__).resolve().parents[1] / "gubid" / "data" / "tools" / "compiler.json"
LIBRARIES = (7, 11, 18, 81, 82)

COMPILER_STANDARD = {
    **STANDARD,
    "close": (6, 2, 1), "copy_range": (6, 15, 5), "write_range": (6, 19, 5), "copy_bytes": (6, 20, 3),
}
COMPILER_IMPORTED = {
    **IMPORTED,
    "vector": (7, 1), "size": (7, 2), "item": (7, 3), "insert": (7, 12), "lower_bound": (7, 21),
}

# Slots of the state buffer shared by all functions of the compiler.
(SESSION, RECORD, SOURCES, TARGETS, KINDS, POSITIONS, FUNCTIONS, BODIES, COUNTS,
 TEMPORARIES, USES_ADD, NESTING) = range(12)

CONTAINMENT, REFERENCE = 1, 2
INT64_TYPE = BUILTINS["int64_type"]
NESTING_LIMIT = 100

STATE = ("s", INT, "State buffer of the compiler.")
NODE = ("node", INT, "Node ID.")
PARAMETERS = ("parameters", INT, "Argument definition list of the current function.")
OUT = ("out", INT, "Text buffer receiving the lines of the current function.")
FUNCTION = ("function", INT, "Node ID of the current function.")
DEPTH = ("depth", INT, "Nesting depth of the expression.")


def slot(index):
    return call("word", arg("s"), i(8 * index))


def set_slot(b, index, value):
    b.do("store_word", arg("s"), i(8 * index), value)


def puts(b, buffer, text):
    b.do("put", buffer, call("bytes_of", t(text)))


def number(b, buffer, value):
    b.do("put", buffer, call("bytes_of", call("format", value)))


def refuse(b, node, reason):
    b.do("refuse", node, t(reason))


def require(b, condition, node, reason):
    """Refuse the node unless the condition holds."""
    _, otherwise = b.when(condition)
    refuse(otherwise, node, reason)


def both(first, second):
    return {"and": [first, second]}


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
    b = p.function("int64_definition", "Check an argument or return definition of type int64.",
                   (STATE, NODE, ("kind", INT, "Expected node kind.")))
    b.do("shape", arg("s"), arg("node"), arg("kind"), i(REFERENCE), i(0), i(0))
    require(b, equal(call("child", arg("s"), arg("node"), i(0)), i(INT64_TYPE)), arg("node"),
            "only int64 values are supported yet")
    b.do("shape", arg("s"), i(INT64_TYPE), i(int(K.BUILTIN_TYPE)), i(0), i(0), i(0))
    b.give(i(0))

    b = p.function("definitions", "Check a list of definitions and return how many it holds.",
                   (STATE, NODE, ("list_kind", INT, "Kind of the list node."),
                    ("item_kind", INT, "Kind of the definitions.")),
                   result_intention="Number of definitions.")
    count = b.local("defined", call("list_shape", arg("s"), arg("node"), arg("list_kind")), "Definitions.")
    at = b.local("defined_at", i(0), "Definition being checked.")
    loop = b.loop(less(at, count))
    definition = loop.local("definition", call("child", arg("s"), arg("node"), at), "Definition node.")
    loop.do("int64_definition", arg("s"), definition, arg("item_kind"))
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
    b.give(out)

    b = p.function("argument_value", "Compile an argument node that must refer to a definition.",
                   (STATE, NODE, ("definition", INT, "Definition the argument must refer to."),
                    PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer with the value.")
    b.do("shape", arg("s"), arg("node"), i(int(K.ARGUMENT)), i(REFERENCE), i(CONTAINMENT), i(0))
    require(b, equal(call("child", arg("s"), arg("node"), i(0)), arg("definition")), arg("node"),
            "the argument refers to the wrong definition")
    b.give(call("expression", arg("s"), call("child", arg("s"), arg("node"), i(1)), arg("parameters"),
                arg("out"), arg("function"), arg("depth")))

    b = p.function("call_value", "Compile a call: write its lines and return the temporary holding the result.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer.")
    b.do("shape", arg("s"), arg("node"), i(int(K.FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    target = b.local("callee", call("child", arg("s"), arg("node"), i(0)), "Called function.")
    given = b.local("given", call("child", arg("s"), arg("node"), i(1)), "Argument list.")
    text = b.local("call_text", call("text_buffer"), "C text of the call, up to the result pointer.")
    addition, user = b.when(equal(target, i(BUILTINS["add_int64"])))

    addition.do("shape", arg("s"), target, i(int(K.BUILTIN_FUNCTION)), i(0), i(0), i(0))
    sides = (BUILTINS["add_left_argument"], BUILTINS["add_right_argument"])
    for definition in sides:
        addition.do("int64_definition", arg("s"), i(definition), i(int(K.ARGUMENT_DEFINITION)))
    count = addition.local("add_count", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(addition, equal(count, i(2)), given, "incorrect argument count")
    puts(addition, text, "gubid_add(")
    for index, definition in enumerate(sides):
        addition.do("append", text, call(
            "argument_value", arg("s"), call("child", arg("s"), given, i(index)), i(definition),
            arg("parameters"), arg("out"), arg("function"), arg("depth")))
        puts(addition, text, ", ")
    set_slot(addition, USES_ADD, i(1))

    require(user, equal(call("kind_of", arg("s"), target), i(int(K.FUNCTION_DEFINITION))), target,
            "calls of this function are not supported yet")
    user.do("compile_function", arg("s"), target)
    definitions = user.local("target_parameters", call(
        "prototype", arg("s"), call("child", arg("s"), target, i(0)), i(1)), "Definitions of the callee.")
    total = user.local("argument_count", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(user, equal(total, call("edge_count", arg("s"), definitions)), given, "incorrect argument count")
    puts(user, text, "gubid_fn_")
    number(user, text, target)
    puts(user, text, "(")
    at = user.local("argument_at", i(0), "Argument being compiled.")
    loop = user.loop(less(at, total))
    loop.do("append", text, call(
        "argument_value", arg("s"), call("child", arg("s"), given, at), call("child", arg("s"), definitions, at),
        arg("parameters"), arg("out"), arg("function"), arg("depth")))
    puts(loop, text, ", ")
    loop.assign(at, add(at, i(1)))

    temporary = b.local("temporary", slot(TEMPORARIES), "Number of the temporary.")
    set_slot(b, TEMPORARIES, add(temporary, i(1)))
    puts(b, arg("out"), "    int64_t v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), ";\n    if ((gubid_error = ")
    b.do("append", arg("out"), text)
    puts(b, arg("out"), "&v")
    number(b, arg("out"), temporary)
    puts(b, arg("out"), "))) goto function_error_")
    number(b, arg("out"), arg("function"))
    puts(b, arg("out"), ";\n")
    result = b.local("result_text", call("text_buffer"), "C text.")
    puts(b, result, "v")
    number(b, result, temporary)
    b.give(result)

    b = p.function("expression", "Compile an expression: write its lines and return its C value.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION, DEPTH), result_intention="Text buffer.")
    require(b, less(arg("depth"), i(101)), arg("node"), "expression nesting exceeds the limit of 100")
    kind = b.local("expression_kind", call("kind_of", arg("s"), arg("node")), "Node kind.")
    literal, _ = b.when(equal(kind, i(int(K.INTEGER_CONSTANT))))
    literal.give(call("constant", arg("s"), arg("node")))
    value, _ = b.when(equal(kind, i(int(K.ARGUMENT_VALUE))))
    value.give(call("parameter", arg("s"), arg("node"), arg("parameters")))
    require(b, equal(kind, i(int(K.FUNCTION_CALL))), arg("node"), "this expression is not supported yet")
    b.give(call("call_value", arg("s"), arg("node"), arg("parameters"), arg("out"), arg("function"),
                add(arg("depth"), i(1))))


def function_functions(p):
    b = p.function("statements", "Compile the body block of a function.",
                   (STATE, NODE, PARAMETERS, OUT, FUNCTION, ("ghost", INT, "Return function."),
                    ("returned", INT, "Argument definition of the return function.")))
    count = b.local("statement_count", call("list_shape", arg("s"), arg("node"), i(int(K.BLOCK))), "Count.")
    require(b, less(i(0), count), arg("node"), "the function body is empty")
    at = b.local("statement_at", i(0), "Statement being compiled.")
    loop = b.loop(less(at, count))
    statement = loop.local("statement", call("child", arg("s"), arg("node"), at), "Statement node.")
    loop.do("shape", arg("s"), statement, i(int(K.FUNCTION_CALL)), i(REFERENCE), i(CONTAINMENT), i(0))
    gives, other = loop.when(equal(call("child", arg("s"), statement, i(0)), arg("ghost")))
    given = gives.local("result_list", call("child", arg("s"), statement, i(1)), "Argument list.")
    amount = gives.local("result_amount", call("list_shape", arg("s"), given, i(int(K.ARGUMENT_LIST))), "Count.")
    require(gives, equal(amount, i(1)), given, "incorrect argument count")
    value = gives.local("result", call(
        "argument_value", arg("s"), call("child", arg("s"), given, i(0)), arg("returned"),
        arg("parameters"), arg("out"), arg("function"), i(0)), "Returned value.")
    puts(gives, arg("out"), "    *result = ")
    gives.do("append", arg("out"), value)
    puts(gives, arg("out"), ";\n    return 0;\n")
    last, _ = other.when(equal(at, sub(count, i(1))))
    refuse(last, arg("node"), "the block must end with its function's return")
    evaluated = other.local("evaluated", call(
        "expression", arg("s"), statement, arg("parameters"), arg("out"), arg("function"), i(0)), "Value.")
    puts(other, arg("out"), "    (void)(")
    other.do("append", arg("out"), evaluated)
    puts(other, arg("out"), ");\n")
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("signature", "Write the C declaration of a function, without a terminator.",
                   (OUT, FUNCTION, ("count", INT, "Number of arguments.")))
    puts(b, arg("out"), "static int64_t gubid_fn_")
    number(b, arg("out"), arg("function"))
    puts(b, arg("out"), "(")
    at = b.local("declared_at", i(0), "Argument being declared.")
    loop = b.loop(less(at, arg("count")))
    puts(loop, arg("out"), "int64_t p")
    number(loop, arg("out"), at)
    puts(loop, arg("out"), ", ")
    loop.assign(at, add(at, i(1)))
    puts(b, arg("out"), "int64_t *result)")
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

    out = b.local("body", call("text_buffer"), "C text of the function.")
    b.do("insert", functions, at, arg("node"))
    b.do("insert", slot(BODIES), at, out)
    b.do("insert", slot(COUNTS), at, count)
    b.do("signature", out, arg("node"), count)
    puts(b, out, " {\n    int64_t gubid_error = 0; if (0) goto function_error_")
    number(b, out, arg("node"))
    puts(b, out, ";\n")
    unused = b.local("unused", i(0), "Argument being marked as used.")
    loop = b.loop(less(unused, count))
    puts(loop, out, "    (void)p")
    number(loop, out, unused)
    puts(loop, out, ";\n")
    loop.assign(unused, add(unused, i(1)))
    b.do("statements", arg("s"), block, parameters, out, arg("node"), ghost, returned)
    puts(b, out, "    function_error_")
    number(b, out, arg("node"))
    puts(b, out, ": return gubid_error;\n}\n")
    set_slot(b, NESTING, nesting)
    b.give(i(0))


def program_functions(p):
    b = p.function("translation_unit", "Assemble the C program from the compiled functions.",
                   (STATE, ("entry", INT, "Entry function.")), result_intention="Text buffer.")
    out = b.local("unit", call("text_buffer"), "C text.")
    puts(b, out, "#include <stdint.h>\n#include <stddef.h>\n#include <inttypes.h>\n#include <stdio.h>\n"
                 "typedef struct { const unsigned char *data; size_t length; } gubid_text;\n"
                 "typedef struct { const unsigned char *data; size_t length; } gubid_bytes;\n")
    helper, _ = b.when(slot(USES_ADD))
    puts(helper, out, "\nstatic int gubid_add(int64_t a, int64_t b, int64_t *result) {\n"
                      "    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;\n"
                      "    *result = a + b;\n    return 0;\n}\n")
    puts(b, out, "\n")
    functions = b.local("unit_functions", slot(FUNCTIONS), "Function IDs, sorted.")
    count = b.local("unit_count", call("size", functions), "Number of functions.")
    at = b.local("unit_at", i(0), "Prototype being written.")
    loop = b.loop(less(at, count))
    loop.do("signature", out, call("item", functions, at), call("item", slot(COUNTS), at))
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
                 "        else fprintf(stderr, \"GUBID error: exception %\" PRId64 \"\\n\", error);\n"
                 "        /* gubid dependency cleanup */\n        return 1;\n    }\n"
                 "    printf(\"%\" PRId64 \"\\n\", result);\n"
                 "    /* gubid dependency cleanup */\n    return 0;\n}\n")
    b.give(out)


def _functions(p):
    """Author the functions of the compiler; `main` is the entry."""
    shared_functions(p)
    text_functions(p)
    tree_functions(p)
    declaration_functions(p)
    expression_functions(p)
    function_functions(p)
    program_functions(p)

    b = p.function("main", "Compile a GUBID database directory to a new C file.",
                   result_intention="Exit status.")
    wrong, _ = b.when(not_(equal(call("count"), i(2))))
    wrong.do("error", t("usage: compiler DIRECTORY OUTPUT.c\n"))
    wrong.give(i(2))
    session, record = open_session(b, "the compiler")
    s = b.local("state_buffer", call("allocate", i(8 * 16)), "State of the compiler.")
    b.do("store_word", s, i(8 * SESSION), session)
    b.do("store_word", s, i(8 * RECORD), record)
    for index in (SOURCES, TARGETS, KINDS, POSITIONS, FUNCTIONS, BODIES, COUNTS):
        b.do("store_word", s, i(8 * index), call("vector", i(0)))

    size = b.local("metadata_length", call("load", session, record, i(1), i(1)), "Metadata length.")
    require(b, less(i(0), size), i(0), "the database has no metadata")
    require(b, both(call("byte", record, i(9)), less(i(4), call("word", record, i(24)))), i(0),
            "language registry versions below 5 are not supported")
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
    at = b.local("entry_at", call("lower_bound", call("word", s, i(8 * FUNCTIONS)), entry), "Index.")
    require(b, equal(call("item", call("word", s, i(8 * COUNTS)), at), i(0)), entry,
            "the entry function must take no arguments")
    unit = b.local("program", call("translation_unit", s, entry), "C text.")
    target = b.local("output_file", call("open_file", call("argument", i(1)), i(2)), "New C file.")
    b.do("write_range", target, i(0), unit, i(8), call("word", unit, i(0)))
    b.do("close", target)
    b.give(i(0))


PROGRAM = {"libraries": LIBRARIES, "functions": _functions, "standard": COMPILER_STANDARD,
           "imported": COMPILER_IMPORTED}

if __name__ == "__main__":
    write(OUTPUT, **PROGRAM)
