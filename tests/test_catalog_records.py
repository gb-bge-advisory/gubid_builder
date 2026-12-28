"""Catalog record codecs, snapshots, preflight and graph change tracking."""

from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from gubid.catalog_interchange import (
    catalog_records_json, decode_byte_constant_record, decode_catalog_record, write_catalog_sqlite,
)
from gubid.database import initialize
from gubid.example import create_example
from gubid.helper import _apply_batch_connection
from gubid.interchange import export_json
from gubid.migration import (
    MAX_INLINE, OVERFLOW_CAPACITY, CatalogSnapshot, catalog_snapshot, encode_byte_constant_record,
    encode_catalog_key, iter_catalog_snapshot, migration_preflight, verify_catalog_snapshot,
    _encode_catalog_records,
)
from gubid.native_runtime import _track_native_graph_changes, _tracked_native_graph_edits
from gubid.spec import NodeKind
from scripts.generate_node_store import MAX_INLINE as GENERATED_MAX_INLINE
from scripts.generate_overflow_page import CAPACITY as GENERATED_OVERFLOW_CAPACITY


ROOT = Path(__file__).resolve().parents[1]


def expected_graph_diff(before, after):
    final = {(table, key): data for table, key, data in after}
    deletes = [{"op": "delete", "table": table, "key": key} for table, key in sorted(before.keys() - final.keys())]
    puts = [{"op": "put", "table": table, "key": key, "data": final[table, key]}
            for table, key in sorted(key for key, data in final.items() if before.get(key) != data)]
    return deletes + puts


class CatalogTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "source.sqlite"
        initialize(self.path)


class GraphChangeTrackingTests(CatalogTestCase):
    def test_graph_touch_budget_counts_old_and_new_keys(self):
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   (1000001, int(NodeKind.INTEGER_CONSTANT)))
            _track_native_graph_changes(connection, max_touched_rows=2)
            connection.execute("BEGIN")
            connection.execute("UPDATE raw_nodes SET id = 1000002 WHERE id = 1000001")
            connection.execute("UPDATE raw_nodes SET intention = 'again' WHERE id = 1000002")
            self.assertEqual(connection.execute("SELECT count FROM _gubid_touch_budget").fetchone()[0], 2)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "touched-row count"):
                connection.execute("UPDATE raw_nodes SET id = 1000003 WHERE id = 1000002")
            connection.rollback()
            self.assertEqual(_tracked_native_graph_edits(connection, None), [])

    def test_tracked_graph_edits_match_full_record_diff(self):
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                path = Path(self.temp.name) / f"tracked-{table_count}.sqlite"
                initialize(path)
                with closing(sqlite3.connect(path)) as connection:
                    with connection:
                        connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", [
                            (1000001, int(NodeKind.INTEGER_CONSTANT), "integer"),
                            (1000002, int(NodeKind.TEXT_CONSTANT), "text"),
                            (1000003, int(NodeKind.FUNCTION_DEFINITION), "function"),
                            (1000004, int(NodeKind.EXTERNAL_FUNCTION), "external"),
                        ])
                        if table_count == 10:
                            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                               (1000005, int(NodeKind.BYTES_CONSTANT)))
                            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (1000005, b"\x00\xff"))
                        connection.executemany("INSERT INTO edges VALUES (?, ?, ?, ?, ?)", [
                            (-(2**63), 0, 1000001, 1, -3),
                            (0, 0, 1000002, 1, -2),
                            (5, 0, 1000003, 1, -1),
                        ])
                        connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1000001, -3))
                        connection.execute("INSERT INTO text_constants VALUES (?, ?)", (1000002, "old"))
                        connection.execute("INSERT INTO public_functions VALUES (?, ?)", (1000003, 8))
                        connection.execute("INSERT INTO library_imports VALUES (?, ?, ?, ?, ?)",
                                           (1000004, 3, 5, 0, None))
                    before = {(table, key): data for table, key, data
                              in _encode_catalog_records(connection, table_count=table_count)}
                    _track_native_graph_changes(connection)
                    self.assertFalse(connection.in_transaction)
                    connection.execute("BEGIN")
                    connection.execute("UPDATE metadata SET library_id = 9")
                    connection.rollback()
                    self.assertEqual(_tracked_native_graph_edits(connection, None, table_count=table_count), [])
                    with connection:
                        connection.execute("UPDATE metadata SET library_id = 11")
                        connection.execute("UPDATE raw_nodes SET intention = 'temporary' WHERE id = 1000001")
                        connection.execute("UPDATE raw_nodes SET intention = 'integer' WHERE id = 1000001")
                        connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                           (1000006, int(NodeKind.INTEGER_CONSTANT)))
                        connection.execute("DELETE FROM raw_nodes WHERE id = 1000006")
                        connection.execute("UPDATE edges SET id = -7 WHERE id = ?", (-(2**63),))
                        connection.execute("DELETE FROM edges WHERE id = 0")
                        connection.execute("INSERT INTO edges VALUES (?, ?, ?, ?, ?)", (0, 0, 1000002, 1, 7))
                        connection.execute("DELETE FROM edges WHERE id = 5")
                        connection.execute("INSERT INTO edges VALUES (?, ?, ?, ?, ?)", (8, 0, 1000003, 1, 4))
                        connection.execute("INSERT INTO integer_constants VALUES (?, ?) "
                                           "ON CONFLICT(node_id) DO UPDATE SET value = excluded.value",
                                           (1000001, 12))
                        connection.execute("DELETE FROM text_constants WHERE node_id = 1000002")
                        connection.execute("INSERT INTO text_constants VALUES (?, ?)", (1000002, "new"))
                        connection.execute("UPDATE public_functions SET external_id = NULL WHERE node_id = 1000003")
                        connection.execute("DELETE FROM library_imports WHERE local_node_id = 1000004")
                        if table_count == 10:
                            connection.execute("UPDATE bytes_constants SET value = ? WHERE node_id = 1000005",
                                               (b"\x00changed",))
                    after = list(_encode_catalog_records(connection, table_count=table_count))
                    expected = expected_graph_diff(before, after)
                    self.assertEqual(_tracked_native_graph_edits(connection, len(expected), table_count=table_count),
                                     expected)
                    with self.assertRaisesRegex(ValueError, "change count"):
                        _tracked_native_graph_edits(connection, len(expected) - 1, table_count=table_count)

    def test_tracking_preserves_helper_results_and_rollback(self):
        path = Path(self.temp.name) / "tracked-graph.sqlite"
        create_example(path, user_function=True)
        with closing(sqlite3.connect(path)) as connection:
            before = {(table, key): data for table, key, data in _encode_catalog_records(connection)}
            node = connection.execute("SELECT MIN(node_id) FROM integer_constants").fetchone()[0]
            _track_native_graph_changes(connection)
            invalid = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "transient", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
                {"op": "intention", "node": "missing", "value": "invalid"},
            ]}
            with self.assertRaisesRegex(ValueError, "Unknown node alias"):
                _apply_batch_connection(connection, invalid)
            self.assertEqual(_tracked_native_graph_edits(connection, None), [])
            original = connection.execute("SELECT intention FROM raw_nodes WHERE id = ?", (node,)).fetchone()[0]
            noop = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "transient", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
                {"op": "remove_node", "node": "transient"},
                {"op": "intention", "node": node, "value": "temporary"},
                {"op": "intention", "node": node, "value": original},
            ]}
            _apply_batch_connection(connection, noop)
            self.assertEqual(_tracked_native_graph_edits(connection, 0), [])
            document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "transient", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
                {"op": "constant", "node": "transient", "value": 8},
                {"op": "remove_node", "node": "transient"},
                {"op": "intention", "node": node, "value": "first"},
                {"op": "intention", "node": node, "value": "final"},
                {"op": "constant", "node": node, "value": 30},
                {"op": "node", "as": "new", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 9},
                {"op": "edge", "source": 0, "target": "new", "kind": 1, "position": 1000},
            ]}
            result = _apply_batch_connection(connection, document)
            self.assertIn("new", result["aliases"])
            expected = expected_graph_diff(before, _encode_catalog_records(connection))
            self.assertEqual(_tracked_native_graph_edits(connection, None), expected)

    def test_tracking_matches_randomized_row_mutations(self):
        rng = random.Random(123457)
        for iteration in range(30):
            path = Path(self.temp.name) / f"random-tracked-{iteration}.sqlite"
            initialize(path)
            with closing(sqlite3.connect(path)) as connection:
                with connection:
                    for number in range(8):
                        if rng.randrange(2):
                            node = 1000001 + number
                            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                                               (node, int(NodeKind.INTEGER_CONSTANT), f"old-{number}"))
                            connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (node, number))
                before = {(table, key): data for table, key, data in _encode_catalog_records(connection)}
                _track_native_graph_changes(connection)
                with connection:
                    for _ in range(60):
                        node = 1000001 + rng.randrange(12)
                        if rng.randrange(3):
                            connection.execute(
                                "INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?) "
                                "ON CONFLICT(id) DO UPDATE SET intention = excluded.intention",
                                (node, int(NodeKind.INTEGER_CONSTANT), f"value-{rng.randrange(4)}"))
                            connection.execute(
                                "INSERT INTO integer_constants VALUES (?, ?) "
                                "ON CONFLICT(node_id) DO UPDATE SET value = excluded.value",
                                (node, rng.randrange(-4, 5)))
                        else:
                            connection.execute("DELETE FROM integer_constants WHERE node_id = ?", (node,))
                            connection.execute("DELETE FROM raw_nodes WHERE id = ?", (node,))
                expected = expected_graph_diff(before, _encode_catalog_records(connection))
                self.assertEqual(_tracked_native_graph_edits(connection, None), expected)
                self.assertEqual(_tracked_native_graph_edits(connection, len(expected)), expected)
                if expected:
                    with self.assertRaisesRegex(ValueError, "change count"):
                        _tracked_native_graph_edits(connection, len(expected) - 1)


class CatalogRecordTests(CatalogTestCase):
    def test_byte_record_codec_rejects_malformed_records(self):
        for value in (b"", b"\x00\x80\xff"):
            self.assertEqual(decode_byte_constant_record(encode_byte_constant_record(value)), value)
        for invalid in (b"", b"GUBIDB01" + bytes(8) + b"x",
                        b"GUBIDB01" + (2**63).to_bytes(8, "little"),
                        b"BADMAGIC" + bytes(8), "not bytes"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                decode_byte_constant_record(invalid)
        with self.assertRaises(ValueError):
            encode_byte_constant_record("not bytes")

    def test_explicit_ten_table_snapshot_includes_byte_constants(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   [(node, int(NodeKind.BYTES_CONSTANT)) for node in (1, 2, 3)])
            connection.executemany("INSERT INTO bytes_constants VALUES (?, ?)",
                                   ((1, b""), (2, b"\x00\xff" * 2500)))
        report = migration_preflight(self.path, table_count=10)
        self.assertEqual(report["issues"], [])
        self.assertFalse(report["migration_supported"])
        self.assertEqual(report["tables"][10]["records"], 2)
        self.assertEqual(report["tables"][10]["overflow_pages"], 2)
        self.assertIn("does not support byte literals", " ".join(migration_preflight(self.path)["issues"]))
        self.assertEqual(encode_catalog_key("bytes_constants", 1, table_count=10), (10, 1))
        with self.assertRaises(ValueError):
            encode_catalog_key("bytes_constants", 1)
        with CatalogSnapshot(self.path, table_count=10) as snapshot:
            self.assertEqual(snapshot.table_count, 10)
            records = tuple(snapshot.records())
            self.assertEqual([record for record in records if record[0] == 10],
                             [(10, 1, encode_byte_constant_record(b"")),
                              (10, 2, encode_byte_constant_record(b"\x00\xff" * 2500))])
            self.assertEqual(snapshot.verify(iter(records)), len(records))
            self.assertEqual(verify_catalog_snapshot(self.path, records, table_count=10), len(records))
        for invalid in (True, 8, 11):
            with self.assertRaises(ValueError):
                migration_preflight(self.path, table_count=invalid)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE raw_nodes SET kind = ? WHERE id = 1", (int(NodeKind.TEXT_CONSTANT),))
        self.assertIn("bytes_constants node 1 has incompatible kind", " ".join(
            migration_preflight(self.path, table_count=10)["issues"]))
        with self.assertRaisesRegex(ValueError, "incompatible kind"):
            CatalogSnapshot(self.path, table_count=10)

    def test_ten_table_interchange_round_trips_bytes_and_rejects_bad_records(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   ((1, int(NodeKind.BYTES_CONSTANT)), (2, int(NodeKind.BYTES_CONSTANT))))
            connection.executemany("INSERT INTO bytes_constants VALUES (?, ?)", ((1, b""), (2, b"\x00\x80\xff")))
        records = catalog_snapshot(self.path, table_count=10)
        byte_record = next(record for record in records if record[:2] == (10, 2))
        self.assertEqual(decode_catalog_record(*byte_record, table_count=10),
                         ("bytes_constants", {"node_id": 2, "value": b"\x00\x80\xff"}))
        with self.assertRaises(ValueError):
            decode_catalog_record(*byte_record)
        with self.assertRaises(ValueError):
            catalog_records_json(records)
        self.assertEqual(catalog_records_json(records, table_count=10), export_json(self.path))
        destination = self.path.parent / "roundtrip.sqlite"
        write_catalog_sqlite(records, destination, table_count=10)
        self.assertEqual(export_json(destination), export_json(self.path))
        with self.assertRaises(FileExistsError):
            write_catalog_sqlite(records, destination, table_count=10)
        bad = [(table, key, b"bad" if table == 10 and key == 2 else data) for table, key, data in records]
        with self.assertRaises(ValueError):
            write_catalog_sqlite(bad, self.path.parent / "invalid.sqlite", table_count=10)
        self.assertFalse((self.path.parent / "invalid.sqlite").exists())
        missing_node = [record for record in records if record[:2] != (2, 2)]
        with self.assertRaises(ValueError):
            catalog_records_json(missing_node, table_count=10)

    def test_preflight_sizes_signed_edges_and_does_not_change_source(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", [
                (1, int(NodeKind.INTEGER_CONSTANT), ""),
                (2, int(NodeKind.TEXT_CONSTANT), ""),
                (3, 100, "\u00e9" * 2050),
            ])
            connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1, -(2**63)))
            connection.execute("INSERT INTO text_constants VALUES (?, ?)", (2, "a" * 4000))
            connection.executemany(
                "INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, 0, 3, 1, 0)",
                [(edge_id,) for edge_id in (-(2**63), -1, 0, 1, 2**63 - 1)])
        before = export_json(self.path)
        report = migration_preflight(self.path)
        self.assertEqual(export_json(self.path), before)
        self.assertEqual(report["issues"], [])
        self.assertFalse(report["migration_supported"])
        self.assertEqual(report["tables"][2]["leaf_bytes"], 232)
        self.assertEqual(report["tables"][2]["overflow_pages"], 2)
        self.assertEqual(report["tables"][5]["overflow_pages"], 1)
        self.assertEqual([report["tables"][i]["records"] for i in (3, 8, 9)], [2, 1, 2])
        self.assertEqual(report["cycle_workspace_bytes"], 51)
        self.assertEqual(report["minimum_pages"], 24)
        self.assertEqual((MAX_INLINE, OVERFLOW_CAPACITY), (GENERATED_MAX_INLINE, GENERATED_OVERFLOW_CAPACITY))
        result = subprocess.run([sys.executable, "-m", "gubid", "migration-preflight", str(self.path)],
                                capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertFalse(json.loads(result.stdout)["migration_supported"])

    def test_diagnostics_include_invalid_graph_and_constant_kind(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (1, 100))
            connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1, 42))
            connection.execute("INSERT INTO edges VALUES (1, 1, 1, 1, 0)")
            connection.execute("INSERT INTO edges VALUES (2, 1, 9, 2, 0)")
        before = export_json(self.path)
        report = migration_preflight(self.path)
        for message in ("incompatible kind", "missing target", "Containment cycle"):
            self.assertTrue(any(message in issue for issue in report["issues"]), message)
        self.assertEqual(export_json(self.path), before)
        with self.assertRaisesRegex(ValueError, "incompatible kind"):
            catalog_snapshot(self.path)
        result = subprocess.run([sys.executable, "-m", "gubid", "migration-preflight", str(self.path)],
                                capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["issues"], report["issues"])

    def test_all_counts_use_one_sqlite_snapshot(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
        from gubid import migration
        original = migration._validate_connection

        def mutate_after_validation(connection, profile):
            issues = original(connection, profile)
            with closing(sqlite3.connect(self.path)) as writer, writer:
                writer.execute("INSERT INTO raw_nodes (id, kind) VALUES (2, 100)")
            return issues

        with patch.object(migration, "_validate_connection", side_effect=mutate_after_validation):
            report = migration_preflight(self.path)
        self.assertEqual(report["tables"][2]["records"], 1)
        self.assertEqual(migration_preflight(self.path)["tables"][2]["records"], 2)

    def test_record_snapshot_validation_and_encoding_share_one_transaction(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
        from gubid import migration
        original = migration._preflight

        def mutate_after_validation(connection, **options):
            report = original(connection, **options)
            with closing(sqlite3.connect(self.path)) as writer, writer:
                writer.execute("INSERT INTO raw_nodes (id, kind) VALUES (2, 100)")
            return report

        with patch.object(migration, "_preflight", side_effect=mutate_after_validation):
            records = catalog_snapshot(self.path)
        self.assertEqual([key for table, key, _ in records if table == 2], [1])
        self.assertEqual([key for table, key, _ in catalog_snapshot(self.path) if table == 2], [1, 2])

    def test_stream_keeps_snapshot_across_yields_and_is_sorted(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
            connection.executemany("INSERT INTO edges VALUES (?, 0, 1, 1, 0)",
                                   [(value,) for value in (-(2**63), -10, -1, 0, 1, 10)])
        expected = catalog_snapshot(self.path)
        iterator = iter_catalog_snapshot(self.path)
        first = next(iterator)
        with closing(sqlite3.connect(self.path)) as writer, writer:
            writer.execute("INSERT INTO raw_nodes (id, kind) VALUES (2, 100)")
        records = (first, *iterator)
        self.assertEqual(records, expected)
        self.assertEqual(list(records), sorted(records, key=lambda record: record[:2]))
        self.assertEqual([key for table, key, _ in records if table == 8], [1, 10])
        self.assertEqual([key for table, key, _ in records if table == 9], [1, 2])
        self.assertNotEqual(catalog_snapshot(self.path), records)

    def test_closing_stream_releases_read_transaction(self):
        iterator = iter_catalog_snapshot(self.path)
        next(iterator)
        with closing(sqlite3.connect(self.path, timeout=0)) as writer:
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                writer.execute("UPDATE metadata SET language_version = 1")
                writer.commit()
            writer.rollback()
            iterator.close()
            writer.execute("UPDATE metadata SET language_version = 1")
            writer.commit()

    def test_pinned_snapshot_repeats_scans_and_verification_across_wal_writes(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (1, 100, 'before')")
        with CatalogSnapshot(self.path) as snapshot:
            self.assertEqual(snapshot.report["tables"][2]["records"], 1)
            records = tuple(snapshot.records())
            with closing(sqlite3.connect(self.path)) as writer, writer:
                writer.execute("UPDATE raw_nodes SET intention = 'after' WHERE id = 1")
                writer.execute("INSERT INTO raw_nodes (id, kind) VALUES (2, 100)")
            self.assertEqual(tuple(snapshot.records()), records)
            self.assertEqual(snapshot.verify(iter(records)), len(records))
            with self.assertRaisesRegex(ValueError, "Missing catalog record"):
                snapshot.verify(records[:-1])
            self.assertEqual(snapshot.verify(records), len(records))
            with self.assertRaises(ValueError):
                verify_catalog_snapshot(self.path, records)
        with self.assertRaisesRegex(RuntimeError, "closed"):
            snapshot.records()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            snapshot.verify(records)
        snapshot.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            with snapshot:
                self.fail("closed snapshot cannot be reopened")

    def test_snapshot_construction_failure_releases_connection(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO edges VALUES (1, 0, 7, 1, 0)")
        with self.assertRaisesRegex(ValueError, "missing target"):
            CatalogSnapshot(self.path)
        with closing(sqlite3.connect(self.path, timeout=0)) as connection, connection:
            connection.execute("DELETE FROM edges")

    def test_verify_ordered_records_checks_content_and_closes_on_failure(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
        records = catalog_snapshot(self.path)
        self.assertEqual(verify_catalog_snapshot(self.path, iter(records)), len(records))
        invalid = [
            (records[:-1], "Missing catalog record"),
            (records + (records[-1],), "Unexpected extra"),
            (tuple(reversed(records)), "Expected catalog key"),
            ((records[0], (2, 1, b"wrong")), "record differs"),
            ((records[0], (True, 1, b"wrong")), "Invalid supplied"),
        ]
        for supplied, message in invalid:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                verify_catalog_snapshot(self.path, supplied)
        with closing(sqlite3.connect(self.path, timeout=0)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 1")

    def test_nullable_fields_and_signed_boundaries(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = ?", (-(2**63),))
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
            connection.execute("INSERT INTO public_functions VALUES (1, NULL)")
            connection.execute("INSERT INTO library_imports VALUES (1, 1, 2, 0, NULL)")
        records = {(table, key): value for table, key, value in catalog_snapshot(self.path)}
        self.assertEqual(records[1, 1], b"GUBIDM01" + bytes((0, 1, 0, 0, 1, 0, 0, 0)) +
                         bytes(8) + (2**63 - 1).to_bytes(8, "little") + bytes(8))
        self.assertEqual(records[6, 1], b"GUBIDP01" + bytes(16))
        self.assertEqual(records[7, 1], b"GUBIDL01" + bytes(8) +
                         (1).to_bytes(8, "little") + (2).to_bytes(8, "little") + bytes(8))

    def test_rejects_invalid_export_identity(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
            connection.execute("PRAGMA ignore_check_constraints = ON")
            connection.execute("INSERT INTO public_functions VALUES (1, -1)")
        with self.assertRaisesRegex(ValueError, "Invalid nonnegative catalog field"):
            catalog_snapshot(self.path)
        iterator = iter_catalog_snapshot(self.path)
        self.assertEqual(next(iterator)[:2], (1, 1))
        with self.assertRaisesRegex(ValueError, "Invalid nonnegative catalog field"):
            list(iterator)
        with closing(sqlite3.connect(self.path, timeout=0)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 1")

    def test_catalog_records_round_trip_to_canonical_interchange(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE metadata SET entry_function_id = 1, language_version = ?",
                               (-(2**63),))
            connection.executemany("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, ?, ?)", [
                (1, int(NodeKind.INTEGER_CONSTANT), "integer", 1),
                (2, int(NodeKind.TEXT_CONSTANT), "\u2603", 0),
            ])
            connection.execute("INSERT INTO integer_constants VALUES (1, ?)", (-(2**63),))
            connection.execute("INSERT INTO text_constants VALUES (2, ?)", ("\u00e9" * 2500,))
            connection.executemany("INSERT INTO edges VALUES (?, 0, 1, 1, ?)",
                                   [(value, value) for value in (-(2**63), -1, 0, 1, 2**63 - 1)])
            connection.executemany("INSERT INTO public_functions VALUES (?, ?)", [(1, None), (2, 19)])
            connection.executemany("INSERT INTO library_imports VALUES (?, ?, ?, ?, ?)",
                                   [(1, 1, 2, 0, None), (2, 3, 4, 1, 5)])
        self.assertEqual(catalog_records_json(reversed(catalog_snapshot(self.path))), export_json(self.path))

    def test_write_catalog_sqlite_is_validated_and_never_replaces(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (1, 100, 'snowman')")
            connection.execute("INSERT INTO edges VALUES (-1, 0, 1, 1, 0)")
        records = catalog_snapshot(self.path)
        destination = self.path.with_name("restored.sqlite")
        write_catalog_sqlite(iter(records), destination)
        self.assertEqual(export_json(destination), export_json(self.path))
        before = destination.read_bytes()
        with self.assertRaises(FileExistsError):
            write_catalog_sqlite(records, destination)
        self.assertEqual(destination.read_bytes(), before)
        invalid = self.path.with_name("invalid.sqlite")
        with self.assertRaises(ValueError):
            write_catalog_sqlite(records[1:], invalid)
        self.assertFalse(invalid.exists())

        def interrupted():
            yield records[0]
            raise RuntimeError("record source failed")

        with self.assertRaisesRegex(RuntimeError, "record source failed"):
            write_catalog_sqlite(interrupted(), invalid)
        self.assertFalse(invalid.exists())
        with patch("gubid.catalog_interchange.os.link", side_effect=OSError("publication failed")):
            with self.assertRaisesRegex(OSError, "publication failed"):
                write_catalog_sqlite(records, invalid)
        self.assertFalse(invalid.exists())
        self.assertEqual(list(self.path.parent.glob(".gubid-catalog-*")), [])

    def test_catalog_records_reject_corruption_and_inconsistent_graph(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (1, 100)")
            connection.execute("INSERT INTO edges VALUES (-1, 0, 1, 1, 0)")
        records = list(catalog_snapshot(self.path))
        with self.assertRaises(ValueError):
            catalog_records_json(records + [records[0]])
        with self.assertRaisesRegex(ValueError, "metadata"):
            catalog_records_json(records[1:])
        edge_index = next(i for i, record in enumerate(records) if record[0] == 8)
        edge = records[edge_index]
        for bad in ((8, 2, edge[2]), (8, 1, edge[2][:-1]),
                    (8, 1, edge[2][:10] + b"\x01" + edge[2][11:])):
            altered = records.copy()
            altered[edge_index] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                catalog_records_json(altered)
        node_index = next(i for i, record in enumerate(records) if record[0] == 2)
        altered = records.copy()
        altered[node_index] = (2, 2, records[node_index][2])
        with self.assertRaisesRegex(ValueError, "missing target"):
            catalog_records_json(altered)

    def test_catalog_records_reject_noncanonical_flags_and_utf8(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (1, 100, 'x')")
            connection.execute("INSERT INTO public_functions VALUES (1, NULL)")
            connection.execute("INSERT INTO library_imports VALUES (1, 1, 2, 0, NULL)")
        records = list(catalog_snapshot(self.path))
        for table, offset, replacement in ((1, 11, 1), (2, 32, 255), (6, 9, 1), (7, 9, 1)):
            altered = records.copy()
            index = next(i for i, record in enumerate(records) if record[0] == table)
            table, key, data = records[index]
            altered[index] = (table, key, data[:offset] + bytes((replacement,)) + data[offset + 1:])
            with self.subTest(table=table), self.assertRaises(ValueError):
                catalog_records_json(altered)


if __name__ == "__main__":
    unittest.main()
