"""The target program in applications/data_shell.json: web datasets explored from a command line."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, headers_present
from tests.test_http_library import BODY, Handler


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
LIBRARIES = ("cli", "http", "table", "screen", "array")


@unittest.skipUnless(CC and AR and headers_present("curl/curl.h", ["curl"]), "C toolchain and libcurl required")
class DataShellTests(unittest.TestCase):
    def test_session(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertEqual(BODY.decode(), "name;qty\néclair;3\n")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            manifests = []
            for name in LIBRARIES:
                workspace.gubid("store-init", name + "-source")
                workspace.gubid("graph-apply", name + "-source", str(ROOT / "libraries" / f"{name}.json"))
                workspace.gubid("library-build", name + "-source", "--name", name)
                manifests += ["--library", f"build/compiled-data/{name}.library.json"]
            workspace.gubid("import", "json-source", str(ROOT / "gubid" / "data" / "tools" / "json.json"))
            workspace.gubid("library-build", "json-source", "--name", "json")
            json_library = ["--library", "build/compiled-data/json.library.json"]
            workspace.gubid("store-init", "tj-source")
            workspace.gubid("graph-apply", "tj-source", str(ROOT / "libraries" / "table_json.json"), "--brief")
            workspace.gubid("library-build", "tj-source", "--name", "table_json", *json_library)
            manifests += [*json_library, "--library", "build/compiled-data/table_json.library.json"]
            workspace.gubid("store-init", "app")
            workspace.gubid("graph-apply", "app", str(ROOT / "applications" / "data_shell.json"), "--brief")
            workspace.gubid("build", "app", "--name", "app", *manifests)
            executable = next(p for p in Path(directory, "build", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            Path(directory, "shops.csv").write_text("shop,city\nNord,Lille\nSud,Nice\n", encoding="utf-8")
            Path(directory, "nums.csv").write_text("x,y,m,w\n1,8,1,a\n2,6,,b\n3,4,3,c\n4,2,8,d\n", encoding="utf-8")
            Path(directory, "items.json").write_text('[{"item": "pen", "qty": 2}, {"item": "cup"}]', encoding="utf-8")
            Path(directory, "old.csv").write_bytes("prix;ville, dépt\r\n5 €;Orléans, 45\r\n".encode("cp1252"))
            typed = "\n".join((
                f"load stock http://127.0.0.1:{server.server_port}/data.csv",
                "load shops shops.csv",
                "join stock shops as=all",
                "filter all city = Nice",
                "filter all qty > 2 as=big",
                "sort all shop",
                "select big name,shop",
                "show all rows=1",
                "list",
                "show nothing",
                "sort all price",
                "show all rows=many",
                "load gone http://127.0.0.1:1/",
                "dance",
                "",
                "stats all qty",
                "stats all qty by=city as=c",
                "show c",
                "save c out.csv",
                "save c missing/out.csv",
                "join stock shops on=name",
                "compute all double qty * 2",
                "compute all qty qty * 2",
                "join shops all on=city as=again",
                "view stock",
                # A spreadsheet export: Windows encoding, semicolons and no separator given.
                "load old old.csv",
                "show old",
                "show all -n 1",
                "sort all city,-shop as=ordered",
                "group all city count,sum:qty as=g",
                "group all - count",
                "distinct all name",
                "distinct all as=same",
                "rename all qty units",
                "drop all shop,city",
                "leftjoin shops stock on=shop",
                "leftjoin shops c on=city",
                "append shops shops as=twice",
                "append shops stock",
                "rename all nope x",
                "drop all",
                "describe all qty",
                "load n nums.csv",
                "describe n m",
                "correlate n x y as=r",
                "show r",
                "correlate c count sum",
                "describe all name",
                "load j items.json",
                "save j items.csv",
                "save j copy.json",
                "quit",
            )) + "\n"
            result = subprocess.run([str(executable)], input=typed.encode(), cwd=directory, capture_output=True,
                                    check=True, env={**os.environ, "no_proxy": "127.0.0.1"})
            saved = Path(directory, "out.csv").read_text(encoding="utf-8").splitlines()
            items = Path(directory, "items.csv").read_text(encoding="utf-8").splitlines()
            copied = json.loads(Path(directory, "copy.json").read_text(encoding="utf-8"))
        self.assertEqual(items, ["item,qty", "pen,2", "cup,"])
        self.assertEqual(copied, [{"item": "pen", "qty": 2}, {"item": "cup", "qty": None}])
        self.assertEqual([line.split(",")[:3] for line in saved],
                         [["city", "count", "sum"], ["Lille", "1", "3.0"], ["Nice", "1", "3.0"]])
        output = result.stdout.decode().replace("\r\n", "\n").split("data> ")
        self.assertEqual(output[0], "GUBID data shell. Type help.\n")
        answers = output[1:]
        self.assertEqual(answers[0], "stock: 1 rows, columns name,qty\n")
        self.assertEqual(answers[1], "shops: 2 rows, columns shop,city\n")
        self.assertEqual(answers[2], "all: 2 rows\n")
        self.assertEqual(answers[3], "name    qty  shop  city\néclair  3    Sud   Nice\n(1 rows)\n")
        self.assertEqual(answers[4], "big: 2 rows\n")
        self.assertEqual(answers[5].splitlines()[1].split(), ["éclair", "3", "Nord", "Lille"])
        self.assertEqual(answers[6], "name    shop\néclair  Nord\néclair  Sud\n(2 rows)\n")
        self.assertEqual(answers[7], "name    qty  shop  city\néclair  3    Nord  Lille\n(2 rows)\n")
        self.assertEqual(sorted(line.split(":")[0] for line in answers[8].splitlines()),
                         ["all", "big", "shops", "stock"])
        self.assertEqual(answers[9:15], [
            "unknown table, column or operator\n",
            "unknown table, column or operator\n",
            "missing or invalid argument\n",
            "cannot download or read it\n",
            "unknown command: dance (type help)\n",
            "",
        ])
        self.assertEqual(answers[15].splitlines()[1].split(), ["2", "6.0", "3.0", "3.0", "3.0"])
        self.assertEqual(answers[16], "c: 2 rows\n")
        self.assertEqual([line.split()[:3] for line in answers[17].splitlines()[1:3]],
                         [["Lille", "1", "3.0"], ["Nice", "1", "3.0"]])
        self.assertEqual(answers[18:20], ["out.csv: 2 rows written\n", "cannot write it\n"])
        self.assertEqual(answers[20], "unknown table, column or operator\n")
        self.assertEqual([line.split()[-1] for line in answers[21].splitlines()[:3]], ["double", "6.0", "6.0"])
        self.assertEqual(answers[22:24], ["that column already exists\n", "again: 2 rows\n"])
        # Without a terminal there is no screen to take over, so view prints the whole table.
        self.assertEqual(answers[24], "name    qty\néclair  3\n(1 rows)\n")
        self.assertEqual(answers[25], "old: 1 rows, columns prix,ville, dépt\n")
        self.assertEqual(answers[26].splitlines()[1].split(), ["5", "€", "Orléans,", "45"])
        self.assertEqual(answers[27], answers[7])
        self.assertEqual(answers[28:31], ["ordered: 2 rows\n", "g: 2 rows\n", "count\n2\n(1 rows)\n"])
        self.assertEqual(answers[31].splitlines()[1:], ["éclair  3    Nord  Lille", "(1 rows)"])
        self.assertEqual(answers[32], "same: 2 rows\n")
        self.assertEqual(answers[33].splitlines()[0].split(), ["name", "units", "shop", "city"])
        self.assertEqual(answers[34], "name    qty\néclair  3\néclair  3\n(2 rows)\n")
        self.assertEqual(answers[35], "unknown table, column or operator\n")
        self.assertEqual(answers[36].splitlines()[1].split()[:4], ["Nord", "Lille", "1", "3.0"])
        self.assertEqual(answers[37:41], ["twice: 4 rows\n", "unknown table, column or operator\n",
                                          "unknown table, column or operator\n", "missing or invalid argument\n"])
        self.assertEqual(answers[41].splitlines()[1].split(), ["2", "0", "3.0", "0.0"] + ["3.0"] * 5)
        self.assertEqual(answers[42], "n: 4 rows, columns x,y,m,w\n")
        measures = dict(zip(*(line.split() for line in answers[43].splitlines()[:2])))
        self.assertEqual([measures[name] for name in ("count", "missing", "mean", "min", "q25", "median", "q75", "max")],
                         ["3", "1", "4.0", "1.0", "2.0", "3.0", "5.5", "8.0"])
        self.assertAlmostEqual(float(measures["deviation"]), (26 / 3) ** 0.5)
        self.assertEqual(answers[44], "r: 1 rows\n")
        self.assertAlmostEqual(float(answers[45].splitlines()[1]), -1.0)
        # A column that never changes has no correlation, and a column of words has no measures.
        self.assertEqual(answers[46:], ["the command failed\n", "missing or invalid argument\n",
                                        "j: 2 rows, columns item,qty\n", "items.csv: 2 rows written\n",
                                        "copy.json: 2 rows written\n", ""])


if __name__ == "__main__":
    unittest.main()
