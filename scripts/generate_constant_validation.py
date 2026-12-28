"""Generate read-only node-reference checks for typed constant stores."""

from gubid.spec import NodeKind as K
from scripts.builder import Builder
from scripts.generate_page_io import print_document


def build():
    g = Builder()
    g.scoped_cleanup()
    for operation in (10, 17):
        g.import_buffer(operation, 1)
    for library, operations in (
        (18, ((9, 1),)), (27, ((3, 1),)), (29, ((2, 9), (6, 8), (9, 7))),
        (33, ((7, 8), (9, 7))), (34, ((7, 8), (9, 7))), (55, ((7, 8), (9, 7))),
    ):
        for operation, count in operations:
            g.import_source(library, operation, count)

    isolated = g.distinct_handles(14)

    # Arguments: the seven node-store handles, the constant's node ID, the expected kind.
    def check_node(steps, args):
        length = steps.declare(g.source_call(29, 6, g.a(args, 0), g.a(args, 7), *g.values(args, *range(1, 7))),
                               "Measure the corresponding node.")
        steps.require(g.less(g.c(0), g.v(length)), "binary_format_exception")
        record = steps.declare(g.native_call(6, 10, g.v(length)), "Allocate the node record.")
        body, cleanup = g.new_block(), g.new_block()
        body.edge(g.source_call(29, 2, g.a(args, 0), g.a(args, 7), *g.values(args, *range(1, 5)),
                                g.v(record), *g.values(args, 5, 6)))
        body.require(g.eq(g.source_call(27, 3, g.v(record)), g.a(args, 8)), "binary_format_exception")
        cleanup.edge(g.native_call(6, 17, g.v(record)))
        steps.cleanup(body, cleanup)
        return g.c(0)

    check = g.helper(9, "Require a constant's node to exist with the matching kind.", check_node)

    def validate(steps, args, library, kind):
        node_cache = steps.declare(g.source_call(18, 9, g.a(args, 0)), "Validate the node write set.")
        constant_cache = steps.declare(g.source_call(18, 9, g.a(args, 7)),
                                       "Validate the constant write set.")
        steps.edge(g.call(*isolated, (g.a(args, 0), g.v(node_cache), g.a(args, 7), g.v(constant_cache),
                                      *g.values(args, 1, 2, 3, 4, 6, 8, 9, 10, 11, 13))))
        steps.edge(g.source_call(29, 9, *g.values(args, *range(7))))
        count = steps.declare(g.source_call(library, 9, *g.values(args, *range(7, 14))),
                              "Validate all constant records.")
        key = steps.declare(g.source_call(library, 7, g.a(args, 7), g.c(0), *g.values(args, *range(8, 14))),
                            "Find the first constant.")
        scan = steps.loop(g.less(g.c(0), g.v(key)))
        scan.edge(g.call(*check, (*g.values(args, *range(7)), g.v(key), g.c(int(kind)))))
        scan.edge(g.assign(key, g.source_call(library, 7, g.a(args, 7), g.v(key),
                                              *g.values(args, *range(8, 14)))))
        return g.v(count)

    for operation, library, kind in ((1, 33, K.INTEGER_CONSTANT), (2, 34, K.TEXT_CONSTANT),
                                     (3, 55, K.BYTES_CONSTANT)):
        g.export(operation, 14, "Validate constant records and matching node kinds.",
                 lambda steps, args, library=library, kind=kind: validate(steps, args, library, kind))
    document = g.document()
    document["metadata"][0]["library_id"] = 35
    return document


if __name__ == "__main__":
    print_document(build())
