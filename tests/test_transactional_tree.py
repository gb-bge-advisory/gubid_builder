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
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_transactional_tree import build as generate
from tests.test_bytes import GraphBuilder
from tests.test_page_cache import header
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

    def commit_resized_tree(self, write_set, journal, transaction, scratch, indexes, replacements, page_count,
                            root, leaf, temporary, published):
        commit = self.loaded[19].gubid_lib_19_fn_11
        commit.argtypes = [ctypes.c_int64] * 9 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        path = self.root / f"tree-{self._testMethodName}"
        error = commit(write_set, journal, transaction, scratch, indexes, replacements, page_count, root, leaf,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.encode()), value(published.encode()), ctypes.byref(result))
        return error, result.value

    def stage_split(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        self.write(source, b"staged")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 6, root, leaf, scratch), (0, 2))
        left, right = self.buffer(), self.buffer()
        batch_indexes, batch_images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.assertEqual(self.call(19, 18, write_set, 2, source, 0, 6, root, leaf,
                                   left, right, scratch, batch_indexes, batch_images), (0, 2))
        indexes, replacements = self.buffer(24), self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 5))
        self.assertEqual(self.call(6, 15, right, 0, replacements, 3 * PAGE_SIZE, PAGE_SIZE), (0, 0))
        return database, cache, write_set, root, leaf, destination, scratch, indexes, replacements

    def setup_three_leaf_tree(self, layout):
        routing, source, scratch = self.buffer(), self.buffer(), self.buffer()
        leaves = [self.buffer() for _ in layout]
        self.assertEqual(self.call(14, 1, routing, layout[0]), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 0, 50, layout[1]), (0, 0))
        self.assertEqual(self.call(14, 6, routing, 1, 75, layout[2]), (0, 0))
        for leaf, key, data in zip(leaves, (1, 51, 99), (b"low", b"middle", b"high")):
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.write(source, data)
            self.assertEqual(self.call(13, 5, leaf, key, source, 0, len(data), scratch), (0, 1))
        by_page = {page: self.contents(leaf) for page, leaf in zip(layout, leaves)}
        original = header(123, 5) + self.contents(routing) + b"".join(by_page[p] for p in (2, 3, 4))
        path = self.root / f"tree-{self._testMethodName}"
        path.write_bytes(original)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        error, write_set = self.call(18, 1, cache, 4)
        self.assertEqual(error, 0)
        return database.value, cache, write_set, source, scratch, original

    def test_registration_and_staged_reference(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/transactional-tree.json").read_text(
            encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.tree_manifests["shared"].read_text())["exports"], list(range(1, 22)))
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

    def test_validate_resized_tree_rejects_bad_appended_page(self):
        database, cache, write_set, root, leaf, _, scratch, indexes, replacements = self.stage_split()
        original = self.read_locked(database)
        self.assertEqual(self.call(19, 10, write_set, 5, root, leaf, replacements), (0, 5))
        self.assertEqual(self.call(19, 10, write_set, 4, root, leaf, replacements)[0], 16)
        self.assertEqual(self.call(19, 10, write_set, 5, root, root, replacements)[0], 16)
        self.assertEqual(self.call(6, 14, replacements, 3 * PAGE_SIZE, PAGE_SIZE, 0), (0, 0))
        self.assertEqual(self.call(19, 10, write_set, 5, root, leaf, replacements)[0], 17)
        self.assertEqual(self.commit_resized_tree(write_set, -1, 2401, scratch, indexes, replacements, 5,
                                                  root, leaf, "unused", "unused")[0], 17)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_split_planning_preserves_write_set_on_failure(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        self.write(source, b"staged")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 6, root, leaf, scratch), (0, 2))
        left, right = self.buffer(), self.buffer()
        self.assertEqual(self.call(19, 12, write_set, 2, source, 0, 6, 0,
                                   root, leaf, left, right, scratch)[0], 18)
        self.assertEqual(self.call(19, 12, write_set, 2, source, 0, 6, 2,
                                   root, leaf, left, left, scratch)[0], 16)
        self.assertEqual(self.call(19, 12, write_set, 2, source, -1, 6, 2,
                                   root, leaf, left, right, scratch)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(19, 12, write_set, 90, source, 0, 6, 80,
                                   root, leaf, left, right, scratch), (0, 3))
        self.assertEqual(self.call(14, 3, root, 51), (0, 3))
        self.assertEqual(self.call(14, 3, root, 90), (0, 4))
        self.assertGreaterEqual(self.call(13, 2, left, 51)[1], 0)
        self.assertGreaterEqual(self.call(13, 2, right, 90)[1], 0)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_split_pivot_planner_uses_staged_values(self):
        database, cache, write_set, root, leaf, _, source, scratch = self.setup_tree()
        self.write(source, b"x" * 800)
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 800, root, leaf, scratch), (0, 2))
        lengths = {1: 3, 2: 800, 50: 0}
        for key in (1, 2, 3, 49, 50):
            for size in (0, 200, 1500, 3000):
                proposed = {**lengths, key: size}
                choices = sorted({1, *lengths, key} - {50})
                options = []
                for pivot in choices:
                    left = RECORD_HEADER + sum(SLOT + 8 + n for k, n in proposed.items() if k <= pivot)
                    right = RECORD_HEADER + sum(SLOT + 8 + n for k, n in proposed.items() if k > pivot)
                    if left <= PAGE_SIZE and right <= PAGE_SIZE:
                        options.append((max(left, right), pivot))
                error, pivot = self.call(19, 13, write_set, key, size, root, leaf)
                self.assertEqual((error, pivot), (0, min(options)[1]))
        self.assertEqual(self.call(19, 13, write_set, 3, PAGE_SIZE + 1, root, leaf)[0], 16)
        self.assertEqual(self.call(19, 13, write_set, 3, -1, root, leaf)[0], 16)
        self.assertEqual(self.call(19, 13, write_set, 3, PAGE_SIZE - 1, root, leaf)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_split_staging_failure_preserves_existing_tree(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree(capacity=1)
        original = self.read_locked(database)
        self.write(source, b"before")
        self.assertEqual(self.call(19, 4, write_set, 2, source, 0, 6, root, leaf, scratch), (0, 2))
        left, right, indexes, images = self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE)
        self.write(source, b"after")
        self.assertEqual(self.call(19, 18, write_set, 2, source, 0, 5, root, leaf,
                                   left, right, scratch, indexes, images)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"before")
        self.assertEqual(self.call(19, 18, write_set, 2, source, 0, 5, root, leaf,
                                   left, right, scratch, indexes, root)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_put_selects_in_place_or_split(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        original = self.read_locked(database)
        left, right, batch_indexes, batch_images = self.buffer(), self.buffer(), self.buffer(16), self.buffer(
            2 * PAGE_SIZE)
        self.write(source, b"a" * 3500)
        self.assertEqual(self.call(19, 20, write_set, 1, source, 0, 3500, root, leaf,
                                   left, right, scratch, batch_indexes, batch_images), (0, 0))
        self.assertEqual(self.call(19, 6, write_set, 1, root, leaf), (0, 3500))
        self.write(source, b"b" * 900)
        self.assertEqual(self.call(19, 20, write_set, 2, source, 0, 900, root, leaf,
                                   left, right, scratch, batch_indexes, batch_images), (0, 1))
        indexes, replacements = self.buffer(24), self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 5))
        self.assertEqual(self.call(6, 15, right, 0, replacements, 3 * PAGE_SIZE, PAGE_SIZE), (0, 0))
        self.assertEqual(self.call(19, 10, write_set, 5, root, leaf, replacements), (0, 5))
        journal = self.open_journal("tree-auto-put-temp")
        error, _ = self.commit_resized_tree(write_set, journal, 2601, scratch, indexes, replacements, 5,
                                            root, leaf, "tree-auto-put-temp", "tree-auto-put-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.read_locked(database), original)
        else:
            _, write_set = self.call(18, 1, cache, 1)
            for key, data in ((1, b"a" * 3500), (2, b"b" * 900)):
                self.assertEqual(self.call(19, 3, write_set, key, root, leaf, destination, 0), (0, len(data)))
                self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_fit_checks_use_staged_values_and_do_not_mutate_set(self):
        database, cache, write_set, root, leaf, _, source, scratch = self.setup_tree()
        self.assertEqual(self.call(19, 16, write_set, 2, 20, root, leaf), (0, 1))
        self.assertEqual(self.call(19, 16, write_set, 2, PAGE_SIZE, root, leaf), (0, 0))
        self.assertEqual(self.call(19, 16, write_set, 2, -1, root, leaf)[0], 16)
        self.write(source, b"x" * 2500)
        for key in (1, 51):
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, 2500, root, leaf, scratch)[0], 0)
        right, tail, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(19, 17, write_set, 1, 50, root, leaf, right), (0, 0))
        self.assertEqual(self.call(19, 17, write_set, 1, 51, root, leaf, right), (0, 1))
        self.assertEqual(self.call(19, 17, write_set, 1, 42, root, leaf, right)[0], 16)
        self.assertEqual(self.call(19, 15, write_set, 1, root, leaf, right, tail, merged, 50)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 2))
        self.assertEqual(self.call(19, 6, write_set, 1, root, leaf), (0, 2500))
        self.assertEqual(self.call(19, 6, write_set, 51, root, leaf), (0, 2500))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_put_fit_predicts_actual_staged_updates(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree()
        rng = random.Random(19016)
        for key in range(2, 20):
            size = rng.randrange(80)
            self.write(source, rng.randbytes(size))
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, size, root, leaf, scratch)[0], 0)
        for key in (3, 5, 7, 9):
            self.assertEqual(self.call(19, 5, write_set, key, root, leaf), (0, 2))
        for _ in range(24):
            key = rng.randrange(1, 50)
            size = rng.choice((0, 200, 1000, 3000, 4000))
            error, fits = self.call(19, 16, write_set, key, size, root, leaf)
            self.assertEqual(error, 0)
            self.assertEqual(self.call(18, 4, write_set, 2, destination), (0, 1))
            error, trial = self.call(18, 1, cache, 1)
            self.assertEqual(error, 0)
            self.assertEqual(self.call(18, 5, trial, 2, destination), (0, 1))
            self.write(source, bytes([77]) * size)
            actual, _ = self.call(19, 4, trial, key, source, 0, size, root, leaf, scratch)
            self.assertEqual(actual, 0 if fits else 16, (key, size, fits))
            self.assertEqual(self.call(18, 2, trial), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_merge_planner_preserves_staged_tail_across_physical_orders(self):
        for case, layout in enumerate(((2, 3, 4), (3, 2, 4), (4, 2, 3), (2, 4, 3))):
            with self.subTest(layout=layout):
                database, cache, write_set, source, scratch, original = self.setup_three_leaf_tree(layout)
                root, left, right, tail, merged, destination = (self.buffer() for _ in range(6))
                self.write(source, b"staged")
                self.assertEqual(self.call(19, 4, write_set, 99, source, 0, 6, root, left, scratch),
                                 (0, layout[2]))
                self.assertEqual(self.call(19, 14, write_set, 1, root, left, right, tail, merged),
                                 (0, layout[1]))
                self.assertEqual(self.call(19, 15, write_set, 1, root, left, right, tail, merged, 42)[0], 16)
                self.assertEqual(self.call(19, 15, write_set, 1, root, left, right, tail, merged, 51),
                                 (0, layout[1]))
                self.assertEqual(self.call(18, 3, write_set), (0, 1))
                self.assertEqual(self.call(19, 19, write_set, 1, root, left, right, tail, merged, 51),
                                 (0, layout[1]))
                _, count = self.call(18, 3, write_set)
                indexes, replacements = self.buffer((count + 2) * 8), self.buffer((count + 1) * PAGE_SIZE)
                self.write(replacements, header(123, 4))
                self.assertEqual(self.call(19, 10, write_set, 4, root, left, replacements), (0, 2))
                temporary, published = f"merge-plan-{case}-temp", f"merge-plan-{case}-journal"
                journal = self.open_journal(temporary)
                error, result = self.commit_resized_tree(write_set, journal, 2500 + case, scratch, indexes,
                                                         replacements, 4, root, left, temporary, published)
                self.assertEqual(error, 12 if os.name == "nt" else 0)
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                if error:
                    self.assertEqual(self.read_locked(database), original)
                else:
                    self.assertEqual(result, count)
                    _, write_set = self.call(18, 1, cache, 1)
                    self.assertEqual(self.call(19, 1, write_set, root, left), (0, 2))
                    self.assertEqual(self.call(19, 2, write_set, 51, root, left), (0, 0))
                    self.assertEqual(self.call(19, 3, write_set, 99, root, left, destination, 0), (0, 6))
                    self.assertEqual(self.contents(destination, 6), b"staged")
                    self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(11, 2, cache), (0, 0))
                self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_merge_staging_failure_preserves_existing_tree(self):
        database, cache, write_set, source, scratch, original = self.setup_three_leaf_tree((2, 3, 4))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        _, write_set = self.call(18, 1, cache, 1)
        root, left, right, tail, merged, destination = (self.buffer() for _ in range(6))
        self.write(source, b"staged")
        self.assertEqual(self.call(19, 4, write_set, 99, source, 0, 6, root, left, scratch), (0, 4))
        self.assertEqual(self.call(19, 19, write_set, 1, root, left, right, tail, merged, 51)[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 1))
        self.assertEqual(self.call(19, 3, write_set, 99, root, left, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(19, 2, write_set, 51, root, left), (0, 3))
        self.assertEqual(self.read_locked(database), original)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_delete_uses_preceding_neighbor_for_last_leaf(self):
        database, cache, write_set, source, scratch, original = self.setup_three_leaf_tree((4, 3, 2))
        root, left, right, tail, merged, destination = (self.buffer() for _ in range(6))
        self.assertEqual(self.call(19, 21, write_set, 77, root, left, right, tail, merged), (0, 0))
        self.assertEqual(self.call(18, 3, write_set), (0, 0))
        self.assertEqual(self.call(19, 21, write_set, 99, root, left, right, tail, merged), (0, 2))
        _, count = self.call(18, 3, write_set)
        indexes, replacements = self.buffer((count + 2) * 8), self.buffer((count + 1) * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(19, 10, write_set, 4, root, left, replacements), (0, 2))
        journal = self.open_journal("tree-auto-delete-temp")
        error, _ = self.commit_resized_tree(write_set, journal, 2602, scratch, indexes, replacements, 4,
                                            root, left, "tree-auto-delete-temp", "tree-auto-delete-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.read_locked(database), original)
        else:
            _, write_set = self.call(18, 1, cache, 1)
            self.assertEqual(self.call(19, 2, write_set, 99, root, left), (0, 0))
            for key, data in ((1, b"low"), (51, b"middle")):
                self.assertEqual(self.call(19, 3, write_set, key, root, left, destination, 0), (0, len(data)))
                self.assertEqual(self.contents(destination, len(data)), data)
            self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_delete_keeps_leaves_when_merge_does_not_fit(self):
        database, cache, write_set, root, leaf, _, source, scratch = self.setup_tree()
        self.write(source, b"x" * 2500)
        for key in (1, 51):
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, 2500, root, leaf, scratch)[0], 0)
        right, tail, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(19, 21, write_set, 50, root, leaf, right, tail, merged), (0, 1))
        self.assertEqual(self.call(19, 2, write_set, 50, root, leaf), (0, 0))
        self.assertEqual(self.call(19, 6, write_set, 1, root, leaf), (0, 2500))
        self.assertEqual(self.call(19, 6, write_set, 51, root, leaf), (0, 2500))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_delete_merges_right_neighbor(self):
        database, cache, write_set, root, leaf, _, _, _ = self.setup_tree()
        right, tail, merged = self.buffer(), self.buffer(), self.buffer()
        self.assertEqual(self.call(19, 21, write_set, 1, root, leaf, right, tail, merged), (0, 2))
        _, count = self.call(18, 3, write_set)
        replacements = self.buffer((count + 1) * PAGE_SIZE)
        self.write(replacements, header(123, 3))
        self.assertEqual(self.call(19, 10, write_set, 3, root, leaf, replacements), (0, 3))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    def test_automatic_delete_tries_left_when_right_does_not_fit(self):
        database, cache, write_set, source, scratch, _ = self.setup_three_leaf_tree((2, 3, 4))
        root, left, right, tail, merged = (self.buffer() for _ in range(5))
        for key, size in ((1, 1000), (51, 1500), (99, 2800), (52, 0)):
            self.write(source, b"x" * size)
            self.assertEqual(self.call(19, 4, write_set, key, source, 0, size, root, left, scratch)[0], 0)
        self.assertEqual(self.call(19, 17, write_set, 52, 52, root, left, right), (0, 0))
        self.assertEqual(self.call(19, 17, write_set, 50, 52, root, left, right), (0, 1))
        self.assertEqual(self.call(19, 21, write_set, 52, root, left, right, tail, merged), (0, 2))
        _, count = self.call(18, 3, write_set)
        replacements = self.buffer((count + 1) * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(19, 10, write_set, 4, root, left, replacements), (0, 3))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipIf(os.name == "nt", "Windows journal publication is not implemented")
    def test_automatic_edits_commit_against_reference(self):
        database, cache, write_set, root, leaf, destination, source, scratch = self.setup_tree(capacity=16)
        left, right, tail, merged = (self.buffer() for _ in range(4))
        batch_indexes, batch_images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        expected = {1: b"one", 50: b"", 51: b"fifty-one", 99: b"ninety-nine"}
        rng = random.Random(21021)
        operations = [("put", key, 1600) for key in (2, 3, 4)]
        operations += [("delete", key, 0) for key in (2, 3, 4)]
        operations += [(rng.choice(("put", "put", "delete")), rng.choice((1, 2, 3, 4, 50, 51, 75, 99)),
                        rng.choice((0, 100, 800, 1600))) for _ in range(30)]
        resizes = set()
        for iteration, (operation, key, size) in enumerate(operations):
            with self.subTest(iteration=iteration, operation=operation, key=key):
                if operation == "put":
                    data = rng.randbytes(size)
                    self.write(source, data)
                    error, action = self.call(19, 20, write_set, key, source, 0, size, root, leaf,
                                              left, right, scratch, batch_indexes, batch_images)
                    self.assertEqual(error, 0)
                    expected[key] = data
                    resize = 1 if action == 1 else 0
                else:
                    error, action = self.call(19, 21, write_set, key, root, leaf, right, tail, merged)
                    self.assertEqual(error, 0)
                    self.assertEqual(action == 0, key not in expected)
                    expected.pop(key, None)
                    resize = -1 if action == 2 else 0
                    if action == 0:
                        continue
                _, count = self.call(18, 3, write_set)
                temporary, published = f"auto-edit-{iteration}-temp", f"auto-edit-{iteration}-journal"
                journal = self.open_journal(temporary)
                if resize:
                    resizes.add(resize)
                    _, old_pages = self.call(11, 6, cache)
                    new_pages = old_pages + resize
                    indexes = self.buffer((count + (1 if resize > 0 else 2)) * 8)
                    replacements = self.buffer((count + 1 + (1 if resize > 0 else 0)) * PAGE_SIZE)
                    self.write(replacements, header(123, new_pages))
                    if resize > 0:
                        self.assertEqual(self.call(6, 15, right, 0, replacements,
                                                   (count + 1) * PAGE_SIZE, PAGE_SIZE), (0, 0))
                    self.assertEqual(self.commit_resized_tree(
                        write_set, journal, 3000 + iteration, scratch, indexes, replacements, new_pages,
                        root, leaf, temporary, published), (0, count))
                else:
                    indexes, replacements = self.buffer(count * 8), self.buffer(count * PAGE_SIZE)
                    self.assertEqual(self.commit_tree(write_set, journal, 3000 + iteration, scratch,
                                                      indexes, replacements, root, leaf,
                                                      temporary, published), (0, count))
                self.assertEqual(self.call(18, 2, write_set), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                _, write_set = self.call(18, 1, cache, 16)
                self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, len(expected)))
                for existing, data in expected.items():
                    self.assertEqual(self.call(19, 3, write_set, existing, root, leaf, destination, 0),
                                     (0, len(data)))
                    self.assertEqual(self.contents(destination, len(data)), data)
        self.assertEqual(resizes, {-1, 1})
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        path = self.root / f"tree-{self._testMethodName}"
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, len(expected)))
        for key, data in expected.items():
            self.assertEqual(self.call(19, 3, write_set, key, root, leaf, destination, 0), (0, len(data)))
            self.assertEqual(self.contents(destination, len(data)), data)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

    def test_commit_validated_split_and_merge(self):
        database, cache, write_set, root, leaf, destination, scratch, indexes, replacements = self.stage_split()
        original = self.read_locked(database)
        self.assertEqual(self.call(19, 10, write_set, 5, root, leaf, replacements), (0, 5))
        journal = self.open_journal("tree-split-resize-temp")
        error, result = self.commit_resized_tree(write_set, journal, 2402, scratch, indexes, replacements, 5,
                                                 root, leaf, "tree-split-resize-temp", "tree-split-resize-journal")
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        if error:
            self.assertEqual(self.call(11, 8, cache)[0], 12)
            self.assertEqual(self.read_locked(database), original)
            self.assertEqual(self.call(11, 2, cache), (0, 0))
            self.assertEqual(self.call(6, 2, database)[0], 0)
            return
        self.assertEqual(result, 2)
        _, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 5))
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(18, 4, write_set, 1, root), (0, 0))
        self.assertEqual(self.call(18, 4, write_set, 2, leaf), (0, 0))
        right, merged = self.buffer(), self.buffer()
        self.assertEqual(self.call(18, 4, write_set, 4, right), (0, 0))
        self.assertEqual(self.call(13, 12, leaf, right, merged)[0], 0)
        self.assertEqual(self.call(14, 7, root, 0), (0, 4))
        self.assertEqual(self.call(18, 5, write_set, 1, root), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 2, merged), (0, 1))
        self.assertEqual(self.call(18, 5, write_set, 4, right), (0, 1))
        indexes, replacements = self.buffer(40), self.buffer(4 * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(19, 10, write_set, 4, root, leaf, replacements), (0, 5))
        journal = self.open_journal("tree-merge-reject-temp")
        self.assertEqual(self.commit_resized_tree(write_set, journal, 2403, scratch, indexes, replacements, 4,
                                                  root, leaf, "tree-merge-reject-temp",
                                                  "tree-merge-reject-journal")[0], 16)
        self.assertEqual(self.call(18, 3, write_set), (0, 3))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(18, 6, write_set, 4), (0, 1))
        indexes, replacements = self.buffer(32), self.buffer(3 * PAGE_SIZE)
        self.write(replacements, header(123, 4))
        self.assertEqual(self.call(19, 10, write_set, 4, root, leaf, replacements), (0, 5))
        journal = self.open_journal("tree-merge-resize-temp")
        self.assertEqual(self.commit_resized_tree(write_set, journal, 2403, scratch, indexes, replacements, 4,
                                                  root, leaf, "tree-merge-resize-temp",
                                                  "tree-merge-resize-journal"), (0, 2))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
        path = self.root / f"tree-{self._testMethodName}"
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        reopened = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(reopened)), 0)
        self.assertEqual(self.call(6, 8, reopened.value, 2)[0], 0)
        error, cache = self.call(11, 1, reopened.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        _, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(self.call(19, 1, write_set, root, leaf), (0, 5))
        self.assertEqual(self.call(19, 3, write_set, 2, root, leaf, destination, 0), (0, 6))
        self.assertEqual(self.contents(destination, 6), b"staged")
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, reopened.value)[0], 0)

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
