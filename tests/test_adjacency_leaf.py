import bisect
import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from gubid.adjacency_key import incoming_key, outgoing_key
from gubid.adjacency_leaf import (HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE,
                                  delete_leaf, empty_leaf, find_leaf, insert_leaf, key_at_leaf, merge_leaves,
                                  read_leaf, split_leaf)
from gubid.build import build_library
from gubid.helper import inspect_function
from gubid.stdlib import import_source
from scripts.generate_adjacency_leaf import build as generate


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AdjacencyLeafTests(unittest.TestCase):
    def key(self, kind, value):
        if kind == OUTGOING:
            return outgoing_key(value % 5, value - 100, -value)
        return incoming_key(value % 5 + 1, value % 3, value - 100, -value)

    def test_seeded_mutations_match_sorted_reference(self):
        for kind in (OUTGOING, INCOMING):
            with self.subTest(kind=kind):
                rng = random.Random(20261226)
                page, reference = empty_leaf(kind), []
                for _ in range(600):
                    key = self.key(kind, rng.randrange(100))
                    slot = bisect.bisect_left(reference, key)
                    present = slot < len(reference) and reference[slot] == key
                    self.assertEqual(find_leaf(page, key), (slot, present))
                    before = page
                    if rng.randrange(2):
                        page, inserted = insert_leaf(page, key)
                        self.assertEqual(inserted, not present)
                        if not present:
                            reference.insert(slot, key)
                        else:
                            self.assertIs(page, before)
                    else:
                        page, deleted = delete_leaf(page, key)
                        self.assertEqual(deleted, present)
                        if present:
                            reference.pop(slot)
                        else:
                            self.assertIs(page, before)
                    self.assertEqual(read_leaf(page), (kind, reference))
                    self.assertEqual(len(page), PAGE_SIZE)

    def test_capacity_duplicates_and_reclamation(self):
        for kind in (OUTGOING, INCOMING):
            with self.subTest(kind=kind):
                capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
                page = empty_leaf(kind)
                for value in range(capacity):
                    page, inserted = insert_leaf(page, self.key(kind, value))
                    self.assertTrue(inserted)
                original = page
                self.assertEqual(insert_leaf(page, self.key(kind, 0)), (page, False))
                with self.assertRaisesRegex(ValueError, "full"):
                    insert_leaf(page, self.key(kind, capacity))
                self.assertEqual(page, original)
                page, deleted = delete_leaf(page, self.key(kind, 0))
                self.assertTrue(deleted)
                page, inserted = insert_leaf(page, self.key(kind, capacity))
                self.assertTrue(inserted)
                self.assertEqual(len(read_leaf(page)[1]), capacity)

    def test_malformed_pages_and_keys_are_rejected(self):
        for kind in (OUTGOING, INCOMING):
            page, _ = insert_leaf(empty_leaf(kind), self.key(kind, 1))
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (PAGE_SIZE - 1, 1)):
                altered = bytearray(page)
                altered[offset] = value
                corruptions.append(bytes(altered))
            altered = bytearray(page)
            altered[10:12] = (65535).to_bytes(2, "little")
            corruptions.append(bytes(altered))
            altered = bytearray(page)
            altered[HEADER_SIZE] = 128
            corruptions.append(bytes(altered))
            duplicate = bytearray(page)
            size = KEY_SIZES[kind]
            duplicate[10:12] = (2).to_bytes(2, "little")
            duplicate[HEADER_SIZE + size:HEADER_SIZE + 2 * size] = duplicate[HEADER_SIZE:HEADER_SIZE + size]
            corruptions.append(bytes(duplicate))
            for bad in (b"", bytearray(page), *corruptions):
                with self.subTest(kind=kind, bad=bad[:16]), self.assertRaises(ValueError):
                    read_leaf(bad)
            for operation in (find_leaf, insert_leaf, delete_leaf):
                with self.assertRaises(ValueError):
                    operation(page, b"\x00")
            self.assertEqual(read_leaf(page)[1], [self.key(kind, 1)])
        for bad in (0, 3, True, None):
            with self.assertRaises(ValueError):
                empty_leaf(bad)

    def test_splits_preserve_order_and_reject_invalid_pivots(self):
        for kind in (OUTGOING, INCOMING):
            page = empty_leaf(kind)
            for value in range(10):
                page, _ = insert_leaf(page, self.key(kind, value))
            original = read_leaf(page)[1]
            for slot, key in enumerate(original):
                self.assertEqual(key_at_leaf(page, slot), key)
            for slot in (-1, len(original), True, None):
                with self.assertRaises(ValueError):
                    key_at_leaf(page, slot)
            for pivot in range(1, len(original)):
                left, right = split_leaf(page, pivot)
                self.assertEqual(read_leaf(left), (kind, original[:pivot]))
                self.assertEqual(read_leaf(right), (kind, original[pivot:]))
                self.assertEqual(merge_leaves(left, right), (page, empty_leaf(kind)))
                with self.assertRaises(ValueError):
                    merge_leaves(right, left)
            self.assertEqual(merge_leaves(empty_leaf(kind), page), (page, empty_leaf(kind)))
            self.assertEqual(merge_leaves(page, empty_leaf(kind)), (page, empty_leaf(kind)))
            one, _ = insert_leaf(empty_leaf(kind), self.key(kind, 1))
            with self.assertRaises(ValueError):
                merge_leaves(one, one)
            with self.assertRaises(ValueError):
                merge_leaves(page, empty_leaf(INCOMING if kind == OUTGOING else OUTGOING))
            for pivot in (-1, 0, len(original), True, None):
                with self.assertRaises(ValueError):
                    split_leaf(page, pivot)
            self.assertEqual(read_leaf(page)[1], original)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GubidAdjacencyLeafTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        database = cls.root / "adjacency-leaf.sqlite"
        import_source(72, database)
        _, _, artifact, manifest = build_library(database, "adjacency-leaf", cc=CC, ar=AR,
                                                   output_root=cls.root / "build", linkage="shared")
        dependencies = []
        for dependency in json.loads(manifest.read_text(encoding="utf-8"))["dependencies"]:
            path = (manifest.parent / dependency).resolve()
            document = json.loads(path.read_text(encoding="utf-8"))
            source = path.parent / document["archive"]
            target = artifact.parent / source.name
            if source != target:
                shutil.copyfile(source, target)
            dependencies.append((document["library_id"], target))
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str(artifact.parent))
        cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
        cls.library = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        if 3 in cls.runtimes:
            cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.library, *cls.runtimes.values()):
            if os.name == "nt":
                _ctypes.FreeLibrary(library._handle)
            else:
                _ctypes.dlclose(library._handle)
            library._handle = 0
        if os.name == "nt":
            cls.dll_directory.close()
        cls.temp.cleanup()

    def call(self, library, library_id, operation, *values):
        result = ctypes.c_int64()
        function = getattr(library, f"gubid_lib_{library_id}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(values) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        return function(*values, ctypes.byref(result)), result.value

    def write(self, handle, data):
        for index, value in enumerate(data):
            self.assertEqual(self.call(self.runtimes[6], 6, 13, handle, index, value)[0], 0)

    def contents(self, handle, size=PAGE_SIZE):
        return bytes(self.call(self.runtimes[6], 6, 12, handle, index)[1] for index in range(size))

    def test_gubid_initialization_and_validation_match_reference(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/adjacency-leaf.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        function_id = next(item["node_id"] for item in document["public_functions"] if item["external_id"] == 2)
        function = inspect_function(self.root / "adjacency-leaf.sqlite", function_id)["functions"][0]
        self.assertTrue(function["intention"])
        self.assertTrue(function["signature"]["parameters"][0]["intention"])
        runtime = self.runtimes[6]
        page = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        short = self.call(runtime, 6, 10, PAGE_SIZE - 1)[1]
        out_key = self.call(runtime, 6, 10, 24)[1]
        in_key = self.call(runtime, 6, 10, 32)[1]
        for kind in (OUTGOING, INCOMING):
            key_buffer = out_key if kind == OUTGOING else in_key
            self.assertEqual(self.call(self.library, 72, 1, page, kind), (0, 0))
            self.assertEqual(self.contents(page), empty_leaf(kind))
            self.assertEqual(self.call(self.library, 72, 2, page), (0, 0))
            reference = empty_leaf(kind)
            probe = outgoing_key(0, 0, 0) if kind == OUTGOING else incoming_key(1, 0, 0, 0)
            self.write(key_buffer, probe)
            self.assertEqual(self.call(self.library, 72, 3, page, key_buffer), (0, 0))
            capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
            for value in range(capacity):
                key = (outgoing_key(value % 5, value - 100, -value) if kind == OUTGOING
                       else incoming_key(value % 5 + 1, value % 3, value - 100, -value))
                reference, _ = insert_leaf(reference, key)
                if value in (0, 1, capacity - 1):
                    self.write(page, reference)
                    self.assertEqual(self.call(self.library, 72, 2, page), (0, value + 1))
                    self.assertEqual(self.contents(page), reference)
                    for query in (-101, 0, value // 2, value, value + 1, 300):
                        probe = (outgoing_key(query % 5, query - 100, -query) if kind == OUTGOING
                                 else incoming_key(query % 5 + 1, query % 3, query - 100, -query))
                        self.write(key_buffer, probe)
                        self.assertEqual(self.call(self.library, 72, 3, page, key_buffer),
                                         (0, find_leaf(reference, probe)[0]))
                    self.assertEqual(self.contents(page), reference)
            rng = random.Random(20261227)
            extremes = (-(2**63), -1, 0, 1, 2**63 - 1)
            for _ in range(100):
                position, edge = rng.choice(extremes), rng.choice(extremes)
                probe = (outgoing_key(rng.randrange(6), position, edge) if kind == OUTGOING else
                         incoming_key(rng.randrange(1, 7), rng.randrange(4), position, edge))
                self.write(key_buffer, probe)
                self.assertEqual(self.call(self.library, 72, 3, page, key_buffer),
                                 (0, find_leaf(reference, probe)[0]))
            for slot in (0, 1, capacity // 2, capacity - 1):
                self.assertEqual(self.call(self.library, 72, 8, page, slot, key_buffer), (0, 0))
                self.assertEqual(self.contents(key_buffer, KEY_SIZES[kind]), key_at_leaf(reference, slot))
            before_key = self.contents(key_buffer, KEY_SIZES[kind])
            for slot in (-1, capacity):
                self.assertNotEqual(self.call(self.library, 72, 8, page, slot, key_buffer)[0], 0)
                self.assertEqual(self.contents(key_buffer, KEY_SIZES[kind]), before_key)
            wrong_key = in_key if kind == OUTGOING else out_key
            self.assertNotEqual(self.call(self.library, 72, 8, page, 0, wrong_key)[0], 0)
            self.assertEqual(self.contents(page), reference)
            self.assertNotEqual(self.call(self.library, 72, 3, page, in_key if kind == OUTGOING else out_key)[0], 0)
            self.write(key_buffer, bytes(KEY_SIZES[kind]))
            if kind == INCOMING:
                self.assertNotEqual(self.call(self.library, 72, 3, page, key_buffer)[0], 0)
            self.assertEqual(self.call(runtime, 6, 13, key_buffer, 0, 128)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 3, page, key_buffer)[0], 0)
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (HEADER_SIZE, 128)):
                altered = bytearray(reference)
                altered[offset] = value
                corruptions.append(bytes(altered))
            altered = bytearray(reference)
            altered[10:12] = (65535).to_bytes(2, "little")
            corruptions.append(bytes(altered))
            altered = bytearray(reference)
            key_size = KEY_SIZES[kind]
            altered[HEADER_SIZE + key_size:HEADER_SIZE + 2 * key_size] = altered[HEADER_SIZE:HEADER_SIZE + key_size]
            corruptions.append(bytes(altered))
            altered = bytearray(reference)
            left = bytes(altered[HEADER_SIZE:HEADER_SIZE + key_size])
            right = bytes(altered[HEADER_SIZE + key_size:HEADER_SIZE + 2 * key_size])
            altered[HEADER_SIZE:HEADER_SIZE + key_size] = right
            altered[HEADER_SIZE + key_size:HEADER_SIZE + 2 * key_size] = left
            corruptions.append(bytes(altered))
            altered = bytearray(empty_leaf(kind))
            altered[PAGE_SIZE - 1] = 1
            corruptions.append(bytes(altered))
            if kind == INCOMING:
                altered = bytearray(reference)
                altered[HEADER_SIZE:HEADER_SIZE + 8] = bytes(8)
                corruptions.append(bytes(altered))
                altered = bytearray(reference)
                altered[HEADER_SIZE + 8] = 128
                corruptions.append(bytes(altered))
            for bad in corruptions:
                with self.subTest(kind=kind, header=bad[:16]):
                    with self.assertRaises(ValueError):
                        read_leaf(bad)
                    self.write(page, bad)
                    self.assertNotEqual(self.call(self.library, 72, 2, page)[0], 0)
                    self.assertEqual(self.contents(page), bad)
        before = self.contents(page)
        self.assertNotEqual(self.call(self.library, 72, 1, page, 3)[0], 0)
        self.assertEqual(self.contents(page), before)
        self.assertNotEqual(self.call(self.library, 72, 1, short, OUTGOING)[0], 0)
        self.assertNotEqual(self.call(self.library, 72, 2, short)[0], 0)
        for handle in (page, short, out_key, in_key):
            self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    def test_gubid_mutations_match_reference_and_preserve_failed_page(self):
        runtime = self.runtimes[6]
        page = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        for kind in (OUTGOING, INCOMING):
            key_buffer = self.call(runtime, 6, 10, KEY_SIZES[kind])[1]
            self.assertEqual(self.call(self.library, 72, 1, page, kind), (0, 0))
            reference = empty_leaf(kind)
            rng = random.Random(20261228)

            def key(value):
                return (outgoing_key(value % 5, value - 100, -value) if kind == OUTGOING else
                        incoming_key(value % 5 + 1, value % 3, value - 100, -value))

            for step in range(300):
                probe = key(rng.randrange(100))
                self.write(key_buffer, probe)
                if rng.randrange(2):
                    reference, changed = insert_leaf(reference, probe)
                    operation = 4
                else:
                    reference, changed = delete_leaf(reference, probe)
                    operation = 5
                self.assertEqual(self.call(self.library, 72, operation, page, key_buffer), (0, int(changed)))
                if step % 20 == 0:
                    self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.contents(page), reference)

            self.assertEqual(self.call(self.library, 72, 1, page, kind), (0, 0))
            reference = empty_leaf(kind)
            capacity = (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
            for value in range(capacity):
                probe = key(value)
                reference, _ = insert_leaf(reference, probe)
                self.write(key_buffer, probe)
                self.assertEqual(self.call(self.library, 72, 4, page, key_buffer), (0, 1))
            self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.call(self.library, 72, 4, page, key_buffer), (0, 0))
            self.write(key_buffer, key(capacity))
            self.assertNotEqual(self.call(self.library, 72, 4, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.call(self.library, 72, 5, page, key_buffer), (0, 0))
            self.assertEqual(self.call(runtime, 6, 13, key_buffer, 0, 128)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 4, page, key_buffer)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 5, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), reference)
            self.write(key_buffer, key(capacity // 2))
            reference, changed = delete_leaf(reference, key(capacity // 2))
            self.assertTrue(changed)
            self.assertEqual(self.call(self.library, 72, 5, page, key_buffer), (0, 1))
            self.assertEqual(self.contents(page), reference)
            reference, changed = insert_leaf(reference, key(capacity // 2))
            self.assertTrue(changed)
            self.assertEqual(self.call(self.library, 72, 4, page, key_buffer), (0, 1))
            self.assertEqual(self.contents(page), reference)
            malformed = bytearray(reference)
            malformed[0] = 0
            self.write(page, malformed)
            self.assertNotEqual(self.call(self.library, 72, 4, page, key_buffer)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 5, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), bytes(malformed))
            self.assertEqual(self.call(runtime, 6, 17, key_buffer)[0], 0)
        self.assertEqual(self.call(runtime, 6, 17, page)[0], 0)

    def test_gubid_split_matches_reference_and_rejects_invalid_inputs(self):
        runtime = self.runtimes[6]
        left = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        right = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        for kind in (OUTGOING, INCOMING):
            page = empty_leaf(kind)
            for value in range((PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]):
                key = (outgoing_key(value % 5, value - 100, -value) if kind == OUTGOING else
                       incoming_key(value % 5 + 1, value % 3, value - 100, -value))
                page, _ = insert_leaf(page, key)
            count = len(read_leaf(page)[1])
            for pivot in (1, 2, count // 2, count - 2, count - 1):
                self.write(left, page)
                self.write(right, empty_leaf(kind))
                expected_left, expected_right = split_leaf(page, pivot)
                self.assertEqual(self.call(self.library, 72, 6, left, right, pivot), (0, count - pivot))
                self.assertEqual(self.contents(left), expected_left)
                self.assertEqual(self.contents(right), expected_right)
                self.assertEqual(self.call(self.library, 72, 2, left), (0, pivot))
                self.assertEqual(self.call(self.library, 72, 2, right), (0, count - pivot))
                self.assertEqual(self.call(self.library, 72, 7, left, right), (0, count - pivot))
                self.assertEqual(self.contents(left), page)
                self.assertEqual(self.contents(right), empty_leaf(kind))
                self.assertEqual(self.call(self.library, 72, 7, left, right), (0, 0))
            for pivot in (-1, 0, count, count + 1):
                self.write(left, page)
                self.write(right, empty_leaf(kind))
                self.assertNotEqual(self.call(self.library, 72, 6, left, right, pivot)[0], 0)
                self.assertEqual(self.contents(left), page)
                self.assertEqual(self.contents(right), empty_leaf(kind))
            self.write(left, page)
            self.write(right, page)
            self.assertNotEqual(self.call(self.library, 72, 6, left, right, 1)[0], 0)
            self.assertEqual(self.contents(left), page)
            self.assertEqual(self.contents(right), page)
            self.assertNotEqual(self.call(self.library, 72, 6, left, left, 1)[0], 0)
            self.assertEqual(self.contents(left), page)
            self.assertNotEqual(self.call(self.library, 72, 7, left, right)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 7, left, left)[0], 0)
            self.assertEqual(self.contents(left), page)
            self.assertEqual(self.contents(right), page)
            other = INCOMING if kind == OUTGOING else OUTGOING
            self.write(right, empty_leaf(other))
            self.assertNotEqual(self.call(self.library, 72, 6, left, right, 1)[0], 0)
            self.assertNotEqual(self.call(self.library, 72, 7, left, right)[0], 0)
            self.assertEqual(self.contents(left), page)
            self.assertEqual(self.contents(right), empty_leaf(other))
            first, second = split_leaf(page, count // 2)
            self.write(left, second)
            self.write(right, first)
            self.assertNotEqual(self.call(self.library, 72, 7, left, right)[0], 0)
            self.assertEqual(self.contents(left), second)
            self.assertEqual(self.contents(right), first)
            self.write(left, empty_leaf(kind))
            self.write(right, page)
            self.assertEqual(self.call(self.library, 72, 7, left, right), (0, count))
            self.assertEqual(self.contents(left), page)
            self.assertEqual(self.contents(right), empty_leaf(kind))
            one, _ = insert_leaf(empty_leaf(kind), outgoing_key(1, 0, 0) if kind == OUTGOING else
                                 incoming_key(1, 1, 0, 0))
            self.write(left, one)
            self.write(right, one)
            self.assertNotEqual(self.call(self.library, 72, 7, left, right)[0], 0)
            self.assertEqual(self.contents(left), one)
            self.assertEqual(self.contents(right), one)
        for handle in (left, right):
            self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        _, _, artifact, manifest = build_library(self.root / "adjacency-leaf.sqlite", "adjacency-leaf-windows",
                                                   cc=MINGW, ar=MINGW_AR,
                                                   output_root=self.root / "build", linkage="shared")
        self.assertTrue(artifact.exists())
        self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["exports"], [1, 2, 3, 4, 5, 6, 7, 8])
