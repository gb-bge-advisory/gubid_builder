"""Generate bitmap-backed leaf splits for directory-backed shared trees."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_node_store import MAX_INLINE
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER, MAX_ENTRIES
from scripts.generate_value_envelope import HEADER as VALUE_HEADER


def build():
    g = Graph()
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
        (9, ((14, 2),)), (13, ((2, 2), (3, 2), (4, 4), (5, 6), (6, 2), (7, 2), (8, 2), (11, 4), (12, 3))),
        (14, ((2, 1), (3, 2), (6, 4), (7, 2))), (18, ((4, 3), (5, 3), (6, 2), (9, 1))),
        (23, ((1, 4), (3, 1))), (26, ((1, 7), (2, 4))), (43, ((5, 8),)),
        (44, ((4, 2), (8, 1))), (45, ((1, 8), (2, 14))),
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

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
        return g.call(function, definitions, values)

    def entry(index):
        return op("add", c(HEADER), op("multiply", index, c(ENTRY)))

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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def split(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate every source and work buffer.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 5, *range(9, 21))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index, size in ((1, PAGE_SIZE), (9, PAGE_SIZE), (10, PAGE_SIZE), (11, PAGE_SIZE),
                            (13, PAGE_SIZE), (14, PAGE_SIZE), (15, PAGE_SIZE),
                            (17, PAGE_SIZE), (18, PAGE_SIZE), (19, 16), (20, 2 * PAGE_SIZE)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 7)), state, "bounds_exception")
        s.require(le(a(args, 7), c(MAX_INLINE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 16)), op("add", c(VALUE_HEADER), a(args, 7))),
                  state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(9, 13)),
                    a(args, 17)))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        bitmap_id = s.declare(call(44, 8, a(args, 1)), "Read the shared bitmap ID.")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 9)))
        child = s.declare(call(14, 3, a(args, 9), a(args, 4)), "Find the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 10)))
        existing = s.declare(call(13, 2, a(args, 10), a(args, 4)), "Find the existing key.")
        present, _ = s.branch(le(c(0), v(existing)))
        length = present.declare(call(13, 3, a(args, 10), a(args, 4)), "Measure the old envelope.")
        old = present.declare(g.native_call(6, 10, v(length)), "Allocate the old envelope.")
        old_body, old_cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        old_body.edge(call(13, 4, a(args, 10), a(args, 4), v(old), c(0)))
        old_body.require(eq(call(23, 3, v(old)), c(0)), state, "bounds_exception")
        old_cleanup.edge(g.native_call(6, 17, v(old)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (old_body.block, old_cleanup.block)))
        s.edge(call(23, 1, a(args, 5), a(args, 6), a(args, 7), a(args, 16)))
        route_count = s.declare(call(14, 2, a(args, 9)), "Count routes.")
        s.require(op("less", v(route_count), c(MAX_ENTRIES)), state, "bounds_exception")
        cursor = s.declare(c(0), "Find the selected route.")
        route = s.declare(c(-1), "Record the selected route.")
        scan = s.loop(op("less", v(cursor), v(route_count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 9), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(route, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(route)), state, "binary_format_exception")
        lower = s.declare(c(0), "Read the exclusive lower routing bound.")
        previous, _ = s.branch(op("less", c(0), v(route)))
        previous.edge(g.assign(lower, call(9, 14, a(args, 9), entry(op("subtract", v(route), c(1))))))
        upper = s.declare(call(9, 14, a(args, 9), entry(v(route))), "Read the inclusive upper bound.")
        s.require(op("less", v(lower), a(args, 8)), state, "numeric_range_exception")
        s.require(op("less", a(args, 8), v(upper)), state, "numeric_range_exception")
        s.edge(call(13, 6, a(args, 10), a(args, 4)))
        s.edge(call(13, 8, a(args, 10), a(args, 15)))
        s.edge(call(13, 11, a(args, 10), a(args, 13), a(args, 14), a(args, 8)))
        left, right = s.branch(le(a(args, 4), a(args, 8)))
        for branch, destination in ((left, a(args, 13)), (right, a(args, 14))):
            branch.edge(call(13, 5, destination, a(args, 4), a(args, 16), c(0),
                             op("add", c(VALUE_HEADER), a(args, 7)), a(args, 15)))
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when no free page exists.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.assign(result, call(26, 1, v(backup), v(bitmap_id), a(args, 14),
                                        *(a(args, i) for i in range(17, 21)))))
        allocated, _ = body.branch(op("less", c(0), v(result)))
        allocated.edge(call(14, 6, a(args, 9), v(route), a(args, 8), v(result)))
        allocated.edge(call(18, 5, v(backup), v(root_id), a(args, 9)))
        allocated.edge(call(18, 5, v(backup), v(child), a(args, 13)))
        allocated.edge(call(43, 5, v(backup), a(args, 2), *(a(args, i) for i in range(9, 13)),
                            v(bitmap_id), a(args, 17)))
        allocated.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    split_fn, split_args = g.function(
        1, ("int64",) * 21, "int64", "Split a shared tree leaf using a free page.", split)

    def automatic_put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the source and all work buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 5, *range(8, 20))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index, size in ((1, PAGE_SIZE), (8, PAGE_SIZE), (9, PAGE_SIZE), (10, PAGE_SIZE),
                            (12, PAGE_SIZE), (13, PAGE_SIZE), (14, PAGE_SIZE), (16, PAGE_SIZE),
                            (17, PAGE_SIZE), (18, 16), (19, 2 * PAGE_SIZE)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 7)), state, "bounds_exception")
        s.require(le(a(args, 7), c(MAX_INLINE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 15)), op("add", c(VALUE_HEADER), a(args, 7))),
                  state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(8, 12)),
                    a(args, 16)))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 8)))
        child = s.declare(call(14, 3, a(args, 8), a(args, 4)), "Find the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        slots = s.declare(call(9, 14, a(args, 9), c(8)), "Count leaf slots.")
        live = s.declare(call(9, 14, a(args, 9), c(16)), "Count live records.")
        found = s.declare(call(13, 2, a(args, 9), a(args, 4)), "Find any existing key.")
        total = s.declare(op("add", c(RECORD_HEADER), op("multiply", c(SLOT), v(slots))),
                          "Measure the compacted leaf.")
        s.edge(g.assign(total, op("add", v(total), op("add", c(8 + VALUE_HEADER), a(args, 7)))))
        missing, _ = s.branch(op("less", v(found), c(0)))
        no_vacancy, _ = missing.branch(eq(v(slots), v(live)))
        no_vacancy.edge(g.assign(total, op("add", v(total), c(SLOT))))
        key = s.declare(call(13, 7, a(args, 9), c(0)), "Visit retained records.")
        records = s.loop(op("less", c(0), v(key)))
        retained, _ = records.branch(eq(eq(v(key), a(args, 4)), c(0)))
        retained.edge(g.assign(total, op("add", v(total),
                                         op("add", c(8), call(13, 3, a(args, 9), v(key))))))
        records.edge(g.assign(key, call(13, 7, a(args, 9), v(key))))
        result = s.declare(c(0), "Return zero for an in-place put.")
        inplace, split = s.branch(le(v(total), c(PAGE_SIZE)))
        inplace.edge(call(45, 2, *(a(args, i) for i in range(8)), *(a(args, i) for i in range(8, 12)),
                          a(args, 16), a(args, 14)))
        count = split.declare(call(14, 2, a(args, 8)), "Check routing capacity.")
        split.require(op("less", v(count), c(MAX_ENTRIES)), state, "bounds_exception")
        cursor = split.declare(c(0), "Find the routed root entry.")
        selected = split.declare(c(-1), "Record the routed root entry.")
        routes = split.loop(op("less", v(cursor), v(count)))
        match, _ = routes.branch(eq(call(9, 14, a(args, 8), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        routes.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        split.require(le(c(0), v(selected)), state, "binary_format_exception")
        upper = split.declare(call(9, 14, a(args, 8), entry(v(selected))), "Read the upper bound.")
        lower = split.declare(c(0), "Read the exclusive lower bound.")
        previous, _ = split.branch(op("less", c(0), v(selected)))
        previous.edge(g.assign(lower, call(9, 14, a(args, 8), entry(op("subtract", v(selected), c(1))))))
        candidate = split.declare(op("add", v(lower), c(1)), "Start with the least legal separator.")
        best = split.declare(c(0), "Remember the best fitting separator.")
        best_load = split.declare(c(PAGE_SIZE + 1), "Minimize the larger compacted leaf.")
        choices = split.loop(op("less", v(candidate), v(upper)))
        left = choices.declare(c(RECORD_HEADER), "Measure the left leaf.")
        right = choices.declare(c(RECORD_HEADER), "Measure the right leaf.")
        new_left, new_right = choices.branch(le(a(args, 4), v(candidate)))
        value_size = op("add", c(SLOT + 8 + VALUE_HEADER), a(args, 7))
        new_left.edge(g.assign(left, op("add", v(left), value_size)))
        new_right.edge(g.assign(right, op("add", v(right), value_size)))
        current = choices.declare(call(13, 7, a(args, 9), c(0)), "Visit existing keys.")
        keys = choices.loop(op("less", c(0), v(current)))
        other, _ = keys.branch(eq(eq(v(current), a(args, 4)), c(0)))
        record = other.declare(op("add", c(SLOT + 8), call(13, 3, a(args, 9), v(current))),
                               "Count each retained record.")
        goes_left, goes_right = other.branch(le(v(current), v(candidate)))
        goes_left.edge(g.assign(left, op("add", v(left), v(record))))
        goes_right.edge(g.assign(right, op("add", v(right), v(record))))
        keys.edge(g.assign(current, call(13, 7, a(args, 9), v(current))))
        left_fits, _ = choices.branch(le(v(left), c(PAGE_SIZE)))
        both_fit, _ = left_fits.branch(le(v(right), c(PAGE_SIZE)))
        load = both_fit.declare(v(left), "Compare the larger leaf.")
        larger, _ = both_fit.branch(op("less", v(left), v(right)))
        larger.edge(g.assign(load, v(right)))
        better, _ = both_fit.branch(op("less", v(load), v(best_load)))
        better.edge(g.assign(best, v(candidate)))
        better.edge(g.assign(best_load, v(load)))
        next_key = choices.declare(call(13, 7, a(args, 9), v(candidate)), "Advance to the next candidate.")
        proposed_later, _ = choices.branch(op("less", v(candidate), a(args, 4)))
        absent, present = proposed_later.branch(eq(v(next_key), c(0)))
        absent.edge(g.assign(next_key, a(args, 4)))
        before, _ = present.branch(op("less", a(args, 4), v(next_key)))
        before.edge(g.assign(next_key, a(args, 4)))
        last, more = choices.branch(eq(v(next_key), c(0)))
        last.edge(g.assign(candidate, v(upper)))
        more.edge(g.assign(candidate, v(next_key)))
        split.require(op("less", c(0), v(best)), state, "bounds_exception")
        split.edge(g.assign(result, g.call(split_fn, split_args,
                                           (*(a(args, i) for i in range(8)), v(best),
                                            *(a(args, i) for i in range(8, 20))))))
        full, _ = split.branch(eq(v(result), c(0)))
        full.edge(g.assign(result, c(-1)))
        return v(result), s.position

    g.function(2, ("int64",) * 20, "int64", "Stage an inline put and split a full shared leaf.", automatic_put)

    def merge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate shared-tree merge buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, *range(5, 12))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (1, 5, 6, 7, 8, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2),
                    a(args, 5), a(args, 6), a(args, 8), a(args, 9), a(args, 11)))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        bitmap = s.declare(call(44, 8, a(args, 1)), "Read the shared bitmap ID.")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), a(args, 4)), "Find the left leaf.")
        count = s.declare(call(14, 2, a(args, 5)), "Count routes.")
        cursor = s.declare(c(0), "Find the left route.")
        selected = s.declare(c(-1), "Record the left route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 5), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right_id = s.declare(call(9, 14, a(args, 5),
                                  op("add", entry(op("add", v(selected), c(1))), c(8))),
                             "Read the right leaf ID.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        s.edge(call(18, 4, a(args, 0), v(right_id), a(args, 7)))
        s.edge(call(13, 12, a(args, 6), a(args, 7), a(args, 10)))
        s.require(eq(call(14, 7, a(args, 5), v(selected)), v(right_id)), state, "binary_format_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(18, 6, v(backup), v(right_id)))
        body.edge(call(26, 2, v(backup), v(bitmap), v(right_id), a(args, 11)))
        body.edge(call(18, 5, v(backup), v(root_id), a(args, 5)))
        body.edge(call(18, 5, v(backup), v(child), a(args, 10)))
        body.edge(call(43, 5, v(backup), a(args, 2), a(args, 5), a(args, 6), a(args, 8),
                       a(args, 9), v(bitmap), a(args, 11)))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(right_id), s.position

    merge_fn, merge_args = g.function(
        3, ("int64",) * 12, "int64", "Merge shared adjacent leaves and release the right page.", merge)

    def fits(block, args):
        s = Steps(block)
        total = s.declare(c(RECORD_HEADER), "Measure the compacted pair.")
        for page_id, buffer in ((1, 3), (2, 4)):
            s.edge(call(18, 4, a(args, 0), a(args, page_id), a(args, buffer)))
            key = s.declare(call(13, 7, a(args, buffer), c(0)), "Visit live keys.")
            keys = s.loop(op("less", c(0), v(key)))
            keys.edge(g.assign(total, op("add", v(total),
                                         op("add", c(SLOT + 8), call(13, 3, a(args, buffer), v(key))))))
            keys.edge(g.assign(key, call(13, 7, a(args, buffer), v(key))))
        return le(v(total), c(PAGE_SIZE)), s.position

    fits_fn, fits_args = g.function(None, ("int64",) * 5, "int64", "Check whether adjacent leaves fit.", fits)

    def merge_neighbor(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Select a fitting shared-tree neighbor.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, *range(5, 12))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (1, 5, 6, 7, 8, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2),
                    a(args, 5), a(args, 6), a(args, 8), a(args, 9), a(args, 11)))
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), v(root), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), a(args, 4)), "Find the target leaf.")
        count = s.declare(call(14, 2, a(args, 5)), "Count routes.")
        cursor = s.declare(c(0), "Find the target route.")
        selected = s.declare(c(-1), "Record the target route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 5), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        candidate = s.declare(c(0), "Prefer the right neighbor, then the left.")
        has_right, _ = s.branch(op("less", op("add", v(selected), c(1)), v(count)))
        right_id = has_right.declare(call(9, 14, a(args, 5),
                                          op("add", entry(op("add", v(selected), c(1))), c(8))),
                                     "Read the right leaf.")
        right_fits = has_right.declare(g.call(fits_fn, fits_args,
                                               (a(args, 0), v(child), v(right_id), a(args, 6), a(args, 7))),
                                       "Check the right pair.")
        choose_right, _ = has_right.branch(eq(v(right_fits), c(1)))
        choose_right.edge(g.assign(candidate, a(args, 4)))
        no_right, _ = s.branch(eq(v(candidate), c(0)))
        has_left, _ = no_right.branch(op("less", c(0), v(selected)))
        previous = has_left.declare(op("subtract", v(selected), c(1)), "Select the left route.")
        left_id = has_left.declare(call(9, 14, a(args, 5), op("add", entry(v(previous)), c(8))),
                                   "Read the left leaf.")
        left_fits = has_left.declare(g.call(fits_fn, fits_args,
                                             (a(args, 0), v(left_id), v(child), a(args, 6), a(args, 7))),
                                     "Check the left pair.")
        choose_left, _ = has_left.branch(eq(v(left_fits), c(1)))
        choose_left.edge(g.assign(candidate, call(9, 14, a(args, 5), entry(v(previous)))))
        result = s.declare(c(0), "Return zero when neither neighbor fits.")
        found, _ = s.branch(op("less", c(0), v(candidate)))
        found.edge(g.assign(result, g.call(merge_fn, merge_args,
                                            (*(a(args, i) for i in range(4)), v(candidate),
                                             *(a(args, i) for i in range(5, 12))))))
        return v(result), s.position

    g.function(4, ("int64",) * 12, "int64", "Merge a fitting adjacent shared-tree leaf.", merge_neighbor)
    document = g.document()
    document["metadata"][0]["library_id"] = 50
    return document


if __name__ == "__main__":
    print_document(build())
