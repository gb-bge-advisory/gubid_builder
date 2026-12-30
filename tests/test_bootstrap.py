import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from gubid.compiler import compile_c
from scripts.embed_source import Program, batch, native_sources
from scripts.make_bootstrap import committed_files, compile_seed, self_build

ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")


class EmbeddedSourceTests(unittest.TestCase):
    def test_gubid_embeds_the_current_task_runtime(self):
        constants = set()
        pending = [json.loads((ROOT / "gubid/data/tools/gubid.json").read_text(encoding="utf-8"))]
        while pending:
            value = pending.pop()
            if isinstance(value, str):
                constants.add(value)
            elif isinstance(value, (dict, list)):
                pending.extend(value.values() if isinstance(value, dict) else value)
        for name in ("channels.c", "tasks.c"):
            with self.subTest(name):
                text = (ROOT / "gubid/data/runtime" / name).read_text(encoding="utf-8")
                self.assertTrue(text in constants, f"{name} differs from the text constant in gubid.json")

    def test_gubid_embeds_the_current_native_sources(self):
        program = Program()
        for library, source in native_sources().items():
            with self.subTest(source.name):
                text = source.read_text(encoding="utf-8")
                self.assertTrue(program.embedded(library) == text,
                                f"{source.name} changed; run python3 scripts/embed_source.py {library}")
                written = "".join(operation["arguments"][1]["value"]["args"][0]["text"]
                                  for operation in batch(program, library, text)["operations"]
                                  if operation["op"] == "call_inferred")
                self.assertEqual(written, text)


@unittest.skipUnless(CC and AR, "C toolchain required")
class BootstrapTests(unittest.TestCase):
    def test_committed_seed_builds_the_compiler_and_reproduces_itself(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            seed = compile_seed(root, cc=CC)
            # gubid compiles its own databases into the committed C; no Python compiler is involved.
            compiler, files = self_build(seed, root / "tool", cc=CC, ar=AR)
            committed = committed_files()
            self.assertEqual(sorted(committed), sorted(files))
            for name, text in files.items():
                self.assertTrue(committed[name] == text,
                                f"{name} is stale; run python3 scripts/make_bootstrap.py")

            database = root / "tool" / "program"
            exported = root / "program.sqlite"
            subprocess.run([sys.executable, "-m", "gubid", "store-export", str(database), str(exported)],
                           cwd=root, check=True, capture_output=True,
                           env={**os.environ, "PYTHONPATH": str(ROOT)})
            output = root / "compiler.c"
            subprocess.run([str(seed), "compile", str(database), str(output)], check=True, timeout=300)
            self.assertTrue(output.read_text(encoding="utf-8") == compile_c(exported),
                            "The seed compiler does not write the C of the Python compiler")
            self.assert_builds_without_python(compiler, root)

    def assert_builds_without_python(self, compiler, root):
        def gubid(*arguments):
            subprocess.run([sys.executable, "-m", "gubid", *arguments], cwd=root, check=True,
                           capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT)})

        gubid("store-init", "program")
        (root / "batch.json").write_text(json.dumps(
            {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
             "operations": OPERATIONS}), encoding="utf-8")
        gubid("graph-apply", "program", "batch.json")

        def build(name, *options, **environment):
            return subprocess.run(
                [str(compiler), "build", "program", "--name", name, "--output", "out/nested", *options],
                cwd=root, capture_output=True, env={**os.environ, **environment}, timeout=300)

        suffix = ".exe" if os.name == "nt" else ""
        done = build("demo", GUBID_CC=CC)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        self.assertEqual(done.stdout.decode(), "Generated data: out/nested/compiled-data/demo.c\n"
                                               f"Test executable: out/nested/test-versions/demo{suffix}\n")
        ran = subprocess.run([str(root / "out" / "nested" / "test-versions" / f"demo{suffix}")],
                             capture_output=True)
        self.assertEqual((ran.returncode, ran.stdout), (1, b"ok"))
        for name, options, environment, message in (
                ("demo", (), {}, b"'demo' already exists"),
                ("../demo", (), {}, b"only letters, digits"),
                ("asked", ("--cc", "gubid-no-such-cc"), {}, b"tried gubid-no-such-cc"),
                ("inherited", (), {"GUBID_CC": "gubid-no-such-cc"}, b"tried gubid-no-such-cc")):
            with self.subTest(name):
                done = build(name, *options, **environment)
                self.assertEqual((done.returncode, done.stdout), (1, b""))
                self.assertIn(message, done.stderr)


# Uses a GUBID standard library (int64) and native ones (bytes, process).
OPERATIONS = [
    {"op": "ensure_builtins", "ids": [1, 16, 19, 23]},
    {"op": "standard_function", "as": "minimum", "library_id": 1, "external_id": 1},
    *({"op": "standard_function", "as": name, "library_id": library, "external_id": number,
       "parameters": ["Input."], "result": "Output."}
      for name, library, number in (("bytes_of", 3, 10), ("text_of", 3, 11), ("output", 84, 3))),
    {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
     "return_argument_as": "returned", "result_type": 1, "arguments": [],
     "intention": "Print ok and return whether the smallest integer is negative.",
     "result_intention": "Exit status.", "return_argument_intention": "Exit status."},
    {"op": "entry", "node": "main"},
    {"op": "call_inferred", "as": "print", "function": "output", "block": "body", "position": 0,
     "arguments": [{"value": {"call": "text_of", "args": [{"call": "bytes_of", "args": [{"text": "ok"}]}]}}]},
    {"op": "call", "as": "lowest", "function": "minimum", "arguments": []},
    {"op": "return", "as": "done", "ghost": "return", "definition": "returned", "block": "body",
     "position": 1, "value": {"less": ["lowest", {"int": 0}]}},
]


if __name__ == "__main__":
    unittest.main()
