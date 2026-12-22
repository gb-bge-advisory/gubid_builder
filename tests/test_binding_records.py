import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_binding_records import EXPORT_SIZE, IMPORT_SIZE, build as generate
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BindingRecordTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(39, cls.root / "binding-records.sqlite")
        for linkage in ("static", "shared"):
            _, _, artifact, _ = build_library(
                cls.root / "binding-records.sqlite", f"binding-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"]])
            if linkage == "shared":
                cls.loaded[39] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_export_nullable_signed_values_and_corruption(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/binding-records.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        record = self.buffer(EXPORT_SIZE)
        for present, external in ((0, 0), (1, -(2**63)), (1, -1), (1, 0), (1, 1), (1, 2**63 - 1)):
            self.assertEqual(self.call(39, 1, present, external, record), (0, 0))
            self.assertEqual(self.call(39, 2, record), (0, 0))
            self.assertEqual(self.call(39, 3, record), (0, present))
            self.assertEqual(self.call(39, 4, record), (0, external))
        before = self.contents(record, EXPORT_SIZE)
        for present, external in ((-1, 0), (2, 0), (0, 1), (0, -1)):
            self.assertNotEqual(self.call(39, 1, present, external, record)[0], 0)
            self.assertEqual(self.contents(record, EXPORT_SIZE), before)
        for offset, byte in ((0, 0), (8, 2), (9, 2), (9, 1), (10, 1), (16, 1), (23, 128)):
            self.assertEqual(self.call(39, 1, 0, 0, record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(39, 2, record)[0], 0)
        self.assertNotEqual(self.call(39, 2, self.buffer(EXPORT_SIZE - 1))[0], 0)

    def test_import_identity_bundle_and_corruption(self):
        record = self.buffer(IMPORT_SIZE)
        for fields in ((1, 1, 0, 0), (2**63 - 1, 2**63 - 1, 1, 2**63 - 1), (9, 5, 1, 7)):
            self.assertEqual(self.call(39, 5, *fields, record), (0, 0))
            self.assertEqual(self.call(39, 6, record), (0, 0))
            for operation, expected in enumerate(fields, 7):
                self.assertEqual(self.call(39, operation, record), (0, expected))
        before = self.contents(record, IMPORT_SIZE)
        for fields in ((0, 1, 0, 0), (1, 0, 0, 0), (-1, 1, 0, 0),
                       (1, 1, -1, 0), (1, 1, 2, 1), (1, 1, 0, 7), (1, 1, 1, 0)):
            self.assertNotEqual(self.call(39, 5, *fields, record)[0], 0)
            self.assertEqual(self.contents(record, IMPORT_SIZE), before)
        for offset, byte in ((0, 0), (8, 2), (9, 1), (10, 1), (16, 0), (24, 0), (32, 1), (39, 128)):
            self.assertEqual(self.call(39, 5, 1, 1, 0, 0, record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(39, 6, record)[0], 0)
        self.assertNotEqual(self.call(39, 5, 1, 1, 0, 0, self.buffer(IMPORT_SIZE - 1))[0], 0)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page = build_library(
            self.root / "page.sqlite", "binding-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "binding-records.sqlite", "binding-records-windows",
            cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
            linkage="static", libraries=[page])
        self.assertTrue(artifact.exists())
