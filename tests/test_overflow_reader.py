import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_overflow_reader import build as generate
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_cache import header
from tests.test_page_io import Value, value
import tests.test_overflow_page as overflow
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class OverflowReaderTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        overflow.OverflowPageTests.setUpClass.__func__(cls)
        import_source(21, cls.root / "overflow-reader.sqlite")
        import_source(18, cls.root / "overflow-write-set.sqlite")
        cls.reader_manifests = {}
        cls.write_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, write_artifact, write_manifest = build_library(
                cls.root / "overflow-write-set.sqlite", f"overflow-write-set-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["cache"], manifests["journal"]])
            cls.write_manifests[linkage] = write_manifest
            _, _, artifact, manifest = build_library(
                cls.root / "overflow-reader.sqlite", f"overflow-reader-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["cache"], cls.overflow_manifests[linkage], write_manifest])
            cls.reader_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[18] = ctypes.CDLL(str(write_artifact))
                cls.loaded[21] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def fragment(self, next_page, data):
        page, source = self.buffer(), self.buffer()
        self.write(source, data)
        self.assertEqual(self.call(20, 1, page, next_page, source, 0, len(data)), (0, 0))
        return self.contents(page)

    def open_chain(self, name, pages):
        path = self.root / name
        path.write_bytes(header(123, len(pages) + 1) + b"".join(pages))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        scratch = self.buffer()
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        return database.value, cache

    def close_chain(self, database, cache):
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_fragment_chain_and_empty_chain(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/overflow-reader.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.reader_manifests["shared"].read_text())["exports"], list(range(1, 8)))
        parts = (b"a" * CAPACITY, b"", b"last")
        pages = [bytes(PAGE_SIZE), self.fragment(4, parts[0]), self.fragment(0, parts[2]),
                 self.fragment(3, parts[1])]
        database, cache = self.open_chain("overflow-chain", pages)
        page, destination = self.buffer(), self.buffer(CAPACITY + 20)
        self.assertEqual(self.call(21, 1, cache, 2, page), (0, CAPACITY + 4))
        self.assertEqual(self.call(21, 2, cache, 2, page, destination, 7), (0, CAPACITY + 4))
        self.assertEqual(self.contents(destination, CAPACITY + 11)[7:], b"".join(parts))
        self.assertEqual(self.call(21, 1, cache, 0, page), (0, 0))
        self.assertEqual(self.call(21, 2, cache, 0, page, destination, CAPACITY + 20), (0, 0))
        self.assertEqual(self.call(21, 2, cache, 2, page, destination, 17)[0], 16)
        self.assertEqual(self.call(21, 2, cache, 2, page, page, 0)[0], 16)
        self.assertEqual(self.call(21, 1, cache, 5, page)[0], 16)
        self.close_chain(database, cache)

    def test_rejects_cycles_bad_links_and_corruption_before_copying(self):
        corrupt = bytearray(self.fragment(0, b"bad"))
        corrupt[32] ^= 1
        cases = ([bytes(PAGE_SIZE), self.fragment(2, b"loop")],
                 [bytes(PAGE_SIZE), self.fragment(3, b"next"), self.fragment(2, b"loop")],
                 [bytes(PAGE_SIZE), self.fragment(3, b"out")],
                 [bytes(PAGE_SIZE), bytes(corrupt)])
        for index, pages in enumerate(cases):
            with self.subTest(case=index):
                database, cache = self.open_chain(f"bad-overflow-{index}", pages)
                page, destination = self.buffer(), self.buffer()
                self.write(destination, b"unchanged")
                self.assertEqual(self.call(21, 1, cache, 2, page)[0], 17)
                self.assertEqual(self.call(21, 2, cache, 2, page, destination, 0)[0], 17)
                self.assertEqual(self.contents(destination, 9), b"unchanged")
                self.close_chain(database, cache)

    def test_claim_detects_shared_and_preowned_pages(self):
        pages = [bytes(PAGE_SIZE), self.fragment(4, b"left"), self.fragment(4, b"right"),
                 self.fragment(0, b"shared")]
        database, cache = self.open_chain("shared-overflow", pages)
        page, ownership = self.buffer(), self.buffer(5)
        self.assertEqual(self.call(6, 13, ownership, 1, 1), (0, 0))
        self.assertEqual(self.call(21, 3, cache, 2, page, ownership), (0, 10))
        self.assertEqual(self.contents(ownership, 5), b"\x00\x01\x01\x00\x01")
        self.assertEqual(self.call(21, 3, cache, 3, page, ownership)[0], 17)
        self.assertEqual(self.contents(ownership, 5), b"\x00\x01\x01\x01\x01")
        self.assertEqual(self.call(21, 3, cache, 2, page, ownership)[0], 17)
        self.assertEqual(self.call(21, 3, cache, 0, page, ownership), (0, 0))
        self.assertEqual(self.call(21, 3, cache, 2, page, page)[0], 16)
        self.assertEqual(self.call(21, 3, cache, 2, page, self.buffer(4))[0], 16)
        self.close_chain(database, cache)

    def test_reads_and_claims_staged_fragments(self):
        pages = [bytes(PAGE_SIZE), self.fragment(3, b"old"), self.fragment(0, b"end")]
        database, cache = self.open_chain("staged-overflow", pages)
        _, write_set = self.call(18, 1, cache, 2)
        page, source, destination, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(4)
        self.write(source, b"new")
        self.assertEqual(self.call(20, 1, page, 3, source, 0, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 1))
        self.assertEqual(self.call(21, 2, cache, 2, page, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"oldend")
        self.assertEqual(self.call(21, 4, write_set, 2, page), (0, 6))
        self.assertEqual(self.call(21, 5, write_set, 2, page, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"newend")
        self.assertEqual(self.call(21, 6, write_set, 2, page, ownership), (0, 6))
        self.assertEqual(self.contents(ownership, 4), b"\x00\x00\x01\x01")
        self.assertEqual(self.call(20, 1, page, 2, source, 0, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, page), (0, 1))
        self.assertEqual(self.call(21, 4, write_set, 2, page)[0], 17)
        self.assertEqual(self.call(21, 1, cache, 2, page), (0, 6))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_claim_growth_mixes_staged_and_appended_fragments(self):
        pages = [bytes(PAGE_SIZE), self.fragment(3, b"old"), self.fragment(0, b"end")]
        database, cache = self.open_chain("future-overflow", pages)
        _, write_set = self.call(18, 1, cache, 2)
        page, source, ownership = self.buffer(), self.buffer(), self.buffer(5)
        self.write(source, b"new")
        self.assertEqual(self.call(20, 1, page, 4, source, 0, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 1))
        self.write(source, b"middle")
        self.assertEqual(self.call(20, 1, page, 3, source, 0, 6), (0, 0))
        replacements = self.buffer(3 * PAGE_SIZE)
        self.assertEqual(self.call(6, 15, page, 0, replacements, 2 * PAGE_SIZE, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(21, 7, write_set, 5, replacements, 2, page, ownership), (0, 12))
        self.assertEqual(self.contents(ownership, 5), b"\x00\x00\x01\x01\x01")
        self.assertEqual(self.call(21, 7, write_set, 5, replacements, 2, page, ownership)[0], 17)
        self.assertEqual(self.call(21, 7, write_set, 6, replacements, 2, page, self.buffer(6))[0], 16)
        self.assertEqual(self.call(21, 7, write_set, 3, replacements, 2, page, self.buffer(3))[0], 16)
        self.assertEqual(self.call(21, 7, write_set, 5, replacements, 5, page, self.buffer(5))[0], 16)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        import_source(18, self.root / "write-set.sqlite")
        for name, dependencies in (("page", ()), ("journal", ("page",)), ("cache", ("page",)),
                                   ("write-set", ("cache", "journal")), ("overflow", ("page",)),
                                   ("overflow-reader", ("cache", "overflow", "write-set"))):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-reader-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
