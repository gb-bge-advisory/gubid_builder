"""Generate a bounded, journaled write set for existing database pages."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_journal import MAX_ENTRIES
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDW01"
HEADER = 72
STRIDE = PAGE_SIZE + 8
MAX_CAPACITY = min(MAX_ENTRIES, (2**63 - 1 - HEADER) // STRIDE)


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.EXCEPTION_TYPE, node_id=BUILTINS["other_io_exception"])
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
        (9, ((11, ("int64",)), (12, ("int64",)), (14, ("int64",) * 2), (15, ("int64",) * 3))),
        (10, ((11, ("int64",) * 7 + ("text",) * 4),
              (18, ("int64",) * 8 + ("text",) * 4), (19, ("int64",) * 8 + ("text",) * 4))),
        (11, ((3, ("int64",) * 3), (4, ("int64",) * 2), (6, ("int64",)),
              (7, ("int64",)), (8, ("int64",)), (9, ("int64",)), (10, ("int64",)))),
    ):
        for operation, parameters in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(parameters, "int64")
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

    def field(buffer, offset):
        return call(9, 14, buffer, offset)

    def store(buffer, offset, item):
        return call(9, 15, buffer, c(offset), item)

    def slot(index):
        return op("add", c(HEADER), op("multiply", index, c(STRIDE)))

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

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject a malformed write-set buffer.")
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the private buffer.")
        s.require(le(c(HEADER), v(length)), state, "binary_format_exception")
        for offset, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(offset)), c(byte)),
                      state, "binary_format_exception")
        cache = s.declare(field(a(args, 0), c(8)), "Read the borrowed cache handle.")
        database = s.declare(field(a(args, 0), c(16)), "Read the bound database handle.")
        identity = s.declare(field(a(args, 0), c(24)), "Read the database identity.")
        pages = s.declare(field(a(args, 0), c(32)), "Read the original page count.")
        capacity = s.declare(field(a(args, 0), c(40)), "Read the write-set capacity.")
        count = s.declare(field(a(args, 0), c(48)), "Read the staged page count.")
        active = s.declare(field(a(args, 0), c(56)), "Read the transaction state.")
        generation = s.declare(field(a(args, 0), c(64)), "Read the bound cache generation.")
        for variable in (cache, database, identity, pages, capacity, generation):
            s.require(op("less", c(0), v(variable)), state, "binary_format_exception")
        s.require(different(a(args, 0), v(cache)), state, "binary_format_exception")
        s.require(le(v(pages), c(MAX_PAGES)), state, "binary_format_exception")
        s.require(le(v(capacity), c(MAX_CAPACITY)), state, "binary_format_exception")
        s.require(le(c(0), v(count)), state, "binary_format_exception")
        s.require(le(v(count), v(capacity)), state, "binary_format_exception")
        s.require(le(v(active), c(1)), state, "binary_format_exception")
        s.require(le(c(0), v(active)), state, "binary_format_exception")
        expected = op("add", c(HEADER), op("multiply", v(capacity), c(STRIDE)))
        s.require(eq(v(length), expected), state, "binary_format_exception")
        live, _ = s.branch(eq(v(active), c(1)))
        cursor = live.declare(c(0), "Verify strictly increasing non-header page IDs.")
        previous = live.declare(c(0), "Reject duplicate and unordered IDs.")
        scan = live.loop(op("less", v(cursor), v(count)))
        page = scan.declare(field(a(args, 0), slot(v(cursor))), "Read a staged page ID.")
        scan.require(op("less", v(previous), v(page)), state, "binary_format_exception")
        scan.require(op("less", v(page), v(pages)), state, "binary_format_exception")
        scan.edge(g.assign(previous, v(page)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(count), s.position

    validate_fn, validate_args = g.function(
        None, ("int64",), "int64", "Validate a bounded write-set representation.", validate)

    def active(block, args):
        s = Steps(block)
        count = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the write set.")
        state = s.declare(c(0), "Require the original live cache binding.")
        s.require(eq(field(a(args, 0), c(56)), c(1)), state, "other_io_exception")
        cache = s.declare(field(a(args, 0), c(8)), "Check the borrowed cache.")
        s.require(eq(call(11, 8, v(cache)), field(a(args, 0), c(16))), state, "other_io_exception")
        s.require(eq(call(11, 9, v(cache)), field(a(args, 0), c(24))), state, "binary_format_exception")
        s.require(eq(call(11, 6, v(cache)), field(a(args, 0), c(32))), state, "binary_format_exception")
        s.require(eq(call(11, 10, v(cache)), field(a(args, 0), c(64))), state, "other_io_exception")
        return v(count), s.position

    active_fn, active_args = g.function(
        None, ("int64",), "int64", "Validate the active write set and its cache binding.", active)

    def create(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the requested capacity and active cache.")
        s.require(op("less", c(0), a(args, 1)), state, "numeric_range_exception")
        s.require(le(a(args, 1), c(MAX_CAPACITY)), state, "numeric_range_exception")
        database = s.declare(call(11, 8, a(args, 0)), "Borrow the locked database.")
        identity = s.declare(call(11, 9, a(args, 0)), "Record the validated identity.")
        pages = s.declare(call(11, 6, a(args, 0)), "Record the validated page count.")
        generation = s.declare(call(11, 10, a(args, 0)), "Record the active cache generation.")
        size = op("add", c(HEADER), op("multiply", a(args, 1), c(STRIDE)))
        result = s.declare(g.native_call(6, 10, size), "Allocate private staged-page storage.")
        keep = s.declare(c(0), "Release the buffer if initialization fails.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        for offset, byte in enumerate(MAGIC):
            body.edge(g.native_call(6, 13, v(result), c(offset), c(byte)))
        for offset, item in ((8, a(args, 0)), (16, v(database)), (24, v(identity)),
                             (32, v(pages)), (40, a(args, 1)), (48, c(0)), (56, c(1)),
                             (64, v(generation))):
            body.edge(store(v(result), offset, item))
        body.edge(g.assign(keep, c(1)))
        release, _ = cleanup.branch(eq(v(keep), c(0)))
        release.edge(g.native_call(6, 17, v(result)))
        scope = g.call(BUILTINS["scoped_cleanup"],
                       (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                       (body.block, cleanup.block))
        s.edge(scope)
        return v(result), s.position

    g.function(1, ("int64",) * 2, "int64", "Create a bounded write set for an active cache.", create)

    def release(block, args):
        s = Steps(block)
        s.edge(g.call(validate_fn, validate_args, (a(args, 0),)))
        return g.native_call(6, 17, a(args, 0)), s.position

    g.function(2, ("int64",), "int64", "Release or abort a write set without closing the cache.", release)
    g.function(3, ("int64",), "int64", "Return the active staged-page count.",
               lambda block, args: (g.call(active_fn, active_args, (a(args, 0),)), 0))

    def search(s, args, count):
        cursor = s.declare(c(0), "Scan the ordered staged-page IDs.")
        position = s.declare(c(0), "Find the insertion position.")
        scan = s.loop(op("less", v(cursor), v(count)))
        before, _ = scan.branch(op("less", field(a(args, 0), slot(v(cursor))), a(args, 1)))
        before.edge(g.assign(position, op("add", v(position), c(1))))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        present = s.declare(c(0), "Record an existing staged page.")
        inside, _ = s.branch(op("less", v(position), v(count)))
        matches, _ = inside.branch(eq(field(a(args, 0), slot(v(position))), a(args, 1)))
        matches.edge(g.assign(present, c(1)))
        return position, present

    def page_arguments(s, args, buffer=None):
        count = s.declare(g.call(active_fn, active_args, (a(args, 0),)), "Check the active write set.")
        state = s.declare(c(0), "Check the page and isolated buffer.")
        s.require(op("less", c(0), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), field(a(args, 0), c(32))), state, "bounds_exception")
        if buffer is not None:
            s.require(eq(g.native_call(6, 11, a(args, buffer)), c(PAGE_SIZE)), state, "bounds_exception")
            for other in (a(args, 0), field(a(args, 0), c(8))):
                s.require(different(a(args, buffer), other), state, "bounds_exception")
        return count, state

    def read(block, args):
        s = Steps(block)
        count, _ = page_arguments(s, args, 2)
        position, present = search(s, args, count)
        staged, original = s.branch(eq(v(present), c(1)))
        staged.edge(g.native_call(6, 15, a(args, 0), op("add", slot(v(position)), c(8)),
                                   a(args, 2), c(0), c(PAGE_SIZE)))
        original.edge(call(11, 3, field(a(args, 0), c(8)), a(args, 1), a(args, 2)))
        return v(present), s.position

    g.function(4, ("int64",) * 3, "int64", "Read a staged or original non-header page.", read)

    def stage(block, args):
        s = Steps(block)
        count, state = page_arguments(s, args, 2)
        position, present = search(s, args, count)
        new, _ = s.branch(eq(v(present), c(0)))
        new.require(op("less", v(count), field(a(args, 0), c(40))), state, "bounds_exception")
        s.edge(store(a(args, 0), 56, c(0)))
        new, _ = s.branch(eq(v(present), c(0)))
        amount = op("multiply", op("subtract", v(count), v(position)), c(STRIDE))
        new.edge(g.native_call(6, 15, a(args, 0), slot(v(position)), a(args, 0),
                                slot(op("add", v(position), c(1))), amount))
        new.edge(store(a(args, 0), 48, op("add", v(count), c(1))))
        s.edge(call(9, 15, a(args, 0), slot(v(position)), a(args, 1)))
        s.edge(g.native_call(6, 15, a(args, 2), c(0), a(args, 0),
                               op("add", slot(v(position)), c(8)), c(PAGE_SIZE)))
        s.edge(store(a(args, 0), 56, c(1)))
        return eq(v(present), c(0)), s.position

    stage_fn, stage_args = g.function(5, ("int64",) * 3, "int64",
                                      "Stage a page, replacing an earlier staged image.", stage)

    def unstage(block, args):
        s = Steps(block)
        count, _ = page_arguments(s, args)
        position, present = search(s, args, count)
        found, _ = s.branch(eq(v(present), c(1)))
        found.edge(store(a(args, 0), 56, c(0)))
        amount = op("multiply", op("subtract", op("subtract", v(count), v(position)), c(1)), c(STRIDE))
        found.edge(g.native_call(6, 15, a(args, 0), slot(op("add", v(position), c(1))), a(args, 0),
                                  slot(v(position)), amount))
        found.edge(store(a(args, 0), 48, op("subtract", v(count), c(1))))
        found.edge(store(a(args, 0), 56, c(1)))
        return v(present), s.position

    unstage_fn, unstage_args = g.function(
        6, ("int64",) * 2, "int64", "Discard one staged page if present.", unstage)

    def commit(block, args):
        s = Steps(block)
        count = s.declare(g.call(active_fn, active_args, (a(args, 0),)), "Check the active write set.")
        state = s.declare(c(0), "Validate the journal and caller-owned buffers.")
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        nonempty, empty = s.branch(op("less", c(0), v(count)))
        cache = nonempty.declare(field(a(args, 0), c(8)), "Use the bound cache.")
        database = nonempty.declare(field(a(args, 0), c(16)), "Use the bound database.")
        nonempty.require(different(v(database), a(args, 1)), state, "other_io_exception")
        for index, length in ((3, c(PAGE_SIZE)), (4, op("multiply", v(count), c(8))),
                              (5, op("multiply", v(count), c(PAGE_SIZE)))):
            nonempty.require(eq(g.native_call(6, 11, a(args, index)), length), state, "bounds_exception")
        handles = (a(args, 0), v(cache), a(args, 3), a(args, 4), a(args, 5))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                nonempty.require(different(first, second), state, "bounds_exception")
        cursor = nonempty.declare(c(0), "Copy ordered IDs and page images into the journal buffers.")
        copy = nonempty.loop(op("less", v(cursor), v(count)))
        copy.edge(call(9, 15, a(args, 4), op("multiply", v(cursor), c(8)),
                       field(a(args, 0), slot(v(cursor)))))
        copy.edge(g.native_call(6, 15, a(args, 0), op("add", slot(v(cursor)), c(8)), a(args, 5),
                                 op("multiply", v(cursor), c(PAGE_SIZE)), c(PAGE_SIZE)))
        copy.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        nonempty.edge(store(a(args, 0), 56, c(0)))
        nonempty.edge(call(11, 7, v(cache)))
        nonempty.edge(call(10, 11, v(database), a(args, 1), a(args, 3), field(a(args, 0), c(24)),
                           a(args, 2), a(args, 4), a(args, 5),
                           *(a(args, index) for index in (6, 7, 8, 9))))
        nonempty.edge(call(11, 4, v(cache), a(args, 3)))
        empty.edge(store(a(args, 0), 56, c(0)))
        return v(count), s.position

    g.function(7, ("int64",) * 6 + ("text",) * 4, "int64",
               "Commit staged pages in one rollback-journal transaction.", commit)

    def capacity(block, args):
        s = Steps(block)
        s.edge(g.call(active_fn, active_args, (a(args, 0),)))
        return field(a(args, 0), c(40)), s.position

    g.function(8, ("int64",), "int64", "Return the active write-set capacity.", capacity)

    def cache_handle(block, args):
        s = Steps(block)
        s.edge(g.call(active_fn, active_args, (a(args, 0),)))
        return field(a(args, 0), c(8)), s.position

    g.function(9, ("int64",), "int64", "Return the active write set's borrowed cache.", cache_handle)

    def resize_commit(block, args, growth):
        s = Steps(block)
        count = s.declare(g.call(active_fn, active_args, (a(args, 0),)), "Validate the active write set.")
        state = s.declare(c(0), "Check the resize and isolated caller buffers.")
        cache = s.declare(field(a(args, 0), c(8)), "Use the borrowed cache.")
        database = s.declare(field(a(args, 0), c(16)), "Use the bound database.")
        pages = s.declare(field(a(args, 0), c(32)), "Use the original page count.")
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        s.require(different(v(database), a(args, 1)), state, "other_io_exception")
        s.require(op("less", c(0), a(args, 6)), state, "bounds_exception")
        s.require(le(a(args, 6), c(MAX_PAGES)), state, "bounds_exception")
        s.require(le(v(count), c(MAX_ENTRIES - 1)), state, "bounds_exception")
        if growth:
            s.require(op("less", v(pages), a(args, 6)), state, "bounds_exception")
            delta = s.declare(op("subtract", a(args, 6), v(pages)), "Count appended pages.")
            index_count = s.declare(op("add", v(count), c(1)), "Include the original header preimage.")
            s.require(le(v(delta), op("subtract", c(MAX_PAGES), v(index_count))), state, "bounds_exception")
            replacement_count = s.declare(op("add", v(index_count), v(delta)),
                                          "Include all appended page images.")
        else:
            s.require(op("less", a(args, 6), v(pages)), state, "bounds_exception")
            delta = s.declare(op("subtract", v(pages), a(args, 6)), "Count the removed tail pages.")
            kept = s.declare(op("add", v(count), c(1)), "Include the replacement header.")
            s.require(le(v(delta), op("subtract", c(MAX_ENTRIES), v(kept))), state, "bounds_exception")
            index_count = s.declare(op("add", v(kept), v(delta)), "Journal every removed tail page.")
            replacement_count = kept
        for index, length in ((3, c(PAGE_SIZE)), (4, op("multiply", v(index_count), c(8))),
                              (5, op("multiply", v(replacement_count), c(PAGE_SIZE)))):
            s.require(eq(g.native_call(6, 11, a(args, index)), length), state, "bounds_exception")
        handles = (a(args, 0), v(cache), a(args, 3), a(args, 4), a(args, 5))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        if not growth:
            cursor = s.declare(c(0), "Reject staged images in the removed tail.")
            check = s.loop(op("less", v(cursor), v(count)))
            check.require(op("less", field(a(args, 0), slot(v(cursor))), a(args, 6)),
                          state, "bounds_exception")
            check.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(g.native_call(6, 15, a(args, 5), c(0), a(args, 3), c(0), c(PAGE_SIZE)))
        s.require(eq(call(9, 11, a(args, 3)), a(args, 6)), state, "binary_format_exception")
        s.require(eq(call(9, 12, a(args, 3)), field(a(args, 0), c(24))), state, "binary_format_exception")
        s.edge(call(9, 15, a(args, 4), c(0), c(0)))
        cursor = s.declare(c(0), "Copy staged IDs and images after the header.")
        copy = s.loop(op("less", v(cursor), v(count)))
        output = op("add", v(cursor), c(1))
        copy.edge(call(9, 15, a(args, 4), op("multiply", output, c(8)),
                       field(a(args, 0), slot(v(cursor)))))
        copy.edge(g.native_call(6, 15, a(args, 0), op("add", slot(v(cursor)), c(8)), a(args, 5),
                                 op("multiply", output, c(PAGE_SIZE)), c(PAGE_SIZE)))
        copy.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        if not growth:
            tail = s.declare(c(0), "Append the complete removed tail to the preimage list.")
            loop = s.loop(op("less", v(tail), v(delta)))
            position = op("add", op("add", v(count), c(1)), v(tail))
            loop.edge(call(9, 15, a(args, 4), op("multiply", position, c(8)),
                           op("add", a(args, 6), v(tail))))
            loop.edge(g.assign(tail, op("add", v(tail), c(1))))
        s.edge(store(a(args, 0), 56, c(0)))
        s.edge(call(11, 7, v(cache)))
        s.edge(call(10, 18 if growth else 19, v(database), a(args, 1), a(args, 3),
                    field(a(args, 0), c(24)), a(args, 2), a(args, 4), a(args, 5), a(args, 6),
                    *(a(args, index) for index in (7, 8, 9, 10))))
        s.edge(call(11, 4, v(cache), a(args, 3)))
        return v(count), s.position

    g.function(10, ("int64",) * 7 + ("text",) * 4, "int64",
               "Commit staged pages and contiguous file growth.",
               lambda block, args: resize_commit(block, args, True))
    g.function(11, ("int64",) * 7 + ("text",) * 4, "int64",
               "Commit staged retained pages and truncate a journaled tail.",
               lambda block, args: resize_commit(block, args, False))

    def stage_batch(block, args, with_removals):
        s = Steps(block)
        s.edge(g.call(active_fn, active_args, (a(args, 0),)))
        state = s.declare(c(0), "Check the ordered batch and isolated buffers.")
        cache = s.declare(field(a(args, 0), c(8)), "Use the borrowed cache.")
        indexes = a(args, 2 if with_removals else 1)
        images = a(args, 3 if with_removals else 2)
        handles = (a(args, 0), v(cache), indexes, images)
        if with_removals:
            handles += (a(args, 1),)
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, indexes), "Measure the page index list.")
        s.require(eq(op("remainder", v(length), c(8)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(length), c(8)), "Count the input pages.")
        s.require(le(v(count), c(MAX_CAPACITY)), state, "bounds_exception")
        if with_removals:
            remove_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the removal list.")
            s.require(eq(op("remainder", v(remove_length), c(8)), c(0)), state, "bounds_exception")
            remove_count = s.declare(op("divide", v(remove_length), c(8)), "Count the removals.")
            s.require(le(v(remove_count), c(MAX_CAPACITY)), state, "bounds_exception")
            s.require(op("less", c(0), op("add", v(count), v(remove_count))), state, "bounds_exception")
        else:
            s.require(op("less", c(0), v(count)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, images), op("multiply", v(count), c(PAGE_SIZE))),
                  state, "bounds_exception")
        private_size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the private set.")
        backup = s.declare(g.native_call(6, 10, v(private_size)), "Allocate a private working copy.")
        page = s.declare(c(0), "Track the temporary page for cleanup.")
        result = s.declare(c(0), "Count newly staged pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.assign(page, g.native_call(6, 10, c(PAGE_SIZE))))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(private_size)))
        if with_removals:
            cursor = body.declare(c(0), "Remove pages from the working copy first.")
            previous = body.declare(c(0), "Require strictly increasing removal IDs.")
            loop = body.loop(op("less", v(cursor), v(remove_count)))
            index = loop.declare(field(a(args, 1), op("multiply", v(cursor), c(8))),
                                 "Read the next removal ID.")
            loop.require(op("less", v(previous), v(index)), state, "bounds_exception")
            loop.require(op("less", v(index), field(a(args, 0), c(32))), state, "bounds_exception")
            loop.edge(g.call(unstage_fn, unstage_args, (v(backup), v(index))))
            loop.edge(g.assign(previous, v(index)))
            loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        cursor = body.declare(c(0), "Stage each page in the private copy.")
        previous = body.declare(c(0), "Require strictly increasing non-header IDs.")
        loop = body.loop(op("less", v(cursor), v(count)))
        index = loop.declare(field(indexes, op("multiply", v(cursor), c(8))), "Read the next page ID.")
        loop.require(op("less", v(previous), v(index)), state, "bounds_exception")
        loop.require(op("less", v(index), field(a(args, 0), c(32))), state, "bounds_exception")
        loop.edge(g.native_call(6, 15, images, op("multiply", v(cursor), c(PAGE_SIZE)),
                                 v(page), c(0), c(PAGE_SIZE)))
        inserted = loop.declare(g.call(stage_fn, stage_args, (v(backup), v(index), v(page))),
                                "Apply the image only to the private copy.")
        loop.edge(g.assign(result, op("add", v(result), v(inserted))))
        loop.edge(g.assign(previous, v(index)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        if with_removals:
            body.edge(g.assign(result, g.call(active_fn, active_args, (v(backup),))))
        body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(private_size)))
        allocated, _ = cleanup.branch(op("less", c(0), v(page)))
        allocated.edge(g.native_call(6, 17, v(page)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        scope = g.call(BUILTINS["scoped_cleanup"],
                       (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                       (body.block, cleanup.block))
        s.edge(scope)
        return v(result), s.position

    g.function(12, ("int64",) * 3, "int64", "Atomically stage an ordered batch of page images.",
               lambda block, args: stage_batch(block, args, False))
    g.function(13, ("int64",) * 4, "int64", "Atomically remove and stage ordered batches of pages.",
               lambda block, args: stage_batch(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 18
    return document


if __name__ == "__main__":
    print_document(build())
