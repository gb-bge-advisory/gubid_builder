import ctypes
import json
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_utf8 import build as generate
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class Utf8Tests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(28, cls.root / "utf8.sqlite")
        cls.utf8_manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "utf8.sqlite", f"utf8-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage)
            cls.utf8_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[28] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_round_trip_scalar_boundaries(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/utf8.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.utf8_manifests["shared"].read_text())["exports"], list(range(1, 6)))
        target = self.buffer(8)
        scalars = (0, 0x7F, 0x80, 0x7FF, 0x800, 0xD7FF, 0xE000, 0xFFFF, 0x10000, 0x10FFFF)
        randomizer = random.Random(1601)
        scalars += tuple(value for value in (randomizer.randrange(0x110000) for _ in range(100))
                         if not 0xD800 <= value <= 0xDFFF)
        for scalar in scalars:
            encoded = chr(scalar).encode("utf-8")
            self.assertEqual(self.call(28, 5, scalar, target, 2), (0, len(encoded)))
            self.assertEqual(self.contents(target, 2 + len(encoded))[2:], encoded)
            self.assertEqual(self.call(28, 1, target, 2, len(encoded)), (0, 1))
            self.assertEqual(self.call(28, 2, target, 2, len(encoded)), (0, scalar * 8 + len(encoded)))
            self.assertEqual(self.call(28, 3, target, 2, len(encoded)), (0, scalar))
            self.assertEqual(self.call(28, 4, target, 2, len(encoded)), (0, len(encoded)))
        before = self.contents(target, 8)
        for scalar, offset in ((-1, 0), (0xD800, 0), (0xDFFF, 0), (0x110000, 0), (0x10000, 5),
                               (1, -1), (1, 8)):
            self.assertNotEqual(self.call(28, 5, scalar, target, offset)[0], 0)
            self.assertEqual(self.contents(target, 8), before)

    def test_valid_ranges_and_invalid_sequences(self):
        text = "aé€🦊\x00"
        data = text.encode("utf-8")
        source = self.buffer(len(data) + 2)
        self.write(source, data, 1)
        self.assertEqual(self.call(28, 1, source, 1, len(data)), (0, len(text)))
        self.assertEqual(self.call(28, 1, source, len(data) + 2, 0), (0, 0))
        self.assertNotEqual(self.call(28, 2, source, 1, 0)[0], 0)
        for offset, length in ((-1, 1), (0, -1), (len(data) + 3, 0), (1, len(data) + 2)):
            self.assertNotEqual(self.call(28, 1, source, offset, length)[0], 0)
        invalid = (b"\x80", b"\xc0\x80", b"\xc1\xbf", b"\xc2", b"\xc2A",
                   b"\xe0\x80\x80", b"\xed\xa0\x80", b"\xe2\x82", b"\xe2\x82A",
                   b"\xf0\x80\x80\x80", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80",
                   b"\xff", b"\xf0\x9f\x92")
        for sequence in invalid:
            with self.subTest(sequence=sequence):
                source = self.buffer(len(sequence))
                self.write(source, sequence)
                self.assertNotEqual(self.call(28, 1, source, 0, len(sequence))[0], 0)
                self.assertNotEqual(self.call(28, 2, source, 0, len(sequence))[0], 0)
        source = self.buffer(2)
        self.write(source, b"a\xff")
        self.assertEqual(self.call(28, 3, source, 0, 2), (0, ord("a")))
        self.assertNotEqual(self.call(28, 1, source, 0, 2)[0], 0)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, artifact, _ = build_library(
            self.root / "utf8.sqlite", "utf8-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        self.assertTrue(artifact.exists())
