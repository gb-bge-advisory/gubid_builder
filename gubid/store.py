"""A GUBID database directory the helper and compiler can use directly.

The stored program is one native file: an allocation bitmap, one deep B+tree
(library 81) per record table, and a chunk tree for records larger than one
value. Read commands run on a SQLite snapshot of it, cached by content hash.
A change is one native transaction. The directory is the normal place for new
code; `Store.export` returns it to SQLite. Works on Windows and POSIX, like native publication.

Opening trusts committed pages, and a commit relies on the graph rules checked
on the staged snapshot; `Store.check` verifies the whole stored database.

Pages: 0 header, 1 unused, 2 first allocation bitmap, 3..12 record table roots,
13 chunk root, 14 onwards managed. The first bitmap covers one segment of pages;
each further segment starts with its own bitmap page.
"""

from contextlib import ExitStack, closing, contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import tempfile
import time

from .catalog_interchange import write_catalog_sqlite
from .database import initialize
from .helper import _apply_batch_connection, _validate_batch_document
from .migration import CatalogSnapshot, _record_issues
from .native_build import build_store_libraries
from .native_runtime import (NativeCatalogError, NativeCatalogJournal, NativeCatalogRuntime,
                             RecoveredNativeCatalog, _Bytes, _invoke, _require_publication,
                             _texts, _track_native_graph_changes, _tracked_native_graph_edits)

STATE = "gubid-store.json"
DATABASE = "code.gubid"
VERSION = 2
TABLES = tuple(range(1, 11))
_PAGE = 4096
_BITMAP = 2
_CHUNK_ROOT = 3 + len(TABLES)
_ROOTS = (*range(3, _CHUNK_ROOT), _CHUNK_ROOT)
_FIRST_MANAGED = _CHUNK_ROOT + 1
# Pages covered by one bitmap.
_SEGMENT = (_PAGE - 36) * 8
# No single put allocates more pages than this.
_RESERVE = 8
_WRITE_SET_PAGES = 4096
# Import may span transactions, and a smaller write set makes each operation on it cheaper.
_IMPORT_WRITE_SET_PAGES = 512
# Room left in a write set for pages staged beyond a record's own estimate.
_WRITE_SET_MARGIN = 64
_CACHE_PAGES = 1024
_MAX_VALUE = 1024
_INLINE = _MAX_VALUE - 1
# These take no part in building the database libraries.
_NOT_BUILD_INPUTS = ("__main__.py", "audit.py", "helper.py", "native_runtime.py", "store.py")
_RUNTIMES = {}


def is_store(path):
    return os.path.isfile(os.path.join(path, STATE))


def _default_compiler():
    return "gcc" if os.name == "nt" else "cc"


@contextmanager
def _exclusive(handle):
    """Hold the directory lock, waiting for another process to finish."""
    if os.name != "nt":
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
        return
    import msvcrt

    while True:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            time.sleep(0.05)
    try:
        yield
    finally:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _sync_directory(path):
    # Windows cannot sync a directory this way; publication uses write-through moves.
    if os.name != "nt":
        directory = os.open(path, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def _digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _runtime_key(cc):
    # Sizes and times, not contents: reading the whole package on every command is slow.
    package = Path(__file__).resolve().parent
    digest = hashlib.sha256(f"{cc}\0{shutil.which(cc)}\0".encode())
    for path in sorted(package.rglob("*")):
        if path.suffix in (".py", ".c", ".h", ".json") and path.name not in _NOT_BUILD_INPUTS:
            status = path.stat()
            digest.update(f"{path.relative_to(package).as_posix()}\0{status.st_size}\0"
                          f"{status.st_mtime_ns}\0".encode())
    return digest.hexdigest()[:16]


def _pages_for(edits):
    # A split leaf keeps over 1 KiB of records, so a page per KiB is ample.
    return 32 + sum(len(edit.get("data", b"")) + 32 for edit in edits) // 1024


def _bitmaps(pages):
    """Return (bitmap page, first covered page) for a file of this many pages."""
    found = [(_BITMAP, _FIRST_MANAGED)]
    page = _FIRST_MANAGED + _SEGMENT
    while page < pages:
        found.append((page, page + 1))
        page += 1 + _SEGMENT
    return found


def _usable_size(pages):
    # A bitmap page must cover at least one page after itself.
    last, base = _bitmaps(pages)[-1]
    return pages + 1 if last != _BITMAP and base >= pages else pages


def _new_bitmap(call, buffer, base, count):
    call(25, 1, buffer, base, 1)
    call(25, 4, buffer, base)
    if count > 1:
        call(25, 9, buffer, count)


class _Session:
    """Record access to one recovered database through a private write set."""

    def __init__(self, runtime, recovered, identity, directory, write_pages=_WRITE_SET_PAGES):
        self.runtime, self.cache = runtime, recovered.cache
        self.identity, self.directory = identity, directory
        self.write_pages = write_pages
        self._resources = ExitStack()
        self._write_set = None
        self._current, self._headroom = 0, 0
        try:
            self.page, self.child, self.right, self.left, self.bitmap, self.work = (
                self._buffer(_PAGE) for _ in range(6))
            self.header, self.images = self._buffer(16), self._buffer(2 * _PAGE)
            self.scratch, self.entries = self._buffer(16), self._buffer(_PAGE)
            self.freed_buffer, self.freed = self._buffer(_PAGE), []
            self.source, self.value = self._buffer(_MAX_VALUE), self._buffer(_MAX_VALUE)
            self._resources.callback(self._release)
            self._renew()
        except BaseException:
            self._resources.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        self._resources.close()

    def _call(self, library, operation, *arguments):
        return _invoke(self.runtime, library, operation, *arguments)

    def _buffer(self, size):
        handle = self._call(6, 10, size)
        self._resources.callback(self._call, 6, 17, handle)
        return handle

    def _release(self):
        if self._write_set is not None:
            write_set, self._write_set = self._write_set, None
            self._call(18, 2, write_set)

    def _renew(self):
        self._release()
        self._write_set = self._call(18, 1, self.cache, self.write_pages)

    def staged(self):
        return self._call(18, 3, self._write_set)

    # Trees

    def init_roots(self):
        for root in _ROOTS:
            self._call(81, 1, self._write_set, root, self.page)
        self._put(_CHUNK_ROOT, 1, (2).to_bytes(8, "little"))

    def _get(self, root, key):
        length = self._call(81, 2, self._write_set, root, key, self.page, self.scratch, self.value, 0)
        return None if length < 0 else self.runtime.read_buffer(self.value, length)

    def _bitmap_free(self, page):
        self._call(18, 4, self._write_set, page, self.bitmap)
        return self._call(25, 2, self.bitmap)

    def _bitmap_for_put(self):
        """Choose a bitmap with room for one more put."""
        if not self._headroom:
            bitmaps = _bitmaps(self.pages())
            for step in range(len(bitmaps)):
                index = (self._current + step) % len(bitmaps)
                free = self._bitmap_free(bitmaps[index][0])
                if free >= _RESERVE:
                    self._current, self._headroom = index, free // _RESERVE
                    break
            else:
                return bitmaps[self._current][0]
        self._headroom -= 1
        return _bitmaps(self.pages())[self._current][0]

    def _put(self, root, key, data):
        bitmap = self._bitmap_for_put()
        self.runtime.write_buffer(self.source, data)
        self._call(81, 3, self._write_set, bitmap, root, key, self.source, 0, len(data), self.page,
                   self.child, self.right, self.left, self.bitmap, self.work, self.header, self.images)

    def _delete(self, root, key):
        removed = self._call(81, 4, self._write_set, root, key, self.page, self.scratch, self.freed_buffer)
        count = int.from_bytes(self.runtime.read_buffer(self.freed_buffer, 8), "little")
        if count:
            listed = self.runtime.read_buffer(self.freed_buffer, 8 + 8 * count)
            self.freed.extend(int.from_bytes(listed[at:at + 8], "little") for at in range(8, len(listed), 8))
        return removed

    def _release_freed(self):
        # Only at commit: a page already staged in this transaction cannot be claimed again.
        bitmaps = _bitmaps(self.pages())
        for page in self.freed:
            bitmap = next(bitmap for bitmap, base in reversed(bitmaps) if base <= page)
            self._call(26, 2, self._write_set, bitmap, page, self.bitmap)
        self.freed.clear()

    def _entries(self, root):
        """Yield every key and value of a tree, one native call per leaf."""
        key = 0
        while True:
            count = self._call(81, 7, self._write_set, root, key, self.page, self.scratch, self.entries)
            if not count:
                return
            data, at = self.runtime.read_buffer(self.entries, _PAGE), 0
            for _ in range(count):
                key, length = (int.from_bytes(data[at + skip:at + skip + 8], "little") for skip in (0, 8))
                at += 16 + length
                yield key, data[at - length:at]

    # Records: a value is 0 + data, or 1 + int64 length + int64 first chunk key.

    @staticmethod
    def _chunks(value):
        if value is None or value[0] == 0:
            return range(0)
        length, first = (int.from_bytes(value[at:at + 8], "little") for at in (1, 9))
        return range(first, first + (length + _MAX_VALUE - 1) // _MAX_VALUE)

    def put(self, table, key, data, *, new=False):
        """Store one record; `new` promises the key is absent, saving a lookup."""
        old = range(0) if new else self._chunks(self._get(2 + table, key))
        count = 0 if len(data) <= _INLINE else (len(data) + _MAX_VALUE - 1) // _MAX_VALUE
        if count > len(old):
            first = int.from_bytes(self._get(_CHUNK_ROOT, 1), "little")
            self._put(_CHUNK_ROOT, 1, (first + count).to_bytes(8, "little"))
            unused = old
        else:
            first, unused = old.start, old[count:]
        for chunk in unused:
            self._delete(_CHUNK_ROOT, chunk)
        for index in range(count):
            self._put(_CHUNK_ROOT, first + index, data[index * _MAX_VALUE:(index + 1) * _MAX_VALUE])
        value = (b"\1" + len(data).to_bytes(8, "little") + first.to_bytes(8, "little")
                 if count else b"\0" + data)
        self._put(2 + table, key, value)

    def delete(self, table, key):
        for chunk in self._chunks(self._get(2 + table, key)):
            self._delete(_CHUNK_ROOT, chunk)
        self._delete(2 + table, key)

    def records(self):
        for table in TABLES:
            for key, value in self._entries(2 + table):
                if value[0] == 0:
                    yield table, key, value[1:]
                    continue
                data = b"".join(self._get(_CHUNK_ROOT, chunk) or b"" for chunk in self._chunks(value))
                if len(data) != int.from_bytes(value[1:9], "little"):
                    raise ValueError(f"Damaged record {key} in table {table}")
                yield table, key, data

    def check(self):
        """Verify every tree and return the number of stored keys."""
        return sum(self._call(81, 6, self._write_set, root, self.page, self.scratch) for root in _ROOTS)

    # Transactions

    def pages(self):
        return self._call(11, 6, self.cache)

    def free_pages(self):
        return sum(self._bitmap_free(page) for page, _ in _bitmaps(self.pages()))

    def _publish(self, name, operation, *arguments):
        """Run a library 18 commit operation through a new journal."""
        temporary = f"{name}.tmp"
        with NativeCatalogJournal(self.runtime, str(self.directory / temporary)) as journal:
            _, views = _texts((str(self.directory), DATABASE, temporary, f"{name}.journal"))
            integers = (self._write_set, journal.handle, *arguments)
            function = getattr(self.runtime.libraries[18], f"gubid_lib_18_fn_{operation}")
            function.argtypes = ([ctypes.c_int64] * len(integers) + [_Bytes] * 4 +
                                 [ctypes.POINTER(ctypes.c_int64)])
            function.restype = ctypes.c_int64
            result = ctypes.c_int64()
            error = function(*integers, *views, ctypes.byref(result))
            if error:
                raise NativeCatalogError(18, operation, error)

    @contextmanager
    def _temporaries(self, *sizes):
        with ExitStack() as stack:
            handles = []
            for size in sizes:
                handles.append(self._call(6, 10, size))
                stack.callback(self._call, 6, 17, handles[-1])
            yield handles

    def commit(self, name, transaction):
        """Journal the staged pages; `name` must be listed for recovery beforehand."""
        self._release_freed()
        staged = self.staged()
        with self._temporaries(_PAGE, staged * 8, staged * _PAGE) as buffers:
            self._publish(name, 7, transaction, *buffers)
        self._renew()

    def grow(self, name, transaction, added):
        """Append free pages in their own transaction; the write set must be empty."""
        pages = self.pages()
        new_pages = _usable_size(pages + added)
        if self.staged():
            raise ValueError("The database can only grow between transactions")
        old, bitmaps = _bitmaps(pages), _bitmaps(new_pages)
        page, base = old[-1]
        count = min(_SEGMENT, new_pages - base)
        if count > pages - base:
            self._call(18, 4, self._write_set, page, self.bitmap)
            self._call(25, 9, self.bitmap, count)
            self._call(18, 5, self._write_set, page, self.bitmap)
        staged = self.staged()
        size = (1 + staged + new_pages - pages) * _PAGE
        with self._temporaries(_PAGE, (1 + staged) * 8, size) as (scratch, indexes, images):
            self._call(6, 14, images, 0, size, 0)
            self._call(9, 10, scratch, self.identity, new_pages)
            self._call(6, 15, scratch, 0, images, 0, _PAGE)
            # New bitmaps lie among the appended pages, which follow the staged ones.
            for page, base in bitmaps[len(old):]:
                _new_bitmap(self._call, self.bitmap, base, min(_SEGMENT, new_pages - base))
                self._call(6, 15, self.bitmap, 0, images, (1 + staged + page - pages) * _PAGE, _PAGE)
            self._publish(name, 10, transaction, scratch, indexes, images, new_pages)
        self._renew()
        self._headroom = 0


class Store:
    def __init__(self, directory, *, cc=None, ar="ar"):
        self.directory = Path(directory).resolve()
        self.database = self.directory / DATABASE
        self.cc, self.ar = cc or _default_compiler(), ar
        self._runtime = None

    @classmethod
    def create(cls, source, directory, *, cc=None, ar="ar"):
        """Copy a SQLite code database into a new GUBID database directory."""
        _require_publication()
        store = cls(directory, cc=cc, ar=ar)
        store.directory.mkdir()
        try:
            with CatalogSnapshot(source, table_count=len(TABLES)) as snapshot:
                edits = [{"table": table, "key": key, "data": data}
                         for table, key, data in snapshot.records()]
            identity = secrets.randbelow(2**62) + 1
            state = {"format": "gubid-store", "version": VERSION, "identity": identity,
                     "journal": "tx-0.journal", "transaction": 1}
            store._create_file(identity, _pages_for(edits))
            # Pages a record may stage; a split leaf keeps over 2 KiB of records.
            needs = [len(edit["data"]) // 2048 + 1 for edit in edits]
            capacity = min(_WRITE_SET_PAGES,
                           max(_IMPORT_WRITE_SET_PAGES, max(needs, default=0) + 2 * _WRITE_SET_MARGIN))
            with store._session(state, capacity) as session:
                session.init_roots()
                for edit, need in zip(edits, needs):
                    # The directory is not usable yet, so the import may span transactions.
                    if session.staged() + need > capacity - _WRITE_SET_MARGIN:
                        store._commit(session, state)
                    session.put(edit["table"], edit["key"], edit["data"], new=True)
                store._commit(session, state)
            store._save(state)
        except BaseException:
            shutil.rmtree(store.directory, ignore_errors=True)
            raise
        return len(edits)

    @classmethod
    def initialize(cls, directory, *, cc=None, ar="ar"):
        """Create an empty GUBID database directory."""
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "empty.sqlite"
            initialize(source)
            cls.create(source, directory, cc=cc, ar=ar)

    def export(self, destination):
        """Write a complete SQLite code database; never replace an existing file."""
        with self.snapshot() as snapshot, open(snapshot, "rb") as source:
            with open(destination, "xb") as output:
                try:
                    shutil.copyfileobj(source, output)
                except BaseException:
                    os.unlink(destination)
                    raise

    def runtime(self):
        """Load the database libraries, building them once per toolchain version.

        A process loads each version only once: the dynamic loader binds dependencies
        by name, so a second copy would not share handles with its own runtime.
        """
        if self._runtime is None:
            key = _runtime_key(self.cc)
            if key not in _RUNTIMES:
                _RUNTIMES[key] = self._load_runtime(self.directory / "runtime" / key)
            self._runtime = _RUNTIMES[key]
        return self._runtime

    def _load_runtime(self, root):
        manifest = root / "libraries.json"
        if not manifest.is_file():
            shutil.rmtree(root.parent, ignore_errors=True)
            artifacts = build_store_libraries(root, "store", cc=self.cc, ar=self.ar)
            manifest.write_text(json.dumps(
                {str(library): path.resolve().relative_to(root).as_posix()
                 for library, path in artifacts.items()}), encoding="utf-8")
        paths = json.loads(manifest.read_text(encoding="utf-8"))
        return NativeCatalogRuntime(
            {int(library): ctypes.CDLL(str(root / path)) for library, path in paths.items()})

    def _create_file(self, identity, free_pages):
        runtime = self.runtime()
        total = _FIRST_MANAGED + free_pages
        total = _usable_size(total + len(_bitmaps(total)) - 1)

        def call(library, operation, *arguments):
            return _invoke(runtime, library, operation, *arguments)

        with ExitStack() as stack, open(self.database, "xb") as output:
            buffer = call(6, 10, _PAGE)
            stack.callback(call, 6, 17, buffer)
            call(9, 10, buffer, identity, total)
            output.write(runtime.read_buffer(buffer, _PAGE))
            for page, base in _bitmaps(total):
                _new_bitmap(call, buffer, base, min(_SEGMENT, total - base))
                output.seek(page * _PAGE)
                output.write(runtime.read_buffer(buffer, _PAGE))
            output.truncate(total * _PAGE)
            output.flush()
            os.fsync(output.fileno())
        _sync_directory(self.directory)

    @contextmanager
    def _session(self, state, write_pages=_WRITE_SET_PAGES):
        with RecoveredNativeCatalog(
                self.runtime(), str(self.database), _CACHE_PAGES, state["identity"],
                directory_path=str(self.directory), database_name=DATABASE,
                journal_name=state["journal"]) as recovered:
            with _Session(self.runtime(), recovered, state["identity"], self.directory,
                          write_pages) as session:
                yield session

    def _next_transaction(self, state):
        # Record the journal name before it exists so an interrupted commit is recovered.
        transaction = state["transaction"]
        state.update(transaction=transaction + 1, journal=f"tx-{transaction}.journal")
        self._save(state)
        return f"tx-{transaction}", transaction

    def _commit(self, session, state):
        if session.staged():
            session.commit(*self._next_transaction(state))

    @contextmanager
    def _locked(self):
        _require_publication()
        with open(self.directory / "lock", "a+b") as handle, _exclusive(handle):
            yield

    def _state(self):
        state = json.loads((self.directory / STATE).read_text(encoding="utf-8"))
        if state.get("format") != "gubid-store" or state.get("version") != VERSION:
            raise ValueError("Unsupported GUBID database directory; recreate it with store-create")
        return state

    def _save(self, state):
        temporary = self.directory / f"{STATE}.tmp"
        with open(temporary, "w", encoding="utf-8") as output:
            json.dump(state, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, self.directory / STATE)

    def _cached(self):
        return self.directory / "snapshot" / f"{_digest(self.database)}.sqlite"

    def _export(self, session):
        directory = self.directory / "snapshot"
        shutil.rmtree(directory, ignore_errors=True)
        directory.mkdir()
        partial = directory / "partial.sqlite"
        write_catalog_sqlite(session.records(), partial, table_count=len(TABLES))
        path = self._cached()
        os.replace(partial, path)
        return path

    def _snapshot(self, state):
        path = self._cached()
        if os.path.lexists(self.directory / state["journal"]) or not path.is_file():
            with self._session(state) as session:
                path = self._export(session)
        return path

    @contextmanager
    def snapshot(self):
        """Yield the path of a read-only SQLite copy of the current database."""
        with self._locked():
            yield str(self._snapshot(self._state()))

    def apply(self, document, *, max_operations=None):
        """Commit one graph batch and return the helper's result."""
        _validate_batch_document(document, max_operations=max_operations)
        return self.transact(lambda connection: _apply_batch_connection(connection, document))

    def transact(self, edit):
        """Run `edit` on a staged SQLite copy and commit the rows it changed."""
        with self._locked():
            state = self._state()
            current = self._snapshot(state)
            staged = current.parent / "staged.sqlite"
            shutil.copyfile(current, staged)
            try:
                with closing(sqlite3.connect(staged)) as connection:
                    _track_native_graph_changes(connection)
                    result = edit(connection)
                    connection.commit()
                    # The edit keeps the graph rules; check only what records require.
                    issues = _record_issues(connection, table_count=len(TABLES))
                    if issues:
                        raise ValueError("; ".join(issues))
                    edits = _tracked_native_graph_edits(connection, None, table_count=len(TABLES))
                if edits:
                    self._write(state, edits)
                    os.replace(staged, self._cached())
                    current.unlink(missing_ok=True)
            finally:
                staged.unlink(missing_ok=True)
            return result

    def _write(self, state, edits):
        with self._session(state) as session:
            # Each bitmap may keep a remainder too small for another put.
            needed = _pages_for(edits) + _RESERVE * len(_bitmaps(session.pages()))
            free = session.free_pages()
            if free < needed:
                managed = session.pages() - _FIRST_MANAGED
                added = max(needed - free, min(managed // 4, 4096), 64)
                session.grow(*self._next_transaction(state), added)
        # Growth changes the page count, so write through a freshly opened database.
        with self._session(state) as session:
            for edit in edits:
                if edit["op"] == "put":
                    session.put(edit["table"], edit["key"], edit["data"])
                else:
                    session.delete(edit["table"], edit["key"])
            self._commit(session, state)

    def check(self):
        """Verify the trees and the whole graph of the stored database."""
        with self._locked(), self._session(self._state()) as session:
            result = {"keys": session.check(), "pages": session.pages(),
                      "free_pages": session.free_pages()}
            self._export(session)
            return result
