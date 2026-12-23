"""Generate portable GUBID bit-pattern utilities for signed int64 values."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    for operation in ("bit_and", "bit_or", "bit_shift_left", "bit_shift_right"):
        g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS[f"{operation}_int64"])
        for side in ("left", "right"):
            definition = BUILTINS[f"{operation}_{side}_argument"]
            g.node(K.ARGUMENT_DEFINITION, node_id=definition)
            g.edge(definition, BUILTINS["int64_type"], 2, 0)
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["bit_not_int64"])
    g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS["bit_not_value_argument"])
    g.edge(BUILTINS["bit_not_value_argument"], BUILTINS["int64_type"], 2, 0)

    def c(number):
        return g.constant(number)

    def v(variable):
        return g.local_value(variable)

    def a(arguments, position):
        return g.argument_value(arguments[position])

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def invert(value):
        return g.call(BUILTINS["bit_not_int64"], (BUILTINS["bit_not_value_argument"],), (value,))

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

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

        def require(self, condition, state):
            _, invalid = self.branch(condition)
            invalid.edge(g.assign(state, g.fail("numeric_range_exception")))

    def count_bits(block, arguments):
        s = Steps(block)
        value = s.declare(a(arguments, 0), "Track the remaining bits.")
        count = s.declare(c(0), "Count set bits.")
        byte = s.declare(c(0), "Count each byte in parallel.")
        loop = s.loop(eq(eq(v(value), c(0)), c(0)))
        loop.edge(g.assign(byte, op("bit_and", v(value), c(255))))
        loop.edge(g.assign(byte, op("subtract", v(byte),
                                    op("bit_and", op("bit_shift_right", v(byte), c(1)), c(85)))))
        loop.edge(g.assign(byte, op("add", op("bit_and", v(byte), c(51)),
                                    op("bit_and", op("bit_shift_right", v(byte), c(2)), c(51)))))
        loop.edge(g.assign(byte, op("bit_and", op("add", v(byte), op("bit_shift_right", v(byte), c(4))), c(15))))
        loop.edge(g.assign(count, op("add", v(count), v(byte))))
        loop.edge(g.assign(value, op("bit_shift_right", v(value), c(8))))
        return v(count), s.position

    count_fn, count_args = g.function(1, ("int64",), "int64", "Count set bits.", count_bits)

    def zeros(block, arguments, leading):
        s = Steps(block)
        value = s.declare(a(arguments, 0), "Track the remaining bits.")
        count = s.declare(c(0), "Count zero bits.")
        zero, nonzero = s.branch(eq(v(value), c(0)))
        zero.edge(g.assign(count, c(64)))
        mask = c(-(2**63) if leading else 1)
        loop = nonzero.loop(eq(op("bit_and", v(value), mask), c(0)))
        loop.edge(g.assign(count, op("add", v(count), c(1))))
        loop.edge(g.assign(value, op("bit_shift_left" if leading else "bit_shift_right", v(value), c(1))))
        return v(count), s.position

    leading_fn, leading_args = g.function(
        2, ("int64",), "int64", "Count leading zero bits, or 64 for zero.",
        lambda block, arguments: zeros(block, arguments, True))
    trailing_fn, trailing_args = g.function(
        3, ("int64",), "int64", "Count trailing zero bits, or 64 for zero.",
        lambda block, arguments: zeros(block, arguments, False))

    def reverse(block, arguments):
        s = Steps(block)
        value = s.declare(a(arguments, 0), "Read the input from least to most significant bit.")
        result = s.declare(c(0), "Accumulate the reversed pattern.")
        count = s.declare(c(0), "Visit exactly 64 bits.")
        loop = s.loop(op("less", v(count), c(64)))
        loop.edge(g.assign(result, op("bit_or", op("bit_shift_left", v(result), c(1)),
                                      op("bit_and", v(value), c(1)))))
        loop.edge(g.assign(value, op("bit_shift_right", v(value), c(1))))
        loop.edge(g.assign(count, op("add", v(count), c(1))))
        return v(result), s.position

    g.function(4, ("int64",), "int64", "Reverse all 64 bits.", reverse)

    def check_range(s, arguments):
        state = s.declare(c(0), "Validate bit-range arguments before shifting.")
        s.require(le(c(0), a(arguments, 1)), state)
        s.require(le(a(arguments, 1), c(64)), state)
        s.require(le(c(0), a(arguments, 2)), state)
        s.require(le(a(arguments, 2), op("subtract", c(64), a(arguments, 1))), state)

    def extract(block, arguments):
        s = Steps(block)
        check_range(s, arguments)
        result = s.declare(c(0), "An empty range yields zero.")
        nonempty, _ = s.branch(op("less", c(0), a(arguments, 2)))
        full, partial = nonempty.branch(eq(a(arguments, 2), c(64)))
        full.edge(g.assign(result, a(arguments, 0)))
        mask = partial.declare(invert(op("bit_shift_left", c(-1), a(arguments, 2))),
                               "Select the requested low bits.")
        partial.edge(g.assign(result, op("bit_and",
                                         op("bit_shift_right", a(arguments, 0), a(arguments, 1)), v(mask))))
        return v(result), s.position

    g.function(5, ("int64",) * 3, "int64", "Extract an unsigned bit range as an int64 pattern.", extract)

    def insert(block, arguments):
        s = Steps(block)
        check_range(s, (arguments[0], arguments[2], arguments[3]))
        result = s.declare(a(arguments, 0), "An empty range preserves the destination.")
        nonempty, _ = s.branch(op("less", c(0), a(arguments, 3)))
        full, partial = nonempty.branch(eq(a(arguments, 3), c(64)))
        full.edge(g.assign(result, a(arguments, 1)))
        low = partial.declare(invert(op("bit_shift_left", c(-1), a(arguments, 3))),
                              "Select the source low bits.")
        mask = partial.declare(op("bit_shift_left", v(low), a(arguments, 2)), "Position the destination mask.")
        cleared = op("bit_and", a(arguments, 0), invert(v(mask)))
        replacement = op("bit_and", op("bit_shift_left", a(arguments, 1), a(arguments, 2)), v(mask))
        partial.edge(g.assign(result, op("bit_or", cleared, replacement)))
        return v(result), s.position

    g.function(6, ("int64",) * 4, "int64", "Replace a bit range with low bits from another pattern.", insert)
    g.function(7, ("int64",), "int64", "Return one when exactly one bit is set.",
               lambda block, arguments: (
                   eq(g.call(count_fn, count_args, (a(arguments, 0),)), c(1)), 0))

    def bit_index(block, arguments, leading):
        s = Steps(block)
        result = s.declare(c(-1), "Use minus one when no bit is set.")
        nonzero, _ = s.branch(eq(eq(a(arguments, 0), c(0)), c(0)))
        if leading:
            index = op("subtract", c(63), g.call(leading_fn, leading_args, (a(arguments, 0),)))
        else:
            index = g.call(trailing_fn, trailing_args, (a(arguments, 0),))
        nonzero.edge(g.assign(result, index))
        return v(result), s.position

    g.function(8, ("int64",), "int64", "Return the highest set-bit index, or -1.",
               lambda block, arguments: bit_index(block, arguments, True))
    g.function(9, ("int64",), "int64", "Return the lowest set-bit index, or -1.",
               lambda block, arguments: bit_index(block, arguments, False))
    document = g.document()
    document["metadata"][0]["library_id"] = 63
    document["metadata"][0]["language_version"] = 12
    return document


if __name__ == "__main__":
    print_document(build())
