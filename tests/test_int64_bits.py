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
from gubid.helper import apply_batch
from gubid.interchange import import_json
from gubid.spec import BUILTINS, NodeKind
from gubid.stdlib import import_source
from scripts.generate_int64_bits import build as generate
from tests.test_bytes import GraphBuilder


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/int64-bits.json"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")
MASK = (1 << 64) - 1


def signed(value):
    value &= MASK
    return value if value < 2**63 else value - 2**64


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class Int64BitsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.database = cls.root / "bits.sqlite"
        import_json(cls.database, SOURCE.read_text())
        cls.artifacts, cls.manifests = {}, {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.database, f"bits-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            cls.artifacts[linkage], cls.manifests[linkage] = artifact, manifest
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str(cls.artifacts["shared"].parent))
        cls.library = ctypes.CDLL(str(cls.artifacts["shared"]))

    @classmethod
    def tearDownClass(cls):
        if os.name == "nt":
            import _ctypes
            _ctypes.FreeLibrary(cls.library._handle)
            cls.library._handle = 0
            cls.dll_directory.close()
        cls.temp.cleanup()

    def call(self, operation, *arguments):
        function = getattr(self.library, f"gubid_lib_63_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        result = ctypes.c_int64()
        error = function(*arguments, ctypes.byref(result))
        return error, result.value

    def test_source_and_static_link(self):
        self.assertEqual(json.loads(SOURCE.read_text()), generate())
        self.assertEqual(json.loads(self.manifests["shared"].read_text())["exports"], list(range(1, 10)))
        import_source(63, self.root / "imported-bits.sqlite")
        source, binary = self.root / "static-test.c", self.root / "static-test"
        source.write_text(
            "#include <stdint.h>\n"
            "extern int64_t gubid_lib_63_fn_1(int64_t, int64_t *);\n"
            "int main(void) { int64_t out = 0; "
            "return gubid_lib_63_fn_1(-1, &out) || out != 64; }\n",
            encoding="utf-8")
        subprocess.run([CC, str(source), str(self.artifacts["static"]), "-o", str(binary)],
                       capture_output=True, text=True, check=True)
        subprocess.run([str(binary)], capture_output=True, text=True, check=True)

    def test_counts_reverse_and_indexes_match_bit_patterns(self):
        rng = random.Random(631)
        values = [0, 1, -1, -(2**63), 2**63 - 1, *(1 << bit for bit in range(63)),
                  *(signed(rng.getrandbits(64)) for _ in range(100))]
        for value in values:
            bits = value & MASK
            leading = 64 - bits.bit_length()
            trailing = (bits & -bits).bit_length() - 1 if bits else 64
            reverse = int(f"{bits:064b}"[::-1], 2)
            expected = (bits.bit_count(), leading, trailing, signed(reverse),
                        int(bits.bit_count() == 1), bits.bit_length() - 1, trailing if bits else -1)
            for operation, result in zip((1, 2, 3, 4, 7, 8, 9), expected):
                with self.subTest(value=value, operation=operation):
                    self.assertEqual(self.call(operation, value), (0, result))

    def test_extract_and_insert_cover_boundaries_and_random_patterns(self):
        rng = random.Random(632)
        ranges = [(0, 0), (64, 0), (0, 64), (0, 63), (1, 63), (63, 1),
                  *((rng.randrange(65), 0) for _ in range(10))]
        ranges += [(start, rng.randrange(65 - start)) for start in range(65)]
        values = [0, 1, -1, -(2**63), 2**63 - 1, *(signed(rng.getrandbits(64)) for _ in range(20))]
        for start, length in ranges:
            field = (1 << length) - 1
            for value in values:
                replacement = signed(rng.getrandbits(64))
                expected = signed(((value & MASK) >> start) & field)
                self.assertEqual(self.call(5, value, start, length), (0, expected))
                mask = field << start
                expected = signed(((value & MASK) & ~mask) | ((replacement << start) & mask))
                self.assertEqual(self.call(6, value, replacement, start, length), (0, expected))
        for start, length in ((-1, 0), (-(2**63), 0), (65, 0), (2**63 - 1, 0),
                              (0, -1), (0, 65), (0, 2**63 - 1), (1, 64), (64, 1)):
            self.assertEqual(self.call(5, -1, start, length)[0], 18)
            self.assertEqual(self.call(6, 3, -1, start, length)[0], 18)

    def test_numeric_range_error_is_catchable_through_library_boundaries(self):
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                graph = GraphBuilder(self.root / f"bits-consumer-{linkage}.sqlite")
                arguments = [graph.new(NodeKind.INTEGER_CONSTANT, value) for value in (1, 64, 1)]
                call = graph.call(5, arguments, library_id=63, manifest=self.manifests[linkage])
                result = apply_batch(graph.path, {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "ensure_builtins", "ids": [BUILTINS["numeric_range_exception"]]},
                    {"op": "node", "as": "handled", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42},
                    {"op": "node", "as": "finally", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
                    {"op": "try", "as": "guarded", "body": call,
                     "catches": [{"type": BUILTINS["numeric_range_exception"], "value": "handled"}],
                     "finally": "finally"},
                ]})
                graph.entry(result["aliases"]["guarded"])
                _, executable = build(graph.path, f"bits-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "build", libraries=[self.manifests[linkage]],
                                      linkage=linkage)
                self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                                check=True).stdout, "42\n")

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        for linkage in ("static", "shared"):
            build_library(self.database, f"bits-win-{linkage}", cc=MINGW, ar=MINGW_AR,
                          output_root=self.root / "windows-build", linkage=linkage)
