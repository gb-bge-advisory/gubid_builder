from contextlib import closing, contextmanager
import ctypes
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build
from gubid.native_runtime import NativeCatalogError, NativeCatalogRuntime
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from test_bytes import ByteValue, GraphBuilder, contents, value


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC, "C compiler required")
class PositionedFileRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/positioned-file.c"
        binary = Path(cls.temp.name) / ("positioned.dll" if os.name == "nt" else "positioned.so")
        flags = (["-shared"] if os.name == "nt" else
                 ["-dynamiclib" if sys.platform == "darwin" else "-shared", "-fPIC"])
        subprocess.run([CC, "-std=c99", *flags, "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        cls.binary = binary
        cls.library = ctypes.CDLL(str(binary))

    @classmethod
    def tearDownClass(cls):
        if os.name == "nt":
            import _ctypes
            _ctypes.FreeLibrary(cls.library._handle)
            cls.library._handle = 0
        cls.temp.cleanup()

    def tearDown(self):
        self.library.gubid_positioned_file_cleanup()

    @contextmanager
    def temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            try:
                yield directory
            finally:
                self.library.gubid_positioned_file_cleanup()

    def call(self, operation, parameters, result=None):
        result = ctypes.c_int64() if result is None else result
        function = getattr(self.library, f"gubid_lib_6_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_buffer_notes_are_cleared_by_writes_and_int64_reads(self):
        def call(operation, *arguments):
            code, result = self.call(operation, [(ctypes.c_int64, item) for item in arguments])
            return code, result.value

        first, second = call(10, 16)[1], call(10, 16)[1]
        writes = ((13, first, 0, 1), (14, first, 0, 4, 2), (15, second, 0, first, 0, 4))
        for operation, *arguments in writes:
            self.assertEqual(call(27, first, 1, 7)[0], 0)
            self.assertEqual(call(26, first, 1), (0, 7))
            self.assertEqual(call(26, first, 0), (0, 0))
            self.assertEqual(call(operation, *arguments)[0], 0)
            self.assertEqual(call(26, first, 1), (0, 0))
        call(27, first, 1, 7)
        self.assertEqual(call(15, first, 0, second, 0, 16)[0], 0)
        self.assertEqual(call(26, second, 1), (0, 7))
        self.assertEqual(call(15, first, 0, second, 0, 8)[0], 0)
        self.assertEqual(call(26, second, 1), (0, 0))
        self.assertEqual(call(26, first, 4)[0], 16)
        self.assertEqual(call(27, first, 0, -1)[0], 18)
        self.assertEqual(call(26, 0, 0)[0], 16)

        # A page sliced out of a larger buffer recalls notes made on identical content.
        page, slab, again = (call(10, size)[1] for size in (4096, 8192, 4096))
        call(14, page, 0, 4096, 9)
        self.assertEqual(call(26, page, 2), (0, 0))
        call(27, page, 2, 5)
        call(15, page, 0, slab, 100, 4096)
        call(15, slab, 100, again, 0, 4096)
        self.assertEqual(call(26, again, 2), (0, 5))
        call(13, again, 4095, 8)
        self.assertEqual(call(26, again, 2), (0, 0))
        for handle in (page, slab, again):
            call(17, handle)

        for index, byte in enumerate((2, 1, 0, 0, 0, 0, 0, 1)):
            call(13, first, 8 + index, byte)
        self.assertEqual(call(28, first, 8), (0, 2 + 256 + 256**7))
        self.assertEqual(call(28, first, 9)[0], 16)
        self.assertEqual(call(28, first, -1)[0], 16)
        call(13, first, 15, 128)
        self.assertEqual(call(28, first, 8)[0], 17)

    def test_positioned_io_sync_and_stale_handle(self):
        with self.temporary_files() as directory:
            path = Path(directory) / "data"
            target = value(os.fsencode(path))
            code, handle = self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])
            self.assertEqual(code, 0)
            id = handle.value
            self.assertEqual(self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])[0], 11)
            data = value(b"\x00\x01\xfe\xff")
            self.assertEqual(self.call(4, [(ctypes.c_int64, id), (ctypes.c_int64, 3),
                                           (ByteValue, data)])[0], 0)
            self.assertEqual(self.call(5, [(ctypes.c_int64, id)])[1].value, 7)
            code, result = self.call(3, [(ctypes.c_int64, id), (ctypes.c_int64, 2),
                                         (ctypes.c_int64, 5)], ByteValue())
            self.assertEqual((code, contents(result)), (0, b"\x00\x00\x01\xfe\xff"))
            self.assertEqual(self.call(3, [(ctypes.c_int64, id), (ctypes.c_int64, 6),
                                          (ctypes.c_int64, 2)], ByteValue())[0], 16)
            self.assertEqual(self.call(3, [(ctypes.c_int64, id), (ctypes.c_int64, 2**63 - 1),
                                          (ctypes.c_int64, 1)], ByteValue())[0], 16)
            self.assertEqual(self.call(6, [(ctypes.c_int64, id), (ctypes.c_int64, 4)])[0], 0)
            self.assertEqual(self.call(7, [(ctypes.c_int64, id)])[0], 0)
            self.assertEqual(self.call(2, [(ctypes.c_int64, id)])[0], 0)
            self.assertEqual(path.read_bytes(), b"\x00\x00\x00\x00")
            self.assertEqual(self.call(5, [(ctypes.c_int64, id)])[0], 16)
            self.assertEqual(self.call(2, [(ctypes.c_int64, id)])[0], 16)
            self.assertEqual(contents(result), b"\x00\x00\x01\xfe\xff")
            _, new = self.call(1, [(ByteValue, target), (ctypes.c_int64, 0)])
            self.assertNotEqual(new.value, id)
            self.assertEqual(self.call(4, [(ctypes.c_int64, new.value), (ctypes.c_int64, 0),
                                           (ByteValue, data)])[0], 12)

    def test_nonblocking_lock_conflict_and_release(self):
        with self.temporary_files() as directory:
            path = Path(directory) / "lock"
            target = value(os.fsencode(path))
            _, handle = self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])
            self.assertEqual(self.call(21, [(ctypes.c_int64, handle.value)])[1].value, 0)
            self.assertEqual(self.call(8, [(ctypes.c_int64, handle.value),
                                           (ctypes.c_int64, 2)])[0], 0)
            self.assertEqual(self.call(21, [(ctypes.c_int64, handle.value)])[1].value, 2)
            probe = """
import ctypes, sys
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
data = sys.argv[2].encode('utf-8')
buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
text = Text(buf, len(data))
library = ctypes.CDLL(sys.argv[1])
open_file = library.gubid_lib_6_fn_1
open_file.argtypes = [Text, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
open_file.restype = ctypes.c_int64
lock_file = library.gubid_lib_6_fn_8
lock_file.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
lock_file.restype = ctypes.c_int64
handle, result = ctypes.c_int64(), ctypes.c_int64()
code = open_file(text, 1, ctypes.byref(handle))
if not code:
    code = lock_file(handle.value, 2, ctypes.byref(result))
library.gubid_positioned_file_cleanup()
sys.exit(0 if code == 0 else 1)
"""
            blocked = subprocess.run([sys.executable, "-c", probe, str(self.binary), str(path)],
                                     capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(self.call(9, [(ctypes.c_int64, handle.value)])[0], 0)
            self.assertEqual(self.call(21, [(ctypes.c_int64, handle.value)])[1].value, 0)
            available = subprocess.run([sys.executable, "-c", probe, str(self.binary), str(path)],
                                       capture_output=True)
            self.assertEqual(available.returncode, 0, available.stderr)

    def test_shared_locks_and_close_release(self):
        with self.temporary_files() as directory:
            path = Path(directory) / "lock"
            target = value(os.fsencode(path))
            _, first = self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])
            _, second = self.call(1, [(ByteValue, target), (ctypes.c_int64, 1)])
            _, third = self.call(1, [(ByteValue, target), (ctypes.c_int64, 1)])
            for handle in (first.value, second.value):
                self.assertEqual(self.call(8, [(ctypes.c_int64, handle),
                                               (ctypes.c_int64, 1)])[0], 0)
                self.assertEqual(self.call(21, [(ctypes.c_int64, handle)])[1].value, 1)
            self.assertEqual(self.call(8, [(ctypes.c_int64, third.value),
                                           (ctypes.c_int64, 2)])[0], 12)
            self.assertEqual(self.call(2, [(ctypes.c_int64, first.value)])[0], 0)
            self.assertEqual(self.call(9, [(ctypes.c_int64, second.value)])[0], 0)
            self.assertEqual(self.call(8, [(ctypes.c_int64, third.value),
                                           (ctypes.c_int64, 2)])[0], 0)
            self.assertEqual(self.call(2, [(ctypes.c_int64, third.value)])[0], 0)
            self.assertEqual(self.call(9, [(ctypes.c_int64, second.value)])[0], 12)
            self.assertEqual(self.call(1, [(ByteValue, value(os.fsencode(directory))),
                                           (ctypes.c_int64, 0)])[0], 12)

    def test_locked_same_directory_publication_checks_handle_and_names(self):
        with self.temporary_files() as directory:
            root = Path(directory)
            database, temporary, other, published = root / "database", root / "temp", root / "other", root / "journal"
            database.write_bytes(b"database")
            temporary.write_bytes(b"preimage")
            other.write_bytes(b"other")
            code, db = self.call(1, [(ByteValue, value(os.fsencode(database))), (ctypes.c_int64, 1)])
            self.assertEqual(code, 0)
            code, handle = self.call(1, [(ByteValue, value(os.fsencode(temporary))), (ctypes.c_int64, 1)])
            self.assertEqual(code, 0)

            def publish(source="temp", destination="journal", folder=directory,
                        file=handle.value, db_file=db.value, db_name="database"):
                return self.call(22, [(ctypes.c_int64, db_file), (ctypes.c_int64, file),
                                      (ByteValue, value(os.fsencode(folder))),
                                      (ByteValue, value(os.fsencode(db_name))),
                                      (ByteValue, value(os.fsencode(source))),
                                      (ByteValue, value(os.fsencode(destination)))])[0]

            self.assertEqual(publish(), 12)
            self.assertEqual(self.call(8, [(ctypes.c_int64, handle.value), (ctypes.c_int64, 2)])[0], 0)
            self.assertEqual(publish(), 12)
            self.assertEqual(self.call(8, [(ctypes.c_int64, db.value), (ctypes.c_int64, 2)])[0], 0)
            if os.name == "nt":
                self.assertEqual(publish(), 12)
                self.assertEqual(self.call(2, [(ctypes.c_int64, handle.value)])[0], 0)
                self.assertEqual(self.call(2, [(ctypes.c_int64, db.value)])[0], 0)
                self.assertEqual(temporary.read_bytes(), b"preimage")
                self.assertFalse(published.exists())
                return
            for name in ("", ".", "..", "sub/file", "sub\\file", "a\0b"):
                with self.subTest(name=name):
                    self.assertEqual(publish(source=name), 14)
                    self.assertEqual(publish(destination=name), 14)
                    self.assertEqual(publish(db_name=name), 14)
            self.assertEqual(publish(source="missing"), 10)
            self.assertEqual(publish(db_name="missing"), 10)
            self.assertEqual(publish(db_name="other"), 12)
            self.assertEqual(publish(db_name="temp"), 12)
            self.assertEqual(publish(source="other"), 12)
            symlink = root / "symlink"
            symlink.symlink_to(temporary.name)
            self.assertEqual(publish(source="symlink"), 12)
            database_link = root / "database-link"
            database_link.symlink_to(database.name)
            self.assertEqual(publish(db_name="database-link"), 12)
            self.assertEqual(publish(destination="other"), 11)
            self.assertEqual(publish(destination="database"), 11)
            self.assertEqual(publish(folder=str(root / "missing")), 10)
            self.assertEqual(publish(folder=str(other)), 12)
            self.assertEqual(publish(file=-1), 16)
            self.assertEqual(publish(db_file=-1), 16)
            self.assertEqual(publish(db_file=handle.value), 12)
            self.assertEqual(temporary.read_bytes(), b"preimage")
            self.assertEqual(database.read_bytes(), b"database")
            self.assertEqual(other.read_bytes(), b"other")
            self.assertFalse(published.exists())
            self.assertEqual(publish(), 0)
            self.assertFalse(temporary.exists())
            self.assertEqual(published.read_bytes(), b"preimage")
            self.assertEqual(self.call(5, [(ctypes.c_int64, handle.value)])[1].value, 8)

    def test_check_and_remove_locked_journal_require_matching_names(self):
        with self.temporary_files() as directory:
            root = Path(directory)
            db_path, journal_path, other_path = root / "db", root / "journal", root / "other"
            db_path.write_bytes(b"database")
            journal_path.write_bytes(b"journal")
            other_path.write_bytes(b"other")
            handles = []
            for path in (db_path, journal_path):
                code, handle = self.call(1, [(ByteValue, value(os.fsencode(path))), (ctypes.c_int64, 1)])
                self.assertEqual(code, 0)
                handles.append(handle.value)

            def operation(number, db_name="db", name="journal", db=handles[0], journal=handles[1]):
                return self.call(number, [(ctypes.c_int64, db), (ctypes.c_int64, journal),
                                          (ByteValue, value(os.fsencode(root))),
                                          (ByteValue, value(os.fsencode(db_name))),
                                          (ByteValue, value(os.fsencode(name)))])[0]

            self.assertEqual(operation(23), 12)
            for handle in handles:
                self.assertEqual(self.call(8, [(ctypes.c_int64, handle), (ctypes.c_int64, 2)])[0], 0)
            if os.name == "nt":
                self.assertEqual(operation(23), 12)
                self.assertEqual(operation(24), 12)
            else:
                self.assertEqual(operation(23), 0)
                for number in (23, 24):
                    self.assertEqual(operation(number, db_name="other"), 12)
                    self.assertEqual(operation(number, name="other"), 12)
                    self.assertEqual(operation(number, name="db"), 12)
                    self.assertEqual(operation(number, name="../journal"), 14)
                    self.assertEqual(operation(number, name="missing"), 10)
                    self.assertEqual(operation(number, journal=handles[0]), 12)
                    self.assertEqual(operation(number, db=-1), 16)
                (root / "link").symlink_to("journal")
                self.assertEqual(operation(24, name="link"), 12)
                self.assertEqual(operation(24), 0)
                self.assertEqual(operation(23), 10)
            for handle in handles:
                self.assertEqual(self.call(2, [(ctypes.c_int64, handle)])[0], 0)
            self.assertEqual(db_path.read_bytes(), b"database")
            self.assertEqual(other_path.read_bytes(), b"other")
            self.assertEqual(journal_path.exists(), os.name == "nt")

    def test_discover_locked_journal_and_reject_invalid_names(self):
        with self.temporary_files() as directory:
            root = Path(directory)
            database, other, journal = root / "db", root / "other", root / "journal"
            database.write_bytes(b"database")
            other.write_bytes(b"other")
            code, db = self.call(1, [(ByteValue, value(os.fsencode(database))), (ctypes.c_int64, 1)])
            self.assertEqual(code, 0)

            def discover(db_name="db", name="journal", handle=db.value):
                return self.call(25, [(ctypes.c_int64, handle), (ByteValue, value(os.fsencode(root))),
                                      (ByteValue, value(os.fsencode(db_name))),
                                      (ByteValue, value(os.fsencode(name)))])

            self.assertEqual(discover()[0], 12)
            self.assertEqual(self.call(8, [(ctypes.c_int64, db.value), (ctypes.c_int64, 2)])[0], 0)
            if os.name == "nt":
                code, result = discover()
                self.assertEqual((code, result.value), (0, 0))
                self.assertEqual(discover(db_name="other")[0], 12)
                self.assertEqual(discover(db_name="missing")[0], 10)
                for name in ("", ".", "..", "sub/file", "file:stream", "NUL", "con.txt",
                             "COM1", "LPT9", "a.", "a ", "..journal", ".con", ".LPT9.log"):
                    self.assertEqual(discover(name=name)[0], 14)
                for name in (".db.bootstrap.journal", ".db.import-1.journal", ".journal"):
                    code, result = discover(name=name)
                    self.assertEqual((code, result.value), (0, 0))
                self.assertEqual(discover(name="db")[0], 12)
                self.assertEqual(discover(name="DB")[0], 12 if (root / "DB").exists() else 0)
                self.assertEqual(discover(handle=-1)[0], 16)
                (root / "dir").mkdir()
                self.assertEqual(discover(name="dir")[0], 12)
                try:
                    (root / "broken-link").symlink_to(root / "missing-target")
                except OSError:
                    pass
                else:
                    self.assertEqual(discover(name="broken-link")[0], 12)
                self.assertFalse(journal.exists())
                journal.write_bytes(b"journal")
                self.assertEqual(discover()[0], 12)
                self.assertEqual(journal.read_bytes(), b"journal")
                return
            code, result = discover()
            self.assertEqual((code, result.value), (0, 0))
            self.assertEqual(discover(db_name="other")[0], 12)
            self.assertEqual(discover(db_name="missing")[0], 10)
            self.assertEqual(discover(name="../journal")[0], 14)
            self.assertEqual(discover(name="db")[0], 12)
            self.assertEqual(discover(handle=-1)[0], 16)
            (root / "link").symlink_to(other.name)
            self.assertEqual(discover(name="link")[0], 12)
            (root / "dir").mkdir()
            self.assertEqual(discover(name="dir")[0], 12)
            if hasattr(os, "mkfifo"):
                os.mkfifo(root / "fifo")
                self.assertEqual(discover(name="fifo")[0], 12)
            journal.write_bytes(b"journal")
            code, handle = discover()
            self.assertEqual(code, 0)
            self.assertGreater(handle.value, 0)
            self.assertEqual(self.call(21, [(ctypes.c_int64, handle.value)])[1].value, 2)
            self.assertEqual(discover()[0], 12)
            self.assertEqual(self.call(2, [(ctypes.c_int64, handle.value)])[0], 0)
            code, handle = discover()
            self.assertEqual(code, 0)
            self.assertEqual(self.call(2, [(ctypes.c_int64, handle.value)])[0], 0)
            self.assertEqual(journal.read_bytes(), b"journal")

    @unittest.skipUnless(os.name == "nt", "Windows-specific journal discovery")
    def test_windows_discovery_in_unicode_directory(self):
        with self.temporary_files() as directory:
            root = Path(directory) / "données"
            root.mkdir()
            database = root / "data.db"
            database.write_bytes(b"database")
            code, handle = self.call(1, [(ByteValue, value(str(database).encode("utf-8"))),
                                         (ctypes.c_int64, 1)])
            self.assertEqual(code, 0)
            self.assertEqual(self.call(8, [(ctypes.c_int64, handle.value), (ctypes.c_int64, 2)])[0], 0)
            arguments = [(ctypes.c_int64, handle.value), (ByteValue, value(str(root).encode("utf-8"))),
                         (ByteValue, value(b"data.db")), (ByteValue, value(b"journal.db"))]
            code, result = self.call(25, arguments)
            self.assertEqual((code, result.value), (0, 0))
            (root / "journal.db").write_bytes(b"preimage")
            self.assertEqual(self.call(25, arguments)[0], 12)

    @unittest.skipIf(os.name == "nt", "Windows discovery exercises the native component check")
    def test_windows_component_rules_accept_generated_journal_names(self):
        source_dir = Path(__file__).resolve().parents[1] / "gubid/data/stdlib"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, binary = root / "component.c", root / "component.so"
            source.write_text(
                '#define GUBID_TEST_WINDOWS_COMPONENT\n#include "positioned-file.c"\n'
                'int test_component(gubid_text name) { return safe_windows_component(name); }\n',
                encoding="utf-8")
            flags = ["-dynamiclib"] if sys.platform == "darwin" else ["-shared", "-fPIC"]
            subprocess.run([CC, "-std=c99", *flags, "-Wall", "-Wextra", "-Werror",
                            "-I", str(source_dir), str(source), "-o", str(binary)],
                           capture_output=True, text=True, check=True)
            library = ctypes.CDLL(str(binary))
            check = library.test_component
            check.argtypes = [ByteValue]
            check.restype = ctypes.c_int
            for name in (b"db", b".db.bootstrap.journal", b".db.import-1.journal", b".journal"):
                with self.subTest(name=name):
                    self.assertEqual(check(value(name)), 1)
            for name in (b"", b".", b"..", b"..journal", b"../journal", b".con",
                         b".LPT9.log", b"con.txt", b"file:stream", b"a.", b"a "):
                with self.subTest(name=name):
                    self.assertEqual(check(value(name)), 0)

    @unittest.skipIf(os.name == "nt", "Handle-bound publication is unsupported on Windows")
    def test_locked_publication_concurrent_writers_do_not_replace(self):
        with self.temporary_files() as directory:
            root = Path(directory)
            for name in ("one", "two"):
                (root / name).write_bytes(name.encode())
                (root / f"{name}-database").write_bytes(b"database")
            program = """
import ctypes, pathlib, sys
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
def text(value):
    data = value.encode('utf-8')
    storage = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return Text(storage, len(data))
binary, root, source = sys.argv[1:]
library = ctypes.CDLL(binary)
opened = library.gubid_lib_6_fn_1
opened.argtypes = [Text, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
opened.restype = ctypes.c_int64
lock = library.gubid_lib_6_fn_8
lock.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
lock.restype = ctypes.c_int64
publish = library.gubid_lib_6_fn_22
publish.argtypes = [ctypes.c_int64, ctypes.c_int64, Text, Text, Text, Text, ctypes.POINTER(ctypes.c_int64)]
publish.restype = ctypes.c_int64
handle, database, result = ctypes.c_int64(), ctypes.c_int64(), ctypes.c_int64()
db_name = source + '-database'
assert opened(text(str(pathlib.Path(root) / db_name)), 1, ctypes.byref(database)) == 0
assert lock(database.value, 2, ctypes.byref(result)) == 0
assert opened(text(str(pathlib.Path(root) / source)), 1, ctypes.byref(handle)) == 0
assert lock(handle.value, 2, ctypes.byref(result)) == 0
print(publish(database.value, handle.value, text(root), text(db_name),
              text(source), text('journal'), ctypes.byref(result)))
"""
            processes = [subprocess.Popen([sys.executable, "-c", program, str(self.binary), str(root), name],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                         for name in ("one", "two")]
            outputs = [process.communicate(timeout=30) for process in processes]
            self.assertEqual([process.returncode for process in processes], [0, 0], outputs)
            codes = [int(output[0]) for output in outputs]
            self.assertEqual(sorted(codes), [0, 11])
            names = ("one", "two")
            winner, loser = names[codes.index(0)], names[codes.index(11)]
            self.assertEqual((root / "journal").read_bytes(), winner.encode())
            self.assertFalse((root / winner).exists())
            self.assertEqual((root / loser).read_bytes(), loser.encode())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux fault-injection test")
    def test_publication_failure_and_crash_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "faults.c"
            binary = root / "faults.so"
            source.write_text("""
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#include <fcntl.h>
#include <unistd.h>
static int fault_linkat(int, const char *, int, const char *, int);
static int fault_unlinkat(int, const char *, int);
static int fault_fsync(int);
#define linkat fault_linkat
#define unlinkat fault_unlinkat
#define fsync fault_fsync
#include "positioned-file.c"
#undef linkat
#undef unlinkat
#undef fsync
int fail_link, fail_unlink, fail_sync, crash_link, crash_unlink, crash_sync;
static int fault_linkat(int from, const char *src, int to, const char *dst, int flags) {
    if (fail_link) { errno = EIO; return -1; }
    int result = linkat(from, src, to, dst, flags);
    if (!result && crash_link) _exit(93);
    return result;
}
static int fault_unlinkat(int fd, const char *path, int flags) {
    if (fail_unlink) { errno = EIO; return -1; }
    int result = unlinkat(fd, path, flags);
    if (!result && crash_unlink) _exit(93);
    return result;
}
static int fault_fsync(int fd) {
    if (fail_sync && --fail_sync == 0) { errno = EIO; return -1; }
    int result = fsync(fd);
    if (!result && crash_sync && --crash_sync == 0) _exit(93);
    return result;
}
""", encoding="utf-8")
            source_dir = Path(__file__).resolve().parents[1] / "gubid/data/stdlib"
            subprocess.run([CC, "-std=c99", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            "-I", str(source_dir), str(source), "-o", str(binary)],
                           capture_output=True, text=True, check=True)
            fault_runtime = ctypes.CDLL(str(binary))
            original_runtime, self.library = self.library, fault_runtime
            try:
                database = root / "database"
                database.write_bytes(b"database")
                for flag, count, linked, retained in (
                    ("fail_sync", 1, False, True),
                    ("fail_link", 1, False, True),
                    ("fail_unlink", 1, True, True),
                    ("fail_sync", 2, True, False),
                ):
                    with self.subTest(failure=flag, count=count):
                        temporary, published = root / f"{flag}-{count}-temp", root / f"{flag}-{count}-journal"
                        temporary.write_bytes(b"preimage")
                        code, handle = self.call(
                            1, [(ByteValue, value(os.fsencode(temporary))), (ctypes.c_int64, 1)])
                        self.assertEqual(code, 0)
                        code, db = self.call(
                            1, [(ByteValue, value(os.fsencode(database))), (ctypes.c_int64, 1)])
                        self.assertEqual(code, 0)
                        self.assertEqual(self.call(8, [(ctypes.c_int64, handle.value),
                                                       (ctypes.c_int64, 2)])[0], 0)
                        self.assertEqual(self.call(8, [(ctypes.c_int64, db.value),
                                                       (ctypes.c_int64, 2)])[0], 0)
                        ctypes.c_int.in_dll(fault_runtime, flag).value = count
                        error, _ = self.call(22, [(ctypes.c_int64, db.value), (ctypes.c_int64, handle.value),
                                                 (ByteValue, value(os.fsencode(root))),
                                                 (ByteValue, value(os.fsencode(database.name))),
                                                 (ByteValue, value(os.fsencode(temporary.name))),
                                                 (ByteValue, value(os.fsencode(published.name)))])
                        ctypes.c_int.in_dll(fault_runtime, flag).value = 0
                        self.assertEqual(error, 12)
                        self.assertEqual(published.exists(), linked)
                        if linked:
                            self.assertEqual(published.read_bytes(), b"preimage")
                        self.assertEqual(temporary.exists(), retained)
                        self.assertEqual(self.call(2, [(ctypes.c_int64, handle.value)])[0], 0)
                        self.assertEqual(self.call(2, [(ctypes.c_int64, db.value)])[0], 0)
            finally:
                fault_runtime.gubid_positioned_file_cleanup()
                self.library = original_runtime
            child = """
import ctypes, pathlib, sys
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
def text(value):
    data = value.encode('utf-8')
    storage = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return Text(storage, len(data))
binary, root, source, destination, flag, count = sys.argv[1:]
library = ctypes.CDLL(binary)
opened = library.gubid_lib_6_fn_1
opened.argtypes = [Text, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
opened.restype = ctypes.c_int64
lock = library.gubid_lib_6_fn_8
lock.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
lock.restype = ctypes.c_int64
publish = library.gubid_lib_6_fn_22
publish.argtypes = [ctypes.c_int64, ctypes.c_int64, Text, Text, Text, Text, ctypes.POINTER(ctypes.c_int64)]
publish.restype = ctypes.c_int64
handle, database, result = ctypes.c_int64(), ctypes.c_int64(), ctypes.c_int64()
assert opened(text(str(pathlib.Path(root) / 'database')), 1, ctypes.byref(database)) == 0
assert lock(database.value, 2, ctypes.byref(result)) == 0
assert opened(text(str(pathlib.Path(root) / source)), 1, ctypes.byref(handle)) == 0
assert lock(handle.value, 2, ctypes.byref(result)) == 0
ctypes.c_int.in_dll(library, flag).value = int(count)
publish(database.value, handle.value, text(root), text('database'),
        text(source), text(destination), ctypes.byref(result))
raise AssertionError('injected crash did not occur')
"""
            for flag, count, retained, linked in (
                ("crash_sync", 1, True, False),
                ("crash_link", 1, True, True),
                ("crash_unlink", 1, False, True),
                ("crash_sync", 2, False, True),
            ):
                with self.subTest(crash=flag, count=count):
                    temporary = root / f"{flag}-{count}-crash-temp"
                    published = root / f"{flag}-{count}-crash-journal"
                    temporary.write_bytes(b"preimage")
                    result = subprocess.run(
                        [sys.executable, "-c", child, str(binary), str(root), temporary.name,
                         published.name, flag, str(count)], capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 93, result.stderr)
                    self.assertEqual(temporary.exists(), retained)
                    self.assertEqual(published.exists(), linked)
                    if retained:
                        self.assertEqual(temporary.read_bytes(), b"preimage")
                    if linked:
                        self.assertEqual(published.read_bytes(), b"preimage")

    def test_mutable_byte_buffer_lifetime_and_operations(self):
        args = lambda *values: [(ctypes.c_int64, item) for item in values]
        self.assertEqual(self.call(10, args(-1))[0], 18)
        code, result = self.call(10, args(4))
        self.assertEqual(code, 0)
        handle = result.value
        self.assertEqual(self.call(11, args(handle))[1].value, 4)
        self.assertEqual(self.call(20, [*args(handle, 0), (ByteValue, value(b"abcd"))])[0], 0)
        self.assertEqual(self.call(15, args(handle, 0, handle, 1, 3))[0], 0)
        self.assertEqual([self.call(12, args(handle, i))[1].value for i in range(4)],
                         list(b"aabc"))
        self.assertEqual(self.call(14, args(handle, 1, 2, 255))[0], 0)
        self.assertEqual(self.call(13, args(handle, 0, 256))[0], 18)
        self.assertEqual(self.call(14, args(handle, 4, 0, -1))[0], 18)
        for start, count in ((-1, 0), (4, 1), (0, -1), (2**63 - 1, 1)):
            self.assertEqual(self.call(14, args(handle, start, count, 3))[0], 16)
        self.assertEqual(self.call(20, [*args(handle, 3), (ByteValue, value(b"ab"))])[0], 16)
        self.assertEqual(self.call(16, args(handle, 6))[0], 0)
        self.assertEqual([self.call(12, args(handle, i))[1].value for i in range(4, 6)], [0, 0])
        self.assertEqual(self.call(16, args(handle, 0))[0], 0)
        self.assertEqual(self.call(14, args(handle, 0, 0, 0))[0], 0)
        self.assertEqual(self.call(17, args(handle))[0], 0)
        self.assertEqual(self.call(11, args(handle))[0], 16)
        self.assertEqual(self.call(17, args(handle))[0], 16)
        self.assertNotEqual(self.call(10, args(0))[1].value, handle)

    def test_many_buffers_survive_table_growth_and_stay_stale_after_release(self):
        args = lambda *values: [(ctypes.c_int64, item) for item in values]
        handles = [self.call(10, args(1))[1].value for _ in range(1000)]
        for index, handle in enumerate(handles):
            self.assertEqual(self.call(13, args(handle, 0, index % 256))[0], 0)
        for handle in handles[::3]:
            self.assertEqual(self.call(17, args(handle))[0], 0)
        self.assertNotIn(self.call(10, args(1))[1].value, handles)
        for index, handle in enumerate(handles):
            code, result = self.call(12, args(handle, 0))
            if index % 3:
                self.assertEqual((code, result.value), (0, index % 256))
            else:
                self.assertEqual(code, 16)

    def test_native_bulk_buffer_read_checks_range_and_lifetime(self):
        args = lambda *values: [(ctypes.c_int64, item) for item in values]
        _, allocated = self.call(10, args(4))
        handle = allocated.value
        self.assertEqual(self.call(20, [*args(handle, 0), (ByteValue, value(b"a\x00bc"))])[0], 0)
        runtime = NativeCatalogRuntime({6: self.library})
        self.assertEqual(runtime.read_buffer(handle, 4), b"a\x00bc")
        self.assertEqual(runtime.read_buffer(handle, 0), b"")
        with self.assertRaises(NativeCatalogError):
            runtime.read_buffer(handle, 5)
        for size in (-1, True, 2**63):
            with self.assertRaises(ValueError):
                runtime.read_buffer(handle, size)
        function = self.library.gubid_positioned_buffer_read
        self.assertEqual(function(handle, 0, 1, None), 16)
        self.assertEqual(function(handle, 2**63 - 1, 1, None), 16)
        self.assertEqual(self.call(17, args(handle))[0], 0)
        with self.assertRaises(NativeCatalogError):
            runtime.read_buffer(handle, 0)

    def test_buffered_positioned_io_and_partial_read(self):
        args = lambda *values: [(ctypes.c_int64, item) for item in values]
        with self.temporary_files() as directory:
            path = Path(directory) / "buffered"
            code, opened = self.call(1, [(ByteValue, value(os.fsencode(path))), (ctypes.c_int64, 2)])
            self.assertEqual(code, 0)
            file = opened.value
            _, allocated = self.call(10, args(6))
            buffer = allocated.value
            self.assertNotEqual(buffer, file)
            self.assertEqual(self.call(11, args(file))[0], 16)
            self.assertEqual(self.call(5, args(buffer))[0], 16)
            self.assertEqual(self.call(20, [*args(buffer, 0), (ByteValue, value(b"abcdef"))])[0], 0)
            self.assertEqual(self.call(19, args(file, 2, buffer, 1, 4))[0], 0)
            self.assertEqual(path.read_bytes(), b"\0\0bcde")
            self.assertEqual(self.call(14, args(buffer, 0, 6, 0))[0], 0)
            self.assertEqual(self.call(18, args(file, 2, buffer, 1, 4))[0], 0)
            self.assertEqual([self.call(12, args(buffer, i))[1].value for i in range(6)],
                             list(b"\0bcde\0"))
            self.assertEqual(self.call(18, args(file, 5, buffer, 0, 2))[0], 16)
            self.assertEqual(self.call(12, args(buffer, 0))[1].value, ord("e"))
            for operation in (18, 19):
                for values in ((file, -1, buffer, 0, 1), (file, 2**63 - 1, buffer, 0, 1),
                               (file, 0, buffer, 6, 1), (file, 0, buffer, 0, -1)):
                    self.assertEqual(self.call(operation, args(*values))[0], 16)
                self.assertEqual(self.call(operation, args(file, 0, buffer, 6, 0))[0], 0)
            self.assertEqual(self.call(2, args(file))[0], 0)
            self.assertEqual(self.call(17, args(buffer))[0], 0)

    @unittest.skipIf(os.name == "nt", "POSIX fault injection")
    def test_short_io_interruption_and_partial_failure(self):
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/positioned-file.c"
        wrapper = Path(self.temp.name) / "positioned-faults.c"
        binary = Path(self.temp.name) / "positioned-faults.so"
        wrapper.write_text("""
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#include <sys/types.h>
#include <unistd.h>
static ssize_t injected_pread(int, void *, size_t, off_t);
static ssize_t injected_pwrite(int, const void *, size_t, off_t);
static int injected_fsync(int);
#define pread injected_pread
#define pwrite injected_pwrite
#define fsync injected_fsync
#include "positioned-file.c"
#undef pread
#undef pwrite
#undef fsync
int interrupt_read, interrupt_write, fail_read, fail_read_after, fail_write_after, fail_sync;
static ssize_t injected_pread(int fd, void *data, size_t count, off_t offset) {
    if (interrupt_read) { interrupt_read = 0; errno = EINTR; return -1; }
    if (fail_read || (fail_read_after && --fail_read_after == 0)) { errno = EIO; return -1; }
    return pread(fd, data, count > 2 ? 2 : count, offset);
}
static ssize_t injected_pwrite(int fd, const void *data, size_t count, off_t offset) {
    if (interrupt_write) { interrupt_write = 0; errno = EINTR; return -1; }
    if (fail_write_after && --fail_write_after == 0) { errno = EIO; return -1; }
    return pwrite(fd, data, count > 2 ? 2 : count, offset);
}
static int injected_fsync(int fd) {
    if (fail_sync) { errno = EIO; return -1; }
    return fsync(fd);
}
""", encoding="utf-8")
        flags = ["-dynamiclib" if sys.platform == "darwin" else "-shared", "-fPIC"]
        subprocess.run([CC, "-std=c99", *flags, "-Wall", "-Wextra", "-Werror",
                        "-I", str(source.parent), str(wrapper), "-o", str(binary)],
                       capture_output=True, text=True, check=True)
        library = ctypes.CDLL(str(binary))

        def call(operation, parameters, result=None):
            result = ctypes.c_int64(-1) if result is None else result
            function = getattr(library, f"gubid_lib_6_fn_{operation}")
            function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
            function.restype = ctypes.c_int64
            return function(*(item for _, item in parameters), ctypes.byref(result)), result

        def flag(name, setting):
            ctypes.c_int.in_dll(library, name).value = setting

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "file"
            try:
                code, handle = call(1, [(ByteValue, value(os.fsencode(path))), (ctypes.c_int64, 2)])
                self.assertEqual(code, 0)
                arguments = lambda *values: [(ctypes.c_int64, item) for item in values]
                flag("interrupt_write", 1)
                data = value(b"abcdef")
                self.assertEqual(call(4, [*arguments(handle.value, 0), (ByteValue, data)])[0], 0)
                flag("interrupt_read", 1)
                code, result = call(3, arguments(handle.value, 0, 6), ByteValue())
                self.assertEqual((code, contents(result)), (0, b"abcdef"))
                flag("fail_write_after", 2)
                self.assertEqual(call(4, [*arguments(handle.value, 0),
                                          (ByteValue, value(b"123456"))])[0], 12)
                self.assertEqual(path.read_bytes(), b"12cdef")
                flag("fail_read", 1)
                self.assertEqual(call(3, arguments(handle.value, 0, 6), ByteValue())[0], 12)
                flag("fail_read", 0)
                self.assertEqual(call(3, arguments(handle.value, 5, 2), ByteValue())[0], 16)
                _, buffer = call(10, arguments(6))
                self.assertEqual(call(14, arguments(buffer.value, 0, 6, 90))[0], 0)
                flag("fail_read_after", 2)
                self.assertEqual(call(18, arguments(handle.value, 0, buffer.value, 0, 6))[0], 12)
                self.assertEqual([call(12, arguments(buffer.value, i))[1].value for i in range(3)],
                                 list(b"12Z"))
                self.assertEqual(call(14, arguments(buffer.value, 0, 6, 81))[0], 0)
                flag("fail_write_after", 2)
                self.assertEqual(call(19, arguments(handle.value, 0, buffer.value, 0, 6))[0], 12)
                self.assertEqual(path.read_bytes(), b"QQcdef")
                flag("fail_sync", 1)
                self.assertEqual(call(7, arguments(handle.value))[0], 12)
                flag("fail_sync", 0)
                self.assertEqual(call(7, arguments(handle.value))[0], 0)
            finally:
                library.gubid_positioned_file_cleanup()


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class PositionedFileIntegrationTests(unittest.TestCase):
    def test_locked_publication_from_gubid_static_and_shared(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database, temporary, published = root / "database", root / "temp", root / "journal"
            database.write_bytes(b"database")
            graph = GraphBuilder(root / "publication.sqlite")
            path = graph.new(NodeKind.TEXT_CONSTANT, str(temporary))
            db_path = graph.new(NodeKind.TEXT_CONSTANT, str(database))
            mode = graph.new(NodeKind.INTEGER_CONSTANT, 1)
            opened = graph.call(1, [path, mode], library_id=6)
            db_opened = graph.call(1, [db_path, mode], library_id=6)
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            db_variable, db_declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            lock_ref, publish_ref = graph.new(NodeKind.VARIABLE_VALUE), graph.new(NodeKind.VARIABLE_VALUE)
            db_lock_ref, db_publish_ref = graph.new(NodeKind.VARIABLE_VALUE), graph.new(NodeKind.VARIABLE_VALUE)
            exclusive = graph.new(NodeKind.INTEGER_CONSTANT, 2)
            lock = graph.call(8, [lock_ref, exclusive], library_id=6)
            db_lock = graph.call(8, [db_lock_ref, exclusive], library_id=6)
            folder = graph.new(NodeKind.TEXT_CONSTANT, str(root))
            db_name = graph.new(NodeKind.TEXT_CONSTANT, database.name)
            source = graph.new(NodeKind.TEXT_CONSTANT, temporary.name)
            destination = graph.new(NodeKind.TEXT_CONSTANT, published.name)
            publication = graph.call(22, [db_publish_ref, publish_ref, folder, db_name, source, destination],
                                     library_id=6)
            graph.entry(publication)
            base = RESERVED_NODE_ID_MAX + 1
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE edges SET position = 4 WHERE source_id = ? AND target_id = ?",
                                   (base + 5, base + 11))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                     (declaration, opened, 1, 1), (lock_ref, variable, 2, 0), (publish_ref, variable, 2, 0),
                     (db_variable, BUILTINS["int64_type"], 2, 0), (db_declaration, db_variable, 1, 0),
                     (db_declaration, db_opened, 1, 1), (db_lock_ref, db_variable, 2, 0),
                     (db_publish_ref, db_variable, 2, 0), (base + 5, declaration, 1, 0),
                     (base + 5, db_declaration, 1, 1), (base + 5, lock, 1, 2), (base + 5, db_lock, 1, 3)],
                )
            for linkage in ("static", "shared"):
                with self.subTest(linkage=linkage):
                    temporary.write_bytes(b"journal")
                    _, executable = build(graph.path, linkage, cc=CC, ar=AR,
                                          output_root=root / "build", linkage=linkage)
                    result = subprocess.run([str(executable)], capture_output=True, text=True)
                    if os.name == "nt":
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(temporary.read_bytes(), b"journal")
                        self.assertFalse(published.exists())
                        temporary.unlink()
                    else:
                        self.assertEqual((result.returncode, result.stdout), (0, "0\n"), result.stderr)
                        self.assertFalse(temporary.exists())
                        self.assertEqual(published.read_bytes(), b"journal")
                        published.unlink()
            if MINGW and MINGW_AR and os.name != "nt":
                _, executable = build(graph.path, "windows", cc=MINGW, ar=MINGW_AR,
                                      output_root=root / "build", windows=True, linkage="shared")
                self.assertEqual(executable.read_bytes()[:2], b"MZ")

    def test_byte_buffer_from_gubid_static_and_shared(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph = GraphBuilder(root / "buffer.sqlite")
            length = graph.new(NodeKind.INTEGER_CONSTANT, 1)
            allocate = graph.call(10, [length], library_id=6)
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            write_ref, read_ref = graph.new(NodeKind.VARIABLE_VALUE), graph.new(NodeKind.VARIABLE_VALUE)
            index = graph.new(NodeKind.INTEGER_CONSTANT, 0)
            number = graph.new(NodeKind.INTEGER_CONSTANT, 42)
            write = graph.call(13, [write_ref, index, number], library_id=6)
            read = graph.call(12, [read_ref, index], library_id=6)
            graph.entry(read)
            base = RESERVED_NODE_ID_MAX + 1
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                                   (base + 5, base + 11))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                     (declaration, allocate, 1, 1), (write_ref, variable, 2, 0),
                     (read_ref, variable, 2, 0), (base + 5, declaration, 1, 0),
                     (base + 5, write, 1, 1)],
                )
            for linkage in ("static", "shared"):
                with self.subTest(linkage=linkage):
                    _, executable = build(graph.path, linkage, cc=CC, ar=AR,
                                          output_root=root / "build", linkage=linkage)
                    result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                    self.assertEqual(result.stdout, "42\n")

    def test_file_handle_program_static_shared_and_windows_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "data"
            graph = GraphBuilder(root / "program.sqlite")
            path = graph.new(NodeKind.TEXT_CONSTANT, str(destination))
            mode = graph.new(NodeKind.INTEGER_CONSTANT, 2)
            opened = graph.call(1, [path, mode], library_id=6)
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            handle = graph.new(NodeKind.VARIABLE_VALUE)
            result = graph.call(5, [handle], library_id=6)
            lock_handle, write_handle, sync_handle, unlock_handle = [
                graph.new(NodeKind.VARIABLE_VALUE) for _ in range(4)
            ]
            exclusive = graph.new(NodeKind.INTEGER_CONSTANT, 2)
            offset = graph.new(NodeKind.INTEGER_CONSTANT, 2)
            encoded = graph.new(NodeKind.TEXT_CONSTANT, "0102ff")
            data = graph.call(1, [encoded], library_id=3)
            lock = graph.call(8, [lock_handle, exclusive], library_id=6)
            write = graph.call(4, [write_handle, offset, data], library_id=6)
            sync = graph.call(7, [sync_handle], library_id=6)
            unlock = graph.call(9, [unlock_handle], library_id=6)
            graph.entry(result)
            base = RESERVED_NODE_ID_MAX + 1
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE edges SET position = 5 WHERE source_id = ? AND target_id = ?",
                                   (base + 5, base + 11))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                     (declaration, opened, 1, 1), (handle, variable, 2, 0),
                     *((ref, variable, 2, 0) for ref in
                       (lock_handle, write_handle, sync_handle, unlock_handle)),
                     (base + 5, declaration, 1, 0), (base + 5, lock, 1, 1),
                     (base + 5, write, 1, 2), (base + 5, sync, 1, 3),
                     (base + 5, unlock, 1, 4)],
                )
            for linkage in ("static", "shared"):
                with self.subTest(linkage=linkage):
                    _, executable = build(graph.path, linkage, cc=CC, ar=AR,
                                          output_root=root / "build", linkage=linkage)
                    run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                    self.assertEqual(run.stdout, "5\n")
                    self.assertEqual(destination.read_bytes(), b"\x00\x00\x01\x02\xff")
                    destination.unlink()
            if MINGW and MINGW_AR:
                _, executable = build(graph.path, "windows", cc=MINGW, ar=MINGW_AR,
                                      output_root=root / "build", windows=True, linkage="shared")
                self.assertEqual(executable.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
