"""Generate full signed-ID edge access over three shared physical trees."""

from gubid.spec import BUILTINS, NodeKind as K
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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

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

    def scan_intentions(bound):
        return (
            "Staged write set for the locked, unchanged catalog view.",
            "Distinct page buffer for the directory.",
            "Distinct root-list buffer with eight bytes per directory entry.",
            bound,
            "Distinct edge-sized output buffer; unchanged if no edge is found.",
            "Distinct page buffer for the selected tree root.",
            "Distinct page buffer for the selected tree leaf.",
            "Distinct page buffer for overflow reads.",
            "Distinct ownership buffer covering every physical page.",
            "Distinct page buffer for bitmap validation.",
        )

    scan_functions = {}
    for external, forward in ((5, True), (6, False)):
        scan_functions[external] = g.function(
            external, ("int64",) * 10, "int64",
            ("Find the first signed edge strictly above the bound." if forward
             else "Find the greatest signed edge at or below the bound."),
            lambda block, args, forward=forward: scan(block, args, forward),
            parameter_intentions=scan_intentions(
                "Exclusive signed edge ID bound." if forward else "Inclusive signed edge ID upper bound."),
            result_intention="One if an edge was copied, otherwise zero.",
            return_argument_intention="Whether a matching edge was copied.")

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

    g.function(7, ("int64",) * 10, "int64", "Find the first signed edge, including the minimum ID.", first,
               parameter_intentions=scan_intentions("Unused bound, retained for the shared scan signature."),
               result_intention="One if an edge was copied, otherwise zero.",
               return_argument_intention="Whether the first edge was copied.")
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for library, operation, count, native in ((9, 14, 2, False), (45, 15, 12, False),
                                               (6, 10, 1, True), (6, 15, 5, True), (6, 17, 1, True)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call {'positioned-buffer operation' if native else 'source library'} "
                                             f"{library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": int(native), "bundle_version": 7 if native else None})
        if native:
            g.native[(library, operation)] = function, definitions
        else:
            imports[(library, operation)] = function, definitions

    def scan_physical(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the selected physical edge tree and output.")
        is_positive = eq(a(args, 3), c(POSITIVE_TABLE))
        is_negative = eq(a(args, 3), c(NEGATIVE_TABLE))
        is_special = eq(a(args, 3), c(SPECIAL_TABLE))
        s.require(eq(op("add", op("add", is_positive, is_negative), is_special), c(1)),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the packed output.")
        s.require(eq(op("less", v(size), c(8 + 24 + EDGE_SIZE)), c(0)), state, "bounds_exception")
        used = s.declare(call(45, 15, *(a(args, i) for i in range(11)), c(EDGE_SIZE)),
                         "Read a bounded physical edge batch.")
        s.require(eq(op("less", v(used), c(8)), c(0)), state, "binary_format_exception")
        s.require(eq(op("less", v(size), v(used)), c(0)), state, "binary_format_exception")
        count = s.declare(call(9, 14, a(args, 10), c(0)), "Read the batch count.")
        capacity = op("divide", op("subtract", v(size), c(8)), c(24 + EDGE_SIZE))
        s.require(eq(op("less", capacity, v(count)), c(0)), state, "binary_format_exception")
        s.require(eq(v(used), op("add", c(8), op("multiply", v(count), c(24 + EDGE_SIZE)))),
                  state, "binary_format_exception")
        record = s.declare(g.native_call(6, 10, c(EDGE_SIZE)), "Allocate one checked edge record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        index = body.declare(c(0), "Validate every packed entry.")
        previous = body.declare(a(args, 4), "Check physical key ordering.")
        entries = body.loop(op("less", v(index), v(count)))
        offset = entries.declare(op("add", c(8), op("multiply", v(index), c(24 + EDGE_SIZE))),
                                 "Locate the packed entry.")
        key = entries.declare(call(9, 14, a(args, 10), v(offset)), "Read the physical key.")
        entries.require(op("less", v(previous), v(key)), state, "binary_format_exception")
        entries.require(eq(call(9, 14, a(args, 10), op("add", v(offset), c(8))), c(EDGE_SIZE)),
                        state, "binary_format_exception")
        entries.require(eq(call(9, 14, a(args, 10), op("add", v(offset), c(16))), c(EDGE_SIZE)),
                        state, "binary_format_exception")
        entries.edge(g.native_call(6, 15, a(args, 10), op("add", v(offset), c(24)),
                                   v(record), c(0), c(EDGE_SIZE)))
        entries.edge(call(27, 7, v(record)))
        edge_id = entries.declare(call(27, 8, v(record)), "Check the signed ID against its physical key.")
        positive, other = entries.branch(eq(a(args, 3), c(POSITIVE_TABLE)))
        positive.require(eq(v(edge_id), v(key)), state, "binary_format_exception")
        negative, special = other.branch(eq(a(args, 3), c(NEGATIVE_TABLE)))
        negative.require(eq(v(edge_id), op("subtract", c(0), v(key))), state, "binary_format_exception")
        minimum, zero = special.branch(eq(v(key), c(1)))
        minimum.require(eq(v(edge_id), c(MIN_ID)), state, "binary_format_exception")
        zero.require(eq(v(key), c(2)), state, "binary_format_exception")
        zero.require(eq(v(edge_id), c(0)), state, "binary_format_exception")
        entries.edge(g.assign(previous, v(key)))
        entries.edge(g.assign(index, op("add", v(index), c(1))))
        cleanup.edge(g.native_call(6, 17, v(record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(used), s.position

    g.function(8, ("int64",) * 11, "int64",
               "Scan and validate a bounded batch from one physical signed-edge tree.", scan_physical)
    document = g.document()
    document["metadata"][0]["library_id"] = 48
    return document


if __name__ == "__main__":
    print_document(build())
