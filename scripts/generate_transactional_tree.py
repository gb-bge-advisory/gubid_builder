"""Generate a checked fixed-geometry tree view over a page write set."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (15, 5), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((11, 1), (12, 1), (14, 2), (15, 3))),
        (11, ((6, 1), (9, 1))),
        (13, ((1, 1), (2, 2), (3, 2), (4, 4), (5, 6), (6, 2), (7, 2), (8, 2), (9, 2), (11, 4), (12, 3))),
        (14, ((2, 1), (3, 2), (6, 4), (7, 2), (8, 3))),
        (18, ((3, 1), (4, 3), (5, 3), (9, 1), (12, 3), (13, 4))),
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
    for operation in (10, 11):
        function = g.node(K.EXTERNAL_FUNCTION, f"Commit resized page write set {operation}.")
        prototype, definitions = g.prototype(("int64",) * 7 + ("text",) * 4, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 18,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[(18, operation)] = function, definitions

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

    put_fn, put_args = g.function(4, ("int64",) * 8, "int64", "Stage a fixed-leaf insert or replacement.", put)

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

    delete_fn, delete_args = g.function(5, ("int64",) * 4, "int64", "Stage a fixed-leaf deletion.", delete)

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

    def verify_resize(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write set and borrow its cache.")
        old_pages = s.declare(call(11, 6, v(cache)), "Read the original page count.")
        staged = s.declare(call(18, 3, a(args, 0)), "Count staged existing pages.")
        state = s.declare(c(0), "Check the proposed resized tree.")
        s.require(op("less", c(2), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
        s.require(different(a(args, 1), v(old_pages)), state, "bounds_exception")
        handles = (a(args, 0), v(cache), a(args, 2), a(args, 3), a(args, 4))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        prefix = s.declare(op("add", v(staged), c(1)), "Reserve the header and staged-page slots.")
        replacement_count = s.declare(v(prefix), "Count all replacement pages.")
        grow, _ = s.branch(op("less", v(old_pages), a(args, 1)))
        added = grow.declare(op("subtract", a(args, 1), v(old_pages)), "Count appended pages.")
        grow.require(le(v(added), op("subtract", c(MAX_PAGES), v(prefix))), state, "bounds_exception")
        grow.edge(g.assign(replacement_count, op("add", v(prefix), v(added))))
        length = op("multiply", v(replacement_count), c(PAGE_SIZE))
        s.require(eq(g.native_call(6, 11, a(args, 4)), length), state, "bounds_exception")
        s.edge(g.native_call(6, 15, a(args, 4), c(0), a(args, 3), c(0), c(PAGE_SIZE)))
        s.require(eq(call(9, 11, a(args, 3)), a(args, 1)), state, "binary_format_exception")
        s.require(eq(call(9, 12, a(args, 3)), call(11, 9, v(cache))), state, "binary_format_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 2)))
        count = s.declare(call(14, 2, a(args, 2)), "Validate the resulting root.")
        s.require(eq(a(args, 1), op("add", v(count), c(2))), state, "binary_format_exception")
        lower = s.declare(c(0), "Track the exclusive lower routing bound.")
        total = s.declare(c(0), "Count all resulting keys.")
        cursor = s.declare(c(0), "Inspect every child.")
        loop = s.loop(op("less", v(cursor), v(count)))
        upper = loop.declare(field(a(args, 2), route_entry(v(cursor))), "Read the inclusive bound.")
        child = loop.declare(field(a(args, 2), op("add", route_entry(v(cursor)), c(8))), "Read the child.")
        loop.require(op("less", c(1), v(child)), state, "binary_format_exception")
        loop.require(op("less", v(child), a(args, 1)), state, "binary_format_exception")
        existing, appended = loop.branch(op("less", v(child), v(old_pages)))
        existing.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        offset = op("multiply", op("add", v(prefix), op("subtract", v(child), v(old_pages))), c(PAGE_SIZE))
        appended.edge(g.native_call(6, 15, a(args, 4), offset, a(args, 3), c(0), c(PAGE_SIZE)))
        live = loop.declare(call(13, 1, a(args, 3)), "Validate the resulting child map.")
        loop.edge(g.assign(total, op("add", v(total), v(live))))
        slots = loop.declare(field(a(args, 3), c(8)), "Inspect every live slot.")
        index = loop.declare(c(0), "Visit leaf slots.")
        scan = loop.loop(op("less", v(index), v(slots)))
        offset = scan.declare(field(a(args, 3), record_entry(v(index))), "Read the record offset.")
        used, _ = scan.branch(op("less", c(0), v(offset)))
        key = used.declare(field(a(args, 3), v(offset)), "Read the checked key.")
        used.require(op("less", v(lower), v(key)), state, "binary_format_exception")
        used.require(le(v(key), v(upper)), state, "binary_format_exception")
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        loop.edge(g.assign(lower, v(upper)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(total), s.position

    resize_fn, resize_args = g.function(
        10, ("int64",) * 5, "int64", "Validate a proposed resized fixed-root tree.", verify_resize)

    def commit_resize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep validation and journal buffers isolated.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 5, 7, 8)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(resize_fn, resize_args, (a(args, 0), a(args, 6), a(args, 7), a(args, 8), a(args, 5))))
        pages = s.declare(call(11, 6, v(cache)), "Select growth or shrinkage.")
        result = s.declare(c(0), "Return the staged existing-page count.")
        grow, shrink = s.branch(op("less", v(pages), a(args, 6)))
        values = tuple(a(args, index) for index in (*range(7), *range(9, 13)))
        grow.edge(g.assign(result, call(18, 10, *values)))
        shrink.edge(g.assign(result, call(18, 11, *values)))
        return v(result), s.position

    g.function(11, ("int64",) * 9 + ("text",) * 4, "int64",
               "Validate and commit a resized fixed-root tree.", commit_resize)

    def split_put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated source and split buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in (6, 7, 8, 9, 10)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (6, 7, 8, 9, 10):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        _, child = locate(s, args, 1, 6, 7)
        pages = s.declare(call(11, 6, v(cache)), "Use the next contiguous page for the right partition.")
        s.require(op("less", v(pages), c(MAX_PAGES)), state, "bounds_exception")
        count = s.declare(field(a(args, 6), c(8)), "Find the routed child entry.")
        cursor = s.declare(c(0), "Scan the root entries.")
        entry_index = s.declare(c(-1), "Record the routed entry index.")
        scan = s.loop(op("less", v(cursor), v(count)))
        entry_child = field(a(args, 6), op("add", route_entry(v(cursor)), c(8)))
        match, _ = scan.branch(eq(entry_child, v(child)))
        match.edge(g.assign(entry_index, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(entry_index)), state, "binary_format_exception")
        s.edge(call(13, 6, a(args, 7), a(args, 1)))
        s.edge(call(13, 8, a(args, 7), a(args, 10)))
        s.edge(call(13, 11, a(args, 7), a(args, 8), a(args, 9), a(args, 5)))
        left, right = s.branch(le(a(args, 1), a(args, 5)))
        left.edge(call(13, 5, a(args, 8), a(args, 1), a(args, 2), a(args, 3), a(args, 4), a(args, 10)))
        right.edge(call(13, 5, a(args, 9), a(args, 1), a(args, 2), a(args, 3), a(args, 4), a(args, 10)))
        s.edge(call(14, 6, a(args, 6), v(entry_index), a(args, 5), v(pages)))
        return v(child), s.position

    split_fn, split_args = g.function(
        12, ("int64",) * 11, "int64",
        "Plan a split and put from the staged tree without changing the write set.", split_put)

    def choose_pivot(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the proposed value length.")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), c(PAGE_SIZE)), state, "bounds_exception")
        _, child = locate(s, args, 1, 3, 4)
        count = s.declare(field(a(args, 3), c(8)), "Read the validated root entry count.")
        s.require(op("less", v(count), c((PAGE_SIZE - ROUTING_HEADER) // ENTRY)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        pages = s.declare(call(11, 6, v(cache)), "Require an addressable appended page.")
        s.require(op("less", v(pages), c(MAX_PAGES)), state, "bounds_exception")
        cursor = s.declare(c(0), "Find the routed root entry.")
        index = s.declare(c(-1), "Record the routed entry.")
        scan = s.loop(op("less", v(cursor), v(count)))
        selected = field(a(args, 3), op("add", route_entry(v(cursor)), c(8)))
        match, _ = scan.branch(eq(selected, v(child)))
        match.edge(g.assign(index, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(index)), state, "binary_format_exception")
        upper = s.declare(field(a(args, 3), route_entry(v(index))), "Read the inclusive upper bound.")
        lower = s.declare(c(0), "Find the exclusive lower bound.")
        previous, _ = s.branch(op("less", c(0), v(index)))
        previous.edge(g.assign(lower, field(a(args, 3), route_entry(op("subtract", v(index), c(1))))))
        candidate = s.declare(op("add", v(lower), c(1)), "Start with the least legal separator.")
        best = s.declare(c(0), "Return zero when no separator fits.")
        best_load = s.declare(c(PAGE_SIZE + 1), "Minimize the larger compacted page.")
        choices = s.loop(op("less", v(candidate), v(upper)))
        left = choices.declare(c(RECORD_HEADER), "Measure the compacted left page.")
        right = choices.declare(c(RECORD_HEADER), "Measure the compacted right page.")
        new_left, new_right = choices.branch(le(a(args, 1), v(candidate)))
        new_left.edge(g.assign(left, op("add", v(left), op("add", c(SLOT + 8), a(args, 2)))))
        new_right.edge(g.assign(right, op("add", v(right), op("add", c(SLOT + 8), a(args, 2)))))
        key = choices.declare(call(13, 7, a(args, 4), c(0)), "Visit existing keys in order.")
        keys = choices.loop(op("less", c(0), v(key)))
        other, _ = keys.branch(different(v(key), a(args, 1)))
        record = other.declare(op("add", c(SLOT + 8), call(13, 3, a(args, 4), v(key))),
                               "Count each retained slot, key and value.")
        goes_left, goes_right = other.branch(le(v(key), v(candidate)))
        goes_left.edge(g.assign(left, op("add", v(left), v(record))))
        goes_right.edge(g.assign(right, op("add", v(right), v(record))))
        keys.edge(g.assign(key, call(13, 7, a(args, 4), v(key))))
        left_fits, _ = choices.branch(le(v(left), c(PAGE_SIZE)))
        both_fit, _ = left_fits.branch(le(v(right), c(PAGE_SIZE)))
        load = both_fit.declare(v(left), "Compare the larger page to the best candidate.")
        larger, _ = both_fit.branch(op("less", v(left), v(right)))
        larger.edge(g.assign(load, v(right)))
        better, _ = both_fit.branch(op("less", v(load), v(best_load)))
        better.edge(g.assign(best, v(candidate)))
        better.edge(g.assign(best_load, v(load)))
        next_key = choices.declare(call(13, 7, a(args, 4), v(candidate)), "Advance to the next candidate.")
        proposed_later, _ = choices.branch(op("less", v(candidate), a(args, 1)))
        missing, present = proposed_later.branch(eq(v(next_key), c(0)))
        missing.edge(g.assign(next_key, a(args, 1)))
        before, _ = present.branch(op("less", a(args, 1), v(next_key)))
        before.edge(g.assign(next_key, a(args, 1)))
        last, more = choices.branch(eq(v(next_key), c(0)))
        last.edge(g.assign(candidate, v(upper)))
        more.edge(g.assign(candidate, v(next_key)))
        s.require(op("less", c(0), v(best)), state, "bounds_exception")
        return v(best), s.position

    pivot_fn, pivot_args = g.function(
        13, ("int64",) * 5, "int64", "Choose a size-aware split pivot for a staged put.", choose_pivot)

    def merge_plan(block, args, delete):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated merge buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 3, 4, 5, 6)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 6):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        _, child = locate(s, args, 1, 2, 3)
        count = s.declare(field(a(args, 2), c(8)), "Read the checked root entry count.")
        cursor = s.declare(c(0), "Find the routed child.")
        index = s.declare(c(-1), "Record its root entry index.")
        scan = s.loop(op("less", v(cursor), v(count)))
        entry_child = field(a(args, 2), op("add", route_entry(v(cursor)), c(8)))
        match, _ = scan.branch(eq(entry_child, v(child)))
        match.edge(g.assign(index, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(index)), state, "binary_format_exception")
        next_index = s.declare(op("add", v(index), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), state, "bounds_exception")
        right = s.declare(field(a(args, 2), op("add", route_entry(v(next_index)), c(8))),
                          "Read the right child.")
        pages = s.declare(call(11, 6, v(cache)), "Find the physical tail page.")
        tail = s.declare(op("subtract", v(pages), c(1)), "Relocate or remove the tail.")
        s.edge(call(18, 4, a(args, 0), v(right), a(args, 4)))
        if delete:
            removed_key = s.declare(call(13, 6, a(args, 3), a(args, 7)), "Delete from the left leaf.")
            missing, _ = s.branch(eq(v(removed_key), c(0)))
            missing.edge(g.assign(removed_key, call(13, 6, a(args, 4), a(args, 7))))
            s.require(eq(v(removed_key), c(1)), state, "bounds_exception")
        s.edge(call(13, 12, a(args, 3), a(args, 4), a(args, 6)))
        removed = s.declare(call(14, 7, a(args, 2), v(index)), "Merge the adjacent routing entries.")
        s.require(eq(v(removed), v(right)), state, "binary_format_exception")
        left_tail, other = s.branch(eq(v(child), v(tail)))
        replaced = left_tail.declare(call(14, 8, a(args, 2), v(index), v(right)),
                                     "Retain the right page when the left is the tail.")
        left_tail.require(eq(v(replaced), v(child)), state, "binary_format_exception")
        _, relocated = other.branch(eq(v(right), v(tail)))
        tail_count = relocated.declare(field(a(args, 2), c(8)), "Find the relocated tail entry.")
        tail_cursor = relocated.declare(c(0), "Scan the remaining root.")
        tail_index = relocated.declare(c(-1), "Record the tail's root entry.")
        scan_tail = relocated.loop(op("less", v(tail_cursor), v(tail_count)))
        candidate = field(a(args, 2), op("add", route_entry(v(tail_cursor)), c(8)))
        found, _ = scan_tail.branch(eq(candidate, v(tail)))
        found.edge(g.assign(tail_index, v(tail_cursor)))
        scan_tail.edge(g.assign(tail_cursor, op("add", v(tail_cursor), c(1))))
        relocated.require(le(c(0), v(tail_index)), state, "binary_format_exception")
        relocated.edge(call(18, 4, a(args, 0), v(tail), a(args, 5)))
        old = relocated.declare(call(14, 8, a(args, 2), v(tail_index), v(right)),
                                "Move the tail into the removed right page.")
        relocated.require(eq(v(old), v(tail)), state, "binary_format_exception")
        return v(right), s.position

    g.function(14, ("int64",) * 7, "int64", "Plan an adjacent merge using staged leaf images.",
               lambda block, args: merge_plan(block, args, False))
    merge_fn, merge_args = g.function(
        15, ("int64",) * 8, "int64", "Plan an adjacent merge and deletion using staged images.",
        lambda block, args: merge_plan(block, args, True))

    def fits_put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the proposed value length.")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), c(PAGE_SIZE)), state, "bounds_exception")
        locate(s, args, 1, 3, 4)
        slots = s.declare(field(a(args, 4), c(8)), "Count the existing slot directory.")
        live = s.declare(field(a(args, 4), c(16)), "Find whether a vacant slot is available.")
        found = s.declare(call(13, 2, a(args, 4), a(args, 1)), "Locate any replaced key.")
        total = s.declare(op("add", c(RECORD_HEADER), op("multiply", c(SLOT), v(slots))),
                          "Measure the compacted leaf.")
        s.edge(g.assign(total, op("add", v(total), op("add", c(8), a(args, 2)))))
        missing, _ = s.branch(op("less", v(found), c(0)))
        no_vacancy, _ = missing.branch(eq(v(slots), v(live)))
        no_vacancy.edge(g.assign(total, op("add", v(total), c(SLOT))))
        key = s.declare(call(13, 7, a(args, 4), c(0)), "Visit existing keys.")
        scan = s.loop(op("less", c(0), v(key)))
        retained, _ = scan.branch(different(v(key), a(args, 1)))
        retained.edge(g.assign(total, op("add", v(total), op("add", c(8), call(13, 3, a(args, 4), v(key))))))
        scan.edge(g.assign(key, call(13, 7, a(args, 4), v(key))))
        return le(v(total), c(PAGE_SIZE)), s.position

    fits_fn, fits_args = g.function(
        16, ("int64",) * 5, "int64", "Check whether a staged put fits after compaction.", fits_put)

    def merge_fits(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the proposed adjacent merge.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), a(args, 3), a(args, 4), a(args, 5))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), c(PAGE_SIZE)), state, "bounds_exception")
        _, child = locate(s, args, 1, 3, 4)
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        count = s.declare(field(a(args, 3), c(8)), "Read the checked root entry count.")
        cursor = s.declare(c(0), "Find the routed child.")
        index = s.declare(c(-1), "Record its root entry index.")
        scan = s.loop(op("less", v(cursor), v(count)))
        entry_child = field(a(args, 3), op("add", route_entry(v(cursor)), c(8)))
        match, _ = scan.branch(eq(entry_child, v(child)))
        match.edge(g.assign(index, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(index)), state, "binary_format_exception")
        next_index = s.declare(op("add", v(index), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), state, "bounds_exception")
        right = s.declare(field(a(args, 3), op("add", route_entry(v(next_index)), c(8))), "Read the right child.")
        s.edge(call(18, 4, a(args, 0), v(right), a(args, 5)))
        total = s.declare(c(RECORD_HEADER), "Measure the compacted merged page.")
        found = s.declare(c(0), "Require the deleted key to exist in the pair.")
        for buffer in (4, 5):
            key = s.declare(call(13, 7, a(args, buffer), c(0)), "Visit live keys in order.")
            loop = s.loop(op("less", c(0), v(key)))
            removed, retained = loop.branch(eq(v(key), a(args, 2)))
            removed.edge(g.assign(found, c(1)))
            size = call(13, 3, a(args, buffer), v(key))
            retained.edge(g.assign(total, op("add", v(total), op("add", c(SLOT + 8), size))))
            loop.edge(g.assign(key, call(13, 7, a(args, buffer), v(key))))
        s.require(eq(v(found), c(1)), state, "bounds_exception")
        return le(v(total), c(PAGE_SIZE)), s.position

    merge_fits_fn, merge_fits_args = g.function(
        17, ("int64",) * 6, "int64", "Check whether staged neighbors fit after deletion.", merge_fits)

    def stage_split(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Keep batch buffers separate from the split inputs and outputs.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in range(5, 12)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 10)), c(16)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 11)), c(2 * PAGE_SIZE)), state, "bounds_exception")
        pivot = s.declare(g.call(pivot_fn, pivot_args,
                                 (a(args, 0), a(args, 1), a(args, 4), a(args, 5), a(args, 6))),
                          "Choose a size-aware split point.")
        child = s.declare(g.call(split_fn, split_args,
                                 (*(a(args, index) for index in range(5)), v(pivot),
                                  *(a(args, index) for index in range(5, 10)))),
                          "Plan the new root and both leaf images.")
        s.edge(call(9, 15, a(args, 10), c(0), c(1)))
        s.edge(call(9, 15, a(args, 10), c(8), v(child)))
        s.edge(g.native_call(6, 15, a(args, 5), c(0), a(args, 11), c(0), c(PAGE_SIZE)))
        s.edge(g.native_call(6, 15, a(args, 7), c(0), a(args, 11), c(PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(18, 12, a(args, 0), a(args, 10), a(args, 11)))
        return v(child), s.position

    stage_split_fn, stage_split_args = g.function(
        18, ("int64",) * 12, "int64", "Choose, plan and atomically stage a split and put.", stage_split)

    def stage_merge_delete(block, args):
        s = Steps(block)
        _, child = locate(s, args, 1, 2, 3)
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        pages = s.declare(call(11, 6, v(cache)), "Identify the physical tail.")
        tail = s.declare(op("subtract", v(pages), c(1)), "Remove the last page.")
        right = s.declare(g.call(merge_fn, merge_args, tuple(a(args, index) for index in range(8))),
                          "Plan the adjacent merge and deletion.")
        retained = s.declare(v(child), "Select the retained merged-page ID.")
        left_tail, _ = s.branch(eq(v(child), v(tail)))
        left_tail.edge(g.assign(retained, v(right)))
        entries = s.declare(c(2), "Include the root and merged leaf.")
        relocate, _ = s.branch(op("multiply", different(v(child), v(tail)), different(v(right), v(tail))))
        relocate.edge(g.assign(entries, c(3)))
        removals = s.declare(c(0), "Track temporary buffers for cleanup.")
        indexes = s.declare(c(0), "Track the ordered page IDs.")
        images = s.declare(c(0), "Track the ordered page images.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.assign(removals, g.native_call(6, 10, c(8))))
        body.edge(g.assign(indexes, g.native_call(6, 10, op("multiply", v(entries), c(8)))))
        body.edge(g.assign(images, g.native_call(6, 10, op("multiply", v(entries), c(PAGE_SIZE)))))
        body.edge(call(9, 15, v(removals), c(0), v(tail)))
        body.edge(call(9, 15, v(indexes), c(0), c(1)))
        body.edge(g.native_call(6, 15, a(args, 2), c(0), v(images), c(0), c(PAGE_SIZE)))
        extra, simple = body.branch(eq(v(entries), c(3)))
        before, after = extra.branch(op("less", v(retained), v(right)))
        for branch, first_id, first_buffer, second_id, second_buffer in (
            (before, v(retained), a(args, 6), v(right), a(args, 5)),
            (after, v(right), a(args, 5), v(retained), a(args, 6)),
        ):
            branch.edge(call(9, 15, v(indexes), c(8), first_id))
            branch.edge(call(9, 15, v(indexes), c(16), second_id))
            branch.edge(g.native_call(6, 15, first_buffer, c(0), v(images), c(PAGE_SIZE), c(PAGE_SIZE)))
            branch.edge(g.native_call(6, 15, second_buffer, c(0), v(images), c(2 * PAGE_SIZE), c(PAGE_SIZE)))
        simple.edge(call(9, 15, v(indexes), c(8), v(retained)))
        simple.edge(g.native_call(6, 15, a(args, 6), c(0), v(images), c(PAGE_SIZE), c(PAGE_SIZE)))
        body.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals):
            allocated, _ = cleanup.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(right), s.position

    stage_merge_fn, stage_merge_args = g.function(
        19, ("int64",) * 8, "int64", "Plan and atomically stage an adjacent merge and deletion.",
        stage_merge_delete)

    def automatic_put(block, args):
        s = Steps(block)
        fits = s.declare(g.call(fits_fn, fits_args,
                                (a(args, 0), a(args, 1), a(args, 4), a(args, 5), a(args, 6))),
                         "Select an in-place update or split.")
        result = s.declare(c(0), "Report whether a new page is needed.")
        inplace, split = s.branch(eq(v(fits), c(1)))
        inplace.edge(g.call(put_fn, put_args, (*(a(args, index) for index in range(7)), a(args, 9))))
        split.edge(g.call(stage_split_fn, stage_split_args, tuple(a(args, index) for index in range(12))))
        split.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(20, ("int64",) * 12, "int64",
               "Stage a put in place or split the leaf when necessary.", automatic_put)

    def automatic_delete(block, args):
        s = Steps(block)
        state, child = locate(s, args, 1, 2, 3)
        found = s.declare(call(13, 2, a(args, 3), a(args, 1)), "Check whether the key exists.")
        result = s.declare(c(0), "Report absence, in-place deletion or a merge.")
        present, _ = s.branch(le(c(0), v(found)))
        count = present.declare(field(a(args, 2), c(8)), "Inspect the number of root entries.")
        has_neighbor, alone = present.branch(op("less", c(1), v(count)))
        alone.edge(g.call(delete_fn, delete_args, (a(args, 0), a(args, 1), a(args, 2), a(args, 3))))
        alone.edge(g.assign(result, c(1)))
        cursor = has_neighbor.declare(c(0), "Find the routed entry.")
        index = has_neighbor.declare(c(-1), "Record the routed entry.")
        scan = has_neighbor.loop(op("less", v(cursor), v(count)))
        entry_child = field(a(args, 2), op("add", route_entry(v(cursor)), c(8)))
        match, _ = scan.branch(eq(entry_child, v(child)))
        match.edge(g.assign(index, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        has_neighbor.require(le(c(0), v(index)), state, "binary_format_exception")
        range_key = has_neighbor.declare(a(args, 1), "Prefer the right neighbor.")
        _, last = has_neighbor.branch(op("less", op("add", v(index), c(1)), v(count)))
        last.edge(g.assign(range_key, field(a(args, 2), route_entry(op("subtract", v(index), c(1))))))
        fits = has_neighbor.declare(g.call(merge_fits_fn, merge_fits_args,
                                           (a(args, 0), v(range_key), a(args, 1), a(args, 2),
                                            a(args, 3), a(args, 4))),
                                    "Check the selected adjacent pair after deletion.")
        too_large, _ = has_neighbor.branch(eq(v(fits), c(0)))
        has_left, _ = too_large.branch(op("less", c(0), v(index)))
        has_right, _ = has_left.branch(op("less", op("add", v(index), c(1)), v(count)))
        has_right.edge(g.assign(range_key, field(a(args, 2), route_entry(op("subtract", v(index), c(1))))))
        has_right.edge(g.assign(fits, g.call(
            merge_fits_fn, merge_fits_args,
            (a(args, 0), v(range_key), a(args, 1), a(args, 2), a(args, 3), a(args, 4)))))
        merge, separate = has_neighbor.branch(eq(v(fits), c(1)))
        merge.edge(g.call(stage_merge_fn, stage_merge_args,
                          (a(args, 0), v(range_key), *(a(args, index) for index in range(2, 7)),
                           a(args, 1))))
        merge.edge(g.assign(result, c(2)))
        separate.edge(g.call(delete_fn, delete_args, (a(args, 0), a(args, 1), a(args, 2), a(args, 3))))
        separate.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(21, ("int64",) * 7, "int64",
               "Stage deletion and merge a fitting adjacent pair.", automatic_delete)
    document = g.document()
    document["metadata"][0]["library_id"] = 19
    return document


if __name__ == "__main__":
    print_document(build())
