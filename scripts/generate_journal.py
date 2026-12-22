"""Generate experimental GUBID rollback-journal format and validation functions."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


MAX_ENTRIES = (MAX_PAGES - 2) // 2


def build():
    graph = Graph()
    graph.node(K.EXCEPTION_TYPE, node_id=BUILTINS["other_io_exception"])
    graph.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    graph.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        graph.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    page = {}
    for external, count in ((4, 1), (5, 3), (6, 3), (8, 1), (9, 1),
                            (11, 1), (12, 1), (13, 2), (14, 2), (15, 3)):
        function = graph.node(K.EXTERNAL_FUNCTION, f"Call page library operation {external}.")
        prototype, arguments = graph.prototype(("int64",) * count, "int64")
        graph.edge(function, prototype, 1, 0)
        graph.imports.append({"local_node_id": function, "library_id": 9,
                              "external_id": external, "source": 0, "bundle_version": None})
        page[external] = function, arguments
    sync = graph.node(K.EXTERNAL_FUNCTION, "Request file synchronization after page replay.")
    prototype, definitions = graph.prototype(("int64",), "int64")
    graph.edge(sync, prototype, 1, 0)
    graph.imports.append({"local_node_id": sync, "library_id": 6,
                          "external_id": 7, "source": 1, "bundle_version": 7})
    graph.native[(6, 7)] = sync, definitions
    lock_mode = graph.node(K.EXTERNAL_FUNCTION, "Check the lock mode recorded for a file handle.")
    prototype, definitions = graph.prototype(("int64",), "int64")
    graph.edge(lock_mode, prototype, 1, 0)
    graph.imports.append({"local_node_id": lock_mode, "library_id": 6,
                          "external_id": 21, "source": 1, "bundle_version": 7})
    graph.native[(6, 21)] = lock_mode, definitions
    copy = graph.node(K.EXTERNAL_FUNCTION, "Copy replacement bytes into the page buffer.")
    prototype, definitions = graph.prototype(("int64",) * 5, "int64")
    graph.edge(copy, prototype, 1, 0)
    graph.imports.append({"local_node_id": copy, "library_id": 6,
                          "external_id": 15, "source": 1, "bundle_version": 7})
    graph.native[(6, 15)] = copy, definitions
    publication = graph.node(K.EXTERNAL_FUNCTION, "Publish the locked journal alongside its locked database.")
    prototype, definitions = graph.prototype(("int64", "int64", "text", "text", "text", "text"), "int64")
    graph.edge(publication, prototype, 1, 0)
    graph.imports.append({"local_node_id": publication, "library_id": 6,
                          "external_id": 22, "source": 1, "bundle_version": 7})
    graph.native[(6, 22)] = publication, definitions
    for external in (23, 24):
        function = graph.node(K.EXTERNAL_FUNCTION, f"Check or remove a locked journal: operation {external}.")
        prototype, definitions = graph.prototype(("int64", "int64", "text", "text", "text"), "int64")
        graph.edge(function, prototype, 1, 0)
        graph.imports.append({"local_node_id": function, "library_id": 6,
                              "external_id": external, "source": 1, "bundle_version": 7})
        graph.native[(6, external)] = function, definitions
    for external, parameters in ((1, ("text", "int64")), (2, ("int64",)),
                                 (6, ("int64", "int64")),
                                 (8, ("int64", "int64")),
                                 (25, ("int64", "text", "text", "text"))):
        function = graph.node(K.EXTERNAL_FUNCTION, f"Manage a discovered journal: operation {external}.")
        prototype, definitions = graph.prototype(parameters, "int64")
        graph.edge(function, prototype, 1, 0)
        graph.imports.append({"local_node_id": function, "library_id": 6,
                              "external_id": external, "source": 1, "bundle_version": 7})
        graph.native[(6, external)] = function, definitions

    def value(arguments, position):
        return graph.argument_value(arguments[position])

    def call_page(external, *values):
        function, definitions = page[external]
        return graph.call(function, definitions, values)

    def call(function, definitions, *values):
        return graph.call(function, definitions, values)

    def require(block, position, condition, state, exception):
        valid, invalid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(state, graph.fail(exception)), 1, 0)
        graph.edge(block, graph.branch(condition, valid, invalid), 1, position)

    def positive(get):
        return graph.binary("less", graph.constant(0), get())

    def at_most(get, limit):
        return graph.binary("less", get(), graph.constant(limit + 1))

    def nonnegative(get):
        return graph.binary("equal", graph.binary("less", get(), graph.constant(0)), graph.constant(0))

    def header_checks(block, start, state, get, exception):
        checks = (
            positive(lambda: get(0)),
            positive(lambda: get(1)),
            at_most(lambda: get(1), MAX_PAGES),
            positive(lambda: get(2)),
            positive(lambda: get(3)),
            at_most(lambda: get(3), MAX_ENTRIES),
            graph.binary("equal", graph.binary("less", get(1), get(3)), graph.constant(0)),
        )
        for index, condition in enumerate(checks):
            require(block, start + index, condition, state, exception)
        return start + len(checks)

    def initialize_metadata(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check the destination before clearing it.")
        length = graph.native_call(6, 11, value(args, 0))
        require(block, 1, graph.binary("equal", length, graph.constant(PAGE_SIZE)),
                state, "bounds_exception")
        graph.edge(block, graph.native_call(6, 14, value(args, 0), graph.constant(0),
                                           graph.constant(PAGE_SIZE), graph.constant(0)), 1, 2)
        fixed = (*b"GUBID", None, ord("0"), ord("1"), 0, 16, 0, 0)
        position = 3
        for index, byte in enumerate(fixed):
            content = value(args, 1) if byte is None else graph.constant(byte)
            graph.edge(block, graph.native_call(6, 13, value(args, 0), graph.constant(index), content),
                       1, position)
            position += 1
        for index in range(4):
            graph.edge(block, call_page(15, value(args, 0), graph.constant(16 + 8 * index),
                                       value(args, index + 2)), 1, position)
            position += 1
        return call_page(8, value(args, 0)), position

    init_meta, init_meta_args = graph.function(
        None, ("int64",) * 6, "int64", "Initialize and seal journal metadata.", initialize_metadata)

    def initialize_header(kind):
        def body(block, args):
            state = graph.declare(block, 0, graph.constant(0), "Validate journal dimensions.")
            position = header_checks(block, 1, state, lambda index: value(args, index + 1),
                                     "numeric_range_exception")
            return call(init_meta, init_meta_args, value(args, 0), graph.constant(kind),
                        *(value(args, index) for index in range(1, 5))), position
        return body

    header_fn, header_args = graph.function(
        1, ("int64",) * 5, "int64",
        "Initialize the rollback journal header with identity, original length and transaction ID.",
        initialize_header(ord("J")))
    footer_fn, footer_args = graph.function(
        3, ("int64",) * 5, "int64",
        "Initialize the rollback journal completion footer.", initialize_header(ord("E")))

    def initialize_record(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Validate a page preimage descriptor.")
        checks = (
            positive(lambda: value(args, 1)),
            positive(lambda: value(args, 2)),
            nonnegative(lambda: value(args, 3)),
            at_most(lambda: value(args, 3), MAX_PAGES - 1),
            nonnegative(lambda: value(args, 4)),
            at_most(lambda: value(args, 4), 2**32 - 1),
        )
        for index, condition in enumerate(checks):
            require(block, index + 1, condition, state, "numeric_range_exception")
        return call(init_meta, init_meta_args, value(args, 0), graph.constant(ord("R")),
                    *(value(args, index) for index in range(1, 5))), 7

    record_fn, record_args = graph.function(
        2, ("int64",) * 5, "int64",
        "Initialize a preimage descriptor with identity, transaction, page index and checksum.",
        initialize_record)

    def checksum(block, args):
        first = graph.declare(block, 0, graph.constant(1), "Track Adler-32's first sum.")
        second = graph.declare(block, 1, graph.constant(0), "Track Adler-32's second sum.")
        cursor = graph.declare(block, 2, graph.constant(0), "Scan every byte of the original page.")
        length = graph.native_call(6, 11, value(args, 0))
        require(block, 3, graph.binary("equal", length, graph.constant(PAGE_SIZE)),
                first, "bounds_exception")
        body = graph.node(K.BLOCK, "Accumulate an accidental-corruption check over a complete preimage.")
        byte = graph.native_call(6, 12, value(args, 0), graph.local_value(cursor))
        graph.edge(body, graph.assign(first, graph.binary(
            "remainder", graph.binary("add", graph.local_value(first), byte), graph.constant(65521))), 1, 0)
        graph.edge(body, graph.assign(second, graph.binary(
            "remainder", graph.binary("add", graph.local_value(second), graph.local_value(first)),
            graph.constant(65521))), 1, 1)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                            graph.constant(1))), 1, 2)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.constant(PAGE_SIZE)), body), 1, 4)
        return graph.binary("add", graph.binary("multiply", graph.local_value(second),
                                               graph.constant(65536)), graph.local_value(first)), 5

    checksum_fn, checksum_args = graph.function(
        4, ("int64",), "int64", "Compute Adler-32 over an entire original page.", checksum)

    def validate_metadata(block, args):
        state = graph.declare(block, 0, call_page(9, value(args, 0)),
                              "Reject a damaged metadata checksum before reading fields.")
        fixed = (*b"GUBID", None, ord("0"), ord("1"), 0, 16, 0, 0)
        position = 1
        for index, byte in enumerate(fixed):
            expected = value(args, 1) if byte is None else graph.constant(byte)
            actual = graph.native_call(6, 12, value(args, 0), graph.constant(index))
            require(block, position, graph.binary("equal", actual, expected), state, "binary_format_exception")
            position += 1
        for start, end in ((12, 16), (48, PAGE_SIZE - 4)):
            cursor = graph.declare(block, position, graph.constant(start), "Scan reserved metadata bytes.")
            position += 1
            body = graph.node(K.BLOCK, "Reject unknown nonzero reserved bytes.")
            actual = graph.native_call(6, 12, value(args, 0), graph.local_value(cursor))
            require(body, 0, graph.binary("equal", actual, graph.constant(0)),
                    state, "binary_format_exception")
            graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                               graph.constant(1))), 1, 1)
            graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                      graph.constant(end)), body), 1, position)
            position += 1
        return graph.constant(0), position

    validate_meta, validate_meta_args = graph.function(
        None, ("int64", "int64"), "int64", "Validate a journal metadata page.", validate_metadata)

    def read_record(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check a preimage before exposing it.")
        record_page = graph.binary("add", graph.constant(1),
                                   graph.binary("multiply", graph.constant(2), value(args, 2)))
        graph.edge(block, call_page(5, value(args, 0), record_page, value(args, 1)), 1, 1)
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 1), graph.constant(ord("R"))), 1, 2)
        fields = []
        for index in range(4):
            fields.append(graph.declare(block, 3 + index,
                                        call_page(14, value(args, 1), graph.constant(16 + 8 * index)),
                                        "Retain a checked preimage descriptor field."))
        r = lambda index: graph.local_value(fields[index])
        checks = (
            graph.binary("equal", r(0), value(args, 3)),
            graph.binary("equal", r(1), value(args, 4)),
            graph.binary("less", value(args, 6), r(2)),
            graph.binary("less", r(2), value(args, 5)),
            at_most(lambda: r(3), 2**32 - 1),
        )
        for index, condition in enumerate(checks):
            require(block, 7 + index, condition, state, "binary_format_exception")
        data_page = graph.binary("add", graph.constant(2),
                                 graph.binary("multiply", graph.constant(2), value(args, 2)))
        graph.edge(block, call_page(5, value(args, 0), data_page, value(args, 1)), 1, 12)
        computed = call(checksum_fn, checksum_args, value(args, 1))
        require(block, 13, graph.binary("equal", computed, r(3)), state, "binary_format_exception")
        return r(2), 14

    read_record_fn, read_record_args = graph.function(
        None, ("int64",) * 7, "int64",
        "Validate and load an ordered journal preimage into a reusable buffer.", read_record)

    def validate_journal(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Reject a journal before any database mutation.")
        require(block, 1, positive(lambda: value(args, 2)), state, "numeric_range_exception")
        graph.edge(block, call_page(5, value(args, 0), graph.constant(0), value(args, 1)), 1, 2)
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 1), graph.constant(ord("J"))), 1, 3)
        fields = []
        for index in range(4):
            fields.append(graph.declare(block, 4 + index,
                                        call_page(14, value(args, 1), graph.constant(16 + 8 * index)),
                                        "Retain a validated journal header field."))
        get = lambda index: graph.local_value(fields[index])
        position = header_checks(block, 8, state, get, "binary_format_exception")
        require(block, position, graph.binary("equal", get(0), value(args, 2)),
                state, "binary_format_exception")
        position += 1
        expected_pages = graph.binary(
            "add", graph.constant(2), graph.binary("multiply", graph.constant(2), get(3)))
        actual_pages = call_page(4, value(args, 0))
        require(block, position, graph.binary("equal", expected_pages, actual_pages),
                state, "binary_format_exception")
        position += 1
        cursor = graph.declare(block, position, graph.constant(0), "Visit journal records in order.")
        previous = graph.declare(block, position + 1, graph.constant(-1), "Reject duplicate or reordered pages.")
        position += 2
        body = graph.node(K.BLOCK, "Validate a descriptor and its complete original page.")
        checked = call(read_record_fn, read_record_args, value(args, 0), value(args, 1),
                       graph.local_value(cursor), get(0), get(2), get(1), graph.local_value(previous))
        graph.edge(body, graph.assign(previous, checked), 1, 0)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 1)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor), get(3)), body), 1, position)
        position += 1
        footer_page = graph.binary("add", graph.constant(1),
                                   graph.binary("multiply", graph.constant(2), get(3)))
        graph.edge(block, call_page(5, value(args, 0), footer_page, value(args, 1)), 1, position)
        position += 1
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 1), graph.constant(ord("E"))),
                   1, position)
        position += 1
        for index in range(4):
            footer_field = call_page(14, value(args, 1), graph.constant(16 + 8 * index))
            require(block, position, graph.binary("equal", footer_field, get(index)),
                    state, "binary_format_exception")
            position += 1
        return get(3), position

    validate_fn, validate_args = graph.function(
        5, ("int64", "int64", "int64"), "int64",
        "Validate a complete ordered journal, all preimages and its completion footer.", validate_journal)

    def replay(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Require exclusive locks on both file handles.")
        for index in (0, 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, index + 1, graph.binary("equal", mode, graph.constant(2)),
                    state, "other_io_exception")
        count = graph.declare(block, 3, call(validate_fn, validate_args, value(args, 1), value(args, 2),
                                            value(args, 3)), "Validate the entire journal before any write.")
        database_pages = graph.declare(block, 4, call_page(13, value(args, 0), value(args, 2)),
                                       "Require an intact database header and unchanged file length.")
        identity = graph.declare(block, 5, call_page(12, value(args, 2)), "Read the database identity.")
        require(block, 6, graph.binary("equal", graph.local_value(identity), value(args, 3)),
                identity, "binary_format_exception")
        graph.edge(block, call_page(5, value(args, 1), graph.constant(0), value(args, 2)), 1, 7)
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 2), graph.constant(ord("J"))), 1, 8)
        fields = []
        for index in range(4):
            fields.append(graph.declare(block, 9 + index,
                                        call_page(14, value(args, 2), graph.constant(16 + 8 * index)),
                                        "Recheck the journal header before replay."))
        get = lambda index: graph.local_value(fields[index])
        position = header_checks(block, 13, identity, get, "binary_format_exception")
        for condition in (graph.binary("equal", get(0), value(args, 3)),
                          graph.binary("equal", get(1), graph.local_value(database_pages)),
                          graph.binary("equal", get(3), graph.local_value(count))):
            require(block, position, condition, identity, "binary_format_exception")
            position += 1
        first = graph.declare(block, position,
                              call(read_record_fn, read_record_args, value(args, 1), value(args, 2),
                                   graph.constant(0), get(0), get(2), get(1), graph.constant(-1)),
                              "Reject header-page restoration in this fixed-length prototype.")
        position += 1
        require(block, position, positive(lambda: graph.local_value(first)), identity, "binary_format_exception")
        position += 1
        cursor = graph.declare(block, position, graph.constant(0), "Replay original pages in order.")
        previous = graph.declare(block, position + 1, graph.constant(0), "Require non-header page IDs.")
        position += 2
        body = graph.node(K.BLOCK, "Revalidate and restore one original page.")
        page_index = graph.declare(body, 0,
                                   call(read_record_fn, read_record_args, value(args, 1), value(args, 2),
                                        graph.local_value(cursor), get(0), get(2), get(1),
                                        graph.local_value(previous)), "Identify the checked original page.")
        graph.edge(body, call_page(6, value(args, 0), graph.local_value(page_index), value(args, 2)), 1, 1)
        graph.edge(body, graph.assign(previous, graph.local_value(page_index)), 1, 2)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 3)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), body), 1, position)
        return graph.native_call(6, 7, value(args, 0)), position + 1

    replay_fn, replay_args = graph.function(
        6, ("int64",) * 4, "int64",
        "Replay a validated fixed-length, non-header journal and sync the database.", replay)

    def prepare_single(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check locks and inputs before writing a journal.")
        for index in (0, 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, index + 1, graph.binary("equal", mode, graph.constant(2)),
                    state, "other_io_exception")
        distinct = graph.binary("equal", graph.binary("equal", value(args, 0), value(args, 1)),
                                graph.constant(0))
        require(block, 3, distinct, state, "other_io_exception")
        require(block, 4, positive(lambda: value(args, 4)), state, "numeric_range_exception")
        count = graph.declare(block, 5, call_page(13, value(args, 0), value(args, 2)),
                              "Check the database header and physical page count.")
        identity = graph.declare(block, 6, call_page(12, value(args, 2)), "Read the database identity.")
        require(block, 7, graph.binary("equal", graph.local_value(identity), value(args, 3)),
                state, "binary_format_exception")
        require(block, 8, positive(lambda: value(args, 5)), state, "bounds_exception")
        require(block, 9, graph.binary("less", value(args, 5), graph.local_value(count)),
                state, "bounds_exception")
        empty = graph.native_call(6, 5, value(args, 1))
        require(block, 10, graph.binary("equal", empty, graph.constant(0)), state, "other_io_exception")
        graph.edge(block, call_page(5, value(args, 0), value(args, 5), value(args, 2)), 1, 11)
        crc = graph.declare(block, 12, call(checksum_fn, checksum_args, value(args, 2)),
                            "Retain the complete original page checksum.")
        graph.edge(block, call_page(6, value(args, 1), graph.constant(2), value(args, 2)), 1, 13)
        graph.edge(block, call(header_fn, header_args, value(args, 2), graph.local_value(identity),
                               graph.local_value(count), value(args, 4), graph.constant(1)), 1, 14)
        graph.edge(block, call_page(6, value(args, 1), graph.constant(0), value(args, 2)), 1, 15)
        graph.edge(block, call(record_fn, record_args, value(args, 2), graph.local_value(identity),
                               value(args, 4), value(args, 5), graph.local_value(crc)), 1, 16)
        graph.edge(block, call_page(6, value(args, 1), graph.constant(1), value(args, 2)), 1, 17)
        graph.edge(block, call(footer_fn, footer_args, value(args, 2), graph.local_value(identity),
                               graph.local_value(count), value(args, 4), graph.constant(1)), 1, 18)
        graph.edge(block, call_page(6, value(args, 1), graph.constant(3), value(args, 2)), 1, 19)
        graph.edge(block, call(validate_fn, validate_args, value(args, 1), value(args, 2),
                               graph.local_value(identity)), 1, 20)
        return graph.native_call(6, 7, value(args, 1)), 21

    graph.function(7, ("int64",) * 6, "int64",
                   "Prepare and sync a validated single-page rollback journal without publishing it.",
                   prepare_single)

    def prepare_many(block, args, include_header=False):
        state = graph.declare(block, 0, graph.constant(0), "Check inputs before writing a journal.")
        for index in (0, 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, index + 1, graph.binary("equal", mode, graph.constant(2)),
                    state, "other_io_exception")
        for position, left, right in ((3, 0, 1), (4, 2, 5)):
            distinct = graph.binary("equal", graph.binary("equal", value(args, left), value(args, right)),
                                    graph.constant(0))
            require(block, position, distinct, state, "other_io_exception")
        require(block, 5, positive(lambda: value(args, 4)), state, "numeric_range_exception")
        pages = graph.declare(block, 6, call_page(13, value(args, 0), value(args, 2)),
                              "Check the database header and physical page count.")
        identity = graph.declare(block, 7, call_page(12, value(args, 2)), "Read the database identity.")
        require(block, 8, graph.binary("equal", graph.local_value(identity), value(args, 3)),
                state, "binary_format_exception")
        empty = graph.native_call(6, 5, value(args, 1))
        require(block, 9, graph.binary("equal", empty, graph.constant(0)), state, "other_io_exception")
        length = graph.declare(block, 10, graph.native_call(6, 11, value(args, 5)),
                               "Read the encoded index list length.")
        aligned = graph.binary("remainder", graph.local_value(length), graph.constant(8))
        require(block, 11, graph.binary("equal", aligned, graph.constant(0)), state, "bounds_exception")
        count = graph.declare(block, 12, graph.binary("divide", graph.local_value(length), graph.constant(8)),
                              "Count the requested original pages.")
        require(block, 13, positive(lambda: graph.local_value(count)), state, "bounds_exception")
        require(block, 14, at_most(lambda: graph.local_value(count), MAX_ENTRIES),
                state, "bounds_exception")
        if include_header:
            within_pages = graph.binary("equal", graph.binary("less", graph.local_value(pages),
                                                              graph.local_value(count)), graph.constant(0))
        else:
            within_pages = graph.binary("less", graph.local_value(count), graph.local_value(pages))
        require(block, 15, within_pages, state, "bounds_exception")
        cursor = graph.declare(block, 16, graph.constant(0), "Validate the entire list before writing.")
        previous = graph.declare(block, 17, graph.constant(-1 if include_header else 0),
                                 "Require strictly increasing page indexes.")
        shift = 0
        if include_header:
            first = call_page(14, value(args, 5), graph.constant(0))
            require(block, 18, graph.binary("equal", first, graph.constant(0)), state, "bounds_exception")
            shift = 1
        check = graph.node(K.BLOCK, "Check one encoded page index.")
        offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(check, 0, call_page(14, value(args, 5), offset), "Read a page index.")
        require(check, 1, graph.binary("less", graph.local_value(previous), graph.local_value(index)),
                state, "bounds_exception")
        require(check, 2, graph.binary("less", graph.local_value(index), graph.local_value(pages)),
                state, "bounds_exception")
        graph.edge(check, graph.assign(previous, graph.local_value(index)), 1, 3)
        graph.edge(check, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                            graph.constant(1))), 1, 4)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), check), 1, 18 + shift)
        graph.edge(block, call(header_fn, header_args, value(args, 2), graph.local_value(identity),
                               graph.local_value(pages), value(args, 4), graph.local_value(count)), 1, 19 + shift)
        graph.edge(block, call_page(6, value(args, 1), graph.constant(0), value(args, 2)), 1, 20 + shift)
        graph.edge(block, graph.assign(cursor, graph.constant(0)), 1, 21 + shift)
        body = graph.node(K.BLOCK, "Write one preimage and its descriptor.")
        offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(body, 0, call_page(14, value(args, 5), offset), "Read the validated index.")
        graph.edge(body, call_page(5, value(args, 0), graph.local_value(index), value(args, 2)), 1, 1)
        checksum = graph.declare(body, 2, call(checksum_fn, checksum_args, value(args, 2)),
                                 "Check the entire original page.")
        data_page = graph.binary("add", graph.constant(2),
                                 graph.binary("multiply", graph.constant(2), graph.local_value(cursor)))
        graph.edge(body, call_page(6, value(args, 1), data_page, value(args, 2)), 1, 3)
        graph.edge(body, call(record_fn, record_args, value(args, 2), graph.local_value(identity),
                              value(args, 4), graph.local_value(index), graph.local_value(checksum)), 1, 4)
        descriptor = graph.binary("add", graph.constant(1),
                                  graph.binary("multiply", graph.constant(2), graph.local_value(cursor)))
        graph.edge(body, call_page(6, value(args, 1), descriptor, value(args, 2)), 1, 5)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 6)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), body), 1, 22 + shift)
        graph.edge(block, call(footer_fn, footer_args, value(args, 2), graph.local_value(identity),
                               graph.local_value(pages), value(args, 4), graph.local_value(count)), 1, 23 + shift)
        footer = graph.binary("add", graph.constant(1),
                              graph.binary("multiply", graph.constant(2), graph.local_value(count)))
        graph.edge(block, call_page(6, value(args, 1), footer, value(args, 2)), 1, 24 + shift)
        graph.edge(block, call(validate_fn, validate_args, value(args, 1), value(args, 2),
                               graph.local_value(identity)), 1, 25 + shift)
        return graph.native_call(6, 7, value(args, 1)), 26 + shift

    prepare_fn, prepare_args = graph.function(
        8, ("int64",) * 6, "int64",
        "Prepare and sync an ordered multi-page rollback journal without publishing it.", prepare_many)

    def prepare_and_publish(block, args):
        graph.edge(block, call(prepare_fn, prepare_args, *(value(args, index) for index in range(6))), 1, 0)
        return graph.native_call(6, 22, value(args, 0), value(args, 1),
                                 *(value(args, index) for index in range(6, 10))), 1

    published_fn, published_args = graph.function(
        9, ("int64",) * 6 + ("text",) * 4, "int64",
        "Prepare, validate and publish a journal without changing database pages.", prepare_and_publish)

    def validate_header_preimage(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Require an exclusively locked journal.")
        mode = graph.native_call(6, 21, value(args, 0))
        require(block, 1, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        graph.edge(block, call(validate_fn, validate_args, value(args, 0), value(args, 1), value(args, 2)), 1, 2)
        graph.edge(block, call_page(5, value(args, 0), graph.constant(0), value(args, 1)), 1, 3)
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 1), graph.constant(ord("J"))), 1, 4)
        fields = []
        for index in range(4):
            fields.append(graph.declare(block, 5 + index,
                                        call_page(14, value(args, 1), graph.constant(16 + 8 * index)),
                                        "Retain a checked journal header field."))
        get = lambda index: graph.local_value(fields[index])
        position = header_checks(block, 9, state, get, "binary_format_exception")
        require(block, position, graph.binary("equal", get(0), value(args, 2)), state, "binary_format_exception")
        position += 1
        first = graph.declare(block, position,
                              call(read_record_fn, read_record_args, value(args, 0), value(args, 1),
                                   graph.constant(0), get(0), get(2), get(1), graph.constant(-1)),
                              "Load the mandatory original database header.")
        position += 1
        require(block, position, graph.binary("equal", graph.local_value(first), graph.constant(0)),
                state, "binary_format_exception")
        position += 1
        pages = call_page(11, value(args, 1))
        require(block, position, graph.binary("equal", pages, get(1)), state, "binary_format_exception")
        position += 1
        identity = call_page(12, value(args, 1))
        require(block, position, graph.binary("equal", identity, get(0)), state, "binary_format_exception")
        return get(1), position + 1

    header_preimage_fn, header_preimage_args = graph.function(
        14, ("int64",) * 3, "int64",
        "Validate a complete locked journal and its original database header preimage.",
        validate_header_preimage)

    def replay_header_growth(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Require distinct exclusively locked handles.")
        for position, index in enumerate((0, 1), 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, position, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        distinct = graph.binary("equal", graph.binary("equal", value(args, 0), value(args, 1)),
                                graph.constant(0))
        require(block, 3, distinct, state, "other_io_exception")
        pages = graph.declare(block, 4, call(header_preimage_fn, header_preimage_args, value(args, 1),
                                             value(args, 2), value(args, 3)),
                              "Validate the entire journal and its original database header.")
        original_size = graph.declare(block, 5, graph.binary("multiply", graph.local_value(pages),
                                                              graph.constant(PAGE_SIZE)),
                                      "Compute the original database length.")
        actual_size = graph.declare(block, 6, graph.native_call(6, 5, value(args, 0)),
                                    "Measure any missing original tail.")
        graph.edge(block, call_page(5, value(args, 1), graph.constant(0), value(args, 2)), 1, 7)
        graph.edge(block, call(validate_meta, validate_meta_args, value(args, 2), graph.constant(ord("J"))), 1, 8)
        fields = []
        for index in range(4):
            fields.append(graph.declare(block, 9 + index,
                                        call_page(14, value(args, 2), graph.constant(16 + 8 * index)),
                                        "Recheck the journal header before replay."))
        get = lambda index: graph.local_value(fields[index])
        position = header_checks(block, 13, state, get, "binary_format_exception")
        for condition in (graph.binary("equal", get(0), value(args, 3)),
                          graph.binary("equal", get(1), graph.local_value(pages))):
            require(block, position, condition, state, "binary_format_exception")
            position += 1
        missing, intact = graph.node(K.BLOCK), graph.node(K.BLOCK)
        first_missing = graph.declare(missing, 0,
                                      graph.binary("divide", graph.local_value(actual_size),
                                                   graph.constant(PAGE_SIZE)),
                                      "Include a partially missing page in the required tail.")
        expected = graph.declare(missing, 1, graph.local_value(first_missing),
                                 "Require a preimage for every missing page.")
        scan = graph.declare(missing, 2, graph.constant(0), "Inspect all journal indexes before mutation.")
        prior = graph.declare(missing, 3, graph.constant(-1), "Verify increasing journal indexes.")
        check = graph.node(K.BLOCK, "Check one original-page preimage.")
        checked = graph.declare(check, 0, call(read_record_fn, read_record_args, value(args, 1), value(args, 2),
                                                graph.local_value(scan), get(0), get(2), get(1),
                                                graph.local_value(prior)), "Read a checked original page index.")
        needed, earlier = graph.node(K.BLOCK), graph.node(K.BLOCK)
        require(needed, 0, graph.binary("equal", graph.local_value(checked), graph.local_value(expected)),
                state, "binary_format_exception")
        graph.edge(needed, graph.assign(expected, graph.binary("add", graph.local_value(expected),
                                                               graph.constant(1))), 1, 1)
        in_tail = graph.binary("equal", graph.binary("less", graph.local_value(checked),
                                                     graph.local_value(first_missing)), graph.constant(0))
        graph.edge(check, graph.branch(in_tail, needed, earlier), 1, 1)
        graph.edge(check, graph.assign(prior, graph.local_value(checked)), 1, 2)
        graph.edge(check, graph.assign(scan, graph.binary("add", graph.local_value(scan),
                                                          graph.constant(1))), 1, 3)
        graph.edge(missing, graph.loop(graph.binary("less", graph.local_value(scan), get(3)), check), 1, 4)
        require(missing, 5, graph.binary("equal", graph.local_value(expected), graph.local_value(pages)),
                state, "binary_format_exception")
        shorter = graph.binary("less", graph.local_value(actual_size), graph.local_value(original_size))
        graph.edge(block, graph.branch(shorter, missing, intact), 1, position)
        position += 1
        cursor = graph.declare(block, position, graph.constant(0), "Replay original pages in order.")
        previous = graph.declare(block, position + 1, graph.constant(-1), "Require ordered preimages.")
        position += 2
        body = graph.node(K.BLOCK, "Revalidate and restore one original page.")
        index = graph.declare(body, 0, call(read_record_fn, read_record_args, value(args, 1), value(args, 2),
                                            graph.local_value(cursor), get(0), get(2), get(1),
                                            graph.local_value(previous)), "Identify the checked original page.")
        offset = graph.binary("multiply", graph.local_value(index), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 19, value(args, 0), offset, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 1)
        graph.edge(body, graph.assign(previous, graph.local_value(index)), 1, 2)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 3)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor), get(3)), body), 1, position)
        graph.edge(block, graph.native_call(6, 6, value(args, 0), graph.local_value(original_size)), 1, position + 1)
        return graph.native_call(6, 7, value(args, 0)), position + 2

    growth_replay_fn, growth_replay_args = graph.function(
        15, ("int64",) * 4, "int64",
        "Replay original pages, restoring complete journaled missing tails and truncating growth.",
        replay_header_growth)

    def recover(block, args):
        def paths():
            return (value(args, 0), value(args, 1), *(value(args, index) for index in range(4, 7)))
        graph.edge(block, graph.native_call(6, 23, *paths()), 1, 0)
        graph.edge(block, call(validate_fn, validate_args, value(args, 1), value(args, 2), value(args, 3)), 1, 1)
        graph.edge(block, call_page(5, value(args, 1), graph.constant(1), value(args, 2)), 1, 2)
        first = call_page(14, value(args, 2), graph.constant(32))
        growth, fixed = graph.node(K.BLOCK), graph.node(K.BLOCK)
        arguments = [value(args, index) for index in range(4)]
        graph.edge(growth, call(growth_replay_fn, growth_replay_args, *arguments), 1, 0)
        graph.edge(fixed, call(replay_fn, replay_args, *arguments), 1, 0)
        graph.edge(block, graph.branch(graph.binary("equal", first, graph.constant(0)), growth, fixed), 1, 3)
        return graph.native_call(6, 24, *paths()), 4

    recover_fn, recover_args = graph.function(
        10, ("int64",) * 4 + ("text",) * 3, "int64",
        "Recover locked fixed-page or header-resize journals and remove the checked journal after sync.", recover)

    def commit_pages(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check replacement buffers before publication.")
        for position, left in enumerate((2, 5), 1):
            different = graph.binary("equal", graph.binary("equal", value(args, left), value(args, 6)),
                                     graph.constant(0))
            require(block, position, different, state, "other_io_exception")
        length = graph.declare(block, 3, graph.native_call(6, 11, value(args, 5)),
                               "Count encoded page indexes.")
        aligned = graph.binary("remainder", graph.local_value(length), graph.constant(8))
        require(block, 4, graph.binary("equal", aligned, graph.constant(0)), state, "bounds_exception")
        count = graph.declare(block, 5, graph.binary("divide", graph.local_value(length), graph.constant(8)),
                              "Count pages to replace.")
        require(block, 6, positive(lambda: graph.local_value(count)), state, "bounds_exception")
        require(block, 7, at_most(lambda: graph.local_value(count), MAX_ENTRIES), state, "bounds_exception")
        replacement_length = graph.native_call(6, 11, value(args, 6))
        expected_length = graph.binary("multiply", graph.local_value(count), graph.constant(PAGE_SIZE))
        require(block, 8, graph.binary("equal", replacement_length, expected_length), state, "bounds_exception")
        arguments = [value(args, index) for index in range(6)]
        arguments.extend(value(args, index) for index in range(7, 11))
        graph.edge(block, call(published_fn, published_args, *arguments), 1, 9)
        cursor = graph.declare(block, 10, graph.constant(0), "Write only the journaled pages.")
        body = graph.node(K.BLOCK, "Write one replacement page after journal publication.")
        offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(body, 0, call_page(14, value(args, 5), offset), "Read the journaled page index.")
        source = graph.binary("multiply", graph.local_value(cursor), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 15, value(args, 6), source, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 1)
        graph.edge(body, call_page(6, value(args, 0), graph.local_value(index), value(args, 2)), 1, 2)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 3)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), body), 1, 11)
        graph.edge(block, graph.native_call(6, 7, value(args, 0)), 1, 12)
        return graph.native_call(6, 24, value(args, 0), value(args, 1), value(args, 7),
                                 value(args, 8), value(args, 10)), 13

    graph.function(11, ("int64",) * 7 + ("text",) * 4, "int64",
                   "Commit locked fixed-length non-header page replacements using a rollback journal.",
                   commit_pages)

    def recover_on_open(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check the expected database identity.")
        require(block, 1, positive(lambda: value(args, 2)), state, "numeric_range_exception")
        journal = graph.declare(block, 2, graph.native_call(6, 25, value(args, 0),
                                *(value(args, index) for index in range(3, 6))),
                                "Discover and lock the designated journal if present.")
        found, missing = graph.node(K.BLOCK), graph.node(K.BLOCK)
        body, cleanup = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(body, call(recover_fn, recover_args, value(args, 0), graph.local_value(journal),
                              value(args, 1), value(args, 2),
                              *(value(args, index) for index in range(3, 6))), 1, 0)
        graph.edge(cleanup, graph.native_call(6, 2, graph.local_value(journal)), 1, 0)
        scope = graph.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body, cleanup))
        graph.edge(found, scope, 1, 0)
        graph.edge(block, graph.branch(positive(lambda: graph.local_value(journal)), found, missing), 1, 3)
        graph.edge(block, call_page(13, value(args, 0), value(args, 1)), 1, 4)
        identity = call_page(12, value(args, 1))
        require(block, 5, graph.binary("equal", identity, value(args, 2)), state, "binary_format_exception")
        return positive(lambda: graph.local_value(journal)), 6

    open_recover_fn, open_recover_args = graph.function(
        12, ("int64",) * 3 + ("text",) * 3, "int64",
        "Discover and recover a journal under the database lock, then validate the header.",
        recover_on_open)

    def open_database(block, args):
        keep = graph.declare(block, 0, graph.constant(0), "Close the database if opening or recovery fails.")
        database = graph.declare(block, 1, graph.native_call(6, 1, value(args, 0), graph.constant(1)),
                                 "Open the existing database for exclusive access.")
        body, cleanup = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(body, graph.native_call(6, 8, graph.local_value(database), graph.constant(2)), 1, 0)
        graph.edge(body, call(open_recover_fn, open_recover_args, graph.local_value(database),
                              *(value(args, index) for index in range(1, 6))), 1, 1)
        graph.edge(body, graph.assign(keep, graph.constant(1)), 1, 2)
        close, retain = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(close, graph.native_call(6, 2, graph.local_value(database)), 1, 0)
        graph.edge(cleanup, graph.branch(graph.binary("equal", graph.local_value(keep), graph.constant(0)),
                                         close, retain), 1, 0)
        scope = graph.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body, cleanup))
        graph.edge(block, scope, 1, 2)
        return graph.local_value(database), 3

    graph.function(13, ("text", "int64", "int64", "text", "text", "text"), "int64",
                   "Open, exclusively lock and recover an existing database.", open_database)

    prepare_growth_impl, prepare_growth_impl_args = graph.function(
        None, ("int64",) * 6, "int64", "Prepare a journal including the original database header.",
        lambda block, args: prepare_many(block, args, include_header=True))

    def prepare_growth(block, args):
        graph.edge(block, call(prepare_growth_impl, prepare_growth_impl_args,
                               *(value(args, index) for index in range(6))), 1, 0)
        graph.edge(block, call(header_preimage_fn, header_preimage_args, value(args, 1), value(args, 2),
                               value(args, 3)), 1, 1)
        return graph.constant(0), 2

    prepare_growth_fn, prepare_growth_args = graph.function(
        16, ("int64",) * 6, "int64",
        "Prepare and sync an ordered journal containing the original database header.", prepare_growth)

    def publish_growth(block, args):
        graph.edge(block, call(prepare_growth_fn, prepare_growth_args,
                               *(value(args, index) for index in range(6))), 1, 0)
        return graph.native_call(6, 22, value(args, 0), value(args, 1),
                                 *(value(args, index) for index in range(6, 10))), 1

    publish_growth_fn, publish_growth_args = graph.function(
        17, ("int64",) * 6 + ("text",) * 4, "int64",
        "Prepare and publish a journal including the original header.", publish_growth)

    def commit_growth(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check locks, dimensions and the new header.")
        for position, index in enumerate((0, 1), 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, position, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        for position, left, right in ((3, 0, 1), (4, 2, 5), (5, 2, 6), (6, 5, 6)):
            different = graph.binary("equal", graph.binary("equal", value(args, left), value(args, right)),
                                     graph.constant(0))
            require(block, position, different, state, "other_io_exception")
        pages = graph.declare(block, 7, call_page(13, value(args, 0), value(args, 2)),
                              "Validate the current database header and physical length.")
        identity = call_page(12, value(args, 2))
        require(block, 8, graph.binary("equal", identity, value(args, 3)), state, "binary_format_exception")
        enough = graph.binary("equal", graph.binary("less", value(args, 7), graph.local_value(pages)),
                              graph.constant(0))
        require(block, 9, enough, state, "bounds_exception")
        require(block, 10, at_most(lambda: value(args, 7), MAX_PAGES), state, "bounds_exception")
        length = graph.declare(block, 11, graph.native_call(6, 11, value(args, 5)), "Count page indexes.")
        aligned = graph.binary("remainder", graph.local_value(length), graph.constant(8))
        require(block, 12, graph.binary("equal", aligned, graph.constant(0)), state, "bounds_exception")
        count = graph.declare(block, 13, graph.binary("divide", graph.local_value(length), graph.constant(8)),
                              "Count existing pages to replace.")
        require(block, 14, positive(lambda: graph.local_value(count)), state, "bounds_exception")
        require(block, 15, at_most(lambda: graph.local_value(count), MAX_ENTRIES), state, "bounds_exception")
        within = graph.binary("equal", graph.binary("less", graph.local_value(pages), graph.local_value(count)),
                              graph.constant(0))
        require(block, 16, within, state, "bounds_exception")
        growth = graph.declare(block, 17, graph.binary("subtract", value(args, 7), graph.local_value(pages)),
                               "Count contiguous appended pages.")
        total = graph.binary("add", graph.local_value(count), graph.local_value(growth))
        expected = graph.binary("multiply", total, graph.constant(PAGE_SIZE))
        replacement_length = graph.native_call(6, 11, value(args, 6))
        require(block, 18, graph.binary("equal", replacement_length, expected), state, "bounds_exception")
        graph.edge(block, graph.native_call(6, 15, value(args, 6), graph.constant(0), value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 19)
        declared = call_page(11, value(args, 2))
        require(block, 20, graph.binary("equal", declared, value(args, 7)), state, "binary_format_exception")
        new_identity = call_page(12, value(args, 2))
        require(block, 21, graph.binary("equal", new_identity, value(args, 3)), state, "binary_format_exception")
        arguments = [value(args, index) for index in range(6)]
        arguments.extend(value(args, index) for index in range(8, 12))
        graph.edge(block, call(publish_growth_fn, publish_growth_args, *arguments), 1, 22)
        cursor = graph.declare(block, 23, graph.constant(0), "Write only the journaled original pages.")
        body = graph.node(K.BLOCK, "Write one replacement of an existing page.")
        index_offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(body, 0, call_page(14, value(args, 5), index_offset), "Read the journaled index.")
        source = graph.binary("multiply", graph.local_value(cursor), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 15, value(args, 6), source, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 1)
        destination = graph.binary("multiply", graph.local_value(index), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 19, value(args, 0), destination, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 2)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 3)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), body), 1, 24)
        graph.edge(block, graph.assign(cursor, graph.constant(0)), 1, 25)
        body = graph.node(K.BLOCK, "Append one complete new page.")
        source_index = graph.binary("add", graph.local_value(count), graph.local_value(cursor))
        source = graph.binary("multiply", source_index, graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 15, value(args, 6), source, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 0)
        destination_index = graph.binary("add", graph.local_value(pages), graph.local_value(cursor))
        destination = graph.binary("multiply", destination_index, graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 19, value(args, 0), destination, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 1)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 2)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(growth)), body), 1, 26)
        graph.edge(block, graph.native_call(6, 7, value(args, 0)), 1, 27)
        return graph.native_call(6, 24, value(args, 0), value(args, 1), value(args, 8),
                                 value(args, 9), value(args, 11)), 28

    graph.function(18, ("int64",) * 8 + ("text",) * 4, "int64",
                   "Commit header and page replacements with contiguous file growth.", commit_growth)

    def commit_shrink(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check locks, dimensions and the missing tail.")
        for position, index in enumerate((0, 1), 1):
            mode = graph.native_call(6, 21, value(args, index))
            require(block, position, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        for position, left, right in ((3, 0, 1), (4, 2, 5), (5, 2, 6), (6, 5, 6)):
            different = graph.binary("equal", graph.binary("equal", value(args, left), value(args, right)),
                                     graph.constant(0))
            require(block, position, different, state, "other_io_exception")
        pages = graph.declare(block, 7, call_page(13, value(args, 0), value(args, 2)),
                              "Validate the current database header and physical length.")
        identity = call_page(12, value(args, 2))
        require(block, 8, graph.binary("equal", identity, value(args, 3)), state, "binary_format_exception")
        require(block, 9, positive(lambda: value(args, 7)), state, "bounds_exception")
        require(block, 10, graph.binary("less", value(args, 7), graph.local_value(pages)),
                state, "bounds_exception")
        length = graph.declare(block, 11, graph.native_call(6, 11, value(args, 5)), "Count page indexes.")
        aligned = graph.binary("remainder", graph.local_value(length), graph.constant(8))
        require(block, 12, graph.binary("equal", aligned, graph.constant(0)), state, "bounds_exception")
        count = graph.declare(block, 13, graph.binary("divide", graph.local_value(length), graph.constant(8)),
                              "Count all original preimages.")
        require(block, 14, positive(lambda: graph.local_value(count)), state, "bounds_exception")
        require(block, 15, at_most(lambda: graph.local_value(count), MAX_ENTRIES), state, "bounds_exception")
        within = graph.binary("equal", graph.binary("less", graph.local_value(pages), graph.local_value(count)),
                              graph.constant(0))
        require(block, 16, within, state, "bounds_exception")
        removed = graph.declare(block, 17, graph.binary("subtract", graph.local_value(pages), value(args, 7)),
                                "Count original pages that will be truncated.")
        require(block, 18, graph.binary("less", graph.local_value(removed), graph.local_value(count)),
                state, "bounds_exception")
        kept = graph.declare(block, 19, graph.binary("subtract", graph.local_value(count), graph.local_value(removed)),
                             "Count retained pages to replace, including page zero.")
        first = call_page(14, value(args, 5), graph.constant(0))
        require(block, 20, graph.binary("equal", first, graph.constant(0)), state, "bounds_exception")
        cursor = graph.declare(block, 21, graph.constant(0), "Check every index before publication.")
        previous = graph.declare(block, 22, graph.constant(-1), "Require strictly increasing indexes.")
        check = graph.node(K.BLOCK, "Validate one original-page index.")
        offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(check, 0, call_page(14, value(args, 5), offset), "Read an original-page index.")
        require(check, 1, graph.binary("less", graph.local_value(previous), graph.local_value(index)),
                state, "bounds_exception")
        require(check, 2, graph.binary("less", graph.local_value(index), graph.local_value(pages)),
                state, "bounds_exception")
        tail, retained = graph.node(K.BLOCK), graph.node(K.BLOCK)
        relative = graph.binary("subtract", graph.local_value(cursor), graph.local_value(kept))
        expected = graph.binary("add", value(args, 7), relative)
        require(tail, 0, graph.binary("equal", graph.local_value(index), expected), state, "bounds_exception")
        tail_position = graph.binary("equal", graph.binary("less", graph.local_value(cursor),
                                                           graph.local_value(kept)), graph.constant(0))
        graph.edge(check, graph.branch(tail_position, tail, retained), 1, 3)
        graph.edge(check, graph.assign(previous, graph.local_value(index)), 1, 4)
        graph.edge(check, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                            graph.constant(1))), 1, 5)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(count)), check), 1, 23)
        expected_length = graph.binary("multiply", graph.local_value(kept), graph.constant(PAGE_SIZE))
        replacement_length = graph.native_call(6, 11, value(args, 6))
        require(block, 24, graph.binary("equal", replacement_length, expected_length), state, "bounds_exception")
        graph.edge(block, graph.native_call(6, 15, value(args, 6), graph.constant(0), value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 25)
        declared = call_page(11, value(args, 2))
        require(block, 26, graph.binary("equal", declared, value(args, 7)), state, "binary_format_exception")
        new_identity = call_page(12, value(args, 2))
        require(block, 27, graph.binary("equal", new_identity, value(args, 3)), state, "binary_format_exception")
        arguments = [value(args, index) for index in range(6)]
        arguments.extend(value(args, index) for index in range(8, 12))
        graph.edge(block, call(publish_growth_fn, publish_growth_args, *arguments), 1, 28)
        graph.edge(block, graph.assign(cursor, graph.constant(0)), 1, 29)
        body = graph.node(K.BLOCK, "Replace one retained page after publication.")
        offset = graph.binary("multiply", graph.local_value(cursor), graph.constant(8))
        index = graph.declare(body, 0, call_page(14, value(args, 5), offset), "Read the journaled index.")
        source = graph.binary("multiply", graph.local_value(cursor), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 15, value(args, 6), source, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 1)
        destination = graph.binary("multiply", graph.local_value(index), graph.constant(PAGE_SIZE))
        graph.edge(body, graph.native_call(6, 19, value(args, 0), destination, value(args, 2),
                                           graph.constant(0), graph.constant(PAGE_SIZE)), 1, 2)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 3)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(kept)), body), 1, 30)
        new_size = graph.binary("multiply", value(args, 7), graph.constant(PAGE_SIZE))
        graph.edge(block, graph.native_call(6, 6, value(args, 0), new_size), 1, 31)
        graph.edge(block, graph.native_call(6, 7, value(args, 0)), 1, 32)
        return graph.native_call(6, 24, value(args, 0), value(args, 1), value(args, 8),
                                 value(args, 9), value(args, 11)), 33

    graph.function(19, ("int64",) * 8 + ("text",) * 4, "int64",
                   "Commit header and retained-page replacements while journaling and truncating the tail.",
                   commit_shrink)
    document = graph.document()
    document["metadata"][0]["library_id"] = 10
    return document


if __name__ == "__main__":
    print_document(build())
