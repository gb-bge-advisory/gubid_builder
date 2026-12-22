from contextlib import closing
import ctypes
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import unittest

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_page_write_set import MAX_CAPACITY, build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value
import tests.test_two_level as base


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class PageWriteSetTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    read_locked = base.TwoLevelTests.read_locked
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(18, cls.root / "write-set.sqlite")
        cls.write_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, artifact, manifest = build_library(
                cls.root / "write-set.sqlite", f"write-set-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["cache"], manifests["journal"]])
            cls.write_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[18] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def make_database(self):
        pages = [header(123, 5)] + [bytes([index]) * PAGE_SIZE for index in (11, 22, 33, 44)]
        path = self.root / f"write-set-{self._testMethodName}"
        path.write_bytes(b"".join(pages))
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        scratch = self.buffer()
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        return path, pages, database.value, cache, scratch

    def open_journal(self, name):
        path = self.root / name
        path.write_bytes(b"")
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        journal = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        return journal.value

    def commit(self, write_set, journal, transaction, scratch, indexes, replacements, temporary, published):
        function = self.loaded[18].gubid_lib_18_fn_7
        function.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        name = f"write-set-{self._testMethodName}"
        error = function(write_set, journal, transaction, scratch, indexes, replacements,
                         value(str(self.root).encode()), value(name.encode()),
                         value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def resize_commit(self, operation, write_set, journal, transaction, scratch, indexes, replacements,
                      page_count, temporary, published):
        function = getattr(self.loaded[18], f"gubid_lib_18_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        name = f"write-set-{self._testMethodName}"
        error = function(write_set, journal, transaction, scratch, indexes, replacements, page_count,
                         value(str(self.root).encode()), value(name.encode()),
                         value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def test_registration_constructor_and_empty_commit(self):
        source = json.loads((ROOT / "gubid/data/stdlib/page-write-set.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.write_manifests["shared"].read_text())["exports"], list(range(1, 14)))
        path, pages, database, cache, _ = self.make_database()
        for capacity in (0, -1, MAX_CAPACITY + 1):
            self.assertEqual(self.call(18, 1, cache, capacity)[0], 18)
        self.assertEqual(self.call(18, 1, -1, 1)[0], 16)
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(18, 8, write_set), (0, 2))
        self.assertEqual(self.call(18, 9, write_set), (0, cache))
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.commit(write_set, -1, 0, -1, -1, -1, "unused", "unused")[0], 18)
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.commit(write_set, -1, 100, -1, -1, -1, "unused", "unused"), (0, 0))
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(18, 8, write_set)[0], 12)
        self.assertEqual(self.call(18, 9, write_set)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.read_locked(database), b"".join(pages))

    def test_stage_replace_read_discard_and_abort(self):
        path, pages, database, cache, _ = self.make_database()
        error, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(error, 0)
        source, destination = self.buffer(), self.buffer()
        for page, byte in ((3, 73), (1, 71), (2, 72)):
            self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, byte), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.call(18, 5, write_set, 4, source)[0], 16)
        self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, 91), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 0))
        self.assertEqual(self.call(18, 4, write_set, 1, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([91]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 4, write_set, 4, destination), (0, 0))
        self.assertEqual(self.contents(destination), pages[4])
        self.assertEqual(self.call(18, 4, write_set, 1, cache)[0], 16)
        self.assertEqual(self.call(18, 5, write_set, 1, write_set)[0], 16)
        for page in (0, -1, 5):
            self.assertEqual(self.call(18, 5, write_set, page, source)[0], 16)
        self.assertEqual(self.call(18, 6, write_set, 2), (0, 1))
        self.assertEqual(self.call(18, 6, write_set, 2), (0, 0))
        self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 0))
        self.assertEqual(self.contents(destination), pages[2])
        self.assertEqual(self.call(18, 5, write_set, 4, source), (0, 1))
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(18, 3, write_set)[0], 16)
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.read_locked(database), b"".join(pages))

    def test_binding_and_failed_commit_are_fail_closed(self):
        path, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 2)
        source, indexes, replacements = self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, 77), (0, 0))
        for page in (4, 1):
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
        journal = self.open_journal("write-set-fail-temp")
        self.assertEqual(self.commit(write_set, database, 200, scratch, indexes, replacements,
                                     "write-set-fail-temp", "write-set-fail-journal")[0], 12)
        self.assertEqual(self.commit(write_set, journal, 200, scratch, indexes, scratch,
                                     "write-set-fail-temp", "write-set-fail-journal")[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        conflict = self.root / "write-set-fail-journal"
        conflict.write_bytes(b"existing")
        self.assertNotEqual(self.commit(write_set, journal, 200, scratch, indexes, replacements,
                                        "write-set-fail-temp", conflict.name)[0], 0)
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(conflict.read_bytes(), b"existing")
        if os.name != "nt":
            self.assertEqual(self.contents(indexes, 16),
                             b"".join(page.to_bytes(8, "little") for page in (1, 4)))
            conflict.unlink()
            publish = self.runtimes[6].gubid_lib_6_fn_22
            publish.argtypes = [ctypes.c_int64] * 2 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
            publish.restype = ctypes.c_int64
            result = ctypes.c_int64()
            self.assertEqual(publish(database, journal, value(str(self.root).encode()), value(path.name.encode()),
                                     value(b"write-set-fail-temp"), value(conflict.name.encode()),
                                     ctypes.byref(result)), 0)
            self.assertEqual(self.call(6, 19, database, PAGE_SIZE, replacements, 0, 123), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        if os.name != "nt":
            recover = self.loaded[10].gubid_lib_10_fn_13
            recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                ctypes.POINTER(ctypes.c_int64)]
            recover.restype = ctypes.c_int64
            reopened = ctypes.c_int64()
            self.assertEqual(recover(value(str(path).encode()), scratch, 123, value(str(self.root).encode()),
                                     value(path.name.encode()), value(conflict.name.encode()),
                                     ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
            self.assertFalse(conflict.exists())
        else:
            self.assertEqual(conflict.read_bytes(), b"existing")
        self.assertEqual(path.read_bytes(), b"".join(pages))

    def test_randomized_staging_matches_reference(self):
        path, pages, database, cache, _ = self.make_database()
        _, write_set = self.call(18, 1, cache, 3)
        source, destination = self.buffer(), self.buffer()
        staged = {}
        rng = random.Random(18018)
        for iteration in range(120):
            page = rng.randint(1, 4)
            operation = rng.randrange(3)
            if operation == 0:
                data = rng.randbytes(PAGE_SIZE)
                self.write(source, data)
                error, inserted = self.call(18, 5, write_set, page, source)
                if page not in staged and len(staged) == 3:
                    self.assertEqual(error, 16)
                else:
                    self.assertEqual((error, inserted), (0, int(page not in staged)))
                    staged[page] = data
            elif operation == 1:
                self.assertEqual(self.call(18, 6, write_set, page), (0, int(page in staged)))
                staged.pop(page, None)
            else:
                self.assertEqual(self.call(18, 4, write_set, page, destination),
                                 (0, int(page in staged)))
                self.assertEqual(self.contents(destination), staged.get(page, pages[page]))
            self.assertEqual(self.call(18, 3, write_set), (0, len(staged)))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_binding_fails_if_cache_is_invalidated_or_released(self):
        _, _, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(self.call(11, 10, cache), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(11, 10, cache), (0, 3))
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(18, 3, write_set)[0], 16)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_batch_stage_is_atomic_on_capacity_and_validation_errors(self):
        _, pages, database, cache, _ = self.make_database()
        _, write_set = self.call(18, 1, cache, 3)
        source, destination = self.buffer(), self.buffer()
        self.write(source, bytes([72]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 5, write_set, 2, source), (0, 1))
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.write(indexes, (1).to_bytes(8, "little") + (2).to_bytes(8, "little"))
        self.write(images, bytes([71]) * PAGE_SIZE + bytes([92]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 12, write_set, indexes, images), (0, 1))
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 1, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([71]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([92]) * PAGE_SIZE)
        for ids in ((3, 4), (1, 1), (2, 1), (0, 1), (1, 5)):
            self.write(indexes, b"".join(page.to_bytes(8, "little") for page in ids))
            self.assertEqual(self.call(18, 12, write_set, indexes, images)[0], 16)
            self.assertEqual(self.call(18, 3, write_set), (0, 2))
            self.assertEqual(self.call(18, 4, write_set, 1, destination), (0, 1))
            self.assertEqual(self.contents(destination), bytes([71]) * PAGE_SIZE)
            self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 1))
            self.assertEqual(self.contents(destination), bytes([92]) * PAGE_SIZE)
            self.assertEqual(self.call(18, 4, write_set, 3, destination), (0, 0))
            self.assertEqual(self.contents(destination), pages[3])
        self.assertEqual(self.call(18, 12, write_set, indexes, indexes)[0], 16)
        self.assertEqual(self.call(18, 12, write_set, write_set, images)[0], 16)
        short_indexes, short_images = self.buffer(9), self.buffer(PAGE_SIZE)
        self.assertEqual(self.call(18, 12, write_set, short_indexes, images)[0], 16)
        self.assertEqual(self.call(18, 12, write_set, indexes, short_images)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 1, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([71]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([92]) * PAGE_SIZE)
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertNotEqual(self.call(18, 12, write_set, indexes, images)[0], 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_batch_remove_and_stage_is_atomic(self):
        _, pages, database, cache, _ = self.make_database()
        _, write_set = self.call(18, 1, cache, 2)
        source, destination = self.buffer(), self.buffer()
        for page in (1, 2):
            self.write(source, bytes([70 + page]) * PAGE_SIZE)
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
        removals, indexes, images = self.buffer(8), self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.write(removals, (1).to_bytes(8, "little"))
        self.write(indexes, (3).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        self.write(images, bytes([73]) * PAGE_SIZE + bytes([74]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 13, write_set, removals, indexes, images)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        for page in (1, 2):
            self.assertEqual(self.call(18, 4, write_set, page, destination), (0, 1))
            self.assertEqual(self.contents(destination), bytes([70 + page]) * PAGE_SIZE)
        one_index, one_image = self.buffer(8), self.buffer()
        self.write(one_index, (3).to_bytes(8, "little"))
        self.write(one_image, bytes([73]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 13, write_set, removals, one_index, one_image), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 1, destination), (0, 0))
        self.assertEqual(self.contents(destination), pages[1])
        self.assertEqual(self.call(18, 4, write_set, 3, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([73]) * PAGE_SIZE)
        self.write(removals, (3).to_bytes(8, "little"))
        self.write(one_image, bytes([93]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 13, write_set, removals, one_index, one_image), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 3, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([93]) * PAGE_SIZE)
        duplicate = self.buffer(16)
        self.write(duplicate, (2).to_bytes(8, "little") * 2)
        self.assertEqual(self.call(18, 13, write_set, duplicate, one_index, one_image)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 1))
        self.assertEqual(self.contents(destination), bytes([72]) * PAGE_SIZE)
        empty_removals, empty_indexes, empty_images = (self.buffer(0) for _ in range(3))
        self.assertEqual(self.call(18, 13, write_set, empty_removals, empty_indexes, empty_images)[0], 16)
        self.assertEqual(self.call(18, 13, write_set, removals, empty_indexes, empty_images), (0, 1))
        self.assertEqual(self.call(18, 13, write_set, empty_removals, one_index, one_image), (0, 2))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_resize_validation_does_not_consume_set(self):
        _, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 2)
        source, indexes, replacements = self.buffer(), self.buffer(24), self.buffer(2 * PAGE_SIZE)
        self.write(source, bytes([77]) * PAGE_SIZE)
        self.assertEqual(self.call(18, 5, write_set, 4, source), (0, 1))
        journal = self.open_journal("resize-invalid-temp")
        for operation, size in ((10, 5), (10, 4), (11, 5), (11, 0)):
            self.assertEqual(self.resize_commit(operation, write_set, journal, 1, scratch, indexes,
                                                replacements, size, "resize-invalid-temp", "resize-invalid-journal")[0],
                             16)
        self.assertEqual(self.resize_commit(11, write_set, journal, 1, scratch, indexes, replacements,
                                            4, "resize-invalid-temp", "resize-invalid-journal")[0], 16)
        self.assertEqual(self.call(18, 6, write_set, 4), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 1))
        self.assertEqual(self.resize_commit(11, write_set, journal, 1, scratch, indexes, replacements,
                                            4, "resize-invalid-temp", "resize-invalid-journal")[0], 17)
        self.write(replacements, header(124, 4))
        self.assertEqual(self.resize_commit(11, write_set, journal, 1, scratch, indexes, replacements,
                                            4, "resize-invalid-temp", "resize-invalid-journal")[0], 17)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.resize_commit(11, write_set, journal, 1, scratch, scratch, replacements,
                                            4, "resize-invalid-temp", "resize-invalid-journal")[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(11, 8, cache), (0, database))
        self.assertEqual(self.call(6, 5, journal), (0, 0))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_resize_commit_and_cache_refresh(self):
        path, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 2)
        source = self.buffer()
        for page, byte in ((1, 71), (3, 73)):
            self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, byte), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
        indexes, replacements = self.buffer(24), self.buffer(5 * PAGE_SIZE)
        self.write(replacements, header(123, 7))
        self.write(replacements, bytes([81]) * PAGE_SIZE + bytes([82]) * PAGE_SIZE, 3 * PAGE_SIZE)
        journal = self.open_journal("resize-grow-temp")
        error, staged = self.resize_commit(10, write_set, journal, 2001, scratch, indexes, replacements,
                                           7, "resize-grow-temp", "resize-grow-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            self.assertEqual(self.read_locked(database), b"".join(pages))
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database)[0], 0)
            return
        self.assertEqual(staged, 2)
        self.assertEqual(self.contents(indexes, 24), b"".join(i.to_bytes(8, "little") for i in (0, 1, 3)))
        pages[0], pages[1], pages[3] = header(123, 7), bytes([71]) * PAGE_SIZE, bytes([73]) * PAGE_SIZE
        pages.extend((bytes([81]) * PAGE_SIZE, bytes([82]) * PAGE_SIZE))
        self.assertEqual(self.call(11, 6, cache), (0, 7))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        _, write_set = self.call(18, 1, cache, 2)
        for page, byte in ((1, 91), (5, 95)):
            self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, byte), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
        indexes, replacements = self.buffer(32), self.buffer(3 * PAGE_SIZE)
        self.write(replacements, header(123, 6))
        journal = self.open_journal("resize-shrink-temp")
        self.assertEqual(self.resize_commit(11, write_set, journal, 2002, scratch, indexes, replacements,
                                            6, "resize-shrink-temp", "resize-shrink-journal"), (0, 2))
        self.assertEqual(self.contents(indexes, 32), b"".join(i.to_bytes(8, "little") for i in (0, 1, 5, 6)))
        pages[0], pages[1], pages[5] = header(123, 6), bytes([91]) * PAGE_SIZE, bytes([95]) * PAGE_SIZE
        pages.pop()
        self.assertEqual(self.call(11, 6, cache), (0, 6))
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        self.assertEqual(path.read_bytes(), b"".join(pages))

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_resize_with_no_staged_existing_pages(self):
        _, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 1)
        indexes, replacements = self.buffer(8), self.buffer(2 * PAGE_SIZE)
        self.write(replacements, header(123, 6))
        self.write(replacements, bytes([80]) * PAGE_SIZE, PAGE_SIZE)
        journal = self.open_journal("resize-empty-growth-temp")
        self.assertEqual(self.resize_commit(10, write_set, journal, 2201, scratch, indexes, replacements, 6,
                                            "resize-empty-growth-temp", "resize-empty-growth-journal"), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        pages[0] = header(123, 6)
        pages.append(bytes([80]) * PAGE_SIZE)
        self.assertEqual(self.read_locked(database), b"".join(pages))
        _, write_set = self.call(18, 1, cache, 1)
        indexes, replacements = self.buffer(32), self.buffer()
        self.write(replacements, header(123, 3))
        journal = self.open_journal("resize-empty-shrink-temp")
        self.assertEqual(self.resize_commit(11, write_set, journal, 2202, scratch, indexes, replacements, 3,
                                            "resize-empty-shrink-temp", "resize-empty-shrink-journal"), (0, 0))
        self.assertEqual(self.contents(indexes, 32), b"".join(i.to_bytes(8, "little") for i in (0, 3, 4, 5)))
        self.assertEqual(self.read_locked(database), header(123, 3) + b"".join(pages[1:3]))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipUnless(os.name == "nt", "Windows fail-closed behavior")
    def test_shrink_fails_closed_on_windows(self):
        _, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 1)
        source, indexes, replacements = self.buffer(), self.buffer(32), self.buffer(2 * PAGE_SIZE)
        self.write(source, bytes([77]) * PAGE_SIZE)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 1))
        journal = self.open_journal("resize-windows-shrink-temp")
        self.assertEqual(self.resize_commit(11, write_set, journal, 2203, scratch, indexes, replacements, 3,
                                            "resize-windows-shrink-temp", "resize-windows-shrink-journal")[0], 12)
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.read_locked(database), b"".join(pages))
        self.assertFalse((self.root / "resize-windows-shrink-journal").exists())
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication and recovery are unsupported on Windows")
    def test_interrupted_resize_recovers_original_database(self):
        for operation, new_count in ((10, 7), (11, 3)):
            with self.subTest(operation=operation):
                path, pages, database, cache, scratch = self.make_database()
                original = b"".join(pages)
                _, write_set = self.call(18, 1, cache, 1)
                source = self.buffer()
                self.write(source, bytes([77]) * PAGE_SIZE)
                self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 1))
                index_count = 2 if operation == 10 else 4
                replacement_count = 4 if operation == 10 else 2
                indexes, replacements = self.buffer(index_count * 8), self.buffer(replacement_count * PAGE_SIZE)
                self.write(replacements, header(123, new_count))
                if operation == 10:
                    self.write(replacements, bytes([88]) * (2 * PAGE_SIZE), 2 * PAGE_SIZE)
                temporary, published = f"resize-interrupted-{operation}-temp", f"resize-interrupted-{operation}-journal"
                journal = self.open_journal(temporary)
                conflict = self.root / published
                conflict.write_bytes(b"existing")
                self.assertNotEqual(self.resize_commit(operation, write_set, journal, 2100 + operation,
                                                       scratch, indexes, replacements, new_count,
                                                       temporary, published)[0], 0)
                self.assertEqual(self.call(18, 3, write_set)[0], 12)
                self.assertEqual(self.call(11, 8, cache)[0], 12)
                self.assertEqual(self.read_locked(database), original)
                conflict.unlink()
                publish = self.runtimes[6].gubid_lib_6_fn_22
                publish.argtypes = [ctypes.c_int64] * 2 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
                publish.restype = ctypes.c_int64
                result = ctypes.c_int64()
                self.assertEqual(publish(database, journal, value(str(self.root).encode()), value(path.name.encode()),
                                         value(temporary.encode()), value(published.encode()),
                                         ctypes.byref(result)), 0)
                self.assertEqual(self.call(6, 19, database, 0, replacements, 0, PAGE_SIZE), (0, 0))
                self.assertEqual(self.call(6, 19, database, PAGE_SIZE, replacements, PAGE_SIZE, 137), (0, 0))
                if operation == 10:
                    self.assertEqual(self.call(6, 19, database, 5 * PAGE_SIZE, replacements,
                                               2 * PAGE_SIZE, 137), (0, 0))
                else:
                    self.assertEqual(self.call(6, 6, database, new_count * PAGE_SIZE), (0, 0))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                recover = self.loaded[10].gubid_lib_10_fn_13
                recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                    ctypes.POINTER(ctypes.c_int64)]
                recover.restype = ctypes.c_int64
                reopened = ctypes.c_int64()
                self.assertEqual(recover(value(str(path).encode()), scratch, 123, value(str(self.root).encode()),
                                         value(path.name.encode()), value(published.encode()),
                                         ctypes.byref(reopened)), 0)
                self.assertEqual(self.read_locked(reopened.value), original)
                self.assertFalse(conflict.exists())
                self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_randomized_resize_sequences_reopen_against_reference(self):
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        for seed in (18010, 18011):
            with self.subTest(seed=seed):
                path, pages, database, cache, scratch = self.make_database()
                rng = random.Random(seed)
                for step in range(8):
                    old_count = len(pages)
                    growth = step % 2 == 0 or old_count <= 3
                    new_count = old_count + rng.randint(1, 3) if growth else rng.randint(2, old_count - 1)
                    candidates = list(range(1, min(old_count, new_count)))
                    changed = sorted(rng.sample(candidates, rng.randrange(min(3, len(candidates)) + 1)))
                    _, write_set = self.call(18, 1, cache, 3)
                    source = self.buffer()
                    for page in changed:
                        pages[page] = rng.randbytes(PAGE_SIZE)
                        self.write(source, pages[page])
                        self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
                    added = [rng.randbytes(PAGE_SIZE) for _ in range(new_count - old_count)] if growth else []
                    index_count = 1 + len(changed) + (0 if growth else old_count - new_count)
                    replacement_count = 1 + len(changed) + len(added)
                    indexes = self.buffer(index_count * 8)
                    replacements = self.buffer(replacement_count * PAGE_SIZE)
                    self.write(replacements, header(123, new_count))
                    if added:
                        self.write(replacements, b"".join(added), (1 + len(changed)) * PAGE_SIZE)
                    temporary = f"resize-random-{seed}-{step}-temp"
                    published = f"resize-random-{seed}-{step}-journal"
                    journal = self.open_journal(temporary)
                    self.assertEqual(self.resize_commit(10 if growth else 11, write_set, journal, 2300 + step,
                                                        scratch, indexes, replacements, new_count,
                                                        temporary, published), (0, len(changed)))
                    expected_ids = [0] + changed + ([] if growth else list(range(new_count, old_count)))
                    self.assertEqual(self.contents(indexes, len(expected_ids) * 8),
                                     b"".join(index.to_bytes(8, "little") for index in expected_ids))
                    pages = pages[:new_count] + added
                    pages[0] = header(123, new_count)
                    self.assertEqual(self.call(11, 6, cache), (0, new_count))
                    self.assertEqual(self.read_locked(database), b"".join(pages))
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                    self.assertEqual(self.call(11, 2, cache), (0, 0))
                    self.assertEqual(self.call(6, 2, journal)[0], 0)
                    self.assertEqual(self.call(6, 2, database)[0], 0)
                    reopened = ctypes.c_int64()
                    self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
                    database = reopened.value
                    self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                    error, cache = self.call(11, 1, database, 2, 123, scratch)
                    self.assertEqual(error, 0)
                    self.assertEqual(self.call(11, 6, cache), (0, new_count))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_committing_one_write_set_invalidates_another(self):
        path, pages, database, cache, scratch = self.make_database()
        _, first = self.call(18, 1, cache, 1)
        _, second = self.call(18, 1, cache, 1)
        source, indexes, replacements = self.buffer(), self.buffer(8), self.buffer()
        self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, 77), (0, 0))
        self.assertEqual(self.call(18, 5, first, 1, source), (0, 1))
        self.assertEqual(self.call(18, 5, second, 2, source), (0, 1))
        journal = self.open_journal("write-set-other-temp")
        self.assertEqual(self.commit(first, journal, 301, scratch, indexes, replacements,
                                     "write-set-other-temp", "write-set-other-journal"), (0, 1))
        self.assertEqual(self.call(18, 3, second)[0], 12)
        self.assertEqual(self.call(18, 4, second, 2, scratch)[0], 12)
        self.assertEqual(self.commit(second, journal, 302, scratch, indexes, replacements,
                                     "write-set-other-temp", "write-set-other-journal")[0], 12)
        self.assertEqual(self.read_locked(database), pages[0] + bytes([77]) * PAGE_SIZE + b"".join(pages[2:]))
        self.assertEqual(self.call(18, 2, first), (0, 0))
        self.assertEqual(self.call(18, 2, second), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_multi_page_commit_and_reopen(self):
        path, pages, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 3)
        source, destination = self.buffer(), self.buffer()
        expected = pages.copy()
        for page, byte in ((4, 94), (1, 91), (3, 93)):
            self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, byte), (0, 0))
            self.assertEqual(self.call(18, 5, write_set, page, source), (0, 1))
            expected[page] = bytes([byte]) * PAGE_SIZE
        indexes, replacements = self.buffer(24), self.buffer(3 * PAGE_SIZE)
        journal = self.open_journal("write-set-commit-temp")
        self.assertEqual(self.commit(write_set, journal, 300, scratch, indexes, replacements,
                                     "write-set-commit-temp", "write-set-commit-journal"), (0, 3))
        self.assertEqual(self.contents(indexes, 24),
                         b"".join(page.to_bytes(8, "little") for page in (1, 3, 4)))
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        for page in range(1, 5):
            self.assertEqual(self.call(11, 3, cache, page, destination)[0], 0)
            self.assertEqual(self.contents(destination), expected[page])
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        self.assertEqual(path.read_bytes(), b"".join(expected))
        recover = self.loaded[10].gubid_lib_10_fn_13
        recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                            ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(recover(value(str(path).encode()), scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(b"write-set-commit-journal"),
                                 ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
        self.assertEqual(path.read_bytes(), b"".join(expected))

    def test_static_and_shared_gubid_consumers(self):
        graph = GraphBuilder(self.root / "write-set-consumer.sqlite")
        db_path = self.root / "write-set-consumer-db"
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend(((variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)))
            statements.append(declaration)

            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        file_id = local(graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, str(db_path)), integer(1)], library_id=6))
        scratch = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        source = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        cache = local(graph.call(1, [file_id(), integer(1), integer(123), scratch()],
                                 library_id=11, manifest=self.all_manifests["static"]["cache"]))
        write_set = local(graph.call(1, [cache(), integer(2)], library_id=18,
                                     manifest=self.write_manifests["static"]))
        statements.append(graph.call(14, [source(), integer(0), integer(PAGE_SIZE), integer(77)], library_id=6))
        statements.append(graph.call(5, [write_set(), integer(1), source()], library_id=18,
                                     manifest=self.write_manifests["static"]))
        found = local(graph.call(4, [write_set(), integer(1), scratch()], library_id=18,
                                 manifest=self.write_manifests["static"]))
        statements.append(graph.call(2, [write_set()], library_id=18, manifest=self.write_manifests["static"]))
        statements.append(graph.call(2, [cache()], library_id=11, manifest=self.all_manifests["static"]["cache"]))
        statements.append(graph.call(2, [file_id()], library_id=6))
        graph.entry(found())
        root = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), root + 5, root + 11))
            edges.extend((root + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                original = header(123, 2) + bytes([11]) * PAGE_SIZE
                db_path.write_bytes(original)
                _, executable = build(graph.path, f"write-set-consumer-{linkage}", cc=base.CC, ar=base.AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.write_manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "1\n"), result.stderr)
                self.assertEqual(db_path.read_bytes(), original)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (("page", ()), ("journal", ("page",)), ("cache", ("page",)),
                                   ("write-set", ("cache", "journal"))):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-windows", cc=base.MINGW, ar=base.MINGW_AR,
                output_root=self.root / "windows-build", linkage="shared",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
