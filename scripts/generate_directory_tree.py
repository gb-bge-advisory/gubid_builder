"""Generate directory-backed operations over shared tagged-value trees."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_allocation_bitmap import CAPACITY as BITMAP_CAPACITY
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_root_directory import CAPACITY as DIRECTORY_CAPACITY


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    function = g.node(K.EXTERNAL_FUNCTION, "Move bytes within the root-list buffer.")
    prototype, definitions = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 6,
                      "external_id": 15, "source": 1, "bundle_version": 7})
    g.native[(6, 15)] = function, definitions
    imports = {}
    for library, operations in (
        (9, ((10, 3), (14, 2), (15, 3))), (11, ((6, 1), (9, 1))), (13, ((10, 1),)), (14, ((1, 2),)),
        (18, ((3, 1), (4, 3), (9, 1))), (25, ((1, 3), (9, 2))),
        (43, ((5, 8), (6, 14), (7, 10), (9, 10), (10, 10), (11, 12), (12, 10), (13, 10))),
        (44, ((1, 2), (2, 1), (3, 3), (4, 2), (6, 2), (8, 1))),
    ):
        for operation, count in operations:
            function = g.node(K.EXTERNAL_FUNCTION, f"Call source library {library}:{operation}.")
            prototype, definitions = g.prototype(("int64",) * count, "int64")
            g.edge(function, prototype, 1, 0)
            g.imports.append({"local_node_id": function, "library_id": library,
                              "external_id": operation, "source": 0, "bundle_version": None})
            imports[(library, operation)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a directory-backed write set.")
    prototype, definitions = g.prototype(("int64",) * 13 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 8, "source": 0, "bundle_version": None})
    imports[(43, 8)] = function, definitions
    function = g.node(K.EXTERNAL_FUNCTION, "Commit a growing write set.")
    prototype, definitions = g.prototype(("int64",) * 7 + ("text",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 18,
                      "external_id": 10, "source": 0, "bundle_version": None})
    imports[(18, 10)] = function, definitions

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

    def isolate(s, args, positions, state):
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the write-set binding.")
        handles = (a(args, 0), v(cache), *(a(args, i) for i in positions))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state, "bounds_exception")

    def prepare(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Load the persisted directory and form its sorted root list.")
        isolate(s, args, range(1, 8), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(PAGE_SIZE)), state, "bounds_exception")
        s.edge(call(18, 4, a(args, 0), c(1), a(args, 1)))
        count = s.declare(call(44, 2, a(args, 1)), "Validate and count directory entries.")
        s.require(op("less", c(0), v(count)), state, "binary_format_exception")
        s.require(eq(g.native_call(6, 11, a(args, 2)), op("multiply", v(count), c(8))),
                  state, "bounds_exception")
        bitmap = s.declare(call(44, 8, a(args, 1)), "Read the bitmap page ID.")
        cursor = s.declare(c(0), "Sort the directory's root IDs.")
        scan = s.loop(op("less", v(cursor), v(count)))
        root = scan.declare(call(44, 6, a(args, 1), v(cursor)), "Read a root ID.")
        index = scan.declare(c(0), "Find its sorted insertion position.")
        position = scan.declare(v(cursor), "Default to appending the root.")
        find = scan.loop(op("less", v(index), v(cursor)))
        higher, _ = find.branch(op("less", v(root), call(9, 14, a(args, 2), op("multiply", v(index), c(8)))))
        unset, _ = higher.branch(eq(v(position), v(cursor)))
        unset.edge(g.assign(position, v(index)))
        find.edge(g.assign(index, op("add", v(index), c(1))))
        scan.edge(g.native_call(6, 15, a(args, 2), op("multiply", v(position), c(8)), a(args, 2),
                                op("multiply", op("add", v(position), c(1)), c(8)),
                                op("multiply", op("subtract", v(cursor), v(position)), c(8))))
        scan.edge(call(9, 15, a(args, 2), op("multiply", v(position), c(8)), v(root)))
        scan.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        return v(bitmap), s.position

    prepare_fn, prepare_args = g.function(
        None, ("int64",) * 8, "int64", "Load and verify the directory-backed shared view.", prepare)

    def verify(block, args):
        s = Steps(block)
        bitmap = s.declare(g.call(prepare_fn, prepare_args, tuple(a(args, i) for i in range(8))),
                           "Prepare the checked root list.")
        return call(43, 5, a(args, 0), a(args, 2), *(a(args, i) for i in range(3, 7)),
                    v(bitmap), a(args, 7)), s.position

    g.function(1, ("int64",) * 8, "int64", "Validate a directory-backed shared tree view.", verify)

    def put(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the source and scratch before preparing the view.")
        isolate(s, args, (1, 2, 5, 8, 9, 10, 11, 12, 13), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(8, 13)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 6, a(args, 0), a(args, 2), v(root), *(a(args, i) for i in range(4, 12)),
                    v(bitmap), a(args, 12), a(args, 13)), s.position

    g.function(2, ("int64",) * 14, "int64", "Stage an inline value by table ID.", put)

    def delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Prepare the checked directory.")
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 7, a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                    v(bitmap), a(args, 9)), s.position

    g.function(3, ("int64",) * 10, "int64", "Stage an inline deletion by table ID.", delete)

    def commit(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate commit and directory buffers.")
        isolate(s, args, (3, 4, 5, 6, 7, 8, 9, 10, 11, 12), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), *(a(args, i) for i in range(6, 13)))),
                           "Prepare the checked directory.")
        return call(43, 8, *(a(args, i) for i in range(6)), *(a(args, i) for i in range(7, 12)),
                    v(bitmap), a(args, 12), *(a(args, i) for i in range(13, 17))), s.position

    g.function(4, ("int64",) * 13 + ("text",) * 4, "int64", "Journal a directory-backed shared tree view.", commit)

    def bootstrap(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the header-only database and isolated bootstrap buffers.")
        isolate(s, args, (3, 5, 6, 7, 8, 9, 10, 11), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Validate the cache binding.")
        s.require(eq(call(11, 6, v(cache)), c(1)), state, "bounds_exception")
        s.require(eq(call(18, 3, a(args, 0)), c(0)), state, "bounds_exception")
        s.require(op("less", c(0), a(args, 2)), state, "numeric_range_exception")
        ids_size = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the table-ID list.")
        s.require(op("less", c(0), v(ids_size)), state, "bounds_exception")
        s.require(eq(op("remainder", v(ids_size), c(8)), c(0)), state, "bounds_exception")
        count = s.declare(op("divide", v(ids_size), c(8)), "Count the tables.")
        s.require(le(v(count), c(DIRECTORY_CAPACITY)), state, "bounds_exception")
        managed = s.declare(op("add", c(1), op("multiply", v(count), c(2))), "Count allocated bitmap pages.")
        s.require(le(c(0), a(args, 4)), state, "bounds_exception")
        s.require(le(a(args, 4), op("subtract", c(BITMAP_CAPACITY), v(managed))), state, "bounds_exception")
        pages = s.declare(op("add", c(2), op("add", v(managed), a(args, 4))), "Count the new file pages.")
        for index in (5, 8, 9, 10, 11):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(PAGE_SIZE)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 6)), c(8)), state, "bounds_exception")
        s.require(eq(g.native_call(6, 11, a(args, 7)), op("multiply", v(pages), c(PAGE_SIZE))),
                  state, "bounds_exception")
        cursor = s.declare(c(0), "Check table IDs before writing any output.")
        previous = s.declare(c(0), "Require strictly increasing positive table IDs.")
        check = s.loop(op("less", v(cursor), v(count)))
        table = check.declare(call(9, 14, a(args, 3), op("multiply", v(cursor), c(8))), "Read a table ID.")
        check.require(op("less", v(previous), v(table)), state, "binary_format_exception")
        check.edge(g.assign(previous, v(table)))
        check.edge(g.assign(cursor, op("add", v(cursor), c(1))))

        s.edge(g.native_call(6, 14, a(args, 7), c(0), op("multiply", v(pages), c(PAGE_SIZE)), c(0)))
        s.edge(call(9, 10, a(args, 9), call(11, 9, v(cache)), v(pages)))
        s.edge(g.native_call(6, 15, a(args, 9), c(0), a(args, 7), c(0), c(PAGE_SIZE)))
        s.edge(call(44, 1, a(args, 8), c(2)))
        s.edge(call(25, 1, a(args, 11), c(2), v(managed)))
        extra, _ = s.branch(op("less", c(0), a(args, 4)))
        extra.edge(call(25, 9, a(args, 11), op("add", v(managed), a(args, 4))))
        s.edge(g.native_call(6, 15, a(args, 11), c(0), a(args, 7), c(2 * PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(g.assign(cursor, c(0)))
        build = s.loop(op("less", v(cursor), v(count)))
        table = build.declare(call(9, 14, a(args, 3), op("multiply", v(cursor), c(8))), "Read a table ID.")
        root = build.declare(op("add", c(3), op("multiply", v(cursor), c(2))), "Assign the root page.")
        leaf = build.declare(op("add", v(root), c(1)), "Assign the leaf page.")
        build.edge(call(44, 3, a(args, 8), v(table), v(root)))
        build.edge(call(14, 1, a(args, 9), v(leaf)))
        build.edge(g.native_call(6, 15, a(args, 9), c(0), a(args, 7),
                                 op("multiply", v(root), c(PAGE_SIZE)), c(PAGE_SIZE)))
        build.edge(call(13, 10, a(args, 10)))
        build.edge(g.native_call(6, 15, a(args, 10), c(0), a(args, 7),
                                 op("multiply", v(leaf), c(PAGE_SIZE)), c(PAGE_SIZE)))
        build.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        s.edge(g.native_call(6, 15, a(args, 8), c(0), a(args, 7), c(PAGE_SIZE), c(PAGE_SIZE)))
        s.edge(call(18, 10, *(a(args, i) for i in (0, 1, 2, 5, 6, 7)), v(pages),
                    *(a(args, i) for i in range(12, 16))))
        return a(args, 4), s.position

    g.function(5, ("int64",) * 12 + ("text",) * 4, "int64",
               "Bootstrap directory-backed empty trees in a header-only database.", bootstrap)

    def query(block, args, operation):
        s = Steps(block)
        state = s.declare(c(0), "Prepare the checked table view.")
        if operation == 11:
            isolate(s, args, (1, 2, 5, 6, 7, 8, 9, 10), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        parameters = (a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                      v(bitmap), a(args, 9))
        if operation == 11:
            parameters += (a(args, 10), a(args, 11))
        return call(43, operation, *parameters), s.position

    for external, operation, count in ((6, 9, 10), (7, 10, 10), (8, 11, 12), (9, 12, 10), (10, 13, 10)):
        g.function(external, ("int64",) * count, "int64", "Read or scan a directory-backed table.",
                   lambda block, args, operation=operation: query(block, args, operation))

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:14.")
    prototype, definitions = g.prototype(("int64",) * 9, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 14, "source": 0, "bundle_version": None})
    imports[(43, 14)] = function, definitions

    def count_keys(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Prepare the checked table view.")
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(4, 9)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 14, a(args, 0), a(args, 2), v(root), *(a(args, i) for i in range(4, 8)),
                    v(bitmap), a(args, 8)), s.position

    g.function(11, ("int64",) * 9, "int64", "Count live records in a checked directory-backed table.", count_keys)

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:15.")
    prototype, definitions = g.prototype(("int64",) * 11, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 15, "source": 0, "bundle_version": None})
    imports[(43, 15)] = function, definitions

    def count_and_find(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate lookup buffers before preparing the directory.")
        isolate(s, args, (1, 2, 4, 5, 6, 7, 8, 9, 10), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(4, 9)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 15, a(args, 0), a(args, 2), v(root), *(a(args, i) for i in range(4, 8)),
                    v(bitmap), a(args, 8), a(args, 9), a(args, 10)), s.position

    g.function(12, ("int64",) * 11, "int64",
               "Count a checked directory-backed table and find sorted requested keys.", count_and_find)

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:16.")
    prototype, definitions = g.prototype(("int64",) * 11, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 16, "source": 0, "bundle_version": None})
    imports[(43, 16)] = function, definitions

    def next_and_size(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the key output before preparing the directory.")
        isolate(s, args, (1, 2, 5, 6, 7, 8, 9, 10), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 16, a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                    v(bitmap), a(args, 9), a(args, 10)), s.position

    g.function(13, ("int64",) * 11, "int64",
               "Find the next checked directory-backed key and measure its value.", next_and_size)

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:17.")
    prototype, definitions = g.prototype(("int64",) * 11, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 17, "source": 0, "bundle_version": None})
    imports[(43, 17)] = function, definitions

    def scan_sizes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the output before preparing the directory.")
        isolate(s, args, (1, 2, 5, 6, 7, 8, 9, 10), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, 17, a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                    v(bitmap), a(args, 9), a(args, 10)), s.position

    g.function(14, ("int64",) * 11, "int64",
               "Scan checked directory-backed keys and value lengths in bounded batches.", scan_sizes)

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:18.")
    prototype, definitions = g.prototype(("int64",) * 12, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 18, "source": 0, "bundle_version": None})
    imports[(43, 18)] = function, definitions

    def scan_records(block, args, operation=18):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the output before preparing the directory.")
        isolate(s, args, (1, 2, 5, 6, 7, 8, 9, 10), state)
        bitmap = s.declare(g.call(prepare_fn, prepare_args,
                                  (a(args, 0), a(args, 1), a(args, 2), *(a(args, i) for i in range(5, 10)))),
                           "Prepare the checked directory.")
        root = s.declare(call(44, 4, a(args, 1), a(args, 3)), "Find the requested table.")
        s.require(op("less", c(0), v(root)), state, "bounds_exception")
        return call(43, operation, a(args, 0), a(args, 2), v(root), a(args, 4), *(a(args, i) for i in range(5, 9)),
                    v(bitmap), a(args, 9), a(args, 10), a(args, 11)), s.position

    g.function(15, ("int64",) * 12, "int64",
               "Scan checked directory-backed records into a bounded batch.", scan_records)

    function = g.node(K.EXTERNAL_FUNCTION, "Call source library 43:19.")
    prototype, definitions = g.prototype(("int64",) * 12, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 43,
                      "external_id": 19, "source": 0, "bundle_version": None})
    imports[(43, 19)] = function, definitions
    g.function(16, ("int64",) * 12, "int64",
               "Scan checked directory-backed records in descending key order.",
               lambda block, args: scan_records(block, args, 19))
    document = g.document()
    document["metadata"][0]["library_id"] = 45
    return document


if __name__ == "__main__":
    print_document(build())
