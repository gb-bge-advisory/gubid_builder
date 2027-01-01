"""libraries/table_json.gub: tables read from and written to JSON."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
SOURCE = [
    {"name": "a\tb", "qty": 3, "ok": True, "tags": ["x", "y"], "price": 1.50},
    {"qty": 4, "name": "é \"q\"", "note": None, "ok": False, "code": "007"},
]


def client():
    text = json.dumps(SOURCE, ensure_ascii=False)
    operations = [
        {"op": "ensure_builtins", "ids": [1, 5, 10, 11, 15, 16, 19, 23]},
        {"op": "standard_function", "as": "output", "library_id": 84, "external_id": 3,
         "parameters": ["Text to write."], "result": "Result."},
    ]
    for name, external in (("from_json", 1), ("to_json", 2)):
        operations.append({"op": "library_function", "as": name,
                           "manifest": "build/compiled-data/table_json.library.json", "external_id": external})
    show = [{"op": "local", "as": "table", "type": 5, "initial": {"call": "from_json", "args": [{"text": text}]},
             "intention": "The table."}]
    for value in ({"var": "table"}, {"call": "to_json", "args": [{"var": "table"}]},
                  {"call": "to_json", "args": [{"call": "from_json", "args": [{"text": "[]"}]}]},
                  {"call": "from_json", "args": [{"text": "{\"a\": {\"b\": 1}}"}]}):
        show.append({"op": "call_inferred", "function": "output", "arguments": [{"value": value}]})
        show.append({"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": "\f"}}]})
    show.append({"op": "return", "value": {"int": 0}})
    operations.append({"op": "function", "as": "main", "result_type": 1, "arguments": [],
                       "intention": "Convert tables.", "result_intention": "Status.", "body": show})
    operations.append({"op": "entry", "node": "main"})
    return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
            "operations": operations}


class LibraryIdTests(unittest.TestCase):
    def test_shipped_libraries_have_distinct_ids(self):
        # A program cannot link two libraries that share an ID.
        ids = [int(number) for path in (ROOT / "libraries").glob("*.gub")
               for number in re.findall(r"^library (\d+)$", path.read_text(encoding="utf-8"), re.MULTILINE)]
        self.assertGreater(len(ids), 10)
        self.assertEqual(sorted(ids), sorted(set(ids)))


@unittest.skipUnless(CC and AR, "C toolchain required")
class TableJsonLibraryTests(unittest.TestCase):
    def test_conversions(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.gubid("import", "json-source", str(ROOT / "gubid" / "data" / "tools" / "json.json"))
            workspace.gubid("library-build", "json-source", "--name", "json")
            workspace.gubid("store-init", "tj-source")
            workspace.gubid("text-apply", "tj-source", str(ROOT / "libraries" / "table_json.gub"), "--brief")
            workspace.gubid("library-build", "tj-source", "--name", "table_json",
                            "--library", "build/compiled-data/json.library.json")
            Path(directory, "client.json").write_text(json.dumps(client()), encoding="utf-8")
            workspace.gubid("store-init", "app")
            workspace.gubid("graph-apply", "app", "client.json", "--brief")
            workspace.gubid("build", "app", "--name", "app",
                            "--library", "build/compiled-data/table_json.library.json",
                            "--library", "build/compiled-data/json.library.json")
            executable = next(p for p in Path(directory, "build", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            result = subprocess.run([str(executable)], capture_output=True, check=True, cwd=directory,
                                    env=os.environ)
        table, written, empty, single = result.stdout.decode().replace("\r\n", "\n").split("\f")[:4]
        self.assertEqual(table.split("\n"), [
            "name\tqty\tok\ttags\tprice\tnote\tcode",
            "a b\t3\ttrue\t[\"x\",\"y\"]\t1.5\t\t",
            "é \"q\"\t4\tfalse\t\t\t\t007",
            "",
        ])
        self.assertEqual(json.loads(written), [
            {"name": "a b", "qty": 3, "ok": True, "tags": "[\"x\",\"y\"]", "price": 1.5, "note": None, "code": None},
            {"name": "é \"q\"", "qty": 4, "ok": False, "tags": None, "price": None, "note": None, "code": "007"},
        ])
        self.assertEqual(empty, "[]\n")
        self.assertEqual(single, "a\n{\"b\":1}\n")


if __name__ == "__main__":
    unittest.main()
