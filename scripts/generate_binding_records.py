"""Generate provisional codecs for public exports and library imports."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


EXPORT_MAGIC = b"GUBIDP01"
IMPORT_MAGIC = b"GUBIDL01"
EXPORT_SIZE = 24
IMPORT_SIZE = 40


def build():
    g = Graph()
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

    def initialize(s, output, size, magic):
        s.edge(g.native_call(6, 14, output, c(0), c(size), c(0)))
        for index, byte in enumerate(magic):
            s.edge(g.native_call(6, 13, output, c(index), c(byte)))

    def header(s, record, size, magic, state):
        s.require(eq(g.native_call(6, 11, record), c(size)), state, "binary_format_exception")
        for index, byte in enumerate(magic):
            s.require(eq(g.native_call(6, 12, record, c(index)), c(byte)), state, "binary_format_exception")
        for index in range(10, 16):
            s.require(eq(g.native_call(6, 12, record, c(index)), c(0)), state, "binary_format_exception")

    def write_export(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the nullable external ID before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(EXPORT_SIZE)), state, "bounds_exception")
        s.require(le(c(0), a(args, 0)), state, "numeric_range_exception")
        s.require(le(a(args, 0), c(1)), state, "numeric_range_exception")
        absent, _ = s.branch(eq(a(args, 0), c(0)))
        absent.require(eq(a(args, 1), c(0)), state, "numeric_range_exception")
        initialize(s, a(args, 2), EXPORT_SIZE, EXPORT_MAGIC)
        s.edge(g.native_call(6, 13, a(args, 2), c(8), a(args, 0)))
        magnitude = s.declare(a(args, 1), "Encode the signed external ID.")
        negative, _ = s.branch(op("less", a(args, 1), c(0)))
        negative.edge(g.native_call(6, 13, a(args, 2), c(9), c(1)))
        negative.edge(g.assign(magnitude, op("subtract", c(0), op("add", a(args, 1), c(1)))))
        s.edge(call(15, a(args, 2), c(16), v(magnitude)))
        return c(0), s.position

    g.function(1, ("int64",) * 3, "int64", "Encode a nullable export external ID.", write_export)

    def validate_export(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed export records.")
        header(s, a(args, 0), EXPORT_SIZE, EXPORT_MAGIC, state)
        flag = s.declare(g.native_call(6, 12, a(args, 0), c(8)), "Read the presence flag.")
        sign = s.declare(g.native_call(6, 12, a(args, 0), c(9)), "Read the sign.")
        s.require(le(v(flag), c(1)), state, "binary_format_exception")
        s.require(le(v(sign), c(1)), state, "binary_format_exception")
        magnitude = s.declare(call(14, a(args, 0), c(16)), "Read the checked magnitude.")
        absent, _ = s.branch(eq(v(flag), c(0)))
        absent.require(eq(v(sign), c(0)), state, "binary_format_exception")
        absent.require(eq(v(magnitude), c(0)), state, "binary_format_exception")
        return c(0), s.position

    export_fn, export_args = g.function(2, ("int64",), "int64", "Validate an export record.", validate_export)

    def export_flag(block, args):
        s = Steps(block)
        s.edge(g.call(export_fn, export_args, (a(args, 0),)))
        return g.native_call(6, 12, a(args, 0), c(8)), s.position

    g.function(3, ("int64",), "int64", "Read the export external-ID presence flag.", export_flag)

    def export_value(block, args):
        s = Steps(block)
        s.edge(g.call(export_fn, export_args, (a(args, 0),)))
        result = s.declare(call(14, a(args, 0), c(16)), "Decode the signed external ID.")
        negative, _ = s.branch(eq(g.native_call(6, 12, a(args, 0), c(9)), c(1)))
        negative.edge(g.assign(result, op("subtract", op("subtract", c(0), v(result)), c(1))))
        return v(result), s.position

    g.function(4, ("int64",), "int64", "Read the export external ID or zero if absent.", export_value)

    def import_constraints(s, library, external, source, version, state, exception):
        s.require(op("less", c(0), library), state, exception)
        s.require(op("less", c(0), external), state, exception)
        s.require(le(c(0), source), state, exception)
        s.require(le(source, c(1)), state, exception)
        user, bundled = s.branch(eq(source, c(0)))
        user.require(eq(version, c(0)), state, exception)
        bundled.require(op("less", c(0), version), state, exception)

    def write_import(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check import identity and bundle version before writing.")
        s.require(eq(g.native_call(6, 11, a(args, 4)), c(IMPORT_SIZE)), state, "bounds_exception")
        import_constraints(s, *(a(args, i) for i in range(4)), state, "numeric_range_exception")
        initialize(s, a(args, 4), IMPORT_SIZE, IMPORT_MAGIC)
        s.edge(g.native_call(6, 13, a(args, 4), c(8), a(args, 2)))
        s.edge(g.native_call(6, 13, a(args, 4), c(9), a(args, 2)))
        for i in (0, 1, 3):
            s.edge(call(15, a(args, 4), c(16 + (i if i < 2 else 2) * 8), a(args, i)))
        return c(0), s.position

    g.function(5, ("int64",) * 5, "int64", "Encode a library import binding.", write_import)

    def validate_import(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed library import records.")
        header(s, a(args, 0), IMPORT_SIZE, IMPORT_MAGIC, state)
        source = s.declare(g.native_call(6, 12, a(args, 0), c(8)), "Read the import source.")
        s.require(eq(g.native_call(6, 12, a(args, 0), c(9)), v(source)), state, "binary_format_exception")
        fields = [s.declare(call(14, a(args, 0), c(offset)), "Read an import field.")
                  for offset in (16, 24, 32)]
        import_constraints(s, v(fields[0]), v(fields[1]), v(source), v(fields[2]), state, "binary_format_exception")
        return c(0), s.position

    import_fn, import_args = g.function(6, ("int64",), "int64", "Validate a library import record.", validate_import)

    def import_value(block, args, index):
        s = Steps(block)
        s.edge(g.call(import_fn, import_args, (a(args, 0),)))
        if index == 2:
            return g.native_call(6, 12, a(args, 0), c(8)), s.position
        return call(14, a(args, 0), c(16 + (index if index < 2 else 2) * 8)), s.position

    for index in range(4):
        g.function(7 + index, ("int64",), "int64", "Read a library import field.",
                   lambda block, args, index=index: import_value(block, args, index))
    document = g.document()
    document["metadata"][0]["library_id"] = 39
    return document


if __name__ == "__main__":
    print_document(build())
