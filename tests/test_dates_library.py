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


ZONES = [
    "UTC", "Etc/GMT+12", "Europe/Paris", "Europe/Dublin", "Europe/Moscow", "America/New_York",
    "America/Havana", "America/Santiago", "America/Nuuk", "Africa/Casablanca", "Africa/Cairo",
    "Asia/Kolkata", "Asia/Kathmandu", "Asia/Gaza", "Asia/Jerusalem", "Australia/Lord_Howe",
    "Pacific/Apia", "Pacific/Chatham", "Antarctica/Troll",
]
MICRO = 1000000


def zone_folder():
    """A folder of compiled zone files: the system's, or the one installed beside GCC on Windows."""
    folders = [os.environ.get("TZDIR"), "/usr/share/zoneinfo"]
    if CC:
        folders.append(Path(CC).resolve().parents[1] / "share" / "zoneinfo")
    return next((Path(f) for f in folders if f and Path(f, "Europe", "Paris").is_file()), None)


def zone_client():
    """Read a zone name as argument, then one number of microseconds per line."""
    operations = [{"op": "ensure_builtins", "ids": [1, 5, 10, 11, 15, 16, 19, 23]}]
    for name, external, count in (("argument", 2, 1), ("output", 3, 1), ("format", 6, 1),
                                  ("parse", 7, 1), ("read_line", 17, 0)):
        operations.append({"op": "standard_function", "as": name, "library_id": 84, "external_id": external,
                           "parameters": ["Value."] * count, "result": "Result."})
    operations.append({"op": "standard_function", "as": "equal_bytes", "library_id": 3, "external_id": 8,
                       "parameters": ["First.", "Second."], "result": "Result."})
    for name, external, parameters in (("length", 3, 1), ("part", 5, 3), ("as_bytes", 10, 1), ("as_text", 11, 1)):
        operations.append({"op": "standard_function", "as": name, "library_id": 3, "external_id": external,
                           "parameters": ["Value."] * parameters, "result": "Result."})
    for name, external in {"load_zone": 18, "zone_offset": 19, "to_local": 20, "from_local": 21,
                           "zone_abbreviation": 22, "format_in_zone": 23}.items():
        operations.append({"op": "library_function", "as": name,
                           "manifest": "build/compiled-data/dates.library.json", "external_id": external})

    def say(value, end=" "):
        return [{"op": "call_inferred", "function": "output", "arguments": [{"value": value}]},
                {"op": "call_inferred", "function": "output", "arguments": [{"value": {"text": end}}]}]

    zone, time_ = {"var": "zone"}, {"var": "time"}
    loop = [
        {"op": "local", "as": "time", "type": 1, "initial": call("parse", call("as_text", call(
            "part", call("as_bytes", {"var": "line"}), {"int": 0},
            {"subtract": [call("length", call("as_bytes", {"var": "line"})), {"int": 1}]}))),
         "intention": "Input."},
        *say(call("format", call("zone_offset", zone, time_))),
        *say(call("format", call("to_local", zone, time_))),
        *say(call("format", call("from_local", zone, time_))),
        *say(call("zone_abbreviation", zone, time_)),
        *say(call("format_in_zone", zone, time_), "\n"),
        {"op": "assign", "variable": "line", "value": call("read_line")},
    ]
    main = [
        {"op": "try_statement", "body": [
            {"op": "local", "as": "zone", "type": 15, "initial": call("load_zone", call("argument", {"int": 0})),
             "intention": "Zone."},
            {"op": "local", "as": "line", "type": 5, "initial": call("read_line"), "intention": "Input line."},
            {"op": "while", "condition": {"equal": [call("equal_bytes", call("as_bytes", {"var": "line"}),
                                                         call("as_bytes", {"text": ""})), {"int": 0}]},
             "body": loop}],
         "catches": [{"type": number_, "block": say({"text": f"error {number_}"}, "\n")}
                     for number_ in (10, 14, 17)]},
        {"op": "return", "value": {"int": 0}}]
    operations.append({"op": "function", "as": "main", "result_type": 1, "arguments": [],
                       "intention": "Exercise zones.", "result_intention": "Status.", "body": main})
    operations.append({"op": "entry", "node": "main"})
    return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
            "operations": operations}


def zone_instants(zone):
    """Instants every 37 days from 1880 to 2100, and both sides of each change of offset."""
    epoch = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)

    def state(seconds):
        # Not fromtimestamp: on Windows it refuses instants before 1970.
        local = (epoch + datetime.timedelta(seconds=seconds)).astimezone(zone)
        return local.utcoffset(), local.tzname()

    utc = datetime.timezone.utc
    first = int(datetime.datetime(1880, 1, 1, tzinfo=utc).timestamp())
    last = int(datetime.datetime(2100, 1, 1, tzinfo=utc).timestamp())
    instants, previous, before = [], first, state(first)
    for seconds in range(first, last, 9 * 86400):
        now = state(seconds)
        if now != before:
            low, high = previous, seconds
            while high - low > 1:
                middle = (low + high) // 2
                low, high = (middle, high) if state(middle) == before else (low, middle)
            instants += [high - 1, high, high + 1800, high - 1800]
            before = now
        previous = seconds
    return sorted(set(instants + list(range(first, last, 37 * 86400 + 3601))))


@unittest.skipUnless(CC and AR and zone_folder(), "C toolchain and zone files required")
class TimeZoneTests(unittest.TestCase):
    def test_named_zones_match_python(self):
        import json
        import zoneinfo
        folder = zone_folder()
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.gubid("store-init", "dates-source")
            workspace.gubid("graph-apply", "dates-source", str(ROOT / "libraries" / "dates.json"), "--brief")
            workspace.gubid("library-build", "dates-source", "--name", "dates")
            Path(directory, "client.json").write_text(json.dumps(zone_client()), encoding="utf-8")
            workspace.gubid("store-init", "app")
            workspace.gubid("graph-apply", "app", "client.json", "--brief")
            workspace.gubid("build", "app", "--name", "app",
                            "--library", "build/compiled-data/dates.library.json")
            executable = next(p for p in Path(directory, "build", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))

            def run(name, lines, tzdir=folder):
                environment = {key: value for key, value in os.environ.items() if key != "TZDIR"}
                if tzdir:
                    environment["TZDIR"] = str(tzdir)
                result = subprocess.run([str(executable), name], capture_output=True, check=True,
                                        cwd=directory, env=environment,
                                        input="".join(f"{line}\n" for line in lines).encode())
                return result.stdout.decode().replace("\r\n", "\n").splitlines()

            epoch = datetime.datetime(1970, 1, 1)
            one = datetime.timedelta(microseconds=1)
            for name in ZONES:
                with open(folder / name, "rb") as stream:
                    zone = zoneinfo.ZoneInfo.from_file(stream, key=name)
                instants = zone_instants(zone)
                # A fraction of a second before the epoch checks rounding toward the past.
                values = [seconds * MICRO for seconds in instants] + [-1]
                printed = run(name, values)
                self.assertEqual(len(printed), len(values), name)
                for value, line in zip(values, printed):
                    local = (epoch + value * one).replace(tzinfo=datetime.timezone.utc).astimezone(zone)
                    offset = local.utcoffset() // datetime.timedelta(seconds=1)
                    naive = epoch + value * one
                    back = value - naive.replace(tzinfo=zone).utcoffset() // one
                    minutes = int(offset / 60)
                    expected = [str(offset), str(value + offset * MICRO), str(back), local.tzname(),
                                written((epoch + value * one).replace(tzinfo=datetime.timezone.utc), minutes)]
                    self.assertEqual(line.split(" "), expected, f"{name} at {value}")

            for bad, error in (("Europe/Nowhere", 10), ("Europe", 10), ("../zoneinfo/UTC", 14),
                               ("/etc/passwd", 14), ("", 14), ("C:x", 14)):
                self.assertEqual(run(bad, []), [f"error {error}"], bad)
            beside = executable.parent / "zoneinfo" / "Test"
            beside.mkdir(parents=True)
            shutil.copyfile(folder / "Asia" / "Kolkata", beside / "Here")
            (beside / "Text").write_text("not a zone file, but long enough to be read as one\n",
                                         encoding="utf-8")
            self.assertEqual(run("Test/Here", [0], tzdir=None)[0].split(" ")[0], "19800")
            self.assertEqual(run("Test/Text", [], tzdir=None), ["error 17"])
            self.assertEqual(run("Test/Here", []), ["error 10"])  # TZDIR replaces the other places.
            if Path("/usr/share/zoneinfo/Europe/Paris").is_file():
                self.assertEqual(run("Europe/Paris", [0], tzdir=None)[0].split(" ")[0], "3600")


if __name__ == "__main__":
    unittest.main()
