"""Generate read-only binding reference and export uniqueness checks."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_binding_records import EXPORT_SIZE
from scripts.generate_page_io import Graph, print_document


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
    for library, operations in ((18, ((9, 1),)), (29, ((3, 8), (9, 7))), (39, ((3, 1), (4, 1))),
                                (40, ((2, 9), (7, 8), (9, 7))), (41, ((7, 8), (9, 7)))):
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

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def validate(block, args, library):
        s = Steps(block)
        state = s.declare(c(0), "Keep write sets, caches and work buffers isolated.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        binding_cache = s.declare(call(18, 9, a(args, 7)), "Validate the binding write set.")
        handles = (a(args, 0), v(node_cache), a(args, 7), v(binding_cache),
                   *(a(args, index) for index in (1, 2, 3, 4, 6, 8, 9, 10, 11, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.edge(call(29, 9, *(a(args, i) for i in range(7))))
        count = s.declare(call(library, 9, *(a(args, i) for i in range(7, 14))), "Validate every binding.")
        if library == 40:
            record = s.declare(g.native_call(6, 10, c(EXPORT_SIZE)), "Allocate the export record.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        else:
            body, cleanup = s, None
        key = body.declare(call(library, 7, a(args, 7), c(0), *(a(args, i) for i in range(8, 14))),
                           "Find the first binding.")
        scan = body.loop(op("less", c(0), v(key)))
        scan.require(eq(call(29, 3, a(args, 0), v(key), *(a(args, i) for i in range(1, 7))), c(1)),
                     state, "binary_format_exception")
        if library == 40:
            scan.edge(call(40, 2, a(args, 7), v(key), *(a(args, i) for i in range(8, 12)),
                           v(record), a(args, 12), a(args, 13)))
            present, _ = scan.branch(eq(call(39, 3, v(record)), c(1)))
            external = present.declare(call(39, 4, v(record)), "Remember the non-NULL external ID.")
            other = present.declare(call(40, 7, a(args, 7), v(key), *(a(args, i) for i in range(8, 14))),
                                    "Find subsequent exports.")
            compare = present.loop(op("less", c(0), v(other)))
            compare.edge(call(40, 2, a(args, 7), v(other), *(a(args, i) for i in range(8, 12)),
                              v(record), a(args, 12), a(args, 13)))
            other_present, _ = compare.branch(eq(call(39, 3, v(record)), c(1)))
            other_present.require(eq(eq(call(39, 4, v(record)), v(external)), c(0)),
                                  state, "binary_format_exception")
            compare.edge(g.assign(other, call(40, 7, a(args, 7), v(other), *(a(args, i) for i in range(8, 14)))))
        scan.edge(g.assign(key, call(library, 7, a(args, 7), v(key), *(a(args, i) for i in range(8, 14)))))
        if library == 40:
            cleanup.edge(g.native_call(6, 17, v(record)))
            s.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, cleanup.block)))
        return v(count), s.position

    for operation, library in ((1, 40), (2, 41)):
        g.function(operation, ("int64",) * 14, "int64", "Validate binding node references and export IDs.",
                   lambda block, args, library=library: validate(block, args, library))
    document = g.document()
    document["metadata"][0]["library_id"] = 42
    return document


if __name__ == "__main__":
    print_document(build())
