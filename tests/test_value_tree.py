import ctypes
import json
import os
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_value_envelope import HEADER
from scripts.generate_value_tree import build as generate
from tests.test_page_cache import header
from tests.test_page_io import Value, value
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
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
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        envelope_tests.ValueEnvelopeTests.setUpClass.__func__(cls)
        import_source(24, cls.root / "value-tree.sqlite")
        import_source(22, cls.root / "value-tree-overflow-writer.sqlite")
        import_source(25, cls.root / "value-tree-bitmap.sqlite")
        import_source(26, cls.root / "value-tree-bitmap-staging.sqlite")
        cls.value_tree_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, bitmap_artifact, bitmap_manifest = build_library(
                cls.root / "value-tree-bitmap.sqlite", f"value-tree-bitmap-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            _, _, staging_artifact, staging_manifest = build_library(
                cls.root / "value-tree-bitmap-staging.sqlite", f"value-tree-bitmap-staging-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], cls.write_manifests[linkage], bitmap_manifest])
            _, _, writer_artifact, writer_manifest = build_library(
                cls.root / "value-tree-overflow-writer.sqlite", f"value-tree-overflow-writer-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.overflow_manifests[linkage]])
            _, _, artifact, manifest = build_library(
                cls.root / "value-tree.sqlite", f"value-tree-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], manifests["map"], manifests["routing"],
                           cls.envelope_manifests[linkage], writer_manifest, bitmap_manifest, staging_manifest])
            cls.value_tree_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[22] = ctypes.CDLL(str(writer_artifact))
                cls.loaded[25] = ctypes.CDLL(str(bitmap_artifact))
                cls.loaded[26] = ctypes.CDLL(str(staging_artifact))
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
        self.assertEqual(json.loads(self.value_tree_manifests["shared"].read_text())["exports"], list(range(1, 60)))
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

    def test_validate_and_commit_growth_with_overflow(self):
        routing, leaf, source, scratch = self.buffer(), self.buffer(), self.buffer(), self.buffer()
        inline, external = self.buffer(HEADER + 3), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.write(source, b"one")
        self.assertEqual(self.call(23, 1, source, 0, 3, inline), (0, 0))
        for key in (1, 2):
            self.assertEqual(self.call(13, 5, leaf, key, inline, 0, HEADER + 3, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-grow", [self.contents(routing), self.contents(leaf)])
        _, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(23, 2, CAPACITY + 64, 3, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 2, external, 0, HEADER, scratch), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
        root, overflow, ownership = self.buffer(), self.buffer(), self.buffer(5)
        indexes, replacements = self.buffer(16), self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 5))
        self.write(replacements, self.fragment(4, b"a" * CAPACITY), 2 * PAGE_SIZE)
        self.write(replacements, self.fragment(0, b"b" * 64), 3 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 5, replacements, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.contents(ownership, 5), b"\x01" * 5)
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        journal = self.open_journal("value-tree-grow-temp")
        self.assertEqual(self.call(6, 13, replacements, 2 * PAGE_SIZE + 32, 0), (0, 0))
        self.assertEqual(commit(write_set, journal, 2401, scratch, indexes, replacements, 5,
                                root, leaf, overflow, ownership, value(str(self.root).encode()),
                                value(b"value-tree-grow"), value(b"value-tree-grow-temp"),
                                value(b"value-tree-grow-journal"), ctypes.byref(result)), 17)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(6, 13, replacements, 2 * PAGE_SIZE + 32, ord("a")), (0, 0))
        error = commit(write_set, journal, 2401, scratch, indexes, replacements, 5,
                       root, leaf, overflow, ownership, value(str(self.root).encode()),
                       value(b"value-tree-grow"), value(b"value-tree-grow-temp"),
                       value(b"value-tree-grow-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(result.value, 1)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 2))
            self.assertEqual(self.call(23, 7, external, cache, overflow), (0, CAPACITY + 64))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_growth_verifier_reads_appended_leaf(self):
        routing, left, right, source, scratch = (self.buffer() for _ in range(5))
        inline = self.buffer(HEADER + 3)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        for page in (left, right):
            self.assertEqual(self.call(13, 10, page), (0, 0))
        self.write(source, b"one")
        self.assertEqual(self.call(23, 1, source, 0, 3, inline), (0, 0))
        self.assertEqual(self.call(13, 5, left, 1, inline, 0, HEADER + 3, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, right, 51, inline, 0, HEADER + 3, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-append-leaf", [self.contents(routing), self.contents(left)])
        _, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 1, routing), (0, 1))
        root, leaf, overflow, ownership, replacements = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(3 * PAGE_SIZE))
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(6, 15, right, 0, replacements, 2 * PAGE_SIZE, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(24, 2, write_set, 4, replacements, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_inline_edits_preserve_overflow_and_commit(self):
        database, cache, write_set, scratch, source, external = self.make_value_tree("value-tree-fixed")
        root, leaf, overflow, ownership, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(HEADER + 1))
        self.write(source, b"z")
        for key in (1, 3):
            self.assertEqual(self.call(24, 4, write_set, key, source, 0, 1, root, leaf,
                                       overflow, ownership, scratch, encoded), (0, 2))
        self.assertEqual(self.call(24, 4, write_set, 2, source, 0, 1, root, leaf,
                                   overflow, ownership, scratch, encoded)[0], 16)
        oversized = self.buffer(HEADER + PAGE_SIZE)
        self.assertEqual(self.call(24, 4, write_set, 1, source, 0, PAGE_SIZE, root, leaf,
                                   overflow, ownership, scratch, oversized)[0], 16)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 3))
        journal = self.open_journal("value-tree-fixed-temp")
        indexes, replacements = self.buffer(8), self.buffer()
        commit = self.loaded[24].gubid_lib_24_fn_5
        commit.argtypes = [ctypes.c_int64] * 10 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2402, scratch, indexes, replacements, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-fixed"),
                       value(b"value-tree-fixed-temp"), value(b"value-tree-fixed-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(result.value, 1)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 3))
            self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
            self.assertEqual(self.call(13, 4, leaf, 1, encoded, 0), (0, HEADER + 1))
            self.assertEqual(self.call(23, 6, encoded, 0, source, 0, 1), (0, 1))
            self.assertEqual(self.contents(source, 1), b"z")
            self.assertEqual(self.call(23, 7, external, cache, overflow), (0, CAPACITY + 64))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_reads_inline_and_staged_overflow_values(self):
        database, cache, write_set, _, source, _ = self.make_value_tree("value-tree-read")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        destination = self.buffer(CAPACITY + 70)
        self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 3))
        self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, ownership, destination, 2), (0, 3))
        self.assertEqual(self.contents(destination, 5)[2:], b"one")
        self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, ownership), (0, CAPACITY + 64))
        self.write(source, b"c" * 64)
        self.assertEqual(self.call(20, 1, overflow, 0, source, 0, 64), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 3),
                         (0, CAPACITY + 64))
        self.assertEqual(self.contents(destination, CAPACITY + 67)[3:], b"a" * CAPACITY + b"c" * 64)
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 7)[0], 16)
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, root, 0)[0], 16)
        self.assertEqual(self.call(24, 6, write_set, 99, root, leaf, overflow, ownership)[0], 16)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_stage_and_commit_new_overflow_value(self):
        database, cache, write_set, scratch, _, _ = self.make_value_tree("value-tree-large-put")
        root, leaf, overflow, ownership, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(HEADER))
        data = bytes(range(250)) * 20
        source, images = self.buffer(len(data)), self.buffer(2 * PAGE_SIZE)
        self.write(source, data)
        self.assertEqual(self.call(24, 8, write_set, 2, source, 0, len(data), root, leaf,
                                   overflow, ownership, scratch, encoded, images)[0], 16)
        self.assertEqual(self.call(24, 8, write_set, 1, source, 0, len(data), root, leaf,
                                   overflow, ownership, scratch, encoded, self.buffer())[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        left, right = self.buffer(), self.buffer()
        self.assertEqual(self.call(24, 20, write_set, 1, source, 0, 0, root, leaf,
                                   overflow, ownership, left, right, scratch, encoded, images)[0], 16)
        self.assertEqual(self.call(24, 20, write_set, 2, source, 0, len(data), root, leaf,
                                   overflow, ownership, left, right, scratch, encoded, images)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 20, write_set, 1, source, 0, len(data), root, leaf,
                                   overflow, ownership, left, right, scratch, encoded, images), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        indexes, replacements, new_ownership = self.buffer(16), self.buffer(4 * PAGE_SIZE), self.buffer(7)
        self.write(replacements, header(123, 7))
        self.assertEqual(self.call(6, 15, images, 0, replacements, 2 * PAGE_SIZE, 2 * PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(24, 2, write_set, 7, replacements, root, leaf, overflow, new_ownership), (0, 2))
        journal = self.open_journal("value-tree-large-put-temp")
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2403, scratch, indexes, replacements, 7,
                       root, leaf, overflow, new_ownership, value(str(self.root).encode()),
                       value(b"value-tree-large-put"), value(b"value-tree-large-put-temp"),
                       value(b"value-tree-large-put-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(len(data))
            self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, new_ownership, destination, 0),
                             (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, new_ownership),
                             (0, CAPACITY + 64))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_inline_delete_does_not_orphan_overflow(self):
        database, cache, write_set, _, _, _ = self.make_value_tree("value-tree-inline-delete")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.assertEqual(self.call(24, 9, write_set, 99, root, leaf, overflow, ownership), (0, 0))
        self.assertEqual(self.call(24, 9, write_set, 2, root, leaf, overflow, ownership)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 9, write_set, 1, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(24, 9, write_set, 1, root, leaf, overflow, ownership), (0, 0))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 1))
        self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, ownership), (0, CAPACITY + 64))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_validate_and_commit_shrink_after_overflow_removal(self):
        database, cache, write_set, scratch, _, _ = self.make_value_tree("value-tree-shrink")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        replacements = self.buffer(PAGE_SIZE)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(24, 10, write_set, 3, replacements, root, leaf, overflow, ownership)[0], 17)
        self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
        self.assertEqual(self.call(13, 6, leaf, 2), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
        replacements, indexes = self.buffer(2 * PAGE_SIZE), self.buffer(32)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        wrong_size = self.buffer(3 * PAGE_SIZE)
        self.write(wrong_size, header(123, 3))
        self.assertEqual(self.call(24, 10, write_set, 3, wrong_size, root, leaf, overflow, ownership)[0], 16)
        self.assertEqual(self.call(18, 6, write_set, 4), (0, 1))
        self.assertEqual(self.call(24, 10, write_set, 3, replacements, root, leaf, overflow, ownership), (0, 1))
        journal = self.open_journal("value-tree-shrink-temp")
        commit = self.loaded[24].gubid_lib_24_fn_11
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2404, scratch, indexes, replacements, 3, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-shrink"),
                       value(b"value-tree-shrink-temp"), value(b"value-tree-shrink-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(result.value, 1)
            _, write_set = self.call(18, 1, cache, 1)
            new_ownership = self.buffer(3)
            self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, new_ownership), (0, 1))
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, new_ownership), (0, 3))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_delete_staged_tail_chain_and_commit_shrink(self):
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree-tail-delete")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.write(source, b"c" * 64)
        self.assertEqual(self.call(20, 1, overflow, 0, source, 0, 64), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertEqual(self.call(24, 12, write_set, 1, root, leaf, overflow, ownership)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(24, 12, write_set, 2, root, leaf, overflow, ownership), (0, 3))
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        indexes, replacements = self.buffer(32), self.buffer(2 * PAGE_SIZE)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(24, 10, write_set, 3, replacements, root, leaf, overflow, ownership), (0, 1))
        journal = self.open_journal("value-tree-tail-delete-temp")
        commit = self.loaded[24].gubid_lib_24_fn_11
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2405, scratch, indexes, replacements, 3, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-tail-delete"),
                       value(b"value-tree-tail-delete-temp"), value(b"value-tree-tail-delete-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            new_ownership = self.buffer(3)
            self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, new_ownership), (0, 1))
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, new_ownership), (0, 3))
            self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, new_ownership)[0], 16)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_tail_deletion_accepts_out_of_order_chain(self):
        routing, leaf, scratch = (self.buffer() for _ in range(3))
        external = self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, CAPACITY + 128, 3, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 2, external, 0, HEADER, scratch), (0, 1))
        pages = [self.contents(routing), self.contents(leaf), self.fragment(5, b"a" * CAPACITY),
                 self.fragment(0, b"c" * 64), self.fragment(4, b"b" * 64)]
        database, cache = self.open_chain("value-tree-noncontiguous-delete", pages)
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(6)
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 1))
        source, destination = self.buffer(CAPACITY + 128), self.buffer(CAPACITY + 128)
        data = bytes(range(251)) * ((CAPACITY + 128) // 251 + 1)
        data = data[:CAPACITY + 128]
        self.write(source, data)
        self.assertEqual(self.call(24, 14, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, CAPACITY + 128), (0, 3))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0),
                         (0, len(data)))
        self.assertEqual(self.contents(destination, len(data)), data)
        self.assertEqual(self.call(24, 12, write_set, 2, root, leaf, overflow, ownership), (0, 3))
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        replacements = self.buffer(2 * PAGE_SIZE)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(24, 10, write_set, 3, replacements, root, leaf, overflow, ownership), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_equal_length_overwrite_random_chain_orders(self):
        rng = random.Random(4424)
        for count in range(1, 10):
            with self.subTest(count=count):
                order = list(range(3, 3 + count))
                rng.shuffle(order)
                routing, leaf, scratch, external = self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER)
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                self.assertEqual(self.call(23, 2, count, order[0], external), (0, 0))
                self.assertEqual(self.call(13, 5, leaf, 1, external, 0, HEADER, scratch), (0, 1))
                fragments = {}
                for position, page in enumerate(order):
                    following = order[position + 1] if position + 1 < count else 0
                    fragments[page] = self.fragment(following, bytes([position]))
                pages = [self.contents(routing), self.contents(leaf)]
                pages.extend(fragments[page] for page in sorted(fragments))
                database, cache = self.open_chain(f"value-tree-overwrite-order-{count}", pages)
                _, write_set = self.call(18, 1, cache, count + 1)
                root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(count + 3)
                source, destination = self.buffer(count), self.buffer(count)
                data = bytes(range(20, 20 + count))
                self.write(source, data)
                self.assertEqual(self.call(24, 14, write_set, 1, root, leaf, overflow, ownership,
                                           source, 0, count), (0, count))
                self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, ownership,
                                           destination, 0), (0, count))
                self.assertEqual(self.contents(destination, count), data)
                if count > 1:
                    self.assertEqual(self.call(24, 15, write_set, 1, root, leaf, overflow, ownership,
                                               source, 1, count - 1), (0, count))
                    self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, ownership,
                                               destination, 0), (0, count - 1))
                    self.assertEqual(self.contents(destination, count - 1), data[1:])
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_tail_deletion_rejects_chain_with_unrelated_tail(self):
        routing, leaf, scratch, external = self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for key, page in ((1, 3), (2, 4)):
            self.assertEqual(self.call(23, 2, 1, page, external), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain(
            "value-tree-unrelated-tail", [self.contents(routing), self.contents(leaf),
                                          self.fragment(0, b"a"), self.fragment(0, b"b")])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.assertEqual(self.call(24, 12, write_set, 1, root, leaf, overflow, ownership)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 1))
        self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, ownership), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_tail_deletion_rejects_insufficient_staging_capacity(self):
        database, cache, write_set, _, _, _ = self.make_value_tree("value-tree-full-delete")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 1)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.assertEqual(self.call(18, 4, write_set, 1, root), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 1, root), (0, 1))
        self.assertEqual(self.call(24, 12, write_set, 2, root, leaf, overflow, ownership)[0], 16)
        source = self.buffer(CAPACITY + 64)
        self.assertEqual(self.call(24, 14, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, CAPACITY + 64)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 1, root), (0, 1))
        self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, ownership), (0, CAPACITY + 64))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_replace_tail_overflow_with_inline_value_and_commit(self):
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree-tail-replace")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        self.write(source, b"z")
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        encoded = self.buffer(HEADER + 1)
        self.assertEqual(self.call(24, 13, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, 1, root, encoded)[0], 16)
        oversized = self.buffer(HEADER + PAGE_SIZE)
        self.assertEqual(self.call(24, 13, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, PAGE_SIZE, scratch, oversized)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, ownership), (0, CAPACITY + 64))
        self.assertEqual(self.call(24, 13, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, 1, scratch, encoded), (0, 3))
        replacements, indexes = self.buffer(2 * PAGE_SIZE), self.buffer(32)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(24, 10, write_set, 3, replacements, root, leaf, overflow, ownership), (0, 2))
        journal = self.open_journal("value-tree-tail-replace-temp")
        commit = self.loaded[24].gubid_lib_24_fn_11
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2406, scratch, indexes, replacements, 3, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-tail-replace"),
                       value(b"value-tree-tail-replace-temp"), value(b"value-tree-tail-replace-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            new_ownership, destination = self.buffer(3), self.buffer(3)
            self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, new_ownership, destination, 0),
                             (0, 1))
            self.assertEqual(self.contents(destination, 1), b"z")
            self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, new_ownership, destination, 0),
                             (0, 3))
            self.assertEqual(self.contents(destination, 3), b"one")
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_equal_length_overflow_overwrite_and_commit(self):
        database, cache, write_set, scratch, _, _ = self.make_value_tree("value-tree-overwrite")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        data = bytes(range(251)) * ((CAPACITY + 64) // 251 + 1)
        data = data[:CAPACITY + 64]
        source, destination = self.buffer(len(data) + 2), self.buffer(len(data))
        self.write(source, data, 1)
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertEqual(self.call(24, 14, write_set, 2, root, leaf, overflow, ownership,
                                   root, 0, len(data))[0], 16)
        self.assertEqual(self.call(24, 14, write_set, 2, root, leaf, overflow, ownership,
                                   source, 1, len(data) - 1)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(24, 14, write_set, 2, root, leaf, overflow, ownership,
                                   source, 1, len(data)), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0),
                         (0, len(data)))
        self.assertEqual(self.contents(destination, len(data)), data)
        journal = self.open_journal("value-tree-overwrite-temp")
        indexes, replacements = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        commit = self.loaded[24].gubid_lib_24_fn_5
        commit.argtypes = [ctypes.c_int64] * 10 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2407, scratch, indexes, replacements, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-overwrite"),
                       value(b"value-tree-overwrite-temp"), value(b"value-tree-overwrite-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0),
                             (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 3))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_equal_length_overwrite_skips_unrelated_pages(self):
        routing, leaf, scratch, external = self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for key, first, length in ((1, 3, 2), (2, 4, 1)):
            self.assertEqual(self.call(23, 2, length, first, external), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain(
            "value-tree-overwrite-gap", [self.contents(routing), self.contents(leaf),
                                         self.fragment(5, b"a"), self.fragment(0, b"x"),
                                         self.fragment(0, b"b")])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(6)
        source, destination = self.buffer(2), self.buffer(2)
        self.write(source, b"yz")
        self.assertEqual(self.call(24, 14, write_set, 1, root, leaf, overflow, ownership, source, 0, 2), (0, 2))
        self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, ownership, destination, 0), (0, 2))
        self.assertEqual(self.contents(destination, 2), b"yz")
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0), (0, 1))
        self.assertEqual(self.contents(destination, 1), b"x")
        self.assertEqual(self.call(24, 15, write_set, 1, root, leaf, overflow, ownership, source, 1, 1), (0, 2))
        self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, ownership, destination, 0), (0, 1))
        self.assertEqual(self.contents(destination, 1), b"z")
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0), (0, 1))
        self.assertEqual(self.contents(destination, 1), b"x")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_resize_overflow_value_within_owned_pages(self):
        database, cache, write_set, scratch, _, _ = self.make_value_tree("value-tree-resize-value")
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(5)
        source, destination = self.buffer(2 * CAPACITY + 1), self.buffer(2 * CAPACITY)
        self.assertEqual(self.call(24, 15, write_set, 2, root, leaf, overflow, ownership, source, 0, 7)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        data = (bytes(range(251)) * (2 * CAPACITY // 251 + 1))[:2 * CAPACITY]
        self.write(source, data)
        self.assertEqual(self.call(24, 15, write_set, 2, root, leaf, overflow, ownership, source, 0, 0)[0], 16)
        self.assertEqual(self.call(24, 15, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, 2 * CAPACITY + 1)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 15, write_set, 2, root, leaf, overflow, ownership, source, 0, 7), (0, 2))
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0), (0, 7))
        self.assertEqual(self.contents(destination, 7), data[:7])
        self.assertEqual(self.call(24, 15, write_set, 2, root, leaf, overflow, ownership,
                                   source, 0, 2 * CAPACITY), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0),
                         (0, 2 * CAPACITY))
        self.assertEqual(self.contents(destination, 2 * CAPACITY), data)
        journal = self.open_journal("value-tree-resize-value-temp")
        indexes, replacements = self.buffer(24), self.buffer(3 * PAGE_SIZE)
        commit = self.loaded[24].gubid_lib_24_fn_5
        commit.argtypes = [ctypes.c_int64] * 10 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2408, scratch, indexes, replacements, root, leaf, overflow,
                       ownership, value(str(self.root).encode()), value(b"value-tree-resize-value"),
                       value(b"value-tree-resize-value-temp"), value(b"value-tree-resize-value-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, ownership, destination, 0),
                             (0, 2 * CAPACITY))
            self.assertEqual(self.contents(destination, 2 * CAPACITY), data)
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 3))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_split_inline_value_preserving_overflow_and_commit_growth(self):
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree-split-inline")
        root, leaf, overflow, ownership, left, right, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
            self.buffer(), self.buffer(), self.buffer(HEADER + 1))
        self.write(source, b"z")
        arguments = (source, 0, 1, 1, root, leaf, overflow, ownership, left, right, scratch, encoded)
        self.assertEqual(self.call(24, 16, write_set, 2, *arguments)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 16, write_set, 3, source, 0, 1, 0,
                                   root, leaf, overflow, ownership, left, right, scratch, encoded)[0], 18)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 16, write_set, 3, *arguments), (0, 5))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        indexes, replacements, new_ownership = self.buffer(24), self.buffer(4 * PAGE_SIZE), self.buffer(6)
        self.write(replacements, header(123, 6))
        self.write(replacements, self.contents(right), 3 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 6, replacements, root, leaf, overflow, new_ownership), (0, 3))
        journal = self.open_journal("value-tree-split-inline-temp")
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2409, scratch, indexes, replacements, 6, root, leaf, overflow,
                       new_ownership, value(str(self.root).encode()), value(b"value-tree-split-inline"),
                       value(b"value-tree-split-inline-temp"), value(b"value-tree-split-inline-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(CAPACITY + 64)
            for key, expected in ((1, b"one"), (2, b"a" * CAPACITY + b"b" * 64), (3, b"z")):
                self.assertEqual(self.call(24, 7, write_set, key, root, leaf, overflow, new_ownership,
                                           destination, 0), (0, len(expected)))
                self.assertEqual(self.contents(destination, len(expected)), expected)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_split_full_tagged_leaf(self):
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree-full-split")
        root, leaf, overflow, ownership, left, right, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
            self.buffer(), self.buffer(), self.buffer(HEADER + 400))
        self.write(source, b"v" * 400)
        for key in range(3, 11):
            self.assertEqual(self.call(24, 18, write_set, key, source, 0, 400, root, leaf,
                                       overflow, ownership, left, right, scratch, encoded), (0, 0))
        self.assertEqual(self.call(24, 4, write_set, 11, source, 0, 400, root, leaf,
                                   overflow, ownership, scratch, encoded)[0], 16)
        self.assertEqual(self.call(24, 17, write_set, 2, 400, root, leaf, overflow, ownership)[0], 16)
        error, pivot = self.call(24, 17, write_set, 11, 400, root, leaf, overflow, ownership)
        self.assertEqual(error, 0)
        self.assertGreater(pivot, 0)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(24, 18, write_set, 11, source, 0, 400,
                                   root, leaf, overflow, ownership, left, right, scratch, encoded), (0, 5))
        replacements, new_ownership = self.buffer(4 * PAGE_SIZE), self.buffer(6)
        self.write(replacements, header(123, 6))
        self.write(replacements, self.contents(right), 3 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 6, replacements, root, leaf, overflow, new_ownership),
                         (0, 11))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_automatic_inline_put_reuses_deleted_slot(self):
        database, cache, write_set, scratch, source, _ = self.make_value_tree("value-tree-auto-inline")
        root, leaf, overflow, ownership, left, right, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
            self.buffer(), self.buffer(), self.buffer(HEADER + 1))
        self.write(source, b"z")
        self.assertEqual(self.call(24, 9, write_set, 1, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(24, 18, write_set, 2, source, 0, 1, root, leaf,
                                   overflow, ownership, left, right, scratch, encoded)[0], 16)
        self.assertEqual(self.call(24, 18, write_set, 3, source, 0, 1, root, leaf,
                                   overflow, ownership, left, left, scratch, encoded)[0], 16)
        self.assertEqual(self.call(24, 18, write_set, 3, source, 0, 1, root, leaf,
                                   overflow, ownership, left, right, scratch, encoded), (0, 0))
        self.assertEqual(self.call(24, 18, write_set, 3, source, 0, 1, root, leaf,
                                   overflow, ownership, left, right, scratch, encoded), (0, 0))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_split_overflow_put_and_commit_growth(self):
        database, cache, write_set, scratch, small, _ = self.make_value_tree("value-tree-overflow-split")
        root, leaf, overflow, ownership, left, right = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(), self.buffer())
        self.write(small, b"v" * 400)
        encoded_inline = self.buffer(HEADER + 400)
        for key in range(3, 11):
            self.assertEqual(self.call(24, 4, write_set, key, small, 0, 400, root, leaf,
                                       overflow, ownership, scratch, encoded_inline), (0, 2))
        self.assertEqual(self.call(24, 4, write_set, 11, small, 0, 200, root, leaf, overflow, ownership,
                                   scratch, self.buffer(HEADER + 200)), (0, 2))
        data = (bytes(range(251)) * 20)[:5000]
        source, images, envelope = self.buffer(len(data)), self.buffer(2 * PAGE_SIZE), self.buffer(HEADER)
        self.write(source, data)
        self.assertEqual(self.call(24, 8, write_set, 12, source, 0, len(data), root, leaf, overflow, ownership,
                                   scratch, envelope, images)[0], 16)
        self.assertEqual(self.call(24, 19, write_set, 12, source, 0, len(data), 0, root, leaf, overflow,
                                   ownership, left, right, scratch, envelope, images)[0], 18)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership), (0, 11))
        self.assertEqual(self.call(24, 20, write_set, 12, source, 0, len(data), root, leaf, overflow,
                                   ownership, left, right, scratch, envelope, images), (0, 3))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        indexes, replacements, new_ownership = self.buffer(24), self.buffer(6 * PAGE_SIZE), self.buffer(8)
        self.write(replacements, header(123, 8))
        self.write(replacements, self.contents(right), 3 * PAGE_SIZE)
        self.write(replacements, self.contents(images, 2 * PAGE_SIZE), 4 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 8, replacements, root, leaf, overflow, new_ownership),
                         (0, 12))
        journal = self.open_journal("value-tree-overflow-split-temp")
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2410, scratch, indexes, replacements, 8, root, leaf, overflow,
                       new_ownership, value(str(self.root).encode()), value(b"value-tree-overflow-split"),
                       value(b"value-tree-overflow-split-temp"), value(b"value-tree-overflow-split-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(len(data))
            self.assertEqual(self.call(24, 7, write_set, 12, root, leaf, overflow, new_ownership,
                                       destination, 0), (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(24, 6, write_set, 2, root, leaf, overflow, new_ownership),
                             (0, CAPACITY + 64))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_merge_tail_leaf_in_either_route_position(self):
        for tail_is_left in (False, True):
            with self.subTest(tail_is_left=tail_is_left):
                routing, left, right, scratch, source = (self.buffer() for _ in range(5))
                external, inline = self.buffer(HEADER), self.buffer(HEADER + 1)
                left_id, right_id = (4, 2) if tail_is_left else (2, 4)
                self.assertEqual(self.call(14, 1, routing, left_id), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, right_id), (0, 0))
                self.assertEqual(self.call(13, 10, left), (0, 0))
                self.assertEqual(self.call(13, 10, right), (0, 0))
                self.assertEqual(self.call(23, 2, 1, 3, external), (0, 0))
                self.write(source, b"z")
                self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
                self.assertEqual(self.call(13, 5, left, 1, external, 0, HEADER, scratch), (0, 1))
                self.assertEqual(self.call(13, 5, right, 51, inline, 0, HEADER + 1, scratch), (0, 1))
                leaves = {left_id: self.contents(left), right_id: self.contents(right)}
                name = f"value-tree-merge-{int(tail_is_left)}"
                database, cache = self.open_chain(name, [self.contents(routing), leaves[2],
                                                          self.fragment(0, b"x"), leaves[4]])
                _, write_set = self.call(18, 1, cache, 2)
                root, left, right, overflow, ownership, merged = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer())
                self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
                self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
                self.assertEqual(self.call(24, 21, write_set, 51, root, left, right, overflow, ownership, merged)[0],
                                 16)
                self.assertEqual(self.call(18, 3, write_set), (0, 1))
                if tail_is_left:
                    self.assertEqual(self.call(24, 25, write_set, 1, root, left, right, overflow, ownership,
                                               merged, self.buffer(), self.buffer(24), self.buffer(),
                                               self.buffer(), self.buffer(HEADER)), (0, 4))
                else:
                    self.assertEqual(self.call(24, 21, write_set, 1, root, left, right, overflow, ownership,
                                               merged), (0, 4))
                self.assertEqual(self.call(18, 3, write_set), (0, 2))
                indexes, replacements = self.buffer(32), self.buffer(3 * PAGE_SIZE)
                self.write(replacements, header(123, 4))
                self.assertEqual(self.call(24, 10, write_set, 4, replacements, root, left, overflow, ownership),
                                 (0, 2))
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_11
                commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2411, scratch, indexes, replacements, 4, root, left,
                               overflow, ownership, value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    _, write_set = self.call(18, 1, cache, 1)
                    new_ownership, destination = self.buffer(4), self.buffer(1)
                    for key, expected in ((1, b"x"), (51, b"z")):
                        self.assertEqual(self.call(24, 7, write_set, key, root, left, overflow, new_ownership,
                                                   destination, 0), (0, 1))
                        self.assertEqual(self.contents(destination, 1), expected)
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_merge_rejects_overflow_tail_without_changing_set(self):
        routing, left, right, scratch, external = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 4, external), (0, 0))
        self.assertEqual(self.call(13, 5, left, 1, external, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-merge-overflow-tail",
                                          [self.contents(routing), self.contents(left), self.contents(right),
                                           self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 2)
        root, left, right, overflow, ownership, merged = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer())
        self.assertEqual(self.call(24, 21, write_set, 1, root, left, right, overflow, ownership, merged)[0], 16)
        self.assertEqual(self.call(24, 22, write_set, 1, root, left, right, overflow, ownership,
                                   merged, self.buffer())[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 6, write_set, 1, root, left, overflow, ownership), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_merge_relocates_unrelated_tail_leaf(self):
        for route_ids in ((2, 3, 5), (3, 2, 5), (5, 2, 3)):
            with self.subTest(route_ids=route_ids):
                routing, scratch, source, external, inline = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER), self.buffer(HEADER + 1))
                leaves = [self.buffer() for _ in route_ids]
                self.assertEqual(self.call(14, 1, routing, route_ids[0]), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, route_ids[1]), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 1, 100, route_ids[2]), (0, 0))
                self.write(source, b"z")
                self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
                self.assertEqual(self.call(23, 2, 1, 4, external), (0, 0))
                for index, leaf in enumerate(leaves):
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    value_buffer, size = (external, HEADER) if index == 0 else (inline, HEADER + 1)
                    self.assertEqual(self.call(13, 5, leaf, 1 + index * 50,
                                               value_buffer, 0, size, scratch), (0, 1))
                images = {page: self.contents(leaf) for page, leaf in zip(route_ids, leaves)}
                name = "value-tree-relocate-" + "-".join(map(str, route_ids))
                database, cache = self.open_chain(name, [self.contents(routing), images[2], images[3],
                                                          self.fragment(0, b"x"), images[5]])
                _, write_set = self.call(18, 1, cache, 3)
                root, left, right, overflow, ownership, merged, tail = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(),
                    self.buffer(6), self.buffer(), self.buffer())
                self.assertEqual(self.call(18, 4, write_set, 5, tail), (0, 0))
                self.assertEqual(self.call(18, 5, write_set, 5, tail), (0, 1))
                left_key = 51 if route_ids[0] == 5 else 1
                if route_ids == (5, 2, 3):
                    self.assertEqual(self.call(24, 25, write_set, left_key, root, left, right, overflow, ownership,
                                               merged, tail, self.buffer(24), self.buffer(), self.buffer(),
                                               self.buffer(HEADER)), (0, 5))
                else:
                    self.assertEqual(self.call(24, 22, write_set, left_key, root, left, right, overflow,
                                               ownership, merged, tail), (0, 5))
                self.assertEqual(self.call(18, 3, write_set), (0, 3))
                indexes, replacements = self.buffer(40), self.buffer(4 * PAGE_SIZE)
                self.write(replacements, header(123, 5))
                self.assertEqual(self.call(24, 10, write_set, 5, replacements, root, left, overflow, ownership),
                                 (0, 3))
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_11
                commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2412, scratch, indexes, replacements, 5, root, left,
                               overflow, ownership, value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    _, write_set = self.call(18, 1, cache, 1)
                    new_ownership, destination = self.buffer(5), self.buffer(1)
                    for key, expected in ((1, b"x"), (51, b"z"), (101, b"z")):
                        self.assertEqual(self.call(24, 7, write_set, key, root, left, overflow, new_ownership,
                                                   destination, 0), (0, 1))
                        self.assertEqual(self.contents(destination, 1), expected)
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_find_tail_overflow_owner_and_predecessor(self):
        database, cache, write_set, _, _, _ = self.make_value_tree("value-tree-tail-owner")
        root, leaf, overflow, ownership, output = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(24))
        self.assertEqual(self.call(24, 23, write_set, root, leaf, overflow, ownership, output), (0, 4))
        for offset, expected in ((0, 2), (8, 2), (16, 3)):
            self.assertEqual(self.call(9, 14, output, offset), (0, expected))
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_find_tail_first_fragment_or_reject_tail_leaf(self):
        routing, leaf, scratch, external = self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 3, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 7, external, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-first-tail",
                                          [self.contents(routing), self.contents(leaf), self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 1)
        root, leaf, overflow, ownership, output = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(24))
        self.assertEqual(self.call(24, 23, write_set, root, leaf, overflow, ownership, output), (0, 3))
        for offset, expected in ((0, 2), (8, 7), (16, 0)):
            self.assertEqual(self.call(9, 14, output, offset), (0, expected))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain("value-tree-leaf-tail", [self.contents(routing), self.contents(leaf)])
        _, write_set = self.call(18, 1, cache, 1)
        ownership = self.buffer(3)
        before = self.contents(output, 24)
        self.assertEqual(self.call(24, 23, write_set, root, leaf, overflow, ownership, output)[0], 16)
        self.assertEqual(self.contents(output, 24), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_merge_relocates_tail_overflow_and_updates_owner(self):
        for owner_index, has_predecessor in ((0, False), (1, False), (2, False), (0, True), (2, True)):
            with self.subTest(owner_index=owner_index, has_predecessor=has_predecessor):
                routing, scratch, source, external, inline = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER), self.buffer(HEADER + 1))
                leaves = [self.buffer() for _ in range(3)]
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 1, 100, 4), (0, 0))
                self.write(source, b"z")
                self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
                self.assertEqual(self.call(23, 2, 2 if has_predecessor else 1, 5, external), (0, 0))
                for index, leaf in enumerate(leaves):
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                    value_buffer, size = (external, HEADER) if index == owner_index else (inline, HEADER + 1)
                    self.assertEqual(self.call(13, 5, leaf, 1 + index * 50,
                                               value_buffer, 0, size, scratch), (0, 1))
                pages = [self.contents(routing), *(self.contents(leaf) for leaf in leaves)]
                if has_predecessor:
                    pages.append(self.fragment(6, b"x"))
                pages.append(self.fragment(0, b"y"))
                name = f"value-tree-overflow-move-{owner_index}-{int(has_predecessor)}"
                database, cache = self.open_chain(name, pages)
                _, write_set = self.call(18, 1, cache, 4)
                root, left, right, overflow, ownership, merged, tail, owner_info, auxiliary, work, envelope = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(len(pages) + 1),
                    self.buffer(), self.buffer(), self.buffer(24), self.buffer(), self.buffer(), self.buffer(HEADER))
                old_count = len(pages) + 1
                if owner_index == 2 and not has_predecessor:
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    _, write_set = self.call(18, 1, cache, 3)
                    self.assertEqual(self.call(24, 24, write_set, 1, root, left, right, overflow, ownership,
                                               merged, tail, owner_info, auxiliary, work, envelope)[0], 16)
                    self.assertEqual(self.call(18, 3, write_set), (0, 0))
                    self.assertEqual(self.call(24, 1, write_set, root, left, overflow, ownership), (0, 3))
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    _, write_set = self.call(18, 1, cache, 4)
                self.assertEqual(self.call(18, 4, write_set, old_count - 1, tail), (0, 0))
                self.assertEqual(self.call(18, 5, write_set, old_count - 1, tail), (0, 1))
                if has_predecessor:
                    self.assertEqual(self.call(18, 4, write_set, 5, auxiliary), (0, 0))
                    self.assertEqual(self.call(18, 5, write_set, 5, auxiliary), (0, 1))
                operation = 25 if owner_index == 2 else 24
                self.assertEqual(self.call(24, operation, write_set, 1, root, left, right, overflow, ownership,
                                           merged, tail, owner_info, auxiliary, work, envelope), (0, old_count - 1))
                staged_count = 4 if has_predecessor or owner_index == 2 else 3
                self.assertEqual(self.call(18, 3, write_set), (0, staged_count))
                indexes = self.buffer(8 * (staged_count + 2))
                replacements = self.buffer((staged_count + 1) * PAGE_SIZE)
                self.write(replacements, header(123, old_count - 1))
                self.assertEqual(self.call(24, 10, write_set, old_count - 1, replacements,
                                           root, left, overflow, ownership), (0, 3))
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_11
                commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2413, scratch, indexes, replacements, old_count - 1,
                               root, left, overflow, ownership, value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    _, write_set = self.call(18, 1, cache, 1)
                    new_ownership, destination = self.buffer(old_count - 1), self.buffer(2)
                    for index, key in enumerate((1, 51, 101)):
                        expected = (b"xy" if has_predecessor else b"y") if index == owner_index else b"z"
                        self.assertEqual(self.call(24, 7, write_set, key, root, left, overflow, new_ownership,
                                                   destination, 0), (0, len(expected)))
                        self.assertEqual(self.contents(destination, len(expected)), expected)
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_delete_and_merge_is_atomic_with_overflow_tail(self):
        routing, left, right, scratch, source, external, inline = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER), self.buffer(HEADER + 1))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 4, external), (0, 0))
        self.write(source, b"z")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(13, 5, left, 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, right, 51, inline, 0, HEADER + 1, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-delete-merge",
                                          [self.contents(routing), self.contents(left), self.contents(right),
                                           self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 2)
        root, left, right, overflow, ownership, merged, tail, owner_info, auxiliary, work, envelope = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
            self.buffer(), self.buffer(), self.buffer(24), self.buffer(), self.buffer(), self.buffer(HEADER))
        buffers = (root, left, right, overflow, ownership, merged, tail, owner_info, auxiliary, work, envelope)
        self.assertEqual(self.call(24, 26, write_set, 1, 51, *buffers)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 6, write_set, 51, root, left, overflow, ownership), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        for key in (1, 52):
            self.assertEqual(self.call(24, 26, write_set, 1, key, *buffers)[0], 16)
            self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 27, write_set, 52, *buffers), (0, 0))
        self.assertEqual(self.call(24, 27, write_set, 1, *buffers)[0], 16)
        self.assertEqual(self.call(24, 27, write_set, 51, *buffers), (0, 4))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        indexes, replacements = self.buffer(40), self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(24, 10, write_set, 4, replacements, root, left, overflow, ownership), (0, 1))
        journal = self.open_journal("value-tree-delete-merge-temp")
        commit = self.loaded[24].gubid_lib_24_fn_11
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2414, scratch, indexes, replacements, 4, root, left,
                       overflow, ownership, value(str(self.root).encode()), value(b"value-tree-delete-merge"),
                       value(b"value-tree-delete-merge-temp"), value(b"value-tree-delete-merge-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            new_ownership, destination = self.buffer(4), self.buffer(1)
            self.assertEqual(self.call(24, 7, write_set, 1, root, left, overflow, new_ownership, destination, 0),
                             (0, 1))
            self.assertEqual(self.contents(destination, 1), b"x")
            self.assertEqual(self.call(24, 6, write_set, 51, root, left, overflow, new_ownership)[0], 16)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_automatic_delete_without_merge(self):
        database, cache, write_set, _, _, _ = self.make_value_tree("value-tree-auto-delete")
        buffers = (self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
                   self.buffer(), self.buffer(), self.buffer(24), self.buffer(), self.buffer(), self.buffer(HEADER))
        self.assertEqual(self.call(24, 27, write_set, 99, *buffers), (0, 0))
        self.assertEqual(self.call(24, 27, write_set, 2, *buffers)[0], 16)
        self.assertEqual(self.call(24, 27, write_set, 1, *buffers), (0, 1))
        self.assertEqual(self.call(24, 1, write_set, buffers[0], buffers[1], buffers[3], buffers[4]), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_automatic_delete_chooses_fitting_left_neighbor(self):
        routing, scratch, source, short, large = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER + 1), self.buffer(HEADER + 400))
        leaves = [self.buffer() for _ in range(3)]
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 1, 100, 4), (0, 0))
        self.write(source, b"v" * 400)
        self.assertEqual(self.call(23, 1, source, 0, 1, short), (0, 0))
        self.assertEqual(self.call(23, 1, source, 0, 400, large), (0, 0))
        for leaf in leaves:
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for leaf, key, encoded, size in ((leaves[0], 1, short, HEADER + 1),
                                         (leaves[1], 51, short, HEADER + 1),
                                         (leaves[1], 52, large, HEADER + 400)):
            self.assertEqual(self.call(13, 5, leaf, key, encoded, 0, size, scratch), (0, 1))
        for key in range(101, 109):
            self.assertEqual(self.call(13, 5, leaves[2], key, large, 0, HEADER + 400, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-auto-delete-left",
                                          [self.contents(routing), *(self.contents(leaf) for leaf in leaves)])
        _, write_set = self.call(18, 1, cache, 3)
        root, left, right, overflow, ownership, merged, tail, owner_info, auxiliary, work, envelope = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
            self.buffer(), self.buffer(), self.buffer(24), self.buffer(), self.buffer(), self.buffer(HEADER))
        self.assertEqual(self.call(24, 27, write_set, 51, root, left, right, overflow, ownership,
                                   merged, tail, owner_info, auxiliary, work, envelope), (0, 4))
        replacements = self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(24, 10, write_set, 4, replacements, root, left, overflow, ownership), (0, 10))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    @unittest.skipIf(os.name == "nt", "Windows journal publication is unsupported")
    def test_randomized_tagged_edits_commit_and_reopen(self):
        rng = random.Random(27024)
        routing, leaf, scratch = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        name = "value-tree-random-edits"
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf)])
        root, leaf, overflow, left, right, tail, owner_info, auxiliary, work, envelope = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(), self.buffer(24), self.buffer(), self.buffer(), self.buffer(HEADER))
        model = {}
        keys = list(range(1, 26))
        rng.shuffle(keys)
        actions = [("overflow", 50)] + [("put", key) for key in keys]
        rng.shuffle(keys)
        actions += [("delete", key) for key in keys[:20]]
        growths = shrinks = 0
        for step, (action, key) in enumerate(actions):
            with self.subTest(step=step, action=action, key=key):
                _, old_count = self.call(11, 6, cache)
                _, write_set = self.call(18, 1, cache, 8)
                ownership = self.buffer(old_count)
                appended = b""
                new_count = old_count
                if action == "overflow":
                    data = bytes(range(250)) * 20
                    source, images = self.buffer(len(data)), self.buffer(2 * PAGE_SIZE)
                    self.write(source, data)
                    error, delta = self.call(24, 20, write_set, key, source, 0, len(data), root, leaf, overflow,
                                             ownership, left, right, scratch, envelope, images)
                    self.assertEqual(error, 0)
                    self.assertIn(delta, (2, 3))
                    appended = (self.contents(right) if delta == 3 else b"") + self.contents(images, 2 * PAGE_SIZE)
                    new_count += delta
                    model[key] = data
                elif action == "put":
                    data = bytes([key]) * 300
                    source, encoded = self.buffer(len(data)), self.buffer(HEADER + len(data))
                    self.write(source, data)
                    error, appended_page = self.call(24, 18, write_set, key, source, 0, len(data), root, leaf,
                                                     overflow, ownership, left, right, scratch, encoded)
                    self.assertEqual(error, 0)
                    if appended_page:
                        self.assertEqual(appended_page, old_count)
                        new_count += 1
                        appended = self.contents(right)
                    model[key] = data
                else:
                    error, outcome = self.call(24, 27, write_set, key, root, leaf, right, overflow, ownership,
                                               left, tail, owner_info, auxiliary, work, envelope)
                    self.assertEqual(error, 0)
                    self.assertGreater(outcome, 0)
                    if outcome > 1:
                        new_count = outcome
                    del model[key]
                _, staged = self.call(18, 3, write_set)
                growths += new_count > old_count
                shrinks += new_count < old_count
                journal_name = f"{name}-temp-{step}"
                journal = self.open_journal(journal_name)
                result = ctypes.c_int64(-1)
                if new_count == old_count:
                    indexes, replacements = self.buffer(8 * staged), self.buffer(PAGE_SIZE * staged)
                    commit = self.loaded[24].gubid_lib_24_fn_5
                    commit.argtypes = [ctypes.c_int64] * 10 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                    commit.restype = ctypes.c_int64
                    error = commit(write_set, journal, 3000 + step, scratch, indexes, replacements, root, leaf,
                                   overflow, ownership, value(str(self.root).encode()), value(name.encode()),
                                   value(journal_name.encode()), value(f"{name}-journal".encode()), ctypes.byref(result))
                else:
                    growing = new_count > old_count
                    journal_entries = 1 + staged + (0 if growing else old_count - new_count)
                    replacement_pages = 1 + staged + (new_count - old_count if growing else 0)
                    indexes, replacements = self.buffer(8 * journal_entries), self.buffer(PAGE_SIZE * replacement_pages)
                    self.write(replacements, header(123, new_count))
                    if growing:
                        self.write(replacements, appended, (1 + staged) * PAGE_SIZE)
                    validation_ownership = self.buffer(new_count) if growing else ownership
                    commit = self.loaded[24].gubid_lib_24_fn_3 if growing else self.loaded[24].gubid_lib_24_fn_11
                    commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                    commit.restype = ctypes.c_int64
                    error = commit(write_set, journal, 3000 + step, scratch, indexes, replacements, new_count,
                                   root, leaf, overflow, validation_ownership, value(str(self.root).encode()),
                                   value(name.encode()), value(journal_name.encode()),
                                   value(f"{name}-journal".encode()), ctypes.byref(result))
                self.assertEqual(error, 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.assertEqual(self.call(11, 6, cache), (0, new_count))
                _, check_set = self.call(18, 1, cache, 1)
                check_ownership = self.buffer(new_count)
                self.assertEqual(self.call(24, 1, check_set, root, leaf, overflow, check_ownership), (0, len(model)))
                for existing, expected in model.items():
                    self.assertEqual(self.call(24, 6, check_set, existing, root, leaf, overflow, check_ownership),
                                     (0, len(expected)))
                self.assertEqual(self.call(18, 2, check_set), (0, 0))
        self.assertGreater(growths, 1)
        self.assertGreater(shrinks, 0)
        self.close_chain(database, cache)
        handle = ctypes.c_int64()
        self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
            value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
        database = handle.value
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        error, cache = self.call(11, 1, database, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, check_set = self.call(18, 1, cache, 1)
        _, pages = self.call(11, 6, cache)
        ownership, destination = self.buffer(pages), self.buffer(5000)
        for key, expected in model.items():
            self.assertEqual(self.call(24, 7, check_set, key, root, leaf, overflow, ownership, destination, 0),
                             (0, len(expected)))
            self.assertEqual(self.contents(destination, len(expected)), expected)
        self.assertEqual(self.call(18, 2, check_set), (0, 0))
        self.close_chain(database, cache)

    def test_compact_delete_non_tail_overflow_chain(self):
        routing, left, right, scratch, source, external, inline = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER), self.buffer(HEADER + 1))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 7), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        for key, first in ((1, 3), (2, 4)):
            self.assertEqual(self.call(23, 2, 2, first, external), (0, 0))
            self.assertEqual(self.call(13, 5, left, key, external, 0, HEADER, scratch), (0, 1))
        self.write(source, b"z")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(13, 5, right, 51, inline, 0, HEADER + 1, scratch), (0, 1))
        database, cache = self.open_chain(
            "value-tree-compact-delete", [self.contents(routing), self.contents(left),
                                          self.fragment(5, b"a"), self.fragment(6, b"x"),
                                          self.fragment(0, b"b"), self.fragment(0, b"r"),
                                          self.contents(right)])
        _, write_set = self.call(18, 1, cache, 4)
        root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(8)
        self.assertEqual(self.call(24, 28, write_set, 1, root, leaf, overflow, ownership, scratch)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 5)
        self.write(source, b"q")
        self.assertEqual(self.call(20, 1, overflow, 6, source, 0, 1), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 7, leaf), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 7, leaf), (0, 1))
        large, encoded = self.buffer(PAGE_SIZE), self.buffer(HEADER + PAGE_SIZE)
        self.assertEqual(self.call(24, 29, write_set, 1, root, leaf, overflow, ownership, scratch,
                                   large, 0, PAGE_SIZE, encoded)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, ownership), (0, 2))
        self.assertEqual(self.call(24, 28, write_set, 1, root, leaf, overflow, ownership, scratch), (0, 6))
        self.assertEqual(self.call(18, 3, write_set), (0, 5))
        indexes, replacements = self.buffer(64), self.buffer(6 * PAGE_SIZE)
        self.write(replacements, header(123, 6))
        self.assertEqual(self.call(24, 10, write_set, 6, replacements, root, leaf, overflow, ownership), (0, 2))
        journal = self.open_journal("value-tree-compact-delete-temp")
        commit = self.loaded[24].gubid_lib_24_fn_11
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2415, scratch, indexes, replacements, 6, root, leaf,
                       overflow, ownership, value(str(self.root).encode()), value(b"value-tree-compact-delete"),
                       value(b"value-tree-compact-delete-temp"), value(b"value-tree-compact-delete-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            new_ownership, destination = self.buffer(6), self.buffer(2)
            for key, expected in ((2, b"qr"), (51, b"z")):
                self.assertEqual(self.call(24, 7, write_set, key, root, leaf, overflow, new_ownership,
                                           destination, 0), (0, len(expected)))
                self.assertEqual(self.contents(destination, len(expected)), expected)
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, new_ownership)[0], 16)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_compact_delete_randomized_page_ownership(self):
        rng = random.Random(282824)
        values = {1: b"ab", 2: b"cde", 51: b"f"}
        for iteration in range(6):
            with self.subTest(iteration=iteration):
                slots = list(range(2, 10))
                rng.shuffle(slots)
                leaf_ids, chains = slots[:2], {1: slots[2:4], 2: slots[4:7], 51: slots[7:8]}
                routing, scratch, external = self.buffer(), self.buffer(), self.buffer(HEADER)
                leaves = [self.buffer(), self.buffer()]
                self.assertEqual(self.call(14, 1, routing, leaf_ids[0]), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, leaf_ids[1]), (0, 0))
                for leaf in leaves:
                    self.assertEqual(self.call(13, 10, leaf), (0, 0))
                images = {leaf_ids[index]: leaf for index, leaf in enumerate(leaves)}
                for key, data in values.items():
                    self.assertEqual(self.call(23, 2, len(data), chains[key][0], external), (0, 0))
                    self.assertEqual(self.call(13, 5, leaves[0 if key < 50 else 1], key,
                                               external, 0, HEADER, scratch), (0, 1))
                page_bytes = {page: self.contents(buffer) for page, buffer in images.items()}
                for key, pages in chains.items():
                    for index, page in enumerate(pages):
                        following = pages[index + 1] if index + 1 < len(pages) else 0
                        page_bytes[page] = self.fragment(following, values[key][index:index + 1])
                name = f"value-tree-compact-random-{iteration}"
                database, cache = self.open_chain(
                    name, [self.contents(routing), *(page_bytes[page] for page in range(2, 10))])
                deleted = (1, 2, 51)[iteration % 3]
                old_count, new_count = 10, 10 - len(chains[deleted])
                _, write_set = self.call(18, 1, cache, new_count - 1)
                root, leaf, overflow, ownership = self.buffer(), self.buffer(), self.buffer(), self.buffer(old_count)
                for page in rng.sample(list(range(2, old_count)), 2):
                    self.assertEqual(self.call(18, 4, write_set, page, overflow), (0, 0))
                    self.assertEqual(self.call(18, 5, write_set, page, overflow), (0, 1))
                replace = iteration % 2 == 1
                if replace:
                    replacement, encoded = self.buffer(3), self.buffer(HEADER + 3)
                    self.write(replacement, b"new")
                    self.assertEqual(self.call(24, 29, write_set, deleted, root, leaf, overflow, ownership,
                                               scratch, replacement, 0, 3, encoded), (0, new_count))
                else:
                    self.assertEqual(self.call(24, 28, write_set, deleted, root, leaf, overflow, ownership, scratch),
                                     (0, new_count))
                staged = new_count - 1
                self.assertEqual(self.call(18, 3, write_set), (0, staged))
                indexes, replacements = self.buffer(8 * old_count), self.buffer(PAGE_SIZE * new_count)
                self.write(replacements, header(123, new_count))
                self.assertEqual(self.call(24, 10, write_set, new_count, replacements, root, leaf, overflow, ownership),
                                 (0, 3 if replace else 2))
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_11
                commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2500 + iteration, scratch, indexes, replacements, new_count,
                               root, leaf, overflow, ownership, value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if not error:
                    _, write_set = self.call(18, 1, cache, 1)
                    new_ownership, destination = self.buffer(new_count), self.buffer(3)
                    for key, expected in values.items():
                        if key == deleted:
                            if replace:
                                self.assertEqual(self.call(24, 7, write_set, key, root, leaf, overflow, new_ownership,
                                                           destination, 0), (0, 3))
                                self.assertEqual(self.contents(destination, 3), b"new")
                            else:
                                self.assertEqual(self.call(24, 6, write_set, key, root, leaf, overflow,
                                                           new_ownership)[0], 16)
                        else:
                            self.assertEqual(self.call(24, 7, write_set, key, root, leaf, overflow, new_ownership,
                                                       destination, 0), (0, len(expected)))
                            self.assertEqual(self.contents(destination, len(expected)), expected)
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_ordered_keys_include_staged_changes(self):
        routing, left, right, scratch, source, inline, external = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER + 1), self.buffer(HEADER))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(source, b"x")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 4, external), (0, 0))
        self.assertEqual(self.call(13, 5, left, 10, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, left, 30, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, right, 80, inline, 0, HEADER + 1, scratch), (0, 1))
        database, cache = self.open_chain("value-tree-ordered",
                                          [self.contents(routing), self.contents(left), self.contents(right),
                                           self.fragment(0, b"y")])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(HEADER + 1))
        buffers = (root, leaf, overflow, ownership)
        for bound, next_key, floor_key in ((0, 10, 0), (10, 30, 10), (29, 30, 10), (30, 80, 30),
                                            (50, 80, 30), (80, 0, 80), (2**63 - 1, 0, 80)):
            self.assertEqual(self.call(24, 31, write_set, bound, *buffers), (0, next_key))
            self.assertEqual(self.call(24, 32, write_set, bound, *buffers), (0, floor_key))
        self.assertNotEqual(self.call(24, 31, write_set, -1, *buffers)[0], 0)
        self.assertNotEqual(self.call(24, 32, write_set, -1, *buffers)[0], 0)
        self.assertEqual(self.call(24, 4, write_set, 60, source, 0, 1, *buffers, scratch, encoded), (0, 3))
        self.assertEqual(self.call(24, 9, write_set, 10, *buffers), (0, 2))
        self.assertEqual(self.call(24, 31, write_set, 0, *buffers), (0, 30))
        self.assertEqual(self.call(24, 31, write_set, 50, *buffers), (0, 60))
        self.assertEqual(self.call(24, 32, write_set, 79, *buffers), (0, 60))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.write(overflow, b"X")
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        self.assertNotEqual(self.call(24, 31, write_set, 0, *buffers)[0], 0)
        self.assertNotEqual(self.call(24, 32, write_set, 80, *buffers)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_verifies_bitmap_and_tree_page_ownership(self):
        routing, leaf, scratch, source, inline, external, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER + 1),
            self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.write(source, b"a")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 5, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, leaf, 2, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        database, cache = self.open_chain("value-tree-bitmap",
                                          [self.contents(routing), self.contents(leaf), self.contents(bitmap),
                                           bytes(PAGE_SIZE), self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        self.assertEqual(self.call(24, 1, write_set, root, leaf, overflow, ownership)[0], 17)
        args = (write_set, root, leaf, overflow, ownership, 3, work)
        self.assertEqual(self.call(24, 33, *args), (0, 2))
        self.assertEqual(self.contents(ownership, 6), b"\x01" * 6)
        self.assertNotEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, root)[0], 0)
        destination = self.buffer(1)
        self.assertEqual(self.call(24, 35, write_set, 3, source, 0, 1, root, leaf, overflow, ownership,
                                   scratch, inline, 3, work), (0, 2))
        self.assertEqual(self.call(24, 35, write_set, 2, source, 0, 1, root, leaf, overflow, ownership,
                                   scratch, inline, 3, work)[0], 16)
        self.assertEqual(self.call(24, 35, write_set, 4, source, 0, 1, root, leaf, overflow, ownership,
                                   scratch, inline, 3, source)[0], 16)
        self.assertEqual(self.call(24, 39, write_set, 3, root, leaf, overflow, ownership, 3, work), (0, 1))
        self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, 1))
        self.assertEqual(self.contents(destination, 1), b"x")
        self.assertEqual(self.call(24, 40, write_set, 3, root, leaf, overflow, ownership, work, 0, 3, work)[0], 16)
        self.assertEqual(self.call(24, 37, write_set, 1, root, leaf, overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(24, 38, write_set, 3, root, leaf, overflow, ownership, 3, work), (0, 3))
        self.assertEqual(self.call(24, 36, write_set, 2, root, leaf, overflow, ownership, 3, work)[0], 16)
        self.assertEqual(self.call(24, 36, write_set, 3, root, leaf, overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(24, 37, write_set, 2, root, leaf, overflow, ownership, 3, work), (0, 0))
        self.assertEqual(self.call(18, 6, write_set, 2), (0, 1))
        target, allocation_indexes, allocation_images = self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE)
        allocate_args = (root, leaf, overflow, ownership, scratch, external, 3, work,
                         target, allocation_indexes, allocation_images)
        self.assertEqual(self.call(24, 41, write_set, 2, source, 0, 1, *allocate_args)[0], 16)
        self.assertEqual(self.call(24, 41, write_set, 3, source, 0, CAPACITY + 1, *allocate_args)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 2)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 41, write_set, 3, source, 0, 1, *allocate_args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        args = (write_set, root, leaf, overflow, ownership, 3, work)
        for page_id in (2, 3, 5):
            self.assertEqual(self.call(18, 4, write_set, 3, bitmap), (0, 0))
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 1))
            self.assertEqual(self.call(24, 33, *args)[0], 17)
            self.assertEqual(self.call(18, 6, write_set, 3), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 3, bitmap), (0, 0))
        self.assertEqual(self.call(25, 3, bitmap, 4), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 1))
        self.assertEqual(self.call(24, 33, *args)[0], 17)
        self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
        self.write(source, b"z")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 1, scratch), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
        journal = self.open_journal("value-tree-bitmap-temp")
        indexes, replacements = self.buffer(24), self.buffer(3 * PAGE_SIZE)
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        paths = (value(str(self.root).encode()), value(b"value-tree-bitmap"),
                 value(b"value-tree-bitmap-temp"), value(b"value-tree-bitmap-journal"))
        self.assertEqual(commit(write_set, journal, 2418, scratch, indexes, replacements, root, leaf, overflow,
                                ownership, 3, work, *paths, ctypes.byref(result)), 17)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 0))
        self.assertEqual(self.call(24, 41, write_set, 3, source, 0, 1, *allocate_args), (0, 4))
        self.assertEqual(self.call(24, 40, write_set, 3, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, 1))
        self.assertEqual(self.contents(destination, 1), b"z")
        self.assertEqual(self.call(24, 41, write_set, 4, source, 0, 1, *allocate_args), (0, 0))
        self.assertEqual(commit(write_set, journal, 2418, scratch, indexes, replacements, root, leaf, overflow,
                                ownership, 3, leaf, *paths, ctypes.byref(result)), 16)
        error = commit(write_set, journal, 2418, scratch, indexes, replacements, root, leaf, overflow,
                       ownership, 3, work, *paths, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "value-tree-bitmap").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work), (0, 3))
            self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
            self.assertEqual(self.call(13, 4, leaf, 1, inline, 0), (0, HEADER + 1))
            destination = self.buffer(1)
            self.assertEqual(self.call(23, 6, inline, 0, destination, 0, 1), (0, 1))
            self.assertEqual(self.contents(destination, 1), b"z")
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_reused_overflow_replace_and_full_leaf_failure(self):
        routing, leaf, scratch, source, inline, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(CAPACITY + 1),
            self.buffer(HEADER + 3970), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        data = (bytes(range(251)) * (CAPACITY // 251 + 1))[:CAPACITY]
        self.write(source, data, 1)
        self.assertEqual(self.call(23, 1, source, 1, 3970, inline), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 3970, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        database, cache = self.open_chain("value-tree-reused-full",
                                          [self.contents(routing), self.contents(leaf),
                                           self.contents(bitmap), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership, encoded, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(HEADER),
            self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        args = (root, leaf, overflow, ownership, scratch, encoded, 3, work, target, indexes, images)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 41, write_set, 2, source, 1, CAPACITY, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 39, write_set, 1, root, leaf, overflow, ownership, 3, work), (0, 3970))
        self.assertEqual(self.call(24, 41, write_set, 1, source, 1, CAPACITY, *args), (0, 4))
        destination = self.buffer(CAPACITY)
        self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, CAPACITY))
        self.assertEqual(self.contents(destination, CAPACITY), data)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_reclaims_noncontiguous_overflow_chains_atomically(self):
        for replace in (False, True):
            with self.subTest(replace=replace):
                routing, leaf, scratch, source, external, bitmap = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(),
                    self.buffer(HEADER), self.buffer())
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                for key, first, length in ((1, 6, 2), (2, 5, 1)):
                    self.assertEqual(self.call(23, 2, length, first, external), (0, 0))
                    self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch), (0, 1))
                self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
                name = f"value-tree-reclaim-{int(replace)}"
                database, cache = self.open_chain(
                    name, [self.contents(routing), self.contents(leaf), self.contents(bitmap),
                           self.fragment(0, b"b"), self.fragment(0, b"x"), self.fragment(4, b"a")])
                _, write_set = self.call(18, 1, cache, 3)
                root, leaf, overflow, ownership, work = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(7), self.buffer())
                self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
                self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
                base_args = (root, leaf, overflow, ownership, scratch, 3, work)
                self.write(source, b"hey")
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertEqual(self.call(24, 43, write_set, 1, *base_args, source, 0, 3,
                                           self.buffer(HEADER + 2))[0], 16)
                self.assertEqual(self.contents(write_set, size), before)
                if replace:
                    self.assertEqual(self.call(24, 43, write_set, 1, *base_args, source, 0, 3,
                                               self.buffer(HEADER + 3)), (0, 2))
                else:
                    self.assertEqual(self.call(24, 42, write_set, 1, *base_args), (0, 2))
                self.assertEqual(self.call(18, 3, write_set), (0, 2))
                self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
                self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work),
                                 (0, 2 if replace else 1))
                destination = self.buffer(3)
                if replace:
                    self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership,
                                               destination, 0, 3, work), (0, 3))
                    self.assertEqual(self.contents(destination, 3), b"hey")
                else:
                    self.assertNotEqual(self.call(24, 39, write_set, 1, root, leaf, overflow, ownership, 3, work)[0], 0)
                self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                           destination, 0, 3, work), (0, 1))
                self.assertEqual(self.contents(destination, 1), b"x")
                target, indexes, images, encoded = self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE), self.buffer(HEADER)
                self.assertEqual(self.call(24, 41, write_set, 3, source, 0, 3, root, leaf, overflow, ownership,
                                           scratch, encoded, 3, work, target, indexes, images), (0, 4))
                self.assertEqual(self.call(24, 40, write_set, 3, root, leaf, overflow, ownership,
                                           destination, 0, 3, work), (0, 3))
                self.assertEqual(self.contents(destination, 3), b"hey")
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_34
                commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2420 + int(replace), scratch, self.buffer(24),
                               self.buffer(3 * PAGE_SIZE), root, leaf, overflow, ownership, 3, work,
                               value(str(self.root).encode()), value(name.encode()), value(f"{name}-temp".encode()),
                               value(f"{name}-journal".encode()), ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.close_chain(database, cache)
                if not error:
                    handle = ctypes.c_int64()
                    self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                        value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
                    database = handle.value
                    self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                    error, cache = self.call(11, 1, database, 1, 123, scratch)
                    self.assertEqual(error, 0)
                    _, write_set = self.call(18, 1, cache, 1)
                    self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work),
                                     (0, 3 if replace else 2))
                    self.assertEqual(self.call(25, 5, work, 6), (0, 1))
                    self.assertEqual(self.call(24, 40, write_set, 3, root, leaf, overflow, ownership,
                                               destination, 0, 3, work), (0, 3))
                    self.assertEqual(self.contents(destination, 3), b"hey")
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    self.close_chain(database, cache)

    def test_reclaim_rejects_chain_outside_bitmap_without_staging(self):
        routing, leaf, scratch, external, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, 2, 4, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        database, cache = self.open_chain(
            "value-tree-reclaim-outside",
            [self.contents(routing), self.contents(leaf), self.contents(bitmap),
             self.fragment(5, b"a"), self.fragment(0, b"b")])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 42, write_set, 1, root, leaf, overflow, ownership, scratch, 3, work)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        destination = self.buffer(2)
        self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, 2))
        self.assertEqual(self.contents(destination, 2), b"ab")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_multi_page_overflow_reuses_scattered_free_pages(self):
        routing, leaf, scratch, external, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 5, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 6), (0, 0))
        name = "value-tree-reused-multiple"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaf), self.contents(bitmap),
                   bytes(PAGE_SIZE), self.fragment(0, b"x"), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 4)
        root, leaf, overflow, ownership, work, target, indexes, images, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(7), self.buffer(), self.buffer(),
            self.buffer(16), self.buffer(2 * PAGE_SIZE), self.buffer(HEADER))
        data = (bytes(range(251)) * ((2 * CAPACITY + 11) // 251 + 1))[:2 * CAPACITY + 10]
        source = self.buffer(len(data) + 1)
        self.write(source, data, 1)
        args = (root, leaf, overflow, ownership, scratch, encoded, 3, work, target, indexes, images)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 44, write_set, 2, source, 1, len(data), *args), (0, 0))
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 44, write_set, 2, source, 1, CAPACITY + 10, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(24, 44, write_set, 2, source, 1, CAPACITY + 10, *args), (0, 6))
        self.assertEqual(self.call(18, 3, write_set), (0, 4))
        self.assertEqual(self.call(18, 4, write_set, 6, overflow), (0, 1))
        self.assertEqual(self.call(20, 3, overflow), (0, 4))
        destination = self.buffer(CAPACITY + 10)
        self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, CAPACITY + 10))
        self.assertEqual(self.contents(destination, CAPACITY + 10), data[:CAPACITY + 10])
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2422, scratch, self.buffer(32), self.buffer(4 * PAGE_SIZE),
                       root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()),
                       value(name.encode()), value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, CAPACITY + 10))
            self.assertEqual(self.contents(destination, CAPACITY + 10), data[:CAPACITY + 10])
            self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, 1))
            self.assertEqual(self.contents(destination, 1), b"x")
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_replace_overflow_with_reclaimed_and_free_pages(self):
        routing, leaf, scratch, external, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for key, first, length in ((1, 6, 2), (2, 5, 1)):
            self.assertEqual(self.call(23, 2, length, first, external), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 6), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 7), (0, 0))
        name = "value-tree-replace-reused"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaf), self.contents(bitmap),
                   self.fragment(0, b"b"), self.fragment(0, b"x"), self.fragment(4, b"a"),
                   bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 5)
        root, leaf, overflow, ownership, work, target, indexes, images, encoded = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(8), self.buffer(), self.buffer(),
            self.buffer(16), self.buffer(2 * PAGE_SIZE), self.buffer(HEADER))
        data = (bytes(range(251)) * ((3 * CAPACITY + 2) // 251 + 1))[:3 * CAPACITY + 1]
        source = self.buffer(len(data) + 1)
        self.write(source, data, 1)
        args = (root, leaf, overflow, ownership, scratch, encoded, 3, work, target, indexes, images)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 45, write_set, 1, source, 1, len(data), *args), (0, 0))
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 45, write_set, 9, source, 1, 1, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 45, write_set, 1, source, 1, 1, *args), (0, 4))
        self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(25, 5, work, 6), (0, 1))
        self.assertEqual(self.call(25, 5, work, 7), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 4)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 45, write_set, 1, source, 1, 2 * CAPACITY + 1, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 5)
        self.assertEqual(self.call(18, 4, write_set, 6, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, overflow), (0, 1))
        self.assertEqual(self.call(24, 45, write_set, 1, source, 1, 2 * CAPACITY + 1, *args), (0, 7))
        self.assertEqual(self.call(18, 3, write_set), (0, 5))
        destination = self.buffer(2 * CAPACITY + 1)
        self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership, destination, 0, 3, work),
                         (0, 2 * CAPACITY + 1))
        self.assertEqual(self.contents(destination, 2 * CAPACITY + 1), data[:2 * CAPACITY + 1])
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2423, scratch, self.buffer(40), self.buffer(5 * PAGE_SIZE),
                       root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()),
                       value(name.encode()), value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 40, write_set, 1, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, 2 * CAPACITY + 1))
            self.assertEqual(self.contents(destination, 2 * CAPACITY + 1), data[:2 * CAPACITY + 1])
            self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, 1))
            self.assertEqual(self.contents(destination, 1), b"x")
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_splits_bitmap_tree_into_reused_leaf(self):
        routing, leaf, scratch, source, inline, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER + 3970), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.write(source, b"v" * 3970)
        self.assertEqual(self.call(23, 1, source, 0, 3970, inline), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 3970, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        name = "value-tree-reused-split"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaf), self.contents(bitmap), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership, left, right, encoded, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(), self.buffer(),
            self.buffer(HEADER + 1), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        self.write(source, b"z")
        self.assertEqual(self.call(24, 46, write_set, 2, 1, root, leaf, overflow, ownership, 3, work), (0, 1))
        split_args = (root, leaf, overflow, ownership, left, right, scratch, encoded, 3, work, target, indexes, images)
        automatic_args = (root, leaf, overflow, ownership, left, right, scratch, encoded, 3, work, target,
                          indexes, images)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 47, write_set, 2, source, 0, 1, 0, *split_args)[0], 0)
        self.assertEqual(self.call(24, 47, write_set, 2, source, 0, 1, 1, *split_args)[0], 16)
        self.assertEqual(self.call(24, 48, write_set, 2, source, 0, 1, *automatic_args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(24, 48, write_set, 2, source, 0, 1, *automatic_args), (0, 4))
        self.assertEqual(self.call(18, 3, write_set), (0, 4))
        self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work), (0, 2))
        self.write(source, b"q")
        self.assertEqual(self.call(24, 48, write_set, 2, source, 0, 1, *automatic_args), (0, 0))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 47, write_set, 3, source, 0, 1, 2, *split_args), (0, 0))
        large_args = (root, leaf, overflow, ownership, left, right, scratch, inline, 3, work, target,
                      indexes, images)
        self.assertEqual(self.call(24, 48, write_set, 3, source, 0, 3970, *large_args), (0, -1))
        self.assertEqual(self.contents(write_set, size), before)
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2424, scratch, self.buffer(32), self.buffer(4 * PAGE_SIZE),
                       root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()),
                       value(name.encode()), value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 37, write_set, 1, root, leaf, overflow, ownership, 3, work), (0, 2))
            destination = self.buffer(1)
            self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, 1))
            self.assertEqual(self.contents(destination, 1), b"q")
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_merges_bitmap_leaves_and_reuses_reclaimed_page(self):
        routing, left, right, scratch, source, inline, external, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER + 1), self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 4), (0, 0))
        for page in (left, right):
            self.assertEqual(self.call(13, 10, page), (0, 0))
        self.write(source, b"z")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 5, external), (0, 0))
        self.assertEqual(self.call(13, 5, left, 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, right, 51, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        name = "value-tree-bitmap-merge"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(left), self.contents(bitmap),
                   self.contents(right), self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 2)
        root, left, right, overflow, ownership, merged, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(6),
            self.buffer(), self.buffer())
        args = (root, left, right, overflow, ownership, merged, 3, work)
        self.assertEqual(self.call(18, 4, write_set, 4, right), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, right), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 49, write_set, 1, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(self.call(18, 4, write_set, 4, right), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, right), (0, 1))
        self.assertEqual(self.call(24, 49, write_set, 1, *args), (0, 4))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.call(18, 4, write_set, 4, right), (0, 0))
        self.assertEqual(self.call(24, 33, write_set, root, left, overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(25, 5, work, 4), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 49, write_set, 1, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        target, indexes, images, encoded = self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE), self.buffer(HEADER)
        self.assertEqual(self.call(24, 41, write_set, 2, source, 0, 1, root, left, overflow, ownership,
                                   scratch, encoded, 3, work, target, indexes, images), (0, 4))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2425, scratch, self.buffer(32), self.buffer(4 * PAGE_SIZE),
                       root, left, overflow, ownership, 3, work, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-temp".encode()), value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(1)
            for key, expected in ((1, b"x"), (2, b"z"), (51, b"z")):
                self.assertEqual(self.call(24, 40, write_set, key, root, left, overflow, ownership,
                                           destination, 0, 3, work), (0, 1))
                self.assertEqual(self.contents(destination, 1), expected)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_bitmap_merge_rejects_unmanaged_or_oversized_leaf(self):
        for unmanaged in (False, True):
            with self.subTest(unmanaged=unmanaged):
                routing, left, right, scratch, source, bitmap = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer())
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, 4), (0, 0))
                length = 1 if unmanaged else 2200
                encoded = self.buffer(HEADER + length)
                self.write(source, b"v" * length)
                self.assertEqual(self.call(23, 1, source, 0, length, encoded), (0, 0))
                for page, key in ((left, 1), (right, 51)):
                    self.assertEqual(self.call(13, 10, page), (0, 0))
                    self.assertEqual(self.call(13, 5, page, key, encoded, 0, HEADER + length, scratch), (0, 1))
                self.assertEqual(self.call(25, 1, bitmap, 2, 2 if unmanaged else 3), (0, 0))
                name = f"value-tree-merge-bad-{int(unmanaged)}"
                database, cache = self.open_chain(
                    name, [self.contents(routing), self.contents(left), self.contents(bitmap), self.contents(right)])
                _, write_set = self.call(18, 1, cache, 3)
                root, left, right, overflow, ownership, merged, work = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
                    self.buffer(), self.buffer())
                args = (root, left, right, overflow, ownership, merged, 3, work)
                self.assertEqual(self.call(24, 33, write_set, root, left, overflow, ownership, 3, work), (0, 2))
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertEqual(self.call(24, 49, write_set, 1, *args)[0], 16)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_bitmap_automatic_delete_merges_right_then_left(self):
        routing, leaves, scratch, source, inline, external, bitmap = (
            self.buffer(), [self.buffer() for _ in range(3)], self.buffer(), self.buffer(),
            self.buffer(HEADER + 1), self.buffer(HEADER), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 4), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 1, 100, 6), (0, 0))
        self.write(source, b"z")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 5, external), (0, 0))
        for page in leaves:
            self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, leaves[0], 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, leaves[1], 51, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(13, 5, leaves[2], 101, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
        name = "value-tree-bitmap-auto-delete"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaves[0]), self.contents(bitmap),
                   self.contents(leaves[1]), self.fragment(0, b"x"), self.contents(leaves[2])])
        _, write_set = self.call(18, 1, cache, 2)
        root, left, right, overflow, ownership, merged, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(7),
            self.buffer(), self.buffer())
        args = (root, left, right, overflow, ownership, merged, 3, work)
        self.assertEqual(self.call(24, 50, write_set, 99, *args), (0, 0))
        self.assertEqual(self.call(24, 50, write_set, 1, *args)[0], 16)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 50, write_set, 51, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(self.call(24, 50, write_set, 51, *args), (0, 2))
        self.assertEqual(self.call(24, 33, write_set, root, left, overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(25, 5, work, 6), (0, 1))
        self.assertEqual(self.call(25, 5, work, 4), (0, 0))
        self.assertEqual(self.call(24, 50, write_set, 101, *args), (0, 2))
        self.assertEqual(self.call(24, 33, write_set, root, left, overflow, ownership, 3, work), (0, 1))
        self.assertEqual(self.call(25, 5, work, 4), (0, 1))
        self.assertEqual(self.call(25, 5, work, 6), (0, 1))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2426, scratch, self.buffer(24), self.buffer(3 * PAGE_SIZE),
                       root, left, overflow, ownership, 3, work, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-temp".encode()), value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(1)
            self.assertEqual(self.call(24, 40, write_set, 1, root, left, overflow, ownership,
                                       destination, 0, 3, work), (0, 1))
            self.assertEqual(self.contents(destination, 1), b"x")
            self.assertEqual(self.call(24, 37, write_set, 1, root, left, overflow, ownership, 3, work), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_bitmap_automatic_delete_falls_back_to_inline(self):
        for unmanaged in (False, True):
            with self.subTest(unmanaged=unmanaged):
                routing, left, right, scratch, source, bitmap = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer())
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(14, 6, routing, 0, 50, 4), (0, 0))
                length = 1 if unmanaged else 2200
                encoded, small = self.buffer(HEADER + length), self.buffer(HEADER + 1)
                self.write(source, b"v" * length)
                self.assertEqual(self.call(23, 1, source, 0, length, encoded), (0, 0))
                self.assertEqual(self.call(23, 1, source, 0, 1, small), (0, 0))
                for page, key in ((left, 1), (right, 51)):
                    self.assertEqual(self.call(13, 10, page), (0, 0))
                    self.assertEqual(self.call(13, 5, page, key, encoded, 0, HEADER + length, scratch), (0, 1))
                self.assertEqual(self.call(13, 5, left, 2, small, 0, HEADER + 1, scratch), (0, 1))
                self.assertEqual(self.call(25, 1, bitmap, 2, 2 if unmanaged else 3), (0, 0))
                database, cache = self.open_chain(
                    f"value-tree-auto-no-merge-{int(unmanaged)}",
                    [self.contents(routing), self.contents(left), self.contents(bitmap), self.contents(right)])
                _, write_set = self.call(18, 1, cache, 1)
                root, left, right, overflow, ownership, merged, work = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(5),
                    self.buffer(), self.buffer())
                args = (root, left, right, overflow, ownership, merged, 3, work)
                self.assertEqual(self.call(24, 50, write_set, 2, *args), (0, 1))
                self.assertEqual(self.call(18, 3, write_set), (0, 1))
                self.assertEqual(self.call(24, 33, write_set, root, left, overflow, ownership, 3, work), (0, 2))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_bitmap_overflow_put_automatically_splits_and_reuses_pages(self):
        routing, leaf, scratch, old_source, inline, bitmap = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(HEADER + 3970), self.buffer())
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.write(old_source, b"v" * 3970)
        self.assertEqual(self.call(23, 1, old_source, 0, 3970, inline), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 3970, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
        for page_id in (4, 5, 6):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        name = "value-tree-bitmap-overflow-split"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaf), self.contents(bitmap),
                   bytes(PAGE_SIZE), bytes(PAGE_SIZE), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 6)
        root, leaf, overflow, ownership, left, right, encoded, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(7), self.buffer(), self.buffer(),
            self.buffer(HEADER), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        data = (bytes(range(251)) * ((2 * CAPACITY + 2) // 251 + 1))[:2 * CAPACITY + 1]
        source = self.buffer(len(data) + 1)
        self.write(source, data, 1)
        args = (root, leaf, overflow, ownership, left, right, scratch, encoded, 3, work, target, indexes, images)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 51, write_set, 2, source, len(data), 2, 1, *args)[0], 0)
        self.assertNotEqual(self.call(24, 52, write_set, 2, source, len(data), 2, *args)[0], 0)
        aliased = (root, leaf, overflow, ownership, left, right, scratch, encoded, 3,
                   work, work, indexes, images)
        self.assertNotEqual(self.call(24, 51, write_set, 2, source, 1, 1, 1, *aliased)[0], 0)
        self.assertNotEqual(self.call(24, 52, write_set, 2, source, 1, 1, *aliased)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 52, write_set, 2, source, 1, len(data), *args), (0, 0))
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 52, write_set, 1, source, 1, 1, *args), (0, 4))
        self.assertEqual(self.call(24, 39, write_set, 1, root, leaf, overflow, ownership, 3, work), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 6)
        self.assertEqual(self.call(24, 51, write_set, 2, source, 1, CAPACITY + 1, 1, *args), (0, 6))
        self.assertEqual(self.call(18, 3, write_set), (0, 6))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 5)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertEqual(self.call(24, 52, write_set, 2, source, 1, CAPACITY + 1, *args)[0], 16)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 6)
        self.assertEqual(self.call(24, 52, write_set, 2, source, 1, CAPACITY + 1, *args), (0, 6))
        self.assertEqual(self.call(18, 3, write_set), (0, 6))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 52, write_set, 2, source, 1, 1, *args)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        destination = self.buffer(CAPACITY + 1)
        self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                   destination, 0, 3, work), (0, CAPACITY + 1))
        self.assertEqual(self.contents(destination, CAPACITY + 1), data[:CAPACITY + 1])
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2427, scratch, self.buffer(48), self.buffer(6 * PAGE_SIZE),
                       root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-temp".encode()), value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 40, write_set, 2, root, leaf, overflow, ownership,
                                       destination, 0, 3, work), (0, CAPACITY + 1))
            self.assertEqual(self.contents(destination, CAPACITY + 1), data[:CAPACITY + 1])
            self.assertEqual(self.call(24, 39, write_set, 1, root, leaf, overflow, ownership, 3, work), (0, 3970))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_bitmap_growth_and_free_tail_shrink_commit(self):
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
        name = "value-tree-bitmap-resize"
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap)])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        replacements, indexes = self.buffer(4 * PAGE_SIZE), self.buffer(16)
        self.write(replacements, header(123, 6))
        self.assertEqual(self.call(25, 8, bitmap, 4), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 1))
        self.assertEqual(self.call(24, 53, write_set, 6, replacements, root, leaf, overflow,
                                   ownership, 3, work)[0], 17)
        for page_id in (4, 5):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 0))
        self.assertEqual(self.call(24, 53, write_set, 6, replacements, root, leaf, overflow,
                                   ownership, 3, work), (0, 0))
        self.assertNotEqual(self.call(24, 53, write_set, 6, replacements, root, leaf, overflow,
                                      ownership, 3, root)[0], 0)
        journal = self.open_journal(f"{name}-grow-temp")
        commit = self.loaded[24].gubid_lib_24_fn_54
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2428, scratch, indexes, replacements, 6, root, leaf,
                       overflow, ownership, 3, work, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-grow-temp".encode()), value(f"{name}-grow-journal".encode()),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 2)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work), (0, 0))
            self.assertEqual(self.call(25, 2, work), (0, 2))
            shrink_images, shrink_indexes = self.buffer(2 * PAGE_SIZE), self.buffer(32)
            self.write(shrink_images, header(123, 4))
            self.assertEqual(self.call(18, 5, write_set, 3, work), (0, 1))
            self.assertNotEqual(self.call(24, 55, write_set, 4, shrink_images, root, leaf, overflow,
                                          ownership, 3, bitmap)[0], 0)
            self.assertEqual(self.call(25, 8, work, 2), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, 3, work), (0, 0))
            self.assertEqual(self.call(24, 55, write_set, 4, shrink_images, root, leaf, overflow,
                                       ownership, 3, bitmap), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, 5, overflow), (0, 1))
            wrong_size = self.buffer(3 * PAGE_SIZE)
            self.write(wrong_size, header(123, 4))
            self.assertNotEqual(self.call(24, 55, write_set, 4, wrong_size, root, leaf, overflow,
                                          ownership, 3, bitmap)[0], 0)
            self.assertEqual(self.call(18, 6, write_set, 5), (0, 1))
            journal = self.open_journal(f"{name}-shrink-temp")
            commit = self.loaded[24].gubid_lib_24_fn_56
            commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
            commit.restype = ctypes.c_int64
            error = commit(write_set, journal, 2429, scratch, shrink_indexes, shrink_images, 4, root, leaf,
                           overflow, ownership, 3, bitmap, value(str(self.root).encode()), value(name.encode()),
                           value(f"{name}-shrink-temp".encode()), value(f"{name}-shrink-journal".encode()),
                           ctypes.byref(result))
            self.assertEqual(error, 0)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(11, 6, cache), (0, 4))
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, self.buffer(4), 3, work),
                             (0, 0))
            self.assertEqual(self.call(25, 2, work), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, self.buffer(4), 3, work),
                             (0, 0))
            self.assertEqual(self.call(25, 2, work), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_prepare_bitmap_growth_is_atomic_and_committable(self):
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
        name = "value-tree-prepare-bitmap-growth"
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap)])
        _, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
        root, leaf, overflow, old_ownership, new_ownership, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(6), self.buffer())
        replacements = self.buffer(5 * PAGE_SIZE)
        args = (6, replacements, root, leaf, overflow, old_ownership, new_ownership, 3, work)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 57, write_set, *args)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(self.call(18, 5, write_set, 3, bitmap), (0, 1))
        self.assertEqual(self.call(24, 57, write_set, 6, self.buffer(4 * PAGE_SIZE), root, leaf,
                                   overflow, old_ownership, new_ownership, 3, work), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(18, 5, write_set, 2, leaf), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 57, write_set, 6, self.buffer(4 * PAGE_SIZE), root, leaf,
                                      overflow, old_ownership, new_ownership, 3, work)[0], 0)
        self.assertNotEqual(self.call(24, 57, write_set, 6, replacements, root, root,
                                      overflow, old_ownership, new_ownership, 3, work)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 57, write_set, *args), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(24, 53, write_set, 6, replacements, root, leaf, overflow,
                                   new_ownership, 3, work), (0, 0))
        self.assertEqual(self.call(25, 2, work), (0, 2))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_54
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2430, scratch, self.buffer(24), replacements, 6,
                       root, leaf, overflow, new_ownership, 3, work, value(str(self.root).encode()),
                       value(name.encode()), value(f"{name}-temp".encode()),
                       value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, new_ownership, 3, work),
                             (0, 0))
            self.assertEqual(self.call(25, 2, work), (0, 2))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_prepare_bitmap_shrink_requires_free_unstaged_tail(self):
        routing, leaf, bitmap, scratch, external = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(23, 2, 1, 5, external), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        name = "value-tree-prepare-bitmap-shrink"
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap), bytes(PAGE_SIZE),
                                                  self.fragment(0, b"x")])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership, work = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        replacements = self.buffer(2 * PAGE_SIZE)
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 58, write_set, 4, replacements, root, leaf,
                                      overflow, ownership, 3, work)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(24, 42, write_set, 1, root, leaf, overflow, ownership,
                                   scratch, 3, work), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 5, overflow), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(24, 58, write_set, 4, self.buffer(4 * PAGE_SIZE), root, leaf,
                                      overflow, ownership, 3, work)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(18, 6, write_set, 5), (0, 1))
        replacements = self.buffer(3 * PAGE_SIZE)
        self.assertEqual(self.call(24, 58, write_set, 4, replacements, root, leaf,
                                   overflow, ownership, 3, work), (0, 2))
        self.assertEqual(self.call(24, 55, write_set, 4, replacements, root, leaf,
                                   overflow, ownership, 3, work), (0, 0))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_56
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2431, scratch, self.buffer(40), replacements, 4,
                       root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()),
                       value(name.encode()), value(f"{name}-temp".encode()),
                       value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, self.buffer(4), 3, work),
                             (0, 0))
            self.assertEqual(self.call(25, 2, work), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_bootstrap_bitmap_tree_and_reopen(self):
        for pages in (4, 7):
            with self.subTest(pages=pages):
                name = f"value-tree-bootstrap-bitmap-{pages}"
                database, cache = self.open_chain(name, [])
                _, write_set = self.call(18, 1, cache, 3)
                root, leaf, overflow, ownership, work, scratch = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(pages), self.buffer(), self.buffer())
                replacements = self.buffer(pages * PAGE_SIZE)
                args = (pages, replacements, root, leaf, overflow, ownership, work)
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertNotEqual(self.call(24, 59, write_set, 3, replacements, root, leaf,
                                              overflow, ownership, work)[0], 0)
                self.assertNotEqual(self.call(24, 59, write_set, pages, replacements, root, root,
                                              overflow, ownership, work)[0], 0)
                self.assertNotEqual(self.call(24, 59, write_set, pages, self.buffer(PAGE_SIZE),
                                              root, leaf, overflow, ownership, work)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertEqual(self.call(24, 59, write_set, *args), (0, pages - 4))
                self.assertEqual(self.call(24, 53, write_set, pages, replacements, root, leaf, overflow,
                                           ownership, 3, work), (0, 0))
                self.assertEqual(self.call(25, 2, work), (0, pages - 4))
                self.assertEqual(self.call(6, 13, replacements, 3 * PAGE_SIZE, 0), (0, 0))
                self.assertNotEqual(self.call(24, 53, write_set, pages, replacements, root, leaf,
                                              overflow, ownership, 3, work)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                self.assertEqual(self.call(24, 59, write_set, *args), (0, pages - 4))
                journal = self.open_journal(f"{name}-temp")
                commit = self.loaded[24].gubid_lib_24_fn_54
                commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                error = commit(write_set, journal, 2432 + pages, scratch, self.buffer(8), replacements,
                               pages, root, leaf, overflow, ownership, 3, work,
                               value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.close_chain(database, cache)
                if not error:
                    handle = ctypes.c_int64()
                    self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                        value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
                    database = handle.value
                    self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                    error, cache = self.call(11, 1, database, 1, 123, scratch)
                    self.assertEqual(error, 0)
                    _, write_set = self.call(18, 1, cache, 3)
                    self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work),
                                     (0, 0))
                    self.assertEqual(self.call(25, 2, work), (0, pages - 4))
                    self.assertNotEqual(self.call(24, 59, write_set, *args)[0], 0)
                    if pages > 4:
                        source = self.buffer(1)
                        self.write(source, b"x")
                        self.assertEqual(self.call(24, 44, write_set, 1, source, 0, 1, root, leaf,
                                                   overflow, ownership, scratch, self.buffer(HEADER),
                                                   3, work, self.buffer(), self.buffer(16),
                                                   self.buffer(2 * PAGE_SIZE)), (0, 4))
                        self.assertEqual(self.call(24, 39, write_set, 1, root, leaf, overflow,
                                                   ownership, 3, work), (0, 1))
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    self.close_chain(database, cache)

    def test_grow_existing_overflow_value_and_commit(self):
        database, cache, write_set, scratch, _, _ = self.make_value_tree("value-tree-grow-value")
        root, leaf, overflow, ownership, encoded, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(HEADER), self.buffer())
        data = (bytes(range(251)) * ((2 * CAPACITY + 101) // 251 + 1))[:2 * CAPACITY + 100]
        source = self.buffer(len(data) + 1)
        self.write(source, data, 1)
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        write_set_size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, write_set_size)
        self.assertEqual(self.call(24, 30, write_set, 2, root, leaf, overflow, ownership, source, 1,
                                   len(data), scratch, encoded, images)[0], 16)
        self.assertEqual(self.contents(write_set, write_set_size), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(self.call(18, 4, write_set, 4, overflow), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 4, overflow), (0, 1))
        write_set_size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, write_set_size)
        self.assertEqual(self.call(24, 30, write_set, 2, root, leaf, overflow, ownership, source, 1,
                                   2 * CAPACITY, scratch, encoded, images)[0], 16)
        self.assertEqual(self.call(24, 30, write_set, 2, root, leaf, overflow, ownership, source, 1,
                                   len(data), scratch, encoded, self.buffer(PAGE_SIZE - 1))[0], 16)
        self.assertEqual(self.call(24, 30, write_set, 2, root, leaf, overflow, ownership, source, 1,
                                   len(data), scratch, encoded, scratch)[0], 16)
        self.assertEqual(self.contents(write_set, write_set_size), before)
        self.assertEqual(self.call(24, 30, write_set, 2, root, leaf, overflow, ownership, source, 1,
                                   len(data), scratch, encoded, images), (0, 1))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        indexes, replacements, new_ownership = self.buffer(32), self.buffer(5 * PAGE_SIZE), self.buffer(6)
        self.write(replacements, header(123, 6))
        self.write(replacements, self.contents(images), 4 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 6, replacements, root, leaf, overflow, new_ownership), (0, 2))
        journal = self.open_journal("value-tree-grow-value-temp")
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2416, scratch, indexes, replacements, 6, root, leaf,
                       overflow, new_ownership, value(str(self.root).encode()), value(b"value-tree-grow-value"),
                       value(b"value-tree-grow-value-temp"), value(b"value-tree-grow-value-journal"),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(len(data))
            self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, new_ownership, destination, 0),
                             (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(24, 6, write_set, 1, root, leaf, overflow, new_ownership), (0, 3))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_grow_scattered_overflow_with_multiple_appended_pages(self):
        routing, leaf, scratch, external = self.buffer(), self.buffer(), self.buffer(), self.buffer(HEADER)
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for key, first, length in ((1, 5, 2), (2, 4, 1)):
            self.assertEqual(self.call(23, 2, length, first, external), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, key, external, 0, HEADER, scratch), (0, 1))
        name = "value-tree-grow-scattered"
        database, cache = self.open_chain(
            name, [self.contents(routing), self.contents(leaf), self.fragment(0, b"b"),
                   self.fragment(0, b"x"), self.fragment(3, b"a")])
        _, write_set = self.call(18, 1, cache, 3)
        root, leaf, overflow, ownership, encoded, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer(HEADER),
            self.buffer(2 * PAGE_SIZE))
        data = (bytes(range(251)) * ((3 * CAPACITY + 1) // 251 + 1))[:3 * CAPACITY + 1]
        source = self.buffer(len(data))
        self.write(source, data)
        self.assertEqual(self.call(24, 30, write_set, 1, root, leaf, overflow, ownership, source, 0,
                                   len(data), scratch, encoded, images), (0, 2))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        indexes, replacements, new_ownership = self.buffer(32), self.buffer(6 * PAGE_SIZE), self.buffer(8)
        self.write(replacements, header(123, 8))
        self.write(replacements, self.contents(images, 2 * PAGE_SIZE), 4 * PAGE_SIZE)
        self.assertEqual(self.call(24, 2, write_set, 8, replacements, root, leaf, overflow, new_ownership), (0, 2))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_3
        commit.argtypes = [ctypes.c_int64] * 11 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 2417, scratch, indexes, replacements, 8, root, leaf,
                       overflow, new_ownership, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                       ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            destination = self.buffer(len(data))
            self.assertEqual(self.call(24, 7, write_set, 1, root, leaf, overflow, new_ownership, destination, 0),
                             (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(24, 7, write_set, 2, root, leaf, overflow, new_ownership, destination, 0),
                             (0, 1))
            self.assertEqual(self.contents(destination, 1), b"x")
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
            ("writer", "value-tree-overflow-writer", ("overflow",)),
            ("bitmap", "value-tree-bitmap", ("page",)),
            ("bitmap-staging", "value-tree-bitmap-staging", ("page", "cache", "write-set", "bitmap")),
            ("value-tree", "value-tree",
             ("page", "cache", "map", "routing", "envelope", "writer", "bitmap", "bitmap-staging")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{database}.sqlite", f"{name}-value-tree-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
