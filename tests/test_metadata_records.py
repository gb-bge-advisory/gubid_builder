import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_metadata_records import SIZE, build as generate
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class MetadataRecordTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(36, cls.root / "metadata-records.sqlite")
        for linkage in ("static", "shared"):
            _, _, artifact, _ = build_library(
                cls.root / "metadata-records.sqlite", f"metadata-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            if linkage == "shared":
                cls.loaded[36] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_roundtrip_and_canonical_validation(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/metadata-records.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        record = self.buffer(SIZE)
        for values in ((0, 0, 0, 0, 0, 0), (1, -(2**63), 1, 2**63 - 1, 1, 2**63 - 1),
                       (1, 0, 1, -1, 1, 1), (0, 0, 1, 0, 0, 0)):
            self.assertEqual(self.call(36, 1, *values, record), (0, 0))
            self.assertEqual(self.call(36, 2, record), (0, 0))
            for index in range(3):
                self.assertEqual(self.call(36, 3 + index, record), (0, values[2 * index]))
                self.assertEqual(self.call(36, 6 + index, record), (0, values[2 * index + 1]))
        before = self.contents(record, SIZE)
        for values in ((2, 0, 0, 0, 0, 0), (-1, 0, 0, 0, 0, 0), (0, 1, 0, 0, 0, 0),
                       (0, 0, 0, 0, 1, 0), (0, 0, 0, 0, 1, -1)):
            self.assertNotEqual(self.call(36, 1, *values, record)[0], 0)
            self.assertEqual(self.contents(record, SIZE), before)
        for offset, byte in ((0, 0), (8, 2), (11, 2), (14, 1), (23, 128),
                             (10, 1), (13, 1), (32, 1)):
            self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(36, 2, record)[0], 0)
        self.assertNotEqual(self.call(36, 2, self.buffer(SIZE - 1))[0], 0)
        self.assertNotEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, self.buffer(SIZE + 1))[0], 0)

    def test_metadata_in_numeric_map(self):
        record, page, scratch, output = self.buffer(SIZE), self.buffer(), self.buffer(), self.buffer(SIZE)
        self.assertEqual(self.call(36, 1, 1, 42, 1, 7, 0, 0, record), (0, 0))
        self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, page, 1, record, 0, SIZE, scratch), (0, 1))
        self.assertEqual(self.call(13, 4, page, 1, output, 0), (0, SIZE))
        self.assertEqual(self.call(36, 6, output), (0, 42))
        self.assertEqual(self.call(36, 7, output), (0, 7))
        self.assertEqual(self.call(36, 5, output), (0, 0))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page = build_library(
            self.root / "page.sqlite", "metadata-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "metadata-records.sqlite", "metadata-records-windows",
            cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
            linkage="static", libraries=[page])
        self.assertTrue(artifact.exists())
