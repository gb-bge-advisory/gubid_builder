"""Find code an AI cannot understand from the database: poor or missing intentions."""

from contextlib import closing
import re
import sqlite3

from .database import _check_version, _uri
from .spec import NodeKind as K, RESERVED_NODE_ID_MAX

_FUNCTIONS = (K.FUNCTION_DEFINITION, K.EXTERNAL_FUNCTION)
_OWNERS = (*_FUNCTIONS, K.GHOST_FUNCTION)
_SIGNATURE = (K.ARGUMENT_DEFINITION, K.RETURN_DEFINITION)
_SIGNATURE_PARENTS = (K.ARGUMENT_DEFINITIONS_LIST, K.RETURN_DEFINITIONS_LIST, K.FUNCTION_PROTOTYPE,
                      *_OWNERS)
_NAMED = (*_FUNCTIONS, *_SIGNATURE, K.VARIABLE, K.AGGREGATE_TYPE, K.VARIANT_TYPE, K.RECORD_FIELD, K.EXCEPTION_TYPE)
# An operation number without its meaning.
_OPAQUE = re.compile(r"call [\w -]*?(function|operation|library) \d+(:\d+)?\.?", re.IGNORECASE)


def _owner(connection, node, kind):
    """Return the nearest containing function as (id, parameter position)."""
    seen, pending, position = {node}, [(node, None)], None
    for current, first_position in pending:
        for source, source_kind, edge_position in connection.execute(
                "SELECT e.source_id, n.kind, e.position FROM edges e JOIN raw_nodes n ON n.id = e.source_id "
                "WHERE e.target_id = ? ORDER BY e.source_id, e.position", (current,)):
            # Calls also reference definitions; only the signature leads to the owner.
            if kind in _SIGNATURE and source_kind not in _SIGNATURE_PARENTS:
                continue
            if current == node and source_kind in (K.ARGUMENT_DEFINITIONS_LIST, K.RETURN_DEFINITIONS_LIST):
                position = edge_position
            if source_kind in _OWNERS:
                return source, position
            if source not in seen:
                seen.add(source)
                pending.append((source, position))
    return None, position


def intention_gaps(path, *, lower=None, max_results=100):
    """List nodes above the reserved IDs whose intention does not explain them."""
    if type(max_results) is not int or max_results < 1:
        raise ValueError("Maximum results must be a positive integer")
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        marks = ",".join("?" * len(_NAMED))
        rows = connection.execute(
            f"SELECT id, kind, intention FROM raw_nodes WHERE id > ? AND kind IN ({marks}) ORDER BY id",
            (RESERVED_NODE_ID_MAX, *map(int, _NAMED))).fetchall()
        functions = {}
        for node, kind, intention in rows:
            if kind in _FUNCTIONS and intention.strip():
                functions.setdefault(intention.strip().casefold(), []).append(node)
        duplicates = {node for nodes in functions.values() if len(nodes) > 1 for node in nodes}
        found = []
        for node, kind, intention in rows:
            problem = ("missing" if not intention.strip()
                       else "opaque" if _OPAQUE.fullmatch(intention.strip())
                       else "duplicate" if node in duplicates else None)
            if problem:
                found.append((node, kind, intention, problem))
        page = [row for row in found if lower is None or row[0] >= lower]
        gaps = []
        for node, kind, intention, problem in page[:max_results]:
            entry = {"id": node, "kind": K(kind).name, "problem": problem, "intention": intention}
            if kind in (*_SIGNATURE, K.VARIABLE):
                owner, position = _owner(connection, node, kind)
                if owner is not None:
                    entry["function"] = {"id": owner, "intention": connection.execute(
                        "SELECT intention FROM raw_nodes WHERE id = ?", (owner,)).fetchone()[0]}
                if position is not None:
                    entry["position"] = position
            gaps.append(entry)
    return {"format": "gubid-intention-gaps", "version": 1, "total": len(found), "gaps": gaps,
            "next_lower": page[max_results][0] if len(page) > max_results else None}
