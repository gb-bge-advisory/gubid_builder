"""Shared validation and ordering for graph edge pagination."""


def validate_edge_page(node_id, incoming, kind, max_results, cursor):
    if (type(incoming) is not bool or type(node_id) is not int or
            not (1 if incoming else 0) <= node_id < 2**63 or
            (kind is not None and (type(kind) is not int or kind not in (1, 2))) or
            type(max_results) is not int or not 1 <= max_results < 2**63 - 1):
        raise ValueError("Invalid graph edge page query")
    if cursor is None:
        return None
    if (not isinstance(cursor, (tuple, list)) or len(cursor) != (3 if incoming else 2) or
            any(type(value) is not int or not -(2**63) <= value < 2**63 for value in cursor) or
            (incoming and cursor[0] < 0)):
        raise ValueError("Invalid graph edge page cursor")
    return tuple(cursor)


def edge_page_key(row, incoming):
    if incoming:
        return row["source_id"], row["position"], row["id"]
    return row["position"], row["id"]
