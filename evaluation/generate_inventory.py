"""Generate the program of the AI authoring evaluation: a small inventory library.

The stored program contains one deliberate defect (see DEFECT below), which one
evaluation task asks the agent to find and fix. Agents never see this file.

Run: PYTHONPATH=. python3 evaluation/generate_inventory.py > inventory.json
"""

import sys

from gubid.spec import BUILTINS, NodeKind as K
from scripts.builder import Block, Builder
from scripts.generate_page_io import print_document

LIBRARY_ID = 5001
BUFFERS = 5
RECORD = 3
HEADER = 2
# DEFECT: removal moves the last item's ID and quantity into the gap but not its price.
MOVED_FIELDS = (0, 1)

HANDLE = "Inventory handle."
ITEM = "Item ID."


def add_storage(g, create, count_of, field, buffer):
    """Add the exports that save an inventory to a new file and load it again."""
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    open_file = g.node(K.EXTERNAL_FUNCTION, "Open a file, or create a new one, and return its handle.")
    prototype, parameters = g.prototype(("text", "int64"), "int64",
                                        parameter_intentions=("File path.", "0 read, 2 create new."),
                                        result_intention="File handle.")
    g.edge(open_file, prototype, 1, 0)
    g.imports.append({"local_node_id": open_file, "library_id": 6, "external_id": 1,
                      "source": 1, "bundle_version": 7})
    buffer_of, offset = "Byte buffer handle.", "Byte offset."
    transfer = ("File handle.", "File offset.", buffer_of, "Offset in the buffer.", "Number of bytes.")
    for operation, names, intention, result in (
        (2, ("File handle.",), "Close a file.", "Always 0."),
        (5, ("File handle.",), "Return the size of a file in bytes.", "File size."),
        (10, ("Length in bytes.",), "Allocate a zeroed byte buffer.", buffer_of),
        (17, (buffer_of,), "Release a byte buffer.", "Always 0."),
        (18, transfer, "Read a file range into a byte buffer.", "Bytes read."),
        (19, transfer, "Write a byte buffer range to a file.", "Bytes written."),
        (13, (buffer_of, offset, "Value from 0 to 255."), "Write one byte at a buffer index.", "The value written."),
        (28, (buffer_of, offset), "Read a nonnegative little-endian int64 at a byte offset.", "The value."),
    ):
        g.import_buffer(operation, names, intention, result)
    c, v = g.c, g.v

    def native(operation, *values):
        return g.call(*g.native[(6, operation)], values)

    def add(left, right):
        return g.binary("add", left, right)

    def size_of(count):
        """Bytes of a saved inventory: count, capacity, then the records."""
        return g.binary("multiply", add(g.binary("multiply", count, c(RECORD)), c(HEADER)), c(8))

    def put_body(s, args):
        data, offset = g.values(args, 0, 1)
        rest = s.declare(g.a(args, 2), "Bytes of the value not yet written.")
        index = s.declare(c(0), "Byte being written.")
        loop = s.loop(g.less(v(index), c(8)))
        loop.edge(native(13, data, add(offset, v(index)), g.binary("remainder", v(rest), c(256))))
        loop.edge(g.assign(rest, g.binary("divide", v(rest), c(256))))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return c(0)

    put = g.helper(("Byte buffer.", "Byte offset.", "Value, not negative."),
                   "Encode a nonnegative int64 as eight little-endian bytes.", put_body, "Always 0.")

    def save_body(block, arguments):
        s = Block(g, block)
        inventory = g.a(arguments, 0)
        size = s.declare(size_of(count_of(inventory)), "Bytes to save.")
        data = s.declare(native(10, v(size)), "Bytes of the saved inventory.")
        word = s.declare(c(0), "Word being copied.")
        loop = s.loop(g.less(g.binary("multiply", v(word), c(8)), v(size)))
        loop.edge(g.call(*put, (v(data), g.binary("multiply", v(word), c(8)),
                                buffer(3, inventory, v(word)))))
        loop.edge(g.assign(word, add(v(word), c(1))))
        file = s.declare(g.call(open_file, parameters, (g.a(arguments, 1), c(2))), "New file.")
        s.edge(native(19, v(file), c(0), v(data), c(0), v(size)))
        s.edge(native(2, v(file)))
        s.edge(native(17, v(data)))
        return v(size), s.position

    g.function(8, ("int64", "text"), "int64", "Save an inventory to a new file.", save_body,
               parameter_intentions=(HANDLE, "Path of a file that does not exist yet."),
               result_intention="Bytes written.", return_argument_intention="Bytes written.")

    def load_body(block, arguments):
        s = Block(g, block)
        file = s.declare(g.call(open_file, parameters, (g.a(arguments, 0), c(0))), "Saved file.")
        size = s.declare(native(5, v(file)), "File size.")
        s.require(g.less(c(8 * HEADER - 1), v(size)), "bounds_exception")
        data = s.declare(native(10, v(size)), "File content.")
        s.edge(native(18, v(file), c(0), v(data), c(0), v(size)))
        s.edge(native(2, v(file)))
        count = s.declare(native(28, v(data), c(0)), "Saved number of items.")
        capacity = s.declare(native(28, v(data), c(8)), "Saved capacity.")
        s.require(g.less(v(count), add(v(capacity), c(1))), "bounds_exception")
        s.require(g.eq(v(size), size_of(v(count))), "bounds_exception")
        inventory = s.declare(g.call(*create, (v(capacity),)), "Loaded inventory.")
        word = s.declare(c(0), "Word being copied.")
        loop = s.loop(g.less(g.binary("multiply", v(word), c(8)), v(size)))
        loop.edge(buffer(4, v(inventory), v(word),
                         native(28, v(data), g.binary("multiply", v(word), c(8)))))
        loop.edge(g.assign(word, add(v(word), c(1))))
        s.edge(native(17, v(data)))
        return v(inventory), s.position

    g.function(9, ("text",), "int64", "Load an inventory saved by the save function.", load_body,
               parameter_intentions=("Path of the saved file.",),
               result_intention="New inventory handle.",
               return_argument_intention="New inventory handle.")


def build(solved=False):
    """Return the program agents receive, or the reference solution of all tasks."""
    g = Builder(standard_imports=False)
    functions = {}
    for operation, parameters, intention, result in (
        (1, ("Number of elements.",), "Allocate a zeroed int64 buffer.", "Buffer handle."),
        (3, ("Buffer handle.", "Element index."), "Read an int64 element.", "The element."),
        (4, ("Buffer handle.", "Element index.", "Value to store."), "Write an int64 element.", "Always 0."),
        (7, ("Buffer handle.",), "Release a buffer.", "Always 0."),
    ):
        functions[operation] = g._external(intention, BUFFERS, operation, parameters, 1, 7, result)

    c, v, a = g.c, g.v, g.a

    def buffer(operation, *values):
        return g.call(*functions[operation], values)

    def add(left, right):
        return g.binary("add", left, right)

    def mul(left, right):
        return g.binary("multiply", left, right)

    def field(index, which):
        return add(mul(index, c(RECORD)), c(HEADER + which))

    def count_of(inventory):
        return buffer(3, inventory, c(0))

    def find_body(s, args):
        inventory, item = g.values(args, 0, 1)
        found = s.declare(c(-1), "Index of the item, or -1.")
        index = s.declare(c(0), "Item being compared.")
        loop = s.loop(g.less(v(index), count_of(inventory)))
        match, _ = loop.when(g.eq(buffer(3, inventory, field(v(index), 0)), item))
        match.edge(g.assign(found, v(index)))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return v(found)

    find = g.helper((HANDLE, ITEM), "Find an item by its ID.", find_body, "Item index, or -1 when absent.")

    def create_body(s, args):
        capacity = a(args, 0)
        s.require(g.less(c(0), capacity), "numeric_range_exception")
        s.require(g.less(capacity, c(1000000)), "numeric_range_exception")
        inventory = s.declare(buffer(1, add(mul(capacity, c(RECORD)), c(HEADER))), "New inventory.")
        s.edge(buffer(4, v(inventory), c(1), capacity))
        return v(inventory)

    create = g.export(1, ("Greatest number of items.",), "Create an empty inventory with a fixed capacity.",
                      create_body, "Inventory handle, released by the release function.")

    def add_body(s, args):
        inventory, item, quantity, price = g.values(args, 0, 1, 2, 3)
        s.require(g.less(g.call(*find, (inventory, item)), c(0)), "bounds_exception")
        s.require(g.less(c(-1), item), "numeric_range_exception")
        s.require(g.less(c(-1), quantity), "numeric_range_exception")
        s.require(g.less(c(-1), price), "numeric_range_exception")
        count = s.declare(count_of(inventory), "Items before the addition.")
        s.require(g.less(v(count), buffer(3, inventory, c(1))), "bounds_exception")
        s.edge(buffer(4, inventory, field(v(count), 0), item))
        s.edge(buffer(4, inventory, field(v(count), 1), quantity))
        s.edge(buffer(4, inventory, field(v(count), 2), price))
        s.edge(buffer(4, inventory, c(0), add(v(count), c(1))))
        return add(v(count), c(1))

    g.export(2, (HANDLE, "Item ID, not negative.", "Units in stock, not negative.",
                 "Price of one unit, not negative."),
             "Add a new item; a duplicate ID or a full inventory is an error.", add_body,
             "Number of items afterwards.")

    def quantity_body(s, args):
        inventory, item = g.values(args, 0, 1)
        index = s.declare(g.call(*find, (inventory, item)), "Item index, or -1.")
        result = s.declare(c(-1), "Quantity, or -1 when absent.")
        present, _ = s.when(g.less(c(-1), v(index)))
        present.edge(g.assign(result, buffer(3, inventory, field(v(index), 1))))
        return v(result)

    g.export(3, (HANDLE, ITEM), "Return the units in stock of one item.", quantity_body,
             "Quantity, or -1 when the item is absent.")

    def remove_body(s, args):
        inventory, item = g.values(args, 0, 1)
        index = s.declare(g.call(*find, (inventory, item)), "Item index, or -1.")
        removed = s.declare(c(0), "Set to 1 when an item is removed.")
        present, _ = s.when(g.less(c(-1), v(index)))
        last = present.declare(add(count_of(inventory), c(-1)), "Index of the last item.")
        for which in (0, 1, 2) if solved else MOVED_FIELDS:
            present.edge(buffer(4, inventory, field(v(index), which),
                                buffer(3, inventory, field(v(last), which))))
        present.edge(buffer(4, inventory, c(0), v(last)))
        present.edge(g.assign(removed, c(1)))
        return v(removed)

    g.export(4, (HANDLE, ITEM), "Remove an item by moving the last item into its place.", remove_body,
             "1 when removed, 0 when absent.")

    def value_body(s, args):
        inventory = a(args, 0)
        total = s.declare(c(0), "Value of the items visited.")
        index = s.declare(c(0), "Item being added.")
        loop = s.loop(g.less(v(index), count_of(inventory)))
        loop.edge(g.assign(total, add(v(total), mul(buffer(3, inventory, field(v(index), 1)),
                                                     buffer(3, inventory, field(v(index), 2))))))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return v(total)

    g.export(5, (HANDLE,), "Sum quantity times price over all items.", value_body, "Total stock value.")

    def size_body(s, args):
        return count_of(a(args, 0))

    g.export(6, (HANDLE,), "Return the number of items.", size_body, "Number of items.")

    def release_body(s, args):
        return buffer(7, a(args, 0))

    g.export(7, (HANDLE,), "Release an inventory.", release_body, "Always 0.")

    add_storage(g, create, count_of, field, buffer)

    def restock_body(s, args):
        inventory, item, amount = g.values(args, 0, 1, 2)
        index = s.declare(g.call(*find, (inventory, item)), "Item index, or -1.")
        s.require(g.less(c(-1), v(index)), "bounds_exception")
        s.require(g.less(c(0), amount), "numeric_range_exception")
        total = s.declare(add(buffer(3, inventory, field(v(index), 1)), amount), "Stock afterwards.")
        s.edge(buffer(4, inventory, field(v(index), 1), v(total)))
        return v(total)

    def low_stock_body(s, args):
        inventory, threshold = g.values(args, 0, 1)
        found = s.declare(c(0), "Items below the threshold.")
        index = s.declare(c(0), "Item being compared.")
        loop = s.loop(g.less(v(index), count_of(inventory)))
        low, _ = loop.when(g.less(buffer(3, inventory, field(v(index), 1)), threshold))
        low.edge(g.assign(found, add(v(found), c(1))))
        loop.edge(g.assign(index, add(v(index), c(1))))
        return v(found)

    if solved:
        g.export(10, (HANDLE, ITEM, "Units to add, positive."), "Add stock to an existing item.",
                 restock_body, "Units in stock afterwards.")
        g.export(11, (HANDLE, "Threshold."), "Count items with fewer units than the threshold.",
                 low_stock_body, "Number of such items.")

    document = g.document()
    document["metadata"][0]["library_id"] = LIBRARY_ID
    return document


if __name__ == "__main__":
    print_document(build("--solved" in sys.argv[1:]))
