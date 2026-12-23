"""Generate read-only node-reference checks for typed constant stores."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    imports = {}
    for library, operations in (
        (18, ((9, 1),)), (27, ((3, 1),)), (29, ((2, 9), (6, 8), (9, 7))),
        (33, ((7, 8), (9, 7))), (34, ((7, 8), (9, 7))), (55, ((7, 8), (9, 7))),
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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def validate(block, args, library, kind):
        s = Steps(block)
        state = s.declare(c(0), "Keep write sets, caches and work buffers isolated.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        constant_cache = s.declare(call(18, 9, a(args, 7)), "Validate the constant write set.")
        handles = (a(args, 0), v(node_cache), a(args, 7), v(constant_cache),
                   *(a(args, index) for index in (1, 2, 3, 4, 6, 8, 9, 10, 11, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.edge(call(29, 9, *(a(args, index) for index in range(7))))
        count = s.declare(call(library, 9, *(a(args, index) for index in range(7, 14))),
                          "Validate all constant records.")
        key = s.declare(call(library, 7, a(args, 7), c(0), *(a(args, i) for i in range(8, 14))),
                        "Find the first constant.")
        scan = s.loop(op("less", c(0), v(key)))
        length = scan.declare(call(29, 6, a(args, 0), v(key), *(a(args, i) for i in range(1, 7))),
                              "Measure the corresponding node.")
        scan.require(op("less", c(0), v(length)), state, "binary_format_exception")
        record = scan.declare(g.native_call(6, 10, v(length)), "Allocate the node record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(29, 2, a(args, 0), v(key), *(a(args, i) for i in range(1, 5)),
                       v(record), a(args, 5), a(args, 6)))
        body.require(eq(call(27, 3, v(record)), c(kind)), state, "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, v(record)))
        scan.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (body.block, cleanup.block)))
        scan.edge(g.assign(key, call(library, 7, a(args, 7), v(key), *(a(args, i) for i in range(8, 14)))))
        return v(count), s.position

    for operation, library, kind in ((1, 33, K.INTEGER_CONSTANT), (2, 34, K.TEXT_CONSTANT),
                                     (3, 55, K.BYTES_CONSTANT)):
        g.function(operation, ("int64",) * 14, "int64", "Validate constant records and matching node kinds.",
                   lambda block, args, library=library, kind=kind: validate(block, args, library, kind))
    document = g.document()
    document["metadata"][0]["library_id"] = 35
    return document


if __name__ == "__main__":
    print_document(build())
