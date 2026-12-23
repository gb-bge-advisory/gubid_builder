"""Read a bounded experimental staged bitmap-directory chain."""

from contextlib import ExitStack

from gubid.native_catalog import _invoke


def read_bitmap_directory(runtime, write_set, first_page, *, max_pages, max_ranges):
    """Return (descriptor bytes, directory page IDs) from a stable locked view.

    The caller keeps the write set and its exclusively locked, refreshed cache
    unchanged throughout. The result is locally and globally sequence-checked,
    but does not establish full coverage, allocation, directory-page
    ownership, or graph semantics. It is not a persistent catalog interface.
    """
    for value, name in ((write_set, "write set"), (first_page, "first page"),
                        (max_pages, "maximum pages"), (max_ranges, "maximum ranges")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    cache = _invoke(runtime, 18, 9, write_set)
    physical_pages = _invoke(runtime, 11, 6, cache)
    with ExitStack() as resources:
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        scratch = _invoke(runtime, 6, 10, 32)
        resources.callback(_invoke, runtime, 6, 17, scratch)
        seen, ordered, pieces = set(), [], []
        current, total = first_page, 0
        while current:
            if not 2 <= current < physical_pages:
                raise ValueError("Bitmap directory page is outside the file")
            if current in seen:
                raise ValueError("Bitmap directory chain contains a cycle")
            if len(ordered) >= max_pages:
                raise ValueError("Bitmap directory page limit exceeded")
            seen.add(current)
            ordered.append(current)
            _invoke(runtime, 18, 4, write_set, current, page)
            count = _invoke(runtime, 69, 3, page)
            if count > max_ranges - total:
                raise ValueError("Bitmap directory range limit exceeded")
            with ExitStack() as temporary:
                sequence = _invoke(runtime, 6, 10, count * 32)
                temporary.callback(_invoke, runtime, 6, 17, sequence)
                ids = _invoke(runtime, 7, 1, count)
                temporary.callback(_invoke, runtime, 7, 10, ids)
                current = _invoke(runtime, 69, 2, page, sequence, scratch, ids)
                pieces.append(runtime.read_buffer(sequence, count * 32))
            total += count
        result = b"".join(pieces)
        with ExitStack() as temporary:
            sequence = _invoke(runtime, 6, 10, len(result))
            temporary.callback(_invoke, runtime, 6, 17, sequence)
            ids = _invoke(runtime, 7, 1, total)
            temporary.callback(_invoke, runtime, 7, 10, ids)
            runtime.write_buffer(sequence, result)
            _invoke(runtime, 61, 1, sequence, scratch, ids)
        return result, tuple(ordered)
