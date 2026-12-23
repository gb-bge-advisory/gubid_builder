"""Generate shared-tree overflow insertion using free bitmap pages."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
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
        (13, ((2, 2), (3, 2), (4, 4), (5, 6), (6, 2), (8, 2))), (14, ((3, 2),)),
        (18, ((4, 3), (5, 3), (6, 2), (9, 1))), (20, ((1, 5), (3, 1))),
        (23, ((2, 3), (3, 1), (5, 1))), (26, ((1, 7), (2, 4))),
        (43, ((5, 8),)), (44, ((4, 2), (8, 1))), (45, ((1, 8), (2, 14))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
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

    def call(library, operation, *values):
        function, definitions = imports[(library, operation)]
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

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the source and all work buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, 5, *range(8, 18))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index, size in ((1, PAGE_SIZE), (8, PAGE_SIZE), (9, PAGE_SIZE), (10, PAGE_SIZE),
                            (12, PAGE_SIZE), (13, VALUE_HEADER), (14, PAGE_SIZE),
                            (15, PAGE_SIZE), (16, 16), (17, 2 * PAGE_SIZE)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 7)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 5)), "Validate the full source range.")
        s.require(le(c(0), a(args, 6)), state, "bounds_exception")
        s.require(le(a(args, 6), v(source_size)), state, "bounds_exception")
        s.require(le(a(args, 7), op("subtract", v(source_size), a(args, 6))), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(8, 12)),
                    a(args, 14)))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        bitmap = s.declare(call(44, 8, a(args, 1)), "Read the shared bitmap ID.")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 8)))
        child = s.declare(call(14, 3, a(args, 8), a(args, 4)), "Find the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        found = s.declare(call(13, 2, a(args, 9), a(args, 4)), "Find an existing value.")
        present, _ = s.branch(le(c(0), v(found)))
        length = present.declare(call(13, 3, a(args, 9), a(args, 4)), "Measure the old envelope.")
        old = present.declare(g.native_call(6, 10, v(length)), "Allocate the old envelope.")
        old_body, old_cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        old_body.edge(call(13, 4, a(args, 9), a(args, 4), v(old), c(0)))
        old_body.require(eq(call(23, 3, v(old)), c(0)), state, "bounds_exception")
        old_cleanup.edge(g.native_call(6, 17, v(old)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (old_body.block, old_cleanup.block)))
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when free pages run out.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        remaining = body.declare(a(args, 7), "Build the overflow chain from the end of the source.")
        searching = body.declare(c(1), "Stop once complete or no free page remains.")
        scan = body.loop(eq(v(searching), c(1)))
        chunk = scan.declare(v(remaining), "Limit each fragment to one page.")
        large, _ = scan.branch(op("less", c(CAPACITY), v(chunk)))
        large.edge(g.assign(chunk, c(CAPACITY)))
        start = scan.declare(op("subtract", v(remaining), v(chunk)), "Find the suffix fragment.")
        scan.edge(call(20, 1, a(args, 10), v(result), a(args, 5),
                       op("add", a(args, 6), v(start)), v(chunk)))
        page = scan.declare(call(26, 1, v(backup), v(bitmap), a(args, 10),
                                 *(a(args, i) for i in range(14, 18))), "Claim a free page.")
        allocated, missing = scan.branch(op("less", c(0), v(page)))
        allocated.edge(g.assign(result, v(page)))
        allocated.edge(g.assign(remaining, v(start)))
        complete, _ = allocated.branch(eq(v(remaining), c(0)))
        complete.edge(g.assign(searching, c(0)))
        missing.edge(g.assign(result, c(0)))
        missing.edge(g.assign(searching, c(0)))
        allocated, _ = body.branch(op("less", c(0), v(result)))
        allocated.edge(call(18, 4, v(backup), v(child), a(args, 9)))
        allocated.edge(call(23, 2, a(args, 7), v(result), a(args, 13)))
        allocated.edge(call(13, 6, a(args, 9), a(args, 4)))
        allocated.edge(call(13, 8, a(args, 9), a(args, 12)))
        allocated.edge(call(13, 5, a(args, 9), a(args, 4), a(args, 13), c(0), c(VALUE_HEADER), a(args, 12)))
        allocated.edge(call(18, 5, v(backup), v(child), a(args, 9)))
        allocated.edge(call(43, 5, v(backup), a(args, 2), *(a(args, i) for i in range(8, 12)),
                            v(bitmap), a(args, 14)))
        allocated.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    put_fn, put_args = g.function(
        1, ("int64",) * 18, "int64", "Stage a shared-tree overflow value using free pages.", put)

    def delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate shared-tree deletion buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, *range(5, 10))))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (1, 5, 6, 7, 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 9)),
                    a(args, 9)))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        bitmap = s.declare(call(44, 8, a(args, 1)), "Read the shared bitmap ID.")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), a(args, 4)), "Find the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        envelope = s.declare(g.native_call(6, 10, c(VALUE_HEADER)), "Allocate the existing envelope.")
        result = s.declare(c(0), "Count reclaimed pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 6), a(args, 4), v(envelope), c(0)))
        body.require(eq(call(23, 3, v(envelope)), c(1)), state, "bounds_exception")
        first = body.declare(call(23, 5, v(envelope)), "Read the overflow chain.")
        body.edge(call(13, 6, a(args, 6), a(args, 4)))
        size = body.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = body.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        apply, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        apply.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        cursor = apply.declare(v(first), "Release every overflow fragment.")
        chain = apply.loop(op("less", c(0), v(cursor)))
        chain.edge(call(18, 4, v(backup), v(cursor), a(args, 7)))
        following = chain.declare(call(20, 3, a(args, 7)), "Read the next fragment before releasing.")
        chain.edge(call(18, 6, v(backup), v(cursor)))
        chain.edge(call(26, 2, v(backup), v(bitmap), v(cursor), a(args, 9)))
        chain.edge(g.assign(result, op("add", v(result), c(1))))
        chain.edge(g.assign(cursor, v(following)))
        apply.edge(call(18, 5, v(backup), v(child), a(args, 6)))
        apply.edge(call(43, 5, v(backup), a(args, 2), *(a(args, i) for i in range(5, 9)),
                        v(bitmap), a(args, 9)))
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

    delete_fn, delete_args = g.function(
        2, ("int64",) * 10, "int64", "Delete a shared overflow value and reclaim its pages.", delete)

    def replace(block, args, inline):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the source and replacement buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        positions = (1, 2, 5, *range(8, 14)) if inline else (1, 2, 5, *range(8, 18))
        handles = (a(args, 0), v(cache), *(a(args, i) for i in positions))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        source_size = s.declare(g.native_call(6, 11, a(args, 5)), "Validate the complete source slice.")
        s.require(le(c(0), a(args, 6)), state, "bounds_exception")
        s.require(le(a(args, 6), v(source_size)), state, "bounds_exception")
        s.require(le(c(0), a(args, 7)), state, "bounds_exception")
        s.require(le(a(args, 7), op("subtract", v(source_size), a(args, 6))), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when replacement has too few free pages.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        bitmap_work = a(args, 13 if inline else 14)
        reclaimed = body.declare(g.call(delete_fn, delete_args,
                                        (v(backup), *(a(args, i) for i in (1, 2, 3, 4, 8, 9, 10, 11)),
                                         bitmap_work)), "Reclaim the old chain privately.")
        if inline:
            body.edge(call(45, 2, v(backup), *(a(args, i) for i in range(1, 12)), bitmap_work, a(args, 12)))
            body.edge(g.assign(result, v(reclaimed)))
            body.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        else:
            body.edge(g.assign(result, g.call(put_fn, put_args,
                                              (v(backup), *(a(args, i) for i in range(1, 18))))))
            success, _ = body.branch(op("less", c(0), v(result)))
            success.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(3, ("int64",) * 18, "int64", "Atomically replace a shared overflow value.",
               lambda block, args: replace(block, args, False))
    g.function(4, ("int64",) * 14, "int64", "Replace a shared overflow value inline and reclaim pages.",
               lambda block, args: replace(block, args, True))

    def is_overflow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Locate the checked value envelope.")
        s.edge(call(45, 1, a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10))))
        root_id = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the selected table root.")
        s.require(op("less", c(0), v(root_id)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), v(root_id), a(args, 5)))
        child = s.declare(call(14, 3, a(args, 5), a(args, 4)), "Find the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 6)))
        found = s.declare(call(13, 2, a(args, 6), a(args, 4)), "Find the key.")
        result = s.declare(c(0), "Return zero when absent or inline.")
        present, _ = s.branch(le(c(0), v(found)))
        length = present.declare(call(13, 3, a(args, 6), a(args, 4)), "Measure the envelope.")
        envelope = present.declare(g.native_call(6, 10, v(length)), "Allocate the envelope.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 6), a(args, 4), v(envelope), c(0)))
        body.edge(g.assign(result, call(23, 3, v(envelope))))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        present.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        return v(result), s.position

    g.function(5, ("int64",) * 10, "int64", "Check whether a shared value uses overflow pages.", is_overflow)
    document = g.document()
    document["metadata"][0]["library_id"] = 54
    return document


if __name__ == "__main__":
    print_document(build())
