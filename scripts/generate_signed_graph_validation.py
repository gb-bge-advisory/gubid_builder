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
    # Resolve these late imports after generating the existing graph.
    count_placeholders = (-1, tuple(range(-2, -11, -1)))
    scan_placeholders = (-11, tuple(range(-12, -23, -1)))
    edge_placeholders = (-23, tuple(range(-24, -35, -1)))
    copy_placeholders = (-35, tuple(range(-36, -41, -1)))
    imports[(45, 11)] = count_placeholders
    imports[(45, 14)] = scan_placeholders
    imports[(48, 8)] = edge_placeholders
    g.native[(6, 15)] = copy_placeholders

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

        special_max = s.declare(call(45, 10, *query(9, c(2**63 - 1))), "Check the special-edge key range.")
        s.require(eq(op("less", c(2), v(special_max)), c(0)), state, "binary_format_exception")
        nodes = s.declare(call(45, 11, *(a(args, i) for i in range(3)), c(2),
                               *(a(args, i) for i in range(3, 8))),
                          "Count node records after one shared-view validation.")
        s.require(eq(op("less", v(nodes), c(0)), c(0)), state, "bounds_exception")
        s.require(eq(op("less", c((2**63 - 1) // 17), v(nodes)), c(0)), state, "bounds_exception")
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

        batch = s.declare(g.native_call(6, 10, c(1024)), "Allocate the node key batch.")
        listing, release_batch = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        index = listing.declare(c(0), "List all node IDs.")
        key = listing.declare(c(0), "Continue after the last listed node ID.")
        count = listing.declare(call(45, 14, *query(2, v(key)), v(batch)), "Read the first node key batch.")
        listing.require(eq(op("less", v(count), c(0)), c(0)), state, "binary_format_exception")
        batches = listing.loop(op("less", c(0), v(count)))
        batches.require(eq(op("less", c(64), v(count)), c(0)), state, "binary_format_exception")
        cursor = batches.declare(c(0), "Visit node keys in the batch.")
        entries = batches.loop(op("less", v(cursor), v(count)))
        next_key = entries.declare(call(9, 14, v(batch), op("multiply", v(cursor), c(16))),
                                   "Read the next node key.")
        entries.require(op("less", v(key), v(next_key)), state, "binary_format_exception")
        entries.require(op("less", v(index), v(nodes)), state, "binary_format_exception")
        entries.edge(call(9, 15, a(args, 8), slot(v(index)), v(next_key)))
        entries.edge(g.assign(key, v(next_key)))
        entries.edge(g.assign(index, op("add", v(index), c(1))))
        entries.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        batches.edge(g.assign(count, call(45, 14, *query(2, v(key)), v(batch))))
        batches.require(eq(op("less", v(count), c(0)), c(0)), state, "binary_format_exception")
        listing.require(eq(v(index), v(nodes)), state, "binary_format_exception")
        release_batch.edge(g.native_call(6, 17, v(batch)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (listing.block, release_batch.block)))
        edge = s.declare(g.native_call(6, 10, c(EDGE_SIZE)), "Allocate the edge record.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        edge_batch = body.declare(g.native_call(6, 10, c(4096)), "Allocate the physical edge batch.")
        scans, release_batch = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))

        def scan_edges(steps, action):
            table = steps.declare(c(3), "Visit the positive, negative and special edge trees.")
            tables = steps.loop(op("less", v(table), c(10)))
            key = tables.declare(c(0), "Continue after the last physical edge key.")
            count = tables.declare(c(1), "Read physical edge batches until exhausted.")
            batches = tables.loop(op("less", c(0), v(count)))
            used = batches.declare(call(48, 8, *(a(args, i) for i in range(3)), v(table), v(key),
                                        *(a(args, i) for i in range(3, 8)), v(edge_batch)),
                                   "Read checked physical edges.")
            batches.require(eq(op("less", v(used), c(8)), c(0)), state, "binary_format_exception")
            batches.require(eq(op("less", c(4096), v(used)), c(0)), state, "binary_format_exception")
            batches.edge(g.assign(count, call(9, 14, v(edge_batch), c(0))))
            batches.require(eq(op("less", c(51), v(count)), c(0)), state, "binary_format_exception")
            batches.require(eq(v(used), op("add", c(8), op("multiply", v(count), c(24 + EDGE_SIZE)))),
                            state, "binary_format_exception")
            index = batches.declare(c(0), "Visit checked edges in this batch.")
            entries = batches.loop(op("less", v(index), v(count)))
            offset = entries.declare(op("add", c(8), op("multiply", v(index), c(24 + EDGE_SIZE))),
                                     "Locate the checked edge.")
            next_key = entries.declare(call(9, 14, v(edge_batch), v(offset)), "Read the physical key.")
            entries.require(op("less", v(key), v(next_key)), state, "binary_format_exception")
            entries.edge(g.native_call(6, 15, v(edge_batch), op("add", v(offset), c(24)),
                                       v(edge), c(0), c(EDGE_SIZE)))
            edge_id = entries.declare(call(27, 8, v(edge)), "Read the checked signed ID.")
            action(entries, v(edge_id))
            entries.edge(g.assign(key, v(next_key)))
            entries.edge(g.assign(index, op("add", v(index), c(1))))
            positive, other = tables.branch(eq(v(table), c(3)))
            positive.edge(g.assign(table, c(8)))
            other.edge(g.assign(table, op("add", v(table), c(1))))

        links = scans.declare(c(0), "Count non-root containment edges.")

        def check_edge(scan, edge_id):
            nonpositive, _ = scan.branch(eq(op("less", c(0), edge_id), c(0)))
            nonpositive.edge(g.assign(checked, op("add", v(checked), c(1))))
            source = scan.declare(call(27, 9, v(edge)), "Read the edge source.")
            nonroot, _ = scan.branch(op("less", c(0), v(source)))
            find_node(nonroot, v(source))
            target = find_node(scan, call(27, 10, v(edge)))
            containment, _ = scan.branch(eq(call(27, 11, v(edge)), c(1)))
            nonroot, _ = containment.branch(op("less", c(0), v(source)))
            degree_offset = op("add", slot(target), c(8))
            degree = nonroot.declare(call(9, 14, a(args, 8), degree_offset), "Read the incoming count.")
            nonroot.edge(call(9, 15, a(args, 8), degree_offset, op("add", v(degree), c(1))))
            nonroot.require(op("less", v(links), op("subtract", c((2**63 - 1) // 16), v(nodes))),
                            state, "bounds_exception")
            nonroot.edge(g.assign(links, op("add", v(links), c(1))))

        scan_edges(scans, check_edge)
        bytes_needed = scans.declare(op("multiply", op("add", v(nodes), v(links)), c(16)),
                                     "Measure adjacency heads, queue and links.")
        adjacency = scans.declare(g.native_call(6, 10, v(bytes_needed)), "Allocate cycle-check indexes.")
        indexed, release_index = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        indexed.edge(g.native_call(6, 14, v(adjacency), c(0), v(bytes_needed), c(0)))
        queue_base = op("multiply", v(nodes), c(8))
        links_base = op("multiply", v(nodes), c(16))
        link_index = indexed.declare(c(0), "Index each non-root containment edge.")

        def index_edge(scan, edge_id):
            containment, _ = scan.branch(eq(call(27, 11, v(edge)), c(1)))
            source = containment.declare(call(27, 9, v(edge)), "Read the edge source.")
            nonroot, _ = containment.branch(op("less", c(0), v(source)))
            nonroot.require(op("less", v(link_index), v(links)), state, "binary_format_exception")
            source_index = nonroot.declare(find_node(nonroot, v(source)), "Locate the source node.")
            target_index = nonroot.declare(find_node(nonroot, call(27, 10, v(edge))), "Locate the target node.")
            head_offset = op("multiply", v(source_index), c(8))
            link_offset = op("add", links_base, op("multiply", v(link_index), c(16)))
            previous = nonroot.declare(call(9, 14, v(adjacency), head_offset), "Read the prior adjacency head.")
            nonroot.edge(call(9, 15, v(adjacency), link_offset, v(previous)))
            nonroot.edge(call(9, 15, v(adjacency), op("add", link_offset, c(8)), v(target_index)))
            nonroot.edge(call(9, 15, v(adjacency), head_offset, op("add", v(link_index), c(1))))
            nonroot.edge(g.assign(link_index, op("add", v(link_index), c(1))))

        scan_edges(indexed, index_edge)
        indexed.require(eq(v(link_index), v(links)), state, "binary_format_exception")

        front = indexed.declare(c(0), "Read from the front of the zero-degree queue.")
        back = indexed.declare(c(0), "Append to the zero-degree queue.")
        cursor = indexed.declare(c(0), "Find all initially removable nodes.")
        initialize = indexed.loop(op("less", v(cursor), v(nodes)))
        zero, _ = initialize.branch(eq(call(9, 14, a(args, 8), op("add", slot(v(cursor)), c(8))), c(0)))
        zero.edge(call(9, 15, v(adjacency), op("add", queue_base, op("multiply", v(back), c(8))), v(cursor)))
        zero.edge(g.assign(back, op("add", v(back), c(1))))
        initialize.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        remove = indexed.loop(op("less", v(front), v(back)))
        selected = remove.declare(call(9, 14, v(adjacency),
                                       op("add", queue_base, op("multiply", v(front), c(8)))),
                                  "Take the next removable node.")
        remove.edge(g.assign(front, op("add", v(front), c(1))))
        current = remove.declare(call(9, 14, v(adjacency), op("multiply", v(selected), c(8))),
                                 "Follow its adjacency list.")
        visit = remove.loop(op("less", c(0), v(current)))
        visit.require(eq(op("less", v(links), v(current)), c(0)), state, "binary_format_exception")
        offset = visit.declare(op("add", links_base, op("multiply", op("subtract", v(current), c(1)), c(16))),
                               "Locate the indexed edge.")
        target = visit.declare(call(9, 14, v(adjacency), op("add", v(offset), c(8))), "Read its target.")
        degree_offset = op("add", slot(v(target)), c(8))
        degree = visit.declare(call(9, 14, a(args, 8), degree_offset), "Read the remaining incoming count.")
        visit.require(op("less", c(0), v(degree)), state, "binary_format_exception")
        visit.edge(call(9, 15, a(args, 8), degree_offset, op("subtract", v(degree), c(1))))
        newly_zero, _ = visit.branch(eq(v(degree), c(1)))
        newly_zero.require(op("less", v(back), v(nodes)), state, "binary_format_exception")
        newly_zero.edge(call(9, 15, v(adjacency), op("add", queue_base, op("multiply", v(back), c(8))), v(target)))
        newly_zero.edge(g.assign(back, op("add", v(back), c(1))))
        visit.edge(g.assign(current, call(9, 14, v(adjacency), v(offset))))
        indexed.require(eq(v(front), v(nodes)), state, "binary_format_exception")
        release_index.edge(g.native_call(6, 17, v(adjacency)))
        scans.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (indexed.block, release_index.block)))
        release_batch.edge(g.native_call(6, 17, v(edge_batch)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (scans.block, release_batch.block)))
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
    references = {}
    for library, operation, placeholders, native in (
        (45, 11, count_placeholders, False), (45, 14, scan_placeholders, False),
        (48, 8, edge_placeholders, False), (6, 15, copy_placeholders, True),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * len(placeholders[1]), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": int(native), "bundle_version": 7 if native else None})
        references.update(zip((placeholders[0], *placeholders[1]), (function, *definitions)))
    for edge in g.edges:
        edge["target_id"] = references.get(edge["target_id"], edge["target_id"])
    assert all(edge["target_id"] >= 0 for edge in g.edges)
    document = g.document()
    document["metadata"][0]["library_id"] = 49
    return document


if __name__ == "__main__":
    print_document(build())
