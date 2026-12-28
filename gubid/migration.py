"""Read-only sizing and compatibility checks for the experimental shared catalog."""

from contextlib import closing
import sqlite3

from .database import _check_version, _uri, _validate_connection
from .interchange import TABLES
from .spec import NodeKind


PAGE_SIZE = 4096
LEAF_HEADER = 32
LEAF_ITEM_OVERHEAD = 16 + 8 + 32
MAX_INLINE = PAGE_SIZE - LEAF_HEADER - LEAF_ITEM_OVERHEAD
OVERFLOW_CAPACITY = PAGE_SIZE - 32 - 4
BITMAP_CAPACITY = (PAGE_SIZE - 32 - 4) * 8
ROUTING_CAPACITY = (PAGE_SIZE - 32) // 16
MIN_EDGE_ID = -(2**63)

TABLE_NAMES = {
    1: "metadata", 2: "nodes", 3: "positive_edges", 4: "integer_constants",
    5: "text_constants", 6: "exports", 7: "imports", 8: "negative_edges",
    9: "special_edges",
}


def _check_table_count(table_count):
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")


def migration_preflight(path, *, table_count=9):
    """Report necessary checks and lower bounds, without migrating or changing SQLite."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        return _preflight(connection, table_count=table_count)


def _preflight(connection, *, table_count=9, multi_bitmap=False, limits=True):
    """limits=False skips the size limits of the two-level catalog."""
    _check_table_count(table_count)
    if type(multi_bitmap) is not bool:
        raise ValueError("Multi-bitmap mode must be a boolean")
    _check_version(connection)
    issues = _validate_connection(connection, "draft")
    tables = {
        table: {"name": name, "records": 0, "leaf_bytes": 0, "overflow_pages": 0}
        for table, name in TABLE_NAMES.items()
    }
    if table_count == 10:
        tables[10] = {"name": "bytes_constants", "records": 0, "leaf_bytes": 0, "overflow_pages": 0}

    def add(table, size):
        entry = tables[table]
        entry["records"] += 1
        entry["leaf_bytes"] += LEAF_ITEM_OVERHEAD
        if size > MAX_INLINE:
            entry["overflow_pages"] += (size + OVERFLOW_CAPACITY - 1) // OVERFLOW_CAPACITY
        else:
            entry["leaf_bytes"] += size

    metadata_count = 0
    for _ in connection.execute("SELECT singleton FROM metadata"):
        metadata_count += 1
        add(1, 40)
    if metadata_count != 1:
        issues.append("The experimental catalog requires exactly one metadata record")

    for _, intention in connection.execute("SELECT id, intention FROM raw_nodes"):
        add(2, 32 + len(intention.encode("utf-8")))
    for edge_id, in connection.execute("SELECT id FROM edges"):
        table = 9 if edge_id in (MIN_EDGE_ID, 0) else 8 if edge_id < 0 else 3
        add(table, 56)
    for _, in connection.execute("SELECT node_id FROM integer_constants"):
        add(4, 24)
    for _, text in connection.execute("SELECT node_id, value FROM text_constants"):
        add(5, 16 + len(text.encode("utf-8")))
    if table_count == 10:
        for value, in connection.execute("SELECT value FROM bytes_constants"):
            add(10, 16 + len(value))
    elif (connection.execute("SELECT 1 FROM bytes_constants LIMIT 1").fetchone() or
          connection.execute("SELECT 1 FROM raw_nodes WHERE kind = ? LIMIT 1",
                             (int(NodeKind.BYTES_CONSTANT),)).fetchone()):
        issues.append("The experimental native catalog does not support byte literals")
    for _, in connection.execute("SELECT node_id FROM public_functions"):
        add(6, 24)
    for _, in connection.execute("SELECT local_node_id FROM library_imports"):
        add(7, 40)

    kinds = [("integer_constants", NodeKind.INTEGER_CONSTANT), ("text_constants", NodeKind.TEXT_CONSTANT)]
    if table_count == 10:
        kinds.append(("bytes_constants", NodeKind.BYTES_CONSTANT))
    for table, expected in kinds:
        for node_id, kind in connection.execute(
            f"SELECT c.node_id, n.kind FROM {table} AS c "
            "JOIN raw_nodes AS n ON n.id = c.node_id WHERE n.kind != ? ORDER BY c.node_id",
            (int(expected),),
        ):
            issues.append(f"{table} node {node_id} has incompatible kind {kind}")

    pages = 3 + len(tables)
    for table, entry in tables.items():
        leaves = max(1, (entry["leaf_bytes"] + PAGE_SIZE - LEAF_HEADER - 1) //
                     (PAGE_SIZE - LEAF_HEADER))
        entry["minimum_leaves"] = leaves
        pages += leaves + entry["overflow_pages"]
        if limits and leaves > ROUTING_CAPACITY:
            issues.append(f"Table {table} necessarily exceeds the single routing-page capacity")
    if limits and not multi_bitmap and pages > BITMAP_CAPACITY + 2:
        issues.append("The catalog necessarily exceeds the single bitmap's page capacity")
    return {
        "format": "gubid-catalog-migration-preflight",
        "version": 1,
        "issues": issues,
        "tables": tables,
        "minimum_pages": pages,
        "cycle_workspace_bytes": tables[2]["records"] * 17,
        "migration_supported": False,
    }


def _number(value, *, positive=False):
    if type(value) is not int or not (1 if positive else 0) <= value < 2**63:
        raise ValueError("Invalid nonnegative catalog field")
    return value.to_bytes(8, "little")


def _signed(value):
    if type(value) is not int or not -(2**63) <= value < 2**63:
        raise ValueError("Invalid signed catalog field")
    return (1, _number(-value - 1)) if value < 0 else (0, _number(value))


def encode_byte_constant_record(value):
    """Encode arbitrary bytes using the provisional native byte-record codec."""
    if not isinstance(value, bytes):
        raise ValueError("Byte constant value must be bytes")
    return b"GUBIDB01" + _number(len(value)) + value


def encode_catalog_key(table, key, *, table_count=9):
    """Map a logical interchange-table key to a provisional physical key."""
    _check_table_count(table_count)
    if not isinstance(table, str) or table not in TABLES:
        raise ValueError("Invalid catalog table")
    if table == "bytes_constants" and table_count == 9:
        raise ValueError("The experimental native catalog does not support byte literals")
    if table == "edges":
        _signed(key)
        return ((9, 1) if key == MIN_EDGE_ID else (9, 2) if key == 0 else
                (8, -key) if key < 0 else (3, key))
    _number(key, positive=True)
    if table == "metadata" and key != 1:
        raise ValueError("Invalid metadata key")
    if table == "bytes_constants":
        return 10, key
    return {"metadata": 1, "raw_nodes": 2, "integer_constants": 4,
            "text_constants": 5, "public_functions": 6, "library_imports": 7}[table], key


def encode_catalog_row(table, row, *, table_count=9):
    """Encode one structured provisional catalog row as (physical table, key, bytes)."""
    _check_table_count(table_count)
    if not isinstance(table, str) or table not in TABLES or not isinstance(row, dict) or set(row) != set(TABLES[table]):
        raise ValueError("Invalid catalog row fields")
    if table == "bytes_constants" and table_count == 9:
        raise ValueError("The experimental native catalog does not support byte literals")
    values = tuple(row[name] for name in TABLES[table])
    if table == "metadata":
        singleton, *fields = values
        if type(singleton) is not int or singleton != 1:
            raise ValueError("Invalid metadata key")
        result = bytearray(b"GUBIDM01" + bytes(32))
        for index, value in enumerate(fields):
            if value is not None:
                if index == 2:
                    _number(value, positive=True)
                sign, magnitude = _signed(value)
                result[8 + index], result[11 + index] = 1, sign
                result[16 + index * 8:24 + index * 8] = magnitude
        return 1, 1, bytes(result)
    if table == "edges":
        edge, source, target, kind, position = values
        sign, magnitude = _signed(edge)
        position_sign, position_magnitude = _signed(position)
        if type(kind) is not int or kind not in (1, 2) or (source == 0 and kind != 1):
            raise ValueError("Invalid edge kind")
        payload = (b"GUBIDE01" + bytes((sign, position_sign)) + bytes(6) + magnitude +
                   _number(source) + _number(target, positive=True) + _number(kind) + position_magnitude)
        physical, key = encode_catalog_key(table, edge)
        return physical, key, payload
    key = values[0]
    _number(key, positive=True)
    if table == "raw_nodes":
        _, kind, intention, activated = values
        if kind == NodeKind.BYTES_CONSTANT and table_count == 9:
            raise ValueError("The experimental native catalog does not support byte literals")
        sign, magnitude = _signed(kind)
        if type(activated) is not int or activated not in (0, 1):
            raise ValueError("Invalid node activation")
        if not isinstance(intention, str):
            raise ValueError("Invalid node intention")
        text = intention.encode("utf-8")
        return 2, key, (b"GUBIDN01" + bytes((sign, activated)) + bytes(6) +
                        magnitude + _number(len(text)) + text)
    if table == "bytes_constants":
        return 10, key, encode_byte_constant_record(values[1])
    if table == "integer_constants":
        sign, magnitude = _signed(values[1])
        return 4, key, b"GUBIDI01" + bytes((sign,)) + bytes(7) + magnitude
    if table == "text_constants":
        if not isinstance(values[1], str):
            raise ValueError("Invalid text constant")
        text = values[1].encode("utf-8")
        return 5, key, b"GUBIDT01" + _number(len(text)) + text
    if table == "public_functions":
        external_id = values[1]
        if external_id is not None:
            _number(external_id, positive=True)
        sign, magnitude = _signed(external_id if external_id is not None else 0)
        return 6, key, b"GUBIDP01" + bytes((int(external_id is not None), sign)) + bytes(6) + magnitude
    _, library_id, external_id, source, version = values
    if type(source) is not int or source not in (0, 1) or (source == 0 and version is not None) or (
            source == 1 and (type(version) is not int or version <= 0)):
        raise ValueError("Invalid import source or bundle version")
    return 7, key, (b"GUBIDL01" + bytes((source, source)) + bytes(6) +
                    _number(library_id, positive=True) + _number(external_id, positive=True) +
                    _number(version if version is not None else 0))


def catalog_snapshot(path, *, table_count=9):
    """Encode an experimental catalog snapshot in memory without writing a destination."""
    return tuple(iter_catalog_snapshot(path, table_count=table_count))


def verify_catalog_snapshot(path, records, *, table_count=9):
    """Compare ordered supplied records with one SQLite snapshot, returning their count.

    The caller owns the supplied iterator. This checks encoded content, not
    the integrity or durability of the storage from which it was read.
    """
    with closing(iter_catalog_snapshot(path, table_count=table_count)) as expected:
        return _compare_catalog_records(expected, records)


def _compare_catalog_records(expected, records):
    missing = object()
    supplied = iter(records)
    count = 0
    for record in expected:
        actual = next(supplied, missing)
        if actual is missing:
            raise ValueError(f"Missing catalog record {record[:2]}")
        if (not isinstance(actual, tuple) or len(actual) != 3 or
                type(actual[0]) is not int or type(actual[1]) is not int or
                not isinstance(actual[2], bytes)):
            raise ValueError("Invalid supplied catalog record")
        if actual[:2] != record[:2]:
            raise ValueError(f"Expected catalog key {record[:2]}, got {actual[:2]}")
        if actual[2] != record[2]:
            raise ValueError(f"Catalog record differs at {record[:2]}")
        count += 1
    if next(supplied, missing) is not missing:
        raise ValueError("Unexpected extra catalog record")
    return count


class CatalogSnapshot:
    """A pinned SQLite read transaction for repeated migration record scans.

    Set multi_bitmap=True for rooted multi-bitmap staging; the default retains
    the existing single-bitmap capacity check.
    """

    def __init__(self, path, *, table_count=9, multi_bitmap=False, limits=True):
        _check_table_count(table_count)
        self._table_count = table_count
        self._connection = sqlite3.connect(_uri(path, "ro"), uri=True)
        try:
            self._connection.execute("BEGIN")
            self.report = _preflight(self._connection, table_count=table_count, multi_bitmap=multi_bitmap,
                                     limits=limits)
            if self.report["issues"]:
                raise ValueError("; ".join(self.report["issues"]))
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self._connection is None:
            raise RuntimeError("Catalog snapshot is closed")
        return self

    @property
    def table_count(self):
        return self._table_count

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def records(self):
        if self._connection is None:
            raise RuntimeError("Catalog snapshot is closed")
        return _encode_catalog_records(self._connection, table_count=self.table_count)

    def verify(self, records):
        with closing(self.records()) as expected:
            return _compare_catalog_records(expected, records)


def _edge_records(connection, table):
    conditions = {
        3: ("id > 0", "ASC"),
        8: ("id < 0 AND id > ?", "DESC"),
        9: ("id IN (?, 0)", "ASC"),
    }
    condition, order = conditions[table]
    parameters = () if table == 3 else (MIN_EDGE_ID,)
    for edge_id, source, target, kind, position in connection.execute(
        f"SELECT id, source_id, target_id, kind, position FROM edges WHERE {condition} ORDER BY id {order}",
        parameters,
    ):
        yield encode_catalog_row("edges", dict(zip(TABLES["edges"],
                                                   (edge_id, source, target, kind, position))))


def iter_catalog_snapshot(path, *, table_count=9):
    """Yield sorted provisional records from one read-only SQLite snapshot.

    Validation or encoding can fail after earlier records have been yielded.
    Close the iterator if it is not exhausted to release its read transaction.
    """
    with CatalogSnapshot(path, table_count=table_count) as snapshot:
        yield from snapshot.records()


def _encode_catalog_records(connection, *, table_count=9):
    values = connection.execute(
        "SELECT entry_function_id, language_version, library_id FROM metadata WHERE singleton = 1"
    ).fetchone()
    if values is None:
        raise ValueError("Missing singleton metadata")
    yield encode_catalog_row("metadata", dict(zip(TABLES["metadata"], (1, *values))))

    for node_id, kind, intention, activated in connection.execute(
        "SELECT id, kind, intention, activated FROM raw_nodes ORDER BY id"
    ):
        yield encode_catalog_row("raw_nodes", dict(zip(TABLES["raw_nodes"],
                                                       (node_id, kind, intention, activated))),
                                 table_count=table_count)

    yield from _edge_records(connection, 3)

    for node_id, value in connection.execute("SELECT node_id, value FROM integer_constants ORDER BY node_id"):
        yield encode_catalog_row("integer_constants", {"node_id": node_id, "value": value})
    for node_id, value in connection.execute("SELECT node_id, value FROM text_constants ORDER BY node_id"):
        yield encode_catalog_row("text_constants", {"node_id": node_id, "value": value})
    for node_id, external_id in connection.execute(
        "SELECT node_id, external_id FROM public_functions ORDER BY node_id"
    ):
        yield encode_catalog_row("public_functions", {"node_id": node_id, "external_id": external_id})
    for node_id, library_id, external_id, source, version in connection.execute(
        "SELECT local_node_id, library_id, external_id, source, bundle_version "
        "FROM library_imports ORDER BY local_node_id"
    ):
        yield encode_catalog_row("library_imports", dict(zip(
            TABLES["library_imports"], (node_id, library_id, external_id, source, version))))
    yield from _edge_records(connection, 8)
    yield from _edge_records(connection, 9)
    if table_count == 10:
        for node_id, value in connection.execute("SELECT node_id, value FROM bytes_constants ORDER BY node_id"):
            yield encode_catalog_row("bytes_constants", {"node_id": node_id, "value": value}, table_count=10)
