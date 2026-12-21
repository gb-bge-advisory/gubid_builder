from contextlib import closing
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gubid.database import initialize, validate


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "code database.sqlite"
        initialize(self.path)

    def test_draft_with_out_of_order_nodes_and_metadata(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO raw_nodes (id, kind, parent_id) VALUES (2, 10, 1)"
            )
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 10)")
            connection.execute("UPDATE metadata SET entry_function_id = 1")
            connection.execute("INSERT INTO public_functions VALUES (1)")
        self.assertEqual(validate(self.path), [])

    def test_missing_references_and_cycles_are_reported(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany(
                "INSERT INTO raw_nodes (id, kind, parent_id) VALUES (?, 1, ?)",
                [(1, 2), (2, 1), (3, 99), (4, 4), (5, 1)],
            )
            connection.execute("UPDATE metadata SET entry_function_id = 88")
            connection.execute("INSERT INTO public_functions VALUES (77)")
        self.assertEqual(
            validate(self.path),
            [
                "Entry function 88 does not exist",
                "Public function 77 does not exist",
                "Node 3 has missing parent 99",
                "Containment cycle involving nodes: 1, 2",
                "Containment cycle involving nodes: 4",
            ],
        )

    def test_init_refuses_existing_file(self):
        with self.assertRaises(FileExistsError):
            initialize(self.path)
        self.assertEqual(validate(self.path), [])

    def test_validate_does_not_create_missing_database(self):
        missing = self.path.parent / "missing.sqlite"
        with self.assertRaises(sqlite3.OperationalError):
            validate(missing)
        self.assertFalse(missing.exists())

    def test_version_and_missing_metadata(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("DELETE FROM metadata")
        self.assertEqual(validate(self.path), ["Missing metadata row"])
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA user_version = 2")
        self.assertEqual(validate(self.path), ["Unsupported database schema version: 2"])

    def test_cli_returns_failure_for_structural_problem(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "INSERT INTO raw_nodes (id, kind, parent_id) VALUES (1, 1, 42)"
            )
        result = subprocess.run(
            [sys.executable, "-m", "gubid", "validate", str(self.path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing parent 42", result.stderr)

    def test_cli_creates_and_validates_database(self):
        path = self.path.parent / "other #1.sqlite"
        for command in ("init", "validate"):
            result = subprocess.run(
                [sys.executable, "-m", "gubid", command, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not semantic validation", result.stdout)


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
