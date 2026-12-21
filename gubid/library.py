"""Manage numeric library identities, exports and local import bindings."""

from contextlib import closing
import sqlite3

from .database import _check_version, _uri
from .spec import NodeKind, REGISTRY, RESERVED_NODE_ID_MAX


def _positive(value, label):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError(f"{label} must be a positive signed 64-bit integer")


def set_library_id(path, library_id):
    _positive(library_id, "Library ID")
    with closing(sqlite3.connect(_uri(path, "rw"), uri=True)) as connection, connection:
        _check_version(connection)
        if not connection.execute(
            "UPDATE metadata SET library_id = ? WHERE singleton = 1", (library_id,)
        ).rowcount:
            raise ValueError("Missing metadata row")


def export_function(path, node_id, external_id):
    _positive(node_id, "Function node ID")
    _positive(external_id, "External function ID")
    with closing(sqlite3.connect(_uri(path, "rw"), uri=True)) as connection, connection:
        _check_version(connection)
        metadata = connection.execute(
            "SELECT library_id FROM metadata WHERE singleton = 1"
        ).fetchone()
        if metadata is None or metadata[0] is None:
            raise ValueError("Set the library ID before declaring exports")
        node = connection.execute(
            "SELECT kind, activated FROM raw_nodes WHERE id = ?", (node_id,)
        ).fetchone()
        if node != (NodeKind.FUNCTION_DEFINITION, 1):
            raise ValueError(f"Node {node_id} must be an active function definition")
        connection.execute(
            "INSERT INTO public_functions (node_id, external_id) VALUES (?, ?) "
            "ON CONFLICT(node_id) DO UPDATE SET external_id = excluded.external_id",
            (node_id, external_id),
        )


def bind_function(path, local_node_id, library_id, external_id, standard=False):
    """Bind a new or existing external-function node to a library's public ID."""
    for value, label in ((local_node_id, "Local node ID"), (library_id, "Library ID"),
                         (external_id, "External function ID")):
        _positive(value, label)
    if local_node_id <= RESERVED_NODE_ID_MAX:
        raise ValueError("Local node ID is in the reserved range")
    bundle_version = None
    if standard:
        from .stdlib import catalog
        data = catalog()
        found = any(
            item["library_id"] == library_id
            and external_id in {function["external_id"] for function in item["functions"]}
            for item in data["libraries"]
        )
        if not found:
            raise ValueError(f"Unknown standard library function {library_id}:{external_id}")
        bundle_version = data["bundle_version"]
    with closing(sqlite3.connect(_uri(path, "rw"), uri=True)) as connection, connection:
        _check_version(connection)
        metadata = connection.execute(
            "SELECT language_version FROM metadata WHERE singleton = 1"
        ).fetchone()
        if metadata is None or metadata[0] not in (1, REGISTRY["language_version"]):
            raise ValueError("Unknown language version; review the database before binding")
        existing = connection.execute(
            "SELECT kind FROM raw_nodes WHERE id = ?", (local_node_id,)
        ).fetchone()
        if existing is None:
            connection.execute(
                "INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                (local_node_id, NodeKind.EXTERNAL_FUNCTION),
            )
        elif existing[0] != NodeKind.EXTERNAL_FUNCTION:
            raise ValueError(f"Node {local_node_id} is not an external-function node")
        connection.execute(
            "INSERT INTO library_imports "
            "(local_node_id, library_id, external_id, source, bundle_version) "
            "VALUES (?, ?, ?, ?, ?)",
            (local_node_id, library_id, external_id, int(standard), bundle_version),
        )
        connection.execute(
            "UPDATE metadata SET language_version = ? WHERE singleton = 1",
            (REGISTRY["language_version"],),
        )


def library_info(path):
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        row = connection.execute(
            "SELECT library_id, language_version FROM metadata WHERE singleton = 1"
        ).fetchone()
        if row is None:
            raise ValueError("Missing metadata row")
        return {
            "library_id": row[0],
            "language_version": row[1],
            "exports": [
                {"local_node_id": node, "external_id": external}
                for node, external in connection.execute(
                    "SELECT node_id, external_id FROM public_functions ORDER BY node_id"
                )
            ],
            "imports": [
                {"local_node_id": node, "library_id": library_id, "external_id": external,
                 "source": "standard" if source else "external", "bundle_version": bundle}
                for node, library_id, external, source, bundle in connection.execute(
                    "SELECT local_node_id, library_id, external_id, source, bundle_version "
                    "FROM library_imports ORDER BY local_node_id"
                )
            ],
        }
