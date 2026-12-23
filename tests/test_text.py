import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.spec import NodeKind
from gubid.stdlib import import_source
from scripts.generate_text import build as generate
from tests.test_bytes import AR, CC, MINGW, MINGW_AR, ByteValue, GraphBuilder, contents, value


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class TextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        import_source(59, cls.root / "text.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.root / "text.sqlite", f"text-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            cls.manifests[linkage] = manifest
            if linkage == "shared":
                dependencies = []
                for dependency in json.loads(manifest.read_text(encoding="utf-8"))["dependencies"]:
                    path = (manifest.parent / dependency).resolve()
                    document = json.loads(path.read_text(encoding="utf-8"))
                    source = (path.parent / document["archive"]).resolve()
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
        self.runtimes[3].gubid_bytes_cleanup()

    def call(self, operation, parameters, result):
        function = getattr(self.library, f"gubid_lib_59_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [kind for kind, _ in parameters] + [ctypes.POINTER(type(result))]
        code = function(*(item for _, item in parameters), ctypes.byref(result))
        return code, result

    def test_generated_document_and_exports(self):
        document = json.loads((ROOT / "gubid/data/stdlib/text.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        manifest = json.loads(self.manifests["shared"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["exports"], list(range(1, 13)))

    def test_scalar_count_index_and_slice(self):
        randomizer = random.Random(1901)
        alphabet = "\0aé€🦊e\u0301\ud7ff\ue000\U0010ffff"
        strings = ["", "aé€🦊\0", "e\u0301", alphabet]
        strings.extend("".join(randomizer.choice(alphabet) for _ in range(randomizer.randrange(12)))
                       for _ in range(40))
        for text in strings:
            with self.subTest(text=text):
                source = value(text.encode("utf-8"))
                arg = [(ByteValue, source)]
                code, result = self.call(1, arg, ctypes.c_int64())
                self.assertEqual((code, result.value), (0, len(text)))
                code, result = self.call(2, arg, ctypes.c_int64())
                self.assertEqual((code, result.value), (0, len(text.encode("utf-8"))))
                for index, character in enumerate(text):
                    code, result = self.call(3, arg + [(ctypes.c_int64, index)], ctypes.c_int64())
                    self.assertEqual((code, result.value), (0, ord(character)))
                for start in range(len(text) + 1):
                    for end in (start, len(text)):
                        code, result = self.call(
                            4, arg + [(ctypes.c_int64, start), (ctypes.c_int64, end - start)],
                            ByteValue())
                        self.assertEqual((code, contents(result)), (0, text[start:end].encode("utf-8")))
                for index in (-1, len(text), (1 << 63) - 1):
                    self.assertEqual(self.call(3, arg + [(ctypes.c_int64, index)], ctypes.c_int64())[0], 16)
                for start, count in ((-1, 0), (0, -1), (len(text) + 1, 0),
                                     (len(text), 1), (1, (1 << 63) - 1)):
                    self.assertEqual(self.call(4, arg + [(ctypes.c_int64, start),
                                                        (ctypes.c_int64, count)], ByteValue())[0], 16)

    def test_concat_equality_and_scalar_order(self):
        strings = ("", "\0", "a", "é", "e\u0301", "€", "🦊", "\U0010ffff")
        for left in strings:
            for right in strings:
                with self.subTest(left=left, right=right):
                    first, second = value(left.encode()), value(right.encode())
                    args = [(ByteValue, first), (ByteValue, second)]
                    code, result = self.call(5, args, ByteValue())
                    self.assertEqual((code, contents(result)), (0, (left + right).encode()))
                    code, result = self.call(6, args, ctypes.c_int64())
                    self.assertEqual((code, result.value), (0, int(left == right)))
                    code, result = self.call(7, args, ctypes.c_int64())
                    self.assertEqual((code, result.value), (0, (left > right) - (left < right)))

    def test_slice_borrows_and_concat_owns_storage_until_cleanup(self):
        source, suffix = value(b"abc"), value(b"d")
        code, part = self.call(4, [(ByteValue, source), (ctypes.c_int64, 1),
                                  (ctypes.c_int64, 1)], ByteValue())
        self.assertEqual(code, 0)
        code, combined = self.call(5, [(ByteValue, source), (ByteValue, suffix)], ByteValue())
        self.assertEqual(code, 0)
        source._storage[1] = ord("x")
        self.assertEqual(contents(part), b"x")
        self.assertEqual(contents(combined), b"abcd")

    def test_search_and_boundaries_use_scalar_indices(self):
        strings = ("", "\0", "a", "é", "e\u0301", "€", "🦊", "aé🦊aé\0", "\U0010ffff")
        for text in strings:
            for needle in strings:
                source, search = value(text.encode()), value(needle.encode())
                args = [(ByteValue, source), (ByteValue, search)]
                with self.subTest(text=text, needle=needle):
                    for operation, expected in ((8, text.startswith(needle)), (9, text.endswith(needle)),
                                                (10, needle in text), (11, text.find(needle))):
                        code, result = self.call(operation, args, ctypes.c_int64())
                        self.assertEqual((code, result.value), (0, int(expected)))
                    for start in range(len(text) + 1):
                        code, result = self.call(12, args + [(ctypes.c_int64, start)], ctypes.c_int64())
                        self.assertEqual((code, result.value), (0, text.find(needle, start)))
                    for start in (-1, len(text) + 1, (1 << 63) - 1):
                        self.assertEqual(self.call(12, args + [(ctypes.c_int64, start)],
                                                   ctypes.c_int64())[0], 16)

        randomizer = random.Random(1902)
        alphabet = "aaé🦊\0\u0301"
        for _ in range(150):
            text = "".join(randomizer.choice(alphabet) for _ in range(randomizer.randrange(25)))
            start = randomizer.randrange(len(text) + 1)
            begin = randomizer.randrange(len(text) + 1)
            end = randomizer.randrange(begin, len(text) + 1)
            needle = text[begin:end] if randomizer.randrange(2) else "é🦊a"
            args = [(ByteValue, value(text.encode())), (ByteValue, value(needle.encode())),
                    (ctypes.c_int64, start)]
            code, result = self.call(12, args, ctypes.c_int64())
            self.assertEqual((code, result.value), (0, text.find(needle, start)), (text, needle, start))

    def test_rejects_malformed_utf8_at_abi_boundary(self):
        valid = value(b"ok")
        invalid = (b"\x80", b"\xc0\x80", b"\xc2", b"\xc2A", b"\xe0\x80\x80",
                   b"\xed\xa0\x80", b"\xe2\x82", b"\xf0\x80\x80\x80",
                   b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"a\xff")
        for data in invalid:
            bad = value(data)
            for operation, arguments, result in (
                (1, [(ByteValue, bad)], ctypes.c_int64()),
                (2, [(ByteValue, bad)], ctypes.c_int64()),
                (3, [(ByteValue, bad), (ctypes.c_int64, 0)], ctypes.c_int64()),
                (4, [(ByteValue, bad), (ctypes.c_int64, 0), (ctypes.c_int64, 0)], ByteValue()),
                *((op, [(ByteValue, x), (ByteValue, y)], result_type())
                  for op, result_type in ((5, ByteValue), (6, ctypes.c_int64), (7, ctypes.c_int64),
                                          (8, ctypes.c_int64), (9, ctypes.c_int64),
                                          (10, ctypes.c_int64), (11, ctypes.c_int64))
                  for x, y in ((bad, valid), (valid, bad))),
                *((12, [(ByteValue, x), (ByteValue, y), (ctypes.c_int64, 0)], ctypes.c_int64())
                  for x, y in ((bad, valid), (valid, bad))),
            ):
                with self.subTest(data=data, operation=operation, arguments=arguments):
                    self.assertEqual(self.call(operation, arguments, result)[0], 9)

    def test_gubid_consumer_with_static_and_shared_dependencies(self):
        for linkage, manifest in self.manifests.items():
            path = self.root / f"consumer-{linkage}.sqlite"
            graph = GraphBuilder(path)
            text = graph.new(NodeKind.TEXT_CONSTANT, "é🦊")
            graph.entry(graph.call(1, [text], library_id=59, manifest=manifest))
            _, executable = build(path, f"consumer-{linkage}", cc=CC, ar=AR,
                                  output_root=self.root / "build", libraries=[manifest], linkage=linkage)
            result = subprocess.run([str(executable)], capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode, result.stdout.strip()), (0, "2"), result.stderr)
            path = self.root / f"search-consumer-{linkage}.sqlite"
            graph = GraphBuilder(path)
            source = graph.new(NodeKind.TEXT_CONSTANT, "é🦊é🦊")
            needle = graph.new(NodeKind.TEXT_CONSTANT, "🦊")
            start = graph.new(NodeKind.INTEGER_CONSTANT, 2)
            graph.entry(graph.call(12, [source, needle, start], library_id=59, manifest=manifest))
            _, executable = build(path, f"search-consumer-{linkage}", cc=CC, ar=AR,
                                  output_root=self.root / "build", libraries=[manifest], linkage=linkage)
            result = subprocess.run([str(executable)], capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode, result.stdout.strip()), (0, "3"), result.stderr)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        for linkage in ("static", "shared"):
            _, _, artifact, _ = build_library(
                self.root / "text.sqlite", f"text-windows-{linkage}", cc=MINGW, ar=MINGW_AR,
                output_root=self.root / "windows-build", linkage=linkage)
            self.assertTrue(artifact.exists())
