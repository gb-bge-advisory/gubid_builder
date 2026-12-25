from contextlib import closing, nullcontext
import ctypes
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

from gubid.build import build, build_library
from gubid.example import create_binary_example, create_consumer_example, create_example
from gubid.intention import (COMPRESSED_MAGIC, MAX_LEGACY_METADATA, describe_node, graph, metadata_source,
                             read_library, set_intention)
from gubid.library import export_function, set_library_id
from gubid.native_catalog import inspect_native_intention_graph
from gubid.spec import NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import catalog


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


class IntentionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "library.sqlite"
        create_example(self.db, user_function=True)
        set_library_id(self.db, 300)
        export_function(self.db, RESERVED_NODE_ID_MAX + 1, 42)

    def test_graph_follows_references_handles_cycles_and_retains_authored_text(self):
        base = RESERVED_NODE_ID_MAX + 1
        set_intention(self.db, base, "Why: preserve meaning. Comment: café 🌍.")
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                               (base + 100, NodeKind.BLOCK, "Unrelated private node"))
            connection.execute(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 99)",
                (base + 20, base),
            )
        result = describe_node(self.db, base)
        nodes = {item["id"]: item for item in result["nodes"]}
        self.assertIn("café 🌍", nodes[base]["intention"])
        self.assertIn(base + 20, nodes)
        self.assertNotIn(base + 100, nodes)
        self.assertTrue(any(edge["source_id"] == base + 20 and edge["target_id"] == base
                            for edge in result["edges"]))

    def test_graph_reads_only_reachable_nodes_and_orders_mixed_edges(self):
        root = RESERVED_NODE_ID_MAX + 1
        unrelated = root + 100
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                               (unrelated, NodeKind.BLOCK, "unreachable"))
            connection.executemany("INSERT INTO edges (id, source_id, target_id, kind, position) VALUES (?, ?, ?, ?, ?)",
                                   [(-2, root, root, 2, -1), (-1, root, root + 1, 2, -1)])
            connection.execute(
                "INSERT INTO library_imports (local_node_id, library_id, external_id) VALUES (?, 9, 2)",
                (root,))
        with closing(sqlite3.connect(self.db)) as connection:
            trace = []
            connection.set_trace_callback(trace.append)
            result = graph(connection, [root, root])
            self.assertNotIn(unrelated, {item["id"] for item in result["nodes"]})
            self.assertEqual([edge["id"] for edge in result["edges"] if edge["source_id"] == root][:2], [-2, -1])
            self.assertEqual(result["imports"], [{"local_node_id": root, "library_id": 9, "external_id": 2,
                                                  "source": "external", "bundle_version": None}])
            self.assertFalse(any(f"WHERE id = {unrelated}" in query for query in trace))
            self.assertTrue(all("WHERE" in query for query in trace if query.startswith("SELECT")))
            plan = connection.execute(
                "EXPLAIN QUERY PLAN SELECT id FROM edges WHERE source_id = ? ORDER BY position, id", (root,)
            ).fetchall()
            self.assertTrue(any("edges_source" in row[3] for row in plan))
            with self.assertRaisesRegex(ValueError, "missing node"):
                graph(connection, [str(root)])

    def test_graph_matches_full_scan_for_multiple_roots(self):
        root = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 0)",
                               (root + 20, root))
            nodes = {row[0]: {"id": row[0], "kind": row[1], "intention": row[2], "activated": row[3]}
                     for row in connection.execute("SELECT id, kind, intention, activated FROM raw_nodes")}
            edges = [{"id": row[0], "source_id": row[1], "target_id": row[2], "kind": row[3], "position": row[4]}
                     for row in connection.execute(
                         "SELECT id, source_id, target_id, kind, position FROM edges ORDER BY source_id, position, id")]
            reached, pending = set(), [root, root + 20, root]
            while pending:
                node = pending.pop()
                if node not in reached:
                    reached.add(node)
                    pending.extend(edge["target_id"] for edge in edges if edge["source_id"] == node)
            self.assertEqual(graph(connection, [root, root + 20, root]), {
                "nodes": [nodes[node] for node in sorted(reached)],
                "edges": [edge for edge in edges if edge["source_id"] in reached],
                "imports": [],
            })

    def test_graph_limits_count_reachable_nodes_and_edges(self):
        root = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 0)",
                               (root + 20, root))
        expected = describe_node(self.db, root)
        node_count, edge_count = len(expected["nodes"]), len(expected["edges"])
        self.assertEqual(describe_node(self.db, root, max_nodes=node_count, max_edges=edge_count), expected)
        for options in ({"max_nodes": node_count - 1}, {"max_edges": edge_count - 1}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "exceeds limit"):
                describe_node(self.db, root, **options)
        for invalid in (-1, True, 2**63):
            for name in ("max_nodes", "max_edges"):
                with self.subTest(invalid=invalid, name=name), self.assertRaises(ValueError):
                    describe_node(self.db, root, **{name: invalid})
        with closing(sqlite3.connect(self.db)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)):
            self.assertEqual(inspect_native_intention_graph(
                None, 1, 4, root, max_nodes=node_count, max_edges=edge_count), expected)
            for options in ({"max_nodes": node_count - 1}, {"max_edges": edge_count - 1}):
                with self.subTest(native=options), self.assertRaisesRegex(ValueError, "exceeds limit"):
                    inspect_native_intention_graph(None, 1, 4, root, **options)
        for flag in ("--max-nodes", "--max-edges"):
            result = subprocess.run([sys.executable, "-m", "gubid", "intention-graph", str(self.db),
                                     str(root), flag, "0"], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("exceeds limit", result.stderr)

    def test_native_intention_graph_preserves_library_resolution(self):
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=300, external_id=42)
        root = RESERVED_NODE_ID_MAX + 1
        document = {"library_id": 300, "exports": [{"external_id": 42, "local_node_id": 9}],
                    "nodes": [{"id": 9, "intention": "published"}], "edges": []}
        with closing(sqlite3.connect(caller)) as connection, \
             patch("gubid.native_catalog._native_staging_connection", return_value=nullcontext(connection)), \
             patch("gubid.intention.read_library", return_value=document):
            expected = describe_node(caller, root, ["library"])
            actual = inspect_native_intention_graph(None, 1, 4, root, ["library"])
            self.assertEqual(actual, expected)
            self.assertEqual(actual["dependencies"][0]["status"], "resolved")
            self.assertEqual(inspect_native_intention_graph(
                None, 1, 4, root, ["library"], max_nodes=len(expected["nodes"]),
                max_edges=len(expected["edges"])), expected)
            with self.assertRaisesRegex(ValueError, "Duplicate intention metadata"):
                inspect_native_intention_graph(None, 1, 4, root, ["library", "library"])

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_shared_library_contains_snapshot_accessible_without_loading(self):
        base = RESERVED_NODE_ID_MAX + 1
        set_intention(self.db, base, "Why: publish this example, including café.")
        _, _, library, _ = build_library(self.db, "intention", cc=CC, ar=AR,
                                          output_root=self.root / "build", linkage="shared")
        document = read_library(library)
        self.assertEqual(document["exports"], [{"local_node_id": base, "external_id": 42}])
        nodes = {item["id"]: item for item in document["nodes"]}
        self.assertIn("including café", nodes[base]["intention"])
        self.assertIn(base + 20, nodes)
        self.assertNotIn("integer_constants", document)
        native = ctypes.CDLL(str(library))
        function = native.gubid_lib_300_intentions_v1
        function.argtypes = [ctypes.POINTER(ctypes.c_size_t)]
        function.restype = ctypes.POINTER(ctypes.c_ubyte)
        size = ctypes.c_size_t()
        blob = ctypes.string_at(function(ctypes.byref(size)), size.value)
        self.assertIn(b"GUBID.INTENTIONS.V1", blob)
        if os.name == "nt":
            import _ctypes
            _ctypes.FreeLibrary(native._handle)
            native._handle = 0
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=300, external_id=42)
        dependency, = describe_node(caller, base, [library])["dependencies"]
        self.assertEqual((dependency["status"], dependency["external_id"]), ("resolved", 42))
        self.assertIn("including café", next(node for node in dependency["nodes"]
                                             if node["id"] == base)["intention"])
        set_intention(self.db, base, "Edited after building.")
        self.assertIn("including café", read_library(library)["nodes"][
            next(i for i, item in enumerate(document["nodes"]) if item["id"] == base)
        ]["intention"])
        result = subprocess.run([sys.executable, "-m", "gubid", "library-intentions", str(library)],
                                capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), document)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_dll_metadata_can_be_inspected_on_linux(self):
        _, _, library, _ = build_library(self.db, "win", cc=MINGW, ar=MINGW_AR,
                                          output_root=self.root / "build", linkage="shared")
        self.assertEqual(read_library(library)["library_id"], 300)
        self.assertEqual(read_library(library)["exports"][0]["external_id"], 42)

    def test_missing_and_truncated_binary_metadata_are_rejected(self):
        binary = self.root / "bad.dll"
        binary.write_bytes(b"not a library")
        with self.assertRaisesRegex(ValueError, "no published"):
            read_library(binary)
        binary.write_bytes(b"\x00GUBID.INTENTIONS.V1\x00\x02")
        with self.assertRaisesRegex(ValueError, "Truncated"):
            read_library(binary)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_compressed_metadata_is_published_and_inspected(self):
        with patch("gubid.intention.MAX_LEGACY_METADATA", 0):
            _, _, library, _ = build_library(self.db, "compressed", cc=CC, ar=AR,
                                              output_root=self.root / "build", linkage="shared")
        document = read_library(library)
        self.assertEqual(document["exports"][0]["external_id"], 42)
        native = ctypes.CDLL(str(library))
        function = native.gubid_lib_300_intentions_v2
        function.argtypes = [ctypes.POINTER(ctypes.c_size_t)]
        function.restype = ctypes.POINTER(ctypes.c_ubyte)
        size = ctypes.c_size_t()
        blob = ctypes.string_at(function(ctypes.byref(size)), size.value)
        self.assertTrue(blob.startswith(COMPRESSED_MAGIC))
        if os.name == "nt":
            import _ctypes
            _ctypes.FreeLibrary(native._handle)
            native._handle = 0
        result = subprocess.run([sys.executable, "-m", "gubid", "library-intentions", str(library)],
                                capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), document)

    def test_compressed_metadata_rejects_malformed_and_oversized_streams(self):
        binary = self.root / "compressed.dll"
        document = {"format": "gubid-library-intentions", "version": 1, "library_id": 300,
                    "implementation": "native", "exports": [], "nodes": [], "edges": [], "imports": []}
        payload = json.dumps(document).encode()
        compressed = zlib.compress(payload)

        def write(data):
            binary.write_bytes(b"x" * (1024 * 1024 - 5) + COMPRESSED_MAGIC + len(data).to_bytes(8, "little") + data)

        write(compressed)
        self.assertEqual(read_library(binary), document)
        for bad in (b"not zlib", compressed[:-1], compressed + b"trailing", compressed + compressed):
            write(bad)
            with self.assertRaisesRegex(ValueError, "compressed"):
                read_library(binary)
        write(zlib.compress(b"x" * 257))
        with patch("gubid.intention.MAX_METADATA", 256), self.assertRaisesRegex(ValueError, "compressed"):
            read_library(binary)
        binary.write_bytes(COMPRESSED_MAGIC + (257).to_bytes(8, "little"))
        with patch("gubid.intention.MAX_METADATA", 256), self.assertRaisesRegex(ValueError, "length"):
            read_library(binary)

    def test_metadata_larger_than_legacy_limit_round_trips(self):
        document = {"format": "gubid-library-intentions", "version": 1, "library_id": 300,
                    "implementation": "native", "exports": [], "nodes": [], "edges": [], "imports": [],
                    "description": "x" * MAX_LEGACY_METADATA}
        source = metadata_source(document)
        initializer = source.split("{", 1)[1].split("}", 1)[0]
        data = bytes(int(value) for value in initializer.split(","))
        self.assertTrue(data.startswith(COMPRESSED_MAGIC))
        binary = self.root / "large.dll"
        binary.write_bytes(data)
        self.assertEqual(read_library(binary), document)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_caller_resolves_standard_gubid_function_and_only_its_graph(self):
        caller = self.root / "caller.sqlite"
        create_consumer_example(caller, library_id=1, external_id=2, standard=True)
        _, executable = build(caller, "standard", cc=CC, ar=AR,
                              output_root=self.root / "build", linkage="shared")
        version = catalog()["bundle_version"]
        suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
        library = executable.parent / f"gubid-stdlib-t8-b{version}-l1{suffix}"
        unresolved = describe_node(caller, RESERVED_NODE_ID_MAX + 1)
        self.assertEqual(unresolved["dependencies"][0]["status"], "unresolved")
        result = describe_node(caller, RESERVED_NODE_ID_MAX + 1, [library])
        dependency, = result["dependencies"]
        self.assertEqual((dependency["status"], dependency["external_id"]), ("resolved", 2))
        nodes = {item["id"]: item for item in dependency["nodes"]}
        self.assertIn("maximum signed 64-bit", nodes[1000100]["intention"])
        self.assertNotIn(1000000, nodes)
        self.assertEqual(read_library(library)["bundle_version"], version)
        with closing(sqlite3.connect(caller)) as connection, connection:
            connection.execute("UPDATE library_imports SET bundle_version = 3")
        self.assertEqual(describe_node(caller, RESERVED_NODE_ID_MAX + 1, [library])
                         ["dependencies"][0]["status"], "unresolved")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_native_standard_functions_publish_honest_summaries(self):
        caller = self.root / "binary.sqlite"
        create_binary_example(caller)
        _, executable = build(caller, "native", cc=CC, ar=AR,
                              output_root=self.root / "build", linkage="shared")
        version = catalog()["bundle_version"]
        suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
        library = executable.parent / f"gubid-stdlib-t8-b{version}-l3{suffix}"
        document = read_library(library)
        self.assertEqual(document["implementation"], "native")
        self.assertEqual(document["nodes"], [])
        self.assertEqual(len(document["exports"]), 34)
        result = describe_node(caller, RESERVED_NODE_ID_MAX + 1, [library])
        self.assertEqual({item["external_id"] for item in result["dependencies"]}, {1, 15})
        self.assertTrue(all(item["status"] == "resolved" for item in result["dependencies"]))
        self.assertTrue(all(item["function"]["intention"] for item in result["dependencies"]))

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_native_runtime_publishes_metadata(self):
        caller = self.root / "binary.sqlite"
        create_binary_example(caller)
        _, executable = build(caller, "windows-native", cc=MINGW, ar=MINGW_AR, windows=True,
                              output_root=self.root / "build", linkage="shared")
        version = catalog()["bundle_version"]
        document = read_library(executable.parent / f"gubid-stdlib-t8-b{version}-l3.dll")
        self.assertEqual(document["implementation"], "native")
        self.assertTrue(all(item["intention"] for item in document["exports"]))

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_old_bundle_version_stays_pinned(self):
        caller = self.root / "old.sqlite"
        create_consumer_example(caller, library_id=1, external_id=2, standard=True)
        with closing(sqlite3.connect(caller)) as connection, connection:
            connection.execute("UPDATE library_imports SET bundle_version = 3")
        _, executable = build(caller, "old", cc=CC, ar=AR,
                              output_root=self.root / "build", linkage="shared")
        suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
        document = read_library(executable.parent / f"gubid-stdlib-t8-b3-l1{suffix}")
        self.assertEqual(document["bundle_version"], 3)
        self.assertEqual(next(node for node in document["nodes"] if node["id"] == 1000100)
                         ["intention"], "")


if __name__ == "__main__":
    unittest.main()
