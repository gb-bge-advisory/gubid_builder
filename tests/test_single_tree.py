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
        self.assertEqual(json.loads(self.single_manifests["shared"].read_text())["exports"], [1, 2, 3, 4, 5, 6])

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
