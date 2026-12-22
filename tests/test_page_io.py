from contextlib import closing
import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
import zlib

from gubid.build import build, build_library
from gubid.example import create_consumer_example
from gubid.library import bind_function
from gubid.spec import RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE, build as generate


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/page-io.json"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


class Value(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_ubyte)), ("length", ctypes.c_size_t)]


def value(data):
    storage = (ctypes.c_ubyte * max(len(data), 1))()
    storage[:len(data)] = data
    return Value(storage, len(data))


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class PageIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        database = cls.root / "page.sqlite"
        import_source(9, database)
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(database, f"page-{linkage}", cc=CC, ar=AR,
                                                       output_root=cls.root / "build", linkage=linkage)
            cls.manifests[linkage] = manifest
            if linkage == "shared":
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

    def tearDown(self):
        self.runtimes[6].gubid_positioned_file_cleanup()
        self.runtimes[3].gubid_bytes_cleanup()

    def call(self, library, operation, parameters, result=None):
        result = ctypes.c_int64(-1) if result is None else result
        function = getattr(library, f"gubid_lib_{9 if library is self.library else 6}_fn_{operation}")
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        function.restype = ctypes.c_int64
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_source_is_reproducible(self):
        self.assertEqual(json.loads(SOURCE.read_text(encoding="utf-8")), generate())
        manifest = json.loads(self.manifests["shared"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["exports"], list(range(1, 16)))
        self.assertEqual({item["library_id"] for item in manifest["requirements"]}, {3, 6})

    def test_fixed_pages_reopen_and_reject_invalid_ranges(self):
        root = self.root / "page-test"
        root.mkdir()
        path = root / "data"
        runtime = self.runtimes[6]
        path_value = value(str(path).encode("utf-8"))
        error, opened = self.call(runtime, 1, [(Value, path_value), (ctypes.c_int64, 2)])
        self.assertEqual(error, 0)
        handle = opened.value
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        self.assertEqual(self.call(self.library, 1, [])[1].value, PAGE_SIZE)
        self.assertEqual(self.call(self.library, 4, args(handle))[1].value, 0)
        data = bytes(range(256)) * (PAGE_SIZE // 256)
        for content in (b"", data[:-1], data + b"x"):
            error, _ = self.call(self.library, 3, [*args(handle, 0), (Value, value(content))])
            self.assertEqual(error, 16)
        for index, expected in ((-1, 16), (2**63 - 1, 1),
                                ((2**63 - 1) // PAGE_SIZE, 16)):
            self.assertEqual(self.call(self.library, 3, [*args(handle, index),
                                                        (Value, value(data))])[0], expected)
        self.assertEqual(self.call(self.library, 4, args(-1))[0], 16)
        self.assertEqual(self.call(self.library, 4, args(handle))[1].value, 0)
        for index in (0, 2):
            self.assertEqual(self.call(self.library, 3, [*args(handle, index), (Value, value(data))])[0], 0)
        self.assertEqual(self.call(self.library, 4, args(handle))[1].value, 3)
        for index, expected in ((0, data), (1, bytes(PAGE_SIZE)), (2, data)):
            error, result = self.call(self.library, 2, args(handle, index), Value())
            self.assertEqual(error, 0)
            self.assertEqual(ctypes.string_at(result.data, result.length), expected)
        self.assertEqual(self.call(self.library, 2, args(handle, -1), Value())[0], 16)
        self.assertEqual(self.call(self.library, 2, args(handle, 3), Value())[0], 16)
        self.assertEqual(self.call(self.library, 2, args(handle, 2**63 - 1), Value())[0], 1)
        self.assertEqual(self.call(runtime, 2, args(handle))[0], 0)
        error, reopened = self.call(runtime, 1, [(Value, path_value), (ctypes.c_int64, 1)])
        self.assertEqual(error, 0)
        handle = reopened.value
        self.assertEqual(self.call(self.library, 4, args(handle))[1].value, 3)
        self.assertEqual(self.call(runtime, 6, args(handle, 3 * PAGE_SIZE + 1))[0], 0)
        self.assertEqual(self.call(self.library, 4, args(handle))[0], 17)
        self.assertEqual(self.call(self.library, 2, args(handle, 3), Value())[0], 16)
        self.assertEqual(self.call(runtime, 2, args(handle))[0], 0)

    def test_reusable_page_buffer(self):
        path = self.root / "buffered-pages"
        runtime = self.runtimes[6]
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        code, opened = self.call(runtime, 1, [(Value, value(str(path).encode("utf-8"))),
                                              (ctypes.c_int64, 2)])
        self.assertEqual(code, 0)
        handle = opened.value
        _, allocated = self.call(runtime, 10, args(PAGE_SIZE))
        buffer = allocated.value
        self.assertEqual(self.call(runtime, 14, args(buffer, 0, PAGE_SIZE, 173))[0], 0)
        self.assertEqual(self.call(self.library, 6, args(handle, 0, buffer))[0], 0)
        self.assertEqual(self.call(runtime, 14, args(buffer, 0, PAGE_SIZE, 0))[0], 0)
        self.assertEqual(self.call(self.library, 5, args(handle, 0, buffer))[0], 0)
        self.assertEqual(self.call(runtime, 12, args(buffer, 0))[1].value, 173)
        self.assertEqual(self.call(runtime, 12, args(buffer, PAGE_SIZE - 1))[1].value, 173)
        self.assertEqual(self.call(self.library, 5, args(handle, 1, buffer))[0], 16)
        self.assertEqual(self.call(self.library, 6, args(handle, -1, buffer))[0], 16)
        self.assertEqual(self.call(self.library, 5, args(handle, 2**63 - 1, buffer))[0], 1)
        self.assertEqual(self.call(runtime, 16, args(buffer, PAGE_SIZE - 1))[0], 0)
        for operation in (5, 6):
            self.assertEqual(self.call(self.library, operation, args(handle, 0, buffer))[0], 16)
        self.assertEqual(self.call(runtime, 17, args(buffer))[0], 0)
        self.assertEqual(self.call(self.library, 5, args(handle, 0, buffer))[0], 16)
        self.assertEqual(self.call(runtime, 2, args(handle))[0], 0)

    def test_page_corruption_check_and_boundaries(self):
        runtime = self.runtimes[6]
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        _, allocated = self.call(runtime, 10, args(PAGE_SIZE))
        buffer = allocated.value
        data = bytes(range(256)) * (PAGE_SIZE // 256)
        self.assertEqual(self.call(runtime, 20, [*args(buffer, 0), (Value, value(data))])[0], 0)
        error, checksum = self.call(self.library, 7, args(buffer))
        self.assertEqual((error, checksum.value), (0, zlib.adler32(data[:-4])))
        self.assertEqual(self.call(self.library, 8, args(buffer))[0], 0)
        self.assertEqual(self.call(self.library, 9, args(buffer))[0], 0)
        trailer = bytes(self.call(runtime, 12, args(buffer, i))[1].value
                        for i in range(PAGE_SIZE - 4, PAGE_SIZE))
        self.assertEqual(int.from_bytes(trailer, "little"), checksum.value)
        for index in (0, PAGE_SIZE - 5, PAGE_SIZE - 4, PAGE_SIZE - 1):
            original = self.call(runtime, 12, args(buffer, index))[1].value
            self.assertEqual(self.call(runtime, 13, args(buffer, index, original ^ 1))[0], 0)
            self.assertEqual(self.call(self.library, 9, args(buffer))[0], 17)
            self.assertEqual(self.call(runtime, 13, args(buffer, index, original))[0], 0)
            self.assertEqual(self.call(self.library, 9, args(buffer))[0], 0)
        self.assertEqual(self.call(runtime, 16, args(buffer, PAGE_SIZE - 1))[0], 0)
        for operation in (7, 8, 9):
            self.assertEqual(self.call(self.library, operation, args(buffer))[0], 16)
        self.assertEqual(self.call(runtime, 17, args(buffer))[0], 0)

    def test_header_roundtrip_and_rejects_malformed_content(self):
        runtime = self.runtimes[6]
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        _, allocated = self.call(runtime, 10, args(PAGE_SIZE))
        buffer = allocated.value
        self.assertEqual(self.call(runtime, 14, args(buffer, 0, PAGE_SIZE, 170))[0], 0)
        for identity, pages in ((0, 1), (-1, 1), (1, 0), (1, -1), (1, MAX_PAGES + 1)):
            self.assertEqual(self.call(self.library, 10, args(buffer, identity, pages))[0], 18)
            self.assertEqual(self.call(runtime, 12, args(buffer, 0))[1].value, 170)
        identity, pages = 2**63 - 1, MAX_PAGES
        self.assertEqual(self.call(self.library, 10, args(buffer, identity, pages))[0], 0)
        self.assertEqual(self.call(self.library, 11, args(buffer))[1].value, pages)
        self.assertEqual(self.call(self.library, 12, args(buffer))[1].value, identity)
        actual = bytes(self.call(runtime, 12, args(buffer, i))[1].value for i in range(PAGE_SIZE))
        expected = bytearray(PAGE_SIZE)
        expected[:8] = b"GUBIDPG1"
        expected[8:12] = PAGE_SIZE.to_bytes(4, "little")
        expected[16:24] = identity.to_bytes(8, "little")
        expected[24:32] = pages.to_bytes(8, "little")
        expected[-4:] = zlib.adler32(expected[:-4]).to_bytes(4, "little")
        self.assertEqual(actual, expected)

        for changes in (
            {0: 0}, {7: 50}, {8: 1}, {12: 1}, {32: 1}, {PAGE_SIZE - 5: 1},
            {23: 128}, {31: 128},
            {i: 0 for i in range(16, 24)}, {i: 0 for i in range(24, 32)},
            {24 + i: byte for i, byte in enumerate((MAX_PAGES + 1).to_bytes(8, "little"))},
        ):
            self.assertEqual(self.call(self.library, 10, args(buffer, identity, pages))[0], 0)
            for index, value_ in changes.items():
                self.assertEqual(self.call(runtime, 13, args(buffer, index, value_))[0], 0)
            self.assertEqual(self.call(self.library, 8, args(buffer))[0], 0)
            for operation in (11, 12):
                self.assertEqual(self.call(self.library, operation, args(buffer))[0], 17)
        self.assertEqual(self.call(runtime, 16, args(buffer, PAGE_SIZE - 1))[0], 0)
        for operation, extra in ((10, (1, 1)), (11, ()), (12, ())):
            self.assertEqual(self.call(self.library, operation, args(buffer, *extra))[0], 16)
        self.assertEqual(self.call(runtime, 17, args(buffer))[0], 0)

    def test_header_validation_checks_file_size_after_reopen(self):
        runtime = self.runtimes[6]
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        path = self.root / "header-file"
        path_value = value(str(path).encode("utf-8"))
        _, opened = self.call(runtime, 1, [(Value, path_value), (ctypes.c_int64, 2)])
        handle = opened.value
        _, allocated = self.call(runtime, 10, args(PAGE_SIZE))
        buffer = allocated.value
        self.assertEqual(self.call(self.library, 10, args(buffer, 42, 2))[0], 0)
        self.assertEqual(self.call(self.library, 6, args(handle, 0, buffer))[0], 0)
        self.assertEqual(self.call(self.library, 6, args(handle, 1, buffer))[0], 0)
        self.assertEqual(self.call(runtime, 2, args(handle))[0], 0)
        code, reopened = self.call(runtime, 1, [(Value, path_value), (ctypes.c_int64, 1)])
        self.assertEqual(code, 0)
        handle = reopened.value
        self.assertEqual(self.call(self.library, 13, args(handle, buffer))[1].value, 2)
        self.assertEqual(self.call(self.library, 12, args(buffer))[1].value, 42)
        self.assertEqual(self.call(runtime, 6, args(handle, PAGE_SIZE))[0], 0)
        self.assertEqual(self.call(self.library, 13, args(handle, buffer))[0], 17)
        self.assertEqual(self.call(runtime, 6, args(handle, PAGE_SIZE + 1))[0], 0)
        self.assertEqual(self.call(self.library, 13, args(handle, buffer))[0], 17)
        self.assertEqual(self.call(runtime, 6, args(handle, 0))[0], 0)
        self.assertEqual(self.call(self.library, 13, args(handle, buffer))[0], 16)
        self.assertEqual(self.call(runtime, 17, args(buffer))[0], 0)
        self.assertEqual(self.call(runtime, 2, args(handle))[0], 0)

    def test_checked_little_endian_buffer_fields(self):
        runtime = self.runtimes[6]
        args = lambda *items: [(ctypes.c_int64, item) for item in items]
        _, allocated = self.call(runtime, 10, args(16))
        buffer = allocated.value
        rng = random.Random(732)
        values = [0, 1, 255, 256, 2**63 - 1] + [rng.randrange(2**63) for _ in range(50)]
        for number in values:
            offset = rng.randrange(9)
            self.assertEqual(self.call(self.library, 15, args(buffer, offset, number))[0], 0)
            self.assertEqual(self.call(self.library, 14, args(buffer, offset))[1].value, number)
            data = bytes(self.call(runtime, 12, args(buffer, offset + i))[1].value for i in range(8))
            self.assertEqual(data, number.to_bytes(8, "little"))
        before = [self.call(runtime, 12, args(buffer, i))[1].value for i in range(16)]
        for offset in (-1, 9, 2**63 - 1):
            self.assertEqual(self.call(self.library, 14, args(buffer, offset))[0], 16)
            self.assertEqual(self.call(self.library, 15, args(buffer, offset, 1))[0], 16)
        self.assertEqual(self.call(self.library, 15, args(buffer, 0, -1))[0], 18)
        self.assertEqual([self.call(runtime, 12, args(buffer, i))[1].value for i in range(16)], before)
        self.assertEqual(self.call(runtime, 13, args(buffer, 7, 128))[0], 0)
        self.assertEqual(self.call(self.library, 14, args(buffer, 0))[0], 17)
        self.assertEqual(self.call(runtime, 17, args(buffer))[0], 0)
        self.assertEqual(self.call(self.library, 14, args(buffer, 0))[0], 16)

    def test_gubid_consumer_links_page_library(self):
        database = self.root / "consumer.sqlite"
        create_consumer_example(database, library_id=9, external_id=1)
        local = RESERVED_NODE_ID_MAX + 21
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("DELETE FROM library_imports WHERE local_node_id = ?", (local,))
        bind_function(database, local, 9, 1, manifest=self.manifests["static"])
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(database, f"consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout, f"{PAGE_SIZE}\n")

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_page_library_cross_compiles(self):
        _, _, artifact, manifest = build_library(self.root / "page.sqlite", "page-windows",
                                                   cc=MINGW, ar=MINGW_AR,
                                                   output_root=self.root / "windows-build", linkage="shared")
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
        document = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(document["exports"], list(range(1, 16)))


if __name__ == "__main__":
    unittest.main()
