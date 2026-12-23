"""Generate bounded file growth for directory-backed shared trees."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_allocation_bitmap import CAPACITY
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (11, 1), (14, 4), (15, 5), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6,
                          "external_id": operation, "source": 1, "bundle_version": 7})
        g.native[(6, operation)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((10, 3), (14, 2))), (11, ((6, 1), (9, 1))),
        (18, ((3, 1), (4, 3), (5, 3), (9, 1))), (25, ((8, 2), (9, 2))),
        (44, ((8, 1),)), (45, ((1, 8),)),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    for operation in (10, 11):
        function = g.node(K.EXTERNAL_FUNCTION, f"Journal staged pages and resize ({operation}).")
        prototype, definitions = g.prototype(("int64",) * 7 + ("text",) * 4, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 18,
                          "external_id": operation, "source": 0, "bundle_version": None})
        imports[(18, operation)] = function, definitions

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

    def grow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate validation and commit buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(4, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), *(a(args, i) for i in range(7, 14))))
        bitmap = s.declare(call(44, 8, a(args, 7)), "Read the bitmap page ID.")
        pages = s.declare(call(11, 6, v(cache)), "Count existing pages.")
        s.require(op("less", v(pages), a(args, 3)), state, "bounds_exception")
        s.require(le(a(args, 3), c(MAX_PAGES)), state, "bounds_exception")
        staged = s.declare(call(18, 3, a(args, 0)), "Count staged pages.")
        present = s.declare(call(18, 4, a(args, 0), v(bitmap), a(args, 13)),
                            "Read the current bitmap.")
        base = s.declare(call(9, 14, a(args, 13), c(8)), "Read the bitmap range start.")
        count = s.declare(call(9, 14, a(args, 13), c(16)), "Read the bitmap range length.")
        s.require(eq(op("add", v(base), v(count)), v(pages)), state, "bounds_exception")
        s.require(le(op("subtract", a(args, 3), v(base)), c(CAPACITY)), state, "bounds_exception")
        delta = s.declare(op("subtract", a(args, 3), v(pages)), "Count appended free pages.")
        original_images = s.declare(op("add", v(staged), op("subtract", c(2), v(present))),
                                    "Count the header and staged pages after the bitmap update.")
        total_images = s.declare(op("add", v(original_images), v(delta)), "Count all replacement images.")
        s.require(le(v(total_images), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), op("multiply", v(original_images), c(8))),
                  state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 6)), op("multiply", v(total_images), c(PAGE_SIZE))),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return the appended page count.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(25, 9, a(args, 13), op("subtract", a(args, 3), v(base))))
        body.edge(call(18, 5, v(backup), v(bitmap), a(args, 13)))
        body.edge(g.native_call(6, 14, a(args, 6), c(0), op("multiply", v(total_images), c(PAGE_SIZE)), c(0)))
        body.edge(call(9, 10, a(args, 4), call(11, 9, v(cache)), a(args, 3)))
        body.edge(g.native_call(6, 15, a(args, 4), c(0), a(args, 6), c(0), c(PAGE_SIZE)))
        body.edge(call(18, 10, v(backup), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6),
                       a(args, 3), *(a(args, i) for i in range(14, 18))))
        body.edge(g.assign(result, v(delta)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(1, ("int64",) * 14 + ("text",) * 4, "int64",
               "Journal bounded shared-tree growth with free appended pages.", grow)

    def shrink(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate validation and commit buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in range(4, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")
        s.edge(call(45, 1, a(args, 0), *(a(args, i) for i in range(7, 14))))
        bitmap = s.declare(call(44, 8, a(args, 7)), "Read the bitmap page ID.")
        pages = s.declare(call(11, 6, v(cache)), "Count existing pages.")
        s.require(op("less", a(args, 3), v(pages)), state, "bounds_exception")
        s.require(op("less", v(bitmap), a(args, 3)), state, "bounds_exception")
        staged = s.declare(call(18, 3, a(args, 0)), "Count staged pages.")
        present = s.declare(call(18, 4, a(args, 0), v(bitmap), a(args, 13)),
                            "Read the current bitmap.")
        base = s.declare(call(9, 14, a(args, 13), c(8)), "Read the bitmap range start.")
        count = s.declare(call(9, 14, a(args, 13), c(16)), "Read the bitmap range length.")
        s.require(eq(op("add", v(base), v(count)), v(pages)), state, "bounds_exception")
        s.require(op("less", v(base), a(args, 3)), state, "bounds_exception")
        delta = s.declare(op("subtract", v(pages), a(args, 3)), "Count removed pages.")
        images = s.declare(op("add", v(staged), op("subtract", c(2), v(present))),
                           "Count the header and staged retained pages.")
        indexes = s.declare(op("add", v(images), v(delta)), "Include all removed tail preimages.")
        s.require(le(v(indexes), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 5)), op("multiply", v(indexes), c(8))),
                  state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 6)), op("multiply", v(images), c(PAGE_SIZE))),
                  state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(call(25, 8, a(args, 13), op("subtract", a(args, 3), v(base))))
        body.edge(call(18, 5, v(backup), v(bitmap), a(args, 13)))
        body.edge(g.native_call(6, 14, a(args, 6), c(0), op("multiply", v(images), c(PAGE_SIZE)), c(0)))
        body.edge(call(9, 10, a(args, 4), call(11, 9, v(cache)), a(args, 3)))
        body.edge(g.native_call(6, 15, a(args, 4), c(0), a(args, 6), c(0), c(PAGE_SIZE)))
        body.edge(call(18, 11, v(backup), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6),
                       a(args, 3), *(a(args, i) for i in range(14, 18))))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(delta), s.position

    g.function(2, ("int64",) * 14 + ("text",) * 4, "int64",
               "Journal bounded shared-tree shrinkage of a free, unstaged tail.", shrink)
    document = g.document()
    document["metadata"][0]["library_id"] = 52
    return document


if __name__ == "__main__":
    print_document(build())
