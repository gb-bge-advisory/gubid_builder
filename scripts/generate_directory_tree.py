"""Generate directory-backed operations over shared tagged-value trees."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    function = g.node(K.EXTERNAL_FUNCTION, "Move bytes within the root-list buffer.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((14, 2), (15, 3))), (18, ((4, 3), (9, 1))),
        (43, ((5, 8), (6, 14), (7, 10))), (44, ((2, 1), (4, 2), (6, 2), (8, 1))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a directory-backed write set.")
    prototype, definitions = g.prototype(("int64",) * 13 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 8, "source": 0, "bundle_version": None})
    imports[(43, 8)] = function, definitions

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

    def isolate(s, args, positions, state):
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in positions))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")

    def prepare(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Load the persisted directory and form its sorted root list.")
        isolate(s, args, range(1, 8), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(44, 2, a(args, 1)), "Validate and count directory entries.")
        s.require(op("less", c(0), v(count)), state, "binary_format_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(count), c(8))),
                  state, "bounds_exception")
        bitmap = s.declare(call(44, 8, a(args, 1)), "Read the bitmap page ID.")
        cursor = s.declare(c(0), "Sort the directory's root IDs.")
        scan = s.loop(op("less", v(cursor), v(count)))
        root = scan.declare(call(44, 6, a(args, 1), v(cursor)), "Read a root ID.")
        index = scan.declare(c(0), "Find its sorted insertion position.")
        position = scan.declare(v(cursor), "Default to appending the root.")
        find = scan.loop(op("less", v(index), v(cursor)))
        higher, _ = find.branch(op("less", v(root), call(9, 14, a(args, 2), op("multiply", v(index), c(8)))))
        unset, _ = higher.branch(eq(v(position), v(cursor)))
        unset.edge(g.assign(position, v(index)))
        find.edge(g.assign(index, op("add", v(index), c(1))))
        scan.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(position), c(8)), a(args, 2),
                                op("multiply", op("add", v(position), c(1)), c(8)),
                                op("multiply", op("subtract", v(cursor), v(position)), c(8))))
        scan.edge(call(9, 15, a(args, 2), op("multiply", v(position), c(8)), v(root)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(bitmap), s.position

    prepare_fn, prepare_args = g.function(
        None, ("int64",) * 8, "int64", "Load and verify the directory-backed shared view.", prepare)

    def verify(block, args):
        s = Steps(block)
        bitmap = s.declare(g.call(prepare_fn, prepare_args, tuple(a(args, i) for i in range(8))),
                           "Prepare the checked root list.")
        return call(43, 5, a(args, 0), a(args, 2), *(a(args, i) for i in range(3, 7)),
                    v(bitmap), a(args, 7)), s.position

    g.function(1, ("int64",) * 8, "int64", "Validate a directory-backed shared tree view.", verify)

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the source and scratch before preparing the view.")
        isolate(s, args, (1, 2, 5, 8, 9, 10, 11, 12, 13), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(8, 13)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 6, a(args, 0), a(args, 2), v(root), *(a(args, i) for i in range(4, 12)),
                    v(bitmap), a(args, 12), a(args, 13)), s.position

    g.function(2, ("int64",) * 14, "int64", "Stage an inline value by table ID.", put)

    def delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Prepare the checked directory.")
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 7, a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                    v(bitmap), a(args, 9)), s.position

    g.function(3, ("int64",) * 10, "int64", "Stage an inline deletion by table ID.", delete)

    def commit(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate commit and directory buffers.")
        isolate(s, args, (3, 4, 5, 6, 7, 8, 9, 10, 11, 12), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), *(a(args, i) for i in range(6, 13)))),
                           "Prepare the checked directory.")
        return call(43, 8, *(a(args, i) for i in range(6)), *(a(args, i) for i in range(7, 12)),
                    v(bitmap), a(args, 12), *(a(args, i) for i in range(13, 17))), s.position

    g.function(4, ("int64",) * 13 + ("text",) * 4, "int64", "Journal a directory-backed shared tree view.", commit)
    document = g.document()
    document["metadata"][0]["library_id"] = 45
    return document


if __name__ == "__main__":
    print_document(build())
