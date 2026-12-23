"""Generate checked catalog puts with shared inline leaf splitting."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_node_store import MAX_INLINE
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_signed_edges import MIN_ID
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
        (18, ((9, 1),)), (27, ((7, 1), (8, 1), (13, 1))), (32, ((2, 1), (4, 1), (8, 1))),
        (36, ((2, 1),)), (39, ((2, 1), (6, 1))), (46, ((3, 10), (4, 10))), (48, ((3, 9), (4, 9))),
        (50, ((2, 20), (4, 12))), (54, ((1, 18), (2, 10), (3, 18), (5, 10))),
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

    def isolate(s, args, state, first_work):
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, first_work - 1)),
                   *(a(args, i) for i in range(first_work, first_work + 12)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        for index in (1, first_work, first_work + 1, first_work + 2, first_work + 4, first_work + 5,
                      first_work + 6, first_work + 8, first_work + 9):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, first_work + 10)), c(16)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, first_work + 11)), c(2 * PAGE_SIZE)), state, "bounds_exception")

    def replace_inline(s, result, values):
        size = s.declare(g.native_call(6, 11, values[0]), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, values[0], c(0), v(backup), c(0), v(size)))
        body.edge(call(54, 2, v(backup), *values[1:5], *values[8:12], values[16]))
        body.edge(g.assign(result, call(50, 2, v(backup), *values[1:])))
        success, _ = body.branch(eq(eq(v(result), c(-1)), c(0)))
        success.edge(g.native_call(6, 15, v(backup), c(0), values[0], c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the table, key and record before staging.")
        isolate(s, args, state, 6)
        s.require(op("less", c(0), a(args, 3)), state, "numeric_range_exception")
        extended, _ = s.branch(eq(op("less", a(args, 3), c(8)), c(0)))
        extended.require(eq(a(args, 3), c(10)), state, "numeric_range_exception")
        s.require(op("less", c(0), a(args, 4)), state, "numeric_range_exception")
        metadata, _ = s.branch(eq(a(args, 3), c(1)))
        metadata.require(eq(a(args, 4), c(1)), state, "numeric_range_exception")
        for table, library, operation in ((1, 36, 2), (2, 27, 13), (3, 27, 7),
                                          (4, 32, 2), (5, 32, 4), (6, 39, 2), (7, 39, 6),
                                          (10, 32, 8)):
            matched, _ = s.branch(eq(a(args, 3), c(table)))
            matched.edge(call(library, operation, a(args, 5)))
            if table == 3:
                matched.require(eq(call(27, 8, a(args, 5)), a(args, 4)), state, "binary_format_exception")
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure the checked record.")
        is_large, is_inline = s.branch(op("less", c(MAX_INLINE), v(length)))
        is_large.require(eq(g.native_call(6, 11, a(args, 13)), c(VALUE_HEADER)), state, "bounds_exception")
        is_inline.require(eq(g.native_call(6, 11, a(args, 13)), op("add", c(VALUE_HEADER), v(length))),
                          state, "bounds_exception")
        existing = s.declare(call(54, 5, *(a(args, i) for i in (0, 1, 2, 3, 4, 6, 7, 8, 9, 14))),
                             "Check whether the existing value uses overflow pages.")
        result = s.declare(c(0), "Return the inline or overflow allocation result.")
        large, inline = s.branch(op("less", c(MAX_INLINE), v(length)))
        replace_large, insert_large = large.branch(eq(v(existing), c(1)))
        replace_large.edge(g.assign(result, call(54, 3, *(a(args, i) for i in range(6)), c(0), v(length),
                                                 *(a(args, i) for i in (6, 7, 8, 9, 12, 13, 14, 15, 16, 17)))))
        size = insert_large.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = insert_large.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        placeholder = body.declare(call(50, 2, v(backup), *(a(args, i) for i in range(1, 6)), c(0), c(0),
                                        *(a(args, i) for i in range(6, 18))),
                                   "Reserve an overflow reference, splitting the leaf if necessary.")
        reserved, _ = body.branch(eq(eq(v(placeholder), c(-1)), c(0)))
        reserved.edge(g.assign(result, call(54, 1, v(backup), *(a(args, i) for i in range(1, 6)), c(0),
                                             v(length), *(a(args, i) for i in (6, 7, 8, 9, 12, 13, 14, 15, 16, 17)))))
        success, _ = reserved.branch(op("less", c(0), v(result)))
        success.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        insert_large.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (body.block, cleanup.block)))
        full, _ = large.branch(eq(v(result), c(0)))
        full.edge(g.assign(result, c(-1)))
        replace_branch, insert_inline = inline.branch(eq(v(existing), c(1)))
        inline_values = (*(a(args, i) for i in range(6)), c(0), v(length),
                         *(a(args, i) for i in range(6, 18)))
        replace_inline(replace_branch, result, inline_values)
        insert_inline.edge(g.assign(result, call(50, 2, *(a(args, i) for i in range(6)), c(0), v(length),
                                                 *(a(args, i) for i in range(6, 18)))))
        return v(result), s.position

    g.function(1, ("int64",) * 18, "int64", "Stage a checked code-table put with automatic splitting.", put)

    def resolve_edge(s, edge_id):
        table = s.declare(c(3), "Use table 3 for positive edges.")
        key = s.declare(edge_id, "Use the positive ID directly.")
        minimum, nonminimum = s.branch(eq(edge_id, c(MIN_ID)))
        minimum.edge(g.assign(table, c(9)))
        minimum.edge(g.assign(key, c(1)))
        zero, nonzero = nonminimum.branch(eq(edge_id, c(0)))
        zero.edge(g.assign(table, c(9)))
        zero.edge(g.assign(key, c(2)))
        negative, _ = nonzero.branch(op("less", edge_id, c(0)))
        negative.edge(g.assign(table, c(8)))
        negative.edge(g.assign(key, op("subtract", c(0), edge_id)))
        return v(table), v(key)

    def put_edge(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the edge and map its signed ID.")
        isolate(s, args, state, 5)
        s.edge(call(27, 7, a(args, 4)))
        s.require(eq(call(27, 8, a(args, 4)), a(args, 3)), state, "binary_format_exception")
        table, key = resolve_edge(s, a(args, 3))
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure the checked record.")
        s.require(eq(g.native_call(6, 11, a(args, 12)), op("add", c(VALUE_HEADER), v(length))),
                  state, "bounds_exception")
        existing = s.declare(call(54, 5, *(a(args, i) for i in range(3)), table, key,
                                  *(a(args, i) for i in (5, 6, 7, 8, 13))),
                             "Check whether the existing value uses overflow pages.")
        result = s.declare(c(0), "Return the inline insertion result.")
        replace_branch, insert_inline = s.branch(eq(v(existing), c(1)))
        inline_values = (*(a(args, i) for i in range(3)), table, key, a(args, 4), c(0), v(length),
                         *(a(args, i) for i in range(5, 17)))
        replace_inline(replace_branch, result, inline_values)
        insert_inline.edge(g.assign(result, call(50, 2, *(a(args, i) for i in range(3)), table, key,
                                                 a(args, 4), c(0), v(length),
                                                 *(a(args, i) for i in range(5, 17)))))
        return v(result), s.position

    g.function(2, ("int64",) * 17, "int64", "Stage any signed-ID edge with automatic splitting.", put_edge)

    def delete(block, args, signed):
        s = Steps(block)
        if signed:
            table, key = resolve_edge(s, a(args, 3))
            exists = s.declare(call(48, 3, *(a(args, i) for i in range(9))), "Check the signed edge.")
            query = (*(a(args, i) for i in range(3)), table, key, *(a(args, i) for i in range(4, 9)))
        else:
            exists = s.declare(call(46, 3, *(a(args, i) for i in range(10))), "Check the code-table key.")
            query = tuple(a(args, i) for i in range(10))
        result = s.declare(c(0), "Return whether a record was deleted.")
        present, _ = s.branch(eq(v(exists), c(1)))
        overflow = present.declare(call(54, 5, *query), "Check whether overflow pages must be reclaimed.")
        external, inline = present.branch(eq(v(overflow), c(1)))
        external.edge(call(54, 2, *query))
        inline.edge(call(48 if signed else 46, 4, *(a(args, i) for i in range(9 if signed else 10))))
        present.edge(g.assign(result, c(1)))
        return v(result), s.position

    delete_table_fn, delete_table_args = g.function(
        3, ("int64",) * 10, "int64", "Delete a checked code-table key and reclaim overflow pages.",
        lambda block, args: delete(block, args, False))
    delete_edge_fn, delete_edge_args = g.function(
        4, ("int64",) * 9, "int64", "Delete a signed edge and reclaim overflow pages.",
        lambda block, args: delete(block, args, True))

    def delete_merge(block, args, signed):
        s = Steps(block)
        state = s.declare(c(0), "Isolate deletion and merge buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        first = 4 if signed else 5
        handles = (a(args, 0), v(cache), *(a(args, i) for i in (1, 2, *range(first, first + 7))))
        for index, first_handle in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first_handle, second), c(0)), state, "bounds_exception")
        for index in (1, first, first + 1, first + 2, first + 3, first + 5, first + 6):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        if signed:
            table, key = resolve_edge(s, a(args, 3))
        else:
            table, key = a(args, 3), a(args, 4)
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero for an absent key.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        delete_fn, delete_args = ((delete_edge_fn, delete_edge_args) if signed
                                  else (delete_table_fn, delete_table_args))
        deleted = body.declare(g.call(delete_fn, delete_args,
                                      (v(backup), *(a(args, i) for i in range(1, first + 2)),
                                       a(args, first + 3), a(args, first + 4), a(args, first + 6))),
                               "Delete and reclaim overflow pages privately.")
        present, _ = body.branch(eq(v(deleted), c(1)))
        present.edge(g.assign(result, c(1)))
        merged = present.declare(call(50, 4, v(backup), a(args, 1), a(args, 2), table, key,
                                      *(a(args, i) for i in range(first, first + 7))),
                                 "Merge a fitting adjacent leaf.")
        did_merge, _ = present.branch(op("less", c(0), v(merged)))
        did_merge.edge(g.assign(result, c(2)))
        present.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(5, ("int64",) * 12, "int64", "Delete a code-table key and merge a fitting neighbor atomically.",
               lambda block, args: delete_merge(block, args, False))
    g.function(6, ("int64",) * 11, "int64", "Delete a signed edge and merge a fitting neighbor atomically.",
               lambda block, args: delete_merge(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 51
    return document


if __name__ == "__main__":
    print_document(build())
