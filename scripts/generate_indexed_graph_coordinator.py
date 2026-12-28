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

    phase_function, phase_arguments = g.function(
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

    for library, operation, count in ((9, 14, 2), (77, 23, 13), (77, 33, 36)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def stage_index_differences(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view, limits and distinct caller buffers.")
        for index in (5, 6, 7):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 1), a(args, 2)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (3, 4, 8, 10)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        total = s.declare(c(0), "Count all outgoing and incoming changes.")

        def count_changes(steps, empty):
            steps.edge(call(77, 23, a(args, 3), a(args, 4), a(args, 5), c(0), a(args, 10), *empty))
            counts = [steps.declare(call(9, 14, a(args, 10), c(index * 8)), "Read a bounded key count.")
                      for index in range(4)]
            for count in counts:
                steps.require(op("equal", op("less", c((2**63 - 1) // 32), v(count)), c(0)), state)
                steps.edge(g.assign(total, op("add", v(total), v(count))))
            lengths = (24, 24, 32, 32)
            sizes = tuple(op("multiply", v(count), c(length))
                          for count, length in zip(counts, lengths))

            def collect(body, buffers):
                outputs, workspaces = buffers[:4], buffers[4:]
                body.edge(call(77, 23, a(args, 3), a(args, 4), a(args, 5), c(1),
                               a(args, 10), *outputs, *workspaces))
                for index, count in enumerate(counts):
                    body.require(op("equal", call(9, 14, a(args, 10), c(index * 8)), v(count)), state)
                nonempty, empty_branch = Steps(g.node(K.BLOCK)), g.node(K.BLOCK)

                def stage(inner, work):
                    actual = inner.declare(call(77, 33, a(args, 0), a(args, 1), a(args, 2), *outputs,
                                                v(total), a(args, 6), a(args, 7), *work[:14],
                                                a(args, 8), work[14], a(args, 9), *work[15:]),
                                           "Stage both split-capable adjacency batches.")
                    inner.require(op("equal", v(actual), v(total)), state)

                scoped_buffers(nonempty, tuple(c(size) for size in
                    (4096, 4096, 24, 24, 24, 24, 32, 32, 32, 32, 16, 8192, 8, 4096,
                     32, 4096, 24, 32, 4096, 4096, 8, 4096, 0, 4096)), stage)
                body.edge(g.branch(op("less", c(0), v(total)), nonempty.block, empty_branch))

            scoped_buffers(steps, (*sizes, *sizes), collect)

        scoped_buffers(s, tuple(c(0) for _ in range(8)), count_changes)
        return v(total), s.position

    index_function, index_arguments = g.function(
        2, ("int64",) * 11, "int64", "Stage sorted primary-edge differences in both adjacency indexes.",
        stage_index_differences,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Distinct ordered primary-edge pair stream before graph phases.",
                              "Distinct ordered primary-edge pair stream after graph phases.",
                              "Nonnegative maximum pair count for each stream.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged pages.",
                              "Distinct validated bitmap descriptor sequence.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of staged index edits. Caller validates ownership, complete reservations, "
                          "graph semantics and initial/final index parity and discards the private set and "
                          "outputs on failure; no publication or resize."),
        return_argument_intention="Number of successfully staged adjacency key edits.")

    def collect_initial_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and exact output size.")
        s.require(op("equal", op("less", a(args, 2), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1), a(args, 3))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the pair output.")
        s.require(op("equal", op("remainder", v(length), c(56)), c(0)), state)
        count = s.declare(op("divide", v(length), c(56)), "Count the exact output capacity.")
        s.require(op("equal", op("less", a(args, 2), v(count)), c(0)), state)
        s.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]

        def collect(steps, work):
            actual = steps.declare(call(77, 19, a(args, 0), *(v(root) for root in roots),
                                        a(args, 2), c(1), *work[:3], a(args, 3), *work[3:]),
                                   "Collect the ordered adjacency key pairs.")
            steps.require(op("equal", v(actual), v(count)), state)

        scoped_buffers(s, (op("multiply", v(count), c(72)), op("multiply", v(count), c(40)),
                           op("multiply", v(count), c(40)),
                           *(c(size) for size in (4096, 4096, 4096, 32, 88, 56, 24, 32))), collect)
        return v(count), s.position

    pair_function, pair_arguments = g.function(
        3, ("int64",) * 4, "int64", "Collect bounded primary-edge adjacency key pairs.",
        collect_initial_pairs,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.",
                              "Nonnegative maximum number of scanned edges.",
                              "Distinct exact 56-byte-per-edge ordered pair output."),
        result_intention=("Number of scanned edges. Caller validates ownership, complete reservations and "
                          "graph/index parity and discards outputs on failure; no mutations or publication."),
        return_argument_intention="Number of collected primary-edge pairs.")

    def stage_with_pair_snapshots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 24), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 25, 26)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 24), a(args, 25))))
        return g.call(phase_function, phase_arguments,
                      (*(a(args, index) for index in range(25)), a(args, 26))), s.position

    g.function(
        4, ("int64",) * 27, "int64", "Collect edge pairs before and after the graph phases.",
        stage_with_pair_snapshots,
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
                              "Distinct exact 56-byte-per-edge pre-phase pair output.",
                              "Distinct exact 56-byte-per-edge post-phase pair output."),
        result_intention=("Number of graph operations. The caller validates ownership, complete reservations "
                          "and graph/index parity and discards the private set and outputs after failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:8.")
    prototype, definitions = g.prototype(("int64",) * 26, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 8,
                      "source": 0, "bundle_version": None})
    imports[79, 8] = function, definitions

    def stage_overflow_with_pair_snapshots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 26), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12, 13, 16, 25, 27, 28)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 26), a(args, 27))))
        staged = s.declare(call(79, 8, *(a(args, index) for index in range(26))),
                           "Stage overflow-aware graph phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 26), a(args, 28))))
        return v(staged), s.position

    g.function(
        5, ("int64",) * 29, "int64", "Collect pair snapshots around overflow-aware graph phases.",
        stage_overflow_with_pair_snapshots,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct packed graph update stream.",
                              "Distinct packed graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
                              "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
                              "Zero or one to retire removed overflow chains.",
                              "Nonnegative update-target compaction limit.", "Nonnegative creation split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative edge scan limit.",
                              "Distinct exact 56-byte-per-edge pre-phase pair output.",
                              "Distinct exact 56-byte-per-edge post-phase pair output."),
        result_intention=("Number of graph operations. Update/removal leaf splitting is unsupported. "
                          "Caller validates ownership, complete reservations and graph/index parity and "
                          "discards the private set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:21.")
    prototype, definitions = g.prototype(("int64",) * 25, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 21,
                      "source": 0, "bundle_version": None})
    imports[79, 21] = function, definitions

    def stage_split_reclaim_with_pair_snapshots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 25), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 26, 27)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 25), a(args, 26))))
        staged = s.declare(call(79, 21, *(a(args, index) for index in range(25))),
                           "Stage split graph phases and reclaim removed overflow chains.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 25), a(args, 27))))
        return v(staged), s.position

    g.function(
        6, ("int64",) * 28, "int64",
        "Collect pair snapshots around split graph phases with removed-overflow reclamation.",
        stage_split_reclaim_with_pair_snapshots,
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
                              "Distinct 16-byte creation counts output.", "Nonnegative retired overflow-page limit.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Updates require inline old and new records. Caller "
                          "validates ownership, complete reservations and graph/index parity and discards "
                          "the private set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:26.")
    prototype, definitions = g.prototype(("int64",) * 25, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 26,
                      "source": 0, "bundle_version": None})
    imports[79, 26] = function, definitions

    def stage_split_overflow_with_pair_snapshots(block, args, *, operation=26):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 25), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 13, 14, 17, 21, 26, 27)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 25), a(args, 26))))
        staged = s.declare(call(79, operation, *(a(args, index) for index in range(25))),
                           "Stage split graph phases with selected overflow modes.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 25), a(args, 27))))
        return v(staged), s.position

    g.function(
        7, ("int64",) * 28, "int64",
        "Collect pair snapshots around split graph phases with constant overflow.",
        stage_split_overflow_with_pair_snapshots,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node family zero.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Distinct 16-byte creation counts output.",
                              "Nonnegative update/removal overflow-page limit.",
                              "Constant overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Node updates must be inline; constant updates cannot split. "
                          "Caller validates ownership, complete reservations and graph/index parity and discards "
                          "the private set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:32.")
    prototype, definitions = g.prototype(("int64",) * 25, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 32,
                      "source": 0, "bundle_version": None})
    imports[79, 32] = function, definitions
    g.function(
        8, ("int64",) * 28, "int64",
        "Collect pair snapshots around split graph phases with old-node overflow reclamation.",
        lambda block, args: stage_split_overflow_with_pair_snapshots(block, args, operation=32),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node family zero.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Distinct 16-byte creation counts output.",
                              "Nonnegative update/removal overflow-page limit.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. New node updates must be inline; modes two and three "
                          "reclaim old node overflow. Constant updates cannot split. Caller validates ownership, "
                          "complete reservations and graph/index parity and discards the private set and "
                          "outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:38.")
    prototype, definitions = g.prototype(("int64",) * 25, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 38,
                      "source": 0, "bundle_version": None})
    imports[79, 38] = function, definitions
    g.function(
        9, ("int64",) * 28, "int64",
        "Collect pair snapshots around split graph phases with node overflow allocation.",
        lambda block, args: stage_split_overflow_with_pair_snapshots(block, args, operation=38),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node family zero.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Distinct 16-byte creation counts output.",
                              "Nonnegative update/removal overflow-page limit.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Node updates may split; the update mode controls node "
                          "and constant overflow allocation and reclamation. Constant updates cannot split. "
                          "Caller validates ownership, complete reservations and graph/index parity and discards "
                          "the private set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:46.")
    prototype, definitions = g.prototype(("int64",) * 27, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 46,
                      "source": 0, "bundle_version": None})
    imports[79, 46] = function, definitions

    def stage_joint_overflow_with_pair_snapshots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 27), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 28, 29)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 27), a(args, 28))))
        staged = s.declare(call(79, 46, *(a(args, index) for index in range(27))),
                           "Stage joint split graph phases with selected overflow modes.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 27), a(args, 29))))
        return v(staged), s.position

    g.function(
        10, ("int64",) * 30, "int64",
        "Collect pair snapshots around joint split graph phases with overflow modes.",
        stage_joint_overflow_with_pair_snapshots,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.",
                              "Nonnegative update/removal overflow-page limit.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Node and constant updates may split; the update mode "
                          "controls overflow allocation and reclamation. Caller validates ownership, complete "
                          "reservations and graph/index parity and discards the private set and outputs after "
                          "failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:48.")
    prototype, definitions = g.prototype(("int64",) * 29, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 48,
                      "source": 0, "bundle_version": None})
    imports[79, 48] = function, definitions

    def stage_graph_bindings_with_pair_snapshots(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 29), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 30, 31)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 29), a(args, 30))))
        staged = s.declare(call(79, 48, *(a(args, index) for index in range(29))),
                           "Stage graph phases followed by binding inserts.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 29), a(args, 31))))
        return v(staged), s.position

    g.function(
        11, ("int64",) * 32, "int64",
        "Collect pair snapshots around graph phases and binding inserts.",
        stage_graph_bindings_with_pair_snapshots,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations and binding inserts. Caller validates ownership, complete "
                          "reservations and graph/index parity and discards private drafts and outputs on failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:57.")
    prototype, definitions = g.prototype(("int64",) * 35, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 57,
                      "source": 0, "bundle_version": None})
    imports[79, 57] = function, definitions

    def stage_logical_graph_bindings_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 35), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 36, 37)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 35), a(args, 36))))
        staged = s.declare(call(79, 57, *(a(args, index) for index in range(35))),
                           "Stage logical graph phases and binding inserts.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 35), a(args, 37))))
        return v(staged), s.position

    g.function(
        12, ("int64",) * 38, "int64",
        "Collect pair snapshots around logical graph phases and binding inserts.",
        stage_logical_graph_bindings_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits.", "Distinct logical edge creation stream.",
                              "Exact physical creation-stream size in bytes.", "Nonnegative logical node limit.",
                              "Nonnegative node record bytes, excluding frame headers.",
                              "Nonnegative logical edge limit.", "Nonnegative edge record bytes, excluding headers.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations and binding inserts. Caller validates ownership, complete "
                          "reservations and graph/index parity and discards private drafts and outputs on failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:60.")
    prototype, definitions = g.prototype(("int64",) * 30, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 60,
                      "source": 0, "bundle_version": None})
    imports[79, 60] = function, definitions

    def stage_sized_graph_bindings_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 30), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 31, 32)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 30), a(args, 31))))
        staged = s.declare(call(79, 60, *(a(args, index) for index in range(30))),
                           "Stage self-sized logical graph phases and binding inserts.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 30), a(args, 32))))
        return v(staged), s.position

    g.function(
        13, ("int64",) * 33, "int64",
        "Collect pair snapshots around self-sized graph phases and binding inserts.",
        stage_sized_graph_bindings_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits.", "Distinct logical edge creation stream.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations and binding inserts. Caller validates ownership, complete "
                          "reservations and graph/index parity and discards private drafts and outputs on failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:61.")
    prototype, definitions = g.prototype(("int64",) * 28, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 61,
                      "source": 0, "bundle_version": None})
    imports[79, 61] = function, definitions

    def stage_sized_joint_phases_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 28), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 30)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 28), a(args, 29))))
        staged = s.declare(call(79, 61, *(a(args, index) for index in range(28))),
                           "Stage self-sized logical graph phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 28), a(args, 30))))
        return v(staged), s.position

    g.function(
        14, ("int64",) * 31, "int64", "Collect pair snapshots around self-sized joint graph phases.",
        stage_sized_joint_phases_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Caller validates ownership, complete reservations and "
                          "graph/index parity and discards private drafts and outputs on failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:62.")
    prototype, definitions = g.prototype(("int64",) * 26, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 62,
                      "source": 0, "bundle_version": None})
    imports[79, 62] = function, definitions

    def stage_sized_node_phases_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 26), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 13, 14, 17, 21, 25, 27, 28)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 26), a(args, 27))))
        staged = s.declare(call(79, 62, *(a(args, index) for index in range(26))),
                           "Stage self-sized logical node graph phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 26), a(args, 28))))
        return v(staged), s.position

    g.function(
        15, ("int64",) * 29, "int64", "Collect pair snapshots around self-sized node graph phases.",
        stage_sized_node_phases_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node updates.", "Distinct graph removal stream.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
                              "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
                              "Distinct validated bitmap sequence.", "Nonnegative creation overflow-page limit.",
                              "Nonnegative creation split limit.", "Nonnegative node update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Caller validates ownership, complete reservations and "
                          "graph/index parity and discards private drafts and outputs on failure; "
                          "no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:63.")
    prototype, definitions = g.prototype(("int64",) * 27, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 63,
                      "source": 0, "bundle_version": None})
    imports[79, 63] = function, definitions

    def stage_sized_phases_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 27), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 12, 13, 16, 25, 26, 28, 29)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 27), a(args, 28))))
        staged = s.declare(call(79, 63, *(a(args, index) for index in range(27))),
                           "Stage self-sized logical graph phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 27), a(args, 29))))
        return v(staged), s.position

    g.function(
        16, ("int64",) * 30, "int64", "Collect pair snapshots around self-sized graph phases.",
        stage_sized_phases_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct packed graph update stream.",
                              "Distinct packed graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
                              "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
                              "Zero or one to retire removed overflow chains.",
                              "Nonnegative update-target compaction limit.", "Nonnegative creation split limit.",
                              "Distinct 16-byte creation counts output.", "Distinct logical edge creation stream.",
                              "Nonnegative edge scan limit.", "Distinct exact pre-phase pair output.",
                              "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations. Update/removal leaf splitting is unsupported. "
                          "Caller validates ownership, complete reservations and graph/index parity and "
                          "discards the private set and outputs after failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:65.")
    prototype, definitions = g.prototype(("int64",) * 30, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 65,
                      "source": 0, "bundle_version": None})
    imports[79, 65] = function, definitions

    def stage_logical_graph_bindings_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 30), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 31, 32)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 30), a(args, 31))))
        staged = s.declare(call(79, 65, *(a(args, index) for index in range(30))),
                           "Stage self-sized graph and logical binding phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 30), a(args, 32))))
        return v(staged), s.position

    g.function(
        17, ("int64",) * 33, "int64",
        "Collect pair snapshots around graph and logical binding phases.",
        stage_logical_graph_bindings_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct 48-byte logical binding fields.", "Nonnegative maximum binding leaf splits.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, ownership, reservations and graph/index parity and discards private drafts "
                          "and outputs on failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 79:68.")
    prototype, definitions = g.prototype(("int64",) * 32, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 68,
                      "source": 0, "bundle_version": None})
    imports[79, 68] = function, definitions

    def stage_mixed_graph_bindings_with_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(op("equal", op("less", a(args, 32), c(0)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 30, 31, 33, 34)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 32), a(args, 33))))
        staged = s.declare(call(79, 68, *(a(args, index) for index in range(32))),
                           "Stage self-sized graph and mixed binding phases.")
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 32), a(args, 34))))
        return v(staged), s.position

    mixed_function, mixed_arguments = g.function(
        18, ("int64",) * 35, "int64",
        "Collect pair snapshots around graph and mixed binding phases.",
        stage_mixed_graph_bindings_with_pairs,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct 48-byte logical binding fields.", "Nonnegative maximum binding leaf splits.",
                              "Distinct logical edge creation stream.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, ownership, reservations and graph/index parity and discards private drafts "
                          "and outputs on failure; no index edits or publication."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    def stage_mixed_graph_bindings_and_indexes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 30, 31, 33, 34, 40)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        staged = s.declare(g.call(mixed_function, mixed_arguments, tuple(a(args, index) for index in range(35))),
                           "Stage graph and mixed binding phases with edge pair snapshots.")
        s.edge(g.call(index_function, index_arguments,
                      (a(args, 0), a(args, 35), a(args, 36), a(args, 33), a(args, 34),
                       a(args, 32), a(args, 37), a(args, 38), a(args, 18), a(args, 39), a(args, 40))))
        return v(staged), s.position

    g.function(
        19, ("int64",) * 41, "int64", "Stage mixed graph-binding phases and both adjacency indexes.",
        stage_mixed_graph_bindings_and_indexes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct 48-byte logical binding fields.", "Nonnegative maximum binding leaf splits.",
                              "Distinct logical edge creation stream.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan.", "Nonnegative edge scan limit.",
                              "Distinct exact pre-phase pair output.", "Distinct exact post-phase pair output.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, graph semantics, ownership, reservations and initial/final index parity "
                          "and discards private drafts and outputs on failure; no publication or resize."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    def stage_mixed_graph_with_sized_indexes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        for index in (32, 35, 36):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 33), a(args, 34)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 30, 31, 38)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        staged = s.declare(c(0), "Count staged graph operations and binding inserts.")

        def count_edges(steps):
            count = steps.declare(c(0), "Count edges in the stable draft view.")

            def scan(inner, work):
                inner.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                                a(args, 32), c(0), *work[:4], *work[4:])))
                inner.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

            scoped_buffers(steps, tuple(c(size) for size in
                           (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)
            return v(count)

        before_count = count_edges(s)

        def before_phase(steps, before):
            steps.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 32), before[0])))
            steps.edge(g.assign(staged, call(79, 68, *(a(args, index) for index in range(32)))))
            after_count = count_edges(steps)

            def after_phase(inner, after):
                inner.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 32), after[0])))
                inner.edge(g.call(index_function, index_arguments,
                                  (a(args, 0), a(args, 33), a(args, 34), before[0], after[0], a(args, 32),
                                   a(args, 35), a(args, 36), a(args, 18), a(args, 37), a(args, 38))))

            scoped_buffers(steps, (op("multiply", after_count, c(56)),), after_phase)

        scoped_buffers(s, (op("multiply", before_count, c(56)),), before_phase)
        return v(staged), s.position

    sized_mixed_function, sized_mixed_arguments = g.function(
        20, ("int64",) * 39, "int64", "Stage mixed graph-binding phases and self-sized index edits.",
        stage_mixed_graph_with_sized_indexes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct 48-byte logical binding fields.", "Nonnegative maximum binding leaf splits.",
                              "Distinct logical edge creation stream.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, graph semantics, ownership, reservations and initial/final index parity "
                          "and discards private drafts and outputs on failure; no publication or resize."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")

    def stage_joint_graph_with_sized_indexes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        for index in (28, 31, 32):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 29), a(args, 30)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 34)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        staged = s.declare(c(0), "Count staged graph operations.")

        def count_edges(steps):
            count = steps.declare(c(0), "Count edges in the stable draft view.")

            def scan(inner, work):
                inner.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                                a(args, 28), c(0), *work[:4], *work[4:])))
                inner.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

            scoped_buffers(steps, tuple(c(size) for size in
                           (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)
            return v(count)

        before_count = count_edges(s)

        def before_phase(steps, before):
            steps.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 28), before[0])))
            steps.edge(g.assign(staged, call(79, 61, *(a(args, index) for index in range(28)))))
            after_count = count_edges(steps)

            def after_phase(inner, after):
                inner.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 28), after[0])))
                inner.edge(g.call(index_function, index_arguments,
                                  (a(args, 0), a(args, 29), a(args, 30), before[0], after[0], a(args, 28),
                                   a(args, 31), a(args, 32), a(args, 18), a(args, 33), a(args, 34))))

            scoped_buffers(steps, (op("multiply", after_count, c(56)),), after_phase)

        scoped_buffers(s, (op("multiply", before_count, c(56)),), before_phase)
        return v(staged), s.position

    sized_joint_function, sized_joint_arguments = g.function(
        21, ("int64",) * 35, "int64", "Stage joint graph phases and self-sized index edits.",
        stage_joint_graph_with_sized_indexes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Caller validates graph semantics, ownership, reservations "
                          "and initial/final index parity and discards private drafts and outputs on failure; "
                          "no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")

    def stage_graph_with_sized_indexes(block, args, operation, graph_count, sequence_index, handle_indexes):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        for index in (graph_count, graph_count + 3, graph_count + 4):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, graph_count + 1), a(args, graph_count + 2)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (*handle_indexes, graph_count + 6)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        staged = s.declare(c(0), "Count staged graph operations.")

        def count_edges(steps):
            count = steps.declare(c(0), "Count edges in the stable draft view.")

            def scan(inner, work):
                inner.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                                a(args, graph_count), c(0), *work[:4], *work[4:])))
                inner.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

            scoped_buffers(steps, tuple(c(size) for size in
                           (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)
            return v(count)

        before_count = count_edges(s)

        def before_phase(steps, before):
            steps.edge(g.call(pair_function, pair_arguments,
                              (a(args, 0), a(args, 1), a(args, graph_count), before[0])))
            steps.edge(g.assign(staged, call(79, operation, *(a(args, index) for index in range(graph_count)))))
            after_count = count_edges(steps)

            def after_phase(inner, after):
                inner.edge(g.call(pair_function, pair_arguments,
                                  (a(args, 0), a(args, 1), a(args, graph_count), after[0])))
                inner.edge(g.call(index_function, index_arguments,
                                  (a(args, 0), a(args, graph_count + 1), a(args, graph_count + 2), before[0],
                                   after[0], a(args, graph_count), a(args, graph_count + 3),
                                   a(args, graph_count + 4), a(args, sequence_index), a(args, graph_count + 5),
                                   a(args, graph_count + 6))))

            scoped_buffers(steps, (op("multiply", after_count, c(56)),), after_phase)

        scoped_buffers(s, (op("multiply", before_count, c(56)),), before_phase)
        return v(staged), s.position

    sized_node_function, sized_node_arguments = g.function(
        22, ("int64",) * 33, "int64", "Stage node-split graph phases and self-sized index edits.",
        lambda block, args: stage_graph_with_sized_indexes(
            block, args, 62, 26, 17, (1, 3, 4, 5, 6, 13, 14, 17, 21, 25)),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node updates.", "Distinct graph removal stream.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged graph pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
                              "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
                              "Distinct validated bitmap sequence.", "Nonnegative creation overflow-page limit.",
                              "Nonnegative creation split limit.", "Nonnegative node update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Caller validates graph semantics, ownership, reservations "
                          "and initial/final index parity and discards private drafts and outputs on failure; "
                          "no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")

    sized_unsplit_function, sized_unsplit_arguments = g.function(
        23, ("int64",) * 34, "int64", "Stage unsplit-update graph phases and self-sized index edits.",
        lambda block, args: stage_graph_with_sized_indexes(
            block, args, 63, 27, 16, (1, 3, 4, 5, 12, 13, 16, 25, 26)),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct packed graph update stream.",
                              "Distinct packed graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
                              "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
                              "Zero or one to retire removed overflow chains.",
                              "Nonnegative update-target compaction limit.", "Nonnegative creation split limit.",
                              "Distinct 16-byte creation counts output.", "Distinct logical edge creation stream.",
                              "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
                              "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged index pages.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Update/removal leaf splitting is unsupported. Caller "
                          "validates graph semantics, ownership, reservations and initial/final index parity and "
                          "discards private drafts and outputs on failure; no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")

    for library, operation, count in ((70, 8, 1), (77, 34, 8), (7, 1, 1), (7, 10, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library, operation] = function, definitions

    def stage_graph_with_directory(block, args, function, function_arguments, count, sequence_index, limit_index):
        s = Steps(block)
        state = s.declare(c(0), "Check the directory limits and collect its descriptors.")
        for index in (sequence_index, limit_index):
            s.require(op("less", c(0), a(args, index)), state)
        result = s.declare(c(0), "Count staged graph operations and binding inserts.")
        first = s.declare(call(70, 8, a(args, 1)), "Locate the bitmap directory.")

        def measure(steps, scratch):
            summary, empty_pages, empty_ranges = scratch
            page_count = steps.declare(call(77, 34, a(args, 0), v(first), a(args, sequence_index),
                                            a(args, limit_index),
                                            c(0), summary, empty_pages, empty_ranges),
                                       "Count bitmap directory pages.")
            ranges = steps.declare(call(9, 14, summary, c(8)), "Count bitmap descriptors.")
            steps.require(op("equal", call(9, 14, summary, c(0)), v(page_count)), state)
            steps.require(op("equal", op("less", c((2**63 - 1) // 8), v(page_count)), c(0)), state)
            steps.require(op("equal", op("less", c((2**63 - 1) // 32), v(ranges)), c(0)), state)

            def collect(body, outputs):
                pages, sequence = outputs
                actual = body.declare(call(77, 34, a(args, 0), v(first), a(args, sequence_index),
                                           a(args, limit_index),
                                           c(1), summary, pages, sequence), "Collect bitmap descriptors.")
                body.require(op("equal", v(actual), v(page_count)), state)
                body.require(op("equal", call(9, 14, summary, c(0)), v(page_count)), state)
                body.require(op("equal", call(9, 14, summary, c(8)), v(ranges)), state)
                vector = body.declare(call(7, 1, v(ranges)), "Allocate the bitmap descriptor-ID vector.")
                inner, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
                inner.edge(g.assign(result, g.call(
                    function, function_arguments,
                    tuple(sequence if index == sequence_index else v(vector) if index == limit_index else a(args, index)
                          for index in range(count)))))
                release.edge(call(7, 10, v(vector)))
                body.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (inner.block, release.block)))

            scoped_buffers(steps, (op("multiply", v(page_count), c(8)),
                                   op("multiply", v(ranges), c(32))), collect)

        scoped_buffers(s, (c(16), c(0), c(0)), measure)
        return v(result), s.position

    g.function(
        24, ("int64",) * 39, "int64", "Stage mixed graph-binding and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, sized_mixed_function, sized_mixed_arguments, 39, 18, 37),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Positive bitmap directory page limit.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct 48-byte logical binding fields.", "Nonnegative maximum binding leaf splits.",
                              "Distinct logical edge creation stream.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Positive bitmap descriptor limit.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, graph semantics, ownership, reservations and initial/final index parity "
                          "and discards private drafts and outputs on failure; no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations and binding inserts.")
    g.function(
        25, ("int64",) * 35, "int64", "Stage joint graph phases and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, sized_joint_function, sized_joint_arguments, 35, 18, 33),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Positive bitmap directory page limit.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Positive bitmap descriptor limit.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Caller validates graph semantics, ownership, reservations "
                          "and initial/final index parity and discards private drafts and outputs on failure; "
                          "no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")
    g.function(
        26, ("int64",) * 33, "int64", "Stage node-split graph phases and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, sized_node_function, sized_node_arguments, 33, 17, 31),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node updates.", "Distinct graph removal stream.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged graph pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
                              "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
                              "Positive bitmap directory page limit.", "Nonnegative creation overflow-page limit.",
                              "Nonnegative creation split limit.", "Nonnegative node update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Positive bitmap descriptor limit.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Caller validates graph semantics, ownership, reservations "
                          "and initial/final index parity and discards private drafts and outputs on failure; "
                          "no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")
    g.function(
        27, ("int64",) * 34, "int64", "Stage unsplit-update graph phases and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, sized_unsplit_function, sized_unsplit_arguments, 34, 16, 32),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct packed graph update stream.",
                              "Distinct packed graph removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Positive bitmap directory page limit.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
                              "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
                              "Zero or one to retire removed overflow chains.",
                              "Nonnegative update-target compaction limit.", "Nonnegative creation split limit.",
                              "Distinct 16-byte creation counts output.", "Distinct logical edge creation stream.",
                              "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
                              "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged index pages.", "Positive bitmap descriptor limit.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of graph operations. Update/removal leaf splitting is unsupported. Caller "
                          "validates graph semantics, ownership, reservations and initial/final index parity and "
                          "discards private drafts and outputs on failure; no publication or catalog resize."),
        return_argument_intention="Number of successfully staged graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:266.")
    prototype, definitions = g.prototype(("int64",) * 16, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 266,
                      "source": 0, "bundle_version": None})
    imports[68, 266] = function, definitions

    def stage_remove_create_with_indexes(block, args, split=False, overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct caller buffers.")
        for index in (16, 19, 20):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 17), a(args, 18)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15, 21, 23)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        inserted = s.declare(c(0), "Count inserted physical graph records.")

        def count_edges(steps):
            count = steps.declare(c(0), "Count edges in the stable draft view.")

            def scan(inner, work):
                inner.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                                a(args, 16), c(0), *work[:4], *work[4:])))
                inner.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

            scoped_buffers(steps, tuple(c(size) for size in
                           (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)
            return v(count)

        before_count = count_edges(s)

        def before_phase(steps, before):
            steps.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 16), before[0])))
            if overflow:
                steps.edge(g.assign(inserted, call(79, 70, *(a(args, index) for index in range(16)),
                                                   a(args, 21), *(a(args, index) for index in range(24, 28)))))
            elif split:
                steps.edge(g.assign(inserted, call(79, 69, *(a(args, index) for index in range(16)),
                                                   a(args, 21), a(args, 24))))
            else:
                steps.edge(g.assign(inserted, call(68, 266, *(a(args, index) for index in range(16)))))
            after_count = count_edges(steps)

            def after_phase(inner, after):
                inner.edge(g.call(pair_function, pair_arguments,
                                  (a(args, 0), a(args, 1), a(args, 16), after[0])))
                inner.edge(g.call(index_function, index_arguments,
                                  (a(args, 0), a(args, 17), a(args, 18), before[0], after[0],
                                   a(args, 16), a(args, 19), a(args, 20), a(args, 21), a(args, 22), a(args, 23))))

            scoped_buffers(steps, (op("multiply", after_count, c(56)),), after_phase)

        scoped_buffers(s, (op("multiply", before_count, c(56)),), before_phase)
        return v(inserted), s.position

    removed_indexed, removed_indexed_args = g.function(
        28, ("int64",) * 24, "int64", "Stage remove-before-create and both index batches.",
        stage_remove_create_with_indexes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical removal stream.", "Distinct framed logical node stream.",
                              "Distinct packed logical edge stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte final record totals output.",
                              "Distinct 16-byte removed node and edge counts output.",
                              "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
                              "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged index pages.", "Distinct validated bitmap sequence.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of inserted physical records. Caller validates ownership, complete "
                          "reservations and initial/final index parity, holds the exclusive view stable and "
                          "discards private drafts and outputs on failure. No overflow, graph split or publication."),
        return_argument_intention="Number of inserted physical graph records.")

    g.function(
        29, ("int64",) * 24, "int64", "Stage remove-before-create and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, removed_indexed, removed_indexed_args, 24, 21, 22),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed logical removal stream.", "Distinct framed logical node stream.",
                              "Distinct packed logical edge stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte final record totals output.",
                              "Distinct 16-byte removed node and edge counts output.",
                              "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
                              "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
                              "Nonnegative maximum staged index pages.", "Positive bitmap directory page limit.",
                              "Positive bitmap descriptor limit.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of inserted physical records. Caller validates ownership, complete "
                          "reservations and initial/final index parity, holds the exclusive view stable and "
                          "discards private drafts and outputs on failure. No overflow, graph split or publication."),
        return_argument_intention="Number of inserted physical graph records.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 79:69.")
    prototype, definitions = g.prototype(("int64",) * 18, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 69,
                      "source": 0, "bundle_version": None})
    imports[79, 69] = function, definitions
    split_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct packed logical removal stream.", "Distinct tagged logical node stream.",
        "Distinct packed logical edge stream.", "Nonnegative shared operation limit.",
        "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree logical footprint limit.",
        "Distinct 16-byte final record totals output.", "Distinct 16-byte removed node and edge counts output.",
        "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
        "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
        "Nonnegative maximum staged index pages.", "Distinct validated bitmap sequence.",
        "Descriptor-ID numeric vector with one slot per descriptor.",
        "Distinct 32-byte output receiving four sorted key-change counts.",
        "Nonnegative maximum creation leaf splits.")
    split_indexed, split_indexed_args = g.function(
        30, ("int64",) * 25, "int64", "Stage split remove-before-create and both index batches.",
        lambda block, args: stage_remove_create_with_indexes(block, args, split=True),
        parameter_intentions=split_intentions,
        result_intention=("Number of inserted physical records. Both graph phases must leave valid drafts. "
                          "Caller validates ownership, complete reservations and initial/final index parity, "
                          "holds the exclusive view stable and discards private drafts and outputs on failure. "
                          "No overflow allocation or reclamation, or publication."),
        return_argument_intention="Number of inserted physical graph records.")
    g.function(
        31, ("int64",) * 25, "int64",
        "Stage split remove-before-create and indexes with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, split_indexed, split_indexed_args, 25, 21, 22),
        parameter_intentions=split_intentions[:21] + (
            "Positive bitmap directory page limit.", "Positive bitmap descriptor limit.",
            *split_intentions[23:]),
        result_intention=("Number of inserted physical records. Both graph phases must leave valid drafts. "
                          "Caller validates ownership, complete reservations and initial/final index parity, "
                          "holds the exclusive view stable and discards private drafts and outputs on failure. "
                          "No overflow allocation or reclamation, or publication."),
        return_argument_intention="Number of inserted physical graph records.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 79:70.")
    prototype, definitions = g.prototype(("int64",) * 21, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 79, "external_id": 70,
                      "source": 0, "bundle_version": None})
    imports[79, 70] = function, definitions
    overflow_intentions = split_intentions + (
        "Nonnegative maximum overflow pages allocated per created record; zero disables allocation.",
        "Nonnegative maximum overflow pages reclaimed per removed record.",
        "Zero or one to reclaim removed overflow chains.")
    overflow_indexed, overflow_indexed_args = g.function(
        32, ("int64",) * 28, "int64", "Stage remove-create with overflow and both index batches.",
        lambda block, args: stage_remove_create_with_indexes(block, args, overflow=True),
        parameter_intentions=overflow_intentions,
        result_intention=("Number of inserted physical records. Both graph phases must leave valid drafts. "
                          "Caller validates ownership, complete reservations and initial/final index parity, "
                          "holds the exclusive view stable and discards private drafts and outputs on failure. "
                          "No publication."),
        return_argument_intention="Number of inserted physical graph records.")
    g.function(
        33, ("int64",) * 28, "int64", "Stage indexed remove-create with overflow and directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, overflow_indexed, overflow_indexed_args, 28, 21, 22),
        parameter_intentions=overflow_intentions[:21] + (
            "Positive bitmap directory page limit.", "Positive bitmap descriptor limit.",
            *overflow_intentions[23:]),
        result_intention=("Number of inserted physical records. Both graph phases must leave valid drafts. "
                          "Caller validates ownership, complete reservations and initial/final index parity, "
                          "holds the exclusive view stable and discards private drafts and outputs on failure. "
                          "No publication."),
        return_argument_intention="Number of inserted physical graph records.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:267.")
    prototype, definitions = g.prototype(("int64",) * 21, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 267,
                      "source": 0, "bundle_version": None})
    imports[68, 267] = function, definitions

    def snapshot_remove_plan(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate the initial pair output from all live handles.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15, 16, 17, 18, 22)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 21), a(args, 22))))
        return call(68, 267, *(a(args, index) for index in range(21))), s.position

    g.function(
        34, ("int64",) * 23, "int64", "Capture initial edge pairs and plan identities after removals.",
        snapshot_remove_plan,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed 24-byte logical removal entries.",
                              "Distinct complete set of explicit positive node IDs.",
                              "Distinct complete set of encoded explicit signed edge IDs.",
                              "Nonnegative shared removal and identity-request limit.",
                              "Nonnegative number of automatic node IDs.", "Nonnegative number of automatic edge IDs.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte post-removal record totals output.",
                              "Distinct 16-byte removed node and edge counts output.",
                              "Distinct output sized to eight bytes per automatic node ID.",
                              "Distinct output sized to sixteen bytes per automatic edge ID.",
                              "Distinct complete validated bitmap descriptor sequence; required for reclamation.",
                              "Nonnegative maximum overflow pages reclaimed per removed record.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Nonnegative maximum number of scanned edges.",
                              "Distinct exact 56-byte-per-edge initial ordered pair output."),
        result_intention=("Number of planned identities. Caller validates ownership, complete reservations and "
                          "initial index parity, holds the exclusive view stable and discards the private draft "
                          "and all outputs on failure. The post-removal draft must be valid; planning reserves "
                          "nothing. Creation, index maintenance and publication remain separate."),
        return_argument_intention="Number of planned automatic node and edge IDs.")

    def snapshot_and_index(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Isolate pair collection from the index workspaces.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 5, 9, 11)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        s.edge(g.call(pair_function, pair_arguments, (a(args, 0), a(args, 1), a(args, 6), a(args, 5))))
        return g.call(index_function, index_arguments,
                      (a(args, 0), a(args, 2), a(args, 3), a(args, 4), a(args, 5),
                       a(args, 6), a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11))), s.position

    finish_function, finish_arguments = g.function(
        35, ("int64",) * 12, "int64", "Capture final edge pairs and stage both adjacency index differences.",
        snapshot_and_index,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.",
                              "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
                              "Distinct ordered primary-edge pair stream from before graph phases.",
                              "Distinct exact 56-byte-per-edge final ordered pair output.",
                              "Nonnegative maximum pair count for each stream.",
                              "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
                              "Distinct complete validated bitmap descriptor sequence.",
                              "Descriptor-ID numeric vector with one slot per descriptor.",
                              "Distinct 32-byte output receiving four sorted key-change counts."),
        result_intention=("Number of staged adjacency edits. Caller validates ownership, complete reservations "
                          "and initial/final graph/index parity, holds the exclusive view stable and discards "
                          "the private draft and all outputs on failure. No publication."),
        return_argument_intention="Number of staged adjacency key edits.")

    def create_with_prior_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the empty removal phase and isolate live byte handles.")
        s.require(op("equal", g.native_call(6, 11, a(args, 3)), c(0)), state)
        for index in (16, 19, 20, 25, 26):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 17), a(args, 18)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15, 21, 23, 24)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        inserted = s.declare(call(79, 70, *(a(args, index) for index in range(16)),
                                  a(args, 21), a(args, 25), a(args, 26), c(0), c(0)),
                             "Stage the split-capable creation phase.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        count = s.declare(c(0), "Count the final primary-edge pairs.")

        def scan(steps, work):
            steps.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                            a(args, 16), c(0), *work[:4], *work[4:])))
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

        scoped_buffers(s, tuple(c(size) for size in
                       (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)

        def finish(steps, work):
            steps.edge(g.call(finish_function, finish_arguments,
                              (a(args, 0), a(args, 1), a(args, 17), a(args, 18),
                               a(args, 24), work[0], a(args, 16), a(args, 19), a(args, 20),
                               a(args, 21), a(args, 22), a(args, 23))))

        scoped_buffers(s, (op("multiply", v(count), c(56)),), finish)
        return v(inserted), s.position

    post_create_intentions = overflow_intentions[:24] + (
        "Distinct initial ordered primary-edge pair stream from before removals.",
        "Nonnegative maximum creation leaf splits.",
        "Nonnegative maximum overflow pages allocated per created record; zero disables allocation.")
    post_create_function, post_create_arguments = g.function(
        36, ("int64",) * 27, "int64", "Stage creations and indexes from pre-removal edge pairs.",
        create_with_prior_pairs,
        parameter_intentions=post_create_intentions,
        result_intention=("Number of inserted physical records. The removal stream must be empty and the "
                          "post-removal draft valid. Caller validates ownership, complete reservations and "
                          "initial/final index parity, holds the exclusive view stable and discards the "
                          "private draft and outputs on failure. No removal or publication."),
        return_argument_intention="Number of inserted physical graph records.")
    g.function(
        37, ("int64",) * 27, "int64", "Stage creations and indexes from prior pairs with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, post_create_function, post_create_arguments, 27, 21, 22),
        parameter_intentions=post_create_intentions[:21] + (
            "Positive bitmap directory page limit.", "Positive bitmap descriptor limit.",
            *post_create_intentions[23:]),
        result_intention=("Number of inserted physical records. The removal stream must be empty and the "
                          "post-removal draft valid. Caller validates ownership, complete reservations and "
                          "initial/final index parity, holds the exclusive view stable and discards the "
                          "private draft and outputs on failure. No removal or publication."),
        return_argument_intention="Number of inserted physical graph records.")

    def create_update_with_prior_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the empty removal phase and isolate live byte handles.")
        s.require(op("equal", g.native_call(6, 11, a(args, 5)), c(0)), state)
        for index in (27, 30, 31):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 28), a(args, 29)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 12, 13, 16, 25, 26, 33, 34)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        staged = s.declare(call(79, 63, *(a(args, index) for index in range(27))),
                           "Stage creation and update phases after removals.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        count = s.declare(c(0), "Count the final primary-edge pairs.")

        def scan(steps, work):
            steps.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                            a(args, 27), c(0), *work[:4], *work[4:])))
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

        scoped_buffers(s, tuple(c(size) for size in
                       (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)

        def finish(steps, work):
            steps.edge(g.call(finish_function, finish_arguments,
                              (a(args, 0), a(args, 1), a(args, 28), a(args, 29),
                               a(args, 34), work[0], a(args, 27), a(args, 30), a(args, 31),
                               a(args, 16), a(args, 32), a(args, 33))))

        scoped_buffers(s, (op("multiply", v(count), c(56)),), finish)
        return v(staged), s.position

    post_update_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct tagged ordered logical node stream.", "Distinct packed graph update stream.",
        "Distinct empty graph removal stream.", "Nonnegative shared operation limit.",
        "Nonnegative maximum record bytes.", "Nonnegative maximum staged graph pages.",
        "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
        "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
        "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
        "Nonnegative constant update byte limit.", "Distinct validated bitmap sequence.",
        "Nonnegative maximum allocated or retired overflow pages per record.",
        "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
        "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
        "Zero or one to retire removed overflow chains.",
        "Nonnegative update-target compaction limit.", "Nonnegative creation split limit.",
        "Distinct 16-byte creation counts output.", "Distinct logical edge creation stream.",
        "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
        "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
        "Nonnegative maximum staged index pages.", "Descriptor-ID numeric vector with one slot per descriptor.",
        "Distinct 32-byte output receiving four sorted key-change counts.",
        "Distinct ordered primary-edge pair stream from before removals.")
    post_update_function, post_update_arguments = g.function(
        38, ("int64",) * 35, "int64", "Stage creations, updates and indexes from prior pairs.",
        create_update_with_prior_pairs, parameter_intentions=post_update_intentions,
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")
    g.function(
        39, ("int64",) * 35, "int64",
        "Stage creations, updates and indexes from prior pairs with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, post_update_function, post_update_arguments, 35, 16, 32),
        parameter_intentions=post_update_intentions[:16] + (
            "Positive bitmap directory page limit.", *post_update_intentions[17:32],
            "Positive bitmap descriptor limit.", *post_update_intentions[33:]),
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")

    def create_split_update_with_prior_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the empty removal phase and isolate live byte handles.")
        s.require(op("equal", g.native_call(6, 11, a(args, 6)), c(0)), state)
        for index in (26, 29, 30):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 27), a(args, 28)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 13, 14, 17, 21, 25, 32, 33)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        staged = s.declare(call(79, 62, *(a(args, index) for index in range(26))),
                           "Stage creations and split node updates after removals.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        count = s.declare(c(0), "Count the final primary-edge pairs.")

        def scan(steps, work):
            steps.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                            a(args, 26), c(0), *work[:4], *work[4:])))
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

        scoped_buffers(s, tuple(c(size) for size in
                       (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)

        def finish(steps, work):
            steps.edge(g.call(finish_function, finish_arguments,
                              (a(args, 0), a(args, 1), a(args, 27), a(args, 28),
                               a(args, 33), work[0], a(args, 26), a(args, 29), a(args, 30),
                               a(args, 17), a(args, 31), a(args, 32))))

        scoped_buffers(s, (op("multiply", v(count), c(56)),), finish)
        return v(staged), s.position

    post_split_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
        "Distinct graph-update stream excluding node updates.", "Distinct empty graph removal stream.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
        "Nonnegative maximum staged graph pages.", "Nonnegative maximum catalog records.",
        "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
        "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
        "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
        "Distinct validated bitmap sequence.", "Nonnegative creation overflow-page limit.",
        "Nonnegative creation split limit.", "Nonnegative node update split limit.",
        "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
        "Update overflow mode, zero through three.", "Zero or one to reclaim removed overflow chains.",
        "Distinct logical edge creation stream.", "Nonnegative edge scan limit.",
        "Already-owned outgoing index root.", "Distinct already-owned incoming index root.",
        "Nonnegative maximum index children.", "Nonnegative maximum staged index pages.",
        "Descriptor-ID numeric vector with one slot per descriptor.",
        "Distinct 32-byte output receiving four sorted key-change counts.",
        "Distinct ordered primary-edge pair stream from before removals.")
    post_split_function, post_split_arguments = g.function(
        40, ("int64",) * 34, "int64", "Stage creations, split node updates and indexes from prior pairs.",
        create_split_update_with_prior_pairs, parameter_intentions=post_split_intentions,
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")
    g.function(
        41, ("int64",) * 34, "int64",
        "Stage creations, split node updates and indexes from prior pairs with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, post_split_function, post_split_arguments, 34, 17, 31),
        parameter_intentions=post_split_intentions[:17] + (
            "Positive bitmap directory page limit.", *post_split_intentions[18:31],
            "Positive bitmap descriptor limit.", *post_split_intentions[32:]),
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")

    def create_joint_split_with_prior_pairs(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the empty removal phase and isolate live byte handles.")
        s.require(op("equal", g.native_call(6, 11, a(args, 7)), c(0)), state)
        for index in (28, 31, 32):
            s.require(op("equal", op("less", a(args, index), c(0)), c(0)), state)
        s.require(op("equal", op("equal", a(args, 29), a(args, 30)), c(0)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 34, 35)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(op("equal", op("equal", first, second), c(0)), state)
        staged = s.declare(call(79, 61, *(a(args, index) for index in range(28))),
                           "Stage creations and split updates after removals.")
        roots = [s.declare(call(70, 4, a(args, 1), c(table)), "Locate a validated edge tree.")
                 for table in (3, 8, 9)]
        count = s.declare(c(0), "Count the final primary-edge pairs.")

        def scan(steps, work):
            steps.edge(g.assign(count, call(77, 19, a(args, 0), *(v(root) for root in roots),
                                            a(args, 28), c(0), *work[:4], *work[4:])))
            steps.require(op("equal", op("less", c((2**63 - 1) // 72), v(count)), c(0)), state)

        scoped_buffers(s, tuple(c(size) for size in
                       (0, 0, 0, 0, 4096, 4096, 4096, 32, 88, 56, 24, 32)), scan)

        def finish(steps, work):
            steps.edge(g.call(finish_function, finish_arguments,
                              (a(args, 0), a(args, 1), a(args, 29), a(args, 30),
                               a(args, 35), work[0], a(args, 28), a(args, 31), a(args, 32),
                               a(args, 18), a(args, 33), a(args, 34))))

        scoped_buffers(s, (op("multiply", v(count), c(56)),), finish)
        return v(staged), s.position

    post_joint_intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
        "Distinct logical constant update stream.",
        "Distinct graph-update stream excluding node and constant families.", "Distinct empty graph removal stream.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
        "Nonnegative maximum staged graph pages.", "Nonnegative maximum catalog records.",
        "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
        "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
        "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
        "Distinct validated bitmap sequence.", "Nonnegative creation overflow-page limit.",
        "Nonnegative creation split limit.", "Nonnegative node update split limit.",
        "Nonnegative constant update split limit.", "Distinct 16-byte creation counts output.",
        "Nonnegative update overflow-page limit.", "Update overflow mode, zero through three.",
        "Zero or one to reclaim removed overflow chains.", "Distinct logical edge creation stream.",
        "Nonnegative edge scan limit.", "Already-owned outgoing index root.",
        "Distinct already-owned incoming index root.", "Nonnegative maximum index children.",
        "Nonnegative maximum staged index pages.", "Descriptor-ID numeric vector with one slot per descriptor.",
        "Distinct 32-byte output receiving four sorted key-change counts.",
        "Distinct ordered primary-edge pair stream from before removals.")
    post_joint_function, post_joint_arguments = g.function(
        42, ("int64",) * 36, "int64", "Stage creations, joint split updates and indexes from prior pairs.",
        create_joint_split_with_prior_pairs, parameter_intentions=post_joint_intentions,
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")
    g.function(
        43, ("int64",) * 36, "int64",
        "Stage creations, joint split updates and indexes from prior pairs with directory workspaces.",
        lambda block, args: stage_graph_with_directory(
            block, args, post_joint_function, post_joint_arguments, 36, 18, 33),
        parameter_intentions=post_joint_intentions[:18] + (
            "Positive bitmap directory page limit.", *post_joint_intentions[19:33],
            "Positive bitmap descriptor limit.", *post_joint_intentions[34:]),
        result_intention=("Number of graph operations. The removal stream must be empty and the post-removal "
                          "draft valid. Caller validates ownership, complete reservations and initial/final "
                          "index parity, holds the exclusive view stable and discards private drafts and "
                          "outputs on failure. No publication."),
        return_argument_intention="Number of staged creation and update operations.")
    document = g.document()
    document["metadata"][0]["library_id"] = 80
    return document


if __name__ == "__main__":
    print_document(build())
