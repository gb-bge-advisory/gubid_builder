import unittest

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import INCOMING, OUTGOING, empty_leaf, insert_leaf, split_leaf
from gubid.adjacency_root import empty_root, insert_root, read_root
from gubid.adjacency_tree import validate_tree


class AdjacencyTreeTests(unittest.TestCase):
    def key(self, kind, value):
        return (outgoing_key(value, 0, -value) if kind == OUTGOING else
                incoming_key(value + 1, 0, 0, -value))

    def tree(self, kind):
        page = empty_leaf(kind)
        for value in range(10):
            page, _ = insert_leaf(page, self.key(kind, value))
        first, rest = split_leaf(page, 4)
        second, third = split_leaf(rest, 3)
        root = empty_root(kind)
        for minimum, child in ((self.key(kind, 0), 9), (self.key(kind, 4), 12), (self.key(kind, 7), 15)):
            root = insert_root(root, minimum, child)
        return root, {9: first, 12: second, 15: third}

    def test_valid_empty_and_multi_leaf_trees(self):
        for kind in (OUTGOING, INCOMING):
            self.assertEqual(validate_tree(empty_root(kind), {}), {"children": 0, "keys": 0})
            root, leaves = self.tree(kind)
            self.assertEqual(validate_tree(root, leaves), {"children": 3, "keys": 10})

    def test_rejects_missing_extra_empty_wrong_kind_and_invalid_ranges(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            with self.assertRaises(ValueError):
                validate_tree(root, {9: leaves[9], 12: leaves[12]})
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {17: leaves[9]})
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: empty_leaf(kind)})
            other = INCOMING if kind == OUTGOING else OUTGOING
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: empty_leaf(other)})
            changed, _ = insert_leaf(leaves[9], self.key(kind, 5))
            with self.assertRaisesRegex(ValueError, "range"):
                validate_tree(root, leaves | {9: changed})
            changed, _ = insert_leaf(leaves[12], self.key(kind, 3))
            with self.assertRaisesRegex(ValueError, "separator"):
                validate_tree(root, leaves | {12: changed})
            bad = bytearray(leaves[12])
            bad[0] = 0
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: bytes(bad)})
            self.assertEqual(read_root(root)[1][1][1], 12)
