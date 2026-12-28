"""Building the bundled libraries a database directory uses."""

from pathlib import Path
import shutil
import tempfile
import unittest

from gubid.native_build import STORE_LIBRARIES, _source_order, build_store_libraries


MINGW, MINGW_AR = shutil.which("x86_64-w64-mingw32-gcc"), shutil.which("x86_64-w64-mingw32-ar")


class NativeBuildTests(unittest.TestCase):
    def test_dependency_order_puts_dependencies_first(self):
        order = _source_order()
        self.assertEqual(len(order), len(set(order)))
        self.assertTrue(set(STORE_LIBRARIES) < set(order))
        self.assertLess(order.index(9), order.index(10))
        self.assertLess(order.index(12), order.index(81))

    def test_build_rejects_bad_names_before_creating_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("", "../escape", "bad name", 3):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    build_store_libraries(directory, name)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_store_libraries_cross_compile_for_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            artifacts = build_store_libraries(directory, "windows", cc=MINGW, ar=MINGW_AR)
            self.assertTrue(set(STORE_LIBRARIES) <= set(artifacts))
            for path in artifacts.values():
                self.assertEqual(path.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
