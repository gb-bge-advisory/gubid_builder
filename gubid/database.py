"""Create, migrate and structurally inspect experimental code databases."""

from contextlib import closing, contextmanager
from pathlib import Path
import re
import sqlite3


SCHEMA_VERSION = 7
DEFAULT_LANGUAGE_VERSION = 26
CONTAINMENT = 1
REFERENCE = 2
PROFILES = ("draft", "executable", "library")

NODE_TABLE = """
CREATE TABLE raw_nodes (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    kind INTEGER NOT NULL CHECK (typeof(kind) = 'integer'),
    intention TEXT NOT NULL DEFAULT '' CHECK (typeof(intention) = 'text'),
    activated INTEGER NOT NULL DEFAULT 1 CHECK (activated IN (0, 1))
)
"""
EDGE_TABLE = """
CREATE TABLE edges (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL CHECK (typeof(source_id) = 'integer' AND source_id >= 0),
    target_id INTEGER NOT NULL CHECK (typeof(target_id) = 'integer' AND target_id > 0),
    kind INTEGER NOT NULL CHECK (kind IN (1, 2)),
    position INTEGER NOT NULL DEFAULT 0 CHECK (typeof(position) = 'integer'),
    CHECK (source_id != 0 OR kind = 1)
)
"""
INTEGER_CONSTANT_TABLE = """
CREATE TABLE integer_constants (
    node_id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL CHECK (typeof(value) = 'integer')
)
"""
TEXT_CONSTANT_TABLE = """
CREATE TABLE text_constants (
    node_id INTEGER PRIMARY KEY,
    value TEXT NOT NULL CHECK (typeof(value) = 'text')
)
"""
BYTES_CONSTANT_TABLE = """
CREATE TABLE bytes_constants (
    node_id INTEGER PRIMARY KEY,
    value BLOB NOT NULL CHECK (typeof(value) = 'blob')
)
"""
IMPORT_TABLE = """
CREATE TABLE library_imports (
    local_node_id INTEGER PRIMARY KEY,
    library_id INTEGER NOT NULL CHECK (typeof(library_id) = 'integer' AND library_id > 0),
    external_id INTEGER NOT NULL CHECK (typeof(external_id) = 'integer' AND external_id > 0),
    source INTEGER NOT NULL DEFAULT 0 CHECK (source IN (0, 1)),
    bundle_version INTEGER CHECK (
        (source = 0 AND bundle_version IS NULL) OR
        (source = 1 AND typeof(bundle_version) = 'integer' AND bundle_version > 0)
    )
)
"""

SCHEMA = f"""
CREATE TABLE metadata (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    entry_function_id INTEGER CHECK (
        entry_function_id IS NULL OR typeof(entry_function_id) = 'integer'
    ),
    language_version INTEGER CHECK (
        language_version IS NULL OR typeof(language_version) = 'integer'
    ),
    library_id INTEGER CHECK (
        library_id IS NULL OR (typeof(library_id) = 'integer' AND library_id > 0)
    )
);
INSERT INTO metadata (singleton, entry_function_id, language_version)
VALUES (1, NULL, {DEFAULT_LANGUAGE_VERSION});
CREATE TABLE public_functions (
    node_id INTEGER PRIMARY KEY,
    external_id INTEGER CHECK (
        external_id IS NULL OR (typeof(external_id) = 'integer' AND external_id > 0)
    )
);
CREATE UNIQUE INDEX public_external_id ON public_functions (external_id);
{NODE_TABLE};
{EDGE_TABLE};
{INTEGER_CONSTANT_TABLE};
{TEXT_CONSTANT_TABLE};
{BYTES_CONSTANT_TABLE};
{IMPORT_TABLE};
CREATE INDEX edges_source ON edges (source_id, kind, position, id);
CREATE INDEX edges_target ON edges (target_id);
PRAGMA user_version = {SCHEMA_VERSION};
"""


def _uri(path, mode):
    return Path(path).resolve().as_uri() + f"?mode={mode}"


@contextmanager
def _writing(target):
    """A writable connection for a database path, or the caller's open transaction."""
    if isinstance(target, sqlite3.Connection):
        yield target
    else:
        with closing(sqlite3.connect(_uri(target, "rw"), uri=True)) as connection, connection:
            yield connection


def initialize(path):
    """Create a new database; never replace an existing file."""
    path = Path(path)
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(SCHEMA)


def migrate(path):
    """Atomically upgrade version 1 through 6 to the current prototype schema."""
    with closing(sqlite3.connect(_uri(path, "rw"), uri=True)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == SCHEMA_VERSION:
                connection.rollback()
                return False
            if version not in (1, 2, 3, 4, 5, 6):
                raise ValueError(f"Unsupported database schema version: {version}")
            if version == 1:
                _migrate_v1(connection)
            if version in (1, 2):
                connection.execute(
                    "ALTER TABLE metadata ADD COLUMN language_version INTEGER "
                    "CHECK (language_version IS NULL OR typeof(language_version) = 'integer')"
                )
                connection.execute(INTEGER_CONSTANT_TABLE)
            if version in (1, 2, 3):
                connection.execute(
                    "ALTER TABLE metadata ADD COLUMN library_id INTEGER CHECK "
                    "(library_id IS NULL OR (typeof(library_id) = 'integer' AND library_id > 0))"
                )
                connection.execute(
                    "ALTER TABLE public_functions ADD COLUMN external_id INTEGER CHECK "
                    "(external_id IS NULL OR (typeof(external_id) = 'integer' AND external_id > 0))"
                )
                connection.execute(
                    "CREATE UNIQUE INDEX public_external_id ON public_functions (external_id)"
                )
                connection.execute(IMPORT_TABLE)
            elif version == 4:
                connection.execute(
                    "ALTER TABLE library_imports ADD COLUMN source INTEGER NOT NULL DEFAULT 0 "
                    "CHECK (source IN (0, 1))"
                )
                connection.execute(
                    "ALTER TABLE library_imports ADD COLUMN bundle_version INTEGER CHECK "
                    "((source = 0 AND bundle_version IS NULL) OR "
                    "(source = 1 AND typeof(bundle_version) = 'integer' AND bundle_version > 0))"
                )
            if version <= 5:
                connection.execute(TEXT_CONSTANT_TABLE)
            connection.execute(BYTES_CONSTANT_TABLE)
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
    return True


def _migrate_v1(connection):
    columns = {row[1] for row in connection.execute("PRAGMA table_info(raw_nodes)")}
    if columns != {"id", "kind", "parent_id", "sibling_order", "intention", "activated"}:
        raise ValueError("Cannot migrate a modified version-1 raw_nodes table")
    extras = connection.execute(
        "SELECT name FROM sqlite_master WHERE tbl_name = 'raw_nodes' "
        "AND type IN ('index', 'trigger') AND sql IS NOT NULL"
    ).fetchall()
    if extras:
        raise ValueError("Cannot migrate raw_nodes with custom indexes or triggers")
    for name, sql in connection.execute(
        "SELECT name, sql FROM sqlite_master WHERE name != 'raw_nodes' AND sql IS NOT NULL"
    ):
        if re.search(r"\braw_nodes\b", sql, re.IGNORECASE):
            raise ValueError(f"Cannot migrate custom schema object: {name}")
    connection.execute("ALTER TABLE raw_nodes RENAME TO raw_nodes_v1")
    connection.execute(NODE_TABLE)
    connection.execute(EDGE_TABLE)
    connection.execute(
        "INSERT INTO raw_nodes (id, kind, intention, activated) "
        "SELECT id, kind, intention, activated FROM raw_nodes_v1"
    )
    connection.execute(
        "INSERT INTO edges (source_id, target_id, kind, position) "
        "SELECT parent_id, id, ?, sibling_order FROM raw_nodes_v1 ORDER BY id",
        (CONTAINMENT,),
    )
    connection.execute("DROP TABLE raw_nodes_v1")
    connection.execute("CREATE INDEX edges_source ON edges (source_id, kind, position, id)")
    connection.execute("CREATE INDEX edges_target ON edges (target_id)")


def _check_version(connection):
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version != SCHEMA_VERSION:
        raise ValueError(f"Unsupported database schema version: {version}")


def _graph_edges(path, node_id, incoming, kind, max_edges):
    if (type(node_id) is not int or not (1 if incoming else 0) <= node_id < 2**63 or
            (kind is not None and (type(kind) is not int or kind not in (1, 2))) or
            (max_edges is not None and (type(max_edges) is not int or not 0 <= max_edges < 2**63))):
        raise ValueError("Invalid graph edge query")
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        if node_id != 0 and not connection.execute(
            "SELECT 1 FROM raw_nodes WHERE id = ?", (node_id,)
        ).fetchone():
            raise ValueError(f"Node {node_id} does not exist")
        endpoint = "source_id" if incoming else "target_id"
        column = "target_id" if incoming else "source_id"
        ordering = "source_id, position, id" if incoming else "position, id"
        query = f"SELECT id, {endpoint}, kind, position FROM edges WHERE {column} = ?"
        parameters = [node_id]
        if kind is not None:
            query += " AND kind = ?"
            parameters.append(kind)
        query += f" ORDER BY {ordering}"
        if max_edges is not None:
            query += " LIMIT ?"
            parameters.append(min(max_edges + 1, 2**63 - 1))
        rows = connection.execute(query, parameters).fetchall()
        if max_edges is not None and len(rows) > max_edges:
            raise ValueError("Graph edge result exceeds limit")
        return [dict(zip(("id", endpoint, "kind", "position"), row)) for row in rows]


def outgoing_edges(path, source_id, *, kind=None, max_edges=None):
    """Return ordered outgoing edges from one read-only SQLite snapshot."""
    return _graph_edges(path, source_id, False, kind, max_edges)


def incoming_edges(path, target_id, *, kind=None, max_edges=None):
    """Return ordered incoming edges from one read-only SQLite snapshot."""
    return _graph_edges(path, target_id, True, kind, max_edges)


def _graph_edges_page_connection(connection, node_id, *, incoming, kind, max_results, cursor, max_scanned_edges):
    from .edge_page import edge_page, validate_edge_page, validate_edge_scan_limit

    cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
    validate_edge_scan_limit(max_scanned_edges)
    if node_id and not connection.execute(
            "SELECT 1 FROM raw_nodes WHERE id = ?", (node_id,)).fetchone():
        raise ValueError(f"Node {node_id} does not exist")
    endpoint = "source_id" if incoming else "target_id"
    column = "target_id" if incoming else "source_id"
    ordering = ("source_id", "position", "id") if incoming else ("position", "id")
    query = f"SELECT id, {endpoint}, kind, position FROM edges WHERE {column} = ?"
    parameters = [node_id]
    if kind is not None and max_scanned_edges is None:
        query += " AND kind = ?"
        parameters.append(kind)
    if cursor is not None:
        query += f" AND ({', '.join(ordering)}) >= ({', '.join('?' for _ in cursor)})"
        parameters.extend(cursor)
    query += f" ORDER BY {', '.join(ordering)} LIMIT ?"
    parameters.append(max_results + 1 if max_scanned_edges is None else min(max_scanned_edges + 1, 2**63 - 1))
    with closing(connection.execute(query, parameters)) as result:
        rows = (dict(zip(("id", endpoint, "kind", "position"), row)) for row in result)
        return edge_page(rows, incoming, kind, max_results, max_scanned_edges)


class GraphReadSnapshot:
    """Pinned SQLite read transaction for repeated graph pages."""

    def __init__(self, path):
        self._connection = sqlite3.connect(_uri(path, "ro"), uri=True)
        try:
            self._connection.execute("BEGIN")
            _check_version(self._connection)
            self._connection.execute("SELECT id FROM raw_nodes LIMIT 1").fetchone()
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self._connection is None:
            raise RuntimeError("Graph read snapshot is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def edges_page(self, node_id, *, incoming=False, kind=None, max_results, cursor=None, max_scanned_edges=None):
        if self._connection is None:
            raise RuntimeError("Graph read snapshot is closed")
        return _graph_edges_page_connection(self._connection, node_id, incoming=incoming, kind=kind,
                                            max_results=max_results, cursor=cursor, max_scanned_edges=max_scanned_edges)

    def nodes_page(self, *, lower=None, upper=None, kind=None, activated=None, intention=None,
                   max_results, max_scanned_nodes=None):
        from .node_search import search_nodes_connection

        if self._connection is None:
            raise RuntimeError("Graph read snapshot is closed")
        return search_nodes_connection(self._connection, lower=lower, upper=upper, kind=kind,
                                       activated=activated, intention=intention, max_results=max_results,
                                       max_scanned_nodes=max_scanned_nodes)


def graph_edges_page(path, node_id, *, incoming=False, kind=None, max_results, cursor=None, max_scanned_edges=None):
    """Return one ordered edge page and the inclusive first-unread cursor."""
    from .edge_page import validate_edge_page, validate_edge_scan_limit

    validate_edge_page(node_id, incoming, kind, max_results, cursor)
    validate_edge_scan_limit(max_scanned_edges)
    with GraphReadSnapshot(path) as snapshot:
        return snapshot.edges_page(node_id, incoming=incoming, kind=kind, max_results=max_results, cursor=cursor,
                                   max_scanned_edges=max_scanned_edges)


def _validate_connection(connection, profile):
    nodes = {row[0] for row in connection.execute("SELECT id FROM raw_nodes")}
    metadata = connection.execute(
        "SELECT entry_function_id FROM metadata WHERE singleton = 1"
    ).fetchone()
    exports = [row[0] for row in connection.execute("SELECT node_id FROM public_functions")]
    edges = list(connection.execute(
        "SELECT id, source_id, target_id, kind FROM edges ORDER BY id"
    ))
    issues = []
    if metadata is None:
        issues.append("Missing metadata row")
    elif metadata[0] is None and profile == "executable":
        issues.append("Executable requires an entry function")
    elif metadata[0] is not None and metadata[0] not in nodes:
        issues.append(f"Entry function {metadata[0]} does not exist")
    for node_id in sorted(exports):
        if node_id not in nodes:
            issues.append(f"Public function {node_id} does not exist")
    for (node_id,) in connection.execute("SELECT node_id FROM integer_constants ORDER BY node_id"):
        if node_id not in nodes:
            issues.append(f"Integer constant references missing node {node_id}")
    for (node_id,) in connection.execute("SELECT node_id FROM text_constants ORDER BY node_id"):
        if node_id not in nodes:
            issues.append(f"Text constant references missing node {node_id}")
    for (node_id,) in connection.execute("SELECT node_id FROM bytes_constants ORDER BY node_id"):
        if node_id not in nodes:
            issues.append(f"Bytes constant references missing node {node_id}")
    for (node_id,) in connection.execute(
        "SELECT local_node_id FROM library_imports ORDER BY local_node_id"
    ):
        if node_id not in nodes:
            issues.append(f"Library import references missing node {node_id}")

    adjacency = {node: [] for node in nodes}
    for edge_id, source, target, kind in edges:
        if source != 0 and source not in nodes:
            issues.append(f"Edge {edge_id} has missing source {source}")
        if target not in nodes:
            issues.append(f"Edge {edge_id} has missing target {target}")
        if kind == CONTAINMENT and source in nodes and target in nodes:
            adjacency[source].append(target)

    # Iterative depth-first traversal avoids recursion limits for large graphs.
    state = {}
    cycles = set()
    for start in sorted(nodes):
        if start in state:
            continue
        path_nodes = [start]
        positions = {start: 0}
        state[start] = 1
        stack = [(start, iter(sorted(adjacency[start])))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                state[node] = 2
                positions.pop(node)
                path_nodes.pop()
            elif state.get(child) == 1:
                cycles.add(tuple(sorted(path_nodes[positions[child]:])))
            elif child not in state:
                state[child] = 1
                positions[child] = len(path_nodes)
                path_nodes.append(child)
                stack.append((child, iter(sorted(adjacency[child]))))
    for cycle in sorted(cycles):
        issues.append("Containment cycle involving nodes: " + ", ".join(map(str, cycle)))
    return issues


def validate(path, profile="draft"):
    """Return structural diagnostics, not a semantic validity verdict."""
    if profile not in PROFILES:
        raise ValueError(f"Unknown validation profile: {profile}")
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        try:
            _check_version(connection)
        except ValueError as error:
            return [str(error)]
        return _validate_connection(connection, profile)
