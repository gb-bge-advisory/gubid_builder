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


def validate_bitmap_directory(runtime, write_set, roots, first_page, *, other_pages=(),
                              max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Validate staged trees and bitmap ownership including all directory pages.

    The caller must supply complete roots and other reserved ordinary pages,
    validate graph references independently, and keep the locked view stable.
    No commit is performed and validation does not reserve anything.
    """
    for value, name in ((roots, "roots"), (max_file_pages, "maximum file pages"),
                        (max_owned_pages, "maximum owned pages")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages:
        raise ValueError("Invalid bitmap directory reservations")
    if any(type(page) is not int or not 2 <= page < 2**63 for page in other_pages):
        raise ValueError("Invalid bitmap directory reservation")
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if pages > max_file_pages:
        raise ValueError("Bitmap directory file page limit exceeded")
    sequence_bytes, directory_pages = read_bitmap_directory(
        runtime, write_set, first_page, max_pages=max_directory_pages, max_ranges=max_ranges)
    reservations = (*directory_pages, *other_pages)
    if len(reservations) > max_owned_pages:
        raise ValueError("Bitmap directory ownership limit exceeded")
    range_count = len(sequence_bytes) // 32
    with ExitStack() as resources:
        def buffer(size):
            handle = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        def vector(size):
            handle = _invoke(runtime, 7, 1, size)
            resources.callback(_invoke, runtime, 7, 10, handle)
            return handle

        root, leaf, overflow = buffer(4096), buffer(4096), buffer(4096)
        markers, sequence = buffer(pages), buffer(len(sequence_bytes))
        descriptor, bitmap_page = buffer(32), buffer(4096)
        runtime.write_buffer(sequence, sequence_bytes)
        tree_args = (write_set, roots, root, leaf, overflow, markers)
        tree_count = _invoke(runtime, 67, 1, *tree_args)
        if tree_count > max_owned_pages - len(reservations):
            raise ValueError("Bitmap directory ownership limit exceeded")
        if tree_count + len(reservations) + range_count > pages - 2:
            raise ValueError("Bitmap directory owners exceed file capacity")
        bitmap_ids, tree_ids = vector(range_count), vector(tree_count)
        other_ids = vector(len(reservations))
        for index, page in enumerate(reservations):
            _invoke(runtime, 7, 4, other_ids, index, page)
        inventory = vector(tree_count + len(reservations))
        owners = vector(tree_count + len(reservations) + range_count)
        count = _invoke(runtime, 68, 1, *tree_args, sequence, descriptor, bitmap_ids,
                        bitmap_page, tree_ids, other_ids, inventory, owners)
        return {"ordinary_pages": count, "bitmap_ranges": range_count,
                "directory_pages": directory_pages}
