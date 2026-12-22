"""Generate integrity checks over staged shared code-table records."""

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
    for library, operations in (
        (27, ((3, 1), (9, 1), (10, 1))), (36, ((3, 1), (6, 1))),
        (39, ((3, 1), (4, 1))), (45, ((1, 8), (7, 10))),
        (46, ((2, 11), (3, 10), (5, 10))),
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
        state = s.declare(c(0), "Reject inconsistent shared code-table records.")
        s.edge(call(45, 1, *(a(args, i) for i in range(8))))

        def query(table, key):
            return (a(args, 0), a(args, 1), a(args, 2), c(table), key,
                    *(a(args, i) for i in range(3, 8)))

        def read(table, key, record):
            return call(46, 2, *query(table, key)[:5], record, *query(table, key)[5:])

        def require_node(steps, node):
            steps.require(eq(call(46, 3, *query(2, node)), c(1)), state, "binary_format_exception")

        def scoped(steps, record, body):
            cleanup = Steps(g.node(K.BLOCK))
            cleanup.edge(g.native_call(6, 17, record))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        count = s.declare(c(0), "Count checked records.")
        for table in range(1, 8):
            key = s.declare(call(46, 5, *query(table, c(0))), "Find the first record.")
            if table == 1:
                s.require(eq(v(key), c(1)), state, "binary_format_exception")
            scan = s.loop(op("less", c(0), v(key)))
            length = scan.declare(call(45, 7, *query(table, v(key))), "Measure the record.")
            record = scan.declare(g.native_call(6, 10, v(length)), "Allocate the record.")
            body = Steps(g.node(K.BLOCK))
            body.edge(read(table, v(key), v(record)))
            if table == 1:
                present, _ = body.branch(eq(call(36, 3, v(record)), c(1)))
                require_node(present, call(36, 6, v(record)))
            elif table == 3:
                source = body.declare(call(27, 9, v(record)), "Read the edge source.")
                nonroot, _ = body.branch(op("less", c(0), v(source)))
                require_node(nonroot, v(source))
                require_node(body, call(27, 10, v(record)))
            elif table in (4, 5):
                require_node(body, v(key))
                node_length = body.declare(call(45, 7, *query(2, v(key))), "Measure the referenced node.")
                node = body.declare(g.native_call(6, 10, v(node_length)), "Allocate the referenced node.")
                node_body = Steps(g.node(K.BLOCK))
                node_body.edge(read(2, v(key), v(node)))
                kind = K.INTEGER_CONSTANT if table == 4 else K.TEXT_CONSTANT
                node_body.require(eq(call(27, 3, v(node)), c(kind)), state, "binary_format_exception")
                scoped(body, v(node), node_body)
            elif table in (6, 7):
                require_node(body, v(key))
                if table == 6:
                    present, _ = body.branch(eq(call(39, 3, v(record)), c(1)))
                    external = present.declare(call(39, 4, v(record)), "Remember the export ID.")
                    other = present.declare(call(46, 5, *query(6, v(key))), "Find the next export.")
                    compare = present.loop(op("less", c(0), v(other)))
                    compare.edge(read(6, v(other), v(record)))
                    has_id, _ = compare.branch(eq(call(39, 3, v(record)), c(1)))
                    has_id.require(eq(eq(call(39, 4, v(record)), v(external)), c(0)),
                                   state, "binary_format_exception")
                    compare.edge(g.assign(other, call(46, 5, *query(6, v(other)))))
            scoped(scan, v(record), body)
            scan.edge(g.assign(count, op("add", v(count), c(1))))
            scan.edge(g.assign(key, call(46, 5, *query(table, v(key)))))
        return v(count), s.position

    g.function(1, ("int64",) * 8, "int64",
               "Validate shared records, references, constant kinds and export uniqueness.", validate)
    document = g.document()
    document["metadata"][0]["library_id"] = 47
    return document


if __name__ == "__main__":
    print_document(build())
