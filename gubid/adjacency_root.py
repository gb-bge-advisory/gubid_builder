"""Experimental canonical composite-key routing-page reference model."""

from bisect import bisect_left, bisect_right

from .adjacency_key import decode_incoming_key, decode_outgoing_key
from .adjacency_leaf import HEADER_SIZE, KEY_SIZES, OUTGOING, PAGE_SIZE


MAGIC = b"GUBIDR01"


def _kind(kind):
    if type(kind) is not int or kind not in KEY_SIZES:
        raise ValueError("Invalid adjacency routing kind")
    return KEY_SIZES[kind]


def _key(kind, key):
    _kind(kind)
    if kind == OUTGOING:
        decode_outgoing_key(key)
    else:
        decode_incoming_key(key)


def empty_root(kind):
    _kind(kind)
    return MAGIC + bytes((kind,)) + bytes(PAGE_SIZE - len(MAGIC) - 1)


def read_root(page):
    """Return canonical ordered (minimum key, child page ID) entries."""
    if type(page) is not bytes or len(page) != PAGE_SIZE or page[:8] != MAGIC:
        raise ValueError("Invalid adjacency routing header")
    kind = page[8]
    key_size = _kind(kind)
    if page[9] or any(page[12:HEADER_SIZE]):
        raise ValueError("Invalid adjacency routing reserved bytes")
    count = int.from_bytes(page[10:12], "little")
    entry_size = key_size + 8
    if count > (PAGE_SIZE - HEADER_SIZE) // entry_size:
        raise ValueError("Adjacency routing count exceeds capacity")
    end = HEADER_SIZE + count * entry_size
    if any(page[end:]):
        raise ValueError("Invalid adjacency routing unused bytes")
    entries, children = [], set()
    for offset in range(HEADER_SIZE, end, entry_size):
        key = page[offset:offset + key_size]
        child = int.from_bytes(page[offset + key_size:offset + entry_size], "little")
        _key(kind, key)
        if not 1 <= child < 2**63 or child in children:
            raise ValueError("Invalid or duplicate adjacency child page ID")
        if entries and entries[-1][0] >= key:
            raise ValueError("Adjacency routing keys are not strictly ordered")
        entries.append((key, child))
        children.add(child)
    return kind, entries


def _encode(kind, entries):
    result = bytearray(empty_root(kind))
    result[10:12] = len(entries).to_bytes(2, "little")
    data = b"".join(key + child.to_bytes(8, "little") for key, child in entries)
    result[HEADER_SIZE:HEADER_SIZE + len(data)] = data
    return bytes(result)


def route_root(page, key):
    """Route to the child with greatest minimum not exceeding the query.

    Queries preceding the first minimum use the first child, so an insertion
    can later update that separator. An empty page has no child.
    """
    kind, entries = read_root(page)
    _key(kind, key)
    if not entries:
        return None
    slot = max(0, bisect_right([entry[0] for entry in entries], key) - 1)
    return entries[slot][1]


def root_entry_at(page, slot):
    """Return one separator and child ID from a canonical routing page."""
    _, entries = read_root(page)
    if type(slot) is not int or not 0 <= slot < len(entries):
        raise ValueError("Invalid adjacency routing slot")
    return entries[slot]


def insert_root(page, key, child):
    """Insert a new minimum/child pair into a private routing-page copy."""
    kind, entries = read_root(page)
    _key(kind, key)
    if type(child) is not int or not 1 <= child < 2**63:
        raise ValueError("Invalid adjacency child page ID")
    slot = bisect_left([entry[0] for entry in entries], key)
    if slot < len(entries) and entries[slot][0] == key:
        raise ValueError("Duplicate adjacency routing key")
    if any(entry[1] == child for entry in entries):
        raise ValueError("Duplicate adjacency child page ID")
    if len(entries) == (PAGE_SIZE - HEADER_SIZE) // (KEY_SIZES[kind] + 8):
        raise ValueError("Adjacency routing page is full")
    entries.insert(slot, (key, child))
    return _encode(kind, entries)


def delete_root(page, key):
    """Return a private routing-page copy and whether its separator existed."""
    kind, entries = read_root(page)
    _key(kind, key)
    slot = bisect_left([entry[0] for entry in entries], key)
    if slot == len(entries) or entries[slot][0] != key:
        return page, False
    entries.pop(slot)
    return _encode(kind, entries), True
