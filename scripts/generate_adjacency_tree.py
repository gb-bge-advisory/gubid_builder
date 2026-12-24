"""Generate experimental GUBID two-level adjacency tree operations."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


PAGE_SIZE = 4096


def build():
    g = Graph()
    imports = {}
    for library, operations in ((71, ((3, 2),)), (72, ((2, 1), (3, 2), (8, 3))),
                                (73, ((2, 1), (3, 2)))):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call experimental adjacency library {library}:{operation}.")
            prototype, arguments = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                              "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, arguments
    copy = g.node(K.EXTERNAL_FUNCTION, "Copy bytes between live byte buffers.")
    prototype, arguments = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                      "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = copy, arguments

    def c(value):
        return g.constant(value)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def read(buffer, offset):
        return g.native_call(6, 12, buffer, offset)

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
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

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

    def decode_child(steps, buffer, offset, intention):
        value = steps.declare(c(0), intention)
        for byte in range(7, -1, -1):
            steps.edge(g.assign(value, op("add", op("multiply", v(value), c(256)),
                                             read(buffer, op("add", offset, c(byte))))))
        return value

    def find_child_slot(steps, args, child, count, state):
        index = steps.declare(c(0), "Find the routed child in the supplied page sequence.")
        found = steps.declare(c(0), "Record when the routed child has been found.")
        loop = steps.loop(op("multiply", op("less", v(index), v(count)), op("equal", v(found), c(0))))
        candidate = decode_child(loop, a(args, 1), op("multiply", v(index), c(8)),
                                 "Decode the already validated supplied child ID.")
        match, no_match = loop.branch(op("equal", v(candidate), v(child)))
        match.edge(g.assign(found, c(1)))
        no_match.edge(g.assign(index, op("add", v(index), c(1))))
        steps.require(op("equal", v(found), c(1)), state)
        return index

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the complete supplied view before validating child pages.")
        for left in range(7):
            for right in range(left + 1, 7):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 7), c(0)), c(0)), state, "bounds_exception")
        count = s.declare(call(73, 2, a(args, 0)), "Validate the routing page and count its children.")
        s.require(op("equal", op("less", a(args, 7), v(count)), c(0)), state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), op("multiply", v(count), c(8))),
                  state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 2)), op("multiply", v(count), c(PAGE_SIZE))),
                  state, "bounds_exception")
        s.require(op("equal", g.native_call(6, 11, a(args, 3)), c(PAGE_SIZE)), state, "bounds_exception")
        key_size = s.declare(c(24), "Key size for the routing page direction.")
        incoming, _ = s.branch(op("equal", read(a(args, 0), c(8)), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        for index in (4, 5, 6):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), v(key_size)), state, "bounds_exception")
        total = s.declare(c(0), "Count the validated keys across all child leaves.")
        index = s.declare(c(0), "Index of the child currently being checked.")
        children = s.loop(op("less", v(index), v(count)))
        root_offset = children.declare(
            op("add", c(16), op("multiply", v(index), op("add", v(key_size), c(8)))),
            "Locate the separator in the already validated root.")
        expected = decode_child(children, a(args, 0), op("add", v(root_offset), v(key_size)),
                                "Decode the validated root's child page ID.")
        offset = children.declare(op("multiply", v(index), c(8)), "Locate its supplied child page ID.")
        children.require(op("less", read(a(args, 1), op("add", v(offset), c(7))), c(128)), state)
        supplied = decode_child(children, a(args, 1), v(offset),
                                "Decode the supplied little-endian child page ID.")
        children.require(op("equal", v(expected), v(supplied)), state)
        children.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                    a(args, 3), c(0), c(PAGE_SIZE)))
        leaf_count = children.declare(call(72, 2, a(args, 3)), "Validate the child leaf.")
        children.require(op("less", c(0), v(leaf_count)), state)
        children.require(op("equal", read(a(args, 0), c(8)), read(a(args, 3), c(8))), state)
        children.edge(g.native_call(6, 15, a(args, 0), v(root_offset),
                                    a(args, 4), c(0), v(key_size)))
        children.edge(call(72, 8, a(args, 3), c(0), a(args, 5)))
        children.require(op("equal", call(71, 3, a(args, 4), a(args, 5)), c(0)), state)
        has_previous, _ = children.branch(op("less", c(0), v(index)))
        has_previous.require(op("equal", call(71, 3, a(args, 6), a(args, 5)), c(-1)), state)
        children.edge(call(72, 8, a(args, 3), op("subtract", v(leaf_count), c(1)), a(args, 6)))
        children.edge(g.assign(total, op("add", v(total), v(leaf_count))))
        children.edge(g.assign(index, op("add", v(index), c(1))))
        return v(total), s.position

    common_intentions = ("Live 4096-byte canonical adjacency routing page.",
                         "Distinct buffer of child IDs in routing order, as little-endian int64 values.",
                         "Distinct buffer of 4096-byte leaf pages in routing order.",
                         "Distinct 4096-byte scratch buffer; may change even if validation fails.",
                         "Distinct key-sized scratch buffer for a routing separator.",
                         "Distinct key-sized scratch buffer for a leaf minimum.",
                         "Distinct key-sized scratch buffer for the previous leaf maximum.",
                         "Nonnegative maximum allowed child count.")
    validate_function, validate_args = g.function(
        1, ("int64",) * 8, "int64",
        "Validate a complete explicit two-level adjacency routing page and its leaf pages.", validate,
        parameter_intentions=common_intentions,
        result_intention="Total number of keys across valid leaves; inconsistency raises an error.",
        return_argument_intention="The validated total key count.")

    def contains(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep the query separate from source and mutable scratch buffers.")
        for index in range(7):
            s.require(op("equal", op("equal", a(args, 8), a(args, index)), c(0)), state, "bounds_exception")
        s.edge(g.call(validate_function, validate_args, tuple(a(args, index) for index in range(8))))
        child = s.declare(call(73, 3, a(args, 0), a(args, 8)),
                          "Route the canonical query to its child, or zero for an empty tree.")
        result = s.declare(c(0), "Report whether the selected leaf contains the exact key.")
        present, _ = s.branch(op("less", c(0), v(child)))
        count = present.declare(op("add", read(a(args, 0), c(10)),
                                   op("multiply", read(a(args, 0), c(11)), c(256))),
                                "Count the already validated child slots.")
        index = find_child_slot(present, args, child, count, state)
        present.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                   a(args, 3), c(0), c(PAGE_SIZE)))
        slot = present.declare(call(72, 3, a(args, 3), a(args, 8)),
                               "Locate the first leaf key not less than the query.")
        leaf_count = present.declare(call(72, 2, a(args, 3)), "Count the selected leaf's keys.")
        in_range, _ = present.branch(op("less", v(slot), v(leaf_count)))
        in_range.edge(call(72, 8, a(args, 3), v(slot), a(args, 4)))
        equal, _ = in_range.branch(op("equal", call(71, 3, a(args, 4), a(args, 8)), c(0)))
        equal.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(2, ("int64",) * 9, "int64",
               "Check exact key membership in a complete explicit two-level adjacency tree.", contains,
               parameter_intentions=common_intentions +
               ("Distinct live canonical query key matching the routing direction.",),
               result_intention="One if the key exists, otherwise zero; invalid views or keys raise an error.",
               return_argument_intention="Whether the complete supplied tree contains the key.")

    def lower_bound(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep query and output distinct from every source and scratch buffer.")
        for index in range(7):
            for other in (8, 9):
                s.require(op("equal", op("equal", a(args, other), a(args, index)), c(0)),
                          state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 8), a(args, 9)), c(0)), state, "bounds_exception")
        s.edge(g.call(validate_function, validate_args, tuple(a(args, index) for index in range(8))))
        key_size = s.declare(c(24), "Size of an output key for the routing direction.")
        incoming, _ = s.branch(op("equal", read(a(args, 0), c(8)), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        s.require(op("equal", g.native_call(6, 11, a(args, 9)), v(key_size)), state, "bounds_exception")
        child = s.declare(call(73, 3, a(args, 0), a(args, 8)),
                          "Route the canonical query, or return no key for an empty tree.")
        result = s.declare(c(0), "Report whether a qualifying key was copied.")
        present, _ = s.branch(op("less", c(0), v(child)))
        count = present.declare(op("add", read(a(args, 0), c(10)),
                                   op("multiply", read(a(args, 0), c(11)), c(256))),
                                "Count the already validated child slots.")
        index = find_child_slot(present, args, child, count, state)
        present.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                   a(args, 3), c(0), c(PAGE_SIZE)))
        slot = present.declare(call(72, 3, a(args, 3), a(args, 8)),
                               "Find the lower-bound slot in the routed leaf.")
        leaf_count = present.declare(call(72, 2, a(args, 3)), "Count the selected leaf's keys.")
        advance, _ = present.branch(op("equal", v(slot), v(leaf_count)))
        advance.edge(g.assign(index, op("add", v(index), c(1))))
        next_leaf, _ = advance.branch(op("less", v(index), v(count)))
        next_leaf.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                     a(args, 3), c(0), c(PAGE_SIZE)))
        next_leaf.edge(g.assign(slot, c(0)))
        available, _ = present.branch(op("less", v(index), v(count)))
        available.edge(call(72, 8, a(args, 3), v(slot), a(args, 9)))
        available.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(3, ("int64",) * 10, "int64",
               "Copy the first adjacency tree key not less than a query, if one exists.", lower_bound,
               parameter_intentions=common_intentions +
               ("Distinct live canonical query key matching the routing direction.",
                "Distinct key-sized output buffer, unchanged when no key is found."),
               result_intention="One if a key was copied, zero if none exists; invalid inputs raise an error.",
               return_argument_intention="Whether the output contains a qualifying key.")

    def page(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the query, output, and requested page capacity.")
        for index in range(7):
            for other in (8, 9):
                s.require(op("equal", op("equal", a(args, other), a(args, index)), c(0)),
                          state, "bounds_exception")
        s.require(op("equal", op("equal", a(args, 8), a(args, 9)), c(0)), state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 10), c(0)), c(0)), state, "bounds_exception")
        s.require(op("less", a(args, 10), c(2**63 - 1)), state, "bounds_exception")
        s.edge(g.call(validate_function, validate_args, tuple(a(args, index) for index in range(8))))
        key_size = s.declare(c(24), "Size of one key for the routing direction.")
        incoming, _ = s.branch(op("equal", read(a(args, 0), c(8)), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        capacity = s.declare(op("add", a(args, 10), c(1)), "Reserve one extra key as a continuation.")
        s.require(op("equal", op("less", op("divide", g.native_call(6, 11, a(args, 9)), v(key_size)),
                                 v(capacity)), c(0)), state, "bounds_exception")
        child = s.declare(call(73, 3, a(args, 0), a(args, 8)),
                          "Route the canonical inclusive lower bound.")
        written = s.declare(c(0), "Count keys copied to the output.")
        present, _ = s.branch(op("less", c(0), v(child)))
        count = present.declare(op("add", read(a(args, 0), c(10)),
                                   op("multiply", read(a(args, 0), c(11)), c(256))),
                                "Count the already validated child slots.")
        index = find_child_slot(present, args, child, count, state)
        present.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                   a(args, 3), c(0), c(PAGE_SIZE)))
        slot = present.declare(call(72, 3, a(args, 3), a(args, 8)),
                               "Find the lower-bound slot in the routed leaf.")
        leaf_count = present.declare(call(72, 2, a(args, 3)), "Count keys in the selected leaf.")
        leaves = present.loop(op("multiply", op("less", v(index), v(count)),
                                 op("less", v(written), v(capacity))))
        keys = leaves.loop(op("multiply", op("less", v(slot), v(leaf_count)),
                              op("less", v(written), v(capacity))))
        keys.edge(g.native_call(6, 15, a(args, 3), op("add", c(16), op("multiply", v(slot), v(key_size))),
                                a(args, 9), op("multiply", v(written), v(key_size)), v(key_size)))
        keys.edge(g.assign(slot, op("add", v(slot), c(1))))
        keys.edge(g.assign(written, op("add", v(written), c(1))))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        more, _ = leaves.branch(op("multiply", op("less", v(index), v(count)),
                                   op("less", v(written), v(capacity))))
        more.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(index), c(PAGE_SIZE)),
                                a(args, 3), c(0), c(PAGE_SIZE)))
        more.edge(g.assign(leaf_count, call(72, 2, a(args, 3))))
        more.edge(g.assign(slot, c(0)))
        return v(written), s.position

    g.function(4, ("int64",) * 11, "int64",
               "Copy an inclusive adjacency key page and one optional continuation key.", page,
               parameter_intentions=common_intentions +
               ("Distinct live canonical inclusive lower-bound query.",
                "Distinct output buffer large enough for limit plus one packed keys.",
                "Nonnegative requested page size, strictly less than the maximum int64."),
               result_intention="Number of keys copied, at most limit plus one; the extra key continues the scan.",
               return_argument_intention="Number of packed keys written to the output buffer.")
    document = g.document()
    document["metadata"][0]["library_id"] = 74
    return document


if __name__ == "__main__":
    print_document(build())
