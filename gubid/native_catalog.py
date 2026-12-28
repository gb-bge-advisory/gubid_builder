"""Scan a caller-locked experimental native catalog through its GUBID libraries."""

import ctypes
import os
import stat
from contextlib import ExitStack, closing, contextmanager


class _Bytes(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_size_t)]


def _texts(paths):
    if any(not isinstance(path, str) or "\0" in path for path in paths):
        raise ValueError("Native catalog paths must be NUL-free text")
    encoded = [path.encode("utf-8") for path in paths]
    storage = [ctypes.c_char_p(path) for path in encoded]
    views = [_Bytes(ctypes.cast(data, ctypes.c_void_p), len(path))
             for data, path in zip(storage, encoded)]
    return storage, views


class NativeCatalogRuntime:
    """Dispatch calls to caller-loaded shared libraries using the GUBID C ABI."""

    def __init__(self, libraries):
        self.libraries = dict(libraries)

    def __call__(self, library, operation, *arguments):
        if any(type(value) is not int or not -(2**63) <= value < 2**63 for value in arguments):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        function = getattr(self.libraries[library], f"gubid_lib_{library}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(arguments) + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        return function(*arguments, ctypes.byref(result)), result.value

    def write_buffer(self, buffer, data):
        """Copy bytes into a positioned buffer through its checked runtime API."""
        if type(buffer) is not int or not 1 <= buffer < 2**63 or not isinstance(data, bytes):
            raise ValueError("Invalid native buffer or data")
        function = self.libraries[6].gubid_lib_6_fn_20
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, _Bytes, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        storage = ctypes.c_char_p(data)
        view = _Bytes(ctypes.cast(storage, ctypes.c_void_p), len(data))
        result = ctypes.c_int64()
        error = function(buffer, 0, view, ctypes.byref(result))
        if error:
            raise NativeCatalogError(6, 20, error)

    def read_buffer(self, buffer, size):
        """Copy a positioned buffer into Python-owned bytes."""
        if (type(buffer) is not int or not 1 <= buffer < 2**63 or
                type(size) is not int or not 0 <= size < 2**63):
            raise ValueError("Invalid native buffer or size")
        function = self.libraries[6].gubid_positioned_buffer_read
        function.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.c_void_p]
        function.restype = ctypes.c_int64
        storage = (ctypes.c_ubyte * size)()
        error = function(buffer, 0, size, storage)
        if error:
            raise NativeCatalogError(6, "buffer_read", error)
        return bytes(storage)

    def create_locked_file(self, path):
        """Create a new empty file and return its exclusively locked handle.

        The caller owns the handle. A lock failure can leave the file in place;
        this operation does not sync the file or containing directory.
        """
        storage, views = _texts((path,))
        function = self.libraries[6].gubid_lib_6_fn_1
        function.argtypes = [_Bytes, ctypes.c_int64, ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        handle = ctypes.c_int64()
        error = function(views[0], 2, ctypes.byref(handle))
        if error:
            raise NativeCatalogError(6, 1, error)
        with ExitStack() as resources:
            resources.callback(_invoke, self, 6, 2, handle.value)
            _invoke(self, 6, 8, handle.value, 2)
            resources.pop_all()
        return handle.value

    def create_header_file(self, path, identity):
        """Create and sync a header-only file, returning its exclusively locked handle.

        The caller owns the handle. Failure after creation may leave a partial
        file; this operation does not sync the containing directory.
        """
        if type(identity) is not int or not 1 <= identity < 2**63:
            raise ValueError("Database identity must be a positive int64")
        handle = self.create_locked_file(path)
        with ExitStack() as resources:
            resources.callback(_invoke, self, 6, 2, handle)
            buffer = _invoke(self, 6, 10, 4096)
            with ExitStack() as buffers:
                buffers.callback(_invoke, self, 6, 17, buffer)
                _invoke(self, 9, 10, buffer, identity, 1)
                _invoke(self, 9, 6, handle, 0, buffer)
                _invoke(self, 6, 7, handle)
            resources.pop_all()
        return handle

    def commit_catalog(self, write_set, journal, transaction, scratch, indexes, images,
                       directory, roots, root, leaf, overflow, ownership, bitmap,
                       cycle_workspace, *, directory_path, database_name, temporary_name,
                       journal_name, table_count=9, validate_graph=True):
        """Journal a staged catalog; failures require recovery.

        validate_graph=False is for callers that already checked the staged
        graph: only the tree structure is verified before journaling.
        """
        if type(table_count) is not int or table_count not in (9, 10):
            raise ValueError("Native catalog requires nine or ten tables")
        integers = (write_set, journal, transaction, scratch, indexes, images, directory,
                    roots, root, leaf, overflow, ownership, bitmap, cycle_workspace)
        if any(type(value) is not int or not -(2**63) <= value < 2**63 for value in integers):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        storage, views = _texts((directory_path, database_name, temporary_name, journal_name))
        library, operation = (57 if table_count == 10 else 49), 2
        if not validate_graph:
            library, operation, integers = 45, 4, integers[:-1]
        function = getattr(self.libraries[library], f"gubid_lib_{library}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(integers) + [_Bytes] * len(views) + [
            ctypes.POINTER(ctypes.c_int64)
        ]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(*integers, *views, ctypes.byref(result))
        if error:
            raise NativeCatalogError(library, operation, error)
        return result.value

    def bootstrap_catalog(self, write_set, journal, transaction, table_ids, free_pages,
                          scratch, indexes, images, directory, root, leaf, bitmap, *,
                          directory_path, database_name, temporary_name, journal_name):
        """Create empty shared trees in a header-only database through the journal."""
        integers = (write_set, journal, transaction, table_ids, free_pages, scratch,
                    indexes, images, directory, root, leaf, bitmap)
        if any(type(value) is not int or not -(2**63) <= value < 2**63 for value in integers):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        storage, views = _texts((directory_path, database_name, temporary_name, journal_name))
        function = self.libraries[45].gubid_lib_45_fn_5
        function.argtypes = [ctypes.c_int64] * len(integers) + [_Bytes] * len(views) + [
            ctypes.POINTER(ctypes.c_int64)
        ]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(*integers, *views, ctypes.byref(result))
        if error:
            raise NativeCatalogError(45, 5, error)
        return result.value

    def grow_catalog(self, write_set, journal, transaction, new_pages, scratch, indexes,
                     images, directory, roots, root, leaf, overflow, ownership, bitmap,
                     cycle_workspace, *, directory_path, database_name, temporary_name,
                     journal_name, table_count=9):
        """Validate and journal growth of a nine- or ten-table catalog."""
        return self._resize_catalog(
            1, write_set, journal, transaction, new_pages, scratch, indexes, images, directory, roots,
            root, leaf, overflow, ownership, bitmap, cycle_workspace, directory_path=directory_path,
            database_name=database_name, temporary_name=temporary_name, journal_name=journal_name,
            table_count=table_count,
        )

    def shrink_catalog(self, write_set, journal, transaction, new_pages, scratch, indexes,
                       images, directory, roots, root, leaf, overflow, ownership, bitmap,
                       cycle_workspace, *, directory_path, database_name, temporary_name,
                       journal_name, table_count=9):
        """Validate and journal free-tail shrinkage of a nine- or ten-table catalog."""
        return self._resize_catalog(
            2, write_set, journal, transaction, new_pages, scratch, indexes, images, directory, roots,
            root, leaf, overflow, ownership, bitmap, cycle_workspace, directory_path=directory_path,
            database_name=database_name, temporary_name=temporary_name, journal_name=journal_name,
            table_count=table_count,
        )

    def _resize_catalog(self, operation, write_set, journal, transaction, new_pages, scratch, indexes,
                        images, directory, roots, root, leaf, overflow, ownership, bitmap, cycle_workspace, *,
                        directory_path, database_name, temporary_name, journal_name, table_count):
        if type(table_count) is not int or table_count not in (9, 10):
            raise ValueError("Native catalog requires nine or ten tables")
        integers = (write_set, journal, transaction, new_pages, scratch, indexes, images,
                    directory, roots, root, leaf, overflow, ownership, bitmap, cycle_workspace)
        if any(type(value) is not int or not -(2**63) <= value < 2**63 for value in integers):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        storage, views = _texts((directory_path, database_name, temporary_name, journal_name))
        library = 58 if table_count == 10 else 53
        function = getattr(self.libraries[library], f"gubid_lib_{library}_fn_{operation}")
        function.argtypes = [ctypes.c_int64] * len(integers) + [_Bytes] * len(views) + [
            ctypes.POINTER(ctypes.c_int64)
        ]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(*integers, *views, ctypes.byref(result))
        if error:
            raise NativeCatalogError(library, operation, error)
        return result.value

    def grow_empty_catalog(self, write_set, journal, transaction, new_pages, scratch, indexes,
                           images, directory, roots, root, leaf, overflow, ownership, bitmap, *,
                           directory_path, database_name, temporary_name, journal_name):
        """Journal shared-storage growth; callers must separately check catalog emptiness."""
        integers = (write_set, journal, transaction, new_pages, scratch, indexes, images,
                    directory, roots, root, leaf, overflow, ownership, bitmap)
        if any(type(value) is not int or not -(2**63) <= value < 2**63 for value in integers):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        storage, views = _texts((directory_path, database_name, temporary_name, journal_name))
        function = self.libraries[52].gubid_lib_52_fn_1
        function.argtypes = [ctypes.c_int64] * len(integers) + [_Bytes] * len(views) + [
            ctypes.POINTER(ctypes.c_int64)
        ]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(*integers, *views, ctypes.byref(result))
        if error:
            raise NativeCatalogError(52, 1, error)
        return result.value

    def open_recovered(self, path, scratch, identity, *, directory_path,
                       database_name, journal_name):
        """Open, exclusively lock and recover an existing native database."""
        if any(type(value) is not int or not -(2**63) <= value < 2**63
               for value in (scratch, identity)):
            raise ValueError("Native catalog arguments must be signed int64 integers")
        storage, views = _texts((path, directory_path, database_name, journal_name))
        function = self.libraries[10].gubid_lib_10_fn_13
        function.argtypes = [_Bytes, ctypes.c_int64, ctypes.c_int64, _Bytes, _Bytes, _Bytes,
                             ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(views[0], scratch, identity, *views[1:], ctypes.byref(result))
        if error:
            raise NativeCatalogError(10, 13, error)
        return result.value


class NativeCatalogError(ValueError):
    """A native catalog operation returned a GUBID error."""

    def __init__(self, library, operation, code):
        self.library = library
        self.operation = operation
        self.code = code
        super().__init__(f"Native catalog library {library} operation {operation} failed: {code}")


class NativeCatalogCapacityError(ValueError):
    """The staged catalog needs free pages that are not available."""


class NativeCatalogRetryError(ValueError):
    """A managed edit or growth attempt failed; the named journal may need recovery."""

    def __init__(self, operation, phase, journal_name, growth_steps, cause):
        self.phase = phase
        self.journal_name = journal_name
        self.growth_steps = growth_steps
        recovery = (f"recover journal {journal_name!r}" if journal_name is not None
                    else "inspect the conflicting files and determine the exact recovery journal")
        super().__init__(f"Native {operation} {phase} failed; {recovery} before access "
                         f"({growth_steps} completed growth steps): {cause}")


class NativeCatalogGraphRetryError(NativeCatalogRetryError):
    def __init__(self, phase, journal_name, growth_steps, cause):
        super().__init__("graph", phase, journal_name, growth_steps, cause)


class NativeCatalogEditRetryError(NativeCatalogRetryError):
    def __init__(self, phase, journal_name, growth_steps, cause):
        super().__init__("structured edit", phase, journal_name, growth_steps, cause)


def _invoke(call, library, operation, *arguments):
    error, result = call(library, operation, *arguments)
    if error:
        raise NativeCatalogError(library, operation, error)
    if type(result) is not int:
        raise ValueError("Invalid native catalog operation result")
    return result


def _limit(max_record_bytes):
    if max_record_bytes is not None and (
        type(max_record_bytes) is not int or max_record_bytes < 0
    ):
        raise ValueError("Maximum record size must be a nonnegative integer")


def _catalog_byte_limit(max_catalog_bytes):
    if max_catalog_bytes is not None and (
        type(max_catalog_bytes) is not int or max_catalog_bytes < 0
    ):
        raise ValueError("Maximum total record size must be a nonnegative integer")


def _cache_arguments(database, capacity, identity):
    max_slots = (2**63 - 1 - 64) // 4104
    if (type(database) is not int or not 1 <= database < 2**63 or
            type(capacity) is not int or not 1 <= capacity <= max_slots or
            type(identity) is not int or not 1 <= identity < 2**63):
        raise ValueError("Invalid native catalog cache arguments")


class NativeCatalogCache:
    """Own a page cache borrowing an exclusively locked, recovered file."""

    def __init__(self, call, database, capacity, identity):
        _cache_arguments(database, capacity, identity)
        self._call, self._closed = call, False
        with ExitStack() as cache_cleanup:
            with ExitStack() as scratch_cleanup:
                scratch = _invoke(call, 6, 10, 4096)
                scratch_cleanup.callback(_invoke, call, 6, 17, scratch)
                self.handle = _invoke(call, 11, 1, database, capacity, identity, scratch)
                cache_cleanup.callback(_invoke, call, 11, 2, self.handle)
            cache_cleanup.pop_all()

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Native catalog cache is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            _invoke(self._call, 11, 2, self.handle)


class NativeCatalogJournal:
    """Own a newly created, exclusively locked private journal file."""

    def __init__(self, runtime, path):
        self._runtime = runtime
        self._closed = False
        self.handle = runtime.create_locked_file(path)

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Native catalog journal is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            _invoke(self._runtime, 6, 2, self.handle)


class RecoveredNativeCatalog:
    """Own a recovered, exclusively locked database and its page cache."""

    def __init__(self, runtime, path, capacity, identity, *,
                 directory_path, database_name, journal_name):
        _cache_arguments(1, capacity, identity)
        _texts((path, directory_path, database_name, journal_name))
        self._closed = False
        self._resources = ExitStack()
        try:
            with ExitStack() as scratch_cleanup:
                scratch = _invoke(runtime, 6, 10, 4096)
                scratch_cleanup.callback(_invoke, runtime, 6, 17, scratch)
                self.database = runtime.open_recovered(
                    path, scratch, identity, directory_path=directory_path,
                    database_name=database_name, journal_name=journal_name,
                )
                self._resources.callback(_invoke, runtime, 6, 2, self.database)
                self._cache = NativeCatalogCache(runtime, self.database, capacity, identity)
                self._resources.callback(self._cache.close)
                self.cache = self._cache.handle
        except BaseException:
            self._resources.close()
            raise

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Recovered native catalog is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            self._resources.close()


class NativeCatalogWorkspace:
    """Own distinct work buffers for one stable nine- or ten-table catalog view."""

    def __init__(self, call, cache, node_count, *, table_count=9):
        if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
            raise ValueError("Node count must fit the native cycle workspace")
        if type(table_count) is not int or table_count not in (9, 10):
            raise ValueError("Native catalog requires nine or ten tables")
        page_count = _invoke(call, 11, 6, cache)
        if not 1 <= page_count < 2**63:
            raise ValueError("Invalid native catalog page count")
        self._call, self._handles, self._closed = call, [], False
        sizes = {
            "directory": 4096, "roots": 8 * table_count, "root": 4096, "leaf": 4096,
            "overflow": 4096, "ownership": page_count, "left": 4096, "right": 4096,
            "scratch": 4096, "bitmap": 4096, "page": 4096, "indexes": 16,
            "images": 8192, "cycle_workspace": 17 * node_count,
        }
        try:
            for name, size in sizes.items():
                handle = _invoke(call, 6, 10, size)
                self._handles.append(handle)
                setattr(self, name, handle)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Native catalog workspace is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self._closed:
            return
        self._closed = True
        error = None
        while self._handles:
            handle = self._handles.pop()
            try:
                _invoke(self._call, 6, 17, handle)
            except BaseException as failure:
                if error is None:
                    error = failure
        if error is not None:
            raise error


def bootstrap_native_catalog(runtime, cache, journal, transaction, free_pages, *,
                             directory_path, database_name, temporary_name, journal_name,
                             table_count=9):
    """Bootstrap nine or ten empty tables into a locked header-only native database.

    The caller owns the cache and locked database and private journal. Any
    failure can leave an uncertain outcome: close, reopen and recover before
    further access. This does not create or publish the database file.
    """
    from .migration import BITMAP_CAPACITY

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    if type(free_pages) is not int or not 0 <= free_pages <= BITMAP_CAPACITY - (2 * table_count + 1):
        raise ValueError("Invalid native catalog free-page count")
    with ExitStack() as stack:
        write_set = _invoke(runtime, 18, 1, cache, 1)
        stack.callback(_invoke, runtime, 18, 2, write_set)

        def allocate(size):
            handle = _invoke(runtime, 6, 10, size)
            stack.callback(_invoke, runtime, 6, 17, handle)
            return handle

        table_ids, scratch, indexes, images, directory, root, leaf, bitmap = (
            allocate(size) for size in (8 * table_count, 4096, 8, (3 + 2 * table_count + free_pages) * 4096,
                                        4096, 4096, 4096, 4096)
        )
        runtime.write_buffer(table_ids, b"".join(table.to_bytes(8, "little")
                                                for table in range(1, table_count + 1)))
        result = runtime.bootstrap_catalog(
            write_set, journal, transaction, table_ids, free_pages, scratch, indexes,
            images, directory, root, leaf, bitmap, directory_path=directory_path,
            database_name=database_name, temporary_name=temporary_name, journal_name=journal_name,
        )
        if result != free_pages:
            raise ValueError("Native catalog bootstrap free-page count changed")
        return result


def _catalog_names(directory_path, names):
    _texts((directory_path, *names))
    if (not directory_path or len(set(names)) != len(names) or
            any(not name or name in (".", "..") or any(c in name for c in "/\\:")
                for name in names)):
        raise ValueError("Native catalog paths require distinct simple names")


def create_native_catalog(runtime, *, directory_path, database_name, temporary_name,
                          journal_name, identity, transaction, free_pages, cache_capacity=1, table_count=9):
    """Create and bootstrap a private catalog without replacing existing paths.

    The directory must be trusted and names must be distinct simple components.
    This does not publish a completed database or independently sync its
    directory after creation. Failures may leave partial files or a journal
    requiring recovery; never blindly remove or reuse them.
    """
    from .migration import BITMAP_CAPACITY

    names = (database_name, temporary_name, journal_name)
    _catalog_names(directory_path, names)
    _cache_arguments(1, cache_capacity, identity)
    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    if type(free_pages) is not int or not 0 <= free_pages <= BITMAP_CAPACITY - (2 * table_count + 1):
        raise ValueError("Invalid native catalog free-page count")
    path = os.path.join(directory_path, database_name)
    journal_path = os.path.join(directory_path, temporary_name)
    with ExitStack() as stack:
        database = runtime.create_header_file(path, identity)
        stack.callback(_invoke, runtime, 6, 2, database)
        cache = stack.enter_context(NativeCatalogCache(runtime, database, cache_capacity, identity))
        journal = stack.enter_context(NativeCatalogJournal(runtime, journal_path))
        return bootstrap_native_catalog(
            runtime, cache.handle, journal.handle, transaction, free_pages,
            directory_path=directory_path, database_name=database_name,
            temporary_name=temporary_name, journal_name=journal_name, table_count=table_count,
        )


def grow_native_catalog(runtime, cache, journal, transaction, additional_pages, node_count, *,
                        directory_path, database_name, temporary_name, journal_name, table_count=9):
    """Journal free-page growth of a locked, stable, validated catalog.

    The caller owns the cache, locked database and private journal. Any
    failure can leave an uncertain outcome: close, reopen and recover before
    access. Node count must be exact and growth must fit the single bitmap.
    """
    return _grow_native_catalog(
        runtime, cache, journal, transaction, additional_pages, node_count, False,
        directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, table_count=table_count,
    )


def shrink_native_catalog(runtime, cache, journal, transaction, removed_pages, node_count, *,
                          directory_path, database_name, temporary_name, journal_name, table_count=9):
    """Journal removal of a free, contiguous file tail from a locked, stable catalog.

    The caller owns the cache, locked database and private journal. Any
    failure can leave an uncertain outcome: close, reopen and recover before
    access. Node count must be exact; allocated tail pages cannot be removed.
    """
    from .migration import BITMAP_CAPACITY

    if type(removed_pages) is not int or not 1 <= removed_pages <= BITMAP_CAPACITY:
        raise ValueError("Invalid native catalog shrink")
    options = _layout_options(table_count)
    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _texts((directory_path, database_name, temporary_name, journal_name))
    with NativeCatalogWorkspace(runtime, cache, node_count, **options) as work, ExitStack() as stack:
        current_pages = _invoke(runtime, 11, 6, cache)
        new_pages = current_pages - removed_pages
        if new_pages < 3:
            raise ValueError("Native catalog shrink removes required pages")
        write_set = _invoke(runtime, 18, 1, cache, 1)
        stack.callback(_invoke, runtime, 18, 2, write_set)
        indexes = _invoke(runtime, 6, 10, (2 + removed_pages) * 8)
        stack.callback(_invoke, runtime, 6, 17, indexes)
        images = _invoke(runtime, 6, 10, 2 * 4096)
        stack.callback(_invoke, runtime, 6, 17, images)
        result = runtime.shrink_catalog(
            write_set, journal, transaction, new_pages, work.scratch, indexes, images,
            work.directory, work.roots, work.root, work.leaf, work.overflow, work.ownership,
            work.bitmap, work.cycle_workspace, directory_path=directory_path,
            database_name=database_name, temporary_name=temporary_name, journal_name=journal_name, **options,
        )
        if result != removed_pages:
            raise ValueError("Native catalog shrink count changed")
        return result


def _grow_native_catalog(runtime, cache, journal, transaction, additional_pages, node_count, empty, *,
                         directory_path, database_name, temporary_name, journal_name, table_count=9):
    from .migration import BITMAP_CAPACITY
    if type(additional_pages) is not int or not 1 <= additional_pages <= BITMAP_CAPACITY:
        raise ValueError("Invalid native catalog growth")
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    workspace_options = {"table_count": table_count} if table_count != 9 else {}
    with NativeCatalogWorkspace(runtime, cache, node_count, **workspace_options) as work, ExitStack() as stack:
        current_pages = _invoke(runtime, 11, 6, cache)
        new_pages = current_pages + additional_pages
        if new_pages > BITMAP_CAPACITY + 2:
            raise ValueError("Native catalog growth exceeds bitmap capacity")
        write_set = _invoke(runtime, 18, 1, cache, 1)
        stack.callback(_invoke, runtime, 18, 2, write_set)
        indexes = _invoke(runtime, 6, 10, 16)
        stack.callback(_invoke, runtime, 6, 17, indexes)
        images = _invoke(runtime, 6, 10, (2 + additional_pages) * 4096)
        stack.callback(_invoke, runtime, 6, 17, images)
        common = (write_set, journal, transaction, new_pages, work.scratch, indexes, images,
                  work.directory, work.roots, work.root, work.leaf, work.overflow,
                  work.ownership, work.bitmap)
        paths = {"directory_path": directory_path, "database_name": database_name,
                 "temporary_name": temporary_name, "journal_name": journal_name}
        if empty:
            count = _invoke(runtime, 45, 1, write_set, work.directory, work.roots, work.root,
                            work.leaf, work.overflow, work.ownership, work.bitmap)
            if count != 0:
                raise ValueError("Native catalog growth requires empty tables")
            result = runtime.grow_empty_catalog(*common, **paths)
        else:
            result = runtime.grow_catalog(*common, work.cycle_workspace, **paths, **workspace_options)
        if result != additional_pages:
            raise ValueError("Native catalog growth count changed")
        return result


def _snapshot_table_count(snapshot):
    table_count = getattr(snapshot, "table_count", 9)
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    return table_count


def _layout_options(table_count):
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    return {"table_count": table_count} if table_count == 10 else {}


def import_catalog_snapshot(runtime, snapshot, cache, journal, transaction, capacity, *,
                            directory_path, database_name, temporary_name, journal_name,
                            max_record_bytes=None):
    """Stage and commit one pinned snapshot into an empty locked native view.

    The caller owns the snapshot, cache, locked database and private journal.
    This does not open or publish a destination, or verify its reopened bytes.
    On commit failure close and reopen for recovery before further access.
    """
    table_count = _snapshot_table_count(snapshot)
    options = {"table_count": table_count} if table_count != 9 else {}
    node_count = snapshot.report["tables"][2]["records"]
    with NativeCatalogWorkspace(runtime, cache, node_count, **options) as work, ExitStack() as stack:
        with closing(snapshot.records()) as records:
            write_set, count = stage_new_native_catalog(
                runtime, records, cache, capacity, work.directory, work.roots, work.root,
                work.leaf, work.overflow, work.ownership, work.left, work.right, work.scratch,
                work.bitmap, work.page, work.indexes, work.images, work.cycle_workspace,
                max_record_bytes=max_record_bytes, write_buffer=runtime.write_buffer, **options,
            )
            stack.callback(_invoke, runtime, 18, 2, write_set)
        staged = _invoke(runtime, 18, 3, write_set)
        if not 0 < staged <= (2**63 - 1) // 4096:
            raise ValueError("Invalid native catalog staged-page count")
        indexes = _invoke(runtime, 6, 10, staged * 8)
        stack.callback(_invoke, runtime, 6, 17, indexes)
        images = _invoke(runtime, 6, 10, staged * 4096)
        stack.callback(_invoke, runtime, 6, 17, images)
        committed = runtime.commit_catalog(
            write_set, journal, transaction, work.scratch, indexes, images, work.directory,
            work.roots, work.root, work.leaf, work.overflow, work.ownership, work.bitmap,
            work.cycle_workspace, directory_path=directory_path, database_name=database_name,
            temporary_name=temporary_name, journal_name=journal_name, **options,
        )
        if committed != staged:
            raise ValueError("Native catalog committed-page count does not match staged pages")
        return count


def verify_native_catalog(call, snapshot, cache, capacity, *, max_record_bytes=None,
                          max_catalog_records=None, max_catalog_bytes=None):
    """Compare a stable recovered native catalog with the same pinned snapshot.

    The caller must exclusively lock the recovered database and keep the cache
    and snapshot stable. This validates the staged view and encoded content,
    not crash durability or complete language semantics.
    """
    table_count = _snapshot_table_count(snapshot)
    options = {"table_count": table_count} if table_count != 9 else {}
    _limit(max_record_bytes)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    node_count = snapshot.report["tables"][2]["records"]
    with NativeCatalogWorkspace(call, cache, node_count, **options) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        records = iter_native_catalog(
            call, write_set, work.directory, work.roots, work.root, work.leaf,
            work.overflow, work.ownership, work.bitmap, work.cycle_workspace,
            max_record_bytes=max_record_bytes, max_records=max_catalog_records,
            max_total_record_bytes=max_catalog_bytes, read_buffer=getattr(call, "read_buffer", None), **options,
        )
        with closing(records):
            return snapshot.verify(records)


def import_snapshot_to_new_native(runtime, snapshot, *, directory_path, database_name,
                                  bootstrap_temporary_name, bootstrap_journal_name,
                                  import_temporary_name, import_journal_name, identity,
                                  bootstrap_transaction, import_transaction, free_pages,
                                  capacity, cache_capacity=1, max_record_bytes=None):
    """Create, import and reopen-verify a private native catalog.

    The caller owns the pinned snapshot and trusted directory. No final
    publication or automatic retry is performed. Errors may leave an
    incomplete database or journal requiring recovery or inspection.
    """
    from .migration import BITMAP_CAPACITY

    table_count = _snapshot_table_count(snapshot)
    options = {"table_count": table_count} if table_count != 9 else {}
    _catalog_names(directory_path, (database_name, bootstrap_temporary_name,
                                   bootstrap_journal_name, import_temporary_name,
                                   import_journal_name))
    _cache_arguments(1, cache_capacity, identity)
    if (any(type(value) is not int or not 1 <= value < 2**63
            for value in (bootstrap_transaction, import_transaction)) or
            bootstrap_transaction == import_transaction):
        raise ValueError("Transactions must be distinct positive int64 values")
    if type(free_pages) is not int or not 0 <= free_pages <= BITMAP_CAPACITY - (2 * table_count + 1):
        raise ValueError("Invalid native catalog free-page count")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _limit(max_record_bytes)
    node_count = snapshot.report["tables"][2]["records"]
    if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
        raise ValueError("Node count must fit the native cycle workspace")
    with closing(snapshot.records()):
        pass
    path = os.path.join(directory_path, database_name)
    create_native_catalog(
        runtime, directory_path=directory_path, database_name=database_name,
        temporary_name=bootstrap_temporary_name, journal_name=bootstrap_journal_name,
        identity=identity, transaction=bootstrap_transaction, free_pages=free_pages,
        cache_capacity=cache_capacity, **options,
    )
    with RecoveredNativeCatalog(
        runtime, path, cache_capacity, identity, directory_path=directory_path,
        database_name=database_name, journal_name=bootstrap_journal_name,
    ) as view, NativeCatalogJournal(runtime, os.path.join(directory_path, import_temporary_name)) as journal:
        count = import_catalog_snapshot(
            runtime, snapshot, view.cache, journal.handle, import_transaction, capacity,
            directory_path=directory_path, database_name=database_name,
            temporary_name=import_temporary_name, journal_name=import_journal_name,
            max_record_bytes=max_record_bytes,
        )
    with RecoveredNativeCatalog(
        runtime, path, cache_capacity, identity, directory_path=directory_path,
        database_name=database_name, journal_name=import_journal_name,
    ) as view:
        verified = verify_native_catalog(
            runtime, snapshot, view.cache, capacity, max_record_bytes=max_record_bytes,
        )
    if count != verified:
        raise ValueError("Native catalog imported and verified record counts differ")
    return count


def _validate_import_attempts(directory_path, database_name, recovery_journal_name, attempts, *,
                              extra_names=(), extra_transactions=()):
    from .migration import BITMAP_CAPACITY

    if not isinstance(attempts, (list, tuple)) or not attempts:
        raise ValueError("At least one native import attempt is required")
    names = [database_name, recovery_journal_name, *extra_names]
    transactions = list(extra_transactions)
    for index, attempt in enumerate(attempts):
        if not isinstance(attempt, dict) or set(attempt) != {
            "temporary_name", "journal_name", "transaction", "growth"
        }:
            raise ValueError("Invalid native import attempt")
        names.extend((attempt["temporary_name"], attempt["journal_name"]))
        transactions.append(attempt["transaction"])
        growth = attempt["growth"]
        if index == len(attempts) - 1:
            if growth is not None:
                raise ValueError("Final native import attempt cannot request growth")
        else:
            if not isinstance(growth, dict) or set(growth) != {
                "temporary_name", "journal_name", "transaction", "pages"
            }:
                raise ValueError("Invalid native import growth")
            names.extend((growth["temporary_name"], growth["journal_name"]))
            transactions.append(growth["transaction"])
            if type(growth["pages"]) is not int or not 1 <= growth["pages"] <= BITMAP_CAPACITY:
                raise ValueError("Invalid native catalog growth")
    _catalog_names(directory_path, names)
    if (any(type(value) is not int or not 1 <= value < 2**63 for value in transactions) or
            len(set(transactions)) != len(transactions)):
        raise ValueError("Transactions must be distinct positive int64 values")


def import_snapshot_with_growth(runtime, snapshot, *, directory_path, database_name,
                                recovery_journal_name, identity, attempts, capacity,
                                cache_capacity=1, max_record_bytes=None):
    """Import into an empty recovered private catalog, retrying after staged capacity failures.

    Every attempt has distinct import names and transaction; all but the last
    also supply a distinct growth journal, transaction and positive page count.
    Files from failed attempts are deliberately retained for inspection.
    Returns the verified record count and the successful import journal name.
    """
    table_count = _snapshot_table_count(snapshot)
    options = {"table_count": table_count} if table_count != 9 else {}
    _validate_import_attempts(directory_path, database_name, recovery_journal_name, attempts)
    _cache_arguments(1, cache_capacity, identity)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _limit(max_record_bytes)
    node_count = snapshot.report["tables"][2]["records"]
    if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
        raise ValueError("Node count must fit the native cycle workspace")
    with closing(snapshot.records()):
        pass
    path = os.path.join(directory_path, database_name)
    recovery_name = recovery_journal_name
    for attempt in attempts:
        with RecoveredNativeCatalog(
            runtime, path, cache_capacity, identity, directory_path=directory_path,
            database_name=database_name, journal_name=recovery_name,
        ) as view:
            try:
                with NativeCatalogJournal(runtime, os.path.join(directory_path, attempt["temporary_name"])) as journal:
                    count = import_catalog_snapshot(
                        runtime, snapshot, view.cache, journal.handle, attempt["transaction"], capacity,
                        directory_path=directory_path, database_name=database_name,
                        temporary_name=attempt["temporary_name"], journal_name=attempt["journal_name"],
                        max_record_bytes=max_record_bytes,
                    )
            except NativeCatalogCapacityError:
                growth = attempt["growth"]
                if growth is None:
                    raise
                with NativeCatalogJournal(runtime, os.path.join(directory_path, growth["temporary_name"])) as journal:
                    _grow_native_catalog(
                        runtime, view.cache, journal.handle, growth["transaction"], growth["pages"], 0, True,
                        directory_path=directory_path, database_name=database_name,
                        temporary_name=growth["temporary_name"], journal_name=growth["journal_name"], **options,
                    )
                recovery_name = growth["journal_name"]
                continue
        with RecoveredNativeCatalog(
            runtime, path, cache_capacity, identity, directory_path=directory_path,
            database_name=database_name, journal_name=attempt["journal_name"],
        ) as view:
            verified = verify_native_catalog(
                runtime, snapshot, view.cache, capacity, max_record_bytes=max_record_bytes,
            )
        if count != verified:
            raise ValueError("Native catalog imported and verified record counts differ")
        return count, attempt["journal_name"]


def _require_posix_publication():
    if os.name == "nt" or os.link not in os.supports_dir_fd or os.unlink not in os.supports_dir_fd:
        raise NotImplementedError("Native catalog publication requires POSIX directory operations")


def plan_native_migration(snapshot, *, directory_path, destination_name, identity,
                          first_transaction, capacity=None, growth_steps=4,
                          cache_capacity=1, max_record_bytes=None):
    """Propose bounded migration names and page budgets without touching files.

    The import stages every written page in one write set. When `capacity` is
    omitted it therefore scales with the estimated page count.
    """
    from .migration import BITMAP_CAPACITY

    table_count = _snapshot_table_count(snapshot)
    _catalog_names(directory_path, (destination_name,))
    if len(destination_name.encode("utf-8")) > 160:
        raise ValueError("Native catalog destination name is too long for generated names")
    _cache_arguments(1, cache_capacity, identity)
    if type(first_transaction) is not int or not 1 <= first_transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    if capacity is not None and (type(capacity) is not int or not 1 <= capacity < 2**63):
        raise ValueError("Write-set capacity must be a positive int64")
    if type(growth_steps) is not int or not 0 <= growth_steps <= 32:
        raise ValueError("Growth steps must be an integer between 0 and 32")
    _limit(max_record_bytes)
    with closing(snapshot.records()):
        pass
    minimum_pages = snapshot.report["minimum_pages"]
    base_pages = 3 + 2 * table_count
    if type(minimum_pages) is not int or not base_pages <= minimum_pages <= BITMAP_CAPACITY + 2:
        raise ValueError("Invalid native catalog minimum page count")
    if capacity is None:
        capacity = max(16, min(4 * minimum_pages, BITMAP_CAPACITY + 2))
    node_count = snapshot.report["tables"][2]["records"]
    if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
        raise ValueError("Node count must fit the native cycle workspace")
    initial_free = minimum_pages - base_pages
    remaining = BITMAP_CAPACITY - (1 + 2 * table_count) - initial_free
    increments = []
    increment = max(1, initial_free)
    for _ in range(growth_steps):
        if not remaining:
            break
        pages = min(increment, remaining)
        increments.append(pages)
        remaining -= pages
        increment *= 2
    private = f".{destination_name}.private"
    bootstrap_temp = f".{destination_name}.bootstrap.tmp"
    bootstrap_journal = f".{destination_name}.bootstrap.journal"
    transaction = first_transaction + 1
    attempts = []
    for index in range(len(increments) + 1):
        name = f".{destination_name}.import-{index + 1}"
        attempt = {"temporary_name": f"{name}.tmp", "journal_name": f"{name}.journal",
                   "transaction": transaction, "growth": None}
        transaction += 1
        if index < len(increments):
            name = f".{destination_name}.growth-{index + 1}"
            attempt["growth"] = {"temporary_name": f"{name}.tmp", "journal_name": f"{name}.journal",
                                 "transaction": transaction, "pages": increments[index]}
            transaction += 1
        attempts.append(attempt)
    _validate_import_attempts(
        directory_path, private, bootstrap_journal, attempts,
        extra_names=(destination_name, bootstrap_temp), extra_transactions=(first_transaction,),
    )
    return {
        "format": "gubid-native-migration-plan", "version": 1,
        "minimum_pages": minimum_pages, "minimum_is_guaranteed_sufficient": False,
        "options": {
            "directory_path": directory_path, "private_name": private,
            "destination_name": destination_name, "bootstrap_temporary_name": bootstrap_temp,
            "bootstrap_journal_name": bootstrap_journal, "bootstrap_transaction": first_transaction,
            "identity": identity, "free_pages": initial_free, "attempts": attempts,
            "capacity": capacity, "cache_capacity": cache_capacity, "max_record_bytes": max_record_bytes,
        },
    }


def publish_verified_native_catalog(runtime, snapshot, *, directory_path, private_name,
                                    destination_name, journal_name, identity, capacity,
                                    cache_capacity=1, max_record_bytes=None):
    """Verify a recovered locked private catalog and publish it without replacement.

    Requires a trusted POSIX directory supporting hard links and directory
    sync. After an error the destination may exist, and either or both names
    may remain; inspect them before retrying. This is not a durability proof.
    """
    _snapshot_table_count(snapshot)
    _catalog_names(directory_path, (private_name, destination_name, journal_name))
    _cache_arguments(1, cache_capacity, identity)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _limit(max_record_bytes)
    with closing(snapshot.records()):
        pass
    _require_posix_publication()
    directory = os.open(directory_path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        if not stat.S_ISDIR(os.fstat(directory).st_mode):
            raise ValueError("Native catalog publication requires a directory")
        os.fsync(directory)
        path = os.path.join(directory_path, private_name)
        with RecoveredNativeCatalog(
            runtime, path, cache_capacity, identity, directory_path=directory_path,
            database_name=private_name, journal_name=journal_name,
        ) as view:
            count = verify_native_catalog(
                runtime, snapshot, view.cache, capacity, max_record_bytes=max_record_bytes,
            )
            source = os.stat(private_name, dir_fd=directory, follow_symlinks=False)
            if not stat.S_ISREG(source.st_mode):
                raise ValueError("Native catalog source must be a regular file")
            os.link(private_name, destination_name, src_dir_fd=directory, dst_dir_fd=directory,
                    follow_symlinks=False)
            os.fsync(directory)
            os.unlink(private_name, dir_fd=directory)
            os.fsync(directory)
            return count
    finally:
        os.close(directory)


def migrate_snapshot_to_native(runtime, snapshot, *, directory_path, private_name,
                               destination_name, bootstrap_temporary_name, bootstrap_journal_name,
                               bootstrap_transaction, identity, free_pages, attempts, capacity,
                               cache_capacity=1, max_record_bytes=None):
    """Create, import, verify and no-replace publish a native catalog on POSIX.

    The snapshot must remain pinned, the directory trusted, and the explicit
    names and bounded retry plan reserved for this operation. Errors may
    leave private files or a published destination; inspect before retrying.
    """
    from .migration import BITMAP_CAPACITY

    table_count = _snapshot_table_count(snapshot)
    options = {"table_count": table_count} if table_count != 9 else {}
    _validate_import_attempts(
        directory_path, private_name, bootstrap_journal_name, attempts,
        extra_names=(destination_name, bootstrap_temporary_name),
        extra_transactions=(bootstrap_transaction,),
    )
    _cache_arguments(1, cache_capacity, identity)
    if type(free_pages) is not int or not 0 <= free_pages <= BITMAP_CAPACITY - (2 * table_count + 1):
        raise ValueError("Invalid native catalog free-page count")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _limit(max_record_bytes)
    node_count = snapshot.report["tables"][2]["records"]
    if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
        raise ValueError("Node count must fit the native cycle workspace")
    with closing(snapshot.records()):
        pass
    _require_posix_publication()
    directory = os.open(directory_path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        if not stat.S_ISDIR(os.fstat(directory).st_mode):
            raise ValueError("Native catalog publication requires a directory")
        os.fsync(directory)
    finally:
        os.close(directory)
    create_native_catalog(
        runtime, directory_path=directory_path, database_name=private_name,
        temporary_name=bootstrap_temporary_name, journal_name=bootstrap_journal_name,
        identity=identity, transaction=bootstrap_transaction, free_pages=free_pages,
        cache_capacity=cache_capacity, **options,
    )
    count, journal_name = import_snapshot_with_growth(
        runtime, snapshot, directory_path=directory_path, database_name=private_name,
        recovery_journal_name=bootstrap_journal_name, identity=identity, attempts=attempts,
        capacity=capacity, cache_capacity=cache_capacity, max_record_bytes=max_record_bytes,
    )
    published = publish_verified_native_catalog(
        runtime, snapshot, directory_path=directory_path, private_name=private_name,
        destination_name=destination_name, journal_name=journal_name, identity=identity,
        capacity=capacity, cache_capacity=cache_capacity, max_record_bytes=max_record_bytes,
    )
    if count != published:
        raise ValueError("Native catalog imported and published record counts differ")
    return count


def export_native_catalog_sqlite(call, cache, capacity, path, *, max_record_bytes=None,
                                 max_catalog_records=None, max_catalog_bytes=None, table_count=9, trusted=False):
    """Export a stable recovered native catalog to a new SQLite file.

    The caller must exclusively lock the recovered database and keep its cache
    and contents unchanged throughout both passes. The destination directory
    must be trusted and support no-replace hard-link publication. trusted
    exports committed pages without validating the whole graph.
    """
    from .catalog_interchange import write_catalog_sqlite

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    options = {"table_count": table_count} if table_count != 9 else {}
    _limit(max_record_bytes)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    node_count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
    if max_catalog_records is not None and node_count > max_catalog_records:
        raise ValueError("Native catalog record count exceeds limit")
    with NativeCatalogWorkspace(call, cache, node_count, **options) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        records = iter_native_catalog(
            call, write_set, work.directory, work.roots, work.root, work.leaf,
            work.overflow, work.ownership, work.bitmap, work.cycle_workspace,
            max_record_bytes=max_record_bytes, max_records=max_catalog_records,
            max_total_record_bytes=max_catalog_bytes, read_buffer=getattr(call, "read_buffer", None),
            trusted=trusted, **options,
        )
        with closing(records):
            write_catalog_sqlite(records, path, **options)


def stage_new_native_catalog(call, records, cache, capacity, directory, roots, root,
                             leaf, overflow, ownership, left, right, scratch, bitmap,
                             page, indexes, images, cycle_workspace, *, max_record_bytes=None,
                             write_buffer=None, table_count=9):
    """Create and stage a private write set, releasing it on any failure.

    On success return (write_set, record_count); the caller owns the set and
    must commit or release it. The caller retains the cache and all other
    handles and must maintain the exclusive lock and a stable view.
    """
    _limit(max_record_bytes)
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    write_set = _invoke(call, 18, 1, cache, capacity)
    try:
        count = stage_native_catalog(
            call, records, write_set, directory, roots, root, leaf, overflow,
            ownership, left, right, scratch, bitmap, page, indexes, images,
            cycle_workspace, max_record_bytes=max_record_bytes, write_buffer=write_buffer, table_count=table_count,
        )
    except BaseException:
        _invoke(call, 18, 2, write_set)
        raise
    return write_set, count


def _catalog_key(table, key, *, table_count=9):
    if (type(table_count) is not int or table_count not in (9, 10) or
            type(table) is not int or not 1 <= table <= table_count or type(key) is not int or
            not 1 <= key < 2**63):
        raise ValueError("Invalid native catalog table or key")
    if table == 9 and key not in (1, 2):
        raise ValueError("Invalid special edge key")
    if table == 3:
        return key
    if table == 8:
        return -key
    if table == 9:
        return -(2**63) if key == 1 else 0
    return None


def _stage_catalog_put(call, table, key, data, common, work, left, right, scratch, bitmap,
                       page, indexes, images, write_buffer, *, table_count=9):
    edge = _catalog_key(table, key, table_count=table_count)
    if table == 2:
        from .catalog_interchange import decode_catalog_record
        decode_catalog_record(table, key, data, table_count=table_count)
    with ExitStack() as stack:
        source = _invoke(call, 6, 10, len(data))
        stack.callback(_invoke, call, 6, 17, source)
        envelope = _invoke(call, 6, 10, 32 + len(data) if len(data) <= 4008 else 32)
        stack.callback(_invoke, call, 6, 17, envelope)
        if write_buffer is None:
            for index, value in enumerate(data):
                _invoke(call, 6, 13, source, index, value)
        else:
            write_buffer(source, data)
        tail = (*work, left, right, scratch, envelope, bitmap, page, indexes, images)
        if edge is None:
            result = _invoke(call, 51, 1, *common, table, key, source, *tail)
        else:
            result = _invoke(call, 51, 2, *common, edge, source, *tail)
        if result == -1:
            raise NativeCatalogCapacityError("Native catalog has insufficient free pages")
        if result < -1:
            raise ValueError("Invalid native catalog staging result")


def _validate_catalog_semantics(records, profile, *, table_count=9, multi_bitmap=False):
    import sqlite3
    from .catalog_interchange import _load_records
    from .compiler import _Compiler

    with closing(records), closing(sqlite3.connect(":memory:")) as connection:
        _load_records(connection, records, multi_bitmap=multi_bitmap, **_layout_options(table_count))
        compiler = _Compiler(connection, profile)
        compiler.compile() if profile == "executable" else compiler.compile_library()


def validate_native_catalog_semantics(call, cache, capacity, *, profile, node_count=None,
                                      max_record_bytes=None, max_catalog_records=None, max_catalog_bytes=None,
                                      table_count=9):
    """Check a locked native catalog with the current compiler through in-memory SQLite.

    The caller must keep the exclusive lock and view stable throughout. An
    omitted node count is derived from the original catalog, which is then
    validated before records are read. This materializes the catalog and
    compiler state and does not check linking.
    """
    if profile not in ("executable", "library"):
        raise ValueError("Semantic profile must be executable or library")
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if node_count is None:
        node_count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
        if max_catalog_records is not None and node_count > max_catalog_records:
            raise ValueError("Native catalog record count exceeds limit")
    with NativeCatalogWorkspace(call, cache, node_count, **options) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        records = iter_native_catalog(
            call, write_set, work.directory, work.roots, work.root, work.leaf,
            work.overflow, work.ownership, work.bitmap, work.cycle_workspace,
            max_record_bytes=max_record_bytes, max_records=max_catalog_records,
            max_total_record_bytes=max_catalog_bytes,
            read_buffer=getattr(call, "read_buffer", None), **options,
        )
        _validate_catalog_semantics(records, profile, **options)


@contextmanager
def _native_staging_connection(call, cache, capacity, *, max_record_bytes=None, max_catalog_records=None,
                               max_catalog_bytes=None, table_count=9, trusted=False):
    import sqlite3
    from .catalog_interchange import _load_records

    options = _layout_options(table_count)
    _limit(max_record_bytes)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
    if max_catalog_records is not None and count > max_catalog_records:
        raise ValueError("Native catalog record count exceeds limit")
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("PRAGMA temp_store=MEMORY")
        with NativeCatalogWorkspace(call, cache, count, **options) as work, ExitStack() as stack:
            write_set = _invoke(call, 18, 1, cache, capacity)
            stack.callback(_invoke, call, 18, 2, write_set)
            records = iter_native_catalog(
                call, write_set, work.directory, work.roots, work.root, work.leaf,
                work.overflow, work.ownership, work.bitmap, work.cycle_workspace,
                max_record_bytes=max_record_bytes, max_records=max_catalog_records,
                max_total_record_bytes=max_catalog_bytes,
                read_buffer=getattr(call, "read_buffer", None), trusted=trusted, **options,
            )
            with closing(records):
                _load_records(connection, records, **options)
        yield connection


def compile_native_executable(call, cache, capacity, *, include_signatures=False,
                              max_record_bytes=None, max_catalog_records=None, max_catalog_bytes=None, table_count=9):
    """Compile a stable locked native view through an in-memory SQLite staging copy."""
    from .compiler import _compile_executable_connection

    with _native_staging_connection(call, cache, capacity, max_record_bytes=max_record_bytes,
                                    max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes,
                                    table_count=table_count) as connection:
        return _compile_executable_connection(connection, include_signatures=include_signatures)


def compile_native_library(call, cache, capacity, *, bundle_version=None, include_signatures=False,
                           include_dependencies=False, max_record_bytes=None, max_catalog_records=None,
                           max_catalog_bytes=None, table_count=9):
    """Compile a stable locked native library view through an in-memory staging copy."""
    from .compiler import _compile_library_connection

    with _native_staging_connection(call, cache, capacity, max_record_bytes=max_record_bytes,
                                    max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes,
                                    table_count=table_count) as connection:
        return _compile_library_connection(connection, bundle_version=bundle_version,
                                           include_signatures=include_signatures,
                                           include_dependencies=include_dependencies)


def inspect_native_function(call, cache, capacity, node_id, *, max_nodes=None, max_edges=None,
                            max_record_bytes=None, max_catalog_records=None, max_catalog_bytes=None, table_count=9):
    """Inspect a stable locked native function through an in-memory staging copy."""
    from .helper import _inspect_function_connection, _validate_function_inspection

    _validate_function_inspection(node_id, max_nodes, max_edges)
    with _native_staging_connection(call, cache, capacity, max_record_bytes=max_record_bytes,
                                    max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes,
                                    table_count=table_count) as connection:
        return _inspect_function_connection(connection, node_id, max_nodes=max_nodes, max_edges=max_edges)


def inspect_native_intention_graph(call, cache, capacity, node_id, libraries=(), *,
                                   max_nodes=None, max_edges=None, max_record_bytes=None,
                                   max_catalog_records=None, max_catalog_bytes=None, table_count=9):
    """Describe intentions from a stable locked native view and supplied library metadata."""
    from .helper import _integer
    from .intention import _describe_node_connection, _resolve_dependencies, _validate_intention_limits

    _integer(node_id, "Node ID", 1)
    _validate_intention_limits(max_nodes, max_edges)
    with _native_staging_connection(call, cache, capacity, max_record_bytes=max_record_bytes,
                                    max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes,
                                    table_count=table_count) as connection:
        result = _describe_node_connection(connection, node_id, max_nodes=max_nodes, max_edges=max_edges)
    return _resolve_dependencies(result, libraries)


def apply_native_catalog_edits(runtime, edits, cache, journal, transaction, capacity, node_count, *,
                               directory_path, database_name, temporary_name, journal_name,
                               max_record_bytes=None, semantic_profile=None, table_count=9, trusted=False):
    """Validate and journal physical catalog edits in a bounded write set.

    Each edit is a dict with op, table, key and, for put, data bytes. The
    caller owns the locked database, stable cache, private journal and input
    iterator. Node count must be the exact final node count. Discard all
    partial results on failure; after any error close, reopen and recover.
    trusted skips the whole-graph validation before journaling.
    """
    _limit(max_record_bytes)
    _layout_options(table_count)
    if semantic_profile not in (None, "executable", "library"):
        raise ValueError("Semantic profile must be executable, library or None")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _texts((directory_path, database_name, temporary_name, journal_name))
    return _execute_native_catalog_edits(
        runtime, edits, cache, capacity, node_count, max_record_bytes=max_record_bytes,
        semantic_profile=semantic_profile, table_count=table_count, trusted=trusted,
        commit=(journal, transaction, directory_path, database_name, temporary_name, journal_name))


def _execute_native_catalog_edits(runtime, edits, cache, capacity, node_count, *, max_record_bytes,
                                  semantic_profile, table_count, commit, trusted=False):
    """Stage on a stable locked view; publish only when commit arguments are supplied."""
    options = _layout_options(table_count)
    with NativeCatalogWorkspace(runtime, cache, node_count, **options) as work, ExitStack() as stack:
        write_set = _invoke(runtime, 18, 1, cache, capacity)
        stack.callback(_invoke, runtime, 18, 2, write_set)
        common = (write_set, work.directory, work.roots)
        buffers = (work.root, work.leaf, work.overflow, work.ownership)
        summary = {"puts": 0, "deleted": 0, "missing": 0, "staged_pages": 0}
        for edit in edits:
            if not isinstance(edit, dict) or edit.get("op") not in ("put", "delete"):
                raise ValueError("Invalid native catalog edit")
            expected = {"op", "table", "key", "data"} if edit["op"] == "put" else {"op", "table", "key"}
            if set(edit) != expected:
                raise ValueError("Invalid native catalog edit fields")
            table, key = edit["table"], edit["key"]
            edge = _catalog_key(table, key, **options)
            if edit["op"] == "put":
                data = edit["data"]
                if not isinstance(data, bytes):
                    raise ValueError("Native catalog record must be bytes")
                if max_record_bytes is not None and len(data) > max_record_bytes:
                    raise ValueError("Native catalog record exceeds size limit")
                _stage_catalog_put(
                    runtime, table, key, data, common, buffers, work.left, work.right,
                    work.scratch, work.bitmap, work.page, work.indexes, work.images,
                    runtime.write_buffer, **options,
                )
                summary["puts"] += 1
            else:
                if edge is None:
                    deleted = _invoke(runtime, 51, 3, *common, table, key, *buffers, work.bitmap)
                else:
                    deleted = _invoke(runtime, 51, 4, *common, edge, *buffers, work.bitmap)
                if deleted not in (0, 1):
                    raise ValueError("Invalid native catalog deletion result")
                summary["deleted" if deleted else "missing"] += 1
        staged = _invoke(runtime, 18, 3, write_set)
        if not 0 <= staged <= (2**63 - 1) // 4096:
            raise ValueError("Invalid native catalog staged-page count")
        summary["staged_pages"] = staged
        if semantic_profile is not None:
            records = iter_native_catalog(
                runtime, write_set, work.directory, work.roots, work.root, work.leaf,
                work.overflow, work.ownership, work.bitmap, work.cycle_workspace,
                max_record_bytes=max_record_bytes, read_buffer=getattr(runtime, "read_buffer", None),
                trusted=trusted, **options,
            )
            _validate_catalog_semantics(records, semantic_profile, **options)
        if semantic_profile is None and not trusted and (not staged or commit is None):
            if _invoke(runtime, 57 if table_count == 10 else 49, 1, *common, *buffers,
                       work.bitmap, work.cycle_workspace) < 0:
                raise ValueError("Invalid native catalog record count")
        if not staged or commit is None:
            return summary
        journal, transaction, directory_path, database_name, temporary_name, journal_name = commit
        indexes = _invoke(runtime, 6, 10, staged * 8)
        stack.callback(_invoke, runtime, 6, 17, indexes)
        images = _invoke(runtime, 6, 10, staged * 4096)
        stack.callback(_invoke, runtime, 6, 17, images)
        committed = runtime.commit_catalog(
            write_set, journal, transaction, work.scratch, indexes, images, *common[1:], *buffers,
            work.bitmap, work.cycle_workspace, directory_path=directory_path,
            database_name=database_name, temporary_name=temporary_name, journal_name=journal_name,
            validate_graph=not trusted, **options,
        )
        if committed != staged:
            raise ValueError("Native catalog committed-page count does not match staged pages")
        return summary


def _encode_structured_native_edits(edits, *, max_edits=None, table_count=9):
    from .migration import encode_catalog_key, encode_catalog_row

    options = _layout_options(table_count)
    if max_edits is not None and (type(max_edits) is not int or max_edits < 0):
        raise ValueError("Maximum edits must be a nonnegative integer")
    for index, edit in enumerate(edits):
        if max_edits is not None and index >= max_edits:
            raise ValueError("Native catalog edit count exceeds limit")
        if not isinstance(edit, dict) or edit.get("op") not in ("put", "delete"):
            raise ValueError("Invalid structured native catalog edit")
        if edit["op"] == "put" and set(edit) == {"op", "table", "row"}:
            table, key, data = encode_catalog_row(edit["table"], edit["row"], **options)
            yield {"op": "put", "table": table, "key": key, "data": data}
        elif edit["op"] == "delete" and set(edit) == {"op", "table", "key"}:
            table, key = encode_catalog_key(edit["table"], edit["key"], **options)
            yield {"op": "delete", "table": table, "key": key}
        else:
            raise ValueError("Invalid structured native catalog edit fields")


def _native_edit_node_counts(runtime, cache, capacity, records, *, table_count=9):
    targets = {record["key"] for record in records if record["table"] == 2}
    original, found = _count_native_catalog_nodes(runtime, cache, capacity, targets, **_layout_options(table_count))
    final = original
    for record in records:
        if record["table"] != 2:
            continue
        key = record["key"]
        if record["op"] == "put" and key not in found:
            found.add(key)
            final += 1
        elif record["op"] == "delete" and key in found:
            found.remove(key)
            final -= 1
    return original, final


def apply_structured_native_catalog_edits(runtime, edits, cache, journal, transaction, capacity,
                                          node_count=None, *, directory_path, database_name,
                                          temporary_name, journal_name, max_record_bytes=None,
                                          max_edits=None, semantic_profile=None, table_count=9):
    """Encode structured row puts and logical-key deletes, then validate and journal them.

    Without node_count, materialize the edits, validate the original graph and
    derive the exact final node count before staging. The caller must keep
    the locked view stable throughout both passes.
    """
    options = _layout_options(table_count)
    if semantic_profile not in (None, "executable", "library"):
        raise ValueError("Semantic profile must be executable, library or None")
    if max_edits is not None and (type(max_edits) is not int or max_edits < 0):
        raise ValueError("Maximum edits must be a nonnegative integer")
    records = _encode_structured_native_edits(edits, max_edits=max_edits, **options)
    if node_count is None:
        records = list(records)
        _, node_count = _native_edit_node_counts(runtime, cache, capacity, records, **options)
    return apply_native_catalog_edits(
        runtime, records, cache, journal, transaction, capacity, node_count,
        directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, max_record_bytes=max_record_bytes,
        semantic_profile=semantic_profile, **options,
    )


def preview_structured_native_catalog_edits(runtime, edits, cache, capacity, *, max_record_bytes=None,
                                            max_edits=None, semantic_profile=None, table_count=9):
    """Stage and validate structured edits without publishing them.

    The caller must keep the recovered view exclusively locked and stable.
    Staging can fail on capacity; success does not guarantee a later commit.
    On failure discard the view and recover the exact prior journal before reuse.
    """
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if semantic_profile not in (None, "executable", "library"):
        raise ValueError("Semantic profile must be executable, library or None")
    if max_edits is not None and (type(max_edits) is not int or max_edits < 0):
        raise ValueError("Maximum edits must be a nonnegative integer")
    records = list(_encode_structured_native_edits(edits, max_edits=max_edits, **options))
    original, final = _native_edit_node_counts(runtime, cache, capacity, records, **options)
    summary = _execute_native_catalog_edits(
        runtime, records, cache, capacity, final, max_record_bytes=max_record_bytes,
        semantic_profile=semantic_profile, table_count=table_count, commit=None)
    return {"original_nodes": original, "final_nodes": final, **summary}


def _graph_touch_limit(max_touched_rows):
    if max_touched_rows is not None and (
        type(max_touched_rows) is not int or not 0 <= max_touched_rows < 2**63
    ):
        raise ValueError("Maximum touched rows must be a nonnegative signed 64-bit integer")


def _catalog_record_limit(max_records):
    if max_records is not None and (
        type(max_records) is not int or not 0 <= max_records < 2**63
    ):
        raise ValueError("Maximum catalog records must be a nonnegative signed 64-bit integer")


def _track_native_graph_changes(connection, max_touched_rows=None):
    """Capture each touched row's original value in the private SQLite staging view."""
    from .interchange import TABLES

    _graph_touch_limit(max_touched_rows)
    if max_touched_rows is not None:
        connection.execute("CREATE TEMP TABLE _gubid_touch_budget AS SELECT 0 AS count")
    for table, columns in TABLES.items():
        key = columns[0]
        touched = f"_gubid_touched_{table}"
        original = f"_gubid_original_{table}"
        fields = ", ".join(columns)
        old_fields = ", ".join(f"OLD.{column}" for column in columns)
        connection.execute(f"CREATE TEMP TABLE {touched} (key INTEGER PRIMARY KEY, existed INTEGER NOT NULL)")
        connection.execute(f"CREATE TEMP TABLE {original} AS SELECT {fields} FROM main.{table} WHERE 0")
        connection.execute(f"CREATE UNIQUE INDEX temp.{original}_key ON {original} ({key})")

        def reserve(row):
            if max_touched_rows is None:
                return ""
            absent = f"NOT EXISTS (SELECT 1 FROM {touched} WHERE key = {row}.{key})"
            return (
                f"SELECT CASE WHEN {absent} AND (SELECT count FROM _gubid_touch_budget) >= {max_touched_rows} "
                "THEN RAISE(ABORT, 'Native graph touched-row count exceeds limit') END; "
                f"UPDATE _gubid_touch_budget SET count = count + 1 WHERE {absent}; "
            )

        capture = (
            reserve("OLD") +
            f"INSERT INTO {original} ({fields}) SELECT {old_fields} "
            f"WHERE NOT EXISTS (SELECT 1 FROM {touched} WHERE key = OLD.{key}); "
            f"INSERT INTO {touched} SELECT OLD.{key}, 1 "
            f"WHERE NOT EXISTS (SELECT 1 FROM {touched} WHERE key = OLD.{key}); "
        )
        inserted = (
            reserve("NEW") +
            f"INSERT INTO {touched} SELECT NEW.{key}, 0 "
            f"WHERE NOT EXISTS (SELECT 1 FROM {touched} WHERE key = NEW.{key}); "
        )
        for event, body in (("INSERT", inserted), ("DELETE", capture), ("UPDATE", capture + inserted)):
            connection.execute(
                f"CREATE TEMP TRIGGER _gubid_track_{table}_{event.lower()} "
                f"AFTER {event} ON main.{table} BEGIN {body} END")


def _tracked_native_graph_edits(connection, max_changes, *, table_count=9):
    """Encode only touched SQLite rows and return deterministic physical edits."""
    from .interchange import TABLES
    from .migration import encode_catalog_row

    deletes, puts = [], []
    for table, columns in TABLES.items():
        key = columns[0]
        touched = f"_gubid_touched_{table}"
        original = f"_gubid_original_{table}"
        old_fields = ", ".join(f"old.{column}" for column in columns)
        new_fields = ", ".join(f"new.{column}" for column in columns)
        query = (f"SELECT touched.key, touched.existed, {old_fields}, {new_fields} "
                 f"FROM temp.{touched} AS touched "
                 f"LEFT JOIN temp.{original} AS old ON old.{key} = touched.key "
                 f"LEFT JOIN main.{table} AS new ON new.{key} = touched.key")
        size = len(columns)
        for row in connection.execute(query):
            _, existed = row[:2]
            old_values, new_values = row[2:2 + size], row[2 + size:]
            if existed and old_values[0] is None:
                raise ValueError("Missing original tracked graph row")
            before = (encode_catalog_row(table, dict(zip(columns, old_values)), table_count=table_count)
                      if existed else None)
            after = (encode_catalog_row(table, dict(zip(columns, new_values)), table_count=table_count)
                     if new_values[0] is not None else None)
            if before == after:
                continue
            if before is not None and (after is None or before[:2] != after[:2]):
                deletes.append({"op": "delete", "table": before[0], "key": before[1]})
            if after is not None:
                puts.append({"op": "put", "table": after[0], "key": after[1], "data": after[2]})
            if max_changes is not None and len(deletes) + len(puts) > max_changes:
                raise ValueError("Native graph change count exceeds limit")
    deletes.sort(key=lambda record: (record["table"], record["key"]))
    puts.sort(key=lambda record: (record["table"], record["key"]))
    return deletes + puts


def _prepare_native_graph_batch(runtime, document, cache, capacity, *, max_record_bytes=None,
                                max_changes=None, max_touched_rows=None, max_catalog_records=None,
                                max_catalog_bytes=None, table_count=9, trusted=False):
    import sqlite3
    from .helper import _apply_batch_connection
    from .migration import _preflight

    options = _layout_options(table_count)
    with _native_staging_connection(runtime, cache, capacity, max_record_bytes=max_record_bytes,
                                    max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes,
                                    trusted=trusted, **options) as connection:
        original_nodes = connection.execute("SELECT COUNT(*) FROM raw_nodes").fetchone()[0]
        _track_native_graph_changes(connection, max_touched_rows=max_touched_rows)
        try:
            graph_result = _apply_batch_connection(connection, document)
        except sqlite3.IntegrityError as error:
            if str(error) == "Native graph touched-row count exceeds limit":
                raise ValueError(str(error)) from error
            raise
        report = _preflight(connection, **options)
        if report["issues"]:
            raise ValueError("; ".join(report["issues"]))
        edits = _tracked_native_graph_edits(connection, max_changes, table_count=table_count)
        node_count = connection.execute("SELECT COUNT(*) FROM raw_nodes").fetchone()[0]

    profile = document.get("profile", "draft") if document.get("semantic", False) else None
    return graph_result, edits, node_count, original_nodes, profile


def preview_native_graph_batch(runtime, document, cache, capacity, *, max_record_bytes=None,
                               max_changes=None, max_operations=None, max_touched_rows=None,
                               max_catalog_records=None, max_catalog_bytes=None, stage_native=False, table_count=9):
    """Preview graph edits in SQLite; the caller must keep the recovered view exclusively locked.

    Optional native staging validates the resulting private write set but does
    not publish it or establish that a later native commit will succeed.
    """
    from .helper import _validate_batch_document

    _validate_batch_document(document, max_operations=max_operations)
    _graph_touch_limit(max_touched_rows)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if max_changes is not None and (type(max_changes) is not int or not 0 <= max_changes < 2**63):
        raise ValueError("Maximum changes must be a nonnegative signed 64-bit integer")
    if type(stage_native) is not bool:
        raise ValueError("Native staging option must be a boolean")
    graph, edits, node_count, original_nodes, profile = _prepare_native_graph_batch(
        runtime, document, cache, capacity, max_record_bytes=max_record_bytes,
        max_changes=max_changes, max_touched_rows=max_touched_rows,
        max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes, **options)
    if max_record_bytes is not None and any(
        edit["op"] == "put" and len(edit["data"]) > max_record_bytes for edit in edits
    ):
        raise ValueError("Native catalog record exceeds size limit")
    result = {"graph": graph, "changes": len(edits),
              "puts": sum(edit["op"] == "put" for edit in edits),
              "deletes": sum(edit["op"] == "delete" for edit in edits),
              "original_nodes": original_nodes, "final_nodes": node_count}
    if stage_native:
        result["native_staging"] = _execute_native_catalog_edits(
            runtime, edits, cache, capacity, node_count, max_record_bytes=max_record_bytes,
            semantic_profile=profile, table_count=table_count, commit=None)
    return result


def apply_native_graph_batch(runtime, document, cache, journal, transaction, capacity, *,
                             directory_path, database_name, temporary_name, journal_name,
                             max_record_bytes=None, max_changes=None, max_operations=None,
                             max_touched_rows=None, max_catalog_records=None, max_catalog_bytes=None, table_count=9):
    """Apply a graph-helper batch through an in-memory staging copy and one native commit.

    The caller must continuously hold the recovered native catalog's exclusive
    lock and own the private journal. Any failure requires closing and
    recovering before further access; no staged graph edit is committed early.
    """
    from .helper import _validate_batch_document

    _validate_batch_document(document, max_operations=max_operations)
    _graph_touch_limit(max_touched_rows)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    if max_changes is not None and (type(max_changes) is not int or not 0 <= max_changes < 2**63):
        raise ValueError("Maximum changes must be a nonnegative signed 64-bit integer")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _texts((directory_path, database_name, temporary_name, journal_name))

    graph_result, edits, node_count, _, profile = _prepare_native_graph_batch(
        runtime, document, cache, capacity, max_record_bytes=max_record_bytes,
        max_changes=max_changes, max_touched_rows=max_touched_rows,
        max_catalog_records=max_catalog_records, max_catalog_bytes=max_catalog_bytes, **options,
    )
    summary = apply_native_catalog_edits(
        runtime, edits, cache, journal, transaction, capacity, node_count,
        directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, max_record_bytes=max_record_bytes,
        semantic_profile=profile, **options,
    )
    return {"graph": graph_result, "changes": len(edits), **summary}


def plan_native_graph_growth(*, directory_path, database_name, recovery_journal_name,
                             temporary_name, journal_name, first_transaction, growth_pages):
    """Derive deterministic, distinct names and transactions for bounded graph retries."""
    if not isinstance(growth_pages, (list, tuple)) or not growth_pages:
        raise ValueError("At least one graph growth step is required")
    if type(first_transaction) is not int or first_transaction < 1:
        raise ValueError("Transaction must be a positive int64")
    if not isinstance(temporary_name, str) or not isinstance(journal_name, str):
        raise ValueError("Native catalog paths must be NUL-free text")
    attempts = []
    for index in range(len(growth_pages) + 1):
        suffix = "" if index == 0 else f".retry-{index}"
        growth = None
        if index < len(growth_pages):
            growth = {"temporary_name": f"{temporary_name}.growth-{index + 1}",
                      "journal_name": f"{journal_name}.growth-{index + 1}",
                      "transaction": first_transaction + index * 2 + 1,
                      "pages": growth_pages[index]}
        attempts.append({"temporary_name": temporary_name + suffix, "journal_name": journal_name + suffix,
                         "transaction": first_transaction + index * 2, "growth": growth})
    _validate_import_attempts(directory_path, database_name, recovery_journal_name, attempts)
    return attempts


def _apply_native_edits_with_growth(runtime, prepare, error_type, *, directory_path, database_name,
                                    recovery_journal_name, identity, attempts, capacity, cache_capacity,
                                    max_record_bytes, table_count, trusted=False):
    options = _layout_options(table_count)
    _validate_import_attempts(directory_path, database_name, recovery_journal_name, attempts)
    _cache_arguments(1, cache_capacity, identity)
    _limit(max_record_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _require_posix_publication()

    def check_attempt_paths():
        for attempt in attempts:
            for step in (attempt, attempt["growth"]):
                if step is not None:
                    for name in (step["temporary_name"], step["journal_name"]):
                        if os.path.lexists(os.path.join(directory_path, name)):
                            raise ValueError(f"Native edit attempt path already exists: {name!r}; "
                                             "inspect all planned files and determine the exact recovery journal")

    check_attempt_paths()
    current_journal, phase, growth_steps, growth_pages = recovery_journal_name, "recovery", 0, 0
    try:
        with RecoveredNativeCatalog(
            runtime, os.path.join(directory_path, database_name), cache_capacity, identity,
            directory_path=directory_path, database_name=database_name, journal_name=recovery_journal_name,
        ) as view:
            current_journal, phase = None, "preflight"
            check_attempt_paths()
            current_journal, phase = recovery_journal_name, "prepare"
            extra, edits, final_nodes, original_nodes, profile = prepare(view.cache)
            for attempt in attempts:
                current_journal, phase = attempt["journal_name"], "edit"
                try:
                    with NativeCatalogJournal(runtime, os.path.join(directory_path, attempt["temporary_name"])) as journal:
                        summary = apply_native_catalog_edits(
                            runtime, edits, view.cache, journal.handle, attempt["transaction"], capacity, final_nodes,
                            directory_path=directory_path, database_name=database_name,
                            temporary_name=attempt["temporary_name"], journal_name=current_journal,
                            max_record_bytes=max_record_bytes, semantic_profile=profile, trusted=trusted, **options,
                        )
                except NativeCatalogCapacityError:
                    growth = attempt["growth"]
                    if growth is None:
                        raise
                    current_journal, phase = growth["journal_name"], "growth"
                    with NativeCatalogJournal(runtime, os.path.join(directory_path, growth["temporary_name"])) as journal:
                        grow_native_catalog(
                            runtime, view.cache, journal.handle, growth["transaction"], growth["pages"], original_nodes,
                            directory_path=directory_path, database_name=database_name,
                            temporary_name=growth["temporary_name"], journal_name=current_journal, **options,
                        )
                    growth_steps += 1
                    growth_pages += growth["pages"]
                    continue
                return {**extra, **summary, "growth_steps": growth_steps, "growth_pages": growth_pages,
                        "journal_name": current_journal}
    except Exception as error:
        raise error_type(phase, current_journal, growth_steps, error) from error


def apply_native_graph_batch_with_growth(runtime, document, *, directory_path, database_name,
                                         recovery_journal_name, identity, attempts, capacity,
                                         cache_capacity=1, max_record_bytes=None, max_changes=None,
                                         max_operations=None, max_touched_rows=None, max_catalog_records=None,
                                         max_catalog_bytes=None, table_count=9, trusted=False):
    """Retry a graph batch after free-page exhaustion while retaining the exclusive lock.

    trusted reads committed pages and journals the change without the
    whole-graph validation; the graph rules are still checked on the staged
    graph. Growth is a separate committed transaction, not part of the graph edit.
    Each attempt and growth step must use distinct, initially absent paths and
    transactions, in the same format as import_snapshot_with_growth. The
    directory and input document must remain trusted and stable. On failure,
    discard the view and recover the journal named by
    NativeCatalogGraphRetryError. After process interruption inspect all
    planned journal names before reopening.
    """
    from .helper import _validate_batch_document

    options = _layout_options(table_count)
    _validate_batch_document(document, max_operations=max_operations)
    _graph_touch_limit(max_touched_rows)
    _catalog_record_limit(max_catalog_records)
    _catalog_byte_limit(max_catalog_bytes)
    if max_changes is not None and (type(max_changes) is not int or not 0 <= max_changes < 2**63):
        raise ValueError("Maximum changes must be a nonnegative signed 64-bit integer")

    def prepare(cache):
        graph_result, edits, final_nodes, original_nodes, profile = _prepare_native_graph_batch(
            runtime, document, cache, capacity, max_record_bytes=max_record_bytes, max_changes=max_changes,
            max_touched_rows=max_touched_rows, max_catalog_records=max_catalog_records,
            max_catalog_bytes=max_catalog_bytes, trusted=trusted, **options,
        )
        return {"graph": graph_result, "changes": len(edits)}, edits, final_nodes, original_nodes, profile

    return _apply_native_edits_with_growth(
        runtime, prepare, NativeCatalogGraphRetryError, directory_path=directory_path, database_name=database_name,
        recovery_journal_name=recovery_journal_name, identity=identity, attempts=attempts, capacity=capacity,
        cache_capacity=cache_capacity, max_record_bytes=max_record_bytes, table_count=table_count,
        trusted=trusted,
    )


def apply_structured_native_catalog_edits_with_growth(runtime, edits, *, directory_path, database_name,
                                                      recovery_journal_name, identity, attempts, capacity,
                                                      cache_capacity=1, max_record_bytes=None, max_edits=None,
                                                      semantic_profile=None, table_count=9):
    """Apply structured edits with separately journaled free-page growth under one lock."""
    options = _layout_options(table_count)
    if semantic_profile not in (None, "executable", "library"):
        raise ValueError("Semantic profile must be executable, library or None")
    if max_edits is not None and (type(max_edits) is not int or max_edits < 0):
        raise ValueError("Maximum edits must be a nonnegative integer")
    records = list(_encode_structured_native_edits(edits, max_edits=max_edits, **options))

    def prepare(cache):
        original_nodes, final_nodes = _native_edit_node_counts(runtime, cache, capacity, records, **options)
        return {}, records, final_nodes, original_nodes, semantic_profile

    return _apply_native_edits_with_growth(
        runtime, prepare, NativeCatalogEditRetryError, directory_path=directory_path, database_name=database_name,
        recovery_journal_name=recovery_journal_name, identity=identity, attempts=attempts, capacity=capacity,
        cache_capacity=cache_capacity, max_record_bytes=max_record_bytes, table_count=table_count,
    )


def _scan_native_node_count(call, cache, capacity, targets, *, table_count=9):
    """Count keys without graph validation; validate the locked view before exposing results."""
    options = _layout_options(table_count)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if any(type(key) is not int or not 1 <= key < 2**63 for key in targets):
        raise ValueError("Native catalog node targets must be positive int64 values")
    keys = sorted(targets)
    if len(keys) > (2**63 - 1) // 8:
        raise ValueError("Too many native catalog node targets")
    found = set()
    with NativeCatalogWorkspace(call, cache, 0, **options) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        common = (write_set, work.directory, work.roots)
        buffers = (work.root, work.leaf, work.overflow, work.ownership, work.bitmap)
        if not keys:
            count = _invoke(call, 45, 11, *common, 2, *buffers)
        else:
            target_buffer = _invoke(call, 6, 10, len(keys) * 8)
            stack.callback(_invoke, call, 6, 17, target_buffer)
            result_buffer = _invoke(call, 6, 10, len(keys))
            stack.callback(_invoke, call, 6, 17, result_buffer)
            encoded = b"".join(key.to_bytes(8, "little") for key in keys)
            write_buffer = getattr(call, "write_buffer", None)
            if write_buffer is None:
                for offset, byte in enumerate(encoded):
                    _invoke(call, 6, 13, target_buffer, offset, byte)
            else:
                write_buffer(target_buffer, encoded)
            count = _invoke(call, 45, 12, *common, 2, *buffers, target_buffer, result_buffer)
            results = _read_catalog_buffer(call, result_buffer, len(keys), getattr(call, "read_buffer", None))
            if any(value not in (0, 1) for value in results):
                raise ValueError("Invalid native catalog node membership result")
            found = {key for key, present in zip(keys, results) if present}
        if not 0 <= count <= (2**63 - 1) // 17:
            raise ValueError("Node count must fit the native cycle workspace")
    return count, found


def _count_native_catalog_nodes(call, cache, capacity, targets, *, table_count=9):
    options = _layout_options(table_count)
    count, found = _scan_native_node_count(call, cache, capacity, targets, **options)
    with NativeCatalogWorkspace(call, cache, count, **options) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        records = _invoke(call, 57 if table_count == 10 else 49, 1, write_set, work.directory, work.roots, work.root,
                          work.leaf, work.overflow, work.ownership, work.bitmap, work.cycle_workspace)
        if records < 0:
            raise ValueError("Invalid native catalog record count")
    return count, found


def count_native_catalog_nodes(call, cache, capacity, *, table_count=9):
    """Count nodes and validate a stable, exclusively locked native catalog."""
    count, _ = _count_native_catalog_nodes(call, cache, capacity, set(), **_layout_options(table_count))
    return count


def _read_catalog_buffer(call, buffer, size, read_buffer):
    if read_buffer is None:
        return bytes(_invoke(call, 6, 12, buffer, index) for index in range(size))
    data = read_buffer(buffer, size)
    if not isinstance(data, bytes) or len(data) != size:
        raise ValueError("Invalid native catalog buffer read")
    return data


@contextmanager
def _validated_native_read(call, cache, capacity, node_count, *, table_count=9):
    with NativeCatalogWorkspace(call, cache, node_count, **_layout_options(table_count)) as work, ExitStack() as stack:
        write_set = _invoke(call, 18, 1, cache, capacity)
        stack.callback(_invoke, call, 18, 2, write_set)
        common = (write_set, work.directory, work.roots)
        buffers = (work.root, work.leaf, work.overflow, work.ownership, work.bitmap)
        if _invoke(call, 57 if table_count == 10 else 49, 1, *common, *buffers, work.cycle_workspace) < 0:
            raise ValueError("Invalid native catalog record count")
        yield common, buffers


def inspect_native_capacity(call, cache, capacity, *, table_count=9, include_routing=False):
    """Inspect free pages of a stable, exclusively locked, validated native catalog."""
    from .migration import BITMAP_CAPACITY, ROUTING_CAPACITY

    if type(include_routing) is not bool:
        raise ValueError("Include routing must be a boolean")
    options = _layout_options(table_count)
    node_count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
    with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
        bitmap_id = _invoke(call, 44, 8, common[1])
        present = _invoke(call, 18, 4, common[0], bitmap_id, buffers[4])
        if present != 0:
            raise ValueError("Unexpected staged native bitmap")
        free = _invoke(call, 25, 2, buffers[4])
        data = _read_catalog_buffer(call, buffers[4], 4096, getattr(call, "read_buffer", None))
        base = int.from_bytes(data[8:16], "little")
        count = int.from_bytes(data[16:24], "little")
        pages = _invoke(call, 11, 6, cache)
        if (not 2 <= base < pages or not 1 <= count <= BITMAP_CAPACITY or base + count != pages
                or not 1 <= bitmap_id < pages or not 0 <= free <= count):
            raise ValueError("Invalid native catalog bitmap range")
        min_pages = max(base, bitmap_id) + 1
        tail = 0
        while pages - tail > min_pages:
            bit = pages - tail - 1 - base
            if data[32 + bit // 8] & (1 << (bit % 8)):
                break
            tail += 1
        result = {"total_pages": pages, "free_pages": free, "free_tail_pages": tail,
                  "bitmap_headroom_pages": BITMAP_CAPACITY - count, "node_count": node_count}
        if include_routing:
            routing = []
            for table in range(1, table_count + 1):
                root_id = _invoke(call, 44, 4, common[1], table)
                if not 1 <= root_id < pages:
                    raise ValueError("Invalid native catalog routing root")
                if _invoke(call, 18, 4, common[0], root_id, buffers[0]) != 0:
                    raise ValueError("Unexpected staged native routing root")
                entries = _invoke(call, 14, 2, buffers[0])
                if not 1 <= entries <= ROUTING_CAPACITY:
                    raise ValueError("Invalid native catalog routing entry count")
                routing.append({"table": table, "root_page": root_id, "entries": entries,
                                "capacity": ROUTING_CAPACITY, "remaining_entries": ROUTING_CAPACITY - entries})
            result["routing"] = routing
        return result


def _read_validated_native_rows(call, common, buffers, requests, max_record_bytes, *, table_count=9):
    from .catalog_interchange import decode_catalog_record

    rows = []
    if not requests:
        return rows
    cached = {}
    with ExitStack() as stack:
        key_buffer = _invoke(call, 6, 10, 8)
        stack.callback(_invoke, call, 6, 17, key_buffer)
        read_buffer = getattr(call, "read_buffer", None)
        for table, physical, physical_key in requests:
            request = (table, physical, physical_key)
            if request in cached:
                row = cached[request]
                rows.append(None if row is None else row.copy())
                continue
            size = _invoke(call, 45, 13, *common, physical, physical_key - 1, *buffers, key_buffer)
            found = int.from_bytes(_read_catalog_buffer(call, key_buffer, 8, read_buffer), "little")
            if found == 0:
                if size != 0:
                    raise ValueError("Invalid native catalog lookup result")
                cached[request] = None
                rows.append(None)
                continue
            if not physical_key <= found < 2**63:
                raise ValueError("Invalid native catalog key order")
            if found != physical_key:
                cached[request] = None
                rows.append(None)
                continue
            if size < 0 or (max_record_bytes is not None and size > max_record_bytes):
                raise ValueError("Native catalog record exceeds size limit")
            query = (*common, physical, physical_key, *buffers)
            with ExitStack() as record_stack:
                output = _invoke(call, 6, 10, size)
                record_stack.callback(_invoke, call, 6, 17, output)
                if _invoke(call, 45, 8, *query, output, 0) != size:
                    raise ValueError("Native catalog record size changed during read")
                data = _read_catalog_buffer(call, output, size, read_buffer)
                name, row = decode_catalog_record(physical, physical_key, data, table_count=table_count)
                if name != table:
                    raise ValueError("Native catalog record table changed during read")
                cached[request] = row
                rows.append(row)
    return rows


def get_native_catalog_row(call, cache, capacity, node_count, table, key, *, max_record_bytes=None, table_count=9):
    """Read one logical row from a stable, exclusively locked recovered catalog.

    Validate the graph first. The exact node count and stable locked cache are
    caller responsibilities. Return None if the logical key does not exist.
    """
    return get_native_catalog_rows(call, cache, capacity, node_count, [(table, key)],
                                   max_record_bytes=max_record_bytes, **_layout_options(table_count))[0]


def get_native_catalog_rows(call, cache, capacity, node_count, keys, *, max_record_bytes=None,
                            max_requests=None, table_count=9):
    """Read logical keys in order after validating one stable locked catalog view.

    The iterable is materialized before validation; max_requests bounds its
    length. Return an independent row or None for each key, including duplicates.
    Repeated keys reuse a lookup. The caller must hold the exclusive lock and
    keep the view stable for the whole call.
    """
    from .migration import encode_catalog_key

    options = _layout_options(table_count)
    _limit(max_record_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if max_requests is not None and (type(max_requests) is not int or max_requests < 0):
        raise ValueError("Maximum requests must be a nonnegative integer")
    requests = []
    for index, item in enumerate(keys):
        if max_requests is not None and index >= max_requests:
            raise ValueError("Native catalog request count exceeds limit")
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("Native catalog request must contain a table and key")
        table, key = item
        physical, physical_key = encode_catalog_key(table, key, **options)
        requests.append((table, physical, physical_key))
    with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
        return _read_validated_native_rows(call, common, buffers, requests, max_record_bytes, **options)


def iter_native_catalog_rows(call, cache, capacity, node_count, table, *, lower=None,
                             upper=None, max_record_bytes=None, table_count=9):
    """Yield structured rows in logical key order over [lower, upper).

    The caller must keep the recovered file exclusively locked and the view
    stable until the iterator is exhausted or closed. The exact node count
    is required, and partial results must be discarded on failure.
    """
    from .migration import encode_catalog_key

    options = _layout_options(table_count)
    _limit(max_record_bytes)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    edge_table = table == "edges"
    physical, _ = encode_catalog_key(table, 0 if edge_table else 1, **options)
    for bound in (lower, upper):
        if bound is not None:
            encode_catalog_key(table, bound, **options)
    with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
        yield from _iter_validated_native_rows(call, common, buffers, table, physical, lower, upper,
                                               max_record_bytes, **options)


def _iter_validated_native_rows(call, common, buffers, table, physical, lower, upper,
                                max_record_bytes, *, table_count=9):
    from .catalog_interchange import _signed, decode_catalog_record
    from .migration import encode_catalog_key

    options = _layout_options(table_count)
    if lower is not None and upper is not None and lower >= upper:
        return
    with ExitStack() as stack:
        read_buffer = getattr(call, "read_buffer", None)
        if table == "edges" and max_record_bytes is not None and max_record_bytes < 56:
            output = _invoke(call, 6, 10, 56)
            stack.callback(_invoke, call, 6, 17, output)
            previous = None if lower is None or lower == -(2**63) else lower - 1
            while True:
                present = _invoke(call, 48, 7 if previous is None else 5, *common,
                                  0 if previous is None else previous, output, *buffers)
                if present == 0:
                    break
                if present != 1:
                    raise ValueError("Invalid native catalog presence result")
                if max_record_bytes is not None and 56 > max_record_bytes:
                    raise ValueError("Native catalog record exceeds size limit")
                data = _read_catalog_buffer(call, output, 56, read_buffer)
                edge_id = _signed(data[8], data[16:24])
                if ((previous is not None and edge_id <= previous) or
                        (lower is not None and edge_id < lower)):
                    raise ValueError("Invalid native catalog key order")
                if upper is not None and edge_id >= upper:
                    break
                physical, physical_key = encode_catalog_key("edges", edge_id, **options)
                name, row = decode_catalog_record(physical, physical_key, data, **options)
                if name != table:
                    raise ValueError("Native catalog record table changed during scan")
                previous = edge_id
                yield row
        elif table == "edges":
            batch_buffer = _invoke(call, 6, 10, _NATIVE_SCAN_BUFFER_SIZE)
            stack.callback(_invoke, call, 6, 17, batch_buffer)
            minimum = -(2**63)
            partitions = []
            if (lower is None or lower <= minimum) and (upper is None or minimum < upper):
                partitions.append((9, 0, False, 2))
            if (lower is None or lower < 0) and (upper is None or upper > minimum + 1):
                start = 0 if lower is None or lower <= minimum + 1 else -lower + 1
                stop = -upper if upper is not None and upper < 0 else None
                partitions.append((8, start, True, stop))
            if (lower is None or lower <= 0) and (upper is None or upper > 0):
                partitions.append((9, 1, False, None))
            if upper is None or upper > 0:
                start = max(1, lower if lower is not None else 1) - 1
                partitions.append((3, start, False, upper))
            previous = None
            for physical, start, reverse, stop in partitions:
                records = _iter_packed_native_records(
                    call, common, buffers, physical, start, batch_buffer, max_record_bytes, read_buffer,
                    reverse=reverse, upper=stop)
                with closing(records):
                    for physical_key, data in records:
                        name, row = decode_catalog_record(physical, physical_key, data, **options)
                        edge_id = row["id"]
                        if (name != table or (previous is not None and edge_id <= previous) or
                                (lower is not None and edge_id < lower) or
                                (upper is not None and edge_id >= upper)):
                            raise ValueError("Invalid native catalog key order")
                        previous = edge_id
                        yield row
        else:
            previous = (lower if lower is not None else 1) - 1
            batch_buffer = _invoke(call, 6, 10, _NATIVE_SCAN_BUFFER_SIZE)
            stack.callback(_invoke, call, 6, 17, batch_buffer)
            records = _iter_packed_native_records(call, common, buffers, physical, previous, batch_buffer,
                                                  max_record_bytes, read_buffer, upper=upper)
            with closing(records):
                for next_key, data in records:
                    name, row = decode_catalog_record(physical, next_key, data, **options)
                    if name != table:
                        raise ValueError("Native catalog record table changed during scan")
                    yield row


def _validate_scanned_limit(limit, label):
    if limit is not None and (type(limit) is not int or not 0 <= limit < 2**63):
        raise ValueError(f"Maximum scanned {label} must be a nonnegative signed 64-bit integer")


def _validate_node_intention_limit(limit):
    if limit is not None and (type(limit) is not int or not 0 <= limit < 2**63):
        raise ValueError("Maximum node intention bytes must be a nonnegative signed 64-bit integer")


def _bounded_scan(records, limit, error):
    with closing(records):
        for count, row in enumerate(records):
            if limit is not None and count >= limit:
                raise ValueError(error)
            yield row


def _native_graph_edges(call, cache, capacity, node_count, node_id, incoming, kind, max_edges,
                        max_scanned_edges, max_record_bytes, table_count):
    from .migration import encode_catalog_key

    options = _layout_options(table_count)
    if (type(node_id) is not int or not (1 if incoming else 0) <= node_id < 2**63 or
            (kind is not None and (type(kind) is not int or kind not in (1, 2))) or
            (max_edges is not None and (type(max_edges) is not int or max_edges < 0))):
        raise ValueError("Invalid native graph edge query")
    _limit(max_record_bytes)
    _validate_scanned_limit(max_scanned_edges, "edges")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    selected = []
    with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
        if node_id:
            request = ("raw_nodes", *encode_catalog_key("raw_nodes", node_id, **options))
            if _read_validated_native_rows(call, common, buffers, [request], max_record_bytes, **options)[0] is None:
                raise ValueError(f"Node {node_id} does not exist")
        physical, _ = encode_catalog_key("edges", 0, **options)
        records = _bounded_scan(
            _iter_validated_native_rows(call, common, buffers, "edges", physical, None, None,
                                        max_record_bytes, **options), max_scanned_edges,
            "Native graph scanned edge count exceeds limit")
        with closing(records):
            for row in records:
                if row["target_id" if incoming else "source_id"] != node_id:
                    continue
                if kind is not None and row["kind"] != kind:
                    continue
                if max_edges is not None and len(selected) >= max_edges:
                    raise ValueError("Native graph edge result exceeds limit")
                selected.append(row)
    if incoming:
        selected.sort(key=lambda row: (row["source_id"], row["position"], row["id"]))
        return [{name: row[name] for name in ("id", "source_id", "kind", "position")} for row in selected]
    selected.sort(key=lambda row: (row["position"], row["id"]))
    return [{name: row[name] for name in ("id", "target_id", "kind", "position")} for row in selected]


def native_outgoing_edges(call, cache, capacity, node_count, source_id, *, kind=None,
                          max_edges=None, max_scanned_edges=None, max_record_bytes=None, table_count=9):
    """Return outgoing edges ordered by position and signed ID."""
    return _native_graph_edges(call, cache, capacity, node_count, source_id, False,
                               kind, max_edges, max_scanned_edges, max_record_bytes, table_count)


def native_incoming_edges(call, cache, capacity, node_count, target_id, *, kind=None,
                          max_edges=None, max_scanned_edges=None, max_record_bytes=None, table_count=9):
    """Return incoming edges ordered by source, position and signed ID."""
    return _native_graph_edges(call, cache, capacity, node_count, target_id, True,
                               kind, max_edges, max_scanned_edges, max_record_bytes, table_count)


def native_graph_edges_page(call, cache, capacity, node_count, node_id, *, incoming=False, kind=None,
                            max_results, cursor=None, max_scanned_edges=None,
                            max_record_bytes=None, table_count=9):
    """Return a bounded ordered page from a stable locked catalog."""
    from heapq import nsmallest
    from .edge_page import edge_page_key, validate_edge_page
    from .migration import encode_catalog_key

    cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    _validate_scanned_limit(max_scanned_edges, "edges")
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
        if node_id:
            request = ("raw_nodes", *encode_catalog_key("raw_nodes", node_id, **options))
            if _read_validated_native_rows(call, common, buffers, [request], max_record_bytes, **options)[0] is None:
                raise ValueError(f"Node {node_id} does not exist")
        physical, _ = encode_catalog_key("edges", 0, **options)
        records = _bounded_scan(
            _iter_validated_native_rows(call, common, buffers, "edges", physical, None, None,
                                        max_record_bytes, **options), max_scanned_edges,
            "Native graph scanned edge count exceeds limit")
        with closing(records):
            matches = (row for row in records
                       if row["target_id" if incoming else "source_id"] == node_id
                       and (kind is None or row["kind"] == kind)
                       and (cursor is None or edge_page_key(row, incoming) >= cursor))
            rows = nsmallest(max_results + 1, matches, key=lambda row: edge_page_key(row, incoming))
    next_cursor = edge_page_key(rows.pop(), incoming) if len(rows) > max_results else None
    endpoint = "source_id" if incoming else "target_id"
    return [{name: row[name] for name in ("id", endpoint, "kind", "position")} for row in rows], next_cursor


class NativeGraphReadSnapshot:
    """Bounded in-memory adjacency view of a caller-locked, unchanged catalog."""

    def __init__(self, call, cache, capacity, node_count, *, max_nodes, max_edges,
                 include_nodes=False, include_edges=True, max_node_intention_bytes=None,
                 max_record_bytes=None, table_count=9):
        from .edge_page import edge_page_key
        from .migration import encode_catalog_key

        options = _layout_options(table_count)
        _limit(max_record_bytes)
        if type(include_nodes) is not bool:
            raise ValueError("Include nodes must be a boolean")
        if type(include_edges) is not bool:
            raise ValueError("Include edges must be a boolean")
        _validate_node_intention_limit(max_node_intention_bytes)
        if max_node_intention_bytes is not None and not include_nodes:
            raise ValueError("Node intention byte limit requires node summaries")
        for label, limit in (("nodes", max_nodes), ("edges", max_edges)):
            if limit is None:
                raise ValueError(f"Maximum scanned {label} is required")
            _validate_scanned_limit(limit, label)
        if type(capacity) is not int or not 1 <= capacity < 2**63:
            raise ValueError("Write-set capacity must be a positive int64")
        if type(node_count) is not int or not 0 <= node_count <= (2**63 - 1) // 17:
            raise ValueError("Node count must fit the native cycle workspace")
        if node_count > max_nodes:
            raise ValueError("Native graph snapshot node count exceeds limit")
        nodes, node_rows = set(), {} if include_nodes else None
        outgoing, incoming = ({}, {}) if include_edges else (None, None)
        intention_bytes = 0
        with _validated_native_read(call, cache, capacity, node_count, **options) as (common, buffers):
            physical, _ = encode_catalog_key("raw_nodes", 1, **options)
            records = _bounded_scan(
                _iter_validated_native_rows(call, common, buffers, "raw_nodes", physical, None, None,
                                            max_record_bytes, **options), max_nodes,
                "Native graph snapshot node count exceeds limit")
            with closing(records):
                for row in records:
                    nodes.add(row["id"])
                    if node_rows is not None:
                        if max_node_intention_bytes is not None:
                            intention_bytes += len(row["intention"].encode("utf-8"))
                            if intention_bytes > max_node_intention_bytes:
                                raise ValueError("Native graph snapshot node intention bytes exceed limit")
                        node_rows[row["id"]] = dict(row)
            if len(nodes) != node_count:
                raise ValueError("Native graph snapshot node count changed")
            physical, _ = encode_catalog_key("edges", 0, **options)
            records = _bounded_scan(
                _iter_validated_native_rows(call, common, buffers, "edges", physical, None, None,
                                            max_record_bytes, **options), max_edges,
                "Native graph snapshot edge count exceeds limit")
            with closing(records):
                for row in records:
                    if include_edges:
                        outgoing.setdefault(row["source_id"], []).append((edge_page_key(row, False), row))
                        incoming.setdefault(row["target_id"], []).append((edge_page_key(row, True), row))
        if include_edges:
            for groups in (outgoing, incoming):
                for edges in groups.values():
                    edges.sort(key=lambda item: item[0])
        self._nodes, self._outgoing, self._incoming = nodes, outgoing, incoming
        self._node_rows = node_rows
        self._node_ids = sorted(nodes) if include_nodes else None

    def __enter__(self):
        if self._nodes is None:
            raise RuntimeError("Native graph read snapshot is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self._nodes = self._outgoing = self._incoming = None
        self._node_rows = self._node_ids = None

    def nodes_page(self, *, lower=None, upper=None, kind=None, activated=None, intention=None,
                   max_results, max_scanned_nodes=None):
        from bisect import bisect_left
        from .node_search import node_search_page, validate_node_search

        if self._nodes is None:
            raise RuntimeError("Native graph read snapshot is closed")
        if self._node_rows is None:
            raise ValueError("Native graph read snapshot was created without node summaries")
        validate_node_search(lower=lower, upper=upper, kind=kind, activated=activated,
                             intention=intention, max_results=max_results)
        _validate_scanned_limit(max_scanned_nodes, "nodes")
        start = 0 if lower is None else bisect_left(self._node_ids, lower)
        stop = len(self._node_ids) if upper is None else bisect_left(self._node_ids, upper)
        records = (dict(self._node_rows[self._node_ids[index]]) for index in range(start, stop))
        bounded = _bounded_scan(records, max_scanned_nodes, "Native node search scanned node count exceeds limit")
        return node_search_page(bounded, kind=kind, activated=activated, intention=intention,
                                max_results=max_results)

    def edges_page(self, node_id, *, incoming=False, kind=None, max_results, cursor=None, max_scanned_edges=None):
        from bisect import bisect_left
        from .edge_page import edge_page, validate_edge_page, validate_edge_scan_limit

        if self._nodes is None:
            raise RuntimeError("Native graph read snapshot is closed")
        if self._outgoing is None:
            raise ValueError("Native graph read snapshot was created without edge indexes")
        cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
        validate_edge_scan_limit(max_scanned_edges)
        if node_id and node_id not in self._nodes:
            raise ValueError(f"Node {node_id} does not exist")
        index = (self._incoming if incoming else self._outgoing).get(node_id, ())
        start = 0 if cursor is None else bisect_left(index, (cursor,))
        endpoint = "source_id" if incoming else "target_id"
        records = (index[position][1] for position in range(start, len(index)))
        rows, next_cursor = edge_page(records, incoming, kind, max_results, max_scanned_edges)
        return [{name: row[name] for name in ("id", endpoint, "kind", "position")} for row in rows], next_cursor


def _native_nodes_edges(records, node_ids, max_edges):
    results = {node_id: ([], []) for node_id in node_ids}
    with closing(records):
        for edge in records:
            source, target = edge["source_id"], edge["target_id"]
            if source in results:
                results[source][0].append(edge)
            if target in results:
                results[target][1].append(edge)
            if max_edges is not None:
                for node_id in {source, target} & results.keys():
                    outgoing, incoming = results[node_id]
                    if len(outgoing) + len(incoming) > max_edges:
                        raise ValueError("Native graph edge result exceeds limit")
    for outgoing, incoming in results.values():
        outgoing.sort(key=lambda edge: (edge["position"], edge["id"]))
        incoming.sort(key=lambda edge: (edge["source_id"], edge["position"], edge["id"]))
    return results


def _native_node_edges(records, node_id, max_edges):
    return _native_nodes_edges(records, [node_id], max_edges)[node_id]


def inspect_native_node(call, cache, capacity, node_id, *, max_edges=None,
                        max_scanned_edges=None, max_record_bytes=None, table_count=9):
    """Inspect one node in a stable, exclusively locked recovered native catalog."""
    return inspect_native_nodes(call, cache, capacity, [node_id], max_edges=max_edges,
                               max_scanned_edges=max_scanned_edges, max_record_bytes=max_record_bytes,
                               table_count=table_count)[0]


def inspect_native_nodes(call, cache, capacity, node_ids, *, max_nodes=None, max_edges=None,
                        max_scanned_edges=None, max_record_bytes=None, table_count=9):
    """Inspect nodes in request order under one stable exclusive lock.

    Duplicate IDs count toward max_nodes; max_edges applies per requested node
    and counts a self-edge once in each direction. Missing nodes fail the batch.
    """
    from copy import deepcopy
    from .migration import encode_catalog_key

    options = _layout_options(table_count)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    if max_nodes is not None and (type(max_nodes) is not int or not 0 <= max_nodes < 2**63):
        raise ValueError("Maximum nodes must be a nonnegative signed 64-bit integer")
    if max_edges is not None and (type(max_edges) is not int or not 0 <= max_edges < 2**63):
        raise ValueError("Maximum edges must be a nonnegative signed 64-bit integer")
    _validate_scanned_limit(max_scanned_edges, "edges")
    _limit(max_record_bytes)
    requested = []
    for node_id in node_ids:
        if max_nodes is not None and len(requested) >= max_nodes:
            raise ValueError("Native node request count exceeds limit")
        if type(node_id) is not int or not 1 <= node_id < 2**63:
            raise ValueError("Node ID must be a positive signed 64-bit integer")
        requested.append(node_id)
    if not requested:
        return []
    unique = list(dict.fromkeys(requested))
    count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
    tables = ["raw_nodes", "integer_constants", "text_constants", "public_functions", "library_imports"]
    if table_count == 10:
        tables.append("bytes_constants")
    keys = [("metadata", 1)] + [(table, node_id) for node_id in unique for table in tables]
    requests = [(table, *encode_catalog_key(table, key, **options)) for table, key in keys]
    with _validated_native_read(call, cache, capacity, count, **options) as (common, buffers):
        rows = _read_validated_native_rows(call, common, buffers, requests, max_record_bytes, **options)
        metadata = rows[0]
        if metadata is None:
            raise ValueError("Missing metadata row")
        records_by_node = {}
        for index, node_id in enumerate(unique):
            records = dict(zip(tables, rows[1 + index * len(tables):1 + (index + 1) * len(tables)]))
            if records["raw_nodes"] is None:
                raise ValueError(f"Node {node_id} does not exist")
            records_by_node[node_id] = records
        physical, _ = encode_catalog_key("edges", 0, **options)
        edges = _native_nodes_edges(
            _bounded_scan(
                _iter_validated_native_rows(call, common, buffers, "edges", physical, None, None,
                                            max_record_bytes, **options), max_scanned_edges,
                "Native graph scanned edge count exceeds limit"),
            unique, max_edges,
        )
    results = {}
    for node_id, records in records_by_node.items():
        constants = {}
        for table, name in (("integer_constants", "integer"), ("text_constants", "text"),
                           ("bytes_constants", "bytes")):
            record = records.get(table)
            if record is not None:
                constants[name] = record["value"].hex() if name == "bytes" else record["value"]
        export, binding = records["public_functions"], records["library_imports"]
        outgoing, incoming = edges[node_id]
        results[node_id] = {
            "format": "gubid-node-inspection", "version": 1, "node": records["raw_nodes"],
            "entry": metadata["entry_function_id"] == node_id, "constants": constants,
            "export": None if export is None else {"external_id": export["external_id"]},
            "import": None if binding is None else {
                "library_id": binding["library_id"], "external_id": binding["external_id"],
                "source": "standard" if binding["source"] else "external", "bundle_version": binding["bundle_version"]},
            "outgoing": outgoing, "incoming": incoming,
        }
    return [deepcopy(results[node_id]) for node_id in requested]


def search_native_nodes(call, cache, capacity, *, lower=None, upper=None, kind=None, activated=None,
                        intention=None, max_results, max_scanned_nodes=None, max_record_bytes=None, table_count=9):
    """Search a stable exclusively locked catalog, returning a continuation ID."""
    from .node_search import node_search_page, validate_node_search

    validate_node_search(lower=lower, upper=upper, kind=kind, activated=activated,
                         intention=intention, max_results=max_results)
    options = _layout_options(table_count)
    _limit(max_record_bytes)
    _validate_scanned_limit(max_scanned_nodes, "nodes")
    count, _ = _scan_native_node_count(call, cache, capacity, set(), **options)
    records = iter_native_catalog_rows(call, cache, capacity, count, "raw_nodes", lower=lower, upper=upper,
                                       max_record_bytes=max_record_bytes, **options)
    records = _bounded_scan(records, max_scanned_nodes, "Native node search scanned node count exceeds limit")
    return node_search_page(records, kind=kind, activated=activated, intention=intention,
                            max_results=max_results)


def stage_native_catalog(call, records, write_set, directory, roots, root, leaf,
                         overflow, ownership, left, right, scratch, bitmap,
                         page, indexes, images, cycle_workspace, *, max_record_bytes=None,
                         write_buffer=None, table_count=9):
    """Stage ordered records into an empty locked native view and validate it.

    The caller owns all handles and the record iterator. Keep the exclusive
    lock and view stable, and discard the entire write set on *any* failure;
    earlier records may already be staged. This does not commit the write set.
    """
    _limit(max_record_bytes)
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")

    def invoke(library, operation, *args):
        return _invoke(call, library, operation, *args)

    common = (write_set, directory, roots)
    work = (root, leaf, overflow, ownership)
    if invoke(18, 3, write_set) != 0:
        raise ValueError("Native catalog staging requires an empty write set")
    for table in range(1, table_count + 1):
        if invoke(45, 9, *common, table, 0, *work, bitmap) != 0:
            raise ValueError("Native catalog staging requires empty tables")
    previous, count = (0, 0), 0
    for item in records:
        if not isinstance(item, tuple) or len(item) != 3:
            raise ValueError("Invalid catalog record")
        table, key, data = item
        if (type(table) is not int or not 1 <= table <= table_count or type(key) is not int
                or not 1 <= key < 2**63 or not isinstance(data, bytes)
                or (table, key) <= previous):
            raise ValueError("Invalid or unordered catalog record")
        _catalog_key(table, key, table_count=table_count)
        if max_record_bytes is not None and len(data) > max_record_bytes:
            raise ValueError("Native catalog record exceeds size limit")
        _stage_catalog_put(call, table, key, data, common, work, left, right, scratch,
                           bitmap, page, indexes, images, write_buffer, table_count=table_count)
        previous = (table, key)
        count += 1
    actual = invoke(57 if table_count == 10 else 49, 1, *common, *work, bitmap, cycle_workspace)
    if actual != count:
        raise ValueError("Native catalog staged record count does not match input")
    return count


_NATIVE_SCAN_BUFFER_SIZE = 8192


def _iter_packed_native_records(call, common, work, table, key, batch_buffer,
                                max_record_bytes, read_buffer, *, upper=None, reverse=False,
                                check_size=None):
    record_limit = min(max_record_bytes if max_record_bytes is not None else 2**63 - 1, 2**63 - 1)
    while True:
        used = _invoke(call, 45, 16 if reverse else 15, *common, table, key, *work, batch_buffer, record_limit)
        if not 8 <= used <= _NATIVE_SCAN_BUFFER_SIZE:
            raise ValueError("Invalid native catalog scan result")
        batch = _read_catalog_buffer(call, batch_buffer, used, read_buffer)
        found = int.from_bytes(batch[:8], "little")
        if found > (used - 8) // 24:
            raise ValueError("Invalid native catalog scan result")
        if found == 0:
            if used != 8:
                raise ValueError("Invalid native catalog scan result")
            return
        offset = 8
        for index in range(found):
            if offset + 24 > used:
                raise ValueError("Invalid native catalog scan result")
            next_key = int.from_bytes(batch[offset:offset + 8], "little")
            size = int.from_bytes(batch[offset + 8:offset + 16], "little")
            copied = int.from_bytes(batch[offset + 16:offset + 24], "little")
            offset += 24
            if not 0 < next_key < 2**63 or (
                (reverse and key != 0 and next_key >= key) or (not reverse and next_key <= key)
            ):
                raise ValueError("Invalid native catalog key order")
            if upper is not None and (next_key <= upper if reverse else next_key >= upper):
                return
            key = next_key
            if size >= 2**63 or (max_record_bytes is not None and size > max_record_bytes):
                raise ValueError("Native catalog record exceeds size limit")
            if check_size is not None:
                check_size(size)
            if copied == size and copied <= used - offset:
                data = batch[offset:offset + copied]
                offset += copied
            elif copied == 0 and size > 0 and index == found - 1:
                output = _invoke(call, 6, 10, size)
                try:
                    if _invoke(call, 45, 8, *common, table, key, *work, output, 0) != size:
                        raise ValueError("Native catalog record size changed during scan")
                    data = _read_catalog_buffer(call, output, size, read_buffer)
                finally:
                    _invoke(call, 6, 17, output)
            else:
                raise ValueError("Invalid native catalog scan result")
            if index == found - 1 and offset != used:
                raise ValueError("Invalid native catalog scan result")
            yield key, data


def iter_native_catalog(call, write_set, directory, roots, root, leaf, overflow,
                        ownership, bitmap, cycle_workspace, *, max_record_bytes=None, max_records=None,
                        max_total_record_bytes=None, read_buffer=None, table_count=9, trusted=False):
    """Validate and scan a stable nine- or ten-table view as ordered records.

    trusted skips the whole-graph validation and the record count check; only
    the pages actually read are checked.

    ``call(library_id, operation_id, *int64_args)`` returns (error, result).
    The caller owns all supplied handles and must continuously hold the
    exclusive lock, maintain the cache and keep the view and buffers stable
    until this iterator is exhausted or closed. The callable must use the
    same loaded GUBID runtimes as those handles. No native file is opened here.
    Discard partial results if iteration or final count verification fails.
    An optional read_buffer(handle, size) returns exactly size bytes; without
    it, the iterator reads each byte through the integer-call interface.
    max_records rejects an oversized validated catalog before copying records.
    max_total_record_bytes limits the sum of physical record lengths yielded
    by a complete scan, checking each length before any oversized fallback read.
    Record discovery uses a private bounded buffer; oversized values use a
    separate checked read.
    """
    _limit(max_record_bytes)
    _catalog_record_limit(max_records)
    _catalog_byte_limit(max_total_record_bytes)
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")

    def invoke(library, operation, *args):
        return _invoke(call, library, operation, *args)

    common = (write_set, directory, roots)
    work = (root, leaf, overflow, ownership, bitmap)
    expected = None
    if not trusted:
        expected = invoke(57 if table_count == 10 else 49, 1, *common, *work, cycle_workspace)
        if expected < 0:
            raise ValueError("Invalid native catalog record count")
    if expected is not None and max_records is not None and expected > max_records:
        raise ValueError("Native catalog record count exceeds limit")
    count = 0
    total_record_bytes = 0

    def check_size(size):
        nonlocal total_record_bytes
        total_record_bytes += size
        if max_total_record_bytes is not None and total_record_bytes > max_total_record_bytes:
            raise ValueError("Native catalog total record size exceeds limit")

    batch_buffer = invoke(6, 10, _NATIVE_SCAN_BUFFER_SIZE)
    try:
        for table in range(1, table_count + 1):
            records = _iter_packed_native_records(call, common, work, table, 0, batch_buffer,
                                                  max_record_bytes, read_buffer,
                                                  check_size=check_size if max_total_record_bytes is not None else None)
            with closing(records):
                for record_key, data in records:
                    count += 1
                    if expected is not None and count > expected:
                        raise ValueError("Native catalog record count changed during scan")
                    if max_records is not None and count > max_records:
                        raise ValueError("Native catalog record count exceeds limit")
                    yield table, record_key, data
        if expected is not None and count != expected:
            raise ValueError("Native catalog record count changed during scan")
    finally:
        invoke(6, 17, batch_buffer)
