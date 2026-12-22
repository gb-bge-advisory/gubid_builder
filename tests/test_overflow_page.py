import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_overflow_page import CAPACITY, build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class OverflowPageTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(20, cls.root / "overflow.sqlite")
        cls.overflow_manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "overflow.sqlite", f"overflow-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            cls.overflow_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[20] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_registration_and_slices(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/overflow-page.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.overflow_manifests["shared"].read_text())["exports"], list(range(1, 7)))
        page, source, destination = self.buffer(), self.buffer(), self.buffer()
        data = bytes(range(256)) * 15 + b"last"
        self.write(source, data, 3)
        self.assertEqual(self.call(20, 6), (0, CAPACITY))
        self.assertEqual(self.call(20, 1, page, 17, source, 3, len(data)), (0, 0))
        self.assertEqual(self.call(20, 2, page), (0, len(data)))
        self.assertEqual(self.call(20, 3, page), (0, 17))
        self.assertEqual(self.call(20, 4, page, 15, destination, 7, 100), (0, 100))
        self.assertEqual(self.contents(destination, 107)[7:], data[15:115])
        self.assertEqual(self.call(20, 5, page, 0), (0, 0))
        self.assertEqual(self.call(20, 3, page), (0, 0))
        self.assertEqual(self.call(20, 2, page), (0, len(data)))
        self.assertEqual(self.call(20, 1, page, 0, source, 0, CAPACITY), (0, 0))
        self.assertEqual(self.call(20, 2, page), (0, CAPACITY))
        self.assertEqual(self.call(20, 1, page, 0, source, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(20, 4, page, 0, destination, PAGE_SIZE, 0), (0, 0))

    def test_invalid_ranges_and_corruption(self):
        page, source, destination = self.buffer(), self.buffer(), self.buffer()
        self.write(source, b"example")
        self.assertEqual(self.call(20, 1, page, 3, source, 0, 7), (0, 0))
        original = self.contents(page)
        for next_page, offset, length in ((-1, 0, 1), (MAX_PAGES, 0, 1), (0, -1, 1),
                                          (0, PAGE_SIZE, 1), (0, 0, -1), (0, 0, CAPACITY + 1)):
            self.assertNotEqual(self.call(20, 1, page, next_page, source, offset, length)[0], 0)
            self.assertEqual(self.contents(page), original)
        self.assertEqual(self.call(20, 1, page, 0, page, 0, 1)[0], 16)
        for offset, target, target_offset, length in ((-1, destination, 0, 1), (7, destination, 0, 1),
                                                       (0, destination, PAGE_SIZE, 1), (0, page, 0, 1)):
            self.assertEqual(self.call(20, 4, page, offset, target, target_offset, length)[0], 16)
        self.assertNotEqual(self.call(20, 5, page, MAX_PAGES)[0], 0)
        self.assertEqual(self.contents(page), original)
        self.assertEqual(self.call(6, 13, page, 32, 255), (0, 0))
        self.assertEqual(self.call(20, 2, page)[0], 17)
        self.assertEqual(self.call(20, 4, page, 0, destination, 0, 1)[0], 17)
        self.assertEqual(self.call(20, 5, page, 0)[0], 17)
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(9, 15, page, 16, CAPACITY + 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(20, 2, page)[0], 17)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, artifact, _ = build_library(
            self.root / "overflow.sqlite", "overflow-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static",
            libraries=[self._windows_page_manifest()])
        self.assertTrue(artifact.exists())

    @classmethod
    def _windows_page_manifest(cls):
        _, _, _, manifest = build_library(
            cls.root / "page.sqlite", "overflow-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=cls.root / "windows-build", linkage="static")
        return manifest
