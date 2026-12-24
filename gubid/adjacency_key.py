"""Experimental ordered composite keys for future persistent adjacency indexes."""


_SIGN = 1 << 63


def _node(value, *, root=False):
    if type(value) is not int or not (0 if root else 1) <= value < _SIGN:
        raise ValueError("Invalid adjacency node ID")
    return value.to_bytes(8, "big")


def _signed(value):
    if type(value) is not int or not -_SIGN <= value < _SIGN:
        raise ValueError("Invalid adjacency signed integer")
    return (value + _SIGN).to_bytes(8, "big")


def outgoing_prefix(source_id):
    return _node(source_id, root=True)


def incoming_prefix(target_id):
    return _node(target_id)


def outgoing_key(source_id, position, edge_id):
    return outgoing_prefix(source_id) + _signed(position) + _signed(edge_id)


def incoming_key(target_id, source_id, position, edge_id):
    return incoming_prefix(target_id) + _node(source_id, root=True) + _signed(position) + _signed(edge_id)


def decode_outgoing_key(key):
    if type(key) is not bytes or len(key) != 24:
        raise ValueError("Invalid outgoing adjacency key")
    source = int.from_bytes(key[:8], "big")
    _node(source, root=True)
    return source, int.from_bytes(key[8:16], "big") - _SIGN, int.from_bytes(key[16:24], "big") - _SIGN


def decode_incoming_key(key):
    if type(key) is not bytes or len(key) != 32:
        raise ValueError("Invalid incoming adjacency key")
    target, source = int.from_bytes(key[:8], "big"), int.from_bytes(key[8:16], "big")
    _node(target)
    _node(source, root=True)
    return target, source, int.from_bytes(key[16:24], "big") - _SIGN, int.from_bytes(key[24:32], "big") - _SIGN


def prefix_upper_bound(prefix):
    """Return the exclusive upper bound for an eight-byte node prefix."""
    if type(prefix) is not bytes or len(prefix) != 8:
        raise ValueError("Invalid adjacency prefix")
    value = int.from_bytes(prefix, "big")
    if value >= _SIGN:
        raise ValueError("Invalid adjacency prefix")
    return (value + 1).to_bytes(8, "big")
