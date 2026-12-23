"""Shared filtering and pagination for structured node searches."""

from contextlib import closing


def validate_node_search(*, lower, upper, kind, activated, intention, max_results):
    for label, value in (("Lower bound", lower), ("Upper bound", upper)):
        if value is not None and (type(value) is not int or not 1 <= value < 2**63):
            raise ValueError(f"{label} must be a positive signed 64-bit integer")
    if kind is not None and (type(kind) is not int or not -(2**63) <= kind < 2**63):
        raise ValueError("Kind must be a signed 64-bit integer")
    if activated is not None and (type(activated) is not int or activated not in (0, 1)):
        raise ValueError("Activation filter must be 0 or 1")
    if intention is not None and not isinstance(intention, str):
        raise ValueError("Intention filter must be text")
    if type(max_results) is not int or not 1 <= max_results < 2**63:
        raise ValueError("Maximum results must be a positive signed 64-bit integer")


def node_search_page(records, *, kind, activated, intention, max_results):
    """Consume ordered rows through the first unread match and close the iterator."""
    rows = []
    with closing(records):
        for node in records:
            if ((kind is not None and node["kind"] != kind) or
                    (activated is not None and node["activated"] != activated) or
                    (intention is not None and intention not in node["intention"])):
                continue
            if len(rows) == max_results:
                return rows, node["id"]
            rows.append(node)
    return rows, None


def search_nodes_connection(connection, *, lower, upper, kind, activated, intention, max_results):
    """Search node summaries using a caller-owned read transaction."""
    validate_node_search(lower=lower, upper=upper, kind=kind, activated=activated,
                         intention=intention, max_results=max_results)
    query = "SELECT id, kind, intention, activated FROM raw_nodes WHERE 1=1"
    parameters = []
    for column, operator, value in (("id", ">=", lower), ("id", "<", upper),
                                    ("kind", "=", kind), ("activated", "=", activated)):
        if value is not None:
            query += f" AND {column} {operator} ?"
            parameters.append(value)
    query += " ORDER BY id"
    with closing(connection.execute(query, parameters)) as cursor:
        records = (dict(zip(("id", "kind", "intention", "activated"), row)) for row in cursor)
        return node_search_page(records, kind=kind, activated=activated, intention=intention,
                                max_results=max_results)
