"""Create and structurally inspect the experimental code database."""

from contextlib import closing
import sqlite3
from pathlib import Path


SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE metadata (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    entry_function_id INTEGER
);
INSERT INTO metadata (singleton, entry_function_id) VALUES (1, NULL);
CREATE TABLE public_functions (
    node_id INTEGER PRIMARY KEY
);
CREATE TABLE raw_nodes (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    kind INTEGER NOT NULL,
    parent_id INTEGER NOT NULL DEFAULT 0 CHECK (parent_id >= 0),
    sibling_order INTEGER NOT NULL DEFAULT 0,
    intention TEXT NOT NULL DEFAULT '',
    activated INTEGER NOT NULL DEFAULT 1 CHECK (activated IN (0, 1))
);
PRAGMA user_version = 1;
"""


def initialize(path):
    """Create a new database; never replace an existing file."""
    path = Path(path)
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(SCHEMA)


def validate(path):
    """Return structural diagnostics, not a semantic validity verdict."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection, connection:
        connection.execute("BEGIN")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            return [f"Unsupported database schema version: {version}"]
        nodes = dict(connection.execute("SELECT id, parent_id FROM raw_nodes"))
        metadata = connection.execute(
            "SELECT entry_function_id FROM metadata WHERE singleton = 1"
        ).fetchone()
        exports = [
            row[0] for row in connection.execute("SELECT node_id FROM public_functions")
        ]

    issues = []
    if metadata is None:
        issues.append("Missing metadata row")
    elif metadata[0] is not None and metadata[0] not in nodes:
        issues.append(f"Entry function {metadata[0]} does not exist")
    for node_id in sorted(exports):
        if node_id not in nodes:
            issues.append(f"Public function {node_id} does not exist")
    for node_id, parent_id in sorted(nodes.items()):
        if parent_id != 0 and parent_id not in nodes:
            issues.append(f"Node {node_id} has missing parent {parent_id}")

    visited = set()
    for node_id in sorted(nodes):
        path_nodes = []
        positions = {}
        current = node_id
        while current in nodes and current not in visited:
            if current in positions:
                cycle = sorted(path_nodes[positions[current]:])
                issues.append(
                    "Containment cycle involving nodes: "
                    + ", ".join(str(item) for item in cycle)
                )
                break
            positions[current] = len(path_nodes)
            path_nodes.append(current)
            current = nodes[current]
        visited.update(path_nodes)
    return issues
