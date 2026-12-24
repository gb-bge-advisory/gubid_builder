import bisect
import ctypes
import io
import json
import os
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing, nullcontext, redirect_stderr, redirect_stdout
from unittest.mock import patch

from gubid.__main__ import main
from gubid.build import build_library
from gubid.catalog_interchange import catalog_records_json, write_catalog_sqlite
from gubid.compiler import compile_executable, compile_library
from gubid.database import DEFAULT_LANGUAGE_VERSION, graph_edges_page, incoming_edges, initialize, outgoing_edges
from gubid.example import create_example, create_library_example
from gubid.helper import apply_batch, inspect_function, inspect_node, search_nodes
from gubid.interchange import export_json
from gubid.migration import CatalogSnapshot, verify_catalog_snapshot
from gubid.native_catalog import (
    NativeCatalogCapacityError, NativeCatalogEditRetryError, NativeCatalogError, NativeCatalogGraphRetryError,
    NativeCatalogJournal, NativeCatalogRuntime,
    NativeCatalogWorkspace, RecoveredNativeCatalog,
    apply_native_catalog_edits, apply_native_graph_batch, apply_native_graph_batch_with_growth,
    apply_structured_native_catalog_edits, apply_structured_native_catalog_edits_with_growth,
    compile_native_executable, compile_native_library, count_native_catalog_nodes, create_native_catalog,
    export_native_catalog_sqlite, get_native_catalog_row, get_native_catalog_rows, grow_native_catalog, import_catalog_snapshot,
    import_snapshot_to_new_native, inspect_native_capacity, inspect_native_node, inspect_native_nodes,
    iter_native_catalog, iter_native_catalog_rows, migrate_snapshot_to_native,
    NativeGraphReadSnapshot, native_graph_edges_page, native_incoming_edges, native_outgoing_edges,
    plan_native_migration, search_native_nodes,
    stage_new_native_catalog,
    _scan_native_node_count,
    preview_native_graph_batch, preview_structured_native_catalog_edits, publish_verified_native_catalog, shrink_native_catalog,
    validate_native_catalog_semantics, verify_native_catalog,
)
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_graph_records import EDGE_SIZE, NODE_HEADER
from scripts.generate_byte_graph_validation import build as generate_byte_validation
from scripts.generate_growing_catalog import build as generate_growing
from scripts.generate_metadata_records import SIZE as METADATA_SIZE
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_signed_graph_validation import build as generate_validation
from scripts.generate_signed_edges import MIN_ID, build as generate
from scripts.generate_value_envelope import HEADER as VALUE_HEADER
from scripts.generate_validated_growth import build as generate_validated_growth
import tests.test_graph_catalog as catalog
import tests.test_two_level as base
from tests.test_page_io import Value, value


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class SignedEdgesTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = catalog.GraphCatalogTests.open_chain
    close_chain = catalog.GraphCatalogTests.close_chain
    open_journal = catalog.GraphCatalogTests.open_journal

    @classmethod
    def setUpClass(cls):
        catalog.GraphCatalogTests.setUpClass.__func__(cls)
        import_source(48, cls.root / "signed-edges.sqlite")
        import_source(49, cls.root / "signed-graph-validation.sqlite")
        import_source(57, cls.root / "byte-graph-validation.sqlite")
        import_source(58, cls.root / "byte-validated-growth.sqlite")
        for library, name in ((26, "bitmap-staging"), (50, "shared-splits"), (51, "growing-catalog"),
                              (52, "shared-growth"), (53, "validated-growth"), (54, "shared-overflow")):
            import_source(library, cls.root / f"{name}.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            graph = cls.graph_manifests[linkage][27]
            _, _, artifact, signed = build_library(
                cls.root / "signed-edges.sqlite", f"signed-edges-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], graph,
                           cls.directory_tree_manifests[linkage]])
            _, _, validation_artifact, signed_validation = build_library(
                cls.root / "signed-graph-validation.sqlite", f"signed-graph-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], cls.write_manifests[linkage], graph,
                           cls.root_directory_manifests[linkage], cls.directory_tree_manifests[linkage],
                           cls.catalog_manifests[linkage], cls.validation_manifests[linkage], signed])
            _, _, byte_validation_artifact, byte_validation = build_library(
                cls.root / "byte-graph-validation.sqlite", f"byte-graph-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.directory_tree_manifests[linkage], signed_validation,
                           cls.byte_validation_manifests[linkage]])
            _, _, _, staging = build_library(
                cls.root / "bitmap-staging.sqlite", f"signed-bitmap-staging-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], cls.write_manifests[linkage],
                           cls.bitmap_manifests[linkage]])
            _, _, _, splits = build_library(
                cls.root / "shared-splits.sqlite", f"signed-shared-splits-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["map"], manifests["routing"],
                           cls.write_manifests[linkage], cls.envelope_manifests[linkage], staging,
                           cls.multi_tree_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            _, _, _, overflow_manifest = build_library(
                cls.root / "shared-overflow.sqlite", f"signed-shared-overflow-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                           cls.overflow_manifests[linkage], cls.envelope_manifests[linkage], staging,
                           cls.multi_tree_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            _, _, growing_artifact, _ = build_library(
                cls.root / "growing-catalog.sqlite", f"growing-catalog-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], *cls.graph_manifests[linkage].values(),
                           cls.catalog_manifests[linkage], signed, splits, overflow_manifest])
            _, _, growth_artifact, growth = build_library(
                cls.root / "shared-growth.sqlite", f"signed-shared-growth-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], cls.write_manifests[linkage],
                           cls.bitmap_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            _, _, validated_growth_artifact, _ = build_library(
                cls.root / "validated-growth.sqlite", f"validated-growth-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[signed_validation, growth])
            _, _, byte_growth_artifact, _ = build_library(
                cls.root / "byte-validated-growth.sqlite", f"byte-validated-growth-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[byte_validation, growth])
            if linkage == "shared":
                cls.loaded[48] = ctypes.CDLL(str(artifact))
                cls.loaded[49] = ctypes.CDLL(str(validation_artifact))
                cls.loaded[57] = ctypes.CDLL(str(byte_validation_artifact))
                cls.loaded[51] = ctypes.CDLL(str(growing_artifact))
                cls.loaded[52] = ctypes.CDLL(str(growth_artifact))
                cls.loaded[53] = ctypes.CDLL(str(validated_growth_artifact))
                cls.loaded[58] = ctypes.CDLL(str(byte_growth_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    @unittest.skipUnless(os.name == "posix", "POSIX journal publication required")
    def test_native_compare_cli_checks_pinned_nine_and_ten_table_snapshots(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                prefix = f"compare-{table_count}"
                source = self.root / f"{prefix}.sqlite"
                initialize(source)
                with sqlite3.connect(source) as connection:
                    kind = NodeKind.INTEGER_CONSTANT if table_count == 9 else NodeKind.BYTES_CONSTANT
                    connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (1000001, int(kind)))
                    if table_count == 9:
                        connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1000001, -3))
                    else:
                        connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (1000001, b"\x00\xff"))
                with CatalogSnapshot(source, table_count=table_count) as snapshot:
                    total_bytes = sum(len(data) for _, _, data in snapshot.records())
                    import_snapshot_to_new_native(
                        runtime, snapshot, directory_path=str(self.root), database_name=prefix,
                        bootstrap_temporary_name=f"{prefix}-bootstrap-temp",
                        bootstrap_journal_name=f"{prefix}-bootstrap-journal",
                        import_temporary_name=f"{prefix}-import-temp", import_journal_name=f"{prefix}-import-journal",
                        identity=123, bootstrap_transaction=8001, import_transaction=8002, free_pages=3, capacity=16)
                path = self.root / prefix
                before = path.read_bytes()
                command = ["native-compare", str(path), "--sqlite", str(source), "--identity", "123",
                           "--journal", f"{prefix}-import-journal", "--table-count", str(table_count),
                           "--max-catalog-records", "3", "--max-catalog-bytes", str(total_bytes),
                           "--build-root", str(self.root / "build"), "--build-name", f"{prefix}-runtime"]
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=runtime):
                    self.assertEqual(main(command), 0, errors.getvalue())
                self.assertEqual(json.loads(output.getvalue())["records"], 3)
                self.assertEqual(path.read_bytes(), before)
                for flag, limit in (("--max-catalog-records", "2"),
                                    ("--max-catalog-bytes", str(total_bytes - 1))):
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        self.assertEqual(main([*command, flag, limit]), 2)
                    self.assertEqual(path.read_bytes(), before)
                with sqlite3.connect(source) as connection:
                    connection.execute("UPDATE metadata SET library_id = 123")
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=runtime):
                    self.assertEqual(main(command), 2)
                self.assertEqual(output.getvalue(), "")
                self.assertIn("Catalog record differs", errors.getvalue())
                self.assertEqual(path.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "POSIX journal publication required")
    def test_managed_shrink_preserves_graph_and_rejects_allocated_tail(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                prefix = f"managed-shrink-{table_count}"
                source = self.root / f"{prefix}.sqlite"
                initialize(source)
                with CatalogSnapshot(source, table_count=table_count) as snapshot:
                    import_snapshot_to_new_native(
                        runtime, snapshot, directory_path=str(self.root), database_name=prefix,
                        bootstrap_temporary_name=f"{prefix}-bootstrap-temp",
                        bootstrap_journal_name=f"{prefix}-bootstrap-journal",
                        import_temporary_name=f"{prefix}-import-temp", import_journal_name=f"{prefix}-import-journal",
                        identity=123, bootstrap_transaction=8001, import_transaction=8002, free_pages=3, capacity=16)
                path = self.root / prefix
                initial_size = path.stat().st_size
                with RecoveredNativeCatalog(
                    runtime, str(path), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=f"{prefix}-import-journal",
                ) as view:
                    stats = inspect_native_capacity(runtime, view.cache, 16, table_count=table_count)
                    self.assertEqual((stats["total_pages"], stats["free_pages"], stats["free_tail_pages"],
                                      stats["node_count"]), (initial_size // PAGE_SIZE, 3, 3, 0))
                if table_count == 10:
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        status = main([
                            "native-resize", str(path), "--identity", "123", "--remove-pages", "2",
                            "--recovery-journal", f"{prefix}-import-journal", "--temporary", f"{prefix}-shrink-temp",
                            "--journal", f"{prefix}-shrink-journal", "--transaction", "8003", "--table-count", "10",
                            "--build-root", str(self.root), "--build-name", "unused",
                        ])
                    self.assertEqual(status, 0, errors.getvalue())
                    self.assertEqual((json.loads(output.getvalue())["operation"], json.loads(output.getvalue())["pages"]),
                                     ("shrink", 2))
                else:
                    with RecoveredNativeCatalog(
                        runtime, str(path), 1, 123, directory_path=str(self.root),
                        database_name=prefix, journal_name=f"{prefix}-import-journal",
                    ) as view, NativeCatalogJournal(runtime, str(self.root / f"{prefix}-shrink-temp")) as journal:
                        self.assertEqual(shrink_native_catalog(
                            runtime, view.cache, journal.handle, 8003, 2, 0,
                            directory_path=str(self.root), database_name=prefix,
                            temporary_name=f"{prefix}-shrink-temp", journal_name=f"{prefix}-shrink-journal",
                            table_count=table_count), 2)
                        self.assertEqual(self.call(11, 6, view.cache)[1], initial_size // PAGE_SIZE - 2)
                self.assertEqual(path.stat().st_size, initial_size - 2 * PAGE_SIZE)
                with RecoveredNativeCatalog(
                    runtime, str(path), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=f"{prefix}-shrink-journal",
                ) as view:
                    stats = inspect_native_capacity(runtime, view.cache, 16, table_count=table_count)
                    self.assertEqual((stats["free_pages"], stats["free_tail_pages"]), (1, 1))
                    restored = self.root / f"{prefix}-restored.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 16, restored, table_count=table_count)
                    self.assertEqual(export_json(restored), export_json(source))
                    with NativeCatalogJournal(runtime, str(self.root / f"{prefix}-invalid-temp")) as journal:
                        with self.assertRaises((NativeCatalogError, ValueError)):
                            shrink_native_catalog(
                                runtime, view.cache, journal.handle, 8004, path.stat().st_size // PAGE_SIZE - 3, 0,
                                directory_path=str(self.root), database_name=prefix,
                                temporary_name=f"{prefix}-invalid-temp", journal_name=f"{prefix}-invalid-journal",
                                table_count=table_count)
                if table_count == 10:
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        status = main([
                            "native-capacity", str(path), "--identity", "123", "--table-count", "10",
                            "--journal", f"{prefix}-invalid-journal", "--build-root", str(self.root),
                            "--build-name", "unused",
                        ])
                    self.assertEqual(status, 0, errors.getvalue())
                    self.assertEqual(json.loads(output.getvalue())["free_tail_pages"], 1)
                self.assertEqual(path.stat().st_size, initial_size - 2 * PAGE_SIZE)
                with RecoveredNativeCatalog(
                    runtime, str(path), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=f"{prefix}-invalid-journal",
                ) as view:
                    restored = self.root / f"{prefix}-unchanged.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 16, restored, table_count=table_count)
                    self.assertEqual(export_json(restored), export_json(source))
                if table_count == 10:
                    options = ["native-resize", str(path), "--identity", "123", "--trim-free-tail",
                               "--max-pages", "2", "--table-count", "10",
                               "--build-root", str(self.root), "--build-name", "unused"]
                    for prior, suffix, expected in (("invalid", "trim", 1), ("trim", "empty-trim", 0)):
                        output, errors = io.StringIO(), io.StringIO()
                        with redirect_stdout(output), redirect_stderr(errors), \
                             patch("gubid.__main__._build_native_runtime", return_value=runtime):
                            status = main([*options, "--recovery-journal", f"{prefix}-{prior}-journal",
                                           "--temporary", f"{prefix}-{suffix}-temp",
                                           "--journal", f"{prefix}-{suffix}-journal", "--transaction", "8005"])
                        self.assertEqual(status, 0, errors.getvalue())
                        result = json.loads(output.getvalue())
                        self.assertEqual(result["pages"], expected)
                        self.assertEqual(result["journal_name"],
                                         f"{prefix}-{suffix if expected else prior}-journal")
                    self.assertFalse((self.root / f"{prefix}-empty-trim-temp").exists())
                    self.assertEqual(path.stat().st_size, initial_size - 3 * PAGE_SIZE)

    @unittest.skipUnless(os.name == "posix", "POSIX journal publication required")
    def test_graph_batch_growth_keeps_failed_edits_atomic(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                prefix = f"graph-growth-{table_count}"
                source = self.root / f"{prefix}.sqlite"
                initialize(source)
                with CatalogSnapshot(source, table_count=table_count) as snapshot:
                    import_snapshot_to_new_native(
                        runtime, snapshot, directory_path=str(self.root), database_name=prefix,
                        bootstrap_temporary_name=f"{prefix}-bootstrap-temp",
                        bootstrap_journal_name=f"{prefix}-bootstrap-journal",
                        import_temporary_name=f"{prefix}-import-temp", import_journal_name=f"{prefix}-import-journal",
                        identity=123, bootstrap_transaction=7001, import_transaction=7002, free_pages=0, capacity=32)
                graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "node", "as": "value", "kind": int(NodeKind.TEXT_CONSTANT), "value": "x" * 9000}]}

                def attempts(label, pages):
                    return [
                        {"temporary_name": f"{prefix}-{label}-e1", "journal_name": f"{prefix}-{label}-ej1",
                         "transaction": 7010, "growth": {"temporary_name": f"{prefix}-{label}-g1",
                         "journal_name": f"{prefix}-{label}-gj1", "transaction": 7011, "pages": pages}},
                        {"temporary_name": f"{prefix}-{label}-e2", "journal_name": f"{prefix}-{label}-ej2",
                         "transaction": 7012, "growth": None},
                    ]

                options = dict(directory_path=str(self.root), database_name=prefix,
                               recovery_journal_name=f"{prefix}-import-journal", identity=123,
                               capacity=32, table_count=table_count)
                original_size = (self.root / prefix).stat().st_size
                with self.assertRaises(NativeCatalogGraphRetryError) as limited:
                    apply_native_graph_batch_with_growth(
                        runtime, graph, attempts=attempts("limited", 1), max_catalog_records=0, **options)
                self.assertEqual((limited.exception.phase, limited.exception.growth_steps), ("prepare", 0))
                self.assertIn("record count exceeds", str(limited.exception))
                self.assertFalse((self.root / f"{prefix}-limited-e1").exists())
                self.assertEqual((self.root / prefix).stat().st_size, original_size)
                with self.assertRaises(NativeCatalogGraphRetryError) as failure:
                    apply_native_graph_batch_with_growth(runtime, graph, attempts=attempts("failed", 1), **options)
                self.assertEqual((failure.exception.phase, failure.exception.growth_steps), ("edit", 1))
                self.assertGreater((self.root / prefix).stat().st_size, original_size)
                with RecoveredNativeCatalog(
                    runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=failure.exception.journal_name,
                ) as view:
                    unchanged = self.root / f"{prefix}-unchanged.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 32, unchanged, table_count=table_count)
                    before_preview = (self.root / prefix).read_bytes()
                    preview = preview_native_graph_batch(runtime, graph, view.cache, 32,
                                                         max_touched_rows=2, max_catalog_records=1, max_catalog_bytes=40,
                                                         table_count=table_count)
                    self.assertEqual((preview["original_nodes"], preview["final_nodes"]), (0, 1))
                    self.assertEqual((preview["changes"], preview["puts"], preview["deletes"]), (2, 2, 0))
                    self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                    with self.assertRaises(NativeCatalogCapacityError):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, stage_native=True,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "boolean"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, stage_native=1,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "change count"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, max_changes=1,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "touched-row count"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, max_touched_rows=1,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "record count exceeds"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, max_catalog_records=0,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "total record size exceeds"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, max_catalog_bytes=39,
                                                   table_count=table_count)
                    with self.assertRaisesRegex(ValueError, "size limit"):
                        preview_native_graph_batch(runtime, graph, view.cache, 32, max_record_bytes=100,
                                                   table_count=table_count)
                    invalid = {"format": "gubid-graph-batch", "version": 1, "operations": [],
                               "profile": "executable", "semantic": True}
                    with self.assertRaises(ValueError):
                        preview_native_graph_batch(runtime, invalid, view.cache, 32, table_count=table_count)
                    self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                self.assertEqual(export_json(unchanged), export_json(source))
                batch = self.root / f"{prefix}-preview.json"
                batch.write_text(json.dumps(graph), encoding="utf-8")
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=runtime):
                    self.assertEqual(main([
                        "native-graph-preview", str(self.root / prefix), str(batch), "--identity", "123",
                        "--journal", failure.exception.journal_name, "--table-count", str(table_count),
                        "--capacity", "32", "--build-root", str(self.root), "--build-name", "unused"]), 0)
                self.assertEqual(errors.getvalue(), "")
                self.assertEqual({key: value for key, value in json.loads(output.getvalue()).items()
                                  if key not in ("format", "version", "source")}, preview)
                self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                expected = apply_batch(source, graph)
                self.assertEqual(preview["graph"], expected)
                options["recovery_journal_name"] = failure.exception.journal_name
                if table_count == 10:
                    batch = self.root / f"{prefix}-batch.json"
                    batch.write_text(json.dumps(graph), encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    probes = []

                    def probe():
                        command = ("import fcntl,sys; f=open(sys.argv[1],'rb'); "
                                   "fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)")
                        return subprocess.run([sys.executable, "-c", command, str(self.root / prefix)],
                                              capture_output=True).returncode

                    def checked_growth(*args, **kwargs):
                        probes.append(("before-growth", probe()))
                        result = grow_native_catalog(*args, **kwargs)
                        probes.append(("after-growth", probe()))
                        return result

                    def checked_edit(*args, **kwargs):
                        probes.append(("edit", probe()))
                        return apply_native_catalog_edits(*args, **kwargs)

                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime), \
                         patch("gubid.native_catalog.grow_native_catalog", side_effect=checked_growth), \
                         patch("gubid.native_catalog.apply_native_catalog_edits", side_effect=checked_edit):
                        status = main([
                            "native-graph-apply", str(self.root / prefix), str(batch), "--identity", "123",
                            "--recovery-journal", options["recovery_journal_name"], "--temporary", f"{prefix}-cli-temp",
                            "--journal", f"{prefix}-cli-journal", "--transaction", "7020", "--growth-pages", "4",
                            "--table-count", "10", "--capacity", "32", "--build-root", str(self.root),
                            "--build-name", "unused",
                        ])
                    self.assertEqual(status, 0, errors.getvalue())
                    self.assertEqual([phase for phase, _ in probes], ["edit", "before-growth", "after-growth", "edit"])
                    self.assertTrue(all(code != 0 for _, code in probes))
                    self.assertEqual(probe(), 0)
                    result = json.loads(output.getvalue())
                else:
                    result = apply_native_graph_batch_with_growth(
                        runtime, graph, attempts=attempts("success", 4), **options)
                self.assertEqual((result["growth_steps"], result["growth_pages"]), (1, 4))
                self.assertEqual(result["graph"], expected)
                with RecoveredNativeCatalog(
                    runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=result["journal_name"],
                ) as view:
                    actual = self.root / f"{prefix}-actual.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 32, actual, table_count=table_count)
                self.assertEqual(export_json(actual), export_json(source))
                node_id = expected["aliases"]["value"] + 1
                structured = [
                    {"op": "put", "table": "raw_nodes",
                     "row": {"id": node_id, "kind": int(NodeKind.TEXT_CONSTANT), "intention": "", "activated": 1}},
                    {"op": "put", "table": "text_constants", "row": {"node_id": node_id, "value": "y" * 16000}},
                ]
                with closing(sqlite3.connect(source)) as connection, connection:
                    connection.execute("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, '', 1)",
                                       (node_id, int(NodeKind.TEXT_CONSTANT)))
                    connection.execute("INSERT INTO text_constants (node_id, value) VALUES (?, ?)", (node_id, "y" * 16000))
                if table_count == 10:
                    batch = self.root / f"{prefix}-structured.json"
                    batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1,
                                                 "edits": structured}), encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        status = main([
                            "native-apply", str(self.root / prefix), str(batch), "--identity", "123",
                            "--recovery-journal", result["journal_name"], "--temporary", f"{prefix}-edit-temp",
                            "--journal", f"{prefix}-edit-journal", "--transaction", "7040", "--growth-pages", "8",
                            "--table-count", "10", "--capacity", "32", "--build-root", str(self.root),
                            "--build-name", "unused",
                        ])
                    self.assertEqual(status, 0, errors.getvalue())
                    structured_result = json.loads(output.getvalue())
                else:
                    structured_result = apply_structured_native_catalog_edits_with_growth(
                        runtime, structured, **{**options, "recovery_journal_name": result["journal_name"]},
                        attempts=attempts("structured", 8))
                self.assertEqual((structured_result["growth_steps"], structured_result["puts"]), (1, 2))
                with RecoveredNativeCatalog(
                    runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=structured_result["journal_name"],
                ) as view:
                    structured_actual = self.root / f"{prefix}-structured-actual.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 32, structured_actual, table_count=table_count)
                    before_preview = (self.root / prefix).read_bytes()
                    existing = {expected["aliases"]["value"], node_id}
                    self.assertEqual(_scan_native_node_count(
                        runtime, view.cache, 32, existing | {node_id + 10, 2**63 - 1}, table_count=table_count),
                        (2, existing))
                    preview_edits = [
                        {"op": "put", "table": "raw_nodes",
                         "row": {"id": node_id, "kind": int(NodeKind.TEXT_CONSTANT),
                                 "intention": "preview", "activated": 1}},
                        {"op": "delete", "table": "edges", "key": -1},
                    ]
                    preview = preview_structured_native_catalog_edits(
                        runtime, preview_edits, view.cache, 32, table_count=table_count)
                    self.assertEqual((preview["original_nodes"], preview["final_nodes"]), (2, 2))
                    self.assertEqual((preview["puts"], preview["deleted"], preview["missing"]), (1, 0, 1))
                    self.assertGreater(preview["staged_pages"], 0)
                    preview_graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                        {"op": "intention", "node": node_id, "value": "graph preview"}]}
                    staged_graph = preview_native_graph_batch(
                        runtime, preview_graph, view.cache, 32, stage_native=True, table_count=table_count)
                    self.assertEqual(staged_graph["changes"], 1)
                    self.assertEqual(staged_graph["native_staging"]["puts"], 1)
                    self.assertGreater(staged_graph["native_staging"]["staged_pages"], 0)
                    with self.assertRaisesRegex(ValueError, "edit count"):
                        preview_structured_native_catalog_edits(
                            runtime, preview_edits, view.cache, 32, max_edits=1, table_count=table_count)
                    invalid = [{"op": "put", "table": "text_constants",
                                "row": {"node_id": node_id + 1, "value": "dangling"}}]
                    with self.assertRaises(ValueError):
                        preview_structured_native_catalog_edits(runtime, invalid, view.cache, 32,
                                                                table_count=table_count)
                    self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                self.assertEqual(export_json(structured_actual), export_json(source))
                if table_count == 10:
                    batch = self.root / f"{prefix}-edit-preview.json"
                    batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1,
                                                 "edits": preview_edits}), encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        status = main([
                            "native-edit-preview", str(self.root / prefix), str(batch), "--identity", "123",
                            "--journal", structured_result["journal_name"], "--table-count", "10",
                            "--capacity", "32", "--build-root", str(self.root), "--build-name", "unused"])
                    self.assertEqual(status, 0, errors.getvalue())
                    self.assertEqual({key: value for key, value in json.loads(output.getvalue()).items()
                                      if key not in ("format", "version", "source")}, preview)
                    self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                    batch.write_text(json.dumps(preview_graph), encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime):
                        status = main([
                            "native-graph-preview", str(self.root / prefix), str(batch), "--identity", "123",
                            "--journal", structured_result["journal_name"], "--table-count", "10",
                            "--stage-native", "--capacity", "32", "--build-root", str(self.root),
                            "--build-name", "unused"])
                    self.assertEqual(status, 0, errors.getvalue())
                    self.assertEqual({key: value for key, value in json.loads(output.getvalue()).items()
                                      if key not in ("format", "version", "source")}, staged_graph)
                    self.assertEqual((self.root / prefix).read_bytes(), before_preview)
                if table_count == 10:
                    invalid = [{"op": "put", "table": "text_constants",
                                "row": {"node_id": node_id + 1, "value": "z" * 50000}}]
                    with self.assertRaises(NativeCatalogEditRetryError) as failure:
                        apply_structured_native_catalog_edits_with_growth(
                            runtime, invalid, **{**options, "recovery_journal_name": structured_result["journal_name"]},
                            attempts=attempts("invalid-structured", 16))
                    self.assertEqual((failure.exception.phase, failure.exception.growth_steps), ("edit", 1))
                    with RecoveredNativeCatalog(
                        runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                        database_name=prefix, journal_name=failure.exception.journal_name,
                    ) as view:
                        unchanged = self.root / f"{prefix}-invalid-unchanged.sqlite"
                        export_native_catalog_sqlite(runtime, view.cache, 32, unchanged, table_count=table_count)
                    self.assertEqual(export_json(unchanged), export_json(source))

    @unittest.skipUnless(os.name == "posix", "POSIX journal publication required")
    def test_native_graph_move_matches_sqlite(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                prefix = f"graph-move-{table_count}"
                source = self.root / f"{prefix}.sqlite"
                initialize(source)
                setup = {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "node", "as": "first", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 1,
                     "intention": "é"},
                    {"op": "node", "as": "second", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 2,
                     "intention": "ab"},
                    {"op": "edge", "source": 0, "target": "first", "kind": 1, "position": 0},
                    {"op": "edge", "source": 0, "target": "second", "kind": 1, "position": 1},
                ]}
                created = apply_batch(source, setup)
                edge = created["edges"][1]
                graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "move_edge", "id": edge, "position": 0},
                ]}
                with CatalogSnapshot(source, table_count=table_count) as snapshot:
                    import_snapshot_to_new_native(
                        runtime, snapshot, directory_path=str(self.root), database_name=prefix,
                        bootstrap_temporary_name=f"{prefix}-bootstrap-temp",
                        bootstrap_journal_name=f"{prefix}-bootstrap-journal",
                        import_temporary_name=f"{prefix}-import-temp", import_journal_name=f"{prefix}-import-journal",
                        identity=123, bootstrap_transaction=7501, import_transaction=7502, free_pages=4, capacity=32)
                expected = apply_batch(source, graph)
                with RecoveredNativeCatalog(
                    runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=f"{prefix}-import-journal",
                ) as view:
                    before = (self.root / prefix).read_bytes()
                    capacity = inspect_native_capacity(runtime, view.cache, 32, table_count=table_count,
                                                       include_routing=True)
                    self.assertEqual([item["table"] for item in capacity["routing"]],
                                     list(range(1, table_count + 1)))
                    self.assertTrue(all(item["entries"] == 1 and item["remaining_entries"] == item["capacity"] - 1
                                        for item in capacity["routing"]))
                    with self.assertRaisesRegex(ValueError, "scanned edge count"):
                        native_outgoing_edges(runtime, view.cache, 32, 2, 0,
                                              kind=2, max_scanned_edges=1, table_count=table_count)
                    self.assertEqual(native_outgoing_edges(
                        runtime, view.cache, 32, 2, 0, kind=2, max_scanned_edges=2, table_count=table_count), [])
                    node = created["aliases"]["first"]
                    with self.assertRaisesRegex(ValueError, "scanned edge count"):
                        inspect_native_nodes(runtime, view.cache, 32, [node, node],
                                             max_scanned_edges=1, table_count=table_count)
                    inspected = inspect_native_nodes(runtime, view.cache, 32, [node, node],
                                                     max_scanned_edges=2, table_count=table_count)
                    self.assertEqual(inspected[0], inspected[1])
                    with self.assertRaisesRegex(ValueError, "scanned node count"):
                        search_native_nodes(runtime, view.cache, 32, max_results=1,
                                            max_scanned_nodes=1, table_count=table_count)
                    rows, next_lower = search_native_nodes(runtime, view.cache, 32, max_results=1,
                                                           max_scanned_nodes=2, table_count=table_count)
                    self.assertEqual(([row["id"] for row in rows], next_lower),
                                     ([node], created["aliases"]["second"]))
                    preview = preview_native_graph_batch(
                        runtime, graph, view.cache, 32, table_count=table_count,
                        max_touched_rows=2, stage_native=True)
                    self.assertEqual(preview["graph"], expected)
                    self.assertEqual(preview["changes"], 2)
                    self.assertEqual((self.root / prefix).read_bytes(), before)
                    with NativeCatalogJournal(runtime, str(self.root / f"{prefix}-move-temp")) as journal:
                        result = apply_native_graph_batch(
                            runtime, graph, view.cache, journal.handle, 7503, 32,
                            directory_path=str(self.root), database_name=prefix,
                            temporary_name=f"{prefix}-move-temp", journal_name=f"{prefix}-move-journal",
                            table_count=table_count, max_touched_rows=2)
                    self.assertEqual(result["graph"], expected)
                    self.assertEqual((result["changes"], result["puts"], result["deleted"]), (2, 2, 0))
                with RecoveredNativeCatalog(
                    runtime, str(self.root / prefix), 1, 123, directory_path=str(self.root),
                    database_name=prefix, journal_name=f"{prefix}-move-journal",
                ) as view:
                    restored = self.root / f"{prefix}-restored.sqlite"
                    export_native_catalog_sqlite(runtime, view.cache, 32, restored, table_count=table_count)
                    self.assertEqual(export_json(restored), export_json(source))
                    cursor = None
                    while True:
                        native_page, next_cursor = native_graph_edges_page(
                            runtime, view.cache, 32, 2, 0, max_results=1, cursor=cursor, table_count=table_count)
                        self.assertEqual((native_page, next_cursor),
                                         graph_edges_page(restored, 0, max_results=1, cursor=cursor))
                        if next_cursor is None:
                            break
                        cursor = next_cursor
                    with NativeGraphReadSnapshot(runtime, view.cache, 32, 2, max_nodes=2, max_edges=2,
                                                 include_nodes=True, max_node_intention_bytes=4,
                                                 table_count=table_count) as graph_view:
                        self.assertEqual(graph_view.nodes_page(max_results=1),
                                         search_nodes(restored, max_results=1))
                        self.assertEqual(graph_view.nodes_page(max_results=2, intention="missing"),
                                         search_nodes(restored, max_results=2, intention="missing"))
                        for node_id, incoming in ((0, False), (created["aliases"]["first"], True)):
                            cursor = None
                            while True:
                                page, next_cursor = graph_view.edges_page(
                                    node_id, incoming=incoming, max_results=1, cursor=cursor)
                                self.assertEqual((page, next_cursor), graph_edges_page(
                                    restored, node_id, incoming=incoming, max_results=1, cursor=cursor))
                                if next_cursor is None:
                                    break
                                cursor = next_cursor
                    with self.assertRaisesRegex(ValueError, "node intention bytes exceed"):
                        NativeGraphReadSnapshot(runtime, view.cache, 32, 2, max_nodes=2, max_edges=2,
                                                include_nodes=True, max_node_intention_bytes=3,
                                                table_count=table_count)
                    with NativeGraphReadSnapshot(runtime, view.cache, 32, 2, max_nodes=2, max_edges=2,
                                                 include_nodes=True, include_edges=False,
                                                 table_count=table_count) as graph_view:
                        self.assertEqual(graph_view.nodes_page(max_results=1),
                                         search_nodes(restored, max_results=1))
                        with self.assertRaisesRegex(ValueError, "without edge indexes"):
                            graph_view.edges_page(0, max_results=1)
                    with self.assertRaisesRegex(ValueError, "edge count exceeds"):
                        NativeGraphReadSnapshot(runtime, view.cache, 32, 2, max_nodes=2, max_edges=1,
                                                include_nodes=True, include_edges=False,
                                                table_count=table_count)
                    batch = self.root / f"{prefix}-edge-pages.json"
                    batch.write_text(json.dumps({"format": "gubid-edge-page-requests", "version": 1,
                                                 "requests": [
                        {"node_id": 0, "max_results": 1},
                        {"node_id": created["aliases"]["first"], "direction": "incoming", "max_results": 2},
                    ]}), encoding="utf-8")
                    sqlite_output, native_output = io.StringIO(), io.StringIO()
                    with redirect_stdout(sqlite_output):
                        self.assertEqual(main(["edges-batch", str(restored), str(batch),
                                               "--max-requests", "2", "--max-total-results", "3"]), 0)
                    with redirect_stdout(native_output), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime), \
                         patch("gubid.native_catalog.RecoveredNativeCatalog", return_value=nullcontext(view)):
                        self.assertEqual(main([
                            "native-edges-batch", str(self.root / prefix), str(batch),
                            "--identity", "123", "--journal", f"{prefix}-move-journal",
                            "--capacity", "32", "--table-count", str(table_count),
                            "--max-nodes", "2", "--max-edges", "2",
                            "--max-requests", "2", "--max-total-results", "3",
                            "--build-root", str(self.root), "--build-name", "unused",
                        ]), 0)
                    self.assertEqual(json.loads(native_output.getvalue())["pages"],
                                     json.loads(sqlite_output.getvalue())["pages"])
                    batch.write_text(json.dumps({"format": "gubid-graph-query-requests", "version": 1,
                                                 "requests": [{"type": "nodes", "max_results": 1}]}),
                                     encoding="utf-8")
                    sqlite_output, native_output = io.StringIO(), io.StringIO()
                    with redirect_stdout(sqlite_output):
                        self.assertEqual(main(["graph-query-batch", str(restored), str(batch),
                                               "--max-requests", "1", "--max-total-results", "1"]), 0)
                    with redirect_stdout(native_output), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime), \
                         patch("gubid.native_catalog.RecoveredNativeCatalog", return_value=nullcontext(view)):
                        self.assertEqual(main([
                            "native-graph-query-batch", str(self.root / prefix), str(batch),
                            "--identity", "123", "--journal", f"{prefix}-move-journal",
                            "--capacity", "32", "--table-count", str(table_count),
                            "--max-nodes", "2", "--max-edges", "2",
                            "--max-requests", "1", "--max-total-results", "1",
                            "--build-root", str(self.root), "--build-name", "unused",
                        ]), 0)
                    self.assertEqual(json.loads(native_output.getvalue())["pages"],
                                     json.loads(sqlite_output.getvalue())["pages"])
                    batch.write_text(json.dumps({"format": "gubid-graph-query-requests", "version": 1,
                                                 "requests": [
                        {"type": "nodes", "max_results": 1, "max_scanned_nodes": 2},
                        {"type": "edges", "node_id": 0, "max_results": 1, "max_scanned_edges": 2},
                        {"type": "nodes", "intention": "missing", "max_results": 1, "max_scanned_nodes": 2},
                    ]}), encoding="utf-8")
                    sqlite_output, native_output = io.StringIO(), io.StringIO()
                    with redirect_stdout(sqlite_output):
                        self.assertEqual(main(["graph-query-batch", str(restored), str(batch),
                                               "--max-requests", "3", "--max-total-results", "3"]), 0)
                    with redirect_stdout(native_output), \
                         patch("gubid.__main__._build_native_runtime", return_value=runtime), \
                         patch("gubid.native_catalog.RecoveredNativeCatalog", return_value=nullcontext(view)):
                        self.assertEqual(main([
                            "native-graph-query-batch", str(self.root / prefix), str(batch),
                            "--identity", "123", "--journal", f"{prefix}-move-journal",
                            "--capacity", "32", "--table-count", str(table_count),
                            "--max-nodes", "2", "--max-edges", "2",
                            "--max-node-intention-bytes", "4",
                            "--max-requests", "3", "--max-total-results", "3",
                            "--build-root", str(self.root), "--build-name", "unused",
                        ]), 0)
                    self.assertEqual(json.loads(native_output.getvalue())["pages"],
                                     json.loads(sqlite_output.getvalue())["pages"])

    @unittest.skipUnless(os.name == "posix", "POSIX journal publication required")
    def test_native_executable_and_library_compile_match_sqlite(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for profile in ("executable", "library"):
            source = self.root / f"native-compile-{profile}.sqlite"
            if profile == "library":
                create_library_example(source)
            else:
                create_example(source)
                definitions = ("for_before_argument", "for_after_argument", "for_condition_argument",
                               "for_body_argument", "for_break_argument", "for_continue_argument")
                graph = {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                         "semantic": True, "operations": [
                    {"op": "shift_edges", "source": RESERVED_NODE_ID_MAX + 6, "start": 0, "delta": 2},
                    {"op": "for", "as": "loop", "before": "before", "after": "after",
                     "condition": "condition", "body": "body", "break_as": "stop", "continue_as": "again",
                     "block": RESERVED_NODE_ID_MAX + 6, "position": 0},
                    {"op": "try_statement", "as": "guarded", "body": "protected",
                     "catches": [{"type": BUILTINS["exception"], "block": "handler"}],
                     "finally": "cleanup", "block": RESERVED_NODE_ID_MAX + 6, "position": 1},
                    {"op": "binary", "as": "condition", "operator": "and", "left": "masked", "right": "one"},
                    {"op": "binary", "as": "masked", "operator": "bit_and", "left": "zero", "right": "rotated"},
                    {"op": "binary", "as": "rotated", "operator": "bit_rotate_right",
                     "left": "mask", "right": "rotate_count"},
                    {"op": "call", "as": "break_call", "function": "stop", "arguments": [],
                     "block": "body", "position": 0},
                    *({"op": "node", "as": name, "kind": int(NodeKind.BLOCK)}
                      for name in ("before", "after", "body", "protected", "handler", "cleanup")),
                    {"op": "node", "as": "zero", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
                    {"op": "node", "as": "one", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 1},
                    {"op": "node", "as": "mask", "kind": int(NodeKind.INTEGER_CONSTANT), "value": -1},
                    {"op": "node", "as": "rotate_count", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 1},
                    *({"op": "node", "id": BUILTINS[f"{name}_int64"], "kind": int(NodeKind.BUILTIN_FUNCTION)}
                      for name in ("and", "bit_and", "bit_rotate_right")),
                    *({"op": "node", "id": BUILTINS[name], "kind": int(NodeKind.ARGUMENT_DEFINITION)}
                      for name in ("and_left_argument", "and_right_argument",
                                   "bit_and_left_argument", "bit_and_right_argument",
                                   "bit_rotate_right_left_argument", "bit_rotate_right_right_argument")),
                    *({"op": "edge", "source": BUILTINS[name], "target": BUILTINS["int64_type"],
                       "kind": 2, "position": 0} for name in ("and_left_argument", "and_right_argument",
                                                              "bit_and_left_argument", "bit_and_right_argument",
                                                              "bit_rotate_right_left_argument",
                                                              "bit_rotate_right_right_argument")),
                    {"op": "node", "id": BUILTINS["for_loop"], "kind": int(NodeKind.BUILTIN_FUNCTION)},
                    *({"op": "node", "id": BUILTINS[name], "kind": int(NodeKind.ARGUMENT_DEFINITION)}
                      for name in definitions),
                    {"op": "node", "id": BUILTINS["try_statement"], "kind": int(NodeKind.BUILTIN_FUNCTION)},
                    *({"op": "node", "id": BUILTINS[name], "kind": int(NodeKind.ARGUMENT_DEFINITION)}
                      for name in ("try_body_argument", "try_catches_argument", "try_finally_argument")),
                    {"op": "node", "id": BUILTINS["exception"], "kind": int(NodeKind.EXCEPTION_TYPE)},
                ]}
                apply_batch(source, graph)
            with CatalogSnapshot(source) as snapshot:
                plan = plan_native_migration(
                    snapshot, directory_path=str(self.root), destination_name=f"native-compile-{profile}",
                    identity=160 if profile == "executable" else 161,
                    first_transaction=8000 if profile == "executable" else 8100, capacity=32, growth_steps=3)
                records = tuple(snapshot.records())
                record_count = len(records)
                total_bytes = sum(len(data) for _, _, data in records)
                self.assertEqual(migrate_snapshot_to_native(runtime, snapshot, **plan["options"]), record_count)
            with RecoveredNativeCatalog(
                runtime, str(self.root / f"native-compile-{profile}"), 1,
                160 if profile == "executable" else 161, directory_path=str(self.root),
                database_name=f"native-compile-{profile}",
                journal_name=plan["options"]["attempts"][0]["journal_name"],
            ) as view:
                if profile == "executable":
                    result = compile_native_executable(runtime, view.cache, 32, include_signatures=True,
                                                       max_catalog_records=record_count, max_catalog_bytes=total_bytes)
                    self.assertEqual(result, compile_executable(source, include_signatures=True))
                    graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                        {"op": "ensure_builtins", "ids": [BUILTINS["bit_or_int64"]]},
                        {"op": "binary", "as": "sum", "operator": "add", "left": "a", "right": "b"},
                        {"op": "node", "as": "a", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 2},
                        {"op": "node", "as": "b", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 3}]}
                    expected = apply_batch(source, graph, preview=True)
                    expected.pop("preview")
                    preview = preview_native_graph_batch(runtime, graph, view.cache, 32)
                    self.assertEqual(preview["graph"], expected)
                    self.assertGreater(preview["changes"], 0)
                else:
                    result = compile_native_library(runtime, view.cache, 32, include_signatures=True,
                                                    include_dependencies=True, bundle_version=7,
                                                    max_catalog_records=record_count, max_catalog_bytes=total_bytes)
                    self.assertEqual(result, compile_library(source, bundle_version=7,
                                                             include_signatures=True, include_dependencies=True))
                with self.assertRaisesRegex(ValueError, "size limit"):
                    compile_native_executable(runtime, view.cache, 32, max_record_bytes=0)
                with self.assertRaisesRegex(ValueError, "record count exceeds"):
                    compile_native_executable(runtime, view.cache, 32, max_catalog_records=record_count - 1)
                with self.assertRaisesRegex(ValueError, "total record size exceeds"):
                    compile_native_executable(runtime, view.cache, 32, max_catalog_bytes=total_bytes - 1)
                with self.assertRaisesRegex(ValueError, "total record size exceeds"):
                    validate_native_catalog_semantics(runtime, view.cache, 32, profile=profile,
                                                      max_catalog_bytes=total_bytes - 1)
            output = self.root / f"compiled-{profile}"
            options = ["-shared", "-fPIC"] if profile == "library" else []
            built = subprocess.run([base.CC, "-std=c99", "-Wall", "-Wextra", "-Werror", *options,
                                    "-x", "c", "-", "-o", str(output)], input=result[0],
                                   text=True, capture_output=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            if profile == "executable":
                executed = subprocess.run([str(output)], capture_output=True, text=True)
                self.assertEqual((executed.returncode, executed.stdout.strip()), (0, "42"), executed.stderr)
            else:
                library = ctypes.CDLL(str(output))
                function = library.gubid_lib_100_fn_7
                function.argtypes, function.restype = [ctypes.POINTER(ctypes.c_int64)], ctypes.c_int64
                value = ctypes.c_int64()
                self.assertEqual((function(ctypes.byref(value)), value.value), (0, 42))

    def test_sqlite_snapshot_matches_gubid_record_codecs(self):
        source = self.root / "catalog-snapshot.sqlite"
        initialize(source)
        node_data = [(1, int(NodeKind.INTEGER_CONSTANT), "", 1),
                     (2, int(NodeKind.TEXT_CONSTANT), "\u00e9" * 2100, 0),
                     (3, MIN_ID, "reference", 1)]
        edge_data = [(edge_id, 0, 3, 1, MIN_ID) for edge_id in (MIN_ID, -1, 0, 1, 2**63 - 1)]
        with closing(sqlite3.connect(source)) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("UPDATE metadata SET entry_function_id = 1, library_id = 4")
            connection.executemany("INSERT INTO raw_nodes VALUES (?, ?, ?, ?)", node_data)
            connection.executemany("INSERT INTO edges VALUES (?, ?, ?, ?, ?)", edge_data)
            connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1, MIN_ID))
            connection.execute("INSERT INTO text_constants VALUES (?, ?)", (2, "text \u2603"))
            connection.execute("INSERT INTO public_functions VALUES (?, ?)", (3, 77))
            connection.execute("INSERT INTO library_imports VALUES (?, ?, ?, ?, ?)", (3, 6, 12, 1, 7))
        pinned = CatalogSnapshot(source)
        self.addCleanup(pinned.close)
        snapshot = tuple(pinned.records())
        original_json = export_json(source)
        with closing(sqlite3.connect(source)) as writer, writer:
            writer.execute("UPDATE raw_nodes SET intention = 'changed concurrently' WHERE id = 3")
        self.assertEqual(list(snapshot), sorted(snapshot, key=lambda record: record[:2]))
        records = {(table, key): record for table, key, record in snapshot}
        metadata = self.buffer(METADATA_SIZE)
        self.assertEqual(self.call(36, 1, 1, 1, 1, DEFAULT_LANGUAGE_VERSION, 1, 4, metadata), (0, 0))
        self.assertEqual(records[1, 1], self.contents(metadata, METADATA_SIZE))
        for node_id, kind, intention, active in node_data:
            text = intention.encode("utf-8")
            source_buffer, record = self.buffer(len(text)), self.buffer(NODE_HEADER + len(text))
            self.write(source_buffer, text)
            self.assertEqual(self.call(27, 14, kind, active, source_buffer, 0, len(text), record), (0, 0))
            self.assertEqual(records[2, node_id], self.contents(record, NODE_HEADER + len(text)))
        for edge_id, edge_source, target, kind, position in edge_data:
            record = self.buffer(EDGE_SIZE)
            self.assertEqual(self.call(27, 6, edge_id, edge_source, target, kind, position, record), (0, 0))
            table, key = ((9, 1) if edge_id == MIN_ID else (9, 2) if edge_id == 0 else
                          (8, -edge_id) if edge_id < 0 else (3, edge_id))
            self.assertEqual(records[table, key], self.contents(record, EDGE_SIZE))
        integer = self.buffer(24)
        self.assertEqual(self.call(32, 1, MIN_ID, integer), (0, 0))
        self.assertEqual(records[4, 1], self.contents(integer, 24))
        text = "text \u2603".encode("utf-8")
        text_buffer, text_record = self.buffer(len(text)), self.buffer(16 + len(text))
        self.write(text_buffer, text)
        self.assertEqual(self.call(32, 3, text_buffer, 0, len(text), text_record), (0, 0))
        self.assertEqual(records[5, 2], self.contents(text_record, 16 + len(text)))
        export, binding = self.buffer(24), self.buffer(40)
        self.assertEqual(self.call(39, 1, 1, 77, export), (0, 0))
        self.assertEqual(self.call(39, 5, 6, 12, 1, 7, binding), (0, 0))
        self.assertEqual(records[6, 3], self.contents(export, 24))
        self.assertEqual(records[7, 3], self.contents(binding, 40))

        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        if os.name == "nt":
            self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
            self.assertEqual(self.call(25, 1, bitmap, 2, 22), (0, 0))
            pages = [None] * 23
            for page_id in (21, 22, 23):
                self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
                pages[page_id - 1] = bytes(PAGE_SIZE)
            pages[1] = self.contents(bitmap)
            for table in range(1, 10):
                root_id, leaf_id = 2 * table + 1, 2 * table + 2
                self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
                self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
            pages[0] = self.contents(directory)
            database, cache = self.open_chain("snapshot-import", pages)
        else:
            path = str(self.root / "snapshot-import")
            create_native_catalog(
                runtime, directory_path=str(self.root), database_name="snapshot-import",
                temporary_name="snapshot-bootstrap-temp", journal_name="snapshot-bootstrap-journal",
                identity=123, transaction=5303, free_pages=3,
            )
            with self.assertRaises(NativeCatalogError):
                runtime.create_header_file(path, 123)
            database = runtime.open_recovered(
                str(self.root / "snapshot-import"), scratch, 123, directory_path=str(self.root),
                database_name="snapshot-import", journal_name="snapshot-bootstrap-journal")
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0, (table, size, after))
        buffer = self.buffer(3)
        runtime.write_buffer(buffer, b"\x00\xffA")
        self.assertEqual(self.contents(buffer, 3), b"\x00\xffA")
        with self.assertRaises(NativeCatalogError):
            runtime.write_buffer(buffer, b"long")
        self.assertEqual(self.contents(buffer, 3), b"\x00\xffA")
        with self.assertRaises(ValueError):
            runtime(6, 12, buffer, 2**63)
        self.assertEqual(self.call(6, 17, buffer), (0, 0))
        journal = (self.open_journal("snapshot-import-temp") if os.name == "nt" else
                   runtime.create_locked_file(str(self.root / "snapshot-import-temp")))
        paths = {"directory_path": str(self.root), "database_name": "snapshot-import",
                 "temporary_name": "snapshot-import-temp", "journal_name": "snapshot-import-journal"}
        try:
            result = import_catalog_snapshot(runtime, pinned, cache, journal, 5304, 16, **paths)
            error = 0
        except NativeCatalogError as failure:
            error = failure.code
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result, len(snapshot))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if error:
            return
        database = runtime.open_recovered(
            str(self.root / "snapshot-import"), scratch, 123, directory_path=str(self.root),
            database_name="snapshot-import", journal_name="snapshot-import-journal")
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        workspace = NativeCatalogWorkspace(runtime, cache, 3)
        directory, roots, root, leaf, overflow, ownership = (
            workspace.directory, workspace.roots, workspace.root, workspace.leaf,
            workspace.overflow, workspace.ownership)
        work, cycle_workspace = workspace.bitmap, workspace.cycle_workspace
        work_buffers = (root, leaf, overflow, ownership)
        _, write_set = self.call(18, 1, cache, 16)
        common = (write_set, directory, roots)
        self.assertEqual(self.call(49, 1, *common, *work_buffers, work, cycle_workspace), (0, len(snapshot)))
        def scan(**options):
            return iter_native_catalog(runtime, *common, *work_buffers, work, cycle_workspace, **options)

        with self.assertRaisesRegex(ValueError, "size limit"):
            list(iter_native_catalog(runtime, *common, *work_buffers, work, cycle_workspace,
                                     max_record_bytes=0))
        recovered = list(scan())
        self.assertEqual(recovered, list(snapshot))
        total_bytes = sum(len(data) for _, _, data in recovered)
        self.assertEqual(list(scan(max_total_record_bytes=total_bytes)), recovered)
        with self.assertRaisesRegex(ValueError, "total record size exceeds"):
            list(scan(max_total_record_bytes=total_bytes - 1))
        self.assertEqual(verify_native_catalog(runtime, pinned, cache, 16), len(recovered))
        with self.assertRaises(ValueError):
            verify_catalog_snapshot(source, scan())
        self.assertEqual(catalog_records_json(scan()), original_json)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        workspace.close()
        old_pages = self.call(11, 6, cache)[1]
        growth_journal = runtime.create_locked_file(str(self.root / "snapshot-growth-temp"))
        self.assertEqual(grow_native_catalog(
            runtime, cache, growth_journal, 5305, 2, 3, directory_path=str(self.root),
            database_name="snapshot-import", temporary_name="snapshot-growth-temp",
            journal_name="snapshot-growth-journal"), 2)
        self.assertEqual(self.call(6, 2, growth_journal)[0], 0)
        self.close_chain(database, cache)
        with RecoveredNativeCatalog(
            runtime, str(self.root / "snapshot-import"), 1, 123, directory_path=str(self.root),
            database_name="snapshot-import", journal_name="snapshot-growth-journal"
        ) as recovered_catalog:
            database, cache = recovered_catalog.database, recovered_catalog.cache
            self.assertEqual(self.call(11, 6, cache), (0, old_pages + 2))
            self.assertEqual(verify_native_catalog(runtime, pinned, cache, 16), len(recovered))
            restored = self.root / "catalog-restored.sqlite"
            export_native_catalog_sqlite(runtime, cache, 16, restored)
            self.assertEqual(export_json(restored), original_json)
        self.assertEqual(self.call(6, 21, database)[0], 16)
        self.assertEqual(import_snapshot_to_new_native(
            runtime, pinned, directory_path=str(self.root), database_name="composed-import",
            bootstrap_temporary_name="composed-bootstrap-temp",
            bootstrap_journal_name="composed-bootstrap-journal",
            import_temporary_name="composed-import-temp", import_journal_name="composed-import-journal",
            identity=124, bootstrap_transaction=5401, import_transaction=5402,
            free_pages=3, capacity=16), len(snapshot))
        self.assertEqual(publish_verified_native_catalog(
            runtime, pinned, directory_path=str(self.root), private_name="composed-import",
            destination_name="composed-published", journal_name="composed-import-journal",
            identity=124, capacity=16), len(snapshot))
        self.assertFalse((self.root / "composed-import").exists())
        with RecoveredNativeCatalog(
            runtime, str(self.root / "composed-published"), 1, 124, directory_path=str(self.root),
            database_name="composed-published", journal_name="composed-published-journal"
        ) as composed:
            restored = self.root / "composed-restored.sqlite"
            export_native_catalog_sqlite(runtime, composed.cache, 16, restored)
            self.assertEqual(export_json(restored), original_json)
        attempts = [
            {"temporary_name": "retry-import-1-temp", "journal_name": "retry-import-1-journal",
             "transaction": 5501, "growth": {"temporary_name": "retry-growth-1-temp",
             "journal_name": "retry-growth-1-journal", "transaction": 5502, "pages": 1}},
            {"temporary_name": "retry-import-2-temp", "journal_name": "retry-import-2-journal",
             "transaction": 5503, "growth": {"temporary_name": "retry-growth-2-temp",
             "journal_name": "retry-growth-2-journal", "transaction": 5504, "pages": 2}},
            {"temporary_name": "retry-import-3-temp", "journal_name": "retry-import-3-journal",
             "transaction": 5505, "growth": None},
        ]
        self.assertEqual(migrate_snapshot_to_native(
            runtime, pinned, directory_path=str(self.root), private_name="retry-import",
            destination_name="retry-published", bootstrap_temporary_name="retry-bootstrap-temp",
            bootstrap_journal_name="retry-bootstrap-journal", bootstrap_transaction=5500,
            identity=125, free_pages=0, attempts=attempts, capacity=16), len(snapshot))
        self.assertTrue((self.root / "retry-import-1-temp").exists())
        self.assertTrue((self.root / "retry-import-2-temp").exists())
        self.assertFalse((self.root / "retry-import").exists())
        with RecoveredNativeCatalog(
            runtime, str(self.root / "retry-published"), 1, 125, directory_path=str(self.root),
            database_name="retry-published", journal_name="retry-published-journal",
        ) as retried:
            restored = self.root / "retry-restored.sqlite"
            export_native_catalog_sqlite(runtime, retried.cache, 16, restored)
            self.assertEqual(export_json(restored), original_json)
        planned = plan_native_migration(
            pinned, directory_path=str(self.root), destination_name="planned-published",
            identity=126, first_transaction=5600, growth_steps=2,
        )
        self.assertEqual(migrate_snapshot_to_native(runtime, pinned, **planned["options"]), len(snapshot))
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-published-journal",
        ) as planned_view:
            self.assertEqual(count_native_catalog_nodes(runtime, planned_view.cache, 16), 3)
            restored = self.root / "planned-restored.sqlite"
            export_native_catalog_sqlite(runtime, planned_view.cache, 16, restored)
            self.assertEqual(export_json(restored), original_json)
            edits = [
                {"op": "put", "table": "raw_nodes",
                 "row": {"id": 3, "kind": MIN_ID, "intention": "updated", "activated": 1}},
                {"op": "delete", "table": "edges", "key": 0},
                {"op": "put", "table": "edges",
                 "row": {"id": 0, "source_id": 0, "target_id": 3, "kind": 1, "position": MIN_ID}},
                {"op": "put", "table": "raw_nodes",
                 "row": {"id": 4, "kind": MIN_ID, "intention": "new", "activated": 1}},
                {"op": "delete", "table": "raw_nodes", "key": 9999},
            ]
            with NativeCatalogJournal(runtime, str(self.root / "planned-edit-temp")) as journal:
                result = apply_structured_native_catalog_edits(
                    runtime, edits, planned_view.cache, journal.handle, 5700, 16,
                    directory_path=str(self.root), database_name="planned-published",
                    temporary_name="planned-edit-temp", journal_name="planned-edit-journal",
                )
            self.assertEqual((result["puts"], result["deleted"], result["missing"]), (3, 1, 1))
            self.assertGreater(result["staged_pages"], 0)
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-edit-journal",
        ) as edited:
            self.assertEqual(count_native_catalog_nodes(runtime, edited.cache, 16), 4)
            self.assertEqual(get_native_catalog_row(runtime, edited.cache, 16, 4, "raw_nodes", 3),
                             {"id": 3, "kind": MIN_ID, "intention": "updated", "activated": 1})
            for edge in (MIN_ID, -1, 0, 1, 2**63 - 1):
                self.assertEqual(get_native_catalog_row(runtime, edited.cache, 16, 4, "edges", edge),
                                 {"id": edge, "source_id": 0, "target_id": 3,
                                  "kind": 1, "position": MIN_ID})
            self.assertIsNone(get_native_catalog_row(runtime, edited.cache, 16, 4, "edges", -100))
            self.assertEqual(get_native_catalog_rows(runtime, edited.cache, 16, 4, [
                ("raw_nodes", 3), ("edges", MIN_ID), ("edges", -100), ("raw_nodes", 3)],
                max_requests=4), [
                    {"id": 3, "kind": MIN_ID, "intention": "updated", "activated": 1},
                    {"id": MIN_ID, "source_id": 0, "target_id": 3, "kind": 1, "position": MIN_ID},
                    None, {"id": 3, "kind": MIN_ID, "intention": "updated", "activated": 1}])
            scan = lambda **bounds: iter_native_catalog_rows(
                runtime, edited.cache, 16, 4, "edges", **bounds)
            self.assertEqual([row["id"] for row in scan()], [MIN_ID, -1, 0, 1, 2**63 - 1])
            self.assertEqual([row["id"] for row in scan(lower=-1, upper=2**63 - 1)], [-1, 0, 1])
            self.assertEqual([row["id"] for row in scan(lower=MIN_ID, upper=-1)], [MIN_ID])
            self.assertEqual([row["id"] for row in scan(lower=2**63 - 1)], [2**63 - 1])
            self.assertEqual(list(scan(lower=0, upper=0)), [])
            with closing(scan()) as rows:
                self.assertEqual(next(rows)["id"], MIN_ID)
            self.assertEqual([row["id"] for row in iter_native_catalog_rows(
                runtime, edited.cache, 16, 4, "raw_nodes", lower=2, upper=3)], [2])
            self.assertEqual([row["id"] for row in native_outgoing_edges(
                runtime, edited.cache, 16, 4, 0)], [MIN_ID, -1, 0, 1, 2**63 - 1])
            self.assertEqual([row["id"] for row in native_incoming_edges(
                runtime, edited.cache, 16, 4, 3)], [MIN_ID, -1, 0, 1, 2**63 - 1])
            self.assertEqual(native_outgoing_edges(runtime, edited.cache, 16, 4, 0, kind=2), [])
            options = ["--identity", "126", "--journal", "planned-edit-journal",
                       "--capacity", "16", "--build-root", str(self.root), "--build-name", "unused"]
            for direction, node in (("outgoing", 0), ("incoming", 3)):
                output = io.StringIO()
                with redirect_stdout(output), patch("gubid.__main__._build_native_runtime", return_value=runtime), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog", return_value=nullcontext(edited)):
                    self.assertEqual(main(["native-edges", str(self.root / "planned-published"), str(node),
                                           "--direction", direction, *options]), 0)
                self.assertEqual([row["id"] for row in json.loads(output.getvalue())["edges"]],
                                 [MIN_ID, -1, 0, 1, 2**63 - 1])
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                native_incoming_edges(runtime, edited.cache, 16, 4, 3, max_edges=4)
            with self.assertRaisesRegex(ValueError, "size limit"):
                list(scan(max_record_bytes=55))
            with self.assertRaisesRegex(ValueError, "size limit"):
                get_native_catalog_row(runtime, edited.cache, 16, 4, "raw_nodes", 3,
                                       max_record_bytes=0)
            restored = self.root / "edited-restored.sqlite"
            export_native_catalog_sqlite(runtime, edited.cache, 16, restored)
            self.assertEqual(native_outgoing_edges(runtime, edited.cache, 16, 4, 0),
                             outgoing_edges(restored, 0))
            self.assertEqual(native_incoming_edges(runtime, edited.cache, 16, 4, 3, kind=1),
                             incoming_edges(restored, 3, kind=1))
            expected_inspection = inspect_node(restored, 3)
            self.assertEqual(inspect_native_node(runtime, edited.cache, 16, 3), expected_inspection)
            batch = inspect_native_nodes(runtime, edited.cache, 16, [3, 4, 3], max_nodes=3)
            self.assertEqual(batch, [inspect_node(restored, 3), inspect_node(restored, 4),
                                     inspect_node(restored, 3)])
            batch[0]["node"]["intention"] = "independent"
            self.assertEqual(batch[2]["node"]["intention"], "updated")
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                inspect_native_nodes(runtime, edited.cache, 16, [4, 3], max_edges=4)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                inspect_native_nodes(runtime, edited.cache, 16, [3, 99999])
            with self.assertRaisesRegex(ValueError, "request count exceeds"):
                inspect_native_nodes(runtime, edited.cache, 16, [3, 4, 3], max_nodes=2)
            for options in ({"max_results": 2}, {"max_results": 1, "lower": 3},
                            {"max_results": 1, "kind": MIN_ID, "intention": "updated"},
                            {"max_results": 3, "activated": 0}, {"max_results": 2, "lower": 4, "upper": 3}):
                with self.subTest(search=options):
                    self.assertEqual(search_native_nodes(runtime, edited.cache, 16, **options),
                                     search_nodes(restored, **options))
            total_edges = len(expected_inspection["incoming"]) + len(expected_inspection["outgoing"])
            with self.assertRaisesRegex(ValueError, "exceeds limit"):
                inspect_native_node(runtime, edited.cache, 16, 3, max_edges=total_edges - 1)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                inspect_native_node(runtime, edited.cache, 16, 99999)
            with closing(sqlite3.connect(restored)) as connection:
                self.assertEqual(connection.execute(
                    "SELECT intention FROM raw_nodes WHERE id = 3").fetchone(), ("updated",))
            with NativeCatalogJournal(runtime, str(self.root / "planned-noop-temp")) as journal:
                result = apply_native_catalog_edits(
                    runtime, [{"op": "delete", "table": 2, "key": 9999}],
                    edited.cache, journal.handle, 5702, 16, 4, directory_path=str(self.root),
                    database_name="planned-published", temporary_name="planned-noop-temp",
                    journal_name="planned-noop-journal",
                )
            self.assertEqual(result, {"puts": 0, "deleted": 0, "missing": 1, "staged_pages": 0})
            with NativeCatalogJournal(runtime, str(self.root / "planned-invalid-temp")) as journal:
                with self.assertRaises(NativeCatalogError):
                    apply_structured_native_catalog_edits(
                        runtime, [{"op": "delete", "table": "raw_nodes", "key": 3}],
                        edited.cache, journal.handle, 5701, 16, directory_path=str(self.root),
                        database_name="planned-published", temporary_name="planned-invalid-temp",
                        journal_name="planned-invalid-journal",
                    )
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-invalid-journal",
        ) as unchanged:
            restored = self.root / "unchanged-restored.sqlite"
            export_native_catalog_sqlite(runtime, unchanged.cache, 16, restored)
            with closing(sqlite3.connect(restored)) as connection:
                self.assertEqual(connection.execute(
                    "SELECT intention FROM raw_nodes WHERE id = 3").fetchone(), ("updated",))
            with NativeCatalogJournal(runtime, str(self.root / "planned-semantic-temp")) as journal:
                with self.assertRaises(ValueError):
                    apply_structured_native_catalog_edits(
                        runtime, [{"op": "put", "table": "integer_constants",
                                   "row": {"node_id": 1, "value": 123}}],
                        unchanged.cache, journal.handle, 5703, 16, directory_path=str(self.root),
                        database_name="planned-published", temporary_name="planned-semantic-temp",
                        journal_name="planned-semantic-journal", semantic_profile="executable")
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-semantic-journal",
        ) as unchanged:
            row = get_native_catalog_row(runtime, unchanged.cache, 16, 4, "integer_constants", 1)
            self.assertEqual(row["value"], MIN_ID)
            with self.assertRaises(ValueError):
                validate_native_catalog_semantics(runtime, unchanged.cache, 16, profile="executable")
            byte_batch = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "value", "kind": int(NodeKind.BYTES_CONSTANT), "value": "00ff"}]}
            with NativeCatalogJournal(runtime, str(self.root / "planned-graph-invalid-temp")) as journal:
                with self.assertRaisesRegex(ValueError, "does not support byte literals"):
                    apply_native_graph_batch(
                        runtime, byte_batch, unchanged.cache, journal.handle, 5704, 16,
                        directory_path=str(self.root), database_name="planned-published",
                        temporary_name="planned-graph-invalid-temp", journal_name="planned-graph-invalid-journal")
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-graph-invalid-journal",
        ) as view:
            graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "value", "kind": int(NodeKind.INTEGER_CONSTANT), "value": MIN_ID},
                {"op": "remove_edge", "id": MIN_ID},
                {"op": "update_edge", "id": 0, "position": 1}]}
            expected_result = apply_batch(restored, graph)
            with NativeCatalogJournal(runtime, str(self.root / "planned-graph-temp")) as journal:
                result = apply_native_graph_batch(
                    runtime, graph, view.cache, journal.handle, 5705, 16, directory_path=str(self.root),
                    database_name="planned-published", temporary_name="planned-graph-temp",
                    journal_name="planned-graph-journal")
            self.assertEqual(result["graph"], expected_result)
            self.assertEqual((result["changes"], result["puts"], result["deleted"]), (4, 3, 1))
        with RecoveredNativeCatalog(
            runtime, str(self.root / "planned-published"), 1, 126, directory_path=str(self.root),
            database_name="planned-published", journal_name="planned-graph-journal",
        ) as view:
            final = self.root / "planned-graph-result.sqlite"
            export_native_catalog_sqlite(runtime, view.cache, 16, final)
            self.assertEqual(export_json(final), export_json(restored))

    def test_signed_edges_and_ordered_scans(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/signed-edges.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        exports = {item["external_id"]: item["node_id"] for item in source["public_functions"]}
        for operation, bound in ((5, "Exclusive"), (6, "Inclusive"), (7, "Unused")):
            functions = inspect_function(self.root / "signed-edges.sqlite", exports[operation])["functions"]
            signature = next(item["signature"] for item in functions if item["node_id"] == exports[operation])
            self.assertTrue(signature["parameters"][3]["intention"].startswith(bound))
            self.assertTrue(all(parameter["intention"] for parameter in signature["parameters"]))
            self.assertEqual(signature["returns"][0]["intention"], "One if an edge was copied, otherwise zero.")
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 19), (0, 0))
        pages = [None] * 20
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("signed-edges", pages)
        _, write_set = self.call(18, 1, cache, 3)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(21), self.buffer())
        common = (write_set, directory, roots)
        work_buffers = (root, leaf, overflow, ownership, work)
        record, output = self.buffer(EDGE_SIZE), self.buffer(EDGE_SIZE)
        ids = [MIN_ID, MIN_ID + 1, -42, -2, -1, 0, 1, 2, 43, 2**63 - 1]
        for edge_id in reversed(ids):
            self.assertEqual(self.call(27, 6, edge_id, 0, 1, 1, 0, record), (0, 0))
            self.assertEqual(self.call(48, 1, *common, edge_id, record, *work_buffers, scratch)[0], 0)
        for edge_id in ids:
            self.assertEqual(self.call(48, 3, *common, edge_id, *work_buffers), (0, 1))
            self.assertEqual(self.call(48, 2, *common, edge_id, output, *work_buffers), (0, EDGE_SIZE))
            self.assertEqual(self.call(27, 8, output), (0, edge_id))

        def verify_physical_batches():
            groups = {
                3: sorted((edge_id, edge_id) for edge_id in ids if edge_id > 0),
                8: sorted((-edge_id, edge_id) for edge_id in ids if MIN_ID < edge_id < 0),
                9: [(key, edge_id) for key, edge_id in ((1, MIN_ID), (2, 0)) if edge_id in ids],
            }
            for table, expected in groups.items():
                for size in (88, 168, 201):
                    batch, after, actual = self.buffer(size), 0, []
                    while True:
                        error, used = self.call(48, 8, *common, table, after, *work_buffers, batch)
                        self.assertEqual(error, 0)
                        data = self.contents(batch, used)
                        count = int.from_bytes(data[:8], "little")
                        self.assertEqual(used, 8 + count * (24 + EDGE_SIZE))
                        if not count:
                            break
                        for index in range(count):
                            offset = 8 + index * (24 + EDGE_SIZE)
                            key = int.from_bytes(data[offset:offset + 8], "little")
                            self.assertEqual(int.from_bytes(data[offset + 8:offset + 16], "little"), EDGE_SIZE)
                            self.assertEqual(int.from_bytes(data[offset + 16:offset + 24], "little"), EDGE_SIZE)
                            self.write(output, data[offset + 24:offset + 24 + EDGE_SIZE])
                            actual.append((key, self.call(27, 8, output)[1]))
                            after = key
                    self.assertEqual(actual, expected)

        verify_physical_batches()
        self.assertNotEqual(self.call(48, 8, *common, 2, 0, *work_buffers, self.buffer(88))[0], 0)
        self.assertNotEqual(self.call(48, 8, *common, 3, 0, *work_buffers, self.buffer(87))[0], 0)
        self.assertNotEqual(self.call(48, 8, *common, 3, 0, *work_buffers, root)[0], 0)
        self.assertEqual(self.call(27, 6, 1, 0, 1, 1, 0, record), (0, 0))
        self.assertEqual(self.call(45, 2, *common, 9, 1, record, 0, EDGE_SIZE, *work_buffers, scratch)[0], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        batch, first = self.buffer(168), self.buffer(0)
        self.assertNotEqual(self.call(48, 8, *common, 9, 0, *work_buffers, batch)[0], 0)
        last = self.buffer(0)
        for handle in range(first + 1, last):
            self.assertNotEqual(self.call(6, 11, handle)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(27, 6, MIN_ID, 0, 1, 1, 0, record), (0, 0))
        self.assertEqual(self.call(48, 1, *common, MIN_ID, record, *work_buffers, scratch)[0], 0)
        self.assertEqual(self.call(45, 2, *common, 3, 55, record, 0, EDGE_SIZE - 1, *work_buffers, scratch)[0], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(48, 8, *common, 3, 54, *work_buffers, batch)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertNotEqual(self.call(45, 3, *common, 3, 55, *work_buffers)[1], 0)
        bounds = [MIN_ID, MIN_ID + 1, MIN_ID + 2, -43, -42, -3, -2, -1, 0, 1, 3, 43, 44, 2**63 - 1]
        def verify_scans():
            before = self.contents(output, EDGE_SIZE)
            self.assertEqual(self.call(48, 7, *common, 0, output, *work_buffers), (0, int(bool(ids))))
            if ids:
                self.assertEqual(self.call(27, 8, output), (0, ids[0]))
            else:
                self.assertEqual(self.contents(output, EDGE_SIZE), before)
            for bound in bounds:
                for operation, index in ((5, bisect.bisect_right(ids, bound)),
                                         (6, bisect.bisect_right(ids, bound) - 1)):
                    expected = ids[index] if 0 <= index < len(ids) else None
                    before = self.contents(output, EDGE_SIZE)
                    self.assertEqual(self.call(48, operation, *common, bound, output, *work_buffers),
                                     (0, int(expected is not None)))
                    if expected is None:
                        self.assertEqual(self.contents(output, EDGE_SIZE), before)
                    else:
                        self.assertEqual(self.call(27, 8, output), (0, expected))

        verify_scans()
        self.assertNotEqual(self.call(48, 1, *common, 2, record, *work_buffers, scratch)[0], 0)
        for edge_id in (MIN_ID, 0, -1, 2**63 - 1):
            self.assertNotEqual(self.call(48, 4, *common, edge_id, *work_buffers)[1], 0)
            ids.remove(edge_id)
        verify_scans()
        verify_physical_batches()
        for edge_id in ids[:]:
            self.assertNotEqual(self.call(48, 4, *common, edge_id, *work_buffers)[1], 0)
            ids.remove(edge_id)
            verify_scans()
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    @unittest.skipIf(os.name == "nt", "Windows journal publication is unsupported")
    def test_ten_table_snapshot_stage_commit_scan_and_export(self):
        sqlite_path = self.root / "byte-snapshot.sqlite"
        initialize(sqlite_path)
        with closing(sqlite3.connect(sqlite_path)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   ((1, int(NodeKind.BYTES_CONSTANT)), (2, int(NodeKind.BYTES_CONSTANT))))
            connection.executemany("INSERT INTO bytes_constants VALUES (?, ?)",
                                   ((1, b""), (2, b"\x00\xff" * 2500)))
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        directory_path = str(self.root)
        with CatalogSnapshot(sqlite_path, table_count=10) as snapshot:
            expected = tuple(snapshot.records())
            self.assertEqual(create_native_catalog(
                runtime, directory_path=directory_path, database_name="byte-import",
                temporary_name="byte-import-bootstrap-temp", journal_name="byte-import-bootstrap-journal",
                identity=123, transaction=6001, free_pages=6, table_count=10), 6)
            scratch = self.buffer()
            database = runtime.open_recovered(
                str(self.root / "byte-import"), scratch, 123, directory_path=directory_path,
                database_name="byte-import", journal_name="byte-import-bootstrap-journal")
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            with NativeCatalogWorkspace(runtime, cache, 2, table_count=10) as workspace:
                work_args = (workspace.directory, workspace.roots, workspace.root, workspace.leaf,
                             workspace.overflow, workspace.ownership, workspace.left, workspace.right,
                             workspace.scratch, workspace.bitmap, workspace.page, workspace.indexes,
                             workspace.images, workspace.cycle_workspace)
                malformed = [(table, key, b"bad" if table == 10 and key == 2 else data)
                             for table, key, data in expected]
                with self.assertRaises((ValueError, NativeCatalogError)):
                    stage_new_native_catalog(runtime, iter(malformed), cache, 16, *work_args,
                                             write_buffer=runtime.write_buffer, table_count=10)
                with self.assertRaises((ValueError, NativeCatalogError)):
                    stage_new_native_catalog(runtime, iter(expected), cache, 16, *work_args,
                                             write_buffer=runtime.write_buffer)
                write_set, count = stage_new_native_catalog(
                    runtime, iter(expected), cache, 16, *work_args, write_buffer=runtime.write_buffer, table_count=10)
                self.assertEqual(count, len(expected))
                scanned = tuple(iter_native_catalog(
                    runtime, write_set, workspace.directory, workspace.roots, workspace.root, workspace.leaf,
                    workspace.overflow, workspace.ownership, workspace.bitmap, workspace.cycle_workspace,
                    read_buffer=runtime.read_buffer, table_count=10))
                self.assertEqual(scanned, expected)
                total_bytes = sum(len(data) for _, _, data in expected)
                with self.assertRaisesRegex(ValueError, "total record size exceeds"):
                    tuple(iter_native_catalog(
                        runtime, write_set, workspace.directory, workspace.roots, workspace.root, workspace.leaf,
                        workspace.overflow, workspace.ownership, workspace.bitmap, workspace.cycle_workspace,
                        read_buffer=runtime.read_buffer, table_count=10, max_total_record_bytes=total_bytes - 1))
                packed = self.buffer(8192)
                error, used = self.call(45, 16, write_set, workspace.directory, workspace.roots, 10, 0,
                                        workspace.root, workspace.leaf, workspace.overflow, workspace.ownership,
                                        workspace.bitmap, packed, 8192)
                self.assertEqual(error, 0)
                data = self.contents(packed, used)
                self.assertEqual(int.from_bytes(data[:8], "little"), 2)
                offset, entries = 8, []
                for _ in range(2):
                    key = int.from_bytes(data[offset:offset + 8], "little")
                    size = int.from_bytes(data[offset + 8:offset + 16], "little")
                    copied = int.from_bytes(data[offset + 16:offset + 24], "little")
                    offset += 24
                    self.assertEqual(copied, size)
                    entries.append((10, key, data[offset:offset + size]))
                    offset += size
                self.assertEqual(tuple(entries), tuple(reversed([row for row in expected if row[0] == 10])))
                self.assertEqual(offset, used)
                staged = self.call(18, 3, write_set)[1]
                with NativeCatalogJournal(runtime, str(self.root / "byte-import-temp")) as journal:
                    self.assertEqual(runtime.commit_catalog(
                        write_set, journal.handle, 6002, workspace.scratch, self.buffer(staged * 8),
                        self.buffer(staged * PAGE_SIZE), workspace.directory, workspace.roots, workspace.root,
                        workspace.leaf, workspace.overflow, workspace.ownership, workspace.bitmap,
                        workspace.cycle_workspace, directory_path=directory_path, database_name="byte-import",
                        temporary_name="byte-import-temp", journal_name="byte-import-journal", table_count=10),
                        staged)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-import"), scratch, 123, directory_path=directory_path,
                database_name="byte-import", journal_name="byte-import-journal")
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            with NativeCatalogWorkspace(runtime, cache, 2, table_count=10) as workspace:
                scanned = tuple(iter_native_catalog(
                    runtime, write_set, workspace.directory, workspace.roots, workspace.root, workspace.leaf,
                    workspace.overflow, workspace.ownership, workspace.bitmap, workspace.cycle_workspace,
                    read_buffer=runtime.read_buffer, table_count=10))
                self.assertEqual(snapshot.verify(iter(scanned)), len(expected))
                exported = self.root / "byte-export.sqlite"
                write_catalog_sqlite(scanned, exported, table_count=10)
                self.assertEqual(export_json(exported), export_json(sqlite_path))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
            self.assertEqual(create_native_catalog(
                runtime, directory_path=directory_path, database_name="byte-managed",
                temporary_name="byte-managed-bootstrap-temp", journal_name="byte-managed-bootstrap-journal",
                identity=124, transaction=6011, free_pages=6, table_count=10), 6)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-managed-bootstrap-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            with NativeCatalogJournal(runtime, str(self.root / "byte-managed-temp")) as journal:
                self.assertEqual(import_catalog_snapshot(
                    runtime, snapshot, cache, journal.handle, 6012, 16, directory_path=directory_path,
                    database_name="byte-managed", temporary_name="byte-managed-temp",
                    journal_name="byte-managed-journal"), len(expected))
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-managed-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            self.assertEqual(verify_native_catalog(runtime, snapshot, cache, 1), len(expected))
            self.assertEqual(count_native_catalog_nodes(runtime, cache, 1, table_count=10), 2)
            self.assertEqual(get_native_catalog_rows(
                runtime, cache, 1, 2, [("bytes_constants", 1), ("bytes_constants", 2),
                                       ("bytes_constants", 3), ("bytes_constants", 1)], table_count=10),
                [{"node_id": 1, "value": b""}, {"node_id": 2, "value": b"\x00\xff" * 2500},
                 None, {"node_id": 1, "value": b""}])
            self.assertEqual(list(iter_native_catalog_rows(
                runtime, cache, 1, 2, "bytes_constants", lower=2, upper=3, table_count=10)),
                [{"node_id": 2, "value": b"\x00\xff" * 2500}])
            self.assertEqual(native_outgoing_edges(runtime, cache, 1, 2, 1, table_count=10), [])
            self.assertEqual(native_incoming_edges(runtime, cache, 1, 2, 2, table_count=10), [])
            managed_export = self.root / "byte-managed-export.sqlite"
            total_bytes = sum(len(data) for _, _, data in expected)
            rejected_export = self.root / "byte-rejected-export.sqlite"
            with self.assertRaisesRegex(ValueError, "total record size exceeds"):
                export_native_catalog_sqlite(runtime, cache, 1, rejected_export, table_count=10,
                                             max_catalog_bytes=total_bytes - 1)
            self.assertFalse(rejected_export.exists())
            export_native_catalog_sqlite(runtime, cache, 1, managed_export, table_count=10,
                                         max_catalog_records=len(expected), max_catalog_bytes=total_bytes)
            self.assertEqual(export_json(managed_export), export_json(sqlite_path))
            for node_id in (1, 2):
                self.assertEqual(inspect_native_node(runtime, cache, 1, node_id, max_edges=0, table_count=10),
                                 inspect_node(managed_export, node_id, max_edges=0))
            self.assertEqual(inspect_native_nodes(runtime, cache, 1, [2, 1, 2], max_edges=0, table_count=10),
                             [inspect_node(managed_export, item) for item in (2, 1, 2)])
            for options in ({"max_results": 1}, {"max_results": 2, "kind": int(NodeKind.BYTES_CONSTANT)},
                            {"max_results": 1, "activated": 0}):
                self.assertEqual(search_native_nodes(runtime, cache, 1, table_count=10, **options),
                                 search_nodes(managed_export, **options))
            with NativeCatalogJournal(runtime, str(self.root / "byte-invalid-temp")) as journal:
                with self.assertRaises((ValueError, NativeCatalogError)):
                    apply_structured_native_catalog_edits(
                        runtime, [{"op": "delete", "table": "raw_nodes", "key": 2}], cache,
                        journal.handle, 6013, 16, directory_path=directory_path, database_name="byte-managed",
                        temporary_name="byte-invalid-temp", journal_name="byte-invalid-journal", table_count=10)
            self.assertEqual((self.root / "byte-invalid-temp").stat().st_size, 0)
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-invalid-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            self.assertEqual(get_native_catalog_row(
                runtime, cache, 1, 2, "bytes_constants", 2, table_count=10),
                {"node_id": 2, "value": b"\x00\xff" * 2500})
            edits = [{"op": "delete", "table": "bytes_constants", "key": 1},
                     {"op": "delete", "table": "raw_nodes", "key": 1},
                     {"op": "put", "table": "raw_nodes",
                      "row": {"id": 3, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1}},
                     {"op": "put", "table": "bytes_constants", "row": {"node_id": 3, "value": b"\x00Z"}}]
            with NativeCatalogJournal(runtime, str(self.root / "byte-edit-temp")) as journal:
                summary = apply_structured_native_catalog_edits(
                    runtime, edits, cache, journal.handle, 6014, 16, directory_path=directory_path,
                    database_name="byte-managed", temporary_name="byte-edit-temp", journal_name="byte-edit-journal",
                    table_count=10)
                self.assertEqual((summary["puts"], summary["deleted"], summary["missing"]), (2, 2, 0))
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-edit-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            self.assertEqual(count_native_catalog_nodes(runtime, cache, 1, table_count=10), 2)
            self.assertEqual(list(iter_native_catalog_rows(runtime, cache, 1, 2, "bytes_constants",
                                                           table_count=10)),
                             [{"node_id": 2, "value": b"\x00\xff" * 2500}, {"node_id": 3, "value": b"\x00Z"}])
            expected_graph = self.root / "byte-graph-expected.sqlite"
            export_native_catalog_sqlite(runtime, cache, 1, expected_graph, table_count=10)
            graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "value", "kind": int(NodeKind.BYTES_CONSTANT),
                 "value": "00ff80", "intention": "native graph"},
                {"op": "edge", "source": 0, "target": "value", "kind": 1, "position": 5}]}
            with NativeCatalogJournal(runtime, str(self.root / "byte-graph-limit-temp")) as journal:
                with self.assertRaisesRegex(ValueError, "change count exceeds limit"):
                    apply_native_graph_batch(
                        runtime, graph, cache, journal.handle, 6016, 16, directory_path=directory_path,
                        database_name="byte-managed", temporary_name="byte-graph-limit-temp",
                        journal_name="byte-graph-limit-journal", max_changes=1, table_count=10)
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-graph-limit-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            self.assertEqual(count_native_catalog_nodes(runtime, cache, 1, table_count=10), 2)
            expected_result = apply_batch(expected_graph, graph)
            with NativeCatalogJournal(runtime, str(self.root / "byte-graph-temp")) as journal:
                result = apply_native_graph_batch(
                    runtime, graph, cache, journal.handle, 6017, 16, directory_path=directory_path,
                    database_name="byte-managed", temporary_name="byte-graph-temp", journal_name="byte-graph-journal",
                    max_changes=3, table_count=10)
            self.assertEqual(result["graph"], expected_result)
            self.assertEqual((result["changes"], result["puts"], result["deleted"]), (3, 3, 0))
            self.close_chain(database, cache)
            database = runtime.open_recovered(
                str(self.root / "byte-managed"), scratch, 124, directory_path=directory_path,
                database_name="byte-managed", journal_name="byte-graph-journal")
            error, cache = self.call(11, 1, database, 1, 124, scratch)
            self.assertEqual(error, 0)
            actual_graph = self.root / "byte-graph-actual.sqlite"
            export_native_catalog_sqlite(runtime, cache, 16, actual_graph, table_count=10)
            self.assertEqual(export_json(actual_graph), export_json(expected_graph))
            with NativeCatalogJournal(runtime, str(self.root / "byte-noop-temp")) as journal:
                self.assertEqual(apply_native_catalog_edits(
                    runtime, [], cache, journal.handle, 6015, 16, 3, directory_path=directory_path,
                    database_name="byte-managed", temporary_name="byte-noop-temp", journal_name="byte-noop-journal",
                    table_count=10), {"puts": 0, "deleted": 0, "missing": 0, "staged_pages": 0})
            self.assertEqual((self.root / "byte-noop-temp").stat().st_size, 0)
            self.close_chain(database, cache)
            plan = plan_native_migration(snapshot, directory_path=directory_path, destination_name="byte-published",
                                         identity=125, first_transaction=6020, capacity=16, growth_steps=2)
            self.assertEqual(migrate_snapshot_to_native(runtime, snapshot, **plan["options"]), len(expected))
            recovery_name = plan["options"]["attempts"][0]["journal_name"]
            with RecoveredNativeCatalog(runtime, str(self.root / "byte-published"), 1, 125,
                                        directory_path=directory_path, database_name="byte-published",
                                        journal_name=recovery_name) as view:
                self.assertEqual(verify_native_catalog(runtime, snapshot, view.cache, 1), len(expected))
                published_export = self.root / "byte-published-export.sqlite"
                export_native_catalog_sqlite(runtime, view.cache, 1, published_export, table_count=10)
            self.assertEqual(export_json(published_export), export_json(sqlite_path))
            retry = plan_native_migration(snapshot, directory_path=directory_path, destination_name="byte-retry",
                                          identity=126, first_transaction=6050, capacity=16, growth_steps=2)
            retry["options"]["free_pages"] = 0
            self.assertEqual(migrate_snapshot_to_native(runtime, snapshot, **retry["options"]), len(expected))
            recovery_name = retry["options"]["attempts"][1]["journal_name"]
            with RecoveredNativeCatalog(runtime, str(self.root / "byte-retry"), 1, 126,
                                        directory_path=directory_path, database_name="byte-retry",
                                        journal_name=recovery_name) as view:
                self.assertEqual(verify_native_catalog(runtime, snapshot, view.cache, 1), len(expected))

    def test_bootstrap_ten_table_catalog(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        options = dict(directory_path=str(self.root), database_name="byte-bootstrap",
                       temporary_name="byte-bootstrap-temp", journal_name="byte-bootstrap-journal",
                       identity=123, transaction=5901, free_pages=2, table_count=10)
        if os.name == "nt":
            with self.assertRaises(NativeCatalogError):
                create_native_catalog(runtime, **options)
            return
        self.assertEqual(create_native_catalog(runtime, **options), 2)
        scratch = self.buffer()
        database = runtime.open_recovered(
            str(self.root / "byte-bootstrap"), scratch, 123, directory_path=str(self.root),
            database_name="byte-bootstrap", journal_name="byte-bootstrap-journal")
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 2)
        with NativeCatalogWorkspace(runtime, cache, 0, table_count=10) as workspace:
            common = (write_set, workspace.directory, workspace.roots)
            buffers = (workspace.root, workspace.leaf, workspace.overflow, workspace.ownership, workspace.bitmap)
            self.assertEqual(self.call(46, 5, *common, 10, 0, *buffers), (0, 0))
            metadata = self.buffer(METADATA_SIZE)
            self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
            self.assertEqual(self.call(46, 1, *common, 1, 1, metadata, *buffers, workspace.scratch)[0], 0)
            self.assertEqual(self.call(57, 1, *common, *buffers, workspace.cycle_workspace), (0, 1))
            self.assertNotEqual(self.call(49, 1, *common, *buffers, workspace.cycle_workspace)[0], 0)
            with NativeCatalogJournal(runtime, str(self.root / "byte-commit-temp")) as journal:
                self.assertEqual(runtime.commit_catalog(
                    write_set, journal.handle, 5902, workspace.scratch, self.buffer(8), self.buffer(PAGE_SIZE),
                    *common[1:], *buffers, workspace.cycle_workspace, directory_path=str(self.root),
                    database_name="byte-bootstrap", temporary_name="byte-commit-temp",
                    journal_name="byte-commit-journal", table_count=10), 1)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
        database = runtime.open_recovered(
            str(self.root / "byte-bootstrap"), scratch, 123, directory_path=str(self.root),
            database_name="byte-bootstrap", journal_name="byte-commit-journal")
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        with NativeCatalogJournal(runtime, str(self.root / "byte-grow-temp")) as journal:
            self.assertEqual(grow_native_catalog(
                runtime, cache, journal.handle, 5903, 1, 0, directory_path=str(self.root),
                database_name="byte-bootstrap", temporary_name="byte-grow-temp",
                journal_name="byte-grow-journal", table_count=10), 1)
        self.close_chain(database, cache)
        database = runtime.open_recovered(
            str(self.root / "byte-bootstrap"), scratch, 123, directory_path=str(self.root),
            database_name="byte-bootstrap", journal_name="byte-grow-journal")
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 1)
        with NativeCatalogWorkspace(runtime, cache, 0, table_count=10) as workspace:
            self.assertEqual(self.call(57, 1, write_set, workspace.directory, workspace.roots,
                                       workspace.root, workspace.leaf, workspace.overflow, workspace.ownership,
                                       workspace.bitmap, workspace.cycle_workspace), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_byte_graph_validated_file_growth_and_shrink(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/byte-validated-growth.json").read_text(
            encoding="utf-8"))
        self.assertEqual(source, generate_validated_growth(byte_catalog=True))
        for operation, target in ((1, 25), (2, 23)):
            with self.subTest(operation=operation):
                directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
                self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, 22), (0, 0))
                self.assertEqual(self.call(25, 4, bitmap, 23), (0, 0))
                pages = [None] * 23
                pages[1], pages[22] = self.contents(bitmap), bytes(PAGE_SIZE)
                for table in range(1, 11):
                    root_id, leaf_id = 2 * table + 1, 2 * table + 2
                    self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
                    self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
                pages[0] = self.contents(directory)
                name = f"byte-graph-resize-{operation}"
                database, cache = self.open_chain(name, pages)
                _, write_set = self.call(18, 1, cache, 4)
                roots, root, leaf, overflow, ownership, work, workspace = (
                    self.buffer(80), self.buffer(), self.buffer(), self.buffer(), self.buffer(24),
                    self.buffer(), self.buffer(17))
                common, buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
                metadata, data, node, byte_record = (
                    self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, 17))
                self.write(data, b"x")
                self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
                self.assertEqual(self.call(27, 14, NodeKind.TEXT_CONSTANT, 1, data, 0, 1, node), (0, 0))
                self.assertEqual(self.call(32, 7, data, 0, 1, byte_record), (0, 0))
                for table, record in ((1, metadata), (2, node), (10, byte_record)):
                    self.assertEqual(self.call(46, 1, *common, table, 1, record, *buffers, scratch)[0], 0)
                journal = self.open_journal(f"{name}-temp")
                resize = getattr(self.loaded[58], f"gubid_lib_58_fn_{operation}")
                resize.argtypes = [ctypes.c_int64] * 15 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                resize.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                index_count, image_count = (5, 6) if operation == 1 else (6, 5)
                parameters = (write_set, journal, 5800 + operation, target, scratch,
                              self.buffer(index_count * 8), self.buffer(image_count * PAGE_SIZE),
                              directory, roots, *buffers, workspace, value(str(self.root).encode()),
                              value(name.encode()), value(f"{name}-temp".encode()),
                              value(f"{name}-journal".encode()))
                self.assertNotEqual(resize(*parameters, ctypes.byref(result)), 0)
                self.assertEqual((self.root / f"{name}-temp").stat().st_size, 0)
                self.assertEqual(self.call(27, 14, NodeKind.BYTES_CONSTANT, 1, data, 0, 1, node), (0, 0))
                self.assertEqual(self.call(46, 1, *common, 2, 1, node, *buffers, scratch)[0], 0)
                error = resize(*parameters, ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.close_chain(database, cache)
                if not error:
                    self.assertEqual((self.root / name).stat().st_size, target * PAGE_SIZE)
                    handle = ctypes.c_int64()
                    self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                        value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
                    self.assertEqual(self.call(6, 8, handle.value, 2)[0], 0)
                    error, cache = self.call(11, 1, handle.value, 1, 123, scratch)
                    self.assertEqual(error, 0)
                    _, write_set = self.call(18, 1, cache, 4)
                    ownership = self.buffer(target)
                    self.assertEqual(self.call(57, 1, write_set, directory, roots, root, leaf, overflow,
                                               ownership, work, workspace), (0, 3))
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    self.close_chain(handle.value, cache)

    def test_byte_table_growing_put_and_overflow_replacement(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/growing-catalog.json").read_text(
            encoding="utf-8"))
        self.assertEqual(source, generate_growing())
        directory, bitmap, root, leaf = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 10, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 7), (0, 0))
        for page_id in range(5, 9):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain(
            "growing-byte-table", [self.contents(directory), self.contents(bitmap),
                                   self.contents(root), self.contents(leaf)] + [bytes(PAGE_SIZE)] * 4)
        _, write_set = self.call(18, 1, cache, 8)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(), self.buffer(9), self.buffer())
        left, right, scratch, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        common, buffers = (write_set, directory, roots), (root, leaf, overflow, ownership)
        data, large, small = self.buffer(5000), self.buffer(5016), self.buffer(16)
        self.write(data, b"\xff" * 5000)
        self.assertEqual(self.call(32, 7, data, 0, 5000, large), (0, 0))
        self.assertEqual(self.call(32, 7, data, 0, 0, small), (0, 0))

        def put(table, record, envelope, key=1):
            return self.call(51, 1, *common, table, key, record, *buffers, left, right, scratch,
                             envelope, work, page, indexes, images)

        error, result = put(10, large, self.buffer(VALUE_HEADER))
        self.assertEqual(error, 0)
        self.assertGreater(result, 0)
        output = self.buffer(5016)
        self.assertEqual(self.call(46, 2, *common, 10, 1, output, *buffers, work), (0, 5016))
        self.assertEqual(self.contents(output, 5016), self.contents(large, 5016))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(put(10, self.buffer(16), self.buffer(VALUE_HEADER + 16))[0], 0)
        for table in (8, 9, 11):
            self.assertNotEqual(put(table, small, self.buffer(VALUE_HEADER + 16))[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        error, result = put(10, small, self.buffer(VALUE_HEADER + 16))
        self.assertEqual(error, 0)
        self.assertNotEqual(result, -1)
        self.assertEqual(self.call(46, 2, *common, 10, 1, self.buffer(16), *buffers, work), (0, 16))
        self.assertEqual(self.call(51, 3, *common, 10, 1, *buffers, work), (0, 1))
        medium = self.buffer(1816)
        self.assertEqual(self.call(32, 7, data, 0, 1800, medium), (0, 0))
        for key in (1, 2):
            self.assertEqual(put(10, medium, self.buffer(VALUE_HEADER + 1816), key), (0, 0))
        error, result = put(10, medium, self.buffer(VALUE_HEADER + 1816), 3)
        self.assertEqual(error, 0)
        self.assertGreater(result, 0)
        self.assertEqual(self.call(46, 5, *common, 10, 2, *buffers, work), (0, 3))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_byte_graph_validation_and_commit(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/byte-graph-validation.json").read_text(
            encoding="utf-8"))
        self.assertEqual(source, generate_byte_validation())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 21), (0, 0))
        pages = [None] * 22
        pages[1] = self.contents(bitmap)
        for table in range(1, 11):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("byte-graph", pages)
        _, write_set = self.call(18, 1, cache, 10)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(80), self.buffer(), self.buffer(), self.buffer(), self.buffer(23), self.buffer())
        common, buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        metadata, text, node, byte_record, edge, workspace = (
            self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, 17, EDGE_SIZE, 17))
        self.write(text, b"x")
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 1, 1, metadata, *buffers, scratch)[0], 0)
        self.assertEqual(self.call(27, 14, NodeKind.TEXT_CONSTANT, 1, text, 0, 1, node), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 2, 1, node, *buffers, scratch)[0], 0)
        self.write(text, b"\xff")
        self.assertEqual(self.call(32, 7, text, 0, 1, byte_record), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 10, 1, byte_record, *buffers, scratch)[0], 0)
        self.assertEqual(self.call(49, 3, *common, *buffers, workspace), (0, 2))
        self.assertNotEqual(self.call(49, 1, *common, *buffers, workspace)[0], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(57, 1, *common, *buffers, workspace)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.write(text, b"x")
        self.assertEqual(self.call(27, 14, NodeKind.BYTES_CONSTANT, 1, text, 0, 1, node), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 2, 1, node, *buffers, scratch)[0], 0)
        self.assertEqual(self.call(27, 6, -1, 1, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(48, 1, *common, -1, edge, *buffers, scratch)[0], 0)
        self.assertNotEqual(self.call(57, 1, *common, *buffers, workspace)[0], 0)
        journal = self.open_journal("byte-graph-temp")
        commit = self.loaded[57].gubid_lib_57_fn_2
        commit.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        count = self.call(18, 3, write_set)[1]
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 5701, scratch, self.buffer(count * 8),
                      self.buffer(count * PAGE_SIZE), directory, roots, *buffers, workspace,
                      value(str(self.root).encode()), value(b"byte-graph"),
                      value(b"byte-graph-temp"), value(b"byte-graph-journal"))
        self.assertNotEqual(commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual((self.root / "byte-graph-temp").stat().st_size, 0)
        self.assertEqual(self.call(27, 6, -1, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(48, 1, *common, -1, edge, *buffers, scratch)[0], 0)
        self.assertEqual(self.call(57, 1, *common, *buffers, workspace), (0, 4))
        error = commit(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "byte-graph").encode()), 1, ctypes.byref(handle)), 0)
            self.assertEqual(self.call(6, 8, handle.value, 2)[0], 0)
            error, cache = self.call(11, 1, handle.value, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 10)
            self.assertEqual(self.call(57, 1, write_set, directory, roots, *buffers, workspace), (0, 4))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(handle.value, cache)

    def test_signed_graph_validation_and_commit(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/signed-graph-validation.json").read_text(
            encoding="utf-8"))
        self.assertEqual(source, generate_validation())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 19), (0, 0))
        pages = [None] * 20
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("signed-graph", pages)
        _, write_set = self.call(18, 1, cache, 9)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(21), self.buffer())
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        metadata, text, node, edge = (
            self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, EDGE_SIZE))
        self.write(text, b"x")
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 1, 1, metadata, *work_buffers, scratch)[0], 0)
        self.assertEqual(self.call(49, 1, *common, *work_buffers, self.buffer(0)), (0, 1))
        for node_id in (1, 2, 3):
            self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1, node), (0, 0))
            self.assertEqual(self.call(46, 1, *common, 2, node_id, node, *work_buffers, scratch)[0], 0)

        def put_edge(edge_id, source, target, kind=1):
            self.assertEqual(self.call(27, 6, edge_id, source, target, kind, 0, edge), (0, 0))
            self.assertEqual(self.call(48, 1, *common, edge_id, edge, *work_buffers, scratch)[0], 0)

        for edge_id, source, target in ((MIN_ID, 1, 2), (0, 2, 3), (5, 0, 1)):
            put_edge(edge_id, source, target)
        workspace = self.buffer(51)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        for size in (50, 52):
            self.assertNotEqual(self.call(49, 1, *common, *work_buffers, self.buffer(size))[0], 0)
            self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertNotEqual(self.call(47, 1, *common, *work_buffers)[0], 0)
        self.assertNotEqual(self.call(47, 2, *common, *work_buffers, workspace)[0], 0)

        def check(valid, expected=None):
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            first = self.buffer(0)
            error, count = self.call(49, 1, *common, *work_buffers, workspace)
            last = self.buffer(0)
            self.assertGreater(last, first + 1)
            for handle in range(first + 1, last):
                self.assertNotEqual(self.call(6, 11, handle)[0], 0)
            self.assertEqual(error == 0, valid)
            if expected is not None:
                self.assertEqual(count, expected)
            self.assertEqual(self.contents(write_set, len(before)), before)

        check(True, 7)
        for node_id in (10, 99, 2**63 - 1):
            self.assertEqual(self.call(46, 1, *common, 2, node_id, node, *work_buffers, scratch)[0], 0)
        put_edge(7, 2, 10)
        put_edge(8, 10, 2**63 - 1)
        put_edge(10, 1, 10)
        put_edge(11, 2, 10)
        put_edge(12, 2**63 - 1, 2, 2)
        workspace = self.buffer(102)
        check(True, 15)
        put_edge(9, 2**63 - 1, 1)
        check(False)
        for edge_id in (7, 8, 9, 10, 11, 12):
            self.assertNotEqual(self.call(48, 4, *common, edge_id, *work_buffers)[1], 0)
        for node_id in (10, 99, 2**63 - 1):
            self.assertNotEqual(self.call(45, 3, *common, 2, node_id, *work_buffers)[1], 0)
        workspace = self.buffer(51)
        check(True, 7)
        put_edge(-1, 3, 1)
        check(False)
        journal = self.open_journal("signed-graph-temp")
        commit = self.loaded[49].gubid_lib_49_fn_2
        commit.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 4901, scratch, self.buffer(40), self.buffer(5 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work, workspace,
                      value(str(self.root).encode()), value(b"signed-graph"),
                      value(b"signed-graph-temp"), value(b"signed-graph-journal"))
        base_commit = self.loaded[47].gubid_lib_47_fn_3
        base_commit.argtypes = commit.argtypes
        base_commit.restype = ctypes.c_int64
        self.assertNotEqual(base_commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual((self.root / "signed-graph-temp").stat().st_size, 0)
        self.assertNotEqual(commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual((self.root / "signed-graph-temp").stat().st_size, 0)
        self.assertFalse((self.root / "signed-graph-journal").exists())
        put_edge(-1, 3, 1, 2)
        check(True, 8)
        put_edge(-1, 3, 99, 2)
        check(False)
        put_edge(-1, 99, 1, 2)
        check(False)
        put_edge(-1, 3, 1, 2)
        self.assertEqual(self.call(27, 6, -2, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(45, 2, *common, 8, 1, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        put_edge(-1, 3, 1, 2)
        self.assertEqual(self.call(45, 2, *common, 9, 3, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        self.assertNotEqual(self.call(45, 3, *common, 9, 3, *work_buffers)[1], 0)
        self.assertEqual(self.call(27, 6, 0, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(45, 2, *common, 9, 1, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        put_edge(MIN_ID, 1, 2)
        check(True, 8)
        error = commit(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 5)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "signed-graph").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 9)
            self.assertEqual(self.call(49, 1, write_set, directory, roots, *work_buffers, workspace), (0, 8))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_native_capacity_reports_split_routing_headroom(self):
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                directory, bitmap, root, leaf, right, scratch = (self.buffer() for _ in range(6))
                pages_count = 2 * table_count + 4
                self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, pages_count - 1), (0, 0))
                metadata = self.buffer(METADATA_SIZE)
                envelope = self.buffer(VALUE_HEADER + METADATA_SIZE)
                self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
                self.assertEqual(self.call(23, 1, metadata, 0, METADATA_SIZE, envelope), (0, 0))
                pages = [None] * pages_count
                pages[1] = self.contents(bitmap)
                for table in range(1, table_count + 1):
                    root_id, leaf_id = 2 * table + 1, 2 * table + 2
                    self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
                    self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    if table == 1:
                        self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0,
                                                   VALUE_HEADER + METADATA_SIZE, scratch), (0, 1))
                    if table in (2, 3):
                        extra = pages_count - 3 + table
                        self.assertEqual(self.call(14, 6, root, 0, 1, extra), (0, 0))
                        self.assertEqual(self.call(13, 10, right), (0, 0))
                        pages[extra - 1] = self.contents(right)
                    pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
                pages[0] = self.contents(directory)
                database, cache = self.open_chain(f"routing-capacity-{table_count}", pages)
                routing = inspect_native_capacity(runtime, cache, 4, table_count=table_count,
                                                  include_routing=True)["routing"]
                self.assertEqual([(item["table"], item["entries"]) for item in routing
                                  if item["entries"] > 1], [(2, 2), (3, 2)])
                self.close_chain(database, cache)

    def test_signed_graph_validation_lists_multiple_node_batches(self):
        for table_count in (9, 10):
            with self.subTest(table_count=table_count):
                directory, bitmap, root, leaf, right, scratch = (self.buffer() for _ in range(6))
                pages_count = 2 * table_count + 4
                node_right, edge_right = pages_count - 1, pages_count
                self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, pages_count - 1), (0, 0))
                pages = [None] * pages_count
                pages[1] = self.contents(bitmap)
                metadata, text, node, edge = (
                    self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, EDGE_SIZE))
                self.write(text, b"x")
                self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
                self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1, node), (0, 0))
                envelopes = {size: self.buffer(VALUE_HEADER + size)
                             for size in (METADATA_SIZE, NODE_HEADER + 1, EDGE_SIZE)}

                def insert(target, key, record, size):
                    envelope = envelopes[size]
                    self.assertEqual(self.call(23, 1, record, 0, size, envelope), (0, 0))
                    self.assertEqual(self.call(13, 5, target, key, envelope, 0, VALUE_HEADER + size, scratch),
                                     (0, 1))

                for table in range(1, table_count + 1):
                    root_id, leaf_id = 2 * table + 1, 2 * table + 2
                    self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
                    self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    if table in (2, 3):
                        extra, split = (node_right, 32) if table == 2 else (edge_right, 26)
                        self.assertEqual(self.call(14, 6, root, 0, split, extra), (0, 0))
                        self.assertEqual(self.call(13, 10, right), (0, 0))
                    if table == 1:
                        insert(leaf, 1, metadata, METADATA_SIZE)
                    elif table == 2:
                        for node_id in (*range(1, 65), 2**63 - 1):
                            insert(leaf if node_id <= 32 else right, node_id, node, NODE_HEADER + 1)
                    elif table == 3:
                        for edge_id in range(1, 53):
                            self.assertEqual(self.call(27, 6, edge_id, 1, 2, 2, 0, edge), (0, 0))
                            insert(leaf if edge_id <= 26 else right, edge_id, edge, EDGE_SIZE)
                    elif table == 8:
                        self.assertEqual(self.call(27, 6, -1, 1, 2, 2, 0, edge), (0, 0))
                        insert(leaf, 1, edge, EDGE_SIZE)
                    elif table == 9:
                        for key, edge_id, source, kind in ((1, MIN_ID, 1, 2), (2, 0, 0, 1)):
                            self.assertEqual(self.call(27, 6, edge_id, source, 2, kind, 0, edge), (0, 0))
                            insert(leaf, key, edge, EDGE_SIZE)
                    pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
                    if table in (2, 3):
                        pages[extra - 1] = self.contents(right)
                pages[0] = self.contents(directory)
                database, cache = self.open_chain(f"node-batches-{table_count}", pages)
                _, write_set = self.call(18, 1, cache, 4)
                roots, root, leaf, overflow, ownership, work = (
                    self.buffer(table_count * 8), self.buffer(), self.buffer(), self.buffer(),
                    self.buffer(pages_count + 1), self.buffer())
                common = (write_set, directory, roots)
                buffers = (root, leaf, overflow, ownership, work)
                for table, key in ((2, 2**63 - 1), (3, 52)):
                    error, changed_page = self.call(45, 3, *common, table, key, *buffers)
                    self.assertEqual(error, 0)
                    self.assertGreater(changed_page, 0)
                validator = 49 if table_count == 9 else 57

                def check(node_count, total):
                    workspace = self.buffer(node_count * 17)
                    first = self.buffer(0)
                    before = self.contents(write_set, self.call(6, 11, write_set)[1])
                    self.assertEqual(self.call(validator, 1, *common, *buffers, workspace), (0, total))
                    last = self.buffer(0)
                    for handle in range(first + 1, last):
                        self.assertNotEqual(self.call(6, 11, handle)[0], 0)
                    self.assertEqual(self.contents(write_set, len(before)), before)

                check(64, 119)
                self.assertEqual(self.call(46, 1, *common, 2, 2**63 - 1, node, *buffers, scratch)[0], 0)
                self.assertEqual(self.call(27, 6, 52, 1, 2, 2, 0, edge), (0, 0))
                self.assertEqual(self.call(48, 1, *common, 52, edge, *buffers, scratch)[0], 0)
                check(65, 121)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_signed_graph_cycle_validation_matches_all_three_node_graphs(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 19), (0, 0))
        pages = [None] * 20
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("cycle-exhaustive", pages)
        _, write_set = self.call(18, 1, cache, 9)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(21), self.buffer())
        common, buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        metadata, text, node, edge, workspace = (
            self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, EDGE_SIZE, 51))
        self.write(text, b"x")
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 1, 1, metadata, *buffers, scratch)[0], 0)
        self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1, node), (0, 0))
        nodes = (1, 10, 2**63 - 1)
        for node_id in nodes:
            self.assertEqual(self.call(46, 1, *common, 2, node_id, node, *buffers, scratch)[0], 0)
        edges = [(source, target) for source in nodes for target in nodes if source != target]

        def acyclic(mask):
            active, finished = set(), set()

            def visit(source):
                if source in active:
                    return False
                if source in finished:
                    return True
                active.add(source)
                for index, (start, target) in enumerate(edges):
                    if mask & (1 << index) and start == source and not visit(target):
                        return False
                active.remove(source)
                finished.add(source)
                return True

            return all(visit(node_id) for node_id in nodes)

        previous = 0
        for mask in range(1 << len(edges)):
            for index, (source, target) in enumerate(edges):
                bit, edge_id = 1 << index, index - 3
                if mask & bit and not previous & bit:
                    self.assertEqual(self.call(27, 6, edge_id, source, target, 1, 0, edge), (0, 0))
                    self.assertEqual(self.call(48, 1, *common, edge_id, edge, *buffers, scratch)[0], 0)
                elif previous & bit and not mask & bit:
                    self.assertNotEqual(self.call(48, 4, *common, edge_id, *buffers)[1], 0)
            error, count = self.call(49, 1, *common, *buffers, workspace)
            with self.subTest(mask=mask):
                self.assertEqual(error == 0, acyclic(mask))
                if not error:
                    self.assertEqual(count, 4 + bin(mask).count("1"))
            previous = mask
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_validated_shrink_rejects_invalid_graph_and_reopens(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 20), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 21), (0, 0))
        pages = [None] * 21
        pages[1], pages[20] = self.contents(bitmap), bytes(PAGE_SIZE)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("validated-shrink", pages)
        _, write_set = self.call(18, 1, cache, 4)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(22), self.buffer())
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        metadata, edge = self.buffer(METADATA_SIZE), self.buffer(EDGE_SIZE)
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertNotEqual(self.call(46, 1, *common, 1, 1, metadata, *work_buffers, scratch)[1], 0)
        self.assertEqual(self.call(27, 6, -1, 0, 1, 1, 0, edge), (0, 0))
        self.assertNotEqual(self.call(48, 1, *common, -1, edge, *work_buffers, scratch)[1], 0)
        journal = self.open_journal("validated-shrink-temp")
        shrink = self.loaded[53].gubid_lib_53_fn_2
        shrink.argtypes = [ctypes.c_int64] * 15 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        shrink.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 5303, 21, scratch, self.buffer(40), self.buffer(4 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work, self.buffer(0),
                      value(str(self.root).encode()), value(b"validated-shrink"),
                      value(b"validated-shrink-temp"), value(b"validated-shrink-journal"))
        self.assertNotEqual(self.call(49, 1, *common, *work_buffers, parameters[14])[0], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(shrink(*parameters, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual((self.root / "validated-shrink-temp").stat().st_size, 0)
        self.assertNotEqual(self.call(48, 4, *common, -1, *work_buffers)[1], 0)
        self.assertEqual(self.call(49, 1, *common, *work_buffers, parameters[14]), (0, 1))
        error = shrink(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 1)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if error:
            return
        handle = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / "validated-shrink").encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(11, 6, cache), (0, 21))
        self.assertEqual(self.call(49, 1, write_set, directory, roots, root, leaf, overflow,
                                   self.buffer(21), work, self.buffer(0)), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_large_catalog_put_splits_full_leaf_atomically(self):
        for free_pages in (0, 1, 2, 3):
            with self.subTest(free_pages=free_pages):
                directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
                self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, 19 + free_pages), (0, 0))
                pages = [None] * (20 + free_pages)
                for page_id in range(21, 21 + free_pages):
                    self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
                    pages[page_id - 1] = bytes(PAGE_SIZE)
                pages[1] = self.contents(bitmap)
                for table in range(1, 10):
                    root_id, leaf_id = 2 * table + 1, 2 * table + 2
                    self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
                    self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
                pages[0] = self.contents(directory)
                database, cache = self.open_chain(f"large-split-{free_pages}", pages)
                _, write_set = self.call(18, 1, cache, 9)
                roots, root, leaf, overflow, ownership, work = (
                    self.buffer(72), self.buffer(), self.buffer(), self.buffer(),
                    self.buffer(21 + free_pages), self.buffer())
                left, right, scratch, page, indexes, images = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(),
                    self.buffer(16), self.buffer(2 * PAGE_SIZE))
                common = (write_set, directory, roots)
                work_buffers = (root, leaf, overflow, ownership)
                text, node = self.buffer(1260), self.buffer(NODE_HEADER + 1260)
                self.write(text, b"x" * 1260)
                self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1260, node), (0, 0))
                envelope = self.buffer(VALUE_HEADER + NODE_HEADER + 1260)

                def put(key, record, record_envelope):
                    return self.call(51, 1, *common, 2, key, record, *work_buffers, left, right,
                                     scratch, record_envelope, work, page, indexes, images)

                for key in (1, 2, 3):
                    self.assertEqual(put(key, node, envelope), (0, 0))
                large_text, large_node, large_envelope = (
                    self.buffer(5000), self.buffer(NODE_HEADER + 5000), self.buffer(VALUE_HEADER))
                self.write(large_text, b"z" * 5000)
                self.assertEqual(self.call(27, 14, 1, 1, large_text, 0, 5000, large_node), (0, 0))
                before = self.contents(write_set, self.call(6, 11, write_set)[1])
                error, result = put(4, large_node, large_envelope)
                self.assertEqual(error, 0)
                if free_pages < 3:
                    self.assertEqual(result, -1)
                    self.assertEqual(self.contents(write_set, len(before)), before)
                    self.assertEqual(self.call(46, 3, *common, 2, 4, *work_buffers, work), (0, 0))
                else:
                    self.assertGreater(result, 0)
                    output = self.buffer(NODE_HEADER + 5000)
                    self.assertEqual(self.call(46, 2, *common, 2, 4, output, *work_buffers, work),
                                     (0, NODE_HEADER + 5000))
                    self.assertEqual(self.contents(output, NODE_HEADER + 5000),
                                     self.contents(large_node, NODE_HEADER + 5000))
                    self.assertEqual(self.call(45, 1, *common, *work_buffers, work), (0, 4))
                    delete_args = (*common, 2, 4, root, leaf, right, overflow, ownership, scratch, work)
                    self.assertEqual(self.call(51, 5, *delete_args), (0, 2))
                    self.assertEqual(self.call(51, 5, *delete_args), (0, 0))
                    self.assertEqual(self.call(45, 1, *common, *work_buffers, work), (0, 3))
                    self.assertEqual(self.call(25, 2, work), (0, 3))
                    no_merge_args = (*common, 2, 3, root, leaf, right, overflow, ownership, scratch, work)
                    self.assertEqual(self.call(51, 5, *no_merge_args), (0, 1))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_overflow_to_inline_replacement_splits_using_reclaimed_pages(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 21), (0, 0))
        pages = [None] * 22
        for page_id in (21, 22):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
            pages[page_id - 1] = bytes(PAGE_SIZE)
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("replace-overflow-split", pages)
        _, write_set = self.call(18, 1, cache, 9)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(23), self.buffer())
        left, right, scratch, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership)

        def node(length, byte):
            text, record = self.buffer(length), self.buffer(NODE_HEADER + length)
            self.write(text, byte * length)
            self.assertEqual(self.call(27, 14, 1, 1, text, 0, length, record), (0, 0))
            return record

        def put(key, record, envelope):
            return self.call(51, 1, *common, 2, key, record, *work_buffers, left, right, scratch,
                             envelope, work, page, indexes, images)

        large = node(5000, b"z")
        self.assertEqual(put(1, large, self.buffer(VALUE_HEADER)), (0, 22))
        small = node(1230, b"x")
        small_envelope = self.buffer(VALUE_HEADER + NODE_HEADER + 1230)
        for key in (2, 3, 4):
            self.assertEqual(put(key, small, small_envelope), (0, 0))
        replacement = node(1200, b"y")
        replacement_envelope = self.buffer(VALUE_HEADER + NODE_HEADER + 1200)
        error, split_page = put(1, replacement, replacement_envelope)
        self.assertEqual(error, 0)
        self.assertGreater(split_page, 0)
        output = self.buffer(NODE_HEADER + 1200)
        self.assertEqual(self.call(46, 2, *common, 2, 1, output, *work_buffers, work),
                         (0, NODE_HEADER + 1200))
        self.assertEqual(self.contents(output, NODE_HEADER + 1200),
                         self.contents(replacement, NODE_HEADER + 1200))
        self.assertEqual(self.call(45, 1, *common, *work_buffers, work), (0, 4))
        self.assertEqual(self.call(25, 2, work), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_checked_catalog_put_automatically_splits(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/growing-catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_growing())
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/validated-growth.json").read_text(
            encoding="utf-8")), generate_validated_growth())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 20), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 21), (0, 0))
        pages = [None] * 21
        pages[1], pages[20] = self.contents(bitmap), bytes(PAGE_SIZE)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("growing-catalog", pages)
        _, write_set = self.call(18, 1, cache, 9)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(22), self.buffer())
        left, right, scratch, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        common = (write_set, directory, roots)
        work_buffers = (root, leaf, overflow, ownership)
        metadata, text, node, edge = (
            self.buffer(size) for size in (METADATA_SIZE, 1200, NODE_HEADER + 1200, EDGE_SIZE))
        self.write(text, b"x" * 1200)
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1200, node), (0, 0))
        metadata_envelope = self.buffer(VALUE_HEADER + METADATA_SIZE)
        node_envelope = self.buffer(VALUE_HEADER + NODE_HEADER + 1200)
        edge_envelope = self.buffer(VALUE_HEADER + EDGE_SIZE)

        def put(table, key, record, envelope):
            return self.call(51, 1, *common, table, key, record, *work_buffers, left, right, scratch,
                             envelope, work, page, indexes, images)

        self.assertEqual(put(1, 1, metadata, metadata_envelope), (0, 0))
        for node_id in (1, 2, 3):
            self.assertEqual(put(2, node_id, node, node_envelope), (0, 0))
        self.assertEqual(put(2, 4, node, node_envelope), (0, 21))
        self.assertEqual(put(2, 5, node, node_envelope), (0, 0))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertEqual(put(2, 6, node, node_envelope), (0, -1))
        self.assertEqual(self.contents(write_set, len(before)), before)
        for edge_id, target in ((MIN_ID, 1), (0, 2), (3, 3)):
            self.assertEqual(self.call(27, 6, edge_id, 0, target, 1, 0, edge), (0, 0))
            self.assertEqual(self.call(51, 2, *common, edge_id, edge, *work_buffers, left, right, scratch,
                                       edge_envelope, work, page, indexes, images), (0, 0))
        self.assertNotEqual(self.call(51, 2, *common, -1, edge, *work_buffers, left, right, scratch,
                                      edge_envelope, work, page, indexes, images)[0], 0)
        self.assertNotEqual(put(1, 2, metadata, metadata_envelope)[0], 0)
        workspace = self.buffer(5 * 17)
        self.assertEqual(self.call(49, 1, *common, *work_buffers, work, workspace), (0, 9))
        for edge_id, source_id, target in ((-1, 1, 2), (4, 2, 1)):
            self.assertEqual(self.call(27, 6, edge_id, source_id, target, 1, 0, edge), (0, 0))
            self.assertEqual(self.call(51, 2, *common, edge_id, edge, *work_buffers, left, right, scratch,
                                       edge_envelope, work, page, indexes, images), (0, 0))
        signed_delete_args = (*common, -1, root, leaf, right, overflow, ownership, scratch, work)
        self.assertEqual(self.call(51, 6, *signed_delete_args), (0, 1))
        self.assertEqual(self.call(51, 6, *signed_delete_args), (0, 0))
        self.assertEqual(self.call(49, 1, *common, *work_buffers, work, workspace), (0, 10))
        self.assertEqual(self.call(27, 6, -1, 1, 2, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(51, 2, *common, -1, edge, *work_buffers, left, right, scratch,
                                   edge_envelope, work, page, indexes, images), (0, 0))
        self.assertNotEqual(self.call(51, 3, *common, 1, 2, *work_buffers, work)[0], 0)
        journal = self.open_journal("growing-catalog-temp")
        grow = self.loaded[53].gubid_lib_53_fn_1
        grow.argtypes = [ctypes.c_int64] * 15 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        grow.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 5301, 24, scratch, self.buffer(72), self.buffer(11 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work, workspace,
                      value(str(self.root).encode()), value(b"growing-catalog"),
                      value(b"growing-catalog-temp"), value(b"growing-catalog-journal"))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(grow(*parameters, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual((self.root / "growing-catalog-temp").stat().st_size, 0)
        self.assertFalse((self.root / "growing-catalog-journal").exists())
        self.assertEqual(self.call(27, 6, 4, 2, 1, 2, 0, edge), (0, 0))
        self.assertEqual(self.call(51, 2, *common, 4, edge, *work_buffers, left, right, scratch,
                                   edge_envelope, work, page, indexes, images), (0, 0))
        self.assertEqual(self.call(49, 1, *common, *work_buffers, work, workspace), (0, 11))
        alias = parameters[:14] + (parameters[5],) + parameters[15:]
        self.assertNotEqual(grow(*alias, ctypes.byref(result)), 0)
        error = grow(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 2)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "growing-catalog").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 9)
            ownership = self.buffer(24)
            self.assertEqual(self.call(49, 1, write_set, directory, roots, root, leaf, overflow,
                                       ownership, work, workspace), (0, 11))
            self.assertEqual(self.call(25, 2, work), (0, 2))
            large_text, large_node, overflow_envelope = (
                self.buffer(5000), self.buffer(NODE_HEADER + 5000), self.buffer(VALUE_HEADER))
            self.write(large_text, b"z" * 5000)
            self.assertEqual(self.call(27, 14, 1, 1, large_text, 0, 5000, large_node), (0, 0))
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            self.assertNotEqual(self.call(51, 1, write_set, directory, roots, 2, 6, large_node,
                                          root, leaf, overflow, ownership, root, right, scratch,
                                          overflow_envelope, work, page, indexes, images)[0], 0)
            self.assertEqual(self.contents(write_set, len(before)), before)
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, large_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, 23))
            self.assertEqual(self.call(51, 3, write_set, directory, roots, 2, 6, root, leaf, overflow,
                                       ownership, work), (0, 1))
            self.assertEqual(self.call(51, 3, write_set, directory, roots, 2, 6, root, leaf, overflow,
                                       ownership, work), (0, 0))
            self.assertEqual(self.call(49, 1, write_set, directory, roots, root, leaf, overflow,
                                       ownership, work, workspace), (0, 11))
            self.assertEqual(self.call(25, 2, work), (0, 2))
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, large_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, 23))
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 7, large_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, -1))
            self.assertEqual(self.contents(write_set, len(before)), before)
            replacement_text, replacement_node = self.buffer(5000), self.buffer(NODE_HEADER + 5000)
            self.write(replacement_text, b"y" * 5000)
            self.assertEqual(self.call(27, 14, 1, 1, replacement_text, 0, 5000, replacement_node), (0, 0))
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, replacement_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, 23))
            too_large_text, too_large_node = self.buffer(15000), self.buffer(NODE_HEADER + 15000)
            self.write(too_large_text, b"x" * 15000)
            self.assertEqual(self.call(27, 14, 1, 1, too_large_text, 0, 15000, too_large_node), (0, 0))
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, too_large_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, -1))
            self.assertEqual(self.contents(write_set, len(before)), before)
            short_text, short_node, short_envelope = (
                self.buffer(1), self.buffer(NODE_HEADER + 1), self.buffer(VALUE_HEADER + NODE_HEADER + 1))
            self.write(short_text, b"s")
            self.assertEqual(self.call(27, 14, 1, 1, short_text, 0, 1, short_node), (0, 0))
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, short_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       short_envelope, work, page, indexes, images), (0, 0))
            self.assertEqual(self.call(51, 1, write_set, directory, roots, 2, 6, large_node,
                                       root, leaf, overflow, ownership, left, right, scratch,
                                       overflow_envelope, work, page, indexes, images), (0, 23))
            graph_workspace = self.buffer(6 * 17)
            self.assertEqual(self.call(49, 1, write_set, directory, roots, root, leaf, overflow,
                                       ownership, work, graph_workspace), (0, 12))
            journal = self.open_journal("growing-overflow-temp")
            commit = self.loaded[49].gubid_lib_49_fn_2
            commit.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
            commit.restype = ctypes.c_int64
            self.assertEqual(commit(write_set, journal, 5302, scratch, self.buffer(32),
                                    self.buffer(4 * PAGE_SIZE), directory, roots, root, leaf, overflow,
                                    ownership, work, graph_workspace, value(str(self.root).encode()),
                                    value(b"growing-catalog"), value(b"growing-overflow-temp"),
                                    value(b"growing-overflow-journal"), ctypes.byref(result)), 0)
            self.assertEqual(result.value, 4)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.close_chain(database, cache)
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "growing-catalog").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 9)
            output = self.buffer(NODE_HEADER + 5000)
            self.assertEqual(self.call(46, 2, write_set, directory, roots, 2, 6, output, root, leaf,
                                       overflow, ownership, work), (0, NODE_HEADER + 5000))
            self.assertEqual(self.contents(output, NODE_HEADER + 5000),
                             self.contents(large_node, NODE_HEADER + 5000))
            self.assertEqual(self.call(49, 1, write_set, directory, roots, root, leaf, overflow,
                                       ownership, work, graph_workspace), (0, 12))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
