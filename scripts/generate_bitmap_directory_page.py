"""Generate a provisional checksummed bitmap-directory page codec.

Pages contain a nonempty, locally validated sequence of range descriptors and
an optional next-page ID. Callers must validate the complete chain, reserve
directory pages, validate the assembled sequence and commit it atomically.
"""

from gubid.spec import NodeKind as K
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDBD1"
HEADER = 32
CAPACITY = (PAGE_SIZE - HEADER - 4) // SIZE


def build():
    g = Graph()
    imports = {}
    for library, operation, count, source, version in (
        (6, 15, 5, 1, 7), (9, 8, 1, 0, None), (9, 9, 1, 0, None),
        (9, 14, 2, 0, None), (9, 15, 3, 0, None), (61, 1, 3, 0, None),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": source, "bundle_version": version})
        imports[library, operation] = function, definitions

    def c(value): return g.constant(value)
    def a(args, index): return g.argument_value(args[index])
    def v(variable): return g.local_value(variable)
    def op(name, left, right): return g.binary(name, left, right)
    def eq(left, right): return op("equal", left, right)
    def le(left, right): return eq(op("less", right, left), c(0))

    def call(library, operation, *values):
        function, definitions = imports[library, operation]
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
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def preflight(s, args):
        state = s.declare(c(0), "Check byte buffers before modifying any output.")
        for i in range(3):
            for j in range(i + 1, 3):
                s.require(eq(eq(a(args, i), a(args, j)), c(0)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        return state

    def check_next(s, next_page, state, exception):
        zero = eq(next_page, c(0))
        valid = op("multiply", le(c(2), next_page), op("less", next_page, c(MAX_PAGES)))
        s.require(eq(op("add", zero, valid), c(1)), state, exception)

    def encode(block, args):
        s = Steps(block)
        state = preflight(s, args)
        check_next(s, a(args, 4), state, "bounds_exception")
        count = s.declare(call(61, 1, a(args, 1), a(args, 2), a(args, 3)),
                          "Validate the local descriptor sequence.")
        s.require(le(c(1), v(count)), state, "bounds_exception")
        s.require(le(v(count), c(CAPACITY)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for offset, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(offset), c(byte)))
        s.edge(call(9, 15, a(args, 0), c(8), v(count)))
        s.edge(call(9, 15, a(args, 0), c(16), a(args, 4)))
        s.edge(call(6, 15, a(args, 1), c(0), a(args, 0), c(HEADER),
                    op("multiply", v(count), c(SIZE))))
        s.edge(call(9, 8, a(args, 0)))
        return v(count), s.position

    g.function(1, ("int64",) * 5, "int64",
               "Encode(page, sequence, descriptor scratch, bitmap IDs, next page) after local "
               "sequence validation; return count. Byte handles must be distinct. Scratch and "
               "bitmap IDs can change on validation failure.", encode)

    def check_header(s, page, state):
        s.edge(call(9, 9, page))
        for offset, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, page, c(offset)), c(byte)),
                      state, "binary_format_exception")
        count = s.declare(call(9, 14, page, c(8)), "Read descriptor count.")
        next_page = s.declare(call(9, 14, page, c(16)), "Read the next page.")
        s.require(le(c(1), v(count)), state, "binary_format_exception")
        s.require(le(v(count), c(CAPACITY)), state, "binary_format_exception")
        check_next(s, v(next_page), state, "binary_format_exception")
        s.require(eq(call(9, 14, page, c(24)), c(0)), state, "binary_format_exception")
        length = op("multiply", v(count), c(SIZE))
        cursor = s.declare(op("add", c(HEADER), length), "Check unused page bytes are zero.")
        loop = s.loop(op("less", v(cursor), c(PAGE_SIZE - 4)))
        loop.require(eq(g.native_call(6, 12, page, v(cursor)), c(0)),
                     state, "binary_format_exception")
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return count, next_page, length

    def decode(block, args):
        s = Steps(block)
        state = preflight(s, args)
        _, next_page, length = check_header(s, a(args, 0), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), length), state, "bounds_exception")
        s.edge(call(6, 15, a(args, 0), c(HEADER), a(args, 1), c(0), length))
        s.edge(call(61, 1, a(args, 1), a(args, 2), a(args, 3)))
        return v(next_page), s.position

    g.function(2, ("int64",) * 4, "int64",
               "Decode(page, sequence, descriptor scratch, bitmap IDs) and return next page. "
               "Sequence length must match the encoded count. Byte handles must be distinct; "
               "discard output and scratch on failure.", decode)

    def count(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page before reading its header.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        count, _, _ = check_header(s, a(args, 0), state)
        return v(count), s.position

    g.function(3, ("int64",), "int64",
               "Check the page envelope and return its descriptor count for sizing. Does not "
               "validate the descriptors; decode before using them.", count)
    document = g.document()
    document["metadata"][0]["library_id"] = 69
    return document


if __name__ == "__main__":
    print_document(build())
