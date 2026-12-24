"""Experimental two-level composite adjacency tree reference validation."""

from .adjacency_leaf import read_leaf
from .adjacency_root import read_root


def validate_tree(root, leaves):
    """Validate an explicit routing page and its complete child-page mapping.

    The page mapping is an isolated in-memory view, not an allocator or an
    authoritative database snapshot.
    """
    kind, entries = read_root(root)
    if (type(leaves) is not dict or any(type(child) is not int for child in leaves)
            or set(leaves) != {child for _, child in entries}):
        raise ValueError("Adjacency tree child pages do not match the routing page")
    total, previous = 0, None
    for minimum, child in entries:
        leaf_kind, keys = read_leaf(leaves[child])
        if leaf_kind != kind or not keys:
            raise ValueError("Adjacency tree child must be nonempty and of the routing direction")
        if keys[0] != minimum or (previous is not None and previous >= minimum):
            raise ValueError("Adjacency tree separator or child range is inconsistent")
        previous = keys[-1]
        total += len(keys)
    return {"children": len(entries), "keys": total}
