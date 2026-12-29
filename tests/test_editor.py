import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.native_build import build_editor
from gubid.spec import NodeKind
from gubid.store import Store
from scripts.generate_editor import OUTPUT, authoring
from scripts.generate_inspector import build
from test_process import OPERATIONS

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class EditorTests(unittest.TestCase):
    def test_committed_program_is_what_its_generator_authors(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(OUTPUT.read_text(encoding="utf-8"),
                             build(directory, cc=CC, ar=AR, **authoring()))

    def test_edits_a_database_the_python_tools_keep_using(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            editor = build_editor(Path(directory, "editor"), cc=CC, ar=AR)
            gubid("store-init", "program")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": OPERATIONS[:1] + [{"op": "ensure_builtins", "ids": [5]}] + OPERATIONS[1:]}),
                encoding="utf-8")
            main = json.loads(gubid("graph-apply", "program", "batch.json").stdout)["aliases"]["main"]

            def edit(node, text):
                done = subprocess.run([editor, "program", "intention", str(node), text], cwd=directory,
                                      capture_output=True)
                return done.returncode, done.stdout.decode(), done.stderr.decode()

            def nodes():
                gubid("store-check", "program")
                destination = Path(directory, "export.sqlite")
                destination.unlink(missing_ok=True)
                gubid("store-export", "program", "export.sqlite")
                connection = sqlite3.connect(destination)
                try:
                    return {node: rest for node, *rest in connection.execute("SELECT * FROM raw_nodes")}
                finally:
                    connection.close()

            expected = nodes()
            # Non-ASCII, empty, chunked and then small again: each replaces the previous record.
            for text in ("Point d'entrée 漢 😀.", "", "long é " * 3000, "Short again."):
                self.assertEqual(edit(main, text), (0, f"Updated node {main}\n", ""))
                expected[main][1] = text
                self.assertEqual(nodes(), expected)

            # The Python tools keep editing the database the editor changed.
            gubid("intention-set", "program", str(main), "Set by Python.")
            self.assertEqual(edit(main, "Set by GUBID."), (0, f"Updated node {main}\n", ""))
            expected[main][1] = "Set by GUBID."
            self.assertEqual(nodes(), expected)

            # More text than the new database has free pages: the editor grows the file first.
            pages = json.loads(gubid("store-check", "program").stdout)["pages"]
            # Three UTF-8 bytes per character: Windows limits a command line to 32,767 characters.
            expected[main][1] = "漢" * 30000
            self.assertEqual(edit(main, expected[main][1]), (0, f"Updated node {main}\n", ""))
            self.assertEqual(nodes(), expected)
            self.assertGreater(json.loads(gubid("store-check", "program").stdout)["pages"], pages)

            Path(directory, "constants.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "node", "as": "number", "kind": NodeKind.INTEGER_CONSTANT, "value": 1},
                    {"op": "node", "as": "label", "kind": NodeKind.TEXT_CONSTANT, "value": "old"}]}), encoding="utf-8")
            aliases = json.loads(gubid("graph-apply", "program", "constants.json").stdout)["aliases"]

            def change(node, value, table):
                done = subprocess.run([editor, "program", "value", str(node), value], cwd=directory,
                                      capture_output=True)
                self.assertEqual((done.returncode, done.stdout.decode()), (0, f"Updated node {node}\n"))
                nodes()
                connection = sqlite3.connect(Path(directory, "export.sqlite"))
                try:
                    return connection.execute(f"SELECT value FROM {table} WHERE node_id = ?",
                                              (node,)).fetchone()[0]
                finally:
                    connection.close()

            for value in (42, -1, -(2**63), 2**63 - 1, 0):
                self.assertEqual(change(aliases["number"], str(value), "integer_constants"), value)
            for value in ("Ligne 漢 😀", "", "long é " * 3000):
                self.assertEqual(change(aliases["label"], value, "text_constants"), value)

            def files():
                return {path.name: path.read_bytes() for path in Path(directory, "program").iterdir()
                        if path.is_file()}

            expected = nodes()
            before = files()
            refused = subprocess.run([editor, "program", "value", str(main), "1"], cwd=directory,
                                     capture_output=True)
            self.assertEqual((refused.returncode, refused.stderr),
                             (1, b"The node is not an integer or text constant\n"))
            for value in ("12a", str(2**63), ""):
                self.assertNotEqual(subprocess.run([editor, "program", "value", str(aliases["number"]), value],
                                                   cwd=directory, capture_output=True).returncode, 0)
            self.assertEqual(edit(max(expected) + 1, "x"), (1, "", "No such node\n"))
            self.assertEqual(subprocess.run([editor], capture_output=True).returncode, 2)
            with Store(Path(directory, "program"))._locked():
                self.assertNotEqual(edit(main, "Refused while locked.")[0], 0)
            self.assertEqual(files(), before)

    def test_adds_and_removes_nodes_and_edges_only_when_the_graph_stays_sound(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            editor = build_editor(Path(directory, "editor"), cc=CC, ar=AR)
            gubid("store-init", "program")

            def edit(*arguments):
                done = subprocess.run([editor, "program", *map(str, arguments)], cwd=directory,
                                      capture_output=True)
                return done.returncode, done.stdout.decode(), done.stderr.decode()

            def added(kind, *arguments):
                status, output, error = edit(*arguments)
                self.assertEqual((status, error), (0, ""))
                self.assertTrue(output.startswith(f"Added {kind} "), output)
                return int(output.split()[-1])

            def graph():
                gubid("store-check", "program")
                destination = Path(directory, "export.sqlite")
                destination.unlink(missing_ok=True)
                gubid("store-export", "program", "export.sqlite")
                connection = sqlite3.connect(destination)
                try:
                    return ({row[0]: row[1:] for row in connection.execute("SELECT * FROM raw_nodes")},
                            {row[0]: row[1:] for row in connection.execute("SELECT * FROM edges")},
                            dict(connection.execute("SELECT node_id, value FROM integer_constants")))
                finally:
                    connection.close()

            block = added("node", "add-node", int(NodeKind.BLOCK), "Outer block é.")
            inner = added("node", "add-node", int(NodeKind.BLOCK), "Inner block.")
            number = added("node", "add-node", int(NodeKind.INTEGER_CONSTANT), "A number.")
            self.assertEqual((inner, number), (block + 1, block + 2))
            self.assertEqual(edit("value", number, -7)[0], 0)
            outer = added("edge", "add-edge", 0, block, 1, 0)
            contains = added("edge", "add-edge", block, inner, 1, 0)
            refers = added("edge", "add-edge", inner, number, 2, -5)
            nodes, edges, numbers = graph()
            self.assertEqual(nodes[block], (int(NodeKind.BLOCK), "Outer block é.", 1))
            self.assertEqual({edges[outer], edges[contains], edges[refers]},
                             {(0, block, 1, 0), (block, inner, 1, 0), (inner, number, 2, -5)})
            self.assertEqual(numbers, {number: -7})

            def files():
                return {path.name: path.read_bytes() for path in Path(directory, "program").iterdir()
                        if path.is_file()}

            before = files()
            for arguments, message in (
                    (("add-edge", inner, block, 1, 9), "containment cycle"),
                    (("add-edge", inner, inner + 1000, 2, 9), "missing target"),
                    (("add-edge", inner + 1000, inner, 2, 9), "missing source"),
                    (("add-edge", block, number, 2, 0), "already has an edge at position 0"),
                    (("add-edge", 0, number, 2, 9), "Invalid edge kind"),
                    (("add-edge", block, number, 3, 9), "Invalid edge kind"),
                    (("remove-node", number), "missing target"),
                    (("remove-node", 5), "Reserved"),
                    (("remove-node", inner + 1000), "No such node"),
                    (("remove-edge", refers + 1000), "No such edge"),
                    (("add-node", 99, "x"), "Unknown node kind")):
                status, output, error = edit(*arguments)
                self.assertEqual((status, output), (1, ""), arguments)
                self.assertIn(message, error)
                self.assertEqual(files(), before, arguments)

            self.assertEqual(edit("remove-edge", refers), (0, f"Removed edge {refers}\n", ""))
            self.assertEqual(edit("remove-node", number), (0, f"Removed node {number}\n", ""))
            nodes, edges, numbers = graph()
            self.assertNotIn(number, nodes)
            self.assertNotIn(refers, edges)
            self.assertEqual(numbers, {})


if __name__ == "__main__":
    unittest.main()
