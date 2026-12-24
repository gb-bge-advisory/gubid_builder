import bisect
import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import (HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE,
                                  empty_leaf, insert_leaf, read_leaf, split_leaf)
from gubid.adjacency_root import empty_root, insert_root, read_root
from gubid.adjacency_tree import delete_tree, insert_tree, stage_indexed_edge, validate_indexes, validate_tree
from gubid.helper import inspect_function
from gubid.native_build import _build_catalog_libraries
from gubid.native_bitmap_directory import _rooted_indexed_graph_edges_page
from gubid.edge_page import edge_page_key
from scripts.generate_adjacency_tree import build as generate
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AdjacencyTreeTests(unittest.TestCase):
    def key(self, kind, value):
        return (outgoing_key(value, 0, -value) if kind == OUTGOING else
                incoming_key(value + 1, 0, 0, -value))

    def tree(self, kind):
        page = empty_leaf(kind)
        for value in range(10):
            page, _ = insert_leaf(page, self.key(kind, value))
        first, rest = split_leaf(page, 4)
        second, third = split_leaf(rest, 3)
        root = empty_root(kind)
        for minimum, child in ((self.key(kind, 0), 9), (self.key(kind, 4), 12), (self.key(kind, 7), 15)):
            root = insert_root(root, minimum, child)
        return root, {9: first, 12: second, 15: third}

    def test_valid_empty_and_multi_leaf_trees(self):
        for kind in (OUTGOING, INCOMING):
            self.assertEqual(validate_tree(empty_root(kind), {}), {"children": 0, "keys": 0})
            root, leaves = self.tree(kind)
            self.assertEqual(validate_tree(root, leaves), {"children": 3, "keys": 10})

    def test_rejects_missing_extra_empty_wrong_kind_and_invalid_ranges(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            with self.assertRaises(ValueError):
                validate_tree(root, {9: leaves[9], 12: leaves[12]})
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {17: leaves[9]})
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: empty_leaf(kind)})
            other = INCOMING if kind == OUTGOING else OUTGOING
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: empty_leaf(other)})
            changed, _ = insert_leaf(leaves[9], self.key(kind, 5))
            with self.assertRaisesRegex(ValueError, "range"):
                validate_tree(root, leaves | {9: changed})
            changed, _ = insert_leaf(leaves[12], self.key(kind, 3))
            with self.assertRaisesRegex(ValueError, "separator"):
                validate_tree(root, leaves | {12: changed})
            bad = bytearray(leaves[12])
            bad[0] = 0
            with self.assertRaises(ValueError):
                validate_tree(root, leaves | {12: bytes(bad)})
            self.assertEqual(read_root(root)[1][1][1], 12)

    def test_seeded_insertions_split_and_update_minima(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = empty_root(kind), {}
            reference = set()
            values = list(range(400))
            random.Random(20261227).shuffle(values)
            for value in values + values[:10]:
                key = self.key(kind, value)
                previous_root, previous_leaves = root, leaves
                available = max(leaves, default=0) + 1
                root, leaves, inserted, used = insert_tree(root, leaves, key, available)
                self.assertEqual(inserted, key not in reference)
                if not inserted:
                    self.assertIs(root, previous_root)
                    self.assertIs(leaves, previous_leaves)
                    self.assertIsNone(used)
                if used is not None:
                    self.assertEqual(used, available)
                reference.add(key)
                self.assertEqual(validate_tree(root, leaves)["keys"], len(reference))
            self.assertGreater(len(leaves), 1)
            actual = [key for _, child in read_root(root)[1] for key in read_leaf(leaves[child])[1]]
            self.assertEqual(actual, sorted(reference))
            smaller = (outgoing_key(0, -1, 0) if kind == OUTGOING else
                       incoming_key(1, 0, -1, 0))
            root, leaves, inserted, used = insert_tree(root, leaves, smaller)
            self.assertTrue(inserted)
            self.assertIsNone(used)
            self.assertEqual(read_root(root)[1][0][0], smaller)
            self.assertEqual(validate_tree(root, leaves)["keys"], len(reference) + 1)

    def test_insert_rejects_missing_or_invalid_allocations_and_full_root(self):
        for kind in (OUTGOING, INCOMING):
            root = empty_root(kind)
            key = self.key(kind, 1)
            for candidate in (None, 0, -1, True, 2**63):
                with self.assertRaises(ValueError):
                    insert_tree(root, {}, key, candidate)
            root, leaves, _, _ = insert_tree(root, {}, key, 1)
            with self.assertRaises(ValueError):
                insert_tree(root, leaves, key, 1)
            before_root, before_leaves = root, dict(leaves)
            with self.assertRaises(ValueError):
                insert_tree(root, leaves, b"bad", 2)
            self.assertEqual((root, leaves), (before_root, before_leaves))

            capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
            page = empty_leaf(kind)
            for value in range(capacity):
                page, _ = insert_leaf(page, self.key(kind, value))
            root = insert_root(empty_root(kind), self.key(kind, 0), 1)
            leaves = {1: page}
            before = dict(leaves)
            with self.assertRaisesRegex(ValueError, "required"):
                insert_tree(root, leaves, self.key(kind, capacity))
            self.assertEqual(leaves, before)
            smaller = (outgoing_key(0, -1, 0) if kind == OUTGOING else
                       incoming_key(1, 0, -1, 0))
            split_root, split_leaves, inserted, used = insert_tree(root, leaves, smaller, 2)
            self.assertTrue(inserted)
            self.assertEqual(used, 2)
            self.assertEqual(read_root(split_root)[1][0][0], smaller)
            self.assertEqual(validate_tree(split_root, split_leaves)["keys"], capacity + 1)
            self.assertEqual(leaves, before)

            max_children = (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8)
            for child in range(2, max_children + 1):
                minimum = self.key(kind, 1000 + child)
                leaf, _ = insert_leaf(empty_leaf(kind), minimum)
                root = insert_root(root, minimum, child)
                leaves[child] = leaf
            before_root, before_leaves = root, dict(leaves)
            with self.assertRaisesRegex(ValueError, "routing page is full"):
                insert_tree(root, leaves, self.key(kind, capacity), max_children + 1)
            self.assertEqual((root, leaves), (before_root, before_leaves))

    def test_seeded_deletions_reclaim_empty_leaves_and_preserve_missing(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            reference = {self.key(kind, value) for value in range(10)}
            values = list(range(10))
            random.Random(20261228).shuffle(values)
            for value in values:
                before_root, before_leaves = root, leaves
                key = self.key(kind, value)
                root, leaves, deleted, released = delete_tree(root, leaves, key)
                self.assertTrue(deleted)
                self.assertIn(key, reference)
                reference.remove(key)
                if released is not None:
                    self.assertIn(released, before_leaves)
                    self.assertNotIn(released, leaves)
                self.assertEqual(validate_tree(root, leaves)["keys"], len(reference))
                actual = [item for _, child in read_root(root)[1]
                          for item in read_leaf(leaves[child])[1]]
                self.assertEqual(actual, sorted(reference))
                self.assertIn(key, [item for _, child in read_root(before_root)[1]
                                    for item in read_leaf(before_leaves[child])[1]])
                same_root, same_leaves, deleted, released = delete_tree(root, leaves, key)
                self.assertFalse(deleted)
                self.assertIsNone(released)
                self.assertIs(same_root, root)
                self.assertIs(same_leaves, leaves)
            self.assertEqual(root, empty_root(kind))
            self.assertEqual(leaves, {})
            with self.assertRaises(ValueError):
                delete_tree(root, leaves, b"bad")
            with self.assertRaises(ValueError):
                delete_tree(root, {9: empty_leaf(kind)}, self.key(kind, 1))

    def test_primary_edge_and_both_index_consistency(self):
        rng = random.Random(20261229)
        rows = [{"id": edge, "source_id": rng.randrange(8), "target_id": rng.randrange(1, 9),
                 "position": rng.choice((-(2**63), -1, 0, 1, 2**63 - 1))}
                for edge in range(-120, 120)]
        roots, mappings = {}, {}
        for kind in (OUTGOING, INCOMING):
            root, leaves = empty_root(kind), {}
            for row in rows:
                key = (outgoing_key(row["source_id"], row["position"], row["id"])
                       if kind == OUTGOING else
                       incoming_key(row["target_id"], row["source_id"], row["position"], row["id"]))
                root, leaves, _, _ = insert_tree(root, leaves, key, max(leaves, default=0) + 1)
            roots[kind], mappings[kind] = root, leaves
        args = (roots[OUTGOING], mappings[OUTGOING], roots[INCOMING], mappings[INCOMING])
        self.assertEqual(validate_indexes(*args, iter(rows), max_edges=len(rows)), len(rows))
        with self.assertRaisesRegex(ValueError, "limit"):
            validate_indexes(*args, iter(rows), max_edges=len(rows) - 1)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_indexes(*args, rows + [rows[0]], max_edges=len(rows) + 1)
        with self.assertRaises(ValueError):
            validate_indexes(*args, rows, max_edges=True)
        with self.assertRaises(ValueError):
            validate_indexes(*args, rows + [{"id": 200}], max_edges=len(rows) + 1)
        with self.assertRaises(ValueError):
            validate_indexes(*args, rows + [rows[0] | {"id": 200, "target_id": 0}],
                             max_edges=len(rows) + 1)
        with self.assertRaisesRegex(ValueError, "directions"):
            validate_indexes(roots[INCOMING], mappings[INCOMING], roots[OUTGOING], mappings[OUTGOING],
                             rows, max_edges=len(rows))
        first = rows[0]
        removed = incoming_key(first["target_id"], first["source_id"], first["position"], first["id"])
        root, leaves, _, _ = delete_tree(roots[INCOMING], mappings[INCOMING], removed)
        with self.assertRaisesRegex(ValueError, "do not match"):
            validate_indexes(roots[OUTGOING], mappings[OUTGOING], root, leaves, rows, max_edges=len(rows))
        extra = outgoing_key(0, 0, 999)
        root, leaves, _, _ = insert_tree(roots[OUTGOING], mappings[OUTGOING], extra,
                                         max(mappings[OUTGOING]) + 1)
        with self.assertRaisesRegex(ValueError, "do not match"):
            validate_indexes(root, leaves, roots[INCOMING], mappings[INCOMING], rows, max_edges=len(rows))
        self.assertEqual(validate_indexes(empty_root(OUTGOING), {}, empty_root(INCOMING), {}, [], max_edges=0), 0)

    def test_private_primary_and_index_edge_edits(self):
        state = (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {})
        edge = {"id": -1, "source_id": 0, "target_id": 2, "position": 0, "kind": 7}
        before = state
        result = stage_indexed_edge(*state, -1, edge, out_child=9, in_child=10, max_edges=2)
        state, allocated, released = result[:5], result[5], result[6]
        self.assertEqual((allocated, released), ({9, 10}, set()))
        self.assertEqual(before, (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {}))
        self.assertEqual(validate_indexes(*state[:4], state[4].values(), max_edges=2), 1)
        self.assertIsNot(state[4][-1], edge)
        changed = edge | {"source_id": 1, "target_id": 3, "position": -10}
        result = stage_indexed_edge(*state, -1, changed, max_edges=2)
        state = result[:5]
        self.assertEqual(result[5:], (set(), set()))
        self.assertEqual(set(state[1]), {9})
        self.assertEqual(set(state[3]), {10})
        self.assertEqual(validate_indexes(*state[:4], state[4].values(), max_edges=2), 1)
        second = {"id": 0, "source_id": 0, "target_id": 3, "position": 1, "kind": 8}
        result = stage_indexed_edge(*state, 0, second, max_edges=2)
        state = result[:5]
        self.assertEqual(result[5:], (set(), set()))
        self.assertEqual(validate_indexes(*state[:4], state[4].values(), max_edges=2), 2)
        unchanged = state
        with self.assertRaisesRegex(ValueError, "limit"):
            stage_indexed_edge(*state, 1, second | {"id": 1}, max_edges=2)
        with self.assertRaises(ValueError):
            stage_indexed_edge(*state, 0, second | {"id": True}, max_edges=2)
        with self.assertRaises(ValueError):
            stage_indexed_edge(*state, 0, second, out_child=10, max_edges=2)
        self.assertEqual(state, unchanged)
        state = stage_indexed_edge(*state, -1, None, max_edges=2)[:5]
        result = stage_indexed_edge(*state, 0, None, max_edges=2)
        self.assertEqual(result[5:], (set(), {9, 10}))
        self.assertEqual(result[:5], (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {}))
        self.assertEqual(stage_indexed_edge(*result[:5], 0, None, max_edges=0)[5:], (set(), set()))
        empty = (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {})
        with self.assertRaisesRegex(ValueError, "required"):
            stage_indexed_edge(*empty, -1, edge, out_child=9, max_edges=1)
        self.assertEqual(empty, (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {}))

    def test_indexed_edit_preserves_inputs_when_second_index_split_fails(self):
        state = (empty_root(OUTGOING), {}, empty_root(INCOMING), {}, {})
        capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[INCOMING]
        for value in range(capacity):
            edge = {"id": value, "source_id": 0, "target_id": 1, "position": value}
            state = stage_indexed_edge(*state, value, edge, out_child=1000 + value,
                                       in_child=2000 + value, max_edges=capacity + 1)[:5]
        original = (state[0], dict(state[1]), state[2], dict(state[3]),
                    {key: dict(row) for key, row in state[4].items()})
        edge = {"id": capacity, "source_id": 0, "target_id": 1, "position": capacity}
        with self.assertRaisesRegex(ValueError, "required"):
            stage_indexed_edge(*state, capacity, edge, max_edges=capacity + 1)
        self.assertEqual(state, original)
        result = stage_indexed_edge(*state, capacity, edge, in_child=9999, max_edges=capacity + 1)
        self.assertEqual(result[5:], ({9999}, set()))
        self.assertEqual(validate_indexes(*result[:4], result[4].values(), max_edges=capacity + 1), capacity + 1)
        self.assertEqual(state, original)

    def test_seeded_indexed_pages_match_sorted_graph_reference(self):
        rng = random.Random(20261230)
        edge_ids = [-(2**63), -1, 0, 2**63 - 1, *range(1, 247)]
        extremes = (-(2**63), -1, 0, 1, 2**63 - 1)
        rows = [{"id": edge, "source_id": rng.randrange(5), "target_id": rng.randrange(1, 6),
                 "position": rng.choice(extremes), "kind": rng.choice((1, 2))}
                for edge in edge_ids]
        by_id = {row["id"]: row for row in rows}
        views = {}
        for kind in (OUTGOING, INCOMING):
            root, leaves = empty_root(kind), {}
            for row in rows:
                key = (outgoing_key(row["source_id"], row["position"], row["id"])
                       if kind == OUTGOING else
                       incoming_key(row["target_id"], row["source_id"], row["position"], row["id"]))
                root, leaves, _, _ = insert_tree(root, leaves, key, max(leaves, default=0) + 1)
            views[kind] = root, leaves

        def lookup(_runtime, _write_set, normalized, **_kwargs):
            return [dict(by_id[item[1]]) if item[1] in by_id else None for item in normalized]

        with patch("gubid.native_bitmap_directory._get_validated_rooted_bitmap_value", return_value=b"node"), \
             patch("gubid.native_bitmap_directory._get_validated_rooted_catalog_rows", side_effect=lookup):
            for _ in range(250):
                incoming = bool(rng.randrange(2))
                node = rng.randrange(1, 6) if incoming else rng.randrange(5)
                kind = rng.choice((None, 1, 2))
                limit = rng.randrange(1, 8)
                matching = sorted((row for row in rows if row["target_id" if incoming else "source_id"] == node
                                   and (kind is None or row["kind"] == kind)),
                                  key=lambda row: edge_page_key(row, incoming))
                cursor = edge_page_key(rng.choice(matching), incoming) if matching and rng.randrange(2) else None
                eligible = [row for row in matching if cursor is None or edge_page_key(row, incoming) >= cursor]
                endpoint = "source_id" if incoming else "target_id"
                expected = [{name: row[name] for name in ("id", endpoint, "kind", "position")}
                            for row in eligible[:limit]]
                next_cursor = edge_page_key(eligible[limit], incoming) if len(eligible) > limit else None
                root, leaves = views[INCOMING if incoming else OUTGOING]
                actual = _rooted_indexed_graph_edges_page(
                    None, None, root, leaves, node, incoming=incoming, kind=kind, max_results=limit,
                    cursor=cursor, table_count=9, max_value_bytes=256, max_scanned_index_keys=250)
                self.assertEqual(actual, (expected, next_cursor))


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GubidAdjacencyTreeTests(unittest.TestCase):
    call = leaf_tests.GubidAdjacencyLeafTests.call
    write = leaf_tests.GubidAdjacencyLeafTests.write
    contents = leaf_tests.GubidAdjacencyLeafTests.contents
    key = AdjacencyTreeTests.key
    tree = AdjacencyTreeTests.tree

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        paths = _build_catalog_libraries(cls.root / "build", "adjacency-tree", (74,), cc=CC, ar=AR)
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str((cls.root / "build" / "test-versions").resolve()))
        cls.libraries = {library: ctypes.CDLL(str(paths[library])) for library in (6, 71, 72, 73, 74)}

    @classmethod
    def tearDownClass(cls):
        cls.libraries[6].gubid_positioned_file_cleanup()
        import _ctypes
        for library in reversed(list(cls.libraries.values())):
            if os.name == "nt":
                _ctypes.FreeLibrary(library._handle)
            else:
                _ctypes.dlclose(library._handle)
            library._handle = 0
        if os.name == "nt":
            cls.dll_directory.close()
        cls.temp.cleanup()

    def setUp(self):
        self.runtimes = {6: self.libraries[6]}
        self.handles = []

    def tearDown(self):
        for handle in self.handles:
            self.call(self.libraries[6], 6, 17, handle)

    def buffer(self, data):
        error, handle = self.call(self.libraries[6], 6, 10, len(data))
        self.assertEqual(error, 0)
        self.handles.append(handle)
        self.write(handle, data)
        return handle

    def prepare(self, root, leaves, kind):
        children = [child for _, child in read_root(root)[1]]
        ids = b"".join(child.to_bytes(8, "little") for child in children)
        pages = b"".join(leaves[child] for child in children)
        return [self.buffer(data) for data in
                (root, ids, pages, bytes(PAGE_SIZE), bytes(KEY_SIZES[kind]),
                 bytes(KEY_SIZES[kind]), bytes(KEY_SIZES[kind]))]

    def test_compiled_tree_validation_matches_reference_and_preserves_sources(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/adjacency-tree.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        database = self.root / "build" / "compiled-data" / "adjacency-tree-74.sqlite"
        for exported in document["public_functions"]:
            function = inspect_function(database, exported["node_id"])["functions"][0]
            self.assertTrue(all(argument["intention"] for argument in function["signature"]["parameters"]))
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            handles = self.prepare(root, leaves, kind)
            self.assertEqual(self.call(self.libraries[74], 74, 1, *handles, 3), (0, 10))
            self.assertEqual(self.call(self.libraries[74], 74, 1, *handles, 2**63 - 1), (0, 10))
            self.assertNotEqual(self.call(self.libraries[74], 74, 1, *handles, 2)[0], 0)
            self.assertNotEqual(self.call(self.libraries[74], 74, 1, *handles, -1)[0], 0)
            for first in range(7):
                for second in range(first + 1, 7):
                    aliased = list(handles)
                    aliased[second] = aliased[first]
                    self.assertNotEqual(self.call(self.libraries[74], 74, 1, *aliased, 3)[0], 0)
            original_ids = b"".join(child.to_bytes(8, "little") for _, child in read_root(root)[1])
            original_pages = b"".join(leaves[child] for _, child in read_root(root)[1])
            self.assertEqual(self.contents(handles[0]), root)
            self.assertEqual(self.contents(handles[1], len(original_ids)), original_ids)
            self.assertEqual(self.contents(handles[2], len(original_pages)), original_pages)
            self.assertNotEqual(self.contents(handles[3]), bytes(PAGE_SIZE))
            for index in range(1, 7):
                wrong = list(handles)
                wrong[index] = self.buffer(b"")
                self.assertNotEqual(self.call(self.libraries[74], 74, 1, *wrong, 3)[0], 0)

            bad_ids = bytearray(original_ids)
            bad_ids[0] ^= 1
            high_ids = bytearray(original_ids)
            high_ids[7] = 128
            for bad in (bad_ids, high_ids):
                self.write(handles[1], bad)
                self.assertNotEqual(self.call(self.libraries[74], 74, 1, *handles, 3)[0], 0)
                self.assertEqual(self.contents(handles[1], len(bad)), bad)
            self.write(handles[1], original_ids)

            overlap, _ = insert_leaf(leaves[9], self.key(kind, 5))
            wrong_minimum, _ = insert_leaf(leaves[12], self.key(kind, 3))
            other = INCOMING if kind == OUTGOING else OUTGOING
            wrong_direction, _ = insert_leaf(empty_leaf(other), self.key(other, 4))
            corrupt = bytearray(leaves[12])
            corrupt[0] = 0
            for bad in (overlap + leaves[12] + leaves[15],
                        leaves[9] + wrong_minimum + leaves[15],
                        leaves[9] + empty_leaf(kind) + leaves[15],
                        leaves[9] + wrong_direction + leaves[15],
                        leaves[9] + bytes(corrupt) + leaves[15]):
                self.write(handles[2], bad)
                self.assertNotEqual(self.call(self.libraries[74], 74, 1, *handles, 3)[0], 0)
                self.assertEqual(self.contents(handles[0]), root)
                self.assertEqual(self.contents(handles[1], len(original_ids)), original_ids)
                self.assertEqual(self.contents(handles[2], len(bad)), bad)

            bad_root = bytearray(root)
            bad_root[0] = 0
            self.write(handles[0], bad_root)
            self.assertNotEqual(self.call(self.libraries[74], 74, 1, *handles, 3)[0], 0)
            self.assertEqual(self.contents(handles[0]), bad_root)
            empty_handles = self.prepare(empty_root(kind), {}, kind)
            self.assertEqual(self.call(self.libraries[74], 74, 1, *empty_handles, 0), (0, 0))
            root = empty_root(kind)
            leaves = {}
            for value, child in enumerate((2**63 - 1, 257, 2**32, 1, 65536, 65535)):
                key = self.key(kind, value)
                page, _ = insert_leaf(empty_leaf(kind), key)
                root = insert_root(root, key, child)
                leaves[child] = page
            varied = self.prepare(root, leaves, kind)
            self.assertEqual(self.call(self.libraries[74], 74, 1, *varied, 6), (0, 6))

    def test_compiled_membership_checks_complete_view_and_preserves_sources(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            handles = self.prepare(root, leaves, kind)
            query = self.buffer(bytes(KEY_SIZES[kind]))
            expected = {self.key(kind, value) for value in range(10)}
            probes = [self.key(kind, value) for value in range(15)]
            probes += [(outgoing_key(value, -1, 0) if kind == OUTGOING else
                        incoming_key(value + 1, 0, -1, 0)) for value in range(10)]
            for key in probes:
                self.write(query, key)
                self.assertEqual(self.call(self.libraries[74], 74, 2, *handles, 3, query),
                                 (0, int(key in expected)))
                self.assertEqual(self.contents(query, len(key)), key)
            for handle in handles:
                self.assertNotEqual(self.call(self.libraries[74], 74, 2, *handles, 3, handle)[0], 0)
            self.assertEqual(self.contents(handles[0]), root)
            ids = b"".join(child.to_bytes(8, "little") for _, child in read_root(root)[1])
            pages = b"".join(leaves[child] for _, child in read_root(root)[1])
            self.assertEqual(self.contents(handles[1], len(ids)), ids)
            self.assertEqual(self.contents(handles[2], len(pages)), pages)
            empty_handles = self.prepare(empty_root(kind), {}, kind)
            self.write(query, self.key(kind, 1))
            self.assertEqual(self.call(self.libraries[74], 74, 2, *empty_handles, 0, query), (0, 0))
            self.write(query, bytes([128]) + bytes(KEY_SIZES[kind] - 1))
            self.assertNotEqual(self.call(self.libraries[74], 74, 2, *empty_handles, 0, query)[0], 0)
            self.write(query, self.key(kind, 1))
            self.write(handles[2], bytes(PAGE_SIZE) + pages[PAGE_SIZE:])
            self.assertNotEqual(self.call(self.libraries[74], 74, 2, *handles, 3, query)[0], 0)

    def test_compiled_lower_bound_across_leaf_ranges(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            handles = self.prepare(root, leaves, kind)
            size = KEY_SIZES[kind]
            query, output = self.buffer(bytes(size)), self.buffer(bytes([42]) * size)
            keys = [self.key(kind, value) for value in range(10)]
            between = [(outgoing_key(value, 1, 0) if kind == OUTGOING else
                        incoming_key(value + 1, 0, 1, 0)) for value in range(10)]
            before = (outgoing_key(0, -1, 0) if kind == OUTGOING else incoming_key(1, 0, -1, 0))
            for key in [before, *keys, *between, self.key(kind, 14)]:
                self.write(query, key)
                self.write(output, bytes([42]) * size)
                slot = bisect.bisect_left(keys, key)
                self.assertEqual(self.call(self.libraries[74], 74, 3, *handles, 3, query, output),
                                 (0, int(slot < len(keys))))
                self.assertEqual(self.contents(output, size),
                                 keys[slot] if slot < len(keys) else bytes([42]) * size)
                self.assertEqual(self.contents(query, size), key)
            self.write(query, self.key(kind, 1))
            self.write(output, bytes([42]) * size)
            for handle in (*handles, query):
                self.assertNotEqual(self.call(self.libraries[74], 74, 3, *handles, 3, query, handle)[0], 0)
            bad_output = self.buffer(bytes(size - 1))
            self.assertNotEqual(self.call(self.libraries[74], 74, 3, *handles, 3, query, bad_output)[0], 0)
            self.assertEqual(self.contents(bad_output, size - 1), bytes(size - 1))
            self.assertEqual(self.contents(output, size), bytes([42]) * size)
            empty_handles = self.prepare(empty_root(kind), {}, kind)
            self.assertEqual(self.call(self.libraries[74], 74, 3, *empty_handles, 0, query, output), (0, 0))
            self.assertEqual(self.contents(output, size), bytes([42]) * size)
            self.assertEqual(self.contents(handles[0]), root)
            pages = b"".join(leaves[child] for _, child in read_root(root)[1])
            self.assertEqual(self.contents(handles[2], len(pages)), pages)
            self.write(query, bytes([128]) + bytes(size - 1))
            self.assertNotEqual(self.call(self.libraries[74], 74, 3, *empty_handles, 0, query, output)[0], 0)
            self.assertEqual(self.contents(output, size), bytes([42]) * size)
            self.write(query, self.key(kind, 1))
            self.write(handles[2], bytes(PAGE_SIZE) + pages[PAGE_SIZE:])
            self.assertNotEqual(self.call(self.libraries[74], 74, 3, *handles, 3, query, output)[0], 0)
            self.assertEqual(self.contents(output, size), bytes([42]) * size)

    def test_compiled_page_with_inclusive_continuation(self):
        for kind in (OUTGOING, INCOMING):
            root, leaves = self.tree(kind)
            handles = self.prepare(root, leaves, kind)
            size = KEY_SIZES[kind]
            query, output = self.buffer(bytes(size)), self.buffer(bytes([42]) * (11 * size))
            keys = [self.key(kind, value) for value in range(10)]
            for limit in (0, 1, 3, 10):
                for start in (0, 3, 6, 9, 14):
                    key = self.key(kind, start)
                    self.write(query, key)
                    self.write(output, bytes([42]) * (11 * size))
                    slot = bisect.bisect_left(keys, key)
                    expected = keys[slot:slot + limit + 1]
                    self.assertEqual(self.call(self.libraries[74], 74, 4, *handles, 3, query, output, limit),
                                     (0, len(expected)))
                    result = self.contents(output, 11 * size)
                    self.assertEqual(result[:len(expected) * size], b"".join(expected))
                    self.assertEqual(result[len(expected) * size:], bytes([42]) * ((11 - len(expected)) * size))
            collected = []
            self.write(query, keys[0])
            while True:
                error, count = self.call(self.libraries[74], 74, 4, *handles, 3, query, output, 3)
                self.assertEqual(error, 0)
                result = self.contents(output, 4 * size)
                collected.extend(result[index * size:(index + 1) * size] for index in range(min(count, 3)))
                if count <= 3:
                    break
                self.write(query, result[3 * size:4 * size])
            self.assertEqual(collected, keys)
            self.write(output, bytes([42]) * (11 * size))
            for limit in (-1, 2**63 - 1, 11):
                self.assertNotEqual(self.call(self.libraries[74], 74, 4, *handles, 3, query, output, limit)[0], 0)
            self.assertNotEqual(self.call(self.libraries[74], 74, 4, *handles, 3, query, query, 0)[0], 0)
            self.assertEqual(self.contents(output, 11 * size), bytes([42]) * (11 * size))
            self.assertEqual(self.contents(handles[0]), root)
            pages = b"".join(leaves[child] for _, child in read_root(root)[1])
            self.assertEqual(self.contents(handles[2], len(pages)), pages)
            empty_handles = self.prepare(empty_root(kind), {}, kind)
            self.assertEqual(self.call(self.libraries[74], 74, 4, *empty_handles, 0, query, output, 3), (0, 0))
            self.write(query, bytes([128]) + bytes(size - 1))
            self.assertNotEqual(self.call(self.libraries[74], 74, 4, *empty_handles, 0, query, output, 3)[0], 0)
            self.write(query, keys[0])
            self.write(handles[2], bytes(PAGE_SIZE) + pages[PAGE_SIZE:])
            self.assertNotEqual(self.call(self.libraries[74], 74, 4, *handles, 3, query, output, 3)[0], 0)
            self.assertEqual(self.contents(output, 11 * size), bytes([42]) * (11 * size))

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        paths = _build_catalog_libraries(self.root / "windows-build", "adjacency-tree-win", (74,),
                                         cc=MINGW, ar=MINGW_AR)
        self.assertTrue(paths[74].exists())
