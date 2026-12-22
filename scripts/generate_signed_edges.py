"""Generate full signed-ID edge access over three shared physical trees."""

from gubid.spec import NodeKind as K
from scripts.generate_graph_records import EDGE_SIZE
from scripts.generate_page_io import Graph, print_document


MIN_ID = -(2**63)
POSITIVE_TABLE = 3
NEGATIVE_TABLE = 8
SPECIAL_TABLE = 9


def build():
    g = Graph()
    imports = {}
    for library, operations in (
        (18, ((9, 1),)), (27, ((7, 1), (8, 1))),
        (45, ((2, 14), (3, 10), (6, 10), (7, 10), (8, 12), (9, 10), (10, 10))),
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

    def resolve(s, edge_id):
        table = s.declare(c(POSITIVE_TABLE), "Map the signed ID to a physical tree and key.")
        key = s.declare(edge_id, "Use positive IDs directly.")
        minimum, not_minimum = s.branch(eq(edge_id, c(MIN_ID)))
        minimum.edge(g.assign(table, c(SPECIAL_TABLE)))
        minimum.edge(g.assign(key, c(1)))
        zero, nonzero = not_minimum.branch(eq(edge_id, c(0)))
        zero.edge(g.assign(table, c(SPECIAL_TABLE)))
        zero.edge(g.assign(key, c(2)))
        negative, _ = nonzero.branch(op("less", edge_id, c(0)))
        negative.edge(g.assign(table, c(NEGATIVE_TABLE)))
        negative.edge(g.assign(key, op("subtract", c(0), edge_id)))
        return v(table), v(key)

    def check_output(s, args, index, state):
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for handle in (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 5, 6, 7, 8, 9))):
            s.require(eq(eq(a(args, index), handle), c(0)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, index)), c(EDGE_SIZE)), state, "bounds_exception")

    def parameters(args, table, key):
        return (a(args, 0), a(args, 1), a(args, 2), table, key,
                *(a(args, i) for i in range(5, 10)))

    def read_record(s, args, edge_id, record, state):
        table, key = resolve(s, edge_id)
        p = parameters(args, table, key)
        s.require(eq(call(45, 7, *p), c(EDGE_SIZE)), state, "binary_format_exception")
        s.edge(call(45, 8, *p, record, c(0)))
        s.edge(call(27, 7, record))
        s.require(eq(call(27, 8, record), edge_id), state, "binary_format_exception")

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the edge and ID before staging.")
        s.edge(call(27, 7, a(args, 4)))
        s.require(eq(call(27, 8, a(args, 4)), a(args, 3)), state, "binary_format_exception")
        table, key = resolve(s, a(args, 3))
        return call(45, 2, *parameters(args, table, key)[:5], a(args, 4), c(0), c(EDGE_SIZE),
                    *parameters(args, table, key)[5:], a(args, 10)), s.position

    g.function(1, ("int64",) * 11, "int64", "Stage an edge with any signed int64 ID.", put)

    def read(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the output and decode the edge.")
        check_output(s, args, 4, state)
        read_record(s, args, a(args, 3), a(args, 4), state)
        return c(EDGE_SIZE), s.position

    g.function(2, ("int64",) * 10, "int64", "Read an edge with any signed int64 ID.", read)

    def simple(block, args, operation):
        s = Steps(block)
        table, key = resolve(s, a(args, 3))
        p = (a(args, 0), a(args, 1), a(args, 2), table, key, *(a(args, i) for i in range(4, 9)))
        return call(45, operation, *p), s.position

    for external, operation in ((3, 6), (4, 3)):
        g.function(external, ("int64",) * 9, "int64", "Check or delete a signed-ID edge.",
                   lambda block, args, operation=operation: simple(block, args, operation))

    def scan(block, args, forward):
        s = Steps(block)
        state = s.declare(c(0), "Find a signed edge without using zero as an absence sentinel.")
        check_output(s, args, 4, state)
        found = s.declare(c(0), "Track whether an edge was found.")
        selected = s.declare(c(0), "Remember the selected signed edge ID.")

        def from_tree(steps, table, operation, bound, negative=False):
            key = steps.declare(call(45, operation, *parameters(args, c(table), bound)), "Find a tree key.")
            hit, _ = steps.branch(op("less", c(0), v(key)))
            hit.edge(g.assign(found, c(1)))
            hit.edge(g.assign(selected, op("subtract", c(0), v(key)) if negative else v(key)))

        def special(steps, key, value):
            missing, _ = steps.branch(eq(v(found), c(0)))
            hit, _ = missing.branch(eq(call(45, 6, *parameters(args, c(SPECIAL_TABLE), c(key))), c(1)))
            hit.edge(g.assign(found, c(1)))
            hit.edge(g.assign(selected, c(value)))

        if forward:
            negative, nonnegative = s.branch(op("less", a(args, 3), c(0)))
            minimum, regular = negative.branch(eq(a(args, 3), c(MIN_ID)))
            from_tree(minimum, NEGATIVE_TABLE, 10, c(2**63 - 1), True)
            from_tree(regular, NEGATIVE_TABLE, 10,
                      op("subtract", op("subtract", c(0), a(args, 3)), c(1)), True)
            special(negative, 2, 0)
            missing, _ = negative.branch(eq(v(found), c(0)))
            from_tree(missing, POSITIVE_TABLE, 9, c(0))
            from_tree(nonnegative, POSITIVE_TABLE, 9, a(args, 3))
        else:
            positive, nonpositive = s.branch(op("less", c(0), a(args, 3)))
            from_tree(positive, POSITIVE_TABLE, 10, a(args, 3))
            special(positive, 2, 0)
            zero, negative = nonpositive.branch(eq(a(args, 3), c(0)))
            special(zero, 2, 0)
            available, _ = zero.branch(eq(v(found), c(0)))
            from_tree(available, NEGATIVE_TABLE, 9, c(0), True)
            minimum, regular = negative.branch(eq(a(args, 3), c(MIN_ID)))
            special(minimum, 1, MIN_ID)
            from_tree(regular, NEGATIVE_TABLE, 9,
                      op("subtract", op("subtract", c(0), a(args, 3)), c(1)), True)
            special(regular, 1, MIN_ID)
            missing, _ = positive.branch(eq(v(found), c(0)))
            from_tree(missing, NEGATIVE_TABLE, 9, c(0), True)
            special(positive, 1, MIN_ID)
            special(zero, 1, MIN_ID)
        hit, _ = s.branch(eq(v(found), c(1)))
        read_record(hit, args, v(selected), a(args, 4), state)
        return v(found), s.position

    scan_functions = {}
    for external, forward in ((5, True), (6, False)):
        scan_functions[external] = g.function(
            external, ("int64",) * 10, "int64", "Find a signed edge and copy its checked record.",
            lambda block, args, forward=forward: scan(block, args, forward))

    def first(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Find the first signed edge, including the minimum ID.")
        check_output(s, args, 4, state)
        result = s.declare(c(1), "Return whether a record was found.")
        minimum, other = s.branch(eq(call(45, 6, *parameters(args, c(SPECIAL_TABLE), c(1))), c(1)))
        read_record(minimum, args, c(MIN_ID), a(args, 4), state)
        scan_fn, scan_args = scan_functions[5]
        other.edge(g.assign(result, g.call(scan_fn, scan_args,
                                          (*(a(args, i) for i in range(3)), c(MIN_ID),
                                           *(a(args, i) for i in range(4, 10))))))
        return v(result), s.position

    g.function(7, ("int64",) * 10, "int64", "Find the first signed edge, including the minimum ID.", first)
    document = g.document()
    document["metadata"][0]["library_id"] = 48
    return document


if __name__ == "__main__":
    print_document(build())
