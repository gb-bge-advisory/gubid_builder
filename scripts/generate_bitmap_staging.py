"""Generate bounded write-set staging for allocation bitmap pages."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((14, 2), (15, 3))), (11, ((6, 1),)),
        (18, ((4, 3), (5, 3), (9, 1), (12, 3))), (25, ((2, 1), (4, 2), (5, 2), (6, 1))),
    ):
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
            valid, invalid = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(invalid, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, valid, invalid))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def prepare(s, args, bitmap, buffers):
        state = s.declare(c(0), "Check the write set and isolated buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in buffers))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index, size in buffers.items():
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        pages = s.declare(call(11, 6, v(cache)), "Read the current file page count.")
        s.require(le(c(2), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), v(pages)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, bitmap)))
        s.edge(call(25, 2, a(args, bitmap)))
        base = s.declare(call(9, 14, a(args, bitmap), c(8)), "Read the first managed page.")
        count = s.declare(call(9, 14, a(args, bitmap), c(16)), "Read the range length.")
        s.require(le(v(base), v(pages)), state, "bounds_exception")
        s.require(le(v(count), op("subtract", v(pages), v(base))), state, "bounds_exception")
        within_start, _ = s.branch(le(v(base), a(args, 1)))
        within_range, _ = within_start.branch(op("less", op("subtract", a(args, 1), v(base)), v(count)))
        within_range.require(eq(call(25, 5, a(args, bitmap), a(args, 1)), c(0)),
                             state, "binary_format_exception")
        return state

    def allocate(block, args):
        s = Steps(block)
        state = prepare(s, args, 3, {2: PAGE_SIZE, 3: PAGE_SIZE, 4: PAGE_SIZE, 5: 16, 6: 2 * PAGE_SIZE})
        page = s.declare(call(25, 6, a(args, 3)), "Claim the lowest free page in the work buffer.")
        found, _ = s.branch(op("less", c(0), v(page)))
        found.require(different(v(page), a(args, 1)), state, "bounds_exception")
        found.require(eq(call(18, 4, a(args, 0), v(page), a(args, 4)), c(0)),
                      state, "bounds_exception")
        before, after = found.branch(op("less", a(args, 1), v(page)))
        for branch, first, second, first_image, second_image in (
            (before, a(args, 1), v(page), a(args, 3), a(args, 2)),
            (after, v(page), a(args, 1), a(args, 2), a(args, 3)),
        ):
            branch.edge(call(9, 15, a(args, 5), c(0), first))
            branch.edge(call(9, 15, a(args, 5), c(8), second))
            branch.edge(g.native_call(6, 15, first_image, c(0), a(args, 6), c(0), c(PAGE_SIZE)))
            branch.edge(g.native_call(6, 15, second_image, c(0), a(args, 6), c(PAGE_SIZE), c(PAGE_SIZE)))
        found.edge(call(18, 12, a(args, 0), a(args, 5), a(args, 6)))
        return v(page), s.position

    g.function(1, ("int64",) * 7, "int64",
               "Atomically stage a bitmap claim and new page image, or return zero if full.", allocate)

    def release(block, args):
        s = Steps(block)
        state = prepare(s, args, 3, {3: PAGE_SIZE})
        s.require(different(a(args, 1), a(args, 2)), state, "bounds_exception")
        s.edge(call(25, 4, a(args, 3), a(args, 2)))
        return call(18, 5, a(args, 0), a(args, 1), a(args, 3)), s.position

    g.function(2, ("int64",) * 4, "int64", "Stage release of a managed page in the bitmap.", release)
    document = g.document()
    document["metadata"][0]["library_id"] = 26
    return document


if __name__ == "__main__":
    print_document(build())
