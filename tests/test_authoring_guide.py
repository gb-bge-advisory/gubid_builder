"""The example and edits of Human-AI/AuthoringGuide.md must keep working.

Everything runs in other processes, as a user would run it: GUBID directories and
built libraries load bundled runtimes that would otherwise stay in this worker.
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
    def test_guide_example_builds_runs_and_accepts_the_documented_changes(self):
        guide = (ROOT / "Human-AI" / "AuthoringGuide.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            def gubid(*arguments):
                return run(directory, "-m", "gubid", *map(str, arguments))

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
            self.assertEqual(json.loads(gubid("intention-gaps", "program"))["gaps"], [])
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
                return next(item for item in json.loads(gubid("edges", "program", node))
                            if item["position"] == position)

            holder = edge(edge(names["store"], 1)["target_id"], 2)["target_id"]
            change({"op": "remove_edge", "id": edge(holder, 1)["id"]},
                   {"op": "edge", "source": holder, "target": {"var": names["i"]},
                    "kind": 1, "position": 1})
            self.assertEqual(built("replaced", 3), (0, 12))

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
