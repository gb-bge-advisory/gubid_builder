"""Generate a checked fixed-root tree verifier with overflow values."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER


def build():
    g = Graph()
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation in (10, 17):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((14, 2),)), (11, ((6, 1),)), (13, ((1, 1), (3, 2), (4, 4), (7, 2))),
        (14, ((2, 1),)), (18, ((4, 3), (9, 1))), (23, ((3, 1), (10, 4))),
    ):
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

    def entry(index):
        return op("add", c(ROUTING_HEADER), op("multiply", index, c(ENTRY)))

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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def verify(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        pages = s.declare(call(11, 6, v(cache)), "Count physical pages.")
        state = s.declare(c(0), "Check isolated work and ownership buffers.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(1, 5)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (1, 2, 3):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), v(pages)), state, "bounds_exception")
        s.require(op("less", c(2), v(pages)), state, "binary_format_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(14, 2, a(args, 1)), "Validate the root routing page.")
        s.edge(g.native_call(6, 14, a(args, 4), c(0), v(pages), c(0)))
        s.edge(g.native_call(6, 13, a(args, 4), c(0), c(1)))
        s.edge(g.native_call(6, 13, a(args, 4), c(1), c(1)))
        cursor = s.declare(c(0), "Claim every leaf before examining overflow references.")
        leaves = s.loop(op("less", v(cursor), v(count)))
        child = leaves.declare(call(9, 14, a(args, 1), op("add", entry(v(cursor)), c(8))),
                               "Read the leaf page ID.")
        leaves.require(op("less", c(1), v(child)), state, "binary_format_exception")
        leaves.require(op("less", v(child), v(pages)), state, "binary_format_exception")
        leaves.require(eq(g.native_call(6, 12, a(args, 4), v(child)), c(0)), state, "binary_format_exception")
        leaves.edge(g.native_call(6, 13, a(args, 4), v(child), c(1)))
        leaves.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(g.assign(cursor, c(0)))
        lower = s.declare(c(0), "Track the exclusive lower routing bound.")
        total = s.declare(c(0), "Count all validated keys.")
        scan = s.loop(op("less", v(cursor), v(count)))
        upper = scan.declare(call(9, 14, a(args, 1), entry(v(cursor))), "Read the inclusive upper bound.")
        child = scan.declare(call(9, 14, a(args, 1), op("add", entry(v(cursor)), c(8))),
                             "Read the leaf page ID.")
        scan.edge(call(18, 4, a(args, 0), v(child), a(args, 2)))
        scan.edge(call(13, 1, a(args, 2)))
        key = scan.declare(call(13, 7, a(args, 2), c(0)), "Enumerate keys in the leaf.")
        records = scan.loop(op("less", c(0), v(key)))
        records.require(op("less", v(lower), v(key)), state, "binary_format_exception")
        records.require(le(v(key), v(upper)), state, "binary_format_exception")
        length = records.declare(call(13, 3, a(args, 2), v(key)), "Measure the stored value envelope.")
        envelope = records.declare(g.native_call(6, 10, v(length)), "Allocate the exact envelope buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 2), v(key), v(envelope), c(0)))
        kind = body.declare(call(23, 3, v(envelope)), "Validate the tagged value.")
        external, _ = body.branch(eq(v(kind), c(1)))
        external.edge(call(23, 10, v(envelope), a(args, 0), a(args, 3), a(args, 4)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        records.edge(g.assign(total, op("add", v(total), c(1))))
        records.edge(g.assign(key, call(13, 7, a(args, 2), v(key))))
        scan.edge(g.assign(lower, v(upper)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        cursor2 = s.declare(c(0), "Reject every unowned physical page.")
        owned = s.loop(op("less", v(cursor2), v(pages)))
        owned.require(eq(g.native_call(6, 12, a(args, 4), v(cursor2)), c(1)),
                      state, "binary_format_exception")
        owned.edge(g.assign(cursor2, op("add", v(cursor2), c(1))))
        return v(total), s.position

    g.function(1, ("int64",) * 5, "int64",
               "Validate a fixed-root tree with uniquely owned overflow values.", verify)
    document = g.document()
    document["metadata"][0]["library_id"] = 24
    return document


if __name__ == "__main__":
    print_document(build())
