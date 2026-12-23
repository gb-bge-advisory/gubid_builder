"""Generate a restricted graph-node store over a bitmap-backed value tree."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, PAGE_SIZE, print_document
from scripts.generate_record_page import HEADER as RECORD_HEADER, SLOT
from scripts.generate_value_envelope import HEADER as VALUE_HEADER


MAX_INLINE = PAGE_SIZE - RECORD_HEADER - SLOT - 8 - VALUE_HEADER


def build(edge=False, constant=None):
    if edge and constant is not None or constant not in (None, "integer", "text", "bytes", "metadata", "export", "import"):
        raise ValueError("Invalid store type")
    constant_codec = {"integer": 2, "text": 4, "bytes": 8}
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
        (13, ((2, 2), (3, 2), (4, 4))), (14, ((3, 2),)), (18, ((4, 3), (9, 1))),
        (23, ((3, 1),)),
        (24, ((37, 8), (38, 8), (39, 8), (40, 10), (42, 9), (48, 18), (50, 10), (52, 18))),
        (36, ((2, 1),)) if constant == "metadata" else
        (39, ((2 if constant == "export" else 6, 1),)) if constant in ("export", "import") else
        (32, ((constant_codec[constant], 1),)) if constant else
        (27, ((7, 1), (8, 1)) if edge else ((13, 1),)),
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

    def different(left, right):
        return eq(eq(left, right), c(0))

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
        handles = (a(args, 0), v(cache), *(a(args, index) for index in positions))
        for position, first in enumerate(handles):
            for second in handles[position + 1:]:
                s.require(different(first, second), state, "bounds_exception")

    def present(s, args, positions, state):
        s.require(op("less", c(0), a(args, 1)), state, "numeric_range_exception")
        if constant == "metadata":
            s.require(eq(a(args, 1), c(1)), state, "numeric_range_exception")
        next_key = s.declare(call(24, 37, a(args, 0), op("subtract", a(args, 1), c(1)),
                                  *(a(args, index) for index in positions)),
                             "Find the requested node ID.")
        return eq(v(next_key), a(args, 1))

    def validate_record(s, args, record_index, state):
        if constant == "metadata":
            s.edge(call(36, 2, a(args, record_index)))
        elif constant in ("export", "import"):
            s.edge(call(39, 2 if constant == "export" else 6, a(args, record_index)))
        elif constant:
            s.edge(call(32, constant_codec[constant], a(args, record_index)))
        elif edge:
            s.edge(call(27, 7, a(args, record_index)))
            s.require(eq(call(27, 8, a(args, record_index)), a(args, 1)), state, "binary_format_exception")
        else:
            s.edge(call(27, 13, a(args, record_index)))

    def exists(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID.")
        isolate(s, args, (2, 3, 4, 5, 7), state)
        return present(s, args, (2, 3, 4, 5, 6, 7), state), s.position

    g.function(3, ("int64",) * 8, "int64", "Check whether a positive node ID is present.", exists)

    def insert(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the node and reject duplicate IDs.")
        isolate(s, args, (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14), state)
        validate_record(s, args, 2, state)
        duplicate = present(s, args, (3, 4, 5, 6, 10, 11), state)
        s.require(eq(duplicate, c(0)), state, "bounds_exception")
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the checked node record.")
        result = s.declare(c(0), "Report whether the insertion was staged.")
        inline, external = s.branch(le(v(length), c(MAX_INLINE)))

        def stage(branch, operation, envelope_size):
            envelope = branch.declare(g.native_call(6, 10, envelope_size), "Allocate the envelope buffer.")
            body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            outcome = body.declare(call(24, operation, a(args, 0), a(args, 1), a(args, 2), c(0), v(length),
                                        *(a(args, index) for index in range(3, 10)), v(envelope),
                                        *(a(args, index) for index in range(10, 15))),
                                   "Stage a node value in place or with a split.")
            success, _ = body.branch(le(c(0) if operation == 48 else c(1), v(outcome)))
            success.edge(g.assign(result, c(1)))
            cleanup.edge(g.native_call(6, 17, v(envelope)))
            branch.edge(g.call(BUILTINS["scoped_cleanup"],
                               (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                               (body.block, cleanup.block)))

        stage(inline, 48, op("add", c(VALUE_HEADER), v(length)))
        stage(external, 52, c(VALUE_HEADER))
        return v(result), s.position

    insert_fn, insert_args = g.function(
        1, ("int64",) * 15, "int64", "Insert a checked node in a bitmap-backed tree.", insert)

    def read(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID and output buffer.")
        isolate(s, args, (2, 3, 4, 5, 6, 8), state)
        found = present(s, args, (2, 3, 4, 5, 7, 8), state)
        result = s.declare(c(0), "Return zero when the node is absent.")
        exists, _ = s.branch(found)
        length = exists.declare(call(24, 39, a(args, 0), a(args, 1), *(a(args, i) for i in (2, 3, 4, 5, 7, 8))),
                                "Measure the stored record.")
        exists.require(eq(g.native_call(6, 11, a(args, 6)), v(length)), state, "bounds_exception")
        exists.edge(call(24, 40, a(args, 0), a(args, 1), *(a(args, i) for i in (2, 3, 4, 5)),
                         a(args, 6), c(0), a(args, 7), a(args, 8)))
        validate_record(exists, args, 6, state)
        exists.edge(g.assign(result, v(length)))
        return v(result), s.position

    g.function(2, ("int64",) * 9, "int64", "Read a checked node into an exactly sized buffer.", read)

    def delete(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID.")
        isolate(s, args, (2, 3, 4, 5, 6, 7, 9), state)
        found = present(s, args, (2, 3, 5, 6, 8, 9), state)
        result = s.declare(c(0), "Return zero when no node was present.")
        exists, _ = s.branch(found)
        child = exists.declare(call(14, 3, a(args, 2), a(args, 1)), "Locate the leaf.")
        exists.edge(call(18, 4, a(args, 0), v(child), a(args, 3)))
        exists.require(le(c(0), call(13, 2, a(args, 3), a(args, 1))), state, "binary_format_exception")
        length = exists.declare(call(13, 3, a(args, 3), a(args, 1)), "Measure the stored envelope.")
        envelope = exists.declare(g.native_call(6, 10, v(length)), "Allocate the envelope buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(13, 4, a(args, 3), a(args, 1), v(envelope), c(0)))
        kind = body.declare(call(23, 3, v(envelope)), "Determine the storage kind.")
        inline, external = body.branch(eq(v(kind), c(0)))
        inline.edge(call(24, 50, *(a(args, i) for i in range(10))))
        external.edge(call(24, 42, *(a(args, i) for i in (0, 1, 2, 3, 5, 6, 7, 8, 9))))
        body.edge(g.assign(result, c(1)))
        cleanup.edge(g.native_call(6, 17, v(envelope)))
        exists.edge(g.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body.block, cleanup.block)))
        return v(result), s.position

    delete_fn, delete_args = g.function(
        4, ("int64",) * 10, "int64", "Delete a node and reclaim any overflow chain.", delete)

    def replace(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Validate the replacement and all buffer identities.")
        isolate(s, args, (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14), state)
        validate_record(s, args, 2, state)
        found = present(s, args, (3, 4, 5, 6, 10, 11), state)
        s.require(found, state, "bounds_exception")
        size = s.declare(g.native_call(6, 11, a(args, 0)), "Measure the write set.")
        backup = s.declare(g.native_call(6, 10, v(size)), "Allocate a private working copy.")
        result = s.declare(c(0), "Return zero when free pages are insufficient.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), c(0), v(backup), c(0), v(size)))
        body.edge(g.call(delete_fn, delete_args,
                         (v(backup), *(a(args, index) for index in (1, 3, 4, 8, 5, 6, 9, 10, 11)))))
        staged = body.declare(g.call(insert_fn, insert_args,
                                     (v(backup), *(a(args, index) for index in range(1, 15)))),
                              "Stage the new node in the private copy.")
        success, _ = body.branch(eq(v(staged), c(1)))
        success.edge(g.native_call(6, 15, v(backup), c(0), a(args, 0), c(0), v(size)))
        success.edge(g.assign(result, c(1)))
        cleanup.edge(g.native_call(6, 17, v(backup)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, cleanup.block)))
        return v(result), s.position

    g.function(5, ("int64",) * 15, "int64",
               "Atomically replace a checked node using reclaimed and free pages.", replace)

    def size(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the node ID and work buffers.")
        isolate(s, args, (2, 3, 4, 5, 7), state)
        found = present(s, args, (2, 3, 4, 5, 6, 7), state)
        result = s.declare(c(0), "Return zero when the node is absent.")
        exists, _ = s.branch(found)
        exists.edge(g.assign(result, call(24, 39, *(a(args, index) for index in range(8)))))
        return v(result), s.position

    g.function(6, ("int64",) * 8, "int64", "Measure a stored node record, or return zero if absent.", size)

    def bound(block, args, operation):
        s = Steps(block)
        return call(24, operation, *(a(args, index) for index in range(8))), s.position

    g.function(7, ("int64",) * 8, "int64", "Find the least node ID greater than a bound.",
               lambda block, args: bound(block, args, 37))
    g.function(8, ("int64",) * 8, "int64", "Find the greatest node ID at or below a bound.",
               lambda block, args: bound(block, args, 38))

    def validate_store(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the store and work-buffer identities.")
        isolate(s, args, (1, 2, 3, 4, 6), state)
        bound = s.declare(c(0), "Visit records in ascending ID order.")
        count = s.declare(c(0), "Count validated records.")
        key = s.declare(call(24, 37, a(args, 0), v(bound), *(a(args, index) for index in range(1, 7))),
                        "Find the first record.")
        scan = s.loop(op("less", c(0), v(key)))
        if constant == "metadata":
            scan.require(eq(v(key), c(1)), state, "binary_format_exception")
        length = scan.declare(call(24, 39, a(args, 0), v(key), *(a(args, index) for index in range(1, 7))),
                              "Measure the record.")
        record = scan.declare(g.native_call(6, 10, v(length)), "Allocate the exact record buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(24, 40, a(args, 0), v(key), *(a(args, index) for index in range(1, 5)),
                       v(record), c(0), a(args, 5), a(args, 6)))
        if constant == "metadata":
            body.edge(call(36, 2, v(record)))
        elif constant in ("export", "import"):
            body.edge(call(39, 2 if constant == "export" else 6, v(record)))
        elif constant:
            body.edge(call(32, constant_codec[constant], v(record)))
        elif edge:
            body.edge(call(27, 7, v(record)))
            body.require(eq(call(27, 8, v(record)), v(key)), state, "binary_format_exception")
        else:
            body.edge(call(27, 13, v(record)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        scan.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (body.block, cleanup.block)))
        scan.edge(g.assign(count, op("add", v(count), c(1))))
        scan.edge(g.assign(bound, v(key)))
        scan.edge(g.assign(key, call(24, 37, a(args, 0), v(bound),
                                     *(a(args, index) for index in range(1, 7)))))
        return v(count), s.position

    g.function(9, ("int64",) * 7, "int64", "Validate every node record and return its count.", validate_store)
    document = g.document()
    document["metadata"][0]["library_id"] = (
        33 if constant == "integer" else 34 if constant == "text" else 55 if constant == "bytes" else
        37 if constant == "metadata" else 40 if constant == "export" else
        41 if constant == "import" else 30 if edge else 29)
    if edge or constant:
        noun = (constant if constant in ("metadata", "export", "import") else
                f"{constant} constant" if constant else "edge")
        for node in document["raw_nodes"]:
            node["intention"] = node["intention"].replace("node", noun).replace("Node", noun.capitalize())
    return document


if __name__ == "__main__":
    print_document(build())
