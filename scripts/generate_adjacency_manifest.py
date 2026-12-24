"""Generate the experimental GUBID adjacency manifest page codec."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDM01"


def build():
    g = Graph()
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

    def a(args, position):
        return g.argument_value(args[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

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
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def check_roots(s, state, outgoing, incoming, exception):
        for root in (outgoing, incoming):
            s.require(op("less", c(1), root), state, exception)
            s.require(op("less", root, c(MAX_PAGES)), state, exception)
        s.require(op("equal", op("equal", outgoing, incoming), c(0)), state, exception)

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the complete destination and both root IDs before writing.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        check_roots(s, state, a(args, 1), a(args, 2), "numeric_range_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(call(15, a(args, 0), c(8), a(args, 1)))
        s.edge(call(15, a(args, 0), c(16), a(args, 2)))
        return call(8, a(args, 0)), s.position

    g.function(1, ("int64",) * 3, "int64", "Initialize a checksummed adjacency index manifest.", initialize,
               parameter_intentions=("Live 4096-byte destination buffer.", "Outgoing adjacency root page ID.",
                                     "Incoming adjacency root page ID."),
               result_intention="Zero after writing the page; invalid inputs raise an error.",
               return_argument_intention="Zero after the manifest is initialized.")

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject a malformed or noncanonical manifest.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(9, a(args, 0)))
        for index, byte in enumerate(MAGIC):
            s.require(op("equal", g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        outgoing = s.declare(call(14, a(args, 0), c(8)), "Read the outgoing root page ID.")
        incoming = s.declare(call(14, a(args, 0), c(16)), "Read the incoming root page ID.")
        check_roots(s, state, v(outgoing), v(incoming), "binary_format_exception")
        cursor = s.declare(c(24), "Check the reserved payload remains zero.")
        body = s.loop(op("less", v(cursor), c(PAGE_SIZE - 4)))
        body.require(op("equal", g.native_call(6, 12, a(args, 0), v(cursor)), c(0)),
                     state, "binary_format_exception")
        body.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return c(0), s.position

    valid, valid_args = g.function(
        2, ("int64",), "int64", "Validate a canonical checksummed adjacency manifest.", validate,
        parameter_intentions=("Live 4096-byte buffer containing the manifest.",),
        result_intention="Zero for a valid page; malformed pages raise an error.",
        return_argument_intention="Zero when the manifest is valid.")

    def get_root(block, args, offset):
        s = Steps(block)
        s.edge(g.call(valid, valid_args, (a(args, 0),)))
        return call(14, a(args, 0), c(offset)), s.position

    for external, offset, direction in ((3, 8, "outgoing"), (4, 16, "incoming")):
        g.function(external, ("int64",), "int64", f"Read the {direction} adjacency root from a valid manifest.",
                   lambda block, args, offset=offset: get_root(block, args, offset),
                   parameter_intentions=("Live 4096-byte buffer containing the manifest.",),
                   result_intention=f"The {direction} root page ID; malformed pages raise an error.",
                   return_argument_intention=f"The validated {direction} root page ID.")
    document = g.document()
    document["metadata"][0]["library_id"] = 75
    return document


if __name__ == "__main__":
    print_document(build())
