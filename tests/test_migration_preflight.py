from contextlib import closing, contextmanager, nullcontext
from copy import deepcopy
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from gubid.catalog_interchange import (
    catalog_records_json, decode_byte_constant_record, decode_catalog_record, write_catalog_sqlite,
)
from gubid.compiler import compile_executable, compile_library
from gubid.database import GraphReadSnapshot, initialize
from gubid.example import create_example, create_library_example
from gubid.helper import _apply_batch_connection, apply_batch, inspect_function
from gubid.intention import describe_node
from gubid.interchange import export_json
from gubid.migration import (
    BITMAP_CAPACITY, MAX_INLINE, OVERFLOW_CAPACITY, ROUTING_CAPACITY, CatalogSnapshot, catalog_snapshot,
    encode_byte_constant_record, encode_catalog_key, encode_catalog_row,
    iter_catalog_snapshot, migration_preflight, verify_catalog_snapshot,
)
from gubid.native_catalog import (
    NativeCatalogCache, NativeCatalogCapacityError, NativeCatalogEditRetryError, NativeCatalogError,
    NativeCatalogGraphRetryError, NativeGraphReadSnapshot,
    NativeCatalogJournal, NativeCatalogRuntime,
    NativeCatalogWorkspace, RecoveredNativeCatalog,
    apply_native_catalog_edits, apply_native_graph_batch, apply_native_graph_batch_with_growth,
    apply_structured_native_catalog_edits,
    apply_structured_native_catalog_edits_with_growth, bootstrap_native_catalog,
    compile_native_executable, compile_native_library, count_native_catalog_nodes, create_native_catalog,
    export_native_catalog_sqlite, get_native_catalog_row,
    get_native_catalog_rows, grow_native_catalog,
    import_catalog_snapshot, import_snapshot_to_new_native, import_snapshot_with_growth, iter_native_catalog_rows,
    migrate_snapshot_to_native, native_graph_edges_page, native_incoming_edges, native_outgoing_edges,
    preview_native_graph_batch, preview_structured_native_catalog_edits,
    plan_native_migration, publish_verified_native_catalog, _bounded_scan, _grow_native_catalog, _native_node_edges,
    _native_nodes_edges, _scan_native_node_count, _track_native_graph_changes, _tracked_native_graph_edits,
    inspect_native_capacity, inspect_native_function, inspect_native_intention_graph, inspect_native_nodes,
    search_native_nodes,
    shrink_native_catalog,
    _validate_catalog_semantics,
    iter_native_catalog, stage_native_catalog, stage_new_native_catalog, validate_native_catalog_semantics,
    verify_native_catalog,
)
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.node_search import node_search_page
from scripts.generate_allocation_bitmap import CAPACITY as GENERATED_BITMAP_CAPACITY
from scripts.generate_node_store import MAX_INLINE as GENERATED_MAX_INLINE
from scripts.generate_overflow_page import CAPACITY as GENERATED_OVERFLOW_CAPACITY
from scripts.generate_routing_page import MAX_ENTRIES


ROOT = Path(__file__).resolve().parents[1]


def expected_graph_diff(before, after):
    final = {(table, key): data for table, key, data in after}
    deletes = [{"op": "delete", "table": table, "key": key} for table, key in sorted(before.keys() - final.keys())]
    puts = [{"op": "put", "table": table, "key": key, "data": final[table, key]}
            for table, key in sorted(key for key, data in final.items() if before.get(key) != data)]
    return deletes + puts


class MigrationPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "source.sqlite"
        initialize(self.path)

    def test_rooted_signed_edge_pages_match_ordered_reference_model(self):
        from gubid.native_bitmap_directory import _rooted_edge_catalog_page

        rng = random.Random(20261224)
        edge_ids = {-(2**63), -(2**63) + 1, -1, 0, 1, 2**63 - 1}
        edge_ids.update(rng.sample(range(-10000, 10001), 80))
        tables = {3: {}, 8: {}, 9: {}}
        for edge_id in edge_ids:
            row = {"id": edge_id, "source_id": 1, "target_id": 2, "kind": 2, "position": 0}
            table, key, data = encode_catalog_row("edges", row)
            tables[table][key] = data

        def lookup(runtime, write_set, table, key, *, max_value_bytes):
            return tables[table].get(key)

        def physical_page(runtime, write_set, table, *, start_key, max_results,
                          max_value_bytes, max_total_bytes, reverse=False):
            keys = sorted((key for key in tables[table] if key <= start_key), reverse=True) if reverse else sorted(
                key for key in tables[table] if key >= start_key)
            return ([(key, tables[table][key]) for key in keys[:max_results]],
                    keys[max_results] if len(keys) > max_results else None)

        ordered = sorted(edge_ids)
        boundaries = [None, -(2**63), -(2**63) + 1, -10001, -1, 0, 1, 10001, 2**63 - 1]
        boundaries.extend(rng.sample(ordered, 20))
        with patch("gubid.native_bitmap_directory._get_validated_rooted_bitmap_value", side_effect=lookup), \
             patch("gubid.native_bitmap_directory._rooted_bitmap_values_page_validated", side_effect=physical_page):
            for _ in range(500):
                lower, upper = rng.choice(boundaries), rng.choice(boundaries)
                if lower is not None and upper is not None and lower >= upper:
                    continue
                limit = rng.randint(1, 12)
                expected = [edge for edge in ordered if (lower is None or edge >= lower)
                            and (upper is None or edge < upper)]
                rows, cursor = _rooted_edge_catalog_page(
                    None, None, lower=lower, upper=upper, max_results=limit, max_value_bytes=100,
                    max_total_bytes=10000, table_count=9)
                self.assertEqual([row["id"] for row in rows], expected[:limit], (lower, upper, limit))
                self.assertEqual(cursor, expected[limit] if len(expected) > limit else None,
                                 (lower, upper, limit))

    def test_rooted_same_view_edge_pages_match_sqlite_seeded(self):
        from gubid.native_bitmap_directory import RootedCatalogReadView

        rng = random.Random(20261225)
        edge_ids = {-(2**63), -1, 0, 1, 2**63 - 1}
        edge_ids.update(rng.sample(range(-10000, 10001), 75))
        tables = {3: [], 8: [], 9: []}
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   [(node, int(NodeKind.BLOCK)) for node in range(1, 7)])
            for edge_id in sorted(edge_ids):
                source, target = rng.randrange(7), rng.randrange(1, 7)
                kind = rng.choice((1, 2)) if source else 1
                position = rng.choice((-(2**63), -1, 0, 1, 2**63 - 1))
                row = {"id": edge_id, "source_id": source, "target_id": target,
                       "kind": kind, "position": position}
                connection.execute("INSERT INTO edges VALUES (?, ?, ?, ?, ?)",
                                   (edge_id, source, target, kind, position))
                table, key, data = encode_catalog_row("edges", row)
                tables[table].append((key, data))
        with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
            connection.execute("SELECT 1")

        def records(runtime, write_set, table, *, max_value_bytes, max_records, max_total_bytes):
            rows = sorted(tables[table])
            if len(rows) > max_records or sum(len(data) for _, data in rows) > max_total_bytes:
                raise ValueError("scan limit exceeded")
            yield from rows

        limits = dict(table_count=9, max_directory_pages=1, max_ranges=1, max_file_pages=1,
                      max_owned_pages=1, max_value_bytes=100, max_records=100, max_total_bytes=10000)
        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog") as validate, \
             patch("gubid.native_bitmap_directory._get_validated_rooted_bitmap_value", return_value=b"node"), \
             patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records), \
             RootedCatalogReadView(None, None, **limits) as view, GraphReadSnapshot(self.path) as sqlite:
            for _ in range(250):
                incoming = rng.choice((False, True))
                node_id = rng.randrange(1 if incoming else 0, 7)
                kind, size = rng.choice((None, 1, 2)), rng.randrange(1, 9)
                cursor = None
                while True:
                    options = dict(incoming=incoming, kind=kind, max_results=size, cursor=cursor)
                    actual = view.edges_page(node_id, max_scanned_edges=len(edge_ids), **options)
                    expected = sqlite.edges_page(node_id, **options)
                    self.assertEqual(actual, expected, options)
                    cursor = actual[1]
                    if cursor is None:
                        break
            self.assertEqual(validate.call_count, 1)

    def test_rooted_catalog_scan_closes_stream_after_decode_failure(self):
        from gubid.native_bitmap_directory import _scan_validated_rooted_catalog_rows

        closed = []

        def records(*args, **kwargs):
            try:
                yield 1, b"invalid"
                yield 2, b"unread"
            finally:
                closed.append(True)

        with patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records):
            with self.assertRaises(ValueError):
                _scan_validated_rooted_catalog_rows(
                    None, None, "raw_nodes", 2, table_count=9, max_results=2, page=False,
                    lower=None, upper=None, max_value_bytes=100, max_records=2, max_total_bytes=100)
        self.assertEqual(closed, [True])

    def test_rooted_catalog_scan_stops_at_result_limit(self):
        from gubid.native_bitmap_directory import _scan_validated_rooted_catalog_rows

        seen, closed = [], []

        def records(*args, **kwargs):
            try:
                for node_id in range(1, 4):
                    seen.append(node_id)
                    _, key, data = encode_catalog_row(
                        "raw_nodes", {"id": node_id, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1})
                    yield key, data
            finally:
                closed.append(True)

        with patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records):
            with self.assertRaisesRegex(ValueError, "result exceeds limit"):
                _scan_validated_rooted_catalog_rows(
                    None, None, "raw_nodes", 2, table_count=9, max_results=1, page=False,
                    lower=None, upper=None, max_value_bytes=100, max_records=3, max_total_bytes=300)
        self.assertEqual(seen, [1, 2])
        self.assertEqual(closed, [True])

    def test_rooted_catalog_validation_closes_stream_on_sqlite_error(self):
        from gubid.native_bitmap_directory import validate_rooted_bitmap_catalog

        closed = []
        _, key, data = encode_catalog_row(
            "raw_nodes", {"id": 1, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1})

        def invoke(runtime, library, operation, *args):
            return args[1] + 1 if (library, operation) == (70, 5) else 1

        def records(runtime, write_set, table, **kwargs):
            try:
                if table == 2:
                    yield key, data
                    yield key, data
                    yield 2, data
            finally:
                closed.append(table)

        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_directory",
                   return_value={"table_count": 9}), \
             patch("gubid.native_bitmap_directory._invoke", side_effect=invoke), \
             patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records):
            with self.assertRaisesRegex(ValueError, "Invalid catalog records"):
                validate_rooted_bitmap_catalog(
                    None, None, table_count=9, max_directory_pages=1, max_ranges=1,
                    max_file_pages=10, max_owned_pages=10, max_value_bytes=100,
                    max_records=10, max_total_bytes=1000)
        self.assertEqual(closed, [1, 2])

    def test_rooted_sqlite_staging_closes_stream_on_loader_error(self):
        from gubid.native_bitmap_directory import _rooted_catalog_connection

        closed = []

        def records(runtime, write_set, table, **kwargs):
            try:
                yield 1, b"record"
                yield 2, b"unread"
            finally:
                closed.append(table)

        def load(connection, stream, **kwargs):
            next(stream)
            raise ValueError("loader failed")

        with patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog"), \
             patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records), \
             patch("gubid.catalog_interchange._load_records", side_effect=load):
            with self.assertRaisesRegex(ValueError, "loader failed"):
                with _rooted_catalog_connection(
                        None, None, table_count=9, other_pages=(), max_directory_pages=1, max_ranges=1,
                        max_file_pages=10, max_owned_pages=10, max_value_bytes=100,
                        max_records=10, max_total_bytes=1000):
                    self.fail("Failed loader must not expose a connection")
        self.assertEqual(closed, [1])

    def test_rooted_node_edge_stream_closes_on_per_node_limit(self):
        from gubid.native_bitmap_directory import _iter_validated_rooted_graph_edges

        seen, closed = [], []

        def records(runtime, write_set, table, **kwargs):
            try:
                if table == 3:
                    for edge_id in range(1, 4):
                        seen.append(edge_id)
                        _, key, data = encode_catalog_row(
                            "edges", {"id": edge_id, "source_id": 1, "target_id": 2, "kind": 2, "position": 0})
                        yield key, data
            finally:
                closed.append(table)

        with patch("gubid.native_bitmap_directory._iter_validated_rooted_bitmap_values", side_effect=records):
            edges = _iter_validated_rooted_graph_edges(
                None, None, table_count=9, max_value_bytes=100, max_records=3,
                max_total_bytes=300, max_scanned_edges=3)
            with self.assertRaisesRegex(ValueError, "edge result exceeds limit"):
                _native_nodes_edges(edges, [1], max_edges=1)
        self.assertEqual(seen, [1, 2])
        self.assertEqual(closed, [3])

    def test_native_graph_operation_limit_rejects_before_staging_or_recovery(self):
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [{"op": "node"}]}
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       temporary_name="temp", journal_name="journal")
        growth_options = dict(directory_path=str(self.path.parent), database_name="db",
                              recovery_journal_name="prior", identity=1, attempts=[], capacity=4)
        with patch("gubid.native_catalog._prepare_native_graph_batch") as prepare, \
             patch("gubid.native_catalog.RecoveredNativeCatalog") as recover:
            for limit in (0, -1, True):
                with self.subTest(limit=limit):
                    with self.assertRaises(ValueError):
                        preview_native_graph_batch(None, document, None, 4, max_operations=limit)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch(None, document, None, None, 1, 4,
                                                 max_operations=limit, **options)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch_with_growth(None, document, max_operations=limit, **growth_options)
            prepare.assert_not_called()
            recover.assert_not_called()

    def test_native_graph_touch_limit_rejects_before_staging_or_recovery(self):
        document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       temporary_name="temp", journal_name="journal")
        growth_options = dict(directory_path=str(self.path.parent), database_name="db",
                              recovery_journal_name="prior", identity=1, attempts=[], capacity=4)
        with patch("gubid.native_catalog._prepare_native_graph_batch") as prepare, \
             patch("gubid.native_catalog.RecoveredNativeCatalog") as recover:
            for limit in (-1, True, 2**63):
                with self.subTest(limit=limit):
                    with self.assertRaises(ValueError):
                        preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch(None, document, None, None, 1, 4,
                                                 max_touched_rows=limit, **options)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch_with_growth(None, document, max_touched_rows=limit, **growth_options)
            prepare.assert_not_called()
            recover.assert_not_called()

    def test_native_graph_catalog_limit_rejects_invalid_values_before_recovery(self):
        document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       temporary_name="temp", journal_name="journal")
        growth_options = dict(directory_path=str(self.path.parent), database_name="db",
                              recovery_journal_name="prior", identity=1, attempts=[], capacity=4)
        with patch("gubid.native_catalog._prepare_native_graph_batch") as prepare, \
             patch("gubid.native_catalog.RecoveredNativeCatalog") as recover:
            for limit in (-1, True, 2**63):
                with self.subTest(limit=limit):
                    with self.assertRaises(ValueError):
                        preview_native_graph_batch(None, document, None, 4, max_catalog_records=limit)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch(None, document, None, None, 1, 4,
                                                 max_catalog_records=limit, **options)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch_with_growth(None, document, max_catalog_records=limit,
                                                             **growth_options)
            prepare.assert_not_called()
            recover.assert_not_called()

    def test_native_graph_catalog_limit_checks_node_count_before_staging(self):
        document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
        with patch("gubid.native_catalog._scan_native_node_count", return_value=(2, set())), \
             patch("gubid.native_catalog.NativeCatalogWorkspace") as workspace:
            with self.assertRaisesRegex(ValueError, "record count exceeds"):
                preview_native_graph_batch(None, document, None, 4, max_catalog_records=1)
            workspace.assert_not_called()

    def test_native_graph_byte_limit_rejects_invalid_values_before_recovery(self):
        document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       temporary_name="temp", journal_name="journal")
        growth_options = dict(directory_path=str(self.path.parent), database_name="db",
                              recovery_journal_name="prior", identity=1, attempts=[], capacity=4)
        with patch("gubid.native_catalog._prepare_native_graph_batch") as prepare, \
             patch("gubid.native_catalog.RecoveredNativeCatalog") as recover:
            for limit in (-1, True, "0"):
                with self.subTest(limit=limit):
                    with self.assertRaises(ValueError):
                        preview_native_graph_batch(None, document, None, 4, max_catalog_bytes=limit)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch(None, document, None, None, 1, 4,
                                                 max_catalog_bytes=limit, **options)
                    with self.assertRaises(ValueError):
                        apply_native_graph_batch_with_growth(None, document, max_catalog_bytes=limit,
                                                             **growth_options)
            prepare.assert_not_called()
            recover.assert_not_called()

    def test_native_compilation_and_inspection_catalog_limit_rejects_before_staging(self):
        with patch("gubid.native_catalog._scan_native_node_count", return_value=(2, set())), \
             patch("gubid.native_catalog.NativeCatalogWorkspace") as workspace:
            for operation in (
                lambda: compile_native_executable(None, None, 4, max_catalog_records=1),
                lambda: compile_native_library(None, None, 4, max_catalog_records=1),
                lambda: inspect_native_function(None, None, 4, 1, max_catalog_records=1),
                lambda: inspect_native_intention_graph(None, None, 4, 1, max_catalog_records=1),
                lambda: validate_native_catalog_semantics(None, None, 4, profile="executable", max_catalog_records=1),
            ):
                with self.assertRaisesRegex(ValueError, "record count exceeds"):
                    operation()
            workspace.assert_not_called()

    def test_native_compilation_and_inspection_byte_limit_rejects_before_staging(self):
        with patch("gubid.native_catalog._scan_native_node_count") as count, \
             patch("gubid.native_catalog.NativeCatalogWorkspace") as workspace:
            for operation in (
                lambda: compile_native_executable(None, None, 4, max_catalog_bytes=True),
                lambda: compile_native_library(None, None, 4, max_catalog_bytes=-1),
                lambda: inspect_native_function(None, None, 4, 1, max_catalog_bytes=-1),
                lambda: inspect_native_intention_graph(None, None, 4, 1, max_catalog_bytes=-1),
                lambda: validate_native_catalog_semantics(None, None, 4, profile="executable", max_catalog_bytes=-1),
            ):
                with self.assertRaisesRegex(ValueError, "Maximum total record size"):
                    operation()
            count.assert_not_called()
            workspace.assert_not_called()

    def test_graph_touch_budget_counts_distinct_rows_and_rolls_back(self):
        with closing(sqlite3.connect(self.path)) as connection:
            _track_native_graph_changes(connection, max_touched_rows=2)
            connection.execute("BEGIN")
            connection.execute("UPDATE metadata SET library_id = 11")
            connection.execute("UPDATE metadata SET library_id = 12")
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (1000001, int(NodeKind.INTEGER_CONSTANT)))
            self.assertEqual(connection.execute("SELECT count FROM _gubid_touch_budget").fetchone()[0], 2)
            with self.assertRaisesRegex(sqlite3.IntegrityError, "touched-row count"):
                connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1000001, 7))
            connection.rollback()
            self.assertEqual(connection.execute("SELECT count FROM _gubid_touch_budget").fetchone()[0], 0)
            self.assertEqual(_tracked_native_graph_edits(connection, None), [])
            self.assertIsNone(connection.execute("SELECT id FROM raw_nodes WHERE id = 1000001").fetchone())

    def test_graph_preview_touch_budget_aborts_staging_without_native_changes(self):
        path = Path(self.temp.name) / "touch-budget.sqlite"
        create_example(path, user_function=True)
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "node", "as": "value", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
        ]}
        for limit in (0, 1, 2):
            with self.subTest(limit=limit), closing(sqlite3.connect(path)) as connection:
                before = list(connection.iterdump())
                with patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)):
                    if limit < 2:
                        with self.assertRaisesRegex(ValueError, "touched-row count"):
                            preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    else:
                        result = preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                        self.assertEqual(result["changes"], 2)
                if limit < 2:
                    self.assertEqual(list(connection.iterdump()), before)
                self.assertFalse(connection.in_transaction)

    def test_graph_preview_move_edge_tracks_all_changed_rows(self):
        path = Path(self.temp.name) / "move-edge.sqlite"
        create_example(path, user_function=True)
        with closing(sqlite3.connect(path)) as connection:
            source = connection.execute(
                "SELECT source_id FROM edges GROUP BY source_id HAVING COUNT(*) >= 2 LIMIT 1"
            ).fetchone()[0]
            edges = connection.execute(
                "SELECT id, position FROM edges WHERE source_id = ? ORDER BY position, id LIMIT 2", (source,)
            ).fetchall()
            document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "move_edge", "id": edges[1][0], "position": edges[0][1]},
            ]}
            before = list(connection.iterdump())
        for limit in (1, 2):
            with self.subTest(limit=limit), closing(sqlite3.connect(path)) as connection, \
                 patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)):
                if limit == 1:
                    with self.assertRaisesRegex(ValueError, "touched-row count"):
                        preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    self.assertEqual(list(connection.iterdump()), before)
                else:
                    result = preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    self.assertEqual(result["changes"], 2)

    def test_graph_preview_ensure_builtins_counts_generated_rows(self):
        path = Path(self.temp.name) / "ensure-builtins.sqlite"
        create_example(path)
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "ensure_builtins", "ids": [BUILTINS["bit_or_int64"]]},
        ]}
        for limit in (4, 5):
            with self.subTest(limit=limit), closing(sqlite3.connect(path)) as connection, \
                 patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)):
                before = list(connection.iterdump())
                if limit == 4:
                    with self.assertRaisesRegex(ValueError, "touched-row count"):
                        preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    self.assertEqual(list(connection.iterdump()), before)
                else:
                    result = preview_native_graph_batch(None, document, None, 4, max_touched_rows=limit)
                    self.assertEqual((result["changes"], len(result["graph"]["nodes"]),
                                      len(result["graph"]["edges"])), (5, 3, 2))

    def test_graph_preview_preserves_local_and_catch_aliases(self):
        path = Path(self.temp.name) / "builder-aliases.sqlite"
        create_example(path)
        document = {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                    "semantic": True, "operations": [
            {"op": "intention", "node": "declaration", "value": "Initialize local."},
            {"op": "intention", "node": "clause", "value": "Handle exception."},
            {"op": "ensure_builtins", "ids": [BUILTINS["try_statement"], BUILTINS["exception"]]},
            {"op": "shift_edges", "source": RESERVED_NODE_ID_MAX + 6, "start": 0, "delta": 2},
            {"op": "local", "as": "local", "value_as": "local_value", "definition_as": "declaration",
             "type": BUILTINS["int64_type"], "initial": "zero", "block": RESERVED_NODE_ID_MAX + 6,
             "position": 0},
            {"op": "try_statement", "as": "guarded", "catch_list_as": "handlers", "body": "body",
             "catches": [{"as": "clause", "type": BUILTINS["exception"], "block": "handler"}],
             "finally": "cleanup", "block": RESERVED_NODE_ID_MAX + 6, "position": 1},
            *({"op": "node", "as": name, "kind": int(NodeKind.BLOCK)}
              for name in ("body", "handler", "cleanup")),
            {"op": "node", "as": "zero", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
        ]}
        with closing(sqlite3.connect(path)) as connection:
            before = list(connection.iterdump())
        expected = apply_batch(path, document, preview=True)
        self.assertTrue(expected.pop("preview"))
        with closing(sqlite3.connect(path)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)), \
             patch("gubid.native_catalog._execute_native_catalog_edits") as native_write:
            self.assertEqual(list(connection.iterdump()), before)
            actual = preview_native_graph_batch(None, document, None, 4)
            self.assertEqual(actual["graph"], expected)
            self.assertTrue({"declaration", "handlers", "clause"} <= set(actual["graph"]["aliases"]))
            native_write.assert_not_called()

    def test_graph_preview_preserves_control_argument_aliases(self):
        path = Path(self.temp.name) / "control-builder-aliases.sqlite"
        create_example(path)
        document = {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                    "semantic": True, "operations": [
            {"op": "intention", "node": "condition_argument", "value": "Test the condition."},
            {"op": "ensure_builtins", "ids": [BUILTINS["if_then_else"]]},
            {"op": "shift_edges", "source": RESERVED_NODE_ID_MAX + 6, "start": 0, "delta": 1},
            {"op": "if", "as": "branch", "arguments_as": "arguments",
             "condition_argument_as": "condition_argument", "then_argument_as": "then_argument",
             "else_argument_as": "else_argument", "condition": "zero", "then": "yes", "else": "no",
             "block": RESERVED_NODE_ID_MAX + 6, "position": 0},
            *({"op": "node", "as": name, "kind": int(NodeKind.BLOCK)} for name in ("yes", "no")),
            {"op": "node", "as": "zero", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
        ]}
        expected = apply_batch(path, document, preview=True)
        self.assertTrue(expected.pop("preview"))
        with closing(sqlite3.connect(path)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)), \
             patch("gubid.native_catalog._execute_native_catalog_edits") as native_write:
            actual = preview_native_graph_batch(None, document, None, 4)
            self.assertEqual(actual["graph"], expected)
            self.assertTrue({"arguments", "condition_argument", "then_argument", "else_argument"}
                            <= set(actual["graph"]["aliases"]))
            native_write.assert_not_called()

    def test_graph_preview_preserves_function_component_aliases(self):
        path = Path(self.temp.name) / "function-builder-aliases.sqlite"
        create_example(path)
        document = {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                    "semantic": True, "operations": [
            {"op": "intention", "node": "prototype", "value": "Function signature."},
            {"op": "function", "as": "function", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": [],
             "prototype_as": "prototype", "returns_as": "returns", "arguments_as": "arguments",
             "return_definition_as": "return_definition", "ghost_prototype_as": "ghost_prototype",
             "ghost_returns_as": "ghost_returns", "ghost_arguments_as": "ghost_arguments"},
            {"op": "call_inferred", "as": "done", "function": "ghost",
             "arguments": [{"value": "zero", "as": "result_argument"}], "block": "body", "position": 0},
            {"op": "node", "as": "zero", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
        ]}
        expected = apply_batch(path, document, preview=True)
        self.assertTrue(expected.pop("preview"))
        with closing(sqlite3.connect(path)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)), \
             patch("gubid.native_catalog._execute_native_catalog_edits") as native_write:
            actual = preview_native_graph_batch(None, document, None, 4)
            self.assertEqual(actual["graph"], expected)
            self.assertTrue({"prototype", "returns", "arguments", "return_definition",
                             "ghost_prototype", "ghost_returns", "ghost_arguments", "result_argument"}
                            <= set(actual["graph"]["aliases"]))
            native_write.assert_not_called()

    def test_graph_preview_compiles_aggregate_builder(self):
        path = Path(self.temp.name) / "aggregate-builder.sqlite"
        create_example(path)
        document = {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                    "semantic": True, "operations": [
            {"op": "ensure_builtins", "ids": [BUILTINS["aggregate_get"]]},
            {"op": "function", "as": "main", "body_as": "body", "return_as": "ghost",
             "return_argument_as": "result", "result_type": BUILTINS["int64_type"], "arguments": []},
            {"op": "aggregate_type", "as": "record", "fields": [BUILTINS["int64_type"]]},
            {"op": "aggregate_value", "as": "record_value", "type": "record", "values": ["answer"]},
            {"op": "aggregate_get", "as": "value", "value": "record_value", "index": "zero"},
            {"op": "return", "as": "done", "ghost": "ghost", "definition": "result", "value": "value",
             "block": "body", "position": 0},
            {"op": "node", "as": "zero", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
            {"op": "node", "as": "answer", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42},
            {"op": "entry", "node": "main"},
        ]}
        expected = apply_batch(path, document, preview=True)
        self.assertTrue(expected.pop("preview"))
        with closing(sqlite3.connect(path)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)), \
             patch("gubid.native_catalog._execute_native_catalog_edits") as native_write:
            actual = preview_native_graph_batch(None, document, None, 4)
            self.assertEqual(actual["graph"], expected)
            native_write.assert_not_called()

    def test_native_graph_scanned_edge_limit_rejects_invalid_values_before_reading(self):
        for limit in (-1, True, 2**63):
            with self.subTest(limit=limit), patch("gubid.native_catalog._scan_native_node_count") as count, \
                 patch("gubid.native_catalog._validated_native_read") as read:
                for operation in (
                    lambda: native_outgoing_edges(None, None, 4, 0, 0, max_scanned_edges=limit),
                    lambda: native_incoming_edges(None, None, 4, 0, 1, max_scanned_edges=limit),
                    lambda: inspect_native_nodes(None, None, 4, [], max_scanned_edges=limit),
                ):
                    with self.assertRaisesRegex(ValueError, "Maximum scanned edges"):
                        operation()
                count.assert_not_called()
                read.assert_not_called()

    def test_scanned_edge_limit_closes_input_on_failure(self):
        closed = []

        def records():
            try:
                yield from (1, 2, 3)
            finally:
                closed.append(True)

        with self.assertRaisesRegex(ValueError, "scanned edge count"):
            list(_bounded_scan(records(), 2, "scanned edge count"))
        self.assertEqual(closed, [True])
        self.assertEqual(list(_bounded_scan((item for item in ()), 0, "excess")), [])
        self.assertEqual(list(_bounded_scan((item for item in (1, 2)), 2, "excess")), [1, 2])

    def test_native_node_search_rejects_invalid_scan_limit_before_reading(self):
        for limit in (-1, True, 2**63):
            with self.subTest(limit=limit), patch("gubid.native_catalog._scan_native_node_count") as count:
                with self.assertRaisesRegex(ValueError, "Maximum scanned nodes"):
                    search_native_nodes(None, None, 4, max_results=1, max_scanned_nodes=limit)
                count.assert_not_called()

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

    def test_tracked_native_graph_edits_match_full_record_diff(self):
        from gubid.migration import _encode_catalog_records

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

    def test_graph_change_tracking_preserves_helper_results_and_rollback(self):
        from gubid.migration import _encode_catalog_records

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
            original_intention = connection.execute(
                "SELECT intention FROM raw_nodes WHERE id = ?", (node,)).fetchone()[0]
            noop = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "transient", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
                {"op": "remove_node", "node": "transient"},
                {"op": "intention", "node": node, "value": "temporary"},
                {"op": "intention", "node": node, "value": original_intention},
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
            after = list(_encode_catalog_records(connection))
            expected = expected_graph_diff(before, after)
            self.assertEqual(_tracked_native_graph_edits(connection, None), expected)

    def test_graph_change_tracking_matches_randomized_row_mutations(self):
        from gubid.migration import _encode_catalog_records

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

    def test_native_capacity_distinguishes_free_holes_from_free_tail(self):
        data = bytearray(4096)
        data[8:16] = (2).to_bytes(8, "little")
        data[16:24] = (8).to_bytes(8, "little")
        data[32] = 0b00010111
        responses = {(44, 8): 2, (18, 4): 0, (25, 2): 4, (11, 6): 10}
        with patch("gubid.native_catalog._scan_native_node_count", return_value=(2, set())), \
             patch("gubid.native_catalog._validated_native_read",
                   return_value=nullcontext(((1, 2, 3), (4, 5, 6, 7, 8)))), \
             patch("gubid.native_catalog._read_catalog_buffer", return_value=bytes(data)), \
             patch("gubid.native_catalog._invoke", side_effect=lambda call, lib, op, *args: responses[lib, op]):
            result = inspect_native_capacity(None, 1, 4)
            self.assertEqual((result["free_pages"], result["free_tail_pages"], result["node_count"]), (4, 3, 2))
            responses[18, 4] = 1
            with self.assertRaisesRegex(ValueError, "staged native bitmap"):
                inspect_native_capacity(None, 1, 4)
            responses[18, 4] = 0
            responses[11, 6] = 11
            with self.assertRaisesRegex(ValueError, "bitmap range"):
                inspect_native_capacity(None, 1, 4)

    def test_native_capacity_reports_checked_routing_headroom(self):
        data = bytearray(4096)
        data[8:16] = (2).to_bytes(8, "little")
        data[16:24] = (28).to_bytes(8, "little")
        state = {"root": 0, "failure": None}

        def invoke(call, library, operation, *args):
            if (library, operation) == (44, 8):
                return 2
            if (library, operation) == (44, 4):
                return 0 if state["failure"] == "root" else args[1] + 2
            if (library, operation) == (18, 4):
                state["root"] = args[1]
                return int(state["failure"] == "staged" and args[1] != 2)
            if (library, operation) == (14, 2):
                return ROUTING_CAPACITY + 1 if state["failure"] == "entries" else state["root"] - 2
            if (library, operation) == (25, 2):
                return 4
            if (library, operation) == (11, 6):
                return 30
            raise AssertionError((library, operation))

        with patch("gubid.native_catalog._scan_native_node_count", return_value=(2, set())), \
             patch("gubid.native_catalog._validated_native_read",
                   return_value=nullcontext(((1, 2, 3), (4, 5, 6, 7, 8)))), \
             patch("gubid.native_catalog._read_catalog_buffer", return_value=bytes(data)), \
             patch("gubid.native_catalog._invoke", side_effect=invoke):
            result = inspect_native_capacity(None, 1, 4, table_count=10, include_routing=True)
            self.assertEqual(len(result["routing"]), 10)
            self.assertEqual(result["routing"][4],
                             {"table": 5, "root_page": 7, "entries": 5, "capacity": ROUTING_CAPACITY,
                              "remaining_entries": ROUTING_CAPACITY - 5})
            for failure in ("root", "staged", "entries"):
                state["failure"] = failure
                with self.subTest(failure=failure), self.assertRaises(ValueError):
                    inspect_native_capacity(None, 1, 4, include_routing=True)
            with self.assertRaisesRegex(ValueError, "boolean"):
                inspect_native_capacity(None, 1, 4, include_routing=1)

    def test_native_shrink_rejects_invalid_arguments_before_opening_workspace(self):
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       temporary_name="temp", journal_name="journal")
        with patch("gubid.native_catalog.NativeCatalogWorkspace") as workspace:
            for pages in (0, -1, True, BITMAP_CAPACITY + 1):
                with self.subTest(pages=pages), self.assertRaises(ValueError):
                    shrink_native_catalog(None, 1, 2, 1, pages, 0, **options)
            for transaction in (0, True, 2**63):
                with self.subTest(transaction=transaction), self.assertRaises(ValueError):
                    shrink_native_catalog(None, 1, 2, transaction, 1, 0, **options)
            workspace.assert_not_called()

    @unittest.skipIf(os.name == "nt", "POSIX publication only")
    def test_structured_growth_reuses_encoded_edits_and_reports_failure(self):
        events = []
        attempts = [
            {"temporary_name": "e1", "journal_name": "ej1", "transaction": 1,
             "growth": {"temporary_name": "g1", "journal_name": "gj1", "transaction": 2, "pages": 3}},
            {"temporary_name": "e2", "journal_name": "ej2", "transaction": 3, "growth": None},
        ]
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       recovery_journal_name="initial", identity=1, attempts=attempts, capacity=16)
        edits = [{"op": "put", "table": "raw_nodes",
                  "row": {"id": 1000001, "kind": int(NodeKind.BLOCK), "intention": "", "activated": 1}}]
        view = nullcontext(SimpleNamespace(cache=11))
        journal = nullcontext(SimpleNamespace(handle=12))

        def edit(*args, **kwargs):
            events.append((kwargs["temporary_name"], args[1], args[6]))
            if kwargs["temporary_name"] == "e1":
                raise NativeCatalogCapacityError("full")
            return {"puts": 1, "deleted": 0, "missing": 0, "staged_pages": 2}

        with patch("gubid.native_catalog.RecoveredNativeCatalog", return_value=view), \
             patch("gubid.native_catalog.NativeCatalogJournal", return_value=journal), \
             patch("gubid.native_catalog._native_edit_node_counts", return_value=(7, 8)) as count, \
             patch("gubid.native_catalog.apply_native_catalog_edits", side_effect=edit), \
             patch("gubid.native_catalog.grow_native_catalog", return_value=3) as growth:
            result = apply_structured_native_catalog_edits_with_growth(None, iter(edits), **options)
            self.assertEqual((result["growth_steps"], result["growth_pages"], result["journal_name"]), (1, 3, "ej2"))
            self.assertEqual([event[0] for event in events], ["e1", "e2"])
            self.assertIs(events[0][1], events[1][1])
            self.assertEqual([event[2] for event in events], [8, 8])
            count.assert_called_once()
            self.assertEqual(growth.call_args.args[4:6], (3, 7))
            with self.assertRaisesRegex(ValueError, "edit count"):
                apply_structured_native_catalog_edits_with_growth(None, edits, max_edits=0, **options)
            with patch("gubid.native_catalog.grow_native_catalog", side_effect=NativeCatalogError(53, 1, 12)):
                with self.assertRaises(NativeCatalogEditRetryError) as failure:
                    apply_structured_native_catalog_edits_with_growth(None, edits, **options)
                self.assertEqual((failure.exception.phase, failure.exception.journal_name), ("growth", "gj1"))

    @unittest.skipIf(os.name == "nt", "POSIX publication only")
    def test_graph_growth_retries_under_one_lock_and_reports_recovery_phase(self):
        events = []
        state = {"mode": "capacity"}
        attempts = [
            {"temporary_name": "e1", "journal_name": "ej1", "transaction": 1,
             "growth": {"temporary_name": "g1", "journal_name": "gj1", "transaction": 2, "pages": 3}},
            {"temporary_name": "e2", "journal_name": "ej2", "transaction": 3, "growth": None},
        ]
        document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
        options = dict(directory_path=str(self.path.parent), database_name="db",
                       recovery_journal_name="initial", identity=1, attempts=attempts, capacity=16)

        class View:
            cache = 11

            def __init__(self, runtime, path, capacity, identity, **kwargs):
                pass

            def __enter__(self):
                events.append("open")
                return self

            def __exit__(self, *args):
                events.append("close")

        class Journal:
            handle = 12

            def __init__(self, runtime, path):
                self.name = Path(path).name

            def __enter__(self):
                events.append(self.name)
                return self

            def __exit__(self, *args):
                events.append("close-" + self.name)

        def edit(*args, **kwargs):
            events.append("edit-" + kwargs["temporary_name"])
            if state["mode"] == "edit_error":
                raise NativeCatalogError(49, 2, 12)
            if state["mode"] == "exhaust" or kwargs["temporary_name"] == "e1":
                raise NativeCatalogCapacityError("full")
            return {"puts": 1, "deleted": 0, "missing": 0, "staged_pages": 2}

        def grow(*args, **kwargs):
            events.append(("grow", args[4], args[5]))
            if state["mode"] == "growth_error":
                raise NativeCatalogError(53, 1, 12)
            return args[4]

        with patch("gubid.native_catalog.RecoveredNativeCatalog", View), \
             patch("gubid.native_catalog.NativeCatalogJournal", Journal), \
             patch("gubid.native_catalog.apply_native_catalog_edits", side_effect=edit), \
             patch("gubid.native_catalog._prepare_native_graph_batch",
                   return_value=({}, [{"op": "delete"}], 8, 7, None)) as prepare, \
             patch("gubid.native_catalog.grow_native_catalog", side_effect=grow):
            invalid = deepcopy(attempts)
            invalid[1]["transaction"] = 2
            with self.assertRaises(ValueError):
                apply_native_graph_batch_with_growth(None, document, **{**options, "attempts": invalid})
            self.assertEqual(events, [])
            (self.path.parent / "gj1").touch()
            with self.assertRaisesRegex(ValueError, "exact recovery journal"):
                apply_native_graph_batch_with_growth(None, document, **options)
            self.assertEqual(events, [])
            (self.path.parent / "gj1").unlink()
            for mode, phase, journal, steps in (
                ("edit_error", "edit", "ej1", 0),
                ("growth_error", "growth", "gj1", 0),
                ("exhaust", "edit", "ej2", 1),
            ):
                state["mode"] = mode
                events.clear()
                with self.subTest(mode=mode), self.assertRaises(NativeCatalogGraphRetryError) as failure:
                    apply_native_graph_batch_with_growth(None, document, **options)
                self.assertEqual((failure.exception.phase, failure.exception.journal_name,
                                  failure.exception.growth_steps), (phase, journal, steps))
                self.assertEqual(events[0], "open")
                self.assertEqual(events[-1], "close")
                if mode == "edit_error":
                    self.assertNotIn("g1", events)
            state["mode"] = "capacity"
            events.clear()
            prepare.reset_mock()
            result = apply_native_graph_batch_with_growth(None, document, **options)
            self.assertEqual((result["growth_steps"], result["growth_pages"], result["journal_name"]), (1, 3, "ej2"))
            prepare.assert_called_once()
            self.assertEqual(events, ["open", "e1", "edit-e1", "close-e1", "g1", ("grow", 3, 7),
                                      "close-g1", "e2", "edit-e2", "close-e2", "close"])

    def test_native_node_edge_collection_sorts_and_counts_self_references_twice(self):
        closed = []
        edges = [
            {"id": 3, "source_id": 8, "target_id": 4, "kind": 2, "position": 0},
            {"id": -1, "source_id": 4, "target_id": 4, "kind": 2, "position": -2},
            {"id": 2, "source_id": 4, "target_id": 5, "kind": 2, "position": -3},
            {"id": 1, "source_id": 2, "target_id": 4, "kind": 2, "position": 4},
        ]

        def records():
            try:
                yield from edges
            finally:
                closed.append(True)

        outgoing, incoming = _native_node_edges(records(), 4, 5)
        self.assertEqual([edge["id"] for edge in outgoing], [2, -1])
        self.assertEqual([edge["id"] for edge in incoming], [1, -1, 3])
        with self.assertRaisesRegex(ValueError, "exceeds limit"):
            _native_node_edges(records(), 4, 4)
        self.assertEqual(closed, [True, True])

    def test_native_node_batch_collects_shared_edges_once_per_direction(self):
        closed = []
        edges = [
            {"id": 8, "source_id": 4, "target_id": 5, "kind": 2, "position": 1},
            {"id": -1, "source_id": 4, "target_id": 4, "kind": 2, "position": 0},
            {"id": 3, "source_id": 5, "target_id": 4, "kind": 2, "position": 0},
        ]

        def records():
            try:
                yield from edges
            finally:
                closed.append(True)

        result = _native_nodes_edges(records(), [4, 5], 4)
        self.assertEqual([[item["id"] for item in group] for group in result[4]], [[-1, 8], [-1, 3]])
        self.assertEqual([[item["id"] for item in group] for group in result[5]], [[3], [8]])
        with self.assertRaisesRegex(ValueError, "exceeds limit"):
            _native_nodes_edges(records(), [4, 5], 3)
        self.assertEqual(closed, [True, True])
        self.assertEqual(inspect_native_nodes(None, None, 1, [], max_nodes=0), [])
        for nodes, options in (([1, 1], {"max_nodes": 1}), ([0], {}), ([True], {}),
                               ([1], {"max_nodes": -1}), ([1], {"max_edges": -1})):
            with self.subTest(nodes=nodes, options=options), self.assertRaises(ValueError):
                inspect_native_nodes(None, None, 1, nodes, **options)

    def test_node_search_page_closes_and_returns_first_unread_match(self):
        closed = []
        nodes = [{"id": number, "kind": number % 2, "intention": text, "activated": 1}
                 for number, text in ((1, "find"), (2, "find"), (3, "skip"), (4, "find"), (5, "find"))]

        def records():
            try:
                yield from nodes
            finally:
                closed.append(True)

        rows, cursor = node_search_page(records(), kind=1, activated=1, intention="find", max_results=1)
        self.assertEqual([item["id"] for item in rows], [1])
        self.assertEqual(cursor, 5)
        self.assertEqual(closed, [True])

    def test_native_migration_rejects_byte_literals_without_data_loss(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (1, int(NodeKind.BYTES_CONSTANT)))
            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (1, b"\x00\xff"))
        original = export_json(self.path)
        self.assertIn("does not support byte literals", " ".join(migration_preflight(self.path)["issues"]))
        with self.assertRaisesRegex(ValueError, "does not support byte literals"):
            CatalogSnapshot(self.path)
        with self.assertRaisesRegex(ValueError, "does not support byte literals"):
            encode_catalog_row("bytes_constants", {"node_id": 1, "value": "00ff"})
        with self.assertRaisesRegex(ValueError, "does not support byte literals"):
            encode_catalog_row("raw_nodes", {"id": 1, "kind": int(NodeKind.BYTES_CONSTANT),
                                              "intention": "", "activated": 1})
        self.assertEqual(export_json(self.path), original)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("DELETE FROM bytes_constants")
        self.assertIn("does not support byte literals", " ".join(migration_preflight(self.path)["issues"]))

    def test_native_byte_record_codec_rejects_malformed_records(self):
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
                                   ((1, int(NodeKind.BYTES_CONSTANT)), (2, int(NodeKind.BYTES_CONSTANT)),
                                    (3, int(NodeKind.BYTES_CONSTANT))))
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
            byte_records = [record for record in records if record[0] == 10]
            self.assertEqual(byte_records, [(10, 1, encode_byte_constant_record(b"")),
                                            (10, 2, encode_byte_constant_record(b"\x00\xff" * 2500))])
            self.assertEqual(snapshot.verify(iter(records)), len(records))
            self.assertEqual(verify_catalog_snapshot(self.path, records, table_count=10), len(records))
            plan = plan_native_migration(snapshot, directory_path=str(self.path.parent), destination_name="target",
                                         identity=123, first_transaction=1)
            self.assertEqual(plan["options"]["free_pages"], report["minimum_pages"] - 23)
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

    def test_native_semantic_check_supports_executable_and_library_profiles(self):
        executable = self.path.parent / "executable.sqlite"
        library = self.path.parent / "library.sqlite"
        create_example(executable)
        create_library_example(library)
        for path, profile in ((executable, "executable"), (library, "library")):
            with self.subTest(profile=profile), CatalogSnapshot(path) as snapshot:
                _validate_catalog_semantics(snapshot.records(), profile)
        with CatalogSnapshot(executable) as snapshot, self.assertRaises(ValueError):
            _validate_catalog_semantics(snapshot.records(), "library")
        with closing(sqlite3.connect(executable)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (2000001, int(NodeKind.BYTES_CONSTANT)))
            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (2000001, b"\x00\xff"))
        with CatalogSnapshot(executable, table_count=10) as snapshot:
            _validate_catalog_semantics(snapshot.records(), "executable", table_count=10)
        for edit_function in (apply_native_catalog_edits, apply_structured_native_catalog_edits):
            with self.assertRaisesRegex(ValueError, "Semantic profile"):
                edit_function(None, [], 1, 2, 3, 4, 0, directory_path="/tmp",
                              database_name="db", temporary_name="temp", journal_name="journal",
                              semantic_profile="draft")

    def test_native_semantic_validation_owns_read_only_workspace(self):
        executable = self.path.parent / "semantic-executable.sqlite"
        create_example(executable)
        calls = []

        class Workspace:
            directory = roots = root = leaf = overflow = ownership = bitmap = cycle_workspace = 1

            def __init__(self, call, cache, count):
                calls.append(("workspace", count))

            def __enter__(self):
                return self

            def __exit__(self, *args):
                calls.append(("workspace-close",))

        def invoke(call, library, operation, *args):
            calls.append((library, operation))
            return 9 if (library, operation) == (18, 1) else 0

        with CatalogSnapshot(executable) as snapshot, \
             patch("gubid.native_catalog._scan_native_node_count", return_value=(3, set())) as count, \
             patch("gubid.native_catalog.NativeCatalogWorkspace", Workspace), \
             patch("gubid.native_catalog._invoke", side_effect=invoke), \
             patch("gubid.native_catalog.iter_native_catalog", side_effect=lambda *a, **k: snapshot.records()):
            validate_native_catalog_semantics(None, 1, 4, profile="executable")
            count.assert_called_once_with(None, 1, 4, set())
            self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
            calls.clear()
            with self.assertRaises(ValueError):
                validate_native_catalog_semantics(None, 1, 4, profile="library", node_count=3)
            self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
            calls.clear()

            def corrupt_records():
                try:
                    raise ValueError("Invalid native catalog graph")
                    yield
                finally:
                    calls.append(("records-close",))

            with patch("gubid.native_catalog.iter_native_catalog",
                       side_effect=lambda *a, **k: corrupt_records()), \
                 patch("gubid.compiler._Compiler") as compiler:
                with self.assertRaisesRegex(ValueError, "Invalid native catalog graph"):
                    validate_native_catalog_semantics(None, 1, 4, profile="executable")
                compiler.assert_not_called()
            self.assertEqual(calls, [("workspace", 3), (18, 1), ("records-close",),
                                     (18, 2), ("workspace-close",)])
        with self.assertRaises(ValueError):
            validate_native_catalog_semantics(None, 1, 4, profile="draft")

    def test_native_compilation_stages_and_releases_a_catalog_snapshot(self):
        executable = self.path.parent / "compile-executable.sqlite"
        library = self.path.parent / "compile-library.sqlite"
        create_example(executable)
        create_library_example(library)
        apply_batch(executable, {"format": "gubid-graph-batch", "version": 1, "operations": [
            {"op": "shift_edges", "source": RESERVED_NODE_ID_MAX + 6, "start": 0, "delta": 1},
            {"op": "try_statement", "as": "guarded", "body": "body",
             "catches": [{"type": BUILTINS["exception"], "block": "handler"}], "finally": "finally",
             "block": RESERVED_NODE_ID_MAX + 6, "position": 0},
            {"op": "local", "as": "local", "value_as": "local_value", "type": BUILTINS["int64_type"],
             "initial": "initial", "block": "body", "position": 0},
            {"op": "node", "as": "initial", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 7},
            *({"op": "node", "as": name, "kind": int(NodeKind.BLOCK)}
              for name in ("body", "handler", "finally")),
            {"op": "node", "id": BUILTINS["exception"], "kind": int(NodeKind.EXCEPTION_TYPE)},
            {"op": "node", "id": BUILTINS["try_statement"], "kind": int(NodeKind.BUILTIN_FUNCTION)},
            *({"op": "node", "id": BUILTINS[name], "kind": int(NodeKind.ARGUMENT_DEFINITION)}
              for name in ("try_body_argument", "try_catches_argument", "try_finally_argument")),
        ], "profile": "executable", "semantic": True})
        with closing(sqlite3.connect(executable)) as connection:
            entry = connection.execute("SELECT entry_function_id FROM metadata").fetchone()[0]
            definition = inspect_function(executable, entry)["functions"][0]["signature"]["returns"][0]["definition_id"]
            connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?", ("Computed answer.", definition))
            connection.commit()
        calls = []

        class Workspace:
            directory = roots = root = leaf = overflow = ownership = bitmap = cycle_workspace = 1

            def __init__(self, call, cache, count, **options):
                calls.append(("workspace", count))

            def __enter__(self):
                return self

            def __exit__(self, *args):
                calls.append(("workspace-close",))

        def invoke(call, library_id, operation, *args):
            calls.append((library_id, operation))
            return 9 if (library_id, operation) == (18, 1) else 0

        for path, profile in ((executable, "executable"), (library, "library")):
            with self.subTest(profile=profile), CatalogSnapshot(path) as snapshot, \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(3, set())), \
                 patch("gubid.native_catalog.NativeCatalogWorkspace", Workspace), \
                 patch("gubid.native_catalog._invoke", side_effect=invoke), \
                 patch("gubid.native_catalog.iter_native_catalog", side_effect=lambda *a, **k: snapshot.records()):
                calls.clear()
                if profile == "executable":
                    result = compile_native_executable(None, 1, 4, include_signatures=True)
                    self.assertEqual(result, compile_executable(path, include_signatures=True))
                else:
                    result = compile_native_library(None, 1, 4, bundle_version=7, include_signatures=True,
                                                    include_dependencies=True)
                    self.assertEqual(result, compile_library(path, bundle_version=7, include_signatures=True,
                                                             include_dependencies=True))
                self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                if profile == "executable":
                    with closing(sqlite3.connect(path)) as connection:
                        entry = connection.execute("SELECT entry_function_id FROM metadata").fetchone()[0]
                    calls.clear()
                    inspection = inspect_native_function(None, 1, 4, entry)
                    self.assertEqual(inspection, inspect_function(path, entry))
                    self.assertEqual(inspection["functions"][0]["signature"]["returns"][0]["intention"],
                                     "Computed answer.")
                    self.assertTrue(inspection["functions"][0]["exception_constructs"])
                    self.assertTrue(inspection["functions"][0]["value_constructs"])
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    self.assertEqual(inspect_native_intention_graph(None, 1, 4, entry),
                                     describe_node(path, entry))
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    self.assertEqual(inspect_native_function(None, 1, 4, entry, max_nodes=2**63 - 1),
                                     inspect_function(path, entry))
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    with self.assertRaisesRegex(ValueError, "node count exceeds limit"):
                        inspect_native_function(None, 1, 4, entry, max_nodes=1)
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    self.assertEqual(inspect_native_function(None, 1, 4, entry, max_edges=2**63 - 1),
                                     inspect_function(path, entry))
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    with self.assertRaisesRegex(ValueError, "edge count exceeds limit"):
                        inspect_native_function(None, 1, 4, entry, max_edges=0)
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    with self.assertRaisesRegex(ValueError, "missing node"):
                        inspect_native_function(None, 1, 4, 2**62)
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()
                    with self.assertRaises(ValueError):
                        compile_native_library(None, 1, 4)
                    self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
                    calls.clear()

                    def corrupt_records():
                        try:
                            raise ValueError("Invalid native catalog graph")
                            yield
                        finally:
                            calls.append(("records-close",))

                    with patch("gubid.native_catalog.iter_native_catalog",
                               side_effect=lambda *a, **k: corrupt_records()), \
                         patch("gubid.compiler._compile_executable_connection") as compile_staged:
                        with self.assertRaisesRegex(ValueError, "Invalid native catalog graph"):
                            compile_native_executable(None, 1, 4)
                        compile_staged.assert_not_called()
                    self.assertEqual(calls, [("workspace", 3), (18, 1), ("records-close",),
                                             (18, 2), ("workspace-close",)])
                    calls.clear()
                    with patch("gubid.native_catalog.iter_native_catalog",
                               side_effect=lambda *a, **k: corrupt_records()), \
                         patch("gubid.helper._inspect_function_connection") as inspect_staged:
                        with self.assertRaisesRegex(ValueError, "Invalid native catalog graph"):
                            inspect_native_function(None, 1, 4, entry)
                        inspect_staged.assert_not_called()
                    self.assertEqual(calls, [("workspace", 3), (18, 1), ("records-close",),
                                             (18, 2), ("workspace-close",)])
                    calls.clear()
                    with patch("gubid.native_catalog.iter_native_catalog",
                               side_effect=lambda *a, **k: corrupt_records()), \
                         patch("gubid.intention._describe_node_connection") as describe_staged:
                        with self.assertRaisesRegex(ValueError, "Invalid native catalog graph"):
                            inspect_native_intention_graph(None, 1, 4, entry)
                        describe_staged.assert_not_called()
                    self.assertEqual(calls, [("workspace", 3), (18, 1), ("records-close",),
                                             (18, 2), ("workspace-close",)])
                    calls.clear()
                    for invalid in (0, True, 2**63):
                        with self.assertRaises(ValueError):
                            inspect_native_function(None, 1, 4, invalid)
                        with self.assertRaises(ValueError):
                            inspect_native_intention_graph(None, 1, 4, invalid)
                    for invalid in (-1, True, 2**63):
                        with self.assertRaises(ValueError):
                            inspect_native_function(None, 1, 4, entry, max_nodes=invalid)
                        with self.assertRaises(ValueError):
                            inspect_native_intention_graph(None, 1, 4, entry, max_nodes=invalid)
                        with self.assertRaises(ValueError):
                            inspect_native_intention_graph(None, 1, 4, entry, max_edges=invalid)
                        with self.assertRaises(ValueError):
                            inspect_native_function(None, 1, 4, entry, max_edges=invalid)
                    self.assertEqual(calls, [])

        with closing(sqlite3.connect(executable)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                               (2000001, int(NodeKind.BYTES_CONSTANT)))
            connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (2000001, b"\x00\xff"))
        with CatalogSnapshot(executable, table_count=10) as snapshot, \
             patch("gubid.native_catalog._scan_native_node_count", return_value=(3, set())), \
             patch("gubid.native_catalog.NativeCatalogWorkspace", Workspace), \
             patch("gubid.native_catalog._invoke", side_effect=invoke), \
             patch("gubid.native_catalog.iter_native_catalog", side_effect=lambda *a, **k: snapshot.records()):
            calls.clear()
            self.assertEqual(inspect_native_function(None, 1, 4, entry, table_count=10),
                             inspect_function(executable, entry))
            self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])
            calls.clear()
            self.assertEqual(inspect_native_intention_graph(None, 1, 4, entry, table_count=10),
                             describe_node(executable, entry))
            self.assertEqual(calls, [("workspace", 3), (18, 1), (18, 2), ("workspace-close",)])

    def test_structured_catalog_record_codec_round_trips_signed_rows(self):
        examples = [
            ("metadata", {"singleton": 1, "entry_function_id": None, "language_version": 7, "library_id": 1}),
            ("raw_nodes", {"id": 1, "kind": -(2**63), "intention": "snow \u2603\0", "activated": 0}),
            ("integer_constants", {"node_id": 1, "value": -(2**63)}),
            ("text_constants", {"node_id": 1, "value": "\u00e9\0"}),
            ("public_functions", {"node_id": 1, "external_id": None}),
            ("public_functions", {"node_id": 2, "external_id": 2}),
            ("library_imports", {"local_node_id": 1, "library_id": 2, "external_id": 3,
                                 "source": 0, "bundle_version": None}),
            ("library_imports", {"local_node_id": 2, "library_id": 2, "external_id": 3,
                                 "source": 1, "bundle_version": 7}),
        ]
        examples.extend(
            ("edges", {"id": edge, "source_id": 0, "target_id": 1, "kind": 1,
                       "position": -(2**63)})
            for edge in (-(2**63), -(2**63) + 1, -1, 0, 1, 2**63 - 1)
        )
        for name, row in examples:
            with self.subTest(name=name, row=row):
                record = encode_catalog_row(name, row)
                self.assertEqual(decode_catalog_record(*record), (name, row))
        invalid = [
            ("metadata", {"singleton": True, "entry_function_id": None, "language_version": 7, "library_id": None}),
            ("edges", {"id": 0, "source_id": 0, "target_id": 1, "kind": 2, "position": 0}),
            ("raw_nodes", {"id": 1, "kind": 1, "intention": "x", "activated": True}),
            ("integer_constants", {"node_id": 1, "value": 2**63}),
            ("text_constants", {"node_id": 1, "value": b"text"}),
            ("public_functions", {"node_id": 1, "external_id": 0}),
            ("library_imports", {"local_node_id": 1, "library_id": 2, "external_id": 3,
                                 "source": 0, "bundle_version": 1}),
        ]
        for name, row in invalid:
            with self.subTest(name=name, row=row), self.assertRaises(ValueError):
                encode_catalog_row(name, row)
        with self.assertRaises(ValueError):
            encode_catalog_row("raw_nodes", {"id": 1})
        with self.assertRaises(ValueError):
            decode_catalog_record(9, 3, b"")
        with self.assertRaises(ValueError):
            decode_catalog_record(True, 1, b"")
        for edge, expected in ((-(2**63), (9, 1)), (-1, (8, 1)), (0, (9, 2)), (1, (3, 1))):
            self.assertEqual(encode_catalog_key("edges", edge), expected)
        for table, key in (("edges", True), ("metadata", 2), ("raw_nodes", 0), ("unknown", 1)):
            with self.assertRaises(ValueError):
                encode_catalog_key(table, key)

    def test_structured_edits_translate_rows_and_signed_keys(self):
        edits = [
            {"op": "put", "table": "raw_nodes",
             "row": {"id": 3, "kind": 7, "intention": "updated", "activated": 1}},
            {"op": "delete", "table": "edges", "key": -(2**63)},
            {"op": "delete", "table": "edges", "key": 0},
            {"op": "delete", "table": "edges", "key": -1},
        ]
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}

        def apply(runtime, physical, *args, **kwargs):
            records = list(physical)
            self.assertEqual(decode_catalog_record(records[0]["table"], records[0]["key"],
                                                    records[0]["data"]),
                             ("raw_nodes", edits[0]["row"]))
            self.assertEqual([(item["table"], item["key"]) for item in records[1:]],
                             [(9, 1), (9, 2), (8, 1)])
            return {"puts": 1}

        with patch("gubid.native_catalog.apply_native_catalog_edits", side_effect=apply):
            self.assertEqual(apply_structured_native_catalog_edits(
                None, edits, 1, 2, 3, 4, 5, **paths), {"puts": 1})
        with patch("gubid.native_catalog.apply_native_catalog_edits",
                   side_effect=lambda runtime, physical, *args, **kwargs: list(physical)):
            for bad in ({"op": "delete", "table": "edges", "key": True},
                        {"op": "put", "table": "raw_nodes", "row": {"id": 3}},
                        {"op": "delete", "table": "edges", "key": 0, "extra": 1}):
                with self.assertRaises(ValueError):
                    apply_structured_native_catalog_edits(None, [bad], 1, 2, 3, 4, 5, **paths)

    def test_structured_edits_derive_node_count_from_ordered_operations(self):
        edits = [
            {"op": "delete", "table": "raw_nodes", "key": 3},
            {"op": "put", "table": "raw_nodes",
             "row": {"id": 3, "kind": 7, "intention": "", "activated": 1}},
            {"op": "put", "table": "raw_nodes",
             "row": {"id": 4, "kind": 7, "intention": "", "activated": 1}},
            {"op": "delete", "table": "raw_nodes", "key": 5},
            {"op": "delete", "table": "raw_nodes", "key": 5},
            {"op": "delete", "table": "edges", "key": 0},
        ]
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}

        def count(runtime, cache, capacity, targets):
            self.assertEqual(targets, {3, 4, 5})
            return 10, {3, 5}

        def apply(runtime, physical, cache, journal, transaction, capacity, node_count, **kwargs):
            self.assertEqual(node_count, 10)
            self.assertEqual(len(list(physical)), len(edits))
            return {"puts": 2}

        with patch("gubid.native_catalog._count_native_catalog_nodes", side_effect=count), \
             patch("gubid.native_catalog.apply_native_catalog_edits", side_effect=apply) as applied:
            self.assertEqual(apply_structured_native_catalog_edits(
                None, iter(edits), 1, 2, 3, 4, **paths), {"puts": 2})
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                apply_structured_native_catalog_edits(None, iter(edits), 1, 2, 3, 4, max_edits=5, **paths)
            self.assertEqual(applied.call_count, 1)
            with self.assertRaises(ValueError):
                apply_structured_native_catalog_edits(None, [], 1, 2, 3, 4, max_edits=True, **paths)

    def test_native_commit_adapter_reports_journal_failures(self):
        class FailCommit:
            def __call__(self, *args):
                return 12

        class Library:
            gubid_lib_49_fn_2 = FailCommit()

        runtime = NativeCatalogRuntime({49: Library()})
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        with self.assertRaises(NativeCatalogError) as failure:
            runtime.commit_catalog(*range(1, 15), **paths)
        self.assertEqual((failure.exception.library, failure.exception.operation, failure.exception.code),
                         (49, 2, 12))

    def test_native_bootstrap_and_recovery_adapters_propagate_errors(self):
        class Fail:
            def __call__(self, *args):
                return 12

        class Bootstrap:
            gubid_lib_45_fn_5 = Fail()

        class Recovery:
            gubid_lib_10_fn_13 = Fail()

        class Growth:
            gubid_lib_53_fn_1 = Fail()

        runtime = NativeCatalogRuntime({45: Bootstrap(), 10: Recovery(), 53: Growth()})
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        with self.assertRaises(NativeCatalogError) as failure:
            runtime.bootstrap_catalog(*range(1, 13), **paths)
        self.assertEqual((failure.exception.library, failure.exception.operation), (45, 5))
        with self.assertRaises(NativeCatalogError) as failure:
            runtime.open_recovered("/tmp/database", 1, 123, directory_path="/tmp",
                                   database_name="database", journal_name="journal")
        self.assertEqual((failure.exception.library, failure.exception.operation), (10, 13))
        with self.assertRaises(NativeCatalogError) as failure:
            runtime.grow_catalog(*range(1, 16), **paths)
        self.assertEqual((failure.exception.library, failure.exception.operation), (53, 1))
        with self.assertRaisesRegex(ValueError, "NUL-free"):
            runtime.open_recovered("invalid\0path", 1, 123, directory_path="/tmp",
                                   database_name="database", journal_name="journal")

    def test_native_header_creation_cleans_up_after_failures(self):
        state = {"calls": [], "failure": None}
        path = Path(self.temp.name) / "native"

        class Open:
            def __call__(self, path_view, mode, result):
                state["calls"].append((6, 1, mode))
                try:
                    path.touch(exist_ok=False)
                except FileExistsError:
                    return 17
                result._obj.value = 71
                return 0

        class Runtime(NativeCatalogRuntime):
            def __call__(self, library, operation, *args):
                state["calls"].append((library, operation, *args))
                if (library, operation) == state["failure"]:
                    return 12, 0
                return 0, 72 if (library, operation) == (6, 10) else 0

        runtime = Runtime({6: SimpleNamespace(gubid_lib_6_fn_1=Open())})
        for identity in (0, -1, True, 2**63, "1"):
            with self.assertRaises(ValueError):
                runtime.create_header_file(str(path), identity)
        with self.assertRaisesRegex(ValueError, "NUL-free"):
            runtime.create_header_file("invalid\0path", 1)
        self.assertFalse(state["calls"])

        for failure in ((6, 8), (6, 10), (9, 10), (9, 6), (6, 7)):
            with self.subTest(failure=failure):
                state.update(calls=[], failure=failure)
                with self.assertRaises(NativeCatalogError) as error:
                    runtime.create_header_file(str(path), 123)
                self.assertEqual((error.exception.library, error.exception.operation), failure)
                self.assertTrue(path.exists())
                self.assertEqual(state["calls"][-1], (6, 2, 71))
                if failure not in ((6, 8), (6, 10)):
                    self.assertIn((6, 17, 72), state["calls"])
                path.unlink()

        state.update(calls=[], failure=None)
        self.assertEqual(runtime.create_header_file(str(path), 123), 71)
        self.assertEqual(state["calls"][-1], (6, 17, 72))
        self.assertIn((6, 7, 71), state["calls"])
        with self.assertRaises(NativeCatalogError) as error:
            runtime.create_header_file(str(path), 123)
        self.assertEqual((error.exception.library, error.exception.operation), (6, 1))
        path.unlink()
        state["calls"] = []
        self.assertEqual(runtime.create_locked_file(str(path)), 71)
        self.assertEqual(state["calls"], [(6, 1, 2), (6, 8, 71, 2)])
        self.assertEqual(path.read_bytes(), b"")
        with self.assertRaises(NativeCatalogError):
            runtime.create_locked_file(str(path))

    def test_native_journal_closes_on_exception_without_removing_file(self):
        path = self.path.parent / "temporary-journal"
        calls = []

        class Runtime:
            def create_locked_file(self, name):
                Path(name).touch(exist_ok=False)
                return 71

            def __call__(self, library, operation, *args):
                calls.append((library, operation, *args))
                return 0, 0

        runtime = Runtime()
        with self.assertRaisesRegex(RuntimeError, "commit failed"):
            with NativeCatalogJournal(runtime, str(path)) as journal:
                self.assertEqual(journal.handle, 71)
                raise RuntimeError("commit failed")
        self.assertEqual(calls, [(6, 2, 71)])
        self.assertTrue(path.exists())
        journal.close()
        with self.assertRaises(RuntimeError):
            journal.__enter__()
        with self.assertRaises(FileExistsError):
            NativeCatalogJournal(runtime, str(path))

    def test_native_cache_owns_cache_but_not_file(self):
        state = {"scratch": set(), "caches": set(), "failure": None, "calls": []}

        def call(library, operation, *args):
            state["calls"].append((library, operation, *args))
            if (library, operation) == (6, 10):
                if state["failure"] == "allocate":
                    return 13, 0
                state["scratch"].add(10)
                return 0, 10
            if (library, operation) == (6, 17):
                if state["failure"] == "free":
                    return 16, 0
                state["scratch"].remove(args[0])
                return 0, 0
            if (library, operation) == (11, 1):
                if state["failure"] == "create":
                    return 12, 0
                state["caches"].add(11)
                return 0, 11
            if (library, operation) == (11, 2):
                state["caches"].remove(args[0])
                return 0, 0
            self.fail(f"unexpected operation {library}:{operation}")

        for args in ((0, 1, 123), (1, 0, 123), (1, True, 123), (1, 1, 0),
                     (1, (2**63 - 1 - 64) // 4104 + 1, 123)):
            with self.assertRaises(ValueError):
                NativeCatalogCache(call, *args)
        self.assertFalse(state["calls"])
        for failure in ("allocate", "create", "free"):
            state["failure"] = failure
            with self.subTest(failure=failure), self.assertRaises(NativeCatalogError):
                NativeCatalogCache(call, 1, 2, 123)
            self.assertFalse(state["caches"])
            if failure == "free":
                self.assertEqual(state["scratch"], {10})
                state["scratch"].clear()
            else:
                self.assertFalse(state["scratch"])
        state["failure"] = None
        with NativeCatalogCache(call, 1, 2, 123) as cache:
            self.assertEqual(cache.handle, 11)
            self.assertEqual(state["caches"], {11})
            self.assertFalse(state["scratch"])
        cache.close()
        with self.assertRaises(RuntimeError):
            cache.__enter__()
        self.assertFalse(state["caches"])
        self.assertNotIn((6, 2, 1), state["calls"])

    def test_recovered_catalog_cleans_up_cache_before_file(self):
        state = {"calls": [], "failure": None, "buffers": set(), "files": set(), "caches": set()}
        handles = iter(range(10, 100))

        class Runtime:
            def __call__(self, library, operation, *args):
                state["calls"].append((library, operation, *args))
                if (library, operation) == (6, 10):
                    handle = next(handles)
                    state["buffers"].add(handle)
                    return 0, handle
                if (library, operation) == (6, 17):
                    state["buffers"].remove(args[0])
                    return 0, 0
                if (library, operation) == (6, 2):
                    state["files"].remove(args[0])
                    return 0, 0
                if (library, operation) == (11, 1):
                    if state["failure"] == "cache":
                        return 12, 0
                    state["caches"].add(3)
                    return 0, 3
                if (library, operation) == (11, 2):
                    state["caches"].remove(args[0])
                    return 0, 0
                raise AssertionError((library, operation))

            def open_recovered(self, path, scratch, identity, **kwargs):
                state["calls"].append(("open", path, scratch, identity))
                if state["failure"] == "open":
                    raise NativeCatalogError(10, 13, 12)
                state["files"].add(2)
                return 2

        runtime = Runtime()
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "journal_name": "journal"}
        for capacity, identity in ((0, 123), (1, 0), (True, 123)):
            with self.assertRaises(ValueError):
                RecoveredNativeCatalog(runtime, "/tmp/database", capacity, identity, **paths)
        with self.assertRaises(ValueError):
            RecoveredNativeCatalog(runtime, "/tmp/bad\0name", 1, 123, **paths)
        self.assertFalse(state["calls"])
        for failure in ("open", "cache", None):
            state["failure"], state["calls"] = failure, []
            if failure:
                with self.assertRaises(NativeCatalogError):
                    RecoveredNativeCatalog(runtime, "/tmp/database", 1, 123, **paths)
            else:
                with RecoveredNativeCatalog(runtime, "/tmp/database", 1, 123, **paths) as view:
                    self.assertEqual((view.database, view.cache), (2, 3))
                    self.assertFalse(state["buffers"])
                view.close()
                with self.assertRaises(RuntimeError):
                    view.__enter__()
                self.assertLess(state["calls"].index((11, 2, 3)),
                                state["calls"].index((6, 2, 2)))
            self.assertFalse(state["buffers"])
            self.assertFalse(state["files"])
            self.assertFalse(state["caches"])

    def test_native_workspace_sizes_and_releases_partial_allocations(self):
        allocated, sizes = {}, []
        state = {"fail_after": None, "release_failure": None}

        def call(library, operation, *args):
            if (library, operation) == (11, 6):
                return 0, 24
            if (library, operation) == (6, 10):
                if state["fail_after"] == len(sizes):
                    return 13, 0
                handle = len(sizes) + 1
                sizes.append(args[0])
                allocated[handle] = args[0]
                return 0, handle
            if (library, operation) == (6, 17):
                if args[0] == state["release_failure"]:
                    return 16, 0
                del allocated[args[0]]
                return 0, 0
            self.fail(f"unexpected operation {library}:{operation}")

        with NativeCatalogWorkspace(call, 1, 3) as workspace:
            self.assertEqual(allocated[workspace.roots], 72)
            self.assertEqual(allocated[workspace.ownership], 24)
            self.assertEqual(allocated[workspace.images], 8192)
            self.assertEqual(allocated[workspace.cycle_workspace], 51)
            self.assertEqual(len(set(allocated)), 14)
        self.assertFalse(allocated)
        with NativeCatalogWorkspace(call, 1, 0, table_count=10) as workspace:
            self.assertEqual(allocated[workspace.roots], 80)
            self.assertEqual(allocated[workspace.cycle_workspace], 0)
        with self.assertRaises(ValueError):
            NativeCatalogWorkspace(call, 1, 0, table_count=True)
        workspace.close()
        with self.assertRaises(RuntimeError):
            workspace.__enter__()
        state["fail_after"] = len(sizes) + 3
        with self.assertRaises(NativeCatalogError):
            NativeCatalogWorkspace(call, 1, 3)
        self.assertFalse(allocated)
        state["fail_after"] = None
        workspace = NativeCatalogWorkspace(call, 1, 3)
        state["release_failure"] = workspace.root
        with self.assertRaises(NativeCatalogError):
            workspace.close()
        self.assertEqual(list(allocated), [workspace.root])
        allocated.clear()
        with self.assertRaisesRegex(ValueError, "Node count"):
            NativeCatalogWorkspace(call, 1, True)

    def test_create_native_catalog_preserves_files_and_releases_handles(self):
        state = {"calls": [], "failure": False, "buffers": set()}
        handles = iter(range(10, 100))
        directory = Path(self.temp.name)

        class Runtime:
            def create_header_file(self, path, identity):
                Path(path).touch(exist_ok=False)
                state["calls"].append(("database", path))
                return 2

            def create_locked_file(self, path):
                Path(path).touch(exist_ok=False)
                state["calls"].append(("journal", path))
                return 3

            def __call__(self, library, operation, *args):
                state["calls"].append((library, operation, *args))
                if (library, operation) == (6, 10):
                    handle = next(handles)
                    state["buffers"].add(handle)
                    return 0, handle
                if (library, operation) == (6, 17):
                    state["buffers"].remove(args[0])
                    return 0, 0
                if (library, operation) == (11, 1):
                    return 0, 4
                if (library, operation) in ((11, 2), (6, 2)):
                    return 0, 0
                raise AssertionError((library, operation))

        runtime = Runtime()
        options = {"directory_path": str(directory), "database_name": "database",
                   "temporary_name": "temporary", "journal_name": "journal",
                   "identity": 123, "transaction": 1, "free_pages": 2}
        for field, value in (("database_name", "../escape"), ("database_name", "temporary"),
                             ("journal_name", "bad\\name"), ("identity", True),
                             ("transaction", 0), ("free_pages", -1), ("table_count", 11)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                create_native_catalog(runtime, **{**options, field: value})
        self.assertFalse(state["calls"])

        def bootstrap(runtime, cache, journal, transaction, free_pages, **paths):
            self.assertEqual((cache, journal, transaction, free_pages), (4, 3, 1, 2))
            if state["failure"]:
                raise NativeCatalogError(45, 5, 12)
            return free_pages

        with patch("gubid.native_catalog.bootstrap_native_catalog", side_effect=bootstrap):
            for failure in (True, False):
                state["failure"], state["calls"] = failure, []
                if failure:
                    with self.assertRaises(NativeCatalogError):
                        create_native_catalog(runtime, **options)
                else:
                    self.assertEqual(create_native_catalog(runtime, **options), 2)
                self.assertTrue((directory / "database").exists())
                self.assertTrue((directory / "temporary").exists())
                self.assertLess(state["calls"].index((6, 2, 3)), state["calls"].index((11, 2, 4)))
                self.assertLess(state["calls"].index((11, 2, 4)), state["calls"].index((6, 2, 2)))
                self.assertFalse(state["buffers"])
                with self.assertRaises(FileExistsError):
                    create_native_catalog(runtime, **options)
                (directory / "database").unlink()
                (directory / "temporary").unlink()

    def test_new_native_import_validates_then_reopens_before_verification(self):
        events = []
        state = {"fail_import": False, "fail_verify": False, "wrong_count": False}
        options = {
            "directory_path": str(self.path.parent), "database_name": "database",
            "bootstrap_temporary_name": "bootstrap-temp", "bootstrap_journal_name": "bootstrap-journal",
            "import_temporary_name": "import-temp", "import_journal_name": "import-journal",
            "identity": 123, "bootstrap_transaction": 1, "import_transaction": 2,
            "free_pages": 2, "capacity": 4,
        }

        class View:
            def __init__(self, runtime, path, capacity, identity, **kwargs):
                self.journal = kwargs["journal_name"]
                self.cache = 11

            def __enter__(self):
                events.append(("open", self.journal))
                return self

            def __exit__(self, *args):
                events.append(("close", self.journal))

        class Journal:
            def __init__(self, runtime, path):
                self.handle = 12

            def __enter__(self):
                events.append(("journal", "open"))
                return self

            def __exit__(self, *args):
                events.append(("journal", "close"))

        def create(*args, **kwargs):
            events.append(("create", kwargs["database_name"]))

        def stage(*args, **kwargs):
            events.append(("import", "attempt"))
            if state["fail_import"]:
                raise NativeCatalogError(49, 2, 12)
            return 4 if state["wrong_count"] else 5

        def verify(*args, **kwargs):
            events.append(("verify", "attempt"))
            if state["fail_verify"]:
                raise ValueError("verification failed")
            return 5

        with CatalogSnapshot(self.path) as snapshot, \
             patch("gubid.native_catalog.create_native_catalog", side_effect=create), \
             patch("gubid.native_catalog.RecoveredNativeCatalog", View), \
             patch("gubid.native_catalog.NativeCatalogJournal", Journal), \
             patch("gubid.native_catalog.import_catalog_snapshot", side_effect=stage), \
             patch("gubid.native_catalog.verify_native_catalog", side_effect=verify):
            for field, value in (("import_journal_name", "bootstrap-temp"),
                                 ("capacity", 0), ("import_transaction", 1),
                                 ("import_temporary_name", "../escape"), ("max_record_bytes", True)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    import_snapshot_to_new_native(None, snapshot, **{**options, field: value})
            self.assertFalse(events)
            state["fail_import"] = True
            with self.assertRaises(NativeCatalogError):
                import_snapshot_to_new_native(None, snapshot, **options)
            self.assertEqual(events[-2:], [("journal", "close"), ("close", "bootstrap-journal")])
            self.assertNotIn(("verify", "attempt"), events)
            state.update(fail_import=False, fail_verify=True)
            events.clear()
            with self.assertRaisesRegex(ValueError, "verification failed"):
                import_snapshot_to_new_native(None, snapshot, **options)
            self.assertEqual(events[-1], ("close", "import-journal"))
            state["fail_verify"] = False
            events.clear()
            state["wrong_count"] = True
            with self.assertRaisesRegex(ValueError, "record counts differ"):
                import_snapshot_to_new_native(None, snapshot, **options)
            self.assertEqual(events[-1], ("close", "import-journal"))
            state["wrong_count"] = False
            events.clear()
            self.assertEqual(import_snapshot_to_new_native(None, snapshot, **options), 5)
            self.assertLess(events.index(("close", "bootstrap-journal")),
                            events.index(("open", "import-journal")))
            self.assertEqual(events[-2:], [("verify", "attempt"), ("close", "import-journal")])
        events.clear()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            import_snapshot_to_new_native(None, snapshot, **options)
        self.assertFalse(events)

    @unittest.skipIf(os.name == "nt", "POSIX publication only")
    def test_verified_publication_no_replace_and_sync_failures(self):
        private = self.path.parent / "private"
        destination = self.path.parent / "published"
        options = {
            "directory_path": str(self.path.parent), "private_name": "private",
            "destination_name": "published", "journal_name": "journal",
            "identity": 123, "capacity": 4,
        }
        state = {"locked": False, "verify_error": False}

        class View:
            cache = 42

            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                state["locked"] = True
                return self

            def __exit__(self, *args):
                state["locked"] = False

        def verify(*args, **kwargs):
            self.assertTrue(state["locked"])
            if state["verify_error"]:
                raise ValueError("verification failed")
            return 7

        with CatalogSnapshot(self.path) as snapshot, \
             patch("gubid.native_catalog.RecoveredNativeCatalog", View), \
             patch("gubid.native_catalog.verify_native_catalog", side_effect=verify):
            private.write_bytes(b"private")
            state["verify_error"] = True
            with self.assertRaisesRegex(ValueError, "verification failed"):
                publish_verified_native_catalog(None, snapshot, **options)
            self.assertTrue(private.exists())
            self.assertFalse(destination.exists())
            state["verify_error"] = False
            destination.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                publish_verified_native_catalog(None, snapshot, **options)
            self.assertEqual(destination.read_bytes(), b"existing")
            self.assertEqual(private.read_bytes(), b"private")
            destination.unlink()

            real_sync = os.fsync
            for fail_at in (1, 2, 3):
                count = [0]

                def sync(fd):
                    count[0] += 1
                    if count[0] == fail_at:
                        raise OSError("sync failed")
                    real_sync(fd)

                with self.subTest(fail_at=fail_at), \
                     patch("gubid.native_catalog.os.fsync", side_effect=sync), \
                     self.assertRaisesRegex(OSError, "sync failed"):
                    publish_verified_native_catalog(None, snapshot, **options)
                self.assertEqual(destination.exists(), fail_at != 1)
                self.assertEqual(private.exists(), fail_at != 3)
                if destination.exists():
                    self.assertEqual(destination.read_bytes(), b"private")
                    destination.unlink()
                if not private.exists():
                    private.write_bytes(b"private")
                self.assertFalse(state["locked"])

            private.unlink()
            private.symlink_to(self.path)
            with self.assertRaisesRegex(ValueError, "regular file"):
                publish_verified_native_catalog(None, snapshot, **options)
            private.unlink()
            private.write_bytes(b"private")
            self.assertEqual(publish_verified_native_catalog(None, snapshot, **options), 7)
            self.assertFalse(private.exists())
            self.assertEqual(destination.read_bytes(), b"private")

    def test_import_growth_retries_only_staging_capacity(self):
        events = []
        state = {"mode": "capacity"}
        attempts = [
            {"temporary_name": "i1", "journal_name": "ij1", "transaction": 1,
             "growth": {"temporary_name": "g1", "journal_name": "gj1", "transaction": 2, "pages": 2}},
            {"temporary_name": "i2", "journal_name": "ij2", "transaction": 3, "growth": None},
        ]
        options = {"directory_path": str(self.path.parent), "database_name": "database",
                   "recovery_journal_name": "initial-journal", "identity": 123,
                   "attempts": attempts, "capacity": 4}

        class View:
            cache = 11

            def __init__(self, runtime, path, capacity, identity, **kwargs):
                self.journal = kwargs["journal_name"]

            def __enter__(self):
                events.append(("open", self.journal))
                return self

            def __exit__(self, *args):
                events.append(("close", self.journal))

        class Journal:
            handle = 12

            def __init__(self, runtime, path):
                self.name = Path(path).name

            def __enter__(self):
                events.append(("journal", self.name))
                return self

            def __exit__(self, *args):
                events.append(("journal-close", self.name))

        def stage(*args, **kwargs):
            events.append(("import", kwargs["temporary_name"]))
            if state["mode"] == "commit_error":
                raise NativeCatalogError(49, 2, 12)
            if state["mode"] == "exhaust" or kwargs["temporary_name"] == "i1":
                raise NativeCatalogCapacityError("full")
            return 5

        def growth(*args, **kwargs):
            events.append(("growth", kwargs["temporary_name"], args[4], args[5], args[6]))
            if state["mode"] == "growth_error":
                raise NativeCatalogError(52, 1, 12)
            return args[4]

        def verify(*args, **kwargs):
            events.append(("verify", "attempt"))
            return 5

        with CatalogSnapshot(self.path) as snapshot, \
             patch("gubid.native_catalog.RecoveredNativeCatalog", View), \
             patch("gubid.native_catalog.NativeCatalogJournal", Journal), \
             patch("gubid.native_catalog.import_catalog_snapshot", side_effect=stage), \
             patch("gubid.native_catalog._grow_native_catalog", side_effect=growth), \
             patch("gubid.native_catalog.verify_native_catalog", side_effect=verify):
            for alteration in ("duplicate_name", "duplicate_transaction", "last_growth", "negative_pages"):
                plan = deepcopy(attempts)
                if alteration == "duplicate_name":
                    plan[1]["temporary_name"] = "g1"
                elif alteration == "duplicate_transaction":
                    plan[1]["transaction"] = 2
                elif alteration == "last_growth":
                    plan[1]["growth"] = {}
                else:
                    plan[0]["growth"]["pages"] = 0
                with self.subTest(alteration=alteration), self.assertRaises(ValueError):
                    import_snapshot_with_growth(None, snapshot, **{**options, "attempts": plan})
            self.assertFalse(events)
            for mode in ("commit_error", "growth_error", "exhaust"):
                state["mode"] = mode
                events.clear()
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    import_snapshot_with_growth(None, snapshot, **options)
                self.assertNotIn(("verify", "attempt"), events)
                if mode == "commit_error":
                    self.assertNotIn(("growth", "g1", 2, 0, True), events)
                if mode == "growth_error":
                    self.assertNotIn(("open", "gj1"), events)
            state["mode"] = "capacity"
            events.clear()
            self.assertEqual(import_snapshot_with_growth(None, snapshot, **options), (5, "ij2"))
            self.assertIn(("growth", "g1", 2, 0, True), events)
            self.assertLess(events.index(("close", "initial-journal")), events.index(("open", "gj1")))
            self.assertEqual(events[-2:], [("verify", "attempt"), ("close", "ij2")])

    @unittest.skipIf(os.name == "nt", "POSIX publication only")
    def test_end_to_end_migration_validates_plan_and_preserves_phase_boundaries(self):
        events = []
        state = {"phase": None}
        attempts = [{"temporary_name": "import-temp", "journal_name": "import-journal",
                     "transaction": 2, "growth": None}]
        options = {
            "directory_path": str(self.path.parent), "private_name": "private",
            "destination_name": "destination", "bootstrap_temporary_name": "bootstrap-temp",
            "bootstrap_journal_name": "bootstrap-journal", "bootstrap_transaction": 1,
            "identity": 123, "free_pages": 2, "attempts": attempts, "capacity": 4,
        }

        def create(*args, **kwargs):
            events.append(("create", kwargs["database_name"]))
            if state["phase"] == "create":
                raise ValueError("create failed")

        def do_import(*args, **kwargs):
            events.append(("import", kwargs["database_name"]))
            if state["phase"] == "import":
                raise ValueError("import failed")
            return 5, "import-journal"

        def publish(*args, **kwargs):
            events.append(("publish", kwargs["journal_name"]))
            if state["phase"] == "publish":
                raise ValueError("publish failed")
            return 4 if state["phase"] == "count" else 5

        with CatalogSnapshot(self.path) as snapshot, \
             patch("gubid.native_catalog.create_native_catalog", side_effect=create), \
             patch("gubid.native_catalog.import_snapshot_with_growth", side_effect=do_import), \
             patch("gubid.native_catalog.publish_verified_native_catalog", side_effect=publish):
            for field, value in (("destination_name", "import-temp"), ("bootstrap_transaction", 2),
                                 ("capacity", 0), ("free_pages", -1), ("max_record_bytes", True)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    migrate_snapshot_to_native(None, snapshot, **{**options, field: value})
            self.assertFalse(events)
            for phase in ("create", "import", "publish", "count", None):
                state["phase"] = phase
                events.clear()
                if phase:
                    with self.subTest(phase=phase), self.assertRaises(ValueError):
                        migrate_snapshot_to_native(None, snapshot, **options)
                else:
                    self.assertEqual(migrate_snapshot_to_native(None, snapshot, **options), 5)
                expected = [("create", "private"), ("import", "private"),
                            ("publish", "import-journal")]
                self.assertEqual(events, expected[:1 if phase == "create" else
                                                  2 if phase == "import" else 3])
        events.clear()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            migrate_snapshot_to_native(None, snapshot, **options)
        self.assertFalse(events)

    def test_native_migration_plan_is_bounded_read_only_and_cli_matches(self):
        options = {"directory_path": str(self.path.parent), "destination_name": "catalog",
                   "identity": 123, "first_transaction": 20, "growth_steps": 3}
        before = {item.name for item in self.path.parent.iterdir()}
        with CatalogSnapshot(self.path) as snapshot:
            plan = plan_native_migration(snapshot, **options)
            self.assertEqual(plan["format"], "gubid-native-migration-plan")
            self.assertFalse(plan["minimum_is_guaranteed_sufficient"])
            self.assertEqual(plan["options"]["free_pages"], snapshot.report["minimum_pages"] - 21)
            steps = plan["options"]["attempts"]
            self.assertEqual(len(steps), 4)
            self.assertTrue(all(step["growth"]["pages"] > 0 for step in steps[:-1]))
            self.assertIsNone(steps[-1]["growth"])
            self.assertEqual(plan, plan_native_migration(snapshot, **options))
            for field, value in (("destination_name", "../escape"), ("identity", True),
                                 ("first_transaction", 2**63 - 1), ("growth_steps", -1),
                                 ("capacity", 0), ("growth_steps", True)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    plan_native_migration(snapshot, **{**options, field: value})
            saved = snapshot.report["minimum_pages"]
            snapshot.report["minimum_pages"] = BITMAP_CAPACITY + 2
            bounded = plan_native_migration(snapshot, **options)
            self.assertEqual(len(bounded["options"]["attempts"]), 1)
            snapshot.report["minimum_pages"] = saved
        command = [sys.executable, "-m", "gubid", "migration-plan", str(self.path),
                   "--directory", str(self.path.parent), "--name", "catalog", "--identity", "123",
                   "--first-transaction", "20", "--growth-steps", "3"]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), plan)
        self.assertEqual({item.name for item in self.path.parent.iterdir()}, before)
        with self.assertRaisesRegex(RuntimeError, "closed"):
            plan_native_migration(snapshot, **options)

    def test_native_bootstrap_owns_temporary_resources(self):
        state = {"buffers": {}, "sets": set(), "failure": None, "writes": []}
        handles = iter(range(10, 100))

        class Runtime:
            def __call__(self, library, operation, *args):
                if (library, operation) == (18, 1):
                    state["sets"].add(9)
                    return 0, 9
                if (library, operation) == (18, 2):
                    state["sets"].remove(args[0])
                    return 0, 0
                if (library, operation) == (6, 10):
                    if state["failure"] == "allocate" and len(state["buffers"]) == 3:
                        return 13, 0
                    handle = next(handles)
                    state["buffers"][handle] = args[0]
                    return 0, handle
                if (library, operation) == (6, 17):
                    del state["buffers"][args[0]]
                    return 0, 0
                raise AssertionError((library, operation))

            def write_buffer(self, handle, data):
                state["writes"].append(data)
                assert state["buffers"][handle] == len(data)
                if state["failure"] == "write":
                    raise ValueError("write failed")

            def bootstrap_catalog(self, *args, **kwargs):
                self.assert_buffers = [state["buffers"][handle] for handle in
                                       (args[3], *args[5:12])]
                if state["failure"] == "commit":
                    raise NativeCatalogError(45, 5, 12)
                return args[4] + (state["failure"] == "wrong_count")

        runtime = Runtime()
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        for invalid in (-1, True, BITMAP_CAPACITY - 18):
            with self.assertRaises(ValueError):
                bootstrap_native_catalog(runtime, 1, 2, 3, invalid, **paths)
        for invalid in (True, 8, 11):
            with self.assertRaises(ValueError):
                bootstrap_native_catalog(runtime, 1, 2, 3, 0, table_count=invalid, **paths)
        with self.assertRaises(ValueError):
            bootstrap_native_catalog(runtime, 1, 2, 3, BITMAP_CAPACITY - 20, table_count=10, **paths)
        for failure in ("allocate", "write", "commit", "wrong_count", None):
            with self.subTest(failure=failure):
                state["failure"] = failure
                if failure:
                    with self.assertRaises(ValueError):
                        bootstrap_native_catalog(runtime, 1, 2, 3, 3, **paths)
                else:
                    self.assertEqual(bootstrap_native_catalog(runtime, 1, 2, 3, 3, **paths), 3)
                    self.assertEqual(runtime.assert_buffers,
                                     [72, 4096, 8, 24 * 4096, 4096, 4096, 4096, 4096])
                    self.assertEqual(state["writes"][-1],
                                     b"".join(i.to_bytes(8, "little") for i in range(1, 10)))
                self.assertFalse(state["sets"])
                self.assertFalse(state["buffers"])
        self.assertEqual(bootstrap_native_catalog(runtime, 1, 2, 3, 3, table_count=10, **paths), 3)
        self.assertEqual(runtime.assert_buffers, [80, 4096, 8, 26 * 4096, 4096, 4096, 4096, 4096])
        self.assertEqual(state["writes"][-1], b"".join(i.to_bytes(8, "little") for i in range(1, 11)))
        self.assertFalse(state["sets"])
        self.assertFalse(state["buffers"])

    def test_native_growth_owns_temporary_resources(self):
        state = {"buffers": {}, "sets": set(), "failure": None, "pages": 24, "records": 0}
        handles = iter(range(10, 200))

        class Runtime:
            def __call__(self, library, operation, *args):
                if (library, operation) == (11, 6):
                    return 0, state["pages"]
                if (library, operation) == (45, 1):
                    return 0, state["records"]
                if (library, operation) == (18, 1):
                    state["sets"].add(9)
                    return 0, 9
                if (library, operation) == (18, 2):
                    state["sets"].remove(args[0])
                    return 0, 0
                if (library, operation) == (6, 10):
                    if state["failure"] == "allocate" and len(state["buffers"]) == 15:
                        return 13, 0
                    handle = next(handles)
                    state["buffers"][handle] = args[0]
                    return 0, handle
                if (library, operation) == (6, 17):
                    del state["buffers"][args[0]]
                    return 0, 0
                raise AssertionError((library, operation))

            def grow_catalog(self, *args, **kwargs):
                self.actual = (args[3], state["buffers"][args[5]], state["buffers"][args[6]],
                               state["buffers"][args[14]])
                if state["failure"] == "commit":
                    raise NativeCatalogError(53, 1, 12)
                return 3 + (state["failure"] == "wrong_count")

            def grow_empty_catalog(self, *args, **kwargs):
                self.empty_called = True
                return 3

        runtime = Runtime()
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        for invalid in (0, -1, True, BITMAP_CAPACITY + 1):
            with self.assertRaises(ValueError):
                grow_native_catalog(runtime, 1, 2, 3, invalid, 4, **paths)
        for failure in ("allocate", "commit", "wrong_count", None):
            with self.subTest(failure=failure):
                state["failure"] = failure
                if failure:
                    with self.assertRaises(ValueError):
                        grow_native_catalog(runtime, 1, 2, 3, 3, 4, **paths)
                else:
                    self.assertEqual(grow_native_catalog(runtime, 1, 2, 3, 3, 4, **paths), 3)
                    self.assertEqual(runtime.actual, (27, 16, 5 * 4096, 68))
                self.assertFalse(state["sets"])
                self.assertFalse(state["buffers"])
        state["pages"] = BITMAP_CAPACITY + 2
        with self.assertRaisesRegex(ValueError, "bitmap capacity"):
            grow_native_catalog(runtime, 1, 2, 3, 1, 4, **paths)
        self.assertFalse(state["buffers"])
        state["pages"], state["records"] = 24, 1
        runtime.empty_called = False
        with self.assertRaisesRegex(ValueError, "empty tables"):
            _grow_native_catalog(runtime, 1, 2, 3, 3, 0, True, **paths)
        self.assertFalse(runtime.empty_called)
        self.assertFalse(state["buffers"])
        state["records"] = 0
        self.assertEqual(_grow_native_catalog(runtime, 1, 2, 3, 3, 0, True, **paths), 3)
        self.assertTrue(runtime.empty_called)
        self.assertFalse(state["buffers"])

    def test_native_import_releases_owned_resources_after_commit_or_failure(self):
        state = {"buffers": set(), "set_released": False, "records_closed": False,
                 "commit_error": False}

        class Runtime:
            def __call__(self, library, operation, *args):
                if (library, operation) == (11, 6):
                    return 0, 24
                if (library, operation) == (6, 10):
                    handle = max(state["buffers"], default=0) + 1
                    state["buffers"].add(handle)
                    return 0, handle
                if (library, operation) == (6, 17):
                    state["buffers"].remove(args[0])
                    return 0, 0
                if (library, operation) == (18, 3):
                    return 0, 2
                if (library, operation) == (18, 2):
                    state["set_released"] = args[0] == 99
                    return 0, 0
                self.fail(f"unexpected operation {library}:{operation}")

            def write_buffer(self, buffer, data):
                pass

            def commit_catalog(self, *args, **kwargs):
                if state["commit_error"]:
                    raise NativeCatalogError(49, 2, 12)
                return 2

        class Snapshot:
            report = {"tables": {2: {"records": 0}}}

            def records(self):
                try:
                    yield (1, 1, b"record")
                finally:
                    state["records_closed"] = True

        def stage(runtime, records, *args, **kwargs):
            return 99, len(list(records))

        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        with patch("gubid.native_catalog.stage_new_native_catalog", side_effect=stage):
            for commit_error in (False, True):
                state.update(commit_error=commit_error, set_released=False, records_closed=False)
                if commit_error:
                    with self.assertRaises(NativeCatalogError):
                        import_catalog_snapshot(Runtime(), Snapshot(), 1, 2, 3, 10, **paths)
                else:
                    self.assertEqual(import_catalog_snapshot(Runtime(), Snapshot(), 1, 2, 3, 10,
                                                             **paths), 1)
                self.assertTrue(state["set_released"])
                self.assertTrue(state["records_closed"])
                self.assertFalse(state["buffers"])

    def test_native_verification_closes_scan_and_write_set_on_mismatch(self):
        state = {"buffers": set(), "released": False, "closed": False}

        def call(library, operation, *args):
            if (library, operation) == (11, 6):
                return 0, 24
            if (library, operation) == (18, 1):
                return 0, 99
            if (library, operation) == (18, 2):
                state["released"] = args[0] == 99
                return 0, 0
            if (library, operation) == (6, 10):
                handle = max(state["buffers"], default=0) + 1
                state["buffers"].add(handle)
                return 0, handle
            if (library, operation) == (6, 17):
                state["buffers"].remove(args[0])
                return 0, 0
            self.fail(f"unexpected operation {library}:{operation}")

        def scan(*args, **kwargs):
            try:
                yield 1, 1, b"wrong"
                yield 2, 1, b"not reached"
            finally:
                state["closed"] = True

        with CatalogSnapshot(self.path) as snapshot:
            with patch("gubid.native_catalog.iter_native_catalog", side_effect=scan) as iterator:
                with self.assertRaisesRegex(ValueError, "differs"):
                    verify_native_catalog(call, snapshot, 1, 16, max_catalog_records=4, max_catalog_bytes=100)
                self.assertEqual(iterator.call_args.kwargs["max_records"], 4)
                self.assertEqual(iterator.call_args.kwargs["max_total_record_bytes"], 100)
        self.assertTrue(state["released"])
        self.assertTrue(state["closed"])
        self.assertFalse(state["buffers"])

    def test_native_export_counts_nodes_and_never_replaces_destination(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, 100)", [(1,), (2,)])
        records = catalog_snapshot(self.path)
        state = {"buffers": {}, "sets": set(), "sizes": [], "closed": False, "fail": False, "counts": 0}
        handles = iter(range(100, 1000))

        def call(library, operation, *args):
            if (library, operation) == (11, 6):
                return 0, 24
            if (library, operation) == (18, 1):
                handle = next(handles)
                state["sets"].add(handle)
                return 0, handle
            if (library, operation) == (18, 2):
                state["sets"].remove(args[0])
                return 0, 0
            if (library, operation) == (6, 10):
                handle = next(handles)
                state["buffers"][handle] = args[0]
                state["sizes"].append(args[0])
                return 0, handle
            if (library, operation) == (6, 17):
                del state["buffers"][args[0]]
                return 0, 0
            if (library, operation) == (45, 11):
                self.assertEqual(args[3], 2)
                state["counts"] += 1
                return 0, 2
            self.fail(f"unexpected operation {library}:{operation}")

        def scan(*args, **kwargs):
            try:
                for record in records:
                    yield record
                    if state["fail"]:
                        raise ValueError("scan failed")
            finally:
                state["closed"] = True

        destination = self.path.parent / "export.sqlite"
        with patch("gubid.native_catalog.iter_native_catalog", side_effect=scan) as iterator:
            export_native_catalog_sqlite(call, 1, 16, destination, max_catalog_records=3, max_catalog_bytes=100)
            self.assertEqual(export_json(destination), export_json(self.path))
            self.assertEqual(state["counts"], 1)
            self.assertEqual(iterator.call_args.kwargs["max_records"], 3)
            self.assertEqual(iterator.call_args.kwargs["max_total_record_bytes"], 100)
            with self.assertRaisesRegex(ValueError, "record count exceeds"):
                export_native_catalog_sqlite(call, 1, 16, self.path.parent / "too-few.sqlite",
                                             max_catalog_records=1)
            self.assertIn(34, state["sizes"])
            with self.assertRaises(FileExistsError):
                export_native_catalog_sqlite(call, 1, 16, destination)
            self.assertEqual(export_json(destination), export_json(self.path))
            state["fail"] = True
            failed = self.path.parent / "failed.sqlite"
            with self.assertRaisesRegex(ValueError, "scan failed"):
                export_native_catalog_sqlite(call, 1, 16, failed)
            self.assertFalse(failed.exists())
        self.assertTrue(state["closed"])
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])

    def test_native_scan_errors_release_buffers_and_reject_unstable_views(self):
        records = {(1, 1): b"meta", (2, 5): b"node", (9, 2): b"edge"}
        buffers, freed = {}, []
        state = {"count": 3, "read_error": False, "short_read": False, "repeat_key": False,
                 "invalid": False, "scan_error": False, "bad_end": False, "bad_size": False,
                 "bad_header": False, "bad_copied": False, "trailing": False, "short_batch": False,
                 "unsorted_batch": False, "batches": []}

        def call(library, operation, *args):
            if (library, operation) == (49, 1):
                return (17, 0) if state["invalid"] else (0, state["count"])
            if (library, operation) == (45, 15):
                if state["scan_error"]:
                    return 12, 0
                if state["short_batch"]:
                    return 0, 7
                table, previous = args[3:5]
                state["batches"].append((table, previous))
                if state["repeat_key"] and table == 1 and previous:
                    keys = [previous]
                else:
                    keys = [key for t, key in sorted(records) if t == table and key > previous]
                if state["unsorted_batch"] and len(keys) > 1:
                    keys[0], keys[1] = keys[1], keys[0]
                if not keys and state["bad_end"]:
                    return 0, 8193
                output, count = bytearray(8), 0
                for key in keys:
                    data = records[table, key]
                    if len(output) + 24 > 8192:
                        break
                    permitted = len(data) <= args[-1]
                    fits = len(data) <= 8192 - len(output) - 24
                    if permitted and not fits and count:
                        break
                    copied = len(data) if permitted and fits else 0
                    size = 2**63 if state["bad_size"] else len(data)
                    output.extend(key.to_bytes(8, "little") + size.to_bytes(8, "little") +
                                  copied.to_bytes(8, "little") + data[:copied])
                    count += 1
                    if not permitted or not fits:
                        break
                output[:8] = count.to_bytes(8, "little")
                if count and state["bad_header"]:
                    output[:8] = (2**63).to_bytes(8, "little")
                if count and state["bad_copied"]:
                    output[24:32] = (3).to_bytes(8, "little")
                if count and state["trailing"]:
                    output.extend(b"x")
                buffers[args[-2]] = bytes(output)
                return 0, len(output)
            if (library, operation) == (45, 8):
                if state["read_error"]:
                    return 12, 0
                data = records[args[3:5]]
                buffers[args[-2]] = data
                return 0, len(data) - int(state["short_read"])
            if (library, operation) == (6, 10):
                handle = len(freed) + len(buffers) + 1
                buffers[handle] = None
                return 0, handle
            if (library, operation) == (6, 12):
                return 0, buffers[args[0]][args[1]]
            if (library, operation) == (6, 17):
                freed.append(args[0])
                del buffers[args[0]]
                return 0, 0
            self.fail(f"unexpected operation {library}:{operation}")

        def scan(**options):
            return iter_native_catalog(call, *range(1, 10), **options)

        self.assertEqual(list(scan()), [(table, key, data)
                                        for (table, key), data in sorted(records.items())])
        original = dict(records)
        records.clear()
        records.update({(2, key): b"x" for key in range(1, 331)})
        state["count"] = 330
        state["batches"].clear()
        self.assertEqual(list(scan()), [(2, key, b"x") for key in range(1, 331)])
        self.assertEqual([previous for table, previous in state["batches"] if table == 2], [0, 327, 330])
        state["unsorted_batch"] = True
        with self.assertRaisesRegex(ValueError, "key order"):
            list(scan())
        state["unsorted_batch"] = False
        self.assertFalse(buffers)
        records.clear()
        records.update(original)
        state["count"] = 3
        self.assertEqual(len(list(scan(max_records=3))), 3)
        allocated = len(freed)
        with self.assertRaisesRegex(ValueError, "record count exceeds"):
            list(scan(max_records=2))
        self.assertEqual(len(freed), allocated)
        for invalid in (-1, True, 2**63):
            with self.assertRaisesRegex(ValueError, "Maximum catalog records"):
                list(scan(max_records=invalid))
        self.assertFalse(buffers)
        self.assertEqual(len(list(scan(max_total_record_bytes=12))), 3)
        with self.assertRaisesRegex(ValueError, "total record size exceeds"):
            list(scan(max_total_record_bytes=11))
        for invalid in (-1, True, "12"):
            with self.assertRaisesRegex(ValueError, "Maximum total record size"):
                list(scan(max_total_record_bytes=invalid))
        self.assertFalse(buffers)
        records.clear()
        state["count"] = 0
        self.assertEqual(list(scan(max_total_record_bytes=0)), [])
        records[2, 1] = b""
        state["count"] = 1
        self.assertEqual(list(scan(max_total_record_bytes=0)), [(2, 1, b"")])
        records.clear()
        records.update(original)
        state["count"] = 3
        self.assertEqual(list(scan(read_buffer=lambda handle, size: buffers[handle][:size])),
                         [(table, key, data) for (table, key), data in sorted(records.items())])
        iterator = scan()
        next(iterator)
        iterator.close()
        self.assertFalse(buffers)
        for result in (b"", "not bytes"):
            with self.assertRaisesRegex(ValueError, "buffer read"):
                list(scan(read_buffer=lambda handle, size: result))
            self.assertFalse(buffers)
        with self.assertRaisesRegex(RuntimeError, "copy failed"):
            def failed_copy(handle, size):
                raise RuntimeError("copy failed")
            list(scan(read_buffer=failed_copy))
        self.assertFalse(buffers)
        with self.assertRaisesRegex(ValueError, "size limit"):
            list(scan(max_record_bytes=3))
        with self.assertRaisesRegex(ValueError, "nonnegative integer"):
            list(scan(max_record_bytes=True))
        for flag, error in (("repeat_key", ValueError), ("scan_error", NativeCatalogError),
                            ("bad_end", ValueError), ("bad_size", ValueError), ("bad_header", ValueError),
                            ("bad_copied", ValueError), ("trailing", ValueError), ("short_batch", ValueError)):
            with self.subTest(flag=flag):
                state[flag] = True
                with self.assertRaises(error):
                    list(scan())
                state[flag] = False
                self.assertFalse(buffers)
        records[1, 1] = b"x" * 9000
        self.assertEqual(list(scan())[0], (1, 1, b"x" * 9000))
        self.assertEqual(list(scan(max_record_bytes=9000))[0], (1, 1, b"x" * 9000))
        state["read_error"] = True
        with self.assertRaisesRegex(ValueError, "size limit"):
            list(scan(max_record_bytes=8999))
        with self.assertRaisesRegex(ValueError, "total record size exceeds"):
            list(scan(max_total_record_bytes=8999))
        state["read_error"] = False
        for flag, error in (("read_error", NativeCatalogError), ("short_read", ValueError)):
            with self.subTest(flag=flag):
                state[flag] = True
                with self.assertRaises(error):
                    list(scan())
                state[flag] = False
                self.assertFalse(buffers)
        state["count"] = 4
        with self.assertRaisesRegex(ValueError, "count changed"):
            list(scan())
        self.assertFalse(buffers)
        state["invalid"] = True
        iterator = scan()
        with self.assertRaises(NativeCatalogError):
            next(iterator)
        self.assertFalse(buffers)

    def test_native_node_count_validates_view_and_releases_resources(self):
        state = {"buffers": {}, "sets": set(), "invalid": False, "bad_membership": False,
                 "bad_count": False, "count_calls": 0, "lookup_calls": 0, "next_calls": 0}
        handles = iter(range(10, 1000))

        def call(library, operation, *args):
            if (library, operation) == (11, 6):
                return 0, 24
            if (library, operation) == (18, 1):
                state["sets"].add(9)
                return 0, 9
            if (library, operation) == (18, 2):
                state["sets"].remove(args[0])
                return 0, 0
            if (library, operation) == (6, 10):
                handle = next(handles)
                state["buffers"][handle] = bytearray(args[0])
                return 0, handle
            if (library, operation) == (6, 17):
                del state["buffers"][args[0]]
                return 0, 0
            if (library, operation) == (45, 9):
                state["next_calls"] += 1
                raise AssertionError("Node counting must not scan individual keys")
            if (library, operation) == (45, 11):
                state["count_calls"] += 1
                return 0, -1 if state["bad_count"] else 3
            if (library, operation) == (6, 13):
                state["buffers"][args[0]][args[1]] = args[2]
                return 0, 0
            if (library, operation) == (6, 12):
                return 0, state["buffers"][args[0]][args[1]]
            if (library, operation) == (45, 12):
                state["lookup_calls"] += 1
                targets, results = state["buffers"][args[-2]], state["buffers"][args[-1]]
                for index in range(len(results)):
                    key = int.from_bytes(targets[index * 8:index * 8 + 8], "little")
                    results[index] = 2 if state["bad_membership"] else int(key in (2, 5, 10))
                return 0, -1 if state["bad_count"] else 3
            if (library, operation) == (49, 1):
                return (17, 0) if state["invalid"] else (0, 10)
            raise AssertionError((library, operation))

        self.assertEqual(count_native_catalog_nodes(call, 1, 4), 3)
        self.assertEqual((state["count_calls"], state["next_calls"]), (1, 0))
        self.assertEqual(_scan_native_node_count(call, 1, 4, {2, 3, 5, 11}), (3, {2, 5}))
        self.assertEqual((state["lookup_calls"], state["next_calls"]), (1, 0))
        state["bad_membership"] = True
        with self.assertRaisesRegex(ValueError, "membership result"):
            _scan_native_node_count(call, 1, 4, {5})
        state["bad_membership"] = False
        for invalid in (0, -1, True, 2**63):
            with self.subTest(target=invalid), self.assertRaises(ValueError):
                _scan_native_node_count(call, 1, 4, {invalid})
        for flag in ("invalid", "bad_count"):
            state[flag] = True
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                count_native_catalog_nodes(call, 1, 4)
            state[flag] = False
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])

    def test_native_row_lookup_validates_and_releases_resources(self):
        row = {"id": 3, "kind": 7, "intention": "updated", "activated": 1}
        record = encode_catalog_row("raw_nodes", row)[2]
        state = {"buffers": {}, "sets": set(), "presence": 1, "short": False,
                 "bad_read": False, "seen": []}
        handles = iter(range(10, 1000))

        class Runtime:
            def __call__(self, library, operation, *args):
                if (library, operation) == (11, 6):
                    return 0, 24
                if (library, operation) == (18, 1):
                    state["sets"].add(9)
                    return 0, 9
                if (library, operation) == (18, 2):
                    state["sets"].remove(args[0])
                    return 0, 0
                if (library, operation) == (6, 10):
                    handle = next(handles)
                    state["buffers"][handle] = args[0]
                    return 0, handle
                if (library, operation) == (6, 17):
                    del state["buffers"][args[0]]
                    return 0, 0
                if (library, operation) == (49, 1):
                    state["seen"].append("validate")
                    return 0, 7
                if (library, operation) == (45, 13):
                    table, bound = args[3:5]
                    state["seen"].append(("lookup", (table, bound + 1)))
                    found = {0: 0, 1: bound + 1, 2: bound, 3: bound + 2}[state["presence"]]
                    state["buffers"][args[-1]] = found.to_bytes(8, "little")
                    return 0, len(record) if found else 0
                if (library, operation) == (45, 8):
                    state["buffers"][args[-2]] = record
                    return 0, len(record) - int(state["short"])
                raise AssertionError((library, operation))

            def read_buffer(self, buffer, size):
                return b"" if state["bad_read"] else state["buffers"][buffer][:size]

        runtime = Runtime()
        self.assertEqual(get_native_catalog_row(runtime, 1, 4, 3, "raw_nodes", 3), row)
        self.assertEqual(state["seen"][:2], ["validate", ("lookup", (2, 3))])
        state["seen"] = []
        rows = get_native_catalog_rows(runtime, 1, 4, 3, [
            ("raw_nodes", 3), ("raw_nodes", 3)], max_requests=2)
        self.assertEqual(rows, [row, row])
        self.assertEqual(state["seen"], ["validate", ("lookup", (2, 3))])
        rows[0]["intention"] = "changed"
        self.assertEqual(rows[1], row)
        for keys, bound in (([("raw_nodes", 3)], 0), ([("raw_nodes", 3)] * 2, 1)):
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                get_native_catalog_rows(runtime, 1, 4, 3, keys, max_requests=bound)
        for keys in ([("raw_nodes",)], [("raw_nodes", True)], ["bad"]):
            with self.assertRaises(ValueError):
                get_native_catalog_rows(runtime, 1, 4, 3, keys)
        with self.assertRaises(ValueError):
            get_native_catalog_rows(runtime, 1, 4, 3, [], max_requests=True)

        class ShortSecondRead(Runtime):
            reads = 0

            def read_buffer(self, buffer, size):
                self.reads += 1
                return super().read_buffer(buffer, size) if self.reads == 1 else b""

        with self.assertRaisesRegex(ValueError, "buffer read"):
            get_native_catalog_rows(ShortSecondRead(), 1, 4, 3, [("raw_nodes", 3)] * 2)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        state.update(presence=0, seen=[])
        self.assertIsNone(get_native_catalog_row(runtime, 1, 4, 3, "edges", -(2**63)))
        self.assertEqual(state["seen"][-1], ("lookup", (9, 1)))
        state["seen"] = []
        self.assertEqual(get_native_catalog_rows(runtime, 1, 4, 3, [
            ("raw_nodes", 3), ("raw_nodes", 3)], max_requests=2), [None, None])
        self.assertEqual(state["seen"], ["validate", ("lookup", (2, 3))])
        state["presence"] = 3
        self.assertIsNone(get_native_catalog_row(runtime, 1, 4, 3, "raw_nodes", 3, max_record_bytes=0))
        state["seen"] = []
        self.assertEqual(get_native_catalog_rows(runtime, 1, 4, 3, [
            ("raw_nodes", 3), ("edges", -(2**63)), ("raw_nodes", 3)], max_record_bytes=0),
            [None, None, None])
        self.assertEqual(state["seen"], ["validate", ("lookup", (2, 3)), ("lookup", (9, 1))])
        for flag, value in (("presence", 2), ("short", True), ("bad_read", True)):
            state.update(presence=1, short=False, bad_read=False)
            state[flag] = value
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                get_native_catalog_row(runtime, 1, 4, 3, "raw_nodes", 3)
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
        state.update(presence=1, short=False, bad_read=False)
        with self.assertRaisesRegex(ValueError, "size limit"):
            get_native_catalog_row(runtime, 1, 4, 3, "raw_nodes", 3, max_record_bytes=0)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])

    def test_native_logical_scans_order_bounds_and_cleanup(self):
        edge_ids = (-(2**63), -7, 0, 5, 2**63 - 1)
        edge_rows = {edge: {"id": edge, "source_id": 0, "target_id": 1, "kind": 1, "position": 0}
                     for edge in edge_ids}
        node_rows = {key: {"id": key, "kind": 7, "intention": str(key), "activated": 1}
                     for key in (2, 5, 10)}
        state = {"buffers": {}, "sets": set(), "repeat": False, "bad_read": False,
                 "invalid": False, "validations": 0, "scans": []}
        handles = iter(range(10, 100000))

        class Runtime:
            def __call__(self, library, operation, *args):
                if (library, operation) == (11, 6):
                    return 0, 24
                if (library, operation) == (18, 1):
                    state["sets"].add(9)
                    return 0, 9
                if (library, operation) == (18, 2):
                    state["sets"].remove(args[0])
                    return 0, 0
                if (library, operation) == (6, 10):
                    handle = next(handles)
                    state["buffers"][handle] = None
                    return 0, handle
                if (library, operation) == (6, 17):
                    del state["buffers"][args[0]]
                    return 0, 0
                if (library, operation) in ((49, 1), (57, 1)):
                    state["validations"] += 1
                    if state["invalid"]:
                        return 17, 0
                    return 0, len(edge_rows) + len(node_rows)
                if (library, operation) == (48, 7):
                    state["buffers"][args[4]] = encode_catalog_row("edges", edge_rows[edge_ids[0]])[2]
                    return 0, 1
                if (library, operation) == (48, 5):
                    previous = args[3]
                    edge = previous if state["repeat"] and previous in edge_rows else next(
                        (key for key in edge_ids if key > previous), None)
                    if edge is None:
                        return 0, 0
                    state["buffers"][args[4]] = encode_catalog_row("edges", edge_rows[edge])[2]
                    return 0, 1
                if (library, operation) == (45, 9):
                    return 0, next((key for key in node_rows if key > args[4]), 0)
                if library == 45 and operation in (15, 16):
                    physical, previous = args[3:5]
                    state["scans"].append((physical, previous, operation))
                    if physical == 2:
                        encoded = {key: encode_catalog_row("raw_nodes", row)[2]
                                   for key, row in node_rows.items()}
                    else:
                        encoded = {}
                        for row in edge_rows.values():
                            table, key, data = encode_catalog_row("edges", row)
                            if table == physical:
                                encoded[key] = data
                    if operation == 16:
                        keys = sorted((key for key in encoded if previous == 0 or key < previous), reverse=True)
                    else:
                        keys = sorted(key for key in encoded if key > previous)
                    if state["repeat"] and previous in encoded:
                        keys = [previous]
                    output, count = bytearray(8), 0
                    for key in keys:
                        data = encoded[key]
                        if len(output) + 24 > 8192:
                            break
                        permitted = len(data) <= args[-1]
                        fits = len(data) <= 8192 - len(output) - 24
                        if permitted and not fits and count:
                            break
                        copied = len(data) if permitted and fits else 0
                        output.extend(key.to_bytes(8, "little") + len(data).to_bytes(8, "little") +
                                      copied.to_bytes(8, "little") + data[:copied])
                        count += 1
                        if not permitted or not fits:
                            break
                    output[:8] = count.to_bytes(8, "little")
                    state["buffers"][args[-2]] = bytes(output)
                    return 0, len(output)
                if (library, operation) == (45, 11):
                    return 0, len(node_rows)
                if (library, operation) == (45, 7):
                    return 0, len(encode_catalog_row("raw_nodes", node_rows[args[4]])[2])
                if (library, operation) == (45, 8):
                    data = encode_catalog_row("raw_nodes", node_rows[args[4]])[2]
                    state["buffers"][args[-2]] = data
                    return 0, len(data)
                raise AssertionError((library, operation))

            def read_buffer(self, buffer, size):
                return b"" if state["bad_read"] else state["buffers"][buffer]

        runtime = Runtime()
        def scan(table, **bounds):
            return iter_native_catalog_rows(runtime, 1, 4, 3, table, **bounds)

        self.assertEqual([row["id"] for row in scan("edges")], list(edge_ids))
        self.assertEqual([row["id"] for row in scan("edges", lower=-7, upper=5)], [-7, 0])
        self.assertEqual([row["id"] for row in scan("edges", lower=2**63 - 1)], [2**63 - 1])
        bounds = (None, -(2**63), -(2**63) + 1, -8, -7, -6, -1, 0, 1, 5, 6, 2**63 - 1)
        for lower in bounds:
            for upper in bounds:
                with self.subTest(lower=lower, upper=upper):
                    expected = [edge for edge in edge_ids
                                if (lower is None or edge >= lower) and (upper is None or edge < upper)]
                    self.assertEqual([row["id"] for row in scan("edges", lower=lower, upper=upper,
                                                                  max_record_bytes=56)], expected)
        self.assertEqual(list(scan("edges", lower=-(2**63), upper=-(2**63), max_record_bytes=0)), [])
        with self.assertRaisesRegex(ValueError, "size limit"):
            list(scan("edges", upper=-(2**63), max_record_bytes=55))
        original_edges, original_ids = dict(edge_rows), edge_ids
        edge_ids = (-(2**63), *range(-300, 0), 0, *range(1, 301), 2**63 - 1)
        edge_rows.clear()
        edge_rows.update({edge: {"id": edge, "source_id": 0, "target_id": 1, "kind": 1, "position": 0}
                          for edge in edge_ids})
        state["scans"].clear()
        self.assertEqual([row["id"] for row in scan("edges")], list(edge_ids))
        self.assertLessEqual(len([item for item in state["scans"] if item[0] == 8]), 4)
        self.assertLessEqual(len([item for item in state["scans"] if item[0] == 3]), 4)
        edge_rows.clear()
        edge_rows.update(original_edges)
        edge_ids = original_ids
        self.assertEqual([row["id"] for row in scan("raw_nodes", lower=3, upper=10)], [5])
        self.assertEqual(list(scan("raw_nodes", lower=5, upper=5)), [])
        with closing(scan("edges")) as records:
            self.assertEqual(next(records)["id"], -(2**63))
        with closing(scan("raw_nodes")) as records:
            self.assertEqual(next(records)["id"], 2)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        for flag in ("repeat", "bad_read"):
            state[flag] = True
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                list(scan("edges"))
            state[flag] = False
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
        for bounds in ({"lower": True}, {"upper": 2**63}, {"max_record_bytes": 55}):
            with self.assertRaises(ValueError):
                list(scan("edges", **bounds))
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
        limit = len(encode_catalog_row("raw_nodes", node_rows[5])[2])
        node_rows[10]["intention"] = "x" * 100
        self.assertEqual([row["id"] for row in scan("raw_nodes", lower=3, upper=10, max_record_bytes=limit)], [5])
        with self.assertRaisesRegex(ValueError, "size limit"):
            list(scan("raw_nodes", lower=3, max_record_bytes=limit))
        rows, next_lower = search_native_nodes(runtime, 1, 4, max_results=1, max_record_bytes=limit)
        self.assertEqual(([row["id"] for row in rows], next_lower), ([2], 5))
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        node_rows[10]["intention"] = "10"
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                state["validations"] = 0
                rows, next_lower = search_native_nodes(runtime, 1, 4, max_results=1,
                                                       table_count=table_count)
                self.assertEqual([row["id"] for row in rows], [2])
                self.assertEqual(next_lower, 5)
                self.assertEqual(state["validations"], 1)
                with self.assertRaisesRegex(ValueError, "scanned node count"):
                    search_native_nodes(runtime, 1, 4, max_results=1, max_scanned_nodes=1,
                                        table_count=table_count)
                rows, next_lower = search_native_nodes(runtime, 1, 4, max_results=1,
                                                       max_scanned_nodes=2, table_count=table_count)
                self.assertEqual(([row["id"] for row in rows], next_lower), ([2], 5))
                with self.assertRaisesRegex(ValueError, "scanned node count"):
                    search_native_nodes(runtime, 1, 4, max_results=1, intention="10",
                                        max_scanned_nodes=2, table_count=table_count)
                rows, next_lower = search_native_nodes(runtime, 1, 4, max_results=1, intention="10",
                                                       max_scanned_nodes=3, table_count=table_count)
                self.assertEqual(([row["id"] for row in rows], next_lower), ([10], None))
                self.assertEqual(search_native_nodes(runtime, 1, 4, max_results=1, lower=5, upper=5,
                                                     max_scanned_nodes=0, table_count=table_count), ([], None))
                self.assertFalse(state["buffers"])
                self.assertFalse(state["sets"])
                state["validations"] = 0
                metadata = {"entry_function_id": 2}
                node = {"id": 2, "kind": 7, "intention": "2", "activated": 1}
                records = [metadata, node] + [None] * (5 if table_count == 10 else 4)
                with patch("gubid.native_catalog._read_validated_native_rows", return_value=records):
                    result = inspect_native_nodes(runtime, 1, 4, [2, 2], table_count=table_count)
                self.assertEqual([item["node"] for item in result], [node, node])
                self.assertTrue(result[0]["entry"])
                self.assertEqual(state["validations"], 1)
                self.assertFalse(state["buffers"])
                self.assertFalse(state["sets"])
                with patch("gubid.native_catalog._read_validated_native_rows", return_value=records):
                    with self.assertRaisesRegex(ValueError, "exceeds limit"):
                        inspect_native_nodes(runtime, 1, 4, [1], max_edges=2, table_count=table_count)
                self.assertFalse(state["buffers"])
                self.assertFalse(state["sets"])
                state["validations"] = 0
                with patch("gubid.native_catalog._read_validated_native_rows", return_value=[node]):
                    self.assertEqual(native_outgoing_edges(runtime, 1, 4, 3, 2, table_count=table_count), [])
                self.assertEqual(state["validations"], 1)
                self.assertFalse(state["buffers"])
                self.assertFalse(state["sets"])
                state["invalid"] = True
                try:
                    for read in (
                        lambda: search_native_nodes(runtime, 1, 4, max_results=1,
                                                    lower=5, upper=5, table_count=table_count),
                        lambda: inspect_native_nodes(runtime, 1, 4, [2], table_count=table_count),
                        lambda: native_outgoing_edges(runtime, 1, 4, 3, 2, table_count=table_count),
                    ):
                        with self.assertRaises(NativeCatalogError):
                            read()
                        self.assertFalse(state["buffers"])
                        self.assertFalse(state["sets"])
                finally:
                    state["invalid"] = False

    def test_native_graph_queries_order_filter_and_bound_results(self):
        state = {"closed": 0, "views": 0}
        rows = [
            {"id": 0, "source_id": 0, "target_id": 3, "kind": 1, "position": 5},
            {"id": -1, "source_id": 0, "target_id": 3, "kind": 1, "position": -2},
            {"id": 3, "source_id": 2, "target_id": 3, "kind": 2, "position": 1},
            {"id": 2, "source_id": 2, "target_id": 3, "kind": 1, "position": 1},
            {"id": 1, "source_id": 2, "target_id": 4, "kind": 2, "position": -1},
        ]

        def scan(*args, **kwargs):
            try:
                yield from rows
            finally:
                state["closed"] += 1

        @contextmanager
        def view(*args, **kwargs):
            state["views"] += 1
            try:
                yield (), ()
            finally:
                state["views"] -= 1

        def lookup(call, common, buffers, requests, max_record_bytes, **kwargs):
            key = requests[0][2]
            return [{"id": key} if key in (2, 3, 4) else None]

        with patch("gubid.native_catalog._validated_native_read", side_effect=view), \
             patch("gubid.native_catalog._iter_validated_native_rows", side_effect=scan), \
             patch("gubid.native_catalog._read_validated_native_rows", side_effect=lookup):
            outgoing = native_outgoing_edges(None, 1, 4, 3, 2)
            self.assertEqual([edge["id"] for edge in outgoing], [1, 2, 3])
            self.assertEqual([edge["id"] for edge in native_outgoing_edges(
                None, 1, 4, 3, 0)], [-1, 0])
            incoming = native_incoming_edges(None, 1, 4, 3, 3)
            self.assertEqual([edge["id"] for edge in incoming], [-1, 0, 2, 3])
            self.assertEqual([edge["id"] for edge in native_incoming_edges(
                None, 1, 4, 3, 3, kind=2)], [3])
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                native_incoming_edges(None, 1, 4, 3, 3, max_edges=1)
            self.assertEqual(state["closed"], 5)
            for node, is_incoming, kind, expected in (
                (2, False, None, [1, 2, 3]), (3, True, None, [-1, 0, 2, 3]),
                (3, True, 2, [3]), (0, False, 2, []),
            ):
                cursor, found = None, []
                while True:
                    page, cursor = native_graph_edges_page(
                        None, 1, 4, 3, node, incoming=is_incoming, kind=kind, max_results=1, cursor=cursor)
                    found.extend(edge["id"] for edge in page)
                    if cursor is None:
                        break
                self.assertEqual(found, expected)
            with self.assertRaisesRegex(ValueError, "scanned edge count"):
                native_graph_edges_page(None, 1, 4, 3, 2, max_results=1, max_scanned_edges=4)
            for options in ({"max_results": 0}, {"max_results": True},
                            {"max_results": 1, "cursor": [0]},
                            {"max_results": 1, "cursor": [0, False]},
                            {"max_results": 1, "incoming": True, "cursor": [-1, 0, 0]}):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    native_graph_edges_page(None, 1, 4, 3, 2, **options)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                native_graph_edges_page(None, 1, 4, 3, 99, max_results=1)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                native_outgoing_edges(None, 1, 4, 3, 99)
            for value in (True, -1, 2**63):
                with self.assertRaises(ValueError):
                    native_outgoing_edges(None, 1, 4, 3, value)
            with self.assertRaises(ValueError):
                native_incoming_edges(None, 1, 4, 3, 0)
            with self.assertRaises(ValueError):
                native_outgoing_edges(None, 1, 4, 3, 0, kind=True)
            with self.assertRaises(ValueError):
                native_outgoing_edges(None, 1, 4, 3, 0, max_edges=True)
            rows[:] = [
                {"id": edge, "source_id": 0, "target_id": 3, "kind": 1, "position": -(2**63)}
                for edge in (2**63 - 1, 0, -(2**63), -1)
            ]
            cursor, found = None, []
            while True:
                page, cursor = native_graph_edges_page(None, 1, 4, 3, 0, max_results=1, cursor=cursor)
                found.extend(item["id"] for item in page)
                if cursor is None:
                    break
            self.assertEqual(found, [-(2**63), -1, 0, 2**63 - 1])
            self.assertEqual(state["views"], 0)

    def test_native_graph_snapshot_indexes_once_and_releases_workspaces(self):
        state = {"views": 0, "validations": 0, "closed": []}
        nodes = [
            {"id": 1, "kind": 1, "intention": "alpha", "activated": 1},
            {"id": 2, "kind": 2, "intention": "beta", "activated": 0},
            {"id": 3, "kind": 1, "intention": "alpha", "activated": 1},
        ]
        edges = [
            {"id": 2**63 - 1, "source_id": 1, "target_id": 3, "kind": 1, "position": 0},
            {"id": -(2**63), "source_id": 1, "target_id": 3, "kind": 2, "position": 0},
            {"id": 0, "source_id": 0, "target_id": 3, "kind": 1, "position": -1},
            {"id": -1, "source_id": 2, "target_id": 3, "kind": 1, "position": 0},
            {"id": 1, "source_id": 3, "target_id": 3, "kind": 2, "position": 0},
        ]

        @contextmanager
        def view(*args, **kwargs):
            state["validations"] += 1
            state["views"] += 1
            try:
                yield (), ()
            finally:
                state["views"] -= 1

        def scan(call, common, buffers, table, *args, **kwargs):
            try:
                yield from nodes if table == "raw_nodes" else edges
            finally:
                state["closed"].append(table)

        with patch("gubid.native_catalog._validated_native_read", side_effect=view), \
             patch("gubid.native_catalog._iter_validated_native_rows", side_effect=scan):
            with NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5) as snapshot:
                self.assertEqual((state["validations"], state["views"]), (1, 0))
                first, cursor = snapshot.edges_page(1, max_results=1)
                self.assertEqual(([row["id"] for row in first], cursor), ([-(2**63)], (0, 2**63 - 1)))
                first[0]["id"] = 42
                self.assertEqual(snapshot.edges_page(1, max_results=1)[0][0]["id"], -(2**63))
                second, cursor = snapshot.edges_page(1, max_results=1, cursor=cursor)
                self.assertEqual(([row["id"] for row in second], cursor), ([2**63 - 1], None))
                self.assertEqual([row["id"] for row in snapshot.edges_page(
                    3, incoming=True, kind=1, max_results=5)[0]], [0, 2**63 - 1, -1])
                self.assertEqual([row["id"] for row in snapshot.edges_page(3, max_results=5)[0]], [1])
                with self.assertRaisesRegex(ValueError, "does not exist"):
                    snapshot.edges_page(99, max_results=1)
                with self.assertRaisesRegex(ValueError, "without node summaries"):
                    snapshot.nodes_page(max_results=1)
                self.assertEqual(state["validations"], 1)
            self.assertEqual(state["closed"], ["raw_nodes", "edges"])
            snapshot.close()
            with self.assertRaisesRegex(RuntimeError, "closed"):
                snapshot.edges_page(1, max_results=1)
            with self.assertRaisesRegex(RuntimeError, "closed"):
                snapshot.__enter__()
            with NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5,
                                         include_nodes=True) as snapshot:
                page, cursor = snapshot.nodes_page(kind=1, intention="alpha", max_results=1,
                                                   max_scanned_nodes=3)
                self.assertEqual(([row["id"] for row in page], cursor), ([1], 3))
                page[0]["intention"] = "changed"
                self.assertEqual(snapshot.nodes_page(max_results=1)[0][0]["intention"], "alpha")
                self.assertEqual([row["id"] for row in snapshot.nodes_page(
                    lower=cursor, kind=1, max_results=2)[0]], [3])
                self.assertEqual(snapshot.nodes_page(lower=3, upper=2, max_results=1), ([], None))
                with self.assertRaisesRegex(ValueError, "scanned node count"):
                    snapshot.nodes_page(kind=1, max_results=1, max_scanned_nodes=2)
                self.assertEqual(snapshot.nodes_page(activated=0, max_results=2)[0][0]["id"], 2)
                self.assertEqual(snapshot.edges_page(1, max_results=1)[0][0]["id"], -(2**63))
            with self.assertRaisesRegex(RuntimeError, "closed"):
                snapshot.nodes_page(max_results=1)
            with self.assertRaisesRegex(ValueError, "node count exceeds"):
                NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=2, max_edges=5)
            with self.assertRaisesRegex(ValueError, "edge count exceeds"):
                NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=4)
            self.assertEqual((state["views"], state["closed"][-2:]), (0, ["raw_nodes", "edges"]))
            with NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5,
                                         include_nodes=True, include_edges=False) as snapshot:
                self.assertEqual([row["id"] for row in snapshot.nodes_page(max_results=3)[0]], [1, 2, 3])
                with self.assertRaisesRegex(ValueError, "without edge indexes"):
                    snapshot.edges_page(1, max_results=1)
                self.assertIsNone(snapshot._outgoing)
                self.assertIsNone(snapshot._incoming)
            self.assertEqual((state["views"], state["closed"][-2:]), (0, ["raw_nodes", "edges"]))
            with self.assertRaisesRegex(ValueError, "edge count exceeds"):
                NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=4,
                                        include_nodes=True, include_edges=False)
            nodes[0]["intention"] = "é"
            with NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5,
                                         include_nodes=True, max_node_intention_bytes=11) as snapshot:
                self.assertEqual(snapshot.nodes_page(max_results=3)[0][0]["intention"], "é")
            with self.assertRaisesRegex(ValueError, "node intention bytes exceed"):
                NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5,
                                        include_nodes=True, max_node_intention_bytes=10)
            self.assertEqual((state["views"], state["closed"][-1]), (0, "raw_nodes"))
            for node in nodes:
                node["intention"] = ""
            with NativeGraphReadSnapshot(None, 1, 4, 3, max_nodes=3, max_edges=5,
                                         include_nodes=True, max_node_intention_bytes=0) as snapshot:
                self.assertEqual(len(snapshot.nodes_page(max_results=3)[0]), 3)
            for options in ({"max_nodes": None, "max_edges": 5}, {"max_nodes": 3, "max_edges": True},
                            {"max_nodes": 3, "max_edges": 5, "include_nodes": 1},
                            {"max_nodes": 3, "max_edges": 5, "include_edges": 1},
                            {"max_nodes": 3, "max_edges": 5, "max_node_intention_bytes": 1},
                            {"max_nodes": 3, "max_edges": 5, "include_nodes": True,
                             "max_node_intention_bytes": True},
                            {"max_nodes": 3, "max_edges": 5, "include_nodes": True,
                             "max_node_intention_bytes": -1}):
                with self.assertRaises(ValueError):
                    NativeGraphReadSnapshot(None, 1, 4, 3, **options)

    def test_native_snapshot_pages_match_sqlite_on_signed_tied_graph(self):
        rng = random.Random(773)
        nodes = [{"id": node, "kind": node % 3, "intention": ("é" if node % 2 else "beta"),
                  "activated": node % 2} for node in range(1, 10)]
        ids = [-(2**63), -1, 0, 1, 2**63 - 1, *range(-12, -1), *range(2, 15)]
        edges = [{"id": edge, "source_id": rng.randrange(10), "target_id": rng.randrange(1, 10),
                  "kind": rng.randrange(1, 3), "position": rng.choice([-(2**63), -1, 0, 0, 1, 2**63 - 1])}
                 for edge in ids]
        for edge in edges:
            if edge["source_id"] == 0:
                edge["kind"] = 1
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (:id, :kind, :intention, :activated)", nodes)
            conn.executemany("INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (:id, :source_id, :target_id, :kind, :position)", edges)
        rng.shuffle(nodes)
        rng.shuffle(edges)

        @contextmanager
        def view(*args, **kwargs):
            yield (), ()

        def scan(call, common, buffers, table, *args, **kwargs):
            yield from nodes if table == "raw_nodes" else edges

        with patch("gubid.native_catalog._validated_native_read", side_effect=view), \
             patch("gubid.native_catalog._iter_validated_native_rows", side_effect=scan), \
             GraphReadSnapshot(self.path) as sqlite_view, \
             NativeGraphReadSnapshot(None, 1, 4, len(nodes), max_nodes=len(nodes),
                                     max_edges=len(edges), include_nodes=True) as native_view:
            for incoming in (False, True):
                for node_id in range(1 if incoming else 0, 10):
                    for kind in (None, 1, 2):
                        cursor = None
                        while True:
                            options = {"incoming": incoming, "kind": kind, "max_results": 2, "cursor": cursor}
                            expected = sqlite_view.edges_page(node_id, **options)
                            self.assertEqual(native_view.edges_page(node_id, **options), expected)
                            for limit in (0, 1, 2, 4, len(edges)):
                                bounded = {**options, "max_scanned_edges": limit}
                                try:
                                    limited = sqlite_view.edges_page(node_id, **bounded)
                                except ValueError:
                                    with self.assertRaisesRegex(ValueError, "scanned edge count"):
                                        native_view.edges_page(node_id, **bounded)
                                else:
                                    self.assertEqual(native_view.edges_page(node_id, **bounded), limited)
                            cursor = expected[1]
                            if cursor is None:
                                break
            for options in ({"kind": 1}, {"activated": 1}, {"intention": "é"}, {"lower": 3, "upper": 8},
                            {"kind": 2, "intention": "beta"}, {"lower": 8, "upper": 3}):
                for limit in (0, 1, 2, 4, len(nodes)):
                    query = {**options, "max_results": 2, "max_scanned_nodes": limit}
                    try:
                        expected = sqlite_view.nodes_page(**query)
                    except ValueError:
                        with self.assertRaisesRegex(ValueError, "scanned node count"):
                            native_view.nodes_page(**query)
                    else:
                        self.assertEqual(native_view.nodes_page(**query), expected)
                lower = options.get("lower")
                while True:
                    query = {**options, "lower": lower, "max_results": 2}
                    expected = sqlite_view.nodes_page(**query)
                    self.assertEqual(native_view.nodes_page(**query), expected)
                    lower = expected[1]
                    if lower is None:
                        break

    def test_native_edits_are_atomic_and_handle_signed_edge_keys(self):
        state = {"buffers": {}, "sets": set(), "staged": 0, "calls": [], "failure": None,
                 "commit": 0}
        handles = iter(range(10, 1000))

        class Runtime:
            def __call__(self, library, operation, *args):
                state["calls"].append((library, operation, *args))
                if (library, operation) == (11, 6):
                    return 0, 24
                if (library, operation) == (18, 1):
                    state["sets"].add(9)
                    return 0, 9
                if (library, operation) == (18, 2):
                    state["sets"].remove(args[0])
                    return 0, 0
                if (library, operation) == (18, 3):
                    return 0, state["staged"]
                if (library, operation) == (6, 10):
                    handle = next(handles)
                    state["buffers"][handle] = args[0]
                    return 0, handle
                if (library, operation) == (6, 17):
                    del state["buffers"][args[0]]
                    return 0, 0
                if library == 51:
                    if state["failure"] == "capacity":
                        return 0, -1
                    if operation in (1, 2):
                        state["staged"] = 2
                        return 0, 0
                    if operation in (3, 4):
                        deleted = int(args[3] != 4)
                        if deleted:
                            state["staged"] = 2
                        return 0, deleted
                if (library, operation) == (49, 1):
                    if state["failure"] == "validate":
                        return 12, 0
                    return 0, 5
                raise AssertionError((library, operation))

            def write_buffer(self, buffer, data):
                if state["failure"] == "copy":
                    raise ValueError("copy failed")

            def commit_catalog(self, *args, **kwargs):
                state["commit"] += 1
                if state["failure"] == "commit":
                    raise NativeCatalogError(49, 2, 12)
                return 1 if state["failure"] == "wrong_count" else state["staged"]

        runtime = Runtime()
        paths = {"directory_path": "/tmp", "database_name": "database",
                 "temporary_name": "temporary", "journal_name": "journal"}
        edits = [{"op": "put", "table": 9, "key": 1, "data": b"node"},
                 {"op": "delete", "table": 9, "key": 2},
                 {"op": "delete", "table": 4, "key": 7}]
        result = apply_native_catalog_edits(runtime, edits, 1, 2, 3, 4, 5, **paths)
        self.assertEqual(result, {"puts": 1, "deleted": 1, "missing": 1, "staged_pages": 2})
        edge_put = next(call for call in state["calls"] if call[:2] == (51, 2))
        edge_delete = next(call for call in state["calls"] if call[:2] == (51, 4))
        self.assertEqual(edge_put[5], -(2**63))
        self.assertEqual(edge_delete[5], 0)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        for failure in (None, "validate", "capacity"):
            state.update(failure=failure, staged=0, calls=[], commit=0)
            preview_edits = [{"op": "delete", "table": "edges", "key": 0}]
            with patch("gubid.native_catalog._native_edit_node_counts", return_value=(5, 5)):
                if failure is None:
                    preview = preview_structured_native_catalog_edits(runtime, preview_edits, 1, 4)
                    self.assertEqual(preview, {"original_nodes": 5, "final_nodes": 5,
                                               "puts": 0, "deleted": 1, "missing": 0, "staged_pages": 2})
                    self.assertTrue(any(call[:2] == (49, 1) for call in state["calls"]))
                else:
                    with self.assertRaises(ValueError):
                        preview_structured_native_catalog_edits(runtime, preview_edits, 1, 4)
            self.assertEqual(state["commit"], 0)
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
        for failure in ("copy", "capacity", "commit", "wrong_count"):
            state.update(failure=failure, staged=0, calls=[], commit=0)
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                apply_native_catalog_edits(runtime, edits, 1, 2, 3, 4, 5, **paths)
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
            if failure in ("copy", "capacity"):
                self.assertEqual(state["commit"], 0)
        state.update(failure=None, staged=0, calls=[], commit=0)
        with patch("gubid.native_catalog._validate_catalog_semantics",
                   side_effect=ValueError("Invalid program")):
            with self.assertRaisesRegex(ValueError, "Invalid program"):
                apply_native_catalog_edits(runtime, edits, 1, 2, 3, 4, 5,
                                           semantic_profile="executable", **paths)
        self.assertEqual(state["commit"], 0)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        executable = self.path.parent / "semantic-valid.sqlite"
        create_example(executable)
        state.update(failure=None, staged=0, calls=[], commit=0)
        with CatalogSnapshot(executable) as snapshot, \
             patch("gubid.native_catalog.iter_native_catalog", side_effect=lambda *a, **k: snapshot.records()):
            apply_native_catalog_edits(runtime, edits, 1, 2, 3, 4, 5,
                                       semantic_profile="executable", **paths)
        self.assertEqual(state["commit"], 1)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        state.update(failure=None, staged=0, calls=[], commit=0)
        with CatalogSnapshot(executable) as snapshot, \
             patch("gubid.native_catalog.iter_native_catalog", side_effect=lambda *a, **k: snapshot.records()), \
             patch("gubid.native_catalog._native_edit_node_counts", return_value=(5, 5)):
            preview = preview_structured_native_catalog_edits(
                runtime, [{"op": "delete", "table": "edges", "key": 0}], 1, 4,
                semantic_profile="executable")
        self.assertEqual(preview["staged_pages"], 2)
        self.assertEqual(state["commit"], 0)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])
        state.update(failure=None, staged=0, calls=[], commit=0)
        result = apply_native_catalog_edits(runtime, [], 1, 2, 3, 4, 5, **paths)
        self.assertEqual(result["staged_pages"], 0)
        self.assertEqual(state["commit"], 0)
        self.assertTrue(any(call[:2] == (49, 1) for call in state["calls"]))
        for bad in ({"op": "delete", "table": 9, "key": 3},
                    {"op": "put", "table": 2, "key": 1, "data": "not bytes"},
                    {"op": "put", "table": 2, "key": 1, "data": b"a", "extra": 1}):
            state.update(staged=0, calls=[], commit=0)
            with self.assertRaises(ValueError):
                apply_native_catalog_edits(runtime, [bad], 1, 2, 3, 4, 5, **paths)
            self.assertEqual(state["commit"], 0)
            self.assertFalse(state["buffers"])
            self.assertFalse(state["sets"])
        byte_node = bytearray(encode_catalog_row("raw_nodes", {
            "id": 1, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "", "activated": 1})[2])
        byte_node[16:24] = int(NodeKind.BYTES_CONSTANT).to_bytes(8, "little")
        state.update(staged=0, calls=[], commit=0)
        with self.assertRaisesRegex(ValueError, "does not support byte literals"):
            apply_native_catalog_edits(runtime, [{"op": "put", "table": 2, "key": 1,
                                                  "data": bytes(byte_node)}], 1, 2, 3, 4, 5, **paths)
        self.assertEqual(state["commit"], 0)
        self.assertFalse(state["buffers"])
        self.assertFalse(state["sets"])

    def test_native_staging_validates_order_and_releases_temporary_buffers(self):
        state = {"buffers": {}, "staged": [], "capacity": False, "dirty": False,
                 "occupied": False, "wrong_count": False, "sets": set()}
        next_handle = iter(range(100, 1000))

        def call(library, operation, *args):
            if (library, operation) == (18, 1):
                state["sets"].add(99)
                return 0, 99
            if (library, operation) == (18, 2):
                state["sets"].remove(args[0])
                return 0, 0
            if (library, operation) == (18, 3):
                return 0, int(state["dirty"])
            if (library, operation) == (45, 9):
                return 0, int(state["occupied"])
            if (library, operation) == (6, 10):
                handle = next(next_handle)
                state["buffers"][handle] = bytearray(args[0])
                return 0, handle
            if (library, operation) == (6, 13):
                state["buffers"][args[0]][args[1]] = args[2]
                return 0, 0
            if (library, operation) == (6, 17):
                del state["buffers"][args[0]]
                return 0, 0
            if (library, operation) in ((51, 1), (51, 2)):
                if state["capacity"]:
                    return 0, -1
                identity = args[3:5] if operation == 1 else (args[3],)
                source = args[5] if operation == 1 else args[4]
                state["staged"].append((identity, bytes(state["buffers"][source])))
                return 0, 0
            if (library, operation) == (49, 1):
                return 0, len(state["staged"]) + int(state["wrong_count"])
            self.fail(f"unexpected operation {library}:{operation}")

        def stage(records):
            return stage_native_catalog(call, records, *range(1, 16))

        records = [(1, 1, b"metadata"), (3, 5, b"positive"), (8, 7, b"negative"),
                   (9, 1, b"minimum"), (9, 2, b"zero")]
        self.assertEqual(stage(iter(records)), 5)
        self.assertEqual(state["staged"], [((1, 1), b"metadata"), ((5,), b"positive"),
                                          ((-7,), b"negative"), ((-(2**63),), b"minimum"),
                                          ((0,), b"zero")])
        self.assertFalse(state["buffers"])
        for flag, error in (("capacity", NativeCatalogCapacityError),
                            ("dirty", ValueError), ("occupied", ValueError),
                            ("wrong_count", ValueError)):
            with self.subTest(flag=flag):
                state["staged"].clear()
                state[flag] = True
                with self.assertRaises(error):
                    stage(iter(records))
                state[flag] = False
                self.assertFalse(state["buffers"])
        state["staged"].clear()
        with self.assertRaisesRegex(ValueError, "unordered"):
            stage(iter([records[0], records[0]]))
        self.assertEqual(len(state["staged"]), 1)
        self.assertFalse(state["buffers"])
        with self.assertRaisesRegex(ValueError, "special edge"):
            stage(iter([(9, 3, b"bad")]))
        def failed_write(buffer, data):
            raise RuntimeError("copy failed")
        with self.assertRaisesRegex(RuntimeError, "copy failed"):
            stage_native_catalog(call, iter(records), *range(1, 16), write_buffer=failed_write)
        self.assertFalse(state["buffers"])
        state["staged"].clear()
        write_set, count = stage_new_native_catalog(call, iter(records), 1, 16, *range(2, 16))
        self.assertEqual((write_set, count, state["sets"]), (99, 5, {99}))
        call(18, 2, write_set)
        state["staged"].clear()
        with self.assertRaisesRegex(ValueError, "unordered"):
            stage_new_native_catalog(call, iter([records[0], records[0]]), 1, 16, *range(2, 16))
        self.assertFalse(state["sets"])
        self.assertFalse(state["buffers"])

    def test_sizes_signed_edges_and_does_not_change_source(self):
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
        self.assertEqual(
            (MAX_INLINE, OVERFLOW_CAPACITY, BITMAP_CAPACITY, ROUTING_CAPACITY),
            (GENERATED_MAX_INLINE, GENERATED_OVERFLOW_CAPACITY, GENERATED_BITMAP_CAPACITY, MAX_ENTRIES))
        result = subprocess.run([sys.executable, "-m", "gubid", "migration-preflight", str(self.path)],
                                capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertFalse(json.loads(result.stdout)["migration_supported"])

    def test_detects_necessary_routing_capacity_exhaustion(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, 100, ?)",
                                   ((node_id, "x" * 3976) for node_id in range(1, 256)))
        report = migration_preflight(self.path)
        self.assertEqual(report["tables"][2]["minimum_leaves"], 255)
        self.assertTrue(any("single routing-page capacity" in issue for issue in report["issues"]))

    def test_multi_bitmap_preflight_removes_only_single_bitmap_limit(self):
        destination = Path(self.temp.name) / "multi-bitmap-export.sqlite"
        with patch("gubid.migration.BITMAP_CAPACITY", 0):
            self.assertTrue(any("single bitmap" in issue for issue in migration_preflight(self.path)["issues"]))
            with self.assertRaisesRegex(ValueError, "single bitmap"):
                CatalogSnapshot(self.path)
            with CatalogSnapshot(self.path, multi_bitmap=True) as snapshot:
                records = list(snapshot.records())
                with self.assertRaisesRegex(ValueError, "single bitmap"):
                    write_catalog_sqlite(iter(records), destination)
                self.assertFalse(destination.exists())
                write_catalog_sqlite(iter(records), destination, multi_bitmap=True)
            with CatalogSnapshot(destination, multi_bitmap=True) as snapshot:
                self.assertEqual(list(snapshot.records()), records)
            with self.assertRaises(ValueError):
                CatalogSnapshot(self.path, multi_bitmap=1)
            with patch("gubid.migration.ROUTING_CAPACITY", 0):
                with self.assertRaisesRegex(ValueError, "single routing-page"):
                    CatalogSnapshot(self.path, multi_bitmap=True)

    def test_diagnostics_include_invalid_graph_and_constant_kind(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (1, 100))
            connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1, 42))
            connection.execute("INSERT INTO edges VALUES (1, 1, 1, 1, 0)")
            connection.execute("INSERT INTO edges VALUES (2, 1, 9, 2, 0)")
        before = export_json(self.path)
        report = migration_preflight(self.path)
        self.assertTrue(any("incompatible kind" in issue for issue in report["issues"]))
        self.assertTrue(any("missing target" in issue for issue in report["issues"]))
        self.assertTrue(any("Containment cycle" in issue for issue in report["issues"]))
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
