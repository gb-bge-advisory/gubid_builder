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
from gubid.adjacency_leaf import HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE
from gubid.adjacency_root import delete_root, empty_root, insert_root, read_root, root_entry_at, route_root
from gubid.build import build_library
from gubid.helper import inspect_function
from gubid.stdlib import import_source
from scripts.generate_adjacency_root import build as generate
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AdjacencyRootTests(unittest.TestCase):
    def key(self, kind, value):
        if kind == OUTGOING:
            return outgoing_key(value % 5, value - 50, -value)
        return incoming_key(value % 5 + 1, value % 3, value - 50, -value)

    def test_seeded_mutations_and_routing(self):
        for kind in (OUTGOING, INCOMING):
            rng = random.Random(20261229)
            page, reference = empty_root(kind), {}
            for _ in range(500):
                number = rng.randrange(80)
                key, child = self.key(kind, number), number + 1
                before = page
                if rng.randrange(2):
                    if key in reference:
                        with self.assertRaises(ValueError):
                            insert_root(page, key, child)
                        self.assertEqual(page, before)
                    else:
                        page = insert_root(page, key, child)
                        reference[key] = child
                else:
                    page, changed = delete_root(page, key)
                    self.assertEqual(changed, key in reference)
                    reference.pop(key, None)
                    if not changed:
                        self.assertIs(page, before)
                ordered = sorted(reference)
                self.assertEqual(read_root(page), (kind, [(item, reference[item]) for item in ordered]))
                query = self.key(kind, rng.randrange(100))
                slot = max(0, bisect.bisect_right(ordered, query) - 1)
                self.assertEqual(route_root(page, query), reference[ordered[slot]] if ordered else None)

    def test_capacity_duplicates_and_page_preservation(self):
        for kind in (OUTGOING, INCOMING):
            page = empty_root(kind)
            capacity = (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8)
            for value in range(capacity):
                page = insert_root(page, self.key(kind, value), value + 1)
            original = page
            for key, child in ((self.key(kind, 0), capacity + 2),
                               (self.key(kind, capacity + 1), 1),
                               (self.key(kind, capacity + 1), capacity + 2)):
                with self.assertRaises(ValueError):
                    insert_root(page, key, child)
                self.assertEqual(page, original)
            for child in (0, -1, 2**63, True):
                with self.assertRaises(ValueError):
                    insert_root(page, self.key(kind, capacity + 1), child)
            page, removed = delete_root(page, self.key(kind, 0))
            self.assertTrue(removed)
            page = insert_root(page, self.key(kind, capacity + 1), capacity + 2)
            self.assertEqual(len(read_root(page)[1]), capacity)
            for index, entry in enumerate(read_root(page)[1]):
                self.assertEqual(root_entry_at(page, index), entry)
            for index in (-1, capacity, True, None):
                with self.assertRaises(ValueError):
                    root_entry_at(page, index)

    def test_malformed_pages(self):
        for kind in (OUTGOING, INCOMING):
            page = insert_root(empty_root(kind), self.key(kind, 1), 11)
            page = insert_root(page, self.key(kind, 2), 12)
            size = KEY_SIZES[kind]
            stride = size + 8
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (PAGE_SIZE - 1, 1),
                                  (HEADER_SIZE, 128)):
                bad = bytearray(page)
                bad[offset] = value
                corruptions.append(bytes(bad))
            for change in ("count", "zero-child", "large-child", "duplicate-child", "duplicate-key", "reverse"):
                bad = bytearray(page)
                if change == "count":
                    bad[10:12] = (65535).to_bytes(2, "little")
                elif change == "zero-child":
                    bad[HEADER_SIZE + size:HEADER_SIZE + stride] = bytes(8)
                elif change == "large-child":
                    bad[HEADER_SIZE + size:HEADER_SIZE + stride] = (2**63).to_bytes(8, "little")
                elif change == "duplicate-child":
                    bad[HEADER_SIZE + stride + size:HEADER_SIZE + 2 * stride] = \
                        bad[HEADER_SIZE + size:HEADER_SIZE + stride]
                elif change == "duplicate-key":
                    bad[HEADER_SIZE + stride:HEADER_SIZE + stride + size] = bad[HEADER_SIZE:HEADER_SIZE + size]
                else:
                    left = bytes(bad[HEADER_SIZE:HEADER_SIZE + stride])
                    bad[HEADER_SIZE:HEADER_SIZE + stride] = bad[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride]
                    bad[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride] = left
                corruptions.append(bytes(bad))
            for bad in (b"", bytearray(page), *corruptions):
                with self.subTest(kind=kind, header=bad[:16]), self.assertRaises(ValueError):
                    read_root(bad)
        for bad in (0, 3, True, None):
            with self.assertRaises(ValueError):
                empty_root(bad)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GubidAdjacencyRootTests(unittest.TestCase):
    call = leaf_tests.GubidAdjacencyLeafTests.call
    write = leaf_tests.GubidAdjacencyLeafTests.write
    contents = leaf_tests.GubidAdjacencyLeafTests.contents
    tearDownClass = classmethod(leaf_tests.GubidAdjacencyLeafTests.tearDownClass.__func__)

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        database = cls.root / "adjacency-root.sqlite"
        import_source(73, database)
        _, _, artifact, manifest = build_library(database, "adjacency-root", cc=CC, ar=AR,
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

    def test_gubid_initialization_and_validation_match_reference(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/adjacency-root.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        function_id = next(item["node_id"] for item in document["public_functions"] if item["external_id"] == 2)
        function = inspect_function(self.root / "adjacency-root.sqlite", function_id)["functions"][0]
        self.assertTrue(function["intention"])
        self.assertTrue(function["signature"]["parameters"][0]["intention"])
        runtime = self.runtimes[6]
        page = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        short = self.call(runtime, 6, 10, PAGE_SIZE - 1)[1]
        out_key = self.call(runtime, 6, 10, 24)[1]
        in_key = self.call(runtime, 6, 10, 32)[1]
        for kind in (OUTGOING, INCOMING):
            key_buffer = out_key if kind == OUTGOING else in_key
            self.assertEqual(self.call(self.library, 73, 1, page, kind), (0, 0))
            self.assertEqual(self.contents(page), empty_root(kind))
            self.assertEqual(self.call(self.library, 73, 2, page), (0, 0))
            reference = empty_root(kind)
            probe = outgoing_key(0, 0, 0) if kind == OUTGOING else incoming_key(1, 0, 0, 0)
            self.write(key_buffer, probe)
            self.assertEqual(self.call(self.library, 73, 3, page, key_buffer), (0, 0))
            capacity = (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8)
            for value in range(capacity):
                key = (outgoing_key(value % 5, value - 50, -value) if kind == OUTGOING else
                       incoming_key(value % 5 + 1, value % 3, value - 50, -value))
                child = 2**63 - 1 if value == 0 else value
                reference = insert_root(reference, key, child)
                if value in (0, 1, capacity - 1):
                    self.write(page, reference)
                    self.assertEqual(self.call(self.library, 73, 2, page), (0, value + 1))
                    self.assertEqual(self.contents(page), reference)
                    for query in (-101, 0, value // 2, value, value + 1, 300):
                        probe = (outgoing_key(query % 5, query - 50, -query) if kind == OUTGOING else
                                 incoming_key(query % 5 + 1, query % 3, query - 50, -query))
                        self.write(key_buffer, probe)
                        self.assertEqual(self.call(self.library, 73, 3, page, key_buffer),
                                         (0, route_root(reference, probe)))
            rng = random.Random(20261230)
            extremes = (-(2**63), -1, 0, 1, 2**63 - 1)
            for _ in range(100):
                position, edge = rng.choice(extremes), rng.choice(extremes)
                probe = (outgoing_key(rng.randrange(6), position, edge) if kind == OUTGOING else
                         incoming_key(rng.randrange(1, 7), rng.randrange(4), position, edge))
                self.write(key_buffer, probe)
                self.assertEqual(self.call(self.library, 73, 3, page, key_buffer),
                                 (0, route_root(reference, probe)))
            for slot in (0, 1, capacity // 2, capacity - 1):
                expected_key, expected_child = root_entry_at(reference, slot)
                self.assertEqual(self.call(self.library, 73, 6, page, slot, key_buffer), (0, 0))
                self.assertEqual(self.contents(key_buffer, KEY_SIZES[kind]), expected_key)
                self.assertEqual(self.call(self.library, 73, 7, page, slot), (0, expected_child))
            before_key = self.contents(key_buffer, KEY_SIZES[kind])
            for slot in (-1, capacity):
                self.assertNotEqual(self.call(self.library, 73, 6, page, slot, key_buffer)[0], 0)
                self.assertNotEqual(self.call(self.library, 73, 7, page, slot)[0], 0)
                self.assertEqual(self.contents(key_buffer, KEY_SIZES[kind]), before_key)
            wrong_key = in_key if kind == OUTGOING else out_key
            self.assertNotEqual(self.call(self.library, 73, 6, page, 0, wrong_key)[0], 0)
            self.assertNotEqual(self.call(self.library, 73, 3, page, in_key if kind == OUTGOING else out_key)[0], 0)
            self.write(key_buffer, bytes(KEY_SIZES[kind]))
            if kind == INCOMING:
                self.assertNotEqual(self.call(self.library, 73, 3, page, key_buffer)[0], 0)
            self.assertEqual(self.call(runtime, 6, 13, key_buffer, 0, 128)[0], 0)
            self.assertNotEqual(self.call(self.library, 73, 3, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), reference)
            size, stride = KEY_SIZES[kind], KEY_SIZES[kind] + 8
            corruptions = []
            for offset, value in ((0, 0), (8, 3), (9, 1), (12, 1), (HEADER_SIZE, 128)):
                altered = bytearray(reference)
                altered[offset] = value
                corruptions.append(bytes(altered))
            for change in ("count", "zero-child", "large-child", "duplicate-child", "duplicate-key", "reverse"):
                altered = bytearray(reference)
                if change == "count":
                    altered[10:12] = (65535).to_bytes(2, "little")
                elif change == "zero-child":
                    altered[HEADER_SIZE + size:HEADER_SIZE + stride] = bytes(8)
                elif change == "large-child":
                    altered[HEADER_SIZE + size:HEADER_SIZE + stride] = (2**63).to_bytes(8, "little")
                elif change == "duplicate-child":
                    altered[HEADER_SIZE + stride + size:HEADER_SIZE + 2 * stride] = \
                        altered[HEADER_SIZE + size:HEADER_SIZE + stride]
                elif change == "duplicate-key":
                    altered[HEADER_SIZE + stride:HEADER_SIZE + stride + size] = altered[HEADER_SIZE:HEADER_SIZE + size]
                else:
                    first = bytes(altered[HEADER_SIZE:HEADER_SIZE + stride])
                    altered[HEADER_SIZE:HEADER_SIZE + stride] = altered[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride]
                    altered[HEADER_SIZE + stride:HEADER_SIZE + 2 * stride] = first
                corruptions.append(bytes(altered))
            altered = bytearray(empty_root(kind))
            altered[-1] = 1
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
                        read_root(bad)
                    self.write(page, bad)
                    self.assertNotEqual(self.call(self.library, 73, 2, page)[0], 0)
                    self.assertEqual(self.contents(page), bad)
        before = self.contents(page)
        self.assertNotEqual(self.call(self.library, 73, 1, page, 3)[0], 0)
        self.assertEqual(self.contents(page), before)
        self.assertNotEqual(self.call(self.library, 73, 1, short, OUTGOING)[0], 0)
        self.assertNotEqual(self.call(self.library, 73, 2, short)[0], 0)
        for handle in (page, short, out_key, in_key):
            self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    def test_gubid_mutations_match_reference_and_preserve_failed_page(self):
        runtime = self.runtimes[6]
        page = self.call(runtime, 6, 10, PAGE_SIZE)[1]
        for kind in (OUTGOING, INCOMING):
            key_buffer = self.call(runtime, 6, 10, KEY_SIZES[kind])[1]
            self.assertEqual(self.call(self.library, 73, 1, page, kind), (0, 0))
            reference = empty_root(kind)
            rng = random.Random(20261231)

            def key(value):
                return (outgoing_key(value % 5, value - 50, -value) if kind == OUTGOING else
                        incoming_key(value % 5 + 1, value % 3, value - 50, -value))

            entries = {}
            for step in range(250):
                number = rng.randrange(80)
                probe, child = key(number), number + 1
                self.write(key_buffer, probe)
                if rng.randrange(2):
                    if probe in entries:
                        self.assertNotEqual(self.call(self.library, 73, 4, page, key_buffer, child)[0], 0)
                    else:
                        reference = insert_root(reference, probe, child)
                        entries[probe] = child
                        self.assertEqual(self.call(self.library, 73, 4, page, key_buffer, child), (0, 1))
                else:
                    reference, changed = delete_root(reference, probe)
                    entries.pop(probe, None)
                    self.assertEqual(self.call(self.library, 73, 5, page, key_buffer), (0, int(changed)))
                if step % 20 == 0:
                    self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.contents(page), reference)

            self.assertEqual(self.call(self.library, 73, 1, page, kind), (0, 0))
            reference = empty_root(kind)
            capacity = (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8)
            for number in range(capacity):
                child = 2**63 - 1 if number == 0 else number
                reference = insert_root(reference, key(number), child)
                self.write(key_buffer, key(number))
                self.assertEqual(self.call(self.library, 73, 4, page, key_buffer, child), (0, 1))
            self.assertEqual(self.contents(page), reference)
            self.write(key_buffer, key(capacity))
            for child in (0, -1, 2**63 - 1, capacity + 1):
                self.assertNotEqual(self.call(self.library, 73, 4, page, key_buffer, child)[0], 0)
                self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.call(self.library, 73, 5, page, key_buffer), (0, 0))
            self.write(key_buffer, key(capacity // 2))
            reference, changed = delete_root(reference, key(capacity // 2))
            self.assertTrue(changed)
            self.assertEqual(self.call(self.library, 73, 5, page, key_buffer), (0, 1))
            self.assertEqual(self.contents(page), reference)
            self.write(key_buffer, key(capacity))
            self.assertNotEqual(self.call(self.library, 73, 4, page, key_buffer, 2**63 - 1)[0], 0)
            self.assertEqual(self.contents(page), reference)
            reference = insert_root(reference, key(capacity), capacity + 1)
            self.assertEqual(self.call(self.library, 73, 4, page, key_buffer, capacity + 1), (0, 1))
            self.assertEqual(self.contents(page), reference)
            self.assertEqual(self.call(runtime, 6, 13, key_buffer, 0, 128)[0], 0)
            self.assertNotEqual(self.call(self.library, 73, 4, page, key_buffer, capacity + 2)[0], 0)
            self.assertNotEqual(self.call(self.library, 73, 5, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), reference)
            self.write(key_buffer, key(capacity))
            malformed = bytearray(reference)
            malformed[0] = 0
            self.write(page, malformed)
            self.assertNotEqual(self.call(self.library, 73, 4, page, key_buffer, capacity + 2)[0], 0)
            self.assertNotEqual(self.call(self.library, 73, 5, page, key_buffer)[0], 0)
            self.assertEqual(self.contents(page), bytes(malformed))
            self.assertEqual(self.call(runtime, 6, 17, key_buffer)[0], 0)
        self.assertEqual(self.call(runtime, 6, 17, page)[0], 0)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        _, _, artifact, manifest = build_library(self.root / "adjacency-root.sqlite", "adjacency-root-windows",
                                                   cc=MINGW, ar=MINGW_AR,
                                                   output_root=self.root / "build", linkage="shared")
        self.assertTrue(artifact.exists())
        self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["exports"], [1, 2, 3, 4, 5, 6, 7])
