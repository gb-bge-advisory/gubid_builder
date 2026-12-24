"""Experimental canonical fixed-page adjacency leaf reference model.

This is not part of the rooted catalog format or a transactional tree.
"""

from bisect import bisect_left

from .adjacency_key import decode_incoming_key, decode_outgoing_key


PAGE_SIZE = 4096
HEADER_SIZE = 16
MAGIC = b"GUBIDA01"
OUTGOING = 1
INCOMING = 2
KEY_SIZES = {OUTGOING: 24, INCOMING: 32}


def _kind(kind):
    if type(kind) is not int or kind not in KEY_SIZES:
        raise ValueError("Invalid adjacency leaf kind")
    return KEY_SIZES[kind]


def _key(kind, key):
    _kind(kind)
    if kind == OUTGOING:
        decode_outgoing_key(key)
    else:
        decode_incoming_key(key)


def empty_leaf(kind):
    """Create one canonical empty page of the requested index kind."""
    _kind(kind)
    return MAGIC + bytes((kind,)) + bytes(PAGE_SIZE - len(MAGIC) - 1)


def read_leaf(page):
    """Validate a canonical page and return its kind and ordered keys."""
    if type(page) is not bytes or len(page) != PAGE_SIZE or page[:8] != MAGIC:
        raise ValueError("Invalid adjacency leaf header")
    kind = page[8]
    key_size = _kind(kind)
    if page[9] or any(page[12:HEADER_SIZE]):
        raise ValueError("Invalid adjacency leaf reserved bytes")
    count = int.from_bytes(page[10:12], "little")
    if count > (PAGE_SIZE - HEADER_SIZE) // key_size:
        raise ValueError("Adjacency leaf count exceeds capacity")
    end = HEADER_SIZE + count * key_size
    if any(page[end:]):
        raise ValueError("Invalid adjacency leaf unused bytes")
    keys = [page[offset:offset + key_size] for offset in range(HEADER_SIZE, end, key_size)]
    previous = None
    for key in keys:
        _key(kind, key)
        if previous is not None and previous >= key:
            raise ValueError("Adjacency leaf keys are not strictly ordered")
        previous = key
    return kind, keys


def _encode(kind, keys):
    result = bytearray(empty_leaf(kind))
    result[10:12] = len(keys).to_bytes(2, "little")
    result[HEADER_SIZE:HEADER_SIZE + len(keys) * KEY_SIZES[kind]] = b"".join(keys)
    return bytes(result)


def find_leaf(page, key):
    """Return the lower-bound slot and whether it contains the exact key."""
    kind, keys = read_leaf(page)
    _key(kind, key)
    slot = bisect_left(keys, key)
    return slot, slot < len(keys) and keys[slot] == key


def key_at_leaf(page, slot):
    """Return the canonical key stored at a zero-based leaf slot."""
    _, keys = read_leaf(page)
    if type(slot) is not int or not 0 <= slot < len(keys):
        raise ValueError("Invalid adjacency leaf slot")
    return keys[slot]


def insert_leaf(page, key):
    """Return a new canonical page and whether the key was inserted."""
    kind, keys = read_leaf(page)
    _key(kind, key)
    slot = bisect_left(keys, key)
    if slot < len(keys) and keys[slot] == key:
        return page, False
    if len(keys) == (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]:
        raise ValueError("Adjacency leaf is full")
    keys.insert(slot, key)
    return _encode(kind, keys), True


def delete_leaf(page, key):
    """Return a new canonical page and whether the key was deleted."""
    kind, keys = read_leaf(page)
    _key(kind, key)
    slot = bisect_left(keys, key)
    if slot == len(keys) or keys[slot] != key:
        return page, False
    keys.pop(slot)
    return _encode(kind, keys), True


def split_leaf(page, pivot):
    """Return two canonical nonempty leaves split before the pivot slot."""
    kind, keys = read_leaf(page)
    if type(pivot) is not int or not 1 <= pivot < len(keys):
        raise ValueError("Invalid adjacency leaf split pivot")
    return _encode(kind, keys[:pivot]), _encode(kind, keys[pivot:])


def merge_leaves(left, right):
    """Return a merged left leaf and an empty right leaf."""
    kind, left_keys = read_leaf(left)
    other_kind, right_keys = read_leaf(right)
    if kind != other_kind:
        raise ValueError("Adjacency leaf kinds differ")
    if len(left_keys) + len(right_keys) > (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]:
        raise ValueError("Merged adjacency leaf is full")
    if left_keys and right_keys and left_keys[-1] >= right_keys[0]:
        raise ValueError("Adjacency leaf ranges overlap")
    return _encode(kind, left_keys + right_keys), empty_leaf(kind)
