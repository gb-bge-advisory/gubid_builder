"""Generate a read-only reference check for a shared byte-constant table."""

from gubid.spec import BUILTINS, NodeKind as K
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
    for library, operations in ((27, ((3, 1),)), (45, ((1, 8), (7, 10))),
                                (46, ((2, 11), (3, 10), (5, 10)))):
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

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject inconsistent byte-constant records.")
        s.edge(call(45, 1, *(a(args, i) for i in range(8))))

        def query(table, key):
            return (a(args, 0), a(args, 1), a(args, 2), c(table), key,
                    *(a(args, i) for i in range(3, 8)))

        def read(table, key, record):
            values = query(table, key)
            return call(46, 2, *values[:5], record, *values[5:])

        def scoped(steps, record, body):
            cleanup = Steps(g.node(K.BLOCK))
            cleanup.edge(g.native_call(6, 17, record))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        count = s.declare(c(0), "Count validated byte constants.")
        key = s.declare(call(46, 5, *query(10, c(0))), "Find the first byte constant.")
        scan = s.loop(op("less", c(0), v(key)))
        length = scan.declare(call(45, 7, *query(10, v(key))), "Measure the byte record.")
        record = scan.declare(g.native_call(6, 10, v(length)), "Allocate the byte record.")
        body = Steps(g.node(K.BLOCK))
        body.edge(read(10, v(key), v(record)))
        body.require(eq(call(46, 3, *query(2, v(key))), c(1)), state, "binary_format_exception")
        node_length = body.declare(call(45, 7, *query(2, v(key))), "Measure the referenced node.")
        node = body.declare(g.native_call(6, 10, v(node_length)), "Allocate the referenced node.")
        node_body = Steps(g.node(K.BLOCK))
        node_body.edge(read(2, v(key), v(node)))
        node_body.require(eq(call(27, 3, v(node)), c(K.BYTES_CONSTANT)), state, "binary_format_exception")
        scoped(body, v(node), node_body)
        scoped(scan, v(record), body)
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        scan.edge(g.assign(key, call(46, 5, *query(10, v(key)))))
        return v(count), s.position

    g.function(1, ("int64",) * 8, "int64", "Validate shared byte constants and their node kinds.", validate)
    document = g.document()
    document["metadata"][0]["library_id"] = 56
    return document


if __name__ == "__main__":
    print_document(build())
