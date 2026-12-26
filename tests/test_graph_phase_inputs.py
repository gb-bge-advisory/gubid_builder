import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from gubid.helper import inspect_function
from gubid.native_bitmap_directory import _pack_graph_creations, _pack_ordered_graph_creations
from gubid.native_build import _build_catalog_libraries
from gubid.spec import NodeKind
from scripts.generate_graph_phase_inputs import build as generate
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GraphPhaseInputTests(unittest.TestCase):
    call = leaf_tests.GubidAdjacencyLeafTests.call
    write = leaf_tests.GubidAdjacencyLeafTests.write
    contents = leaf_tests.GubidAdjacencyLeafTests.contents

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        paths = _build_catalog_libraries(cls.root / "build", "graph-inputs", (78,), cc=CC, ar=AR)
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str((cls.root / "build" / "test-versions").resolve()))
        cls.libraries = {library: ctypes.CDLL(str(paths[library])) for library in (6, 9, 78)}
        cls.runtimes = {6: cls.libraries[6]}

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

    def test_creation_stream_consistency_and_limits(self):
        operations = [
            {"op": "edge", "id": 1, "source": 0, "target": 10, "kind": 1, "position": 0},
            {"op": "node", "id": 10, "kind": int(NodeKind.BLOCK), "intention": "first"},
            {"op": "constant", "id": 11, "value": "value", "intention": "second"},
            {"op": "edge", "id": -2, "source": 10, "target": 11, "kind": 1, "position": 1},
        ]
        nodes, edges, _, _, _ = _pack_graph_creations(operations, 4, 4096, 9, allocate_overflow=True)
        ordered, _, _ = _pack_ordered_graph_creations(operations, 4, 4096, 9, allocate_overflow=True)
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/graph-phase-inputs.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        database = self.root / "build" / "compiled-data" / "graph-inputs-78.sqlite"
        signature = inspect_function(database, document["public_functions"][0]["node_id"])["functions"][0]["signature"]
        self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
        self.assertTrue(all(result["intention"] for result in signature["returns"]))
        runtime, validator = self.libraries[6], self.libraries[78]
        buffers = []

        def buffer(data):
            error, handle = self.call(runtime, 6, 10, len(data))
            self.assertEqual(error, 0)
            buffers.append(handle)
            self.write(handle, data)
            return handle

        try:
            grouped = [buffer(nodes), buffer(edges)]
            good = buffer(ordered)
            budget = len(nodes) + len(edges)
            self.assertEqual(self.call(validator, 78, 1, *grouped, good, 4, budget), (0, 4))
            empty = buffer(b"")
            self.assertEqual(self.call(validator, 78, 1, empty, empty, empty, 0, 0), (0, 0))
            for entry_limit, byte_limit in ((3, budget), (4, budget - 1), (-1, budget), (4, -1)):
                self.assertNotEqual(self.call(validator, 78, 1, *grouped, good, entry_limit, byte_limit)[0], 0)
            changed = bytearray(ordered)
            changed[16] ^= 1
            bad_family = bytearray(ordered)
            bad_family[0] = 2
            bad_size = bytearray(ordered)
            bad_size[8] = 55
            for invalid in (bytes(changed), bytes(bad_family), bytes(bad_size), ordered[:-1], ordered + b"\x00"):
                with self.subTest(length=len(invalid)):
                    bad = buffer(invalid)
                    self.assertNotEqual(self.call(validator, 78, 1, *grouped, bad, 4, budget)[0], 0)
                    self.assertEqual(self.contents(bad, len(invalid)), invalid)
            for bad_nodes, bad_edges in ((nodes[:-1], edges), (nodes, edges + b"\x00")):
                self.assertNotEqual(self.call(validator, 78, 1, buffer(bad_nodes), buffer(bad_edges),
                                              good, 4, budget + 1)[0], 0)
            self.assertEqual(self.contents(grouped[0], len(nodes)), bytes(nodes))
            self.assertEqual(self.contents(grouped[1], len(edges)), bytes(edges))
            self.assertEqual(self.contents(good, len(ordered)), bytes(ordered))
        finally:
            for handle in buffers:
                self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    def test_seeded_interleaved_streams_and_mismatches(self):
        rng = random.Random(907)
        runtime, validator = self.libraries[6], self.libraries[78]
        for case in range(20):
            grouped = [bytearray(), bytearray()]
            ordered = bytearray()
            entries = rng.randrange(1, 7)
            for _ in range(entries):
                family = rng.randrange(2)
                size = rng.randrange(16, 97) if family == 0 else 56
                payload = bytes(rng.randrange(256) for _ in range(size))
                grouped[family].extend(payload)
                ordered.extend(family.to_bytes(8, "little") + size.to_bytes(8, "little") + payload)
            buffers = []
            try:
                for data in (*grouped, ordered):
                    error, handle = self.call(runtime, 6, 10, len(data))
                    self.assertEqual(error, 0)
                    buffers.append(handle)
                    self.write(handle, data)
                budget = sum(len(data) for data in grouped)
                self.assertEqual(self.call(validator, 78, 1, *buffers, entries, budget), (0, entries), case)
                changed = bytearray(ordered)
                index = rng.randrange(16, len(changed))
                changed[index] ^= 0x80
                self.write(buffers[2], changed)
                self.assertNotEqual(self.call(validator, 78, 1, *buffers, entries, budget)[0], 0, case)
                self.assertEqual(self.contents(buffers[2], len(changed)), bytes(changed))
            finally:
                for handle in buffers:
                    self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        paths = _build_catalog_libraries(self.root / "windows-build", "graph-inputs-win", (78,),
                                         cc=MINGW, ar=MINGW_AR)
        self.assertTrue(paths[78].exists())


if __name__ == "__main__":
    unittest.main()
