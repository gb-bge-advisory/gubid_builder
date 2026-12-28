from contextlib import closing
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
from test_bytes import GraphBuilder


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and os.name != "nt", "POSIX C compiler required")
class NumericRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/numeric-buffer.c"
        binary = Path(cls.temp.name) / "numeric.so"
        shared = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([CC, "-std=c99", shared, "-fPIC", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        cls.library = ctypes.CDLL(str(binary))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def tearDown(self):
        self.library.gubid_numeric_buffer_cleanup()

    def call(self, operation, *arguments):
        function = getattr(self.library, f"gubid_lib_5_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        result = ctypes.c_int64(-999)
        error = function(*arguments, ctypes.byref(result))
        return error, result.value

    def test_lifetime_bounds_and_resize(self):
        self.assertEqual(self.call(1, -1)[0], 18)
        _, handle = self.call(1, 2)
        self.assertEqual(self.call(2, handle), (0, 2))
        self.assertEqual(self.call(3, handle, 0), (0, 0))
        self.assertEqual(self.call(4, handle, 1, -(2**63)), (0, 0))
        self.assertEqual(self.call(3, handle, 1), (0, -(2**63)))
        for index in (-1, 2, 2**63 - 1):
            self.assertEqual(self.call(3, handle, index)[0], 16)
        self.assertEqual(self.call(8, handle, 4), (0, 0))
        self.assertEqual(self.call(3, handle, 1), (0, -(2**63)))
        self.assertEqual(self.call(3, handle, 3), (0, 0))
        self.assertEqual(self.call(8, handle, 0), (0, 0))
        self.assertEqual(self.call(3, handle, 0)[0], 16)
        self.assertEqual(self.call(7, handle), (0, 0))
        self.assertEqual(self.call(7, handle)[0], 16)
        self.assertEqual(self.call(2, handle)[0], 16)
        _, new_handle = self.call(1, 0)
        self.assertNotEqual(handle, new_handle)
        self.assertEqual(self.call(3, handle, 0)[0], 16)

    def test_many_handles_survive_table_growth_and_stay_stale_after_release(self):
        handles = [self.call(1, 1)[1] for _ in range(1000)]
        for index, handle in enumerate(handles):
            self.assertEqual(self.call(4, handle, 0, index), (0, 0))
        for handle in handles[::3]:
            self.assertEqual(self.call(7, handle), (0, 0))
        replacement = self.call(1, 1)[1]
        self.assertNotIn(replacement, handles)
        for index, handle in enumerate(handles):
            expected = (16, -999) if index % 3 == 0 else (0, index)
            self.assertEqual(self.call(3, handle, 0), expected)

    def test_fill_and_overlap_copy_are_bounds_checked(self):
        _, handle = self.call(1, 4)
        for index, value in enumerate((1, 2, 3, 4)):
            self.assertEqual(self.call(4, handle, index, value)[0], 0)
        self.assertEqual(self.call(6, handle, 0, handle, 1, 3)[0], 0)
        self.assertEqual([self.call(3, handle, i)[1] for i in range(4)], [1, 1, 2, 3])
        self.assertEqual(self.call(5, handle, 1, 2, 9)[0], 0)
        self.assertEqual([self.call(3, handle, i)[1] for i in range(4)], [1, 9, 9, 3])
        for start, count in ((-1, 0), (4, 1), (0, -1), (2**63 - 1, 1)):
            self.assertEqual(self.call(5, handle, start, count, 8)[0], 16)
        self.assertEqual(self.call(6, handle, 0, handle, 4, 1)[0], 16)
        self.assertEqual(self.call(5, handle, 4, 0, 8)[0], 0)
        self.assertEqual([self.call(3, handle, i)[1] for i in range(4)], [1, 9, 9, 3])


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class NumericIntegrationTests(unittest.TestCase):
    def test_scoped_cleanup_releases_buffer_before_later_use(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph = GraphBuilder(root / "program.sqlite")
            size = graph.new(NodeKind.INTEGER_CONSTANT, 1)
            allocate = graph.call(1, [size], library_id=5)
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            cleanup_ref = graph.new(NodeKind.VARIABLE_VALUE)
            read_ref = graph.new(NodeKind.VARIABLE_VALUE)
            free = graph.call(7, [cleanup_ref], library_id=5)
            length = graph.call(2, [read_ref], library_id=5)
            graph.entry(length)
            body, final = graph.new(NodeKind.BLOCK), graph.new(NodeKind.BLOCK)
            scope, args = graph.new(NodeKind.FUNCTION_CALL), graph.new(NodeKind.ARGUMENT_LIST)
            body_arg, final_arg = graph.new(NodeKind.ARGUMENT), graph.new(NodeKind.ARGUMENT)
            base = RESERVED_NODE_ID_MAX + 1
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.executemany("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)", [
                    (BUILTINS["scoped_cleanup"], NodeKind.BUILTIN_FUNCTION),
                    (BUILTINS["scoped_body_argument"], NodeKind.ARGUMENT_DEFINITION),
                    (BUILTINS["scoped_finally_argument"], NodeKind.ARGUMENT_DEFINITION),
                ])
                connection.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                                   (base + 5, base + 11))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                     (declaration, allocate, 1, 1), (cleanup_ref, variable, 2, 0),
                     (read_ref, variable, 2, 0), (base + 5, declaration, 1, 0),
                     (base + 5, scope, 1, 1), (scope, BUILTINS["scoped_cleanup"], 2, 0),
                     (scope, args, 1, 1), (args, body_arg, 1, 0), (args, final_arg, 1, 1),
                     (body_arg, BUILTINS["scoped_body_argument"], 2, 0), (body_arg, body, 1, 1),
                     (final_arg, BUILTINS["scoped_finally_argument"], 2, 0), (final_arg, final, 1, 1),
                     (final, free, 1, 0)],
                )
            _, executable = build(graph.path, "cleanup-buffer", cc=CC, ar=AR,
                                  output_root=root / "build")
            result = subprocess.run([str(executable)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exception 16", result.stderr)

    def test_local_handle_mutation_and_use_after_free(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph = GraphBuilder(root / "program.sqlite")
            length = graph.new(NodeKind.INTEGER_CONSTANT, 3)
            allocate = graph.call(1, [length], library_id=5)
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            reference = graph.new(NodeKind.VARIABLE_VALUE)
            index = graph.new(NodeKind.INTEGER_CONSTANT, 1)
            answer = graph.new(NodeKind.INTEGER_CONSTANT, 42)
            write = graph.call(4, [reference, index, answer], library_id=5)
            read_reference = graph.new(NodeKind.VARIABLE_VALUE)
            read = graph.call(3, [read_reference, index], library_id=5)
            graph.entry(read)
            base = RESERVED_NODE_ID_MAX + 1
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE edges SET position = 3 WHERE source_id = ? AND target_id = ?",
                                   (base + 5, base + 11))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                     (declaration, allocate, 1, 1), (reference, variable, 2, 0),
                     (read_reference, variable, 2, 0), (base + 5, declaration, 1, 0),
                     (base + 5, write, 1, 1)],
                )
            for linkage in ("static", "shared"):
                with self.subTest(linkage=linkage):
                    _, executable = build(graph.path, linkage, cc=CC, ar=AR,
                                          output_root=root / "build", linkage=linkage)
                    result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                    self.assertEqual(result.stdout, "42\n")
            free_ref = graph.new(NodeKind.VARIABLE_VALUE)
            free = graph.call(7, [free_ref], library_id=5)
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(free_ref, variable, 2, 0), (base + 5, free, 1, 2)],
                )
            _, executable = build(graph.path, "freed", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(executable)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exception 16", result.stderr)


if __name__ == "__main__":
    unittest.main()
