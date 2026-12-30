"""The numerical array library shipped in libraries/array.json."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/array.library.json"
EXPORTS = ("array", "length_of", "get_at", "set_at", "release", "range", "from_text", "to_text",
           "add_arrays", "subtract_arrays", "multiply_arrays", "divide_arrays", "add_number",
           "multiply_number", "sum", "mean", "minimum", "maximum", "dot", "deviation",
           "cumulative_sum", "slice", "sorted", "mask", "select", "apply")


def text(value):
    return {"text": value}


def number(value):
    return call("parse", text(value))


def var(name):
    return {"var": name}


def client():
    def shown(array):
        return call("to_text", array, text(" "))

    def local(name, value):
        return {"op": "local", "as": name, "type": 1, "initial": value, "intention": "An array."}

    statements = [local("data", call("from_text", text("4,-1.5,9,0,4"), text(","))),
                  local("ramp", call("range", number("1"), number("0.5"), {"int": 5})),
                  local("zeros", call("array", {"int": 2}))]
    outputs = [shown(var("data")), shown(var("ramp")), shown(var("zeros")),
               shown(call("from_text", text(""), text(",")))]
    for name in ("add_arrays", "subtract_arrays", "multiply_arrays", "divide_arrays"):
        outputs.append(shown(call(name, var("data"), var("ramp"))))
    outputs += [shown(call("add_number", var("data"), number("1"))),
                shown(call("multiply_number", var("data"), number("2")))]
    for name in ("sum", "mean", "minimum", "maximum", "deviation"):
        outputs.append(call("shortest", call(name, var("data"))))
    outputs += [call("shortest", call("dot", var("data"), var("ramp"))),
                shown(call("cumulative_sum", var("data"))),
                shown(call("slice", var("data"), {"int": 1}, {"int": 3})),
                shown(call("sorted", var("data"))),
                shown(var("data"))]
    for operator in ("=", "!=", "<", "<=", ">", ">="):
        outputs.append(shown(call("mask", var("data"), text(operator), number("4"))))
    outputs.append(shown(call("select", var("data"), call("mask", var("data"), text(">"), number("0")))))
    for operator in ("negate", "abs", "sqrt", "floor", "ceiling", "round"):
        source = "2.25 6.25" if operator == "sqrt" else "-2.5 6.25"
        outputs.append(shown(call("apply", call("from_text", text(source), text(" ")), text(operator))))
    outputs.append(shown(call("apply", call("apply", var("ramp"), text("log")), text("exp"))))
    for index, value in enumerate(outputs):
        statements += [say(f"shown{index}", value), say(f"mark{index}", text("\n"))]
    statements += [{"op": "call_inferred", "as": "changed", "function": "set_at",
                    "arguments": [{"value": var("data")}, {"value": {"int": 1}}, {"value": number("7")}]},
                   say("one", call("shortest", call("get_at", var("data"), {"int": 1}))),
                   say("sep", text(" ")),
                   say("size", call("format", call("length_of", var("data"))))]
    setup = []
    failing = (call("get_at", var("data"), {"int": 5}),
               call("shortest", call("sum", call("add_arrays", var("data"), var("zeros")))),
               shown(call("mask", var("data"), text("~"), number("1"))),
               shown(call("slice", var("data"), {"int": 3}, {"int": 3})),
               call("shortest", call("mean", call("array", {"int": 0}))),
               shown(call("from_text", text("1,x"), text(","))))
    for index, value in enumerate(failing):
        if index == 0:
            value = call("shortest", value)
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", value), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", text("\nrefused")), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 6, "block": f"catch{index}"}]})
    setup.insert(0, {"op": "standard_function", "as": "parse", "library_id": 84, "external_id": 14,
                     "parameters": ["Text."], "result": "Number."})
    return program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)], setup)


@unittest.skipUnless(CC and AR, "C toolchain required")
class ArrayLibraryTests(unittest.TestCase):
    def test_array_operations(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            library = json.loads((ROOT / "libraries" / "array.json").read_text(encoding="utf-8"))
            workspace.library("array", library)
            workspace.gubid("store-init", "app")
            workspace.apply("app", client())
            output = workspace.run_program("app", [MANIFEST])
        self.assertEqual(output.split("\n"), [
            "4.0 -1.5 9.0 0.0 4.0", "1.0 1.5 2.0 2.5 3.0", "0.0 0.0", "",
            "5.0 0.0 11.0 2.5 7.0", "3.0 -3.0 7.0 -2.5 1.0", "4.0 -2.25 18.0 0.0 12.0",
            "4.0 -1.0 4.5 0.0 1.3333333333333333",
            "5.0 -0.5 10.0 1.0 5.0", "8.0 -3.0 18.0 0.0 8.0",
            "15.5", "3.1", "-1.5", "9.0", "3.6660605559646724",
            "31.75", "4.0 2.5 11.5 11.5 15.5", "-1.5 9.0 0.0", "-1.5 0.0 4.0 4.0 9.0",
            "4.0 -1.5 9.0 0.0 4.0",
            "1.0 0.0 0.0 0.0 1.0", "0.0 1.0 1.0 1.0 0.0", "0.0 1.0 0.0 1.0 0.0",
            "1.0 1.0 0.0 1.0 1.0", "0.0 0.0 1.0 0.0 0.0", "1.0 0.0 1.0 0.0 1.0",
            "4.0 9.0 4.0",
            "2.5 -6.25", "2.5 6.25", "1.5 2.5", "-3.0 6.0", "-2.0 7.0", "-3.0 6.0",
            "1.0 1.5 2.0 2.5 3.0000000000000004",
            "7.0 5"] + ["refused"] * 6)


if __name__ == "__main__":
    unittest.main()
