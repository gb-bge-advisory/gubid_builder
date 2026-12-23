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
from scripts.generate_int64_math import MAX, MIN, build as generate
from tests.test_bytes import GraphBuilder


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/int64-math.json"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class Int64MathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.database = cls.root / "math.sqlite"
        import_json(cls.database, SOURCE.read_text())
        cls.artifacts, cls.manifests = {}, {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(cls.database, f"math-{linkage}", cc=CC, ar=AR,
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
        function = getattr(self.library, f"gubid_lib_65_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        result = ctypes.c_int64()
        return function(*arguments, ctypes.byref(result)), result.value

    def test_source_and_static_link(self):
        self.assertEqual(json.loads(SOURCE.read_text()), generate())
        self.assertEqual(json.loads(self.manifests["shared"].read_text())["exports"], list(range(1, 11)))
        import_source(65, self.root / "imported-math.sqlite")
        source, binary = self.root / "static-test.c", self.root / "static-test"
        source.write_text(
            "#include <stdint.h>\n"
            "extern int64_t gubid_lib_65_fn_8(int64_t, int64_t, int64_t *);\n"
            "int main(void) { int64_t out = 0; "
            "return gubid_lib_65_fn_8(INT64_MIN, -1, &out) || out != INT64_MAX; }\n",
            encoding="utf-8")
        subprocess.run([CC, str(source), str(self.artifacts["static"]), "-o", str(binary)],
                       capture_output=True, text=True, check=True)
        subprocess.run([str(binary)], capture_output=True, text=True, check=True)

    def test_order_and_clamping(self):
        values = (MIN, MIN + 1, -2, -1, 0, 1, 2, MAX - 1, MAX)
        for left in values:
            self.assertEqual(self.call(4, left), (0, (left > 0) - (left < 0)))
            self.assertEqual(self.call(5, left), (0, min(MAX, abs(left))))
            for right in values:
                self.assertEqual(self.call(1, left, right), (0, min(left, right)))
                self.assertEqual(self.call(2, left, right), (0, max(left, right)))
                self.assertEqual(self.call(3, left, min(left, right), max(left, right)), (0, left))
        for value in values:
            self.assertEqual(self.call(3, value, -2, 2), (0, min(2, max(-2, value))))
            self.assertEqual(self.call(3, value, 2, -2)[0], 18)

    def test_saturating_arithmetic_against_unbounded_integers(self):
        rng = random.Random(650)
        values = [MIN, MIN + 1, -(2**32), -2, -1, 0, 1, 2, 2**32, MAX - 1, MAX]
        pairs = [(left, right) for left in values for right in values]
        pairs += [(rng.randint(MIN, MAX), rng.randint(MIN, MAX)) for _ in range(500)]
        for left, right in pairs:
            for operation, exact in ((6, left + right), (7, left - right), (8, left * right)):
                self.assertEqual(self.call(operation, left, right), (0, max(MIN, min(MAX, exact))))

    def test_rounded_division_and_errors(self):
        rng = random.Random(651)
        values = [MIN, MIN + 1, -10, -3, -2, -1, 0, 1, 2, 3, 10, MAX]
        pairs = [(left, right) for left in values for right in values]
        pairs += [(rng.randint(MIN, MAX), rng.randint(MIN, MAX)) for _ in range(500)]
        for left, right in pairs:
            if not right:
                self.assertEqual(self.call(9, left, right)[0], BUILTINS["division_by_zero_exception"])
                self.assertEqual(self.call(10, left, right)[0], BUILTINS["division_by_zero_exception"])
            elif left == MIN and right == -1:
                self.assertNotEqual(self.call(9, left, right)[0], 0)
                self.assertNotEqual(self.call(10, left, right)[0], 0)
            else:
                self.assertEqual(self.call(9, left, right), (0, left // right))
                self.assertEqual(self.call(10, left, right), (0, -((-left) // right)))

    def test_division_errors_cross_library_boundary(self):
        for linkage in ("static", "shared"):
            for name, inputs, exception in (
                ("zero", (1, 0), "division_by_zero_exception"),
                ("overflow", (MIN, -1), "overflow_exception"),
            ):
                with self.subTest(linkage=linkage, error=name):
                    graph = GraphBuilder(self.root / f"math-consumer-{linkage}-{name}.sqlite")
                    arguments = [graph.new(NodeKind.INTEGER_CONSTANT, value) for value in inputs]
                    call = graph.call(9, arguments, library_id=65, manifest=self.manifests[linkage])
                    result = apply_batch(graph.path, {"format": "gubid-graph-batch", "version": 1, "operations": [
                        {"op": "ensure_builtins", "ids": [BUILTINS[exception]]},
                        {"op": "node", "as": "handled", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 42},
                        {"op": "node", "as": "finally", "kind": int(NodeKind.INTEGER_CONSTANT), "value": 0},
                        {"op": "try", "as": "guarded", "body": call,
                         "catches": [{"type": BUILTINS[exception], "value": "handled"}],
                         "finally": "finally"},
                    ]})
                    graph.entry(result["aliases"]["guarded"])
                    _, executable = build(graph.path, f"math-consumer-{linkage}-{name}", cc=CC, ar=AR,
                                          output_root=self.root / "build", libraries=[self.manifests[linkage]],
                                          linkage=linkage)
                    self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                                    check=True).stdout, "42\n")

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        for linkage in ("static", "shared"):
            build_library(self.database, f"math-win-{linkage}", cc=MINGW, ar=MINGW_AR,
                          output_root=self.root / "windows-build", linkage=linkage)
