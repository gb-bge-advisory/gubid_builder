"""Generate bounded consistency checks for graph-phase input streams."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    reader = g.node(K.EXTERNAL_FUNCTION, "Read an unsigned catalog number.")
    prototype, reader_args = g.prototype(("int64", "int64"), "int64")
    g.edge(reader, prototype, 1, 0)
    g.imports.append({"local_node_id": reader, "library_id": 9, "external_id": 14,
                      "source": 0, "bundle_version": None})

    def c(number):
        return g.constant(number)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def read(handle, offset):
        return g.call(reader, reader_args, (handle, offset))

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

        def require(self, condition, state):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("binary_format_exception")), 1, 0)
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
        state = s.declare(c(0), "Check the entry and byte-work limits.")
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(c(0), a(args, 4)), state)
        nodes_length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure grouped node bytes.")
        edges_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure grouped edge bytes.")
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure ordered creation bytes.")
        s.require(le(v(nodes_length), a(args, 4)), state)
        s.require(le(v(edges_length), op("subtract", a(args, 4), v(nodes_length))), state)
        node_offset = s.declare(c(0), "Track grouped node bytes.")
        edge_offset = s.declare(c(0), "Track grouped edge bytes.")
        offset = s.declare(c(0), "Track the next ordered entry.")
        count = s.declare(c(0), "Count ordered entries.")
        entries = s.loop(op("less", v(offset), v(length)))
        entries.require(op("less", v(count), a(args, 3)), state)
        entries.require(le(c(16), op("subtract", v(length), v(offset))), state)
        family = entries.declare(read(a(args, 2), v(offset)), "Read the creation family.")
        size = entries.declare(read(a(args, 2), op("add", v(offset), c(8))), "Read the entry size.")
        entries.edge(g.assign(offset, op("add", v(offset), c(16))))
        entries.require(le(v(family), c(1)), state)
        entries.require(le(v(size), op("subtract", v(length), v(offset))), state)
        nodes, edges = entries.branch(eq(v(family), c(0)))

        def compare(steps, handle, group_length, group_offset):
            steps.require(le(v(size), op("subtract", v(group_length), v(group_offset))), state)
            index = steps.declare(c(0), "Compare the next grouped byte.")
            loop = steps.loop(op("less", v(index), v(size)))
            expected = g.native_call(6, 12, handle, op("add", v(group_offset), v(index)))
            actual = g.native_call(6, 12, a(args, 2), op("add", v(offset), v(index)))
            loop.require(eq(expected, actual), state)
            loop.edge(g.assign(index, op("add", v(index), c(1))))
            steps.edge(g.assign(group_offset, op("add", v(group_offset), v(size))))

        nodes.require(le(c(16), v(size)), state)
        compare(nodes, a(args, 0), nodes_length, node_offset)
        edges.require(eq(v(size), c(56)), state)
        compare(edges, a(args, 1), edges_length, edge_offset)
        entries.edge(g.assign(offset, op("add", v(offset), v(size))))
        entries.edge(g.assign(count, op("add", v(count), c(1))))
        s.require(eq(v(node_offset), v(nodes_length)), state)
        s.require(eq(v(edge_offset), v(edges_length)), state)
        return v(count), s.position

    g.function(
        1, ("int64",) * 5, "int64", "Verify ordered and grouped graph creation streams.", validate,
        parameter_intentions=("Stable grouped logical node creation buffer.",
                              "Stable grouped logical edge creation buffer.",
                              "Stable ordered creation buffer with family and length prefixes.",
                              "Nonnegative maximum ordered entries.",
                              "Nonnegative maximum total grouped bytes compared."),
        result_intention=("Number of ordered entries. The grouped buffers exactly match their entries in order. "
                          "This checks framing and equality, not graph semantics or record validity."),
        return_argument_intention="Number of matching creation entries.")

    writer = g.node(K.EXTERNAL_FUNCTION, "Write an unsigned catalog number.")
    prototype, writer_args = g.prototype(("int64", "int64", "int64"), "int64")
    g.edge(writer, prototype, 1, 0)
    g.imports.append({"local_node_id": writer, "library_id": 9, "external_id": 15,
                      "source": 0, "bundle_version": None})

    def write(handle, offset, number):
        return g.call(writer, writer_args, (handle, offset, number))

    def resolve_aliases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct input and output buffers.")
        s.require(le(c(0), a(args, 2)), state)
        for left in (0, 1, 3):
            for right in (0, 1, 3):
                if left < right:
                    s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        binding_bytes = s.declare(g.native_call(6, 11, a(args, 0)), "Measure alias bindings.")
        request_bytes = s.declare(g.native_call(6, 11, a(args, 1)), "Measure requested aliases.")
        s.require(eq(op("remainder", v(binding_bytes), c(24)), c(0)), state)
        s.require(eq(op("remainder", v(request_bytes), c(8)), c(0)), state)
        bindings = s.declare(op("divide", v(binding_bytes), c(24)), "Count alias bindings.")
        requests = s.declare(op("divide", v(request_bytes), c(8)), "Count requested aliases.")
        s.require(le(v(bindings), a(args, 2)), state)
        s.require(le(v(requests), op("subtract", a(args, 2), v(bindings))), state)
        s.require(le(v(requests), c((2**63 - 1) // 16)), state)
        s.require(eq(g.native_call(6, 11, a(args, 3)), op("multiply", v(requests), c(16))), state)
        index = s.declare(c(0), "Validate every distinct alias binding.")
        scan = s.loop(op("less", v(index), v(bindings)))
        offset = scan.declare(op("multiply", v(index), c(24)), "Locate the alias binding.")
        token = scan.declare(read(a(args, 0), v(offset)), "Read the positive alias token.")
        scan.require(op("less", c(0), v(token)), state)
        sign = scan.declare(read(a(args, 0), op("add", v(offset), c(8))), "Read the sign.")
        scan.require(le(v(sign), c(1)), state)
        scan.edge(read(a(args, 0), op("add", v(offset), c(16))))
        previous = scan.declare(c(0), "Reject earlier bindings for the same token.")
        duplicates = scan.loop(op("less", v(previous), v(index)))
        duplicates.require(eq(eq(v(token), read(a(args, 0), op("multiply", v(previous), c(24)))), c(0)), state)
        duplicates.edge(g.assign(previous, op("add", v(previous), c(1))))
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(g.assign(index, c(0)))
        fill = s.loop(op("less", v(index), v(requests)))
        requested = fill.declare(read(a(args, 1), op("multiply", v(index), c(8))), "Read the requested token.")
        fill.require(op("less", c(0), v(requested)), state)
        position = fill.declare(c(0), "Find its binding.")
        found = fill.declare(c(0), "Record whether the token was found.")
        search = fill.loop(op("multiply", op("less", v(position), v(bindings)), eq(v(found), c(0))))
        binding_offset = search.declare(op("multiply", v(position), c(24)), "Locate the candidate binding.")
        match, _ = search.branch(eq(v(requested), read(a(args, 0), v(binding_offset))))
        target_offset = match.declare(op("multiply", v(index), c(16)), "Locate the resolved signed ID.")
        match.edge(write(a(args, 3), v(target_offset), read(a(args, 0), op("add", v(binding_offset), c(8)))))
        match.edge(write(a(args, 3), op("add", v(target_offset), c(8)),
                         read(a(args, 0), op("add", v(binding_offset), c(16)))))
        match.edge(g.assign(found, c(1)))
        search.edge(g.assign(position, op("add", v(position), c(1))))
        fill.require(eq(v(found), c(1)), state)
        fill.edge(g.assign(index, op("add", v(index), c(1))))
        return v(requests), s.position

    g.function(
        2, ("int64",) * 4, "int64", "Resolve bounded numeric graph alias references.", resolve_aliases,
        parameter_intentions=("Distinct packed bindings of positive token, sign and complemented magnitude.",
                              "Packed positive tokens to resolve in input order; repetitions are allowed.",
                              "Nonnegative limit on bindings plus requested tokens.",
                              "Distinct output sized to sixteen bytes per requested token."),
        result_intention=("Number of resolved tokens. Binding tokens must be distinct, signs zero or one and "
                          "every request present. Output is a sequence of sign and complemented magnitude pairs. "
                          "Discard output on failure. This does not validate graph semantics or reserve IDs."),
        return_argument_intention="Number of resolved alias references.")

    def resolve_sorted_aliases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct input and output buffers.")
        s.require(le(c(0), a(args, 2)), state)
        for left in (0, 1, 3):
            for right in (0, 1, 3):
                if left < right:
                    s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        binding_bytes = s.declare(g.native_call(6, 11, a(args, 0)), "Measure sorted alias bindings.")
        request_bytes = s.declare(g.native_call(6, 11, a(args, 1)), "Measure requested aliases.")
        s.require(eq(op("remainder", v(binding_bytes), c(24)), c(0)), state)
        s.require(eq(op("remainder", v(request_bytes), c(8)), c(0)), state)
        bindings = s.declare(op("divide", v(binding_bytes), c(24)), "Count alias bindings.")
        requests = s.declare(op("divide", v(request_bytes), c(8)), "Count requested aliases.")
        s.require(le(v(bindings), a(args, 2)), state)
        s.require(le(v(requests), op("subtract", a(args, 2), v(bindings))), state)
        s.require(le(v(requests), c((2**63 - 1) // 16)), state)
        s.require(eq(g.native_call(6, 11, a(args, 3)), op("multiply", v(requests), c(16))), state)
        index = s.declare(c(0), "Validate bindings in strictly increasing token order.")
        previous = s.declare(c(0), "Track the previous positive token.")
        scan = s.loop(op("less", v(index), v(bindings)))
        offset = scan.declare(op("multiply", v(index), c(24)), "Locate the alias binding.")
        token = scan.declare(read(a(args, 0), v(offset)), "Read the positive alias token.")
        scan.require(op("less", v(previous), v(token)), state)
        sign = scan.declare(read(a(args, 0), op("add", v(offset), c(8))), "Read the sign.")
        scan.require(le(v(sign), c(1)), state)
        scan.edge(read(a(args, 0), op("add", v(offset), c(16))))
        scan.edge(g.assign(previous, v(token)))
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(g.assign(index, c(0)))
        fill = s.loop(op("less", v(index), v(requests)))
        requested = fill.declare(read(a(args, 1), op("multiply", v(index), c(8))), "Read the requested token.")
        fill.require(op("less", c(0), v(requested)), state)
        lower = fill.declare(c(0), "Track the inclusive binary-search bound.")
        upper = fill.declare(v(bindings), "Track the exclusive binary-search bound.")
        search = fill.loop(op("less", v(lower), v(upper)))
        middle = search.declare(op("add", v(lower), op("divide", op("subtract", v(upper), v(lower)), c(2))),
                                "Locate the midpoint without overflowing.")
        candidate = search.declare(read(a(args, 0), op("multiply", v(middle), c(24))), "Read the candidate token.")
        before, after = search.branch(op("less", v(candidate), v(requested)))
        before.edge(g.assign(lower, op("add", v(middle), c(1))))
        after.edge(g.assign(upper, v(middle)))
        found = fill.declare(c(0), "Record whether the requested token exists.")
        in_range, _ = fill.branch(op("less", v(lower), v(bindings)))
        binding_offset = in_range.declare(op("multiply", v(lower), c(24)), "Locate the candidate binding.")
        match, _ = in_range.branch(eq(v(requested), read(a(args, 0), v(binding_offset))))
        target_offset = match.declare(op("multiply", v(index), c(16)), "Locate the resolved signed ID.")
        match.edge(write(a(args, 3), v(target_offset), read(a(args, 0), op("add", v(binding_offset), c(8)))))
        match.edge(write(a(args, 3), op("add", v(target_offset), c(8)),
                         read(a(args, 0), op("add", v(binding_offset), c(16)))))
        match.edge(g.assign(found, c(1)))
        fill.require(eq(v(found), c(1)), state)
        fill.edge(g.assign(index, op("add", v(index), c(1))))
        return v(requests), s.position

    sorted_function, sorted_args = g.function(
        3, ("int64",) * 4, "int64", "Resolve sorted numeric graph alias references.", resolve_sorted_aliases,
        parameter_intentions=("Distinct packed bindings of strictly increasing positive token, sign and complemented magnitude.",
                              "Packed positive tokens to resolve in input order; repetitions are allowed.",
                              "Nonnegative limit on bindings plus requested tokens.",
                              "Distinct output sized to sixteen bytes per requested token."),
        result_intention=("Number of resolved tokens. Signs must be zero or one and every request present. "
                          "Output is a sequence of sign and complemented magnitude pairs. Discard output on failure. "
                          "This does not validate graph semantics or reserve IDs."),
        return_argument_intention="Number of resolved alias references.")

    def resolve_graph_aliases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared limit and all distinct buffers.")
        s.require(le(c(0), a(args, 6)), state)
        for left in range(6):
            for right in range(left + 1, 6):
                s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        remaining = s.declare(a(args, 6), "Track the remaining combined binding and request budget.")
        for index, width in ((0, 24), (1, 8), (3, 24), (4, 8)):
            size = s.declare(g.native_call(6, 11, a(args, index)), "Measure a packed alias stream.")
            s.require(eq(op("remainder", v(size), c(width)), c(0)), state)
            count = s.declare(op("divide", v(size), c(width)), "Count entries in the stream.")
            s.require(le(v(count), v(remaining)), state)
            s.edge(g.assign(remaining, op("subtract", v(remaining), v(count))))
        nodes = s.declare(g.call(sorted_function, sorted_args, (a(args, 0), a(args, 1), a(args, 6), a(args, 2))),
                          "Resolve node alias requests.")
        edges = s.declare(g.call(sorted_function, sorted_args, (a(args, 3), a(args, 4), a(args, 6), a(args, 5))),
                          "Resolve edge alias requests.")
        return op("add", v(nodes), v(edges)), s.position

    g.function(
        4, ("int64",) * 7, "int64", "Resolve separate sorted node and edge alias namespaces.", resolve_graph_aliases,
        parameter_intentions=("Packed sorted node token and signed-ID bindings.",
                              "Packed node tokens requested in input order.",
                              "Node signed-ID output sized to sixteen bytes per request.",
                              "Packed sorted edge token and signed-ID bindings.",
                              "Packed edge tokens requested in input order.",
                              "Edge signed-ID output sized to sixteen bytes per request.",
                              "Nonnegative limit on both namespaces' bindings plus requests."),
        result_intention=("Total node and edge requests resolved. All six byte buffers must be distinct. "
                          "Bindings and requests follow operation 3. Discard both outputs on any failure. "
                          "This does not validate graph semantics or reserve IDs."),
        return_argument_intention="Total number of resolved graph alias references.")
    document = g.document()
    document["metadata"][0]["library_id"] = 78
    return document


if __name__ == "__main__":
    print_document(build(), compact_rows=True)
