"""Linking built user libraries in `gubid build`: manifests, their dependencies and checks.

Manifests are the JSON files that `gubid library-build` and `python3 -m gubid
library-build` write. A library graph is read into a registry, checked against
the program, and returned in link order, dependents first. A standard library
that the graph already provides is linked from there; the others are compiled
from the sources embedded in `gubid`.
"""

from gubid.build import (ABI, AGGREGATE_ABI, HANDLE_ABI, NESTED_AGGREGATE_ABI, TYPED_ABI, _TYPE_NAMES)
from gubid.spec import BUILTINS
from gubid.stdlib import catalog
from scripts.generate_compiler import CLEANUPS
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, mul, sub, t
from scripts.graph_apply_common import join, number

TYPED_ABIS = (ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI)
SIGNATURE_ABIS = TYPED_ABIS[1:]
NATIVE_ABIS = tuple(entry["abi"] for entry in catalog()["libraries"] if "abi" in entry)
FIELDS = ("format", "format_version", "abi", "target", "library_id", "exports", "archive",
          "signatures", "dependencies", "requirements", "bundle_version", "errors")
REQUIREMENT_FIELDS = ("library_id", "external_id", "source", "bundle_version", "signature")
MARKER = "/* gubid dependency cleanup */"
# Words of the registry.
(TARGET, IDS, DOCS, TEXTS, ARCHIVES, SHARED, ORDER, VISITING, VISITED, PROVIDED, EXTRA, CLEANUP) = range(12)
LIST_WORDS = (IDS, DOCS, TEXTS, ARCHIVES, SHARED, ORDER, VISITING, VISITED, PROVIDED, EXTRA, CLEANUP)
# Kinds of JSON values.
NULL, FALSE, TRUE, NUMBER, STRING, ARRAY, OBJECT = range(7)

L = ("l", INT, "Registry of the library graph.")
D = ("d", INT, "JSON document of a manifest.")
NODE = ("node", INT, "Node of the document.")
PATH = ("path", BYTES, "Path of a manifest.")
OUT = ("out", INT, "Text buffer.")


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def not_(value):
    return {"not": value}


def ne(left, right):
    return not_(equal(left, right))


def bytes_(text):
    return call("bytes_of", t(text))


def reg(slot):
    return call("word", arg("l"), i(8 * slot))


def member(name, node=None, doc="d"):
    return call("json_member", arg(doc) if isinstance(doc, str) else doc,
                node if node is not None else call("json_root", arg(doc) if isinstance(doc, str) else doc),
                bytes_(name))


def linking_functions(p):
    b = p.function("link_fail", "Report why the libraries cannot be linked and stop.",
                   (("message", BYTES, "Reason."),))
    b.do("error", t("gubid: "))
    b.do("error", call("text_of", arg("message")))
    b.do("error", t("\n"))
    p.op("throw", **{"as": "unlinkable"}, exception=BUILTINS["not_found_exception"], result_type=INT)
    b.give("unlinkable")

    b = p.function("hold", "Keep bytes in a new text buffer.", (("data", BYTES, "Bytes."),),
                   result_intention="Text buffer.")
    kept = b.local("kept", call("text_buffer"), "Buffer.")
    b.do("put", kept, arg("data"))
    b.give(kept)

    b = p.function("held", "Return the bytes of a text buffer.", (("buffer", INT, "Text buffer."),),
                   result=BYTES, result_intention="Bytes.")
    b.give(call("json_range", arg("buffer"), i(8), call("word", arg("buffer"), i(0))))

    b = p.function("held_index", "Return where bytes are in a vector of text buffers, or -1.",
                   (("vector", INT, "Vector."), ("data", BYTES, "Bytes.")), result_intention="Index.")
    found = b.local("found", i(-1), "Index found.")
    at = b.local("at", i(0), "Index compared.")
    loop = b.loop(less(at, call("size", arg("vector"))))
    same, _ = loop.when(call("equals", call("held", call("item", arg("vector"), at)), arg("data")))
    same.assign(found, at)
    loop.assign(at, add(at, i(1)))
    b.give(found)

    path_functions(p)
    validation_functions(p)
    visiting_functions(p)
    checking_functions(p)


def path_functions(p):
    b = p.function("is_separator", "Return whether a byte separates path parts.", (("byte", INT, "Byte."),))
    b.give(either(equal(arg("byte"), i(47)), equal(arg("byte"), i(92))))

    b = p.function("normalize_path", "Remove '.' and '..' parts from a path, keeping '/' between parts.",
                   (("path", BYTES, "Path."),), result=BYTES, result_intention="Simpler path.")
    size = b.local("size", call("length", arg("path")), "Length of the path.")
    out = b.local("out", call("text_buffer"), "Result.")
    starts = b.local("starts", call("vector", i(0)), "Where each kept part starts in the result.")
    rooted = b.local("rooted", i(0), "Whether the path starts at the root.")
    leading, _ = b.when(less(i(0), size))
    first, _ = leading.when(call("is_separator", call("get", arg("path"), i(0))))
    first.assign(rooted, i(1))
    first.do("put", out, bytes_("/"))
    at = b.local("at", i(0), "Byte read.")
    loop = b.loop(less(at, size))
    end = loop.local("end", at, "End of the part.")
    scanning = loop.local("scanning", i(1), "Whether the part goes on.")
    scan = loop.loop(scanning)
    inside, outside = scan.when(less(end, size))
    outside.assign(scanning, i(0))
    separator, other = inside.when(call("is_separator", call("get", arg("path"), end)))
    separator.assign(scanning, i(0))
    other.assign(end, add(end, i(1)))
    part = loop.local("part", call("slice", arg("path"), at, sub(end, at)), "Part of the path.", BYTES)
    kept = loop.local("kept", both(ne(call("length", part), i(0)), not_(call("equals", part, bytes_(".")))),
                      "Whether the part is written.")
    up = loop.local("up", call("equals", part, bytes_("..")), "Whether it goes up.")
    going, _ = loop.when(both(up, less(i(0), call("size", starts))))
    last = going.local("last", call("item", starts, sub(call("size", starts), i(1))), "Previous part.")
    start = going.local("start", last, "Where the previous part is written.")
    skip, _ = going.when(call("is_separator", call("byte_in", out, start)))
    skip.assign(start, add(start, i(1)))
    previous = going.local("previous", call(
        "slice", call("held", out), start, sub(call("word", out, i(0)), start)), "Its name.", BYTES)
    real, _ = going.when(not_(call("equals", previous, bytes_(".."))))
    real.do("store_word", out, i(0), last)
    real.do("truncate", starts, sub(call("size", starts), i(1)))
    real.assign(kept, i(0))
    writing, _ = loop.when(kept)
    writing.do("push", starts, call("word", out, i(0)))
    further, _ = writing.when(less(i(1), call("size", starts)))
    further.do("put", out, bytes_("/"))
    writing.do("put", out, part)
    loop.assign(at, add(end, i(1)))
    result = b.local("result", call("held", out), "Normalized path.", BYTES)
    empty, _ = b.when(not_(call("length", result)))
    empty.assign(result, bytes_("."))
    b.do("release", starts)
    b.give(result)

    b = p.function("byte_in", "Return a byte of a text buffer.",
                   (("buffer", INT, "Text buffer."), ("at", INT, "Offset.")))
    b.give(call("get", call("held", arg("buffer")), arg("at")))

    b = p.function("folder_length", "Return the length of the folder part of a path.", (("path", BYTES, "Path."),))
    found = b.local("found", i(0), "Length.")
    at = b.local("at", i(0), "Byte compared.")
    loop = b.loop(less(at, call("length", arg("path"))))
    separator, _ = loop.when(call("is_separator", call("get", arg("path"), at)))
    separator.assign(found, add(at, i(1)))
    loop.assign(at, add(at, i(1)))
    b.give(found)

    b = p.function("beside", "Return the path named relative to the folder of a file.",
                   (("file", BYTES, "File."), ("name", BYTES, "Relative path.")),
                   result=BYTES, result_intention="Path.")
    b.give(call("normalize_path", call(
        "concat", call("slice", arg("file"), i(0), call("folder_length", arg("file"))), arg("name"))))

    b = p.function("is_relative", "Return whether a path is relative and not empty.", (("path", BYTES, "Path."),))
    size = b.local("size", call("length", arg("path")), "Length.")
    valid = b.local("valid", less(i(0), size), "Whether it is relative.")
    present, _ = b.when(valid)
    rooted, _ = present.when(call("is_separator", call("get", arg("path"), i(0))))
    rooted.assign(valid, i(0))
    drive, _ = present.when(less(i(1), size))
    lettered, _ = drive.when(equal(call("get", arg("path"), i(1)), i(58)))
    lettered.assign(valid, i(0))
    b.give(valid)

    b = p.function("read_manifest", "Read a manifest file.", (PATH,), result=BYTES, result_intention="Bytes.")
    text = b.local("text", bytes_(""), "File bytes.", BYTES)
    body, absent = b.attempt(BUILTINS["not_found_exception"])
    body.assign(text, call("read_file", call("text_of", arg("path"))))
    absent.do("link_fail", join("Library manifest not found: ", arg("path")))
    b.give(text)


def validation_functions(p):
    b = p.function("is_kind", "Return whether a node exists and has a kind.", (D, NODE, ("kind", INT, "Kind.")))
    found = b.local("matches", i(0), "Whether it matches.")
    present, _ = b.when(arg("node"))
    present.assign(found, equal(call("json_kind", arg("d"), arg("node")), arg("kind")))
    b.give(found)

    b = p.function("is_positive", "Return whether a node is a positive int64.", (D, NODE))
    positive = b.local("positive", i(0), "Whether it is.")
    present, _ = b.when(arg("node"))
    whole, _ = present.when(call("json_is_int", arg("d"), arg("node")))
    whole.assign(positive, less(i(0), call("json_int", arg("d"), arg("node"))))
    b.give(positive)

    b = p.function("text_is", "Return whether a node is a string with a value.",
                   (D, NODE, ("value", BYTES, "Expected value.")))
    same = b.local("same", i(0), "Whether it is.")
    string, _ = b.when(call("is_kind", arg("d"), arg("node"), i(STRING)))
    string.assign(same, call("equals", call("json_text", arg("d"), arg("node")), arg("value")))
    b.give(same)

    b = p.function("known_keys", "Return whether every member of an object has one of the names.",
                   (D, NODE, ("names", BYTES, "Names, each between spaces.")))
    known = b.local("known", i(1), "Whether all are known.")
    child = b.local("child", call("json_first", arg("d"), arg("node")), "Member.")
    loop = b.loop(child)
    spaced = loop.local("spaced", call("concat", bytes_(" "), call(
        "concat", call("json_key", arg("d"), child), bytes_(" "))), "Name between spaces.", BYTES)
    size = loop.local("size", call("length", spaced), "Length.")
    seen = loop.local("seen", i(0), "Whether the name is listed.")
    at = loop.local("at", i(0), "Offset compared.")
    scan = loop.loop(less(at, add(sub(call("length", arg("names")), size), i(1))))
    same, _ = scan.when(call("equals", call("slice", arg("names"), at, size), spaced))
    same.assign(seen, i(1))
    scan.assign(at, add(at, i(1)))
    loop.assign(known, both(known, seen))
    loop.assign(child, call("json_next", arg("d"), child))
    b.give(known)

    b = p.function("type_text", "Write a signature type of a manifest in one form; return whether valid.",
                   (D, NODE, OUT, ("depth", INT, "Aggregate depth.")))
    valid = b.local("valid", i(0), "Whether it is a type.")
    present, _ = b.when(arg("node"))
    kind = present.local("kind", call("json_kind", arg("d"), arg("node")), "Kind of the value.")
    named, _ = present.when(equal(kind, i(STRING)))
    name = named.local("name", call("json_text", arg("d"), arg("node")), "Type name.", BYTES)
    for type_name in _TYPE_NAMES.values():
        same, _ = named.when(call("equals", name, bytes_(type_name)))
        same.assign(valid, i(1))
    named.do("put", arg("out"), call("concat", bytes_("\""), call("concat", name, bytes_("\""))))
    nested, _ = present.when(both(equal(kind, i(OBJECT)), less(arg("depth"), i(100))))
    fields = nested.local("fields", call("json_member", arg("d"), arg("node"), bytes_("aggregate")), "Fields.")
    single, _ = nested.when(equal(call("json_size", arg("d"), arg("node")), i(1)))
    listed, _ = single.when(call("is_kind", arg("d"), fields, i(ARRAY)))
    listed.assign(valid, i(1))
    listed.do("put", arg("out"), bytes_("{\"aggregate\":["))
    child = listed.local("child", call("json_first", arg("d"), fields), "Field type.")
    loop = listed.loop(child)
    field = loop.local("field", call(
        "type_text", arg("d"), child, arg("out"), add(arg("depth"), i(1))), "Whether valid.")
    loop.assign(valid, both(valid, field))
    loop.do("put", arg("out"), bytes_(","))
    loop.assign(child, call("json_next", arg("d"), child))
    listed.do("put", arg("out"), bytes_("]}"))
    b.give(valid)

    b = p.function("signature_text", "Write a signature of a manifest in one form; return whether valid.",
                   (D, NODE, OUT))
    valid = b.local("valid", i(0), "Whether it is a signature.")
    object_, _ = b.when(call("is_kind", arg("d"), arg("node"), i(OBJECT)))
    parameters = object_.local("parameters", call(
        "json_member", arg("d"), arg("node"), bytes_("parameters")), "Parameter types.")
    result = object_.local("result", call("json_member", arg("d"), arg("node"), bytes_("result")),
                           "Result type.")
    two, _ = object_.when(equal(call("json_size", arg("d"), arg("node")), i(2)))
    listed, _ = two.when(both(call("is_kind", arg("d"), parameters, i(ARRAY)), result))
    listed.assign(valid, i(1))
    listed.do("put", arg("out"), bytes_("("))
    child = listed.local("child", call("json_first", arg("d"), parameters), "Parameter type.")
    loop = listed.loop(child)
    one = loop.local("one", call("type_text", arg("d"), child, arg("out"), i(0)), "Whether valid.")
    loop.assign(valid, both(valid, one))
    loop.do("put", arg("out"), bytes_(","))
    loop.assign(child, call("json_next", arg("d"), child))
    listed.do("put", arg("out"), bytes_(")"))
    last = listed.local("last", call("type_text", arg("d"), result, arg("out"), i(0)), "Whether valid.")
    listed.assign(valid, both(valid, last))
    b.give(valid)

    b = p.function("invalid_manifest", "Refuse a manifest.", (PATH,))
    b.do("link_fail", join("Invalid or incompatible library manifest: ", arg("path")))
    b.give(i(0))

    b = p.function("check_requirement_shape", "Refuse a manifest with a malformed requirement.",
                   (D, NODE, PATH))
    valid = b.local("valid", call("is_kind", arg("d"), arg("node"), i(OBJECT)), "Whether it is well formed.")
    object_, _ = b.when(valid)
    library = object_.local("library", call("json_member", arg("d"), arg("node"), bytes_("library_id")), "ID.")
    external = object_.local("external", call(
        "json_member", arg("d"), arg("node"), bytes_("external_id")), "Function ID.")
    source = object_.local("source", call("json_member", arg("d"), arg("node"), bytes_("source")), "Origin.")
    bundle = object_.local("bundle", call(
        "json_member", arg("d"), arg("node"), bytes_("bundle_version")), "Version.")
    signature = object_.local("signature", call(
        "json_member", arg("d"), arg("node"), bytes_("signature")), "Signature.")
    object_.assign(valid, both(
        call("known_keys", arg("d"), arg("node"), bytes_(f" {' '.join(REQUIREMENT_FIELDS)} ")),
        equal(call("json_size", arg("d"), arg("node")), i(len(REQUIREMENT_FIELDS)))))
    object_.assign(valid, both(valid, both(call("is_positive", arg("d"), library),
                                           call("is_positive", arg("d"), external))))
    complete, _ = object_.when(valid)
    given, absent = complete.when(source)
    absent.assign(valid, i(0))
    origin = given.local("origin", i(-1), "0 user, 1 standard.")
    number_, _ = given.when(call("is_kind", arg("d"), source, i(NUMBER)))
    whole, _ = number_.when(call("json_is_int", arg("d"), source))
    whole.assign(origin, call("json_int", arg("d"), source))
    given.assign(valid, i(0))
    yes, _ = given.when(equal(origin, i(1)))
    yes.assign(valid, both(call("is_positive", arg("d"), bundle), call("is_kind", arg("d"), signature, i(NULL))))
    no, _ = given.when(equal(origin, i(0)))
    scratch = no.local("scratch", call("text_buffer"), "Canonical signature.")
    shaped = no.local("shaped", call("signature_text", arg("d"), signature, scratch), "Whether valid.")
    no.assign(valid, both(shaped, call("is_kind", arg("d"), bundle, i(NULL))))
    wrong, _ = b.when(not_(valid))
    wrong.do("invalid_manifest", arg("path"))
    b.give(i(0))

    b = p.function("check_manifest", "Refuse a manifest that is malformed or built for another target.",
                   (L, D, PATH))
    root = b.local("root", call("json_root", arg("d")), "Root value.")
    valid = b.local("valid", call("is_kind", arg("d"), root, i(OBJECT)), "Whether it is well formed.")
    object_, _ = b.when(valid)
    object_.assign(valid, call("known_keys", arg("d"), root, bytes_(f" {' '.join(FIELDS)} ")))
    object_.assign(valid, both(valid, either(
        call("text_is", arg("d"), member("format", root), bytes_("gubid-static-library")),
        call("text_is", arg("d"), member("format", root), bytes_("gubid-shared-library")))))
    version = object_.local("version", i(0), "Format version.")
    numbered, _ = object_.when(call("is_positive", arg("d"), member("format_version", root)))
    numbered.assign(version, call("json_int", arg("d"), member("format_version", root)))
    object_.assign(valid, both(valid, both(equal(version, i(1)),
                                           call("is_positive", arg("d"), member("library_id", root)))))
    object_.assign(valid, both(valid, call("text_is", arg("d"), member("target", root),
                                           call("held", reg(TARGET)))))
    abi_known = object_.local("abi_known", i(0), "Whether the ABI is known.")
    typed = object_.local("typed", i(0), "Whether signatures are needed.")
    for abi in (*TYPED_ABIS, *NATIVE_ABIS):
        same, _ = object_.when(call("text_is", arg("d"), member("abi", root), bytes_(abi)))
        same.assign(abi_known, i(1))
    for abi in SIGNATURE_ABIS:
        same, _ = object_.when(call("text_is", arg("d"), member("abi", root), bytes_(abi)))
        same.assign(typed, i(1))
    object_.assign(valid, both(valid, abi_known))
    object_.assign(valid, both(valid, both(
        call("is_kind", arg("d"), member("exports", root), i(ARRAY)),
        call("is_kind", arg("d"), member("archive", root), i(STRING)))))
    complete, _ = object_.when(valid)
    archive = complete.local("archive", call("json_text", arg("d"), member("archive", root)), "Name.", BYTES)
    complete.assign(valid, call("is_relative", archive))
    exports = complete.local("exports", member("exports", root), "Exported IDs.")
    seen = complete.local("seen", call("vector", i(0)), "IDs seen, sorted.")
    child = complete.local("export", call("json_first", arg("d"), exports), "Exported ID.")
    loop = complete.loop(child)
    positive, negative = loop.when(call("is_positive", arg("d"), child))
    negative.assign(valid, i(0))
    fresh = positive.local("fresh", call("add_sorted", seen, call("json_int", arg("d"), child)), "New.")
    positive.assign(valid, both(valid, fresh))
    loop.assign(child, call("json_next", arg("d"), child))
    complete.do("release", seen)
    bundle = complete.local("bundle", member("bundle_version", root), "Bundle version.")
    versioned, _ = complete.when(bundle)
    versioned.assign(valid, both(valid, call("is_positive", arg("d"), bundle)))
    signatures = complete.local("signatures", member("signatures", root), "Signatures.")
    needed, unneeded = complete.when(typed)
    bare, _ = unneeded.when(signatures)
    bare.assign(valid, i(0))
    needed.assign(valid, both(valid, call("is_kind", arg("d"), signatures, i(OBJECT))))
    shaped, _ = needed.when(call("is_kind", arg("d"), signatures, i(OBJECT)))
    shaped.assign(valid, both(valid, equal(call("json_size", arg("d"), signatures),
                                           call("json_size", arg("d"), exports))))
    signature = shaped.local("signature", call("json_first", arg("d"), signatures), "Signature.")
    loop = shaped.loop(signature)
    scratch = loop.local("scratch", call("text_buffer"), "Canonical signature.")
    one = loop.local("one", call("signature_text", arg("d"), signature, scratch), "Whether valid.")
    loop.assign(valid, both(valid, one))
    loop.do("free", scratch)
    loop.assign(signature, call("json_next", arg("d"), signature))
    exported = shaped.local("exported", call("json_first", arg("d"), exports), "Exported ID.")
    listed = shaped.loop(both(valid, exported))
    present = listed.local("present", call("json_member", arg("d"), signatures, call(
        "bytes_of", call("format", call("json_int", arg("d"), exported)))), "Its signature.")
    listed.assign(valid, ne(present, i(0)))
    listed.assign(exported, call("json_next", arg("d"), exported))
    for name, check in (("dependencies", "path"), ("requirements", "requirement")):
        items = complete.local(f"{name}_items", member(name, root), "Listed entries.")
        given, _ = complete.when(items)
        given.assign(valid, both(valid, call("is_kind", arg("d"), items, i(ARRAY))))
        array, _ = given.when(call("is_kind", arg("d"), items, i(ARRAY)))
        entry = array.local(f"{name}_entry", call("json_first", arg("d"), items), "Entry.")
        loop = array.loop(entry)
        if check == "path":
            string, other = loop.when(call("is_kind", arg("d"), entry, i(STRING)))
            other.assign(valid, i(0))
            relative = string.local("relative", call("is_relative", call("json_text", arg("d"), entry)),
                                    "Whether relative.")
            string.assign(valid, both(valid, relative))
        else:
            loop.do("check_requirement_shape", arg("d"), entry, arg("path"))
        loop.assign(entry, call("json_next", arg("d"), entry))
    wrong, _ = b.when(not_(valid))
    wrong.do("invalid_manifest", arg("path"))
    b.give(i(0))


def visiting_functions(p):
    b = p.function("member_int", "Return an integer member of a manifest, or 0.",
                   (D, ("name", BYTES, "Member name.")))
    value = b.local("value", i(0), "Value.")
    found = b.local("found", call("json_member", arg("d"), call("json_root", arg("d")), arg("name")), "Member.")
    present, _ = b.when(found)
    present.assign(value, call("json_int", arg("d"), found))
    b.give(value)

    b = p.function("member_text", "Return a string member of a manifest.",
                   (D, ("name", BYTES, "Member name.")), result=BYTES, result_intention="Text.")
    b.give(call("json_text", arg("d"), call(
        "json_member", arg("d"), call("json_root", arg("d")), arg("name"))))

    b = p.function(
        "standard_copy", "Return whether two manifests are builds of the same standard library.",
        (("first", INT, "Earlier manifest."), ("d", INT, "Later manifest."),
         ("first_archive", BYTES, "Earlier binary."), ("archive", BYTES, "Later binary.")))
    same = b.local("same", both(
        less(i(0), call("member_int", arg("first"), bytes_("bundle_version"))),
        equal(call("member_int", arg("first"), bytes_("bundle_version")),
              call("member_int", arg("d"), bytes_("bundle_version")))), "Whether the same version.")
    versioned, _ = b.when(same)
    for field in ("format", "abi"):
        versioned.assign(same, both(same, call(
            "equals", call("member_text", arg("first"), bytes_(field)),
            call("member_text", arg("d"), bytes_(field)))))
    # A shared library is found by its file name, which must then be the same.
    shared, _ = versioned.when(call(
        "text_is", arg("d"), member("format"), bytes_("gubid-shared-library")))
    shared.assign(same, both(same, call(
        "equals",
        call("slice", arg("first_archive"), call("folder_length", arg("first_archive")), sub(
            call("length", arg("first_archive")), call("folder_length", arg("first_archive")))),
        call("slice", arg("archive"), call("folder_length", arg("archive")), sub(
            call("length", arg("archive")), call("folder_length", arg("archive")))))))
    b.give(same)

    b = p.function("visit_library", "Read a manifest and its dependencies into the registry.", (L, PATH))
    cycle, _ = b.when(less(i(-1), call("held_index", reg(VISITING), arg("path"))))
    cycle.do("link_fail", join("Cyclic library dependencies: ", arg("path")))
    fresh, _ = b.when(less(call("held_index", reg(VISITED), arg("path")), i(0)))
    fresh.do("push", reg(VISITING), call("hold", arg("path")))
    text = fresh.local("text", call("read_manifest", arg("path")), "Manifest bytes.", BYTES)
    d = fresh.local("d", call("json_parse", text), "Manifest.")
    broken, _ = fresh.when(call("json_error", d))
    broken.do("invalid_manifest", arg("path"))
    fresh.do("check_manifest", arg("l"), d, arg("path"))
    library = fresh.local("library", call("member_int", d, bytes_("library_id")), "Library ID.")
    archive = fresh.local("archive", call("beside", arg("path"), call("member_text", d, bytes_("archive"))),
                          "Path of the binary.", BYTES)
    present, absent = fresh.when(call("file_exists", call("text_of", archive)))
    absent.do("link_fail", join("Library archive not found: ", archive))
    previous = fresh.local("previous", i(-1), "Index of an earlier library with the ID.")
    at = fresh.local("at", i(0), "Library compared.")
    loop = fresh.loop(less(at, call("size", reg(IDS))))
    same, _ = loop.when(equal(call("item", reg(IDS), at), library))
    same.assign(previous, at)
    loop.assign(at, add(at, i(1)))
    copy, first = fresh.when(less(i(-1), previous))
    # The same library named by two paths is linked once.
    identical = copy.local("identical", call(
        "equals", text, call("held", call("item", reg(TEXTS), previous))), "Whether the manifests match.")
    matching, _ = copy.when(identical)
    matching.assign(identical, call("equals", call("read_file", call("text_of", archive)), call(
        "read_file", call("text_of", call("held", call("item", reg(ARCHIVES), previous))))))
    replaced = copy.local("replaced", call(
        "standard_copy", call("item", reg(DOCS), previous), d,
        call("held", call("item", reg(ARCHIVES), previous)), archive), "Whether another build of it.")
    differs, _ = copy.when(not_(either(identical, replaced)))
    differs.do("link_fail", join("Duplicate library ID: ", number(library)))
    index = first.local("index", call("size", reg(IDS)), "Index of the library.")
    first.do("push", reg(IDS), library)
    first.do("push", reg(DOCS), d)
    first.do("push", reg(TEXTS), call("hold", text))
    first.do("push", reg(ARCHIVES), call("hold", archive))
    first.do("push", reg(SHARED), call("text_is", d, member("format", doc=d), bytes_("gubid-shared-library")))
    dependencies = first.local("dependencies", member("dependencies", doc=d), "Dependencies.")
    listed, _ = first.when(dependencies)
    entry = listed.local("entry", call("json_first", d, dependencies), "Dependency.")
    loop = listed.loop(entry)
    loop.do("visit_library", arg("l"), call("beside", arg("path"), call("json_text", d, entry)))
    loop.assign(entry, call("json_next", d, entry))
    first.do("push", reg(ORDER), index)
    fresh.do("truncate", reg(VISITING), sub(call("size", reg(VISITING)), i(1)))
    fresh.do("push", reg(VISITED), call("hold", arg("path")))
    b.give(i(0))


def checking_functions(p):
    b = p.function("library_index", "Return the registry index of a library, or -1.",
                   (L, ("library", INT, "Library ID.")))
    found = b.local("found", i(-1), "Index.")
    at = b.local("at", i(0), "Library compared.")
    loop = b.loop(less(at, call("size", reg(IDS))))
    same, _ = loop.when(equal(call("item", reg(IDS), at), arg("library")))
    same.assign(found, at)
    loop.assign(at, add(at, i(1)))
    b.give(found)

    b = p.function("exporting", "Return the manifest that exports a function, refusing when there is none.",
                   (L, ("library", INT, "Library ID."), ("external", INT, "Function ID.")),
                   result_intention="JSON document.")
    index = b.local("index", call("library_index", arg("l"), arg("library")), "Registry index.")
    d = b.local("d", i(0), "Manifest.")
    found = b.local("found", i(0), "Whether it is exported.")
    present, _ = b.when(less(i(-1), index))
    present.assign(d, call("item", reg(DOCS), index))
    child = present.local("child", call("json_first", d, member("exports", doc=d)), "Exported ID.")
    loop = present.loop(child)
    same, _ = loop.when(equal(call("json_int", d, child), arg("external")))
    same.assign(found, i(1))
    loop.assign(child, call("json_next", d, child))
    missing, _ = b.when(not_(found))
    missing.do("link_fail", join("Missing library ", number(arg("library")), " external function ",
                                 number(arg("external"))))
    b.give(d)

    b = p.function("check_call", "Refuse a user library that does not export the imported signature.",
                   (L, ("library", INT, "Library ID."), ("external", INT, "Function ID."),
                    ("expected", BYTES, "Signature as imported.")))
    d = b.local("d", call("exporting", arg("l"), arg("library"), arg("external")), "Manifest.")
    typed = b.local("typed", i(0), "Whether the library is a user one.")
    for abi in TYPED_ABIS:
        same, _ = b.when(call("text_is", d, member("abi", doc=d), bytes_(abi)))
        same.assign(typed, i(1))
    native, _ = b.when(not_(typed))
    native.do("link_fail", join("Invalid or incompatible library manifest for library ",
                                number(arg("library"))))
    actual = b.local("actual", call("text_buffer"), "Exported signature.")
    signatures = b.local("signatures", member("signatures", doc=d), "Signatures.")
    listed, plain = b.when(signatures)
    listed.do("signature_text", d, call("json_member", d, signatures, call(
        "bytes_of", call("format", arg("external")))), actual)
    plain.do("put", actual, bytes_("()\"int64\""))
    different, _ = b.when(not_(call("equals", call("held", actual), arg("expected"))))
    different.do("link_fail", join("Incompatible signature for library ", number(arg("library")),
                                   " external function ", number(arg("external"))))
    b.give(i(0))

    b = p.function("program_type", "Write an imported type as the manifests do.",
                   (("s", INT, "State of the command."), ("type", INT, "Type."), OUT))
    for type_id, name in _TYPE_NAMES.items():
        same, _ = b.when(equal(arg("type"), i(type_id)))
        same.do("put", arg("out"), bytes_(f'"{name}"'))
    aggregate, _ = b.when(call("is_aggregate", arg("type")))
    aggregate.do("put", arg("out"), bytes_("{\"aggregate\":["))
    total = aggregate.local("total", call("edge_count", arg("s"), arg("type")), "Number of fields.")
    at = aggregate.local("at", i(0), "Field.")
    loop = aggregate.loop(less(at, total))
    loop.do("program_type", arg("s"), call("child", arg("s"), arg("type"), at), arg("out"))
    loop.do("put", arg("out"), bytes_(","))
    loop.assign(at, add(at, i(1)))
    aggregate.do("put", arg("out"), bytes_("]}"))
    b.give(i(0))

    b = p.function("check_requirements", "Check what each library of the graph needs from the others.",
                   (L, ("version", INT, "Bundle version of the embedded standard libraries."),
                    ("standard", INT, "Sorted standard libraries of the program.")))
    at = b.local("at", i(0), "Library checked.")
    loop = b.loop(less(at, call("size", reg(DOCS))))
    d = loop.local("d", call("item", reg(DOCS), at), "Manifest.")
    needed = loop.local("needed", member("requirements", doc=d), "Requirements.")
    listed, _ = loop.when(needed)
    entry = listed.local("entry", call("json_first", d, needed), "Requirement.")
    each = listed.loop(entry)
    library = each.local("library", call("json_int", d, call(
        "json_member", d, entry, bytes_("library_id"))), "Library ID.")
    external = each.local("external", call("json_int", d, call(
        "json_member", d, entry, bytes_("external_id"))), "Function ID.")
    origin = each.local("origin", call("json_int", d, call(
        "json_member", d, entry, bytes_("source"))), "0 user, 1 standard.")
    user, standard = each.when(equal(origin, i(0)))
    expected = user.local("expected", call("text_buffer"), "Signature needed.")
    user.do("signature_text", d, call("json_member", d, entry, bytes_("signature")), expected)
    user.do("check_call", arg("l"), library, external, call("held", expected))
    wanted = standard.local("wanted", call("json_int", d, call(
        "json_member", d, entry, bytes_("bundle_version"))), "Bundle version needed.")
    provided, missing = standard.when(less(i(-1), call("library_index", arg("l"), library)))
    other = provided.local("other", call("exporting", arg("l"), library, external), "Provider.")
    mismatch, _ = provided.when(ne(call("member_int", other, bytes_("bundle_version")), wanted))
    mismatch.do("link_fail", join("Invalid or incompatible library manifest for library ", number(library)))
    stale, current = missing.when(ne(wanted, arg("version")))
    stale.do("link_fail", join("Missing library ", number(library), " external function ", number(external)))
    current.do("add_sorted", reg(EXTRA), library)
    direct = standard.local("direct", call("lower_bound", arg("standard"), library), "Place in the program.")
    needs = standard.local("needs", i(1), "Whether the program lacks the library.")
    inside, _ = standard.when(less(direct, call("size", arg("standard"))))
    inside.assign(needs, ne(call("item", arg("standard"), direct), library))
    added, _ = standard.when(needs)
    added.do("add_sorted", reg(CLEANUP), library)
    each.assign(entry, call("json_next", d, entry))
    loop.assign(at, add(at, i(1)))
    b.give(i(0))

    b = p.function("link_libraries", "Read and check the library graph of a program.",
                   (("s", INT, "State of the command."), ("manifests", INT, "Vector of manifest paths."),
                    ("target", TEXT, "Target of the C compiler."),
                    ("imports", INT, "Vector of user signatures of the program."),
                    ("standard", INT, "Sorted standard libraries of the program."),
                    ("libraries", INT, "Libraries of the standard functions imported."),
                    ("externals", INT, "Function IDs of the standard functions imported."),
                    ("version", INT, "Bundle version of the embedded standard libraries.")),
                   result_intention="Registry.")
    made = b.local("made", call("allocate", i(8 * len(LIST_WORDS) + 8)), "Registry.")
    b.do("store_word", made, i(8 * TARGET), call("hold", call("bytes_of", arg("target"))))
    for slot in LIST_WORDS:
        b.do("store_word", made, i(8 * slot), call("vector", i(0)))
    roots = b.local("roots", call("vector", i(0)), "Root paths.")
    at = b.local("at", i(0), "Manifest.")
    loop = b.loop(less(at, call("size", arg("manifests"))))
    path = loop.local("path", call("normalize_path", call("held", call("item", arg("manifests"), at))),
                      "Manifest path.", BYTES)
    twice, _ = loop.when(less(i(-1), call("held_index", roots, path)))
    twice.do("link_fail", join("Duplicate library ID in manifest: ", path))
    loop.do("push", roots, call("hold", path))
    loop.do("visit_library", made, path)
    loop.assign(at, add(at, i(1)))
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", arg("imports"))))
    signature = loop.local("signature", call("item", arg("imports"), at), "Library, function and types.")
    total = loop.local("total", call("size", signature), "Number of values.")
    expected = loop.local("expected", call("text_buffer"), "Signature imported.")
    loop.do("put", expected, bytes_("("))
    part = loop.local("part", i(2), "Parameter.")
    parameters = loop.loop(less(part, sub(total, i(1))))
    parameters.do("program_type", arg("s"), call("item", signature, part), expected)
    parameters.do("put", expected, bytes_(","))
    parameters.assign(part, add(part, i(1)))
    loop.do("put", expected, bytes_(")"))
    loop.do("program_type", arg("s"), call("item", signature, sub(total, i(1))), expected)
    loop.do("check_call", made, call("item", signature, i(0)), call("item", signature, i(1)),
            call("held", expected))
    loop.assign(at, add(at, i(1)))
    # Standard functions of the program that the graph provides.
    b.assign(at, i(0))
    loop = b.loop(less(at, call("size", arg("libraries"))))
    library = loop.local("library", call("item", arg("libraries"), at), "Library ID.")
    used = loop.local("used", call("lower_bound", arg("standard"), library), "Place among standard ones.")
    is_standard = loop.local("is_standard", i(0), "Whether it is a standard library.")
    within, _ = loop.when(less(used, call("size", arg("standard"))))
    within.assign(is_standard, equal(call("item", arg("standard"), used), library))
    index = loop.local("index", call("library_index", made, library), "Registry index.")
    provided, _ = loop.when(both(is_standard, less(i(-1), index)))
    d = provided.local("d", call("exporting", made, library, call("item", arg("externals"), at)), "Manifest.")
    stale, _ = provided.when(ne(call("member_int", d, bytes_("bundle_version")), arg("version")))
    stale.do("link_fail", join("Invalid or incompatible library manifest for library ", number(library)))
    loop.assign(at, add(at, i(1)))
    b.do("check_requirements", made, arg("version"), arg("standard"))
    b.do("release", roots)
    b.give(made)

    b = p.function("add_cleanups", "Release the resources of standard libraries that only libraries use.",
                   (("unit", INT, "Text buffer of the C file."), ("needed", INT, "Sorted library IDs.")),
                   result_intention="Text buffer of the C file.")
    declarations = b.local("declarations", call("text_buffer"), "Declarations.")
    calls = b.local("calls", call("text_buffer"), "Calls.")
    at = b.local("at", i(0), "Library.")
    loop = b.loop(less(at, call("size", arg("needed"))))
    library = loop.local("library", call("item", arg("needed"), at), "Library ID.")
    for library_id, name in CLEANUPS.items():
        same, _ = loop.when(equal(library, i(library_id)))
        same.do("put", declarations, bytes_(f"extern void gubid_{name}_cleanup(void);\n"))
        between, _ = same.when(call("word", calls, i(0)))
        between.do("put", calls, bytes_(" "))
        same.do("put", calls, bytes_(f"gubid_{name}_cleanup();"))
    loop.assign(at, add(at, i(1)))
    result = b.local("result", arg("unit"), "C file.")
    some, _ = b.when(call("word", calls, i(0)))
    some.assign(result, declarations)
    source = some.local("source", call("held", arg("unit")), "C text without them.", BYTES)
    marker = some.local("marker", bytes_(MARKER), "Place of the calls.", BYTES)
    size = some.local("size", call("length", marker), "Length of the marker.")
    total = some.local("total", call("length", source), "Length of the text.")
    start = some.local("start", i(0), "Start of the text not yet copied.")
    position = some.local("position", i(0), "Byte compared.")
    scan = some.loop(less(position, add(sub(total, size), i(1))))
    found = scan.local("found", i(0), "Whether the marker starts here.")
    slash, _ = scan.when(equal(call("get", source, position), i(47)))
    slash.assign(found, call("equals", call("slice", source, position, size), marker))
    matched, other = scan.when(found)
    matched.do("put", result, call("slice", source, start, sub(position, start)))
    matched.do("put", result, call("held", calls))
    matched.assign(position, add(position, size))
    matched.assign(start, position)
    other.assign(position, add(position, i(1)))
    some.do("put", result, call("slice", source, start, sub(total, start)))
    b.give(result)
