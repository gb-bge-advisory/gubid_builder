import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from gubid.compiler import compile_c
from scripts.make_bootstrap import SEED, seed_files
from tests.store_process import StoreCreator

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class BootstrapTests(unittest.TestCase):
    def test_committed_seed_builds_the_compiler_and_reproduces_itself(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files = seed_files(root / "tool", cc=CC, ar=AR)
            committed = {path.name: path.read_text(encoding="utf-8") for path in SEED.iterdir()}
            self.assertEqual(sorted(committed), sorted(files))
            for name, text in files.items():
                self.assertTrue(committed[name] == text,
                                f"{name} is stale; run python3 scripts/make_bootstrap.py")

            # No Python is involved between the committed C and the compiler it writes.
            seed = root / ("seed.exe" if os.name == "nt" else "seed")
            subprocess.run([CC, "-std=c99", "-O1", "-o", str(seed), "@bootstrap/sources.txt", "-lm"],
                           cwd=ROOT, check=True)
            database = root / "tool" / "compiled-data" / "gubid-compile-program.sqlite"
            directory = root / "database"
            creator = StoreCreator()
            self.addCleanup(creator.close)
            creator.create(database, directory)
            output = root / "compiler.c"
            subprocess.run([str(seed), str(directory), str(output)], check=True, timeout=300)
            self.assertTrue(output.read_text(encoding="utf-8") == compile_c(database),
                            "The seed compiler does not reproduce the C of its own database")


if __name__ == "__main__":
    unittest.main()
