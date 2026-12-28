"""Generate graph-phase coordination with checked creation targets."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        g.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for operation, count in ((10, 1), (15, 5), (17, 1)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {operation}.")
        prototype, definitions = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 6, "external_id": operation,
                          "source": 1, "bundle_version": 7})
        g.native[6, operation] = function, definitions
    imports = {}
    for library, operation, count in ((68, 253, 29), (78, 1, 5)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call graph library {library}:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        imports[library] = function, arguments

    def c(number):
        return g.constant(number)

    def a(args, index):
        return g.argument_value(args[index])

    def coordinate(block, args):
        state = g.declare(block, 0, c(0), "Check the comparison-work limit.")
        valid, invalid = g.node(K.BLOCK), g.node(K.BLOCK)
        g.edge(invalid, g.assign(state, g.fail("binary_format_exception")), 1, 0)
        nonnegative = g.binary("equal", g.binary("less", a(args, 29), c(0)), c(0))
        g.edge(block, g.branch(nonnegative, valid, invalid), 1, 1)
        automatic, other = g.node(K.BLOCK), g.node(K.BLOCK)
        checker, checker_args = imports[78]
        g.edge(automatic, g.call(checker, checker_args,
                                 (a(args, 3), a(args, 4), a(args, 26), a(args, 7), a(args, 29))), 1, 0)
        g.edge(block, g.branch(g.binary("equal", a(args, 27), c(2)), automatic, other), 1, 2)
        function, arguments = imports[68]
        return g.call(function, arguments, tuple(a(args, index) for index in range(29))), 3

    intentions = (
        "Disposable private active write set bound to a stable exclusively locked cache.",
        "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
        "Distinct grouped logical node creation stream.", "Distinct grouped logical edge creation stream.",
        "Distinct logical update stream.", "Distinct logical removal stream.",
        "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
        "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
        "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
        "Distinct 16-byte output receiving final record bytes and count.",
        "Distinct 16-byte output receiving removed node and edge counts.",
        "Nonnegative maximum cumulative update intention bytes.",
        "Nonnegative maximum cumulative encoded constant update bytes.",
        "Distinct caller-validated bitmap descriptor sequence.",
        "Nonnegative maximum allocated or retired overflow pages per record.",
        "Zero or one to compact update targets.", "Zero or one to allocate overflow during updates.",
        "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
        "Zero or one to retire removed overflow chains.",
        "Nonnegative update-target compaction limit, including duplicates.",
        "Distinct packed selected table/key pairs, empty unless mode is one.",
        "Distinct ordered creation stream, empty unless mode is two.",
        "Compaction mode: zero none, one selected targets, two creation targets.",
        "Nonnegative creation-target compaction limit, including duplicates.",
        "Nonnegative maximum grouped bytes compared for automatic compaction.",
    )
    g.function(
        1, ("int64",) * 30, "int64", "Check creation targets and stage graph draft phases.", coordinate,
        parameter_intentions=intentions,
        result_intention=("Total graph operations, excluding compactions. Automatic compaction requires ordered "
                          "entries to match grouped creation streams. Caller validates ownership and mapping "
                          "and discards private set and outputs on failure. No splitting, indexes or publication."),
        return_argument_intention="Number of staged graph operations.")

    split_imports = {}
    for library, operation, count in ((7, 1, 1), (7, 10, 1), (9, 14, 2), (9, 15, 3),
                                      (13, 2, 2), (13, 5, 6), (13, 8, 2), (14, 3, 2),
                                      (18, 3, 1), (18, 4, 3), (18, 5, 3), (18, 9, 1),
                                      (27, 3, 1), (27, 4, 1), (27, 13, 1), (32, 4, 1), (32, 8, 1),
                                      (64, 9, 4), (68, 38, 6), (68, 41, 16), (68, 56, 8), (68, 86, 10),
                                      (68, 141, 12), (68, 146, 11), (68, 252, 25), (70, 4, 2)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[library, operation] = function, arguments

    def call(library, operation, *values):
        function, arguments = split_imports[library, operation]
        return g.call(function, arguments, values)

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

        def require(self, condition, state):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("binary_format_exception")), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def v(variable):
        return g.local_value(variable)

    def eq(left, right):
        return g.binary("equal", left, right)

    def le(left, right):
        return eq(g.binary("less", right, left), c(0))

    def split(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct live byte handles.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(a(args, 3), c(4064)), state)
        s.require(le(c(0), a(args, 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16):
            s.edge(g.native_call(6, 11, a(args, index)))
        s.require(eq(g.native_call(6, 11, a(args, 16)), c(8)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        pivot = s.declare(call(68, 38, a(args, 0), a(args, 1), a(args, 2), a(args, 3),
                               a(args, 8), a(args, 9)), "Choose a fitting split pivot.")
        s.require(g.binary("less", c(0), v(pivot)), state)
        found = s.declare(call(64, 9, a(args, 0), a(args, 4), a(args, 16), a(args, 17)),
                          "Plan one currently free leaf page.")
        s.require(eq(v(found), c(1)), state)
        page = s.declare(call(9, 14, a(args, 16), c(0)), "Read the planned leaf page.")
        result = s.declare(call(68, 41, a(args, 0), a(args, 1), v(pivot), v(page),
                                *(a(args, index) for index in range(4, 16))),
                           "Stage the split and allocate the new leaf.")
        s.require(eq(v(result), v(page)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        return v(page), s.position

    split_function, split_arguments = g.function(
        2, ("int64",) * 18, "int64", "Plan and stage a bounded rooted leaf split.", split,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.", "Positive insertion or replacement key.",
                              "Nonnegative new envelope bytes, at most 4064.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages."),
        result_intention=("New leaf page ID. The split pivot accounts for the proposed envelope but does not "
                          "insert it. Caller proves ownership, mapping and reservations, validates the final view "
                          "and discards private set and scratch on failure. No indexes or publication."),
        return_argument_intention="The newly staged leaf page ID.")

    def insert_inline(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the insertion limits and distinct byte handles.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the inline record.")
        s.require(le(v(length), c(4008)), state)
        s.require(eq(g.native_call(6, 11, a(args, 19)), g.binary("add", v(length), c(32))), state)
        result = s.declare(call(68, 86, *(a(args, index) for index in (0, 1, 2, 3, 8, 9, 18, 19, 20, 17))),
                           "Try insertion with leaf compaction.")
        page = s.declare(c(0), "Return zero when no split is needed.")
        retry, _ = s.branch(eq(v(result), c(-1)))
        retry.edge(g.assign(page, g.call(split_function, split_arguments,
                   (a(args, 0), a(args, 1), a(args, 2), g.binary("add", v(length), c(32)),
                    *(a(args, index) for index in range(4, 18))))))
        retry.edge(g.assign(result, call(68, 86, *(a(args, index) for index in
                                                   (0, 1, 2, 3, 8, 9, 18, 19, 20, 17)))))
        s.require(eq(v(result), c(1)), state)
        return v(page), s.position

    insert_function, insert_arguments = g.function(
        3, ("int64",) * 21, "int64", "Insert an inline record with bounded automatic splitting.", insert_inline,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.", "Positive insertion key.",
                              "Distinct inline record byte buffer, at most 4008 bytes.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Distinct envelope buffer exactly 32 bytes longer than the record.",
                              "Catalog table ID for record checks, or zero for an untyped value."),
        result_intention=("Zero if no split was needed, otherwise the new leaf page ID. Only insertion succeeds. "
                          "Caller proves ownership, mapping and reservations, validates graph semantics and "
                          "discards the private set and scratch on any failure. No indexes or publication."),
        return_argument_intention="New leaf page ID, or zero when no split was needed.")

    def insert_creation_records(block, args, *, allow_overflow=False, binding_only=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog and bounded creation stream.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (17, 19, 20, 21):
            s.require(le(c(0), a(args, index)), state)
        if allow_overflow:
            s.require(le(c(0), a(args, 22)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the physical creation stream.")
        offset = s.declare(c(0), "Track the next framed record.")
        count = s.declare(c(0), "Count physical records.")
        total = s.declare(c(0), "Count record bytes.")
        splits = s.declare(c(0), "Count newly split leaves.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 19)), state)
        entries.require(le(c(24), g.binary("subtract", v(length), v(offset))), state)
        table = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the physical catalog table.")
        key = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(8))), "Read the record key.")
        size = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(16))), "Read the record size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(24))))
        allowed = c(0)
        for table_id in ((6, 7) if binding_only else (2, 3, 4, 5, 8, 9, 10)):
            allowed = g.binary("add", allowed, eq(v(table), c(table_id)))
        entries.require(eq(allowed, c(1)), state)
        entries.require(le(v(table), a(args, 2)), state)
        entries.require(g.binary("less", c(0), v(key)), state)
        if allow_overflow:
            oversized, _ = entries.branch(g.binary("less", c(4008), v(size)))
            valid_table = g.binary("add", eq(v(table), c(2)),
                                   g.binary("add", eq(v(table), c(5)), eq(v(table), c(10))))
            oversized.require(eq(valid_table, c(1)), state)
            pages = g.binary("add", g.binary("divide", v(size), c(4060)),
                             g.binary("less", c(0), g.binary("remainder", v(size), c(4060))))
            oversized.require(le(pages, a(args, 22)), state)
        else:
            entries.require(le(v(size), c(4008)), state)
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(size), g.binary("subtract", a(args, 20), v(total))), state)
        root = entries.declare(call(70, 4, a(args, 1), v(table)), "Locate the caller-validated tree root.")
        entries.require(g.binary("less", c(1), v(root)), state)
        record = entries.declare(g.native_call(6, 10, v(size)), "Allocate the exact record buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 3), v(offset), v(record), c(0), v(size)))
        if allow_overflow:
            envelope_size = body.declare(c(32), "Use a fixed overflow-reference envelope.")
            inline, _ = body.branch(le(v(size), c(4008)))
            inline.edge(g.assign(envelope_size, g.binary("add", v(size), c(32))))
            envelope_length = v(envelope_size)
        else:
            envelope_length = g.binary("add", v(size), c(32))
        envelope = body.declare(g.native_call(6, 10, envelope_length), "Allocate its exact envelope buffer.")
        stage, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        inline_arguments = (a(args, 0), v(root), v(key), v(record), *(a(args, i) for i in range(4, 19)),
                            v(envelope), v(table))
        if allow_overflow:
            page = stage.declare(c(0), "Track the new leaf, if any.")
            overflow, inline = stage.branch(g.binary("less", c(4008), v(size)))
            overflow.edge(g.assign(page, g.call(overflow_function, overflow_arguments,
                                                inline_arguments + (a(args, 2), a(args, 22)))))
            inline.edge(g.assign(page, g.call(insert_function, insert_arguments, inline_arguments)))
        else:
            page = stage.declare(g.call(insert_function, insert_arguments, inline_arguments),
                                 "Stage one new physical record.")
        split, _ = stage.branch(g.binary("less", c(0), v(page)))
        split.require(g.binary("less", v(splits), a(args, 21)), state)
        split.edge(g.assign(splits, g.binary("add", v(splits), c(1))))
        release.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(count), s.position

    creation_intentions = ("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated 4096-byte catalog directory.",
                              "Catalog table count, nine or ten.",
                              "Distinct stable stream of u63 table, key and length followed by record bytes.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Nonnegative maximum physical records.", "Nonnegative maximum record bytes total.",
                              "Nonnegative maximum leaf splits.")
    g.function(
        4, ("int64",) * 22, "int64", "Stage bounded physical graph creations with inline splits.",
        insert_creation_records, parameter_intentions=creation_intentions,
        result_intention=("Number of newly staged physical records. Only node, constant and signed-edge tables "
                          "and inline values are supported. Caller proves ownership, mapping and reservations, "
                          "validates the complete graph and discards private set and scratch on failure. "
                          "No overflow allocation, indexes or publication."),
        return_argument_intention="The number of newly staged physical records.")

    def probe_insert(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the proposed envelope and distinct scratch buffers.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        s.require(le(a(args, 3), c(4064)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in range(4, 8)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        for index in (4, 5, 6):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(4096)), state)
        s.require(eq(g.native_call(6, 11, a(args, 7)), a(args, 3)), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 4)))
        child = s.declare(call(14, 3, a(args, 4), a(args, 2)), "Locate the target leaf.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        s.require(eq(call(13, 2, a(args, 5), a(args, 2)), c(-1)), state)

        def attempt():
            trial, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
            g.edge(trial, call(13, 5, a(args, 5), a(args, 2), a(args, 7), c(0), a(args, 3), a(args, 6)), 1, 0)
            g.edge(trial, clauses, 1, 1)
            g.edge(trial, c(0), 1, 2)
            g.edge(clauses, clause, 1, 0)
            g.edge(clause, BUILTINS["bounds_exception"], 2, 0)
            g.edge(clause, c(-1), 1, 1)
            return trial

        result = s.declare(attempt(), "Probe insertion without changing the write set.")
        outcome = s.declare(c(1), "Report direct fit.")
        compact, _ = s.branch(eq(v(result), c(-1)))
        compact.edge(call(18, 4, a(args, 0), v(child), a(args, 5)))
        compact.edge(call(13, 8, a(args, 5), a(args, 6)))
        compact.edge(g.assign(result, attempt()))
        compact.edge(g.assign(outcome, c(2)))
        no_fit, _ = compact.branch(eq(v(result), c(-1)))
        no_fit.edge(g.assign(outcome, c(0)))
        fits, _ = s.branch(g.binary("less", c(0), v(outcome)))
        fits.require(eq(v(result), c(1)), state)
        return v(outcome), s.position

    probe_function, probe_arguments = g.function(
        5, ("int64",) * 8, "int64", "Probe a new leaf entry without staging changes.", probe_insert,
        parameter_intentions=("Active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.", "Positive new record key.",
                              "Envelope byte length from zero through 4064.",
                              "Distinct 4096-byte root scratch.", "Distinct 4096-byte leaf scratch.",
                              "Distinct 4096-byte leaf workspace.",
                              "Distinct scratch envelope buffer of the specified length."),
        result_intention=("One if the insertion fits directly, two if it fits after leaf compaction, "
                          "or zero if it does not fit. Rejects existing keys. The write set is not staged; "
                          "caller proves ownership, mapping and reservations."),
        return_argument_intention="Fit status: direct one, compacted two, or no fit zero.")

    def insert_overflow(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog, limits and distinct byte handles.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 17)), state)
        s.require(eq(g.binary("add", eq(a(args, 21), c(9)), eq(a(args, 21), c(10))), c(1)), state)
        s.require(le(c(0), a(args, 22)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096), (19, 32)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the oversized encoded record.")
        s.require(g.binary("less", c(4008), v(length)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        node, constant = s.branch(eq(a(args, 20), c(2)))
        node.edge(call(27, 13, a(args, 3)))
        text, binary = constant.branch(eq(a(args, 20), c(5)))
        text.edge(call(32, 4, a(args, 3)))
        binary.require(eq(a(args, 20), c(10)), state)
        binary.require(eq(a(args, 21), c(10)), state)
        binary.edge(call(32, 8, a(args, 3)))
        fit = s.declare(g.call(probe_function, probe_arguments,
                        (a(args, 0), a(args, 1), a(args, 2), c(32),
                         a(args, 8), a(args, 9), a(args, 18), a(args, 19))),
                        "Probe the overflow reference before allocating pages.")
        compact, _ = s.branch(eq(v(fit), c(2)))
        compact.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 8)))
        child = compact.declare(call(14, 3, a(args, 8), a(args, 2)), "Locate the leaf to compact.")
        compact.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        compact.edge(call(13, 8, a(args, 9), a(args, 18)))
        compact.edge(call(18, 5, a(args, 0), v(child), a(args, 9)))
        compact.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        page = s.declare(c(0), "Return zero when no split is needed.")
        split, _ = s.branch(eq(v(fit), c(0)))
        split.edge(g.assign(page, g.call(split_function, split_arguments,
                   (a(args, 0), a(args, 1), a(args, 2), c(32),
                    *(a(args, index) for index in range(4, 18))))))
        result = s.declare(c(0), "Stage the new overflow-backed record.")
        node, constant = s.branch(eq(a(args, 20), c(2)))
        node.edge(g.assign(result, call(68, 141, a(args, 0), a(args, 4), a(args, 1), a(args, 2),
                                       call(27, 3, a(args, 3)), call(27, 4, a(args, 3)),
                                       a(args, 3), c(32), g.binary("subtract", v(length), c(32)),
                                       a(args, 21), a(args, 17), a(args, 22))))
        constant.edge(g.assign(result, call(68, 146, a(args, 0), a(args, 4), a(args, 1), a(args, 2),
                                           a(args, 20), a(args, 3), c(16),
                                           g.binary("subtract", v(length), c(16)),
                                           a(args, 21), a(args, 17), a(args, 22))))
        s.require(eq(v(result), c(1)), state)
        return v(page), s.position

    overflow_function, overflow_arguments = g.function(
        6, ("int64",) * 23, "int64", "Insert an overflow record with bounded automatic splitting.", insert_overflow,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.", "Positive insertion key.",
                              "Distinct encoded node, text constant or byte constant record over 4008 bytes.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Distinct 32-byte envelope scratch.", "Catalog table ID: node 2, text 5 or bytes 10.",
                              "Catalog table count, nine or ten.", "Nonnegative maximum overflow pages."),
        result_intention=("Zero if no split was needed, otherwise the new leaf page ID. Only insertion succeeds. "
                          "Caller proves ownership, mapping and reservations, validates graph semantics and "
                          "discards the private set and scratch on any failure. No indexes or publication."),
        return_argument_intention="New leaf page ID, or zero when no split was needed.")
    creation_function, creation_arguments = g.function(
        7, ("int64",) * 23, "int64", "Stage bounded graph creations with inline and overflow splits.",
        lambda block, args: insert_creation_records(block, args, allow_overflow=True),
        parameter_intentions=creation_intentions + ("Nonnegative maximum overflow pages per record.",),
        result_intention=("Number of newly staged physical records. Only node, constant and signed-edge tables "
                          "are supported; oversized records must be nodes or text/byte constants. Caller proves "
                          "ownership, mapping and reservations, validates the complete graph and discards private "
                          "set and scratch on failure. No indexes or publication."),
        return_argument_intention="The number of newly staged physical records.")

    def split_graph_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (6, 7, 8, 9, 10, 11, 14, 15, 17, 23, 24):
            s.require(le(c(0), a(args, index)), state)
        for index in range(18, 23):
            s.require(le(a(args, index), c(1)), state)
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12, 13, 16, 25)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        for index in (12, 13, 25):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 8)), state)
        descriptor_length = s.declare(g.native_call(6, 11, a(args, 16)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(descriptor_length), c(32)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure physical creation records.")
        offset = s.declare(c(0), "Track the next framed record.")
        physical = s.declare(c(0), "Count physical creations.")
        nodes = s.declare(c(0), "Count logical node creations.")
        edges = s.declare(c(0), "Count logical edge creations.")
        total = s.declare(c(0), "Bound physical creation bytes.")
        expected_table = s.declare(c(0), "Track the constant required by the preceding node.")
        expected_key = s.declare(c(0), "Track the matching constant key.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(physical), a(args, 9)), state)
        entries.require(le(c(24), g.binary("subtract", v(length), v(offset))), state)
        table = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the physical table.")
        key = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(8))), "Read the record key.")
        size = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(16))), "Read the record size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(24))))
        allowed = c(0)
        for table_id in (2, 3, 4, 5, 8, 9, 10):
            allowed = g.binary("add", allowed, eq(v(table), c(table_id)))
        entries.require(eq(allowed, c(1)), state)
        entries.require(le(v(table), a(args, 2)), state)
        entries.require(g.binary("less", c(0), v(key)), state)
        entries.require(le(v(size), a(args, 7)), state)
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(size), g.binary("subtract", a(args, 10), v(total))), state)
        awaiting, _ = entries.branch(g.binary("less", c(0), v(expected_table)))
        awaiting.require(eq(v(table), v(expected_table)), state)
        awaiting.require(eq(v(key), v(expected_key)), state)
        node, _ = entries.branch(eq(v(table), c(2)))
        node.require(eq(v(expected_table), c(0)), state)
        node.require(le(c(32), v(size)), state)
        node.require(g.binary("less", v(nodes), g.binary("subtract", a(args, 6), v(edges))), state)
        node.edge(g.assign(nodes, g.binary("add", v(nodes), c(1))))
        node.require(eq(g.native_call(6, 12, a(args, 3), g.binary("add", v(offset), c(8))), c(0)), state)
        kind = node.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(16))),
                            "Read the encoded node kind.")
        known_kind = c(0)
        for node_kind in K:
            known_kind = g.binary("add", known_kind, eq(v(kind), c(int(node_kind))))
        node.require(eq(known_kind, c(1)), state)
        for node_kind, constant_table in ((K.INTEGER_CONSTANT, 4), (K.TEXT_CONSTANT, 5), (K.BYTES_CONSTANT, 10)):
            constant, _ = node.branch(eq(v(kind), c(int(node_kind))))
            constant.edge(g.assign(expected_table, c(constant_table)))
            constant.edge(g.assign(expected_key, v(key)))
        is_constant = g.binary("add", eq(v(table), c(4)),
                               g.binary("add", eq(v(table), c(5)), eq(v(table), c(10))))
        constant, _ = entries.branch(eq(is_constant, c(1)))
        constant.require(eq(v(table), v(expected_table)), state)
        constant.require(eq(v(key), v(expected_key)), state)
        constant.edge(g.assign(expected_table, c(0)))
        is_edge = g.binary("add", eq(v(table), c(3)),
                           g.binary("add", eq(v(table), c(8)), eq(v(table), c(9))))
        edge, _ = entries.branch(eq(is_edge, c(1)))
        edge.require(eq(v(expected_table), c(0)), state)
        edge.require(g.binary("less", v(edges), g.binary("subtract", a(args, 6), v(nodes))), state)
        edge.edge(g.assign(edges, g.binary("add", v(edges), c(1))))
        entries.edge(g.assign(physical, g.binary("add", v(physical), c(1))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        s.require(eq(v(expected_table), c(0)), state)
        s.edge(call(68, 56, a(args, 0), a(args, 1), a(args, 2), a(args, 9), a(args, 7),
                    a(args, 10), a(args, 11), a(args, 12)))
        vector = s.declare(call(7, 1, g.binary("divide", v(descriptor_length), c(32))),
                           "Allocate the bitmap-owner vector.")
        body, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (32, 4096, 4096, 4096, 4096, 4096, 4096, 4096, 16, 8192, 8, 4096, 0, 0)
        changed = s.declare(c(0), "Count staged updates and removals.")

        def allocate(steps, index, scratch):
            if index == len(sizes):
                descriptor, verify, root, leaf, left, right, bitmap, target, indexes, images, planned, work, \
                    empty_nodes, empty_edges = scratch
                staged = steps.declare(g.call(creation_function, creation_arguments,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 16), descriptor, v(vector),
                     verify, root, leaf, left, right, bitmap, target, indexes, images, planned, a(args, 8),
                     work, v(physical), a(args, 10), a(args, 24), a(args, 17))),
                    "Stage bounded inline and overflow creations.")
                steps.require(eq(v(staged), v(physical)), state)
                remaining = g.binary("subtract", a(args, 6), g.binary("add", v(nodes), v(edges)))
                steps.edge(g.assign(changed, call(68, 252, a(args, 0), a(args, 1), a(args, 2),
                    empty_nodes, empty_edges, a(args, 4), a(args, 5), remaining, a(args, 7), a(args, 8),
                    a(args, 9), a(args, 10), a(args, 11), a(args, 12), a(args, 13), a(args, 14), a(args, 15),
                    a(args, 16), a(args, 17), *(a(args, index) for index in range(18, 24)))))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate split-phase workspace {index + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(body, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_vector.block)))
        s.edge(call(9, 15, a(args, 25), c(0), v(nodes)))
        s.edge(call(9, 15, a(args, 25), c(8), v(edges)))
        return g.binary("add", g.binary("add", v(nodes), v(edges)), v(changed)), s.position

    split_graph_phases_function, split_graph_phases_arguments = g.function(
        8, ("int64",) * 26, "int64", "Stage split creations and validated graph update/removal phases.",
        split_graph_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream of u63 table, key, length and bytes; "
                              "constant-kind nodes must be immediately followed by their matching constant.",
                              "Distinct packed graph update stream.", "Distinct packed graph removal stream.",
                              "Nonnegative shared logical operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative update intention bytes.",
                              "Nonnegative maximum cumulative encoded constant update bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Zero or one to compact update targets.", "Zero or one to allocate update overflow.",
                              "Zero or one to retire replaced overflow chains.", "Zero or one to compact replacements.",
                              "Zero or one to retire removed overflow chains.",
                              "Nonnegative update-target compaction limit.",
                              "Nonnegative creation leaf split limit.",
                              "Distinct 16-byte output receiving created node and edge counts."),
        result_intention=("Total logical creations, updates and removals. The stream pairs new constant nodes "
                          "with matching constant records; each phase validates draft graph "
                          "semantics. Caller proves ownership, mapping and reservations and discards private set "
                          "and outputs on failure. No update/removal splitting, indexes or publication."),
        return_argument_intention="The number of staged logical graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:92.")
    prototype, arguments = g.prototype(("int64",) * 10, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 92,
                      "source": 0, "bundle_version": None})
    split_imports[68, 92] = function, arguments
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:4.")
    prototype, arguments = g.prototype(("int64",) * 5, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 4,
                      "source": 0, "bundle_version": None})
    split_imports[68, 4] = function, arguments

    def replace_inline(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the replacement limits and distinct byte handles.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 17)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the inline replacement.")
        s.require(le(v(length), c(4008)), state)
        s.require(eq(g.native_call(6, 11, a(args, 19)), g.binary("add", v(length), c(32))), state)
        s.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 8)))
        child = s.declare(call(14, 3, a(args, 8), a(args, 2)), "Locate the existing key.")
        s.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        s.require(le(c(0), call(13, 2, a(args, 9), a(args, 2))), state)
        replacement_args = tuple(a(args, index) for index in (0, 1, 2, 3, 8, 9, 18, 19, 20, 17))
        result = s.declare(call(68, 92, *replacement_args), "Try replacement with leaf compaction.")
        page = s.declare(c(0), "Return zero when no split is needed.")
        retry, _ = s.branch(eq(v(result), c(-1)))
        pivot = retry.declare(call(68, 38, a(args, 0), a(args, 1), a(args, 2),
                                   g.binary("add", v(length), c(32)), a(args, 8), a(args, 9)),
                              "Probe a split while retaining the old record.")
        conservative, regular = retry.branch(eq(v(pivot), c(0)))
        conservative.require(eq(call(68, 4, a(args, 0), a(args, 1), a(args, 2), a(args, 8), a(args, 9)),
                                c(1)), state)
        conservative.edge(g.assign(page, g.call(split_function, split_arguments,
                   (a(args, 0), a(args, 1), a(args, 2), g.binary("add", v(length), c(32)),
                    *(a(args, index) for index in range(4, 18))))))
        conservative.require(eq(call(68, 86, *replacement_args), c(1)), state)
        conservative.edge(g.assign(result, c(0)))
        regular.edge(g.assign(page, g.call(split_function, split_arguments,
                   (a(args, 0), a(args, 1), a(args, 2), g.binary("add", v(length), c(32)),
                    *(a(args, index) for index in range(4, 18))))))
        regular.edge(g.assign(result, call(68, 92, *replacement_args)))
        s.require(eq(v(result), c(0)), state)
        return v(page), s.position

    replace_function, replace_arguments = g.function(
        9, ("int64",) * 21, "int64", "Replace an inline record with bounded automatic splitting.",
        replace_inline,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.", "Positive existing record key.",
                              "Distinct inline record byte buffer, at most 4008 bytes.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Distinct envelope buffer exactly 32 bytes longer than the record.",
                              "Catalog table ID for record checks, or zero for an untyped value."),
        result_intention=("Zero if no split was needed, otherwise the new leaf page ID. A split retry may "
                          "temporarily remove the old record from the disposable set. Caller proves ownership, mapping and "
                          "reservations, coordinates old overflow reclamation, validates graph semantics and "
                          "discards the private set and scratch on failure. No indexes or publication."),
        return_argument_intention="New leaf page ID, or zero when no split was needed.")

    def replace_inline_batch(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the batch limits and distinct live buffers.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        for index in (16, 18, 19, 20, 21):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 18), c(10)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.native_call(6, 11, a(args, 3)))
        for index, size in ((4, 32), (6, 4096), (7, 4096), (8, 4096), (9, 4096), (10, 4096),
                            (11, 4096), (12, 4096), (13, 16), (14, 8192), (15, 8), (17, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the physical replacement stream.")
        offset = s.declare(c(0), "Track the next framed record.")
        count = s.declare(c(0), "Count completed replacements.")
        total = s.declare(c(0), "Count replacement bytes.")
        splits = s.declare(c(0), "Count newly split leaves.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 19)), state)
        entries.require(le(c(16), g.binary("subtract", v(length), v(offset))), state)
        key = entries.declare(call(9, 14, a(args, 2), v(offset)), "Read the existing key.")
        size = entries.declare(call(9, 14, a(args, 2), g.binary("add", v(offset), c(8))),
                               "Read the replacement size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        entries.require(g.binary("less", c(0), v(key)), state)
        entries.require(le(v(size), c(4008)), state)
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(size), g.binary("subtract", a(args, 20), v(total))), state)
        record = entries.declare(g.native_call(6, 10, v(size)), "Allocate the exact replacement buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 2), v(offset), v(record), c(0), v(size)))
        envelope = body.declare(g.native_call(6, 10, g.binary("add", v(size), c(32))),
                                "Allocate the replacement envelope.")
        stage, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        page = stage.declare(g.call(replace_function, replace_arguments,
                             (a(args, 0), a(args, 1), v(key), v(record),
                              *(a(args, index) for index in range(3, 18)), v(envelope), a(args, 18))),
                             "Stage the next replacement.")
        split, _ = stage.branch(g.binary("less", c(0), v(page)))
        split.require(g.binary("less", v(splits), a(args, 21)), state)
        split.edge(g.assign(splits, g.binary("add", v(splits), c(1))))
        release.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(count), s.position

    g.function(
        10, ("int64",) * 22, "int64", "Stage bounded inline replacements in one rooted tree.",
        replace_inline_batch,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated tree root page ID.",
                              "Distinct stable stream of u63 key and length followed by replacement bytes.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Catalog table ID for record checks, or zero for an untyped value.",
                              "Nonnegative maximum replacement count.", "Nonnegative maximum replacement bytes.",
                              "Nonnegative maximum leaf splits."),
        result_intention=("The number of replacements, in input order. Each key must exist at its turn. "
                          "Caller proves ownership, mapping and reservations, coordinates old overflow "
                          "reclamation, validates graph semantics and discards private set and scratch on "
                          "any failure. No indexes or publication."),
        return_argument_intention="The number of completed physical replacements.")

    for library, operation, count in ((13, 3, 2), (13, 4, 4), (23, 3, 1),
                                      (23, 4, 1), (23, 6, 5), (27, 14, 6)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[library, operation] = function, arguments

    def update_inline_nodes(block, args, *, reclaim_old=False, allocate_new=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the node-update limits and distinct live buffers.")
        s.require(g.binary("less", c(0), a(args, 1)), state)
        for index in (16, 18, 19, 20, 21):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old or allocate_new:
            s.require(le(c(0), a(args, 22)), state)
        if allocate_new:
            s.require(eq(g.binary("add", eq(a(args, 23), c(9)), eq(a(args, 23), c(10))), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.edge(g.native_call(6, 11, a(args, 3)))
        for index, size in ((4, 32), (6, 4096), (7, 4096), (8, 4096), (9, 4096), (10, 4096),
                            (11, 4096), (12, 4096), (13, 16), (14, 8192), (15, 8), (17, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the logical update stream.")
        offset = s.declare(c(0), "Track the next update.")
        count = s.declare(c(0), "Count completed node updates.")
        total = s.declare(c(0), "Count intention bytes.")
        splits = s.declare(c(0), "Count newly split leaves.")
        updates = s.loop(g.binary("less", v(offset), v(length)))
        updates.require(g.binary("less", v(count), a(args, 19)), state)
        updates.require(le(c(32), g.binary("subtract", v(length), v(offset))), state)
        category = updates.declare(call(9, 14, a(args, 2), v(offset)), "Read intention or activation.")
        key = updates.declare(call(9, 14, a(args, 2), g.binary("add", v(offset), c(8))), "Read node ID.")
        active_value = updates.declare(call(9, 14, a(args, 2), g.binary("add", v(offset), c(16))),
                                       "Read the activation value.")
        payload = updates.declare(call(9, 14, a(args, 2), g.binary("add", v(offset), c(24))),
                                  "Read the intention byte count.")
        updates.edge(g.assign(offset, g.binary("add", v(offset), c(32))))
        updates.require(le(v(category), c(1)), state)
        updates.require(g.binary("less", c(0), v(key)), state)
        updates.require(le(v(payload), g.binary("subtract", v(length), v(offset))), state)
        updates.require(le(v(payload), g.binary("subtract", a(args, 20), v(total))), state)
        intention, activation = updates.branch(eq(v(category), c(0)))
        intention.require(eq(v(active_value), c(0)), state)
        activation.require(le(v(active_value), c(1)), state)
        activation.require(eq(v(payload), c(0)), state)
        updates.edge(call(18, 4, a(args, 0), a(args, 1), a(args, 7)))
        child = updates.declare(call(14, 3, a(args, 7), v(key)), "Locate the current node.")
        updates.edge(call(18, 4, a(args, 0), v(child), a(args, 8)))
        updates.require(le(c(0), call(13, 2, a(args, 8), v(key))), state)
        old_length = updates.declare(call(13, 3, a(args, 8), v(key)), "Measure the old envelope.")
        old_envelope = updates.declare(g.native_call(6, 10, v(old_length)), "Allocate the old envelope.")
        read, release_old_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        read.edge(call(13, 4, a(args, 8), v(key), v(old_envelope), c(0)))
        if reclaim_old:
            first_page = read.declare(c(0), "Track the replaced overflow chain, if any.")
        else:
            read.require(eq(call(23, 3, v(old_envelope)), c(0)), state)
        old_size = read.declare(call(23, 4, v(old_envelope)), "Measure the old inline node.")
        read.require(le(c(32), v(old_size)), state)
        read.require(le(v(old_size), a(args, 18)), state)
        old_record = read.declare(g.native_call(6, 10, v(old_size)), "Allocate the old node record.")
        body, release_old_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        if reclaim_old:
            inline, external = body.branch(eq(call(23, 3, v(old_envelope)), c(0)))
            inline.edge(call(23, 6, v(old_envelope), c(0), v(old_record), c(0), v(old_size)))
            external.edge(g.assign(first_page, call(23, 5, v(old_envelope))))
            overflow = external.declare(g.native_call(6, 10, c(4096)), "Allocate overflow read scratch.")
            read_chain, release_overflow = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            read_chain.require(eq(call(21, 5, a(args, 0), v(first_page), v(overflow), v(old_record), c(0)),
                                  v(old_size)), state)
            release_overflow.edge(g.native_call(6, 17, v(overflow)))
            external.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (read_chain.block, release_overflow.block)))
        else:
            body.edge(call(23, 6, v(old_envelope), c(0), v(old_record), c(0), v(old_size)))
        kind = body.declare(call(27, 3, v(old_record)), "Preserve the node kind.")
        active = body.declare(g.native_call(6, 12, v(old_record), c(9)), "Preserve activation unless changed.")
        text = body.declare(v(old_record), "Select current or replacement intention.")
        text_offset = body.declare(c(32), "Select its byte offset.")
        text_size = body.declare(g.binary("subtract", v(old_size), c(32)), "Select its byte length.")
        replace, toggle = body.branch(eq(v(category), c(0)))
        replace.edge(g.assign(text, a(args, 2)))
        replace.edge(g.assign(text_offset, v(offset)))
        replace.edge(g.assign(text_size, v(payload)))
        toggle.edge(g.assign(active, v(active_value)))
        if not allocate_new:
            body.require(le(v(text_size), c(3976)), state)
        else:
            body.require(le(v(text_size), c(2**63 - 33)), state)
        body.require(le(g.binary("add", v(text_size), c(32)), a(args, 18)), state)
        record = body.declare(g.native_call(6, 10, g.binary("add", v(text_size), c(32))),
                              "Allocate the new node record.")
        encode, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        encode.edge(call(27, 14, v(kind), v(active), v(text), v(text_offset), v(text_size), v(record)))
        def retire_old(steps):
            if reclaim_old:
                retire, _ = steps.branch(g.binary("less", c(0), v(first_page)))
                retire.edge(g.call(scoped_retire_function, scoped_retire_arguments,
                                   (a(args, 0), a(args, 3), v(first_page), a(args, 22))))
                steps.require(le(call(18, 3, a(args, 0)), a(args, 16)), state)

        def stage_inline(steps):
            envelope = steps.declare(g.native_call(6, 10, g.binary("add", v(text_size), c(64))),
                                     "Allocate the new inline envelope.")
            stage, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            page = stage.declare(g.call(replace_function, replace_arguments,
                                 (a(args, 0), a(args, 1), v(key), v(record),
                                  *(a(args, index) for index in range(3, 18)), v(envelope), c(2))),
                                 "Stage the node update.")
            split, _ = stage.branch(g.binary("less", c(0), v(page)))
            split.require(g.binary("less", v(splits), a(args, 21)), state)
            split.edge(g.assign(splits, g.binary("add", v(splits), c(1))))
            retire_old(stage)
            release_envelope.edge(g.native_call(6, 17, v(envelope)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (stage.block, release_envelope.block)))

        if allocate_new:
            inline, external = encode.branch(le(v(text_size), c(3976)))
            stage_inline(inline)
            external.require(eq(call(68, 4, a(args, 0), a(args, 1), v(key), a(args, 7), a(args, 8)), c(1)),
                             state)
            external.edge(call(13, 8, a(args, 8), a(args, 17)))
            external.edge(call(18, 5, a(args, 0), v(child), a(args, 8)))
            external.require(eq(call(68, 141, a(args, 0), a(args, 3), a(args, 1), v(key), v(kind), v(active),
                                     v(record), c(32), v(text_size), a(args, 23), a(args, 16), a(args, 22)),
                                c(1)), state)
            retire_old(external)
        else:
            stage_inline(encode)
        release_record.edge(g.native_call(6, 17, v(record)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (encode.block, release_record.block)))
        release_old_record.edge(g.native_call(6, 17, v(old_record)))
        read.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (body.block, release_old_record.block)))
        release_old_envelope.edge(g.native_call(6, 17, v(old_envelope)))
        updates.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (read.block, release_old_envelope.block)))
        updates.edge(g.assign(offset, g.binary("add", v(offset), v(payload))))
        updates.edge(g.assign(total, g.binary("add", v(total), v(payload))))
        updates.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(count), s.position

    node_updates_function, node_updates_arguments = g.function(
        11, ("int64",) * 22, "int64", "Stage bounded inline node updates with split retries.",
        update_inline_nodes,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated node tree root page ID.",
                              "Distinct stable logical node-update stream accepted by library 68:71.",
                              *creation_intentions[4:17], "Nonnegative maximum staged pages.",
                              "Distinct 4096-byte leaf workspace.", "Nonnegative maximum node record bytes.",
                              "Nonnegative maximum updates.", "Nonnegative maximum intention bytes.",
                              "Nonnegative maximum leaf splits."),
        result_intention=("The number of ordered updates. Only inline old and new nodes are supported; "
                          "node kinds are preserved. Caller proves ownership, mapping and reservations, "
                          "validates the initial and final graph and discards private set and scratch on "
                          "failure. No indexes or publication."),
        return_argument_intention="The number of completed node updates.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:80.")
    prototype, arguments = g.prototype(("int64",) * 13, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 80,
                      "source": 0, "bundle_version": None})
    split_imports[68, 80] = function, arguments

    def split_node_graph_updates(block, args, *, constant_overflow=0, reclaim_node=False, allocate_node=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct graph-update buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (5, 6, 7, 8, 9, 10, 12, 13, 15):
            s.require(le(c(0), a(args, index)), state)
        if constant_overflow or reclaim_node or allocate_node:
            s.require(le(c(0), a(args, 16)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 11, 14)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        s.require(eq(g.native_call(6, 11, a(args, 11)), c(16)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 7)), state)
        descriptors = s.declare(g.native_call(6, 11, a(args, 14)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(descriptors), c(32)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure non-node updates.")
        offset = s.declare(c(0), "Track the next update frame.")
        other_count = s.declare(c(0), "Count the non-node updates.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(other_count), a(args, 5)), state)
        entries.require(le(c(16), g.binary("subtract", v(length), v(offset))), state)
        family = entries.declare(call(9, 14, a(args, 4), v(offset)), "Read the update family.")
        size = entries.declare(call(9, 14, a(args, 4), g.binary("add", v(offset), c(8))),
                               "Read the update payload size.")
        entries.require(g.binary("less", c(0), v(family)), state)
        entries.require(le(v(family), c(3)), state)
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(other_count, g.binary("add", v(other_count), c(1))))
        s.edge(call(68, 56, a(args, 0), a(args, 1), a(args, 2), a(args, 8), a(args, 6),
                    a(args, 9), a(args, 10), a(args, 11)))
        root_id = s.declare(call(70, 4, a(args, 1), c(2)), "Locate the caller-validated node tree.")
        vector = s.declare(call(7, 1, g.binary("divide", v(descriptors), c(32))),
                           "Allocate the bitmap-owner vector.")
        nodes = s.declare(c(0), "Count staged node updates.")
        other = s.declare(c(0), "Count other staged updates.")
        body, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (32, 4096, 4096, 4096, 4096, 4096, 4096, 4096, 16, 8192, 8, 4096)

        def allocate(steps, index, scratch):
            if index == len(sizes):
                descriptor, verify, root, leaf, left, right, bitmap, target, indexes, images, planned, work = scratch
                node_function, node_arguments = (allocated_node_functions[reclaim_node] if allocate_node else
                                                 (reclaim_node_function, reclaim_node_arguments) if reclaim_node else
                                                 (node_updates_function, node_updates_arguments))
                node_args = (a(args, 0), v(root_id), a(args, 3), a(args, 14), descriptor, v(vector), verify,
                             root, leaf, left, right, bitmap, target, indexes, images, planned, a(args, 7), work,
                             a(args, 6), g.binary("subtract", a(args, 5), v(other_count)), a(args, 12), a(args, 15))
                node_extra = ((a(args, 16), a(args, 2)) if allocate_node else
                              (a(args, 16),) if reclaim_node else ())
                steps.edge(g.assign(nodes, g.call(node_function, node_arguments, node_args + node_extra)))
                other_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 4),
                              g.binary("subtract", a(args, 5), v(nodes)), a(args, 6), a(args, 7), a(args, 8),
                              a(args, 9), a(args, 10), a(args, 11), c(0), a(args, 13))
                if constant_overflow:
                    steps.edge(g.assign(other, call(68, constant_overflow, *other_args, a(args, 14), a(args, 16))))
                else:
                    steps.edge(g.assign(other, call(68, 80, *other_args)))
                steps.require(eq(v(other), v(other_count)), state)
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate graph-update workspace {index + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(body, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_vector.block)))
        return g.binary("add", v(nodes), v(other)), s.position

    split_graph_updates_function, split_graph_updates_arguments = g.function(
        12, ("int64",) * 16, "int64", "Stage split node and other graph updates on a private draft.",
        split_node_graph_updates,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits."),
        result_intention=("Total node and other graph updates. Node updates are staged first, then other "
                          "independent families; graph drafts validate before and after. Caller proves "
                          "ownership and mapping and discards private set and output on failure. "
                          "No overflow allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed graph updates.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:67.")
    prototype, arguments = g.prototype(("int64",) * 12, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 67,
                      "source": 0, "bundle_version": None})
    split_imports[68, 67] = function, arguments

    def split_updates_and_removals(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct phase buffers.")
        s.require(le(c(0), a(args, 6)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12, 13, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 13)), c(16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure logical removals.")
        s.require(eq(g.binary("remainder", v(length), c(24)), c(0)), state)
        removal_count = s.declare(g.binary("divide", v(length), c(24)), "Count logical removals.")
        s.require(le(v(removal_count), a(args, 6)), state)
        updated = s.declare(g.call(split_graph_updates_function, split_graph_updates_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), a(args, 4),
             g.binary("subtract", a(args, 6), v(removal_count)), *(a(args, index) for index in range(7, 13)),
             a(args, 14), a(args, 15), a(args, 16), a(args, 17))),
            "Stage and validate graph updates with the remaining shared budget.")
        removed = s.declare(call(68, 67, a(args, 0), a(args, 1), a(args, 2), a(args, 5), v(removal_count),
                                 *(a(args, index) for index in range(7, 14))),
                            "Stage and validate graph removals.")
        s.require(eq(v(removed), v(removal_count)), state)
        return g.binary("add", v(updated), v(removed)), s.position

    split_updates_removals_function, split_updates_removals_arguments = g.function(
        13, ("int64",) * 18, "int64", "Stage split-node graph updates and removals.",
        split_updates_and_removals,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits."),
        result_intention=("Total graph updates and removals. Each phase validates the graph; caller proves "
                          "ownership and mapping and discards private set and outputs on failure. "
                          "No overflow allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")

    def split_creation_and_node_phases(block, args, *, constant_overflow=False, reclaim_nodes=False,
                                       allocate_nodes=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (7, 8, 9, 10, 11, 12, 15, 16, 18, 19, 20):
            s.require(le(c(0), a(args, index)), state)
        if constant_overflow:
            for index in (22, 23, 24):
                s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 13, 14, 17, 21)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        for index in (13, 14, 21):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        s.require(eq(g.binary("remainder", g.native_call(6, 11, a(args, 17)), c(32)), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 9)), state)
        created = s.declare(c(0), "Count completed logical creations.")
        changed = s.declare(c(0), "Count completed updates and removals.")
        empty_updates = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty update stream.")
        body, release_updates = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        empty_removals = body.declare(g.native_call(6, 10, c(0)), "Allocate the empty removal stream.")
        phases, release_removals = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phases.edge(g.assign(created, g.call(split_graph_phases_function, split_graph_phases_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(empty_updates), v(empty_removals),
             *(a(args, index) for index in range(7, 18)), a(args, 18),
             c(0), c(0), c(0), c(0), c(0), c(0), a(args, 19), a(args, 21)))))
        phases.require(le(v(created), a(args, 7)), state)
        function, arguments = ((node_allocation_removals_function, node_allocation_removals_arguments)
                               if allocate_nodes else
                               (node_reclaim_removals_function, node_reclaim_removals_arguments)
                               if reclaim_nodes else
                               (split_overflow_removals_function, split_overflow_removals_arguments)
                               if constant_overflow else
                               (split_updates_removals_function, split_updates_removals_arguments))
        phases.edge(g.assign(changed, g.call(function, arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6),
             g.binary("subtract", a(args, 7), v(created)), *(a(args, index) for index in range(8, 18)),
             a(args, 20), *((a(args, 22), a(args, 23), a(args, 24)) if constant_overflow else ())))))
        release_removals.edge(g.native_call(6, 17, v(empty_removals)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phases.block, release_removals.block)))
        release_updates.edge(g.native_call(6, 17, v(empty_updates)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_updates.block)))
        return g.binary("add", v(created), v(changed)), s.position

    split_node_creation_function, split_node_creation_arguments = g.function(
        14, ("int64",) * 22, "int64", "Stage split creations, node updates and removals.",
        split_creation_and_node_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node update leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts."),
        result_intention=("Total logical creations, updates and removals. Each phase validates the graph. "
                          "Caller proves ownership and mapping and discards private set and outputs on failure. "
                          "No update overflow allocation/reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed logical graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:12.")
    prototype, arguments = g.prototype(("int64",) * 4, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 12,
                      "source": 0, "bundle_version": None})
    split_imports[68, 12] = function, arguments

    def replace_catalog_records(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog and bounded replacement stream.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (17, 19, 20, 21):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the physical replacement stream.")
        offset = s.declare(c(0), "Track the next framed record.")
        count = s.declare(c(0), "Count physical replacements.")
        total = s.declare(c(0), "Count replacement bytes.")
        splits = s.declare(c(0), "Count newly split leaves.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 19)), state)
        entries.require(le(c(24), g.binary("subtract", v(length), v(offset))), state)
        table = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the catalog table.")
        key = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(8))), "Read the record key.")
        size = entries.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(16))), "Read the record size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(24))))
        entries.require(g.binary("less", c(0), v(table)), state)
        entries.require(le(v(table), a(args, 2)), state)
        entries.require(g.binary("less", c(0), v(key)), state)
        entries.require(le(v(size), c(4008)), state)
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(size), g.binary("subtract", a(args, 20), v(total))), state)
        root = entries.declare(call(70, 4, a(args, 1), v(table)), "Locate the caller-validated tree root.")
        entries.require(g.binary("less", c(1), v(root)), state)
        record = entries.declare(g.native_call(6, 10, v(size)), "Allocate the exact replacement buffer.")
        body, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 3), v(offset), v(record), c(0), v(size)))
        body.edge(call(68, 12, a(args, 2), v(table), v(key), v(record)))
        envelope = body.declare(g.native_call(6, 10, g.binary("add", v(size), c(32))),
                                "Allocate its exact envelope buffer.")
        stage, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        page = stage.declare(g.call(replace_function, replace_arguments,
                             (a(args, 0), v(root), v(key), v(record), *(a(args, i) for i in range(4, 19)),
                              v(envelope), v(table))), "Stage one physical replacement.")
        split, _ = stage.branch(g.binary("less", c(0), v(page)))
        split.require(g.binary("less", v(splits), a(args, 21)), state)
        split.edge(g.assign(splits, g.binary("add", v(splits), c(1))))
        release.edge(g.native_call(6, 17, v(envelope)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (stage.block, release.block)))
        cleanup.edge(g.native_call(6, 17, v(record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, cleanup.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(count), s.position

    g.function(
        15, ("int64",) * 22, "int64", "Stage physical catalog replacements with inline splits.",
        replace_catalog_records, parameter_intentions=creation_intentions,
        result_intention=("Number of ordered physical replacements across catalog trees. Keys must exist; "
                          "caller coordinates old overflow reclamation, proves ownership, mapping and "
                          "reservations, validates the graph and discards the private set on failure. "
                          "No indexes or publication."),
        return_argument_intention="The number of completed physical replacements.")

    for library, operation, count in ((68, 74, 5), (68, 75, 2), (32, 1, 2), (32, 3, 4), (32, 7, 4)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call graph library {library}:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[library, operation] = function, arguments

    def update_inline_constants(block, args, *, reclaim_old=False, allocate_new=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the catalog and bounded logical update stream.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (17, 19, 20, 21, 22):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_old or allocate_new:
            s.require(le(c(0), a(args, 23)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        s.edge(g.native_call(6, 11, a(args, 4)))
        for index, size in ((5, 32), (7, 4096), (8, 4096), (9, 4096), (10, 4096), (11, 4096),
                            (12, 4096), (13, 4096), (14, 16), (15, 8192), (16, 8), (18, 4096)):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(size)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical constant updates.")
        offset = s.declare(c(0), "Track the next update.")
        count = s.declare(c(0), "Count completed updates.")
        total = s.declare(c(0), "Count encoded constant bytes.")
        splits = s.declare(c(0), "Count newly split leaves.")
        updates = s.loop(g.binary("less", v(offset), v(length)))
        updates.require(g.binary("less", v(count), a(args, 19)), state)
        updates.require(le(c(40), g.binary("subtract", v(length), v(offset))), state)
        node = updates.declare(call(9, 14, a(args, 3), v(offset)), "Read the constant node ID.")
        category = updates.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(8))),
                                   "Read integer or string category.")
        sign = updates.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(16))), "Read integer sign.")
        magnitude = updates.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(24))),
                                    "Read integer magnitude.")
        payload = updates.declare(call(9, 14, a(args, 3), g.binary("add", v(offset), c(32))),
                                  "Read the input byte count.")
        updates.edge(g.assign(offset, g.binary("add", v(offset), c(40))))
        updates.require(g.binary("less", c(0), v(node)), state)
        updates.require(le(v(category), c(1)), state)
        updates.require(le(v(payload), g.binary("subtract", v(length), v(offset))), state)
        table = updates.declare(c(4), "Select the constant table.")
        encoded = updates.declare(v(payload), "Select the encoded payload size.")
        integer, string = updates.branch(eq(v(category), c(0)))
        integer.require(le(v(sign), c(1)), state)
        integer.require(eq(v(payload), c(0)), state)
        string.require(eq(v(sign), c(0)), state)
        string.require(eq(v(magnitude), c(0)), state)
        string.edge(g.assign(table, call(68, 74, a(args, 0), a(args, 1), a(args, 2), v(node), a(args, 22))))
        binary, _ = string.branch(eq(v(table), c(10)))
        binary.require(eq(g.binary("remainder", v(payload), c(2)), c(0)), state)
        binary.edge(g.assign(encoded, g.binary("divide", v(payload), c(2))))
        if allocate_new:
            updates.require(le(v(encoded), c(2**63 - 17)), state)
        else:
            updates.require(le(v(encoded), c(3992)), state)
        size = updates.declare(g.binary("add", c(16), v(encoded)), "Measure the encoded record.")
        fixed, _ = updates.branch(eq(v(table), c(4)))
        fixed.edge(g.assign(size, c(24)))
        if not allocate_new:
            updates.require(le(v(size), c(4008)), state)
        updates.require(le(v(size), a(args, 22)), state)
        updates.require(le(v(size), g.binary("subtract", a(args, 20), v(total))), state)
        root = updates.declare(call(70, 4, a(args, 1), v(table)), "Locate the constant tree.")
        updates.edge(call(18, 4, a(args, 0), v(root), a(args, 8)))
        child = updates.declare(call(14, 3, a(args, 8), v(node)), "Locate the old constant.")
        updates.edge(call(18, 4, a(args, 0), v(child), a(args, 9)))
        updates.require(le(c(0), call(13, 2, a(args, 9), v(node))), state)
        old_size = updates.declare(call(13, 3, a(args, 9), v(node)), "Measure the old envelope.")
        old = updates.declare(g.native_call(6, 10, v(old_size)), "Allocate the old envelope.")
        if reclaim_old:
            first_page = updates.declare(c(0), "Track the replaced overflow chain, if any.")
        check, release_old = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        check.edge(call(13, 4, a(args, 9), v(node), v(old), c(0)))
        if reclaim_old:
            external, _ = check.branch(eq(call(23, 3, v(old)), c(1)))
            external.edge(g.assign(first_page, call(23, 5, v(old))))
        else:
            check.require(eq(call(23, 3, v(old)), c(0)), state)
        release_old.edge(g.native_call(6, 17, v(old)))
        updates.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (check.block, release_old.block)))
        record = updates.declare(g.native_call(6, 10, v(size)), "Allocate the encoded replacement.")
        encode, release_record = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        int_record, variable = encode.branch(eq(v(table), c(4)))
        value = int_record.declare(v(magnitude), "Decode the signed integer.")
        negative, _ = int_record.branch(eq(v(sign), c(1)))
        negative.edge(g.assign(value, g.binary("subtract", g.binary("subtract", c(0), v(magnitude)), c(1))))
        int_record.edge(call(32, 1, v(value), v(record)))
        text_record, bytes_record = variable.branch(eq(v(table), c(5)))
        text_record.edge(call(32, 3, a(args, 3), v(offset), v(payload), v(record)))
        hex_source = bytes_record.declare(g.native_call(6, 10, v(payload)), "Allocate hexadecimal input.")
        copy, release_hex = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        copy.edge(g.native_call(6, 15, a(args, 3), v(offset), v(hex_source), c(0), v(payload)))
        decoded = copy.declare(g.native_call(6, 10, v(encoded)), "Allocate decoded bytes.")
        decode, release_decoded = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        decode.require(eq(call(68, 75, v(hex_source), v(decoded)), v(encoded)), state)
        decode.edge(call(32, 7, v(decoded), c(0), v(encoded), v(record)))
        release_decoded.edge(g.native_call(6, 17, v(decoded)))
        copy.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (decode.block, release_decoded.block)))
        release_hex.edge(g.native_call(6, 17, v(hex_source)))
        bytes_record.edge(g.call(BUILTINS["scoped_cleanup"],
                                 (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                                 (copy.block, release_hex.block)))
        def retire_old(steps):
            if reclaim_old:
                retire, _ = steps.branch(g.binary("less", c(0), v(first_page)))
                retire.edge(g.call(scoped_retire_function, scoped_retire_arguments,
                                   (a(args, 0), a(args, 4), v(first_page), a(args, 23))))
                steps.require(le(call(18, 3, a(args, 0)), a(args, 17)), state)

        def stage_inline(steps):
            envelope = steps.declare(g.native_call(6, 10, g.binary("add", v(size), c(32))),
                                     "Allocate the replacement envelope.")
            stage, release_envelope = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            page = stage.declare(g.call(replace_function, replace_arguments,
                                 (a(args, 0), v(root), v(node), v(record), *(a(args, i) for i in range(4, 19)),
                                  v(envelope), v(table))), "Stage the constant update.")
            split, _ = stage.branch(g.binary("less", c(0), v(page)))
            split.require(g.binary("less", v(splits), a(args, 21)), state)
            split.edge(g.assign(splits, g.binary("add", v(splits), c(1))))
            retire_old(stage)
            release_envelope.edge(g.native_call(6, 17, v(envelope)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (stage.block, release_envelope.block)))

        if allocate_new:
            inline, external = encode.branch(le(v(size), c(4008)))
            stage_inline(inline)
            external.require(eq(call(68, 4, a(args, 0), v(root), v(node), a(args, 8), a(args, 9)), c(1)), state)
            external.edge(call(13, 8, a(args, 9), a(args, 18)))
            external.edge(call(18, 5, a(args, 0), v(child), a(args, 9)))
            external.require(eq(call(68, 146, a(args, 0), a(args, 4), v(root), v(node), v(table), v(record),
                                     c(16), v(encoded), a(args, 2), a(args, 17), a(args, 23)), c(1)), state)
            retire_old(external)
        else:
            stage_inline(encode)
        release_record.edge(g.native_call(6, 17, v(record)))
        updates.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (encode.block, release_record.block)))
        updates.edge(g.assign(offset, g.binary("add", v(offset), v(payload))))
        updates.edge(g.assign(total, g.binary("add", v(total), v(size))))
        updates.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(count), s.position

    constant_updates_function, constant_updates_arguments = g.function(
        16, ("int64",) * 23, "int64", "Stage logical inline constant updates with split retries.",
        update_inline_constants,
        parameter_intentions=creation_intentions[:3] +
                             ("Distinct logical constant update stream accepted by library 68:76.",) +
                             creation_intentions[4:] + ("Nonnegative maximum record bytes.",),
        result_intention=("Number of ordered updates. Old and new constants must be inline. Caller proves "
                          "ownership, mapping and reservations, validates graph semantics and discards "
                          "the private set on failure. No indexes or publication."),
        return_argument_intention="The number of completed logical constant updates.")

    def split_node_constant_graph_updates(block, args, *, overflow_mode=0):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct graph-update buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (6, 7, 8, 9, 10, 11, 13, 14, 16, 17):
            s.require(le(c(0), a(args, index)), state)
        if overflow_mode:
            s.require(le(c(0), a(args, 18)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12, 15)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        s.require(eq(g.native_call(6, 11, a(args, 12)), c(16)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 8)), state)
        descriptors = s.declare(g.native_call(6, 11, a(args, 15)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(descriptors), c(32)), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 4)), "Measure constant updates.")
        offset = s.declare(c(0), "Track the next constant update.")
        constants = s.declare(c(0), "Count constant updates.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(constants), a(args, 6)), state)
        entries.require(le(c(40), g.binary("subtract", v(length), v(offset))), state)
        size = entries.declare(call(9, 14, a(args, 4), g.binary("add", v(offset), c(32))),
                               "Read the constant input size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(40))))
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(constants, g.binary("add", v(constants), c(1))))
        other_length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure metadata and edge updates.")
        other_offset = s.declare(c(0), "Track the next graph-update frame.")
        others = s.declare(c(0), "Count metadata and edge updates.")
        other_entries = s.loop(g.binary("less", v(other_offset), v(other_length)))
        other_entries.require(g.binary("less", v(others), g.binary("subtract", a(args, 6), v(constants))), state)
        other_entries.require(le(c(16), g.binary("subtract", v(other_length), v(other_offset))), state)
        family = other_entries.declare(call(9, 14, a(args, 5), v(other_offset)), "Read the update family.")
        other_size = other_entries.declare(call(9, 14, a(args, 5), g.binary("add", v(other_offset), c(8))),
                                           "Read the update payload size.")
        other_entries.require(le(c(2), v(family)), state)
        other_entries.require(le(v(family), c(3)), state)
        other_entries.edge(g.assign(other_offset, g.binary("add", v(other_offset), c(16))))
        other_entries.require(le(v(other_size), g.binary("subtract", v(other_length), v(other_offset))), state)
        other_entries.edge(g.assign(other_offset, g.binary("add", v(other_offset), v(other_size))))
        other_entries.edge(g.assign(others, g.binary("add", v(others), c(1))))
        empty = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty other-update stream.")
        body, release_empty = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        node_function, node_arguments = (
            (node_reclaim_graph_functions[2] if overflow_mode == 2 else node_allocation_graph_functions[overflow_mode])
            if overflow_mode else (split_graph_updates_function, split_graph_updates_arguments))
        node_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(empty),
                     g.binary("subtract", g.binary("subtract", a(args, 6), v(constants)), v(others)),
                     a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12),
                     a(args, 13), c(0), a(args, 15), a(args, 16))
        nodes = body.declare(g.call(node_function, node_arguments,
                                    node_args + ((a(args, 18),) if overflow_mode else ())),
                             "Stage and validate node updates.")
        vector = body.declare(call(7, 1, g.binary("divide", v(descriptors), c(32))),
                              "Allocate the bitmap-owner vector.")
        staged_constants = body.declare(c(0), "Count staged constant updates.")
        staged_others = body.declare(c(0), "Count staged metadata and edge updates.")
        work, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (32, 4096, 4096, 4096, 4096, 4096, 4096, 4096, 16, 8192, 8, 4096)

        def allocate(steps, index, scratch):
            if index == len(sizes):
                descriptor, verify, root, leaf, left, right, bitmap, target, indexes, images, planned, workspace = scratch
                constant_function, constant_arguments = (constant_overflow_functions[overflow_mode] if overflow_mode
                                                         else (constant_updates_function, constant_updates_arguments))
                constant_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 15), descriptor,
                                 v(vector), verify, root, leaf, left, right, bitmap, target, indexes, images,
                                 planned, a(args, 8), workspace,
                                 g.binary("subtract", g.binary("subtract", a(args, 6), v(nodes)), v(others)),
                                 a(args, 14), a(args, 17), a(args, 7))
                steps.edge(g.assign(staged_constants, g.call(
                    constant_function, constant_arguments,
                    constant_args + ((a(args, 18),) if overflow_mode else ()))))
                steps.require(eq(v(staged_constants), v(constants)), state)
                steps.edge(g.assign(staged_others, call(
                    68, 80, a(args, 0), a(args, 1), a(args, 2), a(args, 5),
                    g.binary("subtract", g.binary("subtract", a(args, 6), v(nodes)), v(staged_constants)),
                    a(args, 7), a(args, 8), a(args, 9), a(args, 10), a(args, 11), a(args, 12), c(0), c(0))))
                steps.require(eq(v(staged_others), v(others)), state)
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate constant-update workspace {index + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(work, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (work.block, release_vector.block)))
        total = body.declare(g.binary("add", v(nodes), g.binary("add", v(staged_constants), v(staged_others))),
                             "Count all staged graph updates.")
        release_empty.edge(g.native_call(6, 17, v(empty)))
        result = s.declare(c(0), "Return the completed update count.")
        body.edge(g.assign(result, v(total)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_empty.block)))
        return v(result), s.position

    split_node_constant_graph_function, split_node_constant_graph_arguments = g.function(
        17, ("int64",) * 18, "int64", "Stage split node and constant graph updates.",
        split_node_constant_graph_updates,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct logical node updates as in operation 11.",
                              "Distinct logical constant updates as in operation 16.",
                              "Distinct graph-update stream as in 68:80, containing only metadata and edge families.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.", "Nonnegative maximum constant leaf splits."),
        result_intention=("Total node, constant and other graph updates. Nodes, constants and other independent "
                          "families are staged in order, preserving order within each family. Caller proves "
                          "ownership and mapping and discards private set and output on failure. No overflow "
                          "allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed logical graph updates.")

    def split_node_constant_updates_and_removals(block, args, *, reclaim_removed=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct phase buffers.")
        s.require(le(c(0), a(args, 7)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 13, 14, 17)))
        if reclaim_removed:
            s.require(le(c(0), a(args, 20)), state)
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 14)), c(16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 6)), "Measure logical removals.")
        s.require(eq(g.binary("remainder", v(length), c(24)), c(0)), state)
        removal_count = s.declare(g.binary("divide", v(length), c(24)), "Count logical removals.")
        s.require(le(v(removal_count), a(args, 7)), state)
        updated = s.declare(g.call(split_node_constant_graph_function, split_node_constant_graph_arguments,
            (*(a(args, index) for index in range(6)), g.binary("subtract", a(args, 7), v(removal_count)),
             *(a(args, index) for index in range(8, 14)), *(a(args, index) for index in range(15, 20)))),
            "Stage and validate graph updates with the remaining shared budget.")
        removed = s.declare(call(68, 209 if reclaim_removed else 67,
                                 a(args, 0), a(args, 1), a(args, 2), a(args, 6), v(removal_count),
                                 *(a(args, index) for index in range(8, 15)),
                                 *((a(args, 17), a(args, 20)) if reclaim_removed else ())),
                            "Stage and validate graph removals.")
        s.require(eq(v(removed), v(removal_count)), state)
        return g.binary("add", v(updated), v(removed)), s.position

    split_node_constant_removals_function, split_node_constant_removals_arguments = g.function(
        18, ("int64",) * 20, "int64", "Stage split node and constant updates and removals.",
        split_node_constant_updates_and_removals,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct logical node updates as in operation 11.",
                              "Distinct logical constant updates as in operation 16.",
                              "Distinct graph-update stream as in operation 17.",
                              "Distinct logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.", "Nonnegative maximum constant leaf splits."),
        result_intention=("Total graph updates and removals. Each phase validates the graph; caller proves "
                          "ownership and mapping and discards private set and outputs on failure. "
                          "No overflow allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")

    def split_creation_node_constant_phases(block, args, *, reclaim_removed=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (8, 9, 10, 11, 12, 13, 16, 17, 19, 20, 21, 22):
            s.require(le(c(0), a(args, index)), state)
        if reclaim_removed:
            s.require(le(c(0), a(args, 24)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 7, 14, 15, 18, 23)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        for index in (14, 15, 23):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        s.require(eq(g.binary("remainder", g.native_call(6, 11, a(args, 18)), c(32)), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 10)), state)
        created = s.declare(c(0), "Count completed logical creations.")
        changed = s.declare(c(0), "Count completed updates and removals.")
        empty_updates = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty update stream.")
        body, release_updates = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        empty_removals = body.declare(g.native_call(6, 10, c(0)), "Allocate the empty removal stream.")
        phases, release_removals = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phases.edge(g.assign(created, g.call(split_graph_phases_function, split_graph_phases_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(empty_updates), v(empty_removals),
             *(a(args, index) for index in range(8, 19)), a(args, 19),
             c(0), c(0), c(0), c(0), c(0), c(0), a(args, 20), a(args, 23)))))
        phases.require(le(v(created), a(args, 8)), state)
        removal_function, removal_arguments = ((split_reclaim_removals_function, split_reclaim_removals_arguments)
                                               if reclaim_removed else
                                               (split_node_constant_removals_function,
                                                split_node_constant_removals_arguments))
        phases.edge(g.assign(changed, g.call(removal_function, removal_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6), a(args, 7),
             g.binary("subtract", a(args, 8), v(created)), *(a(args, index) for index in range(9, 19)),
             a(args, 21), a(args, 22), *((a(args, 24),) if reclaim_removed else ())))))
        release_removals.edge(g.native_call(6, 17, v(empty_removals)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phases.block, release_removals.block)))
        release_updates.edge(g.native_call(6, 17, v(empty_updates)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_updates.block)))
        return g.binary("add", v(created), v(changed)), s.position

    split_joint_creation_function, split_joint_creation_arguments = g.function(
        19, ("int64",) * 24, "int64", "Stage split creations, node and constant updates and removals.",
        split_creation_node_constant_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct logical node updates as in operation 11.",
                              "Distinct logical constant updates as in operation 16.",
                              "Distinct graph-update stream as in operation 17.",
                              "Distinct logical removal stream as in operation 18.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node leaf splits.", "Nonnegative maximum constant leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts."),
        result_intention=("Total logical creations, updates and removals. Each phase validates the graph. "
                          "Caller proves ownership and mapping and discards private set and outputs on failure. "
                          "No update overflow allocation/reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed logical graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:209.")
    prototype, arguments = g.prototype(("int64",) * 14, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 209,
                      "source": 0, "bundle_version": None})
    split_imports[68, 209] = function, arguments

    split_reclaim_removals_function, split_reclaim_removals_arguments = g.function(
        20, ("int64",) * 21, "int64",
        "Stage split graph updates and reclaim removed overflow chains.",
        lambda block, args: split_node_constant_updates_and_removals(block, args, reclaim_removed=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct logical node updates as in operation 11.",
                              "Distinct logical constant updates as in operation 16.",
                              "Distinct graph-update stream as in operation 17.",
                              "Distinct logical removal stream as in 68:209.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.", "Nonnegative maximum constant leaf splits.",
                              "Nonnegative maximum retired overflow pages per record."),
        result_intention=("Total graph updates and removals. Updates require inline old and new records; "
                          "removed overflow chains are retired. Each phase validates the graph; caller proves "
                          "ownership and mapping and discards private set and outputs on failure. "
                          "No update overflow allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")
    reclaim_joint_creation_function, reclaim_joint_creation_arguments = g.function(
        21, ("int64",) * 25, "int64",
        "Stage split creations and updates while reclaiming removed overflow chains.",
        lambda block, args: split_creation_node_constant_phases(block, args, reclaim_removed=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct logical node updates as in operation 11.",
                              "Distinct logical constant updates as in operation 16.",
                              "Distinct graph-update stream as in operation 17.",
                              "Distinct logical removal stream as in 68:209.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative cumulative node intention byte limit.",
                              "Nonnegative cumulative encoded constant byte limit.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative creation leaf split limit.", "Nonnegative node update leaf split limit.",
                              "Nonnegative constant update leaf split limit.",
                              "Distinct 16-byte output receiving created node and edge counts.",
                              "Nonnegative maximum retired overflow pages per record."),
        result_intention=("Total logical creations, updates and removals. Updates require inline old and new "
                          "records; removed overflow chains are retired. Each phase validates the graph. Caller "
                          "proves ownership and mapping and discards private set and outputs on failure. "
                          "No update overflow allocation or reclamation, indexed updates or publication."),
        return_argument_intention="The number of completed logical graph operations.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph library 68:169.")
    prototype, arguments = g.prototype(("int64",) * 15, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 169,
                      "source": 0, "bundle_version": None})
    split_imports[68, 169] = function, arguments
    split_overflow_functions = {}
    split_overflow_functions[3] = g.function(
        22, ("int64",) * 17, "int64",
        "Stage split inline node updates and overflow-capable constant updates.",
        lambda block, args: split_node_graph_updates(block, args, constant_overflow=169),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct graph-update stream as in 68:80, excluding node family zero.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.",
                              "Nonnegative maximum allocated or retired overflow pages per constant."),
        result_intention=("Total node and other graph updates. Node updates require inline old and new "
                          "records and can split. Constant updates can allocate and retire overflow chains "
                          "but cannot split. Caller validates ownership and mapping and discards private "
                          "set and output on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph updates.")
    for operation in (167, 121):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call graph library 68:{operation}.")
        prototype, arguments = g.prototype(("int64",) * 15, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 68, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[68, operation] = function, arguments
    for external, operation, description in (
            (23, 167, "allocate constant overflow; old overflow records are rejected"),
            (24, 121, "retire old constant overflow; new overflow records are rejected")):
        split_overflow_functions[1 if external == 23 else 2] = g.function(
            external, ("int64",) * 17, "int64",
            f"Stage split inline node updates and {description}.",
            lambda block, args, operation=operation: split_node_graph_updates(
                block, args, constant_overflow=operation),
            parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                  "Distinct caller-validated catalog directory page.",
                                  "Catalog table count, nine or ten.",
                                  "Distinct stable logical node-update stream accepted by operation 11.",
                                  "Distinct graph-update stream as in 68:80, excluding node family zero.",
                                  "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                  "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                  "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                  "Distinct 16-byte output receiving final record bytes and count.",
                                  "Nonnegative maximum cumulative node intention bytes.",
                                  "Nonnegative maximum cumulative encoded constant bytes.",
                                  "Distinct caller-validated bitmap descriptor sequence.",
                                  "Nonnegative maximum node leaf splits.",
                                  "Nonnegative maximum allocated or retired overflow pages per constant."),
            result_intention=(f"Total node and other graph updates. Node records must be inline and can split; "
                              f"constant updates {description} and cannot split. Caller validates ownership "
                              "and mapping and discards private set and output on failure. "
                              "No indexed updates or publication."),
            return_argument_intention="The number of completed graph updates.")

    def split_overflow_updates_and_removals(block, args, *, reclaim_nodes=False, allocate_nodes=False):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        for index in (6, 18, 19, 20):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 19), c(3)), state)
        s.require(le(a(args, 20), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 12, 13, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 13)), c(16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 5)), "Measure logical removals.")
        s.require(eq(g.binary("remainder", v(length), c(24)), c(0)), state)
        removal_count = s.declare(g.binary("divide", v(length), c(24)), "Count logical removals.")
        s.require(le(v(removal_count), a(args, 6)), state)
        updated = s.declare(c(0), "Count staged graph updates.")
        for mode in range(4):
            selected, _ = s.branch(eq(a(args, 19), c(mode)))
            function, arguments = ((node_allocation_graph_functions[mode] if allocate_nodes and mode in (1, 3) else
                                    node_reclaim_graph_functions[mode] if reclaim_nodes and mode >= 2 else
                                    (split_graph_updates_function, split_graph_updates_arguments) if mode == 0 else
                                    split_overflow_functions[mode]))
            update_args = (*(a(args, index) for index in range(5)),
                           g.binary("subtract", a(args, 6), v(removal_count)),
                           *(a(args, index) for index in range(7, 13)),
                           *(a(args, index) for index in range(14, 18)))
            selected.edge(g.assign(updated, g.call(
                function, arguments, update_args + ((a(args, 18),) if mode else ()))))
        removed = s.declare(c(0), "Count staged graph removals.")
        reclaim, keep = s.branch(eq(a(args, 20), c(1)))
        def removal_args():
            return (a(args, 0), a(args, 1), a(args, 2), a(args, 5), v(removal_count),
                    *(a(args, index) for index in range(7, 14)))

        reclaim.edge(g.assign(removed, call(68, 209, *removal_args(), a(args, 16), a(args, 18))))
        keep.edge(g.assign(removed, call(68, 67, *removal_args())))
        s.require(eq(v(removed), v(removal_count)), state)
        return g.binary("add", v(updated), v(removed)), s.position

    split_overflow_removals_function, split_overflow_removals_arguments = g.function(
        25, ("int64",) * 21, "int64",
        "Stage split-node graph updates and removals with independent overflow modes.",
        split_overflow_updates_and_removals,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Constant overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total graph updates and removals. Node updates must be inline and can split; "
                          "constant updates cannot split. Each phase validates the graph; caller proves "
                          "ownership and mapping and discards private set and outputs on failure. "
                          "No indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")
    overflow_node_creation_function, overflow_node_creation_arguments = g.function(
        26, ("int64",) * 25, "int64",
        "Stage split creations and node updates with independent overflow modes.",
        lambda block, args: split_creation_and_node_phases(block, args, constant_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct stable logical node-update stream accepted by operation 11.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node update leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts.",
                              "Nonnegative maximum allocated or retired overflow pages per update or removal.",
                              "Constant overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total logical creations, updates and removals. Node updates must be inline and can "
                          "split; constant updates cannot split. Each phase validates the graph; caller proves "
                          "ownership and mapping and discards private set and outputs on failure. "
                          "No indexed updates or publication."),
        return_argument_intention="The number of completed graph operations.")

    for library, operation, count in ((11, 6, 1), (21, 5, 5), (23, 5, 1), (68, 6, 13)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call storage library {library}:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": library, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[library, operation] = function, arguments

    def retire_overflow_scoped(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the stable view and distinct caller buffers.")
        s.require(g.binary("less", c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), a(args, 1))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(length), c(32)), c(0)), state)
        pages = s.declare(call(11, 6, v(cache)), "Measure the fixed-size file.")
        ids = s.declare(call(7, 1, g.binary("divide", v(length), c(32))), "Allocate bitmap-ID workspace.")
        count = s.declare(c(0), "Count retired overflow pages.")
        body, release_ids = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))

        def allocate(steps, sizes, scratch=()):
            if not sizes:
                descriptor, verify, overflow, bitmap, target, indexes, images, markers = scratch
                steps.edge(g.assign(count, call(68, 6, a(args, 0), a(args, 1), descriptor, v(ids), verify,
                                                a(args, 2), a(args, 3), overflow, bitmap, target,
                                                indexes, images, markers)))
                return
            handle = steps.declare(g.native_call(6, 10, sizes[0]), "Allocate a scoped retirement workspace.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, sizes[1:], (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(body, (c(32), c(4096), c(4096), c(4096), c(4096), c(8), c(4096), v(pages)))
        release_ids.edge(call(7, 10, v(ids)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_ids.block)))
        return v(count), s.position

    scoped_retire_function, scoped_retire_arguments = g.function(
        27, ("int64",) * 4, "int64", "Retire a bounded overflow chain with scoped workspaces.",
        retire_overflow_scoped,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Positive first page of the retired chain.",
                              "Nonnegative maximum retired overflow pages."),
        result_intention=("Number of retired pages. Caller proves ownership, removes the old reference "
                          "and discards the private set on failure; no publication."),
        return_argument_intention="Number of retired overflow pages.")
    reclaim_node_function, reclaim_node_arguments = g.function(
        28, ("int64",) * 23, "int64", "Stage split inline node replacements and reclaim old overflow.",
        lambda block, args: update_inline_nodes(block, args, reclaim_old=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Caller-validated node tree root page ID.",
                              "Distinct stable logical node-update stream accepted by library 68:71.",
                              *creation_intentions[4:17], "Nonnegative maximum staged pages.",
                              "Distinct 4096-byte leaf workspace.", "Nonnegative maximum node record bytes.",
                              "Nonnegative maximum updates.", "Nonnegative maximum intention bytes.",
                              "Nonnegative maximum leaf splits.",
                              "Nonnegative maximum retired overflow pages per replacement."),
        result_intention=("Number of ordered updates. Old nodes may be inline or overflow; new nodes must be "
                          "inline. Caller proves ownership, mapping and reservations, validates the graph and "
                          "discards the private set and scratch on failure. No indexes or publication."),
        return_argument_intention="The number of completed node updates.")
    node_reclaim_graph_functions = {}
    for external, constant_operation, description in (
            (29, 121, "retire old constant overflow; new overflow records are rejected"),
            (30, 169, "allocate and retire constant overflow")):
        node_reclaim_graph_functions[external - 27] = g.function(
            external, ("int64",) * 17, "int64",
            f"Stage split node updates with old overflow reclamation and {description}.",
            lambda block, args, constant_operation=constant_operation: split_node_graph_updates(
                block, args, constant_overflow=constant_operation, reclaim_node=True),
            parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                  "Distinct caller-validated catalog directory page.",
                                  "Catalog table count, nine or ten.",
                                  "Distinct stable logical node-update stream accepted by operation 28.",
                                  "Distinct graph-update stream as in 68:80, excluding node family zero.",
                                  "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                  "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                  "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                  "Distinct 16-byte output receiving final record bytes and count.",
                                  "Nonnegative maximum cumulative node intention bytes.",
                                  "Nonnegative maximum cumulative encoded constant bytes.",
                                  "Distinct caller-validated bitmap descriptor sequence.",
                                  "Nonnegative maximum node leaf splits.",
                                  "Nonnegative maximum allocated or retired overflow pages per record."),
            result_intention=(f"Total node and other graph updates. New node records must be inline; old "
                              f"node overflow is retired. Constant updates {description} and cannot split. "
                              "Caller validates ownership and mapping and discards private set and output "
                              "on failure. No indexed updates or publication."),
            return_argument_intention="The number of completed graph updates.")
    node_reclaim_removals_function, node_reclaim_removals_arguments = g.function(
        31, ("int64",) * 21, "int64",
        "Stage split-node graph updates and removals with old-node overflow reclamation.",
        lambda block, args: split_overflow_updates_and_removals(block, args, reclaim_nodes=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 28.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total graph updates and removals. Node replacements can split and must be inline; "
                          "modes two and three reclaim old node overflow. Constant updates cannot split. "
                          "Each phase validates the graph; caller proves ownership and mapping and discards "
                          "private set and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")
    reclaim_node_creation_function, reclaim_node_creation_arguments = g.function(
        32, ("int64",) * 25, "int64",
        "Stage split creations and node updates with old-node overflow reclamation.",
        lambda block, args: split_creation_and_node_phases(
            block, args, constant_overflow=True, reclaim_nodes=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct stable logical node-update stream accepted by operation 28.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node update leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts.",
                              "Nonnegative maximum allocated or retired overflow pages per update or removal.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total logical creations, updates and removals. Node replacements can split and "
                          "must be inline; modes two and three reclaim old node overflow. Constant updates "
                          "cannot split. Each phase validates the graph; caller proves ownership and mapping "
                          "and discards private set and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph operations.")
    function = g.node(K.EXTERNAL_FUNCTION, "Call storage library 68:141.")
    prototype, arguments = g.prototype(("int64",) * 12, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 68, "external_id": 141,
                      "source": 0, "bundle_version": None})
    split_imports[68, 141] = function, arguments
    allocated_node_functions = {}
    for external, reclaim, description in (
            (33, False, "rejects old overflow nodes"),
            (34, True, "reclaims old overflow nodes")):
        allocated_node_functions[reclaim] = g.function(
            external, ("int64",) * 24, "int64",
            f"Stage split node replacements with overflow allocation; {description}.",
            lambda block, args, reclaim=reclaim: update_inline_nodes(
                block, args, reclaim_old=reclaim, allocate_new=True),
            parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                  "Caller-validated node tree root page ID.",
                                  "Distinct stable logical node-update stream accepted by library 68:71.",
                                  *creation_intentions[4:17], "Nonnegative maximum staged pages.",
                                  "Distinct 4096-byte leaf workspace.", "Nonnegative maximum node record bytes.",
                                  "Nonnegative maximum updates.", "Nonnegative maximum intention bytes.",
                                  "Nonnegative maximum leaf splits.",
                                  "Nonnegative maximum allocated or retired overflow pages per replacement.",
                                  "Catalog table count, nine or ten."),
            result_intention=(f"Number of ordered updates. New nodes may be inline or allocated overflow; "
                              f"this operation {description}. Caller proves ownership, mapping and reservations, "
                              "validates the graph and discards the private set and scratch on failure. "
                              "No indexes or publication."),
            return_argument_intention="The number of completed node updates.")
    node_allocation_graph_functions = {}
    for external, reclaim, constant_operation, description in (
            (35, False, 167, "allocate new node and constant overflow; reject old overflow"),
            (36, True, 169, "allocate new and reclaim old node and constant overflow")):
        node_allocation_graph_functions[3 if reclaim else 1] = g.function(
            external, ("int64",) * 17, "int64",
            f"Stage split graph updates and {description}.",
            lambda block, args, reclaim=reclaim, constant_operation=constant_operation: split_node_graph_updates(
                block, args, constant_overflow=constant_operation, reclaim_node=reclaim, allocate_node=True),
            parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                  "Distinct caller-validated catalog directory page.",
                                  "Catalog table count, nine or ten.",
                                  "Distinct stable logical node-update stream accepted by operation 33 or 34.",
                                  "Distinct graph-update stream as in 68:80, excluding node family zero.",
                                  "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                  "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                  "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                  "Distinct 16-byte output receiving final record bytes and count.",
                                  "Nonnegative maximum cumulative node intention bytes.",
                                  "Nonnegative maximum cumulative encoded constant bytes.",
                                  "Distinct caller-validated bitmap descriptor sequence.",
                                  "Nonnegative maximum node leaf splits.",
                                  "Nonnegative maximum allocated or retired overflow pages per record."),
            result_intention=(f"Total node and other graph updates: {description}. Node updates may split; "
                              "constant updates cannot split. Caller validates ownership and mapping and "
                              "discards private set and output on failure. No indexed updates or publication."),
            return_argument_intention="The number of completed graph updates.")
    node_allocation_removals_function, node_allocation_removals_arguments = g.function(
        37, ("int64",) * 21, "int64",
        "Stage split-node graph updates and removals with update overflow allocation.",
        lambda block, args: split_overflow_updates_and_removals(
            block, args, reclaim_nodes=True, allocate_nodes=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable logical node-update stream accepted by operation 33 or 34.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total graph updates and removals. Node updates may split; constant updates cannot "
                          "split. The update mode controls node and constant overflow allocation and reclamation. "
                          "Each phase validates the graph; caller proves ownership and mapping and discards "
                          "private set and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")
    allocate_node_creation_function, allocate_node_creation_arguments = g.function(
        38, ("int64",) * 25, "int64",
        "Stage split creations and node updates with update overflow allocation.",
        lambda block, args: split_creation_and_node_phases(
            block, args, constant_overflow=True, reclaim_nodes=True, allocate_nodes=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct stable physical creation stream as in operation 8.",
                              "Distinct stable logical node-update stream accepted by operation 33 or 34.",
                              "Distinct stable graph-update stream as in 68:80, excluding node family zero.",
                              "Distinct stable logical removal stream as in 68:67.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node update leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts.",
                              "Nonnegative maximum allocated or retired overflow pages per update or removal.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total logical creations, updates and removals. Node updates may split; constant "
                          "updates cannot split. The update mode controls node and constant overflow allocation "
                          "and reclamation. Each phase validates the graph; caller proves ownership and mapping "
                          "and discards private set and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph operations.")
    constant_overflow_functions = {}
    for external, reclaim, allocate, description in (
            (39, True, False, "reclaims old overflow and rejects new overflow"),
            (40, False, True, "allocates new overflow and rejects old overflow"),
            (41, True, True, "allocates new and reclaims old overflow")):
        constant_overflow_functions[int(allocate) + 2 * int(reclaim)] = g.function(
            external, ("int64",) * 24, "int64",
            f"Stage split constant updates that {description}.",
            lambda block, args, reclaim=reclaim, allocate=allocate: update_inline_constants(
                block, args, reclaim_old=reclaim, allocate_new=allocate),
            parameter_intentions=creation_intentions[:3] +
                                 ("Distinct logical constant update stream accepted by library 68:76.",) +
                                 creation_intentions[4:19] +
                                 ("Nonnegative maximum updates.", "Nonnegative maximum encoded constant bytes.",
                                  "Nonnegative maximum constant leaf splits.", "Nonnegative maximum record bytes.",
                                  "Nonnegative maximum allocated or retired overflow pages per replacement."),
            result_intention=(f"Number of ordered updates; {description}. Caller proves ownership, mapping and "
                              "reservations, validates the graph and discards the private set and scratch on "
                              "failure. No indexes or publication."),
            return_argument_intention="The number of completed constant updates.")
    joint_overflow_graph_functions = {}
    for external, mode, description in (
            (42, 1, "allocate new node and constant overflow; reject old overflow"),
            (43, 2, "reclaim old node and constant overflow; reject new overflow"),
            (44, 3, "allocate new and reclaim old node and constant overflow")):
        joint_overflow_graph_functions[mode] = g.function(
            external, ("int64",) * 19, "int64",
            f"Stage split node and constant updates and {description}.",
            lambda block, args, mode=mode: split_node_constant_graph_updates(block, args, overflow_mode=mode),
            parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                                  "Distinct caller-validated catalog directory page.",
                                  "Catalog table count, nine or ten.",
                                  "Distinct stable logical node-update stream accepted by library 68:71.",
                                  "Distinct stable logical constant-update stream accepted by library 68:76.",
                                  "Distinct graph-update stream excluding node and constant families.",
                                  "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                                  "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                                  "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                                  "Distinct 16-byte output receiving final record bytes and count.",
                                  "Nonnegative maximum cumulative node intention bytes.",
                                  "Nonnegative maximum cumulative encoded constant bytes.",
                                  "Distinct caller-validated bitmap descriptor sequence.",
                                  "Nonnegative maximum node leaf splits.",
                                  "Nonnegative maximum constant leaf splits.",
                                  "Nonnegative maximum allocated or retired overflow pages per record."),
            result_intention=(f"Total node, constant and other graph updates: {description}. Node and constant "
                              "updates may split. Caller validates ownership and mapping and discards private "
                              "set and output on failure. No indexed updates or publication."),
            return_argument_intention="The number of completed graph updates.")
    def joint_overflow_updates_and_removals(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        for index in (7, 20, 21, 22):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 21), c(3)), state)
        s.require(le(a(args, 22), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 13, 14, 17)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 14)), c(16)), state)
        length = s.declare(g.native_call(6, 11, a(args, 6)), "Measure logical removals.")
        s.require(eq(g.binary("remainder", v(length), c(24)), c(0)), state)
        removal_count = s.declare(g.binary("divide", v(length), c(24)), "Count logical removals.")
        s.require(le(v(removal_count), a(args, 7)), state)
        updated = s.declare(c(0), "Count staged graph updates.")
        update_args = (*(a(args, index) for index in range(6)),
                       g.binary("subtract", a(args, 7), v(removal_count)),
                       *(a(args, index) for index in range(8, 14)), *(a(args, index) for index in range(15, 20)))
        for mode in range(4):
            selected, _ = s.branch(eq(a(args, 21), c(mode)))
            function, arguments = ((split_node_constant_graph_function, split_node_constant_graph_arguments)
                                   if mode == 0 else joint_overflow_graph_functions[mode])
            selected.edge(g.assign(updated, g.call(
                function, arguments, update_args + ((a(args, 20),) if mode else ()))))
        removed = s.declare(c(0), "Count staged graph removals.")
        reclaim, keep = s.branch(eq(a(args, 22), c(1)))
        removal_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 6), v(removal_count),
                        *(a(args, index) for index in range(8, 15)))
        reclaim.edge(g.assign(removed, call(68, 209, *removal_args, a(args, 17), a(args, 20))))
        keep.edge(g.assign(removed, call(68, 67, *removal_args)))
        s.require(eq(v(removed), v(removal_count)), state)
        return g.binary("add", v(updated), v(removed)), s.position

    joint_overflow_removals_function, joint_overflow_removals_arguments = g.function(
        45, ("int64",) * 23, "int64",
        "Stage joint split updates and removals with independent overflow modes.",
        joint_overflow_updates_and_removals,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct logical node update stream.", "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum node leaf splits.", "Nonnegative maximum constant leaf splits.",
                              "Nonnegative maximum allocated or retired overflow pages per record.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total graph updates and removals. Node and constant updates may split. Each phase "
                          "validates the graph; caller proves ownership and mapping and discards private set "
                          "and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph updates and removals.")

    def joint_overflow_creation_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct phase buffers.")
        s.require(eq(g.binary("add", eq(a(args, 2), c(9)), eq(a(args, 2), c(10))), c(1)), state)
        for index in (8, 9, 10, 11, 12, 13, 16, 17, 19, 20, 21, 22, 24, 25, 26):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 25), c(3)), state)
        s.require(le(a(args, 26), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 6, 7, 14, 15, 18, 23)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        s.require(eq(g.native_call(6, 11, a(args, 1)), c(4096)), state)
        for index in (14, 15, 23):
            s.require(eq(g.native_call(6, 11, a(args, index)), c(16)), state)
        s.require(eq(g.binary("remainder", g.native_call(6, 11, a(args, 18)), c(32)), c(0)), state)
        s.require(le(call(18, 3, a(args, 0)), a(args, 10)), state)
        created = s.declare(c(0), "Count completed logical creations.")
        changed = s.declare(c(0), "Count completed updates and removals.")
        empty_updates = s.declare(g.native_call(6, 10, c(0)), "Allocate the empty update stream.")
        body, release_updates = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        empty_removals = body.declare(g.native_call(6, 10, c(0)), "Allocate the empty removal stream.")
        phases, release_removals = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phases.edge(g.assign(created, g.call(split_graph_phases_function, split_graph_phases_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(empty_updates), v(empty_removals),
             *(a(args, index) for index in range(8, 19)), a(args, 19),
             c(0), c(0), c(0), c(0), c(0), c(0), a(args, 20), a(args, 23)))))
        phases.require(le(v(created), a(args, 8)), state)
        phases.edge(g.assign(changed, g.call(joint_overflow_removals_function, joint_overflow_removals_arguments,
            (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 5), a(args, 6), a(args, 7),
             g.binary("subtract", a(args, 8), v(created)), *(a(args, index) for index in range(9, 19)),
             a(args, 21), a(args, 22), a(args, 24), a(args, 25), a(args, 26)))))
        release_removals.edge(g.native_call(6, 17, v(empty_removals)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phases.block, release_removals.block)))
        release_updates.edge(g.native_call(6, 17, v(empty_updates)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_updates.block)))
        return g.binary("add", v(created), v(changed)), s.position

    joint_overflow_creation_function, joint_overflow_creation_arguments = g.function(
        46, ("int64",) * 27, "int64",
        "Stage split creations and joint split updates with independent overflow modes.",
        joint_overflow_creation_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Nonnegative maximum cumulative node intention bytes.",
                              "Nonnegative maximum cumulative encoded constant bytes.",
                              "Distinct caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation overflow pages per record.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum node update leaf splits.",
                              "Nonnegative maximum constant update leaf splits.",
                              "Distinct 16-byte output receiving created node and edge counts.",
                              "Nonnegative maximum allocated or retired overflow pages per update or removal.",
                              "Update overflow mode: zero neither, one allocate, two reclaim, three both.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Total logical creations, updates and removals. Node and constant updates may split. "
                          "Each phase validates the graph; caller proves ownership and mapping and discards "
                          "private set and outputs on failure. No indexed updates or publication."),
        return_argument_intention="The number of completed graph operations.")
    binding_insert_function, binding_insert_arguments = g.function(
        47, ("int64",) * 22, "int64",
        "Insert physical public export and library import records with bounded splits.",
        lambda block, args: insert_creation_records(block, args, binding_only=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical binding stream: table, positive key, byte length and record.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Nonnegative maximum record count.", "Nonnegative maximum total record bytes.",
                              "Nonnegative maximum newly split leaves."),
        result_intention=("Number of newly inserted bindings. Only tables six and seven are accepted; existing "
                          "keys are rejected. Caller validates binding semantics, graph references, ownership, "
                          "mapping and reservations and discards the private set on failure. No publication."),
        return_argument_intention="The number of inserted binding records.")

    def graph_phases_with_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct graph and binding buffers.")
        s.require(le(c(0), a(args, 8)), state)
        s.require(le(c(0), a(args, 28)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 27)), "Measure physical binding records.")
        offset = s.declare(c(0), "Track the next framed binding.")
        count = s.declare(c(0), "Count bindings against the shared operation limit.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 8)), state)
        entries.require(le(c(24), g.binary("subtract", v(length), v(offset))), state)
        size = entries.declare(call(9, 14, a(args, 27), g.binary("add", v(offset), c(16))),
                               "Read the binding record size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(24))))
        entries.require(le(v(size), g.binary("subtract", v(length), v(offset))), state)
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        graph_args = tuple(a(args, index) if index != 8 else g.binary("subtract", a(args, 8), v(count))
                           for index in range(27))
        changed = s.declare(g.call(joint_overflow_creation_function, joint_overflow_creation_arguments, graph_args),
                            "Stage and validate graph phases before bindings.")
        descriptors = s.declare(g.native_call(6, 11, a(args, 18)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(descriptors), c(32)), c(0)), state)
        vector = s.declare(call(7, 1, g.binary("divide", v(descriptors), c(32))),
                           "Allocate the bitmap-owner vector.")
        body, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        sizes = (32, 4096, 4096, 4096, 4096, 4096, 4096, 4096, 16, 8192, 8, 4096)

        def allocate(steps, index, scratch):
            if index == len(sizes):
                descriptor, verify, root, leaf, left, right, bitmap, target, indexes, images, planned, work = scratch
                inserted = steps.declare(g.call(binding_insert_function, binding_insert_arguments,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 27), a(args, 18), descriptor, v(vector),
                     verify, root, leaf, left, right, bitmap, target, indexes, images, planned, a(args, 10),
                     work, v(count), a(args, 12), a(args, 28))), "Insert the physical binding records.")
                steps.require(eq(v(inserted), v(count)), state)
                steps.edge(call(68, 56, a(args, 0), a(args, 1), a(args, 2), a(args, 11), a(args, 9),
                                a(args, 12), a(args, 13), a(args, 14)))
                return
            handle = steps.declare(g.native_call(6, 10, c(sizes[index])),
                                   f"Allocate binding-phase workspace {index + 1}.")
            inner, cleanup = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, index + 1, (*scratch, v(handle)))
            cleanup.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, cleanup.block)))

        allocate(body, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_vector.block)))
        return g.binary("add", v(changed), v(count)), s.position

    binding_phase_function, binding_phase_arguments = g.function(
        48, ("int64",) * 29, "int64",
        "Stage split graph phases followed by split-capable binding inserts.",
        graph_phases_with_bindings,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct physical graph creation stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct bitmap descriptor sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits."),
        result_intention=("Total graph operations and newly inserted bindings. Graph phases precede binding "
                          "inserts and each intermediate draft must be valid. Caller validates ownership, "
                          "reservations and executable/library semantics and discards failed private drafts "
                          "and outputs. No index edits or publication."),
        return_argument_intention="The number of completed graph operations and binding inserts.")

    for operation, count in ((1, 3), (5, 5)):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call binding codec 39:{operation}.")
        prototype, arguments = g.prototype(("int64",) * count, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 39, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[39, operation] = function, arguments

    def encode_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical binding stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        s.require(le(c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical binding fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        s.require(eq(g.binary("remainder", v(length), c(48)), c(0)), state)
        s.require(le(g.binary("divide", v(length), c(48)), a(args, 2)), state)
        offset = s.declare(c(0), "Track the next logical binding.")
        output = s.declare(c(0), "Track the next physical frame.")
        total = s.declare(c(0), "Count encoded record bytes.")
        export_record = s.declare(g.native_call(6, 10, c(24)), "Allocate the export record.")
        outer, release_export = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        import_record = outer.declare(g.native_call(6, 10, c(40)), "Allocate the import record.")
        body, release_import = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        entries = body.loop(g.binary("less", v(offset), v(length)))
        fields = [entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(index * 8))),
                                  "Read a logical binding field.") for index in range(6)]
        table, node, external, library, source, version = (v(field) for field in fields)
        entries.require(g.binary("less", c(0), node), state)
        entries.require(g.binary("less", c(0), external), state)
        is_export, is_import = entries.branch(eq(table, c(6)))
        is_export.require(eq(library, c(0)), state)
        is_export.require(eq(source, c(0)), state)
        is_export.require(eq(version, c(0)), state)
        is_export.require(le(c(24), g.binary("subtract", a(args, 3), v(total))), state)
        is_export.require(le(c(48), g.binary("subtract", v(capacity), v(output))), state)
        is_export.edge(call(39, 1, c(1), external, v(export_record)))
        is_import.require(eq(table, c(7)), state)
        is_import.require(le(c(40), g.binary("subtract", a(args, 3), v(total))), state)
        is_import.require(le(c(64), g.binary("subtract", v(capacity), v(output))), state)
        is_import.edge(call(39, 5, library, external, source, version, v(import_record)))
        for branch, record, size in ((is_export, v(export_record), 24), (is_import, v(import_record), 40)):
            branch.edge(call(9, 15, a(args, 1), v(output), table))
            branch.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(8)), node))
            branch.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(16)), c(size)))
            branch.edge(g.native_call(6, 15, record, c(0), a(args, 1),
                                      g.binary("add", v(output), c(24)), c(size)))
            branch.edge(g.assign(output, g.binary("add", v(output), c(24 + size))))
            branch.edge(g.assign(total, g.binary("add", v(total), c(size))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(48))))
        release_import.edge(g.native_call(6, 17, v(import_record)))
        outer.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, release_import.block)))
        release_export.edge(g.native_call(6, 17, v(export_record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (outer.block, release_export.block)))
        return v(output), s.position

    binding_encode_function, binding_encode_arguments = g.function(
        49, ("int64",) * 4, "int64", "Encode bounded logical binding fields as physical insertion frames.",
        encode_bindings,
        parameter_intentions=("Distinct input of 48-byte table, node, external, library, source and version fields.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum binding count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers."),
        result_intention=("Bytes written as 79:47-compatible frames. Inputs and outputs are caller-owned; "
                          "discard output on failure. Caller checks standard-catalog membership, graph references, "
                          "binding semantics and reserved node IDs. This does not stage or publish."),
        return_argument_intention="Number of physical frame bytes written.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph codec 27:6.")
    prototype, arguments = g.prototype(("int64",) * 6, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 27, "external_id": 6,
                      "source": 0, "bundle_version": None})
    split_imports[27, 6] = function, arguments

    def encode_edges(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical edge stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        s.require(le(c(0), a(args, 2)), state)
        s.require(le(c(0), a(args, 3)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical edge fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        s.require(eq(g.binary("remainder", v(length), c(56)), c(0)), state)
        count = s.declare(g.binary("divide", v(length), c(56)), "Count logical edges.")
        s.require(le(v(count), a(args, 2)), state)
        s.require(le(v(count), g.binary("divide", a(args, 3), c(56))), state)
        s.require(le(v(count), g.binary("divide", v(capacity), c(80))), state)
        offset = s.declare(c(0), "Track the next logical edge.")
        output = s.declare(c(0), "Track the next physical frame.")
        record = s.declare(g.native_call(6, 10, c(56)), "Allocate the edge record.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        entries = body.loop(g.binary("less", v(offset), v(length)))
        fields = [entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(index * 8))),
                                  "Read a logical edge field.") for index in range(7)]
        for sign in (0, 5):
            entries.require(le(v(fields[sign]), c(1)), state)
        edge_id = entries.declare(v(fields[1]), "Decode the signed edge ID.")
        negative_id, _ = entries.branch(eq(v(fields[0]), c(1)))
        negative_id.edge(g.assign(edge_id, g.binary("subtract", g.binary("subtract", c(0), v(fields[1])), c(1))))
        position = entries.declare(v(fields[6]), "Decode the signed edge position.")
        negative_position, _ = entries.branch(eq(v(fields[5]), c(1)))
        negative_position.edge(g.assign(position, g.binary("subtract", g.binary("subtract", c(0), v(fields[6])), c(1))))
        table = entries.declare(c(3), "Select the signed edge table.")
        key = entries.declare(v(fields[1]), "Select the positive physical key.")
        negative, nonnegative = entries.branch(eq(v(fields[0]), c(1)))
        minimum, ordinary = negative.branch(eq(v(fields[1]), c(2**63 - 1)))
        minimum.edge(g.assign(table, c(9)))
        minimum.edge(g.assign(key, c(1)))
        ordinary.edge(g.assign(table, c(8)))
        ordinary.edge(g.assign(key, g.binary("add", v(fields[1]), c(1))))
        zero, _ = nonnegative.branch(eq(v(fields[1]), c(0)))
        zero.edge(g.assign(table, c(9)))
        zero.edge(g.assign(key, c(2)))
        entries.edge(call(27, 6, v(edge_id), v(fields[2]), v(fields[3]), v(fields[4]), v(position), v(record)))
        entries.edge(call(9, 15, a(args, 1), v(output), v(table)))
        entries.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(8)), v(key)))
        entries.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(16)), c(56)))
        entries.edge(g.native_call(6, 15, v(record), c(0), a(args, 1), g.binary("add", v(output), c(24)), c(56)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(56))))
        entries.edge(g.assign(output, g.binary("add", v(output), c(80))))
        release.edge(g.native_call(6, 17, v(record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(output), s.position

    edge_encode_function, edge_encode_arguments = g.function(
        50, ("int64",) * 4, "int64", "Encode bounded logical edges as physical insertion frames.",
        encode_edges,
        parameter_intentions=("Distinct input of 56-byte signed-ID, source, target, kind and signed-position fields.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum edge count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers."),
        result_intention=("Bytes written as 79:4 or 79:7-compatible frames. Signed fields use sign and "
                          "negative-one-minus-magnitude. Caller validates ownership, endpoints, graph "
                          "semantics and indexes, and discards output on failure. No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call graph codec 27:14.")
    prototype, arguments = g.prototype(("int64",) * 6, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 27, "external_id": 14,
                      "source": 0, "bundle_version": None})
    split_imports[27, 14] = function, arguments

    def encode_nodes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical node stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        for index in (2, 3, 4):
            s.require(le(c(0), a(args, index)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical node fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        offset = s.declare(c(0), "Track the next logical node.")
        output = s.declare(c(0), "Track the next physical frame.")
        count = s.declare(c(0), "Count encoded nodes.")
        total = s.declare(c(0), "Count encoded record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 2)), state)
        entries.require(le(c(32), g.binary("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(index * 8))),
                                  "Read a logical node field.") for index in range(4)]
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(32))))
        entries.require(g.binary("less", c(0), v(fields[0])), state)
        entries.require(le(v(fields[3]), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(fields[3]), c(2**63 - 33)), state)
        record_size = entries.declare(g.binary("add", v(fields[3]), c(32)), "Measure the node record.")
        entries.require(le(v(record_size), a(args, 4)), state)
        entries.require(le(v(record_size), g.binary("subtract", a(args, 3), v(total))), state)
        entries.require(le(c(24), g.binary("subtract", v(capacity), v(output))), state)
        entries.require(le(v(record_size),
                           g.binary("subtract", g.binary("subtract", v(capacity), v(output)), c(24))), state)
        allowed = c(0)
        for kind in K:
            if kind not in (K.INTEGER_CONSTANT, K.TEXT_CONSTANT, K.BYTES_CONSTANT):
                allowed = g.binary("add", allowed, eq(v(fields[1]), c(int(kind))))
        entries.require(eq(allowed, c(1)), state)
        record = entries.declare(g.native_call(6, 10, v(record_size)), "Allocate the exact node record.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(27, 14, v(fields[1]), v(fields[2]), a(args, 0), v(offset), v(fields[3]), v(record)))
        body.edge(call(9, 15, a(args, 1), v(output), c(2)))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(8)), v(fields[0])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(16)), v(record_size)))
        body.edge(g.native_call(6, 15, v(record), c(0), a(args, 1), g.binary("add", v(output), c(24)),
                                v(record_size)))
        release.edge(g.native_call(6, 17, v(record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, release.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(fields[3]))))
        entries.edge(g.assign(output, g.binary("add", g.binary("add", v(output), c(24)), v(record_size))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(record_size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(output), s.position

    node_encode_function, node_encode_arguments = g.function(
        51, ("int64",) * 5, "int64", "Encode bounded logical non-constant nodes as physical creation frames.",
        encode_nodes,
        parameter_intentions=("Distinct input of node ID, kind, activation, intention length and UTF-8 bytes.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum node count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers.",
                              "Nonnegative maximum bytes per encoded node record."),
        result_intention=("Bytes written as 79:4 or 79:7-compatible frames. Only non-constant node kinds are "
                          "accepted. Caller validates ownership, graph semantics and indexes and discards "
                          "output on failure. No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    function = g.node(K.EXTERNAL_FUNCTION, "Call integer codec 32:1.")
    prototype, arguments = g.prototype(("int64",) * 2, "int64")
    g.edge(function, prototype, 1, 0)
    g.imports.append({"local_node_id": function, "library_id": 32, "external_id": 1,
                      "source": 0, "bundle_version": None})
    split_imports[32, 1] = function, arguments

    def encode_integer_nodes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical integer stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        for index in (2, 3, 4):
            s.require(le(c(0), a(args, index)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical integer-node fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        offset = s.declare(c(0), "Track the next logical integer node.")
        output = s.declare(c(0), "Track the next physical frame.")
        count = s.declare(c(0), "Count encoded integer nodes.")
        total = s.declare(c(0), "Count encoded record bytes.")
        integer_record = s.declare(g.native_call(6, 10, c(24)), "Allocate the integer record.")
        outer, release_integer = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        entries = outer.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 2)), state)
        entries.require(le(c(40), g.binary("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(index * 8))),
                                  "Read a logical integer-node field.") for index in range(5)]
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(40))))
        entries.require(g.binary("less", c(0), v(fields[0])), state)
        entries.require(le(v(fields[2]), c(1)), state)
        entries.require(le(v(fields[4]), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(fields[4]), c(2**63 - 33)), state)
        node_size = entries.declare(g.binary("add", v(fields[4]), c(32)), "Measure the node record.")
        entries.require(le(c(24), a(args, 4)), state)
        entries.require(le(v(node_size), a(args, 4)), state)
        entries.require(le(c(24), g.binary("subtract", a(args, 3), v(total))), state)
        entries.require(le(v(node_size),
                           g.binary("subtract", g.binary("subtract", a(args, 3), v(total)), c(24))), state)
        entries.require(le(c(72), g.binary("subtract", v(capacity), v(output))), state)
        entries.require(le(v(node_size),
                           g.binary("subtract", g.binary("subtract", v(capacity), v(output)), c(72))), state)
        value = entries.declare(v(fields[3]), "Decode the signed integer value.")
        negative, _ = entries.branch(eq(v(fields[2]), c(1)))
        negative.edge(g.assign(value, g.binary("subtract", g.binary("subtract", c(0), v(fields[3])), c(1))))
        record = entries.declare(g.native_call(6, 10, v(node_size)), "Allocate the exact node record.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(27, 14, c(int(K.INTEGER_CONSTANT)), v(fields[1]), a(args, 0), v(offset),
                       v(fields[4]), v(record)))
        body.edge(call(32, 1, v(value), v(integer_record)))
        body.edge(call(9, 15, a(args, 1), v(output), c(2)))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(8)), v(fields[0])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(16)), v(node_size)))
        body.edge(g.native_call(6, 15, v(record), c(0), a(args, 1), g.binary("add", v(output), c(24)),
                                v(node_size)))
        constant_offset = body.declare(g.binary("add", g.binary("add", v(output), c(24)), v(node_size)),
                                       "Locate the integer constant frame.")
        body.edge(call(9, 15, a(args, 1), v(constant_offset), c(4)))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(constant_offset), c(8)), v(fields[0])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(constant_offset), c(16)), c(24)))
        body.edge(g.native_call(6, 15, v(integer_record), c(0), a(args, 1),
                                g.binary("add", v(constant_offset), c(24)), c(24)))
        release.edge(g.native_call(6, 17, v(record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (body.block, release.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(fields[4]))))
        entries.edge(g.assign(output, g.binary("add", g.binary("add", v(output), c(72)), v(node_size))))
        entries.edge(g.assign(total, g.binary("add", g.binary("add", v(total), c(24)), v(node_size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        release_integer.edge(g.native_call(6, 17, v(integer_record)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (outer.block, release_integer.block)))
        return v(output), s.position

    integer_encode_function, integer_encode_arguments = g.function(
        52, ("int64",) * 5, "int64", "Encode bounded logical integer nodes as physical creation frames.",
        encode_integer_nodes,
        parameter_intentions=("Distinct input of node ID, activation, signed value and UTF-8 intention fields.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum integer-node count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers.",
                              "Nonnegative maximum bytes per encoded node or integer record."),
        result_intention=("Bytes written as adjacent node and integer frames for 79:4 or 79:7. Signed values "
                          "use sign and negative-one-minus-magnitude. Caller validates ownership, graph "
                          "semantics and indexes and discards output on failure. No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    for operation in (3, 7):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call constant codec 32:{operation}.")
        prototype, arguments = g.prototype(("int64",) * 4, "int64")
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 32, "external_id": operation,
                          "source": 0, "bundle_version": None})
        split_imports[32, operation] = function, arguments

    def encode_constant_nodes(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical constant stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        for index in (2, 3, 4):
            s.require(le(c(0), a(args, index)), state)
        s.require(eq(g.binary("add", eq(a(args, 5), c(9)), eq(a(args, 5), c(10))), c(1)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical constant-node fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        offset = s.declare(c(0), "Track the next logical constant node.")
        output = s.declare(c(0), "Track the next physical frame.")
        count = s.declare(c(0), "Count encoded constant nodes.")
        total = s.declare(c(0), "Count encoded record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 2)), state)
        entries.require(le(c(40), g.binary("subtract", v(length), v(offset))), state)
        fields = [entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(index * 8))),
                                  "Read a logical constant-node field.") for index in range(5)]
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(40))))
        entries.require(g.binary("less", c(0), v(fields[0])), state)
        entries.require(eq(g.binary("add", eq(v(fields[2]), c(5)), eq(v(fields[2]), c(10))), c(1)), state)
        byte_value, _ = entries.branch(eq(v(fields[2]), c(10)))
        byte_value.require(eq(a(args, 5), c(10)), state)
        entries.require(le(v(fields[3]), g.binary("subtract", v(length), v(offset))), state)
        value_offset = entries.declare(g.binary("add", v(offset), v(fields[3])), "Locate the constant value.")
        entries.require(le(v(fields[4]), g.binary("subtract", v(length), v(value_offset))), state)
        entries.require(le(v(fields[3]), c(2**63 - 33)), state)
        entries.require(le(v(fields[4]), c(2**63 - 17)), state)
        node_size = entries.declare(g.binary("add", v(fields[3]), c(32)), "Measure the node record.")
        value_size = entries.declare(g.binary("add", v(fields[4]), c(16)), "Measure the constant record.")
        entries.require(le(v(node_size), a(args, 4)), state)
        entries.require(le(v(value_size), a(args, 4)), state)
        entries.require(le(v(node_size), g.binary("subtract", a(args, 3), v(total))), state)
        entries.require(le(v(value_size),
                           g.binary("subtract", g.binary("subtract", a(args, 3), v(total)), v(node_size))), state)
        entries.require(le(c(48), g.binary("subtract", v(capacity), v(output))), state)
        available = entries.declare(g.binary("subtract", g.binary("subtract", v(capacity), v(output)), c(48)),
                                    "Measure output capacity after frame headers.")
        entries.require(le(v(node_size), v(available)), state)
        entries.require(le(v(value_size), g.binary("subtract", v(available), v(node_size))), state)
        kind = entries.declare(c(int(K.TEXT_CONSTANT)), "Select the constant node kind.")
        byte_kind, _ = entries.branch(eq(v(fields[2]), c(10)))
        byte_kind.edge(g.assign(kind, c(int(K.BYTES_CONSTANT))))
        node_record = entries.declare(g.native_call(6, 10, v(node_size)), "Allocate the exact node record.")
        outer, release_node = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        value_record = outer.declare(g.native_call(6, 10, v(value_size)), "Allocate the exact constant record.")
        body, release_value = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(call(27, 14, v(kind), v(fields[1]), a(args, 0), v(offset), v(fields[3]), v(node_record)))
        text, binary = body.branch(eq(v(fields[2]), c(5)))
        text.edge(call(32, 3, a(args, 0), v(value_offset), v(fields[4]), v(value_record)))
        binary.edge(call(32, 7, a(args, 0), v(value_offset), v(fields[4]), v(value_record)))
        body.edge(call(9, 15, a(args, 1), v(output), c(2)))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(8)), v(fields[0])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(output), c(16)), v(node_size)))
        body.edge(g.native_call(6, 15, v(node_record), c(0), a(args, 1),
                                g.binary("add", v(output), c(24)), v(node_size)))
        constant_offset = body.declare(g.binary("add", g.binary("add", v(output), c(24)), v(node_size)),
                                       "Locate the constant frame.")
        body.edge(call(9, 15, a(args, 1), v(constant_offset), v(fields[2])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(constant_offset), c(8)), v(fields[0])))
        body.edge(call(9, 15, a(args, 1), g.binary("add", v(constant_offset), c(16)), v(value_size)))
        body.edge(g.native_call(6, 15, v(value_record), c(0), a(args, 1),
                                g.binary("add", v(constant_offset), c(24)), v(value_size)))
        release_value.edge(g.native_call(6, 17, v(value_record)))
        outer.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, release_value.block)))
        release_node.edge(g.native_call(6, 17, v(node_record)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (outer.block, release_node.block)))
        entries.edge(g.assign(offset, g.binary("add", v(value_offset), v(fields[4]))))
        entries.edge(g.assign(output, g.binary("add", g.binary("add", g.binary("add", v(output), c(48)),
                                                                   v(node_size)), v(value_size))))
        entries.edge(g.assign(total, g.binary("add", g.binary("add", v(total), v(node_size)), v(value_size))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(output), s.position

    constant_encode_function, constant_encode_arguments = g.function(
        53, ("int64",) * 6, "int64", "Encode bounded logical text or byte nodes as physical creation frames.",
        encode_constant_nodes,
        parameter_intentions=("Distinct input of node ID, activation, table, lengths, intention and value bytes.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum constant-node count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers.",
                              "Nonnegative maximum bytes per encoded node or constant record.",
                              "Catalog table count, nine or ten; byte constants require ten."),
        result_intention=("Bytes written as adjacent node and constant frames for 79:4 or 79:7. "
                          "Text and intentions must be UTF-8. Caller validates ownership, graph semantics "
                          "and indexes and discards output on failure. No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    def encode_node_stream(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the ordered node stream and output limits.")
        s.require(eq(eq(a(args, 0), a(args, 1)), c(0)), state)
        for index in (2, 3, 4):
            s.require(le(c(0), a(args, index)), state)
        s.require(eq(g.binary("add", eq(a(args, 5), c(9)), eq(a(args, 5), c(10))), c(1)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure ordered logical nodes.")
        capacity = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical output capacity.")
        offset = s.declare(c(0), "Track the next logical node.")
        output = s.declare(c(0), "Track the next physical frame.")
        count = s.declare(c(0), "Count encoded logical nodes.")
        total = s.declare(c(0), "Count encoded record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 2)), state)
        entries.require(le(c(16), g.binary("subtract", v(length), v(offset))), state)
        tag = entries.declare(call(9, 14, a(args, 0), v(offset)), "Read the node category.")
        payload_size = entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(8))),
                                       "Read the logical payload size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        entries.require(le(v(payload_size), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(tag), c(2)), state)
        extra = entries.declare(c(24), "Select the output framing overhead.")
        header_bytes = entries.declare(c(24), "Select the physical frame-header bytes.")
        ordinary, other = entries.branch(eq(v(tag), c(0)))
        ordinary.require(le(c(32), v(payload_size)), state)
        other.require(le(c(40), v(payload_size)), state)
        other.edge(g.assign(header_bytes, c(48)))
        integer, constant = other.branch(eq(v(tag), c(1)))
        integer.edge(g.assign(extra, c(64)))
        constant.edge(g.assign(extra, c(56)))
        entries.require(le(v(extra), g.binary("subtract", v(capacity), v(output))), state)
        entries.require(le(v(payload_size),
                           g.binary("subtract", g.binary("subtract", v(capacity), v(output)), v(extra))), state)
        frame_size = entries.declare(g.binary("add", v(payload_size), v(extra)), "Measure the physical frames.")
        record_bytes = entries.declare(g.binary("subtract", v(frame_size), v(header_bytes)),
                                       "Measure encoded record bytes.")
        entries.require(le(v(record_bytes), g.binary("subtract", a(args, 3), v(total))), state)
        payload = entries.declare(g.native_call(6, 10, v(payload_size)), "Allocate one logical payload.")
        outer, release_payload = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        frames = outer.declare(g.native_call(6, 10, v(frame_size)), "Allocate its physical frames.")
        body, release_frames = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.native_call(6, 15, a(args, 0), v(offset), v(payload), c(0), v(payload_size)))
        ordinary, other = body.branch(eq(v(tag), c(0)))
        ordinary.require(eq(g.call(node_encode_function, node_encode_arguments,
                                   (v(payload), v(frames), c(1), v(record_bytes), a(args, 4))), v(frame_size)), state)
        integer, constant = other.branch(eq(v(tag), c(1)))
        integer.require(eq(g.call(integer_encode_function, integer_encode_arguments,
                                  (v(payload), v(frames), c(1), v(record_bytes), a(args, 4))), v(frame_size)), state)
        constant.require(eq(g.call(constant_encode_function, constant_encode_arguments,
                                   (v(payload), v(frames), c(1), v(record_bytes), a(args, 4), a(args, 5))),
                            v(frame_size)), state)
        body.edge(g.native_call(6, 15, v(frames), c(0), a(args, 1), v(output), v(frame_size)))
        release_frames.edge(g.native_call(6, 17, v(frames)))
        outer.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, release_frames.block)))
        release_payload.edge(g.native_call(6, 17, v(payload)))
        entries.edge(g.call(BUILTINS["scoped_cleanup"],
                            (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                            (outer.block, release_payload.block)))
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(payload_size))))
        entries.edge(g.assign(output, g.binary("add", v(output), v(frame_size))))
        entries.edge(g.assign(total, g.binary("add", v(total), v(record_bytes))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        return v(output), s.position

    node_stream_function, node_stream_arguments = g.function(
        54, ("int64",) * 6, "int64", "Encode an ordered stream of logical nodes into physical creation frames.",
        encode_node_stream,
        parameter_intentions=("Distinct input of tagged, length-framed logical node payloads.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum logical node count.",
                              "Nonnegative maximum total encoded record bytes, excluding frame headers.",
                              "Nonnegative maximum bytes per encoded node or constant record.",
                              "Catalog table count, nine or ten; byte constants require ten."),
        result_intention=("Bytes written as ordered 79:4 or 79:7-compatible frames. Tags zero, one and two "
                          "contain the respective 79:51, 79:52 and 79:53 inputs. Caller validates ownership, "
                          "graph semantics and indexes and discards output on failure. No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    def encode_creation_stream(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical creation streams and output limits.")
        for left, right in ((0, 1), (0, 2), (1, 2)):
            s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        for index in (3, 4, 5, 7, 8):
            s.require(le(c(0), a(args, index)), state)
        s.require(eq(g.binary("add", eq(a(args, 6), c(9)), eq(a(args, 6), c(10))), c(1)), state)
        edge_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure logical edge fields.")
        capacity = s.declare(g.native_call(6, 11, a(args, 2)), "Measure physical output capacity.")
        s.require(eq(g.binary("remainder", v(edge_length), c(56)), c(0)), state)
        edge_count = s.declare(g.binary("divide", v(edge_length), c(56)), "Count logical edges.")
        s.require(le(v(edge_count), a(args, 7)), state)
        s.require(le(v(edge_count), g.binary("divide", a(args, 8), c(56))), state)
        s.require(le(v(edge_count), g.binary("divide", v(capacity), c(80))), state)
        has_edges, _ = s.branch(g.binary("less", c(0), v(edge_count)))
        has_edges.require(le(c(56), a(args, 5)), state)
        edge_size = s.declare(g.binary("multiply", v(edge_count), c(80)), "Measure edge frames.")
        node_capacity = s.declare(g.binary("subtract", v(capacity), v(edge_size)), "Reserve space for node frames.")
        node_size = s.declare(c(0), "Track the encoded node-frame bytes.")
        node_output = s.declare(g.native_call(6, 10, v(node_capacity)), "Allocate the node frames.")
        outer, release_nodes = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        outer.edge(g.assign(node_size, g.call(node_stream_function, node_stream_arguments,
                                              (a(args, 0), v(node_output), a(args, 3), a(args, 4), a(args, 5),
                                               a(args, 6)))))
        edge_output = outer.declare(g.native_call(6, 10, v(edge_size)), "Allocate the edge frames.")
        body, release_edges = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(edge_encode_function, edge_encode_arguments,
                               (a(args, 1), v(edge_output), a(args, 7), a(args, 8))), v(edge_size)), state)
        body.edge(g.native_call(6, 15, v(node_output), c(0), a(args, 2), c(0), v(node_size)))
        body.edge(g.native_call(6, 15, v(edge_output), c(0), a(args, 2), v(node_size), v(edge_size)))
        release_edges.edge(g.native_call(6, 17, v(edge_output)))
        outer.edge(g.call(BUILTINS["scoped_cleanup"],
                          (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                          (body.block, release_edges.block)))
        release_nodes.edge(g.native_call(6, 17, v(node_output)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (outer.block, release_nodes.block)))
        return g.binary("add", v(node_size), v(edge_size)), s.position

    creation_encode_function, creation_encode_arguments = g.function(
        55, ("int64",) * 9, "int64", "Encode ordered logical nodes and edges as physical creation frames.",
        encode_creation_stream,
        parameter_intentions=("Distinct input buffer of tagged logical nodes.",
                              "Distinct input buffer of fixed-width logical edges.",
                              "Distinct output buffer large enough for all physical frames.",
                              "Nonnegative maximum logical node count.",
                              "Nonnegative maximum node record bytes, excluding frame headers.",
                              "Nonnegative maximum bytes per encoded record.",
                              "Catalog table count, nine or ten; byte constants require ten.",
                              "Nonnegative maximum edge count.",
                              "Nonnegative maximum edge record bytes, excluding frame headers."),
        result_intention=("Bytes written as ordered node frames followed by ordered edge frames for 79:4 or 79:7. "
                          "Caller validates ownership, graph semantics and indexes and discards output on failure. "
                          "No staging or publication."),
        return_argument_intention="Number of physical frame bytes written.")

    def stage_logical_creations(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical creation inputs and physical stream size.")
        for index in range(23, 30):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        others = (a(args, 0), v(cache), *(a(args, index) for index in
                  (1, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18)))
        s.require(eq(eq(a(args, 3), a(args, 23)), c(0)), state)
        for handle in others:
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
            s.require(eq(eq(a(args, 23), handle), c(0)), state)
        result = s.declare(c(0), "Track staged physical records.")
        frames = s.declare(g.native_call(6, 10, a(args, 24)), "Allocate the exact physical creation stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(creation_encode_function, creation_encode_arguments,
                               (a(args, 3), a(args, 23), v(frames), a(args, 25), a(args, 26),
                                a(args, 27), a(args, 2), a(args, 28), a(args, 29))), a(args, 24)), state)
        body.edge(g.assign(result, g.call(creation_function, creation_arguments,
                                         (*(a(args, index) if index != 3 else v(frames) for index in range(23)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    logical_creation_function, logical_creation_arguments = g.function(
        56, ("int64",) * 30, "int64", "Encode and stage bounded logical graph creations with splits.",
        stage_logical_creations,
        parameter_intentions=creation_intentions[:3] + ("Distinct tagged ordered logical node stream.",) +
                             creation_intentions[4:] + (
                                 "Nonnegative maximum overflow pages per record; zero disables overflow.",
                                 "Distinct ordered fixed-width logical edge stream.",
                                 "Exact physical creation-stream size in bytes.",
                                 "Nonnegative maximum logical node count.",
                                 "Nonnegative maximum node record bytes, excluding frame headers.",
                                 "Nonnegative maximum bytes per encoded record.",
                                 "Nonnegative maximum logical edge count.",
                                 "Nonnegative maximum edge record bytes, excluding frame headers."),
        result_intention=("Number of newly staged physical records. Encodes nodes before edges and stages into "
                          "a disposable private write set. Caller proves ownership, mapping and reservations, "
                          "validates graph semantics and indexes, and discards private state on failure. "
                          "No index maintenance or publication."),
        return_argument_intention="The number of newly staged physical records.")

    def stage_logical_graph_binding_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical creation inputs and physical stream size.")
        for index in range(29, 35):
            s.require(le(c(0), a(args, index)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        others = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 5, 6, 7, 14, 15, 18, 23, 27)))
        s.require(eq(eq(a(args, 3), a(args, 29)), c(0)), state)
        for handle in others:
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
            s.require(eq(eq(a(args, 29), handle), c(0)), state)
        result = s.declare(c(0), "Track staged graph operations and bindings.")
        frames = s.declare(g.native_call(6, 10, a(args, 30)), "Allocate the exact physical creation stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(creation_encode_function, creation_encode_arguments,
                               (a(args, 3), a(args, 29), v(frames), a(args, 31), a(args, 32),
                                a(args, 9), a(args, 2), a(args, 33), a(args, 34))), a(args, 30)), state)
        body.edge(g.assign(result, g.call(binding_phase_function, binding_phase_arguments,
                                         (*(a(args, index) if index != 3 else v(frames) for index in range(29)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    logical_binding_phase_function, logical_binding_phase_arguments = g.function(
        57, ("int64",) * 35, "int64", "Encode logical creations and stage graph and binding phases.",
        stage_logical_graph_binding_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct bitmap descriptor sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits.", "Distinct logical edge creation stream.",
                              "Exact physical creation-stream size in bytes.", "Nonnegative logical node limit.",
                              "Nonnegative node record bytes, excluding frame headers.",
                              "Nonnegative logical edge limit.",
                              "Nonnegative edge record bytes, excluding frame headers."),
        result_intention=("Number of graph operations and binding inserts. Caller validates ownership, "
                          "reservations and executable/library semantics and discards private drafts and "
                          "outputs on failure. No index edits or publication."),
        return_argument_intention="The number of completed graph operations and binding inserts.")

    def size_creation_streams(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical creation streams and sizing limits.")
        for left, right in ((0, 1), (0, 2), (1, 2)):
            s.require(eq(eq(a(args, left), a(args, right)), c(0)), state)
        for index in (3, 4, 5):
            s.require(le(c(0), a(args, index)), state)
        s.require(eq(g.native_call(6, 11, a(args, 2)), c(32)), state)
        length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical node fields.")
        edge_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure logical edge fields.")
        s.require(eq(g.binary("remainder", v(edge_length), c(56)), c(0)), state)
        s.require(le(v(edge_length), a(args, 5)), state)
        edges = s.declare(g.binary("divide", v(edge_length), c(56)), "Count logical edges.")
        s.require(le(v(edges), a(args, 4)), state)
        offset = s.declare(c(0), "Track the next logical node.")
        count = s.declare(c(0), "Count logical nodes.")
        physical = s.declare(c(0), "Count physical node and constant records.")
        output = s.declare(c(0), "Count physical node-frame bytes.")
        record_bytes = s.declare(c(0), "Count physical node-record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        entries.require(g.binary("less", v(count), a(args, 3)), state)
        entries.require(le(c(16), g.binary("subtract", v(length), v(offset))), state)
        tag = entries.declare(call(9, 14, a(args, 0), v(offset)), "Read the node category.")
        payload = entries.declare(call(9, 14, a(args, 0), g.binary("add", v(offset), c(8))),
                                  "Read the logical payload size.")
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        entries.require(le(v(payload), g.binary("subtract", v(length), v(offset))), state)
        entries.require(le(v(tag), c(2)), state)
        extra = entries.declare(c(24), "Select physical framing overhead.")
        headers = entries.declare(c(24), "Select physical frame-header bytes.")
        records = entries.declare(c(1), "Count physical records for this node.")
        ordinary, other = entries.branch(eq(v(tag), c(0)))
        ordinary.require(le(c(32), v(payload)), state)
        other.require(le(c(40), v(payload)), state)
        other.edge(g.assign(records, c(2)))
        other.edge(g.assign(headers, c(48)))
        integer, constant = other.branch(eq(v(tag), c(1)))
        integer.edge(g.assign(extra, c(64)))
        constant.edge(g.assign(extra, c(56)))
        entries.require(le(v(records), g.binary("subtract", g.binary("subtract", a(args, 4), v(edges)),
                                                  v(physical))), state)
        entries.require(le(v(extra), g.binary("subtract", c(2**63 - 1), v(output))), state)
        entries.require(le(v(payload), g.binary("subtract",
                           g.binary("subtract", c(2**63 - 1), v(output)), v(extra))), state)
        frame_size = entries.declare(g.binary("add", v(payload), v(extra)), "Measure node frames.")
        size = entries.declare(g.binary("subtract", v(frame_size), v(headers)), "Measure node record bytes.")
        entries.require(le(v(size), g.binary("subtract", g.binary("subtract", a(args, 5), v(edge_length)),
                                              v(record_bytes))), state)
        entries.edge(g.assign(offset, g.binary("add", v(offset), v(payload))))
        entries.edge(g.assign(output, g.binary("add", v(output), v(frame_size))))
        entries.edge(g.assign(record_bytes, g.binary("add", v(record_bytes), v(size))))
        entries.edge(g.assign(physical, g.binary("add", v(physical), v(records))))
        entries.edge(g.assign(count, g.binary("add", v(count), c(1))))
        s.require(le(v(edges), g.binary("divide", g.binary("subtract", c(2**63 - 1), v(output)), c(80))), state)
        for index, value in enumerate((v(output), v(record_bytes), v(count), v(physical))):
            s.edge(call(9, 15, a(args, 2), c(index * 8), value))
        return g.binary("add", v(output), g.binary("multiply", v(edges), c(80))), s.position

    creation_size_function, creation_size_arguments = g.function(
        58, ("int64",) * 6, "int64", "Size bounded logical node and edge creation streams.",
        size_creation_streams,
        parameter_intentions=("Distinct input buffer of tagged logical nodes.",
                              "Distinct input buffer of fixed-width logical edges.",
                              "Distinct 32-byte output: node frame bytes, node record bytes, logical node count, "
                              "physical node record count.",
                              "Nonnegative maximum logical nodes.", "Nonnegative maximum physical records.",
                              "Nonnegative maximum total record bytes, excluding frame headers."),
        result_intention=("Exact combined physical creation-stream size. Checks framing and counts but does not "
                          "validate node or edge field semantics, ownership, references or indexes. "
                          "Caller discards outputs on failure; no encoding, staging or publication."),
        return_argument_intention="Exact physical frame bytes for nodes followed by edges.")

    def size_and_stage_logical_creations(block, args):
        s = Steps(block)
        result = s.declare(c(0), "Track staged physical records.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        total = body.declare(g.call(creation_size_function, creation_size_arguments,
                                    (a(args, 3), a(args, 23), v(sizes), a(args, 24), a(args, 19),
                                     a(args, 20))), "Size the logical creation streams.")
        node_bytes = body.declare(call(9, 14, v(sizes), c(8)), "Read the encoded node record bytes.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 23)), "Measure logical edge fields.")
        edge_count = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edges.")
        body.edge(g.assign(result, g.call(logical_creation_function, logical_creation_arguments,
                                         (*(a(args, index) for index in range(24)), v(total), a(args, 24),
                                          v(node_bytes), a(args, 25), v(edge_count), v(edge_bytes)))))
        release.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    sized_creation_function, sized_creation_arguments = g.function(
        59, ("int64",) * 26, "int64", "Size, encode and stage logical graph creations with splits.",
        size_and_stage_logical_creations,
        parameter_intentions=creation_intentions[:3] + ("Distinct tagged ordered logical node stream.",) +
                             creation_intentions[4:] + (
                                 "Nonnegative maximum overflow pages per record; zero disables overflow.",
                                 "Distinct ordered fixed-width logical edge stream.",
                                 "Nonnegative maximum logical node count.",
                                 "Nonnegative maximum bytes per encoded record."),
        result_intention=("Number of newly staged physical records. Sizes and encodes nodes before edges, "
                          "then stages into a disposable private write set. Caller proves ownership, mapping "
                          "and reservations, validates graph semantics and indexes, and discards private "
                          "state on failure. No index maintenance or publication."),
        return_argument_intention="The number of newly staged physical records.")

    def size_and_stage_logical_graph_binding_phases(block, args):
        s = Steps(block)
        result = s.declare(c(0), "Track staged graph operations and bindings.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        total = body.declare(g.call(creation_size_function, creation_size_arguments,
                                    (a(args, 3), a(args, 29), v(sizes), a(args, 8), a(args, 11),
                                     a(args, 12))), "Size the logical creation streams.")
        node_bytes = body.declare(call(9, 14, v(sizes), c(8)), "Read the encoded node record bytes.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 29)), "Measure logical edge fields.")
        edge_count = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edges.")
        body.edge(g.assign(result, g.call(logical_binding_phase_function, logical_binding_phase_arguments,
                                         (*(a(args, index) for index in range(30)), v(total), a(args, 8),
                                          v(node_bytes), v(edge_count), v(edge_bytes)))))
        release.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    sized_binding_phase_function, sized_binding_phase_arguments = g.function(
        60, ("int64",) * 30, "int64", "Size logical creations and stage graph and binding phases.",
        size_and_stage_logical_graph_binding_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct bitmap descriptor sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct physical binding insertion stream.",
                              "Nonnegative maximum binding leaf splits.", "Distinct logical edge creation stream."),
        result_intention=("Number of graph operations and binding inserts. Caller validates ownership, "
                          "reservations and executable/library semantics and discards private drafts and "
                          "outputs on failure. No index edits or publication."),
        return_argument_intention="The number of completed graph operations and binding inserts.")

    def size_and_stage_logical_joint_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct logical creation inputs.")
        for index in (24, 25, 26):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 25), c(3)), state)
        s.require(le(a(args, 26), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        others = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 5, 6, 7, 14, 15, 18, 23)))
        s.require(eq(eq(a(args, 3), a(args, 27)), c(0)), state)
        for handle in others:
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
            s.require(eq(eq(a(args, 27), handle), c(0)), state)
        result = s.declare(c(0), "Track staged graph operations.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release_sizes = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        total = body.declare(g.call(creation_size_function, creation_size_arguments,
                                    (a(args, 3), a(args, 27), v(sizes), a(args, 8), a(args, 11),
                                     a(args, 12))), "Size the logical creation streams.")
        node_bytes = body.declare(call(9, 14, v(sizes), c(8)), "Read the encoded node record bytes.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 27)), "Measure logical edge fields.")
        edge_count = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edges.")
        frames = body.declare(g.native_call(6, 10, v(total)), "Allocate the exact physical creation stream.")
        phase, release_frames = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phase.require(eq(g.call(creation_encode_function, creation_encode_arguments,
                                (a(args, 3), a(args, 27), v(frames), a(args, 8), v(node_bytes),
                                 a(args, 9), a(args, 2), v(edge_count), v(edge_bytes))), v(total)), state)
        physical_args = tuple(a(args, index) if index != 3 else v(frames) for index in range(27))
        no_overflow, overflow = phase.branch(eq(a(args, 25), c(0)))
        ordinary, reclaim = no_overflow.branch(eq(a(args, 26), c(0)))
        ordinary.edge(g.assign(result, g.call(split_joint_creation_function, split_joint_creation_arguments,
                                              physical_args[:24])))
        reclaim.edge(g.assign(result, g.call(reclaim_joint_creation_function, reclaim_joint_creation_arguments,
                                             physical_args[:25])))
        overflow.edge(g.assign(result, g.call(joint_overflow_creation_function, joint_overflow_creation_arguments,
                                              physical_args)))
        release_frames.edge(g.native_call(6, 17, v(frames)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phase.block, release_frames.block)))
        release_sizes.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_sizes.block)))
        return v(result), s.position

    g.function(
        61, ("int64",) * 28, "int64", "Size logical creations and stage split graph phases.",
        size_and_stage_logical_joint_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree footprint limit.", "Distinct 16-byte record totals output.",
                              "Distinct 16-byte removal counts output.", "Nonnegative node intention byte limit.",
                              "Nonnegative constant update byte limit.", "Distinct bitmap descriptor sequence.",
                              "Nonnegative creation overflow-page limit.", "Nonnegative creation split limit.",
                              "Nonnegative node update split limit.", "Nonnegative constant update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream."),
        result_intention=("Number of graph operations. Sizes and encodes creations, then chooses the existing "
                          "split graph coordinator for the requested overflow modes. Caller validates ownership "
                          "and reservations and discards private drafts and outputs on failure. "
                          "No index edits or publication."),
        return_argument_intention="The number of completed graph operations.")

    def size_and_stage_logical_node_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check limits and distinct logical creation inputs.")
        for index in (22, 23, 24):
            s.require(le(c(0), a(args, index)), state)
        s.require(le(a(args, 23), c(3)), state)
        s.require(le(a(args, 24), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        others = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 5, 6, 13, 14, 17, 21)))
        s.require(eq(eq(a(args, 3), a(args, 25)), c(0)), state)
        for handle in others:
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
            s.require(eq(eq(a(args, 25), handle), c(0)), state)
        result = s.declare(c(0), "Track staged graph operations.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release_sizes = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        total = body.declare(g.call(creation_size_function, creation_size_arguments,
                                    (a(args, 3), a(args, 25), v(sizes), a(args, 7), a(args, 10),
                                     a(args, 11))), "Size the logical creation streams.")
        node_bytes = body.declare(call(9, 14, v(sizes), c(8)), "Read the encoded node record bytes.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 25)), "Measure logical edge fields.")
        edge_count = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edges.")
        frames = body.declare(g.native_call(6, 10, v(total)), "Allocate the exact physical creation stream.")
        phase, release_frames = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phase.require(eq(g.call(creation_encode_function, creation_encode_arguments,
                                (a(args, 3), a(args, 25), v(frames), a(args, 7), v(node_bytes),
                                 a(args, 8), a(args, 2), v(edge_count), v(edge_bytes))), v(total)), state)
        physical_args = tuple(a(args, index) if index != 3 else v(frames) for index in range(25))
        allocate, other = phase.branch(g.binary("less", c(0), g.binary("remainder", a(args, 23), c(2))))
        allocate.edge(g.assign(result, g.call(allocate_node_creation_function, allocate_node_creation_arguments,
                                               physical_args)))
        reclaim, no_reclaim = other.branch(eq(a(args, 23), c(2)))
        reclaim.edge(g.assign(result, g.call(reclaim_node_creation_function, reclaim_node_creation_arguments,
                                             physical_args)))
        simple, remove_overflow = no_reclaim.branch(eq(a(args, 24), c(0)))
        simple.edge(g.assign(result, g.call(split_node_creation_function, split_node_creation_arguments,
                                            physical_args[:22])))
        remove_overflow.edge(g.assign(result, g.call(overflow_node_creation_function, overflow_node_creation_arguments,
                                                     physical_args)))
        release_frames.edge(g.native_call(6, 17, v(frames)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phase.block, release_frames.block)))
        release_sizes.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_sizes.block)))
        return v(result), s.position

    g.function(
        62, ("int64",) * 26, "int64", "Size logical creations and stage split node graph phases.",
        size_and_stage_logical_node_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct graph-update stream excluding node updates.", "Distinct logical removal stream.",
                              "Nonnegative shared operation limit.", "Nonnegative maximum record bytes.",
                              "Nonnegative maximum staged pages.", "Nonnegative maximum catalog records.",
                              "Nonnegative maximum catalog bytes.", "Nonnegative per-tree footprint limit.",
                              "Distinct 16-byte record totals output.", "Distinct 16-byte removal counts output.",
                              "Nonnegative node intention byte limit.", "Nonnegative constant update byte limit.",
                              "Distinct bitmap descriptor sequence.", "Nonnegative creation overflow-page limit.",
                              "Nonnegative creation split limit.", "Nonnegative node update split limit.",
                              "Distinct 16-byte creation counts output.", "Nonnegative update overflow-page limit.",
                              "Update overflow mode, zero through three.",
                              "Zero or one to reclaim removed overflow chains.",
                              "Distinct logical edge creation stream."),
        result_intention=("Number of graph operations. Sizes and encodes creations, then chooses the existing "
                          "split node graph coordinator for the requested overflow modes. Caller validates "
                          "ownership and reservations and discards private drafts and outputs on failure. "
                          "No index edits or publication."),
        return_argument_intention="The number of completed graph operations.")

    def size_and_stage_logical_phases(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check distinct logical creation inputs.")
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        others = (a(args, 0), v(cache), *(a(args, index) for index in (1, 4, 5, 12, 13, 16, 25)))
        s.require(eq(eq(a(args, 3), a(args, 26)), c(0)), state)
        for handle in others:
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
            s.require(eq(eq(a(args, 26), handle), c(0)), state)
        result = s.declare(c(0), "Track staged graph operations.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release_sizes = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        total = body.declare(g.call(creation_size_function, creation_size_arguments,
                                    (a(args, 3), a(args, 26), v(sizes), a(args, 6), a(args, 9),
                                     a(args, 10))), "Size the logical creation streams.")
        node_bytes = body.declare(call(9, 14, v(sizes), c(8)), "Read the encoded node record bytes.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 26)), "Measure logical edge fields.")
        edge_count = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edges.")
        frames = body.declare(g.native_call(6, 10, v(total)), "Allocate the exact physical creation stream.")
        phase, release_frames = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        phase.require(eq(g.call(creation_encode_function, creation_encode_arguments,
                                (a(args, 3), a(args, 26), v(frames), a(args, 6), v(node_bytes),
                                 a(args, 7), a(args, 2), v(edge_count), v(edge_bytes))), v(total)), state)
        phase.edge(g.assign(result, g.call(split_graph_phases_function, split_graph_phases_arguments,
                                          (*(a(args, index) if index != 3 else v(frames)
                                             for index in range(26)),))))
        release_frames.edge(g.native_call(6, 17, v(frames)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (phase.block, release_frames.block)))
        release_sizes.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_sizes.block)))
        return v(result), s.position

    g.function(
        63, ("int64",) * 27, "int64", "Size logical creations and stage graph phases.",
        size_and_stage_logical_phases,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct packed graph update stream.",
                              "Distinct packed graph removal stream.", "Nonnegative shared logical operation limit.",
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
                              "Distinct 16-byte creation counts output.", "Distinct logical edge creation stream."),
        result_intention=("Number of graph operations. Sizes and encodes logical creations before validated "
                          "graph phases. Caller validates ownership and reservations and discards private drafts "
                          "and outputs on failure. No update/removal splitting, index edits or publication."),
        return_argument_intention="The number of completed graph operations.")

    def stage_logical_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical binding stream and distinct buffers.")
        s.require(le(c(0), a(args, 19)), state)
        s.require(le(c(0), a(args, 20)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        for handle in (a(args, 0), v(cache), *(a(args, index) for index in
                       (1, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18))):
            s.require(eq(eq(a(args, 3), handle), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical binding fields.")
        s.require(eq(g.binary("remainder", v(length), c(48)), c(0)), state)
        count = s.declare(g.binary("divide", v(length), c(48)), "Count logical bindings.")
        s.require(le(v(count), a(args, 19)), state)
        offset = s.declare(c(0), "Track the next logical binding.")
        total = s.declare(c(0), "Measure the physical binding stream.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        table = entries.declare(call(9, 14, a(args, 3), v(offset)), "Read the binding table.")
        entries.require(eq(g.binary("add", eq(v(table), c(6)), eq(v(table), c(7))), c(1)), state)
        entries.require(le(v(total), c(2**63 - 65)), state)
        export, imported = entries.branch(eq(v(table), c(6)))
        export.edge(g.assign(total, g.binary("add", v(total), c(48))))
        imported.edge(g.assign(total, g.binary("add", v(total), c(64))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(48))))
        result = s.declare(c(0), "Track inserted bindings.")
        frames = s.declare(g.native_call(6, 10, v(total)), "Allocate the exact physical binding stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(binding_encode_function, binding_encode_arguments,
                               (a(args, 3), v(frames), a(args, 19), a(args, 20))), v(total)), state)
        body.edge(g.assign(result, g.call(binding_insert_function, binding_insert_arguments,
                                         (*(a(args, index) if index != 3 else v(frames)
                                            for index in range(22)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    g.function(
        64, ("int64",) * 22, "int64", "Encode and insert logical bindings with bounded splits.",
        stage_logical_bindings,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct 48-byte logical binding fields.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Nonnegative maximum record count.", "Nonnegative maximum total record bytes.",
                              "Nonnegative maximum newly split leaves."),
        result_intention=("Number of newly inserted bindings. Caller checks standard-catalog membership, "
                          "binding semantics, references, ownership and reservations and discards private "
                          "state and scratch on failure. No publication."),
        return_argument_intention="The number of inserted binding records.")

    def stage_graph_with_logical_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the logical binding stream and distinct buffers.")
        s.require(le(c(0), a(args, 8)), state)
        s.require(le(c(0), a(args, 12)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        for handle in (a(args, 0), v(cache), *(a(args, index) for index in
                       (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 29))):
            s.require(eq(eq(a(args, 27), handle), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 27)), "Measure logical binding fields.")
        s.require(eq(g.binary("remainder", v(length), c(48)), c(0)), state)
        count = s.declare(g.binary("divide", v(length), c(48)), "Count logical bindings.")
        s.require(le(v(count), a(args, 8)), state)
        offset = s.declare(c(0), "Track the next logical binding.")
        total = s.declare(c(0), "Measure the physical binding stream.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        table = entries.declare(call(9, 14, a(args, 27), v(offset)), "Read the binding table.")
        entries.require(eq(g.binary("add", eq(v(table), c(6)), eq(v(table), c(7))), c(1)), state)
        entries.require(le(v(total), c(2**63 - 65)), state)
        export, imported = entries.branch(eq(v(table), c(6)))
        export.edge(g.assign(total, g.binary("add", v(total), c(48))))
        imported.edge(g.assign(total, g.binary("add", v(total), c(64))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(48))))
        result = s.declare(c(0), "Track graph operations and inserted bindings.")
        frames = s.declare(g.native_call(6, 10, v(total)), "Allocate the exact physical binding stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(binding_encode_function, binding_encode_arguments,
                               (a(args, 27), v(frames), a(args, 8), a(args, 12))), v(total)), state)
        body.edge(g.assign(result, g.call(sized_binding_phase_function, sized_binding_phase_arguments,
                                         (*(a(args, index) if index != 27 else v(frames)
                                            for index in range(30)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    g.function(
        65, ("int64",) * 30, "int64", "Stage self-sized graph and logical binding phases.",
        stage_graph_with_logical_bindings,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct tagged ordered logical node stream.", "Distinct logical node update stream.",
                              "Distinct logical constant update stream.",
                              "Distinct graph-update stream excluding node and constant families.",
                              "Distinct logical removal stream.", "Nonnegative shared operation limit.",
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
                              "Distinct logical edge creation stream."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, ownership, reservations and executable/library semantics and discards "
                          "failed private drafts and outputs. No index edits or publication."),
        return_argument_intention="The number of completed graph operations and binding inserts.")

    def encode_mixed_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the mixed binding streams and limits.")
        for index in (4, 5):
            s.require(le(c(0), a(args, index)), state)
        for first in range(4):
            for second in range(first + 1, 4):
                s.require(eq(eq(a(args, first), a(args, second)), c(0)), state)
        logical_length = s.declare(g.native_call(6, 11, a(args, 0)), "Measure logical binding fields.")
        physical_length = s.declare(g.native_call(6, 11, a(args, 1)), "Measure physical binding frames.")
        plan_length = s.declare(g.native_call(6, 11, a(args, 2)), "Measure the ordered segment plan.")
        capacity = s.declare(g.native_call(6, 11, a(args, 3)), "Measure the output capacity.")
        s.require(eq(g.binary("remainder", v(logical_length), c(48)), c(0)), state)
        s.require(eq(g.binary("remainder", v(plan_length), c(16)), c(0)), state)
        s.require(le(g.binary("divide", v(plan_length), c(16)), a(args, 4)), state)
        logical_offset = s.declare(c(0), "Track the next logical binding.")
        logical_size = s.declare(c(0), "Measure encoded logical frames.")
        logical_entries = s.loop(g.binary("less", v(logical_offset), v(logical_length)))
        table = logical_entries.declare(call(9, 14, a(args, 0), v(logical_offset)), "Read the binding table.")
        logical_entries.require(eq(g.binary("add", eq(v(table), c(6)), eq(v(table), c(7))), c(1)), state)
        logical_entries.require(le(v(logical_size), c(2**63 - 65)), state)
        export, imported = logical_entries.branch(eq(v(table), c(6)))
        export.edge(g.assign(logical_size, g.binary("add", v(logical_size), c(48))))
        imported.edge(g.assign(logical_size, g.binary("add", v(logical_size), c(64))))
        logical_entries.edge(g.assign(logical_offset, g.binary("add", v(logical_offset), c(48))))
        encoded = s.declare(g.native_call(6, 10, v(logical_size)), "Allocate exact encoded logical frames.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(binding_encode_function, binding_encode_arguments,
                               (a(args, 0), v(encoded), a(args, 4), a(args, 5))), v(logical_size)), state)
        logical_position = body.declare(c(0), "Track consumed logical frames.")
        physical_position = body.declare(c(0), "Track consumed physical frames.")
        plan_position = body.declare(c(0), "Track the ordered segment plan.")
        output = body.declare(c(0), "Track output frame bytes.")
        record_bytes = body.declare(c(0), "Bound combined record bytes.")
        entries = body.loop(g.binary("less", v(plan_position), v(plan_length)))
        tag = entries.declare(call(9, 14, a(args, 2), v(plan_position)), "Read the segment source.")
        size = entries.declare(call(9, 14, a(args, 2), g.binary("add", v(plan_position), c(8))),
                               "Read the segment size.")
        entries.require(le(v(tag), c(1)), state)
        entries.require(le(c(24), v(size)), state)
        entries.require(le(v(size), g.binary("subtract", v(capacity), v(output))), state)
        entries.require(le(g.binary("subtract", v(size), c(24)),
                           g.binary("subtract", a(args, 5), v(record_bytes))), state)
        logical, physical = entries.branch(eq(v(tag), c(1)))
        for branch, source, position, available in ((logical, v(encoded), logical_position, v(logical_size)),
                                                     (physical, a(args, 1), physical_position, v(physical_length))):
            branch.require(le(v(size), g.binary("subtract", available, v(position))), state)
            actual = branch.declare(call(9, 14, source, g.binary("add", v(position), c(16))),
                                    "Read the physical binding record length.")
            branch.require(eq(v(actual), g.binary("subtract", v(size), c(24))), state)
            branch.edge(g.native_call(6, 15, source, v(position), a(args, 3), v(output), v(size)))
            branch.edge(g.assign(position, g.binary("add", v(position), v(size))))
        entries.edge(g.assign(record_bytes, g.binary("add", v(record_bytes), g.binary("subtract", v(size), c(24)))))
        entries.edge(g.assign(output, g.binary("add", v(output), v(size))))
        entries.edge(g.assign(plan_position, g.binary("add", v(plan_position), c(16))))
        body.require(eq(v(logical_position), v(logical_size)), state)
        body.require(eq(v(physical_position), v(physical_length)), state)
        body.require(eq(v(output), v(capacity)), state)
        result = s.declare(c(0), "Track the encoded mixed frame size.")
        body.edge(g.assign(result, v(output)))
        release.edge(g.native_call(6, 17, v(encoded)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    mixed_binding_encode_function, mixed_binding_encode_arguments = g.function(
        66, ("int64",) * 6, "int64", "Encode ordered mixed logical and physical binding frames.",
        encode_mixed_bindings,
        parameter_intentions=("Distinct 48-byte logical binding fields.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan in output order.",
                              "Distinct output buffer of the exact combined frame size.",
                              "Nonnegative maximum binding count.",
                              "Nonnegative maximum total record bytes, excluding frame headers."),
        result_intention=("Encoded frame bytes in plan order. Validates framing and limits, not physical record "
                          "semantics, standard-catalog membership or graph references. Caller discards output on "
                          "failure. No staging, index maintenance or publication."),
        return_argument_intention="The number of physical frame bytes written.")

    def stage_mixed_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the mixed binding inputs and limits.")
        s.require(le(c(0), a(args, 19)), state)
        s.require(le(c(0), a(args, 20)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 22, 23)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 23)), "Measure the ordered segment plan.")
        s.require(eq(g.binary("remainder", v(length), c(16)), c(0)), state)
        s.require(le(g.binary("divide", v(length), c(16)), a(args, 19)), state)
        offset = s.declare(c(0), "Track the next plan entry.")
        total = s.declare(c(0), "Measure the combined physical frame stream.")
        record_bytes = s.declare(c(0), "Bound combined record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        size = entries.declare(call(9, 14, a(args, 23), g.binary("add", v(offset), c(8))),
                               "Read the frame size.")
        entries.require(le(c(24), v(size)), state)
        entries.require(le(v(size), g.binary("subtract", c(2**63 - 1), v(total))), state)
        entries.require(le(g.binary("subtract", v(size), c(24)),
                           g.binary("subtract", a(args, 20), v(record_bytes))), state)
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(record_bytes, g.binary("add", v(record_bytes), g.binary("subtract", v(size), c(24)))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        result = s.declare(c(0), "Track inserted bindings.")
        frames = s.declare(g.native_call(6, 10, v(total)), "Allocate the exact mixed binding stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(mixed_binding_encode_function, mixed_binding_encode_arguments,
                               (a(args, 3), a(args, 22), a(args, 23), v(frames), a(args, 19),
                                a(args, 20))), v(total)), state)
        body.edge(g.assign(result, g.call(binding_insert_function, binding_insert_arguments,
                                         (*(a(args, index) if index != 3 else v(frames)
                                            for index in range(22)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    g.function(
        67, ("int64",) * 24, "int64", "Encode and insert mixed bindings with bounded splits.",
        stage_mixed_bindings,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated catalog directory page.", "Catalog table count, nine or ten.",
                              "Distinct 48-byte logical binding fields.", "Distinct validated bitmap sequence.",
                              "Distinct 32-byte descriptor scratch.", "Numeric vector for bitmap IDs.",
                              "Distinct 4096-byte verification scratch.", "Distinct 4096-byte root scratch.",
                              "Distinct 4096-byte leaf scratch.", "Distinct 4096-byte left leaf scratch.",
                              "Distinct 4096-byte right leaf scratch.", "Distinct 4096-byte bitmap scratch.",
                              "Distinct 4096-byte target scratch.", "Distinct 16-byte index batch scratch.",
                              "Distinct 8192-byte image batch scratch.", "Distinct 8-byte planned-page scratch.",
                              "Nonnegative maximum staged pages.", "Distinct 4096-byte leaf workspace.",
                              "Nonnegative maximum record count.", "Nonnegative maximum total record bytes.",
                              "Nonnegative maximum newly split leaves.", "Distinct framed physical bindings.",
                              "Distinct 16-byte source-tag and frame-size plan."),
        result_intention=("Number of newly inserted bindings. Caller checks standard-catalog membership, "
                          "binding semantics, references, ownership and reservations and discards private "
                          "state and scratch on failure. No publication."),
        return_argument_intention="The number of inserted binding records.")

    def stage_graph_with_mixed_bindings(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the mixed binding inputs and limits.")
        s.require(le(c(0), a(args, 8)), state)
        s.require(le(c(0), a(args, 12)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in
                   (1, 3, 4, 5, 6, 7, 14, 15, 18, 23, 27, 29, 30, 31)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        length = s.declare(g.native_call(6, 11, a(args, 31)), "Measure the ordered segment plan.")
        s.require(eq(g.binary("remainder", v(length), c(16)), c(0)), state)
        s.require(le(g.binary("divide", v(length), c(16)), a(args, 8)), state)
        offset = s.declare(c(0), "Track the next plan entry.")
        total = s.declare(c(0), "Measure the combined physical frame stream.")
        record_bytes = s.declare(c(0), "Bound combined record bytes.")
        entries = s.loop(g.binary("less", v(offset), v(length)))
        size = entries.declare(call(9, 14, a(args, 31), g.binary("add", v(offset), c(8))),
                               "Read the frame size.")
        entries.require(le(c(24), v(size)), state)
        entries.require(le(v(size), g.binary("subtract", c(2**63 - 1), v(total))), state)
        entries.require(le(g.binary("subtract", v(size), c(24)),
                           g.binary("subtract", a(args, 12), v(record_bytes))), state)
        entries.edge(g.assign(total, g.binary("add", v(total), v(size))))
        entries.edge(g.assign(record_bytes, g.binary("add", v(record_bytes), g.binary("subtract", v(size), c(24)))))
        entries.edge(g.assign(offset, g.binary("add", v(offset), c(16))))
        result = s.declare(c(0), "Track graph operations and inserted bindings.")
        frames = s.declare(g.native_call(6, 10, v(total)), "Allocate the exact mixed binding stream.")
        body, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.require(eq(g.call(mixed_binding_encode_function, mixed_binding_encode_arguments,
                               (a(args, 27), a(args, 30), a(args, 31), v(frames), a(args, 8),
                                a(args, 12))), v(total)), state)
        body.edge(g.assign(result, g.call(sized_binding_phase_function, sized_binding_phase_arguments,
                                         (*(a(args, index) if index != 27 else v(frames)
                                            for index in range(30)),))))
        release.edge(g.native_call(6, 17, v(frames)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release.block)))
        return v(result), s.position

    g.function(
        68, ("int64",) * 32, "int64", "Stage self-sized graph and mixed binding phases.",
        stage_graph_with_mixed_bindings,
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
                              "Distinct 16-byte source-tag and frame-size plan."),
        result_intention=("Number of graph operations and binding inserts. Caller validates standard-catalog "
                          "membership, ownership, reservations and executable/library semantics and discards "
                          "failed private drafts and outputs. No index edits or publication."),
        return_argument_intention="The number of completed graph operations and binding inserts.")

    def remove_then_split_create(block, args, allow_overflow=False):
        s = Steps(block)
        state = s.declare(c(0), "Check the shared budget and isolate caller buffers.")
        for index in (6, 7, 8, 9, 10, 11, 12, 13, 17):
            s.require(le(c(0), a(args, index)), state)
        if allow_overflow:
            for index in (18, 19, 20):
                s.require(le(c(0), a(args, index)), state)
            s.require(le(a(args, 20), c(1)), state)
        cache = s.declare(call(18, 9, a(args, 0)), "Borrow the active write set's cache.")
        handles = (a(args, 0), v(cache), *(a(args, index) for index in (1, 3, 4, 5, 14, 15, 16)))
        for index, first in enumerate(handles):
            for second in handles[index + 1:]:
                s.require(eq(eq(first, second), c(0)), state)
        removal_bytes = s.declare(g.native_call(6, 11, a(args, 3)), "Measure logical removals.")
        s.require(eq(g.binary("remainder", v(removal_bytes), c(24)), c(0)), state)
        removals = s.declare(g.binary("divide", v(removal_bytes), c(24)), "Count logical removals.")
        s.require(le(v(removals), a(args, 6)), state)
        remaining = s.declare(g.binary("subtract", a(args, 6), v(removals)), "Bound logical creations.")
        descriptors = s.declare(g.native_call(6, 11, a(args, 16)), "Measure bitmap descriptors.")
        s.require(eq(g.binary("remainder", v(descriptors), c(32)), c(0)), state)
        result = s.declare(c(0), "Count inserted physical records.")
        sizes = s.declare(g.native_call(6, 10, c(32)), "Allocate the creation sizing output.")
        body, release_sizes = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        body.edge(g.call(creation_size_function, creation_size_arguments,
                         (a(args, 4), a(args, 5), v(sizes), a(args, 7), a(args, 11), a(args, 12))))
        nodes = body.declare(call(9, 14, v(sizes), c(16)), "Count logical node creations.")
        physical_nodes = body.declare(call(9, 14, v(sizes), c(24)), "Count physical node records.")
        edge_bytes = body.declare(g.native_call(6, 11, a(args, 5)), "Measure logical edges.")
        edges = body.declare(g.binary("divide", v(edge_bytes), c(56)), "Count logical edge creations.")
        body.require(le(v(edges), a(args, 8)), state)
        body.require(le(v(nodes), v(remaining)), state)
        body.require(le(v(edges), g.binary("subtract", v(remaining), v(nodes))), state)
        removal_args = (a(args, 0), a(args, 1), a(args, 2), a(args, 3), v(removals),
                        *(a(args, index) for index in range(9, 16)))
        if allow_overflow:
            removed = body.declare(c(0), "Count removed graph operations.")
            reclaim, keep = body.branch(eq(a(args, 20), c(1)))
            reclaim.edge(g.assign(removed, call(68, 209, *removal_args, a(args, 16), a(args, 19))))
            keep.edge(g.assign(removed, call(68, 67, *removal_args)))
        else:
            removed = body.declare(call(68, 67, *removal_args),
                                   "Remove graph records and validate the intermediate draft.")
        body.require(eq(v(removed), v(removals)), state)
        vector = body.declare(call(7, 1, g.binary("divide", v(descriptors), c(32))),
                              "Allocate the bitmap-owner vector.")
        staged, release_vector = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
        workspace_sizes = (32, 4096, 4096, 4096, 4096, 4096, 4096, 4096, 16, 8192, 8, 4096)

        def allocate(steps, index, scratch):
            if index == len(workspace_sizes):
                descriptor, verify, root, leaf, left, right, bitmap, target, indexes, images, planned, work = scratch
                steps.edge(g.assign(result, g.call(
                    sized_creation_function, sized_creation_arguments,
                    (a(args, 0), a(args, 1), a(args, 2), a(args, 4), a(args, 16), descriptor, v(vector),
                     verify, root, leaf, left, right, bitmap, target, indexes, images, planned, a(args, 10), work,
                     a(args, 11), a(args, 12), a(args, 17), a(args, 18) if allow_overflow else c(0),
                     a(args, 5), a(args, 7), a(args, 9)))))
                steps.require(eq(v(result), g.binary("add", v(physical_nodes), v(edges))), state)
                steps.edge(call(68, 56, a(args, 0), a(args, 1), a(args, 2), a(args, 11), a(args, 9),
                                a(args, 12), a(args, 13), a(args, 14)))
                return
            handle = steps.declare(g.native_call(6, 10, c(workspace_sizes[index])),
                                   f"Allocate remove-create workspace {index + 1}.")
            inner, release = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            allocate(inner, index + 1, (*scratch, v(handle)))
            release.edge(g.native_call(6, 17, v(handle)))
            steps.edge(g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (inner.block, release.block)))

        allocate(staged, 0, ())
        release_vector.edge(call(7, 10, v(vector)))
        body.edge(g.call(BUILTINS["scoped_cleanup"],
                         (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                         (staged.block, release_vector.block)))
        release_sizes.edge(g.native_call(6, 17, v(sizes)))
        s.edge(g.call(BUILTINS["scoped_cleanup"],
                      (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                      (body.block, release_sizes.block)))
        return v(result), s.position

    g.function(
        69, ("int64",) * 18, "int64", "Remove graph records then create with bounded leaf splitting.",
        remove_then_split_create,
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed 24-byte logical removal entries.",
                              "Distinct tagged ordered logical node creation stream.",
                              "Distinct ordered fixed-width logical edge creation stream.",
                              "Nonnegative shared logical-operation limit.",
                              "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum total catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation leaf splits."),
        result_intention=("Number of inserted physical records. Each removal and creation phase must leave a "
                          "valid draft. Caller validates ownership, mapping and reservations, holds the "
                          "exclusive view stable and discards the private set and outputs on failure. "
                          "No indexes, overflow allocation or reclamation, or publication."),
        return_argument_intention="Number of inserted physical graph records.")
    g.function(
        70, ("int64",) * 21, "int64", "Remove and create graph records with bounded splits and overflow.",
        lambda block, args: remove_then_split_create(block, args, allow_overflow=True),
        parameter_intentions=("Disposable private active write set bound to a stable exclusively locked cache.",
                              "Distinct caller-validated directory page.", "Catalog table count, nine or ten.",
                              "Distinct packed 24-byte logical removal entries.",
                              "Distinct tagged ordered logical node creation stream.",
                              "Distinct ordered fixed-width logical edge creation stream.",
                              "Nonnegative shared logical-operation limit.",
                              "Nonnegative maximum created nodes.", "Nonnegative maximum created edges.",
                              "Nonnegative maximum record bytes.", "Nonnegative maximum staged pages.",
                              "Nonnegative maximum total catalog records.", "Nonnegative maximum catalog bytes.",
                              "Nonnegative per-tree logical footprint limit.",
                              "Distinct 16-byte output receiving final record bytes and count.",
                              "Distinct 16-byte output receiving removed node and edge counts.",
                              "Distinct complete caller-validated bitmap descriptor sequence.",
                              "Nonnegative maximum creation leaf splits.",
                              "Nonnegative maximum overflow pages allocated per created record; zero disables allocation.",
                              "Nonnegative maximum overflow pages reclaimed per removed record.",
                              "Zero or one to reclaim removed overflow chains."),
        result_intention=("Number of inserted physical records. Each removal and creation phase must leave a "
                          "valid draft. Caller validates ownership, mapping and reservations, holds the "
                          "exclusive view stable and discards the private set and outputs on failure. "
                          "No indexes or publication."),
        return_argument_intention="Number of inserted physical graph records.")
    document = g.document()
    document["metadata"][0]["library_id"] = 79
    return document


if __name__ == "__main__":
    print_document(build(), compact_rows=True)
