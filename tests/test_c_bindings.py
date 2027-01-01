"""Libraries that call C functions: the C math library and SQLite (op `c_call`)."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.seed import build_gubid

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
INT, TEXT, BYTES, FLOAT = 1, 5, 15, 128


def function(name, parameters, result, header, link, symbol, mode, arguments, number=None):
    """A library function whose body is one C call, exported as `number`."""
    operations = [
        {"op": "function", "as": name, "body_as": name + "_body", "return_as": name + "_return",
         "return_argument_as": name + "_returned", "result_type": result,
         "arguments": [{"as": f"{name}_{p}", "type": t, "intention": f"Parameter {p}."} for p, t in parameters],
         "intention": f"C function {symbol}.", "result_intention": "Result.",
         "return_argument_intention": "Result."},
        {"op": "c_call", "as": name + "_call", "type": result, "intention": f"Call {symbol}.",
         "args": [{"text": header}, {"text": link}, {"text": symbol}, {"text": mode}, *arguments(name)]},
        {"op": "return", "as": name + "_done", "ghost": name + "_return", "definition": name + "_returned",
         "value": name + "_call", "block": name + "_body", "position": 0},
    ]
    if number is not None:
        operations.append({"op": "export", "node": name, "external_id": number})
    return operations


def arg(parameter):
    return {"arg": parameter}


def modes(*items):
    """`"m"` adds a mode; `("m", "p")` adds a mode followed by parameter `p`."""
    def build(name):
        out = []
        for item in items:
            mode, parameter = item if isinstance(item, tuple) else (item, None)
            out.append({"text": mode})
            if parameter:
                out.append(arg(f"{name}_{parameter}") if isinstance(parameter, str) else parameter)
        return out
    return build


def library(number, operations):
    return {"format": "gubid-graph-batch", "version": 1, "profile": "library", "semantic": True,
            "operations": [{"op": "library_id", "value": number},
                           {"op": "ensure_builtins", "ids": [1, 5, 15, 128]}, *operations]}


def math_library():
    return library(7101, [
        *function("cbrt", [("x", FLOAT)], FLOAT, "math.h", "m", "cbrt", "value", modes(("value", "x")), 1),
        *function("scale", [("x", FLOAT), ("n", INT)], FLOAT, "math.h", "m", "ldexp", "value",
                  modes(("value", "x"), ("value:int", "n")), 2),
    ])


def sqlite_library():
    def sql(name, parameters, result, symbol, mode, arguments, number):
        return function(name, parameters, result, "sqlite3.h", "sqlite3", "sqlite3_" + symbol, mode,
                        arguments, number)

    blob = function("blob_length", [("statement", INT), ("column", INT)], INT, "sqlite3.h", "sqlite3",
                    "sqlite3_column_bytes", "value",
                    modes(("handle:sqlite3_stmt", "statement"), ("value:int", "column")))
    return library(7102, [
        *sql("open", [("path", TEXT)], INT, "open", "status",
             modes(("text", "path"), "out_handle:sqlite3"), 1),
        *sql("run", [("db", INT), ("sql", TEXT)], INT, "exec", "status",
             modes(("handle:sqlite3", "db"), ("text", "sql"), "const:0", "const:0", "const:0"), 2),
        *sql("prepare", [("db", INT), ("sql", TEXT)], INT, "prepare_v2", "status",
             modes(("handle:sqlite3", "db"), ("text", "sql"), "const:-1", "out_handle:sqlite3_stmt",
                   "const:0"), 3),
        *sql("bind_int", [("statement", INT), ("index", INT), ("value", INT)], INT, "bind_int64", "status",
             modes(("handle:sqlite3_stmt", "statement"), ("value:int", "index"),
                   ("value:sqlite3_int64", "value")), 4),
        *sql("bind_text", [("statement", INT), ("index", INT), ("value", TEXT)], INT, "bind_text", "status",
             modes(("handle:sqlite3_stmt", "statement"), ("value:int", "index"), ("data_length", "value"),
                   "const:SQLITE_TRANSIENT"), 5),
        *sql("step", [("statement", INT)], INT, "step", "value",
             modes(("handle:sqlite3_stmt", "statement")), 6),
        *sql("column_int", [("statement", INT), ("column", INT)], INT, "column_int64", "value",
             modes(("handle:sqlite3_stmt", "statement"), ("value:int", "column")), 7),
        *sql("column_text", [("statement", INT), ("column", INT)], TEXT, "column_text", "text",
             modes(("handle:sqlite3_stmt", "statement"), ("value:int", "column")), 8),
        *blob,
        *function("column_blob", [("statement", INT), ("column", INT)], BYTES, "sqlite3.h", "sqlite3",
                  "sqlite3_column_blob", "bytes",
                  modes(("handle:sqlite3_stmt", "statement"), ("value:int", "column"),
                        ("result_length", {"call": "blob_length",
                                           "args": [arg("column_blob_statement"), arg("column_blob_column")]})),
                  9),
        *sql("finalize", [("statement", INT)], INT, "finalize", "status",
             modes(("close:sqlite3_stmt", "statement")), 10),
        *sql("close", [("db", INT)], INT, "close", "status", modes(("close:sqlite3", "db")), 11),
    ])


def program(statements, imports, setup=()):
    """An executable whose main runs `statements`, each (operation without block and position)."""
    main = {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
            "return_argument_as": "returned", "result_type": 1, "arguments": [], "intention": "Run.",
            "result_intention": "Status.", "return_argument_intention": "Status."}
    used = [{"op": "standard_function", "as": "output", "library_id": 84, "external_id": 3},
            {"op": "standard_function", "as": "format", "library_id": 84, "external_id": 6},
            {"op": "standard_function", "as": "shortest", "library_id": 84, "external_id": 13},
            {"op": "standard_function", "as": "hex", "library_id": 3, "external_id": 2}]
    used += [{"op": "library_function", "as": name, "manifest": manifest, "external_id": number}
             for name, manifest, number in imports]
    body = []
    for position, statement in enumerate(statements):
        body.append({**statement, "block": "body", "position": position})
    return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
            "operations": [{"op": "ensure_builtins", "ids": [1, 5, 15, 128]}, main, *used, *setup, *body,
                           {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                            "value": {"int": 0}, "block": "body", "position": len(statements)},
                           {"op": "entry", "node": "main"}]}


def say(name, value):
    return {"op": "call_inferred", "as": name, "function": "output", "arguments": [{"value": value}]}


def call(function_name, *arguments):
    return {"call": function_name, "args": list(arguments)}


def line(name, value):
    return say(name, {"call": "format", "args": [value]})


def committed(name):
    """The committed text of a library or application, for a workspace that builds into out/."""
    folder = "libraries" if (ROOT / "libraries" / f"{name}.gub").exists() else "applications"
    return (ROOT / folder / f"{name}.gub").read_text(encoding="utf-8").replace("build/compiled-data",
                                                                               "out/compiled-data")


class Workspace:
    """Run the native `gubid`, which alone knows `c_call`, in one directory."""

    def __init__(self, directory, program):
        self.directory = directory
        self.program = program

    def gubid(self, *arguments, check=True):
        return subprocess.run([self.program, *map(str, arguments)], cwd=self.directory, check=check,
                              capture_output=True, text=True)

    def apply(self, name, batch, check=True):
        """Apply a graph batch (dict) or compact text (str)."""
        if isinstance(batch, str):
            Path(self.directory, "code.gub").write_text(batch, encoding="utf-8")
            return self.gubid("text-apply", name, "code.gub", check=check)
        Path(self.directory, "batch.json").write_text(json.dumps(batch), encoding="utf-8")
        return self.gubid("graph-apply", name, "batch.json", check=check)

    def library(self, name, batch):
        self.gubid("store-init", name)
        self.apply(name, batch)
        self.gubid("library-build", name, "--name", name, "--output", "out")
        return os.path.join("out", "compiled-data", name + ".library.json")

    def run_program(self, name, manifests):
        arguments = ["build", name, "--name", name, "--output", "out"]
        for manifest in manifests:
            arguments += ["--library", manifest]
        self.gubid(*arguments)
        executable = next(p for p in Path(self.directory, "out", "test-versions").iterdir()
                          if p.stem.endswith(name) and p.suffix in ("", ".exe"))
        done = subprocess.run([str(executable)], cwd=self.directory, capture_output=True, encoding="utf-8")
        if done.returncode:
            raise ProgramFailed(done.returncode, done.args, done.stdout, done.stderr)
        return done.stdout


class ProgramFailed(subprocess.CalledProcessError):
    """A failed test program, whose report includes what it wrote."""

    def __str__(self):
        return f"{super().__str__()}\nerrors: {self.stderr}\noutput: {self.output}"


def headers_present(header, libraries):
    """Whether the C compiler can use a library (MinGW has no SQLite by default)."""
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory, "probe.c")
        source.write_text(f"#include <{header}>\nint main(void) {{ return 0; }}\n")
        return subprocess.run([CC, str(source), "-o", str(Path(directory, "probe")),
                               *[f"-l{name}" for name in libraries]], capture_output=True).returncode == 0


@unittest.skipUnless(CC and AR, "C toolchain required")
class CBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def test_c_call_is_refused_outside_a_library(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            workspace.gubid("store-init", "program")
            operations = function("root", [("x", FLOAT)], FLOAT, "math.h", "m", "cbrt", "value",
                                  modes(("value", "x")))
            batch = {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": [{"op": "ensure_builtins", "ids": [1, 128]}, *operations,
                                    {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
                                     "return_argument_as": "returned", "result_type": 1, "arguments": [],
                                     "intention": "Run.", "result_intention": "Status.",
                                     "return_argument_intention": "Status."},
                                    {"op": "node", "as": "eight", "kind": 33, "value": 8.0,
                                     "intention": "A float64 constant."},
                                    {"op": "local", "as": "cube_root", "type": 128, "intention": "Cube root.",
                                     "initial": {"call": "root", "args": ["eight"]}, "block": "body",
                                     "position": 0},
                                    {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                                     "value": {"int": 0}, "block": "body", "position": 1},
                                    {"op": "entry", "node": "main"}]}
            refused = workspace.apply("program", batch, check=False)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("only allowed in a library", refused.stderr)

    def test_math_library_is_built_and_called(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            manifest = workspace.library("maths", math_library())
            self.assertIn('"link":["m"]', Path(directory, manifest).read_text().replace(" ", ""))
            workspace.gubid("store-init", "consumer")
            float_of = lambda name, value: {"op": "node", "as": name, "kind": 33, "value": value,
                                            "intention": "A float64 constant."}
            workspace.apply("consumer", program(
                [say("first", call("shortest", call("root", "eight"))),
                 say("second", call("shortest", call("scale", "one_and_half", {"int": 3})))],
                [("root", manifest, 1), ("scale", manifest, 2)],
                [float_of("eight", 8.0), float_of("one_and_half", 1.5)]))
            self.assertEqual(workspace.run_program("consumer", [manifest]), "2.012.0")
            workspace.gubid("store-init", "overflow")
            workspace.apply("overflow", program(
                [say("huge", call("shortest", call("scale", "big", {"int": 2000})))],
                [("scale", manifest, 2)], [float_of("big", 1.5)]))
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                workspace.run_program("overflow", [manifest])
            self.assertIn("exception 18", failure.exception.stderr)

    def test_library_names_per_system_and_header_alternatives(self):
        system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
        others = [name for name in ("linux", "windows", "macos") if name != system]
        link = " ".join([f"{name}:gubid_absent" for name in others] + [f"{system}:m"])
        cube_root = lambda link: library(7103, function(
            "cbrt", [("x", FLOAT)], FLOAT, "gubid_absent.h|math.h", link, "cbrt", "value",
            modes(("value", "x")), 1))
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            manifest = workspace.library("roots", cube_root(link))
            self.assertIn('"link":["m"]', Path(directory, manifest).read_text().replace(" ", ""))
            workspace.gubid("store-init", "consumer")
            workspace.apply("consumer", program(
                [say("first", call("shortest", call("root", "eight")))], [("root", manifest, 1)],
                [{"op": "node", "as": "eight", "kind": 33, "value": 8.0, "intention": "A float64 constant."}]))
            self.assertEqual(workspace.run_program("consumer", [manifest]), "2.0")
            workspace.gubid("store-init", "unknown")
            refused = workspace.apply("unknown", cube_root("plan9:m"), check=False)
            if not refused.returncode:
                refused = workspace.gubid("library-build", "unknown", "--name", "unknown", check=False)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("invalid C library name", refused.stderr)

    def test_native_import_matches_the_python_one(self):
        """Compares the whole database: prototype, meanings, import record and language version."""
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            manifest = workspace.library("maths", math_library())
            batch = {"format": "gubid-graph-batch", "version": 1, "profile": "library", "semantic": False,
                     "operations": [
                         {"op": "library_function", "as": "root", "manifest": manifest, "external_id": 1},
                         {"op": "library_function", "as": "scale", "manifest": manifest, "external_id": 2,
                          "intention": "Own meaning.", "parameters": ["Value.", "Power."]}]}
            exported = []
            for name, command in (("native", [self.program]), ("python", [sys.executable, "-m", "gubid"])):
                workspace.gubid("store-init", name)
                Path(directory, "batch.json").write_text(json.dumps(batch), encoding="utf-8")
                subprocess.run([*command, "graph-apply", name, "batch.json"], cwd=directory, check=True,
                               capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})
                workspace.gubid("export", name, name + ".json")
                exported.append(json.loads(Path(directory, name + ".json").read_text(encoding="utf-8")))
            # The frozen Python tools know no language version above their own.
            for document in exported:
                document["metadata"] = None
            self.assertEqual(*exported)
            missing = workspace.apply("native", {**batch, "operations": [
                {**batch["operations"][0], "external_id": 3}]}, check=False)
            self.assertIn("does not export 3", missing.stderr)

    def test_native_library_info_matches_the_python_one(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            manifest = workspace.library("maths", math_library())
            native = workspace.gubid("library-info", manifest).stdout
            reference = subprocess.run(
                [sys.executable, "-m", "gubid", "library-info", manifest], cwd=directory, check=True,
                capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": str(ROOT)}).stdout
            self.assertEqual(json.loads(native), json.loads(reference))
            refused = workspace.gubid("library-info", "batch.json", check=False)
            self.assertIn("Not a user-library manifest", refused.stderr)

    @unittest.skipUnless(CC and headers_present("sqlite3.h", ["sqlite3"]), "SQLite development files required")
    def test_sqlite_library_stores_and_reads_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, self.program)
            manifest = workspace.library("sqlite", sqlite_library())
            imports = [(name, manifest, number) for number, name in enumerate(
                ["sql_open", "sql_run", "sql_prepare", "bind_int", "bind_text", "step", "column_int",
                 "column_text", "column_blob", "finalize", "sql_close"], 1)]
            db, statement = {"var": "db"}, {"var": "statement"}
            statements = [
                {"op": "local", "as": "db", "type": 1, "intention": "Database.",
                 "initial": call("sql_open", {"text": ":memory:"})},
                line("made", call("sql_run", db, {"text": "create table t(n integer, s text, b blob)"})),
                {"op": "local", "as": "statement", "type": 1, "intention": "Prepared statement.",
                 "initial": call("sql_prepare", db, {"text": "insert into t values(?,?,x'00ff41')"})},
                line("bound", call("bind_int", statement, {"int": 1}, {"int": 7})),
                line("named", call("bind_text", statement, {"int": 2}, {"text": "h\u00e9llo"})),
                line("inserted", call("step", statement)),
                line("inserted_done", call("finalize", statement)),
                {"op": "assign", "as": "reading", "variable": "statement",
                 "value": call("sql_prepare", db, {"text": "select n, s, b from t"})},
                line("row", call("step", statement)),
                line("number", call("column_int", statement, {"int": 0})),
                say("word", call("column_text", statement, {"int": 1})),
                say("blob", call("hex", call("column_blob", statement, {"int": 2}))),
                line("finished", call("finalize", statement)),
                {"op": "node", "as": "protected", "kind": 4},
                {"op": "node", "as": "stale", "kind": 4},
                {"op": "node", "as": "bad", "kind": 4},
                {"op": "node", "as": "wrong_sql", "kind": 4},
                {"op": "call_inferred", "as": "again", "function": "finalize",
                 "arguments": [{"value": statement}]},
                say("caught_stale", {"text": " stale"}),
                {"op": "try_statement", "as": "guard", "body": "protected",
                 "catches": [{"type": 16, "block": "stale"}]},
                {"op": "call_inferred", "as": "broken", "function": "sql_run",
                 "arguments": [{"value": db}, {"value": {"text": "not sql"}}]},
                say("caught_sql", {"text": " refused"}),
                {"op": "try_statement", "as": "guard_sql", "body": "bad",
                 "catches": [{"type": 12, "block": "wrong_sql"}]},
                line("closed", call("sql_close", db)),
            ]
            # Blocks of the try statements hold their own statements, not the main body.
            inside = {"again": "protected", "caught_stale": "stale", "broken": "bad", "caught_sql": "wrong_sql"}
            body = [s for s in statements if s["as"] not in inside and s.get("kind") != 4]
            nodes = [s for s in statements if s.get("kind") == 4]
            nested = [{**s, "block": inside[s["as"]], "position": 0} for s in statements if s["as"] in inside]
            batch = program(body, imports, nodes)
            operations = batch["operations"]
            operations[-2:-2] = nested
            batch["operations"][0]["ids"] += [12, 16]
            workspace.gubid("store-init", "consumer")
            workspace.apply("consumer", batch)
            self.assertEqual(workspace.run_program("consumer", [manifest]),
                             "00010101007h\u00e9llo00ff410 stale refused0")


if __name__ == "__main__":
    unittest.main()
