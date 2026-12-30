"""The example and edits of Human-AI/AuthoringGuide.md must keep working.

The commands run the native `gubid` program, as a user of a release would. Built
libraries are called in other processes: they load bundled runtimes that would
otherwise stay in this worker.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.helper import apply_batch
from gubid.interchange import export_json
from tests.seed import build_gubid

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
CALL = """
import ctypes, sys
function = ctypes.CDLL(sys.argv[1]).gubid_lib_7001_fn_1
result = ctypes.c_int64()
print(function(ctypes.c_int64(int(sys.argv[2])), ctypes.byref(result)), result.value)
"""


def run(directory, *arguments):
    return subprocess.run([sys.executable, *arguments], cwd=directory, check=True, capture_output=True,
                          text=True, env={**os.environ, "PYTHONPATH": str(ROOT)}).stdout


@unittest.skipUnless(CC and AR, "C toolchain required")
class AuthoringGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tool = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tool.cleanup)
        cls.program = build_gubid(Path(tool.name), cc=CC, ar=AR)

    def native(self, directory, *arguments):
        return subprocess.run([self.program, *map(str, arguments)], cwd=directory, check=True,
                              capture_output=True, encoding="utf-8").stdout

    def test_guide_example_builds_runs_and_accepts_the_documented_changes(self):
        guide = (ROOT / "Human-AI" / "AuthoringGuide.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return self.native(directory, *arguments)

            def apply(batch):
                Path(directory, "batch.json").write_text(json.dumps(batch), encoding="utf-8")
                return json.loads(gubid("graph-apply", "program", "batch.json"))["aliases"]

            def change(*operations):
                apply({"format": "gubid-graph-batch", "version": 1, "profile": "library",
                       "semantic": True, "operations": list(operations)})

            def built(name, count):
                gubid("library-build", "program", "--name", name, "--link", "shared")
                library = next(Path(directory, "build", "test-versions").glob(f"gubid-lib-7001-{name}.*"))
                return tuple(map(int, run(directory, "-c", CALL, str(library), str(count)).split()))

            gubid("store-init", "program")
            names = apply(json.loads(re.search(r"```json\n(.*?)```", guide, re.DOTALL)[1]))
            # intention-gaps is not a native command; the Python one reads the same database.
            gaps = run(directory, "-m", "gubid", "intention-gaps", "program")
            self.assertEqual(json.loads(gaps)["gaps"], [])
            Path(directory, "brief.json").write_text(json.dumps(
                {"format": "gubid-graph-batch", "version": 1,
                 "operations": [{"op": "node", "as": "spare", "kind": 4}]}), encoding="utf-8")
            brief = json.loads(gubid("graph-apply", "program", "brief.json", "--preview", "--brief"))
            self.assertEqual(sorted(brief), ["aliases", "format", "preview", "version"])
            gubid("library-build", "program", "--name", "elsewhere", "--output", "out")
            self.assertTrue(Path(directory, "out", "test-versions", "elsewhere.h").is_file())
            self.assertEqual(built("guide", 3), (0, 14))
            self.assertEqual(built("negative", -1)[0], 18)

            # Before position 1: double the count, then use it through the changed statement.
            change({"op": "shift_edges", "source": names["body"], "start": 3, "delta": 1},
                   {"op": "assign", "as": "double", "variable": names["total"],
                    "value": {"add": [{"var": names["total"]}, {"var": names["total"]}]},
                    "block": names["body"], "position": 3})
            self.assertEqual(built("inserted", 3), (0, 28))

            # Replace the stored value i * i with i through the documented edge walk.
            def edge(node, position):
                found = re.search(rf"^\s*edge (\d+) kind \d+ position {position} -> node (\d+)",
                                  gubid("inspect", "program", node), re.MULTILINE)
                return {"id": int(found[1]), "target_id": int(found[2])}

            holder = edge(edge(names["store"], 1)["target_id"], 2)["target_id"]
            change({"op": "remove_edge", "id": edge(holder, 1)["id"]},
                   {"op": "edge", "source": holder, "target": {"var": names["i"]},
                    "kind": 1, "position": 1})
            self.assertEqual(built("replaced", 3), (0, 12))

    def test_a_third_party_library_is_discovered_imported_and_called(self):
        guide = (ROOT / "Human-AI" / "AuthoringGuide.md").read_text(encoding="utf-8")
        publisher = json.loads(re.search(r"```json\n(.*?)```", guide, re.DOTALL)[1])
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return self.native(directory, *arguments)

            def apply(program, operations):
                Path(directory, "batch.json").write_text(json.dumps(
                    {"format": "gubid-graph-batch", "version": 1, "profile": "library", "semantic": True,
                     "operations": operations}), encoding="utf-8")
                return json.loads(gubid("graph-apply", program, "batch.json"))["aliases"]

            gubid("store-init", "publisher")
            apply("publisher", publisher["operations"])
            gubid("library-build", "publisher", "--name", "squares", "--link", "shared", "--output", "out")
            manifest = os.path.join("out", "compiled-data", "squares.library.json")

            offered = json.loads(gubid("library-info", manifest))["exports"][0]
            self.assertEqual(offered["parameters"],
                             [{"type": "int64", "intention": "Number of squares, not negative."}])
            self.assertEqual((offered["external_id"], offered["result"]["intention"]), (1, "The sum."))
            self.assertIn("numeric_range", offered["raises"])
            self.assertRegex(Path(directory, "out", "test-versions", "squares.h").read_text(encoding="utf-8"),
                             r"Export 1\. May raise: .*numeric_range")

            gubid("store-init", "consumer")
            names = apply("consumer", [
                {"op": "library_id", "value": 7002},
                {"op": "ensure_builtins", "ids": [1]},
                {"op": "library_function", "as": "squares", "manifest": manifest, "external_id": 1},
                {"op": "function", "as": "twice", "body_as": "body", "return_as": "return",
                 "return_argument_as": "returned", "result_type": 1,
                 "arguments": [{"as": "count", "type": 1, "intention": "Number of squares."}],
                 "intention": "Double the published sum of squares.",
                 "result_intention": "Twice the sum.", "return_argument_intention": "Twice the sum."},
                {"op": "export", "node": "twice", "external_id": 1},
                {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                 "value": {"var": "answer"}, "block": "body", "position": 2},
                {"op": "local", "as": "answer", "type": 1, "initial": {"int": 0},
                 "block": "body", "position": 0},
                {"op": "node", "as": "protected", "kind": 4},
                {"op": "node", "as": "handler", "kind": 4},
                {"op": "assign", "as": "doubled", "variable": "answer",
                 "value": {"multiply": [{"call": "squares", "args": [{"arg": "count"}]}, {"int": 2}]},
                 "block": "protected", "position": 0},
                {"op": "assign", "as": "rejected", "variable": "answer", "value": {"int": -1},
                 "block": "handler", "position": 0},
                {"op": "try_statement", "as": "guard", "body": "protected",
                 "catches": [{"type": 18, "block": "handler"}], "block": "body", "position": 1},
            ])
            shown = gubid("function-show", "consumer", names["twice"])
            self.assertIn("catch numeric_range:", shown)
            self.assertNotIn("finally", shown)
            self.assertIn("Sum the squares of 1 to count", gubid("inspect", "consumer", names["squares"]))

            gubid("library-build", "consumer", "--name", "consumer", "--link", "shared",
                  "--library", manifest, "--output", "out")
            library = next(Path(directory, "out", "test-versions").glob("gubid-lib-7002-consumer.*"))
            call = CALL.replace("7001", "7002")
            self.assertEqual(run(directory, "-c", call, str(library), "3").split(), ["0", "28"])
            self.assertEqual(run(directory, "-c", call, str(library), "-1").split(), ["0", "-1"])

    def test_inline_expression_errors_name_the_operation_and_change_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            run(directory, "-m", "gubid", "store-init", "program")
            run(directory, "-m", "gubid", "store-export", "program", "program.sqlite")
            path = str(Path(directory) / "program.sqlite")
            before = export_json(path)
            for value, message in (({"add": [{"int": 1}]}, "two operands"),
                                   ({"int": "1"}, "needs a number"),
                                   ({"plus": [1, 2]}, "Unknown inline expression")):
                operation = {"op": "assign", "as": "set", "variable": 1, "value": value,
                             "block": 1, "position": 0}
                with self.assertRaisesRegex(ValueError, rf"Operation 0 \(assign, 'set'\): .*{message}"):
                    apply_batch(path, {"format": "gubid-graph-batch", "version": 1,
                                       "operations": [operation]})
            self.assertEqual(export_json(path), before)


if __name__ == "__main__":
    unittest.main()
