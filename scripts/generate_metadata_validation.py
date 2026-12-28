"""Generate read-only entry-reference checks for restricted metadata stores."""

from scripts.builder import Builder
from scripts.generate_metadata_records import SIZE
from scripts.generate_page_io import print_document


def build():
    g = Builder()
    g.scoped_cleanup()
    for operation in (10, 17):
        g.import_buffer(operation, 1)
    for library, operations in ((18, ((9, 1),)), (29, ((3, 8), (9, 7))),
                                (36, ((3, 1), (6, 1))), (37, ((2, 9), (9, 7)))):
        for operation, count in operations:
            g.import_source(library, operation, count)

    isolated = g.distinct_handles(14)

    # Arguments: both seven-handle stores, then nonzero when an entry function is mandatory.
    def validate(steps, args):
        node_cache = steps.declare(g.source_call(18, 9, g.a(args, 0)), "Validate the node write set.")
        metadata_cache = steps.declare(g.source_call(18, 9, g.a(args, 7)),
                                       "Validate the metadata write set.")
        steps.edge(g.call(*isolated, (g.a(args, 0), g.v(node_cache), g.a(args, 7), g.v(metadata_cache),
                                      *g.values(args, 1, 2, 3, 4, 6, 8, 9, 10, 11, 13))))
        steps.edge(g.source_call(29, 9, *g.values(args, *range(7))))
        count = steps.declare(g.source_call(37, 9, *g.values(args, *range(7, 14))),
                              "Validate metadata records.")
        steps.require(g.eq(g.v(count), g.c(1)), "binary_format_exception")
        record = steps.declare(g.native_call(6, 10, g.c(SIZE)), "Allocate the metadata record.")
        body, cleanup = g.new_block(), g.new_block()
        body.edge(g.source_call(37, 2, g.a(args, 7), g.c(1), *g.values(args, *range(8, 12)),
                                g.v(record), *g.values(args, 12, 13)))
        has_entry = body.declare(g.source_call(36, 3, g.v(record)), "Check entry-function presence.")
        body.require(g.eq(g.less(g.v(has_entry), g.a(args, 14)), g.c(0)), "binary_format_exception")
        present, _ = body.when(g.eq(g.v(has_entry), g.c(1)))
        entry = present.declare(g.source_call(36, 6, g.v(record)), "Read the entry-function ID.")
        present.require(g.less(g.c(0), g.v(entry)), "binary_format_exception")
        present.require(g.eq(g.source_call(29, 3, g.a(args, 0), g.v(entry), *g.values(args, *range(1, 7))),
                             g.c(1)), "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, g.v(record)))
        steps.cleanup(body, cleanup)
        return g.c(0)

    shared = g.helper(15, "Validate metadata, requiring an entry function when asked.", validate)

    for operation, executable in ((1, 0), (2, 1)):
        g.export(operation, 14, "Validate metadata and its optional entry reference.",
                 lambda steps, args, executable=executable: g.call(
                     *shared, (*g.values(args, *range(14)), g.c(executable))))
    document = g.document()
    document["metadata"][0]["library_id"] = 38
    return document


if __name__ == "__main__":
    print_document(build())
