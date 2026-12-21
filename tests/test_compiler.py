from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import CompileError, compile_c
from gubid.database import DEFAULT_LANGUAGE_VERSION, validate
from gubid.example import create_example
from gubid.interchange import export_json, import_json
from gubid.spec import BUILTINS, NodeKind, REGISTRY, RESERVED_NODE_ID_MAX


CC = shutil.which("cc") or shutil.which("gcc")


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
                "INSERT INTO public_functions VALUES (?)", (RESERVED_NODE_ID_MAX + 1,)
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
        for args in (["example", str(self.database)], ["compile-c", str(self.database)]):
            result = subprocess.run(
                [sys.executable, "-m", "gubid", *args],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("int main(void)", result.stdout)


if __name__ == "__main__":
    unittest.main()
