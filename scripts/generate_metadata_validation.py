"""Generate read-only entry-reference checks for restricted metadata stores."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_metadata_records import SIZE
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
    for library, operations in ((18, ((9, 1),)), (29, ((3, 8), (9, 7))),
                                (36, ((3, 1), (6, 1))), (37, ((2, 9), (9, 7)))):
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

    def validate(block, args, executable):
        s = Steps(block)
        state = s.declare(c(0), "Keep write sets, caches and work buffers isolated.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        metadata_cache = s.declare(call(18, 9, a(args, 7)), "Validate the metadata write set.")
        handles = (a(args, 0), v(node_cache), a(args, 7), v(metadata_cache),
                   *(a(args, index) for index in (1, 2, 3, 4, 6, 8, 9, 10, 11, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.edge(call(29, 9, *(a(args, i) for i in range(7))))
        count = s.declare(call(37, 9, *(a(args, i) for i in range(7, 14))), "Validate metadata records.")
        s.require(eq(v(count), c(1)), state, "binary_format_exception")
        record = s.declare(g.native_call(6, 10, c(SIZE)), "Allocate the metadata record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(37, 2, a(args, 7), c(1), *(a(args, i) for i in range(8, 12)),
                       v(record), a(args, 12), a(args, 13)))
        has_entry = body.declare(call(36, 3, v(record)), "Check entry-function presence.")
        if executable:
            body.require(eq(v(has_entry), c(1)), state, "binary_format_exception")
        present, _ = body.branch(eq(v(has_entry), c(1)))
        entry = present.declare(call(36, 6, v(record)), "Read the entry-function ID.")
        present.require(op("less", c(0), v(entry)), state, "binary_format_exception")
        present.require(eq(call(29, 3, a(args, 0), v(entry), *(a(args, i) for i in range(1, 7))), c(1)),
                        state, "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, v(record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return c(0), s.position

    for operation, executable in ((1, False), (2, True)):
        g.function(operation, ("int64",) * 14, "int64", "Validate metadata and its optional entry reference.",
                   lambda block, args, executable=executable: validate(block, args, executable))
    document = g.document()
    document["metadata"][0]["library_id"] = 38
    return document


if __name__ == "__main__":
    print_document(build())
