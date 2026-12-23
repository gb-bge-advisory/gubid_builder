"""Generate an inventory of pages owned by specified staged restricted trees.

1: count(write_set, roots, root, leaf, overflow, markers) -> page count
2: fill(write_set, roots, root, leaf, overflow, markers, vector) -> page count

The root list is a nonempty, strictly increasing array of little-endian int64
page IDs. Page workspaces are 4096 bytes; markers has one byte per physical
page. All byte handles, including the borrowed cache, must be distinct. The
numeric vector belongs to a separate handle registry and must have exactly
the number of entries returned by count. Fill repeats the full validation,
then writes ascending page IDs. Discard the vector after any fill failure.

The caller must keep the file exclusively locked, use its correctly refreshed
cache and active write set, and hold the file, write set and roots stable
across count, fill and any subsequent bitmap check. Workspaces and cache may
change on failure; file, write set and roots do not. Pages 0 and 1 are reserved,
not included; bitmap pages are not preclaimed. This lists only the specified
trees, not other roots or reserved pages, which the caller must include
separately. It checks storage structure and ownership, not graph semantics.
No resize, commit, journaling, or complete-catalog guarantee is provided.
"""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    imports = {}
    for library, operations in (
        (7, ((2, 1), (4, 3))), (9, ((14, 2),)), (11, ((6, 1),)),
        (13, ((1, 1), (3, 2), (4, 4), (7, 2))), (14, ((2, 1),)),
        (18, ((4, 3), (9, 1))), (23, ((3, 1), (10, 4))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    for operation in (10, 17):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions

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

    def verify(block, args, fill):
        s = Steps(block)
        state = s.declare(c(0), "Check the staged binding and distinct byte buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the active write-set binding.")
        pages = s.declare(call(11, 6, v(cache)), "Count physical pages.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(1, 6)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (2, 3, 4):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)),
                      state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), v(pages)), state, "bounds_exception")
        roots_size = s.declare(g.native_call(6, 11, a(args, 1)), "Measure root IDs.")
        s.require(op("less", c(0), v(roots_size)), state, "bounds_exception")
        s.require(eq(op("remainder", v(roots_size), c(8)), c(0)), state, "bounds_exception")
        root_count = s.declare(op("divide", v(roots_size), c(8)), "Count roots.")
        s.require(op("less", v(root_count), v(pages)), state, "bounds_exception")
        if fill:
            vector_size = s.declare(call(7, 2, a(args, 6)), "Validate the output vector.")
        s.require(op("less", c(1), v(pages)), state, "binary_format_exception")
        s.edge(g.native_call(6, 14, a(args, 5), c(0), v(pages), c(0)))
        for page in (0, 1):
            s.edge(g.native_call(6, 13, a(args, 5), c(page), c(1)))

        cursor = s.declare(c(0), "Claim roots before any leaves.")
        previous = s.declare(c(0), "Enforce strictly increasing IDs.")
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Read root.")
        roots.require(op("less", v(previous), v(root_id)), state, "binary_format_exception")
        roots.require(op("less", v(root_id), v(pages)), state, "binary_format_exception")
        roots.require(eq(g.native_call(6, 12, a(args, 5), v(root_id)), c(0)), state, "binary_format_exception")
        roots.edge(g.native_call(6, 13, a(args, 5), v(root_id), c(1)))
        roots.edge(g.assign(previous, v(root_id)))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        s.edge(g.assign(cursor, c(0)))
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Load root.")
        roots.edge(call(18, 4, a(args, 0), v(root_id), a(args, 2)))
        routes = roots.declare(call(14, 2, a(args, 2)), "Validate routing page.")
        index = roots.declare(c(0), "Claim all leaves before any overflow.")
        leaves = roots.loop(op("less", v(index), v(routes)))
        leaf_id = leaves.declare(call(9, 14, a(args, 2), op("add", entry(v(index)), c(8))), "Read leaf.")
        leaves.require(op("less", c(0), v(leaf_id)), state, "binary_format_exception")
        leaves.require(op("less", v(leaf_id), v(pages)), state, "binary_format_exception")
        leaves.require(eq(g.native_call(6, 12, a(args, 5), v(leaf_id)), c(0)), state, "binary_format_exception")
        leaves.edge(g.native_call(6, 13, a(args, 5), v(leaf_id), c(1)))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        s.edge(g.assign(cursor, c(0)))
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Load root.")
        roots.edge(call(18, 4, a(args, 0), v(root_id), a(args, 2)))
        routes = roots.declare(call(14, 2, a(args, 2)), "Validate routing page.")
        lower = roots.declare(c(0), "Track the exclusive lower bound.")
        index = roots.declare(c(0), "Visit leaves.")
        leaves = roots.loop(op("less", v(index), v(routes)))
        upper = leaves.declare(call(9, 14, a(args, 2), entry(v(index))), "Read inclusive upper bound.")
        leaf_id = leaves.declare(call(9, 14, a(args, 2), op("add", entry(v(index)), c(8))), "Read leaf.")
        leaves.edge(call(18, 4, a(args, 0), v(leaf_id), a(args, 3)))
        leaves.edge(call(13, 1, a(args, 3)))
        key = leaves.declare(call(13, 7, a(args, 3), c(0)), "Find first key.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.require(op("less", v(lower), v(key)), state, "binary_format_exception")
        records.require(le(v(key), v(upper)), state, "binary_format_exception")
        length = records.declare(call(13, 3, a(args, 3), v(key)), "Measure envelope.")
        envelope = records.declare(g.native_call(6, 10, v(length)), "Allocate envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), v(key), v(envelope), c(0)))
        kind = body.declare(call(23, 3, v(envelope)), "Validate envelope.")
        external, _ = body.branch(eq(v(kind), c(1)))
        external.edge(call(23, 10, v(envelope), a(args, 0), a(args, 4), a(args, 5)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        records.edge(g.assign(key, call(13, 7, a(args, 3), v(key))))
        leaves.edge(g.assign(lower, v(upper)))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        count = s.declare(c(0), "Count claimed ordinary pages.")
        s.edge(g.assign(cursor, c(2)))
        scan = s.loop(op("less", v(cursor), v(pages)))
        claimed, _ = scan.branch(eq(g.native_call(6, 12, a(args, 5), v(cursor)), c(1)))
        claimed.edge(g.assign(count, op("add", v(count), c(1))))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        if fill:
            s.require(eq(v(vector_size), v(count)), state, "bounds_exception")
            s.edge(g.assign(cursor, c(2)))
            index = s.declare(c(0), "Write sorted inventory after complete validation.")
            scan = s.loop(op("less", v(cursor), v(pages)))
            claimed, _ = scan.branch(eq(g.native_call(6, 12, a(args, 5), v(cursor)), c(1)))
            claimed.edge(call(7, 4, a(args, 6), v(index), v(cursor)))
            claimed.edge(g.assign(index, op("add", v(index), c(1))))
            scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(count), s.position

    contract = (" Requires an exclusively locked stable file, correctly refreshed bound cache and active "
                "write set; keep file, set and roots unchanged across count, fill and bitmap check. "
                "Roots are a nonempty strictly increasing array of little-endian int64 page IDs. "
                "All byte handles including cache and set are distinct; root, leaf and overflow buffers "
                "are 4096 bytes; markers has one byte per physical page. Vector handles are in a "
                "separate registry. Validates routing bounds, slotted maps, tagged envelopes, overflow "
                "chains and unique ownership. Only specified roots are inventoried; there is no guarantee "
                "that other roots were not omitted. Add other reserved ordinary pages yourself. Pages 0 "
                "and 1 are reserved, not output; bitmap pages are not preclaimed. No full graph semantic "
                "validation, resize, journal or commit. Scratch and cache may change on failure; file, "
                "write set and roots do not.")
    g.function(1, ("int64",) * 6, "int64",
               "Count(write_set, roots, root, leaf, overflow, markers) returns owned page count." + contract,
               lambda block, args: verify(block, args, False))
    g.function(2, ("int64",) * 7, "int64",
               "Fill(write_set, roots, root, leaf, overflow, markers, vector) repeats validation and "
               "fills a numeric vector of exactly count entries in ascending order; discard vector on failure."
               + contract,
               lambda block, args: verify(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 67
    return document


if __name__ == "__main__":
    print_document(build())
