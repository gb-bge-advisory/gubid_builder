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
from unittest.mock import patch

from gubid.build import build, build_library
from gubid.database import initialize
from gubid.example import create_consumer_example, create_control_example, create_example
from gubid.helper import (_apply_batch_connection, _recursive_groups, apply_batch, inspect_function,
                          inspect_node, inspect_nodes, search_nodes)
from gubid.interchange import export_json
from gubid.show import show_functions
from gubid.spec import BUILTINS, NodeKind as K, REGISTRY, RESERVED_NODE_ID_MAX
from gubid.stdlib import catalog


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "program.sqlite"
        create_example(self.path, user_function=True)
        self.base = RESERVED_NODE_ID_MAX + 1

    def batch(self, operations, **options):
        return {"format": "gubid-graph-batch", "version": 1,
                "operations": operations, **options}

    def right_edge(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return connection.execute(
                "SELECT id FROM edges WHERE source_id = ? AND kind = 1", (self.base + 17,)
            ).fetchone()[0]

    def test_graph_batch_errors_name_the_authored_operation(self):
        document = self.batch([
            {"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 1},
            {"op": "binary", "operator": "add", "left": "a", "right": "a"},
        ])
        with self.assertRaisesRegex(ValueError, r"^Operation 1 \(binary\): .*missing 'as' \(required: op, as"):
            apply_batch(self.path, document)
        document["operations"][1].update({"as": "sum", "left": "missing"})
        with self.assertRaisesRegex(ValueError, r"^Operation 1 \(binary, 'sum'\): Unknown node alias 'missing'"):
            apply_batch(self.path, document)

    def test_graph_batch_preview_validates_and_rolls_back(self):
        before = export_json(self.path)
        document = self.batch([
            {"op": "node", "as": "literal", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "edge", "source": 0, "target": "literal", "kind": 1, "position": -100},
        ])
        preview = apply_batch(self.path, document, preview=True)
        self.assertTrue(preview.pop("preview"))
        self.assertEqual(export_json(self.path), before)
        self.assertEqual(apply_batch(self.path, document), preview)
        self.assertNotEqual(export_json(self.path), before)

        before = export_json(self.path)
        semantic = self.batch([{"op": "intention", "node": self.base, "value": "previewed"}],
                              profile="executable", semantic=True)
        self.assertTrue(apply_batch(self.path, semantic, preview=True)["preview"])
        self.assertEqual(export_json(self.path), before)
        invalid = self.batch([{"op": "activation", "node": self.base, "value": 0}],
                             profile="executable", semantic=True)
        with self.assertRaises(ValueError):
            apply_batch(self.path, invalid, preview=True)
        self.assertEqual(export_json(self.path), before)
        with self.assertRaisesRegex(ValueError, "boolean"):
            apply_batch(self.path, document, preview=1)

    def test_graph_batch_preview_cli_stdin(self):
        before = export_json(self.path)
        document = self.batch([
            {"op": "node", "as": "literal", "kind": int(K.TEXT_CONSTANT), "value": "preview"},
        ])
        run = subprocess.run(
            [sys.executable, "-m", "gubid", "graph-apply", str(self.path), "-", "--preview"],
            input=json.dumps(document), capture_output=True, text=True, cwd=ROOT, check=True)
        result = json.loads(run.stdout)
        self.assertTrue(result["preview"])
        self.assertIn("literal", result["aliases"])
        self.assertEqual(export_json(self.path), before)

    def test_graph_batch_operation_limit_rejects_before_opening_database(self):
        document = self.batch([
            {"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 1},
            {"op": "node", "as": "b", "kind": int(K.INTEGER_CONSTANT), "value": 2},
        ])
        before = export_json(self.path)
        for limit in (0, 1, -1, True, 2**63):
            with self.subTest(limit=limit), patch("gubid.helper.sqlite3.connect") as connect:
                with self.assertRaises(ValueError):
                    apply_batch(self.path, document, preview=True, max_operations=limit)
                connect.assert_not_called()
        self.assertTrue(apply_batch(self.path, document, preview=True, max_operations=2)["preview"])
        self.assertTrue(apply_batch(self.path, self.batch([]), preview=True, max_operations=0)["preview"])
        self.assertEqual(export_json(self.path), before)
        result = subprocess.run(
            [sys.executable, "-m", "gubid", "graph-apply", str(self.path), "-", "--max-operations", "1"],
            input=json.dumps(document), capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("operation count", result.stderr)
        self.assertEqual(export_json(self.path), before)

    def test_graph_batch_writes_byte_literals_from_hex_atomically(self):
        before = export_json(self.path)
        for value in ("0", "00 ff", "zz", 123):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "hexadecimal"):
                apply_batch(self.path, self.batch([
                    {"op": "node", "as": "literal", "kind": int(K.BYTES_CONSTANT), "value": value}]))
            self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([
            {"op": "node", "as": "literal", "kind": int(K.BYTES_CONSTANT), "value": "00FF80"},
            {"op": "constant", "node": "literal", "value": "0080ff"},
        ]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT value FROM bytes_constants WHERE node_id = ?",
                                                (result["aliases"]["literal"],)).fetchone(), (b"\x00\x80\xff",))

    def test_graph_batch_on_caller_owned_memory_connection_commits_and_rolls_back(self):
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(":memory:")) as memory:
            source.backup(memory)
            created = _apply_batch_connection(memory, self.batch([
                {"op": "node", "as": "literal", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            ]))["aliases"]["literal"]
            self.assertEqual(memory.execute("SELECT value FROM integer_constants WHERE node_id = ?",
                                            (created,)).fetchone(), (42,))
            with self.assertRaises(ValueError):
                _apply_batch_connection(memory, self.batch([
                    {"op": "constant", "node": created, "value": 43},
                    {"op": "remove_node", "id": 2**62},
                ]))
            self.assertEqual(memory.execute("SELECT value FROM integer_constants WHERE node_id = ?",
                                            (created,)).fetchone(), (42,))
            memory.execute("BEGIN")
            with self.assertRaisesRegex(ValueError, "idle connection"):
                _apply_batch_connection(memory, self.batch([]))
            memory.rollback()

    def test_graph_batch_removes_signed_edge_ids_atomically(self):
        ids = (-(2**63), -1, 0, 2**63 - 1)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, 0, ?, 1, ?)",
                [(edge, self.base, index - 100) for index, edge in enumerate(ids)])
        before = export_json(self.path)
        for invalid in (True, -(2**63) - 1, 2**63, -99):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([
                    {"op": "remove_edge", "id": ids[0]},
                    {"op": "remove_edge", "id": invalid},
                ]))
            self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch([{"op": "remove_edge", "id": edge} for edge in ids]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM edges WHERE id IN (?, ?, ?, ?)", ids).fetchone()[0], 0)

    def test_graph_batch_updates_edge_without_changing_its_signed_id(self):
        edge = -(2**63)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, 0, ?, 1, -100)",
                (edge, self.base))
            connection.execute(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (0, 0, ?, 1, -99)",
                (self.base,))
        before = export_json(self.path)
        for operation in ({"op": "update_edge", "id": edge, "position": -99},
                          {"op": "update_edge", "id": edge, "kind": 2},
                          {"op": "update_edge", "id": edge, "position": True},
                          {"op": "update_edge", "id": edge},
                          {"op": "update_edge", "id": -7, "position": 3},
                          {"op": "update_edge", "id": edge, "source": self.base},
                          {"op": "update_edge", "id": edge, "target": 2**62}):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([operation]))
            self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([
            {"op": "update_edge", "id": edge, "target": "replacement", "position": -98},
            {"op": "update_edge", "id": 0, "position": -97},
            {"op": "node", "as": "replacement", "kind": int(K.INTEGER_CONSTANT), "value": 7},
        ]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT source_id, target_id, kind, position FROM edges WHERE id = ?", (edge,)).fetchone(),
                (0, result["aliases"]["replacement"], 1, -98))
            self.assertEqual(connection.execute("SELECT position FROM edges WHERE id = 0").fetchone(), (-97,))

    def test_graph_batch_moves_edges_atomically_across_gaps_and_signed_boundaries(self):
        source = apply_batch(self.path, self.batch([
            {"op": "node", "as": "source", "kind": int(K.INTEGER_CONSTANT), "value": 1},
        ]))["aliases"]["source"]
        ids = (-(2**63), -1, 0, 2**63 - 1)
        positions = (-(2**63), -3, 7, 2**63 - 1)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, 2, ?)",
                [(edge, source, self.base, position) for edge, position in zip(ids, positions)])

        def ordered():
            with closing(sqlite3.connect(self.path)) as connection:
                return connection.execute(
                    "SELECT id, position FROM edges WHERE source_id = ? ORDER BY position", (source,)
                ).fetchall()

        before = export_json(self.path)
        move = self.batch([{"op": "move_edge", "id": ids[3], "position": positions[0]}])
        self.assertTrue(apply_batch(self.path, move, preview=True)["preview"])
        self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, move)
        self.assertEqual(ordered(), [(ids[3], positions[0]), (ids[0], positions[0] + 1),
                                     (ids[1], -2), (ids[2], 8)])
        apply_batch(self.path, self.batch([
            {"op": "move_edge", "id": ids[0], "position": positions[3]},
            {"op": "move_edge", "id": ids[1], "position": 7},
            {"op": "move_edge", "id": ids[1], "position": 7},
        ]))
        self.assertEqual(ordered(), [(ids[3], positions[0]), (ids[2], 6),
                                     (ids[1], 7), (ids[0], positions[3])])
        before = export_json(self.path)
        for operation in ({"op": "move_edge", "id": True, "position": 0},
                          {"op": "move_edge", "id": ids[0], "position": True},
                          {"op": "move_edge", "id": ids[0], "position": 2**63},
                          {"op": "move_edge", "id": -42, "position": 0},
                          {"op": "move_edge", "id": ids[0]},
                          {"op": "move_edge", "id": ids[0], "position": 0, "source": source}):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([
                    {"op": "move_edge", "id": ids[2], "position": 5}, operation,
                ]))
            self.assertEqual(export_json(self.path), before)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = 7 WHERE id = ?", (ids[2],))
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "tied"):
            apply_batch(self.path, self.batch([{"op": "move_edge", "id": ids[0], "position": 0}]))
        self.assertEqual(export_json(self.path), before)

    def test_graph_batch_moves_virtual_root_edges(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, 0, ?, 1, ?)",
                [(-55, self.base, -300), (-56, self.base, -299)])
        apply_batch(self.path, self.batch([{"op": "move_edge", "id": -56, "position": -300}]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT id, position FROM edges WHERE id IN (-55, -56) ORDER BY position"
            ).fetchall(), [(-56, -300), (-55, -299)])

    def test_graph_batch_removes_nodes_and_owned_constants_without_cascading_edges(self):
        created = apply_batch(self.path, self.batch([
            {"op": "node", "as": "integer", "kind": int(K.INTEGER_CONSTANT), "value": 7},
            {"op": "node", "as": "text", "kind": int(K.TEXT_CONSTANT), "value": "example"},
            {"op": "node", "as": "bytes", "kind": int(K.BYTES_CONSTANT), "value": "00ff"},
            {"op": "edge", "source": 0, "target": "integer", "kind": 1, "position": -100},
        ]))
        integer, text, byte = (created["aliases"][name] for name in ("integer", "text", "bytes"))
        edge = created["edges"][0]
        before = export_json(self.path)
        for node in (integer, self.base, BUILTINS["int64_type"], 2**62):
            with self.subTest(node=node), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([{"op": "remove_node", "node": node}]))
            self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch([
            {"op": "remove_node", "node": integer},
            {"op": "remove_node", "node": text},
            {"op": "remove_node", "node": byte},
            {"op": "remove_edge", "id": edge},
        ]))
        with closing(sqlite3.connect(self.path)) as connection:
            for table, node in (("raw_nodes", integer), ("integer_constants", integer),
                                ("text_constants", text), ("bytes_constants", byte)):
                column = "id" if table == "raw_nodes" else "node_id"
                self.assertIsNone(connection.execute(
                    f"SELECT 1 FROM {table} WHERE {column} = ?", (node,)).fetchone())
            self.assertIsNone(connection.execute("SELECT 1 FROM edges WHERE id = ?", (edge,)).fetchone())
        transient = apply_batch(self.path, self.batch([
            {"op": "remove_node", "node": "transient"},
            {"op": "node", "as": "transient", "kind": int(K.INTEGER_CONSTANT), "value": 1},
        ]))["aliases"]["transient"]
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertIsNone(connection.execute("SELECT 1 FROM raw_nodes WHERE id = ?", (transient,)).fetchone())
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM integer_constants WHERE node_id = ?", (transient,)).fetchone())

    def test_graph_batch_node_removal_preserves_public_and_import_bindings(self):
        created = apply_batch(self.path, self.batch([
            {"op": "node", "as": "export", "kind": int(K.FUNCTION_DEFINITION)},
            {"op": "node", "as": "import", "kind": int(K.FUNCTION_DEFINITION)},
        ]))
        export, imported = (created["aliases"][name] for name in ("export", "import"))
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO public_functions (node_id) VALUES (?)", (export,))
            connection.execute(
                "INSERT INTO library_imports (local_node_id, library_id, external_id) VALUES (?, 1, 1)",
                (imported,))
        before = export_json(self.path)
        for node in (export, imported):
            with self.subTest(node=node), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([{"op": "remove_node", "node": node}]))
            self.assertEqual(export_json(self.path), before)
        with self.assertRaises(ValueError):
            apply_batch(self.path, self.batch([
                {"op": "remove_export", "node": export},
                {"op": "remove_import", "node": export},
            ]))
        self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch([
            {"op": "remove_node", "node": export},
            {"op": "remove_import", "node": imported},
            {"op": "remove_node", "node": imported},
            {"op": "remove_export", "node": export},
        ]))
        with closing(sqlite3.connect(self.path)) as connection:
            for table, column in (("raw_nodes", "id"), ("public_functions", "node_id"),
                                  ("library_imports", "local_node_id")):
                self.assertEqual(connection.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE {column} IN (?, ?)", (export, imported)).fetchone()[0], 0)

    def test_graph_batch_library_id_and_export_are_atomic_and_accept_aliases(self):
        before = export_json(self.path)
        operations = [
            {"op": "library_id", "value": 123},
            {"op": "export", "node": "function", "external_id": 7},
            {"op": "node", "as": "function", "kind": int(K.FUNCTION_DEFINITION)},
        ]
        for invalid in (
            [{"op": "export", "node": self.base, "external_id": 7}],
            [{"op": "library_id", "value": True}],
            operations + [{"op": "export", "node": self.base, "external_id": 7}],
            operations + [{"op": "activation", "node": self.base, "value": 0},
                          {"op": "export", "node": self.base, "external_id": 8}],
            operations + [{"op": "export", "node": BUILTINS["int64_type"], "external_id": 8}],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch(invalid))
            self.assertEqual(export_json(self.path), before)
        with self.assertRaises(ValueError):
            apply_batch(self.path, self.batch(operations, profile="library", semantic=True))
        self.assertEqual(export_json(self.path), before)
        function = apply_batch(self.path, self.batch(operations))["aliases"]["function"]
        apply_batch(self.path, self.batch([{"op": "export", "node": "next", "external_id": 8},
                                           {"op": "node", "as": "next", "kind": int(K.FUNCTION_DEFINITION)},
                                           {"op": "export", "node": function, "external_id": 9}]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT library_id FROM metadata").fetchone(), (123,))
            self.assertEqual(connection.execute(
                "SELECT external_id FROM public_functions WHERE node_id = ?", (function,)).fetchone(), (9,))
            self.assertEqual(connection.execute(
                "SELECT external_id FROM public_functions ORDER BY external_id").fetchall(), [(8,), (9,)])

    def test_graph_batch_imports_are_atomic_and_pin_standard_bundle(self):
        operations = [
            {"op": "import", "node": "bundled", "library_id": 6, "external_id": 1, "standard": True},
            {"op": "import", "node": "external", "library_id": 123, "external_id": 9},
            {"op": "node", "as": "bundled", "kind": int(K.EXTERNAL_FUNCTION)},
            {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)},
        ]
        before = export_json(self.path)
        for invalid in (
            operations + [{"op": "import", "node": "bundled", "library_id": 6, "external_id": 1}],
            [{**operations[0], "external_id": 2**62}, *operations[1:]],
            [{**operations[0], "standard": 1}, *operations[1:]],
            [{**operations[0], "library_id": 0}, *operations[1:]],
            [{**operations[0], "node": self.base}, *operations[1:]],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                apply_batch(self.path, self.batch(invalid))
            self.assertEqual(export_json(self.path), before)
        aliases = apply_batch(self.path, self.batch(operations))["aliases"]
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT library_id, external_id, source, bundle_version FROM library_imports WHERE local_node_id = ?",
                (aliases["bundled"],)).fetchone(), (6, 1, 1, catalog()["bundle_version"]))
            self.assertEqual(connection.execute(
                "SELECT library_id, external_id, source, bundle_version FROM library_imports WHERE local_node_id = ?",
                (aliases["external"],)).fetchone(), (123, 9, 0, None))
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM edges WHERE source_id IN (?, ?)",
                (aliases["bundled"], aliases["external"])).fetchone(), (0,))

    def test_function_inspection_separates_direct_and_transitive_calls(self):
        result = inspect_function(self.path, self.base)
        self.assertEqual(result["recursive_groups"], [])
        by_id = {function["node_id"]: function for function in result["functions"]}
        self.assertEqual(set(by_id), {self.base, self.base + 20})
        self.assertEqual(by_id[self.base]["signature"]["parameters"], [])
        self.assertEqual(by_id[self.base]["signature"]["returns"][0]["type_ids"],
                         [BUILTINS["int64_type"]])
        self.assertIn(self.base + 20, [call["target_id"] for call in by_id[self.base]["calls"]])
        self.assertNotIn(BUILTINS["add_int64"],
                         [call["target_id"] for call in by_id[self.base]["calls"]])
        self.assertIn(BUILTINS["add_int64"],
                      [call["target_id"] for call in by_id[self.base + 20]["calls"]])
        self.assertTrue(by_id[self.base + 20]["intentions"])
        with self.assertRaisesRegex(ValueError, "not a function definition"):
            inspect_function(self.path, BUILTINS["int64_type"])
        with closing(sqlite3.connect(self.path)) as connection:
            total_nodes = connection.execute("SELECT COUNT(*) FROM raw_nodes").fetchone()[0]
            total_edges = connection.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        self.assertEqual(inspect_function(self.path, self.base, max_nodes=total_nodes), result)
        self.assertEqual(inspect_function(self.path, self.base, max_edges=total_edges), result)
        for limit in (0, 1):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "node count exceeds limit"):
                inspect_function(self.path, self.base, max_nodes=limit)
        for limit in (-1, True, 2**63):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                inspect_function(self.path, self.base, max_nodes=limit)
            with self.subTest(edge_limit=limit), self.assertRaises(ValueError):
                inspect_function(self.path, self.base, max_edges=limit)
        for limit in range(total_edges + 1):
            try:
                bounded = inspect_function(self.path, self.base, max_edges=limit)
            except ValueError as error:
                self.assertIn("edge count exceeds limit", str(error))
            else:
                self.assertEqual(bounded, result)
                self.assertGreater(limit, 0)
                with self.assertRaisesRegex(ValueError, "edge count exceeds limit"):
                    inspect_function(self.path, self.base, max_edges=limit - 1)
                break
        else:
            self.fail("inspection counted repeated reads as distinct edges")
        output = subprocess.run(
            [sys.executable, "-m", "gubid", "function-inspect", str(self.path), str(self.base),
             "--max-nodes", "1"], text=True, capture_output=True)
        self.assertEqual(output.returncode, 2)
        self.assertEqual(output.stdout, "")
        self.assertIn("node count exceeds limit", output.stderr)
        output = subprocess.run(
            [sys.executable, "-m", "gubid", "function-inspect", str(self.path), str(self.base),
             "--max-edges", "0"], text=True, capture_output=True)
        self.assertEqual(output.returncode, 2)
        self.assertEqual(output.stdout, "")
        self.assertIn("edge count exceeds limit", output.stderr)

    def test_function_edge_limit_handles_signed_edge_ids(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            edges = connection.execute(
                "SELECT id FROM edges WHERE source_id = ? ORDER BY position, id LIMIT 2", (self.base,)
            ).fetchall()
            self.assertEqual(len(edges), 2)
            for old, new in zip(edges, (-(2**63), 0)):
                connection.execute("UPDATE edges SET id = ? WHERE id = ?", (new, old[0]))
            total_edges = connection.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        self.assertEqual(inspect_function(self.path, self.base, max_edges=total_edges),
                         inspect_function(self.path, self.base))
        with self.assertRaisesRegex(ValueError, "edge count exceeds limit"):
            inspect_function(self.path, self.base, max_edges=0)

    def test_node_inspection_reports_bounded_immediate_references_and_bytes(self):
        created = apply_batch(self.path, self.batch([
            {"op": "node", "as": "literal", "kind": int(K.BYTES_CONSTANT),
             "intention": "opaque bytes", "value": "00ff"},
        ]))
        node = created["aliases"]["literal"]
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                [(-1, 0, node, 1, -3), (0, self.base, node, 2, -2),
                 (-(2**63), node, self.base, 2, 4)])
        before = export_json(self.path)
        result = inspect_node(self.path, node, max_edges=3)
        self.assertEqual(result["node"], {"id": node, "kind": int(K.BYTES_CONSTANT),
                                          "intention": "opaque bytes", "activated": 1})
        self.assertEqual(result["constants"], {"bytes": "00ff"})
        self.assertEqual([edge["id"] for edge in result["incoming"]], [-1, 0])
        self.assertEqual([edge["id"] for edge in result["outgoing"]], [-(2**63)])
        self.assertFalse(result["entry"])
        self.assertIsNone(result["import"])
        self.assertIsNone(result["export"])
        self.assertTrue(inspect_node(self.path, self.base)["entry"])
        for invalid in (-1, True):
            with self.subTest(max_edges=invalid), self.assertRaises(ValueError):
                inspect_node(self.path, node, max_edges=invalid)
        with self.assertRaisesRegex(ValueError, "exceeds limit"):
            inspect_node(self.path, node, max_edges=2)
        with self.assertRaises(ValueError):
            inspect_node(self.path, 2**62)
        output = subprocess.run(
            [sys.executable, "-m", "gubid", "node-inspect", str(self.path), str(node), "--max-edges", "3"],
            text=True, capture_output=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertEqual(json.loads(output.stdout), result)
        batch = inspect_nodes(self.path, [node, self.base, node], max_nodes=3)
        self.assertEqual(batch, [result, inspect_node(self.path, self.base), result])
        batch[0]["node"]["intention"] = "changed"
        self.assertEqual(batch[2]["node"]["intention"], "opaque bytes")
        for nodes, options in (([node, node], {"max_nodes": 1}),
                               ([node, 2**62], {}), ([node], {"max_edges": 2}),
                               ([True], {}), ([node], {"max_nodes": -1})):
            with self.subTest(nodes=nodes, options=options), self.assertRaises(ValueError):
                inspect_nodes(self.path, nodes, **options)
        self.assertEqual(inspect_nodes(self.path, [], max_nodes=0), [])
        output = subprocess.run(
            [sys.executable, "-m", "gubid", "nodes-inspect", str(self.path),
             str(node), str(self.base), str(node), "--max-nodes", "3"], text=True, capture_output=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        document = json.loads(output.stdout)
        self.assertEqual(document["format"], "gubid-nodes-inspection")
        self.assertEqual(document["nodes"], [result, inspect_node(self.path, self.base), result])
        self.assertEqual(export_json(self.path), before)

    def test_nodes_inspection_pins_one_snapshot_during_concurrent_write(self):
        first, second = self.base, self.base + 1
        before = inspect_node(self.path, second)
        with closing(sqlite3.connect(self.path)) as setup:
            setup.execute("PRAGMA journal_mode=WAL")
        reader = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
        writer = sqlite3.connect(self.path)

        class Reader:
            def execute(self, query, parameters=()):
                cursor = reader.execute(query, parameters)
                if query.startswith("SELECT kind, intention, activated") and parameters == (first,):
                    writer.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?", ("after", second))
                    writer.commit()
                return cursor

            def close(self):
                reader.close()

        try:
            with patch("gubid.helper.sqlite3.connect", return_value=Reader()):
                result = inspect_nodes(self.path, [first, second])
            self.assertEqual(result[1], before)
            self.assertEqual(inspect_node(self.path, second)["node"]["intention"], "after")
        finally:
            writer.close()

    def test_nodes_search_filters_and_paginates_without_losing_matches(self):
        first = self.base + 100
        rows = [(first, -4, "cache\x00é中", 1), (first + 1, -4, "Cache é", 1),
                (first + 2, -4, "cache é", 0), (first + 3, 5, "cache é", 1),
                (first + 4, -4, "cache é again", 1)]
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, ?, ?)",
                                   rows)
        options = {"lower": first, "kind": -4, "activated": 1, "intention": "cache", "max_results": 1}
        page, next_lower = search_nodes(self.path, **options)
        self.assertEqual(page, [{"id": first, "kind": -4, "intention": "cache\x00é中", "activated": 1}])
        self.assertEqual(next_lower, first + 4)
        with self.assertRaisesRegex(ValueError, "scanned node count"):
            search_nodes(self.path, **options, max_scanned_nodes=4)
        self.assertEqual(search_nodes(self.path, **options, max_scanned_nodes=5), (page, next_lower))
        page, cursor = search_nodes(self.path, **{**options, "lower": next_lower})
        self.assertEqual([item["id"] for item in page], [first + 4])
        self.assertIsNone(cursor)
        self.assertEqual(search_nodes(self.path, **{**options, "upper": first + 4})[1], None)
        self.assertEqual(search_nodes(self.path, **{**options, "intention": "\x00é"})[0][0]["id"], first)
        self.assertEqual(search_nodes(self.path, lower=first + 1, upper=first, max_results=1), ([], None))
        self.assertEqual(search_nodes(self.path, lower=first + 1, upper=first,
                                      max_results=1, max_scanned_nodes=0), ([], None))
        for options in ({"max_results": 0}, {"max_results": True}, {"max_results": 1, "lower": 0},
                        {"max_results": 1, "upper": 2**63}, {"max_results": 1, "kind": -(2**63) - 1},
                        {"max_results": 1, "activated": True}, {"max_results": 1, "intention": b"x"},
                        {"max_results": 1, "max_scanned_nodes": True},
                        {"max_results": 1, "max_scanned_nodes": -1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                search_nodes(self.path, **options)
        output = subprocess.run(
            [sys.executable, "-m", "gubid", "nodes-search", str(self.path), "--lower", str(first),
             "--kind", "-4", "--activated", "1", "--intention", "cache", "--max-results", "1"],
            text=True, capture_output=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        document = json.loads(output.stdout)
        self.assertEqual(document["format"], "gubid-nodes-search")
        self.assertEqual((document["nodes"], document["next_lower"]),
                         search_nodes(self.path, lower=first, kind=-4, activated=1,
                                      intention="cache", max_results=1))
        legacy = subprocess.run(
            [sys.executable, "-m", "gubid", "nodes-search", str(self.path), "--lower", str(first),
             "--kind", "-4", "--activated", "1", "--intention", "cache", "--max-results", "1"],
            env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
            encoding="cp1252", capture_output=True)
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertEqual(json.loads(legacy.stdout), document)
        self.assertTrue(legacy.stdout.isascii())
        node_output = subprocess.run(
            [sys.executable, "-m", "gubid", "node-inspect", str(self.path), str(first)],
            env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
            encoding="cp1252", capture_output=True)
        self.assertEqual(node_output.returncode, 0, node_output.stderr)
        self.assertEqual(json.loads(node_output.stdout)["node"]["intention"], "cache\x00é中")
        failed = subprocess.run(
            [sys.executable, "-m", "gubid", "nodes-search", str(self.path), "--lower", str(first),
             "--kind", "-4", "--activated", "1", "--intention", "cache", "--max-results", "1",
             "--max-scanned-nodes", "4"], text=True, capture_output=True)
        self.assertEqual((failed.returncode, failed.stdout), (2, ""))

    def test_node_inspection_reports_export_and_import_bindings(self):
        created = apply_batch(self.path, self.batch([
            {"op": "library_id", "value": 20},
            {"op": "export", "node": "public", "external_id": 7},
            {"op": "import", "node": "external", "library_id": 30, "external_id": 9},
            {"op": "node", "as": "public", "kind": int(K.FUNCTION_DEFINITION)},
            {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)},
        ]))["aliases"]
        self.assertEqual(inspect_node(self.path, created["public"])["export"], {"external_id": 7})
        self.assertEqual(inspect_node(self.path, created["external"])["import"],
                         {"library_id": 30, "external_id": 9, "source": "external", "bundle_version": None})

    def test_function_inspection_reports_direct_and_mutual_recursion_in_drafts(self):
        call = self.base + 14
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                               (self.base + 20, call))
            connection.execute("UPDATE raw_nodes SET activated = 0 WHERE id = ?", (call,))
        self.assertEqual(inspect_function(self.path, self.base)["recursive_groups"],
                         [[self.base + 20]])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                               (self.base, call))
        self.assertEqual(inspect_function(self.path, self.base)["recursive_groups"],
                         [[self.base, self.base + 20]])

    def test_recursive_groups_handle_large_graphs_and_separate_cycles(self):
        def function(node, targets):
            return {"node_id": node, "calls": [
                {"target_id": target, "target_kind": K.FUNCTION_DEFINITION}
                for target in targets]}
        functions = [function(node, [node + 1]) for node in range(1, 1500)]
        functions.extend((function(1500, [1000]), function(1501, [1501]),
                          function(1502, [1501])))
        self.assertEqual(_recursive_groups(functions), [list(range(1000, 1501)), [1501]])

    def test_function_inspection_reports_external_binding(self):
        consumer = self.root / "consumer.sqlite"
        create_consumer_example(consumer, library_id=1234, external_id=77)
        result = inspect_function(consumer, self.base)
        calls = result["functions"][0]["calls"]
        binding = next(call["import"] for call in calls if call["import"])
        self.assertEqual((binding["library_id"], binding["external_id"]), (1234, 77))

    def test_activation_edits_are_atomic_and_accept_forward_aliases(self):
        result = apply_batch(self.path, self.batch([
            {"op": "activation", "node": "draft", "value": 0},
            {"op": "node", "as": "draft", "kind": int(K.INTEGER_CONSTANT), "value": 5},
            {"op": "activation", "node": self.base, "value": 0},
        ]))
        draft = result["aliases"]["draft"]
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT id, activated FROM raw_nodes WHERE id IN (?, ?) ORDER BY id",
                (self.base, draft)).fetchall(), [(self.base, 0), (draft, 0)])
        self.assertEqual(inspect_function(self.path, self.base)["functions"][0]["activated"], 0)
        apply_batch(self.path, self.batch([{"op": "activation", "node": self.base, "value": 1}]))
        before = export_json(self.path)
        for operation in ({"op": "activation", "node": self.base, "value": True},
                          {"op": "activation", "node": self.base, "value": 2},
                          {"op": "activation", "node": self.base, "value": 0, "extra": 1},
                          {"op": "activation", "node": 2**62, "value": 0}):
            with self.subTest(operation=operation):
                with self.assertRaises(ValueError):
                    apply_batch(self.path, self.batch([
                        {"op": "activation", "node": draft, "value": 1}, operation]))
                self.assertEqual(export_json(self.path), before)
        with self.assertRaisesRegex(ValueError, "inactive"):
            apply_batch(self.path, self.batch([
                {"op": "activation", "node": self.base, "value": 0},
            ], profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)

    def test_function_inspection_reports_ordered_call_bindings_and_drafts(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = 8 WHERE source_id = ? AND target_id = ?",
                               (self.base + 15, self.base + 16))
            connection.execute("UPDATE edges SET position = 3 WHERE source_id = ? AND target_id = ?",
                               (self.base + 15, self.base + 17))
            connection.execute("DELETE FROM edges WHERE source_id = ? AND kind = 2",
                               (self.base + 17,))
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) "
                               "VALUES (?, ?, 1, 2)", (self.base + 17, self.base + 18))
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) "
                               "VALUES (?, ?, 2, 4)",
                               (self.base + 16, BUILTINS["add_right_argument"]))
            edge_ids = dict(connection.execute(
                "SELECT target_id, id FROM edges WHERE source_id = ? AND kind = 1",
                (self.base + 15,)))
            list_edge = connection.execute(
                "SELECT id FROM edges WHERE source_id = ? AND target_id = ? AND kind = 1",
                (self.base + 14, self.base + 15)).fetchone()[0]
        result = inspect_function(self.path, self.base)
        functions = {item["node_id"]: item for item in result["functions"]}
        calls = {item["node_id"]: item for item in functions[self.base + 20]["calls"]}
        self.assertEqual(calls[self.base + 14]["argument_lists"], [{
            "node_id": self.base + 15, "edge_id": list_edge, "position": 1,
            "arguments": [
                {"node_id": self.base + 17, "kind": int(K.ARGUMENT),
                 "edge_id": edge_ids[self.base + 17], "position": 3,
                 "definition_ids": [], "value_ids": [self.base + 19, self.base + 18]},
                {"node_id": self.base + 16, "kind": int(K.ARGUMENT),
                 "edge_id": edge_ids[self.base + 16], "position": 8,
                 "definition_ids": [BUILTINS["add_left_argument"],
                                    BUILTINS["add_right_argument"]],
                 "value_ids": [self.base + 18]},
            ],
        }])
        entry_calls = {item["node_id"]: item for item in functions[self.base]["calls"]}
        self.assertEqual(entry_calls[self.base + 34]["argument_lists"][0]["arguments"], [])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("DELETE FROM edges WHERE source_id = ? AND target_id = ?",
                               (self.base + 34, self.base + 35))
        result = inspect_function(self.path, self.base)
        entry = next(item for item in result["functions"] if item["node_id"] == self.base)
        call = next(item for item in entry["calls"] if item["node_id"] == self.base + 34)
        self.assertEqual(call["argument_lists"], [])

    @unittest.skipUnless(CC, "C compiler required")
    def test_atomic_edit_with_forward_alias_and_semantic_validation(self):
        document = self.batch([
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "answer", "kind": 1, "position": 1},
            {"op": "node", "as": "answer", "kind": int(K.INTEGER_CONSTANT), "value": 80,
             "intention": "Set the second operand."},
            {"op": "intention", "node": "answer", "value": "Set the revised operand."},
        ], profile="executable", semantic=True)
        result = apply_batch(self.path, document)
        self.assertEqual(len(result["edges"]), 1)
        self.assertEqual(result["aliases"]["answer"], result["nodes"][0])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            self.assertEqual(connection.execute("SELECT value FROM integer_constants WHERE node_id = ?",
                                                (result["nodes"][0],)).fetchone()[0], 80)
        _, executable = build(self.path, "edited", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "100\n")

    def test_function_builder_documents_argument_and_return_definitions(self):
        operation = {"op": "function", "as": "identity", "body_as": "body", "return_as": "return",
                     "return_argument_as": "return_value", "return_definition_as": "result",
                     "result_type": BUILTINS["int64_type"], "intention": "Return the input.",
                     "result_intention": "The input value, unchanged.",
                     "return_argument_intention": "Value returned to the caller.",
                     "arguments": [{"as": "input", "type": BUILTINS["int64_type"],
                                    "intention": "Value to return."}]}
        before = export_json(self.path)
        for invalid in ({"result_intention": 1}, {"return_argument_intention": None},
                        {"arguments": [{"as": "input", "type": BUILTINS["int64_type"], "intention": False}]}):
            with self.assertRaisesRegex(ValueError, "intention"):
                apply_batch(self.path, self.batch([operation | invalid]))
            self.assertEqual(export_json(self.path), before)
        self.assertTrue(apply_batch(self.path, self.batch([operation]), preview=True)["preview"])
        self.assertEqual(export_json(self.path), before)
        aliases = apply_batch(self.path, self.batch([operation]))["aliases"]
        nodes = inspect_nodes(self.path, [aliases[name] for name in ("identity", "input", "result", "return_value")])
        self.assertEqual([item["node"]["intention"] for item in nodes],
                         ["Return the input.", "Value to return.", "The input value, unchanged.",
                          "Value returned to the caller."])
        function = inspect_function(self.path, aliases["identity"])["functions"][0]
        signature = function["signature"]
        self.assertEqual(signature["parameters"], [
            {"definition_id": aliases["input"], "intention": "Value to return.",
             "type_ids": [BUILTINS["int64_type"]]}])
        self.assertEqual(signature["returns"], [
            {"definition_id": aliases["result"], "intention": "The input value, unchanged.",
             "type_ids": [BUILTINS["int64_type"]]}])
        ghost = next(item for item in function["ghosts"] if item["node_id"] == aliases["return"])
        self.assertEqual(ghost["scope"], "function")
        self.assertEqual(ghost["prototypes"][0]["parameters"], [
            {"definition_id": aliases["return_value"], "intention": "Value returned to the caller.",
             "type_ids": [BUILTINS["int64_type"]]}])

        def minimum_budget(name):
            for limit in range(100):
                try:
                    inspect_function(self.path, aliases["identity"], **{name: limit})
                except ValueError as error:
                    self.assertIn("count exceeds limit", str(error))
                else:
                    return limit
            self.fail(f"No successful {name} budget")

        with_prototype = (minimum_budget("max_nodes"), minimum_budget("max_edges"))
        with closing(sqlite3.connect(self.path)) as connection, connection:
            edge = connection.execute(
                "SELECT id, target_id, position FROM edges WHERE source_id = ? AND kind = 1",
                (aliases["return"],)).fetchone()
            connection.execute("DELETE FROM edges WHERE id = ?", (edge[0],))
        ghost = inspect_function(self.path, aliases["identity"])["functions"][0]["ghosts"][0]
        self.assertEqual(ghost["prototypes"], [])
        without_prototype = (minimum_budget("max_nodes"), minimum_budget("max_edges"))
        self.assertGreater(with_prototype[0], without_prototype[0])
        self.assertGreater(with_prototype[1], without_prototype[1])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, 1, ?)",
                               (edge[0], aliases["return"], edge[1], edge[2]))
            function_prototype = connection.execute(
                "SELECT edges.target_id FROM edges JOIN raw_nodes ON raw_nodes.id = edges.target_id "
                "WHERE edges.source_id = ? AND edges.kind = 1 AND raw_nodes.kind = ?",
                (aliases["identity"], int(K.FUNCTION_PROTOTYPE))).fetchone()[0]
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, ?)",
                               (aliases["return"], function_prototype, edge[2] + 1))
        ghost = inspect_function(self.path, aliases["identity"])["functions"][0]["ghosts"][0]
        self.assertEqual([prototype["node_id"] for prototype in ghost["prototypes"]],
                         [edge[1], function_prototype])

    @unittest.skipUnless(CC, "C compiler required")
    @unittest.skipUnless(CC, "C compiler required")
    def test_function_builder_creates_callable_typed_functions(self):
        operations = [
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_return",
             "return_argument_as": "main_result", "result_type": BUILTINS["int64_type"],
             "arguments": [], "intention": "Return the input through a local function."},
            {"op": "function", "as": "identity", "body_as": "identity_body",
             "return_as": "identity_return", "return_argument_as": "identity_result",
             "result_type": BUILTINS["int64_type"],
             "prototype_as": "identity_prototype", "returns_as": "identity_returns",
             "arguments_as": "identity_arguments", "return_definition_as": "identity_return_definition",
             "ghost_prototype_as": "identity_ghost_prototype", "ghost_returns_as": "identity_ghost_returns",
             "ghost_arguments_as": "identity_ghost_arguments",
             "result_intention": "The input, unchanged.",
             "arguments": [{"as": "identity_input", "type": BUILTINS["int64_type"],
                            "intention": "The value to return."}]},
            {"op": "argument_ref", "as": "input_value", "definition": "identity_input"},
            {"op": "return", "as": "identity_done", "ghost": "identity_return",
             "definition": "identity_result", "value": "input_value",
             "block": "identity_body", "position": 0},
            {"op": "call", "as": "identity_call", "function": "identity",
             "arguments": [{"definition": "identity_input", "value": "number"}]},
            {"op": "call", "as": "main_done", "function": "main_return",
             "arguments": [{"definition": "main_result", "value": "identity_call"}],
             "block": "main_body", "position": 0},
            {"op": "node", "as": "number", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]
        original = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[1] = {**invalid[1], "arguments": [{"as": "identity_input", "type": "number"}]}
        with self.assertRaisesRegex(ValueError, "built-in type"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        invalid[1] = {**operations[1], "return_as": "identity_input"}
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        invalid[1] = {**operations[1], "prototype_as": "identity_input"}
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertIn(result["aliases"]["identity_input"], result["nodes"])
        with closing(sqlite3.connect(self.path)) as connection:
            for source, target in (("identity", "identity_prototype"),
                                   ("identity_prototype", "identity_returns"),
                                   ("identity_prototype", "identity_arguments"),
                                   ("identity_returns", "identity_return_definition"),
                                   ("identity_return", "identity_ghost_prototype"),
                                   ("identity_ghost_prototype", "identity_ghost_returns"),
                                   ("identity_ghost_prototype", "identity_ghost_arguments"),
                                   ("identity_ghost_arguments", "identity_result")):
                self.assertEqual(connection.execute(
                    "SELECT COUNT(*) FROM edges WHERE source_id = ? AND target_id = ? AND kind = 1",
                    (result["aliases"][source], result["aliases"][target])).fetchone()[0], 1)
        _, executable = build(self.path, "function-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_inferred_calls_use_final_forward_prototypes_and_compile(self):
        operations = [
            {"op": "call_inferred", "as": "done", "function": "main_return",
             "arguments": [{"value": "call", "as": "result_arg"}],
             "block": "main_body", "position": 0},
            {"op": "call_inferred", "as": "call", "function": "identity",
             "arguments": [{"value": "number", "as": "input_arg"}], "arguments_as": "args"},
            {"op": "call_inferred", "as": "identity_done", "function": "identity_return",
             "arguments": [{"value": "input_value"}], "block": "identity_body", "position": 0},
            {"op": "argument_ref", "as": "input_value", "definition": "input"},
            {"op": "function", "as": "identity", "body_as": "identity_body",
             "return_as": "identity_return", "return_argument_as": "identity_result",
             "result_type": BUILTINS["int64_type"],
             "arguments": [{"as": "input", "type": BUILTINS["int64_type"]}]},
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "main_return",
             "return_argument_as": "main_result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "node", "as": "number", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]
        document = self.batch(operations, profile="executable", semantic=True)
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[-2] = {**invalid[-2], "kind": int(K.TEXT_CONSTANT), "value": "wrong type"}
        with self.assertRaisesRegex(ValueError, "type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        self.assertTrue(apply_batch(self.path, document, preview=True)["preview"])
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, document)
        with closing(sqlite3.connect(self.path)) as connection:
            for argument, definition in (("input_arg", "input"), ("result_arg", "main_result")):
                self.assertEqual(connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND position = 0 AND kind = 2",
                    (result["aliases"][argument],)).fetchone()[0], result["aliases"][definition])
        _, executable = build(self.path, "inferred-calls", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    def test_inferred_call_order_external_and_failures_are_atomic(self):
        setup = [
            {"op": "function", "as": "function", "body_as": "body", "prototype_as": "proto",
             "arguments_as": "definitions", "return_as": "ghost", "return_argument_as": "result",
             "result_type": BUILTINS["int64_type"],
             "arguments": [{"as": "first", "type": BUILTINS["int64_type"]},
                           {"as": "second", "type": BUILTINS["int64_type"]}]},
            {"op": "node", "as": "value", "kind": int(K.INTEGER_CONSTANT), "value": 1},
        ]
        call = {"op": "call_inferred", "as": "call", "function": "function",
                "arguments": [{"value": "value", "as": "arg1"}, {"value": "value", "as": "arg2"}]}
        before = export_json(self.path)
        invalid = [
            ([{**call, "arguments": [{"value": "value"}]}, *setup], "argument count"),
            ([{**call, "function": "value"}, *setup], "prototype-backed function"),
            ([call, *setup, {"op": "edge", "source": "definitions", "target": "first",
                             "kind": 1, "position": 2}], "duplicate definitions"),
            ([call, *setup, {"op": "node", "as": "other", "kind": int(K.FUNCTION_PROTOTYPE)},
              {"op": "edge", "source": "function", "target": "other", "kind": 1, "position": 3}],
             "exactly one prototype"),
            ([call, *setup, {"op": "edge", "source": "arg1", "target": "first",
                             "kind": 2, "position": 0}], "already has an edge"),
            ([{**call, "arguments": [{"value": "value", "definition": "first"}]}, *setup], "fields"),
            ([{**call, "function": "external"}, *setup,
              {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)}],
             "exactly one prototype"),
            ([{**call, "function": BUILTINS["add_int64"]}, *setup], "prototype-backed function"),
        ]
        for operations, error in invalid:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                apply_batch(self.path, self.batch(operations))
            self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([call, *setup]))
        with closing(sqlite3.connect(self.path)) as connection:
            for argument, definition in (("arg1", "first"), ("arg2", "second")):
                self.assertEqual(connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND position = 0 AND kind = 2",
                    (result["aliases"][argument],)).fetchone()[0], result["aliases"][definition])

        external = [
            {"op": "call_inferred", "as": "external_call", "function": "external",
             "arguments": [{"value": "value", "as": "external_arg"}]},
            {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)},
            {"op": "node", "as": "proto", "kind": int(K.FUNCTION_PROTOTYPE)},
            {"op": "node", "as": "parameters", "kind": int(K.ARGUMENT_DEFINITIONS_LIST)},
            {"op": "node", "as": "parameter", "kind": int(K.ARGUMENT_DEFINITION)},
            {"op": "node", "as": "value", "kind": int(K.INTEGER_CONSTANT), "value": 2},
            {"op": "edge", "source": "external", "target": "proto", "kind": 1, "position": 0},
            {"op": "edge", "source": "proto", "target": "parameters", "kind": 1, "position": 1},
            {"op": "edge", "source": "parameters", "target": "parameter", "kind": 1, "position": 0},
        ]
        result = apply_batch(self.path, self.batch(external))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 0 AND kind = 2",
                (result["aliases"]["external_arg"],)).fetchone()[0], result["aliases"]["parameter"])

    @unittest.skipUnless(CC, "C compiler required")
    def test_aggregate_values_calls_locals_and_copy_updates(self):
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["aggregate_get"], BUILTINS["aggregate_set"],
                                               BUILTINS["text_type"], BUILTINS["bytes_type"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "function", "as": "identity", "body_as": "identity_body", "return_as": "identity_return",
             "return_argument_as": "identity_result", "result_type": "page_type",
             "arguments": [{"as": "page_argument", "type": "page_type"}]},
            {"op": "argument_ref", "as": "page_argument_value", "definition": "page_argument"},
            {"op": "call_inferred", "as": "identity_done", "function": "identity_return",
             "arguments": [{"value": "page_argument_value"}], "block": "identity_body", "position": 0},
            {"op": "aggregate_type", "as": "page_type",
             "fields": [BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"]]},
            {"op": "aggregate_value", "as": "page", "type": "page_type",
             "values": ["forty", "name", "data"]},
            {"op": "local", "as": "original", "value_as": "original_value", "type": "page_type",
             "initial": "page", "block": "body", "position": 0},
            {"op": "call_inferred", "as": "copy", "function": "identity",
             "arguments": [{"value": "original_value"}]},
            {"op": "local", "as": "working", "value_as": "working_value", "type": "page_type",
             "initial": "copy", "block": "body", "position": 1},
            {"op": "aggregate_set", "as": "updated", "value": "working_value", "index": "zero",
             "field": "forty_two"},
            {"op": "assign", "as": "assign", "variable": "working", "value": "updated",
             "block": "body", "position": 2},
            {"op": "aggregate_get", "as": "old", "value": "original_value", "index": "zero"},
            {"op": "aggregate_get", "as": "new", "value": "working_value", "index": "zero"},
            {"op": "binary", "as": "answer", "operator": "add", "left": "old", "right": "new"},
            {"op": "return", "as": "done", "ghost": "return", "definition": "result", "value": "answer",
             "block": "body", "position": 5},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("forty", 40), ("forty_two", 42), ("one", 1), ("two", 2))),
            {"op": "node", "as": "name", "kind": int(K.TEXT_CONSTANT), "value": "page"},
            {"op": "node", "as": "data", "kind": int(K.BYTES_CONSTANT), "value": "00ff"},
            {"op": "aggregate_set", "as": "with_name", "value": "working_value", "index": "one",
             "field": "name"},
            {"op": "aggregate_get", "as": "read_name", "value": "with_name", "index": "one"},
            {"op": "aggregate_get", "as": "read_data", "value": "working_value", "index": "two"},
            {"op": "local", "as": "saved_name", "value_as": "name_value", "type": BUILTINS["text_type"],
             "initial": "read_name", "block": "body", "position": 3},
            {"op": "local", "as": "saved_data", "value_as": "data_value", "type": BUILTINS["bytes_type"],
             "initial": "read_data", "block": "body", "position": 4},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        document = self.batch(operations, profile="executable", semantic=True)
        invalid = [dict(operation) for operation in operations]
        invalid[6] = {**invalid[6], "values": ["name", "forty", "data"]}
        with self.assertRaisesRegex(ValueError, "field 0.*incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid[6] = {**operations[6], "values": ["forty"]}
        with self.assertRaisesRegex(ValueError, "incorrect field count"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[16] = {**invalid[16], "value": -1}
        with self.assertRaisesRegex(ValueError, "no field at index -1"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid[16] = {**invalid[16], "value": 3}
        with self.assertRaisesRegex(ValueError, "no field at index 3"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[10] = {**invalid[10], "field": "name"}
        with self.assertRaisesRegex(ValueError, "field 0.*incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[12] = {**invalid[12], "index": "name"}
        with self.assertRaisesRegex(ValueError, "INTEGER_CONSTANT"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[9] = {**invalid[9], "type": "different_type"}
        invalid.append({"op": "aggregate_type", "as": "different_type",
                        "fields": [BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"]]})
        with self.assertRaisesRegex(ValueError, "incompatible initializer"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, document)
        from gubid.compiler import compile_c, compile_library
        from gubid.library import export_function, set_library_id
        source, binary = self.root / "aggregate.c", self.root / "aggregate"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(subprocess.run([str(binary)], capture_output=True, text=True,
                                        check=True).stdout, "82\n")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 13")
        with self.assertRaisesRegex(ValueError, "registry version 14"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 14")
        set_library_id(self.path, 8888)
        export_function(self.path, result["aliases"]["main"], 2)
        library_source = self.root / "aggregate-library.c"
        library_source.write_text(compile_library(self.path)[0], encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-c", str(library_source), "-o", str(self.root / "aggregate-library.o")],
                       capture_output=True, text=True, check=True)
        export_function(self.path, result["aliases"]["identity"], 1)
        self.assertIn("gubid_lib_8888_fn_1", compile_library(self.path)[0])
        if AR:
            _, _, _, manifest = build_library(self.path, "flat-aggregate-library", cc=CC, ar=AR,
                                              output_root=self.root / "build", linkage="static")
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["abi"],
                             "gubid-aggregate-values-v1")

    @unittest.skipUnless(CC, "C compiler required")
    def test_aggregate_empty_value_and_exception_recovery(self):
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["aggregate_get"], BUILTINS["overflow_exception"],
                                               BUILTINS["io_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "aggregate_type", "as": "empty_type", "fields": []},
            {"op": "aggregate_value", "as": "empty", "type": "empty_type", "values": []},
            {"op": "local", "as": "empty_local", "value_as": "empty_ref", "type": "empty_type",
             "initial": "empty", "block": "body", "position": 0},
            {"op": "aggregate_type", "as": "record_type",
             "fields": [BUILTINS["int64_type"], BUILTINS["int64_type"]]},
            {"op": "aggregate_value", "as": "failed", "type": "record_type", "values": ["failure", "later"]},
            {"op": "aggregate_value", "as": "fallback", "type": "record_type", "values": ["answer", "zero"]},
            {"op": "throw", "as": "failure", "exception": BUILTINS["overflow_exception"],
             "result_type": BUILTINS["int64_type"]},
            {"op": "throw", "as": "later", "exception": BUILTINS["io_exception"],
             "result_type": BUILTINS["int64_type"]},
            {"op": "try", "as": "guarded", "body": "failed",
             "catches": [{"type": BUILTINS["overflow_exception"], "value": "fallback"}], "finally": "zero"},
            {"op": "aggregate_get", "as": "value", "value": "guarded", "index": "zero"},
            {"op": "return", "as": "done", "ghost": "return", "definition": "result",
             "value": "value", "block": "body", "position": 1},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "answer", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[11] = {**invalid[11], "value": "empty_ref"}
        with self.assertRaisesRegex(ValueError, "no field at index 0"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        from gubid.compiler import compile_c
        source, binary = self.root / "aggregate-exception.c", self.root / "aggregate-exception"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(subprocess.run([str(binary)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_aggregate_field_order_and_scoped_cleanup_on_failure(self):
        from gubid.library import bind_function
        allocate, read, write, free = (self.base + 10000 + index * 100 for index in range(4))
        for node, operation in ((allocate, 1), (read, 3), (write, 4), (free, 7)):
            bind_function(self.path, node, 5, operation, standard=True)
        integer = BUILTINS["int64_type"]
        handle = BUILTINS["numeric_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [handle, BUILTINS["aggregate_get"], BUILTINS["aggregate_set"],
                                               BUILTINS["overflow_exception"], BUILTINS["bounds_exception"],
                                               BUILTINS["try_statement"]]},
            {"op": "function", "as": "mark", "body_as": "mark_body", "return_as": "mark_return",
             "return_argument_as": "mark_result", "result_type": integer,
             "arguments": [{"as": "mark_buffer", "type": handle}, {"as": "mark_value", "type": integer}]},
            {"op": "argument_ref", "as": "mark_buffer_ref", "definition": "mark_buffer"},
            {"op": "argument_ref", "as": "mark_value_ref", "definition": "mark_value"},
            {"op": "checked_call", "as": "mark_write", "function": write,
             "arguments": [{"value": "mark_buffer_ref"}, {"value": "zero"}, {"value": "mark_value_ref"}],
             "block": "mark_body", "position": 0},
            {"op": "return", "as": "mark_done", "ghost": "mark_return", "definition": "mark_result",
             "value": "mark_value_ref", "block": "mark_body", "position": 1},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": integer, "arguments": []},
            {"op": "aggregate_type", "as": "pair", "fields": [integer, integer]},
            {"op": "checked_call", "as": "initial", "function": allocate, "arguments": [{"value": "one"}]},
            {"op": "local", "as": "saved", "value_as": "saved_ref", "type": handle, "initial": "initial",
             "block": "body", "position": 0},
            {"op": "checked_call", "as": "free_initial", "function": free,
             "arguments": [{"value": "saved_ref"}], "block": "body", "position": 1},
            {"op": "local", "as": "observed", "value_as": "observed_ref", "type": integer,
             "initial": "zero", "block": "body", "position": 2},
            {"op": "try_statement", "as": "guard", "body": "protected",
             "catches": [{"type": BUILTINS["overflow_exception"], "block": "handler"}],
             "finally": "final", "block": "body", "position": 3},
            {"op": "buffer_scope", "as": "scope", "resource_as": "resource", "value_as": "resource_ref",
             "family": "numeric", "allocate": allocate, "free": free, "length": "one",
             "body": "scope_body", "block": "protected", "position": 0},
            {"op": "assign", "as": "save", "variable": "saved", "value": "resource_ref",
             "block": "scope_body", "position": 0},
            *({"op": "call_inferred", "as": f"mark_{name}", "function": "mark",
               "arguments": [{"value": "resource_ref"}, {"value": name}]}
              for name in ("one", "two", "three", "four")),
            {"op": "aggregate_value", "as": "ordered", "type": "pair",
             "values": ["mark_one", "mark_two"]},
            {"op": "local", "as": "ordered_local", "value_as": "ordered_ref", "type": "pair",
             "initial": "ordered", "block": "scope_body", "position": 1},
            {"op": "aggregate_get", "as": "first", "value": "ordered_ref", "index": "zero"},
            {"op": "aggregate_get", "as": "second", "value": "ordered_ref", "index": "one"},
            {"op": "checked_call", "as": "last", "function": read,
             "arguments": [{"value": "resource_ref"}, {"value": "zero"}]},
            {"op": "binary", "as": "first_two", "operator": "add", "left": "first", "right": "second"},
            {"op": "binary", "as": "ordered_sum", "operator": "add", "left": "first_two", "right": "last"},
            {"op": "assign", "as": "save_order", "variable": "observed", "value": "ordered_sum",
             "block": "scope_body", "position": 2},
            {"op": "aggregate_set", "as": "updated", "value": "ordered", "index": "zero",
             "field": "mark_three"},
            {"op": "local", "as": "updated_local", "value_as": "updated_ref", "type": "pair",
             "initial": "updated", "block": "scope_body", "position": 3},
            {"op": "aggregate_get", "as": "updated_first", "value": "updated_ref", "index": "zero"},
            {"op": "aggregate_get", "as": "updated_second", "value": "updated_ref", "index": "one"},
            {"op": "checked_call", "as": "after_update", "function": read,
             "arguments": [{"value": "resource_ref"}, {"value": "zero"}]},
            {"op": "binary", "as": "updated_fields", "operator": "add",
             "left": "updated_first", "right": "updated_second"},
            {"op": "binary", "as": "updated_sum", "operator": "add", "left": "updated_fields",
             "right": "after_update"},
            {"op": "binary", "as": "both_sums", "operator": "add", "left": "observed_ref",
             "right": "updated_sum"},
            {"op": "assign", "as": "save_update", "variable": "observed", "value": "both_sums",
             "block": "scope_body", "position": 4},
            {"op": "call_inferred", "as": "reset_marker", "function": "mark",
             "arguments": [{"value": "resource_ref"}, {"value": "two"}],
             "block": "scope_body", "position": 5},
            {"op": "throw", "as": "failure", "exception": BUILTINS["overflow_exception"],
             "result_type": integer},
            {"op": "aggregate_type", "as": "triple", "fields": [integer, integer, integer]},
            {"op": "aggregate_value", "as": "failed", "type": "triple",
             "values": ["mark_three", "failure", "mark_four"]},
            {"op": "checked_call", "as": "after_failure", "function": read,
             "arguments": [{"value": "resource_ref"}, {"value": "zero"}]},
            {"op": "aggregate_value", "as": "fallback", "type": "triple",
             "values": ["after_failure", "zero", "zero"]},
            {"op": "try", "as": "recover", "body": "failed",
             "catches": [{"type": BUILTINS["overflow_exception"], "value": "fallback"}], "finally": "zero"},
            {"op": "local", "as": "failed_local", "value_as": "failed_ref", "type": "triple",
             "initial": "recover", "block": "scope_body", "position": 6},
            {"op": "aggregate_get", "as": "failure_state", "value": "failed_ref", "index": "zero"},
            {"op": "binary", "as": "observed_after_failure", "operator": "add",
             "left": "observed_ref", "right": "failure_state"},
            {"op": "assign", "as": "save_failure", "variable": "observed", "value": "observed_after_failure",
             "block": "scope_body", "position": 7},
            {"op": "local", "as": "unhandled_local", "value_as": "unhandled_ref", "type": "triple",
             "initial": "failed", "block": "scope_body", "position": 8},
            {"op": "checked_call", "as": "caught_value", "function": read,
             "arguments": [{"value": "saved_ref"}, {"value": "zero"}]},
            {"op": "try", "as": "freed_check", "body": "caught_value",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "ten"}], "finally": "zero"},
            {"op": "binary", "as": "answer", "operator": "add", "left": "observed_ref",
             "right": "freed_check"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "answer", "block": "body", "position": 4},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)}
              for name in ("protected", "handler", "final", "scope_body")),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2), ("three", 3), ("four", 4), ("ten", 10))),
            {"op": "entry", "node": "main"},
        ]
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "aggregate-field-cleanup", cc=CC, ar=AR,
                              output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "26\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_nested_aggregate_values_and_cycle_rejection(self):
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["aggregate_get"], BUILTINS["aggregate_set"],
                                               BUILTINS["text_type"], BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "outer", "fields": ["inner", BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "inner", "fields": [BUILTINS["int64_type"], BUILTINS["text_type"]]},
            {"op": "aggregate_value", "as": "inner_value", "type": "inner", "values": ["forty", "name"]},
            {"op": "aggregate_value", "as": "outer_value", "type": "outer", "values": ["inner_value", "data"]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "local", "as": "record", "value_as": "record_value", "type": "outer",
             "initial": "outer_value", "block": "body", "position": 0},
            {"op": "aggregate_get", "as": "nested", "value": "record_value", "index": "zero"},
            {"op": "aggregate_set", "as": "nested_update", "value": "nested", "index": "zero",
             "field": "answer"},
            {"op": "aggregate_set", "as": "outer_update", "value": "record_value", "index": "zero",
             "field": "nested_update"},
            {"op": "assign", "as": "write", "variable": "record", "value": "outer_update",
             "block": "body", "position": 1},
            {"op": "aggregate_get", "as": "new_nested", "value": "record_value", "index": "zero"},
            {"op": "aggregate_get", "as": "value", "value": "new_nested", "index": "zero"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "value", "block": "body", "position": 2},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("forty", 40), ("answer", 42))),
            {"op": "node", "as": "name", "kind": int(K.TEXT_CONSTANT), "value": "nested"},
            {"op": "node", "as": "data", "kind": int(K.BYTES_CONSTANT), "value": "00ff"},
            {"op": "entry", "node": "main"},
        ]
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 14")
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "Nested aggregates require language registry version 15"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 15")
        before = export_json(self.path)
        for fields in (["outer", BUILTINS["text_type"]], ["inner", BUILTINS["text_type"]]):
            invalid = [dict(operation) for operation in operations]
            invalid[2] = {**invalid[2], "fields": fields}
            with self.assertRaisesRegex(ValueError, "recursive value definition"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        from gubid.compiler import compile_c
        source, binary = self.root / "aggregate-nested.c", self.root / "aggregate-nested"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(subprocess.run([str(binary)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    def test_nested_aggregate_depth_limit_applies_to_cached_types(self):
        types = [
            {"op": "aggregate_type", "as": f"type_{index}",
             "fields": [f"type_{index + 1}" if index < 100 else BUILTINS["int64_type"]]}
            for index in range(101)
        ]
        operations = [
            *types,
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"],
             "arguments": [{"as": "shorter", "type": "type_1"}, {"as": "longer", "type": "type_0"}]},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "zero", "block": "body", "position": 0},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "Aggregate type nesting exceeds"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)

    def test_nested_aggregate_expanded_field_limit(self):
        types = [{"op": "aggregate_type", "as": "type_0", "fields": [BUILTINS["int64_type"]]}]
        types.extend({"op": "aggregate_type", "as": f"type_{index}",
                      "fields": [f"type_{index - 1}", f"type_{index - 1}"]}
                     for index in range(1, 18))
        operations = [
            *types,
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"],
             "arguments": [{"as": "input", "type": "type_17"}]},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "zero", "block": "body", "position": 0},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "expanded field limit"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_checked_buffer_handles_reject_mixing_and_detect_freed_values(self):
        from gubid.compiler import compile_c, compile_library
        from gubid.library import bind_function, export_function, set_library_id
        ids = {}
        for index, (name, library, external) in enumerate((
                ("numeric_allocate", 5, 1), ("numeric_get", 5, 3), ("numeric_set", 5, 4),
                ("numeric_free", 5, 7), ("byte_allocate", 6, 10), ("byte_get", 6, 12),
                ("byte_free", 6, 17), ("numeric_copy", 5, 6), ("unrelated", 3, 3))):
            ids[name] = self.base + 10000 + index * 100
            bind_function(self.path, ids[name], library, external, standard=True)
        numeric, byte = BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [numeric, byte, BUILTINS["bounds_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "function", "as": "identity", "body_as": "identity_body", "return_as": "identity_ghost",
             "return_argument_as": "identity_result", "result_type": numeric,
             "arguments": [{"as": "input", "type": numeric}]},
            {"op": "argument_ref", "as": "input_value", "definition": "input"},
            {"op": "return", "as": "identity_done", "ghost": "identity_ghost", "definition": "identity_result",
             "value": "input_value", "block": "identity_body", "position": 0},
            {"op": "checked_call", "as": "allocated", "function": ids["numeric_allocate"],
             "arguments": [{"value": "two"}]},
            {"op": "call_inferred", "as": "forwarded", "function": "identity",
             "arguments": [{"value": "allocated"}]},
            {"op": "local", "as": "numeric", "value_as": "numeric_ref", "type": numeric,
             "initial": "forwarded", "block": "body", "position": 0},
            {"op": "checked_call", "as": "write", "function": ids["numeric_set"],
             "arguments": [{"value": "numeric_ref"}, {"value": "zero"}, {"value": "answer"}],
             "block": "body", "position": 1},
            {"op": "checked_call", "as": "bytes_allocated", "function": ids["byte_allocate"],
             "arguments": [{"value": "two"}]},
            {"op": "local", "as": "bytes", "value_as": "byte_ref", "type": byte,
             "initial": "bytes_allocated", "block": "body", "position": 2},
            {"op": "checked_call", "as": "free_bytes", "function": ids["byte_free"],
             "arguments": [{"value": "byte_ref"}], "block": "body", "position": 3},
            {"op": "checked_call", "as": "read", "function": ids["numeric_get"],
             "arguments": [{"value": "numeric_ref"}, {"value": "zero"}]},
            {"op": "local", "as": "saved", "value_as": "saved_ref", "type": BUILTINS["int64_type"],
             "initial": "read", "block": "body", "position": 4},
            {"op": "checked_call", "as": "free_numeric", "function": ids["numeric_free"],
             "arguments": [{"value": "numeric_ref"}], "block": "body", "position": 5},
            {"op": "checked_call", "as": "freed_read", "function": ids["numeric_get"],
             "arguments": [{"value": "numeric_ref"}, {"value": "zero"}]},
            {"op": "try", "as": "checked", "body": "freed_read",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "saved_ref"}], "finally": "zero"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": "checked",
             "block": "body", "position": 6},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("two", 2), ("answer", 42))),
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        for argument in ("byte_ref", "zero"):
            invalid = [dict(operation) for operation in operations]
            invalid[12] = {**invalid[12], "arguments": [{"value": argument}, {"value": "zero"}]}
            with self.assertRaisesRegex(ValueError, "incompatible type"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[12] = {**invalid[12], "function": ids["numeric_copy"],
                       "arguments": [{"value": value} for value in
                                     ("numeric_ref", "zero", "byte_ref", "zero", "two")]}
        with self.assertRaisesRegex(ValueError, "incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[12] = {**invalid[12], "op": "call_inferred"}
        with self.assertRaisesRegex(ValueError, "incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[12] = {**invalid[12], "function": ids["unrelated"], "arguments": [{"value": "zero"}]}
        with self.assertRaisesRegex(ValueError, "unsupported buffer function"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[12] = {**invalid[12], "function": ids["byte_get"]}
        with self.assertRaisesRegex(ValueError, "incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        inspection = inspect_function(self.path, result["aliases"]["main"])
        self.assertIn(result["aliases"]["free_numeric"],
                      [call["node_id"] for function in inspection["functions"] for call in function["calls"]])
        _, executable = build(self.path, "checked-handles", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 15")
        with self.assertRaisesRegex(ValueError, "registry version 16"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 16")
        for libraries in ([], [{"library_id": 5, "functions": []}]):
            with patch("gubid.stdlib.catalog", return_value={"libraries": libraries}):
                with self.assertRaisesRegex(ValueError, "incompatible standard signature"):
                    compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            prototype = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1",
                (ids["numeric_allocate"],)).fetchone()[0]
            return_list = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 0", (prototype,)).fetchone()[0]
            return_definition = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ?", (return_list,)).fetchone()[0]
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ?",
                               (numeric, return_definition))
        with self.assertRaisesRegex(ValueError, "incompatible prototype"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ?",
                               (BUILTINS["int64_type"], return_definition))
        set_library_id(self.path, 8888)
        export_function(self.path, result["aliases"]["identity"], 1)
        with self.assertRaisesRegex(ValueError, "Handle library signatures require language registry version 22"):
            compile_library(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_checked_buffer_operations_cover_both_families(self):
        from gubid.library import bind_function
        ids = {}
        specifications = (
            ("n_alloc", 5, 1), ("n_length", 5, 2), ("n_get", 5, 3), ("n_set", 5, 4),
            ("n_fill", 5, 5), ("n_copy", 5, 6), ("n_free", 5, 7), ("n_resize", 5, 8),
            ("b_alloc", 6, 10), ("b_length", 6, 11), ("b_get", 6, 12), ("b_set", 6, 13),
            ("b_fill", 6, 14), ("b_copy", 6, 15), ("b_resize", 6, 16), ("b_free", 6, 17),
            ("b_copy_bytes", 6, 20),
        )
        for index, (name, library, external) in enumerate(specifications):
            ids[name] = self.base + 10000 + index * 100
            bind_function(self.path, ids[name], library, external, standard=True)
        numeric, byte = BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [numeric, byte, BUILTINS["bounds_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2), ("three", 3),
                                  ("four", 4), ("five", 5), ("seven", 7), ("thirty_two", 32))),
            {"op": "node", "as": "data", "kind": int(K.BYTES_CONSTANT), "value": "0708"},
        ]
        position = 0

        def call(name, alias, arguments, statement=False):
            nonlocal position
            operation = {"op": "checked_call", "as": alias, "function": ids[name],
                         "arguments": [{"value": value} for value in arguments]}
            if statement:
                operation.update(block="body", position=position)
                position += 1
            operations.append(operation)

        def local(name, type_id, initial):
            nonlocal position
            operations.append({"op": "local", "as": name, "value_as": name + "_ref", "type": type_id,
                               "initial": initial, "block": "body", "position": position})
            position += 1

        for prefix, type_id, fill_value, final_value in (
                ("n", numeric, "seven", "thirty_two"), ("b", byte, "four", "five")):
            for suffix in ("source", "target"):
                call(prefix + "_alloc", prefix + "_" + suffix + "_allocated", ("two",))
                local(prefix + "_" + suffix, type_id, prefix + "_" + suffix + "_allocated")
            source, target = prefix + "_source_ref", prefix + "_target_ref"
            call(prefix + "_fill", prefix + "_filled", (source, "zero", "two", fill_value), True)
            call(prefix + "_copy", prefix + "_copied", (source, "zero", target, "zero", "two"), True)
            call(prefix + "_resize", prefix + "_resized", (target, "three"), True)
            call(prefix + "_set", prefix + "_set_value", (target, "two", final_value), True)
            if prefix == "b":
                call("b_copy_bytes", "b_copied_bytes", (target, "one", "data"), True)
                call("b_copy_bytes", "b_out_of_bounds_copy", (target, "two", "data"))
                operations.append({"op": "try", "as": "b_out_of_bounds",
                                   "body": "b_out_of_bounds_copy",
                                   "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}],
                                   "finally": "zero"})
                local("b_out_of_bounds_result", BUILTINS["int64_type"], "b_out_of_bounds")
            for suffix, function, args in (
                    ("length", "_length", (target,)),
                    ("middle", "_get", (target, "one")),
                    ("last", "_get", (target, "two"))):
                call(prefix + function, prefix + "_" + suffix + "_read", args)
                local(prefix + "_" + suffix, BUILTINS["int64_type"], prefix + "_" + suffix + "_read")
            call(prefix + "_free", prefix + "_source_freed", (source,), True)
            call(prefix + "_free", prefix + "_target_freed", (target,), True)
            if prefix == "b":
                call("b_free", "byte_double_free", (target,))
                operations.append({"op": "try", "as": "byte_caught", "body": "byte_double_free",
                                   "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}],
                                   "finally": "zero"})
                local("b_caught", BUILTINS["int64_type"], "byte_caught")

        terms = [prefix + "_" + suffix + "_ref" for prefix in ("n", "b")
                 for suffix in ("length", "middle", "last")]
        terms.extend(("b_caught_ref", "b_out_of_bounds_result_ref"))
        total = terms[0]
        for index, term in enumerate(terms[1:]):
            name = f"sum_{index}"
            operations.append({"op": "binary", "as": name, "operator": "add", "left": total, "right": term})
            total = name
        operations.extend([
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": total,
             "block": "body", "position": position},
            {"op": "entry", "node": "main"},
        ])
        invalid = [dict(operation) for operation in operations]
        copy_index = next(i for i, operation in enumerate(invalid) if operation.get("as") == "b_copied_bytes")
        invalid[copy_index] = {**invalid[copy_index],
                               "arguments": [{"value": "b_target_ref"}, {"value": "one"}, {"value": "two"}]}
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "incompatible type"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "checked-buffer-operations", cc=CC, ar=AR,
                              output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "62\n")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "checked-buffer-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        from gubid.compiler import compile_c
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 17")
        with self.assertRaisesRegex(ValueError, "registry version 18"):
            compile_c(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_checked_positioned_files_and_buffer_io(self):
        from gubid.compiler import compile_c, compile_library
        from gubid.library import bind_function, export_function, set_library_id
        specifications = (
            ("open", 6, 1), ("close", 6, 2), ("read", 6, 3), ("write", 6, 4),
            ("size", 6, 5), ("truncate", 6, 6), ("sync", 6, 7), ("lock", 6, 8),
            ("unlock", 6, 9), ("allocate", 6, 10), ("get", 6, 12), ("set", 6, 13),
            ("free", 6, 17), ("read_buffer", 6, 18), ("write_buffer", 6, 19),
            ("lock_mode", 6, 21), ("bytes_length", 3, 3),
        )
        ids = {}
        for index, (name, library, external) in enumerate(specifications):
            ids[name] = self.base + 10000 + index * 100
            bind_function(self.path, ids[name], library, external, standard=True)
        file_type = BUILTINS["positioned_file_handle_type"]
        buffer_type = BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [file_type, buffer_type, BUILTINS["text_type"],
                                               BUILTINS["bounds_exception"]]},
            {"op": "function", "as": "identity", "body_as": "identity_body", "return_as": "identity_ghost",
             "return_argument_as": "identity_result", "result_type": file_type,
             "arguments": [{"as": "input", "type": file_type}]},
            {"op": "argument_ref", "as": "input_value", "definition": "input"},
            {"op": "return", "as": "identity_done", "ghost": "identity_ghost", "definition": "identity_result",
             "value": "input_value", "block": "identity_body", "position": 0},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "node", "as": "path", "kind": int(K.TEXT_CONSTANT), "value": str(self.root / "page.bin")},
            {"op": "aggregate_type", "as": "inner_file", "fields": [file_type]},
            {"op": "aggregate_type", "as": "outer_file", "fields": ["inner_file"]},
            {"op": "function", "as": "record_identity", "body_as": "record_body",
             "return_as": "record_ghost", "return_argument_as": "record_result", "result_type": "outer_file",
             "arguments": [{"as": "record_input", "type": "outer_file"}]},
            {"op": "argument_ref", "as": "record_value", "definition": "record_input"},
            {"op": "return", "as": "record_done", "ghost": "record_ghost", "definition": "record_result",
             "value": "record_value", "block": "record_body", "position": 0},
            {"op": "node", "as": "data", "kind": int(K.BYTES_CONSTANT), "value": "0708"},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2), ("answer", 42))),
        ]
        position = 0

        def call(name, alias, arguments, statement=False):
            nonlocal position
            operation = {"op": "checked_call", "as": alias, "function": ids[name],
                         "arguments": [{"value": value} for value in arguments]}
            if statement:
                operation.update(block="body", position=position)
                position += 1
            operations.append(operation)

        def local(name, type_id, initial):
            nonlocal position
            operations.append({"op": "local", "as": name, "value_as": name + "_ref", "type": type_id,
                               "initial": initial, "block": "body", "position": position})
            position += 1

        call("open", "opened", ("path", "two"))
        local("file", file_type, "opened")
        for name in ("source", "target"):
            call("allocate", name + "_allocated", ("two",))
            local(name, buffer_type, name + "_allocated")
        call("set", "set_byte", ("source_ref", "zero", "answer"), True)
        call("write_buffer", "written_buffer", ("file_ref", "zero", "source_ref", "zero", "one"), True)
        call("write", "written_bytes", ("file_ref", "one", "data"), True)
        call("read", "read_bytes", ("file_ref", "one", "two"))
        operations.append({"op": "call_inferred", "as": "bytes_read", "function": ids["bytes_length"],
                           "arguments": [{"value": "read_bytes"}]})
        local("bytes_count", BUILTINS["int64_type"], "bytes_read")
        call("size", "size_before", ("file_ref",))
        local("initial_size", BUILTINS["int64_type"], "size_before")
        call("read_buffer", "read_into", ("file_ref", "zero", "target_ref", "zero", "one"), True)
        call("get", "get_read", ("target_ref", "zero"))
        local("read_value", BUILTINS["int64_type"], "get_read")
        call("lock", "locked", ("file_ref", "two"), True)
        call("lock_mode", "get_lock", ("file_ref",))
        local("mode", BUILTINS["int64_type"], "get_lock")
        call("unlock", "unlocked", ("file_ref",), True)
        call("truncate", "truncated", ("file_ref", "one"), True)
        call("sync", "synced", ("file_ref",), True)
        call("size", "size_after", ("file_ref",))
        local("final_size", BUILTINS["int64_type"], "size_after")
        call("close", "closed", ("file_ref",), True)
        call("size", "closed_size", ("file_ref",))
        operations.append({"op": "try", "as": "caught", "body": "closed_size",
                           "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"})
        local("closed_result", BUILTINS["int64_type"], "caught")
        call("free", "source_free", ("source_ref",), True)
        call("free", "target_free", ("target_ref",), True)
        terms = [name + "_ref" for name in
                 ("bytes_count", "initial_size", "read_value", "mode", "final_size", "closed_result")]
        total = terms[0]
        for index, term in enumerate(terms[1:]):
            name = f"sum_{index}"
            operations.append({"op": "binary", "as": name, "operator": "add", "left": total, "right": term})
            total = name
        operations.extend([
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": total, "block": "body", "position": position},
            {"op": "entry", "node": "main"},
        ])
        before = export_json(self.path)
        for alias, arguments in (
                ("size_before", ("source_ref",)),
                ("read_into", ("file_ref", "zero", "file_ref", "zero", "one")),
                ("written_buffer", ("target_ref", "zero", "source_ref", "zero", "one")),
                ("opened", ("zero", "two"))):
            invalid = [dict(operation) for operation in operations]
            index = next(i for i, operation in enumerate(invalid) if operation.get("as") == alias)
            invalid[index] = {**invalid[index], "arguments": [{"value": value} for value in arguments]}
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "incompatible type"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "checked-file-io", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "51\n")
        self.assertEqual((self.root / "page.bin").read_bytes(), b"*")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "checked-file-io-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 18")
        with self.assertRaisesRegex(ValueError, "registry version 19"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 19")
        set_library_id(self.path, 8888)
        for alias in ("identity", "record_identity"):
            export_function(self.path, result["aliases"][alias], 1)
            with self.assertRaisesRegex(ValueError, "Handle library signatures require language registry version 22"):
                compile_library(self.path)
            apply_batch(self.path, self.batch([{"op": "remove_export", "node": result["aliases"][alias]}]))

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_optional_file_discovery_handles_absence_and_stale_copies(self):
        from gubid.compiler import compile_c
        from gubid.library import bind_function
        ids = {}
        for index, (name, external) in enumerate((
                ("open", 1), ("close", 2), ("size", 5), ("lock", 8), ("lock_mode", 21), ("discover", 25))):
            ids[name] = self.base + 10000 + index * 100
            bind_function(self.path, ids[name], 6, external, standard=True)
        (self.root / "journal").write_bytes(b"")
        file_type = BUILTINS["positioned_file_handle_type"]
        optional_type = BUILTINS["optional_positioned_file_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [file_type, optional_type, BUILTINS["optional_file_present"],
                                               BUILTINS["optional_file_get"], BUILTINS["try_statement"],
                                               BUILTINS["bounds_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            *({"op": "node", "as": name, "kind": int(K.TEXT_CONSTANT), "value": value}
              for name, value in (("directory", str(self.root)), ("path", str(self.root / "database")),
                                  ("database_name", "database"), ("missing_name", "missing"),
                                  ("journal_name", "journal"))),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2))),
        ]
        position = 0

        def call(name, alias, args, statement=False):
            nonlocal position
            operation = {"op": "checked_call", "as": alias, "function": ids[name],
                         "arguments": [{"value": value} for value in args]}
            if statement:
                operation.update(block="body", position=position)
                position += 1
            operations.append(operation)

        def local(name, type_id, initial):
            nonlocal position
            operations.append({"op": "local", "as": name, "value_as": name + "_ref", "type": type_id,
                               "initial": initial, "block": "body", "position": position})
            position += 1

        call("open", "opened", ("path", "two"))
        local("database", file_type, "opened")
        call("lock", "locked", ("database_ref", "two"), True)
        call("discover", "empty_discovery", ("database_ref", "directory", "database_name", "missing_name"))
        local("empty", optional_type, "empty_discovery")
        operations.append({"op": "optional_file_present", "as": "empty_present", "value": "empty_ref"})
        local("empty_count", BUILTINS["int64_type"], "empty_present")
        local("caught", BUILTINS["int64_type"], "zero")
        operations.extend([
            {"op": "try_statement", "as": "empty_guard", "body": "empty_body",
             "catches": [{"type": BUILTINS["bounds_exception"], "block": "empty_handler"}],
             "finally": "empty_final", "block": "body", "position": position},
            {"op": "optional_file_get", "as": "empty_unwrap", "value": "empty_ref"},
            {"op": "local", "as": "unreachable", "value_as": "unreachable_ref",
             "type": file_type, "initial": "empty_unwrap",
             "block": "empty_body", "position": 0},
            {"op": "assign", "as": "empty_caught", "variable": "caught", "value": "one",
             "block": "empty_handler", "position": 0},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)}
              for name in ("empty_body", "empty_handler", "empty_final")),
        ])
        position += 1
        terms = ["empty_count_ref", "caught_ref"]
        call("discover", "found_discovery", ("database_ref", "directory", "database_name", "journal_name"))
        local("found", optional_type, "found_discovery")
        operations.append({"op": "optional_file_present", "as": "found_present", "value": "found_ref"})
        local("present_count", BUILTINS["int64_type"], "found_present")
        operations.append({"op": "optional_file_get", "as": "found_unwrap", "value": "found_ref"})
        local("journal", file_type, "found_unwrap")
        call("lock_mode", "journal_mode", ("journal_ref",))
        local("lock_value", BUILTINS["int64_type"], "journal_mode")
        call("close", "journal_closed", ("journal_ref",), True)
        operations.append({"op": "optional_file_present", "as": "still_present", "value": "found_ref"})
        local("still_count", BUILTINS["int64_type"], "still_present")
        operations.append({"op": "optional_file_get", "as": "stale_unwrap", "value": "found_ref"})
        call("size", "stale_size", ("stale_unwrap",))
        operations.append({"op": "try", "as": "stale_checked", "body": "stale_size",
                           "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}],
                           "finally": "zero"})
        local("stale_count", BUILTINS["int64_type"], "stale_checked")
        terms.extend(("present_count_ref", "lock_value_ref", "still_count_ref", "stale_count_ref"))
        call("close", "database_closed", ("database_ref",), True)
        total = terms[0]
        for index, term in enumerate(terms[1:]):
            name = f"sum_{index}"
            operations.append({"op": "binary", "as": name, "operator": "add", "left": total, "right": term})
            total = name
        operations.extend([
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": total,
             "block": "body", "position": position},
            {"op": "entry", "node": "main"},
        ])
        before = export_json(self.path)
        for alias, field, value in (("empty_present", "value", "database_ref"),
                                    ("database_closed", "arguments", [{"value": "empty_ref"}])):
            invalid = [dict(operation) for operation in operations]
            index = next(i for i, operation in enumerate(invalid) if operation.get("as") == alias)
            invalid[index] = {**invalid[index], field: value}
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "incompatible"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "optional-file-discovery", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "6\n")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "optional-file-discovery-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 20")
        with self.assertRaisesRegex(ValueError, "registry version 21"):
            compile_c(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_checked_journal_calls_keep_typed_handles_and_platform_behavior(self):
        from gubid.compiler import compile_c
        from gubid.library import bind_function
        specifications = (
            ("open", 1), ("close", 2), ("lock", 8), ("allocate", 10), ("free", 17),
            ("publish", 22), ("check", 23), ("remove", 24),
        )
        ids = {}
        for index, (name, external) in enumerate(specifications):
            ids[name] = self.base + 10000 + index * 100
            bind_function(self.path, ids[name], 6, external, standard=True)
        file_type, buffer_type = BUILTINS["positioned_file_handle_type"], BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [file_type, buffer_type, BUILTINS["other_io_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            *({"op": "node", "as": name, "kind": int(K.TEXT_CONSTANT), "value": value}
              for name, value in (("directory", str(self.root)), ("database_path", str(self.root / "database")),
                                  ("journal_path", str(self.root / "temporary")), ("database_name", "database"),
                                  ("temporary", "temporary"), ("published", "journal"))),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2))),
        ]
        position = 0

        def call(name, alias, args, statement=False):
            nonlocal position
            operation = {"op": "checked_call", "as": alias, "function": ids[name],
                         "arguments": [{"value": value} for value in args]}
            if statement:
                operation.update(block="body", position=position)
                position += 1
            operations.append(operation)

        def local(name, type_id, initial):
            nonlocal position
            operations.append({"op": "local", "as": name, "value_as": name + "_ref", "type": type_id,
                               "initial": initial, "block": "body", "position": position})
            position += 1

        for name in ("database", "journal"):
            call("open", name + "_open", (name + "_path", "two"))
            local(name, file_type, name + "_open")
            call("lock", name + "_locked", (name + "_ref", "two"), True)
        call("allocate", "buffer_alloc", ("one",))
        local("buffer", buffer_type, "buffer_alloc")
        for name, args in (
                ("publish", ("database_ref", "journal_ref", "directory", "database_name", "temporary", "published")),
                ("check", ("database_ref", "journal_ref", "directory", "database_name", "published")),
                ("remove", ("database_ref", "journal_ref", "directory", "database_name", "published"))):
            call(name, name + "_call", args)
            operations.append({"op": "try", "as": name + "_checked", "body": name + "_call",
                               "catches": [{"type": BUILTINS["other_io_exception"], "value": "one"}],
                               "finally": "zero"})
            local(name + "_result", BUILTINS["int64_type"], name + "_checked")
        call("free", "freed", ("buffer_ref",), True)
        for name in ("journal", "database"):
            call("close", name + "_closed", (name + "_ref",), True)
        operations.extend([
            {"op": "binary", "as": "sum_first", "operator": "add",
             "left": "publish_result_ref", "right": "check_result_ref"},
            {"op": "binary", "as": "sum", "operator": "add",
             "left": "sum_first", "right": "remove_result_ref"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": "sum",
             "block": "body", "position": position},
            {"op": "entry", "node": "main"},
        ])
        before = export_json(self.path)
        index = next(i for i, operation in enumerate(operations) if operation.get("as") == "publish_call")
        for first, second in (("zero", "journal_ref"), ("database_ref", "buffer_ref")):
            invalid = [dict(operation) for operation in operations]
            invalid[index] = {**invalid[index], "arguments": [{"value": value} for value in (
                first, second, "directory", "database_name", "temporary", "published")]}
            with self.assertRaisesRegex(ValueError, "incompatible type"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "checked-journal", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "0\n")
        self.assertFalse((self.root / "journal").exists())
        self.assertFalse((self.root / "temporary").exists())
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "checked-journal-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 19")
        with self.assertRaisesRegex(ValueError, "registry version 20"):
            compile_c(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_file_scope_closes_on_exits_and_skips_failed_open(self):
        from gubid.library import bind_function
        open_file, close_file, read_file, size_file = (
            self.base + 10000 + index * 100 for index in range(4))
        for node, external in zip((open_file, close_file, read_file, size_file), (1, 2, 3, 5)):
            bind_function(self.path, node, 6, external, standard=True)
        file_type = BUILTINS["positioned_file_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [file_type, BUILTINS["bounds_exception"],
                                               BUILTINS["not_found_exception"], BUILTINS["try_statement"]]},
            {"op": "function", "as": "returning", "body_as": "return_body", "return_as": "return_ghost",
             "return_argument_as": "return_result", "result_type": file_type,
             "arguments": [{"as": "fallback", "type": file_type}]},
            {"op": "argument_ref", "as": "fallback_ref", "definition": "fallback"},
            {"op": "file_scope", "as": "return_scope", "resource_as": "returned_resource",
             "value_as": "returned_ref", "open": open_file, "close": close_file,
             "path": "return_path", "mode": "two", "body": "return_scoped_body",
             "block": "return_body", "position": 0},
            {"op": "return", "as": "return_inside", "ghost": "return_ghost", "definition": "return_result",
             "value": "returned_ref", "block": "return_scoped_body", "position": 0},
            {"op": "return", "as": "return_fallback", "ghost": "return_ghost", "definition": "return_result",
             "value": "fallback_ref", "block": "return_body", "position": 1},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "checked_call", "as": "initial_file", "function": open_file,
             "arguments": [{"value": "initial_path"}, {"value": "two"}]},
            {"op": "local", "as": "file", "value_as": "file_ref", "type": file_type,
             "initial": "initial_file", "block": "body", "position": 0},
            {"op": "local", "as": "saved", "value_as": "saved_ref", "type": file_type,
             "initial": "file_ref", "block": "body", "position": 1},
            {"op": "checked_call", "as": "close_initial", "function": close_file,
             "arguments": [{"value": "file_ref"}], "block": "body", "position": 2},
            {"op": "file_scope", "as": "normal_scope", "resource_as": "normal_resource", "value_as": "normal_ref",
             "open": open_file, "close": close_file, "path": "normal_path", "mode": "two",
             "body": "normal_body", "block": "body", "position": 3},
            {"op": "assign", "as": "save_normal", "variable": "saved", "value": "normal_ref",
             "block": "normal_body", "position": 0},
            {"op": "assign", "as": "rebind_normal", "variable": "normal_resource", "value": "file_ref",
             "block": "normal_body", "position": 1},
            {"op": "checked_call", "as": "normal_size", "function": size_file,
             "arguments": [{"value": "saved_ref"}]},
            {"op": "try", "as": "normal_checked", "body": "normal_size",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "local", "as": "normal_result", "value_as": "normal_result_ref",
             "type": BUILTINS["int64_type"], "initial": "normal_checked", "block": "body", "position": 4},
            {"op": "call_inferred", "as": "returned", "function": "returning",
             "arguments": [{"value": "file_ref"}]},
            {"op": "checked_call", "as": "return_size", "function": size_file, "arguments": [{"value": "returned"}]},
            {"op": "try", "as": "return_checked", "body": "return_size",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "local", "as": "return_value", "value_as": "return_value_ref",
             "type": BUILTINS["int64_type"], "initial": "return_checked", "block": "body", "position": 5},
            {"op": "local", "as": "caught", "value_as": "caught_ref", "type": BUILTINS["int64_type"],
             "initial": "zero", "block": "body", "position": 6},
            {"op": "try_statement", "as": "guard", "body": "protected",
             "catches": [{"type": BUILTINS["bounds_exception"], "block": "handler"}],
             "finally": "final", "block": "body", "position": 7},
            {"op": "file_scope", "as": "error_scope", "resource_as": "error_resource", "value_as": "error_ref",
             "open": open_file, "close": close_file, "path": "error_path", "mode": "two", "body": "error_body",
             "block": "protected", "position": 0},
            {"op": "assign", "as": "save_error", "variable": "saved", "value": "error_ref",
             "block": "error_body", "position": 0},
            {"op": "checked_call", "as": "trigger", "function": read_file,
             "arguments": [{"value": "error_ref"}, {"value": "zero"}, {"value": "one"}],
             "block": "error_body", "position": 1},
            {"op": "assign", "as": "mark_caught", "variable": "caught", "value": "one",
             "block": "handler", "position": 0},
            {"op": "checked_call", "as": "error_size", "function": size_file, "arguments": [{"value": "saved_ref"}]},
            {"op": "try", "as": "error_checked", "body": "error_size",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "local", "as": "error_value", "value_as": "error_value_ref",
             "type": BUILTINS["int64_type"], "initial": "error_checked", "block": "body", "position": 8},
            {"op": "local", "as": "failed", "value_as": "failed_ref", "type": BUILTINS["int64_type"],
             "initial": "zero", "block": "body", "position": 9},
            {"op": "try_statement", "as": "open_guard", "body": "open_protected",
             "catches": [{"type": BUILTINS["not_found_exception"], "block": "open_handler"}],
             "finally": "open_final", "block": "body", "position": 10},
            {"op": "file_scope", "as": "missing_scope", "resource_as": "missing_resource",
             "value_as": "missing_ref", "open": open_file, "close": close_file,
             "path": "missing_path", "mode": "zero", "body": "missing_body",
             "block": "open_protected", "position": 0},
            {"op": "assign", "as": "mark_wrong", "variable": "failed", "value": "wrong",
             "block": "missing_body", "position": 0},
            {"op": "assign", "as": "mark_failed", "variable": "failed", "value": "one",
             "block": "open_handler", "position": 0},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)}
              for name in ("return_scoped_body", "normal_body", "protected", "handler", "final", "error_body",
                           "open_protected", "open_handler", "open_final", "missing_body")),
            *({"op": "node", "as": name + "_path", "kind": int(K.TEXT_CONSTANT),
               "value": str(self.root / (name + ".bin"))}
              for name in ("initial", "normal", "return", "error", "missing")),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2), ("wrong", 9))),
        ]
        terms = ("normal_result_ref", "return_value_ref", "caught_ref", "error_value_ref", "failed_ref")
        total = terms[0]
        for index, term in enumerate(terms[1:]):
            name = f"sum_{index}"
            operations.append({"op": "binary", "as": name, "operator": "add", "left": total, "right": term})
            total = name
        operations.extend([
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": total,
             "block": "body", "position": 11},
            {"op": "entry", "node": "main"},
        ])
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[11] = {**invalid[11], "close": size_file}
        with self.assertRaisesRegex(ValueError, "requires standard function 6:2"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        preview = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True), preview=True)
        self.assertTrue(preview.pop("preview"))
        self.assertEqual(export_json(self.path), before)
        self.assertEqual(apply_batch(self.path, self.batch(operations, profile="executable", semantic=True)), preview)
        _, executable = build(self.path, "file-scopes", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "5\n")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "file-scopes-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_buffer_scope_releases_on_normal_error_and_return(self):
        from gubid.library import bind_function
        numeric_allocate, numeric_length, numeric_free, byte_allocate, byte_get, byte_length, byte_free = (
            self.base + 10000 + index * 100 for index in range(7))
        for node, library, external in (
                (numeric_allocate, 5, 1), (numeric_length, 5, 2), (numeric_free, 5, 7),
                (byte_allocate, 6, 10), (byte_get, 6, 12), (byte_length, 6, 11), (byte_free, 6, 17)):
            bind_function(self.path, node, library, external, standard=True)
        numeric, byte = BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [numeric, byte, BUILTINS["bounds_exception"],
                                               BUILTINS["try_statement"]]},
            {"op": "function", "as": "returning", "body_as": "return_body", "return_as": "return_ghost",
             "return_argument_as": "return_result", "result_type": numeric,
             "arguments": [{"as": "fallback", "type": numeric}]},
            {"op": "argument_ref", "as": "fallback_ref", "definition": "fallback"},
            {"op": "buffer_scope", "as": "return_scope", "resource_as": "returned_resource",
             "value_as": "returned_ref", "family": "numeric", "allocate": numeric_allocate,
             "free": numeric_free, "length": "zero", "body": "return_scoped_body",
             "block": "return_body", "position": 0},
            {"op": "return", "as": "return_inside", "ghost": "return_ghost", "definition": "return_result",
             "value": "returned_ref", "block": "return_scoped_body", "position": 0},
            {"op": "return", "as": "return_fallback", "ghost": "return_ghost", "definition": "return_result",
             "value": "fallback_ref", "block": "return_body", "position": 1},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "checked_call", "as": "initial_numeric", "function": numeric_allocate,
             "arguments": [{"value": "zero"}]},
            {"op": "local", "as": "numeric", "value_as": "numeric_ref", "type": numeric,
             "initial": "initial_numeric", "block": "body", "position": 0},
            {"op": "checked_call", "as": "free_initial_numeric", "function": numeric_free,
             "arguments": [{"value": "numeric_ref"}], "block": "body", "position": 1},
            {"op": "buffer_scope", "as": "normal_scope", "resource_as": "normal_resource",
             "value_as": "normal_ref", "family": "numeric", "allocate": numeric_allocate,
             "free": numeric_free, "length": "zero", "body": "normal_body", "block": "body", "position": 2},
            {"op": "assign", "as": "save_normal", "variable": "numeric", "value": "normal_ref",
             "block": "normal_body", "position": 0},
            {"op": "call_inferred", "as": "replacement", "function": "returning",
             "arguments": [{"value": "numeric_ref"}]},
            {"op": "assign", "as": "rebind_normal", "variable": "normal_resource", "value": "replacement",
             "block": "normal_body", "position": 1},
            {"op": "checked_call", "as": "normal_read", "function": numeric_length,
             "arguments": [{"value": "numeric_ref"}]},
            {"op": "try", "as": "normal_checked", "body": "normal_read",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "local", "as": "normal_result", "value_as": "normal_result_ref",
             "type": BUILTINS["int64_type"], "initial": "normal_checked", "block": "body", "position": 3},
            {"op": "call_inferred", "as": "returned", "function": "returning",
             "arguments": [{"value": "numeric_ref"}]},
            {"op": "checked_call", "as": "return_read", "function": numeric_length,
             "arguments": [{"value": "returned"}]},
            {"op": "try", "as": "return_checked", "body": "return_read",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "local", "as": "return_value", "value_as": "return_value_ref",
             "type": BUILTINS["int64_type"], "initial": "return_checked", "block": "body", "position": 4},
            {"op": "checked_call", "as": "initial_byte", "function": byte_allocate,
             "arguments": [{"value": "zero"}]},
            {"op": "local", "as": "bytes", "value_as": "byte_ref", "type": byte,
             "initial": "initial_byte", "block": "body", "position": 5},
            {"op": "checked_call", "as": "free_initial_byte", "function": byte_free,
             "arguments": [{"value": "byte_ref"}], "block": "body", "position": 6},
            {"op": "local", "as": "caught", "value_as": "caught_ref", "type": BUILTINS["int64_type"],
             "initial": "zero", "block": "body", "position": 7},
            {"op": "try_statement", "as": "guard", "body": "protected",
             "catches": [{"type": BUILTINS["bounds_exception"], "block": "handler"}],
             "finally": "final", "block": "body", "position": 8},
            {"op": "buffer_scope", "as": "error_scope", "resource_as": "error_resource",
             "value_as": "error_ref", "family": "bytes", "allocate": byte_allocate,
             "free": byte_free, "length": "zero", "body": "error_body", "block": "protected", "position": 0},
            {"op": "assign", "as": "save_byte", "variable": "bytes", "value": "error_ref",
             "block": "error_body", "position": 0},
            {"op": "checked_call", "as": "trigger", "function": byte_get,
             "arguments": [{"value": "error_ref"}, {"value": "zero"}], "block": "error_body", "position": 1},
            {"op": "assign", "as": "mark_caught", "variable": "caught", "value": "one",
             "block": "handler", "position": 0},
            {"op": "checked_call", "as": "error_read", "function": byte_length,
             "arguments": [{"value": "byte_ref"}]},
            {"op": "try", "as": "error_checked", "body": "error_read",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "binary", "as": "sum_a", "operator": "add", "left": "normal_result_ref",
             "right": "return_value_ref"},
            {"op": "binary", "as": "sum_b", "operator": "add", "left": "sum_a", "right": "caught_ref"},
            {"op": "binary", "as": "sum", "operator": "add", "left": "sum_b", "right": "error_checked"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "sum", "block": "body", "position": 9},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)}
              for name in ("return_scoped_body", "normal_body", "protected", "handler", "final", "error_body")),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1))),
            {"op": "node", "as": "__gubid_buffer_scope_body", "kind": int(K.BLOCK)},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[10] = {**invalid[10], "free": numeric_length}
        with self.assertRaisesRegex(ValueError, "requires standard function 5:7"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        read_index = next(i for i, operation in enumerate(invalid) if operation.get("as") == "normal_read")
        invalid[read_index] = {**invalid[read_index], "arguments": [{"value": "normal_ref"}]}
        with self.assertRaisesRegex(ValueError, "out-of-scope"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True), preview=True)
        self.assertTrue(result.pop("preview"))
        self.assertEqual(export_json(self.path), before)
        applied = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(applied, result)
        _, executable = build(self.path, "buffer-scopes", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "4\n")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "buffer-scopes-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_buffer_scope_acquisition_failure_does_not_run_body_or_free(self):
        from gubid.library import bind_function
        bindings = ((5, 1, 7), (6, 10, 17))
        ids = {}
        for index, (library, allocate, free) in enumerate(bindings):
            ids[library] = (self.base + 10000 + index * 200, self.base + 10100 + index * 200)
            for node, external in zip(ids[library], (allocate, free)):
                bind_function(self.path, node, library, external, standard=True)
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["try_statement"], BUILTINS["numeric_range_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("bad_length", -1), ("wrong", 9))),
        ]
        for index, family in enumerate(("numeric", "bytes")):
            name, library = f"case_{index}", (5, 6)[index]
            allocate, free = ids[library]
            operations.extend([
                {"op": "local", "as": name, "value_as": name + "_ref", "type": BUILTINS["int64_type"],
                 "initial": "zero", "block": "body", "position": 2 * index},
                {"op": "try_statement", "as": name + "_try", "body": name + "_protected",
                 "catches": [{"type": BUILTINS["numeric_range_exception"], "block": name + "_handler"}],
                 "finally": name + "_final", "block": "body", "position": 2 * index + 1},
                {"op": "buffer_scope", "as": name + "_scope", "resource_as": name + "_resource",
                 "value_as": name + "_resource_ref", "family": family, "allocate": allocate, "free": free,
                 "length": "bad_length", "body": name + "_inner", "block": name + "_protected", "position": 0},
                {"op": "assign", "as": name + "_body", "variable": name, "value": "wrong",
                 "block": name + "_inner", "position": 0},
                {"op": "assign", "as": name + "_catch", "variable": name, "value": "one",
                 "block": name + "_handler", "position": 0},
                *({"op": "node", "as": name + suffix, "kind": int(K.BLOCK)}
                  for suffix in ("_protected", "_handler", "_final", "_inner")),
            ])
        operations.extend([
            {"op": "binary", "as": "sum", "operator": "add", "left": "case_0_ref", "right": "case_1_ref"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "sum", "block": "body", "position": 4},
            {"op": "entry", "node": "main"},
        ])
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "buffer-scope-failed-acquisition", cc=CC, ar=AR,
                              output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "2\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_nested_handle_aggregates_copy_and_reject_library_boundaries(self):
        from gubid.compiler import compile_library
        from gubid.library import bind_function, export_function, set_library_id
        from gubid.spec import REGISTRY
        allocate, get, set_value, free, byte_allocate, byte_free = (
            self.base + 10000 + index * 100 for index in range(6))
        for node, library, external in (
                (allocate, 5, 1), (get, 5, 3), (set_value, 5, 4), (free, 5, 7),
                (byte_allocate, 6, 10), (byte_free, 6, 17)):
            bind_function(self.path, node, library, external, standard=True)
        numeric, byte = BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"]
        operations = [
            {"op": "ensure_builtins", "ids": [numeric, byte, BUILTINS["aggregate_get"],
                                               BUILTINS["aggregate_set"], BUILTINS["bounds_exception"]]},
            {"op": "aggregate_type", "as": "inner", "fields": [numeric, byte]},
            {"op": "aggregate_type", "as": "outer", "fields": ["inner", BUILTINS["int64_type"]]},
            {"op": "function", "as": "identity", "prototype_as": "prototype", "body_as": "identity_body",
             "return_as": "identity_ghost", "return_argument_as": "identity_result", "result_type": "outer",
             "arguments": [{"as": "input", "type": "outer"}]},
            {"op": "argument_ref", "as": "input_value", "definition": "input"},
            {"op": "return", "as": "identity_done", "ghost": "identity_ghost", "definition": "identity_result",
             "value": "input_value", "block": "identity_body", "position": 0},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "checked_call", "as": "old_alloc", "function": allocate, "arguments": [{"value": "one"}]},
            {"op": "local", "as": "old", "value_as": "old_ref", "type": numeric,
             "initial": "old_alloc", "block": "body", "position": 0},
            {"op": "checked_call", "as": "new_alloc", "function": allocate, "arguments": [{"value": "one"}]},
            {"op": "local", "as": "new", "value_as": "new_ref", "type": numeric,
             "initial": "new_alloc", "block": "body", "position": 1},
            {"op": "checked_call", "as": "bytes_alloc", "function": byte_allocate, "arguments": [{"value": "one"}]},
            {"op": "local", "as": "bytes", "value_as": "bytes_ref", "type": byte,
             "initial": "bytes_alloc", "block": "body", "position": 2},
            {"op": "aggregate_value", "as": "inner_value", "type": "inner", "values": ["old_ref", "bytes_ref"]},
            {"op": "aggregate_value", "as": "outer_value", "type": "outer", "values": ["inner_value", "answer"]},
            {"op": "call_inferred", "as": "copied", "function": "identity", "arguments": [{"value": "outer_value"}]},
            {"op": "local", "as": "record", "value_as": "record_ref", "type": "outer",
             "initial": "copied", "block": "body", "position": 3},
            {"op": "aggregate_get", "as": "inner_read", "value": "record_ref", "index": "zero"},
            {"op": "aggregate_set", "as": "inner_changed", "value": "inner_read", "index": "zero",
             "field": "new_ref"},
            {"op": "aggregate_set", "as": "outer_changed", "value": "record_ref", "index": "zero",
             "field": "inner_changed"},
            {"op": "local", "as": "changed", "value_as": "changed_ref", "type": "outer",
             "initial": "outer_changed", "block": "body", "position": 4},
            {"op": "aggregate_get", "as": "original_inner", "value": "record_ref", "index": "zero"},
            {"op": "aggregate_get", "as": "original_handle", "value": "original_inner", "index": "zero"},
            {"op": "aggregate_get", "as": "changed_inner", "value": "changed_ref", "index": "zero"},
            {"op": "aggregate_get", "as": "changed_handle", "value": "changed_inner", "index": "zero"},
            {"op": "aggregate_get", "as": "byte_handle", "value": "changed_inner", "index": "one"},
            {"op": "checked_call", "as": "set", "function": set_value,
             "arguments": [{"value": "changed_handle"}, {"value": "zero"}, {"value": "answer"}],
             "block": "body", "position": 5},
            {"op": "checked_call", "as": "free_original", "function": free,
             "arguments": [{"value": "old_ref"}], "block": "body", "position": 6},
            {"op": "checked_call", "as": "stale_read", "function": get,
             "arguments": [{"value": "original_handle"}, {"value": "zero"}]},
            {"op": "checked_call", "as": "new_read", "function": get,
             "arguments": [{"value": "changed_handle"}, {"value": "zero"}]},
            {"op": "try", "as": "checked", "body": "stale_read",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "new_read"}], "finally": "zero"},
            {"op": "local", "as": "saved", "value_as": "saved_ref", "type": BUILTINS["int64_type"],
             "initial": "checked", "block": "body", "position": 7},
            {"op": "checked_call", "as": "free_new", "function": free,
             "arguments": [{"value": "changed_handle"}], "block": "body", "position": 8},
            {"op": "checked_call", "as": "free_bytes", "function": byte_free,
             "arguments": [{"value": "byte_handle"}], "block": "body", "position": 9},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "saved_ref", "block": "body", "position": 10},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("answer", 42))),
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 16")
        before_old = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "Aggregate handle fields require language registry version 17"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before_old)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 21")
        invalid = [dict(operation) for operation in operations]
        invalid[15] = {**invalid[15], "function": "external"}
        invalid.extend([
            {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)},
            {"op": "edge", "source": "external", "target": "prototype", "kind": 1, "position": 0},
            {"op": "import", "node": "external", "library_id": 8888, "external_id": 1},
        ])
        before_21 = export_json(self.path)
        with patch.dict(REGISTRY, {"language_version": 21}):
            with self.assertRaisesRegex(ValueError, "Handle library signatures require language registry version 22"):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before_21)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = ?", (REGISTRY["language_version"],))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "handle-aggregates", cc=CC, ar=AR, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, windows = build(self.path, "handle-aggregates-windows", cc=mingw, ar=mingw_ar,
                               windows=True, output_root=self.root / "build")
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        set_library_id(self.path, 8888)
        export_function(self.path, result["aliases"]["identity"], 1)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 21")
        with self.assertRaisesRegex(ValueError, "Handle library signatures require language registry version 22"):
            compile_library(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_checked_handle_library_abi_static_shared_and_transitive(self):
        from gubid.library import bind_function
        numeric, byte = BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"]
        file_type = BUILTINS["positioned_file_handle_type"]
        optional = BUILTINS["optional_positioned_file_handle_type"]
        standard = {}
        for index, (name, library, external) in enumerate((
                ("n_alloc", 5, 1), ("n_get", 5, 3), ("n_free", 5, 7),
                ("b_alloc", 6, 10), ("b_get", 6, 12), ("b_free", 6, 17))):
            standard[name] = self.base + 10000 + index * 100
            bind_function(self.path, standard[name], library, external, standard=True)
        producer = [
            {"op": "ensure_builtins", "ids": [numeric, byte, file_type, optional]},
            {"op": "aggregate_type", "as": "inner", "fields": [numeric, byte]},
            {"op": "aggregate_type", "as": "record", "fields": ["inner", BUILTINS["int64_type"]]},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "library_id", "value": 8888},
        ]
        for external, (name, result_type, parameter_type, target, args) in enumerate((
                ("new_numeric", numeric, BUILTINS["int64_type"], "n_alloc", ("parameter_ref",)),
                ("read_numeric", BUILTINS["int64_type"], numeric, "n_get", ("parameter_ref", "zero")),
                ("free_numeric", BUILTINS["int64_type"], numeric, "n_free", ("parameter_ref",)),
                ("new_byte", byte, BUILTINS["int64_type"], "b_alloc", ("parameter_ref",)),
                ("read_byte", BUILTINS["int64_type"], byte, "b_get", ("parameter_ref", "zero")),
                ("free_byte", BUILTINS["int64_type"], byte, "b_free", ("parameter_ref",)),
        ), 1):
            names = {label: name + "_" + label for label in ("body", "ghost", "result", "parameter", "value", "call")}
            producer.extend([
                {"op": "function", "as": name, "body_as": names["body"], "return_as": names["ghost"],
                 "return_argument_as": names["result"], "result_type": result_type,
                 "arguments": [{"as": names["parameter"], "type": parameter_type}]},
                {"op": "argument_ref", "as": names["value"], "definition": names["parameter"]},
                {"op": "checked_call", "as": names["call"], "function": standard[target],
                 "arguments": [{"value": names["value"] if arg == "parameter_ref" else arg} for arg in args]},
                {"op": "return", "as": name + "_done", "ghost": names["ghost"], "definition": names["result"],
                 "value": names["call"], "block": names["body"], "position": 0},
                {"op": "export", "node": name, "external_id": external},
            ])
        for external, (name, type_id) in enumerate((("record_identity", "record"), ("file_identity", file_type),
                                                    ("optional_identity", optional)), 7):
            producer.extend([
                {"op": "function", "as": name, "body_as": name + "_body", "return_as": name + "_ghost",
                 "return_argument_as": name + "_result", "result_type": type_id,
                 "arguments": [{"as": name + "_input", "type": type_id}]},
                {"op": "argument_ref", "as": name + "_value", "definition": name + "_input"},
                {"op": "return", "as": name + "_done", "ghost": name + "_ghost", "definition": name + "_result",
                 "value": name + "_value", "block": name + "_body", "position": 0},
                {"op": "export", "node": name, "external_id": external},
            ])
        apply_batch(self.path, self.batch(producer, profile="library", semantic=True))

        def external(name, library, external_id, parameters, result):
            operations = [
                {"op": "node", "as": name, "kind": int(K.EXTERNAL_FUNCTION)},
                {"op": "node", "as": name + "_prototype", "kind": int(K.FUNCTION_PROTOTYPE)},
                {"op": "node", "as": name + "_returns", "kind": int(K.RETURN_DEFINITIONS_LIST)},
                {"op": "node", "as": name + "_result", "kind": int(K.RETURN_DEFINITION)},
                {"op": "node", "as": name + "_parameters", "kind": int(K.ARGUMENT_DEFINITIONS_LIST)},
            ]
            edges = [(name, name + "_prototype", 1, 0), (name + "_prototype", name + "_returns", 1, 0),
                     (name + "_prototype", name + "_parameters", 1, 1),
                     (name + "_returns", name + "_result", 1, 0), (name + "_result", result, 2, 0)]
            for index, type_id in enumerate(parameters):
                parameter = f"{name}_parameter_{index}"
                operations.append({"op": "node", "as": parameter, "kind": int(K.ARGUMENT_DEFINITION)})
                edges.extend(((name + "_parameters", parameter, 1, index), (parameter, type_id, 2, 0)))
            operations.extend({"op": "edge", "source": source, "target": target, "kind": kind, "position": position}
                              for source, target, kind, position in edges)
            operations.append({"op": "import", "node": name, "library_id": library, "external_id": external_id})
            return operations

        wrapper = self.root / "handle-wrapper.sqlite"
        create_example(wrapper)
        wrapper_ops = [
            {"op": "ensure_builtins", "ids": [numeric]},
            *external("external_new", 8888, 1, (BUILTINS["int64_type"],), numeric),
            {"op": "function", "as": "forward", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": numeric,
             "arguments": [{"as": "length", "type": BUILTINS["int64_type"]}]},
            {"op": "argument_ref", "as": "length_value", "definition": "length"},
            {"op": "call_inferred", "as": "forwarded", "function": "external_new",
             "arguments": [{"value": "length_value"}]},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "forwarded", "block": "body", "position": 0},
            {"op": "library_id", "value": 8889}, {"op": "export", "node": "forward", "external_id": 1},
        ]
        apply_batch(wrapper, self.batch(wrapper_ops, profile="library", semantic=True))
        consumer = self.root / "handle-consumer.sqlite"
        create_example(consumer)
        numeric_set, byte_set = self.base + 30000, self.base + 30100
        bind_function(consumer, numeric_set, 5, 4, standard=True)
        bind_function(consumer, byte_set, 6, 13, standard=True)
        file_ids = {}
        for index, (name, external_id) in enumerate((
                ("open", 1), ("close", 2), ("size", 5), ("lock", 8), ("discover", 25))):
            file_ids[name] = self.base + 30200 + index * 100
            bind_function(consumer, file_ids[name], 6, external_id, standard=True)
        (self.root / "abi-file").write_bytes(b"")
        operations = [
            {"op": "ensure_builtins", "ids": [numeric, byte, BUILTINS["aggregate_get"],
                                               BUILTINS["bounds_exception"], file_type, optional,
                                               BUILTINS["optional_file_present"]]},
            {"op": "aggregate_type", "as": "inner", "fields": [numeric, byte]},
            {"op": "aggregate_type", "as": "record", "fields": ["inner", BUILTINS["int64_type"]]},
            *external("new_numeric", 8889, 1, (BUILTINS["int64_type"],), numeric),
            *external("read_numeric", 8888, 2, (numeric,), BUILTINS["int64_type"]),
            *external("free_numeric", 8888, 3, (numeric,), BUILTINS["int64_type"]),
            *external("new_byte", 8888, 4, (BUILTINS["int64_type"],), byte),
            *external("read_byte", 8888, 5, (byte,), BUILTINS["int64_type"]),
            *external("free_byte", 8888, 6, (byte,), BUILTINS["int64_type"]),
            *external("record_identity", 8888, 7, ("record",), "record"),
            *external("file_identity", 8888, 8, (file_type,), file_type),
            *external("optional_identity", 8888, 9, (optional,), optional),
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("one", 1), ("two", 2), ("five", 5), ("answer", 42))),
            *({"op": "node", "as": name, "kind": int(K.TEXT_CONSTANT), "value": value}
              for name, value in (("file_path", str(self.root / "abi-file")), ("directory", str(self.root)),
                                  ("file_name", "abi-file"), ("missing_name", "absent-journal"))),
            {"op": "call_inferred", "as": "n_new", "function": "new_numeric", "arguments": [{"value": "two"}]},
            {"op": "local", "as": "n", "value_as": "n_ref", "type": numeric,
             "initial": "n_new", "block": "body", "position": 0},
            {"op": "call_inferred", "as": "b_new", "function": "new_byte", "arguments": [{"value": "two"}]},
            {"op": "local", "as": "b", "value_as": "b_ref", "type": byte,
             "initial": "b_new", "block": "body", "position": 1},
            {"op": "aggregate_value", "as": "inner_value", "type": "inner", "values": ["n_ref", "b_ref"]},
            {"op": "aggregate_value", "as": "record_value", "type": "record", "values": ["inner_value", "two"]},
            {"op": "call_inferred", "as": "record_returned", "function": "record_identity",
             "arguments": [{"value": "record_value"}]},
            {"op": "local", "as": "returned", "value_as": "returned_ref", "type": "record",
             "initial": "record_returned", "block": "body", "position": 2},
            {"op": "aggregate_get", "as": "returned_inner", "value": "returned_ref", "index": "zero"},
            {"op": "aggregate_get", "as": "returned_n", "value": "returned_inner", "index": "zero"},
            {"op": "aggregate_get", "as": "returned_b", "value": "returned_inner", "index": "one"},
            {"op": "checked_call", "as": "n_set", "function": numeric_set,
             "arguments": [{"value": "returned_n"}, {"value": "zero"}, {"value": "answer"}],
             "block": "body", "position": 3},
            {"op": "checked_call", "as": "b_set", "function": byte_set,
             "arguments": [{"value": "returned_b"}, {"value": "zero"}, {"value": "five"}],
             "block": "body", "position": 4},
            {"op": "call_inferred", "as": "n_read", "function": "read_numeric",
             "arguments": [{"value": "n_ref"}]},
            {"op": "local", "as": "n_value", "value_as": "n_value_ref", "type": BUILTINS["int64_type"],
             "initial": "n_read", "block": "body", "position": 5},
            {"op": "call_inferred", "as": "b_read", "function": "read_byte", "arguments": [{"value": "b_ref"}]},
            {"op": "local", "as": "b_value", "value_as": "b_value_ref", "type": BUILTINS["int64_type"],
             "initial": "b_read", "block": "body", "position": 6},
            {"op": "call_inferred", "as": "n_free", "function": "free_numeric",
             "arguments": [{"value": "returned_n"}], "block": "body", "position": 7},
            {"op": "call_inferred", "as": "b_free", "function": "free_byte",
             "arguments": [{"value": "returned_b"}], "block": "body", "position": 8},
            {"op": "call_inferred", "as": "n_stale", "function": "read_numeric",
             "arguments": [{"value": "n_ref"}]},
            {"op": "call_inferred", "as": "b_stale", "function": "read_byte",
             "arguments": [{"value": "b_ref"}]},
            *({"op": "try", "as": name + "_checked", "body": name + "_stale",
               "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"}
              for name in ("n", "b")),
            {"op": "checked_call", "as": "file_open", "function": file_ids["open"],
             "arguments": [{"value": "file_path"}, {"value": "one"}]},
            {"op": "local", "as": "file", "value_as": "file_ref", "type": file_type,
             "initial": "file_open", "block": "body", "position": 9},
            {"op": "call_inferred", "as": "file_forward", "function": "file_identity",
             "arguments": [{"value": "file_ref"}]},
            {"op": "local", "as": "file_copy", "value_as": "file_copy_ref", "type": file_type,
             "initial": "file_forward", "block": "body", "position": 10},
            {"op": "checked_call", "as": "file_locked", "function": file_ids["lock"],
             "arguments": [{"value": "file_copy_ref"}, {"value": "two"}], "block": "body", "position": 11},
            {"op": "checked_call", "as": "optional_discover", "function": file_ids["discover"],
             "arguments": [{"value": item} for item in ("file_copy_ref", "directory", "file_name", "missing_name")]},
            {"op": "call_inferred", "as": "optional_forward", "function": "optional_identity",
             "arguments": [{"value": "optional_discover"}]},
            {"op": "local", "as": "optional_copy", "value_as": "optional_ref", "type": optional,
             "initial": "optional_forward", "block": "body", "position": 12},
            {"op": "optional_file_present", "as": "optional_count", "value": "optional_ref"},
            {"op": "checked_call", "as": "file_closed", "function": file_ids["close"],
             "arguments": [{"value": "file_copy_ref"}], "block": "body", "position": 13},
            {"op": "checked_call", "as": "file_stale", "function": file_ids["size"],
             "arguments": [{"value": "file_ref"}]},
            {"op": "try", "as": "file_checked", "body": "file_stale",
             "catches": [{"type": BUILTINS["bounds_exception"], "value": "one"}], "finally": "zero"},
            {"op": "binary", "as": "sum_values", "operator": "add", "left": "n_value_ref", "right": "b_value_ref"},
            {"op": "binary", "as": "sum_stale", "operator": "add", "left": "n_checked", "right": "b_checked"},
            {"op": "binary", "as": "sum_buffers", "operator": "add", "left": "sum_values", "right": "sum_stale"},
            {"op": "binary", "as": "sum_file", "operator": "add", "left": "file_checked", "right": "optional_count"},
            {"op": "binary", "as": "sum", "operator": "add", "left": "sum_buffers", "right": "sum_file"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": "sum",
             "block": "body", "position": 14}, {"op": "entry", "node": "main"},
        ]
        apply_batch(consumer, self.batch(operations, profile="executable", semantic=True))
        numeric_static_runtime = None
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"handle-producer-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                data = json.loads(manifest.read_text(encoding="utf-8"))
                self.assertEqual(data["abi"], "gubid-handle-values-v1")
                self.assertEqual(data["signatures"]["7"]["result"], {
                    "aggregate": [{"aggregate": ["numeric-buffer-handle", "byte-buffer-handle"]}, "int64"]})
                self.assertEqual(data["signatures"]["8"]["result"], "positioned-file-handle")
                self.assertEqual(data["signatures"]["9"]["result"], "optional-positioned-file-handle")
                if linkage == "static":
                    numeric_static_runtime = next(
                        manifest.parent / dependency for dependency in data["dependencies"]
                        if json.loads((manifest.parent / dependency).read_text(encoding="utf-8"))["library_id"] == 5)
                    with self.assertRaisesRegex(ValueError, "Shared libraries require shared dependencies"):
                        build_library(wrapper, "handle-mixed-wrapper", cc=CC, ar=AR, linkage="shared",
                                      output_root=self.root / "build", libraries=[manifest])
                with self.assertRaisesRegex(ValueError, "explicitly authored local prototype"):
                    bind_function(consumer, self.base + 40000, 8888, 1, manifest=manifest)
                with self.assertRaisesRegex(ValueError, "explicitly authored local prototype"):
                    bind_function(consumer, self.base + 40001, 8888, 7, manifest=manifest)
                _, _, _, wrapper_manifest = build_library(
                    wrapper, f"handle-wrapper-{linkage}", cc=CC, ar=AR, linkage=linkage,
                    output_root=self.root / "build", libraries=[manifest])
                _, executable = build(consumer, f"handle-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "build", libraries=[wrapper_manifest], linkage=linkage)
                self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                                check=True).stdout, "50\n")
                if linkage == "shared":
                    with self.assertRaisesRegex(ValueError, "Duplicate library ID"):
                        build(consumer, "handle-duplicate-runtime", cc=CC, ar=AR, linkage="shared",
                              output_root=self.root / "build", libraries=[wrapper_manifest, numeric_static_runtime])
                wrong = manifest.with_name(f"handle-wrong-{linkage}.json")
                data["abi"] = "gubid-aggregate-values-v2"
                wrong.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid or incompatible library manifest"):
                    build(consumer, f"handle-legacy-abi-{linkage}", cc=CC, ar=AR,
                          output_root=self.root / "build", libraries=[wrong], linkage=linkage)
                original = manifest.read_text(encoding="utf-8")
                mismatch = json.loads(original)
                mismatch["signatures"]["7"]["result"]["aggregate"][0]["aggregate"][0] = "byte-buffer-handle"
                try:
                    manifest.write_text(json.dumps(mismatch), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "Incompatible signature"):
                        build(consumer, f"handle-mismatched-{linkage}", cc=CC, ar=AR,
                              output_root=self.root / "build", libraries=[wrapper_manifest], linkage=linkage)
                finally:
                    manifest.write_text(original, encoding="utf-8")
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, _, _, producer_windows = build_library(
                self.path, "handle-producer-windows", cc=mingw, ar=mingw_ar, output_root=self.root / "build")
            _, _, _, wrapper_windows = build_library(
                wrapper, "handle-wrapper-windows", cc=mingw, ar=mingw_ar, output_root=self.root / "build",
                libraries=[producer_windows])
            _, windows = build(consumer, "handle-consumer-windows", cc=mingw, ar=mingw_ar, windows=True,
                               output_root=self.root / "build", libraries=[wrapper_windows])
            self.assertEqual(windows.read_bytes()[:2], b"MZ")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE library_imports SET bundle_version = 5 WHERE library_id = 5")
        _, _, _, old_producer = build_library(
            self.path, "handle-producer-old-bundle", cc=CC, ar=AR, output_root=self.root / "build")
        _, _, _, old_wrapper = build_library(
            wrapper, "handle-wrapper-old-bundle", cc=CC, ar=AR, output_root=self.root / "build",
            libraries=[old_producer])
        with self.assertRaisesRegex(ValueError, "Duplicate library ID|Conflicting library sources"):
            build(consumer, "handle-conflicting-runtimes", cc=CC, ar=AR,
                  output_root=self.root / "build", libraries=[old_wrapper])

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_aggregate_library_abi_separate_compilation_and_mismatch(self):
        producer = [
            {"op": "ensure_builtins", "ids": [BUILTINS["text_type"], BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "record", "fields": ["inner", BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "inner", "fields": [BUILTINS["int64_type"], BUILTINS["text_type"]]},
            {"op": "function", "as": "identity", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": "record",
             "arguments": [{"as": "input", "type": "record"}]},
            {"op": "argument_ref", "as": "input_value", "definition": "input"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "input_value", "block": "body", "position": 0},
            {"op": "aggregate_type", "as": "empty_type", "fields": []},
            {"op": "aggregate_value", "as": "empty", "type": "empty_type", "values": []},
            {"op": "function", "as": "empty_function", "body_as": "empty_body", "return_as": "empty_ghost",
             "return_argument_as": "empty_result", "result_type": "empty_type", "arguments": []},
            {"op": "return", "as": "empty_done", "ghost": "empty_ghost", "definition": "empty_result",
             "value": "empty", "block": "empty_body", "position": 0},
            {"op": "function", "as": "scalar", "body_as": "scalar_body", "return_as": "scalar_ghost",
             "return_argument_as": "scalar_result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "node", "as": "scalar_value", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "return", "as": "scalar_done", "ghost": "scalar_ghost", "definition": "scalar_result",
             "value": "scalar_value", "block": "scalar_body", "position": 0},
            {"op": "library_id", "value": 8888},
            {"op": "export", "node": "identity", "external_id": 1},
            {"op": "export", "node": "empty_function", "external_id": 2},
            {"op": "export", "node": "scalar", "external_id": 3},
        ]
        apply_batch(self.path, self.batch(producer, profile="library", semantic=True))
        consumer = self.root / "aggregate-consumer.sqlite"
        create_example(consumer)
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["aggregate_get"], BUILTINS["text_type"],
                                               BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "record", "fields": ["inner", BUILTINS["bytes_type"]]},
            {"op": "aggregate_type", "as": "inner", "fields": [BUILTINS["int64_type"], BUILTINS["text_type"]]},
            {"op": "aggregate_value", "as": "inner_value", "type": "inner", "values": ["answer", "name"]},
            {"op": "aggregate_value", "as": "value", "type": "record", "values": ["inner_value", "data"]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "node", "as": "external", "kind": int(K.EXTERNAL_FUNCTION)},
            {"op": "node", "as": "prototype", "kind": int(K.FUNCTION_PROTOTYPE)},
            {"op": "node", "as": "returns", "kind": int(K.RETURN_DEFINITIONS_LIST)},
            {"op": "node", "as": "return_definition", "kind": int(K.RETURN_DEFINITION)},
            {"op": "node", "as": "parameters", "kind": int(K.ARGUMENT_DEFINITIONS_LIST)},
            {"op": "node", "as": "parameter", "kind": int(K.ARGUMENT_DEFINITION)},
            {"op": "aggregate_type", "as": "empty_type", "fields": []},
            {"op": "node", "as": "empty_external", "kind": int(K.EXTERNAL_FUNCTION)},
            {"op": "node", "as": "empty_prototype", "kind": int(K.FUNCTION_PROTOTYPE)},
            {"op": "node", "as": "empty_returns", "kind": int(K.RETURN_DEFINITIONS_LIST)},
            {"op": "node", "as": "empty_return", "kind": int(K.RETURN_DEFINITION)},
            {"op": "node", "as": "empty_parameters", "kind": int(K.ARGUMENT_DEFINITIONS_LIST)},
            *({"op": "edge", "source": source, "target": target, "kind": kind, "position": position}
              for source, target, kind, position in (
                  ("external", "prototype", 1, 0), ("prototype", "returns", 1, 0),
                  ("prototype", "parameters", 1, 1), ("returns", "return_definition", 1, 0),
                  ("return_definition", "record", 2, 0), ("parameters", "parameter", 1, 0),
                  ("parameter", "record", 2, 0), ("empty_external", "empty_prototype", 1, 0),
                  ("empty_prototype", "empty_returns", 1, 0), ("empty_prototype", "empty_parameters", 1, 1),
                  ("empty_returns", "empty_return", 1, 0), ("empty_return", "empty_type", 2, 0))),
            {"op": "import", "node": "external", "library_id": 8888, "external_id": 1},
            {"op": "import", "node": "empty_external", "library_id": 8888, "external_id": 2},
            {"op": "call_inferred", "as": "empty", "function": "empty_external", "arguments": []},
            {"op": "local", "as": "empty_local", "value_as": "empty_value", "type": "empty_type",
             "initial": "empty", "block": "body", "position": 0},
            {"op": "call_inferred", "as": "returned", "function": "external",
             "arguments": [{"value": "value"}]},
            {"op": "aggregate_get", "as": "read_inner", "value": "returned", "index": "zero"},
            {"op": "aggregate_get", "as": "read", "value": "read_inner", "index": "zero"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
             "value": "read", "block": "body", "position": 1},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "answer", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "node", "as": "name", "kind": int(K.TEXT_CONSTANT), "value": "page"},
            {"op": "node", "as": "data", "kind": int(K.BYTES_CONSTANT), "value": "00ff"},
            {"op": "entry", "node": "main"},
        ]
        consumer_result = apply_batch(consumer, self.batch(operations, profile="executable", semantic=True))
        from gubid.library import bind_function
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"aggregate-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                data = json.loads(manifest.read_text(encoding="utf-8"))
                self.assertEqual(data["abi"], "gubid-aggregate-values-v2")
                record = {"aggregate": [{"aggregate": ["int64", "text"]}, "bytes"]}
                self.assertEqual(data["signatures"]["1"], {"parameters": [record], "result": record})
                self.assertEqual(data["signatures"]["2"], {"parameters": [], "result": {"aggregate": []}})
                self.assertEqual(data["signatures"]["3"], {"parameters": [], "result": "int64"})
                wrong = manifest.with_name(f"aggregate-wrong-{linkage}.json")
                data["abi"] = "gubid-aggregate-values-v1"
                wrong.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid or incompatible library manifest"):
                    build(consumer, f"aggregate-old-abi-{linkage}", cc=CC,
                          output_root=self.root / "build", libraries=[wrong])
                data["abi"] = "gubid-aggregate-values-v2"
                with self.assertRaisesRegex(ValueError, "explicitly authored local prototype"):
                    bind_function(consumer, self.base + 10000, 8888, 1, manifest=manifest)
                scalar_consumer = self.root / f"aggregate-scalar-{linkage}.sqlite"
                create_example(scalar_consumer)
                bind_function(scalar_consumer, self.base + 10000, 8888, 3, manifest=manifest)
                _, executable = build(consumer, f"aggregate-consumer-{linkage}", cc=CC,
                                      output_root=self.root / "build", libraries=[manifest])
                self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                                check=True).stdout, "42\n")
                data["signatures"]["1"]["result"] = {"aggregate": ["int64", "bytes"]}
                wrong.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Incompatible signature"):
                    build(consumer, f"aggregate-wrong-{linkage}", cc=CC,
                          output_root=self.root / "build", libraries=[wrong])
                data["signatures"]["1"]["result"] = {"aggregate": [{"aggregate": [{"bad": 1}]}]}
                wrong.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid or incompatible library manifest"):
                    build(consumer, f"aggregate-invalid-{linkage}", cc=CC,
                          output_root=self.root / "build", libraries=[wrong])
                nested = "int64"
                for _ in range(101):
                    nested = {"aggregate": [nested]}
                data["signatures"]["1"]["result"] = nested
                wrong.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid or incompatible library manifest"):
                    build(consumer, f"aggregate-deep-{linkage}", cc=CC,
                          output_root=self.root / "build", libraries=[wrong])
        mingw, mingw_ar = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")
        if mingw and mingw_ar:
            _, _, _, windows_manifest = build_library(self.path, "aggregate-windows-lib", cc=mingw, ar=mingw_ar,
                                                      output_root=self.root / "build", linkage="static")
            _, windows_executable = build(consumer, "aggregate-windows-app", cc=mingw, windows=True,
                                          output_root=self.root / "build", libraries=[windows_manifest])
            self.assertEqual(windows_executable.read_bytes()[:2], b"MZ")
        apply_batch(consumer, self.batch([
            {"op": "library_id", "value": 8889},
            {"op": "export", "node": consumer_result["aliases"]["main"], "external_id": 1},
        ], profile="library", semantic=True))
        _, _, _, intermediary = build_library(consumer, "aggregate-intermediary", cc=CC, ar=AR,
                                               output_root=self.root / "build", linkage="shared",
                                               libraries=[manifest])
        intermediate_data = json.loads(intermediary.read_text(encoding="utf-8"))
        requirement = next(item for item in intermediate_data["requirements"] if item["external_id"] == 1)
        self.assertEqual(requirement["signature"], {"parameters": [record], "result": record})
        application = self.root / "aggregate-transitive.sqlite"
        create_consumer_example(application, library_id=8889, external_id=1)
        _, executable = build(application, "aggregate-transitive", cc=CC, output_root=self.root / "build",
                              libraries=[intermediary])
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")
        requirement["signature"]["result"] = {"aggregate": ["bytes"]}
        wrong_intermediary = intermediary.with_name("aggregate-transitive-wrong.json")
        wrong_intermediary.write_text(json.dumps(intermediate_data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Incompatible signature"):
            build(application, "aggregate-transitive-wrong", cc=CC, output_root=self.root / "build",
                  libraries=[wrong_intermediary])

    def test_return_builder_matches_explicit_call_and_rolls_back(self):
        setup = [
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "node", "as": "value", "kind": int(K.INTEGER_CONSTANT), "value": 42},
        ]
        shorthand = {"op": "return", "as": "done", "ghost": "ghost", "definition": "result",
                     "arguments_as": "argument_list", "argument_as": "argument",
                     "value": "value", "block": "body", "position": 0, "intention": "Return the result."}
        call = {"op": "call", "as": "done", "function": "ghost", "arguments_as": "argument_list",
                "arguments": [{"as": "argument", "definition": "result", "value": "value"}],
                "block": "body", "position": 0, "intention": "Return the result."}
        return_path, call_path = self.root / "return.sqlite", self.root / "call.sqlite"
        shutil.copyfile(self.path, return_path)
        shutil.copyfile(self.path, call_path)
        annotate = {"op": "intention", "node": "argument", "value": "Return value."}
        result = apply_batch(return_path, self.batch([annotate, shorthand, *setup]))
        self.assertEqual(result, apply_batch(call_path, self.batch([annotate, call, *setup])))
        with closing(sqlite3.connect(return_path)) as connection:
            self.assertEqual(connection.execute("SELECT kind, intention FROM raw_nodes WHERE id = ?",
                                                (result["aliases"]["argument"],)).fetchone(),
                             (K.ARGUMENT, "Return value."))
            self.assertEqual(connection.execute("SELECT kind FROM raw_nodes WHERE id = ?",
                                                (result["aliases"]["argument_list"],)).fetchone()[0],
                             K.ARGUMENT_LIST)
        self.assertEqual(export_json(return_path), export_json(call_path))
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch([{**shorthand, "value": "missing"}, *setup]))
        with self.assertRaisesRegex(ValueError, "fields"):
            apply_batch(self.path, self.batch([{**shorthand, "unexpected": 1}, *setup]))
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch([{**shorthand, "argument_as": "argument_list"}, *setup]))
        with self.assertRaisesRegex(ValueError, "ghost function"):
            apply_batch(self.path, self.batch([{**shorthand, "ghost": "main"}, *setup]))
        with self.assertRaisesRegex(ValueError, "argument definition"):
            apply_batch(self.path, self.batch([{**shorthand, "definition": "value"}, *setup]))
        self.assertEqual(export_json(self.path), before)

    def test_function_show_lists_raised_errors_through_calls_and_catches(self):
        def function(name):
            return {"op": "function", "as": name, "body_as": f"{name}_body", "return_as": f"{name}_return",
                    "return_argument_as": f"{name}_result", "result_type": BUILTINS["int64_type"],
                    "arguments": []}

        def result(name, value):
            return {"op": "return", "as": f"{name}_done", "ghost": f"{name}_return",
                    "definition": f"{name}_result", "value": value, "block": f"{name}_body", "position": 1}

        applied = apply_batch(self.path, self.batch([
            {"op": "ensure_builtins", "ids": [BUILTINS["int64_type"], BUILTINS["exception"],
                                              BUILTINS["bounds_exception"], BUILTINS["not_found_exception"]]},
            {"op": "exception_type", "as": "missing", "parent": BUILTINS["not_found_exception"]},
            function("inner"), function("outer"), function("main"),
            {"op": "require", "as": "checked", "condition": {"int": 1},
             "exception": BUILTINS["bounds_exception"], "block": "inner_body", "position": 0},
            result("inner", {"divide": [{"int": 1}, {"int": 1}]}),
            {"op": "try", "as": "guarded", "body": {"call": "inner", "args": []},
             "catches": [{"type": BUILTINS["bounds_exception"], "value": {"int": 0}}],
             "finally": {"int": 0}},
            result("outer", "guarded"),
            {"op": "throw", "as": "failure", "exception": "missing", "result_type": BUILTINS["int64_type"]},
            {"op": "try", "as": "handled", "body": "failure",
             "catches": [{"type": BUILTINS["not_found_exception"], "value": {"int": 0}}],
             "finally": {"int": 0}},
            result("main", "handled"),
            {"op": "entry", "node": "main"},
        ]))
        ids = applied["aliases"]
        raised = {name: re.search(r"raises: (.*)", show_functions(self.path, [ids[name]]).split("\n\n")[0])
                  for name in ("inner", "outer", "main")}
        self.assertEqual(raised["inner"].group(1), "bounds, division_by_zero, overflow")
        self.assertEqual(raised["outer"].group(1), "division_by_zero, overflow")
        self.assertIsNone(raised["main"])

    @unittest.skipUnless(CC, "C compiler required")
    def test_exception_builders_create_ordered_catches_and_rollback(self):
        operations = [
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "return_argument", "result_type": BUILTINS["int64_type"],
             "arguments": []},
            {"op": "call", "as": "done", "function": "return",
             "arguments": [{"definition": "return_argument", "value": "guarded"}],
             "block": "body", "position": 0},
            {"op": "try", "as": "guarded", "body": "failure", "catch_list_as": "catch_list",
             "catches": [{"type": BUILTINS["io_exception"], "value": "caught", "as": "io_clause"},
                         {"type": BUILTINS["exception"], "value": "fallback"}],
             "finally": "cleanup"},
            {"op": "throw", "as": "failure", "exception": "custom_exception",
             "result_type": BUILTINS["int64_type"]},
            {"op": "exception_type", "as": "custom_exception",
             "parent": BUILTINS["not_found_exception"]},
            {"op": "node", "id": BUILTINS["io_exception"], "kind": int(K.EXCEPTION_TYPE)},
            {"op": "node", "id": BUILTINS["not_found_exception"], "kind": int(K.EXCEPTION_TYPE)},
            {"op": "node", "id": BUILTINS["exception"], "kind": int(K.EXCEPTION_TYPE)},
            {"op": "node", "as": "caught", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "node", "as": "fallback", "kind": int(K.INTEGER_CONSTANT), "value": 99},
            {"op": "node", "as": "cleanup", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "entry", "node": "main"},
        ]
        original = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[2] = {**invalid[2], "catches": []}
        with self.assertRaisesRegex(ValueError, "nonempty"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        invalid[2] = {**operations[2], "catches": [{"type": "caught", "value": "fallback"}]}
        with self.assertRaisesRegex(ValueError, "exception type"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        invalid = [dict(operation) for operation in operations]
        invalid[4] = {**invalid[4], "parent": "caught"}
        with self.assertRaisesRegex(ValueError, "exception type"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        invalid = [dict(operation) for operation in operations]
        invalid[2] = {**invalid[2], "catch_list_as": "io_clause"}
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        applied = apply_batch(self.path, self.batch([
            {"op": "intention", "node": "io_clause", "value": "Handle I/O failures."}, *operations
        ], profile="executable", semantic=True))
        function = next(item for item in inspect_function(self.path, applied["aliases"]["main"])["functions"]
                        if item["node_id"] == applied["aliases"]["main"])
        constructs = {item["node_id"]: item for item in function["exception_constructs"]}
        self.assertEqual(constructs[applied["aliases"]["failure"]]["reference_ids"],
                         [applied["aliases"]["custom_exception"], BUILTINS["int64_type"]])
        self.assertEqual(constructs[applied["aliases"]["guarded"]]["kind"], K.TRY_CATCH_FINALLY)
        self.assertEqual(sum(item["kind"] == K.CATCH for item in constructs.values()), 2)
        self.assertEqual(constructs[applied["aliases"]["catch_list"]]["kind"], K.CATCH_LIST)
        self.assertEqual(constructs[applied["aliases"]["io_clause"]]["intention"], "Handle I/O failures.")
        _, executable = build(self.path, "exception-builders", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_development_build_fails_only_when_an_unimplemented_function_is_called(self):
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["int64_type"], BUILTINS["exception"],
                                              BUILTINS["and_int64"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "function", "as": "later", "body_as": "later_body", "return_as": "later_return",
             "return_argument_as": "later_result", "result_type": BUILTINS["int64_type"],
             "arguments": [{"as": "input", "type": BUILTINS["int64_type"]}],
             "intention": "Compute the pending value."},
            {"op": "call", "as": "pending", "function": "later",
             "arguments": [{"definition": "input", "value": "flag"}]},
            {"op": "binary", "as": "guarded", "operator": "and", "left": "flag", "right": "pending"},
            {"op": "try", "as": "caught", "body": "guarded",
             "catches": [{"type": BUILTINS["exception"], "value": "answer"}], "finally": "answer"},
            {"op": "return", "as": "done", "ghost": "return", "definition": "result",
             "value": "caught", "block": "body", "position": 0},
            {"op": "node", "as": "flag", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "answer", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]
        with self.assertRaisesRegex(ValueError, "unimplemented"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        with self.assertRaisesRegex(ValueError, "allow_unimplemented requires"):
            apply_batch(self.path, self.batch(operations, allow_unimplemented=True))
        applied = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True,
                                                    allow_unimplemented=True))
        later = applied["aliases"]["later"]
        self.assertEqual(applied["unimplemented"], [later])
        with self.assertRaisesRegex(ValueError, "unimplemented"):
            build(self.path, "strict", cc=CC, output_root=self.root / "build")

        def run(name):
            warnings = []
            _, executable = build(self.path, name, cc=CC, output_root=self.root / "build",
                                  unimplemented=warnings)
            self.assertEqual(warnings, [(later, "Compute the pending value.")])
            return subprocess.run([str(executable)], capture_output=True, text=True)

        self.assertEqual(run("skipped").stdout, "0\n")
        apply_batch(self.path, self.batch([{"op": "constant", "node": applied["aliases"]["flag"], "value": 1}]))
        called = run("called")
        self.assertEqual((called.returncode, called.stdout), (1, ""))
        self.assertIn(f"function {later} is not implemented", called.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_require_statement_and_value_throw_when_condition_is_zero(self):
        operations = [
            {"op": "ensure_builtins", "ids": [BUILTINS["overflow_exception"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "require", "as": "passes", "condition": "one",
             "exception": BUILTINS["overflow_exception"], "block": "body", "position": 0},
            {"op": "require", "as": "fails", "condition": "zero",
             "exception": BUILTINS["overflow_exception"], "intention": "Reject the zero condition."},
            {"op": "try", "as": "guarded", "body": "fails",
             "catches": [{"type": BUILTINS["overflow_exception"], "value": "answer"}], "finally": "zero"},
            {"op": "return", "as": "done", "ghost": "return", "definition": "result",
             "value": "guarded", "block": "body", "position": 1},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "one", "kind": int(K.INTEGER_CONSTANT), "value": 1},
            {"op": "node", "as": "answer", "kind": int(K.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[3] = {**invalid[3], "block": "body"}
        with self.assertRaisesRegex(ValueError, "both block and position"):
            apply_batch(self.path, self.batch(invalid))
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 7")
        old = export_json(self.path)
        self.assertEqual(apply_batch(self.path, self.batch(operations, profile="executable", semantic=True),
                                     preview=True)["language_version"], REGISTRY["language_version"])
        self.assertEqual(export_json(self.path), old)
        applied = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(applied["language_version"], REGISTRY["language_version"])
        self.assertNotEqual(export_json(self.path), before)
        function = next(item for item in inspect_function(self.path, applied["aliases"]["main"])["functions"]
                        if item["node_id"] == applied["aliases"]["main"])
        self.assertEqual(sum(item["kind"] == K.REQUIRE for item in function["exception_constructs"]), 2)
        _, executable = build(self.path, "require-nodes", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_builder_handles_blocks_and_rolls_back_invalid_inputs(self):
        operations = [
            {"op": "function", "as": "main", "body_as": "main_body", "return_as": "return",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "try_statement", "as": "try", "body": "protected", "catch_list_as": "catch_list",
             "catches": [{"type": BUILTINS["io_exception"], "block": "handler", "as": "io_clause"}],
             "finally": "cleanup", "block": "main_body", "position": 1},
            {"op": "local", "as": "value", "value_as": "value_ref", "type": BUILTINS["int64_type"],
             "initial": "zero", "block": "main_body", "position": 0},
            {"op": "return", "as": "done", "ghost": "return", "definition": "result",
             "value": "value_ref", "block": "main_body", "position": 2},
            {"op": "throw", "as": "failure", "exception": BUILTINS["other_io_exception"],
             "result_type": BUILTINS["int64_type"]},
            {"op": "call", "as": "raise", "function": BUILTINS["add_int64"],
             "arguments": [{"definition": BUILTINS["add_left_argument"], "value": "failure"},
                           {"definition": BUILTINS["add_right_argument"], "value": "zero"}],
             "block": "protected", "position": 0},
            {"op": "assign", "as": "caught", "variable": "value", "value": "forty",
             "block": "handler", "position": 0},
            {"op": "binary", "as": "plus_two", "operator": "add", "left": "value_ref", "right": "two"},
            {"op": "assign", "as": "cleaned", "variable": "value", "value": "plus_two",
             "block": "cleanup", "position": 0},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)} for name in ("protected", "handler", "cleanup")),
            *({"op": "node", "as": name, "kind": int(K.INTEGER_CONSTANT), "value": value}
              for name, value in (("zero", 0), ("two", 2), ("forty", 40))),
            {"op": "ensure_builtins", "ids": [BUILTINS["io_exception"], BUILTINS["other_io_exception"],
                                              BUILTINS["try_statement"]]},
            {"op": "entry", "node": "main"},
        ]
        original = export_json(self.path)
        for invalid in (
                {**operations[1], "catches": []},
                {**operations[1], "catches": [{"type": BUILTINS["io_exception"], "block": "zero"}]},
                {**operations[1], "catch_list_as": "io_clause"},
                {**operations[1], "position": True}):
            with self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([operations[0], invalid, *operations[2:]]))
            self.assertEqual(export_json(self.path), original)
        applied = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        function = next(item for item in inspect_function(self.path, applied["aliases"]["main"])["functions"]
                        if item["node_id"] == applied["aliases"]["main"])
        constructs = {item["node_id"]: item for item in function["exception_constructs"]}
        guarded = constructs[applied["aliases"]["try"]]
        self.assertEqual(guarded["kind"], K.FUNCTION_CALL)
        self.assertEqual(guarded["reference_ids"], [BUILTINS["try_statement"]])
        self.assertEqual(constructs[applied["aliases"]["failure"]]["reference_ids"],
                         [BUILTINS["other_io_exception"], BUILTINS["int64_type"]])
        clause = next(item for item in constructs.values() if item["kind"] == K.CATCH)
        self.assertEqual(clause["node_id"], applied["aliases"]["io_clause"])
        self.assertEqual(constructs[applied["aliases"]["catch_list"]]["kind"], K.CATCH_LIST)
        self.assertEqual((clause["reference_ids"], clause["contained_ids"]),
                         ([BUILTINS["io_exception"]], [applied["aliases"]["handler"]]))
        _, executable = build(self.path, "statement-try-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("DELETE FROM edges WHERE source_id = ? AND kind = 2", (clause["node_id"],))
            conn.execute("UPDATE raw_nodes SET activated = 0 WHERE id = ?", (clause["node_id"],))
        function = next(item for item in inspect_function(self.path, applied["aliases"]["main"])["functions"]
                        if item["node_id"] == applied["aliases"]["main"])
        incomplete = next(item for item in function["exception_constructs"] if item["node_id"] == clause["node_id"])
        self.assertEqual((incomplete["reference_ids"], incomplete["contained_ids"], incomplete["activated"]),
                         ([], [applied["aliases"]["handler"]], 0))
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, 2, -5)",
                             [(-8, clause["node_id"], BUILTINS["io_exception"]),
                              (-9, clause["node_id"], BUILTINS["other_io_exception"])])
        function = next(item for item in inspect_function(self.path, applied["aliases"]["main"])["functions"]
                        if item["node_id"] == applied["aliases"]["main"])
        incomplete = next(item for item in function["exception_constructs"] if item["node_id"] == clause["node_id"])
        self.assertEqual((incomplete["reference_ids"], incomplete["contained_ids"], incomplete["activated"]),
                         ([BUILTINS["other_io_exception"], BUILTINS["io_exception"]],
                          [applied["aliases"]["handler"]], 0))
        self.assertEqual([(edge["edge_id"], edge["position"]) for edge in incomplete["edges"][:2]],
                         [(-9, -5), (-8, -5)])

    def test_ensure_builtins_expands_dependencies_idempotently_and_rolls_back(self):
        requested = [BUILTINS["bit_and_int64"], BUILTINS["try_statement"], BUILTINS["io_exception"]]
        document = self.batch([{"op": "ensure_builtins", "ids": requested}])
        before = export_json(self.path)
        preview = apply_batch(self.path, document, preview=True)
        self.assertTrue(preview.pop("preview"))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, document)
        self.assertEqual(result, preview)
        expected = {*requested, *(BUILTINS[name] for name in (
            "bit_and_left_argument", "bit_and_right_argument",
            "try_body_argument", "try_catches_argument", "try_finally_argument"))}
        self.assertEqual(set(result["nodes"]), expected)
        self.assertEqual(len(result["edges"]), 2)
        with closing(sqlite3.connect(self.path)) as conn:
            for name in ("bit_and_left_argument", "bit_and_right_argument"):
                self.assertEqual(conn.execute(
                    "SELECT target_id, kind FROM edges WHERE source_id = ?", (BUILTINS[name],)).fetchall(),
                    [(BUILTINS["int64_type"], 2)])
            for name in ("try_body_argument", "try_catches_argument", "try_finally_argument"):
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM edges WHERE source_id = ?", (BUILTINS[name],)).fetchone()[0], 0)
        repeated = apply_batch(self.path, document)
        self.assertEqual((repeated["nodes"], repeated["edges"]), ([], []))
        before = export_json(self.path)
        for invalid in ([True], [999999], "bad", [BUILTINS["try_statement"], 999999]):
            with self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([{"op": "ensure_builtins", "ids": invalid}]))
            self.assertEqual(export_json(self.path), before)
        with patch.dict(BUILTINS, {"future_control": 999, "future_int64": 998}):
            for builtin in (998, 999):
                with self.assertRaisesRegex(ValueError, "no supported argument shape"):
                    apply_batch(self.path, self.batch([{"op": "ensure_builtins", "ids": [builtin]}]))
            self.assertEqual(export_json(self.path), before)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE raw_nodes SET activated = 0 WHERE id = ?", (BUILTINS["bit_and_left_argument"],))
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "incompatible shape or activation"):
            apply_batch(self.path, self.batch([
                {"op": "ensure_builtins", "ids": [BUILTINS["bit_or_int64"], BUILTINS["bit_and_int64"]]}]))
        self.assertEqual(export_json(self.path), before)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE raw_nodes SET activated = 1 WHERE id = ?", (BUILTINS["bit_and_left_argument"],))
            conn.execute("DELETE FROM edges WHERE source_id = ?", (BUILTINS["bit_and_left_argument"],))
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "incompatible shape or activation"):
            apply_batch(self.path, document)
        self.assertEqual(export_json(self.path), before)

        empty = self.root / "empty.sqlite"
        initialize(empty)
        result = apply_batch(empty, self.batch([
            {"op": "ensure_builtins", "ids": [BUILTINS["bit_not_value_argument"]]},
        ]))
        self.assertEqual(set(result["nodes"]), {BUILTINS["int64_type"], BUILTINS["bit_not_value_argument"]})
        self.assertEqual(len(result["edges"]), 1)

    def test_call_builder_supports_forward_aliases_and_semantic_rollback(self):
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "sum", "kind": 1, "position": 1},
            {"op": "call", "as": "sum", "function": BUILTINS["add_int64"], "arguments_as": "args",
             "arguments": [
                 {"as": "left", "definition": BUILTINS["add_left_argument"], "value": self.base + 18},
                 {"as": "right", "definition": BUILTINS["add_right_argument"], "value": "operand"}],
             "intention": "Compute the new second operand."},
            {"op": "node", "as": "operand", "kind": int(K.INTEGER_CONSTANT), "value": 22},
        ]
        original = export_json(self.path)
        invalid = [dict(op) for op in operations]
        invalid[2]["arguments"] = list(reversed(operations[2]["arguments"]))
        with self.assertRaisesRegex(ValueError, "Argument"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), original)
        invalid[2]["arguments"] = [operations[2]["arguments"][0],
                                   {**operations[2]["arguments"][1], "as": "left"}]
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), original)
        result = apply_batch(self.path, self.batch([
            {"op": "intention", "node": "right", "value": "Right operand."}, *operations
        ], profile="executable", semantic=True))
        self.assertIn(result["aliases"]["sum"], result["nodes"])
        self.assertTrue({"args", "left", "right"} <= set(result["aliases"]))
        self.assertEqual(len(result["edges"]), 9)
        _, executable = build(self.path, "call-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "62\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_binary_builder_uses_builtin_call_and_preserves_forward_aliases(self):
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "sum", "kind": 1, "position": 1},
            {"op": "binary", "as": "sum", "operator": "add",
             "left": self.base + 18, "right": "operand", "intention": "Compute the new second operand.",
             "arguments_as": "args", "left_as": "left_argument", "right_as": "right_argument"},
            {"op": "node", "as": "operand", "kind": int(K.INTEGER_CONSTANT), "value": 22},
        ]
        before = export_json(self.path)
        for invalid in ("unknown", 1, []):
            batch = [dict(item) for item in operations]
            batch[2]["operator"] = invalid
            with self.subTest(operator=invalid), self.assertRaisesRegex(ValueError, "binary operator"):
                apply_batch(self.path, self.batch(batch))
            self.assertEqual(export_json(self.path), before)
        invalid = [dict(item) for item in operations]
        invalid[2]["right"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(item) for item in operations]
        invalid[2]["right_as"] = "left_argument"
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([
            {"op": "intention", "node": "right_argument", "value": "Right operand."}, *operations
        ], profile="executable", semantic=True))
        self.assertIn(result["aliases"]["sum"], result["nodes"])
        self.assertTrue({"args", "left_argument", "right_argument"} <= set(result["aliases"]))
        self.assertEqual(len(result["edges"]), 9)
        _, executable = build(self.path, "binary-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "62\n")

    def test_binary_builder_matches_each_explicit_builtin_call(self):
        operators = ("add", "subtract", "multiply", "divide", "remainder", "less", "less_equal",
                     "equal", "not_equal", "greater", "greater_equal", "and", "or",
                     "bit_and", "bit_or", "bit_xor", "bit_shift_left", "bit_shift_right",
                     "bit_shift_right_arithmetic", "bit_rotate_left", "bit_rotate_right")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            for operator in operators:
                for name, kind in ((f"{operator}_int64", K.BUILTIN_FUNCTION),
                                   (f"{operator}_left_argument", K.ARGUMENT_DEFINITION),
                                   (f"{operator}_right_argument", K.ARGUMENT_DEFINITION)):
                    connection.execute("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                                       (BUILTINS[name], int(kind)))
        before = export_json(self.path)
        for operator in operators:
            binary = {"op": "binary", "as": "result", "operator": operator,
                      "left": "a", "right": "b"}
            call = {"op": "call", "as": "result", "function": BUILTINS[f"{operator}_int64"],
                    "arguments": [{"definition": BUILTINS[f"{operator}_left_argument"], "value": "a"},
                                  {"definition": BUILTINS[f"{operator}_right_argument"], "value": "b"}]}
            tail = [{"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 8},
                    {"op": "node", "as": "b", "kind": int(K.INTEGER_CONSTANT), "value": 3}]
            with self.subTest(operator=operator):
                binary_path, call_path = (self.root / f"{operator}-{suffix}.sqlite"
                                          for suffix in ("binary", "call"))
                shutil.copyfile(self.path, binary_path)
                shutil.copyfile(self.path, call_path)
                self.assertEqual(apply_batch(binary_path, self.batch([binary, *tail])),
                                 apply_batch(call_path, self.batch([call, *tail])))
                self.assertEqual(export_json(binary_path), export_json(call_path))
        self.assertEqual(export_json(self.path), before)

    @unittest.skipUnless(CC, "C compiler required")
    def test_binary_builder_executes_remaining_comparisons(self):
        outcomes = {
            "less_equal": (0, 1, 1), "not_equal": (1, 1, 0),
            "greater": (1, 0, 0), "greater_equal": (1, 0, 1),
        }
        for operator, expected in outcomes.items():
            for index, (left, right) in enumerate(((8, 3), (3, 8), (3, 3))):
                with self.subTest(operator=operator, left=left, right=right):
                    path = self.root / f"{operator}-{index}.sqlite"
                    shutil.copyfile(self.path, path)
                    function = BUILTINS[f"{operator}_int64"]
                    left_def, right_def = (BUILTINS[f"{operator}_{side}_argument"]
                                           for side in ("left", "right"))
                    operations = [
                        {"op": "remove_edge", "id": self.right_edge()},
                        {"op": "edge", "source": self.base + 17, "target": "comparison",
                         "kind": 1, "position": 1},
                        {"op": "binary", "as": "comparison", "operator": operator,
                         "left": "left", "right": "right"},
                        {"op": "node", "as": "left", "kind": int(K.INTEGER_CONSTANT), "value": left},
                        {"op": "node", "as": "right", "kind": int(K.INTEGER_CONSTANT), "value": right},
                        {"op": "node", "id": function, "kind": int(K.BUILTIN_FUNCTION)},
                        *({"op": "node", "id": definition, "kind": int(K.ARGUMENT_DEFINITION)}
                          for definition in (left_def, right_def)),
                        *({"op": "edge", "source": definition, "target": BUILTINS["int64_type"],
                           "kind": 2, "position": 0} for definition in (left_def, right_def)),
                    ]
                    apply_batch(path, self.batch(operations, profile="executable", semantic=True))
                    _, executable = build(path, f"{operator}-{index}", cc=CC,
                                          output_root=self.root / "build")
                    result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                    self.assertEqual(result.stdout, f"{20 + expected[index]}\n")

    def test_unary_builder_matches_explicit_calls_and_rejects_bad_batches(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            for operator in ("negate", "absolute", "not", "evaluate_bool", "bit_not"):
                for name, kind in ((f"{operator}_int64", K.BUILTIN_FUNCTION),
                                   (f"{operator}_value_argument", K.ARGUMENT_DEFINITION)):
                    connection.execute("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                                       (BUILTINS[name], int(kind)))
        before = export_json(self.path)
        for operator in ("negate", "absolute", "not", "evaluate_bool", "bit_not"):
            unary = {"op": "unary", "as": "result", "operator": operator,
                     "value": "operand", "intention": "Checked unary operation.",
                     "arguments_as": "args", "argument_as": "argument"}
            call = {"op": "call", "as": "result", "function": BUILTINS[f"{operator}_int64"],
                    "arguments_as": "args",
                    "arguments": [{"as": "argument", "definition": BUILTINS[f"{operator}_value_argument"],
                                   "value": "operand"}],
                    "intention": "Checked unary operation."}
            tail = [{"op": "node", "as": "operand", "kind": int(K.INTEGER_CONSTANT), "value": -3}]
            with self.subTest(operator=operator):
                unary_path, call_path = (self.root / f"{operator}-{suffix}.sqlite"
                                         for suffix in ("unary", "call"))
                shutil.copyfile(self.path, unary_path)
                shutil.copyfile(self.path, call_path)
                self.assertEqual(apply_batch(unary_path, self.batch([unary, *tail])),
                                 apply_batch(call_path, self.batch([call, *tail])))
                self.assertEqual(export_json(unary_path), export_json(call_path))
        for invalid in ("unknown", 1, []):
            operation = {"op": "unary", "as": "result", "operator": invalid, "value": 1}
            with self.subTest(operator=invalid), self.assertRaisesRegex(ValueError, "unary operator"):
                apply_batch(self.path, self.batch([operation]))
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch([
                {"op": "unary", "as": "result", "operator": "negate", "value": "missing"}]))
        self.assertEqual(export_json(self.path), before)

    @unittest.skipUnless(CC, "C compiler required")
    def test_boolean_builders_compose_with_forward_aliases(self):
        definitions = ("and_left_argument", "and_right_argument", "or_left_argument",
                       "or_right_argument", "not_value_argument")
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "result", "kind": 1, "position": 1},
            {"op": "binary", "as": "result", "operator": "or", "left": "zero", "right": "both"},
            {"op": "binary", "as": "both", "operator": "and", "left": "inverted", "right": "negative"},
            {"op": "unary", "as": "inverted", "operator": "not", "value": "zero"},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "negative", "kind": int(K.INTEGER_CONSTANT), "value": -3},
            *({"op": "node", "id": BUILTINS[f"{name}_int64"], "kind": int(K.BUILTIN_FUNCTION)}
              for name in ("and", "or", "not")),
            *({"op": "node", "id": BUILTINS[name], "kind": int(K.ARGUMENT_DEFINITION)}
              for name in definitions),
            *({"op": "edge", "source": BUILTINS[name], "target": BUILTINS["int64_type"],
               "kind": 2, "position": 0} for name in definitions),
        ]
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "boolean-builders", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "21\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_bitwise_builders_compose_with_forward_aliases(self):
        definitions = ("bit_and_left_argument", "bit_and_right_argument", "bit_not_value_argument",
                       "bit_rotate_right_left_argument", "bit_rotate_right_right_argument")
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "rotated", "kind": 1, "position": 1},
            {"op": "binary", "as": "rotated", "operator": "bit_rotate_right", "left": "result", "right": "one"},
            {"op": "binary", "as": "result", "operator": "bit_and", "left": "inverted", "right": "negative"},
            {"op": "unary", "as": "inverted", "operator": "bit_not", "value": "zero"},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "one", "kind": int(K.INTEGER_CONSTANT), "value": 1},
            {"op": "node", "as": "negative", "kind": int(K.INTEGER_CONSTANT), "value": -3},
            *({"op": "node", "id": BUILTINS[f"{name}_int64"], "kind": int(K.BUILTIN_FUNCTION)}
              for name in ("bit_and", "bit_not", "bit_rotate_right")),
            *({"op": "node", "id": BUILTINS[name], "kind": int(K.ARGUMENT_DEFINITION)}
              for name in definitions),
            *({"op": "edge", "source": BUILTINS[name], "target": BUILTINS["int64_type"],
               "kind": 2, "position": 0} for name in definitions),
        ]
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "bitwise-builders", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "18\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_unary_builder_compiles_checked_arithmetic(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (BUILTINS["negate_int64"], int(K.BUILTIN_FUNCTION)))
            node = BUILTINS["negate_value_argument"]
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (node, int(K.ARGUMENT_DEFINITION)))
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 0)",
                               (node, BUILTINS["int64_type"]))
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "negative", "kind": 1, "position": 1},
            {"op": "unary", "as": "negative", "operator": "negate", "value": "operand"},
            {"op": "node", "as": "operand", "kind": int(K.INTEGER_CONSTANT), "value": 22},
        ]
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "unary-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "-2\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_binary_builder_preserves_noncommutative_operand_order(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (BUILTINS["subtract_int64"], int(K.BUILTIN_FUNCTION)))
            for side in ("left", "right"):
                node = BUILTINS[f"subtract_{side}_argument"]
                connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   (node, int(K.ARGUMENT_DEFINITION)))
                connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 0)",
                                   (node, BUILTINS["int64_type"]))
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "difference", "kind": 1, "position": 1},
            {"op": "binary", "as": "difference", "operator": "subtract",
             "left": self.base + 18, "right": "operand"},
            {"op": "node", "as": "operand", "kind": int(K.INTEGER_CONSTANT), "value": 22},
        ]
        apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        _, executable = build(self.path, "subtract-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "18\n")

    def test_empty_call_reserves_explicit_ids_and_rolls_back_unknown_aliases(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            explicit = connection.execute("SELECT MAX(id) FROM raw_nodes").fetchone()[0] + 1
        operations = [
            {"op": "call", "as": "empty", "function": self.base, "arguments": []},
            {"op": "node", "id": explicit, "kind": int(K.INTEGER_CONSTANT), "value": 1},
        ]
        result = apply_batch(self.path, self.batch(operations))
        self.assertNotEqual(result["aliases"]["empty"], explicit)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM edges WHERE source_id = ?",
                                                (result["aliases"]["empty"],)).fetchone()[0], 2)
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch([
                {"op": "call", "as": "broken", "function": "missing", "arguments": []}
            ]))
        self.assertEqual(export_json(self.path), before)

    @unittest.skipUnless(CC, "C compiler required")
    def test_call_builder_attaches_statements_and_rolls_back_invalid_batches(self):
        call = {"op": "call", "as": "statement", "function": BUILTINS["add_int64"],
                "arguments": [
                    {"definition": BUILTINS["add_left_argument"], "value": self.base + 18},
                    {"definition": BUILTINS["add_right_argument"], "value": self.base + 19}],
                "block": self.base + 25, "position": 0}
        before = export_json(self.path)
        invalid_operations = [
            {key: value for key, value in call.items() if key != "position"},
            {**call, "position": True},
            {**call, "position": 2**63},
            call,
        ]
        for operation in invalid_operations:
            with self.subTest(operation=operation):
                with self.assertRaises(ValueError):
                    apply_batch(self.path, self.batch([operation]))
                self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([
            {"op": "shift_edges", "source": self.base + 25, "start": 0, "delta": 1}, call,
        ], profile="executable", semantic=True))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 0",
                (self.base + 25,)).fetchone()[0], result["aliases"]["statement"])
        _, executable = build(self.path, "attached-call", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")
        result = apply_batch(self.path, self.batch([
            {**call, "as": "draft_call", "block": "draft_block", "position": 0},
            {"op": "node", "as": "draft_block", "kind": int(K.BLOCK)},
        ]))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 0",
                (result["aliases"]["draft_block"],)).fetchone()[0], result["aliases"]["draft_call"])

    @unittest.skipUnless(CC, "C compiler required")
    def test_argument_reference_builder_and_scope_validation(self):
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "argument_value", "kind": 1, "position": 1},
            {"op": "argument_ref", "as": "argument_value", "definition": "parameter"},
            {"op": "edge", "source": self.base + 24, "target": "parameter", "kind": 1, "position": 0},
            {"op": "edge", "source": "parameter", "target": BUILTINS["int64_type"], "kind": 2, "position": 0},
            {"op": "edge", "source": self.base + 35, "target": "argument", "kind": 1, "position": 0},
            {"op": "edge", "source": "argument", "target": "parameter", "kind": 2, "position": 0},
            {"op": "edge", "source": "argument", "target": "initial", "kind": 1, "position": 1},
            {"op": "node", "as": "parameter", "kind": int(K.ARGUMENT_DEFINITION)},
            {"op": "node", "as": "argument", "kind": int(K.ARGUMENT)},
            {"op": "node", "as": "initial", "kind": int(K.INTEGER_CONSTANT), "value": 80},
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[2]["definition"] = "initial"
        with self.assertRaisesRegex(ValueError, "not an argument definition"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid[2]["definition"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid[2]["definition"] = BUILTINS["add_left_argument"]
        with self.assertRaises(ValueError):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertIn(result["aliases"]["argument_value"], result["nodes"])
        inspected = next(item for item in inspect_function(self.path, self.base)["functions"]
                         if item["node_id"] == self.base + 20)["value_constructs"]
        argument = next(item for item in inspected if item["node_id"] == result["aliases"]["argument_value"])
        self.assertEqual(argument["kind"], K.ARGUMENT_VALUE)
        self.assertEqual(argument["reference_ids"], [result["aliases"]["parameter"]])
        _, executable = build(self.path, "argument-reference", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "100\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_local_builder_supports_forward_aliases_and_semantic_rollback(self):
        operations = [
            {"op": "intention", "node": "declaration", "value": "Initialize the operand."},
            {"op": "shift_edges", "source": self.base + 25, "start": 0, "delta": 1},
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "local_value", "kind": 1, "position": 1},
            {"op": "local", "as": "local", "value_as": "local_value", "type": BUILTINS["int64_type"],
             "initial": "initial", "block": self.base + 25, "position": 0,
             "intention": "Keep the replacement operand.", "definition_as": "declaration"},
            {"op": "node", "as": "initial", "kind": int(K.INTEGER_CONSTANT), "value": 80},
        ]
        before = export_json(self.path)
        invalid = [dict(item) for item in operations]
        invalid[-1] = {"op": "node", "as": "initial", "kind": int(K.TEXT_CONSTANT), "value": "wrong"}
        with self.assertRaisesRegex(ValueError, "incompatible initializer") as failure:
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertIn(f"expected type {BUILTINS['int64_type']}, got {BUILTINS['text_type']}",
                      str(failure.exception))
        self.assertEqual(export_json(self.path), before)
        duplicate = [dict(item) for item in operations]
        duplicate[4]["value_as"] = "local"
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(duplicate))
        self.assertEqual(export_json(self.path), before)
        duplicate = [dict(item) for item in operations]
        duplicate[4]["definition_as"] = "local_value"
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(duplicate))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertIn(result["aliases"]["local"], result["nodes"])
        self.assertIn(result["aliases"]["local_value"], result["nodes"])
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT kind, intention FROM raw_nodes WHERE id = ?",
                                                (result["aliases"]["declaration"],)).fetchone(),
                             (K.VARIABLE_DEFINITION, "Initialize the operand."))
        self.assertEqual(len(result["edges"]), 6)
        _, executable = build(self.path, "local-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "100\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_variable_reference_and_assignment_builders(self):
        operations = [
            {"op": "shift_edges", "source": self.base + 25, "start": 0, "delta": 2},
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "answer", "kind": 1, "position": 1},
            {"op": "assign", "as": "update", "variable": "local", "value": "sum",
             "block": self.base + 25, "position": 1},
            {"op": "local_ref", "as": "answer", "variable": "local"},
            {"op": "call", "as": "sum", "function": BUILTINS["add_int64"],
             "arguments": [
                 {"definition": BUILTINS["add_left_argument"], "value": "initial_value"},
                 {"definition": BUILTINS["add_right_argument"], "value": "increment"}]},
            {"op": "local", "as": "local", "value_as": "initial_value", "type": BUILTINS["int64_type"],
             "initial": "initial", "block": self.base + 25, "position": 0},
            {"op": "node", "as": "initial", "kind": int(K.INTEGER_CONSTANT), "value": 10},
            {"op": "node", "as": "increment", "kind": int(K.INTEGER_CONSTANT), "value": 70},
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[4]["variable"] = "increment"
        with self.assertRaisesRegex(ValueError, "not a variable"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[3]["position"] = 0
        with self.assertRaisesRegex(ValueError, "already has an edge"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[4]["variable"] = "missing"
        with self.assertRaisesRegex(ValueError, "Unknown node alias"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[-1] = {"op": "node", "as": "increment", "kind": int(K.TEXT_CONSTANT), "value": "wrong"}
        with self.assertRaisesRegex(ValueError, "incompatible"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        unused_value = [dict(operation) for operation in operations]
        del unused_value[6]["value_as"]
        unused_value[2:2] = [{"op": "local_ref", "as": "initial_value", "variable": "local"}]
        preview = apply_batch(self.path, self.batch(unused_value, profile="executable", semantic=True),
                              preview=True)
        self.assertIn(preview["aliases"]["local"], preview["nodes"])
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertIn(result["aliases"]["answer"], result["nodes"])
        self.assertIn(result["aliases"]["update"], result["nodes"])
        _, executable = build(self.path, "variable-builders", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "100\n")
        aliases = result["aliases"]
        values = next(item for item in inspect_function(self.path, self.base)["functions"]
                      if item["node_id"] == self.base + 20)["value_constructs"]
        self.assertEqual([item["node_id"] for item in values], sorted(item["node_id"] for item in values))
        values = {item["node_id"]: item for item in values}
        self.assertEqual(values[aliases["local"]]["reference_ids"], [BUILTINS["int64_type"]])
        self.assertEqual(values[aliases["update"]]["reference_ids"], [aliases["local"]])
        self.assertEqual(values[aliases["update"]]["contained_ids"], [aliases["sum"]])
        self.assertEqual(values[aliases["answer"]]["reference_ids"], [aliases["local"]])
        declarations = [item for item in values.values() if item["kind"] == K.VARIABLE_DEFINITION]
        self.assertEqual(len(declarations), 1)
        self.assertEqual(declarations[0]["contained_ids"], [aliases["local"], aliases["initial"]])

        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE raw_nodes SET activated = 0 WHERE id = ?", (aliases["update"],))
            connection.execute(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                (-123, aliases["update"], aliases["initial"], 2, 0))
        values = next(item for item in inspect_function(self.path, self.base)["functions"]
                      if item["node_id"] == self.base + 20)["value_constructs"]
        draft = next(item for item in values if item["node_id"] == aliases["update"])
        self.assertEqual(draft["activated"], 0)
        self.assertEqual(draft["reference_ids"], [aliases["initial"], aliases["local"]])
        self.assertEqual(draft["edges"][0],
                         {"edge_id": -123, "target_id": aliases["initial"], "kind": 2, "position": 0})

    @unittest.skipUnless(CC, "C compiler required")
    def test_control_flow_builders_create_scoped_ghosts_and_forward_aliases(self):
        definitions = ("if_condition_argument", "if_then_argument", "if_else_argument",
                       "while_condition_argument", "while_body_argument", "while_break_argument",
                       "while_continue_argument", "scoped_body_argument", "scoped_finally_argument")
        operations = [
            {"op": "shift_edges", "source": self.base + 25, "start": 0, "delta": 3},
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "edge", "source": self.base + 17, "target": "answer", "kind": 1, "position": 1},
            {"op": "while", "as": "loop", "condition": "initial_value", "body": "loop_body",
             "break_as": "stop", "continue_as": "again", "block": self.base + 25, "position": 1,
             "arguments_as": "loop_args", "condition_argument_as": "loop_condition",
             "body_argument_as": "loop_body_argument", "break_argument_as": "loop_break",
             "continue_argument_as": "loop_continue"},
            {"op": "if", "as": "branch", "condition": "initial_value", "then": "then", "else": "else",
             "block": self.base + 25, "position": 2},
            {"op": "call", "as": "break_call", "function": "stop", "arguments": [],
             "block": "stop_body", "position": 0},
            {"op": "assign", "as": "loop_update", "variable": "local", "value": "zero",
             "block": "finally_body", "position": 0},
            {"op": "assign", "as": "then_update", "variable": "local", "value": "zero",
             "block": "then", "position": 0},
            {"op": "assign", "as": "else_update", "variable": "local", "value": "eighty",
             "block": "else", "position": 0},
            {"op": "local_ref", "as": "answer", "variable": "local"},
            {"op": "local", "as": "local", "value_as": "initial_value", "type": BUILTINS["int64_type"],
             "initial": "yes", "block": self.base + 25, "position": 0},
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "yes", "kind": int(K.INTEGER_CONSTANT), "value": 1},
            {"op": "node", "as": "eighty", "kind": int(K.INTEGER_CONSTANT), "value": 80},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)}
              for name in ("loop_body", "then", "else", "stop_body", "again_body", "inner_body", "finally_body")),
            {"op": "cleanup", "as": "scope", "body": "inner_body", "finally": "finally_body",
             "block": "loop_body", "position": 0, "arguments_as": "scope_args",
             "body_argument_as": "scope_body", "finally_argument_as": "scope_finally"},
            {"op": "if", "as": "loop_branch", "condition": "zero", "then": "stop_body", "else": "again_body",
             "block": "inner_body", "position": 0, "arguments_as": "branch_args",
             "condition_argument_as": "branch_condition", "then_argument_as": "branch_then",
             "else_argument_as": "branch_else"},
            {"op": "call", "as": "continue_call", "function": "again", "arguments": [],
             "block": "again_body", "position": 0},
            *({"op": "node", "id": BUILTINS[name], "kind": int(K.BUILTIN_FUNCTION)}
              for name in ("if_then_else", "while_loop", "scoped_cleanup")),
            *({"op": "node", "id": BUILTINS[name], "kind": int(K.ARGUMENT_DEFINITION)}
              for name in definitions),
        ]
        before = export_json(self.path)
        invalid = [dict(operation) for operation in operations]
        invalid[3]["continue_as"] = "stop"
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[3]["break_argument_as"] = "again"
        with self.assertRaisesRegex(ValueError, "aliases"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        scope = next(item for item in invalid if item["op"] == "cleanup")
        scope["finally"] = "yes"
        with self.assertRaisesRegex(ValueError, "not a block"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[4]["then"] = "yes"
        with self.assertRaisesRegex(ValueError, "not a block"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[4]["condition"] = "wrong_condition"
        invalid.append({"op": "node", "as": "wrong_condition", "kind": int(K.TEXT_CONSTANT), "value": "wrong"})
        with self.assertRaisesRegex(ValueError, "condition must be int64"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[5]["block"], invalid[5]["position"] = "then", 1
        with self.assertRaisesRegex(ValueError, "out of scope"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[5]["block"], invalid[5]["position"] = "finally_body", 1
        with self.assertRaisesRegex(ValueError, "cleanup block"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [operation for operation in operations if operation.get("id") != BUILTINS["while_loop"]]
        with self.assertRaisesRegex(ValueError, "not the control-flow built-in"):
            apply_batch(self.path, self.batch(invalid))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertNotEqual(result["aliases"]["stop"], result["aliases"]["again"])
        inspected = next(item for item in inspect_function(self.path, self.base)["functions"]
                         if item["node_id"] == self.base + 20)
        body_ghosts = {item["node_id"] for item in inspected["ghosts"] if item["scope"] == "body"}
        self.assertTrue({result["aliases"]["stop"], result["aliases"]["again"]} <= body_ghosts)
        _, executable = build(self.path, "control-builders", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True, timeout=10).stdout, "100\n")
        with closing(sqlite3.connect(self.path)) as connection:
            for arguments, aliases in (
                ("loop_args", ("loop_condition", "loop_body_argument", "loop_break", "loop_continue")),
                ("scope_args", ("scope_body", "scope_finally")),
                ("branch_args", ("branch_condition", "branch_then", "branch_else")),
            ):
                ids = connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1 ORDER BY position",
                    (result["aliases"][arguments],)).fetchall()
                self.assertEqual([row[0] for row in ids], [result["aliases"][alias] for alias in aliases])
            branch_argument = result["aliases"]["branch_condition"]
            old_edge = connection.execute(
                "SELECT id FROM edges WHERE source_id = ? AND kind = 1", (branch_argument,)).fetchone()[0]
        apply_batch(self.path, self.batch([
            {"op": "remove_edge", "id": old_edge},
            {"op": "edge", "source": branch_argument, "target": result["aliases"]["yes"],
             "kind": 1, "position": 1},
        ], profile="executable", semantic=True))
        _, executable = build(self.path, "control-builders-break", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True, timeout=10).stdout, "100\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_for_builder_supports_forward_aliases_and_semantic_checks(self):
        definitions = ("for_before_argument", "for_after_argument", "for_condition_argument",
                       "for_body_argument", "for_break_argument", "for_continue_argument")
        operations = [
            {"op": "shift_edges", "source": self.base + 25, "start": 0, "delta": 1},
            {"op": "for", "as": "loop", "before": "before", "after": "after",
             "condition": "zero", "body": "body", "break_as": "stop", "continue_as": "again",
             "block": self.base + 25, "position": 0, "arguments_as": "args",
             "before_argument_as": "before_arg", "after_argument_as": "after_arg",
             "condition_argument_as": "condition_arg", "body_argument_as": "body_arg",
             "break_argument_as": "break_arg", "continue_argument_as": "continue_arg"},
            {"op": "call", "as": "break_call", "function": "stop", "arguments": [],
             "block": "body", "position": 0},
            *({"op": "node", "as": name, "kind": int(K.BLOCK)} for name in ("before", "after", "body")),
            {"op": "node", "as": "zero", "kind": int(K.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "id": BUILTINS["for_loop"], "kind": int(K.BUILTIN_FUNCTION)},
            *({"op": "node", "id": BUILTINS[name], "kind": int(K.ARGUMENT_DEFINITION)}
              for name in definitions),
        ]
        before = export_json(self.path)
        for field, value, error in (("continue_as", "stop", "aliases"),
                                    ("before", "zero", "not a block"),
                                    ("after", "zero", "not a block")):
            invalid = [dict(operation) for operation in operations]
            invalid[1][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, error):
                apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
            self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[2]["block"] = "after"
        with self.assertRaisesRegex(ValueError, "out of scope"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        invalid = [dict(operation) for operation in operations]
        invalid[1]["condition"] = "text"
        invalid.append({"op": "node", "as": "text", "kind": int(K.TEXT_CONSTANT), "value": "wrong"})
        with self.assertRaisesRegex(ValueError, "condition must be int64"):
            apply_batch(self.path, self.batch(invalid, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertNotEqual(result["aliases"]["stop"], result["aliases"]["again"])
        with closing(sqlite3.connect(self.path)) as connection:
            ids = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1 ORDER BY position",
                (result["aliases"]["args"],)).fetchall()
        self.assertEqual([row[0] for row in ids],
                         [result["aliases"][alias] for alias in
                          ("before_arg", "after_arg", "condition_arg", "body_arg", "break_arg", "continue_arg")])
        _, executable = build(self.path, "for-builder", cc=CC, output_root=self.root / "build")
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True, timeout=10).stdout, "42\n")

    def test_shift_edges_preserves_order_and_rolls_back_overflow(self):
        source = self.base + 15
        result = apply_batch(self.path, self.batch([
            {"op": "shift_edges", "source": source, "start": 1, "delta": 10}
        ], profile="executable", semantic=True))
        self.assertEqual(result["shifts"], [{"source": source, "count": 1}])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            positions = [row[0] for row in connection.execute(
                "SELECT position FROM edges WHERE source_id = ? ORDER BY position", (source,))]
            self.assertEqual(positions, [0, 11])
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND position = 11",
                               (2**63 - 1, source))
        original = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "overflow"):
            apply_batch(self.path, self.batch([
                {"op": "node", "as": "new", "kind": int(K.INTEGER_CONSTANT), "value": 4},
                {"op": "shift_edges", "source": source, "start": 1, "delta": 1},
            ]))
        self.assertEqual(export_json(self.path), original)
        for operation in (
            {"op": "shift_edges", "source": source, "start": 0, "delta": 0},
            {"op": "shift_edges", "source": 123456789, "start": 0, "delta": 1},
        ):
            with self.assertRaises(ValueError):
                apply_batch(self.path, self.batch([operation]))
            self.assertEqual(export_json(self.path), original)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = 0 WHERE source_id = ?", (source,))
        original = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "tied"):
            apply_batch(self.path, self.batch([
                {"op": "shift_edges", "source": source, "start": 1, "delta": 1}
            ]))
        self.assertEqual(export_json(self.path), original)

    def test_shift_edges_backward_checks_collisions_and_signed_boundaries(self):
        source = self.base + 15
        apply_batch(self.path, self.batch([
            {"op": "shift_edges", "source": source, "start": 1, "delta": 10},
            {"op": "shift_edges", "source": source, "start": 11, "delta": -4},
        ], profile="executable", semantic=True))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual([row[0] for row in connection.execute(
                "SELECT position FROM edges WHERE source_id = ? ORDER BY position", (source,))], [0, 7])
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "collides"):
            apply_batch(self.path, self.batch([
                {"op": "node", "as": "temporary", "kind": int(K.INTEGER_CONSTANT), "value": 1},
                {"op": "shift_edges", "source": source, "start": 7, "delta": -7},
            ]))
        self.assertEqual(export_json(self.path), before)
        result = apply_batch(self.path, self.batch([
            {"op": "shift_edges", "source": source, "start": 0, "delta": -(2**63)},
        ], profile="executable", semantic=True))
        self.assertEqual(result["shifts"], [{"source": source, "count": 2}])
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual([row[0] for row in connection.execute(
                "SELECT position FROM edges WHERE source_id = ? ORDER BY position", (source,))],
                [-(2**63), -(2**63) + 7])
        before = export_json(self.path)
        with self.assertRaisesRegex(ValueError, "overflow"):
            apply_batch(self.path, self.batch([
                {"op": "shift_edges", "source": source, "start": -(2**63), "delta": -1},
            ]))
        self.assertEqual(export_json(self.path), before)

    def test_structural_semantic_and_duplicate_failures_roll_back_everything(self):
        original = export_json(self.path)
        for operations, error in (
            ([{"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 9},
              {"op": "edge", "source": "a", "target": 9876543, "kind": 1, "position": 0}],
             "missing target"),
            ([{"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 9},
              {"op": "edge", "source": "a", "target": "a", "kind": 1, "position": 0}],
             "Containment cycle"),
            ([{"op": "node", "as": "a", "kind": int(K.INTEGER_CONSTANT), "value": 9},
              {"op": "edge", "source": self.base, "target": "a", "kind": 1, "position": 0}],
             "already has an edge"),
            ([{"op": "node", "id": BUILTINS["add_int64"], "kind": int(K.INTEGER_CONSTANT)}],
             "reserved ID"),
        ):
            with self.subTest(error=error):
                with self.assertRaisesRegex(ValueError, error):
                    apply_batch(self.path, self.batch(operations))
                self.assertEqual(export_json(self.path), original)
        operations = [
            {"op": "remove_edge", "id": self.right_edge()},
            {"op": "node", "as": "wrong", "kind": int(K.TEXT_CONSTANT), "value": "not an integer"},
            {"op": "edge", "source": self.base + 17, "target": "wrong", "kind": 1, "position": 1},
        ]
        with self.assertRaisesRegex(ValueError, "incompatible type"):
            apply_batch(self.path, self.batch(operations, profile="executable", semantic=True))
        self.assertEqual(export_json(self.path), original)

    def test_cli_batch_and_inspection_are_machine_readable(self):
        document = self.batch([{"op": "constant", "node": self.base + 19, "value": 30}],
                              profile="executable", semantic=True)
        run = subprocess.run([sys.executable, "-m", "gubid", "graph-apply", str(self.path), "-"],
                             input=json.dumps(document), capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertEqual(json.loads(run.stdout)["format"], "gubid-graph-batch-result")
        run = subprocess.run([sys.executable, "-m", "gubid", "function-inspect",
                              str(self.path), str(self.base)], capture_output=True, text=True,
                             cwd=ROOT, check=True)
        result = json.loads(run.stdout)
        self.assertEqual(result["root_node_id"], self.base)
        self.assertTrue(any(call["argument_lists"] for function in result["functions"]
                            for call in function["calls"]))
        document = self.batch([{"op": "activation", "node": self.base, "value": 0}])
        subprocess.run([sys.executable, "-m", "gubid", "graph-apply", str(self.path), "-"],
                       input=json.dumps(document), capture_output=True, text=True, cwd=ROOT, check=True)
        run = subprocess.run([sys.executable, "-m", "gubid", "function-inspect",
                              str(self.path), str(self.base)], capture_output=True, text=True,
                             cwd=ROOT, check=True)
        self.assertEqual(json.loads(run.stdout)["functions"][0]["activated"], 0)


class FunctionShowTests(unittest.TestCase):
    def test_shows_functions_and_imports_as_readable_code_with_node_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            loop, consumer = root / "loop.sqlite", root / "consumer.sqlite"
            create_control_example(loop)
            create_consumer_example(consumer)

            text = show_functions(loop)
            self.assertRegex(text, r"let v\d+: int64 = 0 ")
            self.assertRegex(text, r"\n    while less\(v\d+, 4\):  \[\d+\]\n        v\d+ = add\(v\d+, 1\)")
            self.assertRegex(show_functions(loop, show_ids=True), r"add\(v\d+@\d+, 1@\d+\)@\d+")
            self.assertRegex(show_functions(consumer), r"L\d+:\d+ \(import, node \d+\)")

            result = subprocess.run(
                [sys.executable, "-m", "gubid", "function-show", str(loop), str(RESERVED_NODE_ID_MAX + 1)],
                cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, text)
            with self.assertRaisesRegex(ValueError, "export"):
                show_functions(loop, export_ids=[99])


if __name__ == "__main__":
    unittest.main()
