import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_value_envelope import HEADER, MAX_EXTERNAL, build as generate
import tests.test_overflow_reader as reader
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class ValueEnvelopeTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    fragment = reader.OverflowReaderTests.fragment
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain

    @classmethod
    def setUpClass(cls):
        reader.OverflowReaderTests.setUpClass.__func__(cls)
        import_source(23, cls.root / "value-envelope.sqlite")
        cls.envelope_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, artifact, manifest = build_library(
                cls.root / "value-envelope.sqlite", f"value-envelope-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], cls.reader_manifests[linkage]])
            cls.envelope_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[23] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_inline_values_and_bad_ranges(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/value-envelope.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.envelope_manifests["shared"].read_text())["exports"], list(range(1, 12)))
        source, envelope, destination = self.buffer(12), self.buffer(HEADER + 5), self.buffer(12)
        self.write(source, b"beforehello")
        self.assertEqual(self.call(23, 1, source, 6, 5, envelope), (0, 0))
        self.assertEqual(self.call(23, 3, envelope), (0, 0))
        self.assertEqual(self.call(23, 4, envelope), (0, 5))
        self.assertEqual(self.call(23, 5, envelope), (0, 0))
        self.assertEqual(self.call(23, 6, envelope, 1, destination, 2, 3), (0, 3))
        self.assertEqual(self.contents(destination, 5)[2:], b"ell")
        original = self.contents(envelope, HEADER + 5)
        for offset, length in ((-1, 5), (10, 5), (0, -1), (0, 4)):
            self.assertEqual(self.call(23, 1, source, offset, length, envelope)[0], 16)
            self.assertEqual(self.contents(envelope, HEADER + 5), original)
        self.assertEqual(self.call(23, 1, envelope, 0, 5, envelope)[0], 16)
        self.assertEqual(self.call(23, 6, envelope, 5, destination, 0, 1)[0], 16)
        self.assertEqual(self.call(23, 6, envelope, 0, envelope, 0, 1)[0], 16)
        empty = self.buffer(HEADER)
        self.assertEqual(self.call(23, 1, source, 12, 0, empty), (0, 0))
        self.assertEqual(self.call(23, 4, empty), (0, 0))
        self.assertEqual(self.call(6, 13, envelope, 0, 0), (0, 0))
        self.assertEqual(self.call(23, 3, envelope)[0], 17)

    def test_external_references_match_checked_chains(self):
        pages = [bytes(PAGE_SIZE), self.fragment(3, b"hello"), self.fragment(0, b"world")]
        database, cache = self.open_chain("envelope-chains", pages)
        envelope, page, source = self.buffer(HEADER), self.buffer(), self.buffer()
        self.assertEqual(self.call(23, 2, 10, 2, envelope), (0, 0))
        self.assertEqual(self.call(23, 3, envelope), (0, 1))
        self.assertEqual(self.call(23, 4, envelope), (0, 10))
        self.assertEqual(self.call(23, 5, envelope), (0, 2))
        self.assertEqual(self.call(23, 7, envelope, cache, page), (0, 10))
        ownership = self.buffer(4)
        self.assertEqual(self.call(23, 9, envelope, cache, page, ownership), (0, 10))
        self.assertEqual(self.contents(ownership, 4), b"\x00\x00\x01\x01")
        self.assertEqual(self.call(23, 6, envelope, 0, source, 0, 1)[0], 16)
        _, write_set = self.call(18, 1, cache, 1)
        self.write(source, b"changed")
        self.assertEqual(self.call(20, 1, page, 0, source, 0, 7), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, page), (0, 1))
        self.assertEqual(self.call(23, 8, envelope, write_set, page)[0], 17)
        self.assertEqual(self.call(6, 14, ownership, 0, 4, 0), (0, 0))
        self.assertEqual(self.call(23, 10, envelope, write_set, page, ownership)[0], 17)
        self.assertEqual(self.contents(ownership, 4), b"\x00\x00\x01\x01")
        self.assertEqual(self.call(23, 7, envelope, cache, page), (0, 10))
        self.assertEqual(self.call(23, 2, 12, 2, envelope), (0, 0))
        self.assertEqual(self.call(23, 8, envelope, write_set, page), (0, 12))
        self.assertEqual(self.call(6, 14, ownership, 0, 4, 0), (0, 0))
        self.assertEqual(self.call(23, 10, envelope, write_set, page, ownership), (0, 12))
        original = self.contents(envelope, HEADER)
        for length, first in ((0, 2), (MAX_EXTERNAL + 1, 2), (10, 0), (10, -1)):
            self.assertEqual(self.call(23, 2, length, first, envelope)[0], 16)
            self.assertEqual(self.contents(envelope, HEADER), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_external_reference_claims_proposed_growth(self):
        pages = [bytes(PAGE_SIZE), self.fragment(3, b"old"), self.fragment(0, b"end")]
        database, cache = self.open_chain("envelope-growth", pages)
        _, write_set = self.call(18, 1, cache, 2)
        envelope, page, source = self.buffer(HEADER), self.buffer(), self.buffer()
        self.write(source, b"new")
        self.assertEqual(self.call(20, 1, page, 4, source, 0, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 1))
        self.write(source, b"middle")
        self.assertEqual(self.call(20, 1, page, 3, source, 0, 6), (0, 0))
        replacements, ownership = self.buffer(3 * PAGE_SIZE), self.buffer(5)
        self.assertEqual(self.call(6, 15, page, 0, replacements, 2 * PAGE_SIZE, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(23, 2, 12, 2, envelope), (0, 0))
        self.assertEqual(self.call(23, 11, envelope, write_set, 5, replacements, page, ownership), (0, 12))
        self.assertEqual(self.contents(ownership, 5), b"\x00\x00\x01\x01\x01")
        self.assertEqual(self.call(23, 11, envelope, write_set, 5, replacements, page, ownership)[0], 17)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_map_stores_tagged_values(self):
        page, source, scratch = self.buffer(), self.buffer(), self.buffer()
        inline, external = self.buffer(HEADER + 5), self.buffer(HEADER)
        self.write(source, b"value")
        self.assertEqual(self.call(23, 1, source, 0, 5, inline), (0, 0))
        self.assertEqual(self.call(23, 2, 5000, 7, external), (0, 0))
        self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, page, 1, inline, 0, HEADER + 5, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, page, 2, external, 0, HEADER, scratch), (0, 1))
        for key, size, kind, length in ((1, HEADER + 5, 0, 5), (2, HEADER, 1, 5000)):
            result = self.buffer(size)
            self.assertEqual(self.call(13, 4, page, key, result, 0), (0, size))
            self.assertEqual(self.call(23, 3, result), (0, kind))
            self.assertEqual(self.call(23, 4, result), (0, length))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        import_source(18, self.root / "envelope-write-set.sqlite")
        for name, database, dependencies in (
            ("page", "page", ()), ("journal", "journal", ("page",)), ("cache", "cache", ("page",)),
            ("write-set", "envelope-write-set", ("cache", "journal")), ("overflow", "overflow", ("page",)),
            ("reader", "overflow-reader", ("cache", "write-set", "overflow")),
            ("envelope", "value-envelope", ("page", "reader")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{database}.sqlite", f"{name}-envelope-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
