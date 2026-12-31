from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import tempfile
import unittest

from gubid.build import build
from gubid.compiler import CompileError, compile_c
from gubid.database import initialize, outgoing_edges
from gubid.example import create_consumer_example, create_io_example
from gubid.interchange import export_json, import_json
from gubid.library import bind_function
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class FileIOTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = self.root / "build"

    def executable(self, name, **kwargs):
        database = self.root / f"{name}.sqlite"
        create_io_example(database, **kwargs)
        return build(database, name, cc=CC, ar=AR, output_root=self.output)[1]

    def run_program(self, program):
        return subprocess.run([str(program)], capture_output=True, text=True, check=False)

    def test_binding_file_function_creates_local_typed_prototype(self):
        database = self.root / "draft.sqlite"
        initialize(database)
        local_id = RESERVED_NODE_ID_MAX + 1
        bind_function(database, local_id, 2, 2, standard=True)
        prototype = outgoing_edges(database, local_id)[0]["target_id"]
        result_list, argument_list = [
            item["target_id"] for item in outgoing_edges(database, prototype)
        ]
        result_def = outgoing_edges(database, result_list)[0]["target_id"]
        self.assertEqual(outgoing_edges(database, result_def)[0]["target_id"],
                         BUILTINS["int64_type"])
        definitions = [item["target_id"] for item in outgoing_edges(database, argument_list)]
        self.assertEqual(len(definitions), 2)
        self.assertEqual([outgoing_edges(database, item)[0]["target_id"] for item in definitions],
                         [BUILTINS["text_type"], BUILTINS["text_type"]])
        with closing(sqlite3.connect(database)) as connection, connection:
            self.assertEqual(connection.execute(
                "SELECT kind FROM raw_nodes WHERE id = ?", (local_id,)
            ).fetchone()[0], NodeKind.EXTERNAL_FUNCTION)

    def test_create_utf8_and_reject_existing_destination(self):
        target = self.root / "é 🌍.txt"
        program = self.executable("create", output_path=str(target), text="hello é🌍\0end\n")
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "0\n"))
        self.assertEqual(target.read_bytes(), "hello é🌍\0end\n".encode("utf-8"))
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "-1\n"))
        self.assertEqual(target.read_bytes(), "hello é🌍\0end\n".encode("utf-8"))

    def test_file_library_rejects_mismatched_local_signature(self):
        database = self.root / "bad-signature.sqlite"
        create_io_example(database, output_path="somewhere", text="data")
        local_id = RESERVED_NODE_ID_MAX + 1 + 150
        prototype = outgoing_edges(database, local_id)[0]["target_id"]
        argument_list = outgoing_edges(database, prototype)[1]["target_id"]
        definition = outgoing_edges(database, argument_list)[0]["target_id"]
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ?",
                (BUILTINS["int64_type"], definition),
            )
        with self.assertRaisesRegex(CompileError, "incompatible signature"):
            compile_c(database)
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ?",
                (BUILTINS["text_type"], definition),
            )
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 1",
                (definition, argument_list),
            )
        with self.assertRaisesRegex(CompileError, "incompatible signature"):
            compile_c(database)

    def test_io_database_round_trips_through_interchange(self):
        database, restored = self.root / "source.sqlite", self.root / "restored.sqlite"
        target = self.root / "output.txt"
        create_io_example(database, output_path=str(target), text="é\0🌍")
        snapshot = export_json(database)
        import_json(restored, snapshot)
        self.assertEqual(export_json(restored), snapshot)
        self.assertEqual(compile_c(database), compile_c(restored))
        _, program = build(restored, "restored", cc=CC, ar=AR, output_root=self.output)
        self.assertEqual(self.run_program(program).stdout, "0\n")
        self.assertEqual(target.read_bytes(), "é\0🌍".encode("utf-8"))

    def test_copy_and_atomic_replace_preserve_destination_on_bad_input(self):
        source, target = self.root / "source.txt", self.root / "target.txt"
        source.write_bytes("one\nø\0🌍".encode("utf-8"))
        target.write_bytes(b"old")
        target.chmod(0o640)
        program = self.executable("replace", output_path=str(target), input_path=str(source),
                                  replace=True)
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "0\n"))
        self.assertEqual(target.read_bytes(), source.read_bytes())
        if os.name == "posix":
            # A replacement keeps the old permissions; a new file gets the usual ones.
            self.assertEqual(target.stat().st_mode & 0o777, 0o640)
            usual = source.stat().st_mode & 0o777
            target.unlink()
            self.assertEqual(self.run_program(program).stdout, "0\n")
            self.assertEqual(target.stat().st_mode & 0o777, usual)
            target.chmod(0o640)
        source.write_bytes(b"\xff")
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "-1\n"))
        self.assertEqual(target.read_bytes(), "one\nø\0🌍".encode("utf-8"))
        self.assertEqual(list(self.root.glob("target.txt.gubid-*")), [])

    def test_missing_file_raises_catchable_or_uncaught_specific_exception(self):
        source, target = self.root / "missing", self.root / "out"
        program = self.executable("caught", output_path=str(target), input_path=str(source))
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "-1\n"))
        self.assertFalse(target.exists())
        program = self.executable("uncaught", output_path=str(target), input_path=str(source),
                                  catch_errors=False)
        result = self.run_program(program)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 10", result.stderr)

    def test_large_empty_and_invalid_utf8_inputs(self):
        source, target = self.root / "source", self.root / "destination"
        program = self.executable("large", output_path=str(target), input_path=str(source),
                                  replace=True)
        content = ("é🌍\0" * 3000).encode("utf-8")
        for data in (content, b""):
            source.write_bytes(data)
            result = self.run_program(program)
            self.assertEqual((result.returncode, result.stdout), (0, "0\n"))
            self.assertEqual(target.read_bytes(), data)
        for invalid in (b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82"):
            source.write_bytes(invalid)
            self.assertEqual(self.run_program(program).stdout, "-1\n")
            self.assertEqual(target.read_bytes(), b"")

    def test_embedded_nul_in_path_is_rejected(self):
        program = self.executable("nul-path", output_path=str(self.root / "file") + "\0suffix",
                                  text="data")
        self.assertEqual(self.run_program(program).stdout, "-1\n")
        self.assertFalse((self.root / "file").exists())
        program = self.executable("nul-path-uncaught",
                                  output_path=str(self.root / "file") + "\0suffix",
                                  text="data", catch_errors=False)
        result = self.run_program(program)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 14", result.stderr)

    def test_failed_replace_leaves_destination_and_cleans_temporary(self):
        destination = self.root / "directory"
        destination.mkdir()
        marker = destination / "untouched"
        marker.write_text("original")
        program = self.executable("failed-replace", output_path=str(destination),
                                  text="new", replace=True)
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, "-1\n"))
        self.assertEqual(marker.read_text(), "original")
        self.assertEqual(list(self.root.glob("directory.gubid-*")), [])

    def test_bundle_one_remains_available(self):
        database = self.root / "legacy.sqlite"
        create_consumer_example(database, 1, 2, standard=True)
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("UPDATE library_imports SET bundle_version = 1")
        _, program = build(database, "legacy", cc=CC, ar=AR, output_root=self.output)
        result = self.run_program(program)
        self.assertEqual((result.returncode, result.stdout), (0, f"{2**63 - 1}\n"))
        self.assertEqual(len(list(self.output.rglob("bundle-1/library-1/manifest.json"))), 1)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cross_compile_windows_io(self):
        database = self.root / "windows.sqlite"
        create_io_example(database, output_path="C:\\test.txt", text="é")
        _, program = build(database, "windows", cc=MINGW, ar=MINGW_AR, windows=True,
                           output_root=self.output)
        data = program.read_bytes()
        offset = struct.unpack_from("<I", data, 0x3c)[0]
        self.assertEqual(data[offset:offset + 4], b"PE\0\0")


if __name__ == "__main__":
    unittest.main()
