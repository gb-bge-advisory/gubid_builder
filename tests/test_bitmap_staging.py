import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_staging import build as generate
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_io import Value, value
import tests.test_allocation_bitmap as bitmap_tests
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapStagingTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    write = base.TwoLevelTests.write
    tearDown = base.TwoLevelTests.tearDown
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        bitmap_tests.AllocationBitmapTests.setUpClass.__func__(cls)
        import_source(18, cls.root / "bitmap-write-set.sqlite")
        import_source(26, cls.root / "bitmap-staging.sqlite")
        cls.staging_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, write_artifact, write_manifest = build_library(
                cls.root / "bitmap-write-set.sqlite", f"bitmap-write-set-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["cache"], manifests["journal"]])
            _, _, artifact, manifest = build_library(
                cls.root / "bitmap-staging.sqlite", f"bitmap-staging-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], write_manifest,
                           cls.bitmap_manifests[linkage]])
            cls.staging_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[18] = ctypes.CDLL(str(write_artifact))
                cls.loaded[26] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def bitmap_database(self, name, bitmap_id=2, base_id=2, count=3, free=(3,)):
        bitmap = self.buffer()
        self.assertEqual(self.call(25, 1, bitmap, base_id, count), (0, 0))
        for page_id in free:
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        pages = [bytes([page_id]) * PAGE_SIZE for page_id in range(1, 5)]
        pages[bitmap_id - 1] = self.contents(bitmap)
        return self.open_chain(name, pages)

    def work_buffers(self):
        return self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE)

    def test_stages_allocations_and_releases_atomically(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/bitmap-staging.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.staging_manifests["shared"].read_text())["exports"], [1, 2])
        database, cache = self.bitmap_database("bitmap-staging")
        _, write_set = self.call(18, 1, cache, 1)
        image, bitmap, target, indexes, images = self.work_buffers()
        self.assertEqual(self.call(6, 14, image, 0, PAGE_SIZE, 77), (0, 0))
        size = self.call(6, 11, write_set)[1]
        original = self.contents(write_set, size)
        self.assertEqual(self.call(26, 1, write_set, 2, image, bitmap, target, indexes, images)[0], 16)
        self.assertEqual(self.contents(write_set, size), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(26, 1, write_set, 2, image, bitmap, target, indexes, images), (0, 3))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 2, bitmap), (0, 1))
        self.assertEqual(self.call(25, 5, bitmap, 3), (0, 0))
        self.assertEqual(self.call(18, 4, write_set, 3, target), (0, 1))
        self.assertEqual(self.contents(target), bytes([77]) * PAGE_SIZE)
        self.assertEqual(self.call(26, 1, write_set, 2, image, bitmap, target, indexes, images), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_rejects_unsafe_ranges_and_staged_targets(self):
        for name, bitmap_id, base_id, count, free, expected in (
            ("bitmap-staged-target", 2, 2, 3, (3,), "staged"),
            ("bitmap-self-free", 2, 2, 3, (2,), "self"),
            ("bitmap-later-self-free", 4, 2, 3, (2, 4), "self"),
            ("bitmap-bad-range", 2, 3, 3, (3,), "range"),
        ):
            with self.subTest(name=name):
                database, cache = self.bitmap_database(name, bitmap_id, base_id, count, free)
                _, write_set = self.call(18, 1, cache, 3)
                image, bitmap, target, indexes, images = self.work_buffers()
                if expected == "staged":
                    self.assertEqual(self.call(18, 5, write_set, 3, image), (0, 1))
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertNotEqual(self.call(26, 1, write_set, bitmap_id, image, bitmap, target, indexes, images)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertNotEqual(self.call(26, 1, write_set, bitmap_id, image, bitmap, target, indexes, target)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertNotEqual(self.call(26, 2, write_set, bitmap_id, bitmap_id, bitmap)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_reverse_page_order_and_journaled_reopen(self):
        name = "bitmap-reopen"
        database, cache = self.bitmap_database(name, bitmap_id=4, base_id=2, count=3, free=(2,))
        _, write_set = self.call(18, 1, cache, 2)
        image, bitmap, target, indexes, images = self.work_buffers()
        self.assertEqual(self.call(6, 14, image, 0, PAGE_SIZE, 93), (0, 0))
        self.assertEqual(self.call(26, 1, write_set, 4, image, bitmap, target, indexes, images), (0, 2))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[18].gubid_lib_18_fn_7
        commit.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2601, self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE),
                       value(str(self.root).encode()), value(name.encode()), value(f"{name}-temp".encode()),
                       value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, self.buffer())
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(18, 4, write_set, 2, target), (0, 0))
            self.assertEqual(self.contents(target), bytes([93]) * PAGE_SIZE)
            self.assertEqual(self.call(18, 4, write_set, 4, bitmap), (0, 0))
            self.assertEqual(self.call(25, 5, bitmap, 2), (0, 0))
            self.assertEqual(self.call(26, 2, write_set, 4, 2, bitmap), (0, 1))
            self.assertEqual(self.call(18, 4, write_set, 4, bitmap), (0, 1))
            self.assertEqual(self.call(25, 5, bitmap, 2), (0, 1))
            self.assertEqual(self.call(26, 2, write_set, 4, 2, bitmap)[0], 16)
            journal = self.open_journal(f"{name}-release-temp")
            error = commit(write_set, journal, 2602, self.buffer(), self.buffer(8), self.buffer(PAGE_SIZE),
                           value(str(self.root).encode()), value(name.encode()),
                           value(f"{name}-release-temp".encode()), value(f"{name}-journal".encode()),
                           ctypes.byref(result))
            self.assertEqual(error, 0)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            _, write_set = self.call(18, 1, cache, 2)
            self.assertEqual(self.call(26, 1, write_set, 4, image, bitmap, target, indexes, images), (0, 2))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        output = self.root / "windows-build"
        manifests = {}
        for name, source, dependencies in (
            ("page", "page.sqlite", ()), ("journal", "journal.sqlite", ("page",)),
            ("cache", "cache.sqlite", ("page",)), ("write", "bitmap-write-set.sqlite", ("cache", "journal")),
            ("bitmap", "allocation-bitmap.sqlite", ("page",)),
            ("staging", "bitmap-staging.sqlite", ("page", "cache", "write", "bitmap")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / source, f"bitmap-{name}-windows", cc=base.MINGW, ar=base.MINGW_AR,
                output_root=output, linkage="static", libraries=[manifests[key] for key in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
