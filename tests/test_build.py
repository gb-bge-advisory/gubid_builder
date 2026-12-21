from pathlib import Path
import os
import shutil
import struct
import subprocess
import tempfile
import unittest

from gubid.build import build
from gubid.example import create_example


CC = shutil.which("cc") or shutil.which("gcc")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.database = self.root / "example.sqlite"
        create_example(self.database)
        self.output = self.root / "build"

    @unittest.skipUnless(CC, "C compiler required")
    def test_build_keeps_generated_data_and_executables_separate(self):
        source, executable = build(self.database, "test-001", cc=CC, output_root=self.output)
        self.assertEqual(source, self.output / "compiled-data" / "test-001.c")
        self.assertEqual(executable.parent, self.output / "test-versions")
        self.assertEqual(
            subprocess.run([str(executable)], capture_output=True, text=True, check=True).stdout,
            "42\n",
        )
        original = executable.read_bytes()
        with self.assertRaises(FileExistsError):
            build(self.database, "test-001", cc=CC, output_root=self.output)
        self.assertEqual(executable.read_bytes(), original)
        _, second = build(self.database, "test-002", cc=CC, output_root=self.output)
        self.assertTrue(second.is_file())

    @unittest.skipUnless(MINGW, "Windows cross-compiler required")
    def test_windows_build_is_an_x64_pe_executable(self):
        function_db = self.root / "function.sqlite"
        create_example(function_db, user_function=True)
        _, executable = build(
            function_db, "windows-001", cc=MINGW, windows=True, output_root=self.output
        )
        self.assertEqual(executable.suffix, ".exe")
        data = executable.read_bytes()
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        self.assertEqual(data[:2], b"MZ")
        self.assertEqual(data[pe_offset:pe_offset + 4], b"PE\0\0")
        self.assertEqual(struct.unpack_from("<H", data, pe_offset + 4)[0], 0x8664)

    def test_invalid_name_and_missing_compiler_do_not_create_executable(self):
        with self.assertRaises(ValueError):
            build(self.database, "../bad", output_root=self.output)
        with self.assertRaises(FileNotFoundError):
            build(self.database, "failed", cc="missing-gubid-test-compiler", output_root=self.output)
        self.assertTrue((self.output / "compiled-data" / "failed.c").exists())
        self.assertFalse((self.output / "test-versions" / "failed").exists())
        self.assertFalse((self.output / "test-versions" / "failed.exe").exists())

    @unittest.skipUnless(CC and os.name != "nt", "Non-Windows native compiler required")
    def test_windows_flag_rejects_native_non_windows_output(self):
        with self.assertRaisesRegex(ValueError, "Windows PE"):
            build(self.database, "wrong-target", cc=CC, windows=True, output_root=self.output)
        self.assertFalse((self.output / "test-versions" / "wrong-target.exe").exists())


if __name__ == "__main__":
    unittest.main()
