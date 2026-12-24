import bisect
import random
import unittest

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE
from gubid.adjacency_root import delete_root, empty_root, insert_root, read_root, route_root


class AdjacencyRootTests(unittest.TestCase):
    def key(self, kind, value):
        if kind == OUTGOING:
            return outgoing_key(value % 5, value - 50, -value)
        return incoming_key(value % 5 + 1, value % 3, value - 50, -value)

    def test_seeded_mutations_and_routing(self):
        for kind in (OUTGOING, INCOMING):
            rng = random.Random(20261229)
            page, reference = empty_root(kind), {}
            for _ in range(500):
                number = rng.randrange(80)
                key, child = self.key(kind, number), number + 1
                before = page
                if rng.randrange(2):
                    if key in reference:
                        with self.assertRaises(ValueError):
                            insert_root(page, key, child)
                        self.assertEqual(page, before)
                    else:
                        page = insert_root(page, key, child)
                        reference[key] = child
                else:
                    page, changed = delete_root(page, key)
                    self.assertEqual(changed, key in reference)
                    reference.pop(key, None)
                    if not changed:
                        self.assertIs(page, before)
                ordered = sorted(reference)
                self.assertEqual(read_root(page), (kind, [(item, reference[item]) for item in ordered]))
                query = self.key(kind, rng.randrange(100))
                slot = max(0, bisect.bisect_right(ordered, query) - 1)
                self.assertEqual(route_root(page, query), reference[ordered[slot]] if ordered else None)

    def test_capacity_duplicates_and_page_preservation(self):
        for kind in (OUTGOING, INCOMING):
            page = empty_root(kind)
            capacity = (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8)
            for value in range(capacity):
                page = insert_root(page, self.key(kind, value), value + 1)
            original = page
            for key, child in ((self.key(kind, 0), capacity + 2),
                               (self.key(kind, capacity + 1), 1),
                               (self.key(kind, capacity + 1), capacity + 2)):
                with self.assertRaises(ValueError):
                    insert_root(page, key, child)
                self.assertEqual(page, original)
            for child in (0, -1, 2**63, True):
                with self.assertRaises(ValueError):
                    insert_root(page, self.key(kind, capacity + 1), child)
            page, removed = delete_root(page, self.key(kind, 0))
            self.assertTrue(removed)
            page = insert_root(page, self.key(kind, capacity + 1), capacity + 2)
            self.assertEqual(len(read_root(page)[1]), capacity)

    def test_malformed_pages(self):
        for kind in (OUTGOING, INCOMING):
            page = insert_root(empty_root(kind), self.key(kind, 1), 11)
            page = insert_root(page, self.key(kind, 2), 12)
            size = KEY_SIZES[kind]
            stride = size + 8
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (PAGE_SIZE - 1, 1),
                                  (HEADER_SIZE, 128)):
                bad = bytearray(page)
                bad[offset] = value
                corruptions.append(bytes(bad))
            for change in ("count", "zero-child", "large-child", "duplicate-child", "duplicate-key", "reverse"):
                bad = bytearray(page)
                if change == "count":
                    bad[10:12] = (65535).to_bytes(2, "little")
                elif change == "zero-child":
                    bad[HEADER_SIZE + size:HEADER_SIZE + stride] = bytes(8)
                elif change == "large-child":
                    bad[HEADER_SIZE + size:HEADER_SIZE + stride] = (2**63).to_bytes(8, "little")
                elif change == "duplicate-child":
                    bad[HEADER_SIZE + stride + size:HEADER_SIZE + 2 * stride] = \
                        bad[HEADER_SIZE + size:HEADER_SIZE + stride]
                elif change == "duplicate-key":
                    bad[HEADER_SIZE + stride:HEADER_SIZE + stride + size] = bad[HEADER_SIZE:HEADER_SIZE + size]
                else:
                    left = bytes(bad[HEADER_SIZE:HEADER_SIZE + stride])
                    bad[HEADER_SIZE:HEADER_SIZE + stride] = bad[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride]
                    bad[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride] = left
                corruptions.append(bytes(bad))
            for bad in (b"", bytearray(page), *corruptions):
                with self.subTest(kind=kind, header=bad[:16]), self.assertRaises(ValueError):
                    read_root(bad)
        for bad in (0, 3, True, None):
            with self.assertRaises(ValueError):
                empty_root(bad)
