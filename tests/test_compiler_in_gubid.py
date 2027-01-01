import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import CompileError, compile_c, compile_library
from tests.seed import build_gubid
from gubid.spec import BUILTINS, FLOAT64_OPERATIONS, NodeKind as K
from tests.store_process import StoreCreator

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")

INT = 1


def constant(alias, value):
    return {"op": "node", "as": alias, "kind": 15, "value": value, "intention": "A constant."}


def function(name, arguments=(), result=INT):
    typed = [argument if isinstance(argument, tuple) else (argument, INT) for argument in arguments]
    return {"op": "function", "as": name, "body_as": f"{name}_body", "return_as": f"{name}_return",
            "return_argument_as": f"{name}_result", "result_type": result, "intention": f"Function {name}.",
            "result_intention": "The value.", "return_argument_intention": "The value.",
            "arguments": [{"as": argument, "type": kind, "intention": "An operand."} for argument, kind in typed]}


def give(name, value, position=0):
    return {"op": "return", "as": f"{name}_give{position}", "ghost": f"{name}_return", "block": f"{name}_body",
            "position": position, "definition": f"{name}_result", "value": value}


def call(alias, name, *values, block=None, position=0):
    operation = {"op": "call_inferred", "as": alias, "function": name,
                 "arguments": [{"value": value} for value in values]}
    if block:
        operation.update(block=block, position=position)
    return operation


# Sums, shared constants, mutual and direct recursion, a callee compiled before its arguments,
# a statement whose value is unused, a function without arguments and negative constants.
PROGRAMS = {
    "sum": [
        function("main"), {"op": "ensure_builtins", "ids": [2]},
        give("main", {"add": [{"int": 20}, {"int": 22}]}),
        {"op": "entry", "node": "main"},
    ],
    "calls": [
        {"op": "ensure_builtins", "ids": [2]},
        function("main"), function("first", ("a", "b")), function("second", ("c",)), function("limits"),
        constant("minimum", -2**63), constant("negative", -5), constant("maximum", 2**63 - 1),
        give("limits", {"add": [{"add": ["minimum", "maximum"]}, {"add": ["negative", "negative"]}]}),
        give("second", {"add": [{"arg": "c"}, {"call": "second", "args": [{"arg": "c"}]}]}),
        give("first", {"call": "second", "args": [{"add": [{"arg": "b"}, {"arg": "a"}]}]}),
        call("unused", "limits", block="main_body", position=0),
        give("main", {"call": "first", "args": [{"call": "limits", "args": []},
                                                 {"call": "main", "args": []}]}, position=1),
        {"op": "entry", "node": "main"},
    ],
}


def statement(op, alias, block, position, **fields):
    return {"op": op, "as": alias, "block": block, "position": position, "intention": f"Statement {alias}.",
            **fields}


def blocks(*names):
    return [{"op": "node", "as": name, "kind": 4} for name in names]


def jump(alias, function_alias, block):
    return {"op": "call", "as": alias, "function": function_alias, "arguments": [], "block": block,
            "position": 0}


def assign(alias, variable, value, block, position):
    return statement("assign", alias, block, position, variable=variable, value=value)


def variable(alias, value, block, position, kind=INT):
    return statement("local", alias, block, position, type=kind, initial=value)


def standard(alias, library, external):
    return {"op": "standard_function", "as": alias, "library_id": library, "external_id": external}


def of(name, *arguments):
    return {"call": name, "args": list(arguments)}


def total(first, *others):
    for value in others:
        first = {"add": [first, value]}
    return first


TEXT, BYTES = BUILTINS["text_type"], BUILTINS["bytes_type"]


# Variables, nested loops with their own break and continue, a for loop without initialization,
# a return inside a loop and branches that are empty.
PROGRAMS["loops"] = [
    function("main"), function("search", ("limit",)),
    {"op": "ensure_builtins",
     "ids": [BUILTINS[name] for name in ("if_then_else", "while_loop", "for_loop")]},
    *blocks("outer", "skip", "none", "stop_block", "empty", "before", "after", "inner", "leave",
            "nothing", "bare_before", "bare_after", "bare_body", "found", "missing"),
    variable("total", {"int": 0}, "main_body", 0),
    variable("n", {"int": 0}, "main_body", 1),
    statement("while", "counting", "main_body", 2, condition={"less": [{"var": "n"}, {"int": 10}]},
              body="outer", break_as="stop", continue_as="again"),
    assign("step", "n", {"add": [{"var": "n"}, {"int": 1}]}, "outer", 0),
    statement("if", "odd", "outer", 1, condition={"equal": [{"var": "n"}, {"int": 3}]},
              then="skip", **{"else": "none"}),
    jump("skipped", "again", "skip"),
    statement("if", "enough", "outer", 2, condition={"less": [{"int": 7}, {"var": "n"}]},
              then="stop_block", **{"else": "empty"}),
    jump("stopped", "stop", "stop_block"),
    statement("for", "digits", "outer", 3, before="before", after="after",
              condition={"less": [{"var": "n"}, {"add": [{"var": "n"}, {"int": 1}]}]},
              body="inner", break_as="inner_stop", continue_as="inner_again"),
    variable("j", {"var": "n"}, "before", 0),
    assign("advance", "total", {"add": [{"var": "total"}, {"var": "j"}]}, "after", 0),
    jump("left", "inner_stop", "inner"),
    statement("for", "bare", "main_body", 3, before="bare_before", after="bare_after",
              condition={"int": 0}, body="bare_body", break_as="bare_stop", continue_as="bare_again"),
    jump("unreached", "bare_again", "bare_body"),
    give("main", {"add": [{"var": "total"}, {"call": "search", "args": [{"var": "n"}]}]}, position=4),
    variable("i", {"int": 0}, "search_body", 0),
    statement("while", "seeking", "search_body", 1, condition={"less": [{"var": "i"}, {"arg": "limit"}]},
              body="found", break_as="seek_stop", continue_as="seek_again"),
    assign("seek", "i", {"add": [{"var": "i"}, {"int": 1}]}, "found", 0),
    statement("if", "early", "found", 1, condition={"equal": [{"var": "i"}, {"int": 4}]},
              then="leave", **{"else": "missing"}),
    {"op": "return", "as": "early_give", "ghost": "search_return", "block": "leave", "position": 0,
     "definition": "search_result", "value": {"var": "i"}},
    give("search", {"var": "i"}, position=2),
    {"op": "entry", "node": "main"},
]

# Every integer operator, with nested operands so temporaries and short circuits are numbered in order.
X, Y = {"var": "x"}, {"var": "y"}
OPERATIONS = [
    {name: [X, Y]} for name in (
        "add", "subtract", "multiply", "divide", "remainder", "less", "less_equal", "equal", "not_equal",
        "greater", "greater_equal", "bit_and", "bit_or", "bit_xor", "bit_shift_left", "bit_shift_right",
        "bit_shift_right_arithmetic", "bit_rotate_left", "bit_rotate_right")
] + [{name: X} for name in ("negate", "absolute", "not", "evaluate_bool", "bit_not")] + [
    {"and": [{"less": [X, Y]}, {"or": [{"divide": [X, Y]}, {"not": {"add": [X, X]}}]}]},
    {"or": [{"and": [X, {"remainder": [X, Y]}]}, {"bit_shift_left": [{"add": [Y, Y]}, {"int": 3}]}]},
]
PROGRAMS["operators"] = [
    function("main"),
    variable("x", {"int": 9}, "main_body", 0),
    variable("y", {"int": 2}, "main_body", 1),
    *(assign(f"operation{index}", "x", value, "main_body", index + 2)
      for index, value in enumerate(OPERATIONS)),
    give("main", X, position=len(OPERATIONS) + 2),
    {"op": "entry", "node": "main"},
]


# Text and bytes values through constants, parameters, results and variables, with typed standard
# libraries, the untyped integer library and a declaration shared by two external function nodes.
PROGRAMS["values"] = [
    standard("read", 2, 1), standard("write", 2, 2), standard("encode", 3, 1), standard("decode", 3, 2),
    standard("size", 3, 3), standard("at", 3, 4), standard("join", 3, 6), standard("join_again", 3, 6),
    standard("integers", 1, 1), standard("seed", 1, 2), standard("exists", 8, 1), standard("home", 8, 4),
    standard("numbers", 5, 1), standard("release", 5, 2),
    function("main"), function("greet", (("name", TEXT),), TEXT), function("pick", (("data", BYTES), "index"), BYTES),
    {"op": "node", "as": "raw", "kind": int(K.BYTES_CONSTANT), "value": "00017f80ff225c",
     "intention": "Bytes that need escaping."},
    variable("greeting", of("greet", {"text": "W\u00f6rld \"\\\n"}), "main_body", 0, TEXT),
    variable("content", "raw", "main_body", 1, BYTES),
    assign("longer", "content", of("join", {"var": "content"}, of("pick", {"var": "content"}, {"int": 1})),
           "main_body", 2),
    assign("again", "greeting", of("decode", of("join_again", of("encode", {"var": "greeting"}),
                                                  {"var": "content"})), "main_body", 3),
    give("greet", of("read", {"arg": "name"})),
    give("pick", {"arg": "data"}),
    # The helper cannot infer calls of functions without a prototype, so these two are explicit.
    {"op": "call", "as": "lowest", "function": "integers", "arguments": []},
    {"op": "call", "as": "highest", "function": "seed", "arguments": []},
    give("main", total(of("size", {"var": "content"}), of("at", {"var": "content"}, {"int": 0}),
                       of("write", {"text": ""}, {"var": "greeting"}), "lowest", "highest",
                       of("exists", {"var": "greeting"}), of("home"), of("release", of("numbers", {"int": 4}))),
         position=4),
    {"op": "entry", "node": "main"},
]

# A program that imports the process library: its result is the exit status.
PROGRAMS["command"] = [
    standard("count", 84, 1), standard("argument", 84, 2), standard("output", 84, 3), standard("files", 4, 5),
    standard("positions", 6, 2),
    function("main"),
    call("said", "output", of("argument", {"int": 0}), block="main_body", position=0),
    give("main", total(of("count"), of("files", {"text": "x"}), of("positions", {"int": 0})), position=1),
    {"op": "entry", "node": "main"},
]

# Exceptions: a user hierarchy, checks, throws, both try forms and cleanups crossed by every transfer.
PROBLEM, DETAIL, OVERFLOW = "problem", "detail", BUILTINS["overflow_exception"]


def throw(alias, exception, result=INT):
    return {"op": "throw", "as": alias, "exception": exception, "result_type": result}


def require(alias, condition, exception, block=None, position=0):
    operation = {"op": "require", "as": alias, "condition": condition, "exception": exception,
                 "intention": f"Check {alias}."}
    if block:
        operation.update(block=block, position=position)
    return operation


def guard(alias, body, catches, final, block, position):
    return {"op": "try_statement", "as": alias, "body": body,
            "catches": [{"type": kind, "block": handler} for kind, handler in catches],
            "finally": final, "block": block, "position": position, "intention": f"Statement {alias}."}


def recover(alias, body, catches, final):
    return {"op": "try", "as": alias, "body": body,
            "catches": [{"type": kind, "value": value} for kind, value in catches], "finally": final}


def add_to(alias, variable_name, amount, block, position):
    return assign(alias, variable_name, {"add": [{"var": variable_name}, {"int": amount}]}, block, position)


PROGRAMS["exceptions"] = [
    {"op": "ensure_builtins",
     "ids": [BUILTINS[name] for name in ("exception", "overflow_exception", "bounds_exception",
                                         "if_then_else", "while_loop", "try_statement", "scoped_cleanup",
                                         "text_type")]},
    {"op": "exception_type", "as": PROBLEM, "parent": OVERFLOW, "intention": "A user problem."},
    {"op": "exception_type", "as": DETAIL, "parent": PROBLEM, "intention": "A detail of the problem."},
    function("main"), function("checked", ("x",)), function("named", result=TEXT), function("walk"),
    *blocks("loop", "body", "handler", "other", "final", "scoped", "release", "leave", "stay", "back",
            "none", "inner", "deep", "deeper", "last"),
    require("positive", {"less": [{"int": 0}, {"arg": "x"}]}, DETAIL, "checked_body", 0),
    give("checked", {"add": [{"arg": "x"}, "also"]}, position=1),
    require("also", {"less": [{"arg": "x"}, {"int": 100}]}, BUILTINS["bounds_exception"]),
    give("named", "unnamed"),
    throw("unnamed", PROBLEM, TEXT),
    constant("zero", 0), constant("five", 5), constant("seven", 7),
    throw("boom", OVERFLOW),
    call("bad", "checked", "zero"),
    call("good", "checked", "five"),
    recover("rescued", "bad", [(BUILTINS["bounds_exception"], "seven"), (PROBLEM, "five")], "zero"),
    recover("untouched", "good", [(BUILTINS["exception"], "seven")], "zero"),
    recover("nested", "boom", [(DETAIL, "zero")], "seven"),
    recover("outer", "nested", [(OVERFLOW, "rescued")], "untouched"),
    variable("total", {"int": 0}, "main_body", 0),
    call("walked", "walk", block="main_body", position=1),
    call("text", "named", block="deeper", position=0),
    add_to("never", "total", 99, "deeper", 1),
    guard("catching", "deeper", [(OVERFLOW, "deep")], "last", "main_body", 2),
    add_to("caught_problem", "total", 3, "deep", 0),
    add_to("always", "total", 4, "last", 0),
    give("main", total({"var": "total"}, "rescued", "untouched", "outer"), position=3),

    variable("n", {"int": 0}, "walk_body", 0),
    statement("while", "counting", "walk_body", 1, condition={"less": [{"var": "n"}, {"int": 10}]},
              body="loop", break_as="stop", continue_as="again"),
    add_to("step", "n", 1, "loop", 0),
    statement("cleanup", "scope", "loop", 1, body="scoped", **{"finally": "release"}),
    guard("attempt", "body", [(PROBLEM, "handler"), (BUILTINS["exception"], "other")], "final",
          "scoped", 0),
    add_to("released", "n", 0, "release", 0),
    statement("if", "skip", "body", 0, condition={"equal": [{"var": "n"}, {"int": 1}]},
              then="leave", **{"else": "none"}),
    jump("next", "again", "leave"),
    statement("if", "done", "body", 1, condition={"equal": [{"var": "n"}, {"int": 5}]},
              then="stay", **{"else": "back"}),
    jump("finish", "stop", "stay"),
    require("small", {"less": [{"var": "n"}, {"int": 3}]}, DETAIL, "body", 2),
    statement("if", "early", "handler", 0, condition={"equal": [{"var": "n"}, {"int": 4}]},
              then="inner", **{"else": "other"}),
    give("walk", {"var": "n"}, position=0) | {"as": "walk_early", "block": "inner"},
    add_to("noted", "n", 0, "final", 0),
    give("walk", {"var": "n"}, position=2),
    {"op": "entry", "node": "main"},
]

# A program that imports the process library, so its failures become the exit status.
PROGRAMS["failing"] = [
    standard("count", 84, 1),
    {"op": "ensure_builtins", "ids": [BUILTINS["io_exception"]]},
    function("main"),
    require("never", {"equal": [of("count"), {"int": 0}]}, BUILTINS["io_exception"], "main_body", 0),
    give("main", {"int": 0}, position=1), {"op": "entry", "node": "main"},
]


# Aggregate types (nested, empty, shared between types), values, field reads and replacements.
def read(alias, value, index):
    return {"op": "aggregate_get", "as": alias, "value": value, "index": index}


def checked(alias, function_alias, *values, block=None, position=0):
    operation = {"op": "checked_call", "as": alias, "function": function_alias,
                 "arguments": [{"value": value} for value in values]}
    if block:
        operation.update(block=block, position=position)
    return operation


PROGRAMS["aggregates"] = [
    {"op": "ensure_builtins",
     "ids": [BUILTINS[name] for name in ("int64_type", "text_type", "bytes_type", "aggregate_get", "aggregate_set",
                                         "overflow_exception")]},
    {"op": "aggregate_type", "as": "nothing", "fields": []},
    {"op": "aggregate_type", "as": "pair", "fields": [INT, TEXT]},
    {"op": "aggregate_type", "as": "nested", "fields": ["pair", BYTES, "nothing", "pair"]},
    {"op": "aggregate_type", "as": "outer", "fields": ["nested", INT]},
    constant("zero", 0), constant("one", 1), constant("three", 3),
    {"op": "node", "as": "word", "kind": int(K.TEXT_CONSTANT), "value": "word", "intention": "A word."},
    {"op": "node", "as": "raw", "kind": int(K.BYTES_CONSTANT), "value": "00ff", "intention": "Two bytes."},
    function("main"), function("make", ("n",), "outer"), function("measure", (("value", "outer"),)),
    {"op": "aggregate_value", "as": "empty", "type": "nothing", "values": []},
    {"op": "aggregate_value", "as": "base", "type": "pair", "values": [{"arg": "n"}, "word"]},
    {"op": "aggregate_value", "as": "middle", "type": "nested", "values": ["base", "raw", "empty", "base"]},
    {"op": "aggregate_value", "as": "built", "type": "outer", "values": ["middle", "three"]},
    give("make", "built"),
    read("inside", {"arg": "value"}, "zero"), read("first", "inside", "zero"), read("number", "first", "zero"),
    read("extra", {"arg": "value"}, "one"),
    give("measure", {"add": ["number", "extra"]}),
    {"op": "local", "as": "held", "value_as": "held_ref", "type": "outer", "initial": "made",
     "block": "main_body", "position": 0, "intention": "The value."},
    call("made", "make", "three"),
    {"op": "aggregate_set", "as": "changed", "value": "held_ref", "index": "one", "field": "one"},
    assign("replace", "held", "changed", "main_body", 1),
    {"op": "throw", "as": "failure", "exception": BUILTINS["overflow_exception"], "result_type": INT},
    {"op": "aggregate_value", "as": "broken", "type": "pair", "values": ["failure", "word"]},
    {"op": "aggregate_value", "as": "spare", "type": "pair", "values": ["one", "word"]},
    {"op": "try", "as": "guarded", "body": "broken",
     "catches": [{"type": BUILTINS["overflow_exception"], "value": "spare"}], "finally": "zero"},
    read("kept", "guarded", "zero"),
    call("measured", "measure", {"var": "held"}),
    give("main", {"add": ["measured", "kept"]}, position=2),
    {"op": "entry", "node": "main"},
]

NUMERIC, BYTE, FILE, OPTIONAL = (BUILTINS[f"{name}_handle_type"] for name in (
    "numeric_buffer", "byte_buffer", "positioned_file", "optional_positioned_file"))

# Checked calls on typed handles, scopes, optional files and handles passed and stored.
PROGRAMS["handles"] = [
    {"op": "ensure_builtins",
     "ids": [BUILTINS["int64_type"], BUILTINS["optional_file_present"], BUILTINS["optional_file_get"],
             NUMERIC, BYTE, FILE, OPTIONAL, BUILTINS["aggregate_get"], BUILTINS["if_then_else"], BYTES,
             BUILTINS["bounds_exception"]]},
    standard("numbers", 5, 1), standard("put_number", 5, 4), standard("number_at", 5, 3),
    standard("drop_numbers", 5, 7),
    standard("bytes", 6, 10), standard("copy_into", 6, 20), standard("drop_bytes", 6, 17),
    standard("open", 6, 1), standard("close", 6, 2), standard("size", 6, 5), standard("discover", 6, 25),
    {"op": "aggregate_type", "as": "owned", "fields": [NUMERIC, INT]},
    function("main"), function("total", (("data", NUMERIC),)), function("spare", result=NUMERIC),
    function("length", (("handle", FILE),)),
    constant("zero", 0), constant("one", 1), constant("two", 2), constant("eight", 8),
    {"op": "node", "as": "path", "kind": int(K.TEXT_CONSTANT), "value": "data.bin", "intention": "A path."},
    {"op": "node", "as": "raw", "kind": int(K.BYTES_CONSTANT), "value": "01020304", "intention": "Bytes."},
    checked("first_number", "number_at", {"arg": "data"}, "zero"),
    give("total", "first_number"),
    checked("fresh", "numbers", "two"),
    give("spare", "fresh"),
    checked("measured_size", "size", {"arg": "handle"}),
    give("length", "measured_size"),
    *blocks("numbers_body", "bytes_body", "file_body", "found_body", "missing_body"),
    {"op": "buffer_scope", "as": "number_scope", "resource_as": "held", "value_as": "held_ref",
     "family": "numeric", "allocate": "numbers", "free": "drop_numbers", "length": "two",
     "body": "numbers_body", "block": "main_body", "position": 0},
    checked("written", "put_number", "held_ref", "zero", "eight", block="numbers_body"),
    {"op": "aggregate_value", "as": "record", "type": "owned", "values": ["held_ref", "one"]},
    read("stored", "record", "zero"),
    call("summed", "total", "stored", block="numbers_body", position=1),
    {"op": "local", "as": "kept", "value_as": "kept_ref", "type": NUMERIC, "initial": "made",
     "block": "main_body", "position": 1, "intention": "A second buffer."},
    call("made", "spare"),
    checked("released", "drop_numbers", "kept_ref", block="main_body", position=2),
    {"op": "buffer_scope", "as": "byte_scope", "resource_as": "text", "value_as": "text_ref",
     "family": "bytes", "allocate": "bytes", "free": "drop_bytes", "length": "eight",
     "body": "bytes_body", "block": "main_body", "position": 3},
    checked("copied", "copy_into", "text_ref", "zero", "raw", block="bytes_body"),
    {"op": "file_scope", "as": "file_scoped", "resource_as": "database", "value_as": "database_ref",
     "open": "open", "close": "close", "path": "path", "mode": "two", "body": "file_body",
     "block": "main_body", "position": 4},
    checked("found", "discover", "database_ref", "path", "path", "path"),
    {"op": "local", "as": "maybe", "value_as": "maybe_ref", "type": OPTIONAL, "initial": "found",
     "block": "file_body", "position": 0, "intention": "A file that may be absent."},
    {"op": "optional_file_present", "as": "present", "value": "maybe_ref"},
    statement("if", "there", "file_body", 1, condition="present", then="found_body",
              **{"else": "missing_body"}),
    {"op": "optional_file_get", "as": "unwrapped", "value": "maybe_ref"},
    call("measured", "length", "unwrapped", block="found_body", position=0),
    checked("own", "size", "database_ref", block="missing_body"),
    standard("chunk", 6, 3),
    checked("first_try", "numbers", "one"), checked("second_try", "numbers", "two"),
    {"op": "try", "as": "either", "body": "first_try",
     "catches": [{"type": BUILTINS["bounds_exception"], "value": "second_try"}], "finally": "zero"},
    {"op": "local", "as": "chosen", "value_as": "chosen_ref", "type": NUMERIC, "initial": "either",
     "block": "main_body", "position": 5, "intention": "Whichever buffer was allocated."},
    checked("chosen_free", "drop_numbers", "chosen_ref", block="main_body", position=6),
    checked("piece", "chunk", "database_ref", "zero", "two"),
    {"op": "local", "as": "slice", "value_as": "slice_ref", "type": BYTES, "initial": "piece",
     "block": "missing_body", "position": 1, "intention": "The bytes read."},
    give("main", {"int": 0}, position=7),
    {"op": "entry", "node": "main"},
]


def imported(alias, external_id):
    return {"op": "library_function", "as": alias, "manifest": MANIFEST, "external_id": external_id}


# A user library to import from.
PUBLISHED = [
    {"op": "ensure_builtins", "ids": [BUILTINS["int64_type"], BUILTINS["text_type"]]},
    function("tagged", ("n", ("tag", BUILTINS["text_type"])), BUILTINS["text_type"]),
    function("answer"),
    {"op": "node", "as": "fortytwo", "kind": 15, "value": 42, "intention": "The answer."},
    give("tagged", {"arg": "tag"}), give("answer", "fortytwo"),
    {"op": "library_id", "value": 77},
    {"op": "export", "node": "tagged", "external_id": 4},
    {"op": "export", "node": "answer", "external_id": 9},
]
MANIFEST = os.path.join("out", "compiled-data", "other.library.json")


def untyped(alias, external_id):
    return [{"op": "node", "as": alias, "kind": int(K.EXTERNAL_FUNCTION), "intention": f"Import {alias}."},
            {"op": "import", "node": alias, "library_id": 5000, "external_id": external_id}]


# Typed and untyped functions of user libraries, declared in the order of their library and external IDs.
PROGRAMS["imports"] = [
    {"op": "ensure_builtins", "ids": [INT, TEXT, BYTES]},
    imported("tagged", 4), imported("answer", 9), *untyped("later", 8), *untyped("earlier", 2),
    constant("one", 1), {"op": "node", "as": "word", "kind": int(K.TEXT_CONSTANT), "value": "w",
                         "intention": "A word."},
    function("main"),
    {"op": "local", "as": "made", "value_as": "made_ref", "type": TEXT, "initial": "tagging",
     "block": "main_body", "position": 0, "intention": "The bytes."},
    call("tagging", "tagged", "one", "word"),
    jump("first_call", "later", "main_body") | {"position": 1},
    jump("second_call", "earlier", "main_body") | {"position": 2},
    give("main", total("first_call", "second_call", of("answer")), position=3),
    {"op": "entry", "node": "main"},
]


def described(operation, intention, *arguments):
    operation["intention"] = intention
    for argument, text in zip(operation["arguments"], arguments):
        argument["intention"] = text
    return operation


# Exports out of external ID order, aggregate and handle signatures, imports, and intentions that need
# escaping in the metadata and cleaning in the header comments.
LIBRARY = [
    {"op": "ensure_builtins",
     "ids": [INT, TEXT, BYTES, BUILTINS["byte_buffer_handle_type"], BUILTINS["aggregate_get"],
             BUILTINS["overflow_exception"]]},
    {"op": "aggregate_type", "as": "nothing", "fields": []},
    {"op": "aggregate_type", "as": "pair", "fields": [INT, TEXT]},
    {"op": "aggregate_type", "as": "nested", "fields": ["pair", "nothing", BYTES]},
    constant("zero", 0), constant("seven", 7), imported("answer", 9),
    described(function("plain", ("a", "b")),
              'Quote " slash \\ tab\t line\nbreak */ end **// é € \U0001F600 \x01 \x7f \b\f\r.',
              "  First\u00a0operand\u3000here  ", ""),
    described(function("wrap", (("source", "pair"), ("buffer", BUILTINS["byte_buffer_handle_type"])), "nested"),
              "", "A pair.", "A buffer."),
    described(function("silent"), "   "),
    function("helper"),
    give("helper", "seven"),
    give("silent", total(of("helper"), of("answer"))),
    give("plain", total({"arg": "a"}, {"arg": "b"}, of("silent"))),
    {"op": "aggregate_value", "as": "empty", "type": "nothing", "values": []},
    {"op": "node", "as": "raw", "kind": int(K.BYTES_CONSTANT), "value": "01", "intention": "A byte."},
    {"op": "aggregate_value", "as": "built", "type": "nested", "values": [{"arg": "source"}, "empty", "raw"]},
    give("wrap", "built"),
    {"op": "library_id", "value": 123},
    {"op": "export", "node": "plain", "external_id": 30},
    {"op": "export", "node": "wrap", "external_id": 2},
    {"op": "export", "node": "silent", "external_id": 2**62},
]

FLOAT = BUILTINS["float64_type"]


def decimal(alias, value):
    return {"op": "node", "as": alias, "kind": int(K.FLOAT64_CONSTANT), "value": value,
            "intention": "A float64 constant."}


def float_call(alias, name, *values):
    return {"op": "call", "as": alias, "function": BUILTINS[name],
            "arguments": [{"definition": BUILTINS[argument], "value": value}
                          for argument, value in zip(FLOAT64_OPERATIONS[name][0], values)]}


# Every float64 operation, constants of both signs, float64 parameters, fields and variables, and
# both float64 errors caught.
PROGRAMS["floats"] = [
    {"op": "ensure_builtins",
     "ids": [INT, FLOAT, *(BUILTINS[name] for name in (*FLOAT64_OPERATIONS, "division_by_zero_exception",
                                                       "numeric_range_exception", "aggregate_get",
                                                       "try_statement"))]},
    {"op": "aggregate_type", "as": "point", "fields": [FLOAT, INT]},
    function("main"), function("halve", (("x", FLOAT),), FLOAT),
    decimal("two", 2.0), decimal("zero", 0.0), decimal("minus_zero", -0.0), decimal("tiny", "-5e-324"),
    decimal("huge", "1.7976931348623157e308"), constant("five", 5),
    float_call("halved", "divide_float64", {"arg": "x"}, "two"), give("halve", "halved"),
    float_call("converted", "int64_to_float64", "five"),
    variable("kept", "converted", "main_body", 0, kind=FLOAT),
    {"op": "aggregate_value", "as": "made", "type": "point", "values": [{"var": "kept"}, "five"]},
    variable("held", "made", "main_body", 1, kind="point"),
    {"op": "aggregate_get", "as": "field", "value": {"var": "held"}, "index": {"int": 0}},
    float_call("sum", "add_float64", "field", {"call": "halve", "args": ["huge"]}),
    float_call("difference", "subtract_float64", "sum", "tiny"),
    float_call("product", "multiply_float64", "minus_zero", "two"),
    float_call("negated", "negate_float64", "product"),
    float_call("positive", "absolute_float64", "minus_zero"),
    float_call("by_zero", "divide_float64", "two", "zero"),
    float_call("too_large", "multiply_float64", "huge", "two"),
    throw("thrown", BUILTINS["numeric_range_exception"], FLOAT),
    recover("safe", "by_zero", [(BUILTINS["division_by_zero_exception"], "too_large")], "zero"),
    recover("saved", "safe", [(BUILTINS["numeric_range_exception"], "thrown")], "zero"),
    recover("result", "saved", [(BUILTINS["numeric_range_exception"], "positive")], "zero"),
    *(float_call(name, f"{name}_float64", "difference", "negated")
      for name in ("less", "equal", "not_equal", "less_equal", "greater", "greater_equal")),
    float_call("whole", "float64_to_int64", "result"),
    give("main", total("whole", "less", "equal", "not_equal", "less_equal", "greater", "greater_equal"),
         position=2),
    {"op": "entry", "node": "main"},
]

# Typed float64 functions of the process and float64 libraries.
PROGRAMS["float_libraries"] = [
    {"op": "ensure_builtins", "ids": [INT, TEXT, FLOAT]},
    function("main"),
    standard("argument", 84, 2), standard("output", 84, 3), standard("format", 84, 13),
    standard("parse", 84, 14), standard("power", 85, 16), standard("to_bits", 85, 18),
    variable("x", of("parse", of("argument", {"int": 0})), "main_body", 0, kind=FLOAT),
    variable("powered", of("power", {"var": "x"}, {"var": "x"}), "main_body", 1, kind=FLOAT),
    call("printed", "output", of("format", {"var": "powered"}), block="main_body", position=2),
    give("main", of("to_bits", {"var": "powered"}), position=3),
    {"op": "entry", "node": "main"},
]


def field(alias, name, kind):
    return {"as": alias, "name": name, "type": kind, "intention": f"The {name}."}


# Named fields: nested records, a field shared by two types, fields mixed with plain types, and
# reads and replacements by field or by position.
PROGRAMS["records"] = [
    {"op": "ensure_builtins", "ids": [INT, TEXT, BUILTINS["aggregate_get"], BUILTINS["aggregate_set"]]},
    {"op": "aggregate_type", "as": "point", "fields": [field("x", "x", INT), field("label", "label", TEXT)]},
    {"op": "aggregate_type", "as": "shape",
     "fields": [field("corner", "corner", "point"), "x", INT, field("size", "size", INT)]},
    function("main"), constant("two", 2), constant("five", 5),
    {"op": "node", "as": "word", "kind": int(K.TEXT_CONSTANT), "value": "word", "intention": "A word."},
    {"op": "aggregate_value", "as": "origin", "type": "point", "values": ["five", "word"]},
    {"op": "aggregate_value", "as": "square", "type": "shape", "values": ["origin", "five", "two", "five"]},
    variable("held", "square", "main_body", 0, kind="shape"),
    {"op": "aggregate_set", "as": "moved", "value": {"var": "held"}, "index": "x", "field": "two"},
    assign("replace", "held", "moved", "main_body", 1),
    read("inner", {"var": "held"}, "corner"), read("left", "inner", "x"), read("own", {"var": "held"}, "x"),
    read("side", {"var": "held"}, "size"), read("plain", {"var": "held"}, "two"),
    give("main", total("left", "own", "side", "plain"), position=2),
    {"op": "entry", "node": "main"},
]

def case(alias, name, kind=None):
    return {"as": alias, "name": name, "intention": f"The {name} case.", **({"type": kind} if kind else {})}


def arm(case_alias, body, name=None, kind=INT):
    return {"case": case_alias, "body": body, **({"as": name, "type": kind} if name else {})}


# Variants: cases with and without data, a variant without any data, variants inside variants and
# records, variants as arguments and results, a return inside a case and cases out of order.
PROGRAMS["variants"] = [
    {"op": "ensure_builtins", "ids": [INT, TEXT, BUILTINS["aggregate_get"]]},
    {"op": "variant_type", "as": "maybe", "intention": "An optional number.",
     "cases": [case("absent", "absent"), case("present", "present", INT)]},
    {"op": "variant_type", "as": "answer", "cases": [case("yes", "yes"), case("no", "no")]},
    {"op": "variant_type", "as": "item",
     "cases": [case("number", "number", "maybe"), case("word", "word", TEXT), case("said", "said", "answer")]},
    {"op": "aggregate_type", "as": "holder", "fields": [field("held", "held", "item"), INT]},
    function("main"), function("unwrap", (("given", "maybe"), "fallback")),
    function("wrap", ("raw",), "maybe"),
    {"op": "variant_value", "as": "nothing", "type": "maybe", "case": "absent"},
    {"op": "variant_value", "as": "wrapped", "type": "maybe", "case": "present", "value": {"arg": "raw"}},
    give("wrap", "wrapped"),
    *blocks("when_absent", "when_present"),
    variable("result", {"int": 0}, "unwrap_body", 0),
    statement("match", "opened", "unwrap_body", 1, value={"arg": "given"},
              cases=[arm("present", "when_present", "inner"), arm("absent", "when_absent")]),
    {"op": "return", "as": "early", "ghost": "unwrap_return", "block": "when_absent", "position": 0,
     "definition": "unwrap_result", "value": {"arg": "fallback"}},
    assign("keep", "result", {"var": "inner"}, "when_present", 0),
    give("unwrap", {"var": "result"}, position=2),
    *blocks("on_number", "on_word", "on_said", "on_yes", "on_no"),
    {"op": "variant_value", "as": "affirmed", "type": "answer", "case": "yes"},
    {"op": "variant_value", "as": "chosen", "type": "item", "case": "said", "value": "affirmed"},
    {"op": "aggregate_value", "as": "kept", "type": "holder", "values": ["chosen", {"int": 5}]},
    variable("box", "kept", "main_body", 0, kind="holder"),
    variable("score", {"int": 0}, "main_body", 1),
    read("content", {"var": "box"}, "held"),
    statement("match", "sorted", "main_body", 2, value="content",
              cases=[arm("number", "on_number", "found", "maybe"), arm("word", "on_word", "text", TEXT),
                     arm("said", "on_said", "reply", "answer")]),
    assign("counted", "score", {"call": "unwrap", "args": [{"var": "found"}, {"int": 1}]}, "on_number", 0),
    statement("match", "replied", "on_said", 0, value={"var": "reply"},
              cases=[arm("yes", "on_yes"), arm("no", "on_no")]),
    assign("agreed", "score", {"int": 30}, "on_yes", 0),
    give("main", total({"var": "score"}, {"call": "unwrap", "args": [of("wrap", {"int": 7}), {"int": 0}]},
                       {"call": "unwrap", "args": [{"call": "wrap", "args": [{"int": 3}]}, {"int": 0}]}),
         position=3),
    {"op": "entry", "node": "main"},
]

FLOAT_LIBRARY = [
    {"op": "ensure_builtins", "ids": [INT, FLOAT, BUILTINS["less_float64"]]},
    function("smaller", (("a", FLOAT), ("b", FLOAT))),
    float_call("compared", "less_float64", {"arg": "a"}, {"arg": "b"}), give("smaller", "compared"),
    {"op": "library_id", "value": 124},
    {"op": "export", "node": "smaller", "external_id": 1},
]

# A library whose published metadata carries record types with named fields.
RECORD_LIBRARY = [
    {"op": "ensure_builtins", "ids": [INT, TEXT, BUILTINS["aggregate_get"]]},
    {"op": "aggregate_type", "as": "item", "intention": "One stock line.",
     "fields": [field("name", "name", TEXT), field("count", "count", INT)]},
    {"op": "aggregate_type", "as": "box", "intention": "A labelled line.",
     "fields": [field("held", "held", "item"), field("size", "size", INT)]},
    function("boxed", (("label", TEXT), ("amount", INT)), "box"),
    {"op": "aggregate_value", "as": "made_item", "type": "item", "values": ["name_read", "count_read"]},
    {"op": "node", "as": "name_read", "kind": int(K.ARGUMENT_VALUE), "intention": "The label."},
    {"op": "edge", "source": "name_read", "target": "label", "kind": 2, "position": 0},
    {"op": "node", "as": "count_read", "kind": int(K.ARGUMENT_VALUE), "intention": "The count."},
    {"op": "edge", "source": "count_read", "target": "amount", "kind": 2, "position": 0},
    constant("seven", 7),
    {"op": "aggregate_value", "as": "made_box", "type": "box", "values": ["made_item", "seven"]},
    give("boxed", "made_box"),
    function("counted", (("given", "box"),)),
    read("inside", {"arg": "given"}, "held"), read("number", "inside", "count"),
    read("extent", {"arg": "given"}, "size"),
    give("counted", total("number", "extent")),
    {"op": "library_id", "value": 125},
    {"op": "export", "node": "boxed", "external_id": 1},
    {"op": "export", "node": "counted", "external_id": 2},
]
MINIMUM_VERSIONS = {"sum": 1, "calls": 5, "loops": 9, "operators": 12, "values": 8, "command": 5,
                    "exceptions": 23, "failing": 23, "aggregates": 15, "handles": 21, "imports": 5,
                    "library": 22, "floats": 24, "float_libraries": 24, "records": 25, "variants": 26}
FIELD_NAMED = "(SELECT node_id FROM text_constants WHERE value = '{}')"
# The match arm that handles a case.
ARM_OF = f"(SELECT source_id FROM edges WHERE position = 0 AND target_id = {FIELD_NAMED})"
# Changes that no batch operation can make, each to be refused.
BROKEN = {
    "match without one case": ("variants", (
        f"DELETE FROM edges WHERE kind = 1 AND target_id IN {ARM_OF.format('no')}",)),
    "case handled twice": ("variants", (
        f"UPDATE edges SET target_id = {FIELD_NAMED.format('yes')} "
        f"WHERE position = 0 AND source_id IN {ARM_OF.format('no')}",)),
    "two cases with one name": ("variants", ("UPDATE text_constants SET value = 'absent' WHERE value = 'present'",)),
    "case data of another type": ("variants", (
        f"UPDATE edges SET target_id = {TEXT} WHERE source_id = {FIELD_NAMED.format('present')}",)),
    "variant value without its data": ("variants", (
        "DELETE FROM edges WHERE position = 2 AND source_id IN (SELECT id FROM raw_nodes WHERE kind = 36)",)),
    "variant read as a record": ("variants", (
        "UPDATE edges SET target_id = (SELECT id FROM raw_nodes WHERE kind = 35 LIMIT 1) "
        "WHERE target_id = (SELECT id FROM raw_nodes WHERE kind = 29 LIMIT 1)",)),
    "two fields with one name": ("records", ("UPDATE text_constants SET value = 'x' WHERE value = 'label'",)),
    "field without a name": ("records", ("UPDATE text_constants SET value = '' WHERE value = 'label'",)),
    "field of another type": ("records", (
        f"UPDATE edges SET target_id = {FIELD_NAMED.format('size')} "
        f"WHERE kind = 1 AND target_id = {FIELD_NAMED.format('x')}",)),
    "infinite float64 constant": ("floats", (
        "UPDATE integer_constants SET value = 9218868437227405312 WHERE value = 4611686018427387904",)),
    "not-a-number float64 constant": ("floats", (
        "UPDATE integer_constants SET value = -1 WHERE value = 4611686018427387904",)),
    "library bundle without the function": ("values", (
        "UPDATE library_imports SET bundle_version = 1 WHERE source = 1 AND library_id = 2",)),
    "version of a later registry": ("sum", ("UPDATE metadata SET language_version = 1000",)),
    "two signatures for one external function": ("imports", (
        "UPDATE library_imports SET library_id = 77, external_id = 4 WHERE local_node_id = 1000012",)),
}


@unittest.skipUnless(CC and AR, "C toolchain required")
class CompilerInGubidTests(unittest.TestCase):
    def test_writes_the_c_of_the_python_compiler_or_refuses(self):
        with tempfile.TemporaryDirectory() as directory, StoreCreator() as creator:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def author(name, operations, profile="executable", semantic=True):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": profile, "semantic": semantic,
                     "operations": operations}), encoding="utf-8")
                return json.loads(gubid("graph-apply", name, f"{name}.json").stdout)["aliases"]

            def compile_both(name, header=False):
                output = Path(directory, f"{name}.c")
                done = subprocess.run([program, "compile", name, output.name,
                                       *([f"{name}.h"] if header else [])],
                                      cwd=directory, capture_output=True)
                Path(directory, f"{name}.sqlite").unlink(missing_ok=True)
                gubid("store-export", name, f"{name}.sqlite")
                return done, output

            author("other", PUBLISHED, profile="library")
            gubid("library-build", "other", "--name", "other", "--link", "static", "--output", "out")
            for name, operations in PROGRAMS.items():
                with self.subTest(name):
                    author(name, operations)
                    done, output = compile_both(name)
                    self.assertEqual((done.returncode, done.stderr), (0, b""))
                    self.assertEqual(output.read_bytes().decode(),
                                     compile_c(Path(directory, f"{name}.sqlite")))

            for name, document in (("floatlib", FLOAT_LIBRARY), ("recordlib", RECORD_LIBRARY)):
                author(name, document, profile="library")
                done, output = compile_both(name, header=True)
                self.assertEqual((done.returncode, done.stderr), (0, b""))
                header = []
                source = compile_library(Path(directory, f"{name}.sqlite"), header=header)[0]
                self.assertEqual(output.read_bytes().decode(), source)
                self.assertEqual(Path(directory, f"{name}.h").read_bytes().decode(), header[0])

            author("library", LIBRARY, profile="library")
            done, output = compile_both("library", header=True)
            self.assertEqual((done.returncode, done.stderr), (0, b""))
            header = []
            source = compile_library(Path(directory, "library.sqlite"), header=header)[0]
            self.assertEqual(output.read_bytes().decode(), source)
            self.assertEqual(Path(directory, "library.h").read_bytes().decode(), header[0])

            # A library has no main function, so it needs the header output.
            output.unlink()
            done, output = compile_both("library")
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"gubid: node ", done.stderr)
            self.assertFalse(output.exists())

            def compare(name, statements, refused):
                changed = Path(directory, "changed.sqlite")
                shutil.copy(Path(directory, f"{name}.sqlite"), changed)
                connection = sqlite3.connect(changed)
                for statement in statements:
                    connection.execute(statement)
                connection.commit()
                connection.close()
                # A fresh directory each time: Windows cannot always remove the previous one.
                store = Path(tempfile.mkdtemp(dir=directory), "database")
                creator.create(changed, store)
                library = name == "library"
                outputs = [Path(directory, "changed.c")] + ([Path(directory, "changed.h")] if library else [])
                for output in outputs:
                    output.unlink(missing_ok=True)
                done = subprocess.run([program, "compile", store, *outputs], capture_output=True)
                header = []
                try:
                    source = compile_library(changed, header=header)[0] if library else compile_c(changed)
                except CompileError as error:
                    self.assertTrue(refused, error)
                    self.assertEqual(done.returncode, 1)
                    self.assertIn(b"gubid: node ", done.stderr)
                    return
                self.assertFalse(refused)
                self.assertEqual((done.returncode, done.stderr), (0, b""))
                self.assertEqual([output.read_bytes().decode() for output in outputs], [source, *header])

            for name, minimum in MINIMUM_VERSIONS.items():
                for version in (minimum, minimum - 1):
                    with self.subTest(name, version=version):
                        compare(name, (f"UPDATE metadata SET language_version = {version}",),
                                refused=version < minimum)
            for case, (name, statements) in BROKEN.items():
                with self.subTest(case):
                    compare(name, statements, refused=True)
            with self.subTest("one external function imported twice with one signature"):
                compare("imports", ("UPDATE library_imports SET library_id = 77, external_id = 9 "
                                    "WHERE local_node_id = 1000012",), refused=False)

            # A returned value is already one level deep, so 99 additions reach the limit of 100.
            for additions, refused in ((99, False), (100, True)):
                with self.subTest("expression nesting", additions=additions):
                    value = {"int": 1}
                    for _ in range(additions):
                        value = {"add": [value, {"int": 1}]}
                    name = f"nested{additions}"
                    author(name, [{"op": "ensure_builtins", "ids": [INT]}, function("main"),
                                  give("main", value), {"op": "entry", "node": "main"}], semantic=False)
                    done, output = compile_both(name)
                    self.assertEqual(done.returncode, int(refused))
                    if refused:
                        self.assertRaises(CompileError, compile_c, Path(directory, f"{name}.sqlite"))
                    else:
                        self.assertEqual(output.read_bytes().decode(),
                                         compile_c(Path(directory, f"{name}.sqlite")))

    def test_imports_the_records_of_libraries(self):
        with tempfile.TemporaryDirectory() as directory:
            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*arguments, status=0):
                done = subprocess.run([program, *arguments], cwd=directory, capture_output=True, text=True)
                self.assertEqual(done.returncode, status, done.stdout + done.stderr)
                return done.stdout + done.stderr

            def author(name, profile, operations, status=0):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": profile, "semantic": True,
                     "operations": operations}), encoding="utf-8")
                return gubid("graph-apply", name, f"{name}.json", "--brief", status=status)

            author("shop", "library", [
                {"op": "ensure_builtins", "ids": [INT, TEXT]},
                {"op": "library_id", "value": 7003},
                {"op": "aggregate_type", "as": "item", "fields": [field("item_name", "name", TEXT),
                                                                 field("item_count", "count", INT)]},
                {"op": "aggregate_type", "as": "box", "fields": [field("box_item", "item", "item"),
                                                                field("box_size", "size", INT)]},
                {"op": "function", "as": "pack", "result_type": "box", "intention": "Pack.",
                 "arguments": [{"as": "n", "type": TEXT, "intention": "Name."}],
                 "body": [{"op": "aggregate_value", "as": "held", "type": "item",
                           "values": [{"arg": "n"}, {"int": 7}]},
                          {"op": "aggregate_value", "as": "made", "type": "box", "values": ["held", {"int": 2}]},
                          {"op": "return", "value": "made"}]},
                {"op": "function", "as": "units", "result_type": INT, "intention": "Units.",
                 "arguments": [{"as": "given", "type": "box", "intention": "Box."}],
                 "body": [{"op": "aggregate_get", "as": "inner", "value": {"arg": "given"}, "index": "box_item"},
                          {"op": "aggregate_get", "as": "count", "value": "inner", "index": "item_count"},
                          {"op": "return", "value": "count"}]},
                {"op": "export", "node": "pack", "external_id": 1},
                {"op": "export", "node": "units", "external_id": 2}])
            gubid("library-build", "shop", "--name", "shop")
            manifest = "build/compiled-data/shop.library.json"
            described = json.loads(gubid("library-info", manifest))["exports"][1]["parameters"][0]["type"]
            self.assertEqual(described, {"aggregate": [{"aggregate": ["text", "int64"], "names": ["name", "count"]},
                                                       "int64"], "names": ["item", "size"]})
            pack = {"op": "library_function", "as": "pack", "manifest": manifest, "external_id": 1,
                    "result_type_as": "box"}
            units = {"op": "library_function", "as": "units", "manifest": manifest, "external_id": 2,
                     "parameter_types_as": ["box"]}
            read = lambda name, value, index: {"op": "aggregate_get", "as": name, "value": value, "index": index}
            author("app", "executable", [
                {"op": "ensure_builtins", "ids": [INT, TEXT]}, pack, units,
                {"op": "function", "as": "main", "result_type": INT, "intention": "main", "arguments": [], "body": [
                    {"op": "local", "as": "made", "type": "box",
                     "initial": {"call": "pack", "args": [{"text": "bolt"}]}},
                    read("item", {"var": "made"}, "box.item"), read("count", "item", "box.item.count"),
                    {"op": "aggregate_value", "as": "own", "type": "box.item:type",
                     "values": [{"text": "nut"}, {"int": 30}]},
                    {"op": "aggregate_value", "as": "mine", "type": "box", "values": ["own", {"int": 1}]},
                    {"op": "return", "value": {"add": ["count", {"call": "units", "args": ["mine"]}]}}]},
                {"op": "entry", "node": "main"}])
            built = gubid("build", "app", "--name", "app", "--library", manifest)
            executable = built.rsplit("Test executable: ", 1)[1].strip()
            done = subprocess.run([Path(directory, executable)], cwd=directory, capture_output=True, text=True)
            self.assertEqual(done.stdout.strip(), "37", done.stderr)
            self.assertIn("needs one name or null for each parameter",
                          author("short", "executable", [{**units, "parameter_types_as": []}], status=2))
            set_to = lambda value: [{"op": "assign", "variable": "seen", "value": {"int": value}}]
            # The names made for the statement are internal, so --brief does not list them.
            self.assertNotIn("__gubid", author("tidy", "executable", [
                {"op": "ensure_builtins", "ids": [INT]},
                {"op": "function", "as": "main", "result_type": INT, "intention": "main", "arguments": [], "body": [
                    {"op": "local", "as": "seen", "type": INT, "initial": {"int": 0}},
                    {"op": "try_statement", "body": set_to(1), "catches": [{"type": 10, "block": set_to(2)}],
                     "finally": set_to(3)},
                    {"op": "return", "value": {"var": "seen"}}]},
                {"op": "entry", "node": "main"}]))
            self.assertIn("Only a record, list, map or function type of a library can be named",
                          author("plain", "executable", [{**units, "external_id": 2, "parameter_types_as": [None],
                                                         "result_type_as": "count"}], status=2))

    def test_passes_lists_and_maps_across_libraries(self):
        # One module releases what another allocated, also across a shared boundary.
        with tempfile.TemporaryDirectory() as directory:
            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)
            for link in ("static", "shared"):
                with self.subTest(link=link):
                    work = Path(directory, link)
                    work.mkdir()
                    self.assertEqual(self.run_list_library(program, work, link), "42")

    def run_list_library(self, program, work, link):
        def gubid(*arguments):
            done = subprocess.run([program, *arguments], cwd=work, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            return done.stdout

        def author(name, profile, operations):
            gubid("store-init", name)
            Path(work, f"{name}.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": profile, "semantic": True,
                 "operations": [{"op": "ensure_builtins", "ids": [INT, TEXT]}, *operations]}),
                encoding="utf-8")
            gubid("graph-apply", name, f"{name}.json", "--brief")

        def function(name, result, arguments, body):
            return {"op": "function", "as": name, "result_type": result, "intention": name,
                    "arguments": [{"as": a, "type": t, "intention": a} for a, t in arguments], "body": body}

        def lists(alias, do, kind, *args):
            return {"op": "list", "as": alias, "do": do, "type": kind, "args": list(args)}

        def maps(alias, do, *args):
            return {"op": "map", "as": alias, "do": do, "type": "table", "args": list(args)}

        def local(name, kind, initial):
            return {"op": "local", "as": name, "type": kind, "initial": initial}

        author("shop", "library", [
            {"op": "library_id", "value": 7004},
            {"op": "list_type", "as": "words", "element": TEXT},
            {"op": "map_type", "as": "table", "key": TEXT, "value": INT},
            function("make", "words", [("first", TEXT)], [
                lists("new", "new", "words"), local("made", "words", "new"),
                lists("one", "push", "words", {"var": "made"}, {"arg": "first"}),
                lists("two", "push", "words", {"var": "made"}, {"text": "nut"}),
                {"op": "return", "value": {"var": "made"}}]),
            function("positions", "table", [("given", "words")], [
                maps("empty", "new"), local("found", "table", "empty"),
                lists("word", "get", "words", {"arg": "given"}, {"int": 1}),
                maps("put", "set", {"var": "found"}, "word", {"int": 40}),
                # The library releases the list its consumer passed.
                lists("done", "release", "words", {"arg": "given"}),
                {"op": "return", "value": {"var": "found"}}]),
            {"op": "export", "node": "make", "external_id": 1},
            {"op": "export", "node": "positions", "external_id": 2}])
        gubid("library-build", "shop", "--name", "shop", "--link", link)
        manifest = "build/compiled-data/shop.library.json"
        author("app", "executable", [
            {"op": "library_function", "as": "make", "manifest": manifest, "external_id": 1,
             "result_type_as": "words"},
            {"op": "library_function", "as": "positions", "manifest": manifest, "external_id": 2,
             "result_type_as": "table"},
            function("main", INT, [], [
                local("made", "words", {"call": "make", "args": [{"text": "bolt"}]}),
                lists("length", "length", "words", {"var": "made"}), local("count", INT, "length"),
                local("found", "table", {"call": "positions", "args": [{"var": "made"}]}),
                maps("where", "get", {"var": "found"}, {"text": "nut"}), local("at", INT, "where"),
                # The consumer releases the map the library built.
                maps("done", "release", {"var": "found"}),
                {"op": "return", "value": {"add": [{"var": "count"}, {"var": "at"}]}}]),
            {"op": "entry", "node": "main"}])
        built = gubid("build", "app", "--name", "app", "--library", manifest)
        executable = built.rsplit("Test executable: ", 1)[1].strip()
        done = subprocess.run([Path(work, executable)], cwd=work, capture_output=True, text=True)
        return done.stdout.strip()

    def test_passes_function_values_across_libraries(self):
        with tempfile.TemporaryDirectory() as directory:
            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)
            for link in ("static", "shared"):
                with self.subTest(link=link):
                    work = Path(directory, link)
                    work.mkdir()
                    # 8111 + 22 + 8042 + 7 + 5
                    self.assertEqual(self.run_function_library(program, work, link), "16187\n")

    def run_function_library(self, program, work, link):
        def gubid(*arguments):
            done = subprocess.run([program, *arguments], cwd=work, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            return done.stdout

        def author(name, profile, operations):
            gubid("store-init", name)
            Path(work, f"{name}.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": profile, "semantic": True,
                 "operations": [{"op": "ensure_builtins", "ids": [INT, TEXT]}, *operations]}),
                encoding="utf-8")
            gubid("graph-apply", name, f"{name}.json", "--brief")

        def function(name, result, arguments, body):
            return {"op": "function", "as": name, "result_type": result, "intention": name,
                    "arguments": [{"as": a, "type": t, "intention": a} for a, t in arguments], "body": body}

        def local(name, kind, initial):
            return {"op": "local", "as": name, "type": kind, "initial": initial}

        def give(value):
            return {"op": "return", "value": value}

        def applied(alias, value, *args):
            return {"op": "call_value", "as": alias, "value": value, "args": list(args)}

        def lists(alias, do, kind, *args):
            return {"op": "list", "as": alias, "do": do, "type": kind, "args": list(args)}

        unary = {"op": "function_type", "as": "unary", "parameters": [INT], "result": INT, "intention": "f"}
        author("shop", "library", [
            {"op": "library_id", "value": 7005}, unary,
            {"op": "list_type", "as": "steps", "element": "unary"},
            {"op": "aggregate_type", "as": "rule", "fields": [field("rule_run", "run", "unary")]},
            function("apply", INT, [("f", "unary"), ("given", INT)], [
                applied("result", {"arg": "f"}, {"arg": "given"}), give("result")]),
            {**function("adder", "unary", [("n", INT)], []), "body_as": "adder_body",
             "return_as": "adder_ghost", "return_argument_as": "adder_result",
             "result_intention": "v", "return_argument_intention": "v"},
            {"op": "function", "as": "add_n", "result_type": INT, "intention": "add",
             "body_as": "add_body", "return_as": "add_ghost", "return_argument_as": "add_result",
             "result_intention": "v", "return_argument_intention": "v",
             "arguments": [{"as": "x", "type": INT, "intention": "x"}]},
            {"op": "return", "as": "add_give", "ghost": "add_ghost", "block": "add_body", "position": 0,
             "definition": "add_result", "value": {"add": [{"arg": "x"}, {"arg": "n"}]}},
            {"op": "function_value", "as": "made", "function": "add_n", "type": "unary"},
            {"op": "return", "as": "adder_give", "ghost": "adder_ghost", "block": "adder_body",
             "position": 0, "definition": "adder_result", "value": "made"},
            function("chain", INT, [("fs", "steps"), ("start", INT)], [
                lists("count", "length", "steps", {"arg": "fs"}),
                local("i", INT, {"int": 0}), local("acc", INT, {"arg": "start"}),
                {"op": "while", "condition": {"less": [{"var": "i"}, "count"]}, "body": [
                    lists("step", "get", "steps", {"arg": "fs"}, {"var": "i"}),
                    local("held", "unary", "step"),
                    applied("next", {"var": "held"}, {"var": "acc"}),
                    {"op": "assign", "variable": "acc", "value": "next"},
                    {"op": "assign", "variable": "i", "value": {"add": [{"var": "i"}, {"int": 1}]}}]},
                give({"var": "acc"})]),
            function("rule_of", "rule", [("bound", INT)], [
                {"op": "aggregate_value", "as": "made_rule", "type": "rule",
                 "values": [{"call": "adder", "args": [{"arg": "bound"}]}]},
                give("made_rule")]),
            *[{"op": "export", "node": name, "external_id": number} for number, name in
              enumerate(["apply", "adder", "chain", "rule_of"], 1)]])
        gubid("library-build", "shop", "--name", "shop", "--link", link)
        manifest = "build/compiled-data/shop.library.json"
        imported = lambda name, number, **names: {
            "op": "library_function", "as": name, "manifest": manifest, "external_id": number, **names}
        author("app", "executable", [
            imported("apply", 1, parameter_types_as=["unary", None]),
            imported("adder", 2, result_type_as="step"),
            imported("chain", 3, parameter_types_as=["steps", None]),
            imported("rule_of", 4, result_type_as="rule"),
            function("twice", INT, [("v", INT)], [give({"multiply": [{"arg": "v"}, {"int": 2}]})]),
            function("fail", INT, [("w", INT)], [
                {"op": "require", "condition": {"less": [{"arg": "w"}, {"int": 0}]}, "exception": 10},
                give({"arg": "w"})]),
            {"op": "function_value", "as": "twice_value", "function": "twice", "type": "unary"},
            {"op": "function_value", "as": "twice_again", "function": "twice", "type": "unary"},
            {"op": "function_value", "as": "fail_value", "function": "fail", "type": "step"},
            function("caught", INT, [], [
                {"op": "try_statement",
                 "body": [give({"call": "apply", "args": ["fail_value", {"int": 1}]})],
                 "catches": [{"type": 10, "block": [give({"int": 5})]}]},
                give({"int": 0})]),
            function("main", INT, [], [
                local("eight", "step", {"call": "adder", "args": [{"int": 8000}]}),
                lists("new_list", "new", "steps"), local("fs", "steps", "new_list"),
                lists("push_a", "push", "steps", {"var": "fs"}, "twice_value"),
                lists("push_b", "push", "steps", {"var": "fs"}, {"var": "eight"}),
                local("a", INT, {"call": "apply", "args": [{"var": "eight"}, {"int": 111}]}),
                local("b", INT, {"call": "apply", "args": ["twice_again", {"int": 11}]}),
                local("c", INT, {"call": "chain", "args": [{"var": "fs"}, {"int": 21}]}),
                local("r", "rule", {"call": "rule_of", "args": [{"int": 3}]}),
                {"op": "aggregate_get", "as": "run", "value": {"var": "r"}, "index": "rule.run"},
                local("held", "step", "run"),
                applied("seven", {"var": "held"}, {"int": 4}),
                local("e", INT, {"call": "caught", "args": []}),
                # The program releases the closure the library made.
                lists("done", "release", "step", {"var": "eight"}),
                give({"add": [{"add": [{"var": "a"}, {"var": "b"}]},
                              {"add": [{"var": "c"}, {"add": ["seven", {"var": "e"}]}]}]})]),
            {"op": "entry", "node": "main"}])
        built = gubid("build", "app", "--name", "app", "--library", manifest)
        executable = built.rsplit("Test executable: ", 1)[1].strip()
        return subprocess.run([Path(work, executable)], cwd=work, capture_output=True, text=True).stdout

    def test_catches_the_exception_types_of_libraries_by_name(self):
        # Only the compiler written in GUBID publishes a library's own exception types.
        with tempfile.TemporaryDirectory() as directory:
            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*arguments):
                done = subprocess.run([program, *arguments], cwd=directory, capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                return done.stdout

            def author(name, profile, operations):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": profile, "semantic": True,
                     "operations": operations}), encoding="utf-8")
                return json.loads(gubid("graph-apply", name, f"{name}.json", "--brief"))["aliases"]

            def manifest(name):
                return f"build/compiled-data/{name}.library.json"

            def imported(alias, name, node):
                return {"op": "library_exception", "as": alias, "manifest": manifest(name), "id": node}

            def function(name, body):
                return {"op": "function", "as": name, "result_type": INT, "intention": name,
                        "arguments": [{"as": "n", "type": INT, "intention": "Number."}], "body": body}

            def require(bound, exception):
                return {"op": "require", "condition": {"less": [{"int": bound}, {"arg": "n"}]},
                        "exception": exception}

            def give(value):
                return {"op": "return", "value": value}

            stock = author("stock", "library", [
                {"op": "library_id", "value": 7001},
                {"op": "exception_type", "as": "stock_error", "parent": 6, "intention": "Stock failed."},
                {"op": "exception_type", "as": "shortage", "parent": "stock_error", "intention": "Too few."},
                function("take", [require(0, "shortage"), require(-10, "stock_error"), give({"arg": "n"})]),
                {"op": "export", "node": "take", "external_id": 1}])
            gubid("library-build", "stock", "--name", "stock")
            take = {"op": "library_function", "as": "take", "manifest": manifest("stock"), "external_id": 1}
            shop = author("shop", "library", [
                {"op": "library_id", "value": 7002},
                {"op": "ensure_builtins", "ids": [INT]}, take,
                imported("stock", "stock", stock["stock_error"]),
                {"op": "exception_type", "as": "order_error", "parent": "stock", "intention": "Order failed."},
                function("order", [require(-100, "order_error"),
                                   give({"call": "take", "args": [{"arg": "n"}]})]),
                {"op": "export", "node": "order", "external_id": 1}])
            gubid("library-build", "shop", "--name", "shop", "--library", manifest("stock"))
            listed = json.loads(Path(directory, manifest("shop")).read_text(encoding="utf-8"))["exceptions"]
            codes = {entry["intention"]: entry["code"] for entry in listed}
            self.assertEqual(codes["Order failed."], 7002 * 2**32 + shop["order_error"])
            self.assertEqual(codes["Stock failed."], 7001 * 2**32 + stock["stock_error"])
            stock_in_shop = next(entry["id"] for entry in listed if entry["intention"] == "Stock failed.")

            catches = [{"type": "short", "block": [give({"int": 100})]},
                       {"type": "stock", "block": [give({"int": 200})]}]
            call = lambda number: {"call": "one", "args": [{"int": number}]}
            author("app", "executable", [
                {"op": "ensure_builtins", "ids": [INT]},
                {"op": "library_function", "as": "order", "manifest": manifest("shop"), "external_id": 1},
                imported("short", "stock", stock["shortage"]),
                imported("stock", "shop", stock_in_shop),
                function("one", [{"op": "try_statement",
                                  "body": [give({"call": "order", "args": [{"arg": "n"}]})],
                                  "catches": catches}, give({"int": 0})]),
                {"op": "function", "as": "main", "result_type": INT, "intention": "main", "arguments": [],
                 "body": [give({"add": [call(-5), {"add": [call(-500), call(3)]}]})]},
                {"op": "entry", "node": "main"}])
            built = gubid("build", "app", "--name", "app", "--library", manifest("shop"))
            executable = built.rsplit("Test executable: ", 1)[1].strip()
            done = subprocess.run([program, "function-show", "app", "main"], cwd=directory,
                                  capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stderr.split(",")[0]),
                             (2, "Error: NODE must be a node number or a name such as f12"))
            # Child type by name, a type the program never names by its parent, and a normal call.
            self.assertEqual(subprocess.run([str(Path(directory, executable))], capture_output=True,
                                            text=True, check=True).stdout, "303\n")


if __name__ == "__main__":
    unittest.main()
