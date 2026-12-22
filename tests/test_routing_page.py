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
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
from scripts.generate_routing_page import MAGIC, MAX_ENTRIES, MAX_KEY, build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class RoutingPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        for library, name in ((9, "page"), (10, "journal"), (11, "cache"),
                              (12, "records"), (13, "map"), (14, "routing")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, page_artifact, page_manifest = build_library(
                cls.root / "page.sqlite", f"page-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, artifact, manifest = build_library(
                cls.root / "routing.sqlite", f"routing-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
            cls.manifests[linkage] = manifest
            if linkage == "shared":
                _, _, record_artifact, record_manifest = build_library(
                    cls.root / "records.sqlite", "records-shared", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
                _, _, map_artifact, _ = build_library(
                    cls.root / "map.sqlite", "map-shared", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage, libraries=[record_manifest])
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
                cls.maps = ctypes.CDLL(str(map_artifact))
                cls.library = ctypes.CDLL(str(artifact))
                cls.journal = ctypes.CDLL(str(journal_artifact))
                cls.cache = ctypes.CDLL(str(cache_artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.cache, cls.journal, cls.library, cls.maps, cls.records,
                        cls.page, *cls.runtimes.values()):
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
        library = {11: self.cache, 12: self.records, 13: self.maps, 14: self.library}.get(library_id)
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

    def contents(self, buffer, size=PAGE_SIZE):
        return bytes(self.call(6, 12, buffer, index)[1] for index in range(size))

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/routing-page.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.manifests["shared"].read_text())["exports"], list(range(1, 9)))

    def test_route_split_merge_and_replace(self):
        page = self.buffer()
        self.assertEqual(self.call(14, 1, page, 2), (0, 0))
        self.assertEqual(self.call(14, 3, page, MAX_KEY), (0, 2))
        self.assertEqual(self.call(14, 6, page, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(14, 6, page, 1, 100, 4), (0, 0))
        self.assertEqual(self.call(14, 6, page, 0, 20, 5), (0, 0))
        self.assertEqual(self.call(14, 2, page), (0, 4))
        for key, child in ((1, 2), (20, 2), (21, 5), (50, 5), (51, 3), (100, 3), (101, 4), (MAX_KEY, 4)):
            self.assertEqual(self.call(14, 3, page, key), (0, child))
        self.assertEqual([self.call(14, 4, page, i)[1] for i in range(4)], [20, 50, 100, MAX_KEY])
        self.assertEqual([self.call(14, 5, page, i)[1] for i in range(4)], [2, 5, 3, 4])
        self.assertEqual(self.call(14, 8, page, 1, 8), (0, 5))
        self.assertEqual(self.call(14, 8, page, 1, 8), (0, 8))
        self.assertEqual(self.call(14, 7, page, 1), (0, 3))
        self.assertEqual(self.call(14, 3, page, 100), (0, 8))
        self.assertEqual(self.call(14, 2, page), (0, 3))

    def test_invalid_inputs_and_corruption_fail_before_changes(self):
        page, small = self.buffer(), self.buffer(17)
        self.assertEqual(self.call(14, 1, small, 2)[0], 16)
        for child in (0, -1, MAX_PAGES):
            self.assertEqual(self.call(14, 1, page, child)[0], 18)
        self.assertEqual(self.call(14, 1, page, 2), (0, 0))
        self.assertEqual(self.call(14, 6, page, 0, 50, 3), (0, 0))
        original = self.contents(page)
        for args in ((-1, 20, 4), (2, 20, 4), (0, 0, 4), (0, 50, 4),
                     (1, 50, 4), (1, MAX_KEY, 4), (0, 20, 3), (0, 20, MAX_PAGES)):
            self.assertNotEqual(self.call(14, 6, page, *args)[0], 0)
            self.assertEqual(self.contents(page), original)
        self.assertEqual(self.call(14, 3, page, 0)[0], 18)
        self.assertEqual(self.call(14, 7, page, 1)[0], 16)
        self.assertEqual(self.call(14, 8, page, 0, 3)[0], 16)
        self.assertEqual(self.contents(page), original)
        cases = ((0, b"badmagic"), (8, (0).to_bytes(8, "little")),
                 (8, (MAX_ENTRIES + 1).to_bytes(8, "little")), (16, (1).to_bytes(8, "little")),
                 (32, (0).to_bytes(8, "little")), (48, (49).to_bytes(8, "little")),
                 (48, (MAX_KEY - 1).to_bytes(8, "little")), (40, (3).to_bytes(8, "little")),
                 (56, (MAX_PAGES).to_bytes(8, "little")))
        for offset, damaged in cases:
            with self.subTest(offset=offset, value=damaged):
                self.write(page, original)
                self.write(page, damaged, offset)
                before = self.contents(page)
                self.assertNotEqual(self.call(14, 2, page)[0], 0)
                self.assertNotEqual(self.call(14, 6, page, 0, 20, 4)[0], 0)
                self.assertEqual(self.contents(page), before)

    def test_full_entry_directory_and_reuse(self):
        page = self.buffer()
        data = bytearray(PAGE_SIZE)
        data[:8] = MAGIC
        data[8:16] = MAX_ENTRIES.to_bytes(8, "little")
        for index in range(MAX_ENTRIES):
            upper = index + 1 if index < MAX_ENTRIES - 1 else MAX_KEY
            data[32 + index * 16:40 + index * 16] = upper.to_bytes(8, "little")
            data[40 + index * 16:48 + index * 16] = (index + 2).to_bytes(8, "little")
        self.write(page, data)
        self.assertEqual(self.call(14, 2, page), (0, MAX_ENTRIES))
        before = self.contents(page)
        self.assertEqual(self.call(14, 6, page, MAX_ENTRIES - 1, 1000, 500)[0], 16)
        self.assertEqual(self.contents(page), before)
        self.assertEqual(self.call(14, 7, page, 0), (0, 3))
        self.assertEqual(self.call(14, 6, page, MAX_ENTRIES - 2, 1000, 500), (0, 0))
        self.assertEqual(self.call(14, 2, page), (0, MAX_ENTRIES))

    def test_randomized_routing_reference(self):
        page = self.buffer()
        self.assertEqual(self.call(14, 1, page, 2), (0, 0))
        entries = [(MAX_KEY, 2)]
        next_child = 3
        rng = random.Random(841)
        for _ in range(150):
            action = rng.randrange(3)
            if action == 0:
                pivot = rng.randrange(1, 300)
                index = next(i for i, (upper, _) in enumerate(entries) if pivot <= upper)
                lower = entries[index - 1][0] if index else 0
                upper, child = entries[index]
                if lower < pivot < upper:
                    self.assertEqual(self.call(14, 6, page, index, pivot, next_child), (0, 0))
                    entries[index:index + 1] = [(pivot, child), (upper, next_child)]
                    next_child += 1
            elif action == 1 and len(entries) > 1:
                index = rng.randrange(len(entries) - 1)
                removed = entries[index + 1][1]
                self.assertEqual(self.call(14, 7, page, index), (0, removed))
                entries[index:index + 2] = [(entries[index + 1][0], entries[index][1])]
            else:
                index = rng.randrange(len(entries))
                old = entries[index][1]
                self.assertEqual(self.call(14, 8, page, index, next_child), (0, old))
                entries[index] = (entries[index][0], next_child)
                next_child += 1
            self.assertEqual(self.call(14, 2, page), (0, len(entries)))
            for key in (1, rng.randrange(1, 301), MAX_KEY):
                expected = next(child for upper, child in entries if key <= upper)
                self.assertEqual(self.call(14, 3, page, key), (0, expected))

    def test_journaled_routing_and_leaf_split_with_growth(self):
        routing, leaf, left, right, source, scratch, destination = (self.buffer() for _ in range(7))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        for key, data in ((2, b"left"), (9, b"right")):
            self.write(source, data)
            self.assertEqual(self.call(13, 5, leaf, key, source, 0, len(data), scratch), (0, 1))
        original = header(123, 3) + self.contents(routing) + self.contents(leaf)
        path, temporary = self.root / "routing-db", self.root / "routing-journal-temp"
        published = self.root / "routing-journal"
        path.write_bytes(original)
        temporary.write_bytes(b"")
        self.assertEqual(self.call(13, 11, leaf, left, right, 5), (0, 1))
        self.assertEqual(self.call(14, 6, routing, 0, 5, 3), (0, 0))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database, journal = ctypes.c_int64(), ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 3, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.call(14, 3, scratch, 9), (0, 2))
        indexes, replacement = self.buffer(24), self.buffer(PAGE_SIZE * 4)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in range(3)))
        self.write(replacement, header(123, 4))
        for index, buffer in enumerate((routing, left, right), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, PAGE_SIZE * index, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database.value, journal.value, scratch, 123, 461, indexes, replacement, 4,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(11, 6, cache), (0, 4))
            for key, child, expected in ((2, 2, b"left"), (9, 3, b"right")):
                self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 0)
                self.assertEqual(self.call(14, 3, scratch, key), (0, child))
                self.assertEqual(self.call(11, 3, cache, child, scratch)[0], 0)
                self.assertEqual(self.call(13, 4, scratch, key, destination, 0), (0, len(expected)))
                self.assertEqual(self.contents(destination, len(expected)), expected)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        expected = (original if error else header(123, 4) + self.contents(routing) +
                    self.contents(left) + self.contents(right))
        self.assertEqual(path.read_bytes(), expected)

    def test_static_and_shared_gubid_consumers(self):
        graph = GraphBuilder(self.root / "routing-consumer.sqlite")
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
        statements.append(graph.call(1, [page(), integer(2)], library_id=14, manifest=self.manifests["static"]))
        statements.append(graph.call(6, [page(), integer(0), integer(5), integer(3)],
                                     library_id=14, manifest=self.manifests["static"]))
        graph.entry(graph.call(3, [page(), integer(9)], library_id=14, manifest=self.manifests["static"]))
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"routing-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "3\n"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "page-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared")
        _, _, artifact, _ = build_library(
            self.root / "routing.sqlite", "routing-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[page_manifest])
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
