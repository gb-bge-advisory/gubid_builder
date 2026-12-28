"""Generate an experimental single-page numeric-key map in GUBID."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER, MAX_SLOTS, SLOT


NOTE = 1  # buffer note holding a validated map page's live count plus one


def build():
    g = Graph()
    for external_id, count in ((15, 5), (26, 2), (27, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {external_id}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": external_id, "source": 1, "bundle_version": 7})
        g.native[(6, external_id)] = function, definitions
    imports = {}
    for library, operations in ((9, ((14, 2), (15, 3))),
                                (12, ((1, 1), (2, 1), (3, 4), (6, 2), (7, 2), (10, 5)))):
        for external, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{external}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": external, "source": 0, "bundle_version": None})
            imports[(library, external)] = function, definitions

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

    def external_note(buffer):
        return g.native_call(6, 26, buffer, c(NOTE))

    def field(buffer, offset):
        return external(9, 14, buffer, offset)

    def slot(index):
        return op("add", c(HEADER), op("multiply", index, c(SLOT)))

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

    def validate(block, args):
        s = Steps(block)
        live = s.declare(c(0), "Return the validated live count.")
        noted = s.declare(external_note(a(args, 0)), "Reuse the result for content already validated.")
        fresh, cached = s.branch(eq(v(noted), c(0)))
        cached.edge(g.assign(live, op("subtract", v(noted), c(1))))
        check_map(fresh, args, live)
        return v(live), s.position

    def check_map(s, args, live):
        s.edge(g.assign(live, external(12, 2, a(args, 0))))
        slots = s.declare(field(a(args, 0), c(8)), "Read the allocated slot count.")
        cursor = s.declare(c(0), "Check the keys in every live slot.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the record offset.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        length = field(a(args, 0), op("add", slot(v(cursor)), c(8)))
        used.require(le(c(8), length), live, "binary_format_exception")
        key = used.declare(field(a(args, 0), v(offset)), "Read the positive numeric key.")
        used.require(op("less", c(0), v(key)), live, "binary_format_exception")
        previous = used.declare(c(0), "Reject duplicate keys.")
        scan = used.loop(op("less", v(previous), v(cursor)))
        other = scan.declare(field(a(args, 0), slot(v(previous))), "Read the preceding slot.")
        occupied, _ = scan.branch(op("less", c(0), v(other)))
        duplicate = eq(v(key), field(a(args, 0), v(other)))
        occupied.require(eq(duplicate, c(0)), live, "binary_format_exception")
        scan.edge(g.assign(previous, op("add", v(previous), c(1))))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(g.native_call(6, 27, a(args, 0), c(NOTE), op("add", v(live), c(1))))

    valid_fn, valid_args = g.function(1, ("int64",), "int64",
                                      "Validate a single-page numeric-key map.", validate)

    def valid(args):
        return g.call(valid_fn, valid_args, (a(args, 0),))

    def find(block, args):
        s = Steps(block)
        slots = s.declare(field(a(args, 0), c(8)), "Scan the checked slot directory.")
        cursor = s.declare(c(0), "Visit each slot.")
        found = s.declare(c(-1), "Return minus one if the key is absent.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the slot offset.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        match, _ = used.branch(eq(field(a(args, 0), v(offset)), a(args, 1)))
        match.edge(g.assign(found, v(cursor)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(found), s.position

    find_fn, find_args = g.function(None, ("int64", "int64"), "int64",
                                    "Find a key in an already validated page.", find)

    def lookup(s, args):
        state = s.declare(valid(args), "Validate the map before lookup.")
        s.require(op("less", c(0), a(args, 1)), state, "numeric_range_exception")
        found = s.declare(g.call(find_fn, find_args, (a(args, 0), a(args, 1))), "Find the key.")
        return state, found

    def find_public(block, args):
        s = Steps(block)
        _, found = lookup(s, args)
        return v(found), s.position

    g.function(2, ("int64",) * 2, "int64", "Find a key, returning its slot or minus one.", find_public)

    def value_location(s, args):
        state, found = lookup(s, args)
        s.require(le(c(0), v(found)), state, "bounds_exception")
        offset = s.declare(field(a(args, 0), slot(v(found))), "Locate the keyed record.")
        length = s.declare(field(a(args, 0), op("add", slot(v(found)), c(8))), "Read record length.")
        return state, offset, length

    def size(block, args):
        s = Steps(block)
        _, _, length = value_location(s, args)
        return op("subtract", v(length), c(8)), s.position

    g.function(3, ("int64",) * 2, "int64", "Return the length of a value.", size)

    def transfer_bounds(s, args, buffer_index, offset_index, length, state):
        capacity = s.declare(g.native_call(6, 11, a(args, buffer_index)), "Measure the transfer buffer.")
        s.require(le(c(0), a(args, offset_index)), state, "bounds_exception")
        s.require(le(a(args, offset_index), v(capacity)), state, "bounds_exception")
        s.require(le(c(0), length()), state, "bounds_exception")
        s.require(le(length(), op("subtract", v(capacity), a(args, offset_index))), state, "bounds_exception")
        s.require(eq(eq(a(args, 0), a(args, buffer_index)), c(0)), state, "bounds_exception")

    def read(block, args):
        s = Steps(block)
        state, offset, length = value_location(s, args)
        transfer_bounds(s, args, 2, 3, lambda: op("subtract", v(length), c(8)), state)
        s.edge(g.native_call(6, 15, a(args, 0), op("add", v(offset), c(8)), a(args, 2),
                             a(args, 3), op("subtract", v(length), c(8))))
        return op("subtract", v(length), c(8)), s.position

    g.function(4, ("int64",) * 4, "int64", "Copy a keyed value into a distinct byte buffer.", read)

    def put(block, args):
        s = Steps(block)
        state, found = lookup(s, args)
        transfer_bounds(s, args, 2, 3, lambda: a(args, 4), state)
        s.require(le(a(args, 4), c(PAGE_SIZE - 8)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(eq(a(args, 0), a(args, 5)), c(0)), state, "bounds_exception")
        s.require(eq(eq(a(args, 2), a(args, 5)), c(0)), state, "bounds_exception")
        s.edge(external(9, 15, a(args, 5), c(0), a(args, 1)))
        s.edge(g.native_call(6, 15, a(args, 2), a(args, 3), a(args, 5), c(8), a(args, 4)))
        result = s.declare(c(0), "Report whether a new key was inserted.")
        missing, present = s.branch(op("less", v(found), c(0)))
        missing.edge(external(12, 3, a(args, 0), a(args, 5), c(0), op("add", a(args, 4), c(8))))
        missing.edge(g.assign(result, c(1)))
        present.edge(external(12, 10, a(args, 0), v(found), a(args, 5), c(0), op("add", a(args, 4), c(8))))
        return v(result), s.position

    g.function(5, ("int64",) * 6, "int64", "Insert or replace a keyed value using scratch storage.", put)

    def delete(block, args):
        s = Steps(block)
        _, found = lookup(s, args)
        result = s.declare(c(0), "Report whether the key existed.")
        present, _ = s.branch(le(c(0), v(found)))
        present.edge(external(12, 6, a(args, 0), v(found)))
        present.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(6, ("int64",) * 2, "int64", "Delete a key if present.", delete)

    def next_key(block, args):
        s = Steps(block)
        state = s.declare(valid(args), "Validate the map before scanning.")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        slots = s.declare(field(a(args, 0), c(8)), "Read the allocated slot count.")
        cursor = s.declare(c(0), "Scan for the least greater key.")
        best = s.declare(c(0), "Use zero when no greater key exists.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the next slot.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        key = used.declare(field(a(args, 0), v(offset)), "Read the slot key.")
        greater, _ = used.branch(op("less", a(args, 1), v(key)))
        first, later = greater.branch(eq(v(best), c(0)))
        first.edge(g.assign(best, v(key)))
        lower, _ = later.branch(op("less", v(key), v(best)))
        lower.edge(g.assign(best, v(key)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(best), s.position

    g.function(7, ("int64",) * 2, "int64", "Return the smallest key strictly above a bound, or zero.", next_key)

    def compact(block, args):
        s = Steps(block)
        s.edge(valid(args))
        return external(12, 7, a(args, 0), a(args, 1)), s.position

    g.function(8, ("int64",) * 2, "int64", "Compact the map while retaining its keys.", compact)

    def floor(block, args):
        s = Steps(block)
        state = s.declare(valid(args), "Validate the map before scanning.")
        s.require(le(c(0), a(args, 1)), state, "numeric_range_exception")
        slots = s.declare(field(a(args, 0), c(8)), "Read the allocated slot count.")
        cursor = s.declare(c(0), "Scan for the greatest key at or below the bound.")
        best = s.declare(c(0), "Use zero when no key qualifies.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the next slot.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        key = used.declare(field(a(args, 0), v(offset)), "Read the slot key.")
        within, _ = used.branch(le(v(key), a(args, 1)))
        higher, _ = within.branch(op("less", v(best), v(key)))
        higher.edge(g.assign(best, v(key)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(best), s.position

    g.function(9, ("int64",) * 2, "int64", "Return the greatest key at or below a bound, or zero.", floor)
    g.function(10, ("int64",), "int64", "Initialize an empty numeric-key map.",
               lambda block, args: (external(12, 1, a(args, 0)), 0))

    def split(block, args):
        s = Steps(block)
        state = s.declare(valid(args), "Validate the source map before partitioning.")
        s.require(op("less", c(0), a(args, 3)), state, "numeric_range_exception")
        for output in (1, 2):
            s.require(eq(g.native_call(6, 11, a(args, output)), c(PAGE_SIZE)), state, "bounds_exception")
            s.require(eq(eq(a(args, 0), a(args, output)), c(0)), state, "bounds_exception")
        s.require(eq(eq(a(args, 1), a(args, 2)), c(0)), state, "bounds_exception")
        s.edge(external(12, 1, a(args, 1)))
        s.edge(external(12, 1, a(args, 2)))
        slots = s.declare(field(a(args, 0), c(8)), "Read the source slot count.")
        cursor = s.declare(c(0), "Copy each record to its partition.")
        left_count = s.declare(c(0), "Count keys at or below the pivot.")
        loop = s.loop(op("less", v(cursor), v(slots)))
        offset = loop.declare(field(a(args, 0), slot(v(cursor))), "Read the source record offset.")
        used, _ = loop.branch(op("less", c(0), v(offset)))
        length = used.declare(field(a(args, 0), op("add", slot(v(cursor)), c(8))), "Read record length.")
        key = used.declare(field(a(args, 0), v(offset)), "Read the numeric key.")
        left, right = used.branch(le(v(key), a(args, 3)))
        left.edge(external(12, 3, a(args, 1), a(args, 0), v(offset), v(length)))
        left.edge(g.assign(left_count, op("add", v(left_count), c(1))))
        right.edge(external(12, 3, a(args, 2), a(args, 0), v(offset), v(length)))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(left_count), s.position

    g.function(11, ("int64",) * 4, "int64",
               "Partition a map into distinct output pages around a positive pivot.", split)

    def merge(block, args):
        s = Steps(block)
        left_count = s.declare(valid(args), "Validate the first input map.")
        right_count = s.declare(g.call(valid_fn, valid_args, (a(args, 1),)), "Validate the second input map.")
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(PAGE_SIZE)), left_count, "bounds_exception")
        for first, second in ((0, 1), (0, 2), (1, 2)):
            s.require(eq(eq(a(args, first), a(args, second)), c(0)), left_count, "bounds_exception")
        count = s.declare(op("add", v(left_count), v(right_count)), "Check the merged slot count.")
        s.require(le(v(count), c(MAX_SLOTS)), left_count, "bounds_exception")
        total = s.declare(c(0), "Measure the live record data before modifying the output.")
        for source in (0, 1):
            slots = s.declare(field(a(args, source), c(8)), "Read an input slot count.")
            cursor = s.declare(c(0), "Inspect each input record.")
            loop = s.loop(op("less", v(cursor), v(slots)))
            offset = loop.declare(field(a(args, source), slot(v(cursor))), "Read a record offset.")
            used, _ = loop.branch(op("less", c(0), v(offset)))
            length = field(a(args, source), op("add", slot(v(cursor)), c(8)))
            used.edge(g.assign(total, op("add", v(total), length)))
            if source == 1:
                key = field(a(args, 1), v(offset))
                existing = g.call(find_fn, find_args, (a(args, 0), key))
                used.require(eq(existing, c(-1)), left_count, "bounds_exception")
            loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        available = op("subtract", c(PAGE_SIZE), slot(v(count)))
        s.require(le(v(total), available), left_count, "bounds_exception")
        s.edge(external(12, 1, a(args, 2)))
        for source in (0, 1):
            slots = s.declare(field(a(args, source), c(8)), "Read an input slot count.")
            cursor = s.declare(c(0), "Copy each input record.")
            loop = s.loop(op("less", v(cursor), v(slots)))
            offset = loop.declare(field(a(args, source), slot(v(cursor))), "Read the record offset.")
            used, _ = loop.branch(op("less", c(0), v(offset)))
            length = field(a(args, source), op("add", slot(v(cursor)), c(8)))
            used.edge(external(12, 3, a(args, 2), a(args, source), v(offset), length))
            loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(count), s.position

    g.function(12, ("int64",) * 3, "int64", "Merge disjoint maps into a distinct page.", merge)
    document = g.document()
    document["metadata"][0]["library_id"] = 13
    return document


if __name__ == "__main__":
    print_document(build())
