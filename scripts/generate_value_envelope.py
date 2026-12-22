"""Generate provisional tagged inline and overflow value envelopes."""

from gubid.spec import NodeKind as K
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import Graph, MAX_PAGES, print_document


MAGIC = b"GUBIDV01"
HEADER = 32
MAX_EXTERNAL = (MAX_PAGES - 1) * CAPACITY


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in ((9, ((14, 2), (15, 3))), (18, ((9, 1),)),
                                (21, ((1, 3), (3, 4), (4, 3), (6, 4), (7, 6)))):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions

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

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def field(buffer, offset):
        return call(9, 14, buffer, c(offset))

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

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed value envelopes.")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the envelope.")
        s.require(le(c(HEADER), v(size)), state, "binary_format_exception")
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        kind = s.declare(field(a(args, 0), 8), "Read the storage kind.")
        length = s.declare(field(a(args, 0), 16), "Read the value length.")
        first = s.declare(field(a(args, 0), 24), "Read the first overflow page.")
        s.require(le(v(kind), c(1)), state, "binary_format_exception")
        inline, external = s.branch(eq(v(kind), c(0)))
        inline.require(eq(v(first), c(0)), state, "binary_format_exception")
        inline.require(eq(v(length), op("subtract", v(size), c(HEADER))), state, "binary_format_exception")
        external.require(eq(v(size), c(HEADER)), state, "binary_format_exception")
        external.require(op("less", c(0), v(length)), state, "binary_format_exception")
        external.require(le(v(length), c(MAX_EXTERNAL)), state, "binary_format_exception")
        external.require(op("less", c(0), v(first)), state, "binary_format_exception")
        external.require(op("less", v(first), c(MAX_PAGES)), state, "binary_format_exception")
        return v(kind), s.position

    valid_fn, valid_args = g.function(3, ("int64",), "int64",
                                      "Validate a value envelope and return its storage kind.", validate)

    def initialize(s, output, kind, length, first):
        s.edge(g.native_call(6, 14, output, c(0), c(HEADER), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, output, c(index), c(byte)))
        for offset, value in ((8, kind), (16, length), (24, first)):
            s.edge(call(9, 15, output, c(offset), value))

    def inline_write(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate source and destination before writing.")
        s.require(different(a(args, 0), a(args, 3)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the source.")
        output_size = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the destination.")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), v(source_size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), op("subtract", v(source_size), a(args, 1))), state, "bounds_exception")
        s.require(le(c(HEADER), v(output_size)), state, "bounds_exception")
        s.require(eq(a(args, 2), op("subtract", v(output_size), c(HEADER))), state, "bounds_exception")
        initialize(s, a(args, 3), c(0), a(args, 2), c(0))
        s.edge(g.native_call(6, 15, a(args, 0), a(args, 1), a(args, 3), c(HEADER), a(args, 2)))
        return c(0), s.position

    g.function(1, ("int64",) * 4, "int64", "Encode an inline value envelope.", inline_write)

    def external_write(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the external value reference.")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(HEADER)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 0)), state, "bounds_exception")
        s.require(le(a(args, 0), c(MAX_EXTERNAL)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
        initialize(s, a(args, 2), c(1), a(args, 0), a(args, 1))
        return c(0), s.position

    g.function(2, ("int64",) * 3, "int64", "Encode a referenced overflow value.", external_write)

    def inspect(block, args, offset):
        s = Steps(block)
        s.edge(g.call(valid_fn, valid_args, (a(args, 0),)))
        return field(a(args, 0), offset), s.position

    g.function(4, ("int64",), "int64", "Return the value length.",
               lambda block, args: inspect(block, args, 16))
    g.function(5, ("int64",), "int64", "Return the first overflow page or zero.",
               lambda block, args: inspect(block, args, 24))

    def read_inline(block, args):
        s = Steps(block)
        kind = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the inline value.")
        s.require(eq(v(kind), c(0)), kind, "bounds_exception")
        s.require(different(a(args, 0), a(args, 2)), kind, "bounds_exception")
        length = s.declare(field(a(args, 0), 16), "Check the source range.")
        s.require(le(c(0), a(args, 1)), kind, "bounds_exception")
        s.require(le(a(args, 1), v(length)), kind, "bounds_exception")
        s.require(le(c(0), a(args, 4)), kind, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(length), a(args, 1))), kind, "bounds_exception")
        target = s.declare(g.native_call(6, 11, a(args, 2)), "Check the destination range.")
        s.require(le(c(0), a(args, 3)), kind, "bounds_exception")
        s.require(le(a(args, 3), v(target)), kind, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(target), a(args, 3))), kind, "bounds_exception")
        s.edge(g.native_call(6, 15, a(args, 0), op("add", c(HEADER), a(args, 1)),
                             a(args, 2), a(args, 3), a(args, 4)))
        return a(args, 4), s.position

    g.function(6, ("int64",) * 5, "int64", "Copy a checked slice of an inline value.", read_inline)

    def check_external(block, args, staged):
        s = Steps(block)
        kind = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate an external reference.")
        s.require(eq(v(kind), c(1)), kind, "bounds_exception")
        s.require(different(a(args, 0), a(args, 1)), kind, "bounds_exception")
        s.require(different(a(args, 0), a(args, 2)), kind, "bounds_exception")
        if staged:
            s.require(different(a(args, 0), call(18, 9, a(args, 1))), kind, "bounds_exception")
        actual = s.declare(call(21, 4 if staged else 1, a(args, 1), field(a(args, 0), 24), a(args, 2)),
                           "Validate the referenced chain.")
        s.require(eq(v(actual), field(a(args, 0), 16)), kind, "binary_format_exception")
        return v(actual), s.position

    g.function(7, ("int64",) * 3, "int64", "Validate an external value through a cache.",
               lambda block, args: check_external(block, args, False))
    g.function(8, ("int64",) * 3, "int64", "Validate an external value through a write set.",
               lambda block, args: check_external(block, args, True))

    def claim_external(block, args, mode):
        s = Steps(block)
        kind = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate an external reference.")
        s.require(eq(v(kind), c(1)), kind, "bounds_exception")
        for index in ((1, 2, 3) if mode != "growth" else (1, 3, 4, 5)):
            s.require(different(a(args, 0), a(args, index)), kind, "bounds_exception")
        if mode != "cache":
            s.require(different(a(args, 0), call(18, 9, a(args, 1))), kind, "bounds_exception")
        if mode == "growth":
            values = (a(args, 1), a(args, 2), a(args, 3), field(a(args, 0), 24), a(args, 4), a(args, 5))
            operation = 7
        else:
            values = (a(args, 1), field(a(args, 0), 24), a(args, 2), a(args, 3))
            operation = 3 if mode == "cache" else 6
        actual = s.declare(call(21, operation, *values), "Claim the referenced chain.")
        s.require(eq(v(actual), field(a(args, 0), 16)), kind, "binary_format_exception")
        return v(actual), s.position

    g.function(9, ("int64",) * 4, "int64", "Validate and claim an external value through a cache.",
               lambda block, args: claim_external(block, args, "cache"))
    g.function(10, ("int64",) * 4, "int64", "Validate and claim an external value through a write set.",
               lambda block, args: claim_external(block, args, "staged"))
    g.function(11, ("int64",) * 6, "int64", "Validate and claim an external value in proposed growth.",
               lambda block, args: claim_external(block, args, "growth"))
    document = g.document()
    document["metadata"][0]["library_id"] = 23
    return document


if __name__ == "__main__":
    print_document(build())
