"""Generate experimental journaled fixed-root single-tree operations."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.EXCEPTION_TYPE, node_id=BUILTINS["other_io_exception"])
    copy = g.node(K.EXTERNAL_FUNCTION, "Copy staged pages into a journal replacement buffer.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(copy, prototype, 1, 0)
    g.imports.append({"local_node_id": copy, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = copy, definitions
    imports = {}
    for library, operations in (
        (9, ((10, ("int64",) * 3), (15, ("int64",) * 3))),
        (10, ((11, ("int64",) * 7 + ("text",) * 4), (18, ("int64",) * 8 + ("text",) * 4),
              (19, ("int64",) * 8 + ("text",) * 4))),
        (11, ((4, ("int64",) * 2), (6, ("int64",)), (7, ("int64",)), (8, ("int64",)),
              (9, ("int64",)))),
        (16, ((1, ("int64",) * 10), (2, ("int64",) * 6), (5, ("int64",) * 14),
              (6, ("int64",) * 9), (7, ("int64",) * 3), (8, ("int64",) * 6),
              (9, ("int64",) * 3), (10, ("int64",) * 6))),
    ):
        for operation, parameters in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(parameters, "int64")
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

    def eq(left, right):
        return g.binary("equal", left, right)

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
            valid, invalid = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(invalid, g.assign(state, g.fail(exception)), 1, 0)
            self.edge(g.branch(condition, valid, invalid))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def check(s, args, page_buffers, index_buffer, source=None, index_size=8, extra=()):
        state = s.declare(c(0), "Check the cache binding and isolated work buffers.")
        s.require(eq(call(11, 8, a(args, 0)), a(args, 1)), state, "other_io_exception")
        s.require(eq(call(11, 9, a(args, 0)), a(args, 3)), state, "binary_format_exception")
        s.require(eq(eq(a(args, 1), a(args, 2)), c(0)), state, "other_io_exception")
        buffers = (0, *page_buffers, index_buffer, *(item[0] for item in extra))
        if source is not None:
            buffers += (source,)
        for index in page_buffers:
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, index_buffer)), c(index_size)), state, "bounds_exception")
        for index, length in extra:
            s.require(eq(g.native_call(6, 11, a(args, index)), c(length)), state, "bounds_exception")
        if source is not None:
            s.edge(g.native_call(6, 11, a(args, source)))
        for position, first in enumerate(buffers):
            for second in buffers[position + 1:]:
                s.require(eq(eq(a(args, first), a(args, second)), c(0)), state, "bounds_exception")
        for index in (3, 4):
            s.require(g.binary("less", c(0), a(args, index)), state, "numeric_range_exception")
        return state

    def commit(s, args, child, page, staged, indexes, path_start):
        s.edge(call(9, 15, a(args, indexes), c(0), v(child)))
        s.edge(call(11, 7, a(args, 0)))
        s.edge(call(10, 11, *(a(args, index) for index in
                              (1, 2, page, 3, 4, indexes, staged,
                               path_start, path_start + 1, path_start + 2, path_start + 3))))
        s.edge(call(11, 4, a(args, 0), a(args, page)))

    def put(block, args):
        s = Steps(block)
        check(s, args, (9, 10, 11, 12, 13), 14, source=6)
        s.edge(call(16, 9, a(args, 0), a(args, 10), a(args, 11)))
        child = s.declare(call(16, 1, a(args, 0), c(1), *(a(args, index) for index in
                                                        (5, 6, 7, 8, 10, 11, 12, 13))),
                          "Stage the new leaf without changing the database.")
        commit(s, args, child, 9, 12, 14, 15)
        return v(child), s.position

    put_fn, put_args = g.function(1, ("int64",) * 15 + ("text",) * 4, "int64",
                                   "Journal one staged fixed-root tree insert or replacement.", put)

    def delete(block, args):
        s = Steps(block)
        check(s, args, (6, 7, 8, 9), 10)
        s.edge(call(16, 9, a(args, 0), a(args, 7), a(args, 8)))
        child = s.declare(call(16, 2, a(args, 0), c(1), a(args, 5),
                               a(args, 7), a(args, 8), a(args, 9)),
                          "Stage deletion, or report a missing key.")
        found, _ = s.branch(g.binary("less", c(0), v(child)))
        commit(found, args, child, 6, 9, 10, 11)
        return v(child), s.position

    g.function(2, ("int64",) * 11 + ("text",) * 4, "int64",
               "Journal one staged fixed-root tree deletion if the key exists.", delete)

    def prepare_resize(s, args, page, root, leaf, indexes, replacements, pages, child, right=None):
        s.edge(call(9, 10, a(args, page), a(args, 3), pages()))
        for offset, page_index in ((0, c(0)), (8, c(1)), (16, v(child))):
            s.edge(call(9, 15, a(args, indexes), c(offset), page_index))
        if right is not None:
            s.edge(call(9, 15, a(args, indexes), c(24), right()))
        for offset, buffer in enumerate((page, root, leaf)):
            s.edge(g.native_call(6, 15, a(args, buffer), c(0), a(args, replacements),
                                 c(offset * PAGE_SIZE), c(PAGE_SIZE)))

    def split_put(block, args):
        s = Steps(block)
        check(s, args, (9, 10, 11, 12, 13, 14, 15), 16, source=6,
              index_size=24, extra=((17, 4 * PAGE_SIZE),))
        s.edge(call(16, 9, a(args, 0), a(args, 10), a(args, 11)))
        pages = s.declare(call(11, 6, a(args, 0)), "Use the next page as the new right leaf.")
        pivot = s.declare(call(16, 8, a(args, 0), c(1), a(args, 5), a(args, 8),
                               a(args, 10), a(args, 11)), "Choose a fitting split pivot.")
        child = s.declare(call(16, 5, a(args, 0), c(1), *(a(args, index) for index in (5, 6, 7, 8)),
                               v(pivot), v(pages), *(a(args, index) for index in (10, 11, 12, 13, 14, 15))),
                          "Stage both leaves and the updated root.")
        new_pages = lambda: g.binary("add", v(pages), c(1))
        prepare_resize(s, args, 9, 14, 12, 16, 17, new_pages, child)
        s.edge(g.native_call(6, 15, a(args, 13), c(0), a(args, 17), c(3 * PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(11, 7, a(args, 0)))
        s.edge(call(10, 18, *(a(args, index) for index in (1, 2, 9, 3, 4, 16, 17)), new_pages(),
                    *(a(args, index) for index in (18, 19, 20, 21))))
        s.edge(call(11, 4, a(args, 0), a(args, 9)))
        return v(child), s.position

    split_fn, split_args = g.function(3, ("int64",) * 18 + ("text",) * 4, "int64",
                                       "Journal a size-planned split and insert or replacement.", split_put)

    def merge_delete(block, args):
        s = Steps(block)
        check(s, args, (7, 8, 9, 10, 11, 12), 13,
              index_size=32, extra=((14, 3 * PAGE_SIZE),))
        s.edge(call(16, 9, a(args, 0), a(args, 8), a(args, 9)))
        pages = s.declare(call(11, 6, a(args, 0)), "Check the current page count.")
        child = s.declare(call(16, 6, a(args, 0), c(1), a(args, 5), *(a(args, index) for index in
                                                                       (8, 9, 10, 11, 12)), a(args, 6)),
                          "Stage deletion and removal of the final leaf.")
        new_pages = lambda: g.binary("subtract", v(pages), c(1))
        prepare_resize(s, args, 7, 11, 12, 13, 14, new_pages, child, right=new_pages)
        s.edge(call(11, 7, a(args, 0)))
        s.edge(call(10, 19, *(a(args, index) for index in (1, 2, 7, 3, 4, 13, 14)), new_pages(),
                    *(a(args, index) for index in (15, 16, 17, 18))))
        s.edge(call(11, 4, a(args, 0), a(args, 7)))
        return v(child), s.position

    g.function(4, ("int64",) * 15 + ("text",) * 4, "int64",
               "Journal a staged delete and tail-only leaf merge.", merge_delete)

    def initialize(block, args):
        s = Steps(block)
        check(s, args, (5, 6, 7), 8, extra=((9, 3 * PAGE_SIZE),))
        s.edge(call(16, 7, a(args, 0), a(args, 6), a(args, 7)))
        s.edge(call(9, 10, a(args, 5), a(args, 3), c(3)))
        s.edge(call(9, 15, a(args, 8), c(0), c(0)))
        for offset, buffer in enumerate((5, 6, 7)):
            s.edge(g.native_call(6, 15, a(args, buffer), c(0), a(args, 9),
                                 c(offset * PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(11, 7, a(args, 0)))
        s.edge(call(10, 18, *(a(args, index) for index in (1, 2, 5, 3, 4, 8, 9)), c(3),
                    *(a(args, index) for index in (10, 11, 12, 13))))
        s.edge(call(11, 4, a(args, 0), a(args, 5)))
        return c(1), s.position

    g.function(5, ("int64",) * 10 + ("text",) * 4, "int64",
               "Journal initialization of a dedicated fixed-root tree.", initialize)

    def automatic_put(block, args):
        s = Steps(block)
        check(s, args, (9, 10, 11, 12, 13, 14, 15), 16, source=6,
              extra=((17, 24), (18, 4 * PAGE_SIZE)))
        s.edge(call(16, 9, a(args, 0), a(args, 10), a(args, 11)))
        fits = s.declare(call(16, 10, a(args, 0), c(1), a(args, 5), a(args, 8),
                              a(args, 10), a(args, 11)), "Choose the fixed-page or split path.")
        child = s.declare(c(0), "Return the original affected leaf page.")
        fixed, split = s.branch(eq(v(fits), c(1)))
        fixed.edge(g.assign(child, g.call(put_fn, put_args, tuple(
            a(args, index) for index in (*range(13), 15, 16, 19, 20, 21, 22)))))
        split.edge(g.assign(child, g.call(split_fn, split_args, tuple(
            a(args, index) for index in (*range(16), 17, 18, 19, 20, 21, 22)))))
        return v(child), s.position

    g.function(6, ("int64",) * 19 + ("text",) * 4, "int64",
               "Journal an insert or replacement, splitting when the leaf is full.", automatic_put)
    document = g.document()
    document["metadata"][0]["library_id"] = 17
    return document


if __name__ == "__main__":
    print_document(build())
