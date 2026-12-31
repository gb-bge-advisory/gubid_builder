"""gubid graph-apply must do what python -m gubid graph-apply does."""

from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from tests.seed import build_gubid
from gubid.spec import BUILTINS, NodeKind
from test_compiler_in_gubid import PROGRAMS
from test_process import OPERATIONS

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
# The Python tool writes piped text in the ANSI code page on Windows; gubid writes UTF-8.
ENVIRONMENT = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}


def batch(operations, **options):
    return {"format": "gubid-graph-batch", "version": 1, "operations": operations, **options}


# The remaining high-level operations, as a draft: only their expansion is compared.
SUGAR = [
    {"op": "ensure_builtins", "ids": sorted(BUILTINS.values())},
    {"op": "node", "as": "body", "kind": int(NodeKind.BLOCK)},
    {"op": "node", "as": "handler", "kind": int(NodeKind.BLOCK)},
    {"op": "node", "as": "guarded", "kind": int(NodeKind.BLOCK)},
    {"op": "aggregate_type", "as": "pair", "fields": [1, 1], "intention": "Two numbers."},
    {"op": "node", "as": "one", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 1},
    {"op": "aggregate_value", "as": "value", "type": "pair", "values": ["one", "one"]},
    {"op": "aggregate_get", "as": "got", "value": "value", "index": "one"},
    {"op": "aggregate_set", "as": "set", "value": "value", "index": "one", "field": "one"},
    {"op": "unary", "as": "negated", "operator": "negate", "value": "one", "argument_as": "negated_argument"},
    {"op": "binary", "as": "sum", "operator": "add", "left": "one", "right": "negated", "left_as": "sum_left"},
    {"op": "local", "as": "kept", "type": 1, "initial": {"subtract": [{"text": "é 漢"}, {"int": -5}]},
     "block": "body", "position": 0},
    {"op": "try_statement", "as": "attempt", "body": "guarded", "block": "body", "position": 1,
     "catches": [{"type": 18, "block": "handler"}], "catch_list_as": "caught"},
    *({"op": "standard_function", "as": name, "library_id": 6, "external_id": number,
       "parameters": ["Input."], "result": "Output."} for name, number in (("allocate", 10), ("free", 17))),
    {"op": "buffer_scope", "as": "scope", "resource_as": "buffer", "value_as": "buffer_value", "family": "bytes",
     "allocate": "allocate", "free": "free", "length": {"int": 8}, "body": "handler", "block": "body",
     "position": 2},
    {"op": "node", "as": "spare", "kind": int(NodeKind.BYTES_CONSTANT), "value": "00ff80"},
]


@unittest.skipUnless(CC and AR, "C toolchain required")
class GraphApplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.count = 0

    def python(self, *arguments, text=None):
        return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=self.root, capture_output=True,
                              input=text, env=ENVIRONMENT)

    def stores(self, name):
        for tool in ("python", "gubid"):
            done = self.python("store-init", f"{name}-{tool}")
            self.assertEqual(done.returncode, 0, done.stderr)

    def tables(self, store):
        self.count += 1
        destination = f"export-{self.count}.sqlite"
        for command in (("store-check", store), ("store-export", store, destination)):
            done = self.python(*command)
            self.assertEqual(done.returncode, 0, done.stderr)
        with closing(sqlite3.connect(self.root / destination)) as connection:
            names = [row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
            return {table: sorted(connection.execute(f'SELECT * FROM "{table}"'), key=repr) for table in names}

    def apply(self, name, document, *options, stdin=False):
        """Apply a batch with both tools; return both completed processes."""
        text = json.dumps(document, ensure_ascii=False).encode()
        (self.root / "batch.json").write_bytes(text)
        source, data = ("-", text) if stdin else ("batch.json", None)
        python = self.python("graph-apply", f"{name}-python", source, *options, text=data)
        gubid = subprocess.run([self.program, "graph-apply", f"{name}-gubid", source, *options], cwd=self.root,
                               capture_output=True, input=data)
        return python, gubid

    def same(self, name, document, *options, **keywords):
        python, gubid = self.apply(name, document, *options, **keywords)
        self.assertEqual(python.returncode, 0, python.stderr)
        self.assertEqual(gubid.returncode, 0, gubid.stderr)
        result = json.loads(python.stdout)
        self.assertEqual(json.loads(gubid.stdout), result)
        self.assertEqual(self.tables(f"{name}-gubid"), self.tables(f"{name}-python"))
        return result

    def test_shows_the_line_and_the_open_bracket_of_a_broken_batch(self):
        (self.root / "batch.json").write_bytes('{"operations": [\n\t{"é": [1}\n'.encode())
        subprocess.run([self.program, "store-init", "store"], cwd=self.root, check=True, capture_output=True)
        done = subprocess.run([self.program, "graph-apply", "store", "batch.json"], cwd=self.root,
                              capture_output=True)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertEqual(done.stderr.decode(), "Error: unexpected character: line 2 column 11\n"
                         "  \t{\"é\": [1}\n  \t        ^\n"
                         "  the '[' opened at line 2 column 9 is still open there\n")

    def test_applies_authored_programs_like_the_python_tool(self):
        guide = (ROOT / "Human-AI" / "AuthoringGuide.md").read_text(encoding="utf-8")
        example = json.loads(re.search(r"```json\n(.*?)```", guide, re.DOTALL)[1])
        self.stores("guide")
        names = self.same("guide", example)["aliases"]
        self.same("guide", batch(
            [{"op": "shift_edges", "source": names["body"], "start": 3, "delta": 1},
             {"op": "assign", "as": "double", "variable": names["total"],
              "value": {"add": [{"var": names["total"]}, {"var": names["total"]}]},
              "block": names["body"], "position": 3}], profile="library", semantic=True))

        self.stores("program")
        operations = OPERATIONS[:1] + [{"op": "ensure_builtins", "ids": [5]}] + OPERATIONS[1:]
        self.same("program", batch(operations, profile="executable", semantic=True), "--brief", stdin=True)

    def test_applies_shows_and_edits_float_constants_like_the_python_tool(self):
        self.stores("floats")
        names = self.same("floats", batch(PROGRAMS["floats"], semantic=True, profile="executable"))["aliases"]
        for value in (7, -0.0, "2.5e300", "-.5", 0.1, 12345678901234567890):
            with self.subTest(value=value):
                self.same("floats", batch([{"op": "constant", "node": names["two"], "value": value}]))
                shown = [self.python("function-show", "floats-python", str(names["main"])),
                         subprocess.run([self.program, "function-show", "floats-gubid", str(names["main"])],
                                        cwd=self.root, capture_output=True)]
                self.assertEqual([done.returncode for done in shown], [0, 0], shown[1].stderr)
                # Python ends lines with CRLF on Windows.
                self.assertEqual(shown[1].stdout.decode().splitlines(), shown[0].stdout.decode().splitlines())
        for value in ("inf", "1e999", " 1", "1_000", True):
            with self.subTest(refused=value):
                document = batch([{"op": "constant", "node": names["two"], "value": value}])
                python, _ = self.apply("floats", document, "--preview")
                _, gubid = self.apply("floats", document)
                self.assertEqual((python.returncode, gubid.returncode), (2, 2), gubid.stderr)
                self.assertEqual(gubid.stderr.decode().strip(), python.stderr.decode().strip().splitlines()[-1])

        def gubid(*arguments):
            return subprocess.run([self.program, *arguments], cwd=self.root, capture_output=True)

        node = str(names["two"])
        edited = gubid("edit", "floats-gubid", "value", node, "-1.25e-3")
        self.assertEqual(edited.returncode, 0, edited.stderr)
        self.assertIn(b"value: -0.00125\n", gubid("inspect", "floats-gubid", node).stdout)
        self.assertEqual(gubid("edit", "floats-gubid", "value", node, "nan").stderr,
                         b"float64 constant must be a finite number or decimal text\n")

    def test_applies_shows_and_edits_named_fields_like_the_python_tool(self):
        self.stores("records")
        names = self.same("records", batch(PROGRAMS["records"], semantic=True, profile="executable"))["aliases"]
        main = str(names["main"])

        def gubid(*arguments):
            return subprocess.run([self.program, *arguments], cwd=self.root, capture_output=True)

        def same_view():
            shown = [self.python("function-show", "records-python", main),
                     gubid("function-show", "records-gubid", main)]
            self.assertEqual([done.returncode for done in shown], [0, 0], shown[1].stderr)
            self.assertEqual(shown[1].stdout.decode().splitlines(), shown[0].stdout.decode().splitlines())
            return shown[0].stdout.decode()

        self.assertIn(".corner", same_view())
        self.same("records", batch([{"op": "constant", "node": names["corner"], "value": "début"}]))
        self.assertIn(".début", same_view())
        edited = gubid("edit", "records-gubid", "value", str(names["corner"]), "origin")
        self.assertEqual(edited.returncode, 0, edited.stderr)
        self.assertIn(b".origin", gubid("function-show", "records-gubid", main).stdout)

        entry = {"as": "f", "name": "f", "type": "number"}
        number = {"op": "node", "as": "number", "kind": int(NodeKind.BLOCK)}
        for field in ({**entry, "colour": 1}, {"as": "f", "type": "number"}, {**entry, "name": 3}):
            with self.subTest(refused=field):
                document = batch([number, {"op": "aggregate_type", "as": "made", "fields": [field]}])
                python, _ = self.apply("records", document, "--preview")
                _, applied = self.apply("records", document)
                self.assertEqual((python.returncode, applied.returncode), (2, 2), applied.stderr)
                self.assertEqual(applied.stderr.decode().strip(), python.stderr.decode().strip().splitlines()[-1])

    def test_applies_and_shows_variants_like_the_python_tool(self):
        self.stores("variants")
        names = self.same("variants", batch(PROGRAMS["variants"], semantic=True, profile="executable"))["aliases"]
        for function in ("main", "unwrap", "wrap"):
            shown = [self.python("function-show", "variants-python", str(names[function])),
                     subprocess.run([self.program, "function-show", "variants-gubid", str(names[function])],
                                    cwd=self.root, capture_output=True)]
            self.assertEqual([done.returncode for done in shown], [0, 0], shown[1].stderr)
            self.assertEqual(shown[1].stdout.decode().splitlines(), shown[0].stdout.decode().splitlines())

        self.stores("shapes")
        option = {"as": "none", "name": "none"}
        matched = {"op": "match", "as": "m", "value": 1, "cases": [], "block": 1, "position": 0}
        refused = (
            {"op": "variant_type", "as": "made", "cases": []},
            {"op": "variant_type", "as": "made", "cases": [option, 1]},
            {"op": "variant_type", "as": "made", "cases": [{**option, "colour": 1}]},
            {"op": "variant_value", "as": "made", "type": 1},
            matched,
            {**matched, "cases": [{"case": 1}]},
            {**matched, "cases": [{"case": 1, "body": 1, "as": "bound"}]},
        )
        for operation in refused:
            with self.subTest(refused=operation):
                python, _ = self.apply("shapes", batch([operation]), "--preview")
                _, applied = self.apply("shapes", batch([operation]))
                self.assertEqual((python.returncode, applied.returncode), (2, 2), applied.stderr)
                self.assertEqual(applied.stderr.decode().strip(), python.stderr.decode().strip().splitlines()[-1])

    def test_replaces_a_function_body_keeping_the_function(self):
        self.stores("replace")
        arguments = [{"as": "n", "type": 1, "intention": "N."}]
        result = self.same("replace", batch([
            {"op": "ensure_builtins", "ids": sorted(BUILTINS.values())},
            {"op": "function", "as": "f", "body_as": "body", "return_as": "ret", "return_argument_as": "rv",
             "result_type": 1, "arguments": arguments, "intention": "F."},
            {"op": "local", "as": "t", "type": 1, "initial": {"int": 0}, "block": "body", "position": 0},
            {"op": "node", "as": "inner", "kind": int(NodeKind.BLOCK)},
            {"op": "node", "as": "otherwise", "kind": int(NodeKind.BLOCK)},
            {"op": "if", "as": "branch", "condition": {"arg": "n"}, "then": "inner", "else": "otherwise",
             "block": "body", "position": 1},
            {"op": "assign", "as": "grow", "variable": "t", "value": {"add": [{"var": "t"}, {"arg": "n"}]},
             "block": "inner", "position": 0},
            {"op": "return", "as": "done", "ghost": "ret", "definition": "rv", "value": {"var": "t"},
             "block": "body", "position": 2},
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_ret",
             "return_argument_as": "main_rv", "result_type": 1, "arguments": [], "intention": "Main."},
            {"op": "entry", "node": "main"}]))
        ids = result["aliases"]

        def apply(*operations, **options):
            (self.root / "batch.json").write_text(json.dumps(batch(list(operations), **options)))
            return subprocess.run([self.program, "graph-apply", "replace-gubid", "batch.json"], cwd=self.root,
                                  capture_output=True)

        replace = {"op": "replace_body", "function": ids["f"], "body_as": "new", "return_as": "r",
                   "return_argument_as": "v", "arguments": ["x"]}
        for message, operations in (
                (b"is not a function definition", [{"op": "replace_body", "function": ids["body"],
                                                    "body_as": "new"}]),
                (b"arguments must name every parameter", [{**replace, "arguments": []}]),
                (b"is used by node", [replace])):
            with self.subTest(message=message):
                if message == b"is used by node":
                    used = apply({"op": "edge", "source": ids["main"], "target": ids["t"], "kind": 2,
                                  "position": 9})
                    self.assertEqual(used.returncode, 0, used.stderr)
                    edge = max(row[0] for row in self.tables("replace-gubid")["edges"])
                before = self.tables("replace-gubid")
                done = apply(*operations)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn(message, done.stderr)
                self.assertEqual(self.tables("replace-gubid"), before)

        self.assertEqual(apply({"op": "remove_edge", "id": edge}).returncode, 0)
        done = apply(
            replace,
            {"op": "return", "as": "done", "ghost": "r", "definition": "v",
             "value": {"multiply": [{"arg": "x"}, {"int": 7}]}, "block": "new", "position": 0},
            {"op": "return", "as": "main_done", "ghost": ids["main_ret"], "definition": ids["main_rv"],
             "value": {"call": ids["f"], "args": [{"int": 6}]}, "block": ids["main_body"], "position": 0},
            profile="executable", semantic=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["aliases"]["x"], ids["n"])
        kept = self.tables("replace-gubid")
        self.assertNotIn(ids["t"], [row[0] for row in kept["raw_nodes"]])
        done = self.python("store-export", "replace-gubid", "replaced.sqlite")
        self.assertEqual(done.returncode, 0, done.stderr)
        built = self.python("build", "replaced.sqlite", "--name", "replaced")
        self.assertEqual(built.returncode, 0, built.stderr)
        program = built.stdout.decode().split("Test executable: ")[1].strip()
        self.assertEqual(subprocess.run([self.root / program], capture_output=True).stdout.strip(), b"42")

    def test_expands_high_level_operations_and_previews_without_writing(self):
        self.stores("draft")
        before = self.tables("draft-gubid")
        preview = self.same("draft", batch(SUGAR), "--preview")
        self.assertTrue(preview["preview"])
        self.assertEqual(self.tables("draft-gubid"), before)
        self.same("draft", batch(SUGAR), "--preview", "--brief")
        names = self.same("draft", batch(SUGAR), "--max-operations", str(len(SUGAR)))["aliases"]
        self.same("draft", batch([
            {"op": "intention", "node": names["pair"], "value": "Renamed 😀."},
            {"op": "constant", "node": names["one"], "value": -(2 ** 63)},
            {"op": "node", "as": "extra", "kind": int(NodeKind.BLOCK)},
            {"op": "edge", "source": names["body"], "target": "extra", "kind": 1, "position": -1},
        ]))

    def test_writes_statements_inside_their_block(self):
        def add_to_total(value):
            return {"op": "assign", "variable": "total", "value": {"add": [{"var": "total"}, value]}}

        # No ensure_builtins: built-ins are created when referred to. "made", "held" and
        # "next" are used by other statements, so they are values, not statements.
        nested = batch([
            {"op": "aggregate_type", "as": "box", "intention": "A count.",
             "fields": [{"as": "count", "name": "count", "type": 1, "intention": "Count."}]},
            {"op": "function", "as": "main", "result_type": 1, "arguments": [], "intention": "Entry.", "body": [
                {"op": "local", "as": "total", "type": 1, "initial": {"int": 0}},
                {"op": "local", "as": "i", "type": 1, "initial": {"int": 0}},
                {"op": "aggregate_value", "as": "made", "type": "box", "values": [{"int": 3}]},
                {"op": "local", "as": "stored", "type": "box", "initial": "made"},
                {"op": "aggregate_get", "as": "held", "value": {"var": "stored"}, "index": "count"},
                {"op": "local", "as": "first", "type": 1, "initial": "held"},
                {"op": "assign", "variable": "total", "value": {"var": "first"}},
                {"op": "while", "break_as": "stop", "condition": {"less": [{"var": "i"}, {"int": 10}]}, "body": [
                    {"op": "assign", "variable": "i", "value": {"add": [{"var": "i"}, {"int": 1}]}},
                    {"op": "if", "condition": {"greater": [{"var": "i"}, {"int": 4}]}, "then": [
                        {"op": "call", "function": "stop", "arguments": []}]},
                    {"op": "cleanup", "body": [add_to_total({"var": "i"})]}]},
                {"op": "for", "before": [], "after": [add_to_total({"int": 100})],
                 "condition": {"less": [{"var": "total"}, {"int": 200}]}, "body": []},
                {"op": "try_statement", "body": [{"op": "require", "condition": {"int": 0}, "exception": 16}],
                 "catches": [{"type": 16, "block": [add_to_total({"int": 1})]}]},
                {"op": "return", "value": {"var": "total"}}]},
            {"op": "entry", "node": "main"},
        ], profile="executable", semantic=True)
        self.stores("nested")
        names = self.same("nested", nested)["aliases"]
        self.assertFalse([name for name in names if name.startswith("__gubid_inline_")])

        self.stores("wrong")
        for statement in ({"op": "local", "as": "v", "type": 1, "initial": {"int": 0}, "position": 0}, 7):
            document = batch([{"op": "function", "as": "f", "result_type": 1, "arguments": [],
                               "body": [statement]}])
            python, _ = self.apply("wrong", document, "--preview")
            _, gubid = self.apply("wrong", document)
            self.assertNotEqual(python.returncode, 0, document)
            self.assertEqual(gubid.returncode, python.returncode, gubid.stderr)
            self.assertEqual(gubid.stderr.decode().strip(), python.stderr.decode().strip().splitlines()[-1])

    def test_refuses_like_the_python_tool_and_changes_nothing(self):
        self.stores("refused")
        before = self.tables("refused-gubid")
        block = {"op": "node", "as": "block", "kind": int(NodeKind.BLOCK)}
        cases = (
            (batch([block], profile="nonsense"), ()),
            (batch([block], extra=1, other=2), ()),
            ({"format": "gubid-graph-batch"}, ()),
            (batch([block], semantic=True), ()),
            (batch([block], allow_unimplemented=True), ()),
            (batch([block, block]), ()),
            (batch([block]), ("--max-operations", "0")),
            (batch([{"op": "aggregate_type", "fields": [], "colour": 1}]), ()),
            (batch([{"op": "function", "as": "f"}]), ()),
            (batch([{"op": "local", "as": "v", "type": 1, "initial": {"plus": [1, 2], "also": 3},
                     "block": 0, "position": 0}]), ()),
            (batch([{"op": "intention", "node": 2 ** 62, "value": "absent"}]), ()),
        )
        for document, options in cases:
            # Python names the authored operation in every such refusal when previewing.
            python, _ = self.apply("refused", document, "--preview", *options)
            _, gubid = self.apply("refused", document, *options)
            self.assertNotEqual(python.returncode, 0, document)
            self.assertEqual(gubid.returncode, python.returncode, (document, gubid.stderr))
            self.assertEqual(gubid.stderr.decode().strip(), python.stderr.decode().strip().splitlines()[-1],
                             document)
        self.assertEqual(self.tables("refused-gubid"), before)


if __name__ == "__main__":
    unittest.main()
