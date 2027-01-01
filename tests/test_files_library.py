"""The files and picker libraries."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call
from tests.test_graphics_library import AR, CC, ROOT, number, sdl_works
from tests.test_widgets_library import Program, var


GRAPHICS = "out/compiled-data/graphics.library.json"
FILES = ("list", "kind", "size", "make_folder", "remove", "rename", "current_folder", "join", "parent")


def manifest(name):
    return f"out/compiled-data/{name}.library.json"


def build_library(workspace, name, *needed):
    source = (ROOT / "libraries" / f"{name}.json").read_text(encoding="utf-8")
    workspace.gubid("store-init", name)
    workspace.apply(name, json.loads(source.replace("build/compiled-data", "out/compiled-data")))
    workspace.gubid("library-build", name, "--name", name, "--output", "out",
                    *[part for other in needed for part in ("--library", manifest(other))])


def run_client(workspace, directory, program, libraries):
    workspace.gubid("store-init", "client")
    workspace.apply("client", program.finish())
    workspace.gubid("build", "client", "--name", "client", "--output", "out",
                    *[part for name in libraries for part in ("--library", manifest(name))])
    executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                      if p.stem.endswith("client") and p.suffix in ("", ".exe"))
    done = subprocess.run([executable], cwd=directory, capture_output=True, timeout=60)
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout.decode("utf-8").splitlines()


def new_program():
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6), ("as_bytes", 3, 10),
                                    ("as_text", 3, 11), ("concat", 3, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    return program


def environment():
    return {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"), os.environ.get("CPATH")])),
            "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}


class FilesLibraryTests(unittest.TestCase):
    @unittest.skipUnless(CC and AR, "C toolchain required")
    def test_folders_files_and_paths(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment()):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            build_library(workspace, "files")
            program = new_program()
            for external, name in enumerate(FILES, 1):
                program.add(op="library_function", **{"as": name}, manifest=manifest("files"),
                            external_id=external)

            def text(value):
                return {"text": value}

            program.do(call("make_folder", text("data é")))
            program.do(call("make_folder", call("join", text("data é"), text("sub"))))
            program.do(call("rename", text("one.txt"), text("data é/two ü.txt")))
            program.say(call("list", text("data é")))
            program.show(call("kind", text("data é")))
            program.show(call("kind", text("data é/two ü.txt")))
            program.show(call("kind", text("none")))
            program.show(call("size", text("data é/two ü.txt")))
            program.show(call("size", text("data é")))
            program.say(call("parent", text("data é/sub/")))
            program.say(call("parent", text("name")))
            program.say(call("parent", text("/")))
            program.say(call("join", text("a/"), text("b")))
            program.say(call("join", text("a"), text("/b")))
            program.show(call("size", call("join", call("current_folder"), text("data é/two ü.txt"))))
            program.do(call("remove", text("data é/two ü.txt")))
            program.do(call("remove", text("data é/sub")))
            program.say(call("list", text("data é")))
            program.do(call("remove", text("data é")))
            program.show(call("kind", text("data é")))
            program.say({"text": "end"})
            Path(directory, "one.txt").write_bytes(b"12345")
            lines = run_client(workspace, directory, program, ["files"])
            self.assertEqual(lines, ["sub/", "two ü.txt", "", "2", "1", "0", "5", "-1", "data é", ".", "/",
                                     "a/b", "/b", "5", "", "0", "end"])

    @unittest.skipUnless(os.environ.get("GUBID_REQUIRE_SDL") or (CC and AR and sdl_works()),
                         "C toolchain and SDL 3.4 required")
    def test_file_dialog(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment()):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            build_library(workspace, "graphics")
            build_library(workspace, "widgets", "graphics")
            build_library(workspace, "text")
            build_library(workspace, "files")
            build_library(workspace, "picker", "graphics", "widgets", "text", "files")
            Path(directory, "data", "zed").mkdir(parents=True)
            for name in ("data/b.txt", "data/é.txt", "data/zed/deep.txt"):
                Path(directory, name).write_text("x", encoding="utf-8")

            program = new_program()
            for external, name, typed in (
                    (1, "new_ui", {"result_type_as": "ui"}), (6, "label", {}),
                    (11, "get_text", {}), (12, "set_text", {}), (19, "draw", {}),
                    (20, "handle", {"parameter_types_as": [None, "event"]}),
                    (25, "win", {}), (27, "set_focus", {})):
                program.add(op="library_function", **{"as": name}, manifest=manifest("widgets"),
                            external_id=external, **typed)
            for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                          (4, "post_event", {"parameter_types_as": [None, "event"]}),
                                          (15, "save_png", {})):
                program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external,
                            **typed)
            program.add(op="library_function", **{"as": "file_dialog"}, manifest=manifest("picker"),
                        external_id=1, parameter_types_as=[None, None, None, "action"])
            program.add(op="library_function", **{"as": "show"}, manifest=manifest("picker"), external_id=2)
            program.add(op="library_function", **{"as": "chosen"}, manifest=manifest("picker"), external_id=3)

            # Handle one posted key and whatever it caused.
            program.add(op="function", **{"as": "press"}, result_type=1, intention="Press a key.",
                        result_intention="0.",
                        arguments=[{"as": "p_u", "type": "ui", "intention": "User interface."},
                                   {"as": "p_key", "type": 5, "intention": "Key."}],
                        body=[
                            {"op": "aggregate_value", "as": "p_made", "type": "event",
                             "values": [number(2), number(0), number(0), number(0), {"arg": "p_key"}]},
                            {"op": "local", "as": "p_z", "type": 1, "intention": "Posted.",
                             "initial": call("post_event", call("win", {"arg": "p_u"}), "p_made")},
                            {"op": "local", "as": "p_e", "type": "event", "intention": "Next.",
                             "initial": call("next_event", call("win", {"arg": "p_u"}), number(0))},
                            {"op": "aggregate_get", "as": "p_first", "value": var("p_e"), "index": "event.kind"},
                            {"op": "local", "as": "p_left", "type": 1, "intention": "Kind.", "initial": "p_first"},
                            {"op": "while", "condition": {"not_equal": [var("p_left"), number(0)]}, "body": [
                                {"op": "assign", "variable": "p_z",
                                 "value": call("handle", {"arg": "p_u"}, var("p_e"))},
                                {"op": "assign", "variable": "p_e",
                                 "value": call("next_event", call("win", {"arg": "p_u"}), number(0))},
                                {"op": "aggregate_get", "as": "p_next", "value": var("p_e"),
                                 "index": "event.kind"},
                                {"op": "assign", "variable": "p_left", "value": "p_next"}]},
                            {"op": "return", "value": number(0)}])

            ui = program.local("screen", call("new_ui", {"text": "Pick"}, number(420), number(420)), "ui")
            program.do(call("label", ui, number(0), {"text": "Behind"}))
            program.add(op="function", **{"as": "picked"}, result_type=1, intention="A file was chosen.",
                        result_intention="0.",
                        arguments=[{"as": "picked_d", "type": 1, "intention": "Dialog."}],
                        body=[{"op": "call_inferred", "as": "picked_said", "function": "output",
                               "arguments": [{"value": {"text": "picked\n"}}]},
                              {"op": "return", "value": number(0)}])
            program.add(op="function_value", **{"as": "picked_value"}, function="picked", type="action")
            dialog = program.local("dialog", call("file_dialog", ui, {"text": "Open a file"}, {"text": "Open"},
                                                  "picked_value"))

            def part(offset):
                return {"add": [dialog, number(offset)]}

            def name():
                program.say(call("get_text", ui, part(3)))

            def folder():
                program.say(call("get_text", ui, part(1)))

            def press(key):
                program.do(call("press", ui, {"text": key}))

            program.do(call("show", ui, dialog, {"text": "data"}))
            program.do(call("draw", ui))
            program.do(call("save_png", call("win", ui), {"text": "picker.png"}))
            folder()
            program.do(call("set_focus", ui, part(2)))
            press("Home")
            name()
            press("Down")
            name()
            # Return in the name field goes into the folder.
            program.do(call("set_focus", ui, part(3)))
            press("Return")
            folder()
            name()
            program.do(call("set_focus", ui, part(3)))
            program.do(call("set_text", ui, part(3), {"text": "../"}))
            press("Return")
            folder()
            # A folder typed in the top field is shown on Return.
            program.do(call("set_focus", ui, part(1)))
            program.do(call("set_text", ui, part(1), {"text": "data/zed"}))
            press("Return")
            program.say(call("get_text", ui, part(3)))
            press("Down")
            program.say(call("get_text", ui, part(3)))
            program.do(call("set_focus", ui, part(3)))
            program.do(call("set_text", ui, part(3), {"text": "../../é.txt"}))
            press("Return")
            program.say(call("chosen", ui, dialog))
            lines = run_client(workspace, directory, program, ["graphics", "widgets", "text", "files", "picker"])
            if os.environ.get("GUBID_SHOTS"):
                Path(os.environ["GUBID_SHOTS"], "picker.png").write_bytes(
                    Path(directory, "picker.png").read_bytes())
            data = lines[0]
            # Compared as files: Windows may spell the temporary folder with short names.
            self.assertTrue(os.path.samefile(data, Path(directory, "data")), data)
            self.assertEqual(lines, [data, "../", "zed/", data + "/zed", "", data, "", "../", "picked", data + "/zed/../../é.txt"])


if __name__ == "__main__":
    unittest.main()
