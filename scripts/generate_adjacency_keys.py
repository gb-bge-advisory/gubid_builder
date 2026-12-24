"""Generate experimental GUBID adjacency key encoders."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


MIN_INT64 = -(2**63)


def build():
    g = Graph()

    def c(value):
        return g.constant(value)

    def a(args, index):
        return g.argument_value(args[index])

    def op(name, left, right):
        return g.binary(name, left, right)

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

        def require(self, condition, state):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("bounds_exception")), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def encode(block, args, incoming):
        steps = Steps(block)
        state = steps.declare(c(0), "Check the destination and node IDs before writing.")
        node_fields = 2 if incoming else 1
        output = 4 if incoming else 3
        length = 32 if incoming else 24
        for index in range(node_fields):
            minimum = 1 if incoming and index == 0 else 0
            steps.require(op("equal", op("less", a(args, index), c(minimum)), c(0)), state)
        steps.require(op("equal", g.native_call(6, 11, a(args, output)), c(length)), state)
        for index in range(node_fields + 2):
            number = steps.declare(a(args, index), "Value to encode in ordered big-endian form.")
            high_bit = steps.declare(c(0), "Bias nonnegative signed values into the upper half.")
            if index >= node_fields:
                negative, nonnegative = steps.branch(op("less", g.local_value(number), c(0)))
                negative.edge(g.assign(number, op("subtract", g.local_value(number), c(MIN_INT64))))
                nonnegative.edge(g.assign(high_bit, c(128)))
            for byte in range(8):
                part = op("remainder",
                          op("divide", g.local_value(number), c(256 ** (7 - byte))), c(256))
                if byte == 0:
                    part = op("add", part, g.local_value(high_bit))
                steps.edge(g.native_call(6, 13, a(args, output), c(index * 8 + byte), part))
        return c(0), steps.position

    g.function(1, ("int64",) * 4, "int64",
               "Encode an outgoing adjacency key ordered by source, position and edge ID.",
               lambda block, args: encode(block, args, False),
               parameter_intentions=("Source node ID, or zero for a root edge.",
                                     "Signed edge position.", "Signed edge ID.",
                                     "Live 24-byte destination buffer."),
               result_intention="Zero after writing the complete key; invalid input raises an error.",
               return_argument_intention="Zero after successful encoding.")
    g.function(2, ("int64",) * 5, "int64",
               "Encode an incoming adjacency key ordered by target, source, position and edge ID.",
               lambda block, args: encode(block, args, True),
               parameter_intentions=("Positive target node ID.", "Source node ID, or zero for a root edge.",
                                     "Signed edge position.", "Signed edge ID.",
                                     "Live 32-byte destination buffer."),
               result_intention="Zero after writing the complete key; invalid input raises an error.",
               return_argument_intention="Zero after successful encoding.")

    def compare(block, args):
        steps = Steps(block)
        state = steps.declare(c(0), "Check both key buffers before comparing.")
        size = steps.declare(g.native_call(6, 11, a(args, 0)), "Measure the fixed-size key.")
        steps.require(op("equal", g.native_call(6, 11, a(args, 1)), g.local_value(size)), state)
        valid = op("add", op("equal", g.local_value(size), c(24)),
                   op("equal", g.local_value(size), c(32)))
        steps.require(op("equal", valid, c(1)), state)
        cursor = steps.declare(c(0), "Index of the next byte to compare.")
        order = steps.declare(c(0), "Zero until the first differing byte determines the order.")
        condition = op("multiply", op("less", g.local_value(cursor), g.local_value(size)),
                       op("equal", g.local_value(order), c(0)))
        loop = steps.loop(condition)
        left = loop.declare(g.native_call(6, 12, a(args, 0), g.local_value(cursor)), "Byte from the first key.")
        right = loop.declare(g.native_call(6, 12, a(args, 1), g.local_value(cursor)), "Byte from the second key.")
        smaller, not_smaller = loop.branch(op("less", g.local_value(left), g.local_value(right)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", g.local_value(right), g.local_value(left)))
        greater.edge(g.assign(order, c(1)))
        loop.edge(g.assign(cursor, op("add", g.local_value(cursor), c(1))))
        return g.local_value(order), steps.position

    g.function(3, ("int64",) * 2, "int64",
               "Compare two equal-size encoded adjacency keys in unsigned byte order.", compare,
               parameter_intentions=("Live 24- or 32-byte first key buffer.",
                                     "Live second key buffer of the same size."),
               result_intention="Negative one, zero or one in unsigned lexicographic byte order.",
               return_argument_intention="The ordering of the first key relative to the second.")

    def field(block, args):
        steps = Steps(block)
        state = steps.declare(c(0), "Check the key shape and requested field.")
        size = steps.declare(g.native_call(6, 11, a(args, 0)), "Measure the fixed-size key.")
        valid = op("add", op("equal", g.local_value(size), c(24)),
                   op("equal", g.local_value(size), c(32)))
        steps.require(op("equal", valid, c(1)), state)
        steps.require(op("equal", op("less", a(args, 1), c(0)), c(0)), state)
        steps.require(op("less", a(args, 1), op("divide", g.local_value(size), c(8))), state)
        steps.require(op("less", g.native_call(6, 12, a(args, 0), c(0)), c(128)), state)
        incoming, _ = steps.branch(op("equal", g.local_value(size), c(32)))
        incoming.require(op("less", g.native_call(6, 12, a(args, 0), c(8)), c(128)), state)
        target_sum = incoming.declare(c(0), "Check that the incoming target node is positive.")
        for index in range(8):
            incoming.edge(g.assign(target_sum, op("add", g.local_value(target_sum),
                                                   g.native_call(6, 12, a(args, 0), c(index)))))
        incoming.require(op("equal", op("equal", g.local_value(target_sum), c(0)), c(0)), state)
        node_fields = steps.declare(c(1), "Count the unsigned node fields in this key.")
        incoming, _ = steps.branch(op("equal", g.local_value(size), c(32)))
        incoming.edge(g.assign(node_fields, c(2)))
        signed = steps.declare(op("equal", op("less", a(args, 1), g.local_value(node_fields)), c(0)),
                               "Signed position and edge ID fields use biased ordering.")
        offset = steps.declare(op("multiply", a(args, 1), c(8)), "Locate the selected field.")
        first = steps.declare(g.native_call(6, 12, a(args, 0), g.local_value(offset)), "Read its first byte.")
        negative = steps.declare(c(0), "Remember whether the signed field represents a negative value.")
        signed_branch, _ = steps.branch(g.local_value(signed))
        low, high = signed_branch.branch(op("less", g.local_value(first), c(128)))
        low.edge(g.assign(negative, c(1)))
        high.edge(g.assign(first, op("subtract", g.local_value(first), c(128))))
        value = steps.declare(g.local_value(first), "Accumulate the remaining seven bytes without overflow.")
        for index in range(1, 8):
            steps.edge(g.assign(value, op("add", op("multiply", g.local_value(value), c(256)),
                                          g.native_call(6, 12, a(args, 0),
                                                        op("add", g.local_value(offset), c(index))))))
        negative_branch, _ = steps.branch(g.local_value(negative))
        negative_branch.edge(g.assign(value, op("add", c(MIN_INT64), g.local_value(value))))
        return g.local_value(value), steps.position

    g.function(4, ("int64",) * 2, "int64",
               "Validate an encoded adjacency key and read one signed or node-ID field.", field,
               parameter_intentions=("Live 24- or 32-byte encoded adjacency key buffer.",
                                     "Zero-based field index in the key."),
               result_intention="The selected node ID, signed position or signed edge ID.",
               return_argument_intention="The decoded field value.")
    document = g.document()
    document["metadata"][0]["library_id"] = 71
    return document


if __name__ == "__main__":
    print_document(build())
