import bisect
import random
import unittest

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import (HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE,
                                  delete_leaf, empty_leaf, find_leaf, insert_leaf, read_leaf)


class AdjacencyLeafTests(unittest.TestCase):
    def key(self, kind, value):
        if kind == OUTGOING:
            return outgoing_key(value % 5, value - 100, -value)
        return incoming_key(value % 5 + 1, value % 3, value - 100, -value)

    def test_seeded_mutations_match_sorted_reference(self):
        for kind in (OUTGOING, INCOMING):
            with self.subTest(kind=kind):
                rng = random.Random(20261226)
                page, reference = empty_leaf(kind), []
                for _ in range(600):
                    key = self.key(kind, rng.randrange(100))
                    slot = bisect.bisect_left(reference, key)
                    present = slot < len(reference) and reference[slot] == key
                    self.assertEqual(find_leaf(page, key), (slot, present))
                    before = page
                    if rng.randrange(2):
                        page, inserted = insert_leaf(page, key)
                        self.assertEqual(inserted, not present)
                        if not present:
                            reference.insert(slot, key)
                        else:
                            self.assertIs(page, before)
                    else:
                        page, deleted = delete_leaf(page, key)
                        self.assertEqual(deleted, present)
                        if present:
                            reference.pop(slot)
                        else:
                            self.assertIs(page, before)
                    self.assertEqual(read_leaf(page), (kind, reference))
                    self.assertEqual(len(page), PAGE_SIZE)

    def test_capacity_duplicates_and_reclamation(self):
        for kind in (OUTGOING, INCOMING):
            with self.subTest(kind=kind):
                capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
                page = empty_leaf(kind)
                for value in range(capacity):
                    page, inserted = insert_leaf(page, self.key(kind, value))
                    self.assertTrue(inserted)
                original = page
                self.assertEqual(insert_leaf(page, self.key(kind, 0)), (page, False))
                with self.assertRaisesRegex(ValueError, "full"):
                    insert_leaf(page, self.key(kind, capacity))
                self.assertEqual(page, original)
                page, deleted = delete_leaf(page, self.key(kind, 0))
                self.assertTrue(deleted)
                page, inserted = insert_leaf(page, self.key(kind, capacity))
                self.assertTrue(inserted)
                self.assertEqual(len(read_leaf(page)[1]), capacity)

    def test_malformed_pages_and_keys_are_rejected(self):
        for kind in (OUTGOING, INCOMING):
            page, _ = insert_leaf(empty_leaf(kind), self.key(kind, 1))
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (PAGE_SIZE - 1, 1)):
                altered = bytearray(page)
                altered[offset] = value
                corruptions.append(bytes(altered))
            altered = bytearray(page)
            altered[10:12] = (65535).to_bytes(2, "little")
            corruptions.append(bytes(altered))
            altered = bytearray(page)
            altered[HEADER_SIZE] = 128
            corruptions.append(bytes(altered))
            duplicate = bytearray(page)
            size = KEY_SIZES[kind]
            duplicate[10:12] = (2).to_bytes(2, "little")
            duplicate[HEADER_SIZE + size:HEADER_SIZE + 2 * size] = duplicate[HEADER_SIZE:HEADER_SIZE + size]
            corruptions.append(bytes(duplicate))
            for bad in (b"", bytearray(page), *corruptions):
                with self.subTest(kind=kind, bad=bad[:16]), self.assertRaises(ValueError):
                    read_leaf(bad)
            for operation in (find_leaf, insert_leaf, delete_leaf):
                with self.assertRaises(ValueError):
                    operation(page, b"\x00")
            self.assertEqual(read_leaf(page)[1], [self.key(kind, 1)])
        for bad in (0, 3, True, None):
            with self.assertRaises(ValueError):
                empty_leaf(bad)
