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
    document = g.document()
    document["metadata"][0]["library_id"] = 78
    return document


if __name__ == "__main__":
    print_document(build(), compact_rows=True)
