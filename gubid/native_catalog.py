"""Scan a caller-locked experimental native catalog through its GUBID libraries."""


class NativeCatalogError(ValueError):
    """A native catalog operation returned a GUBID error."""

    def __init__(self, library, operation, code):
        self.library = library
        self.operation = operation
        self.code = code
        super().__init__(f"Native catalog library {library} operation {operation} failed: {code}")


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
    if max_record_bytes is not None and (
        type(max_record_bytes) is not int or max_record_bytes < 0
    ):
        raise ValueError("Maximum record size must be a nonnegative integer")

    def invoke(library, operation, *arguments):
        error, result = call(library, operation, *arguments)
        if error:
            raise NativeCatalogError(library, operation, error)
        if type(result) is not int:
            raise ValueError("Invalid native catalog operation result")
        return result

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
