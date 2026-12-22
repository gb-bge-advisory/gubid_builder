"""Generate an experimental GUBID-authored read-only fixed-page cache."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, MAX_PAGES, PAGE_SIZE, print_document


HEADER = 64
STRIDE = PAGE_SIZE + 8
MAX_SLOTS = (2**63 - 1 - HEADER) // STRIDE
MAGIC = b"GUBIDC02"


def build():
    graph = Graph()
    graph.node(K.EXCEPTION_TYPE, node_id=BUILTINS["other_io_exception"])
    graph.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
    for name in ("scoped_body_argument", "scoped_finally_argument"):
        graph.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
    for external, count in ((10, 1), (15, 5), (17, 1), (21, 1)):
        function = graph.node(K.EXTERNAL_FUNCTION, f"Call positioned-buffer operation {external}.")
        prototype, definitions = graph.prototype(("int64",) * count, "int64")
        graph.edge(function, prototype, 1, 0)
        graph.imports.append({"local_node_id": function, "library_id": 6,
                              "external_id": external, "source": 1, "bundle_version": 7})
        graph.native[(6, external)] = function, definitions
    page = {}
    for external, count in ((5, 3), (12, 1), (13, 2), (14, 2), (15, 3)):
        function = graph.node(K.EXTERNAL_FUNCTION, f"Call page-library operation {external}.")
        prototype, definitions = graph.prototype(("int64",) * count, "int64")
        graph.edge(function, prototype, 1, 0)
        graph.imports.append({"local_node_id": function, "library_id": 9,
                              "external_id": external, "source": 0, "bundle_version": None})
        page[external] = function, definitions

    def value(arguments, position):
        return graph.argument_value(arguments[position])

    def call(function, definitions, *values):
        return graph.call(function, definitions, values)

    def call_page(external, *values):
        function, definitions = page[external]
        return call(function, definitions, *values)

    def require(block, position, condition, state, exception):
        valid, invalid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(state, graph.fail(exception)), 1, 0)
        graph.edge(block, graph.branch(condition, valid, invalid), 1, position)

    def positive(get):
        return graph.binary("less", graph.constant(0), get())

    def at_most(get, limit):
        return graph.binary("less", get(), graph.constant(limit + 1))

    def different(left, right):
        return graph.binary("equal", graph.binary("equal", left, right), graph.constant(0))

    def field(buffer, offset):
        return call_page(14, buffer, graph.constant(offset))

    def store(buffer, offset, item):
        return call_page(15, buffer, graph.constant(offset), item)

    def slot_offset(index):
        return graph.binary("add", graph.constant(HEADER),
                            graph.binary("multiply", index, graph.constant(STRIDE)))

    def validate_cache(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check the cache representation.")
        for index, byte in enumerate(MAGIC):
            actual = graph.native_call(6, 12, value(args, 0), graph.constant(index))
            require(block, index + 1, graph.binary("equal", actual, graph.constant(byte)),
                    state, "binary_format_exception")
        file_id = graph.declare(block, 9, field(value(args, 0), 8), "Read the bound file handle.")
        identity = graph.declare(block, 10, field(value(args, 0), 16), "Read the expected database identity.")
        capacity = graph.declare(block, 11, field(value(args, 0), 24), "Read the cache capacity.")
        pages = graph.declare(block, 12, field(value(args, 0), 32), "Read the validated database page count.")
        cursor = graph.declare(block, 13, field(value(args, 0), 40), "Read the next replacement slot.")
        active = graph.declare(block, 14, field(value(args, 0), 48), "Read the cache validation state.")
        generation = graph.declare(block, 15, field(value(args, 0), 56), "Read the cache generation.")
        position = 16
        for variable in (file_id, identity, capacity, pages, generation):
            require(block, position, positive(lambda variable=variable: graph.local_value(variable)),
                    state, "binary_format_exception")
            position += 1
        for variable, maximum in ((capacity, MAX_SLOTS), (pages, MAX_PAGES), (active, 1)):
            require(block, position, at_most(lambda variable=variable: graph.local_value(variable), maximum),
                    state, "binary_format_exception")
            position += 1
        require(block, position, graph.binary("less", graph.local_value(cursor), graph.local_value(capacity)),
                state, "binary_format_exception")
        position += 1
        expected = graph.binary("add", graph.constant(HEADER),
                                graph.binary("multiply", graph.local_value(capacity), graph.constant(STRIDE)))
        length = graph.native_call(6, 11, value(args, 0))
        require(block, position, graph.binary("equal", length, expected), state, "binary_format_exception")
        return graph.local_value(capacity), position + 1

    validate_fn, validate_args = graph.function(
        None, ("int64",), "int64", "Validate the bounded cache representation.", validate_cache)

    def create(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Check capacity, lock and database header.")
        require(block, 1, positive(lambda: value(args, 1)), state, "numeric_range_exception")
        require(block, 2, at_most(lambda: value(args, 1), MAX_SLOTS), state, "numeric_range_exception")
        require(block, 3, positive(lambda: value(args, 2)), state, "numeric_range_exception")
        mode = graph.native_call(6, 21, value(args, 0))
        require(block, 4, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        pages = graph.declare(block, 5, call_page(13, value(args, 0), value(args, 3)),
                              "Check the database header and physical page count.")
        identity = call_page(12, value(args, 3))
        require(block, 6, graph.binary("equal", identity, value(args, 2)), state, "binary_format_exception")
        size = graph.binary("add", graph.constant(HEADER),
                            graph.binary("multiply", value(args, 1), graph.constant(STRIDE)))
        cache = graph.declare(block, 7, graph.native_call(6, 10, size), "Allocate private cache storage.")
        keep = graph.declare(block, 8, graph.constant(0), "Free cache storage if initialization fails.")
        body, cleanup = graph.node(K.BLOCK), graph.node(K.BLOCK)
        for index, byte in enumerate(MAGIC):
            graph.edge(body, graph.native_call(6, 13, graph.local_value(cache), graph.constant(index),
                                               graph.constant(byte)), 1, index)
        fields = ((8, value(args, 0)), (16, value(args, 2)), (24, value(args, 1)),
                  (32, graph.local_value(pages)), (40, graph.constant(0)), (48, graph.constant(1)),
                  (56, graph.constant(1)))
        for position, (offset, item) in enumerate(fields, len(MAGIC)):
            graph.edge(body, store(graph.local_value(cache), offset, item), 1, position)
        graph.edge(body, graph.assign(keep, graph.constant(1)), 1, len(MAGIC) + len(fields))
        release, retain = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(release, graph.native_call(6, 17, graph.local_value(cache)), 1, 0)
        graph.edge(cleanup, graph.branch(graph.binary("equal", graph.local_value(keep), graph.constant(0)),
                                         release, retain), 1, 0)
        scope = graph.call(BUILTINS["scoped_cleanup"],
                           (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                           (body, cleanup))
        graph.edge(block, scope, 1, 9)
        return graph.local_value(cache), 10

    graph.function(1, ("int64",) * 4, "int64",
                   "Create a bounded read-only cache for an exclusively locked database.", create)

    def release(block, args):
        graph.edge(block, call(validate_fn, validate_args, value(args, 0)), 1, 0)
        return graph.native_call(6, 17, value(args, 0)), 1

    graph.function(2, ("int64",), "int64", "Release cache storage without closing the database.", release)

    def read(block, args):
        capacity = graph.declare(block, 0, call(validate_fn, validate_args, value(args, 0)),
                                 "Validate the cache before looking up a page.")
        state = graph.declare(block, 1, graph.constant(0), "Check state, lock, page and destination.")
        active = field(value(args, 0), 48)
        require(block, 2, graph.binary("equal", active, graph.constant(1)), state, "other_io_exception")
        file_id = graph.declare(block, 3, field(value(args, 0), 8), "Use the bound file handle.")
        mode = graph.native_call(6, 21, graph.local_value(file_id))
        require(block, 4, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        require(block, 5, different(value(args, 0), value(args, 2)), state, "other_io_exception")
        length = graph.native_call(6, 11, value(args, 2))
        require(block, 6, graph.binary("equal", length, graph.constant(PAGE_SIZE)), state, "bounds_exception")
        nonnegative = graph.binary("equal", graph.binary("less", value(args, 1), graph.constant(0)),
                                   graph.constant(0))
        require(block, 7, nonnegative, state, "bounds_exception")
        require(block, 8, graph.binary("less", value(args, 1), field(value(args, 0), 32)),
                state, "bounds_exception")
        cursor = graph.declare(block, 9, graph.constant(0), "Scan the bounded cache slots.")
        found = graph.declare(block, 10, graph.constant(-1), "Record a matching slot if present.")
        body = graph.node(K.BLOCK, "Find a cached page.")
        offset = slot_offset(graph.local_value(cursor))
        marker = call_page(14, value(args, 0), offset)
        hit, absent = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(hit, graph.assign(found, graph.local_value(cursor)), 1, 0)
        match = graph.binary("equal", marker, graph.binary("add", value(args, 1), graph.constant(1)))
        graph.edge(body, graph.branch(match, hit, absent), 1, 0)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 1)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(capacity)), body), 1, 11)
        result = graph.declare(block, 12, graph.constant(0), "Report whether this was a cache hit.")
        miss, hit = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(miss, call_page(5, graph.local_value(file_id), value(args, 1), value(args, 2)), 1, 0)
        victim = graph.declare(miss, 1, field(value(args, 0), 40), "Select the next round-robin victim.")
        marker_offset = slot_offset(graph.local_value(victim))
        graph.edge(miss, call_page(15, value(args, 0), marker_offset, graph.constant(0)), 1, 2)
        data_offset = graph.binary("add", slot_offset(graph.local_value(victim)), graph.constant(8))
        graph.edge(miss, graph.native_call(6, 15, value(args, 2), graph.constant(0), value(args, 0),
                                           data_offset, graph.constant(PAGE_SIZE)), 1, 3)
        marker_offset = slot_offset(graph.local_value(victim))
        marker = graph.binary("add", value(args, 1), graph.constant(1))
        graph.edge(miss, call_page(15, value(args, 0), marker_offset, marker), 1, 4)
        following = graph.binary("remainder", graph.binary("add", graph.local_value(victim), graph.constant(1)),
                                 graph.local_value(capacity))
        graph.edge(miss, store(value(args, 0), 40, following), 1, 5)
        data_offset = graph.binary("add", slot_offset(graph.local_value(found)), graph.constant(8))
        graph.edge(hit, graph.native_call(6, 15, value(args, 0), data_offset, value(args, 2),
                                          graph.constant(0), graph.constant(PAGE_SIZE)), 1, 0)
        graph.edge(hit, graph.assign(result, graph.constant(1)), 1, 1)
        graph.edge(block, graph.branch(graph.binary("less", graph.local_value(found), graph.constant(0)),
                                       miss, hit), 1, 13)
        return graph.local_value(result), 14

    graph.function(3, ("int64",) * 3, "int64", "Read a page, returning one for a hit and zero for a miss.", read)

    def refresh(block, args):
        capacity = graph.declare(block, 0, call(validate_fn, validate_args, value(args, 0)),
                                 "Validate the cache before invalidating it.")
        state = graph.declare(block, 1, graph.constant(0), "Make refresh fail closed.")
        graph.edge(block, store(value(args, 0), 48, graph.constant(0)), 1, 2)
        generation = graph.declare(block, 3, field(value(args, 0), 56), "Advance the cache generation.")
        require(block, 4, graph.binary("less", graph.local_value(generation), graph.constant(2**63 - 1)),
                state, "numeric_range_exception")
        graph.edge(block, store(value(args, 0), 56,
                                graph.binary("add", graph.local_value(generation), graph.constant(1))), 1, 5)
        require(block, 6, different(value(args, 0), value(args, 1)), state, "other_io_exception")
        file_id = graph.declare(block, 7, field(value(args, 0), 8), "Use the bound database handle.")
        mode = graph.native_call(6, 21, graph.local_value(file_id))
        require(block, 8, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        pages = graph.declare(block, 9, call_page(13, graph.local_value(file_id), value(args, 1)),
                              "Validate the current header and file length.")
        identity = call_page(12, value(args, 1))
        require(block, 10, graph.binary("equal", identity, field(value(args, 0), 16)),
                state, "binary_format_exception")
        cursor = graph.declare(block, 11, graph.constant(0), "Clear every cached page marker.")
        body = graph.node(K.BLOCK, "Invalidate one cached page.")
        graph.edge(body, call_page(15, value(args, 0), slot_offset(graph.local_value(cursor)),
                                   graph.constant(0)), 1, 0)
        graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                           graph.constant(1))), 1, 1)
        graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                  graph.local_value(capacity)), body), 1, 12)
        graph.edge(block, store(value(args, 0), 32, graph.local_value(pages)), 1, 13)
        graph.edge(block, store(value(args, 0), 40, graph.constant(0)), 1, 14)
        return store(value(args, 0), 48, graph.constant(1)), 15

    graph.function(4, ("int64", "int64"), "int64",
                   "Invalidate cached pages and revalidate the bound database.", refresh)
    graph.function(5, ("int64",), "int64", "Return the cache capacity.",
                   lambda block, args: (call(validate_fn, validate_args, value(args, 0)), 0))

    def page_count(block, args):
        state = graph.declare(block, 0, call(validate_fn, validate_args, value(args, 0)), "Validate the cache.")
        require(block, 1, graph.binary("equal", field(value(args, 0), 48), graph.constant(1)),
                state, "other_io_exception")
        mode = graph.native_call(6, 21, field(value(args, 0), 8))
        require(block, 2, graph.binary("equal", mode, graph.constant(2)), state, "other_io_exception")
        return field(value(args, 0), 32), 3

    count_fn, count_args = graph.function(6, ("int64",), "int64",
                                           "Return the last validated database page count.", page_count)

    def invalidate(block, args):
        graph.edge(block, call(validate_fn, validate_args, value(args, 0)), 1, 0)
        graph.edge(block, store(value(args, 0), 48, graph.constant(0)), 1, 1)
        state = graph.declare(block, 2, field(value(args, 0), 56), "Advance the cache generation.")
        require(block, 3, graph.binary("less", graph.local_value(state), graph.constant(2**63 - 1)),
                state, "numeric_range_exception")
        return store(value(args, 0), 56,
                     graph.binary("add", graph.local_value(state), graph.constant(1))), 4

    graph.function(7, ("int64",), "int64",
                   "Disable cached reads before the database lock or contents can change.", invalidate)

    def database_handle(block, args):
        graph.edge(block, call(count_fn, count_args, value(args, 0)), 1, 0)
        return field(value(args, 0), 8), 1

    graph.function(8, ("int64",), "int64",
                   "Return the bound database handle while the cache and lock are active.", database_handle)

    def database_identity(block, args):
        graph.edge(block, call(count_fn, count_args, value(args, 0)), 1, 0)
        return field(value(args, 0), 16), 1

    graph.function(9, ("int64",), "int64",
                   "Return the validated database identity while the cache and lock are active.", database_identity)

    def cache_generation(block, args):
        graph.edge(block, call(count_fn, count_args, value(args, 0)), 1, 0)
        return field(value(args, 0), 56), 1

    graph.function(10, ("int64",), "int64",
                   "Return the active cache generation while its lock is held.", cache_generation)
    document = graph.document()
    document["metadata"][0]["library_id"] = 11
    return document


if __name__ == "__main__":
    print_document(build())
