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
from scripts.generate_two_level import build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class TwoLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        for library, name in ((9, "page"), (10, "journal"), (11, "cache"), (12, "records"),
                              (13, "map"), (14, "routing"), (15, "reader")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.manifests, cls.all_manifests = {}, {}
        for linkage in ("static", "shared"):
            artifacts, manifests = {}, {}
            for name, dependencies in (
                ("page", ()),
                ("journal", ("page",)),
                ("cache", ("page",)),
                ("records", ("page",)),
                ("map", ("records",)),
                ("routing", ("page",)),
                ("reader", ("cache", "map", "routing")),
            ):
                _, _, artifact, manifest = build_library(
                    cls.root / f"{name}.sqlite", f"{name}-{linkage}", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage,
                    libraries=[manifests[item] for item in dependencies])
                artifacts[name], manifests[name] = artifact, manifest
            cls.manifests[linkage] = manifests["reader"]
            cls.all_manifests[linkage] = manifests
            if linkage == "shared":
                dependencies = []
                for dependency in json.loads(manifests["page"].read_text(encoding="utf-8"))["dependencies"]:
                    manifest_path = (manifests["page"].parent / dependency).resolve()
                    document = json.loads(manifest_path.read_text(encoding="utf-8"))
                    source = (manifest_path.parent / document["archive"]).resolve()
                    target = artifacts["reader"].parent / source.name
                    if source != target:
                        shutil.copyfile(source, target)
                    dependencies.append((document["library_id"], target))
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(artifacts["reader"].parent))
                cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
                cls.loaded = {library_id: ctypes.CDLL(str(artifacts[name])) for library_id, name in
                              ((9, "page"), (10, "journal"), (11, "cache"), (12, "records"), (13, "map"),
                               (14, "routing"), (15, "reader"))}

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (*reversed(list(cls.loaded.values())), *cls.runtimes.values()):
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
        library = self.loaded.get(library_id)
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

    def read_locked(self, file_id):
        error, size = self.call(6, 5, file_id)
        self.assertEqual(error, 0)
        read = self.runtimes[6].gubid_lib_6_fn_3
        read.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(Value)]
        read.restype = ctypes.c_int64
        result = Value()
        self.assertEqual(read(file_id, 0, size, ctypes.byref(result)), 0)
        return ctypes.string_at(result.data, result.length)

    def make_tree(self):
        routing, left, right, source, scratch = (self.buffer() for _ in range(5))
        self.assertEqual(self.call(14, 1, routing, 2), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, 3), (0, 0))
        self.assertEqual(self.call(13, 10, left), (0, 0))
        self.assertEqual(self.call(13, 10, right), (0, 0))
        for page, key, data in ((left, 1, b"one"), (left, 50, b""),
                                (right, 51, b"fifty-one"), (right, 99, b"ninety-nine")):
            self.write(source, data)
            self.assertEqual(self.call(13, 5, page, key, source, 0, len(data), scratch), (0, 1))
        path = self.root / f"tree-{self._testMethodName}"
        path.write_bytes(header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        root_buffer, leaf_buffer, destination = self.buffer(), self.buffer(), self.buffer()
        return database.value, cache, root_buffer, leaf_buffer, destination, routing, left, right, source, scratch

    def test_source_registration(self):
        source = json.loads((ROOT / "gubid/data/stdlib/two-level-reader.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        self.assertEqual(json.loads(self.manifests["shared"].read_text())["exports"], [1, 2, 3, 4, 5, 6])

    def test_verify_find_size_and_read_through_small_cache(self):
        database, cache, root, leaf, destination, *_ = self.make_tree()
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        for key, child, data in ((1, 2, b"one"), (50, 2, b""),
                                 (51, 3, b"fifty-one"), (99, 3, b"ninety-nine")):
            self.assertEqual(self.call(15, 2, cache, 1, key, root, leaf), (0, child))
            self.assertEqual(self.call(15, 3, cache, 1, key, root, leaf), (0, len(data)))
            self.assertEqual(self.call(15, 4, cache, 1, key, root, leaf, destination, 0), (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
        self.assertEqual(self.call(15, 2, cache, 1, 42, root, leaf), (0, 0))
        self.assertEqual(self.call(15, 3, cache, 1, 42, root, leaf)[0], 16)
        self.assertEqual(self.call(15, 4, cache, 1, 42, root, leaf, destination, 0)[0], 16)
        self.assertEqual(self.call(15, 2, cache, 1, 0, root, leaf)[0], 18)
        keys = (1, 50, 51, 99)
        for bound in (0, 1, 2, 49, 50, 51, 98, 99, 2**63 - 1):
            self.assertEqual(self.call(15, 5, cache, 1, bound, root, leaf),
                             (0, min((key for key in keys if key > bound), default=0)))
            self.assertEqual(self.call(15, 6, cache, 1, bound, root, leaf),
                             (0, max((key for key in keys if key <= bound), default=0)))
        self.assertEqual(self.call(15, 5, cache, 1, -1, root, leaf)[0], 18)
        self.assertEqual(self.call(15, 6, cache, 1, -1, root, leaf)[0], 18)
        self.assertEqual(self.call(6, 9, database)[0], 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 12)

    def test_aliases_bounds_and_invalid_cache(self):
        _, cache, root, leaf, destination, *_ = self.make_tree()
        for root_index in (-1, 0, 4):
            self.assertEqual(self.call(15, 1, cache, root_index, root, leaf)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, root, root)[0], 16)
        self.assertEqual(self.call(15, 1, cache, 1, cache, leaf)[0], 16)
        self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, root, 0)[0], 16)
        self.assertEqual(self.call(15, 4, cache, 1, 1, root, leaf, destination, PAGE_SIZE)[0], 16)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 12)

    def test_rejects_misrouted_key_and_invalid_child(self):
        database, cache, root, leaf, _, routing, left, _, source, scratch = self.make_tree()
        self.write(source, b"wrong side")
        self.assertEqual(self.call(13, 5, left, 60, source, 0, 10, scratch), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, left, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(15, 2, cache, 1, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(13, 6, left, 60), (0, 1))
        self.assertEqual(self.call(14, 8, routing, 1, 4), (0, 3))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, PAGE_SIZE, routing, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, left, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(14, 8, routing, 1, 1), (0, 4))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, PAGE_SIZE, routing, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 17)

    def test_checks_unselected_leaf_and_accepts_empty_leaves(self):
        database, cache, root, leaf, _, _, _, right, _, scratch = self.make_tree()
        self.assertEqual(self.call(13, 6, right, 51), (0, 1))
        self.assertEqual(self.call(13, 6, right, 99), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 2))
        self.assertEqual(self.call(15, 2, cache, 1, 99, root, leaf), (0, 0))
        self.write(right, b"badmagic")
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 2, cache, 1, 1, root, leaf)[0], 17)

    def test_journaled_leaf_split_refreshes_checked_reader(self):
        database, cache, root, leaf, destination, routing, left, right, _, scratch = self.make_tree()
        original = header(123, 4) + self.contents(routing) + self.contents(left) + self.contents(right)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
        low, high = self.buffer(), self.buffer()
        self.assertEqual(self.call(13, 11, right, low, high, 75), (0, 1))
        self.assertEqual(self.call(14, 6, routing, 1, 75, 4), (0, 0))
        path = self.root / f"tree-{self._testMethodName}"
        temporary, published = self.root / "reader-split-temp", self.root / "reader-split-journal"
        temporary.write_bytes(b"")
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        journal = ctypes.c_int64()
        self.assertEqual(open_file(value(str(temporary).encode()), 1, ctypes.byref(journal)), 0)
        self.assertEqual(self.call(6, 8, journal.value, 2)[0], 0)
        indexes, replacement = self.buffer(24), self.buffer(PAGE_SIZE * 4)
        self.write(indexes, b"".join(index.to_bytes(8, "little") for index in (0, 1, 3)))
        self.write(replacement, header(123, 5))
        for index, buffer in enumerate((routing, low, high), 1):
            self.assertEqual(self.call(6, 15, buffer, 0, replacement, PAGE_SIZE * index, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.loaded[10].gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(database, journal.value, scratch, 123, 462, indexes, replacement, 5,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, 4))
            self.assertEqual(self.call(15, 2, cache, 1, 51, root, leaf), (0, 3))
            self.assertEqual(self.call(15, 2, cache, 1, 99, root, leaf), (0, 4))
            self.assertEqual(self.call(15, 4, cache, 1, 99, root, leaf, destination, 0), (0, 11))
            self.assertEqual(self.contents(destination, 11), b"ninety-nine")
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal.value)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        expected = (original if error else header(123, 5) + self.contents(routing) +
                    self.contents(left) + self.contents(low) + self.contents(high))
        self.assertEqual(path.read_bytes(), expected)

    def test_randomized_reference_across_leaf_ranges(self):
        database, cache, root, leaf, destination, _, left, right, source, scratch = self.make_tree()
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(392)
        candidates = [key for key in range(2, 150) if key not in expected]
        for key in rng.sample(candidates, 25) + [2**63 - 1]:
            data = rng.randbytes(rng.randrange(0, 20))
            self.write(source, data)
            self.assertEqual(self.call(13, 5, left if key <= 50 else right,
                                       key, source, 0, len(data), scratch), (0, 1))
            expected[key] = data
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, left, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, right, 0, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(15, 1, cache, 1, root, leaf), (0, len(expected)))
        previous = 0
        for key in sorted(expected):
            data = expected[key]
            self.assertEqual(self.call(15, 5, cache, 1, previous, root, leaf), (0, key))
            self.assertEqual(self.call(15, 4, cache, 1, key, root, leaf, destination, 0), (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
            previous = key
        self.assertEqual(self.call(15, 5, cache, 1, previous, root, leaf), (0, 0))
        bound = 2**63 - 1
        for key in reversed(sorted(expected)):
            self.assertEqual(self.call(15, 6, cache, 1, bound, root, leaf), (0, key))
            bound = key - 1
        self.assertEqual(self.call(15, 6, cache, 1, bound, root, leaf), (0, 0))

    def test_static_and_shared_gubid_consumers(self):
        database, cache, *_ = self.make_tree()
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        path = self.root / f"tree-{self._testMethodName}"
        graph = GraphBuilder(self.root / "reader-consumer.sqlite")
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

        file_id = local(graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, str(path)), integer(1)], library_id=6))
        scratch = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        root = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        leaf = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        cache_handle = local(graph.call(1, [file_id(), integer(1), integer(123), scratch()],
                                        library_id=11, manifest=self.all_manifests["static"]["cache"]))
        graph.entry(graph.call(1, [cache_handle(), integer(1), root(), leaf()],
                               library_id=15, manifest=self.manifests["static"]))
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"reader-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "4\n"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (
            ("page", ()),
            ("cache", ("page",)),
            ("records", ("page",)),
            ("map", ("records",)),
            ("routing", ("page",)),
            ("reader", ("cache", "map", "routing")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-windows", cc=MINGW, ar=MINGW_AR,
                output_root=self.root / "windows-build", linkage="shared",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
