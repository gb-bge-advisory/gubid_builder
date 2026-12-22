"""Generate integrity checks over staged shared code-table records."""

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
        (27, ((3, 1), (9, 1), (10, 1), (11, 1))), (36, ((3, 1), (6, 1))),
        (39, ((3, 1), (4, 1))), (44, ((2, 1),)), (45, ((1, 8), (7, 10))),
        (46, ((2, 11), (3, 10), (5, 10))),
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

    base_fn, base_args = g.function(
        4, ("int64",) * 8, "int64",
        "Validate only the seven base tables of a shared catalog.", validate)

    def validate_seven(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject additional tables that this validator does not interpret.")
        checked = s.declare(g.call(base_fn, base_args, tuple(a(args, i) for i in range(8))),
                            "Validate the seven base tables.")
        s.require(eq(call(44, 2, a(args, 1)), c(7)), state, "binary_format_exception")
        return v(checked), s.position

    validate_fn, validate_args = g.function(
        1, ("int64",) * 8, "int64",
        "Validate exactly seven shared code tables.", validate_seven)

    def cycle_check(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the cycle-check workspace.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for handle in (v(cache), *(a(args, index) for index in range(8))):
            s.require(eq(eq(a(args, 8), handle), c(0)), state, "bounds_exception")
        checked = s.declare(g.call(validate_fn, validate_args, tuple(a(args, i) for i in range(8))),
                            "Validate all records and references first.")

        def query(table, key):
            return (a(args, 0), a(args, 1), a(args, 2), c(table), key,
                    *(a(args, i) for i in range(3, 8)))

        def edge_read(key, record):
            parameters = query(3, key)
            return call(46, 2, *parameters[:5], record, *parameters[5:])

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
            index = steps.declare(c(0), "Search the node-state array.")
            found = steps.declare(c(0), "Remember the matching position plus one.")
            search = steps.loop(op("less", v(index), v(nodes)))
            match, _ = search.branch(eq(call(9, 14, a(args, 8), slot(v(index))), node_id))
            match.edge(g.assign(found, op("add", v(index), c(1))))
            search.edge(g.assign(index, op("add", v(index), c(1))))
            steps.require(op("less", c(0), v(found)), state, "binary_format_exception")
            return op("subtract", v(found), c(1))

        index = s.declare(c(0), "List all node IDs.")
        s.edge(g.assign(key, call(46, 5, *query(2, c(0)))))
        list_nodes = s.loop(op("less", c(0), v(key)))
        list_nodes.require(op("less", v(index), v(nodes)), state, "binary_format_exception")
        list_nodes.edge(call(9, 15, a(args, 8), slot(v(index)), v(key)))
        list_nodes.edge(g.assign(index, op("add", v(index), c(1))))
        list_nodes.edge(g.assign(key, call(46, 5, *query(2, v(key)))))
        s.require(eq(v(index), v(nodes)), state, "binary_format_exception")
        edge_record = s.declare(g.native_call(6, 10, c(EDGE_SIZE)), "Allocate the edge record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))

        edge_id = body.declare(call(46, 5, *query(3, c(0))), "Count incoming containment edges.")
        scan = body.loop(op("less", c(0), v(edge_id)))
        scan.edge(edge_read(v(edge_id), v(edge_record)))
        containment, _ = scan.branch(eq(call(27, 11, v(edge_record)), c(1)))
        nonroot, _ = containment.branch(op("less", c(0), call(27, 9, v(edge_record))))
        position = nonroot.declare(find_node(nonroot, call(27, 10, v(edge_record))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = nonroot.declare(call(9, 14, a(args, 8), degree_offset), "Read the incoming count.")
        nonroot.edge(call(9, 15, a(args, 8), degree_offset, op("add", v(degree), c(1))))
        scan.edge(g.assign(edge_id, call(46, 5, *query(3, v(edge_id)))))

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
        search.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        remove.require(eq(op("less", v(selected), c(0)), c(0)), state, "binary_format_exception")
        node = remove.declare(call(9, 14, a(args, 8), slot(v(selected))), "Read the selected node ID.")
        remove.edge(g.native_call(6, 13, a(args, 8), op("add", slot(v(selected)), c(16)), c(1)))
        remove.edge(g.assign(remaining, op("subtract", v(remaining), c(1))))
        outgoing = remove.declare(call(46, 5, *query(3, c(0))), "Scan outgoing containment edges.")
        scan = remove.loop(op("less", c(0), v(outgoing)))
        scan.edge(edge_read(v(outgoing), v(edge_record)))
        containment, _ = scan.branch(eq(call(27, 11, v(edge_record)), c(1)))
        matching, _ = containment.branch(eq(call(27, 9, v(edge_record)), v(node)))
        position = matching.declare(find_node(matching, call(27, 10, v(edge_record))), "Locate the target node.")
        degree_offset = op("add", slot(v(position)), c(8))
        degree = matching.declare(call(9, 14, a(args, 8), degree_offset), "Read the incoming count.")
        matching.require(op("less", c(0), v(degree)), state, "binary_format_exception")
        matching.edge(call(9, 15, a(args, 8), degree_offset, op("subtract", v(degree), c(1))))
        scan.edge(g.assign(outgoing, call(46, 5, *query(3, v(outgoing)))))
        cleanup.edge(g.native_call(6, 17, v(edge_record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(checked), s.position

    cycle_fn, cycle_args = g.function(
        2, ("int64",) * 9, "int64",
        "Validate shared catalog records and reject containment cycles.", cycle_check)

    def commit(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the validation workspace from commit handles.")
        for index in (1, 3, 4, 5):
            s.require(eq(eq(a(args, 13), a(args, index)), c(0)), state, "bounds_exception")
        s.edge(g.call(cycle_fn, cycle_args,
                      (a(args, 0), *(a(args, i) for i in range(6, 13)), a(args, 13))))
        return call(45, 4, *(a(args, i) for i in range(13)),
                    *(a(args, i) for i in range(14, 18))), s.position

    g.function(3, ("int64",) * 14 + ("text",) * 4, "int64",
               "Validate the shared catalog and journal the staged write set.", commit)
    document = g.document()
    document["metadata"][0]["library_id"] = 47
    return document


if __name__ == "__main__":
    print_document(build())
