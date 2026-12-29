import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STDLIB = ROOT / "gubid" / "data" / "stdlib"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")

# Reads "f BITS" (format), "p TEXT" (parse) and "m FUNCTION BITS BITS" (math) lines.
HARNESS = r"""
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { const unsigned char *data; size_t length; } gubid_text;
extern int64_t gubid_lib_84_fn_13(double value, gubid_text *result);
extern int64_t gubid_lib_84_fn_14(gubid_text text, double *result);
extern void gubid_process_cleanup(void);
extern int64_t gubid_lib_85_fn_1(double, double *);
extern int64_t gubid_lib_85_fn_4(double, double *);
extern int64_t gubid_lib_85_fn_14(double, double *);
extern int64_t gubid_lib_85_fn_16(double, double, double *);
static double value_of(uint64_t bits) { double v; memcpy(&v, &bits, 8); return v; }
static void show(int64_t status, double v) {
    uint64_t bits;
    memcpy(&bits, &v, 8);
    printf("%" PRId64 " %016" PRIx64 "\n", status, status ? 0 : bits);
}
int main(void) {
    char line[256];
    while (fgets(line, sizeof(line), stdin)) {
        line[strcspn(line, "\n")] = 0;
        if (line[0] == 'f') {
            gubid_text text;
            if (gubid_lib_84_fn_13(value_of(strtoull(line + 2, NULL, 16)), &text)) return 1;
            fwrite(text.data, 1, text.length, stdout);
            putchar('\n');
        } else if (line[0] == 'p') {
            gubid_text text = {(const unsigned char *)line + 2, strlen(line + 2)};
            double v = 0;
            int64_t status = gubid_lib_84_fn_14(text, &v);
            show(status, v);
        } else {
            int function;
            uint64_t first, second;
            double v = 0;
            int64_t status;
            if (sscanf(line + 2, "%d %" SCNx64 " %" SCNx64, &function, &first, &second) != 3) return 1;
            if (function == 1) status = gubid_lib_85_fn_1(value_of(first), &v);
            else if (function == 4) status = gubid_lib_85_fn_4(value_of(first), &v);
            else if (function == 14) status = gubid_lib_85_fn_14(value_of(first), &v);
            else status = gubid_lib_85_fn_16(value_of(first), value_of(second), &v);
            show(status, v);
        }
    }
    gubid_process_cleanup();
    return 0;
}
"""


def bits(value):
    return struct.pack(">d", value).hex()


def standard(alias, library, external):
    return {"op": "standard_function", "as": alias, "library_id": library, "external_id": external,
            "parameters": ["Input."], "result": "Output."}


# Prints the square root of its first argument.
PROGRAM = [
    {"op": "ensure_builtins", "ids": [1, 19, 23]},
    standard("argument", 84, 2), standard("output", 84, 3), standard("format", 84, 13),
    standard("parse", 84, 14), standard("square_root", 85, 1),
    {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
     "return_argument_as": "returned", "result_type": 1, "arguments": [],
     "intention": "Print the square root of the first argument.",
     "result_intention": "Exit status.", "return_argument_intention": "Exit status."},
    {"op": "entry", "node": "main"},
    {"op": "call_inferred", "as": "print", "function": "output", "block": "body", "position": 0,
     "arguments": [{"value": {"call": "format", "args": [{"call": "square_root", "args": [
         {"call": "parse", "args": [{"call": "argument", "args": [{"int": 0}]}]}]}]}}]},
    {"op": "return", "as": "done", "ghost": "return", "definition": "returned",
     "value": {"int": 0}, "block": "body", "position": 1},
]


@unittest.skipUnless(CC and AR, "C toolchain required")
class Float64LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        harness = Path(cls.directory.name, "harness.c")
        harness.write_text(HARNESS, encoding="utf-8")
        cls.harness = str(Path(cls.directory.name, "harness"))
        subprocess.run([CC, "-std=c99", "-O2", str(harness), str(STDLIB / "process.c"),
                        str(STDLIB / "float64.c"), "-o", cls.harness, "-lm",
                        *(["-lshell32"] if os.name == "nt" else [])], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def run_lines(self, lines):
        done = subprocess.run([self.harness], input="".join(f"{line}\n" for line in lines),
                              capture_output=True, text=True, check=True)
        return done.stdout.splitlines()

    def test_formats_and_parses_like_python(self):
        generator = random.Random(64)
        values = [0.0, -0.0, 1.0, -1.5, 0.1, 1e15, 1e16, 1e-4, 1e-5, 1e300, 5e-324,
                  2.2250738585072014e-308, 1.7976931348623157e308, 9007199254740993.0]
        values += [sign * 2.0**exponent for exponent in range(-1074, 1024) for sign in (1, -1)]
        while len(values) < 30000:
            value = struct.unpack(">d", generator.getrandbits(64).to_bytes(8, "big"))[0]
            if math.isfinite(value):
                values.append(value)
        texts = self.run_lines(f"f {bits(value)}" for value in values)
        # assertEqual on lists this long takes minutes to report a difference.
        self.assertEqual(len(texts), len(values))
        self.assertEqual([(text, value) for text, value in zip(texts, values) if text != repr(value)][:5], [])
        parsed = self.run_lines(f"p {text}" for text in texts)
        self.assertEqual(len(parsed), len(values))
        self.assertEqual([(text, result) for text, result, value in zip(texts, parsed, values)
                          if result != f"0 {bits(value)}"][:5], [])

    def test_parses_only_finite_decimal_numbers(self):
        accepted = ["5", "+5", "-.5", "5.", "1E3", "2.5e-3", "1e-999"]
        refused = ["", ".", "-", "1e", "1e+", " 1", "1 ", "0x10", "inf", "nan", "1,5", "1e999"]
        results = self.run_lines(f"p {text}" for text in accepted + refused)
        self.assertEqual(results[:len(accepted)], [f"0 {bits(float(text))}" for text in accepted])
        self.assertEqual(results[len(accepted):], [f"18 {0:016x}"] * len(refused))

    def test_math_functions_raise_numeric_range_instead_of_returning_non_finite_values(self):
        cases = [(1, 9.0, 0.0, 3.0), (1, -1.0, 0.0, None), (4, -2.5, 0.0, -3.0),
                 (14, 0.0, 0.0, None), (16, 2.0, 10.0, 1024.0), (16, 10.0, 400.0, None)]
        results = self.run_lines(f"m {function} {bits(a)} {bits(b)}" for function, a, b, _ in cases)
        self.assertEqual(results, [f"18 {0:016x}" if expected is None else f"0 {bits(expected)}"
                                   for *_, expected in cases])

    def test_program_using_the_float_libraries_builds_and_runs(self):
        directory = Path(self.directory.name)

        def gubid(*arguments):
            subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=directory, check=True,
                           capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

        gubid("store-init", "program")
        Path(directory, "batch.json").write_text(json.dumps(
            {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
             "operations": PROGRAM}), encoding="utf-8")
        gubid("graph-apply", "program", "batch.json")
        for linkage in ("static", "shared"):
            with self.subTest(linkage):
                gubid("build", "program", "--name", linkage, "--link", linkage)
                program = next(directory.joinpath("build", "test-versions").glob(f"{linkage}*"))
                done = subprocess.run([program, "2"], capture_output=True)
                self.assertEqual((done.returncode, done.stdout), (0, repr(math.sqrt(2)).encode()))


if __name__ == "__main__":
    unittest.main()
