"""Generate checked code-table record operations over directory-backed trees."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


TABLE_METADATA = 1
TABLE_NODES = 2
TABLE_EDGES = 3
TABLE_INTEGERS = 4
TABLE_TEXT = 5
TABLE_EXPORTS = 6
TABLE_IMPORTS = 7
TABLE_BYTES = 10


def build():
    g = Graph()
    imports = {}
    for library, operations in (
        (18, ((9, 1),)), (27, ((7, 1), (8, 1), (13, 1))), (32, ((2, 1), (4, 1), (8, 1))),
        (36, ((2, 1),)), (39, ((2, 1), (6, 1))), (45, ((2, 14), (3, 10), (6, 10), (7, 10),
                                                                    (8, 12), (9, 10), (10, 10))),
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

    def validate_table(s, args, state):
        s.require(op("less", c(0), a(args, 3)), state, "numeric_range_exception")
        extended, _ = s.branch(eq(op("less", a(args, 3), c(TABLE_IMPORTS + 1)), c(0)))
        extended.require(eq(a(args, 3), c(TABLE_BYTES)), state, "numeric_range_exception")

    def validate_key(s, args, state):
        validate_table(s, args, state)
        s.require(op("less", c(0), a(args, 4)), state, "numeric_range_exception")
        metadata, _ = s.branch(eq(a(args, 3), c(TABLE_METADATA)))
        metadata.require(eq(a(args, 4), c(1)), state, "numeric_range_exception")

    def validate_record(s, args, record_index, state):
        for table, library, operation in ((TABLE_METADATA, 36, 2), (TABLE_NODES, 27, 13),
                                          (TABLE_EDGES, 27, 7), (TABLE_INTEGERS, 32, 2),
                                          (TABLE_TEXT, 32, 4), (TABLE_EXPORTS, 39, 2),
                                          (TABLE_IMPORTS, 39, 6), (TABLE_BYTES, 32, 8)):
            matched, _ = s.branch(eq(a(args, 3), c(table)))
            matched.edge(call(library, operation, a(args, record_index)))
            if table == TABLE_EDGES:
                matched.require(eq(call(27, 8, a(args, record_index)), a(args, 4)),
                                state, "binary_format_exception")

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the table, key and record before staging.")
        validate_key(s, args, state)
        validate_record(s, args, 5, state)
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the record.")
        return call(45, 2, *(a(args, i) for i in range(6)), c(0), v(length),
                    *(a(args, i) for i in range(6, 12))), s.position

    g.function(1, ("int64",) * 12, "int64", "Stage a checked code-table record.", put)

    def read(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the table, key and exact output size.")
        validate_key(s, args, state)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 6, 7, 8, 9, 10))):
            s.require(eq(eq(a(args, 5), other), c(0)), state, "bounds_exception")
        args45 = (a(args, 0), *(a(args, i) for i in (1, 2, 3, 4, 6, 7, 8, 9, 10)))
        length = s.declare(call(45, 7, *args45), "Measure the stored record.")
        s.require(eq(g.native_call(6, 11, a(args, 5)), v(length)), state, "bounds_exception")
        s.edge(call(45, 8, *args45, a(args, 5), c(0)))
        validate_record(s, args, 5, state)
        return v(length), s.position

    g.function(2, ("int64",) * 11, "int64", "Read a checked code-table record.", read)

    def simple(block, args, operation, is_bound):
        s = Steps(block)
        state = s.declare(c(0), "Check the table and key or bound.")
        if is_bound:
            validate_table(s, args, state)
        else:
            validate_key(s, args, state)
        return call(45, operation, *(a(args, i) for i in range(10))), s.position

    for external, operation, is_bound in ((3, 6, False), (4, 3, False), (5, 9, True), (6, 10, True)):
        g.function(external, ("int64",) * 10, "int64", "Check, delete or scan code-table keys.",
                   lambda block, args, operation=operation, is_bound=is_bound: simple(block, args, operation, is_bound))
    document = g.document()
    document["metadata"][0]["library_id"] = 46
    return document


if __name__ == "__main__":
    print_document(build())
