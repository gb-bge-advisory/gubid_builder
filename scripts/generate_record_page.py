"""Generate experimental GUBID-authored slotted record pages."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


MAGIC = b"GUBIDS01"
HEADER = 32
SLOT = 16
MAX_SLOTS = (PAGE_SIZE - HEADER) // SLOT
NOTE = 0  # buffer note holding a validated record page's live count plus one


def build():
    g = Graph()
    for external, count in ((15, 5), (26, 2), (27, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {external}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": external, "source": 1, "bundle_version": 7})
        g.native[(6, external)] = function, definitions
    page = {}
    for external, count in ((14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {external}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": external, "source": 0, "bundle_version": None})
        page[external] = function, definitions

    def c(number):
        return g.constant(number)

    def v(variable):
        return g.local_value(variable)

    def a(args, position):
        return g.argument_value(args[position])

    def op(name, left, right):
        return g.binary(name, left, right)

    def le(left, right):
        return op("equal", op("less", right, left), c(0))

    def eq(left, right):
        return op("equal", left, right)

    def field(buffer, offset):
        function, definitions = page[14]
        return g.call(function, definitions, (buffer, offset))

    def store(buffer, offset, item):
        function, definitions = page[15]
        return g.call(function, definitions, (buffer, offset, item))

    def slot(index):
        return op("add", c(HEADER), op("multiply", index, c(SLOT)))

    def call(function, definitions, *values):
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
        state = s.declare(c(0), "Reject malformed record pages.")
        noted = s.declare(g.native_call(6, 26, a(args, 0), c(NOTE)),
                          "Reuse the result for content already validated.")
        fresh, cached = s.branch(eq(v(noted), c(0)))
        cached.edge(g.assign(state, op("subtract", v(noted), c(1))))
        check_page(fresh, args, state)
        return v(state), s.position

    def check_page(s, args, state):
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        slots = s.declare(field(a(args, 0), c(8)), "Read the number of stable slots.")
        live = s.declare(field(a(args, 0), c(16)), "Read the number of live records.")
        start = s.declare(field(a(args, 0), c(24)), "Read the data allocation boundary.")
        s.require(le(v(slots), c(MAX_SLOTS)), state, "binary_format_exception")
        s.require(le(v(live), v(slots)), state, "binary_format_exception")
        s.require(le(slot(v(slots)), v(start)), state, "binary_format_exception")
        s.require(le(v(start), c(PAGE_SIZE)), state, "binary_format_exception")
        cursor = s.declare(c(0), "Validate every slot.")
        found = s.declare(c(0), "Count live records.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read record offset.")
        length = loop.declare(field(a(args, 0), op("add", slot(v(cursor)), c(8))), "Read record length.")
        empty, used = loop.branch(eq(v(offset), c(0)))
        empty.require(eq(v(length), c(0)), state, "binary_format_exception")
        used.require(le(v(start), v(offset)), state, "binary_format_exception")
        used.require(le(v(offset), c(PAGE_SIZE)), state, "binary_format_exception")
        used.require(le(v(length), op("subtract", c(PAGE_SIZE), v(offset))), state, "binary_format_exception")
        used.edge(g.assign(found, op("add", v(found), c(1))))
        nonempty, _ = used.branch(op("less", c(0), v(length)))
        previous = nonempty.declare(c(0), "Reject overlapping live records.")
        scan = nonempty.loop(op("less", v(previous), v(cursor)))
        other = scan.declare(field(a(args, 0), slot(v(previous))), "Read previous record offset.")
        other_len = scan.declare(field(a(args, 0), op("add", slot(v(previous)), c(8))),
                                 "Read previous record length.")
        has_other, _ = scan.branch(op("less", c(0), v(other)))
        has_bytes, _ = has_other.branch(op("less", c(0), v(other_len)))
        left = le(op("add", v(offset), v(length)), v(other))
        right = le(op("add", v(other), v(other_len)), v(offset))
        has_bytes.require(op("less", c(0), op("add", left, right)), state, "binary_format_exception")
        scan.edge(g.assign(previous, op("add", v(previous), c(1))))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(eq(v(found), v(live)), state, "binary_format_exception")
        s.edge(g.assign(state, v(live)))
        s.edge(g.native_call(6, 27, a(args, 0), c(NOTE), op("add", v(live), c(1))))

    valid_fn, valid_args = g.function(2, ("int64",), "int64",
                                      "Validate a slotted record page and return its live count.", validate)

    def checked(args):
        return call(valid_fn, valid_args, a(args, 0))

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page buffer before initialization.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(store(a(args, 0), c(24), c(PAGE_SIZE)))
        return c(0), s.position

    init_fn, init_args = g.function(1, ("int64",), "int64", "Initialize an empty record page.", initialize)

    def check_range(s, args, buffer_pos, offset_pos, length, state):
        size = s.declare(g.native_call(6, 11, a(args, buffer_pos)), "Measure the transfer buffer.")
        s.require(le(c(0), a(args, offset_pos)), state, "bounds_exception")
        s.require(le(a(args, offset_pos), v(size)), state, "bounds_exception")
        s.require(le(c(0), length()), state, "bounds_exception")
        s.require(le(length(), op("subtract", v(size), a(args, offset_pos))), state, "bounds_exception")
        s.require(eq(eq(a(args, 0), a(args, buffer_pos)), c(0)), state, "bounds_exception")

    def insert(block, args):
        s = Steps(block)
        live = s.declare(checked(args), "Validate the page before inserting.")
        check_range(s, args, 1, 2, lambda: a(args, 3), live)
        slots = s.declare(field(a(args, 0), c(8)), "Read the current slot count.")
        start = s.declare(field(a(args, 0), c(24)), "Read the data boundary.")
        cursor = s.declare(c(0), "Find a reusable slot.")
        selected = s.declare(v(slots), "Default to appending a new slot.")
        scan = s.loop(op("less", v(cursor), v(slots)))
        vacant, _ = scan.branch(eq(field(a(args, 0), slot(v(cursor))), c(0)))
        first, _ = vacant.branch(eq(v(selected), v(slots)))
        first.edge(g.assign(selected, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        appended, _ = s.branch(eq(v(selected), v(slots)))
        appended.edge(g.assign(slots, op("add", v(slots), c(1))))
        s.require(le(slot(v(slots)), v(start)), live, "bounds_exception")
        s.require(le(a(args, 3), op("subtract", v(start), slot(v(slots)))), live, "bounds_exception")
        new_start = s.declare(op("subtract", v(start), a(args, 3)), "Reserve space for the record.")
        s.edge(g.native_call(6, 15, a(args, 1), a(args, 2), a(args, 0), v(new_start), a(args, 3)))
        s.edge(store(a(args, 0), slot(v(selected)), v(new_start)))
        s.edge(store(a(args, 0), op("add", slot(v(selected)), c(8)), a(args, 3)))
        s.edge(store(a(args, 0), c(8), v(slots)))
        s.edge(store(a(args, 0), c(16), op("add", v(live), c(1))))
        s.edge(store(a(args, 0), c(24), v(new_start)))
        return v(selected), s.position

    g.function(3, ("int64",) * 4, "int64",
               "Insert bytes into a free or new stable slot.", insert)

    def live_slot(s, args):
        state = s.declare(checked(args), "Validate the page and record slot.")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), field(a(args, 0), c(8))), state, "bounds_exception")
        offset = s.declare(field(a(args, 0), slot(a(args, 1))), "Read the record offset.")
        s.require(op("less", c(0), v(offset)), state, "bounds_exception")
        return state, offset

    def size(block, args):
        s = Steps(block)
        live_slot(s, args)
        return field(a(args, 0), op("add", slot(a(args, 1)), c(8))), s.position

    g.function(4, ("int64",) * 2, "int64", "Return the length of a live record.", size)

    def read(block, args):
        s = Steps(block)
        state, offset = live_slot(s, args)
        length = s.declare(field(a(args, 0), op("add", slot(a(args, 1)), c(8))), "Read record length.")
        check_range(s, args, 2, 3, lambda: v(length), state)
        s.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 2), a(args, 3), v(length)))
        return v(length), s.position

    g.function(5, ("int64",) * 4, "int64", "Copy a record into a distinct byte buffer.", read)

    def delete(block, args):
        s = Steps(block)
        live, _ = live_slot(s, args)
        s.edge(store(a(args, 0), slot(a(args, 1)), c(0)))
        s.edge(store(a(args, 0), op("add", slot(a(args, 1)), c(8)), c(0)))
        s.edge(store(a(args, 0), c(16), op("subtract", v(live), c(1))))
        return c(0), s.position

    g.function(6, ("int64",) * 2, "int64", "Delete a record without changing other slot IDs.", delete)

    def compact(block, args):
        s = Steps(block)
        live = s.declare(checked(args), "Validate the page before compaction.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), live, "bounds_exception")
        s.edge(call(init_fn, init_args, a(args, 1)))
        slots = s.declare(field(a(args, 0), c(8)), "Preserve the slot directory.")
        s.edge(store(a(args, 1), c(8), v(slots)))
        s.edge(store(a(args, 1), c(16), v(live)))
        start = s.declare(c(PAGE_SIZE), "Pack records from the end of the page.")
        cursor = s.declare(c(0), "Visit each stable slot.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the old record offset.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        length = used.declare(field(a(args, 0), op("add", slot(v(cursor)), c(8))), "Read record length.")
        used.edge(g.assign(start, op("subtract", v(start), v(length))))
        used.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 1), v(start), v(length)))
        used.edge(store(a(args, 1), slot(v(cursor)), v(start)))
        used.edge(store(a(args, 1), op("add", slot(v(cursor)), c(8)), v(length)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(store(a(args, 1), c(24), v(start)))
        s.edge(g.native_call(6, 15, a(args, 1), c(0), a(args, 0), c(0), c(PAGE_SIZE)))
        return c(0), s.position

    g.function(7, ("int64",) * 2, "int64", "Compact into scratch and retain stable slot IDs.", compact)

    def statistic(block, args, which):
        s = Steps(block)
        s.edge(checked(args))
        if which == "slots":
            result = field(a(args, 0), c(8))
        else:
            result = op("subtract", field(a(args, 0), c(24)), slot(field(a(args, 0), c(8))))
        return result, s.position

    g.function(8, ("int64",), "int64", "Return the number of allocated slots.",
               lambda block, args: statistic(block, args, "slots"))
    g.function(9, ("int64",), "int64", "Return contiguous free bytes before compaction.",
               lambda block, args: statistic(block, args, "free"))

    def replace(block, args):
        s = Steps(block)
        state, offset = live_slot(s, args)
        check_range(s, args, 2, 3, lambda: a(args, 4), state)
        old_length = s.declare(field(a(args, 0), op("add", slot(a(args, 1)), c(8))),
                               "Read the existing record length.")
        fits, grows = s.branch(le(a(args, 4), v(old_length)))
        fits.edge(g.native_call(6, 15, a(args, 2), a(args, 3), a(args, 0), v(offset), a(args, 4)))
        start = grows.declare(field(a(args, 0), c(24)), "Allocate new contiguous space for growth.")
        directory_end = slot(field(a(args, 0), c(8)))
        grows.require(le(a(args, 4), op("subtract", v(start), directory_end)), state, "bounds_exception")
        new_start = grows.declare(op("subtract", v(start), a(args, 4)), "Reserve the new record location.")
        grows.edge(g.native_call(6, 15, a(args, 2), a(args, 3), a(args, 0), v(new_start), a(args, 4)))
        grows.edge(store(a(args, 0), slot(a(args, 1)), v(new_start)))
        grows.edge(store(a(args, 0), c(24), v(new_start)))
        s.edge(store(a(args, 0), op("add", slot(a(args, 1)), c(8)), a(args, 4)))
        return c(0), s.position

    g.function(10, ("int64",) * 5, "int64", "Replace a live record without changing its slot ID.", replace)

    def contains(block, args):
        s = Steps(block)
        state = s.declare(checked(args), "Validate the page and slot range.")
        s.require(le(c(0), a(args, 1)), state, "bounds_exception")
        s.require(op("less", a(args, 1), field(a(args, 0), c(8))), state, "bounds_exception")
        return op("less", c(0), field(a(args, 0), slot(a(args, 1)))), s.position

    g.function(11, ("int64",) * 2, "int64", "Report whether an allocated slot is live.", contains)
    document = g.document()
    document["metadata"][0]["library_id"] = 12
    return document


if __name__ == "__main__":
    print_document(build())
