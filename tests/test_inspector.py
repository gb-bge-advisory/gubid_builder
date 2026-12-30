import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from tests.constants import PAGE_SIZE
from tests.seed import build_gubid
from tests.test_journal import journal_image
from test_process import OPERATIONS

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")

LITERALS = [
    {"op": "local", "as": "negative", "type": 1, "initial": {"int": -5}, "block": "empty", "position": 1,
     "intention": "Valeur négative 漢 😀."},
    {"op": "local", "as": "words", "type": 5, "initial": {"text": "é 漢 😀"}, "block": "empty", "position": 2,
     "intention": "x" * 5000},
]


@unittest.skipUnless(CC and AR, "C toolchain required")
class InspectorTests(unittest.TestCase):
    def test_reports_every_record_of_a_database_as_its_sqlite_export_holds_it(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)
            gubid("store-init", "first")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": OPERATIONS[:1] + [{"op": "ensure_builtins", "ids": [5]}] + OPERATIONS[1:]
                 + LITERALS}), encoding="utf-8")
            aliases = json.loads(gubid("graph-apply", "first", "batch.json").stdout)["aliases"]
            gubid("store-export", "first", "code.sqlite")
            # Graph batches cannot author byte constants, exports or inactive nodes.
            connection = sqlite3.connect(Path(directory, "code.sqlite"))
            with connection:
                spare = connection.execute("SELECT max(id) + 1 FROM raw_nodes").fetchone()[0]
                connection.execute("INSERT INTO raw_nodes VALUES (?, 28, 'Some bytes.', 0)", (spare,))
                connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (spare, bytes([0, 15, 16, 255])))
                connection.execute("UPDATE metadata SET library_id = 7001")
                connection.execute("INSERT INTO public_functions VALUES (?, 3)", (aliases["main"],))
            gubid("store-create", "code.sqlite", "program")

            def inspect(*arguments):
                done = subprocess.run([program, "inspect", "program", *arguments], cwd=directory,
                                      capture_output=True)
                return done.returncode, done.stdout.decode(), done.stderr.decode()

            def files():
                return {path.name: path.read_bytes() for path in Path(directory, "program").iterdir()
                        if path.is_file()}

            def values(sql, *parameters):
                return connection.execute(sql, parameters).fetchone()

            before = files()
            main = aliases["main"]
            intention = values("SELECT intention FROM raw_nodes WHERE id = ?", main)[0]
            self.assertEqual(inspect(), (0, f"library 7001\nentry: node {main} - {intention}\n"
                                            f"export 3: node {main} - {intention}\n", ""))
            seen = set()
            for node, kind, intention, activated in connection.execute("SELECT * FROM raw_nodes").fetchall():
                lines = [f"node {node} kind {kind}" + ("" if activated else " (inactive)"),
                         f"intention: {intention}"]
                imported = values("SELECT library_id, external_id FROM library_imports WHERE local_node_id = ?",
                                  node)
                if imported:
                    lines.append(f"import: library {imported[0]} function {imported[1]}")
                    seen.add("import")
                for table, label in (("integer_constants", "integer"), ("text_constants", "text"),
                                     ("bytes_constants", "bytes")):
                    value = values(f"SELECT value FROM {table} WHERE node_id = ?", node)
                    if value:
                        value = value[0]
                        seen.add(label if value != -5 else "negative")
                        lines.append({"integer": f"value: {value}", "text": f'value: "{value}"',
                                      "bytes": f"value: bytes {value.hex() if label == 'bytes' else ''}"}[label])
                edges = []
                for edge_id, edge_kind, position, target in connection.execute(
                        "SELECT id, kind, position, target_id FROM edges WHERE source_id = ?", (node,)):
                    text = values("SELECT intention FROM raw_nodes WHERE id = ?", target)[0]
                    edges.append(f"edge {edge_id} kind {edge_kind} position {position} -> node {target}: {text}")
                status, output, error = inspect(str(node))
                output = output.split("\n")[:-1]
                self.assertEqual((status, output[:len(lines)], sorted(output[len(lines):]), error),
                                 (0, lines, sorted(edges), ""))
            self.assertEqual(seen, {"import", "integer", "negative", "text", "bytes"})

            self.assertEqual(inspect(str(spare + 1)), (1, "", "No such node\n"))
            self.assertEqual(subprocess.run([program, "inspect"], capture_output=True).returncode, 2)
            self.assertEqual(files(), before)
            # A leftover journal is an interrupted commit, which the inspector must not touch.
            journal = json.loads(before["gubid-store.json"])["journal"]
            Path(directory, "program", journal).write_bytes(b"interrupted")
            status, output, error = inspect()
            self.assertEqual((status, output), (1, ""))
            self.assertIn("needs recovery", error)
            self.assertEqual(files(), {**before, journal: b"interrupted"})
            connection.close()

    def test_check_recovers_an_interrupted_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            program = build_gubid(Path(directory, "tool"), cc=CC, ar=AR)

            def gubid(*arguments):
                return subprocess.run([program, *arguments], cwd=directory, capture_output=True, text=True)

            self.assertEqual(gubid("store-init", "program").returncode, 0)
            state = json.loads(Path(directory, "program", "gubid-store.json").read_text(encoding="utf-8"))
            database = Path(directory, "program", "code.gubid")
            committed = database.read_bytes()
            # A commit that stopped after overwriting page 1: the journal holds its old image.
            pages = len(committed) // PAGE_SIZE
            journal = Path(directory, "program", state["journal"])
            journal.write_bytes(journal_image(state["identity"], pages, 1,
                                              [(1, committed[PAGE_SIZE:2 * PAGE_SIZE])]))
            database.write_bytes(committed[:PAGE_SIZE] + bytes(PAGE_SIZE) + committed[2 * PAGE_SIZE:])
            refused = gubid("functions", "program")
            self.assertEqual(refused.returncode, 1)
            self.assertIn("run gubid check", refused.stdout + refused.stderr)
            checked = gubid("check", "program")
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(database.read_bytes(), committed)
            self.assertFalse(journal.exists())
            self.assertEqual(gubid("functions", "program").returncode, 0)


if __name__ == "__main__":
    unittest.main()
