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

    def echo(self):
        """Answer with what was asked: method, two headers and the body."""
        sent = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        content = "{} {} {} ".format(self.command, self.headers.get("Content-Type"),
                                     self.headers.get("X-Token")).encode() + sent
        self.send_response(404 if self.path == "/absent" else 201)
        self.send_header("X-Method", self.command)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = echo

    def log_message(self, *args):
        pass


def requests(base):
    """Print the status, one header and the body of several requests."""
    statements = []

    def ask(name, method, path, headers="", body=""):
        statements.append({"op": "local", "as": name, "type": 5, "intention": "An answer.",
                           "initial": call("send", *({"text": value} for value in
                                                     (method, base + path, headers, body)))})
        answer = {"var": name}
        statements.append(say(f"{name}_status", call("format", call("status", answer))))
        statements.append(say(f"{name}_space", {"text": " "}))
        statements.append(say(f"{name}_method", call("header", answer, {"text": "x-METHOD"})))
        statements.append(say(f"{name}_space2", {"text": " "}))
        statements.append(say(f"{name}_body", call("content", answer)))
        statements.append(say(f"{name}_end", {"text": "\n"}))

    ask("found", "GET", "/moved")
    ask("missing", "GET", "/absent")
    ask("put", "PUT", "/echo", "X-Token: secret\nContent-Type: text/csv\n", "é;1")
    ask("patch", "PATCH", "/echo", "Content-Type: text/plain", "new")
    ask("delete", "DELETE", "/echo")
    ask("empty", "POST", "/echo", "Content-Type: text/plain")
    ask("head", "HEAD", "/echo")
    statements.append(say("posted", call("post", {"text": base + "/echo"}, {"text": "application/json"},
                                         {"text": '{"a":1}'})))
    setup = [{"op": "node", "as": "try_post", "kind": 4}, {"op": "node", "as": "catch_post", "kind": 4},
             {**say("bad", call("post", {"text": base + "/absent"}, {"text": "text/plain"}, {"text": "x"})),
              "block": "try_post", "position": 0},
             {**say("said", {"text": "\nfailed"}), "block": "catch_post", "position": 0}]
    statements.append({"op": "try_statement", "as": "guard", "body": "try_post",
                       "catches": [{"type": 12, "block": "catch_post"}]})
    return program(statements, [(name, MANIFEST, number) for number, name in
                                enumerate(("send", "status", "header", "content", "post"), 4)], setup)


ANSWERS = (
    "200  " + BODY.decode() + "\n"
    "404  missing\n"
    "201 PUT PUT text/csv secret é;1\n"
    "201 PATCH PATCH text/plain None new\n"
    "201 DELETE DELETE None None \n"
    "201 POST POST text/plain None \n"
    "201 HEAD \n"
    "POST application/json None {\"a\":1}\nfailed")


def client(base):
    """Print what each call gives, and `failed` for the calls that must raise."""
    setup, statements = [], []
    statements.append(say("got", call("get", {"text": base + "/moved"})))
    statements.append({"op": "call_inferred", "as": "saved", "function": "download",
                       "arguments": [{"value": {"text": base + "/data.csv"}}, {"value": {"text": "saved.csv"}}]})
    statements.append(say("read", call("read_text", {"text": "saved.csv"})))
    statements.append(say("any", call("read_any", {"text": "bom.csv"})))
    statements.append(say("remote", call("get_any", {"text": base + "/data.csv"})))
    for index, url in enumerate((base + "/absent", "http://127.0.0.1:1/")):
        setup += [{"op": "node", "as": f"try{index}", "kind": 4},
                  {"op": "node", "as": f"catch{index}", "kind": 4},
                  {**say(f"bad{index}", call("get", {"text": url})), "block": f"try{index}", "position": 0},
                  {**say(f"said{index}", {"text": "failed\n"}), "block": f"catch{index}", "position": 0}]
        statements.append({"op": "try_statement", "as": f"guard{index}", "body": f"try{index}",
                           "catches": [{"type": 12, "block": f"catch{index}"}]})
    imports = [("download", MANIFEST, 1), ("read_text", MANIFEST, 2), ("get", MANIFEST, 3),
               ("read_any", MANIFEST, 9), ("get_any", MANIFEST, 10)]
    return program(statements, imports, setup)


@unittest.skipUnless(CC and AR and headers_present("curl/curl.h", ["curl"]), "C toolchain and libcurl required")
class HttpLibraryTests(unittest.TestCase):
    def run_client(self, directory, make_batch):
        """Build the library and a client of a local server, run it and return what it printed."""
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
        library = json.loads((ROOT / "libraries" / "http.json").read_text(encoding="utf-8"))
        workspace.library("http", library)
        workspace.gubid("store-init", "app")
        workspace.apply("app", make_batch(f"http://127.0.0.1:{server.server_port}"))
        workspace.gubid("build", "app", "--name", "app", "--output", "out", "--library", MANIFEST)
        executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                          if p.stem.endswith("app") and p.suffix in ("", ".exe"))
        result = subprocess.run([str(executable)], cwd=directory, check=True, capture_output=True,
                                env={**os.environ, "no_proxy": "127.0.0.1"})
        return result.stdout.replace(b"\r\n", b"\n")

    def test_requests_with_method_headers_body_and_status(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.run_client(directory, requests).decode(), ANSWERS)
            self.assertEqual(list(Path(directory).glob("gubid-request-*")), [])

    def test_get_download_and_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "bom.csv").write_bytes("\ufeffUTF-8 é\n".encode())
            self.assertEqual(self.run_client(directory, client),
                             BODY + BODY + "UTF-8 é\n".encode() + BODY + b"failed\nfailed\n")
            self.assertEqual(Path(directory, "saved.csv").read_bytes(), BODY)
            self.assertEqual(list(Path(directory).glob("gubid-download-*")), [])


if __name__ == "__main__":
    unittest.main()
