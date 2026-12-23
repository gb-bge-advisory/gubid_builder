import ctypes
import json
import subprocess
import sys
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_page_io import PAGE_SIZE
from scripts.generate_tree_inventory import build as generate
from scripts.generate_value_envelope import HEADER
import tests.test_bitmap_ownership as ownership
import tests.test_overflow_reader as reader
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class TreeInventoryTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    read_locked = base.TwoLevelTests.read_locked
    write = base.TwoLevelTests.write
    fragment = reader.OverflowReaderTests.fragment
    database = ownership.BitmapOwnershipTests.database
    work = ownership.BitmapOwnershipTests.work
    vector = ownership.BitmapOwnershipTests.vector
    values = ownership.BitmapOwnershipTests.values
    tearDown = ownership.BitmapOwnershipTests.tearDown

    @classmethod
    def setUpClass(cls):
        ownership.BitmapOwnershipTests.setUpClass.__func__(cls)
        for library, name in ((20, "overflow"), (21, "overflow-reader"), (23, "envelope"),
                              (26, "staging"), (64, "multi"), (67, "tree-inventory")):
            import_source(library, cls.root / f"{name}.sqlite")
        cls.inventory_manifests = {}
        for linkage in ("static", "shared"):
            m = cls.all_manifests[linkage]
            directory = cls.root / "build" / "compiled-data"
            write = directory / f"verifier-write-set-{linkage}.library.json"
            vector = directory / f"sequence-vector-{linkage}.library.json"
            deps = {
                "overflow": [m["page"]],
                "overflow-reader": [m["cache"], write],
                "envelope": [m["page"]],
                "tree-inventory": [m["page"], m["cache"], m["map"], m["routing"], write, vector],
                "staging": [m["page"], m["cache"], write, directory / f"sequence-bitmap-{linkage}.library.json"],
                "multi": [m["page"], m["cache"], write, vector,
                          *(directory / f"sequence-{name}-{linkage}.library.json"
                            for name in ("bitmap", "descriptor", "sequence")), cls.verifier_manifests[linkage]],
            }
            manifests = {}
            for name in ("overflow", "overflow-reader", "envelope", "tree-inventory", "staging", "multi"):
                extra = {"overflow": [], "overflow-reader": ["overflow"],
                         "envelope": ["overflow-reader"],
                         "tree-inventory": ["envelope"], "staging": [], "multi": ["staging"]}[name]
                _, _, artifact, manifest = build_library(
                    cls.root / f"{name}.sqlite", f"inventory-{name}-{linkage}",
                    cc=base.CC, ar=base.AR, output_root=cls.root / "build", linkage=linkage,
                    libraries=deps[name] + [manifests[item] for item in extra])
                manifests[name] = manifest
                if linkage == "shared":
                    cls.loaded[{"overflow": 20, "overflow-reader": 21,
                                "envelope": 23, "tree-inventory": 67,
                                "staging": 26, "multi": 64}[name]] = ctypes.CDLL(str(artifact))
            cls.inventory_manifests[linkage] = manifests["tree-inventory"]

    @classmethod
    def tearDownClass(cls):
        ownership.BitmapOwnershipTests.tearDownClass.__func__(cls)

    def fixture(self):
        records = [(2, 4, 6), (6, 4, 3)]
        _, before, file_id, cache = self.database(10, records)
        _, ws = self.call(18, 1, cache, 8)
        root, leaf, overflow, scratch = (self.buffer() for _ in range(4))
        envelope = self.buffer(HEADER)
        for root_id, leaf_id, overflow_id in ((2, 5, 8), (4, 7, 9)):
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(18, 5, ws, root_id, root), (0, 1))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.assertEqual(self.call(23, 2, 3, overflow_id, envelope), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, HEADER, scratch), (0, 1))
            self.assertEqual(self.call(18, 5, ws, leaf_id, leaf), (0, 1))
            self.write(overflow, self.fragment(0, b"abc"))
            self.assertEqual(self.call(18, 5, ws, overflow_id, overflow), (0, 1))
        roots = self.buffer(16)
        self.write(roots, (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        args = [ws, roots, self.buffer(), self.buffer(), self.buffer(), self.buffer(10)]
        return records, before, file_id, cache, args

    def test_inventory_and_staged_bitmap_validation(self):
        records, before, file_id, cache, args = self.fixture()
        ws = args[0]
        set_size = self.call(6, 11, ws)[1]
        set_before = self.contents(ws, set_size)
        roots_before = self.contents(args[1], 16)
        self.assertEqual(self.call(67, 1, *args), (0, 6))
        output = self.vector([0] * 6)
        self.assertEqual(self.call(67, 2, *args, output), (0, 6))
        self.assertEqual(self.values(output), [2, 4, 5, 7, 8, 9])
        sequence, descriptor, bitmaps = self.work(records)
        page = self.buffer()
        combined = self.vector([0] * 8)
        check = [ws, sequence, descriptor, bitmaps, page, output, combined]
        self.assertEqual(self.call(66, 2, *check), (0, 6))
        missing = self.vector([2, 4, 5, 7, 8])
        self.assertEqual(self.call(66, 2, *check[:5], missing, self.vector([0] * 7))[0], 17)
        duplicate_bitmap = self.vector([2, 3, 4, 5, 7, 8, 9])
        self.assertEqual(self.call(66, 2, *check[:5], duplicate_bitmap, self.vector([0] * 9))[0], 17)
        self.assertEqual(self.contents(ws, set_size), set_before)
        self.assertEqual(self.call(18, 4, ws, 3, page), (0, 0))
        self.assertEqual(self.call(25, 4, page, 8), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 3, page), (0, 1))
        changed_set = self.contents(ws, set_size)
        self.assertEqual(self.call(66, 2, *check)[0], 17)
        self.assertEqual(self.contents(ws, set_size), changed_set)
        self.assertEqual(self.contents(args[1], 16), roots_before)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/tree-inventory.json").read_text()), generate())
        self.assertEqual(json.loads(self.inventory_manifests["shared"].read_text())["exports"], [1, 2])

    def test_allocation_tree_update_and_ownership_validation(self):
        records = [(2, 5, 7), (7, 5, 3)]
        _, before, file_id, cache = self.database(12, records, releases={7: (6,), 3: (11,)})
        error, ws = self.call(18, 1, cache, 10)
        self.assertEqual(error, 0)
        root, leaf, overflow, scratch = (self.buffer() for _ in range(4))
        envelope = self.buffer(HEADER)
        for root_id, leaf_id, overflow_id in ((2, 5, 9), (4, 8, 10)):
            self.assertEqual(self.call(14, 1, root, leaf_id), (0, 0))
            self.assertEqual(self.call(18, 5, ws, root_id, root), (0, 1))
            self.assertEqual(self.call(13, 10, leaf), (0, 0))
            self.assertEqual(self.call(23, 2, 3, overflow_id, envelope), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, HEADER, scratch), (0, 1))
            self.assertEqual(self.call(18, 5, ws, leaf_id, leaf), (0, 1))
            self.write(overflow, self.fragment(0, b"abc"))
            self.assertEqual(self.call(18, 5, ws, overflow_id, overflow), (0, 1))
        roots = self.buffer(16)
        self.write(roots, (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        tree_args = [ws, roots, self.buffer(), self.buffer(), self.buffer(), self.buffer(12)]
        sequence, descriptor, bitmaps = self.work(records)
        verify_page, image, bitmap, target = (self.buffer() for _ in range(4))
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        common = [ws, sequence, descriptor, bitmaps, verify_page]

        def verify(expected_count, expected_error=0):
            self.assertEqual(self.call(67, 1, *tree_args), (0, expected_count))
            inventory = self.vector([0] * expected_count)
            self.assertEqual(self.call(67, 2, *tree_args, inventory), (0, expected_count))
            result = self.call(66, 2, *common, inventory, self.vector([0] * (expected_count + 2)))
            self.assertEqual(result[0], expected_error)
            if not expected_error:
                self.assertEqual(result[1], expected_count)

        verify(6)
        self.assertEqual(self.call(13, 10, image), (0, 0))
        self.assertEqual(self.call(64, 1, *common, 6, image, bitmap, target, indexes, images), (0, 6))
        verify(6, 17)
        self.assertEqual(self.call(18, 4, ws, 2, root), (0, 1))
        self.assertEqual(self.call(14, 6, root, 0, 1, 6), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 2, root), (0, 0))
        verify(7)
        self.assertEqual(self.call(14, 7, root, 0), (0, 6))
        self.assertEqual(self.call(18, 5, ws, 2, root), (0, 0))
        self.assertEqual(self.call(18, 6, ws, 6), (0, 1))
        self.assertEqual(self.call(64, 3, *common, 6, bitmap, target, self.buffer(8), self.buffer()), (0, 0))
        verify(6)
        self.assertEqual(self.read_locked(file_id), before)

    def test_alias_sizes_roots_and_stale_binding(self):
        _, before, file_id, cache, args = self.fixture()
        ws = args[0]
        set_size = self.call(6, 11, ws)[1]
        saved = self.contents(ws, set_size)
        roots = self.contents(args[1], 16)
        for i in range(6):
            for j in range(i + 1, 6):
                bad = args.copy()
                bad[j] = bad[i]
                self.assertNotEqual(self.call(67, 1, *bad)[0], 0)
        for i in range(1, 6):
            bad = args.copy()
            bad[i] = cache
            self.assertNotEqual(self.call(67, 1, *bad)[0], 0)
        for i, size in ((1, 0), (1, 7), (2, 1), (3, 1), (4, 1), (5, 9)):
            bad = args.copy()
            bad[i] = self.buffer(size)
            self.assertEqual(self.call(67, 1, *bad)[0], 16)
        for ids in ((2, 2), (4, 2), (1, 4), (0, 4), (2, 10), (2, 2**63), (2, 2**64 - 1)):
            self.write(args[1], b"".join(x.to_bytes(8, "little") for x in ids))
            self.assertNotEqual(self.call(67, 1, *args)[0], 0)
        self.write(args[1], roots)
        for length in (0, 5, 7):
            output = self.vector([42] * length)
            self.assertEqual(self.call(67, 2, *args, output)[0], 16)
            self.assertEqual(self.values(output), [42] * length)
        self.assertEqual(self.contents(ws, set_size), saved)
        self.assertEqual(self.contents(args[1], 16), roots)
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(11, 7, cache), (0, 0))
        self.assertEqual(self.call(67, 1, *args)[0], 12)

    def test_cross_tree_duplicates_bounds_and_envelopes(self):
        _, before, file_id, _, args = self.fixture()
        ws, _, root, leaf, overflow, _ = args
        scratch, envelope = self.buffer(), self.buffer(HEADER)

        def rejected():
            size = self.call(6, 11, ws)[1]
            staged = self.contents(ws, size)
            roots = self.contents(args[1], 16)
            self.assertNotEqual(self.call(67, 1, *args)[0], 0)
            self.assertNotEqual(self.call(67, 2, *args, self.vector([0] * 6))[0], 0)
            self.assertEqual(self.contents(ws, size), staged)
            self.assertEqual(self.contents(args[1], 16), roots)
            self.assertEqual(self.read_locked(file_id), before)

        # A leaf already owned by another root, or by another leaf.
        for target in (2, 5, 1, 10):
            self.assertEqual(self.call(14, 1, root, target), (0, 0))
            self.assertEqual(self.call(18, 5, ws, 4, root), (0, 0))
            rejected()
        self.assertEqual(self.call(14, 1, root, 7), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, root), (0, 0))
        # An overflow page already claimed by the other tree, root, leaf or reserved page.
        for target, length in ((8, 3), (2, 3), (5, 3), (1, 3), (9, 4)):
            self.assertEqual(self.call(18, 4, ws, 7, leaf), (0, 1))
            self.assertEqual(self.call(23, 2, length, target, envelope), (0, 0))
            self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, HEADER, scratch)[0], 0)
            self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
            rejected()
        # Valid slotted record with an invalid envelope.
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, envelope, 0, 1, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
        rejected()
        # A corrupt slotted page is rejected.
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(6, 13, leaf, 0, 0), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
        rejected()
        # Key outside its own leaf's upper bound, with otherwise distinct owners.
        self.assertEqual(self.call(14, 1, root, 7), (0, 0))
        self.assertEqual(self.call(14, 6, root, 0, 1, 9), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 4, root), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        source = self.buffer(1)
        inline = self.buffer(HEADER + 1)
        self.write(source, b"x")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 2, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 9, leaf), (0, 0))
        rejected()
        # A right-hand key must also be strictly above its lower bound.
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 9, leaf), (0, 0))
        rejected()

    def test_fill_revalidates_changed_staged_view_and_overflow_cycle(self):
        _, before, file_id, _, args = self.fixture()
        ws, _, _, leaf, page, _ = args
        self.assertEqual(self.call(67, 1, *args), (0, 6))
        output = self.vector([42] * 6)
        scratch = self.buffer()
        source, inline = self.buffer(1), self.buffer(HEADER + 1)
        self.write(source, b"x")
        self.assertEqual(self.call(23, 1, source, 0, 1, inline), (0, 0))
        self.assertEqual(self.call(13, 10, leaf), (0, 0))
        self.assertEqual(self.call(13, 5, leaf, 1, inline, 0, HEADER + 1, scratch), (0, 1))
        self.assertEqual(self.call(18, 5, ws, 7, leaf), (0, 0))
        self.assertEqual(self.call(67, 2, *args, output)[0], 16)
        self.assertEqual(self.values(output), [42] * 6)
        self.assertEqual(self.call(67, 1, *args), (0, 5))
        smaller = self.vector([0] * 5)
        self.assertEqual(self.call(67, 2, *args, smaller), (0, 5))
        self.assertEqual(self.values(smaller), [2, 4, 5, 7, 8])
        self.write(page, self.fragment(8, b"abc"))
        self.assertEqual(self.call(18, 5, ws, 8, page), (0, 0))
        self.assertEqual(self.call(67, 1, *args)[0], 17)
        self.assertEqual(self.call(67, 2, *args, smaller)[0], 17)
        self.assertEqual(self.read_locked(file_id), before)

    def test_unlocked_file_rejected(self):
        _, before, file_id, _, args = self.fixture()
        self.assertEqual(self.read_locked(file_id), before)
        self.assertEqual(self.call(6, 9, file_id), (0, 0))
        self.assertEqual(self.call(67, 1, *args)[0], 12)
        self.assertEqual(self.call(67, 2, *args, self.vector([0] * 6))[0], 12)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_link_and_execution(self):
        path, before, file_id, _ = self.database(6, [(2, 4, 2)])
        self.assertEqual(self.call(6, 9, file_id), (0, 0))
        seen, archives = set(), []

        def collect(manifest):
            manifest = manifest.resolve()
            if manifest in seen:
                return
            seen.add(manifest)
            document = json.loads(manifest.read_text())
            archives.append(str((manifest.parent / document["archive"]).resolve()))
            for dependency in document.get("dependencies", []):
                collect(manifest.parent / dependency)

        collect(self.inventory_manifests["static"])
        source, executable = self.root / "tree-static-test.c", self.root / "tree-static-test"
        source.write_text("""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef struct { const unsigned char *data; size_t length; } text;
extern int64_t gubid_lib_6_fn_1(text,int64_t,int64_t *);
extern int64_t gubid_lib_6_fn_8(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_6_fn_10(int64_t,int64_t *);
extern int64_t gubid_lib_7_fn_1(int64_t,int64_t *);
extern int64_t gubid_lib_7_fn_3(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_9_fn_15(int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_11_fn_1(int64_t,int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_13_fn_10(int64_t,int64_t *);
extern int64_t gubid_lib_14_fn_1(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_18_fn_1(int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_18_fn_5(int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_67_fn_1(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t *);
extern int64_t gubid_lib_67_fn_2(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t *);
int main(int argc, char **argv) {
    int64_t file, cache, set, roots, root, leaf, overflow, markers, vector, result;
    if (argc != 2) return 1;
    text path = {(const unsigned char *)argv[1], strlen(argv[1])};
    if (gubid_lib_6_fn_1(path, 1, &file) || gubid_lib_6_fn_8(file, 2, &result)) return 2;
    if (gubid_lib_6_fn_10(8, &roots) || gubid_lib_6_fn_10(4096, &root) ||
        gubid_lib_6_fn_10(4096, &leaf) || gubid_lib_6_fn_10(4096, &overflow) ||
        gubid_lib_6_fn_10(6, &markers) || gubid_lib_7_fn_1(2, &vector)) return 3;
    if (gubid_lib_11_fn_1(file, 1, 123, root, &cache) || gubid_lib_18_fn_1(cache, 2, &set) ||
        gubid_lib_14_fn_1(root, 4, &result) || gubid_lib_18_fn_5(set, 3, root, &result) ||
        gubid_lib_13_fn_10(leaf, &result) || gubid_lib_18_fn_5(set, 4, leaf, &result) ||
        gubid_lib_9_fn_15(roots, 0, 3, &result)) return 4;
    if (gubid_lib_67_fn_1(set, roots, root, leaf, overflow, markers, &result) || result != 2)
        return 5;
    if (gubid_lib_67_fn_2(set, roots, root, leaf, overflow, markers, vector, &result) || result != 2)
        return 6;
    if (gubid_lib_7_fn_3(vector, 0, &result) || result != 3 ||
        gubid_lib_7_fn_3(vector, 1, &result) || result != 4) return 7;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives, "-Wl,--end-group",
                        "-o", str(executable)], check=True, capture_output=True)
        subprocess.run([str(executable), str(path)], check=True, capture_output=True)
        self.assertEqual(self.call(6, 8, file_id, 2), (0, 0))
        self.assertEqual(self.read_locked(file_id), before)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            manifests = {}
            for name, dependencies in (
                ("page", ()), ("journal", ("page",)), ("cache", ("page",)),
                ("records", ("page",)), ("map", ("records",)), ("routing", ("page",)),
                ("write-set", ("cache", "journal")), ("vector", ()), ("overflow", ("page",)),
                ("overflow-reader", ("cache", "write-set", "overflow")),
                ("envelope", ("page", "overflow-reader")),
                ("tree-inventory", ("page", "cache", "map", "routing", "write-set", "vector", "envelope")),
            ):
                _, _, artifact, manifests[name] = build_library(
                    self.root / f"{name}.sqlite", f"tree-inventory-{name}-windows-{linkage}",
                    cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                    linkage=linkage, libraries=[manifests[item] for item in dependencies])
            self.assertTrue(artifact.exists())
