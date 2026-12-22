import ctypes
import json
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_graph_records import EDGE_SIZE, NODE_HEADER, build as generate
import tests.test_two_level as base


MIN_I64 = -(2**63)
MAX_I64 = 2**63 - 1


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class GraphRecordTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(27, cls.root / "graph-records.sqlite")
        import_source(28, cls.root / "utf8.sqlite")
        cls.graph_manifests = {}
        for linkage in ("static", "shared"):
            _, _, _, utf8_manifest = build_library(
                cls.root / "utf8.sqlite", f"graph-records-utf8-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage)
            _, _, artifact, manifest = build_library(
                cls.root / "graph-records.sqlite", f"graph-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["page"], utf8_manifest])
            cls.graph_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[27] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_nodes_round_trip_signed_kind_and_intention(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/graph-records.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.graph_manifests["shared"].read_text())["exports"], list(range(1, 15)))
        data = "GUBID café".encode() + b"\x00tail"
        source, node, destination = self.buffer(32), self.buffer(NODE_HEADER + len(data)), self.buffer(32)
        self.write(source, data, 2)
        for kind in (MIN_I64, -2, -1, 0, 1, MAX_I64):
            for active in (0, 1):
                self.assertEqual(self.call(27, 1, kind, active, source, 2, len(data), node), (0, 0))
                self.assertEqual(self.call(27, 2, node), (0, len(data)))
                self.assertEqual(self.call(27, 3, node), (0, kind))
                self.assertEqual(self.call(27, 4, node), (0, active))
                self.assertEqual(self.call(27, 5, node, 0, destination, 3, len(data)), (0, len(data)))
                self.assertEqual(self.contents(destination, len(data) + 3)[3:], data)
        before = self.contents(node, NODE_HEADER + len(data))
        for active, offset, length in ((-1, 2, len(data)), (2, 2, len(data)),
                                       (1, -1, len(data)), (1, 2, -1), (1, 32, len(data))):
            self.assertNotEqual(self.call(27, 1, 1, active, source, offset, length, node)[0], 0)
            self.assertEqual(self.contents(node, NODE_HEADER + len(data)), before)
        self.assertNotEqual(self.call(27, 1, 1, 1, node, 0, len(data), node)[0], 0)
        self.assertNotEqual(self.call(27, 5, node, 0, node, 0, 1)[0], 0)
        self.assertNotEqual(self.call(27, 5, node, len(data), destination, 0, 1)[0], 0)
        empty = self.buffer(NODE_HEADER)
        self.assertEqual(self.call(27, 1, 0, 1, source, 32, 0, empty), (0, 0))
        self.assertEqual(self.call(27, 2, empty), (0, 0))

    def test_checked_intention_text_rejects_malformed_utf8_without_writing(self):
        source, node = self.buffer(8), self.buffer(NODE_HEADER + 3)
        self.write(source, "€".encode())
        self.assertEqual(self.call(27, 14, 7, 1, source, 0, 3, node), (0, 0))
        self.assertEqual(self.call(27, 13, node), (0, 1))
        before = self.contents(node, NODE_HEADER + 3)
        self.write(source, b"\xed\xa0\x80")
        self.assertNotEqual(self.call(27, 14, 7, 1, source, 0, 3, node)[0], 0)
        self.assertEqual(self.contents(node, NODE_HEADER + 3), before)
        self.assertEqual(self.call(27, 1, 7, 1, source, 0, 3, node), (0, 0))
        self.assertEqual(self.call(27, 2, node), (0, 3))
        self.assertNotEqual(self.call(27, 13, node)[0], 0)

    def test_edge_round_trip_and_constraints(self):
        record = self.buffer(EDGE_SIZE)
        randomizer = random.Random(1927)
        pairs = [(MIN_I64, MAX_I64), (MAX_I64, MIN_I64), (-1, 0), (0, -1)]
        pairs += [(randomizer.randrange(MIN_I64, MAX_I64 + 1),
                   randomizer.randrange(MIN_I64, MAX_I64 + 1)) for _ in range(40)]
        for edge_id, position in pairs:
            for source, target, kind in ((0, 1, 1), (1, MAX_I64, 2)):
                self.assertEqual(self.call(27, 6, edge_id, source, target, kind, position, record), (0, 0))
                self.assertEqual(self.call(27, 7, record), (0, 0))
                for operation, expected in enumerate((edge_id, source, target, kind, position), 8):
                    self.assertEqual(self.call(27, operation, record), (0, expected))
        before = self.contents(record, EDGE_SIZE)
        for source, target, kind in ((-1, 1, 1), (0, 1, 2), (1, 0, 1), (1, -1, 1), (1, 1, 0), (1, 1, 3)):
            self.assertNotEqual(self.call(27, 6, 1, source, target, kind, 0, record)[0], 0)
            self.assertEqual(self.contents(record, EDGE_SIZE), before)
        self.assertNotEqual(self.call(27, 6, 1, 1, 1, 1, 0, self.buffer(EDGE_SIZE - 1))[0], 0)

    def test_corruption_and_record_lengths_are_rejected(self):
        record = self.buffer(EDGE_SIZE)
        self.assertEqual(self.call(27, 6, 1, 1, 2, 1, -4, record), (0, 0))
        for offset, byte in ((0, 0), (8, 2), (10, 1), (23, 128), (32, 0), (40, 3), (55, 128)):
            self.assertEqual(self.call(27, 6, 1, 1, 2, 1, -4, record), (0, 0))
            self.assertEqual(self.call(6, 13, record, offset, byte), (0, 0))
            self.assertNotEqual(self.call(27, 7, record)[0], 0)
        self.assertNotEqual(self.call(27, 7, self.buffer(EDGE_SIZE + 1))[0], 0)
        source, node = self.buffer(1), self.buffer(NODE_HEADER + 1)
        self.write(source, b"a")
        for offset, byte in ((0, 0), (8, 2), (9, 2), (10, 1), (23, 128), (24, 2)):
            self.assertEqual(self.call(27, 1, 1, 1, source, 0, 1, node), (0, 0))
            self.assertEqual(self.call(6, 13, node, offset, byte), (0, 0))
            self.assertNotEqual(self.call(27, 2, node)[0], 0)
        self.assertNotEqual(self.call(27, 2, self.buffer(NODE_HEADER - 1))[0], 0)

    def test_records_can_be_stored_in_numeric_key_map(self):
        source, node, page, scratch = self.buffer(4), self.buffer(NODE_HEADER + 4), self.buffer(), self.buffer()
        self.write(source, b"node")
        self.assertEqual(self.call(27, 1, 17, 1, source, 0, 4, node), (0, 0))
        self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, page, 123, node, 0, NODE_HEADER + 4, scratch), (0, 1))
        stored = self.buffer(NODE_HEADER + 4)
        self.assertEqual(self.call(13, 4, page, 123, stored, 0), (0, NODE_HEADER + 4))
        self.assertEqual(self.call(27, 3, stored), (0, 17))
        self.assertEqual(self.call(27, 2, stored), (0, 4))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "graph-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, _, utf8_manifest = build_library(
            self.root / "utf8.sqlite", "graph-utf8-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, artifact, _ = build_library(
            self.root / "graph-records.sqlite", "graph-records-windows",
            cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
            linkage="static", libraries=[page_manifest, utf8_manifest])
        self.assertTrue(artifact.exists())
