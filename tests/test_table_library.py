"""The CSV and table library shipped in libraries/table.json."""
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
MANIFEST = "out/compiled-data/table.library.json"
EXPORTS = ("from_csv", "rows", "columns", "cell", "select", "filter", "sort", "head", "cross_join",
           "summarize", "to_csv")
CSV = ('\ufeffname;city;qty\r\n'
       '"Durand; Léa";Paris;10\r\n'
       '\r\n'
       'Bob "the" builder;"Lyon\nSud";9\r\n'
       '"say ""hi""";Nice\r\n'
       'Zoé;Paris;n/a;extra\r\n'
       'Ann;Lyon;2.5')
TABLE = ('name\tcity\tqty\n'
         'Durand; Léa\tParis\t10\n'
         'Bob "the" builder\tLyon Sud\t9\n'
         'say "hi"\tNice\t\n'
         'Zoé\tParis\tn/a\n'
         'Ann\tLyon\t2.5\n')


def text(value):
    return {"text": value}


def data():
    return {"var": "data"}


def client():
    shown = [data()]
    # Sort: numbers by value and before other texts. Filter: < > never match a text against a number.
    shown.append(call("sort", data(), text("qty")))
    for operator, value in (("=", "10.0"), ("!=", "Paris"), ("<", "10"), ("<=", "9"), (">", "9"),
                            (">=", "n/a"), ("contains", "y")):
        column = "city" if operator in ("!=", "contains") else "qty"
        shown.append(call("filter", data(), text(column), text(operator), text(value)))
    shown.append(call("select", call("head", data(), {"int": 2}), text("qty,name")))
    cities = call("from_csv", text("city,area\nParis,105\nLyon,48\n"), text(","))
    shown.append(call("cross_join", call("head", data(), {"int": 1}), cities))
    shown.append(call("summarize", data(), text("qty"), text("")))
    shown.append(call("summarize", data(), text("qty"), text("city")))
    # to_csv then from_csv gives the table back; commas, quotes and a lone empty cell need quotes.
    shown.append(call("from_csv", call("to_csv", data()), text(",")))
    shown.append(call("to_csv", text('a\nx,y\nsay "hi"\n\n')))
    statements = [{"op": "local", "as": "data", "type": 5, "initial": call("from_csv", text(CSV), text(";")),
                   "intention": "The table."}]
    for index, value in enumerate(shown):
        statements += [say(f"shown{index}", value), say(f"mark{index}", text("--\n"))]
    statements += [say("counted", call("format", call("rows", data()))),
                   say("named", call("columns", data())),
                   say("one", call("cell", data(), {"int": 3}, text("name")))]
    setup = []
    for index, failing in enumerate((call("cell", data(), {"int": 5}, text("name")),
                                     call("select", data(), text("price")),
                                     call("filter", data(), text("qty"), text("~"), text("1")))):
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", failing), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", text("\nrefused")), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 6, "block": f"catch{index}"}]})
    return program(statements, [(name, MANIFEST, number) for number, name in enumerate(EXPORTS, 1)], setup)


def rows(*numbers):
    lines = TABLE.splitlines(keepends=True)
    return lines[0] + "".join(lines[number] for number in numbers)


@unittest.skipUnless(CC and AR, "C toolchain required")
class TableLibraryTests(unittest.TestCase):
    def test_csv_and_table_operations(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            library = json.loads((ROOT / "libraries" / "table.json").read_text(encoding="utf-8"))
            workspace.library("table", library)
            workspace.gubid("store-init", "app")
            workspace.apply("app", client())
            output = workspace.run_program("app", [MANIFEST])
        expected = [
            TABLE,
            rows(5, 2, 1, 3, 4),
            rows(1),
            rows(2, 3, 5),
            rows(2, 5),
            rows(2, 5),
            rows(1),
            rows(4),
            rows(2, 5),
            "qty\tname\n10\tDurand; Léa\n9\tBob \"the\" builder\n",
            "name\tcity\tqty\tcity_2\tarea\n"
            "Durand; Léa\tParis\t10\tParis\t105\n"
            "Durand; Léa\tParis\t10\tLyon\t48\n",
            "count\tsum\tmean\tmin\tmax\n3\t21.5\t7.166666666666667\t2.5\t10.0\n",
            "city\tcount\tsum\tmean\tmin\tmax\n"
            "Paris\t1\t10.0\t10.0\t10.0\t10.0\n"
            "Lyon Sud\t1\t9.0\t9.0\t9.0\t9.0\n"
            "Nice\t0\t0.0\t\t\t\n"
            "Lyon\t1\t2.5\t2.5\t2.5\t2.5\n",
            TABLE,
            'a\n"x,y"\n"say ""hi"""\n""\n',
        ]
        parts = output.split("--\n")
        for index, (got, wanted) in enumerate(zip(parts, expected)):
            with self.subTest(result=index):
                self.assertEqual(got, wanted)
        self.assertEqual(parts[len(expected)], "5name,city,qtyZoé\nrefused\nrefused\nrefused")


if __name__ == "__main__":
    unittest.main()
