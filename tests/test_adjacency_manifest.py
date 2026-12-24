import unittest
import zlib

from gubid.adjacency_manifest import MAX_PAGES, decode_manifest, encode_manifest


class AdjacencyManifestTests(unittest.TestCase):
    def test_round_trip_and_page_format(self):
        page = encode_manifest(2, MAX_PAGES - 1)
        self.assertEqual(len(page), 4096)
        self.assertEqual(page[:8], b"GUBIDM01")
        self.assertEqual(decode_manifest(page), (2, MAX_PAGES - 1))
        self.assertEqual(int.from_bytes(page[-4:], "little"), zlib.adler32(page[:-4]))

    def test_invalid_roots(self):
        for outgoing, incoming in ((1, 2), (2, 1), (2, 2), (MAX_PAGES, 2), (2, MAX_PAGES),
                                   (True, 2), (2, False), (-1, 2)):
            with self.subTest(outgoing=outgoing, incoming=incoming), self.assertRaises(ValueError):
                encode_manifest(outgoing, incoming)

    def test_rejects_malformed_and_noncanonical_pages(self):
        valid = encode_manifest(2, 3)
        for page in (b"", bytearray(valid), b"X" + valid[1:], valid[:-1], valid[:-5] + b"\x01" + valid[-4:]):
            with self.subTest(page_type=type(page), length=len(page)), self.assertRaises(ValueError):
                decode_manifest(page)
        for offset, data in ((8, (3).to_bytes(8, "little")), (16, bytes(8)), (24, b"\x01")):
            page = bytearray(valid)
            page[offset:offset + len(data)] = data
            page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                decode_manifest(bytes(page))


if __name__ == "__main__":
    unittest.main()
