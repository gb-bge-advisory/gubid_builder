"""Generate checked UTF-8 operations over positioned byte buffers."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()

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

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def check_range(s, buffer, offset, length, state):
        size = s.declare(g.native_call(6, 11, buffer), "Measure the byte buffer.")
        s.require(le(c(0), offset), state, "bounds_exception")
        s.require(le(offset, v(size)), state, "bounds_exception")
        s.require(le(c(0), length), state, "bounds_exception")
        s.require(le(length, op("subtract", v(size), offset)), state, "bounds_exception")

    def decode(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the range and the first UTF-8 sequence.")
        check_range(s, a(args, 0), a(args, 1), a(args, 2), state)
        s.require(op("less", c(0), a(args, 2)), state, "binary_format_exception")
        first = s.declare(g.native_call(6, 12, a(args, 0), a(args, 1)), "Read the leading byte.")
        width = s.declare(c(0), "Determine the sequence width.")
        scalar = s.declare(c(0), "Decode the scalar value.")
        ascii_case, multi = s.branch(op("less", v(first), c(128)))
        ascii_case.edge(g.assign(width, c(1)))
        ascii_case.edge(g.assign(scalar, v(first)))
        two, other = multi.branch(op("less", v(first), c(224)))
        two.require(le(c(194), v(first)), state, "binary_format_exception")
        two.edge(g.assign(width, c(2)))
        two.edge(g.assign(scalar, op("subtract", v(first), c(192))))
        three, four = other.branch(op("less", v(first), c(240)))
        three.edge(g.assign(width, c(3)))
        three.edge(g.assign(scalar, op("subtract", v(first), c(224))))
        four.require(le(v(first), c(244)), state, "binary_format_exception")
        four.edge(g.assign(width, c(4)))
        four.edge(g.assign(scalar, op("subtract", v(first), c(240))))
        s.require(le(v(width), a(args, 2)), state, "binary_format_exception")
        index = s.declare(c(1), "Read each continuation byte.")
        loop = s.loop(op("less", v(index), v(width)))
        byte = loop.declare(g.native_call(6, 12, a(args, 0), op("add", a(args, 1), v(index))),
                            "Read a continuation byte.")
        loop.require(le(c(128), v(byte)), state, "binary_format_exception")
        loop.require(le(v(byte), c(191)), state, "binary_format_exception")
        loop.edge(g.assign(scalar, op("add", op("multiply", v(scalar), c(64)),
                                      op("subtract", v(byte), c(128)))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        is_two, _ = s.branch(eq(v(width), c(2)))
        is_two.require(le(c(128), v(scalar)), state, "binary_format_exception")
        is_three, _ = s.branch(eq(v(width), c(3)))
        is_three.require(le(c(2048), v(scalar)), state, "binary_format_exception")
        is_four, _ = s.branch(eq(v(width), c(4)))
        is_four.require(le(c(65536), v(scalar)), state, "binary_format_exception")
        s.require(le(v(scalar), c(0x10FFFF)), state, "binary_format_exception")
        surrogate, _ = s.branch(le(c(0xD800), v(scalar)))
        surrogate.require(le(c(0xE000), v(scalar)), state, "binary_format_exception")
        return op("add", op("multiply", v(scalar), c(8)), v(width)), s.position

    decode_fn, decode_args = g.function(
        2, ("int64",) * 3, "int64", "Decode the first scalar as scalar times eight plus byte width.", decode)

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the entire requested byte range.")
        check_range(s, a(args, 0), a(args, 1), a(args, 2), state)
        cursor = s.declare(c(0), "Track the byte offset.")
        count = s.declare(c(0), "Count Unicode scalar values.")
        loop = s.loop(op("less", v(cursor), a(args, 2)))
        decoded = loop.declare(g.call(decode_fn, decode_args,
                                      (a(args, 0), op("add", a(args, 1), v(cursor)),
                                       op("subtract", a(args, 2), v(cursor)))),
                               "Validate the next scalar.")
        loop.edge(g.assign(cursor, op("add", v(cursor), op("remainder", v(decoded), c(8)))))
        loop.edge(g.assign(count, op("add", v(count), c(1))))
        return v(count), s.position

    g.function(1, ("int64",) * 3, "int64", "Validate UTF-8 bytes and count Unicode scalar values.", validate)

    def first_field(block, args, scalar):
        s = Steps(block)
        result = s.declare(g.call(decode_fn, decode_args, tuple(a(args, i) for i in range(3))),
                           "Decode and validate the first scalar.")
        return op("divide" if scalar else "remainder", v(result), c(8)), s.position

    g.function(3, ("int64",) * 3, "int64", "Decode the first Unicode scalar value.",
               lambda block, args: first_field(block, args, True))
    g.function(4, ("int64",) * 3, "int64", "Return the first UTF-8 sequence width.",
               lambda block, args: first_field(block, args, False))

    def encode(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the scalar and destination before writing.")
        s.require(le(c(0), a(args, 0)), state, "numeric_range_exception")
        s.require(le(a(args, 0), c(0x10FFFF)), state, "numeric_range_exception")
        surrogate, _ = s.branch(le(c(0xD800), a(args, 0)))
        surrogate.require(le(c(0xE000), a(args, 0)), state, "numeric_range_exception")
        width = s.declare(c(1), "Determine the encoded width.")
        two, _ = s.branch(le(c(128), a(args, 0)))
        two.edge(g.assign(width, c(2)))
        three, _ = s.branch(le(c(2048), a(args, 0)))
        three.edge(g.assign(width, c(3)))
        four, _ = s.branch(le(c(65536), a(args, 0)))
        four.edge(g.assign(width, c(4)))
        check_range(s, a(args, 1), a(args, 2), v(width), state)
        scalar = s.declare(a(args, 0), "Write continuation bytes from right to left.")
        index = s.declare(op("subtract", v(width), c(1)), "Track the output position.")
        loop = s.loop(op("less", c(0), v(index)))
        loop.edge(g.native_call(6, 13, a(args, 1), op("add", a(args, 2), v(index)),
                                op("add", c(128), op("remainder", v(scalar), c(64)))))
        loop.edge(g.assign(scalar, op("divide", v(scalar), c(64))))
        loop.edge(g.assign(index, op("subtract", v(index), c(1))))
        leading = s.declare(c(0), "Select the leading-byte prefix.")
        two, _ = s.branch(eq(v(width), c(2)))
        two.edge(g.assign(leading, c(192)))
        three, _ = s.branch(eq(v(width), c(3)))
        three.edge(g.assign(leading, c(224)))
        four, _ = s.branch(eq(v(width), c(4)))
        four.edge(g.assign(leading, c(240)))
        s.edge(g.native_call(6, 13, a(args, 1), a(args, 2), op("add", v(leading), v(scalar))))
        return v(width), s.position

    g.function(5, ("int64",) * 3, "int64", "Encode one Unicode scalar into a byte buffer.", encode)
    document = g.document()
    document["metadata"][0]["library_id"] = 28
    return document


if __name__ == "__main__":
    print_document(build())
