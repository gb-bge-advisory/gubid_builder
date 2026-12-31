"""libraries/dates.json: calendar arithmetic, parsing and formatting, checked against Python."""
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
EPOCH = datetime.date(1970, 1, 1)
EXPORTS = {
    "date_of_parts": 1, "year_of": 2, "month_of": 3, "day_of": 4, "weekday_of": 5, "add_months": 6,
    "parse_date": 7, "format_date": 8, "datetime_of_parts": 9, "date_of": 10, "time_of": 11,
    "parse_datetime": 12, "format_datetime": 13, "parse_timestamp": 14, "format_timestamp": 15,
    "now": 16, "kind_of": 17,
}
STEP = 997
FIRST, LAST = -719162, 2932896
KINDS = {
    "2024-02-29": 1, "2023-02-29": 0, "1900-02-29": 0, "2000-02-29": 1, "2024-13-01": 0,
    "2024-1-01": 0, "0000-01-01": 0, "2024-01-01 ": 0, "": 0, "hello": 0,
    "2024-01-01 10:30": 2, "2024-01-01T10:30:05": 2, "2024-01-01T10:30:05.5": 2,
    "2024-01-01T10:30:05.123456": 2, "2024-01-01T10:30:05.1234567": 0, "2024-01-01T24:00": 0,
    "2024-01-01T10:60": 0, "2024-01-01T10:30:": 0, "2024-01-01T10:30:05.": 0, "2024-01-01X10:30": 0,
    "2024-01-01T10:30Z": 3, "2024-01-01T10:30:05.25-03:30": 3, "2024-01-01T10:30+2:00": 0,
    "2024-01-01Z": 0, "2024-01-01+02:00": 0,
}
TIMESTAMPS = ["1969-12-31T23:59:59.999999Z", "2024-03-05T01:02:03+02:00", "2024-03-05T23:30:00-01:45",
              "0001-01-01T00:00:00Z", "9999-12-31T23:59:59.000001Z"]


def call(name, *arguments):
    return {"call": name, "args": list(arguments)}


def number(value):
    return call("shortest", {"int64_to_float64": value})


def client():
    operations = [
        {"op": "ensure_builtins", "ids": [1, 5, 10, 11, 15, 16, 19, 23]},
        {"op": "standard_function", "as": "output", "library_id": 84, "external_id": 3,
         "parameters": ["Text to write."], "result": "Result."},
        {"op": "standard_function", "as": "shortest", "library_id": 84, "external_id": 13,
         "parameters": ["Number."], "result": "Result."},
    ]
    for name, external in EXPORTS.items():
        operations.append({"op": "library_function", "as": name,
                           "manifest": "build/compiled-data/dates.library.json", "external_id": external})

    body = []

    def say(value):
        body.append({"op": "call_inferred", "function": "output", "arguments": [{"value": value}]})
        body.append({"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": "\n"}}]})

    body.append({"op": "local", "as": "day", "type": 1, "initial": {"int": FIRST}, "intention": "Date."})
    body.append({"op": "while", "condition": {"less_equal": [{"var": "day"}, {"int": LAST}]}, "body": [
        {"op": "local", "as": "written", "type": 5, "initial": call("format_date", {"var": "day"}),
         "intention": "Text."},
        {"op": "call_inferred", "function": "output", "arguments": [{"value": {"var": "written"}}]},
        {"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": " "}}]},
        {"op": "call_inferred", "function": "output",
         "arguments": [{"value": number(call("weekday_of", {"var": "day"}))}]},
        {"op": "require", "condition": {"equal": [call("parse_date", {"var": "written"}), {"var": "day"}]},
         "exception": 18},
        {"op": "require", "condition": {"equal": [call("date_of_parts", call("year_of", {"var": "day"}),
                                                       call("month_of", {"var": "day"}),
                                                       call("day_of", {"var": "day"})), {"var": "day"}]},
         "exception": 18},
        {"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": "\n"}}]},
        {"op": "assign", "variable": "day", "value": {"add": [{"var": "day"}, {"int": STEP}]}}]})

    for text in KINDS:
        say(number(call("kind_of", {"text": text})))
    for text in TIMESTAMPS:
        parsed = call("parse_timestamp", {"text": text})
        say(call("format_timestamp", parsed, {"int": 0}))
        if not text.startswith("0001"):  # Behind UTC, its first instant is in year 0.
            say(call("format_timestamp", parsed, {"int": -330}))
        say(call("format_datetime", parsed))
    say(call("format_datetime", call("parse_datetime", {"text": "1969-07-20 20:17:40.5"})))
    say(call("format_date", call("date_of", call("parse_datetime", {"text": "1969-07-20 20:17"}))))
    say(number(call("time_of", call("parse_datetime", {"text": "1969-07-20 00:00:01"}))))
    say(call("format_datetime", call("datetime_of_parts", call("date_of_parts", {"int": 2024}, {"int": 1}, {"int": 31}),
                                     {"int": 23}, {"int": 59}, {"int": 58}, {"int": 7})))
    for start, months in (("2024-01-31", 1), ("2023-01-31", 1), ("2024-03-31", -13), ("2024-11-15", 2)):
        say(call("format_date", call("add_months", call("parse_date", {"text": start}), {"int": months})))
    say(number({"divide": [call("now"), {"int": 1000000}]}))
    for index, bad in enumerate((call("parse_date", {"text": "2024-01-01T10:00"}),
                                 call("date_of_parts", {"int": 2023}, {"int": 2}, {"int": 29}),
                                 call("parse_datetime", {"text": "2024-01-01"}),
                                 call("parse_timestamp", {"text": "2024-01-01T10:00"}),
                                 call("year_of", {"int": LAST + 1}))):
        body.append({"op": "try_statement", "body": [
            {"op": "local", "as": f"never{index}", "type": 1, "initial": bad, "intention": "Not reached."},
            {"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": "accepted\n"}}]}],
            "catches": [{"type": 18, "block": [
                {"op": "call_inferred", "function": "output",
                 "arguments": [{"value": {"text": "refused\n"}}]}]}]})
    body.append({"op": "return", "value": {"int": 0}})
    operations.append({"op": "function", "as": "main", "result_type": 1, "arguments": [],
                       "intention": "Exercise dates.", "result_intention": "Status.", "body": body})
    operations.append({"op": "entry", "node": "main"})
    return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
            "operations": operations}


def python_instant(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def written(moment, minutes):
    local = moment.astimezone(datetime.timezone(datetime.timedelta(minutes=minutes)))
    text = local.replace(tzinfo=None).isoformat()
    if minutes == 0:
        return text + "Z"
    sign = "-" if minutes < 0 else "+"
    return f"{text}{sign}{abs(minutes) // 60:02}:{abs(minutes) % 60:02}"


@unittest.skipUnless(CC and AR, "C toolchain required")
class DatesLibraryTests(unittest.TestCase):
    def test_dates_match_python(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.gubid("store-init", "dates-source")
            workspace.gubid("graph-apply", "dates-source", str(ROOT / "libraries" / "dates.json"), "--brief")
            workspace.gubid("library-build", "dates-source", "--name", "dates")
            import json
            Path(directory, "client.json").write_text(json.dumps(client()), encoding="utf-8")
            workspace.gubid("store-init", "app")
            workspace.gubid("graph-apply", "app", "client.json", "--brief")
            workspace.gubid("build", "app", "--name", "app",
                            "--library", "build/compiled-data/dates.library.json")
            executable = next(p for p in Path(directory, "build", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            before = int(time.time())
            result = subprocess.run([str(executable)], capture_output=True, check=True, cwd=directory,
                                    env=os.environ)
            after = int(time.time())
        lines = iter(result.stdout.decode().replace("\r\n", "\n").split("\n"))
        for days in range(FIRST, LAST + 1, STEP):
            date = EPOCH + datetime.timedelta(days=days)
            self.assertEqual(next(lines), f"{date.isoformat()} {date.isoweekday()}.0")
        for text, kind in KINDS.items():
            self.assertEqual(next(lines), f"{kind}.0", text)
        for text in TIMESTAMPS:
            moment = python_instant(text)
            self.assertEqual(next(lines), written(moment, 0), text)
            if not text.startswith("0001"):
                self.assertEqual(next(lines), written(moment, -330), text)
            self.assertEqual(next(lines), moment.astimezone(datetime.timezone.utc).replace(tzinfo=None).isoformat())
        self.assertEqual([next(lines) for _ in range(8)], [
            "1969-07-20T20:17:40.500000", "1969-07-20", "1000000.0", "2024-01-31T23:59:58.000007",
            "2024-02-29", "2023-02-28", "2023-02-28", "2025-01-15",
        ])
        self.assertTrue(before <= float(next(lines)) <= after)
        self.assertEqual([next(lines) for _ in range(5)], ["refused"] * 5)


if __name__ == "__main__":
    unittest.main()
