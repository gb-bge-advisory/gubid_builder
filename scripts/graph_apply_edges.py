"""Second pass of `gubid graph-apply`: edges, edits, constants and the final checks."""

from gubid.spec import BUILTINS, NodeKind, RESERVED_NODE_ID_MAX
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, mul, sub, t
from scripts.graph_apply_common import (ARRAY, CEDGES, CREATED, CURRENT_VERSION, FALSE, G, IDSET, INDEX,
                                        INFERRED, INT64_MAX, NODE_, NULL, NUMBER, OBJECT, OPS, ORIGINALS,
                                        SHIFT_COUNT, SHIFT_SOURCE, START, STATE, STRING, TABLES, TRUE, both,
                                        bytes_, ctx, doc, either, fail, get, item, join, kind_of, ne, not_,
                                        number, push, put_ctx, record, require, session, size, text_of_node)
from scripts.graph_apply_expand import check, table

INT64_MIN = -(2**63)
CONTAINMENT, REFERENCE = 1, 2
START_ = ("start", INT, "Index of the first node created for the operation.")
INDEX_ = ("index", INT, "Index of the operation.")


def state_slot(name):
    from scripts import generate_compiler

    return getattr(generate_compiler, name)


def state_vector(name):
    return call("word", ctx(STATE), i(8 * state_slot(name)))


def k(kind):
    return i(int(kind))


def made(offset):
    """Return node `offset` of those created for the operation."""
    if isinstance(offset, int):
        offset = i(offset)
    return call("item", ctx(CREATED), add(arg("start"), offset))


def add_edge(b, source, target, kind, position):
    b.do("ga_add_edge", arg("g"), source, target, i(kind), position if isinstance(position, dict)
         else i(position))


def reference(value, root=False):
    return call("ga_reference", arg("g"), value, i(int(root)))


def typed(value, kind, described):
    return call("ga_typed", arg("g"), value, k(kind), t(described))


def builtin_typed(name, kind, described):
    return call("ga_builtin_typed", arg("g"), i(BUILTINS[name]), k(kind), t(described))


def member(name):
    return get(arg("node"), name)


def alias_id():
    return reference(member("as"))


def position_of(name="position"):
    return call("ga_position", arg("g"), member(name))


def each(b, listing, variable):
    child = b.local(variable, call("json_first", doc(), listing), "Element.")
    at = b.local(f"{variable}_at", i(0), "Index.")
    loop = b.loop(child)
    return loop, child, at


def step(loop, child, at):
    loop.assign(at, add(at, i(1)))
    loop.assign(child, call("json_next", doc(), child))


def helpers(p):
    b = p.function("ga_position", "Return an edge position.", (G, NODE_), result_intention="Position.")
    message = "Edge position must be a signed 64-bit integer"
    require(b, arg("node"), message)
    require(b, call("json_is_int", doc(), arg("node")), message)
    b.give(call("json_int", doc(), arg("node")))

    b = p.function("ga_builtin_typed", "Require a built-in node of a kind.",
                   (G, ("id", INT, "Node ID."), ("kind", INT, "Kind."), ("described", TEXT, "Kind in the error.")),
                   result_intention="Node ID.")
    require(b, equal(call("ga_kind", arg("g"), arg("id")), arg("kind")),
            "Node ", number(arg("id")), " is not ", call("bytes_of", arg("described")))
    b.give(arg("id"))


def constants(p):
    b = p.function("ga_hex", "Say whether bytes are an even number of hexadecimal digits.",
                   (("value", BYTES, "Bytes."),), result_intention="1 when so.")
    count = b.local("count", call("length", arg("value")), "Length.")
    odd, _ = b.when(ne({"remainder": [count, i(2)]}, i(0)))
    odd.give(i(0))
    at = b.local("at", i(0), "Digit.")
    loop = b.loop(less(at, count))
    byte = loop.local("digit", call("get", arg("value"), at), "Digit.")
    decimal = loop.local("decimal", both(less(i(47), byte), less(byte, i(58))), "0 to 9.")
    upper = loop.local("upper", both(less(i(64), byte), less(byte, i(71))), "A to F.")
    lower = loop.local("lower", both(less(i(96), byte), less(byte, i(103))), "a to f.")
    bad, _ = loop.when(not_(either(decimal, either(upper, lower))))
    bad.give(i(0))
    loop.assign(at, add(at, i(1)))
    b.give(i(1))

    b = p.function("ga_write_value", "Write a text or bytes constant record.",
                   (G, ("id", INT, "Node ID."), ("table", INT, "Record table."), ("magic", BYTES, "Magic."),
                    ("value", BYTES, "Value.")))
    length = b.local("length", call("length", arg("value")), "Bytes.")
    total = b.local("total", add(length, i(16)), "Record length.")
    new = b.local("new", less(call("load", session(), record(), arg("table"), arg("id")), i(0)), "1 when new.")
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, total)
    b.do("copy_bytes", buffer, i(0), arg("magic"))
    b.do("store_word", buffer, i(8), length)
    b.do("copy_bytes", buffer, i(16), arg("value"))
    b.do("put_record", session(), arg("table"), arg("id"), buffer, total, new)
    b.give(i(0))

    b = p.function("ga_write_integer", "Write an integer constant record.",
                   (G, ("id", INT, "Node ID."), ("value", INT, "Value.")))
    sign = b.local("sign", i(0), "1 for a negative value.")
    magnitude = b.local("magnitude", arg("value"), "Stored magnitude.")
    negative, _ = b.when(less(arg("value"), i(0)))
    negative.assign(sign, i(1))
    negative.assign(magnitude, sub(i(-1), arg("value")))
    new = b.local("new", less(call("load", session(), record(), i(4), arg("id")), i(0)), "1 when new.")
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, i(24))
    b.do("copy_bytes", buffer, i(0), bytes_("GUBIDI01"))
    b.do("store_word", buffer, i(8), sign)
    b.do("store_word", buffer, i(16), magnitude)
    b.do("put_record", session(), i(4), arg("id"), buffer, i(24), new)
    b.give(i(0))

    b = p.function("ga_set_constant", "Set the value of a constant node.",
                   (G, ("id", INT, "Node ID."), ("value", INT, "Value node.")))
    kind = b.local("kind", call("ga_kind", arg("g"), arg("id")), "Kind.")
    require(b, less(i(-1), kind), "Node ", number(arg("id")), " does not exist")
    value_kind = b.local("value_kind", kind_of(arg("value")), "JSON kind.")
    integer, other = b.when(equal(kind, k(NodeKind.INTEGER_CONSTANT)))
    message = "Integer constant must be a signed 64-bit integer"
    require(integer, equal(value_kind, i(NUMBER)), message)
    require(integer, call("json_is_int", doc(), arg("value")), message)
    integer.do("ga_write_integer", arg("g"), arg("id"), call("json_int", doc(), arg("value")))
    integer.give(i(0))
    floating, plain = other.when(equal(kind, k(NodeKind.FLOAT64_CONSTANT)))
    message = "float64 constant must be a finite number or decimal text"
    require(floating, either(equal(value_kind, i(NUMBER)), equal(value_kind, i(STRING))), message)
    # The integer -0 is zero, as in Python, so its sign is not kept.
    number_, _ = floating.when(equal(value_kind, i(NUMBER)))
    whole, _ = number_.when(call("json_is_int", doc(), arg("value")))
    zero, _ = whole.when(equal(call("json_int", doc(), arg("value")), i(0)))
    zero.do("ga_write_integer", arg("g"), arg("id"), i(0))
    zero.give(i(0))
    bits = floating.local("bits", i(0), "IEEE 754 bits.")
    parsed, refused = floating.attempt(BUILTINS["numeric_range_exception"])
    text = parsed.local("float_text", call("json_text", doc(), arg("value")), "Number text.", BYTES)
    parsed.assign(bits, call("float_bits", call("parse_float64", call("text_of", text))))
    fail(refused, message)
    floating.do("ga_write_integer", arg("g"), arg("id"), bits)
    floating.give(i(0))
    textual, binary = plain.when(either(equal(kind, k(NodeKind.TEXT_CONSTANT)),
                                        equal(kind, k(NodeKind.RECORD_FIELD))))
    require(textual, equal(value_kind, i(STRING)), "Text constant must be a string")
    textual.do("ga_write_value", arg("g"), arg("id"), i(5), bytes_("GUBIDT01"), text_of_node(arg("value")))
    textual.give(i(0))
    require(binary, equal(kind, k(NodeKind.BYTES_CONSTANT)), "Node ", number(arg("id")),
            " is not a supported constant")
    message = "Bytes constant must be an even-length hexadecimal string"
    require(binary, equal(value_kind, i(STRING)), message)
    digits = binary.local("digits", text_of_node(arg("value")), "Digits.", BYTES)
    require(binary, call("ga_hex", digits), message)
    binary.do("ga_write_value", arg("g"), arg("id"), i(10), bytes_("GUBIDB01"),
              call("from_hex", call("text_of", digits)))
    b.give(i(0))


def ordinary_pass(p):
    node_params = (G, NODE_, START_)

    def function(name, intention):
        return p.function(name, intention, node_params)

    b = function("ga2_exception_type", "Link an exception type to its parent.")
    given, _ = b.when(member("parent"))
    add_edge(given, made(0), typed(member("parent"), NodeKind.EXCEPTION_TYPE, "an exception type"),
             REFERENCE, 0)
    b.give(i(0))

    b = function("ga2_throw", "Link a throw.")
    exception = b.local("exception", typed(member("exception"), NodeKind.EXCEPTION_TYPE, "an exception type"),
                        "Exception.")
    result = b.local("result", typed(member("result_type"), NodeKind.BUILTIN_TYPE, "a built-in type"), "Type.")
    add_edge(b, made(0), exception, REFERENCE, 0)
    add_edge(b, made(0), result, REFERENCE, 1)
    b.give(i(0))

    b = function("ga2_require", "Link a require statement.")
    add_edge(b, made(0), reference(member("condition")), CONTAINMENT, 0)
    add_edge(b, made(0), typed(member("exception"), NodeKind.EXCEPTION_TYPE, "an exception type"),
             REFERENCE, 1)
    attached, _ = b.when(member("block"))
    position = attached.local("position", position_of(), "Position.")
    add_edge(attached, typed(member("block"), NodeKind.BLOCK, "a block"), made(0), CONTAINMENT, position)
    b.give(i(0))

    b = function("ga2_try", "Link a try.")
    add_edge(b, made(0), reference(member("body")), CONTAINMENT, 0)
    add_edge(b, made(0), made(1), CONTAINMENT, 1)
    add_edge(b, made(0), reference(member("finally")), CONTAINMENT, 2)
    loop, child, at = each(b, member("catches"), "clause")
    catch = loop.local("catch", made(add(i(2), at)), "Catch.")
    add_edge(loop, made(1), catch, CONTAINMENT, at)
    add_edge(loop, catch, typed(get(child, "type"), NodeKind.EXCEPTION_TYPE, "an exception type"),
             REFERENCE, 0)
    add_edge(loop, catch, reference(get(child, "value")), CONTAINMENT, 1)
    step(loop, child, at)
    b.give(i(0))

    b = function("ga2_try_statement", "Link a try statement.")
    position = b.local("position", position_of(), "Position.")
    block = b.local("block", typed(member("block"), NodeKind.BLOCK, "a block"), "Block.")
    body = b.local("body", typed(member("body"), NodeKind.BLOCK, "a block"), "Body.")
    final = b.local("final", typed(member("finally"), NodeKind.BLOCK, "a block"), "Finally block.")
    target = b.local("target", builtin_typed("try_statement", NodeKind.BUILTIN_FUNCTION,
                                             "the try-statement built-in"), "Built-in.")
    add_edge(b, made(0), target, REFERENCE, 0)
    add_edge(b, made(0), made(1), CONTAINMENT, 1)
    for index, (definition, value) in enumerate((("try_body_argument", body), ("try_catches_argument", made(2)),
                                                 ("try_finally_argument", final))):
        argument = b.local(f"argument{index}", made(3 + index), "Argument.")
        add_edge(b, made(1), argument, CONTAINMENT, index)
        add_edge(b, argument, builtin_typed(definition, NodeKind.ARGUMENT_DEFINITION,
                                            "a control-flow argument definition"), REFERENCE, 0)
        add_edge(b, argument, value, CONTAINMENT, 1)
    loop, child, at = each(b, member("catches"), "clause")
    catch = loop.local("catch", made(add(i(6), at)), "Catch.")
    add_edge(loop, made(2), catch, CONTAINMENT, at)
    add_edge(loop, catch, typed(get(child, "type"), NodeKind.EXCEPTION_TYPE, "an exception type"),
             REFERENCE, 0)
    add_edge(loop, catch, typed(get(child, "block"), NodeKind.BLOCK, "a block"), CONTAINMENT, 1)
    step(loop, child, at)
    add_edge(b, block, made(0), CONTAINMENT, position)
    b.give(i(0))

    b = function("ga2_function", "Link a function definition.")
    result = b.local("result", call("ga_value_type", arg("g"), member("result_type")), "Result type.")
    add_edge(b, made(0), made(1), CONTAINMENT, 0)
    add_edge(b, made(0), made(4), CONTAINMENT, 1)
    add_edge(b, made(0), made(5), CONTAINMENT, 2)
    add_edge(b, made(1), made(2), CONTAINMENT, 0)
    add_edge(b, made(1), made(3), CONTAINMENT, 1)
    add_edge(b, made(2), made(9), CONTAINMENT, 0)
    add_edge(b, made(9), result, REFERENCE, 0)
    loop, child, at = each(b, member("arguments"), "argument_entry")
    type_node = loop.local("type_node", call("ga_value_type", arg("g"), get(child, "type")), "Type.")
    definition = loop.local("definition", made(add(i(11), at)), "Definition.")
    add_edge(loop, made(3), definition, CONTAINMENT, at)
    add_edge(loop, definition, type_node, REFERENCE, 0)
    step(loop, child, at)
    add_edge(b, made(5), made(6), CONTAINMENT, 0)
    add_edge(b, made(6), made(7), CONTAINMENT, 0)
    add_edge(b, made(6), made(8), CONTAINMENT, 1)
    add_edge(b, made(8), made(10), CONTAINMENT, 0)
    add_edge(b, made(10), result, REFERENCE, 0)
    b.give(i(0))

    control_pass(p, function)
    simple_pass(p, function)


def control_pass(p, function):
    def block_of(name):
        return typed(member(name), NodeKind.BLOCK, "a block")

    def condition():
        return reference(member("condition"))

    specifications = {
        "if": ("if_then_else", ("if_condition_argument", "if_then_argument", "if_else_argument"),
               (condition(), block_of("then"), block_of("else"))),
        "while": ("while_loop", ("while_condition_argument", "while_body_argument", "while_break_argument",
                                 "while_continue_argument"), (condition(), block_of("body"), 0, 1)),
        "for": ("for_loop", ("for_before_argument", "for_after_argument", "for_condition_argument",
                             "for_body_argument", "for_break_argument", "for_continue_argument"),
                (block_of("before"), block_of("after"), condition(), block_of("body"), 0, 1)),
        "cleanup": ("scoped_cleanup", ("scoped_body_argument", "scoped_finally_argument"),
                    (block_of("body"), block_of("finally"))),
    }
    for name, (builtin_name, definitions, values) in specifications.items():
        b = function(f"ga2_{name}", f"Link a {name} statement.")
        position = b.local("position", position_of(), "Position.")
        block = b.local("block", block_of("block"), "Block.")
        count = len(definitions)
        resolved = []
        for index, value in enumerate(values):
            if isinstance(value, int):
                resolved.append(made(2 + count + 4 * value))
            else:
                resolved.append(b.local(f"value{index}", value, "Value."))
        for ghost in range(sum(isinstance(value, int) for value in values)):
            first = 2 + count + 4 * ghost
            add_edge(b, made(first), made(first + 1), CONTAINMENT, 0)
            add_edge(b, made(first + 1), made(first + 2), CONTAINMENT, 0)
            add_edge(b, made(first + 1), made(first + 3), CONTAINMENT, 1)
        add_edge(b, made(0), builtin_typed(builtin_name, NodeKind.BUILTIN_FUNCTION,
                                           "the control-flow built-in"), REFERENCE, 0)
        add_edge(b, made(0), made(1), CONTAINMENT, 1)
        for index, (definition, value) in enumerate(zip(definitions, resolved)):
            argument = b.local(f"argument{index}", made(2 + index), "Argument.")
            add_edge(b, made(1), argument, CONTAINMENT, index)
            add_edge(b, argument, builtin_typed(definition, NodeKind.ARGUMENT_DEFINITION,
                                                "a control-flow argument definition"), REFERENCE, 0)
            add_edge(b, argument, value, CONTAINMENT, 1)
        add_edge(b, block, made(0), CONTAINMENT, position)
        b.give(i(0))


def simple_pass(p, function):
    for name, field, kind, described in (
            ("local_ref", "variable", NodeKind.VARIABLE, "a variable"),
            ("argument_ref", "definition", NodeKind.ARGUMENT_DEFINITION, "an argument definition")):
        b = function(f"ga2_{name}", f"Link a {name}.")
        add_edge(b, made(0), typed(member(field), kind, described), REFERENCE, 0)
        b.give(i(0))

    b = function("ga2_assign", "Link an assignment.")
    position = b.local("position", position_of(), "Position.")
    variable = b.local("variable", typed(member("variable"), NodeKind.VARIABLE, "a variable"), "Variable.")
    add_edge(b, made(0), variable, REFERENCE, 0)
    add_edge(b, made(0), reference(member("value")), CONTAINMENT, 1)
    add_edge(b, typed(member("block"), NodeKind.BLOCK, "a block"), made(0), CONTAINMENT, position)
    b.give(i(0))

    b = function("ga2_local", "Link a local variable.")
    position = b.local("position", position_of(), "Position.")
    type_node = b.local("type_node", call("ga_value_type", arg("g"), member("type")), "Type.")
    initial = b.local("initial", reference(member("initial")), "Initial value.")
    add_edge(b, made(0), type_node, REFERENCE, 0)
    add_edge(b, made(1), made(0), CONTAINMENT, 0)
    add_edge(b, made(1), initial, CONTAINMENT, 1)
    valued, _ = b.when(member("value_as"))
    add_edge(valued, made(2), made(0), REFERENCE, 0)
    add_edge(b, typed(member("block"), NodeKind.BLOCK, "a block"), made(1), CONTAINMENT, position)
    b.give(i(0))

    for operation in ("call", "return", "call_inferred", "checked_call"):
        inferred = operation in ("call_inferred", "checked_call")
        b = p.function(f"ga2_{operation}", f"Link a {operation}.", (G, NODE_, START_, INDEX_))
        callee = b.local("callee", i(0), "Called function.")
        if operation == "return":
            b.assign(callee, typed(member("function"), NodeKind.GHOST_FUNCTION, "a ghost function"))
        else:
            b.assign(callee, reference(member("function")))
        add_edge(b, made(0), callee, REFERENCE, 0)
        add_edge(b, made(0), made(1), CONTAINMENT, 1)
        loop, child, at = each(b, member("arguments"), "argument_entry")
        argument = loop.local("argument", made(add(i(2), at)), "Argument.")
        add_edge(loop, made(1), argument, CONTAINMENT, at)
        if not inferred:
            if operation == "return":
                target = typed(get(child, "definition"), NodeKind.ARGUMENT_DEFINITION, "an argument definition")
            else:
                target = reference(get(child, "definition"))
            add_edge(loop, argument, target, REFERENCE, 0)
        add_edge(loop, argument, reference(get(child, "value")), CONTAINMENT, 1)
        step(loop, child, at)
        if inferred:
            push(b, INFERRED, arg("index"))
            push(b, INFERRED, callee)
        attached, _ = b.when(member("block"))
        position = attached.local("position", position_of(), "Position.")
        add_edge(attached, reference(member("block")), made(0), CONTAINMENT, position)
        b.give(i(0))


def index_edits(p):
    """Functions that change existing edges through the index."""
    b = p.function("ga_existing_edge", "Return the index of an existing edge.", (G, ("id", INT, "Edge ID.")),
                   result_intention="Index.")
    at = b.local("at", call("ga_edge_index", arg("g"), arg("id")), "Index.")
    require(b, less(i(-1), at), "Edge ", number(arg("id")), " does not exist")
    b.give(at)

    b = p.function("ga_rewrite", "Give an existing edge another position.",
                   (G, ("id", INT, "Edge ID."), ("position", INT, "Position.")))
    at = b.local("at", call("ga_existing_edge", arg("g"), arg("id")), "Index.")
    source = b.local("source", call("item", state_vector("SOURCES"), at), "Source.")
    target = b.local("target", call("item", state_vector("TARGETS"), at), "Target.")
    kind = b.local("kind", call("item", state_vector("KINDS"), at), "Kind.")
    b.do("ga_unindex", arg("g"), at)
    b.do("ga_write_edge", arg("g"), arg("id"), source, target, kind, arg("position"), i(0))
    b.give(i(0))

    b = p.function("ga_tied", "Refuse a source with tied edge positions.", (G, ("source", INT, "Source.")))
    sources = b.local("sources", state_vector("SOURCES"), "Sources.")
    positions = b.local("positions", state_vector("POSITIONS"), "Positions.")
    at = b.local("at", add(call("lower_bound", sources, arg("source")), i(1)), "Second edge.")
    end = b.local("end", call("lower_bound", sources, add(arg("source"), i(1))), "After the last edge.")
    loop = b.loop(less(at, end))
    tied, _ = loop.when(equal(call("item", positions, at), call("item", positions, sub(at, i(1)))))
    fail(tied, "Node ", number(arg("source")), " has tied edge positions")
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_from", "Return the IDs of the edges of a source, in position order.",
                   (G, ("source", INT, "Source.")), result_intention="Vector of IDs.")
    sources = b.local("sources", state_vector("SOURCES"), "Sources.")
    ids = b.local("ids", state_vector("EDGE_IDS"), "Edge IDs.")
    listing = b.local("listing", call("vector", i(0)), "Edges.")
    at = b.local("at", call("lower_bound", sources, arg("source")), "Edge.")
    end = b.local("end", call("lower_bound", sources, add(arg("source"), i(1))), "After the last edge.")
    loop = b.loop(less(at, end))
    loop.do("push", listing, call("item", ids, at))
    loop.assign(at, add(at, i(1)))
    b.give(listing)

    b = p.function("ga_position_of", "Return the position of an edge.", (G, ("id", INT, "Edge ID.")),
                   result_intention="Position.")
    at = b.local("at", call("ga_existing_edge", arg("g"), arg("id")), "Index.")
    b.give(call("item", state_vector("POSITIONS"), at))


def edits(p):
    def function(name, intention, required, optional=()):
        b = p.function(name, intention, (G, NODE_))
        check(b, arg("node"), required, optional)
        return b

    def edge_id(b):
        return b.local("edge", call("ga_int", arg("g"), member("id"), t("Edge ID"), i(INT64_MIN)), "Edge ID.")

    def edge_kind(value, b, message):
        require(b, call("json_is_int", doc(), value), message)
        kind = b.local("kind", call("json_int", doc(), value), "Kind.")
        require(b, both(less(i(0), kind), less(kind, i(3))), message)
        return kind

    b = function("ga3_edge", "Add an edge.", ("op", "source", "target", "kind", "position"))
    source = b.local("source", reference(member("source"), True), "Source.")
    target = b.local("target", reference(member("target")), "Target.")
    kind = edge_kind(member("kind"), b, "Edge kind must be containment or reference")
    position = b.local("position", position_of(), "Position.")
    b.do("ga_add_edge", arg("g"), source, target, kind, position)
    b.give(i(0))

    b = p.function("ga_drop_edge", "Delete an existing edge.", (G, ("id", INT, "Edge ID.")))
    at = b.local("at", call("ga_existing_edge", arg("g"), arg("id")), "Index.")
    b.do("delete_record", session(), call("ga_edge_table", arg("id")), call("ga_edge_key", arg("id")))
    b.do("ga_unindex", arg("g"), at)
    b.do("vector_remove", ctx(IDSET), call("lower_bound", ctx(IDSET), arg("id")))
    b.give(i(0))

    b = function("ga3_remove_edge", "Remove an edge.", ("op", "id"))
    b.do("ga_drop_edge", arg("g"), edge_id(b))
    b.give(i(0))

    b = function("ga3_update_edge", "Change an edge.", ("op", "id"), ("source", "target", "kind", "position"))
    given = b.local("given", either(member("source"), either(member("target"), either(
        member("kind"), member("position")))), "Whether a field is given.")
    require(b, given, "Edge update requires at least one field")
    edge = edge_id(b)
    at = b.local("at", call("ga_existing_edge", arg("g"), edge), "Index.")
    source = b.local("source", call("item", state_vector("SOURCES"), at), "Source.")
    target = b.local("target", call("item", state_vector("TARGETS"), at), "Target.")
    kind = b.local("kind", call("item", state_vector("KINDS"), at), "Kind.")
    position = b.local("position", call("item", state_vector("POSITIONS"), at), "Position.")
    changed, _ = b.when(member("source"))
    changed.assign(source, reference(member("source"), True))
    changed, _ = b.when(member("target"))
    changed.assign(target, reference(member("target")))
    changed, _ = b.when(member("kind"))
    message = "Invalid edge kind for source"
    require(changed, call("json_is_int", doc(), member("kind")), message)
    changed.assign(kind, call("json_int", doc(), member("kind")))
    require(b, both(less(i(0), kind), less(kind, i(3))), message)
    require(b, either(ne(source, i(0)), equal(kind, i(CONTAINMENT))), message)
    changed, _ = b.when(member("position"))
    changed.assign(position, position_of())
    taken, _ = b.when(call("ga_taken", arg("g"), source, position, edge, i(1)))
    fail(taken, "Node ", number(source), " already has an edge at position ", number(position))
    b.do("ga_unindex", arg("g"), at)
    b.do("ga_write_edge", arg("g"), edge, source, target, kind, position, i(0))
    b.give(i(0))

    b = function("ga3_move_edge", "Move an edge among those of its source.", ("op", "id", "position"))
    edge = edge_id(b)
    position = b.local("position", call("ga_int", arg("g"), member("position"), t("Edge position"),
                                        i(INT64_MIN)), "Position.")
    at = b.local("at", call("ga_existing_edge", arg("g"), edge), "Index.")
    source = b.local("source", call("item", state_vector("SOURCES"), at), "Source.")
    previous = b.local("previous", call("item", state_vector("POSITIONS"), at), "Old position.")
    b.do("ga_tied", arg("g"), source)
    listing = b.local("listing", call("ga_from", arg("g"), source), "Edges of the source.")
    index = b.local("index", i(0), "Edge.")
    loop = b.loop(less(index, call("size", listing)))
    other = loop.local("other", call("item", listing, index), "Edge ID.")
    place = loop.local("place", call("ga_position_of", arg("g"), other), "Its position.")
    earlier, _ = loop.when(both(less(position, previous),
                                both(not_(less(place, position)), less(place, previous))))
    earlier.do("ga_rewrite", arg("g"), other, add(place, i(1)))
    later, _ = loop.when(both(less(previous, position),
                              both(less(previous, place), not_(less(position, place)))))
    later.do("ga_rewrite", arg("g"), other, sub(place, i(1)))
    loop.assign(index, add(index, i(1)))
    moved, _ = b.when(ne(position, previous))
    moved.do("ga_rewrite", arg("g"), edge, position)
    b.do("release", listing)
    b.give(i(0))

    b = function("ga3_shift_edges", "Shift the positions of edges from a start.", ("op", "source", "start", "delta"))
    source = b.local("source", reference(member("source"), True), "Source.")
    start = b.local("start", call("ga_int", arg("g"), member("start"), t("Start position"), i(INT64_MIN)), "Start.")
    delta = b.local("delta", call("ga_int", arg("g"), member("delta"), t("Shift amount"), i(INT64_MIN)), "Delta.")
    require(b, delta, "Shift amount must be nonzero")
    rooted, _ = b.when(source)
    require(rooted, less(i(-1), call("ga_kind", arg("g"), source)), "Node ", number(source), " does not exist")
    b.do("ga_tied", arg("g"), source)
    listing = b.local("listing", call("ga_from", arg("g"), source), "Edges of the source.")
    positions = b.local("positions", call("vector", i(0)), "Positions of the edges.")
    total = b.local("total", call("size", listing), "Edges.")
    index = b.local("index", i(0), "Edge.")
    loop = b.loop(less(index, total))
    loop.do("push", positions, call("ga_position_of", arg("g"), call("item", listing, index)))
    loop.assign(index, add(index, i(1)))
    first = b.local("first", i(0), "First moved edge.")
    skip = b.local("skip", i(1), "Whether still before the start.")
    loop = b.loop(skip)
    inside, outside = loop.when(less(first, total))
    outside.assign(skip, i(0))
    before, after = inside.when(less(call("item", positions, first), start))
    before.assign(first, add(first, i(1)))
    after.assign(skip, i(0))
    count = b.local("count", sub(total, first), "Moved edges.")
    some, _ = b.when(count)
    low = some.local("low", call("item", positions, first), "Lowest moved position.")
    high = some.local("high", call("item", positions, sub(total, i(1))), "Highest moved position.")
    message = "Shifted edge position would overflow int64"
    negative, positive = some.when(less(delta, i(0)))
    under, _ = negative.when(less(low, sub(i(INT64_MIN), delta)))
    fail(under, message)
    over, _ = positive.when(less(sub(i(INT64_MAX), delta), high))
    fail(over, message)
    down, _ = b.when(less(delta, i(0)))
    down.assign(index, first)
    loop = down.loop(less(index, total))
    wanted = loop.local("wanted", add(call("item", positions, index), delta), "New position.")
    fixed = loop.local("fixed", i(0), "Edge that stays.")
    inner = loop.loop(less(fixed, first))
    clash, _ = inner.when(equal(call("item", positions, fixed), wanted))
    fail(clash, "Shifted edge position collides on node ", number(source))
    inner.assign(fixed, add(fixed, i(1)))
    loop.assign(index, add(index, i(1)))
    # Edges are rewritten from the end that moves away, so no two are ever tied.
    b.assign(index, i(0))
    loop = b.loop(less(index, count))
    at = loop.local("at", add(first, index), "Edge moved down.")
    rising, _ = loop.when(less(i(0), delta))
    rising.assign(at, sub(sub(total, i(1)), index))
    loop.do("ga_rewrite", arg("g"), call("item", listing, at), add(call("item", positions, at), delta))
    loop.assign(index, add(index, i(1)))
    push(b, SHIFT_SOURCE, source)
    push(b, SHIFT_COUNT, count)
    b.do("release", listing)
    b.do("release", positions)
    b.give(i(0))

    node_edits(p, function)
    metadata_edits(p, function)


def node_edits(p, function):
    b = function("ga3_remove_node", "Remove a node and its constant.", ("op", "node"))
    node = b.local("target", reference(member("node")), "Node.")
    require(b, less(i(RESERVED_NODE_ID_MAX), node), "Node ", number(node), " uses a reserved ID")
    require(b, less(i(-1), call("ga_kind", arg("g"), node)), "Node ", number(node), " does not exist")
    b.do("delete_record", session(), i(2), node)
    for table_ in (4, 5, 10):
        present, _ = b.when(less(i(-1), call("load", session(), record(), i(table_), node)))
        present.do("delete_record", session(), i(table_), node)
    b.give(i(0))

    for name, table_, described in (("remove_export", 6, "Remove export"), ("remove_import", 7, "Remove import")):
        b = function(f"ga3_{name}", f"{described} binding.", ("op", "node"))
        node = b.local("target", reference(member("node")), "Node.")
        require(b, less(i(-1), call("load", session(), record(), i(table_), node)),
                f"{described} binding for node ", number(node), " does not exist")
        b.do("delete_record", session(), i(table_), node)
        b.give(i(0))

    b = function("ga3_intention", "Change an intention.", ("op", "node", "value"))
    value = b.local("value", member("value"), "New intention.")
    require(b, equal(kind_of(value), i(STRING)), "Intention must be text")
    node = b.local("target", reference(member("node")), "Node.")
    b.do("ga_describe", arg("g"), node, text_of_node(value))
    b.give(i(0))

    b = p.function("ga_describe", "Set the intention of an existing node.",
                   (G, ("id", INT, "Node ID."), ("text", BYTES, "Intention.")))
    kind = b.local("kind", call("ga_kind", arg("g"), arg("id")), "Kind.")
    require(b, less(i(-1), kind), "Node ", number(arg("id")), " does not exist")
    active = b.local("active", call("byte", record(), i(9)), "Activation.")
    b.do("ga_write_node", arg("g"), arg("id"), kind, arg("text"), active, i(0))
    b.give(i(0))

    b = function("ga3_activation", "Activate or deactivate a node.", ("op", "node", "value"))
    message = "Activation must be 0 or 1"
    value = b.local("value", member("value"), "Activation.")
    require(b, call("json_is_int", doc(), value), message)
    active = b.local("active", call("json_int", doc(), value), "0 or 1.")
    require(b, either(equal(active, i(0)), equal(active, i(1))), message)
    node = b.local("target", reference(member("node")), "Node.")
    length = b.local("length", call("load", session(), record(), i(2), node), "Record length.")
    require(b, less(i(-1), length), "Node ", number(node), " does not exist")
    b.do("store_word", record(), i(8), mul(active, i(256)))
    b.do("put_record", session(), i(2), node, record(), length, i(0))
    b.give(i(0))

    b = function("ga3_constant", "Set a constant.", ("op", "node", "value"))
    b.do("ga_set_constant", arg("g"), reference(member("node")), member("value"))
    b.give(i(0))


def metadata_edits(p, function):
    b = p.function("ga_load_metadata", "Load the metadata record.", (G,))
    b.do("load", session(), record(), i(1), i(1))
    b.give(i(0))

    b = p.function("ga_save_metadata", "Store the metadata record.", (G,))
    b.do("put_record", session(), i(1), i(1), record(), i(40), i(0))
    b.give(i(0))

    b = function("ga3_library_id", "Set the library ID.", ("op", "value"))
    library = b.local("library", call("ga_int", arg("g"), member("value"), t("Library ID"), i(1)), "Library.")
    b.do("ga_load_metadata", arg("g"))
    b.do("set_byte", record(), i(10), i(1))
    b.do("store_word", record(), i(32), library)
    b.do("ga_save_metadata", arg("g"))
    b.give(i(0))

    b = function("ga3_entry", "Set or clear the entry function.", ("op", "node"))
    value = b.local("value", member("node"), "Entry.")
    present = b.local("present", i(0), "1 when set.")
    entry = b.local("entry", i(0), "Entry function.")
    given, _ = b.when(ne(kind_of(value), i(NULL)))
    given.assign(present, i(1))
    given.assign(entry, reference(value))
    b.do("ga_load_metadata", arg("g"))
    b.do("set_byte", record(), i(8), present)
    b.do("store_word", record(), i(16), entry)
    b.do("ga_save_metadata", arg("g"))
    b.give(i(0))

    b = function("ga3_export", "Export a function.", ("op", "node", "external_id"))
    node = b.local("target", typed(member("node"), NodeKind.FUNCTION_DEFINITION, "a function definition"),
                   "Node.")
    external = b.local("external", call("ga_int", arg("g"), member("external_id"), t("External function ID"),
                                        i(1)), "External ID.")
    b.do("ga_load_metadata", arg("g"))
    require(b, call("byte", record(), i(10)), "Set the library ID before declaring exports")
    b.do("load", session(), record(), i(2), node)
    require(b, equal(call("byte", record(), i(9)), i(1)),
            "Node ", number(node), " must be an active function definition")
    other = b.local("other", call("first_key_after", session(), i(6), i(0)), "Exported node.")
    loop = b.loop(other)
    loop.do("load", session(), record(), i(6), other)
    same = loop.local("same", both(ne(other, node), equal(call("word", record(), i(16)), external)), "Clash.")
    clash, _ = loop.when(same)
    fail(clash, "External function ID ", number(external), " is already exported")
    loop.assign(other, call("first_key_after", session(), i(6), other))
    new = b.local("new", less(call("load", session(), record(), i(6), node), i(0)), "1 when new.")
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, i(24))
    b.do("fill", buffer, i(0), i(24), i(0))
    b.do("copy_bytes", buffer, i(0), bytes_("GUBIDP01"))
    b.do("store_word", buffer, i(8), i(1))
    b.do("store_word", buffer, i(16), external)
    b.do("put_record", session(), i(6), node, buffer, i(24), new)
    b.give(i(0))

    b = function("ga3_import", "Import a library function.",
                 ("op", "node", "library_id", "external_id"), ("standard",))
    node = b.local("target", typed(member("node"), NodeKind.EXTERNAL_FUNCTION, "an external-function node"),
                   "Node.")
    require(b, less(i(RESERVED_NODE_ID_MAX), node), "Local node ID is in the reserved range")
    library = b.local("library", call("ga_int", arg("g"), member("library_id"), t("Library ID"), i(1)),
                      "Library.")
    external = b.local("external", call("ga_int", arg("g"), member("external_id"), t("External function ID"),
                                        i(1)), "Function.")
    standard = b.local("standard", i(0), "1 for a standard binding.")
    flag = b.local("flag", member("standard"), "Flag.")
    given, _ = b.when(flag)
    boolean = given.local("boolean", either(equal(kind_of(flag), i(TRUE)), equal(kind_of(flag), i(FALSE))),
                          "Whether it is Boolean.")
    require(given, boolean, "Standard binding flag must be Boolean")
    given.assign(standard, equal(kind_of(flag), i(TRUE)))
    b.do("ga_language_known", arg("g"))
    bundled, _ = b.when(standard)
    key = bundled.local("key", join(number(library), ":", number(external)), "Table key.", BYTES)
    require(bundled, table("standard", key), "Unknown standard library function ", key)
    require(b, less(call("load", session(), record(), i(7), node), i(0)),
            "Node ", number(node), " already has a library binding")
    b.do("ga_write_import", arg("g"), node, library, external,
         call("json_int", ctx(TABLES), table("bundle")), standard)
    b.give(i(0))


def signature_edits(p):
    b = p.function("ga_contained", "Return the nodes of a kind that a node contains, in order.",
                   (G, ("source", INT, "Node."), ("kind", INT, "Kind.")), result_intention="Vector of IDs.")
    sources = b.local("sources", state_vector("SOURCES"), "Sources.")
    targets = b.local("targets", state_vector("TARGETS"), "Targets.")
    kinds = b.local("kinds", state_vector("KINDS"), "Kinds.")
    listing = b.local("listing", call("vector", i(0)), "Nodes.")
    at = b.local("at", call("lower_bound", sources, arg("source")), "Edge.")
    end = b.local("end", call("lower_bound", sources, add(arg("source"), i(1))), "After the last edge.")
    loop = b.loop(less(at, end))
    contains, _ = loop.when(equal(call("item", kinds, at), i(CONTAINMENT)))
    target = contains.local("target", call("item", targets, at), "Target.")
    fits, _ = contains.when(equal(call("ga_kind", arg("g"), target), arg("kind")))
    fits.do("push", listing, target)
    loop.assign(at, add(at, i(1)))
    b.give(listing)

    b = p.function("ga_definitions", "Return the definitions listed by the lists of a prototype.",
                   (G, ("prototype", INT, "Prototype."), ("listing", INT, "List kind."),
                    ("definition", INT, "Definition kind.")), result_intention="Vector of IDs.")
    owners = b.local("owners", call("ga_contained", arg("g"), arg("prototype"), arg("listing")), "Lists.")
    found = b.local("found", call("vector", i(0)), "Definitions.")
    at = b.local("at", i(0), "List.")
    loop = b.loop(less(at, call("size", owners)))
    part = loop.local("part", call("ga_contained", arg("g"), call("item", owners, at), arg("definition")),
                      "Definitions of one list.")
    index = loop.local("index", i(0), "Definition.")
    inner = loop.loop(less(index, call("size", part)))
    inner.do("push", found, call("item", part, index))
    inner.assign(index, add(index, i(1)))
    loop.do("release", part)
    loop.assign(at, add(at, i(1)))
    b.do("release", owners)
    b.give(found)

    b = p.function("ga_describe_all", "Describe definitions; a null text keeps the intention.",
                   (G, ("function", INT, "Function."), ("definitions", INT, "Definitions."),
                    ("texts", INT, "Array of texts, or 0 for one text."), ("single", INT, "The one text."),
                    ("name", BYTES, "Field name.")))
    count = b.local("count", call("size", arg("definitions")), "Definitions.")
    listed, one = b.when(arg("texts"))
    wrong = listed.local("wrong", ne(kind_of(arg("texts")), i(ARRAY)), "Whether it does not fit.")
    array, _ = listed.when(not_(wrong))
    array.assign(wrong, ne(call("json_size", doc(), arg("texts")), count))
    refused, _ = listed.when(wrong)
    fail(refused, "Function ", number(arg("function")), " has ", number(count), " ", arg("name"),
         " to describe")
    uneven, _ = one.when(ne(count, i(1)))
    fail(uneven, "Function ", number(arg("function")), " has ", number(count), " ", arg("name"),
         " to describe")
    text = b.local("text", arg("single"), "Text.")
    listed, _ = b.when(arg("texts"))
    listed.assign(text, call("json_first", doc(), arg("texts")))
    at = b.local("at", i(0), "Definition.")
    loop = b.loop(less(at, count))
    kind = loop.local("kind", kind_of(text), "Kind of the text.")
    kept = loop.local("kept", equal(kind, i(NULL)), "Whether it is kept.")
    require(loop, either(kept, equal(kind, i(STRING))), "Intention must be text")
    given, _ = loop.when(not_(kept))
    given.do("ga_describe", arg("g"), call("item", arg("definitions"), at), text_of_node(text))
    listed, _ = loop.when(arg("texts"))
    listed.assign(text, call("json_next", doc(), text))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga3_signature_intentions", "Describe the parameters and results of a function.", (G, NODE_))
    check(b, arg("node"), ("op", "function"), ("parameters", "result"))
    target = b.local("target", reference(member("function")), "Function.")
    prototypes = b.local("prototypes", call("ga_contained", arg("g"), target, k(NodeKind.FUNCTION_PROTOTYPE)),
                         "Prototypes.")
    require(b, equal(call("size", prototypes), i(1)), "Node ", number(target), " does not have exactly one prototype")
    prototype = b.local("prototype", call("item", prototypes, i(0)), "Prototype.")
    for field, listing, definition in (
            ("parameters", NodeKind.ARGUMENT_DEFINITIONS_LIST, NodeKind.ARGUMENT_DEFINITION),
            ("result", NodeKind.RETURN_DEFINITIONS_LIST, NodeKind.RETURN_DEFINITION)):
        value = b.local(f"{field}_value", member(field), "Texts.")
        given, _ = b.when(value)
        definitions = given.local("definitions", call("ga_definitions", arg("g"), prototype, k(listing),
                                                      k(definition)), "Definitions.")
        texts, single = (value, i(0)) if field == "parameters" else (i(0), value)
        given.do("ga_describe_all", arg("g"), target, definitions, texts, single, bytes_(field))
        given.do("release", definitions)
    b.do("release", prototypes)
    b.give(i(0))


EDITS = ("edge", "remove_edge", "update_edge", "move_edge", "shift_edges", "remove_node", "remove_export",
         "remove_import", "intention", "signature_intentions", "activation", "constant", "library_id", "export",
         "import", "entry")
LINKED = ("exception_type", "throw", "try", "require", "function", "try_statement", "if", "while", "for",
          "cleanup", "local_ref", "argument_ref", "assign", "local")
CALLS = ("call", "return", "call_inferred", "checked_call")
DONE = ("node", "ensure_builtins", "standard_function", "library_function", "replace_body")


def final_checks(p):
    b = p.function("ga_scope_function", "Require the standard function that a scope field names.",
                   (G, ("node", INT, "Operation."), ("field", TEXT, "Field."), ("label", TEXT, "Scope."),
                    ("library", INT, "Library."), ("external", INT, "Function.")))
    target = b.local("target", call("ga_typed", arg("g"), call("ga_get", arg("g"), arg("node"), arg("field")),
                                    k(NodeKind.EXTERNAL_FUNCTION), t("an external-function node")), "Node.")
    bound = b.local("bound", less(i(-1), call("load", session(), record(), i(7), target)), "Whether imported.")
    present, _ = b.when(bound)
    source = present.local("source", equal(call("byte", record(), i(8)), i(1)), "Standard binding.")
    same = present.local("same", both(equal(call("word", record(), i(16)), arg("library")),
                                      equal(call("word", record(), i(24)), arg("external"))), "Same function.")
    present.assign(bound, both(source, same))
    require(b, bound, call("bytes_of", arg("label")), " ", call("bytes_of", arg("field")),
            " requires standard function ", number(arg("library")), ":", number(arg("external")))
    b.give(i(0))

    b = p.function("ga_scopes", "Check the functions named by scope builders.", (G,))
    at = b.local("at", i(0), "Operation.")
    loop = b.loop(less(at, size(ORIGINALS)))
    operation = loop.local("operation", item(ORIGINALS, at), "Operation.")
    name = loop.local("name", bytes_(""), "Its name.", BYTES)
    obj, _ = loop.when(equal(kind_of(operation), i(OBJECT)))
    value = obj.local("value", get(operation, "op"), "Name.")
    named, _ = obj.when(value)
    string, _ = named.when(equal(kind_of(value), i(STRING)))
    string.assign(name, text_of_node(value))
    files, _ = loop.when(call("equals", name, bytes_("file_scope")))
    for field, external in (("open", 1), ("close", 2)):
        files.do("ga_scope_function", arg("g"), operation, t(field), t("File scope"), i(6), i(external))
    buffers, _ = loop.when(call("equals", name, bytes_("buffer_scope")))
    numeric, other = buffers.when(call("equals", text_of_node(get(operation, "family")), bytes_("numeric")))
    for block, library, externals in ((numeric, 5, (1, 7)), (other, 6, (10, 17))):
        for field, external in zip(("allocate", "free"), externals):
            block.do("ga_scope_function", arg("g"), operation, t(field), t("Buffer scope"), i(library),
                     i(external))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_positions_distinct", "Refuse a node whose edges share a position.",
                   (G, ("source", INT, "Node.")))
    sources = b.local("sources", state_vector("SOURCES"), "Sources.")
    positions = b.local("positions", state_vector("POSITIONS"), "Positions.")
    at = b.local("at", add(call("lower_bound", sources, arg("source")), i(1)), "Second edge.")
    end = b.local("end", call("lower_bound", sources, add(arg("source"), i(1))), "After the last edge.")
    loop = b.loop(less(at, end))
    tied, _ = loop.when(equal(call("item", positions, at), call("item", positions, sub(at, i(1)))))
    fail(tied, "Node ", number(arg("source")), " has ambiguous edge positions")
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_parameters", "Return the parameter definitions of a called function.",
                   (G, ("function", INT, "Function.")), result_intention="Vector of IDs.")
    kind = b.local("kind", call("ga_kind", arg("g"), arg("function")), "Kind.")
    backed = b.local("backed", either(equal(kind, k(NodeKind.FUNCTION_DEFINITION)), either(
        equal(kind, k(NodeKind.EXTERNAL_FUNCTION)), equal(kind, k(NodeKind.GHOST_FUNCTION)))), "Has a prototype.")
    require(b, backed, "Node ", number(arg("function")), " is not a prototype-backed function")
    b.do("ga_positions_distinct", arg("g"), arg("function"))
    prototypes = b.local("prototypes", call("ga_contained", arg("g"), arg("function"),
                                            k(NodeKind.FUNCTION_PROTOTYPE)), "Prototypes.")
    require(b, equal(call("size", prototypes), i(1)),
            "Function ", number(arg("function")), " must have exactly one prototype")
    prototype = b.local("prototype", call("item", prototypes, i(0)), "Prototype.")
    b.do("ga_positions_distinct", arg("g"), prototype)
    lists = b.local("lists", call("ga_contained", arg("g"), prototype, k(NodeKind.ARGUMENT_DEFINITIONS_LIST)),
                    "Argument lists.")
    require(b, equal(call("size", lists), i(1)),
            "Prototype ", number(prototype), " must have exactly one argument definitions list")
    listing = b.local("listing", call("item", lists, i(0)), "Argument list.")
    b.do("ga_positions_distinct", arg("g"), listing)
    found = b.local("found", call("ga_contained", arg("g"), listing, k(NodeKind.ARGUMENT_DEFINITION)),
                    "Definitions.")
    entries = b.local("entries", call("ga_from", arg("g"), listing), "All edges of the list.")
    require(b, equal(call("size", found), call("size", entries)),
            "Argument definitions list ", number(listing), " has invalid entries")
    seen = b.local("seen", call("vector", i(0)), "Definitions seen.")
    at = b.local("at", i(0), "Definition.")
    loop = b.loop(less(at, call("size", found)))
    fresh = loop.local("fresh", call("add_sorted", seen, call("item", found, at)), "Whether new.")
    require(loop, fresh, "Argument definitions list ", number(listing), " has duplicate definitions")
    loop.assign(at, add(at, i(1)))
    b.do("release", prototypes)
    b.do("release", lists)
    b.do("release", entries)
    b.do("release", seen)
    b.give(found)

    b = p.function("ga_inferred", "Bind the arguments of inferred calls to the parameters.", (G,))
    pair = b.local("pair", i(0), "Call.")
    loop = b.loop(less(pair, size(INFERRED)))
    index = loop.local("index", item(INFERRED, pair), "Operation.")
    start = loop.local("start", item(START, index), "First node of the call.")
    definitions = loop.local("definitions", call("ga_parameters", arg("g"), item(INFERRED, add(pair, i(1)))),
                             "Parameters.")
    arguments = loop.local("arguments", call("json_size", doc(), get(item(OPS, index), "arguments")),
                           "Arguments.")
    count = loop.local("count", call("size", definitions), "Parameters.")
    wrong, _ = loop.when(ne(count, arguments))
    fail(wrong, "Call ", number(item(CREATED, start)), " has an incorrect argument count: expected ",
         number(count), ", got ", number(arguments))
    at = loop.local("at", i(0), "Argument.")
    inner = loop.loop(less(at, count))
    inner.do("ga_add_edge", arg("g"), item(CREATED, add(start, add(i(2), at))), call("item", definitions, at),
             i(REFERENCE), i(0))
    inner.assign(at, add(at, i(1)))
    loop.do("release", definitions)
    loop.assign(pair, add(pair, i(2)))
    b.give(i(0))


def dispatcher(p):
    b = p.function("ga_pass2", "Add the edges of one operation, or apply its edit.",
                   (G, NODE_, START_, INDEX_))
    name = b.local("name", text_of_node(get(arg("node"), "op")), "Operation.", BYTES)
    known = b.local("known", i(0), "Whether it is known.")
    for names, call_arguments in ((LINKED, lambda op: (f"ga2_{op}", arg("g"), arg("node"), arg("start"))),
                                  (CALLS, lambda op: (f"ga2_{op}", arg("g"), arg("node"), arg("start"),
                                                      arg("index"))),
                                  (EDITS, lambda op: (f"ga3_{op}", arg("g"), arg("node"))),
                                  (DONE, None)):
        for operation in names:
            chosen, _ = b.when(call("equals", name, bytes_(operation)))
            chosen.assign(known, i(1))
            if call_arguments:
                chosen.do(*call_arguments(operation))
    unknown, _ = b.when(not_(known))
    fail(unknown, "Unknown graph operation '", name, "'")
    b.give(i(0))


def second_pass_functions(p):
    helpers(p)
    constants(p)
    ordinary_pass(p)
    index_edits(p)
    edits(p)
    signature_edits(p)
    final_checks(p)
    dispatcher(p)
