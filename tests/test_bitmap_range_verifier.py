import ctypes
import json
import subprocess
import sys
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_bitmap_range_verifier import build as generate
from scripts.generate_page_io import PAGE_SIZE
import tests.test_bitmap_range_sequence as sequence
import tests.test_two_level as base
from tests.test_page_cache import header
from tests.test_page_io import Value, value


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapRangeVerifierTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    read_locked = base.TwoLevelTests.read_locked
    write = base.TwoLevelTests.write
    work = sequence.BitmapRangeSequenceTests.work
    tearDown = sequence.BitmapRangeSequenceTests.tearDown

    @classmethod
    def setUpClass(cls):
        sequence.BitmapRangeSequenceTests.setUpClass.__func__(cls)
        for library, name in ((18, "write-set"), (62, "verifier")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.verifier_manifests = {}
        for linkage in ("static", "shared"):
            directory = cls.root / "build" / "compiled-data"
            dependencies = [cls.all_manifests[linkage]["page"], cls.all_manifests[linkage]["cache"]]
            _, _, write_artifact, write_manifest = build_library(
                cls.root / "write-set.sqlite", f"verifier-write-set-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.all_manifests[linkage]["cache"], cls.all_manifests[linkage]["journal"]])
            dependencies.append(write_manifest)
            dependencies += [directory / f"sequence-{name}-{linkage}.library.json"
                             for name in ("vector", "bitmap", "descriptor", "sequence")]
            _, _, artifact, manifest = build_library(
                cls.root / "verifier.sqlite", f"verifier-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage, libraries=dependencies)
            cls.verifier_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[18] = ctypes.CDLL(str(write_artifact))
                cls.loaded[62] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        sequence.BitmapRangeSequenceTests.tearDownClass.__func__(cls)

    def database(self, pages, records, releases=None, layouts=None, corrupt=(), invalid_free_count=()):
        releases, layouts = releases or {}, layouts or {}
        content = bytearray(header(123, pages) + b"".join(
            bytes([index % 256]) * PAGE_SIZE for index in range(1, pages)))
        for first, count, bitmap in records:
            if not 2 <= bitmap < pages:
                continue
            page = self.buffer()
            first, count = layouts.get(bitmap, (first, count))
            self.assertEqual(self.call(25, 1, page, first, count), (0, 0))
            for page_id in releases.get(bitmap, ()):
                self.assertEqual(self.call(25, 4, page, page_id), (0, 0))
            if bitmap in invalid_free_count:
                self.assertEqual(self.call(9, 15, page, 24, 1), (0, 0))
                self.assertEqual(self.call(9, 8, page), (0, 0))
            content[bitmap * PAGE_SIZE:(bitmap + 1) * PAGE_SIZE] = self.contents(page)
        for offset in corrupt:
            content[offset] ^= 1
        path = self.root / f"verifier-db-{len(list(self.root.glob('verifier-db-*')))}"
        path.write_bytes(content)
        open_file = self.runtimes[6].gubid_lib_6_fn_1
        open_file.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        open_file.restype = ctypes.c_int64
        file_id = ctypes.c_int64()
        self.assertEqual(open_file(value(str(path).encode()), 1, ctypes.byref(file_id)), 0)
        self.assertEqual(self.call(6, 8, file_id.value, 2), (0, 0))
        page = self.buffer()
        error, cache = self.call(11, 1, file_id.value, 1, 123, page)
        self.assertEqual(error, 0)
        return path, bytes(content), file_id.value, cache

    def cached_file_contents(self, cache):
        error, file_id = self.call(11, 8, cache)
        self.assertEqual(error, 0)
        return self.read_locked(file_id)

    def verify_case(self, pages, records, expected, **kwargs):
        path, before_file, _, cache = self.database(pages, records, **kwargs)
        source, scratch, vector = self.work(records)
        before_source = self.contents(source, len(records) * SIZE)
        page = self.buffer()
        error, result = self.call(62, 1, cache, source, scratch, vector, page)
        self.assertEqual(error, expected)
        if not error:
            self.assertEqual(result, len(records))
        self.assertEqual(self.cached_file_contents(cache), before_file)
        self.assertEqual(self.contents(source, len(before_source)), before_source)
        return cache, source, scratch, vector, page

    def test_self_and_cross_range_ownership(self):
        self.verify_case(6, [(2, 4, 2)], 0)
        self.verify_case(10, [(2, 4, 6), (6, 4, 3)], 0)
        self.verify_case(14, [(2, 4, 6), (6, 4, 10), (10, 4, 3)], 0)
        self.verify_case(17, [(2, 3, 5), (5, 3, 8), (8, 3, 11),
                              (11, 3, 14), (14, 3, 2)], 0)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/bitmap-range-verifier.json").read_text()),
                         generate())
        self.assertEqual(json.loads(self.verifier_manifests["shared"].read_text())["exports"], [1, 2])

    def test_empty_coverage_and_out_of_file_rejection(self):
        self.verify_case(2, [], 0)
        self.verify_case(1, [], 17)
        self.verify_case(3, [], 17)
        self.verify_case(7, [(2, 4, 2)], 17)
        self.verify_case(6, [(3, 3, 3)], 17)
        self.verify_case(10, [(2, 3, 2), (6, 4, 6)], 17)
        self.verify_case(6, [(2, 5, 2)], 17)
        self.verify_case(6, [(2, 4, 6)], 17)

    def test_invalid_bitmap_metadata_and_freed_bitmap_pages(self):
        self.verify_case(6, [(2, 4, 2)], 17, layouts={2: (2, 3)})
        self.verify_case(6, [(2, 4, 2)], 17, corrupt=(2 * PAGE_SIZE,))
        self.verify_case(6, [(2, 4, 2)], 17, invalid_free_count=(2,))
        self.verify_case(6, [(2, 4, 2)], 17, releases={2: (2,)})
        cross = [(2, 4, 6), (6, 4, 3)]
        self.verify_case(10, cross, 17, releases={6: (3,)})
        self.verify_case(10, cross, 17, releases={3: (6,)})
        self.verify_case(17, [(2, 3, 5), (5, 3, 8), (8, 3, 11),
                              (11, 3, 14), (14, 3, 2)], 17, releases={8: (5,)})
        self.verify_case(10, [(2, 4, 2), (6, 4, 2)], 17)
        self.verify_case(14, [(2, 4, 2), (6, 4, 6), (10, 4, 2)], 17)

    def test_aliases_workspaces_malformed_sequence_and_lock(self):
        cache, source, scratch, vector, page = self.verify_case(6, [(2, 4, 2)], 0)
        original = self.contents(source, SIZE)
        buffers = [cache, source, scratch, page]
        for left in range(4):
            for right in range(left + 1, 4):
                args = buffers.copy()
                args[right] = args[left]
                self.assertEqual(self.call(62, 1, args[0], args[1], args[2], vector, args[3])[0], 16)
                self.assertEqual(self.contents(source, SIZE), original)
        for bad in (self.buffer(PAGE_SIZE - 1), self.buffer(PAGE_SIZE + 1), -1):
            self.assertEqual(self.call(62, 1, cache, source, scratch, vector, bad)[0], 16)
        for bad in (self.buffer(SIZE - 1), self.buffer(SIZE + 1), -1):
            self.assertEqual(self.call(62, 1, cache, source, bad, vector, page)[0], 16)
        self.assertEqual(self.call(62, 1, cache, source, scratch, -1, page)[0], 16)
        error, short_vector = self.call(7, 1, 0)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(62, 1, cache, source, scratch, short_vector, page)[0], 16)
        self.assertEqual(self.call(62, 1, -1, source, scratch, vector, page)[0], 16)
        truncated = self.buffer(SIZE - 1)
        self.write(truncated, original[:-1])
        self.assertEqual(self.call(62, 1, cache, truncated, scratch, vector, page)[0], 17)
        self.assertEqual(self.contents(truncated, SIZE - 1), original[:-1])
        self.assertEqual(self.call(6, 13, source, 0, 0), (0, 0))
        malformed = self.contents(source, SIZE)
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page)[0], 17)
        self.assertEqual(self.contents(source, SIZE), malformed)
        error, file_id = self.call(11, 8, cache)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(6, 9, file_id), (0, 0))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page)[0], 12)

    def test_invalidation_refresh_and_source_and_file_preservation(self):
        records = [(2, 4, 6), (6, 4, 3)]
        path, before_file, _, cache = self.database(10, records)
        source, scratch, vector = self.work(records)
        before_source = self.contents(source, 2 * SIZE)
        page = self.buffer()
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 2))
        error, generation = self.call(11, 10, cache)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page)[0], 12)
        self.assertEqual(self.call(11, 4, cache, page), (0, 0))
        self.assertEqual(self.call(11, 10, cache), (0, generation + 2))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 2))
        self.assertEqual(self.contents(source, 2 * SIZE), before_source)
        self.assertEqual(self.cached_file_contents(cache), before_file)

    def test_equal_source_and_vector_handle_values(self):
        path, before_file, _, cache = self.database(6, [(2, 4, 2)])
        source = self.buffer(SIZE)
        error, vector = self.call(7, 1, 1)
        self.assertEqual(error, 0)
        for _ in range(10000):
            if source == vector:
                break
            if source < vector:
                source = self.buffer(SIZE)
            else:
                error, vector = self.call(7, 1, 1)
                self.assertEqual(error, 0)
        self.assertEqual(source, vector)
        self.assertEqual(self.call(60, 1, source, 2, 4, 2), (0, 0))
        before_source = self.contents(source, SIZE)
        scratch, page = self.buffer(SIZE), self.buffer()
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 1))
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 1))
        self.assertEqual(self.contents(source, SIZE), before_source)
        self.assertEqual(self.cached_file_contents(cache), before_file)

    def test_staged_cross_range_allocations_and_preservation(self):
        records = [(2, 4, 6), (6, 4, 3)]
        path, before_file, _, cache = self.database(10, records)
        source, scratch, vector = self.work(records)
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 3)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 2))
        self.assertEqual(self.call(11, 3, cache, 6, page)[0], 0)
        self.assertEqual(self.call(25, 4, page, 4), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, page), (0, 1))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 2))
        self.assertEqual(self.call(18, 4, write_set, 6, page), (0, 1))
        self.assertEqual(self.call(25, 4, page, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, page), (0, 0))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 2))
        size = self.call(6, 11, write_set)[1]
        before_write_set = self.contents(write_set, size)
        before_source = self.contents(source, 2 * SIZE)
        for _ in range(2):
            self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 17)
            self.assertEqual(self.contents(write_set, size), before_write_set)
            self.assertEqual(self.contents(source, 2 * SIZE), before_source)
            self.assertEqual(self.cached_file_contents(cache), before_file)
        self.assertEqual(self.call(18, 6, write_set, 6), (0, 1))
        self.assertEqual(self.call(18, 4, write_set, 3, page), (0, 0))
        self.assertEqual(self.call(25, 4, page, 6), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 3, page), (0, 1))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 2))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 17)

    def test_staged_owner_can_repair_invalid_cached_allocation(self):
        records = [(2, 4, 6), (6, 4, 3)]
        path, before_file, _, cache = self.database(10, records, releases={6: (3,)})
        source, scratch, vector = self.work(records)
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page)[0], 17)
        self.assertEqual(self.call(18, 4, write_set, 6, page), (0, 0))
        self.assertEqual(self.call(25, 3, page, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, page), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        before_source = self.contents(source, 2 * SIZE)
        for _ in range(2):
            self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 2))
            self.assertEqual(self.contents(write_set, size), before_set)
            self.assertEqual(self.contents(source, 2 * SIZE), before_source)
            self.assertEqual(self.cached_file_contents(cache), before_file)
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page)[0], 17)

    def test_staged_mismatch_corruption_and_empty(self):
        path, before_file, _, cache = self.database(6, [(2, 4, 2)])
        source, scratch, vector = self.work([(2, 4, 2)])
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(25, 1, page, 2, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 1))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 1))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 17)
        self.assertEqual(self.call(18, 4, write_set, 2, page), (0, 1))
        self.assertEqual(self.call(6, 13, page, 0, 0), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 0))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 17)
        self.assertEqual(self.cached_file_contents(cache), before_file)
        _, _, _, empty_cache = self.database(2, [])
        empty, empty_scratch, empty_vector = self.work([])
        error, empty_set = self.call(18, 1, empty_cache, 1)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(62, 2, empty_set, empty, empty_scratch, empty_vector, page), (0, 0))

    def test_staged_consistent_claim_and_invalid_coverage(self):
        path, before_file, _, cache = self.database(6, [(2, 4, 2)], releases={2: (3,)})
        source, scratch, vector = self.work([(2, 4, 2)])
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        self.assertEqual(self.call(18, 4, write_set, 2, page), (0, 0))
        self.assertEqual(self.call(25, 3, page, 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 2, page), (0, 1))
        self.assertEqual(self.call(62, 1, cache, source, scratch, vector, page), (0, 1))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 1))
        for records in ([(2, 3, 2)], [(2, 5, 2)], [(2, 4, 6)]):
            bad, bad_scratch, bad_vector = self.work(records)
            before = self.contents(bad, SIZE)
            self.assertEqual(self.call(62, 2, write_set, bad, bad_scratch, bad_vector, page)[0], 17)
            self.assertEqual(self.contents(bad, SIZE), before)
        self.assertEqual(self.cached_file_contents(cache), before_file)

    def test_staged_duplicate_ids_and_direct_cache_refresh(self):
        records = [(2, 4, 6), (6, 4, 3)]
        path, before_file, _, cache = self.database(10, records)
        source, scratch, vector = self.work(records)
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        bad, bad_scratch, bad_vector = self.work([(2, 3, 2), (5, 3, 3), (8, 2, 2)])
        before_bad = self.contents(bad, 3 * SIZE)
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        self.assertEqual(self.call(62, 2, write_set, bad, bad_scratch, bad_vector, page)[0], 17)
        self.assertEqual(self.contents(bad, 3 * SIZE), before_bad)
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page), (0, 2))
        self.assertEqual(self.call(11, 4, cache, page), (0, 0))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 12)
        self.assertEqual(self.contents(write_set, size), before_set)
        self.assertEqual(self.cached_file_contents(cache), before_file)

    def test_staged_aliases_invalid_and_stale_write_set(self):
        path, before_file, _, cache = self.database(6, [(2, 4, 2)])
        source, scratch, vector = self.work([(2, 4, 2)])
        page = self.buffer()
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        before_source = self.contents(source, SIZE)
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        for other in (write_set, cache, scratch, page):
            self.assertEqual(self.call(62, 2, write_set, other, scratch, vector, page)[0], 16)
        for other in (write_set, cache, source, page):
            self.assertEqual(self.call(62, 2, write_set, source, other, vector, page)[0], 16)
        for other in (write_set, cache, source, scratch):
            self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, other)[0], 16)
        for bad in (-1, cache):
            self.assertNotEqual(self.call(62, 2, bad, source, scratch, vector, page)[0], 0)
        self.assertEqual(self.call(62, 2, write_set, source, scratch, -1, page)[0], 16)
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, self.buffer(PAGE_SIZE - 1))[0], 16)
        self.assertEqual(self.contents(source, SIZE), before_source)
        self.assertEqual(self.contents(write_set, size), before_set)
        self.assertEqual(self.cached_file_contents(cache), before_file)
        self.assertEqual(self.call(9, 15, write_set, 56, 0), (0, 0))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 12)
        self.assertEqual(self.call(9, 15, write_set, 56, 1), (0, 0))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 12)
        self.assertEqual(self.call(11, 4, cache, page), (0, 0))
        self.assertEqual(self.call(62, 2, write_set, source, scratch, vector, page)[0], 12)
        self.assertEqual(self.contents(write_set, size), before_set)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (("page", ()), ("cache", ("page",)), ("journal", ("page",)),
                                   ("write-set", ("cache", "journal")), ("vector", ()),
                                   ("bitmap", ("page",)), ("descriptor", ("page", "bitmap")),
                                   ("sequence", ("vector", "page", "bitmap", "descriptor")),
                                   ("verifier", ("cache", "write-set", "vector", "page", "bitmap",
                                                 "descriptor", "sequence"))):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"verifier-{name}-windows", cc=base.MINGW,
                ar=base.MINGW_AR, output_root=self.root / "windows-build", linkage="static",
                libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_linked_executable(self):
        path, before, file_id, _ = self.database(6, [(2, 4, 2)])
        self.assertEqual(self.call(6, 9, file_id), (0, 0))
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

        collect(self.verifier_manifests["static"])
        source = self.root / "verifier-static-test.c"
        executable = self.root / "verifier-static-test"
        source.write_text("""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef struct { const unsigned char *data; size_t length; } text;
extern int64_t gubid_lib_6_fn_1(text, int64_t, int64_t *);
extern int64_t gubid_lib_6_fn_8(int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_6_fn_10(int64_t, int64_t *);
extern int64_t gubid_lib_7_fn_1(int64_t, int64_t *);
extern int64_t gubid_lib_11_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_18_fn_1(int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_60_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_62_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *);
extern int64_t gubid_lib_62_fn_2(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *);
int main(int argc, char **argv) {
    int64_t source, scratch, page, vector, result, file, cache, write_set;
    if (argc != 2) return 1;
    text path = {(const unsigned char *)argv[1], strlen(argv[1])};
    if (gubid_lib_6_fn_1(path, 1, &file) || gubid_lib_6_fn_8(file, 2, &result)) return 2;
    if (gubid_lib_6_fn_10(32, &source) || gubid_lib_6_fn_10(32, &scratch) ||
        gubid_lib_6_fn_10(4096, &page) || gubid_lib_7_fn_1(1, &vector)) return 3;
    if (gubid_lib_11_fn_1(file, 1, 123, page, &cache)) return 4;
    if (gubid_lib_60_fn_1(source, 2, 4, 2, &result)) return 5;
    if (gubid_lib_62_fn_1(cache, source, scratch, vector, page, &result) || result != 1) return 6;
    if (gubid_lib_18_fn_1(cache, 1, &write_set)) return 7;
    if (gubid_lib_62_fn_2(write_set, source, scratch, vector, page, &result) || result != 1) return 8;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives,
                        "-Wl,--end-group", "-o", str(executable)], check=True)
        subprocess.run([str(executable), str(path)], check=True)
        self.assertEqual(path.read_bytes(), before)
