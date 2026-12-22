"""Generate a checked fixed-root tree verifier with overflow values."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_allocation_bitmap import CAPACITY as BITMAP_CAPACITY
from scripts.generate_journal import MAX_ENTRIES
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER
from scripts.generate_routing_page import MAX_ENTRIES as MAX_ROUTES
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
        (9, ((10, 3), (11, 1), (12, 1), (14, 2), (15, 3))), (11, ((6, 1), (9, 1))),
        (13, ((1, 1), (2, 2), (3, 2), (4, 4), (5, 6), (6, 2), (7, 2), (8, 2), (9, 2), (10, 1),
              (11, 4), (12, 3))),
        (14, ((1, 2), (2, 1), (3, 2), (6, 4), (7, 2), (8, 3))),
        (18, ((3, 1), (4, 3), (5, 3), (6, 2), (8, 1), (9, 1), (12, 3), (13, 4))),
        (20, ((1, 5), (2, 1), (3, 1), (5, 2))), (21, ((5, 5),)), (22, ((2, 5),)),
        (23, ((1, 4), (2, 3), (3, 1), (4, 1), (5, 1), (6, 5), (10, 4), (11, 6))),
        (25, ((1, 3), (2, 1), (9, 2), (8, 2))),
        (26, ((1, 7), (2, 4))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    for operation in (10, 11):
        function = g.node(K.EXTERNAL_FUNCTION, f"Commit resized write set {operation}.")
        prototype, definitions = g.prototype(("int64",) * 7 + ("text",) * 4, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 18,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[(18, operation)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a fixed-size write set.")
    prototype, definitions = g.prototype(("int64",) * 6 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 18,
                      "external_id": 7, "source": 0, "bundle_version": None})
    imports[(18, 7)] = function, definitions
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])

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

    def entry(index):
        return op("add", c(ROUTING_HEADER), op("multiply", index, c(ENTRY)))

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

    def verify(block, args, growth, shrink=False, bitmap=False):
        s = Steps(block)
        resizing = growth or shrink
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        old_pages = s.declare(call(11, 6, v(cache)), "Count physical pages.")
        pages = s.declare(a(args, 1) if growth else v(old_pages), "Count resulting pages.")
        target = s.declare(a(args, 1) if shrink else v(pages), "Count retained pages.")
        state = s.declare(c(0), "Check isolated work and ownership buffers.")
        root, leaf, overflow, ownership = (a(args, index) for index in
                                           ((3, 4, 5, 6) if resizing else (1, 2, 3, 4)))
        handles = (a(args, 0), v(cache), root, leaf, overflow, ownership)
        if resizing:
            handles += (a(args, 2),)
        if bitmap:
            bitmap_id = a(args, 7 if resizing else 5)
            bitmap_page = a(args, 8 if resizing else 6)
            handles += (bitmap_page,)
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for buffer in (root, leaf, overflow):
            s.require(eq(g.native_call(6, 11, buffer), c(PAGE_SIZE)), state, "bounds_exception")
        if bitmap:
            s.require(eq(g.native_call(6, 11, bitmap_page), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, ownership), v(pages)), state, "bounds_exception")
        s.require(op("less", c(2), v(target)), state, "binary_format_exception")
        if resizing:
            if growth:
                s.require(op("less", v(old_pages), v(pages)), state, "bounds_exception")
                s.require(le(v(pages), c(MAX_PAGES)), state, "bounds_exception")
            else:
                s.require(op("less", v(target), v(old_pages)), state, "bounds_exception")
            staged = s.declare(call(18, 3, a(args, 0)), "Find appended image slots.")
            first_append = s.declare(op("add", v(staged), c(1)), "Skip header and staged-page images.")
            s.require(le(v(first_append), c(MAX_PAGES)), state, "bounds_exception")
            if growth:
                delta = s.declare(op("subtract", v(pages), v(old_pages)), "Count appended pages.")
                s.require(le(v(delta), op("subtract", c(MAX_PAGES), v(first_append))), state, "bounds_exception")
                image_count = s.declare(op("add", v(first_append), v(delta)), "Count replacement images.")
            else:
                image_count = first_append
            s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(image_count), c(PAGE_SIZE))),
                      state, "bounds_exception")
            s.edge(g.native_call(6, 15, a(args, 2), c(0), root, c(0), c(PAGE_SIZE)))
            s.require(eq(call(9, 11, root), v(target)), state, "binary_format_exception")
            s.require(eq(call(9, 12, root), call(11, 9, v(cache))), state, "binary_format_exception")
        if growth:
            existing_root, appended_root = s.branch(op("less", c(1), v(old_pages)))
            existing_root.edge(call(18, 4, a(args, 0), c(1), root))
            root_slot = op("add", v(first_append), op("subtract", c(1), v(old_pages)))
            appended_root.edge(g.native_call(6, 15, a(args, 2), op("multiply", root_slot, c(PAGE_SIZE)),
                                             root, c(0), c(PAGE_SIZE)))
        else:
            s.edge(call(18, 4, a(args, 0), c(1), root))
        count = s.declare(call(14, 2, root), "Validate the root routing page.")
        s.edge(g.native_call(6, 14, ownership, c(0), v(pages), c(0)))
        s.edge(g.native_call(6, 13, ownership, c(0), c(1)))
        s.edge(g.native_call(6, 13, ownership, c(1), c(1)))
        if bitmap:
            s.require(le(c(2), bitmap_id), state, "bounds_exception")
            s.require(op("less", bitmap_id, v(target)), state, "bounds_exception")
            if growth:
                existing_bitmap, appended_bitmap = s.branch(op("less", bitmap_id, v(old_pages)))
                existing_bitmap.edge(call(18, 4, a(args, 0), bitmap_id, bitmap_page))
                bitmap_slot = op("add", v(first_append), op("subtract", bitmap_id, v(old_pages)))
                appended_bitmap.edge(g.native_call(6, 15, a(args, 2), op("multiply", bitmap_slot, c(PAGE_SIZE)),
                                                   bitmap_page, c(0), c(PAGE_SIZE)))
            else:
                s.edge(call(18, 4, a(args, 0), bitmap_id, bitmap_page))
            s.edge(call(25, 2, bitmap_page))
            base = s.declare(call(9, 14, bitmap_page, c(8)), "Read the bitmap range start.")
            bitmap_count = s.declare(call(9, 14, bitmap_page, c(16)), "Read the bitmap range length.")
            s.require(le(v(base), v(target)), state, "binary_format_exception")
            s.require(le(v(bitmap_count), op("subtract", v(target), v(base))),
                      state, "binary_format_exception")
            s.edge(g.native_call(6, 13, ownership, bitmap_id, c(1)))
            bit_index = s.declare(c(0), "Reserve free pages before claiming tree pages.")
            bits = s.loop(op("less", v(bit_index), v(bitmap_count)))
            offset = op("add", c(32), op("divide", v(bit_index), c(8)))
            byte = bits.declare(g.native_call(6, 12, bitmap_page, offset), "Read the bitmap byte.")
            power = bits.declare(c(1), "Select the bitmap bit.")
            shift = bits.declare(c(0), "Compute the bit mask.")
            shifts = bits.loop(op("less", v(shift), op("remainder", v(bit_index), c(8))))
            shifts.edge(g.assign(power, op("multiply", v(power), c(2))))
            shifts.edge(g.assign(shift, op("add", v(shift), c(1))))
            bit = bits.declare(op("remainder", op("divide", v(byte), v(power)), c(2)), "Read the bit.")
            free, _ = bits.branch(eq(v(bit), c(0)))
            free_page = free.declare(op("add", v(base), v(bit_index)), "Find the free page ID.")
            free.require(eq(g.native_call(6, 12, ownership, v(free_page)), c(0)),
                         state, "binary_format_exception")
            free.edge(g.native_call(6, 13, ownership, v(free_page), c(1)))
            bits.edge(g.assign(bit_index, op("add", v(bit_index), c(1))))
        if shrink:
            tail = s.declare(v(target), "Reserve and reject staged pages in the removed tail.")
            removed = s.loop(op("less", v(tail), v(old_pages)))
            removed.require(eq(call(18, 4, a(args, 0), v(tail), overflow), c(0)),
                            state, "bounds_exception")
            removed.edge(g.native_call(6, 13, ownership, v(tail), c(1)))
            removed.edge(g.assign(tail, op("add", v(tail), c(1))))
        cursor = s.declare(c(0), "Claim every leaf before examining overflow references.")
        leaves = s.loop(op("less", v(cursor), v(count)))
        child = leaves.declare(call(9, 14, root, op("add", entry(v(cursor)), c(8))),
                               "Read the leaf page ID.")
        leaves.require(op("less", c(1), v(child)), state, "binary_format_exception")
        leaves.require(op("less", v(child), v(target)), state, "binary_format_exception")
        leaves.require(eq(g.native_call(6, 12, ownership, v(child)), c(0)), state, "binary_format_exception")
        leaves.edge(g.native_call(6, 13, ownership, v(child), c(1)))
        leaves.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(g.assign(cursor, c(0)))
        lower = s.declare(c(0), "Track the exclusive lower routing bound.")
        total = s.declare(c(0), "Count all validated keys.")
        scan = s.loop(op("less", v(cursor), v(count)))
        upper = scan.declare(call(9, 14, root, entry(v(cursor))), "Read the inclusive upper bound.")
        child = scan.declare(call(9, 14, root, op("add", entry(v(cursor)), c(8))),
                             "Read the leaf page ID.")
        if growth:
            existing, appended = scan.branch(op("less", v(child), v(old_pages)))
            existing.edge(call(18, 4, a(args, 0), v(child), leaf))
            slot = op("add", v(first_append), op("subtract", v(child), v(old_pages)))
            appended.edge(g.native_call(6, 15, a(args, 2), op("multiply", slot, c(PAGE_SIZE)),
                                        leaf, c(0), c(PAGE_SIZE)))
        else:
            scan.edge(call(18, 4, a(args, 0), v(child), leaf))
        scan.edge(call(13, 1, leaf))
        key = scan.declare(call(13, 7, leaf, c(0)), "Enumerate keys in the leaf.")
        records = scan.loop(op("less", c(0), v(key)))
        records.require(op("less", v(lower), v(key)), state, "binary_format_exception")
        records.require(le(v(key), v(upper)), state, "binary_format_exception")
        length = records.declare(call(13, 3, leaf, v(key)), "Measure the stored value envelope.")
        envelope = records.declare(g.native_call(6, 10, v(length)), "Allocate the exact envelope buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, leaf, v(key), v(envelope), c(0)))
        kind = body.declare(call(23, 3, v(envelope)), "Validate the tagged value.")
        external, _ = body.branch(eq(v(kind), c(1)))
        if growth:
            external.edge(call(23, 11, v(envelope), a(args, 0), v(pages), a(args, 2), overflow, ownership))
        else:
            external.edge(call(23, 10, v(envelope), a(args, 0), overflow, ownership))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        records.edge(g.assign(total, op("add", v(total), c(1))))
        records.edge(g.assign(key, call(13, 7, leaf, v(key))))
        scan.edge(g.assign(lower, v(upper)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        cursor2 = s.declare(c(0), "Reject every unowned physical page.")
        owned = s.loop(op("less", v(cursor2), v(pages)))
        owned.require(eq(g.native_call(6, 12, ownership, v(cursor2)), c(1)),
                      state, "binary_format_exception")
        owned.edge(g.assign(cursor2, op("add", v(cursor2), c(1))))
        return v(total), s.position

    verify_fn, verify_args = g.function(
        1, ("int64",) * 5, "int64", "Validate a fixed-root tree with uniquely owned overflow values.",
        lambda block, args: verify(block, args, False))
    growth_fn, growth_args = g.function(
        2, ("int64",) * 7, "int64", "Validate a proposed growing tree with overflow values.",
        lambda block, args: verify(block, args, True))

    def commit_growth(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep validation and commit buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 5, 7, 8, 9, 10)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(growth_fn, growth_args,
                      (a(args, 0), a(args, 6), a(args, 5), a(args, 7), a(args, 8), a(args, 9), a(args, 10))))
        return call(18, 10, *(a(args, index) for index in (*range(7), *range(11, 15)))), s.position

    g.function(3, ("int64",) * 11 + ("text",) * 4, "int64",
               "Validate and commit a growing tree with overflow values.", commit_growth)

    def reject_overflow_replacement(s, leaf, key, state):
        found = s.declare(call(13, 2, leaf, key), "Check for an existing value.")
        present, _ = s.branch(le(c(0), v(found)))
        old_length = present.declare(call(13, 3, leaf, key), "Measure the existing envelope.")
        old = present.declare(g.native_call(6, 10, v(old_length)), "Allocate the existing envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, leaf, key, v(old), c(0)))
        body.require(eq(call(23, 3, v(old)), c(0)), state, "bounds_exception")
        cleanup.edge(g.native_call(6, 17, v(old)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))

    def put_inline(block, args, bitmap=False):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep source and work buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in range(5, 11)))
        if bitmap:
            handles += (a(args, 12),)
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (5, 6, 7, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        if bitmap:
            s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (a(args, 0), *(a(args, index) for index in range(5, 9)), a(args, 11), a(args, 12))))
        else:
            s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(5, 9)))))
        child = s.declare(call(14, 3, a(args, 5), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        reject_overflow_replacement(s, a(args, 6), a(args, 1), state)
        s.edge(call(23, 1, a(args, 2), a(args, 3), a(args, 4), a(args, 10)))
        s.edge(call(13, 6, a(args, 6), a(args, 1)))
        s.edge(call(13, 8, a(args, 6), a(args, 9)))
        size = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the new envelope.")
        s.edge(call(13, 5, a(args, 6), a(args, 1), a(args, 10), c(0), v(size), a(args, 9)))
        s.edge(call(18, 5, a(args, 0), v(child), a(args, 6)))
        return v(child), s.position

    put_fn, put_args = g.function(4, ("int64",) * 11, "int64",
                                  "Stage an inline value without orphaning an overflow chain.", put_inline)

    def commit_fixed(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep validation and commit buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(3, 10)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args,
                      (a(args, 0), a(args, 6), a(args, 7), a(args, 8), a(args, 9))))
        return call(18, 7, *(a(args, index) for index in (*range(6), *range(10, 14)))), s.position

    g.function(5, ("int64",) * 10 + ("text",) * 4, "int64",
               "Validate and commit a fixed-size tree with overflow values.", commit_fixed)

    def get_value(block, args, copy, bitmap=False):
        s = Steps(block)
        if copy:
            cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
            state = s.declare(c(0), "Keep the destination isolated from all borrowed buffers.")
            others = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 6)))
            if bitmap:
                others += (a(args, 9),)
            for other in others:
                s.require(different(a(args, 6), other), state, "bounds_exception")
        if bitmap:
            first = 8 if copy else 6
            s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (a(args, 0), *(a(args, index) for index in range(2, 6)),
                           a(args, first), a(args, first + 1))))
        else:
            s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        envelope_size = s.declare(call(13, 3, a(args, 3), a(args, 1)), "Measure the stored envelope.")
        envelope = s.declare(g.native_call(6, 10, v(envelope_size)), "Allocate the exact envelope buffer.")
        result = s.declare(c(0), "Return the decoded value length.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        body.edge(g.assign(result, call(23, 4, v(envelope))))
        if copy:
            kind = body.declare(call(23, 3, v(envelope)), "Choose inline or overflow reading.")
            inline, external = body.branch(eq(v(kind), c(0)))
            inline.edge(call(23, 6, v(envelope), c(0), a(args, 6), a(args, 7), v(result)))
            first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
            actual = external.declare(call(21, 5, a(args, 0), v(first), a(args, 4), a(args, 6), a(args, 7)),
                                      "Read the staged overflow chain.")
            external.require(eq(v(actual), v(result)), result, "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(6, ("int64",) * 6, "int64", "Return the length of a tagged tree value.",
               lambda block, args: get_value(block, args, False))
    g.function(7, ("int64",) * 8, "int64", "Read an inline or overflow tree value.",
               lambda block, args: get_value(block, args, True))

    def put_overflow(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep the source, images and work buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in range(5, 12)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (5, 6, 7, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(5, 9)))))
        pages = s.declare(call(11, 6, v(cache)), "Append the new chain after the current file.")
        child = s.declare(call(14, 3, a(args, 5), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        reject_overflow_replacement(s, a(args, 6), a(args, 1), state)
        s.edge(call(23, 2, a(args, 4), v(pages), a(args, 10)))
        count = s.declare(call(22, 2, v(pages), a(args, 2), a(args, 3), a(args, 4), a(args, 11)),
                          "Plan contiguous appended overflow images.")
        s.edge(call(13, 6, a(args, 6), a(args, 1)))
        s.edge(call(13, 8, a(args, 6), a(args, 9)))
        s.edge(call(13, 5, a(args, 6), a(args, 1), a(args, 10), c(0), c(VALUE_HEADER), a(args, 9)))
        s.edge(call(18, 5, a(args, 0), v(child), a(args, 6)))
        return v(count), s.position

    overflow_fn, overflow_args = g.function(8, ("int64",) * 12, "int64",
                                            "Stage an overflow reference and plan its contiguous appended pages.",
                                            put_overflow)

    def delete_inline(block, args, bitmap=False):
        s = Steps(block)
        state = s.declare(c(0), "Reject deletion that would orphan an overflow chain.")
        if bitmap:
            s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (a(args, 0), *(a(args, index) for index in range(2, 6)), a(args, 6), a(args, 7))))
        else:
            s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        reject_overflow_replacement(s, a(args, 3), a(args, 1), state)
        removed = s.declare(call(13, 6, a(args, 3), a(args, 1)), "Delete the inline key if present.")
        result = s.declare(c(0), "Return zero when the key is absent.")
        present, _ = s.branch(eq(v(removed), c(1)))
        present.edge(call(18, 5, a(args, 0), v(child), a(args, 3)))
        present.edge(g.assign(result, v(child)))
        return v(result), s.position

    delete_fn, delete_args = g.function(9, ("int64",) * 6, "int64",
                                        "Stage an inline deletion without orphaning an overflow chain.",
                                        delete_inline)

    shrink_fn, shrink_args = g.function(
        10, ("int64",) * 7, "int64", "Validate a proposed shrinking tree with overflow values.",
        lambda block, args: verify(block, args, False, True))

    def commit_shrink(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep validation and commit buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 5, 7, 8, 9, 10)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(shrink_fn, shrink_args,
                      (a(args, 0), a(args, 6), a(args, 5), a(args, 7), a(args, 8), a(args, 9), a(args, 10))))
        return call(18, 11, *(a(args, index) for index in (*range(7), *range(11, 15)))), s.position

    g.function(11, ("int64",) * 11 + ("text",) * 4, "int64",
               "Validate and commit a shrinking tree with overflow values.", commit_shrink)

    def edit_tail_overflow(block, args, replace):
        s = Steps(block)
        state = s.declare(c(0), "Require an exclusively owned contiguous overflow tail.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        if replace:
            handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 3, 4, 5, 6, 9, 10)))
            for position, first_handle in enumerate(handles):
                for second_handle in handles[position + 1:]:
                    s.require(different(first_handle, second_handle), state, "bounds_exception")
            s.require(eq(g.native_call(6, 11, a(args, 9)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        pages = s.declare(call(11, 6, v(cache)), "Find the current file tail.")
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        leaf_staged = s.declare(call(18, 4, a(args, 0), v(child), a(args, 3)), "Load the target leaf.")
        length = s.declare(call(13, 3, a(args, 3), a(args, 1)), "Measure the existing value envelope.")
        envelope = s.declare(g.native_call(6, 10, v(length)), "Allocate the existing envelope.")
        new_pages = s.declare(c(0), "Return the retained page count.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(1)), state, "bounds_exception")
        first = body.declare(call(23, 5, v(envelope)), "Find the first overflow page.")
        cursor = body.declare(v(first), "Follow the already validated chain.")
        lowest = body.declare(v(first), "Find its lowest physical page.")
        tail_count = body.declare(c(0), "Count the chain pages.")
        staged_tail = body.declare(c(0), "Count tail images that must be unstaged.")
        scan = body.loop(op("less", c(0), v(cursor)))
        present = scan.declare(call(18, 4, a(args, 0), v(cursor), a(args, 4)), "Read each tail fragment.")
        scan.edge(g.assign(staged_tail, op("add", v(staged_tail), v(present))))
        lower, _ = scan.branch(op("less", v(cursor), v(lowest)))
        lower.edge(g.assign(lowest, v(cursor)))
        scan.edge(g.assign(tail_count, op("add", v(tail_count), c(1))))
        scan.edge(g.assign(cursor, call(20, 3, a(args, 4))))
        body.require(op("less", v(child), v(lowest)), state, "bounds_exception")
        body.require(eq(v(lowest), op("subtract", v(pages), v(tail_count))), state, "bounds_exception")
        body.require(op("less", v(tail_count), c(MAX_ENTRIES)), state, "bounds_exception")
        staged_count = body.declare(call(18, 3, a(args, 0)), "Count currently staged pages.")
        retained = body.declare(op("subtract", v(staged_count), v(staged_tail)), "Count retained staged pages.")
        absent, _ = body.branch(eq(v(leaf_staged), c(0)))
        absent.edge(g.assign(retained, op("add", v(retained), c(1))))
        body.require(le(v(retained), call(18, 8, a(args, 0))), state, "bounds_exception")
        body.require(le(v(retained), op("subtract", op("subtract", c(MAX_ENTRIES), c(1)), v(tail_count))),
                     state, "bounds_exception")
        removals = body.declare(c(0), "Track temporary batch buffers for cleanup.")
        indexes = body.declare(c(0), "Track the retained leaf index.")
        images = body.declare(c(0), "Track the retained leaf image.")
        apply, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(removals, g.native_call(6, 10, op("multiply", v(tail_count), c(8)))))
        apply.edge(g.assign(indexes, g.native_call(6, 10, c(8))))
        apply.edge(g.assign(images, g.native_call(6, 10, c(PAGE_SIZE))))
        cursor2 = apply.declare(c(0), "Build the ordered tail-removal list.")
        fill = apply.loop(op("less", v(cursor2), v(tail_count)))
        fill.edge(call(9, 15, v(removals), op("multiply", v(cursor2), c(8)), op("add", v(lowest), v(cursor2))))
        fill.edge(g.assign(cursor2, op("add", v(cursor2), c(1))))
        apply.edge(call(13, 6, a(args, 3), a(args, 1)))
        if replace:
            apply.edge(call(23, 1, a(args, 6), a(args, 7), a(args, 8), a(args, 10)))
            apply.edge(call(13, 8, a(args, 3), a(args, 9)))
            size = apply.declare(g.native_call(6, 11, a(args, 10)), "Measure the inline envelope.")
            apply.edge(call(13, 5, a(args, 3), a(args, 1), a(args, 10), c(0), v(size), a(args, 9)))
        apply.edge(call(9, 15, v(indexes), c(0), v(child)))
        apply.edge(g.native_call(6, 15, a(args, 3), c(0), v(images), c(0), c(PAGE_SIZE)))
        apply.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals):
            allocated, _ = release.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (apply.block, release.block)))
        body.edge(g.assign(new_pages, v(lowest)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(new_pages), s.position

    g.function(12, ("int64",) * 6, "int64",
               "Stage deletion of a value whose chain is the contiguous file tail.",
               lambda block, args: edit_tail_overflow(block, args, False))
    g.function(13, ("int64",) * 11, "int64",
               "Stage inline replacement of a value whose chain is the contiguous file tail.",
               lambda block, args: edit_tail_overflow(block, args, True))

    def overwrite_overflow(block, args, resize=False):
        s = Steps(block)
        state = s.declare(c(0), "Require an isolated equal-length overflow replacement.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 3, 4, 5, 6)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 6)), "Validate the input slice.")
        s.require(le(c(0), a(args, 7)), state, "bounds_exception")
        s.require(le(a(args, 7), v(source_size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 8)), state, "bounds_exception")
        s.require(le(a(args, 8), op("subtract", v(source_size), a(args, 7))), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        leaf_staged = s.declare(call(18, 4, a(args, 0), v(child), a(args, 3)), "Load the target leaf.")
        length = s.declare(call(13, 3, a(args, 3), a(args, 1)), "Measure the existing envelope.")
        envelope = s.declare(g.native_call(6, 10, v(length)), "Allocate the existing envelope.")
        result = s.declare(c(0), "Return the number of rewritten pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(1)), state, "bounds_exception")
        if resize:
            body.require(op("less", c(0), a(args, 8)), state, "bounds_exception")
        else:
            body.require(eq(call(23, 4, v(envelope)), a(args, 8)), state, "bounds_exception")
        first = body.declare(call(23, 5, v(envelope)), "Find the first overflow page.")
        cursor = body.declare(v(first), "Count the chain and its staged pages.")
        count = body.declare(c(0), "Count chain pages.")
        staged = body.declare(c(0), "Count already staged chain pages.")
        scan = body.loop(op("less", c(0), v(cursor)))
        present = scan.declare(call(18, 4, a(args, 0), v(cursor), a(args, 4)), "Read the fragment.")
        scan.edge(g.assign(staged, op("add", v(staged), v(present))))
        next_page = scan.declare(call(20, 3, a(args, 4)), "Follow the next validated link.")
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        scan.edge(g.assign(cursor, v(next_page)))
        total = body.declare(op("add", op("subtract", call(18, 3, a(args, 0)), v(staged)), v(count)),
                             "Count all pages after staging.")
        if resize:
            absent, _ = body.branch(eq(v(leaf_staged), c(0)))
            absent.edge(g.assign(total, op("add", v(total), c(1))))
        body.require(le(v(total), call(18, 8, a(args, 0))), state, "bounds_exception")
        body.require(le(v(total), c(MAX_ENTRIES)), state, "bounds_exception")
        if resize:
            body.require(le(a(args, 8), op("multiply", v(count), c(CAPACITY))), state, "bounds_exception")
        batch_count = body.declare(op("add", v(count), c(1)) if resize else v(count),
                                   "Count all batch page images.")
        indexes = body.declare(c(0), "Track batch indexes for cleanup.")
        images = body.declare(c(0), "Track batch images for cleanup.")
        apply, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(indexes, g.native_call(6, 10, op("multiply", v(batch_count), c(8)))))
        apply.edge(g.assign(images, g.native_call(6, 10, op("multiply", v(batch_count), c(PAGE_SIZE)))))
        apply.edge(g.assign(cursor, v(first)))
        position = apply.declare(c(0), "Track the chain position.")
        offset = apply.declare(a(args, 7), "Track the source position.")
        fill = apply.loop(op("less", c(0), v(cursor)))
        fill.edge(call(18, 4, a(args, 0), v(cursor), a(args, 4)))
        size = fill.declare(call(20, 2, a(args, 4)), "Preserve the fragment length.")
        if resize:
            fill.edge(g.assign(size, op("subtract", a(args, 8), op("subtract", v(offset), a(args, 7)))))
            large, _ = fill.branch(op("less", c(CAPACITY), v(size)))
            large.edge(g.assign(size, c(CAPACITY)))
        following = fill.declare(call(20, 3, a(args, 4)), "Preserve the next link.")
        fill.edge(call(9, 15, v(indexes), op("multiply", v(position), c(8)), v(cursor)))
        fill.edge(call(20, 1, a(args, 4), v(following), a(args, 6), v(offset), v(size)))
        fill.edge(g.native_call(6, 15, a(args, 4), c(0), v(images),
                                op("multiply", v(position), c(PAGE_SIZE)), c(PAGE_SIZE)))
        fill.edge(g.assign(offset, op("add", v(offset), v(size))))
        fill.edge(g.assign(position, op("add", v(position), c(1))))
        fill.edge(g.assign(cursor, v(following)))
        if resize:
            apply.edge(call(23, 2, a(args, 8), v(first), v(envelope)))
            apply.edge(call(13, 5, a(args, 3), a(args, 1), v(envelope), c(0), c(VALUE_HEADER), a(args, 4)))
            apply.edge(call(9, 15, v(indexes), op("multiply", v(count), c(8)), v(child)))
            apply.edge(g.native_call(6, 15, a(args, 3), c(0), v(images),
                                    op("multiply", v(count), c(PAGE_SIZE)), c(PAGE_SIZE)))

        def swap(s, left, right):
            left_id = s.declare(call(9, 14, v(indexes), op("multiply", left, c(8))), "Read the first page ID.")
            right_id = s.declare(call(9, 14, v(indexes), op("multiply", right, c(8))), "Read the second page ID.")
            s.edge(call(9, 15, v(indexes), op("multiply", left, c(8)), v(right_id)))
            s.edge(call(9, 15, v(indexes), op("multiply", right, c(8)), v(left_id)))
            s.edge(g.native_call(6, 15, v(images), op("multiply", left, c(PAGE_SIZE)),
                                 a(args, 4), c(0), c(PAGE_SIZE)))
            s.edge(g.native_call(6, 15, v(images), op("multiply", right, c(PAGE_SIZE)),
                                 v(images), op("multiply", left, c(PAGE_SIZE)), c(PAGE_SIZE)))
            s.edge(g.native_call(6, 15, a(args, 4), c(0), v(images),
                                 op("multiply", right, c(PAGE_SIZE)), c(PAGE_SIZE)))

        def sift(s, start, end):
            root = s.declare(start, "Restore the maximum heap below this index.")
            loop = s.loop(op("less", v(root), op("divide", end, c(2))))
            child = loop.declare(op("add", op("multiply", v(root), c(2)), c(1)), "Select a child.")
            other, _ = loop.branch(op("less", op("add", v(child), c(1)), end))
            right_id = other.declare(call(9, 14, v(indexes), op("multiply", op("add", v(child), c(1)), c(8))),
                                     "Read the right child.")
            left_id = other.declare(call(9, 14, v(indexes), op("multiply", v(child), c(8))),
                                    "Read the left child.")
            larger, _ = other.branch(op("less", v(left_id), v(right_id)))
            larger.edge(g.assign(child, op("add", v(child), c(1))))
            root_id = loop.declare(call(9, 14, v(indexes), op("multiply", v(root), c(8))), "Read the parent.")
            child_id = loop.declare(call(9, 14, v(indexes), op("multiply", v(child), c(8))),
                                    "Read the larger child.")
            move, done = loop.branch(op("less", v(root_id), v(child_id)))
            swap(move, v(root), v(child))
            move.edge(g.assign(root, v(child)))
            done.edge(g.assign(root, end))

        start = apply.declare(op("divide", v(batch_count), c(2)), "Heapify the ordered batch.")
        heap = apply.loop(op("less", c(0), v(start)))
        heap.edge(g.assign(start, op("subtract", v(start), c(1))))
        sift(heap, v(start), v(batch_count))
        end = apply.declare(v(batch_count), "Extract page images in increasing page-ID order.")
        sort = apply.loop(op("less", c(1), v(end)))
        sort.edge(g.assign(end, op("subtract", v(end), c(1))))
        swap(sort, c(0), v(end))
        sift(sort, c(0), v(end))
        apply.edge(call(18, 12, a(args, 0), v(indexes), v(images)))
        for buffer in (images, indexes):
            allocated, _ = release.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (apply.block, release.block)))
        body.edge(g.assign(result, v(count)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(14, ("int64",) * 9, "int64",
               "Atomically stage an equal-length overwrite of an overflow chain.", overwrite_overflow)
    resize_value_fn, resize_value_args = g.function(
        15, ("int64",) * 9, "int64",
        "Atomically stage an overflow replacement using its existing pages.",
        lambda block, args: overwrite_overflow(block, args, True))

    def split_value(block, args, external=False):
        s = Steps(block)
        state = s.declare(c(0), "Keep split inputs and outputs isolated.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in range(6, 14)))
        if external:
            handles += (a(args, 14),)
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (6, 7, 8, 10, 11, 12):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(6, 10)))))
        pages = s.declare(call(11, 6, v(cache)), "Append the right leaf.")
        s.require(op("less", v(pages), c(MAX_PAGES)), state, "bounds_exception")
        if external:
            s.require(op("less", v(pages), c(MAX_PAGES - 1)), state, "bounds_exception")
            s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        child = s.declare(call(14, 3, a(args, 6), a(args, 1)), "Locate the selected leaf.")
        leaf_staged = s.declare(call(18, 4, a(args, 0), v(child), a(args, 7)), "Read the selected leaf.")
        root_staged = s.declare(call(18, 4, a(args, 0), c(1), a(args, 6)), "Read the root.")
        total = s.declare(call(18, 3, a(args, 0)), "Count the resulting staged pages.")
        no_leaf, _ = s.branch(eq(v(leaf_staged), c(0)))
        no_leaf.edge(g.assign(total, op("add", v(total), c(1))))
        no_root, _ = s.branch(eq(v(root_staged), c(0)))
        no_root.edge(g.assign(total, op("add", v(total), c(1))))
        s.require(le(v(total), call(18, 8, a(args, 0))), state, "bounds_exception")
        s.require(op("less", v(total), c(MAX_ENTRIES)), state, "bounds_exception")
        reject_overflow_replacement(s, a(args, 7), a(args, 1), state)
        if external:
            first = s.declare(op("add", v(pages), c(1)), "Append the overflow chain after the new leaf.")
            s.edge(call(23, 2, a(args, 4), v(first), a(args, 13)))
            fragments = s.declare(call(22, 2, v(first), a(args, 2), a(args, 3), a(args, 4), a(args, 14)),
                                  "Plan the appended overflow images.")
        else:
            s.edge(call(23, 1, a(args, 2), a(args, 3), a(args, 4), a(args, 13)))
        route_count = s.declare(call(14, 2, a(args, 6)), "Find the routed root entry.")
        route = s.declare(c(0), "Scan the root entries.")
        found = s.declare(c(-1), "Record the routed root entry.")
        scan = s.loop(op("less", v(route), v(route_count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 6), op("add", entry(v(route)), c(8))), v(child)))
        match.edge(g.assign(found, v(route)))
        scan.edge(g.assign(route, op("add", v(route), c(1))))
        s.require(le(c(0), v(found)), state, "binary_format_exception")
        s.edge(call(13, 6, a(args, 7), a(args, 1)))
        s.edge(call(13, 8, a(args, 7), a(args, 12)))
        s.edge(call(13, 11, a(args, 7), a(args, 10), a(args, 11), a(args, 5)))
        encoded_size = s.declare(g.native_call(6, 11, a(args, 13)), "Measure the encoded value.")
        left, right = s.branch(le(a(args, 1), a(args, 5)))
        left.edge(call(13, 5, a(args, 10), a(args, 1), a(args, 13), c(0), v(encoded_size), a(args, 12)))
        right.edge(call(13, 5, a(args, 11), a(args, 1), a(args, 13), c(0), v(encoded_size), a(args, 12)))
        s.edge(call(14, 6, a(args, 6), v(found), a(args, 5), v(pages)))
        indexes = s.declare(c(0), "Track ordered batch indexes.")
        images = s.declare(c(0), "Track staged split images.")
        apply, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(indexes, g.native_call(6, 10, c(16))))
        apply.edge(g.assign(images, g.native_call(6, 10, c(2 * PAGE_SIZE))))
        apply.edge(call(9, 15, v(indexes), c(0), c(1)))
        apply.edge(call(9, 15, v(indexes), c(8), v(child)))
        apply.edge(g.native_call(6, 15, a(args, 6), c(0), v(images), c(0), c(PAGE_SIZE)))
        apply.edge(g.native_call(6, 15, a(args, 10), c(0), v(images), c(PAGE_SIZE), c(PAGE_SIZE)))
        apply.edge(call(18, 12, a(args, 0), v(indexes), v(images)))
        for buffer in (images, indexes):
            allocated, _ = cleanup.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (apply.block, cleanup.block)))
        return op("add", v(fragments), c(1)) if external else v(pages), s.position

    split_fn, split_args = g.function(16, ("int64",) * 14, "int64",
                                      "Stage an inline put and split a tagged leaf using a caller-supplied pivot.",
                                      lambda block, args: split_value(block, args, False))

    def choose_inline_pivot(block, args, bitmap=False):
        s = Steps(block)
        state = s.declare(c(0), "Choose a size-aware split without changing the write set.")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), c(PAGE_SIZE - VALUE_HEADER)), state, "bounds_exception")
        if bitmap:
            s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (a(args, 0), *(a(args, index) for index in range(3, 7)), a(args, 7), a(args, 8))))
        else:
            s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(3, 7)))))
        child = s.declare(call(14, 3, a(args, 3), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
        reject_overflow_replacement(s, a(args, 4), a(args, 1), state)
        count = s.declare(call(14, 2, a(args, 3)), "Check root space for another route.")
        s.require(op("less", v(count), c(MAX_ROUTES)), state, "bounds_exception")
        if not bitmap:
            cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
            s.require(op("less", call(11, 6, v(cache)), c(MAX_PAGES)), state, "bounds_exception")
        route = s.declare(c(0), "Find the routed root entry.")
        selected = s.declare(c(-1), "Record the routed root entry.")
        scan = s.loop(op("less", v(route), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 3), op("add", entry(v(route)), c(8))), v(child)))
        match.edge(g.assign(selected, v(route)))
        scan.edge(g.assign(route, op("add", v(route), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        upper = s.declare(call(9, 14, a(args, 3), entry(v(selected))), "Read the inclusive upper bound.")
        lower = s.declare(c(0), "Find the exclusive lower bound.")
        previous, _ = s.branch(op("less", c(0), v(selected)))
        previous.edge(g.assign(lower, call(9, 14, a(args, 3), entry(op("subtract", v(selected), c(1))))))
        candidate = s.declare(op("add", v(lower), c(1)), "Start with the least legal separator.")
        best = s.declare(c(0), "Return the best fitting separator.")
        best_load = s.declare(c(PAGE_SIZE + 1), "Minimize the larger compacted leaf.")
        choices = s.loop(op("less", v(candidate), v(upper)))
        left = choices.declare(c(RECORD_HEADER), "Measure the left leaf.")
        right = choices.declare(c(RECORD_HEADER), "Measure the right leaf.")
        new_left, new_right = choices.branch(le(a(args, 1), v(candidate)))
        value_size = op("add", c(SLOT + 8 + VALUE_HEADER), a(args, 2))
        new_left.edge(g.assign(left, op("add", v(left), value_size)))
        new_right.edge(g.assign(right, op("add", v(right), value_size)))
        key = choices.declare(call(13, 7, a(args, 4), c(0)), "Visit existing keys in order.")
        keys = choices.loop(op("less", c(0), v(key)))
        other, _ = keys.branch(different(v(key), a(args, 1)))
        record = other.declare(op("add", c(SLOT + 8), call(13, 3, a(args, 4), v(key))),
                               "Count each retained record.")
        goes_left, goes_right = other.branch(le(v(key), v(candidate)))
        goes_left.edge(g.assign(left, op("add", v(left), v(record))))
        goes_right.edge(g.assign(right, op("add", v(right), v(record))))
        keys.edge(g.assign(key, call(13, 7, a(args, 4), v(key))))
        left_fits, _ = choices.branch(le(v(left), c(PAGE_SIZE)))
        both_fit, _ = left_fits.branch(le(v(right), c(PAGE_SIZE)))
        load = both_fit.declare(v(left), "Compare the larger leaf to the best candidate.")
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

    pivot_fn, pivot_args = g.function(17, ("int64",) * 7, "int64",
                                      "Choose a size-aware pivot for a tagged inline put.", choose_inline_pivot)

    split_external_fn, split_external_args = g.function(
        19, ("int64",) * 15, "int64",
        "Stage an overflow put and split a tagged leaf using a caller-supplied pivot.",
        lambda block, args: split_value(block, args, True))

    def automatic_put(block, args, external=False, bitmap=False):
        s = Steps(block)
        state = s.declare(c(0), "Keep input and split buffers isolated.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, index) for index in range(5, 13)))
        if external and not bitmap:
            handles += (a(args, 13),)
        if bitmap:
            handles += tuple(a(args, index) for index in range(14, 18))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (5, 6, 7, 9, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        if bitmap:
            for index, size in ((14, PAGE_SIZE), (15, PAGE_SIZE), (16, 16), (17, 2 * PAGE_SIZE)):
                s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        if external:
            s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        else:
            s.require(le(c(0), a(args, 4)), state, "bounds_exception")
            s.require(le(a(args, 4), c(PAGE_SIZE - VALUE_HEADER)), state, "bounds_exception")
        if bitmap:
            s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (a(args, 0), *(a(args, index) for index in range(5, 9)), a(args, 13), a(args, 14))))
        else:
            s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(5, 9)))))
        child = s.declare(call(14, 3, a(args, 5), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        reject_overflow_replacement(s, a(args, 6), a(args, 1), state)
        slots = s.declare(call(9, 14, a(args, 6), c(8)), "Count leaf slots.")
        live = s.declare(call(9, 14, a(args, 6), c(16)), "Count live records.")
        found = s.declare(call(13, 2, a(args, 6), a(args, 1)), "Locate any existing key.")
        total = s.declare(op("add", c(RECORD_HEADER), op("multiply", c(SLOT), v(slots))),
                          "Measure the compacted leaf.")
        value_size = c(8 + VALUE_HEADER) if external else op("add", c(8 + VALUE_HEADER), a(args, 4))
        s.edge(g.assign(total, op("add", v(total), value_size)))
        missing, _ = s.branch(op("less", v(found), c(0)))
        no_vacancy, _ = missing.branch(eq(v(slots), v(live)))
        no_vacancy.edge(g.assign(total, op("add", v(total), c(SLOT))))
        key = s.declare(call(13, 7, a(args, 6), c(0)), "Visit retained records.")
        scan = s.loop(op("less", c(0), v(key)))
        retained, _ = scan.branch(different(v(key), a(args, 1)))
        retained.edge(g.assign(total, op("add", v(total),
                                        op("add", c(8), call(13, 3, a(args, 6), v(key))))))
        scan.edge(g.assign(key, call(13, 7, a(args, 6), v(key))))
        result = s.declare(c(0), "Return zero for an in-place put or the new right page.")
        inplace, split = s.branch(le(v(total), c(PAGE_SIZE)))
        if external and bitmap:
            inplace.edge(g.assign(result, g.call(reuse_fn, reuse_args,
                                                  (*(a(args, index) for index in range(9)),
                                                   *(a(args, index) for index in range(11, 18))))))
        elif external:
            inplace.edge(g.assign(result, g.call(overflow_fn, overflow_args,
                                                   (*(a(args, index) for index in range(9)),
                                                    a(args, 11), a(args, 12), a(args, 13)))))
        elif bitmap:
            inplace.edge(g.call(bitmap_put_fn, bitmap_put_args,
                                (*(a(args, index) for index in range(9)),
                                 a(args, 11), a(args, 12), a(args, 13), a(args, 14))))
        else:
            inplace.edge(g.call(put_fn, put_args, (*(a(args, index) for index in range(9)),
                                                    a(args, 11), a(args, 12))))
        if bitmap:
            pivot_call = g.call(bitmap_pivot_fn, bitmap_pivot_args,
                                (a(args, 0), a(args, 1), c(0) if external else a(args, 4),
                                 *(a(args, index) for index in range(5, 9)), a(args, 13), a(args, 14)))
        else:
            pivot_call = g.call(pivot_fn, pivot_args,
                                (a(args, 0), a(args, 1), c(0) if external else a(args, 4),
                                 *(a(args, index) for index in range(5, 9))))
        pivot = split.declare(pivot_call, "Choose a fitting split pivot.")
        split_values = (*(a(args, index) for index in range(5)), v(pivot),
                        *(a(args, index) for index in range(5, 13)))
        if external and bitmap:
            split.edge(g.assign(result, g.call(bitmap_split_overflow_fn, bitmap_split_overflow_args,
                                               (*split_values, *(a(args, i) for i in range(13, 18))))))
        elif external:
            split.edge(g.assign(result, g.call(split_external_fn, split_external_args, (*split_values, a(args, 13)))))
        elif bitmap:
            split.edge(g.assign(result, g.call(bitmap_split_fn, bitmap_split_args,
                                               (*split_values, *(a(args, i) for i in range(13, 18))))))
            full, _ = split.branch(eq(v(result), c(0)))
            full.edge(g.assign(result, c(-1)))
        else:
            split.edge(g.assign(result, g.call(split_fn, split_args, split_values)))
        return v(result), s.position

    g.function(18, ("int64",) * 13, "int64",
               "Stage an inline put in place or split its tagged leaf.",
               lambda block, args: automatic_put(block, args, False))
    g.function(20, ("int64",) * 14, "int64",
               "Stage an overflow put in place or split its tagged leaf.",
               lambda block, args: automatic_put(block, args, True))

    def merge_tail_leaves(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Merge adjacent leaves only when one is the physical tail.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 8)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6))))
        pages = s.declare(call(11, 6, v(cache)), "Find the physical tail.")
        tail = s.declare(op("subtract", v(pages), c(1)), "Select the page to reclaim.")
        left = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the left route.")
        root_staged = s.declare(call(18, 4, a(args, 0), c(1), a(args, 2)), "Read the root.")
        count = s.declare(call(14, 2, a(args, 2)), "Read the route count.")
        position = s.declare(c(0), "Find the selected route.")
        selected = s.declare(c(-1), "Record the selected route.")
        scan = s.loop(op("less", v(position), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(position)), c(8))), v(left)))
        match.edge(g.assign(selected, v(position)))
        scan.edge(g.assign(position, op("add", v(position), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 2), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Read the adjacent right child.")
        s.require(op("less", op("add", eq(v(left), v(tail)), eq(v(right), v(tail))), c(2)),
                  state, "binary_format_exception")
        s.require(eq(op("add", eq(v(left), v(tail)), eq(v(right), v(tail))), c(1)), state, "bounds_exception")
        left_staged = s.declare(call(18, 4, a(args, 0), v(left), a(args, 3)), "Read the left leaf.")
        right_staged = s.declare(call(18, 4, a(args, 0), v(right), a(args, 4)), "Read the right leaf.")
        kept = s.declare(v(left), "Retain the non-tail leaf.")
        kept_staged = s.declare(v(left_staged), "Track its staged state.")
        tail_staged = s.declare(v(right_staged), "Track the removed staged page.")
        left_is_tail, _ = s.branch(eq(v(left), v(tail)))
        left_is_tail.edge(g.assign(kept, v(right)))
        left_is_tail.edge(g.assign(kept_staged, v(right_staged)))
        left_is_tail.edge(g.assign(tail_staged, v(left_staged)))
        total = s.declare(op("subtract", call(18, 3, a(args, 0)), v(tail_staged)),
                          "Count pages retained in the write set.")
        no_root, _ = s.branch(eq(v(root_staged), c(0)))
        no_root.edge(g.assign(total, op("add", v(total), c(1))))
        no_kept, _ = s.branch(eq(v(kept_staged), c(0)))
        no_kept.edge(g.assign(total, op("add", v(total), c(1))))
        s.require(le(v(total), call(18, 8, a(args, 0))), state, "bounds_exception")
        s.require(le(v(total), c(MAX_ENTRIES - 2)), state, "bounds_exception")
        s.edge(call(13, 12, a(args, 3), a(args, 4), a(args, 7)))
        s.edge(call(14, 7, a(args, 2), v(selected)))
        replace, _ = s.branch(eq(v(left), v(tail)))
        replace.edge(call(14, 8, a(args, 2), v(selected), v(kept)))
        removals = s.declare(c(0), "Track the tail-removal list.")
        indexes = s.declare(c(0), "Track retained page indexes.")
        images = s.declare(c(0), "Track retained page images.")
        apply, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(removals, g.native_call(6, 10, c(8))))
        apply.edge(g.assign(indexes, g.native_call(6, 10, c(16))))
        apply.edge(g.assign(images, g.native_call(6, 10, c(2 * PAGE_SIZE))))
        apply.edge(call(9, 15, v(removals), c(0), v(tail)))
        apply.edge(call(9, 15, v(indexes), c(0), c(1)))
        apply.edge(call(9, 15, v(indexes), c(8), v(kept)))
        apply.edge(g.native_call(6, 15, a(args, 2), c(0), v(images), c(0), c(PAGE_SIZE)))
        apply.edge(g.native_call(6, 15, a(args, 7), c(0), v(images), c(PAGE_SIZE), c(PAGE_SIZE)))
        apply.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals):
            allocated, _ = cleanup.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (apply.block, cleanup.block)))
        return v(tail), s.position

    merge_tail_fn, merge_tail_args = g.function(
        21, ("int64",) * 8, "int64",
        "Merge adjacent tagged leaves when one is the physical tail.", merge_tail_leaves)

    def merge_relocate_leaf(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Relocate an unrelated tail leaf into the removed right leaf.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 9)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 8):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6))))
        pages = s.declare(call(11, 6, v(cache)), "Find the physical tail.")
        tail = s.declare(op("subtract", v(pages), c(1)), "Select the tail leaf.")
        left = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the selected left route.")
        root_staged = s.declare(call(18, 4, a(args, 0), c(1), a(args, 2)), "Read the root.")
        count = s.declare(call(14, 2, a(args, 2)), "Read the route count.")
        cursor = s.declare(c(0), "Find the selected and tail routes.")
        selected = s.declare(c(-1), "Record the selected route.")
        tail_route = s.declare(c(-1), "Record the tail route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        child = scan.declare(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), "Read a child.")
        chosen, _ = scan.branch(eq(v(child), v(left)))
        chosen.edge(g.assign(selected, v(cursor)))
        is_tail, _ = scan.branch(eq(v(child), v(tail)))
        is_tail.edge(g.assign(tail_route, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(le(c(0), v(tail_route)), state, "bounds_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 2), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Find the removed right leaf.")
        s.require(different(v(left), v(tail)), state, "bounds_exception")
        s.require(different(v(right), v(tail)), state, "bounds_exception")
        left_staged = s.declare(call(18, 4, a(args, 0), v(left), a(args, 3)), "Read the left leaf.")
        right_staged = s.declare(call(18, 4, a(args, 0), v(right), a(args, 4)), "Read the right leaf.")
        tail_staged = s.declare(call(18, 4, a(args, 0), v(tail), a(args, 8)), "Read the relocated leaf.")
        total = s.declare(op("subtract", call(18, 3, a(args, 0)), v(tail_staged)),
                          "Count pages retained in the write set.")
        for present in (root_staged, left_staged, right_staged):
            absent, _ = s.branch(eq(v(present), c(0)))
            absent.edge(g.assign(total, op("add", v(total), c(1))))
        s.require(le(v(total), call(18, 8, a(args, 0))), state, "bounds_exception")
        s.require(le(v(total), c(MAX_ENTRIES - 2)), state, "bounds_exception")
        s.edge(call(13, 12, a(args, 3), a(args, 4), a(args, 7)))
        s.edge(call(14, 7, a(args, 2), v(selected)))
        s.edge(g.assign(cursor, c(0)))
        s.edge(g.assign(tail_route, c(-1)))
        remaining = s.declare(call(14, 2, a(args, 2)), "Find the tail route after merging.")
        rescan = s.loop(op("less", v(cursor), v(remaining)))
        match, _ = rescan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), v(tail)))
        match.edge(g.assign(tail_route, v(cursor)))
        rescan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(tail_route)), state, "binary_format_exception")
        s.edge(call(14, 8, a(args, 2), v(tail_route), v(right)))
        removals = s.declare(c(0), "Track the tail-removal list.")
        indexes = s.declare(c(0), "Track ordered retained indexes.")
        images = s.declare(c(0), "Track ordered retained images.")
        apply, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(removals, g.native_call(6, 10, c(8))))
        apply.edge(g.assign(indexes, g.native_call(6, 10, c(24))))
        apply.edge(g.assign(images, g.native_call(6, 10, c(3 * PAGE_SIZE))))
        apply.edge(call(9, 15, v(removals), c(0), v(tail)))
        apply.edge(call(9, 15, v(indexes), c(0), c(1)))
        apply.edge(g.native_call(6, 15, a(args, 2), c(0), v(images), c(0), c(PAGE_SIZE)))
        left_first, right_first = apply.branch(op("less", v(left), v(right)))
        for branch, first_id, second_id, first_image, second_image in (
            (left_first, v(left), v(right), a(args, 7), a(args, 8)),
            (right_first, v(right), v(left), a(args, 8), a(args, 7)),
        ):
            branch.edge(call(9, 15, v(indexes), c(8), first_id))
            branch.edge(call(9, 15, v(indexes), c(16), second_id))
            branch.edge(g.native_call(6, 15, first_image, c(0), v(images), c(PAGE_SIZE), c(PAGE_SIZE)))
            branch.edge(g.native_call(6, 15, second_image, c(0), v(images), c(2 * PAGE_SIZE), c(PAGE_SIZE)))
        apply.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals):
            allocated, _ = cleanup.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (apply.block, cleanup.block)))
        return v(tail), s.position

    merge_leaf_fn, merge_leaf_args = g.function(
        22, ("int64",) * 9, "int64",
        "Merge tagged leaves and relocate an unrelated tail leaf.", merge_relocate_leaf)

    def find_tail_owner(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Locate the unique owner of a tail overflow page.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(1, 6)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), c(24)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, tuple(a(args, index) for index in range(5))))
        tail = s.declare(op("subtract", call(11, 6, v(cache)), c(1)), "Find the physical tail.")
        count = s.declare(call(14, 2, a(args, 1)), "Enumerate routed leaves.")
        route = s.declare(c(0), "Scan all leaf values.")
        owner = s.declare(c(0), "Record the owning leaf.")
        owner_key = s.declare(c(0), "Record the owning key.")
        previous = s.declare(c(0), "Record the predecessor, or zero when the tail is first.")
        leaves = s.loop(op("less", v(route), v(count)))
        leaf_id = leaves.declare(call(9, 14, a(args, 1), op("add", entry(v(route)), c(8))),
                                 "Read the routed leaf.")
        leaves.edge(call(18, 4, a(args, 0), v(leaf_id), a(args, 2)))
        key = leaves.declare(call(13, 7, a(args, 2), c(0)), "Visit the leaf's keys.")
        records = leaves.loop(op("less", c(0), v(key)))
        size = records.declare(call(13, 3, a(args, 2), v(key)), "Measure the value envelope.")
        envelope = records.declare(g.native_call(6, 10, v(size)), "Allocate the envelope.")
        inspect, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        inspect.edge(call(13, 4, a(args, 2), v(key), v(envelope), c(0)))
        external, _ = inspect.branch(eq(call(23, 3, v(envelope)), c(1)))
        current = external.declare(call(23, 5, v(envelope)), "Follow the validated chain.")
        prior = external.declare(c(0), "Track the previous overflow page.")
        chain = external.loop(op("less", c(0), v(current)))
        found, advance = chain.branch(eq(v(current), v(tail)))
        found.edge(g.assign(owner, v(leaf_id)))
        found.edge(g.assign(owner_key, v(key)))
        found.edge(g.assign(previous, v(prior)))
        found.edge(g.assign(current, c(0)))
        advance.edge(call(18, 4, a(args, 0), v(current), a(args, 3)))
        advance.edge(g.assign(prior, v(current)))
        advance.edge(g.assign(current, call(20, 3, a(args, 3))))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (inspect.block, cleanup.block)))
        records.edge(g.assign(key, call(13, 7, a(args, 2), v(key))))
        leaves.edge(g.assign(route, op("add", v(route), c(1))))
        s.require(op("less", c(0), v(owner)), state, "bounds_exception")
        for offset, result in ((0, owner), (8, owner_key), (16, previous)):
            s.edge(call(9, 15, a(args, 5), c(offset), v(result)))
        return v(tail), s.position

    owner_fn, owner_args = g.function(23, ("int64",) * 6, "int64",
                                      "Locate the owner and predecessor of a physical-tail overflow page.",
                                      find_tail_owner)

    def merge_relocate_overflow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Relocate the tail overflow page into the removed right leaf.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 8, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 9)), c(24)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 12)), c(VALUE_HEADER)), state, "bounds_exception")
        tail = s.declare(g.call(owner_fn, owner_args,
                                (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6), a(args, 9))),
                         "Find the uniquely owned tail overflow page.")
        owner = s.declare(call(9, 14, a(args, 9), c(0)), "Read the owner leaf.")
        owner_key = s.declare(call(9, 14, a(args, 9), c(8)), "Read the owner key.")
        predecessor = s.declare(call(9, 14, a(args, 9), c(16)), "Read the preceding overflow page.")
        left = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the selected left route.")
        root_staged = s.declare(call(18, 4, a(args, 0), c(1), a(args, 2)), "Read the root.")
        count = s.declare(call(14, 2, a(args, 2)), "Read the route count.")
        cursor = s.declare(c(0), "Find the selected route.")
        selected = s.declare(c(-1), "Record the selected route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), v(left)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 2), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Find the removed right leaf.")
        left_staged = s.declare(call(18, 4, a(args, 0), v(left), a(args, 3)), "Read the left leaf.")
        right_staged = s.declare(call(18, 4, a(args, 0), v(right), a(args, 4)), "Read the right leaf.")
        tail_staged = s.declare(call(18, 4, a(args, 0), v(tail), a(args, 8)), "Read the tail fragment.")
        s.edge(call(13, 12, a(args, 3), a(args, 4), a(args, 7)))
        auxiliary = s.declare(c(0), "Record an extra page whose reference must change.")
        auxiliary_staged = s.declare(c(0), "Track the extra page's staged state.")
        first_fragment, later_fragment = s.branch(eq(v(predecessor), c(0)))
        owner_in_left, owner_not_left = first_fragment.branch(eq(v(owner), v(left)))
        owner_in_right, owner_elsewhere = owner_not_left.branch(eq(v(owner), v(right)))

        def update_envelope(branch, target):
            branch.edge(call(13, 4, target, v(owner_key), a(args, 12), c(0)))
            branch.require(eq(call(23, 5, a(args, 12)), v(tail)), state, "binary_format_exception")
            length = branch.declare(call(23, 4, a(args, 12)), "Preserve the logical value length.")
            branch.edge(call(23, 2, v(length), v(right), a(args, 12)))
            branch.edge(call(13, 5, target, v(owner_key), a(args, 12), c(0), c(VALUE_HEADER), a(args, 11)))

        update_envelope(owner_in_left, a(args, 7))
        update_envelope(owner_in_right, a(args, 7))
        owner_elsewhere.edge(g.assign(auxiliary, v(owner)))
        owner_elsewhere.edge(g.assign(auxiliary_staged, call(18, 4, a(args, 0), v(owner), a(args, 10))))
        update_envelope(owner_elsewhere, a(args, 10))
        later_fragment.edge(g.assign(auxiliary, v(predecessor)))
        later_fragment.edge(g.assign(auxiliary_staged, call(18, 4, a(args, 0), v(predecessor), a(args, 10))))
        later_fragment.require(eq(call(20, 3, a(args, 10)), v(tail)), state, "binary_format_exception")
        later_fragment.edge(call(20, 5, a(args, 10), v(right)))
        total = s.declare(op("subtract", call(18, 3, a(args, 0)), v(tail_staged)),
                          "Count pages retained in the write set.")
        for present in (root_staged, left_staged, right_staged):
            absent, _ = s.branch(eq(v(present), c(0)))
            absent.edge(g.assign(total, op("add", v(total), c(1))))
        extra, _ = s.branch(op("less", c(0), v(auxiliary)))
        absent, _ = extra.branch(eq(v(auxiliary_staged), c(0)))
        absent.edge(g.assign(total, op("add", v(total), c(1))))
        s.require(le(v(total), call(18, 8, a(args, 0))), state, "bounds_exception")
        s.require(le(v(total), c(MAX_ENTRIES - 2)), state, "bounds_exception")
        s.edge(call(14, 7, a(args, 2), v(selected)))
        batch_count = s.declare(c(3), "Count the root, merged leaf and relocated fragment.")
        has_extra, _ = s.branch(op("less", c(0), v(auxiliary)))
        has_extra.edge(g.assign(batch_count, c(4)))
        removals = s.declare(c(0), "Track the tail-removal list.")
        indexes = s.declare(c(0), "Track batch indexes.")
        images = s.declare(c(0), "Track batch images.")
        apply, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(removals, g.native_call(6, 10, c(8))))
        apply.edge(g.assign(indexes, g.native_call(6, 10, op("multiply", v(batch_count), c(8)))))
        apply.edge(g.assign(images, g.native_call(6, 10, op("multiply", v(batch_count), c(PAGE_SIZE)))))
        apply.edge(call(9, 15, v(removals), c(0), v(tail)))
        for slot, page, image in ((0, c(1), a(args, 2)), (1, v(left), a(args, 7)), (2, v(right), a(args, 8))):
            apply.edge(call(9, 15, v(indexes), c(slot * 8), page))
            apply.edge(g.native_call(6, 15, image, c(0), v(images), c(slot * PAGE_SIZE), c(PAGE_SIZE)))
        extra_image, _ = apply.branch(op("less", c(0), v(auxiliary)))
        extra_image.edge(call(9, 15, v(indexes), c(24), v(auxiliary)))
        extra_image.edge(g.native_call(6, 15, a(args, 10), c(0), v(images), c(3 * PAGE_SIZE), c(PAGE_SIZE)))
        position = apply.declare(c(0), "Sort the small batch by page ID.")
        order = apply.loop(op("less", v(position), v(batch_count)))
        minimum = order.declare(v(position), "Find the lowest remaining page ID.")
        check = order.declare(op("add", v(position), c(1)), "Scan the remaining indexes.")
        candidates = order.loop(op("less", v(check), v(batch_count)))
        candidate_id = candidates.declare(call(9, 14, v(indexes), op("multiply", v(check), c(8))), "Read an ID.")
        min_id = candidates.declare(call(9, 14, v(indexes), op("multiply", v(minimum), c(8))), "Read the minimum.")
        lower, _ = candidates.branch(op("less", v(candidate_id), v(min_id)))
        lower.edge(g.assign(minimum, v(check)))
        candidates.edge(g.assign(check, op("add", v(check), c(1))))
        swap, _ = order.branch(different(v(position), v(minimum)))
        first_id = swap.declare(call(9, 14, v(indexes), op("multiply", v(position), c(8))), "Read the first ID.")
        second_id = swap.declare(call(9, 14, v(indexes), op("multiply", v(minimum), c(8))), "Read the second ID.")
        swap.edge(call(9, 15, v(indexes), op("multiply", v(position), c(8)), v(second_id)))
        swap.edge(call(9, 15, v(indexes), op("multiply", v(minimum), c(8)), v(first_id)))
        swap.edge(g.native_call(6, 15, v(images), op("multiply", v(position), c(PAGE_SIZE)),
                                a(args, 5), c(0), c(PAGE_SIZE)))
        swap.edge(g.native_call(6, 15, v(images), op("multiply", v(minimum), c(PAGE_SIZE)),
                                v(images), op("multiply", v(position), c(PAGE_SIZE)), c(PAGE_SIZE)))
        swap.edge(g.native_call(6, 15, a(args, 5), c(0), v(images),
                                op("multiply", v(minimum), c(PAGE_SIZE)), c(PAGE_SIZE)))
        order.edge(g.assign(position, op("add", v(position), c(1))))
        apply.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals):
            allocated, _ = cleanup.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (apply.block, cleanup.block)))
        return v(tail), s.position

    merge_overflow_fn, merge_overflow_args = g.function(
        24, ("int64",) * 13, "int64",
        "Merge tagged leaves while relocating the physical-tail overflow page.", merge_relocate_overflow)

    def merge_automatic(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Select a safe tail relocation strategy.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 8, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 9)), c(24)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 12)), c(VALUE_HEADER)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6))))
        tail = s.declare(op("subtract", call(11, 6, v(cache)), c(1)), "Find the physical tail.")
        left = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the selected left leaf.")
        count = s.declare(call(14, 2, a(args, 2)), "Scan routed leaves.")
        cursor = s.declare(c(0), "Visit each route.")
        selected = s.declare(c(-1), "Record the selected route.")
        tail_route = s.declare(c(-1), "Record the tail route when it is a leaf.")
        scan = s.loop(op("less", v(cursor), v(count)))
        child = scan.declare(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), "Read a child.")
        chosen, _ = scan.branch(eq(v(child), v(left)))
        chosen.edge(g.assign(selected, v(cursor)))
        last, _ = scan.branch(eq(v(child), v(tail)))
        last.edge(g.assign(tail_route, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 2), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Read the adjacent right leaf.")
        result = s.declare(c(0), "Return the retained page count.")
        tail_is_leaf, tail_is_overflow = s.branch(le(c(0), v(tail_route)))
        in_pair, elsewhere = tail_is_leaf.branch(
            eq(op("add", eq(v(left), v(tail)), eq(v(right), v(tail))), c(1)))
        in_pair.edge(g.assign(result, g.call(merge_tail_fn, merge_tail_args,
                                               tuple(a(args, index) for index in range(8)))))
        elsewhere.edge(g.assign(result, g.call(merge_leaf_fn, merge_leaf_args,
                                                 tuple(a(args, index) for index in range(9)))))
        tail_is_overflow.edge(g.assign(result, g.call(merge_overflow_fn, merge_overflow_args,
                                                       tuple(a(args, index) for index in range(13)))))
        return v(result), s.position

    merge_auto_fn, merge_auto_args = g.function(
        25, ("int64",) * 13, "int64",
        "Merge adjacent tagged leaves using the appropriate tail relocation.", merge_automatic)

    def delete_and_merge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Stage deletion and merge on a private write set.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(3, 14)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (3, 4, 5, 6, 8, 9, 11, 12):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 10)), c(24)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 13)), c(VALUE_HEADER)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 3), a(args, 4), a(args, 6), a(args, 7))))
        left = s.declare(call(14, 3, a(args, 3), a(args, 1)), "Locate the selected left leaf.")
        target = s.declare(call(14, 3, a(args, 3), a(args, 2)), "Locate the deletion target.")
        count = s.declare(call(14, 2, a(args, 3)), "Find the adjacent route.")
        cursor = s.declare(c(0), "Scan the root entries.")
        selected = s.declare(c(-1), "Record the selected route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 3), op("add", entry(v(cursor)), c(8))), v(left)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 3), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Read the adjacent right leaf.")
        s.require(eq(op("add", eq(v(target), v(left)), eq(v(target), v(right))), c(1)),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the private write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate the private copy.")
        result = s.declare(c(0), "Return the reduced page count.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        removed = body.declare(g.call(delete_fn, delete_args,
                                      (v(backup), a(args, 2), a(args, 3), a(args, 4), a(args, 6), a(args, 7))),
                               "Delete the inline key in the private copy.")
        body.require(op("less", c(0), v(removed)), state, "bounds_exception")
        body.edge(g.assign(result, g.call(merge_auto_fn, merge_auto_args,
                                          (v(backup), a(args, 1),
                                           *(a(args, index) for index in range(3, 14))))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    delete_merge_fn, delete_merge_args = g.function(
        26, ("int64",) * 14, "int64",
        "Atomically delete an inline value and merge its adjacent leaves.", delete_and_merge)

    def merge_fits(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Measure a candidate merge after inline deletion.")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 3)))
        child = s.declare(call(14, 3, a(args, 3), a(args, 1)), "Locate the candidate left leaf.")
        count = s.declare(call(14, 2, a(args, 3)), "Count routes.")
        cursor = s.declare(c(0), "Locate the candidate route.")
        selected = s.declare(c(-1), "Record the candidate route.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 3), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right = s.declare(call(9, 14, a(args, 3), op("add", entry(op("add", v(selected), c(1))), c(8))),
                          "Read the adjacent leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
        s.edge(call(18, 4, a(args, 0), v(right), a(args, 5)))
        total = s.declare(c(RECORD_HEADER), "Measure the compacted merged page.")
        found = s.declare(c(0), "Require the deleted key in the candidate pair.")
        for index in (4, 5):
            key = s.declare(call(13, 7, a(args, index), c(0)), "Visit live keys.")
            loop = s.loop(op("less", c(0), v(key)))
            removed, retained = loop.branch(eq(v(key), a(args, 2)))
            removed.edge(g.assign(found, c(1)))
            retained.edge(g.assign(total, op("add", v(total),
                                             op("add", c(SLOT + 8), call(13, 3, a(args, index), v(key))))))
            loop.edge(g.assign(key, call(13, 7, a(args, index), v(key))))
        s.require(eq(v(found), c(1)), state, "bounds_exception")
        return le(v(total), c(PAGE_SIZE)), s.position

    fits_merge_fn, fits_merge_args = g.function(
        None, ("int64",) * 6, "int64", "Check a tagged merge after deletion.", merge_fits)

    def automatic_delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Select an inline deletion or a fitting neighbor merge.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 8, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 9)), c(24)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 12)), c(VALUE_HEADER)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        found = s.declare(call(13, 2, a(args, 3), a(args, 1)), "Find the requested key.")
        result = s.declare(c(0), "Return zero when absent.")
        present, _ = s.branch(le(c(0), v(found)))
        reject_overflow_replacement(present, a(args, 3), a(args, 1), state)
        count = present.declare(call(14, 2, a(args, 2)), "Count routed leaves.")
        cursor = present.declare(c(0), "Find the target route.")
        selected = present.declare(c(-1), "Record the target route.")
        scan = present.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        present.require(le(c(0), v(selected)), state, "binary_format_exception")
        candidate = present.declare(c(0), "Prefer the fitting right neighbor, then the left.")
        has_right, _ = present.branch(op("less", op("add", v(selected), c(1)), v(count)))
        right_fits = has_right.declare(g.call(fits_merge_fn, fits_merge_args,
                                               (a(args, 0), a(args, 1), a(args, 1),
                                                a(args, 2), a(args, 3), a(args, 4))),
                                       "Check a right merge.")
        choose_right, _ = has_right.branch(eq(v(right_fits), c(1)))
        choose_right.edge(g.assign(candidate, a(args, 1)))
        need_left, _ = present.branch(eq(v(candidate), c(0)))
        has_left, _ = need_left.branch(op("less", c(0), v(selected)))
        left_key = has_left.declare(call(9, 14, a(args, 2), entry(op("subtract", v(selected), c(1)))),
                                    "Route to the left neighbor.")
        left_fits = has_left.declare(g.call(fits_merge_fn, fits_merge_args,
                                             (a(args, 0), v(left_key), a(args, 1),
                                              a(args, 2), a(args, 3), a(args, 4))),
                                     "Check a left merge.")
        choose_left, _ = has_left.branch(eq(v(left_fits), c(1)))
        choose_left.edge(g.assign(candidate, v(left_key)))
        merge, inline = present.branch(op("less", c(0), v(candidate)))
        merge.edge(g.assign(result, g.call(delete_merge_fn, delete_merge_args,
                                            (a(args, 0), v(candidate), a(args, 1),
                                             *(a(args, index) for index in range(2, 13))))))
        inline.edge(g.call(delete_fn, delete_args, (a(args, 0), a(args, 1), a(args, 2), a(args, 3),
                                                    a(args, 5), a(args, 6))))
        inline.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(27, ("int64",) * 13, "int64",
               "Stage inline deletion and choose a fitting adjacent merge.", automatic_delete)

    def compact_edit_overflow(block, args, replace=False):
        s = Steps(block)
        state = s.declare(c(0), "Compact a uniquely owned overflow chain in one shrink.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(2, 7)))
        if replace:
            handles += (a(args, 7), a(args, 10))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 6)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        pages = s.declare(call(11, 6, v(cache)), "Count the original pages.")
        s.require(le(v(pages), c(MAX_ENTRIES)), state, "bounds_exception")
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        size = s.declare(call(13, 3, a(args, 3), a(args, 1)), "Measure the target envelope.")
        envelope = s.declare(g.native_call(6, 10, v(size)), "Allocate the target envelope.")
        result = s.declare(c(0), "Return the reduced page count.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(1)), state, "bounds_exception")
        if replace:
            body.edge(call(23, 1, a(args, 7), a(args, 8), a(args, 9), a(args, 10)))
        current = body.declare(call(23, 5, v(envelope)), "Mark the chain pages for removal.")
        removed = body.declare(c(0), "Count removed pages.")
        chain = body.loop(op("less", c(0), v(current)))
        chain.edge(call(18, 4, a(args, 0), v(current), a(args, 4)))
        chain.edge(g.native_call(6, 13, a(args, 5), v(current), c(0)))
        chain.edge(g.assign(removed, op("add", v(removed), c(1))))
        chain.edge(g.assign(current, call(20, 3, a(args, 4))))
        target = body.declare(op("subtract", v(pages), v(removed)), "Count the retained pages.")
        body.require(op("less", c(2), v(target)), state, "binary_format_exception")
        body.require(le(op("subtract", v(target), c(1)), call(18, 8, a(args, 0))), state, "bounds_exception")
        mapping = body.declare(c(0), "Track the physical-page remapping.")
        removals = body.declare(c(0), "Track removed-tail indexes.")
        indexes = body.declare(c(0), "Track retained page indexes.")
        images = body.declare(c(0), "Track compacted page images.")
        apply, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.assign(mapping, g.native_call(6, 10, op("multiply", v(pages), c(8)))))
        apply.edge(g.assign(removals, g.native_call(6, 10, op("multiply", v(removed), c(8)))))
        apply.edge(g.assign(indexes, g.native_call(6, 10, op("multiply", op("subtract", v(target), c(1)), c(8)))))
        apply.edge(g.assign(images, g.native_call(6, 10,
                                                  op("multiply", op("subtract", v(target), c(1)), c(PAGE_SIZE)))))
        index = apply.declare(c(1), "Initially retain each non-deleted page at its old ID.")
        initialize = apply.loop(op("less", v(index), v(pages)))
        retained, _ = initialize.branch(eq(g.native_call(6, 12, a(args, 5), v(index)), c(1)))
        retained.edge(call(9, 15, v(mapping), op("multiply", v(index), c(8)), v(index)))
        initialize.edge(g.assign(index, op("add", v(index), c(1))))
        hole = apply.declare(c(2), "Fill holes below the new end with retained tail pages.")
        tail = apply.declare(op("subtract", v(pages), c(1)), "Select retained tail pages from the end.")
        holes = apply.loop(op("less", v(hole), v(target)))
        vacant, _ = holes.branch(eq(g.native_call(6, 12, a(args, 5), v(hole)), c(0)))
        skip = vacant.loop(eq(g.native_call(6, 12, a(args, 5), v(tail)), c(0)))
        skip.edge(g.assign(tail, op("subtract", v(tail), c(1))))
        vacant.require(le(v(target), v(tail)), state, "binary_format_exception")
        vacant.edge(call(9, 15, v(mapping), op("multiply", v(tail), c(8)), v(hole)))
        vacant.edge(g.assign(tail, op("subtract", v(tail), c(1))))
        holes.edge(g.assign(hole, op("add", v(hole), c(1))))
        route_count = apply.declare(call(14, 2, a(args, 2)), "Mark original leaf pages.")
        route = apply.declare(c(0), "Visit each original route.")
        mark = apply.loop(op("less", v(route), v(route_count)))
        leaf_id = mark.declare(call(9, 14, a(args, 2), op("add", entry(v(route)), c(8))), "Read a leaf ID.")
        mark.edge(g.native_call(6, 13, a(args, 5), v(leaf_id), c(2)))
        mark.edge(g.assign(route, op("add", v(route), c(1))))
        apply.edge(g.assign(index, c(1)))
        copy = apply.loop(op("less", v(index), v(pages)))
        destination = copy.declare(call(9, 14, v(mapping), op("multiply", v(index), c(8))),
                                   "Find the retained destination.")
        moved, _ = copy.branch(op("less", c(0), v(destination)))
        moved.edge(call(18, 4, a(args, 0), v(index), a(args, 4)))
        moved.edge(g.native_call(6, 15, a(args, 4), c(0), v(images),
                                 op("multiply", op("subtract", v(destination), c(1)), c(PAGE_SIZE)), c(PAGE_SIZE)))
        copy.edge(g.assign(index, op("add", v(index), c(1))))
        apply.edge(g.native_call(6, 15, v(images), c(0), a(args, 2), c(0), c(PAGE_SIZE)))
        apply.edge(g.assign(route, c(0)))
        roots = apply.loop(op("less", v(route), v(route_count)))
        old_leaf = roots.declare(call(9, 14, a(args, 2), op("add", entry(v(route)), c(8))), "Read the old leaf.")
        new_leaf = roots.declare(call(9, 14, v(mapping), op("multiply", v(old_leaf), c(8))),
                                 "Find the relocated leaf.")
        roots.require(op("less", c(0), v(new_leaf)), state, "binary_format_exception")
        relocate, _ = roots.branch(different(v(old_leaf), v(new_leaf)))
        relocate.edge(call(14, 8, a(args, 2), v(route), v(new_leaf)))
        roots.edge(g.assign(route, op("add", v(route), c(1))))
        apply.edge(g.native_call(6, 15, a(args, 2), c(0), v(images), c(0), c(PAGE_SIZE)))
        apply.edge(g.assign(route, c(0)))
        leaves = apply.loop(op("less", v(route), v(route_count)))
        leaf_id = leaves.declare(call(9, 14, a(args, 2), op("add", entry(v(route)), c(8))),
                                 "Read the retained leaf.")
        leaf_offset = leaves.declare(op("multiply", op("subtract", v(leaf_id), c(1)), c(PAGE_SIZE)),
                                     "Locate its compacted image.")
        leaves.edge(g.native_call(6, 15, v(images), v(leaf_offset), a(args, 3), c(0), c(PAGE_SIZE)))
        target_leaf = leaves.declare(call(9, 14, v(mapping), op("multiply", v(child), c(8))),
                                     "Find the deleted key's leaf.")
        deleting, _ = leaves.branch(eq(v(leaf_id), v(target_leaf)))
        deleting.edge(call(13, 6, a(args, 3), a(args, 1)))
        if replace:
            deleting.edge(call(13, 8, a(args, 3), a(args, 6)))
            encoded_size = deleting.declare(g.native_call(6, 11, a(args, 10)), "Measure the inline envelope.")
            deleting.edge(call(13, 5, a(args, 3), a(args, 1), a(args, 10), c(0), v(encoded_size), a(args, 6)))
        key = leaves.declare(call(13, 7, a(args, 3), c(0)), "Update retained overflow references.")
        keys = leaves.loop(op("less", c(0), v(key)))
        length = keys.declare(call(13, 3, a(args, 3), v(key)), "Measure the stored envelope.")
        value = keys.declare(g.native_call(6, 10, v(length)), "Allocate the stored envelope.")
        inspect, free_value = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        inspect.edge(call(13, 4, a(args, 3), v(key), v(value), c(0)))
        external, _ = inspect.branch(eq(call(23, 3, v(value)), c(1)))
        old_first = external.declare(call(23, 5, v(value)), "Find the old first fragment.")
        new_first = external.declare(call(9, 14, v(mapping), op("multiply", v(old_first), c(8))),
                                     "Find its retained destination.")
        external.require(op("less", c(0), v(new_first)), state, "binary_format_exception")
        changed, _ = external.branch(different(v(old_first), v(new_first)))
        logical = changed.declare(call(23, 4, v(value)), "Keep the logical length.")
        changed.edge(call(23, 2, v(logical), v(new_first), v(value)))
        changed.edge(call(13, 5, a(args, 3), v(key), v(value), c(0), c(VALUE_HEADER), a(args, 6)))
        free_value.edge(g.native_call(6, 17, v(value)))
        keys.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (inspect.block, free_value.block)))
        keys.edge(g.assign(key, call(13, 7, a(args, 3), v(key))))
        leaves.edge(g.native_call(6, 15, a(args, 3), c(0), v(images), v(leaf_offset), c(PAGE_SIZE)))
        leaves.edge(g.assign(route, op("add", v(route), c(1))))
        apply.edge(g.assign(index, c(2)))
        fragments = apply.loop(op("less", v(index), v(pages)))
        is_fragment, _ = fragments.branch(eq(g.native_call(6, 12, a(args, 5), v(index)), c(1)))
        new_page = is_fragment.declare(call(9, 14, v(mapping), op("multiply", v(index), c(8))),
                                       "Find the retained overflow page.")
        is_fragment.require(op("less", c(0), v(new_page)), state, "binary_format_exception")
        page_offset = is_fragment.declare(op("multiply", op("subtract", v(new_page), c(1)), c(PAGE_SIZE)),
                                          "Locate its compacted image.")
        is_fragment.edge(g.native_call(6, 15, v(images), v(page_offset), a(args, 4), c(0), c(PAGE_SIZE)))
        old_next = is_fragment.declare(call(20, 3, a(args, 4)), "Read its next link.")
        has_next, _ = is_fragment.branch(op("less", c(0), v(old_next)))
        new_next = has_next.declare(call(9, 14, v(mapping), op("multiply", v(old_next), c(8))),
                                    "Find the next fragment's destination.")
        has_next.require(op("less", c(0), v(new_next)), state, "binary_format_exception")
        changed, _ = has_next.branch(different(v(old_next), v(new_next)))
        changed.edge(call(20, 5, a(args, 4), v(new_next)))
        is_fragment.edge(g.native_call(6, 15, a(args, 4), c(0), v(images), v(page_offset), c(PAGE_SIZE)))
        fragments.edge(g.assign(index, op("add", v(index), c(1))))
        apply.edge(g.assign(index, c(0)))
        old_tail = apply.loop(op("less", v(index), v(removed)))
        old_tail.edge(call(9, 15, v(removals), op("multiply", v(index), c(8)), op("add", v(target), v(index))))
        old_tail.edge(g.assign(index, op("add", v(index), c(1))))
        apply.edge(g.assign(index, c(0)))
        new_indexes = apply.loop(op("less", v(index), op("subtract", v(target), c(1))))
        new_indexes.edge(call(9, 15, v(indexes), op("multiply", v(index), c(8)), op("add", v(index), c(1))))
        new_indexes.edge(g.assign(index, op("add", v(index), c(1))))
        apply.edge(call(18, 13, a(args, 0), v(removals), v(indexes), v(images)))
        for buffer in (images, indexes, removals, mapping):
            allocated, _ = release.branch(op("less", c(0), v(buffer)))
            allocated.edge(g.native_call(6, 17, v(buffer)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (apply.block, release.block)))
        body.edge(g.assign(result, v(target)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(28, ("int64",) * 7, "int64",
               "Stage deletion and full-file compaction of an arbitrary overflow chain.",
               lambda block, args: compact_edit_overflow(block, args, False))
    g.function(29, ("int64",) * 11, "int64",
               "Stage inline replacement and full-file compaction of an arbitrary overflow chain.",
               lambda block, args: compact_edit_overflow(block, args, True))

    def grow_overflow_value(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Grow an overflow value by appending its remaining fragments.")
        cache = s.declare(call(18, 9, a(args, 0)), "Use the bound cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (2, 3, 4, 5, 6, 9, 10, 11)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 10)), c(VALUE_HEADER)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 6)), "Validate the source slice.")
        s.require(le(c(0), a(args, 7)), state, "bounds_exception")
        s.require(le(a(args, 7), v(source_size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 8)), state, "bounds_exception")
        s.require(le(a(args, 8), op("subtract", v(source_size), a(args, 7))), state, "bounds_exception")
        s.edge(g.call(verify_fn, verify_args, (a(args, 0), *(a(args, index) for index in range(2, 6)))))
        pages = s.declare(call(11, 6, v(cache)), "Append after the current file.")
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        s.edge(call(13, 4, a(args, 3), a(args, 1), a(args, 10), c(0)))
        s.require(eq(call(23, 3, a(args, 10)), c(1)), state, "bounds_exception")
        first = s.declare(call(23, 5, a(args, 10)), "Read the existing first page.")
        cursor = s.declare(v(first), "Count the existing chain.")
        last = s.declare(c(0), "Remember its final page.")
        count = s.declare(c(0), "Count reusable fragments.")
        scan = s.loop(op("less", c(0), v(cursor)))
        scan.edge(call(18, 4, a(args, 0), v(cursor), a(args, 4)))
        scan.edge(g.assign(last, v(cursor)))
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        scan.edge(g.assign(cursor, call(20, 3, a(args, 4))))
        capacity = s.declare(op("multiply", v(count), c(CAPACITY)), "Measure existing chain capacity.")
        s.require(op("less", v(capacity), a(args, 8)), state, "bounds_exception")
        s.edge(call(23, 2, a(args, 8), v(first), a(args, 10)))
        extra_length = s.declare(op("subtract", a(args, 8), v(capacity)), "Measure the appended suffix.")
        appended = s.declare(call(22, 2, v(pages), a(args, 6), op("add", a(args, 7), v(capacity)),
                                  v(extra_length), a(args, 11)),
                             "Plan appended overflow images.")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.call(resize_value_fn, resize_value_args,
                         (v(backup), a(args, 1), a(args, 2), a(args, 3), a(args, 4), a(args, 5),
                          a(args, 6), a(args, 7), v(capacity))))
        body.require(op("less", call(18, 3, v(backup)), c(MAX_ENTRIES)), state, "bounds_exception")
        body.edge(call(18, 4, v(backup), v(last), a(args, 4)))
        body.require(eq(call(20, 3, a(args, 4)), c(0)), state, "binary_format_exception")
        body.edge(call(20, 5, a(args, 4), v(pages)))
        body.edge(call(18, 5, v(backup), v(last), a(args, 4)))
        body.edge(call(18, 4, v(backup), v(child), a(args, 3)))
        body.edge(call(23, 2, a(args, 8), v(first), a(args, 10)))
        body.edge(call(13, 5, a(args, 3), a(args, 1), a(args, 10), c(0), c(VALUE_HEADER), a(args, 9)))
        body.edge(call(18, 5, v(backup), v(child), a(args, 3)))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(appended), s.position

    g.function(30, ("int64",) * 12, "int64",
               "Stage growth of an overflow value using existing and appended fragments.", grow_overflow_value)

    def bound(block, args, operation, bitmap=False):
        s = Steps(block)
        if bitmap:
            verification = g.call(bitmap_verify_fn, bitmap_verify_args,
                                  (a(args, 0), *(a(args, i) for i in range(2, 6)), a(args, 6), a(args, 7)))
        else:
            verification = g.call(verify_fn, verify_args, (a(args, 0), *(a(args, i) for i in range(2, 6))))
        state = s.declare(verification, "Validate all tagged values and page ownership before scanning.")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        count = s.declare(call(14, 2, a(args, 2)), "Count the validated routes.")
        cursor = s.declare(c(0), "Scan every leaf.")
        best = s.declare(c(0), "Return zero when no key qualifies.")
        scan = s.loop(op("less", v(cursor), v(count)))
        child = scan.declare(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), "Read the child.")
        scan.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        candidate = scan.declare(call(13, operation, a(args, 3), a(args, 1)), "Find a qualifying key.")
        present, _ = scan.branch(op("less", c(0), v(candidate)))
        if operation == 7:
            empty, previous = present.branch(eq(v(best), c(0)))
            empty.edge(g.assign(best, v(candidate)))
            better, _ = previous.branch(op("less", v(candidate), v(best)))
        else:
            better, _ = present.branch(op("less", v(best), v(candidate)))
        better.edge(g.assign(best, v(candidate)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(best), s.position

    g.function(31, ("int64",) * 6, "int64", "Find the least tagged-tree key strictly above a bound.",
               lambda block, args: bound(block, args, 7))
    g.function(32, ("int64",) * 6, "int64", "Find the greatest tagged-tree key at or below a bound.",
               lambda block, args: bound(block, args, 9))
    bitmap_verify_fn, bitmap_verify_args = g.function(
        33, ("int64",) * 7, "int64",
        "Validate a tagged tree with one allocation bitmap and uniquely owned free pages.",
        lambda block, args: verify(block, args, False, bitmap=True))

    def commit_bitmap(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep validation and commit buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (*range(3, 10), 11)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, index) for index in range(6, 10)), a(args, 10), a(args, 11))))
        return call(18, 7, *(a(args, index) for index in (*range(6), *range(12, 16)))), s.position

    g.function(34, ("int64",) * 12 + ("text",) * 4, "int64",
               "Validate and commit a fixed-size tagged tree with one allocation bitmap.", commit_bitmap)
    bitmap_put_fn, bitmap_put_args = g.function(
        35, ("int64",) * 13, "int64", "Stage an inline value in a bitmap-backed tagged tree.",
        lambda block, args: put_inline(block, args, bitmap=True))
    bitmap_delete_fn, bitmap_delete_args = g.function(
        36, ("int64",) * 8, "int64", "Stage an inline deletion in a bitmap-backed tagged tree.",
        lambda block, args: delete_inline(block, args, bitmap=True))
    g.function(37, ("int64",) * 8, "int64", "Find the least greater key in a bitmap-backed tagged tree.",
               lambda block, args: bound(block, args, 7, bitmap=True))
    g.function(38, ("int64",) * 8, "int64", "Find the floor key in a bitmap-backed tagged tree.",
               lambda block, args: bound(block, args, 9, bitmap=True))
    g.function(39, ("int64",) * 8, "int64", "Measure a value in a bitmap-backed tagged tree.",
               lambda block, args: get_value(block, args, False, bitmap=True))
    g.function(40, ("int64",) * 10, "int64", "Read a value in a bitmap-backed tagged tree.",
               lambda block, args: get_value(block, args, True, bitmap=True))

    def put_reused_overflow(block, args, multi=False):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep source and all work buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, i) for i in range(5, 11)),
                   *(a(args, i) for i in range(12, 16)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index, size in ((5, PAGE_SIZE), (6, PAGE_SIZE), (7, PAGE_SIZE), (9, PAGE_SIZE),
                            (10, VALUE_HEADER), (12, PAGE_SIZE), (13, PAGE_SIZE), (14, 16),
                            (15, 2 * PAGE_SIZE)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        if not multi:
            s.require(le(a(args, 4), c(CAPACITY)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 2)), "Validate the entire source range.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(source_size)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(source_size), a(args, 3))), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, i) for i in range(5, 9)), a(args, 11), a(args, 12))))
        child = s.declare(call(14, 3, a(args, 5), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        reject_overflow_replacement(s, a(args, 6), a(args, 1), state)
        if not multi:
            s.edge(call(20, 1, a(args, 7), c(0), a(args, 2), a(args, 3), a(args, 4)))
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private copy.")
        result = s.declare(c(0), "Return zero when no free page exists.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        if multi:
            remaining = body.declare(a(args, 4), "Build the overflow chain from the end of the source.")
            searching = body.declare(c(1), "Stop once complete or no free page remains.")
            loop = body.loop(eq(v(searching), c(1)))
            chunk = loop.declare(v(remaining), "Limit each fragment to one page.")
            large, _ = loop.branch(op("less", c(CAPACITY), v(chunk)))
            large.edge(g.assign(chunk, c(CAPACITY)))
            start = loop.declare(op("subtract", v(remaining), v(chunk)), "Locate this suffix fragment.")
            loop.edge(call(20, 1, a(args, 7), v(result), a(args, 2), op("add", a(args, 3), v(start)), v(chunk)))
            page = loop.declare(call(26, 1, v(backup), a(args, 11), a(args, 7), a(args, 12),
                                     a(args, 13), a(args, 14), a(args, 15)), "Claim a free page.")
            found, missing = loop.branch(op("less", c(0), v(page)))
            found.edge(g.assign(result, v(page)))
            found.edge(g.assign(remaining, v(start)))
            complete, _ = found.branch(eq(v(remaining), c(0)))
            complete.edge(g.assign(searching, c(0)))
            missing.edge(g.assign(result, c(0)))
            missing.edge(g.assign(searching, c(0)))
        else:
            body.edge(g.assign(result, call(26, 1, v(backup), a(args, 11), a(args, 7), a(args, 12),
                                            a(args, 13), a(args, 14), a(args, 15))))
        allocated, _ = body.branch(op("less", c(0), v(result)))
        allocated.edge(call(18, 4, v(backup), v(child), a(args, 6)))
        allocated.edge(call(23, 2, a(args, 4), v(result), a(args, 10)))
        allocated.edge(call(13, 6, a(args, 6), a(args, 1)))
        allocated.edge(call(13, 8, a(args, 6), a(args, 9)))
        allocated.edge(call(13, 5, a(args, 6), a(args, 1), a(args, 10), c(0), c(VALUE_HEADER), a(args, 9)))
        allocated.edge(call(18, 5, v(backup), v(child), a(args, 6)))
        allocated.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                              (v(backup), *(a(args, i) for i in range(5, 9)), a(args, 11), a(args, 12))))
        allocated.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(41, ("int64",) * 16, "int64",
               "Atomically stage a one-page overflow value using a free bitmap page.", put_reused_overflow)

    def reclaim_overflow(block, args, replace=False):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep work buffers and replacement source isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(2, 7)), a(args, 8))
        if replace:
            handles += (a(args, 9), a(args, 12))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 6, 8):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, i) for i in range(2, 6)), a(args, 7), a(args, 8))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        envelope = s.declare(g.native_call(6, 10, c(VALUE_HEADER)), "Allocate the existing overflow envelope.")
        result = s.declare(c(0), "Count reclaimed pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(1)), state, "bounds_exception")
        first = body.declare(call(23, 5, v(envelope)), "Read the existing chain.")
        if replace:
            body.edge(call(23, 1, a(args, 9), a(args, 10), a(args, 11), a(args, 12)))
        body.edge(call(13, 6, a(args, 3), a(args, 1)))
        if replace:
            body.edge(call(13, 8, a(args, 3), a(args, 6)))
            encoded_size = body.declare(g.native_call(6, 11, a(args, 12)), "Measure the inline envelope.")
            body.edge(call(13, 5, a(args, 3), a(args, 1), a(args, 12), c(0), v(encoded_size), a(args, 6)))
        size = body.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = body.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        apply, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        cursor = apply.declare(v(first), "Release every fragment.")
        chain = apply.loop(op("less", c(0), v(cursor)))
        chain.edge(call(18, 4, v(backup), v(cursor), a(args, 4)))
        following = chain.declare(call(20, 3, a(args, 4)), "Read the next fragment before releasing.")
        chain.edge(call(18, 6, v(backup), v(cursor)))
        chain.edge(call(26, 2, v(backup), a(args, 7), v(cursor), a(args, 8)))
        chain.edge(g.assign(result, op("add", v(result), c(1))))
        chain.edge(g.assign(cursor, v(following)))
        apply.edge(call(18, 5, v(backup), v(child), a(args, 3)))
        apply.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                          (v(backup), *(a(args, i) for i in range(2, 6)), a(args, 7), a(args, 8))))
        apply.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        release.edge(g.native_call(6, 17, v(backup)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (apply.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    reclaim_fn, reclaim_args = g.function(
        42, ("int64",) * 9, "int64", "Delete an overflow value and reclaim its bitmap pages.",
        lambda block, args: reclaim_overflow(block, args))
    g.function(43, ("int64",) * 13, "int64",
               "Replace an overflow value inline and reclaim its bitmap pages.",
               lambda block, args: reclaim_overflow(block, args, True))
    reuse_fn, reuse_args = g.function(
        44, ("int64",) * 16, "int64",
        "Atomically stage an overflow value using one or more free bitmap pages.",
        lambda block, args: put_reused_overflow(block, args, multi=True))

    def replace_reused_overflow(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep source and all work buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, i) for i in range(5, 11)),
                   *(a(args, i) for i in range(12, 16)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 2)), "Validate the complete source slice.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(source_size)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(source_size), a(args, 3))), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when replacement has too few free pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.call(reclaim_fn, reclaim_args,
                         (v(backup), a(args, 1), *(a(args, i) for i in range(5, 10)),
                          a(args, 11), a(args, 12))))
        body.edge(g.assign(result, g.call(reuse_fn, reuse_args,
                                          (v(backup), *(a(args, i) for i in range(1, 16))))))
        success, _ = body.branch(op("less", c(0), v(result)))
        success.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(45, ("int64",) * 16, "int64",
               "Atomically replace an overflow value using reclaimed and free bitmap pages.",
               replace_reused_overflow)
    bitmap_pivot_fn, bitmap_pivot_args = g.function(
        46, ("int64",) * 9, "int64", "Choose an inline split pivot for a bitmap-backed tree.",
        lambda block, args: choose_inline_pivot(block, args, bitmap=True))

    def split_reused_leaf(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep source and split buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, i) for i in range(6, 14)),
                   *(a(args, i) for i in range(15, 19)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index, size in ((6, PAGE_SIZE), (7, PAGE_SIZE), (8, PAGE_SIZE), (10, PAGE_SIZE),
                            (11, PAGE_SIZE), (12, PAGE_SIZE), (15, PAGE_SIZE), (16, PAGE_SIZE),
                            (17, 16), (18, 2 * PAGE_SIZE)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, i) for i in range(6, 10)), a(args, 14), a(args, 15))))
        child = s.declare(call(14, 3, a(args, 6), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 7)))
        reject_overflow_replacement(s, a(args, 7), a(args, 1), state)
        s.edge(call(23, 1, a(args, 2), a(args, 3), a(args, 4), a(args, 13)))
        route_count = s.declare(call(14, 2, a(args, 6)), "Count routes.")
        s.require(op("less", v(route_count), c(MAX_ROUTES)), state, "bounds_exception")
        route = s.declare(c(0), "Find the target route.")
        found = s.declare(c(-1), "Record the target route.")
        scan = s.loop(op("less", v(route), v(route_count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 6), op("add", entry(v(route)), c(8))), v(child)))
        match.edge(g.assign(found, v(route)))
        scan.edge(g.assign(route, op("add", v(route), c(1))))
        s.require(le(c(0), v(found)), state, "binary_format_exception")
        lower = s.declare(c(0), "Read the exclusive lower routing bound.")
        previous, _ = s.branch(op("less", c(0), v(found)))
        previous.edge(g.assign(lower, call(9, 14, a(args, 6), entry(op("subtract", v(found), c(1))))))
        upper = s.declare(call(9, 14, a(args, 6), entry(v(found))), "Read the inclusive upper bound.")
        s.require(op("less", v(lower), a(args, 5)), state, "numeric_range_exception")
        s.require(op("less", a(args, 5), v(upper)), state, "numeric_range_exception")
        s.edge(call(13, 6, a(args, 7), a(args, 1)))
        s.edge(call(13, 8, a(args, 7), a(args, 12)))
        s.edge(call(13, 11, a(args, 7), a(args, 10), a(args, 11), a(args, 5)))
        encoded_size = s.declare(g.native_call(6, 11, a(args, 13)), "Measure the inline envelope.")
        left, right = s.branch(le(a(args, 1), a(args, 5)))
        left.edge(call(13, 5, a(args, 10), a(args, 1), a(args, 13), c(0), v(encoded_size), a(args, 12)))
        right.edge(call(13, 5, a(args, 11), a(args, 1), a(args, 13), c(0), v(encoded_size), a(args, 12)))
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when no free page exists.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.assign(result, call(26, 1, v(backup), a(args, 14), a(args, 11), a(args, 15),
                                        a(args, 16), a(args, 17), a(args, 18))))
        allocated, _ = body.branch(op("less", c(0), v(result)))
        allocated.edge(call(14, 6, a(args, 6), v(found), a(args, 5), v(result)))
        allocated.edge(call(18, 5, v(backup), c(1), a(args, 6)))
        allocated.edge(call(18, 5, v(backup), v(child), a(args, 10)))
        allocated.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                              (v(backup), *(a(args, i) for i in range(6, 10)), a(args, 14), a(args, 15))))
        allocated.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    bitmap_split_fn, bitmap_split_args = g.function(
        47, ("int64",) * 19, "int64",
        "Atomically split a tagged leaf using a free bitmap page.", split_reused_leaf)
    g.function(48, ("int64",) * 18, "int64",
               "Stage an inline put or automatically split using a free bitmap page.",
               lambda block, args: automatic_put(block, args, bitmap=True))

    def merge_bitmap_leaves(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep all merge buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(2, 8)), a(args, 9))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6), a(args, 8), a(args, 9))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the left route.")
        count = s.declare(call(14, 2, a(args, 2)), "Count routes.")
        route = s.declare(c(0), "Find the selected route.")
        selected = s.declare(c(-1), "Record the selected route.")
        scan = s.loop(op("less", v(route), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(route)), c(8))), v(child)))
        match.edge(g.assign(selected, v(route)))
        scan.edge(g.assign(route, op("add", v(route), c(1))))
        s.require(le(c(0), v(selected)), state, "binary_format_exception")
        s.require(op("less", op("add", v(selected), c(1)), v(count)), state, "bounds_exception")
        right_id = s.declare(call(9, 14, a(args, 2),
                                  op("add", entry(op("add", v(selected), c(1))), c(8))),
                             "Read the adjacent right leaf ID.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        s.edge(call(18, 4, a(args, 0), v(right_id), a(args, 4)))
        s.edge(call(13, 12, a(args, 3), a(args, 4), a(args, 7)))
        s.require(eq(call(14, 7, a(args, 2), v(selected)), v(right_id)), state, "binary_format_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(18, 6, v(backup), v(right_id)))
        body.edge(call(26, 2, v(backup), a(args, 8), v(right_id), a(args, 9)))
        body.edge(call(18, 5, v(backup), c(1), a(args, 2)))
        body.edge(call(18, 5, v(backup), v(child), a(args, 7)))
        body.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                         (v(backup), a(args, 2), a(args, 3), a(args, 5), a(args, 6), a(args, 8), a(args, 9))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(right_id), s.position

    bitmap_merge_fn, bitmap_merge_args = g.function(
        49, ("int64",) * 10, "int64", "Merge adjacent bitmap-backed leaves and release the right page.",
        merge_bitmap_leaves)

    def automatic_bitmap_delete(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep deletion and merge buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(2, 8)), a(args, 9))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        for index in (2, 3, 4, 5, 7, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), a(args, 2), a(args, 3), a(args, 5), a(args, 6), a(args, 8), a(args, 9))))
        child = s.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        found = s.declare(call(13, 2, a(args, 3), a(args, 1)), "Find the key.")
        result = s.declare(c(0), "Return zero when absent.")
        present, _ = s.branch(le(c(0), v(found)))
        reject_overflow_replacement(present, a(args, 3), a(args, 1), state)
        base = present.declare(call(9, 14, a(args, 9), c(8)), "Read the bitmap range start.")
        bitmap_count = present.declare(call(9, 14, a(args, 9), c(16)), "Read the bitmap range length.")
        count = present.declare(call(14, 2, a(args, 2)), "Count routes.")
        cursor = present.declare(c(0), "Find the target route.")
        selected = present.declare(c(-1), "Record the target route.")
        scan = present.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(9, 14, a(args, 2), op("add", entry(v(cursor)), c(8))), v(child)))
        match.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        present.require(le(c(0), v(selected)), state, "binary_format_exception")
        candidate = present.declare(c(0), "Prefer the right neighbor, then the left.")
        has_right, _ = present.branch(op("less", op("add", v(selected), c(1)), v(count)))
        right_id = has_right.declare(call(9, 14, a(args, 2),
                                           op("add", entry(op("add", v(selected), c(1))), c(8))),
                                     "Read the right leaf.")
        right_above, _ = has_right.branch(le(v(base), v(right_id)))
        right_managed, _ = right_above.branch(op("less", op("subtract", v(right_id), v(base)), v(bitmap_count)))
        right_fits = right_managed.declare(g.call(fits_merge_fn, fits_merge_args,
                                                   (a(args, 0), a(args, 1), a(args, 1),
                                                    a(args, 2), a(args, 3), a(args, 4))),
                                           "Check a fitting right merge.")
        choose_right, _ = right_managed.branch(eq(v(right_fits), c(1)))
        choose_right.edge(g.assign(candidate, a(args, 1)))
        need_left, _ = present.branch(eq(v(candidate), c(0)))
        has_left, _ = need_left.branch(op("less", c(0), v(selected)))
        target_above, _ = has_left.branch(le(v(base), v(child)))
        target_managed, _ = target_above.branch(op("less", op("subtract", v(child), v(base)), v(bitmap_count)))
        left_key = target_managed.declare(call(9, 14, a(args, 2), entry(op("subtract", v(selected), c(1)))),
                                          "Route to the left neighbor.")
        left_fits = target_managed.declare(g.call(fits_merge_fn, fits_merge_args,
                                                   (a(args, 0), v(left_key), a(args, 1),
                                                    a(args, 2), a(args, 3), a(args, 4))),
                                           "Check a fitting left merge.")
        choose_left, _ = target_managed.branch(eq(v(left_fits), c(1)))
        choose_left.edge(g.assign(candidate, v(left_key)))
        merge, inline = present.branch(op("less", c(0), v(candidate)))
        size = merge.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = merge.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.call(bitmap_delete_fn, bitmap_delete_args,
                         (v(backup), a(args, 1), a(args, 2), a(args, 3), a(args, 5), a(args, 6),
                          a(args, 8), a(args, 9))))
        body.edge(g.call(bitmap_merge_fn, bitmap_merge_args,
                         (v(backup), v(candidate), *(a(args, i) for i in range(2, 10)))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        body.edge(g.assign(result, c(2)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        merge.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, cleanup.block)))
        inline.edge(g.call(bitmap_delete_fn, bitmap_delete_args,
                           (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 5), a(args, 6),
                            a(args, 8), a(args, 9))))
        inline.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(50, ("int64",) * 10, "int64",
               "Delete an inline value and automatically merge a fitting bitmap-backed neighbor.",
               automatic_bitmap_delete)

    def split_bitmap_overflow(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep source and split buffers isolated.")
        handles = (a(args, 0), v(cache), a(args, 2), *(a(args, i) for i in range(6, 14)),
                   *(a(args, i) for i in range(15, 19)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 4)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 2)), "Validate the complete source slice.")
        s.require(le(c(0), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), v(source_size)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", v(source_size), a(args, 3))), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when free pages are insufficient.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        split_page = body.declare(g.call(bitmap_split_fn, bitmap_split_args,
                                         (v(backup), a(args, 1), a(args, 2), c(0), c(0), a(args, 5),
                                          *(a(args, i) for i in range(6, 19)))),
                                  "Split using a temporary empty inline value.")
        split, _ = body.branch(op("less", c(0), v(split_page)))
        split.edge(g.assign(result, g.call(reuse_fn, reuse_args,
                                           (v(backup), *(a(args, i) for i in range(1, 5)),
                                            *(a(args, i) for i in (6, 7, 8, 9, 12, 13, 14, 15, 16, 17, 18))))))
        success, _ = split.branch(op("less", c(0), v(result)))
        success.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    bitmap_split_overflow_fn, bitmap_split_overflow_args = g.function(
        51, ("int64",) * 19, "int64", "Split a bitmap-backed leaf and stage an overflow value.",
        split_bitmap_overflow)
    g.function(52, ("int64",) * 18, "int64",
               "Stage an overflow put or automatically split using bitmap pages.",
               lambda block, args: automatic_put(block, args, external=True, bitmap=True))

    bitmap_growth_fn, bitmap_growth_args = g.function(
        53, ("int64",) * 9, "int64", "Validate a growing tagged tree with one allocation bitmap.",
        lambda block, args: verify(block, args, True, bitmap=True))
    bitmap_shrink_fn, bitmap_shrink_args = g.function(
        55, ("int64",) * 9, "int64", "Validate a shrinking tagged tree with one allocation bitmap.",
        lambda block, args: verify(block, args, False, True, bitmap=True))

    def commit_bitmap_resize(block, args, growth):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep validation and commit buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 5, 7, 8, 9, 10, 12)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        function, definitions = ((bitmap_growth_fn, bitmap_growth_args) if growth
                                 else (bitmap_shrink_fn, bitmap_shrink_args))
        s.edge(g.call(function, definitions,
                      (a(args, 0), a(args, 6), a(args, 5), *(a(args, i) for i in range(7, 13)))))
        return call(18, 10 if growth else 11,
                    *(a(args, index) for index in (*range(7), *range(13, 17)))), s.position

    g.function(54, ("int64",) * 13 + ("text",) * 4, "int64",
               "Validate and commit growth of a tagged tree with one allocation bitmap.",
               lambda block, args: commit_bitmap_resize(block, args, True))
    g.function(56, ("int64",) * 13 + ("text",) * 4, "int64",
               "Validate and commit shrinkage of a tagged tree with one allocation bitmap.",
               lambda block, args: commit_bitmap_resize(block, args, False))

    def prepare_bitmap_growth(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep the write set and all work buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (2, 3, 4, 5, 6, 7, 9)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, i) for i in (3, 4, 5, 6, 8, 9)))))
        old_pages = s.declare(call(11, 6, v(cache)), "Count the existing pages.")
        s.require(op("less", v(old_pages), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
        base = s.declare(call(9, 14, a(args, 9), c(8)), "Read the bitmap range start.")
        count = s.declare(call(9, 14, a(args, 9), c(16)), "Read the bitmap range length.")
        s.require(eq(op("add", v(base), v(count)), v(old_pages)), state, "bounds_exception")
        staged = s.declare(call(18, 3, a(args, 0)), "Count staged existing pages.")
        present = s.declare(call(18, 4, a(args, 0), a(args, 8), a(args, 9)),
                            "Determine whether the bitmap is already staged.")
        delta = s.declare(op("subtract", a(args, 1), v(old_pages)), "Count appended free pages.")
        images = s.declare(op("add", op("add", v(staged), op("subtract", c(2), v(present))), v(delta)),
                           "Count the header, staged and appended images.")
        s.require(le(v(images), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(images), c(PAGE_SIZE))),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(25, 9, a(args, 9), op("subtract", a(args, 1), v(base))))
        body.edge(call(18, 5, v(backup), a(args, 8), a(args, 9)))
        body.edge(g.native_call(6, 14, a(args, 2), c(0), op("multiply", v(images), c(PAGE_SIZE)), c(0)))
        body.edge(call(9, 10, a(args, 3), call(11, 9, v(cache)), a(args, 1)))
        body.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 2), c(0), c(PAGE_SIZE)))
        body.edge(g.call(bitmap_growth_fn, bitmap_growth_args,
                         (v(backup), a(args, 1), a(args, 2), *(a(args, i) for i in (3, 4, 5, 7, 8, 9)))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(delta), s.position

    g.function(57, ("int64",) * 10, "int64",
               "Prepare staged bitmap growth and zero-filled appended free pages.", prepare_bitmap_growth)

    def prepare_bitmap_shrink(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep the write set and all work buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (2, 3, 4, 5, 6, 8)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.edge(g.call(bitmap_verify_fn, bitmap_verify_args,
                      (a(args, 0), *(a(args, i) for i in (3, 4, 5, 6, 7, 8)))))
        old_pages = s.declare(call(11, 6, v(cache)), "Count the existing pages.")
        s.require(op("less", a(args, 1), v(old_pages)), state, "bounds_exception")
        s.require(op("less", a(args, 7), a(args, 1)), state, "bounds_exception")
        base = s.declare(call(9, 14, a(args, 8), c(8)), "Read the bitmap range start.")
        count = s.declare(call(9, 14, a(args, 8), c(16)), "Read the bitmap range length.")
        s.require(eq(op("add", v(base), v(count)), v(old_pages)), state, "bounds_exception")
        s.require(op("less", v(base), a(args, 1)), state, "bounds_exception")
        staged = s.declare(call(18, 3, a(args, 0)), "Count staged existing pages.")
        present = s.declare(call(18, 4, a(args, 0), a(args, 7), a(args, 8)),
                            "Determine whether the bitmap is already staged.")
        images = s.declare(op("add", v(staged), op("subtract", c(2), v(present))),
                           "Count the header and resulting staged pages.")
        s.require(le(v(images), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(images), c(PAGE_SIZE))),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(25, 8, a(args, 8), op("subtract", a(args, 1), v(base))))
        body.edge(call(18, 5, v(backup), a(args, 7), a(args, 8)))
        body.edge(g.native_call(6, 14, a(args, 2), c(0), op("multiply", v(images), c(PAGE_SIZE)), c(0)))
        body.edge(call(9, 10, a(args, 3), call(11, 9, v(cache)), a(args, 1)))
        body.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 2), c(0), c(PAGE_SIZE)))
        body.edge(g.call(bitmap_shrink_fn, bitmap_shrink_args,
                         (v(backup), a(args, 1), a(args, 2), *(a(args, i) for i in (3, 4, 5, 6, 7, 8)))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return op("subtract", v(old_pages), a(args, 1)), s.position

    g.function(58, ("int64",) * 9, "int64",
               "Prepare staged bitmap shrinkage of a free, unstaged file tail.", prepare_bitmap_shrink)

    def prepare_bitmap_bootstrap(block, args):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep the write set and all work buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(2, 8)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        s.require(eq(call(11, 6, v(cache)), c(1)), state, "bounds_exception")
        s.require(eq(call(18, 3, a(args, 0)), c(0)), state, "bounds_exception")
        s.require(le(c(4), a(args, 1)), state, "bounds_exception")
        s.require(le(a(args, 1), c(BITMAP_CAPACITY + 2)), state, "bounds_exception")
        for index in (3, 4, 5, 7):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 6)), a(args, 1)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", a(args, 1), c(PAGE_SIZE))),
                  state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 2), c(0), op("multiply", a(args, 1), c(PAGE_SIZE)), c(0)))
        s.edge(call(9, 10, a(args, 3), call(11, 9, v(cache)), a(args, 1)))
        s.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 2), c(0), c(PAGE_SIZE)))
        s.edge(call(14, 1, a(args, 3), c(2)))
        s.edge(g.native_call(6, 15, a(args, 3), c(0), a(args, 2), c(PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(13, 10, a(args, 4)))
        s.edge(g.native_call(6, 15, a(args, 4), c(0), a(args, 2), c(2 * PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(25, 1, a(args, 7), c(2), c(2)))
        extra, _ = s.branch(op("less", c(4), a(args, 1)))
        extra.edge(call(25, 9, a(args, 7), op("subtract", a(args, 1), c(2))))
        s.edge(g.native_call(6, 15, a(args, 7), c(0), a(args, 2), c(3 * PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(g.call(bitmap_growth_fn, bitmap_growth_args,
                      (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in (3, 4, 5, 6)),
                       c(3), a(args, 7))))
        return op("subtract", a(args, 1), c(4)), s.position

    g.function(59, ("int64",) * 8, "int64",
               "Prepare an empty bitmap-backed tree in a header-only database.", prepare_bitmap_bootstrap)
    document = g.document()
    document["metadata"][0]["library_id"] = 24
    return document


if __name__ == "__main__":
    print_document(build())
