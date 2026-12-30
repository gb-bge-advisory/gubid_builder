"""Sugar expansion of `gubid graph-apply`: inline expressions and builder operations.

Mirrors `gubid.helper`: every authored operation becomes a list of plain
operations, in the same order, so that node and edge IDs match the Python tools.
"""

from gubid.helper import _OPERANDS
from gubid.spec import BUILTINS, NodeKind
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, sub, t
from scripts.graph_apply_common import (ARRAY, G, IDSET, INDEX, INLINE, NODE_, NUMBER, OBJECT, ORIGIN, OPS,
                                        STRING, TABLES, both, bytes_, copy_node, ctx, doc, either, fail, get,
                                        join, kind_of, ne, new_int, new_string, not_, number, push, put_ctx,
                                        put_member, refuse_if, require, size, text_of_node)


def check(b, node, required, optional=()):
    """Require an operation object with these members."""
    missing = bytes_("")
    for name in required:
        missing = call("ga_missing", arg("g"), node, t(name), missing)
    allowed = f"(required: {', '.join(required)}"
    allowed += f"; optional: {', '.join(optional)})" if optional else ")"
    b.do("ga_fields", arg("g"), node, t(" " + " ".join((*required, *optional)) + " "), missing, t(allowed))


def table(*names):
    """A node of the constant tables, reached through member names."""
    result = call("json_root", ctx(TABLES))
    for name in names:
        result = call("json_find", ctx(TABLES), result, bytes_(name) if isinstance(name, str) else name)
    return result


def new_op(b, variable, operation):
    return b.local(variable, call("ga_op", arg("g"), t(operation)), "New operation.")


def members(b, obj, **values):
    for name, value in values.items():
        put_member(b, obj, name.rstrip("_"), value)


def copy_members(b, source, target, *names):
    """Copy the members that are present, under the same names."""
    for name in names:
        b.do("ga_move", arg("g"), source, t(name), target, t(name))


def literal(text):
    return new_string(bytes_(text))


def builtin(name):
    return call("ga_builtin", arg("g"), name)


def emit(b, operation):
    b.do("ga_emit", arg("g"), operation)


def helpers(p):
    b = p.function("ga_op", "Create an operation object.", (G, ("name", TEXT, "Operation name.")),
                   result_intention="Node.")
    made = b.local("made", call("json_new", doc(), i(OBJECT)), "Operation.")
    put_member(b, made, "op", new_string(call("bytes_of", arg("name"))))
    b.give(made)

    b = p.function("ga_move", "Copy a member to another object when it is present.",
                   (G, ("source", INT, "Object read."), ("name", TEXT, "Member read."),
                    ("target", INT, "Object written."), ("renamed", TEXT, "Member written.")))
    member = b.local("member", call("ga_get", arg("g"), arg("source"), arg("name")), "Member.")
    present, _ = b.when(member)
    present.do("ga_put", arg("g"), arg("target"), arg("renamed"), copy_node(member))
    b.give(i(0))

    b = p.function("ga_emit", "Append an expanded operation.", (G, NODE_))
    push(b, OPS, arg("node"))
    push(b, ORIGIN, sub(ctx(INDEX), i(1)))
    b.give(i(0))

    b = p.function("ga_builtin", "Return the ID of a named built-in.", (G, ("name", BYTES, "Name.")),
                   result_intention="Node ID.")
    found = b.local("found", table("ids", arg("name")), "Entry.")
    require(b, found, "Unknown built-in ", arg("name"))
    b.give(call("json_int", ctx(TABLES), found))

    b = p.function("ga_fact", "Return the facts of a reserved ID.", (G, ("id", INT, "Node ID.")),
                   result_intention="Node of the tables, or 0.")
    b.give(table("builtins", call("bytes_of", call("format", arg("id")))))

    b = p.function("ga_fact_word", "Return a fact of a reserved ID.",
                   (G, ("fact", INT, "Facts node."), ("name", TEXT, "Fact.")), result_intention="Value.")
    b.give(call("json_int", ctx(TABLES), call("json_find", ctx(TABLES), arg("fact"),
                                              call("bytes_of", arg("name")))))

    b = p.function("ga_used", "Say whether a string value of the document equals some bytes.",
                   (G, ("value", BYTES, "Bytes.")), result_intention="1 when used.")
    total = b.local("total", call("word", doc(), i(8)), "Nodes of the document.")
    at = b.local("at", i(1), "Node.")
    loop = b.loop(less(at, total))
    string, _ = loop.when(equal(kind_of(at), i(STRING)))
    found, _ = string.when(call("json_equal", doc(), call("json_field", doc(), at, i(7)),
                                call("json_field", doc(), at, i(8)), arg("value")))
    found.give(i(1))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_internal", "Return a new internal alias.",
                   (G, ("scope", BYTES, "Builder."), ("label", TEXT, "Role.")), result=BYTES,
                   result_intention="The alias.")
    alias = b.local("alias", join("__gubid_", arg("scope"), "_", call("bytes_of", arg("label"))), "Alias.",
                    BYTES)
    loop = b.loop(call("ga_used", arg("g"), alias))
    loop.assign(alias, join(alias, "_"))
    b.give(alias)

    b = p.function("ga_sub", "Return a detached node for an operand of an inline expression.", (G, NODE_),
                   result_intention="Node.")
    obj, other = b.when(equal(kind_of(arg("node")), i(OBJECT)))
    obj.give(call("ga_expr", arg("g"), arg("node")))
    other.give(copy_node(arg("node")))
    b.give(i(0))

    b = p.function("ga_operand", "Replace an inline expression member by the alias of its operations.",
                   (G, NODE_, ("name", TEXT, "Member name.")))
    member = b.local("member", call("ga_get", arg("g"), arg("node"), arg("name")), "Member.")
    present, _ = b.when(member)
    obj, _ = present.when(equal(kind_of(member), i(OBJECT)))
    obj.do("ga_put", arg("g"), arg("node"), arg("name"), call("ga_expr", arg("g"), member))
    b.give(i(0))

    b = p.function("ga_operands", "Replace the inline expressions of the items of a list.",
                   (G, NODE_, ("name", TEXT, "List member.")))
    listing = b.local("listing", call("ga_get", arg("g"), arg("node"), arg("name")), "List.")
    present, _ = b.when(listing)
    array, _ = present.when(equal(kind_of(listing), i(ARRAY)))
    child = array.local("child", call("json_first", doc(), listing), "Item.")
    loop = array.loop(child)
    loop.do("ga_operand", arg("g"), child, t("value"))
    loop.assign(child, call("json_next", doc(), child))
    b.give(i(0))


def inline_expression(p):
    b = p.function("ga_inline_keys", "List the keys of an inline expression, sorted.", (G, NODE_), result=BYTES,
                   result_intention="The quoted keys separated by commas.")
    keys = b.local("keys", call("ga_other_names", arg("g"), arg("node"), t(" ")), "Keys.", BYTES)
    some, _ = b.when(call("length", keys))
    some.give(call("slice", keys, i(2), sub(call("length", keys), i(2))))
    b.give(keys)

    b = p.function("ga_expr", "Expand an inline expression into operations.", (G, NODE_),
                   result_intention="Alias string node of its value.")
    put_ctx(b, INLINE, add(ctx(INLINE), i(1)))
    alias = b.local("alias", join("__gubid_inline_", ("number", ctx(INLINE))), "Alias.", BYTES)
    count = b.local("count", call("json_size", doc(), arg("node")), "Members.")
    first = b.local("inner", call("json_first", doc(), arg("node")), "First member.")
    key = b.local("key", bytes_(""), "Only key.", BYTES)
    single, _ = b.when(equal(count, i(1)))
    single.assign(key, call("json_key", doc(), first))
    known = b.local("known", i(0), "Whether the expression is known.")
    for name, operation, field, kind, expected, what in (
            ("int", "node", "value", NodeKind.INTEGER_CONSTANT, NUMBER, "number"),
            ("text", "node", "value", NodeKind.TEXT_CONSTANT, STRING, "string"),
            ("var", "local_ref", "variable", None, None, None),
            ("arg", "argument_ref", "definition", None, None, None)):
        chosen, _ = b.when(call("equals", key, bytes_(name)))
        if kind is not None:
            fits = chosen.local("fits", equal(kind_of(first), i(expected)), "Whether the value fits.")
            if expected == NUMBER:
                number_, _ = chosen.when(fits)
                number_.assign(fits, call("json_is_int", doc(), first))
            require(chosen, fits, f"Inline '{name}' needs a {what}")
        made = new_op(chosen, "made", operation)
        members(chosen, made, as_=new_string(alias), **{field: copy_node(first)})
        if kind is not None:
            members(chosen, made, kind=new_int(i(int(kind))))
        chosen.do("ga_sugar", arg("g"), made)
        chosen.assign(known, i(1))

    binary, _ = b.when(both(equal(count, i(1)), table("binary", key)))
    pair = binary.local("pair", equal(kind_of(first), i(ARRAY)), "Whether two operands are given.")
    listed, _ = binary.when(pair)
    listed.assign(pair, equal(call("json_size", doc(), first), i(2)))
    require(binary, pair, "Inline '", key, "' needs a list of two operands")
    item_ = binary.local("item", call("json_first", doc(), first), "Left operand.")
    left = binary.local("left", call("ga_sub", arg("g"), item_), "Left alias.")
    right = binary.local("right", call("ga_sub", arg("g"), call("json_next", doc(), item_)), "Right alias.")
    binary.do("ga_ensure", arg("g"), builtin(join(key, "_int64")))
    made = new_op(binary, "made", "binary")
    members(binary, made, as_=new_string(alias), operator=new_string(key), left=left, right=right)
    binary.do("ga_sugar", arg("g"), made)
    binary.assign(known, i(1))

    unary, _ = b.when(both(equal(count, i(1)), table("unary", key)))
    operand = unary.local("operand", call("ga_sub", arg("g"), first), "Operand alias.")
    unary.do("ga_ensure", arg("g"), builtin(join(key, "_int64")))
    made = new_op(unary, "made", "unary")
    members(unary, made, as_=new_string(alias), operator=new_string(key), value=operand)
    unary.do("ga_sugar", arg("g"), made)
    unary.assign(known, i(1))

    calls, _ = b.when(equal(count, i(2)))
    values = calls.local("values", get(arg("node"), "args"), "Argument expressions.")
    listed, _ = calls.when(values)
    array, _ = listed.when(equal(kind_of(values), i(ARRAY)))
    for member, operation in (("call", "call_inferred"), ("checked_call", "checked_call")):
        function = array.local("function", get(arg("node"), member), "Called function.")
        chosen, _ = array.when(function)
        arguments = chosen.local("arguments", call("json_new", doc(), i(ARRAY)), "Arguments.")
        child = chosen.local("child", call("json_first", doc(), values), "Item.")
        loop = chosen.loop(child)
        entry = loop.local("entry", call("json_new", doc(), i(OBJECT)), "Argument.")
        members(loop, entry, value=call("ga_sub", arg("g"), child))
        loop.do("json_append", doc(), arguments, entry)
        loop.assign(child, call("json_next", doc(), child))
        made = new_op(chosen, "made", operation)
        members(chosen, made, as_=new_string(alias), function=copy_node(function), arguments=arguments)
        chosen.do("ga_sugar", arg("g"), made)
        chosen.assign(known, i(1))
    unknown_keys, _ = b.when(not_(known))
    fail(unknown_keys, "Unknown inline expression with keys ",
         call("ga_inline_keys", arg("g"), arg("node")))
    b.give(new_string(alias))

    b = p.function("ga_ensure", "Emit ensure_builtins for one ID.", (G, ("id", INT, "Built-in ID.")))
    listing = b.local("listing", call("json_new", doc(), i(ARRAY)), "IDs.")
    b.do("json_append", doc(), listing, new_int(arg("id")))
    made = new_op(b, "made", "ensure_builtins")
    members(b, made, ids=listing)
    b.do("ga_sugar", arg("g"), made)
    b.give(i(0))


def flatten(p):
    b = p.function("ga_flatten", "Expand the inline expressions of one operation, then the operation.",
                   (G, NODE_))
    name = b.local("name", get(arg("node"), "op"), "Operation name.")
    plain = b.local("plain", equal(name, i(0)), "Whether it is passed on unchanged.")
    named, _ = b.when(name)
    named.assign(plain, ne(kind_of(name), i(STRING)))
    skip, work = b.when(plain)
    skip.do("ga_sugar", arg("g"), arg("node"))
    opname = work.local("opname", text_of_node(name), "Name.", BYTES)
    for operation, fields in _OPERANDS.items():
        chosen, _ = work.when(call("equals", opname, bytes_(operation)))
        for field in fields:
            chosen.do("ga_operand", arg("g"), arg("node"), t(field))
    for operations, field in ((("call", "call_inferred", "checked_call"), "arguments"), (("try",), "catches")):
        for operation in operations:
            chosen, _ = work.when(call("equals", opname, bytes_(operation)))
            chosen.do("ga_operands", arg("g"), arg("node"), t(field))
    chosen, _ = work.when(call("equals", opname, bytes_("aggregate_value")))
    values = chosen.local("values", get(arg("node"), "values"), "Values.")
    present, _ = chosen.when(values)
    array, _ = present.when(equal(kind_of(values), i(ARRAY)))
    made = array.local("made", call("json_new", doc(), i(ARRAY)), "New values.")
    child = array.local("child", call("json_first", doc(), values), "Item.")
    loop = array.loop(child)
    loop.do("json_append", doc(), made, call("ga_sub", arg("g"), child))
    loop.assign(child, call("json_next", doc(), child))
    put_member(array, arg("node"), "values", made)
    work.do("ga_sugar", arg("g"), arg("node"))
    b.give(i(0))


def sugar(p):
    b = p.function("ga_sugar", "Expand one builder operation and append the result.", (G, NODE_))
    name = b.local("name", get(arg("node"), "op"), "Operation name.")
    opname = b.local("opname", bytes_(""), "Name.", BYTES)
    named, _ = b.when(name)
    string, _ = named.when(equal(kind_of(name), i(STRING)))
    string.assign(opname, text_of_node(name))
    done = b.local("done", i(0), "Whether the operation has been replaced.")

    def builder(function, *names):
        for operation in names:
            chosen, _ = b.when(call("equals", opname, bytes_(operation)))
            chosen.do(function, arg("g"), arg("node"))
            chosen.assign(done, i(1))

    builder("ga_sugar_binding", "standard_function", "library_function")
    chosen, _ = b.when(call("equals", opname, bytes_("try_statement")))
    chosen.do("ga_sugar_try", arg("g"), arg("node"))
    builder("ga_sugar_buffer_scope", "buffer_scope")
    builder("ga_sugar_file_scope", "file_scope")
    builder("ga_sugar_aggregate_type", "aggregate_type")
    builder("ga_sugar_aggregate_value", "aggregate_value")
    for operation in ("variant_type", "variant_value", "match"):
        builder(f"ga_sugar_{operation}", operation)
    builder("ga_sugar_present", "optional_file_present")
    builder("ga_sugar_optional", "optional_file_get")
    builder("ga_sugar_get", "aggregate_get")
    builder("ga_sugar_set", "aggregate_set")
    builder("ga_sugar_return", "return")
    builder("ga_sugar_unary", "unary")
    builder("ga_sugar_binary", "binary")
    plain, _ = b.when(not_(done))
    emit(plain, arg("node"))
    b.give(i(0))


def builder_function(p, name, intention):
    return p.function(name, intention, (G, NODE_))


def sugar_bindings(p):
    b = builder_function(p, "ga_sugar_binding", "Separate the signature intentions of a binding.")
    op = arg("node")
    origin, other = b.when(call("equals", text_of_node(get(op, "op")), bytes_("library_function")))
    check(origin, op, ("op", "as", "external_id", "manifest"), ("intention", "parameters", "result"))
    check(other, op, ("op", "as", "external_id", "library_id"), ("intention", "parameters", "result"))
    signature = new_op(b, "signature", "signature_intentions")
    any_ = b.local("any", i(0), "Whether a signature is described.")
    for field in ("parameters", "result"):
        member = b.local("member", get(op, field), "Signature member.")
        present, _ = b.when(member)
        put_member(present, signature, field, copy_node(member))
        present.do("json_remove", doc(), op, member)
        present.assign(any_, i(1))
    emit(b, op)
    some, _ = b.when(any_)
    put_member(some, signature, "function", copy_node(get(op, "as")))
    emit(some, signature)
    b.give(i(0))

    b = builder_function(p, "ga_sugar_try", "Ensure the built-ins of a try statement and its empty finally.")
    ids = b.local("ids", call("json_new", doc(), i(ARRAY)), "Built-in IDs.")
    b.do("json_append", doc(), ids, new_int(i(BUILTINS["try_statement"])))
    catches = b.local("catches", get(op, "catches"), "Catches.")
    present, _ = b.when(catches)
    array, _ = present.when(equal(kind_of(catches), i(ARRAY)))
    child = array.local("child", call("json_first", doc(), catches), "Clause.")
    loop = array.loop(child)
    kind = loop.local("type", get(child, "type"), "Exception type.")
    typed, _ = loop.when(kind)
    integer, _ = typed.when(call("json_is_int", doc(), kind))
    value = integer.local("value", call("json_int", doc(), kind), "ID.")
    fact = integer.local("fact", call("ga_fact", arg("g"), value), "Facts.")
    known, _ = integer.when(fact)
    caught, _ = known.when(equal(call("ga_fact_word", arg("g"), fact, t("k")), i(int(NodeKind.EXCEPTION_TYPE))))
    caught.do("json_append", doc(), ids, new_int(value))
    loop.assign(child, call("json_next", doc(), child))
    ensure = new_op(b, "ensure", "ensure_builtins")
    members(b, ensure, ids=ids)
    emit(b, ensure)
    missing, _ = b.when(not_(get(op, "finally")))
    empty = missing.local("empty", call("ga_internal", arg("g"), bytes_("try"), t("finally")), "Alias.", BYTES)
    block = new_op(missing, "block", "node")
    members(missing, block, as_=new_string(empty), kind=new_int(i(int(NodeKind.BLOCK))))
    emit(missing, block)
    put_member(missing, op, "finally", new_string(empty))
    b.give(i(0))


def _internal(b, scope, label):
    return b.local(label, call("ga_internal", arg("g"), bytes_(scope), t(label)), "Internal alias.", BYTES)


def _block(b, alias):
    made = new_op(b, "block", "node")
    members(b, made, as_=new_string(alias), kind=new_int(i(int(NodeKind.BLOCK))))
    emit(b, made)


def _single(value):
    return call("ga_single", arg("g"), value)


def sugar_scopes(p):
    op = arg("node")
    b = p.function("ga_single", "Return an argument list holding one value.", (G, ("value", INT, "Node.")),
                   result_intention="Array node.")
    listing = b.local("listing", call("json_new", doc(), i(ARRAY)), "Arguments.")
    entry = b.local("entry", call("json_new", doc(), i(OBJECT)), "Argument.")
    put_member(b, entry, "value", arg("value"))
    b.do("json_append", doc(), listing, entry)
    b.give(listing)

    for scope in ("buffer_scope", "file_scope"):
        is_file = scope == "file_scope"
        b = builder_function(p, f"ga_sugar_{scope}", "Expand a scope that releases its resource.")
        type_id = b.local("type_id", i(BUILTINS["positioned_file_handle_type"]), "Handle type.")
        if is_file:
            check(b, op, ("op", "as", "resource_as", "value_as", "open", "close", "path", "mode", "body",
                          "block", "position"), ("intention",))
            acquire, release_function = "open", "close"
        else:
            check(b, op, ("op", "as", "resource_as", "value_as", "family", "allocate", "free", "length",
                          "body", "block", "position"), ("intention",))
            family = b.local("family", text_of_node(get(op, "family")), "Family.", BYTES)
            numeric, other = b.when(call("equals", family, bytes_("numeric")))
            numeric.assign(type_id, i(BUILTINS["numeric_buffer_handle_type"]))
            other.assign(type_id, i(BUILTINS["byte_buffer_handle_type"]))
            require(other, call("equals", family, bytes_("bytes")),
                    "Buffer scope family must be numeric or bytes")
            acquire, release_function = "allocate", "free"
        names = {label: _internal(b, scope, label) for label in
                 ("body", "empty", "final", "allocate", "owner", "owner_value", "inner", "release")}
        ids = b.local("ids", call("json_new", doc(), i(ARRAY)), "Built-in IDs.")
        b.do("json_append", doc(), ids, new_int(type_id))
        b.do("json_append", doc(), ids, new_int(i(BUILTINS["scoped_cleanup"])))
        ensure = new_op(b, "ensure", "ensure_builtins")
        members(b, ensure, ids=ids)
        emit(b, ensure)
        for label in ("body", "empty", "final"):
            _block(b, names[label])
        if is_file:
            arguments = b.local("arguments", _single(copy_node(get(op, "path"))), "Arguments.")
            entry = b.local("mode_entry", call("json_new", doc(), i(OBJECT)), "Argument.")
            put_member(b, entry, "value", copy_node(get(op, "mode")))
            b.do("json_append", doc(), arguments, entry)
        else:
            arguments = b.local("arguments", _single(copy_node(get(op, "length"))), "Arguments.")
        made = new_op(b, "acquire", "checked_call")
        members(b, made, as_=new_string(names["allocate"]), function=copy_node(get(op, acquire)),
                arguments=arguments)
        emit(b, made)
        made = new_op(b, "owned", "local")
        members(b, made, as_=new_string(names["owner"]), value_as=new_string(names["owner_value"]),
                type=new_int(type_id), initial=new_string(names["allocate"]), block=new_string(names["body"]),
                position=new_int(i(0)), intention=literal("Original handle of the scope, kept to release it."))
        emit(b, made)
        made = new_op(b, "used", "local")
        members(b, made, as_=copy_node(get(op, "resource_as")), value_as=copy_node(get(op, "value_as")),
                type=new_int(type_id), initial=new_string(names["owner_value"]),
                block=new_string(names["body"]), position=new_int(i(1)),
                intention=literal("Handle that the scope body uses."))
        emit(b, made)
        made = new_op(b, "released", "checked_call")
        members(b, made, as_=new_string(names["release"]), function=copy_node(get(op, release_function)),
                arguments=_single(new_string(names["owner_value"])), block=new_string(names["final"]),
                position=new_int(i(0)))
        emit(b, made)
        made = new_op(b, "inner_cleanup", "cleanup")
        members(b, made, as_=new_string(names["inner"]), body=copy_node(get(op, "body")),
                finally_=new_string(names["final"]), block=new_string(names["body"]), position=new_int(i(2)))
        emit(b, made)
        made = new_op(b, "outer_cleanup", "cleanup")
        members(b, made, as_=copy_node(get(op, "as")), body=new_string(names["body"]),
                finally_=new_string(names["empty"]), block=copy_node(get(op, "block")),
                position=copy_node(get(op, "position")))
        copy_members(b, op, made, "intention")
        emit(b, made)
        b.give(i(0))


def _edge(b, source, target, kind, position):
    made = new_op(b, "edge", "edge")
    members(b, made, source=source, target=target, kind=new_int(i(kind)), position=new_int(position))
    emit(b, made)


def sugar_values(p):
    op = arg("node")
    for is_type in (True, False):
        name = "type" if is_type else "value"
        b = builder_function(p, f"ga_sugar_aggregate_{name}", f"Expand an aggregate {name}.")
        check(b, op, ("op", "as", "fields") if is_type else ("op", "as", "type", "values"), ("intention",))
        items = b.local("items", get(op, "fields" if is_type else "values"), "Items.")
        require(b, equal(kind_of(items), i(ARRAY)), "Aggregate fields or values must be a list")
        made = new_op(b, "made", "node")
        members(b, made, as_=copy_node(get(op, "as")),
                kind=new_int(i(int(NodeKind.AGGREGATE_TYPE if is_type else NodeKind.AGGREGATE_VALUE))))
        copy_members(b, op, made, "intention")
        emit(b, made)
        if not is_type:
            _edge(b, copy_node(get(op, "as")), copy_node(get(op, "type")), 2, i(0))
        child = b.local("child", call("json_first", doc(), items), "Item.")
        at = b.local("at", i(0), "Index.")
        if is_type:
            # Named fields are created first, as the Python expansion does.
            loop = b.loop(child)
            named, _ = loop.when(equal(kind_of(child), i(OBJECT)))
            check(named, child, ("as", "name", "type"), ("intention",))
            field = new_op(named, "field", "node")
            members(named, field, as_=copy_node(get(child, "as")), kind=new_int(i(int(NodeKind.RECORD_FIELD))),
                    value=copy_node(get(child, "name")))
            copy_members(named, child, field, "intention")
            emit(named, field)
            _edge(named, copy_node(get(child, "as")), copy_node(get(child, "type")), 2, i(0))
            loop.assign(child, call("json_next", doc(), child))
            b.assign(child, call("json_first", doc(), items))
        loop = b.loop(child)
        if is_type:
            named, plain = loop.when(equal(kind_of(child), i(OBJECT)))
            _edge(named, copy_node(get(op, "as")), copy_node(get(child, "as")), 2, at)
            _edge(plain, copy_node(get(op, "as")), copy_node(child), 2, at)
        else:
            _edge(loop, copy_node(get(op, "as")), copy_node(child), 1, add(at, i(1)))
        loop.assign(at, add(at, i(1)))
        loop.assign(child, call("json_next", doc(), child))
        b.give(i(0))

    for function, operation, operands in (
            ("ga_sugar_present", "optional_file_present", ("value",)),
            ("ga_sugar_optional", "optional_file_get", ("value",)),
            ("ga_sugar_get", "aggregate_get", ("value", "index")),
            ("ga_sugar_set", "aggregate_set", ("value", "index", "field"))):
        b = builder_function(p, function, f"Expand {operation.replace('_', ' ')}.")
        check(b, op, ("op", "as", *operands), ("intention", "arguments_as"))
        arguments = b.local("arguments", call("json_new", doc(), i(ARRAY)), "Arguments.")
        for operand in operands:
            entry = b.local("entry", call("json_new", doc(), i(OBJECT)), "Argument.")
            members(b, entry, definition=new_int(i(BUILTINS[f"{operation}_{operand}_argument"])),
                    value=copy_node(get(op, operand)))
            b.do("json_append", doc(), arguments, entry)
        made = new_op(b, "made", "call")
        members(b, made, as_=copy_node(get(op, "as")), function=new_int(i(BUILTINS[operation])),
                arguments=arguments)
        copy_members(b, op, made, "intention", "arguments_as")
        emit(b, made)
        b.give(i(0))


def _variant_items(b, name, field):
    """Require a nonempty list of objects and return it."""
    op = arg("node")
    items = b.local("items", get(op, field), "Items.")
    message = f"{name} {field} must be a nonempty list of objects"
    require(b, equal(kind_of(items), i(ARRAY)), message)
    child = b.local("child", call("json_first", doc(), items), "Item.")
    require(b, child, message)
    loop = b.loop(child)
    require(loop, equal(kind_of(child), i(OBJECT)), message)
    loop.assign(child, call("json_next", doc(), child))
    b.assign(child, call("json_first", doc(), items))
    return child


def _plain_node(b, variable, alias, kind, source=None):
    made = new_op(b, variable, "node")
    members(b, made, as_=alias, kind=new_int(i(int(kind))))
    if source is not None:
        copy_members(b, source, made, "intention")
    return made


def sugar_variants(p):
    op = arg("node")

    def alias():
        return copy_node(get(op, "as"))

    b = builder_function(p, "ga_sugar_variant_type", "Expand a variant type and its cases.")
    check(b, op, ("op", "as", "cases"), ("intention",))
    emit(b, _plain_node(b, "made", alias(), NodeKind.VARIANT_TYPE, op))
    child = _variant_items(b, "variant_type", "cases")
    at = b.local("at", i(0), "Index.")
    loop = b.loop(child)
    check(loop, child, ("as", "name"), ("type", "intention"))
    field = _plain_node(loop, "field", copy_node(get(child, "as")), NodeKind.RECORD_FIELD, child)
    members(loop, field, value=copy_node(get(child, "name")))
    emit(loop, field)
    typed, _ = loop.when(get(child, "type"))
    _edge(typed, copy_node(get(child, "as")), copy_node(get(child, "type")), 2, i(0))
    _edge(loop, alias(), copy_node(get(child, "as")), 2, at)
    loop.assign(at, add(at, i(1)))
    loop.assign(child, call("json_next", doc(), child))
    b.give(i(0))

    b = builder_function(p, "ga_sugar_variant_value", "Expand a variant value.")
    check(b, op, ("op", "as", "type", "case"), ("value", "intention"))
    emit(b, _plain_node(b, "made", alias(), NodeKind.VARIANT_VALUE, op))
    _edge(b, alias(), copy_node(get(op, "type")), 2, i(0))
    _edge(b, alias(), copy_node(get(op, "case")), 2, i(1))
    given, _ = b.when(get(op, "value"))
    _edge(given, alias(), copy_node(get(op, "value")), 1, i(2))
    b.give(i(0))

    b = builder_function(p, "ga_sugar_match", "Expand a match and its arms.")
    check(b, op, ("op", "as", "value", "cases", "block", "position"), ("intention",))
    emit(b, _plain_node(b, "made", alias(), NodeKind.MATCH, op))
    _edge(b, alias(), copy_node(get(op, "value")), 1, i(0))
    child = _variant_items(b, "match", "cases")
    scope = b.local("scope", bytes_(""), "Name of the match.", BYTES)
    string, _ = b.when(equal(kind_of(get(op, "as")), i(STRING)))
    string.assign(scope, text_of_node(get(op, "as")))
    at = b.local("at", i(0), "Index.")
    loop = b.loop(child)
    check(loop, child, ("case", "body"), ("as", "type", "intention"))
    bound = loop.local("bound", ne(get(child, "as"), i(0)), "Whether the data is bound.")
    require(loop, equal(bound, ne(get(child, "type"), i(0))),
            "A match case needs both 'as' and 'type' to bind its data")
    arm = loop.local("arm", join("__gubid_arm_", scope, "_", number(at)), "Alias of the arm.", BYTES)
    taken = loop.loop(call("ga_used", arg("g"), arm))
    taken.assign(arm, join(arm, "_"))
    emit(loop, _plain_node(loop, "arm_node", new_string(arm), NodeKind.MATCH_ARM))
    _edge(loop, alias(), new_string(arm), 1, add(at, i(1)))
    _edge(loop, new_string(arm), copy_node(get(child, "case")), 2, i(0))
    then, _ = loop.when(bound)
    emit(then, _plain_node(then, "variable", copy_node(get(child, "as")), NodeKind.VARIABLE, child))
    _edge(then, copy_node(get(child, "as")), copy_node(get(child, "type")), 2, i(0))
    _edge(then, new_string(arm), copy_node(get(child, "as")), 1, i(1))
    _edge(loop, new_string(arm), copy_node(get(child, "body")), 1, add(i(1), bound))
    loop.assign(at, add(at, i(1)))
    loop.assign(child, call("json_next", doc(), child))
    made = new_op(b, "placed", "edge")
    members(b, made, source=copy_node(get(op, "block")), target=alias(), kind=new_int(i(1)),
            position=copy_node(get(op, "position")))
    emit(b, made)
    b.give(i(0))


def sugar_calls(p):
    op = arg("node")
    b = builder_function(p, "ga_sugar_return", "Expand a return into a call of a ghost function.")
    check(b, op, ("op", "as", "ghost", "definition", "value", "block", "position"),
          ("intention", "arguments_as", "argument_as"))
    arguments = b.local("arguments", _single(copy_node(get(op, "value"))), "Arguments.")
    entry = b.local("entry", call("json_first", doc(), arguments), "Argument.")
    put_member(b, entry, "definition", copy_node(get(op, "definition")))
    b.do("ga_move", arg("g"), op, t("argument_as"), entry, t("as"))
    made = new_op(b, "made", "return")
    members(b, made, as_=copy_node(get(op, "as")), function=copy_node(get(op, "ghost")), arguments=arguments,
            block=copy_node(get(op, "block")), position=copy_node(get(op, "position")))
    copy_members(b, op, made, "intention", "arguments_as")
    emit(b, made)
    b.give(i(0))

    for function, binary in (("ga_sugar_unary", False), ("ga_sugar_binary", True)):
        b = builder_function(p, function, f"Expand a {'binary' if binary else 'unary'} operator.")
        if binary:
            check(b, op, ("op", "as", "operator", "left", "right"),
                  ("intention", "arguments_as", "left_as", "right_as"))
        else:
            check(b, op, ("op", "as", "operator", "value"), ("intention", "arguments_as", "argument_as"))
        operator = b.local("operator", get(op, "operator"), "Operator.")
        word = b.local("word", bytes_(""), "Operator name.", BYTES)
        string, _ = b.when(equal(kind_of(operator), i(STRING)))
        string.assign(word, text_of_node(operator))
        require(b, table("binary" if binary else "unary", word),
                f"Unsupported {'binary' if binary else 'unary'} operator")
        arguments = b.local("arguments", call("json_new", doc(), i(ARRAY)), "Arguments.")
        sides = (("left", "left_as"), ("right", "right_as")) if binary else (("value", "argument_as"),)
        for side, alias in sides:
            entry = b.local("entry", call("json_new", doc(), i(OBJECT)), "Argument.")
            members(b, entry, definition=new_int(builtin(join(word, f"_{side}_argument"))),
                    value=copy_node(get(op, side)))
            b.do("ga_move", arg("g"), op, t(alias), entry, t("as"))
            b.do("json_append", doc(), arguments, entry)
        made = new_op(b, "made", "call")
        members(b, made, as_=copy_node(get(op, "as")), function=new_int(builtin(join(word, "_int64"))),
                arguments=arguments)
        copy_members(b, op, made, "intention", "arguments_as")
        emit(b, made)
        b.give(i(0))


def expansion_functions(p):
    helpers(p)
    inline_expression(p)
    flatten(p)
    sugar(p)
    sugar_bindings(p)
    sugar_scopes(p)
    sugar_values(p)
    sugar_variants(p)
    sugar_calls(p)
