import ctypes
import json
import os
from pathlib import Path
import random
import tempfile
import unittest

from gubid.native_build import _build_catalog_libraries
from scripts.generate_deep_tree import LIBRARY_ID, MAX_VALUE, build as generate
from scripts.generate_page_io import PAGE_SIZE
from tests.test_page_cache import header
from tests.test_page_io import Value, value
import tests.native_harness as base


PAGES = 2400
BITMAP, ROOT_PAGE = 2, 3


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class DeepTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        paths = _build_catalog_libraries(cls.root / "build", "deep", [LIBRARY_ID], cc=base.CC, ar=base.AR)
        if os.name == "nt":
            cls.dll_directory = os.add_dll_directory(str(Path(paths[LIBRARY_ID]).parent))
        cls.libraries = {key: ctypes.CDLL(str(path)) for key, path in paths.items()}

    @classmethod
    def tearDownClass(cls):
        cls.libraries[6].gubid_positioned_file_cleanup()
        import _ctypes
        for library in cls.libraries.values():
            (_ctypes.FreeLibrary if os.name == "nt" else _ctypes.dlclose)(library._handle)
            library._handle = 0
        if os.name == "nt":
            cls.dll_directory.close()
        cls.temp.cleanup()

    def tearDown(self):
        self.libraries[6].gubid_positioned_file_cleanup()

    def call(self, library, operation, *arguments):
        function = getattr(self.libraries[library], f"gubid_lib_{library}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        return function(*arguments, ctypes.byref(result)), result.value

    def ok(self, library, operation, *arguments):
        error, result = self.call(library, operation, *arguments)
        self.assertEqual(error, 0, (library, operation))
        return result

    def buffer(self, size=PAGE_SIZE):
        return self.ok(6, 10, size)

    def write(self, buffer, data, offset=0):
        function = self.libraries[6].gubid_lib_6_fn_20
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        self.assertEqual(function(buffer, offset, value(data), ctypes.byref(result)), 0)

    def read(self, buffer, length):
        return bytes(self.ok(6, 12, buffer, index) for index in range(length))

    def contents(self, buffer):
        return self.read(buffer, PAGE_SIZE)

    def open(self, name, free_pages):
        bitmap = self.buffer()
        self.ok(25, 1, bitmap, ROOT_PAGE + 1, free_pages)
        for page_id in range(ROOT_PAGE + 1, ROOT_PAGE + 1 + free_pages):
            self.ok(25, 4, bitmap, page_id)
        pages = [bytes(PAGE_SIZE), self.contents(bitmap), bytes(PAGE_SIZE)]
        pages += [bytes(PAGE_SIZE)] * free_pages
        path = self.root / name
        path.write_bytes(header(123, len(pages) + 1) + b"".join(pages))
        open_file = self.libraries[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        handle = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(handle)), 0)
        self.ok(6, 8, handle.value, 2)
        cache = self.ok(11, 1, handle.value, 2, 123, self.buffer())
        return self.ok(18, 1, cache, free_pages + 2)

    def tree(self, name, free_pages=PAGES):
        self.write_set = self.open(name, free_pages)
        self.page, self.child, self.right, self.left, self.work = (self.buffer() for _ in range(5))
        self.allocation = (self.buffer(), self.buffer(), self.buffer(16), self.buffer(2 * PAGE_SIZE))
        self.scratch, self.source, self.output = self.buffer(16), self.buffer(), self.buffer()
        self.ok(LIBRARY_ID, 1, self.write_set, ROOT_PAGE, self.page)
        self.freed = self.buffer()

    def delete(self, key):
        """Remove a key and return (removed, pages that left the tree)."""
        removed = self.ok(LIBRARY_ID, 4, self.write_set, ROOT_PAGE, key, self.page, self.scratch, self.freed)
        return removed, [self.ok(9, 14, self.freed, 8 + 8 * index)
                         for index in range(self.ok(9, 14, self.freed, 0))]

    def put(self, key, data):
        self.write(self.source, data)
        bitmap_page, target, header_buffer, images = self.allocation
        return self.call(LIBRARY_ID, 3, self.write_set, BITMAP, ROOT_PAGE, key, self.source, 0, len(data),
                         self.page, self.child, self.right, self.left, bitmap_page, self.work, header_buffer,
                         images)

    def get(self, key):
        length = self.ok(LIBRARY_ID, 2, self.write_set, ROOT_PAGE, key, self.page, self.scratch, self.output, 0)
        return None if length < 0 else self.read(self.output, length)

    def keys(self):
        keys, bound = [], 0
        while True:
            key = self.ok(LIBRARY_ID, 5, self.write_set, ROOT_PAGE, bound, self.page, self.scratch)
            if not key:
                return keys
            keys.append(key)
            bound = key

    def scan(self, bound=0):
        """Every entry above a bound, read a leaf at a time."""
        output, entries = self.buffer(), []
        while True:
            count = self.ok(LIBRARY_ID, 7, self.write_set, ROOT_PAGE, bound, self.page, self.scratch, output)
            if not count:
                return entries
            data, at = self.contents(output), 0
            for _ in range(count):
                bound, length = self.ok(9, 14, output, at), self.ok(9, 14, output, at + 8)
                at += 16 + length
                entries.append((bound, data[at - length:at]))

    def depth(self):
        levels, current = 1, ROOT_PAGE
        while True:
            self.ok(18, 4, self.write_set, current, self.page)
            if self.ok(6, 12, self.page, 5) == ord("S"):
                return levels
            current, levels = self.ok(9, 14, self.page, 40), levels + 1

    def test_source_registration(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/deep-tree.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())

    def test_random_operations_match_a_dictionary(self):
        self.tree("random")
        model, rng = {}, random.Random(7)
        for step in range(700):
            key = rng.randrange(1, 400)
            if rng.random() < 0.25 and model:
                key = rng.choice(list(model))
                self.assertEqual(self.delete(key)[0], 1)
                del model[key]
            else:
                data = bytes([step % 256]) * rng.choice((0, 8, 200, MAX_VALUE))
                self.assertEqual(self.put(key, data), (0, int(key not in model)), step)
                model[key] = data
        self.assertGreaterEqual(self.depth(), 2)
        self.assertEqual(self.keys(), sorted(model))
        self.assertEqual(self.scan(), sorted(model.items()))
        self.assertEqual(self.scan(200), sorted(item for item in model.items() if item[0] > 200))
        for key in range(1, 400, 7):
            self.assertEqual(self.get(key), model.get(key))
        self.assertEqual(self.ok(LIBRARY_ID, 6, self.write_set, ROOT_PAGE, self.page, self.scratch), len(model))
        self.assertEqual(self.delete(1000), (0, []))

    def test_emptied_leaves_leave_the_tree(self):
        self.tree("prune")
        count = 800
        for key in range(1, count + 1):
            self.assertEqual(self.put(key, bytes([key % 256]) * MAX_VALUE), (0, 1), key)
        self.assertEqual(self.depth(), 3)
        remaining, rng, freed = list(range(1, count + 1)), random.Random(3), []
        # First a whole low range, so first entries are unlinked too, then random keys.
        order = list(range(1, 200)) + rng.sample(range(200, count + 1), count - 199)
        for step, key in enumerate(order):
            removed, pages = self.delete(key)
            self.assertEqual(removed, 1, key)
            freed += pages
            remaining.remove(key)
            if step % 97 == 0:
                self.assertEqual(self.ok(LIBRARY_ID, 6, self.write_set, ROOT_PAGE, self.page, self.scratch),
                                 len(remaining))
                self.assertEqual(self.keys(), sorted(remaining))
        self.assertEqual(self.depth(), 1)
        self.assertEqual(self.keys(), [])
        # Every page claimed by splits left the tree exactly once.
        self.assertEqual(len(freed), len(set(freed)))
        bitmap = self.buffer()
        self.ok(18, 4, self.write_set, BITMAP, bitmap)
        self.assertEqual(PAGES - self.ok(25, 2, bitmap), len(freed))
        self.assertEqual(self.put(5, b"again"), (0, 1))
        self.assertEqual(self.get(5), b"again")

    def test_third_level_and_largest_key(self):
        self.tree("deep")
        count = 800
        for key in range(1, count + 1):
            self.assertEqual(self.put(key, bytes([key % 256]) * MAX_VALUE), (0, 1), key)
        self.assertEqual(self.put(2**63 - 1, b"last"), (0, 1))
        self.assertEqual(self.depth(), 3)
        self.assertEqual(self.ok(LIBRARY_ID, 6, self.write_set, ROOT_PAGE, self.page, self.scratch), count + 1)
        self.assertEqual(self.get(1), b"\x01" * MAX_VALUE)
        self.assertEqual(self.get(517), bytes([517 % 256]) * MAX_VALUE)
        self.assertEqual(self.get(2**63 - 1), b"last")
        self.assertEqual(self.ok(LIBRARY_ID, 5, self.write_set, ROOT_PAGE, count, self.page, self.scratch),
                         2**63 - 1)
        self.assertEqual(self.scan(count - 1), [(count, bytes([count % 256]) * MAX_VALUE), (2**63 - 1, b"last")])
        self.assertEqual(self.scan(2**63 - 1), [])

    def test_rejections(self):
        self.tree("reject", free_pages=1)
        for key, length in ((0, 1), (-1, 1), (1, MAX_VALUE + 1)):
            self.assertNotEqual(self.put(key, b"x" * length)[0], 0)
        results = [self.put(key, b"v" * MAX_VALUE)[0] for key in range(1, 10)]
        self.assertEqual(results[:3], [0, 0, 0])
        self.assertNotEqual(results[-1], 0)


if __name__ == "__main__":
    unittest.main()
