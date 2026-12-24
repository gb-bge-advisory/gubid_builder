"""Experimental two-level composite adjacency tree reference operations."""

from .adjacency_key import incoming_key, outgoing_key
from .adjacency_leaf import (HEADER_SIZE, INCOMING, KEY_SIZES, OUTGOING, PAGE_SIZE,
                             delete_leaf, empty_leaf, insert_leaf, read_leaf, split_leaf)
from .adjacency_root import delete_root, insert_root, read_root, route_root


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


def insert_tree(root, leaves, key, new_child=None):
    """Insert into a private tree view, optionally using one supplied free child ID.

    Return (root, leaves, inserted, used_child). A supplied ID must be positive
    and absent from the existing tree even when it is not needed. An empty
    tree or full leaf requires this ID; the caller owns its allocation. Inputs
    are not mutated, including when a full routing page prevents a split.
    """
    validate_tree(root, leaves)
    kind, entries = read_root(root)
    if new_child is not None and (type(new_child) is not int or
                                  not 1 <= new_child < 2**63 or new_child in leaves):
        raise ValueError("Invalid or already used adjacency child page ID")
    child = route_root(root, key)
    if child is None:
        if new_child is None:
            raise ValueError("An adjacency child page ID is required")
        page, _ = insert_leaf(empty_leaf(kind), key)
        return insert_root(root, key, new_child), {new_child: page}, True, new_child

    page = leaves[child]
    _, keys = read_leaf(page)
    if key in keys:
        return root, leaves, False, None
    if len(keys) < (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]:
        updated, _ = insert_leaf(page, key)
        result = dict(leaves)
        result[child] = updated
        if key < keys[0]:
            root, _ = delete_root(root, keys[0])
            root = insert_root(root, key, child)
        return root, result, True, None

    if new_child is None:
        raise ValueError("An adjacency child page ID is required for a split")
    if len(entries) == (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8):
        raise ValueError("Adjacency routing page is full")
    left, right = split_leaf(page, len(keys) // 2)
    _, right_keys = read_leaf(right)
    if key < right_keys[0]:
        left, _ = insert_leaf(left, key)
    else:
        right, _ = insert_leaf(right, key)
    _, left_keys = read_leaf(left)
    _, right_keys = read_leaf(right)
    if left_keys[0] != keys[0]:
        root, _ = delete_root(root, keys[0])
        root = insert_root(root, left_keys[0], child)
    root = insert_root(root, right_keys[0], new_child)
    result = dict(leaves)
    result[child], result[new_child] = left, right
    return root, result, True, new_child


def delete_tree(root, leaves, key):
    """Return (root, leaves, deleted, released_child) after a private-copy delete.

    An emptied leaf is removed from the supplied view and its ID is returned
    for the caller to reclaim. Nonempty underfull leaves are not merged.
    """
    validate_tree(root, leaves)
    child = route_root(root, key)
    if child is None:
        return root, leaves, False, None
    page = leaves[child]
    _, keys = read_leaf(page)
    updated, deleted = delete_leaf(page, key)
    if not deleted:
        return root, leaves, False, None
    _, remaining = read_leaf(updated)
    result = dict(leaves)
    if not remaining:
        root, _ = delete_root(root, keys[0])
        del result[child]
        return root, result, True, child
    result[child] = updated
    if keys[0] != remaining[0]:
        root, _ = delete_root(root, keys[0])
        root = insert_root(root, remaining[0], child)
    return root, result, True, None


def validate_indexes(out_root, out_leaves, in_root, in_leaves, edges, *, max_edges):
    """Compare explicit outgoing and incoming trees with bounded primary rows.

    Every row supplies id, source_id, target_id and position. This validates
    the supplied views, not their storage ownership or transactional snapshot.
    """
    if type(max_edges) is not int or max_edges < 0:
        raise ValueError("Invalid adjacency edge limit")
    validate_tree(out_root, out_leaves)
    validate_tree(in_root, in_leaves)
    out_kind, out_entries = read_root(out_root)
    in_kind, in_entries = read_root(in_root)
    if out_kind != OUTGOING or in_kind != INCOMING:
        raise ValueError("Adjacency index directions are incorrect")
    expected_out, expected_in, ids = set(), set(), set()
    for row in edges:
        if len(ids) == max_edges:
            raise ValueError("Adjacency edge limit exceeded")
        if type(row) is not dict or not {"id", "source_id", "target_id", "position"} <= row.keys():
            raise ValueError("Invalid primary edge row")
        edge, source, target, position = (row["id"], row["source_id"], row["target_id"], row["position"])
        out_key = outgoing_key(source, position, edge)
        in_key = incoming_key(target, source, position, edge)
        if edge in ids:
            raise ValueError("Duplicate primary edge ID")
        ids.add(edge)
        expected_out.add(out_key)
        expected_in.add(in_key)
    actual_out = {key for _, child in out_entries for key in read_leaf(out_leaves[child])[1]}
    actual_in = {key for _, child in in_entries for key in read_leaf(in_leaves[child])[1]}
    if actual_out != expected_out or actual_in != expected_in:
        raise ValueError("Adjacency indexes do not match primary edges")
    return len(ids)


def stage_indexed_edge(out_root, out_leaves, in_root, in_leaves, rows, edge_id, replacement,
                       *, out_child=None, in_child=None, max_edges):
    """Stage one primary-edge put or delete and both indexes in private copies.

    The row mapping is keyed by edge ID; replacement is a row or None for
    deletion. Optional child IDs must be unused in both input trees. An emptied
    leaf may be reused within its own index. Return updated roots, mappings and
    rows followed by the sets of newly used and released child IDs. This is
    neither an allocator nor a persistent transaction.
    """
    if type(rows) is not dict or any(type(edge) is not int or type(row) is not dict or
                                     type(row.get("id")) is not int or row["id"] != edge
                                     for edge, row in rows.items()):
        raise ValueError("Invalid primary edge mapping")
    if type(edge_id) is not int or not -(2**63) <= edge_id < 2**63:
        raise ValueError("Invalid primary edge ID")
    if replacement is not None and (type(replacement) is not dict or
                                    type(replacement.get("id")) is not int or replacement["id"] != edge_id):
        raise ValueError("Invalid replacement edge row")
    validate_indexes(out_root, out_leaves, in_root, in_leaves, rows.values(), max_edges=max_edges)
    occupied = set(out_leaves) | set(in_leaves)
    if set(out_leaves) & set(in_leaves):
        raise ValueError("Adjacency indexes share a child page")
    candidates = [child for child in (out_child, in_child) if child is not None]
    if (any(type(child) is not int or not 1 <= child < 2**63 or child in occupied for child in candidates)
            or len(set(candidates)) != len(candidates)):
        raise ValueError("Invalid or shared adjacency child page candidate")
    old = rows.get(edge_id)
    if replacement is not None:
        if old is None and len(rows) >= max_edges:
            raise ValueError("Adjacency edge limit exceeded")
        try:
            new_out = outgoing_key(replacement["source_id"], replacement["position"], edge_id)
            new_in = incoming_key(replacement["target_id"], replacement["source_id"],
                                  replacement["position"], edge_id)
        except KeyError as error:
            raise ValueError("Invalid replacement edge row") from error
    else:
        new_out = new_in = None
    old_out = (outgoing_key(old["source_id"], old["position"], edge_id) if old is not None else None)
    old_in = (incoming_key(old["target_id"], old["source_id"], old["position"], edge_id)
              if old is not None else None)
    allocated, released = set(), set()

    def stage(root, leaves, previous, current, candidate):
        if previous == current:
            return root, leaves
        freed = None
        if previous is not None:
            root, leaves, deleted, freed = delete_tree(root, leaves, previous)
            if not deleted:
                raise ValueError("Adjacency index is missing the previous key")
        if current is not None:
            available = freed if freed is not None else candidate
            root, leaves, inserted, used = insert_tree(root, leaves, current, available)
            if not inserted:
                raise ValueError("Adjacency index already contains the replacement key")
            if used == freed:
                freed = None
            elif used is not None:
                allocated.add(used)
        if freed is not None:
            released.add(freed)
        return root, leaves

    out_root, out_leaves = stage(out_root, out_leaves, old_out, new_out, out_child)
    in_root, in_leaves = stage(in_root, in_leaves, old_in, new_in, in_child)
    updated = {edge: dict(row) for edge, row in rows.items()}
    if replacement is None:
        updated.pop(edge_id, None)
    else:
        updated[edge_id] = dict(replacement)
    return out_root, out_leaves, in_root, in_leaves, updated, allocated, released
