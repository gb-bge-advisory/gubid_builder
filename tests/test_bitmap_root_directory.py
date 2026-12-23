import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_root_directory import build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
import tests.test_root_directory as directory
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapRootDirectoryTests(unittest.TestCase):
    buffer = directory.RootDirectoryTests.buffer
    call = directory.RootDirectoryTests.call
    contents = directory.RootDirectoryTests.contents
    tearDown = directory.RootDirectoryTests.tearDown

    @classmethod
    def setUpClass(cls):
        directory.RootDirectoryTests.setUpClass.__func__(cls)
        import_source(70, cls.root / "bitmap-root-directory.sqlite")
        for linkage in ("static", "shared"):
            _, _, artifact, _ = build_library(
                cls.root / "bitmap-root-directory.sqlite", f"bitmap-root-directory-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            if linkage == "shared":
                cls.loaded[70] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        directory.RootDirectoryTests.tearDownClass.__func__(cls)

    def test_root_directory_and_head_update(self):
        page = self.buffer()
        self.assertEqual(self.call(70, 1, page, 6), (0, 0))
        for table, root in ((2, 4), (1, 2)):
            self.assertEqual(self.call(70, 3, page, table, root), (0, 0))
        self.assertEqual(self.call(70, 2, page), (0, 2))
        self.assertEqual(self.call(70, 8, page), (0, 6))
        self.assertEqual(self.call(70, 6, page, 0), (0, 2))
        self.assertEqual(self.call(70, 6, page, 1), (0, 4))
        before = self.contents(page, PAGE_SIZE)
        for invalid in (0, 1, 2, 4, MAX_PAGES, -1):
            self.assertNotEqual(self.call(70, 9, page, invalid)[0], 0)
            self.assertEqual(self.contents(page, PAGE_SIZE), before)
        self.assertEqual(self.call(70, 9, page, 11), (0, 0))
        self.assertEqual(self.call(70, 8, page), (0, 11))
        self.assertEqual(self.call(70, 2, page), (0, 2))
        self.assertNotEqual(self.call(44, 2, page)[0], 0)
        legacy = self.buffer()
        self.assertEqual(self.call(44, 1, legacy, 6), (0, 0))
        self.assertNotEqual(self.call(70, 2, legacy)[0], 0)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/bitmap-root-directory.json").read_text()),
                         generate())

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            _, _, _, page = build_library(
                self.root / "page.sqlite", f"bitmap-root-page-windows-{linkage}",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build", linkage=linkage)
            _, _, artifact, _ = build_library(
                self.root / "bitmap-root-directory.sqlite", f"bitmap-root-directory-windows-{linkage}",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage=linkage, libraries=[page])
            self.assertTrue(artifact.exists())
