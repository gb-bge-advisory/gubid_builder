import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.spec import NodeKind
from gubid.stdlib import import_source
from scripts.generate_binding_records import EXPORT_SIZE, IMPORT_SIZE
from scripts.generate_binding_validation import build as generate_binding_validation
from scripts.generate_constant_validation import build as generate_validation
from scripts.generate_constant_records import INTEGER_SIZE, TEXT_HEADER
from scripts.generate_graph_records import NODE_HEADER
from scripts.generate_metadata_records import SIZE as METADATA_SIZE
from scripts.generate_metadata_validation import build as generate_metadata_validation
from scripts.generate_node_store import MAX_INLINE, build
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_io import Value, value
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
import tests.test_two_level as base
import tests.test_value_tree as tree


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class ConstantStoreTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    read_locked = base.TwoLevelTests.read_locked
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        tree.ValueTreeTests.setUpClass.__func__(cls)
        for library, name in ((27, "graph-records"), (28, "utf8"), (29, "node-store"), (32, "constant-records"),
                              (33, "integer-constant-store"), (34, "text-constant-store"),
                              (55, "bytes-constant-store"),
                              (35, "constant-validation"), (36, "metadata-records"), (37, "metadata-store"),
                              (38, "metadata-validation"), (39, "binding-records"),
                              (40, "export-store"), (41, "import-store"), (42, "binding-validation")):
            import_source(library, cls.root / f"{name}.sqlite")
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, _, utf8 = build_library(
                cls.root / "utf8.sqlite", f"constant-store-utf8-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, records_artifact, records = build_library(
                cls.root / "constant-records.sqlite", f"constant-store-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], utf8])
            _, _, graph_artifact, graph_records = build_library(
                cls.root / "graph-records.sqlite", f"constant-validation-graph-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"], utf8])
            _, _, metadata_artifact, metadata_records = build_library(
                cls.root / "metadata-records.sqlite", f"metadata-store-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            _, _, binding_artifact, binding_records = build_library(
                cls.root / "binding-records.sqlite", f"binding-store-records-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["page"]])
            stores = {}
            for library, name, codec in ((29, "node-store", graph_records), (33, "integer-constant-store", records),
                                         (34, "text-constant-store", records), (55, "bytes-constant-store", records),
                                         (37, "metadata-store", metadata_records),
                                         (40, "export-store", binding_records), (41, "import-store", binding_records)):
                _, _, artifact, store = build_library(
                    cls.root / f"{name}.sqlite", f"{name}-{linkage}", cc=base.CC, ar=base.AR,
                    output_root=cls.root / "build", linkage=linkage,
                    libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                               cls.envelope_manifests[linkage], cls.value_tree_manifests[linkage], codec])
                stores[library] = store
                if linkage == "shared":
                    cls.loaded[library] = ctypes.CDLL(str(artifact))
            _, _, validation_artifact, _ = build_library(
                cls.root / "constant-validation.sqlite", f"constant-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], graph_records, stores[29], stores[33], stores[34],
                           stores[55]])
            _, _, metadata_validation_artifact, _ = build_library(
                cls.root / "metadata-validation.sqlite", f"metadata-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], stores[29], metadata_records, stores[37]])
            _, _, binding_validation_artifact, _ = build_library(
                cls.root / "binding-validation.sqlite", f"binding-validation-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], stores[29], binding_records, stores[40], stores[41]])
            if linkage == "shared":
                cls.loaded[27] = ctypes.CDLL(str(graph_artifact))
                cls.loaded[32] = ctypes.CDLL(str(records_artifact))
                cls.loaded[35] = ctypes.CDLL(str(validation_artifact))
                cls.loaded[36] = ctypes.CDLL(str(metadata_artifact))
                cls.loaded[38] = ctypes.CDLL(str(metadata_validation_artifact))
                cls.loaded[39] = ctypes.CDLL(str(binding_artifact))
                cls.loaded[42] = ctypes.CDLL(str(binding_validation_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def reopen_after_failed_commit(self, database, cache, name, journal_name, scratch):
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.close_chain(database, cache)
        recover = self.loaded[10].gubid_lib_10_fn_13
        recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                            ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        handle = ctypes.c_int64()
        self.assertEqual(recover(value(str(self.root / name).encode()), scratch, 123,
                                 value(str(self.root).encode()), value(name.encode()),
                                 value(journal_name.encode()), ctypes.byref(handle)), 0)
        error, cache = self.call(11, 1, handle.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        return handle.value, cache

    def test_typed_stores_validate_and_stage_records(self):
        for library, kind in ((33, "integer"), (34, "text"), (55, "bytes")):
            with self.subTest(kind=kind):
                source = json.loads((base.ROOT / f"gubid/data/stdlib/{kind}-constant-store.json")
                                    .read_text(encoding="utf-8"))
                self.assertEqual(source, build(constant=kind))
                routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, 8), (0, 0))
                for page_id in range(4, 10):
                    self.assertEqual(self.call(25, 4, bitmap, page_id), (0, 0))
                database, cache = self.open_chain(
                    f"{kind}-constant-store",
                    [self.contents(routing), self.contents(leaf), self.contents(bitmap)] + [bytes(PAGE_SIZE)] * 6)
                new_error, write_set = self.call(18, 1, cache, 6)
                self.assertEqual(new_error, 0)
                root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(10), self.buffer(), self.buffer(),
                    self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
                insert = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
                common = (root, leaf, overflow, ownership, 3, work)
                if kind == "integer":
                    record, replacement = self.buffer(INTEGER_SIZE), self.buffer(INTEGER_SIZE)
                    self.assertEqual(self.call(32, 1, -(2**63), record), (0, 0))
                    self.assertEqual(self.call(32, 1, 2**63 - 1, replacement), (0, 0))
                else:
                    text = (b"\xff" if kind == "bytes" else b"x") * (MAX_INLINE + 1)
                    input_buffer = self.buffer(len(text))
                    self.write(input_buffer, text)
                    record, replacement = self.buffer(TEXT_HEADER), self.buffer(TEXT_HEADER + len(text))
                    codec = 7 if kind == "bytes" else 3
                    self.assertEqual(self.call(32, codec, input_buffer, 0, 0, record), (0, 0))
                    self.assertEqual(self.call(32, codec, input_buffer, 0, len(text), replacement), (0, 0))
                self.assertEqual(self.call(library, 1, write_set, 1, record, *insert), (0, 1))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 1))
                self.assertEqual(self.call(library, 5, write_set, 1, replacement, *insert), (0, 1))
                length = self.call(6, 11, replacement)[1]
                result = self.buffer(length)
                self.assertEqual(self.call(library, 2, write_set, 1, root, leaf, overflow, ownership,
                                           result, 3, work), (0, length))
                self.assertEqual(self.contents(result, length), self.contents(replacement, length))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 1))
                size = self.call(6, 11, write_set)[1]
                before = self.contents(write_set, size)
                self.assertNotEqual(self.call(library, 1, write_set, 1, record, *insert)[0], 0)
                self.assertNotEqual(self.call(library, 1, write_set, 0, record, *insert)[0], 0)
                self.assertNotEqual(self.call(library, 1, write_set, 2, self.buffer(INTEGER_SIZE), *insert)[0], 0)
                self.assertNotEqual(self.call(library, 5, write_set, 1, self.buffer(INTEGER_SIZE), *insert)[0], 0)
                self.assertEqual(self.contents(write_set, size), before)
                original = self.read_locked(database) if os.name == "nt" else None
                journal = self.open_journal(f"{kind}-constant-temp")
                commit = self.loaded[24].gubid_lib_24_fn_34
                commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                count = self.call(18, 3, write_set)[1]
                outcome = ctypes.c_int64(-1)
                name = f"{kind}-constant-store"
                error = commit(write_set, journal, 3300 + library, scratch, self.buffer(count * 8),
                               self.buffer(count * PAGE_SIZE), root, leaf, overflow, ownership, 3, work,
                               value(str(self.root).encode()), value(name.encode()),
                               value(f"{kind}-constant-temp".encode()),
                               value(f"{kind}-constant-journal".encode()), ctypes.byref(outcome))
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
                    self.assertEqual(self.call(library, 2, write_set, 1, root, leaf, overflow, ownership,
                                               result, 3, work), (0, length))
                    self.assertEqual(self.contents(result, length), self.contents(replacement, length))
                else:
                    self.assertEqual(self.read_locked(database), original)
                    self.assertFalse((self.root / f"{kind}-constant-journal").exists())
                    database, cache = self.reopen_after_failed_commit(
                        database, cache, name, f"{kind}-constant-journal", scratch)
                    error, write_set = self.call(18, 1, cache, 6)
                    self.assertEqual(error, 0)
                    self.assertEqual(self.call(library, 1, write_set, 1, record, *insert), (0, 1))
                self.assertEqual(self.call(library, 4, write_set, 1, root, leaf, right, overflow, ownership,
                                           scratch, 3, work), (0, 1))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 0))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_failed_publication_requires_recovered_cache_before_restaging(self):
        name, published = "failed-typed-store", "failed-typed-store-journal"
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
        database, cache = self.open_chain(name, [self.contents(routing), self.contents(leaf),
                                                  self.contents(bitmap)])
        original = self.read_locked(database)
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(), self.buffer(),
            self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        insert = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
        record = self.buffer(METADATA_SIZE)
        self.assertEqual(self.call(36, 1, 1, 12, 1, 7, 0, 0, record), (0, 0))
        self.assertEqual(self.call(37, 1, write_set, 1, record, *insert), (0, 1))
        conflict = self.root / published
        conflict.write_bytes(b"existing")
        journal = self.open_journal("failed-typed-store-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        count = self.call(18, 3, write_set)[1]
        outcome = ctypes.c_int64(-1)
        self.assertNotEqual(commit(
            write_set, journal, 3702, scratch, self.buffer(count * 8), self.buffer(count * PAGE_SIZE),
            root, leaf, overflow, ownership, 3, work, value(str(self.root).encode()), value(name.encode()),
            value(b"failed-typed-store-temp"), value(published.encode()), ctypes.byref(outcome)), 0)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(conflict.read_bytes(), b"existing")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        conflict.unlink()
        database, cache = self.reopen_after_failed_commit(database, cache, name, published, scratch)
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(37, 1, write_set, 1, record, *insert), (0, 1))
        output = self.buffer(METADATA_SIZE)
        self.assertEqual(self.call(37, 2, write_set, 1, root, leaf, overflow, ownership, output, 3, work),
                         (0, METADATA_SIZE))
        self.assertEqual(self.contents(output, METADATA_SIZE), self.contents(record, METADATA_SIZE))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_constant_references_and_node_kinds(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/constant-validation.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_validation())
        stores = []
        for name in ("validation-nodes", "validation-integers", "validation-text", "validation-bytes"):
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

        def insert(store):
            return (store[3], store[4], store[5], store[6], store[7], store[8], store[9],
                    3, store[10], store[11], store[12], store[13])

        def validate(store):
            return (store[2], store[3], store[4], store[5], store[6], 3, store[10])

        nodes, integers, texts, byte_values = stores
        integer = self.buffer(INTEGER_SIZE)
        input_buffer, text = self.buffer(1), self.buffer(TEXT_HEADER + 1)
        self.write(input_buffer, b"x")
        self.assertEqual(self.call(32, 1, 42, integer), (0, 0))
        self.assertEqual(self.call(32, 3, input_buffer, 0, 1, text), (0, 0))
        self.assertEqual(self.call(33, 1, integers[2], 1, integer, *insert(integers)), (0, 1))
        self.assertEqual(self.call(34, 1, texts[2], 2, text, *insert(texts)), (0, 1))
        byte_record = self.buffer(TEXT_HEADER + 1)
        self.write(input_buffer, b"\xff")
        self.assertEqual(self.call(32, 7, input_buffer, 0, 1, byte_record), (0, 0))
        self.write(input_buffer, b"x")
        self.assertEqual(self.call(35, 3, *validate(nodes), *validate(byte_values)), (0, 0))
        self.assertEqual(self.call(55, 1, byte_values[2], 3, byte_record, *insert(byte_values)), (0, 1))
        snapshots = [self.contents(store[2], self.call(6, 11, store[2])[1]) for store in stores]
        self.assertNotEqual(self.call(35, 1, *validate(nodes), *validate(integers))[0], 0)
        self.assertNotEqual(self.call(35, 2, *validate(nodes), *validate(texts))[0], 0)
        self.assertNotEqual(self.call(35, 3, *validate(nodes), *validate(byte_values))[0], 0)
        for store, before in zip(stores, snapshots):
            self.assertEqual(self.contents(store[2], len(before)), before)
        node = self.buffer(NODE_HEADER + 1)
        for node_id, kind in ((1, NodeKind.TEXT_CONSTANT), (2, NodeKind.TEXT_CONSTANT),
                              (3, NodeKind.TEXT_CONSTANT)):
            self.assertEqual(self.call(27, 14, kind, 1, input_buffer, 0, 1, node), (0, 0))
            self.assertEqual(self.call(29, 1, nodes[2], node_id, node, *insert(nodes)), (0, 1))
        self.assertNotEqual(self.call(35, 1, *validate(nodes), *validate(integers))[0], 0)
        self.assertEqual(self.call(35, 2, *validate(nodes), *validate(texts)), (0, 1))
        self.assertNotEqual(self.call(35, 3, *validate(nodes), *validate(byte_values))[0], 0)
        self.assertEqual(self.call(27, 14, NodeKind.BYTES_CONSTANT, 1, input_buffer, 0, 1, node), (0, 0))
        self.assertEqual(self.call(29, 5, nodes[2], 3, node, *insert(nodes)), (0, 1))
        self.assertEqual(self.call(35, 3, *validate(nodes), *validate(byte_values)), (0, 1))
        invalid_bytes = self.buffer(TEXT_HEADER + 1)
        self.assertEqual(self.call(24, 35, byte_values[2], 3, invalid_bytes, 0, TEXT_HEADER + 1,
                                   byte_values[3], byte_values[4], byte_values[5], byte_values[6], byte_values[9],
                                   self.buffer(32 + TEXT_HEADER + 1), 3, byte_values[10]), (0, 2))
        self.assertNotEqual(self.call(35, 3, *validate(nodes), *validate(byte_values))[0], 0)
        self.assertEqual(self.call(24, 35, byte_values[2], 3, byte_record, 0, TEXT_HEADER + 1,
                                   byte_values[3], byte_values[4], byte_values[5], byte_values[6], byte_values[9],
                                   self.buffer(32 + TEXT_HEADER + 1), 3, byte_values[10]), (0, 2))
        self.assertEqual(self.call(35, 3, *validate(nodes), *validate(byte_values)), (0, 1))
        self.assertEqual(self.call(27, 14, NodeKind.INTEGER_CONSTANT, 1, input_buffer, 0, 1, node), (0, 0))
        self.assertEqual(self.call(29, 5, nodes[2], 1, node, *insert(nodes)), (0, 1))
        self.assertEqual(self.call(35, 1, *validate(nodes), *validate(integers)), (0, 1))
        invalid = self.buffer(INTEGER_SIZE)
        self.assertEqual(self.call(24, 35, integers[2], 1, invalid, 0, INTEGER_SIZE,
                                   integers[3], integers[4], integers[5], integers[6], integers[9],
                                   self.buffer(32 + INTEGER_SIZE), 3, integers[10]), (0, 2))
        self.assertNotEqual(self.call(35, 1, *validate(nodes), *validate(integers))[0], 0)
        self.assertEqual(self.call(24, 35, integers[2], 1, integer, 0, INTEGER_SIZE,
                                   integers[3], integers[4], integers[5], integers[6], integers[9],
                                   self.buffer(32 + INTEGER_SIZE), 3, integers[10]), (0, 2))
        self.assertEqual(self.call(35, 1, *validate(nodes), *validate(integers)), (0, 1))
        self.assertNotEqual(self.call(35, 1, *validate(nodes), *validate(nodes))[0], 0)
        self.assertNotEqual(self.call(35, 3, *validate(nodes), *validate(nodes))[0], 0)
        for database, cache, write_set, *_ in stores:
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_metadata_singleton_validation(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/metadata-store.json").read_text(encoding="utf-8"))
        self.assertEqual(source, build(constant="metadata"))
        routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
        database, cache = self.open_chain(
            "metadata-singleton", [self.contents(routing), self.contents(leaf), self.contents(bitmap)])
        _, write_set = self.call(18, 1, cache, 2)
        root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
            self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(), self.buffer(),
            self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        insert = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
        common = (root, leaf, overflow, ownership, 3, work)
        record, output = self.buffer(METADATA_SIZE), self.buffer(METADATA_SIZE)
        self.assertEqual(self.call(36, 1, 1, 12, 1, 7, 0, 0, record), (0, 0))
        self.assertEqual(self.call(37, 1, write_set, 1, record, *insert), (0, 1))
        self.assertEqual(self.call(37, 9, write_set, *common), (0, 1))
        self.assertEqual(self.call(37, 2, write_set, 1, root, leaf, overflow, ownership,
                                   output, 3, work), (0, METADATA_SIZE))
        self.assertEqual(self.call(36, 6, output), (0, 12))
        size = self.call(6, 11, write_set)[1]
        before = self.contents(write_set, size)
        self.assertNotEqual(self.call(37, 1, write_set, 2, record, *insert)[0], 0)
        self.assertNotEqual(self.call(37, 5, write_set, 1, self.buffer(METADATA_SIZE), *insert)[0], 0)
        self.assertEqual(self.contents(write_set, size), before)
        original = self.read_locked(database) if os.name == "nt" else None
        journal = self.open_journal("metadata-singleton-temp")
        commit = self.loaded[24].gubid_lib_24_fn_34
        commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        count = self.call(18, 3, write_set)[1]
        outcome = ctypes.c_int64(-1)
        error = commit(write_set, journal, 3701, scratch, self.buffer(count * 8),
                       self.buffer(count * PAGE_SIZE), root, leaf, overflow, ownership, 3, work,
                       value(str(self.root).encode()), value(b"metadata-singleton"),
                       value(b"metadata-singleton-temp"), value(b"metadata-singleton-journal"),
                       ctypes.byref(outcome))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if not error:
            self.close_chain(database, cache)
            handle = ctypes.c_int64()
            self.assertEqual(self.runtimes[6].gubid_lib_6_fn_1(
                value(str(self.root / "metadata-singleton").encode()), 1, ctypes.byref(handle)), 0)
            database = handle.value
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            error, cache = self.call(11, 1, database, 1, 123, scratch)
            self.assertEqual(error, 0)
        if error:
            self.assertEqual(self.read_locked(database), original)
            self.assertFalse((self.root / "metadata-singleton-journal").exists())
            database, cache = self.reopen_after_failed_commit(
                database, cache, "metadata-singleton", "metadata-singleton-journal", scratch)
        new_error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(new_error, 0)
        if error:
            self.assertEqual(self.call(37, 1, write_set, 1, record, *insert), (0, 1))
        self.assertEqual(self.call(37, 2, write_set, 1, root, leaf, overflow, ownership,
                                   output, 3, work), (0, METADATA_SIZE))
        self.assertEqual(self.call(36, 6, output), (0, 12))
        self.assertEqual(self.call(24, 35, write_set, 2, record, 0, METADATA_SIZE, root, leaf, overflow,
                                   ownership, scratch, self.buffer(32 + METADATA_SIZE), 3, work), (0, 2))
        self.assertNotEqual(self.call(37, 9, write_set, *common)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.close_chain(database, cache)

    def test_metadata_entry_validation(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/metadata-validation.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_metadata_validation())
        stores = []
        for name in ("entry-nodes", "entry-metadata"):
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

        def insert(store):
            return (store[3], store[4], store[5], store[6], store[7], store[8], store[9],
                    3, store[10], store[11], store[12], store[13])

        def validate(store):
            return (store[2], store[3], store[4], store[5], store[6], 3, store[10])

        nodes, metadata = stores
        args = (*validate(nodes), *validate(metadata))
        self.assertNotEqual(self.call(38, 1, *args)[0], 0)
        record = self.buffer(METADATA_SIZE)
        self.assertEqual(self.call(36, 1, 0, 0, 1, 7, 0, 0, record), (0, 0))
        self.assertEqual(self.call(37, 1, metadata[2], 1, record, *insert(metadata)), (0, 1))
        self.assertEqual(self.call(38, 1, *args), (0, 0))
        self.assertNotEqual(self.call(38, 2, *args)[0], 0)
        for entry in (-1, 0, 1):
            self.assertEqual(self.call(36, 1, 1, entry, 1, 7, 0, 0, record), (0, 0))
            self.assertEqual(self.call(37, 5, metadata[2], 1, record, *insert(metadata)), (0, 1))
            snapshots = [self.contents(store[2], self.call(6, 11, store[2])[1]) for store in stores]
            self.assertNotEqual(self.call(38, 1, *args)[0], 0)
            for store, before in zip(stores, snapshots):
                self.assertEqual(self.contents(store[2], len(before)), before)
        node_source, node = self.buffer(1), self.buffer(NODE_HEADER + 1)
        self.write(node_source, b"x")
        self.assertEqual(self.call(27, 14, NodeKind.FUNCTION_DEFINITION, 1, node_source, 0, 1, node), (0, 0))
        self.assertEqual(self.call(29, 1, nodes[2], 1, node, *insert(nodes)), (0, 1))
        self.assertEqual(self.call(38, 1, *args), (0, 0))
        self.assertEqual(self.call(38, 2, *args), (0, 0))
        self.assertNotEqual(self.call(38, 1, *validate(nodes), *validate(nodes))[0], 0)
        for database, cache, write_set, *_ in stores:
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)

    def test_binding_stores(self):
        for library, kind, size in ((40, "export", EXPORT_SIZE), (41, "import", IMPORT_SIZE)):
            with self.subTest(kind=kind):
                source = json.loads((base.ROOT / f"gubid/data/stdlib/{kind}-store.json").read_text(encoding="utf-8"))
                self.assertEqual(source, build(constant=kind))
                routing, leaf, bitmap, scratch = (self.buffer() for _ in range(4))
                self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
                self.assertEqual(self.call(13, 10, leaf), (0, 0))
                self.assertEqual(self.call(25, 1, bitmap, 2, 2), (0, 0))
                database, cache = self.open_chain(
                    f"{kind}-store", [self.contents(routing), self.contents(leaf), self.contents(bitmap)])
                _, write_set = self.call(18, 1, cache, 2)
                root, leaf, overflow, ownership, left, right, work, target, indexes, images = (
                    self.buffer(), self.buffer(), self.buffer(), self.buffer(4), self.buffer(), self.buffer(),
                    self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
                insert = (root, leaf, overflow, ownership, left, right, scratch, 3, work, target, indexes, images)
                common = (root, leaf, overflow, ownership, 3, work)
                record, output = self.buffer(size), self.buffer(size)
                if kind == "export":
                    self.assertEqual(self.call(39, 1, 1, -(2**63), record), (0, 0))
                else:
                    self.assertEqual(self.call(39, 5, 1, 2, 1, 7, record), (0, 0))
                self.assertEqual(self.call(library, 1, write_set, 1, record, *insert), (0, 1))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 1))
                self.assertEqual(self.call(library, 2, write_set, 1, root, leaf, overflow, ownership,
                                           output, 3, work), (0, size))
                self.assertEqual(self.contents(output, size), self.contents(record, size))
                before = self.contents(write_set, self.call(6, 11, write_set)[1])
                self.assertNotEqual(self.call(library, 1, write_set, 1, record, *insert)[0], 0)
                self.assertNotEqual(self.call(library, 5, write_set, 1, self.buffer(size), *insert)[0], 0)
                self.assertEqual(self.contents(write_set, len(before)), before)
                original = self.read_locked(database) if os.name == "nt" else None
                journal = self.open_journal(f"{kind}-store-temp")
                commit = self.loaded[24].gubid_lib_24_fn_34
                commit.argtypes = [ctypes.c_int64] * 12 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                commit.restype = ctypes.c_int64
                count = self.call(18, 3, write_set)[1]
                outcome = ctypes.c_int64(-1)
                name = f"{kind}-store"
                error = commit(write_set, journal, 4000 + library, scratch, self.buffer(count * 8),
                               self.buffer(count * PAGE_SIZE), root, leaf, overflow, ownership, 3, work,
                               value(str(self.root).encode()), value(name.encode()),
                               value(f"{name}-temp".encode()), value(f"{name}-journal".encode()),
                               ctypes.byref(outcome))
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
                if error:
                    self.assertEqual(self.read_locked(database), original)
                    self.assertFalse((self.root / f"{kind}-store-journal").exists())
                    database, cache = self.reopen_after_failed_commit(
                        database, cache, name, f"{kind}-store-journal", scratch)
                new_error, write_set = self.call(18, 1, cache, 2)
                self.assertEqual(new_error, 0)
                if error:
                    self.assertEqual(self.call(library, 1, write_set, 1, record, *insert), (0, 1))
                self.assertEqual(self.call(library, 2, write_set, 1, root, leaf, overflow, ownership,
                                           output, 3, work), (0, size))
                self.assertEqual(self.contents(output, size), self.contents(record, size))
                self.assertEqual(self.call(library, 4, write_set, 1, root, leaf, right, overflow, ownership,
                                           scratch, 3, work), (0, 1))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 0))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)

    def test_binding_reference_and_export_uniqueness(self):
        source = json.loads((base.ROOT / "gubid/data/stdlib/binding-validation.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate_binding_validation())
        stores = []
        for name in ("binding-nodes", "binding-exports", "binding-imports"):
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

        def insert(store):
            return (store[3], store[4], store[5], store[6], store[7], store[8], store[9],
                    3, store[10], store[11], store[12], store[13])

        def validate(store):
            return (store[2], store[3], store[4], store[5], store[6], 3, store[10])

        nodes, exports, imports = stores
        export, binding = self.buffer(EXPORT_SIZE), self.buffer(IMPORT_SIZE)
        self.assertEqual(self.call(39, 1, 1, -(2**63), export), (0, 0))
        self.assertEqual(self.call(39, 5, 1, 2, 1, 7, binding), (0, 0))
        self.assertEqual(self.call(40, 1, exports[2], 1, export, *insert(exports)), (0, 1))
        self.assertEqual(self.call(41, 1, imports[2], 2, binding, *insert(imports)), (0, 1))
        self.assertNotEqual(self.call(42, 1, *validate(nodes), *validate(exports))[0], 0)
        self.assertNotEqual(self.call(42, 2, *validate(nodes), *validate(imports))[0], 0)
        text, node = self.buffer(1), self.buffer(NODE_HEADER + 1)
        self.write(text, b"x")
        self.assertEqual(self.call(27, 14, NodeKind.FUNCTION_DEFINITION, 1, text, 0, 1, node), (0, 0))
        for key in (1, 2, 3):
            self.assertEqual(self.call(29, 1, nodes[2], key, node, *insert(nodes)), (0, 1))
        self.assertEqual(self.call(42, 1, *validate(nodes), *validate(exports)), (0, 1))
        self.assertEqual(self.call(42, 2, *validate(nodes), *validate(imports)), (0, 1))
        self.assertEqual(self.call(40, 1, exports[2], 2, export, *insert(exports)), (0, 1))
        snapshots = [self.contents(store[2], self.call(6, 11, store[2])[1]) for store in stores]
        self.assertNotEqual(self.call(42, 1, *validate(nodes), *validate(exports))[0], 0)
        for store, before in zip(stores, snapshots):
            self.assertEqual(self.contents(store[2], len(before)), before)
        self.assertEqual(self.call(39, 1, 0, 0, export), (0, 0))
        self.assertEqual(self.call(40, 5, exports[2], 2, export, *insert(exports)), (0, 1))
        self.assertEqual(self.call(40, 1, exports[2], 3, export, *insert(exports)), (0, 1))
        self.assertEqual(self.call(42, 1, *validate(nodes), *validate(exports)), (0, 3))
        self.assertEqual(self.call(39, 1, 1, 0, export), (0, 0))
        self.assertEqual(self.call(40, 5, exports[2], 2, export, *insert(exports)), (0, 1))
        self.assertEqual(self.call(40, 5, exports[2], 3, export, *insert(exports)), (0, 1))
        self.assertNotEqual(self.call(42, 1, *validate(nodes), *validate(exports))[0], 0)
        self.assertNotEqual(self.call(42, 2, *validate(nodes), *validate(nodes))[0], 0)
        for database, cache, write_set, *_ in stores:
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
            self.close_chain(database, cache)
