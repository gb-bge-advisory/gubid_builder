"""Reference codec for a proposed persistent adjacency-index manifest page."""

import zlib

from .adjacency_leaf import PAGE_SIZE


MAGIC = b"GUBIDM01"
MAX_PAGES = (2**63 - 1) // PAGE_SIZE


def _roots(outgoing_root, incoming_root):
    if (type(outgoing_root) is not int or type(incoming_root) is not int or
            not 2 <= outgoing_root < MAX_PAGES or not 2 <= incoming_root < MAX_PAGES or
            outgoing_root == incoming_root):
        raise ValueError("Invalid adjacency manifest root IDs")


def encode_manifest(outgoing_root, incoming_root):
    """Encode two distinct index roots in a canonical checksummed page."""
    _roots(outgoing_root, incoming_root)
    page = bytearray(PAGE_SIZE)
    page[:8] = MAGIC
    page[8:16] = outgoing_root.to_bytes(8, "little")
    page[16:24] = incoming_root.to_bytes(8, "little")
    page[-4:] = zlib.adler32(page[:-4]).to_bytes(4, "little")
    return bytes(page)


def decode_manifest(page):
    """Decode canonical roots; ownership and actual page contents are separate."""
    if type(page) is not bytes or len(page) != PAGE_SIZE or page[:8] != MAGIC:
        raise ValueError("Invalid adjacency manifest header")
    if int.from_bytes(page[-4:], "little") != zlib.adler32(page[:-4]):
        raise ValueError("Invalid adjacency manifest checksum")
    if any(page[24:-4]):
        raise ValueError("Invalid adjacency manifest reserved bytes")
    outgoing_root = int.from_bytes(page[8:16], "little")
    incoming_root = int.from_bytes(page[16:24], "little")
    _roots(outgoing_root, incoming_root)
    return outgoing_root, incoming_root
