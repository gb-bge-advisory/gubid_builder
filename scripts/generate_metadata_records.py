"""Generate a provisional codec for the singleton code metadata row."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


MAGIC = b"GUBIDM01"
SIZE = 40


def build():
    g = Graph()
    g.node(K.BUILTIN_FUNCTION, "Read an indexed aggregate field.", BUILTINS["aggregate_get"])
    for name in ("aggregate_get_value_argument", "aggregate_get_index_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    descriptor_type = g.node(K.AGGREGATE_TYPE, "One nullable metadata field and its presence flag.")
    for index in range(2):
        g.edge(descriptor_type, BUILTINS["int64_type"], 2, index)
    imports = {}
    for operation, count in ((14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[operation] = function, definitions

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

    def call(operation, *values):
        function, definitions = imports[operation]
        return g.call(function, definitions, values)

    def descriptor(flag, number):
        value = g.node(K.AGGREGATE_VALUE)
        g.edge(value, descriptor_type, 2, 0)
        g.edge(value, flag, 1, 1)
        g.edge(value, number, 1, 2)
        return value

    def field(variable, index):
        return g.call(BUILTINS["aggregate_get"],
                      (BUILTINS["aggregate_get_value_argument"], BUILTINS["aggregate_get_index_argument"]),
                      (v(variable), c(index)))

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

        def declare_descriptor(self, expression):
            variable = g.node(K.VARIABLE, "Nullable metadata field descriptor.")
            declaration = g.node(K.VARIABLE_DEFINITION)
            g.edge(variable, descriptor_type, 2, 0)
            g.edge(declaration, variable, 1, 0)
            g.edge(declaration, expression, 1, 1)
            self.edge(declaration)
            return variable

        def require(self, condition, state, exception):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def write(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check flags and canonical absent fields before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 6)), c(SIZE)), state, "bounds_exception")
        descriptors = [s.declare_descriptor(descriptor(a(args, 2 * i), a(args, 2 * i + 1)))
                       for i in range(3)]
        for i in range(3):
            flag, number = field(descriptors[i], 0), field(descriptors[i], 1)
            s.require(le(c(0), flag), state, "numeric_range_exception")
            s.require(le(flag, c(1)), state, "numeric_range_exception")
            absent, present = s.branch(eq(flag, c(0)))
            absent.require(eq(number, c(0)), state, "numeric_range_exception")
            if i == 2:
                present.require(op("less", c(0), number), state, "numeric_range_exception")
        s.edge(g.native_call(6, 14, a(args, 6), c(0), c(SIZE), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 6), c(index), c(byte)))
        for i in range(3):
            flag, number = field(descriptors[i], 0), field(descriptors[i], 1)
            s.edge(g.native_call(6, 13, a(args, 6), c(8 + i), flag))
            magnitude = s.declare(number, "Encode the signed value.")
            negative, _ = s.branch(op("less", number, c(0)))
            negative.edge(g.native_call(6, 13, a(args, 6), c(11 + i), c(1)))
            negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", number, c(1)))))
            s.edge(call(15, a(args, 6), c(16 + i * 8), v(magnitude)))
        return c(0), s.position

    g.function(1, ("int64",) * 7, "int64", "Encode singleton metadata with nullable signed fields.", write)

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed metadata records.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(SIZE)), state, "binary_format_exception")
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        for index in range(8, 14):
            s.require(le(g.native_call(6, 12, a(args, 0), c(index)), c(1)), state, "binary_format_exception")
        for index in (14, 15):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(0)), state, "binary_format_exception")
        for i in range(3):
            flag = g.native_call(6, 12, a(args, 0), c(8 + i))
            sign = g.native_call(6, 12, a(args, 0), c(11 + i))
            magnitude = s.declare(call(14, a(args, 0), c(16 + i * 8)), "Read the checked magnitude.")
            absent, present = s.branch(eq(flag, c(0)))
            absent.require(eq(sign, c(0)), state, "binary_format_exception")
            absent.require(eq(v(magnitude), c(0)), state, "binary_format_exception")
            if i == 2:
                present.require(eq(sign, c(0)), state, "binary_format_exception")
                present.require(op("less", c(0), v(magnitude)), state, "binary_format_exception")
        return c(0), s.position

    check_fn, check_args = g.function(2, ("int64",), "int64", "Validate singleton metadata.", validate)

    def read_flag(block, args, index):
        s = Steps(block)
        s.edge(g.call(check_fn, check_args, (a(args, 0),)))
        return g.native_call(6, 12, a(args, 0), c(8 + index)), s.position

    def read_value(block, args, index):
        s = Steps(block)
        s.edge(g.call(check_fn, check_args, (a(args, 0),)))
        result = s.declare(call(14, a(args, 0), c(16 + index * 8)), "Decode the signed field.")
        negative, _ = s.branch(eq(g.native_call(6, 12, a(args, 0), c(11 + index)), c(1)))
        negative.edge(g.assign(result, op("subtract", op("subtract", c(0), v(result)), c(1))))
        return v(result), s.position

    for index in range(3):
        g.function(3 + index, ("int64",), "int64", "Read a metadata presence flag.",
                   lambda block, args, index=index: read_flag(block, args, index))
        g.function(6 + index, ("int64",), "int64", "Read a metadata value, or zero when absent.",
                   lambda block, args, index=index: read_value(block, args, index))
    document = g.document()
    document["metadata"][0]["library_id"] = 36
    document["metadata"][0]["language_version"] = 14
    return document


if __name__ == "__main__":
    print_document(build())
