import ctypes
import json
import os
import random
import unittest

from gubid.build import build_library
from gubid.stdlib import import_source
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_overflow_writer import build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
from tests.test_page_cache import header
import tests.test_overflow_reader as reader
import tests.test_page_write_set as writes
import tests.test_two_level as base


@unittest.skipUnless(base.CC and base.AR, "C compiler and archiver required")
class OverflowWriterTests(unittest.TestCase):
    buffer = base.TwoLevelTests.buffer
    call = base.TwoLevelTests.call
    contents = base.TwoLevelTests.contents
    tearDown = base.TwoLevelTests.tearDown
    write = base.TwoLevelTests.write
    read_locked = base.TwoLevelTests.read_locked
    open_chain = reader.OverflowReaderTests.open_chain
    close_chain = reader.OverflowReaderTests.close_chain
    make_database = writes.PageWriteSetTests.make_database
    open_journal = writes.PageWriteSetTests.open_journal
    resize_commit = writes.PageWriteSetTests.resize_commit

    @classmethod
    def setUpClass(cls):
        reader.OverflowReaderTests.setUpClass.__func__(cls)
        import_source(22, cls.root / "overflow-writer.sqlite")
        cls.writer_manifests = {}
        for linkage in ("static", "shared"):
            manifests = cls.all_manifests[linkage]
            import_source(18, cls.root / f"writer-set-{linkage}.sqlite")
            _, _, write_artifact, _ = build_library(
                cls.root / f"writer-set-{linkage}.sqlite", f"writer-set-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[manifests["cache"], manifests["journal"]])
            _, _, artifact, manifest = build_library(
                cls.root / "overflow-writer.sqlite", f"overflow-writer-{linkage}", cc=base.CC, ar=base.AR,
                output_root=cls.root / "build", linkage=linkage,
                libraries=[cls.overflow_manifests[linkage]])
            cls.writer_manifests[linkage] = manifest
            if linkage == "shared":
                cls.loaded[18] = ctypes.CDLL(str(write_artifact))
                cls.loaded[22] = ctypes.CDLL(str(artifact))

    @classmethod
    def tearDownClass(cls):
        base.TwoLevelTests.tearDownClass.__func__(cls)

    def test_planned_chains_round_trip(self):
        document = json.loads((base.ROOT / "gubid/data/stdlib/overflow-writer.json").read_text(encoding="utf-8"))
        self.assertEqual(document, generate())
        self.assertEqual(json.loads(self.writer_manifests["shared"].read_text())["exports"], [1, 2])
        rng = random.Random(22022)
        for index, length in enumerate((0, 1, CAPACITY, CAPACITY + 1, CAPACITY * 2 + 19)):
            with self.subTest(length=length):
                expected = rng.randbytes(length)
                source, destination = self.buffer(length + 4), self.buffer(length + 2)
                self.write(source, expected, 4)
                count = (length + CAPACITY - 1) // CAPACITY
                images = self.buffer(count * PAGE_SIZE)
                self.assertEqual(self.call(22, 1, length), (0, count))
                self.assertEqual(self.call(22, 2, 2 if count else 0, source, 4, length, images), (0, count))
                raw = self.contents(images, count * PAGE_SIZE)
                pages = [bytes(PAGE_SIZE)] + [raw[offset:offset + PAGE_SIZE]
                                              for offset in range(0, len(raw), PAGE_SIZE)]
                database, cache = self.open_chain(f"planned-chain-{index}", pages)
                page = self.buffer()
                self.assertEqual(self.call(21, 2, cache, 2 if count else 0, page, destination, 2), (0, length))
                self.assertEqual(self.contents(destination, length + 2)[2:], expected)
                self.close_chain(database, cache)

    def test_invalid_plan_does_not_modify_images(self):
        source, images = self.buffer(CAPACITY + 1), self.buffer(2 * PAGE_SIZE)
        self.write(images, b"unchanged")
        before = self.contents(images, 9)
        self.assertEqual(self.call(22, 1, -1)[0], 16)
        for first, offset, length, target in ((0, 0, 1, images), (MAX_PAGES - 1, 0, CAPACITY + 1, images),
                                               (1, -1, 1, images), (1, CAPACITY + 1, 1, images),
                                               (1, 0, -1, images), (1, 0, 1, images),
                                               (1, 0, 1, source)):
            self.assertEqual(self.call(22, 2, first, source, offset, length, target)[0], 16)
            self.assertEqual(self.contents(images, 9), before)

    @unittest.skipIf(os.name == "nt", "Windows journal publication is not implemented")
    def test_planned_chain_commits_with_journaled_growth(self):
        _, _, database, cache, scratch = self.make_database()
        _, write_set = self.call(18, 1, cache, 1)
        data = bytes(range(251)) * 20
        count = (len(data) + CAPACITY - 1) // CAPACITY
        source, images = self.buffer(len(data)), self.buffer(count * PAGE_SIZE)
        self.write(source, data)
        self.assertEqual(self.call(22, 2, 5, source, 0, len(data), images), (0, count))
        indexes, replacements = self.buffer(8), self.buffer((count + 1) * PAGE_SIZE)
        self.write(replacements, header(123, 5 + count))
        self.assertEqual(self.call(6, 15, images, 0, replacements, PAGE_SIZE, count * PAGE_SIZE), (0, 0))
        journal = self.open_journal("overflow-grow-temp")
        self.assertEqual(self.resize_commit(10, write_set, journal, 2201, scratch, indexes, replacements,
                                            5 + count, "overflow-grow-temp", "overflow-grow-journal"), (0, 0))
        self.assertEqual(self.call(18, 2, write_set), (0, 0))
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        page, destination = self.buffer(), self.buffer(len(data))
        self.assertEqual(self.call(21, 2, cache, 5, page, destination, 0), (0, len(data)))
        self.assertEqual(self.contents(destination, len(data)), data)
        self.assertEqual(self.call(11, 2, cache), (0, 0))
        self.assertEqual(self.call(6, 2, database)[0], 0)

    @unittest.skipUnless(base.MINGW and base.MINGW_AR, "Windows cross-compiler required")
    def test_cross_compiles_for_windows(self):
        manifests = {}
        for name, dependencies in (("page", ()), ("overflow", ("page",)), ("overflow-writer", ("overflow",))):
            _, _, artifact, manifest = build_library(
                self.root / f"{name}.sqlite", f"{name}-writer-windows",
                cc=base.MINGW, ar=base.MINGW_AR, output_root=self.root / "windows-build",
                linkage="static", libraries=[manifests[item] for item in dependencies])
            manifests[name] = manifest
        self.assertTrue(artifact.exists())
