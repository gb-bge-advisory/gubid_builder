"""Generate a fixed-size tree-value codec for allocation bitmap ranges."""

from gubid.spec import NodeKind as K
from scripts.generate_allocation_bitmap import CAPACITY
from scripts.generate_page_io import Graph, MAX_PAGES, print_document


MAGIC = b"GUBIDBR1"
SIZE = 32


def build():
    g = Graph()
    imports = {}
    for library, operation, count in ((9, 14, 2), (9, 15, 3), (25, 2, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library {library} operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, position):
        return g.argument_value(args[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def call(library, operation, *values):
        function, definitions = imports[library, operation]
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
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

        def require(self, condition, state, exception):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

    def constraints(s, first, count, bitmap, state, exception):
        s.require(le(c(2), first), state, exception)
        s.require(op("less", first, c(MAX_PAGES)), state, exception)
        s.require(le(c(1), count), state, exception)
        s.require(le(count, c(CAPACITY)), state, exception)
        s.require(le(count, op("subtract", c(MAX_PAGES), first)), state, exception)
        s.require(le(c(2), bitmap), state, exception)
        s.require(op("less", bitmap, c(MAX_PAGES)), state, exception)

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed descriptors.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(SIZE)), state, "binary_format_exception")
        for offset, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(offset)), c(byte)),
                      state, "binary_format_exception")
        first = s.declare(field(a(args, 0), 8), "Read the first managed page.")
        count = s.declare(field(a(args, 0), 16), "Read the managed page count.")
        bitmap = s.declare(field(a(args, 0), 24), "Read the bitmap page ID.")
        constraints(s, v(first), v(count), v(bitmap), state, "binary_format_exception")
        return c(0), s.position

    validate_fn, validate_args = g.function(2, ("int64",), "int64",
                                             "Validate a bitmap range descriptor.", validate)

    def checked(s, buffer):
        s.edge(g.call(validate_fn, validate_args, (buffer,)))

    def encode(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the output and all fields before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(SIZE)), state, "bounds_exception")
        constraints(s, a(args, 1), a(args, 2), a(args, 3), state, "bounds_exception")
        for offset, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(offset), c(byte)))
        for index, offset in enumerate((8, 16, 24), 1):
            s.edge(call(9, 15, a(args, 0), c(offset), a(args, index)))
        return c(0), s.position

    g.function(1, ("int64",) * 4, "int64", "Encode a validated descriptor.", encode)

    def read(block, args, offset):
        s = Steps(block)
        checked(s, a(args, 0))
        return field(a(args, 0), offset), s.position

    for external, offset, name in ((3, 8, "first managed page"),
                                   (4, 16, "managed page count"), (5, 24, "bitmap page ID")):
        g.function(external, ("int64",), "int64", f"Read the {name}.",
                   lambda block, args, offset=offset: read(block, args, offset))

    def contains(block, args):
        s = Steps(block)
        checked(s, a(args, 0))
        state = s.declare(c(0), "Check the physical page ID.")
        s.require(le(c(2), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
        first = s.declare(field(a(args, 0), 8), "Read the range start.")
        count = s.declare(field(a(args, 0), 16), "Read the range length.")
        return op("multiply", le(v(first), a(args, 1)),
                  op("less", a(args, 1), op("add", v(first), v(count)))), s.position

    g.function(6, ("int64",) * 2, "int64", "Test membership in the half-open range.", contains)

    def compatible(block, args):
        s = Steps(block)
        checked(s, a(args, 0))
        checked(s, a(args, 1))
        first = s.declare(field(a(args, 0), 8), "Read the first range start.")
        count = s.declare(field(a(args, 0), 16), "Read the first range length.")
        second = s.declare(field(a(args, 1), 8), "Read the second range start.")
        second_count = s.declare(field(a(args, 1), 16), "Read the second range length.")
        separated = op("add", le(op("add", v(first), v(count)), v(second)),
                       le(op("add", v(second), v(second_count)), v(first)))
        unique = eq(eq(field(a(args, 0), 24), field(a(args, 1), 24)), c(0))
        return op("multiply", separated, unique), s.position

    g.function(7, ("int64",) * 2, "int64", "Test disjoint ranges and distinct bitmap IDs.", compatible)

    def matches(block, args):
        s = Steps(block)
        checked(s, a(args, 0))
        s.edge(call(25, 2, a(args, 1)))
        first_matches = eq(field(a(args, 0), 8), field(a(args, 1), 8))
        count_matches = eq(field(a(args, 0), 16), field(a(args, 1), 16))
        return op("multiply", first_matches, count_matches), s.position

    g.function(8, ("int64",) * 2, "int64", "Compare with a validated loaded bitmap range.", matches)
    document = g.document()
    document["metadata"][0]["library_id"] = 60
    return document


if __name__ == "__main__":
    print_document(build())
