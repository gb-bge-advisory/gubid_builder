import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_graph_validation import build as generate_validation
from scripts.generate_graph_records import EDGE_SIZE, NODE_HEADER
from scripts.generate_node_store import MAX_INLINE, build as generate
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_io import Value, value
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
import tests.test_two_level as base
import tests.test_value_tree as tree


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class NodeStoreTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        tree.ValueTreeTests.setUpClass.__func__(cls)
        for library, name in ((27, "graph-records"), (28, "utf8"), (29, "node-store"),
                              (30, "edge-store"), (31, "graph-validation"), (32, "constant-records"),
                              (33, "integer-constant-store"), (34, "text-constant-store"),
                              (55, "bytes-constant-store"), (56, "byte-catalog-validation"),
                              (57, "byte-graph-validation"), (58, "byte-validated-growth"),
                              (35, "constant-validation"), (36, "metadata-records"), (37, "metadata-store"),
                              (38, "metadata-validation"), (39, "binding-records"),
                              (40, "export-store"), (41, "import-store"), (42, "binding-validation"),
                              (43, "multi-tree"), (44, "root-directory"), (45, "directory-tree"),
                              (46, "graph-catalog"), (47, "catalog-validation"),
                              (48, "signed-edges"), (49, "signed-graph-validation"), (50, "shared-splits"),
                              (51, "growing-catalog"), (52, "shared-growth"), (53, "validated-growth"),
                              (54, "shared-overflow")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.node_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, _, utf8 = build_library(
                cls.root / "utf8.sqlite", f"node-utf8-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, records_artifact, records = build_library(
                cls.root / "graph-records.sqlite", f"node-records-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[manifests["page"], utf8])
            _, _, artifact, manifest = build_library(
                cls.root / "node-store.sqlite", f"node-store-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                           cls.envelope_manifests[linkage], cls.value_tree_manifests[linkage], records])
            cls.node_manifests[linkage] = manifest
            _, _, edge_artifact, edge_manifest = build_library(
                cls.root / "edge-store.sqlite", f"edge-store-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                           cls.envelope_manifests[linkage], cls.value_tree_manifests[linkage], records])
            cls.node_manifests[f"edge-{linkage}"] = edge_manifest
            _, _, graph_artifact, graph_manifest = build_library(
                cls.root / "graph-validation.sqlite", f"graph-validation-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], cls.write_manifests[linkage], records, manifest, edge_manifest])
            cls.node_manifests[f"validation-{linkage}"] = graph_manifest
            if linkage == "shared":
                cls.loaded[27] = ctypes.CDLL(str(records_artifact))
                cls.loaded[29] = ctypes.CDLL(str(artifact))
                cls.loaded[30] = ctypes.CDLL(str(edge_artifact))
                cls.loaded[31] = ctypes.CDLL(str(graph_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_insert_read_reclaim_and_reopen(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/node-store.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.node_manifests["shared"].read_text())["exports"], list(range(1, 10)))
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 8), (0, 0))
        for page_id in range(4, 10):
            self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
        name = "node-store-roundtrip"
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap)] + [bytes(PAGE_SIZE)] * 6)
        _, write_set = self.call(18, 1, cache, 6)
        root, leaf, overflow, ownership, left, right, bitmap_work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(10), self.buffer(), self.buffer(),
            self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        small_text = "café".encode()
        large_text = b"x" * (MAX_INLINE + 1)
        records = []
        for kind, data in ((-7, small_text), (10, large_text)):
            source, record = self.buffer(len(data)), self.buffer(NODE_HEADER + len(data))
            self.write(source, data)
            self.assertEqual(self.call(27, 14, kind, 1, source, 0, len(data), record), (0, 0))
            records.append(record)
        insert_args = (root, leaf, overflow, ownership, left, right, scratch, 3,
                       bitmap_work, target, indexes, images)
        exists_args = (root, leaf, overflow, ownership, 3, bitmap_work)
        self.assertEqual(self.call(29, 3, write_set, 1, *exists_args), (0, 0))
        self.assertEqual(self.call(29, 6, write_set, 1, *exists_args), (0, 0))
        self.assertEqual(self.call(29, 9, write_set, *exists_args), (0, 0))
        for node_id, record in enumerate(records, 1):
            self.assertEqual(self.call(29, 1, write_set, node_id, record, *insert_args), (0, 1))
            self.assertEqual(self.call(29, 3, write_set, node_id, *exists_args), (0, 1))
            size = self.call(6, 11, record)[1]
            self.assertEqual(self.call(29, 6, write_set, node_id, *exists_args), (0, size))
            destination = self.buffer(size)
            self.assertEqual(self.call(29, 2, write_set, node_id, root, leaf, overflow, ownership,
                                       destination, 3, bitmap_work), (0, size))
            self.assertEqual(self.contents(destination, size), self.contents(record, size))
        self.assertEqual(self.call(29, 7, write_set, 0, *exists_args), (0, 1))
        self.assertEqual(self.call(29, 7, write_set, 1, *exists_args), (0, 2))
        self.assertEqual(self.call(29, 7, write_set, 2, *exists_args), (0, 0))
        self.assertEqual(self.call(29, 8, write_set, 0, *exists_args), (0, 0))
        self.assertEqual(self.call(29, 8, write_set, 2, *exists_args), (0, 2))
        self.assertEqual(self.call(29, 9, write_set, *exists_args), (0, 2))
        self.assertNotEqual(self.call(29, 7, write_set, -1, *exists_args)[0], 0)
        self.assertEqual(self.call(29, 5, write_set, 1, records[1], *insert_args), (0, 1))
        destination = self.buffer(NODE_HEADER + len(large_text))
        self.assertEqual(self.call(29, 2, write_set, 1, root, leaf, overflow, ownership,
                                   destination, 3, bitmap_work), (0, NODE_HEADER + len(large_text)))
        self.assertEqual(self.contents(destination, NODE_HEADER + len(large_text)),
                         self.contents(records[1], NODE_HEADER + len(large_text)))
        self.assertEqual(self.call(29, 5, write_set, 1, records[0], *insert_args), (0, 1))
        self.assertEqual(self.call(29, 5, write_set, 2, records[1], *insert_args), (0, 1))
        delete_args = (root, leaf, right, overflow, ownership, scratch, 3, bitmap_work)
        self.assertEqual(self.call(29, 4, write_set, 2, *delete_args), (0, 1))
        self.assertEqual(self.call(24, 33, write_set, *exists_args), (0, 1))
        self.assertEqual(self.call(25, 2, bitmap_work), (0, 6))
        self.assertEqual(self.call(29, 1, write_set, 2, records[1], *insert_args), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(29, 1, write_set, 1, records[0], *insert_args)[0], 0)
        self.assertNotEqual(self.call(29, 1, write_set, 0, records[0], *insert_args)[0], 0)
        self.assertNotEqual(self.call(29, 1, write_set, 3, records[0], root, root, overflow, ownership,
                                      left, right, scratch, 3, bitmap_work, target, indexes, images)[0], 0)
        invalid_source, invalid_record = self.buffer(1), self.buffer(NODE_HEADER + 1)
        self.write(invalid_source, b"\xff")
        self.assertEqual(self.call(27, 1, 1, 1, invalid_source, 0, 1, invalid_record), (0, 0))
        self.assertNotEqual(self.call(29, 1, write_set, 3, invalid_record, *insert_args)[0], 0)
        self.assertNotEqual(self.call(29, 5, write_set, 1, invalid_record, *insert_args)[0], 0)
        self.assertNotEqual(self.call(29, 5, write_set, 3, records[0], *insert_args)[0], 0)
        self.assertNotEqual(self.call(29, 2, write_set, 1, root, leaf, overflow, ownership,
                                      self.buffer(1), 3, bitmap_work)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(29, 2, write_set, 3, root, leaf, overflow, ownership,
                                   self.buffer(1), 3, bitmap_work), (0, 0))
        journal = self.open_journal(f"{name}-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        count = self.call(18, 3, write_set)[1]
        error = commit(write_set, journal, 2901, scratch, self.buffer(count * 8),
                       self.buffer(count * PAGE_SIZE), root, leaf, overflow, ownership,
                       3, bitmap_work, value(str(self.root).encode()), value(name.encode()),
                       value(f"{name}-temp".encode()), value(f"{name}-journal".encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / name).encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 6)
            size = NODE_HEADER + len(large_text)
            destination = self.buffer(size)
            self.assertEqual(self.call(29, 2, write_set, 2, root, leaf, overflow, ownership,
                                       destination, 3, bitmap_work), (0, size))
            self.assertEqual(self.contents(destination, size), self.contents(records[1], size))
            delete_args = (root, leaf, right, overflow, ownership, scratch, 3, bitmap_work)
            self.assertEqual(self.call(29, 4, write_set, 2, *delete_args), (0, 1))
            self.assertEqual(self.call(29, 4, write_set, 2, *delete_args), (0, 0))
            self.assertEqual(self.call(29, 4, write_set, 1, *delete_args), (0, 1))
            self.assertEqual(self.call(24, 33, write_set, *exists_args), (0, 0))
            self.assertEqual(self.call(25, 2, bitmap_work), (0, 6))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_insert_split_and_no_free_page_rollback(self):
        for free in (False, True):
            with self.subTest(free=free):
                routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                pages = 5 if free else 4
                self.assertEqual(self.call(25, 1, bitmap, 2, pages - 2), (0, 0))
                if free:
                    self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
                database, cache = self.open_chain(
                    f"node-store-split-{int(free)}",
                    [self.contents(routing), self.contents(leaf), self.contents(bitmap)]
                    + ([bytes(PAGE_SIZE)] if free else []))
                _, write_set = self.call(18, 1, cache, 5)
                root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(pages), self.buffer(), self.buffer(),
                    self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
                args = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
                source, first = self.buffer(3900), self.buffer(3900)
                self.write(source, b"a" * (3900 - NODE_HEADER))
                self.assertEqual(self.call(27, 14, 2, 1, source, 0, 3900 - NODE_HEADER, first), (0, 0))
                self.assertEqual(self.call(29, 1, write_set, 1, first, *args), (0, 1))
                second_source, second = self.buffer(200 - NODE_HEADER), self.buffer(200)
                self.write(second_source, b"b" * (200 - NODE_HEADER))
                self.assertEqual(self.call(27, 14, 3, 1, second_source, 0, 200 - NODE_HEADER, second), (0, 0))
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertEqual(self.call(29, 1, write_set, 2, second, *args), (0, int(free)))
                if not free:
                    self.assertEqual(self.contents(write_set, size), before)
                    large_source = self.buffer(MAX_INLINE + 1)
                    large_record = self.buffer(NODE_HEADER + MAX_INLINE + 1)
                    self.write(large_source, b"x" * (MAX_INLINE + 1))
                    self.assertEqual(self.call(27, 14, 4, 1, large_source, 0,
                                               MAX_INLINE + 1, large_record), (0, 0))
                    self.assertEqual(self.call(29, 1, write_set, 3, large_record, *args), (0, 0))
                    self.assertEqual(self.contents(write_set, size), before)
                    self.assertEqual(self.call(29, 5, write_set, 1, large_record, *args), (0, 0))
                    self.assertEqual(self.contents(write_set, size), before)
                    original = self.buffer(3900)
                    self.assertEqual(self.call(29, 2, write_set, 1, root, leaf, overflow, ownership,
                                               original, 3, work), (0, 3900))
                    self.assertEqual(self.contents(original, 3900), self.contents(first, 3900))
                self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work),
                                 (0, 2 if free else 1))
                self.assertEqual(self.call(25, 2, work), (0, 0))
                self.assertEqual(self.call(29, 4, write_set, 1, root, leaf, right, overflow, ownership,
                                           scratch, 3, work), (0, 1))
                self.assertEqual(self.call(24, 33, write_set, root, leaf, overflow, ownership, 3, work),
                                 (0, 1 if free else 0))
                self.assertEqual(self.call(25, 2, work), (0, int(free)))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_edge_store_checks_ids_and_stages_mutations(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/edge-store.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate(edge=True))
        self.assertEqual(json.loads(self.node_manifests["edge-shared"].read_text())["exports"], list(range(1, 10)))
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 3), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 4), (0, 0))
        database, cache = self.open_chain("edge-store", [self.contents(routing), self.contents(leaf),
                                                        self.contents(bitmap), bytes(PAGE_SIZE)])
        _, write_set = self.call(18, 1, cache, 4)
        root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(5), self.buffer(), self.buffer(),
            self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        args = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
        scan = (root, leaf, overflow, ownership, 3, work)
        first, second = self.buffer(EDGE_SIZE), self.buffer(EDGE_SIZE)
        self.assertEqual(self.call(27, 6, 12, 0, 1, 1, -(2**63), first), (0, 0))
        self.assertEqual(self.call(27, 6, 15, 1, 2, 2, 2**63 - 1, second), (0, 0))
        self.assertEqual(self.call(30, 1, write_set, 12, first, *args), (0, 1))
        self.assertEqual(self.call(30, 1, write_set, 15, second, *args), (0, 1))
        self.assertEqual(self.call(30, 7, write_set, 12, *scan), (0, 15))
        self.assertEqual(self.call(30, 8, write_set, 14, *scan), (0, 12))
        self.assertEqual(self.call(30, 6, write_set, 12, *scan), (0, EDGE_SIZE))
        self.assertEqual(self.call(30, 9, write_set, *scan), (0, 2))
        output = self.buffer(EDGE_SIZE)
        self.assertEqual(self.call(30, 2, write_set, 12, root, leaf, overflow, ownership, output, 3, work),
                         (0, EDGE_SIZE))
        self.assertEqual(self.contents(output, EDGE_SIZE), self.contents(first, EDGE_SIZE))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(30, 1, write_set, 13, second, *args)[0], 0)
        self.assertNotEqual(self.call(30, 5, write_set, 12, second, *args)[0], 0)
        self.assertNotEqual(self.call(30, 1, write_set, 0, first, *args)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        self.assertEqual(self.call(27, 6, 12, 1, 3, 1, -3, first), (0, 0))
        self.assertEqual(self.call(30, 5, write_set, 12, first, *args), (0, 1))
        self.assertEqual(self.call(30, 2, write_set, 12, root, leaf, overflow, ownership, output, 3, work),
                         (0, EDGE_SIZE))
        self.assertEqual(self.call(27, 10, output), (0, 3))
        self.assertEqual(self.call(30, 4, write_set, 12, root, leaf, right, overflow, ownership,
                                   scratch, 3, work), (0, 1))
        self.assertEqual(self.call(30, 4, write_set, 12, root, leaf, right, overflow, ownership,
                                   scratch, 3, work), (0, 0))
        self.assertEqual(self.call(30, 3, write_set, 15, *scan), (0, 1))
        journal = self.open_journal("edge-store-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        count = self.call(18, 3, write_set)[1]
        error = commit(write_set, journal, 3001, scratch, self.buffer(count * 8),
                       self.buffer(count * PAGE_SIZE), root, leaf, overflow, ownership, 3, work,
                       value(str(self.root).encode()), value(b"edge-store"),
                       value(b"edge-store-temp"), value(b"edge-store-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "edge-store").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(30, 2, write_set, 15, root, leaf, overflow, ownership,
                                       output, 3, work), (0, EDGE_SIZE))
            self.assertEqual(self.contents(output, EDGE_SIZE), self.contents(second, EDGE_SIZE))
            self.assertEqual(self.call(30, 3, write_set, 12, *scan), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_validate_store_rejects_bad_text_and_mismatched_edge_ids(self):
        for library in (29, 30):
            with self.subTest(library=library):
                routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
                database, cache = self.open_chain(
                    f"invalid-store-{library}", [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap)])
                _, write_set = self.call(18, 1, cache, 2)
                root, leaf, overflow, ownership, work = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer())
                if library == 29:
                    source, record = self.buffer(1), self.buffer(NODE_HEADER + 1)
                    self.write(source, b"\xff")
                    self.assertEqual(self.call(27, 1, 1, 1, source, 0, 1, record), (0, 0))
                    length = NODE_HEADER + 1
                else:
                    record, length = self.buffer(EDGE_SIZE), EDGE_SIZE
                    self.assertEqual(self.call(27, 6, 9, 1, 2, 1, 0, record), (0, 0))
                self.assertEqual(self.call(24, 35, write_set, 8, record, 0, length, root, leaf, overflow,
                                           ownership, scratch, self.buffer(32 + length), 3, work), (0, 2))
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertNotEqual(self.call(library, 9, write_set, root, leaf, overflow, ownership,
                                              3, work)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                if library == 29:
                    self.write(source, b"x")
                    self.assertEqual(self.call(27, 14, 1, 1, source, 0, 1, record), (0, 0))
                else:
                    self.assertEqual(self.call(27, 6, 8, 1, 2, 1, 0, record), (0, 0))
                self.assertEqual(self.call(24, 35, write_set, 8, record, 0, length, root, leaf, overflow,
                                           ownership, scratch, self.buffer(32 + length), 3, work), (0, 2))
                self.assertEqual(self.call(library, 9, write_set, root, leaf, overflow, ownership, 3, work),
                                 (0, 1))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_validate_graph_checks_staged_endpoints_without_mutation(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/graph-validation.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_validation())
        self.assertEqual(json.loads(self.node_manifests["validation-shared"].read_text())["exports"], [1, 2])
        stores = []
        for name in ("graph-nodes", "graph-edges"):
            routing, leaf, bitmap = self.buffer(), self.buffer(), self.buffer()
            self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
            database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                      self.contents(bitmap)])
            _, write_set = self.call(18, 1, cache, 2)
            root, leaf, overflow, ownership, left, right, scratch, work, target, indexes, images = (
                self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(), self.buffer(),
                self.buffer(), self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
            stores.append((database, cache, write_set, root, leaf, overflow, ownership, left, right,
                           scratch, work, target, indexes, images))
        nodes, edges = stores

        def insertion(store):
            return (store[3], store[4], store[5], store[6], store[7], store[8], store[9],
                    3, store[10], store[11], store[12], store[13])

        def validation(store):
            return (store[2], store[3], store[4], store[5], store[6], 3, store[10])

        node_source, node = self.buffer(1), self.buffer(NODE_HEADER + 1)
        self.write(node_source, b"x")
        self.assertEqual(self.call(27, 14, 1, 1, node_source, 0, 1, node), (0, 0))
        self.assertEqual(self.call(29, 1, nodes[2], 1, node, *insertion(nodes)), (0, 1))
        edge = self.buffer(EDGE_SIZE)
        self.assertEqual(self.call(27, 6, 1, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(30, 1, edges[2], 1, edge, *insertion(edges)), (0, 1))
        self.assertEqual(self.call(27, 6, 2, 1, 2, 2, 1, edge), (0, 0))
        self.assertEqual(self.call(30, 1, edges[2], 2, edge, *insertion(edges)), (0, 1))
        work = self.buffer(EDGE_SIZE)
        args = (*validation(nodes), *validation(edges), work)
        snapshots = [self.contents(store[2], self.call(6, 11, store[2])[1]) for store in stores]
        self.assertNotEqual(self.call(31, 1, *args)[0], 0)
        for store, before in zip(stores, snapshots):
            self.assertEqual(self.contents(store[2], len(before)), before)
        self.assertEqual(self.call(29, 1, nodes[2], 2, node, *insertion(nodes)), (0, 1))
        self.assertEqual(self.call(31, 1, *args), (0, 2))
        workspace = self.buffer(34)
        self.assertEqual(self.call(31, 2, *args, workspace), (0, 2))
        self.assertNotEqual(self.call(31, 2, *args, self.buffer(33))[0], 0)
        self.assertNotEqual(self.call(31, 2, *args, work)[0], 0)
        self.assertEqual(self.call(27, 6, 2, 1, 1, 1, 1, edge), (0, 0))
        self.assertEqual(self.call(30, 5, edges[2], 2, edge, *insertion(edges)), (0, 1))
        self.assertNotEqual(self.call(31, 2, *args, workspace)[0], 0)
        self.assertEqual(self.call(27, 6, 2, 99, 2, 2, 1, edge), (0, 0))
        self.assertEqual(self.call(30, 5, edges[2], 2, edge, *insertion(edges)), (0, 1))
        self.assertNotEqual(self.call(31, 1, *args)[0], 0)
        self.assertEqual(self.call(27, 6, 2, 1, 2, 2, 1, edge), (0, 0))
        self.assertEqual(self.call(30, 5, edges[2], 2, edge, *insertion(edges)), (0, 1))
        self.assertEqual(self.call(31, 1, *args), (0, 2))
        self.assertEqual(self.call(27, 6, 2, 1, 2, 1, 1, edge), (0, 0))
        self.assertEqual(self.call(30, 5, edges[2], 2, edge, *insertion(edges)), (0, 1))
        self.assertEqual(self.call(31, 2, *args, workspace), (0, 2))
        self.assertEqual(self.call(27, 6, 3, 2, 1, 1, 2, edge), (0, 0))
        self.assertEqual(self.call(30, 1, edges[2], 3, edge, *insertion(edges)), (0, 1))
        self.assertEqual(self.call(31, 1, *args), (0, 3))
        snapshots = [self.contents(store[2], self.call(6, 11, store[2])[1]) for store in stores]
        self.assertNotEqual(self.call(31, 2, *args, workspace)[0], 0)
        for store, before in zip(stores, snapshots):
            self.assertEqual(self.contents(store[2], len(before)), before)
        self.assertEqual(self.call(27, 6, 3, 2, 1, 2, 2, edge), (0, 0))
        self.assertEqual(self.call(30, 5, edges[2], 3, edge, *insertion(edges)), (0, 1))
        self.assertEqual(self.call(31, 2, *args, workspace), (0, 3))
        self.assertNotEqual(self.call(31, 1, *validation(nodes), *validation(nodes), work)[0], 0)
        self.assertEqual(self.call(29, 4, nodes[2], 1, nodes[3], nodes[4], nodes[8], nodes[5], nodes[6],
                                   nodes[9], 3, nodes[10]), (0, 1))
        self.assertNotEqual(self.call(31, 1, *args)[0], 0)
        for database, cache, write_set, *_ in stores:
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        import_source(18, self.root / "node-write-set.sqlite")
        for name, database, dependencies in (
                ("page", "page", ()), ("journal", "journal", ("page",)), ("cache", "cache", ("page",)),
                ("records", "records", ("page",)), ("map", "map", ("records",)),
                ("routing", "routing", ("page",)), ("write-set", "node-write-set", ("cache", "journal")),
                ("overflow", "overflow", ("page",)), ("reader", "overflow-reader", ("cache", "write-set", "overflow")),
                ("envelope", "value-envelope", ("page", "reader")),
                ("writer", "value-tree-overflow-writer", ("overflow",)),
                ("bitmap", "value-tree-bitmap", ("page",)),
                ("bitmap-staging", "value-tree-bitmap-staging", ("page", "cache", "write-set", "bitmap")),
                ("value-tree", "value-tree",
                 ("page", "cache", "map", "routing", "envelope", "writer", "bitmap", "bitmap-staging")),
                ("utf8", "utf8", ()), ("graph-records", "graph-records", ("page", "utf8")),
                ("node-store", "node-store", ("map", "routing", "write-set", "envelope", "value-tree", "graph-records")),
                ("edge-store", "edge-store", ("map", "routing", "write-set", "envelope", "value-tree", "graph-records")),
                ("graph-validation", "graph-validation",
                 ("page", "write-set", "graph-records", "node-store", "edge-store")),
                ("constant-records", "constant-records", ("page", "utf8")),
                ("integer-constant-store", "integer-constant-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "constant-records")),
                ("text-constant-store", "text-constant-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "constant-records")),
                ("bytes-constant-store", "bytes-constant-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "constant-records")),
                ("constant-validation", "constant-validation",
                 ("write-set", "graph-records", "node-store", "integer-constant-store",
                  "text-constant-store", "bytes-constant-store")),
                ("metadata-records", "metadata-records", ("page",)),
                ("metadata-store", "metadata-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "metadata-records")),
                ("metadata-validation", "metadata-validation",
                 ("write-set", "node-store", "metadata-records", "metadata-store")),
                ("binding-records", "binding-records", ("page",)),
                ("export-store", "export-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "binding-records")),
                ("import-store", "import-store",
                 ("map", "routing", "write-set", "envelope", "value-tree", "binding-records")),
                ("binding-validation", "binding-validation",
                 ("write-set", "node-store", "binding-records", "export-store", "import-store")),
                ("multi-tree", "multi-tree",
                 ("page", "cache", "map", "routing", "write-set", "reader", "envelope", "bitmap")),
                ("root-directory", "root-directory", ("page",)),
                ("directory-tree", "directory-tree",
                 ("page", "cache", "map", "routing", "write-set", "bitmap", "multi-tree", "root-directory")),
                ("graph-catalog", "graph-catalog",
                 ("write-set", "graph-records", "constant-records", "metadata-records", "binding-records",
                  "directory-tree")),
                ("byte-catalog-validation", "byte-catalog-validation",
                 ("graph-records", "directory-tree", "graph-catalog")),
                ("catalog-validation", "catalog-validation",
                 ("page", "write-set", "graph-records", "metadata-records", "binding-records",
                  "root-directory", "directory-tree", "graph-catalog")),
                ("signed-edges", "signed-edges", ("write-set", "graph-records", "directory-tree")),
                ("signed-graph-validation", "signed-graph-validation",
                 ("page", "write-set", "graph-records", "root-directory", "directory-tree", "graph-catalog",
                  "catalog-validation", "signed-edges")),
                ("byte-graph-validation", "byte-graph-validation",
                 ("directory-tree", "signed-graph-validation", "byte-catalog-validation")),
                ("shared-splits", "shared-splits",
                 ("page", "map", "routing", "write-set", "envelope", "bitmap-staging", "multi-tree",
                  "root-directory", "directory-tree")),
                ("shared-overflow", "shared-overflow",
                 ("map", "routing", "write-set", "overflow", "envelope", "bitmap-staging", "multi-tree",
                  "root-directory", "directory-tree")),
                ("growing-catalog", "growing-catalog",
                 ("write-set", "graph-records", "constant-records", "metadata-records", "binding-records",
                  "graph-catalog", "signed-edges", "shared-splits", "shared-overflow")),
                ("shared-growth", "shared-growth",
                 ("page", "cache", "write-set", "bitmap", "root-directory", "directory-tree")),
                ("validated-growth", "validated-growth", ("signed-graph-validation", "shared-growth")),
                ("byte-validated-growth", "byte-validated-growth", ("byte-graph-validation", "shared-growth")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{database}.sqlite", f"{name}-node-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())

