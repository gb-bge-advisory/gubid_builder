"""The chart library shipped in libraries/charts.json, drawn without a display."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, line, program
from tests.test_graphics_library import AR, CC, ROOT, number, png_pixels, sdl_works


GRAPHICS = "out/compiled-data/graphics.library.json"
CHARTS = "out/compiled-data/charts.library.json"
FIRST, SECOND, WHITE, DARK = 3108836, 15238970, 0xFFFFFF, 2105636
TABLE = "Month\tSales\tCosts\nJan\t10\t5\nFeb\t20\t-8\nMar\tn/a\t12.5\n\n"


def client():
    window, statements = {"var": "window"}, []

    def local(name, value):
        statements.append({"op": "local", "as": name, "type": 1, "initial": value, "intention": "Value."})

    def chart(x, y, data, kind, dark=0):
        name = f"r{len(statements)}"
        local(name, call("chart", window, number(x), number(y), number(300), number(200),
                         {"text": data}, number(kind), number(dark)))
        statements.append(line(f"shown{len(statements)}", {"var": name}))

    local("window", call("open", {"text": "Charts"}, number(900), number(400)))
    local("cleared", call("clear", window, number(0)))
    chart(0, 0, TABLE, 0)
    chart(300, 0, TABLE, 1)
    chart(600, 0, TABLE, 2)
    chart(0, 200, "Month\tSales", 0, 1)
    chart(300, 200, "Value\n0.002\n0.0045\n", 0)
    chart(600, 200, "Name\tShare\nA\t-1\n", 2)
    local("saved", call("save_png", window, {"text": "charts.png"}))
    imports = [("open", GRAPHICS, 1), ("clear", GRAPHICS, 5), ("save_png", GRAPHICS, 15), ("chart", CHARTS, 1)]
    return program(statements, imports)


@unittest.skipUnless(os.environ.get("GUBID_REQUIRE_SDL") or (CC and AR and sdl_works()),
                     "C toolchain and SDL 3.4 required")
class ChartLibraryTests(unittest.TestCase):
    def test_bars_lines_pie_and_missing_data(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", json.loads(
                (ROOT / "libraries" / "graphics.json").read_text(encoding="utf-8")))
            source = (ROOT / "libraries" / "charts.json").read_text(encoding="utf-8")
            workspace.gubid("store-init", "charts")
            workspace.apply("charts", json.loads(source.replace("build/compiled-data", "out/compiled-data")))
            workspace.gubid("library-build", "charts", "--name", "charts", "--output", "out",
                            "--library", GRAPHICS)
            workspace.gubid("store-init", "client")
            workspace.apply("client", client())
            workspace.gubid("build", "client", "--name", "client", "--output", "out",
                            "--library", GRAPHICS, "--library", CHARTS)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("client") and p.suffix in ("", ".exe"))
            done = subprocess.run([executable], cwd=directory, capture_output=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            # Series drawn by each chart: two, two, two (pie), none without rows, one, no positive share.
            self.assertEqual(done.stdout, b"221010")
            shot = Path(directory, "charts.png")
            if os.environ.get("GUBID_SHOTS"):
                Path(os.environ["GUBID_SHOTS"], shot.name).write_bytes(shot.read_bytes())
            rows = png_pixels(shot)

            def colors(left, top):
                found = {}
                for row in rows[top:top + 200]:
                    for value in row[left:left + 300]:
                        found[value] = found.get(value, 0) + 1
                return found

            bars, lines, pie, empty, small = (colors(x, y) for x, y in
                                              ((0, 0), (300, 0), (600, 0), (0, 200), (300, 200)))
            # Bars cover far more than lines do; both series are visible in each chart.
            for found in (bars, lines, pie):
                self.assertGreater(found.get(FIRST, 0), 40)
                self.assertGreater(found[WHITE], 20000)
            for found in (bars, lines):
                self.assertGreater(found.get(SECOND, 0), 40)
            self.assertGreater(bars[FIRST], 2 * lines[FIRST])
            # Shares of Sales: 10 and 20 of 30.
            self.assertAlmostEqual(pie[SECOND] / pie[FIRST], 2, delta=0.15)
            self.assertGreater(empty[DARK], 55000)
            self.assertGreater(small.get(FIRST, 0), 2000)
            # Blank lines at the end take no room: March fills the right third.
            self.assertIn(SECOND, {value for row in rows[:200] for value in row[220:300]})

            # The chart application draws in a canvas widget; the text column of the file is no series.
            for name in ("widgets", "text", "table"):
                source = (ROOT / "libraries" / f"{name}.json").read_text(encoding="utf-8")
                workspace.gubid("store-init", name)
                workspace.apply(name, json.loads(source.replace("build/compiled-data", "out/compiled-data")))
                extra = ["--library", GRAPHICS] if name == "widgets" else []
                workspace.gubid("library-build", name, "--name", name, "--output", "out", *extra)
            viewer = (ROOT / "applications" / "chart.json").read_text(encoding="utf-8")
            workspace.gubid("store-init", "viewer")
            workspace.apply("viewer", json.loads(viewer.replace("build/compiled-data", "out/compiled-data")))
            manifests = [GRAPHICS, CHARTS] + [f"out/compiled-data/{name}.library.json"
                                              for name in ("widgets", "text", "table")]
            workspace.gubid("build", "viewer", "--name", "viewer", "--output", "out",
                            *[part for manifest in manifests for part in ("--library", manifest)])
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem == "viewer" and p.suffix in ("", ".exe"))
            Path(directory, "data.csv").write_text("city;country;people\nLyon;France;5\nTurin;Italy;8\n",
                                                   encoding="utf-8")
            for arguments in (["--shot", "sample.png"], ["data.csv", "--shot", "file.png"]):
                subprocess.run([executable, *arguments], cwd=directory, check=True, timeout=60)
                shot = Path(directory, arguments[-1])
                if os.environ.get("GUBID_SHOTS"):
                    Path(os.environ["GUBID_SHOTS"], "app-" + shot.name).write_bytes(shot.read_bytes())
                pixels = png_pixels(shot)
                self.assertEqual((len(pixels[0]), len(pixels)), (640, 400))
                found = {value for row in pixels for value in row}
                self.assertIn(FIRST, found)
                # Only the sample has a second series.
                self.assertEqual(SECOND in found, len(arguments) == 2)

            # The showcase: one picture per page of tabs, every page different.
            for name, needed in (("files", []), ("dates", []),
                                 ("picker", [GRAPHICS, "out/compiled-data/widgets.library.json",
                                             "out/compiled-data/text.library.json",
                                             "out/compiled-data/files.library.json"]),
                                 ("calendar", [GRAPHICS, "out/compiled-data/widgets.library.json",
                                               "out/compiled-data/dates.library.json"]),
                                 ("richtext", [GRAPHICS, "out/compiled-data/widgets.library.json"])):
                source = (ROOT / "libraries" / f"{name}.json").read_text(encoding="utf-8")
                workspace.gubid("store-init", name)
                workspace.apply(name, json.loads(source.replace("build/compiled-data", "out/compiled-data")))
                workspace.gubid("library-build", name, "--name", name, "--output", "out",
                                *[part for manifest in needed for part in ("--library", manifest)])
            showcase = (ROOT / "applications" / "showcase.json").read_text(encoding="utf-8")
            workspace.gubid("store-init", "showcase")
            workspace.apply("showcase", json.loads(showcase.replace("build/compiled-data", "out/compiled-data")))
            manifests = [manifest for manifest in manifests if "table." not in manifest]
            manifests += [f"out/compiled-data/{name}.library.json"
                          for name in ("files", "picker", "dates", "calendar", "richtext")]
            workspace.gubid("build", "showcase", "--name", "showcase", "--output", "out",
                            *[part for manifest in manifests for part in ("--library", manifest)])
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem == "showcase" and p.suffix in ("", ".exe"))
            pages = [f"page{number}.png" for number in range(1, 9)]
            subprocess.run([executable, "--shot", *pages], cwd=directory, check=True, timeout=60)
            pictures = []
            for page in pages:
                shot = Path(directory, page)
                if os.environ.get("GUBID_SHOTS"):
                    Path(os.environ["GUBID_SHOTS"], page).write_bytes(shot.read_bytes())
                pictures.append(png_pixels(shot))
            self.assertEqual((len(pictures[0][0]), len(pictures[0])), (640, 460))
            for first, second in zip(pictures, pictures[1:]):
                self.assertNotEqual(first, second)
            self.assertIn(SECOND, {value for row in pictures[4] for value in row})

            # The explorer: a model table over a frame, filtered and sorted from the command line.
            source = (ROOT / "libraries" / "frame.json").read_text(encoding="utf-8")
            workspace.gubid("store-init", "frame")
            workspace.apply("frame", json.loads(source.replace("build/compiled-data", "out/compiled-data")))
            workspace.gubid("library-build", "frame", "--name", "frame", "--output", "out",
                            "--library", "out/compiled-data/dates.library.json")
            explorer = (ROOT / "applications" / "explorer.json").read_text(encoding="utf-8")
            workspace.gubid("store-init", "explorer")
            workspace.apply("explorer", json.loads(explorer.replace("build/compiled-data", "out/compiled-data")))
            manifests = [GRAPHICS, CHARTS] + [f"out/compiled-data/{name}.library.json"
                                              for name in ("widgets", "text", "dates", "frame")]
            workspace.gubid("build", "explorer", "--name", "explorer", "--output", "out",
                            *[part for manifest in manifests for part in ("--library", manifest)])
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem == "explorer" and p.suffix in ("", ".exe"))
            for options, printed in (
                    ([], ["Rows: 8", "Lyon"]),
                    (["--filter", "people > 200", "--sort", "-area"], ["Rows: 6", "Bergen"]),
                    (["--filter", "city contains or", "--page", "1"], ["Rows: 1", "Porto"]),
                    (["--filter", "nope = 1", "--page", "2"],
                     ["Rows: 8 (unknown column, comparison or value)", "Lyon"])):
                result = subprocess.run([executable, *options, "--shot", "explorer.png"], cwd=directory,
                                        check=True, timeout=60, capture_output=True, text=True)
                self.assertEqual(result.stdout.splitlines(), printed)
            self.assertIn(SECOND, {value for row in png_pixels(Path(directory, "explorer.png"))
                                   for value in row})


if __name__ == "__main__":
    unittest.main()
