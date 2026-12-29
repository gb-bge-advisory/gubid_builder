import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")

OPERATIONS = [
    {"op": "ensure_builtins", "ids": [1, 19, 23]},
    *({"op": "standard_function", "as": name, "library_id": 84, "external_id": number,
       "parameters": ["Input."] * parameters, "result": "Output."}
      for name, number, parameters in (("count", 1, 0), ("argument", 2, 1), ("output", 3, 1),
                                       ("error", 4, 1), ("input", 5, 0), ("format", 6, 1),
                                       ("parse", 7, 1))),
    {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
     "return_argument_as": "returned", "result_type": 1, "arguments": [],
     "intention": "Add the numbers given after a label; echo standard input without arguments.",
     "result_intention": "Exit status: the sum.", "return_argument_intention": "Exit status."},
    {"op": "entry", "node": "main"},
    {"op": "local", "as": "total", "type": 1, "initial": {"int": 0}, "block": "body", "position": 0,
     "intention": "Sum of the numbers."},
    {"op": "node", "as": "empty", "kind": 4},
    {"op": "node", "as": "full", "kind": 4},
    {"op": "if", "as": "choose", "condition": {"equal": [{"call": "count", "args": []}, {"int": 0}]},
     "then": "empty", "else": "full", "block": "body", "position": 1},
    {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
     "value": {"var": "total"}, "block": "body", "position": 2},
    {"op": "call_inferred", "as": "echo", "function": "output",
     "arguments": [{"value": {"call": "input", "args": []}}], "block": "empty", "position": 0},
    {"op": "call_inferred", "as": "label", "function": "error",
     "arguments": [{"value": {"call": "argument", "args": [{"int": 0}]}}], "block": "full", "position": 0},
    {"op": "local", "as": "i", "type": 1, "initial": {"int": 1}, "block": "full", "position": 1,
     "intention": "Argument being added."},
    {"op": "node", "as": "loop_body", "kind": 4},
    {"op": "while", "as": "loop",
     "condition": {"less": [{"var": "i"}, {"call": "count", "args": []}]},
     "body": "loop_body", "break_as": "stop", "continue_as": "next", "block": "full", "position": 2},
    {"op": "assign", "as": "add", "variable": "total", "block": "loop_body", "position": 0,
     "value": {"add": [{"var": "total"},
                       {"call": "parse", "args": [{"call": "argument", "args": [{"var": "i"}]}]}]}},
    {"op": "assign", "as": "advance", "variable": "i", "value": {"add": [{"var": "i"}, {"int": 1}]},
     "block": "loop_body", "position": 1},
    {"op": "call_inferred", "as": "print", "function": "output",
     "arguments": [{"value": {"call": "format", "args": [{"var": "total"}]}}],
     "block": "full", "position": 3},
]


@unittest.skipUnless(CC and AR, "C toolchain required")
class ProcessLibraryTests(unittest.TestCase):
    def test_program_reads_arguments_and_input_writes_streams_and_sets_exit_status(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                               capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            gubid("store-init", "program")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": OPERATIONS}), encoding="utf-8")
            gubid("graph-apply", "program", "batch.json")
            for linkage in ("static", "shared"):
                with self.subTest(linkage):
                    gubid("build", "program", "--name", linkage, "--link", linkage)
                    program = next(Path(directory, "build", "test-versions").glob(f"{linkage}*"))

                    def run(*arguments, data=b""):
                        done = subprocess.run([program, *arguments], input=data, capture_output=True)
                        return done.returncode, done.stdout, done.stderr

                    self.assertEqual(run("é 漢 *", "40", "2"), (42, b"42", "é 漢 *".encode()))
                    # Binary streams: no newline translation, and input longer than one read.
                    data = "line é\n".encode() * 2000
                    self.assertEqual(run(data=data), (0, data, b""))
                    status, output, error = run("", "300")
                    self.assertEqual((status, output), (1, b"300"))
                    self.assertIn(b"exit status 300 is outside 0..255", error)
                    status, output, error = run("", "12x")
                    self.assertEqual((status, output), (1, b""))
                    self.assertIn(b"exception 18", error)

    def test_program_runs_another_program_without_a_shell(self):
        # Quotes, spaces, backslashes and an empty argument must reach the child unchanged.
        arguments = ["a b", 'say "hi"', "back\\slash\\", "", "é"]
        script = "import sys; sys.stdout.buffer.write(repr(sys.argv[1:]).encode()); sys.exit(7)"

        def operations(command):
            return [
                {"op": "ensure_builtins", "ids": [1, 16, 19, 23]},
                {"op": "standard_function", "as": "run", "library_id": 84, "external_id": 8,
                 "parameters": ["Command."], "result": "Exit status."},
                {"op": "standard_function", "as": "bytes_of", "library_id": 3, "external_id": 10,
                 "parameters": ["Text."], "result": "Bytes."},
                {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
                 "return_argument_as": "returned", "result_type": 1, "arguments": [],
                 "intention": "Run the program and return its status.",
                 "result_intention": "Exit status.", "return_argument_intention": "Exit status."},
                {"op": "entry", "node": "main"},
                {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                 "block": "body", "position": 0, "value": {"call": "run", "args": [
                     {"call": "bytes_of", "args": [{"text": "".join(f"{part}\0" for part in command)}]}]}},
            ]

        with tempfile.TemporaryDirectory() as directory:
            def gubid(*values):
                subprocess.run([sys.executable, "-m", "gubid", *values], cwd=directory, check=True,
                               capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            def run(name, command):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": operations(command)}), encoding="utf-8")
                gubid("graph-apply", name, f"{name}.json")
                gubid("build", name, "--name", name)
                program = next(Path(directory, "build", "test-versions").glob(f"{name}*"))
                return subprocess.run([program], capture_output=True)

            done = run("child", [sys.executable, "-c", script, *arguments])
            self.assertEqual((done.returncode, done.stdout.decode()), (7, repr(arguments)))
            done = run("missing", ["gubid-no-such-program"])
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"exception 12", done.stderr)


if __name__ == "__main__":
    unittest.main()
