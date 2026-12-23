"""Read-only sizing and compatibility checks for the experimental shared catalog."""

from contextlib import closing
import sqlite3

from .database import _check_version, _uri, _validate_connection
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


def migration_preflight(path):
    """Report necessary checks and lower bounds, without migrating or changing SQLite."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        return _preflight(connection)


def _preflight(connection):
    _check_version(connection)
    issues = _validate_connection(connection, "draft")
    tables = {
        table: {"name": name, "records": 0, "leaf_bytes": 0, "overflow_pages": 0}
        for table, name in TABLE_NAMES.items()
    }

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
    for _, in connection.execute("SELECT node_id FROM public_functions"):
        add(6, 24)
    for _, in connection.execute("SELECT local_node_id FROM library_imports"):
        add(7, 40)

    for table, expected in (("integer_constants", NodeKind.INTEGER_CONSTANT),
                            ("text_constants", NodeKind.TEXT_CONSTANT)):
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
        if leaves > ROUTING_CAPACITY:
            issues.append(f"Table {table} necessarily exceeds the single routing-page capacity")
    if pages > BITMAP_CAPACITY + 2:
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


def catalog_snapshot(path):
    """Encode an experimental catalog snapshot in memory without writing a destination."""
    return tuple(iter_catalog_snapshot(path))


def verify_catalog_snapshot(path, records):
    """Compare ordered supplied records with one SQLite snapshot, returning their count.

    The caller owns the supplied iterator. This checks encoded content, not
    the integrity or durability of the storage from which it was read.
    """
    with closing(iter_catalog_snapshot(path)) as expected:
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
    """A pinned SQLite read transaction for repeated migration record scans."""

    def __init__(self, path):
        self._connection = sqlite3.connect(_uri(path, "ro"), uri=True)
        try:
            self._connection.execute("BEGIN")
            self.report = _preflight(self._connection)
            if self.report["issues"]:
                raise ValueError("; ".join(self.report["issues"]))
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self._connection is None:
            raise RuntimeError("Catalog snapshot is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def records(self):
        if self._connection is None:
            raise RuntimeError("Catalog snapshot is closed")
        return _encode_catalog_records(self._connection)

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
        edge_sign, edge_mag = _signed(edge_id)
        position_sign, position_mag = _signed(position)
        if kind not in (1, 2) or (source == 0 and kind != 1):
            raise ValueError("Invalid edge kind")
        record = (b"GUBIDE01" + bytes((edge_sign, position_sign)) + bytes(6) + edge_mag +
                  _number(source) + _number(target, positive=True) + _number(kind) + position_mag)
        key = edge_id if table == 3 else -edge_id if table == 8 else 1 if edge_id == MIN_EDGE_ID else 2
        yield table, key, record


def iter_catalog_snapshot(path):
    """Yield sorted provisional records from one read-only SQLite snapshot.

    Validation or encoding can fail after earlier records have been yielded.
    Close the iterator if it is not exhausted to release its read transaction.
    """
    with CatalogSnapshot(path) as snapshot:
        yield from snapshot.records()


def _encode_catalog_records(connection):
    metadata = bytearray(b"GUBIDM01" + bytes(32))
    values = connection.execute(
        "SELECT entry_function_id, language_version, library_id FROM metadata WHERE singleton = 1"
    ).fetchone()
    if values is None:
        raise ValueError("Missing singleton metadata")
    for index, value in enumerate(values):
        if value is not None:
            if index == 2:
                _number(value, positive=True)
            sign, magnitude = _signed(value)
            metadata[8 + index], metadata[11 + index] = 1, sign
            metadata[16 + index * 8:24 + index * 8] = magnitude
    yield 1, 1, bytes(metadata)

    for node_id, kind, intention, activated in connection.execute(
        "SELECT id, kind, intention, activated FROM raw_nodes ORDER BY id"
    ):
        _number(node_id, positive=True)
        sign, magnitude = _signed(kind)
        if type(activated) is not int or activated not in (0, 1):
            raise ValueError("Invalid node activation")
        text = intention.encode("utf-8")
        record = b"GUBIDN01" + bytes((sign, activated)) + bytes(6) + magnitude + _number(len(text)) + text
        yield 2, node_id, record

    yield from _edge_records(connection, 3)

    for node_id, value in connection.execute("SELECT node_id, value FROM integer_constants ORDER BY node_id"):
        _number(node_id, positive=True)
        sign, magnitude = _signed(value)
        yield 4, node_id, b"GUBIDI01" + bytes((sign,)) + bytes(7) + magnitude
    for node_id, value in connection.execute("SELECT node_id, value FROM text_constants ORDER BY node_id"):
        _number(node_id, positive=True)
        text = value.encode("utf-8")
        yield 5, node_id, b"GUBIDT01" + _number(len(text)) + text
    for node_id, external_id in connection.execute(
        "SELECT node_id, external_id FROM public_functions ORDER BY node_id"
    ):
        _number(node_id, positive=True)
        if external_id is not None:
            _number(external_id, positive=True)
        sign, magnitude = _signed(external_id if external_id is not None else 0)
        yield 6, node_id, (b"GUBIDP01" + bytes((int(external_id is not None), sign)) +
                           bytes(6) + magnitude)
    for node_id, library_id, external_id, source, version in connection.execute(
        "SELECT local_node_id, library_id, external_id, source, bundle_version "
        "FROM library_imports ORDER BY local_node_id"
    ):
        _number(node_id, positive=True)
        if source not in (0, 1) or (source == 0 and version is not None) or (
                source == 1 and (type(version) is not int or version <= 0)):
            raise ValueError("Invalid import source or bundle version")
        yield 7, node_id, (b"GUBIDL01" + bytes((source, source)) + bytes(6) +
                           _number(library_id, positive=True) + _number(external_id, positive=True) +
                           _number(version if version is not None else 0))
    yield from _edge_records(connection, 8)
    yield from _edge_records(connection, 9)
