import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest

from tests.seed import build_gubid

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
    def test_program_reads_standard_input_line_by_line(self):
        operations = [
            {"op": "ensure_builtins", "ids": [1, 23]},
            *({"op": "standard_function", "as": name, "library_id": 84, "external_id": number}
              for name, number in (("output", 3), ("read_line", 17))),
            {"op": "standard_function", "as": "size", "library_id": 3, "external_id": 3},
            {"op": "standard_function", "as": "utf8", "library_id": 3, "external_id": 10},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "returned", "result_type": 1, "arguments": [], "intention": "Show each line.",
             "result_intention": "Status.", "return_argument_intention": "Status."},
            {"op": "local", "as": "line", "type": 5, "initial": {"call": "read_line", "args": []},
             "block": "body", "position": 0, "intention": "Current line."},
            {"op": "node", "as": "each", "kind": 4},
            {"op": "while", "as": "loop", "body": "each", "break_as": "stop", "continue_as": "next",
             "condition": {"greater": [{"call": "size", "args": [{"call": "utf8", "args": [{"var": "line"}]}]},
                                       {"int": 0}]}, "block": "body", "position": 1},
            {"op": "call_inferred", "as": "open", "function": "output", "arguments": [{"value": {"text": "["}}],
             "block": "each", "position": 0},
            {"op": "call_inferred", "as": "show", "function": "output", "arguments": [{"value": {"var": "line"}}],
             "block": "each", "position": 1},
            {"op": "call_inferred", "as": "close", "function": "output", "arguments": [{"value": {"text": "]"}}],
             "block": "each", "position": 2},
            {"op": "assign", "as": "advance", "variable": "line", "value": {"call": "read_line", "args": []},
             "block": "each", "position": 3},
            {"op": "return", "as": "done", "ghost": "return", "definition": "returned", "value": {"int": 0},
             "block": "body", "position": 2},
            {"op": "entry", "node": "main"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            tool = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*arguments):
                subprocess.run([tool, *arguments], cwd=directory, check=True, capture_output=True)

            gubid("store-init", "program")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": operations}), encoding="utf-8")
            gubid("graph-apply", "program", "batch.json")
            gubid("build", "program", "--name", "lines")
            program = next(Path(directory, "build", "test-versions").glob("lines*"))
            data = ("first\r\né 漢\n\n" + "x" * 5000 + "\nlast").encode()
            done = subprocess.run([program], input=data, capture_output=True, check=True)
            self.assertEqual(done.stdout, ("[first\n][é 漢\n][\n][" + "x" * 5000 + "\n][last]").encode())

    def test_program_reads_single_keys_in_full_screen_mode(self):
        def native(name, number):
            return {"op": "standard_function", "as": name, "library_id": 84, "external_id": number}

        def say(name, value, block, position):
            return {"op": "call_inferred", "as": name, "function": "output",
                    "arguments": [{"value": value}], "block": block, "position": position}

        def number(name, argument):
            return {"call": "format", "args": [{"call": name, "args": [{"int": argument}]}]}

        key = {"call": "read_key", "args": []}
        operations = [
            {"op": "ensure_builtins", "ids": [1, 23]},
            native("output", 3), native("format", 6), native("full_screen", 18), native("read_key", 19),
            native("terminal_size", 20),
            {"op": "standard_function", "as": "size", "library_id": 3, "external_id": 3},
            {"op": "standard_function", "as": "utf8", "library_id": 3, "external_id": 10},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "returned", "result_type": 1, "arguments": [], "intention": "Show each key.",
             "result_intention": "Status.", "return_argument_intention": "Status."},
            say("terminal", number("full_screen", 1), "body", 0),
            say("rows", number("terminal_size", 0), "body", 1),
            say("columns", number("terminal_size", 1), "body", 2),
            {"op": "local", "as": "pressed", "type": 5, "initial": key, "block": "body", "position": 3,
             "intention": "Current key."},
            {"op": "node", "as": "each", "kind": 4},
            {"op": "while", "as": "loop", "body": "each", "break_as": "stop", "continue_as": "next",
             "condition": {"greater": [{"call": "size", "args": [{"call": "utf8", "args": [{"var": "pressed"}]}]},
                                       {"int": 0}]}, "block": "body", "position": 4},
            say("open", {"text": "["}, "each", 0),
            say("show", {"var": "pressed"}, "each", 1),
            say("close", {"text": "]"}, "each", 2),
            {"op": "assign", "as": "advance", "variable": "pressed", "value": key, "block": "each", "position": 3},
            say("restored", number("full_screen", 0), "body", 5),
            {"op": "return", "as": "done", "ghost": "return", "definition": "returned", "value": {"int": 0},
             "block": "body", "position": 6},
            {"op": "entry", "node": "main"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            tool = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*arguments):
                subprocess.run([tool, *arguments], cwd=directory, check=True, capture_output=True)

            gubid("store-init", "program")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": operations}), encoding="utf-8")
            gubid("graph-apply", "program", "batch.json")
            gubid("build", "program", "--name", "keys")
            program = next(Path(directory, "build", "test-versions").glob("keys*"))
            data = "aé漢\r\t\x7f\x01\x1b[A\x1b[B\x1b[C\x1b[D\x1bOH\x1b[4~\x1b[3~\x1b[5~\x1b[6~\x1b[99~\x1bq\x1b".encode()
            done = subprocess.run([program], input=data, capture_output=True, check=True)
            names = ["a", "é", "漢", "enter", "tab", "backspace", "ctrl-a", "up", "down", "right", "left",
                     "home", "end", "delete", "page_up", "page_down", "unknown", "escape", "q", "escape"]
            # Without a terminal nothing is switched, and the size is 24 by 80.
            self.assertEqual(done.stdout.decode(), "02480" + "".join(f"[{name}]" for name in names) + "0")
            if os.name == "posix":
                self.check_terminal(program)

    def check_terminal(self, program):
        import fcntl
        import pty
        import struct
        import termios

        leader, follower = pty.openpty()
        try:
            fcntl.ioctl(follower, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
            before = termios.tcgetattr(follower)
            process = subprocess.Popen([program], stdin=follower, stdout=follower, stderr=follower)
            seen = bytearray()

            def wait_for(marker):
                while marker not in seen:
                    self.assertTrue(select.select([leader], [], [], 10)[0], bytes(seen))
                    seen.extend(os.read(leader, 1024))

            wait_for(b"\x1b[?1049h\x1b[?25l130100")
            # One key without Enter, then a lone escape, which must not wait for more bytes.
            os.write(leader, b"x")
            wait_for(b"[x]")
            os.write(leader, b"\x1b")
            wait_for(b"[escape]")
            os.write(leader, b"\x1b[A")
            wait_for(b"[up]")
            self.assertFalse(termios.tcgetattr(follower)[3] & (termios.ICANON | termios.ECHO))
            # Ctrl-C stops the program and gives the terminal back as it was.
            process.send_signal(signal.SIGINT)
            wait_for(b"\x1b[?25h\x1b[?1049l")
            self.assertEqual(process.wait(timeout=10), -signal.SIGINT)
            after = termios.tcgetattr(follower)
            # PENDIN is state the kernel sets itself (macOS, on return to line mode), not a setting.
            after[3] = after[3] & ~termios.PENDIN | before[3] & termios.PENDIN
            self.assertEqual(after, before)
        finally:
            os.close(leader)
            os.close(follower)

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

    def test_program_exchanges_lines_with_a_running_program(self):
        script = ("import sys; [sys.stdout.buffer.write(line.upper().replace(b'\\n', b'\\r\\n')) "
                  "and sys.stdout.buffer.flush() for line in iter(sys.stdin.buffer.readline, b'stop\\n')]; "
                  "sys.exit(3)")

        def operations(command, lines):
            result = [
                {"op": "ensure_builtins", "ids": [1, 23]},
                *({"op": "standard_function", "as": name, "library_id": 84, "external_id": number}
                  for name, number in (("output", 3), ("start", 21), ("write", 22), ("read", 23), ("close", 24))),
                {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
                 "return_argument_as": "returned", "result_type": 1, "arguments": [],
                 "intention": "Exchange lines with a program.", "result_intention": "Its exit status.",
                 "return_argument_intention": "Exit status."},
                {"op": "entry", "node": "main"},
                {"op": "local", "as": "child", "type": 1, "block": "body", "position": 0,
                 "initial": {"call": "start", "args": [{"text": command}]}, "intention": "Running program."},
            ]
            read = {"call": "read", "args": [{"var": "child"}]}
            steps = []
            for line in lines:
                steps.append(("write", [{"text": line}, {"var": "child"}]))
                steps.append(("output", [read]))
            steps += [("write", [{"text": "stop\n"}, {"var": "child"}]), ("output", [{"text": "["}]),
                      ("output", [read]), ("output", [{"text": "]"}])]
            for position, (function, values) in enumerate(steps, 1):
                result.append({"op": "call_inferred", "as": f"step{position}", "function": function,
                               "arguments": [{"value": value} for value in values],
                               "block": "body", "position": position})
            result.append({"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                           "block": "body", "position": len(steps) + 1,
                           "value": {"call": "close", "args": [{"var": "child"}]}})
            return result

        with tempfile.TemporaryDirectory() as directory:
            tool = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*values):
                subprocess.run([tool, *values], cwd=directory, check=True, capture_output=True)

            def run(name, command, lines):
                gubid("store-init", name)
                Path(directory, f"{name}.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": operations(command, lines)}), encoding="utf-8")
                gubid("graph-apply", name, f"{name}.json")
                gubid("build", name, "--name", name)
                program = next(Path(directory, "build", "test-versions").glob(f"{name}*"))
                return subprocess.run([program], capture_output=True, timeout=30)

            done = run("talk", f"{sys.executable}\n-c\n{script}\n", ["é one\n", "x" * 9000 + "\n"])
            self.assertEqual((done.returncode, done.stdout.decode()),
                             (3, "é ONE\n" + "X" * 9000 + "\n[]"))
            done = run("absent", "gubid-no-such-program", [])
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"exception 12", done.stderr)


if __name__ == "__main__":
    unittest.main()
