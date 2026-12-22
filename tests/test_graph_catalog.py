import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_binding_records import EXPORT_SIZE, IMPORT_SIZE
from scripts.generate_constant_records import INTEGER_SIZE, TEXT_HEADER
from scripts.generate_graph_catalog import build as generate
from scripts.generate_graph_records import EDGE_SIZE, NODE_HEADER
from scripts.generate_metadata_records import SIZE as METADATA_SIZE
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_io import Value, value
import tests.test_multi_tree as multi
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class GraphCatalogTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = multi.MultiTreeTests.open_chain
    close_chain = multi.MultiTreeTests.close_chain
    open_journal = multi.MultiTreeTests.open_journal

    @classmethod
    def setUpClass(cls):
        multi.MultiTreeTests.setUpClass.__func__(cls)
        for library, name in ((27, "graph-records"), (28, "utf8"), (32, "constant-records"),
                              (36, "metadata-records"), (39, "binding-records"), (46, "graph-catalog")):
            import_source(library, cls.root / f"{name}.sqlite")
        for linkage in ("static", "shared"):
            page = cls.all_manifests[linkage]["page"]
            _, _, _, utf8 = build_library(
                cls.root / "utf8.sqlite", f"catalog-utf8-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage)
            manifests = {}
            for library, name in ((27, "graph-records"), (32, "constant-records"),
                                  (36, "metadata-records"), (39, "binding-records")):
                dependencies = [page, utf8] if library in (27, 32) else [page]
                _, _, artifact, manifest = build_library(
                    cls.root / f"{name}.sqlite", f"catalog-{name}-{linkage}",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                    libraries=dependencies)
                manifests[library] = manifest
                if linkage == "shared":
                    cls.loaded[library] = ctypes.CDLL(str(artifact))
            _, _, artifact, _ = build_library(
                cls.root / "graph-catalog.sqlite", f"graph-catalog-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], *manifests.values(), cls.directory_tree_manifests[linkage]])
            if linkage == "shared":
                cls.loaded[46] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_code_table_records_share_one_staged_database(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/graph-catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 15), (0, 0))
        pages = [None] * 16
        pages[1] = self.contents(bitmap)
        for table in range(1, 8):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("graph-catalog", pages)
        _, write_set = self.call(18, 1, cache, 7)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(56), self.buffer(), self.buffer(), self.buffer(), self.buffer(17), self.buffer())
        source_buffer = self.buffer(1)
        self.write(source_buffer, b"x")
        records = [self.buffer(size) for size in (METADATA_SIZE, NODE_HEADER + 1, EDGE_SIZE, INTEGER_SIZE,
                                                   TEXT_HEADER + 1, EXPORT_SIZE, IMPORT_SIZE)]
        self.assertEqual(self.call(36, 1, 1, 1, 1, 7, 0, 0, records[0]), (0, 0))
        self.assertEqual(self.call(27, 14, 15, 1, source_buffer, 0, 1, records[1]), (0, 0))
        self.assertEqual(self.call(27, 6, 1, 0, 1, 1, 0, records[2]), (0, 0))
        self.assertEqual(self.call(32, 1, -1, records[3]), (0, 0))
        self.assertEqual(self.call(32, 3, source_buffer, 0, 1, records[4]), (0, 0))
        self.assertEqual(self.call(39, 1, 1, 0, records[5]), (0, 0))
        self.assertEqual(self.call(39, 5, 1, 2, 1, 7, records[6]), (0, 0))
        for table, record in enumerate(records, 1):
            self.assertEqual(self.call(46, 1, write_set, directory, roots, table, 1, record,
                                       root, leaf, overflow, ownership, work, scratch), (0, 2 * table + 2))
        self.assertEqual(self.call(45, 1, write_set, directory, roots, root, leaf, overflow, ownership, work), (0, 7))
        for table, record in enumerate(records, 1):
            query = (write_set, directory, roots, table, 1, root, leaf, overflow, ownership, work)
            self.assertEqual(self.call(46, 3, *query), (0, 1))
            self.assertEqual(self.call(46, 5, write_set, directory, roots, table, 0,
                                       root, leaf, overflow, ownership, work), (0, 1))
            self.assertEqual(self.call(46, 6, *query), (0, 1))
            size = self.call(6, 11, record)[1]
            output = self.buffer(size)
            self.assertEqual(self.call(46, 2, write_set, directory, roots, table, 1, output,
                                       root, leaf, overflow, ownership, work), (0, size))
            self.assertEqual(self.contents(output, size), self.contents(record, size))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(46, 1, write_set, directory, roots, 3, 2, records[2],
                                      root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertNotEqual(self.call(46, 1, write_set, directory, roots, 1, 2, records[0],
                                      root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertNotEqual(self.call(46, 1, write_set, directory, roots, 4, 2, records[4],
                                      root, leaf, overflow, ownership, work, scratch)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        journal = self.open_journal("graph-catalog-temp")
        commit = self.loaded[45].gubid_lib_45_fn_4
        commit.argtypes = [ctypes.c_int64] * 13 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(write_set, journal, 4601, scratch, self.buffer(56), self.buffer(7 * PAGE_SIZE),
                       directory, roots, root, leaf, overflow, ownership, work,
                       value(str(self.root).encode()), value(b"graph-catalog"),
                       value(b"graph-catalog-temp"), value(b"graph-catalog-journal"), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.assertEqual(result.value, 7)
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "graph-catalog").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 7)
            for table, record in enumerate(records, 1):
                size = self.call(6, 11, record)[1]
                output = self.buffer(size)
                self.assertEqual(self.call(46, 2, write_set, directory, roots, table, 1, output,
                                           root, leaf, overflow, ownership, work), (0, size))
                self.assertEqual(self.contents(output, size), self.contents(record, size))
            self.assertEqual(self.call(46, 4, write_set, directory, roots, 4, 1,
                                       root, leaf, overflow, ownership, work), (0, 10))
            self.assertEqual(self.call(46, 3, write_set, directory, roots, 4, 1,
                                       root, leaf, overflow, ownership, work), (0, 0))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)
