import ctypes
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from gubid.helper import inspect_function
from gubid.native_build import _build_catalog_libraries
from scripts.generate_indexed_root_directory import build as generate
from scripts.generate_page_io import MAX_PAGES
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class IndexedRootDirectoryTests(unittest.TestCase):
    call = leaf_tests.GubidAdjacencyLeafTests.call
    write = leaf_tests.GubidAdjacencyLeafTests.write
    contents = leaf_tests.GubidAdjacencyLeafTests.contents

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        paths = _build_catalog_libraries(cls.root / "build", "indexed-directory", (70, 76), cc=CC, ar=AR)
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str((cls.root / "build" / "test-versions").resolve()))
        cls.libraries = {library: ctypes.CDLL(str(paths[library])) for library in (6, 9, 70, 76)}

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

    def test_manifest_pointer_and_legacy_rejection(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/indexed-root-directory.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        database = self.root / "build" / "compiled-data" / "indexed-directory-76.sqlite"
        for exported in document["public_functions"]:
            if exported["external_id"] in (10, 11):
                functions = inspect_function(database, exported["node_id"])["functions"]
                signature = next(item["signature"] for item in functions if item["node_id"] == exported["node_id"])
                self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
                self.assertTrue(all(result["intention"] for result in signature["returns"]))
        runtime = self.libraries[6]
        self.runtimes = {6: runtime}
        error, page = self.call(runtime, 6, 10, 4096)
        self.assertEqual(error, 0)
        try:
            self.assertEqual(self.call(self.libraries[76], 76, 1, page, 6), (0, 0))
            self.assertNotEqual(self.call(self.libraries[70], 70, 2, page)[0], 0)
            self.assertEqual(self.call(self.libraries[76], 76, 10, page), (0, 0))
            for table, root in ((2, 4), (1, 2)):
                self.assertEqual(self.call(self.libraries[76], 76, 3, page, table, root), (0, 0))
            before = self.contents(page, 4096)
            for invalid in (-1, 1, 2, 4, 6, MAX_PAGES):
                self.assertNotEqual(self.call(self.libraries[76], 76, 11, page, invalid)[0], 0)
                self.assertEqual(self.contents(page, 4096), before)
            self.assertEqual(self.call(self.libraries[76], 76, 11, page, 8), (0, 0))
            self.assertEqual(self.call(self.libraries[76], 76, 10, page), (0, 8))
            before = self.contents(page, 4096)
            self.assertNotEqual(self.call(self.libraries[76], 76, 3, page, 3, 8)[0], 0)
            self.assertNotEqual(self.call(self.libraries[76], 76, 9, page, 8)[0], 0)
            self.assertEqual(self.contents(page, 4096), before)
            for invalid in (1, 2, 6, MAX_PAGES):
                broken = bytearray(before)
                broken[24:32] = invalid.to_bytes(8, "little")
                self.write(page, bytes(broken))
                self.assertEqual(self.call(self.libraries[9], 9, 8, page), (0, 0))
                self.assertNotEqual(self.call(self.libraries[76], 76, 2, page)[0], 0)
            self.write(page, before)
            self.assertEqual(self.call(self.libraries[76], 76, 11, page, 0), (0, 0))
            self.assertEqual(self.call(self.libraries[76], 76, 10, page), (0, 0))
            self.assertEqual(self.call(self.libraries[70], 70, 1, page, 6), (0, 0))
            self.assertNotEqual(self.call(self.libraries[76], 76, 2, page)[0], 0)
        finally:
            self.call(runtime, 6, 17, page)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        paths = _build_catalog_libraries(self.root / "windows-build", "indexed-directory-win", (76,),
                                         cc=MINGW, ar=MINGW_AR)
        self.assertTrue(paths[76].exists())


if __name__ == "__main__":
    unittest.main()
