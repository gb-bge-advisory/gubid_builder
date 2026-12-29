"""Author the JSON library written in GUBID (gubid/data/tools/json.json).

`json_functions` adds the functions to any program, so that `gubid` can use them
too; `main` stores them as a user library that other programs can import. They
need only native standard libraries.

A document is a handle. Its values are nodes numbered from 1; node 0 means none.
Kinds: 0 null, 1 false, 2 true, 3 number, 4 string, 5 array, 6 object. Numbers
are kept as their text, so any JSON number is written back unchanged.

A document is an int64 buffer of `DOCUMENT` words. Its nodes are NODE words each
in a second int64 buffer, and the bytes of keys and values are in a byte buffer.
Parsing is strict (RFC 8259, UTF-8); a repeated member name keeps the last value
at the position of the first, like Python.
"""

from pathlib import Path
import tempfile

from gubid.database import initialize
from gubid.helper import apply_batch
from gubid.interchange import export_json
from gubid.spec import BUILTINS
from gubid.stdlib import ROOT
from scripts.generate_inspector import BYTES, INT, TEXT, Program, add, arg, call, equal, i, less, mul, sub, t

OUTPUT = ROOT.parent / "tools" / "json.json"
LIBRARY_ID = 1000
STANDARD = {  # name: library, operation, parameter intentions
    "byte_count": (3, 3, ["Bytes."]), "at": (3, 4, ["Bytes.", "Index."]),
    "part": (3, 5, ["Bytes.", "Start.", "Length."]), "join": (3, 6, ["First.", "Second."]),
    "same": (3, 8, ["First.", "Second."]), "utf8_bytes": (3, 10, ["Text."]),
    "utf8_text": (3, 11, ["Bytes."]), "byte_of": (3, 24, ["Value from 0 to 255."]),
    "words": (5, 1, ["Number of words."]), "word_count": (5, 2, ["Buffer."]),
    "word_at": (5, 3, ["Buffer.", "Index."]), "set_word": (5, 4, ["Buffer.", "Index.", "Value."]),
    "free_words": (5, 7, ["Buffer."]), "grow_words": (5, 8, ["Buffer.", "New number of words."]),
    "buffer": (6, 10, ["Size in bytes."]), "capacity": (6, 11, ["Buffer."]),
    "get_byte": (6, 12, ["Buffer.", "Offset."]), "set_byte_at": (6, 13, ["Buffer.", "Offset.", "Value."]),
    "grow_buffer": (6, 16, ["Buffer.", "New size."]), "free_buffer": (6, 17, ["Buffer."]),
    "copy_in": (6, 20, ["Buffer.", "Offset.", "Bytes."]), "decimal": (84, 6, ["Value."]),
    "get_word": (6, 28, ["Buffer.", "Offset."]), "int_bytes": (3, 22, ["Value."]),
}

# Words of a document.
NODES, COUNT, ARENA, USED, ROOT_NODE, ERROR, ERROR_AT, AT, LINE, COLUMN = range(10)
DOCUMENT = 10
# Words of a node.
KIND, FIRST, LAST, NEXT, PARENT, KEY, KEY_SIZE, VALUE, VALUE_SIZE = range(9)
NODE = 9
MAX_DEPTH = 500
FLOAT = BUILTINS["float64_type"]
# Exceptions.
BOUNDS, SYNTAX, RANGE = 16, 17, 18
ERRORS = ("no error", "unexpected character", "unexpected end of input", "invalid number",
          "invalid escape", "invalid UTF-8", "control character in a string", "nested too deeply",
          "data after the value")

D = ("d", INT, "JSON document handle.")
N = ("node", INT, "Node number in the document.")
DATA = ("data", BYTES, "JSON input.")
DEPTH = ("depth", INT, "Number of arrays and objects around the value.")

EXPORTS = (
    "json_parse", "json_error", "json_error_line", "json_error_column", "json_create", "json_free",
    "json_root", "json_set_root", "json_kind", "json_size", "json_first", "json_next", "json_element",
    "json_member", "json_key", "json_text", "json_is_int", "json_int", "json_new", "json_set_string",
    "json_set_int", "json_set_kind", "json_append", "json_put", "json_remove", "json_write",
    "json_error_message", "json_float", "json_set_float",
)


def ne(left, right):
    return {"not": equal(left, right)}


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def between(value, low, high):
    return both(less(i(low - 1), value), less(value, i(high + 1)))


def b_(text):
    return call("utf8_bytes", t(text))


def get(name):
    return call("word_at", arg("d"), i(name))


def put(b, name, value):
    b.do("set_word", arg("d"), i(name), value)


def field(node, index):
    return call("json_field", arg("d"), node, i(index))


def set_field(b, node, index, value):
    b.do("json_set_field", arg("d"), node, i(index), value)


def arena():
    return call("word_at", arg("d"), i(ARENA))


def fail(b, code):
    b.do("json_fail", arg("d"), i(code))


def throw(p, b, exception, result_type=INT):
    alias = p.name("thrown")
    p.op("throw", **{"as": alias}, exception=exception, result_type=result_type)
    b.give(alias)


def storage(p):
    """Buffers, nodes and links."""
    holder = ("holder", INT, "Int64 buffer holding a byte buffer and its used length.")
    slot = ("slot", INT, "Index of the byte buffer in the holder; the used length follows it.")
    b = p.function("json_reserve", "Make room for more bytes in a held buffer and return its used length.",
                   (holder, slot, ("count", INT, "Bytes to add.")), result_intention="Used length before.")
    used = b.local("used", call("word_at", arg("holder"), add(arg("slot"), i(1))), "Bytes used.")
    needed = b.local("needed", add(used, arg("count")), "Capacity required.")
    data = b.local("data_buffer", call("word_at", arg("holder"), arg("slot")), "Byte buffer.")
    short, _ = b.when(less(call("capacity", data), needed))
    short.do("grow_buffer", data, add(add(needed, needed), i(16)))
    b.do("set_word", arg("holder"), add(arg("slot"), i(1)), needed)
    b.give(used)

    b = p.function("json_push", "Append one byte to a held buffer.",
                   (holder, slot, ("value", INT, "Byte value.")))
    at = b.local("push_at", call("json_reserve", arg("holder"), arg("slot"), i(1)), "Write position.")
    b.do("set_byte_at", call("word_at", arg("holder"), arg("slot")), at, arg("value"))
    b.give(i(0))

    b = p.function("json_push_bytes", "Append bytes to a held buffer and return where they start.",
                   (holder, slot, ("data", BYTES, "Bytes appended.")), result_intention="Start offset.")
    size = b.local("pushed", call("byte_count", arg("data")), "Number of bytes.")
    at = b.local("pushed_at", call("json_reserve", arg("holder"), arg("slot"), size), "Write position.")
    b.do("copy_in", call("word_at", arg("holder"), arg("slot")), at, arg("data"))
    b.give(at)

    b = p.function("json_range", "Copy part of a byte buffer into a bytes value.",
                   (("source", INT, "Byte buffer."), ("start", INT, "First offset."),
                    ("count", INT, "Number of bytes.")), result=BYTES, result_intention="The bytes.")
    none, some = b.when(equal(arg("count"), i(0)))
    none.give(b_(""))
    one, many = some.when(equal(arg("count"), i(1)))
    one.give(call("byte_of", call("get_byte", arg("source"), arg("start"))))
    word, _ = many.when(equal(arg("count"), i(8)))
    # The word read refuses a set top bit, which only non-ASCII text has; that is split further.
    plain, _ = word.when(less(call("get_byte", arg("source"), add(arg("start"), i(7))), i(128)))
    plain.give(call("int_bytes", call("get_word", arg("source"), arg("start"))))
    # Halving keeps the copying proportional to the size times its logarithm, and
    # eight-byte pieces keep the number of temporary values small.
    half = many.local("half", {"divide": [arg("count"), i(2)]}, "Size of the first part.")
    large, _ = many.when(less(i(8), arg("count")))
    large.assign(half, mul({"divide": [add(half, i(7)), i(8)]}, i(8)))
    many.give(call("join", call("json_range", arg("source"), arg("start"), half),
                   call("json_range", arg("source"), add(arg("start"), half), sub(arg("count"), half))))
    b.give(b_(""))

    b = p.function("json_field", "Read one word of a node.", (D, N, ("index", INT, "Word of the node.")),
                   result_intention="The word.")
    b.give(call("word_at", get(NODES), add(mul(arg("node"), i(NODE)), arg("index"))))

    b = p.function("json_set_field", "Write one word of a node.",
                   (D, N, ("index", INT, "Word of the node."), ("value", INT, "New value.")))
    b.do("set_word", get(NODES), add(mul(arg("node"), i(NODE)), arg("index")), arg("value"))
    b.give(i(0))

    b = p.function("json_check", "Raise a bounds exception unless the node exists in the document.", (D, N))
    ok, bad = b.when(both(less(i(0), arg("node")), less(arg("node"), get(COUNT))))
    ok.give(i(0))
    throw(p, b, BOUNDS)

    b = p.function("json_add_node", "Add a detached node without key or value.",
                   (D, ("kind", INT, "Kind of the node.")), result_intention="Node number.")
    node = b.local("added", get(COUNT), "New node number.")
    nodes = b.local("node_words", get(NODES), "Node buffer.")
    needed = b.local("words_needed", mul(add(node, i(1)), i(NODE)), "Words required.")
    short, _ = b.when(less(call("word_count", nodes), needed))
    short.do("grow_words", nodes, add(needed, needed))
    put(b, COUNT, add(node, i(1)))
    for index in range(NODE):
        set_field(b, node, index, arg("kind") if index == KIND else
                  i(-1) if index == KEY_SIZE else i(0))
    b.give(node)

    b = p.function("json_link", "Add a detached node as the last child of an array or object.",
                   (D, ("parent", INT, "Array or object node."), ("child", INT, "Detached node.")))
    set_field(b, arg("child"), PARENT, arg("parent"))
    set_field(b, arg("child"), NEXT, i(0))
    empty, filled = b.when(equal(field(arg("parent"), FIRST), i(0)))
    set_field(empty, arg("parent"), FIRST, arg("child"))
    set_field(filled, field(arg("parent"), LAST), NEXT, arg("child"))
    set_field(b, arg("parent"), LAST, arg("child"))
    b.give(i(0))

    b = p.function("json_previous", "Return the sibling before a child, or 0 when it is the first.",
                   (D, ("child", INT, "Attached node.")), result_intention="Node number or 0.")
    at = b.local("previous", i(0), "Sibling before.")
    other = b.local("sibling", field(field(arg("child"), PARENT), FIRST), "Sibling examined.")
    loop = b.loop(ne(other, arg("child")))
    loop.assign(at, other)
    loop.assign(other, field(other, NEXT))
    b.give(at)

    b = p.function("json_splice", "Put a replacement, or nothing, where a child is, and detach the child.",
                   (D, ("child", INT, "Attached node."), ("replacement", INT, "Detached node or 0.")))
    parent = b.local("parent", field(arg("child"), PARENT), "Array or object.")
    previous = b.local("before", call("json_previous", arg("d"), arg("child")), "Sibling before.")
    following = b.local("following", field(arg("child"), NEXT), "Sibling after.")
    place = b.local("place", following, "Node that takes the position of the child.")
    some, _ = b.when(arg("replacement"))
    set_field(some, arg("replacement"), PARENT, parent)
    set_field(some, arg("replacement"), NEXT, following)
    some.assign(place, arg("replacement"))
    head, inner = b.when(equal(previous, i(0)))
    set_field(head, parent, FIRST, place)
    set_field(inner, previous, NEXT, place)
    tail, _ = b.when(equal(field(parent, LAST), arg("child")))
    last = tail.local("new_last", previous, "Node that ends the list.")
    replaced, _ = tail.when(arg("replacement"))
    replaced.assign(last, arg("replacement"))
    set_field(tail, parent, LAST, last)
    set_field(b, arg("child"), PARENT, i(0))
    set_field(b, arg("child"), NEXT, i(0))
    b.give(i(0))


def lookup(p):
    """Members found by name."""
    b = p.function("json_equal", "Return whether part of the document bytes equals a bytes value.",
                   (D, ("start", INT, "Start in the document bytes."), ("count", INT, "Length."),
                    ("data", BYTES, "Bytes compared.")), result_intention="1 when equal, else 0.")
    differ, _ = b.when(ne(call("byte_count", arg("data")), arg("count")))
    differ.give(i(0))
    at = b.local("compared", i(0), "Byte compared.")
    loop = b.loop(less(at, arg("count")))
    other, _ = loop.when(ne(call("get_byte", arena(), add(arg("start"), at)), call("at", arg("data"), at)))
    other.give(i(0))
    loop.assign(at, add(at, i(1)))
    b.give(i(1))

    b = p.function("json_same", "Return whether two parts of the document bytes are equal.",
                   (D, ("first", INT, "Start of one part."), ("second", INT, "Start of the other."),
                    ("count", INT, "Length of both.")), result_intention="1 when equal, else 0.")
    at = b.local("paired", i(0), "Byte compared.")
    loop = b.loop(less(at, arg("count")))
    other, _ = loop.when(ne(call("get_byte", arena(), add(arg("first"), at)),
                            call("get_byte", arena(), add(arg("second"), at))))
    other.give(i(0))
    loop.assign(at, add(at, i(1)))
    b.give(i(1))

    key = ("key", BYTES, "Member name in UTF-8.")
    b = p.function("json_find", "Return the member of an object with a name, or 0.", (D, N, key),
                   result_intention="Member node or 0.")
    child = b.local("member", field(arg("node"), FIRST), "Member examined.")
    loop = b.loop(child)
    found, _ = loop.when(call("json_equal", arg("d"), field(child, KEY), field(child, KEY_SIZE), arg("key")))
    found.give(child)
    loop.assign(child, field(child, NEXT))
    b.give(i(0))


def parser(p):
    b = p.function("json_peek", "Return the next input byte, or -1 at the end.", (D, DATA),
                   result_intention="Byte or -1.")
    at = b.local("peek_at", get(AT), "Input position.")
    inside, _ = b.when(less(at, call("byte_count", arg("data"))))
    inside.give(call("at", arg("data"), at))
    b.give(i(-1))

    b = p.function("json_step", "Move past input bytes.", (D, ("count", INT, "Bytes passed.")))
    put(b, AT, add(get(AT), arg("count")))
    b.give(i(0))

    b = p.function("json_fail", "Record why and where parsing failed and raise a format exception.",
                   (D, ("code", INT, "Reason of the failure.")))
    put(b, ERROR, arg("code"))
    put(b, ERROR_AT, get(AT))
    throw(p, b, SYNTAX)

    b = p.function("json_space", "Skip spaces, tabs and line ends.", (D, DATA))
    more = b.local("space", i(1), "Whether to continue.")
    loop = b.loop(more)
    c = loop.local("space_byte", call("json_peek", arg("d"), arg("data")), "Next byte.")
    blank, other = loop.when(either(either(equal(c, i(32)), equal(c, i(9))),
                                    either(equal(c, i(10)), equal(c, i(13)))))
    blank.do("json_step", arg("d"), i(1))
    other.assign(more, i(0))
    b.give(i(0))

    b = p.function("json_expect", "Pass one required input byte.",
                   (D, DATA, ("wanted", INT, "Required byte.")))
    c = b.local("expected", call("json_peek", arg("d"), arg("data")), "Next byte.")
    wrong, _ = b.when(ne(c, arg("wanted")))
    ended, other = wrong.when(less(c, i(0)))
    fail(ended, 2)
    fail(other, 1)
    b.do("json_step", arg("d"), i(1))
    b.give(i(0))

    b = p.function("json_hex", "Read the four hexadecimal digits of a \\u escape.", (D, DATA),
                   result_intention="The code unit.")
    value = b.local("unit", i(0), "Value read.")
    count = b.local("digits", i(0), "Digits read.")
    loop = b.loop(less(count, i(4)))
    c = loop.local("hex_byte", call("json_peek", arg("d"), arg("data")), "Digit byte.")
    lower = loop.local("hex_lower", {"bit_or": [c, i(32)]}, "Digit in lower case.")
    digit, letter = loop.when(between(c, 48, 57))
    digit.assign(value, add(mul(value, i(16)), sub(c, i(48))))
    valid, invalid = letter.when(between(lower, 97, 102))
    valid.assign(value, add(mul(value, i(16)), sub(lower, i(87))))
    fail(invalid, 4)
    loop.do("json_step", arg("d"), i(1))
    loop.assign(count, add(count, i(1)))
    b.give(value)

    point = ("code", INT, "Unicode code point.")
    b = p.function("json_encode", "Append a code point to the document bytes as UTF-8.", (D, point))
    one, more = b.when(less(arg("code"), i(128)))
    one.do("json_push", arg("d"), i(ARENA), arg("code"))
    two, longer = more.when(less(arg("code"), i(2048)))

    def tail(block, shift):
        block.do("json_push", arg("d"), i(ARENA),
                 add(i(128), {"bit_and": [{"bit_shift_right": [arg("code"), i(shift)]}, i(63)]}))

    def lead(block, mark, shift):
        block.do("json_push", arg("d"), i(ARENA), add(i(mark), {"bit_shift_right": [arg("code"), i(shift)]}))

    lead(two, 192, 6)
    tail(two, 0)
    three, four = longer.when(less(arg("code"), i(65536)))
    lead(three, 224, 12)
    tail(three, 6)
    tail(three, 0)
    lead(four, 240, 18)
    tail(four, 12)
    tail(four, 6)
    tail(four, 0)
    b.give(i(0))

    b = p.function("json_utf8", "Copy one multibyte UTF-8 character, refusing an invalid one.", (D, DATA))
    first = b.local("lead_byte", call("json_peek", arg("d"), arg("data")), "First byte.")
    _, invalid = b.when(between(first, 194, 244))
    fail(invalid, 5)
    size = b.local("length", i(2), "Bytes of the character.")
    long, _ = b.when(less(i(223), first))
    long.assign(size, i(3))
    longest, _ = b.when(less(i(239), first))
    longest.assign(size, i(4))
    low = b.local("low", i(128), "Smallest second byte allowed.")
    high = b.local("high", i(191), "Largest second byte allowed.")
    for lead_byte, variable, limit in ((224, low, 160), (237, high, 159), (240, low, 144), (244, high, 143)):
        special, _ = b.when(equal(first, i(lead_byte)))
        special.assign(variable, i(limit))
    b.do("json_push", arg("d"), i(ARENA), first)
    b.do("json_step", arg("d"), i(1))
    index = b.local("following_index", i(1), "Byte of the character.")
    loop = b.loop(less(index, size))
    c = loop.local("following_byte", call("json_peek", arg("d"), arg("data")), "Continuation byte.")
    inside, outside = loop.when(both(less(sub(low, i(1)), c), less(c, add(high, i(1)))))
    inside.do("json_push", arg("d"), i(ARENA), c)
    fail(outside, 5)
    loop.do("json_step", arg("d"), i(1))
    loop.assign(low, i(128))
    loop.assign(high, i(191))
    loop.assign(index, add(index, i(1)))
    b.give(i(0))

    b = p.function("json_escape", "Decode the escape that follows a backslash.", (D, DATA))
    c = b.local("escape", call("json_peek", arg("d"), arg("data")), "Escape letter.")
    b.do("json_step", arg("d"), i(1))
    for letter, value in ((34, 34), (92, 92), (47, 47), (98, 8), (102, 12), (110, 10), (114, 13), (116, 9)):
        same, _ = b.when(equal(c, i(letter)))
        same.do("json_push", arg("d"), i(ARENA), i(value))
        same.give(i(0))
    other, _ = b.when(ne(c, i(117)))
    ended, wrong = other.when(less(c, i(0)))
    fail(ended, 2)
    fail(wrong, 4)
    code = b.local("point", call("json_hex", arg("d"), arg("data")), "Code point.")
    low_alone, _ = b.when(between(code, 56320, 57343))
    fail(low_alone, 4)
    pair, _ = b.when(between(code, 55296, 56319))
    pair.do("json_expect", arg("d"), arg("data"), i(92))
    pair.do("json_expect", arg("d"), arg("data"), i(117))
    second = pair.local("second_unit", call("json_hex", arg("d"), arg("data")), "Low surrogate.")
    _, unpaired = pair.when(between(second, 56320, 57343))
    fail(unpaired, 4)
    pair.assign(code, add(add(i(65536), mul(sub(code, i(55296)), i(1024))), sub(second, i(56320))))
    b.do("json_encode", arg("d"), code)
    b.give(i(0))

    b = p.function("json_decode_string", "Decode a string into the document bytes.", (D, DATA),
                   result_intention="Start of the decoded bytes; they end the used part.")
    start = b.local("string_start", get(USED), "Decoded start.")
    b.do("json_expect", arg("d"), arg("data"), i(34))
    more = b.local("in_string", i(1), "Whether the closing quote is still ahead.")
    loop = b.loop(more)
    c = loop.local("string_byte", call("json_peek", arg("d"), arg("data")), "Next byte.")
    ended, _ = loop.when(less(c, i(0)))
    fail(ended, 2)
    closing, content = loop.when(equal(c, i(34)))
    closing.do("json_step", arg("d"), i(1))
    closing.assign(more, i(0))
    control, _ = content.when(less(c, i(32)))
    fail(control, 6)
    escaped, plain = content.when(equal(c, i(92)))
    escaped.do("json_step", arg("d"), i(1))
    escaped.do("json_escape", arg("d"), arg("data"))
    ascii_, multibyte = plain.when(less(c, i(128)))
    ascii_.do("json_push", arg("d"), i(ARENA), c)
    ascii_.do("json_step", arg("d"), i(1))
    multibyte.do("json_utf8", arg("d"), arg("data"))
    b.give(start)

    b = p.function("json_digits", "Pass one or more decimal digits.", (D, DATA))
    count = b.local("passed", i(0), "Digits passed.")
    more = b.local("in_digits", i(1), "Whether to continue.")
    loop = b.loop(more)
    digit, other = loop.when(between(call("json_peek", arg("d"), arg("data")), 48, 57))
    digit.do("json_step", arg("d"), i(1))
    digit.assign(count, add(count, i(1)))
    other.assign(more, i(0))
    none, _ = b.when(equal(count, i(0)))
    fail(none, 3)
    b.give(i(0))

    b = p.function("json_number", "Read a number and keep its text.", (D, DATA),
                   result_intention="Node number.")
    start = b.local("number_start", get(AT), "First byte of the number.")
    minus, _ = b.when(equal(call("json_peek", arg("d"), arg("data")), i(45)))
    minus.do("json_step", arg("d"), i(1))
    zero, other = b.when(equal(call("json_peek", arg("d"), arg("data")), i(48)))
    zero.do("json_step", arg("d"), i(1))
    other.do("json_digits", arg("d"), arg("data"))
    fraction, _ = b.when(equal(call("json_peek", arg("d"), arg("data")), i(46)))
    fraction.do("json_step", arg("d"), i(1))
    fraction.do("json_digits", arg("d"), arg("data"))
    exponent, _ = b.when(equal({"bit_or": [call("json_peek", arg("d"), arg("data")), i(32)]}, i(101)))
    exponent.do("json_step", arg("d"), i(1))
    sign = exponent.local("sign", call("json_peek", arg("d"), arg("data")), "Sign of the exponent.")
    signed, _ = exponent.when(either(equal(sign, i(43)), equal(sign, i(45))))
    signed.do("json_step", arg("d"), i(1))
    exponent.do("json_digits", arg("d"), arg("data"))
    node = b.local("number_node", call("json_add_node", arg("d"), i(3)), "Number node.")
    size = b.local("number_size", sub(get(AT), start), "Length of the text.")
    set_field(b, node, VALUE, call("json_push_bytes", arg("d"), i(ARENA),
                                   call("part", arg("data"), start, size)))
    set_field(b, node, VALUE_SIZE, size)
    b.give(node)

    b = p.function("json_literal", "Read true, false or null.",
                   (D, DATA, ("name", TEXT, "Expected word."), ("kind", INT, "Kind of the value.")),
                   result_intention="Node number.")
    wanted = b.local("wanted", call("utf8_bytes", arg("name")), "Expected bytes.", BYTES)
    size = b.local("word_size", call("byte_count", wanted), "Length of the word.")
    fits, short = b.when(less(add(get(AT), sub(size, i(1))), call("byte_count", arg("data"))))
    fail(short, 1)
    _, different = fits.when(call("same", call("part", arg("data"), get(AT), size), wanted))
    fail(different, 1)
    b.do("json_step", arg("d"), size)
    b.give(call("json_add_node", arg("d"), arg("kind")))

    b = p.function("json_array", "Read an array.", (D, DATA, DEPTH), result_intention="Node number.")
    node = b.local("array", call("json_add_node", arg("d"), i(5)), "Array node.")
    b.do("json_step", arg("d"), i(1))
    b.do("json_space", arg("d"), arg("data"))
    empty, _ = b.when(equal(call("json_peek", arg("d"), arg("data")), i(93)))
    empty.do("json_step", arg("d"), i(1))
    empty.give(node)
    more = b.local("in_array", i(1), "Whether another element follows.")
    loop = b.loop(more)
    loop.do("json_link", arg("d"), node, call("json_value", arg("d"), arg("data"), add(arg("depth"), i(1))))
    loop.do("json_space", arg("d"), arg("data"))
    c = loop.local("after_element", call("json_peek", arg("d"), arg("data")), "Byte after the element.")
    comma, other = loop.when(equal(c, i(44)))
    comma.do("json_step", arg("d"), i(1))
    other.assign(more, i(0))
    b.do("json_expect", arg("d"), arg("data"), i(93))
    b.give(node)

    b = p.function("json_object", "Read an object.", (D, DATA, DEPTH), result_intention="Node number.")
    node = b.local("object", call("json_add_node", arg("d"), i(6)), "Object node.")
    b.do("json_step", arg("d"), i(1))
    b.do("json_space", arg("d"), arg("data"))
    empty, _ = b.when(equal(call("json_peek", arg("d"), arg("data")), i(125)))
    empty.do("json_step", arg("d"), i(1))
    empty.give(node)
    more = b.local("in_object", i(1), "Whether another member follows.")
    loop = b.loop(more)
    loop.do("json_space", arg("d"), arg("data"))
    start = loop.local("name_start", call("json_decode_string", arg("d"), arg("data")), "Start of the name.")
    size = loop.local("name_size", sub(get(USED), start), "Length of the name.")
    existing = loop.local("existing", i(0), "Earlier member with the same name.")
    other = loop.local("earlier", field(node, FIRST), "Member examined.")
    search = loop.loop(other)
    same, _ = search.when(equal(field(other, KEY_SIZE), size))
    match, _ = same.when(call("json_same", arg("d"), field(other, KEY), start, size))
    match.assign(existing, other)
    search.assign(other, field(other, NEXT))
    loop.do("json_space", arg("d"), arg("data"))
    loop.do("json_expect", arg("d"), arg("data"), i(58))
    child = loop.local("value_node", call("json_value", arg("d"), arg("data"), add(arg("depth"), i(1))),
                       "Member value.")
    set_field(loop, child, KEY, start)
    set_field(loop, child, KEY_SIZE, size)
    replaced, appended = loop.when(existing)
    replaced.do("json_splice", arg("d"), existing, child)
    appended.do("json_link", arg("d"), node, child)
    loop.do("json_space", arg("d"), arg("data"))
    c = loop.local("after_member", call("json_peek", arg("d"), arg("data")), "Byte after the member.")
    comma, finished = loop.when(equal(c, i(44)))
    comma.do("json_step", arg("d"), i(1))
    finished.assign(more, i(0))
    b.do("json_expect", arg("d"), arg("data"), i(125))
    b.give(node)

    b = p.function("json_value", "Read any value.", (D, DATA, DEPTH), result_intention="Node number.")
    deep, _ = b.when(less(i(MAX_DEPTH), arg("depth")))
    fail(deep, 7)
    b.do("json_space", arg("d"), arg("data"))
    c = b.local("first", call("json_peek", arg("d"), arg("data")), "First byte of the value.")
    object_, _ = b.when(equal(c, i(123)))
    object_.give(call("json_object", arg("d"), arg("data"), arg("depth")))
    array, _ = b.when(equal(c, i(91)))
    array.give(call("json_array", arg("d"), arg("data"), arg("depth")))
    string, _ = b.when(equal(c, i(34)))
    node = string.local("string_node", call("json_add_node", arg("d"), i(4)), "String node.")
    start = string.local("content", call("json_decode_string", arg("d"), arg("data")), "Start of the text.")
    set_field(string, node, VALUE, start)
    set_field(string, node, VALUE_SIZE, sub(get(USED), start))
    string.give(node)
    for letter, word, kind in ((116, "true", 2), (102, "false", 1), (110, "null", 0)):
        literal, _ = b.when(equal(c, i(letter)))
        literal.give(call("json_literal", arg("d"), arg("data"), t(word), i(kind)))
    number, _ = b.when(either(equal(c, i(45)), between(c, 48, 57)))
    number.give(call("json_number", arg("d"), arg("data")))
    ended, _ = b.when(less(c, i(0)))
    fail(ended, 2)
    fail(b, 1)
    b.give(i(0))


def document(p):
    """The public functions on documents."""
    b = p.function("json_create", "Create an empty document; its root is null.",
                   result_intention="Document handle, released with json_free.")
    d = b.local("created", call("words", i(DOCUMENT)), "Document.")
    nodes = b.local("first_nodes", call("words", i(8 * NODE)), "Node buffer.")
    b.do("set_word", d, i(NODES), nodes)
    b.do("set_word", d, i(COUNT), i(1))
    b.do("set_word", d, i(ARENA), call("buffer", i(64)))
    for name in (USED, ERROR, ERROR_AT, AT, LINE, COLUMN):
        b.do("set_word", d, i(name), i(0))
    b.do("set_word", d, i(ROOT_NODE), call("json_add_node", d, i(0)))
    b.give(d)

    b = p.function("json_parse", "Parse JSON text into a new document. Check json_error before using it.",
                   (DATA,), result_intention="Document handle, released with json_free.")
    d = b.local("parsed", call("json_create"), "Document.")
    body, failed = b.attempt(SYNTAX)
    root = body.local("top", call("json_value", d, arg("data"), i(0)), "Root value.")
    body.do("json_space", d, arg("data"))
    rest, _ = body.when(less(call("word_at", d, i(AT)), call("byte_count", arg("data"))))
    rest.do("json_fail", d, i(8))
    body.do("set_word", d, i(ROOT_NODE), root)
    line = failed.local("line_number", i(1), "Line of the failure.")
    column = failed.local("column_number", i(1), "Byte column of the failure.")
    at = failed.local("scanned", i(0), "Input position.")
    stop = failed.local("failed_at", call("word_at", d, i(ERROR_AT)), "Position of the failure.")
    loop = failed.loop(less(at, stop))
    newline, other = loop.when(equal(call("at", arg("data"), at), i(10)))
    newline.assign(line, add(line, i(1)))
    newline.assign(column, i(1))
    other.assign(column, add(column, i(1)))
    loop.assign(at, add(at, i(1)))
    failed.do("set_word", d, i(LINE), line)
    failed.do("set_word", d, i(COLUMN), column)
    b.give(d)

    for name, word_index, intention in (
            ("json_error", ERROR, "Return 0 when parsing succeeded, else the reason number."),
            ("json_error_line", LINE, "Return the line of a parse failure, or 0."),
            ("json_error_column", COLUMN, "Return the byte column of a parse failure, or 0."),
            ("json_root", ROOT_NODE, "Return the root node of a document.")):
        b = p.function(name, intention, (D,), result_intention="The value.")
        b.give(get(word_index))

    b = p.function("json_error_message", "Return the English text of a parse failure reason.",
                   (("code", INT, "Reason from json_error."),), result=BYTES, result_intention="Message.")
    for code, message in enumerate(ERRORS):
        same, _ = b.when(equal(arg("code"), i(code)))
        same.give(b_(message))
    b.give(b_("unknown error"))

    b = p.function("json_free", "Release a document.", (D,))
    b.do("free_words", get(NODES))
    b.do("free_buffer", arena())
    b.do("free_words", arg("d"))
    b.give(i(0))

    b = p.function("json_set_root", "Make a detached node the root of the document.", (D, N))
    b.do("json_check", arg("d"), arg("node"))
    attached, _ = b.when(field(arg("node"), PARENT))
    throw(p, attached, BOUNDS)
    put(b, ROOT_NODE, arg("node"))
    b.give(i(0))

    for name, index, intention in (
            ("json_kind", KIND, "Return the kind: 0 null, 1 false, 2 true, 3 number, 4 string, 5 array, "
                                "6 object."),
            ("json_first", FIRST, "Return the first element or member of a node, or 0."),
            ("json_next", NEXT, "Return the element or member after a node, or 0.")):
        b = p.function(name, intention, (D, N), result_intention="The value.")
        b.do("json_check", arg("d"), arg("node"))
        b.give(field(arg("node"), index))

    b = p.function("json_size", "Return the number of elements or members of a node.", (D, N),
                   result_intention="The number.")
    child = b.local("counted", call("json_first", arg("d"), arg("node")), "Child counted.")
    size = b.local("total", i(0), "Children.")
    loop = b.loop(child)
    loop.assign(size, add(size, i(1)))
    loop.assign(child, field(child, NEXT))
    b.give(size)

    b = p.function("json_element", "Return the element or member at a position, or 0.",
                   (D, N, ("index", INT, "Position from 0.")), result_intention="Node number or 0.")
    negative, _ = b.when(less(arg("index"), i(0)))
    negative.give(i(0))
    child = b.local("element", call("json_first", arg("d"), arg("node")), "Child examined.")
    left = b.local("left", arg("index"), "Children still to pass.")
    loop = b.loop(both(ne(child, i(0)), less(i(0), left)))
    loop.assign(child, field(child, NEXT))
    loop.assign(left, sub(left, i(1)))
    b.give(child)

    b = p.function("json_member", "Return the member of an object with a name, or 0.",
                   (D, N, ("key", BYTES, "Member name in UTF-8.")), result_intention="Node number or 0.")
    b.do("json_check", arg("d"), arg("node"))
    object_, other = b.when(equal(field(arg("node"), KIND), i(6)))
    object_.give(call("json_find", arg("d"), arg("node"), arg("key")))
    b.give(i(0))

    b = p.function("json_key", "Return the name of an object member, or empty bytes.", (D, N),
                   result=BYTES, result_intention="Name in UTF-8.")
    b.do("json_check", arg("d"), arg("node"))
    none, some = b.when(less(field(arg("node"), KEY_SIZE), i(0)))
    none.give(b_(""))
    b.give(call("json_range", arena(), field(arg("node"), KEY), field(arg("node"), KEY_SIZE)))

    b = p.function("json_text", "Return the text of a string or number, or empty bytes.", (D, N),
                   result=BYTES, result_intention="UTF-8 bytes.")
    b.do("json_check", arg("d"), arg("node"))
    kind = b.local("text_kind", field(arg("node"), KIND), "Kind of the node.")
    held, _ = b.when(either(equal(kind, i(3)), equal(kind, i(4))))
    held.give(call("json_range", arena(), field(arg("node"), VALUE), field(arg("node"), VALUE_SIZE)))
    b.give(b_(""))

    b = p.function("json_is_int", "Return whether a node is a number that fits int64 exactly as written.",
                   (D, N), result_intention="1 when it does, else 0.")
    b.do("json_check", arg("d"), arg("node"))
    number, _ = b.when(ne(field(arg("node"), KIND), i(3)))
    number.give(i(0))
    start = b.local("lexeme", field(arg("node"), VALUE), "Start of the number text.")
    end = b.local("lexeme_end", add(start, field(arg("node"), VALUE_SIZE)), "End of the number text.")
    negative = b.local("negative", equal(call("get_byte", arena(), start), i(45)), "Whether it is negative.")
    first = b.local("digit_start", add(start, negative), "First digit.")
    at = b.local("checked", first, "Byte checked.")
    loop = b.loop(less(at, end))
    _, other = loop.when(between(call("get_byte", arena(), at), 48, 57))
    other.give(i(0))
    loop.assign(at, add(at, i(1)))
    digits = b.local("digit_count", sub(end, first), "Number of digits.")
    short, _ = b.when(less(digits, i(19)))
    short.give(i(1))
    long, _ = b.when(less(i(19), digits))
    long.give(i(0))
    limit = b.local("limit", b_("9223372036854775807"), "Largest magnitude.", BYTES)
    low, _ = b.when(negative)
    low.assign(limit, b_("9223372036854775808"))
    index = b.local("compare_at", i(0), "Digit compared.")
    loop = b.loop(less(index, i(19)))
    digit = loop.local("own_digit", call("get_byte", arena(), add(first, index)), "Digit of the node.")
    bound = loop.local("bound_digit", call("at", limit, index), "Digit of the limit.")
    smaller, _ = loop.when(less(digit, bound))
    smaller.give(i(1))
    larger, _ = loop.when(less(bound, digit))
    larger.give(i(0))
    loop.assign(index, add(index, i(1)))
    b.give(i(1))

    b = p.function("json_int", "Return the value of an integer number; raises numeric range otherwise.",
                   (D, N), result_intention="The integer.")
    fits, other = b.when(call("json_is_int", arg("d"), arg("node")))
    throw(p, other, RANGE)
    start = b.local("int_start", field(arg("node"), VALUE), "Start of the number text.")
    end = b.local("int_end", add(start, field(arg("node"), VALUE_SIZE)), "End of the number text.")
    negative = b.local("int_negative", equal(call("get_byte", arena(), start), i(45)), "Negative.")
    at = b.local("int_at", add(start, negative), "Digit read.")
    value = b.local("accumulated", i(0), "Negated value read so far, which holds the smallest int64.")
    loop = b.loop(less(at, end))
    loop.assign(value, sub(mul(value, i(10)), sub(call("get_byte", arena(), at), i(48))))
    loop.assign(at, add(at, i(1)))
    minus, plus = b.when(negative)
    minus.give(value)
    b.give(sub(i(0), value))

    b = p.function("json_new", "Add a detached node: null, false, true, empty string, array or object, "
                   "or the number 0.", (D, ("kind", INT, "Kind from 0 to 6.")), result_intention="Node number.")
    _, invalid = b.when(between(arg("kind"), 0, 6))
    throw(p, invalid, BOUNDS)
    node = b.local("fresh", call("json_add_node", arg("d"), arg("kind")), "New node.")
    number, _ = b.when(equal(arg("kind"), i(3)))
    number.do("json_set_int", arg("d"), node, i(0))
    b.give(node)

    b = p.function("json_clear", "Detach every child of a node and change its kind.",
                   (D, N, ("kind", INT, "New kind.")))
    b.do("json_check", arg("d"), arg("node"))
    child = b.local("cleared", field(arg("node"), FIRST), "Child detached.")
    loop = b.loop(child)
    following = loop.local("then", field(child, NEXT), "Next child.")
    set_field(loop, child, PARENT, i(0))
    set_field(loop, child, NEXT, i(0))
    loop.assign(child, following)
    for index, value in ((FIRST, i(0)), (LAST, i(0)), (KIND, arg("kind")), (VALUE_SIZE, i(0))):
        set_field(b, arg("node"), index, value)
    b.give(i(0))

    b = p.function("json_set_bytes", "Give a node a kind and the bytes of its value.",
                   (D, N, ("kind", INT, "String or number."), ("data", BYTES, "Value bytes.")))
    b.do("json_clear", arg("d"), arg("node"), arg("kind"))
    set_field(b, arg("node"), VALUE, call("json_push_bytes", arg("d"), i(ARENA), arg("data")))
    set_field(b, arg("node"), VALUE_SIZE, call("byte_count", arg("data")))
    b.give(i(0))

    b = p.function("json_set_string", "Make a node a string; raises invalid UTF-8 for bad bytes.",
                   (D, N, ("data", BYTES, "Text in UTF-8.")))
    b.do("utf8_text", arg("data"))
    b.do("json_set_bytes", arg("d"), arg("node"), i(4), arg("data"))
    b.give(i(0))

    b = p.function("json_set_int", "Make a node an integer number.", (D, N, ("value", INT, "The integer.")))
    b.do("json_set_bytes", arg("d"), arg("node"), i(3), call("utf8_bytes", call("decimal", arg("value"))))
    b.give(i(0))

    b = p.function("json_set_kind", "Make a node null, false, true, an empty array or an empty object.",
                   (D, N, ("kind", INT, "0, 1, 2, 5 or 6.")))
    _, invalid = b.when(either(between(arg("kind"), 0, 2), between(arg("kind"), 5, 6)))
    throw(p, invalid, BOUNDS)
    b.do("json_clear", arg("d"), arg("node"), arg("kind"))
    b.give(i(0))

    child = ("child", INT, "Detached node that is not the root and does not contain the parent.")
    b = p.function("json_check_child", "Raise a bounds exception unless a node can be attached.",
                   (D, ("parent", INT, "Array or object."), child, ("kind", INT, "Required parent kind.")))
    b.do("json_check", arg("d"), arg("parent"))
    b.do("json_check", arg("d"), arg("child"))
    wrong, _ = b.when(either(ne(field(arg("parent"), KIND), arg("kind")),
                             either(ne(field(arg("child"), PARENT), i(0)), equal(arg("child"), get(ROOT_NODE)))))
    throw(p, wrong, BOUNDS)
    above = b.local("above", arg("parent"), "Node containing the parent.")
    loop = b.loop(above)
    cycle, _ = loop.when(equal(above, arg("child")))
    throw(p, cycle, BOUNDS)
    loop.assign(above, field(above, PARENT))
    b.give(i(0))

    b = p.function("json_append", "Add a detached node at the end of an array.",
                   (D, ("array", INT, "Array node."), child))
    b.do("json_check_child", arg("d"), arg("array"), arg("child"), i(5))
    set_field(b, arg("child"), KEY_SIZE, i(-1))
    b.do("json_link", arg("d"), arg("array"), arg("child"))
    b.give(i(0))

    b = p.function("json_put", "Set a member of an object, replacing one with the same name.",
                   (D, ("object", INT, "Object node."), ("key", BYTES, "Member name in UTF-8."), child))
    b.do("json_check_child", arg("d"), arg("object"), arg("child"), i(6))
    b.do("utf8_text", arg("key"))
    existing = b.local("present", call("json_find", arg("d"), arg("object"), arg("key")), "Same member.")
    set_field(b, arg("child"), KEY, call("json_push_bytes", arg("d"), i(ARENA), arg("key")))
    set_field(b, arg("child"), KEY_SIZE, call("byte_count", arg("key")))
    replaced, appended = b.when(existing)
    replaced.do("json_splice", arg("d"), existing, arg("child"))
    appended.do("json_link", arg("d"), arg("object"), arg("child"))
    b.give(i(0))

    b = p.function("json_remove", "Detach an element or member from its array or object.",
                   (D, ("parent", INT, "Array or object."), ("child", INT, "Its element or member.")))
    b.do("json_check", arg("d"), arg("parent"))
    b.do("json_check", arg("d"), arg("child"))
    wrong, _ = b.when(ne(field(arg("child"), PARENT), arg("parent")))
    throw(p, wrong, BOUNDS)
    b.do("json_splice", arg("d"), arg("child"), i(0))
    b.give(i(0))


def writer(p):
    sink = ("sink", INT, "Int64 buffer holding the output buffer and its used length.")

    def emit(b, text):
        b.do("json_push_bytes", arg("sink"), i(0), b_(text))

    b = p.function("json_write_escaped", "Write document bytes as a JSON string.",
                   (D, sink, ("start", INT, "Start in the document bytes."), ("count", INT, "Length.")))
    emit(b, "\"")
    at = b.local("escaped_at", i(0), "Byte written.")
    loop = b.loop(less(at, arg("count")))
    c = loop.local("out_byte", call("get_byte", arena(), add(arg("start"), at)), "Byte.")
    letter = loop.local("letter", i(0), "Short escape letter.")
    for value, escape in ((34, 34), (92, 92), (8, 98), (12, 102), (10, 110), (13, 114), (9, 116)):
        same, _ = loop.when(equal(c, i(value)))
        same.assign(letter, i(escape))
    short, long = loop.when(letter)
    short.do("json_push", arg("sink"), i(0), i(92))
    short.do("json_push", arg("sink"), i(0), letter)
    control, plain = long.when(less(c, i(32)))
    emit(control, "\\u00")
    digits = control.local("hex_digits", b_("0123456789abcdef"), "Hexadecimal digits.", BYTES)
    for digit in ({"bit_shift_right": [c, i(4)]}, {"bit_and": [c, i(15)]}):
        control.do("json_push", arg("sink"), i(0), call("at", digits, digit))
    plain.do("json_push", arg("sink"), i(0), c)
    loop.assign(at, add(at, i(1)))
    emit(b, "\"")
    b.give(i(0))

    layout = (("indent", INT, "Spaces per level, or -1 for compact output."),
              ("level", INT, "Nesting level."))
    b = p.function("json_write_break", "Start a new indented line unless the output is compact.",
                   (sink, *layout))
    pretty, _ = b.when(less(i(-1), arg("indent")))
    emit(pretty, "\n")
    left = pretty.local("spaces", mul(arg("indent"), arg("level")), "Spaces still to write.")
    loop = pretty.loop(less(i(0), left))
    loop.do("json_push", arg("sink"), i(0), i(32))
    loop.assign(left, sub(left, i(1)))
    b.give(i(0))

    b = p.function("json_write_node", "Write a value.", (D, N, sink, *layout))
    kind = b.local("written_kind", field(arg("node"), KIND), "Kind.")
    for value, word in ((0, "null"), (1, "false"), (2, "true")):
        same, _ = b.when(equal(kind, i(value)))
        emit(same, word)
        same.give(i(0))
    number, _ = b.when(equal(kind, i(3)))
    at = number.local("copied", field(arg("node"), VALUE), "Byte copied.")
    end = number.local("copy_end", add(at, field(arg("node"), VALUE_SIZE)), "End of the text.")
    loop = number.loop(less(at, end))
    loop.do("json_push", arg("sink"), i(0), call("get_byte", arena(), at))
    loop.assign(at, add(at, i(1)))
    number.give(i(0))
    string, _ = b.when(equal(kind, i(4)))
    string.do("json_write_escaped", arg("d"), arg("sink"), field(arg("node"), VALUE),
              field(arg("node"), VALUE_SIZE))
    string.give(i(0))
    is_object = b.local("is_object", equal(kind, i(6)), "Whether members have names.")
    object_, array = b.when(is_object)
    emit(object_, "{")
    emit(array, "[")
    child = b.local("written", field(arg("node"), FIRST), "Child written.")
    some, _ = b.when(child)
    inner = some.local("inner", add(arg("level"), i(1)), "Level of the children.")
    loop = some.loop(child)
    loop.do("json_write_break", arg("sink"), arg("indent"), inner)
    named, _ = loop.when(is_object)
    named.do("json_write_escaped", arg("d"), arg("sink"), field(child, KEY), field(child, KEY_SIZE))
    emit(named, ":")
    spaced, _ = named.when(less(i(-1), arg("indent")))
    emit(spaced, " ")
    loop.do("json_write_node", arg("d"), child, arg("sink"), arg("indent"), inner)
    loop.assign(child, field(child, NEXT))
    more, _ = loop.when(child)
    emit(more, ",")
    some.do("json_write_break", arg("sink"), arg("indent"), arg("level"))
    object_, array = b.when(is_object)
    emit(object_, "}")
    emit(array, "]")
    b.give(i(0))

    b = p.function("json_write", "Return a value as JSON text in UTF-8.",
                   (D, N, ("indent", INT, "Spaces per nesting level, or -1 for compact output.")),
                   result=BYTES, result_intention="JSON text.")
    b.do("json_check", arg("d"), arg("node"))
    out = b.local("sink", call("words", i(2)), "Output buffer and length.")
    b.do("set_word", out, i(0), call("buffer", i(64)))
    b.do("set_word", out, i(1), i(0))
    b.do("json_write_node", arg("d"), arg("node"), out, arg("indent"), i(0))
    data = b.local("result", call("json_range", call("word_at", out, i(0)), i(0), call("word_at", out, i(1))),
                   "Result bytes.", BYTES)
    b.do("free_buffer", call("word_at", out, i(0)))
    b.do("free_words", out)
    b.give(data)


def word_buffers(p):
    """Word buffers on byte buffers, for programs that cannot bind a second numeric-buffer library."""
    holder = ("words_buffer", INT, "Buffer.")
    index = ("index", INT, "Index.")
    value = ("value", INT, "Value.")

    b = p.function("words", "Create a zeroed word buffer.", (("count", INT, "Number of words."),),
                   result_intention="Buffer.")
    made = b.local("made", call("allocate", mul(arg("count"), i(8))), "Buffer.")
    b.do("fill", made, i(0), mul(arg("count"), i(8)), i(0))
    b.give(made)

    b = p.function("word_count", "Return the number of words.", (holder,), result_intention="Words.")
    b.give({"divide": [call("length_of_buffer", arg("words_buffer")), i(8)]})

    b = p.function("word_at", "Return a word.", (holder, index), result_intention="Word.")
    b.give(call("word", arg("words_buffer"), mul(arg("index"), i(8))))

    b = p.function("set_word", "Store a word.", (holder, index, value))
    natural, negative = b.when(less(i(-1), arg("value")))
    natural.do("store_word", arg("words_buffer"), mul(arg("index"), i(8)), arg("value"))
    negative.do("copy_in", arg("words_buffer"), mul(arg("index"), i(8)), call("int_bytes", arg("value")))
    b.give(i(0))

    b = p.function("free_words", "Release a word buffer.", (holder,))
    b.do("free", arg("words_buffer"))
    b.give(i(0))

    b = p.function("grow_words", "Grow a word buffer; new words are zero.", (holder, ("count", INT, "Words.")))
    old = b.local("old", call("length_of_buffer", arg("words_buffer")), "Old size in bytes.")
    b.do("resize", arg("words_buffer"), mul(arg("count"), i(8)))
    b.do("fill", arg("words_buffer"), old, sub(mul(arg("count"), i(8)), old), i(0))
    b.give(i(0))


def json_functions(p, *, byte_words=False):
    """Add the JSON library functions and their standard imports to a program.

    With `byte_words`, the program's byte buffers hold the words instead of the numeric-buffer library.
    """
    if byte_words:
        word_buffers(p)
    for name, (library, operation, parameters) in STANDARD.items():
        if byte_words and library == 5:
            continue
        p.op("standard_function", **{"as": name}, library_id=library, external_id=operation,
             parameters=parameters, result="Result.")
    storage(p)
    lookup(p)
    parser(p)
    document(p)
    writer(p)


def floats(p):
    """Float access, kept out of `json_functions` because `gubid` does not need it."""
    for name, operation, parameter in (("format_float64", 13, "Value."), ("parse_float64", 14, "Text.")):
        p.op("standard_function", **{"as": name}, library_id=84, external_id=operation,
             parameters=[parameter], result="Result.")

    b = p.function("json_float", "Return a number as the nearest float64; raises numeric range for another "
                   "kind of node or a number too large.", (D, N), FLOAT, result_intention="The number.")
    b.do("json_check", arg("d"), arg("node"))
    other, _ = b.when(ne(field(arg("node"), KIND), i(3)))
    throw(p, other, RANGE, FLOAT)
    b.give(call("parse_float64", call("utf8_text", call("json_text", arg("d"), arg("node")))))

    b = p.function("json_set_float", "Make a node a number with the shortest text that reads back as the "
                   "value.", (D, N, ("value", FLOAT, "A finite number.")))
    b.do("json_set_bytes", arg("d"), arg("node"), i(3),
         call("utf8_bytes", call("format_float64", arg("value"))))
    b.give(i(0))


def operations():
    """Return the batch operations that author the library."""
    p = Program()
    p.op("library_id", value=LIBRARY_ID)
    p.op("ensure_builtins", ids=[INT, BOUNDS, SYNTAX, RANGE, 19, 23, FLOAT])
    json_functions(p)
    floats(p)
    for external_id, name in enumerate(EXPORTS, 1):
        p.op("export", node=name, external_id=external_id)
    return p.operations


def build(work):
    """Author the library in a new database under `work` and return its interchange JSON."""
    database = Path(work) / "json.sqlite"
    initialize(database)
    apply_batch(str(database), {"format": "gubid-graph-batch", "version": 1, "profile": "library",
                                "semantic": True, "operations": operations()})
    return export_json(str(database))


def main():
    with tempfile.TemporaryDirectory() as temporary:
        document_text = build(temporary)
    OUTPUT.write_text(document_text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
