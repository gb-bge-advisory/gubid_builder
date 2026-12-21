import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gubid.build import _tool_environment


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "package_compiler.py"


class PackagingTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "PyInstaller uses a different Windows DLL search mechanism")
    def test_frozen_compiler_restores_tool_library_path(self):
        with patch("gubid.build.sys.frozen", True, create=True):
            with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/bundled",
                                         "LD_LIBRARY_PATH_ORIG": "/original"}, clear=True):
                environment = _tool_environment()
                self.assertEqual(environment["LD_LIBRARY_PATH"], "/original")
                self.assertNotIn("LD_LIBRARY_PATH_ORIG", environment)
            with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/bundled"}, clear=True):
                self.assertNotIn("LD_LIBRARY_PATH", _tool_environment())

    def test_packages_data_and_preserves_existing_distribution(self):
        spec = importlib.util.spec_from_file_location("package_compiler", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            module.__file__ = str(root / "scripts" / "package_compiler.py")
            with patch.object(module.subprocess, "run") as run, patch("builtins.print"):
                module.main()
                command = run.call_args.args[0]
                self.assertIn("--onedir", command)
                self.assertIn(f"{root / 'gubid' / 'data'}:gubid/data", command)
                self.assertEqual(run.call_args.kwargs["cwd"], root)
                self.assertTrue(run.call_args.kwargs["check"])
            (root / "build" / "distribution" / "gubid").mkdir()
            with patch.object(module.subprocess, "run") as run:
                with self.assertRaisesRegex(SystemExit, "already exists"):
                    module.main()
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
