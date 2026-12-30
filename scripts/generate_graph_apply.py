"""The `gubid graph-apply` command, written in GUBID.

    gubid graph-apply DIRECTORY BATCH.json|- [--preview] [--brief] [--max-operations N]

The batch is checked, expanded, applied to a write session in two passes (nodes,
then edges and edits), validated and committed. It follows `gubid.helper`, so
both produce the same node and edge IDs. The parts are in `graph_apply_common.py`,
`graph_apply_expand.py`, `graph_apply_edges.py` and here.
"""

from gubid.helper import _BUILDER_VERSIONS, _NODE_KIND_VERSIONS
from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, sub, t
from scripts.graph_apply_common import (ARRAY, CEDGES, CREATED, CURRENT_VERSION, DOC, EXPLICIT, FALSE, G,
                                        IDSET, INDEX, MAP_VALUE, NEXT_ID, NODE_, NULL, NUMBER, OBJECT, OPS,
                                        ORDER, ORIGIN, ORIGINALS, PENDING, RECORD, SESSION, SHIFT_COUNT,
                                        SHIFT_SOURCE, START, STATE, STRING, TABLES, TRUE, VECTORS, both, bytes_,
                                        ctx, doc, either, fail, get, item, join, kind_of, ne, new_int,
                                        new_string, not_, number, push, put_ctx, put_member, record, require,
                                        session, size, tables_document, text_of_node, common_functions)
from scripts.graph_apply_edges import second_pass_functions
from scripts.graph_apply_expand import check, expansion_functions, table

SLOT_COUNT = 24


def k(kind):
    return i(int(kind))


def builtin(name):
    return i(BUILTINS[name])


def member_of(b, op, name, variable=None):
    return b.local(variable or f"{name}_member", get(op, name), f"Member {name}.")


def each(b, listing, variable="entry"):
    """Return a loop over the elements of an array node, and the element variable."""
    child = b.local(variable, call("json_first", doc(), listing), "Element.")
    loop = b.loop(child)
    return loop, child


def step(loop, child):
    loop.assign(child, call("json_next", doc(), child))


def claim(b, op, name="as"):
    b.do("ga_claim", arg("g"), get(op, name))


def claim_optional(b, op, *names):
    for name in names:
        b.do("ga_claim_member", arg("g"), op, t(name))


def bind(b, op, name, node_id):
    b.do("ga_bind_member", arg("g"), op, t(name), node_id)


def intention(b, op, name="intention", variable="intention_text"):
    return b.local(variable, call("ga_intention", arg("g"), op, t(name)), "Intention.", BYTES)


def new_node(b, kind, text, variable):
    return b.local(variable, call("ga_node", arg("g"), k(kind), text), "Node ID.")


def plain_node(b, kind):
    b.do("ga_node", arg("g"), k(kind), bytes_(""))


def pass1_function(p, name, intention_text):
    return p.function(name, intention_text, (G, NODE_))


def builtin_nodes(p):
    op = arg("node")
    b = pass1_function(p, "ga1_ensure_builtins", "Create the requested built-in nodes and what they need.")
    requested = member_of(b, op, "ids", "requested")
    require(b, requested, "Built-in IDs must be a list")
    require(b, equal(kind_of(requested), i(ARRAY)), "Built-in IDs must be a list")
    needed = b.local("needed", call("vector", i(0)), "IDs to create, sorted.")
    typed = b.local("typed", call("vector", i(0)), "Types of the typed arguments, sorted.")
    loop, child = each(b, requested)
    value = loop.local("value", i(-1), "Requested ID.")
    number_, _ = loop.when(equal(kind_of(child), i(NUMBER)))
    integer, _ = number_.when(call("json_is_int", doc(), child))
    integer.assign(value, call("json_int", doc(), child))
    fact = loop.local("fact", i(0), "Facts of the ID.")
    positive, _ = loop.when(less(i(-1), value))
    positive.assign(fact, call("ga_fact", arg("g"), value))
    require(loop, fact, "Unknown built-in ID")
    needs = loop.local("needs", call("json_find", ctx(TABLES), fact, bytes_("n")), "Needed IDs.")
    require(loop, equal(call("json_kind", ctx(TABLES), needs), i(ARRAY)),
            "Built-in ", number(value), " has no supported argument shape")
    loop.do("add_sorted", needed, value)
    other = loop.local("other", call("json_first", ctx(TABLES), needs), "Needed ID.")
    inner = loop.loop(other)
    inner.do("add_sorted", needed, call("json_int", ctx(TABLES), other))
    inner.assign(other, call("json_next", ctx(TABLES), other))
    step(loop, child)
    at = b.local("at", i(0), "Index.")
    loop = b.loop(less(at, call("size", needed)))
    type_id = loop.local("type_id", call(
        "ga_fact_word", arg("g"), call("ga_fact", arg("g"), call("item", needed, at)), t("t")), "Argument type.")
    some, _ = loop.when(type_id)
    some.do("add_sorted", typed, type_id)
    loop.assign(at, add(at, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", typed)))
    loop.do("add_sorted", needed, call("item", typed, at))
    loop.assign(at, add(at, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", needed)))
    value = loop.local("node_id", call("item", needed, at), "Built-in ID.")
    fact = loop.local("facts", call("ga_fact", arg("g"), value), "Facts.")
    kind = loop.local("expected", call("ga_fact_word", arg("g"), fact, t("k")), "Kind.")
    with_type = loop.local("with_type", call("ga_fact_word", arg("g"), fact, t("t")),
                           "Argument type, or 0.")
    actual = loop.local("actual", call("ga_kind", arg("g"), value), "Existing kind.")
    exists, absent = loop.when(less(i(-1), actual))
    active = exists.local("active", call("byte", record(), i(9)), "Activation.")
    message = "Existing built-in node "
    require(exists, both(equal(actual, kind), equal(active, i(1))),
            message, number(value), " has an incompatible shape or activation")
    good = exists.local("good", call("ga_builtin_shape", arg("g"), value, with_type), "Whether edges fit.")
    require(exists, good, message, number(value), " has an incompatible shape or activation")
    absent.do("ga_create", arg("g"), value, kind, bytes_(""), i(1))
    with_edge, _ = absent.when(with_type)
    with_edge.do("ga_add_edge", arg("g"), value, with_type, i(2), i(0))
    loop.assign(at, add(at, i(1)))
    b.do("release", needed)
    b.do("release", typed)
    b.give(i(0))

    b = p.function("ga_builtin_shape", "Say whether a built-in node has the expected edges.",
                   (G, ("id", INT, "Node ID."), ("typed", INT, "Type the edge refers to, or 0.")),
                   result_intention="1 when it fits.")
    sources = b.local("sources", call("word", ctx(STATE), i(8 * state_slot("SOURCES"))), "Sources.")
    targets = b.local("targets", call("word", ctx(STATE), i(8 * state_slot("TARGETS"))), "Targets.")
    kinds = b.local("kinds", call("word", ctx(STATE), i(8 * state_slot("KINDS"))), "Kinds.")
    first = b.local("first", call("lower_bound", sources, arg("id")), "First edge.")
    end = b.local("end", call("lower_bound", sources, add(arg("id"), i(1))), "After the last edge.")
    plain, typed_ = b.when(equal(arg("typed"), i(0)))
    plain.give(equal(end, first))
    wrong, _ = typed_.when(ne(sub(end, first), i(1)))
    wrong.give(i(0))
    b.give(both(equal(call("item", targets, first), arg("typed")),
                equal(call("item", kinds, first), i(2))))


def state_slot(name):
    from scripts import generate_compiler

    return getattr(generate_compiler, name)


def binding_nodes(p):
    op = arg("node")
    b = pass1_function(p, "ga1_standard_function", "Bind a standard library function to a new node.")
    check(b, op, ("op", "as", "library_id", "external_id"), ("intention",))
    claim(b, op)
    library = b.local("library", call("ga_int", arg("g"), get(op, "library_id"), t("Library ID"), i(1)),
                      "Library.")
    external = b.local("external", call("ga_int", arg("g"), get(op, "external_id"),
                                        t("External function ID"), i(1)), "Function.")
    key = b.local("key", join(number(library), ":", number(external)), "Table key.", BYTES)
    entry = b.local("entry", table("standard", key), "Facts of the function.")
    require(b, entry, "Unknown standard library function ", key)
    text = b.local("intention_text", call("json_text", ctx(TABLES), call(
        "json_find", ctx(TABLES), entry, bytes_("t"))), "Published intention.", BYTES)
    given, _ = b.when(get(op, "intention"))
    given.assign(text, call("ga_intention", arg("g"), op, t("intention")))
    node = b.local("made", call("ga_alloc", arg("g")), "Node ID.")
    b.do("ga_language_known", arg("g"))
    b.do("ga_create", arg("g"), node, k(NodeKind.EXTERNAL_FUNCTION), text, i(1))
    proto = b.local("proto", call("json_int", ctx(TABLES), call("json_find", ctx(TABLES), entry,
                                                                bytes_("proto"))), "1 with a prototype.")
    with_proto, _ = b.when(proto)
    with_proto.do("ga_prototype", arg("g"), node, entry)
    b.do("ga_write_import", arg("g"), node, library, external,
         call("json_int", ctx(TABLES), table("bundle")), i(1))
    bind(b, op, "as", node)
    b.give(i(0))

    b = p.function("ga_language_known", "Require a known language version before binding.", (G,))
    b.do("load", session(), record(), i(1), i(1))
    version = b.local("version", call("word", record(), i(24)), "Language version.")
    require(b, both(less(i(0), version), less(version, i(CURRENT_VERSION + 1))),
            "Unknown language version; review the database before binding")
    b.give(i(0))

    b = p.function("ga_set_language", "Set the language version of the program.", (G, ("value", INT, "Version.")))
    b.do("load", session(), record(), i(1), i(1))
    b.do("set_byte", record(), i(9), i(1))
    b.do("store_word", record(), i(24), arg("value"))
    b.do("put_record", session(), i(1), i(1), record(), i(40), i(0))
    b.give(i(0))

    b = p.function("ga_write_import", "Write the library import record of a node and raise the language.",
                   (G, ("id", INT, "Node ID."), ("library", INT, "Library ID."),
                    ("external", INT, "External function ID."), ("bundle", INT, "Bundle version."),
                    ("standard", INT, "1 for a standard binding.")))
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, i(40))
    b.do("fill", buffer, i(0), i(40), i(0))
    b.do("copy_bytes", buffer, i(0), bytes_("GUBIDL01"))
    std, _ = b.when(arg("standard"))
    std.do("store_word", buffer, i(8), i(257))
    std.do("store_word", buffer, i(32), arg("bundle"))
    b.do("store_word", buffer, i(16), arg("library"))
    b.do("store_word", buffer, i(24), arg("external"))
    b.do("put_record", session(), i(7), arg("id"), buffer, i(40), i(1))
    b.do("ga_set_language", arg("g"), i(CURRENT_VERSION))
    b.give(i(0))

    b = p.function("ga_table_int", "Return an integer member of a tables object.",
                   (G, ("object", INT, "Object."), ("name", TEXT, "Member name.")),
                   result_intention="The integer.")
    b.give(call("json_int", ctx(TABLES), call("json_find", ctx(TABLES), arg("object"),
                                              call("bytes_of", arg("name")))))

    b = p.function("ga_prototype", "Create the prototype of a bound standard function.",
                   (G, ("node", INT, "External function node."), ("entry", INT, "Facts of the function.")))
    result_type = b.local("result_type", call("ga_table_int", arg("g"), arg("entry"), t("r")), "Result type.")
    parameters = b.local("parameters", call("json_find", ctx(TABLES), arg("entry"), bytes_("p")),
                         "Parameter types.")
    count = b.local("count", call("json_size", ctx(TABLES), parameters), "Parameters.")
    b.do("ga_type_node", arg("g"), result_type)
    child = b.local("parameter", call("json_first", ctx(TABLES), parameters), "Parameter.")
    loop = b.loop(child)
    loop.do("ga_type_node", arg("g"), call("json_int", ctx(TABLES), child))
    loop.assign(child, call("json_next", ctx(TABLES), child))
    empty = bytes_("")
    prototype = b.local("prototype", call("ga_node", arg("g"), k(NodeKind.FUNCTION_PROTOTYPE), empty), "Node.")
    returns = b.local("returns", call("ga_node", arg("g"), k(NodeKind.RETURN_DEFINITIONS_LIST), empty), "Node.")
    result = b.local("result", call("ga_node", arg("g"), k(NodeKind.RETURN_DEFINITION), empty), "Node.")
    arguments = b.local("arguments", call("ga_node", arg("g"), k(NodeKind.ARGUMENT_DEFINITIONS_LIST), empty),
                        "Node.")
    definitions = b.local("definitions", call("vector", i(0)), "Argument definitions.")
    at = b.local("at", i(0), "Parameter.")
    loop = b.loop(less(at, count))
    loop.do("push", definitions, call("ga_node", arg("g"), k(NodeKind.ARGUMENT_DEFINITION), empty))
    loop.assign(at, add(at, i(1)))
    b.do("ga_add_edge", arg("g"), arg("node"), prototype, i(1), i(0))
    b.do("ga_add_edge", arg("g"), prototype, returns, i(1), i(0))
    b.do("ga_add_edge", arg("g"), prototype, arguments, i(1), i(1))
    b.do("ga_add_edge", arg("g"), returns, result, i(1), i(0))
    b.do("ga_add_edge", arg("g"), result, result_type, i(2), i(0))
    # Edge IDs follow the pairs argument, type; the report lists all argument edges first.
    lists = b.local("list_edges", call("vector", i(0)), "Edges from the argument list.")
    types = b.local("type_edges", call("vector", i(0)), "Edges to the types.")
    kept = b.local("kept", size(CEDGES), "Reported edges so far.")
    b.assign(child, call("json_first", ctx(TABLES), parameters))
    b.assign(at, i(0))
    loop = b.loop(child)
    definition = loop.local("definition", call("item", definitions, at), "Argument definition.")
    loop.do("push", lists, call("ga_add_edge", arg("g"), arguments, definition, i(1), at))
    loop.do("push", types, call("ga_add_edge", arg("g"), definition, call("json_int", ctx(TABLES), child),
                                i(2), i(0)))
    loop.assign(at, add(at, i(1)))
    loop.assign(child, call("json_next", ctx(TABLES), child))
    b.do("truncate", ctx(CEDGES), kept)
    for listing in (lists, types):
        b.assign(at, i(0))
        loop = b.loop(less(at, call("size", listing)))
        push(loop, CEDGES, call("item", listing, at))
        loop.assign(at, add(at, i(1)))
        b.do("release", listing)
    b.do("release", definitions)
    b.give(i(0))

    b = p.function("ga_type_node", "Create a built-in type node when it is missing.", (G, ("id", INT, "Type ID.")))
    kind = b.local("kind", call("ga_kind", arg("g"), arg("id")), "Existing kind.")
    absent, present = b.when(less(kind, i(0)))
    absent.do("ga_write_node", arg("g"), arg("id"), k(NodeKind.BUILTIN_TYPE), bytes_(""), i(1), i(1))
    require(present, equal(kind, k(NodeKind.BUILTIN_TYPE)),
            "Reserved type node ", number(arg("id")), " has the wrong kind")
    b.give(i(0))


def plain_nodes(p):
    op = arg("node")
    b = pass1_function(p, "ga1_node", "Create one authored node.")
    check(b, op, ("op", "kind"), ("id", "as", "intention", "activated", "value"))
    alias = b.local("alias", get(op, "as"), "Alias.")
    null, _ = b.when(both(alias, equal(kind_of(alias), i(NULL))))
    null.assign(alias, i(0))
    named, _ = b.when(alias)
    named.do("ga_claim", arg("g"), alias)
    requested = b.local("requested", get(op, "id"), "Requested ID.")
    value = b.local("value", i(0), "Node ID.")
    given, automatic = b.when(requested)
    require(given, call("json_is_int", doc(), requested), "Node ID must be an integer")
    given.assign(value, call("json_int", doc(), requested))
    require(automatic, alias, "An automatically allocated node requires an alias")
    automatic.assign(value, call("ga_alloc", arg("g")))
    kind_node = b.local("kind_node", get(op, "kind"), "Kind member.")
    require(b, call("json_is_int", doc(), kind_node), "Node kind must be an integer")
    kind = b.local("kind", call("json_int", doc(), kind_node), "Kind.")
    require(b, both(less(i(0), kind), less(kind, i(int(max(NodeKind)) + 1))),
            "Unknown node kind ", number(kind))
    reserved, _ = b.when(less(value, i(RESERVED_NODE_ID_MAX + 1)))
    fact = reserved.local("fact", call("ga_fact", arg("g"), value), "Facts.")
    require(reserved, fact, "Unknown reserved node ID ", number(value))
    require(reserved, equal(call("ga_fact_word", arg("g"), fact, t("k")), kind),
            "Node ", number(value), " uses a reserved ID incorrectly")
    message = "Invalid node intention or activation"
    text = b.local("intention_text", bytes_(""), "Intention.", BYTES)
    member = member_of(b, op, "intention")
    present, _ = b.when(member)
    require(present, equal(kind_of(member), i(STRING)), message)
    present.assign(text, text_of_node(member))
    active = b.local("active", i(1), "Activation.")
    member = member_of(b, op, "activated")
    present, _ = b.when(member)
    require(present, call("json_is_int", doc(), member), message)
    present.assign(active, call("json_int", doc(), member))
    require(present, either(equal(active, i(0)), equal(active, i(1))), message)
    b.do("ga_create", arg("g"), value, kind, text, active)
    member = member_of(b, op, "value")
    present, _ = b.when(member)
    present.do("ga_set_constant", arg("g"), value, member)
    named, _ = b.when(alias)
    named.do("ga_bind", arg("g"), alias, value)
    b.give(i(0))

    b = pass1_function(p, "ga1_exception_type", "Create an exception type.")
    require(b, get(op, "as"), "Invalid graph batch fields: missing 'as'")
    claim(b, op)
    text = intention(b, op)
    node = new_node(b, NodeKind.EXCEPTION_TYPE, text, "made")
    bind(b, op, "as", node)
    b.give(i(0))


def exception_statements(p):
    op = arg("node")
    for operation, kind, required, optional in (
            ("throw", NodeKind.THROW, ("op", "as", "exception", "result_type"), ("intention",)),
            ("require", NodeKind.REQUIRE, ("op", "as", "condition", "exception"),
             ("intention", "block", "position"))):
        b = pass1_function(p, f"ga1_{operation}", f"Create the node of a {operation}.")
        check(b, op, required, optional)
        if operation == "require":
            b.do("ga_paired", arg("g"), op, t("Require statements need both block and position"))
        claim(b, op)
        text = intention(b, op)
        node = new_node(b, kind, text, "made")
        bind(b, op, "as", node)
        b.give(i(0))

    b = p.function("ga_paired", "Require block and position together.",
                   (G, NODE_, ("message", TEXT, "Error message.")))
    block = b.local("block", get(op, "block"), "Block.")
    position = b.local("position", get(op, "position"), "Position.")
    lonely, _ = b.when(ne(equal(block, i(0)), equal(position, i(0))))
    fail(lonely, call("bytes_of", arg("message")))
    b.give(i(0))

    b = p.function("ga_clauses", "Check and claim the catch clauses of a try.",
                   (G, ("catches", INT, "Clauses."), ("value", TEXT, "Member naming the handler.")))
    message = "Try catches must be a nonempty list"
    require(b, equal(kind_of(arg("catches")), i(ARRAY)), message)
    require(b, call("json_size", doc(), arg("catches")), message)
    loop, child = each(b, arg("catches"), "clause")
    direct, placed = loop.when(call("equals", call("bytes_of", arg("value")), bytes_("value")))
    check(direct, child, ("type", "value"), ("as",))
    check(placed, child, ("type", "block"), ("as",))
    step(loop, child)
    b.give(i(0))

    b = p.function("ga_clause_names", "Claim the aliases of the catch clauses.", (G, ("catches", INT, "Clauses.")))
    loop, child = each(b, arg("catches"), "clause")
    loop.do("ga_claim_member", arg("g"), child, t("as"))
    step(loop, child)
    b.give(i(0))

    b = p.function("ga_clause_nodes", "Create a catch node for each clause and bind its alias.",
                   (G, ("catches", INT, "Clauses.")))
    loop, child = each(b, arg("catches"), "clause")
    node = loop.local("made", call("ga_node", arg("g"), k(NodeKind.CATCH), bytes_("")), "Node.")
    loop.do("ga_bind_member", arg("g"), child, t("as"), node)
    step(loop, child)
    b.give(i(0))

    b = pass1_function(p, "ga1_try", "Create the nodes of a try.")
    check(b, op, ("op", "as", "body", "catches", "finally"), ("intention", "catch_list_as"))
    claim(b, op)
    text = intention(b, op)
    catches = member_of(b, op, "catches", "catches")
    node = new_node(b, NodeKind.TRY_CATCH_FINALLY, text, "made")
    b.do("ga_clauses", arg("g"), catches, t("value"))
    claim_optional(b, op, "catch_list_as")
    b.do("ga_clause_names", arg("g"), catches)
    catch_list = b.local("catch_list", call("ga_node", arg("g"), k(NodeKind.CATCH_LIST), bytes_("")), "Node.")
    bind(b, op, "catch_list_as", catch_list)
    b.do("ga_clause_nodes", arg("g"), catches)
    bind(b, op, "as", node)
    b.give(i(0))

    b = pass1_function(p, "ga1_try_statement", "Create the nodes of a try statement.")
    check(b, op, ("op", "as", "body", "catches", "finally", "block", "position"), ("intention", "catch_list_as"))
    claim(b, op)
    text = intention(b, op)
    catches = member_of(b, op, "catches", "catches")
    b.do("ga_clauses", arg("g"), catches, t("block"))
    claim_optional(b, op, "catch_list_as")
    b.do("ga_clause_names", arg("g"), catches)
    node = new_node(b, NodeKind.FUNCTION_CALL, text, "made")
    plain_node(b, NodeKind.ARGUMENT_LIST)
    catch_list = b.local("catch_list", call("ga_node", arg("g"), k(NodeKind.CATCH_LIST), bytes_("")), "Node.")
    for _ in range(3):
        plain_node(b, NodeKind.ARGUMENT)
    bind(b, op, "as", node)
    bind(b, op, "catch_list_as", catch_list)
    b.do("ga_clause_nodes", arg("g"), catches)
    b.give(i(0))


FUNCTION_ALIASES = ("prototype_as", "returns_as", "arguments_as", "return_definition_as",
                    "ghost_prototype_as", "ghost_returns_as", "ghost_arguments_as")
CONTROL_FIELDS = {
    "if": (("condition", "then", "else"), ("condition_argument_as", "then_argument_as", "else_argument_as")),
    "while": (("condition", "body", "break_as", "continue_as"),
              ("condition_argument_as", "body_argument_as", "break_argument_as", "continue_argument_as")),
    "for": (("before", "after", "condition", "body", "break_as", "continue_as"),
            ("before_argument_as", "after_argument_as", "condition_argument_as", "body_argument_as",
             "break_argument_as", "continue_argument_as")),
    "cleanup": (("body", "finally"), ("body_argument_as", "finally_argument_as")),
}


def body_replacement(p):
    op = arg("node")
    b = p.function("ga_only", "Return the one node of a kind that a node contains.",
                   (G, ("source", INT, "Node."), ("kind", INT, "Kind."), ("described", TEXT, "Kind in the error.")),
                   result_intention="Node ID.")
    found = b.local("found", call("ga_contained", arg("g"), arg("source"), arg("kind")), "Nodes.")
    require(b, equal(call("size", found), i(1)), "Node ", number(arg("source")), " does not have exactly one ",
            call("bytes_of", arg("described")))
    only = b.local("only", call("item", found, i(0)), "Node.")
    b.do("release", found)
    b.give(only)

    b = p.function("ga_clear_block", "Delete every node that a block contains, and their edges.",
                   (G, ("block", INT, "Block."), ("function", INT, "Function of the block.")))
    sources = b.local("sources", call("word", ctx(STATE), i(8 * state_slot("SOURCES"))), "Sources.")
    targets = b.local("targets", call("word", ctx(STATE), i(8 * state_slot("TARGETS"))), "Targets.")
    kinds = b.local("kinds", call("word", ctx(STATE), i(8 * state_slot("KINDS"))), "Kinds.")
    removed = b.local("removed", call("vector", i(0)), "Contained nodes, sorted.")
    queue = b.local("queue", call("vector", i(0)), "The block and the contained nodes.")
    b.do("push", queue, arg("block"))
    at = b.local("at", i(0), "Node or edge.")
    loop = b.loop(less(at, call("size", queue)))
    source = loop.local("source", call("item", queue, at), "Node.")
    edge = loop.local("edge", call("lower_bound", sources, source), "Edge.")
    end = loop.local("end", call("lower_bound", sources, add(source, i(1))), "After the last edge.")
    inner = loop.loop(less(edge, end))
    contains, _ = inner.when(equal(call("item", kinds, edge), i(1)))
    target = contains.local("target", call("item", targets, edge), "Contained node.")
    fresh, _ = contains.when(call("add_sorted", removed, target))
    fresh.do("push", queue, target)
    inner.assign(edge, add(edge, i(1)))
    loop.assign(at, add(at, i(1)))
    # Nothing that stays may refer to a node that goes.
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", targets)))
    target = loop.local("used", call("item", targets, at), "Target.")
    place = loop.local("place", call("lower_bound", removed, target), "Index among the removed.")
    inside, _ = loop.when(less(place, call("size", removed)))
    gone, _ = inside.when(equal(call("item", removed, place), target))
    user = gone.local("user", call("item", sources, at), "Source.")
    spot = gone.local("spot", call("lower_bound", removed, user), "Index among the removed.")
    staying = gone.local("staying", ne(user, arg("block")), "Whether the source stays.")
    among, _ = gone.when(less(spot, call("size", removed)))
    same, _ = among.when(equal(call("item", removed, spot), user))
    same.assign(staying, i(0))
    refused, _ = gone.when(staying)
    fail(refused, "Node ", number(target), " in the body of function ", number(arg("function")),
         " is used by node ", number(user))
    loop.assign(at, add(at, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", queue)))
    node = loop.local("gone_node", call("item", queue, at), "Node.")
    listing = loop.local("listing", call("ga_from", arg("g"), node), "Its edges.")
    index = loop.local("index", i(0), "Edge.")
    inner = loop.loop(less(index, call("size", listing)))
    inner.do("ga_drop_edge", arg("g"), call("item", listing, index))
    inner.assign(index, add(index, i(1)))
    loop.do("release", listing)
    contained, _ = loop.when(less(i(0), at))
    contained.do("delete_record", session(), i(2), node)
    for table_ in (4, 5, 10):
        present, _ = contained.when(less(i(-1), call("load", session(), record(), i(table_), node)))
        present.do("delete_record", session(), i(table_), node)
    loop.assign(at, add(at, i(1)))
    b.do("release", removed)
    b.do("release", queue)
    b.give(i(0))

    b = pass1_function(p, "ga1_replace_body", "Empty the body of a function and name its parts.")
    check(b, op, ("op", "function", "body_as"), ("return_as", "return_argument_as", "arguments"))
    target = b.local("target", call("ga_typed", arg("g"), get(op, "function"),
                                    k(NodeKind.FUNCTION_DEFINITION), t("a function definition")), "Function.")
    claim(b, op, "body_as")
    claim_optional(b, op, "return_as", "return_argument_as")
    body = b.local("body", call("ga_only", arg("g"), target, k(NodeKind.BLOCK), t("body")), "Body.")
    bind(b, op, "body_as", body)
    ghost = b.local("ghost", call("ga_only", arg("g"), target, k(NodeKind.GHOST_FUNCTION), t("ghost")),
                    "Ghost function.")
    bind(b, op, "return_as", ghost)
    returned, _ = b.when(get(op, "return_argument_as"))
    prototype = returned.local("ghost_prototype", call(
        "ga_only", arg("g"), ghost, k(NodeKind.FUNCTION_PROTOTYPE), t("prototype")), "Prototype.")
    definitions = returned.local("returned", call(
        "ga_definitions", arg("g"), prototype, k(NodeKind.ARGUMENT_DEFINITIONS_LIST),
        k(NodeKind.ARGUMENT_DEFINITION)), "Definitions.")
    require(returned, equal(call("size", definitions), i(1)), "Node ", number(ghost),
            " does not have exactly one return argument")
    bind(returned, op, "return_argument_as", call("item", definitions, i(0)))
    returned.do("release", definitions)
    arguments = b.local("arguments", get(op, "arguments"), "Parameter aliases.")
    named, _ = b.when(arguments)
    prototype = named.local("prototype", call(
        "ga_only", arg("g"), target, k(NodeKind.FUNCTION_PROTOTYPE), t("prototype")), "Prototype.")
    definitions = named.local("parameters", call(
        "ga_definitions", arg("g"), prototype, k(NodeKind.ARGUMENT_DEFINITIONS_LIST),
        k(NodeKind.ARGUMENT_DEFINITION)), "Definitions.")
    message = "replace_body arguments must name every parameter"
    require(named, equal(kind_of(arguments), i(ARRAY)), message)
    require(named, equal(call("json_size", doc(), arguments), call("size", definitions)), message)
    at = named.local("at", i(0), "Parameter.")
    loop, child = each(named, arguments, "parameter_alias")
    loop.do("ga_claim", arg("g"), child)
    loop.do("ga_bind", arg("g"), child, call("item", definitions, at))
    loop.assign(at, add(at, i(1)))
    step(loop, child)
    named.do("release", definitions)
    b.do("ga_clear_block", arg("g"), body, target)
    b.give(i(0))


def function_nodes(p):
    op = arg("node")
    b = pass1_function(p, "ga1_function", "Create the nodes of a function definition.")
    check(b, op, ("op", "as", "body_as", "return_as", "return_argument_as", "result_type", "arguments"),
          ("intention", "result_intention", "return_argument_intention", *FUNCTION_ALIASES))
    arguments = member_of(b, op, "arguments", "arguments")
    require(b, equal(kind_of(arguments), i(ARRAY)), "Function arguments must be a list")
    loop, child = each(b, arguments, "argument_entry")
    check(loop, child, ("as", "type"), ("intention",))
    step(loop, child)
    for name in ("as", "body_as", "return_as", "return_argument_as"):
        claim(b, op, name)
    loop, child = each(b, arguments, "claimed")
    claim(loop, child)
    step(loop, child)
    claim_optional(b, op, *FUNCTION_ALIASES)
    text = intention(b, op)
    result_text = intention(b, op, "result_intention", "result_text")
    returned_text = intention(b, op, "return_argument_intention", "returned_text")
    loop, child = each(b, arguments, "described")
    loop.do("ga_intention", arg("g"), child, t("intention"))
    step(loop, child)
    ids = {}
    for name, kind, text_ in (
            ("function", NodeKind.FUNCTION_DEFINITION, text), ("prototype", NodeKind.FUNCTION_PROTOTYPE, None),
            ("returns", NodeKind.RETURN_DEFINITIONS_LIST, None),
            ("argument_list", NodeKind.ARGUMENT_DEFINITIONS_LIST, None), ("body", NodeKind.BLOCK, None),
            ("ghost", NodeKind.GHOST_FUNCTION, None), ("ghost_prototype", NodeKind.FUNCTION_PROTOTYPE, None),
            ("ghost_returns", NodeKind.RETURN_DEFINITIONS_LIST, None),
            ("ghost_arguments", NodeKind.ARGUMENT_DEFINITIONS_LIST, None),
            ("return_definition", NodeKind.RETURN_DEFINITION, result_text),
            ("ghost_argument", NodeKind.ARGUMENT_DEFINITION, returned_text)):
        ids[name] = b.local(f"{name}_id", call("ga_node", arg("g"), k(kind), bytes_("") if text_ is None
                                                else text_), "Node ID.")
    definitions = b.local("definitions", call("vector", i(0)), "Argument definitions.")
    loop, child = each(b, arguments, "created")
    loop.do("push", definitions, call("ga_node", arg("g"), k(NodeKind.ARGUMENT_DEFINITION),
                                      call("ga_intention", arg("g"), child, t("intention"))))
    step(loop, child)
    for alias, name in (("as", "function"), ("body_as", "body"), ("return_as", "ghost"),
                        ("return_argument_as", "ghost_argument")):
        bind(b, op, alias, ids[name])
    at = b.local("at", i(0), "Argument.")
    loop, child = each(b, arguments, "bound")
    bind(loop, child, "as", call("item", definitions, at))
    loop.assign(at, add(at, i(1)))
    step(loop, child)
    for alias, name in zip(FUNCTION_ALIASES, ("prototype", "returns", "argument_list", "return_definition",
                                              "ghost_prototype", "ghost_returns", "ghost_arguments")):
        bind(b, op, alias, ids[name])
    b.do("release", definitions)
    b.give(i(0))


def control_nodes(p):
    op = arg("node")
    for name, (values, aliases) in CONTROL_FIELDS.items():
        b = pass1_function(p, f"ga1_{name}", f"Create the nodes of a {name} statement.")
        required = ("op", "as", *values, "block", "position")
        check(b, op, required, ("intention", "arguments_as", *aliases))
        ghosts = tuple(value for value in values if value in ("break_as", "continue_as"))
        claim(b, op)
        for ghost in ghosts:
            claim(b, op, ghost)
        claim_optional(b, op, "arguments_as", *aliases)
        text = intention(b, op)
        node = new_node(b, NodeKind.FUNCTION_CALL, text, "made")
        arguments = b.local("argument_list", call("ga_node", arg("g"), k(NodeKind.ARGUMENT_LIST), bytes_("")),
                            "Node.")
        ids = [b.local(f"argument{index}", call("ga_node", arg("g"), k(NodeKind.ARGUMENT), bytes_("")), "Node.")
               for index in range(len(values))]
        for ghost in ghosts:
            made = b.local(f"{ghost}_node", call("ga_node", arg("g"), k(NodeKind.GHOST_FUNCTION), bytes_("")),
                           "Node.")
            bind(b, op, ghost, made)
            for kind in (NodeKind.FUNCTION_PROTOTYPE, NodeKind.RETURN_DEFINITIONS_LIST,
                         NodeKind.ARGUMENT_DEFINITIONS_LIST):
                plain_node(b, kind)
        bind(b, op, "as", node)
        bind(b, op, "arguments_as", arguments)
        for alias, node_id in zip(aliases, ids):
            bind(b, op, alias, node_id)
        b.give(i(0))


def value_nodes(p):
    op = arg("node")
    for operation, kind, required in (
            ("local_ref", NodeKind.VARIABLE_VALUE, ("op", "as", "variable")),
            ("argument_ref", NodeKind.ARGUMENT_VALUE, ("op", "as", "definition")),
            ("assign", NodeKind.VARIABLE_ASSIGNMENT, ("op", "as", "variable", "value", "block", "position"))):
        b = pass1_function(p, f"ga1_{operation}", f"Create the node of a {operation}.")
        check(b, op, required, ("intention",))
        claim(b, op)
        text = intention(b, op)
        node = new_node(b, kind, text, "made")
        bind(b, op, "as", node)
        b.give(i(0))

    b = pass1_function(p, "ga1_local", "Create the nodes of a local variable.")
    check(b, op, ("op", "as", "type", "initial", "block", "position"),
          ("intention", "value_as", "definition_as"))
    claim(b, op)
    claim_optional(b, op, "value_as", "definition_as")
    text = intention(b, op)
    variable = new_node(b, NodeKind.VARIABLE, text, "variable")
    declaration = b.local("declaration", call("ga_node", arg("g"), k(NodeKind.VARIABLE_DEFINITION), bytes_("")),
                          "Node.")
    valued, _ = b.when(get(op, "value_as"))
    value_node = valued.local("value_node", call("ga_node", arg("g"), k(NodeKind.VARIABLE_VALUE), bytes_("")),
                              "Node.")
    bind(valued, op, "value_as", value_node)
    bind(b, op, "as", variable)
    bind(b, op, "definition_as", declaration)
    b.give(i(0))

    for operation in ("call", "return", "call_inferred", "checked_call"):
        b = pass1_function(p, f"ga1_{operation}", f"Create the nodes of a {operation}.")
        check(b, op, ("op", "as", "function", "arguments"), ("intention", "block", "position", "arguments_as"))
        b.do("ga_paired", arg("g"), op, t("Call attachment requires both block and position"))
        arguments = member_of(b, op, "arguments", "arguments")
        require(b, equal(kind_of(arguments), i(ARRAY)), "Call arguments must be a list")
        loop, child = each(b, arguments, "argument_entry")
        check(loop, child, ("value",) if operation in ("call_inferred", "checked_call")
              else ("definition", "value"), ("as",))
        step(loop, child)
        claim(b, op)
        claim_optional(b, op, "arguments_as")
        loop, child = each(b, arguments, "claimed")
        loop.do("ga_claim_member", arg("g"), child, t("as"))
        step(loop, child)
        text = intention(b, op)
        node = new_node(b, NodeKind.CHECKED_FUNCTION_CALL if operation == "checked_call" else
                        NodeKind.FUNCTION_CALL, text, "made")
        argument_list = b.local("argument_list", call("ga_node", arg("g"), k(NodeKind.ARGUMENT_LIST), bytes_("")),
                                "Node.")
        bind(b, op, "as", node)
        bind(b, op, "arguments_as", argument_list)
        loop, child = each(b, arguments, "created")
        made = loop.local("argument_node", call("ga_node", arg("g"), k(NodeKind.ARGUMENT), bytes_("")), "Node.")
        loop.do("ga_bind_member", arg("g"), child, t("as"), made)
        step(loop, child)
        b.give(i(0))


PASS1 = ("ensure_builtins", "standard_function", "exception_type", "throw", "try", "require", "function",
         "try_statement", "if", "while", "for", "cleanup", "local_ref", "argument_ref", "assign", "local",
         "call", "return", "call_inferred", "checked_call", "node", "replace_body")


def driver(p):
    b = p.function("ga_pass1", "Create the nodes of one operation.", (G, NODE_))
    name = b.local("name", text_of_node(get(arg("node"), "op")), "Operation.", BYTES)
    for operation in PASS1:
        chosen, _ = b.when(call("equals", name, bytes_(operation)))
        chosen.do(f"ga1_{operation}", arg("g"), arg("node"))
    b.give(i(0))

    b = p.function("ga_explicit", "Collect the requested node IDs and check the operations.",
                   (G,))
    at = b.local("at", i(0), "Operation.")
    loop = b.loop(less(at, size(OPS)))
    put_ctx(loop, INDEX, add(item(ORIGIN, at), i(1)))
    op = loop.local("operation", item(OPS, at), "Operation.")
    name = loop.local("name", i(0), "Name member.")
    obj, _ = loop.when(equal(kind_of(op), i(OBJECT)))
    obj.assign(name, get(op, "op"))
    require(loop, name, "Invalid graph operation")
    require(loop, equal(kind_of(name), i(STRING)), "Invalid graph operation")
    library, _ = loop.when(call("equals", text_of_node(name), bytes_("library_function")))
    fail(library, "library_function is not supported yet by gubid graph-apply; use python -m gubid")
    node, _ = loop.when(call("equals", text_of_node(name), bytes_("node")))
    identity = node.local("identity", get(op, "id"), "Requested ID.")
    given, _ = node.when(identity)
    value = given.local("value", call("ga_int", arg("g"), identity, t("Node ID"), i(1)), "ID.")
    require(given, call("add_sorted", ctx(EXPLICIT), value), "Duplicate requested node ID ", number(value))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_load_edges", "Index the stored edges in the compiler state.", (G,))
    state = b.local("state", call("allocate", i(8 * state_slot("SLOTS"))), "State of the compiler.")
    b.do("store_word", state, i(8 * state_slot("SESSION")), session())
    b.do("store_word", state, i(8 * state_slot("RECORD")), call("allocate", i(4096)))
    for name_ in ("SOURCES", "TARGETS", "KINDS", "POSITIONS", "EDGE_IDS"):
        b.do("store_word", state, i(8 * state_slot(name_)), call("vector", i(0)))
    put_ctx(b, STATE, state)
    buffer = b.local("buffer", record(), "Record buffer.")
    for table_ in (3, 8, 9):
        key = b.local("key", call("first_key_after", session(), i(table_), i(0)), "Edge record.")
        loop = b.loop(key)
        loop.do("load_edge", state, i(table_), key)
        loop.do("load", session(), buffer, i(table_), key)
        loop.do("add_sorted", ctx(IDSET), call("signed", buffer, i(8), i(16)))
        loop.assign(key, call("first_key_after", session(), i(table_), key))
    b.give(i(0))


def main_functions(p):
    b = p.function("ga_version", "Return the language version that the expanded operations need.", (G,),
                   result_intention="Version, or 0.")
    needed = b.local("needed", i(0), "Version needed.")
    at = b.local("at", i(0), "Operation.")
    loop = b.loop(less(at, size(OPS)))
    name = loop.local("name", text_of_node(get(item(OPS, at), "op")), "Operation.", BYTES)
    for operation, version in _BUILDER_VERSIONS.items():
        chosen, _ = loop.when(call("equals", name, bytes_(operation)))
        higher, _ = chosen.when(less(needed, i(version)))
        higher.assign(needed, i(version))
    # Builders that expand into plain nodes are recognized by the kinds they create.
    plain, _ = loop.when(call("equals", name, bytes_("node")))
    kind = plain.local("kind", get(item(OPS, at), "kind"), "Node kind.")
    given, _ = plain.when(kind)
    integer, _ = given.when(call("json_is_int", doc(), kind))
    value = integer.local("value", call("json_int", doc(), kind), "Kind.")
    for node_kind, version in _NODE_KIND_VERSIONS.items():
        chosen, _ = integer.when(equal(value, i(node_kind)))
        higher, _ = chosen.when(less(needed, i(version)))
        higher.assign(needed, i(version))
    loop.assign(at, add(at, i(1)))
    b.give(needed)

    b = p.function("ga_result", "Print the result of the batch.",
                   (G, ("raised", INT, "1 when the language was raised."), ("preview", INT, "1 for a preview."),
                    ("brief", INT, "1 to omit the created IDs.")))
    made = b.local("made", call("json_new", doc(), i(OBJECT)), "Result.")
    put_member(b, made, "format", new_string(bytes_("gubid-graph-batch-result")))
    put_member(b, made, "version", new_int(i(1)))
    aliases = b.local("aliases", call("json_new", doc(), i(OBJECT)), "Aliases.")
    at = b.local("at", i(0), "Alias.")
    loop = b.loop(less(at, size(ORDER)))
    alias = loop.local("alias", item(ORDER, at), "Alias string.")
    text = loop.local("text", text_of_node(alias), "Alias.", BYTES)
    internal = loop.local("internal", i(0), "Whether it is internal.")
    long_, _ = loop.when(less(i(14), call("length", text)))
    prefix = long_.local("prefix", call("slice", text, i(0), i(15)), "Start.", BYTES)
    long_.assign(internal, call("equals", prefix, bytes_("__gubid_inline_")))
    shown, _ = loop.when(not_(internal))
    found = shown.local("found", call("ga_lookup", arg("g"), alias), "Index.")
    shown.do("json_put", doc(), aliases, text, new_int(item(MAP_VALUE, sub(found, i(1)))))
    loop.assign(at, add(at, i(1)))
    put_member(b, made, "aliases", aliases)
    full, _ = b.when(not_(arg("brief")))
    for name, slot in (("nodes", CREATED), ("edges", CEDGES)):
        listing = full.local(f"{name}_list", call("json_new", doc(), i(ARRAY)), "IDs.")
        full.assign(at, i(0))
        loop = full.loop(less(at, size(slot)))
        loop.do("json_append", doc(), listing, new_int(item(slot, at)))
        loop.assign(at, add(at, i(1)))
        put_member(full, made, name, listing)
    listing = full.local("shift_list", call("json_new", doc(), i(ARRAY)), "Shifts.")
    full.assign(at, i(0))
    loop = full.loop(less(at, size(SHIFT_SOURCE)))
    entry = loop.local("shift", call("json_new", doc(), i(OBJECT)), "Shift.")
    put_member(loop, entry, "source", new_int(item(SHIFT_SOURCE, at)))
    put_member(loop, entry, "count", new_int(item(SHIFT_COUNT, at)))
    loop.do("json_append", doc(), listing, entry)
    loop.assign(at, add(at, i(1)))
    put_member(full, made, "shifts", listing)
    some, _ = b.when(arg("raised"))
    put_member(some, made, "language_version", new_int(i(CURRENT_VERSION)))
    some, _ = b.when(arg("preview"))
    put_member(some, made, "preview", call("json_new", doc(), i(TRUE)))
    b.do("output", call("text_of", join(call("json_write", doc(), made, i(2)), "\n")))
    b.give(i(0))


USAGE = ("usage: gubid graph-apply DIRECTORY BATCH.json|- [--preview] [--brief] [--max-operations N]\n")


def command_functions(p):
    b = p.function("ga_check_document", "Check the fields of the batch and return its operations.",
                   (G, ("root", INT, "Document root."), ("limit", INT, "Largest number of operations, or -1.")),
                   result_intention="Operation list.")
    root = arg("root")
    check(b, root, ("format", "version", "operations"), ("profile", "semantic", "allow_unimplemented"))
    message = "Unsupported graph batch format"
    format_ = b.local("format", get(root, "format"), "Format.")
    require(b, equal(kind_of(format_), i(STRING)), message)
    require(b, call("equals", text_of_node(format_), bytes_("gubid-graph-batch")), message)
    version = b.local("version", get(root, "version"), "Version.")
    require(b, call("json_is_int", doc(), version), message)
    require(b, equal(call("json_int", doc(), version), i(1)), message)
    message = "Invalid graph batch options"
    operations = b.local("operations", get(root, "operations"), "Operations.")
    require(b, equal(kind_of(operations), i(ARRAY)), message)
    profile = b.local("profile", call("ga_profile", arg("g"), root), "Profile.", BYTES)
    require(b, call("ga_listed", bytes_(" draft executable library "), profile), message)
    semantic = b.local("semantic", get(root, "semantic"), "Semantic flag.")
    given, _ = b.when(semantic)
    require(given, either(equal(kind_of(semantic), i(TRUE)), equal(kind_of(semantic), i(FALSE))), message)
    limited, _ = b.when(less(i(-1), arg("limit")))
    require(limited, not_(less(arg("limit"), call("json_size", doc(), operations))),
            "Graph batch operation count exceeds limit")
    wanted, _ = b.when(call("ga_semantic", arg("g"), root))
    require(wanted, not_(call("equals", profile, bytes_("draft"))),
            "Semantic validation requires an executable or library profile")
    allow = b.local("allow", get(root, "allow_unimplemented"), "Allow flag.")
    given, _ = b.when(allow)
    boolean = given.local("boolean", either(equal(kind_of(allow), i(TRUE)), equal(kind_of(allow), i(FALSE))),
                          "Whether it is Boolean.")
    require(given, boolean, "allow_unimplemented requires semantic executable validation")
    refused, _ = given.when(equal(kind_of(allow), i(TRUE)))
    executable = refused.local("executable", i(0), "Whether semantic executable validation was asked for.")
    asked, _ = refused.when(call("ga_semantic", arg("g"), root))
    asked.assign(executable, call("equals", profile, bytes_("executable")))
    require(refused, executable, "allow_unimplemented requires semantic executable validation")
    fail(refused, "allow_unimplemented is not supported yet by gubid graph-apply; use python -m gubid")
    b.give(operations)

    b = p.function("ga_profile", "Return the profile of the batch.", (G, ("root", INT, "Document root.")),
                   result=BYTES, result_intention="draft unless given.")
    member = b.local("member", get(arg("root"), "profile"), "Profile member.")
    given, _ = b.when(member)
    string, other = given.when(equal(kind_of(member), i(STRING)))
    string.give(text_of_node(member))
    other.give(bytes_(""))
    b.give(bytes_("draft"))

    b = p.function("ga_semantic", "Say whether semantic validation was asked for.",
                   (G, ("root", INT, "Document root.")), result_intention="1 when asked.")
    member = b.local("member", get(arg("root"), "semantic"), "Semantic member.")
    given, _ = b.when(member)
    given.give(equal(kind_of(member), i(TRUE)))
    b.give(i(0))

    b = p.function("ga_context", "Create the context of a batch.",
                   (("document", INT, "Batch document."), ("tables", INT, "Document of the constant tables."),
                    ("session", INT, "Record session."), ("record", INT, "Record buffer.")),
                   result_intention="The context.")
    g = b.local("context", call("allocate", i(8 * SLOT_COUNT)), "Context.")
    b.do("fill", g, i(0), i(8 * SLOT_COUNT), i(0))
    for slot in VECTORS:
        b.do("store_word", g, i(8 * slot), call("vector", i(0)))
    b.do("store_word", g, i(8 * DOC), arg("document"))
    b.do("store_word", g, i(8 * TABLES), arg("tables"))
    b.do("store_word", g, i(8 * SESSION), arg("session"))
    b.do("store_word", g, i(8 * RECORD), arg("record"))
    b.give(g)

    b = p.function("ga_apply", "Apply the batch to the write session; return the raise and check results.",
                   (G, ("limit", INT, "Largest number of operations, or -1.")),
                   result_intention="1 when the language version was raised, 0 otherwise, -1 when refused.")
    root = b.local("root", call("json_root", doc()), "Document root.")
    operations = b.local("operations", call("ga_check_document", arg("g"), root, arg("limit")), "Operations.")
    loop, child = each(b, operations, "authored")
    push(loop, ORIGINALS, child)
    step(loop, child)
    at = b.local("at", i(0), "Operation.")
    loop = b.loop(less(at, size(ORIGINALS)))
    put_ctx(loop, INDEX, add(at, i(1)))
    op = loop.local("operation", item(ORIGINALS, at), "Operation.")
    obj, other = loop.when(equal(kind_of(op), i(OBJECT)))
    obj.do("ga_flatten", arg("g"), op)
    other.do("ga_emit", arg("g"), op)
    loop.assign(at, add(at, i(1)))
    b.do("ga_explicit", arg("g"))
    put_ctx(b, INDEX, i(0))
    b.do("ga_load_edges", arg("g"))
    last = b.local("last", call("last_key", session(), i(2)), "Largest node ID.")
    low, _ = b.when(less(last, i(RESERVED_NODE_ID_MAX)))
    low.assign(last, i(RESERVED_NODE_ID_MAX))
    put_ctx(b, NEXT_ID, add(last, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, size(OPS)))
    put_ctx(loop, INDEX, add(item(ORIGIN, at), i(1)))
    push(loop, START, size(CREATED))
    loop.do("truncate", ctx(PENDING), i(0))
    loop.do("ga_pass1", arg("g"), item(OPS, at))
    loop.assign(at, add(at, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, size(OPS)))
    put_ctx(loop, INDEX, add(item(ORIGIN, at), i(1)))
    loop.do("ga_pass2", arg("g"), item(OPS, at), item(START, at), at)
    loop.assign(at, add(at, i(1)))
    put_ctx(b, INDEX, i(0))
    b.do("ga_scopes", arg("g"))
    b.do("ga_inferred", arg("g"))
    profile = b.local("profile", call("ga_profile", arg("g"), root), "Profile.", BYTES)
    executable, _ = b.when(call("equals", profile, bytes_("executable")))
    executable.do("load", session(), record(), i(1), i(1))
    require(executable, call("byte", record(), i(8)), "Executable requires an entry function")
    b.do("flush", session())
    broken, _ = b.when(call("check_graph", session()))
    broken.give(i(-1))
    needed = b.local("needed", call("ga_version", arg("g")), "Version needed.")
    b.do("load", session(), record(), i(1), i(1))
    version = b.local("current", call("word", record(), i(24)), "Language version.")
    raised = b.local("raised", i(0), "Whether it is raised.")
    older, _ = b.when(both(less(i(0), version), less(version, needed)))
    older.do("ga_set_language", arg("g"), i(CURRENT_VERSION))
    older.assign(raised, i(1))
    semantic, _ = b.when(call("ga_semantic", arg("g"), root))
    semantic.do("flush", session())
    semantic.local("compiled", call("compile_session", session(), call("allocate", i(4096)),
                                    call("equals", profile, bytes_("library"))), "C text, unused.")
    b.give(raised)

    b = p.function("graph_apply_command", "Run graph-apply DIRECTORY BATCH ...: apply a batch of changes.",
                   result_intention="Exit status.")
    arguments = b.local("arguments", call("count"), "Number of arguments.")
    preview = b.local("preview", i(0), "Whether only a preview is wanted.")
    brief = b.local("brief", i(0), "Whether the IDs are omitted.")
    limit = b.local("limit", i(-1), "Largest number of operations.")
    valid = b.local("valid", less(i(2), arguments), "Whether the arguments fit.")
    at = b.local("at", i(3), "Option.")
    loop = b.loop(less(at, arguments))
    option = loop.local("option", call("bytes_of", call("argument", at)), "Option.", BYTES)
    known = loop.local("known", i(0), "Whether it is understood.")
    for name, variable in (("--preview", preview), ("--brief", brief)):
        chosen, _ = loop.when(call("equals", option, bytes_(name)))
        chosen.assign(variable, i(1))
        chosen.assign(known, i(1))
    chosen, _ = loop.when(both(call("equals", option, bytes_("--max-operations")),
                               less(add(at, i(1)), arguments)))
    chosen.assign(at, add(at, i(1)))
    chosen.assign(limit, call("parse", call("argument", at)))
    chosen.assign(known, not_(less(limit, i(0))))
    wrong, _ = loop.when(not_(known))
    wrong.assign(valid, i(0))
    loop.assign(at, add(at, i(1)))
    wrong, _ = b.when(not_(valid))
    wrong.do("error", t(USAGE))
    wrong.give(i(2))
    directory = b.local("directory", call("bytes_of", call("argument", i(1))), "Database directory.", BYTES)
    path = b.local("path", call("argument", i(2)), "Batch file.", TEXT)
    text = b.local("text", bytes_(""), "Batch bytes.", BYTES)
    standard, named = b.when(call("equals", call("bytes_of", path), bytes_("-")))
    standard.assign(text, call("bytes_of", call("read_input")))
    named.assign(text, call("read_file", path))
    batch = b.local("batch", call("json_parse", text), "Batch document.")
    broken, _ = b.when(call("json_error", batch))
    broken.do("error", call("text_of", join(
        "Error: ", call("json_error_message", batch), ": line ", number(call("json_error_line", batch)),
        " column ", number(call("json_error_column", batch)), "\n")))
    broken.give(i(2))
    tables = b.local("tables", call("json_parse", bytes_(tables_document())), "Constant tables.")
    # One staged page per 256 bytes of the batch is ample.
    capacity = b.local("capacity", add(i(64), {"divide": [call("length", text), i(256)]}), "Pages.")
    large, _ = b.when(less(i(4096), capacity))
    large.assign(capacity, i(4096))
    change = b.local("change", call("open_change", directory, capacity), "Handles of the change.")
    unsupported, _ = b.when(not_(change))
    unsupported.give(i(1))
    g = b.local("context", call("ga_context", batch, tables, call("word", change, i(24)),
                                call("word", change, i(32))), "Context.")
    status = b.local("status", i(2), "Exit status.")
    body, _ = b.attempt(BUILTINS["not_found_exception"])
    raised = body.local("raised", call("ga_apply", g, limit), "Outcome.")
    refused, accepted = body.when(less(raised, i(0)))
    refused.assign(status, i(2))
    kept, _ = accepted.when(not_(preview))
    kept.do("flush", call("word", change, i(24)))
    kept.do("commit", directory, call("word", change, i(0)), call("word", change, i(8)),
            call("word", change, i(16)))
    accepted.do("ga_result", g, raised, preview, brief)
    accepted.assign(status, i(0))
    b.give(status)


def graph_apply_functions(p):
    """Author every function of the command, callees before callers."""
    common_functions(p)
    expansion_functions(p)
    second_pass_functions(p)
    builtin_nodes(p)
    binding_nodes(p)
    plain_nodes(p)
    exception_statements(p)
    body_replacement(p)
    function_nodes(p)
    control_nodes(p)
    value_nodes(p)
    driver(p)
    main_functions(p)
    command_functions(p)
