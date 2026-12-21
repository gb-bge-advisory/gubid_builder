from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import CompileError, compile_c
from gubid.build import build
from gubid.database import DEFAULT_LANGUAGE_VERSION, validate
from gubid.example import create_example, create_io_example
from gubid.interchange import export_json, import_json
from gubid.spec import BUILTINS, NodeKind, REGISTRY, RESERVED_NODE_ID_MAX


CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


def add_user_function(database):
    base = RESERVED_NODE_ID_MAX + 1
    (function, proto, returns, return_def, args, block, ghost, ghost_proto,
     ghost_returns, ghost_args, ghost_arg, return_call, return_args, return_arg,
     caller_call, caller_args) = range(base + 20, base + 36)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
            (function, NodeKind.FUNCTION_DEFINITION), (proto, NodeKind.FUNCTION_PROTOTYPE),
            (returns, NodeKind.RETURN_DEFINITIONS_LIST), (return_def, NodeKind.RETURN_DEFINITION),
            (args, NodeKind.ARGUMENT_DEFINITIONS_LIST), (block, NodeKind.BLOCK),
            (ghost, NodeKind.GHOST_FUNCTION), (ghost_proto, NodeKind.FUNCTION_PROTOTYPE),
            (ghost_returns, NodeKind.RETURN_DEFINITIONS_LIST),
            (ghost_args, NodeKind.ARGUMENT_DEFINITIONS_LIST),
            (ghost_arg, NodeKind.ARGUMENT_DEFINITION), (return_call, NodeKind.FUNCTION_CALL),
            (return_args, NodeKind.ARGUMENT_LIST), (return_arg, NodeKind.ARGUMENT),
            (caller_call, NodeKind.FUNCTION_CALL), (caller_args, NodeKind.ARGUMENT_LIST),
        ])
        connection.execute(
            "UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
            (caller_call, base + 13, base + 14),
        )
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
            [(function, proto, 1, 0), (function, block, 1, 1), (function, ghost, 1, 2),
             (proto, returns, 1, 0), (proto, args, 1, 1), (returns, return_def, 1, 0),
             (return_def, BUILTINS["int64_type"], 2, 0), (ghost, ghost_proto, 1, 0),
             (ghost_proto, ghost_returns, 1, 0), (ghost_proto, ghost_args, 1, 1),
             (ghost_args, ghost_arg, 1, 0), (ghost_arg, BUILTINS["int64_type"], 2, 0),
             (block, return_call, 1, 0), (return_call, ghost, 2, 0),
             (return_call, return_args, 1, 1), (return_args, return_arg, 1, 0),
             (return_arg, ghost_arg, 2, 0), (return_arg, base + 14, 1, 1),
             (caller_call, function, 2, 0), (caller_call, caller_args, 1, 1)],
        )
    return function, return_arg, caller_call


class CompilerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.database = self.root / "example.sqlite"

    def build_and_run(self, left, right):
        create_example(self.database, left, right)
        self.assertEqual(validate(self.database, "executable"), [])
        source = self.root / "program.c"
        binary = self.root / "program"
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)],
            capture_output=True, text=True, check=True,
        )
        return subprocess.run([str(binary)], capture_output=True, text=True, check=False)

    @unittest.skipUnless(CC, "C compiler required")
    def test_user_function_receives_integer_argument(self):
        create_example(self.database)
        function, return_arg, caller_call = add_user_function(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        parameter, value, caller_arg = base + 36, base + 37, base + 38
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (parameter, NodeKind.ARGUMENT_DEFINITION),
                (value, NodeKind.ARGUMENT_VALUE),
                (caller_arg, NodeKind.ARGUMENT),
            ])
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (value, return_arg),
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(base + 24, parameter, 1, 0), (parameter, BUILTINS["int64_type"], 2, 0),
                 (value, parameter, 2, 0), (base + 35, caller_arg, 1, 0),
                 (caller_arg, parameter, 2, 0), (caller_arg, base + 14, 1, 1)],
            )
        source, binary = self.root / "arguments.c", self.root / "arguments"
        source.write_text(compile_c(self.database), encoding="utf-8")
        compiled = subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)], capture_output=True, text=True,
        )
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "42\n")
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (base + 18, return_arg),
            )
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)], capture_output=True, text=True, check=True,
        )
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (value, return_arg),
            )
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (BUILTINS["add_left_argument"], value),
            )
        with self.assertRaisesRegex(CompileError, "out-of-scope definition"):
            compile_c(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (parameter, value),
            )
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (BUILTINS["add_left_argument"], caller_arg),
            )
        with self.assertRaisesRegex(CompileError, "wrong definition"):
            compile_c(self.database)

    @unittest.skipUnless(CC, "C compiler required")
    def test_typed_exception_hierarchy_and_finally_replacement(self):
        create_example(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        attempt, catches, clause, throwing, parent, child, final_throw = range(base + 40, base + 47)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (BUILTINS["exception"], NodeKind.EXCEPTION_TYPE),
                (BUILTINS["overflow_exception"], NodeKind.EXCEPTION_TYPE),
                (attempt, NodeKind.TRY_CATCH_FINALLY), (catches, NodeKind.CATCH_LIST),
                (clause, NodeKind.CATCH), (throwing, NodeKind.THROW),
                (parent, NodeKind.EXCEPTION_TYPE), (child, NodeKind.EXCEPTION_TYPE),
                (final_throw, NodeKind.THROW),
            ])
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (attempt, base + 13),
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, throwing, 1, 0), (attempt, catches, 1, 1),
                 (attempt, base + 19, 1, 2), (catches, clause, 1, 0),
                 (clause, parent, 2, 0), (clause, base + 18, 1, 1),
                 (throwing, child, 2, 0), (throwing, BUILTINS["int64_type"], 2, 1),
                 (parent, BUILTINS["exception"], 2, 0), (child, parent, 2, 0),
                 (final_throw, parent, 2, 0), (final_throw, BUILTINS["int64_type"], 2, 1)],
            )
        source, binary = self.root / "exceptions.c", self.root / "exceptions"
        def run():
            source.write_text(compile_c(self.database), encoding="utf-8")
            compiled = subprocess.run(
                [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                 str(source), "-o", str(binary)], capture_output=True, text=True,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            return subprocess.run([str(binary)], capture_output=True, text=True, check=False)
        result = run()
        self.assertEqual((result.returncode, result.stdout), (0, "20\n"))
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (BUILTINS["overflow_exception"], clause),
            )
        result = run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"exception {child}", result.stderr)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 2",
                (final_throw, attempt),
            )
        result = run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"exception {parent}", result.stderr)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (child, parent),
            )
        with self.assertRaisesRegex(CompileError, "Cyclic exception type hierarchy"):
            compile_c(self.database)

    def test_byte_types_and_errors_require_registry_v4_in_throw(self):
        create_example(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        throwing = base + 50
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = 3")
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (throwing, NodeKind.THROW), (BUILTINS["bytes_type"], NodeKind.BUILTIN_TYPE),
                (BUILTINS["exception"], NodeKind.EXCEPTION_TYPE),
                (BUILTINS["bounds_exception"], NodeKind.EXCEPTION_TYPE),
            ])
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                               (throwing, base + 13))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(throwing, BUILTINS["exception"], 2, 0),
                 (throwing, BUILTINS["bytes_type"], 2, 1)],
            )
        with self.assertRaisesRegex(CompileError, "registry version 4"):
            compile_c(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 0",
                               (BUILTINS["bounds_exception"], throwing))
            connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND position = 1",
                               (BUILTINS["int64_type"], throwing))
        with self.assertRaisesRegex(CompileError, "registry version 4"):
            compile_c(self.database)

    @unittest.skipUnless(CC, "C compiler required")
    def test_overflow_is_catchable_as_its_parent_type(self):
        create_example(self.database, 2**63 - 1, 1)
        base = RESERVED_NODE_ID_MAX + 1
        attempt, catches, clause = range(base + 50, base + 53)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (BUILTINS["exception"], NodeKind.EXCEPTION_TYPE),
                (attempt, NodeKind.TRY_CATCH_FINALLY), (catches, NodeKind.CATCH_LIST),
                (clause, NodeKind.CATCH),
            ])
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (attempt, base + 13),
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, base + 14, 1, 0), (attempt, catches, 1, 1),
                 (attempt, base + 19, 1, 2), (catches, clause, 1, 0),
                 (clause, BUILTINS["exception"], 2, 0), (clause, base + 19, 1, 1)],
            )
        source, binary = self.root / "overflow-catch.c", self.root / "overflow-catch"
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)], capture_output=True, text=True, check=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "1\n")

    @unittest.skipUnless(CC, "C compiler required")
    def test_typed_exception_propagates_through_user_function(self):
        create_example(self.database)
        _, return_arg, caller_call = add_user_function(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        attempt, catches, clause, throwing, error_type = range(base + 45, base + 50)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (BUILTINS["exception"], NodeKind.EXCEPTION_TYPE),
                (attempt, NodeKind.TRY_CATCH_FINALLY), (catches, NodeKind.CATCH_LIST),
                (clause, NodeKind.CATCH), (throwing, NodeKind.THROW),
                (error_type, NodeKind.EXCEPTION_TYPE),
            ])
            for source, target in ((base + 13, attempt), (return_arg, throwing)):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                    (target, source),
                )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(attempt, caller_call, 1, 0), (attempt, catches, 1, 1),
                 (attempt, base + 19, 1, 2), (catches, clause, 1, 0),
                 (clause, BUILTINS["exception"], 2, 0), (clause, base + 18, 1, 1),
                 (throwing, error_type, 2, 0), (throwing, BUILTINS["int64_type"], 2, 1)],
            )
        source, binary = self.root / "propagation.c", self.root / "propagation"
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)], capture_output=True, text=True, check=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "20\n")

    @unittest.skipUnless(CC and AR, "C compiler and archiver required")
    def test_text_passes_through_user_function_to_file_library(self):
        target = self.root / "text-result"
        create_io_example(self.database, str(target), text="é\0🌍")
        _, return_arg, caller_call = add_user_function(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        parameter, value, caller_arg = base + 36, base + 37, base + 38
        with closing(sqlite3.connect(self.database)) as connection, connection:
            writer_call = connection.execute(
                "SELECT source_id FROM edges WHERE target_id = ? AND kind = 2",
                (base + 150,),
            ).fetchone()[0]
            call_args = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1", (writer_call,)
            ).fetchone()[0]
            content_arg = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND position = 1", (call_args,)
            ).fetchone()[0]
            content = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = 1", (content_arg,)
            ).fetchone()[0]
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (parameter, NodeKind.ARGUMENT_DEFINITION), (value, NodeKind.ARGUMENT_VALUE),
                (caller_arg, NodeKind.ARGUMENT),
            ])
            for definition in (base + 23, base + 30):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                    (BUILTINS["text_type"], definition),
                )
            for source, target_id in ((return_arg, value), (content_arg, caller_call)):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                    (target_id, source),
                )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(base + 24, parameter, 1, 0), (parameter, BUILTINS["text_type"], 2, 0),
                 (value, parameter, 2, 0), (base + 35, caller_arg, 1, 0),
                 (caller_arg, parameter, 2, 0), (caller_arg, content, 1, 1)],
            )
        _, binary = build(self.database, "text-call", cc=CC, ar=AR,
                          output_root=self.root / "build")
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "0\n")
        self.assertEqual(target.read_bytes(), "é\0🌍".encode("utf-8"))

    @unittest.skipUnless(CC, "C compiler required")
    def test_example_produces_native_result(self):
        result = self.build_and_run(20, 22)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "42\n", ""))

    @unittest.skipUnless(CC, "C compiler required")
    def test_positive_overflow_is_reported(self):
        result = self.build_and_run(2**63 - 1, 1)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("int64 overflow", result.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_negative_overflow_is_reported(self):
        result = self.build_and_run(-(2**63), -1)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("int64 overflow", result.stderr)

    @unittest.skipUnless(CC, "C compiler required")
    def test_minimum_integer_is_represented_without_c_overflow(self):
        result = self.build_and_run(-(2**63), 0)
        self.assertEqual((result.returncode, result.stdout), (0, f"{-(2**63)}\n"))

    def test_compiler_rejects_tied_positions_and_wrong_argument_definition(self):
        create_example(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET position = 0 WHERE source_id = ? AND target_id = ?",
                (base + 15, base + 17),
            )
        with self.assertRaisesRegex(CompileError, "tied edge positions"):
            compile_c(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET position = 1 WHERE source_id = ? AND target_id = ?",
                (base + 15, base + 17),
            )
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 2",
                (BUILTINS["add_right_argument"], base + 16),
            )
        with self.assertRaisesRegex(CompileError, "wrong definition"):
            compile_c(self.database)

    def test_compiler_rejects_missing_constant_and_inactive_node(self):
        create_example(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("DELETE FROM integer_constants WHERE value = 20")
        with self.assertRaisesRegex(CompileError, "has no value"):
            compile_c(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "INSERT INTO integer_constants VALUES (?, 20)", (RESERVED_NODE_ID_MAX + 19,)
            )
            connection.execute("UPDATE raw_nodes SET activated = 0 WHERE id = ?", (1,))
        with self.assertRaisesRegex(CompileError, "inactive"):
            compile_c(self.database)

    def test_round_trip_retains_executable_program(self):
        create_example(self.database)
        snapshot = export_json(self.database)
        restored = self.root / "restored.sqlite"
        import_json(restored, snapshot)
        self.assertEqual(export_json(restored), snapshot)
        self.assertEqual(compile_c(restored), compile_c(self.database))

    def test_unknown_registry_version_is_rejected(self):
        create_example(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("UPDATE metadata SET language_version = NULL")
        with self.assertRaisesRegex(CompileError, "registry version: None"):
            compile_c(self.database)

    def test_exported_function_is_not_silently_discarded(self):
        create_example(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "INSERT INTO public_functions (node_id) VALUES (?)", (RESERVED_NODE_ID_MAX + 1,)
            )
        with self.assertRaisesRegex(CompileError, "Exported functions"):
            compile_c(self.database)

    def test_registry_ids_are_unique_and_match_database_version(self):
        kinds = [entry["id"] for entry in REGISTRY["kinds"]]
        self.assertEqual(len(kinds), len(set(kinds)))
        self.assertEqual(REGISTRY["language_version"], DEFAULT_LANGUAGE_VERSION)
        builtin_ids = list(BUILTINS.values())
        self.assertEqual(len(builtin_ids), len(set(builtin_ids)))
        self.assertTrue(all(0 < item <= RESERVED_NODE_ID_MAX for item in builtin_ids))

    @unittest.skipUnless(CC, "C compiler required")
    def test_nested_addition_executes_in_order(self):
        create_example(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        nested_call, nested_list, arg1, arg2, constant = range(base + 20, base + 25)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (nested_call, NodeKind.FUNCTION_CALL), (nested_list, NodeKind.ARGUMENT_LIST),
                (arg1, NodeKind.ARGUMENT), (arg2, NodeKind.ARGUMENT),
                (constant, NodeKind.INTEGER_CONSTANT),
            ])
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
                (nested_call, base + 16, base + 18),
            )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(nested_call, BUILTINS["add_int64"], 2, 0), (nested_call, nested_list, 1, 1),
                 (nested_list, arg1, 1, 0), (nested_list, arg2, 1, 1),
                 (arg1, BUILTINS["add_left_argument"], 2, 0), (arg1, base + 18, 1, 1),
                 (arg2, BUILTINS["add_right_argument"], 2, 0), (arg2, constant, 1, 1)],
            )
            connection.execute("INSERT INTO integer_constants VALUES (?, 1)", (constant,))
        source, binary = self.root / "nested.c", self.root / "nested"
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run([CC, "-std=c99", "-O2", str(source), "-o", str(binary)], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "43\n")

    def test_cli_example_and_compile(self):
        for args in (
            ["example", str(self.database), "--user-function"],
            ["compile-c", str(self.database)],
        ):
            result = subprocess.run(
                [sys.executable, "-m", "gubid", *args],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("int main(void)", result.stdout)

    @unittest.skipUnless(CC, "C compiler required")
    def test_user_defined_function_and_overflow_propagation(self):
        create_example(self.database)
        add_user_function(self.database)
        source, binary = self.root / "function.c", self.root / "function"
        for value, expected_code, expected_output in (
            (20, 0, "42\n"), (2**63 - 1, 1, ""),
        ):
            with closing(sqlite3.connect(self.database)) as connection, connection:
                connection.execute(
                    "UPDATE integer_constants SET value = ? WHERE node_id = ?",
                    (value, RESERVED_NODE_ID_MAX + 19),
                )
            source.write_text(compile_c(self.database), encoding="utf-8")
            subprocess.run(
                [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                 str(source), "-o", str(binary)], capture_output=True, text=True, check=True,
            )
            result = subprocess.run([str(binary)], capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode, result.stdout), (expected_code, expected_output))
            if expected_code:
                self.assertIn("int64 overflow", result.stderr)

    def test_recursive_user_functions_are_rejected(self):
        create_example(self.database)
        function, return_arg, caller_call = add_user_function(self.database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                (caller_call, return_arg),
            )
        with self.assertRaisesRegex(CompileError, f"Recursive function call involving node {function}"):
            compile_c(self.database)

    @unittest.skipUnless(CC, "C compiler required")
    def test_user_function_can_be_called_twice_inside_add(self):
        create_example(self.database)
        function, return_arg, caller_call = add_user_function(self.database)
        base = RESERVED_NODE_ID_MAX + 1
        second_call, second_args = base + 36, base + 37
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
                (second_call, NodeKind.FUNCTION_CALL), (second_args, NodeKind.ARGUMENT_LIST),
            ])
            for source, target in (
                (base + 13, base + 14), (return_arg, base + 18),
                (base + 16, caller_call), (base + 17, second_call),
            ):
                connection.execute(
                    "UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                    (target, source),
                )
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(second_call, function, 2, 0), (second_call, second_args, 1, 1)],
            )
        source, binary = self.root / "twice.c", self.root / "twice"
        source.write_text(compile_c(self.database), encoding="utf-8")
        subprocess.run(
            [CC, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), "-o", str(binary)], capture_output=True, text=True, check=True,
        )
        result = subprocess.run([str(binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "40\n")


if __name__ == "__main__":
    unittest.main()
