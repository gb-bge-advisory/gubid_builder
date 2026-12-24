import random
import unittest

from gubid.adjacency_key import (decode_incoming_key, decode_outgoing_key, incoming_key,
                                 incoming_prefix, outgoing_key, outgoing_prefix, prefix_upper_bound)


class AdjacencyKeyTests(unittest.TestCase):
    def test_seeded_key_order_round_trip_and_prefix_ranges(self):
        rng = random.Random(20261225)
        signed = [-(2**63), -1, 0, 1, 2**63 - 1]
        nodes = [0, 1, 2, 2**63 - 1]
        outgoing = {(source, position, edge)
                    for source in nodes for position in signed for edge in signed}
        incoming = {(target, source, position, edge)
                    for target in nodes[1:] for source in nodes for position in signed for edge in signed}
        for _ in range(500):
            source = rng.randrange(2**63)
            target = rng.randrange(1, 2**63)
            position, edge = rng.randrange(-(2**63), 2**63), rng.randrange(-(2**63), 2**63)
            outgoing.add((source, position, edge))
            incoming.add((target, source, position, edge))
        out_keys = sorted(outgoing_key(*row) for row in outgoing)
        in_keys = sorted(incoming_key(*row) for row in incoming)
        self.assertEqual([decode_outgoing_key(key) for key in out_keys], sorted(outgoing))
        self.assertEqual([decode_incoming_key(key) for key in in_keys], sorted(incoming))
        for node in nodes:
            prefix = outgoing_prefix(node)
            actual = [decode_outgoing_key(key) for key in out_keys if prefix <= key < prefix_upper_bound(prefix)]
            self.assertEqual(actual, [row for row in sorted(outgoing) if row[0] == node])
            if node:
                prefix = incoming_prefix(node)
                actual = [decode_incoming_key(key) for key in in_keys if prefix <= key < prefix_upper_bound(prefix)]
                self.assertEqual(actual, [row for row in sorted(incoming) if row[0] == node])

    def test_invalid_key_components_and_encodings(self):
        for bad in (True, -1, 2**63, 1.0, None):
            with self.subTest(source=bad), self.assertRaises(ValueError):
                outgoing_key(bad, 0, 0)
            with self.subTest(target=bad), self.assertRaises(ValueError):
                incoming_key(bad, 0, 0, 0)
        with self.assertRaises(ValueError):
            incoming_prefix(0)
        for bad in (True, -(2**63) - 1, 2**63, None):
            with self.subTest(position=bad), self.assertRaises(ValueError):
                outgoing_key(0, bad, 0)
            with self.subTest(edge=bad), self.assertRaises(ValueError):
                incoming_key(1, 0, 0, bad)
        for bad in (b"", b"\x00" * 23, b"\x80" + b"\x00" * 23, bytearray(24)):
            with self.subTest(outgoing=bad), self.assertRaises(ValueError):
                decode_outgoing_key(bad)
        for bad in (b"", b"\x00" * 32, b"\x80" + b"\x00" * 31,
                    b"\x00" * 7 + b"\x01" + b"\x80" + b"\x00" * 23, bytearray(32)):
            with self.subTest(incoming=bad), self.assertRaises(ValueError):
                decode_incoming_key(bad)
        for bad in (b"", b"\x80" + b"\x00" * 7, bytearray(8)):
            with self.subTest(prefix=bad), self.assertRaises(ValueError):
                prefix_upper_bound(bad)
