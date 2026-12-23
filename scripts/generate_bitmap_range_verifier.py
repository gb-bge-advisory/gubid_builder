"""Generate read-only verification of cached or staged bitmap ranges."""

from gubid.spec import NodeKind as K
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


def build():
    g = Graph()
    imports = {}
    for library, operation, count, source, version in (
        (6, 15, 5, 1, 7), (11, 3, 3, 0, None), (11, 6, 1, 0, None),
        (18, 4, 3, 0, None), (18, 9, 1, 0, None),
        (25, 5, 2, 0, None), (60, 3, 1, 0, None), (60, 4, 1, 0, None),
        (60, 5, 1, 0, None), (60, 6, 2, 0, None),
        (60, 8, 2, 0, None), (61, 1, 3, 0, None),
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

    def copy_record(s, args, index):
        s.edge(call(6, 15, a(args, 1), op("multiply", index, c(SIZE)),
                    a(args, 2), c(0), c(SIZE)))

    def verify(block, args, staged):
        s = Steps(block)
        state = s.declare(c(0), "Check byte-buffer aliases and workspace sizes.")
        for left, right in ((0, 1), (0, 2), (0, 4), (1, 2), (1, 4), (2, 4)):
            s.require(eq(eq(a(args, left), a(args, right)), c(0)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), c(PAGE_SIZE)), state, "bounds_exception")
        if staged:
            cache = s.declare(call(18, 9, a(args, 0)), "Check the active write set and borrow its cache.")
            for other in (0, 1, 2, 4):
                s.require(eq(eq(v(cache), a(args, other)), c(0)), state, "bounds_exception")
            cache_handle = v(cache)
        else:
            cache_handle = a(args, 0)
        pages = s.declare(call(11, 6, cache_handle), "Check the active locked cache and page count.")
        s.require(le(c(2), v(pages)), state, "binary_format_exception")
        count = s.declare(call(61, 1, a(args, 1), a(args, 2), a(args, 3)),
                          "Validate the entire sequence once.")
        index = s.declare(c(0), "Check coverage and bitmap contents.")
        expected = s.declare(c(2), "Require coverage beginning at physical page two.")
        loop = s.loop(op("less", v(index), v(count)))
        copy_record(loop, args, v(index))
        first = loop.declare(call(60, 3, a(args, 2)), "Read the checked range start.")
        length = loop.declare(call(60, 4, a(args, 2)), "Read the checked range length.")
        bitmap = loop.declare(call(60, 5, a(args, 2)), "Read the bitmap physical ID.")
        loop.require(eq(v(first), v(expected)), state, "binary_format_exception")
        loop.edge(g.assign(expected, op("add", v(first), v(length))))
        loop.require(le(v(expected), v(pages)), state, "binary_format_exception")
        loop.require(op("less", v(bitmap), v(pages)), state, "binary_format_exception")
        loop.edge(call(18, 4, a(args, 0), v(bitmap), a(args, 4)) if staged else
                  call(11, 3, cache_handle, v(bitmap), a(args, 4)))
        loop.require(eq(call(60, 8, a(args, 2), a(args, 4)), c(1)), state, "binary_format_exception")
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        s.require(eq(v(expected), v(pages)), state, "binary_format_exception")
        s.edge(g.assign(index, c(0)))
        owners = s.loop(op("less", v(index), v(count)))
        copy_record(owners, args, v(index))
        target = owners.declare(call(60, 5, a(args, 2)), "Locate this bitmap page's owner.")
        left = owners.declare(c(0), "Find the first range starting after the bitmap ID.")
        right = owners.declare(v(count), "Keep an exclusive upper search bound.")
        search = owners.loop(op("less", v(left), v(right)))
        middle = search.declare(op("add", v(left),
                                   op("divide", op("subtract", v(right), v(left)), c(2))),
                                "Select a midpoint without overflow.")
        copy_record(search, args, v(middle))
        start = search.declare(call(60, 3, a(args, 2)), "Read a candidate range start.")
        before, after = search.branch(le(v(start), v(target)))
        before.edge(g.assign(left, op("add", v(middle), c(1))))
        after.edge(g.assign(right, v(middle)))
        owners.require(op("less", c(0), v(left)), state, "binary_format_exception")
        copy_record(owners, args, op("subtract", v(left), c(1)))
        owners.require(eq(call(60, 6, a(args, 2), v(target)), c(1)), state, "binary_format_exception")
        owner = owners.declare(call(60, 5, a(args, 2)), "Read the owning bitmap's page ID.")
        owners.edge(call(18, 4, a(args, 0), v(owner), a(args, 4)) if staged else
                    call(11, 3, cache_handle, v(owner), a(args, 4)))
        owners.require(eq(call(25, 5, a(args, 4), v(target)), c(0)), state, "binary_format_exception")
        owners.edge(g.assign(index, op("add", v(index), c(1))))
        return v(count), s.position

    g.function(1, ("int64",) * 5, "int64",
               "Verify complete cached bitmap coverage and bitmap-page allocation.",
               lambda block, args: verify(block, args, False))
    g.function(2, ("int64",) * 5, "int64",
               "Verify complete staged-or-original bitmap coverage and bitmap-page allocation.",
               lambda block, args: verify(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 62
    return document


if __name__ == "__main__":
    print_document(build())
