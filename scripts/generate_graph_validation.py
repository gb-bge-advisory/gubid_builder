"""Generate a read-only referential validator for restricted graph stores."""

from gubid.spec import NodeKind as K
from scripts.generate_graph_records import EDGE_SIZE
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    imports = {}
    for library, operations in (
        (9, ((14, 2), (15, 3))), (18, ((9, 1),)), (27, ((9, 1), (10, 1), (11, 1))),
        (29, ((3, 8), (7, 8), (9, 7))),
        (30, ((2, 9), (7, 8), (9, 7))),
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

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def different(left, right):
        return eq(eq(left, right), c(0))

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
        state = s.declare(c(0), "Keep both write sets and every work buffer isolated.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        edge_cache = s.declare(call(18, 9, a(args, 7)), "Validate the edge write set.")
        handles = (a(args, 0), v(node_cache), a(args, 7), v(edge_cache),
                   *(a(args, index) for index in (1, 2, 3, 4, 6, 8, 9, 10, 11, 13, 14)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 14)), c(EDGE_SIZE)), state, "bounds_exception")
        s.edge(call(29, 9, *(a(args, index) for index in range(7))))
        count = s.declare(call(30, 9, *(a(args, index) for index in range(7, 14))),
                          "Validate all node and edge records.")
        key = s.declare(call(30, 7, a(args, 7), c(0), *(a(args, index) for index in range(8, 14))),
                        "Find the first edge.")
        loop = s.loop(op("less", c(0), v(key)))
        loop.edge(call(30, 2, a(args, 7), v(key), *(a(args, index) for index in range(8, 12)),
                       a(args, 14), a(args, 12), a(args, 13)))
        source = loop.declare(call(27, 9, a(args, 14)), "Read the source ID.")
        target = loop.declare(call(27, 10, a(args, 14)), "Read the target ID.")
        has_source, _ = loop.branch(op("less", c(0), v(source)))
        has_source.require(eq(call(29, 3, a(args, 0), v(source), *(a(args, i) for i in range(1, 7))), c(1)),
                           state, "binary_format_exception")
        loop.require(eq(call(29, 3, a(args, 0), v(target), *(a(args, i) for i in range(1, 7))), c(1)),
                     state, "binary_format_exception")
        loop.edge(g.assign(key, call(30, 7, a(args, 7), v(key),
                                     *(a(args, index) for index in range(8, 14)))))
        return v(count), s.position

    validate_fn, validate_args = g.function(
        1, ("int64",) * 15, "int64",
        "Validate restricted graph records and edge endpoint references.", validate)

    def cycle_check(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the cycle-check workspace.")
        node_cache = s.declare(call(18, 9, a(args, 0)), "Validate the node write set.")
        edge_cache = s.declare(call(18, 9, a(args, 7)), "Validate the edge write set.")
        for handle in (v(node_cache), v(edge_cache),
                       *(a(args, index) for index in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14))):
            s.require(different(a(args, 15), handle), state, "bounds_exception")
        edges = s.declare(g.call(validate_fn, validate_args, tuple(a(args, index) for index in range(15))),
                          "Validate both stores and all endpoints first.")
        nodes = s.declare(call(29, 9, *(a(args, index) for index in range(7))), "Count validated nodes.")
        s.require(le(v(nodes), c((2**63 - 1) // 17)), state, "bounds_exception")
        workspace_size = s.declare(op("multiply", v(nodes), c(17)), "Measure node-state storage.")
        s.require(eq(g.native_call(6, 11, a(args, 15)), v(workspace_size)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 15), c(0), v(workspace_size), c(0)))

        def slot(index):
            return op("multiply", index, c(17))

        def find_node(steps, node_id):
            index = steps.declare(c(0), "Search the node-state array.")
            found = steps.declare(c(0), "Remember the matching position plus one.")
            search = steps.loop(op("less", v(index), v(nodes)))
            match, _ = search.branch(eq(call(9, 14, a(args, 15), slot(v(index))), node_id))
            match.edge(g.assign(found, op("add", v(index), c(1))))
            search.edge(g.assign(index, op("add", v(index), c(1))))
            steps.require(op("less", c(0), v(found)), state, "binary_format_exception")
            return op("subtract", v(found), c(1))

        index = s.declare(c(0), "List all node IDs.")
        key = s.declare(call(29, 7, a(args, 0), c(0), *(a(args, i) for i in range(1, 7))),
                        "Find the first node.")
        list_nodes = s.loop(op("less", c(0), v(key)))
        list_nodes.require(op("less", v(index), v(nodes)), state, "binary_format_exception")
        list_nodes.edge(call(9, 15, a(args, 15), slot(v(index)), v(key)))
        list_nodes.edge(g.assign(index, op("add", v(index), c(1))))
        list_nodes.edge(g.assign(key, call(29, 7, a(args, 0), v(key),
                                           *(a(args, i) for i in range(1, 7)))))
        s.require(eq(v(index), v(nodes)), state, "binary_format_exception")

        edge_id = s.declare(call(30, 7, a(args, 7), c(0), *(a(args, i) for i in range(8, 14))),
                            "Count incoming containment edges.")
        scan = s.loop(op("less", c(0), v(edge_id)))
        scan.edge(call(30, 2, a(args, 7), v(edge_id), *(a(args, i) for i in range(8, 12)),
                       a(args, 14), a(args, 12), a(args, 13)))
        containment, _ = scan.branch(eq(call(27, 11, a(args, 14)), c(1)))
        nonroot, _ = containment.branch(op("less", c(0), call(27, 9, a(args, 14))))
        position = nonroot.declare(find_node(nonroot, call(27, 10, a(args, 14))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = nonroot.declare(call(9, 14, a(args, 15), degree_offset), "Read the incoming count.")
        nonroot.edge(call(9, 15, a(args, 15), degree_offset, op("add", v(degree), c(1))))
        scan.edge(g.assign(edge_id, call(30, 7, a(args, 7), v(edge_id),
                                         *(a(args, i) for i in range(8, 14)))))

        remaining = s.declare(v(nodes), "Remove nodes with no remaining incoming containment edges.")
        remove = s.loop(op("less", c(0), v(remaining)))
        cursor = remove.declare(c(0), "Find a removable node.")
        selected = remove.declare(c(-1), "Return an error when no removable node remains.")
        search = remove.loop(op("less", v(cursor), v(nodes)))
        unselected, _ = search.branch(op("less", v(selected), c(0)))
        available, _ = unselected.branch(eq(g.native_call(6, 12, a(args, 15),
                                                          op("add", slot(v(cursor)), c(16))), c(0)))
        zero, _ = available.branch(eq(call(9, 14, a(args, 15), op("add", slot(v(cursor)), c(8))), c(0)))
        zero.edge(g.assign(selected, v(cursor)))
        search.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        remove.require(le(c(0), v(selected)), state, "binary_format_exception")
        node = remove.declare(call(9, 14, a(args, 15), slot(v(selected))), "Read the selected node ID.")
        remove.edge(g.native_call(6, 13, a(args, 15), op("add", slot(v(selected)), c(16)), c(1)))
        remove.edge(g.assign(remaining, op("subtract", v(remaining), c(1))))
        outgoing = remove.declare(call(30, 7, a(args, 7), c(0), *(a(args, i) for i in range(8, 14))),
                                  "Scan outgoing containment edges.")
        scan = remove.loop(op("less", c(0), v(outgoing)))
        scan.edge(call(30, 2, a(args, 7), v(outgoing), *(a(args, i) for i in range(8, 12)),
                       a(args, 14), a(args, 12), a(args, 13)))
        containment, _ = scan.branch(eq(call(27, 11, a(args, 14)), c(1)))
        matching, _ = containment.branch(eq(call(27, 9, a(args, 14)), v(node)))
        position = matching.declare(find_node(matching, call(27, 10, a(args, 14))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = matching.declare(call(9, 14, a(args, 15), degree_offset), "Read the incoming count.")
        matching.require(op("less", c(0), v(degree)), state, "binary_format_exception")
        matching.edge(call(9, 15, a(args, 15), degree_offset, op("subtract", v(degree), c(1))))
        scan.edge(g.assign(outgoing, call(30, 7, a(args, 7), v(outgoing),
                                          *(a(args, i) for i in range(8, 14)))))
        return v(edges), s.position

    g.function(2, ("int64",) * 16, "int64",
               "Validate graph endpoints and reject containment cycles.", cycle_check)
    document = g.document()
    document["metadata"][0]["library_id"] = 31
    return document


if __name__ == "__main__":
    print_document(build())
