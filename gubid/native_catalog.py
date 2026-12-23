"""Scan a caller-locked experimental native catalog through its GUBID libraries."""


class NativeCatalogError(ValueError):
    """A native catalog operation returned a GUBID error."""

    def __init__(self, library, operation, code):
        self.library = library
        self.operation = operation
        self.code = code
        super().__init__(f"Native catalog library {library} operation {operation} failed: {code}")


class NativeCatalogCapacityError(ValueError):
    """The staged catalog needs free pages that are not available."""


def _invoke(call, library, operation, *arguments):
    error, result = call(library, operation, *arguments)
    if error:
        raise NativeCatalogError(library, operation, error)
    if type(result) is not int:
        raise ValueError("Invalid native catalog operation result")
    return result


def _limit(max_record_bytes):
    if max_record_bytes is not None and (
        type(max_record_bytes) is not int or max_record_bytes < 0
    ):
        raise ValueError("Maximum record size must be a nonnegative integer")


def stage_native_catalog(call, records, write_set, directory, roots, root, leaf,
                         overflow, ownership, left, right, scratch, bitmap,
                         page, indexes, images, cycle_workspace, *, max_record_bytes=None):
    """Stage ordered records into an empty locked native view and validate it.

    The caller owns all handles and the record iterator. Keep the exclusive
    lock and view stable, and discard the entire write set on *any* failure;
    earlier records may already be staged. This does not commit the write set.
    """
    _limit(max_record_bytes)

    def invoke(library, operation, *args):
        return _invoke(call, library, operation, *args)

    common = (write_set, directory, roots)
    work = (root, leaf, overflow, ownership)
    if invoke(18, 3, write_set) != 0:
        raise ValueError("Native catalog staging requires an empty write set")
    for table in range(1, 10):
        if invoke(45, 9, *common, table, 0, *work, bitmap) != 0:
            raise ValueError("Native catalog staging requires empty tables")
    previous, count = (0, 0), 0
    for item in records:
        if not isinstance(item, tuple) or len(item) != 3:
            raise ValueError("Invalid catalog record")
        table, key, data = item
        if (type(table) is not int or not 1 <= table <= 9 or type(key) is not int
                or not 1 <= key < 2**63 or not isinstance(data, bytes)
                or (table, key) <= previous):
            raise ValueError("Invalid or unordered catalog record")
        if table == 9 and key not in (1, 2):
            raise ValueError("Invalid special edge key")
        if max_record_bytes is not None and len(data) > max_record_bytes:
            raise ValueError("Native catalog record exceeds size limit")
        source = invoke(6, 10, len(data))
        try:
            envelope = invoke(6, 10, 32 + len(data) if len(data) <= 4008 else 32)
            try:
                for index, value in enumerate(data):
                    invoke(6, 13, source, index, value)
                tail = (*work, left, right, scratch, envelope, bitmap, page, indexes, images)
                if table in (3, 8, 9):
                    edge = key if table == 3 else -key if table == 8 else -(2**63) if key == 1 else 0
                    result = invoke(51, 2, *common, edge, source, *tail)
                else:
                    result = invoke(51, 1, *common, table, key, source, *tail)
                if result == -1:
                    raise NativeCatalogCapacityError("Native catalog has insufficient free pages")
                if result < -1:
                    raise ValueError("Invalid native catalog staging result")
            finally:
                invoke(6, 17, envelope)
        finally:
            invoke(6, 17, source)
        previous = (table, key)
        count += 1
    actual = invoke(49, 1, *common, *work, bitmap, cycle_workspace)
    if actual != count:
        raise ValueError("Native catalog staged record count does not match input")
    return count


def iter_native_catalog(call, write_set, directory, roots, root, leaf, overflow,
                        ownership, bitmap, cycle_workspace, *, max_record_bytes=None):
    """Validate and scan a stable nine-table view as ordered provisional records.

    ``call(library_id, operation_id, *int64_args)`` returns (error, result).
    The caller owns all supplied handles and must continuously hold the
    exclusive lock, maintain the cache and keep the view and buffers stable
    until this iterator is exhausted or closed. The callable must use the
    same loaded GUBID runtimes as those handles. No native file is opened here.
    Discard partial results if iteration or final count verification fails.
    """
    _limit(max_record_bytes)

    def invoke(library, operation, *args):
        return _invoke(call, library, operation, *args)

    common = (write_set, directory, roots)
    work = (root, leaf, overflow, ownership, bitmap)
    expected = invoke(49, 1, *common, *work, cycle_workspace)
    if expected < 0:
        raise ValueError("Invalid native catalog record count")
    count = 0
    for table in range(1, 10):
        key = 0
        while True:
            next_key = invoke(45, 9, *common, table, key, *work)
            if next_key == 0:
                break
            if not key < next_key < 2**63:
                raise ValueError("Invalid native catalog key order")
            key = next_key
            query = (*common, table, key, *work)
            size = invoke(45, 7, *query)
            if size < 0 or (max_record_bytes is not None and size > max_record_bytes):
                raise ValueError("Native catalog record exceeds size limit")
            output = invoke(6, 10, size)
            try:
                if invoke(45, 8, *query, output, 0) != size:
                    raise ValueError("Native catalog record size changed during scan")
                data = bytes(invoke(6, 12, output, index) for index in range(size))
            finally:
                invoke(6, 17, output)
            count += 1
            if count > expected:
                raise ValueError("Native catalog record count changed during scan")
            yield table, key, data
    if count != expected:
        raise ValueError("Native catalog record count changed during scan")
