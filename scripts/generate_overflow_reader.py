"""Generate bounded readers for provisional overflow-page chains."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in ((11, ((3, 3), (6, 1))), (18, ((3, 1), (4, 3), (9, 1))),
                                (20, ((2, 1), (3, 1), (4, 5)))):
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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def size(block, args, staged):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)) if staged else a(args, 0), "Borrow the active cache.")
        pages = s.declare(call(11, 6, v(cache)), "Validate the cache and count physical pages.")
        s.require(different(a(args, 0), a(args, 2)), pages, "bounds_exception")
        s.require(different(v(cache), a(args, 2)), pages, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(PAGE_SIZE)), pages, "bounds_exception")
        s.require(le(c(0), a(args, 1)), pages, "bounds_exception")
        s.require(op("less", a(args, 1), v(pages)), pages, "bounds_exception")
        current = s.declare(a(args, 1), "Follow the next page until zero.")
        visited = s.declare(c(0), "Bound traversal by the non-header page count.")
        total = s.declare(c(0), "Count payload bytes.")
        loop = s.loop(op("less", c(0), v(current)))
        loop.require(op("less", v(current), v(pages)), pages, "binary_format_exception")
        loop.require(op("less", v(visited), op("subtract", v(pages), c(1))), pages, "binary_format_exception")
        loop.edge(call(18 if staged else 11, 4 if staged else 3, a(args, 0), v(current), a(args, 2)))
        length = loop.declare(call(20, 2, a(args, 2)), "Validate the fragment and count its payload.")
        loop.edge(g.assign(total, op("add", v(total), v(length))))
        loop.edge(g.assign(current, call(20, 3, a(args, 2))))
        loop.edge(g.assign(visited, op("add", v(visited), c(1))))
        return v(total), s.position

    size_fn, size_args = g.function(1, ("int64",) * 3, "int64",
                                    "Validate an overflow chain and return its total length.",
                                    lambda block, args: size(block, args, False))
    staged_size_fn, staged_size_args = g.function(
        4, ("int64",) * 3, "int64", "Validate an overflow chain through a write set.",
        lambda block, args: size(block, args, True))

    def read(block, args, staged):
        s = Steps(block)
        function, definitions = (staged_size_fn, staged_size_args) if staged else (size_fn, size_args)
        total = s.declare(g.call(function, definitions, (a(args, 0), a(args, 1), a(args, 2))),
                          "Validate the complete chain before modifying the destination.")
        cache = s.declare(call(18, 9, a(args, 0)) if staged else a(args, 0), "Borrow the active cache.")
        s.require(different(a(args, 3), a(args, 0)), total, "bounds_exception")
        s.require(different(a(args, 3), v(cache)), total, "bounds_exception")
        s.require(different(a(args, 3), a(args, 2)), total, "bounds_exception")
        destination_size = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the destination.")
        s.require(le(c(0), a(args, 4)), total, "bounds_exception")
        s.require(le(a(args, 4), v(destination_size)), total, "bounds_exception")
        s.require(le(v(total), op("subtract", v(destination_size), a(args, 4))), total, "bounds_exception")
        current = s.declare(a(args, 1), "Read the previously checked chain in order.")
        offset = s.declare(a(args, 4), "Track the destination offset.")
        pages = s.declare(call(11, 6, v(cache)), "Bound the copy pass as well.")
        visited = s.declare(c(0), "Reject a changed or cyclic chain.")
        loop = s.loop(op("less", c(0), v(current)))
        loop.require(op("less", v(current), v(pages)), pages, "binary_format_exception")
        loop.require(op("less", v(visited), op("subtract", v(pages), c(1))), pages, "binary_format_exception")
        loop.edge(call(18 if staged else 11, 4 if staged else 3, a(args, 0), v(current), a(args, 2)))
        length = loop.declare(call(20, 2, a(args, 2)), "Read this fragment's checked length.")
        loop.require(le(v(length), op("subtract", v(total), op("subtract", v(offset), a(args, 4)))),
                     pages, "binary_format_exception")
        loop.edge(call(20, 4, a(args, 2), c(0), a(args, 3), v(offset), v(length)))
        loop.edge(g.assign(offset, op("add", v(offset), v(length))))
        loop.edge(g.assign(current, call(20, 3, a(args, 2))))
        loop.edge(g.assign(visited, op("add", v(visited), c(1))))
        s.require(eq(op("subtract", v(offset), a(args, 4)), v(total)), pages, "binary_format_exception")
        return v(total), s.position

    g.function(2, ("int64",) * 5, "int64", "Copy a complete checked overflow chain.",
               lambda block, args: read(block, args, False))
    g.function(5, ("int64",) * 5, "int64", "Copy a complete overflow chain through a write set.",
               lambda block, args: read(block, args, True))

    def claim(block, args, staged):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)) if staged else a(args, 0), "Borrow the active cache.")
        pages = s.declare(call(11, 6, v(cache)), "Validate the cache and count physical pages.")
        handles = (a(args, 0), a(args, 2), a(args, 3))
        if staged:
            handles += (v(cache),)
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), pages, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(PAGE_SIZE)), pages, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 3)), v(pages)), pages, "bounds_exception")
        s.require(le(c(0), a(args, 1)), pages, "bounds_exception")
        s.require(op("less", a(args, 1), v(pages)), pages, "bounds_exception")
        current = s.declare(a(args, 1), "Follow and claim each page once.")
        total = s.declare(c(0), "Count the claimed payload bytes.")
        loop = s.loop(op("less", c(0), v(current)))
        loop.require(op("less", v(current), v(pages)), pages, "binary_format_exception")
        loop.require(eq(g.native_call(6, 12, a(args, 3), v(current)), c(0)),
                     pages, "binary_format_exception")
        loop.edge(call(18 if staged else 11, 4 if staged else 3, a(args, 0), v(current), a(args, 2)))
        length = loop.declare(call(20, 2, a(args, 2)), "Validate the unclaimed fragment.")
        loop.edge(g.native_call(6, 13, a(args, 3), v(current), c(1)))
        loop.edge(g.assign(total, op("add", v(total), v(length))))
        loop.edge(g.assign(current, call(20, 3, a(args, 2))))
        return v(total), s.position

    g.function(3, ("int64",) * 4, "int64",
               "Validate and mark every uniquely owned page in an overflow chain.",
               lambda block, args: claim(block, args, False))
    g.function(6, ("int64",) * 4, "int64",
               "Validate and mark every uniquely owned overflow page through a write set.",
               lambda block, args: claim(block, args, True))

    def claim_growth(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        old_pages = s.declare(call(11, 6, v(cache)), "Read the original page count.")
        staged = s.declare(call(18, 3, a(args, 0)), "Locate appended images after staged-page slots.")
        state = s.declare(c(0), "Check the proposed growth and isolated buffers.")
        s.require(le(v(old_pages), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
        first_append = s.declare(op("add", v(staged), c(1)), "Skip the header and staged images.")
        s.require(le(v(first_append), c(MAX_PAGES)), state, "bounds_exception")
        delta = s.declare(op("subtract", a(args, 1), v(old_pages)), "Count appended images.")
        s.require(le(v(delta), op("subtract", c(MAX_PAGES), v(first_append))), state, "bounds_exception")
        replacement_count = s.declare(op("add", v(first_append), v(delta)), "Measure replacement images.")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 4), a(args, 5))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(replacement_count), c(PAGE_SIZE))),
                  state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), a(args, 1)), state, "bounds_exception")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(op("less", a(args, 3), a(args, 1)), state, "bounds_exception")
        current = s.declare(a(args, 3), "Follow and claim each resulting page once.")
        total = s.declare(c(0), "Count the claimed payload bytes.")
        loop = s.loop(op("less", c(0), v(current)))
        loop.require(op("less", v(current), a(args, 1)), state, "binary_format_exception")
        loop.require(eq(g.native_call(6, 12, a(args, 5), v(current)), c(0)), state, "binary_format_exception")
        existing, appended = loop.branch(op("less", v(current), v(old_pages)))
        existing.edge(call(18, 4, a(args, 0), v(current), a(args, 4)))
        slot = op("add", v(first_append), op("subtract", v(current), v(old_pages)))
        appended.edge(g.native_call(6, 15, a(args, 2), op("multiply", slot, c(PAGE_SIZE)),
                                    a(args, 4), c(0), c(PAGE_SIZE)))
        length = loop.declare(call(20, 2, a(args, 4)), "Validate the staged or appended fragment.")
        loop.edge(g.native_call(6, 13, a(args, 5), v(current), c(1)))
        loop.edge(g.assign(total, op("add", v(total), v(length))))
        loop.edge(g.assign(current, call(20, 3, a(args, 4))))
        return v(total), s.position

    g.function(7, ("int64",) * 6, "int64",
               "Validate and claim an overflow chain in a proposed growth transaction.", claim_growth)
    document = g.document()
    document["metadata"][0]["library_id"] = 21
    return document


if __name__ == "__main__":
    print_document(build())
