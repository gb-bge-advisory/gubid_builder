import ctypes
import json
import subprocess
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_allocation_bitmap import CAPACITY
from scripts.generate_bitmap_range_descriptor import MAGIC, SIZE, build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapRangeDescriptorTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    write = base.TwoLevelTests.write
    tearDown = base.TwoLevelTests.tearDown

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        import_source(25, cls.root / "bitmap.sqlite")
        import_source(60, cls.root / "descriptor.sqlite")
        cls.descriptor_manifests = {}
        for linkage in ("static", "shared"):
            page = cls.all_manifests[linkage]["page"]
            _, _, bitmap_artifact, bitmap = build_library(
                cls.root / "bitmap.sqlite", f"descriptor-bitmap-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[page])
            _, _, artifact, manifest = build_library(
                cls.root / "descriptor.sqlite", f"descriptor-{linkage}",
                cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                libraries=[page, bitmap])
            cls.descriptor_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[25] = ctypes.CDLL(str(bitmap_artifact))
                cls.loaded[60] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def descriptor(self, first, count, bitmap):
        record = self.buffer(SIZE)
        self.assertEqual(self.call(60, 1, record, first, count, bitmap), (0, 0))
        return record

    def test_round_trip_and_encoding_constraints(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/bitmap-range-descriptor.json").read_text())
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.descriptor_manifests["shared"].read_text())["exports"],
                         list(range(1, 9)))
        for first, count, bitmap in ((2, 1, 2), (2, CAPACITY, MAX_PAGES - 1),
                                     (MAX_PAGES - 1, 1, MAX_PAGES - 1)):
            record = self.descriptor(first, count, bitmap)
            self.assertEqual(self.contents(record, SIZE),
                             MAGIC + b"".join(x.to_bytes(8, "little") for x in (first, count, bitmap)))
            self.assertEqual(self.call(60, 2, record), (0, 0))
            for operation, expected in enumerate((first, count, bitmap), 3):
                self.assertEqual(self.call(60, operation, record), (0, expected))
        record = self.descriptor(100, 10, 4)
        before = self.contents(record, SIZE)
        for first, count, bitmap in ((-1, 1, 2), (1, 1, 2), (MAX_PAGES, 1, 2),
                                     (2**63 - 1, 1, 2), (2, 0, 2), (2, -1, 2),
                                     (2, CAPACITY + 1, 2), (MAX_PAGES - 1, 2, 2),
                                     (2, 1, -1), (2, 1, 1), (2, 1, MAX_PAGES)):
            self.assertEqual(self.call(60, 1, record, first, count, bitmap)[0], 16)
            self.assertEqual(self.contents(record, SIZE), before)
        for size in (SIZE - 1, SIZE + 1):
            output = self.buffer(size)
            self.write(output, b"x" * size)
            self.assertEqual(self.call(60, 1, output, 2, 1, 2)[0], 16)
            self.assertEqual(self.contents(output, size), b"x" * size)

    def test_membership_and_compatibility(self):
        record = self.descriptor(100, 10, 40)
        for page, expected in ((2, 0), (99, 0), (100, 1), (109, 1), (110, 0), (MAX_PAGES - 1, 0)):
            self.assertEqual(self.call(60, 6, record, page), (0, expected))
        for page in (-1, 0, 1, MAX_PAGES):
            self.assertEqual(self.call(60, 6, record, page)[0], 16)
        last = self.descriptor(MAX_PAGES - 1, 1, 2)
        self.assertEqual(self.call(60, 6, last, MAX_PAGES - 1), (0, 1))
        for first, count, bitmap, expected in ((90, 10, 41, 1), (110, 5, 41, 1),
                                               (99, 2, 41, 0), (109, 2, 41, 0),
                                               (101, 2, 41, 0), (90, 10, 40, 0),
                                               (100, 10, 41, 0)):
            other = self.descriptor(first, count, bitmap)
            for left, right in ((record, other), (other, record)):
                self.assertEqual(self.call(60, 7, left, right), (0, expected))
        self.assertEqual(self.call(60, 7, record, record), (0, 0))

    def test_bitmap_matching_and_corruption(self):
        record = self.descriptor(100, 10, 40)
        page = self.buffer()
        for first, count, expected in ((100, 10, 1), (101, 10, 0), (100, 11, 0)):
            self.assertEqual(self.call(25, 1, page, first, count), (0, 0))
            self.assertEqual(self.call(60, 8, record, page), (0, expected))
        self.assertEqual(self.call(25, 1, page, 100, 10), (0, 0))
        self.assertEqual(self.call(9, 15, page, 24, 1), (0, 0))
        self.assertEqual(self.call(9, 8, page), (0, 0))
        self.assertEqual(self.call(60, 8, record, page)[0], 17)
        self.assertEqual(self.call(25, 1, page, 100, 10), (0, 0))
        self.assertEqual(self.call(6, 13, page, 0, 0), (0, 0))
        self.assertEqual(self.call(60, 8, record, page)[0], 17)
        self.assertEqual(self.call(60, 8, record, self.buffer(PAGE_SIZE - 1))[0], 16)
        before = self.contents(record, SIZE)
        self.assertEqual(self.call(60, 8, record, record)[0], 16)
        self.assertEqual(self.contents(record, SIZE), before)
        self.assertEqual(self.call(60, 1, -1, 2, 1, 2)[0], 16)
        self.assertEqual(self.call(60, 2, -1)[0], 16)
        for size in (SIZE - 1, SIZE + 1):
            bad = self.buffer(size)
            for operation in (2, 3, 4, 5):
                self.assertEqual(self.call(60, operation, bad)[0], 17)
            self.assertEqual(self.call(60, 7, record, bad)[0], 17)
        for offset, raw in ((0, b"\x00"), (15, b"\x80"), (23, b"\x80"),
                            (31, b"\x80"), (8, (1).to_bytes(8, "little")),
                            (16, (0).to_bytes(8, "little")),
                            (16, (CAPACITY + 1).to_bytes(8, "little")),
                            (24, (1).to_bytes(8, "little")),
                            (24, MAX_PAGES.to_bytes(8, "little")),
                            (8, (MAX_PAGES - 1).to_bytes(8, "little"))):
            bad = self.descriptor(100, 10, 40)
            self.write(bad, raw, offset)
            for operation in (2, 3, 4, 5):
                self.assertEqual(self.call(60, operation, bad)[0], 17)
            self.assertEqual(self.call(60, 6, bad, 100)[0], 17)
            self.assertEqual(self.call(60, 7, bad, record)[0], 17)
            self.assertEqual(self.call(60, 8, bad, page)[0], 17)

    def test_descriptor_as_tree_value(self):
        record = self.descriptor(100, 10, 40)
        page, scratch, stored = self.buffer(), self.buffer(), self.buffer(SIZE)
        self.assertEqual(self.call(13, 10, page), (0, 0))
        self.assertEqual(self.call(13, 5, page, 100, record, 0, SIZE, scratch), (0, 1))
        self.assertEqual(self.call(13, 4, page, 100, stored, 0), (0, SIZE))
        self.assertEqual(self.call(60, 5, stored), (0, 40))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        _, _, _, page = build_library(
            self.root / "page.sqlite", "descriptor-page-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static")
        _, _, _, bitmap = build_library(
            self.root / "bitmap.sqlite", "descriptor-bitmap-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static", libraries=[page])
        _, _, artifact, _ = build_library(
            self.root / "descriptor.sqlite", "descriptor-windows", cc=base.MINGW, ar=base.MINGW_AR,
            output_root=self.root / "windows-build", linkage="static", libraries=[page, bitmap])
        self.assertTrue(artifact.exists())

    @unittest.skipUnless(__import__("sys").platform.startswith("linux"), "Linux linker required")
    def test_static_linked_executable(self):
        manifests = set()
        archives = []

        def collect(path):
            path = path.resolve()
            if path in manifests:
                return
            manifests.add(path)
            doc = json.loads(path.read_text())
            archives.append(str((path.parent / doc["archive"]).resolve()))
            for dependency in doc.get("dependencies", []):
                collect(path.parent / dependency)

        collect(self.descriptor_manifests["static"])
        source = self.root / "descriptor-static-test.c"
        executable = self.root / "descriptor-static-test"
        source.write_text("""
#include <stdint.h>
extern int64_t gubid_lib_6_fn_10(int64_t, int64_t *);
extern int64_t gubid_lib_60_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_60_fn_3(int64_t, int64_t *);
int main(void) {
    int64_t buffer, result;
    if (gubid_lib_6_fn_10(32, &buffer)) return 1;
    if (gubid_lib_60_fn_1(buffer, 100, 10, 2, &result)) return 2;
    if (gubid_lib_60_fn_3(buffer, &result) || result != 100) return 3;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives,
                        "-Wl,--end-group", "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
