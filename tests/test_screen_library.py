"""The full-screen library shipped in libraries/screen.json."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/screen.library.json"
EXPORTS = ("open", "close", "clear", "put", "styled", "key", "rows", "columns", "menu", "view")
CLEAR = "\x1b[2J\x1b[H"
UP, DOWN, RIGHT, HOME, END, PAGE_DOWN = (
    "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[H", "\x1b[F", "\x1b[6~")


def text(value):
    return {"text": value}


def rows(frame):
    """What a terminal would show for one frame, without the styles."""
    screen = {}
    for row, column, shown in re.findall(r"\x1b\[(\d+);(\d+)H((?:[^\x1b]|\x1b\[\d+m)*)", frame):
        line = screen.get(int(row), "").ljust(int(column) - 1)
        screen[int(row)] = line[:int(column) - 1] + re.sub(r"\x1b\[\d+m", "", shown)
    return screen


def client():
    listing = "name\tvalue\n" + "".join(f"row{i:02d} abcdefghijklmnop\n" for i in range(30))
    outputs = [call("format", call("open")),
               call("format", call("rows")),
               call("format", call("columns")),
               call("styled", text("x"), text("red")),
               call("styled", text("y"), text("unknown")),
               call("format", call("menu", text("Pick"), text("alpha\nbeta\ngamma\n"))),
               call("format", call("menu", text("Again"), text("alpha"))),
               call("format", call("menu", text("Empty"), text(""))),
               call("format", call("view", text(listing), {"int": 1})),
               call("format", call("view", text("é\x1b]0;t\x07 \x7f\u009b2J\n"), {"int": 0})),
               call("key"),
               call("format", call("close"))]
    statements = []
    for index, value in enumerate(outputs):
        # The mark is written after the call, so it separates what was drawn from the result.
        statements += [{"op": "local", "as": f"result{index}", "type": 5, "initial": value,
                        "intention": "Result."},
                       say(f"mark{index}", text("|")), say(f"shown{index}", {"var": f"result{index}"})]
    return program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)])


@unittest.skipUnless(CC and AR, "C toolchain required")
class ScreenLibraryTests(unittest.TestCase):
    def test_menu_and_viewer_driven_by_keys(self):
        # First menu: down past the end wraps to the top, up wraps to the last choice.
        keys = DOWN * 3 + UP + "\r" + "q" + DOWN + PAGE_DOWN + UP + END + RIGHT + HOME + "q" + "q" + "z"
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            library = json.loads((ROOT / "libraries" / "screen.json").read_text(encoding="utf-8"))
            workspace.library("screen", library)
            workspace.gubid("store-init", "app")
            workspace.apply("app", client())
            workspace.gubid("build", "app", "--name", "app", "--output", "out", "--library", MANIFEST)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("app") and p.suffix in ("", ".exe"))
            done = subprocess.run([executable], input=keys.encode(), capture_output=True, check=True)
        output = done.stdout.decode()
        self.assertTrue(output.startswith("|0|24|80|\x1b[31mx\x1b[0m|y" + CLEAR), output[:80])
        before, *frames = output.split(CLEAR)
        # The text after a widget belongs to the last frame it drew.
        results = [frame.split("|")[1] for frame in frames if "|" in frame]
        self.assertEqual(results, ["2", "-1", "0", "0"])
        self.assertIn("|-1|-1", output)
        self.assertEqual(output.split("|")[-2:], ["z", "0"])

        menu = [rows(frame.split("|")[0]) for frame in frames[:5]]
        self.assertEqual(menu[0], {1: "Pick", 2: "> alpha", 3: "  beta", 4: "  gamma"})
        self.assertEqual([next(line for line in frame.values() if line.startswith("> ")) for frame in menu],
                         ["> alpha", "> beta", "> gamma", "> alpha", "> gamma"])

        view = [rows(frame.split("|")[0]) for frame in frames[6:13]]
        self.assertEqual([frame[24] for frame in view],
                         [f"lines {a}-{a + 21} of 30  arrows scroll, q closes" for a in (1, 2, 9, 8, 9, 9, 1)])
        for frame in view:
            self.assertEqual(len(frame), 24)
        self.assertEqual((view[0][1], view[0][2], view[0][23]),
                         ("name value", "row00 abcdefghijklmnop", "row21 abcdefghijklmnop"))
        # Sideways scrolling moves the header and the lines together.
        self.assertEqual((view[5][1], view[5][2]), ("ue", "cdefghijklmnop"))
        self.assertEqual(view[6][2], "row00 abcdefghijklmnop")
        # Control characters in the text never reach the terminal.
        self.assertEqual(rows(frames[13].split("|")[0])[1], "é?]0;t? ??2J")


if __name__ == "__main__":
    unittest.main()
