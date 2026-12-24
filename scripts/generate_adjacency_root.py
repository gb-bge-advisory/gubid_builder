"""Generate experimental GUBID composite adjacency routing-page operations."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


PAGE_SIZE = 4096
HEADER_SIZE = 16
MAGIC = b"GUBIDR01"


def build():
    g = Graph()
    copy = g.node(K.EXTERNAL_FUNCTION, "Move bytes within or between live byte buffers.")
    copy_prototype, copy_args = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, copy_prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                      "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = copy, copy_args

    def c(value):
        return g.constant(value)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def read(buffer, offset):
        return g.native_call(6, 12, buffer, offset)

    class Steps:
        def __init__(self, block):
            self.block, self.position = block, 0

        def edge(self, expression):
            g.edge(self.block, expression, 1, self.position)
            self.position += 1

        def declare(self, expression, intention):
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

        def require(self, condition, state, exception="binary_format_exception"):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page buffer and requested adjacency direction.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        kind_valid = op("add", op("equal", a(args, 1), c(1)), op("equal", a(args, 1), c(2)))
        s.require(op("equal", kind_valid, c(1)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, value in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(value)))
        s.edge(g.native_call(6, 13, a(args, 0), c(8), a(args, 1)))
        return c(0), s.position

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject noncanonical adjacency routing pages.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        for index, value in enumerate(MAGIC):
            s.require(op("equal", read(a(args, 0), c(index)), c(value)), state)
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the stored adjacency keys.")
        valid = op("add", op("equal", v(kind), c(1)), op("equal", v(kind), c(2)))
        s.require(op("equal", valid, c(1)), state)
        for index in (9, 12, 13, 14, 15):
            s.require(op("equal", read(a(args, 0), c(index)), c(0)), state)
        count = s.declare(op("add", read(a(args, 0), c(10)),
                             op("multiply", read(a(args, 0), c(11)), c(256))), "Number of child entries.")
        key_size = s.declare(c(24), "Fixed key size for the chosen direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        stride = s.declare(op("add", v(key_size), c(8)), "Bytes occupied by one key and child ID.")
        capacity = op("divide", c(PAGE_SIZE - HEADER_SIZE), v(stride))
        s.require(op("less", v(count), op("add", capacity, c(1))), state)
        slot = s.declare(c(0), "Index of the routing entry being checked.")
        entries = s.loop(op("less", v(slot), v(count)))
        offset = entries.declare(op("add", c(HEADER_SIZE), op("multiply", v(slot), v(stride))),
                                 "First byte of this routing key.")
        entries.require(op("less", read(a(args, 0), v(offset)), c(128)), state)
        incoming, _ = entries.branch(op("equal", v(kind), c(2)))
        incoming.require(op("less", read(a(args, 0), op("add", v(offset), c(8))), c(128)), state)
        target_sum = incoming.declare(c(0), "Require a positive incoming target ID.")
        for index in range(8):
            incoming.edge(g.assign(target_sum, op("add", v(target_sum),
                                                   read(a(args, 0), op("add", v(offset), c(index))))))
        incoming.require(op("equal", op("equal", v(target_sum), c(0)), c(0)), state)
        child_offset = entries.declare(op("add", v(offset), v(key_size)), "First byte of the child page ID.")
        entries.require(op("less", read(a(args, 0), op("add", v(child_offset), c(7))), c(128)), state)
        child_sum = entries.declare(c(0), "Require a positive child page ID.")
        for index in range(8):
            entries.edge(g.assign(child_sum, op("add", v(child_sum),
                                                 read(a(args, 0), op("add", v(child_offset), c(index))))))
        entries.require(op("equal", op("equal", v(child_sum), c(0)), c(0)), state)
        previous = entries.declare(c(0), "Check this child ID against all prior child IDs.")
        previous_loop = entries.loop(op("less", v(previous), v(slot)))
        previous_offset = previous_loop.declare(
            op("add", op("add", c(HEADER_SIZE), op("multiply", v(previous), v(stride))), v(key_size)),
            "Locate a prior child page ID.")
        same = previous_loop.declare(c(1), "Assume duplicate child IDs until a byte differs.")
        for index in range(8):
            same_byte = op("equal", read(a(args, 0), op("add", v(child_offset), c(index))),
                           read(a(args, 0), op("add", v(previous_offset), c(index))))
            previous_loop.edge(g.assign(same, op("multiply", v(same), same_byte)))
        previous_loop.require(op("equal", v(same), c(0)), state)
        previous_loop.edge(g.assign(previous, op("add", v(previous), c(1))))
        has_previous, _ = entries.branch(op("less", c(0), v(slot)))
        byte = has_previous.declare(c(0), "Compare the preceding separator with this separator.")
        order = has_previous.declare(c(0), "The first difference must place the prior separator first.")
        condition = op("multiply", op("less", v(byte), v(key_size)), op("equal", v(order), c(0)))
        compare = has_previous.loop(condition)
        left = compare.declare(read(a(args, 0), op("add", op("subtract", v(offset), v(stride)), v(byte))),
                               "Byte of the prior separator.")
        right = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Byte of the current separator.")
        smaller, not_smaller = compare.branch(op("less", v(left), v(right)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(right), v(left)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        has_previous.require(op("equal", v(order), c(-1)), state)
        entries.edge(g.assign(slot, op("add", v(slot), c(1))))
        tail = s.declare(op("add", c(HEADER_SIZE), op("multiply", v(count), v(stride))),
                         "Start of the unused zero-filled page tail.")
        unused = s.loop(op("less", v(tail), c(PAGE_SIZE)))
        unused.require(op("equal", read(a(args, 0), v(tail)), c(0)), state)
        unused.edge(g.assign(tail, op("add", v(tail), c(1))))
        return v(count), s.position

    g.function(1, ("int64", "int64"), "int64",
               "Initialize an empty canonical experimental adjacency routing page.", initialize,
               parameter_intentions=("Live 4096-byte destination buffer.", "Direction: 1 outgoing or 2 incoming."),
               result_intention="Zero after initialization; invalid arguments raise an error.",
               return_argument_intention="Zero after the empty page is initialized.")
    validate_function, validate_args = g.function(
        2, ("int64",), "int64",
        "Validate a canonical experimental adjacency routing page and return its entry count.", validate,
        parameter_intentions=("Live 4096-byte adjacency routing buffer.",),
        result_intention="Number of ordered children; malformed pages raise a binary format error.",
        return_argument_intention="The validated entry count.")

    def route(block, args):
        s = Steps(block)
        count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)),
                          "Validate the routing page before finding a child.")
        state = s.declare(c(0), "Check the query key before searching.")
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the stored adjacency keys.")
        size = s.declare(c(24), "Fixed key size for the chosen direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(size, c(32)))
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), v(size)), state, "bounds_exception")
        s.require(op("less", read(a(args, 1), c(0)), c(128)), state)
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.require(op("less", read(a(args, 1), c(8)), c(128)), state)
        target_sum = incoming.declare(c(0), "Require a positive incoming target ID.")
        for index in range(8):
            incoming.edge(g.assign(target_sum, op("add", v(target_sum), read(a(args, 1), c(index)))))
        incoming.require(op("equal", op("equal", v(target_sum), c(0)), c(0)), state)
        stride = s.declare(op("add", v(size), c(8)), "Bytes occupied by each routing entry.")
        left = s.declare(c(0), "Inclusive lower bound on the first separator greater than the query.")
        right = s.declare(v(count), "Exclusive upper bound on the first separator greater than the query.")
        search = s.loop(op("less", v(left), v(right)))
        middle = search.declare(op("add", v(left), op("divide", op("subtract", v(right), v(left)), c(2))),
                                "Select the middle routing entry.")
        offset = search.declare(op("add", c(HEADER_SIZE), op("multiply", v(middle), v(stride))),
                                "Locate its separator.")
        byte = search.declare(c(0), "Index of the next byte to compare.")
        order = search.declare(c(0), "Ordering of the separator relative to the query.")
        condition = op("multiply", op("less", v(byte), v(size)), op("equal", v(order), c(0)))
        compare = search.loop(condition)
        page_byte = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Byte of the separator.")
        query_byte = compare.declare(read(a(args, 1), v(byte)), "Byte of the query key.")
        smaller, not_smaller = compare.branch(op("less", v(page_byte), v(query_byte)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(query_byte), v(page_byte)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        greater, at_or_before = search.branch(op("less", c(0), v(order)))
        greater.edge(g.assign(right, v(middle)))
        at_or_before.edge(g.assign(left, op("add", v(middle), c(1))))
        child = s.declare(c(0), "Return zero when the routing page has no children.")
        nonempty, _ = s.branch(op("less", c(0), v(count)))
        slot = nonempty.declare(c(0), "Choose the first child when the query precedes all separators.")
        later, _ = nonempty.branch(op("less", c(0), v(left)))
        later.edge(g.assign(slot, op("subtract", v(left), c(1))))
        child_offset = nonempty.declare(
            op("add", op("add", c(HEADER_SIZE), op("multiply", v(slot), v(stride))), v(size)),
            "Locate the selected little-endian child page ID.")
        for index in range(7, -1, -1):
            nonempty.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                                                   read(a(args, 0), op("add", v(child_offset), c(index))))))
        return v(child), s.position

    route_function, route_args = g.function(
        3, ("int64", "int64"), "int64",
        "Route a canonical adjacency key to a child of a validated routing page.", route,
        parameter_intentions=("Live canonical 4096-byte adjacency routing page.",
                              "Live canonical key buffer matching the page direction."),
        result_intention="The selected positive child page ID, or zero when the page is empty.",
        return_argument_intention="The selected child page ID or zero.")

    def lower_bound(block, args):
        s = Steps(block)
        s.declare(g.call(route_function, route_args, (a(args, 0), a(args, 1))),
                  "Validate the page and query before finding their lower bound.")
        count = s.declare(op("add", read(a(args, 0), c(10)),
                             op("multiply", read(a(args, 0), c(11)), c(256))), "Number of child entries.")
        size = s.declare(g.native_call(6, 11, a(args, 1)), "Validated separator size.")
        stride = s.declare(op("add", v(size), c(8)), "Bytes occupied by a separator and child ID.")
        left = s.declare(c(0), "Inclusive lower bound on the candidate insertion slot.")
        right = s.declare(v(count), "Exclusive upper bound on the candidate insertion slot.")
        search = s.loop(op("less", v(left), v(right)))
        middle = search.declare(op("add", v(left), op("divide", op("subtract", v(right), v(left)), c(2))),
                                "Select the middle routing entry.")
        offset = search.declare(op("add", c(HEADER_SIZE), op("multiply", v(middle), v(stride))),
                                "Locate its separator.")
        byte = search.declare(c(0), "Index of the next byte to compare.")
        order = search.declare(c(0), "Ordering of the separator relative to the query.")
        condition = op("multiply", op("less", v(byte), v(size)), op("equal", v(order), c(0)))
        compare = search.loop(condition)
        page_byte = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Byte of the separator.")
        query_byte = compare.declare(read(a(args, 1), v(byte)), "Byte of the query key.")
        smaller, not_smaller = compare.branch(op("less", v(page_byte), v(query_byte)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(query_byte), v(page_byte)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        before, at_or_after = search.branch(op("less", v(order), c(0)))
        before.edge(g.assign(left, op("add", v(middle), c(1))))
        at_or_after.edge(g.assign(right, v(middle)))
        return v(left), s.position

    lower_function, lower_args = g.function(
        None, ("int64", "int64"), "int64", "Find a validated routing separator lower bound.", lower_bound,
        parameter_intentions=("Canonical routing page.", "Canonical query key."),
        result_intention="First slot whose separator is not less than the query, or the entry count.",
        return_argument_intention="The lower-bound slot.")

    def mutate(block, args, insert):
        s = Steps(block)
        slot = s.declare(g.call(lower_function, lower_args, (a(args, 0), a(args, 1))),
                         "Validate the page and key and find the insertion or deletion slot.")
        count = s.declare(op("add", read(a(args, 0), c(10)),
                             op("multiply", read(a(args, 0), c(11)), c(256))), "Current number of entries.")
        size = s.declare(g.native_call(6, 11, a(args, 1)), "Validated separator size.")
        stride = s.declare(op("add", v(size), c(8)), "Bytes occupied by each routing entry.")
        offset = s.declare(op("add", c(HEADER_SIZE), op("multiply", v(slot), v(stride))), "Selected slot offset.")
        found = s.declare(c(0), "Whether the selected separator equals the query.")
        exists, _ = s.branch(op("less", v(slot), v(count)))
        equal = exists.declare(c(1), "Assume equality until a differing byte is found.")
        cursor = exists.declare(c(0), "Index of the separator byte being compared.")
        condition = op("multiply", op("less", v(cursor), v(size)), op("equal", v(equal), c(1)))
        compare = exists.loop(condition)
        same = op("equal", read(a(args, 0), op("add", v(offset), v(cursor))), read(a(args, 1), v(cursor)))
        compare.edge(g.assign(equal, same))
        compare.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        exists.edge(g.assign(found, v(equal)))
        result = s.declare(c(0), "Report whether this operation changed the routing page.")
        if insert:
            state = s.declare(c(0), "Reject duplicates, invalid children and full pages before writing.")
            s.require(op("equal", v(found), c(0)), state, "bounds_exception")
            s.require(op("less", c(0), a(args, 2)), state, "bounds_exception")
            capacity = op("divide", c(PAGE_SIZE - HEADER_SIZE), v(stride))
            s.require(op("less", v(count), capacity), state, "bounds_exception")
            index = s.declare(c(0), "Check the proposed child against existing child page IDs.")
            entries = s.loop(op("less", v(index), v(count)))
            child_offset = entries.declare(
                op("add", op("add", c(HEADER_SIZE), op("multiply", v(index), v(stride))), v(size)),
                "Locate an existing child page ID.")
            child = entries.declare(c(0), "Decode its positive little-endian child page ID.")
            for byte in range(7, -1, -1):
                entries.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                                                     read(a(args, 0), op("add", v(child_offset), c(byte))))))
            entries.require(op("equal", op("equal", v(child), a(args, 2)), c(0)), state, "bounds_exception")
            entries.edge(g.assign(index, op("add", v(index), c(1))))
            length = op("multiply", op("subtract", v(count), v(slot)), v(stride))
            s.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 0),
                                 op("add", v(offset), v(stride)), length))
            s.edge(g.native_call(6, 15, a(args, 1), c(0), a(args, 0), v(offset), v(size)))
            child_offset = s.declare(op("add", v(offset), v(size)), "Location of the new child page ID.")
            for byte in range(8):
                digit = op("remainder", op("divide", a(args, 2), c(256 ** byte)), c(256))
                s.edge(g.native_call(6, 13, a(args, 0), op("add", v(child_offset), c(byte)), digit))
            s.edge(g.assign(count, op("add", v(count), c(1))))
            s.edge(g.native_call(6, 13, a(args, 0), c(10), op("remainder", v(count), c(256))))
            s.edge(g.native_call(6, 13, a(args, 0), c(11), op("divide", v(count), c(256))))
            s.edge(g.assign(result, c(1)))
        else:
            present, _ = s.branch(op("equal", v(found), c(1)))
            length = op("multiply", op("subtract", op("subtract", v(count), v(slot)), c(1)), v(stride))
            present.edge(g.native_call(6, 15, a(args, 0), op("add", v(offset), v(stride)),
                                       a(args, 0), v(offset), length))
            present.edge(g.assign(count, op("subtract", v(count), c(1))))
            tail = op("add", c(HEADER_SIZE), op("multiply", v(count), v(stride)))
            present.edge(g.native_call(6, 14, a(args, 0), tail, v(stride), c(0)))
            present.edge(g.native_call(6, 13, a(args, 0), c(10), op("remainder", v(count), c(256))))
            present.edge(g.native_call(6, 13, a(args, 0), c(11), op("divide", v(count), c(256))))
            present.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(4, ("int64", "int64", "int64"), "int64",
               "Insert a unique canonical separator and child into a validated routing page.",
               lambda block, args: mutate(block, args, True),
               parameter_intentions=("Live canonical 4096-byte routing page buffer.",
                                     "Live canonical key buffer matching the page direction.",
                                     "Positive child page ID not already present."),
               result_intention="One after insertion; invalid, duplicate or full inputs raise an error.",
               return_argument_intention="One after inserting the routing entry.")
    g.function(5, ("int64", "int64"), "int64",
               "Delete a canonical separator from a validated routing page.",
               lambda block, args: mutate(block, args, False),
               parameter_intentions=("Live canonical 4096-byte routing page buffer.",
                                     "Live canonical key buffer matching the page direction."),
               result_intention="One if deleted, zero if absent.",
               return_argument_intention="Whether an entry was deleted.")

    def slot_value(block, args, copy_key):
        s = Steps(block)
        count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)), "Validate the routing page.")
        state = s.declare(c(0), "Check the selected slot before reading.")
        s.require(op("equal", op("less", a(args, 1), c(0)), c(0)), state, "bounds_exception")
        s.require(op("less", a(args, 1), v(count)), state, "bounds_exception")
        size = s.declare(c(24), "Key size for the selected direction.")
        incoming, _ = s.branch(op("equal", read(a(args, 0), c(8)), c(2)))
        incoming.edge(g.assign(size, c(32)))
        stride = s.declare(op("add", v(size), c(8)), "Bytes occupied by a routing entry.")
        offset = s.declare(op("add", c(HEADER_SIZE), op("multiply", a(args, 1), v(stride))),
                           "Locate the selected entry.")
        if copy_key:
            s.require(op("equal", g.native_call(6, 11, a(args, 2)), v(size)), state, "bounds_exception")
            s.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 2), c(0), v(size)))
            return c(0), s.position
        child_offset = s.declare(op("add", v(offset), v(size)), "Locate the selected child page ID.")
        child = s.declare(c(0), "Decode its positive little-endian child page ID.")
        for byte in range(7, -1, -1):
            s.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                                          read(a(args, 0), op("add", v(child_offset), c(byte))))))
        return v(child), s.position

    g.function(6, ("int64", "int64", "int64"), "int64",
               "Copy a separator from a validated adjacency routing page.",
               lambda block, args: slot_value(block, args, True),
               parameter_intentions=("Live canonical 4096-byte routing page buffer.",
                                     "Zero-based slot containing an entry.",
                                     "Live key-sized destination buffer."),
               result_intention="Zero after copying the key; invalid inputs raise an error.",
               return_argument_intention="Zero after the separator is copied.")
    g.function(7, ("int64", "int64"), "int64",
               "Read a child page ID from a validated adjacency routing page.",
               lambda block, args: slot_value(block, args, False),
               parameter_intentions=("Live canonical 4096-byte routing page buffer.",
                                     "Zero-based slot containing an entry."),
               result_intention="The positive child page ID stored in the selected slot.",
               return_argument_intention="The selected child page ID.")
    document = g.document()
    document["metadata"][0]["library_id"] = 73
    return document


if __name__ == "__main__":
    print_document(build())
