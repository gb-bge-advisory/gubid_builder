"""Generate a verifier for multiple tagged trees sharing one allocation map."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_allocation_bitmap import HEADER as BITMAP_HEADER
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_node_store import MAX_INLINE
from scripts.generate_routing_page import ENTRY, HEADER as ROUTING_HEADER
from scripts.generate_value_envelope import HEADER as VALUE_HEADER


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation in (10, 17):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",), "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    g.import_native(6, 26, ("int64", "int64"), "int64")
    g.import_native(6, 27, ("int64", "int64", "int64"), "int64")
    imports = {}
    for library, operations in (
        (9, ((14, 2),)), (11, ((6, 1),)), (13, ((1, 1), (2, 2), (3, 2), (4, 4),
                                                    (5, 6), (6, 2), (7, 2), (8, 2), (9, 2))),
        (14, ((2, 1), (3, 2))), (18, ((4, 3), (5, 3), (9, 1))),
        (21, ((5, 5),)), (23, ((1, 4), (3, 1), (4, 1), (5, 1), (6, 5), (10, 4))), (25, ((2, 1),)),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a fixed-size write set.")
    prototype, definitions = g.prototype(("int64",) * 6 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 18,
                      "external_id": 7, "source": 0, "bundle_version": None})
    imports[(18, 7)] = function, definitions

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

    def verify(block, args, directory=False, cached=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared staged view and isolated buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        pages = s.declare(call(11, 6, v(cache)), "Count physical pages.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 3, 4, 5, 7)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for i in (2, 3, 4, 7):
            s.require(eq(g.native_call(6, 11, a(args, i)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), v(pages)), state, "bounds_exception")
        roots_size = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the root list.")
        s.require(op("less", c(0), v(roots_size)), state, "bounds_exception")
        s.require(eq(op("remainder", v(roots_size), c(8)), c(0)), state, "bounds_exception")
        root_count = s.declare(op("divide", v(roots_size), c(8)), "Count root page IDs.")
        s.require(op("less", v(root_count), v(pages)), state, "bounds_exception")
        s.require(le(c(2), a(args, 6)), state, "bounds_exception")
        s.require(op("less", a(args, 6), v(pages)), state, "bounds_exception")
        outer = None
        if cached:
            # Any write to the write set clears its notes. The root list is a caller
            # buffer that may be rebuilt, so identify it by content and bitmap page.
            fingerprint = []
            for seed, modulus in ((1 if directory else 2, 2147483647), (3 if directory else 4, 2147483629)):
                digest = s.declare(c(seed), "Fingerprint the checked root list.")
                position = s.declare(c(-1), "Visit the bitmap page ID, then each root.")
                mixing = s.loop(op("less", v(position), v(root_count)))
                item = mixing.declare(a(args, 6), "Start with the bitmap page ID.")
                listed, _ = mixing.branch(le(c(0), v(position)))
                listed.edge(g.assign(item, call(9, 14, a(args, 1), op("multiply", v(position), c(8)))))
                mixing.edge(g.assign(digest, op(
                    "remainder", op("add", op("multiply", v(digest), c(1000003)),
                                    op("remainder", v(item), c(modulus))), c(modulus))))
                mixing.edge(g.assign(position, op("add", v(position), c(1))))
                fingerprint.append(digest)
            identity = s.declare(op("add", op("multiply", v(fingerprint[0]), c(2**31)), v(fingerprint[1])),
                                 "Combine both fingerprints.")
            known = s.declare(c(0), "Hold the noted key count plus one, or zero.")
            same, _ = s.branch(eq(g.native_call(6, 26, a(args, 0), c(2)), v(identity)))
            same.edge(g.assign(known, g.native_call(6, 26, a(args, 0), c(3))))
            outer = s
            result = s.declare(op("subtract", v(known), c(1)), "Reuse the noted key count.")
            s, _ = s.branch(eq(v(known), c(0)))
        s.edge(call(18, 4, a(args, 0), a(args, 6), a(args, 7)))
        s.edge(call(25, 2, a(args, 7)))
        base = s.declare(call(9, 14, a(args, 7), c(8)), "Read the bitmap range start.")
        count = s.declare(call(9, 14, a(args, 7), c(16)), "Read the bitmap range length.")
        s.require(le(v(base), v(pages)), state, "binary_format_exception")
        s.require(le(v(count), op("subtract", v(pages), v(base))), state, "binary_format_exception")
        s.edge(g.native_call(6, 14, a(args, 5), c(0), v(pages), c(0)))
        s.edge(g.native_call(6, 13, a(args, 5), c(0), c(1)))
        if directory:
            s.require(op("less", c(1), v(pages)), state, "binary_format_exception")
            s.edge(g.native_call(6, 13, a(args, 5), c(1), c(1)))
        s.edge(g.native_call(6, 13, a(args, 5), a(args, 6), c(1)))
        bit_index = s.declare(c(0), "Reserve free pages before claiming roots.")
        bits = s.loop(op("less", v(bit_index), v(count)))
        offset = op("add", c(BITMAP_HEADER), op("divide", v(bit_index), c(8)))
        byte = bits.declare(g.native_call(6, 12, a(args, 7), offset), "Read the bitmap byte.")
        power = bits.declare(c(1), "Select the bitmap bit.")
        shift = bits.declare(c(0), "Compute the bit mask.")
        shifts = bits.loop(op("less", v(shift), op("remainder", v(bit_index), c(8))))
        shifts.edge(g.assign(power, op("multiply", v(power), c(2))))
        shifts.edge(g.assign(shift, op("add", v(shift), c(1))))
        bit = bits.declare(op("remainder", op("divide", v(byte), v(power)), c(2)), "Read allocation state.")
        free, _ = bits.branch(eq(v(bit), c(0)))
        page = free.declare(op("add", v(base), v(bit_index)), "Find a free page.")
        free.require(eq(g.native_call(6, 12, a(args, 5), v(page)), c(0)), state, "binary_format_exception")
        free.edge(g.native_call(6, 13, a(args, 5), v(page), c(1)))
        bits.edge(g.assign(bit_index, op("add", v(bit_index), c(1))))

        cursor = s.declare(c(0), "Reserve every root before scanning leaves.")
        previous = s.declare(c(0), "Require strictly increasing root IDs.")
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Read a root ID.")
        roots.require(op("less", v(previous), v(root_id)), state, "binary_format_exception")
        roots.require(op("less", v(root_id), v(pages)), state, "binary_format_exception")
        roots.require(eq(g.native_call(6, 12, a(args, 5), v(root_id)), c(0)), state, "binary_format_exception")
        roots.edge(g.native_call(6, 13, a(args, 5), v(root_id), c(1)))
        roots.edge(g.assign(previous, v(root_id)))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        s.edge(g.assign(cursor, c(0)))
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Load a root.")
        roots.edge(call(18, 4, a(args, 0), v(root_id), a(args, 2)))
        routes = roots.declare(call(14, 2, a(args, 2)), "Validate its routing page.")
        index = roots.declare(c(0), "Claim each routed leaf before overflow traversal.")
        leaves = roots.loop(op("less", v(index), v(routes)))
        leaf_id = leaves.declare(call(9, 14, a(args, 2), op("add", entry(v(index)), c(8))), "Read a leaf ID.")
        leaves.require(op("less", c(0), v(leaf_id)), state, "binary_format_exception")
        leaves.require(op("less", v(leaf_id), v(pages)), state, "binary_format_exception")
        leaves.require(eq(g.native_call(6, 12, a(args, 5), v(leaf_id)), c(0)), state, "binary_format_exception")
        leaves.edge(g.native_call(6, 13, a(args, 5), v(leaf_id), c(1)))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        total = s.declare(c(0), "Count all checked keys across all roots.")
        s.edge(g.assign(cursor, c(0)))
        roots = s.loop(op("less", v(cursor), v(root_count)))
        root_id = roots.declare(call(9, 14, a(args, 1), op("multiply", v(cursor), c(8))), "Load a root.")
        roots.edge(call(18, 4, a(args, 0), v(root_id), a(args, 2)))
        routes = roots.declare(call(14, 2, a(args, 2)), "Validate its routing page.")
        lower = roots.declare(c(0), "Track the exclusive lower bound.")
        index = roots.declare(c(0), "Visit each leaf.")
        leaves = roots.loop(op("less", v(index), v(routes)))
        upper = leaves.declare(call(9, 14, a(args, 2), entry(v(index))), "Read the inclusive upper bound.")
        leaf_id = leaves.declare(call(9, 14, a(args, 2), op("add", entry(v(index)), c(8))), "Read a leaf ID.")
        leaves.edge(call(18, 4, a(args, 0), v(leaf_id), a(args, 3)))
        leaves.edge(call(13, 1, a(args, 3)))
        key = leaves.declare(call(13, 7, a(args, 3), c(0)), "Find the first key.")
        records = leaves.loop(op("less", c(0), v(key)))
        records.require(op("less", v(lower), v(key)), state, "binary_format_exception")
        records.require(le(v(key), v(upper)), state, "binary_format_exception")
        length = records.declare(call(13, 3, a(args, 3), v(key)), "Measure the value envelope.")
        envelope = records.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), v(key), v(envelope), c(0)))
        kind = body.declare(call(23, 3, v(envelope)), "Validate the tagged value.")
        external, _ = body.branch(eq(v(kind), c(1)))
        external.edge(call(23, 10, v(envelope), a(args, 0), a(args, 4), a(args, 5)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        records.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        records.edge(g.assign(total, op("add", v(total), c(1))))
        records.edge(g.assign(key, call(13, 7, a(args, 3), v(key))))
        leaves.edge(g.assign(lower, v(upper)))
        leaves.edge(g.assign(index, op("add", v(index), c(1))))
        roots.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        cursor = s.declare(c(0), "Reject allocated pages not owned by any tree.")
        owned = s.loop(op("less", v(cursor), v(pages)))
        owned.require(eq(g.native_call(6, 12, a(args, 5), v(cursor)), c(1)), state, "binary_format_exception")
        owned.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        if outer is None:
            return v(total), s.position
        s.edge(g.native_call(6, 27, a(args, 0), c(2), v(identity)))
        s.edge(g.native_call(6, 27, a(args, 0), c(3), op("add", v(total), c(1))))
        s.edge(g.assign(result, v(total)))
        return v(result), outer.position

    verify_fn, verify_args = g.function(
        1, ("int64",) * 8, "int64", "Validate shared allocation across multiple staged trees.", verify)
    directory_verify_fn, directory_verify_args = g.function(
        5, ("int64",) * 8, "int64", "Validate shared trees while reserving directory page 1.",
        lambda block, args: verify(block, args, True))
    lookup_fn, lookup_args = g.function(
        None, ("int64",) * 8, "int64", "Verify a shared view once until it is written.",
        lambda block, args: verify(block, args, False, True))
    directory_lookup_fn, directory_lookup_args = g.function(
        None, ("int64",) * 8, "int64", "Verify a directory-backed view once until it is written.",
        lambda block, args: verify(block, args, True, True))

    def select_root(s, args, positions, state, directory=False):
        function, definitions = ((directory_lookup_fn, directory_lookup_args) if directory else
                                 (lookup_fn, lookup_args))
        s.edge(g.call(function, definitions, tuple(a(args, index) for index in positions)))
        count = s.declare(op("divide", g.native_call(6, 11, a(args, positions[1])), c(8)), "Count root IDs.")
        cursor = s.declare(c(0), "Locate the requested root.")
        found = s.declare(c(0), "Track membership in the checked root list.")
        scan = s.loop(op("less", v(cursor), v(count)))
        root = call(9, 14, a(args, positions[1]), op("multiply", v(cursor), c(8)))
        matching, _ = scan.branch(eq(root, a(args, 2)))
        matching.edge(g.assign(found, c(1)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.require(eq(v(found), c(1)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), a(args, 2), a(args, positions[2])))

    def reject_overflow(s, leaf, key, state):
        found = s.declare(call(13, 2, leaf, key), "Check the existing value.")
        present, _ = s.branch(le(c(0), v(found)))
        length = present.declare(call(13, 3, leaf, key), "Measure the existing envelope.")
        envelope = present.declare(g.native_call(6, 10, v(length)), "Allocate the existing envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, leaf, key, v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(0)), state, "bounds_exception")
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))

    def put(block, args, directory=False):
        s = Steps(block)
        state = s.declare(c(0), "Keep the source and scratch isolated.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 7, 8, 9, 10, 12, 13)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 13)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(le(c(0), a(args, 6)), state, "bounds_exception")
        s.require(le(a(args, 6), c(MAX_INLINE)), state, "bounds_exception")
        select_root(s, args, (0, 1, 7, 8, 9, 10, 11, 12), state, directory)
        child = s.declare(call(14, 3, a(args, 7), a(args, 3)), "Route to the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 8)))
        reject_overflow(s, a(args, 8), a(args, 3), state)
        envelope = s.declare(g.native_call(6, 10, op("add", c(VALUE_HEADER), a(args, 6))),
                             "Allocate the new inline envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(23, 1, a(args, 4), a(args, 5), a(args, 6), v(envelope)))
        body.edge(call(13, 6, a(args, 8), a(args, 3)))
        body.edge(call(13, 8, a(args, 8), a(args, 13)))
        body.edge(call(13, 5, a(args, 8), a(args, 3), v(envelope), c(0),
                       op("add", c(VALUE_HEADER), a(args, 6)), a(args, 13)))
        body.edge(call(18, 5, a(args, 0), v(child), a(args, 8)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(child), s.position

    g.function(2, ("int64",) * 14, "int64", "Stage an inline value in a shared tree.", put)

    def delete(block, args, directory=False):
        s = Steps(block)
        state = s.declare(c(0), "Reject deletion of overflow values.")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, directory)
        child = s.declare(call(14, 3, a(args, 4), a(args, 3)), "Route to the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        reject_overflow(s, a(args, 5), a(args, 3), state)
        removed = s.declare(call(13, 6, a(args, 5), a(args, 3)), "Delete the inline key if present.")
        result = s.declare(c(0), "Return zero when absent.")
        present, _ = s.branch(eq(v(removed), c(1)))
        present.edge(call(18, 5, a(args, 0), v(child), a(args, 5)))
        present.edge(g.assign(result, v(child)))
        return v(result), s.position

    g.function(3, ("int64",) * 10, "int64", "Stage an inline deletion in a shared tree.", delete)

    def commit(block, args, directory=False):
        s = Steps(block)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        state = s.declare(c(0), "Keep commit and validation buffers isolated.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 5, 6, 7, 8, 9, 10, 12)))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        function, definitions = ((directory_verify_fn, directory_verify_args) if directory else
                                 (verify_fn, verify_args))
        s.edge(g.call(function, definitions,
                      (a(args, 0), *(a(args, i) for i in (6, 7, 8, 9, 10, 11, 12)))))
        return call(18, 7, *(a(args, i) for i in (*range(6), *range(13, 17)))), s.position

    g.function(4, ("int64",) * 13 + ("text",) * 4, "int64",
               "Verify and journal a fixed-size shared tree write set.", commit)
    g.function(6, ("int64",) * 14, "int64", "Stage an inline value with directory page 1 reserved.",
               lambda block, args: put(block, args, True))
    g.function(7, ("int64",) * 10, "int64", "Stage an inline deletion with directory page 1 reserved.",
               lambda block, args: delete(block, args, True))
    g.function(8, ("int64",) * 13 + ("text",) * 4, "int64",
               "Journal a shared tree write set with directory page 1 reserved.",
               lambda block, args: commit(block, args, True))

    def exists(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the selected directory-backed root.")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        child = s.declare(call(14, 3, a(args, 4), a(args, 3)), "Route to the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        return le(c(0), call(13, 2, a(args, 5), a(args, 3))), s.position

    g.function(9, ("int64",) * 10, "int64", "Check whether a key exists in a shared tree.", exists)

    def get_value(block, args, copy):
        s = Steps(block)
        state = s.declare(c(0), "Check the selected root and destination.")
        if copy:
            cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
            for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 4, 5, 6, 7, 9))):
                s.require(eq(eq(a(args, 10), other), c(0)), state, "bounds_exception")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        child = s.declare(call(14, 3, a(args, 4), a(args, 3)), "Route to the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        length = s.declare(call(13, 3, a(args, 5), a(args, 3)), "Measure the stored envelope.")
        envelope = s.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        result = s.declare(c(0), "Return the decoded value length.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 5), a(args, 3), v(envelope), c(0)))
        body.edge(g.assign(result, call(23, 4, v(envelope))))
        if copy:
            kind = body.declare(call(23, 3, v(envelope)), "Choose inline or overflow reading.")
            inline, external = body.branch(eq(v(kind), c(0)))
            inline.edge(call(23, 6, v(envelope), c(0), a(args, 10), a(args, 11), v(result)))
            first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
            actual = external.declare(call(21, 5, a(args, 0), v(first), a(args, 6), a(args, 10), a(args, 11)),
                                      "Read the staged overflow chain.")
            external.require(eq(v(actual), v(result)), state, "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(10, ("int64",) * 10, "int64", "Measure a shared-tree value.",
               lambda block, args: get_value(block, args, False))
    g.function(11, ("int64",) * 12, "int64", "Read a shared-tree value.",
               lambda block, args: get_value(block, args, True))

    def bound(block, args, operation):
        s = Steps(block)
        state = s.declare(c(0), "Validate the selected root and bound.")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        s.require(le(c(0), a(args, 3)), state, "numeric_range_exception")
        count = s.declare(call(14, 2, a(args, 4)), "Count routes.")
        initial = c(0) if operation == 7 else op("subtract", v(count), c(1))
        cursor = s.declare(initial, "Scan ordered leaf ranges in the requested direction.")
        best = s.declare(c(0), "Return zero when no key qualifies.")
        if operation == 7:
            scan = s.loop(op("less", v(cursor), v(count)))
            upper = scan.declare(call(9, 14, a(args, 4), entry(v(cursor))), "Read the inclusive upper bound.")
            eligible, skip = scan.branch(op("less", a(args, 3), v(upper)))
            advance = lambda: op("add", v(cursor), c(1))
            stop = v(count)
        else:
            scan = s.loop(op("less", c(-1), v(cursor)))
            lower = scan.declare(c(0), "Find the exclusive lower bound.")
            previous, _ = scan.branch(op("less", c(0), v(cursor)))
            previous.edge(g.assign(lower, call(9, 14, a(args, 4), entry(op("subtract", v(cursor), c(1))))))
            eligible, skip = scan.branch(op("less", v(lower), a(args, 3)))
            advance = lambda: op("subtract", v(cursor), c(1))
            stop = c(-1)
        child = eligible.declare(call(9, 14, a(args, 4), op("add", entry(v(cursor)), c(8))), "Read a leaf ID.")
        eligible.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        candidate = eligible.declare(call(13, operation, a(args, 5), a(args, 3)), "Find a qualifying key.")
        present, absent = eligible.branch(op("less", c(0), v(candidate)))
        present.edge(g.assign(best, v(candidate)))
        present.edge(g.assign(cursor, stop))
        absent.edge(g.assign(cursor, advance()))
        skip.edge(g.assign(cursor, advance()))
        return v(best), s.position

    g.function(12, ("int64",) * 10, "int64", "Find the least greater shared-tree key.",
               lambda block, args: bound(block, args, 7))
    g.function(13, ("int64",) * 10, "int64", "Find the floor shared-tree key.",
               lambda block, args: bound(block, args, 9))

    def count_keys(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the selected directory-backed root.")
        select_root(s, args, (0, 1, 3, 4, 5, 6, 7, 8), state, True)
        routes = s.declare(call(14, 2, a(args, 3)), "Count the selected root's leaf routes.")
        cursor = s.declare(c(0), "Visit each leaf once.")
        total = s.declare(c(0), "Count the live records.")
        scan = s.loop(op("less", v(cursor), v(routes)))
        child = scan.declare(call(9, 14, a(args, 3), op("add", entry(v(cursor)), c(8))),
                             "Read the next leaf ID.")
        scan.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
        scan.edge(g.assign(total, op("add", v(total), call(13, 1, a(args, 4)))))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(total), s.position

    count_fn, count_args = g.function(
        14, ("int64",) * 9, "int64", "Count live records in a checked shared tree.", count_keys)

    def count_and_find(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate lookup buffers before validating the shared view.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for extra in (9, 10):
            for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 3, 4, 5, 6, 8))):
                s.require(eq(eq(a(args, extra), other), c(0)), state, "bounds_exception")
        s.require(eq(eq(a(args, 9), a(args, 10)), c(0)), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 9)), "Measure the sorted target buffer.")
        s.require(eq(op("remainder", v(size), c(8)), c(0)), state, "bounds_exception")
        targets = s.declare(op("divide", v(size), c(8)), "Count requested target IDs.")
        s.require(eq(g.native_call(6, 11, a(args, 10)), v(targets)), state, "bounds_exception")
        total = s.declare(g.call(count_fn, count_args, tuple(a(args, i) for i in range(9))),
                          "Validate once and count the tree records.")
        cursor = s.declare(c(0), "Visit sorted target IDs.")
        previous = s.declare(c(0), "Require positive, strictly increasing IDs.")
        loaded = s.declare(c(0), "Reuse the current leaf for neighboring targets.")
        scan = s.loop(op("less", v(cursor), v(targets)))
        key = scan.declare(call(9, 14, a(args, 9), op("multiply", v(cursor), c(8))),
                           "Read a requested key.")
        scan.require(op("less", v(previous), v(key)), state, "numeric_range_exception")
        child = scan.declare(call(14, 3, a(args, 3), v(key)), "Route to the target leaf.")
        different, _ = scan.branch(eq(eq(v(child), v(loaded)), c(0)))
        different.edge(call(18, 4, a(args, 0), v(child), a(args, 4)))
        different.edge(g.assign(loaded, v(child)))
        slot = scan.declare(call(13, 2, a(args, 4), v(key)), "Check the target key.")
        scan.edge(g.native_call(6, 13, a(args, 10), v(cursor), le(c(0), v(slot))))
        scan.edge(g.assign(previous, v(key)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(total), s.position

    g.function(15, ("int64",) * 11, "int64",
               "Count a checked shared tree and find sorted requested keys.", count_and_find)

    function = g.node(K.EXTERNAL_FUNCTION, "Write a positive integer into a byte buffer.")
    prototype, definitions = g.prototype(("int64",) * 3, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 9,
                      "external_id": 15, "source": 0, "bundle_version": None})
    imports[(9, 15)] = function, definitions

    def next_and_size(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the key output before validating the shared view.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 4, 5, 6, 7, 9))):
            s.require(eq(eq(a(args, 10), other), c(0)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 10)), c(8)), state, "bounds_exception")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        s.require(le(c(0), a(args, 3)), state, "numeric_range_exception")
        s.edge(call(9, 15, a(args, 10), c(0), c(0)))
        routes = s.declare(call(14, 2, a(args, 4)), "Count the selected root's leaf routes.")
        cursor = s.declare(c(0), "Visit eligible leaf ranges in ascending order.")
        result = s.declare(c(0), "Return the decoded value length.")
        scan = s.loop(op("less", v(cursor), v(routes)))
        upper = scan.declare(call(9, 14, a(args, 4), entry(v(cursor))), "Read the inclusive upper bound.")
        eligible, skip = scan.branch(op("less", a(args, 3), v(upper)))
        child = eligible.declare(call(9, 14, a(args, 4), op("add", entry(v(cursor)), c(8))),
                                 "Read the next eligible leaf ID.")
        eligible.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        key = eligible.declare(call(13, 7, a(args, 5), a(args, 3)), "Find the next key in this leaf.")
        present, absent = eligible.branch(op("less", c(0), v(key)))
        length = present.declare(call(13, 3, a(args, 5), v(key)), "Measure its encoded envelope.")
        envelope = present.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 5), v(key), v(envelope), c(0)))
        body.edge(g.assign(result, call(23, 4, v(envelope))))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        present.edge(call(9, 15, a(args, 10), c(0), v(key)))
        present.edge(g.assign(cursor, v(routes)))
        absent.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        skip.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(result), s.position

    g.function(16, ("int64",) * 11, "int64",
               "Find the next checked shared-tree key and measure its value.", next_and_size)

    def scan_sizes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the output before validating the shared view.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 4, 5, 6, 7, 9))):
            s.require(eq(eq(a(args, 10), other), c(0)), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the output buffer.")
        s.require(op("less", c(0), v(size)), state, "bounds_exception")
        s.require(eq(op("remainder", v(size), c(16)), c(0)), state, "bounds_exception")
        capacity = s.declare(op("divide", v(size), c(16)), "Count available key-length entries.")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        s.require(le(c(0), a(args, 3)), state, "numeric_range_exception")
        routes = s.declare(call(14, 2, a(args, 4)), "Count ordered leaf routes.")
        cursor = s.declare(c(0), "Visit eligible leaf ranges.")
        last = s.declare(a(args, 3), "Continue strictly after this key.")
        count = s.declare(c(0), "Count emitted entries.")
        scan = s.loop(op("multiply", op("less", v(cursor), v(routes)), op("less", v(count), v(capacity))))
        upper = scan.declare(call(9, 14, a(args, 4), entry(v(cursor))), "Read the inclusive upper bound.")
        eligible, _ = scan.branch(op("less", v(last), v(upper)))
        child = eligible.declare(call(9, 14, a(args, 4), op("add", entry(v(cursor)), c(8))),
                                 "Read the next eligible leaf ID.")
        eligible.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        done = eligible.declare(c(0), "Stop after the leaf is exhausted.")
        records = eligible.loop(op("multiply", op("less", v(count), v(capacity)), eq(v(done), c(0))))
        key = records.declare(call(13, 7, a(args, 5), v(last)), "Find the next key in this leaf.")
        present, absent = records.branch(op("less", c(0), v(key)))
        length = present.declare(call(13, 3, a(args, 5), v(key)), "Measure the encoded envelope.")
        envelope = present.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        decoded = present.declare(c(0), "Measure the decoded value.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 5), v(key), v(envelope), c(0)))
        body.edge(g.assign(decoded, call(23, 4, v(envelope))))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        present.edge(call(9, 15, a(args, 10), op("multiply", v(count), c(16)), v(key)))
        present.edge(call(9, 15, a(args, 10), op("add", op("multiply", v(count), c(16)), c(8)), v(decoded)))
        present.edge(g.assign(last, v(key)))
        present.edge(g.assign(count, op("add", v(count), c(1))))
        absent.edge(g.assign(done, c(1)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(count), s.position

    g.function(17, ("int64",) * 11, "int64",
               "Scan checked shared-tree keys and value lengths in bounded batches.", scan_sizes)

    def scan_records(block, args, reverse=False):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the output before validating the shared view.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        for other in (a(args, 0), v(cache), *(a(args, i) for i in (1, 4, 5, 6, 7, 9))):
            s.require(eq(eq(a(args, 10), other), c(0)), state, "bounds_exception")
        capacity = s.declare(g.native_call(6, 11, a(args, 10)), "Measure the output buffer.")
        s.require(le(c(32), v(capacity)), state, "bounds_exception")
        s.require(le(c(0), a(args, 11)), state, "numeric_range_exception")
        select_root(s, args, (0, 1, 4, 5, 6, 7, 8, 9), state, True)
        s.require(le(c(0), a(args, 3)), state, "numeric_range_exception")
        routes = s.declare(call(14, 2, a(args, 4)), "Count ordered leaf routes.")
        cursor = s.declare(op("subtract", v(routes), c(1)) if reverse else c(0),
                           "Visit eligible leaf ranges.")
        last = s.declare(a(args, 3), "Continue strictly after this key.")
        count = s.declare(c(0), "Count emitted records.")
        used = s.declare(c(8), "Reserve the record-count header.")
        done = s.declare(c(0), "Stop when the output needs a new batch.")
        if reverse:
            scan = s.loop(op("multiply", op("less", c(-1), v(cursor)), eq(v(done), c(0))))
            lower = scan.declare(c(0), "Find the exclusive lower bound.")
            has_previous, _ = scan.branch(op("less", c(0), v(cursor)))
            has_previous.edge(g.assign(lower, call(9, 14, a(args, 4),
                                                    entry(op("subtract", v(cursor), c(1))))))
            seek = scan.declare(c(2**63 - 1), "Find the inclusive search bound.")
            bounded, _ = scan.branch(op("less", c(0), v(last)))
            bounded.edge(g.assign(seek, op("subtract", v(last), c(1))))
            eligible, _ = scan.branch(op("less", v(lower), v(seek)))
        else:
            scan = s.loop(op("multiply", op("less", v(cursor), v(routes)), eq(v(done), c(0))))
            upper = scan.declare(call(9, 14, a(args, 4), entry(v(cursor))), "Read the inclusive upper bound.")
            eligible, _ = scan.branch(op("less", v(last), v(upper)))
        child = eligible.declare(call(9, 14, a(args, 4), op("add", entry(v(cursor)), c(8))),
                                 "Read the next eligible leaf ID.")
        eligible.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        leaf_done = eligible.declare(c(0), "Stop after the leaf is exhausted.")
        records = eligible.loop(op("multiply", eq(v(done), c(0)), eq(v(leaf_done), c(0))))
        space, full = records.branch(le(c(24), op("subtract", v(capacity), v(used))))
        full.edge(g.assign(done, c(1)))
        if reverse:
            seek = space.declare(c(2**63 - 1), "Find the inclusive search bound.")
            bounded, _ = space.branch(op("less", c(0), v(last)))
            bounded.edge(g.assign(seek, op("subtract", v(last), c(1))))
            key = space.declare(call(13, 9, a(args, 5), v(seek)), "Find the preceding key in this leaf.")
        else:
            key = space.declare(call(13, 7, a(args, 5), v(last)), "Find the next key in this leaf.")
        present, absent = space.branch(op("less", c(0), v(key)))
        absent.edge(g.assign(leaf_done, c(1)))
        length = present.declare(call(13, 3, a(args, 5), v(key)), "Measure the encoded envelope.")
        envelope = present.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 5), v(key), v(envelope), c(0)))
        decoded = body.declare(call(23, 4, v(envelope)), "Measure the decoded value.")
        permitted = body.declare(le(v(decoded), a(args, 11)), "Check the caller's record-size limit.")
        fits = body.declare(le(v(decoded), op("subtract", op("subtract", v(capacity), v(used)), c(24))),
                            "Check remaining output capacity.")
        defer, emit = body.branch(op("multiply", op("multiply", v(permitted), eq(v(fits), c(0))),
                                    op("less", c(0), v(count))))
        defer.edge(g.assign(done, c(1)))
        copied = emit.declare(c(0), "Record the number of bytes copied into the output.")
        copy, fallback = emit.branch(op("multiply", v(permitted), v(fits)))
        kind = copy.declare(call(23, 3, v(envelope)), "Choose inline or overflow reading.")
        inline, external = copy.branch(eq(v(kind), c(0)))
        inline.edge(call(23, 6, v(envelope), c(0), a(args, 10), op("add", v(used), c(24)), v(decoded)))
        first = external.declare(call(23, 5, v(envelope)), "Read the first overflow page.")
        actual = external.declare(call(21, 5, a(args, 0), v(first), a(args, 6),
                                       a(args, 10), op("add", v(used), c(24))),
                                  "Read the staged overflow chain.")
        external.require(eq(v(actual), v(decoded)), state, "binary_format_exception")
        copy.edge(g.assign(copied, v(decoded)))
        fallback.edge(g.assign(done, c(1)))
        emit.edge(call(9, 15, a(args, 10), v(used), v(key)))
        emit.edge(call(9, 15, a(args, 10), op("add", v(used), c(8)), v(decoded)))
        emit.edge(call(9, 15, a(args, 10), op("add", v(used), c(16)), v(copied)))
        emit.edge(g.assign(used, op("add", op("add", v(used), c(24)), v(copied))))
        emit.edge(g.assign(last, v(key)))
        emit.edge(g.assign(count, op("add", v(count), c(1))))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        scan.edge(g.assign(cursor, op("subtract" if reverse else "add", v(cursor), c(1))))
        s.edge(call(9, 15, a(args, 10), c(0), v(count)))
        return v(used), s.position

    g.function(18, ("int64",) * 12, "int64",
               "Scan checked shared-tree records into a bounded batch.", scan_records)
    g.function(19, ("int64",) * 12, "int64",
               "Scan checked shared-tree records in descending key order.",
               lambda block, args: scan_records(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 43
    return document


if __name__ == "__main__":
    print_document(build())
