"""Read a bounded experimental staged bitmap-directory chain."""

import ctypes
import os
import stat
from contextlib import ExitStack, closing, contextmanager

from gubid.native_catalog import NativeCatalogError, NativeGraphReadSnapshot, _Bytes, _invoke, _texts


OVERFLOW_CAPACITY = 4096 - 32 - 4


def create_empty_rooted_bitmap_catalog(runtime, *, directory_path, database_name, temporary_name,
                                       journal_name, identity, transaction, page_count, capacity,
                                       cache_capacity, table_count, max_directory_pages, max_ranges,
                                       max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages):
    """Create an unpublished fixed-size rooted catalog with empty tables.

    The trusted directory and distinct names are caller-owned. This is not a
    valid graph catalog until a snapshot is imported. Failures after creation
    can leave partial files or require exact-journal recovery.
    """
    from .migration import BITMAP_CAPACITY
    from .native_catalog import (NativeCatalogCache, NativeCatalogJournal, _cache_arguments,
                                 _catalog_names, _require_posix_publication)

    _catalog_names(directory_path, (database_name, temporary_name, journal_name))
    _cache_arguments(1, cache_capacity, identity)
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    for value, name in ((transaction, "transaction"), (page_count, "page count"),
                        (capacity, "write-set capacity"), (max_directory_pages, "directory page limit"),
                        (max_ranges, "range limit"), (max_file_pages, "file page limit"),
                        (max_owned_pages, "owned page limit"), (max_write_set_bytes, "write-set byte limit")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    if page_count > min(max_file_pages, (2**63 - 1) // 4096):
        raise ValueError("Bitmap directory file page limit exceeded")
    range_count = (page_count - 2 + BITMAP_CAPACITY - 1) // BITMAP_CAPACITY
    directory_count = (range_count + 125) // 126
    if not 1 <= range_count <= max_ranges or not 1 <= directory_count <= max_directory_pages:
        raise ValueError("Bitmap directory range or directory page limit exceeded")
    selected_count = directory_count + 2 * table_count
    if selected_count > max_owned_pages or page_count - 2 - range_count < selected_count:
        raise ValueError("Insufficient rooted catalog pages or ownership budget")
    bitmap_pages = tuple(2 + index * BITMAP_CAPACITY for index in range(range_count))
    bitmap_set = set(bitmap_pages)
    selected = []
    for page in range(2, page_count):
        if page not in bitmap_set:
            selected.append(page)
            if len(selected) == selected_count:
                break
    directory_pages = tuple(selected[:directory_count])
    table_pages = selected[directory_count:]
    tables = tuple((index + 1, table_pages[index * 2], table_pages[index * 2 + 1])
                   for index in range(table_count))
    staged_pages = 1 + selected_count + len({(page - 2) // BITMAP_CAPACITY for page in selected})
    if staged_pages > min(capacity, max_staged_pages):
        raise ValueError("Insufficient rooted catalog write-set capacity")
    if max_write_set_bytes < 72 or capacity > (max_write_set_bytes - 72) // 4104:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    _require_posix_publication()
    path = os.path.join(directory_path, database_name)
    journal_path = os.path.join(directory_path, temporary_name)
    with ExitStack() as stack:
        database = runtime.create_header_file(path, identity)
        stack.callback(_invoke, runtime, 6, 2, database)
        page = _invoke(runtime, 6, 10, 4096)
        stack.callback(_invoke, runtime, 6, 17, page)
        descriptor = _invoke(runtime, 6, 10, 32)
        stack.callback(_invoke, runtime, 6, 17, descriptor)
        _invoke(runtime, 9, 10, page, identity, page_count)
        _invoke(runtime, 9, 6, database, 0, page)
        _invoke(runtime, 6, 14, page, 0, 4096, 0)
        _invoke(runtime, 9, 6, database, page_count - 1, page)
        descriptors = bytearray()
        for bitmap in bitmap_pages:
            count = min(BITMAP_CAPACITY, page_count - bitmap)
            _invoke(runtime, 25, 1, page, bitmap, 1)
            if count > 1:
                _invoke(runtime, 25, 9, page, count)
            _invoke(runtime, 9, 6, database, bitmap, page)
            _invoke(runtime, 60, 1, descriptor, bitmap, count, bitmap)
            descriptors.extend(runtime.read_buffer(descriptor, 32))
        _invoke(runtime, 6, 7, database)
        cache = stack.enter_context(NativeCatalogCache(runtime, database, cache_capacity, identity))
        write_set = _invoke(runtime, 18, 1, cache.handle, capacity)
        stack.callback(_invoke, runtime, 18, 2, write_set)
        limits = dict(max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                      max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        bootstrap_rooted_bitmap_directory(
            runtime, write_set, bytes(descriptors), tables, directory_pages, **limits,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
        with NativeCatalogJournal(runtime, journal_path) as journal:
            committed = commit_rooted_bitmap_directory(
                runtime, write_set, journal.handle, transaction, **limits, max_staged_pages=max_staged_pages,
                directory_path=directory_path, database_name=database_name,
                temporary_name=temporary_name, journal_name=journal_name)
        return {"table_count": table_count, "page_count": page_count, "range_count": range_count,
                "directory_pages": len(directory_pages), "committed_pages": committed}


class BitmapDirectoryCommitError(NativeCatalogError):
    """The native commit failed and its exact journal may require recovery."""

    def __init__(self, code, journal_name):
        super().__init__(68, 2, code)
        self.journal_name = journal_name
        self.args = (f"{self.args[0]}; inspect and recover exact journal {journal_name!r} "
                     "if required before further access",)


def _stage_inputs(descriptors, page_ids, max_pages, max_ranges, ranges_per_page):
    for value, name in ((max_pages, "maximum pages"), (max_ranges, "maximum ranges")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(ranges_per_page) is not int or not 1 <= ranges_per_page <= 126:
        raise ValueError("Invalid bitmap directory ranges per page")
    if not isinstance(descriptors, bytes) or len(descriptors) % 32:
        raise ValueError("Invalid bitmap directory descriptors")
    count = len(descriptors) // 32
    if not 1 <= count <= max_ranges:
        raise ValueError("Bitmap directory range limit exceeded")
    expected_pages = (count + ranges_per_page - 1) // ranges_per_page
    if (not isinstance(page_ids, (tuple, list)) or len(page_ids) != expected_pages or
            expected_pages > max_pages or expected_pages > (2**63 - 1) // 4096):
        raise ValueError("Invalid bitmap directory page count")
    page_ids = tuple(page_ids)
    previous = 1
    for page_id in page_ids:
        if type(page_id) is not int or not previous < page_id < 2**63:
            raise ValueError("Invalid bitmap directory page IDs")
        previous = page_id
    return count, page_ids


def stage_bitmap_directory(runtime, write_set, descriptors, page_ids, *,
                           max_pages, max_ranges, ranges_per_page=126):
    """Atomically stage a caller-planned chain and return newly staged pages.

    Page IDs must be strictly increasing and allocated to this directory by
    the caller. The caller coordinates bitmap claims, references and removal
    of obsolete directory pages, and validates ownership before committing.
    """
    count, page_ids = _stage_inputs(descriptors, page_ids, max_pages, max_ranges, ranges_per_page)
    expected_pages = len(page_ids)
    cache = _invoke(runtime, 18, 9, write_set)
    physical_pages = _invoke(runtime, 11, 6, cache)
    previous = 1
    for page_id in page_ids:
        if type(page_id) is not int or not previous < page_id < physical_pages:
            raise ValueError("Invalid bitmap directory page IDs")
        previous = page_id
    with ExitStack() as resources:
        def buffer(size):
            handle = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        def vector(size):
            handle = _invoke(runtime, 7, 1, size)
            resources.callback(_invoke, runtime, 7, 10, handle)
            return handle

        sequence, scratch, ids = buffer(len(descriptors)), buffer(32), vector(count)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 61, 1, sequence, scratch, ids)
        page, indexes, images = buffer(4096), buffer(expected_pages * 8), buffer(expected_pages * 4096)
        runtime.write_buffer(indexes, b"".join(page_id.to_bytes(8, "little") for page_id in page_ids))
        for index in range(expected_pages):
            start = index * ranges_per_page * 32
            part = descriptors[start:start + ranges_per_page * 32]
            with ExitStack() as temporary:
                segment = _invoke(runtime, 6, 10, len(part))
                temporary.callback(_invoke, runtime, 6, 17, segment)
                segment_ids = _invoke(runtime, 7, 1, len(part) // 32)
                temporary.callback(_invoke, runtime, 7, 10, segment_ids)
                runtime.write_buffer(segment, part)
                next_page = page_ids[index + 1] if index + 1 < expected_pages else 0
                _invoke(runtime, 69, 1, page, segment, scratch, segment_ids, next_page)
            _invoke(runtime, 6, 15, page, 0, images, index * 4096, 4096)
        return _invoke(runtime, 18, 12, write_set, indexes, images)


def claim_and_stage_bitmap_directory(runtime, write_set, descriptors, page_ids, *,
                                     max_pages, max_ranges, max_write_set_bytes, ranges_per_page=126):
    """Claim free pages and stage a new directory using a private write-set copy.

    Descriptors must also describe the existing staged bitmap layout. The
    caller owns the directory head, old pages, complete roots and graph
    semantics and must validate ownership before committing.
    """
    count, page_ids = _stage_inputs(descriptors, page_ids, max_pages, max_ranges, ranges_per_page)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, sequence, descriptor = buffer(size), buffer(len(descriptors)), buffer(32)
        verify, image, bitmap, target = (buffer(4096) for _ in range(4))
        indexes, images = buffer(16), buffer(8192)
        ids = _invoke(runtime, 7, 1, count)
        resources.callback(_invoke, runtime, 7, 10, ids)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(sequence, descriptors)
        packed_ids = buffer(len(page_ids) * 8)
        if page_ids:
            runtime.write_buffer(packed_ids, b"".join(page.to_bytes(8, "little") for page in page_ids))
        _invoke(runtime, 64, 5, private, sequence, descriptor, ids, verify,
                image, bitmap, target, indexes, images, packed_ids)
        stage_bitmap_directory(runtime, private, descriptors, page_ids, max_pages=max_pages,
                               max_ranges=max_ranges, ranges_per_page=ranges_per_page)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return len(page_ids)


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


def read_bitmap_directory_gubid(runtime, write_set, first_page, *, max_pages, max_ranges):
    """Collect and sequence-check a bounded directory using GUBID library 77.

    The exclusive view must remain stable through both passes. This does not
    establish coverage, page ownership, allocation or graph semantics.
    """
    for value, name in ((write_set, "write set"), (first_page, "first page"),
                        (max_pages, "maximum pages"), (max_ranges, "maximum ranges")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        summary, empty_pages, empty_ranges = buffer(16), buffer(0), buffer(0)
        args = (write_set, first_page, max_pages, max_ranges)
        count = _invoke(runtime, 77, 34, *args, 0, summary, empty_pages, empty_ranges)
        counts = runtime.read_buffer(summary, 16)
        page_count = int.from_bytes(counts[:8], "little")
        range_count = int.from_bytes(counts[8:], "little")
        if count != page_count:
            raise ValueError("Bitmap directory changed during inspection")
        packed_pages, sequence = buffer(page_count * 8), buffer(range_count * 32)
        actual = _invoke(runtime, 77, 34, *args, 1, summary, packed_pages, sequence)
        if actual != page_count or runtime.read_buffer(summary, 16) != counts:
            raise ValueError("Bitmap directory changed during inspection")
        packed = runtime.read_buffer(packed_pages, page_count * 8)
        return (runtime.read_buffer(sequence, range_count * 32),
                tuple(int.from_bytes(packed[index:index + 8], "little")
                      for index in range(0, len(packed), 8)))


def release_bitmap_directory(runtime, write_set, first_page, *, max_pages, max_ranges,
                             max_write_set_bytes):
    """Release every page of a caller-retired chain on a private write-set copy.

    The caller must retire all references to the chain and independently
    verify final ownership and graph semantics before committing.
    """
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private = buffer(size)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        descriptors, pages = read_bitmap_directory(runtime, private, first_page,
                                                   max_pages=max_pages, max_ranges=max_ranges)
        sequence, descriptor = buffer(len(descriptors)), buffer(32)
        verify, bitmap, target = (buffer(4096) for _ in range(3))
        indexes, images = buffer(8), buffer(4096)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        packed_ids = buffer(len(pages) * 8)
        if pages:
            runtime.write_buffer(packed_ids, b"".join(page.to_bytes(8, "little") for page in pages))
        _invoke(runtime, 64, 6, private, sequence, descriptor, ids, verify,
                bitmap, target, indexes, images, packed_ids)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return len(pages)


@contextmanager
def _directory_workspace(runtime, write_set, roots, first_page, *, other_pages,
                         max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                         directory_reader=read_bitmap_directory, reservation_loader=None):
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
    sequence_bytes, directory_pages = directory_reader(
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
        if reservation_loader is None:
            for index, page in enumerate(reservations):
                _invoke(runtime, 7, 4, other_ids, index, page)
        else:
            packed = buffer(len(reservations) * 8)
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in reservations))
            reservation_loader(runtime, packed, other_ids, pages)
        inventory = vector(tree_count + len(reservations))
        owners = vector(tree_count + len(reservations) + range_count)
        args = (*tree_args, sequence, descriptor, bitmap_ids, bitmap_page,
                tree_ids, other_ids, inventory, owners)
        yield args, range_count, directory_pages


def validate_bitmap_directory(runtime, write_set, roots, first_page, *, other_pages=(),
                              max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Validate staged trees and bitmap ownership including all directory pages.

    The caller must supply complete roots and other reserved ordinary pages,
    validate graph references independently, and keep the locked view stable.
    No commit is performed and validation does not reserve anything.
    """
    return _validate_bitmap_directory(
        runtime, write_set, roots, first_page, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        directory_reader=read_bitmap_directory, reservation_loader=None)


def _validate_bitmap_directory(runtime, write_set, roots, first_page, *, other_pages,
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               directory_reader, reservation_loader):
    with _directory_workspace(
        runtime, write_set, roots, first_page, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, directory_reader=directory_reader,
        reservation_loader=reservation_loader,
    ) as (args, range_count, directory_pages):
        count = _invoke(runtime, 68, 1, *args)
        return {"ordinary_pages": count, "bitmap_ranges": range_count,
                "directory_pages": directory_pages}


def _validate_bitmap_directory_gubid(runtime, write_set, roots, first_page, *, other_pages,
                                     max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                     index_roots=None):
    for value, name in ((roots, "roots"), (first_page, "first page"),
                        (max_directory_pages, "maximum directory pages"), (max_ranges, "maximum ranges"),
                        (max_file_pages, "maximum file pages"),
                        (max_owned_pages, "maximum owned pages")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages:
        raise ValueError("Invalid bitmap directory reservations")
    if any(type(page) is not int or not 2 <= page < 2**63 for page in other_pages):
        raise ValueError("Invalid bitmap directory reservation")
    if index_roots is not None:
        outgoing, incoming, max_children = index_roots
        if any(type(root) is not int or not 2 <= root < 2**63 for root in (outgoing, incoming)):
            raise ValueError("Invalid adjacency root page ID")
        if type(max_children) is not int or not 0 <= max_children < 2**63:
            raise ValueError("Invalid adjacency child limit")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        packed, summary = buffer(len(other_pages) * 8), buffer(24)
        if other_pages:
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in other_pages))
        args = (write_set, roots, first_page, packed, max_directory_pages, max_ranges,
                max_file_pages, max_owned_pages, summary)
        count = (_invoke(runtime, 77, 36, *args) if index_roots is None else
                 _invoke(runtime, 77, 41, *args, *index_roots))
        data = runtime.read_buffer(summary, 24)
        ordinary, directory_count, range_count = (int.from_bytes(data[offset:offset + 8], "little")
                                                   for offset in (0, 8, 16))
        if count != ordinary:
            raise ValueError("Bitmap directory ownership count changed during validation")
    return {"ordinary_pages": ordinary, "bitmap_ranges": range_count, "directory_page_count": directory_count}


def commit_bitmap_directory(runtime, write_set, roots, first_page, journal, transaction, *,
                            directory_path, database_name, temporary_name, journal_name,
                            other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                            max_owned_pages, max_staged_pages):
    """Validate and journal one staged fixed-size bitmap-directory transaction.

    The caller supplies complete roots and reservations, validates graph
    references, and holds the exclusive lock with the same stable cache, write
    set and journal. Library 18's trusted-directory and exact-journal recovery
    requirements apply. Once the native commit is attempted, any error may
    leave an uncertain outcome requiring recovery; Windows publication fails
    closed. No resize or native catalog integration is provided.
    """
    for value, name in ((journal, "journal"), (transaction, "transaction")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    storage, views = _texts((directory_path, database_name, temporary_name, journal_name))
    count = _invoke(runtime, 18, 3, write_set)
    if count > max_staged_pages or count > (2**63 - 1) // 4096:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    with _directory_workspace(
        runtime, write_set, roots, first_page, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
    ) as (args, _, _), ExitStack() as resources:
        def buffer(size):
            handle = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        commit_page, indexes, images = buffer(4096), buffer(count * 8), buffer(count * 4096)
        function = runtime.libraries[68].gubid_lib_68_fn_2
        function.argtypes = [ctypes.c_int64] * 19 + [_Bytes] * 4 + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        error = function(*args, journal, transaction, commit_page, indexes, images,
                         *views, ctypes.byref(result))
        if error:
            raise BitmapDirectoryCommitError(error, journal_name)
        return result.value


@contextmanager
def _rooted_view(runtime, write_set):
    with ExitStack() as resources:
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        _invoke(runtime, 18, 4, write_set, 1, page)
        count = _invoke(runtime, 70, 2, page)
        if not count:
            raise ValueError("Bitmap root directory has no trees")
        head = _invoke(runtime, 70, 8, page)
        root_handle = _invoke(runtime, 6, 10, count * 8)
        resources.callback(_invoke, runtime, 6, 17, root_handle)
        _invoke(runtime, 77, 15, 2, page, root_handle)
        yield root_handle, head, count


def stage_bitmap_directory_head(runtime, write_set, first_page):
    """Stage a new bitmap-directory head in the existing root page.

    The caller must stage and validate the referenced directory and retire any
    old pages before committing. This does not claim pages or validate graphs.
    """
    with ExitStack() as resources:
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        _invoke(runtime, 18, 4, write_set, 1, page)
        _invoke(runtime, 70, 9, page, first_page)
        return _invoke(runtime, 18, 5, write_set, 1, page)


def validate_rooted_bitmap_directory(runtime, write_set, *, other_pages=(),
                                     max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Validate a staged view using every root and the head stored on page 1."""
    with _rooted_view(runtime, write_set) as (roots, head, count):
        result = validate_bitmap_directory(
            runtime, write_set, roots, head, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        return {**result, "table_count": count, "directory_head": head}


def inspect_rooted_bitmap_index_metadata(runtime, write_set, *, max_children, other_pages=(),
                                         max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Inspect versioned directory metadata and validate its complete page ownership.

    The caller must keep the exclusive locked view stable. This does not check
    catalog records or primary/index parity, or authorize a catalog mutation.
    """
    if type(max_file_pages) is not int or not 1 <= max_file_pages < 2**63:
        raise ValueError("Invalid bitmap directory maximum file pages")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    for value, name in ((max_directory_pages, "maximum pages"), (max_ranges, "maximum ranges")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if (type(max_owned_pages) is not int or not 1 <= max_owned_pages < 2**63 or
            not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages):
        raise ValueError("Invalid bitmap directory reservations")
    if any(type(page) is not int or not 2 <= page < 2**63 for page in other_pages):
        raise ValueError("Invalid bitmap directory reservation")
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if pages > max_file_pages:
        raise ValueError("Bitmap directory file page limit exceeded")
    with ExitStack() as resources:
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        _invoke(runtime, 18, 4, write_set, 1, page)
        magic = runtime.read_buffer(page, 8)
        if magic == b"GUBIDD02":
            library = 70
        elif magic == b"GUBIDD03":
            library = 76
        else:
            raise ValueError("Unsupported bitmap root directory version")
        if not _invoke(runtime, library, 2, page):
            raise ValueError("Bitmap root directory has no trees")
        manifest = 0
        outgoing = incoming = None
        if library == 76:
            def buffer(length):
                handle = _invoke(runtime, 6, 10, length)
                resources.callback(_invoke, runtime, 6, 17, handle)
                return handle

            scratch = [buffer(4096) for _ in range(3)]
            manifest = _invoke(runtime, 76, 10, page)
            if manifest >= pages:
                raise ValueError("Adjacency manifest page lies outside the file")
            if manifest:
                _invoke(runtime, 18, 4, write_set, manifest, scratch[0])
                _invoke(runtime, 75, 2, scratch[0])
                for operation, direction, root_page in ((3, 1, scratch[1]), (4, 2, scratch[2])):
                    root_id = _invoke(runtime, 75, operation, scratch[0])
                    if root_id >= pages:
                        raise ValueError("Adjacency root page lies outside the file")
                    _invoke(runtime, 18, 4, write_set, root_id, root_page)
                    if _invoke(runtime, 73, 2, root_page) > max_children:
                        raise ValueError("Adjacency child limit exceeded")
                    if runtime.read_buffer(root_page, 9)[8] != direction:
                        raise ValueError("Adjacency index direction mismatch")
                outgoing = _invoke(runtime, 75, 3, scratch[0])
                incoming = _invoke(runtime, 75, 4, scratch[0])
        packed = _invoke(runtime, 6, 10, len(other_pages) * 8)
        resources.callback(_invoke, runtime, 6, 17, packed)
        summary = _invoke(runtime, 6, 10, 64)
        resources.callback(_invoke, runtime, 6, 17, summary)
        if other_pages:
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in other_pages))
        version = 2 if library == 70 else 3
        arguments = (write_set, version, packed, max_directory_pages, max_ranges,
                     max_file_pages, max_owned_pages, max_children)
        ordinary = _invoke(runtime, 77, 47, *arguments, summary)
        data = runtime.read_buffer(summary, 64)
        count, head, found_manifest, found_outgoing, found_incoming, found_ordinary, directory_count, range_count = (
            int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, 64, 8))
        if ((found_manifest, found_outgoing or None, found_incoming or None, found_ordinary) !=
                (manifest, outgoing, incoming, ordinary)):
            raise ValueError("Bitmap directory metadata changed during validation")
        if not 1 <= directory_count <= min(max_directory_pages, max_owned_pages, (2**63 - 1) // 8):
            raise ValueError("Invalid bitmap directory page count")
        packed_pages = _invoke(runtime, 6, 10, directory_count * 8)
        resources.callback(_invoke, runtime, 6, 17, packed_pages)
        if (_invoke(runtime, 77, 49, write_set, summary, max_directory_pages, max_ranges, packed_pages)
                != directory_count or
                runtime.read_buffer(summary, 64) != data):
            raise ValueError("Bitmap directory changed during validation")
        page_data = runtime.read_buffer(packed_pages, directory_count * 8)
        directory_pages = tuple(int.from_bytes(page_data[offset:offset + 8], "little")
                                for offset in range(0, len(page_data), 8))
        ownership = {"ordinary_pages": ordinary, "bitmap_ranges": range_count, "directory_pages": directory_pages}
        return {"version": version, "manifest_page": manifest or None, "outgoing_root": outgoing,
                "incoming_root": incoming, "ownership": {**ownership, "table_count": count, "directory_head": head}}


def _read_rooted_bitmap_adjacency_tree_pages(runtime, write_set, root_page, *, max_children, max_file_pages):
    from .adjacency_leaf import KEY_SIZES
    from .adjacency_root import read_root

    if type(root_page) is not int or not 2 <= root_page < 2**63:
        raise ValueError("Invalid adjacency root page ID")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if type(max_file_pages) is not int or not 1 <= max_file_pages < 2**63 or pages > max_file_pages:
        raise ValueError("Bitmap directory file page limit exceeded")
    if root_page >= pages:
        raise ValueError("Adjacency root page lies outside the file")
    with ExitStack() as resources:
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        _invoke(runtime, 18, 4, write_set, root_page, page)
        root = runtime.read_buffer(page, 4096)
        direction, entries = read_root(root)
        if len(entries) > max_children:
            raise ValueError("Adjacency child limit exceeded")
        children = tuple(child for _, child in entries)
        if any(child < 2 or child >= pages or child == root_page for child in children):
            raise ValueError("Invalid adjacency child page ID")
        leaf_scratch = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, leaf_scratch)
        key_scratch = []
        for _ in range(3):
            handle = _invoke(runtime, 6, 10, KEY_SIZES[direction])
            resources.callback(_invoke, runtime, 6, 17, handle)
            key_scratch.append(handle)
        _invoke(runtime, 77, 2, write_set, root_page, page, leaf_scratch, *key_scratch, max_children)
        leaves = {}
        for child in children:
            _invoke(runtime, 18, 4, write_set, child, page)
            leaves[child] = runtime.read_buffer(page, 4096)
    return root, leaves


def _collect_rooted_bitmap_index_reservations_gubid(runtime, write_set, outgoing_root_page, incoming_root_page, *,
                                                    max_children, max_file_pages, max_owned_pages):
    if any(type(root) is not int or not 2 <= root < 2**63 for root in (outgoing_root_page, incoming_root_page)):
        raise ValueError("Invalid adjacency root page ID")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    if (type(max_file_pages) is not int or not 1 <= max_file_pages < 2**63 or
            type(max_owned_pages) is not int or not 1 <= max_owned_pages < 2**63):
        raise ValueError("Invalid bitmap directory page limit")
    with ExitStack() as resources:
        empty = _invoke(runtime, 6, 10, 0)
        resources.callback(_invoke, runtime, 6, 17, empty)
        arguments = (write_set, outgoing_root_page, incoming_root_page, max_children, max_file_pages, max_owned_pages)
        count = _invoke(runtime, 77, 40, *arguments, 0, empty)
        if not 0 <= count <= min(max_owned_pages, (2**63 - 1) // 8):
            raise ValueError("Invalid adjacency reservation count")
        output = _invoke(runtime, 6, 10, count * 8)
        resources.callback(_invoke, runtime, 6, 17, output)
        if _invoke(runtime, 77, 40, *arguments, 1, output) != count:
            raise ValueError("Adjacency reservations changed during collection")
        data = runtime.read_buffer(output, count * 8)
        return tuple(int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, len(data), 8))


def read_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, *, max_children, other_pages=(),
                                      max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Read an explicitly located adjacency tree and validate its bitmap ownership.

    The caller must hold a stable exclusive view and provide every other
    reserved ordinary page. This experimental format has no catalog pointer,
    primary-edge parity check, or transactional index maintenance.
    """
    if (type(max_owned_pages) is not int or not 1 <= max_owned_pages < 2**63 or
            not isinstance(other_pages, (tuple, list)) or len(other_pages) >= max_owned_pages):
        raise ValueError("Invalid bitmap directory reservations")
    root, leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, root_page, max_children=max_children, max_file_pages=max_file_pages)
    children = tuple(leaves)
    if len(children) > max_owned_pages - len(other_pages) - 1:
        raise ValueError("Bitmap directory ownership limit exceeded")
    ownership = validate_rooted_bitmap_directory(
        runtime, write_set, other_pages=(*other_pages, root_page, *children),
        max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    return root, leaves, ownership


def _validate_staged_adjacency_pairs(runtime, write_set, outgoing_root_page, incoming_root_page, edges, *,
                                     max_children, max_edges):
    if type(max_edges) is not int or max_edges < 0:
        raise ValueError("Invalid adjacency edge limit")
    pairs = []
    for row in edges:
        if len(pairs) == max_edges:
            raise ValueError("Adjacency edge limit exceeded")
        if type(row) is not dict or not {"id", "source_id", "target_id", "position"} <= row.keys():
            raise ValueError("Invalid primary edge row")
        edge, source, target, position = (row["id"], row["source_id"], row["target_id"], row["position"])
        if (type(source) is not int or not 0 <= source < 2**63 or
                type(target) is not int or not 1 <= target < 2**63 or
                any(type(value) is not int or not -(2**63) <= value < 2**63 for value in (edge, position))):
            raise ValueError("Invalid primary edge row")
        pairs.append((edge, source, target, position))
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        encoded_rows = bytearray()
        for edge, edge_source, target, position in pairs:
            encoded_rows.extend(edge_source.to_bytes(8, "little"))
            encoded_rows.extend(target.to_bytes(8, "little"))
            encoded_rows.extend((int(position < 0), int(edge < 0)))
            encoded_rows.extend(b"\0" * 6)
            for value in (position, edge):
                encoded_rows.extend(((-value - 1) if value < 0 else value).to_bytes(8, "little"))
        packed = buffer(len(encoded_rows))
        if encoded_rows:
            runtime.write_buffer(packed, bytes(encoded_rows))
        return _validate_staged_packed_adjacency_pairs(
            runtime, write_set, outgoing_root_page, incoming_root_page, packed, len(pairs),
            max_children=max_children, max_edges=max_edges)


def _validate_staged_packed_adjacency_pairs(runtime, write_set, outgoing_root_page, incoming_root_page, packed, count,
                                            *, max_children, max_edges):
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        source = buffer(count * 56)
        _invoke(runtime, 77, 11, packed, buffer(count * 40))
        _invoke(runtime, 77, 10, packed, source, buffer(24), buffer(32))
        root, leaf = buffer(4096), buffer(4096)
        outgoing = [buffer(24) for _ in range(5)]
        incoming = [buffer(32) for _ in range(5)]
        return _invoke(runtime, 77, 9, write_set, outgoing_root_page, incoming_root_page, max_children,
                       min(max_edges, 2**63 - 1), source, root, leaf, *outgoing, *incoming)


def validate_rooted_bitmap_adjacency_indexes(runtime, write_set, outgoing_root_page, incoming_root_page,
                                             edges, *, max_children, max_edges, other_pages=(),
                                             max_directory_pages, max_ranges, max_file_pages, max_owned_pages):
    """Validate two explicitly located owned trees against caller-supplied edge rows.

    Rows and the exclusive locked write-set view must describe the same stable
    snapshot; provide every other reserved page. This does not discover roots,
    load primary rows, validate node semantics or commit.
    """
    if (type(max_owned_pages) is not int or not 1 <= max_owned_pages < 2**63 or
            not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages):
        raise ValueError("Invalid bitmap directory reservations")
    _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, outgoing_root_page, max_children=max_children, max_file_pages=max_file_pages)
    _, in_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, incoming_root_page, max_children=max_children, max_file_pages=max_file_pages)
    reservations = (*other_pages, outgoing_root_page, *out_leaves, incoming_root_page, *in_leaves)
    ownership = validate_rooted_bitmap_directory(
        runtime, write_set, other_pages=reservations, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    count = _validate_staged_adjacency_pairs(
        runtime, write_set, outgoing_root_page, incoming_root_page, edges,
        max_children=max_children, max_edges=max_edges)
    return {"edges": count, "ownership": ownership}


def _validate_catalog_draft_limits(*, table_count, other_pages, max_directory_pages, max_ranges,
                                   max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    for number, name in ((max_value_bytes, "value byte limit"), (max_records, "record limit"),
                         (max_total_bytes, "total byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for value, name in ((max_directory_pages, "maximum directory pages"), (max_ranges, "maximum ranges"),
                        (max_file_pages, "maximum file pages"), (max_owned_pages, "maximum owned pages")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages:
        raise ValueError("Invalid bitmap directory reservations")
    if any(type(page) is not int or not 2 <= page < 2**63 for page in other_pages):
        raise ValueError("Invalid bitmap directory reservation")


def _validate_unindexed_catalog_gubid_draft(
        runtime, write_set, *, table_count, other_pages, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_value_bytes, max_records, max_total_bytes, max_write_set_bytes=None):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    _validate_catalog_draft_limits(
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        packed = _invoke(runtime, 6, 10, len(other_pages) * 8)
        resources.callback(_invoke, runtime, 6, 17, packed)
        summary = _invoke(runtime, 6, 10, 16)
        resources.callback(_invoke, runtime, 6, 17, summary)
        if other_pages:
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in other_pages))
        arguments = (write_set, packed, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                     table_count, max_records, max_value_bytes, max_total_bytes,
                     ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER))
        count = (_invoke(runtime, 77, 44, *arguments, summary) if max_write_set_bytes is None else
                 _invoke(runtime, 77, 45, *arguments, max_write_set_bytes, summary))
        data = runtime.read_buffer(summary, 16)
        records, total = (int.from_bytes(data[offset:offset + 8], "little") for offset in (0, 8))
        if count != records:
            raise ValueError("Catalog record count changed during validation")
    return {"table_count": table_count, "record_count": records, "record_bytes": total, "profile": "draft"}


def _indexed_catalog_draft_result(runtime, count, summary, table_count):
    data = runtime.read_buffer(summary, 24)
    records, total, edges = (int.from_bytes(data[offset:offset + 8], "little") for offset in (0, 8, 16))
    if count != records:
        raise ValueError("Indexed catalog record count changed during validation")
    return {"catalog": {"table_count": table_count, "record_count": records, "record_bytes": total,
                        "profile": "draft"}, "edges": edges}


def _validate_explicit_indexed_catalog_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, *, table_count, max_children,
        max_scanned_edges, other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    _validate_catalog_draft_limits(
        table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    if any(type(root) is not int or not 2 <= root < 2**63 for root in (outgoing_root_page, incoming_root_page)):
        raise ValueError("Invalid adjacency root page ID")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    with ExitStack() as resources:
        packed = _invoke(runtime, 6, 10, len(other_pages) * 8)
        resources.callback(_invoke, runtime, 6, 17, packed)
        summary = _invoke(runtime, 6, 10, 24)
        resources.callback(_invoke, runtime, 6, 17, summary)
        if other_pages:
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in other_pages))
        count = _invoke(runtime, 77, 42, write_set, packed, max_directory_pages, max_ranges, max_file_pages,
                        max_owned_pages, outgoing_root_page, incoming_root_page, max_children, max_scanned_edges,
                        table_count, max_records, max_value_bytes, max_total_bytes,
                        ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), summary)
        return _indexed_catalog_draft_result(runtime, count, summary, table_count)


def _validate_discovered_indexed_catalog_gubid_draft(
        runtime, write_set, *, table_count, max_children, max_scanned_edges, max_write_set_bytes,
        other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    _validate_catalog_draft_limits(
        table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    with ExitStack() as resources:
        packed = _invoke(runtime, 6, 10, len(other_pages) * 8)
        resources.callback(_invoke, runtime, 6, 17, packed)
        summary = _invoke(runtime, 6, 10, 24)
        resources.callback(_invoke, runtime, 6, 17, summary)
        if other_pages:
            runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in other_pages))
        count = _invoke(runtime, 77, 43, write_set, packed, max_directory_pages, max_ranges, max_file_pages,
                        max_owned_pages, max_children, max_scanned_edges, table_count, max_records,
                        max_value_bytes, max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER),
                        max_write_set_bytes, summary)
        return _indexed_catalog_draft_result(runtime, count, summary, table_count)


def validate_rooted_bitmap_catalog_adjacency(runtime, write_set, outgoing_root_page, incoming_root_page, *,
                                             table_count, max_children, max_scanned_edges, profile="draft",
                                             other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                             max_owned_pages, max_value_bytes, max_records, max_total_bytes,
                                             _discovered_write_set=None, _gubid_draft=False):
    """Validate a rooted catalog and both indexes against its own edge rows.

    The exclusive write-set/cache view and complete other reservations must
    remain stable. Root IDs are supplied by the caller, not catalog metadata.
    """
    if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
        raise ValueError("Invalid rooted graph edge scan limit")
    if type(_gubid_draft) is not bool or (_gubid_draft and profile != "draft"):
        raise ValueError("Native catalog validation only supports the draft profile")
    if (type(max_owned_pages) is not int or not 1 <= max_owned_pages < 2**63 or
            not isinstance(other_pages, (tuple, list)) or len(other_pages) > max_owned_pages):
        raise ValueError("Invalid bitmap directory reservations")
    if _gubid_draft and _discovered_write_set is None:
        return _validate_explicit_indexed_catalog_gubid_draft(
            runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
            max_children=max_children, max_scanned_edges=max_scanned_edges, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)
    if _gubid_draft:
        reservations = other_pages
    else:
        index_pages = _collect_rooted_bitmap_index_reservations_gubid(
            runtime, write_set, outgoing_root_page, incoming_root_page, max_children=max_children,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        reservations = (*other_pages, *index_pages)
    options = dict(table_count=table_count, other_pages=reservations, max_directory_pages=max_directory_pages,
                   max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                   max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    catalog = (validate_rooted_bitmap_catalog_gubid_draft(
        runtime, write_set, _index_roots=(outgoing_root_page, incoming_root_page, max_children), **options)
        if _gubid_draft
               else validate_rooted_bitmap_catalog(runtime, write_set, profile=profile, **options))
    if _discovered_write_set is not None:
        count = _invoke(runtime, 77, 39, _discovered_write_set, max_children, max_scanned_edges)
    else:
        with ExitStack() as resources:
            directory = _invoke(runtime, 6, 10, 4096)
            resources.callback(_invoke, runtime, 6, 17, directory)
            _invoke(runtime, 18, 4, write_set, 1, directory)
            count = _invoke(runtime, 77, 38, write_set, directory, outgoing_root_page, incoming_root_page,
                            max_children, max_scanned_edges)
    return {"catalog": catalog, "edges": count}


def validate_rooted_bitmap_catalog_adjacency_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, *, table_count, max_children,
        max_scanned_edges, other_pages=(), max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Validate a draft catalog and both indexes without SQLite.

    Requires a stable exclusive view and complete external reservations.
    This does not validate executable/library semantics or authorize publication.
    """
    return validate_rooted_bitmap_catalog_adjacency(
        runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
        max_children=max_children, max_scanned_edges=max_scanned_edges, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, _gubid_draft=True)


def _stage_legacy_root_projection(runtime, private):
    with ExitStack() as resources:
        source = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, source)
        directory = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, directory)
        _invoke(runtime, 77, 14, private, source, directory)


def validate_discovered_rooted_bitmap_catalog(runtime, write_set, *, table_count, max_children,
                                              max_scanned_edges, max_write_set_bytes, profile="draft",
                                              other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                              max_owned_pages, max_value_bytes, max_records, max_total_bytes,
                                              _gubid_draft=False):
    """Validate discovered metadata, catalog and, when present, index parity.

    The exclusive cache/write-set view and complete external reservations must
    remain stable. Version 3 validation uses a private version 2 projection,
    never a migration; it needs capacity to stage the projected directory.
    """
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
        raise ValueError("Invalid rooted graph edge scan limit")
    if type(_gubid_draft) is not bool or (_gubid_draft and profile != "draft"):
        raise ValueError("Native catalog validation only supports the draft profile")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    metadata = inspect_rooted_bitmap_index_metadata(runtime, write_set, max_children=max_children, **limits)
    if _gubid_draft and metadata["version"] == 3 and metadata["manifest_page"] is not None:
        result = _validate_discovered_indexed_catalog_gubid_draft(
            runtime, write_set, table_count=table_count, max_children=max_children,
            max_scanned_edges=max_scanned_edges, max_write_set_bytes=max_write_set_bytes, **limits,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        return {"metadata": metadata, **result}
    if _gubid_draft and metadata["version"] == 3:
        catalog = _validate_unindexed_catalog_gubid_draft(
            runtime, write_set, table_count=table_count, max_write_set_bytes=max_write_set_bytes, **limits,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        return {"metadata": metadata, "catalog": catalog, "edges": None}
    validation = limits | dict(table_count=table_count, profile=profile, max_value_bytes=max_value_bytes,
                               max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        projected = write_set
        if metadata["version"] == 3:
            private = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, private)
            _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
            _stage_legacy_root_projection(runtime, private)
            projected = private
        manifest = metadata["manifest_page"]
        if manifest is None:
            if _gubid_draft:
                catalog = validate_rooted_bitmap_catalog_gubid_draft(
                    runtime, projected, **{key: value for key, value in validation.items() if key != "profile"})
            else:
                catalog = validate_rooted_bitmap_catalog(runtime, projected, **validation)
            edges = None
        else:
            validation["other_pages"] = (*other_pages, manifest)
            result = validate_rooted_bitmap_catalog_adjacency(
                runtime, projected, metadata["outgoing_root"], metadata["incoming_root"],
                max_children=max_children, max_scanned_edges=max_scanned_edges,
                _discovered_write_set=write_set, _gubid_draft=_gubid_draft, **validation)
            catalog, edges = result["catalog"], result["edges"]
        return {"metadata": metadata, "catalog": catalog, "edges": edges}


def validate_discovered_rooted_bitmap_catalog_gubid_draft(
        runtime, write_set, *, table_count, max_children, max_scanned_edges, max_write_set_bytes,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes):
    """Validate a versioned draft catalog and any discovered indexes without SQLite.

    Requires a stable exclusive view and complete external reservations.
    This does not validate executable/library semantics or authorize publication.
    """
    return validate_discovered_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        max_write_set_bytes=max_write_set_bytes, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, _gubid_draft=True)


def build_rooted_bitmap_adjacency_indexes(runtime, write_set, *, table_count, max_children, max_scanned_edges,
                                          other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                          max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
                                          max_records, max_total_bytes):
    """Build new adjacency indexes from a validated catalog on a private write set.

    The exclusive view and complete other reservations must remain stable.
    Returns the two new root IDs and edge count; the caller must retain those
    IDs and commit separately. It does not retire existing indexes or publish
    root pointers. Discard the original after an unexpected final-copy failure.
    """
    from .adjacency_key import incoming_key, outgoing_key
    from .adjacency_leaf import INCOMING, OUTGOING
    from .adjacency_root import empty_root

    if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
        raise ValueError("Invalid rooted graph edge scan limit")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    outgoing, incoming = [], []
    with closing(_iter_validated_rooted_graph_edges(
            runtime, write_set, table_count=table_count, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_scanned_edges=max_scanned_edges)) as edges:
        for edge in edges:
            outgoing.append(outgoing_key(edge["source_id"], edge["position"], edge["id"]))
            incoming.append(incoming_key(edge["target_id"], edge["source_id"], edge["position"], edge["id"]))
    roots = plan_rooted_bitmap_pages(
        runtime, write_set, 2, **limits, max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    ownership = validate_rooted_bitmap_directory(runtime, write_set, **limits)
    descriptors, _ = read_bitmap_directory(runtime, write_set, ownership["directory_head"],
                                           max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, sequence, descriptor = buffer(size), buffer(len(descriptors)), buffer(32)
        verify, image, bitmap, target = (buffer(4096) for _ in range(4))
        indexes, images = buffer(16), buffer(8192)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(sequence, descriptors)
        for page, direction in zip(roots, (OUTGOING, INCOMING)):
            runtime.write_buffer(image, empty_root(direction))
            _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, page,
                    image, bitmap, target, indexes, images)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        for key in sorted(outgoing):
            inserted, _ = insert_rooted_bitmap_adjacency_key(
                runtime, private, roots[0], key, max_children=max_children,
                **(limits | {"other_pages": (*other_pages, roots[1])}),
                max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
            if not inserted:
                raise ValueError("Duplicate outgoing adjacency key")
        _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
            runtime, private, roots[0], max_children=max_children, max_file_pages=max_file_pages)
        for key in sorted(incoming):
            inserted, _ = insert_rooted_bitmap_adjacency_key(
                runtime, private, roots[1], key, max_children=max_children,
                **(limits | {"other_pages": (*other_pages, roots[0], *out_leaves)}),
                max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
            if not inserted:
                raise ValueError("Duplicate incoming adjacency key")
        validate_rooted_bitmap_catalog_adjacency(
            runtime, private, *roots, table_count=table_count, max_children=max_children,
            max_scanned_edges=max_scanned_edges, **limits, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"outgoing_root": roots[0], "incoming_root": roots[1], "edges": len(outgoing)}


def stage_discoverable_rooted_bitmap_indexes(runtime, write_set, *, table_count, max_children, max_scanned_edges,
                                              other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                              max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
                                              max_records, max_total_bytes):
    """Stage version 3 metadata and new indexes atomically in a private copy.

    Requires a stable exclusive view and complete external reservations.
    This does not commit or make ordinary version 3 mutations safe. Discard the
    original after an unexpected failure during the final buffer copy.
    """
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    edits = dict(max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    validation = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private = buffer(size)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        built = build_rooted_bitmap_adjacency_indexes(runtime, private, **limits, **edits, **validation)
        roots = (built["outgoing_root"], built["incoming_root"])
        _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
            runtime, private, roots[0], max_children=max_children, max_file_pages=max_file_pages)
        _, in_leaves = _read_rooted_bitmap_adjacency_tree_pages(
            runtime, private, roots[1], max_children=max_children, max_file_pages=max_file_pages)
        reserved = (*other_pages, roots[0], *out_leaves, roots[1], *in_leaves)
        indexed_limits = limits | {"other_pages": reserved}
        manifest, = plan_rooted_bitmap_pages(runtime, private, 1, **indexed_limits, **edits)
        ownership = validate_rooted_bitmap_directory(runtime, private, **indexed_limits)
        descriptors, _ = read_bitmap_directory(runtime, private, ownership["directory_head"],
                                               max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor = buffer(len(descriptors)), buffer(32)
        verify, image, bitmap, target = (buffer(4096) for _ in range(4))
        indexes, images, directory = buffer(16), buffer(8192), buffer(4096)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 75, 1, image, *roots)
        _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, manifest,
                image, bitmap, target, indexes, images)
        _invoke(runtime, 18, 4, private, 1, image)
        _invoke(runtime, 76, 12, image, directory)
        _invoke(runtime, 76, 11, directory, manifest)
        _invoke(runtime, 18, 5, private, 1, directory)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_discovered_rooted_bitmap_catalog(
            runtime, private, **limits, **validation, max_write_set_bytes=max_write_set_bytes)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return built | {"manifest_page": manifest}


def drop_rooted_bitmap_adjacency_indexes(runtime, write_set, outgoing_root_page, incoming_root_page, *,
                                         table_count, max_children, max_scanned_edges, other_pages=(),
                                         max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                         max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                         max_total_bytes):
    """Retire a validated, explicitly located index pair on a private write set.

    The caller must retain all other reservations and keep the exclusive view
    stable. The catalog has no index root pointers to update. This does not
    commit; discard the original after an unexpected final-copy failure.
    """
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog_adjacency(
        runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
        max_children=max_children, max_scanned_edges=max_scanned_edges, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, outgoing_root_page, max_children=max_children, max_file_pages=max_file_pages)
    _, in_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, incoming_root_page, max_children=max_children, max_file_pages=max_file_pages)
    removed = tuple(sorted((outgoing_root_page, *out_leaves, incoming_root_page, *in_leaves)))
    ownership = validate_rooted_bitmap_directory(
        runtime, write_set, **(limits | {"other_pages": (*other_pages, *removed)}))
    descriptors, _ = read_bitmap_directory(runtime, write_set, ownership["directory_head"],
                                           max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, sequence, descriptor = buffer(size), buffer(len(descriptors)), buffer(32)
        verify, bitmap, target = (buffer(4096) for _ in range(3))
        indexes, images = buffer(8), buffer(4096)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(sequence, descriptors)
        for page in removed:
            _invoke(runtime, 18, 6, private, page)
            _invoke(runtime, 64, 3, private, sequence, descriptor, ids, verify, page,
                    bitmap, target, indexes, images)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_catalog(
            runtime, private, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return removed


def replace_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, root, leaves, *,
                                         max_children, other_pages=(), max_directory_pages, max_ranges,
                                         max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages):
    """Replace images of an explicitly owned adjacency tree on a private write set.

    The root and complete child ID set must remain unchanged. The caller must
    hold the locked view stable, provide all other reservations, coordinate
    primary-edge changes and commit separately. Discard the original write set
    after an unexpected failure while copying the completed private set back.
    """
    from .adjacency_tree import validate_tree

    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    limits = dict(max_children=max_children, other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    previous_root, previous_leaves, _ = read_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, **limits)
    validate_tree(root, leaves)
    if root[8] != previous_root[8]:
        raise ValueError("Adjacency tree direction must remain unchanged")
    if set(leaves) != set(previous_leaves):
        raise ValueError("Adjacency child page IDs must remain unchanged")
    changed = [(root_page, root)] if root != previous_root else []
    changed.extend((child, leaves[child]) for child in previous_leaves if leaves[child] != previous_leaves[child])
    if not changed:
        return 0
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        page = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, page)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        for page_id, image in changed:
            runtime.write_buffer(page, image)
            _invoke(runtime, 18, 5, private, page_id, page)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        read_rooted_bitmap_adjacency_tree(runtime, private, root_page, **limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return len(changed)


def stage_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, root, leaves, *,
                                       max_children, other_pages=(), max_directory_pages, max_ranges,
                                       max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages):
    """Stage an owned adjacency tree, claiming new and releasing removed leaves.

    Page IDs are caller-selected; all other reservations and graph semantics
    remain caller responsibilities. Changes use a private write set and are
    not committed. Discard the original after an unexpected final-copy failure.
    """
    from .adjacency_tree import validate_tree

    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    limits = dict(max_children=max_children, other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    previous_root, previous_leaves, ownership = read_rooted_bitmap_adjacency_tree(
        runtime, write_set, root_page, **limits)
    validate_tree(root, leaves)
    if root[8] != previous_root[8]:
        raise ValueError("Adjacency tree direction must remain unchanged")
    if len(leaves) > max_children or len(leaves) > max_owned_pages - len(other_pages) - 1:
        raise ValueError("Adjacency child or ownership limit exceeded")
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if any(child < 2 or child >= pages or child == root_page for child in leaves):
        raise ValueError("Invalid adjacency child page ID")
    added = sorted(set(leaves) - set(previous_leaves))
    removed = sorted(set(previous_leaves) - set(leaves))
    changed = [(root_page, root)] if root != previous_root else []
    changed.extend((child, leaves[child]) for child in sorted(previous_leaves.keys() & leaves.keys())
                   if leaves[child] != previous_leaves[child])
    if not added and not removed and not changed:
        return {"claimed": (), "released": (), "updated": 0}
    descriptors, _ = read_bitmap_directory(runtime, write_set, ownership["directory_head"],
                                           max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, sequence, descriptor = buffer(size), buffer(len(descriptors)), buffer(32)
        verify, image, bitmap, target = (buffer(4096) for _ in range(4))
        indexes, images = buffer(16), buffer(8192)
        release_indexes, release_images = buffer(8), buffer(4096)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(sequence, descriptors)
        for page_id, content in changed:
            runtime.write_buffer(image, content)
            _invoke(runtime, 18, 5, private, page_id, image)
        for child in removed:
            _invoke(runtime, 18, 6, private, child)
            _invoke(runtime, 64, 3, private, sequence, descriptor, ids, verify, child,
                    bitmap, target, release_indexes, release_images)
        for child in added:
            runtime.write_buffer(image, leaves[child])
            _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, child,
                    image, bitmap, target, indexes, images)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        read_rooted_bitmap_adjacency_tree(runtime, private, root_page, **limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"claimed": tuple(added), "released": tuple(removed), "updated": len(changed)}


def _stage_owned_adjacency_leaf_edit(runtime, write_set, root_page, key, *, max_children,
                                     max_write_set_bytes, max_staged_pages, insert):
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    if _invoke(runtime, 6, 11, write_set) > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        root, leaf = buffer(4096), buffer(4096)
        keys = [buffer(len(key)) for _ in range(3)]
        query = buffer(len(key))
        runtime.write_buffer(query, key)
        indexes, images, one_index, one_image = buffer(16), buffer(8192), buffer(8), buffer(4096)
        return _invoke(runtime, 77, 5, write_set, root_page, root, leaf, *keys, max_children, query,
                       indexes, images, int(insert), max_staged_pages, one_index, one_image)


def _edit_private_adjacency_leaf_endpoint(runtime, root, leaf, key, child, *, create):
    with ExitStack() as resources:
        def buffer(data):
            handle = _invoke(runtime, 6, 10, len(data))
            resources.callback(_invoke, runtime, 6, 17, handle)
            runtime.write_buffer(handle, data)
            return handle

        root_page, leaf_page, query = buffer(root), buffer(leaf), buffer(key)
        if create:
            _invoke(runtime, 77, 7, root_page, leaf_page, query, child)
        else:
            scratch = buffer(bytes(len(key)))
            _invoke(runtime, 77, 8, root_page, leaf_page, query, scratch, child)
        return runtime.read_buffer(root_page, 4096), runtime.read_buffer(leaf_page, 4096)


def _retire_owned_adjacency_leaf(runtime, write_set, root_page, key, child, ownership, *, max_children,
                                  other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                  max_write_set_bytes, max_staged_pages):
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    descriptors, _ = read_bitmap_directory(runtime, write_set, ownership["directory_head"],
                                           max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, query, sequence, descriptor, verify = (
            buffer(length) for length in (size, len(key), len(descriptors), 32, 4096))
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        scratch = [buffer(length) for length in
                   (4096, 4096, len(key), len(key), len(key), len(key), 4096, 4096, 8, 4096)]
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(query, key)
        runtime.write_buffer(sequence, descriptors)
        released = _invoke(runtime, 77, 25, private, root_page, query, max_children, max_staged_pages,
                           sequence, descriptor, ids, verify, *scratch)
        if released != child:
            raise ValueError("Adjacency leaf changed during retirement")
        read_rooted_bitmap_adjacency_tree(
            runtime, private, root_page, max_children=max_children, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return released


def _allocate_owned_adjacency_leaf(runtime, write_set, root_page, key, ownership, *, max_children,
                                   other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                   max_write_set_bytes, max_staged_pages, split):
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    descriptors, _ = read_bitmap_directory(runtime, write_set, ownership["directory_head"],
                                           max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, query, sequence, descriptor, verify = (
            buffer(length) for length in (size, len(key), len(descriptors), 32, 4096))
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        scratch = [buffer(length) for length in
                   (4096, 4096, *((4096,) if split else ()), len(key), len(key), len(key),
                    8, 4096, 4096, 16, 8192)]
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(query, key)
        runtime.write_buffer(sequence, descriptors)
        child = _invoke(runtime, 77, 31 if split else 28, private, root_page, query, max_children, max_staged_pages,
                        sequence, descriptor, ids, verify, *scratch)
        read_rooted_bitmap_adjacency_tree(
            runtime, private, root_page, max_children=max_children, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return child


def insert_rooted_bitmap_adjacency_key(runtime, write_set, root_page, key, *, max_children, other_pages=(),
                                       max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                       max_write_set_bytes, max_staged_pages):
    """Stage a key insertion with a lowest-free-page split when needed.

    The root is caller-located and the caller must keep the exclusive view and
    reservations stable, coordinate primary edges and commit separately.
    """
    from .adjacency_leaf import HEADER_SIZE, KEY_SIZES, PAGE_SIZE, find_leaf, read_leaf
    from .adjacency_root import read_root, route_root

    limits = dict(max_children=max_children, other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    root, leaves, ownership = read_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, **limits)
    kind, _ = read_root(root)
    child = route_root(root, key)
    if child is None:
        new_child = _allocate_owned_adjacency_leaf(
            runtime, write_set, root_page, key, ownership, **limits,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, split=False)
        return True, new_child
    _, present = find_leaf(leaves[child], key)
    needs_child = not present and len(read_leaf(leaves[child])[1]) == (PAGE_SIZE - HEADER_SIZE) // KEY_SIZES[kind]
    if not needs_child:
        inserted = _stage_owned_adjacency_leaf_edit(
            runtime, write_set, root_page, key, max_children=max_children,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, insert=True)
        return bool(inserted), None
    new_child = _allocate_owned_adjacency_leaf(
        runtime, write_set, root_page, key, ownership, **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, split=True)
    return True, new_child


def delete_rooted_bitmap_adjacency_key(runtime, write_set, root_page, key, *, max_children, other_pages=(),
                                       max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                       max_write_set_bytes, max_staged_pages):
    """Stage a key deletion and release an emptied leaf; do not merge others."""
    from .adjacency_leaf import find_leaf, read_leaf
    from .adjacency_root import route_root

    limits = dict(max_children=max_children, other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    root, leaves, ownership = read_rooted_bitmap_adjacency_tree(runtime, write_set, root_page, **limits)
    child = route_root(root, key)
    if child is not None:
        _, present = find_leaf(leaves[child], key)
        if not present or len(read_leaf(leaves[child])[1]) > 1:
            deleted = _stage_owned_adjacency_leaf_edit(
                runtime, write_set, root_page, key, max_children=max_children,
                max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, insert=False)
            return bool(deleted), None
        released = _retire_owned_adjacency_leaf(
            runtime, write_set, root_page, key, child, ownership, **limits,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
        return True, released
    else:
        deleted, released = False, None
    stage_rooted_bitmap_adjacency_tree(
        runtime, write_set, root_page, root, leaves, **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    return deleted, released


def inspect_rooted_bitmap_capacity(runtime, write_set, *, other_pages=(), max_directory_pages,
                                   max_ranges, max_file_pages, max_owned_pages):
    """Report free pages per validated bitmap range in a stable rooted view."""
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    view = validate_rooted_bitmap_directory(runtime, write_set, **limits)
    descriptors, directory_pages = read_bitmap_directory(
        runtime, write_set, view["directory_head"], max_pages=max_directory_pages, max_ranges=max_ranges)
    with ExitStack() as resources:
        descriptor = _invoke(runtime, 6, 10, 32)
        resources.callback(_invoke, runtime, 6, 17, descriptor)
        bitmap = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, bitmap)
        ranges = []
        for offset in range(0, len(descriptors), 32):
            runtime.write_buffer(descriptor, descriptors[offset:offset + 32])
            first = _invoke(runtime, 60, 3, descriptor)
            count = _invoke(runtime, 60, 4, descriptor)
            bitmap_page = _invoke(runtime, 60, 5, descriptor)
            _invoke(runtime, 18, 4, write_set, bitmap_page, bitmap)
            free = _invoke(runtime, 25, 2, bitmap)
            ranges.append({"first_page": first, "page_count": count,
                           "bitmap_page": bitmap_page, "free_pages": free})
        cache = _invoke(runtime, 18, 9, write_set)
        return {"file_pages": _invoke(runtime, 11, 6, cache), "table_count": view["table_count"],
                "ordinary_pages": view["ordinary_pages"], "directory_pages": list(directory_pages),
                "free_pages": sum(item["free_pages"] for item in ranges), "ranges": ranges}


def _read_rooted_bitmap_leaf_value(runtime, write_set, leaf, overflow, key, max_value_bytes):
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        if _invoke(runtime, 13, 2, leaf, key) == -1:
            return None
        envelope_size = _invoke(runtime, 13, 3, leaf, key)
        envelope = buffer(envelope_size)
        _invoke(runtime, 13, 4, leaf, key, envelope, 0)
        kind = _invoke(runtime, 23, 3, envelope)
        length = _invoke(runtime, 23, 4, envelope)
        if length > max_value_bytes:
            raise ValueError("Bitmap directory value exceeds limit")
        output = buffer(length)
        if kind == 0:
            _invoke(runtime, 23, 6, envelope, 0, output, 0, length)
        else:
            first = _invoke(runtime, 23, 5, envelope)
            if _invoke(runtime, 21, 5, write_set, first, overflow, output, 0) != length:
                raise ValueError("Bitmap directory overflow length mismatch")
        return runtime.read_buffer(output, length)


def get_rooted_bitmap_value(runtime, write_set, table, key, *, other_pages=(),
                            max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                            max_value_bytes):
    """Read one bounded value from a validated, exclusively locked rooted view.

    Returns None for an absent key and bytes for a present value, including
    empty bytes. The caller must keep the cache and staged view stable.
    """
    for number, name in ((table, "table"), (key, "key")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_value_bytes) is not int or not 0 <= max_value_bytes < 2**63:
        raise ValueError("Invalid bitmap directory value byte limit")
    validate_rooted_bitmap_directory(
        runtime, write_set, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    return _get_validated_rooted_bitmap_value(runtime, write_set, table, key, max_value_bytes=max_value_bytes)


def _get_validated_rooted_bitmap_value(runtime, write_set, table, key, *, max_value_bytes):
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory, root_page, leaf, overflow = (buffer(4096) for _ in range(4))
        _invoke(runtime, 18, 4, write_set, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, write_set, root, root_page)
        leaf_id = _invoke(runtime, 14, 3, root_page, key)
        _invoke(runtime, 18, 4, write_set, leaf_id, leaf)
        return _read_rooted_bitmap_leaf_value(runtime, write_set, leaf, overflow, key, max_value_bytes)


def scan_rooted_bitmap_values(runtime, write_set, table, *, other_pages=(),
                              max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                              max_value_bytes, max_records, max_total_bytes):
    """Return all table values in key order under explicit record and byte limits.

    The caller holds the exclusive lock and keeps the cache and view stable.
    No partial result is returned if a limit or validation check fails.
    """
    if type(table) is not int or not 1 <= table < 2**63:
        raise ValueError("Invalid bitmap directory table")
    for number, name in ((max_value_bytes, "value byte limit"), (max_records, "record limit"),
                         (max_total_bytes, "total byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_directory(runtime, write_set, **limits)
    return _scan_validated_rooted_bitmap_values(runtime, write_set, table, max_value_bytes=max_value_bytes,
                                                 max_records=max_records, max_total_bytes=max_total_bytes)


def rooted_bitmap_values_page(runtime, write_set, table, *, start_key=1, max_results, other_pages=(),
                              max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                              max_value_bytes, max_total_bytes):
    """Return one physical-key page and an inclusive next key from a stable locked view.

    The caller must keep the lock, cache, staged view and reservations unchanged
    across pages. Ownership validation is not bounded by the result limits.
    """
    for number, name in ((table, "table"), (start_key, "start key"), (max_results, "result limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_value_bytes, "value byte limit"), (max_total_bytes, "total byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    validate_rooted_bitmap_directory(
        runtime, write_set, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    return _rooted_bitmap_values_page_validated(
        runtime, write_set, table, start_key=start_key, max_results=max_results,
        max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)


def rooted_bitmap_values_reverse_page(runtime, write_set, table, *, start_key=2**63 - 1, max_results,
                                      other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                      max_owned_pages, max_value_bytes, max_total_bytes):
    """Return one descending physical-key page and an inclusive next key."""
    for number, name in ((table, "table"), (start_key, "start key"), (max_results, "result limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_value_bytes, "value byte limit"), (max_total_bytes, "total byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    validate_rooted_bitmap_directory(
        runtime, write_set, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    return _rooted_bitmap_values_page_validated(
        runtime, write_set, table, start_key=start_key, max_results=max_results,
        max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes, reverse=True)


def _rooted_bitmap_values_page_validated(runtime, write_set, table, *, start_key, max_results,
                                         max_value_bytes, max_total_bytes, reverse=False):
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory, root_page, leaf, overflow = (buffer(4096) for _ in range(4))
        _invoke(runtime, 18, 4, write_set, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, write_set, root, root_page)
        leaf_id = _invoke(runtime, 14, 3, root_page, start_key)
        count = _invoke(runtime, 14, 2, root_page)
        start = next(index for index in range(count) if _invoke(runtime, 14, 5, root_page, index) == leaf_id)
        records, total = [], 0
        indexes = range(start, -1, -1) if reverse else range(start, count)
        for index in indexes:
            _invoke(runtime, 18, 4, write_set, _invoke(runtime, 14, 5, root_page, index), leaf)
            bound = (start_key if index == start else 2**63 - 1) if reverse else (
                start_key - 1 if index == start else 0)
            while True:
                key = _invoke(runtime, 13, 9 if reverse else 7, leaf, bound)
                if not key:
                    break
                if len(records) == max_results:
                    return records, key
                value = _read_rooted_bitmap_leaf_value(
                    runtime, write_set, leaf, overflow, key, min(max_value_bytes, max_total_bytes - total))
                if value is None:
                    raise ValueError("Bitmap directory view changed during scan")
                total += len(value)
                records.append((key, value))
                bound = key - 1 if reverse else key
        return records, None


def _scan_validated_rooted_bitmap_values(runtime, write_set, table, *, max_value_bytes, max_records,
                                         max_total_bytes):
    with closing(_iter_validated_rooted_bitmap_values(
            runtime, write_set, table, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)) as records:
        return list(records)


def _iter_validated_rooted_bitmap_values(runtime, write_set, table, *, max_value_bytes, max_records,
                                         max_total_bytes):
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory, root_page, leaf, overflow = (buffer(4096) for _ in range(4))
        _invoke(runtime, 18, 4, write_set, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, write_set, root, root_page)
        count = _invoke(runtime, 14, 2, root_page)
        records, total = 0, 0
        for index in range(count):
            leaf_id = _invoke(runtime, 14, 5, root_page, index)
            _invoke(runtime, 18, 4, write_set, leaf_id, leaf)
            key = 0
            while True:
                key = _invoke(runtime, 13, 7, leaf, key)
                if not key:
                    break
                if records >= max_records:
                    raise ValueError("Bitmap directory record limit exceeded")
                value = _read_rooted_bitmap_leaf_value(
                    runtime, write_set, leaf, overflow, key, min(max_value_bytes, max_total_bytes - total))
                if value is None:
                    raise ValueError("Bitmap directory view changed during scan")
                total += len(value)
                records += 1
                yield key, value


def _iter_validated_rooted_catalog_records(runtime, write_set, tables, *, max_value_bytes, max_records,
                                           max_total_bytes):
    count, total = 0, 0
    for table in tables:
        with closing(_iter_validated_rooted_bitmap_values(
                runtime, write_set, table, max_value_bytes=max_value_bytes,
                max_records=max_records - count, max_total_bytes=max_total_bytes - total)) as rows:
            for key, data in rows:
                count += 1
                total += len(data)
                yield table, key, data


def _rooted_catalog_tables(runtime, write_set, *, table_count, other_pages, max_directory_pages,
                           max_ranges, max_file_pages, max_owned_pages,
                           max_value_bytes, max_records, max_total_bytes, _gubid_directory=False,
                           _gubid_index_roots=None):
    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Native catalog requires nine or ten tables")
    for number, name in ((max_value_bytes, "value byte limit"), (max_records, "record limit"),
                         (max_total_bytes, "total byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    if _gubid_directory:
        with _rooted_view(runtime, write_set) as (roots, head, count):
            view = _validate_bitmap_directory_gubid(
                runtime, write_set, roots, head, index_roots=_gubid_index_roots, **limits)
            view["table_count"] = count
    else:
        view = validate_rooted_bitmap_directory(runtime, write_set, **limits)
    if view["table_count"] != table_count:
        raise ValueError("Bitmap directory does not contain the required catalog tables")
    with ExitStack() as resources:
        directory = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, directory)
        _invoke(runtime, 18, 4, write_set, 1, directory)
        _invoke(runtime, 68, 57, directory, table_count)
    return list(range(1, table_count + 1))


def validate_rooted_bitmap_catalog(runtime, write_set, *, table_count, profile="draft", other_pages=(),
                                   max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                   max_value_bytes, max_records, max_total_bytes):
    """Validate provisional catalog rows and optionally compiler semantics.

    Requires exactly the nine or ten catalog tables. Records are streamed to
    the existing SQLite-backed catalog validator.
    """
    import sqlite3
    from .catalog_interchange import _load_records, decode_catalog_record
    from .native_catalog import _validate_catalog_semantics

    if profile not in ("draft", "executable", "library"):
        raise ValueError("Invalid native catalog validation profile")
    tables = _rooted_catalog_tables(
        runtime, write_set, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    count, total = 0, 0

    def records():
        nonlocal count, total
        for table in tables:
            with closing(_iter_validated_rooted_bitmap_values(
                    runtime, write_set, table, max_value_bytes=max_value_bytes,
                    max_records=max_records - count, max_total_bytes=max_total_bytes - total)) as rows:
                for key, data in rows:
                    decode_catalog_record(table, key, data, table_count=table_count)
                    count += 1
                    total += len(data)
                    yield table, key, data

    with closing(records()) as stream:
        if profile == "draft":
            with closing(sqlite3.connect(":memory:")) as connection:
                _load_records(connection, stream, table_count=table_count, multi_bitmap=True)
        else:
            _validate_catalog_semantics(stream, profile, table_count=table_count, multi_bitmap=True)
    native_count, native_total = _validate_rooted_catalog_gubid(
        runtime, write_set, table_count=table_count, max_records=max_records,
        max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)
    if (native_count, native_total) != (count, total):
        raise ValueError("Rooted catalog view changed during record validation")
    return {"table_count": table_count, "record_count": count, "record_bytes": total,
            "profile": profile}


def validate_rooted_bitmap_catalog_gubid_draft(runtime, write_set, *, table_count, other_pages=(),
                                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                               max_value_bytes, max_records, max_total_bytes, _index_roots=None):
    """Experimentally validate a draft rooted catalog without SQLite.

    The exclusive view and complete external reservations must remain stable.
    This does not validate executable/library semantics or authorize a switch.
    """
    if _index_roots is None:
        return _validate_unindexed_catalog_gubid_draft(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)
    _rooted_catalog_tables(
        runtime, write_set, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, _gubid_directory=True, _gubid_index_roots=_index_roots)
    count, total = _validate_rooted_catalog_gubid(
        runtime, write_set, table_count=table_count, max_records=max_records,
        max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)
    return {"table_count": table_count, "record_count": count, "record_bytes": total, "profile": "draft"}


def plan_rooted_bitmap_node_ids_gubid(runtime, write_set, explicit_ids, auto_count, *, table_count,
                                      other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                      max_owned_pages, max_value_bytes, max_records, max_total_bytes, max_operations):
    """Plan automatic node IDs in a validated, stable version-two draft.

    The caller supplies every explicit node ID and keeps the exclusive view
    unchanged through staging. The result reserves nothing and does not check
    whether explicitly requested IDs already exist.
    """
    return _plan_rooted_bitmap_node_ids(
        runtime, write_set, explicit_ids, auto_count, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations)


def _validate_indexed_identity_limits(
        indexed, *, table_count, other_pages, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    _validate_catalog_draft_limits(
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    outgoing, incoming, max_children, max_scanned_edges = indexed
    if any(type(root) is not int or not 2 <= root < 2**63 for root in (outgoing, incoming)):
        raise ValueError("Invalid adjacency root page ID")
    if type(max_children) is not int or not 0 <= max_children < 2**63:
        raise ValueError("Invalid adjacency child limit")
    if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
        raise ValueError("Invalid rooted graph edge scan limit")


def _plan_rooted_bitmap_node_ids(
        runtime, write_set, explicit_ids, auto_count, *, table_count, other_pages=(), max_directory_pages,
        max_ranges, max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, _indexed=None):
    if (type(auto_count) is not int or type(max_operations) is not int or
            not 0 <= auto_count <= max_operations < 2**63 or
            not isinstance(explicit_ids, (list, tuple)) or len(explicit_ids) > max_operations - auto_count or
            max(auto_count, len(explicit_ids)) > (2**63 - 1) // 8 or
            any(type(value) is not int or not 1 <= value < 2**63 for value in explicit_ids)):
        raise ValueError("Invalid graph node identity plan")
    validation = dict(table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    if _indexed is None:
        validate_rooted_bitmap_catalog_gubid_draft(runtime, write_set, **validation)
    else:
        _validate_indexed_identity_limits(_indexed, **validation)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        requested, output = buffer(len(explicit_ids) * 8), buffer(auto_count * 8)
        runtime.write_buffer(requested, b"".join(value.to_bytes(8, "little") for value in explicit_ids))
        if _indexed is None:
            directory = buffer(4096)
            _invoke(runtime, 18, 4, write_set, 1, directory)
            root = _invoke(runtime, 70, 4, directory, 2)
            count = _invoke(runtime, 68, 264, write_set, root, requested, auto_count, max_operations, output)
        else:
            from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY
            reservations = buffer(len(other_pages) * 8)
            runtime.write_buffer(reservations, b"".join(page.to_bytes(8, "little") for page in other_pages))
            count = _invoke(runtime, 77, 51, write_set, reservations, max_directory_pages, max_ranges,
                            max_file_pages, max_owned_pages, *_indexed, table_count, max_records, max_value_bytes,
                            max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER),
                            requested, auto_count, max_operations, output)
        if count != auto_count:
            raise ValueError("Graph node identity plan changed during collection")
        data = runtime.read_buffer(output, auto_count * 8)
        return tuple(int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, len(data), 8))


def plan_rooted_bitmap_edge_ids_gubid(runtime, write_set, explicit_ids, auto_count, *, table_count,
                                      other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                      max_owned_pages, max_value_bytes, max_records, max_total_bytes, max_operations):
    """Plan signed edge IDs in a validated, stable version-two draft.

    The caller supplies every explicit edge ID and keeps the exclusive view
    unchanged through staging. The result reserves nothing and does not check
    whether explicitly requested IDs already exist. Exhaustion fails rather
    than using SQLite's random-rowid fallback.
    """
    from .migration import _number, _signed

    if (type(auto_count) is not int or type(max_operations) is not int or
            not 0 <= auto_count <= max_operations < 2**63 or
            not isinstance(explicit_ids, (list, tuple)) or len(explicit_ids) > max_operations - auto_count or
            max(auto_count, len(explicit_ids)) > (2**63 - 1) // 16 or
            any(type(value) is not int or not -(2**63) <= value < 2**63 for value in explicit_ids)):
        raise ValueError("Invalid graph edge identity plan")
    validate_rooted_bitmap_catalog_gubid_draft(
        runtime, write_set, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory, requested, output = buffer(4096), buffer(len(explicit_ids) * 16), buffer(auto_count * 16)
        _invoke(runtime, 18, 4, write_set, 1, directory)
        roots = [_invoke(runtime, 70, 4, directory, table) for table in (3, 8, 9)]
        encoded = [_signed(value) for value in explicit_ids]
        runtime.write_buffer(requested, b"".join(_number(sign) + magnitude for sign, magnitude in encoded))
        if _invoke(runtime, 68, 265, write_set, *roots, requested, auto_count, max_operations, output) != auto_count:
            raise ValueError("Graph edge identity plan changed during collection")
        data = runtime.read_buffer(output, auto_count * 16)
        result = []
        for offset in range(0, len(data), 16):
            sign = int.from_bytes(data[offset:offset + 8], "little")
            magnitude = int.from_bytes(data[offset + 8:offset + 16], "little")
            if sign not in (0, 1) or magnitude >= 2**63:
                raise ValueError("Invalid graph edge identity plan output")
            result.append(-magnitude - 1 if sign else magnitude)
        return tuple(result)


def plan_rooted_bitmap_graph_ids_gubid(
        runtime, write_set, explicit_nodes, explicit_edges, auto_nodes, auto_edges, *, table_count,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes, max_operations):
    """Plan node and signed-edge IDs in a validated, stable version-two draft.

    The caller supplies all explicit IDs and keeps the exclusive view unchanged
    through staging. Plans reserve nothing and do not check whether explicit IDs
    already exist. Edge-ID exhaustion fails without SQLite's random fallback.
    """
    return _plan_rooted_bitmap_graph_ids(
        runtime, write_set, explicit_nodes, explicit_edges, auto_nodes, auto_edges, table_count=table_count,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes, max_operations=max_operations)


def _plan_rooted_bitmap_graph_ids(
        runtime, write_set, explicit_nodes, explicit_edges, auto_nodes, auto_edges, *, table_count,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes, max_operations, _indexed=None):
    from .migration import _number, _signed

    if (type(auto_nodes) is not int or type(auto_edges) is not int or type(max_operations) is not int or
            not 0 <= max_operations < 2**63 or
            not isinstance(explicit_nodes, (list, tuple)) or not isinstance(explicit_edges, (list, tuple)) or
            not 0 <= auto_nodes <= (2**63 - 1) // 8 or not 0 <= auto_edges <= (2**63 - 1) // 16 or
            len(explicit_nodes) > (2**63 - 1) // 8 or len(explicit_edges) > (2**63 - 1) // 16 or
            len(explicit_nodes) + len(explicit_edges) + auto_nodes + auto_edges > max_operations or
            any(type(value) is not int or not 1 <= value < 2**63 for value in explicit_nodes) or
            any(type(value) is not int or not -(2**63) <= value < 2**63 for value in explicit_edges)):
        raise ValueError("Invalid graph identity plan")
    if _indexed is None:
        validate_rooted_bitmap_catalog_gubid_draft(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)
    else:
        _validate_indexed_identity_limits(
            _indexed, table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        outgoing, incoming, max_children, max_scanned_edges = _indexed
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        node_requests, edge_requests = buffer(len(explicit_nodes) * 8), buffer(len(explicit_edges) * 16)
        node_output, edge_output = buffer(auto_nodes * 8), buffer(auto_edges * 16)
        runtime.write_buffer(node_requests, b"".join(_number(value, positive=True) for value in explicit_nodes))
        signed = [_signed(value) for value in explicit_edges]
        runtime.write_buffer(edge_requests, b"".join(_number(sign) + magnitude for sign, magnitude in signed))
        if _indexed is None:
            directory = buffer(4096)
            _invoke(runtime, 18, 4, write_set, 1, directory)
            roots = [_invoke(runtime, 70, 4, directory, table) for table in (2, 3, 8, 9)]
            count = _invoke(runtime, 68, 263, write_set, *roots, node_requests, edge_requests, auto_nodes, auto_edges,
                            max_operations, node_output, edge_output)
        else:
            from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY
            reservations = buffer(len(other_pages) * 8)
            runtime.write_buffer(reservations, b"".join(_number(page, positive=True) for page in other_pages))
            count = _invoke(runtime, 77, 50, write_set, reservations, max_directory_pages, max_ranges,
                            max_file_pages, max_owned_pages, outgoing, incoming, max_children, max_scanned_edges,
                            table_count, max_records, max_value_bytes, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), node_requests, edge_requests,
                            auto_nodes, auto_edges, max_operations, node_output, edge_output)
        if count != auto_nodes + auto_edges:
            raise ValueError("Graph identity plan changed during collection")
        node_data = runtime.read_buffer(node_output, auto_nodes * 8)
        edge_data = runtime.read_buffer(edge_output, auto_edges * 16)
        nodes = tuple(int.from_bytes(node_data[offset:offset + 8], "little")
                      for offset in range(0, len(node_data), 8))
        edges = []
        for offset in range(0, len(edge_data), 16):
            sign = int.from_bytes(edge_data[offset:offset + 8], "little")
            magnitude = int.from_bytes(edge_data[offset + 8:offset + 16], "little")
            if sign not in (0, 1) or magnitude >= 2**63:
                raise ValueError("Invalid graph edge identity plan output")
            edges.append(-magnitude - 1 if sign else magnitude)
        return {"nodes": nodes, "edges": tuple(edges)}


def _validate_rooted_catalog_gubid(runtime, write_set, *, table_count, max_records,
                                   max_value_bytes, max_total_bytes):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    with ExitStack() as resources:
        def buffer(length=4096):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory = buffer()
        _invoke(runtime, 18, 4, write_set, 1, directory)
        totals = buffer(16)
        native_count = _invoke(runtime, 68, 56, write_set, directory, table_count, max_records,
                               max_value_bytes, max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER),
                               totals)
        native_total = int.from_bytes(runtime.read_buffer(totals, 16)[:8], "little")
    return native_count, native_total


def export_rooted_bitmap_catalog_sqlite(runtime, write_set, path, *, table_count, profile="draft",
                                        other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                        max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Export a validated rooted catalog to a new SQLite file without replacement.

    The exclusive lock, cache, staged view and reservations must remain stable
    until export finishes. Publication inherits the hard-link requirements of
    write_catalog_sqlite.
    """
    from .catalog_interchange import write_catalog_sqlite

    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    report = validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, profile=profile, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with closing(_iter_validated_rooted_catalog_records(
            runtime, write_set, range(1, table_count + 1), max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes)) as records:
        write_catalog_sqlite(records, path, table_count=table_count, multi_bitmap=True)
    return report


def export_discovered_rooted_bitmap_catalog_sqlite(
        runtime, write_set, path, *, table_count, max_children, max_scanned_edges, max_write_set_bytes,
        profile="draft", other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes):
    """Export a stable validated versioned catalog to a new SQLite file."""
    from .catalog_interchange import write_catalog_sqlite

    result = validate_discovered_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, profile=profile, other_pages=other_pages,
        max_children=max_children, max_scanned_edges=max_scanned_edges, max_write_set_bytes=max_write_set_bytes,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        projected = write_set
        if result["metadata"]["version"] == 3:
            size = _invoke(runtime, 6, 11, write_set)
            projected = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, projected)
            _invoke(runtime, 6, 15, write_set, 0, projected, 0, size)
            _stage_legacy_root_projection(runtime, projected)
        with closing(_iter_validated_rooted_catalog_records(
                runtime, projected, range(1, table_count + 1), max_value_bytes=max_value_bytes,
                max_records=max_records, max_total_bytes=max_total_bytes)) as records:
            write_catalog_sqlite(records, path, table_count=table_count, multi_bitmap=True)
    return result


def verify_rooted_bitmap_catalog_snapshot(runtime, snapshot, write_set, *, profile="draft", other_pages=(),
                                          max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                          max_value_bytes, max_records, max_total_bytes):
    """Compare a stable rooted view with every record in a pinned SQLite snapshot."""
    from .migration import CatalogSnapshot

    if not isinstance(snapshot, CatalogSnapshot):
        raise ValueError("A pinned catalog snapshot is required")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    report = validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=snapshot.table_count, profile=profile, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)

    with closing(_iter_validated_rooted_catalog_records(
            runtime, write_set, range(1, snapshot.table_count + 1), max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes)) as records:
        count = snapshot.verify(records)
    if count != report["record_count"]:
        raise ValueError("Rooted catalog record count changed during comparison")
    return report


def verify_discovered_rooted_bitmap_catalog_snapshot(
        runtime, snapshot, write_set, *, max_children, max_scanned_edges, max_write_set_bytes, profile="draft",
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_value_bytes, max_records, max_total_bytes):
    """Compare a stable versioned catalog and its indexes with a pinned snapshot."""
    from .migration import CatalogSnapshot

    if not isinstance(snapshot, CatalogSnapshot):
        raise ValueError("A pinned catalog snapshot is required")
    result = validate_discovered_rooted_bitmap_catalog(
        runtime, write_set, table_count=snapshot.table_count, profile=profile, other_pages=other_pages,
        max_children=max_children, max_scanned_edges=max_scanned_edges, max_write_set_bytes=max_write_set_bytes,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        projected = write_set
        if result["metadata"]["version"] == 3:
            size = _invoke(runtime, 6, 11, write_set)
            projected = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, projected)
            _invoke(runtime, 6, 15, write_set, 0, projected, 0, size)
            _stage_legacy_root_projection(runtime, projected)
        with closing(_iter_validated_rooted_catalog_records(
                runtime, projected, range(1, snapshot.table_count + 1), max_value_bytes=max_value_bytes,
                max_records=max_records, max_total_bytes=max_total_bytes)) as records:
            count = snapshot.verify(records)
        if count != result["catalog"]["record_count"]:
            raise ValueError("Rooted catalog record count changed during comparison")
    return result


def _normalize_rooted_catalog_keys(keys, table_count, max_requests):
    from .migration import encode_catalog_key

    if type(max_requests) is not int or not 0 <= max_requests < 2**63:
        raise ValueError("Invalid rooted catalog request limit")
    if not isinstance(keys, (list, tuple)) or len(keys) > max_requests:
        raise ValueError("Rooted catalog request count exceeds limit")
    normalized = []
    for item in keys:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("Invalid rooted catalog lookup")
        table, key = item
        physical, encoded = encode_catalog_key(table, key, table_count=table_count)
        normalized.append((table, key, physical, encoded))
    return normalized


def _get_validated_rooted_catalog_rows(runtime, write_set, normalized, *, table_count, max_value_bytes):
    from .catalog_interchange import decode_catalog_record

    found, result = {}, []
    for table, key, physical, encoded in normalized:
        lookup = (table, key)
        if lookup not in found:
            data = _get_validated_rooted_bitmap_value(
                runtime, write_set, physical, encoded, max_value_bytes=max_value_bytes)
            found[lookup] = None if data is None else decode_catalog_record(
                physical, encoded, data, table_count=table_count)[1]
        result.append(None if found[lookup] is None else dict(found[lookup]))
    return result


def get_rooted_bitmap_catalog_rows(runtime, write_set, keys, *, table_count, max_requests, other_pages=(),
                                   max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                   max_value_bytes, max_records, max_total_bytes):
    """Read ordered logical catalog keys from one stable, validated rooted view."""
    normalized = _normalize_rooted_catalog_keys(keys, table_count, max_requests)
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    return _get_validated_rooted_catalog_rows(runtime, write_set, normalized, table_count=table_count,
                                              max_value_bytes=max_value_bytes)


def _rooted_edge_catalog_page(runtime, write_set, *, lower, upper, max_results, max_value_bytes,
                              max_total_bytes, table_count):
    from .catalog_interchange import decode_catalog_record

    rows = []

    def special(key, logical):
        if (lower is not None and logical < lower) or (upper is not None and logical >= upper):
            return None
        data = _get_validated_rooted_bitmap_value(runtime, write_set, 9, key, max_value_bytes=max_value_bytes)
        if data is None:
            return None
        if len(rows) == max_results:
            return logical
        rows.append(decode_catalog_record(9, key, data, table_count=table_count)[1])
        return None

    cursor = special(1, -(2**63))
    if cursor is not None:
        return rows, cursor
    if lower is None or lower < 0:
        start = 2**63 - 1 if lower is None or lower == -(2**63) else -lower
        values, next_key = _rooted_bitmap_values_page_validated(
            runtime, write_set, 8, start_key=start, max_results=max(1, max_results - len(rows)),
            max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes, reverse=True)
        for key, data in values:
            logical = -key
            if upper is not None and logical >= upper:
                return rows, None
            if len(rows) == max_results:
                return rows, logical
            rows.append(decode_catalog_record(8, key, data, table_count=table_count)[1])
        if next_key is not None:
            logical = -next_key
            return rows, logical if upper is None or logical < upper else None
    cursor = special(2, 0)
    if cursor is not None:
        return rows, cursor
    if upper is None or upper > 1:
        start = max(1, lower if lower is not None else 1)
        values, next_key = _rooted_bitmap_values_page_validated(
            runtime, write_set, 3, start_key=start, max_results=max(1, max_results - len(rows)),
            max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)
        for key, data in values:
            if upper is not None and key >= upper:
                return rows, None
            if len(rows) == max_results:
                return rows, key
            rows.append(decode_catalog_record(3, key, data, table_count=table_count)[1])
        if next_key is not None:
            return rows, next_key if upper is None or next_key < upper else None
    return rows, None


def _validate_rooted_catalog_scan(table, table_count, max_results, page, lower, upper):
    from .migration import encode_catalog_key

    if type(page) is not bool or type(max_results) is not int or not (1 if page else 0) <= max_results < 2**63:
        raise ValueError("Invalid rooted catalog scan limit")
    physical, _ = encode_catalog_key(table, 0 if table == "edges" else 1, table_count=table_count)
    for bound in (lower, upper):
        if bound is not None:
            encode_catalog_key(table, bound, table_count=table_count)
    return physical


def scan_rooted_bitmap_catalog_rows(runtime, write_set, table, *, table_count, max_results, page=False,
                                    lower=None, upper=None, other_pages=(), max_directory_pages, max_ranges,
                                    max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Scan logical catalog rows in key order, optionally returning an inclusive next key."""
    physical = _validate_rooted_catalog_scan(table, table_count, max_results, page, lower, upper)
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    return _scan_validated_rooted_catalog_rows(
        runtime, write_set, table, physical, table_count=table_count, max_results=max_results, page=page,
        lower=lower, upper=upper, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)


def _scan_validated_rooted_catalog_rows(runtime, write_set, table, physical, *, table_count,
                                        max_results, page, lower, upper, max_value_bytes, max_records,
                                        max_total_bytes):
    from .catalog_interchange import decode_catalog_record
    from .interchange import TABLES

    if lower is not None and upper is not None and lower >= upper:
        return [], None
    key_field = TABLES[table][0]
    if page and table == "edges":
        return _rooted_edge_catalog_page(
            runtime, write_set, lower=lower, upper=upper, max_results=max_results,
            max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes, table_count=table_count)
    if page and table != "edges":
        values, next_key = _rooted_bitmap_values_page_validated(
            runtime, write_set, physical, start_key=lower if lower is not None else 1,
            max_results=max_results, max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)
        rows = [decode_catalog_record(physical, key, data, table_count=table_count)[1]
                for key, data in values if upper is None or key < upper]
        if upper is not None and (len(rows) < len(values) or (next_key is not None and next_key >= upper)):
            next_key = None
        return rows, next_key
    rows, count, total = [], 0, 0
    for partition in (3, 8, 9) if table == "edges" else (physical,):
        with closing(_iter_validated_rooted_bitmap_values(
                runtime, write_set, partition, max_value_bytes=max_value_bytes,
                max_records=max_records - count, max_total_bytes=max_total_bytes - total)) as values:
            for key, data in values:
                count += 1
                total += len(data)
                _, row = decode_catalog_record(partition, key, data, table_count=table_count)
                logical_key = row[key_field]
                if (lower is None or logical_key >= lower) and (upper is None or logical_key < upper):
                    if len(rows) == max_results:
                        raise ValueError("Rooted catalog scan result exceeds limit")
                    rows.append(row)
    rows.sort(key=lambda row: row[key_field])
    return rows, None


class RootedCatalogReadView:
    """Reuse catalog validation while a caller holds an unchanged exclusive view.

    This is not a copied snapshot and does not acquire a lock. The caller must
    keep the runtime cache, write set, reservations and underlying file stable
    and exclusively locked until the view is closed.
    """

    def __init__(self, runtime, write_set, *, table_count, other_pages=(), max_directory_pages, max_ranges,
                 max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes):
        validate_rooted_bitmap_catalog(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)
        self._runtime = runtime
        self._write_set = write_set
        self._table_count = table_count
        self._max_value_bytes = max_value_bytes
        self._max_records = max_records
        self._max_total_bytes = max_total_bytes
        self._closed = False

    def _ensure_open(self):
        if self._closed:
            raise ValueError("Rooted catalog read view is closed")

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self._closed = True
        self._runtime = None
        self._write_set = None

    def get_rows(self, keys, *, max_requests):
        self._ensure_open()
        normalized = _normalize_rooted_catalog_keys(keys, self._table_count, max_requests)
        return _get_validated_rooted_catalog_rows(
            self._runtime, self._write_set, normalized, table_count=self._table_count,
            max_value_bytes=self._max_value_bytes)

    def scan_rows(self, table, *, max_results, page=False, lower=None, upper=None):
        self._ensure_open()
        physical = _validate_rooted_catalog_scan(table, self._table_count, max_results, page, lower, upper)
        return _scan_validated_rooted_catalog_rows(
            self._runtime, self._write_set, table, physical, table_count=self._table_count,
            max_results=max_results, page=page, lower=lower, upper=upper,
            max_value_bytes=self._max_value_bytes, max_records=self._max_records,
            max_total_bytes=self._max_total_bytes)

    def edges_page(self, node_id, *, incoming=False, kind=None, max_results, cursor=None, max_scanned_edges):
        """Page graph edges while reusing this view's catalog validation."""
        self._ensure_open()
        from .edge_page import validate_edge_page

        cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
        if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
            raise ValueError("Invalid bitmap directory scanned edge limit")
        matches = _iter_validated_rooted_graph_edge_matches(
            self._runtime, self._write_set, node_id, incoming=incoming, kind=kind,
            table_count=self._table_count, max_value_bytes=self._max_value_bytes,
            max_total_bytes=self._max_total_bytes, max_scanned_edges=max_scanned_edges)
        return _rooted_graph_edge_page_from_matches(matches, incoming, max_results, cursor)

    def inspect_nodes(self, node_ids, *, max_nodes, max_edges, max_scanned_edges):
        """Inspect nodes and their immediate edges using this validated view."""
        self._ensure_open()
        _validate_rooted_node_inspection(node_ids, max_nodes, max_edges, max_scanned_edges)
        return _inspect_nodes_in_rooted_view(self, node_ids, max_edges, max_scanned_edges)


def _iter_validated_rooted_graph_edges(runtime, write_set, *, table_count, max_value_bytes, max_records,
                                       max_total_bytes, max_scanned_edges):
    from .catalog_interchange import decode_catalog_record

    count, total = 0, 0
    for table in (3, 8, 9):
        with closing(_iter_validated_rooted_bitmap_values(
                runtime, write_set, table, max_value_bytes=max_value_bytes,
                max_records=max_records - count, max_total_bytes=max_total_bytes - total)) as rows:
            for key, data in rows:
                if count == max_scanned_edges:
                    raise ValueError("Rooted catalog scan result exceeds limit")
                count += 1
                total += len(data)
                yield decode_catalog_record(table, key, data, table_count=table_count)[1]


def inspect_rooted_bitmap_nodes(runtime, write_set, node_ids, *, table_count, max_nodes, max_edges,
                                max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
                                max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Inspect nodes and immediate edges from one stable rooted catalog view."""
    from .migration import encode_catalog_key

    encode_catalog_key("metadata", 1, table_count=table_count)
    _validate_rooted_node_inspection(node_ids, max_nodes, max_edges, max_scanned_edges)
    if not node_ids:
        return []
    limits = dict(table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                  max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with RootedCatalogReadView(runtime, write_set, **limits) as view:
        return _inspect_nodes_in_rooted_view(view, node_ids, max_edges, max_scanned_edges)


def _validate_rooted_node_inspection(node_ids, max_nodes, max_edges, max_scanned_edges):
    for limit in (max_nodes, max_edges, max_scanned_edges):
        if type(limit) is not int or not 0 <= limit < 2**63:
            raise ValueError("Invalid rooted node inspection limit")
    if not isinstance(node_ids, (list, tuple)) or len(node_ids) > max_nodes:
        raise ValueError("Rooted node request count exceeds limit")
    if any(type(node_id) is not int or not 1 <= node_id < 2**63 for node_id in node_ids):
        raise ValueError("Node ID must be a positive signed 64-bit integer")


def _inspect_nodes_in_rooted_view(view, node_ids, max_edges, max_scanned_edges):
    from copy import deepcopy
    from .native_catalog import _native_nodes_edges

    if not node_ids:
        return []
    unique = list(dict.fromkeys(node_ids))
    tables = ["raw_nodes", "integer_constants", "text_constants", "public_functions", "library_imports"]
    if view._table_count == 10:
        tables.append("bytes_constants")
    keys = [("metadata", 1)] + [(table, node_id) for node_id in unique for table in tables]
    rows = view.get_rows(keys, max_requests=len(keys))
    metadata = rows[0]
    if metadata is None:
        raise ValueError("Missing metadata row")
    records_by_node = {}
    for index, node_id in enumerate(unique):
        records = dict(zip(tables, rows[1 + index * len(tables):1 + (index + 1) * len(tables)]))
        if records["raw_nodes"] is None:
            raise ValueError(f"Node {node_id} does not exist")
        records_by_node[node_id] = records
    edge_rows = _iter_validated_rooted_graph_edges(
        view._runtime, view._write_set, table_count=view._table_count, max_value_bytes=view._max_value_bytes,
        max_records=view._max_records, max_total_bytes=view._max_total_bytes, max_scanned_edges=max_scanned_edges)
    edges = _native_nodes_edges(edge_rows, unique, max_edges)
    results = {}
    for node_id, records in records_by_node.items():
        constants = {}
        for table, name in (("integer_constants", "integer"), ("text_constants", "text"),
                            ("bytes_constants", "bytes")):
            record = records.get(table)
            if record is not None:
                constants[name] = record["value"].hex() if name == "bytes" else record["value"]
        export, binding = records["public_functions"], records["library_imports"]
        outgoing, incoming = edges[node_id]
        results[node_id] = {
            "format": "gubid-node-inspection", "version": 1, "node": records["raw_nodes"],
            "entry": metadata["entry_function_id"] == node_id, "constants": constants,
            "export": None if export is None else {"external_id": export["external_id"]},
            "import": None if binding is None else {
                "library_id": binding["library_id"], "external_id": binding["external_id"],
                "source": "standard" if binding["source"] else "external", "bundle_version": binding["bundle_version"]},
            "outgoing": outgoing, "incoming": incoming,
        }
    return [deepcopy(results[node_id]) for node_id in node_ids]


@contextmanager
def _rooted_catalog_connection(runtime, write_set, *, table_count, other_pages, max_directory_pages,
                               max_ranges, max_file_pages, max_owned_pages, max_value_bytes, max_records,
                               max_total_bytes):
    import sqlite3
    from .catalog_interchange import _load_records

    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    with closing(sqlite3.connect(":memory:")) as connection:
        with closing(_iter_validated_rooted_catalog_records(
                runtime, write_set, range(1, table_count + 1), max_value_bytes=max_value_bytes,
                max_records=max_records, max_total_bytes=max_total_bytes)) as stream:
            _load_records(connection, stream, table_count=table_count, multi_bitmap=True)
        yield connection


def inspect_rooted_bitmap_function(runtime, write_set, node_id, *, table_count, max_nodes, max_edges,
                                   other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                   max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Inspect a rooted function through an in-memory SQLite catalog.

    The exclusive lock, cache, staged view and reservations must remain stable.
    Catalog validation and staging are not bounded by the inspection limits.
    """
    from .helper import _inspect_function_connection, _validate_function_inspection

    if max_nodes is None or max_edges is None:
        raise ValueError("Rooted function inspection limits are required")
    _validate_function_inspection(node_id, max_nodes, max_edges)
    with _rooted_catalog_connection(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes) as connection:
        return _inspect_function_connection(connection, node_id, max_nodes=max_nodes, max_edges=max_edges)


def inspect_rooted_bitmap_intention_graph(runtime, write_set, node_id, libraries=(), *, table_count,
                                          max_nodes, max_edges, other_pages=(), max_directory_pages,
                                          max_ranges, max_file_pages, max_owned_pages, max_value_bytes,
                                          max_records, max_total_bytes):
    """Describe rooted intentions through SQLite staging and supplied library metadata."""
    from .helper import _integer
    from .intention import _describe_node_connection, _resolve_dependencies, _validate_intention_limits

    _integer(node_id, "Node ID", 1)
    if max_nodes is None or max_edges is None:
        raise ValueError("Rooted intention graph limits are required")
    _validate_intention_limits(max_nodes, max_edges)
    with _rooted_catalog_connection(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes) as connection:
        result = _describe_node_connection(connection, node_id, max_nodes=max_nodes, max_edges=max_edges)
    return _resolve_dependencies(result, libraries)


def compile_rooted_bitmap_executable(runtime, write_set, *, table_count, include_signatures=False,
                                     other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                     max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Compile a stable rooted executable through an in-memory SQLite catalog."""
    from .compiler import _compile_executable_connection

    with _rooted_catalog_connection(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes) as connection:
        return _compile_executable_connection(connection, include_signatures=include_signatures)


def compile_rooted_bitmap_library(runtime, write_set, *, table_count, bundle_version=None,
                                  include_signatures=False, include_dependencies=False, other_pages=(),
                                  max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                  max_value_bytes, max_records, max_total_bytes):
    """Compile a stable rooted library through an in-memory SQLite catalog."""
    from .compiler import _compile_library_connection

    with _rooted_catalog_connection(
            runtime, write_set, table_count=table_count, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes) as connection:
        return _compile_library_connection(connection, bundle_version=bundle_version,
                                           include_signatures=include_signatures,
                                           include_dependencies=include_dependencies)


def publish_verified_rooted_bitmap_catalog(runtime, snapshot, *, directory_path, private_name,
                                          destination_name, journal_name, identity, capacity,
                                          cache_capacity, profile="draft", other_pages=(), max_directory_pages,
                                          max_ranges, max_file_pages, max_owned_pages, max_value_bytes,
                                          max_records, max_total_bytes):
    """Verify and publish a private rooted catalog without replacing a destination.

    Requires a trusted POSIX directory and a pinned SQLite snapshot. Failure
    may leave either or both names present, or require journal recovery.
    """
    from .migration import CatalogSnapshot
    from .native_catalog import RecoveredNativeCatalog, _cache_arguments, _catalog_names, _require_posix_publication

    if not isinstance(snapshot, CatalogSnapshot):
        raise ValueError("A pinned catalog snapshot is required")
    _catalog_names(directory_path, (private_name, destination_name, journal_name))
    _cache_arguments(1, cache_capacity, identity)
    if type(capacity) is not int or not 1 <= capacity < 2**63:
        raise ValueError("Write-set capacity must be a positive int64")
    _require_posix_publication()
    directory = os.open(directory_path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        if not stat.S_ISDIR(os.fstat(directory).st_mode):
            raise ValueError("Rooted catalog publication requires a directory")
        os.fsync(directory)
        path = os.path.join(directory_path, private_name)
        with RecoveredNativeCatalog(runtime, path, cache_capacity, identity, directory_path=directory_path,
                                    database_name=private_name, journal_name=journal_name) as recovered:
            write_set = _invoke(runtime, 18, 1, recovered.cache, capacity)
            try:
                report = verify_rooted_bitmap_catalog_snapshot(
                    runtime, snapshot, write_set, profile=profile, other_pages=other_pages,
                    max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
                    max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
                    max_total_bytes=max_total_bytes)
            finally:
                _invoke(runtime, 18, 2, write_set)
            source = os.stat(private_name, dir_fd=directory, follow_symlinks=False)
            if not stat.S_ISREG(source.st_mode):
                raise ValueError("Rooted catalog source must be a regular file")
            os.link(private_name, destination_name, src_dir_fd=directory, dst_dir_fd=directory,
                    follow_symlinks=False)
            os.fsync(directory)
            os.unlink(private_name, dir_fd=directory)
            os.fsync(directory)
            return report
    finally:
        os.close(directory)


def migrate_snapshot_to_rooted_bitmap_catalog(
        runtime, snapshot, *, directory_path, private_name, destination_name, bootstrap_temporary_name,
        bootstrap_journal_name, import_temporary_name, import_journal_name, identity, bootstrap_transaction,
        import_transaction, page_count, capacity, cache_capacity, profile="draft", max_directory_pages,
        max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
        max_value_bytes, max_records, max_total_bytes):
    """Create, import and publish a private rooted catalog from one pinned snapshot."""
    from contextlib import closing
    from .migration import CatalogSnapshot
    from .native_catalog import (NativeCatalogJournal, RecoveredNativeCatalog, _cache_arguments,
                                 _catalog_names, _require_posix_publication)

    if not isinstance(snapshot, CatalogSnapshot):
        raise ValueError("A pinned catalog snapshot is required")
    _catalog_names(directory_path, (private_name, destination_name, bootstrap_temporary_name,
                                    bootstrap_journal_name, import_temporary_name, import_journal_name))
    _cache_arguments(1, cache_capacity, identity)
    if any(type(value) is not int or not 1 <= value < 2**63
           for value in (bootstrap_transaction, import_transaction)) or bootstrap_transaction == import_transaction:
        raise ValueError("Migration transactions must be distinct positive int64 values")
    if profile not in ("draft", "executable", "library"):
        raise ValueError("Invalid native catalog validation profile")
    for value in (max_value_bytes, max_records, max_total_bytes):
        if type(value) is not int or not 0 <= value < 2**63:
            raise ValueError("Invalid rooted catalog record budget")
    count, total = 0, 0
    with closing(snapshot.records()) as records:
        for _, _, data in records:
            count += 1
            total += len(data)
            if count > max_records or len(data) > max_value_bytes or total > max_total_bytes:
                raise ValueError("Rooted catalog snapshot exceeds record budget")
    _require_posix_publication()
    common = dict(max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    create_empty_rooted_bitmap_catalog(
        runtime, directory_path=directory_path, database_name=private_name,
        temporary_name=bootstrap_temporary_name, journal_name=bootstrap_journal_name, identity=identity,
        transaction=bootstrap_transaction, page_count=page_count, capacity=capacity, cache_capacity=cache_capacity,
        table_count=snapshot.table_count, **common, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages)
    path = os.path.join(directory_path, private_name)
    with RecoveredNativeCatalog(runtime, path, cache_capacity, identity, directory_path=directory_path,
                                database_name=private_name, journal_name=bootstrap_journal_name) as recovered:
        write_set = _invoke(runtime, 18, 1, recovered.cache, capacity)
        try:
            imported = import_snapshot_to_rooted_bitmap_catalog(
                runtime, snapshot, write_set, profile=profile, **common, max_write_set_bytes=max_write_set_bytes,
                max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
                max_records=max_records, max_total_bytes=max_total_bytes)
            with NativeCatalogJournal(runtime, os.path.join(directory_path, import_temporary_name)) as journal:
                committed = commit_rooted_bitmap_catalog(
                    runtime, write_set, journal.handle, import_transaction, directory_path=directory_path,
                    database_name=private_name, temporary_name=import_temporary_name,
                    journal_name=import_journal_name, table_count=snapshot.table_count, profile=profile,
                    **common, max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
                    max_records=max_records, max_total_bytes=max_total_bytes)
        finally:
            _invoke(runtime, 18, 2, write_set)
    published = publish_verified_rooted_bitmap_catalog(
        runtime, snapshot, directory_path=directory_path, private_name=private_name,
        destination_name=destination_name, journal_name=import_journal_name, identity=identity,
        capacity=capacity, cache_capacity=cache_capacity, profile=profile, **common,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    if imported != published or published["record_count"] != count or published["record_bytes"] != total:
        raise ValueError("Rooted catalog import and publication reports differ")
    return {**published, "committed_pages": committed}


def _rooted_graph_edge_matches(runtime, write_set, node_id, *, incoming, kind, table_count,
                               other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_value_bytes, max_records, max_total_bytes, max_scanned_edges):
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    yield from _iter_validated_rooted_graph_edge_matches(
        runtime, write_set, node_id, incoming=incoming, kind=kind, table_count=table_count,
        max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes, max_scanned_edges=max_scanned_edges)


def _iter_validated_rooted_graph_edge_matches(runtime, write_set, node_id, *, incoming, kind, table_count,
                                              max_value_bytes, max_total_bytes, max_scanned_edges):
    from .catalog_interchange import decode_catalog_record

    if node_id and _get_validated_rooted_bitmap_value(
            runtime, write_set, 2, node_id, max_value_bytes=max_value_bytes) is None:
        raise ValueError(f"Node {node_id} does not exist")
    scanned = 0
    for table in (3, 8, 9):
        rows = _iter_validated_rooted_bitmap_values(
            runtime, write_set, table, max_value_bytes=max_value_bytes,
            max_records=max_scanned_edges - scanned, max_total_bytes=max_total_bytes)
        with closing(rows):
            for key, data in rows:
                scanned += 1
                _, row = decode_catalog_record(table, key, data, table_count=table_count)
                if row["target_id" if incoming else "source_id"] != node_id:
                    continue
                if kind is not None and row["kind"] != kind:
                    continue
                yield row


def rooted_bitmap_graph_edges(runtime, write_set, node_id, *, incoming=False, kind=None, table_count,
                              other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                              max_value_bytes, max_records, max_total_bytes, max_scanned_edges, max_edges):
    """Return bounded incoming or outgoing graph edges from a stable rooted view.

    This scans the physical edge tables; it is not a persistent index. The
    caller must keep the locked view and its reservations stable throughout.
    """
    if (type(incoming) is not bool or type(node_id) is not int
            or not (1 if incoming else 0) <= node_id < 2**63
            or (kind is not None and (type(kind) is not int or kind not in (1, 2)))):
        raise ValueError("Invalid bitmap directory graph edge query")
    for number, name in ((max_scanned_edges, "scanned edge limit"), (max_edges, "edge result limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    selected = []
    with closing(_rooted_graph_edge_matches(
            runtime, write_set, node_id, incoming=incoming, kind=kind, table_count=table_count,
            other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes, max_scanned_edges=max_scanned_edges)) as matches:
        for row in matches:
            if len(selected) >= max_edges:
                raise ValueError("Bitmap directory edge result limit exceeded")
            selected.append(row)
    if incoming:
        selected.sort(key=lambda row: (row["source_id"], row["position"], row["id"]))
        return [{name: row[name] for name in ("id", "source_id", "kind", "position")} for row in selected]
    selected.sort(key=lambda row: (row["position"], row["id"]))
    return [{name: row[name] for name in ("id", "target_id", "kind", "position")} for row in selected]


def rooted_bitmap_graph_edges_page(runtime, write_set, node_id, *, incoming=False, kind=None,
                                   max_results, cursor=None, table_count, other_pages=(),
                                   max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                   max_value_bytes, max_records, max_total_bytes, max_scanned_edges):
    """Return one ordered edge page and an inclusive continuation cursor.

    The caller must keep the same locked catalog view stable across pages.
    """
    from .edge_page import validate_edge_page

    cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
    if type(max_scanned_edges) is not int or not 0 <= max_scanned_edges < 2**63:
        raise ValueError("Invalid bitmap directory scanned edge limit")
    matches = _rooted_graph_edge_matches(
            runtime, write_set, node_id, incoming=incoming, kind=kind, table_count=table_count,
            other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes, max_scanned_edges=max_scanned_edges)
    return _rooted_graph_edge_page_from_matches(matches, incoming, max_results, cursor)


def rooted_bitmap_indexed_graph_edges_page(runtime, write_set, outgoing_root_page, incoming_root_page,
                                           node_id, *, incoming=False, kind=None, max_results, cursor=None,
                                           table_count, max_children, max_scanned_edges, max_scanned_index_keys,
                                           other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                           max_owned_pages, max_value_bytes, max_records, max_total_bytes):
    """Return a bounded edge page using an explicit validated adjacency index.

    Full graph/index parity is validated before each page, so this is not yet a
    performance-qualified indexed read. Keep the exclusive view stable across
    pages and supply all other reservations.
    """
    from .edge_page import validate_edge_page

    cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
    if type(max_scanned_index_keys) is not int or not 0 <= max_scanned_index_keys < 2**63:
        raise ValueError("Invalid bitmap directory scanned index key limit")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog_adjacency(
        runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
        max_children=max_children, max_scanned_edges=max_scanned_edges, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    root_page = incoming_root_page if incoming else outgoing_root_page
    return _rooted_indexed_graph_edges_page_staged(
        runtime, write_set, root_page, node_id, incoming=incoming, kind=kind, max_results=max_results,
        cursor=cursor, table_count=table_count, max_value_bytes=max_value_bytes,
        max_scanned_index_keys=max_scanned_index_keys, max_children=max_children)


def discovered_rooted_bitmap_indexed_graph_edges_page(
        runtime, write_set, node_id, *, incoming=False, kind=None, max_results, cursor=None, table_count,
        max_children, max_scanned_edges, max_scanned_index_keys, max_write_set_bytes, other_pages=(),
        max_directory_pages, max_ranges, max_file_pages, max_owned_pages, max_value_bytes, max_records,
        max_total_bytes):
    """Read an edge page from discovered indexes on a stable exclusive view.

    Full catalog and index parity are validated on each call; the private
    version 2 projection is never published. Keep the view and all external
    reservations stable across continuation pages.
    """
    from .edge_page import validate_edge_page

    cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
    if type(max_scanned_index_keys) is not int or not 0 <= max_scanned_index_keys < 2**63:
        raise ValueError("Invalid bitmap directory scanned index key limit")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    metadata = validate_discovered_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        max_write_set_bytes=max_write_set_bytes, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)["metadata"]
    if metadata["version"] != 3 or metadata["manifest_page"] is None:
        raise ValueError("A version 3 indexed catalog is required")
    root_page = metadata["incoming_root"] if incoming else metadata["outgoing_root"]
    size = _invoke(runtime, 6, 11, write_set)
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _stage_legacy_root_projection(runtime, private)
        return _rooted_indexed_graph_edges_page_staged(
            runtime, private, root_page, node_id, incoming=incoming, kind=kind, max_results=max_results,
            cursor=cursor, table_count=table_count, max_value_bytes=max_value_bytes,
            max_scanned_index_keys=max_scanned_index_keys, max_children=max_children)


def _rooted_indexed_graph_edges_page_staged(runtime, write_set, root_page, node_id, *, incoming, kind, max_results,
                                            cursor, table_count, max_value_bytes, max_scanned_index_keys,
                                            max_children):
    from .adjacency_key import (decode_incoming_key, decode_outgoing_key, incoming_key, incoming_prefix,
                                outgoing_key, outgoing_prefix)
    from .edge_page import edge_page_key

    if node_id and _get_validated_rooted_bitmap_value(
            runtime, write_set, 2, node_id, max_value_bytes=max_value_bytes) is None:
        raise ValueError(f"Node {node_id} does not exist")
    minimum = -(2**63)
    if incoming:
        prefix = incoming_prefix(node_id)
        lower = incoming_key(node_id, *(cursor if cursor is not None else (0, minimum, minimum)))
    else:
        prefix = outgoing_prefix(node_id)
        lower = outgoing_key(node_id, *(cursor if cursor is not None else (minimum, minimum)))
    key_size = len(lower)
    endpoint = "source_id" if incoming else "target_id"
    rows, scanned = [], 0
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        root, leaf = buffer(4096), buffer(4096)
        separator, first, previous = (buffer(key_size) for _ in range(3))
        query, output = buffer(key_size), buffer(33 * key_size)
        while True:
            limit = min(32, max_scanned_index_keys - scanned)
            runtime.write_buffer(query, lower)
            count = _invoke(runtime, 77, 4, write_set, root_page, root, leaf, separator, first, previous,
                            max_children, query, output, limit)
            data = runtime.read_buffer(output, count * key_size)
            for index in range(min(count, limit)):
                key = data[index * key_size:(index + 1) * key_size]
                if key[:8] != prefix:
                    return rows, None
                scanned += 1
                edge_id = (decode_incoming_key(key) if incoming else decode_outgoing_key(key))[-1]
                normalized = _normalize_rooted_catalog_keys((("edges", edge_id),), table_count, 1)
                row, = _get_validated_rooted_catalog_rows(
                    runtime, write_set, normalized, table_count=table_count, max_value_bytes=max_value_bytes)
                if row is None:
                    raise ValueError("Rooted catalog view changed during indexed read")
                if kind is not None and row["kind"] != kind:
                    continue
                if len(rows) == max_results:
                    return rows, edge_page_key(row, incoming)
                rows.append({name: row[name] for name in ("id", endpoint, "kind", "position")})
            if count <= limit:
                return rows, None
            lower = data[limit * key_size:(limit + 1) * key_size]
            if scanned == max_scanned_index_keys:
                if lower[:8] == prefix:
                    raise ValueError("Bitmap directory scanned index key limit exceeded")
                return rows, None


def _rooted_indexed_graph_edges_page(runtime, write_set, root, leaves, node_id, *, incoming, kind, max_results,
                                     cursor, table_count, max_value_bytes, max_scanned_index_keys):
    from bisect import bisect_left
    from .adjacency_key import (decode_incoming_key, decode_outgoing_key, incoming_key, incoming_prefix,
                                outgoing_key, outgoing_prefix)
    from .adjacency_leaf import read_leaf
    from .adjacency_root import read_root, route_root
    from .edge_page import edge_page_key

    if node_id and _get_validated_rooted_bitmap_value(
            runtime, write_set, 2, node_id, max_value_bytes=max_value_bytes) is None:
        raise ValueError(f"Node {node_id} does not exist")
    minimum = -(2**63)
    if incoming:
        prefix = incoming_prefix(node_id)
        lower = incoming_key(node_id, *(cursor if cursor is not None else (0, minimum, minimum)))
    else:
        prefix = outgoing_prefix(node_id)
        lower = outgoing_key(node_id, *(cursor if cursor is not None else (minimum, minimum)))
    _, entries = read_root(root)
    child = route_root(root, lower)
    if child is None:
        return [], None
    start = next(index for index, (_, page) in enumerate(entries) if page == child)
    rows, scanned = [], 0
    endpoint = "source_id" if incoming else "target_id"
    for _, page in entries[start:]:
        _, keys = read_leaf(leaves[page])
        for key in keys[bisect_left(keys, lower):]:
            if key[:8] != prefix:
                return rows, None
            if scanned == max_scanned_index_keys:
                raise ValueError("Bitmap directory scanned index key limit exceeded")
            scanned += 1
            edge_id = (decode_incoming_key(key) if incoming else decode_outgoing_key(key))[-1]
            normalized = _normalize_rooted_catalog_keys((("edges", edge_id),), table_count, 1)
            row, = _get_validated_rooted_catalog_rows(
                runtime, write_set, normalized, table_count=table_count, max_value_bytes=max_value_bytes)
            if row is None:
                raise ValueError("Rooted catalog view changed during indexed read")
            if kind is not None and row["kind"] != kind:
                continue
            if len(rows) == max_results:
                return rows, edge_page_key(row, incoming)
            rows.append({name: row[name] for name in ("id", endpoint, "kind", "position")})
    return rows, None


class RootedIndexedGraphReadView:
    """Reuse validated explicit indexes while the caller maintains a stable locked view."""

    def __init__(self, runtime, write_set, outgoing_root_page, incoming_root_page, *, table_count,
                 max_children, max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
                 max_file_pages, max_owned_pages, max_value_bytes, max_records, max_total_bytes):
        validate_rooted_bitmap_catalog_adjacency(
            runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
            max_children=max_children, max_scanned_edges=max_scanned_edges, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes)
        self._outgoing = _read_rooted_bitmap_adjacency_tree_pages(
            runtime, write_set, outgoing_root_page, max_children=max_children, max_file_pages=max_file_pages)
        self._incoming = _read_rooted_bitmap_adjacency_tree_pages(
            runtime, write_set, incoming_root_page, max_children=max_children, max_file_pages=max_file_pages)
        self._runtime, self._write_set = runtime, write_set
        self._table_count, self._max_value_bytes = table_count, max_value_bytes
        self._closed = False

    def _ensure_open(self):
        if self._closed:
            raise ValueError("Rooted indexed graph read view is closed")

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self._closed = True
        self._runtime = self._write_set = self._outgoing = self._incoming = None

    def edges_page(self, node_id, *, incoming=False, kind=None, max_results, cursor=None, max_scanned_index_keys):
        """Page indexed edges without revalidating the caller-maintained view."""
        from .edge_page import validate_edge_page

        self._ensure_open()
        cursor = validate_edge_page(node_id, incoming, kind, max_results, cursor)
        if type(max_scanned_index_keys) is not int or not 0 <= max_scanned_index_keys < 2**63:
            raise ValueError("Invalid bitmap directory scanned index key limit")
        root, leaves = self._incoming if incoming else self._outgoing
        return _rooted_indexed_graph_edges_page(
            self._runtime, self._write_set, root, leaves, node_id, incoming=incoming, kind=kind,
            max_results=max_results, cursor=cursor, table_count=self._table_count,
            max_value_bytes=self._max_value_bytes, max_scanned_index_keys=max_scanned_index_keys)


class DiscoveredRootedIndexedGraphReadView(RootedIndexedGraphReadView):
    """Reuse discovered indexes while the caller maintains an unchanged locked view."""

    def __init__(self, runtime, write_set, *, table_count, max_children, max_scanned_edges, max_write_set_bytes,
                 other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                 max_value_bytes, max_records, max_total_bytes):
        limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                      max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        validation = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                          max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        metadata = validate_discovered_rooted_bitmap_catalog(
            runtime, write_set, **limits, **validation, max_write_set_bytes=max_write_set_bytes)["metadata"]
        if metadata["version"] != 3 or metadata["manifest_page"] is None:
            raise ValueError("A version 3 indexed catalog is required")
        resources = ExitStack()
        try:
            size = _invoke(runtime, 6, 11, write_set)
            private = _invoke(runtime, 6, 10, size)
            resources.callback(_invoke, runtime, 6, 17, private)
            _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
            _stage_legacy_root_projection(runtime, private)
            super().__init__(runtime, private, metadata["outgoing_root"], metadata["incoming_root"],
                             **(limits | {"other_pages": (*other_pages, metadata["manifest_page"])}), **validation)
        except BaseException:
            resources.close()
            raise
        self._resources = resources

    def close(self):
        if not self._closed:
            super().close()
            self._resources.close()


def _rooted_graph_edge_page_from_matches(matches, incoming, max_results, cursor):
    from heapq import nsmallest
    from .edge_page import edge_page_key

    with closing(matches):
        eligible = (row for row in matches if cursor is None or edge_page_key(row, incoming) >= cursor)
        rows = nsmallest(max_results + 1, eligible, key=lambda row: edge_page_key(row, incoming))
    next_cursor = edge_page_key(rows.pop(), incoming) if len(rows) > max_results else None
    endpoint = "source_id" if incoming else "target_id"
    return [{name: row[name] for name in ("id", endpoint, "kind", "position")} for row in rows], next_cursor


class RootedGraphReadSnapshot(NativeGraphReadSnapshot):
    """Bounded adjacency and node summaries from one locked, stable rooted view."""

    def __init__(self, runtime, write_set, *, table_count, max_nodes, max_edges,
                 include_nodes=False, include_edges=True, max_node_intention_bytes=None, other_pages=(),
                 max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                 max_value_bytes, max_records, max_total_bytes):
        from .catalog_interchange import decode_catalog_record
        from .edge_page import edge_page_key

        if type(include_nodes) is not bool or type(include_edges) is not bool:
            raise ValueError("Snapshot inclusion flags must be booleans")
        for value in (max_nodes, max_edges):
            if type(value) is not int or not 0 <= value < 2**63:
                raise ValueError("Invalid rooted graph snapshot count limit")
        if max_node_intention_bytes is not None and (
                not include_nodes or type(max_node_intention_bytes) is not int
                or not 0 <= max_node_intention_bytes < 2**63):
            raise ValueError("Invalid rooted graph snapshot intention byte limit")
        limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        validate_rooted_bitmap_catalog(
            runtime, write_set, table_count=table_count, **limits, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes)
        nodes, node_rows = set(), {} if include_nodes else None
        outgoing, incoming = ({}, {}) if include_edges else (None, None)
        rows = _iter_validated_rooted_bitmap_values(
            runtime, write_set, 2, max_value_bytes=max_value_bytes,
            max_records=max_nodes, max_total_bytes=max_total_bytes)
        intention_bytes = 0
        with closing(rows):
            for key, data in rows:
                _, row = decode_catalog_record(2, key, data, table_count=table_count)
                nodes.add(row["id"])
                if include_nodes:
                    intention_bytes += len(row["intention"].encode("utf-8"))
                    if max_node_intention_bytes is not None and intention_bytes > max_node_intention_bytes:
                        raise ValueError("Rooted graph snapshot node intention bytes exceed limit")
                    node_rows[row["id"]] = dict(row)
        edge_count, edge_bytes = 0, 0
        for table in (3, 8, 9):
            rows = _iter_validated_rooted_bitmap_values(
                runtime, write_set, table, max_value_bytes=max_value_bytes,
                max_records=max_edges - edge_count, max_total_bytes=max_total_bytes - edge_bytes)
            with closing(rows):
                for key, data in rows:
                    edge_count += 1
                    edge_bytes += len(data)
                    if include_edges:
                        _, row = decode_catalog_record(table, key, data, table_count=table_count)
                        outgoing.setdefault(row["source_id"], []).append((edge_page_key(row, False), row))
                        incoming.setdefault(row["target_id"], []).append((edge_page_key(row, True), row))
        if include_edges:
            for groups in (outgoing, incoming):
                for edges in groups.values():
                    edges.sort(key=lambda item: item[0])
        self._nodes, self._outgoing, self._incoming = nodes, outgoing, incoming
        self._node_rows = node_rows
        self._node_ids = sorted(nodes) if include_nodes else None


def commit_rooted_bitmap_directory(runtime, write_set, journal, transaction, *,
                                   directory_path, database_name, temporary_name, journal_name,
                                   other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                   max_owned_pages, max_staged_pages):
    """Journal a validated staged view using the head and roots stored on page 1.

    The caller must keep the locked view stable, supply other reservations,
    validate table requirements and graph references, and follow the exact
    journal recovery and uncertain-outcome rules of commit_bitmap_directory.
    """
    with _rooted_view(runtime, write_set) as (roots, head, _):
        return commit_bitmap_directory(
            runtime, write_set, roots, head, journal, transaction,
            directory_path=directory_path, database_name=database_name,
            temporary_name=temporary_name, journal_name=journal_name, other_pages=other_pages,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_staged_pages=max_staged_pages)


def commit_rooted_bitmap_catalog(runtime, write_set, journal, transaction, *,
                                 directory_path, database_name, temporary_name, journal_name,
                                 table_count, profile="draft", other_pages=(),
                                 max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                 max_staged_pages, max_value_bytes, max_records, max_total_bytes):
    """Validate a rooted catalog before its bounded journal commit.

    The exclusive lock, cache, staged view and reservations must remain stable
    across both steps. Commit failures retain the journal recovery rules of
    commit_rooted_bitmap_directory.
    """
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, profile=profile, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    return commit_rooted_bitmap_directory(
        runtime, write_set, journal, transaction, directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, max_staged_pages=max_staged_pages, **limits)


def commit_rooted_bitmap_indexed_catalog(runtime, write_set, outgoing_root_page, incoming_root_page,
                                         journal, transaction, *, directory_path, database_name,
                                         temporary_name, journal_name, table_count, max_children,
                                         max_scanned_edges, profile="draft", other_pages=(),
                                         max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                         max_staged_pages, max_value_bytes, max_records, max_total_bytes):
    """Validate graph and both indexes, then journal a stable rooted write set.

    The caller locates index roots, supplies other reservations and keeps the
    exclusive view stable. Commit failure retains the existing exact-journal
    recovery and uncertain-outcome rules.
    """
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validate_rooted_bitmap_catalog_adjacency(
        runtime, write_set, outgoing_root_page, incoming_root_page, table_count=table_count,
        max_children=max_children, max_scanned_edges=max_scanned_edges, profile=profile, **limits,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, outgoing_root_page, max_children=max_children, max_file_pages=max_file_pages)
    _, in_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, incoming_root_page, max_children=max_children, max_file_pages=max_file_pages)
    reservations = (*other_pages, outgoing_root_page, *out_leaves, incoming_root_page, *in_leaves)
    return commit_rooted_bitmap_catalog(
        runtime, write_set, journal, transaction, directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, table_count=table_count, profile=profile,
        **(limits | {"other_pages": reservations}), max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)


def commit_discoverable_rooted_bitmap_catalog(runtime, write_set, journal, transaction, *,
                                               directory_path, database_name, temporary_name, journal_name,
                                               table_count, max_children, max_scanned_edges, max_write_set_bytes,
                                               profile="draft", other_pages=(), max_directory_pages, max_ranges,
                                               max_file_pages, max_owned_pages, max_staged_pages, max_value_bytes,
                                               max_records, max_total_bytes):
    """Validate and journal a version 3 indexed catalog under one stable lock.

    The caller supplies complete external reservations and follows the exact
    journal recovery and uncertain-outcome rules. Windows publication remains
    unsupported. This does not enable version 3 mutation operations.
    """
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    result = validate_discovered_rooted_bitmap_catalog(
        runtime, write_set, table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        max_write_set_bytes=max_write_set_bytes, profile=profile, **limits, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    metadata = result["metadata"]
    if metadata["version"] != 3 or metadata["manifest_page"] is None:
        raise ValueError("A version 3 indexed catalog is required")
    outgoing, incoming = metadata["outgoing_root"], metadata["incoming_root"]
    _, out_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, outgoing, max_children=max_children, max_file_pages=max_file_pages)
    _, in_leaves = _read_rooted_bitmap_adjacency_tree_pages(
        runtime, write_set, incoming, max_children=max_children, max_file_pages=max_file_pages)
    reservations = (*other_pages, metadata["manifest_page"], outgoing, *out_leaves, incoming, *in_leaves)
    with ExitStack() as resources:
        directory = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, directory)
        _invoke(runtime, 18, 4, write_set, 1, directory)
        count = _invoke(runtime, 76, 2, directory)
        head = _invoke(runtime, 76, 8, directory)
        roots = sorted(_invoke(runtime, 76, 6, directory, index) for index in range(count))
        root_bytes = b"".join(root.to_bytes(8, "little") for root in roots)
        root_handle = _invoke(runtime, 6, 10, len(root_bytes))
        resources.callback(_invoke, runtime, 6, 17, root_handle)
        runtime.write_buffer(root_handle, root_bytes)
        return commit_bitmap_directory(
            runtime, write_set, root_handle, head, journal, transaction,
            directory_path=directory_path, database_name=database_name, temporary_name=temporary_name,
            journal_name=journal_name, **(limits | {"other_pages": reservations}),
            max_staged_pages=max_staged_pages)


def replace_rooted_bitmap_directory(runtime, write_set, descriptors, page_ids, *, other_pages=(),
                                    max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                    max_write_set_bytes, ranges_per_page=126):
    """Stage a replacement chain, head update and old-page release atomically.

    The descriptor sequence must match the current directory and new page IDs
    must be free. The caller must validate table requirements and graph
    references and ensure no other references to the retired chain exist.
    """
    _, page_ids = _stage_inputs(descriptors, page_ids, max_directory_pages,
                                max_ranges, ranges_per_page)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        with _rooted_view(runtime, private) as (_, old_head, _):
            old_descriptors, _ = read_bitmap_directory(
                runtime, private, old_head, max_pages=max_directory_pages, max_ranges=max_ranges)
        if old_descriptors != descriptors:
            raise ValueError("Replacement bitmap descriptors differ from the existing directory")
        claim_and_stage_bitmap_directory(
            runtime, private, descriptors, page_ids, max_pages=max_directory_pages,
            max_ranges=max_ranges, max_write_set_bytes=max_write_set_bytes,
            ranges_per_page=ranges_per_page)
        stage_bitmap_directory_head(runtime, private, page_ids[0])
        release_bitmap_directory(
            runtime, private, old_head, max_pages=max_directory_pages,
            max_ranges=max_ranges, max_write_set_bytes=max_write_set_bytes)
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return len(page_ids)


def bootstrap_rooted_bitmap_directory(runtime, write_set, descriptors, tables, directory_pages, *,
                                      other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                      max_owned_pages, max_write_set_bytes, max_staged_pages,
                                      ranges_per_page=126):
    """Stage empty rooted trees and a directory in an unpublished fixed-size file.

    The caller prepares valid bitmaps with the selected pages free and must
    own the exclusive lock, file, and all supplied reservations. Page 1 must
    be zero and the write set empty. This does not create, resize, publish,
    initialize catalog records or validate graph semantics.
    """
    count, directory_pages = _stage_inputs(descriptors, directory_pages, max_directory_pages,
                                           max_ranges, ranges_per_page)
    if not isinstance(tables, (tuple, list)) or not 1 <= len(tables) <= 253:
        raise ValueError("Invalid bitmap directory tables")
    tables = tuple(tables)
    previous, selected = 0, set(directory_pages)
    if len(selected) != len(directory_pages):
        raise ValueError("Invalid bitmap directory page IDs")
    normalized = []
    for row in tables:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ValueError("Invalid bitmap directory table")
        table, root, leaf = row
        if (type(table) is not int or not previous < table < 2**63 or
                type(root) is not int or not 2 <= root < 2**63 or
                type(leaf) is not int or not 2 <= leaf < 2**63 or
                root == leaf or root in selected or leaf in selected):
            raise ValueError("Invalid bitmap directory table IDs or pages")
        selected.update((root, leaf))
        normalized.append((table, root, leaf))
        previous = table
    tables = tuple(normalized)
    for value, name in ((max_write_set_bytes, "write-set byte limit"),
                        (max_file_pages, "maximum file pages")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    if _invoke(runtime, 18, 3, write_set):
        raise ValueError("Bitmap directory bootstrap requires an empty write set")
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if pages > max_file_pages or any(page >= pages for page in selected):
        raise ValueError("Bitmap directory bootstrap page is outside the permitted file")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, root_directory, sequence = buffer(size), buffer(4096), buffer(len(descriptors))
        descriptor, verify, image, bitmap, target = buffer(32), *(buffer(4096) for _ in range(4))
        indexes, images = buffer(16), buffer(8192)
        ids = _invoke(runtime, 7, 1, count)
        resources.callback(_invoke, runtime, 7, 10, ids)
        _invoke(runtime, 18, 4, write_set, 1, root_directory)
        if any(runtime.read_buffer(root_directory, 4096)):
            raise ValueError("Bitmap directory bootstrap requires a zero root page")
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 70, 1, root_directory, directory_pages[0])
        for table, root, leaf in tables:
            _invoke(runtime, 70, 3, root_directory, table, root)
            _invoke(runtime, 14, 1, image, leaf)
            _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, root,
                    image, bitmap, target, indexes, images)
            _invoke(runtime, 13, 10, image)
            _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, leaf,
                    image, bitmap, target, indexes, images)
        claim_and_stage_bitmap_directory(
            runtime, private, descriptors, directory_pages, max_pages=max_directory_pages,
            max_ranges=max_ranges, max_write_set_bytes=max_write_set_bytes, ranges_per_page=ranges_per_page)
        _invoke(runtime, 18, 5, private, 1, root_directory)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return len(tables)


def stage_rooted_bitmap_tree(runtime, write_set, table, root, leaf, *, other_pages=(),
                             max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                             max_write_set_bytes, max_staged_pages):
    """Stage an additional empty tree and root-directory entry on a private copy.

    The caller selects free pages and validates table and graph semantics before
    commit. The original write set changes only after final ownership checks.
    """
    for value, name in ((table, "table"), (root, "root"), (leaf, "leaf"),
                        (max_write_set_bytes, "write-set byte limit")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if root < 2 or leaf < 2 or root == leaf:
        raise ValueError("Invalid bitmap directory tree pages")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(4096)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _invoke(runtime, 18, 4, private, 1, directory)
        _invoke(runtime, 70, 2, directory)
        if _invoke(runtime, 70, 4, directory, table):
            raise ValueError("Bitmap directory table already exists")
        head = _invoke(runtime, 70, 8, directory)
        descriptors, _ = read_bitmap_directory(runtime, private, head,
                                               max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        image, bitmap, target = buffer(4096), buffer(4096), buffer(4096)
        indexes, images = buffer(16), buffer(8192)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 70, 3, directory, table, root)
        _invoke(runtime, 14, 1, image, leaf)
        _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, root,
                image, bitmap, target, indexes, images)
        _invoke(runtime, 13, 10, image)
        _invoke(runtime, 64, 1, private, sequence, descriptor, ids, verify, leaf,
                image, bitmap, target, indexes, images)
        _invoke(runtime, 18, 5, private, 1, directory)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return root


def release_rooted_bitmap_tree(runtime, write_set, table, *, other_pages=(),
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages):
    """Retire a rooted tree and release its pages on a private write-set copy.

    The caller must retire all references and validate table and graph
    semantics before commit. At least one tree must remain.
    """
    for value, name in ((table, "table"), (max_file_pages, "maximum file pages"),
                        (max_owned_pages, "maximum owned pages"),
                        (max_write_set_bytes, "write-set byte limit")):
        if type(value) is not int or not 1 <= value < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    _invoke(runtime, 18, 3, write_set)
    cache = _invoke(runtime, 18, 9, write_set)
    pages = _invoke(runtime, 11, 6, cache)
    if pages > max_file_pages:
        raise ValueError("Bitmap directory file page limit exceeded")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        def vector(length):
            handle = _invoke(runtime, 7, 1, length)
            resources.callback(_invoke, runtime, 7, 10, handle)
            return handle

        private, directory = buffer(size), buffer(4096)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _invoke(runtime, 18, 4, private, 1, directory)
        table_count = _invoke(runtime, 70, 2, directory)
        if table_count <= 1:
            raise ValueError("Bitmap directory must retain at least one tree")
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        head = _invoke(runtime, 70, 8, directory)
        descriptors, _ = read_bitmap_directory(runtime, private, head,
                                               max_pages=max_directory_pages, max_ranges=max_ranges)
        root_list, root_page, leaf, overflow, markers = buffer(8), buffer(4096), buffer(4096), buffer(4096), buffer(pages)
        runtime.write_buffer(root_list, root.to_bytes(8, "little"))
        tree_args = (private, root_list, root_page, leaf, overflow, markers)
        count = _invoke(runtime, 67, 1, *tree_args)
        if count > max_owned_pages:
            raise ValueError("Bitmap directory ownership limit exceeded")
        tree_ids = vector(count)
        _invoke(runtime, 67, 2, *tree_args, tree_ids)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images = buffer(4096), buffer(4096), buffer(8), buffer(4096)
        ids = vector(len(descriptors) // 32)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 70, 7, directory, table)
        _invoke(runtime, 18, 5, private, 1, directory)
        _invoke(runtime, 64, 7, private, sequence, descriptor, ids, verify,
                bitmap, target, indexes, images, tree_ids)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return count


def _stage_rooted_bitmap_value(runtime, write_set, table, key, value, *, delete, overflow_pages,
                               reclaim_overflow, other_pages,
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages, max_value_bytes, _catalog_table=0,
                               _compact_inline=False, _compact_replacements=False):
    for number, name in ((table, "table"), (key, "key"), (max_write_set_bytes, "write-set byte limit"),
                         (max_owned_pages, "maximum owned pages")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_staged_pages, "staged-page limit"), (max_value_bytes, "value byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not delete and (not isinstance(value, bytes) or len(value) > max_value_bytes):
        raise ValueError("Bitmap directory value exceeds limit")
    if not delete and overflow_pages is None and len(value) > 4096 - 32:
        raise ValueError("Bitmap directory inline value exceeds limit")
    if overflow_pages is not None:
        if not isinstance(overflow_pages, (tuple, list)) or not value:
            raise ValueError("Invalid bitmap directory overflow pages")
        overflow_pages = tuple(overflow_pages)
        if (len(overflow_pages) != (len(value) + OVERFLOW_CAPACITY - 1) // OVERFLOW_CAPACITY
                or len(overflow_pages) > max_owned_pages
                or any(type(page) is not int or not 2 <= page < 2**63 for page in overflow_pages)
                or len(set(overflow_pages)) != len(overflow_pages)):
            raise ValueError("Invalid bitmap directory overflow pages")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, leaf, scratch = (buffer(length) for length in
                                                        (size, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, private, root, root_page)
        leaf_id = _invoke(runtime, 14, 3, root_page, key)
        _invoke(runtime, 18, 4, private, leaf_id, leaf)
        first = 0
        if reclaim_overflow and _invoke(runtime, 13, 2, leaf, key) != -1:
            previous = buffer(_invoke(runtime, 13, 3, leaf, key))
            _invoke(runtime, 13, 4, leaf, key, previous, 0)
            if _invoke(runtime, 23, 3, previous) == 1:
                first = _invoke(runtime, 23, 5, previous)
        if delete:
            changed = _invoke(runtime, 68, 4, private, root, key, root_page, leaf)
            if not changed:
                if _invoke(runtime, 18, 3, private) > max_staged_pages:
                    raise ValueError("Bitmap directory staged-page limit exceeded")
                return 0
        elif overflow_pages is None:
            source, envelope = buffer(len(value)), buffer(32 + len(value))
            runtime.write_buffer(source, value)
            operation = (7 if _catalog_table == 2 else 8 if _catalog_table in (3, 8, 9) else
                         10 if _catalog_table in (1, 4, 5, 6, 7, 10) else 3)
            arguments = (private, root, key, source, root_page, leaf, scratch, envelope)
            if _compact_inline:
                checked_table = _catalog_table if operation != 3 else 0
                changed = _invoke(runtime, 68, 92 if _compact_replacements else 86,
                                  *arguments, checked_table, max_staged_pages)
            else:
                changed = _invoke(runtime, 68, operation, *arguments,
                                  *((_catalog_table,) if operation in (8, 10) else ()))
            if changed == -1:
                raise NativeCatalogError(13, 5, 16)
        if first or overflow_pages is not None:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
            bitmap, target, overflow = buffer(4096), buffer(4096), buffer(4096)
            release_indexes, release_images = buffer(8), buffer(4096)
            ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
            resources.callback(_invoke, runtime, 7, 10, ids)
            runtime.write_buffer(sequence, descriptors)
            if first:
                cache = _invoke(runtime, 18, 9, private)
                markers = buffer(_invoke(runtime, 11, 6, cache))
                _invoke(runtime, 68, 6, private, sequence, descriptor, ids, verify, first, max_owned_pages,
                        overflow, bitmap, target, release_indexes, release_images, markers)
            if overflow_pages is not None:
                source, envelope = buffer(len(value)), buffer(32)
                indexes, images = buffer(16), buffer(8192)
                runtime.write_buffer(source, value)
                packed = buffer(len(overflow_pages) * 8)
                runtime.write_buffer(packed, b"".join(page.to_bytes(8, "little") for page in overflow_pages))
                operation = 9 if _catalog_table == 2 else 11 if _catalog_table in (5, 10) else 5
                _invoke(runtime, 68, operation, private, sequence, descriptor, ids, verify,
                        source, packed, overflow, bitmap, target, indexes, images,
                        *((_catalog_table,) if operation == 11 else ()))
                _invoke(runtime, 23, 2, len(value), overflow_pages[0], envelope)
                changed = _invoke(runtime, 13, 5, leaf, key, envelope, 0, 32, scratch)
        if overflow_pages is not None:
            _invoke(runtime, 18, 5, private, leaf_id, leaf)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return changed


def stage_rooted_bitmap_inline(runtime, write_set, table, key, value, *, other_pages=(),
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages, max_value_bytes,
                               reclaim_overflow=False, _catalog_table=0):
    """Insert or replace a fitting inline value on a private write-set copy.

    The caller validates table and graph semantics. This does not split leaves,
    allocate overflow pages, or reclaim an existing overflow value unless
    reclaim_overflow is explicitly enabled.
    """
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid bitmap directory overflow reclamation flag")
    return _stage_rooted_bitmap_value(
        runtime, write_set, table, key, value, delete=False, overflow_pages=None, reclaim_overflow=reclaim_overflow,
        other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, _catalog_table=_catalog_table)


def stage_rooted_bitmap_inline_compact(runtime, write_set, table, key, value, *, other_pages=(),
                                       max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                       max_write_set_bytes, max_staged_pages, max_value_bytes,
                                       reclaim_overflow=False, _catalog_table=0, reclaim_replaced_inline=False):
    """Stage an inline value, retrying after compacting a fragmented leaf.

    The operation never splits or allocates a leaf. It leaves the original
    write set unchanged on failure before the final replacement. Opting in
    allows an existing map slot to change when compacting a replacement.
    """
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid bitmap directory overflow reclamation flag")
    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    return _stage_rooted_bitmap_value(
        runtime, write_set, table, key, value, delete=False, overflow_pages=None, reclaim_overflow=reclaim_overflow,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, _catalog_table=_catalog_table,
        _compact_inline=True, _compact_replacements=reclaim_replaced_inline)


def delete_rooted_bitmap_value(runtime, write_set, table, key, *, other_pages=(),
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages, reclaim_overflow=False):
    """Delete a value on a private copy, returning zero if the key is absent.

    Overflow reclamation must be explicitly enabled. The caller validates table
    and graph semantics and handles locking, journal recovery and commit.
    """
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid bitmap directory overflow reclamation flag")
    return _stage_rooted_bitmap_value(
        runtime, write_set, table, key, None, delete=True, overflow_pages=None, reclaim_overflow=reclaim_overflow,
        other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=0)


def stage_rooted_bitmap_overflow(runtime, write_set, table, key, value, page_ids, *, other_pages=(),
                                 max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                 max_write_set_bytes, max_staged_pages, max_value_bytes,
                                 reclaim_overflow=False, _catalog_table=0):
    """Stage an overflow value using caller-selected pages on a private copy.

    Page IDs are in chain order and must be free, or belong to the replaced
    chain when reclamation is enabled. Leaf splitting, table/graph semantics,
    locking and commit remain the caller's responsibility.
    """
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid bitmap directory overflow reclamation flag")
    if not isinstance(page_ids, (tuple, list)):
        raise ValueError("Invalid bitmap directory overflow pages")
    return _stage_rooted_bitmap_value(
        runtime, write_set, table, key, value, delete=False, overflow_pages=page_ids,
        reclaim_overflow=reclaim_overflow, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, _catalog_table=_catalog_table)


def split_rooted_bitmap_leaf(runtime, write_set, table, pivot, new_leaf, *, other_pages=(),
                             max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                             max_write_set_bytes, max_staged_pages):
    """Split the leaf containing pivot using a caller-selected free page.

    The caller selects the pivot and page and validates table and graph
    semantics. The operation does not insert a value, rebalance or commit.
    """
    for number, name in ((table, "table"), (pivot, "pivot"), (new_leaf, "new leaf"),
                         (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if new_leaf < 2 or type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory split limits")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, leaf, left, right = (
            buffer(length) for length in (size, 4096, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images = buffer(4096), buffer(4096), buffer(16), buffer(8192)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        _invoke(runtime, 68, 41, private, root, pivot, new_leaf, sequence, descriptor, ids, verify,
                root_page, leaf, left, right, bitmap, target, indexes, images)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return new_leaf


def split_rooted_bitmap_leaf_gubid_auto(runtime, write_set, table, key, new_envelope_bytes, *, other_pages=(),
                                        max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                        max_write_set_bytes, max_staged_pages):
    """Plan and stage a rooted leaf split without inserting the pending value.

    The caller holds the exclusive stable view and validates graph semantics.
    Ownership and reservations are checked before and after the private draft.
    The split does not maintain indexes or publish.
    """
    for number, name in ((table, "table"), (key, "key"), (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if (type(new_envelope_bytes) is not int or not 0 <= new_envelope_bytes <= 4064 or
            type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63):
        raise ValueError("Invalid bitmap directory split limits")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, leaf, left, right = (
            buffer(length) for length in (size, 4096, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images, planned = buffer(4096), buffer(4096), buffer(16), buffer(8192), buffer(8)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        page = _invoke(runtime, 79, 2, private, root, key, new_envelope_bytes, sequence, descriptor, ids, verify,
                       root_page, leaf, left, right, bitmap, target, indexes, images, planned, max_staged_pages)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return page


def merge_rooted_bitmap_leaves(runtime, write_set, table, left_key, *, other_pages=(),
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages):
    """Merge a routed leaf with its right neighbor and release the latter.

    The combined records must fit one leaf. The caller validates table and
    graph semantics and handles locking, journal recovery and commit.
    """
    for number, name in ((table, "table"), (left_key, "left key"),
                         (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, left, right, merged = (
            buffer(length) for length in (size, 4096, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, private, root, root_page)
        index = _invoke(runtime, 68, 40, root_page, left_key)
        count = _invoke(runtime, 14, 2, root_page)
        if index + 1 == count:
            raise ValueError("Bitmap directory leaf has no right neighbor")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images = buffer(4096), buffer(4096), buffer(8), buffer(4096)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        right_id = _invoke(runtime, 68, 42, private, root, index, sequence, descriptor, ids, verify,
                           root_page, left, right, merged, bitmap, target, indexes, images)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_directory(
            runtime, private, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return right_id


def compact_rooted_bitmap_tree(runtime, write_set, table, *, max_pairs, max_merges, other_pages=(),
                               max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                               max_write_set_bytes, max_staged_pages):
    """Merge fitting adjacent leaves on a private copy and return released page IDs."""
    return _compact_rooted_bitmap_tree(
        runtime, write_set, table, start_key=1, max_pairs=max_pairs, max_merges=max_merges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)["released_pages"]


def compact_rooted_bitmap_tree_page(runtime, write_set, table, *, start_key=1, max_pairs, max_merges,
                                    other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                    max_write_set_bytes, max_staged_pages):
    """Consolidate a bounded tree range, returning a continuation for the same stable view."""
    if any(type(value) is not int or not 1 <= value < 2**63 for value in (start_key, max_pairs, max_merges)):
        raise ValueError("Invalid bitmap directory compaction page bounds")
    return _compact_rooted_bitmap_tree(
        runtime, write_set, table, start_key=start_key, max_pairs=max_pairs, max_merges=max_merges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)


def _compact_rooted_bitmap_tree(runtime, write_set, table, *, start_key, max_pairs, max_merges, other_pages,
                                max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                max_write_set_bytes, max_staged_pages):
    for number, name in ((table, "table"), (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_pairs, "pair limit"), (max_merges, "merge limit"),
                         (max_staged_pages, "staged-page limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page = (buffer(length) for length in (size, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, private, root, root_page)
        index = _invoke(runtime, 68, 40, root_page, start_key)
        count = _invoke(runtime, 14, 2, root_page)
        checked, released = 0, []
        capacity = min(max_pairs, max_merges, count - 1)
        if capacity:
            descriptors, _ = read_bitmap_directory(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
            left, right, merged, bitmap, target = (buffer(4096) for _ in range(5))
            indexes, images, selection, released_ids, result = (
                buffer(length) for length in (8, 4096, 16, capacity * 8, 16))
            ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
            resources.callback(_invoke, runtime, 7, 10, ids)
            runtime.write_buffer(sequence, descriptors)
            merged_count = _invoke(runtime, 68, 44, private, root, index, max_pairs, max_merges,
                                   max_staged_pages, sequence, descriptor, ids, verify, root_page,
                                   left, right, merged, bitmap, target, indexes, images, selection,
                                   released_ids, result)
            position = runtime.read_buffer(result, 16)
            index = int.from_bytes(position[:8], "little")
            checked = int.from_bytes(position[8:], "little")
            packed = runtime.read_buffer(released_ids, merged_count * 8)
            released = [int.from_bytes(packed[offset:offset + 8], "little")
                        for offset in range(0, len(packed), 8)]
            validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 18, 4, private, root, root_page)
        count = _invoke(runtime, 14, 2, root_page)
        next_key = (_invoke(runtime, 14, 4, root_page, index - 1) + 1 if index else 1) if index + 1 < count else None
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return {"released_pages": tuple(released), "examined_pairs": checked, "next_key": next_key}


def plan_rooted_bitmap_pages(runtime, write_set, count, *, other_pages=(),
                             max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                             max_write_set_bytes, max_staged_pages):
    """Return lowest free page IDs without reserving them in the write set.

    The exclusive lock, cache and write set must remain stable until the
    caller claims these pages. Planning does not consider pages to be reclaimed.
    """
    if type(count) is not int or not 0 <= count < 2**63:
        raise ValueError("Invalid bitmap directory page count")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory = buffer(4096)
        view = validate_rooted_bitmap_directory(
            runtime, write_set, other_pages=other_pages, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        if count > max_owned_pages - view["ordinary_pages"]:
            raise ValueError("Bitmap directory ownership limit exceeded")
        if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        if not count:
            return ()
        _invoke(runtime, 18, 4, write_set, 1, directory)
        descriptors, _ = read_bitmap_directory(
            runtime, write_set, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        if count > (2**63 - 1) // 8:
            raise ValueError("Bitmap directory page count is too large")
        selected = buffer(count * 8)
        sequence = buffer(len(descriptors))
        runtime.write_buffer(sequence, descriptors)
        found = _invoke(runtime, 64, 9, write_set, sequence, selected, max_staged_pages)
        if found != count:
            raise ValueError("Bitmap directory has insufficient free pages")
        data = runtime.read_buffer(selected, count * 8)
        return tuple(int.from_bytes(data[offset:offset + 8], "little")
                     for offset in range(0, len(data), 8))


def _choose_rooted_bitmap_pivot(runtime, write_set, table, key, new_size):
    if new_size > 4064:
        raise ValueError("Bitmap directory has no fitting leaf split")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        directory, root_page, leaf = (buffer(4096) for _ in range(3))
        _invoke(runtime, 18, 4, write_set, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        pivot = _invoke(runtime, 68, 38, write_set, root, key, new_size, root_page, leaf)
        if not pivot:
            raise ValueError("Bitmap directory has no fitting leaf split")
        return pivot


def stage_rooted_bitmap_inline_auto(runtime, write_set, table, key, value, *, other_pages=(),
                                    max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                    max_write_set_bytes, max_staged_pages, max_value_bytes,
                                    reclaim_overflow=False, _catalog_table=0, reclaim_replaced_inline=False,
                                    gubid_split_planning=False):
    """Stage an inline value, compacting or splitting its leaf when needed.

    Returns (inserted, new leaf ID), with zero for the ID when no split was
    needed. Planning uses currently free pages and does not reserve them.
    Reclaiming a replaced inline map record is opt-in and may change its slot.
    GUBID-authored split planning is separately opt-in.
    """
    if type(gubid_split_planning) is not bool:
        raise ValueError("Invalid GUBID split planning flag")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                  max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    options = dict(limits, max_value_bytes=max_value_bytes, reclaim_overflow=reclaim_overflow,
                   _catalog_table=_catalog_table, reclaim_replaced_inline=reclaim_replaced_inline)
    try:
        return stage_rooted_bitmap_inline_compact(runtime, write_set, table, key, value, **options), 0
    except NativeCatalogError as error:
        if (error.library, error.operation, error.code) != (13, 5, 16):
            raise

    size = _invoke(runtime, 6, 11, write_set)
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        if gubid_split_planning:
            new_leaf = split_rooted_bitmap_leaf_gubid_auto(runtime, private, table, key, 32 + len(value), **limits)
        else:
            pivot = _choose_rooted_bitmap_pivot(runtime, private, table, key, 32 + len(value))
            new_leaf, = plan_rooted_bitmap_pages(runtime, private, 1, **limits)
            split_rooted_bitmap_leaf(runtime, private, table, pivot, new_leaf, **limits)
        inserted = stage_rooted_bitmap_inline_compact(runtime, private, table, key, value, **options)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return inserted, new_leaf


def replace_rooted_bitmap_inline_gubid_auto(runtime, write_set, table, key, value, *, other_pages=(),
                                              max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                              max_write_set_bytes, max_staged_pages, max_value_bytes,
                                              _catalog_table=0):
    """Replace an existing inline value with GUBID compaction and split retry.

    The exclusive view must remain stable. Existing overflow values are
    rejected; graph semantics, indexes and publication remain caller duties.
    """
    for number, name in ((table, "table"), (key, "key"), (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_staged_pages, "staged-page limit"), (max_value_bytes, "value byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(value, bytes) or len(value) > min(max_value_bytes, 4008):
        raise ValueError("Bitmap directory inline value exceeds limit")
    if type(_catalog_table) is not int or _catalog_table not in range(11):
        raise ValueError("Invalid bitmap directory catalog table")
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, leaf, left, right = (
            buffer(length) for length in (size, 4096, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, private, root, root_page)
        child = _invoke(runtime, 14, 3, root_page, key)
        _invoke(runtime, 18, 4, private, child, leaf)
        if _invoke(runtime, 13, 2, leaf, key) == -1:
            raise ValueError("Bitmap directory key does not exist")
        previous = buffer(_invoke(runtime, 13, 3, leaf, key))
        _invoke(runtime, 13, 4, leaf, key, previous, 0)
        if _invoke(runtime, 23, 3, previous) != 0:
            raise ValueError("Bitmap directory replacement requires an inline value")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images, planned = buffer(4096), buffer(4096), buffer(16), buffer(8192), buffer(8)
        work, source, envelope = buffer(4096), buffer(len(value)), buffer(len(value) + 32)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        runtime.write_buffer(source, value)
        page = _invoke(runtime, 79, 9, private, root, key, source, sequence, descriptor, ids, verify,
                       root_page, leaf, left, right, bitmap, target, indexes, images, planned,
                       max_staged_pages, work, envelope, _catalog_table)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return 0, page


def replace_rooted_bitmap_inline_batch_gubid_auto(
        runtime, write_set, table, replacements, *, other_pages=(), max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_splits):
    """Replace ordered inline values in one tree on a private write set.

    Every key must already exist and have an inline value. The caller maintains
    a stable exclusive view and handles graph validation, indexes and publication.
    """
    from .migration import _number

    for number, name in ((table, "table"), (max_write_set_bytes, "write-set byte limit")):
        if type(number) is not int or not 1 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    for number, name in ((max_staged_pages, "staged-page limit"), (max_value_bytes, "value byte limit"),
                         (max_records, "record limit"), (max_total_bytes, "total byte limit"),
                         (max_splits, "split limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(replacements, (tuple, list)) or len(replacements) > max_records:
        raise ValueError("Bitmap directory replacement count exceeds limit")
    packed, total, keys = bytearray(), 0, set()
    for item in replacements:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("Invalid bitmap directory replacement")
        key, value = item
        encoded_key = _number(key, positive=True)
        if not isinstance(value, bytes) or len(value) > min(max_value_bytes, 4008):
            raise ValueError("Bitmap directory inline value exceeds limit")
        total += len(value)
        if total > max_total_bytes or len(packed) > (2**63 - 1) - 16 - len(value):
            raise ValueError("Bitmap directory replacement bytes exceed limit")
        packed.extend(encoded_key + _number(len(value)) + value)
        keys.add(key)
    _invoke(runtime, 18, 3, write_set)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, root_page, leaf, left, right = (
            buffer(length) for length in (size, 4096, 4096, 4096, 4096, 4096))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 18, 4, private, 1, directory)
        root = _invoke(runtime, 70, 4, directory, table)
        if not root:
            raise ValueError("Bitmap directory table does not exist")
        _invoke(runtime, 18, 4, private, root, root_page)
        for key in keys:
            child = _invoke(runtime, 14, 3, root_page, key)
            _invoke(runtime, 18, 4, private, child, leaf)
            if _invoke(runtime, 13, 2, leaf, key) == -1:
                raise ValueError("Bitmap directory key does not exist")
            with ExitStack() as previous_resources:
                previous = _invoke(runtime, 6, 10, _invoke(runtime, 13, 3, leaf, key))
                previous_resources.callback(_invoke, runtime, 6, 17, previous)
                _invoke(runtime, 13, 4, leaf, key, previous, 0)
                if _invoke(runtime, 23, 3, previous) != 0:
                    raise ValueError("Bitmap directory replacement requires an inline value")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        bitmap, target, indexes, images, planned = buffer(4096), buffer(4096), buffer(16), buffer(8192), buffer(8)
        work, source = buffer(4096), buffer(len(packed))
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        runtime.write_buffer(source, bytes(packed))
        count = _invoke(runtime, 79, 10, private, root, source, sequence, descriptor, ids, verify,
                        root_page, leaf, left, right, bitmap, target, indexes, images, planned,
                        max_staged_pages, work, 0, max_records, max_total_bytes, max_splits)
        if count != len(replacements):
            raise ValueError("Bitmap directory replacement count changed during staging")
        validate_rooted_bitmap_directory(runtime, private, **limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return count


def stage_rooted_bitmap_overflow_auto(runtime, write_set, table, key, value, *, other_pages=(),
                                      max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                      max_write_set_bytes, max_staged_pages, max_value_bytes,
                                      reclaim_overflow=False, _catalog_table=0):
    """Plan currently free pages and stage an overflow value without splitting.

    Returns (inserted, page IDs). Planning does not reuse an old chain being
    reclaimed and is conservative about the current ownership budget.
    """
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid bitmap directory overflow reclamation flag")
    if (type(max_value_bytes) is not int or not 0 <= max_value_bytes < 2**63
            or not isinstance(value, bytes) or not value or len(value) > max_value_bytes):
        raise ValueError("Invalid bitmap directory overflow value")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                  max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    count = (len(value) + OVERFLOW_CAPACITY - 1) // OVERFLOW_CAPACITY
    pages = plan_rooted_bitmap_pages(runtime, write_set, count, **limits)
    inserted = stage_rooted_bitmap_overflow(
        runtime, write_set, table, key, value, pages, **limits,
        max_value_bytes=max_value_bytes, reclaim_overflow=reclaim_overflow, _catalog_table=_catalog_table)
    return inserted, pages


def stage_rooted_bitmap_overflow_auto_split(runtime, write_set, table, key, value, *, other_pages=(),
                                            max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                            max_write_set_bytes, max_staged_pages, max_value_bytes,
                                            reclaim_overflow=False, _catalog_table=0, gubid_split_planning=False):
    """Stage an overflow value, splitting its leaf if the envelope does not fit.

    Returns (inserted, overflow page IDs, new leaf ID). A zero leaf ID means
    no split was needed. Planning uses free pages, not reclaimed old pages.
    GUBID-authored split planning is separately opt-in.
    """
    if type(gubid_split_planning) is not bool:
        raise ValueError("Invalid GUBID split planning flag")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                  max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    options = dict(limits, max_value_bytes=max_value_bytes, reclaim_overflow=reclaim_overflow,
                   _catalog_table=_catalog_table)
    try:
        inserted, pages = stage_rooted_bitmap_overflow_auto(runtime, write_set, table, key, value, **options)
        return inserted, pages, 0
    except NativeCatalogError as error:
        if (error.library, error.operation, error.code) != (13, 5, 16):
            raise

    size = _invoke(runtime, 6, 11, write_set)
    count = (len(value) + OVERFLOW_CAPACITY - 1) // OVERFLOW_CAPACITY
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        if gubid_split_planning:
            new_leaf = split_rooted_bitmap_leaf_gubid_auto(runtime, private, table, key, 32, **limits)
            inserted, pages = stage_rooted_bitmap_overflow_auto(runtime, private, table, key, value, **options)
        else:
            pivot = _choose_rooted_bitmap_pivot(runtime, private, table, key, 32)
            new_leaf, *pages = plan_rooted_bitmap_pages(runtime, private, count + 1, **limits)
            split_rooted_bitmap_leaf(runtime, private, table, pivot, new_leaf, **limits)
            inserted = stage_rooted_bitmap_overflow(runtime, private, table, key, value, pages, **options)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return inserted, tuple(pages), new_leaf


def stage_rooted_bitmap_node(runtime, write_set, node_id, kind, intention, *, active=1,
                             table_count, other_pages=(), max_directory_pages, max_ranges,
                             max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                             max_value_bytes, max_records, max_total_bytes):
    """Stage a new non-constant node atomically with SQLite draft validation.

    The exclusive view and reservations must stay stable. This does not split,
    allocate, update indexes or commit. The caller chooses a new node ID.
    """
    from .spec import NodeKind

    if (type(node_id) is not int or not 1 <= node_id < 2**63 or
            type(kind) is not int or kind not in {int(item) for item in NodeKind} or
            kind in (int(NodeKind.INTEGER_CONSTANT), int(NodeKind.TEXT_CONSTANT), int(NodeKind.BYTES_CONSTANT)) or
            type(active) is not int or active not in (0, 1) or not isinstance(intention, str)):
        raise ValueError("Invalid non-constant node fields")
    return _stage_rooted_bitmap_new_node(
        runtime, write_set, node_id, kind, intention.encode("utf-8"), active=active, table=2,
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)


def stage_rooted_bitmap_integer_node(runtime, write_set, node_id, value, intention, *, active=1,
                                     table_count, other_pages=(), max_directory_pages, max_ranges,
                                     max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                                     max_value_bytes, max_records, max_total_bytes):
    """Stage a new inline integer node atomically, retaining SQLite draft validation.

    The exclusive view and reservations must stay stable. This does not split,
    allocate, update indexes or commit. The caller chooses a new node ID.
    """
    if (type(node_id) is not int or not 1 <= node_id < 2**63 or
            type(value) is not int or not -(2**63) <= value < 2**63 or
            type(active) is not int or active not in (0, 1) or not isinstance(intention, str)):
        raise ValueError("Invalid integer node fields")
    return _stage_rooted_bitmap_new_node(
        runtime, write_set, node_id, value, intention.encode("utf-8"), active=active, table=4,
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)


def stage_rooted_bitmap_constant_node(runtime, write_set, node_id, value, intention, *, active=1,
                                      table_count, other_pages=(), max_directory_pages, max_ranges,
                                      max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                                      max_value_bytes, max_records, max_total_bytes):
    """Stage a new inline text or byte node atomically with SQLite draft validation.

    Byte values require a ten-table catalog. No split, allocation, index update
    or commit is performed; the caller owns the locked stable view.
    """
    if (type(node_id) is not int or not 1 <= node_id < 2**63 or
            type(active) is not int or active not in (0, 1) or not isinstance(intention, str)):
        raise ValueError("Invalid constant node fields")
    if isinstance(value, str):
        table, data = 5, value.encode("utf-8")
    elif isinstance(value, bytes):
        table, data = 10, value
        if type(table_count) is not int or table_count != 10:
            raise ValueError("Byte nodes require a ten-table catalog")
    else:
        raise ValueError("Invalid constant node value")
    return _stage_rooted_bitmap_new_node(
        runtime, write_set, node_id, data, intention.encode("utf-8"), active=active, table=table,
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)


def _stage_rooted_bitmap_new_node(runtime, write_set, node_id, value, encoded, *, active, table,
                                  table_count, other_pages, max_directory_pages, max_ranges,
                                  max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                                  max_value_bytes, max_records, max_total_bytes):
    from .migration import MAX_INLINE

    if type(max_value_bytes) is not int or not 0 <= max_value_bytes < 2**63:
        raise ValueError("Invalid bitmap directory value byte limit")
    record_length = 0 if table == 2 else 24 if table == 4 else 16 + len(value)
    if max(32 + len(encoded), record_length) > min(MAX_INLINE, max_value_bytes):
        raise ValueError("Constant node record exceeds inline or value byte limit")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validation = dict(limits, table_count=table_count, max_value_bytes=max_value_bytes,
                      max_records=max_records, max_total_bytes=max_total_bytes)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(4096)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_catalog(runtime, private, **validation)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        _invoke(runtime, 18, 4, private, 1, directory)
        node_root = _invoke(runtime, 70, 4, directory, 2)
        source = buffer(len(encoded))
        runtime.write_buffer(source, encoded)
        node_record = buffer(32 + len(encoded))
        root, leaf, work = buffer(4096), buffer(4096), buffer(4096)
        node_envelope = buffer(64 + len(encoded))
        if table == 2:
            inserted = _invoke(runtime, 68, 14, private, node_root, node_id, value, active, source, 0, len(encoded),
                               node_record, root, leaf, work, node_envelope, table_count)
            if inserted != 1:
                raise ValueError("Node already exists or does not fit its leaf")
        else:
            constant_root = _invoke(runtime, 70, 4, directory, table)
            constant_record, constant_envelope = buffer(record_length), buffer(32 + record_length)
            if table == 4:
                _invoke(runtime, 68, 46, private, node_root, constant_root, node_id, active, source, 0, len(encoded),
                        value, table_count, node_record, constant_record, root, leaf, work, node_envelope,
                        constant_envelope)
            else:
                constant_source = buffer(len(value))
                runtime.write_buffer(constant_source, value)
                _invoke(runtime, 68, 47, private, node_root, constant_root, node_id, active, source, 0, len(encoded),
                        constant_source, 0, len(value), table, table_count, node_record, constant_record, root, leaf,
                        work, node_envelope, constant_envelope)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_catalog(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return 1


def stage_rooted_bitmap_edge(runtime, write_set, edge_id, source, target, kind, position, *,
                             table_count, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                             max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes):
    """Stage a new edge atomically in an unindexed catalog.

    All ordinary pages must belong to the rooted catalog: external reservations,
    including separately located adjacency indexes, are not supported. The
    caller owns the locked stable view. No split, allocation or commit occurs.
    """
    if (any(type(value) is not int or not -(2**63) <= value < 2**63 for value in (edge_id, position)) or
            type(source) is not int or not 0 <= source < 2**63 or
            type(target) is not int or not 1 <= target < 2**63 or
            type(kind) is not int or kind not in (1, 2)):
        raise ValueError("Invalid edge fields")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    if type(max_value_bytes) is not int or not 56 <= max_value_bytes < 2**63:
        raise ValueError("Edge record exceeds value byte limit")
    limits = dict(max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validation = dict(limits, table_count=table_count, max_value_bytes=max_value_bytes,
                      max_records=max_records, max_total_bytes=max_total_bytes)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(4096)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_catalog(runtime, private, **validation)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        _invoke(runtime, 18, 4, private, 1, directory)
        roots = tuple(_invoke(runtime, 70, 4, directory, table) for table in (3, 8, 9))
        record, root, leaf, work, envelope = (buffer(length) for length in (56, 4096, 4096, 4096, 88))
        inserted = _invoke(runtime, 68, 13, private, *roots, edge_id, source, target, kind, position,
                           record, root, leaf, work, envelope)
        if inserted != 1:
            raise ValueError("Edge already exists or does not fit its leaf")
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        validate_rooted_bitmap_catalog(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return 1


def stage_rooted_bitmap_create_batch(runtime, write_set, operations, *, table_count,
                                     max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                     max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                     max_total_bytes, max_operations):
    """Stage explicit-ID node and edge creations in an unindexed catalog.

    Nodes are staged before edges, allowing edges to refer to later nodes.
    SQLite validates the initial and final catalogs. This does not split,
    allocate or commit; external reservations are not permitted.
    """
    return _stage_rooted_bitmap_create_batch(
        runtime, write_set, operations, validator=validate_rooted_bitmap_catalog, gubid_draft=False,
        table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations)


def stage_rooted_bitmap_create_batch_gubid_draft(runtime, write_set, operations, *, table_count,
                                                 max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                                 max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                                 max_total_bytes, max_operations, auto_compact_creations=False,
                                                 max_compactions=0, allocate_overflow=False,
                                                 auto_split_creations=False, max_splits=0):
    """Experimentally stage a create batch without SQLite-backed validation.

    This unqualified draft path does not authorize publication or a database
    switch. It is unindexed and stages a private copy. Optional automatic
    creation compaction does not guarantee that new records fit. Opt-in
    splitting uses a separate bounded path, with optional overflow allocation.
    """
    if type(auto_compact_creations) is not bool:
        raise ValueError("Invalid automatic graph compaction flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(auto_split_creations) is not bool:
        raise ValueError("Invalid automatic graph splitting flag")
    if type(max_compactions) is not int or not 0 <= max_compactions < 2**63:
        raise ValueError("Invalid graph compaction limit")
    if type(max_splits) is not int or not 0 <= max_splits < 2**63:
        raise ValueError("Invalid graph split limit")
    if auto_split_creations:
        if auto_compact_creations:
            raise ValueError("Split creation cannot be combined with creation precompaction")
        return _stage_rooted_bitmap_create_batch_split_gubid(
            runtime, write_set, operations, table_count=table_count, max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_operations=max_operations, max_splits=max_splits, allocate_overflow=allocate_overflow)
    if auto_compact_creations and not allocate_overflow:
        result = stage_rooted_bitmap_create_edit_remove_gubid_draft(
            runtime, write_set, operations, [], [], table_count=table_count,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations, max_intention_bytes=0,
            max_constant_bytes=0, auto_compact_creations=True, max_compactions=max_compactions)
        return {"nodes": result["created_nodes"], "edges": result["created_edges"]}
    return _stage_rooted_bitmap_create_batch(
        runtime, write_set, operations, validator=validate_rooted_bitmap_catalog_gubid_draft, gubid_draft=True,
        table_count=table_count, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations, allocate_overflow=allocate_overflow,
        auto_compact_creations=auto_compact_creations, max_compactions=max_compactions)


def _prepare_auto_node_creations(runtime, write_set, operations, *, max_operations, _planned=None,
                                 _node_references=None, _indexed=None, **plan_limits):
    if (type(max_operations) is not int or not 0 <= max_operations < 2**63 or
            not isinstance(operations, (tuple, list)) or len(operations) > max_operations):
        raise ValueError("Invalid graph operation limit")
    normalized, explicit, aliases = [], [], {}
    automatic = 0
    for operation in operations:
        if type(operation) is not dict or operation.get("op") not in ("node", "integer", "constant", "edge"):
            raise ValueError("Invalid direct graph operation")
        entry = dict(operation)
        if entry["op"] != "edge":
            has_alias = "as" in entry
            alias = entry.pop("as", None)
            if has_alias:
                if type(alias) is not str or not alias or alias in aliases:
                    raise ValueError("Node aliases must be unique nonempty strings")
                aliases[alias] = None
            if "id" in entry:
                explicit.append(entry["id"])
            elif alias is None:
                raise ValueError("An automatically allocated node requires an alias")
            else:
                automatic += 1
            normalized.append((entry, alias))
        else:
            normalized.append((entry, None))
    if _planned is None:
        planner = plan_rooted_bitmap_node_ids_gubid if _indexed is None else _plan_rooted_bitmap_node_ids
        _planned = planner(runtime, write_set, explicit, automatic, max_operations=max_operations,
                           **({} if _indexed is None else {"_indexed": _indexed}), **plan_limits)
    planned = iter(_planned)
    for entry, alias in normalized:
        if entry["op"] != "edge":
            if "id" not in entry:
                entry["id"] = next(planned)
            if alias is not None:
                aliases[alias] = entry["id"]
    references = [(entry, name) for entry, _ in normalized if entry["op"] == "edge"
                  for name in ("source", "target") if isinstance(entry.get(name), str)]
    if _node_references is None:
        _resolve_graph_alias_references(runtime, references, aliases, "node")
    else:
        _node_references.extend(references)
    return [entry for entry, _ in normalized], aliases


def stage_rooted_bitmap_auto_node_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, auto_compact_creations=False, max_compactions=0, allocate_overflow=False,
        auto_split_creations=False, max_splits=0):
    """Stage an unindexed creation draft with planned node IDs and aliases.

    Node, integer and constant creations may omit ``id`` when they have a
    unique ``as`` alias. Edges require explicit IDs and may reference node
    aliases. The caller holds the exclusive view stable; this does not publish.
    Discard the original after an unexpected final-copy failure.
    """
    normalized, aliases = _prepare_auto_node_creations(
        runtime, write_set, operations, max_operations=max_operations, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    result = stage_rooted_bitmap_create_batch_gubid_draft(
        runtime, write_set, normalized, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations,
        auto_compact_creations=auto_compact_creations, max_compactions=max_compactions,
        allocate_overflow=allocate_overflow, auto_split_creations=auto_split_creations, max_splits=max_splits)
    return {**result, "aliases": aliases}


def _prepare_auto_edge_creations(runtime, write_set, operations, *, max_operations, _planned=None, **plan_limits):
    if (type(max_operations) is not int or not 0 <= max_operations < 2**63 or
            not isinstance(operations, (tuple, list)) or len(operations) > max_operations):
        raise ValueError("Invalid graph operation limit")
    normalized = []
    explicit = []
    automatic = 0
    for operation in operations:
        if type(operation) is not dict or operation.get("op") not in ("node", "integer", "constant", "edge"):
            raise ValueError("Invalid direct graph operation")
        entry = dict(operation)
        if entry["op"] == "edge":
            if "id" in entry:
                explicit.append(entry["id"])
            else:
                automatic += 1
        normalized.append(entry)
    planned = iter(_planned if _planned is not None else plan_rooted_bitmap_edge_ids_gubid(
        runtime, write_set, explicit, automatic, max_operations=max_operations, **plan_limits))
    edge_ids = []
    for entry in normalized:
        if entry["op"] == "edge":
            if "id" not in entry:
                entry["id"] = next(planned)
            edge_ids.append(entry["id"])
    return normalized, edge_ids


def _graph_creation_identity_requests(operations, max_operations):
    if (type(max_operations) is not int or not 0 <= max_operations < 2**63 or
            not isinstance(operations, (tuple, list)) or len(operations) > max_operations):
        raise ValueError("Invalid graph operation limit")
    explicit_nodes, explicit_edges = [], []
    auto_nodes = auto_edges = 0
    for operation in operations:
        if type(operation) is not dict or operation.get("op") not in ("node", "integer", "constant", "edge"):
            raise ValueError("Invalid direct graph operation")
        if operation["op"] == "edge":
            if "id" in operation:
                explicit_edges.append(operation["id"])
            else:
                auto_edges += 1
        elif "id" in operation:
            explicit_nodes.append(operation["id"])
        else:
            auto_nodes += 1
    return explicit_nodes, explicit_edges, auto_nodes, auto_edges


def _prepare_auto_graph_creations(runtime, write_set, operations, *, max_operations, _node_references=None,
                                  _indexed=None, _planned=None, **plan_limits):
    explicit_nodes, explicit_edges, auto_nodes, auto_edges = _graph_creation_identity_requests(
        operations, max_operations)
    if _planned is not None:
        plan = _planned
    elif _indexed is None:
        plan = plan_rooted_bitmap_graph_ids_gubid(
            runtime, write_set, explicit_nodes, explicit_edges, auto_nodes, auto_edges,
            max_operations=max_operations, **plan_limits)
    else:
        plan = _plan_rooted_bitmap_graph_ids(
            runtime, write_set, explicit_nodes, explicit_edges, auto_nodes, auto_edges,
            max_operations=max_operations, _indexed=_indexed, **plan_limits)
    normalized, edge_ids = _prepare_auto_edge_creations(
        runtime, write_set, operations, max_operations=max_operations, _planned=plan["edges"])
    normalized, aliases = _prepare_auto_node_creations(
        runtime, write_set, normalized, max_operations=max_operations, _planned=plan["nodes"],
        _node_references=_node_references)
    return normalized, aliases, edge_ids


def stage_rooted_bitmap_auto_identity_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, auto_compact_creations=False, max_compactions=0, allocate_overflow=False,
        auto_split_creations=False, max_splits=0):
    """Stage an unindexed creation draft with planned node and edge IDs.

    Automatically allocated nodes need unique aliases; edge IDs may be omitted.
    Explicit edge IDs are skipped during planning. This does not publish; the
    caller holds the exclusive view stable and discards the original after an
    unexpected final-copy failure. Exhaustion fails without random fallback.
    """
    normalized, aliases, edge_ids = _prepare_auto_graph_creations(
        runtime, write_set, operations, max_operations=max_operations, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes)
    result = stage_rooted_bitmap_create_batch_gubid_draft(
        runtime, write_set, normalized, table_count=table_count, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_operations=max_operations, auto_compact_creations=auto_compact_creations,
        max_compactions=max_compactions, allocate_overflow=allocate_overflow,
        auto_split_creations=auto_split_creations, max_splits=max_splits)
    return {**result, "aliases": aliases, "edge_ids": edge_ids}


def _validate_auto_graph_phase_operation_limit(creations, updates, removals, bindings, max_operations):
    if (type(max_operations) is not int or not 0 <= max_operations < 2**63 or
            not isinstance(creations, (tuple, list)) or len(creations) > max_operations):
        raise ValueError("Invalid graph operation limit")
    if any(not isinstance(phase, (tuple, list)) or len(phase) > max_operations for phase in (updates, removals)):
        raise ValueError("Invalid graph phase operations")
    if bindings is not None and (not isinstance(bindings, (tuple, list)) or len(bindings) > max_operations):
        raise ValueError("Invalid graph binding insertions")
    if len(creations) + len(updates) + len(removals) + (len(bindings) if bindings is not None else 0) > max_operations:
        raise ValueError("Graph operation limit exceeded")


def _prepare_auto_phase_creations(runtime, write_set, operations, *, max_operations, _node_references=None,
                                  _indexed=None, _planned=None, **plan_limits):
    if (type(max_operations) is not int or not 0 <= max_operations < 2**63 or
            not isinstance(operations, (tuple, list)) or len(operations) > max_operations):
        raise ValueError("Invalid graph operation limit")
    normalized, edge_names = [], []
    seen = set()
    for operation in operations:
        if type(operation) is not dict:
            raise ValueError("Invalid direct graph operation")
        entry = dict(operation)
        if entry.get("op") == "edge":
            has_alias = "as" in entry
            alias = entry.pop("as", None)
            if has_alias:
                if type(alias) is not str or not alias or alias in seen:
                    raise ValueError("Edge aliases must be unique nonempty strings")
                seen.add(alias)
            edge_names.append(alias)
        normalized.append(entry)
    creations, aliases, edge_ids = _prepare_auto_graph_creations(
        runtime, write_set, normalized, max_operations=max_operations, _node_references=_node_references,
        _indexed=_indexed, _planned=_planned, **plan_limits)
    edge_aliases = {name: edge_id for name, edge_id in zip(edge_names, edge_ids) if name is not None}
    return creations, aliases, edge_ids, edge_aliases


def _resolve_graph_alias_namespaces(runtime, groups):
    from .migration import _number, _signed

    prepared = []
    for references, aliases, namespace in groups:
        if not references:
            continue
        tokens = {}
        for entry, field in references:
            name = entry[field]
            if name not in aliases:
                raise ValueError(f"Unknown {namespace} alias {entry[field]!r}")
            if name not in tokens:
                tokens[name] = len(tokens) + 1
        count = len(tokens) + len(references)
        if (count >= 2**63 or len(tokens) > (2**63 - 1) // 24 or
                len(references) > (2**63 - 1) // 16):
            raise ValueError("Graph alias limit exceeded")
        bindings = bytearray()
        for name, token in tokens.items():
            sign, magnitude = _signed(aliases[name])
            bindings.extend(_number(token) + _number(sign) + magnitude)
        requests = b"".join(_number(tokens[entry[field]]) for entry, field in references)
        prepared.append((references, bytes(bindings), requests, count))
    if not prepared:
        return
    limit = sum(item[3] for item in prepared)
    if len(prepared) > 2 or limit >= 2**63:
        raise ValueError("Graph alias limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        handles = []
        for references, bindings, requests, _ in prepared:
            binding_buffer, request_buffer, output = buffer(len(bindings)), buffer(len(requests)), buffer(16 * len(references))
            runtime.write_buffer(binding_buffer, bindings)
            runtime.write_buffer(request_buffer, requests)
            handles.append((binding_buffer, request_buffer, output))
        if len(handles) == 1:
            binding_buffer, request_buffer, output = handles[0]
            result = _invoke(runtime, 78, 3, binding_buffer, request_buffer, limit, output)
        else:
            result = _invoke(runtime, 78, 4, *handles[0], *handles[1], limit)
        if result != sum(len(item[0]) for item in prepared):
            raise ValueError("Graph alias resolution changed during collection")
        resolved = []
        for (references, _, _, _), (_, _, output) in zip(prepared, handles):
            data = runtime.read_buffer(output, 16 * len(references))
            values = []
            for offset in range(0, len(data), 16):
                sign = int.from_bytes(data[offset:offset + 8], "little")
                magnitude = int.from_bytes(data[offset + 8:offset + 16], "little")
                if sign not in (0, 1) or magnitude >= 2**63:
                    raise ValueError("Invalid graph alias resolution output")
                values.append(-magnitude - 1 if sign else magnitude)
            resolved.append(values)
    for (references, _, _, _), values in zip(prepared, resolved):
        for (entry, field), value in zip(references, values):
            entry[field] = value


def _resolve_graph_alias_references(runtime, references, aliases, namespace):
    _resolve_graph_alias_namespaces(runtime, ((references, aliases, namespace),))


def _collect_auto_graph_phase_aliases(operations, aliases, edge_aliases, node_references, edge_references, *,
                                      removals, max_operations):
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Invalid graph phase operations")
    normalized = []
    for operation in operations:
        if type(operation) is not dict:
            raise ValueError("Invalid graph phase operation")
        entry = dict(operation)
        name = entry.get("op")
        fields = (("node",) if name in (
            ("remove_node", "remove_export", "remove_import") if removals
            else ("intention", "activation", "constant", "entry"))
                  else ("source", "target") if not removals and name == "update_edge" else ())
        for field in fields:
            if isinstance(entry.get(field), str):
                if entry[field] not in aliases:
                    raise ValueError(f"Unknown node alias {entry[field]!r}")
                node_references.append((entry, field))
        if name == ("remove_edge" if removals else "update_edge") and isinstance(entry.get("id"), str):
            if entry["id"] not in edge_aliases:
                raise ValueError(f"Unknown edge alias {entry['id']!r}")
            edge_references.append((entry, "id"))
        normalized.append(entry)
    return normalized


def _collect_auto_graph_binding_aliases(bindings, aliases, references, *, max_operations):
    if bindings is None:
        return None
    if not isinstance(bindings, (tuple, list)) or len(bindings) > max_operations:
        raise ValueError("Invalid graph binding insertions")
    normalized = []
    for binding in bindings:
        if type(binding) is dict:
            entry = dict(binding)
            if entry.get("op") in ("export", "import") and isinstance(entry.get("node"), str):
                if entry["node"] not in aliases:
                    raise ValueError(f"Unknown node alias {entry['node']!r}")
                references.append((entry, "node"))
            normalized.append(entry)
        else:
            normalized.append(binding)
    return normalized


def _resolve_auto_graph_aliases(runtime, updates, removals, bindings, aliases, edge_aliases, *, max_operations,
                                _creation_references=()):
    node_references, edge_references = list(_creation_references), []
    resolved_updates = _collect_auto_graph_phase_aliases(
        updates, aliases, edge_aliases, node_references, edge_references, removals=False, max_operations=max_operations)
    resolved_removals = _collect_auto_graph_phase_aliases(
        removals, aliases, edge_aliases, node_references, edge_references, removals=True, max_operations=max_operations)
    resolved_bindings = _collect_auto_graph_binding_aliases(bindings, aliases, node_references,
                                                             max_operations=max_operations)
    _resolve_graph_alias_namespaces(runtime, ((node_references, aliases, "node"),
                                               (edge_references, edge_aliases, "edge")))
    return resolved_updates, resolved_removals, resolved_bindings


def stage_rooted_bitmap_auto_identity_phases_gubid_draft(
        runtime, write_set, creations, updates, removals, *, table_count, max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes,
        allocate_creation_overflow=False, allocate_overflow=False, reclaim_overflow=False,
        reclaim_removed_overflow=False, auto_split_creations=False, max_creation_splits=0,
        auto_split_node_updates=False, max_node_splits=0, auto_split_constant_updates=False, max_constant_splits=0,
        binding_inserts=None, max_binding_splits=0):
    """Stage automatic-identity creations, updates and removals on a private draft.

    Node aliases can be used in creation endpoints and later node references;
    creation edges may have separate aliases for later updates or removals.
    Logical binding insertions can use node aliases and run after graph phases.
    Each phase must be valid; bindings require all three split modes.
    Keep the exclusive view stable; this does not publish. Discard the original
    after an unexpected final-copy failure. Edge exhaustion fails closed.
    """
    _validate_auto_graph_phase_operation_limit(creations, updates, removals, binding_inserts, max_operations)
    creation_references = []
    normalized, aliases, edge_ids, edge_aliases = _prepare_auto_phase_creations(
        runtime, write_set, creations, max_operations=max_operations, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, _node_references=creation_references)
    resolved_updates, resolved_removals, resolved_bindings = _resolve_auto_graph_aliases(
        runtime, updates, removals, binding_inserts, aliases, edge_aliases, max_operations=max_operations,
        _creation_references=creation_references)
    result = stage_rooted_bitmap_create_edit_remove_gubid_draft(
        runtime, write_set, normalized, resolved_updates, resolved_removals, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_operations=max_operations, max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
        allocate_creation_overflow=allocate_creation_overflow, allocate_overflow=allocate_overflow,
        reclaim_overflow=reclaim_overflow, reclaim_removed_overflow=reclaim_removed_overflow,
        auto_split_creations=auto_split_creations, max_creation_splits=max_creation_splits,
        auto_split_node_updates=auto_split_node_updates, max_node_splits=max_node_splits,
        auto_split_constant_updates=auto_split_constant_updates, max_constant_splits=max_constant_splits,
        binding_inserts=resolved_bindings, max_binding_splits=max_binding_splits)
    return {**result, "aliases": aliases, "edge_ids": edge_ids, "edge_aliases": edge_aliases}


def _pack_graph_physical_split_creations(operations, *, table_count, max_value_bytes, max_records,
                                         max_total_bytes, max_operations, allocate_overflow, _logical_edges=False,
                                         _logical_nodes=False):
    from .migration import _number, encode_catalog_row
    from .spec import NodeKind

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Invalid catalog table count")
    if any(type(number) is not int or not 0 <= number < 2**63
           for number in (max_value_bytes, max_records, max_total_bytes)):
        raise ValueError("Invalid graph creation limits")
    logical_nodes, logical_edges, nodes, edges, physical_nodes = _pack_graph_creations(
        operations, max_operations, max_value_bytes, table_count, allocate_overflow=allocate_overflow,
        max_total_bytes=max_total_bytes)
    if physical_nodes + edges > max_records:
        raise ValueError("Graph creation record limit exceeded")
    if _logical_nodes and not _logical_edges:
        raise ValueError("Logical node encoding requires logical edge encoding")
    if _logical_nodes:
        for operation in operations:
            category = operation["op"]
            if category == "edge":
                if operation["kind"] not in (1, 2) or (operation["source"] == 0 and operation["kind"] != 1):
                    raise ValueError("Invalid edge kind")
                continue
            if operation.get("active", 1) not in (0, 1):
                raise ValueError("Invalid node activation")
        return logical_nodes, logical_edges, nodes, edges, physical_nodes, (nodes, physical_nodes)
    records = []
    for operation in operations:
        category = operation["op"]
        if category == "edge":
            continue
        kind = (operation["kind"] if category == "node" else NodeKind.INTEGER_CONSTANT if category == "integer"
                else NodeKind.TEXT_CONSTANT if isinstance(operation["value"], str) else NodeKind.BYTES_CONSTANT)
        node_id = operation["id"]
        node_record = encode_catalog_row("raw_nodes", {
            "id": node_id, "kind": int(kind), "intention": operation["intention"],
            "activated": operation.get("active", 1)}, table_count=table_count)
        records.append(node_record)
        if category != "node":
            table = ("integer_constants" if category == "integer" else
                     "text_constants" if isinstance(operation["value"], str) else "bytes_constants")
            constant = encode_catalog_row(table, {"node_id": node_id, "value": operation["value"]},
                                          table_count=table_count)
            records.append(constant)
    for operation in operations:
        if operation["op"] == "edge":
            if _logical_edges:
                if operation["kind"] not in (1, 2) or (operation["source"] == 0 and operation["kind"] != 1):
                    raise ValueError("Invalid edge kind")
            else:
                records.append(encode_catalog_row("edges", {
                    "id": operation["id"], "source_id": operation["source"], "target_id": operation["target"],
                    "kind": operation["kind"], "position": operation["position"]}, table_count=table_count))
    if len(records) != physical_nodes + (0 if _logical_edges else edges):
        raise ValueError("Graph creation count changed during encoding")
    packed = bytearray()
    for table, key, record in records:
        if len(packed) > (2**63 - 1) - 24 - len(record):
            raise ValueError("Graph creation stream exceeds limit")
        packed.extend(_number(table) + _number(key) + _number(len(record)) + record)
    if _logical_edges:
        if edges > ((2**63 - 1) - len(packed)) // 80:
            raise ValueError("Graph creation stream exceeds limit")
        return packed, logical_edges, nodes, edges, physical_nodes
    return packed, nodes, edges, physical_nodes


def _logical_graph_creation_buffers(runtime, buffer, nodes, edges, node_encoding, max_total_bytes):
    logical_nodes, logical_edges, sizes = buffer(len(nodes)), buffer(len(edges)), buffer(32)
    runtime.write_buffer(logical_nodes, bytes(nodes))
    runtime.write_buffer(logical_edges, bytes(edges))
    node_count, physical_count = node_encoding
    edge_count = len(edges) // 56
    total = _invoke(runtime, 79, 58, logical_nodes, logical_edges, sizes, node_count,
                    physical_count + edge_count, max_total_bytes)
    data = runtime.read_buffer(sizes, 32)
    node_size, node_bytes, actual_nodes, actual_physical = (
        int.from_bytes(data[index:index + 8], "little") for index in range(0, 32, 8))
    if ((actual_nodes, actual_physical) != (node_count, physical_count) or
            node_size != node_bytes + physical_count * 24 or total != node_size + edge_count * 80):
        raise ValueError("Graph creation sizing changed")
    return logical_nodes, logical_edges, total, node_bytes


def _graph_split_creation_buffer(runtime, buffer, nodes, edges, node_encoding=None, *,
                                 max_value_bytes=None, table_count=None, max_total_bytes=None):
    edge_count = len(edges) // 56
    if node_encoding is not None:
        logical_nodes, logical_edges, total, node_bytes = _logical_graph_creation_buffers(
            runtime, buffer, nodes, edges, node_encoding, max_total_bytes)
        source = buffer(total)
        node_count, _ = node_encoding
        if _invoke(runtime, 79, 55, logical_nodes, logical_edges, source, node_count,
                   node_bytes, max_value_bytes, table_count, edge_count, len(edges)) != total:
            raise ValueError("Graph creation encoding length changed")
        return source
    node_size = len(nodes)
    source = buffer(node_size + edge_count * 80)
    runtime.write_buffer(source, bytes(nodes))
    if edge_count:
        logical, physical = buffer(len(edges)), buffer(edge_count * 80)
        runtime.write_buffer(logical, bytes(edges))
        if _invoke(runtime, 79, 50, logical, physical, edge_count, edge_count * 56) != edge_count * 80:
            raise ValueError("Graph edge encoding length changed")
        _invoke(runtime, 6, 15, physical, 0, source, node_size, edge_count * 80)
    return source


def _stage_rooted_bitmap_create_batch_split_gubid(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, max_splits, allocate_overflow):
    packed, logical_edges, nodes, edges, physical_nodes, node_encoding = _pack_graph_physical_split_creations(
        operations, table_count=table_count, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations, allocate_overflow=allocate_overflow,
        _logical_edges=True, _logical_nodes=True)
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid graph creation limits")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                      max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(4096)
        node_fields, edge_fields = buffer(len(packed)), buffer(len(logical_edges))
        runtime.write_buffer(node_fields, bytes(packed))
        runtime.write_buffer(edge_fields, bytes(logical_edges))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory), max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
        root, leaf, left, right, bitmap, target, work = (buffer(4096) for _ in range(7))
        indexes, images, planned = buffer(16), buffer(8192), buffer(8)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        node_count, _ = node_encoding
        count = _invoke(runtime, 79, 59,
                        private, directory, table_count, node_fields, sequence, descriptor, ids, verify,
                        root, leaf, left, right, bitmap, target, indexes, images, planned, max_staged_pages,
                        work, physical_nodes + edges, max_total_bytes, max_splits,
                        max_owned_pages if allocate_overflow else 0, edge_fields, node_count, max_value_bytes)
        if count != physical_nodes + edges:
            raise ValueError("Graph creation count changed during staging")
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"nodes": nodes, "edges": edges}


def _pack_graph_creations(operations, max_operations, max_value_bytes, table_count, *, allocate_overflow=False,
                          max_total_bytes=None):
    from .migration import MAX_INLINE, _number, _signed
    from .spec import NodeKind

    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if max_total_bytes is not None and (type(max_total_bytes) is not int or not 0 <= max_total_bytes < 2**63):
        raise ValueError("Invalid graph creation byte limit")
    shapes = {
        "node": ({"op", "id", "kind", "intention"}, {"active"}),
        "integer": ({"op", "id", "value", "intention"}, {"active"}),
        "constant": ({"op", "id", "value", "intention"}, {"active"}),
        "edge": ({"op", "id", "source", "target", "kind", "position"}, set()),
    }
    for operation in operations:
        if type(operation) is not dict or type(operation.get("op")) is not str:
            raise ValueError("Invalid direct graph operation")
        shape = shapes.get(operation["op"])
        if shape is None or not shape[0] <= operation.keys() or operation.keys() - shape[0] - shape[1]:
            raise ValueError("Invalid direct graph operation")
    nodes = physical_nodes = creation_bytes = 0
    packed_nodes = bytearray()
    for operation in operations:
        category = operation["op"]
        if category != "edge":
            if not isinstance(operation["intention"], str):
                raise ValueError("Invalid node intention")
            intention = operation["intention"].encode("utf-8")
            if len(intention) + 32 > (max_value_bytes if allocate_overflow else min(MAX_INLINE, max_value_bytes)):
                raise ValueError("Graph node record exceeds inline or value byte limit")
            node_id = _number(operation["id"], positive=True)
            active = _number(operation.get("active", 1))
            if category == "node":
                kind = operation["kind"]
                if (type(kind) is not int or kind not in {int(item) for item in NodeKind} or
                        kind in (int(NodeKind.INTEGER_CONSTANT), int(NodeKind.TEXT_CONSTANT),
                                 int(NodeKind.BYTES_CONSTANT))):
                    raise ValueError("Invalid non-constant node fields")
                tag = 0
                payload = node_id + _number(kind) + active + _number(len(intention)) + intention
            elif category == "integer":
                tag = 1
                sign, magnitude = _signed(operation["value"])
                if max_value_bytes < 24:
                    raise ValueError("Graph integer record exceeds value byte limit")
                payload = (node_id + active + _number(sign) + magnitude +
                           _number(len(intention)) + intention)
            elif isinstance(operation["value"], str):
                tag = 2
                value, table = operation["value"].encode("utf-8"), 5
            elif isinstance(operation["value"], bytes) and table_count == 10:
                tag = 2
                value, table = operation["value"], 10
            else:
                raise ValueError("Invalid constant node value")
            if tag == 2:
                if len(value) + 16 > (max_value_bytes if allocate_overflow else min(MAX_INLINE, max_value_bytes)):
                    raise ValueError("Graph constant record exceeds inline or value byte limit")
                payload = (node_id + active + _number(table) + _number(len(intention)) +
                           _number(len(value)) + intention + value)
            if max_total_bytes is not None:
                creation_bytes += 32 + len(intention) + (0 if tag == 0 else 24 if tag == 1 else 16 + len(value))
                if creation_bytes > max_total_bytes:
                    raise ValueError("Graph creation byte limit exceeded")
            if len(packed_nodes) > (2**63 - 1) - 16 - len(payload):
                raise ValueError("Graph node field stream exceeds limit")
            packed_nodes.extend(_number(tag) + _number(len(payload)) + payload)
            physical_nodes += 1 if tag == 0 else 2
            nodes += 1
    edge_operations = [operation for operation in operations if operation["op"] == "edge"]
    edges = len(edge_operations)
    packed_edges = bytearray()
    if edges:
        if max_value_bytes < 56 or edges > (2**63 - 1) // 56:
            raise ValueError("Graph edge record limit exceeded")
        if max_total_bytes is not None and edges > (max_total_bytes - creation_bytes) // 56:
            raise ValueError("Graph creation byte limit exceeded")
        for operation in edge_operations:
            edge_sign, edge_magnitude = _signed(operation["id"])
            position_sign, position_magnitude = _signed(operation["position"])
            packed_edges.extend(_number(edge_sign) + edge_magnitude + _number(operation["source"]) +
                                _number(operation["target"], positive=True) + _number(operation["kind"]) +
                                _number(position_sign) + position_magnitude)
    return packed_nodes, packed_edges, nodes, edges, physical_nodes


def _pack_ordered_graph_creations(operations, max_operations, max_value_bytes, table_count, *, allocate_overflow=False):
    from .migration import _number

    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    packed = bytearray()
    nodes = edges = 0
    for operation in operations:
        node_fields, edge_fields, node_count, edge_count, _ = _pack_graph_creations(
            [operation], 1, max_value_bytes, table_count, allocate_overflow=allocate_overflow)
        family, entry = (0, node_fields) if node_count else (1, edge_fields)
        if len(packed) > (2**63 - 1) - 16 - len(entry):
            raise ValueError("Graph creation stream exceeds limit")
        packed.extend(_number(family) + _number(len(entry)) + entry)
        nodes += node_count
        edges += edge_count
    return packed, nodes, edges


def _stage_rooted_bitmap_create_batch(runtime, write_set, operations, *, validator, gubid_draft, table_count,
                                      max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                      max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                      max_total_bytes, max_operations, allocate_overflow=False,
                                      auto_compact_creations=False, max_compactions=0):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if allocate_overflow and (type(max_value_bytes) is not int or not 0 <= max_value_bytes < 2**63):
        raise ValueError("Invalid graph record byte limit")
    packed_nodes, packed_edges, nodes, edges, physical_nodes = _pack_graph_creations(
        operations, max_operations, max_value_bytes, table_count, allocate_overflow=allocate_overflow,
        max_total_bytes=max_total_bytes if allocate_overflow else None)
    if auto_compact_creations:
        ordered, _, _ = _pack_ordered_graph_creations(
            operations, max_operations, max_value_bytes, table_count, allocate_overflow=allocate_overflow)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                      max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private = buffer(size)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        if gubid_draft:
            _rooted_catalog_tables(runtime, private, other_pages=(), **validation)
            if auto_compact_creations:
                _validate_rooted_catalog_gubid(runtime, private, table_count=table_count, max_records=max_records,
                                               max_value_bytes=max_value_bytes, max_total_bytes=max_total_bytes)
        else:
            validator(runtime, private, **validation)
        if _invoke(runtime, 18, 3, private) > max_staged_pages:
            raise ValueError("Bitmap directory staged-page limit exceeded")
        if nodes or edges:
            directory, node_source, edge_source = buffer(4096), buffer(len(packed_nodes)), buffer(len(packed_edges))
            runtime.write_buffer(node_source, bytes(packed_nodes))
            runtime.write_buffer(edge_source, bytes(packed_edges))
            _invoke(runtime, 18, 4, private, 1, directory)
            if gubid_draft:
                if auto_compact_creations:
                    compact_source = buffer(len(ordered))
                    runtime.write_buffer(compact_source, bytes(ordered))
                    inspected = _invoke(runtime, 68, 251, private, directory, table_count, compact_source,
                                        buffer(0), buffer(0), max_operations, max_value_bytes, max_staged_pages,
                                        0, 0, 0, buffer(16), buffer(16), 0, 0, max_compactions)
                    if inspected != len(operations):
                        raise ValueError("Graph creation count changed during compaction")
                if allocate_overflow:
                    head = _invoke(runtime, 70, 8, directory)
                    descriptors, _ = read_bitmap_directory(
                        runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
                    sequence = buffer(len(descriptors))
                    runtime.write_buffer(sequence, descriptors)
                    operation, extra = 250, (sequence, max_owned_pages)
                else:
                    operation, extra = 64, ()
                count = _invoke(runtime, 68, operation, private, directory, table_count, node_source, edge_source,
                                nodes, edges, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                                ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), buffer(16), *extra)
            else:
                record, root, leaf, work, envelope = (buffer(length) for length in (56, 4096, 4096, 4096, 88))
                count = _invoke(runtime, 68, 63, private, directory, table_count, node_source, edge_source,
                                nodes, edges, max_value_bytes, max_staged_pages, root, leaf, work, record, envelope)
            if count != physical_nodes + edges:
                raise ValueError("Graph record count changed during staging")
            if gubid_draft:
                _rooted_catalog_tables(runtime, private, other_pages=(), **validation)
            else:
                validator(runtime, private, **validation)
        elif gubid_draft:
            validator(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"nodes": nodes, "edges": edges}


def stage_rooted_bitmap_catalog_edits(runtime, write_set, edits, *, table_count, profile="draft",
                                      other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                      max_owned_pages, max_write_set_bytes, max_staged_pages,
                                      max_value_bytes, max_records, max_total_bytes, max_edits, max_edit_bytes):
    """Atomically stage ordered catalog puts and deletes on a private copy.

    Edits are ('put', table, key, record bytes) or ('delete', table, key).
    Both the original and final views must pass the selected catalog profile.
    """
    return _stage_rooted_bitmap_catalog_edits(
        runtime, write_set, edits, validator=validate_rooted_bitmap_catalog, validator_options={"profile": profile},
        table_count=table_count, other_pages=other_pages, max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_edits=max_edits, max_edit_bytes=max_edit_bytes)


def stage_rooted_bitmap_catalog_edits_gubid_draft(runtime, write_set, edits, *, table_count,
                                                   max_directory_pages, max_ranges, max_file_pages,
                                                   max_owned_pages, max_write_set_bytes, max_staged_pages,
                                                   max_value_bytes, max_records, max_total_bytes,
                                                   max_edits, max_edit_bytes):
    """Experimentally stage unindexed draft catalog edits without SQLite.

    Python coordinates edits and ownership checks. This unqualified path does
    not validate executable semantics or authorize publication or a switch.
    """
    return _stage_rooted_bitmap_catalog_edits(
        runtime, write_set, edits, validator=validate_rooted_bitmap_catalog_gubid_draft, validator_options={},
        table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
        max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_edits=max_edits, max_edit_bytes=max_edit_bytes)


def stage_rooted_bitmap_inline_catalog_edits_gubid_draft(
        runtime, write_set, edits, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_edits, max_edit_bytes, reclaim_overflow=False):
    """Experimentally stage inline physical edits with composed GUBID draft checks.

    Opt-in reclamation permits deleting, but not replacing, overflow-backed
    values. The unindexed private-copy path cannot split, allocate or publish.
    Python packs fields and coordinates ownership.
    """
    from .migration import LEAF_HEADER, MAX_INLINE, PAGE_SIZE, ROUTING_CAPACITY, _number

    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    for number, name in ((max_edits, "edit limit"), (max_edit_bytes, "edit byte limit"),
                         (max_staged_pages, "staged-page limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if not isinstance(edits, (list, tuple)) or len(edits) > max_edits:
        raise ValueError("Bitmap directory edit limit exceeded")
    packed, total = bytearray(), 0
    for edit in edits:
        if not isinstance(edit, (list, tuple)) or not edit:
            raise ValueError("Invalid bitmap directory catalog edit")
        if edit[0] == "put" and len(edit) == 4 and isinstance(edit[3], bytes):
            _, table, key, data = edit
            category = 1
            total += len(data)
            if total > max_edit_bytes or len(data) > MAX_INLINE:
                raise ValueError("Bitmap directory inline edit byte limit exceeded")
        elif edit[0] == "delete" and len(edit) == 3:
            _, table, key = edit
            category, data = 0, b""
        else:
            raise ValueError("Invalid bitmap directory catalog edit")
        if len(packed) > (2**63 - 1) - 32 - len(data):
            raise ValueError("Bitmap directory edit stream exceeds limit")
        packed.extend(_number(category) + _number(table, positive=True) + _number(key, positive=True) +
                      _number(len(data)) + data)
    if len(edits) > (2**63 - 1) // 8:
        raise ValueError("Bitmap directory edit result limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, results, totals = (
            buffer(length) for length in (size, 4096, len(packed), len(edits) * 8, 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        if reclaim_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            extra = (sequence, max_owned_pages)
        else:
            extra = ()
        count = _invoke(runtime, 68, 208 if reclaim_overflow else 66, private, directory, table_count, source, max_edits,
                        max_value_bytes, max_staged_pages, results, max_records, max_total_bytes,
                        ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, *extra)
        if count != len(edits):
            raise ValueError("Bitmap directory edit count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        data = runtime.read_buffer(results, len(edits) * 8)
        outcome = [int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, len(data), 8)]
        if len(outcome) != len(edits) or any(result not in (0, 1) for result in outcome):
            raise ValueError("Invalid bitmap directory edit results")
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return outcome


def _pack_rooted_bitmap_binding_inserts(bindings, *, max_value_bytes, max_edits, max_edit_bytes):
    from .migration import MAX_INLINE, _number, encode_catalog_row
    from .spec import RESERVED_NODE_ID_MAX

    if not isinstance(bindings, (list, tuple)) or len(bindings) > max_edits:
        raise ValueError("Bitmap directory binding count exceeds limit")
    packed, total, standard_catalog = bytearray(), 0, None
    for binding in bindings:
        if type(binding) is dict:
            if binding.get("op") == "export" and set(binding) == {"op", "node", "external_id"}:
                table, key, value = encode_catalog_row(
                    "public_functions", {"node_id": binding["node"], "external_id": binding["external_id"]})
                _number(binding["external_id"], positive=True)
            elif (binding.get("op") == "import" and
                  set(binding) in ({"op", "node", "library_id", "external_id"},
                                   {"op", "node", "library_id", "external_id", "standard"})):
                standard = binding.get("standard", False)
                if type(standard) is not bool:
                    raise ValueError("Invalid standard binding flag")
                if type(binding["node"]) is not int or binding["node"] <= RESERVED_NODE_ID_MAX:
                    raise ValueError("Local binding node ID is in the reserved range")
                version = None
                if standard:
                    from .stdlib import catalog

                    if standard_catalog is None:
                        standard_catalog = catalog()
                    if not any(function["external_id"] == binding["external_id"]
                               for library in standard_catalog["libraries"]
                               if library["library_id"] == binding["library_id"]
                               for function in library["functions"]):
                        raise ValueError("Unknown standard library function")
                    version = standard_catalog["bundle_version"]
                table, key, value = encode_catalog_row(
                    "library_imports", {"local_node_id": binding["node"], "library_id": binding["library_id"],
                                        "external_id": binding["external_id"], "source": int(standard),
                                        "bundle_version": version})
            else:
                raise ValueError("Invalid logical binding insertion")
        else:
            if not isinstance(binding, (tuple, list)) or len(binding) != 3:
                raise ValueError("Invalid bitmap directory binding")
            table, key, value = binding
        if type(table) is not int or table not in (6, 7):
            raise ValueError("Invalid bitmap directory binding table")
        encoded_key = _number(key, positive=True)
        if not isinstance(value, bytes) or len(value) > min(MAX_INLINE, max_value_bytes):
            raise ValueError("Bitmap directory inline value exceeds limit")
        total += len(value)
        if total > max_edit_bytes or len(packed) > (2**63 - 1) - 24 - len(value):
            raise ValueError("Bitmap directory binding bytes exceed limit")
        packed.extend(_number(table) + encoded_key + _number(len(value)) + value)
    return packed


def _prepare_rooted_bitmap_binding_inserts(bindings, *, max_value_bytes, max_edits, max_edit_bytes):
    from .migration import MAX_INLINE, _number
    from .spec import RESERVED_NODE_ID_MAX

    if not isinstance(bindings, (list, tuple)) or len(bindings) > max_edits:
        raise ValueError("Bitmap directory binding count exceeds limit")
    logical_items = [binding for binding in bindings if type(binding) is dict]
    if logical_items and len(logical_items) != len(bindings):
        physical_items = [binding for binding in bindings if type(binding) is not dict]
        logical_data, logical_size, _ = _prepare_rooted_bitmap_binding_inserts(
            logical_items, max_value_bytes=max_value_bytes, max_edits=max_edits, max_edit_bytes=max_edit_bytes)
        physical_data = _pack_rooted_bitmap_binding_inserts(
            physical_items, max_value_bytes=max_value_bytes, max_edits=max_edits, max_edit_bytes=max_edit_bytes)
        frame_bytes = logical_size + len(physical_data)
        if frame_bytes >= 2**63 or frame_bytes - 24 * len(bindings) > max_edit_bytes:
            raise ValueError("Bitmap directory binding bytes exceed limit")
        segments = [(True, 48 if binding["op"] == "export" else 64) if type(binding) is dict else
                    (False, 24 + len(binding[2])) for binding in bindings]
        return (logical_data, logical_size, physical_data, segments), frame_bytes, "mixed"
    if not logical_items:
        packed = _pack_rooted_bitmap_binding_inserts(
            bindings, max_value_bytes=max_value_bytes, max_edits=max_edits, max_edit_bytes=max_edit_bytes)
        return packed, len(packed), False
    fields, total, frame_bytes, standard_catalog = bytearray(), 0, 0, None
    for binding in bindings:
        if binding.get("op") == "export" and set(binding) == {"op", "node", "external_id"}:
            table, library, source, version, record_size = 6, 0, 0, 0, 24
        elif (binding.get("op") == "import" and
              set(binding) in ({"op", "node", "library_id", "external_id"},
                               {"op", "node", "library_id", "external_id", "standard"})):
            standard = binding.get("standard", False)
            if type(standard) is not bool:
                raise ValueError("Invalid standard binding flag")
            if type(binding["node"]) is not int or binding["node"] <= RESERVED_NODE_ID_MAX:
                raise ValueError("Local binding node ID is in the reserved range")
            table, library, source, version, record_size = 7, binding["library_id"], int(standard), 0, 40
            _number(library, positive=True)
            if standard:
                from .stdlib import catalog

                if standard_catalog is None:
                    standard_catalog = catalog()
                if not any(function["external_id"] == binding["external_id"]
                           for item in standard_catalog["libraries"] if item["library_id"] == library
                           for function in item["functions"]):
                    raise ValueError("Unknown standard library function")
                version = standard_catalog["bundle_version"]
        else:
            raise ValueError("Invalid logical binding insertion")
        encoded = (_number(table), _number(binding["node"], positive=True),
                   _number(binding["external_id"], positive=True), _number(library), _number(source), _number(version))
        total += record_size
        frame_bytes += 24 + record_size
        if (record_size > min(MAX_INLINE, max_value_bytes) or total > max_edit_bytes or
                frame_bytes >= 2**63 or len(fields) > (2**63 - 1) - 48):
            raise ValueError("Bitmap directory binding bytes exceed limit")
        fields.extend(b"".join(encoded))
    return fields, frame_bytes, True


def _mixed_binding_input_buffers(runtime, buffer, packed):
    logical_data, _, physical_data, segments = packed
    plan = b"".join(int(is_logical).to_bytes(8, "little") + size.to_bytes(8, "little")
                    for is_logical, size in segments)
    fields, physical, plan_source = buffer(len(logical_data)), buffer(len(physical_data)), buffer(len(plan))
    runtime.write_buffer(fields, bytes(logical_data))
    runtime.write_buffer(physical, bytes(physical_data))
    runtime.write_buffer(plan_source, plan)
    return fields, physical, plan_source


def _uniform_binding_input_buffers(runtime, buffer, prepared, bindings):
    packed, frame_bytes, kind = prepared
    if kind == "mixed":
        mixed = packed
    elif kind is True:
        mixed = (packed, frame_bytes, b"",
                 [(True, 48 if binding["op"] == "export" else 64) for binding in bindings])
    else:
        mixed = (b"", 0, packed, [(False, 24 + len(binding[2])) for binding in bindings])
    return _mixed_binding_input_buffers(runtime, buffer, mixed)


def _binding_insert_buffer(runtime, buffer, prepared, *, max_edits, max_edit_bytes):
    packed, frame_bytes, logical = prepared
    source = buffer(frame_bytes)
    if logical == "mixed":
        fields, physical, plan_source = _mixed_binding_input_buffers(runtime, buffer, packed)
        if _invoke(runtime, 79, 66, fields, physical, plan_source, source, max_edits, max_edit_bytes) != frame_bytes:
            raise ValueError("Bitmap directory binding encoding length changed")
    elif logical:
        fields = buffer(len(packed))
        runtime.write_buffer(fields, bytes(packed))
        if _invoke(runtime, 79, 49, fields, source, max_edits, max_edit_bytes) != frame_bytes:
            raise ValueError("Bitmap directory binding encoding length changed")
    else:
        runtime.write_buffer(source, bytes(packed))
    return source


def stage_rooted_bitmap_binding_inserts_gubid_draft(
        runtime, write_set, bindings, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_edits, max_edit_bytes, max_splits, _reserved_pages=()):
    """Insert physical export and import records on an unindexed private draft.

    Bindings are (table, key, encoded record) tuples or logical export/import
    dictionaries with explicit node IDs. All keys must be absent.
    Draft validation does not establish executable/library semantics or authorize
    publication. The caller keeps the exclusive view stable and discards the
    original after an unexpected final-copy failure.
    """
    from .migration import PAGE_SIZE

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Invalid catalog table count")
    for number, name in ((max_staged_pages, "staged-page limit"), (max_value_bytes, "value byte limit"),
                         (max_edits, "edit limit"), (max_edit_bytes, "edit byte limit"),
                         (max_splits, "split limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    prepared = _prepare_rooted_bitmap_binding_inserts(bindings, max_value_bytes=max_value_bytes,
                                                       max_edits=max_edits, max_edit_bytes=max_edit_bytes)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=_reserved_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(PAGE_SIZE)
        extra = ()
        if prepared[2] is True:
            source = buffer(len(prepared[0]))
            runtime.write_buffer(source, bytes(prepared[0]))
            operation = 64
        elif prepared[2] == "mixed":
            source, physical, plan_source = _mixed_binding_input_buffers(runtime, buffer, prepared[0])
            extra = (physical, plan_source)
            operation = 67
        else:
            source = _binding_insert_buffer(runtime, buffer, prepared, max_edits=max_edits,
                                            max_edit_bytes=max_edit_bytes)
            operation = 47
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(PAGE_SIZE)
        root, leaf, left, right, bitmap, target = (buffer(PAGE_SIZE) for _ in range(6))
        indexes, images, planned, work = buffer(16), buffer(2 * PAGE_SIZE), buffer(8), buffer(PAGE_SIZE)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        count = _invoke(runtime, 79, operation, private, directory, table_count, source, sequence, descriptor, ids, verify,
                        root, leaf, left, right, bitmap, target, indexes, images, planned, max_staged_pages, work,
                        max_edits, max_edit_bytes, max_splits, *extra)
        if count != len(bindings):
            raise ValueError("Bitmap directory binding count changed during staging")
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return count


def stage_rooted_bitmap_catalog_replacements_gubid_draft(
        runtime, write_set, replacements, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_edits, max_edit_bytes, max_splits):
    """Stage ordered inline catalog replacements with shared split retries.

    All keys must exist and have inline values. The unindexed private draft
    is validated before and after staging; this path does not publish.
    """
    from .migration import MAX_INLINE, PAGE_SIZE, _number

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Invalid catalog table count")
    for number, name in ((max_staged_pages, "staged-page limit"), (max_value_bytes, "value byte limit"),
                         (max_edits, "edit limit"), (max_edit_bytes, "edit byte limit"),
                         (max_splits, "split limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if not isinstance(replacements, (list, tuple)) or len(replacements) > max_edits:
        raise ValueError("Bitmap directory replacement count exceeds limit")
    packed, total, keys = bytearray(), 0, set()
    for replacement in replacements:
        if not isinstance(replacement, (tuple, list)) or len(replacement) != 3:
            raise ValueError("Invalid bitmap directory catalog replacement")
        table, key, value = replacement
        if type(table) is not int or not 1 <= table <= table_count:
            raise ValueError("Invalid bitmap directory catalog table")
        encoded_key = _number(key, positive=True)
        if not isinstance(value, bytes) or len(value) > min(MAX_INLINE, max_value_bytes):
            raise ValueError("Bitmap directory inline value exceeds limit")
        total += len(value)
        if total > max_edit_bytes or len(packed) > (2**63 - 1) - 24 - len(value):
            raise ValueError("Bitmap directory replacement bytes exceed limit")
        packed.extend(_number(table) + encoded_key + _number(len(value)) + value)
        keys.add((table, key))
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, root, leaf, left, right = (
            buffer(length) for length in (size, PAGE_SIZE, len(packed), PAGE_SIZE, PAGE_SIZE, PAGE_SIZE, PAGE_SIZE))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        for table, key in keys:
            root_id = _invoke(runtime, 70, 4, directory, table)
            _invoke(runtime, 18, 4, private, root_id, root)
            child = _invoke(runtime, 14, 3, root, key)
            _invoke(runtime, 18, 4, private, child, leaf)
            if _invoke(runtime, 13, 2, leaf, key) == -1:
                raise ValueError("Bitmap directory key does not exist")
            with ExitStack() as previous_resources:
                previous = _invoke(runtime, 6, 10, _invoke(runtime, 13, 3, leaf, key))
                previous_resources.callback(_invoke, runtime, 6, 17, previous)
                _invoke(runtime, 13, 4, leaf, key, previous, 0)
                if _invoke(runtime, 23, 3, previous) != 0:
                    raise ValueError("Bitmap directory replacement requires an inline value")
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(PAGE_SIZE)
        bitmap, target, indexes, images, planned = (
            buffer(length) for length in (PAGE_SIZE, PAGE_SIZE, 16, 2 * PAGE_SIZE, 8))
        work = buffer(PAGE_SIZE)
        ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
        resources.callback(_invoke, runtime, 7, 10, ids)
        runtime.write_buffer(sequence, descriptors)
        runtime.write_buffer(source, bytes(packed))
        count = _invoke(runtime, 79, 15, private, directory, table_count, source, sequence, descriptor, ids, verify,
                        root, leaf, left, right, bitmap, target, indexes, images, planned, max_staged_pages, work,
                        max_edits, max_edit_bytes, max_splits)
        if count != len(replacements):
            raise ValueError("Bitmap directory replacement count changed during staging")
        validate_rooted_bitmap_catalog_gubid_draft(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return count


def _pack_graph_removals(operations, max_operations):
    from .migration import _number, _signed

    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if len(operations) > (2**63 - 1) // 24:
        raise ValueError("Graph removal stream exceeds limit")
    packed = bytearray()
    for operation in operations:
        if type(operation) is not dict:
            raise ValueError("Invalid graph removal")
        if operation.keys() == {"op", "node"} and operation["op"] == "remove_node":
            packed.extend(_number(0) + _number(0) + _number(operation["node"], positive=True))
        elif operation.keys() == {"op", "id"} and operation["op"] == "remove_edge":
            sign, magnitude = _signed(operation["id"])
            packed.extend(_number(1) + _number(sign) + magnitude)
        elif operation.keys() == {"op", "node"} and operation["op"] in ("remove_export", "remove_import"):
            category = 2 if operation["op"] == "remove_export" else 3
            packed.extend(_number(category) + _number(0) + _number(operation["node"], positive=True))
        else:
            raise ValueError("Invalid graph removal")
    return packed


def stage_rooted_bitmap_remove_create_gubid_draft(
        runtime, write_set, removals, creations, *, table_count, max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, auto_split_creations=False, max_creation_splits=0,
        allocate_creation_overflow=False, reclaim_removed_overflow=False,
        _reserved_pages=(), _index_output=None, _initial_pairs=None):
    """Stage removals before explicit creations on an unindexed private draft.

    Both phases must leave a valid graph. Optional creation splitting is
    bounded, with optional creation overflow allocation and removed overflow
    reclamation. This path does not maintain indexes or publish. Hold the
    exclusive view stable and discard the original after a failed final copy.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    validation = dict(table_count=table_count, other_pages=_reserved_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    _validate_catalog_draft_limits(**validation)
    if type(auto_split_creations) is not bool:
        raise ValueError("Invalid automatic graph splitting flag")
    if type(max_creation_splits) is not int or not 0 <= max_creation_splits < 2**63:
        raise ValueError("Invalid graph split limit")
    if type(allocate_creation_overflow) is not bool or type(reclaim_removed_overflow) is not bool:
        raise ValueError("Invalid graph overflow flag")
    if (allocate_creation_overflow or reclaim_removed_overflow) and not auto_split_creations:
        raise ValueError("Remove-create overflow requires creation splitting")
    packed_removals = _pack_graph_removals(removals, max_operations)
    if auto_split_creations:
        packed_nodes, packed_edges, nodes, edges, physical_nodes, _ = _pack_graph_physical_split_creations(
            creations, table_count=table_count, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations,
            allocate_overflow=allocate_creation_overflow,
            _logical_edges=True, _logical_nodes=True)
    else:
        packed_nodes, packed_edges, nodes, edges, physical_nodes = _pack_graph_creations(
            creations, max_operations, max_value_bytes, table_count, max_total_bytes=max_total_bytes)
    if len(removals) + len(creations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, node_source, edge_source, totals, summary = (
            buffer(length) for length in (size, PAGE_SIZE, len(packed_removals), len(packed_nodes),
                                          len(packed_edges), 16, 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation, _gubid_directory=True)
        _invoke(runtime, 18, 4, private, 1, directory)
        for handle, data in ((source, packed_removals), (node_source, packed_nodes), (edge_source, packed_edges)):
            runtime.write_buffer(handle, bytes(data))
        arguments = (private, directory, table_count, source, node_source, edge_source,
                     max_operations, nodes, edges, max_value_bytes, max_staged_pages, max_records,
                     max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary)
        if auto_split_creations and _index_output is None:
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            if allocate_creation_overflow or reclaim_removed_overflow:
                inserted = _invoke(runtime, 79, 70, *arguments, sequence, max_creation_splits,
                                   max_owned_pages if allocate_creation_overflow else 0,
                                   max_owned_pages if reclaim_removed_overflow else 0,
                                   int(reclaim_removed_overflow))
            else:
                inserted = _invoke(runtime, 79, 69, *arguments, sequence, max_creation_splits)
        elif _index_output is None:
            inserted = _invoke(runtime, 68, 266, *arguments)
        else:
            (max_scan, outgoing, incoming, max_children, max_index_pages, max_descriptors, index_summary), \
                updated_reservations = _index_output()
            overflow = allocate_creation_overflow or reclaim_removed_overflow
            if _initial_pairs is not None:
                operation = 37
                extra = (_initial_pairs, max_creation_splits, max_owned_pages if allocate_creation_overflow else 0)
            else:
                operation = 33 if overflow else 31 if auto_split_creations else 29
                extra = ((max_creation_splits, max_owned_pages if allocate_creation_overflow else 0,
                          max_owned_pages if reclaim_removed_overflow else 0, int(reclaim_removed_overflow))
                         if overflow else (max_creation_splits,) if auto_split_creations else ())
            inserted = _invoke(runtime, 80, operation, *arguments,
                               max_scan, outgoing, incoming, max_children, max_index_pages,
                               max_directory_pages, max_descriptors, index_summary, *extra)
            validation["other_pages"] = updated_reservations(private)
        data = runtime.read_buffer(summary, 16)
        removed_nodes, removed_edges = (int.from_bytes(data[offset:offset + 8], "little") for offset in (0, 8))
        expected_nodes = sum(item["op"] == "remove_node" for item in removals)
        expected_edges = sum(item["op"] == "remove_edge" for item in removals)
        if inserted != physical_nodes + edges or (removed_nodes, removed_edges) != (expected_nodes, expected_edges):
            raise ValueError("Graph removal or creation count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation, _gubid_directory=True)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"removed_nodes": removed_nodes, "removed_edges": removed_edges,
            "removed_bindings": len(removals) - removed_nodes - removed_edges, "nodes": nodes, "edges": edges}


def stage_rooted_bitmap_remove_auto_identity_gubid_draft(
        runtime, write_set, removals, creations, *, table_count, max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, auto_split_creations=False, max_creation_splits=0,
        allocate_creation_overflow=False, reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0,
        post_creation_updates=None, max_intention_bytes=0, max_constant_bytes=0,
        allocate_update_overflow=False, reclaim_update_overflow=False, auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0,
        _reserved_pages=(), _pair_output=None, _index_output=None):
    """Remove graph records, then plan and stage automatic identities privately.

    All graph phases must leave valid drafts. Automatically allocated nodes need
    unique aliases; edge IDs may be omitted and edges may have unique aliases.
    When edge aliases are supplied, return them in ``edge_aliases``. Optional
    post-creation updates and binding inserts can reference the corresponding
    aliases and share the operation budget. Node and constant update splitting
    and update overflow allocation and reclamation are bounded options. Constant
    splitting requires node splitting. This unindexed path does not publish.
    Hold the exclusive view stable and discard the original after a failed copy.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY, _number, _signed

    updates = [] if post_creation_updates is None else post_creation_updates
    _validate_auto_graph_phase_operation_limit(creations, updates, removals, binding_inserts, max_operations)
    if post_creation_updates is not None:
        _pack_property_updates([], 0, max_intention_bytes, max_constant_bytes, allow_edges=True)
    update_count = len(updates)
    binding_count = len(binding_inserts) if binding_inserts is not None else 0
    if type(auto_split_creations) is not bool:
        raise ValueError("Invalid automatic graph splitting flag")
    if type(max_creation_splits) is not int or not 0 <= max_creation_splits < 2**63:
        raise ValueError("Invalid graph split limit")
    if type(auto_split_node_updates) is not bool:
        raise ValueError("Invalid automatic node update split flag")
    if type(max_node_splits) is not int or not 0 <= max_node_splits < 2**63:
        raise ValueError("Invalid node update split limit")
    if type(auto_split_constant_updates) is not bool:
        raise ValueError("Invalid automatic constant update split flag")
    if type(max_constant_splits) is not int or not 0 <= max_constant_splits < 2**63:
        raise ValueError("Invalid constant update split limit")
    if auto_split_constant_updates and not auto_split_node_updates:
        raise ValueError("Split constant updates require split node update mode")
    if type(allocate_creation_overflow) is not bool or type(reclaim_removed_overflow) is not bool:
        raise ValueError("Invalid graph overflow flag")
    if type(allocate_update_overflow) is not bool or type(reclaim_update_overflow) is not bool:
        raise ValueError("Invalid graph update overflow flag")
    if (allocate_creation_overflow or reclaim_removed_overflow) and not auto_split_creations:
        raise ValueError("Remove-create overflow requires creation splitting")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    validation = dict(table_count=table_count, other_pages=_reserved_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    _validate_catalog_draft_limits(**validation)
    packed_removals = _pack_graph_removals(removals, max_operations)
    explicit_nodes, explicit_edges, auto_nodes, auto_edges = _graph_creation_identity_requests(
        creations, max_operations - len(removals) - update_count - binding_count)
    node_data = b"".join(_number(value, positive=True) for value in explicit_nodes)
    signed_edges = [_signed(value) for value in explicit_edges]
    edge_data = b"".join(_number(sign) + magnitude for sign, magnitude in signed_edges)
    if auto_nodes > (2**63 - 1) // 8 or auto_edges > (2**63 - 1) // 16:
        raise ValueError("Invalid graph identity plan")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory = buffer(size), buffer(PAGE_SIZE)
        source, node_requests, edge_requests = buffer(len(packed_removals)), buffer(len(node_data)), buffer(len(edge_data))
        totals, summary, node_output, edge_output = buffer(16), buffer(16), buffer(auto_nodes * 8), buffer(auto_edges * 16)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation, _gubid_directory=True)
        _invoke(runtime, 18, 4, private, 1, directory)
        if _pair_output is not None:
            pair_limit, before_pairs, _ = _pair_output(
                sum(item.get("op") == "edge" for item in creations),
                sum(item.get("op") == "remove_edge" for item in removals))
        for handle, data in ((source, packed_removals), (node_requests, node_data), (edge_requests, edge_data)):
            runtime.write_buffer(handle, bytes(data))
        if reclaim_removed_overflow:
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
        else:
            descriptors = b""
        sequence = buffer(len(descriptors))
        runtime.write_buffer(sequence, descriptors)
        arguments = (private, directory, table_count, source, node_requests, edge_requests,
                     max_operations - update_count - binding_count, auto_nodes, auto_edges,
                     max_value_bytes, max_staged_pages, max_records,
                     max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                     node_output, edge_output, sequence, max_owned_pages if reclaim_removed_overflow else 0,
                     int(reclaim_removed_overflow))
        planned = (_invoke(runtime, 68, 267, *arguments) if _pair_output is None else
                   _invoke(runtime, 80, 34, *arguments, pair_limit, before_pairs))
        if planned != auto_nodes + auto_edges:
            raise ValueError("Graph identity plan changed during collection")
        node_bytes, edge_bytes = runtime.read_buffer(node_output, auto_nodes * 8), runtime.read_buffer(edge_output, auto_edges * 16)
        nodes = tuple(int.from_bytes(node_bytes[offset:offset + 8], "little")
                      for offset in range(0, len(node_bytes), 8))
        edges = []
        for offset in range(0, len(edge_bytes), 16):
            sign = int.from_bytes(edge_bytes[offset:offset + 8], "little")
            magnitude = int.from_bytes(edge_bytes[offset + 8:offset + 16], "little")
            if sign not in (0, 1) or magnitude >= 2**63:
                raise ValueError("Invalid graph edge identity plan output")
            edges.append(-magnitude - 1 if sign else magnitude)
        creation_references = []
        normalized, aliases, edge_ids, edge_aliases = _prepare_auto_phase_creations(
            runtime, private, creations, max_operations=max_operations - len(removals) - update_count - binding_count,
            _planned={"nodes": nodes, "edges": tuple(edges)}, _node_references=creation_references)
        resolved_updates, _, resolved_bindings = _resolve_auto_graph_aliases(
            runtime, updates, [], binding_inserts, aliases, edge_aliases,
            max_operations=max_operations - len(removals), _creation_references=creation_references)
        data = runtime.read_buffer(summary, 16)
        removed_nodes, removed_edges = (int.from_bytes(data[offset:offset + 8], "little") for offset in (0, 8))
        expected_nodes = sum(item["op"] == "remove_node" for item in removals)
        expected_edges = sum(item["op"] == "remove_edge" for item in removals)
        if (removed_nodes, removed_edges) != (expected_nodes, expected_edges):
            raise ValueError("Graph removal count changed during staging")
        creation_limits = dict(table_count=table_count, max_directory_pages=max_directory_pages,
                               max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                               max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
                               max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
                               max_operations=max_operations - len(removals) - update_count - binding_count)
        if resolved_updates:
            index_reservations = []
            combine_indexes = _pair_output is not None and _index_output is not None

            def tracked_update_index_output():
                output, updated_reservations = _index_output()
                index_reservations.append(updated_reservations)
                return output, updated_reservations

            combined = stage_rooted_bitmap_create_edit_remove_gubid_draft(
                runtime, private, normalized, resolved_updates, [], **(creation_limits | {
                    "max_operations": max_operations - len(removals) - binding_count}),
                max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
                auto_split_creations=True, max_creation_splits=max_creation_splits if auto_split_creations else 0,
                auto_split_node_updates=auto_split_node_updates,
                max_node_splits=max_node_splits if auto_split_node_updates else 0,
                auto_split_constant_updates=auto_split_constant_updates,
                max_constant_splits=max_constant_splits if auto_split_constant_updates else 0,
                allocate_creation_overflow=allocate_creation_overflow, allocate_overflow=allocate_update_overflow,
                reclaim_overflow=reclaim_update_overflow, _reserved_pages=_reserved_pages,
                _index_output=tracked_update_index_output if combine_indexes else None,
                _initial_pairs=before_pairs if combine_indexes else None)
            created = {"nodes": combined["created_nodes"], "edges": combined["created_edges"]}
            if combine_indexes and binding_inserts is not None:
                _reserved_pages = index_reservations[0](private)
        elif _pair_output is None:
            created = stage_rooted_bitmap_create_batch_gubid_draft(
                runtime, private, normalized, **creation_limits, auto_split_creations=auto_split_creations,
                max_splits=max_creation_splits, allocate_overflow=allocate_creation_overflow)
        else:
            index_reservations = []

            def tracked_index_output():
                output, updated_reservations = _index_output()
                index_reservations.append(updated_reservations)
                return output, updated_reservations

            combine_indexes = _index_output is not None
            created = stage_rooted_bitmap_remove_create_gubid_draft(
                runtime, private, [], normalized, **creation_limits,
                auto_split_creations=auto_split_creations or combine_indexes,
                max_creation_splits=max_creation_splits if auto_split_creations else 0,
                allocate_creation_overflow=allocate_creation_overflow,
                _reserved_pages=_reserved_pages, _index_output=tracked_index_output if combine_indexes else None,
                _initial_pairs=before_pairs if combine_indexes else None)
            created = {"nodes": created["nodes"], "edges": created["edges"]}
            if combine_indexes and binding_inserts is not None:
                _reserved_pages = index_reservations[0](private)
        if binding_inserts is not None:
            created["created_bindings"] = stage_rooted_bitmap_binding_inserts_gubid_draft(
                runtime, private, resolved_bindings, table_count=table_count,
                max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
                max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
                max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
                max_total_bytes=max_total_bytes, max_edits=binding_count, max_edit_bytes=max_total_bytes,
                max_splits=max_binding_splits, _reserved_pages=_reserved_pages)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    result = {"removed_nodes": removed_nodes, "removed_edges": removed_edges,
              "removed_bindings": len(removals) - removed_nodes - removed_edges,
              **created, "aliases": aliases, "edge_ids": edge_ids}
    if edge_aliases:
        result["edge_aliases"] = edge_aliases
    if post_creation_updates is not None:
        result["updates"] = update_count
    return result


def stage_rooted_bitmap_remove_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, reclaim_overflow=False):
    """Experimentally remove explicit graph nodes, edges and bindings without SQLite.

    Node constants are removed with their node; callers must remove remaining
    references and bindings in the same or earlier valid batch. Removal targets
    must exist, and removed node IDs must be above the reserved range.
    Opt-in reclamation retires deleted overflow chains. The draft is unindexed
    and private; publication is separate.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    packed = _pack_graph_removals(operations, max_operations)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals, summary = (
            buffer(length) for length in (size, 4096, len(packed), 16, 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        if reclaim_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            extra = (sequence, max_owned_pages)
        else:
            extra = ()
        count = _invoke(runtime, 68, 209 if reclaim_overflow else 67, private, directory, table_count, source, max_operations,
                        max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                        ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary, *extra)
        data = runtime.read_buffer(summary, 16)
        node_count, edge_count = int.from_bytes(data[:8], "little"), int.from_bytes(data[8:], "little")
        outcome = {"nodes": node_count, "edges": edge_count, "bindings": count - node_count - edge_count}
        expected = {"nodes": sum(item["op"] == "remove_node" for item in operations),
                    "edges": sum(item["op"] == "remove_edge" for item in operations),
                    "bindings": sum(item["op"] in ("remove_export", "remove_import") for item in operations)}
        if count != len(operations) or outcome != expected:
            raise ValueError("Graph removal count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return outcome


def stage_rooted_bitmap_edge_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations):
    """Experimentally stage full-field edge updates without SQLite.

    Every edge ID must exist. The unindexed private-copy path cannot edit
    overflow-backed values, allocate, split or publish.
    """
    from .migration import _number, _signed

    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if len(operations) > (2**63 - 1) // 56:
        raise ValueError("Graph edge stream exceeds limit")
    packed = bytearray()
    for operation in operations:
        if (type(operation) is not dict or
                operation.keys() != {"op", "id", "source", "target", "kind", "position"} or
                operation["op"] != "update_edge"):
            raise ValueError("Invalid full-field edge update")
        edge_sign, edge_magnitude = _signed(operation["id"])
        position_sign, position_magnitude = _signed(operation["position"])
        packed.extend(_number(edge_sign) + edge_magnitude + _number(operation["source"]) +
                      _number(operation["target"], positive=True) + _number(operation["kind"]) +
                      _number(position_sign) + position_magnitude)
    return _stage_rooted_bitmap_edge_update_fields_gubid_draft(
        runtime, write_set, packed, len(operations), 68, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations)


def _pack_partial_edge_updates(operations, max_operations):
    from .migration import _number, _signed

    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if len(operations) > (2**63 - 1) // 64:
        raise ValueError("Graph edge stream exceeds limit")
    packed = bytearray()
    fields = {"source", "target", "kind", "position"}
    for operation in operations:
        if (type(operation) is not dict or not {"op", "id"} <= operation.keys() or
                operation.keys() - {"op", "id"} - fields or operation["op"] != "update_edge" or
                not fields.intersection(operation)):
            raise ValueError("Invalid partial edge update")
        sign, magnitude = _signed(operation["id"])
        mask = sum(bit for name, bit in (("source", 1), ("target", 2), ("kind", 4), ("position", 8))
                   if name in operation)
        position_sign, position_magnitude = _signed(operation["position"]) if "position" in operation else (0, bytes(8))
        packed.extend(_number(sign) + magnitude + _number(mask) +
                      (_number(operation["source"]) if "source" in operation else bytes(8)) +
                      (_number(operation["target"], positive=True) if "target" in operation else bytes(8)) +
                      (_number(operation["kind"]) if "kind" in operation else bytes(8)) +
                      _number(position_sign) + position_magnitude)
    return packed


def stage_rooted_bitmap_partial_edge_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations):
    """Experimentally stage ordered partial edge updates without SQLite.

    Earlier updates supply omitted fields to later updates of the same edge.
    The private path is unindexed, inline-only and does not publish.
    """
    packed = _pack_partial_edge_updates(operations, max_operations)
    return _stage_rooted_bitmap_edge_update_fields_gubid_draft(
        runtime, write_set, packed, len(operations), 70, table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations)


def _stage_rooted_bitmap_edge_update_fields_gubid_draft(
        runtime, write_set, packed, expected_count, operation, *, table_count, max_directory_pages,
        max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
        max_value_bytes, max_records, max_total_bytes, max_operations):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals = (buffer(length) for length in (size, 4096, len(packed), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        count = _invoke(runtime, 68, operation, private, directory, table_count, source, max_operations,
                        max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                        ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals)
        if count != expected_count:
            raise ValueError("Graph edge update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"edges": count}


def _pack_node_updates(operations, max_operations, max_update_bytes):
    from .migration import _number
    for number, name in ((max_operations, "operation limit"), (max_update_bytes, "update byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid graph {name}")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    packed, total = bytearray(), 0
    for operation in operations:
        if (type(operation) is not dict or operation.keys() != {"op", "node", "value"} or
                operation["op"] not in ("intention", "activation")):
            raise ValueError("Invalid node update")
        node = _number(operation["node"], positive=True)
        if operation["op"] == "intention":
            if not isinstance(operation["value"], str):
                raise ValueError("Invalid node intention")
            data = operation["value"].encode("utf-8")
            category, value = 0, 0
            total += len(data)
            if total > max_update_bytes:
                raise ValueError("Graph update byte limit exceeded")
        else:
            value = operation["value"]
            if type(value) is not int or value not in (0, 1):
                raise ValueError("Invalid node activation")
            category, data = 1, b""
        if len(packed) > (2**63 - 1) - 32 - len(data):
            raise ValueError("Graph node update stream exceeds limit")
        packed.extend(_number(category) + node + _number(value) + _number(len(data)) + data)
    return packed


def stage_rooted_bitmap_node_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_update_bytes, reclaim_replaced_inline=False, reclaim_overflow=False,
        allocate_overflow=False, auto_split_updates=False, max_splits=0):
    """Experimentally stage node intention and activation updates without SQLite.

    Every node must exist. Opt-in allocation uses currently free pages for
    oversized replacements; separate opt-in reclamation retires old chains.
    Compacted inline replacement may change the map slot. Opt-in splitting
    can allocate oversized new nodes and reclaim old overflow independently.
    This path cannot resize or publish.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(auto_split_updates) is not bool:
        raise ValueError("Invalid automatic node update split flag")
    if type(max_splits) is not int or not 0 <= max_splits < 2**63:
        raise ValueError("Invalid node update split limit")
    packed = _pack_node_updates(operations, max_operations, max_update_bytes)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals = (buffer(length) for length in (size, 4096, len(packed), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        if auto_split_updates:
            if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
                raise ValueError("Invalid bitmap directory staged-page limit")
            footprint = ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER)
            _invoke(runtime, 68, 56, private, directory, table_count, max_records, max_value_bytes,
                    max_total_bytes, footprint, totals)
            descriptors, _ = read_bitmap_directory(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
            root, leaf, left, right, bitmap, target, work = (buffer(4096) for _ in range(7))
            indexes, images, planned = buffer(16), buffer(8192), buffer(8)
            ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
            resources.callback(_invoke, runtime, 7, 10, ids)
            runtime.write_buffer(sequence, descriptors)
            root_id = _invoke(runtime, 70, 4, directory, 2)
            operation = ((34 if reclaim_overflow else 33) if allocate_overflow else
                         28 if reclaim_overflow else 11)
            extra = ((max_owned_pages, table_count) if allocate_overflow else
                     (max_owned_pages,) if reclaim_overflow else ())
            count = _invoke(runtime, 79, operation, private, root_id, source, sequence, descriptor, ids, verify,
                            root, leaf, left, right, bitmap, target, indexes, images, planned, max_staged_pages,
                            work, max_value_bytes, max_operations, max_update_bytes, max_splits, *extra)
            _invoke(runtime, 68, 56, private, directory, table_count, max_records, max_value_bytes,
                    max_total_bytes, footprint, totals)
        elif reclaim_overflow or allocate_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            if allocate_overflow:
                operation = (144 if reclaim_overflow else 142) + int(reclaim_replaced_inline)
            else:
                operation = 110 if reclaim_replaced_inline else 109
            extra = (sequence, max_owned_pages)
        else:
            operation, extra = (93 if reclaim_replaced_inline else 71), ()
        if not auto_split_updates:
            count = _invoke(runtime, 68, operation,
                            private, directory, table_count, source, max_operations,
                            max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, max_update_bytes, *extra)
        if count != len(operations):
            raise ValueError("Graph node update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"updates": count}


def _pack_constant_updates(operations, max_operations, max_update_bytes):
    from .migration import _number, _signed
    for number, name in ((max_operations, "operation limit"), (max_update_bytes, "update byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid graph {name}")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    packed, minimum_bytes = bytearray(), 0
    for operation in operations:
        if type(operation) is not dict or operation.keys() != {"op", "node", "value"} or operation["op"] != "constant":
            raise ValueError("Invalid constant update")
        node = operation["node"]
        _number(node, positive=True)
        value = operation["value"]
        if type(value) is int:
            sign, magnitude = _signed(value)
            category, data = 0, b""
            minimum_bytes += 24
        elif isinstance(value, str):
            sign, magnitude = 0, _number(0)
            category, data = 1, value.encode("utf-8")
            minimum_bytes += 16 + len(data) // 2
        else:
            raise ValueError("Invalid constant value")
        if minimum_bytes > max_update_bytes:
            raise ValueError("Graph update byte limit exceeded")
        if len(packed) > (2**63 - 1) - 40 - len(data):
            raise ValueError("Graph constant update stream exceeds limit")
        packed.extend(_number(node) + _number(category) + _number(sign) + magnitude + _number(len(data)) + data)
    return packed


def stage_rooted_bitmap_constant_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_update_bytes, reclaim_replaced_inline=False, reclaim_overflow=False,
        allocate_overflow=False, auto_split_updates=False, max_splits=0):
    """Experimentally stage ordered constant updates without SQLite.

    Python packs fields; GUBID resolves kinds, encodes records and validates
    the draft. Opt-in allocation uses currently free pages for oversized
    replacements; separate opt-in reclamation retires old chains. Compacted
    inline replacement may change the map slot. Opt-in splitting supports
    independent overflow allocation and reclamation. This unindexed path
    cannot resize or publish.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(auto_split_updates) is not bool:
        raise ValueError("Invalid automatic constant update split flag")
    if type(max_splits) is not int or not 0 <= max_splits < 2**63:
        raise ValueError("Invalid constant update split limit")
    packed = _pack_constant_updates(operations, max_operations, max_update_bytes)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(table_count=table_count, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                  max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    validation = limits | {"other_pages": ()}
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals = (buffer(length) for length in (size, 4096, len(packed), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        if auto_split_updates:
            if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
                raise ValueError("Invalid bitmap directory staged-page limit")
            footprint = ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER)
            _invoke(runtime, 68, 56, private, directory, table_count, max_records, max_value_bytes,
                    max_total_bytes, footprint, totals)
            descriptors, _ = read_bitmap_directory(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence, descriptor, verify = buffer(len(descriptors)), buffer(32), buffer(4096)
            root, leaf, left, right, bitmap, target, work = (buffer(4096) for _ in range(7))
            indexes, images, planned = buffer(16), buffer(8192), buffer(8)
            ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
            resources.callback(_invoke, runtime, 7, 10, ids)
            runtime.write_buffer(sequence, descriptors)
            operation = ((41 if reclaim_overflow else 40) if allocate_overflow else
                         39 if reclaim_overflow else 16)
            extra = (max_owned_pages,) if allocate_overflow or reclaim_overflow else ()
            count = _invoke(runtime, 79, operation, private, directory, table_count, source, sequence, descriptor, ids,
                            verify, root, leaf, left, right, bitmap, target, indexes, images, planned,
                            max_staged_pages, work, max_operations, max_update_bytes, max_splits, max_value_bytes,
                            *extra)
            _invoke(runtime, 68, 56, private, directory, table_count, max_records, max_value_bytes,
                    max_total_bytes, footprint, totals)
        elif reclaim_overflow or allocate_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            if allocate_overflow:
                operation = (153 if reclaim_overflow else 151) + int(reclaim_replaced_inline)
            else:
                operation = 114 if reclaim_replaced_inline else 113
            extra = (sequence, max_owned_pages)
        else:
            operation, extra = (95 if reclaim_replaced_inline else 76), ()
        if not auto_split_updates:
            count = _invoke(runtime, 68, operation,
                            private, directory, table_count, source, max_operations,
                            max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, max_update_bytes, *extra)
        if count != len(operations):
            raise ValueError("Graph constant update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"updates": count}


def _pack_metadata_updates(operations, max_operations):
    from .migration import _number
    if type(max_operations) is not int or not 0 <= max_operations < 2**63:
        raise ValueError("Invalid graph operation limit")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if len(operations) > (2**63 - 1) // 16:
        raise ValueError("Graph metadata update stream exceeds limit")
    packed = bytearray()
    for operation in operations:
        if type(operation) is not dict:
            raise ValueError("Invalid metadata update")
        if operation.keys() == {"op", "node"} and operation["op"] == "entry":
            value = operation["node"]
            category = 0
            if value is None:
                value = 0
            else:
                _number(value, positive=True)
        elif operation.keys() == {"op", "value"} and operation["op"] == "library_id":
            value = operation["value"]
            category = 1
            _number(value, positive=True)
        else:
            raise ValueError("Invalid metadata update")
        packed.extend(_number(category) + _number(value))
    return packed


def stage_rooted_bitmap_metadata_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations):
    """Experimentally stage ordered entry and library ID changes without SQLite.

    Python packs fields and GUBID resolves metadata and validates the draft.
    Indexed catalogs and publication are unsupported.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    packed = _pack_metadata_updates(operations, max_operations)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals = (buffer(length) for length in (size, 4096, len(packed), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        count = _invoke(runtime, 68, 72, private, directory, table_count, source, max_operations,
                        max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                        ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals)
        if count != len(operations):
            raise ValueError("Graph metadata update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"updates": count}


def _pack_property_updates(operations, max_operations, max_intention_bytes, max_constant_bytes, *, allow_edges=False):
    from .migration import _number
    for number, name in ((max_operations, "operation limit"), (max_intention_bytes, "intention byte limit"),
                         (max_constant_bytes, "constant byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid graph {name}")
    if not isinstance(operations, (tuple, list)) or len(operations) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    packed = bytearray()
    intention_bytes = constant_minimum = 0
    for operation in operations:
        if type(operation) is not dict:
            raise ValueError("Invalid property update")
        name = operation.get("op")
        if name in ("intention", "activation"):
            family = 0
            entry = _pack_node_updates([operation], 1, max_intention_bytes)
            intention_bytes += len(entry) - 32
            if intention_bytes > max_intention_bytes:
                raise ValueError("Graph update byte limit exceeded")
        elif name == "constant":
            family = 1
            entry = _pack_constant_updates([operation], 1, max_constant_bytes)
            constant_minimum += 24 if type(operation["value"]) is int else 16 + (len(entry) - 40) // 2
            if constant_minimum > max_constant_bytes:
                raise ValueError("Graph update byte limit exceeded")
        elif name in ("entry", "library_id"):
            family = 2
            entry = _pack_metadata_updates([operation], 1)
        elif allow_edges and name == "update_edge":
            family = 3
            entry = _pack_partial_edge_updates([operation], 1)
        else:
            raise ValueError("Invalid property update")
        if len(packed) > (2**63 - 1) - 16 - len(entry):
            raise ValueError("Graph property update stream exceeds limit")
        packed.extend(_number(family) + _number(len(entry)) + entry)
    return packed


def stage_rooted_bitmap_property_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, reclaim_replaced_inline=False,
        reclaim_overflow=False, allocate_overflow=False):
    """Experimentally stage node, constant and metadata updates without SQLite.

    Python packs fields in input order. GUBID groups independent property
    families, preserving order within each, and stages without publishing.
    Opt-in overflow allocation and reclamation are independent; compacted
    replacement may change map slots. The draft is not published.
    """
    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    packed = _pack_property_updates(operations, max_operations, max_intention_bytes, max_constant_bytes)
    operation = (159 + 2 * reclaim_overflow + reclaim_replaced_inline if allocate_overflow else
                 ((118 if reclaim_replaced_inline else 117) if reclaim_overflow else
                  (97 if reclaim_replaced_inline else 78)))
    return _stage_rooted_bitmap_graph_updates_gubid_draft(
        runtime, write_set, packed, operation, len(operations), table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations, max_intention_bytes=max_intention_bytes,
        max_constant_bytes=max_constant_bytes, reclaim_overflow=reclaim_overflow, allocate_overflow=allocate_overflow)


def stage_rooted_bitmap_graph_updates_gubid_draft(
        runtime, write_set, operations, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, auto_compact_updates=False,
        max_compactions=0, reclaim_replaced_inline=False, reclaim_overflow=False, allocate_overflow=False,
        auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0):
    """Stage independent property and partial edge updates on an unindexed private draft.

    GUBID groups the input stream, preserving order within each family.
    Optional automatic target compaction does not guarantee that updates fit.
    Overflow allocation and reclamation are independent and opt-in; compacted
    replacement may change map slots. Opt-in node splitting supports node
    overflow allocation and reclamation independently.
    Constant splitting is a separate opt-in when node splitting is enabled;
    other families cannot split. It does not publish.
    """
    if type(auto_compact_updates) is not bool:
        raise ValueError("Invalid automatic graph compaction flag")
    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(max_compactions) is not int or not 0 <= max_compactions < 2**63:
        raise ValueError("Invalid graph compaction limit")
    if type(auto_split_node_updates) is not bool:
        raise ValueError("Invalid automatic node update split flag")
    if type(max_node_splits) is not int or not 0 <= max_node_splits < 2**63:
        raise ValueError("Invalid node update split limit")
    if type(auto_split_constant_updates) is not bool:
        raise ValueError("Invalid automatic constant update split flag")
    if type(max_constant_splits) is not int or not 0 <= max_constant_splits < 2**63:
        raise ValueError("Invalid constant update split limit")
    if auto_split_constant_updates and not auto_split_node_updates:
        raise ValueError("Split constant updates require split node update mode")
    packed = _pack_property_updates(operations, max_operations, max_intention_bytes, max_constant_bytes,
                                    allow_edges=True)
    if auto_split_node_updates:
        constant_overflow = (36 if allocate_overflow and reclaim_overflow else
                             35 if allocate_overflow else 29 if reclaim_overflow else 0)
        if (auto_compact_updates or reclaim_replaced_inline or
                (constant_overflow and not auto_split_constant_updates and max_constant_splits)):
            raise ValueError("Incompatible split node update and overflow modes")
        node_operations = [item for item in operations if item["op"] in ("intention", "activation")]
        other_operations = [item for item in operations if item["op"] not in (
            ("intention", "activation", "constant") if auto_split_constant_updates else ("intention", "activation"))]
        nodes = _pack_node_updates(node_operations, max_operations, max_intention_bytes)
        others = _pack_property_updates(other_operations, max_operations, 0, max_constant_bytes, allow_edges=True)
        constants = (_pack_constant_updates([item for item in operations if item["op"] == "constant"],
                                            max_operations, max_constant_bytes)
                     if auto_split_constant_updates else None)
        return _stage_rooted_bitmap_split_node_graph_updates_gubid_draft(
            runtime, write_set, nodes, others, len(operations), constants=constants, table_count=table_count,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations, max_intention_bytes=max_intention_bytes,
            max_constant_bytes=max_constant_bytes, max_node_splits=max_node_splits,
            max_constant_splits=max_constant_splits, constant_overflow=constant_overflow)
    if allocate_overflow:
        operation = 167 + 4 * auto_compact_updates + 2 * reclaim_overflow + reclaim_replaced_inline
    elif reclaim_overflow:
        operation = ((124 if reclaim_replaced_inline else 123) if auto_compact_updates else
                     (122 if reclaim_replaced_inline else 121))
    else:
        operation = (100 if auto_compact_updates else 99) if reclaim_replaced_inline else (
            88 if auto_compact_updates else 80)
    return _stage_rooted_bitmap_graph_updates_gubid_draft(
        runtime, write_set, packed, operation, len(operations), table_count=table_count,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations, max_intention_bytes=max_intention_bytes,
        max_constant_bytes=max_constant_bytes, max_compactions=max_compactions, reclaim_overflow=reclaim_overflow,
        allocate_overflow=allocate_overflow)


def _stage_rooted_bitmap_split_node_graph_updates_gubid_draft(
        runtime, write_set, nodes, others, expected_count, *, constants, table_count, max_directory_pages,
        max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, max_node_splits,
        max_constant_splits, constant_overflow=0):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, node_source, other_source, totals = (
            buffer(length) for length in (size, PAGE_SIZE, len(nodes), len(others), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(node_source, bytes(nodes))
        runtime.write_buffer(other_source, bytes(others))
        descriptors, _ = read_bitmap_directory(
            runtime, private, _invoke(runtime, 70, 8, directory),
            max_pages=max_directory_pages, max_ranges=max_ranges)
        sequence = buffer(len(descriptors))
        runtime.write_buffer(sequence, descriptors)
        if constants is None:
            count = _invoke(runtime, 79, constant_overflow or 12, private, directory, table_count,
                            node_source, other_source,
                            max_operations, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, max_intention_bytes,
                            max_constant_bytes, sequence, max_node_splits,
                            *((max_owned_pages,) if constant_overflow else ()))
        else:
            constant_source = buffer(len(constants))
            runtime.write_buffer(constant_source, bytes(constants))
            operation = {0: 17, 35: 42, 29: 43, 36: 44}[constant_overflow]
            count = _invoke(runtime, 79, operation, private, directory, table_count, node_source, constant_source,
                            other_source, max_operations, max_value_bytes, max_staged_pages, max_records,
                            max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals,
                            max_intention_bytes, max_constant_bytes, sequence, max_node_splits, max_constant_splits,
                            *((max_owned_pages,) if constant_overflow else ()))
        if count != expected_count:
            raise ValueError("Graph property update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"updates": count}


def stage_rooted_bitmap_updates_and_removals_gubid_draft(
        runtime, write_set, updates, removals, *, table_count, max_directory_pages, max_ranges, max_file_pages,
        max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, auto_compact_updates=False,
        max_compactions=0, reclaim_replaced_inline=False, reclaim_overflow=False, allocate_overflow=False,
        reclaim_removed_overflow=False, auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0):
    """Stage an update phase followed by removals on an unindexed private draft.

    The intermediate updated draft must be valid; removals must leave a valid
    final draft. Optional update-target compaction does not guarantee fit.
    Overflow allocation and replacement-chain reclamation are independent and
    opt-in; removal-chain reclamation has a separate default-off flag.
    Compacted replacement may change map slots. Opt-in splitting supports
    inline node replacements and optionally constants. Removal reclamation can
    be combined with splitting. Node and constant overflow allocation and
    reclamation can be selected independently of removal reclamation.
    This path does not publish.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(auto_compact_updates) is not bool:
        raise ValueError("Invalid automatic graph compaction flag")
    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(reclaim_removed_overflow) is not bool:
        raise ValueError("Invalid removed overflow reclamation flag")
    if type(max_compactions) is not int or not 0 <= max_compactions < 2**63:
        raise ValueError("Invalid graph compaction limit")
    if type(auto_split_node_updates) is not bool:
        raise ValueError("Invalid automatic node update split flag")
    if type(max_node_splits) is not int or not 0 <= max_node_splits < 2**63:
        raise ValueError("Invalid node update split limit")
    if type(auto_split_constant_updates) is not bool:
        raise ValueError("Invalid automatic constant update split flag")
    if type(max_constant_splits) is not int or not 0 <= max_constant_splits < 2**63:
        raise ValueError("Invalid constant update split limit")
    if auto_split_constant_updates and not auto_split_node_updates:
        raise ValueError("Split constant updates require split node update mode")
    packed_updates = _pack_property_updates(updates, max_operations, max_intention_bytes, max_constant_bytes,
                                            allow_edges=True)
    packed_removals = _pack_graph_removals(removals, max_operations)
    if len(updates) + len(removals) > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if auto_split_node_updates:
        if (auto_compact_updates or reclaim_replaced_inline or
                ((allocate_overflow or reclaim_overflow) and not auto_split_constant_updates and max_constant_splits)):
            raise ValueError("Incompatible split node update and overflow modes")
        node_operations = [item for item in updates if item["op"] in ("intention", "activation")]
        other_operations = [item for item in updates if item["op"] not in (
            ("intention", "activation", "constant") if auto_split_constant_updates else ("intention", "activation"))]
        packed_nodes = _pack_node_updates(node_operations, max_operations, max_intention_bytes)
        packed_updates = _pack_property_updates(other_operations, max_operations, 0, max_constant_bytes,
                                                allow_edges=True)
        if auto_split_constant_updates:
            packed_constants = _pack_constant_updates([item for item in updates if item["op"] == "constant"],
                                                       max_operations, max_constant_bytes)
        if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
            raise ValueError("Invalid bitmap directory staged-page limit")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
                      _gubid_directory=True)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, removal_source, totals, summary = (
            buffer(length) for length in (size, 4096, len(packed_updates), len(packed_removals), 16, 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed_updates))
        runtime.write_buffer(removal_source, bytes(packed_removals))
        if auto_split_node_updates:
            node_source = buffer(len(packed_nodes))
            runtime.write_buffer(node_source, bytes(packed_nodes))
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, _invoke(runtime, 70, 8, directory),
                max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            if auto_split_constant_updates:
                constant_source = buffer(len(packed_constants))
                runtime.write_buffer(constant_source, bytes(packed_constants))
                overflow_mode = int(allocate_overflow) + 2 * int(reclaim_overflow)
                coordinated = bool(overflow_mode)
                operation = 45 if coordinated else 20 if reclaim_removed_overflow else 18
                extra = ((max_owned_pages, overflow_mode, int(reclaim_removed_overflow)) if coordinated else
                         (max_owned_pages,) if reclaim_removed_overflow else ())
                count = _invoke(runtime, 79, operation,
                                private, directory, table_count, node_source, constant_source,
                                source, removal_source, max_operations, max_value_bytes, max_staged_pages,
                                max_records, max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER),
                                totals, summary, max_intention_bytes, max_constant_bytes, sequence,
                                max_node_splits, max_constant_splits, *extra)
            else:
                overflow_mode = int(allocate_overflow) + 2 * int(reclaim_overflow)
                coordinated = overflow_mode or reclaim_removed_overflow
                operation = 37 if allocate_overflow else 31 if reclaim_overflow else 25 if coordinated else 13
                count = _invoke(runtime, 79, operation,
                                private, directory, table_count, node_source, source, removal_source,
                                max_operations, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                                ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                                max_intention_bytes, max_constant_bytes, sequence, max_node_splits,
                                *((max_owned_pages, overflow_mode, int(reclaim_removed_overflow))
                                  if coordinated else ()))
        elif reclaim_overflow or allocate_overflow or reclaim_removed_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            extra = (sequence, max_owned_pages)
            if reclaim_removed_overflow:
                operation = (210 + 8 * auto_compact_updates + 4 * allocate_overflow +
                             2 * reclaim_overflow + reclaim_replaced_inline)
            else:
                operation = (175 + 4 * auto_compact_updates + 2 * reclaim_overflow + reclaim_replaced_inline
                             if allocate_overflow else
                             ((128 if reclaim_replaced_inline else 127) if auto_compact_updates else
                              (126 if reclaim_replaced_inline else 125)))
        else:
            extra = ()
            operation = (102 if auto_compact_updates else 101) if reclaim_replaced_inline else (
                89 if auto_compact_updates else 81)
        if not auto_split_node_updates:
            count = _invoke(runtime, 68, operation,
                            private, directory, table_count, source, removal_source, max_operations,
                            max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                            max_intention_bytes, max_constant_bytes,
                            *((max_compactions,) if auto_compact_updates else ()), *extra)
        data = runtime.read_buffer(summary, 16)
        node_count, edge_count = int.from_bytes(data[:8], "little"), int.from_bytes(data[8:], "little")
        outcome = {"updates": len(updates), "nodes": node_count, "edges": edge_count,
                   "bindings": len(removals) - node_count - edge_count}
        expected = {"updates": len(updates), "nodes": sum(item["op"] == "remove_node" for item in removals),
                    "edges": sum(item["op"] == "remove_edge" for item in removals),
                    "bindings": sum(item["op"] in ("remove_export", "remove_import") for item in removals)}
        if count != len(updates) + len(removals) or outcome != expected:
            raise ValueError("Graph update or removal count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return outcome


def stage_rooted_bitmap_create_edit_remove_gubid_draft(
        runtime, write_set, creations, updates, removals, *, table_count, max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, compactions=(), max_compactions=0,
        auto_compact_creations=False, auto_compact_updates=False, max_update_compactions=0,
        reclaim_replaced_inline=False, reclaim_overflow=False, allocate_overflow=False,
        reclaim_removed_overflow=False, allocate_creation_overflow=False,
        auto_split_creations=False, max_creation_splits=0,
        auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0, binding_inserts=None, max_binding_splits=0,
        _reserved_pages=(), _pair_output=None, _index_output=None, _initial_pairs=None):
    """Stage explicit creations, updates and removals in three valid draft phases.

    Creation stages nodes before edges, followed by updates and then removals.
    Each phase must leave a valid draft. Optional (table, key) pairs compact
    caller-selected leaves first; they do not guarantee that insertions fit.
    Alternatively, auto_compact_creations selects creation-target leaves.
    auto_compact_updates can select update targets after creation independently.
    Updates can opt into overflow allocation independently of replacement-chain
    reclamation; removal-chain reclamation has its own default-off flag.
    Creation overflow allocation has a separate default-off flag. In that
    mode one GUBID operation compacts selected targets and stages and validates
    all three phases. Opt-in creation splitting uses a separate GUBID
    coordinator for the three phases on a private copy.
    Splitting inline node updates is independently opt-in when creation
    splitting is enabled; splitting inline constant updates additionally
    requires node splitting. With constant splitting disabled, constant update
    overflow and removal reclamation can be selected independently. Other
    update and removal phases cannot split; none of these paths publish.
    Optional physical or logical binding inserts run after the graph phases with their
    own split limit. This requires all three split modes.
    The private reservation argument is for
    internal coordinators that validate and maintain external indexes.
    """
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY, _number

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Invalid catalog table count")
    if type(max_compactions) is not int or not 0 <= max_compactions < 2**63:
        raise ValueError("Invalid graph compaction limit")
    if type(auto_compact_creations) is not bool:
        raise ValueError("Invalid automatic graph compaction flag")
    if type(auto_split_creations) is not bool:
        raise ValueError("Invalid automatic graph splitting flag")
    if type(max_creation_splits) is not int or not 0 <= max_creation_splits < 2**63:
        raise ValueError("Invalid graph split limit")
    if type(auto_split_node_updates) is not bool:
        raise ValueError("Invalid automatic node update split flag")
    if type(max_node_splits) is not int or not 0 <= max_node_splits < 2**63:
        raise ValueError("Invalid node update split limit")
    if type(auto_split_constant_updates) is not bool:
        raise ValueError("Invalid automatic constant update split flag")
    if type(max_constant_splits) is not int or not 0 <= max_constant_splits < 2**63:
        raise ValueError("Invalid constant update split limit")
    if type(max_binding_splits) is not int or not 0 <= max_binding_splits < 2**63:
        raise ValueError("Invalid binding split limit")
    if binding_inserts is not None and (not auto_split_creations or not auto_split_node_updates or
                                        not auto_split_constant_updates):
        raise ValueError("Binding inserts require split graph phases")
    if auto_split_constant_updates and not auto_split_node_updates:
        raise ValueError("Split constant updates require split node update mode")
    if _pair_output is not None and (not auto_split_creations or
                                     (auto_split_node_updates and not auto_split_constant_updates and
                                      not (allocate_overflow or reclaim_overflow or reclaim_removed_overflow))):
        raise ValueError("Index pair collection requires split graph phases")
    if _initial_pairs is not None and (not auto_split_creations or
                                       _pair_output is not None or _index_output is None or removals or
                                       binding_inserts is not None):
        raise ValueError("Prior edge pairs require split creations without removals or bindings")
    if type(auto_compact_updates) is not bool:
        raise ValueError("Invalid automatic graph update compaction flag")
    if type(reclaim_replaced_inline) is not bool:
        raise ValueError("Invalid inline replacement compaction flag")
    if type(reclaim_overflow) is not bool:
        raise ValueError("Invalid overflow reclamation flag")
    if type(allocate_overflow) is not bool:
        raise ValueError("Invalid overflow allocation flag")
    if type(allocate_creation_overflow) is not bool:
        raise ValueError("Invalid creation overflow allocation flag")
    if type(reclaim_removed_overflow) is not bool:
        raise ValueError("Invalid removed overflow reclamation flag")
    if type(max_update_compactions) is not int or not 0 <= max_update_compactions < 2**63:
        raise ValueError("Invalid graph update compaction limit")
    if not isinstance(compactions, (tuple, list)) or len(compactions) > max_compactions:
        raise ValueError("Graph compaction limit exceeded")
    if auto_compact_creations and compactions:
        raise ValueError("Choose explicit or automatic graph compactions")
    if auto_split_creations and (auto_compact_creations or compactions):
        raise ValueError("Split creation cannot be combined with creation precompaction")
    if auto_split_node_updates:
        if not auto_split_creations:
            raise ValueError("Split node updates require split creation mode")
        if (auto_compact_updates or reclaim_replaced_inline or
                ((allocate_overflow or reclaim_overflow) and not auto_split_constant_updates and max_constant_splits)):
            raise ValueError("Incompatible split node update and overflow modes")
    if len(compactions) > (2**63 - 1) // 16:
        raise ValueError("Graph compaction stream exceeds limit")
    packed_compactions = bytearray()
    for pair in compactions:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError("Invalid graph compaction")
        table, key = pair
        if type(table) is not int or not 1 <= table <= table_count:
            raise ValueError("Invalid graph compaction table")
        packed_compactions.extend(_number(table) + _number(key, positive=True))
    if auto_split_creations:
        packed_logical_nodes, packed_logical_edges, node_count, edge_count, _, _ = (
            _pack_graph_physical_split_creations(
                creations, table_count=table_count, max_value_bytes=max_value_bytes, max_records=max_records,
                max_total_bytes=max_total_bytes, max_operations=max_operations,
                allocate_overflow=allocate_creation_overflow, _logical_edges=True, _logical_nodes=True))
    elif allocate_creation_overflow:
        if any(type(number) is not int or not 0 <= number < 2**63
               for number in (max_value_bytes, max_total_bytes)):
            raise ValueError("Invalid graph record byte limit")
        packed_nodes, packed_edges, node_count, edge_count, _ = _pack_graph_creations(
            creations, max_operations, max_value_bytes, table_count, allocate_overflow=True,
            max_total_bytes=max_total_bytes)
        if len(packed_nodes) > (2**63 - 1) - len(packed_edges):
            raise ValueError("Graph creation stream exceeds limit")
        if auto_compact_creations:
            packed_creations, _, _ = _pack_ordered_graph_creations(
                creations, max_operations, max_value_bytes, table_count, allocate_overflow=True)
    else:
        packed_creations, node_count, edge_count = _pack_ordered_graph_creations(
            creations, max_operations, max_value_bytes, table_count)
    packed_updates = _pack_property_updates(updates, max_operations, max_intention_bytes, max_constant_bytes,
                                            allow_edges=True)
    packed_removals = _pack_graph_removals(removals, max_operations)
    prepared_bindings = (_prepare_rooted_bitmap_binding_inserts(
        binding_inserts, max_value_bytes=max_value_bytes, max_edits=max_operations, max_edit_bytes=max_total_bytes)
        if binding_inserts is not None else None)
    binding_count = len(binding_inserts) if binding_inserts is not None else 0
    if len(creations) + len(updates) + len(removals) + binding_count > max_operations:
        raise ValueError("Graph operation limit exceeded")
    if auto_split_node_updates:
        node_operations = [item for item in updates if item["op"] in ("intention", "activation")]
        other_operations = [item for item in updates if item["op"] not in (
            ("intention", "activation", "constant") if auto_split_constant_updates else ("intention", "activation"))]
        packed_node_updates = _pack_node_updates(node_operations, max_operations, max_intention_bytes)
        packed_updates = _pack_property_updates(other_operations, max_operations, 0, max_constant_bytes,
                                                allow_edges=True)
        if auto_split_constant_updates:
            packed_constants = _pack_constant_updates([item for item in updates if item["op"] == "constant"],
                                                       max_operations, max_constant_bytes)
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=_reserved_pages, max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
                      _gubid_directory=True)
    if auto_split_creations:
        if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
            raise ValueError("Invalid bitmap directory staged-page limit")
        with ExitStack() as resources:
            index_reservations = None
            def buffer(length):
                handle = _invoke(runtime, 6, 10, length)
                resources.callback(_invoke, runtime, 6, 17, handle)
                return handle

            private, directory, update_source, removal_source, totals, summary, created = (
                buffer(length) for length in (size, PAGE_SIZE, len(packed_updates), len(packed_removals), 16, 16, 16))
            source, edge_source = buffer(len(packed_logical_nodes)), buffer(len(packed_logical_edges))
            runtime.write_buffer(source, bytes(packed_logical_nodes))
            runtime.write_buffer(edge_source, bytes(packed_logical_edges))
            _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
            _rooted_catalog_tables(runtime, private, **validation)
            _invoke(runtime, 18, 4, private, 1, directory)
            for handle, data in ((update_source, packed_updates), (removal_source, packed_removals)):
                runtime.write_buffer(handle, bytes(data))
            directory_scoped = (_pair_output is not None or _initial_pairs is not None) and _index_output is not None
            if directory_scoped:
                sequence = max_directory_pages
            else:
                descriptors, _ = read_bitmap_directory_gubid(
                    runtime, private, _invoke(runtime, 70, 8, directory),
                    max_pages=max_directory_pages, max_ranges=max_ranges)
                sequence = buffer(len(descriptors))
                runtime.write_buffer(sequence, descriptors)
            if auto_split_node_updates:
                node_source = buffer(len(packed_node_updates))
                runtime.write_buffer(node_source, bytes(packed_node_updates))
                if auto_split_constant_updates:
                    constant_source = buffer(len(packed_constants))
                    runtime.write_buffer(constant_source, bytes(packed_constants))
                    arguments = (private, directory, table_count, source, node_source, constant_source,
                                 update_source, removal_source, max_operations, max_value_bytes, max_staged_pages,
                                 max_records, max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER),
                                 totals, summary, max_intention_bytes, max_constant_bytes, sequence, max_owned_pages,
                                 max_creation_splits, max_node_splits, max_constant_splits, created)
                    overflow_mode = int(allocate_overflow) + 2 * int(reclaim_overflow)
                    if prepared_bindings is not None:
                        logical_bindings = prepared_bindings[2] is True
                        mixed_bindings = prepared_bindings[2] == "mixed"
                        combined_indexes = _pair_output is not None and _index_output is not None
                        if combined_indexes:
                            binding_source, physical_bindings, binding_plan = _uniform_binding_input_buffers(
                                runtime, buffer, prepared_bindings, binding_inserts)
                        elif logical_bindings:
                            binding_source = buffer(len(prepared_bindings[0]))
                            runtime.write_buffer(binding_source, bytes(prepared_bindings[0]))
                        elif mixed_bindings:
                            binding_source, physical_bindings, binding_plan = _mixed_binding_input_buffers(
                                runtime, buffer, prepared_bindings[0])
                        else:
                            binding_source = _binding_insert_buffer(runtime, buffer, prepared_bindings,
                                                                   max_edits=max_operations,
                                                                   max_edit_bytes=max_total_bytes)
                        binding_arguments = (*arguments, max_owned_pages, overflow_mode,
                                             int(reclaim_removed_overflow), binding_source, max_binding_splits)
                        binding_arguments += (edge_source,)
                        if mixed_bindings or combined_indexes:
                            binding_arguments += (physical_bindings, binding_plan)
                        if _pair_output is None:
                            operation = 68 if mixed_bindings else 65 if logical_bindings else 60
                            count = _invoke(runtime, 79, operation, *binding_arguments)
                        elif combined_indexes:
                            index_arguments, index_reservations = _index_output()
                            count = _invoke(runtime, 80, 24, *binding_arguments, *index_arguments)
                        else:
                            pair_limit, before_pairs, after_pairs = _pair_output(
                                edge_count, sum(item["op"] == "remove_edge" for item in removals))
                            operation = 18 if mixed_bindings else 17 if logical_bindings else 13
                            count = _invoke(runtime, 80, operation,
                                            *binding_arguments, pair_limit, before_pairs, after_pairs)
                    elif _initial_pairs is not None:
                        index_arguments, index_reservations = _index_output()
                        count = _invoke(runtime, 80, 43, *arguments, max_owned_pages, overflow_mode,
                                        int(reclaim_removed_overflow), edge_source, *index_arguments, _initial_pairs)
                    elif _pair_output is None:
                        count = _invoke(runtime, 79, 61, *arguments, max_owned_pages, overflow_mode,
                                        int(reclaim_removed_overflow), edge_source)
                    elif _index_output is not None:
                        index_arguments, index_reservations = _index_output()
                        count = _invoke(runtime, 80, 25, *arguments, max_owned_pages, overflow_mode,
                                        int(reclaim_removed_overflow), edge_source, *index_arguments)
                    else:
                        pair_limit, before_pairs, after_pairs = _pair_output(
                            edge_count, sum(item["op"] == "remove_edge" for item in removals))
                        count = _invoke(runtime, 80, 14, *arguments, max_owned_pages, overflow_mode,
                                        int(reclaim_removed_overflow), edge_source,
                                        pair_limit, before_pairs, after_pairs)
                else:
                    overflow_mode = int(allocate_overflow) + 2 * int(reclaim_overflow)
                    arguments = (private, directory, table_count, source, node_source, update_source, removal_source,
                                 max_operations, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                                 ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                                 max_intention_bytes, max_constant_bytes, sequence,
                                 max_owned_pages, max_creation_splits, max_node_splits, created)
                    extra = (max_owned_pages, overflow_mode, int(reclaim_removed_overflow), edge_source)
                    if _initial_pairs is not None:
                        index_arguments, index_reservations = _index_output()
                        count = _invoke(runtime, 80, 41, *arguments, *extra, *index_arguments, _initial_pairs)
                    elif _pair_output is None:
                        count = _invoke(runtime, 79, 62, *arguments, *extra)
                    elif _index_output is not None:
                        index_arguments, index_reservations = _index_output()
                        count = _invoke(runtime, 80, 26, *arguments, *extra, *index_arguments)
                    else:
                        pair_limit, before_pairs, after_pairs = _pair_output(
                            edge_count, sum(item["op"] == "remove_edge" for item in removals))
                        count = _invoke(runtime, 80, 15, *arguments, *extra,
                                        pair_limit, before_pairs, after_pairs)
            else:
                arguments = (private, directory, table_count, source, update_source, removal_source,
                             max_operations, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                             ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                             max_intention_bytes, max_constant_bytes, sequence, max_owned_pages,
                             int(auto_compact_updates), int(allocate_overflow), int(reclaim_overflow),
                             int(reclaim_replaced_inline), int(reclaim_removed_overflow), max_update_compactions,
                             max_creation_splits, created, edge_source)
                if _initial_pairs is not None:
                    index_arguments, index_reservations = _index_output()
                    count = _invoke(runtime, 80, 39, *arguments, *index_arguments, _initial_pairs)
                elif _pair_output is None:
                    count = _invoke(runtime, 79, 63, *arguments)
                elif _index_output is not None:
                    index_arguments, index_reservations = _index_output()
                    count = _invoke(runtime, 80, 27, *arguments, *index_arguments)
                else:
                    pair_limit, before_pairs, after_pairs = _pair_output(
                        edge_count, sum(item["op"] == "remove_edge" for item in removals))
                    count = _invoke(runtime, 80, 16, *arguments, pair_limit, before_pairs, after_pairs)
            creation_data, removal_data = runtime.read_buffer(created, 16), runtime.read_buffer(summary, 16)
            created_nodes, created_edges = (int.from_bytes(creation_data[offset:offset + 8], "little")
                                            for offset in (0, 8))
            removed_nodes, removed_edges = (int.from_bytes(removal_data[offset:offset + 8], "little")
                                            for offset in (0, 8))
            outcome = {"created_nodes": created_nodes, "created_edges": created_edges, "updates": len(updates),
                       "removed_nodes": removed_nodes, "removed_edges": removed_edges,
                       "removed_bindings": len(removals) - removed_nodes - removed_edges}
            expected = {"created_nodes": node_count, "created_edges": edge_count, "updates": len(updates),
                        "removed_nodes": sum(item["op"] == "remove_node" for item in removals),
                        "removed_edges": sum(item["op"] == "remove_edge" for item in removals),
                        "removed_bindings": sum(item["op"] in ("remove_export", "remove_import")
                                                for item in removals)}
            if count != len(creations) + len(updates) + len(removals) + binding_count or outcome != expected:
                raise ValueError("Graph phase counts changed during staging")
            if prepared_bindings is not None:
                outcome["created_bindings"] = binding_count
            final_validation = validation if index_reservations is None else (
                validation | {"other_pages": index_reservations(private)})
            _rooted_catalog_tables(runtime, private, **final_validation)
            _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
            return outcome
    if allocate_creation_overflow:
        if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
            raise ValueError("Invalid bitmap directory staged-page limit")
        with ExitStack() as resources:
            def buffer(length):
                handle = _invoke(runtime, 6, 10, length)
                resources.callback(_invoke, runtime, 6, 17, handle)
                return handle

            ordered = packed_creations if auto_compact_creations else b""
            private, directory, nodes, edges, source, removal_source, totals, summary, selected, targets = (
                buffer(length) for length in (size, PAGE_SIZE, len(packed_nodes), len(packed_edges),
                                              len(packed_updates), len(packed_removals), 16, 16,
                                              len(packed_compactions), len(ordered)))
            _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
            _rooted_catalog_tables(runtime, private, **validation)
            if _invoke(runtime, 18, 3, private) > max_staged_pages:
                raise ValueError("Bitmap directory staged-page limit exceeded")
            _invoke(runtime, 18, 4, private, 1, directory)
            for handle, data in ((nodes, packed_nodes), (edges, packed_edges), (source, packed_updates),
                                 (removal_source, packed_removals), (selected, packed_compactions), (targets, ordered)):
                runtime.write_buffer(handle, bytes(data))
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            count = _invoke(runtime, 79, 1, private, directory, table_count, nodes, edges, source, removal_source,
                            max_operations, max_value_bytes, max_staged_pages, max_records, max_total_bytes,
                            ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary, max_intention_bytes,
                            max_constant_bytes, sequence, max_owned_pages, int(auto_compact_updates),
                            int(allocate_overflow), int(reclaim_overflow), int(reclaim_replaced_inline),
                            int(reclaim_removed_overflow), max_update_compactions, selected, targets,
                            2 if auto_compact_creations else int(bool(compactions)), max_compactions,
                            len(packed_nodes) + len(packed_edges))
            data = runtime.read_buffer(summary, 16)
            removed_nodes, removed_edges = int.from_bytes(data[:8], "little"), int.from_bytes(data[8:], "little")
            outcome = {"created_nodes": node_count, "created_edges": edge_count, "updates": len(updates),
                       "removed_nodes": removed_nodes, "removed_edges": removed_edges,
                       "removed_bindings": len(removals) - removed_nodes - removed_edges}
            expected = {"created_nodes": node_count, "created_edges": edge_count, "updates": len(updates),
                        "removed_nodes": sum(item["op"] == "remove_node" for item in removals),
                        "removed_edges": sum(item["op"] == "remove_edge" for item in removals),
                        "removed_bindings": sum(item["op"] in ("remove_export", "remove_import")
                                                for item in removals)}
            if count != len(creations) + len(updates) + len(removals) or outcome != expected:
                raise ValueError("Graph phase counts changed during staging")
            _rooted_catalog_tables(runtime, private, **validation)
            _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
            return outcome
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, creation_source, update_source, removal_source, totals, summary = (
            buffer(length) for length in (size, 4096, len(packed_creations), len(packed_updates),
                                           len(packed_removals), 16, 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        for handle, data in ((creation_source, packed_creations), (update_source, packed_updates),
                             (removal_source, packed_removals)):
            runtime.write_buffer(handle, bytes(data))
        if auto_compact_creations:
            operation = 90 if auto_compact_updates else 87
            inputs = (private, directory, table_count, creation_source, update_source, removal_source)
        elif packed_compactions or auto_compact_updates:
            compaction_source = buffer(len(packed_compactions))
            runtime.write_buffer(compaction_source, bytes(packed_compactions))
            operation = 91 if auto_compact_updates else 85
            inputs = (private, directory, table_count, compaction_source, creation_source,
                      update_source, removal_source, max_compactions)
        else:
            operation, inputs = 83, (private, directory, table_count, creation_source, update_source, removal_source)
        if reclaim_replaced_inline:
            operation = {83: 104, 85: 105, 87: 106, 90: 107, 91: 108}[operation]
        if reclaim_overflow or allocate_overflow or reclaim_removed_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory_gubid(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            extra = (sequence, max_owned_pages)
            if reclaim_removed_overflow:
                operation = ({85: 242, 105: 242, 87: 243, 106: 243,
                              90: 244, 107: 244, 91: 245, 108: 245}.get(operation) or
                             234 + 4 * allocate_overflow + 2 * reclaim_overflow + reclaim_replaced_inline)
            elif allocate_overflow:
                operation = ({83: 187, 104: 187, 85: 191, 105: 191, 87: 195, 106: 195,
                              90: 199, 107: 199, 91: 203, 108: 203}[operation] +
                             2 * reclaim_overflow + reclaim_replaced_inline)
            else:
                operation = {83: 131, 104: 132, 85: 133, 105: 134, 87: 135, 106: 136,
                             90: 137, 107: 138, 91: 139, 108: 140}[operation]
        else:
            extra = ()
        extra_limits = ((max_compactions, max_update_compactions)
                        if operation in (90, 107, 137, 138, 199, 200, 201, 202, 244)
                        else (max_update_compactions,) if operation in (91, 108, 139, 140, 203, 204, 205, 206, 245)
                        else (max_compactions,) if operation in (87, 106, 135, 136, 195, 196, 197, 198, 243)
                        else ())
        mode_flags = ((int(allocate_overflow), int(reclaim_overflow), int(reclaim_replaced_inline))
                      if operation in (242, 243, 244, 245) else ())
        count = _invoke(runtime, 68, operation, *inputs, max_operations, max_value_bytes, max_staged_pages, max_records,
                        max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals, summary,
                        max_intention_bytes, max_constant_bytes, *extra_limits, *extra, *mode_flags)
        data = runtime.read_buffer(summary, 16)
        removed_nodes, removed_edges = int.from_bytes(data[:8], "little"), int.from_bytes(data[8:], "little")
        outcome = {"created_nodes": node_count, "created_edges": edge_count, "updates": len(updates),
                   "removed_nodes": removed_nodes, "removed_edges": removed_edges,
                   "removed_bindings": len(removals) - removed_nodes - removed_edges}
        expected = {"created_nodes": node_count, "created_edges": edge_count, "updates": len(updates),
                    "removed_nodes": sum(item["op"] == "remove_node" for item in removals),
                    "removed_edges": sum(item["op"] == "remove_edge" for item in removals),
                    "removed_bindings": sum(item["op"] in ("remove_export", "remove_import") for item in removals)}
        if count != len(creations) + len(updates) + len(removals) or outcome != expected:
            raise ValueError("Graph phase counts changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return outcome


def _stage_rooted_bitmap_graph_updates_gubid_draft(
        runtime, write_set, packed, operation, expected_count, *, table_count, max_directory_pages,
        max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, max_compactions=0,
        reclaim_overflow=False, allocate_overflow=False):
    from .migration import LEAF_HEADER, PAGE_SIZE, ROUTING_CAPACITY

    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    validation = dict(table_count=table_count, other_pages=(), max_directory_pages=max_directory_pages,
                      max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    with ExitStack() as resources:
        def buffer(length):
            handle = _invoke(runtime, 6, 10, length)
            resources.callback(_invoke, runtime, 6, 17, handle)
            return handle

        private, directory, source, totals = (buffer(length) for length in (size, 4096, len(packed), 16))
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 18, 4, private, 1, directory)
        runtime.write_buffer(source, bytes(packed))
        if reclaim_overflow or allocate_overflow:
            head = _invoke(runtime, 70, 8, directory)
            descriptors, _ = read_bitmap_directory(
                runtime, private, head, max_pages=max_directory_pages, max_ranges=max_ranges)
            sequence = buffer(len(descriptors))
            runtime.write_buffer(sequence, descriptors)
            extra = (sequence, max_owned_pages)
        else:
            extra = ()
        count = _invoke(runtime, 68, operation, private, directory, table_count, source,
                        max_operations, max_value_bytes, max_staged_pages,
                        max_records, max_total_bytes, ROUTING_CAPACITY * (PAGE_SIZE - LEAF_HEADER), totals,
                        max_intention_bytes, max_constant_bytes,
                        *((max_compactions,) if operation in (88, 100, 123, 124, 171, 172, 173, 174) else ()), *extra)
        if count != expected_count:
            raise ValueError("Graph property update count changed during staging")
        _rooted_catalog_tables(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {"updates": count}


def _stage_rooted_bitmap_catalog_edits(runtime, write_set, edits, *, validator, validator_options, table_count,
                                       other_pages, max_directory_pages, max_ranges, max_file_pages,
                                       max_owned_pages, max_write_set_bytes, max_staged_pages,
                                       max_value_bytes, max_records, max_total_bytes, max_edits, max_edit_bytes):
    from .migration import MAX_INLINE

    if type(table_count) is not int or table_count not in (9, 10):
        raise ValueError("Invalid catalog table count")
    for number, name in ((max_edits, "edit limit"), (max_edit_bytes, "edit byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if not isinstance(edits, (list, tuple)) or len(edits) > max_edits:
        raise ValueError("Bitmap directory edit limit exceeded")
    total = 0
    for edit in edits:
        if not isinstance(edit, (list, tuple)) or not edit:
            raise ValueError("Invalid bitmap directory catalog edit")
        if edit[0] == "put" and len(edit) == 4:
            _, table, key, data = edit
            if (type(table) is not int or not 1 <= table <= table_count or
                    type(key) is not int or not 1 <= key < 2**63 or not isinstance(data, bytes)):
                raise ValueError("Invalid catalog record")
            total += len(data)
            if total > max_edit_bytes:
                raise ValueError("Bitmap directory edit byte limit exceeded")
            with ExitStack() as resources:
                record = _invoke(runtime, 6, 10, len(data))
                resources.callback(_invoke, runtime, 6, 17, record)
                if data:
                    runtime.write_buffer(record, data)
                _invoke(runtime, 68, 12, table_count, table, key, record)
        elif edit[0] == "delete" and len(edit) == 3:
            _, table, key = edit
            if (type(table) is not int or not 1 <= table <= table_count
                    or type(key) is not int or not 1 <= key < 2**63
                    or (table == 9 and key not in (1, 2))):
                raise ValueError("Invalid bitmap directory catalog delete")
        else:
            raise ValueError("Invalid bitmap directory catalog edit")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    if type(max_staged_pages) is not int or not 0 <= max_staged_pages < 2**63:
        raise ValueError("Invalid bitmap directory staged-page limit")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validation = dict(limits, table_count=table_count, max_value_bytes=max_value_bytes,
                      max_records=max_records, max_total_bytes=max_total_bytes)
    validation.update(validator_options)
    validator(runtime, write_set, **validation)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    options = dict(limits, max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        results = []
        for edit in edits:
            if edit[0] == "delete":
                results.append(delete_rooted_bitmap_value(
                    runtime, private, edit[1], edit[2], **options, reclaim_overflow=True))
            elif len(edit[3]) <= MAX_INLINE:
                inserted, _ = stage_rooted_bitmap_inline_auto(
                    runtime, private, edit[1], edit[2], edit[3], **options,
                    max_value_bytes=max_value_bytes, reclaim_overflow=True, _catalog_table=edit[1])
                results.append(inserted)
            else:
                inserted, _, _ = stage_rooted_bitmap_overflow_auto_split(
                    runtime, private, edit[1], edit[2], edit[3], **options,
                    max_value_bytes=max_value_bytes, reclaim_overflow=True, _catalog_table=edit[1])
                results.append(inserted)
        validator(runtime, private, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return results


def import_snapshot_to_rooted_bitmap_catalog(runtime, snapshot, write_set, *, profile="draft",
                                             other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                             max_owned_pages, max_write_set_bytes, max_staged_pages,
                                             max_value_bytes, max_records, max_total_bytes):
    """Stage a pinned SQLite snapshot into empty rooted catalog trees.

    The caller owns the snapshot, exclusive lock and stable staged view.
    Import is private until all records and the final catalog are verified.
    """
    from contextlib import closing
    from .catalog_interchange import decode_catalog_record
    from .migration import CatalogSnapshot, MAX_INLINE

    if not isinstance(snapshot, CatalogSnapshot):
        raise ValueError("A pinned catalog snapshot is required")
    if profile not in ("draft", "executable", "library"):
        raise ValueError("Invalid native catalog validation profile")
    for number, name in ((max_value_bytes, "value byte limit"), (max_records, "record limit"),
                         (max_total_bytes, "total byte limit"), (max_staged_pages, "staged-page limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    view = validate_rooted_bitmap_directory(runtime, write_set, **limits)
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    if _invoke(runtime, 18, 3, write_set) > max_staged_pages:
        raise ValueError("Bitmap directory staged-page limit exceeded")
    with ExitStack() as resources:
        directory = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, directory)
        _invoke(runtime, 18, 4, write_set, 1, directory)
        tables = [_invoke(runtime, 70, 5, directory, i) for i in range(view["table_count"])]
    if tables != list(range(1, snapshot.table_count + 1)):
        raise ValueError("Bitmap directory does not contain the required catalog tables")
    for table in tables:
        _scan_validated_rooted_bitmap_values(runtime, write_set, table, max_value_bytes=max_value_bytes,
                                              max_records=0, max_total_bytes=0)
    options = dict(limits, max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
                   max_value_bytes=max_value_bytes)
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        count, total, previous = 0, 0, (0, 0)
        with closing(snapshot.records()) as source:
            for table, key, data in source:
                decode_catalog_record(table, key, data, table_count=snapshot.table_count)
                if (table, key) <= previous:
                    raise ValueError("Catalog snapshot keys are not strictly ordered")
                previous = (table, key)
                if count >= max_records or len(data) > max_value_bytes:
                    raise ValueError("Bitmap directory snapshot record limit exceeded")
                count += 1
                total += len(data)
                if total > max_total_bytes:
                    raise ValueError("Bitmap directory snapshot byte limit exceeded")
                if len(data) <= MAX_INLINE:
                    inserted, _ = stage_rooted_bitmap_inline_auto(runtime, private, table, key, data, **options)
                else:
                    inserted, _, _ = stage_rooted_bitmap_overflow_auto_split(
                        runtime, private, table, key, data, **options)
                if inserted != 1:
                    raise ValueError("Catalog snapshot unexpectedly replaced a record")
        report = validate_rooted_bitmap_catalog(
            runtime, private, table_count=snapshot.table_count, profile=profile, **limits,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        with closing(_iter_validated_rooted_catalog_records(
                runtime, private, tables, max_value_bytes=max_value_bytes, max_records=max_records,
                max_total_bytes=max_total_bytes)) as actual:
            matched = snapshot.verify(actual)
        if matched != count or matched != report["record_count"]:
            raise ValueError("Rooted catalog record count changed during comparison")
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return report


def stage_rooted_bitmap_graph_batch(runtime, write_set, document, *, table_count, other_pages=(),
                                    max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                    max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                    max_total_bytes, max_operations, max_touched_rows, max_edits, max_edit_bytes):
    """Apply a graph-helper batch to a private rooted catalog write set.

    The exclusive lock, cache, view and reservations must remain stable.
    Final validation precedes replacement; journal commit remains separate.
    """
    import sqlite3
    from .helper import _apply_batch_connection, _validate_batch_document
    from .migration import _preflight
    from .native_catalog import _graph_touch_limit, _track_native_graph_changes, _tracked_native_graph_edits

    for number, name in ((max_operations, "operation limit"), (max_touched_rows, "touched-row limit"),
                         (max_edits, "edit limit"), (max_edit_bytes, "edit byte limit")):
        if type(number) is not int or not 0 <= number < 2**63:
            raise ValueError(f"Invalid bitmap directory {name}")
    _validate_batch_document(document, max_operations=max_operations)
    _graph_touch_limit(max_touched_rows)
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    with _rooted_catalog_connection(
            runtime, write_set, table_count=table_count, **limits,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes) as connection:
        _track_native_graph_changes(connection, max_touched_rows=max_touched_rows)
        try:
            graph = _apply_batch_connection(connection, document)
        except sqlite3.IntegrityError as error:
            if str(error) == "Native graph touched-row count exceeds limit":
                raise ValueError(str(error)) from error
            raise
        report = _preflight(connection, table_count=table_count, multi_bitmap=True)
        if report["issues"]:
            raise ValueError("; ".join(report["issues"]))
        changes = _tracked_native_graph_edits(connection, max_edits, table_count=table_count)
    edits = [(item["op"], item["table"], item["key"], item["data"]) if item["op"] == "put"
             else (item["op"], item["table"], item["key"]) for item in changes]
    profile = document.get("profile", "draft") if document.get("semantic", False) else "draft"
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        stage_rooted_bitmap_catalog_edits(
            runtime, private, edits, table_count=table_count, **limits,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_edits=max_edits, max_edit_bytes=max_edit_bytes)
        validate_rooted_bitmap_catalog(
            runtime, private, table_count=table_count, profile=profile, **limits,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return {"graph": graph, "changes": len(changes),
                "puts": sum(item["op"] == "put" for item in changes),
                "deletes": sum(item["op"] == "delete" for item in changes)}


def stage_rooted_bitmap_indexed_graph_batch(runtime, write_set, outgoing_root_page, incoming_root_page,
                                            document, *, table_count, max_children, max_scanned_edges,
                                            other_pages=(), max_directory_pages, max_ranges, max_file_pages,
                                            max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
                                            max_records, max_total_bytes, max_operations, max_touched_rows,
                                            max_edits, max_edit_bytes, batch_existing_index_leaves=False):
    """Stage graph edits and both caller-located indexes on one private write set.

    Validate initial and final graph/index parity. The exclusive view and all
    reservations must stay stable; publication and recovery remain separate.
    An unexpected failure during the final copy requires discarding the
    original write set. The optional GUBID batch mode supports first-leaf
    allocation, full-leaf splits and last-leaf retirement.
    """
    def stage_primary(private, reservations, pair_output, index_output):
        return stage_rooted_bitmap_graph_batch(
            runtime, private, document, table_count=table_count, other_pages=reservations,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations, max_touched_rows=max_touched_rows,
            max_edits=max_edits, max_edit_bytes=max_edit_bytes)

    return _stage_rooted_bitmap_indexed_graph_batch(
        runtime, write_set, outgoing_root_page, incoming_root_page, stage_primary,
        lambda: document.get("profile", "draft") if document.get("semantic", False) else "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, batch_existing_index_leaves=batch_existing_index_leaves)


def _stage_rooted_bitmap_indexed_graph_batch(runtime, write_set, outgoing_root_page, incoming_root_page,
                                             stage_primary, final_profile, *, table_count, max_children, max_scanned_edges,
                                             other_pages, max_directory_pages, max_ranges, max_file_pages,
                                             max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
                                             max_records, max_total_bytes, batch_existing_index_leaves,
                                             gubid_draft=False, defer_final_pair_capture=False):
    if type(batch_existing_index_leaves) is not bool:
        raise ValueError("Invalid existing-leaf index batch flag")
    if type(max_write_set_bytes) is not int or not 1 <= max_write_set_bytes < 2**63:
        raise ValueError("Invalid bitmap directory write-set byte limit")
    size = _invoke(runtime, 6, 11, write_set)
    if size > max_write_set_bytes:
        raise ValueError("Bitmap directory write-set byte limit exceeded")
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    catalog_limits = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                          max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    validator = (validate_rooted_bitmap_catalog_adjacency_gubid_draft if gubid_draft
                 else validate_rooted_bitmap_catalog_adjacency)
    initial = validator(
        runtime, write_set, outgoing_root_page, incoming_root_page, **limits, **catalog_limits)

    def keys(view, owner):
        with ExitStack() as resources:
            def buffer(length):
                handle = _invoke(runtime, 6, 10, length)
                resources.callback(_invoke, runtime, 6, 17, handle)
                return handle

            directory = buffer(4096)
            _invoke(runtime, 18, 4, view, 1, directory)
            roots = [_invoke(runtime, 70, 4, directory, table) for table in (3, 8, 9)]
            scratch = [buffer(length) for length in (4096, 4096, 4096, 32, 88, 56, 24, 32)]
            empty = [buffer(0) for _ in range(4)]
            count = _invoke(runtime, 77, 19, view, *roots, max_scanned_edges, 0, *empty, *scratch)
            if count > (2**63 - 1) // 72:
                raise ValueError("Rooted edge scan output exceeds limit")
            physical, rows, sort = (buffer(count * length) for length in (72, 40, 40))
            pairs = _invoke(runtime, 6, 10, count * 56)
            owner.callback(_invoke, runtime, 6, 17, pairs)
            actual = _invoke(runtime, 77, 19, view, *roots, max_scanned_edges, 1,
                             physical, rows, sort, pairs, *scratch)
            if actual != count:
                raise ValueError("Rooted edge view changed during scan")
            return pairs

    def changes(before, after, owner):
        with ExitStack() as resources:
            def buffer(length):
                handle = _invoke(runtime, 6, 10, length)
                resources.callback(_invoke, runtime, 6, 17, handle)
                return handle

            summary = buffer(32)
            empty = [buffer(0) for _ in range(8)]
            _invoke(runtime, 77, 23, before, after, max_scanned_edges, 0, summary, *empty)
            raw_counts = runtime.read_buffer(summary, 32)
            counts = [int.from_bytes(raw_counts[offset:offset + 8], "little") for offset in range(0, 32, 8)]
            lengths = (24, 24, 32, 32)
            outputs = []
            for count, length in zip(counts, lengths):
                output = _invoke(runtime, 6, 10, count * length)
                (owner if batch_existing_index_leaves else resources).callback(_invoke, runtime, 6, 17, output)
                outputs.append(output)
            workspaces = [buffer(count * length) for count, length in zip(counts, lengths)]
            _invoke(runtime, 77, 23, before, after, max_scanned_edges, 1, summary, *outputs, *workspaces)
            if runtime.read_buffer(summary, 32) != raw_counts:
                raise ValueError("Rooted edge changes changed during collection")
            results = []
            for output, count, length in zip(outputs, counts, lengths):
                if not batch_existing_index_leaves:
                    data = runtime.read_buffer(output, count * length)
                    results.append([data[offset:offset + length] for offset in range(0, len(data), length)])
            return (outputs if batch_existing_index_leaves else results), counts

    with ExitStack() as resources:
        before = None if gubid_draft else keys(write_set, resources)
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        index_pages = _collect_rooted_bitmap_index_reservations_gubid(
            runtime, private, outgoing_root_page, incoming_root_page, max_children=max_children,
            max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
        reservations = (*other_pages, *index_pages)
        collected, combined_summaries = [], []

        def pair_output(created, removed):
            nonlocal before
            if before is None:
                before = _invoke(runtime, 6, 10, initial["edges"] * 56)
                resources.callback(_invoke, runtime, 6, 17, before)
            before_size = _invoke(runtime, 6, 11, before)
            if before_size % 56:
                raise ValueError("Invalid rooted edge pair stream")
            count = before_size // 56 + created - removed
            if not 0 <= count <= min(max_scanned_edges, (2**63 - 1) // 72):
                raise ValueError("Rooted edge scan output exceeds limit")
            pairs = _invoke(runtime, 6, 10, count * 56)
            resources.callback(_invoke, runtime, 6, 17, pairs)
            collected.append(pairs)
            return max_scanned_edges, before, pairs

        def index_output():
            summary = _invoke(runtime, 6, 10, 32)
            resources.callback(_invoke, runtime, 6, 17, summary)
            combined_summaries.append(summary)

            def updated_reservations(view):
                index_pages = _collect_rooted_bitmap_index_reservations_gubid(
                    runtime, view, outgoing_root_page, incoming_root_page, max_children=max_children,
                    max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
                return (*other_pages, *index_pages)

            return (max_scanned_edges, outgoing_root_page, incoming_root_page, max_children,
                    max_staged_pages, max_ranges, summary), \
                updated_reservations

        graph = stage_primary(private, reservations, pair_output if gubid_draft else None,
                              index_output if gubid_draft else None)
        after = collected[0] if collected else None
        if not gubid_draft:
            after = keys(private, resources)
        if combined_summaries:
            data = runtime.read_buffer(combined_summaries[0], 32)
            counts = [int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, 32, 8)]
        elif gubid_draft:
            with ExitStack() as batch:
                def buffer(length):
                    handle = _invoke(runtime, 6, 10, length)
                    batch.callback(_invoke, runtime, 6, 17, handle)
                    return handle

                directory, summary = buffer(4096), buffer(32)
                _invoke(runtime, 18, 4, private, 1, directory)
                descriptors, _ = read_bitmap_directory_gubid(
                    runtime, private, _invoke(runtime, 70, 8, directory),
                    max_pages=max_directory_pages, max_ranges=max_ranges)
                sequence = buffer(len(descriptors))
                runtime.write_buffer(sequence, descriptors)
                ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
                batch.callback(_invoke, runtime, 7, 10, ids)
                if defer_final_pair_capture:
                    count = _invoke(runtime, 80, 35, private, directory, outgoing_root_page, incoming_root_page,
                                    before, after, max_scanned_edges, max_children, max_staged_pages,
                                    sequence, ids, summary)
                else:
                    count = _invoke(runtime, 80, 2, private, outgoing_root_page, incoming_root_page,
                                    before, after, max_scanned_edges, max_children, max_staged_pages,
                                    sequence, ids, summary)
                data = runtime.read_buffer(summary, 32)
                counts = [int.from_bytes(data[offset:offset + 8], "little") for offset in range(0, 32, 8)]
                if count != sum(counts):
                    raise ValueError("Adjacency batch edit count changed during staging")
        else:
            streams, counts = changes(before, after, resources)
        if batch_existing_index_leaves and not gubid_draft:
            count = sum(counts)
            if count >= 2**63:
                raise ValueError("Adjacency batch edit count exceeds limit")
            if count:
                with ExitStack() as batch:
                    def buffer(length):
                        handle = _invoke(runtime, 6, 10, length)
                        batch.callback(_invoke, runtime, 6, 17, handle)
                        return handle

                    scratch = [buffer(length) for length in
                               (4096, 4096, 24, 24, 24, 24, 32, 32, 32, 32, 16, 8192, 8, 4096)]
                    directory = buffer(4096)
                    _invoke(runtime, 18, 4, private, 1, directory)
                    descriptors, _ = read_bitmap_directory_gubid(
                        runtime, private, _invoke(runtime, 70, 8, directory),
                        max_pages=max_directory_pages, max_ranges=max_ranges)
                    sequence, descriptor = buffer(len(descriptors)), buffer(32)
                    runtime.write_buffer(sequence, descriptors)
                    ids = _invoke(runtime, 7, 1, len(descriptors) // 32)
                    batch.callback(_invoke, runtime, 7, 10, ids)
                    retirement = [buffer(length) for length in (4096, 24, 32, 4096, 4096, 8, 4096)]
                    empty, new_leaf = buffer(0), buffer(4096)
                    if _invoke(runtime, 77, 33, private, outgoing_root_page, incoming_root_page,
                               *streams, count, max_children, max_staged_pages, *scratch,
                               sequence, descriptor, ids, *retirement, empty, new_leaf) != count:
                        raise ValueError("Adjacency batch edit count changed during staging")
        elif not gubid_draft:
            for root_page, other_root, deleted_keys, inserted_keys in (
                    (outgoing_root_page, incoming_root_page, streams[0], streams[1]),
                    (incoming_root_page, outgoing_root_page, streams[2], streams[3])):
                _, other_leaves = _read_rooted_bitmap_adjacency_tree_pages(
                    runtime, private, other_root, max_children=max_children, max_file_pages=max_file_pages)
                index_limits = limits | {"other_pages": (*other_pages, other_root, *other_leaves)}
                for key in deleted_keys:
                    deleted, _ = delete_rooted_bitmap_adjacency_key(
                        runtime, private, root_page, key, max_children=max_children, **index_limits,
                        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
                    if not deleted:
                        raise ValueError("Adjacency index is missing a deleted key")
                for key in inserted_keys:
                    inserted, _ = insert_rooted_bitmap_adjacency_key(
                        runtime, private, root_page, key, max_children=max_children, **index_limits,
                        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages)
                    if not inserted:
                        raise ValueError("Adjacency index already contains a new key")
        profile = final_profile()
        if gubid_draft and profile != "draft":
            raise ValueError("Native catalog validation only supports the draft profile")
        validator(runtime, private, outgoing_root_page, incoming_root_page,
                  **({} if gubid_draft else {"profile": profile}), **limits, **catalog_limits)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
    return {**graph, "outgoing_changes": counts[0] + counts[1],
            "incoming_changes": counts[2] + counts[3]}


def stage_rooted_bitmap_indexed_remove_auto_identity_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, removals, creations, *,
        table_count, max_children, max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, auto_split_creations=False, max_creation_splits=0,
        allocate_creation_overflow=False, reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0,
        post_creation_updates=None, max_intention_bytes=0, max_constant_bytes=0,
        allocate_update_overflow=False, reclaim_update_overflow=False, auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0):
    """Stage removals, post-removal automatic identities and both indexes privately.

    All graph phases must be valid. Optional creation-edge aliases are returned
    in the graph result; node and edge alias namespaces are separate. Optional
    updates and binding inserts can reference created aliases and share the
    operation budget. Keep the exclusive view and complete reservations stable;
    this does not publish. Discard the original after a failed final copy.
    """
    def stage_primary(private, reservations, pair_output, index_output):
        outcome = stage_rooted_bitmap_remove_auto_identity_gubid_draft(
            runtime, private, removals, creations, table_count=table_count,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations,
            auto_split_creations=auto_split_creations, max_creation_splits=max_creation_splits,
            allocate_creation_overflow=allocate_creation_overflow, reclaim_removed_overflow=reclaim_removed_overflow,
            binding_inserts=binding_inserts, max_binding_splits=max_binding_splits,
            post_creation_updates=post_creation_updates, max_intention_bytes=max_intention_bytes,
            max_constant_bytes=max_constant_bytes, allocate_update_overflow=allocate_update_overflow,
            reclaim_update_overflow=reclaim_update_overflow, auto_split_node_updates=auto_split_node_updates,
            max_node_splits=max_node_splits, auto_split_constant_updates=auto_split_constant_updates,
            max_constant_splits=max_constant_splits,
            _reserved_pages=reservations, _pair_output=pair_output, _index_output=index_output)
        return {"graph": outcome}

    return _stage_rooted_bitmap_indexed_graph_batch(
        runtime, write_set, outgoing_root_page, incoming_root_page, stage_primary, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, batch_existing_index_leaves=True, gubid_draft=True,
        defer_final_pair_capture=True)


def stage_rooted_bitmap_indexed_remove_create_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, removals, creations, *,
        table_count, max_children, max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes,
        max_records, max_total_bytes, max_operations, auto_split_creations=False, max_creation_splits=0,
        allocate_creation_overflow=False, reclaim_removed_overflow=False):
    """Stage removals, creations and both indexes together on a private draft.

    Both graph phases must be valid. Optional graph creation splitting is
    bounded, with optional creation overflow allocation and removed overflow
    reclamation. This path does not publish. Hold the exclusive view and
    complete reservations stable; discard the original after a failed final
    copy.
    """
    def stage_primary(private, reservations, pair_output, index_output):
        outcome = stage_rooted_bitmap_remove_create_gubid_draft(
            runtime, private, removals, creations, table_count=table_count,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations,
            auto_split_creations=auto_split_creations, max_creation_splits=max_creation_splits,
            allocate_creation_overflow=allocate_creation_overflow, reclaim_removed_overflow=reclaim_removed_overflow,
            _reserved_pages=reservations, _index_output=index_output)
        return {"graph": outcome}

    return _stage_rooted_bitmap_indexed_graph_batch(
        runtime, write_set, outgoing_root_page, incoming_root_page, stage_primary, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, batch_existing_index_leaves=True, gubid_draft=True)


def stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, creations, updates, removals, *,
        table_count, max_children, max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, max_creation_splits,
        max_node_splits, max_constant_splits, allocate_creation_overflow=False,
        allocate_update_overflow=False, reclaim_update_overflow=False, reclaim_removed_overflow=False,
        binding_inserts=None, max_binding_splits=0):
    """Stage explicit GUBID graph phases and both indexes on one private draft.

    Every graph phase must leave a valid draft. Index parity is checked before
    and after all phases; indexes are transiently stale only on private copies.
    Caller keeps the exclusive view and complete external reservations stable.
    Update overflow allocation and reclamation are separately opt-in and can
    be combined with node and constant splitting. Removal reclamation is
    separately selectable. Optional physical binding inserts are included in
    the shared operation limit and have a separate split limit.
    This does not publish; discard the original after a final-copy failure.
    """
    if any(type(flag) is not bool for flag in
           (allocate_update_overflow, reclaim_update_overflow, reclaim_removed_overflow)):
        raise ValueError("Invalid indexed graph overflow flag")
    split_updates = max_node_splits != 0 or max_constant_splits != 0
    update_overflow_mode = allocate_update_overflow or reclaim_update_overflow
    overflow_mode = update_overflow_mode or (reclaim_removed_overflow and not split_updates)
    split_node_overflow = binding_inserts is not None or (update_overflow_mode and split_updates)

    def stage_primary(private, reservations, pair_output, index_output):
        outcome = stage_rooted_bitmap_create_edit_remove_gubid_draft(
            runtime, private, creations, updates, removals, table_count=table_count,
            max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
            max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
            max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
            max_total_bytes=max_total_bytes, max_operations=max_operations, max_intention_bytes=max_intention_bytes,
            max_constant_bytes=max_constant_bytes, auto_split_creations=True, max_creation_splits=max_creation_splits,
            auto_split_node_updates=split_node_overflow or not overflow_mode, max_node_splits=max_node_splits,
            auto_split_constant_updates=(binding_inserts is not None or not overflow_mode or
                                         (update_overflow_mode and max_constant_splits != 0)),
            max_constant_splits=max_constant_splits,
            allocate_creation_overflow=allocate_creation_overflow, allocate_overflow=allocate_update_overflow,
            reclaim_overflow=reclaim_update_overflow, reclaim_removed_overflow=reclaim_removed_overflow,
            binding_inserts=binding_inserts, max_binding_splits=max_binding_splits,
            _reserved_pages=reservations,
            _pair_output=pair_output, _index_output=index_output)
        return {"graph": outcome}

    return _stage_rooted_bitmap_indexed_graph_batch(
        runtime, write_set, outgoing_root_page, incoming_root_page, stage_primary, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, batch_existing_index_leaves=True, gubid_draft=True)


def stage_rooted_bitmap_indexed_auto_node_batch_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, operations, *, table_count, max_children,
        max_scanned_edges, other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations,
        max_creation_splits, allocate_creation_overflow=False):
    """Stage an indexed creation draft with planned node IDs and aliases.

    Edge IDs remain explicit. The caller supplies complete external reservations
    and retains the exclusive view; this does not publish. Discard the original
    after an unexpected final-copy failure.
    """
    limits = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                  other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
                  max_records=max_records, max_total_bytes=max_total_bytes)
    creations, aliases = _prepare_auto_node_creations(
        runtime, write_set, operations, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations,
        _indexed=(outgoing_root_page, incoming_root_page, max_children, max_scanned_edges))
    result = stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, creations, [], [], **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, max_operations=max_operations,
        max_intention_bytes=0, max_constant_bytes=0, max_creation_splits=max_creation_splits,
        max_node_splits=0, max_constant_splits=0, allocate_creation_overflow=allocate_creation_overflow)
    return {**result, "aliases": aliases}


def stage_rooted_bitmap_indexed_auto_identity_batch_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, operations, *, table_count, max_children,
        max_scanned_edges, other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations,
        max_creation_splits, allocate_creation_overflow=False):
    """Stage indexed creations with planned node and edge IDs on a private draft.

    Requires a stable exclusive view and complete external reservations.
    This does not publish; discard the original after an unexpected final-copy
    failure. Edge-ID exhaustion fails without random fallback.
    """
    limits = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                  other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
                  max_records=max_records, max_total_bytes=max_total_bytes)
    creations, aliases, edge_ids = _prepare_auto_graph_creations(
        runtime, write_set, operations, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations,
        _indexed=(outgoing_root_page, incoming_root_page, max_children, max_scanned_edges))
    result = stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, creations, [], [], **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, max_operations=max_operations,
        max_intention_bytes=0, max_constant_bytes=0, max_creation_splits=max_creation_splits,
        max_node_splits=0, max_constant_splits=0, allocate_creation_overflow=allocate_creation_overflow)
    return {**result, "aliases": aliases, "edge_ids": edge_ids}


def stage_rooted_bitmap_indexed_auto_identity_phases_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, creations, updates, removals, *,
        table_count, max_children, max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
        max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
        max_total_bytes, max_operations, max_intention_bytes, max_constant_bytes, max_creation_splits,
        max_node_splits, max_constant_splits, allocate_creation_overflow=False, allocate_update_overflow=False,
        reclaim_update_overflow=False, reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0):
    """Stage indexed auto-identity graph phases on a private draft.

    Creation-node and creation-edge aliases may be used in later references;
    logical binding insertions can use node aliases. Every phase must be valid.
    Keep the exclusive
    view and reservations stable; this does not publish. Discard the original
    after an unexpected final-copy failure. Edge exhaustion fails closed.
    """
    _validate_auto_graph_phase_operation_limit(creations, updates, removals, binding_inserts, max_operations)
    limits = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                  other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes,
                  max_records=max_records, max_total_bytes=max_total_bytes)
    creation_references = []
    normalized, aliases, edge_ids, edge_aliases = _prepare_auto_phase_creations(
        runtime, write_set, creations, table_count=table_count, other_pages=other_pages,
        max_directory_pages=max_directory_pages, max_ranges=max_ranges, max_file_pages=max_file_pages,
        max_owned_pages=max_owned_pages, max_value_bytes=max_value_bytes, max_records=max_records,
        max_total_bytes=max_total_bytes, max_operations=max_operations, _node_references=creation_references,
        _indexed=(outgoing_root_page, incoming_root_page, max_children, max_scanned_edges))
    resolved_updates, resolved_removals, resolved_bindings = _resolve_auto_graph_aliases(
        runtime, updates, removals, binding_inserts, aliases, edge_aliases, max_operations=max_operations,
        _creation_references=creation_references)
    result = stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft(
        runtime, write_set, outgoing_root_page, incoming_root_page, normalized, resolved_updates, resolved_removals,
        **limits, max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_operations=max_operations, max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
        max_creation_splits=max_creation_splits, max_node_splits=max_node_splits,
        max_constant_splits=max_constant_splits, allocate_creation_overflow=allocate_creation_overflow,
        allocate_update_overflow=allocate_update_overflow, reclaim_update_overflow=reclaim_update_overflow,
        reclaim_removed_overflow=reclaim_removed_overflow, binding_inserts=resolved_bindings,
        max_binding_splits=max_binding_splits)
    return {**result, "aliases": aliases, "edge_ids": edge_ids, "edge_aliases": edge_aliases}


def stage_discoverable_rooted_bitmap_graph_batch(runtime, write_set, document, *, table_count, max_children,
                                                 max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
                                                 max_file_pages, max_owned_pages, max_write_set_bytes,
                                                 max_staged_pages, max_value_bytes, max_records, max_total_bytes,
                                                 max_operations, max_touched_rows, max_edits, max_edit_bytes,
                                                 batch_existing_index_leaves=False):
    """Stage version 3 graph edits and discovered indexes together privately.

    Requires a stable exclusive view and complete external reservations.
    Publication is separate; discard the original after an unexpected final
    copy failure. Optional existing-leaf batching has the same insertion
    restrictions as the explicit-root wrapper.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_graph_batch(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], document,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes, max_operations=max_operations,
            max_touched_rows=max_touched_rows, max_edits=max_edits, max_edit_bytes=max_edit_bytes,
            batch_existing_index_leaves=batch_existing_index_leaves)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected,
        lambda: document.get("profile", "draft") if document.get("semantic", False) else "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)


def _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, final_profile, *, table_count, max_children, max_scanned_edges,
        other_pages, max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_write_set_bytes, max_value_bytes, max_records, max_total_bytes, gubid_draft=False):
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validation = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                      max_write_set_bytes=max_write_set_bytes, max_value_bytes=max_value_bytes,
                      max_records=max_records, max_total_bytes=max_total_bytes)
    validator = (validate_discovered_rooted_bitmap_catalog_gubid_draft if gubid_draft
                 else validate_discovered_rooted_bitmap_catalog)
    metadata = validator(runtime, write_set, **limits, **validation)["metadata"]
    if metadata["version"] != 3 or metadata["manifest_page"] is None:
        raise ValueError("A version 3 indexed catalog is required")
    size = _invoke(runtime, 6, 11, write_set)
    with ExitStack() as resources:
        private = _invoke(runtime, 6, 10, size)
        resources.callback(_invoke, runtime, 6, 17, private)
        source = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, source)
        directory = _invoke(runtime, 6, 10, 4096)
        resources.callback(_invoke, runtime, 6, 17, directory)
        _invoke(runtime, 6, 15, write_set, 0, private, 0, size)
        _stage_legacy_root_projection(runtime, private)
        graph = stage_projected(private, metadata)
        _invoke(runtime, 18, 4, private, 1, source)
        _invoke(runtime, 76, 12, source, directory)
        _invoke(runtime, 76, 11, directory, metadata["manifest_page"])
        _invoke(runtime, 18, 5, private, 1, directory)
        profile = final_profile()
        if gubid_draft and profile != "draft":
            raise ValueError("Native catalog validation only supports the draft profile")
        validator(runtime, private, **({} if gubid_draft else {"profile": profile}), **limits, **validation)
        _invoke(runtime, 6, 15, private, 0, write_set, 0, size)
        return graph


def stage_discoverable_rooted_bitmap_remove_auto_identity_gubid_draft(
        runtime, write_set, removals, creations, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes,
        max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations,
        auto_split_creations=False, max_creation_splits=0, allocate_creation_overflow=False,
        reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0,
        post_creation_updates=None, max_intention_bytes=0, max_constant_bytes=0,
        allocate_update_overflow=False, reclaim_update_overflow=False, auto_split_node_updates=False, max_node_splits=0,
        auto_split_constant_updates=False, max_constant_splits=0):
    """Stage removals and post-removal identities with discovered indexes privately.

    All graph phases must be valid. Optional creation-edge aliases are returned
    in the graph result; node and edge alias namespaces are separate. Optional
    updates and binding inserts can reference created aliases and share the
    operation budget. Keep the exclusive view and complete reservations stable;
    this does not publish. Discard the original after a failed final copy.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_remove_auto_identity_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], removals, creations,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_operations=max_operations, auto_split_creations=auto_split_creations,
            max_creation_splits=max_creation_splits, allocate_creation_overflow=allocate_creation_overflow,
            reclaim_removed_overflow=reclaim_removed_overflow, binding_inserts=binding_inserts,
            max_binding_splits=max_binding_splits, post_creation_updates=post_creation_updates,
            max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
            allocate_update_overflow=allocate_update_overflow, reclaim_update_overflow=reclaim_update_overflow,
            auto_split_node_updates=auto_split_node_updates, max_node_splits=max_node_splits,
            auto_split_constant_updates=auto_split_constant_updates, max_constant_splits=max_constant_splits)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def stage_discoverable_rooted_bitmap_remove_create_gubid_draft(
        runtime, write_set, removals, creations, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes,
        max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations,
        auto_split_creations=False, max_creation_splits=0, allocate_creation_overflow=False,
        reclaim_removed_overflow=False):
    """Stage removals, creations and discovered indexes on a private draft.

    Both graph phases must be valid. Requires a stable exclusive view and
    complete external reservations; discard the original after a failed final
    copy. Optional graph creation splitting and overflow operations are
    bounded; this does not publish.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_remove_create_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], removals, creations,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_operations=max_operations, auto_split_creations=auto_split_creations,
            max_creation_splits=max_creation_splits, allocate_creation_overflow=allocate_creation_overflow,
            reclaim_removed_overflow=reclaim_removed_overflow)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def stage_discoverable_rooted_bitmap_create_edit_remove_gubid_draft(
        runtime, write_set, creations, updates, removals, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes,
        max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations, max_intention_bytes,
        max_constant_bytes, max_creation_splits, max_node_splits, max_constant_splits,
        allocate_creation_overflow=False, allocate_update_overflow=False, reclaim_update_overflow=False,
        reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0):
    """Stage explicit GUBID graph phases and discovered indexes on a private draft.

    Requires a stable exclusive view, complete external reservations and valid
    intermediate graph phases. Publication is separate; discard the original
    after an unexpected final-copy failure.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_create_edit_remove_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], creations, updates, removals,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes, max_operations=max_operations,
            max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
            max_creation_splits=max_creation_splits, max_node_splits=max_node_splits,
            max_constant_splits=max_constant_splits, allocate_creation_overflow=allocate_creation_overflow,
            allocate_update_overflow=allocate_update_overflow, reclaim_update_overflow=reclaim_update_overflow,
            reclaim_removed_overflow=reclaim_removed_overflow, binding_inserts=binding_inserts,
            max_binding_splits=max_binding_splits)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def stage_discoverable_rooted_bitmap_auto_node_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, max_creation_splits, allocate_creation_overflow=False):
    """Stage auto-node creations and discovered indexes on a private draft.

    Requires a stable exclusive view and complete external reservations.
    Edge IDs remain explicit. This does not publish; discard the original
    after an unexpected final-copy failure.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_auto_node_batch_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], operations,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_operations=max_operations, max_creation_splits=max_creation_splits,
            allocate_creation_overflow=allocate_creation_overflow)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def stage_discoverable_rooted_bitmap_auto_identity_batch_gubid_draft(
        runtime, write_set, operations, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
        max_write_set_bytes, max_staged_pages, max_value_bytes, max_records, max_total_bytes,
        max_operations, max_creation_splits, allocate_creation_overflow=False):
    """Stage auto-identity creations and discovered indexes on a private draft.

    Requires a stable exclusive view and complete external reservations.
    This does not publish; discard the original after an unexpected final-copy
    failure. Edge-ID exhaustion fails without random fallback.
    """
    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_auto_identity_batch_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], operations,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
            max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
            max_operations=max_operations, max_creation_splits=max_creation_splits,
            allocate_creation_overflow=allocate_creation_overflow)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def stage_discoverable_rooted_bitmap_auto_identity_phases_gubid_draft(
        runtime, write_set, creations, updates, removals, *, table_count, max_children, max_scanned_edges,
        other_pages=(), max_directory_pages, max_ranges, max_file_pages, max_owned_pages, max_write_set_bytes,
        max_staged_pages, max_value_bytes, max_records, max_total_bytes, max_operations, max_intention_bytes,
        max_constant_bytes, max_creation_splits, max_node_splits, max_constant_splits,
        allocate_creation_overflow=False, allocate_update_overflow=False, reclaim_update_overflow=False,
        reclaim_removed_overflow=False, binding_inserts=None, max_binding_splits=0):
    """Stage auto-identity graph phases and discovered indexes on a private draft.

    Requires a stable exclusive view, complete external reservations and valid
    intermediate phases. Separate creation-edge aliases may be used in later
    edge updates or removals. This does not publish; discard the original after
    an unexpected final-copy failure. Edge exhaustion fails closed.
    """
    _validate_auto_graph_phase_operation_limit(creations, updates, removals, binding_inserts, max_operations)

    def stage_projected(private, metadata):
        return stage_rooted_bitmap_indexed_auto_identity_phases_gubid_draft(
            runtime, private, metadata["outgoing_root"], metadata["incoming_root"], creations, updates, removals,
            table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
            other_pages=(*other_pages, metadata["manifest_page"]), max_directory_pages=max_directory_pages,
            max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages,
            max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
            max_records=max_records, max_total_bytes=max_total_bytes, max_operations=max_operations,
            max_intention_bytes=max_intention_bytes, max_constant_bytes=max_constant_bytes,
            max_creation_splits=max_creation_splits, max_node_splits=max_node_splits,
            max_constant_splits=max_constant_splits, allocate_creation_overflow=allocate_creation_overflow,
            allocate_update_overflow=allocate_update_overflow, reclaim_update_overflow=reclaim_update_overflow,
            reclaim_removed_overflow=reclaim_removed_overflow, binding_inserts=binding_inserts,
            max_binding_splits=max_binding_splits)

    return _stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, stage_projected, lambda: "draft",
        table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
        other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
        max_file_pages=max_file_pages, max_owned_pages=max_owned_pages, max_write_set_bytes=max_write_set_bytes,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes, gubid_draft=True)


def apply_discoverable_rooted_bitmap_graph_batch(runtime, write_set, document, journal, transaction, *,
                                                 directory_path, database_name, temporary_name, journal_name,
                                                 table_count, max_children, max_scanned_edges, other_pages=(),
                                                 max_directory_pages, max_ranges, max_file_pages, max_owned_pages,
                                                 max_write_set_bytes, max_staged_pages, max_value_bytes, max_records,
                                                 max_total_bytes, max_operations, max_touched_rows, max_edits,
                                                 max_edit_bytes, batch_existing_index_leaves=False):
    """Stage and journal discovered indexed graph edits under one stable lock.

    Stage failures before replacement preserve the original write set; commit
    failures may require exact-journal recovery. Windows publication is
    unsupported and rejected before staging.
    """
    from .native_catalog import _catalog_names, _require_posix_publication

    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _catalog_names(directory_path, (database_name, temporary_name, journal_name))
    _require_posix_publication()
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    validation = dict(table_count=table_count, max_children=max_children, max_scanned_edges=max_scanned_edges,
                      max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
                      max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    graph = stage_discoverable_rooted_bitmap_graph_batch(
        runtime, write_set, document, **limits, **validation, max_operations=max_operations,
        max_touched_rows=max_touched_rows, max_edits=max_edits, max_edit_bytes=max_edit_bytes,
        batch_existing_index_leaves=batch_existing_index_leaves)
    profile = document.get("profile", "draft") if document.get("semantic", False) else "draft"
    committed = commit_discoverable_rooted_bitmap_catalog(
        runtime, write_set, journal, transaction, directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, profile=profile, **limits, **validation)
    return {**graph, "committed_pages": committed}


def apply_rooted_bitmap_indexed_graph_batch(runtime, write_set, outgoing_root_page, incoming_root_page,
                                            document, journal, transaction, *, directory_path, database_name,
                                            temporary_name, journal_name, table_count, max_children,
                                            max_scanned_edges, other_pages=(), max_directory_pages, max_ranges,
                                            max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                                            max_value_bytes, max_records, max_total_bytes, max_operations,
                                            max_touched_rows, max_edits, max_edit_bytes,
                                            batch_existing_index_leaves=False):
    """Stage indexed graph edits and journal the validated final catalog.

    The exclusive view and complete reservations must remain stable.
    Stage failures before replacement preserve the original write set; commit
    failures can leave a staged or partially published outcome requiring the
    exact-journal recovery procedure.
    """
    from .native_catalog import _catalog_names, _require_posix_publication

    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _catalog_names(directory_path, (database_name, temporary_name, journal_name))
    _require_posix_publication()
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages, max_ranges=max_ranges,
                  max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    graph = stage_rooted_bitmap_indexed_graph_batch(
        runtime, write_set, outgoing_root_page, incoming_root_page, document, table_count=table_count,
        max_children=max_children, max_scanned_edges=max_scanned_edges, **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_operations=max_operations, max_touched_rows=max_touched_rows, max_edits=max_edits,
        max_edit_bytes=max_edit_bytes, batch_existing_index_leaves=batch_existing_index_leaves)
    profile = document.get("profile", "draft") if document.get("semantic", False) else "draft"
    committed = commit_rooted_bitmap_indexed_catalog(
        runtime, write_set, outgoing_root_page, incoming_root_page, journal, transaction,
        directory_path=directory_path, database_name=database_name, temporary_name=temporary_name,
        journal_name=journal_name, table_count=table_count, max_children=max_children,
        max_scanned_edges=max_scanned_edges, profile=profile, **limits, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes)
    return {**graph, "committed_pages": committed}


def apply_rooted_bitmap_graph_batch(runtime, write_set, document, journal, transaction, *,
                                    directory_path, database_name, temporary_name, journal_name,
                                    table_count, other_pages=(), max_directory_pages, max_ranges,
                                    max_file_pages, max_owned_pages, max_write_set_bytes, max_staged_pages,
                                    max_value_bytes, max_records, max_total_bytes, max_operations,
                                    max_touched_rows, max_edits, max_edit_bytes):
    """Stage a graph batch and journal its validated final rooted catalog.

    Stage failures before replacement leave the write set unchanged. After
    staging succeeds, a commit failure may change the set or file and require
    exact-journal recovery; retain the exclusive lock and stable view.
    """
    if type(transaction) is not int or not 1 <= transaction < 2**63:
        raise ValueError("Transaction must be a positive int64")
    _texts((directory_path, database_name, temporary_name, journal_name))
    limits = dict(other_pages=other_pages, max_directory_pages=max_directory_pages,
                  max_ranges=max_ranges, max_file_pages=max_file_pages, max_owned_pages=max_owned_pages)
    graph = stage_rooted_bitmap_graph_batch(
        runtime, write_set, document, table_count=table_count, **limits,
        max_write_set_bytes=max_write_set_bytes, max_staged_pages=max_staged_pages,
        max_value_bytes=max_value_bytes, max_records=max_records, max_total_bytes=max_total_bytes,
        max_operations=max_operations, max_touched_rows=max_touched_rows, max_edits=max_edits,
        max_edit_bytes=max_edit_bytes)
    profile = document.get("profile", "draft") if document.get("semantic", False) else "draft"
    committed = commit_rooted_bitmap_catalog(
        runtime, write_set, journal, transaction, directory_path=directory_path, database_name=database_name,
        temporary_name=temporary_name, journal_name=journal_name, table_count=table_count, profile=profile,
        **limits, max_staged_pages=max_staged_pages, max_value_bytes=max_value_bytes,
        max_records=max_records, max_total_bytes=max_total_bytes)
    return {**graph, "committed_pages": committed}
