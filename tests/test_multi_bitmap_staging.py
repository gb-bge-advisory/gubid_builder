import ctypes
import json
import random
import subprocess
import sys
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_multi_bitmap_staging import build as generate
from scripts.generate_page_io import PAGE_SIZE
import tests.test_bitmap_range_verifier as verifier
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class MultiBitmapStagingTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    read_locked = base.TwoLevelTests.read_locked
    cached_file_contents = verifier.BitmapRangeVerifierTests.cached_file_contents
    write = base.TwoLevelTests.write
    work = verifier.BitmapRangeVerifierTests.work
    database = verifier.BitmapRangeVerifierTests.database
    tearDown = verifier.BitmapRangeVerifierTests.tearDown

    @classmethod
    def setUpClass(cls):
        verifier.BitmapRangeVerifierTests.setUpClass.__func__(cls)
        import_source(26, cls.root / "staging.sqlite")
        import_source(64, cls.root / "multi.sqlite")
        import_source(66, cls.root / "ownership.sqlite")
        cls.multi_manifests = {}
        for linkage in ("static", "shared"):
            directory = cls.root / "build" / "compiled-data"
            manifests = cls.all_manifests[linkage]
            sequence = [directory / f"sequence-{name}-{linkage}.library.json"
                        for name in ("vector", "bitmap", "descriptor", "sequence")]
            write_manifest = directory / f"verifier-write-set-{linkage}.library.json"
            deps = [manifests["page"], manifests["cache"], write_manifest, *sequence]
            _, _, staging_artifact, staging_manifest = build_library(
                cls.root / "staging.sqlite", f"multi-staging-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage, libraries=deps)
            _, _, artifact, manifest = build_library(
                cls.root / "multi.sqlite", f"multi-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[*deps, staging_manifest, cls.verifier_manifests[linkage]])
            _, _, ownership_artifact, _ = build_library(
                cls.root / "ownership.sqlite", f"multi-ownership-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[*deps, cls.verifier_manifests[linkage]])
            cls.multi_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[26] = ctypes.CDLL(str(staging_artifact))
                cls.loaded[64] = ctypes.CDLL(str(artifact))
                cls.loaded[66] = ctypes.CDLL(str(ownership_artifact))

    @classmethod
    def tearDownClass(cls):
        verifier.BitmapRangeVerifierTests.tearDownClass.__func__(cls)

    def setup_case(self, free=None, capacity=8):
        records = [(2, 4, 6), (6, 4, 3)]
        path, original, _, cache = self.database(10, records, releases=free or {})
        source, desc, vector = self.work(records)
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        indexes, images = self.buffer(16), self.buffer(2 * PAGE_SIZE)
        rindexes, rimages = self.buffer(8), self.buffer()
        self.assertEqual(self.call(6, 14, image, 0, PAGE_SIZE, 77), (0, 0))
        error, ws = self.call(18, 1, cache, capacity)
        self.assertEqual(error, 0)
        common = (ws, source, desc, vector, verify)
        return (path, original, cache, common, image, bitmap, target, indexes, images, rindexes, rimages)

    def test_claim_search_release_and_cross_owner(self):
        path, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (2, 4), 3: (7, 9)})
        ws = common[0]
        self.assertEqual(self.call(64, 1, *common, 7, image, bitmap, target, indexes, images), (0, 7))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 2))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 4))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 9))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 0))
        self.assertEqual(self.call(62, 2, *common), (0, 2))
        self.assertEqual(self.call(18, 4, ws, 7, target), (0, 1))
        self.assertEqual(self.contents(target), bytes([77]) * PAGE_SIZE)
        # A newly claimed image cannot be released while still staged.
        self.assertEqual(self.call(64, 3, *common, 7, bitmap, target, ri, rp)[0], 16)
        self.assertEqual(self.call(18, 6, ws, 7), (0, 1))
        self.assertEqual(self.call(64, 3, *common, 7, bitmap, target, ri, rp), (0, 0))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 7))
        self.assertEqual(self.call(62, 2, *common), (0, 2))
        self.assertEqual(self.cached_file_contents(cache), original)
        self.assertEqual(json.loads((base.ROOT / "gubid/data/stdlib/multi-bitmap-staging.json").read_text()),
                         generate())
        self.assertEqual(json.loads(self.multi_manifests["shared"].read_text())["exports"], list(range(1, 10)))

    def test_scoped_find_claim_many(self):
        _, original, cache, common, _, _, _, _, _, _, _ = self.setup_case({6: (2, 4), 3: (7,)})
        ws, sequence = common[:2]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        output = self.buffer(16)
        for invalid in ((ws, sequence, cache, 8), (ws, sequence, sequence, 8),
                        (ws, sequence, self.buffer(9), 8), (ws, sequence, output, -1)):
            self.assertNotEqual(self.call(64, 8, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 8, ws, sequence, self.buffer(0), 8), (0, 0))
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 8, ws, sequence, output, 8), (0, 2))
        self.assertEqual(self.contents(output, 16), (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        remaining = self.buffer(16)
        self.assertEqual(self.call(64, 8, ws, sequence, remaining, 8), (0, 1))
        self.assertEqual(self.contents(remaining, 8), (7).to_bytes(8, "little"))
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_find_claim_many_private_set(self):
        _, original, cache, common, image, bitmap, target, indexes, images, _, _ = self.setup_case(
            {6: (2, 4), 3: (7,)})
        ws = common[0]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        output = self.buffer(16)
        args = [*common, image, bitmap, target, indexes, images, output, 8]
        for index, replacement in ((10, cache), (10, image), (10, self.buffer(9)), (11, -1)):
            invalid = args.copy()
            invalid[index] = replacement
            self.assertNotEqual(self.call(64, 4, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        empty = args.copy()
        empty[10] = self.buffer(0)
        self.assertEqual(self.call(64, 4, *empty), (0, 0))
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 4, *args), (0, 2))
        self.assertEqual(self.contents(output, 16), (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
        remaining = self.buffer(16)
        args[10] = remaining
        self.assertEqual(self.call(64, 4, *args), (0, 1))
        self.assertEqual(self.contents(remaining, 8), (7).to_bytes(8, "little"))
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_scoped_find_claim_many_limit_requires_discarding_private_set(self):
        _, original, cache, common, _, _, _, _, _, _, _ = self.setup_case({6: (2, 4), 3: (7,)})
        ws, sequence = common[:2]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertNotEqual(self.call(64, 8, ws, sequence, self.buffer(16), 2)[0], 0)
        self.assertNotEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_plan_free_pages_preserves_source(self):
        _, original, cache, common, _, _, _, _, _, _, _ = self.setup_case({6: (2, 4), 3: (7,)})
        ws, sequence = common[:2]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        output = self.buffer(16)
        for invalid in ((ws, sequence, cache, 8), (ws, sequence, sequence, 8),
                        (ws, sequence, self.buffer(9), 8), (ws, sequence, output, -1),
                        (ws, sequence, output, 2)):
            self.assertNotEqual(self.call(64, 9, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        for _ in range(2):
            self.assertEqual(self.call(64, 9, ws, sequence, output, 8), (0, 2))
            self.assertEqual(self.contents(output, 16), (2).to_bytes(8, "little") + (4).to_bytes(8, "little"))
            self.assertEqual(self.contents(ws, size), before)
        short = self.buffer(32)
        self.assertEqual(self.call(64, 9, ws, sequence, short, 8), (0, 3))
        self.assertEqual(self.contents(short, 24), b"".join(page.to_bytes(8, "little") for page in (2, 4, 7)))
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_find_claim_many_limit_requires_discarding_private_set(self):
        _, original, cache, common, image, bitmap, target, indexes, images, _, _ = self.setup_case(
            {6: (2, 4), 3: (7,)})
        ws = common[0]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        output = self.buffer(16)
        self.assertNotEqual(self.call(64, 4, *common, image, bitmap, target, indexes, images, output, 2)[0], 0)
        self.assertNotEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_claim_many_private_set(self):
        _, original, cache, common, image, bitmap, target, indexes, images, _, _ = self.setup_case(
            {6: (2, 4), 3: (7,)})
        ws = common[0]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        pages = self.buffer(16)
        self.write(pages, (2).to_bytes(8, "little") + (7).to_bytes(8, "little"))
        args = [*common, image, bitmap, target, indexes, images, pages]
        for invalid_input in (cache, image, self.buffer(9)):
            invalid = args.copy()
            invalid[10] = invalid_input
            self.assertNotEqual(self.call(64, 5, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), before)
        empty = args.copy()
        empty[10] = self.buffer(0)
        self.assertEqual(self.call(64, 5, *empty), (0, 0))
        self.assertEqual(self.call(64, 5, *args), (0, 2))
        self.assertEqual(self.contents(pages, 16), (2).to_bytes(8, "little") + (7).to_bytes(8, "little"))
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_claim_many_failure_changes_only_private_set(self):
        _, original, cache, common, image, bitmap, target, indexes, images, _, _ = self.setup_case(
            {6: (2,), 3: (7,)})
        ws = common[0]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        pages = self.buffer(16)
        self.write(pages, (2).to_bytes(8, "little") + (2).to_bytes(8, "little"))
        self.assertNotEqual(self.call(64, 5, *common, image, bitmap, target, indexes, images, pages)[0], 0)
        self.assertNotEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_retire_many_removes_staged_images(self):
        _, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (2, 4), 3: (7,)})
        ws = common[0]
        pages = self.buffer(16)
        data = (2).to_bytes(8, "little") + (7).to_bytes(8, "little")
        self.write(pages, data)
        self.assertEqual(self.call(64, 5, *common, image, bitmap, target, indexes, images, pages), (0, 2))
        size = self.call(6, 11, ws)[1]
        claimed = self.contents(ws, size)
        args = [*common, bitmap, target, ri, rp, pages]
        for invalid_input in (cache, bitmap, self.buffer(9)):
            invalid = args.copy()
            invalid[9] = invalid_input
            self.assertNotEqual(self.call(64, 6, *invalid)[0], 0)
            self.assertEqual(self.contents(ws, size), claimed)
        empty = args.copy()
        empty[9] = self.buffer(0)
        self.assertEqual(self.call(64, 6, *empty), (0, 0))
        self.assertEqual(self.call(64, 6, *args), (0, 2))
        for page_id, bitmap_id in ((2, 6), (7, 3)):
            self.assertEqual(self.call(18, 4, ws, page_id, target), (0, 0))
            self.assertEqual(self.call(18, 4, ws, bitmap_id, bitmap), (0, 1))
            self.assertEqual(self.call(25, 5, bitmap, page_id), (0, 1))
        self.assertEqual(self.contents(pages, 16), data)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_retire_many_failure_requires_discarding_private_set(self):
        _, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (2,), 3: (7,)})
        ws = common[0]
        pages = self.buffer(16)
        self.write(pages, (2).to_bytes(8, "little") * 2)
        self.assertEqual(self.call(64, 1, *common, 2, image, bitmap, target, indexes, images), (0, 2))
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertNotEqual(self.call(64, 6, *common, bitmap, target, ri, rp, pages)[0], 0)
        self.assertNotEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_retire_page_vector_preserves_input(self):
        _, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (2, 4), 3: (7,)})
        ws = common[0]
        pages = self.call(7, 1, 2)[1]
        self.assertEqual(self.call(7, 4, pages, 0, 2), (0, 0))
        self.assertEqual(self.call(7, 4, pages, 1, 7), (0, 0))
        self.assertEqual(self.call(64, 1, *common, 2, image, bitmap, target, indexes, images), (0, 2))
        self.assertEqual(self.call(64, 1, *common, 7, image, bitmap, target, indexes, images), (0, 7))
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertNotEqual(self.call(64, 7, *common, bitmap, target, ri, rp, common[3])[0], 0)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 7, *common, bitmap, target, ri, rp, pages), (0, 2))
        self.assertEqual(self.call(7, 3, pages, 0), (0, 2))
        self.assertEqual(self.call(7, 3, pages, 1), (0, 7))
        for page_id in (2, 7):
            self.assertEqual(self.call(18, 4, ws, page_id, target), (0, 0))
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_failures_preserve_source_input_set_and_file(self):
        path, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (4,), 3: (7,)}, capacity=1)
        ws, source, desc, vector, verify = common
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        source_before, image_before = self.contents(source, 2 * SIZE), self.contents(image)
        def unchanged():
            self.assertEqual(self.contents(ws, size), before)
            self.assertEqual(self.contents(source, 2 * SIZE), source_before)
            self.assertEqual(self.contents(image), image_before)
            self.assertEqual(self.cached_file_contents(cache), original)

        for page in (-1, 0, 1, 3, 6, 10, 100):
            self.assertNotEqual(self.call(64, 1, *common, page, image, bitmap, target, indexes, images)[0], 0)
            self.assertNotEqual(self.call(64, 3, *common, page, bitmap, target, ri, rp)[0], 0)
            unchanged()
        # Insufficient capacity fails after work-buffer changes but before publication.
        self.assertEqual(self.call(64, 1, *common, 4, image, bitmap, target, indexes, images)[0], 16)
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images)[0], 16)
        unchanged()
        # All byte-buffer aliases, including the hidden cache, are rejected up front.
        args = [ws, source, desc, vector, verify, 4, image, bitmap, target, indexes, images]
        for i in (0, 1, 2, 4, 6, 7, 8, 9, 10):
            for j in (0, 1, 2, 4, 6, 7, 8, 9, 10):
                if i < j:
                    bad = args.copy()
                    bad[j] = bad[i]
                    self.assertNotEqual(self.call(64, 1, *bad)[0], 0)
                    unchanged()
        for index in (1, 2, 4, 6, 7, 8, 9, 10):
            bad = args.copy()
            bad[index] = cache
            self.assertNotEqual(self.call(64, 1, *bad)[0], 0)
            unchanged()
        for index in (6, 7, 8, 9, 10):
            bad = args.copy()
            bad[index] = self.buffer(1)
            self.assertEqual(self.call(64, 1, *bad)[0], 16)
            unchanged()

    def test_staged_inconsistent_and_staged_free_target(self):
        path, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (4,), 3: (7,)})
        ws = common[0]
        self.assertEqual(self.call(18, 5, ws, 4, image), (0, 1))
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        for operation, args in ((1, (4, image, bitmap, target, indexes, images)),
                                (2, (image, bitmap, target, indexes, images))):
            self.assertEqual(self.call(64, operation, *common, *args)[0], 16)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(18, 4, ws, 6, bitmap), (0, 0))
        self.assertEqual(self.call(25, 4, bitmap, 3), (0, 0))
        self.assertEqual(self.call(18, 5, ws, 6, bitmap), (0, 1))
        before = self.contents(ws, size)
        self.assertEqual(self.call(64, 3, *common, 5, bitmap, target, ri, rp)[0], 17)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_empty_full_corrupt_and_stale(self):
        path, original, _, cache = self.database(2, [])
        source, desc, vector = self.work([])
        verify, image, bitmap, target = (self.buffer() for _ in range(4))
        indexes, images, ri, rp = self.buffer(16), self.buffer(2 * PAGE_SIZE), self.buffer(8), self.buffer()
        error, ws = self.call(18, 1, cache, 2)
        self.assertEqual(error, 0)
        common = (ws, source, desc, vector, verify)
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 0))
        self.assertNotEqual(self.call(64, 1, *common, 2, image, bitmap, target, indexes, images)[0], 0)
        self.assertNotEqual(self.call(64, 3, *common, 2, bitmap, target, ri, rp)[0], 0)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

        path, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case()
        ws = common[0]
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images), (0, 0))
        self.assertEqual(self.call(64, 1, *common, 5, image, bitmap, target, indexes, images)[0], 16)
        # Invalid coverage is rejected even though the target itself is in the first range.
        bad, bad_desc, bad_vector = self.work([(2, 4, 6)])
        self.assertEqual(self.call(64, 3, ws, bad, bad_desc, bad_vector, common[4], 5,
                                   bitmap, target, ri, rp)[0], 17)
        self.assertEqual(self.call(11, 4, cache, common[4]), (0, 0))
        self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images)[0], 12)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_release_cross_owner_and_repeat(self):
        path, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case()
        ws = common[0]
        for page in (3, 6):
            size = self.call(6, 11, ws)[1]
            before = self.contents(ws, size)
            self.assertEqual(self.call(64, 3, *common, page, bitmap, target, ri, rp)[0], 16)
            self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 3, *common, 5, bitmap, target, ri, rp), (0, 1))
        size = self.call(6, 11, ws)[1]
        before = self.contents(ws, size)
        self.assertEqual(self.call(64, 3, *common, 5, bitmap, target, ri, rp)[0], 16)
        self.assertEqual(self.contents(ws, size), before)
        self.assertEqual(self.call(64, 1, *common, 5, image, bitmap, target, indexes, images), (0, 5))
        self.assertEqual(self.call(62, 2, *common), (0, 2))
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_staged_changes_match_complete_ownership_inventory(self):
        _, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (4,), 3: (7,)})

        def verify(inventory, expected):
            error, owned = self.call(7, 1, len(inventory))
            self.assertEqual(error, 0)
            for index, page in enumerate(inventory):
                self.assertEqual(self.call(7, 4, owned, index, page), (0, 0))
            error, workspace = self.call(7, 1, len(inventory) + 2)
            self.assertEqual(error, 0)
            self.assertEqual(self.call(66, 2, *common, owned, workspace)[0], expected)

        verify([2, 5, 8, 9], 0)
        self.assertEqual(self.call(64, 1, *common, 4, image, bitmap, target, indexes, images), (0, 4))
        verify([2, 5, 8, 9], 17)
        verify([2, 4, 5, 8, 9], 0)
        self.assertEqual(self.call(64, 3, *common, 5, bitmap, target, ri, rp), (0, 0))
        verify([2, 4, 5, 8, 9], 17)
        verify([2, 4, 8, 9], 0)
        self.assertEqual(self.cached_file_contents(cache), original)

    def test_staged_allocation_sequence_matches_inventory_model(self):
        _, original, cache, common, image, bitmap, target, indexes, images, ri, rp = self.setup_case(
            {6: (2, 4, 5), 3: (7, 8, 9)})
        rng = random.Random(64)
        free = {2, 4, 5, 7, 8, 9}
        owned = set()
        for _ in range(24):
            if free and (not owned or rng.randrange(2)):
                expected = min(free)
                self.assertEqual(self.call(64, 2, *common, image, bitmap, target, indexes, images),
                                 (0, expected))
                free.remove(expected)
                owned.add(expected)
            else:
                page = rng.choice(sorted(owned))
                error, staged = self.call(18, 4, common[0], page, target)
                self.assertEqual(error, 0)
                if staged:
                    self.assertEqual(self.call(18, 6, common[0], page), (0, 1))
                self.assertEqual(self.call(64, 3, *common, page, bitmap, target, ri, rp)[0], 0)
                owned.remove(page)
                free.add(page)
            error, inventory = self.call(7, 1, len(owned))
            self.assertEqual(error, 0)
            for index, page in enumerate(sorted(owned)):
                self.assertEqual(self.call(7, 4, inventory, index, page), (0, 0))
            error, workspace = self.call(7, 1, len(owned) + 2)
            self.assertEqual(error, 0)
            self.assertEqual(self.call(66, 2, *common, inventory, workspace), (0, len(owned)))
        self.assertEqual(self.cached_file_contents(cache), original)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_windows_cross_build(self):
        for linkage in ("static", "shared"):
            manifests = {}
            for name, dependencies in (
                ("page", ()), ("cache", ("page",)), ("journal", ("page",)),
                ("write-set", ("cache", "journal")), ("vector", ()), ("bitmap", ("page",)),
                ("descriptor", ("page", "bitmap")), ("sequence", ("vector", "page", "bitmap", "descriptor")),
                ("verifier", ("cache", "write-set", "vector", "page", "bitmap", "descriptor", "sequence")),
                ("staging", ("page", "cache", "write-set", "bitmap")),
                ("multi", ("page", "cache", "write-set", "vector", "bitmap", "descriptor",
                           "sequence", "verifier", "staging")),
            ):
                _, _, artifact, manifest = build_library(
                    self.root / f"{name}.sqlite", f"multi-{name}-windows-{linkage}",
                    cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                    linkage=linkage, libraries=[manifests[item] for item in dependencies])
                manifests[name] = manifest
            self.assertTrue(artifact.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux linker required")
    def test_static_execution(self):
        path, before, file_id, _ = self.database(6, [(2, 4, 2)], releases={2: (3,)})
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

        collect(self.multi_manifests["static"])
        source, executable = self.root / "multi-static.c", self.root / "multi-static"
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
extern int64_t gubid_lib_64_fn_2(int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t,int64_t *);
int main(int argc, char **argv) {
    int64_t src, desc, verify, image, bitmap, target, indexes, images, vec, result, file, cache, ws;
    if (argc != 2) return 1;
    text path = {(const unsigned char *)argv[1], strlen(argv[1])};
    if (gubid_lib_6_fn_1(path, 1, &file) || gubid_lib_6_fn_8(file, 2, &result)) return 2;
    if (gubid_lib_6_fn_10(32, &src) || gubid_lib_6_fn_10(32, &desc) ||
        gubid_lib_6_fn_10(4096, &verify) || gubid_lib_6_fn_10(4096, &image) ||
        gubid_lib_6_fn_10(4096, &bitmap) || gubid_lib_6_fn_10(4096, &target) ||
        gubid_lib_6_fn_10(16, &indexes) || gubid_lib_6_fn_10(8192, &images) ||
        gubid_lib_7_fn_1(1, &vec)) return 3;
    if (gubid_lib_11_fn_1(file, 1, 123, verify, &cache) ||
        gubid_lib_18_fn_1(cache, 2, &ws) || gubid_lib_60_fn_1(src, 2, 4, 2, &result)) return 4;
    if (gubid_lib_64_fn_2(ws,src,desc,vec,verify,image,bitmap,target,indexes,images,&result) || result != 3) return 5;
    return 0;
}
""")
        subprocess.run([base.CC, str(source), "-Wl,--start-group", *archives,
                        "-Wl,--end-group", "-o", str(executable)], check=True)
        subprocess.run([str(executable), str(path)], check=True)
        self.assertEqual(path.read_bytes(), before)
