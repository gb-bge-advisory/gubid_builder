import bisect
import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_directory_tree import build as generate_directory_tree
from scripts.generate_multi_tree import build as generate
from scripts.generate_node_store import MAX_INLINE
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_value_envelope import HEADER
from tests.test_page_io import Value, value
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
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
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        tree.ValueTreeTests.setUpClass.__func__(cls)
        for library, name in ((43, "multi-tree"), (44, "root-directory"), (45, "directory-tree")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.directory_tree_manifests = {}
        cls.root_directory_manifests = {}
        cls.bitmap_manifests = {}
        cls.multi_tree_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, _, bitmap = build_library(
                cls.root / "value-tree-bitmap.sqlite", f"multi-tree-bitmap-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            cls.bitmap_manifests[linkage] = bitmap
            _, _, artifact, multi = build_library(
                cls.root / "multi-tree.sqlite", f"multi-tree-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], manifests["map"], manifests["routing"],
                           cls.write_manifests[linkage], cls.reader_manifests[linkage],
                           cls.envelope_manifests[linkage], bitmap])
            cls.multi_tree_manifests[linkage] = multi
            _, _, directory_artifact, directory = build_library(
                cls.root / "root-directory.sqlite", f"multi-root-directory-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            cls.root_directory_manifests[linkage] = directory
            _, _, directory_tree_artifact, directory_tree = build_library(
                cls.root / "directory-tree.sqlite", f"directory-tree-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], manifests["cache"], manifests["map"], manifests["routing"],
                           cls.write_manifests[linkage], bitmap, multi, directory])
            cls.directory_tree_manifests[linkage] = directory_tree
            if linkage == "shared":
                cls.loaded[43] = ctypes.CDLL(str(artifact))
                cls.loaded[44] = ctypes.CDLL(str(directory_artifact))
                cls.loaded[45] = ctypes.CDLL(str(directory_tree_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_ordered_bounds_across_sparse_and_empty_leaf_ranges(self):
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 6), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        for index, pivot, child in ((0, 10, 5), (1, 20, 6), (2, 30, 7)):
            self.assertEqual(self.call(14, 6, root, index, pivot, child), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        database, cache = self.open_chain(
            "ordered-bounds", [self.contents(directory), self.contents(bitmap), self.contents(root),
                               *[self.contents(leaf) for _ in range(4)]])
        _, write_set = self.call(18, 1, cache, 3)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(), self.buffer(8), self.buffer())
        count_arguments = (write_set, directory, roots, 1, root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 11, *count_arguments), (0, 0))
        next_key = self.buffer(8)
        self.assertEqual(self.call(45, 13, write_set, directory, roots, 1, 0,
                                   root, leaf, overflow, ownership, work, next_key), (0, 0))
        self.assertEqual(self.contents(next_key, 8), bytes(8))
        empty_batch = self.buffer(32)
        self.assertEqual(self.call(45, 15, write_set, directory, roots, 1, 0, root, leaf, overflow,
                                   ownership, work, empty_batch, 100), (0, 8))
        self.assertEqual(self.contents(empty_batch, 8), bytes(8))
        source = self.buffer(1)
        self.write(source, b"x")
        keys = [1, 10, 21, 30, 31, 2**63 - 1]
        for key in keys:
            self.assertEqual(self.call(45, 2, write_set, directory, roots, 1, key, source, 0, 1,
                                       root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertEqual(self.call(45, 2, write_set, directory, roots, 1, 10, source, 0, 0,
                                   root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertEqual(self.call(45, 11, *count_arguments), (0, len(keys)))
        self.assertEqual(self.call(43, 14, write_set, roots, 3, root, leaf, overflow, ownership, 2, work),
                         (0, len(keys)))
        targets = [1, 2, 10, 20, 21, 30, 31, 2**63 - 1]
        target_buffer, result_buffer = self.buffer(8 * len(targets)), self.buffer(len(targets))
        self.write(target_buffer, b"".join(target.to_bytes(8, "little") for target in targets))
        self.assertEqual(self.call(45, 12, *count_arguments, target_buffer, result_buffer), (0, len(keys)))
        self.assertEqual(self.contents(result_buffer, len(targets)),
                         bytes(int(target in keys) for target in targets))
        self.assertEqual(self.call(43, 15, write_set, roots, 3, root, leaf, overflow, ownership, 2, work,
                                   target_buffer, result_buffer), (0, len(keys)))
        self.assertEqual(self.call(45, 12, *count_arguments, self.buffer(0), self.buffer(0)), (0, len(keys)))
        invalid_targets = self.buffer(16)
        self.write(invalid_targets, (7).to_bytes(8, "little") * 2)
        self.assertNotEqual(self.call(45, 12, *count_arguments, invalid_targets, self.buffer(2))[0], 0)
        self.write(invalid_targets, (8).to_bytes(8, "little") + (7).to_bytes(8, "little"))
        self.assertNotEqual(self.call(45, 12, *count_arguments, invalid_targets, self.buffer(2))[0], 0)
        self.write(invalid_targets, bytes(8) + (7).to_bytes(8, "little"))
        self.assertNotEqual(self.call(45, 12, *count_arguments, invalid_targets, self.buffer(2))[0], 0)
        self.assertNotEqual(self.call(45, 12, *count_arguments, self.buffer(7), self.buffer(1))[0], 0)
        self.assertNotEqual(self.call(45, 12, *count_arguments, target_buffer, self.buffer(1))[0], 0)
        self.assertNotEqual(self.call(45, 12, *count_arguments, root, result_buffer)[0], 0)
        for bound in (0, 1, 9, 10, 11, 19, 20, 21, 29, 30, 31, 32, 2**63 - 2, 2**63 - 1):
            with self.subTest(bound=bound):
                next_index = bisect.bisect_right(keys, bound)
                expected_next = keys[next_index] if next_index < len(keys) else 0
                floor_index = bisect.bisect_right(keys, bound) - 1
                expected_floor = keys[floor_index] if floor_index >= 0 else 0
                arguments = (write_set, directory, roots, 1, bound, root, leaf, overflow, ownership, work)
                self.assertEqual(self.call(45, 9, *arguments), (0, expected_next))
                self.assertEqual(self.call(45, 10, *arguments), (0, expected_floor))
                expected_size = int(expected_next not in (0, 10))
                self.assertEqual(self.call(45, 13, *arguments, next_key), (0, expected_size))
                self.assertEqual(int.from_bytes(self.contents(next_key, 8), "little"), expected_next)
                self.assertEqual(self.call(43, 16, write_set, roots, 3, bound, root, leaf, overflow,
                                           ownership, 2, work, next_key), (0, expected_size))
                self.assertEqual(int.from_bytes(self.contents(next_key, 8), "little"), expected_next)
        for bound in (0, 10, 20, 31, 2**63 - 1):
            for capacity in (1, 2, 4, 8):
                with self.subTest(bound=bound, capacity=capacity):
                    output = self.buffer(16 * capacity)
                    expected = keys[bisect.bisect_right(keys, bound):][:capacity]
                    arguments = (write_set, directory, roots, 1, bound, root, leaf, overflow, ownership, work)
                    self.assertEqual(self.call(45, 14, *arguments, output), (0, len(expected)))
                    result = self.contents(output, 16 * len(expected))
                    pairs = [(int.from_bytes(result[i:i + 8], "little"),
                              int.from_bytes(result[i + 8:i + 16], "little"))
                             for i in range(0, len(result), 16)]
                    self.assertEqual(pairs, [(key, int(key != 10)) for key in expected])
                    self.assertEqual(self.call(43, 17, write_set, roots, 3, bound, root, leaf, overflow,
                                               ownership, 2, work, output), (0, len(expected)))
                    self.assertEqual(self.contents(output, len(result)), result)
        for output in (self.buffer(0), self.buffer(15), self.buffer(17), roots):
            self.assertNotEqual(self.call(45, 14, write_set, directory, roots, 1, 0,
                                          root, leaf, overflow, ownership, work, output)[0], 0)
        self.assertNotEqual(self.call(45, 14, write_set, directory, roots, 1, -1,
                                      root, leaf, overflow, ownership, work, self.buffer(16))[0], 0)
        output = self.buffer(57)
        arguments = (write_set, directory, roots, 1, 0, root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 15, *arguments, output, 100), (0, 57))
        expected = ((2).to_bytes(8, "little") +
                    (1).to_bytes(8, "little") * 3 + b"x" +
                    (10).to_bytes(8, "little") + bytes(16))
        self.assertEqual(self.contents(output, 57), expected)
        self.assertEqual(self.call(43, 18, write_set, roots, 3, 0, root, leaf, overflow, ownership,
                                   2, work, output, 100), (0, 57))
        self.assertEqual(self.contents(output, 57), expected)
        self.assertEqual(self.call(45, 15, *arguments, output, 0), (0, 32))
        self.assertEqual(self.contents(output, 32),
                         (1).to_bytes(8, "little") * 3 + bytes(8))
        tight = self.buffer(32)
        self.assertEqual(self.call(45, 15, *arguments, tight, 100), (0, 32))
        self.assertEqual(self.contents(tight, 32), (1).to_bytes(8, "little") * 3 + bytes(8))
        deferred = self.buffer(81)
        self.assertEqual(self.call(45, 15, *arguments, deferred, 100), (0, 57))
        self.assertEqual(self.contents(deferred, 57), expected)
        descending = self.buffer(256)
        for bound in (0, 1, 2, 10, 11, 21, 31, 2**63 - 1):
            with self.subTest(reverse_bound=bound):
                expected_keys = [key for key in reversed(keys) if bound == 0 or key < bound]
                args = (write_set, directory, roots, 1, bound, root, leaf, overflow, ownership, work)
                error, used = self.call(45, 16, *args, descending, 100)
                self.assertEqual(error, 0)
                data = self.contents(descending, used)
                self.assertEqual(int.from_bytes(data[:8], "little"), len(expected_keys))
                offset, actual = 8, []
                for _ in expected_keys:
                    key = int.from_bytes(data[offset:offset + 8], "little")
                    size = int.from_bytes(data[offset + 8:offset + 16], "little")
                    copied = int.from_bytes(data[offset + 16:offset + 24], "little")
                    offset += 24
                    actual.append((key, size, data[offset:offset + copied]))
                    offset += copied
                self.assertEqual(actual, [(key, int(key != 10), b"" if key == 10 else b"x")
                                          for key in expected_keys])
                self.assertEqual(offset, used)
                self.assertEqual(self.call(43, 19, write_set, roots, 3, bound, root, leaf, overflow,
                                           ownership, 2, work, descending, 100), (0, used))
                self.assertEqual(self.contents(descending, used), data)
        self.assertEqual(self.call(45, 16, *arguments, tight, 0), (0, 32))
        self.assertEqual(int.from_bytes(self.contents(tight, 16)[8:], "little"), 2**63 - 1)
        for invalid in (self.buffer(31), roots):
            self.assertNotEqual(self.call(45, 16, *arguments, invalid, 100)[0], 0)
        self.assertNotEqual(self.call(45, 16, *arguments, descending, -1)[0], 0)
        self.assertNotEqual(self.call(45, 16, write_set, directory, roots, 1, -1,
                                      root, leaf, overflow, ownership, work, descending, 100)[0], 0)
        for invalid in (self.buffer(31), roots):
            self.assertNotEqual(self.call(45, 15, *arguments, invalid, 100)[0], 0)
        self.assertNotEqual(self.call(45, 15, *arguments, output, -1)[0], 0)
        self.assertNotEqual(self.call(45, 13, write_set, directory, roots, 1, -1,
                                      root, leaf, overflow, ownership, work, next_key)[0], 0)
        self.assertNotEqual(self.call(45, 13, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, self.buffer(7))[0], 0)
        self.assertNotEqual(self.call(45, 13, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, roots)[0], 0)
        self.assertNotEqual(self.call(45, 11, write_set, directory, roots, 2,
                                      root, leaf, overflow, ownership, work)[0], 0)
        self.assertNotEqual(self.call(45, 11, write_set, directory, roots, 1,
                                      root, root, overflow, ownership, work)[0], 0)
        self.assertEqual(self.call(45, 3, write_set, directory, roots, 1, 21,
                                   root, leaf, overflow, ownership, work)[0], 0)
        self.assertEqual(self.call(45, 11, *count_arguments), (0, len(keys) - 1))
        self.assertEqual(self.call(45, 13, write_set, directory, roots, 1, 20,
                                   root, leaf, overflow, ownership, work, next_key), (0, 1))
        self.assertEqual(int.from_bytes(self.contents(next_key, 8), "little"), 30)
        pairs = self.buffer(32)
        self.assertEqual(self.call(45, 14, write_set, directory, roots, 1, 20,
                                   root, leaf, overflow, ownership, work, pairs), (0, 2))
        self.assertEqual(int.from_bytes(self.contents(pairs, 8), "little"), 30)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_next_and_size_rejects_malformed_leaf(self):
        directory, bitmap, root = (self.buffer() for _ in range(3))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        database, cache = self.open_chain(
            "malformed-next", [self.contents(directory), self.contents(bitmap),
                               self.contents(root), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 1)
        roots, root, leaf, overflow, ownership, work, key = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(5), self.buffer(), self.buffer(8))
        self.assertNotEqual(self.call(45, 13, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, key)[0], 0)
        self.assertNotEqual(self.call(45, 14, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, self.buffer(16))[0], 0)
        self.assertNotEqual(self.call(45, 15, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, self.buffer(32), 100)[0], 0)
        self.assertNotEqual(self.call(45, 16, write_set, directory, roots, 1, 0,
                                      root, leaf, overflow, ownership, work, self.buffer(32), 100)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_batch_sizes_crosses_leaf_and_capacity_boundaries(self):
        directory, bitmap, root, left, right, scratch = (self.buffer() for _ in range(6))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 1, 3), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        self.assertEqual(self.call(14, 1, root, 4), (0, 0))
        self.assertEqual(self.call(14, 6, root, 0, 65, 5), (0, 0))
        for leaf in (left, right):
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
        empty, envelope = self.buffer(0), self.buffer(HEADER)
        self.assertEqual(self.call(23, 1, empty, 0, 0, envelope), (0, 0))
        for key in range(1, 131):
            leaf = left if key <= 65 else right
            self.assertEqual(self.call(13, 5, leaf, key, envelope, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain(
            "batch-sizes", [self.contents(directory), self.contents(bitmap), self.contents(root),
                            self.contents(left), self.contents(right)])
        _, write_set = self.call(18, 1, cache, 1)
        roots, root, leaf, overflow, ownership, work, output = (
            self.buffer(8), self.buffer(), self.buffer(), self.buffer(),
            self.buffer(6), self.buffer(), self.buffer(64 * 16))
        self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow, ownership, work),
                         (0, 130))
        for bound, first, count in ((0, 1, 64), (64, 65, 64), (128, 129, 2), (130, 0, 0)):
            self.assertEqual(self.call(45, 14, write_set, directory, roots, 1, bound,
                                       root, leaf, overflow, ownership, work, output), (0, count))
            entries = self.contents(output, count * 16)
            self.assertEqual([(int.from_bytes(entries[i:i + 8], "little"),
                               int.from_bytes(entries[i + 8:i + 16], "little"))
                              for i in range(0, len(entries), 16)],
                             [(key, 0) for key in range(first, first + count)])
        packed = self.buffer(8 + 64 * 24)
        for bound, first, count in ((0, 1, 64), (64, 65, 64), (128, 129, 2), (130, 0, 0)):
            self.assertEqual(self.call(45, 15, write_set, directory, roots, 1, bound,
                                       root, leaf, overflow, ownership, work, packed, 0),
                             (0, 8 + count * 24))
            entries = self.contents(packed, 8 + count * 24)
            self.assertEqual(int.from_bytes(entries[:8], "little"), count)
            self.assertEqual([(int.from_bytes(entries[i:i + 8], "little"), entries[i + 8:i + 24])
                              for i in range(8, len(entries), 24)],
                             [(key, bytes(16)) for key in range(first, first + count)])
        for bound, first, count in ((0, 130, 64), (67, 66, 64), (3, 2, 2), (1, 0, 0)):
            self.assertEqual(self.call(45, 16, write_set, directory, roots, 1, bound,
                                       root, leaf, overflow, ownership, work, packed, 0),
                             (0, 8 + count * 24))
            entries = self.contents(packed, 8 + count * 24)
            self.assertEqual(int.from_bytes(entries[:8], "little"), count)
            self.assertEqual([(int.from_bytes(entries[i:i + 8], "little"), entries[i + 8:i + 24])
                              for i in range(8, len(entries), 24)],
                             [(key, bytes(16)) for key in range(first, first - count, -1)])
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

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
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(43, 3, write_set, roots, 1, 2, root, leaf, overflow, ownership, 5, work)[0], 0)
        self.assertNotEqual(self.call(43, 2, write_set, roots, 1, 2, raw, 0, 1,
                                      root, leaf, overflow, ownership, 5, work, scratch)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(13, 5, second_leaf, 2, external, 0, HEADER, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 4, second_leaf), (0, 1))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(43, 1, *args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_directory_backed_edits_and_reopen(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/directory-tree.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_directory_tree())
        directory, first_root, first_leaf, second_root, second_leaf, bitmap, scratch = (
            self.buffer() for _ in range(7))
        self.assertEqual(self.call(44, 1, directory, 6), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 10, 4), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 20, 2), (0, 0))
        self.assertEqual(self.call(14, 1, first_root, 3), (0, 0))
        self.assertEqual(self.call(14, 1, second_root, 5), (0, 0))
        self.assertEqual(self.call(13, 10, first_leaf), (0, 0))
        self.assertEqual(self.call(13, 10, second_leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 5), (0, 0))
        database, cache = self.open_chain(
            "directory-trees", [self.contents(directory), self.contents(first_root), self.contents(first_leaf),
                                self.contents(second_root), self.contents(second_leaf), self.contents(bitmap)])
        _, write_set = self.call(18, 1, cache, 2)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(7), self.buffer())
        args = (write_set, directory, roots, root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 1, *args), (0, 0))
        self.assertEqual(self.call(9, 14, roots, 0), (0, 2))
        self.assertEqual(self.call(9, 14, roots, 8), (0, 4))
        self.assertNotEqual(self.call(45, 1, write_set, directory, self.buffer(8),
                                      root, leaf, overflow, ownership, work)[0], 0)
        self.assertEqual(self.call(44, 3, directory, 10, 5), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 1, directory), (0, 1))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(45, 1, *args)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(18, 6, write_set, 1), (0, 1))
        self.assertEqual(self.call(45, 1, *args), (0, 0))
        first, second = self.buffer(3), self.buffer(3)
        self.write(first, b"one")
        self.write(second, b"two")
        self.assertEqual(self.call(45, 2, write_set, directory, roots, 10, 10, first, 0, 3,
                                   root, leaf, overflow, ownership, work, scratch), (0, 5))
        self.assertEqual(self.call(45, 2, write_set, directory, roots, 20, 20, second, 0, 3,
                                   root, leaf, overflow, ownership, work, scratch), (0, 3))
        self.assertEqual(self.call(45, 1, *args), (0, 2))
        query = (write_set, directory, roots, 10, 10, root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 6, *query), (0, 1))
        self.assertEqual(self.call(45, 7, *query), (0, 3))
        output = self.buffer(5)
        self.assertEqual(self.call(45, 8, *query, output, 1), (0, 3))
        self.assertEqual(self.contents(output, 4)[1:], b"one")
        self.assertEqual(self.call(45, 9, write_set, directory, roots, 10, 0,
                                   root, leaf, overflow, ownership, work), (0, 10))
        self.assertEqual(self.call(45, 10, write_set, directory, roots, 10, 10,
                                   root, leaf, overflow, ownership, work), (0, 10))
        self.assertEqual(self.call(45, 6, write_set, directory, roots, 10, 11,
                                   root, leaf, overflow, ownership, work), (0, 0))
        self.assertNotEqual(self.call(45, 7, write_set, directory, roots, 10, 11,
                                      root, leaf, overflow, ownership, work)[0], 0)
        self.assertNotEqual(self.call(45, 8, *query, directory, 0)[0], 0)
        self.assertEqual(self.call(45, 2, write_set, directory, roots, 10, 11, first, 0, 0,
                                   root, leaf, overflow, ownership, work, scratch), (0, 5))
        self.assertEqual(self.call(45, 6, write_set, directory, roots, 10, 11,
                                   root, leaf, overflow, ownership, work), (0, 1))
        self.assertEqual(self.call(45, 7, write_set, directory, roots, 10, 11,
                                   root, leaf, overflow, ownership, work), (0, 0))
        self.assertEqual(self.call(45, 3, write_set, directory, roots, 10, 11,
                                   root, leaf, overflow, ownership, work), (0, 5))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(45, 2, write_set, directory, roots, 99, 1, first, 0, 3,
                                      root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertNotEqual(self.call(45, 2, write_set, directory, roots, 10, 1, roots, 0, 3,
                                      root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        journal = self.open_journal("directory-trees-temp")
        commit = self.loaded[45].gubid_lib_45_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        outcome = ctypes.c_int64(-1)
        error = commit(write_set, journal, 4501, scratch, self.buffer(16), self.buffer(2 * PAGE_SIZE),
                       directory, roots, root, leaf, overflow, ownership, work,
                       value(str(self.root).encode()), value(b"directory-trees"),
                       value(b"directory-trees-temp"), value(b"directory-trees-journal"), ctypes.byref(outcome))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(outcome.value, 2)
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "directory-trees").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 2)
            args = (write_set, directory, roots, root, leaf, overflow, ownership, work)
            self.assertEqual(self.call(45, 1, *args), (0, 2))
            self.assertEqual(self.call(45, 3, write_set, directory, roots, 10, 10,
                                       root, leaf, overflow, ownership, work), (0, 5))
            self.assertEqual(self.call(45, 1, *args), (0, 1))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_bootstrap_directory_backed_trees(self):
        name = "directory-bootstrap"
        database, cache = self.open_chain(name, [])
        _, write_set = self.call(18, 1, cache, 2)
        journal = self.open_journal(f"{name}-temp")
        table_ids, scratch, indexes, images, directory, root, leaf, bitmap = (
            self.buffer(16), self.buffer(), self.buffer(8), self.buffer(9 * PAGE_SIZE),
            self.buffer(), self.buffer(), self.buffer(), self.buffer())
        self.assertEqual(self.call(9, 15, table_ids, 0, 10), (0, 0))
        self.assertEqual(self.call(9, 15, table_ids, 8, 10), (0, 0))
        bootstrap = self.loaded[45].gubid_lib_45_fn_5
        bootstrap.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        bootstrap.restype = ctypes.c_int64
        outcome = ctypes.c_int64(-1)
        arguments = (write_set, journal, 4502, table_ids, 2, scratch, indexes, images,
                     directory, root, leaf, bitmap, value(str(self.root).encode()), value(name.encode()),
                     value(f"{name}-temp".encode()), value(f"{name}-journal".encode()), ctypes.byref(outcome))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertEqual(self.call(6, 13, images, 0, 17), (0, 0))
        self.assertNotEqual(bootstrap(*arguments), 0)
        for index, invalid in ((2, 0), (4, -1), (6, self.buffer(16)), (8, root)):
            changed = list(arguments)
            changed[index] = invalid
            self.assertNotEqual(bootstrap(*changed), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.contents(images, 1), b"\x11")
        self.assertEqual(self.call(9, 15, table_ids, 8, 20), (0, 0))
        error = bootstrap(*arguments)
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(outcome.value, 2)
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 2)
            roots, overflow, ownership, work = self.buffer(16), self.buffer(), self.buffer(9), self.buffer()
            self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow, ownership, work),
                             (0, 0))
            self.assertEqual(self.call(44, 4, directory, 10), (0, 3))
            self.assertEqual(self.call(44, 4, directory, 20), (0, 5))
            self.assertEqual(self.call(25, 2, work), (0, 2))
            payload = self.buffer(1)
            self.write(payload, b"x")
            self.assertEqual(self.call(45, 2, write_set, directory, roots, 20, 1, payload, 0, 1,
                                       root, leaf, overflow, ownership, work, scratch), (0, 6))
            self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow, ownership, work),
                             (0, 1))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_directory_backed_overflow_reads(self):
        directory, root, leaf, bitmap, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 4), (0, 0))
        self.assertEqual(self.call(44, 3, directory, 7, 2), (0, 0))
        self.assertEqual(self.call(14, 1, root, 3), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        envelope = self.buffer(HEADER)
        self.assertEqual(self.call(23, 2, 3, 5, envelope), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, HEADER, scratch), (0, 1))
        database, cache = self.open_chain(
            "directory-overflow", [self.contents(directory), self.contents(root), self.contents(leaf),
                                   self.contents(bitmap), self.fragment(0, b"big")])
        _, write_set = self.call(18, 1, cache, 2)
        roots, overflow, ownership, work, output = (
            self.buffer(8), self.buffer(), self.buffer(6), self.buffer(), self.buffer(5))
        query = (write_set, directory, roots, 7, 1, root, leaf, overflow, ownership, work)
        self.assertEqual(self.call(45, 7, *query), (0, 3))
        self.assertEqual(self.call(45, 8, *query, output, 1), (0, 3))
        self.assertEqual(self.contents(output, 4)[1:], b"big")
        self.assertNotEqual(self.call(45, 8, *query, output, 3)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_inline_changes_in_two_roots_commit_together(self):
        first_root, first_leaf, second_root, second_leaf, bitmap, scratch = (self.buffer() for _ in range(6))
        self.assertEqual(self.call(14, 1, first_root, 2), (0, 0))
        self.assertEqual(self.call(14, 1, second_root, 4), (0, 0))
        self.assertEqual(self.call(13, 10, first_leaf), (0, 0))
        self.assertEqual(self.call(13, 10, second_leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 4), (0, 0))
        database, cache = self.open_chain(
            "multi-root-commit", [self.contents(first_root), self.contents(first_leaf),
                                  self.contents(second_root), self.contents(second_leaf), self.contents(bitmap)])
        _, write_set = self.call(18, 1, cache, 2)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(16), self.buffer(), self.buffer(), self.buffer(), self.buffer(6), self.buffer())
        self.assertEqual(self.call(9, 15, roots, 0, 1), (0, 0))
        self.assertEqual(self.call(9, 15, roots, 8, 3), (0, 0))
        first, second = self.buffer(3), self.buffer(3)
        self.write(first, b"one")
        self.write(second, b"two")
        self.assertEqual(self.call(43, 2, write_set, roots, 1, 10, first, 0, 3,
                                   root, leaf, overflow, ownership, 5, work, scratch), (0, 2))
        self.assertEqual(self.call(43, 2, write_set, roots, 3, 20, second, 0, 3,
                                   root, leaf, overflow, ownership, 5, work, scratch), (0, 4))
        self.assertEqual(self.call(43, 1, write_set, roots, root, leaf, overflow, ownership, 5, work), (0, 2))
        self.assertEqual(self.call(43, 3, write_set, roots, 1, 99, root, leaf, overflow, ownership, 5, work),
                         (0, 0))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(43, 2, write_set, roots, 2, 1, first, 0, 3,
                                      root, leaf, overflow, ownership, 5, work, scratch)[0], 0)
        self.assertNotEqual(self.call(43, 2, write_set, roots, 1, 10, first, 0, 4,
                                      root, leaf, overflow, ownership, 5, work, scratch)[0], 0)
        self.assertNotEqual(self.call(43, 2, write_set, roots, 1, 11, self.buffer(MAX_INLINE), 0, MAX_INLINE,
                                      root, leaf, overflow, ownership, 5, work, scratch)[0], 0)
        self.assertNotEqual(self.call(43, 2, write_set, roots, 1, 10, first, 0, 3,
                                      root, leaf, overflow, ownership, 5, work, root)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        journal = self.open_journal("multi-root-commit-temp")
        commit = self.loaded[43].gubid_lib_43_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        outcome = ctypes.c_int64(-1)
        error = commit(write_set, journal, 4301, scratch, self.buffer(16), self.buffer(2 * PAGE_SIZE),
                       roots, root, leaf, overflow, ownership, 5, work, value(str(self.root).encode()),
                       value(b"multi-root-commit"), value(b"multi-root-commit-temp"),
                       value(b"multi-root-commit-journal"), ctypes.byref(outcome))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(outcome.value, 2)
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "multi-root-commit").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 2)
            self.assertEqual(self.call(43, 1, write_set, roots, root, leaf, overflow, ownership, 5, work), (0, 2))
            for page, key, expected in ((2, 10, b"one"), (4, 20, b"two")):
                self.assertEqual(self.call(18, 4, write_set, page, leaf), (0, 0))
                envelope, output = self.buffer(HEADER + 3), self.buffer(3)
                self.assertEqual(self.call(13, 4, leaf, key, envelope, 0), (0, HEADER + 3))
                self.assertEqual(self.call(23, 6, envelope, 0, output, 0, 3), (0, 3))
                self.assertEqual(self.contents(output, 3), expected)
            self.assertEqual(self.call(43, 3, write_set, roots, 1, 10, root, leaf, overflow, ownership, 5, work),
                             (0, 2))
            self.assertEqual(self.call(43, 1, write_set, roots, root, leaf, overflow, ownership, 5, work), (0, 1))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
