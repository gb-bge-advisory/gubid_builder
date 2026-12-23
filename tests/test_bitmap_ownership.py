import ctypes
import json
import subprocess
import sys
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_ownership import build as generate
from scripts.generate_bitmap_range_descriptor import SIZE
import tests.test_bitmap_range_verifier as verifier
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class BitmapOwnershipTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    write = base.TwoLevelTests.write
    read_locked = base.TwoLevelTests.read_locked
    work = verifier.BitmapRangeVerifierTests.work
    database = verifier.BitmapRangeVerifierTests.database
    tearDown = verifier.BitmapRangeVerifierTests.tearDown

    @classmethod
    def setUpClass(cls):
        verifier.BitmapRangeVerifierTests.setUpClass.__func__(cls)
        import_source(66, cls.root / "ownership.sqlite")
        cls.ownership_manifests = {}
        for linkage in ("static", "shared"):
            directory = cls.root / "build" / "compiled-data"
            dependencies = [cls.verifier_manifests[linkage],
                            cls.all_manifests[linkage]["cache"],
                            directory / f"verifier-write-set-{linkage}.library.json"]
            dependencies += [directory / f"sequence-{name}-{linkage}.library.json"
                             for name in ("vector", "bitmap", "descriptor", "sequence")]
            _, _, artifact, manifest = build_library(
                cls.root / "ownership.sqlite", f"ownership-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage, libraries=dependencies)
            cls.ownership_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[66] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        verifier.BitmapRangeVerifierTests.tearDownClass.__func__(cls)

    def vector(self, values):
        error, vector = self.call(7, 1, len(values))
        self.assertEqual(error, 0)
        for index, value in enumerate(values):
            self.assertEqual(self.call(7, 4, vector, index, value), (0, 0))
        return vector

    def values(self, vector):
        count = self.call(7, 2, vector)[1]
        return [self.call(7, 3, vector, i)[1] for i in range(count)]

    def args(self, cache, records, inventory):
        source, scratch, vector = self.work(records)
        page = self.buffer()
        owned = self.vector(inventory)
        combined = self.vector([0] * (len(records) + len(inventory)))
        return [cache, source, scratch, vector, page, owned, combined]

    def check(self, pages, records, inventory, expected, **kwargs):
        _, before, file_id, cache = self.database(pages, records, **kwargs)
        args = self.args(cache, records, inventory)
        source = self.contents(args[1], len(records) * SIZE)
        for _ in range(2):
            error, result = self.call(66, 1, *args)
            self.assertEqual(error, expected)
            if not error:
                self.assertEqual(result, len(inventory))
            self.assertEqual(self.contents(args[1], len(source)), source)
            self.assertEqual(self.values(args[5]), inventory)
            self.assertEqual(self.read_locked(file_id), before)

    def test_inventory_and_cross_range_bitmap_owners(self):
        records = [(2, 4, 6), (6, 4, 3)]
        self.check(10, records, [9, 2, 7, 4, 8, 5], 0)
        self.check(10, records, [9, 2, 7, 4, 8], 17)
        self.check(10, records, [9, 2, 7, 4, 8, 5, 6], 17)
        self.check(10, records, [9, 2, 7, 4, 8, 3], 17)
        self.check(10, records, [9, 2, 7, 4, 8, 8], 17)
        for invalid in (-1, 0, 1, 10, 2**63 - 1):
            self.check(10, records, [9, 2, 7, 4, 8, invalid], 17)
        self.check(10, records, [9, 2, 7, 4, 8, 5], 17, releases={6: (3,)})
        self.check(2, [], [], 0)
        self.check(2, [], [2], 17)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/bitmap-ownership.json").read_text()),
                         generate())
        self.assertEqual(json.loads(self.ownership_manifests["shared"].read_text())["exports"], [1, 2])

    def test_free_ids_and_bit_boundaries(self):
        records = [(2, 18, 2)]
        free = (3, 8, 9, 10, 16, 17, 18)
        inventory = [x for x in range(3, 20) if x not in free]
        self.check(20, records, inventory, 0, releases={2: free})
        for page in free:
            self.check(20, records, inventory + [page], 17, releases={2: free})
        for page in inventory:
            self.check(20, records, [x for x in inventory if x != page], 17, releases={2: free})

    def test_multiple_cross_range_owners_at_byte_boundaries(self):
        records = [(2, 9, 12), (11, 10, 22), (21, 9, 3)]
        free = {12: (2, 4, 10), 22: (11, 15, 20), 3: (21, 29)}
        excluded = set().union(*free.values(), (3, 12, 22))
        inventory = [page for page in reversed(range(2, 30)) if page not in excluded]
        self.check(30, records, inventory, 0, releases=free)
        self.check(30, records, inventory[:-1], 17, releases=free)
        self.check(30, records, inventory + [29], 17, releases=free)

    def test_staged_changes_and_error_atomicity(self):
        records = [(2, 4, 6), (6, 4, 3)]
        _, before_file, file_id, cache = self.database(10, records, releases={6: (4,)})
        args = self.args(cache, records, [2, 5, 7, 8, 9])
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        staged = [write_set, *args[1:]]
        self.assertEqual(self.call(66, 1, *args), (0, 5))
        self.assertEqual(self.call(66, 2, *staged), (0, 5))
        self.assertEqual(self.call(18, 4, write_set, 6, args[4]), (0, 0))
        self.assertEqual(self.call(25, 3, args[4], 4), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, args[4]), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        before_source = self.contents(args[1], len(records) * SIZE)
        self.assertEqual(self.call(66, 2, *staged)[0], 17)
        self.assertEqual(self.call(66, 1, *args), (0, 5))
        new_inventory = self.vector([9, 4, 2, 5, 7, 8])
        new_work = self.vector([0] * 8)
        staged[5:] = [new_inventory, new_work]
        self.assertEqual(self.call(66, 2, *staged), (0, 6))
        self.assertEqual(self.contents(write_set, size), before_set)
        self.assertEqual(self.contents(args[1], len(before_source)), before_source)
        self.assertEqual(self.values(new_inventory), [9, 4, 2, 5, 7, 8])
        self.assertEqual(self.read_locked(file_id), before_file)

    def test_staged_bitmap_owner_and_stale_cache(self):
        records = [(2, 4, 6), (6, 4, 3)]
        _, before_file, file_id, cache = self.database(10, records)
        args = self.args(cache, records, [2, 4, 5, 7, 8, 9])
        error, write_set = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        staged = [write_set, *args[1:]]
        self.assertEqual(self.call(18, 4, write_set, 6, args[4]), (0, 0))
        self.assertEqual(self.call(25, 4, args[4], 3), (0, 0))
        self.assertEqual(self.call(18, 5, write_set, 6, args[4]), (0, 1))
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        self.assertEqual(self.call(66, 2, *staged)[0], 17)
        self.assertEqual(self.call(66, 1, *args), (0, 6))
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(66, 2, *staged)[0], 12)
        self.assertEqual(self.contents(write_set, size), before_set)
        self.assertEqual(self.values(args[5]), [2, 4, 5, 7, 8, 9])
        self.assertEqual(self.read_locked(file_id), before_file)

    def test_aliasing_workspace_lock_and_errors(self):
        records = [(2, 4, 2)]
        _, before_file, file_id, cache = self.database(6, records)
        args = self.args(cache, records, [3, 4, 5])
        error, write_set = self.call(18, 1, cache, 1)
        self.assertEqual(error, 0)
        staged = [write_set, *args[1:]]
        size = self.call(6, 11, write_set)[1]
        before_set = self.contents(write_set, size)
        before_source = self.contents(args[1], SIZE)
        for left, right in ((3, 5), (3, 6), (5, 6), (0, 1), (0, 2), (0, 4),
                            (1, 2), (1, 4), (2, 4)):
            bad = staged.copy()
            bad[right] = bad[left]
            self.assertEqual(self.call(66, 2, *bad)[0], 16)
        for position in (1, 2, 4):
            bad = staged.copy()
            bad[position] = cache
            self.assertEqual(self.call(66, 2, *bad)[0], 16)
        bad = staged.copy()
        bad[6] = self.vector([0])
        self.assertEqual(self.call(66, 2, *bad)[0], 16)
        self.assertEqual(self.contents(write_set, size), before_set)
        self.assertEqual(self.contents(args[1], SIZE), before_source)
        self.assertEqual(self.values(args[5]), [3, 4, 5])
        self.assertEqual(self.read_locked(file_id), before_file)
        self.assertEqual(self.call(6, 9, file_id), (0, 0))
        self.assertEqual(self.call(66, 2, *staged)[0], 12)

    def test_equal_byte_and_numeric_handle_values(self):
        _, before, file_id, cache = self.database(6, [(2, 4, 2)])
        source = self.buffer(SIZE)
        inventory = self.vector([3, 4, 5])
        for _ in range(10000):
            if source == inventory:
                break
            if source < inventory:
                source = self.buffer(SIZE)
            else:
                inventory = self.vector([3, 4, 5])
        self.assertEqual(source, inventory)
        self.assertEqual(self.call(60, 1, source, 2, 4, 2), (0, 0))
        args = [cache, source, self.buffer(SIZE), self.vector([0]), self.buffer(),
                inventory, self.vector([0] * 4)]
        self.assertEqual(self.call(66, 1, *args), (0, 3))
        self.assertEqual(self.values(inventory), [3, 4, 5])
        self.assertEqual(self.read_locked(file_id), before)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            manifests = {}
            for name, dependencies in (
                ("page", ()), ("cache", ("page",)), ("journal", ("page",)),
                ("write-set", ("cache", "journal")), ("vector", ()), ("bitmap", ("page",)),
                ("descriptor", ("page", "bitmap")), ("sequence", ("vector", "page", "bitmap", "descriptor")),
                ("verifier", ("cache", "write-set", "vector", "page", "bitmap", "descriptor", "sequence")),
                ("ownership", ("cache", "write-set", "vector", "page", "bitmap", "descriptor",
                               "sequence", "verifier")),
            ):
                _, _, artifact, manifests[name] = build_library(
                    self.root / f"{name}.sqlite", f"ownership-{name}-windows-{linkage}", cc=base.MINGW,
                    ar=base.MINGW_AR, output_root=self.root / "windows-build", linkage=linkage,
                    libraries=[manifests[item] for item in dependencies])
            self.assertTrue(artifact.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_link(self):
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

        collect(self.ownership_manifests["static"])
        source = self.root / "ownership-static-test.c"
        executable = self.root / "ownership-static-test"
        source.write_text("""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef struct { const unsigned char *data; size_t length; } text;
extern int64_t gubid_lib_6_fn_1(text,int64_t,int64_t *);
extern int64_t gubid_lib_6_fn_8(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_6_fn_10(int64_t,int64_t *);
extern int64_t gubid_lib_7_fn_1(int64_t,int64_t *);
extern int64_t gubid_lib_7_fn_4(int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_11_fn_1(int64_t,int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_18_fn_1(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_60_fn_1(int64_t,int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_66_fn_1(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_66_fn_2(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t *);
int main(int argc, char **argv) {
    int64_t file, cache, set, source, scratch, page, maps, inventory, work, result;
    if (argc != 2) return 1;
    text path = {(const unsigned char *)argv[1], strlen(argv[1])};
    if (gubid_lib_6_fn_1(path, 1, &file) || gubid_lib_6_fn_8(file, 2, &result)) return 2;
    if (gubid_lib_6_fn_10(32, &source) || gubid_lib_6_fn_10(32, &scratch) ||
        gubid_lib_6_fn_10(4096, &page) || gubid_lib_7_fn_1(1, &maps) ||
        gubid_lib_7_fn_1(3, &inventory) || gubid_lib_7_fn_1(4, &work)) return 3;
    for (int64_t i = 0; i < 3; i++)
        if (gubid_lib_7_fn_4(inventory, i, i + 3, &result)) return 4;
    if (gubid_lib_11_fn_1(file, 1, 123, page, &cache) ||
        gubid_lib_60_fn_1(source, 2, 4, 2, &result)) return 5;
    if (gubid_lib_66_fn_1(cache, source, scratch, maps, page, inventory, work, &result) ||
        result != 3) return 6;
    if (gubid_lib_18_fn_1(cache, 1, &set)) return 7;
    if (gubid_lib_66_fn_2(set, source, scratch, maps, page, inventory, work, &result) ||
        result != 3) return 8;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives, "-Wl,--end-group",
                        "-o", str(executable)], check=True, capture_output=True)
        subprocess.run([str(executable), str(path)], check=True, capture_output=True)
        self.assertEqual(self.call(6, 8, file_id, 2), (0, 0))
        self.assertEqual(self.read_locked(file_id), before)
