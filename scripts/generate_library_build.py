"""Author `gubid library-build`: compile a user library with its manifest and C header.

The outputs and the manifest follow `python3 -m gubid library-build`; keep both
aligned. Standard libraries are compiled from the sources embedded in `gubid`
into ROOT/compiled-data/stdlib, and linked libraries are checked and listed
with the functions of `generate_linking.py`.
"""

from gubid.build import ABI, AGGREGATE_ABI, HANDLE_ABI, NESTED_AGGREGATE_ABI, TYPED_ABI, _TYPE_NAMES
from gubid.stdlib import CACHE_VERSION, catalog, native_intentions_source
from scripts import generate_linking as link
from scripts.generate_compiler import (
    BUILD_FLAGS, C_COMPILERS, DECLARATIONS, EXPORT_IDS, EXPORT_TARGETS, EXTERN_BUNDLES, EXTERN_LIBRARIES,
    EXTERNS, INT64_TYPE, RECORD, SESSION, SOURCE_CHUNK, STANDARD_USED, STATE, UNIT, USER_SIGNATURES,
    number, put_all, puts, slot)
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, sub, t
from scripts.generate_views import DEFINITIONS, RAISES
from scripts.graph_apply_common import join

LIBRARY_USAGE = ("usage: gubid library-build DIRECTORY --name NAME [--link static|shared] "
                 "[--library MANIFEST]\n                            [--output ROOT] [--cc CC] [--ar AR]\n")


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def not_(value):
    return {"not": value}


def bytes_(value):
    return call("bytes_of", t(value))


def text_of(value):
    return call("text_of", value)


def num(value):
    return ("number", value)


def state(index):
    return call("word", arg("s"), i(8 * index))


def graph(registry, index):
    return call("word", registry, i(8 * index))


def command(b, name, *parts):
    """Build a command line: strings and text expressions become arguments."""
    value = b.local(name, bytes_(""), "Command, each argument ended by a zero byte.", BYTES)
    for part in parts:
        b.assign(value, call("argument_of", value, t(part) if isinstance(part, str) else part))
    return value


def library_build_functions(p):
    """Author the functions of the library-build command."""
    helper_functions(p)
    standard_library_functions(p)
    manifest_functions(p)

    b = p.function("library_build_command", "Run library-build DIRECTORY --name NAME [options].",
                   result_intention="Exit status.")
    count = b.local("count", call("count"), "Number of arguments.")
    name = b.local("build_name", t(""), "Build name.", TEXT)
    root = b.local("build_root", t("build"), "Output folder.", TEXT)
    compiler = b.local("chosen_compiler", t(""), "C compiler asked for.", TEXT)
    archiver = b.local("chosen_archiver", t(""), "Archiver asked for.", TEXT)
    linkage = b.local("chosen_linkage", t("static"), "static or shared.", TEXT)
    valid = b.local("options_valid", less(i(1), count), "Whether the options are understood.")
    manifests = b.local("manifests", call("vector", i(0)), "Paths of the library manifests.")
    at = b.local("option_at", i(2), "Option being read.")
    loop = b.loop(less(at, count))
    option = loop.local("option", call("bytes_of", call("argument", at)), "Option name.", BYTES)
    known = loop.local("option_known", i(0), "Whether the option is complete.")
    complete, _ = loop.when(less(add(at, i(1)), count))
    for flag, variable in (("--name", name), ("--output", root), ("--cc", compiler),
                           ("--ar", archiver), ("--link", linkage)):
        matching, _ = complete.when(call("equals", option, bytes_(flag)))
        matching.assign(variable, call("argument", add(at, i(1))))
        matching.assign(known, i(1))
    given, _ = complete.when(call("equals", option, bytes_("--library")))
    given.do("push", manifests, call("hold", call("bytes_of", call("argument", add(at, i(1))))))
    given.assign(known, i(1))
    loop.assign(valid, both(valid, known))
    loop.assign(at, add(at, i(2)))
    shared = b.local("shared_linkage", call("equals", call("bytes_of", linkage), bytes_("shared")),
                     "Whether a shared library is built.")
    linked_static = b.local("static_linkage", call("equals", call("bytes_of", linkage), bytes_("static")),
                            "Whether a static library is built.")
    wrong, _ = b.when(not_(both(both(valid, either(shared, linked_static)),
                                call("length", call("bytes_of", name)))))
    wrong.do("error", t(LIBRARY_USAGE))
    wrong.give(i(2))
    unnamed, _ = b.when(not_(call("check_name", call("bytes_of", name))))
    unnamed.do("error", t("gubid: Build name must use only letters, digits, underscores or hyphens\n"))
    unnamed.give(i(1))
    silent, _ = b.when(not_(call("length", call("bytes_of", archiver))))
    silent.assign(archiver, call("environment", t("GUBID_AR")))
    plain, _ = b.when(not_(call("length", call("bytes_of", archiver))))
    plain.assign(archiver, t("ar"))
    silent, _ = b.when(not_(call("length", call("bytes_of", compiler))))
    silent.assign(compiler, call("environment", t("GUBID_CC")))
    s = b.local("compiled", call("compile_database", call("argument", i(1)), i(1)), "State.")
    cc = b.local("cc", call("library_compiler", compiler), "C compiler used.", TEXT)
    none, _ = b.when(not_(call("length", call("bytes_of", cc))))
    none.do("error", t("gubid: no C compiler could tell its target (tried "))
    asked, default = none.when(call("length", call("bytes_of", compiler)))
    asked.do("error", compiler)
    default.do("error", t(", ".join(C_COMPILERS)))
    none.do("error", t("); name one with --cc or the GUBID_CC variable.\n"))
    none.give(i(1))
    b.give(call("library_build", s, name, root, cc, archiver, shared, manifests))

    b = p.function("library_build", "Compile, check and write a library after its database is compiled.",
                   (STATE, ("name", TEXT, "Build name."), ("root", TEXT, "Output folder."),
                    ("cc", TEXT, "C compiler."), ("ar", TEXT, "Archiver."),
                    ("shared", INT, "Whether a shared library is built."),
                    ("manifests", INT, "Vector of the manifest paths.")), result_intention="Exit status.")
    session = b.local("session", state(SESSION), "Record session.")
    record = b.local("record", state(RECORD), "Record buffer.")
    b.do("load", session, record, i(1), i(1))
    library = b.local("library", call("word", record, i(32)), "Library ID.")
    target = b.local("target", call("compiler_target", arg("cc")), "Compiler target.", BYTES)
    suffix = b.local("suffix", call("shared_suffix", target), "Shared library suffix.", BYTES)
    unsupported, _ = b.when(both(arg("shared"), not_(call("length", suffix))))
    unsupported.do("error", t("gubid: Shared libraries are not supported for target: "))
    unsupported.do("error", text_of(target))
    unsupported.do("error", t("\n"))
    unsupported.give(i(1))

    imports = b.local("imports", state(EXTERN_LIBRARIES), "Libraries of the imports, sorted.")
    bundles = b.local("bundles", state(EXTERN_BUNDLES), "Bundle versions of the standard imports.")
    version = b.local("version", i(0), "Bundle version of the standard imports.")
    mixed = b.local("mixed", i(0), "Whether standard imports use several bundle versions.")
    at = b.local("import_at", i(0), "Import.")
    loop = b.loop(less(at, call("size", imports)))
    own, _ = loop.when(equal(call("item", imports, at), library))
    own.do("error", t("gubid: Library "))
    own.do("error", call("format", library))
    own.do("error", t(" cannot depend on itself\n"))
    own.give(i(1))
    bundle = loop.local("bundle", call("item", bundles, at), "Bundle version, 0 for a user library.")
    standard, _ = loop.when(bundle)
    first, later = standard.when(not_(version))
    first.assign(version, bundle)
    differs, _ = later.when(not_(equal(version, bundle)))
    differs.assign(mixed, i(1))
    loop.assign(at, add(at, i(1)))
    several, _ = b.when(mixed)
    several.do("error", t("gubid: standard functions of several library bundle versions are not supported; "
                          "use python3 -m gubid library-build\n"))
    several.give(i(1))
    unused, _ = b.when(not_(version))
    unused.assign(version, i(catalog()["bundle_version"]))

    build = b.local("data_folder", join(call("bytes_of", arg("root")), "/compiled-data"),
                    "Folder of the generated data.", BYTES)
    base = b.local("base_name", join(build, "/", call("bytes_of", arg("name"))),
                   "Start of the generated file names.", BYTES)
    source = b.local("source_path", text_of(join(base, ".c")), "Generated C file.", TEXT)
    object_file = b.local("object_path", text_of(join(base, ".o")), "Object file.", TEXT)
    manifest = b.local("manifest_path", text_of(join(base, ".library.json")), "Manifest.", TEXT)
    outputs = b.local("output_folder", join(call("bytes_of", arg("root")), "/test-versions/"),
                      "Folder of the library and header.", BYTES)
    header_path = b.local("header_path", text_of(join(outputs, call("bytes_of", arg("name")), ".h")),
                          "C header.", TEXT)
    artifact = b.local("artifact", join("lib", call("bytes_of", arg("name")), ".a"), "File name.", BYTES)
    dynamic, _ = b.when(arg("shared"))
    dynamic.assign(artifact, join("gubid-lib-", num(library), "-", call("bytes_of", arg("name")), suffix))
    archive = b.local("archive_path", text_of(join(outputs, artifact)), "Library file.", TEXT)
    taken = b.local("taken", call("file_exists", source), "Whether the version exists.")
    for path in (object_file, manifest, archive, header_path):
        b.assign(taken, either(taken, call("file_exists", path)))
    existing, _ = b.when(taken)
    existing.do("error", t("gubid: Build version '"))
    existing.do("error", arg("name"))
    existing.do("error", t("' already exists; choose another --name\n"))
    existing.give(i(1))

    user = b.local("user_signatures", state(USER_SIGNATURES), "Signatures of the user imports.")
    used = b.local("used", state(STANDARD_USED), "Standard libraries of the imports.")
    externals = b.local("externals", state(EXTERNS), "Function IDs of the imports.")
    registry = b.local("registry", i(0), "Library graph.")
    linked, refused = b.attempt(t_not_found())
    refused.give(i(1))
    linked.assign(registry, call("link_libraries", arg("s"), arg("manifests"), text_of(target), user,
                                 used, imports, externals, version))
    shared_standard = b.local("shared_standard", arg("shared"), "Whether standard libraries are shared.")
    at = b.local("graph_at", i(0), "Library of the graph.")
    loop = b.loop(less(at, call("size", graph(registry, link.IDS))))
    dynamic_item = loop.local("is_shared", call("item", graph(registry, link.SHARED), at), "Whether shared.")
    versioned = loop.local("item_bundle", call(
        "member_int", call("item", graph(registry, link.DOCS), at), bytes_("bundle_version")), "Version.")
    standard, _ = loop.when(both(dynamic_item, versioned))
    standard.assign(shared_standard, i(1))
    static_item, _ = loop.when(both(arg("shared"), not_(dynamic_item)))
    static_item.do("error", t("gubid: Shared libraries require shared dependencies\n"))
    static_item.give(i(1))
    loop.assign(at, add(at, i(1)))

    needed = b.local("needed", call("vector", i(0)), "Standard libraries to compile, sorted.")
    for name_, vector in (("direct", used), ("extra", graph(registry, link.EXTRA))):
        listed = b.local(f"{name_}_list", vector, "Standard libraries.")
        at_ = b.local(f"{name_}_at", i(0), "Library being listed.")
        loop = b.loop(less(at_, call("size", listed)))
        one = loop.local(f"{name_}_library", call("item", listed, at_), "Library ID.")
        missing, _ = loop.when(less(call("library_index", registry, one), i(0)))
        missing.do("add_sorted", needed, one)
        loop.assign(at_, add(at_, i(1)))
    compiled = b.local("standard_manifests", call("vector", i(0)), "Manifests of the standard libraries.")
    at = b.local("needed_at", i(0), "Standard library being compiled.")
    loop = b.loop(less(at, call("size", needed)))
    built = loop.local("built", call(
        "build_standard", call("item", needed, at), version, shared_standard, arg("root"), target,
        arg("cc"), arg("ar")), "Manifest path, or empty.", BYTES)
    failed, _ = loop.when(not_(call("length", built)))
    failed.give(i(1))
    loop.do("push", compiled, call("hold", built))
    loop.assign(at, add(at, i(1)))
    together = b.local("together", call("vector", i(0)), "Standard then user manifests.")
    listing = b.local("listing", call("vector", i(0)), "User then standard manifests.")
    for name_, first_, second_ in (("standard", compiled, together), ("user", arg("manifests"), together),
                                   ("listed_user", arg("manifests"), listing),
                                   ("listed_standard", compiled, listing)):
        at_ = b.local(f"{name_}_copy_at", i(0), "Manifest being listed.")
        loop = b.loop(less(at_, call("size", first_)))
        loop.do("push", second_, call("item", first_, at_))
        loop.assign(at_, add(at_, i(1)))
    linked, refused = b.attempt(t_not_found())
    refused.give(i(1))
    linked.assign(registry, call("link_libraries", arg("s"), together, text_of(target), user,
                                 used, imports, externals, version))
    program = b.local("archive_bytes", call("bytes_of", archive), "Library file.", BYTES)
    deploying, _ = b.when(arg("shared"))
    checked, refused = deploying.attempt(t_not_found())
    refused.give(i(1))
    checked.do("deploy_libraries", registry, program, i(0))

    b.do("make_parents", call("bytes_of", source))
    b.do("make_parents", program)
    b.do("write_file", source, state(UNIT))
    compiling = command(b, "compiling", arg("cc"), *BUILD_FLAGS)
    position_independent, _ = b.when(both(arg("shared"), not_(call("equals", suffix, bytes_(".dll")))))
    position_independent.assign(compiling, call("argument_of", compiling, t("-fPIC")))
    for part in ("-c", source, "-o", object_file):
        b.assign(compiling, call("argument_of", compiling, t(part) if isinstance(part, str) else part))
    status = b.local("compile_status", call("run_compiler", compiling), "Exit status.")
    failed, _ = b.when(status)
    failed.do("error", t("gubid: Library tool failed\n"))
    failed.give(i(1))

    static_build, shared_build = b.when(not_(arg("shared")))
    flags = static_build.local("archive_flags", t("rcsD"), "Archiver operation.", TEXT)
    mac, _ = static_build.when(call("equals", suffix, bytes_(".dylib")))
    mac.assign(flags, t("rcs"))
    archiving = command(static_build, "archiving", arg("ar"), flags, archive, object_file)
    static_build.assign(status, call("run_compiler", archiving))
    linking = command(shared_build, "linking", arg("cc"))
    shared_build.assign(linking, call("shared_flags", linking, target, artifact))
    shared_build.assign(linking, call("argument_of", linking, object_file))
    order = shared_build.local("order", graph(registry, link.ORDER), "Libraries, dependencies first.")
    left = shared_build.local("left", call("size", order), "Libraries still to list.")
    loop = shared_build.loop(less(i(0), left))
    loop.assign(left, sub(left, i(1)))
    entry = loop.local("entry", call("item", order, left), "Registry index.")
    loop.assign(linking, call("argument_of", linking, text_of(call("held", call(
        "item", graph(registry, link.ARCHIVES), entry)))))
    rpath, _ = shared_build.when(both(call("size", order), not_(call("equals", suffix, bytes_(".dll")))))
    mac, other = rpath.when(call("equals", suffix, bytes_(".dylib")))
    mac.assign(linking, call("argument_of", linking, t("-Wl,-rpath,@loader_path")))
    other.assign(linking, call("argument_of", linking, t("-Wl,-rpath,$ORIGIN")))
    shared_build.assign(linking, call("argument_of", linking, t("-o")))
    shared_build.assign(linking, call("argument_of", linking, archive))
    shared_build.assign(status, call("run_compiler", linking))
    failed, _ = b.when(status)
    failed.do("error", t("gubid: Library tool failed\n"))
    failed.give(i(1))
    deploying, _ = b.when(arg("shared"))
    checked, refused = deploying.attempt(t_not_found())
    refused.give(i(1))
    checked.do("deploy_libraries", registry, program, i(1))

    errors = b.local("errors", call("export_errors", arg("s")), "Exception names of each export.")
    notes = b.local("notes", call("vector", i(0)), "Exception names of each export, joined.")
    at = b.local("noted", i(0), "Export.")
    loop = b.loop(less(at, call("size", errors)))
    names = loop.local("names", call("item", errors, at), "Names of the export.")
    note = loop.local("note", call("text_buffer"), "Joined names.")
    each = loop.local("name_at", i(0), "Name.")
    joining = loop.loop(less(each, call("size", names)))
    later, _ = joining.when(each)
    puts(later, note, ", ")
    # `put`, not `append`: the manifest reads the names again.
    joining.do("put", note, call("held", call("item", names, each)))
    joining.assign(each, add(each, i(1)))
    loop.do("push", notes, note)
    loop.assign(at, add(at, i(1)))
    b.do("write_file", header_path, call("library_header", arg("s"), library, notes))

    listed = b.local("dependency_paths", call("vector", i(0)), "Manifests relative to the data folder.")
    cwd = b.local("cwd", call("bytes_of", call("current_directory")), "Working directory.", BYTES)
    folder = b.local("manifest_folder", call("absolute_path", cwd, build), "Folder of the manifest.", BYTES)
    at = b.local("listed_at", i(0), "Manifest.")
    loop = b.loop(less(at, call("size", listing)))
    path = loop.local("listed_path", call("absolute_path", cwd, call("held", call("item", listing, at))),
                      "Manifest.", BYTES)
    relative = loop.local("relative", call("relative_path", folder, path), "Relative path.", BYTES)
    elsewhere, _ = loop.when(not_(call("length", relative)))
    elsewhere.do("error", t("gubid: a linked library must be on the same drive as the output\n"))
    elsewhere.give(i(1))
    loop.do("push", listed, call("hold", relative))
    loop.assign(at, add(at, i(1)))
    document = b.local("document", call(
        "library_manifest", arg("s"), library, target, artifact, arg("shared"), errors, listed),
        "Manifest text.")
    b.do("write_file", manifest, document)
    b.write("Generated data: ", source, "\nObject: ", object_file, "\nLibrary: ", archive,
            "\nHeader: ", header_path, "\nManifest: ", manifest, "\n")
    b.give(i(0))


def t_not_found():
    from gubid.spec import BUILTINS
    return BUILTINS["not_found_exception"]


def helper_functions(p):
    b = p.function("library_compiler", "Return the asked C compiler, or the first that tells its target.",
                   (("asked", TEXT, "Compiler asked for, or empty."),), result=TEXT,
                   result_intention="Compiler, or empty text.")
    found = b.local("found", t(""), "Compiler found.", TEXT)
    given, unset = b.when(call("length", call("bytes_of", arg("asked"))))
    answered, _ = given.when(call("length", call("compiler_target", arg("asked"))))
    answered.assign(found, arg("asked"))
    for value in C_COMPILERS:
        empty, _ = unset.when(not_(call("length", call("bytes_of", found))))
        tried, _ = empty.when(call("length", call("compiler_target", t(value))))
        tried.assign(found, t(value))
    b.give(found)

    b = p.function("shared_suffix", "Return the suffix of a shared library for a target, or empty bytes.",
                   (("target", BYTES, "Compiler target."),), result=BYTES, result_intention="Suffix.")
    windows, _ = b.when(either(call("target_has", arg("target"), t("mingw")),
                               call("target_has", arg("target"), t("windows"))))
    windows.give(bytes_(".dll"))
    mac, _ = b.when(call("target_has", arg("target"), t("darwin")))
    mac.give(bytes_(".dylib"))
    linux, _ = b.when(call("target_has", arg("target"), t("linux")))
    linux.give(bytes_(".so"))
    b.give(bytes_(""))

    b = p.function("shared_flags", "Append the flags that link a shared library.",
                   (("command", BYTES, "Command so far."), ("target", BYTES, "Compiler target."),
                    ("name", BYTES, "File name of the library.")), result=BYTES,
                   result_intention="Longer command.")
    line = b.local("line", arg("command"), "Command.", BYTES)
    suffix = b.local("suffix", call("shared_suffix", arg("target")), "Suffix.", BYTES)
    windows, other = b.when(call("equals", suffix, bytes_(".dll")))
    windows.assign(line, call("argument_of", line, t("-shared")))
    windows.assign(line, call("argument_of", line, t("-Wl,--export-all-symbols")))
    mac, linux = other.when(call("equals", suffix, bytes_(".dylib")))
    mac.assign(line, call("argument_of", line, t("-dynamiclib")))
    mac.assign(line, call("argument_of", line, text_of(join("-Wl,-install_name,@loader_path/", arg("name")))))
    linux.assign(line, call("argument_of", line, t("-shared")))
    linux.assign(line, call("argument_of", line, text_of(join("-Wl,-soname,", arg("name")))))
    b.give(line)

    b = p.function("absolute_path", "Make a path absolute against the working directory.",
                   (("cwd", BYTES, "Working directory."), ("path", BYTES, "Path.")), result=BYTES,
                   result_intention="Simplified absolute path.")
    full = b.local("full", arg("path"), "Path.", BYTES)
    relative, _ = b.when(call("is_relative", arg("path")))
    relative.assign(full, join(arg("cwd"), "/", arg("path")))
    b.give(call("normalize_path", full))

    b = p.function("relative_path", "Return the path of a file relative to a folder, both absolute.",
                   (("folder", BYTES, "Folder."), ("path", BYTES, "File.")), result=BYTES,
                   result_intention="Relative path, or empty when they share nothing.")
    size = b.local("size", call("length", arg("folder")), "Length of the folder.")
    total = b.local("total", call("length", arg("path")), "Length of the path.")
    shared = b.local("shared", i(0), "Bytes of the shared folders.")
    at = b.local("at", i(0), "Byte compared.")
    going = b.local("going", i(1), "Whether the paths agree.")
    loop = b.loop(going)
    inside, outside = loop.when(both(less(at, size), less(at, total)))
    outside.assign(going, i(0))
    same, differ = inside.when(equal(call("get", arg("folder"), at), call("get", arg("path"), at)))
    differ.assign(going, i(0))
    separator, _ = same.when(equal(call("get", arg("folder"), at), i(47)))
    separator.assign(shared, add(at, i(1)))
    same.assign(at, add(at, i(1)))
    whole, _ = b.when(both(equal(at, size), less(at, total)))
    boundary, _ = whole.when(equal(call("get", arg("path"), at), i(47)))
    boundary.assign(shared, add(at, i(1)))
    result = b.local("result", bytes_(""), "Relative path.", BYTES)
    common, _ = b.when(shared)
    ups = common.local("ups", bytes_(""), "Steps up.", BYTES)
    deeper, _ = common.when(less(shared, size))
    deeper.assign(ups, bytes_("../"))
    each = deeper.local("each", shared, "Byte of the folder.")
    loop = deeper.loop(less(each, size))
    step, _ = loop.when(equal(call("get", arg("folder"), each), i(47)))
    step.assign(ups, join(ups, "../"))
    loop.assign(each, add(each, i(1)))
    common.assign(result, join(ups, call("slice", arg("path"), shared, sub(total, shared))))
    b.give(result)

    b = p.function("json_quoted", "Append bytes as a JSON string.", (("out", INT, "Text buffer."),
                                                                    ("data", BYTES, "UTF-8 bytes.")))
    held = b.local("held", call("hold", arg("data")), "Bytes in a buffer.")
    b.do("json_string", arg("out"), held, i(8), call("length", arg("data")))
    b.do("free", held)
    b.give(i(0))


def standard_library_functions(p):
    listing = catalog()
    native = {entry["library_id"]: native_intentions_source(entry, listing["bundle_version"])
              for entry in listing["libraries"] if "abi" in entry}
    for library, source in native.items():
        b = p.function(f"intentions_{library}", f"Write the intention metadata of standard library {library}.",
                       (("out", INT, "Text buffer."),))
        for start in range(0, len(source), SOURCE_CHUNK):
            puts(b, arg("out"), source[start:start + SOURCE_CHUNK])
        b.give(i(0))

    b = p.function("standard_intentions", "Write the metadata of a native standard library, if it is one.",
                   (("library", INT, "Library ID."), ("out", INT, "Text buffer.")))
    for library in native:
        chosen, _ = b.when(equal(arg("library"), i(library)))
        chosen.do(f"intentions_{library}", arg("out"))
    b.give(i(0))

    b = p.function("standard_fields", "Write the ABI and exports of a standard library manifest.",
                   (("library", INT, "Library ID."), ("out", INT, "Text buffer.")))
    for entry in listing["libraries"]:
        chosen, _ = b.when(equal(arg("library"), i(entry["library_id"])))
        exports = ",".join(str(value) for value in sorted(item["external_id"] for item in entry["functions"]))
        puts(chosen, arg("out"), f"\"abi\":\"{entry.get('abi', ABI)}\",\"exports\":[{exports}]")
    b.give(i(0))

    b = p.function(
        "build_standard", "Compile a standard library once and return the path of its manifest.",
        (("library", INT, "Library ID."), ("version", INT, "Bundle version."),
         ("shared", INT, "Whether to build it shared."), ("root", TEXT, "Output folder."),
         ("target", BYTES, "Compiler target."), ("cc", TEXT, "C compiler."), ("ar", TEXT, "Archiver.")),
        result=BYTES, result_intention="Manifest path, or empty bytes after a failure.")
    kind = b.local("kind", bytes_("/library-"), "Folder name.", BYTES)
    dynamic, _ = b.when(arg("shared"))
    dynamic.assign(kind, bytes_("/shared-library-"))
    folder = b.local("folder", join(
        call("bytes_of", arg("root")), "/compiled-data/stdlib/", arg("target"),
        f"/{CACHE_VERSION}/bundle-", num(arg("version")), kind, num(arg("library")), "/"),
        "Folder of the library, shared with Python.", BYTES)
    manifest = b.local("manifest", join(folder, "manifest.json"), "Manifest path.", BYTES)
    present, _ = b.when(call("file_exists", text_of(manifest)))
    present.give(manifest)
    b.do("make_parents", manifest)
    number_ = b.local("number", call("bytes_of", call("format", arg("library"))), "Library ID.", BYTES)
    source = b.local("source", text_of(join(folder, "stdlib-", number_, ".c")), "C file.", TEXT)
    text = b.local("text", call("standard_source", arg("library")), "C source.")
    b.do("replace_file", source, call("held", text))
    object_file = b.local("object", text_of(join(folder, "stdlib-", number_, ".o")), "Object.", TEXT)
    name = b.local("name", join("libstdlib-", number_, ".a"), "File name.", BYTES)
    suffix = b.local("suffix", call("shared_suffix", arg("target")), "Shared library suffix.", BYTES)
    dynamic, _ = b.when(arg("shared"))
    dynamic.assign(name, join("gubid-stdlib-t9-b", num(arg("version")), "-l", number_, suffix))
    artifact = b.local("artifact", text_of(join(folder, name)), "Library file.", TEXT)
    status = b.local("status", i(0), "Exit status of the tools.")
    static_build, shared_build = b.when(not_(arg("shared")))
    compiling = command(static_build, "compiling", arg("cc"), *BUILD_FLAGS, "-c", source, "-o",
                        object_file)
    static_build.assign(status, call("run_compiler", compiling))
    compiled, _ = static_build.when(not_(status))
    flags = compiled.local("archive_flags", t("rcsD"), "Archiver operation.", TEXT)
    mac, _ = compiled.when(call("equals", suffix, bytes_(".dylib")))
    mac.assign(flags, t("rcs"))
    archiving = command(compiled, "archiving", arg("ar"), flags, artifact, object_file)
    compiled.assign(status, call("run_compiler", archiving))
    linking = command(shared_build, "linking", arg("cc"), *BUILD_FLAGS)
    pic, _ = shared_build.when(not_(call("equals", suffix, bytes_(".dll"))))
    pic.assign(linking, call("argument_of", linking, t("-fPIC")))
    shared_build.assign(linking, call("shared_flags", linking, arg("target"), name))
    shared_build.assign(linking, call("argument_of", linking, source))
    unix, _ = shared_build.when(not_(call("equals", suffix, bytes_(".dll"))))
    unix.assign(linking, call("argument_of", linking, t("-lm")))
    metadata = shared_build.local("metadata", call("text_buffer"), "Intention metadata of a native one.")
    described, _ = shared_build.when(less(i(3), arg("version")))
    described.do("standard_intentions", arg("library"), metadata)
    some, _ = shared_build.when(call("word", metadata, i(0)))
    intentions = some.local("intentions", text_of(join(folder, "intentions.c")), "Metadata file.", TEXT)
    some.do("replace_file", intentions, call("held", metadata))
    some.assign(linking, call("argument_of", linking, intentions))
    shared_build.assign(linking, call("argument_of", linking, t("-o")))
    shared_build.assign(linking, call("argument_of", linking, artifact))
    shared_build.assign(status, call("run_compiler", linking))
    failed, _ = b.when(status)
    failed.do("error", t("gubid: Library tool failed\n"))
    failed.give(bytes_(""))
    out = b.local("out", call("text_buffer"), "Manifest text.")
    form = b.local("form", bytes_("static"), "Linkage.", BYTES)
    dynamic, _ = b.when(arg("shared"))
    dynamic.assign(form, bytes_("shared"))
    puts(b, out, "{\"format\":\"gubid-")
    b.do("put", out, form)
    puts(b, out, "-library\",\"format_version\":1,")
    b.do("standard_fields", arg("library"), out)
    puts(b, out, ",\"target\":")
    b.do("json_quoted", out, arg("target"))
    put_all(b, out, ",\"library_id\":", arg("library"), ",\"bundle_version\":", arg("version"))
    puts(b, out, ",\"archive\":")
    b.do("json_quoted", out, name)
    puts(b, out, "}\n")
    b.do("replace_file", text_of(manifest), call("held", out))
    b.give(manifest)


def manifest_functions(p):
    b = p.function("export_errors", "Return the names of the exceptions each export can raise.", (STATE,),
                   result_intention="Vector of vectors of names, by external ID.")
    view = b.local("view", call("show_load", state(SESSION), state(RECORD)), "State of the view.")
    ids = b.local("ids", call("vector", i(0)), "External IDs.")
    nodes = b.local("nodes", call("exports_by_id", view, ids), "Exported functions.")
    b.do("find_raises", view, nodes)
    result = b.local("result", call("vector", i(0)), "Names of each export.")
    at = b.local("at", i(0), "Export.")
    loop = b.loop(less(at, call("size", nodes)))
    node = loop.local("node", call("item", nodes, at), "Exported function.")
    errors = loop.local("errors", call("vector", i(0)), "Exceptions.")
    imported = loop.local("imported", call("show_has", view, i(7), node), "Whether imported.")
    external, own = loop.when(imported)
    external.do("import_raises", view, node, errors)
    definitions = own.local("definitions", call("word", view, i(8 * DEFINITIONS)), "Known functions.")
    found = own.local("found", call("lower_bound", definitions, node), "Index of the function.")
    listed, _ = own.when(less(found, call("size", definitions)))
    same, _ = listed.when(equal(call("item", definitions, found), node))
    same.do("add_set", call("item", call("word", view, i(8 * RAISES)), found), errors)
    loop.do("push", result, call("raise_names", errors))
    loop.assign(at, add(at, i(1)))
    b.give(result)

    b = p.function("manifest_type", "Append a type of a manifest signature.",
                   (STATE, ("type", INT, "Type."), ("out", INT, "Text buffer.")))
    for type_id, name in _TYPE_NAMES.items():
        same, _ = b.when(equal(arg("type"), i(type_id)))
        puts(same, arg("out"), f"\"{name}\"")
    aggregate, _ = b.when(call("is_aggregate", arg("type")))
    puts(aggregate, arg("out"), "{\"aggregate\":[")
    total = aggregate.local("total", call("edge_count", arg("s"), arg("type")), "Number of fields.")
    at = aggregate.local("at", i(0), "Field.")
    loop = aggregate.loop(less(at, total))
    later, _ = loop.when(at)
    puts(later, arg("out"), ",")
    loop.do("manifest_type", arg("s"), call("child", arg("s"), arg("type"), at), arg("out"))
    loop.assign(at, add(at, i(1)))
    puts(aggregate, arg("out"), "]}")
    b.give(i(0))

    b = p.function("is_nested", "Return whether a type is an aggregate that holds an aggregate.",
                   (STATE, ("type", INT, "Type.")))
    nested = b.local("nested", i(0), "Whether it is.")
    aggregate, _ = b.when(call("is_aggregate", arg("type")))
    total = aggregate.local("total", call("edge_count", arg("s"), arg("type")), "Number of fields.")
    at = aggregate.local("at", i(0), "Field.")
    loop = aggregate.loop(less(at, total))
    inner = loop.local("inner", call("is_aggregate", call("child", arg("s"), arg("type"), at)), "Field.")
    loop.assign(nested, either(nested, inner))
    loop.assign(at, add(at, i(1)))
    b.give(nested)

    b = p.function("manifest_abi", "Return the ABI of the exports of a library.", (STATE,), result=TEXT,
                   result_intention="ABI name.")
    exports = b.local("exports", state(EXPORT_TARGETS), "Exported functions.")
    handles = b.local("handles", i(0), "Whether a handle is passed.")
    scalar = b.local("scalar", i(1), "Whether every signature is () to int64.")
    nested = b.local("nested", i(0), "Whether aggregates are nested.")
    aggregated = b.local("aggregated", i(0), "Whether an aggregate is passed.")
    at = b.local("at", i(0), "Export.")
    loop = b.loop(less(at, call("size", exports)))
    node = loop.local("node", call("item", exports, at), "Exported function.")
    definitions = loop.local("definitions", call("parameter_list", arg("s"), node), "Parameters.")
    total = loop.local("total", call("edge_count", arg("s"), definitions), "Number of parameters.")
    result = loop.local("result", call("result_type", arg("s"), call("child", arg("s"), node, i(0))),
                        "Result type.")
    loop.assign(scalar, both(scalar, both(equal(total, i(0)), equal(result, i(INT64_TYPE)))))
    part = loop.local("part", i(0), "Parameter or result.")
    parts = loop.loop(less(part, add(total, i(1))))
    kind = parts.local("kind", result, "Type.")
    parameter, _ = parts.when(less(part, total))
    parameter.assign(kind, call("type_of", arg("s"), call("child", arg("s"), definitions, part)))
    held = parts.local("held", call("contains_handle", arg("s"), kind), "Whether it holds a handle.")
    parts.assign(handles, either(handles, held))
    deep = parts.local("deep", call("is_nested", arg("s"), kind), "Whether nested.")
    parts.assign(nested, either(nested, deep))
    grouped = parts.local("grouped", call("is_aggregate", kind), "Whether an aggregate.")
    parts.assign(aggregated, either(aggregated, grouped))
    parts.assign(part, add(part, i(1)))
    loop.assign(at, add(at, i(1)))
    for condition, abi in ((handles, HANDLE_ABI), (scalar, ABI), (nested, NESTED_AGGREGATE_ABI),
                           (aggregated, AGGREGATE_ABI)):
        chosen, _ = b.when(condition)
        chosen.give(t(abi))
    b.give(t(TYPED_ABI))

    b = p.function("library_manifest", "Write the manifest of the built library.",
                   (STATE, ("library", INT, "Library ID."), ("target", BYTES, "Compiler target."),
                    ("artifact", BYTES, "Library file name."), ("shared", INT, "Whether shared."),
                    ("errors", INT, "Exception names of each export."),
                    ("dependencies", INT, "Vector of relative manifest paths.")),
                   result_intention="Text buffer.")
    out = b.local("out", call("text_buffer"), "Manifest text.")
    form = b.local("form", bytes_("static"), "Linkage.", BYTES)
    dynamic, _ = b.when(arg("shared"))
    dynamic.assign(form, bytes_("shared"))
    puts(b, out, "{\n\"format\": \"gubid-")
    b.do("put", out, form)
    puts(b, out, "-library\",\n\"format_version\": 1,\n\"abi\": ")
    abi = b.local("abi", call("manifest_abi", arg("s")), "ABI.", TEXT)
    b.do("json_quoted", out, call("bytes_of", abi))
    puts(b, out, ",\n\"target\": ")
    b.do("json_quoted", out, arg("target"))
    put_all(b, out, ",\n\"library_id\": ", arg("library"), ",\n\"archive\": ")
    b.do("json_quoted", out, join("../test-versions/", arg("artifact")))
    ids = b.local("ids", state(EXPORT_IDS), "External IDs, sorted.")
    total = b.local("total", call("size", ids), "Number of exports.")
    puts(b, out, ",\n\"exports\": [")
    at = b.local("at", i(0), "Export.")
    loop = b.loop(less(at, total))
    later, _ = loop.when(at)
    puts(later, out, ", ")
    number(loop, out, call("item", ids, at))
    loop.assign(at, add(at, i(1)))
    puts(b, out, "],\n\"errors\": {")
    b.assign(at, i(0))
    loop = b.loop(less(at, total))
    later, _ = loop.when(at)
    puts(later, out, ", ")
    put_all(loop, out, "\"", call("item", ids, at), "\": [")
    names = loop.local("names", call("item", arg("errors"), at), "Names.")
    each = loop.local("each", i(0), "Name.")
    inner = loop.loop(less(each, call("size", names)))
    later, _ = inner.when(each)
    puts(later, out, ", ")
    name = inner.local("name", call("item", names, each), "Name.")
    inner.do("json_quoted", out, call("held", name))
    inner.assign(each, add(each, i(1)))
    puts(loop, out, "]")
    loop.assign(at, add(at, i(1)))
    puts(b, out, "}")
    typed = b.local("typed", not_(call("equals", call("bytes_of", abi), bytes_(ABI))),
                    "Whether signatures are listed.")
    signatures, _ = b.when(typed)
    puts(signatures, out, ",\n\"signatures\": {")
    exports = signatures.local("exports", state(EXPORT_TARGETS), "Exported functions.")
    index = signatures.local("index", i(0), "Export.")
    loop = signatures.loop(less(index, total))
    later, _ = loop.when(index)
    puts(later, out, ", ")
    put_all(loop, out, "\"", call("item", ids, index), "\": {\"parameters\": [")
    node = loop.local("node", call("item", exports, index), "Exported function.")
    definitions = loop.local("definitions", call("parameter_list", arg("s"), node), "Parameters.")
    count = loop.local("count", call("edge_count", arg("s"), definitions), "Number of parameters.")
    part = loop.local("part", i(0), "Parameter.")
    parts = loop.loop(less(part, count))
    later, _ = parts.when(part)
    puts(later, out, ", ")
    parts.do("manifest_type", arg("s"), call(
        "type_of", arg("s"), call("child", arg("s"), definitions, part)), out)
    parts.assign(part, add(part, i(1)))
    puts(loop, out, "], \"result\": ")
    loop.do("manifest_type", arg("s"), call(
        "result_type", arg("s"), call("child", arg("s"), node, i(0))), out)
    puts(loop, out, "}")
    loop.assign(index, add(index, i(1)))
    puts(signatures, out, "}")

    libraries = b.local("libraries", state(EXTERN_LIBRARIES), "Libraries of the imports, sorted.")
    linked, _ = b.when(either(call("size", arg("dependencies")), call("size", libraries)))
    puts(linked, out, ",\n\"dependencies\": [")
    at_ = linked.local("path_at", i(0), "Dependency.")
    loop = linked.loop(less(at_, call("size", arg("dependencies"))))
    later, _ = loop.when(at_)
    puts(later, out, ", ")
    loop.do("json_quoted", out, call("held", call("item", arg("dependencies"), at_)))
    loop.assign(at_, add(at_, i(1)))
    puts(linked, out, "],\n\"requirements\": [")
    externals = linked.local("externals", state(EXTERNS), "Function IDs of the imports.")
    bundles = linked.local("bundles", state(EXTERN_BUNDLES), "Bundle versions.")
    user = linked.local("signatures", state(USER_SIGNATURES), "User signatures.")
    index = linked.local("import_at", i(0), "Import.")
    loop = linked.loop(less(index, call("size", libraries)))
    later, _ = loop.when(index)
    puts(later, out, ", ")
    library = loop.local("imported", call("item", libraries, index), "Library ID.")
    external = loop.local("external", call("item", externals, index), "Function ID.")
    bundle = loop.local("bundle", call("item", bundles, index), "Bundle version, or 0.")
    put_all(loop, out, "{\"library_id\": ", library, ", \"external_id\": ", external)
    standard, user_import = loop.when(bundle)
    put_all(standard, out, ", \"source\": 1, \"bundle_version\": ", bundle, ", \"signature\": null}")
    puts(user_import, out, ", \"source\": 0, \"bundle_version\": null, \"signature\": {\"parameters\": [")
    seen = user_import.local("seen", i(0), "Signature compared.")
    search = user_import.loop(less(seen, call("size", user)))
    signature = search.local("signature", call("item", user, seen), "Library, function and types.")
    match, _ = search.when(both(equal(call("item", signature, i(0)), library),
                                equal(call("item", signature, i(1)), external)))
    last = match.local("last", sub(call("size", signature), i(1)), "Index of the result type.")
    place = match.local("place", i(2), "Parameter.")
    listing = match.loop(less(place, last))
    later, _ = listing.when(less(i(2), place))
    puts(later, out, ", ")
    listing.do("manifest_type", arg("s"), call("item", signature, place), out)
    listing.assign(place, add(place, i(1)))
    puts(match, out, "], \"result\": ")
    match.do("manifest_type", arg("s"), call("item", signature, last), out)
    puts(match, out, "}}")
    search.assign(seen, add(seen, i(1)))
    loop.assign(index, add(index, i(1)))
    puts(linked, out, "]")
    puts(b, out, "\n}\n")
    b.give(out)
