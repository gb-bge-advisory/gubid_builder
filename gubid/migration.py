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
