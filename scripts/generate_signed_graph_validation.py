"""Generate shared graph validation with full signed edge identifiers."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_graph_records import EDGE_SIZE
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (11, 1), (12, 2), (13, 3), (14, 4), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((14, 2), (15, 3))), (18, ((9, 1),)),
        (27, ((8, 1), (9, 1), (10, 1), (11, 1))), (44, ((2, 1),)),
        (45, ((10, 10),)), (46, ((3, 10), (5, 10))), (47, ((4, 8),)),
        (48, ((5, 10), (7, 10))),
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
    g.imports.append({"local_node_id": function, "library_id": 45,
                      "external_id": 4, "source": 0, "bundle_version": None})
    imports[(45, 4)] = function, definitions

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

    def validate(block, args, table_count):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the cycle-check workspace.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for handle in (v(cache), *(a(args, index) for index in range(8))):
            s.require(eq(eq(a(args, 8), handle), c(0)), state, "bounds_exception")
        checked = s.declare(call(47, 4, *(a(args, i) for i in range(8))), "Validate the base catalog.")
        s.require(eq(call(44, 2, a(args, 1)), c(table_count)), state, "binary_format_exception")

        def query(table, key):
            return (a(args, 0), a(args, 1), a(args, 2), c(table), key,
                    *(a(args, i) for i in range(3, 8)))

        def edge_query(operation, bound, record):
            return call(48, operation, a(args, 0), a(args, 1), a(args, 2), bound, record,
                        *(a(args, i) for i in range(3, 8)))

        special_max = s.declare(call(45, 10, *query(9, c(2**63 - 1))), "Check the special-edge key range.")
        s.require(eq(op("less", c(2), v(special_max)), c(0)), state, "binary_format_exception")
        nodes = s.declare(c(0), "Count the node records.")
        key = s.declare(call(46, 5, *query(2, c(0))), "Find the first node.")
        count_nodes = s.loop(op("less", c(0), v(key)))
        count_nodes.require(op("less", v(nodes), c((2**63 - 1) // 17)), state, "bounds_exception")
        count_nodes.edge(g.assign(nodes, op("add", v(nodes), c(1))))
        count_nodes.edge(g.assign(key, call(46, 5, *query(2, v(key)))))
        size = s.declare(op("multiply", v(nodes), c(17)), "Measure node-state storage.")
        s.require(eq(g.native_call(6, 11, a(args, 8)), v(size)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 8), c(0), v(size), c(0)))

        def slot(index):
            return op("multiply", index, c(17))

        def find_node(steps, node_id):
            target = steps.declare(node_id, "Save the target node ID.")
            low = steps.declare(c(0), "Start the node-state search range.")
            high = steps.declare(v(nodes), "End the node-state search range.")
            search = steps.loop(op("less", v(low), v(high)))
            middle = search.declare(
                op("add", v(low), op("divide", op("subtract", v(high), v(low)), c(2))),
                "Choose the midpoint without overflow.")
            key = search.declare(call(9, 14, a(args, 8), slot(v(middle))), "Read the sorted node ID.")
            lower, upper = search.branch(op("less", v(key), v(target)))
            lower.edge(g.assign(low, op("add", v(middle), c(1))))
            upper.edge(g.assign(high, v(middle)))
            steps.require(op("less", v(low), v(nodes)), state, "binary_format_exception")
            steps.require(eq(call(9, 14, a(args, 8), slot(v(low))), v(target)),
                          state, "binary_format_exception")
            return v(low)

        index = s.declare(c(0), "List all node IDs.")
        s.edge(g.assign(key, call(46, 5, *query(2, c(0)))))
        list_nodes = s.loop(op("less", c(0), v(key)))
        list_nodes.require(op("less", v(index), v(nodes)), state, "binary_format_exception")
        list_nodes.edge(call(9, 15, a(args, 8), slot(v(index)), v(key)))
        list_nodes.edge(g.assign(index, op("add", v(index), c(1))))
        list_nodes.edge(g.assign(key, call(46, 5, *query(2, v(key)))))
        s.require(eq(v(index), v(nodes)), state, "binary_format_exception")
        edge = s.declare(g.native_call(6, 10, c(EDGE_SIZE)), "Allocate the edge record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        found = body.declare(edge_query(7, c(0), v(edge)), "Find the first signed edge.")
        scan = body.loop(eq(v(found), c(1)))
        edge_id = scan.declare(call(27, 8, v(edge)), "Read the checked signed ID.")
        nonpositive, _ = scan.branch(eq(op("less", c(0), v(edge_id)), c(0)))
        nonpositive.edge(g.assign(checked, op("add", v(checked), c(1))))
        source = scan.declare(call(27, 9, v(edge)), "Read the edge source.")
        nonroot, _ = scan.branch(op("less", c(0), v(source)))
        nonroot.require(eq(call(46, 3, *query(2, v(source))), c(1)), state, "binary_format_exception")
        scan.require(eq(call(46, 3, *query(2, call(27, 10, v(edge)))), c(1)),
                     state, "binary_format_exception")
        containment, _ = scan.branch(eq(call(27, 11, v(edge)), c(1)))
        nonroot, _ = containment.branch(op("less", c(0), v(source)))
        position = nonroot.declare(find_node(nonroot, call(27, 10, v(edge))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = nonroot.declare(call(9, 14, a(args, 8), degree_offset), "Read the incoming count.")
        nonroot.edge(call(9, 15, a(args, 8), degree_offset, op("add", v(degree), c(1))))
        scan.edge(g.assign(found, edge_query(5, v(edge_id), v(edge))))

        remaining = body.declare(v(nodes), "Remove nodes without incoming containment edges.")
        remove = body.loop(op("less", c(0), v(remaining)))
        cursor = remove.declare(c(0), "Find a removable node.")
        selected = remove.declare(c(-1), "Reject a cycle if no node can be removed.")
        search = remove.loop(op("less", v(cursor), v(nodes)))
        unselected, _ = search.branch(op("less", v(selected), c(0)))
        available, _ = unselected.branch(eq(g.native_call(6, 12, a(args, 8),
                                                          op("add", slot(v(cursor)), c(16))), c(0)))
        zero, _ = available.branch(eq(call(9, 14, a(args, 8), op("add", slot(v(cursor)), c(8))), c(0)))
        zero.edge(g.assign(selected, v(cursor)))
        # Stop scanning after the first removable node.
        zero.edge(g.assign(cursor, v(nodes)))
        search.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        remove.require(eq(op("less", v(selected), c(0)), c(0)), state, "binary_format_exception")
        node = remove.declare(call(9, 14, a(args, 8), slot(v(selected))), "Read the selected node ID.")
        remove.edge(g.native_call(6, 13, a(args, 8), op("add", slot(v(selected)), c(16)), c(1)))
        remove.edge(g.assign(remaining, op("subtract", v(remaining), c(1))))
        outgoing = remove.declare(edge_query(7, c(0), v(edge)), "Find the first signed edge.")
        scan = remove.loop(eq(v(outgoing), c(1)))
        edge_id = scan.declare(call(27, 8, v(edge)), "Remember the current edge ID.")
        containment, _ = scan.branch(eq(call(27, 11, v(edge)), c(1)))
        matching, _ = containment.branch(eq(call(27, 9, v(edge)), v(node)))
        position = matching.declare(find_node(matching, call(27, 10, v(edge))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = matching.declare(call(9, 14, a(args, 8), degree_offset), "Read the incoming count.")
        matching.require(op("less", c(0), v(degree)), state, "binary_format_exception")
        matching.edge(call(9, 15, a(args, 8), degree_offset, op("subtract", v(degree), c(1))))
        scan.edge(g.assign(outgoing, edge_query(5, v(edge_id), v(edge))))
        cleanup.edge(g.native_call(6, 17, v(edge)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(checked), s.position

    validate_fn, validate_args = g.function(
        1, ("int64",) * 9, "int64", "Validate signed-edge graph records and containment cycles.",
        lambda block, args: validate(block, args, 9))

    g.function(3, ("int64",) * 9, "int64",
               "Validate nine base tables and signed edges in a ten-table view; do not validate table 10.",
               lambda block, args: validate(block, args, 10))

    def commit(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the validation workspace from commit handles.")
        for index in (1, 3, 4, 5):
            s.require(eq(eq(a(args, 13), a(args, index)), c(0)), state, "bounds_exception")
        s.edge(g.call(validate_fn, validate_args,
                      (a(args, 0), *(a(args, i) for i in range(6, 13)), a(args, 13))))
        return call(45, 4, *(a(args, i) for i in range(13)),
                    *(a(args, i) for i in range(14, 18))), s.position

    g.function(2, ("int64",) * 14 + ("text",) * 4, "int64",
               "Validate and journal a full signed-edge graph catalog.", commit)
    document = g.document()
    document["metadata"][0]["library_id"] = 49
    return document


if __name__ == "__main__":
    print_document(build())
