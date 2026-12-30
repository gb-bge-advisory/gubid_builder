"""Author `gubid test`: run behaviour cases through the `gubid` program itself.

Each case is a graph-apply batch with the output and status its program must
give, or a part of the message with which the batch or its build is refused.
"""

from gubid.spec import BUILTINS
from scripts.generate_inspector import BYTES, INT, TEXT, add, arg, call, equal, i, less, sub, t
from scripts.graph_apply_common import join

TESTING_STANDARD = {
    "random": (84, 10, 0), "current_directory": (84, 12, 0), "run_capture": (84, 15, 3),
    "executable_path": (84, 16, 0),
}
TEST_USAGE = "usage: gubid test CASES.json [--output ROOT] [--cc CC]\n"
STRING_KIND, ARRAY_KIND, OBJECT_KIND = 4, 5, 6


def both(first, second):
    return {"and": [first, second]}


def either(first, second):
    return {"or": [first, second]}


def not_(value):
    return {"not": value}


def bytes_(value):
    return call("bytes_of", t(value))


def text_of(*parts):
    return call("text_of", join(*parts))


def command(b, name, *parts):
    value = b.local(name, bytes_(""), "Command, each argument ended by a zero byte.", BYTES)
    for part in parts:
        b.assign(value, call("argument_of", value, t(part) if isinstance(part, str) else part))
    return value


def testing_functions(p):
    """Author the functions of the test command."""
    b = p.function("test_say", "Write bytes to standard output.", (("data", BYTES, "UTF-8 bytes."),))
    b.do("output", call("text_of", arg("data")))
    b.give(i(0))

    b = p.function("test_step", "Run one command in a folder, writing what it prints to a log; -1 when it "
                   "cannot start.",
                   (("command", BYTES, "Command."), ("folder", TEXT, "Working directory."),
                    ("log", TEXT, "Log file.")), result_intention="Exit status or -1.")
    status = b.local("step_status", i(-1), "Exit status.")
    body, _ = b.attempt(BUILTINS["other_io_exception"])
    body.assign(status, call("run_capture", arg("command"), arg("folder"), arg("log")))
    b.give(status)

    b = p.function("test_absolute", "Return a path that does not depend on the working directory.",
                   (("path", TEXT, "Path."),), result=BYTES, result_intention="Path.")
    data = b.local("data", call("bytes_of", arg("path")), "Path bytes.", BYTES)
    size = b.local("size", call("length", data), "Length.")
    rooted = b.local("rooted", i(0), "Whether it starts at a root or drive.")
    first, _ = b.when(less(i(0), size))
    first.assign(rooted, either(equal(call("get", data, i(0)), i(47)), equal(call("get", data, i(0)), i(92))))
    second, _ = b.when(less(i(1), size))
    drive, _ = second.when(equal(call("get", data, i(1)), i(58)))
    drive.assign(rooted, i(1))
    given, _ = b.when(rooted)
    given.give(data)
    b.give(join(call("bytes_of", call("current_directory")), "/", data))

    b = p.function("test_log", "Return a log without carriage returns.", (("log", TEXT, "Log file."),),
                   result=BYTES, result_intention="Text.")
    data = b.local("data", call("read_file", arg("log")), "Log bytes.", BYTES)
    kept = b.local("kept", call("text_buffer"), "Bytes kept.")
    start = b.local("start", i(0), "Start of the part being kept.")
    at = b.local("at", i(0), "Byte being examined.")
    loop = b.loop(less(at, call("length", data)))
    carriage, _ = loop.when(equal(call("get", data, at), i(13)))
    carriage.do("put", kept, call("slice", data, start, sub(at, start)))
    carriage.assign(start, add(at, i(1)))
    loop.assign(at, add(at, i(1)))
    b.do("put", kept, call("slice", data, start, sub(at, start)))
    b.give(call("held", kept))

    b = p.function("test_failed", "Report a failed case with what the failing step printed.",
                   (("name", BYTES, "Case name."), ("reason", BYTES, "What differed."),
                    ("printed", BYTES, "Output of the step.")))
    b.do("test_say", join("FAIL ", arg("name"), ": ", arg("reason"), "\n", arg("printed"), "\n"))
    b.give(i(0))

    b = p.function("test_text", "Return the text of a string member, or empty bytes.",
                   (("d", INT, "Document."), ("node", INT, "Object."), ("key", TEXT, "Member name.")),
                   result=BYTES, result_intention="Text.")
    member = b.local("member", call("json_member", arg("d"), arg("node"), call("bytes_of", arg("key"))),
                     "Member.")
    found, _ = b.when(member)
    string, _ = found.when(equal(call("json_kind", arg("d"), member), i(STRING_KIND)))
    string.give(call("json_text", arg("d"), member))
    b.give(bytes_(""))

    b = p.function("test_valid", "Return whether a case has a name, a batch and an expectation.",
                   (("d", INT, "Document."), ("node", INT, "Case.")), result_intention="1 when complete.")
    wrong, _ = b.when(not_(equal(call("json_kind", arg("d"), arg("node")), i(OBJECT_KIND))))
    wrong.give(i(0))
    batch = b.local("batch", call("json_member", arg("d"), arg("node"), bytes_("batch")), "Batch.")
    none, _ = b.when(not_(both(batch, call("length", call("test_text", arg("d"), arg("node"), t("name"))))))
    none.give(i(0))
    output = b.local("output", call("json_member", arg("d"), arg("node"), bytes_("output")), "Output.")
    status = b.local("status", call("json_member", arg("d"), arg("node"), bytes_("status")), "Status.")
    number, _ = b.when(status)
    unfit, _ = number.when(not_(call("json_is_int", arg("d"), status)))
    unfit.give(i(0))
    printed, refusal = b.when(output)
    printed.give(equal(call("json_kind", arg("d"), output), i(STRING_KIND)))
    refusal.give(less(i(0), call("length", call("test_text", arg("d"), arg("node"), t("refused")))))
    b.give(i(0))

    b = p.function("test_case", "Run one case in its own folder and report whether it passed.",
                   (("d", INT, "Document."), ("node", INT, "Case."), ("folder", BYTES, "Folder of the case."),
                    ("compiler", TEXT, "C compiler, or empty.")),
                   result_intention="1 when the case passed.")
    name = b.local("name", call("test_text", arg("d"), arg("node"), t("name")), "Case name.", BYTES)
    refused = b.local("refused", call("test_text", arg("d"), arg("node"), t("refused")),
                      "Part of the expected refusal.", BYTES)
    log = b.local("log", text_of(arg("folder"), "/log.txt"), "What the last step printed.", TEXT)
    batch = b.local("batch_file", text_of(arg("folder"), "/batch.json"), "Batch file.", TEXT)
    store = b.local("store", text_of(arg("folder"), "/store"), "Database directory.", TEXT)
    self = b.local("self", call("executable_path"), "This program.", TEXT)
    place = b.local("place", call("text_of", arg("folder")), "Working directory of the case.", TEXT)
    b.do("make_parents", join(arg("folder"), "/batch.json"))
    b.do("replace_file", batch, call(
        "json_write", arg("d"), call("json_member", arg("d"), arg("node"), bytes_("batch")), i(-1)))

    create = command(b, "create", self, "store-init", store)
    apply = command(b, "apply", self, "graph-apply", store, batch)
    build = command(b, "build", self, "build", store, "--name", "case", "--output", place)
    asked, _ = b.when(call("length", call("bytes_of", arg("compiler"))))
    asked.assign(build, call("argument_of", call("argument_of", build, t("--cc")), arg("compiler")))

    status = b.local("status", call("test_step", create, place, log), "Status of the step.")
    failed, _ = b.when(status)
    failed.do("test_failed", name, bytes_("store-init failed"), call("test_log", log))
    failed.give(i(0))
    b.assign(status, call("test_step", apply, place, log))
    passed, _ = b.when(not_(status))
    passed.assign(status, call("test_step", build, place, log))

    expecting, running = b.when(call("length", refused))
    accepted, rejected = expecting.when(not_(status))
    accepted.do("test_failed", name, bytes_("the batch was not refused"), bytes_(""))
    accepted.give(i(0))
    found = rejected.local("printed", call("test_log", log), "Message.", BYTES)
    other, _ = rejected.when(not_(call("target_has", found, call("text_of", refused))))
    other.do("test_failed", name, join("refused without '", refused, "'"), found)
    other.give(i(0))
    rejected.give(i(1))

    broken, _ = running.when(status)
    broken.do("test_failed", name, bytes_("the batch or its build was refused"), call("test_log", log))
    broken.give(i(0))
    program = running.local("program_bytes", join(arg("folder"), "/test-versions/case"),
                            "Built program.", BYTES)
    windows, _ = running.when(call("equals", call("bytes_of", call("environment", t("OS"))),
                                   bytes_("Windows_NT")))
    windows.assign(program, join(program, ".exe"))
    start = command(running, "start", call("text_of", program))
    ended = running.local("ended", call("test_step", start, place, log), "Exit status of the program.")
    wanted = running.local("wanted", i(0), "Expected exit status.")
    member = running.local("member", call("json_member", arg("d"), arg("node"), bytes_("status")), "Status.")
    given, _ = running.when(member)
    given.assign(wanted, call("json_int", arg("d"), member))
    printed = running.local("output", call("test_log", log), "Output of the program.", BYTES)
    expected = running.local("expected", call("test_text", arg("d"), arg("node"), t("output")),
                             "Expected output.", BYTES)
    differs, _ = running.when(not_(call("equals", printed, expected)))
    differs.do("test_failed", name, join("expected output '", expected, "' but got"), printed)
    differs.give(i(0))
    other, _ = running.when(not_(equal(ended, wanted)))
    other.do("test_failed", name, join("expected status ", ("number", wanted), " but got ",
                                       ("number", ended)), printed)
    other.give(i(0))
    running.give(i(1))
    b.give(i(0))

    b = p.function("test_command", "Run test CASES.json [--output ROOT] [--cc CC].",
                   result_intention="Exit status.")
    count = b.local("count", call("count"), "Number of arguments.")
    root = b.local("test_root", t("build"), "Output folder.", TEXT)
    compiler = b.local("chosen_compiler", t(""), "C compiler asked for.", TEXT)
    valid = b.local("options_valid", less(i(1), count), "Whether the options are understood.")
    at = b.local("option_at", i(2), "Option being read.")
    loop = b.loop(less(at, count))
    option = loop.local("option", call("bytes_of", call("argument", at)), "Option name.", BYTES)
    known = loop.local("option_known", i(0), "Whether the option is complete.")
    complete, _ = loop.when(less(add(at, i(1)), count))
    for flag, variable in (("--output", root), ("--cc", compiler)):
        matching, _ = complete.when(call("equals", option, bytes_(flag)))
        matching.assign(variable, call("argument", add(at, i(1))))
        matching.assign(known, i(1))
    loop.assign(valid, both(valid, known))
    loop.assign(at, add(at, i(2)))
    wrong, _ = b.when(not_(valid))
    wrong.do("error", t(TEST_USAGE))
    wrong.give(i(2))

    text = b.local("text", call("read_file", call("argument", i(1))), "Case file.", BYTES)
    d = b.local("d", call("json_parse", text), "Parsed cases.")
    broken, _ = b.when(call("json_error", d))
    broken.do("error", call("text_of", join(
        "Error: ", call("json_error_message", d), ": line ", ("number", call("json_error_line", d)), "\n")))
    broken.give(i(2))
    cases = b.local("cases", i(0), "Array of cases.")
    object_, _ = b.when(equal(call("json_kind", d, call("json_root", d)), i(OBJECT_KIND)))
    object_.assign(cases, call("json_member", d, call("json_root", d), bytes_("cases")))
    usable = b.local("usable", i(0), "Whether every case is complete.")
    listed, _ = b.when(cases)
    array, _ = listed.when(equal(call("json_kind", d, cases), i(ARRAY_KIND)))
    array.assign(usable, less(i(0), call("json_size", d, cases)))
    node = array.local("checked", call("json_first", d, cases), "Case being checked.")
    loop = array.loop(node)
    loop.assign(usable, both(usable, call("test_valid", d, node)))
    loop.assign(node, call("json_next", d, node))
    wrong, _ = b.when(not_(usable))
    wrong.do("error", t('Error: expected {"cases": [...]}, each with "name", "batch" and "output" '
                        'or "refused"\n'))
    wrong.give(i(2))

    session = b.local("run_folder", join(call("test_absolute", root), "/test-runs/",
                                         ("number", call("random"))), "Folder of this run.", BYTES)
    number = b.local("number", i(0), "Cases run.")
    failures = b.local("failures", i(0), "Cases failed.")
    node = b.local("case", call("json_first", d, cases), "Case being run.")
    loop = b.loop(node)
    loop.assign(number, add(number, i(1)))
    passed = loop.local("passed", call("test_case", d, node, join(session, "/", ("number", number)), compiler),
                        "Whether it passed.")
    good, bad = loop.when(passed)
    good.do("test_say", join("ok ", call("test_text", d, node, t("name")), "\n"))
    bad.assign(failures, add(failures, i(1)))
    loop.assign(node, call("json_next", d, node))
    b.do("test_say", join(("number", number), " cases, ", ("number", failures), " failed; files in ",
                          session, "\n"))
    status = b.local("exit_status", i(0), "Exit status.")
    some, _ = b.when(failures)
    some.assign(status, i(1))
    b.give(status)
