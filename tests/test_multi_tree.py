import ctypes
import json
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_multi_tree import build as generate
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_value_envelope import HEADER
import tests.test_overflow_reader as reader
import tests.test_two_level as base
import tests.test_value_tree as tree


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class MultiTreeTests(unittest.TestCase):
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
        tree.ValueTreeTests.setUpClass.__func__(cls)
        import_source(43, cls.root / "multi-tree.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, _, bitmap = build_library(
                cls.root / "value-tree-bitmap.sqlite", f"multi-tree-bitmap-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            _, _, artifact, _ = build_library(
                cls.root / "multi-tree.sqlite", f"multi-tree-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], manifests["map"], manifests["routing"],
                           cls.write_manifests[linkage], cls.envelope_manifests[linkage], bitmap])
            if linkage == "shared":
                cls.loaded[43] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_multiple_roots_ownership_and_staged_changes(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/multi-tree.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        first_root, first_leaf, second_root, second_leaf, bitmap, scratch = (self.buffer() for _ in range(6))
        self.assertEqual(self.call(14, 1, first_root, 2), (0, 0))
        self.assertEqual(self.call(14, 1, second_root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, first_leaf), (0, 0))
        self.assertEqual(self.call(13, 10, second_leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 6), (0, 0))
        raw, value = self.buffer(1), self.buffer(HEADER + 1)
        self.write(raw, b"x")
        self.assertEqual(self.call(23, 1, raw, 0, 1, value), (0, 0))
        self.assertEqual(self.call(13, 5, first_leaf, 1, value, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, second_leaf, 1, value, 0, HEADER + 1, scratch), (0, 1))
        database, cache = self.open_chain("multi-root-verifier",
                                         [self.contents(first_root), self.contents(first_leaf),
                                          self.contents(second_root), self.contents(second_leaf),
                                          self.contents(bitmap), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 6)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(7), self.buffer())
        self.assertEqual(self.call(9, 15, roots, 0, 1), (0, 0))
        self.assertEqual(self.call(9, 15, roots, 8, 3), (0, 0))
        args = (write_set, roots, root, leaf, overflow, ownership, 5, work)
        self.assertEqual(self.call(43, 1, *args), (0, 2))
        self.assertEqual(self.contents(ownership, 7), b"\x01" * 7)
        self.assertEqual(self.call(9, 15, roots, 8, 1), (0, 0))
        self.assertNotEqual(self.call(43, 1, *args)[0], 0)
        self.assertEqual(self.call(9, 15, roots, 8, 3), (0, 0))
        self.assertNotEqual(self.call(43, 1, write_set, roots, root, root, overflow, ownership, 5, work)[0], 0)
        self.assertNotEqual(self.call(43, 1, write_set, self.buffer(15), root, leaf, overflow, ownership, 5, work)[0], 0)
        self.assertEqual(self.call(14, 1, second_root, 2), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, second_root), (0, 1))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(43, 1, *args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(18, 6, write_set, 3), (0, 1))
        self.assertEqual(self.call(43, 1, *args), (0, 2))
        omitted = self.buffer(8)
        self.assertEqual(self.call(9, 15, omitted, 0, 1), (0, 0))
        self.assertNotEqual(self.call(43, 1, write_set, omitted, root, leaf, overflow, ownership, 5, work)[0], 0)
        self.assertEqual(self.call(25, 3, bitmap, 6), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 5, bitmap), (0, 1))
        fragment = self.buffer()
        self.write(fragment, self.fragment(0, b"z"))
        self.assertEqual(self.call(18, 5, write_set, 6, fragment), (0, 1))
        external = self.buffer(HEADER)
        self.assertEqual(self.call(23, 2, 1, 6, external), (0, 0))
        self.assertEqual(self.call(13, 5, first_leaf, 2, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 2, first_leaf), (0, 1))
        self.assertEqual(self.call(43, 1, *args), (0, 3))
        self.assertEqual(self.call(13, 5, second_leaf, 2, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 4, second_leaf), (0, 1))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(43, 1, *args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
