import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest

from gubid.adjacency_key import (decode_incoming_key, decode_outgoing_key, incoming_key,
                                 incoming_prefix, outgoing_key, outgoing_prefix, prefix_upper_bound)
from gubid.build import build_library
from gubid.helper import inspect_function
from gubid.stdlib import import_source
from scripts.generate_adjacency_keys import build as generate


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AdjacencyKeyTests(unittest.TestCase):
    def test_seeded_key_order_round_trip_and_prefix_ranges(self):
        rng = random.Random(20261225)
        signed = [-(2**63), -1, 0, 1, 2**63 - 1]
        nodes = [0, 1, 2, 2**63 - 1]
        outgoing = {(source, position, edge)
                    for source in nodes for position in signed for edge in signed}
        incoming = {(target, source, position, edge)
                    for target in nodes[1:] for source in nodes for position in signed for edge in signed}
        for _ in range(500):
            source = rng.randrange(2**63)
            target = rng.randrange(1, 2**63)
            position, edge = rng.randrange(-(2**63), 2**63), rng.randrange(-(2**63), 2**63)
            outgoing.add((source, position, edge))
            incoming.add((target, source, position, edge))
        out_keys = sorted(outgoing_key(*row) for row in outgoing)
        in_keys = sorted(incoming_key(*row) for row in incoming)
        self.assertEqual([decode_outgoing_key(key) for key in out_keys], sorted(outgoing))
        self.assertEqual([decode_incoming_key(key) for key in in_keys], sorted(incoming))
        for node in nodes:
            prefix = outgoing_prefix(node)
            actual = [decode_outgoing_key(key) for key in out_keys if prefix <= key < prefix_upper_bound(prefix)]
            self.assertEqual(actual, [row for row in sorted(outgoing) if row[0] == node])
            if node:
                prefix = incoming_prefix(node)
                actual = [decode_incoming_key(key) for key in in_keys if prefix <= key < prefix_upper_bound(prefix)]
                self.assertEqual(actual, [row for row in sorted(incoming) if row[0] == node])

    def test_invalid_key_components_and_encodings(self):
        for bad in (True, -1, 2**63, 1.0, None):
            with self.subTest(source=bad), self.assertRaises(ValueError):
                outgoing_key(bad, 0, 0)
            with self.subTest(target=bad), self.assertRaises(ValueError):
                incoming_key(bad, 0, 0, 0)
        with self.assertRaises(ValueError):
            incoming_prefix(0)
        for bad in (True, -(2**63) - 1, 2**63, None):
            with self.subTest(position=bad), self.assertRaises(ValueError):
                outgoing_key(0, bad, 0)
            with self.subTest(edge=bad), self.assertRaises(ValueError):
                incoming_key(1, 0, 0, bad)
        for bad in (b"", b"\x00" * 23, b"\x80" + b"\x00" * 23, bytearray(24)):
            with self.subTest(outgoing=bad), self.assertRaises(ValueError):
                decode_outgoing_key(bad)
        for bad in (b"", b"\x00" * 32, b"\x80" + b"\x00" * 31,
                    b"\x00" * 7 + b"\x01" + b"\x80" + b"\x00" * 23, bytearray(32)):
            with self.subTest(incoming=bad), self.assertRaises(ValueError):
                decode_incoming_key(bad)
        for bad in (b"", b"\x80" + b"\x00" * 7, bytearray(8)):
            with self.subTest(prefix=bad), self.assertRaises(ValueError):
                prefix_upper_bound(bad)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GubidAdjacencyKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        database = cls.root / "adjacency.sqlite"
        import_source(71, database)
        _, _, artifact, manifest = build_library(database, "adjacency", cc=CC, ar=AR,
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
        error = function(*values, ctypes.byref(result))
        return error, result.value

    def test_gubid_encoders_match_python_and_reject_invalid_inputs(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/adjacency-keys.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        function_id = next(item["node_id"] for item in document["public_functions"] if item["external_id"] == 1)
        self.assertTrue(all(item["intention"] for item in
                            inspect_function(self.root / "adjacency.sqlite", function_id)["functions"][0]
                            ["signature"]["parameters"]))
        runtime = self.runtimes[6]
        out = self.call(runtime, 6, 10, 24)[1]
        inc = self.call(runtime, 6, 10, 32)[1]
        out2 = self.call(runtime, 6, 10, 24)[1]
        inc2 = self.call(runtime, 6, 10, 32)[1]
        short = self.call(runtime, 6, 10, 23)[1]
        rng = random.Random(20261225)
        cases = [(source, target, position, edge)
                 for source in (0, 1, 2**63 - 1) for target in (1, 2**63 - 1)
                 for position in (-(2**63), -1, 0, 1, 2**63 - 1)
                 for edge in (-(2**63), -1, 0, 1, 2**63 - 1)]
        cases.extend((rng.randrange(2**63), rng.randrange(1, 2**63),
                      rng.randrange(-(2**63), 2**63), rng.randrange(-(2**63), 2**63)) for _ in range(100))
        for source_id, target_id, position, edge_id in cases:
            self.assertEqual(self.call(self.library, 71, 1, source_id, position, edge_id, out), (0, 0))
            self.assertEqual(self.call(self.library, 71, 2, target_id, source_id, position, edge_id, inc), (0, 0))
            actual_out = bytes(self.call(runtime, 6, 12, out, index)[1] for index in range(24))
            actual_inc = bytes(self.call(runtime, 6, 12, inc, index)[1] for index in range(32))
            self.assertEqual(actual_out, outgoing_key(source_id, position, edge_id))
            self.assertEqual(actual_inc, incoming_key(target_id, source_id, position, edge_id))
            for index, expected in enumerate((source_id, position, edge_id)):
                self.assertEqual(self.call(self.library, 71, 4, out, index), (0, expected))
            for index, expected in enumerate((target_id, source_id, position, edge_id)):
                self.assertEqual(self.call(self.library, 71, 4, inc, index), (0, expected))
        for first, second in zip(cases, reversed(cases)):
            source1, target1, position1, edge1 = first
            source2, target2, position2, edge2 = second
            self.assertEqual(self.call(self.library, 71, 1, source1, position1, edge1, out), (0, 0))
            self.assertEqual(self.call(self.library, 71, 1, source2, position2, edge2, out2), (0, 0))
            self.assertEqual(self.call(self.library, 71, 2, target1, source1, position1, edge1, inc), (0, 0))
            self.assertEqual(self.call(self.library, 71, 2, target2, source2, position2, edge2, inc2), (0, 0))
            for left, right, left_key, right_key in (
                    (out, out2, outgoing_key(source1, position1, edge1), outgoing_key(source2, position2, edge2)),
                    (inc, inc2, incoming_key(target1, source1, position1, edge1),
                     incoming_key(target2, source2, position2, edge2))):
                self.assertEqual(self.call(self.library, 71, 3, left, right),
                                 (0, (left_key > right_key) - (left_key < right_key)))
                self.assertEqual(self.call(self.library, 71, 3, left, left), (0, 0))
        before_out = bytes(self.call(runtime, 6, 12, out, index)[1] for index in range(24))
        before_inc = bytes(self.call(runtime, 6, 12, inc, index)[1] for index in range(32))
        before_short = bytes(self.call(runtime, 6, 12, short, index)[1] for index in range(23))
        for args in ((-1, 0, 0, out), (1, 0, 0, short)):
            self.assertNotEqual(self.call(self.library, 71, 1, *args)[0], 0)
        for args in ((0, 0, 0, 0, inc), (1, -1, 0, 0, inc), (1, 0, 0, 0, short)):
            self.assertNotEqual(self.call(self.library, 71, 2, *args)[0], 0)
        self.assertNotEqual(self.call(self.library, 71, 3, out, inc)[0], 0)
        self.assertNotEqual(self.call(self.library, 71, 3, short, short)[0], 0)
        for handle, index in ((out, -1), (out, 3), (inc, 4), (short, 0)):
            self.assertNotEqual(self.call(self.library, 71, 4, handle, index)[0], 0)
        self.assertEqual(self.call(runtime, 6, 13, out, 0, 128)[0], 0)
        self.assertNotEqual(self.call(self.library, 71, 4, out, 0)[0], 0)
        self.assertEqual(self.call(runtime, 6, 13, out, 0, before_out[0])[0], 0)
        for index in range(8):
            self.assertEqual(self.call(runtime, 6, 13, inc, index, 0)[0], 0)
        self.assertNotEqual(self.call(self.library, 71, 4, inc, 3)[0], 0)
        for index in range(8):
            self.assertEqual(self.call(runtime, 6, 13, inc, index, before_inc[index])[0], 0)
        self.assertEqual(self.call(runtime, 6, 13, inc, 8, 128)[0], 0)
        self.assertNotEqual(self.call(self.library, 71, 4, inc, 0)[0], 0)
        self.assertEqual(self.call(runtime, 6, 13, inc, 8, before_inc[8])[0], 0)
        self.assertEqual(bytes(self.call(runtime, 6, 12, out, index)[1] for index in range(24)), before_out)
        self.assertEqual(bytes(self.call(runtime, 6, 12, inc, index)[1] for index in range(32)), before_inc)
        self.assertEqual(bytes(self.call(runtime, 6, 12, short, index)[1] for index in range(23)), before_short)
        for handle in (out, inc, out2, inc2, short):
            self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        _, _, artifact, manifest = build_library(self.root / "adjacency.sqlite", "adjacency-windows",
                                                   cc=MINGW, ar=MINGW_AR,
                                                   output_root=self.root / "build", linkage="shared")
        self.assertTrue(artifact.exists())
        self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["exports"], [1, 2, 3, 4])
