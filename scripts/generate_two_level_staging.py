"""Generate checked, in-memory update staging for two-level pages."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER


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
        (9, ((14, 2),)),
        (11, ((3, 3), (6, 1))),
        (13, ((2, 2), (3, 2), (5, 6), (6, 2), (7, 2), (8, 2), (10, 1), (11, 4), (12, 3))),
        (14, ((1, 2), (2, 1), (3, 2), (6, 4), (7, 2), (8, 3))),
        (15, ((1, 4),)),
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

    def buffers(s, args, indexes, state, source=None):
        for index in indexes:
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
            s.require(eq(eq(a(args, 0), a(args, index)), c(0)), state, "bounds_exception")
        for position, first in enumerate(indexes):
            for second in indexes[position + 1:]:
                s.require(eq(eq(a(args, first), a(args, second)), c(0)), state, "bounds_exception")
        if source is not None:
            for index in (0, *indexes):
                s.require(eq(eq(a(args, source), a(args, index)), c(0)), state, "bounds_exception")

    def checked_route(s, args, root, leaf, state):
        s.edge(external(15, 1, a(args, 0), a(args, 1), a(args, root), a(args, leaf)))
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        child = s.declare(external(14, 3, a(args, root), a(args, 2)), "Route to the source leaf.")
        return child

    def entry_index(s, args, root, child, state):
        count = s.declare(field(a(args, root), c(8)), "Read the checked routing entry count.")
        cursor = s.declare(c(0), "Locate the routed child entry.")
        index = s.declare(c(-1), "Retain its entry index.")
        loop = s.loop(op("less", v(cursor), v(count)))
        candidate = field(a(args, root), op("add", entry(v(cursor)), c(8)))
        found, _ = loop.branch(eq(v(child), candidate))
        found.edge(g.assign(index, v(cursor)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(index)), state, "binary_format_exception")
        return count, index

    def copy_page(source, destination):
        return g.native_call(6, 15, source, c(0), destination, c(0), c(PAGE_SIZE))

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (6, 7, 8, 9), state, source=3)
        child = checked_route(s, args, 6, 7, state)
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 7)))
        s.edge(copy_page(a(args, 7), a(args, 8)))
        s.edge(external(13, 6, a(args, 8), a(args, 2)))
        s.edge(external(13, 8, a(args, 8), a(args, 9)))
        s.edge(external(13, 5, a(args, 8), a(args, 2), a(args, 3), a(args, 4), a(args, 5), a(args, 9)))
        return v(child), s.position

    g.function(1, ("int64",) * 10, "int64", "Stage an insert or replacement in its validated leaf.", put)

    def delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (3, 4, 5), state)
        child = checked_route(s, args, 3, 4, state)
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 4)))
        s.edge(copy_page(a(args, 4), a(args, 5)))
        removed = s.declare(external(13, 6, a(args, 5), a(args, 2)), "Report whether the key existed.")
        result = s.declare(c(0), "Use zero when no update is needed.")
        found, _ = s.branch(op("less", c(0), v(removed)))
        found.edge(g.assign(result, v(child)))
        return v(result), s.position

    g.function(2, ("int64",) * 6, "int64", "Stage deletion from its validated leaf.", delete)

    def split(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (5, 6, 7, 8, 9), state)
        child = checked_route(s, args, 5, 6, state)
        _, index = entry_index(s, args, 5, child, state)
        pages = s.declare(external(11, 6, a(args, 0)), "Reserve the next contiguous page index.")
        s.require(op("less", v(pages), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(a(args, 4), v(pages)), state, "bounds_exception")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 6)))
        s.edge(copy_page(a(args, 5), a(args, 9)))
        s.edge(external(14, 6, a(args, 9), v(index), a(args, 3), a(args, 4)))
        s.edge(external(13, 11, a(args, 6), a(args, 7), a(args, 8), a(args, 3)))
        return v(child), s.position

    split_fn, split_args = g.function(3, ("int64",) * 10, "int64",
                                      "Stage a leaf split and append-only root update.", split)

    def merge_common(block, args, delete_index=None):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (3, 4, 5, 6, 7), state)
        child = checked_route(s, args, 3, 4, state)
        count, index = entry_index(s, args, 3, child, state)
        next_index = s.declare(op("add", v(index), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), state, "bounds_exception")
        right = s.declare(field(a(args, 3), op("add", entry(v(next_index)), c(8))), "Read the right child.")
        pages = s.declare(external(11, 6, a(args, 0)), "Require the right child to be the file tail.")
        s.require(eq(v(right), op("subtract", v(pages), c(1))), state, "bounds_exception")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 4)))
        s.edge(external(11, 3, a(args, 0), v(right), a(args, 5)))
        if delete_index is not None:
            removed_key = s.declare(external(13, 6, a(args, 4), a(args, delete_index)),
                                    "Remove the requested key from either leaf.")
            missing, _ = s.branch(eq(v(removed_key), c(0)))
            missing.edge(g.assign(removed_key, external(13, 6, a(args, 5), a(args, delete_index))))
            s.require(eq(v(removed_key), c(1)), state, "bounds_exception")
        s.edge(external(13, 12, a(args, 4), a(args, 5), a(args, 7)))
        s.edge(copy_page(a(args, 3), a(args, 6)))
        removed = s.declare(external(14, 7, a(args, 6), v(index)), "Remove the right routing entry.")
        s.require(eq(v(removed), v(right)), state, "binary_format_exception")
        return v(child), s.position

    def merge(block, args):
        return merge_common(block, args)

    g.function(4, ("int64",) * 8, "int64", "Stage adjacent leaf merge with tail-only removal.", merge)

    def split_put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (8, 9, 10, 11, 12, 13), state, source=3)
        child = s.declare(g.call(split_fn, split_args, tuple(
            a(args, index) for index in (0, 1, 2, 6, 7, 8, 9, 10, 11, 12))),
            "Stage the split before applying the update.")
        left, right = s.branch(le(a(args, 2), a(args, 6)))
        for side, index in ((left, 10), (right, 11)):
            side.edge(external(13, 6, a(args, index), a(args, 2)))
            side.edge(external(13, 8, a(args, index), a(args, 13)))
            side.edge(external(13, 5, a(args, index), a(args, 2), a(args, 3),
                               a(args, 4), a(args, 5), a(args, 13)))
        return v(child), s.position

    g.function(5, ("int64",) * 14, "int64",
               "Stage an append-only split and its triggering insert or replacement.", split_put)

    def merge_delete(block, args):
        return merge_common(block, args, delete_index=8)

    g.function(6, ("int64",) * 9, "int64",
               "Stage deletion and an adjacent leaf merge with tail-only removal.", merge_delete)

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers and an empty database.")
        buffers(s, args, (1, 2), state)
        pages = s.declare(external(11, 6, a(args, 0)), "Check the locked database page count.")
        s.require(eq(v(pages), c(1)), state, "bounds_exception")
        s.edge(external(14, 1, a(args, 1), c(2)))
        s.edge(external(13, 10, a(args, 2)))
        return c(1), s.position

    g.function(7, ("int64",) * 3, "int64",
               "Stage an empty root and leaf for a header-only database.", initialize)

    def choose_pivot(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated buffers and the proposed value length.")
        buffers(s, args, (4, 5), state)
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), c(PAGE_SIZE)), state, "bounds_exception")
        child = checked_route(s, args, 4, 5, state)
        count, index = entry_index(s, args, 4, child, state)
        s.require(op("less", v(count), c((PAGE_SIZE - HEADER) // ENTRY)), state, "bounds_exception")
        pages = s.declare(external(11, 6, a(args, 0)), "Check that an appended child is addressable.")
        s.require(op("less", v(pages), c(MAX_PAGES)), state, "bounds_exception")
        upper = s.declare(field(a(args, 4), entry(v(index))), "Read the inclusive range upper bound.")
        lower = s.declare(c(0), "Find the exclusive range lower bound.")
        has_previous, _ = s.branch(op("less", c(0), v(index)))
        has_previous.edge(g.assign(lower, field(a(args, 4), entry(op("subtract", v(index), c(1))))))
        candidate = s.declare(op("add", v(lower), c(1)), "Start with the least legal separator.")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 5)))
        best = s.declare(c(0), "Use zero when no separator fits.")
        best_load = s.declare(c(PAGE_SIZE + 1), "Minimize the larger resulting page.")
        choices = s.loop(op("less", v(candidate), v(upper)))
        left = choices.declare(c(RECORD_HEADER), "Measure the compacted left page.")
        right = choices.declare(c(RECORD_HEADER), "Measure the compacted right page.")
        new_left, new_right = choices.branch(le(a(args, 2), v(candidate)))
        new_left.edge(g.assign(left, op("add", v(left), op("add", c(SLOT + 8), a(args, 3)))))
        new_right.edge(g.assign(right, op("add", v(right), op("add", c(SLOT + 8), a(args, 3)))))
        cursor = choices.declare(external(13, 7, a(args, 5), c(0)), "Visit existing keys in order.")
        scan = choices.loop(op("less", c(0), v(cursor)))
        other, _ = scan.branch(eq(eq(v(cursor), a(args, 2)), c(0)))
        record = other.declare(op("add", c(SLOT + 8), external(13, 3, a(args, 5), v(cursor))),
                               "Count each retained slot, key and value.")
        goes_left, goes_right = other.branch(le(v(cursor), v(candidate)))
        goes_left.edge(g.assign(left, op("add", v(left), v(record))))
        goes_right.edge(g.assign(right, op("add", v(right), v(record))))
        scan.edge(g.assign(cursor, external(13, 7, a(args, 5), v(cursor))))
        left_fits, _ = choices.branch(le(v(left), c(PAGE_SIZE)))
        both_fit, _ = left_fits.branch(le(v(right), c(PAGE_SIZE)))
        load = both_fit.declare(v(left), "Compare the larger page to the best candidate.")
        larger, _ = both_fit.branch(op("less", v(left), v(right)))
        larger.edge(g.assign(load, v(right)))
        better, _ = both_fit.branch(op("less", v(load), v(best_load)))
        better.edge(g.assign(best, v(candidate)))
        better.edge(g.assign(best_load, v(load)))
        next_key = choices.declare(external(13, 7, a(args, 5), v(candidate)),
                                   "Advance to the next existing or proposed key.")
        proposed_later, _ = choices.branch(op("less", v(candidate), a(args, 2)))
        missing, present = proposed_later.branch(eq(v(next_key), c(0)))
        missing.edge(g.assign(next_key, a(args, 2)))
        before, _ = present.branch(op("less", a(args, 2), v(next_key)))
        before.edge(g.assign(next_key, a(args, 2)))
        last, more = choices.branch(eq(v(next_key), c(0)))
        last.edge(g.assign(candidate, v(upper)))
        more.edge(g.assign(candidate, v(next_key)))
        s.require(op("less", c(0), v(best)), state, "bounds_exception")
        return v(best), s.position

    g.function(8, ("int64",) * 6, "int64",
               "Choose a compacted-size-aware separator for a staged put.", choose_pivot)

    def verify_complete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated buffers for the fixed-root tree.")
        buffers(s, args, (1, 2), state)
        keys = s.declare(external(15, 1, a(args, 0), c(1), a(args, 1), a(args, 2)),
                         "Validate the root, leaves and key ranges.")
        children = s.declare(external(14, 2, a(args, 1)), "Count the distinct child pages.")
        pages = s.declare(external(11, 6, a(args, 0)), "Check every non-header page is owned.")
        s.require(eq(v(pages), op("add", v(children), c(2))), state, "binary_format_exception")
        return v(keys), s.position

    g.function(9, ("int64",) * 3, "int64",
               "Verify a fixed-root tree accounts for every page.", verify_complete)

    def fits_put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated buffers and the proposed value length.")
        buffers(s, args, (4, 5), state)
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), c(PAGE_SIZE)), state, "bounds_exception")
        child = checked_route(s, args, 4, 5, state)
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 5)))
        slots = s.declare(field(a(args, 5), c(8)), "Count allocated slots after compaction.")
        live = s.declare(field(a(args, 5), c(16)), "Find whether a vacant slot is available.")
        found = s.declare(external(13, 2, a(args, 5), a(args, 2)), "Find the replaced key, if any.")
        total = s.declare(op("add", c(RECORD_HEADER), op("multiply", c(SLOT), v(slots))),
                          "Measure the retained slot directory.")
        total_value = op("add", c(8), a(args, 3))
        s.edge(g.assign(total, op("add", v(total), total_value)))
        missing, _ = s.branch(op("less", v(found), c(0)))
        no_vacancy, _ = missing.branch(eq(v(slots), v(live)))
        no_vacancy.edge(g.assign(total, op("add", v(total), c(SLOT))))
        cursor = s.declare(external(13, 7, a(args, 5), c(0)), "Visit existing keys in order.")
        scan = s.loop(op("less", c(0), v(cursor)))
        retained, _ = scan.branch(eq(eq(v(cursor), a(args, 2)), c(0)))
        retained.edge(g.assign(total, op("add", v(total),
                                         op("add", c(8), external(13, 3, a(args, 5), v(cursor))))))
        scan.edge(g.assign(cursor, external(13, 7, a(args, 5), v(cursor))))
        return le(v(total), c(PAGE_SIZE)), s.position

    g.function(10, ("int64",) * 6, "int64",
               "Check whether a staged insert or replacement fits after compaction.", fits_put)

    def relocating_merge(block, args, delete_index=None):
        s = Steps(block)
        state = s.declare(c(0), "Check isolated staging buffers.")
        buffers(s, args, (3, 4, 5, 6, 7, 8), state)
        child = checked_route(s, args, 3, 4, state)
        count, index = entry_index(s, args, 3, child, state)
        next_index = s.declare(op("add", v(index), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), state, "bounds_exception")
        right = s.declare(field(a(args, 3), op("add", entry(v(next_index)), c(8))),
                          "Read the right child.")
        pages = s.declare(external(11, 6, a(args, 0)), "Find the physical tail page.")
        tail = s.declare(op("subtract", v(pages), c(1)), "Relocate or remove the tail leaf.")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 4)))
        s.edge(external(11, 3, a(args, 0), v(right), a(args, 5)))
        if delete_index is not None:
            removed_key = s.declare(external(13, 6, a(args, 4), a(args, delete_index)),
                                    "Remove the requested key from either leaf.")
            missing, _ = s.branch(eq(v(removed_key), c(0)))
            missing.edge(g.assign(removed_key, external(13, 6, a(args, 5), a(args, delete_index))))
            s.require(eq(v(removed_key), c(1)), state, "bounds_exception")
        s.edge(external(13, 12, a(args, 4), a(args, 5), a(args, 8)))
        s.edge(copy_page(a(args, 3), a(args, 7)))
        removed = s.declare(external(14, 7, a(args, 7), v(index)), "Remove the right routing entry.")
        s.require(eq(v(removed), v(right)), state, "binary_format_exception")
        left_tail, other = s.branch(eq(v(child), v(tail)))
        replaced = left_tail.declare(external(14, 8, a(args, 7), v(index), v(right)),
                                     "Retain the right page when the left page is the physical tail.")
        left_tail.require(eq(v(replaced), v(child)), state, "binary_format_exception")
        _, relocated = other.branch(eq(v(right), v(tail)))
        _, tail_index = entry_index(relocated, args, 7, tail, state)
        relocated.edge(external(11, 3, a(args, 0), v(tail), a(args, 6)))
        old = relocated.declare(external(14, 8, a(args, 7), v(tail_index), v(right)),
                                "Move the physical tail into the removed right page.")
        relocated.require(eq(v(old), v(tail)), state, "binary_format_exception")
        return v(right), s.position

    g.function(11, ("int64",) * 9, "int64",
               "Stage an adjacent merge, relocating the tail if necessary.",
               lambda block, args: relocating_merge(block, args))
    g.function(12, ("int64",) * 10, "int64",
               "Stage deletion and an adjacent merge, relocating the tail if necessary.",
               lambda block, args: relocating_merge(block, args, delete_index=9))

    def merge_fits_after_delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the proposed adjacent merge.")
        buffers(s, args, (4, 5, 6), state)
        child = checked_route(s, args, 4, 5, state)
        count, index = entry_index(s, args, 4, child, state)
        next_index = s.declare(op("add", v(index), c(1)), "Select the adjacent right entry.")
        s.require(op("less", v(next_index), v(count)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 3)), state, "numeric_range_exception")
        right = s.declare(field(a(args, 4), op("add", entry(v(next_index)), c(8))),
                          "Read the right child.")
        s.edge(external(11, 3, a(args, 0), v(child), a(args, 5)))
        s.edge(external(11, 3, a(args, 0), v(right), a(args, 6)))
        total = s.declare(c(RECORD_HEADER), "Measure the compacted merged page.")
        found = s.declare(c(0), "Require the deleted key to exist in the pair.")
        for buffer in (5, 6):
            cursor = s.declare(external(13, 7, a(args, buffer), c(0)), "Visit live keys in order.")
            loop = s.loop(op("less", c(0), v(cursor)))
            removed, retained = loop.branch(eq(v(cursor), a(args, 3)))
            removed.edge(g.assign(found, c(1)))
            size = external(13, 3, a(args, buffer), v(cursor))
            retained.edge(g.assign(total, op("add", v(total), op("add", c(SLOT + 8), size))))
            loop.edge(g.assign(cursor, external(13, 7, a(args, buffer), v(cursor))))
        s.require(eq(v(found), c(1)), state, "bounds_exception")
        return le(v(total), c(PAGE_SIZE)), s.position

    g.function(13, ("int64",) * 7, "int64",
               "Check whether adjacent leaves fit after a specified deletion.", merge_fits_after_delete)
    document = g.document()
    document["metadata"][0]["library_id"] = 16
    return document


if __name__ == "__main__":
    print_document(build())
