from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import compile_c
from gubid.example import create_example
from gubid.helper import apply_batch
from gubid.interchange import export_json, import_json
from scripts.export_library import library_document
from scripts.generate_page_io import print_document


ROOT = Path(__file__).resolve().parents[1]
CC, AR = shutil.which("cc"), shutil.which("ar")


def run(*arguments):
    # A separate process: loaded database libraries are shared by name within one.
    result = subprocess.run([sys.executable, "-m", "gubid", *map(str, arguments)],
                            text=True, capture_output=True)
    return result.returncode, result.stdout, result.stderr


@unittest.skipUnless(CC and AR and os.name == "posix", "POSIX C toolchain required")
class StoreTests(unittest.TestCase):
    def test_commands_on_database_directory_match_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, store = root / "source.sqlite", root / "program"
            create_example(source)
            self.assertEqual(run("store-create", source, store)[0], 0)
            self.assertEqual(run("compile-c", store)[:2], (0, compile_c(source)))

            with sqlite3.connect(source) as connection:
                constant = connection.execute("SELECT node_id FROM integer_constants WHERE value = 20").fetchone()[0]
            batch = root / "batch.json"
            batch.write_text(json.dumps({
                "format": "gubid-graph-batch", "version": 1, "profile": "executable",
                "operations": [{"op": "constant", "node": constant, "value": 100}]}), encoding="utf-8")

            self.assertEqual(run("graph-apply", "--preview", store, batch)[0], 0)
            self.assertEqual(run("export", store)[:2], (0, export_json(source)))

            code, output, errors = run("graph-apply", store, batch)
            self.assertEqual(code, 0, errors)
            self.assertEqual(json.loads(output), apply_batch(source, json.loads(batch.read_text())))
            self.assertEqual(run("export", store)[:2], (0, export_json(source)))
            self.assertEqual(run("compile-c", store)[:2], (0, compile_c(source)))

            # A rejected batch and a command that writes SQLite leave the database unchanged.
            stored = (store / "code.gubid").read_bytes()
            batch.write_text(json.dumps({
                "format": "gubid-graph-batch", "version": 1,
                "operations": [{"op": "constant", "node": 999999999, "value": 1}]}), encoding="utf-8")
            self.assertEqual(run("graph-apply", store, batch)[0], 2)
            code, _, errors = run("intention-set", store, constant, "x")
            self.assertEqual(code, 2)
            self.assertIn("graph-apply", errors)
            self.assertEqual((store / "code.gubid").read_bytes(), stored)

            self.assertEqual(run("store-create", source, store)[0], 2)
            self.assertEqual((store / "code.gubid").read_bytes(), stored)


class AuthoredLibraryTests(unittest.TestCase):
    def test_authored_library_source_is_its_database_export(self):
        source = ROOT / "gubid/data/stdlib/constant-validation.json"
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "library.sqlite"
            import_json(database, source.read_text(encoding="utf-8"))
            output = io.StringIO()
            with redirect_stdout(output):
                print_document(library_document(database))
        self.assertEqual(output.getvalue(), source.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
