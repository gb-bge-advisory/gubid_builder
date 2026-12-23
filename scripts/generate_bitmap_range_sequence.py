"""Generate checked in-memory operations over bitmap range descriptors."""

from gubid.spec import NodeKind as K
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import Graph, MAX_PAGES, print_document


def build():
    g = Graph()
    imports = {}
    for library, operation, count, source, version in (
        (6, 15, 5, 1, 7),
        (7, 2, 1, 0, None), (7, 3, 2, 0, None),
        (7, 4, 3, 0, None), (7, 26, 1, 0, None),
        (60, 3, 1, 0, None), (60, 4, 1, 0, None), (60, 5, 1, 0, None),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library {library} operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": source, "bundle_version": version})
        imports[library, operation] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, position):
        return g.argument_value(args[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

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
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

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

    def copy_record(s, source, scratch, index):
        s.edge(call(6, 15, source, op("multiply", index, c(SIZE)), scratch, c(0), c(SIZE)))

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the sequence and workspaces before writing.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the sequence buffer.")
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(SIZE)), state, "bounds_exception")
        s.require(eq(op("remainder", v(length), c(SIZE)), c(0)), state, "binary_format_exception")
        count = s.declare(op("divide", v(length), c(SIZE)), "Count complete descriptors.")
        s.require(eq(call(7, 2, a(args, 2)), v(count)), state, "bounds_exception")
        index = s.declare(c(0), "Visit descriptors in source order.")
        previous_end = s.declare(c(0), "Track the end of the preceding range.")
        loop = s.loop(op("less", v(index), v(count)))
        copy_record(loop, a(args, 0), a(args, 1), v(index))
        first = loop.declare(call(60, 3, a(args, 1)), "Validate and read the first page.")
        pages = loop.declare(call(60, 4, a(args, 1)), "Validate and read the range length.")
        bitmap = loop.declare(call(60, 5, a(args, 1)), "Validate and read the bitmap ID.")
        loop.require(le(v(previous_end), v(first)), state, "binary_format_exception")
        loop.edge(g.assign(previous_end, op("add", v(first), v(pages))))
        loop.edge(call(7, 4, a(args, 2), v(index), v(bitmap)))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(call(7, 26, a(args, 2)))
        s.edge(g.assign(index, c(1)))
        duplicates = s.loop(op("less", v(index), v(count)))
        previous = call(7, 3, a(args, 2), op("subtract", v(index), c(1)))
        current = call(7, 3, a(args, 2), v(index))
        duplicates.require(eq(eq(previous, current), c(0)), state, "binary_format_exception")
        duplicates.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    validate_fn, validate_args = g.function(
        1, ("int64",) * 3, "int64", "Validate the entire sequence and return its count.", validate)

    def lookup(block, args):
        s = Steps(block)
        count = s.declare(g.call(validate_fn, validate_args, tuple(a(args, i) for i in range(3))),
                          "Validate all records before searching.")
        state = s.declare(c(0), "Check the requested physical page ID.")
        s.require(le(c(2), a(args, 3)), state, "bounds_exception")
        s.require(op("less", a(args, 3), c(MAX_PAGES)), state, "bounds_exception")
        left = s.declare(c(0), "Find the first range starting after the page.")
        right = s.declare(v(count), "Keep an exclusive upper search bound.")
        loop = s.loop(op("less", v(left), v(right)))
        mid = loop.declare(op("add", v(left), op("divide", op("subtract", v(right), v(left)), c(2))),
                           "Find the midpoint without overflow.")
        copy_record(loop, a(args, 0), a(args, 1), v(mid))
        first = loop.declare(call(60, 3, a(args, 1)), "Read the candidate start.")
        after, before = loop.branch(le(v(first), a(args, 3)))
        after.edge(g.assign(left, op("add", v(mid), c(1))))
        before.edge(g.assign(right, v(mid)))
        result = s.declare(c(-1), "Return minus one for a page in a gap.")
        candidate, _ = s.branch(op("less", c(0), v(left)))
        index = candidate.declare(op("subtract", v(left), c(1)), "Select the preceding range.")
        copy_record(candidate, a(args, 0), a(args, 1), v(index))
        first = candidate.declare(call(60, 3, a(args, 1)), "Read the selected start.")
        pages = candidate.declare(call(60, 4, a(args, 1)), "Read the selected length.")
        inside, _ = candidate.branch(op("less", a(args, 3), op("add", v(first), v(pages))))
        inside.edge(g.assign(result, v(index)))
        return v(result), s.position

    g.function(2, ("int64",) * 4, "int64", "Validate then locate the range containing a page.", lookup)
    document = g.document()
    document["metadata"][0]["library_id"] = 61
    return document


if __name__ == "__main__":
    print_document(build())
