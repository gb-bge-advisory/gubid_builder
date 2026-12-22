"""Generate a checked fixed-geometry tree view over a page write set."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    imports = {}
    for library, operations in (
        (9, ((14, 2),)),
        (11, ((6, 1),)),
        (13, ((1, 1), (2, 2), (3, 2), (4, 4), (5, 6), (6, 2), (7, 2), (8, 2), (9, 2))),
        (14, ((2, 1), (3, 2))),
        (18, ((4, 3), (5, 3), (9, 1))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a bounded page write set.")
    prototype, definitions = g.prototype(("int64",) * 6 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 18,
                      "external_id": 7, "source": 0, "bundle_version": None})
    imports[(18, 7)] = function, definitions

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

    def different(left, right):
        return eq(eq(left, right), c(0))

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def field(buffer, offset):
        return call(9, 14, buffer, offset)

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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def verify(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write set and borrow its cache.")
        pages = s.declare(call(11, 6, v(cache)), "Use the validated physical page count.")
        for index in (1, 2):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), pages, "bounds_exception")
            for other in (a(args, 0), v(cache)):
                s.require(different(a(args, index), other), pages, "bounds_exception")
        s.require(different(a(args, 1), a(args, 2)), pages, "bounds_exception")
        s.require(op("less", c(2), v(pages)), pages, "binary_format_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(14, 2, a(args, 1)), "Validate the staged or original root.")
        s.require(eq(v(pages), op("add", v(count), c(2))), pages, "binary_format_exception")
        lower = s.declare(c(0), "Track the exclusive lower routing bound.")
        total = s.declare(c(0), "Count all staged and original keys.")
        cursor = s.declare(c(0), "Inspect each child.")
        loop = s.loop(op("less", v(cursor), v(count)))
        upper = loop.declare(field(a(args, 1), route_entry(v(cursor))), "Read the inclusive bound.")
        child = loop.declare(field(a(args, 1), op("add", route_entry(v(cursor)), c(8))), "Read the child.")
        loop.require(op("less", c(1), v(child)), pages, "binary_format_exception")
        loop.require(op("less", v(child), v(pages)), pages, "binary_format_exception")
        loop.edge(call(18, 4, a(args, 0), v(child), a(args, 2)))
        live = loop.declare(call(13, 1, a(args, 2)), "Validate the staged or original leaf.")
        loop.edge(g.assign(total, op("add", v(total), v(live))))
        slots = loop.declare(field(a(args, 2), c(8)), "Check every live record.")
        index = loop.declare(c(0), "Visit leaf slots.")
        scan = loop.loop(op("less", v(index), v(slots)))
        offset = scan.declare(field(a(args, 2), record_entry(v(index))), "Read the record offset.")
        used, _ = scan.branch(op("less", c(0), v(offset)))
        key = used.declare(field(a(args, 2), v(offset)), "Read the checked key.")
        used.require(op("less", v(lower), v(key)), pages, "binary_format_exception")
        used.require(le(v(key), v(upper)), pages, "binary_format_exception")
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        loop.edge(g.assign(lower, v(upper)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(total), s.position

    verify_fn, verify_args = g.function(
        1, ("int64",) * 3, "int64", "Validate the complete staged fixed-root tree.", verify)

    def locate(s, args, key, root, leaf):
        state = s.declare(g.call(verify_fn, verify_args, (a(args, 0), a(args, root), a(args, leaf))),
                          "Validate the complete tree before routing.")
        s.require(op("less", c(0), a(args, key)), state, "numeric_range_exception")
        child = s.declare(call(14, 3, a(args, root), a(args, key)), "Route to the relevant leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, leaf)))
        return state, child

    def find(block, args):
        s = Steps(block)
        _, child = locate(s, args, 1, 2, 3)
        found = s.declare(call(13, 2, a(args, 3), a(args, 1)), "Locate the key in the leaf.")
        result = s.declare(c(0), "Return zero when absent.")
        present, _ = s.branch(le(c(0), v(found)))
        present.edge(g.assign(result, v(child)))
        return v(result), s.position

    g.function(2, ("int64",) * 4, "int64", "Find a key in the staged tree.", find)

    def read(block, args):
        s = Steps(block)
        state, _ = locate(s, args, 1, 2, 3)
        cache = s.declare(call(18, 9, a(args, 0)), "Check destination isolation.")
        for other in (a(args, 0), v(cache), a(args, 2), a(args, 3)):
            s.require(different(a(args, 4), other), state, "bounds_exception")
        return call(13, 4, a(args, 3), a(args, 1), a(args, 4), a(args, 5)), s.position

    g.function(3, ("int64",) * 6, "int64", "Read a value from the staged tree.", read)

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep source and work buffers isolated.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for index in (5, 6, 7):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 5), a(args, 6), a(args, 7))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        _, child = locate(s, args, 1, 5, 6)
        s.edge(call(13, 6, a(args, 6), a(args, 1)))
        s.edge(call(13, 8, a(args, 6), a(args, 7)))
        s.edge(call(13, 5, a(args, 6), a(args, 1), a(args, 2), a(args, 3), a(args, 4), a(args, 7)))
        s.edge(call(18, 5, a(args, 0), v(child), a(args, 6)))
        return v(child), s.position

    g.function(4, ("int64",) * 8, "int64", "Stage a fixed-leaf insert or replacement.", put)

    def delete(block, args):
        s = Steps(block)
        _, child = locate(s, args, 1, 2, 3)
        removed = s.declare(call(13, 6, a(args, 3), a(args, 1)), "Delete a staged or original key.")
        present, _ = s.branch(op("less", c(0), v(removed)))
        present.edge(call(18, 5, a(args, 0), v(child), a(args, 3)))
        result = s.declare(c(0), "Return zero for an absent key.")
        present, _ = s.branch(op("less", c(0), v(removed)))
        present.edge(g.assign(result, v(child)))
        return v(result), s.position

    g.function(5, ("int64",) * 4, "int64", "Stage a fixed-leaf deletion.", delete)

    def size(block, args):
        s = Steps(block)
        locate(s, args, 1, 2, 3)
        return call(13, 3, a(args, 3), a(args, 1)), s.position

    g.function(6, ("int64",) * 4, "int64", "Return the length of a staged-tree value.", size)

    def bound(block, args, operation):
        s = Steps(block)
        state = s.declare(g.call(verify_fn, verify_args, (a(args, 0), a(args, 2), a(args, 3))),
                          "Validate the entire staged tree before scanning.")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        count = s.declare(field(a(args, 2), c(8)), "Read the number of child pages.")
        cursor = s.declare(c(0), "Scan every child.")
        best = s.declare(c(0), "Return zero when no key qualifies.")
        loop = s.loop(op("less", v(cursor), v(count)))
        child = loop.declare(field(a(args, 2), op("add", route_entry(v(cursor)), c(8))), "Read the child.")
        loop.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        candidate = loop.declare(call(13, operation, a(args, 3), a(args, 1)), "Find a qualifying key.")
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

    g.function(7, ("int64",) * 4, "int64", "Find the least key strictly above a bound.",
               lambda block, args: bound(block, args, 7))
    g.function(8, ("int64",) * 4, "int64", "Find the greatest key at or below a bound.",
               lambda block, args: bound(block, args, 9))

    def commit(block, args):
        s = Steps(block)
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 6), a(args, 7))))
        return call(18, 7, *(a(args, index) for index in (*range(6), *range(8, 12)))), s.position

    g.function(9, ("int64",) * 8 + ("text",) * 4, "int64",
               "Validate the fixed-root tree and commit its write set.", commit)
    document = g.document()
    document["metadata"][0]["library_id"] = 19
    return document


if __name__ == "__main__":
    print_document(build())
