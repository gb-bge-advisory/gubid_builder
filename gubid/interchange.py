"""Deterministic JSON interchange for version-3 prototype databases."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .database import SCHEMA, SCHEMA_VERSION, _check_version, _uri


FORMAT = "gubid-code-database"
FORMAT_VERSION = 1
TABLES = {
    "metadata": ("singleton", "entry_function_id", "language_version"),
    "public_functions": ("node_id",),
    "raw_nodes": ("id", "kind", "intention", "activated"),
    "edges": ("id", "source_id", "target_id", "kind", "position"),
    "integer_constants": ("node_id", "value"),
}
ORDER = {
    "metadata": "singleton",
    "public_functions": "node_id",
    "raw_nodes": "id",
    "edges": "id",
    "integer_constants": "node_id",
}


def export_json(path):
    """Return canonical JSON for one consistent database snapshot."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        document = {
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "schema_version": SCHEMA_VERSION,
        }
        for table, columns in TABLES.items():
            rows = connection.execute(
                f"SELECT {', '.join(columns)} FROM {table} ORDER BY {ORDER[table]}"
            )
            document[table] = [dict(zip(columns, row)) for row in rows]
    return json.dumps(document, indent=2, ensure_ascii=True, sort_keys=True) + "\n"


def import_json(path, text):
    """Create a new database from JSON without overwriting existing files."""
    document = json.loads(text)
    if not isinstance(document, dict):
        raise ValueError("Invalid interchange document fields")
    keys = {"format", "format_version", "schema_version", *TABLES}
    if type(document.get("schema_version")) is int and document["schema_version"] == 2:
        if set(document) != keys - {"integer_constants"}:
            raise ValueError("Invalid interchange document fields")
        document["integer_constants"] = []
        document["schema_version"] = SCHEMA_VERSION
        if not isinstance(document["metadata"], list):
            raise ValueError("metadata must be a list")
        for row in document["metadata"]:
            if not isinstance(row, dict) or set(row) != {"singleton", "entry_function_id"}:
                raise ValueError("Invalid metadata row")
            row["language_version"] = None
    elif set(document) != keys:
        raise ValueError("Invalid interchange document fields")
    if (
        document["format"] != FORMAT
        or type(document["format_version"]) is not int
        or document["format_version"] != FORMAT_VERSION
        or type(document["schema_version"]) is not int
        or document["schema_version"] != SCHEMA_VERSION
    ):
        raise ValueError("Unsupported interchange format or schema version")

    with closing(sqlite3.connect(":memory:")) as source:
        source.executescript(SCHEMA)
        source.execute("DELETE FROM metadata")
        for table, columns in TABLES.items():
            rows = document[table]
            if not isinstance(rows, list):
                raise ValueError(f"{table} must be a list")
            for row in rows:
                if not isinstance(row, dict) or set(row) != set(columns):
                    raise ValueError(f"Invalid {table} row")
                for column in columns:
                    value = row[column]
                    if column == "intention":
                        valid = isinstance(value, str)
                    elif table == "metadata" and column in (
                        "entry_function_id", "language_version"
                    ) and value is None:
                        valid = True
                    else:
                        valid = type(value) is int and -(2**63) <= value < 2**63
                    if not valid:
                        raise ValueError(f"Invalid value for {table}.{column}")
                placeholders = ", ".join("?" for _ in columns)
                source.execute(
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
                    tuple(row[column] for column in columns),
                )
        source.commit()
        destination = Path(path)
        with destination.open("xb"):
            pass
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)
