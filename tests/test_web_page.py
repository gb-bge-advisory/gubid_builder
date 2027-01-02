"""Web pages made by applications/web_page.gub from WebAssembly programs.

The page's script runs under Node; where Chrome or Edge is installed, the page
itself also runs in it.
"""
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

from tests.test_c_bindings import AR, CC, Workspace, committed
from tests.test_gubid_link import build_gubid

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
ZIG = importlib.util.find_spec("ziglang") is not None
BROWSER = next(filter(None, map(shutil.which, (
    "google-chrome", "chromium", "chrome", "msedge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))), None)

PROGRAM = """program
use "out/compiled-data/files.library.json"
    import list = 1 (_) -> _
    import folder = 4 (_) -> _
    import remove = 5 (_) -> _
    import rename = 6 (_, _) -> _

fn main  # Use the arguments, the input and files.
    out int64  # Status.
    print(add("hello ", add(argument(0), "\\n")))
    let input: text = read_input()  # Input.
    print(add(input, "\\n"))
    try:
        print(to_text(read_file("data.txt")))
    catch exception:
        print("no data\\n")
    let done: int64 = folder("made")  # Done.
    done = replace_file("made/draft.txt", to_bytes(add(argument(0), input)))
    done = rename("made/draft.txt", "made/final.txt")
    done = replace_file("gone.txt", to_bytes("x"))
    done = remove("gone.txt")
    print(list("."))
    print(list("made"))
    print(to_text(read_file("made/final.txt")))
    return 3

entry main
"""

RUN = r"""import fs from "node:fs";
const page = fs.readFileSync("page.html", "utf8");
(0, eval)(page.match(/<script id="wasi">([\s\S]*?)<\/script>/)[1]);
const program = Buffer.from(page.match(/id="program">([^<]*)</)[1], "base64");
const result = runWasi(program, { args: ["bob"], input: "in é", files: { "data.txt": Buffer.from("data\n") } });
for (const name in result.files) result.files[name] = Buffer.from(result.files[name]).toString();
const failed = runWasi(program, {});
process.stdout.write(JSON.stringify([result, failed.status, failed.errors.includes("bounds")]));
"""


@unittest.skipUnless(CC and AR and NODE and ZIG, "C toolchain, Node and the ziglang package required")
class WebPageTests(unittest.TestCase):
    def test_program_runs_in_a_web_page(self):
        suffix = ".cmd" if os.name == "nt" else ""
        cc, ar = str(ROOT / "scripts" / f"wasm-cc{suffix}"), str(ROOT / "scripts" / f"wasm-ar{suffix}")
        # gubid_files.h is found through CPATH; host include folders must not reach the WASM compiler.
        environment = mock.patch.dict(os.environ, {"PYTHON": sys.executable, "CPATH": str(ROOT / "libraries")})
        environment.start()
        self.addCleanup(environment.stop)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.gubid("store-init", "files")
            workspace.apply("files", committed("files"))
            workspace.gubid("library-build", "files", "--name", "files", "--output", "web", "--link", "static",
                            "--cc", cc, "--ar", ar)
            workspace.gubid("store-init", "app")
            workspace.apply("app", PROGRAM.replace("out/compiled-data", "web/compiled-data"))
            workspace.gubid("build", "app", "--name", "app", "--output", "web", "--cc", cc,
                            "--library", "web/compiled-data/files.library.json")
            program = next(p for p in Path(directory, "web", "test-versions").iterdir()
                           if p.stem.endswith("app") and p.suffix in ("", ".exe", ".wasm"))
            workspace.gubid("store-init", "maker")
            workspace.apply("maker", committed("web_page"))
            workspace.gubid("build", "maker", "--name", "web_page", "--output", "out")
            maker = next(p for p in Path(directory, "out", "test-versions").iterdir()
                         if p.stem.endswith("web_page") and p.suffix in ("", ".exe"))
            subprocess.run([str(maker), str(ROOT / "scripts" / "web" / "page.html"), str(program), "page.html"],
                           cwd=directory, check=True)
            Path(directory, "run.mjs").write_text(RUN, encoding="utf-8")
            ran = subprocess.run([NODE, "run.mjs"], cwd=directory, capture_output=True, encoding="utf-8",
                                 check=True, timeout=120)
            shown = None
            if BROWSER:
                address = Path(directory, "page.html").resolve().as_uri() + "#args=bob&input=in&run"
                shown = subprocess.run(
                    [BROWSER, "--headless", "--disable-gpu", "--no-sandbox", f"--user-data-dir={directory}/profile",
                     "--virtual-time-budget=10000", "--dump-dom", address],
                    capture_output=True, encoding="utf-8", timeout=120).stdout
        result, status, reported = json.loads(ran.stdout)
        self.assertEqual(result, {
            "status": 3, "errors": "",
            "output": "hello bob\nin é\ndata\nmade/\ndata.txt\nfinal.txt\nbobin é",
            "files": {"made/final.txt": "bobin é"}})
        # No argument: the program stops and the page says why.
        self.assertEqual((status, reported), (1, True))
        if shown is not None:
            self.assertIn("hello bob\nin\nno data\nmade/\nfinal.txt\nbobin</pre>", shown)
            self.assertIn("Exit status 3", shown)


if __name__ == "__main__":
    unittest.main()
