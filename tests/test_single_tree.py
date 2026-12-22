import ctypes
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import unittest
from contextlib import closing

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_single_tree import build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_io import Value, value
from tests.test_page_cache import header
import tests.test_two_level as tools
import tests.test_two_level_staging as staging


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(tools.CC and tools.AR, "C compiler and archiver required")
class SingleTreeTests(unittest.TestCase):
    buffer = staging.TwoLevelStagingTests.buffer
    call = staging.TwoLevelStagingTests.call
    contents = staging.TwoLevelStagingTests.contents
    make_tree = staging.TwoLevelStagingTests.make_tree
    read_locked = tools.TwoLevelTests.read_locked
    tearDown = staging.TwoLevelStagingTests.tearDown
    write = staging.TwoLevelStagingTests.write

    @classmethod
    def setUpClass(cls):
        staging.TwoLevelStagingTests.setUpClass.__func__(cls)
        import_source(17, cls.root / "single.sqlite")
        cls.single_manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "single.sqlite", f"single-{linkage}", cc=tools.CC, ar=tools.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.staging_manifests[linkage], cls.all_manifests[linkage]["journal"]])
            cls.single_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[17] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        staging.TwoLevelStagingTests.tearDownClass.__func__(cls)

    def open_journal(self, name):
        path = self.root / name
        path.write_bytes(b"")
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 8, result.value, 2)[0], 0)
        return result.value

    def call_tree(self, operation, arguments, temporary, published):
        function = getattr(self.loaded[17], f"gubid_lib_17_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [Value] * 4 + [
            ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        db_name = f"tree-{self._testMethodName}"
        error = function(*arguments, value(str(self.root).encode()), value(db_name.encode()),
                         value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/single-tree.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.single_manifests["shared"].read_text())["exports"],
                         [1, 2, 3, 4, 5, 6, 7, 8, 9])

    def test_journaled_initialize_and_first_write(self):
        path = self.root / f"tree-{self._testMethodName}"
        original = header(123, 1)
        path.write_bytes(original)
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        page, root, leaf = self.buffer(), self.buffer(), self.buffer()
        error, cache = self.call(11, 1, database.value, 1, 123, page)
        self.assertEqual(error, 0)
        indexes, replacement = self.buffer(8), self.buffer(3 * PAGE_SIZE)
        journal = self.open_journal("single-init-temp")
        args = (cache, database.value, journal, 123, 907, page, root, leaf, indexes, replacement)
        error, result = self.call_tree(5, args, "single-init-temp", "single-init-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database.value)[0], 0)
            self.assertEqual(path.read_bytes(), original)
            return
        self.assertEqual(result, 1)
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 0))
        source, staged, workspace, destination = (self.buffer() for _ in range(4))
        self.write(source, b"first")
        journal = self.open_journal("single-first-temp")
        args = (cache, database.value, journal, 123, 908, 1, source, 0, 5,
                page, root, leaf, staged, workspace, indexes)
        self.assertEqual(self.call_tree(1, args, "single-first-temp", "single-first-journal"), (0, 2))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, page)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 1))
        self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, destination, 0), (0, 5))
        self.assertEqual(self.contents(destination, 5), b"first")

    def test_put_delete_and_reopen(self):
        database, cache, root, leaf, destination, routing, left, right, source, _ = self.make_tree()
        before = self.contents(routing) + self.contents(left) + self.contents(right)
        page, staged, workspace, indexes = self.buffer(), self.buffer(), self.buffer(), self.buffer(8)
        self.write(source, b"coordinated")
        journal = self.open_journal("single-put-temp")
        arguments = (cache, database, journal, 123, 900, 51, source, 0, 11,
                     page, root, leaf, staged, workspace, indexes)
        error, child = self.call_tree(1, arguments, "single-put-temp", "single-put-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 12)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database)[0], 0)
            self.assertEqual((self.root / f"tree-{self._testMethodName}").read_bytes()[PAGE_SIZE:], before)
            return
        self.assertEqual(child, 3)
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 11))
        self.assertEqual(self.contents(destination, 11), b"coordinated")

        journal = self.open_journal("single-missing-temp")
        arguments = (cache, database, journal, 123, 901, 42, page, root, leaf, staged, indexes)
        self.assertEqual(self.call_tree(2, arguments, "single-missing-temp", "single-missing-journal"), (0, 0))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertFalse((self.root / "single-missing-journal").exists())

        journal = self.open_journal("single-delete-temp")
        arguments = (cache, database, journal, 123, 902, 51, page, root, leaf, staged, indexes)
        self.assertEqual(self.call_tree(2, arguments, "single-delete-temp", "single-delete-journal"), (0, 3))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(15, 2, cache, 1, 51, root, leaf), (0, 0))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 3))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        path = self.root / f"tree-{self._testMethodName}"
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, page)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 3))
        self.assertEqual(self.call(15, 2, cache, 1, 51, root, leaf), (0, 0))

    def test_rejects_mismatched_handles_aliases_and_orphan_pages(self):
        database, cache, root, leaf, _, _, _, _, source, scratch = self.make_tree()
        page, staged, workspace, indexes = self.buffer(), self.buffer(), self.buffer(), self.buffer(8)
        journal = self.open_journal("single-reject-temp")
        arguments = [cache, database, journal, 123, 903, 51, source, 0, 0,
                     page, root, leaf, staged, workspace, indexes]
        other_path = self.root / "other-database"
        other_path.write_bytes(header(123, 1))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        other = ctypes.c_int64()
        self.assertEqual(open_file(value(str(other_path).encode()), 1, ctypes.byref(other)), 0)
        self.assertEqual(self.call(6, 8, other.value, 2)[0], 0)
        wrong = arguments.copy()
        wrong[1] = other.value
        self.assertEqual(self.call_tree(1, wrong, "single-reject-temp", "single-reject-journal")[0], 12)
        self.assertEqual(self.call(6, 5, other.value), (0, PAGE_SIZE))
        wrong = arguments.copy()
        wrong[3] = 124
        self.assertEqual(self.call_tree(1, wrong, "single-reject-temp", "single-reject-journal")[0], 17)
        wrong = arguments.copy()
        wrong[2] = database
        self.assertEqual(self.call_tree(1, wrong, "single-reject-temp", "single-reject-journal")[0], 12)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        absent = (cache, database, journal, 124, 903, 42, page, root, leaf, staged, indexes)
        self.assertEqual(self.call_tree(2, absent, "single-reject-temp", "single-reject-journal")[0], 17)
        alias = arguments.copy()
        alias[11] = root
        self.assertEqual(self.call_tree(1, alias, "single-reject-temp", "single-reject-journal")[0], 16)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.write(scratch, header(123, 5))
        self.assertEqual(self.call(6, 19, database, 0, scratch, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(6, 19, database, 4 * PAGE_SIZE, page, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call_tree(1, arguments, "single-reject-temp", "single-reject-journal")[0], 17)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.call(6, 5, journal), (0, 0))

    def test_publication_failure_disables_cache(self):
        database, cache, root, leaf, _, _, _, _, source, _ = self.make_tree()
        page, staged, workspace, indexes = self.buffer(), self.buffer(), self.buffer(), self.buffer(8)
        snapshot = self.buffer(4 * PAGE_SIZE)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        before = self.contents(snapshot, 4 * PAGE_SIZE)
        journal = self.open_journal("single-conflict-temp")
        (self.root / "single-conflict-journal").write_bytes(b"existing")
        self.write(source, b"new")
        arguments = (cache, database, journal, 123, 904, 51, source, 0, 3,
                     page, root, leaf, staged, workspace, indexes)
        self.assertNotEqual(self.call_tree(1, arguments, "single-conflict-temp",
                                           "single-conflict-journal")[0], 0)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.contents(snapshot, 4 * PAGE_SIZE), before)
        self.assertEqual((self.root / "single-conflict-journal").read_bytes(), b"existing")

    def test_journaled_split_put_and_merge_delete(self):
        database, cache, root, leaf, destination, routing, left, right, source, _ = self.make_tree()
        original = header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right)
        page, low, high, root_output, work = (self.buffer() for _ in range(5))
        indexes, replacement = self.buffer(24), self.buffer(4 * PAGE_SIZE)
        self.write(source, b"ninety")
        journal = self.open_journal("single-split-temp")
        args = (cache, database, journal, 123, 905, 90, source, 0, 6, page, root, leaf,
                low, high, root_output, work, indexes, replacement)
        invalid = list(args)
        invalid[17] = indexes
        self.assertEqual(self.call_tree(3, invalid, "single-split-temp", "single-split-journal")[0], 16)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        error, child = self.call_tree(3, args, "single-split-temp", "single-split-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database)[0], 0)
            self.assertEqual((self.root / f"tree-{self._testMethodName}").read_bytes(), original)
            return
        self.assertEqual(child, 3)
        self.assertEqual(self.call(11, 6, cache), (0, 5))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 5))
        self.assertEqual(self.call(15, 4, cache, 1, 90, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"ninety")

        indexes, replacement = self.buffer(32), self.buffer(3 * PAGE_SIZE)
        journal = self.open_journal("single-merge-temp")
        args = (cache, database, journal, 123, 906, 51, 90, page, root, leaf, high,
                root_output, low, indexes, replacement)
        self.assertEqual(self.call_tree(4, args, "single-merge-temp", "single-merge-journal"), (0, 3))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 6, cache), (0, 4))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 2, cache, 1, 90, root, leaf), (0, 0))
        self.assertEqual(self.call(15, 4, cache, 1, 99, root, leaf, destination, 0), (0, 11))
        self.assertEqual(self.contents(destination, 11), b"ninety-nine")

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_growth_and_shrink_publication_conflicts_preserve_database(self):
        database, cache, root, leaf, _, _, _, _, source, _ = self.make_tree()
        page, low, high, root_output, work = (self.buffer() for _ in range(5))
        indexes, replacement = self.buffer(24), self.buffer(4 * PAGE_SIZE)
        path = self.root / f"tree-{self._testMethodName}"
        initial = path.read_bytes()
        self.write(source, b"ninety")
        journal = self.open_journal("growth-conflict-temp")
        (self.root / "growth-conflict-journal").write_bytes(b"existing")
        args = (cache, database, journal, 123, 907, 90, source, 0, 6, page, root, leaf,
                low, high, root_output, work, indexes, replacement)
        self.assertNotEqual(self.call_tree(3, args, "growth-conflict-temp", "growth-conflict-journal")[0], 0)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(path.read_bytes(), initial)
        self.assertEqual((self.root / "growth-conflict-journal").read_bytes(), b"existing")
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        database = reopened.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, page)
        self.assertEqual(error, 0)

        journal = self.open_journal("growth-success-temp")
        args = (cache, database, journal, 123, 908, 90, source, 0, 6, page, root, leaf,
                low, high, root_output, work, indexes, replacement)
        self.assertEqual(self.call_tree(3, args, "growth-success-temp", "growth-success-journal"), (0, 3))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        before_shrink = path.read_bytes()
        indexes, replacement = self.buffer(32), self.buffer(3 * PAGE_SIZE)
        journal = self.open_journal("shrink-conflict-temp")
        (self.root / "shrink-conflict-journal").write_bytes(b"existing")
        args = (cache, database, journal, 123, 909, 51, 90, page, root, leaf, high,
                root_output, low, indexes, replacement)
        self.assertNotEqual(self.call_tree(4, args, "shrink-conflict-temp", "shrink-conflict-journal")[0], 0)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(path.read_bytes(), before_shrink)
        self.assertEqual((self.root / "shrink-conflict-journal").read_bytes(), b"existing")

    def test_merge_delete_relocates_physical_tail_in_every_order(self):
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        path = self.root / f"tree-{self._testMethodName}"
        for case, layout in enumerate(((2, 3, 4), (3, 2, 4), (4, 2, 3), (2, 4, 3))):
            with self.subTest(layout=layout):
                routing, source, scratch = self.buffer(), self.buffer(), self.buffer()
                leaves = [self.buffer() for _ in layout]
                self.assertEqual(self.call(14, 1, routing, layout[0]), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, layout[1]), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 1, 75, layout[2]), (0, 0))
                for leaf, key, data in zip(leaves, (1, 51, 99), (b"low", b"middle", b"high")):
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    self.write(source, data)
                    self.assertEqual(self.call(13, 5, leaf, key, source, 0, len(data), scratch), (0, 1))
                by_page = {page: self.contents(leaf) for page, leaf in zip(layout, leaves)}
                original = header(123, 5) + self.contents(routing) + b"".join(by_page[p] for p in (2, 3, 4))
                path.write_bytes(original)
                database = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
                self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
                page, root, left, right, tail, root_output, merged = (self.buffer() for _ in range(7))
                error, cache = self.call(11, 1, database.value, 1, 123, page)
                self.assertEqual(error, 0)
                self.assertEqual(self.call(16, 9, cache, root, left), (0, 3))
                self.assertEqual(self.call(16, 11, cache, 1, 1, root, left, right, tail, root_output, root)[0],
                                 16)
                self.assertEqual(self.call(16, 11, cache, 1, 1, root, left, right, tail, root_output, merged),
                                 (0, layout[1]))
                retained = layout[1] if layout[0] == 4 else layout[0]
                self.assertEqual(self.call(14, 3, root_output, 1), (0, retained))
                expected_last = layout[1] if layout[2] == 4 else layout[2]
                self.assertEqual(self.call(14, 3, root_output, 99), (0, expected_last))
                self.assertEqual(self.call(13, 1, merged), (0, 2))
                self.assertEqual(self.read_locked(database.value), original)
                self.assertEqual(self.call(16, 12, cache, 1, 1, root, left, right, tail, root_output, merged, 99)[0],
                                 16)
                self.assertEqual(self.call(11, 8, cache), (0, database.value))

                indexes4, indexes5 = self.buffer(32), self.buffer(40)
                replacement3, replacement4 = self.buffer(3 * PAGE_SIZE), self.buffer(4 * PAGE_SIZE)
                temporary, published = f"relocate-{case}-temp", f"relocate-{case}-journal"
                journal = self.open_journal(temporary)
                args = (cache, database.value, journal, 123, 2000 + case, 1, 51,
                        page, root, left, right, tail, root_output, merged,
                        indexes4, indexes5, replacement3, replacement4)
                alias = list(args)
                alias[11] = right
                self.assertEqual(self.call_tree(7, alias, temporary, published)[0], 16)
                self.assertEqual(self.call(11, 8, cache), (0, database.value))
                if case == 0 and os.name != "nt":
                    conflict = self.root / published
                    conflict.write_bytes(b"existing")
                    self.assertNotEqual(self.call_tree(7, args, temporary, published)[0], 0)
                    self.assertEqual(self.call(11, 8, cache)[0], 12)
                    self.assertEqual(self.read_locked(database.value), original)
                    self.assertEqual(conflict.read_bytes(), b"existing")
                    self.assertEqual(self.contents(indexes5, 40),
                                     b"".join(index.to_bytes(8, "little") for index in range(5)))
                    conflict.unlink()
                    publish = self.runtimes[6].gubid_lib_6_fn_22
                    publish.argtypes = [ctypes.c_int64] * 2 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                    publish.restype = ctypes.c_int64
                    result = ctypes.c_int64()
                    self.assertEqual(publish(database.value, journal, value(str(self.root).encode()),
                                             value(path.name.encode()), value(temporary.encode()),
                                             value(published.encode()), ctypes.byref(result)), 0)
                    self.assertEqual(self.call(6, 19, database.value, 0, replacement4, 0, PAGE_SIZE), (0, 0))
                    self.assertEqual(self.call(6, 19, database.value, PAGE_SIZE, replacement4, PAGE_SIZE, 123),
                                     (0, 0))
                    self.assertEqual(self.call(6, 6, database.value, 4 * PAGE_SIZE), (0, 0))
                    self.assertEqual(self.call(6, 2, journal)[0], 0)
                    self.assertEqual(self.call(11, 2, cache), (0, 0))
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                    recover = self.loaded[10].gubid_lib_10_fn_13
                    recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                        ctypes.POINTER(ctypes.c_int64)]
                    recover.restype = ctypes.c_int64
                    recovered = ctypes.c_int64()
                    self.assertEqual(recover(value(str(path).encode()), page, 123, value(str(self.root).encode()),
                                             value(path.name.encode()), value(published.encode()),
                                             ctypes.byref(recovered)), 0)
                    self.assertEqual(self.read_locked(recovered.value), original)
                    self.assertFalse(conflict.exists())
                    database = recovered
                    error, cache = self.call(11, 1, database.value, 1, 123, page)
                    self.assertEqual(error, 0)
                    temporary = f"relocate-{case}-retry-temp"
                    journal = self.open_journal(temporary)
                    args = (cache, database.value, journal, 123, 2100 + case, 1, 51,
                            page, root, left, right, tail, root_output, merged,
                            indexes4, indexes5, replacement3, replacement4)
                error, result = self.call_tree(7, args, temporary, published)
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    self.assertEqual(result, retained)
                    self.assertEqual(self.call(16, 9, cache, root, left), (0, 2))
                    destination = self.buffer()
                    for key, data in ((1, b"low"), (99, b"high")):
                        self.assertEqual(self.call(15, 4, cache, 1, key, root, left, destination, 0),
                                         (0, len(data)))
                        self.assertEqual(self.contents(destination, len(data)), data)
                    self.assertEqual(self.call(15, 2, cache, 1, 51, root, left), (0, 0))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database.value)[0], 0)
                if error:
                    self.assertEqual(path.read_bytes(), original)
                    continue
                self.assertEqual(path.stat().st_size, 4 * PAGE_SIZE)
                reopened = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
                self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
                error, cache = self.call(11, 1, reopened.value, 1, 123, page)
                self.assertEqual(error, 0)
                self.assertEqual(self.call(16, 9, cache, root, left), (0, 2))
                self.assertEqual(self.call(15, 4, cache, 1, 99, root, left, destination, 0), (0, 4))
                self.assertEqual(self.contents(destination, 4), b"high")
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_relocated_merge_sequence_matches_reference_after_reopen(self):
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        recover = self.loaded[10].gubid_lib_10_fn_13
        recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                            ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        path = self.root / f"tree-{self._testMethodName}"
        for seed in (17, 1701, 1702):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                layout = list(range(2, 8))
                rng.shuffle(layout)
                routing, source, scratch = self.buffer(), self.buffer(), self.buffer()
                self.assertEqual(self.call(14, 1, routing, layout[0]), (0, 0))
                for index in range(5):
                    self.assertEqual(self.call(14, 6, routing, index, 20 * (index + 1), layout[index + 1]),
                                     (0, 0))
                expected, groups, by_page = {}, [], {}
                for index, physical in enumerate(layout):
                    key = 10 + 20 * index
                    data = rng.randbytes(10 + index)
                    leaf = self.buffer()
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    self.write(source, data)
                    self.assertEqual(self.call(13, 5, leaf, key, source, 0, len(data), scratch), (0, 1))
                    by_page[physical] = self.contents(leaf)
                    expected[key] = data
                    groups.append((20 * (index + 1) if index < 5 else 2**63 - 1, [key]))
                path.write_bytes(header(123, 8) + self.contents(routing) +
                                 b"".join(by_page[p] for p in range(2, 8)))
                database = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
                self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
                page, root, left, right, tail, root_output, merged, destination = (
                    self.buffer() for _ in range(8))
                error, cache = self.call(11, 1, database.value, 1, 123, page)
                self.assertEqual(error, 0)
                index8, indexes4, indexes5 = self.buffer(8), self.buffer(32), self.buffer(40)
                replacement3, replacement4 = self.buffer(3 * PAGE_SIZE), self.buffer(4 * PAGE_SIZE)
                for iteration in range(5):
                    automatic = iteration % 3 == 0
                    if automatic:
                        delete_key = rng.choice(list(expected))
                        target = next(index for index, (_, keys) in enumerate(groups) if delete_key in keys)
                        selected = min(target, len(groups) - 2)
                    else:
                        selected = rng.randrange(len(groups) - 1)
                    lower = groups[selected - 1][0] if selected else 0
                    combined = groups[selected][1] + groups[selected + 1][1]
                    if not automatic:
                        delete_key = rng.choice(combined) if iteration % 2 == 0 else None
                    temporary = f"merge-sequence-{seed}-{iteration}-temp"
                    published = f"merge-sequence-{seed}-{iteration}-journal"
                    journal = self.open_journal(temporary)
                    args = (cache, database.value, journal, 123, 3000 + seed + iteration)
                    if automatic:
                        args += (delete_key, page, root, left, right, tail, root_output, merged,
                                 index8, indexes4, indexes5, replacement3, replacement4)
                        operation = 9
                    else:
                        args += (lower + 1,)
                        if delete_key is not None:
                            args += (delete_key,)
                        args += (page, root, left, right, tail, root_output, merged,
                                 indexes4, indexes5, replacement3, replacement4)
                        operation = 7 if delete_key is not None else 8
                    self.assertEqual(self.call_tree(operation, args, temporary, published)[0], 0)
                    self.assertEqual(self.call(6, 2, journal)[0], 0)
                    if delete_key is not None:
                        del expected[delete_key]
                    groups[selected:selected + 2] = [(groups[selected + 1][0],
                                                       [key for key in combined if key != delete_key])]
                    self.assertEqual(self.call(16, 9, cache, root, left), (0, len(expected)))
                    for key, data in expected.items():
                        self.assertEqual(self.call(15, 4, cache, 1, key, root, left, destination, 0),
                                         (0, len(data)))
                        self.assertEqual(self.contents(destination, len(data)), data)
                    if iteration % 2:
                        self.assertEqual(self.call(11, 2, cache), (0, 0))
                        self.assertEqual(self.call(6, 2, database.value)[0], 0)
                        reopened = ctypes.c_int64()
                        self.assertEqual(recover(value(str(path).encode()), page, 123,
                                                 value(str(self.root).encode()), value(path.name.encode()),
                                                 value(published.encode()), ctypes.byref(reopened)), 0)
                        database = reopened
                        error, cache = self.call(11, 1, database.value, 1, 123, page)
                        self.assertEqual(error, 0)
                        self.assertEqual(self.call(16, 9, cache, root, left), (0, len(expected)))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(path.stat().st_size, 3 * PAGE_SIZE)

    def test_merge_capacity_failure_preserves_cache_and_journal(self):
        database, cache, root, leaf, destination, _, left, right, source, scratch = self.make_tree()
        self.write(source, b"x" * 2500)
        self.assertEqual(self.call(13, 5, left, 1, source, 0, 2500, scratch), (0, 0))
        self.assertEqual(self.call(13, 5, right, 51, source, 0, 2500, scratch), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, left, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        path = self.root / f"tree-{self._testMethodName}"
        original = self.read_locked(database)
        page, tail, root_output, merged = (self.buffer() for _ in range(4))
        indexes4, indexes5 = self.buffer(32), self.buffer(40)
        replacement3, replacement4 = self.buffer(3 * PAGE_SIZE), self.buffer(4 * PAGE_SIZE)
        journal = self.open_journal("merge-capacity-temp")
        args = (cache, database, journal, 123, 4090, 1, page, root, leaf, right, tail, root_output,
                merged, indexes4, indexes5, replacement3, replacement4)
        self.assertEqual(self.call_tree(8, args, "merge-capacity-temp", "merge-capacity-journal")[0], 16)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(16, 13, cache, 1, 1, 50, root, leaf, right), (0, 0))
        self.assertEqual(self.call(16, 13, cache, 1, 1, 51, root, leaf, right), (0, 1))
        self.assertEqual(self.call(16, 13, cache, 1, 1, 42, root, leaf, right)[0], 16)
        index8 = self.buffer(8)
        automatic = (cache, database, journal, 123, 4091, 50, page, root, leaf, right, tail, root_output,
                     merged, index8, indexes4, indexes5, replacement3, replacement4)
        error, retained = self.call_tree(9, automatic, "merge-capacity-temp", "merge-capacity-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(retained, 2)
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 3))
            self.assertEqual(self.call(11, 6, cache), (0, 4))
            self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, destination, 0), (0, 2500))
            self.assertEqual(self.contents(destination, 2500), b"x" * 2500)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            journal = self.open_journal("merge-capacity-second-temp")
            automatic = (cache, database, journal, 123, 4092, 51, page, root, leaf, right, tail, root_output,
                         merged, index8, indexes4, indexes5, replacement3, replacement4)
            self.assertEqual(self.call_tree(9, automatic, "merge-capacity-second-temp",
                                            "merge-capacity-second-journal"), (0, 2))
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 2))
            self.assertEqual(self.call(11, 6, cache), (0, 3))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        if error:
            self.assertEqual(path.read_bytes(), original)

    def test_automatic_delete_picks_neighbor_and_handles_missing_or_single_leaf(self):
        for case, key in enumerate((1, 99)):
            with self.subTest(key=key):
                database, cache, root, leaf, destination, _, _, _, _, _ = self.make_tree()
                path = self.root / f"tree-{self._testMethodName}"
                original = self.read_locked(database)
                page, neighbor, tail, root_output, merged = (self.buffer() for _ in range(5))
                index8, indexes4, indexes5 = self.buffer(8), self.buffer(32), self.buffer(40)
                replacement3, replacement4 = self.buffer(3 * PAGE_SIZE), self.buffer(4 * PAGE_SIZE)
                temporary, published = f"auto-delete-{case}-temp", f"auto-delete-{case}-journal"
                journal = self.open_journal(temporary)
                args = (cache, database, journal, 123, 4100 + case, 42, page, root, leaf, neighbor, tail,
                        root_output, merged, index8, indexes4, indexes5, replacement3, replacement4)
                self.assertEqual(self.call_tree(9, args, temporary, published), (0, 0))
                self.assertEqual(self.call(6, 5, journal), (0, 0))
                self.assertEqual(self.call(11, 8, cache), (0, database))
                self.assertEqual(self.read_locked(database), original)
                self.assertEqual(self.call(16, 13, cache, 1, 1, key, root, leaf, neighbor), (0, 1))
                args = (*args[:5], key, *args[6:])
                error, retained = self.call_tree(9, args, temporary, published)
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    self.assertEqual(retained, 2)
                    self.assertEqual(self.call(11, 6, cache), (0, 3))
                    self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 3))
                    self.assertEqual(self.call(15, 2, cache, 1, key, root, leaf), (0, 0))
                    remaining = 51 if key == 1 else 1
                    journal = self.open_journal(f"auto-single-{case}-temp")
                    args = (cache, database, journal, 123, 4200 + case, remaining, page, root, leaf, neighbor,
                            tail, root_output, merged, index8, indexes4, indexes5, replacement3, replacement4)
                    self.assertEqual(self.call_tree(9, args, f"auto-single-{case}-temp",
                                                    f"auto-single-{case}-journal"), (0, 2))
                    self.assertEqual(self.call(6, 2, journal)[0], 0)
                    self.assertEqual(self.call(11, 6, cache), (0, 3))
                    self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 2))
                    self.assertEqual(self.call(15, 2, cache, 1, remaining, root, leaf), (0, 0))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)
                if error:
                    self.assertEqual(path.read_bytes(), original)

    def test_automatic_delete_tries_both_neighbors_in_three_leaf_tree(self):
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        path = self.root / f"tree-{self._testMethodName}"
        for case, (key, retained) in enumerate(((51, 2), (99, 3))):
            with self.subTest(key=key):
                routing, source, scratch = self.buffer(), self.buffer(), self.buffer()
                leaves = [self.buffer() for _ in range(3)]
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 1, 75, 4), (0, 0))
                for leaf in leaves:
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                expected = {1: b"low", 51: b"remove", 60: b"x" * 2500, 99: b"y" * 2500}
                for leaf, entry in ((leaves[0], 1), (leaves[1], 51), (leaves[1], 60), (leaves[2], 99)):
                    self.write(source, expected[entry])
                    self.assertEqual(self.call(13, 5, leaf, entry, source, 0, len(expected[entry]), scratch),
                                     (0, 1))
                original = header(123, 5) + self.contents(routing) + b"".join(self.contents(p) for p in leaves)
                path.write_bytes(original)
                database = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
                self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
                page, root, left, right, tail, root_output, merged, destination = (
                    self.buffer() for _ in range(8))
                error, cache = self.call(11, 1, database.value, 1, 123, page)
                self.assertEqual(error, 0)
                if key == 51:
                    self.assertEqual(self.call(16, 13, cache, 1, 51, key, root, left, right), (0, 0))
                    self.assertEqual(self.call(16, 13, cache, 1, 50, key, root, left, right), (0, 1))
                index8, indexes4, indexes5 = self.buffer(8), self.buffer(32), self.buffer(40)
                replacement3, replacement4 = self.buffer(3 * PAGE_SIZE), self.buffer(4 * PAGE_SIZE)
                temporary, published = f"auto-choice-{case}-temp", f"auto-choice-{case}-journal"
                journal = self.open_journal(temporary)
                args = (cache, database.value, journal, 123, 4300 + case, key, page, root, left, right, tail,
                        root_output, merged, index8, indexes4, indexes5, replacement3, replacement4)
                error, result = self.call_tree(9, args, temporary, published)
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    self.assertEqual(result, retained)
                    self.assertEqual(self.call(11, 6, cache), (0, 4))
                    self.assertEqual(self.call(16, 9, cache, root, left), (0, 3))
                    del expected[key]
                    for entry, data in expected.items():
                        self.assertEqual(self.call(15, 4, cache, 1, entry, root, left, destination, 0),
                                         (0, len(data)))
                        self.assertEqual(self.contents(destination, len(data)), data)
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database.value)[0], 0)
                if error:
                    self.assertEqual(path.read_bytes(), original)

    def test_auto_put_uses_fixed_or_split_commit(self):
        database, cache, root, leaf, destination, _, _, right, source, scratch = self.make_tree()
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(source, b"x" * 2000)
        for key in (51, 99):
            self.assertEqual(self.call(13, 5, right, key, source, 0, 2000, scratch), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        page, low, high, root_output, work = (self.buffer() for _ in range(5))
        fixed_indexes, split_indexes, replacement = self.buffer(8), self.buffer(24), self.buffer(4 * PAGE_SIZE)
        journal = self.open_journal("auto-fixed-temp")
        self.write(source, b"small")
        args = (cache, database, journal, 123, 909, 1, source, 0, 5,
                page, root, leaf, low, high, root_output, work, fixed_indexes, split_indexes, replacement)
        invalid = list(args)
        invalid[7] = -1
        self.assertEqual(self.call_tree(6, invalid, "auto-fixed-temp", "auto-fixed-journal")[0], 16)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        error, child = self.call_tree(6, args, "auto-fixed-temp", "auto-fixed-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            return
        self.assertEqual(child, 2)
        self.assertEqual(self.call(11, 6, cache), (0, 4))
        journal = self.open_journal("auto-split-temp")
        self.write(source, b"y" * 500)
        args = (cache, database, journal, 123, 910, 80, source, 0, 500,
                page, root, leaf, low, high, root_output, work, fixed_indexes, split_indexes, replacement)
        self.assertEqual(self.call_tree(6, args, "auto-split-temp", "auto-split-journal"), (0, 3))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 6, cache), (0, 5))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 5))
        self.assertEqual(self.call(15, 4, cache, 1, 80, root, leaf, destination, 0), (0, 500))
        self.assertEqual(self.contents(destination, 500), b"y" * 500)
        self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, destination, 0), (0, 5))
        self.assertEqual(self.contents(destination, 5), b"small")

    def test_auto_put_split_fails_closed_on_windows(self):
        database, cache, root, leaf, _, _, _, right, source, scratch = self.make_tree()
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(source, b"x" * 2000)
        for key in (51, 99):
            self.assertEqual(self.call(13, 5, right, key, source, 0, 2000, scratch), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        snapshot = self.buffer(4 * PAGE_SIZE)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        before = self.contents(snapshot, 4 * PAGE_SIZE)
        page, low, high, root_output, work = (self.buffer() for _ in range(5))
        fixed_indexes, split_indexes, replacement = self.buffer(8), self.buffer(24), self.buffer(4 * PAGE_SIZE)
        journal = self.open_journal("auto-platform-temp")
        self.write(source, b"y" * 500)
        args = (cache, database, journal, 123, 911, 80, source, 0, 500,
                page, root, leaf, low, high, root_output, work, fixed_indexes, split_indexes, replacement)
        error, child = self.call_tree(6, args, "auto-platform-temp", "auto-platform-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
            self.assertEqual(self.contents(snapshot, 4 * PAGE_SIZE), before)
        else:
            self.assertEqual(child, 3)
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 5))

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_static_and_shared_gubid_consumers(self):
        database, cache, *_ = self.make_tree()
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        path = self.root / f"tree-{self._testMethodName}"
        temporary = self.root / "single-consumer-temp"
        published = self.root / "single-consumer-journal"
        graph = GraphBuilder(self.root / "single-consumer.sqlite")
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def text(value):
            return graph.new(NodeKind.TEXT_CONSTANT, value)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)

            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        file_id = local(graph.call(1, [text(str(path)), integer(1)], library_id=6))
        journal = local(graph.call(1, [text(str(temporary)), integer(1)], library_id=6))
        page, root, leaf, staged, workspace, source = [
            local(graph.call(10, [integer(PAGE_SIZE)], library_id=6)) for _ in range(6)]
        indexes = local(graph.call(10, [integer(8)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        statements.append(graph.call(8, [journal(), integer(2)], library_id=6))
        cache_handle = local(graph.call(1, [file_id(), integer(1), integer(123), page()],
                                        library_id=11, manifest=self.all_manifests["static"]["cache"]))
        graph.entry(graph.call(1, [cache_handle(), file_id(), journal(), integer(123), integer(912),
                                   integer(51), source(), integer(0), integer(0), page(), root(), leaf(),
                                   staged(), workspace(), indexes(), text(str(self.root)), text(path.name),
                                   text(temporary.name), text(published.name)],
                               library_id=17, manifest=self.single_manifests["static"]))
        base_id = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base_id + 5, base_id + 11))
            edges.extend((base_id + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                temporary.write_bytes(b"")
                _, executable = build(graph.path, f"single-consumer-{linkage}", cc=tools.CC, ar=tools.AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.single_manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "3\n"), result.stderr)
                self.assertFalse(published.exists())
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        page, root, leaf = self.buffer(), self.buffer(), self.buffer()
        error, cache = self.call(11, 1, reopened.value, 1, 123, page)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(15, 3, cache, 1, 51, root, leaf), (0, 0))

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_randomized_updates_and_reopen_against_reference(self):
        database, cache, root, leaf, destination, _, _, _, source, _ = self.make_tree()
        page, staged, workspace, indexes = self.buffer(), self.buffer(), self.buffer(), self.buffer(8)
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(1701)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        path = self.root / f"tree-{self._testMethodName}"
        for iteration in range(24):
            key = rng.randint(1, 120)
            temporary, published = f"single-random-{iteration}", f"single-published-{iteration}"
            journal = self.open_journal(temporary)
            if rng.randrange(3):
                data = rng.randbytes(rng.randint(0, 80))
                self.write(source, data)
                arguments = (cache, database, journal, 123, 1000 + iteration, key, source, 0, len(data),
                             page, root, leaf, staged, workspace, indexes)
                error, child = self.call_tree(1, arguments, temporary, published)
                self.assertEqual((error, child), (0, 2 if key <= 50 else 3))
                expected[key] = data
            else:
                arguments = (cache, database, journal, 123, 1000 + iteration, key,
                             page, root, leaf, staged, indexes)
                error, child = self.call_tree(2, arguments, temporary, published)
                self.assertEqual((error, child), (0, (2 if key <= 50 else 3) if key in expected else 0))
                expected.pop(key, None)
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, len(expected)))
            if iteration % 6 == 5:
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)
                reopened = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
                database = reopened.value
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                error, cache = self.call(11, 1, database, 1, 123, page)
                self.assertEqual(error, 0)
                for existing, data in expected.items():
                    self.assertEqual(self.call(15, 4, cache, 1, existing, root, leaf, destination, 0),
                                     (0, len(data)))
                    self.assertEqual(self.contents(destination, len(data)), data)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_randomized_auto_put_splits_and_reopen(self):
        database, cache, root, leaf, destination, _, _, _, source, _ = self.make_tree()
        page, low, high, root_output, work = (self.buffer() for _ in range(5))
        fixed_indexes, split_indexes, replacement = self.buffer(8), self.buffer(24), self.buffer(4 * PAGE_SIZE)
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(1706)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        path = self.root / f"tree-{self._testMethodName}"
        for iteration in range(24):
            key = rng.randint(1, 150)
            data = rng.randbytes(rng.randint(400, 900))
            self.write(source, data)
            temporary, published = f"auto-random-{iteration}", f"auto-published-{iteration}"
            journal = self.open_journal(temporary)
            args = (cache, database, journal, 123, 1200 + iteration, key, source, 0, len(data),
                    page, root, leaf, low, high, root_output, work, fixed_indexes, split_indexes, replacement)
            error, child = self.call_tree(6, args, temporary, published)
            self.assertEqual(error, 0)
            self.assertGreater(child, 1)
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            expected[key] = data
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, len(expected)))
            if iteration % 6 == 5:
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)
                reopened = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
                database = reopened.value
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                error, cache = self.call(11, 1, database, 1, 123, page)
                self.assertEqual(error, 0)
                for existing, contents in expected.items():
                    self.assertEqual(self.call(15, 4, cache, 1, existing, root, leaf, destination, 0),
                                     (0, len(contents)))
                    self.assertEqual(self.contents(destination, len(contents)), contents)
        self.assertGreater(self.call(11, 6, cache)[1], 4)

    @unittest.skipUnless(tools.MINGW and tools.MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (
            ("page", ()), ("journal", ("page",)), ("cache", ("page",)), ("records", ("page",)),
            ("map", ("records",)), ("routing", ("page",)), ("reader", ("cache", "map", "routing")),
            ("staging", ("reader",)), ("single", ("journal", "staging")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-single-windows", cc=tools.MINGW, ar=tools.MINGW_AR,
                output_root=self.root / "windows-build", linkage="shared",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
