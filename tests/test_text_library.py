"""The core text library shipped in libraries/text.json."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import ProgramFailed, Workspace, call, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/text.library.json"
EXPORTS = ("join", "equals", "length", "part", "find", "trim", "lower", "upper", "replace", "number",
           "whole", "fixed", "read", "write_latin1", "cents", "money")
IMPORTS = [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)]
MIXED = "ÉCOLE az@[`{ AZ 漢 " * 500
LATIN = "Câble;é\u00a0ÿ\x7f€Ÿ\n" * 200


def value(item):
    return {"text": item} if isinstance(item, str) else {"int": item} if isinstance(item, int) else item


def application(cases):
    """Print the result of each (function, arguments, kind of result), followed by a bar."""
    setup, statements = [], []
    for number, (function, arguments, result) in enumerate(cases):
        values = []
        for place, argument in enumerate(arguments):
            if isinstance(argument, float):
                name = f"constant{number}_{place}"
                setup.append({"op": "node", "as": name, "kind": 33, "value": repr(argument),
                              "intention": "A number."})
                values.append(name)
            else:
                values.append(value(argument))
        found = call(function, *values)
        if result != str:
            found = call("format" if result == int else "shortest", found)
        statements.append(say(f"shown{number}", found))
        statements.append(say(f"mark{number}", value("|")))
    return program(statements, IMPORTS, setup)


class TextLibraryTests(unittest.TestCase):
    def test_functions_and_errors(self):
        cases = [
            (("join", ["é", "漢"], str), "é漢"),
            (("equals", ["a é", "a é"], int), "1"),
            (("equals", ["a", "A"], int), "0"),
            (("length", ["é!"], int), "3"),
            (("part", ["héllo", 3, 2], str), "ll"),
            (("find", ["banana", "na", 0], int), "2"),
            (("find", ["banana", "na", 3], int), "4"),
            (("find", ["banana", "x", 0], int), "-1"),
            (("find", ["ab", "", 2], int), "2"),
            (("trim", [" \t é y \r\n"], str), "é y"),
            (("trim", [" \n "], str), ""),
            (("trim", [""], str), ""),
            (("lower", [MIXED], str), MIXED.replace("A", "a").replace("Z", "z").replace("COLE", "cole")),
            (("upper", ["école az@[`{"], str), "éCOLE AZ@[`{"),
            (("replace", ["a.b.c", ".", "::"], str), "a::b::c"),
            (("replace", ["aaa", "aa", "b"], str), "ba"),
            (("number", [" 2.5\n"], float), "2.5"),
            (("whole", [" -42 "], int), "-42"),
            (("fixed", [2.5, 2], str), "2.50"),
            (("fixed", [-0.125, 2], str), "-0.13"),
            (("fixed", [-0.004, 2], str), "0.00"),
            (("fixed", [1234.5, 0], str), "1235"),
            (("fixed", [0.05, 3], str), "0.050"),
            (("fixed", [-12.0, 1], str), "-12.0"),
            # Latin-1 and Windows-1252 files; spreadsheets write them.
            (("write_latin1", ["latin.txt", LATIN], int), "0"),
            (("read", ["latin.txt"], str), LATIN),
            (("read", ["marked.txt"], str), "é漢"),
            (("cents", [" 12.50 "], int), "1250"),
            (("cents", ["7"], int), "700"),
            (("cents", ["-0.5"], int), "-50"),
            (("money", [0], str), "0.00"),
            (("money", [-5], str), "-0.05"),
            (("money", [123456], str), "1234.56"),
        ]
        failures = [
            (("cents", ["1.234"], int), 18),
            (("cents", ["1."], int), 18),
            (("cents", [".5"], int), 18),
            (("cents", ["1e3"], int), 18),
            (("cents", ["-"], int), 18),
            (("number", ["two"], float), 18),
            (("whole", ["1.5"], int), 18),
            (("part", ["é", 0, 1], str), 9),
            (("part", ["ab", 1, 2], str), 16),
            (("find", ["ab", "a", 3], int), 16),
            (("replace", ["ab", "", "x"], str), 16),
            (("fixed", [1.0, 16], str), 16),
            (("fixed", [1e18, 2], str), 18),
            (("write_latin1", ["never.txt", "é漢"], int), 18),
        ]
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("text", json.loads((ROOT / "libraries" / "text.json").read_text(encoding="utf-8")))

            def run(name, selected):
                workspace.gubid("store-init", name)
                workspace.apply(name, application(selected))
                return workspace.run_program(name, [MANIFEST])

            Path(directory, "marked.txt").write_bytes("\ufeffé漢".encode())
            output = run("results", [case for case, _ in cases])
            self.assertEqual(output.split("|"), [expected for _, expected in cases] + [""])
            self.assertEqual(Path(directory, "latin.txt").read_bytes(), LATIN.encode("cp1252"))
            for number, (case, exception) in enumerate(failures):
                with self.subTest(case=case), self.assertRaises(ProgramFailed) as caught:
                    run(f"failure{number}", [case])
                self.assertIn(f"exception {exception}", caught.exception.stderr)


if __name__ == "__main__":
    unittest.main()
