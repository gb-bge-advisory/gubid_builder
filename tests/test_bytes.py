from contextlib import closing
import ctypes
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from gubid.build import build
from gubid.compiler import compile_c
from gubid.example import create_example, create_io_example
from gubid.library import bind_function
from gubid.spec import NodeKind, RESERVED_NODE_ID_MAX


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


class ByteValue(ctypes.Structure):
    _fields_ = [("data", ctypes.POINTER(ctypes.c_ubyte)), ("length", ctypes.c_size_t)]


def value(data):
    storage = (ctypes.c_ubyte * max(1, len(data)))()
    storage[:len(data)] = data
    result = ByteValue(storage, len(data))
    result._storage = storage
    return result


def contents(item):
    return ctypes.string_at(item.data, item.length)


@unittest.skipUnless(CC and os.name != "nt", "POSIX C compiler required for shared-library tests")
class ByteRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/bytes.c"
        binary = Path(cls.temp.name) / "bytes.so"
        shared = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([CC, "-std=c99", shared, "-fPIC", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        cls.library = ctypes.CDLL(str(binary))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def tearDown(self):
        self.library.gubid_bytes_cleanup()

    def call(self, external_id, parameters, result):
        function = getattr(self.library, f"gubid_lib_3_fn_{external_id}")
        function.restype = ctypes.c_int64
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_hex_and_utf8_round_trips_and_invalid_inputs(self):
        for data in (b"", b"\x00\xff\x80", "é🌍\0".encode()):
            text = value(data.hex().upper().encode())
            error, raw = self.call(1, [(ByteValue, text)], ByteValue())
            self.assertEqual(error, 0)
            self.assertEqual(contents(raw), data)
            error, encoded = self.call(2, [(ByteValue, raw)], ByteValue())
            self.assertEqual((error, contents(encoded)), (0, data.hex().encode()))
        for invalid in (b"0", b"xx", b" 1", b"\xc3\xa9"):
            self.assertEqual(self.call(1, [(ByteValue, value(invalid))], ByteValue())[0], 17)
        self.assertEqual(self.call(11, [(ByteValue, value(b"\xff"))], ByteValue())[0], 9)
        text = value("é\0🌍".encode())
        _, raw = self.call(10, [(ByteValue, text)], ByteValue())
        self.assertEqual(contents(self.call(11, [(ByteValue, raw)], ByteValue())[1]),
                         "é\0🌍".encode())

    def test_slice_update_and_comparison(self):
        original = value(b"\x00\x80\xff")
        _, part = self.call(5, [(ByteValue, original), (ctypes.c_int64, 1),
                                (ctypes.c_int64, 2)], ByteValue())
        self.assertEqual(contents(part), b"\x80\xff")
        _, modified = self.call(7, [(ByteValue, original), (ctypes.c_int64, 1),
                                   (ctypes.c_int64, 7)], ByteValue())
        self.assertEqual(contents(modified), b"\x00\x07\xff")
        self.assertEqual(contents(original), b"\x00\x80\xff")
        self.assertEqual(self.call(4, [(ByteValue, original), (ctypes.c_int64, -1)],
                                   ctypes.c_int64())[0], 16)
        self.assertEqual(self.call(4, [(ByteValue, original), (ctypes.c_int64, 2)],
                                   ctypes.c_int64())[1].value, 255)
        self.assertEqual(self.call(3, [(ByteValue, original)], ctypes.c_int64())[1].value, 3)
        self.assertEqual(self.call(7, [(ByteValue, original), (ctypes.c_int64, 0),
                                       (ctypes.c_int64, 256)], ByteValue())[0], 18)
        self.assertEqual(self.call(5, [(ByteValue, original), (ctypes.c_int64, 3),
                                       (ctypes.c_int64, 1)], ByteValue())[0], 16)
        self.assertEqual(self.call(8, [(ByteValue, original), (ByteValue, original)],
                                   ctypes.c_int64())[1].value, 1)
        self.assertEqual(self.call(9, [(ByteValue, original), (ByteValue, modified)],
                                   ctypes.c_int64())[1].value, 1)
        _, combined = self.call(6, [(ByteValue, part), (ByteValue, modified)], ByteValue())
        self.assertEqual(contents(combined), b"\x80\xff\x00\x07\xff")

    def test_integer_encodings_and_boundaries(self):
        cases = [
            (18, 12, 0xffff, b"\xff\xff"), (19, 13, 0x1234, b"\x12\x34"),
            (20, 14, 0xffffffff, b"\xff" * 4), (21, 15, 0x12345678, b"\x12\x34\x56\x78"),
            (22, 16, -(2**63), b"\0" * 7 + b"\x80"),
            (23, 17, -1, b"\xff" * 8),
            (27, 25, -(2**31), b"\0\0\0\x80"),
            (28, 26, 2**31 - 1, b"\x7f\xff\xff\xff"),
        ]
        for encoder, decoder, number, expected in cases:
            with self.subTest(encoder=encoder, number=number):
                error, encoded = self.call(encoder, [(ctypes.c_int64, number)], ByteValue())
                self.assertEqual((error, contents(encoded)), (0, expected))
                error, decoded = self.call(decoder, [(ByteValue, encoded), (ctypes.c_int64, 0)],
                                           ctypes.c_int64())
                self.assertEqual((error, decoded.value), (0, number))
                self.assertEqual(self.call(decoder, [(ByteValue, encoded), (ctypes.c_int64, 1)],
                                           ctypes.c_int64())[0], 16)
        for encoder, number in ((18, -1), (18, 65536), (20, 2**32), (27, 2**31), (24, 256)):
            self.assertEqual(self.call(encoder, [(ctypes.c_int64, number)], ByteValue())[0], 18)
        error, repeated = self.call(29, [(ctypes.c_int64, 255), (ctypes.c_int64, 4)], ByteValue())
        self.assertEqual((error, contents(repeated)), (0, b"\xff" * 4))
        self.assertEqual(self.call(29, [(ctypes.c_int64, 0), (ctypes.c_int64, -1)],
                                   ByteValue())[0], 18)

    def test_varints_are_canonical_and_round_trip_signed_extremes(self):
        for encoder, decoder, numbers in (
            (30, 31, [0, 1, 127, 128, 16384, 2**63 - 1]),
            (32, 33, [-(2**63), -16385, -1, 0, 1, 16384, 2**63 - 1]),
        ):
            for number in numbers:
                with self.subTest(encoder=encoder, number=number):
                    error, encoded = self.call(encoder, [(ctypes.c_int64, number)], ByteValue())
                    self.assertEqual(error, 0)
                    padded = value(b"\xaa" + contents(encoded))
                    error, decoded = self.call(decoder, [(ByteValue, padded), (ctypes.c_int64, 1)],
                                               ctypes.c_int64())
                    self.assertEqual((error, decoded.value), (0, number))
                    error, length = self.call(34, [(ByteValue, padded), (ctypes.c_int64, 1)],
                                              ctypes.c_int64())
                    self.assertEqual((error, length.value), (0, encoded.length))
        for invalid, code in ((b"\x80", 16), (b"\x80\x00", 17),
                              (b"\xff" * 9 + b"\x02", 17), (b"\xff" * 10, 17)):
            self.assertEqual(self.call(33, [(ByteValue, value(invalid)), (ctypes.c_int64, 0)],
                                       ctypes.c_int64())[0], code)
        self.assertEqual(self.call(31, [(ByteValue, value(b"\xff" * 9 + b"\x01")),
                                        (ctypes.c_int64, 0)], ctypes.c_int64())[0], 18)
        self.assertEqual(self.call(30, [(ctypes.c_int64, -1)], ByteValue())[0], 18)


@unittest.skipUnless(CC and os.name != "nt", "POSIX C compiler required for shared-library tests")
class BinaryFileRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        source = Path(__file__).resolve().parents[1] / "gubid/data/stdlib/binary-file.c"
        binary = Path(cls.temp.name) / "binary-file.so"
        shared = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([CC, "-std=c99", shared, "-fPIC", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        cls.library = ctypes.CDLL(str(binary))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def tearDown(self):
        self.library.gubid_binary_file_cleanup()

    def call(self, external_id, parameters, result):
        function = getattr(self.library, f"gubid_lib_4_fn_{external_id}")
        function.restype = ctypes.c_int64
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_empty_files_exact_ranges_and_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binary"
            target = value(os.fsencode(path))
            self.assertEqual(self.call(2, [(ByteValue, target), (ByteValue, value(b""))],
                                       ctypes.c_int64())[0], 0)
            self.assertEqual(contents(self.call(1, [(ByteValue, target)], ByteValue())[1]), b"")
            self.assertEqual(self.call(5, [(ByteValue, target)], ctypes.c_int64())[1].value, 0)
            self.assertEqual(self.call(2, [(ByteValue, target), (ByteValue, value(b"x"))],
                                       ctypes.c_int64())[0], 11)
            self.assertEqual(self.call(3, [(ByteValue, target), (ByteValue, value(b"\0\xff\xfe"))],
                                       ctypes.c_int64())[0], 0)
            self.assertEqual(path.read_bytes(), b"\0\xff\xfe")
            for offset, length, expected in ((0, 3, b"\0\xff\xfe"), (1, 1, b"\xff"),
                                             (3, 0, b"")):
                error, result = self.call(4, [(ByteValue, target), (ctypes.c_int64, offset),
                                              (ctypes.c_int64, length)], ByteValue())
                self.assertEqual((error, contents(result)), (0, expected))
            for offset, length in ((-1, 1), (0, -1), (3, 1), (4, 0), (2**63 - 1, 1)):
                error, _ = self.call(4, [(ByteValue, target), (ctypes.c_int64, offset),
                                         (ctypes.c_int64, length)], ByteValue())
                self.assertEqual(error, 16)
            self.assertEqual(self.call(1, [(ByteValue, value(os.fsencode(path) + b"-missing"))],
                                       ByteValue())[0], 10)
            self.assertEqual(self.call(1, [(ByteValue, value(b"bad\0path"))], ByteValue())[0], 14)


class GraphBuilder:
    def __init__(self, path, initialize=True):
        self.path = path
        if initialize:
            create_example(path)

    def new(self, kind, value=None):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            node = connection.execute("SELECT MAX(id) + 1 FROM raw_nodes").fetchone()[0]
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (node, kind))
            if kind == NodeKind.INTEGER_CONSTANT:
                connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (node, value))
            if kind == NodeKind.TEXT_CONSTANT:
                connection.execute("INSERT INTO text_constants VALUES (?, ?)", (node, value))
            if kind == NodeKind.BYTES_CONSTANT:
                connection.execute("INSERT INTO bytes_constants VALUES (?, ?)", (node, value))
        return node

    def call(self, external_id, arguments, library_id=3, manifest=None):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            local = connection.execute("SELECT MAX(id) + 1 FROM raw_nodes").fetchone()[0]
        bind_function(self.path, local, library_id, external_id,
                      standard=manifest is None, manifest=manifest)
        with closing(sqlite3.connect(self.path)) as connection:
            prototype = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ?", (local,)
            ).fetchone()[0]
            arg_list = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 1", (prototype,)
            ).fetchone()[0]
            definitions = [row[0] for row in connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? ORDER BY position", (arg_list,)
            )]
        self_id, call_args = self.new(NodeKind.FUNCTION_CALL), self.new(NodeKind.ARGUMENT_LIST)
        arg_nodes = [self.new(NodeKind.ARGUMENT) for _ in arguments]
        with closing(sqlite3.connect(self.path)) as connection, connection:
            edges = [(self_id, local, 2, 0), (self_id, call_args, 1, 1)]
            for position, (arg, definition, expression) in enumerate(
                zip(arg_nodes, definitions, arguments)
            ):
                edges.extend([(call_args, arg, 1, position), (arg, definition, 2, 0),
                              (arg, expression, 1, 1)])
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)", edges
            )
        return self_id

    def entry(self, expression):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                               (expression, RESERVED_NODE_ID_MAX + 14))


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class ByteIntegrationTests(unittest.TestCase):
    def test_byte_literals_compile_and_preserve_arbitrary_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, (data, offset, expected) in enumerate((
                (b"", None, 0), (b"\x00\xff\x80\x00", 0, 0),
                (b"\x00\xff\x80\x00", 1, 255), (b"\x00\xff\x80\x00", 2, 128),
            )):
                graph = GraphBuilder(root / f"literal-{index}.sqlite")
                literal = graph.new(NodeKind.BYTES_CONSTANT, data)
                call = (graph.call(3, [literal]) if offset is None else
                        graph.call(4, [literal, graph.new(NodeKind.INTEGER_CONSTANT, offset)]))
                graph.entry(call)
                _, program = build(graph.path, f"literal-{index}", cc=CC, ar=AR, output_root=root / "build")
                result = subprocess.run([str(program)], capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout, f"{expected}\n")

    def test_byte_literals_require_registry_version_and_value(self):
        with tempfile.TemporaryDirectory() as directory:
            graph = GraphBuilder(Path(directory) / "literal.sqlite")
            literal = graph.new(NodeKind.BYTES_CONSTANT, b"")
            graph.entry(graph.call(3, [literal]))
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE metadata SET language_version = 7")
            with self.assertRaisesRegex(ValueError, "registry version 8"):
                compile_c(graph.path)
            with closing(sqlite3.connect(graph.path)) as connection, connection:
                connection.execute("UPDATE metadata SET language_version = 8")
                connection.execute("DELETE FROM bytes_constants WHERE node_id = ?", (literal,))
            with self.assertRaisesRegex(ValueError, "has no value"):
                compile_c(graph.path)

    def test_binary_example_command(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "example.sqlite"
            subprocess.run([sys.executable, "-m", "gubid", "example-binary", str(path),
                            "--hex", "deadbeef"], check=True, capture_output=True, text=True)
            _, program = build(path, "example", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(program)], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, f"{0xdeadbeef}\n")

    def test_build_and_run_byte_program(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph = GraphBuilder(root / "program.sqlite")
            text = graph.new(NodeKind.TEXT_CONSTANT, "12345678")
            raw = graph.call(1, [text])
            index = graph.new(NodeKind.INTEGER_CONSTANT, 0)
            graph.entry(graph.call(14, [raw, index]))
            _, program = build(graph.path, "bytes", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(program)], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, "2018915346\n")
            if MINGW and MINGW_AR:
                _, windows = build(graph.path, "bytes-windows", cc=MINGW, ar=MINGW_AR,
                                   windows=True, output_root=root / "build")
                data = windows.read_bytes()
                offset = struct.unpack_from("<I", data, 0x3c)[0]
                self.assertEqual(data[offset:offset + 4], b"PE\0\0")

    def test_old_file_bundle_interoperates_with_byte_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, target = root / "program.sqlite", root / "output"
            create_io_example(path, str(target), text="é\0🌍")
            writer = RESERVED_NODE_ID_MAX + 151
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.execute("UPDATE library_imports SET bundle_version = 2")
                call = connection.execute(
                    "SELECT source_id FROM edges WHERE target_id = ? AND kind = 2", (writer,)
                ).fetchone()[0]
                args = connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1", (call,)
                ).fetchone()[0]
                argument = connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND position = 1", (args,)
                ).fetchone()[0]
                text = connection.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1", (argument,)
                ).fetchone()[0]
            graph = GraphBuilder(path, initialize=False)
            raw = graph.call(10, [text])
            restored = graph.call(11, [raw])
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                   (restored, argument))
            _, program = build(path, "mixed", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(program)], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, "0\n")
            self.assertEqual(target.read_bytes(), "é\0🌍".encode())

    def test_invalid_hex_raises_typed_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph = GraphBuilder(root / "program.sqlite")
            raw = graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, "not-hex")])
            graph.entry(graph.call(3, [raw]))
            _, program = build(graph.path, "invalid", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(program)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exception 17", result.stderr)

    def test_binary_file_create_and_random_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "é-data.bin"
            graph = GraphBuilder(root / "create.sqlite")
            path = graph.new(NodeKind.TEXT_CONSTANT, str(target))
            raw = graph.call(1, [graph.new(NodeKind.TEXT_CONSTANT, "00ff12345678")])
            graph.entry(graph.call(2, [path, raw], library_id=4))
            _, program = build(graph.path, "create", cc=CC, ar=AR, output_root=root / "build")
            self.assertEqual(subprocess.run([str(program)], capture_output=True, text=True,
                                            check=True).stdout, "0\n")
            self.assertEqual(target.read_bytes(), bytes.fromhex("00ff12345678"))
            self.assertNotEqual(subprocess.run([str(program)], capture_output=True).returncode, 0)
            self.assertEqual(target.read_bytes(), bytes.fromhex("00ff12345678"))
            target.unlink()
            _, shared_program = build(graph.path, "create-shared", cc=CC, ar=AR,
                                      output_root=root / "build", linkage="shared")
            self.assertEqual(subprocess.run([str(shared_program)], capture_output=True, text=True,
                                            check=True).stdout, "0\n")
            self.assertEqual(target.read_bytes(), bytes.fromhex("00ff12345678"))
            reader = GraphBuilder(root / "read.sqlite")
            path = reader.new(NodeKind.TEXT_CONSTANT, str(target))
            offset = reader.new(NodeKind.INTEGER_CONSTANT, 2)
            length = reader.new(NodeKind.INTEGER_CONSTANT, 4)
            part = reader.call(4, [path, offset, length], library_id=4)
            index = reader.new(NodeKind.INTEGER_CONSTANT, 0)
            reader.entry(reader.call(15, [part, index]))
            _, program = build(reader.path, "read", cc=CC, ar=AR, output_root=root / "build")
            self.assertEqual(subprocess.run([str(program)], capture_output=True, text=True,
                                            check=True).stdout, f"{0x12345678}\n")
            if MINGW and MINGW_AR:
                _, windows = build(reader.path, "read-windows", cc=MINGW, ar=MINGW_AR,
                                   windows=True, output_root=root / "build")
                data = windows.read_bytes()
                self.assertEqual(data[struct.unpack_from("<I", data, 0x3c)[0]:][:4], b"PE\0\0")

    def test_binary_read_bounds_and_failed_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.write_bytes(b"\x00\xff\xfe")
            reader = GraphBuilder(root / "read.sqlite")
            path = reader.new(NodeKind.TEXT_CONSTANT, str(source))
            offset = reader.new(NodeKind.INTEGER_CONSTANT, 3)
            length = reader.new(NodeKind.INTEGER_CONSTANT, 1)
            part = reader.call(4, [path, offset, length], library_id=4)
            reader.entry(reader.call(3, [part]))
            _, program = build(reader.path, "read", cc=CC, ar=AR, output_root=root / "build")
            result = subprocess.run([str(program)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exception 16", result.stderr)
            destination = root / "directory"
            destination.mkdir()
            marker = destination / "unchanged"
            marker.write_bytes(b"old")
            writer = GraphBuilder(root / "write.sqlite")
            path = writer.new(NodeKind.TEXT_CONSTANT, str(destination))
            raw = writer.call(1, [writer.new(NodeKind.TEXT_CONSTANT, "ff00")])
            writer.entry(writer.call(3, [path, raw], library_id=4))
            _, program = build(writer.path, "replace", cc=CC, ar=AR, output_root=root / "build")
            self.assertNotEqual(subprocess.run([str(program)], capture_output=True).returncode, 0)
            self.assertEqual(marker.read_bytes(), b"old")
            self.assertEqual(list(root.glob("directory.gubid-*")), [])
