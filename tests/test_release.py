"""The release archive holds everything it refers to and works on its own."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from scripts.package_release import EXECUTABLE, broken_links, import_every_operation, package, unpack

CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class ReleaseArchiveTests(unittest.TestCase):
    def test_the_archive_is_self_contained(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = package(Path(temp, "out"), cc=CC)
            checksum = archive.with_name(f"{archive.name}.sha256").read_text(encoding="ascii")
            self.assertEqual(checksum.split(), [hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name])
            folder = unpack(archive, Path(temp, "unpacked"))
            self.assertEqual(broken_links(folder), [])
            for path in folder.glob("*.md"):
                self.assertNotIn("python3", path.read_text(encoding="utf-8"), path.name)

            def gubid(*arguments):
                return subprocess.run([folder / EXECUTABLE, *arguments], cwd=folder, check=True,
                                      capture_output=True, encoding="utf-8").stdout

            gubid("store-init", "program")
            gubid("graph-apply", "program", "hello.json")
            gubid("build", "program", "--name", "hello")
            program = next(Path(folder, "build", "test-versions").glob("hello*"))
            self.assertEqual(subprocess.run([program], check=True, capture_output=True).stdout.strip(), b"42")
            batch = import_every_operation(folder)
            self.assertIn(85, {operation["library_id"] for operation in batch["operations"]})
            (folder / "every-operation.json").write_text(json.dumps(batch), encoding="utf-8")
            gubid("store-init", "imports")
            gubid("graph-apply", "imports", "every-operation.json", "--preview", "--brief")
            self.assertTrue((folder / "libraries" / "cli.gub").is_file())
            gubid("store-init", "cli")
            gubid("text-apply", "cli", "libraries/cli.gub", "--brief")
            with self.assertRaisesRegex(SystemExit, "already exists"):
                package(Path(temp, "out"), cc=CC)


if __name__ == "__main__":
    unittest.main()
