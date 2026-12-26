"""Generate bounded GUBID coordination of graph phases and index-key collection."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (11, 1), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6, "external_id": operation,
                          "source": 1, "bundle_version": 7})
        g.native[6, operation] = function, definitions
    imports = {}
    for library, operation, count in ((18, 9, 1), (70, 4, 2), (77, 19, 18), (79, 19, 24)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def c(number):
        return g.constant(number)

    def a(args, index):
        return g.argument_value(args[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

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

        def require(self, condition, state):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("bounds_exception")), 1, 0)
            self.edge(g.branch(condition, yes, no))

    def scoped_buffers(steps, sizes, callback, handles=()):
        if not sizes:
            callback(steps, handles)
            return
        handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped coordinator workspace.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        scoped_buffers(body, sizes[1:], callback, (*handles, v(handle)))
        cleanup.edge(g.native_call(6, 17, v(handle)))
        steps.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, cleanup.block)))

    def stage_and_collect(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, pair output and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 24), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 25)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        staged = s.declare(call(79, 19, *(a(args, index) for index in range(24))),
                           "Stage and validate the graph phases.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]

        def scan(steps, work):
            scratch, empty = work[:8], work[8:]
            count = steps.declare(call(77, 19, a(args, 0), *(v(root) for root in roots),
                                       a(args, 24), c(0), *empty, *scratch),
                                  "Count the post-phase primary edges.")
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)
            steps.require(op("equal", g.native_call(6, 11, a(args, 25)),
                             op("multiply", v(count), c(56))), state)

            def collect(body, buffers):
                physical, rows, sort = buffers
                actual = body.declare(call(77, 19, a(args, 0), *(v(root) for root in roots),
                                           a(args, 24), c(1), physical, rows, sort, a(args, 25), *scratch),
                                      "Collect ordered post-phase adjacency key pairs.")
                body.require(op("equal", v(actual), v(count)), state)

            scoped_buffers(steps, (op("multiply", v(count), c(72)),
                                   op("multiply", v(count), c(40)),
                                   op("multiply", v(count), c(40))), collect)

        scoped_buffers(s, tuple(c(size) for size in (4096, 4096, 4096, 32, 88, 56, 24, 32, 0, 0, 0, 0)), scan)
        return v(staged), s.position

    g.function(
        1, ("int64",) * 26, "int64", "Stage graph phases and collect resulting edge key pairs.",
        stage_and_collect,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.", "Distinct graph-update stream.",
                              "Distinct graph-removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative edge scan limit.",
                              "Distinct exact 56-byte-per-edge ordered pair output."),
        result_intention=("Number of graph operations. The pair output must exactly match the final edge count. "
                          "Caller validates ownership, complete reservations and graph/index parity and discards "
                          "the private write set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")
    document = g.document()
    document["metadata"][0]["library_id"] = 80
    return document


if __name__ == "__main__":
    print_document(build())
