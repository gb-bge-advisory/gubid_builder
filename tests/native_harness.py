"""Shared build and ctypes harness for tests of the native page libraries."""

import ctypes
import json
import os
from pathlib import Path
import shutil
import tempfile

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_cache import header
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")

_LIBRARIES = {
    "page": (9, ()),
    "journal": (10, ("page",)),
    "cache": (11, ("page",)),
    "records": (12, ("page",)),
    "map": (13, ("records",)),
    "routing": (14, ("page",)),
}


class NativeHarness:
    """Mix into a TestCase: builds libraries 9-14 once and calls them through ctypes."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        for name, (library, _) in _LIBRARIES.items():
            import_source(library, cls.root / f"{name}.sqlite")
        cls.all_manifests = {}
        for linkage in ("static", "shared"):
            artifacts, manifests = {}, {}
            for name, (_, dependencies) in _LIBRARIES.items():
                _, _, artifacts[name], manifests[name] = build_library(
                    cls.root / f"{name}.sqlite", f"{name}-{linkage}", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage,
                    libraries=[manifests[item] for item in dependencies])
            cls.all_manifests[linkage] = manifests
            if linkage == "shared":
                target_directory = artifacts["routing"].parent
                dependencies = []
                for dependency in json.loads(manifests["page"].read_text(encoding="utf-8"))["dependencies"]:
                    manifest_path = (manifests["page"].parent / dependency).resolve()
                    document = json.loads(manifest_path.read_text(encoding="utf-8"))
                    source = (manifest_path.parent / document["archive"]).resolve()
                    target = target_directory / source.name
                    if source != target:
                        shutil.copyfile(source, target)
                    dependencies.append((document["library_id"], target))
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(target_directory))
                cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
                cls.loaded = {library: ctypes.CDLL(str(artifacts[name]))
                              for name, (library, _) in _LIBRARIES.items()}

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (*reversed(list(cls.loaded.values())), *cls.runtimes.values()):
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

    def call(self, library_id, operation, *arguments):
        library = self.loaded.get(library_id)
        if library is None:
            library = self.runtimes[library_id]
        function = getattr(library, f"gubid_lib_{library_id}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        return function(*arguments, ctypes.byref(result)), result.value

    def buffer(self, size=PAGE_SIZE):
        error, handle = self.call(6, 10, size)
        self.assertEqual(error, 0)
        return handle

    def write(self, buffer, data, offset=0):
        function = self.runtimes[6].gubid_lib_6_fn_20
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(function(buffer, offset, value(data), ctypes.byref(result)), 0)

    def contents(self, buffer, size=PAGE_SIZE):
        return bytes(self.call(6, 12, buffer, index)[1] for index in range(size))

    def read_locked(self, file_id):
        error, size = self.call(6, 5, file_id)
        self.assertEqual(error, 0)
        read = self.runtimes[6].gubid_lib_6_fn_3
        read.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(Value)]
        read.restype = ctypes.c_int64
        result = Value()
        self.assertEqual(read(file_id, 0, size, ctypes.byref(result)), 0)
        return ctypes.string_at(result.data, result.length)

    def open_chain(self, name, pages):
        """Write a database of one header and the pages; return (file, cache)."""
        path = self.root / name
        path.write_bytes(header(123, len(pages) + 1) + b"".join(pages))
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        database = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 8, database.value, 2)[0], 0)
        scratch = self.buffer()
        error, cache = self.call(11, 1, database.value, 1, 123, scratch)
        self.assertEqual(error, 0)
        return database.value, cache

    def close_chain(self, database, cache):
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)
