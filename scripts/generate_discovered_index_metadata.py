"""Generate GUBID discovery of versioned directory and index-root pages."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    imports = {}
    for library, operations in ((18, ((4, 3),)), (73, ((2, 1),)),
                                (75, ((2, 1), (3, 1), (4, 1))),
                                (76, ((2, 1), (6, 2), (8, 1), (10, 1)))):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
            prototype, arguments = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                              "source": 0, "bundle_version": None})
            imports[library, operation] = function, arguments
    def c(value):
        return g.constant(value)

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
            result = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return result

        def require(self, condition, state, exception="binary_format_exception"):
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

    def discover(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Reject aliased source and scratch buffers before reading pages.")
        for left in range(5):
            for right in range(left + 1, 5):
                s.require(op("equal", op("equal", a(args, left), a(args, right)), c(0)),
                          state, "bounds_exception")
        s.require(op("equal", op("less", a(args, 5), c(0)), c(0)), state, "bounds_exception")
        for index in range(1, 5):
            s.require(op("equal", g.native_call(6, 11, a(args, index)), c(4096)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(76, 2, a(args, 1)), "Validate the version 3 directory and count table roots.")
        s.require(op("less", c(0), v(count)), state)
        head = s.declare(call(76, 8, a(args, 1)), "Read the bitmap directory head.")
        manifest = s.declare(call(76, 10, a(args, 1)), "Read the optional adjacency manifest page ID.")
        present, _ = s.branch(op("less", c(0), v(manifest)))
        present.edge(call(18, 4, a(args, 0), v(manifest), a(args, 2)))
        present.edge(call(75, 2, a(args, 2)))
        outgoing = present.declare(call(75, 3, a(args, 2)), "Read the outgoing adjacency root page ID.")
        incoming = present.declare(call(75, 4, a(args, 2)), "Read the incoming adjacency root page ID.")
        for root in (outgoing, incoming):
            present.require(op("equal", op("equal", v(root), v(manifest)), c(0)), state)
            present.require(op("equal", op("equal", v(root), v(head)), c(0)), state)
        index = present.declare(c(0), "Inspect each catalog tree root for conflicting index roots.")
        scan = present.loop(op("less", v(index), v(count)))
        table_root = scan.declare(call(76, 6, a(args, 1), v(index)), "Read the indexed catalog root page ID.")
        for root in (outgoing, incoming):
            scan.require(op("equal", op("equal", v(root), v(table_root)), c(0)), state)
        scan.edge(g.assign(index, op("add", v(index), c(1))))
        for root, scratch, direction in ((outgoing, 3, 1), (incoming, 4, 2)):
            present.edge(call(18, 4, a(args, 0), v(root), a(args, scratch)))
            children = present.declare(call(73, 2, a(args, scratch)), "Validate the adjacency routing page.")
            present.require(op("equal", op("less", a(args, 5), v(children)), c(0)), state, "bounds_exception")
            present.require(op("equal", g.native_call(6, 12, a(args, scratch), c(8)), c(direction)), state)
        return v(manifest), s.position

    g.function(
        1, ("int64",) * 6, "int64",
        "Discover a version 3 directory, optional manifest and direction-checked adjacency roots.", discover,
        parameter_intentions=("Active write-set buffer bound to a stable exclusively locked cache.",
                              "Distinct 4096-byte scratch buffer receiving the root directory page.",
                              "Distinct 4096-byte scratch buffer receiving the optional manifest page.",
                              "Distinct 4096-byte scratch buffer receiving the outgoing routing page.",
                              "Distinct 4096-byte scratch buffer receiving the incoming routing page.",
                              "Nonnegative maximum number of children allowed in either routing page."),
        result_intention="Manifest page ID, or zero when absent; invalid pages and conflicts raise an error.",
        return_argument_intention="The validated manifest page ID, or zero when no manifest is stored.")
    document = g.document()
    document["metadata"][0]["library_id"] = 77
    return document


if __name__ == "__main__":
    print_document(build())
