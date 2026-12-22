"""Generate a read-only referential validator for restricted graph stores."""

from gubid.spec import NodeKind as K
from scripts.generate_graph_records import EDGE_SIZE
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    imports = {}
    for library, operations in (
        (18, ((9, 1),)), (27, ((9, 1), (10, 1))), (29, ((3, 8), (9, 7))),
        (30, ((2, 9), (7, 8), (9, 7))),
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

    def different(left, right):
        return eq(eq(left, right), c(0))

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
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

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep both write sets and every work buffer isolated.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        edge_cache = s.declare(call(18, 9, a(args, 7)), "Validate the edge write set.")
        handles = (a(args, 0), v(node_cache), a(args, 7), v(edge_cache),
                   *(a(args, index) for index in (1, 2, 3, 4, 6, 8, 9, 10, 11, 13, 14)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 14)), c(EDGE_SIZE)), state, "bounds_exception")
        s.edge(call(29, 9, *(a(args, index) for index in range(7))))
        count = s.declare(call(30, 9, *(a(args, index) for index in range(7, 14))),
                          "Validate all node and edge records.")
        key = s.declare(call(30, 7, a(args, 7), c(0), *(a(args, index) for index in range(8, 14))),
                        "Find the first edge.")
        loop = s.loop(op("less", c(0), v(key)))
        loop.edge(call(30, 2, a(args, 7), v(key), *(a(args, index) for index in range(8, 12)),
                       a(args, 14), a(args, 12), a(args, 13)))
        source = loop.declare(call(27, 9, a(args, 14)), "Read the source ID.")
        target = loop.declare(call(27, 10, a(args, 14)), "Read the target ID.")
        has_source, _ = loop.branch(op("less", c(0), v(source)))
        has_source.require(eq(call(29, 3, a(args, 0), v(source), *(a(args, i) for i in range(1, 7))), c(1)),
                           state, "binary_format_exception")
        loop.require(eq(call(29, 3, a(args, 0), v(target), *(a(args, i) for i in range(1, 7))), c(1)),
                     state, "binary_format_exception")
        loop.edge(g.assign(key, call(30, 7, a(args, 7), v(key),
                                     *(a(args, index) for index in range(8, 14)))))
        return v(count), s.position

    g.function(1, ("int64",) * 15, "int64",
               "Validate restricted graph records and edge endpoint references.", validate)
    document = g.document()
    document["metadata"][0]["library_id"] = 31
    return document


if __name__ == "__main__":
    print_document(build())
