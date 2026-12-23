"""Generate codecs for integer, UTF-8 text and byte code-table constants."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


INTEGER_MAGIC = b"GUBIDI01"
TEXT_MAGIC = b"GUBIDT01"
BYTES_MAGIC = b"GUBIDB01"
INTEGER_SIZE = 24
TEXT_HEADER = 16


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in ((9, ((14, 2), (15, 3))), (28, ((1, 3),))):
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

    def magic_write(s, buffer, magic):
        for index, byte in enumerate(magic):
            s.edge(g.native_call(6, 13, buffer, c(index), c(byte)))

    def magic_check(s, buffer, magic, state):
        for index, byte in enumerate(magic):
            s.require(eq(g.native_call(6, 12, buffer, c(index)), c(byte)), state, "binary_format_exception")

    def write_integer(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the fixed-size output before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(INTEGER_SIZE)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 1), c(0), c(INTEGER_SIZE), c(0)))
        magic_write(s, a(args, 1), INTEGER_MAGIC)
        magnitude = s.declare(a(args, 0), "Encode all signed int64 values.")
        negative, _ = s.branch(op("less", a(args, 0), c(0)))
        negative.edge(g.native_call(6, 13, a(args, 1), c(8), c(1)))
        negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", a(args, 0), c(1)))))
        s.edge(call(9, 15, a(args, 1), c(16), v(magnitude)))
        return c(0), s.position

    g.function(1, ("int64",) * 2, "int64", "Encode a signed integer constant.", write_integer)

    def read_integer(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the integer record.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(INTEGER_SIZE)), state, "binary_format_exception")
        magic_check(s, a(args, 0), INTEGER_MAGIC, state)
        sign = s.declare(g.native_call(6, 12, a(args, 0), c(8)), "Read the sign.")
        s.require(le(v(sign), c(1)), state, "binary_format_exception")
        for index in range(9, 16):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(0)),
                      state, "binary_format_exception")
        result = s.declare(call(9, 14, a(args, 0), c(16)), "Read the magnitude.")
        negative, _ = s.branch(eq(v(sign), c(1)))
        negative.edge(g.assign(result, op("subtract", op("subtract", c(0), v(result)), c(1))))
        return v(result), s.position

    g.function(2, ("int64",), "int64", "Validate and decode a signed integer constant.", read_integer)

    def text_check(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the text record and UTF-8.")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the record.")
        s.require(le(c(TEXT_HEADER), v(size)), state, "binary_format_exception")
        magic_check(s, a(args, 0), TEXT_MAGIC, state)
        length = s.declare(call(9, 14, a(args, 0), c(8)), "Read the text byte length.")
        s.require(eq(v(length), op("subtract", v(size), c(TEXT_HEADER))), state, "binary_format_exception")
        return call(28, 1, a(args, 0), c(TEXT_HEADER), v(length)), s.position

    text_fn, text_args = g.function(
        4, ("int64",), "int64", "Validate a UTF-8 text constant and count scalar values.", text_check)

    def write_text(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate source, text and destination before writing.")
        s.require(different(a(args, 0), a(args, 3)), state, "bounds_exception")
        s.edge(call(28, 1, a(args, 0), a(args, 1), a(args, 2)))
        target = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the destination.")
        s.require(le(c(TEXT_HEADER), v(target)), state, "bounds_exception")
        s.require(eq(a(args, 2), op("subtract", v(target), c(TEXT_HEADER))), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 3), c(0), c(TEXT_HEADER), c(0)))
        magic_write(s, a(args, 3), TEXT_MAGIC)
        s.edge(call(9, 15, a(args, 3), c(8), a(args, 2)))
        s.edge(g.native_call(6, 15, a(args, 0), a(args, 1), a(args, 3), c(TEXT_HEADER), a(args, 2)))
        return c(0), s.position

    g.function(3, ("int64",) * 4, "int64", "Encode a checked UTF-8 text constant.", write_text)

    def text_length(block, args):
        s = Steps(block)
        s.edge(g.call(text_fn, text_args, (a(args, 0),)))
        return call(9, 14, a(args, 0), c(8)), s.position

    g.function(5, ("int64",), "int64", "Return the text constant's byte length.", text_length)

    def text_copy(block, args):
        s = Steps(block)
        state = s.declare(g.call(text_fn, text_args, (a(args, 0),)), "Validate the text record.")
        length = s.declare(call(9, 14, a(args, 0), c(8)), "Read its byte length.")
        s.require(different(a(args, 0), a(args, 2)), state, "bounds_exception")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), v(length)), state, "bounds_exception")
        s.require(le(c(0), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(length), a(args, 1))), state, "bounds_exception")
        target = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the destination.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(target)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(target), a(args, 3))), state, "bounds_exception")
        s.edge(g.native_call(6, 15, a(args, 0), op("add", c(TEXT_HEADER), a(args, 1)),
                             a(args, 2), a(args, 3), a(args, 4)))
        return a(args, 4), s.position

    g.function(6, ("int64",) * 5, "int64", "Copy a checked slice of a text constant's bytes.", text_copy)

    def bytes_check(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the byte constant record.")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the record.")
        s.require(le(c(TEXT_HEADER), v(size)), state, "binary_format_exception")
        magic_check(s, a(args, 0), BYTES_MAGIC, state)
        length = s.declare(call(9, 14, a(args, 0), c(8)), "Read the byte length.")
        s.require(eq(v(length), op("subtract", v(size), c(TEXT_HEADER))), state, "binary_format_exception")
        return v(length), s.position

    bytes_fn, bytes_args = g.function(
        8, ("int64",), "int64", "Validate a byte constant and return its length.", bytes_check)

    def write_bytes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate source and destination before writing.")
        s.require(different(a(args, 0), a(args, 3)), state, "bounds_exception")
        source = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the source.")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), v(source)), state, "bounds_exception")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), op("subtract", v(source), a(args, 1))), state, "bounds_exception")
        target = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the destination.")
        s.require(le(c(TEXT_HEADER), v(target)), state, "bounds_exception")
        s.require(eq(a(args, 2), op("subtract", v(target), c(TEXT_HEADER))), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 3), c(0), c(TEXT_HEADER), c(0)))
        magic_write(s, a(args, 3), BYTES_MAGIC)
        s.edge(call(9, 15, a(args, 3), c(8), a(args, 2)))
        s.edge(g.native_call(6, 15, a(args, 0), a(args, 1), a(args, 3), c(TEXT_HEADER), a(args, 2)))
        return c(0), s.position

    g.function(7, ("int64",) * 4, "int64", "Encode a byte constant.", write_bytes)

    def bytes_copy(block, args):
        s = Steps(block)
        length = s.declare(g.call(bytes_fn, bytes_args, (a(args, 0),)), "Validate the byte record.")
        state = s.declare(c(0), "Validate the copy before writing.")
        s.require(different(a(args, 0), a(args, 2)), state, "bounds_exception")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), v(length)), state, "bounds_exception")
        s.require(le(c(0), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(length), a(args, 1))), state, "bounds_exception")
        target = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the destination.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(target)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(target), a(args, 3))), state, "bounds_exception")
        s.edge(g.native_call(6, 15, a(args, 0), op("add", c(TEXT_HEADER), a(args, 1)),
                             a(args, 2), a(args, 3), a(args, 4)))
        return a(args, 4), s.position

    g.function(9, ("int64",) * 5, "int64", "Copy a checked slice of a byte constant.", bytes_copy)
    document = g.document()
    document["metadata"][0]["library_id"] = 32
    return document


if __name__ == "__main__":
    print_document(build())
