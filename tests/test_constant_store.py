import ctypes
import json
import os
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_constant_records import INTEGER_SIZE, TEXT_HEADER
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
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        tree.ValueTreeTests.setUpClass.__func__(cls)
        for library, name in ((28, "utf8"), (32, "constant-records"),
                              (33, "integer-constant-store"), (34, "text-constant-store")):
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
            for library, name in ((33, "integer-constant-store"), (34, "text-constant-store")):
                _, _, artifact, _ = build_library(
                    cls.root / f"{name}.sqlite", f"{name}-{linkage}", cc=base.CC, ar=base.AR,
                    output_root=cls.root / "build", linkage=linkage,
                    libraries=[manifests["map"], manifests["routing"], cls.write_manifests[linkage],
                               cls.envelope_manifests[linkage], cls.value_tree_manifests[linkage], records])
                if linkage == "shared":
                    cls.loaded[library] = ctypes.CDLL(str(artifact))
            if linkage == "shared":
                cls.loaded[32] = ctypes.CDLL(str(records_artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_typed_stores_validate_and_stage_records(self):
        for library, kind in ((33, "integer"), (34, "text")):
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
                _, write_set = self.call(18, 1, cache, 6)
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
                    text = b"x" * (MAX_INLINE + 1)
                    input_buffer = self.buffer(len(text))
                    self.write(input_buffer, text)
                    record, replacement = self.buffer(TEXT_HEADER), self.buffer(TEXT_HEADER + len(text))
                    self.assertEqual(self.call(32, 3, input_buffer, 0, 0, record), (0, 0))
                    self.assertEqual(self.call(32, 3, input_buffer, 0, len(text), replacement), (0, 0))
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
                    _, write_set = self.call(18, 1, cache, 6)
                    self.assertEqual(self.call(library, 1, write_set, 1, record, *insert), (0, 1))
                self.assertEqual(self.call(library, 4, write_set, 1, root, leaf, right, overflow, ownership,
                                           scratch, 3, work), (0, 1))
                self.assertEqual(self.call(library, 9, write_set, *common), (0, 0))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.close_chain(database, cache)
