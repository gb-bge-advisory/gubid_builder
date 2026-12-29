import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build
from gubid.spec import NodeKind
from tests.test_bytes import GraphBuilder


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/storage-path.c"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")


class Text(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_ubyte)), ("length", ctypes.c_size_t)]


def text(data):
    if isinstance(data, Path):
        data = str(data).encode("utf-8")
    storage = (ctypes.c_ubyte * max(len(data), 1))()
    storage[:len(data)] = data
    return Text(storage, len(data))


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class StoragePathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.temp.name) / ("storage.dll" if os.name == "nt" else "storage.so")
        flags = (["-shared"] if os.name == "nt" else
                 ["-dynamiclib" if sys.platform == "darwin" else "-shared", "-fPIC"])
        subprocess.run([CC, "-std=c99", *flags, "-Wall", "-Wextra", "-Werror",
                        str(SOURCE), "-o", str(cls.binary)], check=True, capture_output=True, text=True)
        cls.library = ctypes.CDLL(str(cls.binary))

    @classmethod
    def tearDownClass(cls):
        if os.name == "nt":
            import _ctypes
            _ctypes.FreeLibrary(cls.library._handle)
            cls.library._handle = 0
        cls.temp.cleanup()

    def call(self, operation, *paths):
        function = getattr(self.library, f"gubid_lib_8_fn_{operation}")
        function.argtypes = [Text] * len(paths) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        return function(*(text(path) for path in paths), ctypes.byref(result)), result.value

    def test_publication_sync_and_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / "source-é", root / "journal-é"
            source.write_bytes(b"first")
            destination.write_bytes(b"existing")
            self.assertEqual(self.call(2, source, destination)[0], 11)
            self.assertEqual((source.read_bytes(), destination.read_bytes()), (b"first", b"existing"))
            self.assertEqual(self.call(3, destination), (0, 0))
            self.assertEqual(self.call(2, source, destination), (0, 0))
            self.assertFalse(source.exists())
            self.assertEqual(destination.read_bytes(), b"first")
            capability = 0 if os.name == "nt" else 1
            self.assertEqual(self.call(4), (0, capability))
            sync_error, _ = self.call(1, root)
            self.assertEqual(sync_error, 12 if os.name == "nt" else 0)
            self.assertEqual(self.call(3, destination), (0, 0))
            self.assertEqual(self.call(3, destination)[0], 10)
            self.assertEqual(self.call(2, source, destination)[0], 10)
            self.assertEqual(self.call(2, b"bad\0path", b"x")[0], 14)
            self.assertEqual(self.call(1, b"")[0], 14)

    def test_make_directory_accepts_only_a_missing_or_existing_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(self.call(5, root / "créé"), (0, 0))
            self.assertEqual(self.call(5, root / "créé"), (0, 0))
            self.assertTrue((root / "créé").is_dir())
            (root / "file").write_bytes(b"x")
            self.assertEqual(self.call(5, root / "file")[0], 11)
            self.assertEqual(self.call(5, root / "absent" / "child")[0], 10)

    @unittest.skipIf(os.name == "nt", "Symlink creation can require Windows privileges")
    def test_rejects_directory_and_symlink_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "source").write_bytes(b"data")
            (root / "link").symlink_to(root / "source")
            self.assertEqual(self.call(2, root, root / "journal")[0], 12)
            self.assertEqual(self.call(2, root / "link", root / "journal")[0], 12)
            self.assertFalse((root / "journal").exists())

    def test_concurrent_publication_never_replaces_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = [root / "one", root / "two"]
            for index, source in enumerate(sources):
                source.write_text(str(index), encoding="utf-8")
            destination = root / "journal"
            code = """
import ctypes, sys
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
def text(value):
    data = value.encode('utf-8')
    storage = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return Text(storage, len(data))
library = ctypes.CDLL(sys.argv[1])
publish = library.gubid_lib_8_fn_2
publish.argtypes = [Text, Text, ctypes.POINTER(ctypes.c_int64)]
publish.restype = ctypes.c_int64
result = ctypes.c_int64()
print(publish(text(sys.argv[2]), text(sys.argv[3]), ctypes.byref(result)))
"""
            processes = [subprocess.Popen([sys.executable, "-c", code, str(self.binary), str(source),
                                            str(destination)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           text=True) for source in sources]
            outcomes = [process.communicate(timeout=30) for process in processes]
            self.assertEqual([process.returncode for process in processes], [0, 0], outcomes)
            codes = [int(stdout.strip()) for stdout, _ in outcomes]
            self.assertEqual(sorted(codes), [0, 11])
            winner, loser = codes.index(0), codes.index(11)
            self.assertEqual(destination.read_text(encoding="utf-8"), str(winner))
            self.assertEqual(sources[loser].read_text(encoding="utf-8"), str(loser))
            self.assertFalse(sources[winner].exists())

    @unittest.skipIf(os.name == "nt", "POSIX fault injection")
    def test_publication_and_sync_failures_are_reported_without_data_loss(self):
        wrapper = Path(self.temp.name) / "faults.c"
        binary = Path(self.temp.name) / "faults.so"
        wrapper.write_text("""
#define link injected_link
#define unlink injected_unlink
#define fsync injected_fsync
#include "storage-path.c"
#undef link
#undef unlink
#undef fsync
extern int link(const char *, const char *);
extern int unlink(const char *);
extern int fsync(int);
int fail_link, fail_unlink, fail_sync;
int injected_link(const char *a, const char *b) {
    if (fail_link) { errno = EIO; return -1; }
    return link(a, b);
}
int injected_unlink(const char *a) {
    if (fail_unlink) { errno = EIO; return -1; }
    return unlink(a);
}
int injected_fsync(int fd) {
    if (fail_sync) { errno = EIO; return -1; }
    return fsync(fd);
}
""", encoding="utf-8")
        flags = ["-dynamiclib" if sys.platform == "darwin" else "-shared", "-fPIC"]
        subprocess.run([CC, "-std=c99", *flags, "-Wall", "-Wextra", "-Werror",
                        "-I", str(SOURCE.parent), str(wrapper), "-o", str(binary)],
                       check=True, capture_output=True, text=True)
        library = ctypes.CDLL(str(binary))
        publish = library.gubid_lib_8_fn_2
        publish.argtypes = [Text, Text, ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        sync = library.gubid_lib_8_fn_1
        sync.argtypes = [Text, ctypes.POINTER(ctypes.c_int64)]
        sync.restype = ctypes.c_int64
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / "source", root / "journal"
            source.write_bytes(b"complete")
            result = ctypes.c_int64(-1)
            ctypes.c_int.in_dll(library, "fail_link").value = 1
            self.assertEqual(publish(text(source), text(destination), ctypes.byref(result)), 12)
            self.assertTrue(source.exists())
            self.assertFalse(destination.exists())
            ctypes.c_int.in_dll(library, "fail_link").value = 0
            ctypes.c_int.in_dll(library, "fail_unlink").value = 1
            self.assertEqual(publish(text(source), text(destination), ctypes.byref(result)), 12)
            self.assertEqual((source.read_bytes(), destination.read_bytes()), (b"complete", b"complete"))
            self.assertEqual(source.stat().st_ino, destination.stat().st_ino)
            ctypes.c_int.in_dll(library, "fail_sync").value = 1
            self.assertEqual(sync(text(root), ctypes.byref(result)), 12)

    def test_gubid_program_binds_and_links_both_ways(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / "source", root / "journal"
            graph = GraphBuilder(root / "program.sqlite")
            first = graph.new(NodeKind.TEXT_CONSTANT, str(source))
            second = graph.new(NodeKind.TEXT_CONSTANT, str(destination))
            graph.entry(graph.call(2, [first, second], library_id=8))
            for linkage in ("static", "shared"):
                with self.subTest(linkage=linkage):
                    source.write_bytes(b"journal")
                    _, executable = build(graph.path, linkage, cc=CC, ar=AR,
                                          output_root=root / "build", linkage=linkage)
                    result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                    self.assertEqual(result.stdout, "0\n")
                    self.assertEqual(destination.read_bytes(), b"journal")
                    destination.unlink()

    @unittest.skipUnless(MINGW and os.name != "nt", "Windows cross-compiler required")
    def test_windows_cross_compilation(self):
        output = Path(self.temp.name) / "cross.dll"
        subprocess.run([MINGW, "-std=c99", "-shared", "-Wall", "-Wextra", "-Werror",
                        str(SOURCE), "-o", str(output)], check=True, capture_output=True, text=True)
        self.assertEqual(output.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
