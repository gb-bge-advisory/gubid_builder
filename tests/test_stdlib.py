import json
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing

from gubid.build import _libraries, _shared_name, _target, build, build_library
from gubid.example import create_consumer_example, create_library_example
from gubid.library import bind_function, library_info
from gubid.spec import NodeKind, RESERVED_NODE_ID_MAX
from gubid.intention import read_library
from gubid.stdlib import catalog, resolve


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


class StandardLibraryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = self.root / "build"

    def consumer(self, external_id=1):
        path = self.root / f"consumer-{external_id}.sqlite"
        create_consumer_example(path, library_id=1, external_id=external_id, standard=True)
        return path

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_auto_resolves_both_functions_and_reuses_cache(self):
        minimum, maximum = self.consumer(1), self.consumer(2)
        self.assertEqual(library_info(minimum)["imports"][0]["source"], "standard")
        _, binary = build(minimum, "minimum", cc=CC, ar=AR, output_root=self.output)
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, f"{-(2**63)}\n")
        with patch("gubid.build.build_library", side_effect=AssertionError("cache was rebuilt")):
            _, binary = build(maximum, "maximum", cc=CC, ar=AR, output_root=self.output)
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, f"{2**63 - 1}\n")
        self.assertEqual(len(list((self.output / "compiled-data" / "stdlib").rglob("manifest.json"))), 1)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_explicit_external_library_id_does_not_resolve_to_standard_library(self):
        library, consumer = self.root / "own.sqlite", self.root / "caller.sqlite"
        create_library_example(library, library_id=1, external_id=1)
        create_consumer_example(consumer, library_id=1, external_id=1)
        with self.assertRaisesRegex(ValueError, "Missing library 1 external function 1"):
            build(consumer, "missing", cc=CC, ar=AR, output_root=self.output)
        _, _, _, manifest = build_library(library, "own", cc=CC, ar=AR, output_root=self.output)
        _, binary = build(consumer, "own-caller", cc=CC, ar=AR, output_root=self.output,
                          libraries=[manifest])
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "42\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_unknown_pinned_bundle_is_not_silently_substituted(self):
        database = self.consumer()
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("UPDATE library_imports SET bundle_version = 999")
        with self.assertRaisesRegex(ValueError, "Unsupported standard-library bundle version: 999"):
            build(database, "wrong-version", cc=CC, ar=AR, output_root=self.output)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_used_imports_with_conflicting_origins_are_rejected(self):
        database = self.consumer()
        base = RESERVED_NODE_ID_MAX + 1
        local_id, call_id, arguments = base + 23, base + 24, base + 25
        bind_function(database, local_id, 1, 2)
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (call_id, NodeKind.FUNCTION_CALL), (arguments, NodeKind.ARGUMENT_LIST),
            ])
            for source, target in (
                (base + 13, base + 14), (base + 16, base + 21), (base + 17, call_id)
            ):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                    (target, source),
                )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(call_id, local_id, 2, 0), (call_id, arguments, 1, 1)],
            )
        with self.assertRaisesRegex(ValueError, "Conflicting library sources for ID 1"):
            build(database, "conflict", cc=CC, ar=AR, output_root=self.output)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_incomplete_or_mismatched_cache_is_rejected(self):
        database = self.consumer()
        build(database, "first", cc=CC, ar=AR, output_root=self.output)
        manifest = next((self.output / "compiled-data" / "stdlib").rglob("manifest.json"))
        document = json.loads(manifest.read_text())
        document["exports"] = [1]
        manifest.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "Invalid standard-library cache"):
            build(database, "bad-exports", cc=CC, ar=AR, output_root=self.output)
        document["exports"] = [1, 2]
        manifest.write_text(json.dumps(document))
        (manifest.parent / document["archive"]).unlink()
        with self.assertRaisesRegex(ValueError, "Invalid standard-library cache"):
            build(database, "missing-archive", cc=CC, ar=AR, output_root=self.output)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_old_abi_cache_is_preserved_and_not_reused(self):
        database = self.consumer()
        old = self.output / "compiled-data" / "stdlib" / _target(CC) / "bundle-1"
        for linkage in ("static", "shared"):
            directory = old / ("library-1" if linkage == "static" else "shared-library-1")
            directory.mkdir(parents=True)
            (directory / "manifest.json").write_text('{"abi": "old"}')
            old_runtime = self.output / "test-versions" / _shared_name("gubid-stdlib-b1-l1", _target(CC))
            old_runtime.parent.mkdir(parents=True, exist_ok=True)
            if not old_runtime.exists():
                old_runtime.write_text("old runtime")
            _, binary = build(database, f"new-{linkage}", cc=CC, ar=AR,
                              output_root=self.output, linkage=linkage)
            self.assertEqual(subprocess.run([str(binary)], capture_output=True, text=True,
                                            check=True).stdout, f"{-(2**63)}\n")
            self.assertEqual((directory / "manifest.json").read_text(), '{"abi": "old"}')
            self.assertEqual(old_runtime.read_text(), "old runtime")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_previous_toolchain_cache_and_shared_runtime_are_preserved(self):
        database = self.consumer()
        old = self.output / "compiled-data" / "stdlib" / _target(CC) / "toolchain-v6" / "bundle-7"
        for linkage in ("static", "shared"):
            directory = old / ("library-1" if linkage == "static" else "shared-library-1")
            directory.mkdir(parents=True)
            (directory / "manifest.json").write_text('{"abi": "old"}')
            old_runtime = self.output / "test-versions" / _shared_name("gubid-stdlib-t6-b7-l1", _target(CC))
            old_runtime.parent.mkdir(parents=True, exist_ok=True)
            old_runtime.write_text("old runtime")
            _, binary = build(database, f"v7-{linkage}", cc=CC, ar=AR,
                              output_root=self.output, linkage=linkage)
            self.assertEqual(subprocess.run([str(binary)], capture_output=True, text=True,
                                            check=True).stdout, f"{-(2**63)}\n")
            self.assertEqual((directory / "manifest.json").read_text(), '{"abi": "old"}')
            self.assertEqual(old_runtime.read_text(), "old runtime")

    def test_catalog_rejects_duplicate_library_ids(self):
        document = catalog()
        entries = {item["library_id"]: item for item in document["libraries"]}
        document["bundle_version"] = 4
        document["libraries"].append(document["libraries"][0])
        (self.root / "catalog.json").write_text(json.dumps(document))
        for library_id in (5, 6, 8, 84, 85):
            entry = entries[library_id]
            (self.root / entry["source"].replace(".c", ".json")).write_text(json.dumps(entry))
        (self.root / "positioned-buffer-functions.json").write_text("[]")
        with patch("gubid.stdlib.ROOT", self.root):
            with self.assertRaisesRegex(ValueError, "Invalid standard-library catalog entry"):
                catalog()

    def test_unknown_standard_function_is_rejected_without_creating_a_node(self):
        database = self.consumer()
        local_id = RESERVED_NODE_ID_MAX + 100
        with self.assertRaisesRegex(ValueError, "Unknown standard library function"):
            bind_function(database, local_id, 1, 999, standard=True)
        with closing(sqlite3.connect(database)) as connection:
            self.assertIsNone(connection.execute(
                "SELECT id FROM raw_nodes WHERE id = ?", (local_id,)
            ).fetchone())

    def test_native_compiler_manifests_list_every_catalog_function(self):
        # The compiler holds each export list as a constant; adding a function must extend it.
        document = json.loads((Path(__file__).resolve().parents[1] / "gubid" / "data" / "tools"
                               / "gubid.json").read_text(encoding="utf-8"))
        listed = {}
        for constant in document["text_constants"]:
            value = constant["value"]
            if value.startswith('"abi":"gubid-') and '"exports":' in value:
                item = json.loads("{" + value + "}")
                listed[item["abi"]] = item["exports"]
        checked = set()
        for entry in catalog()["libraries"]:
            if entry.get("abi") in listed:
                checked.add(entry["library_id"])
                with self.subTest(library=entry["library_id"]):
                    self.assertEqual(listed[entry["abi"]],
                                     sorted(item["external_id"] for item in entry["functions"]))
        self.assertLessEqual({3, 6, 84, 85}, checked)

    def test_buffer_functions_are_available_only_in_bundle_seven(self):
        for version, expected in ((5, False), (6, False), (7, True)):
            entry = next(item for item in catalog(version)["libraries"] if item["library_id"] == 6)
            self.assertEqual(any(item["external_id"] == 18 for item in entry["functions"]), expected)
        self.assertEqual(catalog()["bundle_version"], 7)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_pinned_shared_file_libraries_publish_only_their_bundle_functions(self):
        for version, count in ((6, 9), (7, 28)):
            manifest, = resolve([(6, 5, 1, version)], self.output, CC, AR, linkage="shared")
            document = json.loads(manifest.read_text(encoding="utf-8"))
            library = read_library(manifest.parent / document["archive"])
            self.assertEqual(library["bundle_version"], version)
            self.assertEqual([item["external_id"] for item in library["exports"]],
                             list(range(1, count + 1)))
            self.assertTrue(all(item["intention"] for item in library["exports"]))

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_duplicate_bundles_must_have_identical_artifacts(self):
        first, = resolve([(6, 5, 1, 7)], self.root / "one", CC, AR)
        second, = resolve([(6, 5, 1, 7)], self.root / "two", CC, AR)
        self.assertEqual(len(_libraries([first, second], [], CC)), 1)
        document = json.loads(second.read_text(encoding="utf-8"))
        artifact = second.parent / document["archive"]
        stat = artifact.stat()
        with artifact.open("r+b") as archive:
            original = archive.read(1)
            archive.seek(0)
            archive.write(bytes([original[0] ^ 1]))
        os.utime(artifact, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, "Duplicate library ID: 6"):
            _libraries([first, second], [], CC)

    @unittest.skipUnless(CC and AR and MINGW and MINGW_AR, "Native and Windows toolchains required")
    def test_windows_standard_library_build(self):
        database = self.consumer(2)
        build(database, "native", cc=CC, ar=AR, output_root=self.output)
        _, executable = build(database, "windows", cc=MINGW, ar=MINGW_AR, windows=True,
                              output_root=self.output)
        data = executable.read_bytes()
        offset = struct.unpack_from("<I", data, 0x3C)[0]
        self.assertEqual(data[offset:offset + 4], b"PE\0\0")
        self.assertEqual(struct.unpack_from("<H", data, offset + 4)[0], 0x8664)
        # On Windows the native build and the Windows build share one target.
        self.assertEqual(len(list((self.output / "compiled-data" / "stdlib").rglob("manifest.json"))),
                         1 if os.name == "nt" else 2)

    def test_catalog_cli_reports_bundled_ids(self):
        result = subprocess.run(
            [sys.executable, "-m", "gubid", "stdlib-list"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout), catalog())


if __name__ == "__main__":
    unittest.main()
