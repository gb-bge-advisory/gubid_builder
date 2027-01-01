"""The frame model test, compiled to WebAssembly (WASI) and run by Node."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace
from tests.test_frame_library import COLUMNS, LIBRARIES, csv_text, make_rows, scenario


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
NODE = shutil.which("node")
ZIG = importlib.util.find_spec("ziglang") is not None


@unittest.skipUnless(CC and AR and NODE and ZIG, "C toolchain, Node and the ziglang package required")
class WasmTests(unittest.TestCase):
    def test_frame_program_runs_as_webassembly(self):
        rows = make_rows(5, 150)
        other = [["Paris", "north", 1.5], ["Arles", "south", None], ["Paris", "west", 2.25],
                 [None, "none", 3.0], ["Aix, sud", "south", -4.0]]
        batch, expected = scenario(rows, other)
        suffix = ".cmd" if os.name == "nt" else ""
        cc, ar = str(ROOT / "scripts" / f"wasm-cc{suffix}"), str(ROOT / "scripts" / f"wasm-ar{suffix}")
        environment = mock.patch.dict(os.environ, {"PYTHON": sys.executable})
        environment.start()
        self.addCleanup(environment.stop)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            manifests = []
            for name, needed in LIBRARIES:
                workspace.gubid("store-init", f"{name}-source")
                workspace.gubid("graph-apply", f"{name}-source", str(ROOT / "libraries" / f"{name}.json"),
                                "--brief")
                workspace.gubid("library-build", f"{name}-source", "--name", name, "--link", "static",
                                "--cc", cc, "--ar", ar, *(
                                    part for other_name in needed
                                    for part in ("--library", f"build/compiled-data/{other_name}.library.json")))
                manifests += ["--library", f"build/compiled-data/{name}.library.json"]
            Path(directory, "data.csv").write_bytes(csv_text(COLUMNS, rows).encode())
            Path(directory, "other.csv").write_bytes(
                csv_text(["city", "zone", "qty"], other, ";", ",", "dmy").encode())
            Path(directory, "client.json").write_text(json.dumps(batch), encoding="utf-8")
            workspace.gubid("store-init", "app")
            workspace.gubid("graph-apply", "app", "client.json", "--brief")
            workspace.gubid("build", "app", "--name", "app", "--cc", cc, *manifests)
            program = next(p for p in Path(directory, "build", "test-versions").iterdir()
                           if p.stem.endswith("app") and p.suffix in ("", ".exe", ".wasm"))
            self.assertEqual(program.read_bytes()[:4], b"\0asm")
            result = subprocess.run([NODE, "--no-warnings", str(ROOT / "scripts" / "run_wasm.mjs"),
                                     str(program)], capture_output=True, cwd=directory, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace")[-2000:])
        printed = result.stdout.decode().split("\x1e")[:-1]
        self.assertEqual(len(printed), len(expected))
        for position, (got, wanted) in enumerate(zip(printed, expected)):
            self.assertEqual(got, wanted, f"output {position}")


if __name__ == "__main__":
    unittest.main()
