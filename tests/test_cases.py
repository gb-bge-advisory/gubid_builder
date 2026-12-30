"""gubid test runs the behaviour cases of tests/cases and reports the ones that fail."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid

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

    def test_every_committed_case_passes(self):
        for path in sorted(CASES.glob("*.json")):
            with self.subTest(path.name):
                count = len(json.loads(path.read_text(encoding="utf-8"))["cases"])
                done = self.run_cases(path)
                self.assertEqual(done.returncode, 0, done.stdout.decode(errors="replace"))
                self.assertIn(f"{count} cases, 0 failed".encode(), done.stdout)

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

    def test_refuses_an_incomplete_case_file(self):
        (self.root / "cases.json").write_text('{"cases": [{"name": "half", "batch": {}}]}', encoding="utf-8")
        done = self.run_cases("cases.json")
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"expected", done.stderr)


if __name__ == "__main__":
    unittest.main()
