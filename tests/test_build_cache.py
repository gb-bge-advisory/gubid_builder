"""Tests for the optional compiler-output cache."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from gubid.build_cache import compile_cached


CC = shutil.which("cc") or shutil.which("gcc")


@unittest.skipUnless(CC, "C compiler required")
class BuildCacheTests(unittest.TestCase):
    def test_reuses_only_identical_successful_compilations(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source = directory / "source.c"
            compiled = []
            run = subprocess.run

            def recorded(command, *args, **kwargs):
                if "-c" in command:
                    compiled.append(command)
                return run(command, *args, **kwargs)

            def build(name, text, *flags):
                source.write_text(text, encoding="utf-8")
                output = directory / name
                result = compile_cached([CC, *flags, "-c", str(source), "-o", str(output)],
                                        [source], output)
                return result.returncode, output.read_bytes() if output.exists() else None

            with patch.dict(os.environ, {"GUBID_BUILD_CACHE": str(directory / "cache")}), \
                    patch("subprocess.run", side_effect=recorded):
                first = build("a.o", "int value = 1;\n")
                self.assertEqual(build("b.o", "int value = 1;\n"), first)
                self.assertEqual(len(compiled), 1)
                self.assertNotEqual(build("c.o", "int value = 2;\n"), first)
                build("d.o", "int value = 1;\n", "-O2")
                self.assertEqual(len(compiled), 3)
                for name in ("e.o", "f.o"):
                    self.assertNotEqual(build(name, "int value = ;\n")[0], 0)
                self.assertEqual(len(compiled), 5)

    def test_shared_libraries_are_cached_by_file_name(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source = directory / "source.c"
            source.write_text("int value = 1;\n", encoding="utf-8")
            with patch.dict(os.environ, {"GUBID_BUILD_CACHE": str(directory / "cache")}):
                for folder, name in (("first", "a.so"), ("second", "b.so"), ("third", "a.so")):
                    output = directory / folder / name
                    output.parent.mkdir()
                    result = compile_cached([CC, "-shared", "-fPIC", str(source), "-o", str(output)],
                                            [source], output)
                    self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(list((directory / "cache").iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
