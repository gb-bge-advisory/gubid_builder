"""Call GUBID libraries that manage a locked, journaled paged file."""

import ctypes
import os
from contextlib import ExitStack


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

    def open_recovered(self, path, scratch, identity, *, directory_path,
                       database_name, journal_name):
        """Open, exclusively lock and recover an existing paged file."""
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
    """A native operation returned a GUBID error."""

    def __init__(self, library, operation, code):
        self.library = library
        self.operation = operation
        self.code = code
        super().__init__(f"Native catalog library {library} operation {operation} failed: {code}")


def _invoke(call, library, operation, *arguments):
    error, result = call(library, operation, *arguments)
    if error:
        raise NativeCatalogError(library, operation, error)
    if type(result) is not int:
        raise ValueError("Invalid native catalog operation result")
    return result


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


def _require_publication():
    """Journal publication needs Windows write-through moves or POSIX directory operations."""
    if os.name != "nt" and (os.link not in os.supports_dir_fd or os.unlink not in os.supports_dir_fd):
        raise NotImplementedError("Native catalog publication requires Windows or POSIX directory operations")


def _graph_touch_limit(max_touched_rows):
    if max_touched_rows is not None and (
        type(max_touched_rows) is not int or not 0 <= max_touched_rows < 2**63
    ):
        raise ValueError("Maximum touched rows must be a nonnegative signed 64-bit integer")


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
