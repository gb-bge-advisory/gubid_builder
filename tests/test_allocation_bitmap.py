import ctypes
import json
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_allocation_bitmap import CAPACITY, build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class AllocationBitmapTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(25, cls.root / "allocation-bitmap.sqlite")
        cls.bitmap_manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "allocation-bitmap.sqlite", f"allocation-bitmap-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            cls.bitmap_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[25] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_allocation_and_boundaries(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/allocation-bitmap.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.bitmap_manifests["shared"].read_text())["exports"], list(range(1, 10)))
        page = self.buffer()
        self.assertEqual(self.call(25, 7), (0, CAPACITY))
        self.assertEqual(self.call(25, 1, page, 10, 10), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, 0))
        for page_id in (19, 10, 17):
            self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
            self.assertEqual(self.call(25, 5, page, page_id), (0, 1))
        self.assertEqual(self.call(25, 2, page), (0, 3))
        self.assertEqual(self.call(25, 3, page, 17), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, 10))
        self.assertEqual(self.call(25, 6, page), (0, 19))
        self.assertEqual(self.call(25, 6, page), (0, 0))
        before = self.contents(page)
        for operation, page_id in ((3, 10), (4, 9), (4, 20)):
            self.assertNotEqual(self.call(25, operation, page, page_id)[0], 0)
            self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(25, 4, page, 17), (0, 0))
        before = self.contents(page)
        self.assertNotEqual(self.call(25, 4, page, 17)[0], 0)
        self.assertEqual(self.contents(page), before)
        for first, count in ((1, 1), (2, 0), (2, CAPACITY + 1), (MAX_PAGES - 1, 2)):
            self.assertNotEqual(self.call(25, 1, page, first, count)[0], 0)
            self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(25, 1, page, MAX_PAGES - 1, 1), (0, 0))
        self.assertEqual(self.call(25, 4, page, MAX_PAGES - 1), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, MAX_PAGES - 1))
        self.assertEqual(self.call(25, 1, page, 2, CAPACITY), (0, 0))
        self.assertEqual(self.call(25, 4, page, CAPACITY + 1), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, CAPACITY + 1))

    def test_corruption_and_padding_are_rejected(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 2, 9), (0, 0))
        self.assertEqual(self.call(6, 13, page, 32, 0), (0, 0))
        self.assertEqual(self.call(25, 2, page)[0], 17)
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(25, 2, page)[0], 17)
        self.assertEqual(self.call(25, 1, page, 2, 9), (0, 0))
        self.assertEqual(self.call(6, 13, page, 33, 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(25, 2, page)[0], 17)
        self.assertEqual(self.call(25, 1, page, 2, 9), (0, 0))
        self.assertEqual(self.call(9, 15, page, 8, 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(25, 2, page)[0], 17)
        self.assertNotEqual(self.call(25, 2, self.buffer(PAGE_SIZE - 1))[0], 0)

    def test_validation_checks_all_partial_byte_patterns(self):
        page = self.buffer()
        for count in range(1, 18):
            self.assertEqual(self.call(25, 1, page, 2, count), (0, 0))
            offset = 32 + (count - 1) // 8
            managed = (count - 1) % 8 + 1
            mask = (1 << managed) - 1
            for byte in range(256):
                free = managed - (byte & mask).bit_count()
                self.assertEqual(self.call(6, 13, page, offset, byte), (0, 0))
                self.assertEqual(self.call(9, 15, page, 24, free), (0, 0))
                self.assertEqual(self.call(9, 8, page), (0, 0))
                error, result = self.call(25, 2, page)
                if byte | mask == 255:
                    self.assertEqual((error, result), (0, free), (count, byte))
                else:
                    self.assertEqual(error, 17, (count, byte))

    def test_allocate_finds_lowest_free_across_full_bytes(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 2, CAPACITY), (0, 0))
        released = (2, 9, 10, 17, 18, CAPACITY + 1)
        for page_id in reversed(released):
            self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
        for page_id in released:
            self.assertEqual(self.call(25, 6, page), (0, page_id))
        self.assertEqual(self.call(25, 6, page), (0, 0))
        self.assertEqual(self.call(25, 4, page, CAPACITY + 1), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, CAPACITY + 1))
        self.assertEqual(self.call(25, 1, page, 100, 17), (0, 0))
        self.assertEqual(self.call(25, 4, page, 116), (0, 0))
        self.assertEqual(self.call(25, 6, page), (0, 116))
        self.assertEqual(self.call(25, 6, page), (0, 0))

    def test_validation_counts_mixed_bytes_across_full_bitmap(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 2, CAPACITY), (0, 0))
        rng = random.Random(932)
        data = bytes(rng.randrange(256) for _ in range(CAPACITY // 8))
        for offset, byte in enumerate(data, 32):
            self.assertEqual(self.call(6, 13, page, offset, byte), (0, 0))
        free = sum(8 - byte.bit_count() for byte in data)
        self.assertEqual(self.call(9, 15, page, 24, free), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, free))
        self.assertEqual(self.call(9, 15, page, 24, free + 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(25, 2, page)[0], 17)

    def test_resize_preserves_range_and_requires_free_removed_pages(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 10, 7), (0, 0))
        self.assertEqual(self.call(25, 4, page, 12), (0, 0))
        self.assertEqual(self.call(25, 8, page, 11), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 1))
        for page_id in range(17, 21):
            self.assertEqual(self.call(25, 5, page, page_id), (0, 0))
        for page_id in (16, 17, 18, 19, 20):
            self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
        before = self.contents(page)
        self.assertNotEqual(self.call(25, 8, page, 5)[0], 0)
        self.assertEqual(self.contents(page), before)
        for count in (0, -1, CAPACITY + 1):
            self.assertNotEqual(self.call(25, 8, page, count)[0], 0)
            self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(25, 8, page, 6), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 1))
        self.assertEqual(self.call(25, 5, page, 12), (0, 1))
        self.assertEqual(self.call(25, 8, page, 11), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 1))
        for page_id in range(16, 21):
            self.assertEqual(self.call(25, 5, page, page_id), (0, 0))
        self.assertEqual(self.call(25, 8, page, 11), (0, 0))
        self.assertEqual(self.call(25, 1, page, MAX_PAGES - 1, 1), (0, 0))
        before = self.contents(page)
        self.assertNotEqual(self.call(25, 8, page, 2)[0], 0)
        self.assertEqual(self.contents(page), before)

    def test_shrink_checks_boundaries_before_writing(self):
        page = self.buffer()
        for old_count in (8, 9, 16, 17, 31, 32, 33, 65):
            for new_count in (1, 7, 8, 9, 15, 16, 17, 32):
                if new_count >= old_count:
                    continue
                removed = range(new_count, old_count)
                for allocated in {new_count, min(new_count + 8, old_count - 1), old_count - 1}:
                    self.assertEqual(self.call(25, 1, page, 100, old_count), (0, 0))
                    retained_free = set(range(0, new_count, 3))
                    for index in (*retained_free, *(index for index in removed if index != allocated)):
                        self.assertEqual(self.call(25, 4, page, 100 + index), (0, 0))
                    before = self.contents(page)
                    self.assertEqual(self.call(25, 8, page, new_count)[0], 16)
                    self.assertEqual(self.contents(page), before)
                    self.assertEqual(self.call(25, 4, page, 100 + allocated), (0, 0))
                    self.assertEqual(self.call(25, 8, page, new_count), (0, 0))
                    self.assertEqual(self.call(25, 2, page), (0, len(retained_free)))
                    for index in range(new_count):
                        self.assertEqual(self.call(25, 5, page, 100 + index),
                                         (0, int(index in retained_free)))
        self.assertEqual(self.call(25, 1, page, 2, 1), (0, 0))
        self.assertEqual(self.call(25, 9, page, CAPACITY), (0, 0))
        self.assertEqual(self.call(25, 8, page, 1), (0, 0))
        self.assertEqual(self.call(25, 8, page, CAPACITY), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 0))
        self.assertEqual(self.call(25, 5, page, CAPACITY + 1), (0, 0))

    def test_grow_range_with_free_pages(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 10, 7), (0, 0))
        self.assertEqual(self.call(25, 4, page, 12), (0, 0))
        self.assertEqual(self.call(25, 9, page, 18), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 12))
        for page_id in range(10, 28):
            self.assertEqual(self.call(25, 5, page, page_id), (0, int(page_id == 12 or page_id >= 17)))
        before = self.contents(page)
        for count in (0, 7, 18, CAPACITY + 1):
            self.assertNotEqual(self.call(25, 9, page, count)[0], 0)
            self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(25, 8, page, 7), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, 1))
        self.assertEqual(self.call(25, 1, page, MAX_PAGES - 1, 1), (0, 0))
        before = self.contents(page)
        self.assertNotEqual(self.call(25, 9, page, 2)[0], 0)
        self.assertEqual(self.contents(page), before)

    def test_grow_free_preserves_partial_bytes_and_padding(self):
        page = self.buffer()
        for old_count in range(1, 18):
            for new_count in (old_count + 1, 8, 9, 15, 16, 17, 31, 32, 33, 65):
                if new_count <= old_count:
                    continue
                self.assertEqual(self.call(25, 1, page, 100, old_count), (0, 0))
                old_free = set(range(100, 100 + old_count, 3))
                for page_id in old_free:
                    self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
                self.assertEqual(self.call(25, 9, page, new_count), (0, 0))
                self.assertEqual(self.call(25, 2, page), (0, len(old_free) + new_count - old_count))
                for page_id in range(100, 100 + new_count):
                    self.assertEqual(self.call(25, 5, page, page_id),
                                     (0, int(page_id in old_free or page_id >= 100 + old_count)))
        self.assertEqual(self.call(25, 1, page, 2, 1), (0, 0))
        self.assertEqual(self.call(25, 9, page, CAPACITY), (0, 0))
        self.assertEqual(self.call(25, 2, page), (0, CAPACITY - 1))
        self.assertEqual(self.call(25, 5, page, 2), (0, 0))
        self.assertEqual(self.call(25, 5, page, CAPACITY + 1), (0, 1))

    def test_randomized_page_state_matches_reference(self):
        page = self.buffer()
        self.assertEqual(self.call(25, 1, page, 100, 24), (0, 0))
        free = set()
        randomizer = random.Random(1729)
        for _ in range(60):
            page_id = randomizer.randrange(100, 124)
            if page_id in free:
                self.assertEqual(self.call(25, 3, page, page_id), (0, 0))
                free.remove(page_id)
            else:
                self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
                free.add(page_id)
            self.assertEqual(self.call(25, 2, page), (0, len(free)))
            if randomizer.randrange(4) == 0:
                expected = min(free) if free else 0
                self.assertEqual(self.call(25, 6, page), (0, expected))
                free.discard(expected)
        for page_id in range(100, 124):
            self.assertEqual(self.call(25, 5, page, page_id), (0, int(page_id in free)))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "bitmap-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "allocation-bitmap.sqlite", "bitmap-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static", libraries=[page_manifest])
        self.assertTrue(artifact.exists())
