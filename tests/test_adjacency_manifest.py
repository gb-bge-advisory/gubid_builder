import ctypes
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import zlib

from gubid.adjacency_manifest import MAX_PAGES, decode_manifest, encode_manifest
from gubid.helper import inspect_function
from gubid.native_build import _build_catalog_libraries
from scripts.generate_adjacency_manifest import build as generate
import tests.test_adjacency_leaf as leaf_tests


CC, AR = shutil.which("cc"), shutil.which("ar")
MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class AdjacencyManifestTests(unittest.TestCase):
    def test_round_trip_and_page_format(self):
        page = encode_manifest(2, MAX_PAGES - 1)
        self.assertEqual(len(page), 4096)
        self.assertEqual(page[:8], b"GUBIDM01")
        self.assertEqual(decode_manifest(page), (2, MAX_PAGES - 1))
        self.assertEqual(int.from_bytes(page[-4:], "little"), zlib.adler32(page[:-4]))

    def test_invalid_roots(self):
        for outgoing, incoming in ((1, 2), (2, 1), (2, 2), (MAX_PAGES, 2), (2, MAX_PAGES),
                                   (True, 2), (2, False), (-1, 2)):
            with self.subTest(outgoing=outgoing, incoming=incoming), self.assertRaises(ValueError):
                encode_manifest(outgoing, incoming)

    def test_rejects_malformed_and_noncanonical_pages(self):
        valid = encode_manifest(2, 3)
        for page in (b"", bytearray(valid), b"X" + valid[1:], valid[:-1], valid[:-5] + b"\x01" + valid[-4:]):
            with self.subTest(page_type=type(page), length=len(page)), self.assertRaises(ValueError):
                decode_manifest(page)
        for offset, data in ((8, (3).to_bytes(8, "little")), (16, bytes(8)), (24, b"\x01")):
            page = bytearray(valid)
            page[offset:offset + len(data)] = data
            page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                decode_manifest(bytes(page))


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class GubidAdjacencyManifestTests(unittest.TestCase):
    call = leaf_tests.GubidAdjacencyLeafTests.call
    write = leaf_tests.GubidAdjacencyLeafTests.write
    contents = leaf_tests.GubidAdjacencyLeafTests.contents

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        paths = _build_catalog_libraries(cls.root / "build", "manifest", (75,), cc=CC, ar=AR)
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str((cls.root / "build" / "test-versions").resolve()))
        cls.libraries = {library: ctypes.CDLL(str(paths[library])) for library in (6, 9, 75)}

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

    def test_compiled_codec_matches_reference_and_rejects_bad_pages(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/adjacency-manifest.json"
        document = generate()
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), document)
        database = self.root / "build" / "compiled-data" / "manifest-75.sqlite"
        for exported in document["public_functions"]:
            signature = inspect_function(database, exported["node_id"])["functions"][0]["signature"]
            self.assertTrue(all(argument["intention"] for argument in signature["parameters"]))
            self.assertTrue(all(result["intention"] for result in signature["returns"]))
        runtime, codec = self.libraries[6], self.libraries[75]
        self.runtimes = {6: runtime}
        error, buffer = self.call(runtime, 6, 10, 4096)
        self.assertEqual(error, 0)
        try:
            self.write(buffer, b"\xaa" * 4096)
            for outgoing, incoming in ((1, 2), (2, 2), (MAX_PAGES, 2)):
                self.assertNotEqual(self.call(codec, 75, 1, buffer, outgoing, incoming)[0], 0)
                self.assertEqual(self.contents(buffer, 4096), b"\xaa" * 4096)
            for outgoing, incoming in ((2, 3), (MAX_PAGES - 1, 2)):
                self.assertEqual(self.call(codec, 75, 1, buffer, outgoing, incoming), (0, 0))
                page = self.contents(buffer, 4096)
                self.assertEqual(page, encode_manifest(outgoing, incoming))
                self.assertEqual(self.call(codec, 75, 2, buffer), (0, 0))
                self.assertEqual(self.call(codec, 75, 3, buffer), (0, outgoing))
                self.assertEqual(self.call(codec, 75, 4, buffer), (0, incoming))
            for offset, data in ((0, b"X"), (8, (3).to_bytes(8, "little")),
                                 (16, (2**63).to_bytes(8, "little")), (24, b"\x01")):
                page = bytearray(encode_manifest(2, 3))
                page[offset:offset + len(data)] = data
                page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
                self.write(buffer, bytes(page))
                for operation in (2, 3, 4):
                    self.assertNotEqual(self.call(codec, 75, operation, buffer)[0], 0)
                self.assertEqual(self.contents(buffer, 4096), bytes(page))
            corrupt = bytearray(encode_manifest(2, 3))
            corrupt[-1] ^= 1
            self.write(buffer, bytes(corrupt))
            self.assertNotEqual(self.call(codec, 75, 2, buffer)[0], 0)
            self.assertEqual(self.contents(buffer, 4096), bytes(corrupt))
        finally:
            self.call(runtime, 6, 17, buffer)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler and archiver required")
    def test_windows_cross_build(self):
        paths = _build_catalog_libraries(self.root / "windows-build", "manifest-win", (75,),
                                         cc=MINGW, ar=MINGW_AR)
        self.assertTrue(paths[75].exists())


if __name__ == "__main__":
    unittest.main()
