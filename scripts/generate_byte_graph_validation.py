"""Generate ten-table signed-graph and byte-constant validation."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    imports = {}
    for library, operations in ((49, ((3, ("int64",) * 9),)), (56, ((1, ("int64",) * 8),)),
                                (45, ((4, ("int64",) * 13 + ("text",) * 4),))):
        for operation, types in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(types, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions

    def a(args, position):
        return g.argument_value(args[position])

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def validate(block, args):
        base = g.declare(block, 0, call(49, 3, *(a(args, i) for i in range(9))),
                         "Validate the signed graph except its byte table.")
        byte_count = g.declare(block, 1, call(56, 1, *(a(args, i) for i in range(8))),
                               "Validate the byte constants and their node kinds.")
        return g.binary("add", g.local_value(base), g.local_value(byte_count)), 2

    validate_fn, validate_args = g.function(
        1, ("int64",) * 9, "int64", "Validate a ten-table signed-edge graph and byte constants.", validate)

    def commit(block, args):
        state = g.declare(block, 0, g.constant(0), "Isolate validation workspace from commit handles.")
        for position, index in enumerate((1, 3, 4, 5), 1):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            equal = g.binary("equal", a(args, 13), a(args, index))
            g.edge(no, g.assign(state, g.fail("bounds_exception")), 1, 0)
            g.edge(block, g.branch(g.binary("equal", equal, g.constant(0)), yes, no), 1, position)
        g.edge(block, g.call(validate_fn, validate_args,
                             (a(args, 0), *(a(args, i) for i in range(6, 13)), a(args, 13))), 1, 5)
        return call(45, 4, *(a(args, i) for i in range(13)),
                    *(a(args, i) for i in range(14, 18))), 6

    g.function(2, ("int64",) * 14 + ("text",) * 4, "int64",
               "Validate and journal a ten-table signed-edge graph.", commit)
    document = g.document()
    document["metadata"][0]["library_id"] = 57
    return document


if __name__ == "__main__":
    print_document(build())
