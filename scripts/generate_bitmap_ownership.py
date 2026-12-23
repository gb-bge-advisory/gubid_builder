"""Generate fixed-size bitmap ownership checks over a caller-supplied inventory.

Operations 1 and 2 take (cache/write_set, sequence, descriptor_work,
bitmap_id_work, page_work, inventory, ownership_work). The last three vector
handles are distinct numeric vectors: bitmap_id_work has one entry per
descriptor, ownership_work has exactly inventory length plus descriptor count.
Each operation returns the inventory length. A malformed inventory or mismatch
raises binary_format_exception; invalid handles, aliases or workspace sizes
raise bounds_exception, with other dependency errors propagated. On failure
the inventory, sequence, write set and file are unchanged; workspaces and the
cache can change.
The inventory is an unordered, complete list from separately validated graph
traversal. All byte handles, including the borrowed cache, must be distinct.
The caller keeps the locked cache, write set, sequence and inventory stable.
These operations do not validate reachability, references, or journal
atomicity, and do not support file growth or shrinkage.

After library 62 verifies every bitmap, this library sorts the combined IDs
and scans each managed bit once. Its own work is O(p + (n+r) log(n+r))
for p managed pages, n inventory IDs and r bitmap ranges, with O(n+r)
caller-owned vector space. Library 62 and cache/write-set operations have
additional validation and lookup costs; in particular each staged read can
scan the write set, and each cache read can scan its slots.
"""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_allocation_bitmap import HEADER
from scripts.generate_bitmap_range_descriptor import SIZE
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    for operation in ("bit_and", "bit_shift_left"):
        g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS[f"{operation}_int64"])
        for side in ("left", "right"):
            definition = BUILTINS[f"{operation}_{side}_argument"]
            g.node(K.ARGUMENT_DEFINITION, node_id=definition)
            g.edge(definition, BUILTINS["int64_type"], 2, 0)
    imports = {}
    for library, operation, count, source, version in (
        (6, 15, 5, 1, 7), (7, 2, 1, 0, None), (7, 3, 2, 0, None),
        (7, 4, 3, 0, None), (7, 26, 1, 0, None),
        (11, 3, 3, 0, None), (11, 6, 1, 0, None),
        (18, 4, 3, 0, None), (18, 9, 1, 0, None),
        (60, 3, 1, 0, None), (60, 4, 1, 0, None), (60, 5, 1, 0, None),
        (62, 1, 5, 0, None), (62, 2, 5, 0, None),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call library {library} operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library,
                          "external_id": operation, "source": source, "bundle_version": version})
        imports[library, operation] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, position):
        return g.argument_value(args[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    def le(left, right):
        return eq(op("less", right, left), c(0))

    def call(library, operation, *values):
        function, definitions = imports[library, operation]
        return g.call(function, definitions, values)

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

    def verify(block, args, staged):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliased numeric vectors before any workspace writes.")
        for left, right in ((3, 5), (3, 6), (5, 6)):
            s.require(eq(eq(a(args, left), a(args, right)), c(0)), state, "bounds_exception")
        inventory_count = s.declare(call(7, 2, a(args, 5)), "Check and measure the inventory.")
        work_count = s.declare(call(7, 2, a(args, 6)), "Check and measure the ownership workspace.")
        count = s.declare(call(62, 2 if staged else 1, *(a(args, i) for i in range(5))),
                          "Validate complete coverage and every bitmap including cross-range owners.")
        total = s.declare(op("add", v(count), v(inventory_count)), "Count all required owners.")
        s.require(eq(v(work_count), v(total)), state, "bounds_exception")
        cache = s.declare(call(18, 9, a(args, 0)) if staged else a(args, 0), "Use the locked cache.")
        pages = s.declare(call(11, 6, v(cache)), "Read the unchanged physical page count.")
        s.require(le(v(total), op("subtract", v(pages), c(2))), state, "binary_format_exception")
        index = s.declare(c(0), "Copy bitmap owners and inventory into private sorting workspace.")
        bitmaps = s.loop(op("less", v(index), v(count)))
        bitmaps.edge(call(7, 4, a(args, 6), v(index), call(7, 3, a(args, 3), v(index))))
        bitmaps.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(g.assign(index, c(0)))
        inventory = s.loop(op("less", v(index), v(inventory_count)))
        inventory.edge(call(7, 4, a(args, 6), op("add", v(count), v(index)),
                            call(7, 3, a(args, 5), v(index))))
        inventory.edge(g.assign(index, op("add", v(index), c(1))))
        s.edge(call(7, 26, a(args, 6)))
        s.edge(g.assign(index, c(0)))
        previous = s.declare(c(1), "Reject duplicates and IDs outside the managed file.")
        check = s.loop(op("less", v(index), v(total)))
        current = check.declare(call(7, 3, a(args, 6), v(index)), "Read a sorted owner.")
        check.require(op("less", v(previous), v(current)), state, "binary_format_exception")
        check.require(op("less", v(current), v(pages)), state, "binary_format_exception")
        check.edge(g.assign(previous, v(current)))
        check.edge(g.assign(index, op("add", v(index), c(1))))

        cursor = s.declare(c(0), "Merge the sorted owners with the validated bitmap bits.")
        next_id = s.declare(v(pages), "Use the file end as a sentinel.")
        nonempty, _ = s.branch(op("less", v(cursor), v(total)))
        nonempty.edge(g.assign(next_id, call(7, 3, a(args, 6), v(cursor))))
        s.edge(g.assign(index, c(0)))
        ranges = s.loop(op("less", v(index), v(count)))
        ranges.edge(call(6, 15, a(args, 1), op("multiply", v(index), c(SIZE)),
                         a(args, 2), c(0), c(SIZE)))
        first = ranges.declare(call(60, 3, a(args, 2)), "Read the validated range.")
        length = ranges.declare(call(60, 4, a(args, 2)), "Read its length.")
        bitmap = ranges.declare(call(60, 5, a(args, 2)), "Load its validated bitmap image.")
        ranges.edge(call(18, 4, a(args, 0), v(bitmap), a(args, 4)) if staged else
                    call(11, 3, v(cache), v(bitmap), a(args, 4)))
        offset = ranges.declare(c(0), "Compare each managed bit exactly once.")
        scan = ranges.loop(op("less", v(offset), v(length)))
        byte = scan.declare(g.native_call(6, 12, a(args, 4),
                            op("add", c(HEADER), op("divide", v(offset), c(8)))), "Read bitmap byte.")
        mask = scan.declare(op("bit_shift_left", c(1), op("remainder", v(offset), c(8))), "Select bit.")
        allocated = scan.declare(eq(eq(op("bit_and", v(byte), v(mask)), c(0)), c(0)),
                                 "Read the allocation bit.")
        page = scan.declare(op("add", v(first), v(offset)), "Identify the managed page.")
        owned = scan.declare(eq(v(page), v(next_id)), "Check the next sorted owner.")
        scan.require(eq(v(allocated), v(owned)), state, "binary_format_exception")
        found, _ = scan.branch(eq(v(owned), c(1)))
        found.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        more, last = found.branch(op("less", v(cursor), v(total)))
        more.edge(g.assign(next_id, call(7, 3, a(args, 6), v(cursor))))
        last.edge(g.assign(next_id, v(pages)))
        scan.edge(g.assign(offset, op("add", v(offset), c(1))))
        ranges.edge(g.assign(index, op("add", v(index), c(1))))
        s.require(eq(v(cursor), v(total)), state, "binary_format_exception")
        return v(inventory_count), s.position

    g.function(1, ("int64",) * 7, "int64", "Check cached bitmap allocation against complete ownership.",
               lambda block, args: verify(block, args, False))
    g.function(2, ("int64",) * 7, "int64", "Check staged bitmap allocation against complete ownership.",
               lambda block, args: verify(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 66
    document["metadata"][0]["language_version"] = 12
    return document


if __name__ == "__main__":
    print_document(build())
