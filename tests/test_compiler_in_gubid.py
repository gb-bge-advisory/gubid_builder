import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import compile_c
from gubid.native_build import build_compiler
from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_compiler import OUTPUT, PROGRAM
from scripts.generate_inspector import build as generate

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


@unittest.skipUnless(CC and AR, "C toolchain required")
class CompilerInGubidTests(unittest.TestCase):
    def test_committed_program_is_what_its_generator_authors(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(OUTPUT.read_text(encoding="utf-8"), generate(directory, cc=CC, ar=AR, **PROGRAM))

    def test_writes_the_c_of_the_python_compiler_or_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            compiler = build_compiler(Path(directory, "tool"), cc=CC, ar=AR)

            def author(name, operations):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": operations}), encoding="utf-8")
                return json.loads(gubid("graph-apply", name, f"{name}.json").stdout)["aliases"]

            def compile_both(name):
                output = Path(directory, f"{name}.c")
                done = subprocess.run([compiler, name, output.name], cwd=directory, capture_output=True)
                gubid("store-export", name, f"{name}.sqlite")
                return done, output

            for name, operations in PROGRAMS.items():
                with self.subTest(name):
                    author(name, operations)
                    done, output = compile_both(name)
                    self.assertEqual((done.returncode, done.stderr), (0, b""))
                    self.assertEqual(output.read_bytes().decode(),
                                     compile_c(Path(directory, f"{name}.sqlite")))

            author("guarded", [
                {"op": "ensure_builtins", "ids": [INT, BUILTINS["aggregate_get"]]},
                {"op": "aggregate_type", "as": "pair", "fields": [INT, INT]},
                function("main"), constant("one", 1),
                {"op": "aggregate_value", "as": "both", "type": "pair", "values": ["one", "one"]},
                {"op": "aggregate_get", "as": "first", "value": "both", "index": "one"},
                give("main", "first"), {"op": "entry", "node": "main"},
            ])
            done, output = compile_both("guarded")
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"gubid-compile: node ", done.stderr)
            self.assertIn(b"not supported", done.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
