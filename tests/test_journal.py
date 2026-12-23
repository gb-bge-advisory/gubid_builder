import ctypes
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zlib
from contextlib import closing

from gubid.build import build, build_library
from gubid.intention import read_library
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from gubid.stdlib import import_source
from scripts.generate_journal import MAX_ENTRIES, build as generate
from scripts.generate_page_io import MAX_PAGES, PAGE_SIZE
from tests.test_page_io import Value, value
from tests.test_bytes import GraphBuilder


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MINGW = shutil.which("x86_64-w64-mingw32-gcc")
MINGW_AR = shutil.which("x86_64-w64-mingw32-ar")


def metadata(kind, fields):
    page = bytearray(PAGE_SIZE)
    page[:8] = b"GUBID" + kind.encode("ascii") + b"01"
    page[8:12] = PAGE_SIZE.to_bytes(4, "little")
    for index, field in enumerate(fields):
        page[16 + index * 8:24 + index * 8] = field.to_bytes(8, "little")
    page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
    return bytes(page)


def journal_image(identity, original_pages, transaction, entries):
    header = metadata("J", (identity, original_pages, transaction, len(entries)))
    body = b"".join(metadata("R", (identity, transaction, index, zlib.adler32(payload))) + payload
                    for index, payload in entries)
    footer = metadata("E", (identity, original_pages, transaction, len(entries)))
    return header + body + footer


def database_header(identity, pages):
    page = bytearray(PAGE_SIZE)
    page[:8] = b"GUBIDPG1"
    page[8:12] = PAGE_SIZE.to_bytes(4, "little")
    page[16:24] = identity.to_bytes(8, "little")
    page[24:32] = pages.to_bytes(8, "little")
    page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
    return bytes(page)


def alter_page(image, page, changes, reseal=True):
    data = bytearray(image)
    start = page * PAGE_SIZE
    for offset, content in changes.items():
        if isinstance(content, int):
            content = bytes([content])
        data[start + offset:start + offset + len(content)] = content
    if reseal:
        checksum = zlib.adler32(data[start:start + PAGE_SIZE - 4])
        data[start + PAGE_SIZE - 4:start + PAGE_SIZE] = checksum.to_bytes(4, "little")
    return bytes(data)


@unittest.skipUnless(CC and AR, "C compiler and archiver required")
class JournalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        import_source(9, cls.root / "page.sqlite")
        import_source(10, cls.root / "journal.sqlite")
        cls.manifests = {}
        for linkage in ("static", "shared"):
            _, _, page_artifact, page_manifest = build_library(
                cls.root / "page.sqlite", f"page-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage)
            _, _, journal_artifact, journal_manifest = build_library(
                cls.root / "journal.sqlite", f"journal-{linkage}", cc=CC, ar=AR,
                output_root=cls.root / "build", linkage=linkage, libraries=[page_manifest])
            cls.manifests[linkage] = journal_manifest
            if linkage == "shared":
                dependencies = []
                page_document = json.loads(page_manifest.read_text(encoding="utf-8"))
                for dependency in page_document["dependencies"]:
                    manifest = (page_manifest.parent / dependency).resolve()
                    document = json.loads(manifest.read_text(encoding="utf-8"))
                    source = (manifest.parent / document["archive"]).resolve()
                    target = journal_artifact.parent / source.name
                    if source != target:
                        shutil.copyfile(source, target)
                    dependencies.append((document["library_id"], target))
                if os.name == "nt":
                    cls.dll_directory = os.add_dll_directory(str(journal_artifact.parent))
                cls.runtimes = {library_id: ctypes.CDLL(str(path)) for library_id, path in dependencies}
                cls.page = ctypes.CDLL(str(page_artifact))
                cls.library = ctypes.CDLL(str(journal_artifact))

    @classmethod
    def tearDownClass(cls):
        cls.runtimes[6].gubid_positioned_file_cleanup()
        cls.runtimes[3].gubid_bytes_cleanup()
        import _ctypes
        for library in (cls.library, cls.page, *cls.runtimes.values()):
            if os.name == "nt":
                _ctypes.FreeLibrary(library._handle)
            else:
                _ctypes.dlclose(library._handle)
            library._handle = 0
        if os.name == "nt":
            cls.dll_directory.close()
        cls.temp.cleanup()

    def tearDown(self):
        self.runtimes[6].gubid_positioned_file_cleanup()
        self.runtimes[3].gubid_bytes_cleanup()

    def call(self, library_id, operation, *arguments):
        library = self.library if library_id == 10 else self.runtimes[library_id]
        function = getattr(library, f"gubid_lib_{library_id}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        code = function(*arguments, ctypes.byref(result))
        return code, result.value

    def buffer_bytes(self, handle):
        return bytes(self.call(6, 12, handle, index)[1] for index in range(PAGE_SIZE))

    def open_file(self, path, mode=0):
        runtime = self.runtimes[6]
        function = runtime.gubid_lib_6_fn_1
        function.argtypes = [Value, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        self.assertEqual(function(value(str(path).encode("utf-8")), mode, ctypes.byref(result)), 0)
        return result.value

    def test_source_and_metadata_constructors(self):
        source = json.loads((ROOT / "gubid/data/stdlib/journal.json").read_text(encoding="utf-8"))
        self.assertEqual(source, generate())
        manifest = json.loads(self.manifests["shared"].read_text(encoding="utf-8"))
        self.assertEqual(manifest["exports"], list(range(1, 20)))
        intentions = read_library(Path(self.library._name))
        functions = {item["external_id"]: item for item in intentions["exports"]}
        nodes = {item["id"]: item for item in intentions["nodes"]}
        self.assertIn("Validate a complete ordered journal",
                      nodes[functions[5]["local_node_id"]]["intention"])
        self.assertIn("fixed-length", nodes[functions[6]["local_node_id"]]["intention"])
        self.assertTrue(any(item["library_id"] == 9 for item in intentions["imports"]))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        for function, kind, fields in (
            (1, "J", (123, 10, 456, 2)),
            (2, "R", (123, 456, 9, 2**32 - 1)),
            (3, "E", (123, 10, 456, 2)),
        ):
            self.assertEqual(self.call(10, function, buffer, *fields)[0], 0)
            self.assertEqual(self.buffer_bytes(buffer), metadata(kind, fields))
        before = self.buffer_bytes(buffer)
        for operation, fields in (
            (1, (0, 10, 1, 1)), (1, (1, 0, 1, 1)), (1, (1, MAX_PAGES + 1, 1, 1)),
            (1, (1, 2, 0, 1)), (1, (1, 2, 1, 0)), (1, (1, 2, 1, 3)),
            (1, (1, MAX_PAGES, 1, MAX_ENTRIES + 1)),
            (2, (0, 1, 0, 0)), (2, (1, 0, 0, 0)), (2, (1, 1, -1, 0)),
            (2, (1, 1, MAX_PAGES, 0)), (2, (1, 1, 0, -1)), (2, (1, 1, 0, 2**32)),
            (3, (1, 2, 1, 3)),
        ):
            with self.subTest(operation=operation, fields=fields):
                self.assertEqual(self.call(10, operation, buffer, *fields)[0], 18)
                self.assertEqual(self.buffer_bytes(buffer), before)
        self.assertEqual(self.call(6, 16, buffer, PAGE_SIZE - 1)[0], 0)
        self.assertEqual(self.call(10, 1, buffer, 1, 1, 1, 1)[0], 16)
        self.assertEqual(self.call(10, 4, buffer)[0], 16)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_fixed_length_replay_validates_then_restores_and_is_repeatable(self):
        old_pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        changed_pages = [bytes([index]) * PAGE_SIZE for index in (77, 88)]
        original = database_header(123, 3) + b"".join(old_pages)
        modified = database_header(123, 3) + b"".join(changed_pages)
        journal = journal_image(123, 3, 456, [(1, old_pages[0]), (2, old_pages[1])])
        db_path = self.root / "replay-database"
        journal_path = self.root / "replay-journal"
        db_path.write_bytes(modified)
        journal_path.write_bytes(journal)
        database = self.open_file(db_path, 1)
        source = self.open_file(journal_path, 1)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        self.assertEqual(self.call(10, 6, database, source, buffer, 123)[0], 12)
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        self.assertEqual(self.call(10, 6, database, source, buffer, 123)[0], 12)
        self.assertEqual(self.call(6, 8, source, 1)[0], 0)
        self.assertEqual(self.call(10, 6, database, source, buffer, 123)[0], 12)
        self.assertEqual(self.call(6, 9, source)[0], 0)
        self.assertEqual(self.call(6, 8, source, 2)[0], 0)
        self.assertEqual(self.call(10, 6, database, source, buffer, 123), (0, 0))
        self.assertEqual(self.call(10, 6, database, source, buffer, 123), (0, 0))
        self.assertEqual(self.call(6, 9, source)[0], 0)
        self.assertEqual(self.call(6, 9, database)[0], 0)
        self.assertEqual(self.call(6, 2, source)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        self.assertEqual(journal_path.read_bytes(), journal)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_prepare_single_writes_and_syncs_valid_journal_without_touching_database(self):
        pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        database_bytes = database_header(123, 3) + b"".join(pages)
        db_path, journal_path = self.root / "prepare-db", self.root / "prepare-journal"
        db_path.write_bytes(database_bytes)
        journal_path.write_bytes(b"")
        database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        self.assertEqual(self.call(10, 7, database, journal, buffer, 123, 456, 2)[0], 12)
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
        self.assertEqual(self.call(10, 7, database, journal, buffer, 123, 456, 2), (0, 0))
        self.assertEqual(self.call(10, 5, journal, buffer, 123), (0, 1))
        self.assertEqual(self.call(10, 7, database, journal, buffer, 123, 456, 2)[0], 12)
        self.assertEqual(self.call(6, 9, journal)[0], 0)
        self.assertEqual(self.call(6, 9, database)[0], 0)
        self.assertEqual(self.call(6, 2, journal)[0], 0)
        self.assertEqual(self.call(6, 2, database)[0], 0)
        self.assertEqual(db_path.read_bytes(), database_bytes)
        self.assertEqual(journal_path.read_bytes(), journal_image(123, 3, 456, [(2, pages[1])]))
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_prepare_single_rejects_bad_inputs_before_journal_write(self):
        original = database_header(123, 3) + bytes([77]) * PAGE_SIZE * 2
        cases = (
            (original, b"", 124, 456, 1, 17),
            (original, b"", 123, 0, 1, 18),
            (original, b"", 123, 456, 0, 16),
            (original, b"", 123, 456, -1, 16),
            (original, b"", 123, 456, 3, 16),
            (original, b"existing", 123, 456, 1, 12),
            (original[:-1], b"", 123, 456, 1, 17),
        )
        _, buffer = self.call(6, 10, PAGE_SIZE)
        for database_bytes, journal_bytes, identity, transaction, index, error in cases:
            with self.subTest(identity=identity, transaction=transaction, index=index,
                              journal_length=len(journal_bytes), database_length=len(database_bytes)):
                db_path, journal_path = self.root / "prepare-reject-db", self.root / "prepare-reject-journal"
                db_path.write_bytes(database_bytes)
                journal_path.write_bytes(journal_bytes)
                database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
                self.assertEqual(self.call(10, 7, database, journal, buffer, identity, transaction, index)[0],
                                 error)
                self.assertEqual(self.call(6, 9, journal)[0], 0)
                self.assertEqual(self.call(6, 9, database)[0], 0)
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), database_bytes)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_prepare_many_validates_indexes_and_replays_selected_pages(self):
        rng = random.Random(138)
        pages = [rng.randbytes(PAGE_SIZE) for _ in range(5)]
        original = database_header(123, 6) + b"".join(pages)
        db_path, journal_path = self.root / "many-db", self.root / "many-journal"
        db_path.write_bytes(original)
        journal_path.write_bytes(b"")
        database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 24)
        self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 456, indexes)[0], 12)
        for handle in (database, journal):
            self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
        self.assertEqual(self.call(10, 8, database, database, buffer, 123, 456, indexes)[0], 12)
        self.assertEqual(self.call(10, 8, database, journal, buffer, 124, 456, indexes)[0], 17)
        self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 0, indexes)[0], 18)

        def set_indexes(values):
            self.assertEqual(self.call(6, 16, indexes, len(values) * 8)[0], 0)
            for position, index in enumerate(values):
                for offset, byte in enumerate(index.to_bytes(8, "little")):
                    self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)

        def read_locked(handle):
            error, size = self.call(6, 5, handle)
            self.assertEqual(error, 0)
            read = self.runtimes[6].gubid_lib_6_fn_3
            read.argtypes = [ctypes.c_int64] * 3 + [ctypes.POINTER(Value)]
            read.restype = ctypes.c_int64
            result = Value()
            self.assertEqual(read(handle, 0, size, ctypes.byref(result)), 0)
            return ctypes.string_at(result.data, result.length)

        write = self.runtimes[6].gubid_lib_6_fn_4
        write.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        write.restype = ctypes.c_int64
        for invalid, error in (([], 16), ([0], 16), ([1, 1], 16), ([3, 2], 16),
                               ([1, 6], 16), ([1, 2**63], 17), ([1, 2, 3, 4, 5, 6], 16)):
            with self.subTest(invalid=invalid):
                set_indexes(invalid)
                self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 456, indexes)[0], error)
                self.assertEqual(read_locked(journal), b"")
                self.assertEqual(read_locked(database), original)
        self.assertEqual(self.call(6, 16, indexes, 7)[0], 0)
        self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 456, indexes)[0], 16)
        self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 456, buffer)[0], 12)
        self.assertEqual(read_locked(journal), b"")

        set_indexes([1, 3, 5])
        self.assertEqual(self.call(10, 8, database, journal, buffer, 123, 456, indexes), (0, 0))
        expected = journal_image(123, 6, 456, [(i, pages[i - 1]) for i in (1, 3, 5)])
        self.assertEqual(read_locked(journal), expected)
        self.assertEqual(read_locked(database), original)
        for index in (1, 3, 5):
            result = ctypes.c_int64(-1)
            self.assertEqual(write(database, index * PAGE_SIZE, value(bytes([index]) * PAGE_SIZE),
                                   ctypes.byref(result)), 0)
        self.assertEqual(self.call(10, 6, database, journal, buffer, 123), (0, 0))
        self.assertEqual(read_locked(database), original)
        self.assertEqual(read_locked(journal), expected)
        for handle in (journal, database):
            self.assertEqual(self.call(6, 9, handle)[0], 0)
            self.assertEqual(self.call(6, 2, handle)[0], 0)
        for handle in (buffer, indexes):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    def test_prepare_and_publish_preserves_database_and_checks_destination(self):
        pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        original = database_header(123, 3) + b"".join(pages)
        database_path = self.root / "coordinator-db"
        temporary_path = self.root / "coordinator-temp"
        published_path = self.root / "coordinator-journal"
        other_path = self.root / "coordinator-other"
        other_path.write_bytes(b"other")
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 16)
        self.assertEqual(self.call(6, 13, indexes, 0, 1)[0], 0)
        self.assertEqual(self.call(6, 13, indexes, 8, 2)[0], 0)
        operation = self.library.gubid_lib_10_fn_9
        operation.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        cases = (
            ("invalid indexes", "coordinator-db", False, 0, 16),
            ("wrong database path", "coordinator-other", False, 1, 12),
            ("existing journal", "coordinator-db", True, 1, 12 if os.name == "nt" else 11),
            ("success", "coordinator-db", False, 1, 12 if os.name == "nt" else 0),
        )
        for label, db_name, exists, first_index, expected in cases:
            with self.subTest(case=label):
                database_path.write_bytes(original)
                temporary_path.write_bytes(b"")
                if exists:
                    published_path.write_bytes(b"existing")
                elif published_path.exists():
                    published_path.unlink()
                self.assertEqual(self.call(6, 13, indexes, 0, first_index)[0], 0)
                db, journal = self.open_file(database_path, 1), self.open_file(temporary_path, 1)
                for handle in (db, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                result = ctypes.c_int64(-1)
                error = operation(db, journal, buffer, 123, 456, indexes,
                                  value(str(self.root).encode("utf-8")),
                                  value(db_name.encode("utf-8")),
                                  value(temporary_path.name.encode("utf-8")),
                                  value(published_path.name.encode("utf-8")), ctypes.byref(result))
                self.assertEqual(error, expected)
                if not error:
                    self.assertEqual(result.value, 0)
                for handle in (journal, db):
                    self.assertEqual(self.call(6, 9, handle)[0], 0)
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(database_path.read_bytes(), original)
                self.assertEqual(other_path.read_bytes(), b"other")
                prepared = journal_image(123, 3, 456, [(1, pages[0]), (2, pages[1])])
                if label == "success" and os.name != "nt":
                    self.assertFalse(temporary_path.exists())
                    self.assertEqual(published_path.read_bytes(), prepared)
                else:
                    self.assertEqual(temporary_path.read_bytes(), b"" if first_index == 0 else prepared)
                    self.assertEqual(published_path.exists(), exists)
                    if exists:
                        self.assertEqual(published_path.read_bytes(), b"existing")
        for handle in (indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    def test_checked_recovery_restores_then_removes_only_matching_journal(self):
        pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        changed = [bytes([index]) * PAGE_SIZE for index in (77, 88)]
        original = database_header(123, 3) + b"".join(pages)
        modified = database_header(123, 3) + b"".join(changed)
        image = journal_image(123, 3, 456, [(1, pages[0]), (2, pages[1])])
        db_path, journal_path = self.root / "recovery-db", self.root / "recovery-journal"
        other = self.root / "recovery-other"
        other.write_bytes(b"other")
        _, buffer = self.call(6, 10, PAGE_SIZE)
        operation = self.library.gubid_lib_10_fn_10
        operation.argtypes = [ctypes.c_int64] * 4 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        cases = (
            ("wrong database path", "recovery-other", "recovery-journal", image, 123, 12),
            ("wrong journal path", "recovery-db", "recovery-other", image, 123, 12),
            ("bad identity", "recovery-db", "recovery-journal", image, 124, 17),
            ("corrupt journal", "recovery-db", "recovery-journal", image[:-1], 123, 17),
            ("success", "recovery-db", "recovery-journal", image, 123, 0),
        )
        for label, db_name, journal_name, journal_bytes, identity, expected in cases:
            with self.subTest(case=label):
                db_path.write_bytes(modified)
                journal_path.write_bytes(journal_bytes)
                database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                for handle in (database, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                result = ctypes.c_int64(-1)
                error = operation(database, journal, buffer, identity, value(str(self.root).encode("utf-8")),
                                  value(db_name.encode("utf-8")), value(journal_name.encode("utf-8")),
                                  ctypes.byref(result))
                self.assertEqual(error, 12 if os.name == "nt" else expected)
                for handle in (journal, database):
                    self.assertEqual(self.call(6, 9, handle)[0], 0)
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                success = label == "success" and os.name != "nt"
                if success:
                    self.assertEqual(result.value, 0)
                self.assertEqual(db_path.read_bytes(), original if success else modified)
                self.assertEqual(journal_path.exists(), not success)
                if not success:
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
                self.assertEqual(other.read_bytes(), b"other")
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_recover_on_open_discovers_validates_and_closes_journal(self):
        pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        changed = [bytes([index]) * PAGE_SIZE for index in (77, 88)]
        original = database_header(123, 3) + b"".join(pages)
        modified = database_header(123, 3) + b"".join(changed)
        image = journal_image(123, 3, 456, [(1, pages[0]), (2, pages[1])])
        db_path, journal_path = self.root / "open-db", self.root / "open-journal"
        _, buffer = self.call(6, 10, PAGE_SIZE)
        operation = self.library.gubid_lib_10_fn_12
        operation.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        cases = (
            ("no journal", None, 123, 0, 0),
            ("wrong identity", None, 124, 17, None),
            ("invalid identity", None, 0, 18, None),
            ("corrupt journal", image[:-1], 123, 17, None),
            ("valid journal", image, 123, 0, 1),
        )
        for label, journal_bytes, identity, expected, returned in cases:
            with self.subTest(case=label):
                db_path.write_bytes(modified)
                if journal_path.exists():
                    journal_path.unlink()
                if journal_bytes is not None:
                    journal_path.write_bytes(journal_bytes)
                database = self.open_file(db_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                result = ctypes.c_int64(-1)
                arguments = (database, buffer, identity, value(str(self.root).encode("utf-8")),
                             value(db_path.name.encode()), value(journal_path.name.encode()),
                             ctypes.byref(result))
                error = operation(*arguments)
                if os.name == "nt" and journal_bytes is not None:
                    expected = 12
                self.assertEqual(error, expected)
                if not error:
                    self.assertEqual(result.value, returned)
                if label == "corrupt journal" and os.name != "nt":
                    self.assertEqual(operation(*arguments), 17)
                if label == "valid journal" and os.name != "nt":
                    self.assertEqual(operation(*arguments), 0)
                    self.assertEqual(result.value, 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                success = label == "valid journal" and os.name != "nt"
                self.assertEqual(db_path.read_bytes(), original if success else modified)
                self.assertEqual(journal_path.exists(), journal_bytes is not None and not success)
                if journal_path.exists():
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_open_database_recovers_and_releases_locks_on_error(self):
        old, changed = bytes([11]) * PAGE_SIZE, bytes([77]) * PAGE_SIZE
        header = database_header(123, 2)
        image = journal_image(123, 2, 456, [(1, old)])
        db_path, journal_path = self.root / "open-db-wrapper", self.root / "open-journal-wrapper"
        _, buffer = self.call(6, 10, PAGE_SIZE)
        operation = self.library.gubid_lib_10_fn_13
        operation.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                              ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        cases = (
            ("no journal", None, 123, db_path.name, 0),
            ("valid journal", image, 123, db_path.name, 0),
            ("corrupt journal", image[:-1], 123, db_path.name, 17),
            ("corrupt header", None, 123, db_path.name, 17),
            ("corrupt header with journal", image, 123, db_path.name, 17),
            ("wrong identity", None, 124, db_path.name, 17),
            ("wrong path", None, 123, "missing-db", 10),
            ("invalid identity", None, 0, db_path.name, 18),
        )
        for label, journal_bytes, identity, db_name, expected in cases:
            with self.subTest(case=label):
                initial = (alter_page(header, 0, {0: 0}, reseal=False)
                           if label.startswith("corrupt header") else header) + changed
                db_path.write_bytes(initial)
                if journal_path.exists():
                    journal_path.unlink()
                if journal_bytes is not None:
                    journal_path.write_bytes(journal_bytes)
                result = ctypes.c_int64(-1)
                arguments = (value(str(db_path).encode("utf-8")), buffer, identity,
                             value(str(self.root).encode("utf-8")), value(db_name.encode("utf-8")),
                             value(journal_path.name.encode("utf-8")), ctypes.byref(result))
                error = operation(*arguments)
                if os.name == "nt" and journal_bytes is not None:
                    expected = 12
                self.assertEqual(error, expected)
                if error:
                    self.assertEqual(operation(*arguments), expected)
                    probe = self.open_file(db_path, 1)
                    self.assertEqual(self.call(6, 8, probe, 2)[0], 0)
                    self.assertEqual(self.call(6, 2, probe)[0], 0)
                else:
                    self.assertGreater(result.value, 0)
                    self.assertEqual(self.call(6, 21, result.value), (0, 2))
                    probe = self.open_file(db_path, 1)
                    self.assertEqual(self.call(6, 8, probe, 2)[0], 12)
                    self.assertEqual(self.call(6, 2, probe)[0], 0)
                    self.assertEqual(self.call(6, 2, result.value)[0], 0)
                success = label == "valid journal" and os.name != "nt"
                self.assertEqual(db_path.read_bytes(), header + old if success else initial)
                self.assertEqual(journal_path.exists(), journal_bytes is not None and not success)

        db_path.write_bytes(header + changed)
        if journal_path.exists():
            journal_path.unlink()
        held = self.open_file(db_path, 1)
        self.assertEqual(self.call(6, 8, held, 2)[0], 0)
        arguments = (value(str(db_path).encode()), buffer, 123, value(str(self.root).encode()),
                     value(db_path.name.encode()), value(journal_path.name.encode()), ctypes.byref(result))
        self.assertEqual(operation(*arguments), 12)
        self.assertEqual(operation(*arguments), 12)
        self.assertEqual(self.call(6, 2, held)[0], 0)
        probe = self.open_file(db_path, 1)
        self.assertEqual(self.call(6, 8, probe, 2)[0], 0)
        self.assertEqual(self.call(6, 2, probe)[0], 0)
        journal_path.write_bytes(image)
        held = self.open_file(journal_path, 1)
        self.assertEqual(self.call(6, 8, held, 2)[0], 0)
        self.assertEqual(operation(*arguments), 12)
        self.assertEqual(operation(*arguments), 12)
        probe = self.open_file(db_path, 1)
        self.assertEqual(self.call(6, 8, probe, 2)[0], 0)
        self.assertEqual(self.call(6, 2, probe)[0], 0)
        self.assertEqual(self.call(6, 2, held)[0], 0)
        missing = (value(str(self.root / "missing-open-db").encode()), *arguments[1:])
        self.assertEqual(operation(*missing), 10)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_fixed_page_commit_validates_and_replaces_only_journaled_pages(self):
        pages = [bytes([index]) * PAGE_SIZE for index in (11, 22, 33)]
        changed = [bytes([index]) * PAGE_SIZE for index in (77, 88)]
        original = database_header(123, 4) + b"".join(pages)
        expected = database_header(123, 4) + changed[0] + pages[1] + changed[1]
        db_path, temporary, published = (self.root / name for name in ("commit-db", "commit-temp", "commit-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 16)
        _, replacement = self.call(6, 10, 2 * PAGE_SIZE)
        self.assertEqual(self.call(6, 13, indexes, 0, 1)[0], 0)
        self.assertEqual(self.call(6, 13, indexes, 8, 3)[0], 0)
        for index, byte in enumerate((77, 88)):
            self.assertEqual(self.call(6, 14, replacement, index * PAGE_SIZE, PAGE_SIZE, byte)[0], 0)
        commit = self.library.gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        cases = (
            ("short replacements", 2 * PAGE_SIZE - 1, 1, False, 16),
            ("invalid page index", 2 * PAGE_SIZE, 0, False, 16),
            ("existing journal", 2 * PAGE_SIZE, 1, True, 12 if os.name == "nt" else 11),
            ("success", 2 * PAGE_SIZE, 1, False, 12 if os.name == "nt" else 0),
        )
        for label, size, index, exists, error in cases:
            with self.subTest(case=label):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if exists:
                    published.write_bytes(b"existing")
                elif published.exists():
                    published.unlink()
                self.assertEqual(self.call(6, 16, replacement, size)[0], 0)
                if size == 2 * PAGE_SIZE:
                    self.assertEqual(self.call(6, 14, replacement, PAGE_SIZE, PAGE_SIZE, 88)[0], 0)
                self.assertEqual(self.call(6, 13, indexes, 0, index)[0], 0)
                db, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
                for handle in (db, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                output = ctypes.c_int64(-1)
                if label == "success":
                    for alias in (buffer, indexes):
                        self.assertEqual(commit(db, journal, buffer, 123, 456, indexes, alias,
                                                value(str(self.root).encode("utf-8")),
                                                value(db_path.name.encode("utf-8")),
                                                value(temporary.name.encode("utf-8")),
                                                value(published.name.encode("utf-8")), ctypes.byref(output)), 12)
                result = commit(db, journal, buffer, 123, 456, indexes, replacement,
                                value(str(self.root).encode("utf-8")), value(db_path.name.encode("utf-8")),
                                value(temporary.name.encode("utf-8")), value(published.name.encode("utf-8")),
                                ctypes.byref(output))
                self.assertEqual(result, error)
                if result == 0:
                    self.assertEqual(output.value, 0)
                for handle in (journal, db):
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), expected if result == 0 else original)
                self.assertEqual(published.exists(), exists)
                if exists:
                    self.assertEqual(published.read_bytes(), b"existing")
                self.assertEqual(temporary.exists(), result != 0)
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_fixed_page_commit_matches_randomized_reference(self):
        rng = random.Random(4809)
        db_path, temporary, published = (self.root / name for name in ("random-commit-db",
                                                                       "random-commit-temp",
                                                                       "random-commit-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        commit = self.library.gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        for case in range(12):
            with self.subTest(case=case):
                page_count = rng.randrange(2, 10)
                pages = [rng.randbytes(PAGE_SIZE) for _ in range(page_count - 1)]
                selected = sorted(rng.sample(range(1, page_count), rng.randrange(1, page_count)))
                changed = [rng.randbytes(PAGE_SIZE) for _ in selected]
                expected_pages = list(pages)
                for index, content in zip(selected, changed):
                    expected_pages[index - 1] = content
                header = database_header(123, page_count)
                db_path.write_bytes(header + b"".join(pages))
                temporary.write_bytes(b"")
                db, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
                _, indexes = self.call(6, 10, len(selected) * 8)
                _, replacement = self.call(6, 10, len(selected) * PAGE_SIZE)
                output = ctypes.c_int64()
                encoded = b"".join(index.to_bytes(8, "little") for index in selected)
                self.assertEqual(copy(indexes, 0, value(encoded), ctypes.byref(output)), 0)
                self.assertEqual(copy(replacement, 0, value(b"".join(changed)), ctypes.byref(output)), 0)
                for handle in (db, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                self.assertEqual(commit(db, journal, buffer, 123, case + 1, indexes, replacement,
                                        value(str(self.root).encode("utf-8")), value(db_path.name.encode()),
                                        value(temporary.name.encode()), value(published.name.encode()),
                                        ctypes.byref(output)), 0)
                for handle in (journal, db):
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                for handle in (indexes, replacement):
                    self.assertEqual(self.call(6, 17, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), header + b"".join(expected_pages))
                self.assertFalse(temporary.exists())
                self.assertFalse(published.exists())
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_replay_matches_reference_for_varied_page_sets(self):
        rng = random.Random(1837)
        db_path, journal_path = self.root / "random-db", self.root / "random-journal"
        _, buffer = self.call(6, 10, PAGE_SIZE)
        for case in range(12):
            page_count = rng.randrange(2, 10)
            original_pages = [rng.randbytes(PAGE_SIZE) for _ in range(page_count - 1)]
            indexes = sorted(rng.sample(range(1, page_count), rng.randrange(1, page_count)))
            modified_pages = list(original_pages)
            for index in indexes:
                modified_pages[index - 1] = rng.randbytes(PAGE_SIZE)
            header = database_header(123, page_count)
            db_path.write_bytes(header + b"".join(modified_pages))
            journal_path.write_bytes(journal_image(
                123, page_count, case + 1, [(index, original_pages[index - 1]) for index in indexes]))
            database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            self.assertEqual(self.call(6, 8, source, 2)[0], 0)
            self.assertEqual(self.call(10, 6, database, source, buffer, 123), (0, 0))
            self.assertEqual(self.call(6, 9, source)[0], 0)
            self.assertEqual(self.call(6, 9, database)[0], 0)
            self.assertEqual(self.call(6, 2, source)[0], 0)
            self.assertEqual(self.call(6, 2, database)[0], 0)
            self.assertEqual(db_path.read_bytes(), header + b"".join(original_pages))
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_replay_rejects_bad_inputs_before_any_database_write(self):
        payload = bytes([11]) * PAGE_SIZE
        original = database_header(123, 3) + bytes([77]) * PAGE_SIZE * 2
        good = journal_image(123, 3, 456, [(1, payload)])
        cases = {
            "damaged footer": (original, alter_page(good, 3, {0: 0}, False), 123, 17),
            "wrong expected identity": (original, good, 124, 17),
            "different database identity": (database_header(124, 3) + original[PAGE_SIZE:], good, 123, 17),
            "different database count": (database_header(123, 2) + original[PAGE_SIZE:2 * PAGE_SIZE],
                                         good, 123, 17),
            "partial database": (original[:-1], good, 123, 17),
            "damaged database header": (bytes(PAGE_SIZE) + original[PAGE_SIZE:], good, 123, 17),
            "header preimage": (original, journal_image(123, 3, 456, [(0, bytes(PAGE_SIZE))]), 123, 17),
        }
        _, buffer = self.call(6, 10, PAGE_SIZE)
        for label, (database_bytes, journal_bytes, expected_id, error) in cases.items():
            with self.subTest(label=label):
                db_path, journal_path = self.root / "reject-db", self.root / "reject-journal"
                db_path.write_bytes(database_bytes)
                journal_path.write_bytes(journal_bytes)
                database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                self.assertEqual(self.call(6, 8, source, 2)[0], 0)
                self.assertEqual(self.call(10, 6, database, source, buffer, expected_id)[0], error)
                self.assertEqual(self.call(6, 9, source)[0], 0)
                self.assertEqual(self.call(6, 9, database)[0], 0)
                self.assertEqual(self.call(6, 2, source)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), database_bytes)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_header_and_growth_replay_validates_before_restoring(self):
        header = database_header(123, 3)
        old_pages = [bytes([11]) * PAGE_SIZE, bytes([22]) * PAGE_SIZE]
        original = header + b"".join(old_pages)
        damaged = bytes(PAGE_SIZE) + bytes([77]) * PAGE_SIZE + old_pages[1] + b"partial-growth"
        image = journal_image(123, 3, 456, [(0, header), (1, old_pages[0])])
        complete = journal_image(123, 3, 456, [(0, header), (1, old_pages[0]), (2, old_pages[1])])
        cases = (
            ("growth", damaged, image, 123, 0),
            ("no growth", damaged[:len(original)], image, 123, 0),
            ("short database", damaged[:len(original) - 1], image, 123, 17),
            ("missing last page", damaged[:PAGE_SIZE * 2], complete, 123, 0),
            ("partial last page", damaged[:PAGE_SIZE * 2 + 23], complete, 123, 0),
            ("missing multiple pages", damaged[:PAGE_SIZE + 17], complete, 123, 0),
            ("empty file", b"", complete, 123, 0),
            ("gap in missing tail", damaged[:PAGE_SIZE + 17],
             journal_image(123, 3, 456, [(0, header), (2, old_pages[1])]), 123, 17),
            ("corrupt missing preimage", damaged[:PAGE_SIZE * 2],
             alter_page(complete, 6, {0: 0}, False), 123, 17),
            ("missing header", damaged, journal_image(123, 3, 456, [(1, old_pages[0])]), 123, 17),
            ("bad preimage checksum", damaged, alter_page(image, 2, {0: 0}, False), 123, 17),
            ("bad header", damaged,
             journal_image(123, 3, 456, [(0, bytes(PAGE_SIZE)), (1, old_pages[0])]), 123, 17),
            ("wrong header identity", damaged,
             journal_image(123, 3, 456, [(0, database_header(124, 3)), (1, old_pages[0])]), 123, 17),
            ("wrong header length", damaged,
             journal_image(123, 3, 456, [(0, database_header(123, 2)), (1, old_pages[0])]), 123, 17),
            ("bad footer", damaged, alter_page(image, 5, {0: 0}, False), 123, 17),
            ("wrong identity", damaged, image, 124, 17),
        )
        db_path, journal_path = self.root / "growth-replay-db", self.root / "growth-replay-journal"
        _, buffer = self.call(6, 10, PAGE_SIZE)
        for label, db_bytes, journal_bytes, identity, error in cases:
            with self.subTest(case=label):
                db_path.write_bytes(db_bytes)
                journal_path.write_bytes(journal_bytes)
                database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                self.assertEqual(self.call(10, 14, journal, buffer, identity)[0], 12)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
                self.assertEqual(self.call(10, 15, database, journal, buffer, identity)[0], error)
                if not error:
                    self.assertEqual(self.call(10, 14, journal, buffer, identity), (0, 3))
                    self.assertEqual(self.call(10, 15, database, journal, buffer, identity), (0, 0))
                self.assertEqual(self.call(6, 2, journal)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), original if not error else db_bytes)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
        db_path.write_bytes(original)
        database = self.open_file(db_path, 1)
        self.assertEqual(self.call(6, 8, database, 2)[0], 0)
        self.assertEqual(self.call(10, 15, database, database, buffer, 123)[0], 12)
        self.assertEqual(self.call(6, 2, database)[0], 0)

        rng = random.Random(143)
        for case in range(10):
            page_count = rng.randrange(2, 8)
            original_pages = [rng.randbytes(PAGE_SIZE) for _ in range(page_count - 1)]
            indexes = sorted(rng.sample(range(1, page_count), rng.randrange(page_count)))
            header = database_header(123, page_count)
            entries = [(0, header)] + [(index, original_pages[index - 1]) for index in indexes]
            changed_pages = list(original_pages)
            for index in indexes:
                changed_pages[index - 1] = rng.randbytes(PAGE_SIZE)
            db_path.write_bytes(rng.randbytes(PAGE_SIZE) + b"".join(changed_pages) +
                                rng.randbytes(rng.randrange(PAGE_SIZE + 1)))
            journal_path.write_bytes(journal_image(123, page_count, case + 1, entries))
            database, journal = self.open_file(db_path, 1), self.open_file(journal_path, 1)
            self.assertEqual(self.call(6, 8, database, 2)[0], 0)
            self.assertEqual(self.call(6, 8, journal, 2)[0], 0)
            self.assertEqual(self.call(10, 15, database, journal, buffer, 123), (0, 0))
            self.assertEqual(self.call(6, 2, journal)[0], 0)
            self.assertEqual(self.call(6, 2, database)[0], 0)
            self.assertEqual(db_path.read_bytes(), header + b"".join(original_pages))
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_prepare_and_publish_header_journals(self):
        header = database_header(123, 3)
        pages = [header, bytes([11]) * PAGE_SIZE, bytes([22]) * PAGE_SIZE]
        original = b"".join(pages)
        db_path, temporary, published = (self.root / name for name in
                                          ("growth-prepare-db", "growth-prepare-temp", "growth-prepare-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        publish = self.library.gubid_lib_10_fn_17
        publish.argtypes = [ctypes.c_int64] * 6 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        cases = (
            ("empty", [], 16), ("missing header", [1], 16), ("duplicate", [0, 0], 16),
            ("unordered", [0, 2, 1], 16), ("outside database", [0, 3], 16),
            ("too many", [0, 1, 2, 3], 16), ("header only", [0], 0),
            ("all pages", [0, 1, 2], 0), ("publish", [0, 2], 0 if os.name != "nt" else 12),
        )
        for label, selected, expected in cases:
            with self.subTest(case=label):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
                for position, index in enumerate(selected):
                    for offset, byte in enumerate(index.to_bytes(8, "little")):
                        self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
                database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
                for handle in (database, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                if label == "publish":
                    result = ctypes.c_int64(-1)
                    error = publish(database, journal, buffer, 123, 456, indexes,
                                    value(str(self.root).encode()), value(db_path.name.encode()),
                                    value(temporary.name.encode()), value(published.name.encode()),
                                    ctypes.byref(result))
                else:
                    error, _ = self.call(10, 16, database, journal, buffer, 123, 456, indexes)
                self.assertEqual(error, expected)
                for handle in (journal, database):
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                if selected and label in ("header only", "all pages", "publish"):
                    image = journal_image(123, 3, 456, [(index, pages[index]) for index in selected])
                    self.assertEqual((published if label == "publish" and not error else temporary).read_bytes(),
                                     image)
                else:
                    self.assertEqual(temporary.read_bytes(), b"")
        for handle in (indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    def test_open_recovers_header_journals_and_rejects_invalid_preimages(self):
        header, page = database_header(123, 2), bytes([11]) * PAGE_SIZE
        initial = bytes(PAGE_SIZE) + bytes([77]) * PAGE_SIZE + b"incomplete-growth"
        image = journal_image(123, 2, 456, [(0, header), (1, page)])
        cases = (
            ("valid", image, 0),
            ("invalid header", journal_image(123, 2, 456, [(0, bytes(PAGE_SIZE)), (1, page)]), 17),
            ("truncated journal", image[:-1], 17),
        )
        db_path, journal_path = self.root / "growth-open-db", self.root / "growth-open-journal"
        _, buffer = self.call(6, 10, PAGE_SIZE)
        operation = self.library.gubid_lib_10_fn_13
        operation.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                              ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        for label, journal_bytes, expected in cases:
            with self.subTest(case=label):
                db_path.write_bytes(initial)
                journal_path.write_bytes(journal_bytes)
                handle = ctypes.c_int64(-1)
                error = operation(value(str(db_path).encode()), buffer, 123, value(str(self.root).encode()),
                                  value(db_path.name.encode()), value(journal_path.name.encode()),
                                  ctypes.byref(handle))
                self.assertEqual(error, 12 if os.name == "nt" else expected)
                if not error:
                    self.assertEqual(self.call(6, 21, handle.value), (0, 2))
                    self.assertEqual(self.call(6, 2, handle.value)[0], 0)
                    self.assertEqual(db_path.read_bytes(), header + page)
                    self.assertFalse(journal_path.exists())
                else:
                    self.assertEqual(db_path.read_bytes(), initial)
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
                    probe = self.open_file(db_path, 1)
                    self.assertEqual(self.call(6, 8, probe, 2)[0], 0)
                    self.assertEqual(self.call(6, 2, probe)[0], 0)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_open_rejects_short_database_with_missing_tail_preimage(self):
        db_path, journal_path = self.root / "short-open-db", self.root / "short-open-journal"
        header = database_header(123, 3)
        original = bytes(PAGE_SIZE) + bytes([77]) * 17
        image = journal_image(123, 3, 456, [(0, header), (2, bytes([22]) * PAGE_SIZE)])
        db_path.write_bytes(original)
        journal_path.write_bytes(image)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        operation = self.library.gubid_lib_10_fn_13
        operation.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                              ctypes.POINTER(ctypes.c_int64)]
        operation.restype = ctypes.c_int64
        handle = ctypes.c_int64(-1)
        arguments = (value(str(db_path).encode()), buffer, 123, value(str(self.root).encode()),
                     value(db_path.name.encode()), value(journal_path.name.encode()), ctypes.byref(handle))
        for _ in range(2):
            self.assertEqual(operation(*arguments), 12 if os.name == "nt" else 17)
            self.assertEqual(db_path.read_bytes(), original)
            self.assertEqual(journal_path.read_bytes(), image)
        probe = self.open_file(db_path, 1)
        self.assertEqual(self.call(6, 8, probe, 2)[0], 0)
        self.assertEqual(self.call(6, 2, probe)[0], 0)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_commit_header_and_growth_validates_and_writes_complete_image(self):
        pages = [database_header(123, 3), bytes([11]) * PAGE_SIZE, bytes([22]) * PAGE_SIZE]
        original = b"".join(pages)
        new_pages = [database_header(123, 5), pages[1], bytes([77]) * PAGE_SIZE,
                     bytes([88]) * PAGE_SIZE, bytes([99]) * PAGE_SIZE]
        db_path, temporary, published = (self.root / name for name in
                                          ("growth-commit-db", "growth-commit-temp", "growth-commit-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        _, replacement = self.call(6, 10, 0)
        commit = self.library.gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        cases = (
            ("wrong new length", [0, 2], b"".join((new_pages[0], new_pages[2], new_pages[3])), 5, 16),
            ("decrease size", [0], new_pages[0], 2, 16),
            ("excessive size", [0], new_pages[0], MAX_PAGES + 1, 16),
            ("invalid header", [0], bytes(PAGE_SIZE), 3, 17),
            ("wrong header identity", [0], database_header(124, 3), 3, 17),
            ("wrong header count", [0], database_header(123, 4), 3, 17),
            ("missing header index", [1], database_header(123, 3), 3, 16),
            ("duplicate indexes", [0, 0], database_header(123, 3) * 2, 3, 16),
            ("success", [0, 2], b"".join((new_pages[0], new_pages[2], *new_pages[3:])), 5,
             12 if os.name == "nt" else 0),
        )
        for label, selected, new_bytes, size, expected in cases:
            with self.subTest(case=label):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
                for position, index in enumerate(selected):
                    for offset, byte in enumerate(index.to_bytes(8, "little")):
                        self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
                self.assertEqual(self.call(6, 16, replacement, len(new_bytes))[0], 0)
                copy = self.runtimes[6].gubid_lib_6_fn_20
                copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
                copy.restype = ctypes.c_int64
                result = ctypes.c_int64(-1)
                self.assertEqual(copy(replacement, 0, value(new_bytes), ctypes.byref(result)), 0)
                database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
                for handle in (database, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                error = commit(database, journal, buffer, 123, 456, indexes, replacement, size,
                               value(str(self.root).encode()), value(db_path.name.encode()),
                               value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
                self.assertEqual(error, expected)
                for handle in (journal, database):
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), b"".join(new_pages) if not error else original)
                self.assertFalse(published.exists())
                if label != "success":
                    self.assertEqual(temporary.read_bytes(), b"")
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_growth_commit_matches_randomized_reference(self):
        rng = random.Random(144)
        db_path, temporary, published = (self.root / name for name in
                                          ("growth-random-db", "growth-random-temp", "growth-random-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        _, replacement = self.call(6, 10, 0)
        commit = self.library.gubid_lib_10_fn_18
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        for case in range(12):
            page_count = rng.randrange(1, 8)
            growth = rng.randrange(4)
            original_pages = [database_header(123, page_count)] + [
                rng.randbytes(PAGE_SIZE) for _ in range(page_count - 1)]
            selected = [0] + sorted(rng.sample(range(1, page_count), rng.randrange(page_count)))
            expected_pages = list(original_pages) + [rng.randbytes(PAGE_SIZE) for _ in range(growth)]
            expected_pages[0] = database_header(123, page_count + growth)
            for index in selected[1:]:
                expected_pages[index] = rng.randbytes(PAGE_SIZE)
            new_bytes = b"".join(expected_pages[index] for index in selected) + b"".join(expected_pages[page_count:])
            db_path.write_bytes(b"".join(original_pages))
            temporary.write_bytes(b"")
            self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
            for position, index in enumerate(selected):
                for offset, byte in enumerate(index.to_bytes(8, "little")):
                    self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
            self.assertEqual(self.call(6, 16, replacement, len(new_bytes))[0], 0)
            result = ctypes.c_int64(-1)
            self.assertEqual(copy(replacement, 0, value(new_bytes), ctypes.byref(result)), 0)
            database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
            for handle in (database, journal):
                self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
            self.assertEqual(commit(database, journal, buffer, 123, case + 1, indexes, replacement,
                                    page_count + growth, value(str(self.root).encode()), value(db_path.name.encode()),
                                    value(temporary.name.encode()), value(published.name.encode()),
                                    ctypes.byref(result)), 0)
            for handle in (journal, database):
                self.assertEqual(self.call(6, 2, handle)[0], 0)
            self.assertEqual(db_path.read_bytes(), b"".join(expected_pages))
            self.assertFalse(temporary.exists())
            self.assertFalse(published.exists())
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    def test_commit_shrink_requires_complete_tail_preimages(self):
        pages = [database_header(123, 5)] + [bytes([index]) * PAGE_SIZE for index in (11, 22, 33, 44)]
        original = b"".join(pages)
        header = database_header(123, 3)
        new_page = bytes([77]) * PAGE_SIZE
        db_path, temporary, published = (self.root / name for name in
                                          ("shrink-commit-db", "shrink-commit-temp", "shrink-commit-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        _, replacement = self.call(6, 10, 0)
        commit = self.library.gubid_lib_10_fn_19
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        cases = (
            ("no shrink", [0], header, 5, 16),
            ("zero pages", [0, 1, 2, 3, 4], header, 0, 16),
            ("too few preimages", [0, 4], header, 3, 16),
            ("missing tail page", [0, 2, 4], header, 3, 16),
            ("duplicate", [0, 1, 3, 3], header * 2, 3, 16),
            ("unordered", [0, 2, 1, 3, 4], header * 3, 3, 16),
            ("missing header", [1, 3, 4], header, 3, 16),
            ("outside", [0, 3, 5], header, 3, 16),
            ("bad replacement length", [0, 2, 3, 4], header, 3, 16),
            ("bad header", [0, 3, 4], bytes(PAGE_SIZE), 3, 17),
            ("wrong identity", [0, 3, 4], database_header(124, 3), 3, 17),
            ("wrong count", [0, 3, 4], database_header(123, 4), 3, 17),
            ("success", [0, 2, 3, 4], header + new_page, 3, 12 if os.name == "nt" else 0),
        )
        for label, selected, new_bytes, size, expected in cases:
            with self.subTest(case=label):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
                for position, index in enumerate(selected):
                    for offset, byte in enumerate(index.to_bytes(8, "little")):
                        self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
                self.assertEqual(self.call(6, 16, replacement, len(new_bytes))[0], 0)
                result = ctypes.c_int64(-1)
                self.assertEqual(copy(replacement, 0, value(new_bytes), ctypes.byref(result)), 0)
                database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
                for handle in (database, journal):
                    self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                error = commit(database, journal, buffer, 123, 456, indexes, replacement, size,
                               value(str(self.root).encode()), value(db_path.name.encode()),
                               value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result))
                self.assertEqual(error, expected)
                for handle in (journal, database):
                    self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), header + pages[1] + new_page if not error else original)
                self.assertFalse(published.exists())
                if label != "success":
                    self.assertEqual(temporary.read_bytes(), b"")
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    def test_shrink_commit_never_replaces_existing_journal(self):
        pages = [database_header(123, 3), bytes([11]) * PAGE_SIZE, bytes([22]) * PAGE_SIZE]
        original = b"".join(pages)
        prior = journal_image(123, 3, 45, [(0, pages[0]), (2, pages[2])])
        db_path, temporary, published = (self.root / name for name in
                                          ("shrink-prior-db", "shrink-prior-temp", "shrink-prior-journal"))
        db_path.write_bytes(original)
        temporary.write_bytes(b"")
        published.write_bytes(prior)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 16)
        _, replacement = self.call(6, 10, PAGE_SIZE)
        self.assertEqual(self.call(6, 13, indexes, 8, 2)[0], 0)
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        result = ctypes.c_int64(-1)
        self.assertEqual(copy(replacement, 0, value(database_header(123, 2)), ctypes.byref(result)), 0)
        database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
        for handle in (database, journal):
            self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
        commit = self.library.gubid_lib_10_fn_19
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        self.assertEqual(commit(database, journal, buffer, 123, 456, indexes, replacement, 2,
                                value(str(self.root).encode()), value(db_path.name.encode()),
                                value(temporary.name.encode()), value(published.name.encode()), ctypes.byref(result)),
                         12 if os.name == "nt" else 11)
        for handle in (journal, database):
            self.assertEqual(self.call(6, 2, handle)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        self.assertEqual(published.read_bytes(), prior)
        self.assertEqual(temporary.read_bytes(), journal_image(123, 3, 456, [(0, pages[0]), (2, pages[2])]))
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_shrink_commit_matches_randomized_reference(self):
        rng = random.Random(145)
        db_path, temporary, published = (self.root / name for name in
                                          ("shrink-random-db", "shrink-random-temp", "shrink-random-journal"))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        _, replacement = self.call(6, 10, 0)
        commit = self.library.gubid_lib_10_fn_19
        commit.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        for case in range(12):
            page_count = rng.randrange(2, 9)
            new_count = rng.randrange(1, page_count)
            original_pages = [database_header(123, page_count)] + [
                rng.randbytes(PAGE_SIZE) for _ in range(page_count - 1)]
            kept = [0] + sorted(rng.sample(range(1, new_count), rng.randrange(new_count)))
            selected = kept + list(range(new_count, page_count))
            expected_pages = list(original_pages[:new_count])
            expected_pages[0] = database_header(123, new_count)
            for index in kept[1:]:
                expected_pages[index] = rng.randbytes(PAGE_SIZE)
            new_bytes = b"".join(expected_pages[index] for index in kept)
            db_path.write_bytes(b"".join(original_pages))
            temporary.write_bytes(b"")
            self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
            for position, index in enumerate(selected):
                for offset, byte in enumerate(index.to_bytes(8, "little")):
                    self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
            self.assertEqual(self.call(6, 16, replacement, len(new_bytes))[0], 0)
            result = ctypes.c_int64(-1)
            self.assertEqual(copy(replacement, 0, value(new_bytes), ctypes.byref(result)), 0)
            database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
            for handle in (database, journal):
                self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
            self.assertEqual(commit(database, journal, buffer, 123, case + 1, indexes, replacement,
                                    new_count, value(str(self.root).encode()), value(db_path.name.encode()),
                                    value(temporary.name.encode()), value(published.name.encode()),
                                    ctypes.byref(result)), 0)
            for handle in (journal, database):
                self.assertEqual(self.call(6, 2, handle)[0], 0)
            self.assertEqual(db_path.read_bytes(), b"".join(expected_pages))
            self.assertFalse(temporary.exists())
            self.assertFalse(published.exists())
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    @unittest.skipIf(os.name == "nt", "Journal publication is unsupported on Windows")
    def test_resize_transaction_sequence_reopens_against_reference(self):
        rng = random.Random(146)
        db_path, temporary, published = (self.root / name for name in
                                          ("resize-sequence-db", "resize-sequence-temp", "resize-sequence-journal"))
        pages = [database_header(123, 3), rng.randbytes(PAGE_SIZE), rng.randbytes(PAGE_SIZE)]
        db_path.write_bytes(b"".join(pages))
        _, buffer = self.call(6, 10, PAGE_SIZE)
        _, indexes = self.call(6, 10, 0)
        _, replacement = self.call(6, 10, 0)
        operations = [self.library.gubid_lib_10_fn_18, self.library.gubid_lib_10_fn_19]
        for operation in operations:
            operation.argtypes = [ctypes.c_int64] * 8 + [Value] * 4 + [ctypes.POINTER(ctypes.c_int64)]
            operation.restype = ctypes.c_int64
        open_recover = self.library.gubid_lib_10_fn_13
        open_recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                 ctypes.POINTER(ctypes.c_int64)]
        open_recover.restype = ctypes.c_int64
        copy = self.runtimes[6].gubid_lib_6_fn_20
        copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Value, ctypes.POINTER(ctypes.c_int64)]
        copy.restype = ctypes.c_int64
        for case in range(30):
            old_count = len(pages)
            new_count = rng.randrange(1, 9)
            kept_count = min(old_count, new_count)
            kept = [0] + sorted(rng.sample(range(1, kept_count), rng.randrange(kept_count)))
            selected = kept + list(range(new_count, old_count))
            expected = list(pages[:new_count]) + [rng.randbytes(PAGE_SIZE)
                                                  for _ in range(max(0, new_count - old_count))]
            expected[0] = database_header(123, new_count)
            for index in kept[1:]:
                expected[index] = rng.randbytes(PAGE_SIZE)
            new_bytes = b"".join(expected[index] for index in kept) + b"".join(expected[old_count:])
            temporary.write_bytes(b"")
            self.assertEqual(self.call(6, 16, indexes, len(selected) * 8)[0], 0)
            for position, index in enumerate(selected):
                for offset, byte in enumerate(index.to_bytes(8, "little")):
                    self.assertEqual(self.call(6, 13, indexes, position * 8 + offset, byte)[0], 0)
            self.assertEqual(self.call(6, 16, replacement, len(new_bytes))[0], 0)
            result = ctypes.c_int64(-1)
            self.assertEqual(copy(replacement, 0, value(new_bytes), ctypes.byref(result)), 0)
            database, journal = self.open_file(db_path, 1), self.open_file(temporary, 1)
            for handle in (database, journal):
                self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
            operation = operations[1 if new_count < old_count else 0]
            self.assertEqual(operation(database, journal, buffer, 123, case + 1, indexes, replacement, new_count,
                                       value(str(self.root).encode()), value(db_path.name.encode()),
                                       value(temporary.name.encode()), value(published.name.encode()),
                                       ctypes.byref(result)), 0)
            for handle in (journal, database):
                self.assertEqual(self.call(6, 2, handle)[0], 0)
            reopened = ctypes.c_int64(-1)
            self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                          value(str(self.root).encode()), value(db_path.name.encode()),
                                          value(published.name.encode()), ctypes.byref(reopened)), 0)
            self.assertEqual(self.call(6, 2, reopened.value)[0], 0)
            self.assertEqual(db_path.read_bytes(), b"".join(expected))
            self.assertFalse(temporary.exists())
            self.assertFalse(published.exists())
            pages = expected
        for handle in (replacement, indexes, buffer):
            self.assertEqual(self.call(6, 17, handle)[0], 0)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux fault-injection test")
    def test_journal_preparation_and_replay_survive_injected_failures(self):
        fault_dir = self.root / "fault-runtime"
        fault_dir.mkdir()
        source_dir = ROOT / "gubid/data/stdlib"
        wrapper = fault_dir / "faults.c"
        wrapper.write_text("""
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#include <fcntl.h>
#include <sys/types.h>
#include <unistd.h>
static ssize_t injected_pwrite(int, const void *, size_t, off_t);
static int injected_fsync(int);
static int injected_ftruncate(int, off_t);
static int injected_linkat(int, const char *, int, const char *, int);
static int injected_unlinkat(int, const char *, int);
#define pwrite injected_pwrite
#define fsync injected_fsync
#define ftruncate injected_ftruncate
#define linkat injected_linkat
#define unlinkat injected_unlinkat
#include "positioned-file.c"
#undef pwrite
#undef fsync
#undef ftruncate
#undef linkat
#undef unlinkat
int fail_after, crash_after, fail_sync, fail_link, fail_unlink, crash_link, crash_unlink, crash_sync;
int fail_truncate, crash_truncate;
static ssize_t injected_pwrite(int fd, const void *data, size_t count, off_t offset) {
    if (fail_after && --fail_after == 0) { errno = EIO; return -1; }
    ssize_t written = pwrite(fd, data, count > 1024 ? 1024 : count, offset);
    if (written > 0 && crash_after && --crash_after == 0) _exit(92);
    return written;
}
static int injected_fsync(int fd) {
    if (fail_sync && --fail_sync == 0) { errno = EIO; return -1; }
    int result = fsync(fd);
    if (!result && crash_sync && --crash_sync == 0) _exit(92);
    return result;
}
static int injected_ftruncate(int fd, off_t length) {
    if (fail_truncate && --fail_truncate == 0) { errno = EIO; return -1; }
    int result = ftruncate(fd, length);
    if (!result && crash_truncate && --crash_truncate == 0) _exit(92);
    return result;
}
static int injected_linkat(int a, const char *b, int c, const char *d, int flags) {
    if (fail_link) { errno = EIO; return -1; }
    int result = linkat(a, b, c, d, flags);
    if (!result && crash_link) _exit(92);
    return result;
}
static int injected_unlinkat(int fd, const char *path, int flags) {
    if (fail_unlink && --fail_unlink == 0) { errno = EIO; return -1; }
    int result = unlinkat(fd, path, flags);
    if (!result && crash_unlink && --crash_unlink == 0) _exit(92);
    return result;
}
""", encoding="utf-8")
        runtime_name = Path(self.runtimes[6]._name).name
        subprocess.run([CC, "-std=c99", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                        f"-Wl,-soname,{runtime_name}", "-I", str(source_dir),
                        str(wrapper), "-o", str(fault_dir / runtime_name)],
                       capture_output=True, text=True, check=True)
        for library in (self.runtimes[3], self.page, self.library):
            shutil.copyfile(library._name, fault_dir / Path(library._name).name)
        child = """
import ctypes, pathlib, sys
root, runtime, bytes_lib, page, journal, database_path, journal_path, mode = sys.argv[1:]
class Text(ctypes.Structure):
    _fields_ = [('data', ctypes.POINTER(ctypes.c_ubyte)), ('length', ctypes.c_size_t)]
def text(path):
    data = path.encode('utf-8')
    storage = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return Text(storage, len(data))
runtime = ctypes.CDLL(str(pathlib.Path(root) / runtime))
ctypes.CDLL(str(pathlib.Path(root) / bytes_lib))
ctypes.CDLL(str(pathlib.Path(root) / page))
journal = ctypes.CDLL(str(pathlib.Path(root) / journal))
def call(lib, library, operation, *args):
    fn = getattr(lib, f'gubid_lib_{library}_fn_{operation}')
    fn.argtypes = [ctypes.c_int64] * len(args) + [ctypes.POINTER(ctypes.c_int64)]
    fn.restype = ctypes.c_int64
    result = ctypes.c_int64()
    return fn(*args, ctypes.byref(result)), result.value
open_file = runtime.gubid_lib_6_fn_1
open_file.argtypes = [Text, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
open_file.restype = ctypes.c_int64
parts = mode.split('-')
stage, fault = parts[:2]
handles = []
paths = () if stage == 'openrecover' else (
    (database_path,) if stage == 'autorecover' else (database_path, journal_path))
for path in paths:
    handle = ctypes.c_int64()
    assert open_file(text(path), 1, ctypes.byref(handle)) == 0
    assert call(runtime, 6, 8, handle.value, 2)[0] == 0
    handles.append(handle.value)
error, buffer = call(runtime, 6, 10, 4096)
assert error == 0
flag = {'write': 'fail_after', 'crash': 'crash_after', 'sync': 'fail_sync',
        'link': 'fail_link', 'unlink': 'fail_unlink',
        'linkcrash': 'crash_link', 'unlinkcrash': 'crash_unlink',
        'synccrash': 'crash_sync', 'trunc': 'fail_truncate',
        'trunccrash': 'crash_truncate'}[fault]
ctypes.c_int.in_dll(runtime, flag).value = int(parts[2]) if len(parts) == 3 else (2 if fault == 'write' else 1)
if stage == 'prepare':
    error, _ = call(journal, 10, 7, handles[0], handles[1], buffer, 123, 456, 1)
elif stage in ('many', 'publish', 'commit'):
    error, indexes = call(runtime, 6, 10, 16)
    assert error == 0
    for offset, index in ((0, 1), (8, 2)):
        assert call(runtime, 6, 13, indexes, offset, index)[0] == 0
    if stage == 'many':
        error, _ = call(journal, 10, 8, handles[0], handles[1], buffer, 123, 456, indexes)
    elif stage == 'publish':
        publish = journal.gubid_lib_10_fn_9
        publish.argtypes = [ctypes.c_int64] * 6 + [Text] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        publish.restype = ctypes.c_int64
        parent = pathlib.Path(database_path).parent
        result = ctypes.c_int64()
        error = publish(handles[0], handles[1], buffer, 123, 456, indexes,
                        text(str(parent)), text(pathlib.Path(database_path).name),
                        text(pathlib.Path(journal_path).name), text('published-journal'),
                        ctypes.byref(result))
    else:
        error, replacement = call(runtime, 6, 10, 8192)
        assert error == 0
        assert call(runtime, 6, 14, replacement, 0, 4096, 77)[0] == 0
        assert call(runtime, 6, 14, replacement, 4096, 4096, 88)[0] == 0
        commit = journal.gubid_lib_10_fn_11
        commit.argtypes = [ctypes.c_int64] * 7 + [Text] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        commit.restype = ctypes.c_int64
        parent = pathlib.Path(database_path).parent
        result = ctypes.c_int64()
        error = commit(handles[0], handles[1], buffer, 123, 456, indexes, replacement,
                       text(str(parent)), text(pathlib.Path(database_path).name),
                       text(pathlib.Path(journal_path).name), text('published-journal'),
                       ctypes.byref(result))
elif stage == 'recover':
    recover = journal.gubid_lib_10_fn_10
    recover.argtypes = [ctypes.c_int64] * 4 + [Text] * 3 + [ctypes.POINTER(ctypes.c_int64)]
    recover.restype = ctypes.c_int64
    parent = pathlib.Path(database_path).parent
    result = ctypes.c_int64()
    error = recover(handles[0], handles[1], buffer, 123, text(str(parent)),
                    text(pathlib.Path(database_path).name), text(pathlib.Path(journal_path).name),
                    ctypes.byref(result))
elif stage == 'autorecover':
    recover = journal.gubid_lib_10_fn_12
    recover.argtypes = [ctypes.c_int64] * 3 + [Text] * 3 + [ctypes.POINTER(ctypes.c_int64)]
    recover.restype = ctypes.c_int64
    result = ctypes.c_int64()
    error = recover(handles[0], buffer, 123, text(str(pathlib.Path(database_path).parent)),
                    text(pathlib.Path(database_path).name), text(pathlib.Path(journal_path).name),
                    ctypes.byref(result))
elif stage == 'openrecover':
    recover = journal.gubid_lib_10_fn_13
    recover.argtypes = [Text, ctypes.c_int64, ctypes.c_int64, Text, Text, Text,
                        ctypes.POINTER(ctypes.c_int64)]
    recover.restype = ctypes.c_int64
    result = ctypes.c_int64()
    error = recover(text(database_path), buffer, 123, text(str(pathlib.Path(database_path).parent)),
                    text(pathlib.Path(database_path).name), text(pathlib.Path(journal_path).name),
                    ctypes.byref(result))
elif stage == 'growth':
    error, _ = call(journal, 10, 15, handles[0], handles[1], buffer, 123)
elif stage in ('growthcommit', 'shrinkcommit'):
    import zlib
    error, indexes = call(runtime, 6, 10, 24)
    assert error == 0
    for offset, index in ((0, 0), (8, 1), (16, 2)):
        assert call(runtime, 6, 13, indexes, offset, index)[0] == 0
    new_count = 4 if stage == 'growthcommit' else 2
    error, replacement = call(runtime, 6, 10, 16384 if stage == 'growthcommit' else 8192)
    assert error == 0
    header = bytearray(4096)
    header[:8] = b'GUBIDPG1'
    header[8:12] = (4096).to_bytes(4, 'little')
    header[16:24] = (123).to_bytes(8, 'little')
    header[24:32] = new_count.to_bytes(8, 'little')
    header[-4:] = zlib.adler32(header[:-4]).to_bytes(4, 'little')
    payload = bytes(header) + bytes([77]) * 4096
    if stage == 'growthcommit':
        payload += bytes([88]) * 4096 + bytes([99]) * 4096
    storage = (ctypes.c_ubyte * len(payload)).from_buffer_copy(payload)
    copy = runtime.gubid_lib_6_fn_20
    copy.argtypes = [ctypes.c_int64, ctypes.c_int64, Text, ctypes.POINTER(ctypes.c_int64)]
    copy.restype = ctypes.c_int64
    copied = ctypes.c_int64()
    assert copy(replacement, 0, Text(storage, len(payload)), ctypes.byref(copied)) == 0
    commit = journal.gubid_lib_10_fn_18 if stage == 'growthcommit' else journal.gubid_lib_10_fn_19
    commit.argtypes = [ctypes.c_int64] * 8 + [Text] * 4 + [ctypes.POINTER(ctypes.c_int64)]
    commit.restype = ctypes.c_int64
    result = ctypes.c_int64()
    error = commit(handles[0], handles[1], buffer, 123, 456, indexes, replacement, new_count,
                   text(str(pathlib.Path(database_path).parent)), text(pathlib.Path(database_path).name),
                   text(pathlib.Path(journal_path).name), text('published-journal'), ctypes.byref(result))
else:
    error, _ = call(journal, 10, 6, handles[0], handles[1], buffer, 123)
assert error == 12, error
if stage == 'openrecover':
    probe = ctypes.c_int64()
    assert open_file(text(database_path), 1, ctypes.byref(probe)) == 0
    assert call(runtime, 6, 8, probe.value, 2)[0] == 0
    assert call(runtime, 6, 2, probe.value)[0] == 0
runtime.gubid_positioned_file_cleanup()
"""
        db_path, journal_path = self.root / "fault-db", self.root / "fault-journal"
        old_pages = [bytes([index]) * PAGE_SIZE for index in (11, 22)]
        changed_pages = [bytes([index]) * PAGE_SIZE for index in (77, 88)]
        original = database_header(123, 3) + b"".join(old_pages)
        modified = database_header(123, 3) + b"".join(changed_pages)
        journal_bytes = journal_image(123, 3, 456, [(1, old_pages[0]), (2, old_pages[1])])
        _, buffer = self.call(6, 10, PAGE_SIZE)
        growth_journal = journal_image(123, 3, 456,
                                       [(0, database_header(123, 3)), (1, old_pages[0]), (2, old_pages[1])])
        for mode in ("write-2", "write-5", "write-9", "crash-1", "crash-4", "crash-9",
                     "trunc", "trunccrash", "sync", "synccrash"):
            with self.subTest(header_growth=mode):
                db_path.write_bytes(bytes(PAGE_SIZE) + b"".join(changed_pages) + b"partial-growth")
                journal_path.write_bytes(growth_journal)
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"growth-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(journal_path.read_bytes(), growth_journal)
                database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                self.assertEqual(self.call(6, 8, source, 2)[0], 0)
                self.assertEqual(self.call(10, 15, database, source, buffer, 123), (0, 0))
                self.assertEqual(self.call(6, 2, source)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertEqual(journal_path.read_bytes(), growth_journal)
        published = self.root / "published-journal"
        committed_growth = database_header(123, 4) + b"".join(changed_pages) + bytes([99]) * PAGE_SIZE
        open_recover = self.library.gubid_lib_10_fn_13
        open_recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                 ctypes.POINTER(ctypes.c_int64)]
        open_recover.restype = ctypes.c_int64
        for mode, journal_exists, final in (
            ("write-2", False, original), ("crash-4", False, original), ("sync-1", False, original),
            ("link", False, original), ("linkcrash", True, original), ("unlink-1", True, original),
            ("sync-2", False, original), ("sync-3", True, original),
            ("write-33", True, original), ("write-36", True, original),
            ("crash-37", True, original), ("crash-45", True, original),
            ("sync-4", True, original), ("synccrash-4", True, original),
            ("unlink-2", True, original), ("unlinkcrash-2", False, committed_growth),
            ("sync-5", False, committed_growth), ("synccrash-5", False, committed_growth),
        ):
            with self.subTest(growth_commit=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                if published.exists():
                    published.unlink()
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"growthcommit-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(published.exists(), journal_exists)
                if journal_exists:
                    self.assertEqual(published.read_bytes(), growth_journal)
                    database = ctypes.c_int64(-1)
                    self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                                  value(str(self.root).encode()), value(db_path.name.encode()),
                                                  value(published.name.encode()), ctypes.byref(database)), 0)
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), final)
                self.assertFalse(published.exists())
        for write_number in range(1, 49):
            with self.subTest(growth_commit_crash_write=write_number):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path),
                     f"growthcommit-crash-{write_number}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92, result.stderr)
                self.assertEqual(published.exists(), write_number > 32)
                if published.exists():
                    self.assertEqual(published.read_bytes(), growth_journal)
                    database = ctypes.c_int64(-1)
                    self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                                  value(str(self.root).encode()), value(db_path.name.encode()),
                                                  value(published.name.encode()), ctypes.byref(database)), 0)
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(published.exists())
        db_path.write_bytes(original)
        journal_path.write_bytes(b"")
        for stage in ("growthcommit-crash-45", "autorecover-crash-1",
                      "autorecover-trunccrash", "autorecover-synccrash-1", "autorecover-unlinkcrash"):
            source = journal_path if stage.startswith("growthcommit") else published
            result = subprocess.run(
                [sys.executable, "-c", child, str(fault_dir), runtime_name,
                 Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                 Path(self.library._name).name, str(db_path), str(source), stage],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 92, result.stderr)
            if stage != "autorecover-unlinkcrash":
                self.assertEqual(published.read_bytes(), growth_journal)
        self.assertFalse(published.exists())
        database = ctypes.c_int64(-1)
        self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                      value(str(self.root).encode()), value(db_path.name.encode()),
                                      value(published.name.encode()), ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        committed_shrink = database_header(123, 2) + changed_pages[0]
        for mode, journal_exists, final in (
            ("write-2", False, original), ("sync-1", False, original), ("sync-2", False, original),
            ("link", False, original), ("linkcrash", True, original), ("unlink-1", True, original),
            ("sync-3", True, original), ("write-33", True, original), ("write-37", True, original),
            ("trunc", True, original), ("trunccrash", True, original), ("sync-4", True, original),
            ("synccrash-4", True, original), ("unlink-2", True, original),
            ("unlinkcrash-2", False, committed_shrink), ("sync-5", False, committed_shrink),
            ("synccrash-5", False, committed_shrink),
        ):
            with self.subTest(shrink_commit=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                if published.exists():
                    published.unlink()
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"shrinkcommit-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(published.exists(), journal_exists)
                if journal_exists:
                    self.assertEqual(published.read_bytes(), growth_journal)
                    database = ctypes.c_int64(-1)
                    self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                                  value(str(self.root).encode()), value(db_path.name.encode()),
                                                  value(published.name.encode()), ctypes.byref(database)), 0)
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), final)
                self.assertFalse(published.exists())
        for write_number in range(1, 41):
            with self.subTest(shrink_commit_crash_write=write_number):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path),
                     f"shrinkcommit-crash-{write_number}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92, result.stderr)
                self.assertEqual(published.exists(), write_number > 32)
                if published.exists():
                    self.assertEqual(published.read_bytes(), growth_journal)
                    database = ctypes.c_int64(-1)
                    self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                                  value(str(self.root).encode()), value(db_path.name.encode()),
                                                  value(published.name.encode()), ctypes.byref(database)), 0)
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(published.exists())
        db_path.write_bytes(original)
        journal_path.write_bytes(b"")
        for stage in ("shrinkcommit-trunccrash", "autorecover-crash-1", "autorecover-crash-5",
                      "autorecover-crash-9", "autorecover-trunccrash", "autorecover-synccrash-1",
                      "autorecover-unlinkcrash"):
            source = journal_path if stage.startswith("shrinkcommit") else published
            result = subprocess.run(
                [sys.executable, "-c", child, str(fault_dir), runtime_name,
                 Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                 Path(self.library._name).name, str(db_path), str(source), stage],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 92, result.stderr)
            if stage != "autorecover-unlinkcrash":
                self.assertEqual(published.read_bytes(), growth_journal)
        self.assertFalse(published.exists())
        database = ctypes.c_int64(-1)
        self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                      value(str(self.root).encode()), value(db_path.name.encode()),
                                      value(published.name.encode()), ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        for mode in ("write", "crash", "sync"):
            with self.subTest(mode=mode):
                db_path.write_bytes(modified)
                journal_path.write_bytes(journal_bytes)
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"replay-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if mode == "crash" else 0, result.stderr)
                partial = db_path.read_bytes()
                self.assertEqual(partial[:PAGE_SIZE], original[:PAGE_SIZE])
                if mode in ("write", "crash"):
                    self.assertEqual(partial[PAGE_SIZE:PAGE_SIZE + 1024], old_pages[0][:1024])
                    self.assertEqual(partial[PAGE_SIZE + 1024:], modified[PAGE_SIZE + 1024:])
                else:
                    self.assertEqual(partial, original)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
                database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                self.assertEqual(self.call(6, 8, source, 2)[0], 0)
                self.assertEqual(self.call(10, 6, database, source, buffer, 123), (0, 0))
                self.assertEqual(self.call(6, 9, source)[0], 0)
                self.assertEqual(self.call(6, 9, database)[0], 0)
                self.assertEqual(self.call(6, 2, source)[0], 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertEqual(journal_path.read_bytes(), journal_bytes)
        for mode in ("write", "crash", "sync"):
            with self.subTest(preparation=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"prepare-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if mode == "crash" else 0, result.stderr)
                self.assertEqual(db_path.read_bytes(), original)
                temporary = journal_path.read_bytes()
                if mode in ("write", "crash"):
                    self.assertEqual(temporary[:2 * PAGE_SIZE], bytes(2 * PAGE_SIZE))
                    self.assertEqual(temporary[2 * PAGE_SIZE:], old_pages[0][:1024])
                else:
                    self.assertEqual(temporary, journal_image(123, 3, 456, [(1, old_pages[0])]))
                source = self.open_file(journal_path)
                result = self.call(10, 5, source, buffer, 123)
                if mode == "sync":
                    self.assertEqual(result, (0, 1))
                else:
                    self.assertEqual(result[0], 17)
                self.assertEqual(self.call(6, 2, source)[0], 0)
        for mode in ("write-2", "write-6", "write-14", "write-22",
                     "crash-1", "crash-9", "crash-21", "sync"):
            with self.subTest(multiple_preimages=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"many-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if mode.startswith("crash") else 0, result.stderr)
                self.assertEqual(db_path.read_bytes(), original)
                source = self.open_file(journal_path)
                result = self.call(10, 5, source, buffer, 123)
                if mode == "sync":
                    self.assertEqual(result, (0, 2))
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
                else:
                    self.assertNotEqual(result[0], 0)
                self.assertEqual(self.call(6, 2, source)[0], 0)
        published = self.root / "published-journal"
        for mode, temporary_exists, published_exists in (
            ("write-2", True, False), ("crash-9", True, False),
            ("sync-1", True, False), ("sync-2", True, False),
            ("link", True, False), ("unlink", True, True),
            ("linkcrash", True, True), ("unlinkcrash", False, True),
            ("sync-3", False, True),
        ):
            with self.subTest(preparation_and_publication=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                if published.exists():
                    published.unlink()
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"publish-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertEqual(journal_path.exists(), temporary_exists)
                self.assertEqual(published.exists(), published_exists)
                if published_exists:
                    self.assertEqual(published.read_bytes(), journal_bytes)
                if temporary_exists and not (mode.startswith("write") or mode.startswith("crash")):
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
        recovery = self.library.gubid_lib_10_fn_10
        recovery.argtypes = [ctypes.c_int64] * 4 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        recovery.restype = ctypes.c_int64
        for mode, journal_exists in (
            ("write-2", True), ("crash-1", True), ("sync-1", True),
            ("synccrash-1", True), ("unlink", True), ("unlinkcrash", False),
            ("sync-2", False), ("synccrash-2", False),
        ):
            with self.subTest(checked_recovery=mode):
                db_path.write_bytes(modified)
                journal_path.write_bytes(journal_bytes)
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"recover-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(journal_path.exists(), journal_exists)
                if journal_exists:
                    self.assertEqual(journal_path.read_bytes(), journal_bytes)
                    database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
                    for handle in (database, source):
                        self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                    recovered = ctypes.c_int64(-1)
                    self.assertEqual(recovery(database, source, buffer, 123,
                                              value(str(self.root).encode("utf-8")),
                                              value(db_path.name.encode("utf-8")),
                                              value(journal_path.name.encode("utf-8")),
                                              ctypes.byref(recovered)), 0)
                    for handle in (source, database):
                        self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(journal_path.exists())
        automatic = self.library.gubid_lib_10_fn_12
        automatic.argtypes = [ctypes.c_int64] * 3 + [Value] * 3 + [ctypes.POINTER(ctypes.c_int64)]
        automatic.restype = ctypes.c_int64
        for mode, journal_exists in (
            ("write-2", True), ("crash-1", True), ("sync-1", True),
            ("synccrash-1", True), ("unlink", True), ("unlinkcrash", False),
            ("sync-2", False), ("synccrash-2", False),
        ):
            with self.subTest(automatic_recovery=mode):
                db_path.write_bytes(modified)
                journal_path.write_bytes(journal_bytes)
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"autorecover-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(journal_path.exists(), journal_exists)
                database = self.open_file(db_path, 1)
                self.assertEqual(self.call(6, 8, database, 2)[0], 0)
                recovered = ctypes.c_int64(-1)
                self.assertEqual(automatic(database, buffer, 123, value(str(self.root).encode("utf-8")),
                                           value(db_path.name.encode()), value(journal_path.name.encode()),
                                           ctypes.byref(recovered)), 0)
                self.assertEqual(recovered.value, 1 if journal_exists else 0)
                self.assertEqual(self.call(6, 2, database)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(journal_path.exists())
        open_recover = self.library.gubid_lib_10_fn_13
        open_recover.argtypes = [Value, ctypes.c_int64, ctypes.c_int64, Value, Value, Value,
                                 ctypes.POINTER(ctypes.c_int64)]
        open_recover.restype = ctypes.c_int64
        for mode, journal_exists in (
            ("write-2", True), ("crash-1", True), ("sync-1", True),
            ("synccrash-1", True), ("unlink", True), ("unlinkcrash", False),
            ("sync-2", False), ("synccrash-2", False),
        ):
            with self.subTest(open_recovery=mode):
                db_path.write_bytes(modified)
                journal_path.write_bytes(journal_bytes)
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"openrecover-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(journal_path.exists(), journal_exists)
                database = ctypes.c_int64(-1)
                self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                              value(str(self.root).encode()), value(db_path.name.encode()),
                                              value(journal_path.name.encode()), ctypes.byref(database)), 0)
                self.assertEqual(self.call(6, 21, database.value), (0, 2))
                self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(journal_path.exists())
        db_path.write_bytes(modified)
        journal_path.write_bytes(journal_bytes)
        for mode in ("crash-1", "crash-5", "synccrash-1"):
            result = subprocess.run(
                [sys.executable, "-c", child, str(fault_dir), runtime_name,
                 Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                 Path(self.library._name).name, str(db_path), str(journal_path), f"recover-{mode}"],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 92, result.stderr)
            self.assertEqual(journal_path.read_bytes(), journal_bytes)
        database, source = self.open_file(db_path, 1), self.open_file(journal_path, 1)
        for handle in (database, source):
            self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
        recovered = ctypes.c_int64(-1)
        self.assertEqual(recovery(database, source, buffer, 123, value(str(self.root).encode("utf-8")),
                                  value(db_path.name.encode("utf-8")), value(journal_path.name.encode("utf-8")),
                                  ctypes.byref(recovered)), 0)
        for handle in (source, database):
            self.assertEqual(self.call(6, 2, handle)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        self.assertFalse(journal_path.exists())
        for mode, journal_exists, final in (
            ("write-2", False, original), ("crash-9", False, original),
            ("sync-1", False, original), ("sync-2", False, original),
            ("link", False, original), ("linkcrash", True, original),
            ("unlink-1", True, original), ("sync-3", True, original),
            ("write-25", True, original), ("write-30", True, original),
            ("crash-25", True, original), ("crash-32", True, original),
            ("sync-4", True, original), ("synccrash-4", True, original),
            ("unlink-2", True, original), ("unlinkcrash-2", False, modified),
            ("sync-5", False, modified), ("synccrash-5", False, modified),
        ):
            with self.subTest(fixed_page_commit=mode):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                if published.exists():
                    published.unlink()
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path), f"commit-{mode}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92 if "crash" in mode else 0, result.stderr)
                self.assertEqual(published.exists(), journal_exists)
                if journal_exists:
                    self.assertEqual(published.read_bytes(), journal_bytes)
                    database, source = self.open_file(db_path, 1), self.open_file(published, 1)
                    for handle in (database, source):
                        self.assertEqual(self.call(6, 8, handle, 2)[0], 0)
                    restored = ctypes.c_int64(-1)
                    self.assertEqual(recovery(database, source, buffer, 123,
                                              value(str(self.root).encode("utf-8")),
                                              value(db_path.name.encode("utf-8")),
                                              value(published.name.encode("utf-8")),
                                              ctypes.byref(restored)), 0)
                    for handle in (source, database):
                        self.assertEqual(self.call(6, 2, handle)[0], 0)
                self.assertEqual(db_path.read_bytes(), final)
                self.assertFalse(published.exists())
        for write_number in range(1, 33):
            with self.subTest(fixed_commit_crash_write=write_number):
                db_path.write_bytes(original)
                journal_path.write_bytes(b"")
                result = subprocess.run(
                    [sys.executable, "-c", child, str(fault_dir), runtime_name,
                     Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                     Path(self.library._name).name, str(db_path), str(journal_path),
                     f"commit-crash-{write_number}"],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 92, result.stderr)
                self.assertEqual(published.exists(), write_number > 24)
                if published.exists():
                    self.assertEqual(published.read_bytes(), journal_bytes)
                    database = ctypes.c_int64(-1)
                    self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                                  value(str(self.root).encode()), value(db_path.name.encode()),
                                                  value(published.name.encode()), ctypes.byref(database)), 0)
                    self.assertEqual(self.call(6, 2, database.value)[0], 0)
                self.assertEqual(db_path.read_bytes(), original)
                self.assertFalse(published.exists())
        db_path.write_bytes(original)
        journal_path.write_bytes(b"")
        for stage in ("commit-crash-29", "openrecover-crash-1", "openrecover-crash-5",
                      "openrecover-synccrash-1", "openrecover-unlinkcrash"):
            source = journal_path if stage.startswith("commit") else published
            result = subprocess.run(
                [sys.executable, "-c", child, str(fault_dir), runtime_name,
                 Path(self.runtimes[3]._name).name, Path(self.page._name).name,
                 Path(self.library._name).name, str(db_path), str(source), stage],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 92, result.stderr)
            if stage != "openrecover-unlinkcrash":
                self.assertEqual(published.read_bytes(), journal_bytes)
        database = ctypes.c_int64(-1)
        self.assertEqual(open_recover(value(str(db_path).encode()), buffer, 123,
                                      value(str(self.root).encode()), value(db_path.name.encode()),
                                      value(published.name.encode()), ctypes.byref(database)), 0)
        self.assertEqual(self.call(6, 2, database.value)[0], 0)
        self.assertEqual(db_path.read_bytes(), original)
        self.assertFalse(published.exists())
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_complete_journal_rejects_corruption_and_incomplete_data(self):
        entries = [(0, bytes(range(256)) * 16), (3, bytes([173]) * PAGE_SIZE)]
        image = journal_image(123, 4, 456, entries)
        _, buffer = self.call(6, 10, PAGE_SIZE)
        path = self.root / "journal-validation"

        def verify(contents, identity=123):
            path.write_bytes(contents)
            handle = self.open_file(path)
            try:
                return self.call(10, 5, handle, buffer, identity)
            finally:
                self.assertEqual(self.call(6, 2, handle)[0], 0)

        self.assertEqual(verify(image), (0, 2))
        self.assertEqual(verify(image, 0)[0], 18)
        self.assertEqual(verify(image, 124)[0], 17)
        changed_record = lambda fields: alter_page(image, 3, {
            16 + 8 * index: field.to_bytes(8, "little") for index, field in enumerate(fields)
        })
        cases = {
            "header checksum": alter_page(image, 0, {0: 0}, False),
            "header magic": alter_page(image, 0, {5: ord("E")}),
            "header reserved": alter_page(image, 0, {48: 1}),
            "zero original pages": alter_page(image, 0, {24: bytes(8)}),
            "zero transaction": alter_page(image, 0, {32: bytes(8)}),
            "zero entries": alter_page(image, 0, {40: bytes(8)}),
            "entry count exceeds pages": alter_page(image, 0, {40: (5).to_bytes(8, "little")}),
            "record checksum": alter_page(image, 1, {0: 0}, False),
            "record reserved": alter_page(image, 1, {100: 1}),
            "record identity": changed_record((124, 456, 3, zlib.adler32(entries[1][1]))),
            "record transaction": changed_record((123, 457, 3, zlib.adler32(entries[1][1]))),
            "duplicate page": changed_record((123, 456, 0, zlib.adler32(entries[1][1]))),
            "out-of-range page": changed_record((123, 456, 4, zlib.adler32(entries[1][1]))),
            "invalid checksum field": changed_record((123, 456, 3, 2**32)),
            "data beginning": alter_page(image, 2, {0: 255}, False),
            "data last byte": alter_page(image, 2, {PAGE_SIZE - 1: 0}, False),
            "footer checksum": alter_page(image, 5, {0: 0}, False),
            "footer wrong transaction": alter_page(image, 5, {32: (457).to_bytes(8, "little")}),
            "footer reserved": alter_page(image, 5, {48: 1}),
            "missing footer": image[:-PAGE_SIZE],
            "partial footer": image[:-1],
            "extra page": image + bytes(PAGE_SIZE),
        }
        for label, damaged in cases.items():
            with self.subTest(label=label):
                self.assertEqual(verify(damaged)[0], 17)
        self.assertEqual(verify(b"")[0], 16)
        self.assertEqual(self.call(6, 17, buffer)[0], 0)

    def test_gubid_consumer_uses_transitive_journal_dependencies(self):
        graph = GraphBuilder(self.root / "consumer.sqlite")
        length = graph.new(NodeKind.INTEGER_CONSTANT, PAGE_SIZE)
        buffer = graph.call(10, [length], library_id=6)
        checksum = graph.call(4, [buffer], library_id=10, manifest=self.manifests["static"])
        graph.entry(checksum)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"journal-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True, check=True)
                self.assertEqual(result.stdout, f"{zlib.adler32(bytes(PAGE_SIZE))}\n")

    def test_gubid_fixed_page_commit_static_and_shared(self):
        graph = GraphBuilder(self.root / "publication-consumer.sqlite")
        db_path = self.root / "publication-db"
        temporary = self.root / "publication-temp"
        published = self.root / "publication-journal"
        original_page = bytes([31]) * PAGE_SIZE
        original = database_header(123, 2) + original_page
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def text(string):
            return graph.new(NodeKind.TEXT_CONSTANT, string)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)
            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        db = local(graph.call(1, [text(str(db_path)), integer(1)], library_id=6))
        journal = local(graph.call(1, [text(str(temporary)), integer(1)], library_id=6))
        buffer = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        indexes = local(graph.call(10, [integer(8)], library_id=6))
        replacement = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.extend([graph.call(8, [db(), integer(2)], library_id=6),
                           graph.call(8, [journal(), integer(2)], library_id=6),
                           graph.call(13, [indexes(), integer(0), integer(1)], library_id=6),
                           graph.call(14, [replacement(), integer(0), integer(PAGE_SIZE), integer(77)],
                                      library_id=6)])
        operation = graph.call(11, [db(), journal(), buffer(), integer(123), integer(456), indexes(),
                                    replacement(), text(str(self.root)), text(db_path.name),
                                    text(temporary.name), text(published.name)],
                               library_id=10, manifest=self.manifests["static"])
        graph.entry(operation)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                _, executable = build(graph.path, f"publication-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "publication-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                if os.name == "nt":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(db_path.read_bytes(), original)
                    self.assertTrue(temporary.exists())
                    self.assertFalse(published.exists())
                else:
                    self.assertEqual((result.returncode, result.stdout), (0, "0\n"), result.stderr)
                    self.assertEqual(db_path.read_bytes(), database_header(123, 2) + bytes([77]) * PAGE_SIZE)
                    self.assertFalse(temporary.exists())
                    self.assertFalse(published.exists())

    def test_gubid_growth_commit_static_and_shared(self):
        graph = GraphBuilder(self.root / "growth-consumer.sqlite")
        db_path, temporary, published = (self.root / name for name in
                                          ("growth-consumer-db", "growth-consumer-temp", "growth-consumer-journal"))
        original_page = bytes([31]) * PAGE_SIZE
        original = database_header(123, 2) + original_page
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def text(string):
            return graph.new(NodeKind.TEXT_CONSTANT, string)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)
            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        dependency = json.loads(self.manifests["static"].read_text(encoding="utf-8"))["dependencies"]
        page_manifest = next((self.manifests["static"].parent / path).resolve() for path in dependency
                             if json.loads((self.manifests["static"].parent / path).read_text(
                                 encoding="utf-8"))["library_id"] == 9)
        db = local(graph.call(1, [text(str(db_path)), integer(1)], library_id=6))
        journal = local(graph.call(1, [text(str(temporary)), integer(1)], library_id=6))
        buffer = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        indexes = local(graph.call(10, [integer(8)], library_id=6))
        replacement = local(graph.call(10, [integer(PAGE_SIZE * 2)], library_id=6))
        statements.extend([graph.call(8, [db(), integer(2)], library_id=6),
                           graph.call(8, [journal(), integer(2)], library_id=6),
                           graph.call(10, [buffer(), integer(123), integer(3)], library_id=9,
                                      manifest=page_manifest),
                           graph.call(15, [buffer(), integer(0), replacement(), integer(0), integer(PAGE_SIZE)],
                                      library_id=6),
                           graph.call(14, [replacement(), integer(PAGE_SIZE), integer(PAGE_SIZE), integer(77)],
                                      library_id=6)])
        operation = graph.call(18, [db(), journal(), buffer(), integer(123), integer(456), indexes(),
                                    replacement(), integer(3), text(str(self.root)), text(db_path.name),
                                    text(temporary.name), text(published.name)],
                               library_id=10, manifest=self.manifests["static"])
        graph.entry(operation)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                _, executable = build(graph.path, f"growth-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "growth-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                if os.name == "nt":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(db_path.read_bytes(), original)
                    self.assertTrue(temporary.exists())
                else:
                    self.assertEqual((result.returncode, result.stdout), (0, "0\n"), result.stderr)
                    self.assertEqual(db_path.read_bytes(),
                                     database_header(123, 3) + original_page + bytes([77]) * PAGE_SIZE)
                    self.assertFalse(temporary.exists())
                self.assertFalse(published.exists())

    def test_gubid_shrink_commit_static_and_shared(self):
        graph = GraphBuilder(self.root / "shrink-consumer.sqlite")
        db_path, temporary, published = (self.root / name for name in
                                          ("shrink-consumer-db", "shrink-consumer-temp", "shrink-consumer-journal"))
        original_page, removed_page = bytes([31]) * PAGE_SIZE, bytes([42]) * PAGE_SIZE
        original = database_header(123, 3) + original_page + removed_page
        edges, statements = [], []

        def integer(number):
            return graph.new(NodeKind.INTEGER_CONSTANT, number)

        def text(string):
            return graph.new(NodeKind.TEXT_CONSTANT, string)

        def local(expression):
            variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
            edges.extend([(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                          (declaration, expression, 1, 1)])
            statements.append(declaration)
            def reference():
                node = graph.new(NodeKind.VARIABLE_VALUE)
                edges.append((node, variable, 2, 0))
                return node
            return reference

        dependency = json.loads(self.manifests["static"].read_text(encoding="utf-8"))["dependencies"]
        page_manifest = next((self.manifests["static"].parent / path).resolve() for path in dependency
                             if json.loads((self.manifests["static"].parent / path).read_text(
                                 encoding="utf-8"))["library_id"] == 9)
        db = local(graph.call(1, [text(str(db_path)), integer(1)], library_id=6))
        journal = local(graph.call(1, [text(str(temporary)), integer(1)], library_id=6))
        buffer = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        indexes = local(graph.call(10, [integer(16)], library_id=6))
        replacement = local(graph.call(10, [integer(PAGE_SIZE)], library_id=6))
        statements.extend([graph.call(8, [db(), integer(2)], library_id=6),
                           graph.call(8, [journal(), integer(2)], library_id=6),
                           graph.call(13, [indexes(), integer(8), integer(2)], library_id=6),
                           graph.call(10, [buffer(), integer(123), integer(2)], library_id=9,
                                      manifest=page_manifest),
                           graph.call(15, [buffer(), integer(0), replacement(), integer(0), integer(PAGE_SIZE)],
                                      library_id=6)])
        operation = graph.call(19, [db(), journal(), buffer(), integer(123), integer(456), indexes(),
                                    replacement(), integer(2), text(str(self.root)), text(db_path.name),
                                    text(temporary.name), text(published.name)],
                               library_id=10, manifest=self.manifests["static"])
        graph.entry(operation)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = ? WHERE source_id = ? AND target_id = ?",
                               (len(statements), base + 5, base + 11))
            edges.extend((base + 5, statement, 1, index) for index, statement in enumerate(statements))
            connection.executemany("INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                                   edges)
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(original)
                temporary.write_bytes(b"")
                if published.exists():
                    published.unlink()
                _, executable = build(graph.path, f"shrink-consumer-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "shrink-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                if os.name == "nt":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(db_path.read_bytes(), original)
                    self.assertTrue(temporary.exists())
                else:
                    self.assertEqual((result.returncode, result.stdout), (0, "0\n"), result.stderr)
                    self.assertEqual(db_path.read_bytes(), database_header(123, 2) + original_page)
                    self.assertFalse(temporary.exists())
                self.assertFalse(published.exists())

    def test_gubid_recovery_on_open_static_and_shared(self):
        graph = GraphBuilder(self.root / "open-consumer.sqlite")
        db_path, journal_path = self.root / "open-consumer-db", self.root / "open-consumer-journal"
        original_page, changed_page = bytes([31]) * PAGE_SIZE, bytes([77]) * PAGE_SIZE
        header = database_header(123, 2)
        path = graph.new(NodeKind.TEXT_CONSTANT, str(db_path))
        mode = graph.new(NodeKind.INTEGER_CONSTANT, 1)
        opened = graph.call(1, [path, mode], library_id=6)
        variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
        lock_ref, recover_ref = graph.new(NodeKind.VARIABLE_VALUE), graph.new(NodeKind.VARIABLE_VALUE)
        lock = graph.call(8, [lock_ref, graph.new(NodeKind.INTEGER_CONSTANT, 2)], library_id=6)
        buffer = graph.call(10, [graph.new(NodeKind.INTEGER_CONSTANT, PAGE_SIZE)], library_id=6)
        operation = graph.call(12, [recover_ref, buffer, graph.new(NodeKind.INTEGER_CONSTANT, 123),
                                    graph.new(NodeKind.TEXT_CONSTANT, str(self.root)),
                                    graph.new(NodeKind.TEXT_CONSTANT, db_path.name),
                                    graph.new(NodeKind.TEXT_CONSTANT, journal_path.name)],
                               library_id=10, manifest=self.manifests["static"])
        graph.entry(operation)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                               (base + 5, base + 11))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                 (declaration, opened, 1, 1), (lock_ref, variable, 2, 0), (recover_ref, variable, 2, 0),
                 (base + 5, declaration, 1, 0), (base + 5, lock, 1, 1)],
            )
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(header + changed_page)
                journal_path.write_bytes(journal_image(123, 2, 456, [(1, original_page)]))
                _, executable = build(graph.path, f"open-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "open-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                if os.name == "nt":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(db_path.read_bytes(), header + changed_page)
                    self.assertTrue(journal_path.exists())
                else:
                    self.assertEqual((result.returncode, result.stdout), (0, "1\n"), result.stderr)
                    self.assertEqual(db_path.read_bytes(), header + original_page)
                    self.assertFalse(journal_path.exists())

    def test_gubid_open_and_recover_static_and_shared(self):
        graph = GraphBuilder(self.root / "open-recover-consumer.sqlite")
        db_path, journal_path = self.root / "open-recover-db", self.root / "open-recover-journal"
        original_page, changed_page = bytes([31]) * PAGE_SIZE, bytes([77]) * PAGE_SIZE
        header = database_header(123, 2)
        text = lambda s: graph.new(NodeKind.TEXT_CONSTANT, str(s))
        integer = lambda n: graph.new(NodeKind.INTEGER_CONSTANT, n)
        buffer = graph.call(10, [integer(PAGE_SIZE)], library_id=6)
        opened = graph.call(13, [text(db_path), buffer, integer(123), text(self.root),
                                 text(db_path.name), text(journal_path.name)],
                            library_id=10, manifest=self.manifests["static"])
        graph.entry(graph.call(21, [opened], library_id=6))
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                db_path.write_bytes(header + changed_page)
                journal_path.write_bytes(journal_image(123, 2, 456, [(1, original_page)]))
                _, executable = build(graph.path, f"open-recover-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "open-recover-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                if os.name == "nt":
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(db_path.read_bytes(), header + changed_page)
                    self.assertTrue(journal_path.exists())
                else:
                    self.assertEqual((result.returncode, result.stdout), (0, "2\n"), result.stderr)
                    self.assertEqual(db_path.read_bytes(), header + original_page)
                    self.assertFalse(journal_path.exists())

    def test_gubid_header_preimage_validation_static_and_shared(self):
        graph = GraphBuilder(self.root / "header-preimage-consumer.sqlite")
        journal_path = self.root / "header-preimage-consumer-journal"
        image = journal_image(123, 3, 456, [(0, database_header(123, 3))])
        journal_path.write_bytes(image)
        path = graph.new(NodeKind.TEXT_CONSTANT, str(journal_path))
        mode = graph.new(NodeKind.INTEGER_CONSTANT, 1)
        opened = graph.call(1, [path, mode], library_id=6)
        variable, declaration = graph.new(NodeKind.VARIABLE), graph.new(NodeKind.VARIABLE_DEFINITION)
        lock_ref, validate_ref = graph.new(NodeKind.VARIABLE_VALUE), graph.new(NodeKind.VARIABLE_VALUE)
        lock = graph.call(8, [lock_ref, graph.new(NodeKind.INTEGER_CONSTANT, 2)], library_id=6)
        buffer = graph.call(10, [graph.new(NodeKind.INTEGER_CONSTANT, PAGE_SIZE)], library_id=6)
        operation = graph.call(14, [validate_ref, buffer, graph.new(NodeKind.INTEGER_CONSTANT, 123)],
                               library_id=10, manifest=self.manifests["static"])
        graph.entry(operation)
        base = RESERVED_NODE_ID_MAX + 1
        with closing(sqlite3.connect(graph.path)) as connection, connection:
            connection.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                               (base + 5, base + 11))
            connection.executemany(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                [(variable, BUILTINS["int64_type"], 2, 0), (declaration, variable, 1, 0),
                 (declaration, opened, 1, 1), (lock_ref, variable, 2, 0), (validate_ref, variable, 2, 0),
                 (base + 5, declaration, 1, 0), (base + 5, lock, 1, 1)],
            )
        for linkage in ("static", "shared"):
            with self.subTest(linkage=linkage):
                _, executable = build(graph.path, f"header-preimage-{linkage}", cc=CC, ar=AR,
                                      output_root=self.root / "header-preimage-consumer-build",
                                      libraries=[self.manifests[linkage]], linkage=linkage)
                result = subprocess.run([str(executable)], capture_output=True, text=True)
                self.assertEqual((result.returncode, result.stdout), (0, "3\n"), result.stderr)
                self.assertEqual(journal_path.read_bytes(), image)

    @unittest.skipUnless(MINGW and MINGW_AR, "Windows cross-toolchain required")
    def test_journal_and_page_libraries_cross_compile(self):
        _, _, _, page_manifest = build_library(
            self.root / "page.sqlite", "page-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared")
        _, _, artifact, manifest = build_library(
            self.root / "journal.sqlite", "journal-windows", cc=MINGW, ar=MINGW_AR,
            output_root=self.root / "windows-build", linkage="shared", libraries=[page_manifest])
        self.assertEqual(artifact.read_bytes()[:2], b"MZ")
        graph = GraphBuilder(self.root / "windows-consumer.sqlite")
        length = graph.new(NodeKind.INTEGER_CONSTANT, PAGE_SIZE)
        buffer = graph.call(10, [length], library_id=6)
        checksum = graph.call(4, [buffer], library_id=10, manifest=manifest)
        graph.entry(checksum)
        _, executable = build(graph.path, "journal-windows-consumer", cc=MINGW, ar=MINGW_AR,
                              output_root=self.root / "windows-consumer-build",
                              libraries=[manifest], linkage="shared", windows=True)
        self.assertEqual(executable.read_bytes()[:2], b"MZ")


if __name__ == "__main__":
    unittest.main()
