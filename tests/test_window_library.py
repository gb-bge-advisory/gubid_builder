"""The window library shipped in libraries/window.json."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/window.library.json"
EXPORTS = ("open", "label", "button", "entry", "list", "row", "get", "set", "wait", "select", "press", "close")
# Text that Tcl would run or split if it were not carried as plain data.
HOSTILE = "é 漢 😀 [exit 9] $env {x} \"q\" \\n \\ ;\ttab\r\nsecond line \\"
PROBE = """#if __has_include(<tcl8.6/tcl.h>)
#include <tcl8.6/tcl.h>
#else
#include <tcl.h>
#endif
int main(void) {
    Tcl_FindExecutable(0);
    Tcl_Interp *interp = Tcl_CreateInterp();
    return Tcl_Init(interp) != TCL_OK || Tcl_Eval(interp, "package require Tk") != TCL_OK;
}
"""


def windows_work():
    """Whether a program using the Tcl C library can be built and can open windows."""
    if not CC:
        return False
    library = "tcl86" if sys.platform == "win32" else "tcl8.6"
    with tempfile.TemporaryDirectory() as directory:
        source, probe = Path(directory, "probe.c"), Path(directory, "probe.exe")
        source.write_text(PROBE)
        if subprocess.run([CC, str(source), "-o", str(probe), "-l" + library], capture_output=True).returncode:
            return False
        try:
            return subprocess.run([str(probe)], capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False


def text(value):
    return {"text": value}


def client(ending):
    window = {"var": "window"}
    statements = [{"op": "local", "as": "window", "type": 1, "initial": call("open", text("Test $title")),
                   "intention": "The window."}]

    def do(value, type_=1):
        name = f"r{len(statements)}"
        statements.append({"op": "local", "as": name, "type": type_, "initial": value, "intention": "Result."})
        return {"var": name}

    def show(value):
        number = len(statements)
        result = do(value, 5)
        statements.append(say(f"shown{number}", result))
        statements.append(say(f"mark{number}", text("|")))

    do(call("label", window, text("title"), text(HOSTILE)))
    do(call("entry", window, text("name $x"), text("first")))
    do(call("row", window))
    do(call("button", window, text("go"), text("Go [now]")))
    do(call("list", window, text("items"), text("alpha\nbe ta\n{gamma\n")))
    show(call("get", window, text("title")))
    show(call("get", window, text("name $x")))
    show(call("get", window, text("go")))
    show(call("get", window, text("items")))
    do(call("press", window, text("go")))
    do(call("select", window, text("items"), {"int": 2}))
    show(call("wait", window))
    show(call("wait", window))
    show(call("get", window, text("items")))
    do(call("set", window, text("name $x"), text(HOSTILE.split("\n")[0])))
    show(call("get", window, text("name $x")))
    do(call("set", window, text("items"), text("delta")))
    do(call("select", window, text("items"), {"int": 0}))
    show(call("wait", window))
    show(call("get", window, text("items")))
    if ending:
        do(call("get", window, text(ending)), 5)
    show(call("format", call("close", window)))
    statements.append({"op": "assign", "as": "reopen", "variable": "window",
                       "value": call("open", text("Again"))})
    do(call("label", window, text("title"), text("again")))
    show(call("get", window, text("title")))
    show(call("format", call("close", window)))
    return program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)])


@unittest.skipUnless(CC and AR and windows_work(), "C toolchain, Tcl/Tk and a display required")
class WindowLibraryTests(unittest.TestCase):
    def test_widgets_events_and_text_round_trips(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            library = json.loads((ROOT / "libraries" / "window.json").read_text(encoding="utf-8"))
            workspace.library("window", library)

            def run(name, batch, *libraries):
                workspace.gubid("store-init", name)
                workspace.apply(name, batch)
                options = [item for manifest in (MANIFEST, *libraries) for item in ("--library", manifest)]
                workspace.gubid("build", name, "--name", name, "--output", "out", *options)
                executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                                  if p.stem.endswith(name) and p.suffix in ("", ".exe"))
                return subprocess.run([executable], capture_output=True, timeout=60)

            done = run("shown", client(""))
            self.assertEqual(done.returncode, 0, done.stderr)
            line = HOSTILE.split("\n")[0]
            self.assertEqual(done.stdout.decode().split("|"),
                             [HOSTILE, "first", "Go [now]", "", "go", "items", "{gamma", line, "items", "delta",
                              "0", "again", "0", ""])
            done = run("unknown", client("nothing"))
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"window: no widget named nothing", done.stderr)
            self.assertIn(b"exception 16", done.stderr)
            if sys.platform == "linux":
                executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                                  if p.stem.endswith("shown") and p.suffix in ("", ".exe"))
                environment = {key: value for key, value in os.environ.items() if key != "DISPLAY"}
                done = subprocess.run([executable], capture_output=True, timeout=60, env=environment)
                self.assertEqual(done.returncode, 1)
                self.assertIn(b"window: no display name", done.stderr)
                self.assertIn(b"exception 12", done.stderr)

            text_library = json.loads((ROOT / "libraries" / "text.json").read_text(encoding="utf-8"))
            self.check_expenses(run, workspace.library("text", text_library))

    def check_expenses(self, run, text_manifest):
        """The shipped application, driven by user actions inserted before its own event loop."""
        application = json.loads((ROOT / "applications" / "expenses.json").read_text(encoding="utf-8"))
        operations = application["operations"]
        for operation in operations:
            if operation["op"] == "library_function":
                operation["manifest"] = operation["manifest"].replace("build/", "out/")
        first = next(item for item in operations if item.get("as") == "first_event")
        start = first["position"]
        actions = []

        def add(operation):
            actions.append({**operation, "as": f"act{len(actions)}", "block": "work",
                            "position": start + len(actions)})

        def do(function, *values):
            add({"op": "call_inferred", "function": function,
                 "arguments": [{"value": value} for value in values]})

        window = {"var": "win"}
        for name, amount in (("bread", "2.5"), ("milk", "much"), ("tea", "10")):
            do("set", window, text("name"), text(name))
            do("set", window, text("amount"), text(amount))
            do("press", window, text("add"))
            add({"op": "assign", "variable": "total",
                 "value": call("handle", window, {"var": "shown"}, {"var": "total"}, call("wait", window))})
            for label in ("total", "message"):
                do("output", call("get", window, text(label)))
                do("output", text("|"))
        do("press", window, text("close"))
        for operation in operations:
            if operation.get("block") == "work" and operation["position"] >= start:
                operation["position"] += len(actions)
        at = operations.index(first)
        operations[at:at] = [
            {"op": "standard_function", "as": "output", "library_id": 84, "external_id": 3},
            {"op": "library_function", "as": "press", "manifest": MANIFEST, "external_id": 11}, *actions]
        done = run("expenses", application, text_manifest)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode(),
                         "Total: 2.50||Total: 2.50|The amount is not a number.|Total: 12.50||")


if __name__ == "__main__":
    unittest.main()
