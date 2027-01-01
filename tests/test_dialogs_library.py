"""The dialogs library shipped in libraries/dialogs.json, driven by posted keys without a display."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call
from tests.test_files_library import build_library, environment, manifest, new_program, run_client
from tests.test_graphics_library import AR, CC, number, sdl_works
from tests.test_widgets_library import GRAPHICS, add_send, arg, var


DIALOGS = ("message_box", "message_choice", "input_dialog", "show_input", "input_text",
           "color_dialog", "show_color", "chosen_color")
ICONS = ("new", "open", "save", "close", "add", "remove", "edit", "delete", "copy", "search", "check",
         "refresh", "play", "pause", "stop", "home", "left", "right", "up", "down", "info", "warning",
         "settings")


@unittest.skipUnless(CC and AR and sdl_works(), "SDL3 required")
class DialogsLibraryTests(unittest.TestCase):
    def test_message_input_and_color(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment()):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            build_library(workspace, "graphics")
            build_library(workspace, "widgets", "graphics")
            build_library(workspace, "text")
            build_library(workspace, "dialogs", "graphics", "widgets", "text")

            program = new_program()
            for external, name, typed in ((1, "new_ui", {"result_type_as": "ui"}), (2, "close_ui", {}),
                                          (4, "row", {}), (7, "button", {"parameter_types_as": [None, None, None, "action"]}),
                                          (11, "get_text", {}), (19, "draw", {}),
                                          (20, "handle", {"parameter_types_as": [None, "event"]}),
                                          (23, "bounds", {}), (25, "win", {}), (27, "set_focus", {}),
                                          (28, "save_picture", {}), (34, "open_dialog", {}), (76, "set_icon", {}),
                                          (77, "tool", {"parameter_types_as": [None, None, None, None, "action"]})):
                program.add(op="library_function", **{"as": name}, manifest=manifest("widgets"),
                            external_id=external, **typed)
            for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                          (4, "post_event", {"parameter_types_as": [None, "event"]}),
                                          (14, "pixel", {}), (15, "save_png", {})):
                program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external,
                            **typed)
            for external, name in enumerate(DIALOGS, 1):
                typed = {"message_box": {"parameter_types_as": [None, None, None, "words", "action"]},
                         "input_dialog": {"parameter_types_as": [None, None, None, "action"]},
                         "color_dialog": {"parameter_types_as": [None, None, "action"]}}.get(name, {})
                program.add(op="library_function", **{"as": name}, manifest=manifest("dialogs"),
                            external_id=external, **typed)
            add_send(program)

            def said(name, value):
                program.add(op="function", **{"as": name}, result_type=1, intention="Report.",
                            result_intention="0.",
                            arguments=[{"as": f"{name}_d", "type": 1, "intention": "Dialog."}],
                            body=[{"op": "call_inferred", "as": f"{name}_said", "function": "output",
                                   "arguments": [{"value": value(arg(f"{name}_d"))}]},
                                  {"op": "call_inferred", "as": f"{name}_end", "function": "output",
                                   "arguments": [{"value": {"text": "\n"}}]},
                                  {"op": "return", "value": number(0)}])
                program.add(op="function_value", **{"as": f"{name}_value"}, function=name, type="action")
                return f"{name}_value"

            # A callback cannot see main's interface, so each reports through its own argument.
            answered = said("answered", lambda d: {"text": "answered"})
            typed = said("typed", lambda d: {"text": "typed"})
            colored = said("colored", lambda d: {"text": "colored"})

            # Tool bar buttons with every built-in icon and one drawn here, then a button with text.
            pressed = said("pressed", lambda d: {"text": "tool"})
            sheet = program.local("sheet", call("new_ui", {"text": "Icons"}, number(520), number(190)), "ui")
            tools = []
            names = ICONS + ("M2 2 L14 2 Q14 14 2 14 Z",)
            for index, icon in enumerate(names):
                if index % 10 == 0:
                    bar = program.local(f"bar{index}", call("row", sheet, number(0)))
                tools.append(program.local(f"tool{index}", call("tool", sheet, bar, {"text": icon},
                                                                {"text": icon[:8]}, pressed)))
            saver = program.local("saver", call("button", sheet, number(0), {"text": "Save"}, pressed))
            program.do(call("set_icon", sheet, saver, {"text": "save"}))
            program.show(call("bounds", sheet, tools[0], number(2)))
            program.show(call("bounds", sheet, tools[0], number(3)))
            # The middle of the "remove" tool is on its line, so the icon was drawn.
            program.do(call("draw", sheet))
            middle = [{"add": [call("bounds", sheet, tools[5], number(axis)), number(16)]} for axis in (0, 1)]
            program.show(call("pixel", call("win", sheet), *middle))
            program.do(call("save_picture", sheet, {"text": "icons.png"}))
            program.do(call("set_focus", sheet, tools[-1]))
            program.do(call("send", sheet, number(2), number(0), number(0), number(0), {"text": "Return"}))
            program.do(call("close_ui", sheet))

            ui = program.local("screen", call("new_ui", {"text": "Ask"}, number(360), number(360)), "ui")
            program.main(op="list", **{"as": "words_new"}, do="new", type="words", args=[])
            words = program.local("w_words", "words_new", "words")
            for index, word in enumerate(("Yes", "No")):
                program.main(op="list", **{"as": f"push{index}"}, do="push", type="words",
                             args=[words, {"text": word}])
            ask = program.local("ask", call("message_box", ui, {"text": "Sure?"}, {"text": "Delete it?"},
                                            words, answered))
            name = program.local("name", call("input_dialog", ui, {"text": "Name"}, {"text": "Your name"}, typed))
            paint = program.local("paint", call("color_dialog", ui, {"text": "Color"}, colored))

            def press(key, kind=2):
                program.do(call("send", ui, number(kind), number(0), number(0), number(0), {"text": key}))

            def part(dialog, offset):
                return {"add": [dialog, number(offset)]}

            def shot(file):
                program.do(call("draw", ui))
                program.do(call("save_png", call("win", ui), {"text": file}))

            program.do(call("open_dialog", ui, ask))
            shot("message.png")
            program.do(call("set_focus", ui, part(ask, 5)))
            press("Return")
            program.say(call("message_choice", ui, ask))

            program.do(call("show_input", ui, name, {"text": "Bo"}))
            press("b", 4)
            shot("input.png")
            press("Return")
            program.say(call("input_text", ui, name))
            # Cancel closes without calling back.
            program.do(call("show_input", ui, name, {"text": "x"}))
            program.do(call("set_focus", ui, part(name, 5)))
            press("Return")

            program.do(call("show_color", ui, paint, number(0x336699)))
            program.show(call("chosen_color", ui, paint))
            program.say(call("get_text", ui, part(paint, 9)))
            program.do(call("set_focus", ui, part(paint, 4)))
            press("Right")
            program.say(call("get_text", ui, part(paint, 9)))
            shot("color.png")
            program.do(call("set_focus", ui, part(paint, 11)))
            press("Return")

            lines = run_client(workspace, directory, program, ["graphics", "widgets", "text", "dialogs"])
            if os.environ.get("GUBID_SHOTS"):
                for file in ("icons.png", "message.png", "input.png", "color.png"):
                    Path(os.environ["GUBID_SHOTS"], "dialog-" + file).write_bytes(
                        Path(directory, file).read_bytes())
            # Tool buttons are square.
            self.assertEqual(lines[0], lines[1])
            self.assertLess(int(lines[2]) >> 16, 0x80)
            self.assertEqual(lines[3:], ["tool", "answered", "No", "typed", "Bob", str(0x336699), "#336699",
                                         "#346699", "colored"])


if __name__ == "__main__":
    unittest.main()
