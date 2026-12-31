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
           "summarize", "to_csv", "compute", "join_on", "sort_by", "distinct", "group_by", "left_join",
           "rename", "drop", "slice_rows", "stack_tables")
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
    shown.append(call("compute", data(), text("twice"), text("qty"), text("*"), text("2")))
    pair = call("from_csv", text("a,b\n1,3\n5,0\n"), text(","))
    for operator in ("+", "-", "/"):
        shown.append(call("compute", pair, text("c"), text("a"), text(operator), text("b")))
    # Duplicated keys keep table order, empty keys match nothing, clashing names get _2.
    visits = call("from_csv", text("city,n\nParis,1\nLyon,2\n,3\nParis,4\nNice,5\n"), text(","))
    areas = call("from_csv", text("n,city\n105,Paris\n48,Lyon\n7,\n106,Paris\n"), text(","))
    shown.append(call("join_on", visits, areas, text("city")))
    # An empty separator takes the most frequent of , ; and tab outside quotes on the first line.
    shown.append(call("from_csv", text('"a,,,x"\tb\tc\n1,5\t2\t3\n'), text("")))
    shown.append(call("from_csv", text('\nk;"v,,,w";z,\n1;2;3\n'), text("")))
    shown.append(call("from_csv", text("a;b, c\n1;2, 3\n"), text("")))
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
                                     call("filter", data(), text("qty"), text("~"), text("1")),
                                     call("compute", data(), text("qty"), text("qty"), text("+"), text("1")),
                                     call("compute", data(), text("new"), text("price"), text("+"), text("1")),
                                     call("join_on", data(), data(), text("price")))):
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", failing), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", text("\nrefused")), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 6, "block": f"catch{index}"}]})
    return program(statements, [(name, MANIFEST, number) for number, name in enumerate(EXPORTS, 1)], setup)


def reshaping():
    table = call("from_csv", text("city,who,qty\nParis,b,2\nLyon,a,5\nParis,a,x\nNice,c,1\nParis,b,9\n"), text(","))
    areas = call("from_csv", text("city,area\nParis,105\nLyon,48\nParis,106\n"), text(","))
    number = lambda value: {"int": value}
    shown = [
        call("sort_by", table, text("city,-qty")), call("sort_by", table, text("-who,qty")),
        call("distinct", table, text("")), call("distinct", table, text("city")),
        call("group_by", table, text("city"), text("count,count:qty,sum:qty,mean:qty,min:qty,max:qty")),
        call("group_by", table, text("city,who"), text("count")),
        call("group_by", table, text(""), text("count,max:qty")),
        call("group_by", call("from_csv", text("a\n"), text(",")), text(""), text("count,mean:a")),
        call("left_join", table, areas, text("city")),
        call("rename", table, text("who"), text("name")),
        call("drop", table, text("city,qty")),
        call("slice_rows", table, number(1), number(2)), call("slice_rows", table, number(4), number(9)),
        call("stack_tables", table, call("from_csv", text("qty,city\n7,Metz\n"), text(","))),
    ]
    statements = []
    for index, value in enumerate(shown):
        statements += [say(f"shown{index}", value), say(f"mark{index}", text("--\n"))]
    setup = []
    failing = (call("group_by", table, text("city"), text("median:qty")),
               call("group_by", table, text("city"), text("sum")),
               call("rename", table, text("who"), text("qty")),
               call("slice_rows", table, number(-1), number(1)),
               call("stack_tables", table, areas), call("sort_by", table, text("-nope")))
    for index, value in enumerate(failing):
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", value), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", text("refused\n")), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 6, "block": f"catch{index}"}]})
    return program(statements, [(name, MANIFEST, number) for number, name in enumerate(EXPORTS, 1)], setup)


RESHAPED = [
    "city\twho\tqty\nLyon\ta\t5\nNice\tc\t1\nParis\ta\tx\nParis\tb\t9\nParis\tb\t2\n",
    "city\twho\tqty\nNice\tc\t1\nParis\tb\t2\nParis\tb\t9\nLyon\ta\t5\nParis\ta\tx\n",
    "city\twho\tqty\nParis\tb\t2\nLyon\ta\t5\nParis\ta\tx\nNice\tc\t1\nParis\tb\t9\n",
    "city\twho\tqty\nParis\tb\t2\nLyon\ta\t5\nNice\tc\t1\n",
    "city\tcount\tcount_qty\tsum_qty\tmean_qty\tmin_qty\tmax_qty\n"
    "Paris\t3\t2\t11.0\t5.5\t2.0\t9.0\nLyon\t1\t1\t5.0\t5.0\t5.0\t5.0\nNice\t1\t1\t1.0\t1.0\t1.0\t1.0\n",
    "city\twho\tcount\nParis\tb\t2\nLyon\ta\t1\nParis\ta\t1\nNice\tc\t1\n",
    "count\tmax_qty\n5\t9.0\n",
    "count\tmean_a\n0\t\n",
    "city\twho\tqty\tarea\nParis\tb\t2\t105\nParis\tb\t2\t106\nLyon\ta\t5\t48\nParis\ta\tx\t105\n"
    "Paris\ta\tx\t106\nNice\tc\t1\t\nParis\tb\t9\t105\nParis\tb\t9\t106\n",
    "city\tname\tqty\nParis\tb\t2\nLyon\ta\t5\nParis\ta\tx\nNice\tc\t1\nParis\tb\t9\n",
    "who\nb\na\na\nc\nb\n",
    "city\twho\tqty\nLyon\ta\t5\nParis\ta\tx\n",
    "city\twho\tqty\nParis\tb\t9\n",
    "city\twho\tqty\nParis\tb\t2\nLyon\ta\t5\nParis\ta\tx\nNice\tc\t1\nParis\tb\t9\nMetz\t\t7\n",
]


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
            workspace.gubid("store-init", "reshaping")
            workspace.apply("reshaping", reshaping())
            reshaped = workspace.run_program("reshaping", [MANIFEST]).split("--\n")
        self.assertEqual(len(reshaped), len(RESHAPED) + 1)
        for index, (got, wanted) in enumerate(zip(reshaped, RESHAPED)):
            with self.subTest(reshaped=index):
                self.assertEqual(got, wanted)
        self.assertEqual(reshaped[-1], "refused\n" * 6)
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
            "name\tcity\tqty\ttwice\n"
            "Durand; Léa\tParis\t10\t20.0\n"
            "Bob \"the\" builder\tLyon Sud\t9\t18.0\n"
            "say \"hi\"\tNice\t\t\n"
            "Zoé\tParis\tn/a\t\n"
            "Ann\tLyon\t2.5\t5.0\n",
            "a\tb\tc\n1\t3\t4.0\n5\t0\t5.0\n",
            "a\tb\tc\n1\t3\t-2.0\n5\t0\t5.0\n",
            "a\tb\tc\n1\t3\t0.3333333333333333\n5\t0\t\n",
            "city\tn\tn_2\nParis\t1\t105\nParis\t1\t106\nLyon\t2\t48\nParis\t4\t105\nParis\t4\t106\n",
            "a,,,x\tb\tc\n1,5\t2\t3\n",
            "k\tv,,,w\tz,\n1\t2\t3\n",
            "a\tb, c\n1\t2, 3\n",
        ]
        parts = output.split("--\n")
        for index, (got, wanted) in enumerate(zip(parts, expected)):
            with self.subTest(result=index):
                self.assertEqual(got, wanted)
        self.assertEqual(parts[len(expected)], "5name,city,qtyZoé\n" + "refused\n" * 5 + "refused")


if __name__ == "__main__":
    unittest.main()
