"""Generate graph-phase coordination with checked creation targets."""

from gubid.spec import NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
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
    document = g.document()
    document["metadata"][0]["library_id"] = 79
    return document


if __name__ == "__main__":
    print_document(build(), compact_rows=True)
