"""libraries/frame.json: typed data frames, checked against a small Python model."""
import csv
import datetime
from decimal import Decimal, ROUND_HALF_UP
import io
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
EXPORTS = {
    "read_csv": 1, "write_csv": 2, "rows": 3, "column_names": 4, "kind_of": 5, "cell_text": 6,
    "is_missing": 7, "get_int": 8, "get_number": 9, "with_texts": 10, "with_ints": 11,
    "with_numbers": 12, "select": 13, "rename": 14, "filter": 15, "sort": 16, "slice_rows": 17,
    "take": 18, "group_by": 19, "join": 20, "concat_rows": 21, "to_table": 22, "release": 23,
    "with_missing": 24, "compute": 26, "convert": 27, "fill_missing": 28, "distinct": 29,
    "date_part": 30, "round_to": 31, "format_to": 32, "describe": 33, "pivot": 34,
}
# Each library and those it needs, in build order.
LIBRARIES = (("dates", []), ("pack", []), ("frame", ["dates"]), ("frame_pack", ["frame", "pack", "dates"]))
COLUMNS = ["city", "item", "qty", "price", "day", "seen", "code"]
KINDS = [1, 1, 2, 3, 4, 6, 1]
FILTERS = [("qty", ">=", "5"), ("qty", "<", "4.5"), ("price", "<", "10.5"), ("day", ">=", "2024-03-01"),
           ("city", "contains", "ar"), ("qty", "missing", ""), ("price", "present", ""),
           ("item", "==", "nut"), ("item", "!=", "nut"), ("seen", "<=", "2024-02-01T00:00:00Z"),
           ("price", ">", "3"), ("city", "contains", "ür")]
AGGREGATES = ["count", "count:qty", "sum:qty", "sum:price", "mean:price", "mean:qty", "min:day",
              "max:price", "min:item", "first:item"]


def make_rows(seed, count):
    random.seed(seed)

    def maybe(value):
        return None if random.random() < 0.1 else value

    rows = []
    for _ in range(count):
        day = datetime.date(2024, 1, 1) + datetime.timedelta(days=random.randrange(120))
        seen = datetime.datetime(2024, 1, 1) + datetime.timedelta(seconds=random.randrange(10 ** 7))
        rows.append([
            maybe(random.choice(["Paris", "Arles", 'Le "Mans"', "Aix, sud", "Zürich", "two\nlines"])),
            maybe(random.choice(["bolt", "nut", "screw", "washer"])),
            maybe(random.randrange(-3, 12)),
            maybe(random.randrange(1, 4000) / 128),
            maybe(day),
            maybe(seen),
            maybe(random.choice(["007", "0012", "95100", "1234567890123456789012"])),
        ])
    return rows


def show(value, decimal=".", order="ymd"):
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(value).replace(".", decimal)
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, datetime.date):
        return value.strftime("%d/%m/%Y" if order == "dmy" else "%Y-%m-%d")
    return str(value)


def csv_text(names, rows, separator=",", decimal=".", order="ymd"):
    lines = []
    for row in [names, *[[show(value, decimal, order) for value in row] for row in rows]]:
        fields = ['"' + cell.replace('"', '""') + '"'
                  if any(mark in cell for mark in (separator, '"', "\n", "\r")) else cell for cell in row]
        lines.append(separator.join(fields) or '""')
    return "".join(f"{line}\n" for line in lines)


def filtered(rows, name, operator, value):
    at = COLUMNS.index(name)

    def keep(row):
        cell = row[at]
        if operator == "missing":
            return cell is None
        if cell is None:
            return False
        if operator == "present":
            return True
        if operator == "contains":
            return value in cell
        if name in ("qty", "price"):
            wanted = float(value)
        elif name == "day":
            wanted = datetime.date.fromisoformat(value)
        elif name == "seen":
            wanted = datetime.datetime.fromisoformat(value.rstrip("Z"))
        else:
            wanted = value
        return {"==": cell == wanted, "!=": cell != wanted, "<": cell < wanted, "<=": cell <= wanted,
                ">": cell > wanted, ">=": cell >= wanted}[operator]

    return [row for row in rows if keep(row)]


def ordered(rows, names, columns=COLUMNS):
    result = list(rows)
    for name in reversed(names):
        at, down = columns.index(name.lstrip("-")), name.startswith("-")
        present = [row for row in result if row[at] is not None]
        present.sort(key=lambda row: row[at].encode() if isinstance(row[at], str) else row[at],
                     reverse=down)
        result = present + [row for row in result if row[at] is None]
    return result


def aggregate(rows, wanted):
    what, _, name = wanted.partition(":")
    if not name:
        return len(rows)
    values = [row[COLUMNS.index(name)] for row in rows if row[COLUMNS.index(name)] is not None]
    if what == "count":
        return len(values)
    if what == "sum":
        return sum(values, 0.0 if name == "price" else 0)
    if not values:
        return None
    if what == "mean":
        return sum(values, 0.0) / len(values)
    return {"min": min, "max": max, "first": lambda items: items[0]}[what](values)


def grouped(rows, keys):
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[COLUMNS.index(key)] for key in keys), []).append(row)
    names = [*keys, *(wanted.replace(":", "_") for wanted in AGGREGATES)]
    return names, [[*key, *(aggregate(members, wanted) for wanted in AGGREGATES)]
                   for key, members in groups.items()]


def joined(rows, other, how):
    result = []
    for row in rows:
        pairs = [pair for pair in other if row[0] is not None and pair[0] == row[0]]
        for pair in pairs:
            result.append([*row, *pair[1:]])
        if not pairs and how in ("left", "outer"):
            result.append([*row, None, None])
    if how == "outer":
        for pair in other:
            if pair[0] is None or all(row[0] != pair[0] for row in rows):
                result.append([pair[0], *[None] * (len(COLUMNS) - 1), *pair[1:]])
    return [*COLUMNS, "zone", "qty_2"], result


def half_up(value, digits):
    scale = float(10 ** digits)
    return int(Decimal(value * scale).to_integral_value(ROUND_HALF_UP)) / scale


def described(rows):
    result = []
    for name in ("qty", "price"):
        values = sorted(float(row[COLUMNS.index(name)]) for row in rows if row[COLUMNS.index(name)] is not None)
        count = len(values)
        total = 0.0
        # The library adds in row order and measures the spread in sorted order.
        for row in rows:
            if row[COLUMNS.index(name)] is not None:
                total += row[COLUMNS.index(name)]
        mean = total / count
        squares = 0.0
        for value in values:
            squares += (value - mean) * (value - mean)
        result.append([name, count, len(rows) - count, mean, math.sqrt(squares / (count - 1)), values[0],
                       (values[(count - 1) // 2] + values[count // 2]) * 0.5, values[-1]])
    return ["column", "count", "missing", "mean", "std", "min", "median", "max"], result


def pivoted(rows, column, value, how):
    names, cells = grouped(rows, ["city", column])
    at = names.index(f"{how}_{value}")
    labels, cities, found = [], [], {}
    for row in cells:
        if row[1] is None:
            continue
        if row[1] not in labels:
            labels.append(row[1])
        if row[0] not in cities:
            cities.append(row[0])
        found[row[0], row[1]] = row[at]
    return (["city", *map(show, labels)],
            [[city, *(found.get((city, label)) for label in labels)] for city in cities])


def call(name, *arguments):
    return {"call": name, "args": list(arguments)}


def text(value):
    return {"text": value}


def words(value):
    if not value:
        return {"list": "names", "do": "new", "args": []}
    return {"list": "names", "do": "split", "args": [text(value), text(",")]}


class Client:
    def __init__(self):
        self.operations = [
            {"op": "ensure_builtins", "ids": [1, 5, 10, 11, 15, 16, 19, 23]},
            {"op": "standard_function", "as": "read_file", "library_id": 2, "external_id": 1,
             "parameters": ["Path."], "result": "Result."},
            {"op": "standard_function", "as": "output", "library_id": 84, "external_id": 3,
             "parameters": ["Text to write."], "result": "Result."},
            {"op": "standard_function", "as": "int_text", "library_id": 84, "external_id": 6,
             "parameters": ["Number."], "result": "Result."},
            {"op": "standard_function", "as": "float_text", "library_id": 84, "external_id": 13,
             "parameters": ["Number."], "result": "Result."},
        ]
        for name, external in EXPORTS.items():
            operation = {"op": "library_function", "as": name,
                         "manifest": "build/compiled-data/frame.library.json", "external_id": external}
            if name == "read_csv":
                operation["result_type_as"] = "frame"
            elif name in ("select", "distinct"):
                operation["parameter_types_as"] = [None, "names"]
            elif name == "pivot":
                operation["parameter_types_as"] = [None, "names", None, None, None]
            elif name == "with_numbers":
                operation["parameter_types_as"] = [None, None, "values"]
            elif name == "with_missing":
                operation["parameter_types_as"] = [None, None, "positions"]
            self.operations.append(operation)
        for name, external in (("to_bytes", 1), ("from_bytes", 2)):
            self.operations.append({"op": "library_function", "as": name,
                                    "manifest": "build/compiled-data/frame_pack.library.json",
                                    "external_id": external})
        self.operations.append({"op": "standard_function", "as": "not_a_frame", "library_id": 3,
                                "external_id": 10, "parameters": ["Text."], "result": "Result."})
        self.body = []
        self.count = 0

    def local(self, value, kind="frame"):
        self.count += 1
        name = f"v{self.count}"
        self.body.append({"op": "local", "as": name, "type": kind, "initial": value, "intention": "Value."})
        return {"var": name}

    def say(self, value):
        for item in (value, text("\x1e")):
            self.body.append({"op": "call_inferred", "function": "output", "arguments": [{"value": item}]})

    def show(self, value):
        """Print a frame as CSV and release it."""
        held = self.local(value)
        self.say(call("write_csv", held, text(","), text("."), text("ymd")))
        self.body.append({"op": "call_inferred", "function": "release", "arguments": [{"value": held}]})

    def batch(self):
        main = {"op": "function", "as": "main", "result_type": 1, "arguments": [], "intention": "Run.",
                "result_intention": "Status.",
                "body": [*self.body, {"op": "return", "value": {"int": 0}}]}
        return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                "operations": [*self.operations, main, {"op": "entry", "node": "main"}]}


def scenario(rows, other):
    """Return the client program and what it must print."""
    client, expected = Client(), []

    def frame(value, names, table):
        client.show(value)
        expected.append(csv_text(names, table))

    f = client.local(call("read_csv", call("read_file", text("data.csv")), text(""), text("."), text("ymd")))
    g = client.local(call("read_csv", call("read_file", text("other.csv")), text(";"), text(","), text("dmy")))
    client.say(call("int_text", call("rows", f)))
    expected.append(str(len(rows)))
    for name, kind in zip(COLUMNS, KINDS):
        client.say(call("int_text", call("kind_of", f, text(name))))
        expected.append(str(kind))
    client.say(call("write_csv", f, text(","), text("."), text("ymd")))
    expected.append(csv_text(COLUMNS, rows))
    client.say(call("write_csv", g, text(";"), text(","), text("dmy")))
    expected.append(csv_text(["city", "zone", "qty"], other, ";", ",", "dmy"))
    for name, operator, value in FILTERS:
        frame(call("filter", f, text(name), text(operator), text(value)), COLUMNS,
              filtered(rows, name, operator, value))
    for names in ("city,-qty", "-day,price", "item,city,-seen", "-code"):
        frame(call("sort", f, words(names)), COLUMNS, ordered(rows, names.split(",")))
    for keys in (["city"], ["item", "city"], []):
        names, table = grouped(rows, keys)
        frame(call("group_by", f, words(",".join(keys)), words(",".join(AGGREGATES))), names, table)
    for how in ("inner", "left", "outer"):
        names, table = joined(rows, other, how)
        frame(call("join", f, g, words("city"), text(how)), names, table)
    frame(call("slice_rows", f, {"int": 2}, {"int": 3}), COLUMNS, rows[2:5])
    frame(call("slice_rows", f, {"int": len(rows) - 1}, {"int": 30}), COLUMNS, rows[-1:])
    frame(call("select", f, words("day,city")), ["day", "city"], [[row[4], row[0]] for row in rows])
    frame(call("rename", f, text("qty"), text("count")),
          ["city", "item", "count", *COLUMNS[3:]], rows)
    frame(call("concat_rows", f, f), COLUMNS, rows + rows)
    # The client computes a column from two others.
    present = client.local(call("filter", f, text("qty"), text("present"), text("")))
    present = client.local(call("filter", present, text("price"), text("present"), text("")))
    values = client.local({"list": "values", "do": "new", "args": []}, "values")
    at = client.local({"int": 0}, 1)
    client.body.append({"op": "while", "condition": {"less": [at, call("rows", present)]}, "body": [
        {"op": "list", "do": "push", "type": "values", "args": [values, {"multiply_float64": [
            call("get_number", present, text("price"), at),
            {"int64_to_float64": call("get_int", present, text("qty"), at)}]}]},
        {"op": "assign", "variable": at["var"], "value": {"add": [at, {"int": 1}]}}]})
    kept = [row for row in rows if row[2] is not None and row[3] is not None]
    frame(call("with_numbers", present, text("amount"), values), [*COLUMNS, "amount"],
          [[*row, row[3] * row[2]] for row in kept])
    client.say(call("to_table", call("select", f, words("item,qty"))))
    expected.append("".join(f"{show(a)}\t{show(b)}\n" for a, b in [["item", "qty"],
                                                                   *[[r[1], r[2]] for r in rows]]))
    # Non-ASCII text shaped like a date stays text; BOM, CRLF and short rows are read.
    odd = client.local(call("read_csv", text("\ufeffa,b\r\nab/cd/€€,31/01/2024 10:00:00\r\n\r\n007\r\n"),
                            text(""), text("."), text("dmy")))
    client.say(call("write_csv", odd, text(","), text("."), text("ymd")))
    expected.append("a,b\nab/cd/€€,2024-01-31T10:00:00\n007,\n")

    # Packed bytes keep names, kinds and missing cells.
    packed = csv_text(COLUMNS, rows)
    for held, wanted, kinds in ((f, packed, KINDS), (odd, expected[-1], [])):
        back = client.local(call("from_bytes", call("to_bytes", held)))
        client.say(call("write_csv", back, text(","), text("."), text("ymd")))
        expected.append(wanted)
        for name, kind in zip(COLUMNS, kinds):
            client.say(call("int_text", call("kind_of", back, text(name))))
            expected.append(str(kind))
    empty = call("read_csv", text(""), text(""), text("."), text("ymd"))
    client.say(call("int_text", call("rows", call("from_bytes", call("to_bytes", empty)))))
    expected.append("0")
    # A column with no value reads as text, and still sums to 0.
    header = call("read_csv", text("q\n"), text(","), text("."), text("ymd"))
    frame(call("group_by", header, words(""), words("count,sum:q")), ["count", "sum_q"], [])
    blank = call("read_csv", text("a,q\nx,\nx,\n"), text(","), text("."), text("ymd"))
    frame(call("group_by", blank, words("a"), words("count,sum:q")), ["a", "count", "sum_q"], [["x", 2, 0]])
    positions = client.local({"list": "positions", "do": "new", "args": []}, "positions")
    for row in (1, 3):
        client.body.append({"op": "list", "do": "push", "type": "positions", "args": [positions, {"int": row}]})
    blanked = [list(row) for row in rows[:5]]
    for row in (1, 3):
        blanked[row][0] = None
    frame(call("with_missing", call("slice_rows", f, {"int": 0}, {"int": 5}), text("city"), positions),
          COLUMNS, blanked)

    # Columns are computed, converted and filled.
    def divided(a, b):
        return None if a is None or b is None or b == 0 else a / b

    def both(a, b, operation):
        return None if a is None or b is None else operation(a, b)

    def computed(name, left, operator, right, result):
        frame(call("compute", f, text(name), text(left), text(operator), text(right)), [*COLUMNS, name],
              [[*row, result(dict(zip(COLUMNS, row)))] for row in rows])

    computed("amount", "price", "*", "qty", lambda r: both(r["price"], r["qty"], lambda a, b: a * b))
    computed("twice", "qty", "*", "2", lambda r: both(r["qty"], 2, lambda a, b: a * b))
    computed("less", "qty", "-", "qty", lambda r: both(r["qty"], r["qty"], lambda a, b: a - b))
    computed("per", "price", "/", "qty", lambda r: divided(r["price"], r["qty"]))
    computed("age", "day", "-", "day", lambda r: both(r["day"], r["day"], lambda a, b: 0))
    computed("next", "day", "+", "1",
             lambda r: both(r["day"], 1, lambda a, b: a + datetime.timedelta(days=b)))

    def converted(name, kind, result, source=None):
        column = COLUMNS.index(name)
        frame(call("convert", source or f, text(name), {"int": kind}), COLUMNS,
              [[*row[:column], result(row[column]), *row[column + 1:]] for row in rows])

    converted("qty", 3, lambda v: None if v is None else float(v))
    converted("price", 1, lambda v: None if v is None else repr(v))
    converted("day", 1, lambda v: None if v is None else v.isoformat())
    converted("qty", 2, lambda v: v, call("convert", f, text("qty"), {"int": 3}))
    for name, value, filled in (("qty", "0", 0), ("city", "?", "?"), ("price", "2", 2.0),
                                ("day", "2024-05-01", datetime.date(2024, 5, 1))):
        column = COLUMNS.index(name)
        frame(call("fill_missing", f, text(name), text(value)), COLUMNS,
              [[*row[:column], filled if row[column] is None else row[column], *row[column + 1:]]
               for row in rows])

    # Duplicates, date parts, rounding, fixed decimals, summaries and pivots.
    def unique(table, positions):
        seen, kept = set(), []
        for row in table:
            key = tuple(row[at] for at in positions)
            if key not in seen:
                seen.add(key)
                kept.append(row)
        return kept

    frame(call("distinct", f, words("city,item")), COLUMNS, unique(rows, [0, 1]))
    frame(call("distinct", call("concat_rows", f, f), words("")), COLUMNS, unique(rows, range(len(COLUMNS))))
    for column, part, read in (("day", "year", lambda d: d.year), ("day", "month", lambda d: d.month),
                               ("day", "day", lambda d: d.day), ("day", "weekday", lambda d: d.isoweekday()),
                               ("seen", "hour", lambda d: d.hour), ("seen", "minute", lambda d: d.minute),
                               ("seen", "second", lambda d: d.second), ("seen", "weekday", lambda d: d.isoweekday())):
        at = COLUMNS.index(column)
        frame(call("date_part", f, text(column), text("part"), text(part)), [*COLUMNS, "part"],
              [[*row, None if row[at] is None else read(row[at])] for row in rows])
    negated = [[None if row[3] is None else row[3] * -1] for row in rows]
    minus = client.local(call("compute", f, text("neg"), text("price"), text("*"), text("-1")))
    names = [*COLUMNS, "neg"]
    minus_rows = [[*row, *extra] for row, extra in zip(rows, negated)]
    for column, digits in (("price", 2), ("price", 0), ("neg", 2), ("neg", 1), ("qty", 1)):
        at = names.index(column)
        frame(call("round_to", minus, text(column), {"int": digits}), names,
              [[*row[:at], row[at] if row[at] is None or column == "qty" else half_up(row[at], digits),
                *row[at + 1:]] for row in minus_rows])
    for column, digits in (("price", 3), ("neg", 1), ("qty", 2), ("qty", 0)):
        at = names.index(column)

        def fixed(value, digits=digits):
            if value is None:
                return None
            rounded = half_up(value, digits) if isinstance(value, float) else value
            return f"{rounded:.{digits}f}" if rounded else f"{0:.{digits}f}"

        frame(call("format_to", minus, text(column), {"int": digits}), names,
              [[*row[:at], fixed(row[at]), *row[at + 1:]] for row in minus_rows])
    frame(call("describe", f), *described(rows))
    for column, value, how in (("item", "qty", "sum"), ("item", "price", "mean"), ("day", "qty", "count")):
        frame(call("pivot", f, words("city"), text(column), text(value), text(how)),
              *pivoted(rows, column, value, how))

    def raises(kind, function, *arguments):
        client.body.append({"op": "try_statement", "body": [
            {"op": "call_inferred", "function": function,
             "arguments": [{"value": argument} for argument in arguments]}],
            "catches": [{"type": kind, "block": [{"op": "call_inferred", "function": "output",
                                                  "arguments": [{"value": text(f"error {kind}\x1e")}]}]}]})
        expected.append(f"error {kind}")

    raises(10, "kind_of", f, text("no"))
    raises(10, "filter", f, text("qty"), text("~"), text("1"))
    raises(16, "filter", f, text("qty"), text("contains"), text("1"))
    raises(16, "get_int", f, text("city"), {"int": 0})
    raises(11, "rename", f, text("qty"), text("city"))
    raises(10, "concat_rows", f, g)
    raises(10, "compute", f, text("a"), text("qty"), text("%"), text("2"))
    raises(10, "compute", f, text("a"), text("qty"), text("+"), text("nothing"))
    raises(16, "compute", f, text("a"), text("city"), text("+"), text("1"))
    raises(16, "compute", f, text("a"), text("day"), text("*"), text("2"))
    raises(16, "convert", f, text("city"), {"int": 2})
    raises(16, "convert", f, text("price"), {"int": 2})
    raises(16, "fill_missing", f, text("qty"), text("many"))
    raises(16, "read_csv", text('a\n"open'), text(""), text("."), text("ymd"))
    raises(17, "from_bytes", call("not_a_frame", text("junk")))
    raises(16, "date_part", f, text("qty"), text("p"), text("year"))
    raises(16, "date_part", f, text("day"), text("p"), text("hour"))
    raises(10, "date_part", f, text("day"), text("p"), text("week"))
    raises(16, "round_to", f, text("city"), {"int": 1})
    raises(16, "round_to", f, text("price"), {"int": 13})
    raises(10, "join", f, g, words("city"), text("right"))
    return client.batch(), expected


@unittest.skipUnless(CC and AR, "C compiler and archiver are required")
class FrameLibraryTests(unittest.TestCase):
    def test_pipeline_matches_model(self):
        rows = make_rows(5, 150)
        other = [["Paris", "north", 1.5], ["Arles", "south", None], ["Paris", "west", 2.25],
                 [None, "none", 3.0], ["Aix, sud", "south", -4.0]]
        other = [[city, zone, number] for city, zone, number in other]
        batch, expected = scenario(rows, other)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            for name, needed in LIBRARIES:
                workspace.gubid("store-init", f"{name}-source")
                workspace.gubid("graph-apply", f"{name}-source", str(ROOT / "libraries" / f"{name}.json"),
                                "--brief")
                workspace.gubid("library-build", f"{name}-source", "--name", name, *(
                    part for other_name in needed
                    for part in ("--library", f"build/compiled-data/{other_name}.library.json")))
            Path(directory, "data.csv").write_bytes(
                csv_text(COLUMNS, rows).replace("\n007", "\n007").encode())
            Path(directory, "other.csv").write_bytes(
                csv_text(["city", "zone", "qty"], other, ";", ",", "dmy").encode())
            Path(directory, "client.json").write_text(json.dumps(batch), encoding="utf-8")
            workspace.gubid("store-init", "app")
            applied = workspace.gubid("graph-apply", "app", "client.json", "--brief", check=False)
            self.assertEqual(applied.returncode, 0, applied.stderr[-2000:])
            workspace.gubid("build", "app", "--name", "app", *(
                part for name, _ in LIBRARIES
                for part in ("--library", f"build/compiled-data/{name}.library.json")))
            executable = next(p for p in Path(directory, "build", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            result = subprocess.run([str(executable)], capture_output=True, check=True, cwd=directory)
        printed = result.stdout.decode().replace("\r\n", "\n").split("\x1e")[:-1]
        self.assertEqual(len(printed), len(expected))
        for position, (got, wanted) in enumerate(zip(printed, expected)):
            self.assertEqual(got, wanted, f"output {position}")


if __name__ == "__main__":
    unittest.main()
