from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.example import (create_binary_example, create_consumer_example, create_io_example,
                           create_library_example)
from gubid.stdlib import catalog


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")
OBJDUMP = shutil.which("x86_64-w64-mingw32-objdump")
BUNDLE = catalog()["bundle_version"]


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class SharedLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "build"

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux loader test")
    def test_standard_library_is_required_beside_relocated_executable(self):
        db = self.root / "binary.sqlite"
        create_binary_example(db)
        _, executable = build(db, "app", cc=CC, ar=AR, output_root=self.output, linkage="shared")
        runtime = executable.parent / f"gubid-stdlib-t3-b{BUNDLE}-l3.so"
        self.assertTrue(runtime.is_file())
        relocated = self.root / "relocated"
        relocated.mkdir()
        app = relocated / "app"
        shutil.copy2(executable, app)
        shutil.copy2(runtime, relocated / runtime.name)
        env = dict(os.environ, LD_LIBRARY_PATH="")
        result = subprocess.run([str(app)], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (0, "305419896\n"), result.stderr)
        (relocated / runtime.name).unlink()
        result = subprocess.run([str(app)], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(runtime.name, result.stderr)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux loader test")
    def test_user_library_is_built_shared_and_deployed(self):
        library, caller = self.root / "library.sqlite", self.root / "caller.sqlite"
        create_library_example(library, library_id=100, external_id=7)
        create_consumer_example(caller, library_id=100, external_id=7)
        _, _, shared, manifest = build_library(library, "my-lib", cc=CC, ar=AR,
                                                output_root=self.root / "library-build",
                                                linkage="shared")
        _, executable = build(caller, "app", cc=CC, ar=AR, output_root=self.output,
                              libraries=[manifest], linkage="shared")
        self.assertEqual((executable.parent / shared.name).read_bytes(), shared.read_bytes())
        self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                        check=True).stdout, "42\n")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux loader test")
    def test_conflicting_shared_file_is_never_overwritten(self):
        db = self.root / "binary.sqlite"
        create_binary_example(db)
        _, executable = build(db, "first", cc=CC, ar=AR, output_root=self.output, linkage="shared")
        runtime = executable.parent / f"gubid-stdlib-t3-b{BUNDLE}-l3.so"
        runtime.write_bytes(b"do not replace")
        with self.assertRaisesRegex(ValueError, "Conflicting shared library"):
            build(db, "second", cc=CC, ar=AR, output_root=self.output, linkage="shared")
        self.assertEqual(runtime.read_bytes(), b"do not replace")
        self.assertFalse((executable.parent / "second").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux loader test")
    def test_pinned_text_bundles_coexist_and_run(self):
        for version in (2, 3):
            db, data = self.root / f"writer-{version}.sqlite", self.root / f"data-{version}"
            create_io_example(db, str(data), text="hello")
            with closing(sqlite3.connect(db)) as connection, connection:
                connection.execute("UPDATE library_imports SET bundle_version = ?", (version,))
            _, program = build(db, f"writer-{version}", cc=CC, ar=AR, output_root=self.output,
                               linkage="shared")
            self.assertEqual(subprocess.run([str(program)], capture_output=True, text=True,
                                            check=True).stdout, "0\n")
            self.assertEqual(data.read_text(), "hello")
            self.assertTrue((program.parent / f"gubid-stdlib-t3-b{version}-l2.so").is_file())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux loader test")
    def test_cli_defaults_to_shared_but_offers_static(self):
        db = self.root / "binary.sqlite"
        create_binary_example(db)
        repository = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ, PYTHONPATH=repository)
        command = [sys.executable, "-m", "gubid", "build", str(db)]
        subprocess.run([*command, "--name", "shared"], cwd=self.root, env=env,
                       capture_output=True, text=True, check=True)
        library = self.root / f"build/test-versions/gubid-stdlib-t3-b{BUNDLE}-l3.so"
        self.assertTrue(library.is_file())
        subprocess.run([*command, "--name", "static", "--link", "static"], cwd=self.root,
                       env=env, capture_output=True, text=True, check=True)
        library.unlink()
        result = subprocess.run([str(self.root / "build/test-versions/static")],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "305419896\n")

    @unittest.skipUnless(MINGW and MINGW_AR and OBJDUMP, "Windows cross-toolchain required")
    def test_windows_executable_imports_standard_and_user_dlls(self):
        standard = self.root / "binary.sqlite"
        create_binary_example(standard)
        _, executable = build(standard, "windows", cc=MINGW, ar=MINGW_AR, windows=True,
                              output_root=self.output, linkage="shared")
        dll = executable.parent / f"gubid-stdlib-t3-b{BUNDLE}-l3.dll"
        self.assertTrue(dll.is_file())
        imports = subprocess.run([OBJDUMP, "-p", str(executable)], capture_output=True,
                                 text=True, check=True).stdout
        self.assertIn(dll.name.lower(), imports.lower())

        library, caller = self.root / "library.sqlite", self.root / "caller.sqlite"
        create_library_example(library, library_id=101, external_id=7)
        create_consumer_example(caller, library_id=101, external_id=7)
        _, _, dll, manifest = build_library(library, "my-lib", cc=MINGW, ar=MINGW_AR,
                                            output_root=self.root / "library-build",
                                            linkage="shared")
        _, executable = build(caller, "windows-caller", cc=MINGW, ar=MINGW_AR, windows=True,
                              output_root=self.output, libraries=[manifest], linkage="shared")
        self.assertTrue((executable.parent / dll.name).is_file())
        imports = subprocess.run([OBJDUMP, "-p", str(executable)], capture_output=True,
                                 text=True, check=True).stdout
        self.assertIn(dll.name.lower(), imports.lower())


if __name__ == "__main__":
    unittest.main()
