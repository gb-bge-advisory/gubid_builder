import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.native_bitmap_directory import read_bitmap_directory
from gubid.native_catalog import NativeCatalogRuntime
from gubid.stdlib import import_source
from scripts.generate_bitmap_directory_page import CAPACITY, HEADER, build as generate
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
import tests.test_bitmap_range_sequence as sequence
import tests.test_bitmap_range_verifier as verifier
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapDirectoryPageTests(unittest.TestCase):
    buffer = sequence.BitmapRangeSequenceTests.buffer
    call = sequence.BitmapRangeSequenceTests.call
    contents = sequence.BitmapRangeSequenceTests.contents
    write = sequence.BitmapRangeSequenceTests.write
    work = sequence.BitmapRangeSequenceTests.work
    database = verifier.BitmapRangeVerifierTests.database
    read_locked = base.TwoLevelTests.read_locked
    tearDown = sequence.BitmapRangeSequenceTests.tearDown

    @classmethod
    def setUpClass(cls):
        sequence.BitmapRangeSequenceTests.setUpClass.__func__(cls)
        import_source(69, cls.root / "bitmap-directory-page.sqlite")
        import_source(18, cls.root / "write-set.sqlite")
        for linkage in ("static", "shared"):
            directory = cls.root / "build" / "compiled-data"
            dependencies = [cls.all_manifests[linkage]["page"], cls.sequence_manifests[linkage]]
            _, _, artifact, _ = build_library(
                cls.root / "bitmap-directory-page.sqlite", f"bitmap-directory-page-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=dependencies + [directory / f"sequence-{name}-{linkage}.library.json"
                                          for name in ("vector", "bitmap", "descriptor")])
            if linkage == "shared":
                cls.loaded[69] = ctypes.CDLL(str(artifact))
                _, _, artifact, _ = build_library(
                    cls.root / "write-set.sqlite", "bitmap-directory-write-set-shared",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage="shared",
                    libraries=[cls.all_manifests["shared"]["cache"], cls.all_manifests["shared"]["journal"]])
                cls.loaded[18] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        sequence.BitmapRangeSequenceTests.tearDownClass.__func__(cls)

    def test_roundtrip_and_local_order(self):
        records = [(2, 4, 6), (6, 4, 3)]
        source, scratch, ids = self.work(records)
        page = self.buffer()
        original = self.contents(source, len(records) * SIZE)
        self.assertEqual(self.call(69, 1, page, source, scratch, ids, 12), (0, 2))
        self.assertEqual(self.call(69, 3, page), (0, 2))
        saved = self.contents(page, PAGE_SIZE)
        output, output_scratch, output_ids = self.work([(2, 1, 2)] * 2)
        self.assertEqual(self.call(69, 2, page, output, output_scratch, output_ids), (0, 12))
        self.assertEqual(self.contents(output, len(original)), original)
        self.assertEqual(self.contents(page, PAGE_SIZE), saved)
        self.assertEqual(self.call(69, 1, page, source, scratch, ids, 0), (0, 2))
        self.assertEqual(self.call(69, 2, page, output, output_scratch, output_ids), (0, 0))
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/bitmap-directory-page.json").read_text()),
                         generate())

    def test_capacity_and_failed_encoding_preserve_page(self):
        records = [(2 + i, 1, 2 + i) for i in range(CAPACITY)]
        source, scratch, ids = self.work(records)
        page = self.buffer()
        self.assertEqual(self.call(69, 1, page, source, scratch, ids, MAX_PAGES - 1), (0, CAPACITY))
        self.assertEqual(self.call(69, 3, page), (0, CAPACITY))
        saved = self.contents(page, PAGE_SIZE)
        too_many, too_scratch, too_ids = self.work(records + [(2 + CAPACITY, 1, 2 + CAPACITY)])
        for args in ((too_many, too_scratch, too_ids, 0), (source, scratch, ids, 1),
                     (source, scratch, ids, MAX_PAGES), (source, scratch, ids, -1)):
            self.assertNotEqual(self.call(69, 1, page, *args)[0], 0)
            self.assertEqual(self.contents(page, PAGE_SIZE), saved)
        duplicate, duplicate_scratch, duplicate_ids = self.work([(2, 2, 2), (3, 1, 4)])
        self.assertNotEqual(self.call(69, 1, page, duplicate, duplicate_scratch, duplicate_ids, 0)[0], 0)
        self.assertEqual(self.contents(page, PAGE_SIZE), saved)
        empty, empty_scratch, empty_ids = self.work([])
        self.assertNotEqual(self.call(69, 1, page, empty, empty_scratch, empty_ids, 0)[0], 0)
        self.assertEqual(self.contents(page, PAGE_SIZE), saved)

    def test_corruption_and_aliases(self):
        source, scratch, ids = self.work([(2, 4, 2)])
        page = self.buffer()
        self.assertEqual(self.call(69, 1, page, source, scratch, ids, 0), (0, 1))
        pristine = self.contents(page, PAGE_SIZE)
        output, work, vector = self.work([(2, 1, 2)])
        for offset, byte in ((0, 255), (8, 255), (16, 1), (24, 1),
                             (HEADER, 255), (HEADER + SIZE, 1)):
            self.write(page, pristine)
            self.assertEqual(self.call(6, 13, page, offset, byte), (0, 0))
            self.assertEqual(self.call(9, 8, page), (0, 0))
            self.assertNotEqual(self.call(69, 2, page, output, work, vector)[0], 0)
            if offset != HEADER:
                self.assertNotEqual(self.call(69, 3, page)[0], 0)
            else:
                self.assertEqual(self.call(69, 3, page), (0, 1))
        self.write(page, pristine)
        self.assertEqual(self.call(6, 13, page, HEADER, 0), (0, 0))
        self.assertNotEqual(self.call(69, 2, page, output, work, vector)[0], 0)
        self.write(page, pristine)
        for a, b, d in ((page, page, work), (page, output, page), (page, output, output)):
            self.assertNotEqual(self.call(69, 2, a, b, d, vector)[0], 0)
        self.assertNotEqual(self.call(69, 2, page, self.buffer(0), work, vector)[0], 0)
        self.assertEqual(self.contents(page, PAGE_SIZE), pristine)

    def test_local_validation_does_not_replace_global_chain_validation(self):
        decoded = []
        for records, next_page in (([(2, 4, 6)], 8), ([(6, 4, 6)], 0)):
            source, scratch, ids = self.work(records)
            page = self.buffer()
            self.assertEqual(self.call(69, 1, page, source, scratch, ids, next_page), (0, 1))
            output, work, vector = self.work([(2, 1, 2)])
            self.assertEqual(self.call(69, 2, page, output, work, vector), (0, next_page))
            decoded.append(self.contents(output, SIZE))
        combined, scratch, ids = self.work([(2, 1, 2), (3, 1, 3)])
        self.write(combined, b"".join(decoded))
        self.assertNotEqual(self.call(61, 1, combined, scratch, ids)[0], 0)

    def test_bounded_staged_chain_reader(self):
        _, before, file_id, cache = self.database(10, [(2, 4, 6), (6, 4, 3)])
        page = self.buffer()
        source, scratch, ids = self.work([(2, 4, 6)])
        self.assertEqual(self.call(69, 1, page, source, scratch, ids, 5), (0, 1))
        self.assertEqual(self.call(9, 6, file_id, 4, page), (0, 0))
        before = self.read_locked(file_id)
        self.assertEqual(self.call(11, 4, cache, page), (0, 0))
        _, write_set = self.call(18, 1, cache, 2)

        def stage(page_id, records, next_page):
            source, scratch, ids = self.work(records)
            self.assertEqual(self.call(69, 1, page, source, scratch, ids, next_page), (0, len(records)))
            self.assertEqual(self.call(18, 5, write_set, page_id, page)[0], 0)
            return self.contents(source, len(records) * SIZE)

        expected = self.contents(source, SIZE) + stage(5, [(6, 4, 3)], 0)
        runtime = NativeCatalogRuntime({**self.loaded, **self.runtimes})
        self.assertEqual(read_bitmap_directory(runtime, write_set, 4, max_pages=2, max_ranges=2),
                         (expected, (4, 5)))
        for kwargs in ({"max_pages": 1, "max_ranges": 2}, {"max_pages": 2, "max_ranges": 1},
                       {"max_pages": 0, "max_ranges": 2}, {"max_pages": True, "max_ranges": 2}):
            with self.assertRaises(ValueError):
                read_bitmap_directory(runtime, write_set, 4, **kwargs)
        stage(5, [(6, 4, 3)], 4)
        with self.assertRaisesRegex(ValueError, "cycle"):
            read_bitmap_directory(runtime, write_set, 4, max_pages=3, max_ranges=3)
        stage(5, [(6, 4, 3)], 10)
        with self.assertRaisesRegex(ValueError, "outside"):
            read_bitmap_directory(runtime, write_set, 4, max_pages=3, max_ranges=3)
        stage(5, [(6, 4, 6)], 0)
        saved = self.contents(write_set, self.call(6, 11, write_set)[1])
        with self.assertRaises(ValueError):
            read_bitmap_directory(runtime, write_set, 4, max_pages=2, max_ranges=2)
        self.assertEqual(self.contents(write_set, len(saved)), saved)
        self.assertEqual(self.read_locked(file_id), before)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            manifests = {}
            for name, dependencies in (
                ("page", ()), ("vector", ()), ("bitmap", ("page",)),
                ("descriptor", ("page", "bitmap")),
                ("sequence", ("vector", "page", "bitmap", "descriptor")),
                ("bitmap-directory-page", ("page", "vector", "bitmap", "descriptor", "sequence")),
            ):
                _, _, artifact, manifests[name] = build_library(
                    self.root / f"{name}.sqlite", f"bitmap-directory-{name}-windows-{linkage}",
                    cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                    linkage=linkage, libraries=[manifests[item] for item in dependencies])
            self.assertTrue(artifact.exists())
