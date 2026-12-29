import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.native_build import build_editor
from gubid.store import Store
from scripts.generate_editor import OUTPUT, authoring
from scripts.generate_inspector import build
from test_process import OPERATIONS

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class EditorTests(unittest.TestCase):
    def test_committed_program_is_what_its_generator_authors(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(OUTPUT.read_text(encoding="utf-8"),
                             build(directory, cc=CC, ar=AR, **authoring()))

    def test_sets_intentions_in_a_database_the_python_tools_keep_using(self):
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                                      capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

            editor = build_editor(Path(directory, "editor"), cc=CC, ar=AR)
            gubid("store-init", "program")
            Path(directory, "batch.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                 "operations": OPERATIONS[:1] + [{"op": "ensure_builtins", "ids": [5]}] + OPERATIONS[1:]}),
                encoding="utf-8")
            main = json.loads(gubid("graph-apply", "program", "batch.json").stdout)["aliases"]["main"]

            def edit(node, text):
                done = subprocess.run([editor, "program", "intention", str(node), text], cwd=directory,
                                      capture_output=True)
                return done.returncode, done.stdout.decode(), done.stderr.decode()

            def nodes():
                gubid("store-check", "program")
                destination = Path(directory, "export.sqlite")
                destination.unlink(missing_ok=True)
                gubid("store-export", "program", "export.sqlite")
                connection = sqlite3.connect(destination)
                try:
                    return {node: rest for node, *rest in connection.execute("SELECT * FROM raw_nodes")}
                finally:
                    connection.close()

            expected = nodes()
            # Non-ASCII, empty, chunked and then small again: each replaces the previous record.
            for text in ("Point d'entrée 漢 😀.", "", "long é " * 3000, "Short again."):
                self.assertEqual(edit(main, text), (0, f"Updated intention for node {main}\n", ""))
                expected[main][1] = text
                self.assertEqual(nodes(), expected)

            # The Python tools keep editing the database the editor changed.
            gubid("intention-set", "program", str(main), "Set by Python.")
            self.assertEqual(edit(main, "Set by GUBID."), (0, f"Updated intention for node {main}\n", ""))
            expected[main][1] = "Set by GUBID."
            self.assertEqual(nodes(), expected)

            # More text than the new database has free pages: the editor grows the file first.
            pages = json.loads(gubid("store-check", "program").stdout)["pages"]
            expected[main][1] = "grow " * 26000
            self.assertEqual(edit(main, expected[main][1]), (0, f"Updated intention for node {main}\n", ""))
            self.assertEqual(nodes(), expected)
            self.assertGreater(json.loads(gubid("store-check", "program").stdout)["pages"], pages)

            def files():
                return {path.name: path.read_bytes() for path in Path(directory, "program").iterdir()
                        if path.is_file()}

            before = files()
            self.assertEqual(edit(max(expected) + 1, "x"), (1, "", "No such node\n"))
            self.assertEqual(subprocess.run([editor], capture_output=True).returncode, 2)
            with Store(Path(directory, "program"))._locked():
                self.assertNotEqual(edit(main, "Refused while locked.")[0], 0)
            self.assertEqual(files(), before)


if __name__ == "__main__":
    unittest.main()
