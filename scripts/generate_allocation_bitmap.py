"""Generate experimental checksummed allocation-bitmap pages."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDA01"
HEADER = 32
CAPACITY = (PAGE_SIZE - HEADER - 4) * 8


def build():
    g = Graph()
    for operation in ("bit_and", "bit_shift_left"):
        g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS[f"{operation}_int64"])
        for side in ("left", "right"):
            definition = BUILTINS[f"{operation}_{side}_argument"]
            g.node(K.ARGUMENT_DEFINITION, node_id=definition)
            g.edge(definition, BUILTINS["int64_type"], 2, 0)
    imports = {}
    for operation, count in ((8, 1), (9, 1), (14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[operation] = function, definitions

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

    def call(operation, *values):
        function, definitions = imports[operation]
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
        state = s.declare(c(0), "Reject malformed allocation maps.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(9, a(args, 0)))
        for index, byte in enumerate(MAGIC):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        base = s.declare(call(14, a(args, 0), c(8)), "Read the first managed page.")
        count = s.declare(call(14, a(args, 0), c(16)), "Read the managed page count.")
        available = s.declare(call(14, a(args, 0), c(24)), "Read the stored free count.")
        s.require(le(c(2), v(base)), state, "binary_format_exception")
        s.require(op("less", v(base), c(MAX_PAGES)), state, "binary_format_exception")
        s.require(op("less", c(0), v(count)), state, "binary_format_exception")
        s.require(le(v(count), c(CAPACITY)), state, "binary_format_exception")
        s.require(le(v(count), op("subtract", c(MAX_PAGES), v(base))), state, "binary_format_exception")
        s.require(le(v(available), v(count)), state, "binary_format_exception")
        position = s.declare(c(0), "Inspect every bitmap byte including padding.")
        free = s.declare(c(0), "Count free managed pages.")
        scan = s.loop(op("less", v(position), c(CAPACITY // 8)))
        byte_offset = op("add", c(HEADER), v(position))
        byte = scan.declare(g.native_call(6, 12, a(args, 0), byte_offset), "Read the bitmap byte.")
        first_bit = scan.declare(op("multiply", v(position), c(8)), "Locate the first bit.")
        _, not_full = scan.branch(eq(v(byte), c(255)))
        all_free, mixed = not_full.branch(eq(v(byte), c(0)))
        all_free.require(le(op("add", v(first_bit), c(8)), v(count)), state, "binary_format_exception")
        all_free.edge(g.assign(free, op("add", v(free), c(8))))
        mixed.require(op("less", v(first_bit), v(count)), state, "binary_format_exception")
        partial, _ = mixed.branch(op("less", v(count), op("add", v(first_bit), c(8))))
        width = partial.declare(op("subtract", v(count), v(first_bit)), "Find the number of managed bits.")
        power = partial.declare(op("bit_shift_left", c(1), v(width)), "Compute the padding boundary.")
        partial.require(le(op("subtract", c(256), v(power)), v(byte)), state, "binary_format_exception")
        pairs = mixed.declare(op("add", op("bit_and", v(byte), c(85)),
                                op("bit_and", op("divide", v(byte), c(2)), c(85))),
                              "Count allocated bits in two-bit groups.")
        nibbles = mixed.declare(op("add", op("bit_and", v(pairs), c(51)),
                                  op("bit_and", op("divide", v(pairs), c(4)), c(51))),
                                "Count allocated bits in four-bit groups.")
        allocated = mixed.declare(op("bit_and", op("add", v(nibbles), op("divide", v(nibbles), c(16))), c(15)),
                                  "Count allocated bits in the byte.")
        mixed.edge(g.assign(free, op("add", v(free), op("subtract", c(8), v(allocated)))))
        scan.edge(g.assign(position, op("add", v(position), c(1))))
        s.require(eq(v(free), v(available)), state, "binary_format_exception")
        return v(free), s.position

    validate_fn, validate_args = g.function(
        2, ("int64",), "int64", "Validate an allocation bitmap and return the free-page count.", validate)

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the range before touching the page.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(le(c(2), a(args, 1)), state, "numeric_range_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "numeric_range_exception")
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        s.require(le(a(args, 2), c(CAPACITY)), state, "numeric_range_exception")
        s.require(le(a(args, 2), op("subtract", c(MAX_PAGES), a(args, 1))), state, "numeric_range_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(255)))
        for index, byte in enumerate(MAGIC):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(call(15, a(args, 0), c(8), a(args, 1)))
        s.edge(call(15, a(args, 0), c(16), a(args, 2)))
        s.edge(call(15, a(args, 0), c(24), c(0)))
        return call(8, a(args, 0)), s.position

    g.function(1, ("int64",) * 3, "int64", "Initialize a range with every page marked allocated.", initialize)

    def bit_position(s, args, state):
        base = s.declare(call(14, a(args, 0), c(8)), "Read the range start.")
        count = s.declare(call(14, a(args, 0), c(16)), "Read the range length.")
        s.require(le(v(base), a(args, 1)), state, "bounds_exception")
        index = s.declare(op("subtract", a(args, 1), v(base)), "Find the page in the range.")
        s.require(op("less", v(index), v(count)), state, "bounds_exception")
        return v(index)

    def inspect_bit(s, page, index):
        offset = s.declare(op("add", c(HEADER), op("divide", index, c(8))), "Locate the bitmap byte.")
        byte = s.declare(g.native_call(6, 12, page, v(offset)), "Read the bitmap byte.")
        power = s.declare(op("bit_shift_left", c(1), op("remainder", index, c(8))), "Select the bit.")
        bit = s.declare(eq(eq(op("bit_and", v(byte), v(power)), c(0)), c(0)), "Read allocation state.")
        return offset, byte, power, bit

    def update(block, args, release):
        s = Steps(block)
        free = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the bitmap.")
        index = bit_position(s, args, free)
        offset, byte, power, bit = inspect_bit(s, a(args, 0), index)
        s.require(eq(v(bit), c(1 if release else 0)), free, "bounds_exception")
        new_byte = op("subtract" if release else "add", v(byte), v(power))
        new_free = op("add" if release else "subtract", v(free), c(1))
        s.edge(g.native_call(6, 13, a(args, 0), v(offset), new_byte))
        s.edge(call(15, a(args, 0), c(24), new_free))
        return call(8, a(args, 0)), s.position

    g.function(3, ("int64",) * 2, "int64", "Claim a free page in the range.",
               lambda block, args: update(block, args, False))
    g.function(4, ("int64",) * 2, "int64", "Release an allocated page in the range.",
               lambda block, args: update(block, args, True))

    def is_free(block, args):
        s = Steps(block)
        state = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the bitmap.")
        index = bit_position(s, args, state)
        _, _, _, bit = inspect_bit(s, a(args, 0), index)
        return eq(v(bit), c(0)), s.position

    g.function(5, ("int64",) * 2, "int64", "Return whether a managed page is free.", is_free)

    def allocate(block, args):
        s = Steps(block)
        free = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the bitmap.")
        result = s.declare(c(0), "Return zero when the bitmap is full.")
        has_free, _ = s.branch(op("less", c(0), v(free)))
        count = has_free.declare(call(14, a(args, 0), c(16)), "Read the range length.")
        base = has_free.declare(call(14, a(args, 0), c(8)), "Read the range start.")
        index = has_free.declare(c(0), "Find the first free page.")
        searching = has_free.declare(c(1), "Stop when a free bit is found.")
        loop = has_free.loop(eq(v(searching), c(1)))
        loop.require(op("less", v(index), v(count)), free, "binary_format_exception")
        byte_offset = op("add", c(HEADER), op("divide", v(index), c(8)))
        byte = loop.declare(g.native_call(6, 12, a(args, 0), byte_offset), "Read the candidate byte.")
        full, candidate = loop.branch(eq(v(byte), c(255)))
        full.edge(g.assign(index, op("add", v(index), op("subtract", c(8), op("remainder", v(index), c(8))))))
        offset, byte, power, bit = inspect_bit(candidate, a(args, 0), v(index))
        found, next_bit = candidate.branch(eq(v(bit), c(0)))
        found.edge(g.native_call(6, 13, a(args, 0), v(offset), op("add", v(byte), v(power))))
        found.edge(call(15, a(args, 0), c(24), op("subtract", v(free), c(1))))
        found.edge(call(8, a(args, 0)))
        found.edge(g.assign(result, op("add", v(base), v(index))))
        found.edge(g.assign(searching, c(0)))
        next_bit.edge(g.assign(index, op("add", v(index), c(1))))
        return v(result), s.position

    g.function(6, ("int64",), "int64", "Claim the lowest free page, or return zero if none.", allocate)
    g.function(7, (), "int64", "Return the bitmap page capacity.", lambda block, args: (c(CAPACITY), 0))

    def resize(block, args):
        s = Steps(block)
        free = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the bitmap.")
        base = s.declare(call(14, a(args, 0), c(8)), "Read the range start.")
        count = s.declare(call(14, a(args, 0), c(16)), "Read the old range length.")
        s.require(op("less", c(0), a(args, 1)), free, "numeric_range_exception")
        s.require(le(a(args, 1), c(CAPACITY)), free, "numeric_range_exception")
        s.require(le(a(args, 1), op("subtract", c(MAX_PAGES), v(base))), free, "numeric_range_exception")
        shrink, _ = s.branch(op("less", a(args, 1), v(count)))
        index = shrink.declare(a(args, 1), "Check the removed range before changing any bits.")
        boundary = shrink.declare(op("multiply", op("divide", op("add", a(args, 1), c(7)), c(8)), c(8)),
                                  "Find the end of the first partial byte.")
        shorter, _ = shrink.branch(op("less", v(count), v(boundary)))
        shorter.edge(g.assign(boundary, v(count)))
        full_bytes = shrink.declare(op("divide", op("subtract", v(count), v(boundary)), c(8)),
                                    "Count completely removed bytes.")
        suffix_start = shrink.declare(op("add", v(boundary), op("multiply", v(full_bytes), c(8))),
                                      "Locate the final partial byte.")
        prefix_check = shrink.loop(op("less", v(index), v(boundary)))
        _, _, _, bit = inspect_bit(prefix_check, a(args, 0), v(index))
        prefix_check.require(eq(v(bit), c(0)), free, "bounds_exception")
        prefix_check.edge(g.assign(index, op("add", v(index), c(1))))
        bytes_check = shrink.loop(op("less", v(index), v(suffix_start)))
        byte_offset = op("add", c(HEADER), op("divide", v(index), c(8)))
        bytes_check.require(eq(g.native_call(6, 12, a(args, 0), byte_offset), c(0)), free, "bounds_exception")
        bytes_check.edge(g.assign(index, op("add", v(index), c(8))))
        suffix_check = shrink.loop(op("less", v(index), v(count)))
        _, _, _, bit = inspect_bit(suffix_check, a(args, 0), v(index))
        suffix_check.require(eq(v(bit), c(0)), free, "bounds_exception")
        suffix_check.edge(g.assign(index, op("add", v(index), c(1))))
        shrink.edge(g.assign(index, a(args, 1)))
        prefix = shrink.loop(op("less", v(index), v(boundary)))
        offset, byte, power, _ = inspect_bit(prefix, a(args, 0), v(index))
        prefix.edge(g.native_call(6, 13, a(args, 0), v(offset), op("add", v(byte), v(power))))
        prefix.edge(g.assign(index, op("add", v(index), c(1))))
        shrink.edge(g.native_call(6, 14, a(args, 0), op("add", c(HEADER), op("divide", v(boundary), c(8))),
                                  v(full_bytes), c(255)))
        shrink.edge(g.assign(index, v(suffix_start)))
        suffix = shrink.loop(op("less", v(index), v(count)))
        offset, byte, power, _ = inspect_bit(suffix, a(args, 0), v(index))
        suffix.edge(g.native_call(6, 13, a(args, 0), v(offset), op("add", v(byte), v(power))))
        suffix.edge(g.assign(index, op("add", v(index), c(1))))
        shrink.edge(g.assign(free, op("subtract", v(free), op("subtract", v(count), a(args, 1)))))
        s.edge(call(15, a(args, 0), c(16), a(args, 1)))
        s.edge(call(15, a(args, 0), c(24), v(free)))
        return call(8, a(args, 0)), s.position

    g.function(8, ("int64",) * 2, "int64",
               "Resize the bitmap range; new pages are allocated and removed pages must be free.", resize)

    def grow_free(block, args):
        s = Steps(block)
        free = s.declare(g.call(validate_fn, validate_args, (a(args, 0),)), "Validate the bitmap.")
        base = s.declare(call(14, a(args, 0), c(8)), "Read the range start.")
        count = s.declare(call(14, a(args, 0), c(16)), "Read the old range length.")
        s.require(op("less", v(count), a(args, 1)), free, "numeric_range_exception")
        s.require(le(a(args, 1), c(CAPACITY)), free, "numeric_range_exception")
        s.require(le(a(args, 1), op("subtract", c(MAX_PAGES), v(base))), free, "numeric_range_exception")
        index = s.declare(v(count), "Mark the added entries free.")
        boundary = s.declare(op("multiply", op("divide", op("add", v(count), c(7)), c(8)), c(8)),
                             "Find the end of the first partial byte.")
        shorter, _ = s.branch(op("less", a(args, 1), v(boundary)))
        shorter.edge(g.assign(boundary, a(args, 1)))
        prefix = s.loop(op("less", v(index), v(boundary)))
        offset, byte, power, _ = inspect_bit(prefix, a(args, 0), v(index))
        prefix.edge(g.native_call(6, 13, a(args, 0), v(offset), op("subtract", v(byte), v(power))))
        prefix.edge(g.assign(index, op("add", v(index), c(1))))
        full_bytes = s.declare(op("divide", op("subtract", a(args, 1), v(boundary)), c(8)),
                               "Clear whole bytes in one operation.")
        s.edge(g.native_call(6, 14, a(args, 0), op("add", c(HEADER), op("divide", v(boundary), c(8))),
                             v(full_bytes), c(0)))
        s.edge(g.assign(index, op("add", v(boundary), op("multiply", v(full_bytes), c(8)))))
        suffix = s.loop(op("less", v(index), a(args, 1)))
        offset, byte, power, _ = inspect_bit(suffix, a(args, 0), v(index))
        suffix.edge(g.native_call(6, 13, a(args, 0), v(offset), op("subtract", v(byte), v(power))))
        suffix.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(call(15, a(args, 0), c(16), a(args, 1)))
        s.edge(call(15, a(args, 0), c(24), op("add", v(free), op("subtract", a(args, 1), v(count)))))
        return call(8, a(args, 0)), s.position

    g.function(9, ("int64",) * 2, "int64",
               "Grow the bitmap range with all newly added pages free.", grow_free)
    document = g.document()
    document["metadata"][0]["library_id"] = 25
    document["metadata"][0]["language_version"] = 12
    return document


if __name__ == "__main__":
    print_document(build())
