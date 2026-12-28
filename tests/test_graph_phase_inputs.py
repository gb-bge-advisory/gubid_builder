import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch

from gubid.helper import inspect_function
from gubid.native_bitmap_directory import (_pack_graph_creations, _pack_ordered_graph_creations,
                                           _resolve_graph_alias_namespaces, _validate_auto_graph_phase_operation_limit)
from gubid.native_build import _build_catalog_libraries
from gubid.native_catalog import NativeCatalogRuntime
from gubid.spec import NodeKind
from scripts.generate_graph_phase_inputs import build as generate
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AutoGraphPhaseLimitTests(unittest.TestCase):
    def test_combined_limit_and_input_shapes(self):
        check = _validate_auto_graph_phase_operation_limit
        check([], [], [], None, 0)
        check([{}], [{}], [], [{}], 3)
        for args in (([{}], [{}], [], [{}], 2), ([], [], [], None, True),
                     ([], [], [], None, -1), ([], [], [], None, 2**63),
                     (None, [], [], None, 1), ([], None, [], None, 1),
                     ([], [], [], {}, 1), ([], [], [], [{}, {}], 1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                check(*args)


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

    def test_sorted_numeric_alias_resolution(self):
        rng = random.Random(217)
        runtime, resolver = self.libraries[6], self.libraries[78]
        buffers = []

        def pack(values):
            return b"".join(value.to_bytes(8, "little") for value in values)

        def buffer(data):
            error, handle = self.call(runtime, 6, 10, len(data))
            self.assertEqual(error, 0)
            buffers.append(handle)
            self.write(handle, data)
            return handle

        try:
            empty1, empty2, empty3 = buffer(b""), buffer(b""), buffer(b"")
            self.assertEqual(self.call(resolver, 78, 3, empty1, empty2, 0, empty3), (0, 0))
            for count in (1, 2, 3, 10, 31):
                tokens = sorted(rng.sample(range(1, 500), count))
                values = [(rng.randrange(2), rng.randrange(2**63)) for _ in tokens]
                bindings = pack(item for token, pair in zip(tokens, values) for item in (token, *pair))
                selected = [rng.choice(tokens) for _ in range(count * 2)]
                requests = pack(selected)
                expected = pack(item for token in selected for item in values[tokens.index(token)])
                source, query = buffer(bindings), buffer(requests)
                reference, actual = buffer(bytes(len(expected))), buffer(bytes(len(expected)))
                limit = count + len(selected)
                self.assertEqual(self.call(resolver, 78, 2, source, query, limit, reference), (0, len(selected)))
                self.assertEqual(self.call(resolver, 78, 3, source, query, limit, actual), (0, len(selected)))
                self.assertEqual(self.contents(reference, len(expected)), expected)
                self.assertEqual(self.contents(actual, len(expected)), expected)
                self.assertEqual(self.contents(source, len(bindings)), bindings)
                self.assertEqual(self.contents(query, len(requests)), requests)
            valid = buffer(pack((3, 1, 2**63 - 1, 9, 0, 2**63 - 1)))
            requests = buffer(pack((9, 3, 9)))
            output = buffer(bytes(48))
            self.assertEqual(self.call(resolver, 78, 3, valid, requests, 5, output), (0, 3))
            self.assertEqual(self.contents(output, 48), pack((0, 2**63 - 1, 1, 2**63 - 1, 0, 2**63 - 1)))
            for data in (pack((3, 0, 0, 3, 1, 0)), pack((9, 0, 0, 3, 1, 0)),
                         pack((0, 0, 0)), pack((1, 2, 0)), pack((1, 0, 2**63)), bytes(23)):
                source = buffer(data)
                self.assertNotEqual(self.call(resolver, 78, 3, source, empty2, 2, empty3)[0], 0)
                self.assertEqual(self.contents(source, len(data)), data)
            for token in (0, 1, 4, 10, 2**63):
                query = buffer(pack((token,)))
                self.assertNotEqual(self.call(resolver, 78, 3, valid, query, 3, buffer(bytes(16)))[0], 0)
            partial_query, partial_output = buffer(pack((3, 10))), buffer(bytes(32))
            self.assertNotEqual(self.call(resolver, 78, 3, valid, partial_query, 4, partial_output)[0], 0)
            self.assertEqual(self.contents(partial_output, 16), pack((1, 2**63 - 1)))
            self.assertEqual(self.contents(partial_query, 16), pack((3, 10)))
            for source, query, limit, destination in (
                    (valid, requests, 4, output), (valid, requests, -1, output),
                    (valid, requests, 5, buffer(bytes(47))), (valid, requests, 5, valid),
                    (valid, valid, 5, output)):
                self.assertNotEqual(self.call(resolver, 78, 3, source, query, limit, destination)[0], 0)
            self.assertEqual(self.contents(valid, 48), pack((3, 1, 2**63 - 1, 9, 0, 2**63 - 1)))
            self.assertEqual(self.contents(requests, 24), pack((9, 3, 9)))
        finally:
            for handle in buffers:
                self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    def test_combined_sorted_graph_alias_resolution(self):
        runtime, resolver = self.libraries[6], self.libraries[78]
        buffers = []

        def pack(values):
            return b"".join(value.to_bytes(8, "little") for value in values)

        def buffer(data):
            error, handle = self.call(runtime, 6, 10, len(data))
            self.assertEqual(error, 0)
            buffers.append(handle)
            self.write(handle, data)
            return handle

        try:
            data = [pack((1, 0, 10, 5, 0, 20)), pack((5, 1, 5)), bytes(48),
                    pack((1, 1, 2**63 - 1)), pack((1, 1)), bytes(32)]
            handles = [buffer(item) for item in data]
            self.assertEqual(self.call(resolver, 78, 4, *handles, 8), (0, 5))
            self.assertEqual(self.contents(handles[2], 48), pack((0, 20, 0, 10, 0, 20)))
            self.assertEqual(self.contents(handles[5], 32), pack((1, 2**63 - 1, 1, 2**63 - 1)))
            saved = [self.contents(handle, len(item)) for handle, item in zip(handles, data)]
            for left in range(6):
                for right in range(left + 1, 6):
                    alias = handles.copy()
                    alias[right] = alias[left]
                    self.assertNotEqual(self.call(resolver, 78, 4, *alias, 8)[0], 0)
                    self.assertEqual([self.contents(handle, len(item)) for handle, item in zip(handles, data)], saved)
            self.assertNotEqual(self.call(resolver, 78, 4, *handles, 7)[0], 0)
            self.assertEqual([self.contents(handle, len(item)) for handle, item in zip(handles, data)], saved)
            self.assertNotEqual(self.call(resolver, 78, 4, *handles, -1)[0], 0)
            for index, malformed in ((0, bytes(23)), (1, bytes(7)), (3, bytes(23)), (4, bytes(7))):
                invalid = handles.copy()
                invalid[index] = buffer(malformed)
                self.assertNotEqual(self.call(resolver, 78, 4, *invalid, 8)[0], 0)
                self.assertEqual([self.contents(handle, len(item)) for handle, item in zip(handles, data)], saved)
            missing = buffer(pack((1, 2)))
            node_output, edge_output = buffer(bytes(48)), buffer(bytes(32))
            self.assertNotEqual(self.call(resolver, 78, 4, handles[0], handles[1], node_output,
                                          handles[3], missing, edge_output, 8)[0], 0)
            self.assertEqual(self.contents(node_output, 48), pack((0, 20, 0, 10, 0, 20)))
            self.assertEqual(self.contents(edge_output, 16), pack((1, 2**63 - 1)))
            self.assertEqual(self.contents(missing, 16), pack((1, 2)))
            empty = [buffer(b"") for _ in range(6)]
            self.assertEqual(self.call(resolver, 78, 4, *empty, 0), (0, 0))
        finally:
            for handle in buffers:
                self.assertEqual(self.call(runtime, 6, 17, handle)[0], 0)

    def test_combined_alias_outputs_are_applied_only_after_both_validate(self):
        runtime = NativeCatalogRuntime(self.libraries)
        node, edge = {"id": "shared"}, {"id": "shared"}
        read = runtime.read_buffer
        reads = []

        def malformed_second_output(handle, size):
            data = read(handle, size)
            reads.append(1)
            return (2).to_bytes(8, "little") + data[8:] if len(reads) == 2 else data

        with patch.object(runtime, "read_buffer", side_effect=malformed_second_output):
            with self.assertRaisesRegex(ValueError, "Invalid graph alias resolution output"):
                _resolve_graph_alias_namespaces(
                    runtime, (([(node, "id")], {"shared": 10}, "node"),
                              ([(edge, "id")], {"shared": -7}, "edge")))
        self.assertEqual((node, edge), ({"id": "shared"}, {"id": "shared"}))
        self.assertEqual(len(reads), 2)

    def test_seeded_combined_alias_resolution_matches_separate_calls(self):
        rng = random.Random(1471)
        runtime, resolver = self.libraries[6], self.libraries[78]

        def pack(values):
            return b"".join(value.to_bytes(8, "little") for value in values)

        for case in range(24):
            streams = []
            for _ in range(2):
                tokens = sorted(rng.sample(range(1, 200), rng.randrange(0, 25)))
                values = [(rng.randrange(2), rng.randrange(2**63)) for _ in tokens]
                chosen = [rng.choice(tokens) for _ in range(rng.randrange(0, 35))] if tokens else []
                bindings = pack(item for token, pair in zip(tokens, values) for item in (token, *pair))
                requests = pack(chosen)
                expected = pack(item for token in chosen for item in values[tokens.index(token)])
                streams.append((bindings, requests, expected, len(tokens) + len(chosen)))
            buffers = []
            try:
                for bindings, requests, expected, _ in streams:
                    for data in (bindings, requests, bytes(len(expected))):
                        error, handle = self.call(runtime, 6, 10, len(data))
                        self.assertEqual(error, 0)
                        buffers.append(handle)
                        self.write(handle, data)
                total_limit = sum(stream[3] for stream in streams)
                for index, (_, requests, expected, budget) in enumerate(streams):
                    source, query, output = buffers[index * 3:index * 3 + 3]
                    self.assertEqual(self.call(resolver, 78, 3, source, query, budget, output),
                                     (0, len(requests) // 8), case)
                    self.assertEqual(self.contents(output, len(expected)), expected)
                self.assertEqual(self.call(resolver, 78, 4, *buffers, total_limit),
                                 (0, sum(len(stream[1]) // 8 for stream in streams)), case)
                for index, (bindings, requests, expected, _) in enumerate(streams):
                    source, query, output = buffers[index * 3:index * 3 + 3]
                    self.assertEqual(self.contents(source, len(bindings)), bindings)
                    self.assertEqual(self.contents(query, len(requests)), requests)
                    self.assertEqual(self.contents(output, len(expected)), expected)
                if total_limit:
                    self.assertNotEqual(self.call(resolver, 78, 4, *buffers, total_limit - 1)[0], 0)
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
