from contextlib import closing
import bisect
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

from gubid.build import build, build_library
from gubid.example import create_consumer_example
from gubid.interchange import import_json
from gubid.intention import read_library
from gubid.library import bind_function
from gubid.spec import NodeKind as K, RESERVED_NODE_ID_MAX
from scripts.generate_int64_vector import build as generate


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gubid/data/stdlib/int64-vector.json"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class VectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.database = cls.root / "vector.sqlite"
        import_json(cls.database, SOURCE.read_text())
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, artifact, manifest = build_library(
                cls.database, f"vector-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            cls.manifests[linkage] = manifest
            if linkage == "shared":
                for dependency in json.loads(manifest.read_text())["dependencies"]:
                    path = (manifest.parent / dependency).resolve()
                    document = json.loads(path.read_text())
                    library = path.parent / document["archive"]
                    shutil.copyfile(library, artifact.parent / library.name)
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(artifact.parent))
                cls.runtime = ctypes.CDLL(str(artifact.parent / library.name))
                cls.library = ctypes.CDLL(str(artifact))
                cls.shared_artifact = artifact

    @classmethod
    def tearDownClass(cls):
        if os.name == "nt":
            import _ctypes
            for library in (cls.library, cls.runtime):
                _ctypes.FreeLibrary(library._handle)
                library._handle = 0
            cls.dll_directory.close()
        cls.temp.cleanup()

    def tearDown(self):
        self.runtime.gubid_numeric_buffer_cleanup()

    def call(self, operation, *arguments):
        function = getattr(self.library, f"gubid_lib_7_fn_{operation}")
        function.restype = ctypes.c_int64
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        result = ctypes.c_int64()
        error = function(*arguments, ctypes.byref(result))
        return error, result.value

    def test_source_is_reproducible_and_publishes_intentions(self):
        self.assertEqual(json.loads(SOURCE.read_text()), generate())
        document = json.loads(self.manifests["shared"].read_text())
        self.assertEqual(document["exports"], list(range(1, 34)))
        self.assertEqual(document["requirements"][0]["library_id"], 5)
        intentions = read_library(self.shared_artifact)
        self.assertEqual(intentions["library_id"], 7)
        self.assertTrue(any("Append" in item["intention"] for item in intentions["nodes"]))

    def test_source_cli_and_manifest_binding_validate_before_writing(self):
        database = self.root / "source-cli.sqlite"
        command = [sys.executable, "-m", "gubid", "stdlib-source", str(database), "7"]
        subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertNotEqual(subprocess.run(command, cwd=ROOT, capture_output=True).returncode, 0)
        with closing(sqlite3.connect(database)) as connection, connection:
            local = connection.execute("SELECT MAX(id) + 1 FROM raw_nodes").fetchone()[0]
        with self.assertRaisesRegex(ValueError, "requested user-library function"):
            bind_function(database, local, 7, 999, manifest=self.manifests["static"])
        malformed = self.root / "bad-signature.json"
        document = json.loads(self.manifests["static"].read_text())
        document["signatures"]["1"]["parameters"] = ["unsupported"]
        malformed.write_text(json.dumps(document))
        with self.assertRaisesRegex(ValueError, "Invalid user-library function signature"):
            bind_function(database, local, 7, 1, manifest=malformed)
        with closing(sqlite3.connect(database)) as connection, connection:
            self.assertIsNone(connection.execute("SELECT id FROM raw_nodes WHERE id = ?", (local,)).fetchone())

    def test_operations_errors_and_overlap(self):
        self.assertEqual(self.call(1, -1)[0], 18)
        _, handle = self.call(1, 3)
        self.assertEqual(self.call(2, handle), (0, 3))
        self.assertEqual(self.call(3, handle, 0), (0, 0))
        for index, value in enumerate((5, 6, 7)):
            self.assertEqual(self.call(4, handle, index, value), (0, 0))
        self.assertEqual(self.call(9, handle, 0, handle, 1, 2), (0, 0))
        self.assertEqual([self.call(3, handle, i)[1] for i in range(3)], [5, 5, 6])
        self.assertEqual(self.call(8, handle, 1, 2, -3), (0, 0))
        self.assertEqual(self.call(5, handle, 42), (0, 0))
        self.assertEqual(self.call(6, handle), (0, 42))
        self.assertEqual(self.call(7, handle, 5), (0, 0))
        self.assertEqual(self.call(3, handle, 4), (0, 0))
        self.assertEqual(self.call(3, handle, -1)[0], 16)
        self.assertEqual(self.call(4, handle, 5, 0)[0], 16)
        self.assertEqual(self.call(12, handle, -1, 4)[0], 16)
        self.assertEqual(self.call(12, handle, 6, 4)[0], 16)
        self.assertEqual(self.call(2, handle), (0, 5))
        self.assertEqual(self.call(12, handle, 2, 77), (0, 0))
        self.assertEqual(self.call(13, handle, 2), (0, 77))
        self.assertEqual(self.call(13, handle, 5)[0], 16)
        self.assertEqual(self.call(11, handle), (0, 0))
        self.assertEqual(self.call(6, handle)[0], 16)
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(2, handle)[0], 16)

    def test_random_operations_match_list_model(self):
        rng = random.Random(1992)
        _, handle = self.call(1, 0)
        model = []
        for _ in range(300):
            operation = rng.choice(("push", "pop", "set", "resize", "insert", "remove"))
            if operation == "push":
                number = rng.randrange(-1000, 1001)
                self.assertEqual(self.call(5, handle, number)[0], 0)
                model.append(number)
            elif operation == "pop":
                if model:
                    self.assertEqual(self.call(6, handle), (0, model.pop()))
                else:
                    self.assertEqual(self.call(6, handle)[0], 16)
            elif operation == "set" and model:
                index, number = rng.randrange(len(model)), rng.randrange(-1000, 1001)
                self.assertEqual(self.call(4, handle, index, number)[0], 0)
                model[index] = number
            elif operation == "insert":
                index, number = rng.randrange(len(model) + 1), rng.randrange(-1000, 1001)
                self.assertEqual(self.call(12, handle, index, number)[0], 0)
                model.insert(index, number)
            elif operation == "remove":
                if model:
                    index = rng.randrange(len(model))
                    self.assertEqual(self.call(13, handle, index), (0, model.pop(index)))
                else:
                    self.assertEqual(self.call(13, handle, 0)[0], 16)
            elif operation == "resize":
                length = rng.randrange(12)
                self.assertEqual(self.call(7, handle, length)[0], 0)
                model = (model + [0] * length)[:length]
            self.assertEqual(self.call(2, handle), (0, len(model)))
            self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], model)

    def test_bulk_compaction_preserves_order(self):
        rng = random.Random(5184)
        _, handle = self.call(1, 0)
        cases = [[], [0], [1, 1, 1], [1, 2, 1, 1, 2], [-(2**63), 2**63 - 1, -(2**63)]]
        cases.extend([rng.randrange(-3, 4) for _ in range(rng.randrange(40))] for _ in range(80))
        for model in cases:
            for operation, argument in ((32, 1), (33, None)):
                self.assertEqual(self.call(7, handle, len(model)), (0, 0))
                for index, value in enumerate(model):
                    self.assertEqual(self.call(4, handle, index, value), (0, 0))
                if operation == 32:
                    expected = [item for item in model if item != argument]
                    result = self.call(operation, handle, argument)
                else:
                    expected = [item for index, item in enumerate(model)
                                if index == 0 or item != model[index - 1]]
                    result = self.call(operation, handle)
                self.assertEqual(result, (0, len(model) - len(expected)))
                self.assertEqual(self.call(2, handle), (0, len(expected)))
                self.assertEqual([self.call(3, handle, index)[1] for index in range(len(expected))], expected)
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(32, handle, 1)[0], 16)
        self.assertEqual(self.call(33, handle)[0], 16)

    def test_aggregate_search_and_reverse_against_list_model(self):
        rng = random.Random(4201)
        _, handle = self.call(1, 0)
        for _ in range(60):
            model = [rng.randrange(-5, 6) for _ in range(rng.randrange(18))]
            self.assertEqual(self.call(7, handle, len(model)), (0, 0))
            for index, value in enumerate(model):
                self.assertEqual(self.call(4, handle, index, value), (0, 0))
            self.assertEqual(self.call(14, handle), (0, sum(model)))
            for operation, function in ((15, min), (16, max)):
                expected = (0, function(model)) if model else (16, 0)
                self.assertEqual(self.call(operation, handle), expected)
            for value in (-6, -1, 0, 3, 6):
                self.assertEqual(self.call(17, handle, value),
                                 (0, model.index(value) if value in model else -1))
                self.assertEqual(self.call(18, handle, value), (0, model.count(value)))
                self.assertEqual(self.call(19, handle, value), (0, int(value in model)))
            self.assertEqual(self.call(20, handle), (0, 0))
            self.assertEqual([self.call(3, handle, i)[1] for i in range(len(model))], model[::-1])
        self.assertEqual(self.call(7, handle, 2), (0, 0))
        self.assertEqual(self.call(4, handle, 0, 2**63 - 1), (0, 0))
        self.assertEqual(self.call(4, handle, 1, 1), (0, 0))
        self.assertEqual(self.call(14, handle)[0], 1)
        self.assertEqual(self.call(10, handle), (0, 0))
        for operation, arguments in ((14, ()), (15, ()), (16, ()), (17, (0,)),
                                     (18, (0,)), (19, (0,)), (20, ())):
            self.assertEqual(self.call(operation, handle, *arguments)[0], 16)

    def test_sorted_bounds_match_bisect_without_modifying_vector(self):
        rng = random.Random(298)
        _, handle = self.call(1, 0)
        cases = [[], [-(2**63), -(2**63), 0, 2**63 - 1, 2**63 - 1]]
        cases.extend(sorted(rng.randrange(-8, 9) for _ in range(rng.randrange(40))) for _ in range(60))
        for model in cases:
            self.assertEqual(self.call(7, handle, len(model)), (0, 0))
            for index, value in enumerate(model):
                self.assertEqual(self.call(4, handle, index, value), (0, 0))
            for value in (-(2**63), -9, -1, 0, 3, 9, 2**63 - 1):
                lower, upper = bisect.bisect_left(model, value), bisect.bisect_right(model, value)
                self.assertEqual(self.call(21, handle, value), (0, lower))
                self.assertEqual(self.call(22, handle, value), (0, upper))
                self.assertEqual(self.call(24, handle, value), (0, upper - lower))
                self.assertEqual(self.call(25, handle, value), (0, lower if lower < upper else -1))
            self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], model)
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(21, handle, 0)[0], 16)
        self.assertEqual(self.call(22, handle, 0)[0], 16)
        self.assertEqual(self.call(24, handle, 0)[0], 16)
        self.assertEqual(self.call(25, handle, 0)[0], 16)

    def test_is_sorted_matches_adjacent_comparisons(self):
        rng = random.Random(589)
        _, handle = self.call(1, 0)
        cases = [[], [2**63 - 1], [-(2**63), 2**63 - 1], [2**63 - 1, -(2**63)]]
        cases.extend([rng.randrange(-3, 4) for _ in range(rng.randrange(20))] for _ in range(80))
        cases.extend(sorted(case) for case in list(cases))
        for model in cases:
            self.assertEqual(self.call(7, handle, len(model)), (0, 0))
            for index, value in enumerate(model):
                self.assertEqual(self.call(4, handle, index, value), (0, 0))
            self.assertEqual(self.call(23, handle),
                             (0, int(all(left <= right for left, right in zip(model, model[1:])))))
            self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], model)
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(23, handle)[0], 16)

    def test_sort_matches_signed_order_and_handles_boundaries(self):
        rng = random.Random(2613)
        _, handle = self.call(1, 0)
        cases = [[], [0], [1, 0], [2**63 - 1, -(2**63), 0, -(2**63)],
                 list(range(30)), list(range(29, -1, -1)), [7] * 30]
        cases.extend([rng.randrange(-15, 16) for _ in range(rng.randrange(80))] for _ in range(100))
        for model in cases:
            self.assertEqual(self.call(7, handle, len(model)), (0, 0))
            for index, value in enumerate(model):
                self.assertEqual(self.call(4, handle, index, value), (0, 0))
            self.assertEqual(self.call(26, handle), (0, 0))
            self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], sorted(model))
            self.assertEqual(self.call(23, handle), (0, 1))
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(26, handle)[0], 16)

    def test_remove_and_reverse_ranges_match_list_model(self):
        rng = random.Random(4228)
        _, handle = self.call(1, 0)
        for operation in (27, 28):
            self.assertEqual(self.call(operation, handle, 0, 0), (0, 0))
            self.assertEqual(self.call(7, handle, 3), (0, 0))
            for index in range(3):
                self.assertEqual(self.call(4, handle, index, index + 1), (0, 0))
            self.assertEqual(self.call(operation, handle, 3, 0), (0, 0))
            self.assertEqual(self.call(operation, handle, 0, 3), (0, 0))
            expected = [] if operation == 27 else [3, 2, 1]
            self.assertEqual(self.call(2, handle), (0, len(expected)))
            self.assertEqual([self.call(3, handle, index)[1] for index in range(len(expected))], expected)
            self.assertEqual(self.call(7, handle, 0), (0, 0))
        cases = [[], [-(2**63)], [2**63 - 1, -(2**63), 0]]
        cases.extend([rng.randrange(-5, 6) for _ in range(rng.randrange(30))] for _ in range(100))
        for original in cases:
            for operation in (27, 28):
                model = list(original)
                self.assertEqual(self.call(7, handle, len(model)), (0, 0))
                for index, value in enumerate(model):
                    self.assertEqual(self.call(4, handle, index, value), (0, 0))
                start = rng.randrange(len(model) + 1)
                count = rng.randrange(len(model) - start + 1)
                self.assertEqual(self.call(operation, handle, start, count), (0, 0))
                if operation == 27:
                    del model[start:start + count]
                else:
                    model[start:start + count] = reversed(model[start:start + count])
                self.assertEqual(self.call(2, handle), (0, len(model)))
                self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], model)
                for bad_start, bad_count in ((-1, 0), (0, -1), (len(model) + 1, 0),
                                             (len(model), 1), (2**63 - 1, 1)):
                    self.assertEqual(self.call(operation, handle, bad_start, bad_count)[0], 16)
                    self.assertEqual([self.call(3, handle, index)[1] for index in range(len(model))], model)
        self.assertEqual(self.call(10, handle), (0, 0))
        self.assertEqual(self.call(27, handle, 0, 0)[0], 16)
        self.assertEqual(self.call(28, handle, 0, 0)[0], 16)

    def test_swap_and_lexicographic_comparison(self):
        rng = random.Random(2931)
        _, left = self.call(1, 0)
        _, right = self.call(1, 0)
        cases = [([], []), ([], [0]), ([0], []), ([1], [1, 0]),
                 ([2**63 - 1], [-(2**63)]), ([1, 5], [2, -10])]
        for _ in range(100):
            first = [rng.randrange(-5, 6) for _ in range(rng.randrange(15))]
            second = (list(first) if rng.randrange(3) == 0 else
                      [rng.randrange(-5, 6) for _ in range(rng.randrange(15))])
            cases.append((first, second))
        for first, second in cases:
            for handle, model in ((left, first), (right, second)):
                self.assertEqual(self.call(7, handle, len(model)), (0, 0))
                for index, value in enumerate(model):
                    self.assertEqual(self.call(4, handle, index, value), (0, 0))
            self.assertEqual(self.call(30, left, right), (0, (first > second) - (first < second)))
            self.assertEqual(self.call(31, left, right), (0, int(first == second)))
            self.assertEqual(self.call(30, left, left), (0, 0))
            if first:
                first_index, second_index = rng.randrange(len(first)), rng.randrange(len(first))
                expected = list(first)
                expected[first_index], expected[second_index] = expected[second_index], expected[first_index]
                self.assertEqual(self.call(29, left, first_index, second_index), (0, 0))
                self.assertEqual([self.call(3, left, i)[1] for i in range(len(first))], expected)
                for a, b in ((-1, 0), (0, len(first)), (len(first), 0)):
                    self.assertEqual(self.call(29, left, a, b)[0], 16)
                    self.assertEqual([self.call(3, left, i)[1] for i in range(len(first))], expected)
            else:
                self.assertEqual(self.call(29, left, 0, 0)[0], 16)
        self.assertEqual(self.call(10, right), (0, 0))
        for operation in (30, 31):
            self.assertEqual(self.call(operation, left, right)[0], 16)
            self.assertEqual(self.call(operation, right, left)[0], 16)
        self.assertEqual(self.call(10, left), (0, 0))

    def test_gubid_consumer_links_transitive_dependency(self):
        database = self.root / "consumer.sqlite"
        create_consumer_example(database, library_id=7, external_id=1)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("DELETE FROM library_imports WHERE local_node_id = ?", (base + 20,))
        subprocess.run([sys.executable, "-m", "gubid", "library-bind", str(database),
                        str(base + 20), "7", "1", "--manifest", str(self.manifests["static"])],
                       cwd=ROOT, capture_output=True, text=True, check=True)
        with closing(sqlite3.connect(database)) as connection, connection:
            parameter = connection.execute(
                "SELECT d.target_id FROM edges p JOIN edges a ON a.source_id = p.target_id "
                "JOIN edges d ON d.source_id = a.target_id "
                "WHERE p.source_id = ? AND a.position = 1", (base + 20,)
            ).fetchone()[0]
            argument = connection.execute("SELECT MAX(id) + 1 FROM raw_nodes").fetchone()[0]
            connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (argument, K.ARGUMENT))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(base + 22, argument, 1, 0), (argument, parameter, 2, 0),
                 (argument, base + 14, 1, 1)])
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(database, f"consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(run.stdout, "1\n")

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_windows_shared_library_cross_build(self):
        _, _, library, _ = build_library(self.database, "vector-windows",
                                         cc=MINGW, ar=MINGW_AR,
                                         output_root=self.root / "build", linkage="shared")
        self.assertEqual(library.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
