"""Deterministic JSON interchange for prototype databases."""

from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from .database import SCHEMA, SCHEMA_VERSION, _check_version, _uri


FORMAT = "gubid-code-database"
FORMAT_VERSION = 1
TABLES = {
    "metadata": ("singleton", "entry_function_id", "language_version", "library_id"),
    "public_functions": ("node_id", "external_id"),
    "raw_nodes": ("id", "kind", "intention", "activated"),
    "edges": ("id", "source_id", "target_id", "kind", "position"),
    "integer_constants": ("node_id", "value"),
    "text_constants": ("node_id", "value"),
    "bytes_constants": ("node_id", "value"),
    "library_imports": ("local_node_id", "library_id", "external_id", "source", "bundle_version"),
}
ORDER = {
    "metadata": "singleton",
    "public_functions": "node_id",
    "raw_nodes": "id",
    "edges": "id",
    "integer_constants": "node_id",
    "text_constants": "node_id",
    "bytes_constants": "node_id",
    "library_imports": "local_node_id",
}


def format_document(document):
    """Return the canonical text: one line per record, keys sorted."""
    def compact(value):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=True, sort_keys=True)

    members = []
    for key, value in sorted(document.items()):
        if isinstance(value, list) and value:
            rows = ",\n".join(f"    {compact(row)}" for row in value)
            members.append(f'  "{key}": [\n{rows}\n  ]')
        else:
            members.append(f'  "{key}": {compact(value)}')
    return "{\n" + ",\n".join(members) + "\n}\n"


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
            if table == "bytes_constants":
                for row in document[table]:
                    row["value"] = row["value"].hex()
    return format_document(document)


def import_json(path, text):
    """Create a new database from JSON without overwriting existing files."""
    document = json.loads(text)
    if not isinstance(document, dict):
        raise ValueError("Invalid interchange document fields")
    keys = {"format", "format_version", "schema_version", *TABLES}
    old_version = document.get("schema_version")
    if type(old_version) is int and old_version in (2, 3, 4, 5, 6):
        missing = ({"library_imports"} if old_version in (2, 3) else set()) | (
            {"integer_constants"} if old_version == 2 else set()
        ) | ({"text_constants"} if old_version <= 5 else set()) | {"bytes_constants"}
        if set(document) != keys - missing:
            raise ValueError("Invalid interchange document fields")
        if old_version == 2:
            document["integer_constants"] = []
        if old_version <= 5:
            document["text_constants"] = []
        document["bytes_constants"] = []
        if old_version in (2, 3):
            document["library_imports"] = []
        elif old_version == 4:
            if not isinstance(document["library_imports"], list):
                raise ValueError("library_imports must be a list")
            for row in document["library_imports"]:
                if not isinstance(row, dict) or set(row) != {
                    "local_node_id", "library_id", "external_id"
                }:
                    raise ValueError("Invalid library_imports row")
                row["source"] = 0
                row["bundle_version"] = None
        document["schema_version"] = SCHEMA_VERSION
        if old_version in (2, 3):
            if not isinstance(document["metadata"], list):
                raise ValueError("metadata must be a list")
            for row in document["metadata"]:
                old_columns = {"singleton", "entry_function_id"}
                if old_version == 3:
                    old_columns.add("language_version")
                if not isinstance(row, dict) or set(row) != old_columns:
                    raise ValueError("Invalid metadata row")
                if old_version == 2:
                    row["language_version"] = None
                row["library_id"] = None
            if not isinstance(document["public_functions"], list):
                raise ValueError("public_functions must be a list")
            for row in document["public_functions"]:
                if not isinstance(row, dict) or set(row) != {"node_id"}:
                    raise ValueError("Invalid public_functions row")
                row["external_id"] = None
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
                values = []
                for column in columns:
                    value = row[column]
                    if table == "bytes_constants" and column == "value":
                        valid = isinstance(value, str) and re.fullmatch(r"(?:[0-9a-fA-F]{2})*", value) is not None
                        if valid:
                            value = bytes.fromhex(value)
                    elif column == "intention" or (table == "text_constants" and column == "value"):
                        valid = isinstance(value, str)
                    elif value is None and (
                        (table == "metadata" and column in (
                            "entry_function_id", "language_version", "library_id"
                        ))
                        or (table == "public_functions" and column == "external_id")
                        or (table == "library_imports" and column == "bundle_version")
                    ):
                        valid = True
                    else:
                        valid = type(value) is int and -(2**63) <= value < 2**63
                    if not valid:
                        raise ValueError(f"Invalid value for {table}.{column}")
                    values.append(value)
                placeholders = ", ".join("?" for _ in columns)
                source.execute(
                    f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
                    values,
                )
        source.commit()
        destination = Path(path)
        with destination.open("xb"):
            pass
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)
