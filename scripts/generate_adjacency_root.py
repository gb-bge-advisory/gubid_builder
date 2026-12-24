"""Generate experimental GUBID composite adjacency routing-page operations."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


PAGE_SIZE = 4096
HEADER_SIZE = 16
MAGIC = b"GUBIDR01"


def build():
    g = Graph()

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

    g.function(3, ("int64", "int64"), "int64",
               "Route a canonical adjacency key to a child of a validated routing page.", route,
               parameter_intentions=("Live canonical 4096-byte adjacency routing page.",
                                     "Live canonical key buffer matching the page direction."),
               result_intention="The selected positive child page ID, or zero when the page is empty.",
               return_argument_intention="The selected child page ID or zero.")
    document = g.document()
    document["metadata"][0]["library_id"] = 73
    return document


if __name__ == "__main__":
    print_document(build())
