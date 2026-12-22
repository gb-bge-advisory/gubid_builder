"""Generate a checked read-only two-level page reader in GUBID."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER


def build():
    g = Graph()
    imports = {}
    for library, operations in (
        (9, ((14, 2),)),
        (11, ((3, 3), (6, 1))),
        (13, ((1, 1), (2, 2), (3, 2), (4, 4), (7, 2), (9, 2))),
        (14, ((2, 1), (3, 2))),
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

    def external(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def field(buffer, offset):
        return external(9, 14, buffer, offset)

    def route_entry(index):
        return op("add", c(ROUTING_HEADER), op("multiply", index, c(ENTRY)))

    def record_entry(index):
        return op("add", c(RECORD_HEADER), op("multiply", index, c(SLOT)))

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
            valid, invalid = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(invalid, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, valid, invalid))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def verify(block, args):
        s = Steps(block)
        pages = s.declare(external(11, 6, a(args, 0)), "Use the cache's validated page count.")
        s.require(op("less", c(0), a(args, 1)), pages, "bounds_exception")
        s.require(op("less", a(args, 1), v(pages)), pages, "bounds_exception")
        for index in (2, 3):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), pages, "bounds_exception")
            s.require(eq(eq(a(args, 0), a(args, index)), c(0)), pages, "bounds_exception")
        s.require(eq(eq(a(args, 2), a(args, 3)), c(0)), pages, "bounds_exception")
        s.edge(external(11, 3, a(args, 0), a(args, 1), a(args, 2)))
        count = s.declare(external(14, 2, a(args, 2)), "Validate the root routing page.")
        lower = s.declare(c(0), "Track the exclusive lower bound.")
        total = s.declare(c(0), "Count all records in referenced leaves.")
        cursor = s.declare(c(0), "Inspect every child page.")
        loop = s.loop(op("less", v(cursor), v(count)))
        upper = loop.declare(field(a(args, 2), route_entry(v(cursor))), "Read the inclusive upper bound.")
        child = loop.declare(field(a(args, 2), op("add", route_entry(v(cursor)), c(8))), "Read the child page.")
        loop.require(op("less", v(child), v(pages)), pages, "binary_format_exception")
        loop.require(eq(eq(v(child), a(args, 1)), c(0)), pages, "binary_format_exception")
        loop.edge(external(11, 3, a(args, 0), v(child), a(args, 3)))
        live = loop.declare(external(13, 1, a(args, 3)), "Validate the child map.")
        loop.edge(g.assign(total, op("add", v(total), v(live))))
        slots = loop.declare(field(a(args, 3), c(8)), "Inspect every live child record.")
        slot = loop.declare(c(0), "Check leaf keys against the routing bounds.")
        scan = loop.loop(op("less", v(slot), v(slots)))
        offset = scan.declare(field(a(args, 3), record_entry(v(slot))), "Read the record offset.")
        used, _ = scan.branch(op("less", c(0), v(offset)))
        key = used.declare(field(a(args, 3), v(offset)), "Read the validated key.")
        used.require(op("less", v(lower), v(key)), pages, "binary_format_exception")
        used.require(le(v(key), v(upper)), pages, "binary_format_exception")
        scan.edge(g.assign(slot, op("add", v(slot), c(1))))
        loop.edge(g.assign(lower, v(upper)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(total), s.position

    verify_fn, verify_args = g.function(1, ("int64",) * 4, "int64",
                                        "Validate a two-level root and all its leaf maps.", verify)

    def locate(block, args):
        s = Steps(block)
        state = s.declare(g.call(verify_fn, verify_args,
                                 (a(args, 0), a(args, 1), a(args, 3), a(args, 4))),
                          "Validate all pages before locating a key.")
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        child = s.declare(external(14, 3, a(args, 3), a(args, 2)), "Route to the target leaf.")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 4)))
        found = s.declare(external(13, 2, a(args, 4), a(args, 2)), "Find the key in the leaf.")
        result = s.declare(c(0), "Use zero when the key is absent.")
        present, _ = s.branch(le(c(0), v(found)))
        present.edge(g.assign(result, v(child)))
        return v(result), s.position

    locate_fn, locate_args = g.function(None, ("int64",) * 5, "int64",
                                         "Locate a key in a fully validated two-level tree.", locate)

    def located(args):
        return g.call(locate_fn, locate_args, tuple(a(args, index) for index in range(5)))

    def find(block, args):
        s = Steps(block)
        result = s.declare(located(args), "Find the key and its child page.")
        return v(result), s.position

    g.function(2, ("int64",) * 5, "int64", "Return the child page for a present key, or zero.", find)

    def size(block, args):
        s = Steps(block)
        child = s.declare(located(args), "Locate a present key.")
        s.require(op("less", c(0), v(child)), child, "bounds_exception")
        return external(13, 3, a(args, 4), a(args, 2)), s.position

    g.function(3, ("int64",) * 5, "int64", "Return a present key's value length.", size)

    def read(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep destination separate from cache and page buffers.")
        for index in (0, 3, 4):
            s.require(eq(eq(a(args, index), a(args, 5)), c(0)), state, "bounds_exception")
        child = s.declare(located(args), "Locate a present key.")
        s.require(op("less", c(0), v(child)), state, "bounds_exception")
        return external(13, 4, a(args, 4), a(args, 2), a(args, 5), a(args, 6)), s.position

    g.function(4, ("int64",) * 7, "int64", "Read a value from a fully validated two-level tree.", read)

    def bound(block, args, operation):
        s = Steps(block)
        state = s.declare(g.call(verify_fn, verify_args,
                                 (a(args, 0), a(args, 1), a(args, 3), a(args, 4))),
                          "Validate all pages before scanning.")
        s.require(le(c(0), a(args, 2)), state, "numeric_range_exception")
        count = s.declare(field(a(args, 3), c(8)), "Read the number of child pages.")
        cursor = s.declare(c(0), "Scan all children for the requested bound.")
        best = s.declare(c(0), "Use zero when no key qualifies.")
        loop = s.loop(op("less", v(cursor), v(count)))
        child = loop.declare(field(a(args, 3), op("add", route_entry(v(cursor)), c(8))),
                             "Read the child page.")
        loop.edge(external(11, 3, a(args, 0), v(child), a(args, 4)))
        candidate = loop.declare(external(13, operation, a(args, 4), a(args, 2)),
                                 "Find a qualifying child key.")
        present, _ = loop.branch(op("less", c(0), v(candidate)))
        if operation == 7:
            empty, previous = present.branch(eq(v(best), c(0)))
            empty.edge(g.assign(best, v(candidate)))
            better, _ = previous.branch(op("less", v(candidate), v(best)))
        else:
            better, _ = present.branch(op("less", v(best), v(candidate)))
        better.edge(g.assign(best, v(candidate)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(best), s.position

    g.function(5, ("int64",) * 5, "int64", "Find the least key strictly above a bound.",
               lambda block, args: bound(block, args, 7))
    g.function(6, ("int64",) * 5, "int64", "Find the greatest key at or below a bound.",
               lambda block, args: bound(block, args, 9))
    document = g.document()
    document["metadata"][0]["library_id"] = 15
    return document


if __name__ == "__main__":
    print_document(build())
