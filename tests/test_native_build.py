from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from gubid.__main__ import (_bounded_native_scan, _native_edits, _native_lookup_keys, _native_scan_page,
                            _rooted_catalog_queries, _rooted_catalog_query_requests, main)
from gubid.compiler import compile_c
from gubid.native_build import (NATIVE_CATALOG_LIBRARIES, ROOTED_CATALOG_LIBRARIES, _source_order,
                                build_native_catalog_libraries, build_rooted_catalog_libraries)
from gubid.database import initialize
from gubid.example import create_example
from gubid.interchange import export_json
from gubid.helper import apply_batch, inspect_function
from gubid.intention import describe_node
from gubid.spec import NodeKind
from tests.test_journal import PAGE_SIZE, journal_image


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class NativeBuildTests(unittest.TestCase):
    @unittest.skipUnless(CC and AR and os.name != "nt", "POSIX publication, C compiler and archiver required")
    def test_rooted_migration_cli_with_fresh_runtime_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite"
            initialize(source)
            original = source.read_bytes()
            command = [
                sys.executable, "-m", "gubid", "rooted-migrate", str(source), "--directory", str(root),
                "--private-name", "private", "--destination-name", "rooted",
                "--bootstrap-temporary-name", "bootstrap-temp", "--bootstrap-journal-name", "bootstrap-journal",
                "--import-temporary-name", "import-temp", "--import-journal-name", "import-journal",
                "--identity", "123", "--bootstrap-transaction", "1", "--import-transaction", "2",
                "--page-count", "25", "--capacity", "23", "--max-directory-pages", "1", "--max-ranges", "1",
                "--max-file-pages", "25", "--max-owned-pages", "19", "--max-write-set-bytes", "200000",
                "--max-staged-pages", "23", "--max-value-bytes", "100", "--max-records", "1",
                "--max-total-bytes", "100", "--build-root", str(root / "build"), "--build-name", "rooted-runtime",
                "--cc", CC, "--ar", AR,
            ]
            result = subprocess.run(command, cwd=Path(__file__).resolve().parents[1], text=True,
                                    capture_output=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["format"], "gubid-rooted-migration-result")
            self.assertEqual(report["record_count"], 1)
            self.assertEqual(source.read_bytes(), original)
            self.assertTrue((root / "rooted").is_file())
            self.assertFalse((root / "private").exists())

    def test_rooted_edges_cli_forwards_direction_and_page_cursor(self):
        options = ["rooted-edges", "/tmp/catalog", "42", "--identity", "1", "--journal", "journal",
                   "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "30",
                   "--max-owned-pages", "20", "--max-value-bytes", "100", "--max-records", "4",
                   "--max-total-bytes", "200", "--max-scanned-edges", "3", "--max-edges", "1",
                   "--direction", "incoming", "--kind", "2", "--page", "--cursor", "7", "8", "9",
                   "--build-root", "/tmp", "--build-name", "unused"]
        rows = [{"id": 9, "source_id": 7, "kind": 2, "position": 8}]
        output = io.StringIO()
        with redirect_stdout(output), patch("gubid.__main__._build_rooted_runtime", return_value=1), \
             patch("gubid.native_catalog._require_posix_publication"), \
             patch("gubid.native_catalog.RecoveredNativeCatalog",
                   return_value=nullcontext(SimpleNamespace(cache=2))), \
             patch("gubid.native_catalog._invoke", side_effect=[3, 0]), \
             patch("gubid.native_bitmap_directory.rooted_bitmap_graph_edges_page",
                   return_value=(rows, (7, 9, 10))) as query:
            self.assertEqual(main(options), 0)
        self.assertEqual(json.loads(output.getvalue())["edges"], rows)
        self.assertEqual(json.loads(output.getvalue())["cursor"], [7, 9, 10])
        self.assertEqual(query.call_args.kwargs["cursor"], [7, 8, 9])
        self.assertTrue(query.call_args.kwargs["incoming"])
        self.assertEqual(query.call_args.kwargs["max_scanned_edges"], 3)
        for invalid in (["--max-scanned-edges", "-1"], ["--max-edges", "0"],
                        ["--direction", "outgoing"], ["--cursor", "1"]):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_rooted_runtime") as build:
                self.assertEqual(main([*options, *invalid]), 2)
            build.assert_not_called()

    def test_rooted_validate_cli_forwards_limits_and_closes_write_set(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--profile", "library", "--capacity", "4", "--cache-capacity", "2",
                       "--other-page", "8", "--max-directory-pages", "2", "--max-ranges", "3",
                       "--max-file-pages", "20", "--max-owned-pages", "10", "--max-value-bytes", "50",
                       "--max-records", "4", "--max-total-bytes", "100", "--build-root", directory,
                       "--build-name", "rooted"]
            report = {"table_count": 10, "record_count": 2, "record_bytes": 60, "profile": "library"}
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_rooted_runtime", return_value=1) as build, \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))) as recover, \
                 patch("gubid.native_catalog._invoke", side_effect=[3, 0]) as invoke, \
                 patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog", return_value=report) as validate:
                self.assertEqual(main(["rooted-validate", path, *options]), 0)
            self.assertEqual(json.loads(output.getvalue()), {
                "format": "gubid-rooted-validation", "version": 1, "source": path, **report})
            self.assertEqual(errors.getvalue(), "")
            build.assert_called_once()
            self.assertEqual(recover.call_args.kwargs["journal_name"], "journal")
            self.assertEqual(invoke.call_args_list[0].args, (1, 18, 1, 2, 4))
            self.assertEqual(invoke.call_args_list[1].args, (1, 18, 2, 3))
            validate.assert_called_once_with(1, 3, table_count=10, profile="library", other_pages=[8],
                                             max_directory_pages=2, max_ranges=3, max_file_pages=20,
                                             max_owned_pages=10, max_value_bytes=50, max_records=4,
                                             max_total_bytes=100)
            for flag, value in (("--capacity", "0"), ("--max-ranges", "0"), ("--max-records", "-1"),
                                ("--other-page", "1"), ("--journal", "catalog")):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_rooted_runtime") as build:
                    self.assertEqual(main(["rooted-validate", path, *options, flag, value]), 2)
                build.assert_not_called()
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_rooted_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._invoke", side_effect=[3, 0]) as invoke, \
                 patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog",
                       side_effect=ValueError("invalid catalog")):
                self.assertEqual(main(["rooted-validate", path, *options]), 2)
            self.assertEqual(invoke.call_args_list[-1].args, (1, 18, 2, 3))

    def test_rooted_compaction_cli_validates_and_forwards(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = [path, "2", "--identity", "1", "--journal", "prior", "--max-pairs", "2",
                       "--max-merges", "1", "--start-key", "7", "--max-write-set-bytes", "9000",
                       "--max-staged-pages", "2", "--max-directory-pages", "1", "--max-ranges", "1",
                       "--max-file-pages", "30", "--max-owned-pages", "20", "--max-value-bytes", "100",
                       "--max-records", "4", "--max-total-bytes", "200", "--build-root", directory,
                       "--build-name", "rooted"]
            output = io.StringIO()
            with redirect_stdout(output), patch("gubid.__main__._build_rooted_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._invoke", side_effect=[3, 1, 0]), \
                 patch("gubid.native_bitmap_directory.validate_rooted_bitmap_catalog") as validate, \
                 patch("gubid.native_bitmap_directory.compact_rooted_bitmap_tree_page",
                       return_value={"released_pages": (8,), "examined_pairs": 1, "next_key": 7}) as compact:
                self.assertEqual(main(["rooted-compact-preview", *options]), 0)
            self.assertEqual(validate.call_count, 2)
            self.assertEqual(compact.call_args.kwargs["start_key"], 7)
            self.assertEqual(json.loads(output.getvalue())["released_pages"], [8])
            for flag, value in (("--max-pairs", "0"), ("--max-merges", "-1"), ("--start-key", "0")):
                with redirect_stderr(io.StringIO()), patch("gubid.__main__._build_rooted_runtime") as build:
                    self.assertEqual(main(["rooted-compact-preview", *options, flag, value]), 2)
                build.assert_not_called()

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    @patch("ctypes.CDLL", side_effect=AssertionError("Rooted bundle must load in a child process"))
    def test_build_rooted_runtime_bundle(self, _parent_load):
        with tempfile.TemporaryDirectory() as directory:
            artifacts = build_rooted_catalog_libraries(directory, "rooted", cc=CC, ar=AR)
            self.assertTrue(set(ROOTED_CATALOG_LIBRARIES) <= set(artifacts))
            self.assertTrue({5, 6} <= set(artifacts))
            script = """
import ctypes, json, sys
from gubid.native_catalog import NativeCatalogRuntime, _invoke
paths = json.loads(sys.argv[1])
runtime = NativeCatalogRuntime({int(key): ctypes.CDLL(path) for key, path in paths.items()})
page = _invoke(runtime, 6, 10, 4096)
try:
    _invoke(runtime, 70, 1, page, 3)
    assert _invoke(runtime, 70, 8, page) == 3
    _invoke(runtime, 76, 1, page, 3)
    assert _invoke(runtime, 76, 10, page) == 0
    _invoke(runtime, 75, 1, page, 4, 5)
    assert _invoke(runtime, 75, 3, page) == 4
    assert _invoke(runtime, 75, 4, page) == 5
finally:
    _invoke(runtime, 6, 17, page)
"""
            subprocess.run([sys.executable, "-c", script,
                            json.dumps({library: str(path) for library, path in artifacts.items()})],
                           cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, text=True)
            with self.assertRaises(FileExistsError):
                build_rooted_catalog_libraries(directory, "rooted", cc=CC, ar=AR)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_build_rooted_runtime_bundle_for_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            artifacts = build_rooted_catalog_libraries(directory, "rooted-windows", cc=MINGW, ar=MINGW_AR)
            self.assertTrue(set(ROOTED_CATALOG_LIBRARIES) <= set(artifacts))
            for path in artifacts.values():
                self.assertEqual(path.read_bytes()[:2], b"MZ")

    def test_native_compare_cli_forwards_options_and_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            sqlite_path = str(Path(directory) / "source.sqlite")
            options = ["--sqlite", sqlite_path, "--identity", "1", "--journal", "journal",
                       "--table-count", "10", "--capacity", "4", "--cache-capacity", "2",
                       "--max-record-bytes", "128", "--max-catalog-records", "5", "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            snapshot = object()
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__.CatalogSnapshot", return_value=nullcontext(snapshot)) as pin, \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))) as recover, \
                 patch("gubid.native_catalog.verify_native_catalog", return_value=3) as compare:
                self.assertEqual(main(["native-compare", path, *options]), 0)
            self.assertEqual(json.loads(output.getvalue()), {
                "format": "gubid-native-comparison-result", "version": 1,
                "source": path, "sqlite": sqlite_path, "records": 3,
            })
            pin.assert_called_once_with(sqlite_path, table_count=10)
            self.assertEqual(recover.call_args.kwargs["journal_name"], "journal")
            compare.assert_called_once_with(1, snapshot, 2, 4, max_record_bytes=128,
                                            max_catalog_records=5, max_catalog_bytes=1000)
            self.assertEqual(errors.getvalue(), "")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime") as build:
                self.assertEqual(main(["native-compare", path, *options, "--capacity", "0"]), 2)
            build.assert_not_called()
            for flag in ("--max-catalog-records", "--max-catalog-bytes"):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-compare", path, *options, flag, "-1"]), 2)
                build.assert_not_called()

    def test_native_export_cli_forwards_catalog_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            output_path = str(Path(directory) / "output.sqlite")
            options = ["--output", output_path, "--identity", "1", "--journal", "journal",
                       "--max-catalog-records", "5", "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            with redirect_stdout(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog.export_native_catalog_sqlite") as export:
                self.assertEqual(main(["native-export", path, *options]), 0)
            export.assert_called_once_with(1, 2, 16, output_path, max_record_bytes=None,
                                           max_catalog_records=5, max_catalog_bytes=1000, table_count=9)
            for flag in ("--max-catalog-records", "--max-catalog-bytes"):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-export", path, *options, flag, "-1"]), 2)
                build.assert_not_called()

    def test_native_trim_uses_locked_capacity_and_skips_empty_tail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--temporary", "temporary", "--journal", "journal",
                       "--recovery-journal", "prior", "--transaction", "7", "--capacity", "4",
                       "--build-root", directory, "--build-name", "native-test", "--trim-free-tail"]
            for free, maximum, expected in ((7, 3, 3), (2, 3, 2), (0, 3, 0), (2, None, 2)):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))), \
                     patch("gubid.native_catalog.NativeCatalogJournal",
                           return_value=nullcontext(SimpleNamespace(handle=3))) as journal, \
                     patch("gubid.native_catalog.inspect_native_capacity",
                           return_value={"node_count": 5, "free_tail_pages": free}), \
                     patch("gubid.native_catalog.shrink_native_catalog", return_value=expected) as shrink:
                    flags = [] if maximum is None else ["--max-pages", str(maximum)]
                    self.assertEqual(main(["native-resize", path, *options, *flags]), 0)
                result = json.loads(output.getvalue())
                self.assertEqual((result["operation"], result["pages"]), ("shrink", expected))
                self.assertEqual(result["journal_name"], "journal" if expected else "prior")
                if expected:
                    self.assertEqual(shrink.call_args.args[4:6], (expected, 5))
                    journal.assert_called_once()
                else:
                    shrink.assert_not_called()
                    journal.assert_not_called()
                self.assertEqual(errors.getvalue(), "")
            for flags in (["--max-pages", "0"], ["--max-pages", str(2**63)]):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-resize", path, *options, *flags]), 2)
                build.assert_not_called()
            without_trim = [item for item in options if item != "--trim-free-tail"]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime") as build:
                self.assertEqual(main(["native-resize", path, *without_trim,
                                       "--add-pages", "2", "--max-pages", "1"]), 2)
            build.assert_not_called()

    def test_native_capacity_cli_forwards_options_and_rejects_bad_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--build-root", directory, "--build-name", "native-test"]
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                 patch("gubid.native_catalog.inspect_native_capacity",
                       return_value={"total_pages": 20, "free_tail_pages": 3}) as inspect:
                self.assertEqual(main(["native-capacity", path, *options]), 0)
            self.assertEqual(json.loads(output.getvalue())["free_tail_pages"], 3)
            self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
            inspect.assert_called_once_with(1, 2, 4, table_count=10, include_routing=False)
            self.assertEqual(errors.getvalue(), "")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog.inspect_native_capacity", return_value={}) as inspect:
                self.assertEqual(main(["native-capacity", path, *options, "--routing"]), 0)
            inspect.assert_called_once_with(1, 2, 4, table_count=10, include_routing=True)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime") as build:
                self.assertEqual(main(["native-capacity", path, *options, "--capacity", "0"]), 2)
            build.assert_not_called()

    def test_native_resize_cli_forwards_options_and_rejects_invalid_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--temporary", "temporary", "--journal", "journal",
                       "--recovery-journal", "prior", "--transaction", "7", "--capacity", "4",
                       "--table-count", "10", "--build-root", directory, "--build-name", "native-test"]
            for flag, operation in (("--add-pages", "grow"), ("--remove-pages", "shrink")):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                     patch("gubid.native_catalog.NativeCatalogJournal",
                           return_value=nullcontext(SimpleNamespace(handle=3))), \
                     patch("gubid.native_catalog.count_native_catalog_nodes", return_value=5), \
                     patch(f"gubid.native_catalog.{operation}_native_catalog", return_value=2) as resize:
                    self.assertEqual(main(["native-resize", path, *options, flag, "2"]), 0)
                self.assertEqual(json.loads(output.getvalue())["operation"], operation)
                self.assertEqual(recovered.call_args.kwargs["journal_name"], "prior")
                resize.assert_called_once_with(1, 2, 3, 7, 2, 5, directory_path=directory,
                                               database_name="catalog", temporary_name="temporary",
                                               journal_name="journal", table_count=10)
                self.assertEqual(errors.getvalue(), "")
                for bad in ("0", "-1", str(2**63)):
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                         patch("gubid.__main__._build_native_runtime") as build:
                        self.assertEqual(main(["native-resize", path, *options, flag, bad]), 2)
                    build.assert_not_called()

    def test_graph_growth_plan_and_apply_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = str(root / "catalog")
            batch = root / "batch.json"
            document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
            batch.write_text(json.dumps(document), encoding="utf-8")
            plan_options = ["--recovery-journal", "prior", "--temporary", "temp", "--journal", "journal",
                            "--transaction", "20", "--growth-pages", "2", "--growth-pages", "5"]
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["native-graph-plan", path, *plan_options]), 0)
            plan = json.loads(output.getvalue())
            self.assertEqual(plan["format"], "gubid-native-graph-growth-plan")
            self.assertEqual([attempt["transaction"] for attempt in plan["attempts"]], [20, 22, 24])
            self.assertEqual(plan["attempts"][1]["growth"],
                             {"temporary_name": "temp.growth-2", "journal_name": "journal.growth-2",
                              "transaction": 23, "pages": 5})
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["native-edit-plan", path, *plan_options]), 0)
            edit_plan = json.loads(output.getvalue())
            self.assertEqual(edit_plan.pop("format"), "gubid-native-edit-growth-plan")
            self.assertEqual(edit_plan, {key: value for key, value in plan.items() if key != "format"})
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["batch.json"])
            for bad_options in ([*plan_options, "--growth-pages", "0"],
                                [*plan_options, "--transaction", str(2**63 - 1)],
                                [*plan_options, "--journal", "prior"]):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-edit-plan", path, *bad_options]), 2)
                build.assert_not_called()
                self.assertEqual(output.getvalue(), "")
                self.assertTrue(errors.getvalue())
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["batch.json"])
            options = [*plan_options, "--identity", "1", "--capacity", "8", "--cache-capacity", "2",
                       "--max-record-bytes", "9000", "--max-changes", "3", "--table-count", "10",
                       "--max-operations", "1", "--max-touched-rows", "7", "--max-catalog-records", "21",
                       "--max-catalog-bytes", "12000",
                       "--build-root", directory, "--build-name", "native-test"]
            output, errors = io.StringIO(), io.StringIO()
            summary = {"graph": {}, "changes": 1, "growth_steps": 1, "growth_pages": 2,
                       "journal_name": "journal.retry-1"}
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.apply_native_graph_batch_with_growth", return_value=summary) as apply:
                self.assertEqual(main(["native-graph-apply", path, str(batch), *options]), 0)
            self.assertEqual(errors.getvalue(), "")
            self.assertEqual(json.loads(output.getvalue())["journal_name"], "journal.retry-1")
            apply.assert_called_once_with(
                1, document, directory_path=directory, database_name="catalog", recovery_journal_name="prior",
                identity=1, attempts=plan["attempts"], capacity=8, cache_capacity=2,
                max_record_bytes=9000, max_changes=3, max_operations=1, max_touched_rows=7,
                max_catalog_records=21, max_catalog_bytes=12000, table_count=10)

            edits = [{"op": "delete", "table": "raw_nodes", "key": 1}]
            batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1, "edits": edits}),
                             encoding="utf-8")
            edit_options = [*plan_options, "--identity", "1", "--capacity", "8", "--cache-capacity", "2",
                            "--max-record-bytes", "9000", "--max-edits", "3", "--table-count", "10",
                            "--build-root", directory, "--build-name", "native-test"]
            output = io.StringIO()
            with redirect_stdout(output), patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.apply_structured_native_catalog_edits_with_growth",
                       return_value=summary) as apply_edits:
                self.assertEqual(main(["native-apply", path, str(batch), *edit_options]), 0)
            apply_edits.assert_called_once_with(
                1, edits, directory_path=directory, database_name="catalog", recovery_journal_name="prior",
                identity=1, attempts=edit_plan["attempts"], capacity=8, cache_capacity=2,
                max_record_bytes=9000, max_edits=3, semantic_profile=None, table_count=10)

            batch.write_text(json.dumps(document), encoding="utf-8")
            for bad_options in (
                [item for item in options if item not in ("--recovery-journal", "prior")],
                [*options, "--growth-pages", "0"],
                [*options, "--transaction", str(2**63 - 1)],
                [*options, "--max-operations", "-1"],
                [*options, "--max-touched-rows", "-1"],
                [*options, "--max-catalog-records", "-1"],
                [*options, "--max-catalog-bytes", "-1"],
            ):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-graph-apply", path, str(batch), *bad_options]), 2)
                build.assert_not_called()
                self.assertEqual(output.getvalue(), "")
                self.assertTrue(errors.getvalue())

    def test_native_edit_preview_cli_forwards_options_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, batch = str(root / "catalog"), root / "batch.json"
            document = {"format": "gubid-native-edits", "version": 1, "edits": [
                {"op": "put", "table": "bytes_constants", "row": {"node_id": 1, "value": "00ff"}}]}
            batch.write_text(json.dumps(document), encoding="utf-8")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--max-edits", "5",
                       "--semantic-profile", "library", "--build-root", directory, "--build-name", "native-test"]
            summary = {"original_nodes": 2, "final_nodes": 2, "puts": 1,
                       "deleted": 0, "missing": 0, "staged_pages": 2}
            for failure in (False, True):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                     patch("gubid.native_catalog.NativeCatalogJournal") as journal, \
                     patch("gubid.native_catalog.preview_structured_native_catalog_edits", return_value=summary,
                           side_effect=ValueError("Invalid catalog") if failure else None) as preview:
                    self.assertEqual(main(["native-edit-preview", path, str(batch), *options]), 2 if failure else 0)
                preview.assert_called_once_with(
                    1, [{"op": "put", "table": "bytes_constants", "row": {"node_id": 1, "value": b"\x00\xff"}}],
                    2, 4, max_record_bytes=128, max_edits=5, semantic_profile="library", table_count=10)
                self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                journal.assert_not_called()
                if failure:
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn("Invalid catalog", errors.getvalue())
                else:
                    self.assertEqual(json.loads(output.getvalue()),
                                     {"format": "gubid-native-edit-preview", "version": 1,
                                      "source": path, **summary})
            for flags in (["--max-edits", "-1"], ["--max-record-bytes", "1"]):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-edit-preview", path, str(batch), *options, *flags]), 2)
                build.assert_not_called()

    def test_native_graph_preview_cli_forwards_options_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, batch = str(root / "catalog"), root / "batch.json"
            document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
            batch.write_text(json.dumps(document), encoding="utf-8")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--max-changes", "5",
                       "--max-operations", "1", "--max-touched-rows", "7", "--max-catalog-records", "21",
                       "--max-catalog-bytes", "1000",
                       "--stage-native", "--build-root", directory,
                       "--build-name", "native-test"]
            summary = {"graph": {}, "changes": 1, "puts": 1, "deletes": 0,
                       "original_nodes": 2, "final_nodes": 3,
                       "native_staging": {"puts": 1, "deleted": 0, "missing": 0, "staged_pages": 2}}
            for failure in (False, True):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                     patch("gubid.native_catalog.preview_native_graph_batch", return_value=summary,
                           side_effect=ValueError("Invalid catalog") if failure else None) as preview:
                    self.assertEqual(main(["native-graph-preview", path, str(batch), *options]), 2 if failure else 0)
                preview.assert_called_once_with(1, document, 2, 4, max_record_bytes=128,
                                                max_changes=5, max_operations=1, max_touched_rows=7,
                                                max_catalog_records=21, max_catalog_bytes=1000,
                                                stage_native=True, table_count=10)
                self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                if failure:
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn("Invalid catalog", errors.getvalue())
                else:
                    self.assertEqual(json.loads(output.getvalue()),
                                     {"format": "gubid-native-graph-preview", "version": 1,
                                      "source": path, **summary})
            for content, flags in (({**document, "operations": "invalid"}, []),
                                   (document, ["--max-changes", "-1"]),
                                   (document, ["--max-operations", "-1"]),
                                   (document, ["--max-touched-rows", "-1"]),
                                   (document, ["--max-catalog-records", "-1"]),
                                   (document, ["--max-catalog-bytes", "-1"]),
                                   ({**document, "operations": [{"op": "node"}]}, ["--max-operations", "0"])):
                batch.write_text(json.dumps(content), encoding="utf-8")
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-graph-preview", path, str(batch), *options, *flags]), 2)
                build.assert_not_called()

    def test_native_graph_apply_cli_forwards_catalog_byte_limit_without_growth(self):
        with tempfile.TemporaryDirectory() as directory:
            path, batch = str(Path(directory) / "catalog"), Path(directory) / "batch.json"
            document = {"format": "gubid-graph-batch", "version": 1, "operations": []}
            batch.write_text(json.dumps(document), encoding="utf-8")
            options = ["--identity", "1", "--temporary", "temporary", "--journal", "journal",
                       "--transaction", "1", "--max-catalog-bytes", "123",
                       "--build-root", directory, "--build-name", "native-test"]
            with redirect_stdout(io.StringIO()), patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog.NativeCatalogJournal",
                       return_value=nullcontext(SimpleNamespace(handle=3))), \
                 patch("gubid.native_catalog.apply_native_graph_batch",
                       return_value={"graph": {}, "changes": 0}) as apply:
                self.assertEqual(main(["native-graph-apply", path, str(batch), *options]), 0)
            self.assertEqual(apply.call_args.kwargs["max_catalog_bytes"], 123)

    def test_native_edges_cli_forwards_options_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--kind", "2",
                       "--max-edges", "5", "--max-scanned-edges", "9",
                       "--build-root", directory, "--build-name", "native-test"]
            for direction, node, function in (("outgoing", 0, "native_outgoing_edges"),
                                               ("incoming", 42, "native_incoming_edges")):
                for failure in (False, True):
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors), \
                         patch("gubid.__main__._build_native_runtime", return_value=1), \
                         patch("gubid.native_catalog._require_posix_publication"), \
                         patch("gubid.native_catalog.RecoveredNativeCatalog",
                               return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                         patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                         patch(f"gubid.native_catalog.{function}", return_value=[{"id": -1}],
                               side_effect=ValueError("Invalid catalog") if failure else None) as query:
                        self.assertEqual(main(["native-edges", path, str(node), "--direction", direction] + options),
                                         2 if failure else 0)
                    query.assert_called_once_with(1, 2, 4, 7, node, kind=2, max_edges=5,
                                                  max_scanned_edges=9, max_record_bytes=128, table_count=10)
                    self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                    if failure:
                        self.assertEqual(output.getvalue(), "")
                        self.assertIn("Invalid catalog", errors.getvalue())
                    else:
                        self.assertEqual(json.loads(output.getvalue()), {
                            "format": "gubid-native-edges", "version": 1, "source": path,
                            "node_id": node, "direction": direction, "edges": [{"id": -1}]})
            for extra in (["--direction", "incoming"], ["--max-edges", "-1"],
                          ["--max-edges", str(2**63)], ["--max-scanned-edges", "-1"],
                          ["--max-scanned-edges", str(2**63)]):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-edges", path, "0", *options, *extra]), 2)
                build.assert_not_called()
                self.assertEqual(output.getvalue(), "")
                self.assertTrue(errors.getvalue())

    def test_native_edges_page_cli_forwards_cursor_and_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--kind", "2",
                       "--max-edges", "5", "--max-scanned-edges", "9", "--page",
                       "--cursor", "0", "-4", "--build-root", directory, "--build-name", "native-test"]
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.native_graph_edges_page",
                       return_value=([{"id": -4}], (2, 8))) as query:
                self.assertEqual(main(["native-edges", path, "0", *options]), 0)
            query.assert_called_once_with(1, 2, 4, 7, 0, incoming=False, kind=2, max_results=5,
                                          cursor=[0, -4], max_scanned_edges=9, max_record_bytes=128,
                                          table_count=10)
            self.assertEqual(json.loads(output.getvalue())["next_cursor"], [2, 8])
            self.assertFalse(errors.getvalue())
            for extra in (["--cursor", "1"], ["--max-edges", "0"], ["--direction", "incoming"]):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-edges", path, "0", *options, *extra]), 2)
                build.assert_not_called()

    def test_native_edge_page_batch_validates_before_build_and_uses_one_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path, batch = str(Path(directory) / "catalog"), Path(directory) / "requests.json"
            document = {"format": "gubid-edge-page-requests", "version": 1, "requests": [
                {"node_id": 0, "max_results": 1},
                {"node_id": 3, "direction": "incoming", "kind": 2, "max_results": 2,
                 "cursor": [0, -1, 0]},
            ]}
            batch.write_text(json.dumps(document), encoding="utf-8")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--max-nodes", "7",
                       "--max-edges", "9", "--max-requests", "2", "--max-total-results", "3",
                       "--build-root", directory, "--build-name", "native-test"]
            snapshot = Mock()
            snapshot.edges_page.side_effect = [([{"id": -1}], (2, 0)), ([], None)]
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1) as build, \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.NativeGraphReadSnapshot",
                       return_value=nullcontext(snapshot)) as graph:
                self.assertEqual(main(["native-edges-batch", path, str(batch), *options]), 0)
            graph.assert_called_once_with(1, 2, 4, 7, max_nodes=7, max_edges=9,
                                          max_record_bytes=128, table_count=10)
            self.assertEqual(snapshot.edges_page.call_count, 2)
            self.assertEqual(json.loads(output.getvalue())["pages"][0]["next_cursor"], [2, 0])
            self.assertFalse(errors.getvalue())
            build.assert_called_once()
            for bad in (
                {**document, "requests": [{"node_id": 0, "max_results": 4}]},
                {**document, "requests": [{"node_id": 0, "max_results": 1, "direction": "incoming"}]},
                {**document, "requests": [{"node_id": 0, "max_results": 1, "extra": 1}]},
            ):
                batch.write_text(json.dumps(bad), encoding="utf-8")
                with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-edges-batch", path, str(batch), *options]), 2)
                build.assert_not_called()
                self.assertEqual(output.getvalue(), "")

    def test_native_mixed_graph_query_uses_node_and_edge_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path, batch = str(Path(directory) / "catalog"), Path(directory) / "requests.json"
            document = {"format": "gubid-graph-query-requests", "version": 1, "requests": [
                {"type": "nodes", "max_results": 1, "activated": 1, "max_scanned_nodes": 7},
                {"type": "edges", "node_id": 0, "max_results": 1, "max_scanned_edges": 3},
            ]}
            batch.write_text(json.dumps(document), encoding="utf-8")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-nodes", "7", "--max-edges", "9",
                       "--max-node-intention-bytes", "20",
                       "--max-requests", "2", "--max-total-results", "2",
                       "--build-root", directory, "--build-name", "native-test"]
            snapshot = Mock()
            snapshot.nodes_page.return_value = ([{"id": 3}], 4)
            snapshot.edges_page.return_value = ([{"id": -1}], None)
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.NativeGraphReadSnapshot",
                       return_value=nullcontext(snapshot)) as graph:
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options]), 0)
            graph.assert_called_once_with(1, 2, 4, 7, max_nodes=7, max_edges=9,
                                          max_record_bytes=None, table_count=10, include_nodes=True,
                                          max_node_intention_bytes=20)
            self.assertEqual(snapshot.nodes_page.call_args.kwargs["activated"], 1)
            self.assertEqual(snapshot.nodes_page.call_args.kwargs["max_scanned_nodes"], 7)
            self.assertEqual(snapshot.edges_page.call_count, 1)
            self.assertEqual(snapshot.edges_page.call_args.kwargs["max_scanned_edges"], 3)
            pages = json.loads(output.getvalue())["pages"]
            self.assertEqual((pages[0]["next_lower"], pages[1]["edges"]), (4, [{"id": -1}]))
            self.assertFalse(errors.getvalue())
            chained = {**document, "requests": [
                document["requests"][0], document["requests"][0] | {"continue_from": 0},
                document["requests"][1], document["requests"][1] | {"continue_from": 2}]}
            batch.write_text(json.dumps(chained), encoding="utf-8")
            snapshot.reset_mock()
            snapshot.nodes_page.side_effect = [([{"id": 3}], 4), ([{"id": 4}], None)]
            snapshot.edges_page.side_effect = [([{"id": -1}], (1, 0)), ([{"id": 0}], None)]
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.NativeGraphReadSnapshot", return_value=nullcontext(snapshot)):
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options,
                                       "--max-requests", "4", "--max-total-results", "4"]), 0, errors.getvalue())
            pages = json.loads(output.getvalue())["pages"]
            self.assertEqual(pages[1]["lower"], 4)
            self.assertEqual(pages[3]["cursor"], [1, 0])
            self.assertEqual(snapshot.nodes_page.call_args.kwargs["lower"], 4)
            self.assertEqual(snapshot.edges_page.call_args.kwargs["cursor"], (1, 0))
            snapshot.nodes_page.side_effect = None
            snapshot.edges_page.side_effect = None
            batch.write_text(json.dumps({**document, "requests": [document["requests"][0]]}), encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.NativeGraphReadSnapshot",
                       return_value=nullcontext(snapshot)) as graph:
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options]), 0)
            self.assertFalse(graph.call_args.kwargs["include_edges"])
            batch.write_text(json.dumps(document), encoding="utf-8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog._scan_native_node_count", return_value=(7, {})), \
                 patch("gubid.native_catalog.NativeGraphReadSnapshot",
                       side_effect=ValueError("Native graph snapshot node intention bytes exceed limit")):
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options]), 2)
            self.assertEqual(output.getvalue(), "")
            batch.write_text(json.dumps({**document, "requests": [
                {"type": "nodes", "max_results": 3}]}), encoding="utf-8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime") as build:
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options]), 2)
            build.assert_not_called()
            self.assertEqual(output.getvalue(), "")
            options[options.index("--max-node-intention-bytes") + 1] = "-1"
            batch.write_text(json.dumps(document), encoding="utf-8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()), \
                 patch("gubid.__main__._build_native_runtime") as build:
                self.assertEqual(main(["native-graph-query-batch", path, str(batch), *options]), 2)
            build.assert_not_called()
            self.assertEqual(output.getvalue(), "")

    def test_native_node_inspection_cli_forwards_scanned_edge_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-scanned-edges", "9",
                       "--build-root", directory, "--build-name", "native-test"]
            for command, nodes in (("native-node-inspect", ["3"]), ("native-nodes-inspect", ["3", "4"])):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))), \
                     patch("gubid.native_catalog.inspect_native_nodes",
                           return_value=[{} for _ in nodes]) as inspect:
                    self.assertEqual(main([command, path, *nodes, *options]), 0, errors.getvalue())
                self.assertEqual(inspect.call_args.kwargs["max_scanned_edges"], 9)
                for bad_limit in ("-1", str(2**63)):
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                         patch("gubid.__main__._build_native_runtime") as build:
                        self.assertEqual(main([command, path, *nodes, *options,
                                               "--max-scanned-edges", bad_limit]), 2)
                    build.assert_not_called()

    def test_native_node_search_cli_forwards_scanned_node_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-results", "1", "--max-scanned-nodes", "9",
                       "--build-root", directory, "--build-name", "native-test"]
            output, errors = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors), \
                 patch("gubid.__main__._build_native_runtime", return_value=1), \
                 patch("gubid.native_catalog._require_posix_publication"), \
                 patch("gubid.native_catalog.RecoveredNativeCatalog",
                       return_value=nullcontext(SimpleNamespace(cache=2))), \
                 patch("gubid.native_catalog.search_native_nodes", return_value=([{"id": 3}], 4)) as search:
                self.assertEqual(main(["native-nodes-search", path, *options]), 0, errors.getvalue())
            self.assertEqual(search.call_args.kwargs["max_scanned_nodes"], 9)
            self.assertEqual(json.loads(output.getvalue())["next_lower"], 4)
            for bad_limit in ("-1", str(2**63)):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main(["native-nodes-search", path, *options,
                                           "--max-scanned-nodes", bad_limit]), 2)
                build.assert_not_called()

    def test_native_intention_graph_cli_forwards_options_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--library", "library",
                       "--max-nodes", "10", "--max-edges", "20", "--max-catalog-records", "21",
                       "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            result = {"format": "gubid-intention-graph", "version": 1, "root_node_id": 42}
            for invalid in (False, True):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                     patch("gubid.native_catalog.inspect_native_intention_graph", return_value=result,
                           side_effect=ValueError("Invalid catalog") if invalid else None) as inspect:
                    self.assertEqual(main(["native-intention-graph", path, "42"] + options),
                                     2 if invalid else 0)
                inspect.assert_called_once_with(1, 2, 4, 42, ["library"], max_nodes=10, max_edges=20,
                                                max_record_bytes=128, max_catalog_records=21,
                                                max_catalog_bytes=1000, table_count=10)
                self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                if invalid:
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn("Invalid catalog", errors.getvalue())
                else:
                    self.assertEqual(json.loads(output.getvalue()), result)
            invalid = subprocess.run(
                [sys.executable, "-m", "gubid", "native-intention-graph", path, "0"] + options,
                text=True, capture_output=True)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertFalse((Path(directory) / "native-test").exists())
            for flag in ("--max-nodes", "--max-edges", "--max-catalog-records", "--max-catalog-bytes"):
                invalid = subprocess.run(
                    [sys.executable, "-m", "gubid", "native-intention-graph", path, "42"] +
                    options + [flag, "-1"], text=True, capture_output=True)
                self.assertEqual(invalid.returncode, 2, invalid.stderr)
                self.assertFalse((Path(directory) / "native-test").exists())

    def test_native_function_inspection_cli_forwards_options_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--max-nodes", "10", "--max-edges", "20",
                       "--max-catalog-records", "21", "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            result = {"format": "gubid-function-inspection", "version": 1, "root_node_id": 42}
            for invalid in (False, True):
                output, errors = io.StringIO(), io.StringIO()
                with redirect_stdout(output), redirect_stderr(errors), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                     patch("gubid.native_catalog.inspect_native_function", return_value=result,
                           side_effect=ValueError("Invalid catalog") if invalid else None) as inspect:
                    self.assertEqual(main(["native-function-inspect", path, "42"] + options),
                                     2 if invalid else 0)
                inspect.assert_called_once_with(1, 2, 4, 42, max_nodes=10, max_edges=20,
                                                max_record_bytes=128, max_catalog_records=21,
                                                max_catalog_bytes=1000, table_count=10)
                self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                if invalid:
                    self.assertEqual(output.getvalue(), "")
                    self.assertIn("Invalid catalog", errors.getvalue())
                else:
                    self.assertEqual(json.loads(output.getvalue()), result)
            invalid = subprocess.run(
                [sys.executable, "-m", "gubid", "native-function-inspect", path, "0"] + options,
                text=True, capture_output=True)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertFalse((Path(directory) / "native-test").exists())
            invalid = subprocess.run(
                [sys.executable, "-m", "gubid", "native-function-inspect", path, "42"] +
                options + ["--max-edges", "-1"], text=True, capture_output=True)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertFalse((Path(directory) / "native-test").exists())
            invalid = subprocess.run(
                [sys.executable, "-m", "gubid", "native-function-inspect", path, "42"] +
                options + ["--max-nodes", "-1"], text=True, capture_output=True)
            self.assertEqual(invalid.returncode, 2, invalid.stderr)
            self.assertFalse((Path(directory) / "native-test").exists())

    def test_native_validate_reports_profile_and_preserves_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--table-count", "10",
                       "--capacity", "4", "--max-record-bytes", "128", "--max-catalog-records", "21",
                       "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            for profile in ("executable", "library"):
                for invalid in (False, True):
                    with self.subTest(profile=profile, invalid=invalid):
                        output, errors = io.StringIO(), io.StringIO()
                        failure = ValueError("Invalid catalog") if invalid else None
                        with redirect_stdout(output), redirect_stderr(errors), \
                             patch("gubid.__main__._build_native_runtime", return_value=1), \
                             patch("gubid.native_catalog._require_posix_publication"), \
                             patch("gubid.native_catalog.RecoveredNativeCatalog",
                                   return_value=nullcontext(SimpleNamespace(cache=2))) as recovered, \
                             patch("gubid.native_catalog.validate_native_catalog_semantics",
                                   side_effect=failure) as validate:
                            self.assertEqual(main(["native-validate", path, "--profile", profile] + options),
                                             2 if invalid else 0)
                        validate.assert_called_once_with(1, 2, 4, profile=profile,
                                                         max_record_bytes=128, max_catalog_records=21,
                                                         max_catalog_bytes=1000, table_count=10)
                        self.assertEqual(recovered.call_args.kwargs["journal_name"], "journal")
                        if invalid:
                            self.assertEqual(output.getvalue(), "")
                            self.assertIn("Invalid catalog", errors.getvalue())
                        else:
                            self.assertEqual(json.loads(output.getvalue()), {
                                "format": "gubid-native-validation", "version": 1,
                                "source": path, "profile": profile})

    def test_native_compile_catalog_limit_is_forwarded_and_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal", "--max-catalog-records", "21",
                       "--max-catalog-bytes", "1000",
                       "--build-root", directory, "--build-name", "native-test"]
            for profile in ("executable", "library"):
                name = f"gubid.native_catalog.compile_native_{profile}"
                with redirect_stdout(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime", return_value=1), \
                     patch("gubid.native_catalog._require_posix_publication"), \
                     patch("gubid.native_catalog.RecoveredNativeCatalog",
                           return_value=nullcontext(SimpleNamespace(cache=2))), \
                     patch(name, return_value=("generated C",)) as compile_staged:
                    self.assertEqual(main(["native-compile-c", path, "--profile", profile, *options]), 0)
                compile_staged.assert_called_once_with(1, 2, 16, max_record_bytes=None,
                                                       max_catalog_records=21, max_catalog_bytes=1000, table_count=9)
            for command in ("native-compile-c", "native-validate"):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main([command, path, *options, "--max-catalog-records", "-1"]), 2)
                build.assert_not_called()
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                     patch("gubid.__main__._build_native_runtime") as build:
                    self.assertEqual(main([command, path, *options, "--max-catalog-bytes", "-1"]), 2)
                build.assert_not_called()

    def test_native_read_commands_validate_even_empty_results(self):
        batch = json.dumps({"format": "gubid-native-lookup", "version": 1, "keys": []})
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "catalog")
            options = ["--identity", "1", "--journal", "journal",
                       "--build-root", directory, "--build-name", "native-test"]
            for command in (["native-get", path, "-"] + options,
                            ["native-scan", path, "raw_nodes", "--max-results", "0"] + options):
                for invalid in (False, True):
                    with self.subTest(command=command[0], invalid=invalid):
                        output, errors = io.StringIO(), io.StringIO()

                        def scan(*args, **kwargs):
                            if invalid:
                                raise ValueError("Invalid native catalog graph")
                            yield from ()

                        def lookup(*args, **kwargs):
                            if invalid:
                                raise ValueError("Invalid native catalog graph")
                            return []

                        with patch("sys.stdin", io.StringIO(batch)), redirect_stdout(output), \
                             redirect_stderr(errors), patch("gubid.__main__._build_native_runtime", return_value=1), \
                             patch("gubid.native_catalog._require_posix_publication"), \
                             patch("gubid.native_catalog.RecoveredNativeCatalog",
                                   return_value=nullcontext(SimpleNamespace(cache=2))), \
                             patch("gubid.native_catalog._scan_native_node_count", return_value=(3, set())) as count, \
                             patch("gubid.native_catalog.get_native_catalog_rows", side_effect=lookup), \
                             patch("gubid.native_catalog.iter_native_catalog_rows", side_effect=scan):
                            self.assertEqual(main(command), 2 if invalid else 0)
                        count.assert_called_once_with(1, 2, 16, set(), table_count=9)
                        if invalid:
                            self.assertEqual(output.getvalue(), "")
                            self.assertIn("Invalid native catalog graph", errors.getvalue())
                        else:
                            self.assertEqual(json.loads(output.getvalue())["rows"], [])

    def test_build_rejects_bad_names_before_creating_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("", "../escape", "bad name", 3):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    build_native_catalog_libraries(directory, name)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @unittest.skipUnless(CC and AR and os.name == "posix", "POSIX C toolchain required")
    def test_cli_builds_shared_libraries_and_migrates_in_fresh_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite"
            initialize(source)
            with sqlite3.connect(source) as connection:
                connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   (1000001, int(NodeKind.INTEGER_CONSTANT)))
                connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1000001, 42))
            original = export_json(source)
            command = [sys.executable, "-m", "gubid", "native-migrate", str(source),
                       "--directory", str(root), "--name", "catalog.gubid", "--identity", "1234",
                       "--first-transaction", "1", "--build-root", str(root / "build"),
                       "--build-name", "native-test", "--cc", CC, "--ar", AR]
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "format": "gubid-native-migration-result", "version": 1,
                "destination": str(root / "catalog.gubid"), "identity": 1234, "records": 3,
            })
            destination = root / "catalog.gubid"
            before = destination.read_bytes()
            self.assertEqual(export_json(source), original)
            capacity = subprocess.run(
                [sys.executable, "-m", "gubid", "native-capacity", str(destination),
                 "--identity", "1234", "--journal", ".catalog.gubid.import-1.journal",
                 "--build-root", str(root / "build"), "--build-name", "native-capacity",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(capacity.returncode, 0, capacity.stderr)
            self.assertEqual(json.loads(capacity.stdout)["node_count"], 1)
            self.assertEqual(destination.read_bytes(), before)
            result = subprocess.run(command,
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("already exists", result.stderr)
            self.assertEqual(destination.read_bytes(), before)
            restored = root / "restored.sqlite"
            export_command = [
                sys.executable, "-m", "gubid", "native-export", str(destination),
                "--output", str(restored), "--identity", "1234", "--journal", "catalog.gubid.journal",
                "--build-root", str(root / "build"), "--build-name", "native-export",
                "--cc", CC, "--ar", AR,
            ]
            result = subprocess.run(export_command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "format": "gubid-native-export-result", "version": 1,
                "source": str(destination), "destination": str(restored),
            })
            self.assertEqual(export_json(restored), original)
            before = restored.read_bytes()
            result = subprocess.run(export_command, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Destination already exists", result.stderr)
            self.assertEqual(restored.read_bytes(), before)

    def test_dependency_order_contains_every_entry_point(self):
        order = _source_order()
        self.assertEqual(len(order), len(set(order)))
        self.assertTrue(set(NATIVE_CATALOG_LIBRARIES) <= set(order))
        self.assertTrue({25, 44} <= set(order))

    @unittest.skipUnless(CC and AR and os.name == "posix", "POSIX C toolchain required")
    def test_cli_compiles_native_program_to_c(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "program.sqlite"
            create_example(source)
            migrated = subprocess.run(
                [sys.executable, "-m", "gubid", "native-migrate", str(source),
                 "--directory", str(root), "--name", "program", "--identity", "1234",
                 "--first-transaction", "1", "--capacity", "32", "--build-root", str(root / "build"),
                 "--build-name", "native-compile-migrate", "--cc", CC, "--ar", AR],
                text=True, capture_output=True)
            self.assertEqual(migrated.returncode, 0, migrated.stderr)
            validated = subprocess.run(
                [sys.executable, "-m", "gubid", "native-validate", str(root / "program"),
                 "--identity", "1234", "--journal", ".program.import-1.journal", "--capacity", "32",
                 "--build-root", str(root / "build"), "--build-name", "native-validate",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(validated.returncode, 0, validated.stderr)
            self.assertEqual(json.loads(validated.stdout)["profile"], "executable")
            with sqlite3.connect(source) as connection:
                entry = connection.execute("SELECT entry_function_id FROM metadata").fetchone()[0]
            inspected = subprocess.run(
                [sys.executable, "-m", "gubid", "native-function-inspect", str(root / "program"), str(entry),
                 "--identity", "1234", "--journal", ".program.import-1.journal", "--capacity", "32",
                 "--max-nodes", "1000", "--max-edges", "2000",
                 "--build-root", str(root / "build"), "--build-name", "native-function-inspect",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(inspected.returncode, 0, inspected.stderr)
            self.assertEqual(json.loads(inspected.stdout), inspect_function(source, entry))
            intentions = subprocess.run(
                [sys.executable, "-m", "gubid", "native-intention-graph", str(root / "program"), str(entry),
                 "--identity", "1234", "--journal", ".program.import-1.journal", "--capacity", "32",
                 "--build-root", str(root / "build"), "--build-name", "native-intention-graph",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(intentions.returncode, 0, intentions.stderr)
            self.assertEqual(json.loads(intentions.stdout), describe_node(source, entry))
            generated = subprocess.run(
                [sys.executable, "-m", "gubid", "native-compile-c", str(root / "program"),
                 "--identity", "1234", "--journal", ".program.import-1.journal", "--capacity", "32",
                 "--build-root", str(root / "build"), "--build-name", "native-compile-c", "--cc", CC, "--ar", AR],
                text=True, capture_output=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertEqual(generated.stdout, compile_c(source))
            executable = root / "compiled"
            built = subprocess.run([CC, "-std=c99", "-Wall", "-Wextra", "-Werror",
                                    "-x", "c", "-", "-o", str(executable)],
                                   input=generated.stdout, text=True, capture_output=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            executed = subprocess.run([str(executable)], text=True, capture_output=True)
            self.assertEqual((executed.returncode, executed.stdout.strip()), (0, "42"), executed.stderr)

    @unittest.skipUnless(CC and AR and os.name == "posix", "POSIX C toolchain required")
    def test_cli_ten_table_byte_migration_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, native, restored = root / "source.sqlite", root / "byte-catalog", root / "restored.sqlite"
            initialize(source)
            with sqlite3.connect(source) as connection:
                connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                       ((1, int(NodeKind.BYTES_CONSTANT)), (2, int(NodeKind.BYTES_CONSTANT))))
                connection.executemany("INSERT INTO bytes_constants VALUES (?, ?)",
                                       ((1, b""), (2, b"\x00\xff" * 2500)))
            original = export_json(source)
            preflight = [sys.executable, "-m", "gubid", "migration-preflight", str(source)]
            self.assertEqual(subprocess.run(preflight, capture_output=True).returncode, 1)
            result = subprocess.run(preflight + ["--table-count", "10"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["tables"]["10"]["records"], 2)
            command = [sys.executable, "-m", "gubid", "native-migrate", str(source),
                       "--directory", str(root), "--name", native.name, "--identity", "1234",
                       "--first-transaction", "1", "--build-root", str(root / "build"),
                       "--build-name", "native-byte", "--cc", CC, "--ar", AR, "--table-count", "10"]
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["records"], 5)
            batch = root / "batch.json"
            batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1,
                                         "edits": [{"op": "delete", "table": "raw_nodes", "key": 1}]}),
                             encoding="utf-8")
            before = native.read_bytes()
            invalid_apply = [sys.executable, "-m", "gubid", "native-apply", str(native), str(batch),
                             "--identity", "1234", "--recovery-journal", ".byte-catalog.import-1.journal",
                             "--temporary", ".byte-catalog.invalid.tmp", "--journal", ".byte-catalog.invalid.journal",
                             "--transaction", "3", "--table-count", "10",
                             "--build-root", str(root / "build"), "--build-name", "native-byte-invalid",
                             "--cc", CC, "--ar", AR]
            result = subprocess.run(invalid_apply, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse((root / ".byte-catalog.invalid.journal").exists())
            self.assertEqual(native.read_bytes(), before)
            pending = root / ".byte-catalog.import-1.journal"
            pending.write_bytes(journal_image(1234, len(before) // PAGE_SIZE, 2,
                                              [(1, before[PAGE_SIZE:2 * PAGE_SIZE])]))
            damaged = bytearray(before)
            damaged[PAGE_SIZE] ^= 0xff
            native.write_bytes(damaged)
            edits = [{"op": "delete", "table": "bytes_constants", "key": 1},
                     {"op": "delete", "table": "raw_nodes", "key": 1},
                     {"op": "put", "table": "raw_nodes",
                      "row": {"id": 3, "kind": int(NodeKind.BYTES_CONSTANT), "intention": "", "activated": 1}},
                     {"op": "put", "table": "bytes_constants", "row": {"node_id": 3, "value": "00ff41"}}]
            batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1, "edits": edits}),
                             encoding="utf-8")
            apply = [sys.executable, "-m", "gubid", "native-apply", str(native), str(batch),
                     "--identity", "1234", "--temporary", ".byte-catalog.edit.tmp",
                     "--journal", ".byte-catalog.import-1.journal",
                     "--transaction", "3", "--table-count", "10",
                     "--build-root", str(root / "build"), "--build-name", "native-byte-edit",
                     "--cc", CC, "--ar", AR]
            result = subprocess.run(apply, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(pending.exists())
            summary = json.loads(result.stdout)
            self.assertEqual((summary["puts"], summary["deleted"], summary["missing"]), (2, 2, 0))
            lookup = {"format": "gubid-native-lookup", "version": 1,
                      "keys": [{"table": "bytes_constants", "key": 3},
                               {"table": "raw_nodes", "key": 1},
                               {"table": "bytes_constants", "key": 2},
                               {"table": "bytes_constants", "key": 3}]}
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-get", str(native), "-",
                 "--identity", "1234", "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                 "--max-requests", "4", "--build-root", str(root / "build"), "--build-name", "native-byte-get",
                 "--cc", CC, "--ar", AR],
                input=json.dumps(lookup), text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads(result.stdout)["rows"]
            self.assertEqual(rows, [{"node_id": 3, "value": "00ff41"}, None,
                                    {"node_id": 2, "value": ("00ff" * 2500)},
                                    {"node_id": 3, "value": "00ff41"}])
            scan = [sys.executable, "-m", "gubid", "native-scan", str(native), "bytes_constants",
                    "--identity", "1234", "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                    "--lower", "2", "--upper", "4", "--max-results", "1", "--page",
                    "--build-root", str(root / "build"), "--build-name", "native-byte-scan",
                    "--cc", CC, "--ar", AR]
            result = subprocess.run(scan, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = json.loads(result.stdout)
            self.assertEqual(page["rows"], [{"node_id": 2, "value": "00ff" * 2500}])
            self.assertEqual(page["next_lower"], 3)
            scan[scan.index("--lower") + 1] = str(page["next_lower"])
            scan[scan.index("--build-name") + 1] = "native-byte-scan-next"
            result = subprocess.run(scan, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = json.loads(result.stdout)
            self.assertEqual(page["rows"], [{"node_id": 3, "value": "00ff41"}])
            self.assertIsNone(page["next_lower"])
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-node-inspect", str(native), "3",
                 "--identity", "1234", "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                 "--max-edges", "0", "--build-root", str(root / "build"), "--build-name", "native-byte-node",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            inspection = json.loads(result.stdout)
            self.assertEqual(inspection["node"]["id"], 3)
            self.assertEqual(inspection["constants"], {"bytes": "00ff41"})
            self.assertEqual((inspection["incoming"], inspection["outgoing"]), ([], []))
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-nodes-inspect", str(native), "3", "2", "3",
                 "--identity", "1234", "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                 "--max-edges", "0", "--max-nodes", "3", "--build-root", str(root / "build"),
                 "--build-name", "native-byte-nodes", "--cc", CC, "--ar", AR],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            document = json.loads(result.stdout)
            self.assertEqual(document["format"], "gubid-native-nodes-inspection")
            self.assertEqual([item["node"]["id"] for item in document["nodes"]], [3, 2, 3])
            self.assertEqual(document["nodes"][0], inspection)
            self.assertEqual(document["nodes"][2], inspection)
            self.assertEqual(document["nodes"][1]["constants"], {"bytes": "00ff" * 2500})
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-nodes-search", str(native),
                 "--kind", str(int(NodeKind.BYTES_CONSTANT)), "--activated", "1", "--max-results", "1",
                 "--identity", "1234", "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                 "--build-root", str(root / "build"), "--build-name", "native-byte-search",
                 "--cc", CC, "--ar", AR], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            document = json.loads(result.stdout)
            self.assertEqual(document["format"], "gubid-native-nodes-search")
            self.assertEqual([item["id"] for item in document["nodes"]], [2])
            self.assertEqual(document["next_lower"], 3)
            command = [sys.executable, "-m", "gubid", "native-export", str(native),
                       "--output", str(restored), "--identity", "1234",
                       "--journal", ".byte-catalog.import-1.journal", "--table-count", "10",
                       "--build-root", str(root / "build"), "--build-name", "native-byte-export",
                       "--cc", CC, "--ar", AR]
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(export_json(source), original)
            with sqlite3.connect(source) as connection:
                connection.execute("DELETE FROM bytes_constants WHERE node_id = 1")
                connection.execute("DELETE FROM raw_nodes WHERE id = 1")
                connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                                   (3, int(NodeKind.BYTES_CONSTANT)))
                connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (3, b"\x00\xffA"))
            self.assertEqual(export_json(restored), export_json(source))
            graph = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "fresh", "kind": int(NodeKind.BYTES_CONSTANT),
                 "value": "aabb", "intention": "native cli graph"},
                {"op": "edge", "source": 0, "target": "fresh", "kind": 1, "position": 3}]}
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-graph-apply", str(native), "-",
                 "--identity", "1234", "--temporary", ".byte-catalog.graph.tmp",
                 "--journal", ".byte-catalog.import-1.journal", "--transaction", "4", "--table-count", "10",
                 "--max-changes", "3", "--build-root", str(root / "build"), "--build-name", "native-byte-graph",
                 "--cc", CC, "--ar", AR], input=json.dumps(graph), text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["format"], "gubid-native-graph-batch-result")
            self.assertEqual((summary["changes"], summary["puts"]), (3, 3))
            self.assertEqual(summary["graph"], apply_batch(source, graph))
            command[command.index("--output") + 1] = str(root / "graph-restored.sqlite")
            command[command.index("--build-name") + 1] = "native-byte-graph-export"
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(export_json(root / "graph-restored.sqlite"), export_json(source))

    def test_native_apply_rejects_bad_batch_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            batch = root / "batch.json"
            batch.write_text(json.dumps({"format": "gubid-native-edits", "version": 1,
                                         "edits": [{"op": "put", "table": "bytes_constants",
                                                    "row": {"node_id": 1, "value": "00 ff"}}]}),
                             encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-apply", str(root / "catalog"), str(batch),
                 "--identity", "1", "--recovery-journal", "prior", "--temporary", "temporary",
                 "--journal", "journal", "--transaction", "2", "--table-count", "10",
                 "--build-root", str(root / "build"), "--build-name", "native-test"],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("hexadecimal", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_native_edit_document_validation(self):
        def document(edits):
            return {"format": "gubid-native-edits", "version": 1, "edits": edits}

        edit = {"op": "put", "table": "bytes_constants", "row": {"node_id": 1, "value": "00Ff"}}
        self.assertEqual(_native_edits(document([edit]), 10, 1, 18)[0]["row"]["value"], b"\x00\xff")
        for bad in ({"format": "gubid-native-edits", "version": True, "edits": []},
                    document([{"op": "delete", "table": "raw_nodes", "key": 1, "extra": 0}]),
                    document([{"op": "put", "table": "bytes_constants",
                               "row": {"node_id": 1, "value": "f"}}])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _native_edits(bad, 10, None, None)
        for count, max_edits, max_bytes in ((9, None, None), (10, 0, None), (10, 1, 17)):
            with self.subTest(count=count, max_edits=max_edits, max_bytes=max_bytes), self.assertRaises(ValueError):
                _native_edits(document([edit]), count, max_edits, max_bytes)

    def test_native_apply_rejects_unsafe_names_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = [sys.executable, "-m", "gubid", "native-apply", str(root / "catalog"), "-",
                       "--identity", "1", "--recovery-journal", "prior", "--temporary", "../escape",
                       "--journal", "journal", "--transaction", "2",
                       "--build-root", str(root / "build"), "--build-name", "native-test"]
            result = subprocess.run(command, input="", text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("simple names", result.stderr)
            self.assertFalse((root / "build").exists())
            command[command.index("../escape")] = "prior"
            result = subprocess.run(command, input="", text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("simple names", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_native_lookup_document_validation(self):
        def document(keys):
            return {"format": "gubid-native-lookup", "version": 1, "keys": keys}

        edge = {"table": "edges", "key": -(2**63)}
        self.assertEqual(_native_lookup_keys(document([edge, edge]), 9, 2),
                         [("edges", -(2**63))] * 2)
        for bad in ({"format": "gubid-native-lookup", "version": True, "keys": []},
                    document([{"table": "raw_nodes", "key": True}]),
                    document([{"table": "raw_nodes", "key": 1, "extra": 0}]),
                    document([{"table": "bytes_constants", "key": 1}])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _native_lookup_keys(bad, 9, None)
        with self.assertRaises(ValueError):
            _native_lookup_keys(document([edge]), 9, 0)

    def test_rooted_catalog_query_document_and_results(self):
        def document(requests):
            return {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": requests}

        get = {"type": "get", "table": "bytes_constants", "key": 1}
        scan = {"type": "scan", "table": "edges", "lower": -(2**63), "max_results": 2}
        requests = _rooted_catalog_query_requests(document([get, scan]), 10, 2, 3)

        class View:
            def get_rows(self, keys, *, max_requests):
                return [{"id": 1, "value": b"\x00\xff"}]

            def scan_rows(self, table, **kwargs):
                return ([{"id": -1}, {"id": 0}], 1)

        results = _rooted_catalog_queries(View(), requests)
        self.assertEqual(results[0]["rows"], [{"id": 1, "value": "00ff"}])
        self.assertEqual(results[1]["next_lower"], 1)
        self.assertEqual([row["id"] for row in results[1]["rows"]], [-1, 0])
        for bad in (document([get | {"extra": 0}]), document([get | {"key": True}]),
                    document([scan | {"max_results": 0}]), document([scan | {"upper": 2**63}]),
                    document([{"type": "unknown"}]), document([get]) | {"version": True}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _rooted_catalog_query_requests(bad, 10, 2, 3)
        for table_count, max_requests, max_results in ((9, 2, 3), (10, 1, 3), (10, 2, 2)):
            with self.assertRaises(ValueError):
                _rooted_catalog_query_requests(document([get, scan]), table_count, max_requests, max_results)

    def test_rooted_catalog_batch_continuations(self):
        def document(requests):
            return {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": requests}

        first = {"type": "scan", "table": "edges", "max_results": 2, "upper": 5}
        second = {"type": "scan", "table": "edges", "max_results": 2, "upper": 5, "lower_from": 0}
        third = second | {"lower_from": 1}
        requests = _rooted_catalog_query_requests(document([first, second, third]), 9, 3, 6)

        class View:
            def __init__(self):
                self.bounds = []

            def scan_rows(self, table, **kwargs):
                self.bounds.append(kwargs["lower"])
                return ([{"id": -1}, {"id": 0}], 1) if kwargs["lower"] is None else ([{"id": 1}], None)

        view = View()
        results = _rooted_catalog_queries(view, requests)
        self.assertEqual(view.bounds, [None, 1])
        self.assertEqual([row["id"] for result in results for row in result["rows"]], [-1, 0, 1])
        self.assertEqual(results[1]["lower"], 1)
        self.assertEqual(results[2]["rows"], [])
        self.assertIsNone(results[2]["next_lower"])
        for bad in (second | {"lower_from": True}, second | {"lower_from": 1}, second | {"lower": 1},
                    second | {"table": "raw_nodes"}, second | {"upper": 4}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _rooted_catalog_query_requests(document([first, bad]), 9, 2, 4)
        with self.assertRaises(ValueError):
            _rooted_catalog_query_requests(document([{"type": "get", "table": "edges", "key": 1}, second]),
                                            9, 2, 3)

    def test_rooted_catalog_batch_graph_edge_continuations(self):
        def document(requests):
            return {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": requests}

        first = {"type": "edges", "node_id": 7, "direction": "incoming",
                 "max_results": 1, "max_scanned_edges": 4}
        second = first | {"continue_from": 0}
        third = first | {"continue_from": 1}
        requests = _rooted_catalog_query_requests(document([first, second, third]), 9, 3, 3)

        class View:
            def __init__(self):
                self.cursors = []

            def edges_page(self, node_id, **kwargs):
                self.cursors.append(kwargs["cursor"])
                if kwargs["cursor"] is None:
                    return [{"id": -1}], (1, 2, 3)
                return [{"id": 0}], None

        view = View()
        results = _rooted_catalog_queries(view, requests)
        self.assertEqual(view.cursors, [None, (1, 2, 3)])
        self.assertEqual([edge["id"] for result in results for edge in result["edges"]], [-1, 0])
        self.assertEqual(results[2]["edges"], [])
        self.assertIsNone(results[2]["next_cursor"])
        for bad in (second | {"continue_from": True}, second | {"continue_from": 1},
                    second | {"node_id": 8}, second | {"direction": "outgoing"},
                    second | {"cursor": [1, 2, 3]}, first | {"max_scanned_edges": -1},
                    {key: value for key, value in first.items() if key != "max_scanned_edges"},
                    first | {"extra": 0}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _rooted_catalog_query_requests(document([first, bad]), 9, 2, 2)
        with self.assertRaises(ValueError):
            _rooted_catalog_query_requests(document([first, second]), 9, 2, 1)
        self.assertEqual(len(_rooted_catalog_query_requests(document([first, second]), 9, 2, 2, 8)), 2)
        for limit in (7, -1, True, 2**63):
            with self.subTest(scanned_limit=limit), self.assertRaises(ValueError):
                _rooted_catalog_query_requests(document([first, second]), 9, 2, 2, limit)
        with self.assertRaisesRegex(ValueError, "total requested scanned edges"):
            _rooted_catalog_query_requests(document([first, second, third]), 9, 3, 3, 11)
        self.assertEqual(_rooted_catalog_query_requests(document([]), 9, 0, 0, 0), [])
        with tempfile.TemporaryDirectory() as directory:
            options = ["rooted-catalog-query-batch", str(Path(directory) / "catalog"), "-",
                       "--identity", "1", "--journal", "journal", "--max-requests", "2",
                       "--max-total-results", "2", "--max-total-scanned-edges", "7",
                       "--max-directory-pages", "1", "--max-ranges", "1", "--max-file-pages", "25",
                       "--max-owned-pages", "19", "--max-value-bytes", "100", "--max-records", "10",
                       "--max-total-bytes", "1000", "--build-root", directory, "--build-name", "unused"]
            errors = io.StringIO()
            with patch("gubid.__main__._build_rooted_runtime") as build_runtime, \
                 patch("sys.stdin", io.StringIO(json.dumps(document([first, second])))), \
                 redirect_stdout(io.StringIO()), redirect_stderr(errors):
                self.assertEqual(main(options), 2)
            self.assertIn("total requested scanned edges", errors.getvalue())
            build_runtime.assert_not_called()

    def test_rooted_catalog_batch_node_inspection_limits(self):
        def document(requests):
            return {"format": "gubid-rooted-catalog-query-requests", "version": 1, "requests": requests}

        node = {"type": "inspect_nodes", "node_ids": [4, 4], "max_edges": 5, "max_scanned_edges": 8}
        edge = {"type": "edges", "node_id": 4, "max_results": 1, "max_scanned_edges": 7}
        requests = _rooted_catalog_query_requests(document([node, edge]), 9, 2, 3, 15)
        view = Mock()
        view.inspect_nodes.return_value = [{"id": 4}, {"id": 4}]
        view.edges_page.return_value = ([], None)
        results = _rooted_catalog_queries(view, requests)
        self.assertEqual(results[0]["nodes"], [{"id": 4}, {"id": 4}])
        view.inspect_nodes.assert_called_once_with([4, 4], max_nodes=2, max_edges=5, max_scanned_edges=8)
        for bad in (node | {"node_ids": [True]}, node | {"node_ids": [0]},
                    node | {"node_ids": "4"}, node | {"max_edges": -1},
                    node | {"max_scanned_edges": True}, node | {"extra": 0}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _rooted_catalog_query_requests(document([bad]), 9, 1, 2)
        with self.assertRaisesRegex(ValueError, "total requested results"):
            _rooted_catalog_query_requests(document([node, edge]), 9, 2, 2, 15)
        with self.assertRaisesRegex(ValueError, "total requested scanned edges"):
            _rooted_catalog_query_requests(document([node, edge]), 9, 2, 3, 14)

    def test_native_get_rejects_invalid_input_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = [sys.executable, "-m", "gubid", "native-get", str(root / "catalog"), "-",
                       "--identity", "1", "--journal", "journal",
                       "--build-root", str(root / "build"), "--build-name", "native-test"]
            batch = {"format": "gubid-native-lookup", "version": 1,
                     "keys": [{"table": "bytes_constants", "key": 1}]}
            result = subprocess.run(command, input=json.dumps(batch), text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("byte literals", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_native_scan_enforces_result_limit_and_closes(self):
        closed = []

        def rows():
            try:
                yield from (1, 2)
            finally:
                closed.append(True)

        self.assertEqual(_bounded_native_scan(rows(), 2), [1, 2])
        with self.assertRaises(ValueError):
            _bounded_native_scan(rows(), 1)
        self.assertEqual(closed, [True, True])

    def test_native_scan_page_returns_first_unread_signed_key_and_closes(self):
        closed = []

        def rows():
            try:
                yield from ({"id": -(2**63)}, {"id": -1}, {"id": 0}, {"id": 2**63 - 1})
            finally:
                closed.append(True)

        page, cursor = _native_scan_page(rows(), 3, "id")
        self.assertEqual([row["id"] for row in page], [-(2**63), -1, 0])
        self.assertEqual(cursor, 2**63 - 1)
        page, cursor = _native_scan_page(rows(), 4, "id")
        self.assertEqual(len(page), 4)
        self.assertIsNone(cursor)
        self.assertEqual(closed, [True, True])

    def test_native_scan_rejects_invalid_range_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = [sys.executable, "-m", "gubid", "native-scan", str(root / "catalog"), "raw_nodes",
                       "--identity", "1", "--journal", "journal", "--lower", "-1", "--max-results", "1",
                       "--build-root", str(root / "build"), "--build-name", "native-test"]
            result = subprocess.run(command, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / "build").exists())
            command[command.index("--lower") + 1] = "1"
            command[command.index("--max-results") + 1] = "0"
            result = subprocess.run(command + ["--page"], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("positive", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_native_node_inspection_rejects_invalid_id_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-node-inspect", str(root / "catalog"), "0",
                 "--identity", "1", "--journal", "journal",
                 "--build-root", str(root / "build"), "--build-name", "native-test"],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / "build").exists())

            for nodes, extra in ((["1", "0"], []), (["1", "1"], ["--max-nodes", "1"]),
                                 (["1"], ["--max-edges", "-1"])):
                result = subprocess.run(
                    [sys.executable, "-m", "gubid", "native-nodes-inspect", str(root / "catalog"),
                     *nodes, "--identity", "1", "--journal", "journal",
                     "--build-root", str(root / "build"), "--build-name", "native-test", *extra],
                    text=True, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse((root / "build").exists())

    def test_native_node_search_rejects_invalid_limit_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-nodes-search", str(root / "catalog"),
                 "--max-results", "0", "--identity", "1", "--journal", "journal",
                 "--build-root", str(root / "build"), "--build-name", "native-test"],
                text=True, capture_output=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse((root / "build").exists())

    def test_native_compile_rejects_invalid_capacity_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for command in ("native-compile-c", "native-validate"):
                result = subprocess.run(
                    [sys.executable, "-m", "gubid", command, str(root / "catalog"),
                     "--capacity", "0", "--identity", "1", "--journal", "journal",
                     "--build-root", str(root / "build"), "--build-name", "native-test"],
                    text=True, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertFalse((root / "build").exists())

    def test_native_graph_apply_rejects_bad_batch_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = [sys.executable, "-m", "gubid", "native-graph-apply", str(root / "catalog"), "-",
                       "--identity", "1", "--temporary", "temporary", "--journal", "journal",
                       "--transaction", "1", "--build-root", str(root / "build"), "--build-name", "native-test"]
            documents = ({"format": "gubid-graph-batch", "version": 1, "operations": "invalid"},
                         {"format": "gubid-graph-batch", "version": 1, "operations": [],
                          "profile": "draft", "semantic": True})
            for document in documents:
                result = subprocess.run(command, input=json.dumps(document), text=True, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse((root / "build").exists())
            valid = {"format": "gubid-graph-batch", "version": 1, "operations": []}
            result = subprocess.run([*command, "--max-changes", "-1"], input=json.dumps(valid),
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse((root / "build").exists())

    def test_cli_rejects_bad_plan_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite"
            initialize(source)
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-migrate", str(source),
                 "--directory", str(root), "--name", "catalog", "--identity", "1",
                 "--first-transaction", "1", "--growth-steps", "-1",
                 "--build-root", str(root / "build"), "--build-name", "native-test"],
                text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Growth steps", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_export_rejects_unsafe_journal_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = subprocess.run(
                [sys.executable, "-m", "gubid", "native-export", str(root / "catalog"),
                 "--output", str(root / "result.sqlite"), "--journal", "../other",
                 "--identity", "1", "--build-root", str(root / "build"), "--build-name", "native-test"],
                text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("simple names", result.stderr)
            self.assertFalse((root / "build").exists())

    def test_cli_rejects_unsupported_publication_before_building(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite"
            initialize(source)
            errors = io.StringIO()
            with patch("gubid.native_catalog._require_posix_publication",
                       side_effect=NotImplementedError("POSIX directory operations required")), \
                 redirect_stderr(errors):
                result = main(["native-migrate", str(source), "--directory", str(root),
                               "--name", "catalog", "--identity", "1", "--first-transaction", "1",
                               "--build-root", str(root / "build"), "--build-name", "native-test"])
            self.assertEqual(result, 2)
            self.assertIn("POSIX directory operations required", errors.getvalue())
            self.assertFalse((root / "build").exists())


if __name__ == "__main__":
    unittest.main()
