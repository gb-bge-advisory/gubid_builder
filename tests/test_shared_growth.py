import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_allocation_bitmap import CAPACITY
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_shared_growth import build as generate
from tests.test_page_io import Value, value
import tests.test_multi_tree as multi
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class SharedGrowthTests(unittest.TestCase):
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
        import_source(52, cls.root / "shared-growth.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, artifact, _ = build_library(
                cls.root / "shared-growth.sqlite", f"shared-growth-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], cls.write_manifests[linkage],
                           cls.bitmap_manifests[linkage], cls.root_directory_manifests[linkage],
                           cls.directory_tree_manifests[linkage]])
            if linkage == "shared":
                cls.loaded[52] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_journal_growth_preserves_shared_staged_values(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/shared-growth.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain("shared-growth", [
            self.contents(directory), self.contents(bitmap), self.contents(root), self.contents(leaf)])
        _, write_set = self.call(18, 1, cache, 3)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer())
        source = self.buffer(1)
        self.write(source, b"x")
        self.assertNotEqual(self.call(45, 2, write_set, directory, roots, 1, 1, source, 0, 1,
                                      root, leaf, overflow, ownership, work, scratch)[1], 0)
        journal = self.open_journal("shared-growth-temp")
        grow = self.loaded[52].gubid_lib_52_fn_1
        grow.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        grow.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 5201, 8, scratch, self.buffer(24), self.buffer(6 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work,
                      value(str(self.root).encode()), value(b"shared-growth"),
                      value(b"shared-growth-temp"), value(b"shared-growth-journal"))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        wrong_size = parameters[:6] + (self.buffer(5 * PAGE_SIZE),) + parameters[7:]
        self.assertNotEqual(grow(*wrong_size, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        too_large = parameters[:3] + (CAPACITY + 3,) + parameters[4:]
        self.assertNotEqual(grow(*too_large, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        _, limited = self.call(18, 1, cache, 1)
        self.assertNotEqual(self.call(45, 2, limited, directory, roots, 1, 1, source, 0, 1,
                                      root, leaf, overflow, ownership, work, scratch)[1], 0)
        limited_before = self.contents(limited, self.call(6, 11, limited)[1])
        self.assertNotEqual(grow(limited, *parameters[1:], ctypes.byref(result)), 0)
        self.assertEqual(self.contents(limited, len(limited_before)), limited_before)
        self.assertEqual(self.call(18, 3, limited), (0, 1))
        self.assertEqual(self.call(18, 2, limited), (0, 0))
        self.assertEqual((self.root / "shared-growth-temp").stat().st_size, 0)
        error = grow(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 3)
            self.assertNotEqual(self.call(18, 3, write_set)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if error:
            return
        handle = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / "shared-growth").encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 3)
        ownership = self.buffer(8)
        self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow, ownership, work),
                         (0, 1))
        self.assertEqual(self.call(25, 2, work), (0, 3))
        self.assertEqual(self.call(45, 6, write_set, directory, roots, 1, 1,
                                   root, leaf, overflow, ownership, work), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 2, work), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, work), (0, 1))
        journal = self.open_journal("shared-growth-temp-2")
        parameters = (write_set, journal, 5202, 10, scratch, self.buffer(16), self.buffer(4 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work,
                      value(str(self.root).encode()), value(b"shared-growth"),
                      value(b"shared-growth-temp-2"), value(b"shared-growth-journal-2"))
        self.assertEqual(grow(*parameters, ctypes.byref(result)), 0)
        self.assertEqual(result.value, 2)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / "shared-growth").encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow,
                                   self.buffer(10), work), (0, 1))
        self.assertEqual(self.call(25, 2, work), (0, 5))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_journal_shrink_rejects_nonfree_or_staged_tail(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 6), (0, 0))
        for page_id in (5, 6, 7):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain("shared-shrink", [
            self.contents(directory), self.contents(bitmap), self.contents(root), self.contents(leaf),
            bytes(PAGE_SIZE), bytes(PAGE_SIZE), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 4)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(), self.buffer(8), self.buffer())
        source = self.buffer(1)
        self.write(source, b"x")
        self.assertNotEqual(self.call(45, 2, write_set, directory, roots, 1, 1, source, 0, 1,
                                      root, leaf, overflow, ownership, work, scratch)[1], 0)
        journal = self.open_journal("shared-shrink-temp")
        shrink = self.loaded[52].gubid_lib_52_fn_2
        shrink.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        shrink.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 5203, 6, scratch, self.buffer(40), self.buffer(3 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work,
                      value(str(self.root).encode()), value(b"shared-shrink"),
                      value(b"shared-shrink-temp"), value(b"shared-shrink-journal"))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        allocated_tail = parameters[:3] + (4, scratch, self.buffer(56)) + parameters[6:]
        self.assertNotEqual(shrink(*allocated_tail, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        wrong_size = parameters[:5] + (self.buffer(32),) + parameters[6:]
        self.assertNotEqual(shrink(*wrong_size, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        _, staged = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(18, 5, staged, 7, self.buffer()), (0, 1))
        staged_before = self.contents(staged, self.call(6, 11, staged)[1])
        staged_parameters = (staged, *parameters[1:5], self.buffer(40), self.buffer(3 * PAGE_SIZE),
                             *parameters[7:])
        self.assertNotEqual(shrink(*staged_parameters, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(staged, len(staged_before)), staged_before)
        self.assertEqual(self.call(18, 2, staged), (0, 0))
        self.assertEqual((self.root / "shared-shrink-temp").stat().st_size, 0)
        error = shrink(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 2)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if error:
            return
        handle = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / "shared-shrink").encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(11, 6, cache), (0, 6))
        self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow,
                                   self.buffer(6), work), (0, 1))
        self.assertEqual(self.call(25, 2, work), (0, 1))
        self.assertEqual(self.call(45, 6, write_set, directory, roots, 1, 1,
                                   root, leaf, overflow, self.buffer(6), work), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
