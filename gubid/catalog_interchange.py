"""Convert provisional catalog records to validated canonical interchange."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from .database import SCHEMA, SCHEMA_VERSION
from .interchange import FORMAT, FORMAT_VERSION, ORDER, TABLES
from .migration import MIN_EDGE_ID, TABLE_NAMES, _check_table_count, _preflight, encode_catalog_row


def _uint(data):
    value = int.from_bytes(data, "little")
    if len(data) != 8 or value >= 2**63:
        raise ValueError("Invalid catalog integer")
    return value


def _signed(sign, data):
    if sign not in (0, 1):
        raise ValueError("Invalid catalog sign")
    magnitude = _uint(data)
    return -magnitude - 1 if sign else magnitude


def _header(data, magic, size, reserved):
    if len(data) != size or data[:8] != magic or any(data[i] for i in reserved):
        raise ValueError("Invalid catalog record header or length")


def _text(data, magic, header):
    if len(data) < header or data[:8] != magic or _uint(data[header - 8:header]) != len(data) - header:
        raise ValueError("Invalid catalog text record")
    try:
        return data[header:].decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("Invalid catalog UTF-8") from error


def decode_byte_constant_record(data):
    """Decode a provisional native byte record without interpreting it as text."""
    if (not isinstance(data, bytes) or len(data) < 16 or data[:8] != b"GUBIDB01"
            or _uint(data[8:16]) != len(data) - 16):
        raise ValueError("Invalid byte constant record")
    return data[16:]


def _decode(table, key, data):
    if table == 1:
        _header(data, b"GUBIDM01", 40, range(14, 16))
        if key != 1:
            raise ValueError("Invalid metadata key")
        values = []
        for index in range(3):
            flag, sign = data[8 + index], data[11 + index]
            value = _signed(sign, data[16 + index * 8:24 + index * 8])
            if flag not in (0, 1) or (flag == 0 and (sign != 0 or value != 0)):
                raise ValueError("Invalid nullable metadata field")
            values.append(value if flag else None)
        return "metadata", (key, *values)
    if table == 2:
        text = _text(data, b"GUBIDN01", 32)
        if any(data[10:16]) or data[9] not in (0, 1):
            raise ValueError("Invalid node record")
        return "raw_nodes", (key, _signed(data[8], data[16:24]), text, data[9])
    if table in (3, 8, 9):
        _header(data, b"GUBIDE01", 56, range(10, 16))
        edge = _signed(data[8], data[16:24])
        expected = key if table == 3 else -key if table == 8 else MIN_EDGE_ID if key == 1 else 0
        if edge != expected or (table == 9 and key not in (1, 2)):
            raise ValueError("Edge ID does not match catalog key")
        return "edges", (edge, _uint(data[24:32]), _uint(data[32:40]),
                         _uint(data[40:48]), _signed(data[9], data[48:56]))
    if table == 4:
        _header(data, b"GUBIDI01", 24, range(9, 16))
        return "integer_constants", (key, _signed(data[8], data[16:24]))
    if table == 5:
        return "text_constants", (key, _text(data, b"GUBIDT01", 16))
    if table == 10:
        return "bytes_constants", (key, decode_byte_constant_record(data))
    if table == 6:
        _header(data, b"GUBIDP01", 24, range(10, 16))
        flag, sign = data[8:10]
        external = _signed(sign, data[16:24])
        if flag not in (0, 1) or (flag == 0 and (sign != 0 or external != 0)):
            raise ValueError("Invalid nullable export field")
        return "public_functions", (key, external if flag else None)
    _header(data, b"GUBIDL01", 40, range(10, 16))
    source, presence = data[8:10]
    if source not in (0, 1) or presence != source:
        raise ValueError("Invalid import source")
    library, external, version = (_uint(data[offset:offset + 8]) for offset in (16, 24, 32))
    if source == 0 and version != 0:
        raise ValueError("Invalid absent import version")
    return "library_imports", (key, library, external, source, version if source else None)


def decode_catalog_record(table, key, data, *, table_count=9):
    """Decode one provisional physical catalog record into its structured row."""
    _check_table_count(table_count)
    if (type(table) is not int or (table not in TABLE_NAMES and not (table_count == 10 and table == 10)) or
            type(key) is not int or
            not 1 <= key < 2**63 or not isinstance(data, bytes)):
        raise ValueError("Invalid catalog record")
    name, values = _decode(table, key, data)
    row = dict(zip(TABLES[name], values))
    if encode_catalog_row(name, row, table_count=table_count) != (table, key, data):
        raise ValueError("Noncanonical catalog record")
    return name, row


def _load_records(connection, records, *, table_count=9, multi_bitmap=False, limits=True):
    _check_table_count(table_count)
    connection.executescript(SCHEMA)
    connection.execute("DELETE FROM metadata")
    try:
        for table, key, data in records:
            if (type(table) is not int or (table not in TABLE_NAMES and not (table_count == 10 and table == 10))
                    or type(key) is not int or not 1 <= key < 2**63):
                raise ValueError("Invalid catalog table or key")
            if not isinstance(data, bytes):
                raise ValueError("Catalog record must be bytes")
            name, row = _decode(table, key, data)
            columns = TABLES[name]
            placeholders = ", ".join("?" for _ in columns)
            connection.execute(f"INSERT INTO {name} ({', '.join(columns)}) VALUES ({placeholders})", row)
        report = _preflight(connection, table_count=table_count, multi_bitmap=multi_bitmap, limits=limits)
        if report["issues"]:
            raise ValueError("; ".join(report["issues"]))
        connection.commit()
    except sqlite3.IntegrityError as error:
        raise ValueError(f"Invalid catalog records: {error}") from error


def catalog_records_json(records, *, table_count=9):
    """Validate provisional records and return canonical SQLite interchange JSON.

    The input is an iterable of (physical table, key, record bytes). This is
    not a native database reader and materializes the result in memory.
    """
    with closing(sqlite3.connect(":memory:")) as connection:
        _load_records(connection, records, table_count=table_count)
        document = {"format": FORMAT, "format_version": FORMAT_VERSION, "schema_version": SCHEMA_VERSION}
        for name, columns in TABLES.items():
            rows = connection.execute(f"SELECT {', '.join(columns)} FROM {name} ORDER BY {ORDER[name]}")
            document[name] = [dict(zip(columns, row)) for row in rows]
            if name == "bytes_constants":
                for row in document[name]:
                    row["value"] = row["value"].hex()
        return json.dumps(document, indent=2, ensure_ascii=True, sort_keys=True) + "\n"


def write_catalog_sqlite(records, path, *, table_count=9, multi_bitmap=False, limits=True):
    """Publish a new SQLite database from validated records without replacement.

    The parent directory must be trusted and support same-filesystem hard
    links. This does not read a native catalog or promise crash durability.
    Multi-bitmap mode removes the single-bitmap capacity check, not routing
    or graph validation.
    """
    _check_table_count(table_count)
    destination = Path(path)
    with tempfile.TemporaryDirectory(prefix=".gubid-catalog-", dir=destination.parent) as temp:
        candidate = Path(temp) / "database.sqlite"
        with closing(sqlite3.connect(candidate)) as connection:
            _load_records(connection, records, table_count=table_count, multi_bitmap=multi_bitmap,
                          limits=limits)
        os.link(candidate, destination)
