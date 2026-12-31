"""The command-line library shipped in libraries/cli.json, used by an interactive program."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
EXPORTS = {"command": 1, "ask": 2, "word_count": 3, "word": 4, "option": 5, "table": 6, "flag": 7}


def repl():
    """Echo each command's words and options until `quit`, then print a table."""
    def show(name, block, position, value):
        return {**say(name, value), "block": block, "position": position}

    setup = [
        {"op": "ensure_builtins", "ids": [19, 23]},
        {"op": "standard_function", "as": "as_bytes", "library_id": 3, "external_id": 10},
        {"op": "standard_function", "as": "equals", "library_id": 3, "external_id": 8},
        {"op": "node", "as": "turn", "kind": 4},
    ]
    command = {"var": "typed"}
    turn = [
        show("first", "turn", 1, call("word", command, {"int": 1})),
        show("sep1", "turn", 2, {"text": "|"}),
        show("named", "turn", 3, call("option", command, {"text": "limit"})),
        show("sep2", "turn", 4, {"text": "|"}),
        show("short", "turn", 5, call("option", command, {"text": "n"})),
        show("sep3", "turn", 6, {"text": "|"}),
        show("switched", "turn", 7, call("format", call("flag", command, {"text": "all"}))),
        show("sep4", "turn", 8, {"text": "|"}),
        show("counted", "turn", 9, call("format", call("word_count", command))),
        show("end", "turn", 10, {"text": "\n"}),
    ]
    condition = {"equal": [call("equals", call("as_bytes", command), call("as_bytes", {"text": "quit"})),
                           {"int": 0}]}
    statements = [
        {"op": "local", "as": "typed", "type": 5, "initial": call("command", {"text": "> "}),
         "intention": "Command being run."},
        {"op": "while", "as": "loop", "condition": condition, "body": "turn", "break_as": "stop",
         "continue_as": "next"},
        say("asked", call("ask", {"text": "Name? "})),
        say("gap", {"text": "\n"}),
        say("aligned", call("table", {"text": "name\tqty\néclair\t3\nx\t12\n"})),
    ]
    again = {"op": "assign", "as": "reread", "variable": "typed", "value": call("command", {"text": "> "}),
             "block": "turn", "position": 11}
    batch = program(statements, [(name, "out/compiled-data/cli.library.json", number)
                                 for name, number in EXPORTS.items()], setup)
    batch["operations"] += [*turn, again]
    return batch


@unittest.skipUnless(CC and AR, "C toolchain required")
class CliLibraryTests(unittest.TestCase):
    def test_interactive_program(self):
        with tempfile.TemporaryDirectory() as directory:
            tool = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)
            workspace = Workspace(directory, tool)
            library = json.loads((ROOT / "libraries" / "cli.json").read_text(encoding="utf-8"))
            manifest = workspace.library("cli", library)
            workspace.gubid("store-init", "app")
            workspace.apply("app", repl())
            workspace.gubid("build", "app", "--name", "app", "--output", "out", "--library", manifest)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            typed = ('show "big red" limit=5 x\r\n\nlimit= a="b c" limit=7\n'
                     '--limit 9 -n -5 --all\n--limit=3 -n --all\n--all=no --limit\nquit\nAda')
            result = subprocess.run([str(executable)], input=typed.encode(), capture_output=True, check=True)
            self.assertEqual(result.stdout.decode().replace("\r\n", "\n"),
                             "> big red|5||0|4\n"
                             "> |||0|0\n"
                             "> a=b c|7||0|3\n"
                             "> 9|9|-5|1|5\n"
                             "> -n|3||1|3\n"
                             "> --limit|||1|2\n"
                             "> Name? Ada\n"
                             "name    qty\néclair  3\nx       12\n")

    def test_program_arguments_read_as_a_line(self):
        with tempfile.TemporaryDirectory() as directory:
            tool = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)
            workspace = Workspace(directory, tool)
            library = json.loads((ROOT / "libraries" / "cli.json").read_text(encoding="utf-8"))
            manifest = workspace.library("cli", library)
            workspace.gubid("store-init", "app")
            line = {"var": "line"}
            statements = [
                {"op": "local", "as": "line", "type": 5, "initial": call("arguments_line"),
                 "intention": "The arguments."},
                say("in", call("option", line, {"text": "input"})),
                say("a", {"text": "|"}),
                say("low", call("option", line, {"text": "min"})),
                say("b", {"text": "|"}),
                say("all", call("format", call("flag", line, {"text": "all"}))),
                say("c", {"text": "|"}),
                say("words", call("format", call("word_count", line))),
            ]
            exports = [(name, "out/compiled-data/cli.library.json", number)
                       for name, number in {**EXPORTS, "arguments_line": 8}.items()]
            workspace.apply("app", program(statements, exports))
            workspace.gubid("build", "app", "--name", "app", "--output", "out", "--library", manifest)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            done = subprocess.run([str(executable), "--input", "my file.txt", "--min=-2.5", "--all", ""],
                                  capture_output=True, check=True)
            self.assertEqual(done.stdout.decode(), "my file.txt|-2.5|1|5")
            refused = subprocess.run([str(executable), 'say "hi"'], capture_output=True)
            self.assertEqual(refused.returncode, 1)
            self.assertIn(b"exception 16 (bounds)", refused.stderr)
