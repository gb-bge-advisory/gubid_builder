"""Generate experimental GUBID adjacency leaf initialization and validation."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


PAGE_SIZE = 4096
HEADER_SIZE = 16
MAGIC = b"GUBIDA01"


def build():
    g = Graph()
    copy = g.node(K.EXTERNAL_FUNCTION, "Move bytes within or between live byte buffers.")
    copy_prototype, copy_args = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, copy_prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                      "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = copy, copy_args

    def c(value):
        return g.constant(value)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def read(buffer, offset):
        return g.native_call(6, 12, buffer, offset)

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

        def require(self, condition, state, exception="binary_format_exception"):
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

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the page buffer and requested adjacency direction.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        kind_valid = op("add", op("equal", a(args, 1), c(1)), op("equal", a(args, 1), c(2)))
        s.require(op("equal", kind_valid, c(1)), state, "bounds_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, value in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(value)))
        s.edge(g.native_call(6, 13, a(args, 0), c(8), a(args, 1)))
        return c(0), s.position

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject noncanonical adjacency leaf pages.")
        s.require(op("equal", g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        for index, value in enumerate(MAGIC):
            s.require(op("equal", read(a(args, 0), c(index)), c(value)), state)
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the stored adjacency keys.")
        valid = op("add", op("equal", v(kind), c(1)), op("equal", v(kind), c(2)))
        s.require(op("equal", valid, c(1)), state)
        for index in (9, 12, 13, 14, 15):
            s.require(op("equal", read(a(args, 0), c(index)), c(0)), state)
        count = s.declare(op("add", read(a(args, 0), c(10)),
                             op("multiply", read(a(args, 0), c(11)), c(256))), "Number of stored keys.")
        key_size = s.declare(c(24), "Fixed key size for the chosen direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        capacity = op("divide", c(PAGE_SIZE - HEADER_SIZE), v(key_size))
        s.require(op("less", v(count), op("add", capacity, c(1))), state)
        slot = s.declare(c(0), "Index of the key being checked.")
        keys = s.loop(op("less", v(slot), v(count)))
        offset = keys.declare(op("add", c(HEADER_SIZE), op("multiply", v(slot), v(key_size))),
                              "First byte of this key.")
        keys.require(op("less", read(a(args, 0), v(offset)), c(128)), state)
        incoming, _ = keys.branch(op("equal", v(kind), c(2)))
        incoming.require(op("less", read(a(args, 0), op("add", v(offset), c(8))), c(128)), state)
        target_sum = incoming.declare(c(0), "Require a positive incoming target ID.")
        for index in range(8):
            incoming.edge(g.assign(target_sum, op("add", v(target_sum),
                                                   read(a(args, 0), op("add", v(offset), c(index))))))
        incoming.require(op("equal", op("equal", v(target_sum), c(0)), c(0)), state)
        has_previous, _ = keys.branch(op("less", c(0), v(slot)))
        byte = has_previous.declare(c(0), "Compare the prior key with this key byte by byte.")
        order = has_previous.declare(c(0), "The first difference must place the prior key first.")
        condition = op("multiply", op("less", v(byte), v(key_size)), op("equal", v(order), c(0)))
        compare = has_previous.loop(condition)
        left = compare.declare(read(a(args, 0), op("add", op("subtract", v(offset), v(key_size)), v(byte))),
                               "Byte of the prior key.")
        right = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Byte of the current key.")
        smaller, not_smaller = compare.branch(op("less", v(left), v(right)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(right), v(left)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        has_previous.require(op("equal", v(order), c(-1)), state)
        keys.edge(g.assign(slot, op("add", v(slot), c(1))))
        tail = s.declare(op("add", c(HEADER_SIZE), op("multiply", v(count), v(key_size))),
                         "Start of the unused zero-filled page tail.")
        unused = s.loop(op("less", v(tail), c(PAGE_SIZE)))
        unused.require(op("equal", read(a(args, 0), v(tail)), c(0)), state)
        unused.edge(g.assign(tail, op("add", v(tail), c(1))))
        return v(count), s.position

    g.function(1, ("int64", "int64"), "int64",
               "Initialize an empty canonical experimental adjacency leaf page.", initialize,
               parameter_intentions=("Live 4096-byte destination buffer.", "Direction: 1 outgoing or 2 incoming."),
               result_intention="Zero after initialization; invalid arguments raise an error.",
               return_argument_intention="Zero after the empty page is initialized.")
    validate_function, validate_args = g.function(
        2, ("int64",), "int64",
        "Validate a canonical experimental adjacency leaf and return its key count.", validate,
        parameter_intentions=("Live 4096-byte adjacency leaf buffer.",),
        result_intention="Number of sorted keys; malformed pages raise a binary format error.",
        return_argument_intention="The validated key count.")

    def lower_bound(block, args):
        s = Steps(block)
        count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)),
                          "Validate the page before seeking its ordered keys.")
        state = s.declare(c(0), "Check the query key before searching.")
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the stored adjacency keys.")
        key_size = s.declare(c(24), "Fixed key size for the chosen direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(key_size, c(32)))
        s.require(op("equal", g.native_call(6, 11, a(args, 1)), v(key_size)), state, "bounds_exception")
        s.require(op("less", read(a(args, 1), c(0)), c(128)), state)
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.require(op("less", read(a(args, 1), c(8)), c(128)), state)
        target_sum = incoming.declare(c(0), "Require a positive incoming target ID.")
        for index in range(8):
            incoming.edge(g.assign(target_sum, op("add", v(target_sum), read(a(args, 1), c(index)))))
        incoming.require(op("equal", op("equal", v(target_sum), c(0)), c(0)), state)
        left = s.declare(c(0), "Inclusive lower bound on the first possible matching slot.")
        right = s.declare(v(count), "Exclusive upper bound on the first possible matching slot.")
        search = s.loop(op("less", v(left), v(right)))
        middle = search.declare(op("add", v(left), op("divide", op("subtract", v(right), v(left)), c(2))),
                                "Select the middle slot without overflowing.")
        offset = search.declare(op("add", c(HEADER_SIZE), op("multiply", v(middle), v(key_size))),
                                "Locate the selected page key.")
        byte = search.declare(c(0), "Index of the next byte to compare.")
        order = search.declare(c(0), "Ordering of the page key relative to the query.")
        condition = op("multiply", op("less", v(byte), v(key_size)), op("equal", v(order), c(0)))
        compare = search.loop(condition)
        page_byte = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Byte of the page key.")
        query_byte = compare.declare(read(a(args, 1), v(byte)), "Byte of the query key.")
        smaller, not_smaller = compare.branch(op("less", v(page_byte), v(query_byte)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(query_byte), v(page_byte)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        before, at_or_after = search.branch(op("less", v(order), c(0)))
        before.edge(g.assign(left, op("add", v(middle), c(1))))
        at_or_after.edge(g.assign(right, v(middle)))
        return v(left), s.position

    lower_function, lower_args = g.function(
        3, ("int64", "int64"), "int64",
        "Find the lower-bound slot for a canonical adjacency key in a validated leaf.", lower_bound,
        parameter_intentions=("Live canonical 4096-byte adjacency leaf buffer.",
                              "Live canonical key buffer matching the page direction."),
        result_intention="The first slot whose key is not less than the query, or the key count.",
        return_argument_intention="The lower-bound slot.")

    def mutate(block, args, insert):
        s = Steps(block)
        slot = s.declare(g.call(lower_function, lower_args, (a(args, 0), a(args, 1))),
                         "Validate the page and key and find the insertion or deletion slot.")
        count = s.declare(op("add", read(a(args, 0), c(10)),
                             op("multiply", read(a(args, 0), c(11)), c(256))), "Current number of keys.")
        size = s.declare(g.native_call(6, 11, a(args, 1)), "Validated key size.")
        offset = s.declare(op("add", c(HEADER_SIZE), op("multiply", v(slot), v(size))), "Selected slot offset.")
        found = s.declare(c(0), "Whether the selected slot already contains the key.")
        exists, _ = s.branch(op("less", v(slot), v(count)))
        equal = exists.declare(c(1), "Assume equality until a differing byte is found.")
        cursor = exists.declare(c(0), "Index of the key byte being compared.")
        condition = op("multiply", op("less", v(cursor), v(size)), op("equal", v(equal), c(1)))
        compare = exists.loop(condition)
        equal_byte = op("equal", read(a(args, 0), op("add", v(offset), v(cursor))),
                        read(a(args, 1), v(cursor)))
        compare.edge(g.assign(equal, equal_byte))
        compare.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        exists.edge(g.assign(found, v(equal)))
        result = s.declare(c(0), "Report whether this operation changed the leaf.")
        if insert:
            missing, _ = s.branch(op("equal", v(found), c(0)))
            state = missing.declare(c(0), "Reject a full leaf before moving any bytes.")
            capacity = op("divide", c(PAGE_SIZE - HEADER_SIZE), v(size))
            missing.require(op("less", v(count), capacity), state, "bounds_exception")
            length = op("multiply", op("subtract", v(count), v(slot)), v(size))
            missing.edge(g.native_call(6, 15, a(args, 0), v(offset), a(args, 0),
                                       op("add", v(offset), v(size)), length))
            missing.edge(g.native_call(6, 15, a(args, 1), c(0), a(args, 0), v(offset), v(size)))
            missing.edge(g.assign(count, op("add", v(count), c(1))))
            missing.edge(g.native_call(6, 13, a(args, 0), c(10), op("remainder", v(count), c(256))))
            missing.edge(g.native_call(6, 13, a(args, 0), c(11), op("divide", v(count), c(256))))
            missing.edge(g.assign(result, c(1)))
        else:
            present, _ = s.branch(op("equal", v(found), c(1)))
            length = op("multiply", op("subtract", op("subtract", v(count), v(slot)), c(1)), v(size))
            present.edge(g.native_call(6, 15, a(args, 0), op("add", v(offset), v(size)),
                                       a(args, 0), v(offset), length))
            present.edge(g.assign(count, op("subtract", v(count), c(1))))
            tail = op("add", c(HEADER_SIZE), op("multiply", v(count), v(size)))
            present.edge(g.native_call(6, 14, a(args, 0), tail, v(size), c(0)))
            present.edge(g.native_call(6, 13, a(args, 0), c(10), op("remainder", v(count), c(256))))
            present.edge(g.native_call(6, 13, a(args, 0), c(11), op("divide", v(count), c(256))))
            present.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(4, ("int64", "int64"), "int64",
               "Insert a canonical key into a validated adjacency leaf.", lambda block, args: mutate(block, args, True),
               parameter_intentions=("Live canonical 4096-byte leaf buffer to update.",
                                     "Live canonical key buffer matching the page direction."),
               result_intention="One if inserted, zero if already present; a full leaf raises an error.",
               return_argument_intention="Whether a new key was inserted.")
    g.function(5, ("int64", "int64"), "int64",
               "Delete a canonical key from a validated adjacency leaf.", lambda block, args: mutate(block, args, False),
               parameter_intentions=("Live canonical 4096-byte leaf buffer to update.",
                                     "Live canonical key buffer matching the page direction."),
               result_intention="One if deleted, zero if absent.",
               return_argument_intention="Whether an existing key was deleted.")

    def split(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check both pages and the pivot before changing either buffer.")
        s.require(op("equal", op("equal", a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
        count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)),
                          "Validate the populated source leaf.")
        right_count = s.declare(g.call(validate_function, validate_args, (a(args, 1),)),
                                "Validate the destination leaf.")
        s.require(op("equal", v(right_count), c(0)), state, "bounds_exception")
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the source leaf.")
        s.require(op("equal", v(kind), read(a(args, 1), c(8))), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 2)), state, "bounds_exception")
        s.require(op("less", a(args, 2), v(count)), state, "bounds_exception")
        size = s.declare(c(24), "Key size for the selected direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(size, c(32)))
        moved = s.declare(op("subtract", v(count), a(args, 2)), "Number of keys moved to the right leaf.")
        start = s.declare(op("add", c(HEADER_SIZE), op("multiply", a(args, 2), v(size))),
                          "First source byte moved to the right leaf.")
        length = s.declare(op("multiply", v(moved), v(size)), "Number of bytes moved.")
        s.edge(g.native_call(6, 15, a(args, 0), v(start), a(args, 1), c(HEADER_SIZE), v(length)))
        s.edge(g.native_call(6, 14, a(args, 0), v(start), v(length), c(0)))
        for handle, value in ((0, lambda: a(args, 2)), (1, lambda: v(moved))):
            s.edge(g.native_call(6, 13, a(args, handle), c(10), op("remainder", value(), c(256))))
            s.edge(g.native_call(6, 13, a(args, handle), c(11), op("divide", value(), c(256))))
        return v(moved), s.position

    g.function(6, ("int64", "int64", "int64"), "int64",
               "Split a validated adjacency leaf into a source and an empty destination leaf.", split,
               parameter_intentions=("Live populated 4096-byte source leaf buffer.",
                                     "Distinct live empty 4096-byte leaf of the same direction.",
                                     "Pivot slot; both resulting leaves must be nonempty."),
               result_intention="Number of keys moved to the destination leaf.",
               return_argument_intention="The number of keys moved to the right leaf.")

    def merge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check both leaves, their ranges and combined capacity before mutation.")
        s.require(op("equal", op("equal", a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
        left_count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)), "Validate the left leaf.")
        right_count = s.declare(g.call(validate_function, validate_args, (a(args, 1),)), "Validate the right leaf.")
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the left leaf.")
        s.require(op("equal", v(kind), read(a(args, 1), c(8))), state, "bounds_exception")
        size = s.declare(c(24), "Key size for the selected direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(size, c(32)))
        total = s.declare(op("add", v(left_count), v(right_count)), "Combined key count.")
        capacity = op("divide", c(PAGE_SIZE - HEADER_SIZE), v(size))
        s.require(op("less", v(total), op("add", capacity, c(1))), state, "bounds_exception")
        both = op("multiply", op("less", c(0), v(left_count)), op("less", c(0), v(right_count)))
        nonempty, _ = s.branch(both)
        offset = nonempty.declare(op("add", c(HEADER_SIZE),
                                      op("multiply", op("subtract", v(left_count), c(1)), v(size))),
                                  "Locate the last left key.")
        byte = nonempty.declare(c(0), "Index of the next boundary byte to compare.")
        order = nonempty.declare(c(0), "The left boundary must precede the right boundary.")
        condition = op("multiply", op("less", v(byte), v(size)), op("equal", v(order), c(0)))
        compare = nonempty.loop(condition)
        left_byte = compare.declare(read(a(args, 0), op("add", v(offset), v(byte))), "Last left key byte.")
        right_byte = compare.declare(read(a(args, 1), op("add", c(HEADER_SIZE), v(byte))),
                                     "First right key byte.")
        smaller, not_smaller = compare.branch(op("less", v(left_byte), v(right_byte)))
        smaller.edge(g.assign(order, c(-1)))
        greater, _ = not_smaller.branch(op("less", v(right_byte), v(left_byte)))
        greater.edge(g.assign(order, c(1)))
        compare.edge(g.assign(byte, op("add", v(byte), c(1))))
        nonempty.require(op("equal", v(order), c(-1)), state, "bounds_exception")
        length = s.declare(op("multiply", v(right_count), v(size)), "Number of right-key bytes to move.")
        destination = s.declare(op("add", c(HEADER_SIZE), op("multiply", v(left_count), v(size))),
                                "First free byte in the left leaf.")
        s.edge(g.native_call(6, 15, a(args, 1), c(HEADER_SIZE), a(args, 0), v(destination), v(length)))
        s.edge(g.native_call(6, 14, a(args, 1), c(HEADER_SIZE), v(length), c(0)))
        s.edge(g.native_call(6, 13, a(args, 0), c(10), op("remainder", v(total), c(256))))
        s.edge(g.native_call(6, 13, a(args, 0), c(11), op("divide", v(total), c(256))))
        s.edge(g.native_call(6, 13, a(args, 1), c(10), c(0)))
        s.edge(g.native_call(6, 13, a(args, 1), c(11), c(0)))
        return v(right_count), s.position

    g.function(7, ("int64", "int64"), "int64",
               "Merge ordered adjacency leaves into the left leaf and empty the right leaf.", merge,
               parameter_intentions=("Live canonical left leaf buffer.",
                                     "Distinct live canonical right leaf of the same direction."),
               result_intention="Number of keys moved; overlapping ranges or insufficient capacity raise an error.",
               return_argument_intention="The number of keys moved from the right leaf.")

    def key_at(block, args):
        s = Steps(block)
        count = s.declare(g.call(validate_function, validate_args, (a(args, 0),)), "Validate the source leaf.")
        state = s.declare(c(0), "Check the slot and destination before copying.")
        s.require(op("equal", op("less", a(args, 1), c(0)), c(0)), state, "bounds_exception")
        s.require(op("less", a(args, 1), v(count)), state, "bounds_exception")
        kind = s.declare(read(a(args, 0), c(8)), "Direction of the stored keys.")
        size = s.declare(c(24), "Key size for the selected direction.")
        incoming, _ = s.branch(op("equal", v(kind), c(2)))
        incoming.edge(g.assign(size, c(32)))
        s.require(op("equal", g.native_call(6, 11, a(args, 2)), v(size)), state, "bounds_exception")
        offset = op("add", c(HEADER_SIZE), op("multiply", a(args, 1), v(size)))
        s.edge(g.native_call(6, 15, a(args, 0), offset, a(args, 2), c(0), v(size)))
        return c(0), s.position

    g.function(8, ("int64", "int64", "int64"), "int64",
               "Copy a key from a validated adjacency leaf into a key buffer.", key_at,
               parameter_intentions=("Live canonical 4096-byte adjacency leaf buffer.",
                                     "Zero-based slot containing an existing key.",
                                     "Live key-sized destination buffer."),
               result_intention="Zero after copying the key; invalid slots or buffers raise an error.",
               return_argument_intention="Zero after the key is copied.")
    document = g.document()
    document["metadata"][0]["library_id"] = 72
    return document


if __name__ == "__main__":
    print_document(build())
