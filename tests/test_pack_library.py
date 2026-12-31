"""libraries/pack.json: binary serialization, checked by round trips, refusals and mutations."""
from pathlib import Path
import shutil
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class PackLibraryTests(unittest.TestCase):
    def test_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.gubid("store-init", "pack-source")
            workspace.gubid("graph-apply", "pack-source", str(ROOT / "libraries" / "pack.json"), "--brief")
            workspace.gubid("library-build", "pack-source", "--name", "pack")
            for name, count in (("cases.json", 4), ("fuzz.json", 3)):
                with self.subTest(name):
                    done = workspace.gubid("test", str(ROOT / "tests" / "pack" / name))
                    self.assertIn(f"{count} cases, 0 failed", str(getattr(done, "stdout", done)))


if __name__ == "__main__":
    unittest.main()
