"""The graphics library shipped in libraries/graphics.gub, on SDL3 without a display.

SDL3 is found through CPATH, LIBRARY_PATH and, to run, LD_LIBRARY_PATH (PATH on Windows).
"""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, ProgramFailed, call, committed, line, program, say


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc") or shutil.which("gcc")
AR = shutil.which("ar")
MANIFEST = "out/compiled-data/graphics.library.json"
EXPORTS = ("open", "close", "next_event", "post_event", "clear", "fill_rect", "draw_rect", "line",
           "fill_circle", "draw_text", "present", "width", "height", "pixel", "save_png", "load_png",
           "image_width", "image_height", "draw_image", "free_image", "ticks", "text_width",
           "line_height", "fill_round_rect", "clip", "set_clipboard", "get_clipboard", "wrap_line",
           "span_width", "span_index", "draw_span", "shade", "path", "move_to", "line_to", "quad_to",
           "cubic_to", "close_path", "ellipse", "arc", "add_round_rect", "fill_path", "fill_gradient",
           "stroke_path", "free_path", "limit", "move_path", "scale_path", "rotate_path", "text_path",
           "draw_image_rotated", "open_scene3d", "close_scene3d", "new_mesh", "free_mesh", "add_vertex",
           "clear_scene3d", "camera", "set_light", "load_texture", "draw_mesh", "render_scene3d")
FIELDS = ("kind", "x", "y", "button", "key")
RED, GREEN, BLUE, WHITE, YELLOW = 0xFF0000, 0x00FF00, 0x0000FF, 0xFFFFFF, 0xFFFF00
PROBE = """#include <SDL3/SDL.h>
#if !SDL_VERSION_ATLEAST(3, 4, 0)
#error old
#endif
int main(void) { return SDL_GetVersion() ? 0 : 1; }
"""


def sdl_works():
    if not CC:
        return False
    with tempfile.TemporaryDirectory() as directory:
        source, probe = Path(directory, "probe.c"), Path(directory, "probe.exe")
        source.write_text(PROBE)
        if subprocess.run([CC, str(source), "-o", str(probe), "-lSDL3"], capture_output=True).returncode:
            return False
        try:
            return subprocess.run([str(probe)], capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False


def number(value):
    return {"int": value}


def png_pixels(path):
    """Decode an 8-bit RGB or RGBA PNG into rows of 0xRRGGBB."""
    data, position, chunks = path.read_bytes(), 8, {}
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        chunks[kind] = chunks.get(kind, b"") + data[position + 8:position + 8 + length]
        position += 12 + length
    width, height, depth, color = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert depth == 8 and color in (2, 6), (depth, color)
    size = 3 if color == 2 else 4
    raw, stride, previous, rows = zlib.decompress(chunks[b"IDAT"]), width * size, bytes(width * size), []
    for row in range(height):
        start = row * (stride + 1)
        method, current = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for index in range(stride):
            left = current[index - size] if index >= size else 0
            up, corner = previous[index], previous[index - size] if index >= size else 0
            guess = left + up - corner
            paeth = min((left, up, corner), key=lambda value: abs(guess - value))
            current[index] = (current[index] + (0, left, up, (left + up) // 2, paeth)[method]) & 255
        previous = current
        rows.append([int.from_bytes(current[at:at + 3], "big") for at in range(0, stride, size)])
    return rows


def client():
    window, image = {"var": "window"}, {"var": "image"}
    setup, statements = [], []

    def local(name, value, type_=1):
        statements.append({"op": "local", "as": name, "type": type_, "initial": value, "intention": "Value."})
        return {"var": name}

    def do(value, type_=1):
        return local(f"r{len(statements)}", value, type_)

    def show(value):
        statements.append(line(f"shown{len(statements)}", value))
        statements.append(say(f"newline{len(statements)}", {"text": "\n"}))

    def field(value, name):
        alias = f"get{len(setup)}_{name}"
        setup.append({"op": "aggregate_get", "as": alias, "value": value, "index": f"event.{name}"})
        return alias

    local("window", call("open", {"text": "Test é"}, number(200), number(100)))
    do(call("clear", window, number(0)))
    do(call("fill_rect", window, number(10), number(10), number(20), number(20), number(RED)))
    do(call("fill_rect", window, number(0), number(0), number(-5), number(5), number(WHITE)))
    do(call("draw_rect", window, number(40), number(10), number(10), number(10), number(GREEN)))
    do(call("line", window, number(0), number(50), number(199), number(50), number(BLUE)))
    do(call("fill_circle", window, number(100), number(80), number(10), number(WHITE)))
    do(call("draw_text", window, number(120), number(10), {"text": "HÉ"}, number(YELLOW), number(16)))
    for x, y in ((0, 0), (10, 10), (29, 29), (30, 30), (40, 10), (45, 15), (100, 50),
                 (100, 70), (100, 90), (110, 80), (100, 69), (108, 72), (200, 0)):
        show(call("pixel", window, number(x), number(y)))
    show(call("width", window))
    show(call("height", window))
    do(call("save_png", window, {"text": "shot.png"}))
    local("image", call("load_png", window, {"text": "shot.png"}))
    show(call("image_width", image))
    show(call("image_height", image))
    do(call("clear", window, number(0)))
    do(call("draw_image", window, image, number(0), number(0), number(100), number(50)))
    show(call("pixel", window, number(7), number(7)))
    do(call("present", window))
    do(call("free_image", image))

    for value in (call("text_width", {"text": ""}, number(16)), call("text_width", {"text": "i"}, number(16)),
                  call("text_width", {"text": "W"}, number(16)), call("line_height", number(16))):
        show(value)
    do(call("clear", window, number(0)))
    do(call("clip", window, number(0), number(0), number(50), number(50)))
    do(call("fill_round_rect", window, number(20), number(20), number(80), number(40), number(10),
            number(WHITE)))
    for x, y in ((20, 20), (30, 30), (20, 35), (49, 49), (60, 30)):
        show(call("pixel", window, number(x), number(y)))
    do(call("clip", window, number(0), number(0), number(-1), number(0)))
    do(call("fill_rect", window, number(60), number(30), number(1), number(1), number(RED)))
    show(call("pixel", window, number(60), number(30)))
    # Parts of a text: width, wrapping after a space or a line break, and the position under a column.
    paragraph, size = {"text": "aa bb\ncc"}, number(16)
    narrow = call("text_width", {"text": "aa b"}, size)
    for value in (call("span_width", paragraph, number(3), number(5), size),
                  call("text_width", {"text": "bb"}, size),
                  call("wrap_line", paragraph, number(0), narrow, size),
                  call("wrap_line", paragraph, number(3), number(1000), size),
                  call("wrap_line", paragraph, number(6), number(1000), size),
                  call("span_index", paragraph, number(0), number(8), size, number(0)),
                  call("span_index", paragraph, number(0), number(8), size, number(1000))):
        show(value)
    # Events of creating the window come first.
    drained = local("drained", call("next_event", window, number(0)), "event")
    statements.append({"op": "while", "as": "drain", "condition": {"not_equal": [field(drained, "kind"), number(0)]},
                       "body": [{"op": "assign", "as": "drain_next", "variable": "drained",
                                 "value": call("next_event", window, number(0))}]})
    posted = ((2, 0, 0, 0, "Return"), (2, 0, 0, 3, "A"), (3, 0, 0, 0, "A"), (4, 0, 0, 0, "é€"), (5, 7, 8, 0, ""),
              (6, 5, 6, 1, ""), (7, 5, 6, 3, ""), (8, 9, 4, -2, ""), (1, 0, 0, 0, ""))
    for index, values in enumerate(posted):
        parts = [{"text": value} if isinstance(value, str) else number(value) for value in values]
        setup.append({"op": "aggregate_value", "as": f"made{index}", "type": "event", "values": parts})
        do(call("post_event", window, f"made{index}"))
    for index in range(len(posted) + 1):
        got = local(f"got{index}", call("next_event", window, number(0)), "event")
        for name in FIELDS[:4]:
            show(field(got, name))
        statements.append(say(f"key{index}", field(got, "key")))
        statements.append(say(f"end{index}", {"text": "\n"}))
    do(call("close", window))
    statements.append({"op": "assign", "as": "reopen", "variable": "window",
                       "value": call("open", {"text": "Again"}, number(20), number(20))})
    show(call("width", window))
    do(call("clear", window, number(WHITE)))
    do(call("shade", window, number(0), number(0), number(10), number(10), number(0), number(128)))
    show(call("pixel", window, number(5), number(5)))
    do(call("set_clipboard", {"text": "copié €"}))
    statements.append(say("pasted", call("get_clipboard")))
    statements.append(say("pasted_end", {"text": "\n"}))
    do(call("close", window))
    batch = program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)], setup)
    for op in batch["operations"]:
        # Name the library's record type as `event`.
        if op.get("as") == "next_event":
            op["result_type_as"] = "event"
        elif op.get("as") == "post_event":
            op["parameter_types_as"] = [None, "event"]
    return batch, posted


def paths():
    """Fill and stroke paths, and print pixels inside and outside each shape."""
    window, shape = {"var": "window"}, {"var": "shape"}
    statements = []

    def local(alias, value):
        statements.append({"op": "local", "as": alias, "type": 1, "initial": value, "intention": alias})
        return {"var": alias}

    def do(value):
        local(f"step{len(statements)}", value)

    def path(name, *values):
        do(call(name, shape, *map(number, values)))

    def fill(color, alpha=255):
        do(call("fill_path", window, shape, number(color), number(alpha)))
        do(call("free_path", shape))
        statements.append({"op": "assign", "as": f"next{len(statements)}", "variable": "shape",
                           "value": call("path")})

    def show(x, y):
        statements.append(line(f"shown{len(statements)}", call("pixel", window, number(x), number(y))))
        statements.append(say(f"newline{len(statements)}", {"text": "\n"}))

    local("window", call("open", {"text": "Paths"}, number(200), number(100)))
    do(call("clear", window, number(0)))
    local("shape", call("path"))
    path("move_to", 10, 10)
    for x, y in ((30, 10), (30, 30), (10, 30)):
        path("line_to", x, y)
    fill(WHITE)
    path("ellipse", 60, 30, 10, 10)
    fill(RED)
    path("move_to", 100, 10)
    path("quad_to", 140, 10, 140, 50)
    path("line_to", 100, 50)
    path("close_path")
    fill(GREEN)
    path("move_to", 170, 40)
    path("arc", 170, 40, 20, 0, 90)
    path("close_path")
    fill(BLUE)
    path("add_round_rect", 110, 60, 60, 30, 10)
    fill(YELLOW)
    path("move_to", 10, 40)
    path("cubic_to", 10, 55, 50, 55, 50, 40)
    fill(WHITE, 128)
    path("move_to", 10, 60)
    path("line_to", 90, 60)
    do(call("stroke_path", window, shape, number(10), number(GREEN), number(255)))
    do(call("free_path", shape))
    statements.append({"op": "assign", "as": "again", "variable": "shape", "value": call("path")})
    path("add_round_rect", 0, 70, 100, 20, 0)
    do(call("fill_gradient", window, shape, number(0), number(70), number(BLUE), number(100), number(70),
            number(RED)))
    do(call("free_path", shape))
    for x, y in ((20, 20), (9, 20), (60, 30), (51, 21), (105, 45), (138, 12), (178, 48), (162, 48),
                 (140, 75), (110, 60), (30, 45), (50, 56), (50, 66), (1, 80), (98, 80)):
        show(x, y)
    do(call("save_png", window, {"text": "paths.png"}))
    # Transforms: moved, scaled, turned and text paths, then the picture turned upside down.
    do(call("clear", window, number(0)))
    statements.append({"op": "assign", "as": "third", "variable": "shape", "value": call("path")})
    path("add_round_rect", 0, 0, 10, 10, 0)
    path("move_path", 20, 20)
    fill(WHITE)
    path("add_round_rect", 50, 10, 10, 10, 0)
    path("scale_path", 200, 100, 50, 10)
    fill(WHITE)
    path("add_round_rect", 100, 50, 40, 10, 0)
    path("rotate_path", 90, 100, 50)
    fill(WHITE)
    do(call("text_path", shape, number(0), number(40), {"text": "H"}, number(40)))
    fill(RED)
    for x, y in ((25, 25), (5, 5), (65, 15), (95, 80), (120, 55)):
        show(x, y)
    do(call("save_png", window, {"text": "turned.png"}))
    local("turned", call("load_png", window, {"text": "turned.png"}))
    do(call("clear", window, number(0)))
    do(call("draw_image_rotated", window, {"var": "turned"}, number(0), number(0), number(200), number(100),
            number(180)))
    show(174, 74)
    do(call("close", window))
    return program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)])


def three():
    """A red square over a textured one, drawn by the GPU into a blue picture."""
    window, scene, mesh = {"var": "window"}, {"var": "scene"}, {"var": "mesh"}
    statements = []

    def local(name, value, type_=1):
        statements.append({"op": "local", "as": name, "type": type_, "initial": value, "intention": "Value."})
        return {"var": name}

    def do(value):
        local(f"r{len(statements)}", value)

    def floats(*values):
        return [{"float": str(float(value))} for value in values]

    def show(x, y):
        statements.append(line(f"shown{len(statements)}", call("pixel", window, number(x), number(y))))
        statements.append(say(f"newline{len(statements)}", {"text": "\n"}))

    local("window", call("open", {"text": "Three"}, number(200), number(100)))
    do(call("clear", window, number(WHITE)))
    do(call("clear", window, number(BLUE)))
    do(call("save_png", window, {"text": "blue.png"}))
    local("scene", call("open_scene3d", window, number(100), number(100)))
    local("mesh", call("new_mesh"))
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
        do(call("add_vertex", mesh, *floats(x, y, 0, 0, 0, 1, (x + 1) / 2, (1 - y) / 2)))
    local("blue", call("load_texture", scene, {"text": "blue.png"}))
    do(call("clear", window, number(0)))
    do(call("clear_scene3d", scene, number(GREEN)))
    do(call("camera", scene, *floats(0, 0, 5, 0, 0, 0, 45)))
    # The small red square is nearer, so it hides the middle of the textured one.
    do(call("draw_mesh", scene, mesh, *floats(0, 0, 1, 0, 0, 0, 0.25), number(RED), number(0), number(0)))
    do(call("draw_mesh", scene, mesh, *floats(0, 0, 0, 0, 0, 0, 1), number(WHITE), {"var": "blue"}, number(0)))
    do(call("render_scene3d", window, scene, number(0), number(0)))
    for x, y in ((50, 50), (28, 50), (2, 2), (150, 50)):
        show(x, y)
    # Lit from the side, a square facing the camera keeps only the ambient share.
    do(call("clear_scene3d", scene, number(-1)))
    do(call("set_light", scene, *floats(1, 0, 0, 0.5)))
    do(call("draw_mesh", scene, mesh, *floats(0, 0, 0, 0, 0, 0, 1), number(WHITE), number(0), number(1)))
    do(call("render_scene3d", window, scene, number(100), number(0)))
    for x, y in ((150, 50), (198, 2)):
        show(x, y)
    do(call("free_mesh", mesh))
    do(call("close_scene3d", scene))
    do(call("close", window))
    return program(statements, [(name, MANIFEST, key) for key, name in enumerate(EXPORTS, 1)])


def shapes():
    """The meshes of the three library, each drawn into its own part of the window."""
    draws = [("i7223_5(\"quad.obj\")", "0.0, 0.0, 5.0"), ("i7223_1(1.5, 1.5, 1.5)", "0.0, 0.0, 5.0"),
             ("i7223_3(1.0, 16)", "0.0, 0.0, 5.0"), ("i7223_4(0.8, 1.5, 16)", "0.0, 0.0, 5.0"),
             ("i7223_2(2.0, 2.0)", "0.0, 4.0, 3.0")]
    lines = ["program", "std print = 84:3 (\"Text.\") -> \"0.\"",
             "std int_to_text = 84:6 (\"Number.\") -> \"Text.\"",
             f"use \"{MANIFEST}\"",
             "    import i7212_1 = 1 (_, _, _) -> _", "    import i7212_2 = 2 (_) -> _",
             "    import i7212_14 = 14 (_, _, _) -> _", "    import i7212_52 = 52 (_, _, _) -> _",
             "    import i7212_53 = 53 (_) -> _", "    import i7212_55 = 55 (_) -> _",
             "    import i7212_57 = 57 (_, _) -> _", "    import i7212_58 = 58 (_, _, _, _, _, _, _, _) -> _",
             "    import i7212_59 = 59 (_, _, _, _, _) -> _",
             "    import i7212_61 = 61 (_, _, _, _, _, _, _, _, _, _, _, _) -> _",
             "    import i7212_62 = 62 (_, _, _, _) -> _",
             "use \"out/compiled-data/three.library.json\"",
             "    import i7223_1 = 1 (_, _, _) -> _", "    import i7223_2 = 2 (_, _) -> _",
             "    import i7223_3 = 3 (_, _) -> _", "    import i7223_4 = 4 (_, _, _) -> _",
             "    import i7223_5 = 5 (_) -> _",
             "", "fn f1", "    out int64",
             "    let window: int64 = i7212_1(\"Shapes\", 200, 40)"]
    for index, (mesh, eye) in enumerate(draws):
        x = 40 * index
        lines += [f"    let scene{index}: int64 = i7212_52(window, 40, 40)",
                  f"    let mesh{index}: int64 = {mesh}",
                  f"    i7212_57(scene{index}, {BLUE})",
                  f"    i7212_58(scene{index}, {eye}, 0.0, 0.0, 0.0, 45.0)",
                  # Light from the front: a face looking at the camera is fully lit.
                  f"    i7212_59(scene{index}, 0.0, 0.0, -1.0, 0.2)",
                  f"    i7212_61(scene{index}, mesh{index}, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, {WHITE}, 0, 1)",
                  f"    i7212_62(window, scene{index}, {x}, 0)",
                  f"    print(int_to_text(i7212_14(window, {x + 20}, 20)))", "    print(\"\\n\")",
                  f"    print(int_to_text(i7212_14(window, {x + 1}, 1)))", "    print(\"\\n\")",
                  f"    i7212_55(mesh{index})", f"    i7212_53(scene{index})"]
    lines += ["    i7212_2(window)", "    return 0", "", "entry f1", ""]
    return "\n".join(lines)


def twice():
    statements = [{"op": "local", "as": f"w{index}", "type": 1, "intention": "Window.",
                   "initial": call("open", {"text": "w"}, number(10), number(10))} for index in range(2)]
    return program(statements, [("open", MANIFEST, 1)])


@unittest.skipUnless(os.environ.get("GUBID_REQUIRE_SDL") or (CC and AR and sdl_works()),
                     "C toolchain and SDL 3.4 required")
class GraphicsLibraryTests(unittest.TestCase):
    def test_drawing_images_and_events(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))

            def run(name, batch):
                workspace.gubid("store-init", name)
                workspace.apply(name, batch)
                workspace.gubid("build", name, "--name", name, "--output", "out", "--library", MANIFEST)
                executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                                  if p.stem.endswith(name) and p.suffix in ("", ".exe"))
                return subprocess.run([executable], cwd=directory, capture_output=True, timeout=60)

            batch, posted = client()
            done = run("shown", batch)
            self.assertEqual(done.returncode, 0, done.stderr)
            out = done.stdout.decode().splitlines()
            drawn = [0, RED, RED, 0, GREEN, 0, BLUE, WHITE, WHITE, WHITE, 0, 0, -1]
            self.assertEqual(out[:13], [str(value) for value in drawn])
            self.assertEqual(out[13:18], ["200", "100", "200", "100", str(RED)])
            empty, narrow, wide, height = map(int, out[18:22])
            self.assertEqual((empty, height), (0, 20))
            self.assertLess(narrow, wide)
            # A round corner is empty; the clip keeps the right part of the rectangle dark.
            self.assertEqual(out[22:28], [str(value) for value in (0, WHITE, WHITE, WHITE, 0, RED)])
            self.assertEqual(out[28], out[29])
            self.assertEqual(out[30:35], ["3", "6", "8", "0", "5"])
            events = out[35:-3]
            expected = []
            for kind, x, y, button, key in (*posted, (0, 0, 0, 0, "")):
                expected += [str(kind), str(x), str(y), str(button), key]
            self.assertEqual(events, expected)
            self.assertEqual((out[-3], out[-1]), ("20", "copié €"))
            # Half-transparent black over white gives middle gray.
            self.assertIn(int(out[-2]), (0x7F7F7F, 0x808080))
            rows = png_pixels(Path(directory, "shot.png"))
            self.assertEqual((len(rows[0]), len(rows), rows[15][15], rows[50][3]), (200, 100, RED, BLUE))
            letters = {value for row in rows[10:30] for value in row[120:150]}
            # Smooth yellow on black: full color inside the strokes, shades at their edges.
            self.assertIn(YELLOW, letters)
            self.assertGreater(len(letters), 2)
            self.assertTrue(all(value & 255 == 0 and value >> 16 == value >> 8 & 255 for value in letters))
            accent = [value for row in rows[8:14] for value in row[128:150]]
            self.assertTrue(any(accent), "the accent of É is drawn above the letters")

            done = run("paths", paths())
            self.assertEqual(done.returncode, 0, done.stderr)
            seen = [int(value) for value in done.stdout.split()]
            self.assertEqual(seen[:10], [WHITE, 0, RED, 0, GREEN, 0, BLUE, 0, YELLOW, 0])
            # Half-opaque white is gray; the stroke is 10 wide around its line.
            self.assertIn(seen[10], (0x7F7F7F, 0x808080, 0x818181))
            self.assertEqual(seen[11:13], [GREEN, 0])
            self.assertEqual(seen[15:21], [WHITE, 0, WHITE, WHITE, 0, WHITE])
            letter = png_pixels(Path(directory, "turned.png"))
            self.assertIn(RED, {value for row in letter[40:80] for value in row[0:40]})
            left, right = seen[13:15]
            self.assertGreater(left & 255, left >> 16)
            self.assertGreater(right >> 16, right & 255)
            # The edge of the circle is smooth.
            shades = {value for row in png_pixels(Path(directory, "paths.png"))[18:43]
                      for value in row[48:73]}
            self.assertGreater(len(shades), 4)

            done = run("twice", twice())
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"exception 12", done.stderr)

            # The GPU needs a video driver with Vulkan here: offscreen instead of dummy.
            with mock.patch.dict(os.environ, {"SDL_VIDEO_DRIVER": "offscreen"}):
                if not sys.platform.startswith("linux"):
                    del os.environ["SDL_VIDEO_DRIVER"]
                done = run("three", three())
            if done.returncode and b"exception 12" in done.stderr and not os.environ.get("GUBID_REQUIRE_GPU"):
                self.skipTest("no GPU device")
            self.assertEqual(done.returncode, 0, done.stderr)
            seen = [int(value) for value in done.stdout.split()]
            self.assertEqual(seen[:4], [RED, BLUE, GREEN, 0])
            self.assertIn(seen[4], (0x7F7F7F, 0x808080))
            self.assertEqual(seen[5], 0)

    def test_three_library_meshes(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")]))}
        if sys.platform.startswith("linux"):
            environment["SDL_VIDEO_DRIVER"] = "offscreen"
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            graphics = workspace.library("graphics", committed("graphics"))
            manifests = [graphics]
            for name in ("text", "three"):
                workspace.gubid("store-init", name)
                workspace.apply(name, committed(name))
                workspace.gubid("library-build", name, "--name", name, "--output", "out",
                                *[part for manifest in manifests for part in ("--library", manifest)])
                manifests.append(os.path.join("out", "compiled-data", name + ".library.json"))
            # A square of one four-cornered face written with counting from the end, without normals.
            Path(directory, "quad.obj").write_bytes(
                b"# square\r\nv -1 -1 0\r\nv 1 -1 0\r\nv 1 1 0\r\nv -1 1 0\r\n"
                b"vt 0 0\r\nvt 1 0\r\nvt 1 1\r\nvt 0 1\r\nf -4/1 -3/2  -2/3 -1/4\r\n")
            workspace.gubid("store-init", "shapes")
            workspace.apply("shapes", shapes())
            try:
                out = workspace.run_program("shapes", manifests)
            except ProgramFailed as error:
                if "exception 12" in error.stderr and not os.environ.get("GUBID_REQUIRE_GPU"):
                    self.skipTest("no GPU device")
                raise
            seen = [int(value) for value in out.split()]
            # Every shape covers the middle of its picture and leaves the corner.
            self.assertEqual(seen[1::2], [BLUE] * 5)
            self.assertEqual(seen[0], WHITE)
            self.assertNotIn(BLUE, seen[0::2])

            # The viewer application loads a model and saves a picture of it.
            workspace.gubid("store-init", "viewer3d")
            workspace.apply("viewer3d", committed("viewer3d"))
            workspace.gubid("build", "viewer3d", "--name", "viewer3d", "--output", "out",
                            *[part for manifest in manifests for part in ("--library", manifest)])
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem.endswith("viewer3d") and p.suffix in ("", ".exe"))
            # Far from the origin and much too large unless the viewer fits it to its view.
            Path(directory, "far.obj").write_bytes(
                b"v 500 500 0\nv 700 500 0\nv 700 700 0\nv 500 700 0\nf 1 2 3 4\n")
            subprocess.run([executable, "--shot", "viewer.png", "far.obj"], cwd=directory,
                           check=True, capture_output=True, timeout=60)
            rows = png_pixels(Path(directory, "viewer.png"))
            # The white-gray model stands above the floor, in front of the dark background.
            self.assertNotEqual(rows[300][400], rows[20][700])
            self.assertEqual(rows[100][150], rows[20][700])


if __name__ == "__main__":
    unittest.main()
