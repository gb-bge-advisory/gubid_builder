import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from gubid.spec import NodeKind as K
from scripts.generate_binding_records import EXPORT_SIZE, IMPORT_SIZE
from scripts.generate_byte_catalog_validation import build as generate_byte_validation
from scripts.generate_catalog_validation import build as generate_validation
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
                              (36, "metadata-records"), (39, "binding-records"), (46, "graph-catalog"),
                              (47, "catalog-validation"), (56, "byte-catalog-validation")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.graph_manifests = {}
        cls.catalog_manifests = {}
        cls.validation_manifests = {}
        cls.byte_validation_manifests = {}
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
            cls.graph_manifests[linkage] = manifests
            _, _, artifact, catalog = build_library(
                cls.root / "graph-catalog.sqlite", f"graph-catalog-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], *manifests.values(), cls.directory_tree_manifests[linkage]])
            cls.catalog_manifests[linkage] = catalog
            _, _, validation_artifact, validation = build_library(
                cls.root / "catalog-validation.sqlite", f"catalog-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[page, cls.write_manifests[linkage], manifests[27], manifests[36], manifests[39],
                           cls.root_directory_manifests[linkage], cls.directory_tree_manifests[linkage], catalog])
            _, _, byte_validation_artifact, byte_validation = build_library(
                cls.root / "byte-catalog-validation.sqlite", f"byte-catalog-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests[27], cls.directory_tree_manifests[linkage], catalog])
            cls.byte_validation_manifests[linkage] = byte_validation
            cls.validation_manifests[linkage] = validation
            if linkage == "shared":
                cls.loaded[46] = ctypes.CDLL(str(artifact))
                cls.loaded[47] = ctypes.CDLL(str(validation_artifact))
                cls.loaded[56] = ctypes.CDLL(str(byte_validation_artifact))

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

    def test_byte_table_checked_access_is_not_full_graph_validation(self):
        source_document = json.loads((base.ROOT / "gubid/data/stdlib/byte-catalog-validation.json")
                                     .read_text(encoding="utf-8"))
        self.assertEqual(source_document, generate_byte_validation())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 17), (0, 0))
        pages = [None] * 18
        pages[1] = self.contents(bitmap)
        for index, table in enumerate((*range(1, 8), 10)):
            root_id, leaf_id = 2 * index + 3, 2 * index + 4
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("byte-table-access", pages)
        _, write_set = self.call(18, 1, cache, 8)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(64), self.buffer(), self.buffer(), self.buffer(), self.buffer(19), self.buffer())
        common = (write_set, directory, roots)
        buffers = (root, leaf, overflow, ownership, work)
        metadata, source, record = self.buffer(METADATA_SIZE), self.buffer(2), self.buffer(TEXT_HEADER + 2)
        self.write(source, b"\x00\xff")
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        self.assertNotEqual(self.call(46, 1, *common, 1, 1, metadata, *buffers, scratch)[1], 0)
        self.assertEqual(self.call(56, 1, *common, *buffers), (0, 0))
        self.assertEqual(self.call(32, 7, source, 0, 2, record), (0, 0))
        self.assertNotEqual(self.call(46, 1, *common, 10, 4, record, *buffers, scratch)[1], 0)
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(56, 1, *common, *buffers)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.write(source, b"ok")
        node = self.buffer(NODE_HEADER + 2)
        self.assertEqual(self.call(27, 14, K.TEXT_CONSTANT, 1, source, 0, 2, node), (0, 0))
        self.assertNotEqual(self.call(46, 1, *common, 2, 4, node, *buffers, scratch)[1], 0)
        self.assertNotEqual(self.call(56, 1, *common, *buffers)[0], 0)
        self.assertEqual(self.call(27, 14, K.BYTES_CONSTANT, 1, source, 0, 2, node), (0, 0))
        self.assertNotEqual(self.call(46, 1, *common, 2, 4, node, *buffers, scratch)[1], 0)
        self.assertEqual(self.call(56, 1, *common, *buffers), (0, 1))
        self.assertNotEqual(self.call(45, 2, *common, 10, 4, metadata, 0, METADATA_SIZE,
                                      *buffers, scratch)[1], 0)
        self.assertNotEqual(self.call(56, 1, *common, *buffers)[0], 0)
        self.assertNotEqual(self.call(46, 1, *common, 10, 4, record, *buffers, scratch)[1], 0)
        self.assertEqual(self.call(56, 1, *common, *buffers), (0, 1))
        output = self.buffer(TEXT_HEADER + 2)
        self.assertEqual(self.call(46, 2, *common, 10, 4, output, *buffers), (0, TEXT_HEADER + 2))
        self.assertEqual(self.contents(output, TEXT_HEADER + 2), self.contents(record, TEXT_HEADER + 2))
        self.assertEqual(self.call(46, 3, *common, 10, 4, *buffers), (0, 1))
        self.assertEqual(self.call(46, 5, *common, 10, 0, *buffers), (0, 4))
        self.assertEqual(self.call(46, 6, *common, 10, 4, *buffers), (0, 4))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(self.call(46, 1, *common, 10, 5, metadata, *buffers, scratch)[0], 0)
        for table in (0, 8, 9, 11):
            self.assertNotEqual(self.call(46, 5, *common, table, 0, *buffers)[0], 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual(self.call(47, 4, *common, *buffers), (0, 2))
        self.assertNotEqual(self.call(47, 1, *common, *buffers)[0], 0)
        self.assertNotEqual(self.call(46, 4, *common, 10, 4, *buffers)[1], 0)
        self.assertEqual(self.call(46, 3, *common, 10, 4, *buffers), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_shared_catalog_integrity_and_references(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/catalog-validation.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_validation())
        directory, bitmap, root, leaf, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(44, 1, directory, 2), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 15), (0, 0))
        pages = [None] * 16
        pages[0], pages[1] = None, self.contents(bitmap)
        for table in range(1, 8):
            root_id, leaf_id = 2 * table + 1, 2 * table + 2
            self.assertEqual(self.call(44, 3, directory, table, root_id), (0, 0))
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            pages[root_id - 1], pages[leaf_id - 1] = self.contents(root), self.contents(leaf)
        pages[0] = self.contents(directory)
        database, cache = self.open_chain("catalog-validation", pages)
        _, write_set = self.call(18, 1, cache, 7)
        roots, root, leaf, overflow, ownership, work = (
            self.buffer(56), self.buffer(), self.buffer(), self.buffer(), self.buffer(17), self.buffer())
        common = (write_set, directory, roots)
        work_buffers = (root, leaf, overflow, ownership, work)

        def put(table, key, record):
            self.assertEqual(self.call(46, 1, *common, table, key, record, *work_buffers, scratch)[0], 0)

        def delete(table, key):
            self.assertNotEqual(self.call(46, 4, *common, table, key, *work_buffers)[1], 0)

        def check(valid, expected=None):
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            error, count = self.call(47, 1, *common, *work_buffers)
            self.assertEqual(error == 0, valid)
            if expected is not None:
                self.assertEqual(count, expected)
            self.assertEqual(self.contents(write_set, len(before)), before)

        check(False)
        text = self.buffer(1)
        self.write(text, b"x")
        metadata, node, edge, integer, string, export, binding = (
            self.buffer(size) for size in (METADATA_SIZE, NODE_HEADER + 1, EDGE_SIZE, INTEGER_SIZE,
                                            TEXT_HEADER + 1, EXPORT_SIZE, IMPORT_SIZE))
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        put(1, 1, metadata)
        self.assertEqual(self.call(47, 2, *common, *work_buffers, self.buffer(0)), (0, 1))
        self.assertEqual(self.call(36, 1, 1, 3, 0, 0, 0, 0, metadata), (0, 0))
        put(1, 1, metadata)
        for key, kind in ((1, K.INTEGER_CONSTANT), (2, K.TEXT_CONSTANT), (3, 1)):
            self.assertEqual(self.call(27, 14, kind, 1, text, 0, 1, node), (0, 0))
            put(2, key, node)
        self.assertEqual(self.call(27, 6, 1, 3, 1, 1, 0, edge), (0, 0))
        put(3, 1, edge)
        self.assertEqual(self.call(32, 1, -1, integer), (0, 0))
        put(4, 1, integer)
        self.assertEqual(self.call(32, 3, text, 0, 1, string), (0, 0))
        put(5, 2, string)
        self.assertEqual(self.call(39, 1, 1, -7, export), (0, 0))
        put(6, 3, export)
        self.assertEqual(self.call(39, 5, 1, 2, 1, 7, binding), (0, 0))
        put(7, 3, binding)
        check(True, 9)

        delete(2, 3)
        check(False)
        self.assertEqual(self.call(27, 14, 1, 1, text, 0, 1, node), (0, 0))
        put(2, 3, node)
        put(4, 2, integer)
        check(False)
        delete(4, 2)
        put(6, 1, export)
        check(False)
        self.assertEqual(self.call(39, 1, 0, 0, export), (0, 0))
        put(6, 1, export)
        check(True, 10)
        self.assertEqual(self.call(36, 1, 1, 99, 0, 0, 0, 0, metadata), (0, 0))
        put(1, 1, metadata)
        check(False)
        self.assertEqual(self.call(36, 1, 1, 3, 0, 0, 0, 0, metadata), (0, 0))
        put(1, 1, metadata)
        self.assertEqual(self.call(27, 6, 1, 3, 99, 1, 0, edge), (0, 0))
        put(3, 1, edge)
        check(False)
        self.assertEqual(self.call(27, 6, 1, 3, 1, 1, 0, edge), (0, 0))
        put(3, 1, edge)
        self.assertEqual(self.call(27, 6, 1, 99, 1, 1, 0, edge), (0, 0))
        put(3, 1, edge)
        check(False)
        self.assertEqual(self.call(27, 6, 1, 0, 1, 1, 0, edge), (0, 0))
        put(3, 1, edge)
        check(True, 10)
        put(7, 99, binding)
        check(False)
        delete(7, 99)
        put(6, 99, export)
        check(False)
        delete(6, 99)
        self.assertEqual(self.call(36, 1, 0, 0, 0, 0, 0, 0, metadata), (0, 0))
        put(1, 1, metadata)
        check(True, 10)
        self.write(integer, b"bad")
        self.assertEqual(self.call(45, 2, *common, 4, 1, integer, 0, INTEGER_SIZE,
                                   *work_buffers, scratch)[0], 0)
        check(False)
        self.assertEqual(self.call(32, 1, -1, integer), (0, 0))
        put(4, 1, integer)
        check(True, 10)
        workspace = self.buffer(3 * 17)

        def check_cycles(valid, expected=None, buffer=workspace):
            before = self.contents(write_set, self.call(6, 11, write_set)[1])
            error, count = self.call(47, 2, *common, *work_buffers, buffer)
            self.assertEqual(error == 0, valid)
            if expected is not None:
                self.assertEqual(count, expected)
            self.assertEqual(self.contents(write_set, len(before)), before)

        check_cycles(True, 10)
        check_cycles(False, buffer=self.buffer(50))
        check_cycles(False, buffer=root)
        for edge_id, source, target in ((2, 1, 2), (3, 2, 3)):
            self.assertEqual(self.call(27, 6, edge_id, source, target, 1, 0, edge), (0, 0))
            put(3, edge_id, edge)
        check_cycles(True, 12)
        self.assertEqual(self.call(27, 6, 4, 3, 1, 1, 0, edge), (0, 0))
        put(3, 4, edge)
        check(True, 13)
        check_cycles(False)
        journal = self.open_journal("catalog-validation-temp")
        indexes, images = self.buffer(56), self.buffer(7 * PAGE_SIZE)
        commit = self.loaded[47].gubid_lib_47_fn_3
        commit.argtypes = [ctypes.c_int64] * 14 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        parameters = (write_set, journal, 4701, scratch, indexes, images, directory, roots,
                      root, leaf, overflow, ownership, work, workspace,
                      value(str(self.root).encode()), value(b"catalog-validation"),
                      value(b"catalog-validation-temp"), value(b"catalog-validation-journal"))
        before = self.contents(write_set, self.call(6, 11, write_set)[1])
        self.assertNotEqual(commit(*parameters, ctypes.byref(result)), 0)
        self.assertEqual(self.contents(write_set, len(before)), before)
        self.assertEqual((self.root / "catalog-validation-temp").stat().st_size, 0)
        self.assertFalse((self.root / "catalog-validation-journal").exists())
        self.assertEqual(self.call(27, 6, 4, 3, 1, 2, 0, edge), (0, 0))
        put(3, 4, edge)
        check_cycles(True, 13)
        self.assertEqual(self.call(27, 6, 4, 3, 3, 1, 0, edge), (0, 0))
        put(3, 4, edge)
        check_cycles(False)
        self.assertEqual(self.call(27, 6, 4, 1, 2, 1, 0, edge), (0, 0))
        put(3, 4, edge)
        check_cycles(True, 13)
        delete(3, 4)
        check_cycles(True, 12)
        aliased_parameters = parameters[:13] + (indexes,) + parameters[14:]
        self.assertNotEqual(commit(*aliased_parameters, ctypes.byref(result)), 0)
        error = commit(*parameters, ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        if not error:
            self.assertEqual(result.value, 7)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.close_chain(database, cache)
        if not error:
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "catalog-validation").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
            _, write_set = self.call(18, 1, cache, 7)
            self.assertEqual(self.call(47, 2, write_set, directory, roots, *work_buffers, workspace), (0, 12))
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
