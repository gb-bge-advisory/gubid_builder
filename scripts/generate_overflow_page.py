"""Generate checked provisional pages for fragments of large values."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDO01"
HEADER = 32
CAPACITY = PAGE_SIZE - HEADER - 4


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for operation, count in ((8, 1), (9, 1), (14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[operation] = function, definitions

    def c(number):
        return g.constant(number)

    def v(variable):
        return g.local_value(variable)

    def a(args, position):
        return g.argument_value(args[position])

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def different(left, right):
        return eq(eq(left, right), c(0))

    def call(operation, *values):
        function, definitions = imports[operation]
        return g.call(function, definitions, values)

    class Steps:
        def __init__(self, block):
            self.block, self.position = block, 0

        def edge(self, expression):
            g.edge(self.block, expression, 1, self.position)
            self.position += 1

        def declare(self, expression, intention):
            result = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return result

        def require(self, condition, state, exception):
            valid, invalid = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(invalid, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, valid, invalid))

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed overflow pages.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(9, a(args, 0)))
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        next_page = s.declare(call(14, a(args, 0), c(8)), "Read the next page or zero.")
        s.require(op("less", v(next_page), c(MAX_PAGES)), state, "binary_format_exception")
        length = s.declare(call(14, a(args, 0), c(16)), "Read the payload length.")
        s.require(le(v(length), c(CAPACITY)), state, "binary_format_exception")
        s.require(eq(call(14, a(args, 0), c(24)), c(0)), state, "binary_format_exception")
        return v(length), s.position

    validate_fn, validate_args = g.function(2, ("int64",), "int64",
                                             "Validate an overflow page and return its payload length.", validate)

    def checked_range(s, buffer, offset, length, state):
        size = s.declare(g.native_call(6, 11, buffer), "Measure the supplied buffer.")
        s.require(le(c(0), offset), state, "bounds_exception")
        s.require(le(offset, v(size)), state, "bounds_exception")
        s.require(le(c(0), length), state, "bounds_exception")
        s.require(le(length, op("subtract", v(size), offset)), state, "bounds_exception")

    def write(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the page, next index and source before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(different(a(args, 0), a(args, 2)), state, "bounds_exception")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "numeric_range_exception")
        s.require(le(a(args, 4), c(CAPACITY)), state, "bounds_exception")
        checked_range(s, a(args, 2), a(args, 3), a(args, 4), state)
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(call(15, a(args, 0), c(8), a(args, 1)))
        s.edge(call(15, a(args, 0), c(16), a(args, 4)))
        s.edge(g.native_call(6, 15, a(args, 2), a(args, 3), a(args, 0), c(HEADER), a(args, 4)))
        return call(8, a(args, 0)), s.position

    g.function(1, ("int64",) * 5, "int64", "Initialize an overflow page from a buffer slice.", write)

    def next_page(block, args):
        s = Steps(block)
        s.edge(g.call(validate_fn, validate_args, (a(args, 0),)))
        return call(14, a(args, 0), c(8)), s.position

    g.function(3, ("int64",), "int64", "Return the next page or zero.", next_page)

    def read(block, args):
        s = Steps(block)
        length = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the page.")
        s.require(different(a(args, 0), a(args, 2)), length, "bounds_exception")
        s.require(le(c(0), a(args, 1)), length, "bounds_exception")
        s.require(le(a(args, 1), v(length)), length, "bounds_exception")
        s.require(le(c(0), a(args, 4)), length, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(length), a(args, 1))), length, "bounds_exception")
        checked_range(s, a(args, 2), a(args, 3), a(args, 4), length)
        s.edge(g.native_call(6, 15, a(args, 0), op("add", c(HEADER), a(args, 1)),
                             a(args, 2), a(args, 3), a(args, 4)))
        return a(args, 4), s.position

    g.function(4, ("int64",) * 5, "int64", "Copy a checked payload slice to another buffer.", read)

    def set_next(block, args):
        s = Steps(block)
        state = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the existing page.")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "numeric_range_exception")
        s.edge(call(15, a(args, 0), c(8), a(args, 1)))
        return call(8, a(args, 0)), s.position

    g.function(5, ("int64",) * 2, "int64", "Update the next page and reseal the overflow page.", set_next)
    g.function(6, (), "int64", "Return the maximum payload length.",
               lambda block, args: (c(CAPACITY), 0))
    document = g.document()
    document["metadata"][0]["library_id"] = 20
    return document


if __name__ == "__main__":
    print_document(build())
