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
from scripts.generate_two_level_staging import build as generate
import tests.test_two_level as base
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class TwoLevelStagingTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    make_tree = base.TwoLevelTests.make_tree
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(16, cls.root / "staging.sqlite")
        cls.staging_manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "staging.sqlite", f"staging-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[cls.manifests[linkage]])
            cls.staging_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[16] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/two-level-staging.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.staging_manifests["shared"].read_text())["exports"],
                         [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13])

    def test_initialize_requires_empty_locked_active_cache(self):
        _, cache, root, leaf, *_ = self.make_tree()
        self.assertEqual(self.call(16, 7, cache, root, leaf)[0], 16)
        self.assertEqual(self.call(16, 7, cache, root, root)[0], 16)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(16, 7, cache, root, leaf)[0], 12)

    def test_initialize_empty_tree_with_journaled_growth(self):
        path = self.root / f"tree-{self._testMethodName}"
        original = header(123, 1)
        path.write_bytes(original)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        scratch, root_output, leaf_output = self.buffer(), self.buffer(), self.buffer()
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(16, 7, cache, root_output, leaf_output), (0, 1))
        self.assertEqual(self.call(14, 2, root_output), (0, 1))
        self.assertEqual(self.call(14, 3, root_output, 1), (0, 2))
        self.assertEqual(self.call(13, 1, leaf_output), (0, 0))
        self.assertEqual(self.call(6, 5, database.value), (0, PAGE_SIZE))

        indexes, replacement = self.buffer(8), self.buffer(3 * PAGE_SIZE)
        self.write(indexes, (0).to_bytes(8, "little"))
        self.write(replacement, header(123, 3))
        for index, buffer in enumerate((root_output, leaf_output), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, index * PAGE_SIZE, PAGE_SIZE)[0], 0)
        temporary, published = self.root / "init-temp", self.root / "init-journal"
        temporary.write_bytes(b"")
        journal = ctypes.c_int64()
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.loaded[10].gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database.value, journal.value, scratch, 123, 621, indexes, replacement, 3,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            root, leaf = self.buffer(), self.buffer()
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 0))
            self.assertEqual(self.call(15, 2, cache, 1, 1, root, leaf), (0, 0))
            self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 0))
            self.assertEqual(self.call(16, 8, cache, 1, 1, 11, root, leaf), (0, 1))
            source, staged, workspace = self.buffer(), self.buffer(), self.buffer()
            self.write(source, b"first value")
            self.assertEqual(self.call(16, 1, cache, 1, 1, source, 0, 11,
                                       root, leaf, staged, workspace), (0, 2))
            temporary, published = self.root / "init-put-temp", self.root / "init-put-journal"
            temporary.write_bytes(b"")
            journal = ctypes.c_int64()
            self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
            self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
            self.write(indexes, (2).to_bytes(8, "little"))
            self.assertEqual(self.call(11, 7, cache), (0, 0))
            commit = self.loaded[10].gubid_lib_10_fn_11
            commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
            commit.restype = ctypes.c_int64
            self.assertEqual(commit(database.value, journal.value, scratch, 123, 622, indexes, staged,
                                    value(str(self.root).encode()), value(path.name.encode()),
                                    value(temporary.name.encode()), value(published.name.encode()),
                                    ctypes.byref(result)), 0)
            self.assertEqual(self.call(6, 2, journal.value)[0], 0)
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 1))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        if error:
            self.assertEqual(path.read_bytes(), original)
            return

        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 1))
        destination = self.buffer()
        self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, destination, 0), (0, 11))
        self.assertEqual(self.contents(destination, 11), b"first value")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication and automatic recovery are unsupported on Windows")
    def test_interrupted_initialization_restores_header_only_database(self):
        path = self.root / f"tree-{self._testMethodName}"
        original = header(123, 1)
        path.write_bytes(original)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        scratch, root_output, leaf_output = self.buffer(), self.buffer(), self.buffer()
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(16, 7, cache, root_output, leaf_output), (0, 1))
        indexes, replacement = self.buffer(8), self.buffer(3 * PAGE_SIZE)
        self.write(indexes, (0).to_bytes(8, "little"))
        self.write(replacement, header(123, 3))
        for index, page in enumerate((root_output, leaf_output), 1):
            self.assertEqual(self.call(6, 15, page, 0, replacement, index * PAGE_SIZE, PAGE_SIZE)[0], 0)
        temporary, published = self.root / "init-recovery-temp", self.root / "init-recovery-journal"
        temporary.write_bytes(b"")
        journal = ctypes.c_int64()
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        publish = self.loaded[10].gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(publish(database.value, journal.value, scratch, 123, 623, indexes,
                                 value(str(self.root).encode()), value(path.name.encode()),
                                 value(temporary.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database.value, 0, replacement, 0, PAGE_SIZE + 17)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        recover = self.loaded[10].gubid_lib_10_fn_12
        recover.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        self.assertEqual(recover(reopened.value, scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(result.value, 1)
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        self.assertFalse(published.exists())
        self.assertEqual(path.read_bytes(), original)

    def test_stage_put_and_delete_without_changing_database(self):
        _, cache, root, leaf, destination, _, _, _, source, scratch = self.make_tree()
        stage, workspace = self.buffer(), self.buffer()
        self.write(source, b"updated")
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, 0, 7,
                                   root, leaf, stage, workspace), (0, 3))
        self.assertEqual(self.call(13, 4, stage, 51, destination, 0), (0, 7))
        self.assertEqual(self.contents(destination, 7), b"updated")
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")
        self.assertEqual(self.call(16, 2, cache, 1, 50, root, leaf, stage), (0, 2))
        self.assertEqual(self.call(13, 2, stage, 50), (0, -1))
        self.assertEqual(self.call(15, 2, cache, 1, 50, root, leaf), (0, 2))
        self.assertEqual(self.call(16, 2, cache, 1, 49, root, leaf, stage), (0, 0))
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, 0, 7,
                                   root, leaf, stage, stage)[0], 16)
        self.assertEqual(self.call(16, 1, cache, 1, 51, root, 0, 7,
                                   root, leaf, stage, workspace)[0], 16)
        self.assertEqual(self.call(16, 1, cache, 1, 0, source, 0, 7,
                                   root, leaf, stage, workspace)[0], 18)
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, -1, 7,
                                   root, leaf, stage, workspace)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))

    def test_stage_split_and_tail_merge_without_changing_database(self):
        _, cache, root, leaf, destination, _, _, _, _, _ = self.make_tree()
        left, right, updated_root = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 3, cache, 1, 51, 75, 4,
                                   root, leaf, left, right, updated_root), (0, 3))
        self.assertEqual(self.call(14, 2, updated_root), (0, 3))
        self.assertEqual(self.call(14, 3, updated_root, 51), (0, 3))
        self.assertEqual(self.call(14, 3, updated_root, 99), (0, 4))
        self.assertEqual(self.call(13, 4, left, 51, destination, 0), (0, 9))
        self.assertEqual(self.call(13, 4, right, 99, destination, 0), (0, 11))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        for pivot, new_child in ((75, 5), (50, 4), (2**63 - 1, 4)):
            self.assertNotEqual(self.call(16, 3, cache, 1, 51, pivot, new_child,
                                          root, leaf, left, right, updated_root)[0], 0)
        self.assertEqual(self.call(16, 3, cache, 1, 51, 75, 4,
                                   root, leaf, left, left, updated_root)[0], 16)
        right_buffer, merged = self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 4, cache, 1, 1, root, leaf, right_buffer,
                                   updated_root, merged), (0, 2))
        self.assertEqual(self.call(14, 2, updated_root), (0, 1))
        self.assertEqual(self.call(13, 1, merged), (0, 4))
        self.assertEqual(self.call(13, 4, merged, 99, destination, 0), (0, 11))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 4, cache, 1, 99, root, leaf, right_buffer,
                                   updated_root, merged)[0], 16)
        self.assertEqual(self.call(16, 4, cache, 1, 1, root, leaf, right_buffer,
                                   updated_root, updated_root)[0], 16)

    def test_journaled_put_split_merge_and_delete(self):
        database, cache, root, leaf, destination, routing, left, right, source, scratch = self.make_tree()
        original = header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right)
        path = self.root / f"tree-{self._testMethodName}"

        def commit(operation, transaction, indexes, replacement, page_count=None):
            temporary = self.root / f"staged-{transaction}-temp"
            published = self.root / f"staged-{transaction}-journal"
            temporary.write_bytes(b"")
            open_file = self.runtimes[6].gubid_lib_6_fn_1
            open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
            open_file.restype = ctypes.c_int64
            journal = ctypes.c_int64()
            self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
            self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
            index_buffer = self.buffer(8 * len(indexes))
            self.write(index_buffer, b"".join(index.to_bytes(8, "little") for index in indexes))
            self.assertEqual(self.call(11, 7, cache), (0, 0))
            function = getattr(self.loaded[10], f"gubid_lib_10_fn_{operation}")
            integer_arguments = [database, journal.value, scratch, 123, transaction, index_buffer, replacement]
            if page_count is not None:
                integer_arguments.append(page_count)
            function.argtypes = [ctypes.c_int64] * len(integer_arguments) + [Value] * 4 + [
                ctypes.POINTER(ctypes.c_int64)]
            function.restype = ctypes.c_int64
            result = ctypes.c_int64(-1)
            error = function(*integer_arguments, value(str(self.root).encode()), value(path.name.encode()),
                             value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
            self.assertEqual(self.call(6, 2, journal.value)[0], 0)
            if not error:
                self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            return error

        stage, workspace, root_output, right_output = (self.buffer() for _ in range(4))
        self.write(source, b"updated-51")
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, 0, 10,
                                   root, leaf, stage, workspace), (0, 3))
        error = commit(11, 601, [3], stage)
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if error:
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 12)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database)[0], 0)
            self.assertEqual(path.read_bytes(), original)
            return
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 10))
        self.assertEqual(self.contents(destination, 10), b"updated-51")

        self.write(source, b"ninety")
        self.assertEqual(self.call(16, 5, cache, 1, 90, source, 0, 6, 75, 4,
                                   root, leaf, stage, right_output, root_output, workspace), (0, 3))
        replacement = self.buffer(PAGE_SIZE * 4)
        self.write(replacement, header(123, 5))
        for index, buffer in enumerate((root_output, stage, right_output), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, index * PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(commit(18, 602, [0, 1, 3], replacement, 5), 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 5))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 5))
        self.assertEqual(self.call(15, 2, cache, 1, 99, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 4, cache, 1, 90, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"ninety")

        self.assertEqual(self.call(16, 6, cache, 1, 51, root, leaf, workspace,
                                   root_output, stage, 1)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 5))
        self.assertEqual(self.call(16, 6, cache, 1, 51, root, leaf, workspace,
                                   root_output, stage, 90), (0, 3))
        replacement = self.buffer(PAGE_SIZE * 3)
        self.write(replacement, header(123, 4))
        self.assertEqual(self.call(6, 15, root_output, 0, replacement, PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 15, stage, 0, replacement, 2 * PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(commit(19, 603, [0, 1, 3, 4], replacement, 4), 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 2, cache, 1, 99, root, leaf), (0, 3))
        self.assertEqual(self.call(15, 2, cache, 1, 90, root, leaf), (0, 0))

        self.assertEqual(self.call(16, 2, cache, 1, 1, root, leaf, stage), (0, 2))
        self.assertEqual(commit(11, 604, [2], stage), 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 3))
        self.assertEqual(self.call(15, 2, cache, 1, 1, root, leaf), (0, 0))
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 10))
        self.assertEqual(self.contents(destination, 10), b"updated-51")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_capacity_failure_does_not_change_live_tree(self):
        _, cache, root, leaf, destination, _, _, _, source, _ = self.make_tree()
        stage, workspace = self.buffer(), self.buffer()
        self.write(source, b"x" * 4050)
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, 0, 4050,
                                   root, leaf, stage, workspace)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")

    def test_replacement_reclaims_old_value_space(self):
        database, cache, root, leaf, destination, _, _, right, source, scratch = self.make_tree()
        self.write(source, b"a" * 3000)
        self.assertEqual(self.call(13, 5, right, 51, source, 0, 3000, scratch), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))

        self.write(source, b"b" * 3500)
        stage, workspace = self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 1, cache, 1, 51, source, 0, 3500,
                                   root, leaf, stage, workspace), (0, 3))
        self.assertEqual(self.call(13, 4, stage, 51, destination, 0), (0, 3500))
        self.assertEqual(self.contents(destination, 3500), b"b" * 3500)
        self.assertEqual(self.call(13, 4, stage, 99, destination, 0), (0, 11))
        self.assertEqual(self.contents(destination, 11), b"ninety-nine")
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 3000))
        self.assertEqual(self.contents(destination, 3000), b"a" * 3000)

    def test_split_boundaries_and_empty_partition(self):
        _, cache, root, leaf, _, _, _, _, _, _ = self.make_tree()
        low, high, updated_root = self.buffer(), self.buffer(), self.buffer()
        for pivot, lower_count in ((51, 1), (75, 1), (99, 2), (2**63 - 2, 2)):
            with self.subTest(pivot=pivot):
                self.assertEqual(self.call(16, 3, cache, 1, 51, pivot, 4,
                                           root, leaf, low, high, updated_root), (0, 3))
                self.assertEqual(self.call(13, 1, low), (0, lower_count))
                self.assertEqual(self.call(13, 1, high), (0, 2 - lower_count))
                self.assertEqual(self.call(14, 3, updated_root, pivot), (0, 3))
                self.assertEqual(self.call(14, 3, updated_root, pivot + 1), (0, 4))
                self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 3, cache, 1, 1, 1, 4,
                                   root, leaf, low, high, updated_root), (0, 2))
        self.assertEqual(self.call(14, 3, updated_root, 1), (0, 2))
        self.assertEqual(self.call(14, 3, updated_root, 50), (0, 4))
        self.assertEqual(self.call(14, 3, updated_root, 51), (0, 3))

    def test_split_and_put_stages_both_sides_without_mutating_tree(self):
        _, cache, root, leaf, destination, _, _, _, source, _ = self.make_tree()
        left, right, updated_root, scratch = (self.buffer() for _ in range(4))
        for key, pivot, child, expected_left, expected_right in (
            (25, 25, 2, (1, 25), (50,)),
            (60, 75, 3, (51, 60), (99,)),
            (90, 75, 3, (51,), (90, 99)),
            (51, 75, 3, (51,), (99,)),
        ):
            with self.subTest(key=key):
                self.write(source, b"new")
                self.assertEqual(self.call(16, 5, cache, 1, key, source, 0, 3, pivot, 4,
                                           root, leaf, left, right, updated_root, scratch), (0, child))
                for page, keys in ((left, expected_left), (right, expected_right)):
                    self.assertEqual(self.call(13, 1, page), (0, len(keys)))
                    for expected in keys:
                        self.assertGreaterEqual(self.call(13, 2, page, expected)[1], 0)
                target = left if key <= pivot else right
                self.assertEqual(self.call(13, 4, target, key, destination, 0), (0, 3))
                self.assertEqual(self.contents(destination, 3), b"new")
                self.assertEqual(self.call(14, 3, updated_root, key), (0, child if key <= pivot else 4))
                self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 2, cache, 1, 25, root, leaf), (0, 0))
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")
        self.assertEqual(self.call(16, 5, cache, 1, 60, source, 0, 3, 75, 5,
                                   root, leaf, left, right, updated_root, scratch)[0], 16)
        self.assertEqual(self.call(16, 5, cache, 1, 60, source, 0, 3, 75, 4,
                                   root, leaf, left, right, updated_root, left)[0], 16)
        self.write(source, b"x" * 4050)
        self.assertEqual(self.call(16, 5, cache, 1, 60, source, 0, 4050, 75, 4,
                                   root, leaf, left, right, updated_root, scratch)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))

    def test_randomized_split_and_put_matches_reference(self):
        _, cache, root, leaf, destination, _, _, _, source, _ = self.make_tree()
        left, right, updated_root, scratch = (self.buffer() for _ in range(4))
        existing = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(1605)
        for _ in range(30):
            key = rng.randint(1, 150)
            lower, upper, child = (1, 50, 2) if key <= 50 else (51, 150, 3)
            pivot = rng.randint(lower, upper - 1)
            data = rng.randbytes(rng.randint(0, 100))
            self.write(source, data)
            self.assertEqual(self.call(16, 5, cache, 1, key, source, 0, len(data), pivot, 4,
                                       root, leaf, left, right, updated_root, scratch), (0, child))
            expected = {item: value for item, value in existing.items()
                        if (item <= 50) == (child == 2)}
            expected[key] = data
            for page, selected in ((left, [item for item in expected if item <= pivot]),
                                   (right, [item for item in expected if item > pivot])):
                self.assertEqual(self.call(13, 1, page), (0, len(selected)))
                cursor = 0
                for item in sorted(selected):
                    self.assertEqual(self.call(13, 7, page, cursor), (0, item))
                    self.assertEqual(self.call(13, 4, page, item, destination, 0), (0, len(expected[item])))
                    self.assertEqual(self.contents(destination, len(expected[item])), expected[item])
                    cursor = item
                self.assertEqual(self.call(13, 7, page, cursor), (0, 0))
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))

    def test_pivot_planner_matches_compacted_page_reference(self):
        _, cache, root, leaf, _, _, _, _, source, _ = self.make_tree()
        left, right, updated_root, scratch = (self.buffer() for _ in range(4))
        existing = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        cases = [(1, 0), (25, 100), (50, 3500), (51, 3000), (60, 4050),
                 (90, 2000), (99, 0), (2**63 - 1, 100)]
        rng = random.Random(1608)
        cases += [(rng.randint(1, 150), rng.randint(0, 4050)) for _ in range(30)]
        for key, length in cases:
            with self.subTest(key=key, length=length):
                lower, upper = (0, 50) if key <= 50 else (50, 2**63 - 1)
                entries = {item: len(value) for item, value in existing.items()
                           if lower < item <= upper}
                entries[key] = length
                candidates = {lower + 1, *entries}
                valid = []
                for pivot in candidates:
                    if not lower < pivot < upper:
                        continue
                    low = 32 + sum(24 + size for item, size in entries.items() if item <= pivot)
                    high = 32 + sum(24 + size for item, size in entries.items() if item > pivot)
                    if max(low, high) <= PAGE_SIZE:
                        valid.append((max(low, high), pivot))
                error, pivot = self.call(16, 8, cache, 1, key, length, root, leaf)
                if not valid:
                    self.assertEqual(error, 16)
                    continue
                self.assertEqual((error, pivot), (0, min(valid)[1]))
                self.write(source, b"x" * length)
                child = 2 if key <= 50 else 3
                self.assertEqual(self.call(16, 5, cache, 1, key, source, 0, length, pivot, 4,
                                           root, leaf, left, right, updated_root, scratch), (0, child))
                self.assertEqual(self.call(13, 1, left)[1] + self.call(13, 1, right)[1], len(entries))
        self.assertEqual(self.call(16, 8, cache, 1, 1, -1, root, leaf)[0], 16)
        self.assertEqual(self.call(16, 8, cache, 1, 1, 1, root, root)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))

    def test_pivot_planner_handles_full_leaf_and_unsplittable_range(self):
        database, cache, root, leaf, _, routing, left, right, source, scratch = self.make_tree()
        self.assertEqual(self.call(13, 10, right), (0, 0))
        for key in (51, 99):
            self.write(source, b"x" * 2000)
            self.assertEqual(self.call(13, 5, right, key, source, 0, 2000, scratch), (0, 1))
        low, high, updated_root, workspace = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(16, 10, cache, 1, 99, 2000, root, leaf), (0, 1))
        self.assertEqual(self.call(16, 10, cache, 1, 99, 2100, root, leaf), (0, 0))
        self.assertEqual(self.call(16, 10, cache, 1, 80, 0, root, leaf), (0, 0))
        self.assertEqual(self.call(16, 8, cache, 1, 99, 2100, root, leaf), (0, 51))
        self.write(source, b"z" * 2100)
        self.assertEqual(self.call(16, 5, cache, 1, 99, source, 0, 2100, 51, 4,
                                   root, leaf, low, high, updated_root, workspace), (0, 3))
        self.assertEqual(self.call(13, 3, high, 99), (0, 2100))
        self.assertEqual(self.call(16, 8, cache, 1, 80, 500, root, leaf), (0, 51))
        self.write(source, b"y" * 500)
        self.assertEqual(self.call(16, 5, cache, 1, 80, source, 0, 500, 51, 4,
                                   root, leaf, low, high, updated_root, workspace), (0, 3))
        self.assertEqual(self.call(13, 1, low), (0, 1))
        self.assertEqual(self.call(13, 1, high), (0, 2))
        self.assertEqual(self.call(13, 3, high, 80), (0, 500))

        self.assertEqual(self.call(13, 11, left, low, high, 1), (0, 1))
        self.assertEqual(self.call(14, 6, routing, 0, 1, 4), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.write(scratch, header(123, 5))
        for index, page in ((0, scratch), (1, routing), (2, low), (4, high)):
            self.assertEqual(self.call(6, 19, database, index * PAGE_SIZE, page, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 8, cache, 1, 1, 0, root, leaf)[0], 16)

    def test_fit_check_reuses_vacant_slots_and_matches_staging(self):
        database, cache, root, leaf, _, _, _, right, source, scratch = self.make_tree()
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(source, b"x" * 2000)
        for key in (51, 99):
            self.assertEqual(self.call(13, 5, right, key, source, 0, 2000, scratch), (0, 1))
        self.assertEqual(self.call(13, 6, right, 99), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        staged, work = self.buffer(), self.buffer()
        for key, size, expected in ((80, 2000, 1), (80, 2020, 0), (51, 4024, 1), (51, 4025, 0)):
            with self.subTest(key=key, size=size):
                self.assertEqual(self.call(16, 10, cache, 1, key, size, root, leaf), (0, expected))
                self.write(source, b"y" * size)
                error, _ = self.call(16, 1, cache, 1, key, source, 0, size, root, leaf, staged, work)
                self.assertEqual(error, 0 if expected else 16)
        self.assertEqual(self.call(16, 10, cache, 1, 51, -1, root, leaf)[0], 16)
        self.assertEqual(self.call(16, 10, cache, 1, 51, 1, root, root)[0], 16)

    def test_all_updates_reject_corruption_in_unselected_leaf(self):
        database, cache, root, leaf, _, _, _, right, source, scratch = self.make_tree()
        self.write(right, b"badmagic")
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        snapshot = self.buffer(4 * PAGE_SIZE)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        before = self.contents(snapshot, 4 * PAGE_SIZE)
        first, second, third = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 1, cache, 1, 1, source, 0, 1,
                                   root, leaf, first, second)[0], 17)
        self.assertEqual(self.call(16, 2, cache, 1, 1, root, leaf, first)[0], 17)
        self.assertEqual(self.call(16, 3, cache, 1, 1, 25, 4,
                                   root, leaf, first, second, third)[0], 17)
        self.assertEqual(self.call(16, 4, cache, 1, 1, root, leaf, first, second, third)[0], 17)
        fourth = self.buffer()
        self.assertEqual(self.call(16, 5, cache, 1, 1, source, 0, 1, 25, 4,
                                   root, leaf, first, second, third, fourth)[0], 17)
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, first, second, third, 1)[0], 17)
        self.assertEqual(self.call(16, 8, cache, 1, 1, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(16, 9, cache, root, leaf)[0], 17)
        self.assertEqual(self.call(16, 10, cache, 1, 1, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.contents(snapshot, 4 * PAGE_SIZE), before)

    def test_oversized_merge_does_not_change_live_tree(self):
        database, cache, root, leaf, _, _, left, right, source, scratch = self.make_tree()
        for page, key in ((left, 1), (right, 51)):
            self.write(source, b"x" * 2030)
            self.assertEqual(self.call(13, 5, page, key, source, 0, 2030, scratch), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, left, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        snapshot = self.buffer(4 * PAGE_SIZE)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        before = self.contents(snapshot, 4 * PAGE_SIZE)
        right_buffer, root_output, leaf_output = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 4, cache, 1, 1, root, leaf, right_buffer,
                                   root_output, leaf_output)[0], 16)
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.contents(snapshot, 4 * PAGE_SIZE), before)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right_buffer,
                                   root_output, leaf_output, 1), (0, 2))
        self.assertEqual(self.call(13, 1, leaf_output), (0, 3))
        self.assertEqual(self.call(13, 2, leaf_output, 1), (0, -1))
        self.assertEqual(self.call(13, 3, leaf_output, 51), (0, 2030))
        self.assertEqual(self.call(6, 18, database, 0, snapshot, 0, 4 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.contents(snapshot, 4 * PAGE_SIZE), before)

    def test_merge_delete_from_either_leaf_and_missing_key(self):
        _, cache, root, leaf, destination, _, _, _, _, _ = self.make_tree()
        right, updated_root, merged = self.buffer(), self.buffer(), self.buffer()
        for key in (1, 50, 51, 99):
            with self.subTest(key=key):
                self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right,
                                           updated_root, merged, key), (0, 2))
                self.assertEqual(self.call(13, 1, merged), (0, 3))
                self.assertEqual(self.call(13, 2, merged, key), (0, -1))
                for other in {1, 50, 51, 99} - {key}:
                    self.assertGreaterEqual(self.call(13, 2, merged, other)[1], 0)
                self.assertEqual(self.call(14, 2, updated_root), (0, 1))
                self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right,
                                   updated_root, merged, 42)[0], 16)
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right,
                                   updated_root, merged, 0)[0], 18)
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right,
                                   updated_root, updated_root, 1)[0], 16)
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")

    def test_tail_merge_rejects_non_tail_neighbor(self):
        database, cache, root, leaf, _, _, _, _, _, scratch = self.make_tree()
        self.assertEqual(self.call(16, 9, cache, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 9, cache, root, root)[0], 16)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.write(scratch, header(123, 5))
        self.assertEqual(self.call(6, 19, database, 0, scratch, 0, PAGE_SIZE)[0], 0)
        empty_page = self.buffer()
        self.assertEqual(self.call(6, 19, database, 4 * PAGE_SIZE, empty_page, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        right_buffer, root_output, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 4, cache, 1, 1, root, leaf, right_buffer,
                                   root_output, merged)[0], 16)
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right_buffer,
                                   root_output, merged, 1)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(16, 9, cache, root, leaf)[0], 17)

    @unittest.skipIf(os.name == "nt", "Journal publication and automatic recovery are unsupported on Windows")
    def test_interrupted_staged_split_restores_original_tree(self):
        database, cache, root, leaf, destination, routing, left, right, source, scratch = self.make_tree()
        original = header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right)
        path = self.root / f"tree-{self._testMethodName}"
        low, high, updated_root, workspace = (self.buffer() for _ in range(4))
        self.write(source, b"ninety")
        self.assertEqual(self.call(16, 5, cache, 1, 90, source, 0, 6, 75, 4,
                                   root, leaf, low, high, updated_root, workspace), (0, 3))
        indexes, replacement = self.buffer(24), self.buffer(PAGE_SIZE * 4)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in (0, 1, 3)))
        self.write(replacement, header(123, 5))
        for index, buffer in enumerate((updated_root, low, high), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, index * PAGE_SIZE, PAGE_SIZE)[0], 0)
        temporary, published = self.root / "staged-recovery-temp", self.root / "staged-recovery-journal"
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        journal = ctypes.c_int64()
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        publish = self.loaded[10].gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(publish(database, journal.value, scratch, 123, 605, indexes,
                                 value(str(self.root).encode()), value(path.name.encode()),
                                 value(temporary.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database, 0, replacement, 0, 2 * PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, replacement, 2 * PAGE_SIZE,
                                   PAGE_SIZE + 17)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        recover = self.loaded[10].gubid_lib_10_fn_12
        recover.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        self.assertEqual(recover(reopened.value, scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(result.value, 1)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 2, cache, 1, 99, root, leaf), (0, 3))
        self.assertEqual(self.call(15, 2, cache, 1, 90, root, leaf), (0, 0))
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        self.assertFalse(published.exists())
        self.assertEqual(path.read_bytes(), original)

    @unittest.skipIf(os.name == "nt", "Journal publication and automatic recovery are unsupported on Windows")
    def test_interrupted_merge_delete_restores_original_tree(self):
        database, cache, root, leaf, destination, routing, left, right, _, scratch = self.make_tree()
        original = header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right)
        path = self.root / f"tree-{self._testMethodName}"
        right_buffer, root_output, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(16, 6, cache, 1, 1, root, leaf, right_buffer,
                                   root_output, merged, 51), (0, 2))
        indexes, replacement = self.buffer(32), self.buffer(3 * PAGE_SIZE)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in (0, 1, 2, 3)))
        self.write(replacement, header(123, 3))
        for index, buffer in enumerate((root_output, merged), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, index * PAGE_SIZE, PAGE_SIZE)[0], 0)
        temporary, published = self.root / "merge-delete-temp", self.root / "merge-delete-journal"
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        journal = ctypes.c_int64()
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        publish = self.loaded[10].gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(publish(database, journal.value, scratch, 123, 606, indexes,
                                 value(str(self.root).encode()), value(path.name.encode()),
                                 value(temporary.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database, 0, replacement, 0, 3 * PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 6, database, 3 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        recover = self.loaded[10].gubid_lib_10_fn_12
        recover.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        self.assertEqual(recover(reopened.value, scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(result.value, 1)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        self.assertEqual(self.call(15, 4, cache, 1, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        self.assertFalse(published.exists())
        self.assertEqual(path.read_bytes(), original)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_randomized_journaled_leaf_updates_and_reopen(self):
        database, cache, root, leaf, destination, _, _, _, source, scratch = self.make_tree()
        stage, workspace = self.buffer(), self.buffer()
        path = self.root / f"tree-{self._testMethodName}"
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(4301)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        commit = self.loaded[10].gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        for iteration in range(30):
            key = rng.randrange(1, 120)
            if rng.randrange(3):
                data = rng.randbytes(rng.randrange(0, 25))
                self.write(source, data)
                error, child = self.call(16, 1, cache, 1, key, source, 0, len(data),
                                         root, leaf, stage, workspace)
                self.assertEqual(error, 0)
                expected[key] = data
            else:
                error, child = self.call(16, 2, cache, 1, key, root, leaf, stage)
                self.assertEqual(error, 0)
                self.assertEqual(bool(child), key in expected)
                expected.pop(key, None)
            if child:
                temporary = self.root / f"random-staged-{iteration}-temp"
                published = self.root / f"random-staged-{iteration}-journal"
                temporary.write_bytes(b"")
                journal = ctypes.c_int64()
                self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
                self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
                indexes = self.buffer(8)
                self.write(indexes, child.to_bytes(8, "little"))
                self.assertEqual(self.call(11, 7, cache), (0, 0))
                result = ctypes.c_int64(-1)
                self.assertEqual(commit(database, journal.value, scratch, 123, 700 + iteration, indexes, stage,
                                        value(str(self.root).encode()), value(path.name.encode()),
                                        value(temporary.name.encode()), value(published.name.encode()),
                                        ctypes.byref(result)), 0)
                self.assertEqual(self.call(6, 2, journal.value)[0], 0)
                self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, len(expected)))
            if iteration % 10 == 9:
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)
                reopened = ctypes.c_int64()
                self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
                database = reopened.value
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                error, cache = self.call(11, 1, database, 1, 123, scratch)
                self.assertEqual(error, 0)
                self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, len(expected)))
        previous = 0
        for key in sorted(expected):
            self.assertEqual(self.call(15, 5, cache, 1, previous, root, leaf), (0, key))
            self.assertEqual(self.call(15, 4, cache, 1, key, root, leaf, destination, 0),
                             (0, len(expected[key])))
            self.assertEqual(self.contents(destination, len(expected[key])), expected[key])
            previous = key
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_static_and_shared_gubid_consumers(self):
        database, cache, *_ = self.make_tree()
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        path = self.root / f"tree-{self._testMethodName}"
        original = path.read_bytes()
        graph = GraphBuilder(self.root / "staging-consumer.sqlite")
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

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

        file_id = local(graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, str(path)), integer(1)], library_id=6))
        scratch = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        root = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        leaf = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        output = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        right = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        updated_root = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        workspace = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        cache_handle = local(graph.call(1, [file_id(), integer(1), integer(123), scratch()],
                                        library_id=11, manifest=self.all_manifests["static"]["cache"]))
        graph.entry(graph.call(5, [cache_handle(), integer(1), integer(1), scratch(), integer(0), integer(0),
                                   integer(25), integer(4), root(), leaf(), output(), right(), updated_root(),
                                   workspace()],
                               library_id=16, manifest=self.staging_manifests["static"]))
        base_id = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base_id + 5, base_id + 11))
            edges.extend((base_id + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"staging-consumer-{linkage}", cc=base.CC, ar=base.AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.staging_manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "2\n"), result.stderr)
                self.assertEqual(path.read_bytes(), original)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (
            ("page", ()),
            ("cache", ("page",)),
            ("records", ("page",)),
            ("map", ("records",)),
            ("routing", ("page",)),
            ("reader", ("cache", "map", "routing")),
            ("staging", ("reader",)),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-windows", cc=base.MINGW, ar=base.MINGW_AR,
                output_root=self.root / "windows-build", linkage="shared",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
