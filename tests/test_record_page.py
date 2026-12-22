import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest
import sqlite3
import subprocess
from contextlib import closing

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_record_page import MAX_SLOTS, build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class RecordPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        import_source(9, cls.root / "page.sqlite")
        import_source(10, cls.root / "journal.sqlite")
        import_source(11, cls.root / "cache.sqlite")
        import_source(12, cls.root / "records.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, page_artifact, page_manifest = build_library(
                cls.root / "page.sqlite", f"page-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, artifact, manifest = build_library(
                cls.root / "records.sqlite", f"records-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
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
                cls.library = ctypes.CDLL(str(artifact))
                cls.journal = ctypes.CDLL(str(journal_artifact))
                cls.cache = ctypes.CDLL(str(cache_artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.cache, cls.journal, cls.library, cls.page, *cls.runtimes.values()):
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
        library = {11: self.cache, 12: self.library}.get(library_id)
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

    def put(self, page, source, data):
        self.write(source, data)
        return self.call(12, 3, page, source, 0, len(data))

    def get(self, page, destination, slot):
        error, length = self.call(12, 4, page, slot)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(12, 5, page, slot, destination, 3), (0, length))
        return self.contents(destination, 3, length)

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/record-page.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        manifest = json.loads(self.manifests["shared"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["exports"], list(range(1, 12)))

    def test_insert_delete_reuse_and_compact(self):
        page, source, destination, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(12, 1, page), (0, 0))
        for index, data in enumerate((b"hello", b"", b"world" * 10)):
            self.assertEqual(self.put(page, source, data), (0, index))
        self.assertEqual(self.call(12, 2, page), (0, 3))
        self.assertEqual(self.get(page, destination, 0), b"hello")
        self.assertEqual(self.get(page, destination, 1), b"")
        self.assertEqual(self.get(page, destination, 2), b"world" * 10)
        self.assertEqual(self.call(12, 6, page, 0), (0, 0))
        self.assertEqual(self.call(12, 11, page, 0), (0, 0))
        self.assertEqual(self.call(12, 11, page, 1), (0, 1))
        self.assertEqual(self.call(12, 11, page, 3)[0], 16)
        self.assertEqual(self.call(12, 11, page, -1)[0], 16)
        self.assertEqual(self.call(12, 4, page, 0)[0], 16)
        self.assertEqual(self.put(page, source, b"replacement"), (0, 0))
        before = self.call(12, 9, page)[1]
        self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
        self.assertEqual(self.call(12, 9, page), (0, before + 5))
        self.assertEqual(self.call(12, 8, page), (0, 3))
        for index, data in enumerate((b"replacement", b"", b"world" * 10)):
            self.assertEqual(self.get(page, destination, index), data)

    def test_full_page_bounds_and_failures_leave_page_unchanged(self):
        page, source, destination, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(12, 1, page), (0, 0))
        payload = b"x" * (PAGE_SIZE - 32 - 16)
        self.assertEqual(self.put(page, source, payload), (0, 0))
        before = self.contents(page)
        self.assertEqual(self.put(page, source, b"x")[0], 16)
        self.assertEqual(self.call(12, 3, page, page, 0, 0)[0], 16)
        self.assertEqual(self.call(12, 3, page, source, -1, 1)[0], 16)
        self.assertEqual(self.call(12, 5, page, 0, destination, 100)[0], 16)
        self.assertEqual(self.call(12, 7, page, page)[0], 16)
        self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(12, 6, page, 0), (0, 0))
        self.assertEqual(self.put(page, source, b"x")[0], 16)
        self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
        self.assertEqual(self.put(page, source, b"x"), (0, 0))
        self.assertEqual(self.get(page, destination, 0), b"x")

    def test_replace_preserves_slot_and_fails_before_mutation(self):
        page, source, destination, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(12, 1, page), (0, 0))
        self.assertEqual(self.put(page, source, b"abcdefghij"), (0, 0))
        self.assertEqual(self.put(page, source, b"other"), (0, 1))
        self.write(source, b"xy")
        self.assertEqual(self.call(12, 10, page, 0, source, 0, 2), (0, 0))
        self.assertEqual(self.get(page, destination, 0), b"xy")
        self.write(source, b"larger than before")
        self.assertEqual(self.call(12, 10, page, 0, source, 0, 18), (0, 0))
        self.assertEqual(self.get(page, destination, 0), b"larger than before")
        self.assertEqual(self.get(page, destination, 1), b"other")
        before = self.contents(page)
        self.assertEqual(self.call(12, 10, page, 0, source, 0, PAGE_SIZE)[0], 16)
        self.assertEqual(self.call(12, 10, page, 0, page, 0, 1)[0], 16)
        self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
        self.assertEqual(self.get(page, destination, 0), b"larger than before")

    def test_rejects_bad_metadata_and_overlapping_records(self):
        page, source = self.buffer(), self.buffer()
        self.assertEqual(self.call(12, 1, page), (0, 0))
        self.assertEqual(self.put(page, source, b"abc"), (0, 0))
        self.assertEqual(self.put(page, source, b"def"), (0, 1))
        original = self.contents(page)
        cases = [
            (0, b"badmagic"),
            (8, (MAX_SLOTS + 1).to_bytes(8, "little")),
            (16, (3).to_bytes(8, "little")),
            (24, (PAGE_SIZE + 1).to_bytes(8, "little")),
            (32, (PAGE_SIZE - 4).to_bytes(8, "little")),
            (40, (PAGE_SIZE).to_bytes(8, "little")),
            (48, (PAGE_SIZE - 3).to_bytes(8, "little")),
        ]
        for offset, corrupt in cases:
            with self.subTest(offset=offset):
                self.write(page, original)
                self.write(page, corrupt, offset)
                damaged = self.contents(page)
                self.assertNotEqual(self.call(12, 2, page)[0], 0)
                self.assertNotEqual(self.call(12, 3, page, source, 0, 1)[0], 0)
                self.assertEqual(self.contents(page), damaged)

    def test_randomized_reference_and_stable_slots(self):
        page, source, destination, scratch = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(12, 1, page), (0, 0))
        records = []
        rng = random.Random(137)
        for _ in range(160):
            live = [i for i, data in enumerate(records) if data is not None]
            action = rng.randrange(5)
            if action < 2:
                data = rng.randbytes(rng.randrange(0, 70))
                expected = next((i for i, item in enumerate(records) if item is None), len(records))
                error, slot = self.put(page, source, data)
                if error:
                    self.assertEqual(error, 16)
                    self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
                    error, slot = self.put(page, source, data)
                self.assertEqual((error, slot), (0, expected))
                if slot == len(records):
                    records.append(data)
                else:
                    records[slot] = data
            elif action == 2 and live:
                slot = rng.choice(live)
                self.assertEqual(self.call(12, 6, page, slot), (0, 0))
                records[slot] = None
            elif action == 3 and live:
                slot = rng.choice(live)
                data = rng.randbytes(rng.randrange(0, 70))
                self.write(source, data)
                error = self.call(12, 10, page, slot, source, 0, len(data))[0]
                if error:
                    self.assertEqual(error, 16)
                    self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
                    error = self.call(12, 10, page, slot, source, 0, len(data))[0]
                self.assertEqual(error, 0)
                records[slot] = data
            else:
                self.assertEqual(self.call(12, 7, page, scratch), (0, 0))
            self.assertEqual(self.call(12, 2, page), (0, sum(item is not None for item in records)))
            for index in rng.sample(live, min(2, len(live))):
                if records[index] is not None:
                    self.assertEqual(self.get(page, destination, index), records[index])
        for index, data in enumerate(records):
            if data is not None:
                self.assertEqual(self.get(page, destination, index), data)

    def test_empty_records_exhaust_and_reuse_slot_directory(self):
        page, source = self.buffer(), self.buffer(0)
        self.assertEqual(self.call(12, 1, page), (0, 0))
        for index in range(MAX_SLOTS):
            self.assertEqual(self.call(12, 3, page, source, 0, 0), (0, index))
        self.assertEqual(self.call(12, 9, page), (0, 0))
        self.assertEqual(self.call(12, 3, page, source, 0, 0)[0], 16)
        self.assertEqual(self.call(12, 6, page, 10), (0, 0))
        self.assertEqual(self.call(12, 3, page, source, 0, 0), (0, 10))
        self.assertEqual(self.call(12, 2, page), (0, MAX_SLOTS))

    def test_page_io_roundtrip_after_reopen(self):
        path = self.root / "records-file"
        path.write_bytes(bytes(PAGE_SIZE))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        page_buffer, source, destination = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(12, 1, page_buffer), (0, 0))
        self.assertEqual(self.put(page_buffer, source, b"saved record"), (0, 0))
        handle = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(handle)), 0)
        transfer = self.page.gubid_lib_9_fn_6
        transfer.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        transfer.restype = ctypes.c_int64
        result = ctypes.c_int64()
        self.assertEqual(transfer(handle.value, 0, page_buffer, ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 2, handle.value)[0], 0)
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(handle)), 0)
        self.assertEqual(self.call(6, 14, page_buffer, 0, PAGE_SIZE, 0)[0], 0)
        transfer = self.page.gubid_lib_9_fn_5
        transfer.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        transfer.restype = ctypes.c_int64
        self.assertEqual(transfer(handle.value, 0, page_buffer, ctypes.byref(result)), 0)
        self.assertEqual(self.get(page_buffer, destination, 0), b"saved record")
        self.assertEqual(self.call(6, 2, handle.value)[0], 0)

    def test_journaled_update_with_explicit_cache_invalidation(self):
        page, source, scratch, destination = (self.buffer() for _ in range(4))
        self.assertEqual(self.call(12, 1, page), (0, 0))
        self.assertEqual(self.put(page, source, b"old"), (0, 0))
        old_page = self.contents(page)
        path, temporary = self.root / "records-db", self.root / "records-journal-temp"
        published = self.root / "records-journal"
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
        _, cache = self.call(11, 1, database.value, 2, 123, scratch)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.get(scratch, destination, 0), b"old")
        self.write(source, b"new value")
        self.assertEqual(self.call(12, 10, page, 0, source, 0, 9), (0, 0))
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
            self.assertEqual(self.get(scratch, destination, 0), b"new value")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(path.read_bytes()[PAGE_SIZE:], old_page if error else self.contents(page))

    def test_static_and_shared_gubid_consumers(self):
        graph = GraphBuilder(self.root / "records-consumer.sqlite")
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
        statements.append(graph.call(1, [page()], library_id=12, manifest=self.manifests["static"]))
        statements.append(graph.call(3, [page(), source(), integer(0), integer(10)],
                                     library_id=12, manifest=self.manifests["static"]))
        graph.entry(graph.call(2, [page()], library_id=12, manifest=self.manifests["static"]))
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"records-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "1\n"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "page-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared")
        _, _, artifact, _ = build_library(
            self.root / "records.sqlite", "records-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[page_manifest])
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
