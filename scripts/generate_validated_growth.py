"""Generate validated growth commits for signed-edge code catalogs."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build(byte_catalog=False):
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    imports = {}
    for library, operation, parameters in (
        (57 if byte_catalog else 49, 1, ("int64",) * 9),
        (52, 1, ("int64",) * 14 + ("text",) * 4),
        (52, 2, ("int64",) * 14 + ("text",) * 4),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
        prototype, definitions = g.prototype(parameters, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[(library, operation)] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, position):
        return g.argument_value(args[position])

    def eq(left, right):
        return g.binary("equal", left, right)

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def commit(block, args, operation):
        state = g.declare(block, 0, c(0), "Isolate the graph-validation workspace.")
        position = 1
        for index in (4, 5, 6):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("bounds_exception")), 1, 0)
            g.edge(block, g.branch(eq(eq(a(args, 14), a(args, index)), c(0)), yes, no), 1, position)
            position += 1
        g.edge(block, call(57 if byte_catalog else 49, 1, a(args, 0), *(a(args, i) for i in range(7, 14)), a(args, 14)),
               1, position)
        position += 1
        return call(52, operation, *(a(args, i) for i in range(14)), *(a(args, i) for i in range(15, 19))), position

    g.function(1, ("int64",) * 15 + ("text",) * 4, "int64",
               "Validate a signed-edge catalog and journal free-page growth.",
               lambda block, args: commit(block, args, 1))
    g.function(2, ("int64",) * 15 + ("text",) * 4, "int64",
               "Validate a signed-edge catalog and journal free-tail shrinkage.",
               lambda block, args: commit(block, args, 2))
    document = g.document()
    document["metadata"][0]["library_id"] = 58 if byte_catalog else 53
    return document


if __name__ == "__main__":
    print_document(build())
