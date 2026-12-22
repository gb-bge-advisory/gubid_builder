"""Generate contiguous append-only overflow page images."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_overflow_page import CAPACITY
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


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
    function = g.node(K.EXTERNAL_FUNCTION, "Initialize an overflow fragment.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 20,
                      "external_id": 1, "source": 0, "bundle_version": None})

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

    def pages_required(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject a negative payload length.")
        s.require(le(c(0), a(args, 0)), state, "bounds_exception")
        count = s.declare(c(0), "An empty payload needs no pages.")
        nonempty, _ = s.branch(op("less", c(0), a(args, 0)))
        nonempty.edge(g.assign(count, op("add", op("divide", op("subtract", a(args, 0), c(1)),
                                                    c(CAPACITY)), c(1))))
        return v(count), s.position

    count_fn, count_args = g.function(1, ("int64",), "int64",
                                     "Return the number of overflow pages needed for a payload.", pages_required)

    def plan(block, args):
        s = Steps(block)
        count = s.declare(g.call(count_fn, count_args, (a(args, 3),)), "Compute the fragment count.")
        state = s.declare(c(0), "Validate all caller-provided ranges and buffers.")
        s.require(eq(eq(a(args, 1), a(args, 4)), c(0)), state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 1)), "Measure the payload buffer.")
        s.require(le(c(0), a(args, 2)), state, "bounds_exception")
        s.require(le(a(args, 2), v(size)), state, "bounds_exception")
        s.require(le(a(args, 3), op("subtract", v(size), a(args, 2))), state, "bounds_exception")
        s.require(le(c(0), a(args, 0)), state, "bounds_exception")
        s.require(op("less", a(args, 0), c(MAX_PAGES)), state, "bounds_exception")
        nonempty, _ = s.branch(op("less", c(0), v(count)))
        nonempty.require(op("less", c(0), a(args, 0)), state, "bounds_exception")
        nonempty.require(le(v(count), op("subtract", c(MAX_PAGES), a(args, 0))), state, "bounds_exception")
        s.require(le(v(count), c(MAX_PAGES)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 4)), op("multiply", v(count), c(PAGE_SIZE))),
                  state, "bounds_exception")
        page = s.declare(g.native_call(6, 10, c(PAGE_SIZE)), "Allocate one temporary page.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        cursor = body.declare(c(0), "Build the contiguous page images.")
        consumed = body.declare(c(0), "Track the consumed payload.")
        loop = body.loop(op("less", v(cursor), v(count)))
        remaining = loop.declare(op("subtract", a(args, 3), v(consumed)), "Measure the remaining payload.")
        chunk = loop.declare(v(remaining), "Limit each fragment to one page.")
        too_large, _ = loop.branch(op("less", c(CAPACITY), v(chunk)))
        too_large.edge(g.assign(chunk, c(CAPACITY)))
        next_page = loop.declare(c(0), "Terminate the final page.")
        more, _ = loop.branch(op("less", op("add", v(cursor), c(1)), v(count)))
        more.edge(g.assign(next_page, op("add", a(args, 0), op("add", v(cursor), c(1)))))
        loop.edge(g.call(function, definitions,
                         (v(page), v(next_page), a(args, 1), op("add", a(args, 2), v(consumed)), v(chunk))))
        loop.edge(g.native_call(6, 15, v(page), c(0), a(args, 4), op("multiply", v(cursor), c(PAGE_SIZE)),
                                c(PAGE_SIZE)))
        loop.edge(g.assign(consumed, op("add", v(consumed), v(chunk))))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        cleanup.edge(g.native_call(6, 17, v(page)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(count), s.position

    g.function(2, ("int64",) * 5, "int64", "Plan contiguous overflow page images.", plan)
    document = g.document()
    document["metadata"][0]["library_id"] = 22
    return document


if __name__ == "__main__":
    print_document(build())
