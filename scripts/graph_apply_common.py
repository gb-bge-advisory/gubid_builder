"""Shared parts of the `gubid graph-apply` command: context, errors, JSON, aliases and records.

The command keeps its state in one int64 buffer, the context `g`. The batch is a
JSON document (library 1000) that the sugar expansion edits in place; the graph
is changed through the record store of a write session, and the edges are also
indexed in memory with the vectors of the compiler state.
"""

import json

from gubid.helper import _BINARY_OPERATORS, _CONTROL_ARGUMENTS, _CONTROL_BUILTIN_ARGUMENTS, _UNARY_OPERATORS, \
    _builtin_kind
from gubid.spec import BUILTINS, FLOAT64_OPERATIONS, NodeKind, RESERVED_NODE_ID_MAX, REGISTRY
from gubid.stdlib import ROOT, catalog
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, mul, sub, t

CURRENT_VERSION = REGISTRY["language_version"]
INT64_MAX = 2**63 - 1

STANDARD = {  # name: library, operation, parameters
    "read_input": (84, 5, 0), "from_hex": (3, 1, 1),
    "parse_float64": (84, 14, 1), "float_bits": (85, 18, 1),
}
IMPORTED = {  # name: library, operation
    "vector_set": (7, 4), "vector_remove": (7, 13),
}

# Words of the context.
(STATE, DOC, TABLES, OPS, ORIGIN, START, CREATED, CEDGES, SHIFT_SOURCE, SHIFT_COUNT, MAP_HASH, MAP_KEY,
 MAP_VALUE, ORDER, PENDING, EXPLICIT, NEXT_ID, INDEX, ORIGINALS, IDSET, INLINE, SESSION, RECORD,
 INFERRED) = range(24)
VECTORS = (OPS, ORIGIN, START, CREATED, CEDGES, SHIFT_SOURCE, SHIFT_COUNT, MAP_HASH, MAP_KEY, MAP_VALUE,
           ORDER, PENDING, EXPLICIT, ORIGINALS, IDSET, INFERRED)

G = ("g", INT, "Context of the batch.")
NODE_ = ("node", INT, "Node of the batch document.")
# Kinds of JSON values.
NULL, FALSE, TRUE, NUMBER, STRING, ARRAY, OBJECT = range(7)


def ctx(slot):
    return call("word", arg("g"), i(8 * slot))


def put_ctx(b, slot, value):
    b.do("store_word", arg("g"), i(8 * slot), value)


def doc():
    return ctx(DOC)


def record():
    return ctx(RECORD)


def session():
    return ctx(SESSION)


def size(slot):
    return call("size", ctx(slot))


def item(slot, index):
    return call("item", ctx(slot), index)


def push(b, slot, value):
    b.do("push", ctx(slot), value)


def bytes_(text):
    return call("bytes_of", t(text))


def join(*parts):
    """Concatenate byte strings; literal strings and ("number", value) pairs are converted."""
    result = None
    for part in parts:
        if isinstance(part, str):
            part = bytes_(part)
        elif isinstance(part, tuple):
            part = call("bytes_of", call("format", part[1]))
        result = part if result is None else call("concat", result, part)
    return result


def number(value):
    return ("number", value)


def fail(b, *parts):
    b.do("ga_fail", arg("g"), join(*parts))


def require(b, condition, *parts):
    _, otherwise = b.when(condition)
    fail(otherwise, *parts)


def refuse_if(b, condition, *parts):
    then, _ = b.when(condition)
    fail(then, *parts)


def throw(p, b):
    alias = p.name("thrown")
    p.op("throw", **{"as": alias}, exception=BUILTINS["not_found_exception"], result_type=INT)
    b.give(alias)


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def not_(value):
    return {"not": value}


def ne(left, right):
    return {"not": equal(left, right)}


def get(node, name):
    """The member of an object node with a name, or 0."""
    return call("ga_get", arg("g"), node, t(name))


def kind_of(node):
    return call("json_kind", doc(), node)


def text_of_node(node):
    return call("json_text", doc(), node)


def new_string(value):
    return call("ga_string", arg("g"), value)


def new_int(value):
    return call("ga_number", arg("g"), value)


def put_member(b, obj, name, value):
    b.do("ga_put", arg("g"), obj, t(name), value)


def copy_node(node):
    return call("ga_copy", arg("g"), node)


def tables_document():
    """Constant facts of the language that the command needs, as JSON."""
    names = {node: name for name, node in BUILTINS.items()}
    float_arguments = {argument: BUILTINS[source]
                       for arguments, source, _ in FLOAT64_OPERATIONS.values() for argument in arguments}
    builtins = {}
    for node, name in names.items():
        kind = _builtin_kind(node)
        if name in _CONTROL_BUILTIN_ARGUMENTS:
            needs = [BUILTINS[item] for item in _CONTROL_BUILTIN_ARGUMENTS[name]]
        elif name in FLOAT64_OPERATIONS:
            needs = [BUILTINS[item] for item in FLOAT64_OPERATIONS[name][0]]
        elif name.endswith("_int64"):
            stem = name[:-len("_int64")]
            needs = [BUILTINS[item] for item in (f"{stem}_left_argument", f"{stem}_right_argument",
                                                 f"{stem}_value_argument") if item in BUILTINS]
            if needs not in ([BUILTINS.get(f"{stem}_left_argument"), BUILTINS.get(f"{stem}_right_argument")],
                             [BUILTINS.get(f"{stem}_value_argument")]):
                needs = -1
        else:
            needs = -1 if kind == NodeKind.BUILTIN_FUNCTION else []
        typed = kind == NodeKind.ARGUMENT_DEFINITION and name not in _CONTROL_ARGUMENTS
        builtins[str(node)] = {"k": int(kind), "n": needs,
                               "t": float_arguments.get(name, BUILTINS["int64_type"]) if typed else 0}
    intentions = json.loads((ROOT / "native-intentions.json").read_text(encoding="utf-8"))
    data = catalog()
    types = {name: BUILTINS[f"{name}_type"] for name in ("int64", "text", "bytes", "float64")}
    standard = {}
    for library in data["libraries"]:
        identity = library["library_id"]
        prototype = identity in (2, 3, 4, 5, 6, 8, 84, 85) and data["bundle_version"] >= 2
        for function in library["functions"]:
            entry = {"t": intentions.get(str(identity), {}).get(str(function["external_id"]), ""),
                     "proto": int(prototype)}
            if prototype:
                entry["r"] = types[function["result"]]
                entry["p"] = [types[name] for name in function["parameters"]]
            standard[f"{identity}:{function['external_id']}"] = entry
    return json.dumps({"ids": BUILTINS, "builtins": builtins, "standard": standard,
                       "bundle": data["bundle_version"],
                       "binary": {name: 1 for name in _BINARY_OPERATORS},
                       "unary": {name: 1 for name in _UNARY_OPERATORS}},
                      separators=(",", ":"), ensure_ascii=True)


def error_functions(p):
    b = p.function("ga_prefix", "Name the operation being processed in an error.", (G,), result=BYTES,
                   result_intention="The prefix, or empty outside operations.")
    none, _ = b.when(equal(ctx(INDEX), i(0)))
    none.give(bytes_(""))
    index = b.local("authored", sub(ctx(INDEX), i(1)), "Index of the operation.")
    operation = b.local("operation", item(ORIGINALS, index), "Authored operation.")
    text = b.local("text", join("Operation ", number(index), " ("), "Text so far.", BYTES)
    obj, _ = b.when(equal(kind_of(operation), i(OBJECT)))
    name = obj.local("name", get(operation, "op"), "Operation name.")
    named, _ = obj.when(name)
    string, _ = named.when(equal(kind_of(name), i(STRING)))
    string.assign(text, call("concat", text, text_of_node(name)))
    alias = obj.local("alias", get(operation, "as"), "Alias.")
    aliased, _ = obj.when(alias)
    string, _ = aliased.when(equal(kind_of(alias), i(STRING)))
    string.assign(text, join(text, ", '", text_of_node(alias), "'"))
    b.give(join(text, "): "))

    b = p.function("ga_fail", "Report an invalid batch and stop.",
                   (G, ("message", BYTES, "What is wrong.")))
    b.do("error", call("text_of", join("Error: ", call("ga_prefix", arg("g")), arg("message"), "\n")))
    throw(p, b)


def json_helpers(p):
    b = p.function("ga_get", "Return the member of an object node with a name, or 0.",
                   (G, NODE_, ("name", TEXT, "Member name.")), result_intention="Node or 0.")
    absent, _ = b.when(equal(arg("node"), i(0)))
    absent.give(i(0))
    other, _ = b.when(ne(kind_of(arg("node")), i(OBJECT)))
    other.give(i(0))
    b.give(call("json_find", doc(), arg("node"), call("bytes_of", arg("name"))))

    b = p.function("ga_string", "Create a detached string node.", (G, ("value", BYTES, "Text.")),
                   result_intention="Node.")
    node = b.local("made", call("json_new", doc(), i(STRING)), "Node.")
    b.do("json_set_string", doc(), node, arg("value"))
    b.give(node)

    b = p.function("ga_number", "Create a detached number node.", (G, ("value", INT, "Integer.")),
                   result_intention="Node.")
    node = b.local("made", call("json_new", doc(), i(NUMBER)), "Node.")
    b.do("json_set_int", doc(), node, arg("value"))
    b.give(node)

    b = p.function("ga_put", "Set a member of an object.",
                   (G, ("object", INT, "Object node."), ("name", TEXT, "Member name."),
                    ("value", INT, "Detached node.")))
    b.do("json_put", doc(), arg("object"), call("bytes_of", arg("name")), arg("value"))
    b.give(i(0))

    b = p.function("ga_copy", "Return a detached copy of a value.", (G, NODE_), result_intention="Node.")
    kind = b.local("kind", kind_of(arg("node")), "Kind.")
    made = b.local("made", call("json_new", doc(), kind), "Copy.")
    text, _ = b.when(equal(kind, i(STRING)))
    text.do("json_set_string", doc(), made, text_of_node(arg("node")))
    digits, _ = b.when(equal(kind, i(NUMBER)))
    digits.do("json_set_bytes", doc(), made, i(NUMBER), text_of_node(arg("node")))
    array, _ = b.when(equal(kind, i(ARRAY)))
    child = array.local("child", call("json_first", doc(), arg("node")), "Element.")
    loop = array.loop(child)
    loop.do("json_append", doc(), made, call("ga_copy", arg("g"), child))
    loop.assign(child, call("json_next", doc(), child))
    obj, _ = b.when(equal(kind, i(OBJECT)))
    member = obj.local("member", call("json_first", doc(), arg("node")), "Member.")
    loop = obj.loop(member)
    loop.do("json_put", doc(), made, call("json_key", doc(), member), call("ga_copy", arg("g"), member))
    loop.assign(member, call("json_next", doc(), member))
    b.give(made)

    b = p.function("ga_int", "Return an integer of the batch that is at least a bound.",
                   (G, NODE_, ("label", TEXT, "Name in the error."), ("low", INT, "Smallest value.")),
                   result_intention="The integer.")
    good = b.local("good", i(0), "Whether it is valid.")
    present, _ = b.when(arg("node"))
    integer, _ = present.when(call("json_is_int", doc(), arg("node")))
    value = integer.local("candidate", call("json_int", doc(), arg("node")), "Value.")
    enough, _ = integer.when(not_(less(value, arg("low"))))
    enough.give(value)
    fail(b, call("bytes_of", arg("label")), " must be an integer between ", number(arg("low")),
         f" and {INT64_MAX}")
    b.give(good)

    b = p.function("ga_missing", "Add a required member to a list when the object lacks it.",
                   (G, NODE_, ("name", TEXT, "Member name."), ("found", BYTES, "Names missing so far.")),
                   result=BYTES, result_intention="Names missing.")
    require(b, equal(kind_of(arg("node")), i(OBJECT)), "Invalid graph batch fields: expected an object")
    absent, _ = b.when(not_(get_arg("name")))
    absent.give(join(arg("found"), ", '", call("bytes_of", arg("name")), "'"))
    b.give(arg("found"))

    b = p.function("ga_listed", "Say whether a name is a word of a space separated list.",
                   (("list", BYTES, "Words with a space before and after each."), ("name", BYTES, "Name.")),
                   result_intention="1 when listed.")
    wanted = b.local("wanted", call("concat", call("concat", bytes_(" "), arg("name")), bytes_(" ")),
                     "Word with its spaces.", BYTES)
    count = b.local("count", call("length", wanted), "Length of the word.")
    at = b.local("at", i(0), "Candidate start.")
    loop = b.loop(not_(less(sub(call("length", arg("list")), count), at)))
    found, _ = loop.when(call("equals", call("slice", arg("list"), at, count), wanted))
    found.give(i(1))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_precedes", "Say whether bytes sort strictly before others.",
                   (("left", BYTES, "First."), ("right", BYTES, "Second.")), result_intention="1 when before.")
    short = b.local("short", call("length", arg("left")), "Bytes compared.")
    other = b.local("other", call("length", arg("right")), "Length of the second.")
    longer, _ = b.when(less(other, short))
    longer.assign(short, other)
    at = b.local("at", i(0), "Byte.")
    loop = b.loop(less(at, short))
    left = loop.local("first", call("get", arg("left"), at), "Byte of the first.")
    right = loop.local("second", call("get", arg("right"), at), "Byte of the second.")
    before, _ = loop.when(less(left, right))
    before.give(i(1))
    after, _ = loop.when(less(right, left))
    after.give(i(0))
    loop.assign(at, add(at, i(1)))
    b.give(less(call("length", arg("left")), other))

    b = p.function("ga_other_names", "List the member names that are not allowed, sorted.",
                   (G, NODE_, ("names", TEXT, "Allowed names with spaces around them.")), result=BYTES,
                   result_intention="Each name quoted, preceded by a comma and a space.")
    listing = b.local("listing", bytes_(""), "Names found.", BYTES)
    previous = b.local("previous", bytes_(""), "Last name listed.", BYTES)
    started = b.local("started", i(0), "Whether a name is listed.")
    more = b.local("more", i(1), "Whether a name may remain.")
    loop = b.loop(more)
    best = loop.local("best", bytes_(""), "Smallest remaining name.", BYTES)
    chosen = loop.local("chosen", i(0), "Whether one is found.")
    member = loop.local("member", call("json_first", doc(), arg("node")), "Member.")
    inner = loop.loop(member)
    name = inner.local("key", call("json_key", doc(), member), "Name.", BYTES)
    wanted = inner.local("wanted", not_(call("ga_listed", call("bytes_of", arg("names")), name)),
                         "Whether it remains to list.")
    later, _ = inner.when(both(wanted, started))
    later.assign(wanted, call("ga_precedes", previous, name))
    better = inner.local("better", both(wanted, not_(chosen)), "Whether it is the smallest so far.")
    smaller, _ = inner.when(both(wanted, chosen))
    smaller.assign(better, call("ga_precedes", name, best))
    taken, _ = inner.when(better)
    taken.assign(best, name)
    taken.assign(chosen, i(1))
    inner.assign(member, call("json_next", doc(), member))
    loop.assign(more, chosen)
    listed, _ = loop.when(chosen)
    listed.assign(listing, join(listing, ", '", best, "'"))
    listed.assign(previous, best)
    listed.assign(started, i(1))
    b.give(listing)

    b = p.function("ga_fields", "Refuse an object with missing or unknown members.",
                   (G, NODE_, ("names", TEXT, "Allowed names with spaces around them."),
                    ("missing", BYTES, "Required names that are missing."),
                    ("allowed", TEXT, "Description of the allowed members.")))
    require(b, equal(kind_of(arg("node")), i(OBJECT)), "Invalid graph batch fields: expected an object")
    unknown = b.local("unknown", call("ga_other_names", arg("g"), arg("node"), arg("names")), "Unknown names.",
                      BYTES)
    problems = b.local("problems", bytes_(""), "Problems.", BYTES)
    skip = i(2)
    lacking, _ = b.when(call("length", arg("missing")))
    lacking.assign(problems, join("missing ", call("slice", arg("missing"), skip,
                                                   sub(call("length", arg("missing")), skip))))
    extra, _ = b.when(call("length", unknown))
    joined, _ = extra.when(call("length", problems))
    joined.assign(problems, join(problems, "; "))
    extra.assign(problems, join(problems, "unknown ", call("slice", unknown, skip,
                                                           sub(call("length", unknown), skip))))
    bad, _ = b.when(call("length", problems))
    fail(bad, "Invalid graph batch fields: ", problems, " ", call("bytes_of", arg("allowed")))
    b.give(i(0))


def get_arg(name):
    return call("ga_get", arg("g"), arg("node"), arg(name))


def alias_functions(p):
    """Aliases are kept sorted by hash, naming the string node that declares them."""
    b = p.function("ga_hash", "Hash the bytes of a string node.", (G, NODE_), result_intention="Hash.")
    start = b.local("start", call("json_field", doc(), arg("node"), i(7)), "First byte.")
    count = b.local("count", call("json_field", doc(), arg("node"), i(8)), "Bytes.")
    bytes_of_doc = b.local("arena", call("word", doc(), i(16)), "Bytes of the document.")
    value = b.local("hash", i(5381), "Hash so far.")
    at = b.local("at", i(0), "Byte.")
    loop = b.loop(less(at, count))
    loop.assign(value, {"bit_and": [add(mul(value, i(31)), call("get_byte", bytes_of_doc, add(start, at))),
                                    i(2**40 - 1)]})
    loop.assign(at, add(at, i(1)))
    b.give(value)

    b = p.function("ga_string_equal", "Say whether two string nodes hold the same bytes.",
                   (G, ("first", INT, "String node."), ("second", INT, "String node.")),
                   result_intention="1 when equal.")
    count = b.local("count", call("json_field", doc(), arg("first"), i(8)), "Bytes.")
    differ, _ = b.when(ne(count, call("json_field", doc(), arg("second"), i(8))))
    differ.give(i(0))
    b.give(call("json_same", doc(), call("json_field", doc(), arg("first"), i(7)),
                call("json_field", doc(), arg("second"), i(7)), count))

    b = p.function("ga_lookup", "Find an alias.", (G, NODE_), result_intention="Index plus 1, or 0.")
    value = b.local("hash", call("ga_hash", arg("g"), arg("node")), "Hash.")
    at = b.local("at", call("lower_bound", ctx(MAP_HASH), value), "Candidate.")
    more = b.local("more", i(1), "Whether candidates remain.")
    loop = b.loop(more)
    inside, outside = loop.when(less(at, size(MAP_HASH)))
    outside.assign(more, i(0))
    same, other = inside.when(equal(item(MAP_HASH, at), value))
    other.assign(more, i(0))
    found, _ = same.when(call("ga_string_equal", arg("g"), item(MAP_KEY, at), arg("node")))
    found.give(add(at, i(1)))
    same.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_bind", "Give an alias to a node ID.", (G, NODE_, ("id", INT, "Node ID.")))
    value = b.local("hash", call("ga_hash", arg("g"), arg("node")), "Hash.")
    at = b.local("at", call("lower_bound", ctx(MAP_HASH), value), "Insertion index.")
    b.do("insert", ctx(MAP_HASH), at, value)
    b.do("insert", ctx(MAP_KEY), at, arg("node"))
    b.do("insert", ctx(MAP_VALUE), at, arg("id"))
    push(b, ORDER, arg("node"))
    b.give(i(0))

    b = p.function("ga_claim", "Require a new unique nonempty alias.", (G, NODE_))
    message = "Node aliases must be unique nonempty strings"
    require(b, arg("node"), message)
    require(b, equal(kind_of(arg("node")), i(STRING)), message)
    require(b, less(i(0), call("json_field", doc(), arg("node"), i(8))), message)
    refuse_if(b, call("ga_lookup", arg("g"), arg("node")), message)
    at = b.local("at", i(0), "Claimed alias.")
    loop = b.loop(less(at, size(PENDING)))
    refuse_if(loop, call("ga_string_equal", arg("g"), item(PENDING, at), arg("node")), message)
    loop.assign(at, add(at, i(1)))
    push(b, PENDING, arg("node"))
    b.give(i(0))

    b = p.function("ga_claim_member", "Claim the alias of an optional member.",
                   (G, NODE_, ("name", TEXT, "Member name.")))
    member = b.local("member", get_arg("name"), "Member.")
    present, _ = b.when(member)
    present.do("ga_claim", arg("g"), member)
    b.give(i(0))

    b = p.function("ga_bind_member", "Bind the alias of an optional member.",
                   (G, NODE_, ("name", TEXT, "Member name."), ("id", INT, "Node ID.")))
    member = b.local("member", get_arg("name"), "Member.")
    present, _ = b.when(member)
    present.do("ga_bind", arg("g"), member, arg("id"))
    b.give(i(0))


def record_functions(p):
    b = p.function("ga_kind", "Load a node record and return its kind.", (G, ("id", INT, "Node ID.")),
                   result_intention="Kind, or -1 when absent.")
    absent, _ = b.when(less(call("load", session(), record(), i(2), arg("id")), i(0)))
    absent.give(i(-1))
    b.give(call("word", record(), i(16)))

    b = p.function("ga_write_node", "Write a node record.",
                   (G, ("id", INT, "Node ID."), ("kind", INT, "Node kind."),
                    ("intention", BYTES, "Intention."), ("active", INT, "0 or 1."),
                    ("new", INT, "1 when the key is absent.")))
    length = b.local("length", call("length", arg("intention")), "Bytes.")
    total = b.local("total", add(length, i(32)), "Record length.")
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, total)
    b.do("fill", buffer, i(0), i(32), i(0))
    b.do("copy_bytes", buffer, i(0), bytes_("GUBIDN01"))
    b.do("store_word", buffer, i(8), mul(arg("active"), i(256)))
    b.do("store_word", buffer, i(16), arg("kind"))
    b.do("store_word", buffer, i(24), length)
    b.do("copy_bytes", buffer, i(32), arg("intention"))
    b.do("put_record", session(), i(2), arg("id"), buffer, total, arg("new"))
    b.give(i(0))

    b = p.function("ga_alloc", "Allocate the next free node ID.", (G,), result_intention="Node ID.")
    value = b.local("next", ctx(NEXT_ID), "Candidate.")
    taken = b.loop(call("holds", ctx(EXPLICIT), value))
    taken.assign(value, add(value, i(1)))
    require(b, less(i(0), value), "Allocated node ID must be an integer between 1 and ", number(i(INT64_MAX)))
    put_ctx(b, NEXT_ID, add(value, i(1)))
    b.give(value)

    b = p.function("ga_create", "Create a node with a given ID and record it as created.",
                   (G, ("id", INT, "Node ID."), ("kind", INT, "Kind."), ("intention", BYTES, "Intention."),
                    ("active", INT, "0 or 1.")))
    refuse_if(b, less(i(-1), call("load", session(), record(), i(2), arg("id"))),
              "Node ", number(arg("id")), " already exists")
    b.do("ga_write_node", arg("g"), arg("id"), arg("kind"), arg("intention"), arg("active"), i(1))
    push(b, CREATED, arg("id"))
    b.give(i(0))

    b = p.function("ga_node", "Allocate and create an active node.",
                   (G, ("kind", INT, "Kind."), ("intention", BYTES, "Intention.")),
                   result_intention="Node ID.")
    value = b.local("id", call("ga_alloc", arg("g")), "Node ID.")
    b.do("ga_create", arg("g"), value, arg("kind"), arg("intention"), i(1))
    b.give(value)

    b = p.function("ga_intention", "Return the intention given by an operation member, or empty.",
                   (G, NODE_, ("name", TEXT, "Member name.")), result=BYTES,
                   result_intention="The text.")
    member = b.local("member", get_arg("name"), "Member.")
    present, _ = b.when(member)
    require(present, equal(kind_of(member), i(STRING)), "Invalid node intention")
    present.give(text_of_node(member))
    b.give(bytes_(""))

    b = p.function("ga_reference", "Resolve an alias or node ID.",
                   (G, NODE_, ("root", INT, "1 when the root 0 is allowed.")), result_intention="Node ID.")
    require(b, arg("node"), "Missing node reference")
    text, _ = b.when(equal(kind_of(arg("node")), i(STRING)))
    found = text.local("found", call("ga_lookup", arg("g"), arg("node")), "Alias index.")
    require(text, found, "Unknown node alias '", text_of_node(arg("node")), "'")
    text.give(item(MAP_VALUE, sub(found, i(1))))
    b.give(call("ga_int", arg("g"), arg("node"), t("Node reference"), sub(i(1), arg("root"))))

    b = p.function("ga_typed", "Resolve a reference to a node of one kind.",
                   (G, NODE_, ("kind", INT, "Required kind."), ("described", TEXT, "Kind in the error.")),
                   result_intention="Node ID.")
    value = b.local("id", call("ga_reference", arg("g"), arg("node"), i(0)), "Node ID.")
    require(b, equal(call("ga_kind", arg("g"), value), arg("kind")),
            "Node ", number(value), " is not ", call("bytes_of", arg("described")))
    b.give(value)

    b = p.function("ga_value_type", "Resolve a reference to a type.", (G, NODE_), result_intention="Node ID.")
    value = b.local("id", call("ga_reference", arg("g"), arg("node"), i(0)), "Node ID.")
    kind = b.local("kind", call("ga_kind", arg("g"), value), "Kind.")
    good, _ = b.when(either(equal(kind, i(int(NodeKind.BUILTIN_TYPE))),
                            either(equal(kind, i(int(NodeKind.AGGREGATE_TYPE))),
                                   equal(kind, i(int(NodeKind.VARIANT_TYPE))))))
    good.give(value)
    missing, present = b.when(both(less(value, i(RESERVED_NODE_ID_MAX + 1)), less(kind, i(0))))
    fail(missing, "Node ", number(value),
         " is not a built-in type or aggregate type (create built-in nodes with ensure_builtins)")
    fail(present, "Node ", number(value), " is not a built-in type or aggregate type")
    b.give(value)


def edge_functions(p):
    b = p.function("ga_edge_table", "Return the table of an edge ID.", (("id", INT, "Edge ID."),),
                   result_intention="Table.")
    zero, _ = b.when(either(equal(arg("id"), i(0)), equal(arg("id"), i(-2**63))))
    zero.give(i(9))
    negative, _ = b.when(less(arg("id"), i(0)))
    negative.give(i(8))
    b.give(i(3))

    b = p.function("ga_edge_key", "Return the record key of an edge ID.", (("id", INT, "Edge ID."),),
                   result_intention="Key.")
    zero, _ = b.when(equal(arg("id"), i(0)))
    zero.give(i(2))
    lowest, _ = b.when(equal(arg("id"), i(-2**63)))
    lowest.give(i(1))
    negative, _ = b.when(less(arg("id"), i(0)))
    negative.give(sub(i(0), arg("id")))
    b.give(arg("id"))

    b = p.function("ga_write_edge", "Write an edge record and index it.",
                   (G, ("id", INT, "Edge ID."), ("source", INT, "Source."), ("target", INT, "Target."),
                    ("kind", INT, "Kind."), ("position", INT, "Position."),
                    ("new", INT, "1 when the key is absent.")))
    signs = b.local("signs", i(0), "Sign bytes of the ID and the position.")
    identity = b.local("magnitude", arg("id"), "Stored ID.")
    place = b.local("place", arg("position"), "Stored position.")
    negative, _ = b.when(less(arg("id"), i(0)))
    negative.assign(signs, i(1))
    negative.assign(identity, sub(i(-1), arg("id")))
    negative, _ = b.when(less(arg("position"), i(0)))
    negative.assign(signs, add(signs, i(256)))
    negative.assign(place, sub(i(-1), arg("position")))
    buffer = b.local("buffer", record(), "Record buffer.")
    b.do("resize", buffer, i(56))
    b.do("fill", buffer, i(0), i(56), i(0))
    b.do("copy_bytes", buffer, i(0), bytes_("GUBIDE01"))
    b.do("store_word", buffer, i(8), signs)
    b.do("store_word", buffer, i(16), identity)
    b.do("store_word", buffer, i(24), arg("source"))
    b.do("store_word", buffer, i(32), arg("target"))
    b.do("store_word", buffer, i(40), arg("kind"))
    b.do("store_word", buffer, i(48), place)
    table = b.local("table", call("ga_edge_table", arg("id")), "Table.")
    key = b.local("key", call("ga_edge_key", arg("id")), "Key.")
    b.do("put_record", session(), table, key, buffer, i(56), arg("new"))
    b.do("load_edge", ctx(STATE), table, key)
    b.give(i(0))

    b = p.function("ga_edge_index", "Find an edge in the index.", (G, ("id", INT, "Edge ID.")),
                   result_intention="Index, or -1.")
    ids = b.local("ids", call("word", ctx(STATE), i(8 * _state_slot("EDGE_IDS"))), "Edge IDs.")
    at = b.local("at", i(0), "Index.")
    loop = b.loop(less(at, call("size", ids)))
    found, _ = loop.when(equal(call("item", ids, at), arg("id")))
    found.give(at)
    loop.assign(at, add(at, i(1)))
    b.give(i(-1))

    b = p.function("ga_unindex", "Remove an edge from the index.", (G, ("at", INT, "Index.")))
    for name in ("SOURCES", "TARGETS", "KINDS", "POSITIONS", "EDGE_IDS"):
        b.do("vector_remove", call("word", ctx(STATE), i(8 * _state_slot(name))), arg("at"))
    b.give(i(0))

    b = p.function("ga_taken", "Say whether a source has another edge at a position.",
                   (G, ("source", INT, "Source."), ("position", INT, "Position."),
                    ("except", INT, "Edge ID ignored."), ("ignored", INT, "Whether except applies.")),
                   result_intention="1 when taken.")
    sources = b.local("sources", call("word", ctx(STATE), i(8 * _state_slot("SOURCES"))), "Sources.")
    positions = b.local("positions", call("word", ctx(STATE), i(8 * _state_slot("POSITIONS"))), "Positions.")
    ids = b.local("ids", call("word", ctx(STATE), i(8 * _state_slot("EDGE_IDS"))), "Edge IDs.")
    at = b.local("at", call("lower_bound", sources, arg("source")), "Index.")
    more = b.local("more", i(1), "Whether edges remain.")
    loop = b.loop(more)
    inside, outside = loop.when(less(at, call("size", sources)))
    outside.assign(more, i(0))
    mine, other = inside.when(equal(call("item", sources, at), arg("source")))
    other.assign(more, i(0))
    here, _ = mine.when(equal(call("item", positions, at), arg("position")))
    skip = here.local("skip", both(arg("ignored"), equal(call("item", ids, at), arg("except"))), "Ignored.")
    taken, _ = here.when(not_(skip))
    taken.give(i(1))
    mine.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("ga_add_edge", "Add an edge with the next edge ID.",
                   (G, ("source", INT, "Source."), ("target", INT, "Target."), ("kind", INT, "Kind."),
                    ("position", INT, "Position.")), result_intention="Edge ID.")
    refuse_if(b, call("ga_taken", arg("g"), arg("source"), arg("position"), i(0), i(0)),
              "Node ", number(arg("source")), " already has an edge at position ", number(arg("position")))
    value = b.local("id", i(1), "Edge ID.")
    count = b.local("count", size(IDSET), "Existing edges.")
    some, _ = b.when(count)
    some.assign(value, add(item(IDSET, sub(count, i(1))), i(1)))
    b.do("ga_write_edge", arg("g"), value, arg("source"), arg("target"), arg("kind"), arg("position"), i(1))
    b.do("add_sorted", ctx(IDSET), value)
    push(b, CEDGES, value)
    b.give(value)


def _state_slot(name):
    from scripts import generate_compiler

    return getattr(generate_compiler, name)


def common_functions(p):
    error_functions(p)
    json_helpers(p)
    alias_functions(p)
    record_functions(p)
    edge_functions(p)
