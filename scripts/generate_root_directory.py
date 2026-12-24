"""Generate a checksummed directory mapping table IDs to tree roots."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAGIC = b"GUBIDD01"
HEADER = 32
ENTRY = 16
CAPACITY = (PAGE_SIZE - HEADER - 4) // ENTRY


def build(magic=MAGIC, library_id=44, head_name="bitmap", head_updates=False, manifest_support=False):
    g = Graph()
    function = g.node(K.EXTERNAL_FUNCTION, "Move bytes within a positioned buffer.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for operation, count in ((8, 1), (9, 1), (14, 2), (15, 3)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 9,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[operation] = function, definitions
    if manifest_support:
        legacy = g.node(K.EXTERNAL_FUNCTION, "Validate a legacy bitmap root directory before conversion.")
        legacy_proto, legacy_args = g.prototype(("int64",), "int64")
        g.edge(legacy, legacy_proto, 1, 0)
        g.imports.append({"local_node_id": legacy, "library_id": 70, "external_id": 2,
                          "source": 0, "bundle_version": None})
        copy = g.node(K.EXTERNAL_FUNCTION, "Copy a validated legacy directory to a distinct destination.")
        copy_proto, copy_args = g.prototype(("int64",) * 5, "int64")
        g.edge(copy, copy_proto, 1, 0)
        g.imports.append({"local_node_id": copy, "library_id": 6, "external_id": 15,
                          "source": 1, "bundle_version": 7})
        g.native[(6, 15)] = copy, copy_args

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

    def slot(index):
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

    def validate(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject malformed root directories.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(9, a(args, 0)))
        for index, byte in enumerate(magic):
            s.require(eq(g.native_call(6, 12, a(args, 0), c(index)), c(byte)),
                      state, "binary_format_exception")
        count = s.declare(call(14, a(args, 0), c(8)), "Read the entry count.")
        bitmap = s.declare(call(14, a(args, 0), c(16)), f"Read the {head_name} page ID.")
        s.require(le(v(count), c(CAPACITY)), state, "binary_format_exception")
        s.require(le(c(2), v(bitmap)), state, "binary_format_exception")
        s.require(op("less", v(bitmap), c(MAX_PAGES)), state, "binary_format_exception")
        if manifest_support:
            manifest = s.declare(call(14, a(args, 0), c(24)), "Read the manifest page ID.")
            absent = eq(v(manifest), c(0))
            present_valid = op("multiply", le(c(2), v(manifest)), op("less", v(manifest), c(MAX_PAGES)))
            s.require(eq(op("add", absent, present_valid), c(1)), state, "binary_format_exception")
            s.require(eq(eq(v(manifest), v(bitmap)), c(0)), state, "binary_format_exception")
        else:
            s.require(eq(call(14, a(args, 0), c(24)), c(0)), state, "binary_format_exception")
        cursor = s.declare(c(0), "Validate table and root identities.")
        previous = s.declare(c(0), "Require strictly increasing table IDs.")
        scan = s.loop(op("less", v(cursor), v(count)))
        table = scan.declare(call(14, a(args, 0), slot(v(cursor))), "Read the table ID.")
        root = scan.declare(call(14, a(args, 0), op("add", slot(v(cursor)), c(8))), "Read the root ID.")
        scan.require(op("less", v(previous), v(table)), state, "binary_format_exception")
        scan.require(le(c(2), v(root)), state, "binary_format_exception")
        scan.require(op("less", v(root), c(MAX_PAGES)), state, "binary_format_exception")
        scan.require(eq(eq(v(root), v(bitmap)), c(0)), state, "binary_format_exception")
        if manifest_support:
            scan.require(eq(eq(v(root), v(manifest)), c(0)), state, "binary_format_exception")
        other = scan.declare(c(0), "Reject repeated roots.")
        duplicates = scan.loop(op("less", v(other), v(cursor)))
        other_root = call(14, a(args, 0), op("add", slot(v(other)), c(8)))
        duplicates.require(eq(eq(other_root, v(root)), c(0)), state, "binary_format_exception")
        duplicates.edge(g.assign(other, op("add", v(other), c(1))))
        scan.edge(g.assign(previous, v(table)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(count), s.position

    valid_fn, valid_args = g.function(2, ("int64",), "int64", "Validate a root directory.", validate)

    def initialize(block, args):
        s = Steps(block)
        state = s.declare(c(0), f"Check the {head_name} page ID and directory buffer.")
        s.require(eq(g.native_call(6, 11, a(args, 0)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(le(c(2), a(args, 1)), state, "numeric_range_exception")
        s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "numeric_range_exception")
        s.edge(g.native_call(6, 14, a(args, 0), c(0), c(PAGE_SIZE), c(0)))
        for index, byte in enumerate(magic):
            s.edge(g.native_call(6, 13, a(args, 0), c(index), c(byte)))
        s.edge(call(15, a(args, 0), c(16), a(args, 1)))
        return call(8, a(args, 0)), s.position

    g.function(1, ("int64",) * 2, "int64", "Initialize an empty root directory.", initialize)

    def set_root(block, args):
        s = Steps(block)
        count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
        state = s.declare(c(0), "Validate the new table and root before mutation.")
        s.require(op("less", c(0), a(args, 1)), state, "numeric_range_exception")
        s.require(le(c(2), a(args, 2)), state, "numeric_range_exception")
        s.require(op("less", a(args, 2), c(MAX_PAGES)), state, "numeric_range_exception")
        s.require(eq(eq(call(14, a(args, 0), c(16)), a(args, 2)), c(0)), state, "numeric_range_exception")
        if manifest_support:
            s.require(eq(eq(call(14, a(args, 0), c(24)), a(args, 2)), c(0)),
                      state, "numeric_range_exception")
        cursor = s.declare(c(0), "Find the insertion position.")
        position = s.declare(v(count), "Default to appending the table.")
        found = s.declare(c(0), "Track replacement of an existing table.")
        scan = s.loop(op("less", v(cursor), v(count)))
        table = scan.declare(call(14, a(args, 0), slot(v(cursor))), "Read a table ID.")
        root = scan.declare(call(14, a(args, 0), op("add", slot(v(cursor)), c(8))), "Read a root ID.")
        same, other = scan.branch(eq(v(table), a(args, 1)))
        same.edge(g.assign(found, c(1)))
        same.edge(g.assign(position, v(cursor)))
        other.require(eq(eq(v(root), a(args, 2)), c(0)), state, "bounds_exception")
        higher, _ = scan.branch(op("less", a(args, 1), v(table)))
        unset, _ = higher.branch(eq(v(position), v(count)))
        unset.edge(g.assign(position, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        absent, _ = s.branch(eq(v(found), c(0)))
        absent.require(op("less", v(count), c(CAPACITY)), state, "bounds_exception")
        moved = op("multiply", op("subtract", v(count), v(position)), c(ENTRY))
        absent.edge(g.native_call(6, 15, a(args, 0), slot(v(position)), a(args, 0),
                                  slot(op("add", v(position), c(1))), moved))
        absent.edge(call(15, a(args, 0), c(8), op("add", v(count), c(1))))
        s.edge(call(15, a(args, 0), slot(v(position)), a(args, 1)))
        s.edge(call(15, a(args, 0), op("add", slot(v(position)), c(8)), a(args, 2)))
        s.edge(call(8, a(args, 0)))
        return v(found), s.position

    g.function(3, ("int64",) * 3, "int64", "Insert or replace a table root.", set_root)

    def get_root(block, args):
        s = Steps(block)
        count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
        s.require(op("less", c(0), a(args, 1)), count, "numeric_range_exception")
        cursor = s.declare(c(0), "Scan table IDs.")
        result = s.declare(c(0), "Return zero when absent.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(14, a(args, 0), slot(v(cursor))), a(args, 1)))
        match.edge(g.assign(result, call(14, a(args, 0), op("add", slot(v(cursor)), c(8)))))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(result), s.position

    g.function(4, ("int64",) * 2, "int64", "Find a table root or return zero.", get_root)

    def inspect(block, args, offset):
        s = Steps(block)
        count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
        s.require(le(c(0), a(args, 1)), count, "bounds_exception")
        s.require(op("less", a(args, 1), v(count)), count, "bounds_exception")
        return call(14, a(args, 0), op("add", slot(a(args, 1)), c(offset))), s.position

    g.function(5, ("int64",) * 2, "int64", "Read a table ID by index.",
               lambda block, args: inspect(block, args, 0))
    g.function(6, ("int64",) * 2, "int64", "Read a root page ID by index.",
               lambda block, args: inspect(block, args, 8))

    def remove(block, args):
        s = Steps(block)
        count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
        s.require(op("less", c(0), a(args, 1)), count, "numeric_range_exception")
        cursor = s.declare(c(0), "Find the table to remove.")
        position = s.declare(v(count), "Use the count when absent.")
        scan = s.loop(op("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(14, a(args, 0), slot(v(cursor))), a(args, 1)))
        match.edge(g.assign(position, v(cursor)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        result = s.declare(c(0), "Return zero when absent.")
        present, _ = s.branch(op("less", v(position), v(count)))
        length = op("multiply", op("subtract", op("subtract", v(count), v(position)), c(1)), c(ENTRY))
        present.edge(g.native_call(6, 15, a(args, 0), slot(op("add", v(position), c(1))),
                                   a(args, 0), slot(v(position)), length))
        present.edge(g.native_call(6, 14, a(args, 0), slot(op("subtract", v(count), c(1))), c(ENTRY), c(0)))
        present.edge(call(15, a(args, 0), c(8), op("subtract", v(count), c(1))))
        present.edge(call(8, a(args, 0)))
        present.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(7, ("int64",) * 2, "int64", "Remove a table from the directory.", remove)

    def bitmap(block, args):
        s = Steps(block)
        s.edge(g.call(valid_fn, valid_args, (a(args, 0),)))
        return call(14, a(args, 0), c(16)), s.position

    g.function(8, ("int64",), "int64", f"Read the {head_name} page ID.", bitmap)
    if head_updates:
        def set_head(block, args):
            s = Steps(block)
            count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
            state = s.declare(c(0), "Check the new directory head before changing the page.")
            s.require(le(c(2), a(args, 1)), state, "bounds_exception")
            s.require(op("less", a(args, 1), c(MAX_PAGES)), state, "bounds_exception")
            if manifest_support:
                s.require(eq(eq(call(14, a(args, 0), c(24)), a(args, 1)), c(0)), state, "bounds_exception")
            cursor = s.declare(c(0), "Reject a directory head that is also a tree root.")
            scan = s.loop(op("less", v(cursor), v(count)))
            root = call(14, a(args, 0), op("add", slot(v(cursor)), c(8)))
            scan.require(eq(eq(root, a(args, 1)), c(0)), state, "bounds_exception")
            scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
            s.edge(call(15, a(args, 0), c(16), a(args, 1)))
            s.edge(call(8, a(args, 0)))
            return c(0), s.position

        g.function(9, ("int64",) * 2, "int64", f"Set the {head_name} page ID.", set_head)
    if manifest_support:
        def manifest(block, args):
            s = Steps(block)
            s.edge(g.call(valid_fn, valid_args, (a(args, 0),)))
            return call(14, a(args, 0), c(24)), s.position

        g.function(10, ("int64",), "int64", "Read the optional adjacency manifest page ID.", manifest,
                   parameter_intentions=("Live 4096-byte version-three rooted directory buffer.",),
                   result_intention="The manifest page ID, or zero when no manifest is recorded.",
                   return_argument_intention="The validated manifest page ID, or zero.")

        def set_manifest(block, args):
            s = Steps(block)
            count = s.declare(g.call(valid_fn, valid_args, (a(args, 0),)), "Validate the directory.")
            state = s.declare(c(0), "Check the proposed manifest ID before changing the page.")
            absent = eq(a(args, 1), c(0))
            present_valid = op("multiply", le(c(2), a(args, 1)), op("less", a(args, 1), c(MAX_PAGES)))
            s.require(eq(op("add", absent, present_valid), c(1)), state, "bounds_exception")
            s.require(eq(eq(call(14, a(args, 0), c(16)), a(args, 1)), c(0)), state, "bounds_exception")
            cursor = s.declare(c(0), "Reject a manifest ID already used by a table root.")
            scan = s.loop(op("less", v(cursor), v(count)))
            root = call(14, a(args, 0), op("add", slot(v(cursor)), c(8)))
            scan.require(eq(eq(root, a(args, 1)), c(0)), state, "bounds_exception")
            scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
            s.edge(call(15, a(args, 0), c(24), a(args, 1)))
            s.edge(call(8, a(args, 0)))
            return c(0), s.position

        g.function(11, ("int64",) * 2, "int64", "Set or clear the adjacency manifest page ID.", set_manifest,
                   parameter_intentions=("Live 4096-byte version-three rooted directory buffer.",
                                         "Manifest page ID, or zero to clear it."),
                   result_intention="Zero after the checked page is updated.",
                   return_argument_intention="Zero after updating the manifest page ID.")

        def upgrade(block, args):
            s = Steps(block)
            state = s.declare(g.call(legacy, legacy_args, (a(args, 0),)),
                              "Validate the legacy source before touching the destination.")
            s.require(eq(g.native_call(6, 11, a(args, 1)), c(PAGE_SIZE)), state, "bounds_exception")
            s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state, "bounds_exception")
            s.edge(g.native_call(6, 15, a(args, 0), c(0), a(args, 1), c(0), c(PAGE_SIZE)))
            for index, byte in enumerate(magic):
                s.edge(g.native_call(6, 13, a(args, 1), c(index), c(byte)))
            s.edge(call(8, a(args, 1)))
            return c(0), s.position

        g.function(12, ("int64",) * 2, "int64", "Convert a legacy bitmap directory to an unindexed version-three page.",
                   upgrade, parameter_intentions=("Live valid 4096-byte GUBIDD02 source buffer.",
                                                  "Distinct live 4096-byte destination buffer."),
                   result_intention="Zero after conversion; invalid inputs raise an error.",
                   return_argument_intention="Zero after copying and resealing the converted page.")
    document = g.document()
    document["metadata"][0]["library_id"] = library_id
    return document


if __name__ == "__main__":
    print_document(build())
