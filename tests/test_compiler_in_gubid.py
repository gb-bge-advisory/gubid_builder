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
from scripts.generate_compiler import OUTPUT, PROGRAM
from scripts.generate_inspector import build as generate

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")

INT = 1


def constant(alias, value):
    return {"op": "node", "as": alias, "kind": 15, "value": value, "intention": "A constant."}


def function(name, arguments=()):
    return {"op": "function", "as": name, "body_as": f"{name}_body", "return_as": f"{name}_return",
            "return_argument_as": f"{name}_result", "result_type": INT, "intention": f"Function {name}.",
            "result_intention": "The value.", "return_argument_intention": "The value.",
            "arguments": [{"as": argument, "type": INT, "intention": "An operand."} for argument in arguments]}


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

            author("loop", [
                {"op": "ensure_builtins", "ids": [INT]}, function("main"),
                {"op": "local", "as": "count", "type": INT, "initial": {"int": 1}, "block": "main_body",
                 "position": 0, "intention": "A variable."},
                give("main", {"var": "count"}, position=1), {"op": "entry", "node": "main"},
            ])
            done, output = compile_both("loop")
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"gubid-compile: node ", done.stderr)
            self.assertIn(b"not supported", done.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
