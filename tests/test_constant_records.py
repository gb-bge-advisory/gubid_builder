import ctypes
import json
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_constant_records import INTEGER_SIZE, TEXT_HEADER, build as generate
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class ConstantRecordTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(28, cls.root / "constant-utf8.sqlite")
        import_source(32, cls.root / "constant-records.sqlite")
        cls.constant_manifests = {}
        for linkage in ("static", "shared"):
            _, _, _, utf8 = build_library(
                cls.root / "constant-utf8.sqlite", f"constant-utf8-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage)
            _, _, artifact, manifest = build_library(
                cls.root / "constant-records.sqlite", f"constant-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"], utf8])
            cls.constant_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[32] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_integer_round_trip_and_corruption(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/constant-records.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.constant_manifests["shared"].read_text())["exports"], list(range(1, 7)))
        record = self.buffer(INTEGER_SIZE)
        rng = random.Random(32)
        numbers = [-(2**63), -100, -1, 0, 1, 100, 2**63 - 1]
        numbers.extend(rng.randrange(-(2**63), 2**63) for _ in range(40))
        for number in numbers:
            self.assertEqual(self.call(32, 1, number, record), (0, 0))
            self.assertEqual(self.call(32, 2, record), (0, number))
        for offset, byte in ((0, 0), (8, 2), (9, 1), (23, 128)):
            self.assertEqual(self.call(32, 1, 1, record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(32, 2, record)[0], 0)
        self.assertNotEqual(self.call(32, 1, 1, self.buffer(INTEGER_SIZE - 1))[0], 0)
        self.assertNotEqual(self.call(32, 2, self.buffer(INTEGER_SIZE + 1))[0], 0)

    def test_text_validation_copy_and_failure_atomicity(self):
        text = "aé🦊\x00"
        data = text.encode("utf-8")
        source, record, target = self.buffer(len(data) + 2), self.buffer(TEXT_HEADER + len(data)), self.buffer(30)
        self.write(source, data, 1)
        self.assertEqual(self.call(32, 3, source, 1, len(data), record), (0, 0))
        self.assertEqual(self.call(32, 4, record), (0, len(text)))
        self.assertEqual(self.call(32, 5, record), (0, len(data)))
        self.assertEqual(self.call(32, 6, record, 1, target, 2, len(data) - 1), (0, len(data) - 1))
        self.assertEqual(self.contents(target, len(data) + 1)[2:], data[1:])
        before = self.contents(record, TEXT_HEADER + len(data))
        for offset, length in ((-1, len(data)), (1, -1), (len(data) + 1, len(data)), (1, len(data) - 1)):
            self.assertNotEqual(self.call(32, 3, source, offset, length, record)[0], 0)
            self.assertEqual(self.contents(record, TEXT_HEADER + len(data)), before)
        self.write(source, b"\xff", 1)
        self.assertNotEqual(self.call(32, 3, source, 1, len(data), record)[0], 0)
        self.assertEqual(self.contents(record, TEXT_HEADER + len(data)), before)
        self.assertNotEqual(self.call(32, 3, record, 0, len(data), record)[0], 0)
        self.assertNotEqual(self.call(32, 6, record, 0, record, 0, 1)[0], 0)
        self.assertNotEqual(self.call(32, 6, record, len(data), target, 0, 1)[0], 0)
        before_target = self.contents(target, 30)
        self.assertNotEqual(self.call(32, 6, record, 0, target, 30, 1)[0], 0)
        self.assertEqual(self.contents(target, 30), before_target)
        for offset, byte in ((0, 0), (8, 0), (TEXT_HEADER, 255)):
            self.write(source, data, 1)
            self.assertEqual(self.call(32, 3, source, 1, len(data), record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(32, 4, record)[0], 0)
        empty = self.buffer(TEXT_HEADER)
        self.assertEqual(self.call(32, 3, source, 0, 0, empty), (0, 0))
        self.assertEqual(self.call(32, 4, empty), (0, 0))

    def test_constant_record_in_numeric_map(self):
        source, record, page, scratch = self.buffer(3), self.buffer(TEXT_HEADER + 3), self.buffer(), self.buffer()
        self.write(source, "€".encode())
        self.assertEqual(self.call(32, 3, source, 0, 3, record), (0, 0))
        self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, page, 123, record, 0, TEXT_HEADER + 3, scratch), (0, 1))
        stored = self.buffer(TEXT_HEADER + 3)
        self.assertEqual(self.call(13, 4, page, 123, stored, 0), (0, TEXT_HEADER + 3))
        self.assertEqual(self.call(32, 4, stored), (0, 1))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page = build_library(
            self.root / "page.sqlite", "constant-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, _, utf8 = build_library(
            self.root / "constant-utf8.sqlite", "constant-utf8-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "constant-records.sqlite", "constant-records-windows",
            cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
            linkage="static", libraries=[page, utf8])
        self.assertTrue(artifact.exists())
