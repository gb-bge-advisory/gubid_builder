"""Generate provisional codecs for numeric-ID graph node and edge records."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


NODE_MAGIC = b"GUBIDN01"
EDGE_MAGIC = b"GUBIDE01"
NODE_HEADER = 32
EDGE_SIZE = 56


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for operation, count in ((14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[operation] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Validate a UTF-8 byte-buffer range.")
    prototype, definitions = g.prototype(("int64",) * 3, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 28,
                      "external_id": 1, "source": 0, "bundle_version": None})
    utf8_fn, utf8_args = function, definitions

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

    def call(operation, *values):
        function, definitions = imports[operation]
        return g.call(function, definitions, values)

    def field(buffer, offset):
        return call(14, buffer, c(offset))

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

    def signed_write(s, output, sign_offset, magnitude_offset, number):
        magnitude = s.declare(number, "Encode a signed integer without overflowing at INT64_MIN.")
        negative, _ = s.branch(op("less", number, c(0)))
        negative.edge(g.native_call(6, 13, output, c(sign_offset), c(1)))
        negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", number, c(1)))))
        s.edge(call(15, output, c(magnitude_offset), v(magnitude)))

    def signed_read(s, buffer, sign_offset, magnitude_offset):
        result = s.declare(field(buffer, magnitude_offset), "Read the signed magnitude.")
        negative, _ = s.branch(eq(g.native_call(6, 12, buffer, c(sign_offset)), c(1)))
        negative.edge(g.assign(result, op("subtract", op("subtract", c(0), v(result)), c(1))))
        return v(result)

    def check_common(s, buffer, magic, size, state, signs):
        length = s.declare(g.native_call(6, 11, buffer), "Measure the record.")
        s.require(le(c(size), v(length)), state, "binary_format_exception")
        for index, byte in enumerate(magic):
            s.require(eq(g.native_call(6, 12, buffer, c(index)), c(byte)), state, "binary_format_exception")
        for index in range(8, 16):
            byte = g.native_call(6, 12, buffer, c(index))
            s.require(le(byte, c(1)) if index in signs else eq(byte, c(0)),
                      state, "binary_format_exception")
        return length

    def validate_node(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed node records.")
        length = check_common(s, a(args, 0), NODE_MAGIC, NODE_HEADER, state, (8, 9))
        s.edge(field(a(args, 0), 16))
        text_length = s.declare(field(a(args, 0), 24), "Read the intention byte length.")
        s.require(eq(v(text_length), op("subtract", v(length), c(NODE_HEADER))),
                  state, "binary_format_exception")
        return v(text_length), s.position

    node_fn, node_args = g.function(2, ("int64",), "int64",
                                    "Validate a node record and return its intention byte length.", validate_node)

    def write_node(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node and buffers before writing.")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), c(1)), state, "bounds_exception")
        s.require(different(a(args, 2), a(args, 5)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the intention source.")
        target_size = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the record buffer.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(source_size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(source_size), a(args, 3))), state, "bounds_exception")
        s.require(le(c(NODE_HEADER), v(target_size)), state, "bounds_exception")
        s.require(eq(a(args, 4), op("subtract", v(target_size), c(NODE_HEADER))), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 5), c(0), c(NODE_HEADER), c(0)))
        for index, byte in enumerate(NODE_MAGIC):
            s.edge(g.native_call(6, 13, a(args, 5), c(index), c(byte)))
        signed_write(s, a(args, 5), 8, 16, a(args, 0))
        s.edge(g.native_call(6, 13, a(args, 5), c(9), a(args, 1)))
        s.edge(call(15, a(args, 5), c(24), a(args, 4)))
        s.edge(g.native_call(6, 15, a(args, 2), a(args, 3), a(args, 5), c(NODE_HEADER), a(args, 4)))
        return c(0), s.position

    write_node_fn, write_node_args = g.function(
        1, ("int64",) * 6, "int64", "Encode a node record and its intention bytes.", write_node)

    def node_kind(block, args):
        s = Steps(block)
        s.edge(g.call(node_fn, node_args, (a(args, 0),)))
        return signed_read(s, a(args, 0), 8, 16), s.position

    g.function(3, ("int64",), "int64", "Read a node kind.", node_kind)

    def node_active(block, args):
        s = Steps(block)
        s.edge(g.call(node_fn, node_args, (a(args, 0),)))
        return g.native_call(6, 12, a(args, 0), c(9)), s.position

    g.function(4, ("int64",), "int64", "Read a node activation flag.", node_active)

    def node_copy(block, args):
        s = Steps(block)
        length = s.declare(g.call(node_fn, node_args, (a(args, 0),)), "Validate the node.")
        s.require(different(a(args, 0), a(args, 2)), length, "bounds_exception")
        s.require(le(c(0), a(args, 1)), length, "bounds_exception")
        s.require(le(a(args, 1), v(length)), length, "bounds_exception")
        s.require(le(c(0), a(args, 4)), length, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(length), a(args, 1))), length, "bounds_exception")
        target = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the destination.")
        s.require(le(c(0), a(args, 3)), length, "bounds_exception")
        s.require(le(a(args, 3), v(target)), length, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(target), a(args, 3))), length, "bounds_exception")
        s.edge(g.native_call(6, 15, a(args, 0), op("add", c(NODE_HEADER), a(args, 1)),
                             a(args, 2), a(args, 3), a(args, 4)))
        return a(args, 4), s.position

    g.function(5, ("int64",) * 5, "int64", "Copy a checked slice of a node intention.", node_copy)

    def edge_constraints(s, source, target, kind, state, exception):
        s.require(le(c(0), source), state, exception)
        s.require(op("less", c(0), target), state, exception)
        s.require(le(c(1), kind), state, exception)
        s.require(le(kind, c(2)), state, exception)
        root, _ = s.branch(eq(source, c(0)))
        root.require(eq(kind, c(1)), state, exception)

    def validate_edge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed edge records.")
        length = check_common(s, a(args, 0), EDGE_MAGIC, EDGE_SIZE, state, (8, 9))
        s.require(eq(v(length), c(EDGE_SIZE)), state, "binary_format_exception")
        s.edge(field(a(args, 0), 16))
        source = s.declare(field(a(args, 0), 24), "Read the source ID.")
        target = s.declare(field(a(args, 0), 32), "Read the target ID.")
        kind = s.declare(field(a(args, 0), 40), "Read the edge kind.")
        s.edge(field(a(args, 0), 48))
        edge_constraints(s, v(source), v(target), v(kind), state, "binary_format_exception")
        return c(0), s.position

    edge_fn, edge_args = g.function(7, ("int64",), "int64", "Validate an edge record.", validate_edge)

    def write_edge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate edge fields before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 5)), c(EDGE_SIZE)), state, "bounds_exception")
        edge_constraints(s, a(args, 1), a(args, 2), a(args, 3), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 5), c(0), c(EDGE_SIZE), c(0)))
        for index, byte in enumerate(EDGE_MAGIC):
            s.edge(g.native_call(6, 13, a(args, 5), c(index), c(byte)))
        signed_write(s, a(args, 5), 8, 16, a(args, 0))
        signed_write(s, a(args, 5), 9, 48, a(args, 4))
        for offset, index in ((24, 1), (32, 2), (40, 3)):
            s.edge(call(15, a(args, 5), c(offset), a(args, index)))
        return c(0), s.position

    g.function(6, ("int64",) * 6, "int64", "Encode an edge record.", write_edge)

    def edge_read(block, args, index):
        s = Steps(block)
        s.edge(g.call(edge_fn, edge_args, (a(args, 0),)))
        result = (signed_read(s, a(args, 0), 8, 16) if index == 0 else
                  signed_read(s, a(args, 0), 9, 48) if index == 4 else
                  field(a(args, 0), (0, 24, 32, 40)[index]))
        return result, s.position

    for index, label in enumerate(("ID", "source ID", "target ID", "kind", "position")):
        g.function(8 + index, ("int64",), "int64", f"Read an edge {label}.",
                   lambda block, args, index=index: edge_read(block, args, index))

    def validate_node_text(block, args):
        s = Steps(block)
        length = s.declare(g.call(node_fn, node_args, (a(args, 0),)), "Validate the node structure.")
        return g.call(utf8_fn, utf8_args, (a(args, 0), c(NODE_HEADER), v(length))), s.position

    g.function(13, ("int64",), "int64", "Validate node intention UTF-8 and return its scalar count.",
               validate_node_text)

    def write_node_text(block, args):
        s = Steps(block)
        s.edge(g.call(utf8_fn, utf8_args, (a(args, 2), a(args, 3), a(args, 4))))
        return g.call(write_node_fn, write_node_args, tuple(a(args, i) for i in range(6))), s.position

    g.function(14, ("int64",) * 6, "int64", "Encode a node after validating intention UTF-8.",
               write_node_text)
    document = g.document()
    document["metadata"][0]["library_id"] = 27
    return document


if __name__ == "__main__":
    print_document(build())
