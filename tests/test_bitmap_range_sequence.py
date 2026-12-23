import ctypes
import json
import random
import shutil
import subprocess
import sys
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_range_descriptor import MAGIC, SIZE
from scripts.generate_bitmap_range_sequence import build as generate
from scripts.generate_page_io import MAX_PAGES
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapRangeSequenceTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    write = base.TwoLevelTests.write

    @classmethod
    def setUpClass(cls):
        base.TwoLevelTests.setUpClass.__func__(cls)
        for library, name in ((7, "vector"), (25, "bitmap"), (60, "descriptor"), (61, "sequence")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.sequence_manifests = {}
        for linkage in ("static", "shared"):
            manifests = {"page": cls.all_manifests[linkage]["page"]}
            artifacts = {}
            for name, dependencies in (("vector", ()), ("bitmap", ("page",)),
                                       ("descriptor", ("page", "bitmap")),
                                       ("sequence", ("vector", "page", "bitmap", "descriptor"))):
                _, _, artifact, manifest = build_library(
                    cls.root / f"{name}.sqlite", f"sequence-{name}-{linkage}",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                    libraries=[manifests[item] for item in dependencies])
                manifests[name], artifacts[name] = manifest, artifact
            cls.sequence_manifests[linkage] = manifests["sequence"]
            if linkage == "shared":
                vector_manifest = manifests["vector"]
                for dependency in json.loads(vector_manifest.read_text())["dependencies"]:
                    path = (vector_manifest.parent / dependency).resolve()
                    document = json.loads(path.read_text())
                    library = (path.parent / document["archive"]).resolve()
                    target = artifacts["vector"].parent / library.name
                    if library != target:
                        shutil.copyfile(library, target)
                    cls.loaded[5] = ctypes.CDLL(str(target))
                for library, name in ((7, "vector"), (25, "bitmap"),
                                      (60, "descriptor"), (61, "sequence")):
                    cls.loaded[library] = ctypes.CDLL(str(artifacts[name]))

    @classmethod
    def tearDownClass(cls):
        cls.loaded[5].gubid_numeric_buffer_cleanup()
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def tearDown(self):
        self.loaded[5].gubid_numeric_buffer_cleanup()
        base.TwoLevelTests.tearDown(self)

    def work(self, records):
        source = self.buffer(len(records) * SIZE)
        for index, (first, count, bitmap) in enumerate(records):
            data = MAGIC + b"".join(x.to_bytes(8, "little") for x in (first, count, bitmap))
            self.write(source, data, index * SIZE)
        scratch = self.buffer(SIZE)
        error, vector = self.call(7, 1, len(records))
        self.assertEqual(error, 0)
        return source, scratch, vector

    def test_empty_single_boundaries_and_gaps(self):
        source, scratch, vector = self.work([])
        self.assertEqual(self.call(61, 1, source, scratch, vector), (0, 0))
        self.assertEqual(self.call(61, 2, source, scratch, vector, 2), (0, -1))
        records = [(2, 1, 200), (10, 4, 201), (14, 2, 202), (MAX_PAGES - 1, 1, 203)]
        for selected in (records[:1], records):
            source, scratch, vector = self.work(selected)
            before = self.contents(source, len(selected) * SIZE)
            self.assertEqual(self.call(61, 1, source, scratch, vector), (0, len(selected)))
            for page in (2, 3, 9, 10, 13, 14, 15, 16, MAX_PAGES - 2, MAX_PAGES - 1):
                expected = next((i for i, (start, count, _) in enumerate(selected)
                                 if start <= page < start + count), -1)
                self.assertEqual(self.call(61, 2, source, scratch, vector, page), (0, expected))
            for page in (-1, 0, 1, MAX_PAGES):
                self.assertEqual(self.call(61, 2, source, scratch, vector, page)[0], 16)
            self.assertEqual(self.contents(source, len(before)), before)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/bitmap-range-sequence.json").read_text()),
                         generate())
        self.assertEqual(json.loads(self.sequence_manifests["shared"].read_text())["exports"], [1, 2])

    def test_rejects_order_overlap_duplicate_and_malformed(self):
        for records in ([(10, 3, 2), (9, 1, 3)],
                        [(10, 1, 2), (10, 1, 3)],
                        [(10, 3, 2), (12, 1, 3)],
                        [(10, 1, 7), (20, 1, 8), (30, 1, 7)]):
            source, scratch, vector = self.work(records)
            before = self.contents(source, len(records) * SIZE)
            for operation, args in ((1, ()), (2, (10,))):
                self.assertEqual(self.call(61, operation, source, scratch, vector, *args)[0], 17)
                self.assertEqual(self.contents(source, len(before)), before)
        records = [(10, 1, 2), (20, 1, 3), (30, 1, 4)]
        for offset, raw in ((2 * SIZE, b"\x00"), (2 * SIZE + 15, b"\x80"),
                            (2 * SIZE + 16, b"\x00" * 8)):
            source, scratch, vector = self.work(records)
            self.write(source, raw, offset)
            before = self.contents(source, len(records) * SIZE)
            self.assertEqual(self.call(61, 1, source, scratch, vector)[0], 17)
            self.assertEqual(self.call(61, 2, source, scratch, vector, 10)[0], 17)
            self.assertEqual(self.contents(source, len(before)), before)
        source, scratch, vector = self.work(records)
        for size in (1, SIZE - 1, SIZE + 1, SIZE * 3 - 1):
            short = self.buffer(size)
            self.write(short, self.contents(source, size))
            before = self.contents(short, size)
            self.assertEqual(self.call(61, 1, short, scratch, vector)[0], 17)
            self.assertEqual(self.call(61, 2, short, scratch, vector, 10)[0], 17)
            self.assertEqual(self.contents(short, size), before)

    def test_workspace_validation_and_aliases(self):
        source, scratch, vector = self.work([(10, 3, 2)])
        before = self.contents(source, SIZE)
        for source_arg, scratch_arg, vector_arg in (
            (source, source, vector), (source, self.buffer(SIZE - 1), vector),
            (source, self.buffer(SIZE + 1), vector), (source, scratch, -1),
            (-1, scratch, vector), (source, -1, vector),
        ):
            self.assertEqual(self.call(61, 1, source_arg, scratch_arg, vector_arg)[0], 16)
            self.assertEqual(self.contents(source, SIZE), before)
        for count in (0, 2):
            error, wrong = self.call(7, 1, count)
            self.assertEqual(error, 0)
            self.assertEqual(self.call(61, 1, source, scratch, wrong)[0], 16)
            self.assertEqual(self.contents(source, SIZE), before)
        # Numeric and byte handles occupy separate registries, even if their integers coincide.
        empty = self.buffer(0)
        error, empty_vector = self.call(7, 1, 0)
        self.assertEqual(error, 0)
        for _ in range(10000):
            if empty == empty_vector:
                break
            if empty < empty_vector:
                empty = self.buffer(0)
            else:
                error, empty_vector = self.call(7, 1, 0)
                self.assertEqual(error, 0)
        self.assertEqual(empty, empty_vector)
        self.assertEqual(self.call(61, 1, empty, scratch, empty_vector), (0, 0))

    def test_equal_cross_type_handles_with_nonempty_sequence(self):
        def matching_handles():
            byte_buffer = self.buffer(SIZE)
            error, numeric = self.call(7, 1, 1)
            self.assertEqual(error, 0)
            for _ in range(10000):
                if byte_buffer == numeric:
                    return byte_buffer, numeric
                if byte_buffer < numeric:
                    byte_buffer = self.buffer(SIZE)
                else:
                    error, numeric = self.call(7, 1, 1)
                    self.assertEqual(error, 0)
            self.fail("could not create equal-valued handles")

        encoded = MAGIC + b"".join(x.to_bytes(8, "little") for x in (10, 3, 5))
        for matching_source in (True, False):
            byte_buffer, vector = matching_handles()
            source = byte_buffer if matching_source else self.buffer(SIZE)
            scratch = self.buffer(SIZE) if matching_source else byte_buffer
            self.write(source, encoded)
            self.assertEqual(self.call(61, 1, source, scratch, vector), (0, 1))
            self.assertEqual(self.call(61, 2, source, scratch, vector, 12), (0, 0))
            self.assertEqual(self.contents(source, SIZE), encoded)
            self.assertEqual(self.call(7, 3, vector, 0), (0, 5))

    def test_many_descriptors_against_reference(self):
        rng = random.Random(6221)
        ids = list(range(1000, 1128))
        rng.shuffle(ids)
        records = [(2 + i * 5, 3, ids[i]) for i in range(len(ids))]
        source, scratch, vector = self.work(records)
        before = self.contents(source, SIZE * len(records))
        for page in [2, 3, 4, 5, 6, 637, 638, 639, 640] + [rng.randrange(2, 650) for _ in range(50)]:
            expected = next((i for i, (first, count, _) in enumerate(records)
                             if first <= page < first + count), -1)
            self.assertEqual(self.call(61, 2, source, scratch, vector, page), (0, expected))
        self.assertEqual(self.contents(source, len(before)), before)
        sorted_ids = [self.call(7, 3, vector, i)[1] for i in range(len(records))]
        self.assertEqual(sorted_ids, sorted(ids))

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (("page", ()), ("vector", ()), ("bitmap", ("page",)),
                                   ("descriptor", ("page", "bitmap")),
                                   ("sequence", ("vector", "page", "bitmap", "descriptor"))):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"sequence-{name}-windows", cc=base.MINGW,
                ar=base.MINGW_AR, output_root=self.root / "windows-build", linkage="static",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_linked_executable(self):
        seen, archives = set(), []

        def collect(path):
            path = path.resolve()
            if path in seen:
                return
            seen.add(path)
            document = json.loads(path.read_text())
            archives.append(str((path.parent / document["archive"]).resolve()))
            for dependency in document.get("dependencies", []):
                collect(path.parent / dependency)

        collect(self.sequence_manifests["static"])
        source = self.root / "sequence-static-test.c"
        executable = self.root / "sequence-static-test"
        source.write_text("""
#include <stdint.h>
extern int64_t gubid_lib_6_fn_10(int64_t, int64_t *);
extern int64_t gubid_lib_7_fn_1(int64_t, int64_t *);
extern int64_t gubid_lib_60_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_61_fn_1(int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_61_fn_2(int64_t, int64_t, int64_t, int64_t, int64_t *);
int main(void) {
    int64_t source, scratch, vector, result;
    if (gubid_lib_6_fn_10(32, &source) || gubid_lib_6_fn_10(32, &scratch)) return 1;
    if (gubid_lib_7_fn_1(1, &vector)) return 2;
    if (gubid_lib_60_fn_1(source, 10, 3, 2, &result)) return 3;
    if (gubid_lib_61_fn_1(source, scratch, vector, &result) || result != 1) return 4;
    if (gubid_lib_61_fn_2(source, scratch, vector, 12, &result) || result != 0) return 5;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives,
                        "-Wl,--end-group", "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
