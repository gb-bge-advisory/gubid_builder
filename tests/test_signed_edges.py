import bisect
import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_graph_records import EDGE_SIZE, NODE_HEADER
from scripts.generate_metadata_records import SIZE as METADATA_SIZE
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_signed_graph_validation import build as generate_validation
from scripts.generate_signed_edges import MIN_ID, build as generate
import tests.test_graph_catalog as catalog
import tests.test_two_level as base
from tests.test_page_io import Value, value


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class SignedEdgesTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = catalog.GraphCatalogTests.open_chain
    close_chain = catalog.GraphCatalogTests.close_chain
    open_journal = catalog.GraphCatalogTests.open_journal

    @classmethod
    def setUpClass(cls):
        catalog.GraphCatalogTests.setUpClass.__func__(cls)
        import_source(48, cls.root / "signed-edges.sqlite")
        import_source(49, cls.root / "signed-graph-validation.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            graph = cls.graph_manifests[linkage][27]
            _, _, artifact, signed = build_library(
                cls.root / "signed-edges.sqlite", f"signed-edges-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], graph,
                           cls.directory_tree_manifests[linkage]])
            _, _, validation_artifact, _ = build_library(
                cls.root / "signed-graph-validation.sqlite", f"signed-graph-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], cls.write_manifests[linkage], graph,
                           cls.root_directory_manifests[linkage], cls.directory_tree_manifests[linkage],
                           cls.catalog_manifests[linkage], cls.validation_manifests[linkage], signed])
            if linkage == "shared":
                cls.loaded[48] = ctypes.CDLL(str(artifact))
                cls.loaded[49] = ctypes.CDLL(str(validation_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_signed_edges_and_ordered_scans(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/signed-edges.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 19), (0, 0))
        pages = [None] * 20
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("signed-edges", pages)
        _, write_set = self.call(18, 1, cache, 3)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(21), self.buffer())
        common = (write_set, directory, roots)
        work_buffers = (root, leaf, overflow, ownership, work)
        record, output = self.buffer(EDGE_SIZE), self.buffer(EDGE_SIZE)
        ids = [MIN_ID, MIN_ID + 1, -42, -2, -1, 0, 1, 2, 43, 2**63 - 1]
        for edge_id in reversed(ids):
            self.assertEqual(self.call(27, 6, edge_id, 0, 1, 1, 0, record), (0, 0))
            self.assertEqual(self.call(48, 1, *common, edge_id, record, *work_buffers, scratch)[0], 0)
        for edge_id in ids:
            self.assertEqual(self.call(48, 3, *common, edge_id, *work_buffers), (0, 1))
            self.assertEqual(self.call(48, 2, *common, edge_id, output, *work_buffers), (0, EDGE_SIZE))
            self.assertEqual(self.call(27, 8, output), (0, edge_id))
        bounds = [MIN_ID, MIN_ID + 1, MIN_ID + 2, -43, -42, -3, -2, -1, 0, 1, 3, 43, 44, 2**63 - 1]
        def verify_scans():
            before = self.contents(output, EDGE_SIZE)
            self.assertEqual(self.call(48, 7, *common, 0, output, *work_buffers), (0, int(bool(ids))))
            if ids:
                self.assertEqual(self.call(27, 8, output), (0, ids[0]))
            else:
                self.assertEqual(self.contents(output, EDGE_SIZE), before)
            for bound in bounds:
                for operation, index in ((5, bisect.bisect_right(ids, bound)),
                                         (6, bisect.bisect_right(ids, bound) - 1)):
                    expected = ids[index] if 0 <= index < len(ids) else None
                    before = self.contents(output, EDGE_SIZE)
                    self.assertEqual(self.call(48, operation, *common, bound, output, *work_buffers),
                                     (0, int(expected is not None)))
                    if expected is None:
                        self.assertEqual(self.contents(output, EDGE_SIZE), before)
                    else:
                        self.assertEqual(self.call(27, 8, output), (0, expected))

        verify_scans()
        self.assertNotEqual(self.call(48, 1, *common, 2, record, *work_buffers, scratch)[0], 0)
        for edge_id in (MIN_ID, 0, -1, 2**63 - 1):
            self.assertNotEqual(self.call(48, 4, *common, edge_id, *work_buffers)[1], 0)
            ids.remove(edge_id)
        verify_scans()
        for edge_id in ids[:]:
            self.assertNotEqual(self.call(48, 4, *common, edge_id, *work_buffers)[1], 0)
            ids.remove(edge_id)
            verify_scans()
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_signed_graph_validation_and_commit(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/signed-graph-validation.json").read_text(
            encoding="utf-8"))
        self.assertEqual(source, generate_validation())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 19), (0, 0))
        pages = [None] * 20
        pages[1] = self.contents(bitmap)
        for table in range(1, 10):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("signed-graph", pages)
        _, write_set = self.call(18, 1, cache, 9)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(72), self.buffer(), self.buffer(), self.buffer(), self.buffer(21), self.buffer())
        common, work_buffers = (write_set, directory, roots), (root, leaf, overflow, ownership, work)
        metadata, text, node, edge = (
            self.buffer(size) for size in (METADATA_SIZE, 1, NODE_HEADER + 1, EDGE_SIZE))
        self.write(text, b"x")
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertEqual(self.call(46, 1, *common, 1, 1, metadata, *work_buffers, scratch)[0], 0)
        self.assertEqual(self.call(49, 1, *common, *work_buffers, self.buffer(0)), (0, 1))
        for node_id in (1, 2, 3):
            self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1, node), (0, 0))
            self.assertEqual(self.call(46, 1, *common, 2, node_id, node, *work_buffers, scratch)[0], 0)

        def put_edge(edge_id, source, target, kind=1):
            self.assertEqual(self.call(27, 6, edge_id, source, target, kind, 0, edge), (0, 0))
            self.assertEqual(self.call(48, 1, *common, edge_id, edge, *work_buffers, scratch)[0], 0)

        for edge_id, source, target in ((MIN_ID, 1, 2), (0, 2, 3), (5, 0, 1)):
            put_edge(edge_id, source, target)
        workspace = self.buffer(51)
        self.assertNotEqual(self.call(47, 1, *common, *work_buffers)[0], 0)
        self.assertNotEqual(self.call(47, 2, *common, *work_buffers, workspace)[0], 0)

        def check(valid, expected=None):
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            error, count = self.call(49, 1, *common, *work_buffers, workspace)
            self.assertEqual(error == 0, valid)
            if expected is not None:
                self.assertEqual(count, expected)
            self.assertEqual(self.contents(write_set, len(before)), before)

        check(True, 7)
        put_edge(-1, 3, 1)
        check(False)
        journal = self.open_journal("signed-graph-temp")
        commit = self.loaded[49].gubid_lib_49_fn_2
        commit.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 4901, scratch, self.buffer(40), self.buffer(5 * PAGE_SIZE),
                      directory, roots, root, leaf, overflow, ownership, work, workspace,
                      value(str(self.root).encode()), value(b"signed-graph"),
                      value(b"signed-graph-temp"), value(b"signed-graph-journal"))
        base_commit = self.loaded[47].gubid_lib_47_fn_3
        base_commit.argtypes = commit.argtypes
        base_commit.restype = ctypes.c_int64
        self.assertNotEqual(base_commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual((self.root / "signed-graph-temp").stat().st_size, 0)
        self.assertNotEqual(commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual((self.root / "signed-graph-temp").stat().st_size, 0)
        self.assertFalse((self.root / "signed-graph-journal").exists())
        put_edge(-1, 3, 1, 2)
        check(True, 8)
        put_edge(-1, 3, 99, 2)
        check(False)
        put_edge(-1, 3, 1, 2)
        self.assertEqual(self.call(27, 6, -2, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(45, 2, *common, 8, 1, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        put_edge(-1, 3, 1, 2)
        self.assertEqual(self.call(45, 2, *common, 9, 3, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        self.assertNotEqual(self.call(45, 3, *common, 9, 3, *work_buffers)[1], 0)
        self.assertEqual(self.call(27, 6, 0, 0, 1, 1, 0, edge), (0, 0))
        self.assertEqual(self.call(45, 2, *common, 9, 1, edge, 0, EDGE_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        put_edge(MIN_ID, 1, 2)
        check(True, 8)
        error = commit(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 5)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "signed-graph").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 9)
            self.assertEqual(self.call(49, 1, write_set, directory, roots, *work_buffers, workspace), (0, 8))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
