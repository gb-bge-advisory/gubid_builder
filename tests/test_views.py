"""gubid store-init, check and function-show must do what the Python commands do."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.native_build import build_gubid
from gubid.spec import BUILTINS

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
ENVIRONMENT = {**os.environ, "PYTHONPATH": str(ROOT)}


def exception_program():
    def function(name):
        return {"op": "function", "as": name, "body_as": f"{name}_body", "return_as": f"{name}_return",
                "return_argument_as": f"{name}_result", "result_type": BUILTINS["int64_type"], "arguments": []}

    def result(name, value):
        return {"op": "return", "as": f"{name}_done", "ghost": f"{name}_return",
                "definition": f"{name}_result", "value": value, "block": f"{name}_body", "position": 1}

    return {"format": "gubid-graph-batch", "version": 1, "operations": [
        {"op": "ensure_builtins", "ids": sorted(BUILTINS.values())},
        {"op": "exception_type", "as": "missing", "parent": BUILTINS["not_found_exception"]},
        function("inner"), function("outer"), function("main"),
        {"op": "require", "as": "checked", "condition": {"int": 1},
         "exception": BUILTINS["bounds_exception"], "block": "inner_body", "position": 0},
        result("inner", {"divide": [{"int": 1}, {"int": 1}]}),
        {"op": "try", "as": "guarded", "body": {"call": "inner", "args": []},
         "catches": [{"type": BUILTINS["bounds_exception"], "value": {"int": 0}}], "finally": {"int": 0}},
        result("outer", "guarded"),
        {"op": "throw", "as": "failure", "exception": "missing", "result_type": BUILTINS["int64_type"]},
        {"op": "try", "as": "handled", "body": "failure",
         "catches": [{"type": BUILTINS["not_found_exception"], "value": {"int": 0}}], "finally": {"int": 0}},
        result("main", "handled"),
        {"op": "entry", "node": "main"},
    ]}


@unittest.skipUnless(CC and AR, "C toolchain required")
class ViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def python(self, *arguments):
        done = subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=self.root, capture_output=True,
                              env=ENVIRONMENT)
        self.assertEqual(done.returncode, 0, done.stderr)
        # Python prints platform line endings; gubid prints LF everywhere.
        return done.stdout.replace(os.linesep.encode(), b"\n")

    def gubid(self, *arguments, status=0):
        done = subprocess.run([str(self.program), *arguments], cwd=self.root, capture_output=True)
        self.assertEqual(done.returncode, status, done.stderr)
        return done.stdout if status == 0 else done.stderr

    def dump(self, store):
        self.python("store-export", store, f"{store}.sqlite")
        with closing(sqlite3.connect(self.root / f"{store}.sqlite")) as connection:
            return list(connection.iterdump())

    def test_store_init_creates_the_database_python_creates(self):
        self.assertEqual(self.gubid("store-init", "new"), b"Created GUBID database: new\n")
        self.python("store-init", "reference")
        self.assertEqual(self.gubid("check", "new"), self.python("store-check", "new"))
        self.assertEqual(self.gubid("check", "reference"), self.python("store-check", "reference"))
        self.assertEqual(self.dump("new"), self.dump("reference"))
        self.assertIn(b"Error: ", self.gubid("store-init", "new", status=1))
        self.assertEqual(self.gubid("functions", "new"), b"")

    def test_export_writes_the_interchange_python_writes(self):
        self.python("example", "plain.sqlite", "--user-function")
        self.python("example-library", "library.sqlite")
        self.python("example-consumer", "consumer.sqlite")
        self.python("example-binary", "binary.sqlite")
        self.python("example-io", "io.sqlite", "--output", "out.txt", "--text", "x")
        # Text needing every kind of escape, and the edge IDs kept in other record tables.
        with closing(sqlite3.connect(self.root / "plain.sqlite")) as connection:
            with connection:
                edges = [row[0] for row in connection.execute("SELECT id FROM edges ORDER BY id LIMIT 5")]
                for new, old in zip((-(2**63), -(2**40), -3, 0, 2**62), edges):
                    connection.execute("UPDATE edges SET id = ? WHERE id = ?", (new, old))
                connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = (SELECT MAX(id) FROM raw_nodes)",
                                   ('a "b" \\ \b\t\n\f\r \x00\x1f\x7f é € \U0001F600',))
        for name in ("plain", "library", "consumer", "binary", "io"):
            with self.subTest(program=name):
                self.python("store-create", f"{name}.sqlite", name)
                self.assertEqual(self.gubid("export", name, f"{name}.json"), b"")
                self.assertEqual((self.root / f"{name}.json").read_bytes(), self.python("export", name))
        self.assertIn(b"Error: plain.json already exists", self.gubid("export", "plain", "plain.json", status=1))

    def test_import_rebuilds_the_database_from_the_interchange(self):
        self.python("example-consumer", "consumer.sqlite")
        self.python("example-control", "control.sqlite")
        sources = {"tool": ROOT / "gubid/data/tools/gubid.json"}
        for name in ("consumer", "control"):
            sources[name] = self.root / f"{name}.json"
            sources[name].write_bytes(self.python("export", f"{name}.sqlite"))
        for name, source in sources.items():
            with self.subTest(program=name):
                self.assertEqual(self.gubid("import", name, str(source)),
                                 f"Imported GUBID database: {name}\n".encode())
                self.gubid("export", name, f"{name}.out.json")
                self.assertEqual((self.root / f"{name}.out.json").read_bytes(), source.read_bytes())
                self.assertIn(b'"gubid-store-check-result"', self.python("store-check", name))

        document = json.loads(sources["control"].read_bytes())
        edge = next(edge for edge in document["edges"] if edge["source_id"] and edge["target_id"])
        back = dict(edge, id=999999, source_id=edge["target_id"], target_id=edge["source_id"])
        for message, change in (
                (b"Unsupported interchange format", {"schema_version": 6}),
                (b"Duplicate key in raw_nodes", {"raw_nodes": document["raw_nodes"] * 2}),
                (b"has a missing target", {"edges": [dict(edge, target_id=123456789)]}),
                (b"Containment cycle", {"edges": document["edges"] + [back]})):
            with self.subTest(message=message):
                (self.root / "bad.json").write_text(json.dumps(dict(document, **change)))
                self.assertIn(message, self.gubid("import", "refused", "bad.json", status=2))
                self.assertFalse((self.root / "refused").exists())
        self.assertIn(b"already exists", self.gubid("import", "control", "control.json", status=1))

    def test_check_and_function_show_match_python(self):
        for name, command in (("plain", ["example"]), ("called", ["example", "--user-function"]),
                              ("binary", ["example-binary"]), ("control", ["example-control"]),
                              ("io", ["example-io", "--output", "out.txt", "--text", "x"])):
            self.python(command[0], f"{name}.sqlite", *command[1:])
        self.python("example-library", "library.sqlite")
        self.python("example-consumer", "consumer.sqlite")
        (self.root / "errors.json").write_text(json.dumps(exception_program()))
        self.python("init", "errors.sqlite")
        self.python("graph-apply", "errors.sqlite", "errors.json")
        self.python("import", "tool.sqlite", str(ROOT / "gubid/data/tools/gubid.json"))
        for name in ("plain", "called", "binary", "control", "io", "consumer", "errors", "tool"):
            with self.subTest(program=name):
                self.python("store-create", f"{name}.sqlite", name)
                self.assertEqual(self.gubid("check", name), self.python("store-check", name))
                for options in ((), ("--ids",)):
                    self.assertEqual(self.gubid("function-show", name, *options),
                                     self.python("function-show", name, *options))

        listing = self.gubid("functions", "called").decode().splitlines()
        self.assertEqual(len(listing), len(set(listing)))
        self.assertTrue(any("# " in line for line in listing) and listing)

        node = next(line for line in self.gubid("functions", "errors").decode().splitlines()).split()[0][1:]
        self.assertEqual(self.gubid("function-show", "errors", node),
                         self.python("function-show", "errors", node))
        self.assertIn(b"No exported function has external ID 9",
                      self.gubid("function-show", "errors", "--export", "9", status=1))
        self.assertIn(b"is not a function definition", self.gubid("function-show", "errors", "1", status=1))


if __name__ == "__main__":
    unittest.main()
