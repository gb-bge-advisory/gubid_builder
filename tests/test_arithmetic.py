from contextlib import closing
import ctypes
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from gubid.build import build, build_library
from gubid.compiler import CompileError, compile_c
from gubid.example import create_example, create_library_example
from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
BASE = RESERVED_NODE_ID_MAX + 1
MIN, MAX = -(2**63), 2**63 - 1
ZERO_ERROR = BUILTINS["division_by_zero_exception"]
OPERATIONS = {
    "subtract": ("subtract_left_argument", "subtract_right_argument"),
    "multiply": ("multiply_left_argument", "multiply_right_argument"),
    "divide": ("divide_left_argument", "divide_right_argument"),
    "remainder": ("remainder_left_argument", "remainder_right_argument"),
    "negate": ("negate_value_argument",),
    "absolute": ("absolute_value_argument",),
}


def configure(path, operation, parameters=False):
    definitions = OPERATIONS[operation]
    with closing(sqlite3.connect(path)) as connection, connection:
        nodes = [(BUILTINS[f"{operation}_int64"], K.BUILTIN_FUNCTION)]
        nodes.extend((BUILTINS[name], K.ARGUMENT_DEFINITION) for name in definitions)
        if parameters:
            for index in range(len(definitions)):
                nodes.extend([(BASE + 100 + index * 2, K.ARGUMENT_DEFINITION),
                              (BASE + 101 + index * 2, K.ARGUMENT_VALUE)])
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", nodes)
        connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                           (BUILTINS[f"{operation}_int64"], BASE + 14))
        for index, name in enumerate(definitions):
            definition = BUILTINS[name]
            argument = BASE + 16 + index
            connection.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, 0)",
                               (definition, BUILTINS["int64_type"]))
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                               (definition, argument))
            if parameters:
                parameter, value = BASE + 100 + index * 2, BASE + 101 + index * 2
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(BASE + 4, parameter, 1, index), (parameter, BUILTINS["int64_type"], 2, 0),
                     (value, parameter, 2, 0)])
                connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                   (value, argument))
        if len(definitions) == 1:
            connection.execute("DELETE FROM edges WHERE source_id = ? AND target_id = ?",
                               (BASE + 15, BASE + 17))


def expected(operation, values):
    a = values[0]
    b = values[1] if len(values) == 2 else None
    if operation in ("divide", "remainder") and b == 0:
        return ZERO_ERROR, None
    if operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation in ("divide", "remainder"):
        quotient = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
        result = quotient if operation == "divide" else a - quotient * b
    elif operation == "negate":
        result = -a
    else:
        result = abs(a)
    return (0, result) if MIN <= result <= MAX else (1, None)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class ArithmeticTests(unittest.TestCase):
    def test_checked_operations_against_integer_model(self):
        rng = random.Random(547)
        boundaries = (MIN, MIN + 1, -2, -1, 0, 1, 2, MAX - 1, MAX)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for number, (operation, definitions) in enumerate(OPERATIONS.items()):
                with self.subTest(operation=operation):
                    path = root / f"{operation}.sqlite"
                    library_id = 500 + number
                    create_library_example(path, library_id=library_id, external_id=77)
                    configure(path, operation, parameters=True)
                    _, _, artifact, _ = build_library(path, operation, cc=CC, ar=AR,
                                                       output_root=root / "build", linkage="shared")
                    library = ctypes.CDLL(str(artifact))
                    function = getattr(library, f"gubid_lib_{library_id}_fn_77")
                    function.argtypes = [ctypes.c_int64] * len(definitions) + [ctypes.POINTER(ctypes.c_int64)]
                    function.restype = ctypes.c_int64
                    if len(definitions) == 2:
                        cases = [(a, b) for a in boundaries for b in boundaries]
                        cases += [(rng.randint(MIN, MAX), rng.randint(MIN, MAX)) for _ in range(200)]
                    else:
                        cases = [(a,) for a in boundaries]
                        cases += [(rng.randint(MIN, MAX),) for _ in range(200)]
                    for values in cases:
                        result = ctypes.c_int64(123)
                        error = function(*values, ctypes.byref(result))
                        wanted_error, wanted_value = expected(operation, values)
                        self.assertEqual(error, wanted_error, (operation, values))
                        self.assertEqual(result.value, wanted_value if not error else 123, (operation, values))
                    if os.name == "nt":
                        import _ctypes
                        _ctypes.FreeLibrary(library._handle)
                        library._handle = 0

    def test_division_by_zero_is_catchable_and_version_gated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "program.sqlite"
            create_example(path, left=20, right=0)
            configure(path, "divide")
            attempt, catches, clause = range(BASE + 200, BASE + 203)
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                    (attempt, K.TRY_CATCH_FINALLY), (catches, K.CATCH_LIST), (clause, K.CATCH),
                    (ZERO_ERROR, K.EXCEPTION_TYPE),
                ])
                connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                   (attempt, BASE + 13))
                connection.executemany(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    [(attempt, BASE + 14, 1, 0), (attempt, catches, 1, 1),
                     (attempt, BASE + 19, 1, 2), (catches, clause, 1, 0),
                     (clause, ZERO_ERROR, 2, 0), (clause, BASE + 18, 1, 1)])
            _, executable = build(path, "caught", cc=CC, ar=AR, output_root=root / "build")
            self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                            check=True).stdout, "20\n")
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.execute("UPDATE metadata SET language_version = 6")
            with self.assertRaisesRegex(CompileError, "registry version 7"):
                compile_c(path)


if __name__ == "__main__":
    unittest.main()
