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
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from test_bytes import ByteValue, GraphBuilder, contents, value


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and os.name != "nt", "POSIX C compiler required")
class PositionedFileRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/positioned-file.c"
        binary = Path(cls.temp.name) / "positioned.so"
        shared = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([CC, "-std=c99", shared, "-fPIC", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        cls.library = ctypes.CDLL(str(binary))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def tearDown(self):
        self.library.gubid_positioned_file_cleanup()

    def call(self, operation, parameters, result=None):
        result = ctypes.c_int64() if result is None else result
        function = getattr(self.library, f"gubid_lib_6_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_positioned_io_sync_and_stale_handle(self):
        with tempfile.TemporaryDirectory() as directory:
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
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            target = value(os.fsencode(path))
            _, handle = self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])
            self.assertEqual(self.call(8, [(ctypes.c_int64, handle.value),
                                           (ctypes.c_int64, 2)])[0], 0)
            probe = ("import fcntl,sys; f=open(sys.argv[1], 'rb'); "
                     "fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)")
            blocked = subprocess.run([sys.executable, "-c", probe, str(path)], capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(self.call(9, [(ctypes.c_int64, handle.value)])[0], 0)
            available = subprocess.run([sys.executable, "-c", probe, str(path)], capture_output=True)
            self.assertEqual(available.returncode, 0, available.stderr)

    def test_shared_locks_and_close_release(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lock"
            target = value(os.fsencode(path))
            _, first = self.call(1, [(ByteValue, target), (ctypes.c_int64, 2)])
            _, second = self.call(1, [(ByteValue, target), (ctypes.c_int64, 1)])
            _, third = self.call(1, [(ByteValue, target), (ctypes.c_int64, 1)])
            for handle in (first.value, second.value):
                self.assertEqual(self.call(8, [(ctypes.c_int64, handle),
                                               (ctypes.c_int64, 1)])[0], 0)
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


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class PositionedFileIntegrationTests(unittest.TestCase):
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
            with sqlite3.connect(graph.path) as connection:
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
