"""The HTTP library shipped in libraries/http.json, against a local server."""
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, headers_present, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/http.library.json"
BODY = "name;qty\néclair;3\n".encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/data.csv")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        found = self.path == "/data.csv"
        self.send_response(200 if found else 404)
        content = BODY if found else b"missing"
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *args):
        pass


def client(base):
    """Print what each call gives, and `failed` for the calls that must raise."""
    setup, statements = [], []
    statements.append(say("got", call("get", {"text": base + "/moved"})))
    statements.append({"op": "call_inferred", "as": "saved", "function": "download",
                       "arguments": [{"value": {"text": base + "/data.csv"}}, {"value": {"text": "saved.csv"}}]})
    statements.append(say("read", call("read_text", {"text": "saved.csv"})))
    for index, url in enumerate((base + "/absent", "http://127.0.0.1:1/")):
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", call("get", {"text": url})), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", {"text": "failed\n"}), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 12, "block": f"catch{index}"}]})
    return program(statements, [("download", MANIFEST, 1), ("read_text", MANIFEST, 2), ("get", MANIFEST, 3)],
                   setup)


@unittest.skipUnless(CC and AR and headers_present("curl/curl.h", ["curl"]), "C toolchain and libcurl required")
class HttpLibraryTests(unittest.TestCase):
    def test_get_download_and_failures(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            library = json.loads((ROOT / "libraries" / "http.json").read_text(encoding="utf-8"))
            workspace.library("http", library)
            workspace.gubid("store-init", "app")
            workspace.apply("app", client(f"http://127.0.0.1:{server.server_port}"))
            workspace.gubid("build", "app", "--name", "app", "--output", "out", "--library", MANIFEST)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            result = subprocess.run([str(executable)], cwd=directory, check=True, capture_output=True,
                                    env={**os.environ, "no_proxy": "127.0.0.1"})
            self.assertEqual(result.stdout.replace(b"\r\n", b"\n"), BODY + BODY + b"failed\nfailed\n")
            self.assertEqual(Path(directory, "saved.csv").read_bytes(), BODY)
            self.assertEqual(list(Path(directory).glob("gubid-download-*")), [])


if __name__ == "__main__":
    unittest.main()
