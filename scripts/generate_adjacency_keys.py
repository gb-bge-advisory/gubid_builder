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
    document = g.document()
    document["metadata"][0]["library_id"] = 71
    return document


if __name__ == "__main__":
    print_document(build())
