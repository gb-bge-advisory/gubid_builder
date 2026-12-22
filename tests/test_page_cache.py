import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zlib
from contextlib import closing

from gubid.build import build, build_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_page_cache import MAX_SLOTS, build as generate
from scripts.generate_page_io import PAGE_SIZE
from tests.test_bytes import GraphBuilder
from tests.test_page_io import Value, value


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


def header(identity, pages):
    result = bytearray(PAGE_SIZE)
    result[:8] = b"GUBIDPG1"
    result[8:12] = PAGE_SIZE.to_bytes(4, "little")
    result[16:24] = identity.to_bytes(8, "little")
    result[24:32] = pages.to_bytes(8, "little")
    result[-4:] = zlib.adler32(result[:-4]).to_bytes(4, "little")
    return bytes(result)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class PageCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        import_source(9, cls.root / "page.sqlite")
        import_source(10, cls.root / "journal.sqlite")
        import_source(11, cls.root / "cache.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, page_artifact, page_manifest = build_library(
                cls.root / "page.sqlite", f"page-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, artifact, manifest = build_library(
                cls.root / "cache.sqlite", f"cache-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
            cls.manifests[linkage] = manifest
            if linkage == "shared":
                _, _, journal_artifact, _ = build_library(
                    cls.root / "journal.sqlite", "journal-shared", cc=CC, ar=AR,
                    output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
                dependencies = []
                for dependency in json.loads(page_manifest.read_text(encoding="utf-8"))["dependencies"]:
                    manifest_path = (page_manifest.parent / dependency).resolve()
                    document = json.loads(manifest_path.read_text(encoding="utf-8"))
                    source = (manifest_path.parent / document["archive"]).resolve()
                    target = artifact.parent / source.name
                    if source != target:
                        shutil.copyfile(source, target)
                    dependencies.append((document["library_id"], target))
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(artifact.parent))
                cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
                cls.page = ctypes.CDLL(str(page_artifact))
                cls.library = ctypes.CDLL(str(artifact))
                cls.journal = ctypes.CDLL(str(journal_artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.journal, cls.library, cls.page, *cls.runtimes.values()):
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
        library = self.library if library_id == 11 else self.runtimes[library_id]
        function = getattr(library, f"gubid_lib_{library_id}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        return function(*arguments, ctypes.byref(result)), result.value

    def open_file(self, path):
        function = self.runtimes[6].gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(function(value(str(path).encode()), 1, ctypes.byref(result)), 0)
        return result.value

    def write_file(self, file_id, offset, data):
        function = self.runtimes[6].gubid_lib_6_fn_4
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(function(file_id, offset, value(data), ctypes.byref(result)), 0)

    def buffer_bytes(self, buffer):
        return bytes(self.call(6, 12, buffer, index)[1] for index in range(PAGE_SIZE))

    def make_database(self):
        pages = [header(123, 4)] + [bytes([index]) * PAGE_SIZE for index in (11, 22, 33)]
        path = self.root / "cache-db"
        path.write_bytes(b"".join(pages))
        file_id = self.open_file(path)
        self.assertEqual(self.call(6, 8, file_id, 2)[0], 0)
        _, scratch = self.call(6, 10, PAGE_SIZE)
        return path, pages, file_id, scratch

    def test_source_registration_and_constructor_validation(self):
        source = json.loads((ROOT / "gubid/data/stdlib/page-cache.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        manifest = json.loads(self.manifests["shared"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["exports"], list(range(1, 11)))
        _, _, file_id, scratch = self.make_database()
        self.assertEqual(self.call(6, 9, file_id)[0], 0)
        self.assertEqual(self.call(11, 1, file_id, 2, 123, scratch)[0], 12)
        self.assertEqual(self.call(6, 8, file_id, 2)[0], 0)
        for capacity in (0, -1, MAX_SLOTS + 1):
            self.assertEqual(self.call(11, 1, file_id, capacity, 123, scratch)[0], 18)
        self.assertEqual(self.call(11, 1, file_id, 2, 0, scratch)[0], 18)
        self.assertEqual(self.call(11, 1, file_id, 2, 124, scratch)[0], 17)
        self.assertEqual(self.call(6, 16, scratch, PAGE_SIZE - 1)[0], 0)
        self.assertEqual(self.call(11, 1, file_id, 2, 123, scratch)[0], 16)
        destination = self.root / "cache-cli.sqlite"
        subprocess.run([sys.executable, "-m", "gubid", "stdlib-source", str(destination), "11"],
                       cwd=ROOT, capture_output=True, text=True, check=True)
        with closing(sqlite3.connect(destination)) as connection:
            self.assertEqual(connection.execute("SELECT library_id FROM metadata").fetchone()[0], 11)

    def test_generation_exhaustion_disables_cache(self):
        _, _, file_id, scratch = self.make_database()
        error, cache = self.call(11, 1, file_id, 1, 123, scratch)
        self.assertEqual(error, 0)
        for offset, byte in enumerate((2**63 - 1).to_bytes(8, "little"), 56):
            self.assertEqual(self.call(6, 13, cache, offset, byte), (0, 0))
        self.assertEqual(self.call(11, 10, cache), (0, 2**63 - 1))
        self.assertEqual(self.call(11, 7, cache)[0], 18)
        self.assertEqual(self.call(11, 10, cache)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch)[0], 18)
        self.assertEqual(self.call(11, 2, cache), (0, 0))

    def test_hits_round_robin_eviction_and_bounds(self):
        _, pages, file_id, scratch = self.make_database()
        error, cache = self.call(11, 1, file_id, 2, 123, scratch)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 5, cache), (0, 2))
        self.assertEqual(self.call(11, 6, cache), (0, 4))
        self.assertEqual(self.call(11, 8, cache), (0, file_id))
        self.assertEqual(self.call(11, 9, cache), (0, 123))
        for index, expected in ((1, 0), (2, 0), (1, 1), (3, 0), (1, 0), (3, 1), (0, 0)):
            self.assertEqual(self.call(11, 3, cache, index, scratch), (0, expected))
            self.assertEqual(self.buffer_bytes(scratch), pages[index])
        self.assertEqual(self.call(6, 14, scratch, 0, PAGE_SIZE, 99)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 0, scratch), (0, 1))
        self.assertEqual(self.buffer_bytes(scratch), pages[0])
        for index in (-1, 4, 2**63 - 1):
            self.assertEqual(self.call(11, 3, cache, index, scratch)[0], 16)
        self.assertEqual(self.call(11, 3, cache, 0, cache)[0], 12)
        self.assertEqual(self.call(6, 16, scratch, PAGE_SIZE - 1)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 0, scratch)[0], 16)
        self.assertEqual(self.call(6, 9, file_id)[0], 0)
        self.assertEqual(self.call(11, 6, cache)[0], 12)
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.call(11, 9, cache)[0], 12)
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 0, scratch)[0], 16)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(11, 2, cache)[0], 16)

    def test_refresh_revalidates_and_fails_closed(self):
        _, pages, file_id, scratch = self.make_database()
        _, cache = self.call(11, 1, file_id, 2, 123, scratch)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(11, 8, cache)[0], 12)
        self.assertEqual(self.call(11, 9, cache)[0], 12)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        new_page = bytes([77]) * PAGE_SIZE
        self.write_file(file_id, PAGE_SIZE, new_page)
        self.write_file(file_id, 4 * PAGE_SIZE, bytes([88]) * PAGE_SIZE)
        self.write_file(file_id, 0, header(123, 5))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(11, 6, cache), (0, 5))
        self.assertEqual(self.call(11, 8, cache), (0, file_id))
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), new_page)
        self.assertEqual(self.call(6, 9, file_id)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch)[0], 12)
        self.assertEqual(self.call(6, 8, file_id, 2)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        self.assertEqual(self.call(11, 6, cache)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.write_file(file_id, 0, header(124, 5))
        self.assertEqual(self.call(11, 4, cache, scratch)[0], 17)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        self.write_file(file_id, 0, header(123, 5))
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), new_page)
        self.assertEqual(self.call(11, 4, cache, cache)[0], 12)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(6, 16, scratch, PAGE_SIZE - 1)[0], 0)
        self.assertEqual(self.call(11, 4, cache, scratch)[0], 16)
        self.assertEqual(self.call(6, 16, scratch, PAGE_SIZE)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(11, 2, cache)[0], 0)

    def test_multiple_caches_require_independent_invalidation(self):
        _, _, file_id, scratch = self.make_database()
        _, first = self.call(11, 1, file_id, 1, 123, scratch)
        _, second = self.call(11, 1, file_id, 1, 123, scratch)
        for cache in (first, second):
            self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
            self.assertEqual(self.call(11, 7, cache), (0, 0))
        new_page = bytes([91]) * PAGE_SIZE
        self.write_file(file_id, PAGE_SIZE, new_page)
        self.assertEqual(self.call(11, 4, first, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, first, 1, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), new_page)
        self.assertEqual(self.call(11, 3, second, 1, scratch)[0], 12)
        self.assertEqual(self.call(11, 4, second, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, second, 1, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), new_page)
        for cache in (first, second):
            self.assertEqual(self.call(11, 2, cache), (0, 0))

    def test_failed_miss_does_not_evict_existing_page(self):
        _, pages, file_id, scratch = self.make_database()
        _, cache = self.call(11, 1, file_id, 2, 123, scratch)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, cache, 2, scratch), (0, 0))
        self.assertEqual(self.call(6, 6, file_id, 3 * PAGE_SIZE + 17)[0], 0)
        self.assertNotEqual(self.call(11, 3, cache, 3, scratch)[0], 0)
        self.write_file(file_id, 3 * PAGE_SIZE, pages[3])
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 1))
        self.assertEqual(self.buffer_bytes(scratch), pages[1])
        self.assertEqual(self.call(11, 3, cache, 3, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), pages[3])
        self.assertEqual(self.call(11, 2, cache)[0], 0)

    def test_invalidate_around_journaled_page_commit(self):
        path, pages, file_id, scratch = self.make_database()
        temporary, published = self.root / "cache-journal-temp", self.root / "cache-journal"
        temporary.write_bytes(b"")
        journal = self.open_file(temporary)
        self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
        _, cache = self.call(11, 1, file_id, 2, 123, scratch)
        _, indexes = self.call(6, 10, 8)
        _, replacement = self.call(6, 10, PAGE_SIZE)
        self.assertEqual(self.call(6, 13, indexes, 0, 1)[0], 0)
        self.assertEqual(self.call(6, 14, replacement, 0, PAGE_SIZE, 77)[0], 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 1))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        error = commit(file_id, journal, scratch, 123, 456, indexes, replacement,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 1, scratch)[0], 12)
        self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
        self.assertEqual(self.call(11, 3, cache, 1, scratch), (0, 0))
        self.assertEqual(self.buffer_bytes(scratch), pages[1] if error else bytes([77]) * PAGE_SIZE)
        self.assertEqual(self.call(11, 2, cache)[0], 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)

    def test_invalidate_around_journaled_growth(self):
        path, pages, file_id, scratch = self.make_database()
        temporary, published = self.root / "cache-growth-temp", self.root / "cache-growth-journal"
        temporary.write_bytes(b"")
        journal = self.open_file(temporary)
        self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
        _, cache = self.call(11, 1, file_id, 2, 123, scratch)
        _, indexes = self.call(6, 10, 8)
        _, replacement = self.call(6, 10, PAGE_SIZE * 2)
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        new_page = bytes([77]) * PAGE_SIZE
        self.assertEqual(copy(replacement, 0, value(header(123, 5) + new_page), ctypes.byref(result)), 0)
        self.assertEqual(self.call(11, 3, cache, 0, scratch), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        commit = self.journal.gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        error = commit(file_id, journal, scratch, 123, 456, indexes, replacement, 5,
                       value(str(self.root).encode()), value(path.name.encode()),
                       value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
        self.assertEqual(error, 12 if os.name == "nt" else 0)
        self.assertEqual(self.call(11, 3, cache, 0, scratch)[0], 12)
        if not error:
            self.assertEqual(self.call(11, 4, cache, scratch), (0, 0))
            self.assertEqual(self.call(11, 6, cache), (0, 5))
            self.assertEqual(self.call(11, 3, cache, 4, scratch), (0, 0))
            self.assertEqual(self.buffer_bytes(scratch), new_page)
        self.assertEqual(self.call(11, 2, cache)[0], 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, file_id)[0], 0)
        expected = b"".join(pages) if error else header(123, 5) + b"".join(pages[1:]) + new_page
        self.assertEqual(path.read_bytes(), expected)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux fault-injection test")
    def test_partial_read_failure_preserves_cached_slots(self):
        source_dir = ROOT / "gubid/data/stdlib"
        fault_dir = self.root / "fault-cache"
        fault_dir.mkdir()
        wrapper = fault_dir / "wrapper.c"
        wrapper.write_text("""
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#include <sys/types.h>
#include <unistd.h>
static ssize_t injected_pread(int, void *, size_t, off_t);
#define pread injected_pread
#include "positioned-file.c"
#undef pread
int fail_after;
static ssize_t injected_pread(int fd, void *data, size_t count, off_t offset) {
    if (fail_after && --fail_after == 0) { errno = EIO; return -1; }
    return pread(fd, data, count > 1024 ? 1024 : count, offset);
}
""", encoding="utf-8")
        runtime_name = Path(self.runtimes[6]._name).name
        subprocess.run([CC, "-std=c99", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                        f"-Wl,-soname,{runtime_name}", "-I", str(source_dir),
                        str(wrapper), "-o", str(fault_dir / runtime_name)],
                       capture_output=True, text=True, check=True)
        for library in (self.runtimes[3], self.page, self.library):
            shutil.copyfile(library._name, fault_dir / Path(library._name).name)
        path = self.root / "cache-fault-db"
        path.write_bytes(header(123, 4) + b"".join(bytes([n]) * PAGE_SIZE for n in (11, 22, 33)))
        child = """
import ctypes, pathlib, sys
root, runtime, bytes_lib, page, cache, path = sys.argv[1:]
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
def text(data):
    data = data.encode()
    storage = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return Text(storage, len(data))
runtime = ctypes.CDLL(str(pathlib.Path(root) / runtime))
ctypes.CDLL(str(pathlib.Path(root) / bytes_lib))
ctypes.CDLL(str(pathlib.Path(root) / page))
cache = ctypes.CDLL(str(pathlib.Path(root) / cache))
def call(lib, library, operation, *args):
    fn = getattr(lib, f'gubid_lib_{library}_fn_{operation}')
    fn.argtypes = [ctypes.c_int64] * len(args) + [ctypes.POINTER(ctypes.c_int64)]
    fn.restype = ctypes.c_int64
    result = ctypes.c_int64()
    return fn(*args, ctypes.byref(result)), result.value
open_file = runtime.gubid_lib_6_fn_1
open_file.argtypes = [Text, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
file_id = ctypes.c_int64()
assert open_file(text(path), 1, ctypes.byref(file_id)) == 0
assert call(runtime, 6, 8, file_id.value, 2)[0] == 0
error, scratch = call(runtime, 6, 10, 4096)
assert error == 0
error, handle = call(cache, 11, 1, file_id.value, 2, 123, scratch)
assert error == 0
assert call(cache, 11, 3, handle, 1, scratch) == (0, 0)
assert call(cache, 11, 3, handle, 2, scratch) == (0, 0)
ctypes.c_int.in_dll(runtime, 'fail_after').value = 2
assert call(cache, 11, 3, handle, 3, scratch)[0] == 12
def contents():
    return bytes(call(runtime, 6, 12, scratch, i)[1] for i in range(4096))
assert contents() == bytes([33]) * 1024 + bytes([22]) * 3072
assert call(cache, 11, 3, handle, 1, scratch) == (0, 1)
assert contents() == bytes([11]) * 4096
assert call(cache, 11, 3, handle, 3, scratch) == (0, 0)
assert contents() == bytes([33]) * 4096
runtime.gubid_positioned_file_cleanup()
"""
        result = subprocess.run(
            [sys.executable, "-c", child, str(fault_dir), runtime_name,
             Path(self.runtimes[3]._name).name, Path(self.page._name).name,
             Path(self.library._name).name, str(path)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_randomized_reads_match_reference_and_replacement_order(self):
        _, pages, file_id, scratch = self.make_database()
        _, cache = self.call(11, 1, file_id, 3, 123, scratch)
        slots, victim = [None] * 3, 0
        rng = random.Random(147)
        for _ in range(60):
            index = rng.randrange(len(pages))
            hit = index in slots
            self.assertEqual(self.call(11, 3, cache, index, scratch), (0, int(hit)))
            self.assertEqual(self.buffer_bytes(scratch), pages[index])
            if not hit:
                slots[victim] = index
                victim = (victim + 1) % len(slots)
        self.assertEqual(self.call(11, 2, cache)[0], 0)

    def test_gubid_static_and_shared_consumers(self):
        graph = GraphBuilder(self.root / "cache-consumer.sqlite")
        db_path = self.root / "cache-consumer-db"
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)
            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        file_id = local(graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, str(db_path)), integer(1)], library_id=6))
        scratch = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.append(graph.call(8, [file_id(), integer(2)], library_id=6))
        cache = local(graph.call(1, [file_id(), integer(2), integer(123), scratch()],
                                 library_id=11, manifest=self.manifests["static"]))
        statements.append(graph.call(3, [cache(), integer(1), scratch()],
                                     library_id=11, manifest=self.manifests["static"]))
        graph.entry(graph.call(3, [cache(), integer(1), scratch()],
                               library_id=11, manifest=self.manifests["static"]))
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(header(123, 2) + bytes([11]) * PAGE_SIZE)
                _, executable = build(graph.path, f"cache-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "cache-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "1\n"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_cache_library_cross_compiles_for_windows(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "page-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared")
        _, _, artifact, _ = build_library(
            self.root / "cache.sqlite", "cache-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[page_manifest])
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
