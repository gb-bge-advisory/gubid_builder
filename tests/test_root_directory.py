import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_root_directory import CAPACITY, ENTRY, HEADER, build as generate
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class RootDirectoryTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(44, cls.root / "root-directory.sqlite")
        for linkage in ("static", "shared"):
            _, _, artifact, _ = build_library(
                cls.root / "root-directory.sqlite", f"root-directory-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            if linkage == "shared":
                cls.loaded[44] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_insert_replace_remove_and_invalid_inputs(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/root-directory.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        page = self.buffer()
        self.assertEqual(self.call(44, 1, page, 2), (0, 0))
        self.assertEqual(self.call(44, 2, page), (0, 0))
        self.assertEqual(self.call(44, 8, page), (0, 2))
        for table, root in ((30, 7), (10, 5), (20, 6), (40, 4)):
            self.assertEqual(self.call(44, 3, page, table, root), (0, 0))
        self.assertEqual(self.call(44, 2, page), (0, 4))
        for index, (table, root) in enumerate(((10, 5), (20, 6), (30, 7), (40, 4))):
            self.assertEqual(self.call(44, 5, page, index), (0, table))
            self.assertEqual(self.call(44, 6, page, index), (0, root))
            self.assertEqual(self.call(44, 4, page, table), (0, root))
        self.assertEqual(self.call(44, 4, page, 11), (0, 0))
        self.assertEqual(self.call(44, 3, page, 20, 8), (0, 1))
        self.assertEqual(self.call(44, 4, page, 20), (0, 8))
        before = self.contents(page, PAGE_SIZE)
        for table, root in ((0, 9), (50, 1), (50, 2), (50, 5), (20, 5)):
            self.assertNotEqual(self.call(44, 3, page, table, root)[0], 0)
            self.assertEqual(self.contents(page, PAGE_SIZE), before)
        self.assertNotEqual(self.call(44, 5, page, -1)[0], 0)
        self.assertNotEqual(self.call(44, 6, page, 4)[0], 0)
        self.assertEqual(self.call(44, 7, page, 10), (0, 1))
        self.assertEqual(self.call(44, 7, page, 30), (0, 1))
        self.assertEqual(self.call(44, 7, page, 40), (0, 1))
        self.assertEqual(self.call(44, 7, page, 20), (0, 1))
        self.assertEqual(self.call(44, 7, page, 20), (0, 0))
        self.assertEqual(self.call(44, 2, page), (0, 0))

    def test_rejects_resealed_malformed_pages(self):
        page = self.buffer()
        for offset, byte in ((0, 0), (8, 255), (16, 1), (24, 1)):
            self.assertEqual(self.call(44, 1, page, 2), (0, 0))
            self.assertEqual(self.call(6, 13, page, offset, byte), (0, 0))
            self.assertEqual(self.call(9, 8, page), (0, 0))
            self.assertNotEqual(self.call(44, 2, page)[0], 0)
        self.assertEqual(self.call(44, 1, page, 2), (0, 0))
        self.assertEqual(self.call(44, 3, page, 1, 3), (0, 0))
        self.assertEqual(self.call(44, 3, page, 2, 4), (0, 0))
        for offset, value in ((48, 1), (56, 3), (40, 2), (40, 1)):
            self.assertEqual(self.call(44, 3, page, 1, 3), (0, 1))
            self.assertEqual(self.call(44, 3, page, 2, 4), (0, 1))
            self.assertEqual(self.call(9, 15, page, offset, value), (0, 0))
            self.assertEqual(self.call(9, 8, page), (0, 0))
            self.assertNotEqual(self.call(44, 2, page)[0], 0)
            self.assertEqual(self.call(44, 1, page, 2), (0, 0))
            self.assertEqual(self.call(44, 3, page, 1, 3), (0, 0))
            self.assertEqual(self.call(44, 3, page, 2, 4), (0, 0))
        self.assertEqual(self.call(9, 15, page, 8, CAPACITY + 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertNotEqual(self.call(44, 2, page)[0], 0)

    def test_capacity_boundary_is_failure_atomic(self):
        page = self.buffer()
        self.assertEqual(self.call(44, 1, page, 2), (0, 0))
        for index in range(CAPACITY):
            self.assertEqual(self.call(9, 15, page, HEADER + index * ENTRY, index + 1), (0, 0))
            self.assertEqual(self.call(9, 15, page, HEADER + index * ENTRY + 8, index + 3), (0, 0))
        self.assertEqual(self.call(9, 15, page, 8, CAPACITY), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(44, 2, page), (0, CAPACITY))
        before = self.contents(page, PAGE_SIZE)
        self.assertNotEqual(self.call(44, 3, page, CAPACITY + 1, CAPACITY + 4)[0], 0)
        self.assertEqual(self.contents(page, PAGE_SIZE), before)
        self.assertEqual(self.call(44, 3, page, CAPACITY, CAPACITY + 4), (0, 1))
        self.assertEqual(self.call(44, 7, page, 1), (0, 1))
        self.assertEqual(self.call(44, 3, page, CAPACITY + 1, 3), (0, 0))
        self.assertEqual(self.call(44, 2, page), (0, CAPACITY))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page = build_library(
            self.root / "page.sqlite", "directory-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "root-directory.sqlite", "root-directory-windows",
            cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
            linkage="static", libraries=[page])
        self.assertTrue(artifact.exists())
