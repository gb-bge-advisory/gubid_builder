from contextlib import closing
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gubid.database import (GraphReadSnapshot, SCHEMA_VERSION, graph_edges_page, incoming_edges, initialize, migrate,
                            outgoing_edges, validate)
from gubid.interchange import export_json, import_json
from gubid.spec import NodeKind


V1_SCHEMA = """
CREATE TABLE metadata (singleton INTEGER PRIMARY KEY, entry_function_id INTEGER);
CREATE TABLE public_functions (node_id INTEGER PRIMARY KEY);
CREATE TABLE raw_nodes (
    id INTEGER PRIMARY KEY, kind INTEGER NOT NULL,
    parent_id INTEGER NOT NULL DEFAULT 0, sibling_order INTEGER NOT NULL DEFAULT 0,
    intention TEXT NOT NULL DEFAULT '', activated INTEGER NOT NULL DEFAULT 1
);
INSERT INTO metadata VALUES (1, 1);
INSERT INTO public_functions VALUES (1);
INSERT INTO raw_nodes VALUES (1, 10, 0, 7, 'root', 1);
INSERT INTO raw_nodes VALUES (2, 20, 1, -3, 'child', 0);
INSERT INTO raw_nodes VALUES (3, 30, 42, 4, 'orphan', 1);
PRAGMA user_version = 1;
"""


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "code database.sqlite"
        initialize(self.path)

    def test_graph_supports_shared_children_ordered_edges_and_reference_cycles(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO raw_nodes (id, kind) VALUES (?, 10)",
                [(1,), (2,), (3,), (4,)],
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(0, 1, 1, 0), (1, 2, 1, 5), (1, 3, 1, 1),
                 (2, 4, 1, 10), (3, 4, 1, -5), (4, 1, 2, 2)],
            )
            connection.execute("UPDATE metadata SET entry_function_id = 1")
            connection.execute("INSERT INTO public_functions (node_id) VALUES (1)")
        self.assertEqual(validate(self.path), [])
        self.assertEqual(
            [(edge["target_id"], edge["position"]) for edge in outgoing_edges(self.path, 1)],
            [(3, 1), (2, 5)],
        )

    def test_dangling_edges_and_containment_cycles(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO raw_nodes (id, kind) VALUES (?, 1)", [(1,), (2,), (3,)]
            )
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind) VALUES (?, ?, ?, ?)",
                [(1, 1, 2, 1), (2, 2, 1, 1), (3, 3, 3, 1),
                 (4, 99, 1, 1), (5, 1, 88, 2)],
            )
            connection.execute("UPDATE metadata SET entry_function_id = 77")
            connection.execute("INSERT INTO public_functions (node_id) VALUES (66)")
        self.assertEqual(
            validate(self.path),
            ["Entry function 77 does not exist", "Public function 66 does not exist",
             "Edge 4 has missing source 99", "Edge 5 has missing target 88",
             "Containment cycle involving nodes: 1, 2",
             "Containment cycle involving nodes: 3"],
        )

    def test_ordered_filtered_and_bounded_edge_queries(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, 1)", [(1,), (2,), (3,)])
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                [(-(2**63), 0, 3, 1, 2), (-1, 1, 3, 1, 1), (0, 1, 2, 2, 0),
                 (2, 1, 3, 2, 1), (2**63 - 1, 2, 3, 1, -3)])
        self.assertEqual([edge["id"] for edge in outgoing_edges(self.path, 1)], [0, -1, 2])
        self.assertEqual([edge["id"] for edge in outgoing_edges(self.path, 1, kind=2)], [0, 2])
        self.assertEqual([edge["id"] for edge in incoming_edges(self.path, 3)],
                         [-(2**63), -1, 2, 2**63 - 1])
        self.assertEqual([edge["id"] for edge in incoming_edges(self.path, 3, kind=1, max_edges=3)],
                         [-(2**63), -1, 2**63 - 1])
        self.assertEqual(outgoing_edges(self.path, 0, kind=2, max_edges=0), [])
        for query, node, options in (
            (incoming_edges, 3, {"max_edges": 3}), (outgoing_edges, 1, {"max_edges": 0}),
            (incoming_edges, 0, {}), (incoming_edges, 99, {}), (outgoing_edges, True, {}),
            (outgoing_edges, 1, {"kind": True}), (outgoing_edges, 1, {"max_edges": -1}),
            (outgoing_edges, 1, {"max_edges": 2**63}),
        ):
            with self.subTest(query=query.__name__, node=node, options=options), self.assertRaises(ValueError):
                query(self.path, node, **options)
        command = [sys.executable, "-m", "gubid", "edges", str(self.path), "3",
                   "--direction", "incoming", "--kind", "1", "--max-edges", "3"]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), incoming_edges(self.path, 3, kind=1, max_edges=3))
        result = subprocess.run(command[:-1] + ["2"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

        for node, incoming, kind, expected in (
            (1, False, None, [0, -1, 2]), (3, True, None, [-(2**63), -1, 2, 2**63 - 1]),
            (3, True, 1, [-(2**63), -1, 2**63 - 1]), (0, False, 2, []),
        ):
            cursor, found = None, []
            while True:
                page, cursor = graph_edges_page(self.path, node, incoming=incoming, kind=kind,
                                                 max_results=1, cursor=cursor)
                found.extend(edge["id"] for edge in page)
                if cursor is None:
                    break
            self.assertEqual(found, expected)
        for options in ({"max_results": 0}, {"max_results": True}, {"max_results": 2**63 - 1},
                        {"max_results": 1, "cursor": [0]},
                        {"max_results": 1, "cursor": [0, True]},
                        {"max_results": 1, "incoming": True, "cursor": [-1, 0, 0]}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                graph_edges_page(self.path, 1, **options)
        with self.assertRaisesRegex(ValueError, "does not exist"):
            graph_edges_page(self.path, 99, max_results=1)
        command = [sys.executable, "-m", "gubid", "edges", str(self.path), "1",
                   "--page", "--max-edges", "1"]
        first = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(([item["id"] for item in first["edges"]], first["next_cursor"]), ([0], [1, -1]))
        second = json.loads(subprocess.run(command + ["--cursor", "1", "-1"],
                                           capture_output=True, text=True, check=True).stdout)
        self.assertEqual(([item["id"] for item in second["edges"]], second["next_cursor"]), ([-1], [1, 2]))
        bad = subprocess.run(command[:-3] + ["--cursor", "1", "2"], capture_output=True, text=True)
        self.assertEqual((bad.returncode, bad.stdout), (2, ""))

    def test_graph_snapshot_pins_node_and_edge_pages_across_concurrent_writes(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, 1, ?)",
                             [(1, "first"), (2, "second"), (3, "third")])
            conn.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, 1, ?, 1, ?)",
                [(1, 2, 1), (2, 3, 2)])
        with GraphReadSnapshot(self.path) as snapshot:
            first_edges, edge_cursor = snapshot.edges_page(1, max_results=1)
            first_nodes, node_cursor = snapshot.nodes_page(max_results=2)
            self.assertEqual(([item["id"] for item in first_edges], edge_cursor), ([1], (2, 2)))
            self.assertEqual(([item["id"] for item in first_nodes], node_cursor), ([1, 2], 3))
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (4, 1, 'fourth')")
                conn.execute("DELETE FROM edges WHERE id = 2")
                conn.execute("INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (3, 1, 4, 1, 3)")
            old_edges, next_edge = snapshot.edges_page(1, max_results=1, cursor=edge_cursor)
            old_nodes, next_node = snapshot.nodes_page(lower=node_cursor, max_results=2)
            self.assertEqual(([item["id"] for item in old_edges], next_edge), ([2], None))
            self.assertEqual(([item["id"] for item in old_nodes], next_node), ([3], None))
            self.assertEqual(snapshot.nodes_page(intention="third", max_results=1)[0][0]["id"], 3)
            new_edges, _ = graph_edges_page(self.path, 1, max_results=2, cursor=edge_cursor)
            self.assertEqual([item["id"] for item in new_edges], [3])
        snapshot.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            snapshot.edges_page(1, max_results=1)
        with self.assertRaisesRegex(RuntimeError, "closed"):
            snapshot.nodes_page(max_results=1)
        with self.assertRaisesRegex(RuntimeError, "closed"):
            snapshot.__enter__()
        with GraphReadSnapshot(self.path) as fresh:
            self.assertEqual([item["id"] for item in fresh.nodes_page(lower=3, max_results=2)[0]], [3, 4])
        with GraphReadSnapshot(self.path) as pinned:
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (5, 1, 'fifth')")
            self.assertEqual([item["id"] for item in pinned.nodes_page(lower=4, max_results=2)[0]], [4])
            with self.assertRaises(ValueError):
                pinned.nodes_page(max_results=0)
            self.assertEqual([item["id"] for item in pinned.nodes_page(lower=4, max_results=2)[0]], [4])

    def test_edge_page_batch_uses_one_snapshot_and_rejects_partial_results(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, 1)", [(1,), (2,), (3,)])
            conn.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                [(-1, 0, 3, 1, 0), (0, 1, 3, 2, 0), (2, 1, 2, 1, 0)])
        document = {"format": "gubid-edge-page-requests", "version": 1, "requests": [
            {"node_id": 1, "max_results": 1, "max_scanned_edges": 2},
            {"node_id": 3, "direction": "incoming", "kind": 1, "max_results": 3},
            {"node_id": 1, "max_results": 1, "cursor": [0, 2]},
        ]}
        command = [sys.executable, "-m", "gubid", "edges-batch", str(self.path), "-",
                   "--max-requests", "3", "--max-total-results", "5"]
        result = subprocess.run(command, input=json.dumps(document), capture_output=True, text=True, check=True)
        pages = json.loads(result.stdout)["pages"]
        self.assertEqual([([edge["id"] for edge in page["edges"]], page["next_cursor"]) for page in pages],
                         [([0], [0, 2]), ([-1], None), ([2], None)])
        single = [sys.executable, "-m", "gubid", "edges", str(self.path), "1",
                  "--page", "--max-edges", "1", "--kind", "1", "--max-scanned-edges"]
        success = subprocess.run([*single, "2"], capture_output=True, text=True, check=True)
        self.assertEqual([edge["id"] for edge in json.loads(success.stdout)["edges"]], [2])
        failed = subprocess.run([*single, "1"], capture_output=True, text=True)
        self.assertEqual((failed.returncode, failed.stdout), (2, ""))
        failed = subprocess.run([sys.executable, "-m", "gubid", "edges", str(self.path),
                                 "1", "--max-scanned-edges", "2"], capture_output=True, text=True)
        self.assertEqual((failed.returncode, failed.stdout), (2, ""))
        bad_documents = [
            {**document, "requests": [*document["requests"], {"node_id": 1, "max_results": 1}]},
            {**document, "requests": [{"node_id": 1, "max_results": True}]},
            {**document, "requests": [{"node_id": 1, "max_results": 1, "cursor": [0]}]},
            {**document, "requests": [{"node_id": 1, "max_results": 6}]},
            {**document, "requests": [{"node_id": 1, "max_results": 1, "max_scanned_edges": True}]},
            {**document, "requests": [document["requests"][0],
                                       {"node_id": 1, "kind": 1, "max_results": 1, "max_scanned_edges": 1}]},
            {**document, "requests": [*document["requests"][:1], {"node_id": 99, "max_results": 1}]},
        ]
        for bad in bad_documents:
            with self.subTest(document=bad):
                result = subprocess.run(command, input=json.dumps(bad), capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertTrue(result.stderr)

    def test_mixed_graph_query_batch_preserves_order_and_is_atomic_on_error(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, ?, ?)",
                             [(1, 1, "alpha", 1), (2, 1, "beta", 0), (3, 1, "alphabet", 1)])
            conn.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                [(-1, 0, 3, 1, 0), (0, 1, 3, 2, 0)])
        document = {"format": "gubid-graph-query-requests", "version": 1, "requests": [
            {"type": "nodes", "intention": "alpha", "max_results": 1, "max_scanned_nodes": 3},
            {"type": "edges", "node_id": 3, "direction": "incoming", "max_results": 2,
             "max_scanned_edges": 2},
            {"type": "nodes", "lower": 2, "activated": 0, "max_results": 1},
        ]}
        command = [sys.executable, "-m", "gubid", "graph-query-batch", str(self.path), "-",
                   "--max-requests", "3", "--max-total-results", "4"]
        result = subprocess.run(command, input=json.dumps(document), capture_output=True, text=True, check=True)
        pages = json.loads(result.stdout)["pages"]
        self.assertEqual(([item["id"] for item in pages[0]["nodes"]], pages[0]["next_lower"]), ([1], 3))
        self.assertEqual([item["id"] for item in pages[1]["edges"]], [-1, 0])
        self.assertEqual([item["id"] for item in pages[2]["nodes"]], [2])
        for bad in (
            {**document, "requests": [{"type": "unknown", "max_results": 1}]},
            {**document, "requests": [{"type": "nodes", "max_results": 1, "cursor": [0]}]},
            {**document, "requests": [{"type": "nodes", "max_results": True}]},
            {**document, "requests": [{"type": "nodes", "intention": "alpha", "max_results": 1,
                                        "max_scanned_nodes": 2}]},
            {**document, "requests": [{"type": "nodes", "max_results": 1, "max_scanned_nodes": -1}]},
            {**document, "requests": [{"type": "nodes", "max_results": 5}]},
            {**document, "requests": [document["requests"][0],
                                       {"type": "edges", "node_id": 3, "direction": "incoming",
                                        "max_results": 1, "max_scanned_edges": 1}]},
            {**document, "requests": [document["requests"][0], {"type": "edges", "node_id": 99,
                                                                "max_results": 1}]},
        ):
            with self.subTest(document=bad):
                result = subprocess.run(command, input=json.dumps(bad), capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertTrue(result.stderr)

    def test_graph_query_batch_continues_pages_without_restarting(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, ?, ?)",
                             [(1, 1, "alpha", 1), (2, 1, "beta", 0), (3, 1, "alphabet", 1)])
            conn.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                [(-1, 0, 3, 1, 0), (0, 1, 3, 2, 0)])
        node = {"type": "nodes", "intention": "alpha", "max_results": 1}
        edge = {"type": "edges", "node_id": 3, "direction": "incoming", "max_results": 1}
        requests = [node, node | {"continue_from": 0}, node | {"continue_from": 1},
                    edge, edge | {"continue_from": 3}, edge | {"continue_from": 4}]
        document = {"format": "gubid-graph-query-requests", "version": 1, "requests": requests}
        command = [sys.executable, "-m", "gubid", "graph-query-batch", str(self.path), "-",
                   "--max-requests", "6", "--max-total-results", "6"]
        result = subprocess.run(command, input=json.dumps(document), capture_output=True, text=True, check=True)
        pages = json.loads(result.stdout)["pages"]
        self.assertEqual([[row["id"] for row in page["nodes"]] for page in pages[:3]], [[1], [3], []])
        self.assertEqual([[row["id"] for row in page["edges"]] for page in pages[3:]], [[-1], [0], []])
        self.assertEqual(pages[1]["lower"], pages[0]["next_lower"])
        self.assertEqual(pages[4]["cursor"], pages[3]["next_cursor"])
        for bad in (node | {"continue_from": 1}, node | {"continue_from": True},
                    node | {"continue_from": 0, "lower": 1},
                    node | {"continue_from": 0, "intention": "beta"},
                    edge | {"continue_from": 0}):
            with self.subTest(bad=bad):
                result = subprocess.run(command, input=json.dumps(document | {"requests": [node, bad]}),
                                        capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
        for bad in (edge | {"continue_from": 0, "direction": "outgoing"},
                    edge | {"continue_from": 0, "node_id": 1},
                    edge | {"continue_from": 0, "cursor": [0, 0, 0]}):
            with self.subTest(bad=bad):
                result = subprocess.run(command, input=json.dumps(document | {"requests": [edge, bad]}),
                                        capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_profiles_only_require_entry_for_executables(self):
        self.assertEqual(validate(self.path, "draft"), [])
        self.assertEqual(validate(self.path, "library"), [])
        self.assertEqual(validate(self.path, "executable"), ["Executable requires an entry function"])
        with self.assertRaises(ValueError):
            validate(self.path, "unknown")

    def test_constant_must_reference_an_existing_node(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO integer_constants VALUES (55, -123)")
        self.assertEqual(validate(self.path), ["Integer constant references missing node 55"])

    def test_text_constants_round_trip_and_missing_node(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (10, 18))
            connection.execute("INSERT INTO text_constants VALUES (?, ?)", (10, "é\0🌍"))
            connection.execute("INSERT INTO text_constants VALUES (?, ?)", (11, "draft"))
        self.assertEqual(validate(self.path), ["Text constant references missing node 11"])
        snapshot = export_json(self.path)
        copy = self.path.parent / "text-copy.sqlite"
        import_json(copy, snapshot)
        self.assertEqual(export_json(copy), snapshot)

    def test_bytes_constants_round_trip_and_validation(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (10, int(NodeKind.BYTES_CONSTANT)))
            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (10, b"\x00\x80\xff"))
            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (11, b""))
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO bytes_constants VALUES (12, 'not a blob')")
        self.assertEqual(validate(self.path), ["Bytes constant references missing node 11"])
        snapshot = export_json(self.path)
        document = json.loads(snapshot)
        self.assertEqual(document["bytes_constants"], [{"node_id": 10, "value": "0080ff"},
                                                        {"node_id": 11, "value": ""}])
        copy = self.path.parent / "bytes-copy.sqlite"
        document["bytes_constants"][0]["value"] = "0080FF"
        import_json(copy, json.dumps(document))
        self.assertEqual(export_json(copy), snapshot)
        for invalid in ("0", "00 ff", "zz", 123):
            document["bytes_constants"][0]["value"] = invalid
            destination = self.path.parent / f"bad-bytes-{invalid!s}.sqlite"
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                import_json(destination, json.dumps(document))
            self.assertFalse(destination.exists())

    def test_schema_six_migration_and_interchange_preserve_data(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 7")
            connection.execute("INSERT INTO text_constants VALUES (10, 'text')")
        document = json.loads(export_json(self.path))
        document["schema_version"] = 6
        del document["bytes_constants"]
        copy = self.path.parent / "v6-copy.sqlite"
        import_json(copy, json.dumps(document))
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("DROP TABLE bytes_constants")
            connection.execute("PRAGMA user_version = 6")
        self.assertTrue(migrate(self.path))
        self.assertEqual(export_json(self.path), export_json(copy))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute("SELECT language_version FROM metadata").fetchone(), (7,))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM bytes_constants").fetchone(), (0,))

    def test_schema_five_migration_preserves_import_origin(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO library_imports VALUES (1000000, 1, 2, 1, 1)"
            )
            connection.execute("DROP TABLE text_constants")
            connection.execute("DROP TABLE bytes_constants")
            connection.execute("PRAGMA user_version = 5")
        self.assertTrue(migrate(self.path))
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(connection.execute(
                "SELECT source, bundle_version FROM library_imports"
            ).fetchone(), (1, 1))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM text_constants").fetchone()[0], 0)

    def test_long_containment_graph_does_not_recurse(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO raw_nodes (id, kind) VALUES (?, 1)",
                [(i,) for i in range(1, 1501)],
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind) VALUES (?, ?, 1)",
                [(i, i + 1) for i in range(1, 1500)],
            )
        self.assertEqual(validate(self.path), [])

    def test_migration_preserves_nodes_order_metadata_and_invalid_links(self):
        path = self.path.parent / "version1.sqlite"
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.executescript(V1_SCHEMA)
        self.assertTrue(migrate(path))
        self.assertFalse(migrate(path))
        with closing(sqlite3.connect(path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(
                connection.execute("SELECT * FROM raw_nodes ORDER BY id").fetchall(),
                [(1, 10, "root", 1), (2, 20, "child", 0), (3, 30, "orphan", 1)],
            )
            self.assertEqual(connection.execute("SELECT * FROM metadata").fetchall(), [(1, 1, None, None)])
            self.assertEqual(connection.execute("SELECT * FROM public_functions").fetchall(), [(1, None)])
        self.assertEqual(outgoing_edges(path, 0)[0]["position"], 7)
        self.assertEqual(outgoing_edges(path, 1)[0]["position"], -3)
        self.assertEqual(validate(path), ["Edge 3 has missing source 42"])

    def test_migration_rejects_custom_schema_without_modifying_database(self):
        path = self.path.parent / "custom.sqlite"
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.executescript(V1_SCHEMA)
            connection.execute("CREATE VIEW custom_view AS SELECT id FROM raw_nodes")
        with self.assertRaisesRegex(ValueError, "custom_view"):
            migrate(path)
        with closing(sqlite3.connect(path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM custom_view").fetchone()[0], 3)

    def test_migration_rolls_back_after_data_constraint_failure(self):
        path = self.path.parent / "invalid-v1.sqlite"
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.executescript(V1_SCHEMA)
            connection.execute("UPDATE raw_nodes SET activated = 9 WHERE id = 2")
        with self.assertRaises(sqlite3.IntegrityError):
            migrate(path)
        with closing(sqlite3.connect(path)) as connection:
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(
                connection.execute("SELECT parent_id, activated FROM raw_nodes WHERE id = 2").fetchone(),
                (1, 9),
            )
            self.assertIsNone(connection.execute(
                "SELECT name FROM sqlite_master WHERE name = 'edges'"
            ).fetchone())

    def test_migration_from_v2_preserves_existing_graph(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (10, 4)")
            connection.execute("INSERT INTO edges (source_id, target_id, kind) VALUES (0, 10, 1)")
            connection.execute("DROP TABLE integer_constants")
            connection.execute("DROP TABLE library_imports")
            connection.execute("DROP INDEX public_external_id")
            connection.execute("ALTER TABLE public_functions RENAME TO public_functions_v4")
            connection.execute("CREATE TABLE public_functions (node_id INTEGER PRIMARY KEY)")
            connection.execute("INSERT INTO public_functions SELECT node_id FROM public_functions_v4")
            connection.execute("DROP TABLE public_functions_v4")
            connection.execute("ALTER TABLE metadata RENAME TO metadata_v3")
            connection.execute(
                "CREATE TABLE metadata (singleton INTEGER PRIMARY KEY, entry_function_id INTEGER)"
            )
            connection.execute(
                "INSERT INTO metadata SELECT singleton, entry_function_id FROM metadata_v3"
            )
            connection.execute("DROP TABLE metadata_v3")
            connection.execute("DROP TABLE text_constants")
            connection.execute("DROP TABLE bytes_constants")
            connection.execute("PRAGMA user_version = 2")
        self.assertTrue(migrate(self.path))
        self.assertEqual(validate(self.path), [])
        self.assertEqual(outgoing_edges(self.path, 0)[0]["target_id"], 10)
        self.assertEqual(json.loads(export_json(self.path))["integer_constants"], [])

    def test_migration_from_v3_preserves_exports_and_language_version(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (10, 4)")
            connection.execute("INSERT INTO public_functions (node_id) VALUES (10)")
            connection.execute("UPDATE metadata SET language_version = 1")
            connection.execute("DROP TABLE library_imports")
            connection.execute("DROP INDEX public_external_id")
            connection.execute("ALTER TABLE public_functions RENAME TO public_functions_v4")
            connection.execute("CREATE TABLE public_functions (node_id INTEGER PRIMARY KEY)")
            connection.execute("INSERT INTO public_functions SELECT node_id FROM public_functions_v4")
            connection.execute("DROP TABLE public_functions_v4")
            connection.execute("ALTER TABLE metadata RENAME TO metadata_v4")
            connection.execute(
                "CREATE TABLE metadata (singleton INTEGER PRIMARY KEY, "
                "entry_function_id INTEGER, language_version INTEGER)"
            )
            connection.execute(
                "INSERT INTO metadata SELECT singleton, entry_function_id, "
                "language_version FROM metadata_v4"
            )
            connection.execute("DROP TABLE metadata_v4")
            connection.execute("DROP TABLE text_constants")
            connection.execute("DROP TABLE bytes_constants")
            connection.execute("PRAGMA user_version = 3")
        self.assertTrue(migrate(self.path))
        document = json.loads(export_json(self.path))
        self.assertEqual(document["metadata"][0]["language_version"], 1)
        self.assertIsNone(document["metadata"][0]["library_id"])
        self.assertEqual(document["public_functions"], [{"node_id": 10, "external_id": None}])
        self.assertEqual(document["library_imports"], [])

    def test_init_refuses_existing_file_and_reading_missing_file_does_not_create_it(self):
        with self.assertRaises(FileExistsError):
            initialize(self.path)
        missing = self.path.parent / "missing.sqlite"
        for operation in (validate, migrate):
            with self.assertRaises(sqlite3.OperationalError):
                operation(missing)
        self.assertFalse(missing.exists())

    def test_version_and_missing_metadata(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("DELETE FROM metadata")
        self.assertEqual(validate(self.path), ["Missing metadata row"])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA user_version = 8")
        self.assertEqual(validate(self.path), ["Unsupported database schema version: 8"])

    def test_cli_profiles_and_edges(self):
        for args, code, output in (
            (["validate", "--profile", "executable"], 1, "requires an entry"),
            (["validate", "--profile", "library"], 0, "not semantic validation"),
            (["edges", "0"], 0, "[]"),
        ):
            result = subprocess.run(
                [sys.executable, "-m", "gubid", args[0], str(self.path), *args[1:]],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertIn(output, result.stdout + result.stderr)

    def test_interchange_round_trip_is_deterministic_and_preserves_invalid_drafts(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (10, 2, ?, 0)",
                ("é\nintent",),
            )
            connection.execute(
                "INSERT INTO edges (id, source_id, target_id, kind, position) "
                "VALUES (7, 0, 10, 1, -3)"
            )
            connection.execute("UPDATE metadata SET entry_function_id = 99")
        snapshot = export_json(self.path)
        self.assertEqual(export_json(self.path), snapshot)
        copy = self.path.parent / "copy.sqlite"
        import_json(copy, snapshot)
        self.assertEqual(export_json(copy), snapshot)
        self.assertEqual(validate(copy), ["Entry function 99 does not exist"])
        with self.assertRaises(FileExistsError):
            import_json(copy, snapshot)
        self.assertEqual(export_json(copy), snapshot)

    def test_interchange_rejects_bad_rows_without_creating_file(self):
        document = json.loads(export_json(self.path))
        document["raw_nodes"] = [{"id": True, "kind": 1, "intention": "", "activated": 1}]
        target = self.path.parent / "bad.sqlite"
        with self.assertRaises(ValueError):
            import_json(target, json.dumps(document))
        self.assertFalse(target.exists())
        document["raw_nodes"][0]["id"] = 1
        document["raw_nodes"][0]["activated"] = 5
        with self.assertRaises(sqlite3.IntegrityError):
            import_json(target, json.dumps(document))
        self.assertFalse(target.exists())

    def test_import_version2_json_upgrades_without_losing_graph(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (10, 4)")
            connection.execute("INSERT INTO edges (source_id, target_id, kind) VALUES (0, 10, 1)")
        document = json.loads(export_json(self.path))
        document["schema_version"] = 2
        del document["bytes_constants"]
        del document["text_constants"]
        del document["integer_constants"]
        del document["library_imports"]
        for row in document["metadata"]:
            del row["language_version"]
            del row["library_id"]
        copy = self.path.parent / "version2-copy.sqlite"
        import_json(copy, json.dumps(document))
        self.assertEqual(validate(copy), [])
        self.assertEqual(outgoing_edges(copy, 0)[0]["target_id"], 10)
        exported = json.loads(export_json(copy))
        self.assertEqual(exported["integer_constants"], [])
        self.assertIsNone(exported["metadata"][0]["language_version"])

    def test_import_version3_json_preserves_language_and_unmapped_exports(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (10, 4)")
            connection.execute("INSERT INTO public_functions (node_id) VALUES (10)")
            connection.execute("UPDATE metadata SET language_version = 1")
        document = json.loads(export_json(self.path))
        document["schema_version"] = 3
        del document["bytes_constants"]
        del document["text_constants"]
        del document["library_imports"]
        for row in document["metadata"]:
            del row["library_id"]
        for row in document["public_functions"]:
            del row["external_id"]
        copy = self.path.parent / "version3-copy.sqlite"
        import_json(copy, json.dumps(document))
        upgraded = json.loads(export_json(copy))
        self.assertEqual(upgraded["metadata"][0]["language_version"], 1)
        self.assertEqual(upgraded["public_functions"], [{"node_id": 10, "external_id": None}])

    def test_cli_export_and_import(self):
        snapshot = subprocess.run(
            [sys.executable, "-m", "gubid", "export", str(self.path)],
            capture_output=True, text=True, check=True,
        ).stdout
        json_path = self.path.parent / "snapshot.json"
        json_path.write_text(snapshot, encoding="utf-8")
        copy = self.path.parent / "imported.sqlite"
        result = subprocess.run(
            [sys.executable, "-m", "gubid", "import", str(copy), str(json_path)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(export_json(copy), snapshot)


class KnowledgeGraphTests(unittest.TestCase):
    def test_edges_refer_to_existing_unique_nodes_and_sources_exist(self):
        root = Path(__file__).resolve().parents[1]
        graph = json.loads((root / "knowledge/language-graph.json").read_text())
        ids = [node["id"] for node in graph["nodes"]]
        self.assertEqual(len(ids), len(set(ids)))
        for node in graph["nodes"]:
            self.assertTrue((root / node["source"].split("#", 1)[0]).is_file())
        for edge in graph["edges"]:
            self.assertIn(edge["from"], ids)
            self.assertIn(edge["to"], ids)


if __name__ == "__main__":
    unittest.main()
