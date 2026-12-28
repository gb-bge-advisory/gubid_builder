"""Generate GUBID discovery of versioned directory and index-root pages."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    imports = {}
    for library, operations in ((7, ((2, 1), (4, 3))), (9, ((14, 2), (15, 3))), (11, ((6, 1),)),
                                (18, ((3, 1), (4, 3), (5, 3), (9, 1), (12, 3))),
                                (61, ((1, 3),)), (68, ((19, 14),)), (69, ((3, 1),)),
                                (70, ((1, 2), (2, 1), (3, 3), (6, 2))),
                                (71, ((1, 4), (2, 5), (3, 2))), (72, ((2, 1), (3, 2), (4, 2), (5, 2), (6, 3), (8, 3))),
                                (73, ((2, 1), (3, 2), (4, 3), (5, 2), (7, 2))),
                                (75, ((2, 1), (3, 1), (4, 1))),
                                (76, ((2, 1), (4, 2), (5, 2), (6, 2), (8, 1), (10, 1)))):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
            prototype, arguments = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                              "source": 0, "bundle_version": None})
            imports[library, operation] = function, arguments
    copy = g.node(K.EXTERNAL_FUNCTION, "Copy bytes between live byte buffers.")
    prototype, arguments = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                      "source": 1, "bundle_version": 7})
    g.native[6, 15] = copy, arguments
    def c(value):
        return g.constant(value)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def call(library, operation, *values):
        function, definitions = imports[library, operation]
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

        def require(self, condition, state, exception="binary_format_exception"):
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

    def discover(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliased source and scratch buffers before reading pages.")
        for left in range(5):
            for right in range(left + 1, 5):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 5), c(0)), c(0)), state, "bounds_exception")
        for index in range(1, 5):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(4096)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(76, 2, a(args, 1)), "Validate the version 3 directory and count table roots.")
        s.require(op("less", c(0), v(count)), state)
        head = s.declare(call(76, 8, a(args, 1)), "Read the bitmap directory head.")
        manifest = s.declare(call(76, 10, a(args, 1)), "Read the optional adjacency manifest page ID.")
        present, _ = s.branch(op("less", c(0), v(manifest)))
        present.edge(call(18, 4, a(args, 0), v(manifest), a(args, 2)))
        present.edge(call(75, 2, a(args, 2)))
        outgoing = present.declare(call(75, 3, a(args, 2)), "Read the outgoing adjacency root page ID.")
        incoming = present.declare(call(75, 4, a(args, 2)), "Read the incoming adjacency root page ID.")
        for root in (outgoing, incoming):
            present.require(op("equal", op("equal", v(root), v(manifest)), c(0)), state)
            present.require(op("equal", op("equal", v(root), v(head)), c(0)), state)
        index = present.declare(c(0), "Inspect each catalog tree root for conflicting index roots.")
        scan = present.loop(op("less", v(index), v(count)))
        table_root = scan.declare(call(76, 6, a(args, 1), v(index)), "Read the indexed catalog root page ID.")
        for root in (outgoing, incoming):
            scan.require(op("equal", op("equal", v(root), v(table_root)), c(0)), state)
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        for root, scratch, direction in ((outgoing, 3, 1), (incoming, 4, 2)):
            present.edge(call(18, 4, a(args, 0), v(root), a(args, scratch)))
            children = present.declare(call(73, 2, a(args, scratch)), "Validate the adjacency routing page.")
            present.require(op("equal", op("less", a(args, 5), v(children)), c(0)), state, "bounds_exception")
            present.require(op("equal", g.native_call(6, 12, a(args, scratch), c(8)), c(direction)), state)
        return v(manifest), s.position

    discover_function, discover_args = g.function(
        1, ("int64",) * 6, "int64",
        "Discover a version 3 directory, optional manifest and direction-checked adjacency roots.", discover,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Distinct 4096-byte scratch buffer receiving the root directory page.",
                              "Distinct 4096-byte scratch buffer receiving the optional manifest page.",
                              "Distinct 4096-byte scratch buffer receiving the outgoing routing page.",
                              "Distinct 4096-byte scratch buffer receiving the incoming routing page.",
                              "Nonnegative maximum number of children allowed in either routing page."),
        result_intention="Manifest page ID, or zero when absent; invalid pages and conflicts raise an error.",
        return_argument_intention="The validated manifest page ID, or zero when no manifest is stored.")

    def validate_tree(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliases and invalid resource limits before reading the staged view.")
        buffers = (0, 2, 3, 4, 5, 6)
        for index, left in enumerate(buffers):
            for right in buffers[index + 1:]:
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Keep mutable scratch separate from the borrowed cache.")
        for index in buffers[1:]:
            s.require(op("equal", op("equal", a(args, index), v(cache)), c(0)), state, "bounds_exception")
        s.require(op("less", c(1), a(args, 1)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 7), c(0)), c(0)), state, "bounds_exception")
        for index in (2, 3):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(4096)),
                      state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 2)))
        count = s.declare(call(73, 2, a(args, 2)), "Validate the routing page and count its children.")
        s.require(op("equal", op("less", a(args, 7), v(count)), c(0)), state, "bounds_exception")
        size = s.declare(c(24), "Select the fixed key size for the routing direction.")
        incoming, _ = s.branch(op("equal", g.native_call(6, 12, a(args, 2), c(8)), c(2)))
        incoming.edge(g.assign(size, c(32)))
        for index in (4, 5, 6):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), v(size)),
                      state, "bounds_exception")
        total = s.declare(c(0), "Count all keys across the validated child leaves.")
        slot = s.declare(c(0), "Visit each routing entry in key order.")
        entries = s.loop(op("less", v(slot), v(count)))
        offset = entries.declare(op("add", c(16), op("multiply", v(slot), op("add", v(size), c(8)))),
                                 "Locate the already validated separator and child ID.")
        child = entries.declare(c(0), "Decode the routing entry's little-endian child page ID.")
        for byte in range(7, -1, -1):
            entries.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                g.native_call(6, 12, a(args, 2), op("add", op("add", v(offset), v(size)), c(byte))))))
        entries.require(op("less", c(1), v(child)), state)
        entries.require(op("equal", op("equal", v(child), a(args, 1)), c(0)), state)
        entries.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        leaf_count = entries.declare(call(72, 2, a(args, 3)), "Validate the staged child leaf.")
        entries.require(op("less", c(0), v(leaf_count)), state)
        entries.require(op("equal", g.native_call(6, 12, a(args, 2), c(8)),
                           g.native_call(6, 12, a(args, 3), c(8))), state)
        entries.edge(g.native_call(6, 15, a(args, 2), v(offset), a(args, 4), c(0), v(size)))
        entries.edge(call(72, 8, a(args, 3), c(0), a(args, 5)))
        entries.require(op("equal", call(71, 3, a(args, 4), a(args, 5)), c(0)), state)
        previous, _ = entries.branch(op("less", c(0), v(slot)))
        previous.require(op("equal", call(71, 3, a(args, 6), a(args, 5)), c(-1)), state)
        entries.edge(call(72, 8, a(args, 3), op("subtract", v(leaf_count), c(1)), a(args, 6)))
        entries.edge(g.assign(total, op("add", v(total), v(leaf_count))))
        entries.edge(g.assign(slot, op("add", v(slot), c(1))))
        return v(total), s.position

    tree_function, tree_args = g.function(
        2, ("int64",) * 8, "int64",
        "Validate a staged two-level adjacency tree by reading each referenced leaf.", validate_tree,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Root page ID in the staged view, at least two.",
                              "Distinct 4096-byte scratch buffer receiving the root.",
                              "Distinct 4096-byte scratch buffer receiving each leaf.",
                              "Distinct key-sized scratch buffer receiving each separator.",
                              "Distinct key-sized scratch buffer receiving each leaf minimum.",
                              "Distinct key-sized scratch buffer receiving the preceding leaf maximum.",
                              "Nonnegative maximum allowed child count."),
        result_intention="Total key count; malformed pages or inconsistent ranges raise an error.",
        return_argument_intention="The total key count of the validated tree.")

    def lower_bound(block, args, validated=False):
        s = Steps(block)
        state = s.declare(c(0), "Keep query and output distinct from the staged view and scratch buffers.")
        if validated:
            s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 2)))
        else:
            for index in (0, 2, 3, 4, 5, 6):
                for other in (8, 9):
                    s.require(op("equal", op("equal", a(args, index), a(args, other)), c(0)),
                              state, "bounds_exception")
            s.require(op("equal", op("equal", a(args, 8), a(args, 9)), c(0)), state, "bounds_exception")
            cache = s.declare(call(18, 9, a(args, 0)), "Keep query and output separate from the borrowed cache.")
            for index in (8, 9):
                s.require(op("equal", op("equal", a(args, index), v(cache)), c(0)), state, "bounds_exception")
            s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in range(8))))
        child = s.declare(call(73, 3, a(args, 2), a(args, 8)),
                          "Validate and route the query in the validated root.")
        size = s.declare(g.native_call(6, 11, a(args, 8)), "Read the validated query key size.")
        s.require(op("equal", g.native_call(6, 11, a(args, 9)), v(size)), state, "bounds_exception")
        result = s.declare(c(0), "Return zero when no key meets the lower bound.")
        present, _ = s.branch(op("less", c(0), v(child)))
        count = present.declare(
            op("add", g.native_call(6, 12, a(args, 2), c(10)),
               op("multiply", g.native_call(6, 12, a(args, 2), c(11)), c(256))),
            "Count the already validated root entries.")
        index = present.declare(c(0), "Find the routed child in the validated root.")
        found = present.declare(c(0), "Track the matching routing entry.")
        search = present.loop(op("multiply", op("less", v(index), v(count)), op("equal", v(found), c(0))))
        offset = search.declare(
            op("add", op("add", c(16), op("multiply", v(index), op("add", v(size), c(8)))), v(size)),
            "Locate the routed entry's little-endian child ID.")
        candidate = search.declare(c(0), "Decode the current validated child ID.")
        for byte in range(7, -1, -1):
            search.edge(g.assign(candidate, op("add", op("multiply", v(candidate), c(256)),
                g.native_call(6, 12, a(args, 2), op("add", v(offset), c(byte))))))
        equal, unequal = search.branch(op("equal", v(candidate), v(child)))
        equal.edge(g.assign(found, c(1)))
        unequal.edge(g.assign(index, op("add", v(index), c(1))))
        present.require(op("equal", v(found), c(1)), state)
        present.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        slot = present.declare(call(72, 3, a(args, 3), a(args, 8)),
                               "Locate the lower bound in the routed leaf.")
        leaf_count = present.declare(call(72, 2, a(args, 3)), "Count the routed leaf's keys.")
        advance, _ = present.branch(op("equal", v(slot), v(leaf_count)))
        advance.edge(g.assign(index, op("add", v(index), c(1))))
        next_leaf, _ = advance.branch(op("less", v(index), v(count)))
        next_offset = next_leaf.declare(
            op("add", op("add", c(16), op("multiply", v(index), op("add", v(size), c(8)))), v(size)),
            "Locate the next validated child ID.")
        following = next_leaf.declare(c(0), "Decode the following child page ID.")
        for byte in range(7, -1, -1):
            next_leaf.edge(g.assign(following, op("add", op("multiply", v(following), c(256)),
                g.native_call(6, 12, a(args, 2), op("add", v(next_offset), c(byte))))))
        next_leaf.edge(call(18, 4, a(args, 0), v(following), a(args, 3)))
        next_leaf.edge(g.assign(slot, c(0)))
        next_leaf.edge(g.assign(leaf_count, call(72, 2, a(args, 3))))
        remaining, _ = present.branch(op("less", v(index), v(count)))
        remaining.require(op("less", v(slot), v(leaf_count)), state)
        remaining.edge(call(72, 8, a(args, 3), v(slot), a(args, 9)))
        remaining.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(
        3, ("int64",) * 10, "int64",
        "Find the inclusive lower-bound key in a staged adjacency tree.", lower_bound,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Root page ID in the staged view, at least two.",
                              "Distinct 4096-byte scratch buffer receiving the root.",
                              "Distinct 4096-byte scratch buffer receiving leaf pages.",
                              "Distinct key-sized scratch buffer receiving separators.",
                              "Distinct key-sized scratch buffer receiving leaf minima.",
                              "Distinct key-sized scratch buffer receiving leaf maxima.",
                              "Nonnegative maximum allowed child count.",
                              "Distinct canonical query key matching the routing direction.",
                              "Distinct key-sized output buffer, unchanged if no key is found."),
        result_intention="One if a key was copied, zero when exhausted; invalid input raises an error.",
        return_argument_intention="Whether a lower-bound key was copied.")
    lower_function, lower_args = g.function(
        None, ("int64",) * 10, "int64",
        "Find a lower-bound key after complete staged-tree validation in the same stable view.",
        lambda block, args: lower_bound(block, args, True),
        parameter_intentions=("Active write-set buffer.", "Previously validated root page ID.",
                              "Distinct root page scratch buffer.", "Distinct leaf page scratch buffer.",
                              "Distinct separator scratch buffer.", "Distinct minimum scratch buffer.",
                              "Distinct maximum scratch buffer.", "Previously checked child limit.",
                              "Distinct canonical query key.", "Distinct key-sized output buffer."),
        result_intention="One if a key was copied, otherwise zero.",
        return_argument_intention="Whether a lower-bound key was copied.")

    def page(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the query, output, aliases and requested page capacity.")
        for index in (0, 2, 3, 4, 5, 6):
            for other in (8, 9):
                s.require(op("equal", op("equal", a(args, index), a(args, other)), c(0)),
                          state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 8), a(args, 9)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Keep query and output separate from the borrowed cache.")
        for index in (8, 9):
            s.require(op("equal", op("equal", a(args, index), v(cache)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 10), c(0)), c(0)), state, "bounds_exception")
        s.require(op("less", a(args, 10), c(2**63 - 1)), state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in range(8))))
        child = s.declare(call(73, 3, a(args, 2), a(args, 8)),
                          "Validate and route the inclusive lower-bound query.")
        size = s.declare(g.native_call(6, 11, a(args, 8)), "Read the validated key size.")
        capacity = s.declare(op("add", a(args, 10), c(1)), "Reserve one key for continuation.")
        s.require(op("equal", op("less", op("divide", g.native_call(6, 11, a(args, 9)), v(size)),
                                 v(capacity)), c(0)), state, "bounds_exception")
        written = s.declare(c(0), "Count the packed keys copied to the output.")
        present, _ = s.branch(op("less", c(0), v(child)))
        count = present.declare(
            op("add", g.native_call(6, 12, a(args, 2), c(10)),
               op("multiply", g.native_call(6, 12, a(args, 2), c(11)), c(256))),
            "Count the already validated root entries.")
        index = present.declare(c(0), "Find the routed child in the validated root.")
        found = present.declare(c(0), "Track the matching routing entry.")
        search = present.loop(op("multiply", op("less", v(index), v(count)), op("equal", v(found), c(0))))
        offset = search.declare(
            op("add", op("add", c(16), op("multiply", v(index), op("add", v(size), c(8)))), v(size)),
            "Locate the current entry's little-endian child ID.")
        candidate = search.declare(c(0), "Decode the current validated child ID.")
        for byte in range(7, -1, -1):
            search.edge(g.assign(candidate, op("add", op("multiply", v(candidate), c(256)),
                g.native_call(6, 12, a(args, 2), op("add", v(offset), c(byte))))))
        equal, unequal = search.branch(op("equal", v(candidate), v(child)))
        equal.edge(g.assign(found, c(1)))
        unequal.edge(g.assign(index, op("add", v(index), c(1))))
        present.require(op("equal", v(found), c(1)), state)
        present.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        slot = present.declare(call(72, 3, a(args, 3), a(args, 8)),
                               "Locate the lower bound in the routed leaf.")
        leaf_count = present.declare(call(72, 2, a(args, 3)), "Count the routed leaf's keys.")
        leaves = present.loop(op("multiply", op("less", v(index), v(count)),
                                 op("less", v(written), v(capacity))))
        keys = leaves.loop(op("multiply", op("less", v(slot), v(leaf_count)),
                              op("less", v(written), v(capacity))))
        keys.edge(g.native_call(6, 15, a(args, 3), op("add", c(16), op("multiply", v(slot), v(size))),
                                a(args, 9), op("multiply", v(written), v(size)), v(size)))
        keys.edge(g.assign(slot, op("add", v(slot), c(1))))
        keys.edge(g.assign(written, op("add", v(written), c(1))))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        more, _ = leaves.branch(op("multiply", op("less", v(index), v(count)),
                                  op("less", v(written), v(capacity))))
        next_offset = more.declare(
            op("add", op("add", c(16), op("multiply", v(index), op("add", v(size), c(8)))), v(size)),
            "Locate the next validated child ID.")
        following = more.declare(c(0), "Decode the following child page ID.")
        for byte in range(7, -1, -1):
            more.edge(g.assign(following, op("add", op("multiply", v(following), c(256)),
                g.native_call(6, 12, a(args, 2), op("add", v(next_offset), c(byte))))))
        more.edge(call(18, 4, a(args, 0), v(following), a(args, 3)))
        more.edge(g.assign(leaf_count, call(72, 2, a(args, 3))))
        more.edge(g.assign(slot, c(0)))
        return v(written), s.position

    g.function(
        4, ("int64",) * 11, "int64",
        "Copy an inclusive staged adjacency key page and one optional continuation key.", page,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Root page ID in the staged view, at least two.",
                              "Distinct 4096-byte scratch buffer receiving the root.",
                              "Distinct 4096-byte scratch buffer receiving leaf pages.",
                              "Distinct key-sized scratch buffer receiving separators.",
                              "Distinct key-sized scratch buffer receiving leaf minima.",
                              "Distinct key-sized scratch buffer receiving leaf maxima.",
                              "Nonnegative maximum allowed child count.",
                              "Distinct canonical inclusive lower-bound query.",
                              "Distinct output buffer large enough for limit plus one packed keys.",
                              "Nonnegative requested page size, strictly less than maximum int64."),
        result_intention="Number of keys copied, at most limit plus one; the extra key continues the scan.",
        return_argument_intention="The number of packed keys written to the output buffer.")

    def edit_existing_leaf(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check editing buffers, operation and staged-page budget.")
        buffers = (0, 2, 3, 4, 5, 6, 8, 9, 10, 13, 14)
        for index, left in enumerate(buffers):
            for right in buffers[index + 1:]:
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Keep edit buffers separate from the borrowed cache.")
        for index in buffers[1:]:
            s.require(op("equal", op("equal", a(args, index), v(cache)), c(0)), state, "bounds_exception")
        valid_operation = op("add", op("equal", a(args, 11), c(0)), op("equal", a(args, 11), c(1)))
        s.require(op("equal", valid_operation, c(1)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 12), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 9)), c(16)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 10)), c(8192)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 13)), c(8)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 14)), c(4096)), state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in range(8))))
        child = s.declare(call(73, 3, a(args, 2), a(args, 8)),
                          "Route the canonical query to an existing leaf.")
        s.require(op("less", c(0), v(child)), state, "bounds_exception")
        root_staged = s.declare(call(18, 4, a(args, 0), a(args, 1), a(args, 2)),
                                "Determine whether the root already occupies a staged slot.")
        child_staged = s.declare(call(18, 4, a(args, 0), v(child), a(args, 3)),
                                 "Read the child and determine whether it is already staged.")
        current = s.declare(call(18, 3, a(args, 0)), "Count already staged pages.")
        s.require(op("equal", op("less", a(args, 12), v(current)), c(0)), state, "bounds_exception")
        s.edge(call(72, 8, a(args, 3), c(0), a(args, 4)))
        slot = s.declare(call(72, 3, a(args, 3), a(args, 8)), "Find the key's lower-bound slot.")
        count = s.declare(call(72, 2, a(args, 3)), "Count the existing child keys.")
        deleting, _ = s.branch(op("equal", a(args, 11), c(0)))
        at_slot, _ = deleting.branch(op("less", v(slot), v(count)))
        at_slot.edge(call(72, 8, a(args, 3), v(slot), a(args, 5)))
        found, _ = at_slot.branch(op("equal", call(71, 3, a(args, 5), a(args, 8)), c(0)))
        found.require(op("less", c(1), v(count)), state, "bounds_exception")
        result = s.declare(c(0), "Report whether the existing leaf changed.")
        inserting, removing = s.branch(op("equal", a(args, 11), c(1)))
        inserting.edge(g.assign(result, call(72, 4, a(args, 3), a(args, 8))))
        removing.edge(g.assign(result, call(72, 5, a(args, 3), a(args, 8))))
        changed, _ = s.branch(op("equal", v(result), c(1)))
        changed.edge(call(72, 8, a(args, 3), c(0), a(args, 5)))
        new_minimum, unchanged_minimum = changed.branch(
            op("equal", op("equal", call(71, 3, a(args, 4), a(args, 5)), c(0)), c(0)))
        needed = op("subtract", op("add", v(current), c(2)), op("add", v(root_staged), v(child_staged)))
        new_minimum.require(op("equal", op("less", a(args, 12), needed), c(0)), state, "bounds_exception")
        new_minimum.edge(call(73, 5, a(args, 2), a(args, 4)))
        new_minimum.edge(call(73, 4, a(args, 2), a(args, 5), v(child)))
        first_root, first_child = new_minimum.branch(op("less", a(args, 1), v(child)))
        for part, first_id, second_id, first_page, second_page in (
                (first_root, a(args, 1), v(child), a(args, 2), a(args, 3)),
                (first_child, v(child), a(args, 1), a(args, 3), a(args, 2))):
            part.edge(call(9, 15, a(args, 9), c(0), first_id))
            part.edge(call(9, 15, a(args, 9), c(8), second_id))
            part.edge(g.native_call(6, 15, first_page, c(0), a(args, 10), c(0), c(4096)))
            part.edge(g.native_call(6, 15, second_page, c(0), a(args, 10), c(4096), c(4096)))
        new_minimum.edge(call(18, 12, a(args, 0), a(args, 9), a(args, 10)))
        needed = op("subtract", op("add", v(current), c(1)), v(child_staged))
        unchanged_minimum.require(op("equal", op("less", a(args, 12), needed), c(0)), state, "bounds_exception")
        unchanged_minimum.edge(call(9, 15, a(args, 13), c(0), v(child)))
        unchanged_minimum.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 14), c(0), c(4096)))
        unchanged_minimum.edge(call(18, 12, a(args, 0), a(args, 13), a(args, 14)))
        return v(result), s.position

    edit_existing_function, edit_existing_args = g.function(
        5, ("int64",) * 15, "int64",
        "Atomically stage a key edit within an existing nonempty adjacency leaf.", edit_existing_leaf,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Already-owned root page ID in the staged view.",
                              "Distinct 4096-byte scratch buffer receiving and editing the root.",
                              "Distinct 4096-byte scratch buffer receiving and editing the routed leaf.",
                              "Distinct key-sized scratch buffer receiving the old minimum.",
                              "Distinct key-sized scratch buffer receiving keys and the new minimum.",
                              "Distinct key-sized scratch buffer receiving the preceding leaf maximum.",
                              "Nonnegative maximum allowed child count.",
                              "Distinct canonical key to insert or delete.",
                              "Distinct 16-byte scratch buffer for ordered staged page IDs.",
                              "Distinct 8192-byte scratch buffer for the staged page images.",
                              "One to insert or zero to delete.",
                              "Nonnegative maximum staged-page count after the edit.",
                              "Distinct 8-byte scratch buffer for a single staged page ID.",
                              "Distinct 4096-byte scratch buffer for a single staged page image."),
        result_intention="One if changed, zero if already present or absent; unsupported edits raise an error.",
        return_argument_intention="Whether a key was inserted or deleted.")

    def split_insert(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page and key buffers before changing the private images.")
        for left in range(7):
            for right in range(left + 1, 7):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        for index in (7, 8):
            s.require(op("less", c(1), a(args, index)), state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 7), a(args, 8)), c(0)), state, "bounds_exception")
        count = s.declare(call(73, 2, a(args, 0)), "Validate the routing page before insertion.")
        leaf_count = s.declare(call(72, 2, a(args, 1)), "Validate the selected populated leaf.")
        s.require(op("equal", call(72, 2, a(args, 2)), c(0)), state)
        direction = s.declare(g.native_call(6, 12, a(args, 0), c(8)), "Read the validated direction.")
        for index in (1, 2):
            s.require(op("equal", g.native_call(6, 12, a(args, index), c(8)), v(direction)), state)
        size = s.declare(c(24), "Select the fixed key size for the routing direction.")
        incoming, _ = s.branch(op("equal", v(direction), c(2)))
        incoming.edge(g.assign(size, c(32)))
        for index in (3, 4, 5, 6):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), v(size)),
                      state, "bounds_exception")
        s.require(op("less", c(0), a(args, 9)), state, "bounds_exception")
        s.require(op("less", a(args, 9), v(leaf_count)), state, "bounds_exception")
        capacity = op("divide", c(4080), op("add", v(size), c(8)))
        s.require(op("less", v(count), capacity), state, "bounds_exception")
        s.require(op("equal", call(73, 3, a(args, 0), a(args, 3)), a(args, 7)), state)
        s.edge(call(72, 8, a(args, 1), c(0), a(args, 4)))
        index = s.declare(c(0), "Find the selected child and reject a reused new child ID.")
        found = s.declare(c(0), "Track the selected root entry.")
        scan = s.loop(op("less", v(index), v(count)))
        offset = scan.declare(op("add", c(16), op("multiply", v(index), op("add", v(size), c(8)))),
                              "Locate the validated root entry.")
        child = scan.declare(c(0), "Decode its validated little-endian child ID.")
        for byte in range(7, -1, -1):
            scan.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                g.native_call(6, 12, a(args, 0), op("add", op("add", v(offset), v(size)), c(byte))))))
        scan.require(op("equal", op("equal", v(child), a(args, 8)), c(0)), state, "bounds_exception")
        selected, _ = scan.branch(op("equal", v(child), a(args, 7)))
        selected.edge(g.assign(found, c(1)))
        selected.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 5), c(0), v(size)))
        selected.require(op("equal", call(71, 3, a(args, 4), a(args, 5)), c(0)), state)
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        s.require(op("equal", v(found), c(1)), state)
        slot = s.declare(call(72, 3, a(args, 1), a(args, 3)), "Reject an already-present key before splitting.")
        at_slot, _ = s.branch(op("less", v(slot), v(leaf_count)))
        at_slot.edge(call(72, 8, a(args, 1), v(slot), a(args, 5)))
        at_slot.require(op("equal", op("equal", call(71, 3, a(args, 5), a(args, 3)), c(0)), c(0)),
                        state, "bounds_exception")
        s.edge(call(72, 6, a(args, 1), a(args, 2), a(args, 9)))
        s.edge(call(72, 8, a(args, 2), c(0), a(args, 6)))
        goes_left, goes_right = s.branch(op("equal", call(71, 3, a(args, 3), a(args, 6)), c(-1)))
        goes_left.edge(call(72, 4, a(args, 1), a(args, 3)))
        goes_right.edge(call(72, 4, a(args, 2), a(args, 3)))
        s.edge(call(72, 8, a(args, 1), c(0), a(args, 5)))
        changed, _ = s.branch(op("equal", op("equal", call(71, 3, a(args, 4), a(args, 5)), c(0)), c(0)))
        changed.edge(call(73, 5, a(args, 0), a(args, 4)))
        changed.edge(call(73, 4, a(args, 0), a(args, 5), a(args, 7)))
        s.edge(call(72, 8, a(args, 2), c(0), a(args, 6)))
        s.edge(call(73, 4, a(args, 0), a(args, 6), a(args, 8)))
        return c(1), s.position

    split_insert_function, split_insert_args = g.function(
        6, ("int64",) * 10, "int64",
        "Split a private adjacency leaf and insert a missing key into the resulting pages.", split_insert,
        parameter_intentions=("Distinct 4096-byte routing page buffer to update.",
                              "Distinct 4096-byte populated routed leaf buffer to split.",
                              "Distinct 4096-byte empty leaf buffer of the same direction.",
                              "Distinct canonical missing key routed to the populated leaf.",
                              "Distinct key-sized scratch buffer for the old leaf minimum.",
                              "Distinct key-sized scratch buffer for the selected or new minimum.",
                              "Distinct key-sized scratch buffer for the right leaf minimum.",
                              "Existing selected child page ID, at least two.",
                              "Distinct unused new child page ID, at least two.",
                              "Split pivot: both output leaves must remain nonempty."),
        result_intention="One after splitting and inserting; invalid inputs raise an error.",
        return_argument_intention="One after splitting the private pages and inserting the key.")

    def initialize_first_leaf(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the empty page buffers and new page ID before mutation.")
        for left in range(3):
            for right in range(left + 1, 3):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        s.require(op("less", c(1), a(args, 3)), state, "bounds_exception")
        s.require(op("equal", call(73, 2, a(args, 0)), c(0)), state)
        s.require(op("equal", call(72, 2, a(args, 1)), c(0)), state)
        s.require(op("equal", g.native_call(6, 12, a(args, 0), c(8)),
                     g.native_call(6, 12, a(args, 1), c(8))), state)
        s.require(op("equal", call(73, 3, a(args, 0), a(args, 2)), c(0)), state)
        s.edge(call(72, 4, a(args, 1), a(args, 2)))
        s.edge(call(73, 4, a(args, 0), a(args, 2), a(args, 3)))
        return c(1), s.position

    initialize_first_function, initialize_first_args = g.function(
        7, ("int64",) * 4, "int64",
        "Insert the first key into private empty adjacency root and leaf pages.", initialize_first_leaf,
        parameter_intentions=("Distinct 4096-byte empty routing page to update.",
                              "Distinct 4096-byte empty leaf of the same direction to update.",
                              "Distinct canonical key matching the page direction.",
                              "Unused child page ID, at least two."),
        result_intention="One after inserting the first key; invalid inputs raise an error.",
        return_argument_intention="One after initializing the private tree pages.")

    def remove_last_key(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check distinct private page, key and scratch buffers.")
        for left in range(4):
            for right in range(left + 1, 4):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        s.require(op("less", c(1), a(args, 4)), state, "bounds_exception")
        s.edge(call(73, 2, a(args, 0)))
        s.require(op("equal", call(72, 2, a(args, 1)), c(1)), state)
        s.require(op("equal", g.native_call(6, 12, a(args, 0), c(8)),
                     g.native_call(6, 12, a(args, 1), c(8))), state)
        s.require(op("equal", call(73, 3, a(args, 0), a(args, 2)), a(args, 4)), state)
        s.edge(call(72, 8, a(args, 1), c(0), a(args, 3)))
        s.require(op("equal", call(71, 3, a(args, 2), a(args, 3)), c(0)), state)
        slot = s.declare(c(0), "Find the routed child and verify that its separator matches the leaf.")
        count = s.declare(call(73, 2, a(args, 0)), "Count validated root entries.")
        size = s.declare(g.native_call(6, 11, a(args, 2)), "Read the validated key size.")
        found = s.declare(c(0), "Record the matching child.")
        scan = s.loop(op("less", v(slot), v(count)))
        offset = scan.declare(op("add", c(16), op("multiply", v(slot), op("add", v(size), c(8)))),
                              "Locate the validated root entry.")
        child = scan.declare(c(0), "Decode its little-endian child page ID.")
        for byte in range(7, -1, -1):
            scan.edge(g.assign(child, op("add", op("multiply", v(child), c(256)),
                g.native_call(6, 12, a(args, 0), op("add", op("add", v(offset), v(size)), c(byte))))))
        selected, _ = scan.branch(op("equal", v(child), a(args, 4)))
        selected.edge(g.assign(found, c(1)))
        selected.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 3), c(0), v(size)))
        selected.require(op("equal", call(71, 3, a(args, 2), a(args, 3)), c(0)), state)
        scan.edge(g.assign(slot, op("add", v(slot), c(1))))
        s.require(op("equal", v(found), c(1)), state)
        s.edge(call(73, 5, a(args, 0), a(args, 2)))
        s.edge(call(72, 5, a(args, 1), a(args, 2)))
        return c(1), s.position

    remove_last_function, remove_last_args = g.function(
        8, ("int64",) * 5, "int64",
        "Remove the sole key and its routing entry from private adjacency pages.", remove_last_key,
        parameter_intentions=("Distinct 4096-byte routing page buffer to update.",
                              "Distinct 4096-byte one-key leaf buffer to empty.",
                              "Distinct canonical key that must equal the leaf's only key.",
                              "Distinct key-sized scratch buffer for separator comparison.",
                              "Existing routed child page ID, at least two."),
        result_intention="One after removing the key and routing entry; invalid inputs raise an error.",
        return_argument_intention="One after removing the private leaf's sole key.")

    def validate_index_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the encoded edge sequence and all scratch aliases.")
        buffers = (0, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17)
        for index, left in enumerate(buffers):
            for right in buffers[index + 1:]:
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Keep the encoded input and scratch separate from the cache.")
        for index in buffers[1:]:
            s.require(op("equal", op("equal", a(args, index), v(cache)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), c(0)), c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the packed primary edge key pairs.")
        s.require(op("equal", op("remainder", v(length), c(56)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(56)), "Count the encoded primary edges.")
        s.require(op("equal", op("less", a(args, 4), v(count)), c(0)), state, "bounds_exception")
        for index in (8, 9, 10, 11, 12):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(24)), state, "bounds_exception")
        for index in (13, 14, 15, 16, 17):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(32)), state, "bounds_exception")
        outgoing = s.declare(g.call(tree_function, tree_args, tuple(
            a(args, index) for index in (0, 1, 6, 7, 8, 9, 10, 3))),
            "Validate the outgoing staged tree and count its keys.")
        s.require(op("equal", g.native_call(6, 12, a(args, 6), c(8)), c(1)), state)
        incoming = s.declare(g.call(tree_function, tree_args, tuple(
            a(args, index) for index in (0, 2, 6, 7, 13, 14, 15, 3))),
            "Validate the incoming staged tree and count its keys.")
        s.require(op("equal", g.native_call(6, 12, a(args, 6), c(8)), c(2)), state)
        s.require(op("equal", v(outgoing), v(count)), state)
        s.require(op("equal", v(incoming), v(count)), state)
        index = s.declare(c(0), "Visit encoded edge pairs in increasing signed edge-ID order.")
        records = s.loop(op("less", v(index), v(count)))
        offset = records.declare(op("multiply", v(index), c(56)), "Locate this encoded edge pair.")
        for byte in range(24):
            records.require(op("equal", g.native_call(6, 12, a(args, 5), op("add", v(offset), c(byte))),
                               g.native_call(6, 12, a(args, 5), op("add", v(offset), c(32 + byte)))), state)
        previous, _ = records.branch(op("less", c(0), v(index)))
        previous_offset = previous.declare(op("subtract", v(offset), c(56)), "Locate the previous edge ID.")
        order = previous.declare(c(0), "Determine whether the previous encoded edge ID sorts first.")
        for byte in range(8):
            undecided, _ = previous.branch(op("equal", v(order), c(0)))
            before = undecided.declare(
                g.native_call(6, 12, a(args, 5), op("add", v(previous_offset), c(16 + byte))),
                "Read a byte of the previous signed edge ID.")
            current = undecided.declare(
                g.native_call(6, 12, a(args, 5), op("add", v(offset), c(16 + byte))),
                "Read the corresponding current edge-ID byte.")
            less, not_less = undecided.branch(op("less", v(before), v(current)))
            less.edge(g.assign(order, c(-1)))
            greater, _ = not_less.branch(op("less", v(current), v(before)))
            greater.edge(g.assign(order, c(1)))
        previous.require(op("equal", v(order), c(-1)), state)
        records.edge(g.native_call(6, 15, a(args, 5), v(offset), a(args, 11), c(0), c(24)))
        records.edge(g.native_call(6, 15, a(args, 5), op("add", v(offset), c(24)),
                                   a(args, 16), c(0), c(32)))
        for root, scratch, query, output in (
                (1, (8, 9, 10), 11, 12), (2, (13, 14, 15), 16, 17)):
            found = records.declare(g.call(lower_function, lower_args, tuple(
                a(args, item) for item in (0, root, 6, 7, *scratch, 3, query, output))),
                "Find the encoded edge in the corresponding validated staged tree.")
            records.require(op("equal", v(found), c(1)), state)
            records.require(op("equal", call(71, 3, a(args, query), a(args, output)), c(0)), state)
        records.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    parity_function, parity_args = g.function(
        9, ("int64",) * 18, "int64",
        "Compare two staged adjacency indexes against ordered encoded primary edge pairs.", validate_index_pairs,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Outgoing adjacency root page ID.",
                              "Incoming adjacency root page ID.",
                              "Nonnegative maximum allowed child count for either tree.",
                              "Nonnegative maximum number of supplied primary edges.",
                              "Distinct packed 56-byte outgoing/incoming key pairs in strict signed edge-ID order.",
                              "Distinct 4096-byte scratch buffer for a routing page.",
                              "Distinct 4096-byte scratch buffer for a leaf.",
                              "Distinct 24-byte outgoing separator scratch buffer.",
                              "Distinct 24-byte outgoing minimum scratch buffer.",
                              "Distinct 24-byte outgoing maximum scratch buffer.",
                              "Distinct 24-byte outgoing query scratch buffer.",
                              "Distinct 24-byte outgoing result scratch buffer.",
                              "Distinct 32-byte incoming separator scratch buffer.",
                              "Distinct 32-byte incoming minimum scratch buffer.",
                              "Distinct 32-byte incoming maximum scratch buffer.",
                              "Distinct 32-byte incoming query scratch buffer.",
                              "Distinct 32-byte incoming result scratch buffer."),
        result_intention="Number of matching primary edge pairs; inconsistency raises an error.",
        return_argument_intention="The number of validated primary edge pairs.")

    def encode_index_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the packed rows, destination and distinct key workspaces.")
        for left in range(4):
            for right in range(left + 1, 4):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the packed primary rows.")
        s.require(op("equal", op("remainder", v(length), c(40)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(40)), "Count the primary rows.")
        output = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the packed pair output.")
        s.require(op("equal", op("remainder", v(output), c(56)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("divide", v(output), c(56)), v(count)), state, "bounds_exception")
        for index, size in ((2, 24), (3, 32)):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        index = s.declare(c(0), "Visit each primary edge row in supplied order.")
        rows = s.loop(op("less", v(index), v(count)))
        offset = rows.declare(op("multiply", v(index), c(40)), "Locate the packed primary row.")
        source = rows.declare(call(9, 14, a(args, 0), v(offset)), "Read the source node ID.")
        target = rows.declare(call(9, 14, a(args, 0), op("add", v(offset), c(8))), "Read the target node ID.")
        for byte in range(18, 24):
            rows.require(op("equal", g.native_call(6, 12, a(args, 0), op("add", v(offset), c(byte))), c(0)), state)
        values = []
        for sign_offset, number_offset, intention in ((16, 24, "position"), (17, 32, "edge ID")):
            sign = rows.declare(g.native_call(6, 12, a(args, 0), op("add", v(offset), c(sign_offset))),
                                f"Read the {intention} sign.")
            rows.require(op("less", v(sign), c(2)), state)
            value = rows.declare(call(9, 14, a(args, 0), op("add", v(offset), c(number_offset))),
                                 f"Read the {intention} magnitude.")
            negative, _ = rows.branch(op("equal", v(sign), c(1)))
            negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(value)), c(1))))
            values.append(value)
        rows.edge(call(71, 1, v(source), v(values[0]), v(values[1]), a(args, 2)))
        rows.edge(call(71, 2, v(target), v(source), v(values[0]), v(values[1]), a(args, 3)))
        out_offset = rows.declare(op("multiply", v(index), c(56)), "Locate the packed pair.")
        rows.edge(g.native_call(6, 15, a(args, 2), c(0), a(args, 1), v(out_offset), c(24)))
        rows.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 1), op("add", v(out_offset), c(24)), c(32)))
        rows.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    encode_function, encode_args = g.function(
        10, ("int64",) * 4, "int64",
        "Encode packed primary edge fields into outgoing/incoming index key pairs.", encode_index_pairs,
        parameter_intentions=("Distinct 40-byte rows: little-endian 63-bit source and target IDs, "
                              "position and edge sign bytes, six zero bytes, then position and edge "
                              "magnitudes; negative magnitudes encode -value-1.",
                              "Distinct output buffer of exactly 56 bytes per input row.",
                              "Distinct 24-byte outgoing-key workspace.",
                              "Distinct 32-byte incoming-key workspace."),
        result_intention="Number of encoded pairs; discard output and workspaces on failure.",
        return_argument_intention="Number of primary edge rows encoded.")

    def sort_primary_rows(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the distinct equally sized packed-row buffers.")
        s.require(op("equal", op("equal", a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the primary rows.")
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), v(length)), state, "bounds_exception")
        s.require(op("equal", op("remainder", v(length), c(40)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(40)), "Count the primary rows.")
        check_index = s.declare(c(0), "Validate every edge ID before sorting.")
        check = s.loop(op("less", v(check_index), v(count)))
        offset = check.declare(op("multiply", v(check_index), c(40)), "Locate this primary row.")
        check.require(op("less", g.native_call(6, 12, a(args, 0), op("add", v(offset), c(17))), c(2)), state)
        check.edge(call(9, 14, a(args, 0), op("add", v(offset), c(32))))
        check.edge(g.assign(check_index, op("add", v(check_index), c(1))))
        width = s.declare(c(1), "Double sorted run width after each merge pass.")
        passes = s.loop(op("less", v(width), v(count)))
        start = passes.declare(c(0), "Locate the next adjacent pair of sorted runs.")
        runs = passes.loop(op("less", v(start), v(count)))
        middle = runs.declare(v(count), "Bound the end of the left run.")
        has_middle, _ = runs.branch(op("less", v(width), op("subtract", v(count), v(start))))
        has_middle.edge(g.assign(middle, op("add", v(start), v(width))))
        end = runs.declare(v(count), "Bound the end of the right run.")
        has_end, _ = runs.branch(op("less", v(width), op("subtract", v(count), v(middle))))
        has_end.edge(g.assign(end, op("add", v(middle), v(width))))
        left = runs.declare(v(start), "Track the next left-run row.")
        right = runs.declare(v(middle), "Track the next right-run row.")
        destination = runs.declare(v(start), "Track the next output row.")
        merge = runs.loop(op("less", v(destination), v(end)))
        selected = merge.declare(v(right), "Prefer the right row until the left is selected.")
        use_left = merge.declare(c(0), "Track which run supplied the selected row.")
        left_available, _ = merge.branch(op("less", v(left), v(middle)))
        left_available.edge(g.assign(selected, v(left)))
        left_available.edge(g.assign(use_left, c(1)))
        right_available, _ = left_available.branch(op("less", v(right), v(end)))
        edge_ids = []
        for side in (left, right):
            row_offset = right_available.declare(op("multiply", v(side), c(40)), "Locate a candidate row.")
            value = right_available.declare(call(9, 14, a(args, 0), op("add", v(row_offset), c(32))),
                                            "Read a candidate edge-ID magnitude.")
            negative, _ = right_available.branch(op("equal",
                g.native_call(6, 12, a(args, 0), op("add", v(row_offset), c(17))), c(1)))
            negative.edge(g.assign(value, op("subtract", op("subtract", c(0), v(value)), c(1))))
            edge_ids.append(value)
        right_first, _ = right_available.branch(op("less", v(edge_ids[1]), v(edge_ids[0])))
        right_first.edge(g.assign(selected, v(right)))
        right_first.edge(g.assign(use_left, c(0)))
        merge.edge(g.native_call(6, 15, a(args, 0), op("multiply", v(selected), c(40)),
                                 a(args, 1), op("multiply", v(destination), c(40)), c(40)))
        selected_left, selected_right = merge.branch(op("equal", v(use_left), c(1)))
        selected_left.edge(g.assign(left, op("add", v(left), c(1))))
        selected_right.edge(g.assign(right, op("add", v(right), c(1))))
        merge.edge(g.assign(destination, op("add", v(destination), c(1))))
        runs.edge(g.assign(start, v(end)))
        passes.edge(g.native_call(6, 15, a(args, 1), c(0), a(args, 0), c(0), v(length)))
        final_width, double_width = passes.branch(op("less", op("subtract", v(count), v(width)), v(width)))
        final_width.edge(g.assign(width, v(count)))
        double_width.edge(g.assign(width, op("add", v(width), v(width))))
        return v(count), s.position

    sort_function, sort_args = g.function(
        11, ("int64",) * 2, "int64",
        "Sort packed primary edge rows stably by signed edge ID.", sort_primary_rows,
        parameter_intentions=("Mutable packed 40-byte primary rows as accepted by operation 10.",
                              "Distinct workspace of exactly the input buffer's size."),
        result_intention="Number of rows sorted; discard both buffers on failure.",
        return_argument_intention="Number of primary rows sorted.")

    def validate_catalog_index_parity(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the exclusive view and distinct buffers before the scan.")
        s.require(op("equal", op("less", a(args, 7), c(0)), c(0)), state, "bounds_exception")
        mode = op("add", op("equal", a(args, 8), c(0)), op("equal", a(args, 8), c(1)))
        s.require(op("equal", mode, c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(9, 29)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        count = s.declare(call(68, 19, *(a(args, index) for index in
            (0, 1, 2, 3, 7, 8, 9, 10, 13, 14, 15, 16, 17, 18))),
            "Count or collect all physical edge partitions.")
        collect, counting = s.branch(op("equal", a(args, 8), c(1)))
        collect.require(op("equal", g.call(sort_function, sort_args, (a(args, 10), a(args, 11))),
                                 v(count)), state)
        collect.require(op("equal", g.call(encode_function, encode_args,
                                           (a(args, 10), a(args, 12), a(args, 19), a(args, 24))),
                                 v(count)), state)
        collect.require(op("equal", g.call(parity_function, parity_args,
            (a(args, 0), a(args, 4), a(args, 5), a(args, 6), a(args, 7), a(args, 12),
             a(args, 13), a(args, 14), *(a(args, index) for index in range(19, 29)))), v(count)), state)
        for index in (11, 12):
            counting.require(op("equal", g.native_call(6, 11, a(args, index)), c(0)), state, "bounds_exception")
        return v(count), s.position

    catalog_parity_function, catalog_parity_args = g.function(
        12, ("int64",) * 29, "int64",
        "Count primary edges or validate staged primary/index parity in one bounded operation.",
        validate_catalog_index_parity,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Caller-validated positive-edge root.", "Caller-validated negative-edge root.",
                              "Caller-validated special-edge root.", "Outgoing adjacency root.",
                              "Incoming adjacency root.", "Nonnegative maximum index children.",
                              "Nonnegative maximum scanned edges.", "Zero to count, one to validate parity.",
                              "Distinct empty count-mode buffer or 72-byte-per-edge physical workspace.",
                              "Distinct empty count-mode buffer or 40-byte-per-edge primary workspace.",
                              "Distinct empty count-mode buffer or equally sized primary sort workspace.",
                              "Distinct empty count-mode buffer or 56-byte-per-edge key-pair workspace.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                              "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch.",
                              "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.",
                              "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.",
                              "Distinct 24-byte outgoing result scratch.",
                              "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.",
                              "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.",
                              "Distinct 32-byte incoming result scratch."),
        result_intention="Number of primary edges; discard all workspaces on failure.",
        return_argument_intention="Number of counted or parity-validated edges.")

    def validate_discovered_parity(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct discovery and parity workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(4, 28)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        manifest = s.declare(g.call(discover_function, discover_args,
            (a(args, 0), *(a(args, index) for index in range(4, 8)), a(args, 1))),
            "Discover the version-three directory and index manifest.")
        s.require(op("less", c(0), v(manifest)), state)
        roots = [s.declare(call(76, 4, a(args, 4), c(table)),
                           "Find the physical edge table root.") for table in (3, 8, 9)]
        for root in roots:
            s.require(op("less", c(0), v(root)), state)
        outgoing = s.declare(call(75, 3, a(args, 5)), "Find the outgoing index root.")
        incoming = s.declare(call(75, 4, a(args, 5)), "Find the incoming index root.")
        return g.call(catalog_parity_function, catalog_parity_args,
                      (a(args, 0), *(v(root) for root in roots), v(outgoing), v(incoming),
                       a(args, 1), a(args, 2), a(args, 3),
                       *(a(args, index) for index in range(8, 28)))), s.position

    discovered_parity_function, discovered_parity_args = g.function(
        13, ("int64",) * 28, "int64",
        "Discover a version-three catalog and validate its primary/index parity.",
        validate_discovered_parity,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges.",
                              "Zero to count, one to validate parity.",
                              "Distinct 4096-byte version-three directory scratch.",
                              "Distinct 4096-byte manifest scratch.",
                              "Distinct 4096-byte outgoing routing scratch.",
                              "Distinct 4096-byte incoming routing scratch.",
                              "Distinct empty count-mode buffer or 72-byte-per-edge physical workspace.",
                              "Distinct empty count-mode buffer or 40-byte-per-edge primary workspace.",
                              "Distinct empty count-mode buffer or equally sized primary sort workspace.",
                              "Distinct empty count-mode buffer or 56-byte-per-edge key-pair workspace.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                              "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch.",
                              "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.",
                              "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.",
                              "Distinct 24-byte outgoing result scratch.",
                              "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.",
                              "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.",
                              "Distinct 32-byte incoming result scratch."),
        result_intention="Number of counted or parity-validated edges; discard workspaces on failure.",
        return_argument_intention="Number of primary edges.")

    def project_legacy_directory(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the private write set and distinct page workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (1, 2):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(4096)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(76, 2, a(args, 1)), "Validate the version-three directory and count roots.")
        s.edge(call(70, 1, a(args, 2), call(76, 8, a(args, 1))))
        index = s.declare(c(0), "Copy each catalog table root to the private projection.")
        rows = s.loop(op("less", v(index), v(count)))
        rows.edge(call(70, 3, a(args, 2), call(76, 5, a(args, 1), v(index)),
                       call(76, 6, a(args, 1), v(index))))
        rows.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(call(18, 5, a(args, 0), c(1), a(args, 2)))
        return v(count), s.position

    projection_function, projection_arguments = g.function(
        14, ("int64",) * 3, "int64",
        "Project a version-three root directory to version two on a private write set.",
        project_legacy_directory,
        parameter_intentions=("Private active write set bound to a stable exclusively locked cache.",
                              "Distinct 4096-byte version-three directory scratch.",
                              "Distinct 4096-byte version-two projection scratch."),
        result_intention="Number of projected table roots; discard the private set on failure.",
        return_argument_intention="Number of copied table roots.")

    def sorted_directory_roots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the directory version and distinct buffers.")
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        versions = op("add", op("equal", a(args, 0), c(2)), op("equal", a(args, 0), c(3)))
        s.require(op("equal", versions, c(1)), state, "bounds_exception")
        count = s.declare(c(0), "Validate the selected directory and count roots.")
        legacy, indexed = s.branch(op("equal", a(args, 0), c(2)))
        legacy.edge(g.assign(count, call(70, 2, a(args, 1))))
        indexed.edge(g.assign(count, call(76, 2, a(args, 1))))
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the packed root output.")
        s.require(op("equal", op("remainder", v(length), c(8)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("divide", v(length), c(8)), v(count)), state, "bounds_exception")
        index = s.declare(c(0), "Insert each table root into packed page-ID order.")
        roots = s.loop(op("less", v(index), v(count)))
        root = roots.declare(c(0), "Read this directory root.")
        legacy, indexed = roots.branch(op("equal", a(args, 0), c(2)))
        legacy.edge(g.assign(root, call(70, 6, a(args, 1), v(index))))
        indexed.edge(g.assign(root, call(76, 6, a(args, 1), v(index))))
        cursor = roots.declare(v(index), "Find the insertion position.")
        shifting = roots.declare(c(1), "Continue until the preceding root is not larger.")
        shift = roots.loop(op("multiply", op("less", c(0), v(cursor)), v(shifting)))
        previous = shift.declare(call(9, 14, a(args, 2),
                                     op("multiply", op("subtract", v(cursor), c(1)), c(8))),
                                 "Read the preceding sorted root.")
        larger, done = shift.branch(op("less", v(root), v(previous)))
        larger.edge(call(9, 15, a(args, 2), op("multiply", v(cursor), c(8)), v(previous)))
        larger.edge(g.assign(cursor, op("subtract", v(cursor), c(1))))
        done.edge(g.assign(shifting, c(0)))
        roots.edge(call(9, 15, a(args, 2), op("multiply", v(cursor), c(8)), v(root)))
        roots.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    sorted_roots_function, sorted_roots_arguments = g.function(
        15, ("int64",) * 3, "int64",
        "Collect and sort root page IDs from a version-two or version-three directory.",
        sorted_directory_roots,
        parameter_intentions=("Directory format version, two or three.",
                              "Distinct live 4096-byte directory buffer, unchanged.",
                              "Distinct output buffer of exactly eight bytes per table root."),
        result_intention="Number of sorted roots; discard output on failure.",
        return_argument_intention="Number of sorted table roots.")

    def discover_index_reservations(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct discovery workspaces.")
        s.require(op("equal", op("less", a(args, 2), c(0)), c(0)), state, "bounds_exception")
        mode = op("add", op("equal", a(args, 3), c(0)), op("equal", a(args, 3), c(1)))
        s.require(op("equal", mode, c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(4, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        manifest = s.declare(g.call(discover_function, discover_args,
            (a(args, 0), *(a(args, index) for index in range(5, 9)), a(args, 1))),
            "Discover the version-three directory and optional index manifest.")
        total = s.declare(c(0), "Count manifest, index roots and their children.")
        present, _ = s.branch(op("less", c(0), v(manifest)))
        outgoing = present.declare(call(75, 3, a(args, 6)), "Read the outgoing index root.")
        incoming = present.declare(call(75, 4, a(args, 6)), "Read the incoming index root.")
        for root, page, keys in ((outgoing, 7, (10, 11, 12)), (incoming, 8, (13, 14, 15))):
            present.edge(g.call(tree_function, tree_args,
                                (a(args, 0), v(root), a(args, page), a(args, 9),
                                 *(a(args, index) for index in keys), a(args, 1))))
        out_count = present.declare(call(73, 2, a(args, 7)), "Count outgoing index leaves.")
        in_count = present.declare(call(73, 2, a(args, 8)), "Count incoming index leaves.")
        present.edge(g.assign(total, op("add", c(3), op("add", v(out_count), v(in_count)))))
        present.require(op("equal", op("less", a(args, 2), v(total)), c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure the packed reservation output.")
        counting, collecting = s.branch(op("equal", a(args, 3), c(0)))
        counting.require(op("equal", v(length), c(0)), state, "bounds_exception")
        collecting.require(op("equal", v(length), op("multiply", v(total), c(8))), state, "bounds_exception")
        write, _ = collecting.branch(op("less", c(0), v(manifest)))
        write.edge(call(9, 15, a(args, 4), c(0), v(manifest)))
        write.edge(call(9, 15, a(args, 4), c(8), call(75, 3, a(args, 6))))
        out_count = write.declare(call(73, 2, a(args, 7)), "Count outgoing leaf IDs.")
        index = write.declare(c(0), "Copy outgoing leaf IDs.")
        loop = write.loop(op("less", v(index), v(out_count)))
        loop.edge(call(9, 15, a(args, 4), op("multiply", op("add", c(2), v(index)), c(8)),
                       call(73, 7, a(args, 7), v(index))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        in_start = write.declare(op("add", c(2), v(out_count)), "Locate the incoming root entry.")
        write.edge(call(9, 15, a(args, 4), op("multiply", v(in_start), c(8)), call(75, 4, a(args, 6))))
        in_count = write.declare(call(73, 2, a(args, 8)), "Count incoming leaf IDs.")
        write.edge(g.assign(index, c(0)))
        loop = write.loop(op("less", v(index), v(in_count)))
        loop.edge(call(9, 15, a(args, 4), op("multiply", op("add", op("add", v(in_start), c(1)), v(index)), c(8)),
                       call(73, 7, a(args, 8), v(index))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        return v(total), s.position

    index_reservations_function, index_reservations_arguments = g.function(
        16, ("int64",) * 16, "int64",
        "Discover and collect the manifest and owned adjacency tree page IDs.",
        discover_index_reservations,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Nonnegative maximum index children.", "Nonnegative maximum reserved pages.",
                              "Zero to count, one to collect.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-page output.",
                              "Distinct 4096-byte version-three directory scratch.",
                              "Distinct 4096-byte manifest scratch.",
                              "Distinct 4096-byte outgoing routing scratch.",
                              "Distinct 4096-byte incoming routing scratch.",
                              "Distinct 4096-byte leaf scratch.",
                              "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.",
                              "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.",
                              "Distinct 32-byte incoming maximum scratch."),
        result_intention="Number of discovered page IDs, zero when no manifest; discard output on failure.",
        return_argument_intention="Number of discovered index reservation IDs.")

    def collect_directory_chain(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct byte workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(5, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (2, 3):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        s.require(op("less", c(1), a(args, 1)), state, "bounds_exception")
        mode = op("add", op("equal", a(args, 4), c(0)), op("equal", a(args, 4), c(1)))
        s.require(op("equal", mode, c(1)), state, "bounds_exception")
        pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        s.require(op("equal", g.native_call(6, 11, a(args, 5)), c(16)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 8)), c(4096)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 9)), v(pages)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 10)), c(32)), state, "bounds_exception")
        counting, _ = s.branch(op("equal", a(args, 4), c(0)))
        for index in (6, 7):
            counting.require(op("equal", g.native_call(6, 11, a(args, index)), c(0)),
                             state, "bounds_exception")
        counting.require(op("equal", call(7, 2, a(args, 11)), c(0)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 9), c(0), v(pages), c(0)))
        current = s.declare(a(args, 1), "Follow the directory chain in source order.")
        total_pages = s.declare(c(0), "Count visited directory pages.")
        total_ranges = s.declare(c(0), "Count all descriptor records.")
        loop = s.loop(op("less", c(0), v(current)))
        loop.require(op("less", v(current), v(pages)), state, "bounds_exception")
        loop.require(op("less", v(total_pages), a(args, 2)), state, "bounds_exception")
        loop.require(op("equal", g.native_call(6, 12, a(args, 9), v(current)), c(0)),
                     state, "binary_format_exception")
        loop.edge(g.native_call(6, 13, a(args, 9), v(current), c(1)))
        loop.edge(call(18, 4, a(args, 0), v(current), a(args, 8)))
        count = loop.declare(call(69, 3, a(args, 8)), "Validate the page envelope and count descriptors.")
        loop.require(op("equal", op("less", op("subtract", a(args, 3), v(total_ranges)), v(count)), c(0)),
                     state, "bounds_exception")
        collecting, _ = loop.branch(op("equal", a(args, 4), c(1)))
        collecting.edge(call(9, 15, a(args, 6), op("multiply", v(total_pages), c(8)), v(current)))
        collecting.edge(g.native_call(6, 15, a(args, 8), c(32), a(args, 7),
                                     op("multiply", v(total_ranges), c(32)), op("multiply", v(count), c(32))))
        loop.edge(g.assign(total_pages, op("add", v(total_pages), c(1))))
        loop.edge(g.assign(total_ranges, op("add", v(total_ranges), v(count))))
        loop.edge(g.assign(current, call(9, 14, a(args, 8), c(16))))
        collecting, _ = s.branch(op("equal", a(args, 4), c(1)))
        collecting.require(op("equal", g.native_call(6, 11, a(args, 6)), op("multiply", v(total_pages), c(8))),
                           state, "bounds_exception")
        collecting.require(op("equal", g.native_call(6, 11, a(args, 7)), op("multiply", v(total_ranges), c(32))),
                           state, "bounds_exception")
        collecting.edge(call(61, 1, a(args, 7), a(args, 10), a(args, 11)))
        s.edge(call(9, 15, a(args, 5), c(0), v(total_pages)))
        s.edge(call(9, 15, a(args, 5), c(8), v(total_ranges)))
        return v(total_pages), s.position

    directory_chain_function, directory_chain_arguments = g.function(
        17, ("int64",) * 12, "int64",
        "Count page envelopes or collect and validate a bounded staged bitmap-directory chain.",
        collect_directory_chain,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "First directory page ID, at least two.",
                              "Positive maximum number of directory pages.",
                              "Positive maximum number of range descriptors.",
                              "Zero to count envelopes, one to collect and validate.",
                              "Distinct 16-byte output receiving page and descriptor counts.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-page output.",
                              "Distinct empty count-mode buffer or exact 32-byte-per-descriptor output.",
                              "Distinct 4096-byte page scratch.",
                              "Distinct one-byte-per-file-page cycle marker scratch.",
                              "Distinct 32-byte descriptor scratch.",
                              "Distinct numeric vector, empty for count or one slot per descriptor for collection."),
        result_intention="Directory page count; discard all outputs and scratch on failure.",
        return_argument_intention="Number of visited directory pages.")

    def unpack_reservations(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the complete packed list before changing the numeric vector.")
        s.require(op("less", c(1), a(args, 2)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the packed little-endian page IDs.")
        s.require(op("equal", op("remainder", v(length), c(8)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(8)), "Count complete page IDs.")
        s.require(op("equal", call(7, 2, a(args, 1)), v(count)), state, "bounds_exception")
        index = s.declare(c(0), "Validate every page ID before transferring any.")
        loop = s.loop(op("less", v(index), v(count)))
        page = loop.declare(call(9, 14, a(args, 0), op("multiply", v(index), c(8))),
                            "Read a packed page ID.")
        loop.require(op("less", c(1), v(page)), state, "bounds_exception")
        loop.require(op("less", v(page), a(args, 2)), state, "bounds_exception")
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(g.assign(index, c(0)))
        loop = s.loop(op("less", v(index), v(count)))
        loop.edge(call(7, 4, a(args, 1), v(index),
                       call(9, 14, a(args, 0), op("multiply", v(index), c(8)))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    reservation_function, reservation_arguments = g.function(
        18, ("int64",) * 3, "int64",
        "Validate and transfer packed ordinary page reservations to a numeric vector.",
        unpack_reservations,
        parameter_intentions=("Stable byte buffer of packed little-endian eight-byte page IDs.",
                              "Numeric output vector with exactly one slot per packed ID.",
                              "Fixed file page count; every ID must be at least two and below this bound."),
        result_intention="Number of copied page IDs; discard the vector after unexpected write failure.",
        return_argument_intention="Number of validated and copied page IDs.")

    def collect_catalog_index_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct buffers.")
        s.require(op("equal", op("less", a(args, 4), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 5), c(0)),
                                op("equal", a(args, 5), c(1))), c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(6, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        count = s.declare(call(68, 19, *(a(args, index) for index in
            (0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 13, 14, 15))), "Scan the signed edge trees.")
        collecting, counting = s.branch(op("equal", a(args, 5), c(1)))
        collecting.require(op("equal", g.call(sort_function, sort_args, (a(args, 7), a(args, 8))),
                                    v(count)), state)
        collecting.require(op("equal", g.call(encode_function, encode_args,
                                              (a(args, 7), a(args, 9), a(args, 16), a(args, 17))),
                                    v(count)), state)
        for index in (8, 9):
            counting.require(op("equal", g.native_call(6, 11, a(args, index)), c(0)),
                             state, "bounds_exception")
        return v(count), s.position

    g.function(
        19, ("int64",) * 18, "int64",
        "Count or collect staged primary edges as ordered adjacency key pairs.",
        collect_catalog_index_pairs,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Caller-validated positive-edge root.", "Caller-validated negative-edge root.",
                              "Caller-validated special-edge root.", "Nonnegative maximum scanned edges.",
                              "Zero to count, one to collect.",
                              "Distinct empty count-mode buffer or exact 72-byte-per-edge physical workspace.",
                              "Distinct empty count-mode buffer or exact 40-byte-per-edge primary workspace.",
                              "Distinct empty count-mode buffer or equally sized primary sort workspace.",
                              "Distinct empty count-mode buffer or exact 56-byte-per-edge key-pair output.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct 4096-byte overflow scratch.", "Distinct 32-byte envelope scratch.",
                              "Distinct 88-byte envelope scratch.", "Distinct 56-byte edge-record scratch.",
                              "Distinct 24-byte outgoing-key workspace.", "Distinct 32-byte incoming-key workspace."),
        result_intention=("Number of scanned edges. Pairs are ordered by signed edge ID; caller validates "
                          "catalog ownership and graph semantics and discards outputs on failure."),
        return_argument_intention="Number of physical edges scanned.")

    def diff_catalog_index_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the bounded pair streams and distinct output buffers.")
        s.require(op("equal", op("less", a(args, 2), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 3), c(0)),
                                op("equal", a(args, 3), c(1))), c(1)), state, "bounds_exception")
        handles = tuple(a(args, index) for index in (0, 1, 4, 5, 6, 7, 8))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 4)), c(32)), state, "bounds_exception")
        counts = []
        for source in (0, 1):
            length = s.declare(g.native_call(6, 11, a(args, source)), "Measure an encoded pair stream.")
            s.require(op("equal", op("remainder", v(length), c(56)), c(0)), state, "bounds_exception")
            count = s.declare(op("divide", v(length), c(56)), "Count the encoded pairs.")
            s.require(op("equal", op("less", a(args, 2), v(count)), c(0)), state, "bounds_exception")
            counts.append(count)
            cursor = s.declare(c(0), "Validate pair consistency and strict edge-ID order.")
            loop = s.loop(op("less", v(cursor), v(count)))
            offset = loop.declare(op("multiply", v(cursor), c(56)), "Locate this pair.")
            for byte in range(24):
                loop.require(op("equal", g.native_call(6, 12, a(args, source), op("add", v(offset), c(byte))),
                                g.native_call(6, 12, a(args, source), op("add", v(offset), c(32 + byte)))), state)
            previous, _ = loop.branch(op("less", c(0), v(cursor)))
            order = previous.declare(c(0), "Compare adjacent biased signed edge IDs.")
            for byte in range(8):
                undecided, _ = previous.branch(op("equal", v(order), c(0)))
                left = undecided.declare(g.native_call(6, 12, a(args, source),
                                          op("add", v(offset), c(byte - 40))), "Read the previous ID byte.")
                right = undecided.declare(g.native_call(6, 12, a(args, source),
                                           op("add", v(offset), c(16 + byte))), "Read the current ID byte.")
                less, other = undecided.branch(op("less", v(left), v(right)))
                less.edge(g.assign(order, c(-1)))
                greater, _ = other.branch(op("less", v(right), v(left)))
                greater.edge(g.assign(order, c(1)))
            previous.require(op("equal", v(order), c(-1)), state)
            loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        totals = [s.declare(c(0), "Count one index-key change stream.") for _ in range(4)]

        def merge(steps, write):
            old = steps.declare(c(0), "Track the next old edge.")
            new = steps.declare(c(0), "Track the next new edge.")
            active = op("add", op("less", v(old), v(counts[0])), op("less", v(new), v(counts[1])))
            loop = steps.loop(op("less", c(0), active))
            order = loop.declare(c(0), "Compare current signed edge IDs.")
            old_available, no_old = loop.branch(op("less", v(old), v(counts[0])))
            no_old.edge(g.assign(order, c(1)))
            new_available, no_new = old_available.branch(op("less", v(new), v(counts[1])))
            no_new.edge(g.assign(order, c(-1)))
            for byte in range(8):
                undecided, _ = new_available.branch(op("equal", v(order), c(0)))
                left = undecided.declare(g.native_call(6, 12, a(args, 0),
                    op("add", op("multiply", v(old), c(56)), c(16 + byte))), "Read the old edge ID byte.")
                right = undecided.declare(g.native_call(6, 12, a(args, 1),
                    op("add", op("multiply", v(new), c(56)), c(16 + byte))), "Read the new edge ID byte.")
                less, other = undecided.branch(op("less", v(left), v(right)))
                less.edge(g.assign(order, c(-1)))
                greater, _ = other.branch(op("less", v(right), v(left)))
                greater.edge(g.assign(order, c(1)))
            old_only, not_old = loop.branch(op("equal", v(order), c(-1)))
            new_only, both = not_old.branch(op("equal", v(order), c(1)))

            def emit(target, stream, source, cursor, start, length):
                if write:
                    target.edge(g.native_call(6, 15, a(args, source),
                                              op("add", op("multiply", v(cursor), c(56)), c(start)),
                                              a(args, 5 + stream), op("multiply", v(totals[stream]), c(length)),
                                              c(length)))
                target.edge(g.assign(totals[stream], op("add", v(totals[stream]), c(1))))

            for target, source, cursor, streams in ((old_only, 0, old, (0, 2)), (new_only, 1, new, (1, 3))):
                for stream in streams:
                    emit(target, stream, source, cursor, 0 if stream < 2 else 24, 24 if stream < 2 else 32)
            old_only.edge(g.assign(old, op("add", v(old), c(1))))
            new_only.edge(g.assign(new, op("add", v(new), c(1))))
            for start, length, deleted, inserted in ((0, 24, 0, 1), (24, 32, 2, 3)):
                different = both.declare(c(0), "Detect a changed adjacency key for this edge.")
                for byte in range(length):
                    left = g.native_call(6, 12, a(args, 0),
                                         op("add", op("multiply", v(old), c(56)), c(start + byte)))
                    right = g.native_call(6, 12, a(args, 1),
                                          op("add", op("multiply", v(new), c(56)), c(start + byte)))
                    changed, _ = both.branch(op("equal", op("equal", left, right), c(0)))
                    changed.edge(g.assign(different, c(1)))
                changed, _ = both.branch(op("equal", v(different), c(1)))
                emit(changed, deleted, 0, old, start, length)
                emit(changed, inserted, 1, new, start, length)
            both.edge(g.assign(old, op("add", v(old), c(1))))
            both.edge(g.assign(new, op("add", v(new), c(1))))

        merge(s, False)
        for index, length in enumerate((24, 24, 32, 32)):
            expected = s.declare(c(0), "Require empty count outputs or exact collection capacity.")
            collecting, _ = s.branch(op("equal", a(args, 3), c(1)))
            collecting.edge(g.assign(expected, op("multiply", v(totals[index]), c(length))))
            s.require(op("equal", g.native_call(6, 11, a(args, 5 + index)), v(expected)), state,
                      "bounds_exception")
            s.edge(call(9, 15, a(args, 4), c(index * 8), v(totals[index])))
        collecting, _ = s.branch(op("equal", a(args, 3), c(1)))
        for total in totals:
            collecting.edge(g.assign(total, c(0)))
        merge(collecting, True)
        return c(0), s.position

    diff_pairs_function, diff_pairs_args = g.function(
        20, ("int64",) * 9, "int64", "Compare ordered primary-edge pairs and collect adjacency key changes.",
        diff_catalog_index_pairs,
        parameter_intentions=("Distinct old 56-byte key pairs, strictly ordered by signed edge ID.",
                              "Distinct new 56-byte key pairs, strictly ordered by signed edge ID.",
                              "Nonnegative maximum pair count for each input.",
                              "Zero to count changes, one to collect.",
                              "Distinct 32-byte output receiving four little-endian change counts.",
                              "Distinct empty count-mode buffer or exact 24-byte-per-key outgoing deletions.",
                              "Distinct empty count-mode buffer or exact 24-byte-per-key outgoing insertions.",
                              "Distinct empty count-mode buffer or exact 32-byte-per-key incoming deletions.",
                              "Distinct empty count-mode buffer or exact 32-byte-per-key incoming insertions."),
        result_intention=("Zero after counting or collecting changes in edge-ID order. Caller ensures key validity "
                          "and discards all output on failure; no index edits or publication are performed."),
        return_argument_intention="Zero after successful comparison.")

    def sort_adjacency_keys(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the bounded fixed-width keys and separate workspace.")
        s.require(op("equal", op("equal", a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 2), c(24)),
                                op("equal", a(args, 2), c(32))), c(1)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 3), c(0)), c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the packed keys.")
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), v(length)), state, "bounds_exception")
        s.require(op("equal", op("remainder", v(length), a(args, 2)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), a(args, 2)), "Count the packed keys.")
        s.require(op("equal", op("less", a(args, 3), v(count)), c(0)), state, "bounds_exception")
        width = s.declare(c(1), "Double sorted run width after each merge pass.")
        passes = s.loop(op("less", v(width), v(count)))
        start = passes.declare(c(0), "Locate the next adjacent sorted runs.")
        runs = passes.loop(op("less", v(start), v(count)))
        middle = runs.declare(v(count), "Bound the end of the left run.")
        has_middle, _ = runs.branch(op("less", v(width), op("subtract", v(count), v(start))))
        has_middle.edge(g.assign(middle, op("add", v(start), v(width))))
        end = runs.declare(v(count), "Bound the end of the right run.")
        has_end, _ = runs.branch(op("less", v(width), op("subtract", v(count), v(middle))))
        has_end.edge(g.assign(end, op("add", v(middle), v(width))))
        left = runs.declare(v(start), "Track the next left key.")
        right = runs.declare(v(middle), "Track the next right key.")
        destination = runs.declare(v(start), "Track the next output key.")
        merge = runs.loop(op("less", v(destination), v(end)))
        selected = merge.declare(v(right), "Prefer the right key unless the left sorts first.")
        use_left = merge.declare(c(0), "Track the selected run.")
        left_available, _ = merge.branch(op("less", v(left), v(middle)))
        left_available.edge(g.assign(selected, v(left)))
        left_available.edge(g.assign(use_left, c(1)))
        right_available, _ = left_available.branch(op("less", v(right), v(end)))
        cursor = right_available.declare(c(0), "Compare key bytes in unsigned order.")
        order = right_available.declare(c(0), "Track the first differing byte.")
        condition = op("multiply", op("less", v(cursor), a(args, 2)), op("equal", v(order), c(0)))
        compare = right_available.loop(condition)
        lbyte = compare.declare(g.native_call(6, 12, a(args, 0),
                                op("add", op("multiply", v(left), a(args, 2)), v(cursor))),
                                "Read a left key byte.")
        rbyte = compare.declare(g.native_call(6, 12, a(args, 0),
                                op("add", op("multiply", v(right), a(args, 2)), v(cursor))),
                                "Read a right key byte.")
        less, other = compare.branch(op("less", v(lbyte), v(rbyte)))
        less.edge(g.assign(order, c(-1)))
        greater, _ = other.branch(op("less", v(rbyte), v(lbyte)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        right_first, _ = right_available.branch(op("equal", v(order), c(1)))
        right_first.edge(g.assign(selected, v(right)))
        right_first.edge(g.assign(use_left, c(0)))
        merge.edge(g.native_call(6, 15, a(args, 0), op("multiply", v(selected), a(args, 2)),
                                 a(args, 1), op("multiply", v(destination), a(args, 2)), a(args, 2)))
        selected_left, selected_right = merge.branch(op("equal", v(use_left), c(1)))
        selected_left.edge(g.assign(left, op("add", v(left), c(1))))
        selected_right.edge(g.assign(right, op("add", v(right), c(1))))
        merge.edge(g.assign(destination, op("add", v(destination), c(1))))
        runs.edge(g.assign(start, v(end)))
        passes.edge(g.native_call(6, 15, a(args, 1), c(0), a(args, 0), c(0), v(length)))
        final_width, double_width = passes.branch(op("less", op("subtract", v(count), v(width)), v(width)))
        final_width.edge(g.assign(width, v(count)))
        double_width.edge(g.assign(width, op("add", v(width), v(width))))
        return v(count), s.position

    sort_keys_function, sort_keys_args = g.function(
        21, ("int64",) * 4, "int64", "Sort fixed-width adjacency keys in unsigned lexicographic order.",
        sort_adjacency_keys,
        parameter_intentions=("Mutable packed 24-byte or 32-byte keys.",
                              "Distinct workspace of exactly the input buffer size.",
                              "Key width, exactly 24 or 32 bytes.", "Nonnegative maximum key count."),
        result_intention=("Number of keys sorted; caller validates key semantics and discards both buffers on "
                          "failure. Duplicate keys remain in stable order."),
        return_argument_intention="Number of sorted keys.")

    def batch_existing_leaf_edits(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the private write set, streams and workspaces.")
        for index in (4, 5, 6):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 7), c(24)),
                                op("equal", a(args, 7), c(32))), c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 3, *range(8, 18))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index, length in ((8, 4096), (9, 4096), (14, 16), (15, 8192), (16, 8), (17, 4096)):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(length)), state, "bounds_exception")
        for index in (10, 11, 12, 13):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), a(args, 7)),
                      state, "bounds_exception")
        counts = []
        for index in (2, 3):
            length = s.declare(g.native_call(6, 11, a(args, index)), "Measure a packed key stream.")
            s.require(op("equal", op("remainder", v(length), a(args, 7)), c(0)), state, "bounds_exception")
            counts.append(s.declare(op("divide", v(length), a(args, 7)), "Count the packed keys."))
        s.require(op("equal", op("less", a(args, 4), v(counts[0])), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", op("subtract", a(args, 4), v(counts[0])), v(counts[1])),
                     c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 6), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in (0, 1, 8, 9, 10, 11, 12, 5))))
        for stream, mode in ((2, 0), (3, 1)):
            offset = s.declare(c(0), "Visit this key stream in caller order.")
            loop = s.loop(op("less", v(offset), v(counts[stream - 2])))
            loop.edge(g.native_call(6, 15, a(args, stream), op("multiply", v(offset), a(args, 7)),
                                    a(args, 13), c(0), a(args, 7)))
            edited = loop.declare(g.call(edit_existing_function, edit_existing_args,
                (a(args, 0), a(args, 1), *(a(args, index) for index in (8, 9, 10, 11, 12)),
                 a(args, 5), a(args, 13), a(args, 14), a(args, 15), c(mode), a(args, 6),
                 a(args, 16), a(args, 17))), "Stage one edit in an existing nonempty leaf.")
            loop.require(op("equal", v(edited), c(1)), state)
            loop.edge(g.assign(offset, op("add", v(offset), c(1))))
        return op("add", v(counts[0]), v(counts[1])), s.position

    batch_existing_function, batch_existing_args = g.function(
        22, ("int64",) * 18, "int64", "Stage ordered existing-leaf adjacency deletions and insertions.",
        batch_existing_leaf_edits,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root page ID.",
                              "Distinct packed keys to delete, in caller order.",
                              "Distinct packed keys to insert, in caller order.",
                              "Nonnegative shared key-operation limit.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged pages.", "Key width, exactly 24 or 32 bytes.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct key-sized separator scratch.", "Distinct key-sized minimum scratch.",
                              "Distinct key-sized maximum scratch.", "Distinct key-sized query scratch.",
                              "Distinct 16-byte batch index scratch.", "Distinct 8192-byte batch image scratch.",
                              "Distinct 8-byte single index scratch.", "Distinct 4096-byte single image scratch."),
        result_intention=("Number of edits. Only existing nonempty leaves are supported: no splitting, page "
                          "allocation or final-key removal. Caller validates ownership, graph and index parity "
                          "and discards the private write set and outputs after failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    def sorted_catalog_index_differences(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the distinct pair, output and sort buffers.")
        handles = tuple(a(args, index) for index in (0, 1, *range(4, 13)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for output, scratch in zip(range(5, 9), range(9, 13)):
            s.require(op("equal", g.native_call(6, 11, a(args, output)),
                         g.native_call(6, 11, a(args, scratch))), state, "bounds_exception")
        s.edge(g.call(diff_pairs_function, diff_pairs_args, tuple(a(args, index) for index in range(9))))
        for output, scratch, length in zip(range(5, 9), range(9, 13), (24, 24, 32, 32)):
            count = s.declare(call(9, 14, a(args, 4), c((output - 5) * 8)), "Read the key count.")
            if_collect, _ = s.branch(op("equal", a(args, 3), c(1)))
            if_collect.require(op("equal", g.call(sort_keys_function, sort_keys_args,
                                                  (a(args, output), a(args, scratch), c(length), a(args, 2))),
                                        v(count)), state)
        return c(0), s.position

    g.function(
        23, ("int64",) * 13, "int64", "Count or collect sorted adjacency key changes from edge pairs.",
        sorted_catalog_index_differences,
        parameter_intentions=("Distinct old 56-byte key pairs ordered by signed edge ID.",
                              "Distinct new 56-byte key pairs ordered by signed edge ID.",
                              "Nonnegative maximum pair count for each input.",
                              "Zero to count changes, one to collect and sort.",
                              "Distinct 32-byte output receiving four little-endian change counts.",
                              "Distinct empty count-mode buffer or exact outgoing deletion output.",
                              "Distinct empty count-mode buffer or exact outgoing insertion output.",
                              "Distinct empty count-mode buffer or exact incoming deletion output.",
                              "Distinct empty count-mode buffer or exact incoming insertion output.",
                              "Distinct workspace equal in size to the outgoing deletion output.",
                              "Distinct workspace equal in size to the outgoing insertion output.",
                              "Distinct workspace equal in size to the incoming deletion output.",
                              "Distinct workspace equal in size to the incoming insertion output."),
        result_intention=("Zero after counting or collecting changes in unsigned key order. Caller ensures key "
                          "validity and discards outputs and scratch on failure; no index edits or publication."),
        return_argument_intention="Zero after successful comparison and sorting.")

    def batch_both_adjacency_indexes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared limits, roots and distinct workspaces.")
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        for index in (7, 8, 9):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (*range(3, 7), *range(10, 24))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        remaining = s.declare(a(args, 7), "Share one operation limit across both indexes.")
        total = s.declare(c(0), "Count all staged key edits.")
        for root, delete, insert, width, scratch in (
                (1, 3, 4, 24, (12, 13, 14, 15)),
                (2, 5, 6, 32, (16, 17, 18, 19))):
            count = s.declare(g.call(batch_existing_function, batch_existing_args,
                (a(args, 0), a(args, root), a(args, delete), a(args, insert), v(remaining),
                 a(args, 8), a(args, 9), c(width), a(args, 10), a(args, 11),
                 *(a(args, index) for index in scratch), *(a(args, index) for index in range(20, 24)))),
                "Stage one bounded index batch.")
            s.require(op("equal", op("less", v(remaining), v(count)), c(0)), state)
            s.edge(g.assign(remaining, op("subtract", v(remaining), v(count))))
            s.edge(g.assign(total, op("add", v(total), v(count))))
        return v(total), s.position

    g.function(
        24, ("int64",) * 24, "int64", "Stage existing-leaf edits in both adjacency indexes.",
        batch_both_adjacency_indexes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned outgoing adjacency root.", "Distinct already-owned incoming root.",
                              "Distinct packed outgoing deletions.", "Distinct packed outgoing insertions.",
                              "Distinct packed incoming deletions.", "Distinct packed incoming insertions.",
                              "Nonnegative shared key-operation limit.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.", "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.", "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.", "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch."),
        result_intention=("Total key edits across outgoing then incoming indexes. Only existing nonempty leaves "
                          "are supported; no splitting, page allocation or last-key removal. Caller validates "
                          "ownership and graph/index parity and discards private set on failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    for library, operation, count in ((18, 6, 2), (64, 3, 10)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def stage_last_key_removal(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct byte buffers.")
        for index in (3, 4):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 5, 6, *range(8, 19))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in (0, 1, 9, 10, 11, 12, 13, 3))))
        child = s.declare(call(73, 3, a(args, 9), a(args, 2)), "Route the requested key to its owned leaf.")
        s.require(op("less", c(1), v(child)), state)
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 10)))
        s.require(op("equal", g.call(remove_last_function, remove_last_args,
                                    (a(args, 9), a(args, 10), a(args, 2), a(args, 14), v(child))),
                             c(1)), state)
        s.edge(call(18, 5, a(args, 0), a(args, 1), a(args, 9)))
        s.edge(call(18, 6, a(args, 0), v(child)))
        s.edge(call(64, 3, a(args, 0), a(args, 5), a(args, 6), a(args, 7), a(args, 8), v(child),
                    a(args, 15), a(args, 16), a(args, 17), a(args, 18)))
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        return v(child), s.position

    stage_last_key_function, stage_last_key_args = g.function(
        25, ("int64",) * 19, "int64", "Stage last-key adjacency leaf removal and release.",
        stage_last_key_removal,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root page ID.", "Distinct canonical key to remove.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged pages.",
                              "Distinct validated bitmap descriptor sequence.", "Distinct 32-byte descriptor scratch.",
                              "Distinct descriptor-ID numeric vector.", "Distinct 4096-byte verification scratch.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct key-sized separator scratch.", "Distinct key-sized minimum scratch.",
                              "Distinct key-sized maximum scratch.", "Distinct key-sized removal scratch.",
                              "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                              "Distinct 8-byte release index scratch.", "Distinct 4096-byte release image scratch."),
        result_intention=("Released leaf page ID. Caller validates ownership, complete reservations and graph/index "
                          "parity, and discards the private write set on failure. No publication."),
        return_argument_intention="Released adjacency leaf page ID.")

    def batch_with_retirement(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the private write set, streams and shared workspaces.")
        for index in (4, 5, 6):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 7), c(24)),
                                op("equal", a(args, 7), c(32))), c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (2, 3, *range(8, 20), *range(21, 27))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index, length in ((8, 4096), (9, 4096), (14, 16), (15, 8192), (16, 8), (17, 4096),
                              (19, 32), (21, 4096), (23, 4096), (24, 4096), (25, 8), (26, 4096)):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(length)), state, "bounds_exception")
        for index in (10, 11, 12, 13, 22):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), a(args, 7)),
                      state, "bounds_exception")
        counts = []
        for index in (2, 3):
            length = s.declare(g.native_call(6, 11, a(args, index)), "Measure a packed key stream.")
            s.require(op("equal", op("remainder", v(length), a(args, 7)), c(0)), state, "bounds_exception")
            counts.append(s.declare(op("divide", v(length), a(args, 7)), "Count the packed keys."))
        s.require(op("equal", op("less", a(args, 4), v(counts[0])), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", op("subtract", a(args, 4), v(counts[0])), v(counts[1])),
                     c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 6), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args, tuple(a(args, index) for index in (0, 1, 8, 9, 10, 11, 12, 5))))
        for stream, mode in ((2, 0), (3, 1)):
            offset = s.declare(c(0), "Visit this key stream in caller order.")
            loop = s.loop(op("less", v(offset), v(counts[stream - 2])))
            loop.edge(g.native_call(6, 15, a(args, stream), op("multiply", v(offset), a(args, 7)),
                                    a(args, 13), c(0), a(args, 7)))
            if mode == 0:
                loop.edge(g.call(tree_function, tree_args,
                                 tuple(a(args, index) for index in (0, 1, 8, 9, 10, 11, 12, 5))))
                child = loop.declare(call(73, 3, a(args, 8), a(args, 13)), "Route the deletion to a leaf.")
                loop.require(op("less", c(1), v(child)), state)
                loop.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
                retiring, ordinary = loop.branch(op("equal", call(72, 2, a(args, 9)), c(1)))
                retiring.require(op("equal", g.call(stage_last_key_function, stage_last_key_args,
                    (a(args, 0), a(args, 1), a(args, 13), a(args, 5), a(args, 6),
                     a(args, 18), a(args, 19), a(args, 20), a(args, 21),
                     *(a(args, index) for index in (8, 9, 10, 11, 12, 22, 23, 24, 25, 26)))),
                    v(child)), state)
            else:
                ordinary = loop
            edited = ordinary.declare(g.call(edit_existing_function, edit_existing_args,
                (a(args, 0), a(args, 1), *(a(args, index) for index in (8, 9, 10, 11, 12)),
                 a(args, 5), a(args, 13), a(args, 14), a(args, 15), c(mode), a(args, 6),
                 a(args, 16), a(args, 17))), "Stage one edit in an existing nonempty leaf.")
            ordinary.require(op("equal", v(edited), c(1)), state)
            loop.edge(g.assign(offset, op("add", v(offset), c(1))))
        return op("add", v(counts[0]), v(counts[1])), s.position

    batch_retirement_function, batch_retirement_args = g.function(
        26, ("int64",) * 27, "int64", "Stage adjacency key edits with last-key leaf retirement.",
        batch_with_retirement,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root.", "Distinct packed deletions in caller order.",
                              "Distinct packed insertions in caller order.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged pages.",
                              "Key width, exactly 24 or 32 bytes.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct key-sized separator scratch.",
                              "Distinct key-sized minimum scratch.", "Distinct key-sized maximum scratch.",
                              "Distinct key-sized query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct key-sized retirement scratch.",
                              "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                              "Distinct 8-byte release index scratch.", "Distinct 4096-byte release image scratch."),
        result_intention=("Number of key edits. Last-key deletions release leaves; insertions require existing "
                          "nonempty leaves and cannot split. Caller validates ownership and graph/index parity "
                          "and discards the private write set after failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    def batch_both_with_retirement(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared limits, roots and distinct workspaces.")
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        for index in (7, 8, 9):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (*range(3, 7), *range(10, 26), *range(27, 34))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        remaining = s.declare(a(args, 7), "Share one operation limit across both indexes.")
        total = s.declare(c(0), "Count all staged key edits.")
        for root, delete, insert, width, scratch, retire in (
                (1, 3, 4, 24, (12, 13, 14, 15), 28),
                (2, 5, 6, 32, (16, 17, 18, 19), 29)):
            count = s.declare(g.call(batch_retirement_function, batch_retirement_args,
                (a(args, 0), a(args, root), a(args, delete), a(args, insert), v(remaining),
                 a(args, 8), a(args, 9), c(width), a(args, 10), a(args, 11),
                 *(a(args, index) for index in scratch), *(a(args, index) for index in range(20, 28)),
                 a(args, retire), *(a(args, index) for index in range(30, 34)))),
                "Stage one bounded retirement-aware index batch.")
            s.require(op("equal", op("less", v(remaining), v(count)), c(0)), state)
            s.edge(g.assign(remaining, op("subtract", v(remaining), v(count))))
            s.edge(g.assign(total, op("add", v(total), v(count))))
        return v(total), s.position

    g.function(
        27, ("int64",) * 34, "int64", "Stage both adjacency index batches with leaf retirement.",
        batch_both_with_retirement,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned outgoing adjacency root.", "Distinct already-owned incoming root.",
                              "Distinct packed outgoing deletions.", "Distinct packed outgoing insertions.",
                              "Distinct packed incoming deletions.", "Distinct packed incoming insertions.",
                              "Nonnegative shared key-operation limit.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.", "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.", "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.", "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct 24-byte retirement scratch.",
                              "Distinct 32-byte retirement scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 8-byte release index scratch.",
                              "Distinct 4096-byte release image scratch."),
        result_intention=("Total key edits across outgoing then incoming indexes. Last-key deletions release leaves; "
                          "insertions require existing nonempty leaves and cannot split. Caller validates ownership "
                          "and graph/index parity and discards the private set on failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    for library, operation, count in ((64, 1, 11), (64, 9, 4), (72, 1, 2)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def stage_first_key(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct byte buffers.")
        s.require(op("less", c(0), a(args, 3)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), c(0)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 5, 6, *range(8, 19))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 14)), c(8)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        count = s.declare(g.call(tree_function, tree_args,
                      tuple(a(args, index) for index in (0, 1, 9, 10, 11, 12, 13, 3))),
                      "Validate the existing empty adjacency tree.")
        s.require(op("equal", v(count), c(0)), state)
        s.require(op("equal", call(64, 9, a(args, 0), a(args, 5), a(args, 14), a(args, 4)), c(1)), state)
        child = s.declare(call(9, 14, a(args, 14), c(0)), "Read the lowest free page.")
        s.require(op("less", c(1), v(child)), state)
        s.edge(call(72, 1, a(args, 10), g.native_call(6, 12, a(args, 9), c(8))))
        s.require(op("equal", g.call(initialize_first_function, initialize_first_args,
                                    (a(args, 9), a(args, 10), a(args, 2), v(child))), c(1)), state)
        s.edge(call(18, 5, a(args, 0), a(args, 1), a(args, 9)))
        s.require(op("equal", call(64, 1, a(args, 0), a(args, 5), a(args, 6), a(args, 7), a(args, 8),
                                  v(child), a(args, 10), a(args, 15), a(args, 16), a(args, 17), a(args, 18)),
                             v(child)), state)
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        return v(child), s.position

    stage_first_key_function, stage_first_key_args = g.function(
        28, ("int64",) * 19, "int64", "Stage the first adjacency key and claim its leaf.",
        stage_first_key,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned empty adjacency root page ID.", "Distinct canonical key to insert.",
                              "Positive maximum index children.", "Nonnegative maximum staged pages.",
                              "Distinct validated bitmap descriptor sequence.", "Distinct 32-byte descriptor scratch.",
                              "Distinct descriptor-ID numeric vector.", "Distinct 4096-byte verification scratch.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct key-sized separator scratch.", "Distinct key-sized minimum scratch.",
                              "Distinct key-sized maximum scratch.", "Distinct 8-byte planned-page scratch.",
                              "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                              "Distinct 16-byte claim index scratch.", "Distinct 8192-byte claim image scratch."),
        result_intention=("Claimed leaf page ID. Caller validates ownership, complete reservations and graph/index "
                          "parity and discards the private set after failure; no publication or resize."),
        return_argument_intention="Claimed adjacency leaf page ID.")

    def batch_with_first_leaf(block, args, split_call=None):
        s = Steps(block)
        state = s.declare(c(0), "Check the insertion stream and empty workspace before staging.")
        s.require(op("equal", op("add", op("equal", a(args, 7), c(24)),
                                op("equal", a(args, 7), c(32))), c(1)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 5)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (2, 3, *range(8, 20), *range(21, 28), *((28,) if split_call else ()))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 27)), c(0)), state, "bounds_exception")
        if split_call:
            s.require(op("equal", g.native_call(6, 11, a(args, 28)), c(4096)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the packed insertion stream.")
        s.require(op("equal", op("remainder", v(length), a(args, 7)), c(0)), state, "bounds_exception")
        insertions = s.declare(op("divide", v(length), a(args, 7)), "Count the insertions.")
        delete_length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the packed deletion stream.")
        s.require(op("equal", op("remainder", v(delete_length), a(args, 7)), c(0)), state, "bounds_exception")
        deletions = s.declare(op("divide", v(delete_length), a(args, 7)), "Count the deletions.")
        s.require(op("equal", op("less", a(args, 4), v(deletions)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", op("subtract", a(args, 4), v(deletions)), v(insertions)),
                  c(0)), state, "bounds_exception")
        removed = s.declare(g.call(batch_retirement_function, batch_retirement_args,
                            (a(args, 0), a(args, 1), a(args, 2), a(args, 27),
                             *(a(args, index) for index in range(4, 27)))),
                            "Stage bounded deletions, releasing empty leaves.")
        s.require(op("equal", v(removed), v(deletions)), state)
        offset = s.declare(c(0), "Visit insertions in caller order.")
        loop = s.loop(op("less", v(offset), v(insertions)))
        loop.edge(g.native_call(6, 15, a(args, 3), op("multiply", v(offset), a(args, 7)),
                                a(args, 13), c(0), a(args, 7)))
        count = loop.declare(g.call(tree_function, tree_args,
                             tuple(a(args, index) for index in (0, 1, 8, 9, 10, 11, 12, 5))),
                             "Validate the current tree and detect an empty root.")
        first, ordinary = loop.branch(op("equal", v(count), c(0)))
        claimed = first.declare(g.call(stage_first_key_function, stage_first_key_args,
                        (a(args, 0), a(args, 1), a(args, 13), a(args, 5), a(args, 6),
                         *(a(args, index) for index in (18, 19, 20, 21, 8, 9, 10, 11, 12, 16, 23, 24, 14, 15)))),
                        "Claim and stage the first leaf.")
        first.require(op("less", c(1), v(claimed)), state)
        if split_call:
            child = ordinary.declare(call(73, 3, a(args, 8), a(args, 13)), "Route to the insertion leaf.")
            ordinary.require(op("less", c(1), v(child)), state)
            ordinary.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
            full = op("equal", call(72, 2, a(args, 9)), op("divide", c(4080), a(args, 7)))
            splitting, ordinary = ordinary.branch(full)
            new_child = splitting.declare(g.call(*split_call,
                (a(args, 0), a(args, 1), a(args, 13), a(args, 5), a(args, 6), a(args, 18), a(args, 19),
                 a(args, 20), a(args, 21), a(args, 8), a(args, 9), a(args, 28),
                 *(a(args, index) for index in (10, 11, 12, 16, 23, 24, 14, 15)))),
                "Split and claim a new leaf.")
            splitting.require(op("less", c(1), v(new_child)), state)
        edited = ordinary.declare(g.call(edit_existing_function, edit_existing_args,
                     (a(args, 0), a(args, 1), *(a(args, index) for index in (8, 9, 10, 11, 12)),
                      a(args, 5), a(args, 13), a(args, 14), a(args, 15), c(1), a(args, 6),
                      a(args, 16), a(args, 17))), "Stage an insertion in an existing leaf.")
        ordinary.require(op("equal", v(edited), c(1)), state)
        loop.edge(g.assign(offset, op("add", v(offset), c(1))))
        return op("add", v(deletions), v(insertions)), s.position

    batch_first_leaf_function, batch_first_leaf_args = g.function(
        29, ("int64",) * 28, "int64", "Stage adjacency batches with first-leaf allocation and retirement.",
        batch_with_first_leaf,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root.", "Distinct packed deletions in caller order.",
                              "Distinct packed insertions in caller order.", "Nonnegative shared operation limit.",
                              "Positive maximum index children.", "Nonnegative maximum staged pages.",
                              "Key width, exactly 24 or 32 bytes.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct key-sized separator scratch.",
                              "Distinct key-sized minimum scratch.", "Distinct key-sized maximum scratch.",
                              "Distinct key-sized query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct key-sized retirement scratch.",
                              "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                              "Distinct 8-byte release index scratch.", "Distinct 4096-byte release image scratch.",
                              "Distinct empty byte buffer."),
        result_intention=("Number of key edits. Last-key deletions release leaves and first-key insertions claim them; "
                          "full leaves cannot split. Caller validates ownership, reservations and graph/index parity "
                          "and discards the private write set after failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    def batch_both_with_first_leaf(block, args, split_call=None):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared limits, roots and distinct workspaces.")
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        for index in (7, 9):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 8)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (*range(3, 7), *range(10, 26), *range(27, 35), *((35,) if split_call else ()))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        remaining = s.declare(a(args, 7), "Share one operation limit across both indexes.")
        total = s.declare(c(0), "Count all staged key edits.")
        for root, delete, insert, width, scratch, retire in (
                (1, 3, 4, 24, (12, 13, 14, 15), 28),
                (2, 5, 6, 32, (16, 17, 18, 19), 29)):
            count = s.declare(g.call(*(split_call or (batch_first_leaf_function, batch_first_leaf_args)),
                (a(args, 0), a(args, root), a(args, delete), a(args, insert), v(remaining),
                 a(args, 8), a(args, 9), c(width), a(args, 10), a(args, 11),
                 *(a(args, index) for index in scratch), *(a(args, index) for index in range(20, 28)),
                 a(args, retire), *(a(args, index) for index in range(30, 35)),
                 *((a(args, 35),) if split_call else ()))),
                "Stage one bounded allocation-aware index batch.")
            s.require(op("equal", op("less", v(remaining), v(count)), c(0)), state)
            s.edge(g.assign(remaining, op("subtract", v(remaining), v(count))))
            s.edge(g.assign(total, op("add", v(total), v(count))))
        return v(total), s.position

    g.function(
        30, ("int64",) * 35, "int64", "Stage both index batches with first-leaf allocation and retirement.",
        batch_both_with_first_leaf,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned outgoing adjacency root.", "Distinct already-owned incoming root.",
                              "Distinct packed outgoing deletions.", "Distinct packed outgoing insertions.",
                              "Distinct packed incoming deletions.", "Distinct packed incoming insertions.",
                              "Nonnegative shared key-operation limit.", "Positive maximum index children.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.", "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.", "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.", "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct 24-byte retirement scratch.",
                              "Distinct 32-byte retirement scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 8-byte release index scratch.",
                              "Distinct 4096-byte release image scratch.", "Distinct empty byte buffer."),
        result_intention=("Total key edits across both indexes, with last-leaf retirement and first-leaf allocation. "
                          "Full leaves cannot split. Caller validates ownership, reservations and graph/index parity "
                          "and discards the private write set on failure; no publication."),
        return_argument_intention="Number of successfully staged key edits.")

    def stage_split_key(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct byte buffers.")
        s.require(op("less", c(0), a(args, 3)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), c(0)), c(0)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 5, 6, *range(8, 20))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 15)), c(8)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        s.edge(g.call(tree_function, tree_args,
                      tuple(a(args, index) for index in (0, 1, 9, 10, 12, 13, 14, 3))))
        s.require(op("less", call(73, 2, a(args, 9)), a(args, 3)), state, "bounds_exception")
        child = s.declare(call(73, 3, a(args, 9), a(args, 2)), "Route to the full owned leaf.")
        s.require(op("less", c(1), v(child)), state)
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 10)))
        count = s.declare(call(72, 2, a(args, 10)), "Validate and count the selected leaf.")
        width = s.declare(c(24), "Select the fixed key width for this direction.")
        incoming, _ = s.branch(op("equal", g.native_call(6, 12, a(args, 9), c(8)), c(2)))
        incoming.edge(g.assign(width, c(32)))
        s.require(op("equal", v(count), op("divide", c(4080), v(width))), state)
        s.require(op("equal", call(64, 9, a(args, 0), a(args, 5), a(args, 15), a(args, 4)), c(1)), state)
        new_child = s.declare(call(9, 14, a(args, 15), c(0)), "Read the lowest free page.")
        s.require(op("less", c(1), v(new_child)), state)
        s.edge(call(72, 1, a(args, 11), g.native_call(6, 12, a(args, 9), c(8))))
        s.require(op("equal", g.call(split_insert_function, split_insert_args,
                    (a(args, 9), a(args, 10), a(args, 11), a(args, 2), a(args, 12), a(args, 13),
                     a(args, 14), v(child), v(new_child), op("divide", v(count), c(2)))), c(1)), state)
        s.edge(call(18, 5, a(args, 0), a(args, 1), a(args, 9)))
        s.edge(call(18, 5, a(args, 0), v(child), a(args, 10)))
        s.require(op("equal", call(64, 1, a(args, 0), a(args, 5), a(args, 6), a(args, 7), a(args, 8),
                                  v(new_child), a(args, 11), a(args, 16), a(args, 17), a(args, 18), a(args, 19)),
                             v(new_child)), state)
        s.require(op("equal", op("less", a(args, 4), call(18, 3, a(args, 0))), c(0)),
                  state, "bounds_exception")
        return v(new_child), s.position

    stage_split_function, stage_split_args = g.function(
        31, ("int64",) * 20, "int64", "Stage a full adjacency leaf split and claim its new leaf.",
        stage_split_key,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root page ID.", "Distinct missing canonical key to insert.",
                              "Positive maximum index children.", "Nonnegative maximum staged pages.",
                              "Distinct validated bitmap descriptor sequence.", "Distinct 32-byte descriptor scratch.",
                              "Distinct descriptor-ID numeric vector.", "Distinct 4096-byte verification scratch.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte selected leaf scratch.",
                              "Distinct 4096-byte new leaf scratch.", "Distinct key-sized old minimum scratch.",
                              "Distinct key-sized new minimum scratch.", "Distinct key-sized right minimum scratch.",
                              "Distinct 8-byte planned-page scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte claim index scratch.",
                              "Distinct 8192-byte claim image scratch."),
        result_intention=("Claimed leaf page ID. Caller validates ownership, complete reservations and graph/index "
                          "parity and discards the private set after failure; no publication or resize."),
        return_argument_intention="Claimed adjacency leaf page ID.")

    batch_split_function, batch_split_args = g.function(
        32, ("int64",) * 29, "int64", "Stage split-capable adjacency key batches.",
        lambda block, args: batch_with_first_leaf(block, args, (stage_split_function, stage_split_args)),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned adjacency root.", "Distinct packed deletions in caller order.",
                              "Distinct packed insertions in caller order.", "Nonnegative shared operation limit.",
                              "Positive maximum index children.", "Nonnegative maximum staged pages.",
                              "Key width, exactly 24 or 32 bytes.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct key-sized separator scratch.",
                              "Distinct key-sized minimum scratch.", "Distinct key-sized maximum scratch.",
                              "Distinct key-sized query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct key-sized retirement scratch.",
                              "Distinct 4096-byte bitmap scratch.", "Distinct 4096-byte target scratch.",
                              "Distinct 8-byte release index scratch.", "Distinct 4096-byte release image scratch.",
                              "Distinct empty byte buffer.", "Distinct 4096-byte new leaf scratch."),
        result_intention=("Number of key edits. Last-key deletions release leaves; insertions can claim a first "
                          "leaf or split a full leaf. Caller validates ownership, reservations and graph/index parity "
                          "and discards the private write set after failure; no publication or resize."),
        return_argument_intention="Number of successfully staged key edits.")

    g.function(
        33, ("int64",) * 36, "int64", "Stage split-capable batches in both adjacency indexes.",
        lambda block, args: batch_both_with_first_leaf(block, args, (batch_split_function, batch_split_args)),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned outgoing adjacency root.", "Distinct already-owned incoming root.",
                              "Distinct packed outgoing deletions.", "Distinct packed outgoing insertions.",
                              "Distinct packed incoming deletions.", "Distinct packed incoming insertions.",
                              "Nonnegative shared key-operation limit.", "Positive maximum index children.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 24-byte outgoing separator scratch.",
                              "Distinct 24-byte outgoing minimum scratch.", "Distinct 24-byte outgoing maximum scratch.",
                              "Distinct 24-byte outgoing query scratch.", "Distinct 32-byte incoming separator scratch.",
                              "Distinct 32-byte incoming minimum scratch.", "Distinct 32-byte incoming maximum scratch.",
                              "Distinct 32-byte incoming query scratch.", "Distinct 16-byte batch index scratch.",
                              "Distinct 8192-byte batch image scratch.", "Distinct 8-byte single index scratch.",
                              "Distinct 4096-byte single image scratch.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Distinct descriptor-ID numeric vector.",
                              "Distinct 4096-byte verification scratch.", "Distinct 24-byte retirement scratch.",
                              "Distinct 32-byte retirement scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 8-byte release index scratch.",
                              "Distinct 4096-byte release image scratch.", "Distinct empty byte buffer.",
                              "Distinct 4096-byte new leaf scratch."),
        result_intention=("Total key edits across both indexes, with last-leaf retirement, first-leaf allocation "
                          "and full-leaf splits. Caller validates ownership, reservations and graph/index parity "
                          "and discards the private write set on failure; no publication or resize."),
        return_argument_intention="Number of successfully staged key edits.")
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation in (10, 17):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6, "external_id": operation,
                          "source": 1, "bundle_version": 7})
        g.native[6, operation] = function, definitions
    for operation in (1, 10):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call numeric vector operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 7, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[7, operation] = function, definitions

    def collect_directory_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 5), a(args, 6), a(args, 7))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (2, 3):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        s.require(op("equal", op("add", op("equal", a(args, 4), c(0)),
                                op("equal", a(args, 4), c(1))), c(1)), state, "bounds_exception")
        page_bytes = s.declare(g.native_call(6, 11, a(args, 6)), "Measure the page output.")
        range_bytes = s.declare(g.native_call(6, 11, a(args, 7)), "Measure the descriptor output.")
        s.require(op("equal", op("remainder", v(page_bytes), c(8)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("remainder", v(range_bytes), c(32)), c(0)), state, "bounds_exception")
        page_count = op("divide", v(page_bytes), c(8))
        range_count = op("divide", v(range_bytes), c(32))
        s.require(op("equal", op("less", a(args, 2), page_count), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 3), range_count), c(0)), state, "bounds_exception")
        pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        result = s.declare(c(0), "Return the number of visited directory pages.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                ids = steps.declare(call(7, 1, range_count), "Allocate the scoped bitmap-ID vector.")
                body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                body.edge(g.assign(result, g.call(directory_chain_function, directory_chain_arguments,
                    (*(a(args, index) for index in range(8)), *scratch, v(ids)))))
                cleanup.edge(call(7, 10, v(ids)))
                steps.edge(g.call(BUILTINS["scoped_cleanup"],
                                  (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                  (body.block, cleanup.block)))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped directory workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(4096), v(pages), c(32)))
        return v(result), s.position

    scoped_directory_function, scoped_directory_arguments = g.function(
        34, ("int64",) * 8, "int64", "Collect a bitmap-directory chain with scoped workspaces.",
        collect_directory_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "First directory page ID, at least two.", "Positive directory page limit.",
                              "Positive descriptor limit.", "Zero to count envelopes, one to collect and validate.",
                              "Distinct 16-byte output receiving page and descriptor counts.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-page output.",
                              "Distinct empty count-mode buffer or exact 32-byte-per-descriptor output."),
        result_intention=("Number of directory pages. The caller keeps the exclusive view stable across passes, "
                          "validates ownership independently and discards outputs on failure; no publication."),
        return_argument_intention="Number of visited directory pages.")

    for library, operation, count in ((67, 1, 6), (68, 1, 14)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def validate_ownership_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, complete inputs and bounds.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 2), a(args, 3))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 5)), state, "bounds_exception")
        pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        s.require(op("equal", op("less", v(pages), c(2)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 4), v(pages)), c(0)), state, "bounds_exception")
        sequence_bytes = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the descriptor sequence.")
        reservation_bytes = s.declare(g.native_call(6, 11, a(args, 3)), "Measure packed reserved page IDs.")
        s.require(op("equal", op("remainder", v(sequence_bytes), c(32)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("remainder", v(reservation_bytes), c(8)), c(0)), state, "bounds_exception")
        ranges = s.declare(op("divide", v(sequence_bytes), c(32)), "Count bitmap descriptors.")
        others = s.declare(op("divide", v(reservation_bytes), c(8)), "Count other reserved pages.")
        s.require(op("equal", op("less", a(args, 5), v(others)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", op("subtract", v(pages), c(2)), v(ranges)), c(0)),
                  state, "bounds_exception")
        result = s.declare(c(0), "Return the validated ordinary-page count.")

        def buffers(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped ownership buffer.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            buffers(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def tree_work(steps, scratch):
            root, leaf, overflow, markers, descriptor, bitmap = scratch
            tree_args = (a(args, 0), a(args, 1), root, leaf, overflow, markers)
            trees = steps.declare(call(67, 1, *tree_args), "Count and validate tree-owned pages.")
            steps.require(op("equal", op("less", op("subtract", a(args, 5), v(others)), v(trees)), c(0)),
                          state, "bounds_exception")
            available = op("subtract", op("subtract", v(pages), c(2)), v(ranges))
            steps.require(op("equal", op("less", available, v(others)), c(0)), state, "bounds_exception")
            steps.require(op("equal", op("less", op("subtract", available, v(others)), v(trees)), c(0)),
                          state, "bounds_exception")
            total = steps.declare(op("add", v(trees), v(others)), "Count ordinary owned pages.")
            owners = op("add", v(total), v(ranges))

            def vectors(inner, sizes, work=()):
                if not sizes:
                    bitmap_ids, tree_ids, other_ids, inventory, owner_ids = work
                    inner.edge(g.call(reservation_function, reservation_arguments, (a(args, 3), other_ids, v(pages))))
                    inner.edge(g.assign(result, call(68, 1, *tree_args, a(args, 2), descriptor,
                                                     bitmap_ids, bitmap, tree_ids, other_ids, inventory, owner_ids)))
                    inner.require(op("equal", v(result), v(total)), state, "bounds_exception")
                    return
                handle = inner.declare(call(7, 1, sizes[0]), "Allocate a scoped ownership vector.")
                body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                vectors(body, sizes[1:], (*work, v(handle)))
                cleanup.edge(call(7, 10, v(handle)))
                inner.edge(g.call(BUILTINS["scoped_cleanup"],
                                  (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                  (body.block, cleanup.block)))

            vectors(steps, (v(ranges), v(trees), v(others), v(total), owners))

        buffers(s, (c(4096), c(4096), c(4096), v(pages), c(32), c(4096)), tree_work)
        return v(result), s.position

    scoped_ownership_function, scoped_ownership_arguments = g.function(
        35, ("int64",) * 6, "int64", "Validate bitmap ownership with scoped workspaces.",
        validate_ownership_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct complete tree-root byte buffer.",
                              "Distinct complete validated bitmap descriptor sequence.",
                              "Distinct packed eight-byte page IDs for all other reservations.",
                              "Positive maximum fixed-size file pages.",
                              "Positive maximum ordinary tree and reserved pages."),
        result_intention=("Count of validated ordinary tree and reserved pages. Caller supplies complete "
                          "roots, descriptors and reservations, keeps the exclusive view stable, and "
                          "validates graph semantics separately; no publication."),
        return_argument_intention="Number of validated ordinary owned pages.")

    def validate_directory_ownership_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 8))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (4, 5, 6, 7):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 8)), c(24)), state, "bounds_exception")
        file_pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        s.require(op("equal", op("less", v(file_pages), c(2)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 6), v(file_pages)), c(0)), state, "bounds_exception")
        external_bytes = s.declare(g.native_call(6, 11, a(args, 3)), "Measure external reservations.")
        s.require(op("equal", op("remainder", v(external_bytes), c(8)), c(0)), state, "bounds_exception")
        external = s.declare(op("divide", v(external_bytes), c(8)), "Count external reservations.")
        s.require(op("equal", op("less", a(args, 7), v(external)), c(0)), state, "bounds_exception")
        available = op("subtract", v(file_pages), c(2))
        s.require(op("equal", op("less", available, v(external)), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the validated ordinary-page count.")

        def buffers(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped directory buffer.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            buffers(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def count_directory(steps, work):
            counts, empty_pages, empty_ranges = work
            directory_pages = steps.declare(g.call(
                scoped_directory_function, scoped_directory_arguments,
                (a(args, 0), a(args, 2), a(args, 4), a(args, 5), c(0), counts, empty_pages, empty_ranges)),
                "Count bitmap-directory pages and descriptors.")
            steps.require(op("equal", v(directory_pages), call(9, 14, counts, c(0))), state, "bounds_exception")
            ranges = steps.declare(call(9, 14, counts, c(8)), "Read the descriptor count.")
            steps.require(op("equal", op("less", op("subtract", a(args, 7), v(external)), v(directory_pages)),
                             c(0)), state, "bounds_exception")
            steps.require(op("equal", op("less", op("subtract", available, v(external)), v(directory_pages)),
                             c(0)), state, "bounds_exception")
            reserved = steps.declare(op("add", v(external), v(directory_pages)), "Count all reservations.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 8), v(reserved)), c(0)),
                          state, "bounds_exception")
            steps.require(op("equal", op("less", c((2**63 - 1) // 32), v(ranges)), c(0)),
                          state, "bounds_exception")

            def validate(body, outputs):
                page_ids, sequence, reservations = outputs
                collected = body.declare(g.call(
                    scoped_directory_function, scoped_directory_arguments,
                    (a(args, 0), a(args, 2), a(args, 4), a(args, 5), c(1), counts, page_ids, sequence)),
                    "Collect and validate the stable directory chain.")
                body.require(op("equal", v(collected), v(directory_pages)), state, "bounds_exception")
                body.require(op("equal", call(9, 14, counts, c(0)), v(directory_pages)), state, "bounds_exception")
                body.require(op("equal", call(9, 14, counts, c(8)), v(ranges)), state, "bounds_exception")
                body.edge(g.native_call(6, 15, page_ids, c(0), reservations, c(0),
                                        op("multiply", v(directory_pages), c(8))))
                body.edge(g.native_call(6, 15, a(args, 3), c(0), reservations,
                                        op("multiply", v(directory_pages), c(8)), v(external_bytes)))
                body.edge(g.assign(result, g.call(
                    scoped_ownership_function, scoped_ownership_arguments,
                    (a(args, 0), a(args, 1), sequence, reservations, a(args, 6), a(args, 7)))))
                body.edge(call(9, 15, a(args, 8), c(0), v(result)))
                body.edge(call(9, 15, a(args, 8), c(8), v(directory_pages)))
                body.edge(call(9, 15, a(args, 8), c(16), v(ranges)))

            buffers(steps, (op("multiply", v(directory_pages), c(8)),
                            op("multiply", v(ranges), c(32)), op("multiply", v(reserved), c(8))), validate)

        buffers(s, (c(16), c(0), c(0)), count_directory)
        return v(result), s.position

    directory_ownership_function, directory_ownership_arguments = g.function(
        36, ("int64",) * 9, "int64", "Validate a directory and bitmap ownership with scoped workspaces.",
        validate_directory_ownership_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct complete tree-root byte buffer.", "First directory page ID, at least two.",
                              "Distinct packed eight-byte page IDs for complete external reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Distinct 24-byte output receiving ordinary, directory and descriptor counts."),
        result_intention=("Validated ordinary-page count. Caller supplies complete roots and external reservations, "
                          "keeps the exclusive view stable and validates graph semantics; no publication."),
        return_argument_intention="Number of validated ordinary owned pages.")

    def discover_index_reservations_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 4))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of discovered index reservations.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                steps.edge(g.assign(result, g.call(
                    index_reservations_function, index_reservations_arguments,
                    (*(a(args, index) for index in range(5)), *scratch))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[0])), "Allocate a scoped index workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (4096, 4096, 4096, 4096, 4096, 24, 24, 24, 32, 32, 32))
        return v(result), s.position

    discovered_reservations_scoped_function, discovered_reservations_scoped_arguments = g.function(
        37, ("int64",) * 5, "int64", "Discover index reservations with scoped workspaces.",
        discover_index_reservations_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Nonnegative maximum index children.", "Nonnegative maximum reserved pages.",
                              "Zero to count, one to collect.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-page output."),
        result_intention=("Number of discovered page IDs. Caller keeps the exclusive view stable across "
                          "passes, validates ownership and graph semantics, and discards output on failure."),
        return_argument_intention="Number of discovered index reservation IDs.")

    for library, operation, count in ((70, 4, 2), (68, 20, 6), (68, 24, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def validate_catalog_index_parity_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated catalog tree.")
                 for table in (2, 3, 8, 9)]
        result = s.declare(c(0), "Return the number of parity-validated edges.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped parity workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def count_edges(steps, work):
            empty, scratch = work[:4], work[4:]
            arguments = (a(args, 0), *(v(root) for root in roots[1:]), a(args, 2), a(args, 3),
                         a(args, 4), a(args, 5))
            count = steps.declare(g.call(catalog_parity_function, catalog_parity_args,
                                         (*arguments, c(0), *empty, *scratch)),
                                  "Count primary edges under the caller's scan limit.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)),
                          state, "bounds_exception")

            def validate(body, outputs):
                physical, packed, sort, pairs, containment = outputs
                actual = body.declare(g.call(catalog_parity_function, catalog_parity_args,
                                             (*arguments, c(1), physical, packed, sort, pairs, *scratch)),
                                      "Validate primary and index parity.")
                body.require(op("equal", v(actual), v(count)), state)
                body.require(op("equal", call(68, 20, a(args, 0), v(roots[0]), physical,
                                               scratch[0], scratch[1], scratch[5]), v(count)), state)
                body.require(op("equal", call(68, 24, physical, scratch[5], containment), v(count)), state)
                body.edge(g.assign(result, v(count)))

            allocate(steps, tuple(op("multiply", v(count), c(length)) for length in (72, 40, 40, 56, 34)),
                     validate)

        allocate(s, tuple(c(size) for size in (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56,
                                               24, 24, 24, 24, 24, 32, 32, 32, 32, 32)),
                 count_edges)
        return v(result), s.position

    scoped_parity_function, scoped_parity_arguments = g.function(
        38, ("int64",) * 6, "int64", "Validate primary and index parity with scoped workspaces.",
        validate_catalog_index_parity_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated rooted catalog directory page.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges."),
        result_intention=("Number of parity-validated edges. Caller validates complete ownership, reservations "
                          "and catalog semantics and keeps the exclusive view stable; no publication."),
        return_argument_intention="Number of parity-validated primary edges.")

    def validate_discovered_parity_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and scoped discovery limits.")
        result = s.declare(c(0), "Return the number of parity-validated edges.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped discovery workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def count_edges(steps, work):
            discovery, empty, scratch = work[:4], work[4:8], work[8:]
            arguments = (a(args, 0), a(args, 1), a(args, 2))
            count = steps.declare(g.call(discovered_parity_function, discovered_parity_args,
                                         (*arguments, c(0), *discovery, *empty, *scratch)),
                                  "Count discovered primary edges under the scan limit.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)),
                          state, "bounds_exception")

            def validate(body, outputs):
                physical, packed, sort, pairs, containment = outputs
                actual = body.declare(g.call(discovered_parity_function, discovered_parity_args,
                                             (*arguments, c(1), *discovery, physical, packed, sort, pairs,
                                              *scratch)), "Validate discovered primary and index parity.")
                body.require(op("equal", v(actual), v(count)), state)
                node_root = body.declare(call(76, 4, discovery[0], c(2)), "Locate the validated node tree.")
                body.require(op("equal", call(68, 20, a(args, 0), v(node_root), physical,
                                               scratch[0], scratch[1], scratch[5]), v(count)), state)
                body.require(op("equal", call(68, 24, physical, scratch[5], containment), v(count)), state)
                body.edge(g.assign(result, v(count)))

            allocate(steps, tuple(op("multiply", v(count), c(length)) for length in (72, 40, 40, 56, 34)),
                     validate)

        allocate(s, tuple(c(size) for size in (4096, 4096, 4096, 4096, 0, 0, 0, 0,
                                               4096, 4096, 4096, 32, 88, 56,
                                               24, 24, 24, 24, 24, 32, 32, 32, 32, 32)),
                 count_edges)
        return v(result), s.position

    g.function(
        39, ("int64",) * 3, "int64", "Discover and validate index parity with scoped workspaces.",
        validate_discovered_parity_scoped,
        parameter_intentions=("Active version-three write set bound to a stable exclusively locked cache.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges."),
        result_intention=("Number of parity-validated edges. Caller validates complete ownership, reservations "
                          "and catalog semantics and keeps the exclusive view stable; no publication."),
        return_argument_intention="Number of discovered parity-validated primary edges.")

    def collect_explicit_index_reservations_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct output buffer.")
        for index in (1, 2):
            s.require(op("less", c(1), a(args, index)), state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 3), c(0)), c(0)), state, "bounds_exception")
        for index in (4, 5):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        mode = op("add", op("equal", a(args, 6), c(0)), op("equal", a(args, 6), c(1)))
        s.require(op("equal", mode, c(1)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        s.require(op("equal", op("equal", a(args, 7), a(args, 0)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 7), v(cache)), c(0)), state, "bounds_exception")
        pages = s.declare(call(11, 6, v(cache)), "Bound page IDs to the fixed-size file.")
        s.require(op("equal", op("less", a(args, 4), v(pages)), c(0)), state, "bounds_exception")
        for index in (1, 2):
            s.require(op("less", a(args, index), v(pages)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of explicit index reservations.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                outgoing, incoming, leaf, out_min, out_first, out_last, in_min, in_first, in_last = scratch
                for root, page, keys, direction in (
                        (1, outgoing, (out_min, out_first, out_last), 1),
                        (2, incoming, (in_min, in_first, in_last), 2)):
                    steps.edge(g.call(tree_function, tree_args,
                                      (a(args, 0), a(args, root), page, leaf, *keys, a(args, 3))))
                    steps.require(op("equal", g.native_call(6, 12, page, c(8)), c(direction)), state)
                out_count = steps.declare(call(73, 2, outgoing), "Count outgoing index leaves.")
                in_count = steps.declare(call(73, 2, incoming), "Count incoming index leaves.")
                total = steps.declare(op("add", c(2), op("add", v(out_count), v(in_count))),
                                      "Count index roots and leaves.")
                steps.require(op("equal", op("less", a(args, 5), v(total)), c(0)), state, "bounds_exception")
                steps.require(op("equal", op("less", c((2**63 - 1) // 8), v(total)), c(0)),
                              state, "bounds_exception")
                for page, count in ((outgoing, out_count), (incoming, in_count)):
                    index = steps.declare(c(0), "Bound every index leaf page ID.")
                    loop = steps.loop(op("less", v(index), v(count)))
                    loop.require(op("less", call(73, 7, page, v(index)), v(pages)), state, "bounds_exception")
                    loop.edge(g.assign(index, op("add", v(index), c(1))))
                length = steps.declare(g.native_call(6, 11, a(args, 7)), "Measure the reservation output.")
                counting, collecting = steps.branch(op("equal", a(args, 6), c(0)))
                counting.require(op("equal", v(length), c(0)), state, "bounds_exception")
                collecting.require(op("equal", v(length), op("multiply", v(total), c(8))),
                                   state, "bounds_exception")
                collecting.edge(call(9, 15, a(args, 7), c(0), a(args, 1)))
                offset = collecting.declare(c(1), "Write roots and their leaves in tree order.")
                for page, root, count in ((outgoing, 1, out_count), (incoming, 2, in_count)):
                    if root == 2:
                        collecting.edge(call(9, 15, a(args, 7), op("multiply", v(offset), c(8)), a(args, 2)))
                        collecting.edge(g.assign(offset, op("add", v(offset), c(1))))
                    index = collecting.declare(c(0), "Visit index leaves.")
                    loop = collecting.loop(op("less", v(index), v(count)))
                    child = loop.declare(call(73, 7, page, v(index)), "Read an index leaf page ID.")
                    loop.require(op("less", v(child), v(pages)), state, "bounds_exception")
                    loop.edge(call(9, 15, a(args, 7), op("multiply", v(offset), c(8)), v(child)))
                    loop.edge(g.assign(offset, op("add", v(offset), c(1))))
                    loop.edge(g.assign(index, op("add", v(index), c(1))))
                steps.edge(g.assign(result, v(total)))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[0])), "Allocate a scoped index workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (4096, 4096, 4096, 24, 24, 24, 32, 32, 32))
        return v(result), s.position

    explicit_reservations_function, explicit_reservations_arguments = g.function(
        40, ("int64",) * 8, "int64", "Collect explicit index reservations with scoped workspaces.",
        collect_explicit_index_reservations_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Outgoing index root page ID.", "Distinct incoming index root page ID.",
                              "Nonnegative maximum index children.", "Positive maximum fixed-size file pages.",
                              "Positive maximum reserved index pages.", "Zero to count, one to collect.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-page output."),
        result_intention=("Number of index roots and leaves. Caller keeps the exclusive view stable across passes, "
                          "validates complete ownership and catalog semantics, and discards output on failure."),
        return_argument_intention="Number of explicit index reservation page IDs.")

    def validate_explicit_index_ownership_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 8))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (4, 5, 6, 7):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        external_bytes = s.declare(g.native_call(6, 11, a(args, 3)), "Measure external reservations.")
        s.require(op("equal", op("remainder", v(external_bytes), c(8)), c(0)), state, "bounds_exception")
        external = s.declare(op("divide", v(external_bytes), c(8)), "Count external reservations.")
        s.require(op("equal", op("less", a(args, 7), v(external)), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the validated ordinary-page count.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped reservation workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def count_indexes(steps, scratch):
            index_args = (a(args, 0), a(args, 9), a(args, 10), a(args, 11), a(args, 6), a(args, 7))
            count = steps.declare(g.call(explicit_reservations_function, explicit_reservations_arguments,
                                         (*index_args, c(0), scratch[0])), "Count explicit index reservations.")
            steps.require(op("equal", op("less", op("subtract", a(args, 7), v(external)), v(count)), c(0)),
                          state, "bounds_exception")
            total = steps.declare(op("add", v(external), v(count)), "Count complete external reservations.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 8), v(total)), c(0)),
                          state, "bounds_exception")

            def validate(body, outputs):
                indexes, reservations = outputs
                actual = body.declare(g.call(explicit_reservations_function, explicit_reservations_arguments,
                                             (*index_args, c(1), indexes)), "Collect explicit index reservations.")
                body.require(op("equal", v(actual), v(count)), state, "bounds_exception")
                body.edge(g.native_call(6, 15, a(args, 3), c(0), reservations, c(0), v(external_bytes)))
                body.edge(g.native_call(6, 15, indexes, c(0), reservations, v(external_bytes),
                                        op("multiply", v(count), c(8))))
                body.edge(g.assign(result, g.call(
                    directory_ownership_function, directory_ownership_arguments,
                    (a(args, 0), a(args, 1), a(args, 2), reservations,
                     *(a(args, index) for index in range(4, 9))))))

            allocate(steps, (op("multiply", v(count), c(8)), op("multiply", v(total), c(8))), validate)

        allocate(s, (c(0),), count_indexes)
        return v(result), s.position

    indexed_ownership_function, indexed_ownership_arguments = g.function(
        41, ("int64",) * 12, "int64", "Validate directory ownership with explicit index reservations.",
        validate_explicit_index_ownership_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct complete tree-root byte buffer.", "First directory page ID, at least two.",
                              "Distinct packed eight-byte page IDs for complete non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Distinct 24-byte output receiving ordinary, directory and descriptor counts.",
                              "Outgoing index root page ID.", "Distinct incoming index root page ID.",
                              "Nonnegative maximum index children."),
        result_intention=("Validated ordinary-page count. Caller supplies complete tree roots and non-index "
                          "reservations, keeps the exclusive view stable, validates catalog semantics and "
                          "discards outputs on failure; no publication."),
        return_argument_intention="Number of validated ordinary owned pages.")

    for library, operation, count in ((70, 8, 1), (68, 56, 8), (68, 57, 2)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def validate_explicit_indexed_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 15))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 15)), c(24)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of validated catalog records.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped validation workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def validate(steps, work):
            directory, ownership, totals = work
            steps.edge(call(18, 4, a(args, 0), c(1), directory))
            steps.edge(call(68, 57, directory, a(args, 10)))
            head = steps.declare(call(70, 8, directory), "Read the validated bitmap-directory head.")

            def validate_roots(body, roots_work):
                roots = roots_work[0]
                body.require(op("equal", g.call(sorted_roots_function, sorted_roots_arguments,
                                                (c(2), directory, roots)), a(args, 10)), state)
                body.edge(g.call(indexed_ownership_function, indexed_ownership_arguments,
                                 (a(args, 0), roots, v(head), a(args, 1), *(a(args, i) for i in range(2, 6)),
                                  ownership, *(a(args, i) for i in range(6, 9)))))
                records = body.declare(call(68, 56, a(args, 0), directory, *(a(args, i) for i in range(10, 15)),
                                            totals), "Validate canonical draft catalog records and graph semantics.")
                body.require(op("equal", call(9, 14, totals, c(8)), v(records)), state)
                edges = body.declare(g.call(scoped_parity_function, scoped_parity_arguments,
                                            (a(args, 0), directory, *(a(args, i) for i in range(6, 10)))),
                                     "Validate index parity, endpoints and containment.")
                body.edge(call(9, 15, a(args, 15), c(0), v(records)))
                body.edge(call(9, 15, a(args, 15), c(8), call(9, 14, totals, c(0))))
                body.edge(call(9, 15, a(args, 15), c(16), v(edges)))
                body.edge(g.assign(result, v(records)))

            allocate(steps, (op("multiply", a(args, 10), c(8)),), validate_roots)

        allocate(s, (c(4096), c(24), c(16)), validate)
        return v(result), s.position

    explicit_draft_function, explicit_draft_arguments = g.function(
        42, ("int64",) * 16, "int64", "Validate an explicitly indexed draft catalog with scoped workspaces.",
        validate_explicit_indexed_draft,
        parameter_intentions=("Active version-two write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Outgoing index root page ID.", "Distinct incoming index root page ID.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 24-byte output receiving record count, record bytes and edge count."),
        result_intention=("Number of validated draft records. Caller supplies complete non-index reservations "
                          "and holds a stable exclusive view; discard outputs on failure. No executable or "
                          "library semantics or publication authorization."),
        return_argument_intention="Number of validated canonical draft records.")

    def validate_discovered_indexed_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 14))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 14)), c(24)), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the stable write set.")
        s.require(op("less", c(0), a(args, 13)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 13), v(size)), c(0)), state, "bounds_exception")
        external_bytes = s.declare(g.native_call(6, 11, a(args, 1)), "Measure external reservations.")
        s.require(op("equal", op("remainder", v(external_bytes), c(8)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", c(2**63 - 9), v(external_bytes)), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of validated catalog records.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped discovery workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def discover_and_validate(steps, work):
            directory, manifest_page, outgoing_page, incoming_page = work
            manifest = steps.declare(g.call(
                discover_function, discover_args,
                (a(args, 0), directory, manifest_page, outgoing_page, incoming_page, a(args, 6))),
                "Discover the version-three indexed catalog.")
            steps.require(op("less", c(0), v(manifest)), state)
            outgoing = steps.declare(call(75, 3, manifest_page), "Read the outgoing index root.")
            incoming = steps.declare(call(75, 4, manifest_page), "Read the incoming index root.")

            def validate(body, outputs):
                private, reservations = outputs
                body.edge(g.native_call(6, 15, a(args, 0), c(0), private, c(0), v(size)))
                body.edge(g.call(projection_function, projection_arguments, (private, directory, outgoing_page)))
                body.edge(g.native_call(6, 15, a(args, 1), c(0), reservations, c(0), v(external_bytes)))
                body.edge(call(9, 15, reservations, v(external_bytes), v(manifest)))
                body.edge(g.assign(result, g.call(
                    explicit_draft_function, explicit_draft_arguments,
                    (private, reservations, *(a(args, i) for i in range(2, 6)), v(outgoing), v(incoming),
                     *(a(args, i) for i in range(6, 13)), a(args, 14)))))

            allocate(steps, (v(size), op("add", v(external_bytes), c(8))), validate)

        allocate(s, (c(4096), c(4096), c(4096), c(4096)), discover_and_validate)
        return v(result), s.position

    g.function(
        43, ("int64",) * 15, "int64", "Discover and validate an indexed draft catalog with scoped workspaces.",
        validate_discovered_indexed_draft,
        parameter_intentions=("Active version-three write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete external non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.", "Positive write-set byte limit.",
                              "Distinct 24-byte output receiving record count, record bytes and edge count."),
        result_intention=("Number of validated draft records. Requires a present index manifest, complete external "
                          "reservations and a stable exclusive view; discard outputs on failure. The version-two "
                          "projection is private; no executable or library validation or publication."),
        return_argument_intention="Number of validated canonical draft records.")

    def validate_unindexed_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 11))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 11)), c(16)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of validated catalog records.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped validation workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def validate(steps, work):
            directory, ownership, totals = work
            steps.edge(call(18, 4, a(args, 0), c(1), directory))
            steps.edge(call(68, 57, directory, a(args, 6)))
            head = steps.declare(call(70, 8, directory), "Read the validated bitmap-directory head.")

            def validate_roots(body, roots_work):
                roots = roots_work[0]
                body.require(op("equal", g.call(sorted_roots_function, sorted_roots_arguments,
                                                (c(2), directory, roots)), a(args, 6)), state)
                body.edge(g.call(directory_ownership_function, directory_ownership_arguments,
                                 (a(args, 0), roots, v(head), a(args, 1), *(a(args, i) for i in range(2, 6)),
                                  ownership)))
                records = body.declare(call(68, 56, a(args, 0), directory, *(a(args, i) for i in range(6, 11)),
                                            totals), "Validate canonical draft catalog records and graph semantics.")
                body.require(op("equal", call(9, 14, totals, c(8)), v(records)), state)
                body.edge(call(9, 15, a(args, 11), c(0), v(records)))
                body.edge(call(9, 15, a(args, 11), c(8), call(9, 14, totals, c(0))))
                body.edge(g.assign(result, v(records)))

            allocate(steps, (op("multiply", a(args, 6), c(8)),), validate_roots)

        allocate(s, (c(4096), c(24), c(16)), validate)
        return v(result), s.position

    unindexed_draft_function, unindexed_draft_arguments = g.function(
        44, ("int64",) * 12, "int64", "Validate an unindexed draft catalog with scoped workspaces.",
        validate_unindexed_draft,
        parameter_intentions=("Active version-two write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete external reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte output receiving record count and record bytes."),
        result_intention=("Number of validated draft records. Caller supplies complete external reservations "
                          "and holds a stable exclusive view; discard outputs on failure. No index parity, "
                          "executable or library semantics, or publication authorization."),
        return_argument_intention="Number of validated canonical draft records.")

    def validate_discovered_unindexed_draft(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 12))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 12)), c(16)), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the stable write set.")
        s.require(op("less", c(0), a(args, 11)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 11), v(size)), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of validated catalog records.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped discovery workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def validate(steps, work):
            directory, manifest_page, outgoing_page, incoming_page, private = work
            manifest = steps.declare(g.call(
                discover_function, discover_args,
                (a(args, 0), directory, manifest_page, outgoing_page, incoming_page, c(0))),
                "Discover the version-three catalog without an index manifest.")
            steps.require(op("equal", v(manifest), c(0)), state)
            steps.edge(g.native_call(6, 15, a(args, 0), c(0), private, c(0), v(size)))
            steps.edge(g.call(projection_function, projection_arguments, (private, directory, outgoing_page)))
            steps.edge(g.assign(result, g.call(
                unindexed_draft_function, unindexed_draft_arguments,
                (private, *(a(args, i) for i in range(1, 11)), a(args, 12)))))

        allocate(s, (c(4096), c(4096), c(4096), c(4096), v(size)), validate)
        return v(result), s.position

    g.function(
        45, ("int64",) * 13, "int64", "Discover and validate an unindexed draft catalog with scoped workspaces.",
        validate_discovered_unindexed_draft,
        parameter_intentions=("Active version-three write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete external reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.", "Positive write-set byte limit.",
                              "Distinct 16-byte output receiving record count and record bytes."),
        result_intention=("Number of validated draft records. Requires an absent index manifest, complete external "
                          "reservations and a stable exclusive view; discard outputs on failure. The version-two "
                          "projection is private; no index parity, executable or library validation or publication."),
        return_argument_intention="Number of validated canonical draft records.")

    def validate_discovered_index_ownership_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3), a(args, 8))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (4, 5, 6, 7):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        external_bytes = s.declare(g.native_call(6, 11, a(args, 3)), "Measure external reservations.")
        s.require(op("equal", op("remainder", v(external_bytes), c(8)), c(0)), state, "bounds_exception")
        external = s.declare(op("divide", v(external_bytes), c(8)), "Count external reservations.")
        s.require(op("equal", op("less", a(args, 7), v(external)), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the validated ordinary-page count.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped reservation workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def count_indexes(steps, scratch):
            index_args = (a(args, 0), a(args, 9), op("subtract", a(args, 7), v(external)))
            count = steps.declare(g.call(discovered_reservations_scoped_function,
                                         discovered_reservations_scoped_arguments, (*index_args, c(0), scratch[0])),
                                  "Count discovered index reservations.")
            total = steps.declare(op("add", v(external), v(count)), "Count complete external reservations.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 8), v(total)), c(0)),
                          state, "bounds_exception")

            def validate(body, outputs):
                indexes, reservations = outputs
                actual = body.declare(g.call(discovered_reservations_scoped_function,
                                              discovered_reservations_scoped_arguments,
                                              (*index_args, c(1), indexes)), "Collect discovered index reservations.")
                body.require(op("equal", v(actual), v(count)), state, "bounds_exception")
                body.edge(g.native_call(6, 15, a(args, 3), c(0), reservations, c(0), v(external_bytes)))
                body.edge(g.native_call(6, 15, indexes, c(0), reservations, v(external_bytes),
                                        op("multiply", v(count), c(8))))
                body.edge(g.assign(result, g.call(
                    directory_ownership_function, directory_ownership_arguments,
                    (a(args, 0), a(args, 1), a(args, 2), reservations,
                     *(a(args, index) for index in range(4, 9))))))

            allocate(steps, (op("multiply", v(count), c(8)), op("multiply", v(total), c(8))), validate)

        allocate(s, (c(0),), count_indexes)
        return v(result), s.position

    discovered_ownership_function, discovered_ownership_arguments = g.function(
        46, ("int64",) * 10, "int64", "Validate directory ownership with discovered index reservations.",
        validate_discovered_index_ownership_scoped,
        parameter_intentions=("Active version-three write set bound to a stable exclusively locked cache.",
                              "Distinct complete tree-root byte buffer.", "First directory page ID, at least two.",
                              "Distinct packed eight-byte page IDs for complete non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Distinct 24-byte output receiving ordinary, directory and descriptor counts.",
                              "Nonnegative maximum index children."),
        result_intention=("Validated ordinary-page count. Caller supplies complete roots and external reservations, "
                          "keeps the exclusive view stable, validates catalog semantics and discards outputs "
                          "on failure; no publication."),
        return_argument_intention="Number of validated ordinary owned pages.")

    def inspect_versioned_ownership_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, format and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 8))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        versions = op("add", op("equal", a(args, 1), c(2)), op("equal", a(args, 1), c(3)))
        s.require(op("equal", versions, c(1)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 7), c(0)), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 8)), c(64)), state, "bounds_exception")
        result = s.declare(c(0), "Return the validated ordinary-page count.")

        def allocate(steps, sizes, callback, scratch=()):
            if not sizes:
                callback(steps, scratch)
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped inspection workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], callback, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        def inspect(steps, work):
            directory, manifest_page, outgoing_page, incoming_page, ownership = work
            count = steps.declare(c(0), "Count the directory table roots.")
            head = steps.declare(c(0), "Read the bitmap-directory head.")
            manifest = steps.declare(c(0), "Read the optional manifest page.")
            outgoing = steps.declare(c(0), "Read the optional outgoing index root.")
            incoming = steps.declare(c(0), "Read the optional incoming index root.")
            legacy, indexed = steps.branch(op("equal", a(args, 1), c(2)))
            legacy.edge(call(18, 4, a(args, 0), c(1), directory))
            legacy.edge(g.assign(count, call(70, 2, directory)))
            legacy.edge(g.assign(head, call(70, 8, directory)))
            indexed.edge(g.assign(manifest, g.call(
                discover_function, discover_args,
                (a(args, 0), directory, manifest_page, outgoing_page, incoming_page, a(args, 7)))))
            indexed.edge(g.assign(count, call(76, 2, directory)))
            indexed.edge(g.assign(head, call(76, 8, directory)))
            present, _ = indexed.branch(op("less", c(0), v(manifest)))
            present.edge(g.assign(outgoing, call(75, 3, manifest_page)))
            present.edge(g.assign(incoming, call(75, 4, manifest_page)))
            steps.require(op("less", c(0), v(count)), state)

            def validate(body, outputs):
                roots = outputs[0]
                body.require(op("equal", g.call(sorted_roots_function, sorted_roots_arguments,
                                                (a(args, 1), directory, roots)), v(count)), state)
                legacy, indexed = body.branch(op("equal", a(args, 1), c(2)))
                common = (a(args, 0), roots, v(head), a(args, 2), *(a(args, i) for i in range(3, 7)), ownership)
                legacy.edge(g.assign(result, g.call(directory_ownership_function,
                                                    directory_ownership_arguments, common)))
                indexed.edge(g.assign(result, g.call(discovered_ownership_function,
                                                     discovered_ownership_arguments, (*common, a(args, 7)))))
                body.require(op("equal", call(9, 14, ownership, c(0)), v(result)), state)
                for offset, value in ((0, v(count)), (8, v(head)), (16, v(manifest)), (24, v(outgoing)),
                                      (32, v(incoming)), (40, v(result)),
                                      (48, call(9, 14, ownership, c(8))),
                                      (56, call(9, 14, ownership, c(16)))):
                    body.edge(call(9, 15, a(args, 8), c(offset), value))

            allocate(steps, (op("multiply", v(count), c(8)),), validate)

        allocate(s, (c(4096), c(4096), c(4096), c(4096), c(24)), inspect)
        return v(result), s.position

    versioned_inspection_function, versioned_inspection_arguments = g.function(
        47, ("int64",) * 9, "int64", "Inspect versioned directory metadata and scoped page ownership.",
        inspect_versioned_ownership_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root directory format version, two or three.",
                              "Distinct packed complete external non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Nonnegative maximum index children.",
                              "Distinct 64-byte output receiving table count, head, manifest, outgoing root, "
                              "incoming root, ordinary-page count, directory-page count and descriptor count."),
        result_intention=("Validated ordinary-page count. Caller supplies complete external reservations, "
                          "holds a stable exclusive view, validates catalog semantics and discards outputs on "
                          "failure; directory page IDs and publication are separate."),
        return_argument_intention="Number of validated ordinary owned pages.")

    def collect_versioned_inspection_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, mode and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 9), a(args, 10))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        modes = op("add", op("equal", a(args, 8), c(0)), op("equal", a(args, 8), c(1)))
        s.require(op("equal", modes, c(1)), state, "bounds_exception")
        count = s.declare(g.call(versioned_inspection_function, versioned_inspection_arguments,
                                  (*(a(args, i) for i in range(8)), a(args, 9))),
                          "Validate versioned metadata and page ownership.")
        pages = s.declare(call(9, 14, a(args, 9), c(48)), "Read the number of directory pages.")
        ranges = s.declare(call(9, 14, a(args, 9), c(56)), "Read the number of bitmap descriptors.")
        s.require(op("equal", op("less", c((2**63 - 1) // 32), v(ranges)), c(0)),
                  state, "bounds_exception")
        s.require(op("equal", op("less", c((2**63 - 1) // 8), v(pages)), c(0)),
                  state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the directory-page output.")
        counting, collecting = s.branch(op("equal", a(args, 8), c(0)))
        counting.require(op("equal", v(length), c(0)), state, "bounds_exception")
        collecting.require(op("equal", v(length), op("multiply", v(pages), c(8))), state, "bounds_exception")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                counts, sequence = scratch
                head = call(9, 14, a(args, 9), c(8))
                actual = steps.declare(g.call(
                    scoped_directory_function, scoped_directory_arguments,
                    (a(args, 0), head, a(args, 3), a(args, 4), c(1), counts, a(args, 10), sequence)),
                    "Collect the stable directory page IDs.")
                steps.require(op("equal", v(actual), v(pages)), state, "bounds_exception")
                steps.require(op("equal", call(9, 14, counts, c(0)), v(pages)), state, "bounds_exception")
                steps.require(op("equal", call(9, 14, counts, c(8)), v(ranges)), state, "bounds_exception")
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped directory workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(collecting, (c(16), op("multiply", v(ranges), c(32))))
        return v(count), s.position

    g.function(
        48, ("int64",) * 11, "int64", "Inspect versioned ownership and collect directory page IDs.",
        collect_versioned_inspection_scoped,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Root directory format version, two or three.",
                              "Distinct packed complete external non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Nonnegative maximum index children.", "Zero to count or one to collect.",
                              "Distinct 64-byte metadata and ownership summary.",
                              "Distinct empty count-mode buffer or exact eight-byte-per-directory-page output."),
        result_intention=("Validated ordinary-page count. Caller supplies complete external reservations, holds "
                          "a stable exclusive view across passes, validates catalog semantics and discards "
                          "outputs on failure; no publication."),
        return_argument_intention="Number of validated ordinary owned pages.")

    def collect_inspected_directory(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 4))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        for index in (2, 3):
            s.require(op("less", c(0), a(args, index)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), c(64)), state, "bounds_exception")
        head = s.declare(call(9, 14, a(args, 1), c(8)), "Read the previously inspected directory head.")
        pages = s.declare(call(9, 14, a(args, 1), c(48)), "Read the previously inspected page count.")
        ranges = s.declare(call(9, 14, a(args, 1), c(56)), "Read the previously inspected descriptor count.")
        for value, maximum in ((v(pages), a(args, 2)), (v(ranges), a(args, 3))):
            s.require(op("less", c(0), value), state, "bounds_exception")
            s.require(op("equal", op("less", maximum, value), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", v(head), c(2)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", c((2**63 - 1) // 8), v(pages)), c(0)),
                  state, "bounds_exception")
        s.require(op("equal", op("less", c((2**63 - 1) // 32), v(ranges)), c(0)),
                  state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 4)), op("multiply", v(pages), c(8))),
                  state, "bounds_exception")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                counts, sequence = scratch
                actual = steps.declare(g.call(
                    scoped_directory_function, scoped_directory_arguments,
                    (a(args, 0), v(head), a(args, 2), a(args, 3), c(1), counts, a(args, 4), sequence)),
                    "Collect the directory pages from the inspected stable view.")
                steps.require(op("equal", v(actual), v(pages)), state, "bounds_exception")
                steps.require(op("equal", call(9, 14, counts, c(0)), v(pages)), state, "bounds_exception")
                steps.require(op("equal", call(9, 14, counts, c(8)), v(ranges)), state, "bounds_exception")
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped directory workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(16), op("multiply", v(ranges), c(32))))
        return v(pages), s.position

    g.function(
        49, ("int64",) * 5, "int64", "Collect directory pages from a previously validated ownership summary.",
        collect_inspected_directory,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct unchanged 64-byte summary returned by operation 47 for this view.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Distinct exact eight-byte-per-directory-page output."),
        result_intention=("Number of collected directory pages. This does not validate ownership: caller must "
                          "first successfully run operation 47 with complete reservations on the same view, "
                          "hold the exclusive view stable throughout, retain its unchanged summary, validate "
                          "catalog semantics separately and discard output on failure; no publication."),
        return_argument_intention="Number of collected directory pages.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:263.")
    prototype, definitions = g.prototype(("int64",) * 12, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 263,
                      "source": 0, "bundle_version": None})
    imports[68, 263] = function, definitions

    def plan_indexed_identities(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliased caller buffers before validation and planning.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 15, 16, 20, 21)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of planned automatic identities.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                summary, directory = scratch
                steps.edge(g.call(explicit_draft_function, explicit_draft_arguments,
                                  (*(a(args, index) for index in range(15)), summary)))
                steps.edge(call(18, 4, a(args, 0), c(1), directory))
                roots = [steps.declare(call(70, 4, directory, c(table)), "Locate a validated identity tree.")
                         for table in (2, 3, 8, 9)]
                steps.edge(g.assign(result, call(68, 263, a(args, 0), *(v(root) for root in roots),
                                                 *(a(args, index) for index in range(15, 22)))))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped identity workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(24), c(4096)))
        return v(result), s.position

    g.function(
        50, ("int64",) * 22, "int64", "Validate an indexed draft and plan graph identities.",
        plan_indexed_identities,
        parameter_intentions=("Active version-two write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Outgoing index root page ID.", "Distinct incoming index root page ID.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct unordered packed explicit node identities.",
                              "Distinct unordered packed signed explicit edge identities.",
                              "Nonnegative automatic node count.", "Nonnegative automatic edge count.",
                              "Nonnegative combined identity request limit.",
                              "Distinct exact automatic-node output buffer.",
                              "Distinct exact automatic-edge output buffer."),
        result_intention=("Number of planned identities. Caller supplies complete non-index reservations and "
                          "holds the exclusive view stable through staging. The plan reserves and publishes "
                          "nothing; discard both outputs on failure and validate explicit IDs during staging."),
        return_argument_intention="Number of planned automatic node and edge identities.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:264.")
    prototype, definitions = g.prototype(("int64",) * 6, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 264,
                      "source": 0, "bundle_version": None})
    imports[68, 264] = function, definitions

    def plan_indexed_node_ids(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliased caller buffers before validation and planning.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 15, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state, "bounds_exception")
        result = s.declare(c(0), "Return the number of planned automatic node identities.")

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                summary, directory = scratch
                steps.edge(g.call(explicit_draft_function, explicit_draft_arguments,
                                  (*(a(args, index) for index in range(15)), summary)))
                steps.edge(call(18, 4, a(args, 0), c(1), directory))
                root = steps.declare(call(70, 4, directory, c(2)), "Locate the validated node tree.")
                steps.edge(g.assign(result, call(68, 264, a(args, 0), v(root),
                                                 *(a(args, index) for index in range(15, 19)))))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped identity workspace.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(body, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, cleanup.block)))

        allocate(s, (c(24), c(4096)))
        return v(result), s.position

    g.function(
        51, ("int64",) * 19, "int64", "Validate an indexed draft and plan node identities.",
        plan_indexed_node_ids,
        parameter_intentions=("Active version-two write set bound to a stable exclusively locked cache.",
                              "Distinct packed complete non-index reservations.",
                              "Positive maximum directory pages.", "Positive maximum bitmap descriptors.",
                              "Positive maximum fixed-size file pages.", "Positive maximum ordinary owned pages.",
                              "Outgoing index root page ID.", "Distinct incoming index root page ID.",
                              "Nonnegative maximum index children.", "Nonnegative maximum scanned edges.",
                              "Catalog table count, either nine or ten.", "Nonnegative maximum records.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum total record bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct unordered packed explicit node identities.",
                              "Nonnegative automatic node count.", "Nonnegative identity request limit.",
                              "Distinct exact automatic-node output buffer."),
        result_intention=("Number of planned node identities. Caller supplies complete non-index reservations "
                          "and holds the exclusive view stable through staging. The plan reserves and publishes "
                          "nothing; discard output on failure and validate explicit IDs during staging."),
        return_argument_intention="Number of planned automatic node identities.")
    document = g.document()
    document["metadata"][0]["library_id"] = 77
    return document


if __name__ == "__main__":
    print_document(build())
