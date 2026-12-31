"""gubid test runs the behaviour cases of tests/cases and reports the ones that fail."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import call, program, say

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests" / "cases"
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


@unittest.skipUnless(CC and AR, "C toolchain required")
class BehaviourCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.program = build_gubid(Path(temporary.name, "tool"), cc=CC, ar=AR)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def run_cases(self, path, cc=CC):
        return subprocess.run([self.program, "test", str(path), "--cc", cc], cwd=self.root, capture_output=True)

    # Windows programs are built with MinGW; the clang found there targets MSVC.
    @unittest.skipUnless(shutil.which("clang") and os.name != "nt", "non-Windows clang required")
    def test_collection_programs_compile_with_clang(self):
        # clang, unlike GCC, rejects the unused static inline runtime functions under -Werror
        for name in ("lists.json", "maps.json", "list_functions.json", "closures.json", "text_lists.json", "tasks.json"):
            with self.subTest(name):
                done = self.run_cases(CASES / name, shutil.which("clang"))
                self.assertEqual(done.returncode, 0, done.stdout.decode(errors="replace"))

    @unittest.skipUnless(shutil.which("x86_64-w64-mingw32-gcc-posix") or os.name == "nt", "MinGW GCC required")
    def test_windows_programs_with_lists_need_no_mingw_runtime(self):
        # __thread would make the program depend on libwinpthread-1.dll, absent outside MSYS2
        compiler = shutil.which("x86_64-w64-mingw32-gcc-posix") or CC
        objdump = shutil.which("x86_64-w64-mingw32-objdump") or shutil.which("objdump")
        case = json.loads((CASES / "text_lists.json").read_text(encoding="utf-8"))["cases"][0]
        (self.root / "batch.json").write_text(json.dumps(case["batch"]), encoding="utf-8")
        for arguments in (["store-init", "source"], ["graph-apply", "source", "batch.json"],
                          ["build", "source", "--name", "lists", "--cc", compiler]):
            subprocess.run([self.program, *arguments], cwd=self.root, check=True, capture_output=True)
        executable = next((self.root / "build" / "test-versions").glob("*lists.exe"))
        imports = subprocess.run([objdump, "-p", str(executable)], check=True, capture_output=True).stdout
        self.assertIn(b"KERNEL32.dll", imports)
        self.assertNotIn(b"libwinpthread", imports)

    @unittest.skipIf(os.name == "nt", "POSIX flock")
    def test_readers_share_the_database_and_say_when_it_is_in_use(self):
        import fcntl

        subprocess.run([self.program, "store-init", "source"], cwd=self.root, check=True, capture_output=True)

        def run():
            return subprocess.run([self.program, "functions", "source"], cwd=self.root, capture_output=True)

        with open(self.root / "source" / "code.gubid", "rb") as handle:
            fcntl.flock(handle, fcntl.LOCK_SH)
            self.assertEqual(run().returncode, 0)
            fcntl.flock(handle, fcntl.LOCK_EX)
            refused = run()
            self.assertEqual(refused.returncode, 1)
            self.assertIn(b"in use by another gubid command", refused.stderr)

    def test_every_committed_case_passes(self):
        for path in sorted(CASES.glob("*.json")):
            with self.subTest(path.name):
                count = len(json.loads(path.read_text(encoding="utf-8"))["cases"])
                done = self.run_cases(path)
                self.assertEqual(done.returncode, 0, done.stdout.decode(errors="replace"))
                self.assertIn(f"{count} cases, 0 failed".encode(), done.stdout)

    def test_a_missing_database_or_file_is_reported_in_one_line(self):
        for arguments, message in (
                (["functions", "absent"],
                 b"Error: no GUBID database in 'absent' (gubid store-init DIRECTORY creates one)\n"),
                (["test", "absent.json"], b"Error: cannot read 'absent.json'\n")):
            with self.subTest(arguments[0]):
                done = subprocess.run([self.program, *arguments], cwd=self.root, capture_output=True)
                self.assertEqual((done.returncode, done.stderr.replace(b"\r\n", b"\n")), (1, message))

    def test_a_leftover_generated_file_is_named(self):
        leftover = self.root / "build" / "compiled-data" / "p.lib-84.c"
        leftover.parent.mkdir(parents=True)
        case = json.loads((CASES / "text_lists.json").read_text(encoding="utf-8"))["cases"][0]
        (self.root / "batch.json").write_text(json.dumps(case["batch"]), encoding="utf-8")
        for arguments in (["store-init", "source"], ["graph-apply", "source", "batch.json"]):
            subprocess.run([self.program, *arguments], cwd=self.root, check=True, capture_output=True)
        leftover.write_bytes(b"")
        done = subprocess.run([self.program, "build", "source", "--name", "p", "--cc", CC], cwd=self.root,
                              capture_output=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn(b"p.lib-84.c' already exists", done.stderr)

    def test_binding_a_standard_function_keeps_a_newer_language_version(self):
        def apply(operations):
            batch = {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": operations}
            (self.root / "batch.json").write_text(json.dumps(batch), encoding="utf-8")
            done = subprocess.run([self.program, "graph-apply", "program", "batch.json"], cwd=self.root,
                                  capture_output=True)
            self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))

        subprocess.run([self.program, "store-init", "program"], cwd=self.root, check=True, capture_output=True)
        cases = json.loads((CASES / "lists.json").read_text(encoding="utf-8"))["cases"]
        apply(cases[0]["batch"]["operations"])
        apply([{"op": "standard_function", "as": "format", "library_id": 84, "external_id": 6,
                "parameters": ["Number."], "result": "Text."}])

    def test_a_call_moved_to_another_function_names_the_parameter_it_needs(self):
        def square_or_double(name, parameter, operation):
            return {"op": "function", "as": name, "result_type": 1, "intention": name,
                    "arguments": [{"as": parameter, "type": 1, "intention": "Number."}],
                    "body": [{"op": "return", "value": {operation: [{"arg": parameter}, {"arg": parameter}]}}]}

        operations = [square_or_double("double", "n", "add"), square_or_double("square", "s", "multiply"),
                      {"op": "function", "as": "main", "result_type": 1, "intention": "Entry.", "arguments": [],
                       "body": [{"op": "return", "value": {"call": "double", "args": [{"int": 5}]}}]},
                      {"op": "entry", "node": "main"}]

        def apply(operations, *options):
            batch = {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                     "operations": operations}
            (self.root / "batch.json").write_text(json.dumps(batch), encoding="utf-8")
            return subprocess.run([self.program, "graph-apply", "program", "batch.json", *options],
                                  cwd=self.root, capture_output=True)

        subprocess.run([self.program, "store-init", "program"], cwd=self.root, check=True, capture_output=True)
        nodes = json.loads(apply(operations).stdout)["aliases"]
        shown = subprocess.run([self.program, "function-show", "program", str(nodes["main"]), "--ids"],
                               cwd=self.root, check=True, capture_output=True).stdout.decode()
        call = re.search(rf"f{nodes['double']}\(.*?\)@(\d+)", shown)[1]
        inspected = subprocess.run([self.program, "inspect", "program", call], cwd=self.root, check=True,
                                   capture_output=True).stdout.decode()
        edge = re.search(r"edge (\d+) kind 2 position 0", inspected)[1]
        refused = apply([{"op": "remove_edge", "id": int(edge)},
                         {"op": "edge", "source": int(call), "target": nodes["square"], "kind": 2, "position": 0}])
        self.assertEqual(refused.returncode, 2)
        self.assertRegex(refused.stderr.decode(), rf"refers to definition \d+ but its call needs \d+")

    def test_reports_each_way_a_case_fails(self):
        program = json.loads((CASES / "language.json").read_text(encoding="utf-8"))["cases"][0]["batch"]
        cases = [
            {"name": "other output", "output": "41\n", "batch": program},
            {"name": "other status", "output": "42\n", "status": 3, "batch": program},
            {"name": "not refused", "refused": "anything", "batch": program},
            {"name": "other refusal", "refused": "never said",
             "batch": {"format": "gubid-graph-batch", "version": 1, "operations": [{"op": "nonsense"}]}},
        ]
        (self.root / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 1, done.stderr)
        for message in (b"expected output '41\n' but got", b"expected status 3 but got 0",
                        b"the batch was not refused", b"refused without 'never said'", b"4 cases, 4 failed"):
            self.assertIn(message, done.stdout)

    def test_shared_batch_libraries_input_arguments_and_files(self):
        def tool(*arguments):
            done = subprocess.run([self.program, *arguments, "--cc", CC] if arguments[0] == "library-build"
                                  else [self.program, *arguments], cwd=self.root, capture_output=True)
            self.assertEqual(done.returncode, 0, done.stderr.decode(errors="replace"))

        tool("store-init", "cli-source")
        tool("graph-apply", "cli-source", str(ROOT / "libraries" / "cli.json"))
        tool("library-build", "cli-source", "--name", "cli")

        manifest = "build/compiled-data/cli.library.json"
        setup = [{"op": "standard_function", "as": "argument", "library_id": 84, "external_id": 2},
                 {"op": "standard_function", "as": "read_file", "library_id": 2, "external_id": 1}]
        batch = program([say("asked", call("ask", {"text": "Name? "})),
                         say("given", call("argument", {"int": 0})),
                         say("content", call("read_file", {"text": "data/notes.txt"}))],
                        [("ask", manifest, 2)], setup)
        (self.root / "shared.json").write_text(json.dumps(batch), encoding="utf-8")
        given = {"arguments": ["two words"], "files": {"data/notes.txt": "kept\n"}}
        cases = [{**given, "name": "all keys", "input": "Ada\n", "output": "Name? Adatwo wordskept\n"},
                 {**given, "name": "no input", "output": "Name? two wordskept\n"},
                 {**given, "name": "own batch", "batch": "shared.json", "output": "Name? two wordskept\n"}]
        (self.root / "cases.json").write_text(
            json.dumps({"libraries": [manifest], "batch": batch, "cases": cases}), encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 0, done.stdout.decode(errors="replace"))
        self.assertIn(b"3 cases, 0 failed", done.stdout)

    def test_later_runs_and_expected_files(self):
        setup = [{"op": "standard_function", "as": name, "library_id": library, "external_id": number}
                 for name, library, number in (("argument", 84, 2), ("read_file", 2, 1), ("replace_file", 2, 3))]
        batch = program([say("before", call("read_file", {"text": "kept.txt"})),
                         {"op": "call_inferred", "as": "stored", "function": "replace_file",
                          "arguments": [{"value": {"text": "kept.txt"}},
                                        {"value": call("argument", {"int": 0})}]}], [], setup)
        first = {"arguments": ["one"], "files": {"kept.txt": "none"}, "output": "none"}
        second = {"arguments": ["two"], "output": "one", "expect_files": {"kept.txt": "two"}}
        cases = [{**first, "name": "persists", "batch": batch,
                  "expect_files": {"kept.txt": "one"}, "then": [second]},
                 {**first, "name": "later run", "batch": batch, "then": [{**second, "output": "none"}]},
                 {**first, "name": "content", "batch": batch, "expect_files": {"kept.txt": "other"}},
                 {**first, "name": "missing", "batch": batch, "expect_files": {"absent.txt": ""}}]
        (self.root / "cases.json").write_text(json.dumps({"cases": cases}), encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 1, done.stderr)
        for message in (b"later run (a later run): expected output 'none' but got",
                        b"the file 'kept.txt' should hold 'other' but holds",
                        b"the file 'absent.txt' was not written", b"4 cases, 3 failed"):
            self.assertIn(message, done.stdout)

        bad = {"name": "a", "output": "", "batch": {}, "then": [{"output": "", "files": {}}]}
        (self.root / "cases.json").write_text(json.dumps({"cases": [bad]}), encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"unknown key 'files'", done.stderr)

    def test_refuses_a_misspelled_key(self):
        for text, key in (('{"cases": [{"name": "a", "output": "", "batch": {}, "stdin": "x"}]}', b"stdin"),
                          ('{"batches": {}, "cases": [{"name": "a", "output": "", "batch": {}}]}', b"batches")):
            with self.subTest(key):
                (self.root / "cases.json").write_text(text, encoding="utf-8")
                done = self.run_cases("cases.json")
                self.assertEqual(done.returncode, 2)
                self.assertIn(b"unknown key '" + key + b"'", done.stderr)

    def test_refuses_an_incomplete_case_file(self):
        (self.root / "cases.json").write_text('{"cases": [{"name": "half", "batch": {}}]}', encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"expected", done.stderr)


if __name__ == "__main__":
    unittest.main()
