import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.native_build import NATIVE_CATALOG_LIBRARIES, _source_order, build_native_catalog_libraries


CC, AR = shutil.which("cc"), shutil.which("ar")


class NativeBuildTests(unittest.TestCase):
    def test_build_rejects_bad_names_before_creating_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("", "../escape", "bad name", 3):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    build_native_catalog_libraries(directory, name)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @unittest.skipUnless(CC and AR and os.name == "posix", "POSIX C toolchain required")
    def test_built_shared_libraries_migrate_snapshot_in_fresh_process(self):
        program = """
import ctypes
from pathlib import Path
import sqlite3
import sys
from gubid.database import initialize
from gubid.migration import CatalogSnapshot
from gubid.native_build import build_native_catalog_libraries
from gubid.native_catalog import NativeCatalogRuntime, migrate_snapshot_to_native, plan_native_migration
from gubid.spec import NodeKind

root = Path(sys.argv[1])
artifacts = build_native_catalog_libraries(root / "build", "native-test", cc=sys.argv[2], ar=sys.argv[3])
assert {6, 9, 10, 11, 18, 45, 48, 49, 51, 52, 53} <= artifacts.keys()
runtime = NativeCatalogRuntime({key: ctypes.CDLL(str(path.resolve())) for key, path in artifacts.items()})
source = root / "source.sqlite"
initialize(source)
with sqlite3.connect(source) as connection:
    connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                       (1000001, int(NodeKind.INTEGER_CONSTANT)))
    connection.execute("INSERT INTO integer_constants VALUES (?, ?)", (1000001, 42))
with CatalogSnapshot(source) as snapshot:
    plan = plan_native_migration(snapshot, directory_path=str(root), destination_name="catalog.gubid",
                                 identity=1234, first_transaction=1)
    assert migrate_snapshot_to_native(runtime, snapshot, **plan["options"]) == 3
assert (root / "catalog.gubid").is_file()
try:
    build_native_catalog_libraries(root / "build", "native-test", cc=sys.argv[2], ar=sys.argv[3])
except FileExistsError:
    pass
else:
    raise AssertionError("existing build was not rejected")
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-c", program, directory, CC, AR],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_dependency_order_contains_every_entry_point(self):
        order = _source_order()
        self.assertEqual(len(order), len(set(order)))
        self.assertTrue(set(NATIVE_CATALOG_LIBRARIES) <= set(order))


if __name__ == "__main__":
    unittest.main()
