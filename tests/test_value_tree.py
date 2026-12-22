import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_value_envelope import HEADER
from scripts.generate_value_tree import build as generate
import tests.test_overflow_reader as reader
import tests.test_two_level as base
import tests.test_value_envelope as envelope_tests


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class ValueTreeTests(unittest.TestCase):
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
        envelope_tests.ValueEnvelopeTests.setUpClass.__func__(cls)
        import_source(24, cls.root / "value-tree.sqlite")
        cls.value_tree_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, artifact, manifest = build_library(
                cls.root / "value-tree.sqlite", f"value-tree-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], manifests["map"], manifests["routing"],
                           cls.envelope_manifests[linkage]])
            cls.value_tree_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[24] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def make_value_tree(self, name, extra_page=False):
        routing, leaf, source, scratch = self.buffer(), self.buffer(), self.buffer(), self.buffer()
        inline, external = self.buffer(HEADER + 3), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.write(source, b"one")
        self.assertEqual(self.call(23, 1, source, 0, 3, inline), (0, 0))
        self.assertEqual(self.call(23, 2, CAPACITY + 64, 3, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 3, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, leaf, 2, external, 0, HEADER, scratch), (0, 1))
        pages = [self.contents(routing), self.contents(leaf),
                 self.fragment(4, b"a" * CAPACITY), self.fragment(0, b"b" * 64)]
        if extra_page:
            pages.append(bytes(PAGE_SIZE))
        database, cache = self.open_chain(name, pages)
        _, write_set = self.call(18, 1, cache, 2)
        return database, cache, write_set, scratch, source, external

    def test_verifies_tagged_values_and_unique_overflow_ownership(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/value-tree.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.value_tree_manifests["shared"].read_text())["exports"], [1])
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.contents(ownership, 5), b"\x01" * 5)
        self.write(source, b"c" * 64)
        self.assertEqual(self.call(20, 1, overflow, 0, source, 0, 64), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, root)[0], 16)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, self.buffer(4))[0], 16)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_rejects_shared_pages_bad_lengths_and_leaf_references(self):
        database, cache, write_set, scratch, _, external = self.make_value_tree("invalid-value-tree")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        for first, length, key in ((3, CAPACITY + 64, 3), (3, CAPACITY + 63, 2), (2, 1, 2)):
            with self.subTest(first=first, length=length, key=key):
                self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
                self.assertEqual(self.call(23, 2, length, first, external), (0, 0))
                self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch)[0], 0)
                self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
                self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership)[0], 17)
                self.assertEqual(self.call(18, 6, write_set, 2), (0, 1))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_rejects_unowned_physical_pages(self):
        database, cache, write_set, _, _, _ = self.make_value_tree("unowned-value-tree", extra_page=True)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(6)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership)[0], 17)
        self.assertEqual(self.contents(ownership, 6), b"\x01\x01\x01\x01\x01\x00")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_rejects_out_of_range_keys_and_raw_values(self):
        routing, left, right, source, scratch = (self.buffer() for _ in range(5))
        inline = self.buffer(HEADER + 3)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(source, b"one")
        self.assertEqual(self.call(23, 1, source, 0, 3, inline), (0, 0))
        self.assertEqual(self.call(13, 5, left, 51, inline, 0, HEADER + 3, scratch), (0, 1))
        database, cache = self.open_chain(
            "out-of-range-value-tree", [self.contents(routing), self.contents(left), self.contents(right)])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(4)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership)[0], 17)
        self.assertEqual(self.call(13, 6, left, 51), (0, 1))
        self.assertEqual(self.call(13, 5, left, 1, source, 0, 3, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 2, left), (0, 1))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership)[0], 17)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        import_source(18, self.root / "value-tree-write-set.sqlite")
        for name, database, dependencies in (
            ("page", "page", ()), ("journal", "journal", ("page",)), ("cache", "cache", ("page",)),
            ("records", "records", ("page",)), ("map", "map", ("records",)),
            ("routing", "routing", ("page",)), ("write-set", "value-tree-write-set", ("cache", "journal")),
            ("overflow", "overflow", ("page",)), ("reader", "overflow-reader", ("cache", "write-set", "overflow")),
            ("envelope", "value-envelope", ("page", "reader")),
            ("value-tree", "value-tree", ("page", "cache", "map", "routing", "envelope")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{database}.sqlite", f"{name}-value-tree-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
