import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_page_map import build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class PageMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        for library, name in ((9, "page"), (10, "journal"), (11, "cache"),
                              (12, "records"), (13, "map")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, page_artifact, page_manifest = build_library(
                cls.root / "page.sqlite", f"page-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, record_artifact, record_manifest = build_library(
                cls.root / "records.sqlite", f"records-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
            _, _, artifact, manifest = build_library(
                cls.root / "map.sqlite", f"map-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[record_manifest])
            cls.manifests[linkage] = manifest
            if linkage == "shared":
                _, _, journal_artifact, _ = build_library(
                    cls.root / "journal.sqlite", "journal-shared", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
                _, _, cache_artifact, _ = build_library(
                    cls.root / "cache.sqlite", "cache-shared", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
                dependencies = []
                for dependency in json.loads(page_manifest.read_text(encoding="utf-8"))["dependencies"]:
                    manifest_path = (page_manifest.parent / dependency).resolve()
                    document = json.loads(manifest_path.read_text(encoding="utf-8"))
                    source = (manifest_path.parent / document["archive"]).resolve()
                    target = artifact.parent / source.name
                    if source != target:
                        shutil.copyfile(source, target)
                    dependencies.append((document["library_id"], target))
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(artifact.parent))
                cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
                cls.page = ctypes.CDLL(str(page_artifact))
                cls.records = ctypes.CDLL(str(record_artifact))
                cls.library = ctypes.CDLL(str(artifact))
                cls.journal = ctypes.CDLL(str(journal_artifact))
                cls.cache = ctypes.CDLL(str(cache_artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.cache, cls.journal, cls.library, cls.records, cls.page, *cls.runtimes.values()):
            if os.name == "nt":
                _ctypes.FreeLibrary(library._handle)
            else:
                _ctypes.dlclose(library._handle)
            library._handle = 0
        if os.name == "nt":
            cls.dll_directory.close()
        cls.temp.cleanup()

    def tearDown(self):
        self.runtimes[6].gubid_positioned_file_cleanup()
        self.runtimes[3].gubid_bytes_cleanup()

    def call(self, library_id, operation, *arguments):
        library = {11: self.cache, 12: self.records, 13: self.library}.get(library_id)
        if library is None:
            library = self.runtimes[library_id]
        function = getattr(library, f"gubid_lib_{library_id}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        return function(*arguments, ctypes.byref(result)), result.value

    def buffer(self, size=PAGE_SIZE):
        error, handle = self.call(6, 10, size)
        self.assertEqual(error, 0)
        return handle

    def write(self, buffer, data, offset=0):
        function = self.runtimes[6].gubid_lib_6_fn_20
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(function(buffer, offset, value(data), ctypes.byref(result)), 0)

    def contents(self, buffer, start=0, size=PAGE_SIZE):
        return bytes(self.call(6, 12, buffer, index)[1] for index in range(start, start + size))

    def put(self, page, source, scratch, key, data):
        self.write(source, data)
        return self.call(13, 5, page, key, source, 0, len(data), scratch)

    def get(self, page, destination, key):
        error, length = self.call(13, 3, page, key)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(13, 4, page, key, destination, 3), (0, length))
        return self.contents(destination, 3, length)

    def initialize(self):
        page, source, scratch, destination = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(13, 10, page), (0, 0))
        return page, source, scratch, destination

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/page-map.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.manifests["shared"].read_text())["exports"], list(range(1, 13)))

    def test_insert_replace_delete_and_ordered_iteration(self):
        page, source, scratch, destination = self.initialize()
        values = {8: b"eight", 2**63 - 1: b"high", 1: b"", 3: b"three"}
        for key, data in values.items():
            self.assertEqual(self.put(page, source, scratch, key, data), (0, 1))
        self.assertEqual(self.call(13, 1, page), (0, 4))
        self.assertEqual(self.call(13, 2, page, 99), (0, -1))
        self.assertEqual(self.call(13, 3, page, 99)[0], 16)
        for key, data in values.items():
            self.assertEqual(self.get(page, destination, key), data)
        previous = 0
        for key in sorted(values):
            self.assertEqual(self.call(13, 7, page, previous), (0, key))
            previous = key
        self.assertEqual(self.call(13, 7, page, previous), (0, 0))
        self.assertEqual(self.call(13, 7, page, 2), (0, 3))
        bound = 2**63 - 1
        for key in reversed(sorted(values)):
            self.assertEqual(self.call(13, 9, page, bound), (0, key))
            bound = key - 1
        self.assertEqual(self.call(13, 9, page, bound), (0, 0))
        self.assertEqual(self.call(13, 9, page, 4), (0, 3))
        self.assertEqual(self.put(page, source, scratch, 8, b"updated value"), (0, 0))
        self.assertEqual(self.get(page, destination, 8), b"updated value")
        self.assertEqual(self.call(13, 6, page, 3), (0, 1))
        self.assertEqual(self.call(13, 6, page, 3), (0, 0))
        self.assertEqual(self.call(13, 8, page, scratch), (0, 0))
        self.assertEqual(self.call(13, 7, page, 1), (0, 8))
        self.assertEqual(self.call(13, 1, page), (0, 3))

    def test_invalid_inputs_and_failed_writes_preserve_page(self):
        page, source, scratch, destination = self.initialize()
        self.assertEqual(self.put(page, source, scratch, 1, b"x" * 4039), (0, 1))
        original = self.contents(page)
        for key in (0, -1):
            self.assertEqual(self.call(13, 2, page, key)[0], 18)
            self.assertEqual(self.call(13, 5, page, key, source, 0, 1, scratch)[0], 18)
        self.assertEqual(self.call(13, 7, page, -1)[0], 18)
        self.assertEqual(self.call(13, 9, page, -1)[0], 18)
        self.assertEqual(self.put(page, source, scratch, 2, b"x")[0], 16)
        self.assertEqual(self.call(13, 5, page, 1, source, 0, 4040, scratch)[0], 16)
        self.assertEqual(self.call(13, 5, page, 1, source, -1, 1, scratch)[0], 16)
        self.assertEqual(self.call(13, 5, page, 1, source, 0, 1, source)[0], 16)
        self.assertEqual(self.call(13, 5, page, 1, page, 0, 1, scratch)[0], 16)
        self.assertEqual(self.call(13, 4, page, 1, page, 0)[0], 16)
        self.assertEqual(self.call(13, 4, page, 1, destination, 100)[0], 16)
        self.assertEqual(self.contents(page), original)

    def test_rejects_duplicate_zero_and_short_keys(self):
        page, source, scratch, _ = self.initialize()
        self.assertEqual(self.put(page, source, scratch, 11, b"one"), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 22, b"two"), (0, 1))
        original = self.contents(page)
        first = int.from_bytes(original[32:40], "little")
        second = int.from_bytes(original[48:56], "little")
        for offset, damaged in ((first, bytes(8)), (second, (11).to_bytes(8, "little")),
                                (40, (7).to_bytes(8, "little"))):
            with self.subTest(offset=offset):
                self.write(page, original)
                self.write(page, damaged, offset)
                before = self.contents(page)
                self.assertEqual(self.call(13, 1, page)[0], 17)
                self.assertEqual(self.call(13, 5, page, 33, source, 0, 1, scratch)[0], 17)
                self.assertEqual(self.contents(page), before)

    def test_randomized_reference(self):
        page, source, scratch, destination = self.initialize()
        expected = {}
        rng = random.Random(839)
        for _ in range(180):
            key = rng.randrange(1, 90)
            action = rng.randrange(4)
            if action < 2:
                data = rng.randbytes(rng.randrange(0, 45))
                inserted = key not in expected
                error, result = self.put(page, source, scratch, key, data)
                if error:
                    self.assertEqual(error, 16)
                    self.assertEqual(self.call(13, 8, page, scratch), (0, 0))
                    error, result = self.put(page, source, scratch, key, data)
                self.assertEqual((error, result), (0, int(inserted)))
                expected[key] = data
            elif action == 2:
                self.assertEqual(self.call(13, 6, page, key), (0, int(key in expected)))
                expected.pop(key, None)
            else:
                self.assertEqual(self.call(13, 8, page, scratch), (0, 0))
            self.assertEqual(self.call(13, 1, page), (0, len(expected)))
            if expected:
                probe = rng.choice(list(expected))
                self.assertEqual(self.get(page, destination, probe), expected[probe])
            bound = rng.randrange(0, 90)
            self.assertEqual(self.call(13, 7, page, bound),
                             (0, min((item for item in expected if item > bound), default=0)))
            self.assertEqual(self.call(13, 9, page, bound),
                             (0, max((item for item in expected if item <= bound), default=0)))
        for key, data in expected.items():
            self.assertEqual(self.get(page, destination, key), data)

    def test_partition_and_merge_preserve_inputs_and_order(self):
        page, source, scratch, destination = self.initialize()
        left, right, merged = self.buffer(), self.buffer(), self.buffer()
        expected = {}
        rng = random.Random(37)
        keys = rng.sample(range(1, 250), 32)
        for key in keys:
            data = rng.randbytes(rng.randrange(0, 40))
            self.assertEqual(self.put(page, source, scratch, key, data), (0, 1))
            expected[key] = data
        original = self.contents(page)
        pivot = 120
        self.assertEqual(self.call(13, 11, page, left, right, pivot),
                         (0, sum(key <= pivot for key in expected)))
        self.assertEqual(self.contents(page), original)
        self.assertEqual(self.call(13, 1, left), (0, sum(key <= pivot for key in expected)))
        self.assertEqual(self.call(13, 1, right), (0, sum(key > pivot for key in expected)))
        for key, data in expected.items():
            self.assertEqual(self.get(left if key <= pivot else right, destination, key), data)
            self.assertEqual(self.call(13, 2, right if key <= pivot else left, key), (0, -1))
        left_before, right_before = self.contents(left), self.contents(right)
        self.assertEqual(self.call(13, 12, left, right, merged), (0, len(expected)))
        self.assertEqual(self.contents(left), left_before)
        self.assertEqual(self.contents(right), right_before)
        for key, data in expected.items():
            self.assertEqual(self.get(merged, destination, key), data)
        previous = 0
        for key in sorted(expected):
            self.assertEqual(self.call(13, 7, merged, previous), (0, key))
            previous = key
        self.assertEqual(self.call(13, 7, merged, previous), (0, 0))

    def test_partition_and_merge_reject_aliases_conflicts_and_capacity(self):
        left, source, scratch, _ = self.initialize()
        right, output = self.buffer(), self.buffer()
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.write(output, b"preserve")
        before = self.contents(output)
        self.assertEqual(self.call(13, 11, left, output, output, 1)[0], 16)
        self.assertEqual(self.call(13, 11, left, output, right, 0)[0], 18)
        self.assertEqual(self.call(13, 12, left, right, left)[0], 16)
        self.assertEqual(self.contents(output), before)
        self.assertEqual(self.put(left, source, scratch, 1, b"x"), (0, 1))
        self.assertEqual(self.put(right, source, scratch, 1, b"y"), (0, 1))
        self.assertEqual(self.call(13, 12, left, right, output)[0], 16)
        self.assertEqual(self.contents(output), before)
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        self.assertEqual(self.put(left, source, scratch, 1, b"x" * 2030), (0, 1))
        self.assertEqual(self.put(right, source, scratch, 2, b"y" * 2030), (0, 1))
        self.assertEqual(self.call(13, 12, left, right, output)[0], 16)
        self.assertEqual(self.contents(output), before)

    def test_partition_and_merge_empty_sides(self):
        page, source, scratch, destination = self.initialize()
        left, right, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(13, 11, page, left, right, 1), (0, 0))
        self.assertEqual(self.call(13, 12, left, right, merged), (0, 0))
        self.assertEqual(self.put(page, source, scratch, 5, b""), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 9, b"nine"), (0, 1))
        for pivot, count in ((1, 0), (5, 1), (2**63 - 1, 2)):
            self.assertEqual(self.call(13, 11, page, left, right, pivot), (0, count))
            self.assertEqual(self.call(13, 12, left, right, merged), (0, 2))
            self.assertEqual(self.get(merged, destination, 5), b"")
            self.assertEqual(self.get(merged, destination, 9), b"nine")

    def test_journaled_update_cache_invalidation_and_reopen(self):
        page, source, scratch, destination = self.initialize()
        self.assertEqual(self.put(page, source, scratch, 8, b"old value"), (0, 1))
        old_page = self.contents(page)
        path, temporary = self.root / "map-db", self.root / "map-journal-temp"
        published = self.root / "map-journal"
        path.write_bytes(header(123, 2) + old_page)
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.get(scratch, destination, 8), b"old value")
        self.assertEqual(self.put(page, source, scratch, 8, b"new value"), (0, 0))
        self.assertEqual(self.put(page, source, scratch, 5, b"another"), (0, 1))
        _, indexes = self.call(6, 10, 8)
        self.assertEqual(self.call(6, 13, indexes, 0, 1)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database.value, journal.value, scratch, 123, 456, indexes, page,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
            self.assertEqual(self.get(scratch, destination, 8), b"new value")
            self.assertEqual(self.call(13, 7, scratch, 0), (0, 5))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(path.read_bytes()[PAGE_SIZE:], old_page if error else self.contents(page))
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        read_page = self.page.gubid_lib_9_fn_5
        read_page.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        read_page.restype = ctypes.c_int64
        self.assertEqual(read_page(database.value, 1, scratch, ctypes.byref(result)), 0)
        self.assertEqual(self.get(scratch, destination, 8), b"old value" if error else b"new value")
        self.assertEqual(self.call(13, 1, scratch), (0, 1 if error else 2))
        self.assertEqual(self.call(6, 2, database.value)[0], 0)

    def test_journaled_partition_with_growth_and_cache_invalidation(self):
        page, source, scratch, destination = self.initialize()
        left, right = self.buffer(), self.buffer()
        self.assertEqual(self.put(page, source, scratch, 2, b"left"), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 9, b"right"), (0, 1))
        old_page = self.contents(page)
        self.assertEqual(self.call(13, 11, page, left, right, 5), (0, 1))
        path, temporary = self.root / "partition-db", self.root / "partition-journal-temp"
        published = self.root / "partition-journal"
        path.write_bytes(header(123, 2) + old_page)
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        indexes, replacement = self.buffer(16), self.buffer(PAGE_SIZE * 3)
        self.write(indexes, (0).to_bytes(8, "little") + (1).to_bytes(8, "little"))
        self.write(replacement, header(123, 3))
        self.assertEqual(self.call(6, 15, left, 0, replacement, PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 15, right, 0, replacement, 2 * PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database.value, journal.value, scratch, 123, 457, indexes, replacement, 3,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(11, 6, cache), (0, 3))
            self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
            self.assertEqual(self.get(scratch, destination, 2), b"left")
            self.assertEqual(self.call(11, 3, cache, 2, scratch), (0, 0))
            self.assertEqual(self.get(scratch, destination, 9), b"right")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        expected = (header(123, 2) + old_page if error else
                    header(123, 3) + self.contents(left) + self.contents(right))
        self.assertEqual(path.read_bytes(), expected)

    @unittest.skipIf(os.name == "nt", "Journal publication and automatic recovery are unsupported on Windows")
    def test_interrupted_partition_growth_recovers_original_map(self):
        page, source, scratch, destination = self.initialize()
        left, right = self.buffer(), self.buffer()
        self.assertEqual(self.put(page, source, scratch, 2, b"left"), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 9, b"right"), (0, 1))
        original = header(123, 2) + self.contents(page)
        self.assertEqual(self.call(13, 11, page, left, right, 5), (0, 1))
        path, temporary = self.root / "recovery-map-db", self.root / "recovery-map-temp"
        published = self.root / "recovery-map-journal"
        path.write_bytes(original)
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        indexes, replacement = self.buffer(16), self.buffer(PAGE_SIZE * 3)
        self.write(indexes, (0).to_bytes(8, "little") + (1).to_bytes(8, "little"))
        self.write(replacement, header(123, 3))
        self.assertEqual(self.call(6, 15, left, 0, replacement, PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 15, right, 0, replacement, 2 * PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        publish = self.journal.gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(publish(database.value, journal.value, scratch, 123, 458, indexes,
                                 value(str(self.root).encode()), value(path.name.encode()),
                                 value(temporary.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database.value, 0, replacement, 0, PAGE_SIZE * 2 + 17)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertTrue(published.exists())
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        recover = self.journal.gubid_lib_10_fn_12
        recover.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        self.assertEqual(recover(database.value, scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(result.value, 1)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.get(scratch, destination, 2), b"left")
        self.assertEqual(self.get(scratch, destination, 9), b"right")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertFalse(published.exists())
        self.assertEqual(path.read_bytes(), original)

    def test_journaled_merge_with_shrink_and_cache_invalidation(self):
        page, source, scratch, destination = self.initialize()
        left, right, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.put(page, source, scratch, 2, b"left"), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 9, b"right"), (0, 1))
        self.assertEqual(self.call(13, 11, page, left, right, 5), (0, 1))
        self.assertEqual(self.call(13, 12, left, right, merged), (0, 2))
        original = header(123, 3) + self.contents(left) + self.contents(right)
        path, temporary = self.root / "merge-db", self.root / "merge-journal-temp"
        published = self.root / "merge-journal"
        path.write_bytes(original)
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, cache, 2, scratch), (0, 0))
        indexes, replacement = self.buffer(24), self.buffer(PAGE_SIZE * 2)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in range(3)))
        self.write(replacement, header(123, 2))
        self.assertEqual(self.call(6, 15, merged, 0, replacement, PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_19
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database.value, journal.value, scratch, 123, 459, indexes, replacement, 2,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(11, 6, cache), (0, 2))
            self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
            self.assertEqual(self.get(scratch, destination, 2), b"left")
            self.assertEqual(self.get(scratch, destination, 9), b"right")
            self.assertEqual(self.call(11, 3, cache, 2, scratch)[0], 16)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(path.read_bytes(), original if error else header(123, 2) + self.contents(merged))

    @unittest.skipIf(os.name == "nt", "Journal publication and automatic recovery are unsupported on Windows")
    def test_interrupted_merge_shrink_recovers_both_maps(self):
        page, source, scratch, destination = self.initialize()
        left, right, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.put(page, source, scratch, 2, b"left"), (0, 1))
        self.assertEqual(self.put(page, source, scratch, 9, b"right"), (0, 1))
        self.assertEqual(self.call(13, 11, page, left, right, 5), (0, 1))
        self.assertEqual(self.call(13, 12, left, right, merged), (0, 2))
        original = header(123, 3) + self.contents(left) + self.contents(right)
        path, temporary = self.root / "recovery-merge-db", self.root / "recovery-merge-temp"
        published = self.root / "recovery-merge-journal"
        path.write_bytes(original)
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 2, scratch), (0, 0))
        indexes, replacement = self.buffer(24), self.buffer(PAGE_SIZE * 2)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in range(3)))
        self.write(replacement, header(123, 2))
        self.assertEqual(self.call(6, 15, merged, 0, replacement, PAGE_SIZE, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        publish = self.journal.gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(publish(database.value, journal.value, scratch, 123, 460, indexes,
                                 value(str(self.root).encode()), value(path.name.encode()),
                                 value(temporary.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database.value, 0, replacement, 0, PAGE_SIZE * 2)[0], 0)
        self.assertEqual(self.call(6, 6, database.value, PAGE_SIZE * 2)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        recover = self.journal.gubid_lib_10_fn_12
        recover.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recover.restype = ctypes.c_int64
        self.assertEqual(recover(database.value, scratch, 123, value(str(self.root).encode()),
                                 value(path.name.encode()), value(published.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(result.value, 1)
        error, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.get(scratch, destination, 2), b"left")
        self.assertEqual(self.call(11, 3, cache, 2, scratch), (0, 0))
        self.assertEqual(self.get(scratch, destination, 9), b"right")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertFalse(published.exists())
        self.assertEqual(path.read_bytes(), original)

    def test_static_and_shared_gubid_consumers(self):
        graph = GraphBuilder(self.root / "map-consumer.sqlite")
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)

            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        page = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        source = local(graph.call(10, [integer(10)], library_id=6))
        scratch = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(10, [page()], library_id=13, manifest=self.manifests["static"]))
        statements.append(graph.call(5, [page(), integer(7), source(), integer(0), integer(10), scratch()],
                                     library_id=13, manifest=self.manifests["static"]))
        graph.entry(graph.call(7, [page(), integer(0)], library_id=13, manifest=self.manifests["static"]))
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"map-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "7\n"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "page-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared")
        _, _, _, record_manifest = build_library(
            self.root / "records.sqlite", "records-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[page_manifest])
        _, _, artifact, _ = build_library(
            self.root / "map.sqlite", "map-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[record_manifest])
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
