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
        (14, ((2, ("int64",)), (3, ("int64",) * 2), (4, ("int64",) * 2),
              (5, ("int64",) * 2))),
        (15, ((2, ("int64",) * 5),)),
        (16, ((1, ("int64",) * 10), (2, ("int64",) * 6), (5, ("int64",) * 14),
              (6, ("int64",) * 9), (7, ("int64",) * 3), (8, ("int64",) * 6),
              (9, ("int64",) * 3), (10, ("int64",) * 6), (11, ("int64",) * 9),
              (12, ("int64",) * 10), (13, ("int64",) * 7))),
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

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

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

    delete_fn, delete_args = g.function(
        2, ("int64",) * 11 + ("text",) * 4, "int64",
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

    def relocating_merge(block, args, delete):
        s = Steps(block)
        base = 7 if delete else 6
        page, root, leaf, neighbor, tail_buffer, root_output, merged, index4, index5, repl3, repl4 = (
            range(base, base + 11))
        paths = range(base + 11, base + 15)
        check(s, args, tuple(range(page, merged + 1)), index4, index_size=32,
              extra=((index5, 40), (repl3, 3 * PAGE_SIZE), (repl4, 4 * PAGE_SIZE)))
        s.edge(call(16, 9, a(args, 0), a(args, root), a(args, leaf)))
        pages = s.declare(call(11, 6, a(args, 0)), "Find the physical tail page.")
        tail = s.declare(g.binary("subtract", v(pages), c(1)), "Remove the final page.")
        left = s.declare(call(14, 3, a(args, root), a(args, 5)), "Find the left merged page.")
        stage_args = [a(args, 0), c(1), a(args, 5),
                      *(a(args, index) for index in (root, leaf, neighbor, tail_buffer, root_output, merged))]
        if delete:
            stage_args.append(a(args, 6))
        right = s.declare(call(16, 12 if delete else 11, *stage_args),
                          "Stage the merged leaf and any tail relocation.")
        retained = s.declare(v(left), "Retain the left page unless it is the tail.")
        is_simple = s.declare(c(0), "Select the shorter journal when either merged leaf is the tail.")
        left_tail, _ = s.branch(eq(v(left), v(tail)))
        left_tail.edge(g.assign(retained, v(right)))
        left_tail.edge(g.assign(is_simple, c(1)))
        right_tail, _ = s.branch(eq(v(right), v(tail)))
        right_tail.edge(g.assign(is_simple, c(1)))
        simple, relocated = s.branch(eq(v(is_simple), c(1)))
        new_pages = lambda: g.binary("subtract", v(pages), c(1))
        prepare_resize(simple, args, page, root_output, merged, index4, repl3, new_pages,
                       retained, right=new_pages)
        simple.edge(call(11, 7, a(args, 0)))
        simple.edge(call(10, 19, *(a(args, index) for index in (1, 2, page, 3, 4, index4, repl3)),
                         new_pages(), *(a(args, index) for index in paths)))
        simple.edge(call(11, 4, a(args, 0), a(args, page)))

        relocated.edge(call(9, 10, a(args, page), a(args, 3), new_pages()))
        for offset, page_index in ((0, c(0)), (8, c(1)), (32, v(tail))):
            relocated.edge(call(9, 15, a(args, index5), c(offset), page_index))
        for offset, buffer in enumerate((page, root_output)):
            relocated.edge(g.native_call(6, 15, a(args, buffer), c(0), a(args, repl4),
                                         c(offset * PAGE_SIZE), c(PAGE_SIZE)))
        left_first, right_first = relocated.branch(g.binary("less", v(left), v(right)))
        for branch, first_index, second_index, first_buffer, second_buffer in (
                (left_first, left, right, merged, tail_buffer),
                (right_first, right, left, tail_buffer, merged)):
            branch.edge(call(9, 15, a(args, index5), c(16), v(first_index)))
            branch.edge(call(9, 15, a(args, index5), c(24), v(second_index)))
            for offset, buffer in ((2, first_buffer), (3, second_buffer)):
                branch.edge(g.native_call(6, 15, a(args, buffer), c(0), a(args, repl4),
                                          c(offset * PAGE_SIZE), c(PAGE_SIZE)))
        relocated.edge(call(11, 7, a(args, 0)))
        relocated.edge(call(10, 19, *(a(args, index) for index in (1, 2, page, 3, 4, index5, repl4)),
                            new_pages(), *(a(args, index) for index in paths)))
        relocated.edge(call(11, 4, a(args, 0), a(args, page)))
        return v(retained), s.position

    merge_delete_fn, merge_delete_args = g.function(
        7, ("int64",) * 18 + ("text",) * 4, "int64",
        "Journal a delete and adjacent merge, relocating the tail if necessary.",
        lambda block, args: relocating_merge(block, args, True))
    g.function(8, ("int64",) * 17 + ("text",) * 4, "int64",
               "Journal an adjacent merge, relocating the tail if necessary.",
               lambda block, args: relocating_merge(block, args, False))

    def automatic_delete(block, args):
        s = Steps(block)
        state = check(s, args, tuple(range(6, 13)), 13,
                      extra=((14, 32), (15, 40), (16, 3 * PAGE_SIZE), (17, 4 * PAGE_SIZE)))
        s.edge(call(16, 9, a(args, 0), a(args, 7), a(args, 8)))
        child = s.declare(call(15, 2, a(args, 0), c(1), a(args, 5), a(args, 7), a(args, 8)),
                          "Find the key before deciding whether a journal is needed.")
        result = s.declare(c(0), "Return zero when the key is absent.")
        found, _ = s.branch(g.binary("less", c(0), v(child)))
        count = found.declare(call(14, 2, a(args, 7)), "Choose a neighboring leaf when one exists.")
        multiple, single = found.branch(g.binary("less", c(1), v(count)))

        def fixed(branch):
            arguments = tuple(a(args, index) for index in
                              (0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 13, 18, 19, 20, 21))
            branch.edge(g.assign(result, g.call(delete_fn, delete_args, arguments)))

        fixed(single)
        cursor = multiple.declare(c(0), "Locate the selected child's routing entry.")
        index = multiple.declare(c(-1), "Retain its entry index.")
        scan = multiple.loop(g.binary("less", v(cursor), v(count)))
        match, _ = scan.branch(eq(call(14, 5, a(args, 7), v(cursor)), v(child)))
        match.edge(g.assign(index, v(cursor)))
        scan.edge(g.assign(cursor, g.binary("add", v(cursor), c(1))))
        multiple.require(g.binary("less", c(-1), v(index)), state, "binary_format_exception")
        selector = multiple.declare(a(args, 5), "Select this leaf unless it is the last range.")
        last, _ = multiple.branch(eq(v(index), g.binary("subtract", v(count), c(1))))
        last.edge(g.assign(selector, call(14, 4, a(args, 7), g.binary("subtract", v(index), c(1)))))
        fits = multiple.declare(call(16, 13, a(args, 0), c(1), v(selector), a(args, 5),
                                     a(args, 7), a(args, 8), a(args, 9)),
                                "Measure the compacted pair after deletion.")
        too_large, _ = multiple.branch(eq(v(fits), c(0)))
        has_left, _ = too_large.branch(g.binary("less", c(0), v(index)))
        has_right, _ = has_left.branch(
            g.binary("less", g.binary("add", v(index), c(1)), v(count)))
        has_right.edge(g.assign(selector, call(14, 4, a(args, 7),
                                               g.binary("subtract", v(index), c(1)))))
        has_right.edge(g.assign(fits, call(16, 13, a(args, 0), c(1), v(selector), a(args, 5),
                                           a(args, 7), a(args, 8), a(args, 9))))
        merge, separate = multiple.branch(eq(v(fits), c(1)))
        arguments = [*(a(args, index) for index in (0, 1, 2, 3, 4)), v(selector), a(args, 5),
                     *(a(args, index) for index in (6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21))]
        merge.edge(g.assign(result, g.call(merge_delete_fn, merge_delete_args, tuple(arguments))))
        fixed(separate)
        return v(result), s.position

    g.function(9, ("int64",) * 18 + ("text",) * 4, "int64",
               "Journal deletion and merge an adjacent leaf when the result fits.", automatic_delete)
    document = g.document()
    document["metadata"][0]["library_id"] = 17
    return document


if __name__ == "__main__":
    print_document(build())
