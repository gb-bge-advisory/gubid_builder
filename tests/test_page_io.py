from contextlib import closing
import ctypes
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.example import create_consumer_example
from gubid.library import bind_function
from gubid.spec import RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE, build as generate


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/page-io.json"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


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
        if os.name == "nt":
            import _ctypes
            for library in (cls.library, *cls.runtimes.values()):
                _ctypes.FreeLibrary(library._handle)
                library._handle = 0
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
        self.assertEqual(manifest["exports"], [1, 2, 3, 4])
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


if __name__ == "__main__":
    unittest.main()
