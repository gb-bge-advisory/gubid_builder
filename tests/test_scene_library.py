"""The scene library shipped in libraries/scene.json, driven by posted events without a display."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call
from tests.test_graphics_library import AR, CC, ROOT, png_pixels, sdl_works
from tests.test_widgets_library import GRAPHICS, MANIFEST, Program, add, add_send, arg, concat, number


SCENE = "out/compiled-data/scene.library.json"
SCENE_EXPORTS = ("new_scene", "add_rect", "add_circle", "add_line", "add_text", "move_item", "item_get",
                 "set_item_color", "remove_item", "item_at", "set_item_draggable", "animate", "moving",
                 "scene_canvas", "set_item_text", "scene_step", "scene_info")


def client():
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6), ("as_bytes", 3, 10),
                                    ("as_text", 3, 11), ("concat", 3, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for name, external, typed in (("new_ui", 1, {"result_type_as": "ui"}), ("close_ui", 2, {}),
                                  ("draw", 19, {}), ("handle", 20, {"parameter_types_as": [None, "event"]}),
                                  ("bounds", 23, {}), ("win", 25, {}), ("save_picture", 28, {}), ("pump", 68, {})):
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST, external_id=external, **typed)
    for external, name in enumerate(SCENE_EXPORTS, 1):
        typed = {"new_scene": {"result_type_as": "scene", "parameter_types_as": ["ui", None, "action"]}}
        program.add(op="library_function", **{"as": name}, manifest=SCENE, external_id=external,
                    **typed.get(name, {}))
    for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                  (4, "post_event", {"parameter_types_as": [None, "event"]})):
        program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external, **typed)

    ui = program.local("screen", call("new_ui", {"text": "Scene"}, number(320), number(240)), "ui")
    add_send(program)
    program.add(op="function", **{"as": "on_item"}, result_type=1, intention="React.", result_intention="0.",
                arguments=[{"as": "item_id", "type": 1, "intention": "Item."}],
                body=[{"op": "call_inferred", "as": "told", "function": "output",
                       "arguments": [{"value": concat(call("format", arg("item_id")), {"text": "\n"})}]},
                      {"op": "return", "value": number(0)}])
    program.add(op="function_value", **{"as": "on_value"}, function="on_item", type="action")
    scene = program.local("w_scene", call("new_scene", ui, number(0), "on_value"), "scene")
    canvas = program.local("w_canvas", call("scene_canvas", scene))

    red = program.local("w_red", call("add_rect", scene, number(10), number(10), number(40), number(30),
                                      number(0xFF0000)))
    dot = program.local("w_dot", call("add_circle", scene, number(100), number(50), number(12), number(0x00FF00)))
    line = program.local("w_line", call("add_line", scene, number(150), number(10), number(210), number(70),
                                        number(0x0000FF)))
    label = program.local("w_label", call("add_text", scene, number(10), number(100), {"text": "Hello"},
                                          number(0x000000)))
    program.do(call("set_item_draggable", scene, red, number(1)))
    program.do(call("draw", ui))
    program.do(call("save_picture", ui, {"text": "scene.png"}))

    def at(x, y):
        program.show(call("item_at", scene, number(x), number(y)))

    program.say({"text": "hit"})
    for x, y in ((20, 20), (100, 60), (100, 70), (181, 41), (181, 60), (14, 104), (300, 200)):
        at(x, y)

    def sx(value):
        return add(call("bounds", ui, canvas, number(0)), number(value))

    def sy(value):
        return add(call("bounds", ui, canvas, number(1)), number(value))

    def send(kind, x, y):
        program.do(call("send", ui, number(kind), sx(x), sy(y), number(1), {"text": ""}))

    program.say({"text": "click"})
    send(6, 100, 50)
    send(7, 100, 50)
    program.show(call("scene_info", scene, number(0)))

    program.say({"text": "drag"})
    send(6, 20, 20)
    send(5, 40, 60)
    send(5, 70, 90)
    send(7, 70, 90)
    for which in (0, 1):
        program.show(call("item_get", scene, red, number(which)))
    for which in (0, 1, 2):
        program.show(call("scene_info", scene, number(which)))
    # A dot that may not be dragged stays, and a release elsewhere is not a click.
    send(6, 100, 50)
    send(5, 130, 90)
    send(7, 130, 90)
    program.show(call("item_get", scene, dot, number(0)))

    program.say({"text": "animate"})
    program.do(call("animate", scene, dot, number(200), number(150), number(60)))
    program.show(call("moving", scene, dot))
    program.main(op="while", **{"as": "gliding"}, condition=call("moving", scene, dot), body=[
        {"op": "local", "as": "waited", "type": 1, "intention": "Timer.", "initial": call("pump", ui, number(-1))}])
    for which in (0, 1):
        program.show(call("item_get", scene, dot, number(which)))
    # With nothing gliding the timer stops: a short wait brings no event and changes nothing.
    program.show(call("pump", ui, number(20)))

    program.say({"text": "edit"})
    program.do(call("move_item", scene, label, number(20), number(130)))
    program.do(call("set_item_text", scene, label, {"text": "Bye"}))
    program.do(call("set_item_color", scene, line, number(0x808080)))
    program.show(call("item_get", scene, line, number(4)))
    program.do(call("remove_item", scene, red))
    at(70, 90)
    program.do(call("draw", ui))
    program.do(call("save_picture", ui, {"text": "edited.png"}))
    program.do(call("close_ui", ui))
    return program.finish()


@unittest.skipUnless(os.environ.get("GUBID_REQUIRE_SDL") or (CC and AR and sdl_works()),
                     "C toolchain and SDL 3.4 required")
class SceneLibraryTests(unittest.TestCase):
    def test_items_clicks_drags_and_animation(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                              os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", json.loads(
                (ROOT / "libraries" / "graphics.json").read_text(encoding="utf-8")))
            for name, needed in (("widgets", [GRAPHICS]), ("scene", [MANIFEST, GRAPHICS])):
                source = (ROOT / "libraries" / f"{name}.json").read_text(encoding="utf-8")
                workspace.gubid("store-init", name)
                workspace.apply(name, json.loads(source.replace("build/compiled-data", "out/compiled-data")))
                workspace.gubid("library-build", name, "--name", name, "--output", "out",
                                *[part for manifest in needed for part in ("--library", manifest)])
            workspace.gubid("store-init", "app")
            workspace.apply("app", client())
            lines = workspace.run_program("app", [MANIFEST, GRAPHICS, SCENE]).splitlines()
            part = {name: lines.index(name) for name in ("hit", "click", "drag", "animate", "edit")}
            self.assertEqual(lines[part["hit"] + 1:part["click"]], ["1", "2", "0", "3", "0", "4", "0"])
            self.assertEqual(lines[part["click"] + 1:part["drag"]], ["2", "1"])
            # The action gets the dragged rectangle, which followed the pointer.
            self.assertEqual(lines[part["drag"] + 1:part["animate"]], ["1", "60", "80", "2", "70", "90", "100"])
            self.assertEqual(lines[part["animate"] + 1:part["edit"]], ["1", "200", "150", "0"])
            self.assertEqual(lines[part["edit"] + 1:], [str(0x808080), "0"])
            self.assertNotEqual(png_pixels(Path(directory, "scene.png")), png_pixels(Path(directory, "edited.png")))
            if os.environ.get("GUBID_SHOTS"):
                for name in ("scene", "edited"):
                    Path(os.environ["GUBID_SHOTS"], f"{name}.png").write_bytes(
                        Path(directory, f"{name}.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
