from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

from gubid.compiler import CompileError, compile_c, compile_library
from gubid.build import build, build_library
from gubid.example import create_consumer_example, create_control_example, create_example
from gubid.library import export_function, set_library_id
from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX
from test_bytes import GraphBuilder


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")


class ControlFlowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "program.sqlite"
        create_example(self.path)
        self.base = RESERVED_NODE_ID_MAX + 1
        self.next_id = self.base + 100
        self.nodes = []
        self.edges = []
        self.constants = []
        self.builtins = set()

    def node(self, kind):
        node = self.next_id
        self.next_id += 1
        self.nodes.append((node, kind))
        return node

    def edge(self, source, target, kind, position):
        self.edges.append((source, target, kind, position))

    def constant(self, value):
        node = self.node(K.INTEGER_CONSTANT)
        self.constants.append((node, value))
        return node

    def reference(self, variable):
        node = self.node(K.VARIABLE_VALUE)
        self.edge(node, variable, 2, 0)
        return node

    def ghost(self):
        ghost, prototype = self.node(K.GHOST_FUNCTION), self.node(K.FUNCTION_PROTOTYPE)
        returns, arguments = self.node(K.RETURN_DEFINITIONS_LIST), self.node(K.ARGUMENT_DEFINITIONS_LIST)
        self.edge(ghost, prototype, 1, 0)
        self.edge(prototype, returns, 1, 0)
        self.edge(prototype, arguments, 1, 1)
        return ghost

    def call(self, function, names, values, control=False):
        target = BUILTINS[function]
        self.builtins.add((target, K.BUILTIN_FUNCTION))
        call, args = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST)
        self.edge(call, target, 2, 0)
        self.edge(call, args, 1, 1)
        for index, (name, value) in enumerate(zip(names, values)):
            definition = BUILTINS[name]
            self.builtins.add((definition, K.ARGUMENT_DEFINITION))
            if not control and function != "add_int64":
                edge = (definition, BUILTINS["int64_type"], 2, 0)
                if edge not in self.edges:
                    self.edges.append(edge)
            argument = self.node(K.ARGUMENT)
            self.edge(args, argument, 1, index)
            self.edge(argument, definition, 2, 0)
            self.edge(argument, value, 1, 1)
        return call

    def persist(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                             self.nodes + list(self.builtins))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                self.edges,
            )
            conn.executemany("INSERT INTO integer_constants VALUES (?, ?)", self.constants)

    def program(self):
        variable = self.node(K.VARIABLE)
        self.edge(variable, BUILTINS["int64_type"], 2, 0)
        definition = self.node(K.VARIABLE_DEFINITION)
        self.edge(definition, variable, 1, 0)
        self.edge(definition, self.constant(0), 1, 1)

        add = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                        (self.reference(variable), self.constant(1)))
        assignment = self.node(K.VARIABLE_ASSIGNMENT)
        self.edge(assignment, variable, 2, 0)
        self.edge(assignment, add, 1, 1)
        loop_body = self.node(K.BLOCK)
        self.edge(loop_body, assignment, 1, 0)
        limit = self.constant(4)
        condition = self.call("less_int64", ("less_left_argument", "less_right_argument"),
                              (self.reference(variable), limit))
        break_ghost, continue_ghost = self.ghost(), self.ghost()
        loop = self.call("while_loop",
                         ("while_condition_argument", "while_body_argument",
                          "while_break_argument", "while_continue_argument"),
                         (condition, loop_body, break_ghost, continue_ghost), control=True)

        then, otherwise = self.node(K.BLOCK), self.node(K.BLOCK)
        early_return = self.node(K.FUNCTION_CALL)
        early_list, early_arg = self.node(K.ARGUMENT_LIST), self.node(K.ARGUMENT)
        self.edge(then, early_return, 1, 0)
        self.edge(early_return, self.base + 6, 2, 0)
        self.edge(early_return, early_list, 1, 1)
        self.edge(early_list, early_arg, 1, 0)
        self.edge(early_arg, self.base + 10, 2, 0)
        self.edge(early_arg, self.constant(42), 1, 1)
        test = self.call("equal_int64", ("equal_left_argument", "equal_right_argument"),
                         (self.reference(variable), self.constant(4)))
        branch = self.call("if_then_else",
                           ("if_condition_argument", "if_then_argument", "if_else_argument"),
                           (test, then, otherwise), control=True)
        final_value = self.reference(variable)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            # The example's existing return remains the last statement.
            conn.execute("UPDATE edges SET position = 3 WHERE source_id = ? AND target_id = ?",
                         (self.base + 5, self.base + 11))
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (final_value, self.base + 13))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, ?)",
                [(self.base + 5, definition, 0), (self.base + 5, loop, 1),
                 (self.base + 5, branch, 2)],
            )
        return variable, definition, assignment, limit, final_value, then

    def run_program(self):
        source, binary = self.root / "control.c", self.root / "control"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        return subprocess.run([str(binary)], capture_output=True, text=True, check=True).stdout

    def boolean_program(self, operator, throwing=False):
        left = self.constant(0)
        if throwing:
            right = self.node(K.THROW)
            self.builtins.add((BUILTINS["exception"], K.EXCEPTION_TYPE))
            self.edge(right, BUILTINS["exception"], 2, 0)
            self.edge(right, BUILTINS["int64_type"], 2, 1)
        else:
            right = self.constant(0)
        if operator in ("not", "evaluate_bool", "bit_not"):
            expression = self.call(f"{operator}_int64", (f"{operator}_value_argument",), (left,))
        else:
            expression = self.call(f"{operator}_int64",
                                   (f"{operator}_left_argument", f"{operator}_right_argument"),
                                   (left, right))
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (expression, self.base + 13))
        return left, right

    @unittest.skipUnless(CC, "C compiler required")
    def test_bitwise_operations_cover_signed_boundaries_and_registry(self):
        cases = {
            "bit_and": ((-1, 0, 0), (-(2**63), -1, -(2**63)), (-6, 3, 2)),
            "bit_or": ((0, 0, 0), (-(2**63), 2**63 - 1, -1), (-6, 3, -5)),
            "bit_xor": ((-1, -1, 0), (-(2**63), -1, 2**63 - 1), (-6, 3, -7)),
            "bit_not": ((0, 0, -1), (-1, 0, 0), (-(2**63), 0, 2**63 - 1)),
        }
        for operator, values in cases.items():
            with self.subTest(operator=operator):
                self.path = self.root / f"{operator}.sqlite"
                create_example(self.path)
                self.next_id = self.base + 100
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                left, right = self.boolean_program(operator)
                for a, b, expected in values:
                    with closing(sqlite3.connect(self.path)) as conn, conn:
                        conn.executemany("UPDATE integer_constants SET value = ? WHERE node_id = ?",
                                         ((a, left), (b, right)))
                    self.assertEqual(self.run_program(), f"{expected}\n")
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE metadata SET language_version = 10")
                with self.assertRaisesRegex(CompileError, "registry version 11"):
                    compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_bitwise_binary_evaluates_both_operands(self):
        self.boolean_program("bit_and", throwing=True)
        source, binary = self.root / "bitwise-error.c", self.root / "bitwise-error"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 6", result.stderr)

    def test_bitwise_rejects_non_integer_operands(self):
        _, right = self.boolean_program("bit_or")
        text = self.next_id
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (text, int(K.TEXT_CONSTANT)))
            conn.execute("INSERT INTO text_constants VALUES (?, ?)", (text, "not an integer"))
            conn.execute("UPDATE edges SET target_id = ? WHERE target_id = ? AND kind = 1", (text, right))
        with self.assertRaisesRegex(CompileError, "incompatible type") as failure:
            compile_c(self.path)
        self.assertIn(f"expression {text}", str(failure.exception))
        self.assertIn(f"expected type {BUILTINS['int64_type']}, got {BUILTINS['text_type']}",
                      str(failure.exception))

    @unittest.skipUnless(MINGW, "Windows cross-compiler required")
    def test_bitwise_windows_cross_build(self):
        self.boolean_program("bit_xor")
        _, executable = build(self.path, "bitwise-windows", cc=MINGW, windows=True,
                              output_root=self.root / "build")
        self.assertEqual(executable.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_bitwise_through_static_and_shared_libraries(self):
        left, right = self.boolean_program("bit_xor")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("UPDATE integer_constants SET value = ? WHERE node_id = ?",
                             ((-(2**63), left), (-1, right)))
        set_library_id(self.path, 100)
        export_function(self.path, self.base, 7)
        consumer = self.root / "bitwise-consumer.sqlite"
        create_consumer_example(consumer)
        for linkage in ("static", "shared"):
            _, _, _, manifest = build_library(self.path, f"bitwise-{linkage}", cc=CC, ar=AR,
                                               output_root=self.root / "build", linkage=linkage)
            _, executable = build(consumer, f"bitwise-consumer-{linkage}", cc=CC, ar=AR,
                                  output_root=self.root / "build", libraries=[manifest], linkage=linkage)
            result = subprocess.run([str(executable)], capture_output=True, text=True, check=True, timeout=10)
            self.assertEqual(result.stdout, f"{2**63 - 1}\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_bit_shifts_and_rotations_cover_boundaries(self):
        mask = 2**64 - 1

        def signed(value):
            value &= mask
            return value if value < 2**63 else value - 2**64

        operators = {
            "bit_shift_left": lambda value, count: signed(value << count),
            "bit_shift_right": lambda value, count: signed((value & mask) >> count),
            "bit_shift_right_arithmetic": lambda value, count: value >> count,
            "bit_rotate_left": lambda value, count: signed(
                ((value & mask) << count) | ((value & mask) >> (64 - count))) if count else value,
            "bit_rotate_right": lambda value, count: signed(
                ((value & mask) >> count) | ((value & mask) << (64 - count))) if count else value,
        }
        for operator, expected in operators.items():
            with self.subTest(operator=operator):
                self.path = self.root / f"{operator}.sqlite"
                create_example(self.path)
                self.next_id = self.base + 100
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                left, right = self.boolean_program(operator)
                for value in (-(2**63), -1, -2, 0, 1, 2**63 - 1):
                    for count in (0, 1, 31, 63):
                        with closing(sqlite3.connect(self.path)) as conn, conn:
                            conn.executemany("UPDATE integer_constants SET value = ? WHERE node_id = ?",
                                             ((value, left), (count, right)))
                        self.assertEqual(self.run_program(), f"{expected(value, count)}\n")
                for count in (-(2**63), -1, 64, 2**63 - 1):
                    with closing(sqlite3.connect(self.path)) as conn, conn:
                        conn.execute("UPDATE integer_constants SET value = ? WHERE node_id = ?", (count, right))
                    source, binary = self.root / "shift-error.c", self.root / "shift-error"
                    source.write_text(compile_c(self.path), encoding="utf-8")
                    subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                                    str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
                    result = subprocess.run([str(binary)], capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("exception 18", result.stderr)
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE metadata SET language_version = 11")
                with self.assertRaisesRegex(CompileError, "registry version 12"):
                    compile_c(self.path)

    @unittest.skipUnless(MINGW, "Windows cross-compiler required")
    def test_bit_rotation_windows_cross_build(self):
        self.boolean_program("bit_rotate_left")
        _, executable = build(self.path, "rotation-windows", cc=MINGW, windows=True,
                              output_root=self.root / "build")
        self.assertEqual(executable.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC, "C compiler required")
    def test_invalid_shift_count_is_catchable(self):
        left, right = self.boolean_program("bit_shift_left")
        attempt, catches, clause, fallback, final = range(self.next_id, self.next_id + 5)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            expression, = conn.execute("SELECT target_id FROM edges WHERE source_id = ? AND kind = 1",
                                       (self.base + 13,)).fetchone()
            conn.execute("UPDATE integer_constants SET value = 1 WHERE node_id = ?", (left,))
            conn.execute("UPDATE integer_constants SET value = 64 WHERE node_id = ?", (right,))
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (attempt, K.TRY_CATCH_FINALLY), (catches, K.CATCH_LIST), (clause, K.CATCH),
                (fallback, K.INTEGER_CONSTANT), (final, K.INTEGER_CONSTANT),
                (BUILTINS["numeric_range_exception"], K.EXCEPTION_TYPE),
            ])
            conn.executemany("INSERT INTO integer_constants VALUES (?, ?)", [(fallback, 77), (final, 0)])
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (attempt, self.base + 13))
            conn.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)", [
                (attempt, expression, 1, 0), (attempt, catches, 1, 1), (attempt, final, 1, 2),
                (catches, clause, 1, 0), (clause, BUILTINS["numeric_range_exception"], 2, 0),
                (clause, fallback, 1, 1),
            ])
        self.assertEqual(self.run_program(), "77\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 1 WHERE node_id = ?", (right,))
        self.assertEqual(self.run_program(), "2\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_bit_rotation_through_static_and_shared_libraries(self):
        left, right = self.boolean_program("bit_rotate_right")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("UPDATE integer_constants SET value = ? WHERE node_id = ?",
                             ((-3, left), (1, right)))
        set_library_id(self.path, 100)
        export_function(self.path, self.base, 7)
        consumer = self.root / "rotation-consumer.sqlite"
        create_consumer_example(consumer)
        for linkage in ("static", "shared"):
            _, _, _, manifest = build_library(self.path, f"rotation-{linkage}", cc=CC, ar=AR,
                                               output_root=self.root / "build", linkage=linkage)
            _, executable = build(consumer, f"rotation-consumer-{linkage}", cc=CC, ar=AR,
                                  output_root=self.root / "build", libraries=[manifest], linkage=linkage)
            result = subprocess.run([str(executable)], capture_output=True, text=True, check=True, timeout=10)
            self.assertEqual(result.stdout, "-2\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_boolean_operations_normalize_values_and_check_version(self):
        cases = {
            "and": ((0, -3, 0), (-2, 0, 0), (-2, -3, 1)),
            "or": ((0, 0, 0), (0, -3, 1), (-2, 0, 1)),
            "not": ((0, 0, 1), (-2, 0, 0)),
            "evaluate_bool": ((0, 0, 0), (-2, 0, 1)),
        }
        for operator, values in cases.items():
            with self.subTest(operator=operator):
                self.path = self.root / f"{operator}.sqlite"
                create_example(self.path)
                self.next_id = self.base + 100
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                left, right = self.boolean_program(operator)
                for a, b, expected in values:
                    with closing(sqlite3.connect(self.path)) as conn, conn:
                        conn.executemany("UPDATE integer_constants SET value = ? WHERE node_id = ?",
                                         ((a, left), (b, right)))
                    self.assertEqual(self.run_program(), f"{expected}\n")
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE metadata SET language_version = 9")
                with self.assertRaisesRegex(CompileError, "registry version 10"):
                    compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_boolean_short_circuit_skips_or_propagates_errors(self):
        for operator, skip in (("and", 0), ("or", 1)):
            with self.subTest(operator=operator):
                self.path = self.root / f"throw-{operator}.sqlite"
                create_example(self.path)
                self.next_id = self.base + 100
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                left, _ = self.boolean_program(operator, throwing=True)
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE integer_constants SET value = ? WHERE node_id = ?", (skip, left))
                self.assertEqual(self.run_program(), f"{skip}\n")
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE integer_constants SET value = ? WHERE node_id = ?", (1 - skip, left))
                source, binary = self.root / f"{operator}-error.c", self.root / f"{operator}-error"
                source.write_text(compile_c(self.path), encoding="utf-8")
                subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                                str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
                result = subprocess.run([str(binary)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("exception 6", result.stderr)

    def test_boolean_short_circuit_still_validates_the_skipped_operand(self):
        _, right = self.boolean_program("and")
        text = self.next_id
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (text, int(K.TEXT_CONSTANT)))
            conn.execute("INSERT INTO text_constants VALUES (?, ?)", (text, "not an integer"))
            conn.execute("UPDATE edges SET target_id = ? WHERE target_id = ? AND kind = 1", (text, right))
        with self.assertRaisesRegex(CompileError, "incompatible type") as failure:
            compile_c(self.path)
        self.assertIn(f"expression {text}", str(failure.exception))
        self.assertIn(f"expected type {BUILTINS['int64_type']}, got {BUILTINS['text_type']}",
                      str(failure.exception))

    @unittest.skipUnless(CC, "C compiler required")
    def test_boolean_short_circuit_skips_nested_try_finally(self):
        left, throwing = self.boolean_program("and", throwing=True)
        attempt, catches, clause, fallback, final = range(self.next_id, self.next_id + 5)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (attempt, K.TRY_CATCH_FINALLY), (catches, K.CATCH_LIST), (clause, K.CATCH),
                (fallback, K.INTEGER_CONSTANT), (final, K.THROW),
            ])
            conn.execute("INSERT INTO integer_constants VALUES (?, ?)", (fallback, 7))
            conn.execute("UPDATE edges SET target_id = ? WHERE target_id = ? AND kind = 1",
                         (attempt, throwing))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, throwing, 1, 0), (attempt, catches, 1, 1), (attempt, final, 1, 2),
                 (catches, clause, 1, 0), (clause, BUILTINS["exception"], 2, 0),
                 (clause, fallback, 1, 1), (final, BUILTINS["exception"], 2, 0),
                 (final, BUILTINS["int64_type"], 2, 1)],
            )
        self.assertEqual(self.run_program(), "0\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 1 WHERE node_id = ?", (left,))
        source, binary = self.root / "boolean-finally.c", self.root / "boolean-finally"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 6", result.stderr)

    @unittest.skipUnless(MINGW, "Windows cross-compiler required")
    def test_boolean_windows_cross_build(self):
        self.boolean_program("and")
        _, executable = build(self.path, "boolean-windows", cc=MINGW, windows=True,
                              output_root=self.root / "build")
        self.assertEqual(executable.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_boolean_expression_through_static_and_shared_libraries(self):
        _, right = self.boolean_program("or")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = -2 WHERE node_id = ?", (right,))
        set_library_id(self.path, 100)
        export_function(self.path, self.base, 7)
        consumer = self.root / "boolean-consumer.sqlite"
        create_consumer_example(consumer)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"boolean-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                _, executable = build(consumer, f"boolean-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "build", libraries=[manifest], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True, timeout=10)
                self.assertEqual(result.stdout, "1\n")

    def recursive_program(self, mutual=False):
        functions = []
        for _ in range(2 if mutual else 1):
            function, prototype = self.node(K.FUNCTION_DEFINITION), self.node(K.FUNCTION_PROTOTYPE)
            returns, result = self.node(K.RETURN_DEFINITIONS_LIST), self.node(K.RETURN_DEFINITION)
            arguments, parameter = self.node(K.ARGUMENT_DEFINITIONS_LIST), self.node(K.ARGUMENT_DEFINITION)
            body, ghost = self.node(K.BLOCK), self.node(K.GHOST_FUNCTION)
            ghost_proto = self.node(K.FUNCTION_PROTOTYPE)
            ghost_returns = self.node(K.RETURN_DEFINITIONS_LIST)
            ghost_arguments, ghost_arg = self.node(K.ARGUMENT_DEFINITIONS_LIST), self.node(K.ARGUMENT_DEFINITION)
            for source, target, kind, position in (
                (function, prototype, 1, 0), (function, body, 1, 1), (function, ghost, 1, 2),
                (prototype, returns, 1, 0), (prototype, arguments, 1, 1),
                (returns, result, 1, 0), (result, BUILTINS["int64_type"], 2, 0),
                (arguments, parameter, 1, 0), (parameter, BUILTINS["int64_type"], 2, 0),
                (ghost, ghost_proto, 1, 0), (ghost_proto, ghost_returns, 1, 0),
                (ghost_proto, ghost_arguments, 1, 1), (ghost_arguments, ghost_arg, 1, 0),
                (ghost_arg, BUILTINS["int64_type"], 2, 0),
            ):
                self.edge(source, target, kind, position)
            functions.append((function, parameter, body, ghost, ghost_arg))

        def argument_value(parameter):
            value = self.node(K.ARGUMENT_VALUE)
            self.edge(value, parameter, 2, 0)
            return value

        def invoke(target, definition, value):
            call, arguments, argument = (self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST),
                                         self.node(K.ARGUMENT))
            for source, dest, kind, position in (
                (call, target, 2, 0), (call, arguments, 1, 1),
                (arguments, argument, 1, 0), (argument, definition, 2, 0),
                (argument, value, 1, 1),
            ):
                self.edge(source, dest, kind, position)
            return call, argument

        base_arguments = []
        for index, (_, parameter, body, ghost, ghost_arg) in enumerate(functions):
            target, target_parameter, *_ = functions[(index + 1) % len(functions)]
            condition = self.call("equal_int64", ("equal_left_argument", "equal_right_argument"),
                                  (argument_value(parameter), self.constant(0)))
            then, otherwise = self.node(K.BLOCK), self.node(K.BLOCK)
            base_return, base_argument = invoke(ghost, ghost_arg, self.constant(0))
            base_arguments.append(base_argument)
            self.edge(then, base_return, 1, 0)
            branch = self.call("if_then_else",
                               ("if_condition_argument", "if_then_argument", "if_else_argument"),
                               (condition, then, otherwise), control=True)
            decrement = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                  (argument_value(parameter), self.constant(-1)))
            recursive_call, recursive_argument = invoke(target, target_parameter, decrement)
            increment = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                  (self.constant(1), recursive_call))
            final_return, _ = invoke(ghost, ghost_arg, increment)
            self.edge(body, branch, 1, 0)
            self.edge(body, final_return, 1, 1)

        initial = self.constant(5)
        entry_call, entry_argument = invoke(functions[0][0], functions[0][1], initial)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (entry_call, self.base + 13))
        return functions, initial, base_arguments, recursive_argument, entry_argument

    @unittest.skipUnless(CC, "C compiler required")
    def test_direct_and_mutual_recursion_execute_and_propagate_errors(self):
        for mutual in (False, True):
            with self.subTest(mutual=mutual):
                if mutual:
                    self.path = self.root / "mutual.sqlite"
                    create_example(self.path)
                    self.next_id = self.base + 100
                    self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                _, initial, base_arguments, _, _ = self.recursive_program(mutual)
                self.assertEqual(self.run_program(), "5\n")
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE integer_constants SET value = 0 WHERE node_id = ?", (initial,))
                self.assertEqual(self.run_program(), "0\n")
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                overflow = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                     (self.constant(2**63 - 1), self.constant(1)))
                self.persist()
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE integer_constants SET value = 5 WHERE node_id = ?", (initial,))
                    conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                 (overflow, base_arguments[1 if mutual else 0]))
                source, binary = self.root / "overflow.c", self.root / "overflow"
                source.write_text(compile_c(self.path), encoding="utf-8")
                subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                                str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
                result = subprocess.run([str(binary)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("int64 overflow", result.stderr)
                self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
                attempt, catches, clause = (self.node(K.TRY_CATCH_FINALLY),
                                            self.node(K.CATCH_LIST), self.node(K.CATCH))
                self.builtins.add((BUILTINS["overflow_exception"], K.EXCEPTION_TYPE))
                with closing(sqlite3.connect(self.path)) as conn:
                    entry_call = conn.execute(
                        "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1",
                        (self.base + 13,),
                    ).fetchone()[0]
                for source_id, target_id, kind, position in (
                    (attempt, entry_call, 1, 0), (attempt, catches, 1, 1),
                    (attempt, self.constant(0), 1, 2), (catches, clause, 1, 0),
                    (clause, BUILTINS["overflow_exception"], 2, 0),
                    (clause, self.constant(42), 1, 1),
                ):
                    self.edge(source_id, target_id, kind, position)
                self.persist()
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                 (attempt, self.base + 13))
                self.assertEqual(self.run_program(), "42\n")

    def test_recursive_call_still_checks_arguments(self):
        functions, _, _, argument, _ = self.recursive_program(mutual=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (functions[1][1], argument))
        with self.assertRaisesRegex(CompileError, "wrong definition"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_recursive_text_result_and_typed_arguments(self):
        functions, _, base_arguments, recursive_argument, _ = self.recursive_program()
        function, parameter, body, _, ghost_arg = functions[0]
        text = self.next_id
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (text, K.TEXT_CONSTANT))
            conn.execute("INSERT INTO text_constants VALUES (?, ?)", (text, "recursive"))
            return_def = conn.execute(
                "SELECT d.target_id FROM edges f JOIN edges p ON p.source_id = f.target_id "
                "JOIN edges d ON d.source_id = p.target_id WHERE f.source_id = ? "
                "AND f.position = 0 AND p.position = 0", (function,)
            ).fetchone()[0]
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id IN (?, ?) AND kind = 2",
                         (BUILTINS["text_type"], return_def, ghost_arg))
            conn.execute("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                         (BUILTINS["text_type"], K.BUILTIN_TYPE))
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (text, base_arguments[0]))
            recursive_call = conn.execute(
                "SELECT c.source_id FROM edges a JOIN edges c ON c.target_id = a.source_id "
                "WHERE a.target_id = ? AND c.kind = 1", (recursive_argument,)
            ).fetchone()[0]
            final_argument = conn.execute(
                "SELECT a.target_id FROM edges b JOIN edges c ON c.source_id = b.target_id "
                "JOIN edges a ON a.source_id = c.target_id "
                "WHERE b.source_id = ? AND b.position = 1 AND c.kind = 1", (body,)
            ).fetchone()[0]
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (recursive_call, final_argument))
            conn.execute("UPDATE metadata SET library_id = 1234")
            conn.execute("INSERT INTO public_functions (node_id, external_id) VALUES (?, 77)",
                         (function,))
        source, binary = self.root / "text.c", self.root / "text"
        source.write_text(
            compile_library(self.path)[0]
            + '\nint main(void) { gubid_text result; '
              'return gubid_lib_1234_fn_77(5, &result) || result.length != 9 '
              '|| result.data[0] != \'r\' || result.data[8] != \'e\'; }\n',
            encoding="utf-8",
        )
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        subprocess.run([str(binary)], capture_output=True, text=True, check=True)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_recursive_function_in_static_and_shared_libraries(self):
        self.recursive_program(mutual=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET library_id = 1234")
            conn.execute("INSERT INTO public_functions (node_id, external_id) VALUES (?, 77)",
                         (self.base,))
        consumer = self.root / "consumer.sqlite"
        create_consumer_example(consumer, library_id=1234, external_id=77)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"recursive-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                _, executable = build(consumer, f"recursive-consumer-{linkage}", cc=CC,
                                      output_root=self.root / "build", libraries=[manifest])
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout, "5\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_control_example(self):
        create_control_example(self.root / "control.sqlite")
        self.path = self.root / "control.sqlite"
        self.assertEqual(self.run_program(), "4\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_signed_comparisons_cover_boundaries_and_equal_values(self):
        operations = ("less", "less_equal", "equal", "not_equal", "greater", "greater_equal")
        calls = {}
        for operation in operations:
            for left, right in ((-(2**63), 2**63 - 1), (42, 42)):
                calls[(operation, left, right)] = self.call(
                    f"{operation}_int64",
                    (f"{operation}_left_argument", f"{operation}_right_argument"),
                    (self.constant(left), self.constant(right)),
                )
        self.persist()
        compare = {
            "less": lambda a, b: a < b, "less_equal": lambda a, b: a <= b,
            "equal": lambda a, b: a == b, "not_equal": lambda a, b: a != b,
            "greater": lambda a, b: a > b, "greater_equal": lambda a, b: a >= b,
        }
        for (operation, left, right), call in calls.items():
            with self.subTest(operation=operation, left=left, right=right):
                with closing(sqlite3.connect(self.path)) as conn, conn:
                    conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                                 (call, self.base + 13))
                self.assertEqual(self.run_program(), f"{int(compare[operation](left, right))}\n")

    def loop_parts(self):
        with closing(sqlite3.connect(self.path)) as conn:
            loop = conn.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 2",
                (BUILTINS["while_loop"],),
            ).fetchone()[0]
            args = conn.execute("SELECT target_id FROM edges WHERE source_id = ? AND kind = 1",
                                (loop,)).fetchone()[0]
            return [row[0] for row in conn.execute(
                "SELECT value.target_id FROM edges item "
                "JOIN edges value ON value.source_id = item.target_id AND value.kind = 1 "
                "WHERE item.source_id = ? ORDER BY item.position", (args,))]

    def wrap_loop_in_cleanup(self):
        _, body, break_ghost, continue_ghost = self.loop_parts()
        with closing(sqlite3.connect(self.path)) as conn:
            argument = conn.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 1", (body,)
            ).fetchone()[0]
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        wrapper, final = self.node(K.BLOCK), self.node(K.BLOCK)
        scope = self.call("scoped_cleanup", ("scoped_body_argument", "scoped_finally_argument"),
                          (body, final), control=True)
        self.edge(wrapper, scope, 1, 0)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (wrapper, argument))
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        return body, final, break_ghost, continue_ghost

    def wrap_loop_in_try(self):
        _, body, break_ghost, continue_ghost = self.loop_parts()
        with closing(sqlite3.connect(self.path)) as conn:
            argument = conn.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 1", (body,)
            ).fetchone()[0]
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        wrapper, final, handler, fallback = (self.node(K.BLOCK) for _ in range(4))
        catches, first, second = self.node(K.CATCH_LIST), self.node(K.CATCH), self.node(K.CATCH)
        self.builtins.update((BUILTINS[name], K.EXCEPTION_TYPE)
                             for name in ("io_exception", "exception", "other_io_exception", "overflow_exception"))
        for index, (clause, caught, block) in enumerate(
                ((first, "io_exception", handler), (second, "exception", fallback))):
            self.edge(catches, clause, 1, index)
            self.edge(clause, BUILTINS[caught], 2, 0)
            self.edge(clause, block, 1, 1)
        scope = self.call("try_statement", ("try_body_argument", "try_catches_argument",
                                            "try_finally_argument"), (body, catches, final), control=True)
        self.edge(wrapper, scope, 1, 0)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1", (wrapper, argument))
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        return body, final, handler, fallback, break_ghost, continue_ghost

    def ghost_call(self, target):
        call, args = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST)
        self.edge(call, target, 2, 0)
        self.edge(call, args, 1, 1)
        return call

    def assign(self, variable, value):
        assignment = self.node(K.VARIABLE_ASSIGNMENT)
        self.edge(assignment, variable, 2, 0)
        self.edge(assignment, value, 1, 1)
        return assignment

    def for_program(self):
        total, index = self.node(K.VARIABLE), self.node(K.VARIABLE)
        total_definition, index_definition = self.node(K.VARIABLE_DEFINITION), self.node(K.VARIABLE_DEFINITION)
        for variable, definition in ((total, total_definition), (index, index_definition)):
            self.edge(variable, BUILTINS["int64_type"], 2, 0)
            self.edge(definition, variable, 1, 0)
            self.edge(definition, self.constant(0), 1, 1)

        def add_to(variable, number):
            addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                 (self.reference(variable), self.constant(number)))
            return self.assign(variable, addition)

        before, after, body, stop, otherwise = (self.node(K.BLOCK) for _ in range(5))
        self.edge(before, index_definition, 1, 0)
        self.edge(before, add_to(total, 1000), 1, 1)
        self.edge(after, add_to(index, 1), 1, 0)
        self.edge(after, add_to(total, 100), 1, 1)
        limit = self.constant(4)
        condition = self.call("less_int64", ("less_left_argument", "less_right_argument"),
                              (self.reference(index), limit))
        test = self.call("equal_int64", ("equal_left_argument", "equal_right_argument"),
                         (self.reference(index), self.constant(1)))
        break_ghost, continue_ghost = self.ghost(), self.ghost()
        transfer = self.ghost_call(continue_ghost)
        self.edge(stop, transfer, 1, 0)
        branch = self.call("if_then_else",
                           ("if_condition_argument", "if_then_argument", "if_else_argument"),
                           (test, stop, otherwise), control=True)
        self.edge(body, add_to(total, 1), 1, 0)
        self.edge(body, branch, 1, 1)
        self.edge(body, add_to(total, 10), 1, 2)
        loop = self.call("for_loop",
                         ("for_before_argument", "for_after_argument", "for_condition_argument",
                          "for_body_argument", "for_break_argument", "for_continue_argument"),
                         (before, after, condition, body, break_ghost, continue_ghost), control=True)
        final = self.reference(total)
        index_outside = self.reference(index)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                         (self.base + 5, self.base + 11))
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (final, self.base + 13))
            conn.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, ?)",
                             [(self.base + 5, total_definition, 0), (self.base + 5, loop, 1)])
        return limit, transfer, break_ghost, continue_ghost, index_outside, final, total, body, after

    @unittest.skipUnless(CC, "C compiler required")
    def test_for_loop_initialization_continue_break_and_scope(self):
        limit, transfer, break_ghost, continue_ghost, index_outside, final, _, _, _ = self.for_program()
        self.assertEqual(self.run_program(), "1434\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (break_ghost, transfer))
        self.assertEqual(self.run_program(), "1112\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 0 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "1000\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 8")
        with self.assertRaisesRegex(CompileError, "registry version 9"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 9")
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (index_outside, self.base + 13))
        with self.assertRaisesRegex(CompileError, "out.of.scope"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (final, self.base + 13))
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (continue_ghost, transfer))

    @unittest.skipUnless(CC, "C compiler required")
    def test_for_loop_cleanup_runs_before_break_and_continue(self):
        _, transfer, break_ghost, _, _, _, total, body, _ = self.for_program()
        with closing(sqlite3.connect(self.path)) as conn:
            argument = conn.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 1", (body,)
            ).fetchone()[0]
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        wrapper, final = self.node(K.BLOCK), self.node(K.BLOCK)
        scope = self.call("scoped_cleanup", ("scoped_body_argument", "scoped_finally_argument"),
                          (body, final), control=True)
        self.edge(wrapper, scope, 1, 0)
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(total), self.constant(10000)))
        self.edge(final, self.assign(total, addition), 1, 0)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1", (wrapper, argument))
        self.assertEqual(self.run_program(), "41434\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (break_ghost, transfer))
        self.assertEqual(self.run_program(), "21112\n")

    def test_for_loop_ghosts_are_not_in_scope_in_after_block(self):
        _, transfer, _, _, _, _, _, _, after = self.for_program()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 2)",
                         (after, transfer))
        with self.assertRaisesRegex(CompileError, "out of scope"):
            compile_c(self.path)

    def test_for_loop_requires_distinct_break_and_continue_ghosts(self):
        _, _, break_ghost, _, _, _, _, _, _ = self.for_program()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            argument = conn.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 2",
                (BUILTINS["for_continue_argument"],)
            ).fetchone()[0]
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (break_ghost, argument))
        with self.assertRaisesRegex(CompileError, "must be distinct"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_for_loop_nested_loop_uses_innermost_ghosts(self):
        _, _, outer_break, _, _, _, _, body, _ = self.for_program()
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        inner_body = self.node(K.BLOCK)
        inner_break, inner_continue = self.ghost(), self.ghost()
        transfer = self.ghost_call(inner_break)
        self.edge(inner_body, transfer, 1, 0)
        inner = self.call("while_loop",
                          ("while_condition_argument", "while_body_argument",
                           "while_break_argument", "while_continue_argument"),
                          (self.constant(1), inner_body, inner_break, inner_continue), control=True)
        self.edge(body, inner, 1, -1)
        self.persist()
        self.assertEqual(self.run_program(), "1434\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (outer_break, transfer))
        with self.assertRaisesRegex(CompileError, "out of scope"):
            compile_c(self.path)

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_for_loop_executes_through_static_and_shared_libraries(self):
        self.for_program()
        set_library_id(self.path, 100)
        export_function(self.path, self.base, 7)
        consumer = self.root / "consumer.sqlite"
        create_consumer_example(consumer)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"for-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                _, executable = build(consumer, f"for-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "build", libraries=[manifest], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True, timeout=10)
                self.assertEqual(result.stdout, "1434\n")

    @unittest.skipUnless(MINGW, "Windows cross-compiler required")
    def test_for_loop_windows_cross_build(self):
        self.for_program()
        _, executable = build(self.path, "for-windows", cc=MINGW, windows=True,
                              output_root=self.root / "build")
        self.assertEqual(executable.read_bytes()[:2], b"MZ")

    @unittest.skipUnless(CC, "C compiler required")
    def test_for_loop_after_errors_propagate_only_after_an_iteration(self):
        limit, _, _, _, _, _, _, _, after = self.for_program()
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        self.builtins.add((BUILTINS["exception"], K.EXCEPTION_TYPE))
        throwing, variable, declaration = self.node(K.THROW), self.node(K.VARIABLE), self.node(K.VARIABLE_DEFINITION)
        self.edge(throwing, BUILTINS["exception"], 2, 0)
        self.edge(throwing, BUILTINS["int64_type"], 2, 1)
        self.edge(variable, BUILTINS["int64_type"], 2, 0)
        self.edge(declaration, variable, 1, 0)
        self.edge(declaration, throwing, 1, 1)
        self.edge(after, declaration, 1, 2)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 0 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "1000\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 1 WHERE node_id = ?", (limit,))
        source, binary = self.root / "for-error.c", self.root / "for-error"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 6", result.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_loop_reevaluates_condition_and_branch_returns_early(self):
        _, _, _, limit, _, _ = self.program()
        self.assertEqual(self.run_program(), "42\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 3 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "3\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 0 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "0\n")
    def test_scope_and_registry_version_are_checked(self):
        variable, definition, _, _, final_value, then = self.program()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 4")
        with self.assertRaisesRegex(CompileError, "registry version 5"):
            compile_c(self.path)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 5")
            conn.execute("DELETE FROM edges WHERE source_id = ? AND target_id = ?",
                         (self.base + 5, definition))
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 1)",
                         (then, definition))
        with self.assertRaisesRegex(CompileError, "out-of-scope variable") as failure:
            compile_c(self.path)
        self.assertIn(f"variable {variable}", str(failure.exception))
        self.assertNotEqual(variable, final_value)

    def test_use_before_declaration_is_rejected(self):
        self.program()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET position = -1 WHERE source_id = ? AND position = 1",
                         (self.base + 5,))
        with self.assertRaisesRegex(CompileError, "out-of-scope variable"):
            compile_c(self.path)

    def test_inner_variable_does_not_escape_its_block(self):
        _, _, _, _, final_value, then = self.program()
        inner, definition, initializer = self.next_id, self.next_id + 1, self.next_id + 2
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (inner, K.VARIABLE), (definition, K.VARIABLE_DEFINITION),
                (initializer, K.INTEGER_CONSTANT),
            ])
            conn.execute("INSERT INTO integer_constants VALUES (?, 9)", (initializer,))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(then, definition, 1, -1), (definition, inner, 1, 0),
                 (definition, initializer, 1, 1), (inner, BUILTINS["int64_type"], 2, 0)],
            )
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ?",
                         (inner, final_value))
        with self.assertRaisesRegex(CompileError, "out-of-scope variable"):
            compile_c(self.path)

    def test_assignment_type_is_checked(self):
        _, _, assignment, _, _, _ = self.program()
        text = self.next_id
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (text, K.TEXT_CONSTANT), (BUILTINS["text_type"], K.BUILTIN_TYPE),
            ])
            conn.execute("INSERT INTO text_constants VALUES (?, 'wrong type')", (text,))
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (text, assignment))
        with self.assertRaisesRegex(CompileError, "incompatible type") as failure:
            compile_c(self.path)
        self.assertIn(f"Assignment {assignment}", str(failure.exception))
        self.assertIn(f"expression {text}", str(failure.exception))
        self.assertIn(f"expected type {BUILTINS['int64_type']}, got {BUILTINS['text_type']}",
                      str(failure.exception))

    @unittest.skipUnless(CC, "C compiler required")
    def test_unchosen_branch_does_not_raise(self):
        _, _, _, limit, _, then = self.program()
        throwing = self.next_id
        with closing(sqlite3.connect(self.path)) as conn, conn:
            early_call = conn.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1", (then,)
            ).fetchone()[0]
            early_arg = conn.execute(
                "SELECT a.target_id FROM edges c JOIN edges a ON a.source_id = c.target_id "
                "WHERE c.source_id = ? AND c.kind = 1 AND a.kind = 1", (early_call,)
            ).fetchone()[0]
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (throwing, K.THROW), (BUILTINS["exception"], K.EXCEPTION_TYPE),
            ])
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(throwing, BUILTINS["exception"], 2, 0),
                 (throwing, BUILTINS["int64_type"], 2, 1)],
            )
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (throwing, early_arg))
            conn.execute("UPDATE integer_constants SET value = 0 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "0\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE integer_constants SET value = 4 WHERE node_id = ?", (limit,))
        source, binary = self.root / "throws.c", self.root / "throws"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("exception 6", result.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_loop_ghosts_break_and_continue(self):
        self.program()
        _, body, break_ghost, continue_ghost = self.loop_parts()
        call, args = self.next_id, self.next_id + 1
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                             [(call, K.FUNCTION_CALL), (args, K.ARGUMENT_LIST)])
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(body, call, 1, 1), (call, break_ghost, 2, 0), (call, args, 1, 1)],
            )
        self.assertEqual(self.run_program(), "1\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (continue_ghost, call))
        self.assertEqual(self.run_program(), "42\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("DELETE FROM edges WHERE source_id = ? AND target_id = ?", (body, call))
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, -1)",
                         (self.base + 5, call))
        with self.assertRaisesRegex(CompileError, "out of scope"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_loop_condition_catches_exception_and_runs_finally(self):
        self.program()
        condition, _, _, _ = self.loop_parts()
        attempt, catches, clause, throwing, fallback, final = range(self.next_id, self.next_id + 6)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (attempt, K.TRY_CATCH_FINALLY), (catches, K.CATCH_LIST), (clause, K.CATCH),
                (throwing, K.THROW), (fallback, K.INTEGER_CONSTANT), (final, K.INTEGER_CONSTANT),
                (BUILTINS["exception"], K.EXCEPTION_TYPE),
            ])
            conn.executemany("INSERT INTO integer_constants VALUES (?, ?)", [(fallback, 0), (final, 7)])
            conn.execute("UPDATE edges SET target_id = ? WHERE target_id = ? AND kind = 1",
                         (attempt, condition))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, throwing, 1, 0), (attempt, catches, 1, 1), (attempt, final, 1, 2),
                 (catches, clause, 1, 0), (clause, BUILTINS["exception"], 2, 0),
                 (clause, fallback, 1, 1), (throwing, BUILTINS["exception"], 2, 0),
                 (throwing, BUILTINS["int64_type"], 2, 1)],
            )
        self.assertEqual(self.run_program(), "0\n")
        final_throw = self.next_id + 6
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (final_throw, K.THROW), (BUILTINS["overflow_exception"], K.EXCEPTION_TYPE),
            ])
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 2",
                         (final_throw, attempt))
            conn.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(final_throw, BUILTINS["overflow_exception"], 2, 0),
                 (final_throw, BUILTINS["int64_type"], 2, 1)],
            )
        source, binary = self.root / "finally.c", self.root / "finally"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        run = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("int64 overflow", run.stderr)
    @unittest.skipUnless(CC, "C compiler required")
    def test_scoped_cleanup_runs_on_break_and_continue(self):
        variable, _, _, limit, _, _ = self.program()
        body, final, break_ghost, continue_ghost = self.wrap_loop_in_cleanup()
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        assignment = self.assign(variable, addition)
        self.edge(final, assignment, 1, 0)
        transfer = self.ghost_call(break_ghost)
        self.edge(body, transfer, 1, 1)
        self.persist()
        self.assertEqual(self.run_program(), "2\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (continue_ghost, transfer))
            conn.execute("UPDATE integer_constants SET value = 3 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "42\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 5")
        with self.assertRaisesRegex(CompileError, "registry version 6"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_scoped_cleanup_normal_exit_and_nested_unwind(self):
        variable, _, _, _, _, _ = self.program()
        body, final, break_ghost, _ = self.wrap_loop_in_cleanup()
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        self.edge(final, self.assign(variable, addition), 1, 0)
        self.persist()
        self.assertEqual(self.run_program(), "42\n")

        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        inner, inner_final = self.node(K.BLOCK), self.node(K.BLOCK)
        scope = self.call("scoped_cleanup", ("scoped_body_argument", "scoped_finally_argument"),
                          (inner, inner_final), control=True)
        self.edge(body, scope, 1, 0)
        self.edge(inner, self.ghost_call(break_ghost), 1, 1)
        self.edge(inner_final, self.assign(variable, self.constant(2)), 1, 0)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET source_id = ? WHERE source_id = ? AND kind = 1",
                         (inner, body))
        self.persist()
        self.assertEqual(self.run_program(), "3\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_handles_errors_and_runs_finally(self):
        variable, _, _, _, _, _ = self.program()
        body, final, handler, fallback, _, _ = self.wrap_loop_in_try()
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        self.edge(final, self.assign(variable, addition), 1, 0)
        self.edge(handler, self.assign(variable, self.constant(10)), 1, 0)
        self.edge(fallback, self.assign(variable, self.constant(20)), 1, 0)
        throwing = self.node(K.THROW)
        self.edge(throwing, BUILTINS["other_io_exception"], 2, 0)
        self.edge(throwing, BUILTINS["int64_type"], 2, 1)
        call = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                         (throwing, self.constant(0)))
        self.persist()
        self.assertEqual(self.run_program(), "42\n")
        if MINGW:
            source, binary = self.root / "statement-try-win.c", self.root / "statement-try-win.exe"
            source.write_text(compile_c(self.path), encoding="utf-8")
            subprocess.run([MINGW, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                            str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 1)",
                         (body, call))
        self.assertEqual(self.run_program(), "11\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2 AND position = 0",
                         (BUILTINS["overflow_exception"], throwing))
        self.assertEqual(self.run_program(), "21\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE metadata SET language_version = 12")
        with self.assertRaisesRegex(CompileError, "registry version 13"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_finally_runs_for_loop_transfers(self):
        variable, _, _, limit, _, _ = self.program()
        body, final, _, _, break_ghost, continue_ghost = self.wrap_loop_in_try()
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        self.edge(final, self.assign(variable, addition), 1, 0)
        transfer = self.ghost_call(break_ghost)
        self.edge(body, transfer, 1, 1)
        self.persist()
        self.assertEqual(self.run_program(), "2\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                         (continue_ghost, transfer))
            conn.execute("UPDATE integer_constants SET value = 3 WHERE node_id = ?", (limit,))
        self.assertEqual(self.run_program(), "42\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_handler_and_finally_errors_replace_prior_error(self):
        self.program()
        body, final, handler, _, _, _ = self.wrap_loop_in_try()
        first, second, last = (self.node(K.THROW) for _ in range(3))
        self.builtins.add((BUILTINS["binary_format_exception"], K.EXCEPTION_TYPE))
        for node, exception in ((first, "other_io_exception"), (second, "binary_format_exception"),
                                (last, "overflow_exception")):
            self.edge(node, BUILTINS[exception], 2, 0)
            self.edge(node, BUILTINS["int64_type"], 2, 1)
        for block, node, position in ((body, first, 1), (handler, second, 0)):
            call = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (node, self.constant(0)))
            self.edge(block, call, 1, position)
        final_call = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                               (last, self.constant(0)))
        self.persist()
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            self.run_program()
        self.assertIn("exception 17", raised.exception.stderr)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 0)",
                         (final, final_call))
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            self.run_program()
        self.assertIn("int64 overflow", raised.exception.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_runs_finally_on_return(self):
        variable, _, _, _, _, _ = self.program()
        body, final, _, _, _, _ = self.wrap_loop_in_try()
        return_call, args, arg = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST), self.node(K.ARGUMENT)
        self.edge(body, return_call, 1, 1)
        self.edge(return_call, self.base + 6, 2, 0)
        self.edge(return_call, args, 1, 1)
        self.edge(args, arg, 1, 0)
        self.edge(arg, self.base + 10, 2, 0)
        self.edge(arg, self.reference(variable), 1, 1)
        throwing = self.node(K.THROW)
        self.edge(throwing, BUILTINS["overflow_exception"], 2, 0)
        self.edge(throwing, BUILTINS["int64_type"], 2, 1)
        call = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                         (throwing, self.constant(0)))
        self.persist()
        self.assertEqual(self.run_program(), "1\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 0)",
                         (final, call))
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            self.run_program()
        self.assertIn("int64 overflow", raised.exception.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_try_statement_handler_transfer_and_unmatched_error(self):
        variable, _, _, _, _, _ = self.program()
        body, final, handler, _, break_ghost, _ = self.wrap_loop_in_try()
        throwing = self.node(K.THROW)
        self.edge(throwing, BUILTINS["other_io_exception"], 2, 0)
        self.edge(throwing, BUILTINS["int64_type"], 2, 1)
        call = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                         (throwing, self.constant(0)))
        self.edge(body, call, 1, 1)
        self.edge(handler, self.ghost_call(break_ghost), 1, 0)
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        self.edge(final, self.assign(variable, addition), 1, 0)
        self.persist()
        self.assertEqual(self.run_program(), "2\n")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "UPDATE edges SET target_id = ? WHERE source_id IN "
                "(SELECT id FROM raw_nodes WHERE kind = ?) AND kind = 2 AND position = 0",
                (BUILTINS["overflow_exception"], int(K.CATCH)))
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            self.run_program()
        self.assertIn("exception 12", raised.exception.stderr)

    def test_try_statement_rejects_control_transfer_in_finally(self):
        self.program()
        _, final, _, _, break_ghost, _ = self.wrap_loop_in_try()
        self.edge(final, self.ghost_call(break_ghost), 1, 0)
        self.persist()
        with self.assertRaisesRegex(CompileError, "cleanup"):
            compile_c(self.path)

    @unittest.skipUnless(CC, "C compiler required")
    def test_nested_try_statement_unwinds_both_finally_blocks(self):
        variable, _, _, _, _, _ = self.program()
        body, final, handler, _, break_ghost, _ = self.wrap_loop_in_try()
        inner_body, inner_handler, inner_final = (self.node(K.BLOCK) for _ in range(3))
        catches, catch = self.node(K.CATCH_LIST), self.node(K.CATCH)
        self.edge(catches, catch, 1, 0)
        self.edge(catch, BUILTINS["overflow_exception"], 2, 0)
        self.edge(catch, inner_handler, 1, 1)
        inner = self.call("try_statement", ("try_body_argument", "try_catches_argument",
                                            "try_finally_argument"),
                          (inner_body, catches, inner_final), control=True)
        self.edge(handler, inner, 1, 0)
        for block, exception, position in ((body, "other_io_exception", 1),
                                           (inner_body, "overflow_exception", 0)):
            throwing = self.node(K.THROW)
            self.edge(throwing, BUILTINS[exception], 2, 0)
            self.edge(throwing, BUILTINS["int64_type"], 2, 1)
            self.edge(block, self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                       (throwing, self.constant(0))), 1, position)
        self.edge(inner_handler, self.ghost_call(break_ghost), 1, 0)
        for block, increment in ((inner_final, 10), (final, 100)):
            value = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                              (self.reference(variable), self.constant(increment)))
            self.edge(block, self.assign(variable, value), 1, 0)
        self.persist()
        self.assertEqual(self.run_program(), "111\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_try_statement_executes_through_static_and_shared_libraries(self):
        variable, _, _, _, _, _ = self.program()
        body, final, handler, _, _, _ = self.wrap_loop_in_try()
        throwing = self.node(K.THROW)
        self.edge(throwing, BUILTINS["other_io_exception"], 2, 0)
        self.edge(throwing, BUILTINS["int64_type"], 2, 1)
        self.edge(body, self.call("add_int64", ("add_left_argument", "add_right_argument"),
                                  (throwing, self.constant(0))), 1, 1)
        self.edge(handler, self.assign(variable, self.constant(10)), 1, 0)
        addition = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                             (self.reference(variable), self.constant(1)))
        self.edge(final, self.assign(variable, addition), 1, 0)
        self.persist()
        set_library_id(self.path, 100)
        export_function(self.path, self.base, 7)
        consumer = self.root / "try-consumer.sqlite"
        create_consumer_example(consumer)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, _, _, manifest = build_library(self.path, f"try-{linkage}", cc=CC, ar=AR,
                                                   output_root=self.root / "build", linkage=linkage)
                _, executable = build(consumer, f"try-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "build", libraries=[manifest], linkage=linkage)
                self.assertEqual(subprocess.run([str(executable)], capture_output=True, text=True,
                                                check=True).stdout, "11\n")

    def test_control_transfer_from_cleanup_is_rejected(self):
        self.program()
        _, final, break_ghost, _ = self.wrap_loop_in_cleanup()
        self.edge(final, self.ghost_call(break_ghost), 1, 0)
        self.persist()
        with self.assertRaisesRegex(CompileError, "cleanup"):
            compile_c(self.path)

    @unittest.skipUnless(CC and shutil.which("ar"), "C compiler and archiver required")
    def test_scoped_cleanup_runs_before_return(self):
        variable, _, _, _, _, _ = self.program()
        body, final, _, _ = self.wrap_loop_in_cleanup()
        return_call, args, arg = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST), self.node(K.ARGUMENT)
        self.edge(body, return_call, 1, 1)
        self.edge(return_call, self.base + 6, 2, 0)
        self.edge(return_call, args, 1, 1)
        self.edge(args, arg, 1, 0)
        self.edge(arg, self.base + 10, 2, 0)
        self.edge(arg, self.reference(variable), 1, 1)
        self.persist()
        graph = GraphBuilder(self.path, initialize=False)
        destination = self.root / "cleanup.txt"
        path = graph.new(K.TEXT_CONSTANT, str(destination))
        content = graph.new(K.TEXT_CONSTANT, "released")
        write = graph.call(2, [path, content], library_id=2)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 1, 0)",
                         (final, write))
        _, executable = build(self.path, "cleanup-return", cc=CC, output_root=self.root / "build")
        run = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
        self.assertEqual(run.stdout, "1\n")
        self.assertEqual(destination.read_text(), "released")
        destination.unlink()
        throwing = graph.new(K.THROW)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                         (BUILTINS["other_io_exception"], K.EXCEPTION_TYPE))
            conn.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, 2, ?)",
                             [(throwing, BUILTINS["other_io_exception"], 0),
                              (throwing, BUILTINS["int64_type"], 1)])
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                         (throwing, arg))
        _, executable = build(self.path, "cleanup-body-error", cc=CC, output_root=self.root / "build")
        run = subprocess.run([str(executable)], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("exception 12", run.stderr)
        self.assertEqual(destination.read_text(), "released")

    @unittest.skipUnless(CC, "C compiler required")
    def test_cleanup_exception_replaces_body_exception(self):
        self.program()
        body, final, _, _ = self.wrap_loop_in_cleanup()
        body_throw, final_throw = self.node(K.THROW), self.node(K.THROW)
        self.builtins.update([(BUILTINS["other_io_exception"], K.EXCEPTION_TYPE),
                              (BUILTINS["overflow_exception"], K.EXCEPTION_TYPE)])
        self.edge(body_throw, BUILTINS["other_io_exception"], 2, 0)
        self.edge(body_throw, BUILTINS["int64_type"], 2, 1)
        self.edge(final_throw, BUILTINS["overflow_exception"], 2, 0)
        self.edge(final_throw, BUILTINS["int64_type"], 2, 1)
        first = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                          (body_throw, self.constant(1)))
        second = self.call("add_int64", ("add_left_argument", "add_right_argument"),
                           (final_throw, self.constant(1)))
        self.edge(body, first, 1, 1)
        self.edge(final, second, 1, 0)
        self.persist()
        source, binary = self.root / "scope-error.c", self.root / "scope-error"
        source.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(binary)], capture_output=True, text=True, check=True)
        run = subprocess.run([str(binary)], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("int64 overflow", run.stderr)
        self.nodes, self.edges, self.constants, self.builtins = [], [], [], set()
        return_call, args, arg = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST), self.node(K.ARGUMENT)
        self.edge(return_call, self.base + 6, 2, 0)
        self.edge(return_call, args, 1, 1)
        self.edge(args, arg, 1, 0)
        self.edge(arg, self.base + 10, 2, 0)
        self.edge(arg, self.constant(99), 1, 1)
        self.persist()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
                         (return_call, body, first))
        source2, binary2 = self.root / "scope-return-error.c", self.root / "scope-return-error"
        source2.write_text(compile_c(self.path), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(source2), "-o", str(binary2)], capture_output=True, text=True, check=True)
        run = subprocess.run([str(binary2)], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("int64 overflow", run.stderr)
        self.assertNotIn("99", run.stdout)


if __name__ == "__main__":
    unittest.main()
