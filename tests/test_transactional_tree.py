from contextlib import closing
import ctypes
import json
import os
import random
import sqlite3
import subprocess
import unittest

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_transactional_tree import build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_io import Value, value
import tests.test_page_write_set as writes
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class TransactionalTreeTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    make_tree = base.TwoLevelTests.make_tree
    read_locked = base.TwoLevelTests.read_locked
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    open_journal = writes.PageWriteSetTests.open_journal

    @classmethod
    def setUpClass(cls):
        writes.PageWriteSetTests.setUpClass.__func__(cls)
        import_source(19, cls.root / "transactional-tree.sqlite")
        cls.tree_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            _, _, artifact, manifest = build_library(
                cls.root / "transactional-tree.sqlite", f"transactional-tree-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.write_manifests[linkage], manifests["map"], manifests["routing"]])
            cls.tree_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[19] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def setup_tree(self, capacity=2):
        database, cache, root, leaf, destination, routing, left, right, source, scratch = self.make_tree()
        error, write_set = self.call(18, 1, cache, capacity)
        self.assertEqual(error, 0)
        return database, cache, write_set, root, leaf, destination, source, scratch

    def commit_tree(self, write_set, journal, transaction, scratch, indexes, replacements, root, leaf,
                    temporary, published):
        commit = self.loaded[19].gubid_lib_19_fn_9
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        path = self.root / f"tree-{self._testMethodName}"
        error = commit(write_set, journal, transaction, scratch, indexes, replacements, root, leaf,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def test_registration_and_staged_reference(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/transactional-tree.json").read_text(
            encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.tree_manifests["shared"].read_text())["exports"], list(range(1, 10)))
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        original = self.read_locked(database)
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, len(expected)))
        rng = random.Random(19019)
        for iteration in range(45):
            key = rng.choice((1, 2, 50, 51, 52, 99))
            if rng.randrange(3):
                data = rng.randbytes(rng.randrange(24))
                self.write(source, data)
                self.assertEqual(self.call(19, 4, write_set, key, source, 0, len(data), root, leaf, scratch),
                                 (0, 2 if key <= 50 else 3))
                expected[key] = data
            else:
                self.assertEqual(self.call(19, 5, write_set, key, root, leaf),
                                 (0, (2 if key <= 50 else 3) if key in expected else 0))
                expected.pop(key, None)
            self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, len(expected)))
            for probe in (1, 2, 50, 51, 52, 99):
                self.assertEqual(self.call(19, 2, write_set, probe, root, leaf),
                                 (0, (2 if probe <= 50 else 3) if probe in expected else 0))
                if probe in expected:
                    self.assertEqual(self.call(19, 6, write_set, probe, root, leaf), (0, len(expected[probe])))
                    self.assertEqual(self.call(19, 3, write_set, probe, root, leaf, destination, 0),
                                     (0, len(expected[probe])))
                    self.assertEqual(self.contents(destination, len(expected[probe])), expected[probe])
            for bound in (0, 1, 50, 51, 99, 2**63 - 1):
                self.assertEqual(self.call(19, 7, write_set, bound, root, leaf),
                                 (0, min((key for key in expected if key > bound), default=0)))
                self.assertEqual(self.call(19, 8, write_set, bound, root, leaf),
                                 (0, max((key for key in expected if key <= bound), default=0)))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_failed_edit_preserves_staged_tree(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree(capacity=1)
        self.write(source, b"staged")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 6, root, leaf, scratch), (0, 2))
        self.assertEqual(self.call(19, 4, write_set, 51, source, 0, 6, root, leaf, scratch)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(19, 3, write_set, 51, root, leaf, destination, 0), (0, 9))
        self.assertEqual(self.contents(destination, 9), b"fifty-one")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, PAGE_SIZE + 1,
                                   root, leaf, scratch)[0], 16)
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(19, 4, write_set, 2, root, 0, 1, root, leaf, scratch)[0], 16)
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, write_set, 0)[0], 16)
        self.assertEqual(self.call(19, 1, write_set, root, root)[0], 16)
        self.assertEqual(self.call(19, 5, write_set, 0, root, leaf)[0], 18)
        self.assertEqual(self.call(19, 6, write_set, 42, root, leaf)[0], 16)
        self.assertEqual(self.call(19, 7, write_set, -1, root, leaf)[0], 18)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_rejects_staged_corruption_and_out_of_range_keys(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        self.assertEqual(self.call(13, 10, source), (0, 0))
        self.write(destination, b"wrong range")
        self.assertEqual(self.call(13, 5, source, 99, destination, 0, 11, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 2, source), (0, 1))
        self.assertEqual(self.call(19, 1, write_set, root, leaf)[0], 17)
        self.assertEqual(self.call(19, 2, write_set, 99, root, leaf)[0], 17)
        self.assertEqual(self.call(18, 6, write_set, 2), (0, 1))
        self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, source), (0, 1))
        self.assertEqual(self.call(19, 2, write_set, 1, root, leaf)[0], 17)
        self.assertEqual(self.call(18, 6, write_set, 3), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 1))
        self.assertEqual(self.call(19, 1, write_set, root, leaf)[0], 17)
        self.assertEqual(self.call(18, 6, write_set, 1), (0, 1))
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 4))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(19, 1, write_set, root, leaf)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_commit_validates_tree_before_consuming_set(self):
        database, cache, write_set, root, leaf, _, source, _ = self.setup_tree()
        original = self.read_locked(database)
        self.assertEqual(self.call(6, 14, source, 0, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 1, source), (0, 1))
        self.assertEqual(self.commit_tree(write_set, -1, 1902, -1, -1, -1, root, leaf,
                                          "unused", "unused")[0], 17)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(18, 6, write_set, 1), (0, 1))
        self.assertEqual(self.commit_tree(write_set, -1, 1903, -1, -1, -1, root, leaf,
                                          "unused", "unused"), (0, 0))
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipUnless(os.name == "nt", "Windows fail-closed behavior")
    def test_nonempty_commit_fails_closed_on_windows(self):
        database, cache, write_set, root, leaf, _, source, scratch = self.setup_tree()
        original = self.read_locked(database)
        self.write(source, b"staged")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 6, root, leaf, scratch), (0, 2))
        journal = self.open_journal("tree-windows-temp")
        indexes, replacements = self.buffer(8), self.buffer()
        self.assertEqual(self.commit_tree(write_set, journal, 1904, scratch, indexes, replacements, root, leaf,
                                          "tree-windows-temp", "tree-windows-journal")[0], 12)
        self.assertEqual(self.call(18, 3, write_set)[0], 12)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.read_locked(database), original)
        self.assertFalse((self.root / "tree-windows-journal").exists())
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_batch_commit_and_reopen(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        path = self.root / f"tree-{self._testMethodName}"
        self.write(source, b"new")
        for key in (2, 52):
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, 3, root, leaf, scratch)[0], 0)
        self.assertEqual(self.call(19, 5, write_set, 1, root, leaf), (0, 2))
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 5))
        journal = self.open_journal("tree-batch-temp")
        indexes, replacements = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.assertEqual(self.commit_tree(write_set, journal, 1900, scratch, indexes, replacements, root, leaf,
                                          "tree-batch-temp", "tree-batch-journal"), (0, 2))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 5))
        self.assertEqual(self.call(19, 2, write_set, 1, root, leaf), (0, 0))
        for key in (2, 52):
            self.assertEqual(self.call(19, 3, write_set, key, root, leaf, destination, 0), (0, 3))
            self.assertEqual(self.contents(destination, 3), b"new")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication and recovery are unsupported on Windows")
    def test_interrupted_batch_recovers_original_tree(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        path = self.root / f"tree-{self._testMethodName}"
        original = self.read_locked(database)
        self.write(source, b"changed")
        for key in (2, 52):
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, 7, root, leaf, scratch)[0], 0)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 6))
        journal = self.open_journal("tree-interrupt-temp")
        conflict = self.root / "tree-interrupt-journal"
        conflict.write_bytes(b"existing")
        indexes, replacements = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        result = ctypes.c_int64()
        self.assertNotEqual(self.commit_tree(write_set, journal, 1901, scratch, indexes, replacements,
                                             root, leaf, "tree-interrupt-temp", conflict.name)[0], 0)
        self.assertEqual(self.call(19, 1, write_set, root, leaf)[0], 12)
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.contents(indexes, 16), (2).to_bytes(8, "little") + (3).to_bytes(8, "little"))
        conflict.unlink()
        publish = self.runtimes[6].gubid_lib_6_fn_22
        publish.argtypes = [ctypes.c_int64] * 2 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        self.assertEqual(publish(database, journal, value(str(self.root).encode()), value(path.name.encode()),
                                 value(b"tree-interrupt-temp"), value(conflict.name.encode()),
                                 ctypes.byref(result)), 0)
        self.assertEqual(self.call(6, 19, database, 2 * PAGE_SIZE, replacements, 0, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(6, 19, database, 3 * PAGE_SIZE, replacements, PAGE_SIZE, 137), (0, 0))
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
                                 value(path.name.encode()), value(conflict.name.encode()),
                                 ctypes.byref(reopened)), 0)
        self.assertEqual(self.read_locked(reopened.value), original)
        self.assertFalse(conflict.exists())
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 4))
        self.assertEqual(self.call(19, 2, write_set, 2, root, leaf), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_static_and_shared_gubid_consumers(self):
        database, cache, *_ = self.make_tree()
        original = self.read_locked(database)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        path = self.root / f"tree-{self._testMethodName}"
        graph = GraphBuilder(self.root / "transactional-tree-consumer.sqlite")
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

        file_id = local(graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, str(path)), integer(1)], library_id=6))
        root = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        leaf = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        cache = local(graph.call(1, [file_id(), integer(1), integer(123), root()],
                                 library_id=11, manifest=self.all_manifests["static"]["cache"]))
        write_set = local(graph.call(1, [cache(), integer(2)], library_id=18,
                                     manifest=self.write_manifests["static"]))
        total = local(graph.call(1, [write_set(), root(), leaf()], library_id=19,
                                 manifest=self.tree_manifests["static"]))
        statements.append(graph.call(2, [write_set()], library_id=18, manifest=self.write_manifests["static"]))
        statements.append(graph.call(2, [cache()], library_id=11, manifest=self.all_manifests["static"]["cache"]))
        statements.append(graph.call(2, [file_id()], library_id=6))
        graph.entry(total())
        root_node = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), root_node + 5, root_node + 11))
            edges.extend((root_node + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"transactional-tree-consumer-{linkage}", cc=base.CC,
                                      ar=base.AR, output_root=self.root / "consumer-build",
                                      libraries=[self.tree_manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "4\n"), result.stderr)
                self.assertEqual(path.read_bytes(), original)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (
            ("page", ()), ("journal", ("page",)), ("cache", ("page",)),
            ("records", ("page",)), ("map", ("records",)), ("routing", ("page",)),
            ("write-set", ("cache", "journal")), ("transactional-tree", ("write-set", "map", "routing")),
        ):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-windows", cc=base.MINGW, ar=base.MINGW_AR,
                output_root=self.root / "windows-build", linkage="shared",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
