"""Generate experimental GUBID-authored numeric-key routing pages."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDI01"
HEADER = 32
ENTRY = 16
MAX_ENTRIES = (PAGE_SIZE - HEADER) // ENTRY
MAX_KEY = 2**63 - 1
NOTE = 2  # buffer note holding a validated routing page's entry count


def build():
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Copy between positioned byte buffers.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    for operation, count in ((26, 2), (27, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    fields = {}
    for operation, count in ((14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        fields[operation] = function, definitions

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

    def field(buffer, offset):
        function, definitions = fields[14]
        return g.call(function, definitions, (buffer, offset))

    def store(buffer, offset, item):
        function, definitions = fields[15]
        return g.call(function, definitions, (buffer, offset, item))

    def entry(index):
        return op("add", c(HEADER), op("multiply", index, c(ENTRY)))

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

    def valid_child(s, args, index, state):
        s.require(op("less", c(0), a(args, index)), state, "numeric_range_exception")
        s.require(op("less", a(args, index), c(MAX_PAGES)), state, "numeric_range_exception")

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed routing pages.")
        noted = s.declare(g.native_call(6, 26, a(args, 0), c(NOTE)),
                          "Reuse the result for content already validated.")
        fresh, cached = s.branch(eq(v(noted), c(0)))
        cached.edge(g.assign(state, v(noted)))
        check_page(fresh, args, state)
        return v(state), s.position

    def check_page(s, args, state):
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        s.require(eq(field(a(args, 0), c(16)), c(0)), state, "binary_format_exception")
        s.require(eq(field(a(args, 0), c(24)), c(0)), state, "binary_format_exception")
        count = s.declare(field(a(args, 0), c(8)), "Read the entry count.")
        s.require(op("less", c(0), v(count)), state, "binary_format_exception")
        s.require(le(v(count), c(MAX_ENTRIES)), state, "binary_format_exception")
        previous = s.declare(c(0), "Enforce strictly increasing positive bounds.")
        cursor = s.declare(c(0), "Validate every routing entry.")
        loop = s.loop(op("less", v(cursor), v(count)))
        upper = loop.declare(field(a(args, 0), entry(v(cursor))), "Read an inclusive upper bound.")
        child = loop.declare(field(a(args, 0), op("add", entry(v(cursor)), c(8))), "Read a child page.")
        loop.require(op("less", v(previous), v(upper)), state, "binary_format_exception")
        loop.require(op("less", c(0), v(child)), state, "binary_format_exception")
        loop.require(op("less", v(child), c(MAX_PAGES)), state, "binary_format_exception")
        other_index = loop.declare(c(0), "Reject duplicate child pages.")
        scan = loop.loop(op("less", v(other_index), v(cursor)))
        other = field(a(args, 0), op("add", entry(v(other_index)), c(8)))
        scan.require(eq(eq(v(child), other), c(0)), state, "binary_format_exception")
        scan.edge(g.assign(other_index, op("add", v(other_index), c(1))))
        loop.edge(g.assign(previous, v(upper)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(eq(v(previous), c(MAX_KEY)), state, "binary_format_exception")
        s.edge(g.assign(state, v(count)))
        s.edge(g.native_call(6, 27, a(args, 0), c(NOTE), v(count)))  # A valid count is positive.

    valid_fn, valid_args = g.function(2, ("int64",), "int64",
                                      "Validate a routing page and return its entry count.", validate)

    def valid(args):
        return g.call(valid_fn, valid_args, (a(args, 0),))

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page and its initial child.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        valid_child(s, args, 1, state)
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(store(a(args, 0), c(8), c(1)))
        s.edge(store(a(args, 0), c(HEADER), c(MAX_KEY)))
        s.edge(store(a(args, 0), c(HEADER + 8), a(args, 1)))
        return c(0), s.position

    g.function(1, ("int64",) * 2, "int64", "Initialize routing to one child page.", initialize)

    def checked_index(s, args):
        count = s.declare(valid(args), "Validate the routing page and entry index.")
        s.require(le(c(0), a(args, 1)), count, "bounds_exception")
        s.require(op("less", a(args, 1), v(count)), count, "bounds_exception")
        return count

    def route(block, args):
        s = Steps(block)
        count = s.declare(valid(args), "Validate before routing.")
        s.require(op("less", c(0), a(args, 1)), count, "numeric_range_exception")
        cursor = s.declare(c(0), "Find the first inclusive bound covering the key.")
        result = s.declare(c(0), "Retain the selected child.")
        loop = s.loop(op("less", v(cursor), v(count)))
        unselected, _ = loop.branch(eq(v(result), c(0)))
        matches, _ = unselected.branch(le(a(args, 1), field(a(args, 0), entry(v(cursor)))))
        matches.edge(g.assign(result, field(a(args, 0), op("add", entry(v(cursor)), c(8)))))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(result), s.position

    g.function(3, ("int64",) * 2, "int64", "Route a positive key to its child page.", route)

    def inspect(block, args, offset):
        s = Steps(block)
        checked_index(s, args)
        return field(a(args, 0), op("add", entry(a(args, 1)), c(offset))), s.position

    g.function(4, ("int64",) * 2, "int64", "Return an entry's inclusive upper key.",
               lambda block, args: inspect(block, args, 0))
    g.function(5, ("int64",) * 2, "int64", "Return an entry's child page.",
               lambda block, args: inspect(block, args, 8))

    def distinct_child(s, args, child_position, count, state, skip_index=None):
        cursor = s.declare(c(0), "Reject a repeated child page.")
        loop = s.loop(op("less", v(cursor), v(count)))
        if skip_index is not None:
            check, _ = loop.branch(eq(eq(v(cursor), a(args, skip_index)), c(0)))
        else:
            check = loop
        existing = field(a(args, 0), op("add", entry(v(cursor)), c(8)))
        check.require(eq(eq(existing, a(args, child_position)), c(0)), state, "bounds_exception")
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))

    def split(block, args):
        s = Steps(block)
        count = checked_index(s, args)
        s.require(op("less", v(count), c(MAX_ENTRIES)), count, "bounds_exception")
        valid_child(s, args, 3, count)
        distinct_child(s, args, 3, count, count)
        lower = s.declare(c(0), "Find the exclusive lower bound.")
        has_previous, _ = s.branch(op("less", c(0), a(args, 1)))
        previous_index = op("subtract", a(args, 1), c(1))
        has_previous.edge(g.assign(lower, field(a(args, 0), entry(previous_index))))
        upper = s.declare(field(a(args, 0), entry(a(args, 1))), "Read the existing upper bound.")
        s.require(op("less", v(lower), a(args, 2)), count, "numeric_range_exception")
        s.require(op("less", a(args, 2), v(upper)), count, "numeric_range_exception")
        child = s.declare(field(a(args, 0), op("add", entry(a(args, 1)), c(8))), "Keep the left child.")
        move_count = op("multiply", op("subtract", v(count), a(args, 1)), c(ENTRY))
        s.edge(g.native_call(6, 15, a(args, 0), entry(a(args, 1)), a(args, 0),
                             entry(op("add", a(args, 1), c(1))), move_count))
        s.edge(store(a(args, 0), entry(a(args, 1)), a(args, 2)))
        s.edge(store(a(args, 0), op("add", entry(a(args, 1)), c(8)), v(child)))
        right = entry(op("add", a(args, 1), c(1)))
        s.edge(store(a(args, 0), op("add", right, c(8)), a(args, 3)))
        s.edge(store(a(args, 0), c(8), op("add", v(count), c(1))))
        return c(0), s.position

    g.function(6, ("int64",) * 4, "int64", "Split a child range into adjacent left and right entries.", split)

    def merge(block, args):
        s = Steps(block)
        count = checked_index(s, args)
        next_index = s.declare(op("add", a(args, 1), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), count, "bounds_exception")
        left = s.declare(field(a(args, 0), op("add", entry(a(args, 1)), c(8))), "Retain the left child.")
        right = s.declare(field(a(args, 0), op("add", entry(v(next_index)), c(8))), "Return the removed child.")
        move_count = op("multiply", op("subtract", v(count), v(next_index)), c(ENTRY))
        s.edge(g.native_call(6, 15, a(args, 0), entry(v(next_index)), a(args, 0),
                             entry(a(args, 1)), move_count))
        s.edge(store(a(args, 0), op("add", entry(a(args, 1)), c(8)), v(left)))
        last = entry(op("subtract", v(count), c(1)))
        s.edge(g.native_call(6, 14, a(args, 0), last, c(ENTRY), c(0)))
        s.edge(store(a(args, 0), c(8), op("subtract", v(count), c(1))))
        return v(right), s.position

    g.function(7, ("int64",) * 2, "int64", "Merge adjacent ranges, returning the removed right child.", merge)

    def replace(block, args):
        s = Steps(block)
        count = checked_index(s, args)
        valid_child(s, args, 2, count)
        distinct_child(s, args, 2, count, count, skip_index=1)
        old = s.declare(field(a(args, 0), op("add", entry(a(args, 1)), c(8))), "Return the former child.")
        s.edge(store(a(args, 0), op("add", entry(a(args, 1)), c(8)), a(args, 2)))
        return v(old), s.position

    g.function(8, ("int64",) * 3, "int64", "Replace a child page and return its former ID.", replace)
    document = g.document()
    document["metadata"][0]["library_id"] = 14
    return document


if __name__ == "__main__":
    print_document(build())
