import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_shared_splits import build as generate
from scripts.generate_shared_overflow import build as generate_overflow
from scripts.generate_value_envelope import HEADER as VALUE_HEADER
import tests.test_multi_tree as multi
import tests.test_two_level as base
from tests.test_page_io import Value, value


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class SharedSplitsTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = multi.MultiTreeTests.open_chain
    close_chain = multi.MultiTreeTests.close_chain
    open_journal = multi.MultiTreeTests.open_journal

    @classmethod
    def setUpClass(cls):
        multi.MultiTreeTests.setUpClass.__func__(cls)
        import_source(26, cls.root / "bitmap-staging.sqlite")
        import_source(50, cls.root / "shared-splits.sqlite")
        import_source(54, cls.root / "shared-overflow.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, _, staging = build_library(
                cls.root / "bitmap-staging.sqlite", f"shared-bitmap-staging-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], cls.write_manifests[linkage],
                           cls.bitmap_manifests[linkage]])
            _, _, artifact, _ = build_library(
                cls.root / "shared-splits.sqlite", f"shared-splits-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["map"], manifests["routing"],
                           cls.write_manifests[linkage], cls.envelope_manifests[linkage], staging,
                           cls.multi_tree_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            _, _, overflow_artifact, _ = build_library(
                cls.root / "shared-overflow.sqlite", f"shared-overflow-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                           cls.overflow_manifests[linkage], cls.envelope_manifests[linkage], staging,
                           cls.multi_tree_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            if linkage == "shared":
                cls.loaded[50] = ctypes.CDLL(str(artifact))
                cls.loaded[54] = ctypes.CDLL(str(overflow_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_merge_shared_leaves_reclaims_right_page(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 8), (0, 0))
        for page_id in (7, 8, 9):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        pages = [self.contents(directory), self.contents(bitmap)]
        for table in (1, 2):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages.extend((self.contents(root), self.contents(leaf)))
        pages[0] = self.contents(directory)
        pages.extend((bytes(PAGE_SIZE), bytes(PAGE_SIZE), bytes(PAGE_SIZE)))
        database, cache = self.open_chain("shared-merge", pages)
        _, write_set = self.call(18, 1, cache, 8)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(10), self.buffer())
        left, right, merged, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership)
        source, envelope = self.buffer(2100), self.buffer(VALUE_HEADER + 2100)
        self.write(source, b"x" * 2100)
        for key, expected in ((1, 0), (2, 7)):
            self.assertEqual(self.call(50, 2, *common, 1, key, source, 0, 2100,
                                       *work_buffers, left, right, merged, envelope,
                                       work, page, indexes, images), (0, expected))
        large, large_envelope = self.buffer(5000), self.buffer(VALUE_HEADER)
        self.write(large, b"z" * 5000)
        self.assertGreater(self.call(54, 1, *common, 2, 1, large, 0, 5000, *work_buffers,
                                     merged, large_envelope, work, page, indexes, images)[1], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        merge_args = (*common, 1, 1, root, leaf, right, overflow, ownership, merged, work)
        self.assertNotEqual(self.call(50, 3, *merge_args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(50, 4, *merge_args), (0, 0))
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertNotEqual(self.call(45, 3, *common, 1, 1, *work_buffers, work)[1], 0)
        self.assertEqual(self.call(50, 4, *merge_args), (0, 7))
        self.assertEqual(self.call(50, 1, *common, 1, 3, source, 0, 2100, 2,
                                   *work_buffers, left, right, merged, envelope,
                                   work, page, indexes, images), (0, 7))
        self.assertNotEqual(self.call(45, 3, *common, 1, 3, *work_buffers, work)[1], 0)
        left_neighbor_args = (*common, 1, 3, root, leaf, right, overflow, ownership, merged, work)
        self.assertEqual(self.call(50, 4, *left_neighbor_args), (0, 7))
        self.assertEqual(self.call(45, 1, *common, *work_buffers, work), (0, 2))
        self.assertEqual(self.call(25, 2, work), (0, 1))
        inline_output = self.buffer(2100)
        self.assertEqual(self.call(45, 8, *common, 1, 2, *work_buffers, work, inline_output, 0), (0, 2100))
        self.assertEqual(self.contents(inline_output, 2100), b"x" * 2100)
        output = self.buffer(5000)
        self.assertEqual(self.call(45, 8, *common, 2, 1, *work_buffers, work, output, 0), (0, 5000))
        self.assertEqual(self.contents(output, 5000), b"z" * 5000)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(50, 3, *merge_args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(50, 4, *merge_args), (0, 0))
        self.assertEqual(self.contents(write_set, len(before)), before)
        journal = self.open_journal("shared-merge-temp")
        commit = self.loaded[45].gubid_lib_45_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        staged = self.call(18, 3, write_set)[1]
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 5002, scratch, self.buffer(8 * staged),
                       self.buffer(PAGE_SIZE * staged), directory, roots, root, leaf, overflow, ownership, work,
                       value(str(self.root).encode()), value(b"shared-merge"),
                       value(b"shared-merge-temp"), value(b"shared-merge-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, staged)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if error:
            return
        handle = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / "shared-merge").encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 8)
        common = (write_set, directory, roots)
        self.assertEqual(self.call(45, 1, *common, *work_buffers, work), (0, 2))
        self.assertEqual(self.call(25, 2, work), (0, 1))
        self.assertEqual(self.call(45, 8, *common, 2, 1, *work_buffers, work, output, 0), (0, 5000))
        self.assertEqual(self.contents(output, 5000), b"z" * 5000)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_splits_allocate_across_shared_trees_atomically(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/shared-splits.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 7), (0, 0))
        for page_id in (7, 8):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        pages = [self.contents(directory), self.contents(bitmap)]
        for table in (1, 2):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages.extend((self.contents(root), self.contents(leaf)))
        pages[0] = self.contents(directory)
        pages.extend((bytes(PAGE_SIZE), bytes(PAGE_SIZE)))
        database, cache = self.open_chain("shared-splits", pages)
        _, write_set = self.call(18, 1, cache, 7)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(9), self.buffer())
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        source = self.buffer(1)
        self.write(source, b"x")
        for table in (1, 2):
            for key in (2, 4, 6, 8):
                self.assertNotEqual(self.call(45, 2, *common, table, key, source, 0, 1,
                                              *work_buffers, scratch)[1], 0)
        left, right, envelope, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(VALUE_HEADER + 1), self.buffer(),
            self.buffer(16), self.buffer(2 * PAGE_SIZE))

        def split(table, key, pivot):
            return self.call(50, 1, *common, table, key, source, 0, 1, pivot,
                             root, leaf, overflow, ownership, left, right, scratch, envelope,
                             work, page, indexes, images)

        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(split(1, 7, 0)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(split(1, 7, 4), (0, 7))
        self.assertEqual(split(2, 3, 4), (0, 8))
        self.assertEqual(self.call(45, 1, *common, *work_buffers), (0, 10))
        for table, keys in ((1, (2, 4, 6, 7, 8)), (2, (2, 3, 4, 6, 8))):
            for key in keys:
                self.assertEqual(self.call(45, 6, *common, table, key, *work_buffers), (0, 1))
                output = self.buffer(1)
                self.assertEqual(self.call(45, 8, *common, table, key, *work_buffers, output, 0), (0, 1))
                self.assertEqual(self.contents(output, 1), b"x")
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertEqual(split(1, 1, 1), (0, 0))
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(45, 1, *common, *work_buffers), (0, 10))
        _, limited = self.call(18, 1, cache, 2)
        self.assertNotEqual(self.call(45, 2, limited, directory, roots, 1, 2, source, 0, 1,
                                      *work_buffers, scratch)[1], 0)
        before = self.contents(limited, self.call(6, 11, limited)[1])
        self.assertNotEqual(self.call(50, 1, limited, directory, roots, 1, 3, source, 0, 1, 4,
                                      root, leaf, overflow, ownership, left, right, scratch, envelope,
                                      work, page, indexes, images)[0], 0)
        self.assertEqual(self.contents(limited, len(before)), before)
        self.assertEqual(self.call(18, 2, limited), (0, 0))
        journal = self.open_journal("shared-splits-temp")
        commit = self.loaded[45].gubid_lib_45_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 5001, scratch, self.buffer(56), self.buffer(7 * PAGE_SIZE),
                       directory, roots, root, leaf, overflow, ownership, work,
                       value(str(self.root).encode()), value(b"shared-splits"),
                       value(b"shared-splits-temp"), value(b"shared-splits-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 7)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "shared-splits").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 7)
            self.assertEqual(self.call(45, 1, write_set, directory, roots, *work_buffers), (0, 10))
            for table, key in ((1, 7), (2, 3)):
                self.assertEqual(self.call(45, 6, write_set, directory, roots, table, key,
                                           *work_buffers), (0, 1))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_automatic_inline_put_and_split(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 5), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain("shared-auto-split",
                                          [self.contents(directory), self.contents(bitmap),
                                           self.contents(root), self.contents(leaf), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 4)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        left, right, scratch, source, envelope, page, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(1200), self.buffer(VALUE_HEADER + 1200),
            self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        self.write(source, b"x" * 1200)

        def put(key):
            return self.call(50, 2, write_set, directory, roots, 1, key, source, 0, 1200,
                             root, leaf, overflow, ownership, left, right, scratch, envelope,
                             work, page, indexes, images)

        for key in (1, 2, 3):
            self.assertEqual(put(key), (0, 0))
        self.assertEqual(put(4), (0, 5))
        self.assertEqual(put(5), (0, 0))
        self.write(source, b"y" * 1200)
        self.assertEqual(put(2), (0, 0))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertEqual(put(6), (0, -1))
        self.assertEqual(self.contents(write_set, len(before)), before)
        work_buffers = (root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 1, write_set, directory, roots, *work_buffers), (0, 5))
        for key in range(1, 6):
            output = self.buffer(1200)
            self.assertEqual(self.call(45, 8, write_set, directory, roots, 1, key,
                                       *work_buffers, output, 0), (0, 1200))
            self.assertEqual(self.contents(output, 1200), (b"y" if key == 2 else b"x") * 1200)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_multi_page_overflow_preserves_shared_ownership(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/shared-overflow.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_overflow())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 8), (0, 0))
        for page_id in (7, 8, 9):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        pages = [None] * 9
        pages[1] = self.contents(bitmap)
        for table in (1, 2):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        pages[6:] = [bytes(PAGE_SIZE)] * 3
        database, cache = self.open_chain("shared-overflow", pages)
        _, write_set = self.call(18, 1, cache, 6)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(10), self.buffer())
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        source = self.buffer(5000)
        data = bytes(range(250)) * 20
        self.write(source, data)
        self.assertNotEqual(self.call(45, 2, *common, 2, 1, source, 0, 1,
                                      *work_buffers, scratch)[1], 0)
        envelope, page, indexes, images = (
            self.buffer(VALUE_HEADER), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))

        def put(table, key):
            return self.call(54, 1, *common, table, key, source, 0, 5000,
                             root, leaf, overflow, ownership, scratch, envelope, work, page, indexes, images)

        self.assertEqual(put(1, 1), (0, 8))
        self.assertEqual(self.call(45, 1, *common, *work_buffers), (0, 2))
        output = self.buffer(5000)
        self.assertEqual(self.call(45, 8, *common, 1, 1, *work_buffers, output, 0), (0, 5000))
        self.assertEqual(self.contents(output, 5000), data)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(put(1, 1)[0], 0)
        self.assertEqual(put(2, 2), (0, 0))
        self.assertEqual(self.contents(write_set, len(before)), before)
        replacement = self.buffer(5000)
        self.write(replacement, data[::-1])
        self.assertEqual(self.call(54, 3, *common, 1, 1, replacement, 0, 5000,
                                   root, leaf, overflow, ownership, scratch, envelope, work, page, indexes, images),
                         (0, 8))
        self.assertEqual(self.call(45, 8, *common, 1, 1, *work_buffers, output, 0), (0, 5000))
        self.assertEqual(self.contents(output, 5000), data[::-1])
        oversized = self.buffer(15000)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertEqual(self.call(54, 3, *common, 1, 1, oversized, 0, 15000,
                                   root, leaf, overflow, ownership, scratch, envelope, work, page, indexes, images),
                         (0, 0))
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(54, 3, *common, 1, 1, source, 0, 5000,
                                   root, leaf, overflow, ownership, scratch, envelope, work, page, indexes, images),
                         (0, 8))
        journal = self.open_journal("shared-overflow-temp")
        commit = self.loaded[45].gubid_lib_45_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 5401, scratch, self.buffer(40), self.buffer(5 * PAGE_SIZE),
                       directory, roots, root, leaf, overflow, ownership, work,
                       value(str(self.root).encode()), value(b"shared-overflow"),
                       value(b"shared-overflow-temp"), value(b"shared-overflow-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 5)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "shared-overflow").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 6)
            self.assertEqual(self.call(45, 8, write_set, directory, roots, 1, 1,
                                       *work_buffers, output, 0), (0, 5000))
            self.assertEqual(self.contents(output, 5000), data)
            self.assertEqual(self.call(54, 4, write_set, directory, roots, 1, 1, source, 0, 1,
                                       root, leaf, overflow, ownership, scratch, work), (0, 2))
            self.assertEqual(self.call(45, 1, write_set, directory, roots, *work_buffers), (0, 2))
            self.assertEqual(self.call(25, 2, work), (0, 3))
            self.assertEqual(self.call(54, 1, write_set, directory, roots, 1, 1, source, 0, 5000,
                                       root, leaf, overflow, ownership, scratch, envelope, work,
                                       page, indexes, images), (0, 8))
            self.assertEqual(self.call(54, 2, write_set, directory, roots, 1, 1, root, leaf, overflow,
                                       ownership, work), (0, 2))
            self.assertEqual(self.call(45, 1, write_set, directory, roots, *work_buffers), (0, 1))
            self.assertEqual(self.call(25, 2, work), (0, 3))
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            self.assertNotEqual(self.call(54, 2, write_set, directory, roots, 1, 1, root, leaf, overflow,
                                          ownership, work)[0], 0)
            self.assertEqual(self.contents(write_set, len(before)), before)
            self.assertEqual(self.call(54, 1, write_set, directory, roots, 1, 1, source, 0, 5000,
                                       root, leaf, overflow, ownership, scratch, envelope, work,
                                       page, indexes, images), (0, 8))
            self.assertEqual(self.call(45, 8, write_set, directory, roots, 1, 1, *work_buffers, output, 0),
                             (0, 5000))
            self.assertEqual(self.contents(output, 5000), data)
            self.assertEqual(self.call(54, 2, write_set, directory, roots, 1, 1, root, leaf, overflow,
                                       ownership, work), (0, 2))
            journal = self.open_journal("shared-overflow-temp-2")
            self.assertEqual(commit(write_set, journal, 5402, scratch, self.buffer(16),
                                    self.buffer(2 * PAGE_SIZE), directory, roots, root, leaf, overflow,
                                    ownership, work, value(str(self.root).encode()), value(b"shared-overflow"),
                                    value(b"shared-overflow-temp-2"), value(b"shared-overflow-journal-2"),
                                    ctypes.byref(result)), 0)
            self.assertEqual(result.value, 2)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.close_chain(database, cache)
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "shared-overflow").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 6)
            self.assertEqual(self.call(45, 1, write_set, directory, roots, *work_buffers), (0, 1))
            self.assertEqual(self.call(25, 2, work), (0, 3))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
