"""The widgets library shipped in libraries/widgets.gub, driven by posted events without a display."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from tests.seed import build_gubid
from tests.test_c_bindings import Workspace, call, committed, say
from tests.test_graphics_library import AR, CC, ROOT, number, png_pixels, sdl_works


GRAPHICS = "out/compiled-data/graphics.library.json"
MANIFEST = "out/compiled-data/widgets.library.json"
EXPORTS = ("new_ui", "close_ui", "column", "row", "grid", "label", "button", "field", "checkbox",
           "listbox", "get_text", "set_text", "get_value", "set_value", "set_items", "set_enabled",
           "set_visible", "set_stretch", "draw", "handle", "run", "quit", "bounds", "set_theme", "win",
           "get_focus", "set_focus", "save_picture", "radio", "combobox", "textarea", "menu", "dialog",
           "open_dialog", "close_dialog", "table", "table_cell", "sort_table", "set_color", "tree",
           "tree_selected", "tree_select", "tree_open", "tree_label", "edit_table", "table_column", "set_cell",
           "table_data", "canvas", "progress", "slider", "tabs", "tab", "spinbox", "split", "pane", "set_tip",
           "set_draggable", "set_drop", "drop_text", "drop_info", "set_pointer", "pointer", "tint",
           "add_timer", "set_timer", "set_follow", "pump", "set_model", "get_sort", "set_rows",
           "group", "scroll_area", "image", "set_image", "dock", "panel", "move_panel", "panel_side")
TYPED = {"new_ui": {"result_type_as": "ui"}, "handle": {"parameter_types_as": [None, "event"]},
         "button": {"parameter_types_as": [None, None, None, "action"]},
         "listbox": {"parameter_types_as": [None, None, "words", None]},
         "radio": {"parameter_types_as": [None, None, None, None, "action"]},
         "combobox": {"parameter_types_as": [None, None, "words", None, "action"]},
         "textarea": {"parameter_types_as": [None, None, None, "action"]},
         "table": {"parameter_types_as": [None, None, None, "action"]},
         "tree": {"parameter_types_as": [None, None, None, "action"]},
         "edit_table": {"parameter_types_as": [None, None, "action"]},
         "canvas": {"parameter_types_as": [None, None, "action"]},
         "slider": {"parameter_types_as": [None, None, None, None, None, "action"]},
         "spinbox": {"parameter_types_as": [None, None, None, None, None, "action"]},
         "tabs": {"parameter_types_as": [None, None, "action"]},
         "set_drop": {"parameter_types_as": [None, None, "action"]},
         "set_pointer": {"parameter_types_as": [None, None, "action"]},
         "set_model": {"parameter_types_as": [None, None, None, None, "source", "action"]},
         "menu": {"parameter_types_as": [None, None, None, "words", "action"]}}
DOCK_CLIENT = """program
use "out/compiled-data/widgets.library.json"
    import new_ui = 1 (_, _, _) -> ui: record
    import label = 6 (ui, _, _) -> _
    import button = 7 (ui, _, _, action: function) -> _
    import draw = 19 (ui) -> _
    import handle = 20 (ui, event: record) -> _
    import bounds = 23 (ui, _, _) -> _
    import set_visible = 17 (ui, _, _) -> _
    import dock = 82 (ui, _) -> _
    import panel = 83 (ui, _, _, _, _) -> _
    import move_panel = 84 (ui, _, _) -> _
    import panel_side = 85 (ui, _) -> _

fn say  # Print a name and numbers.
    in name: text  # Name.
    in a: int64  # First.
    in b: int64  # Second.
    out int64  # 0.
    print(add(name, add(" ", add(int_to_text(a), add(" ", add(int_to_text(b), "\\n"))))))
    return 0

fn place  # Print where a widget is.
    in u: ui  # Window.
    in name: text  # Name.
    in w: int64  # Widget.
    out int64  # 0.
    let first: int64 = say(name, bounds(u, w, 0), bounds(u, w, 1))  # Corner.
    return say(name, bounds(u, w, 2), bounds(u, w, 3))

fn send  # Give one pointer event to the window.
    in u: ui  # Window.
    in kind: int64  # Event kind.
    in x: int64  # Column.
    in y: int64  # Line.
    out int64  # 0.
    let button_number: int64 = 0  # Left button on press and release.
    if not_equal(kind, 5):
        button_number = 1
    let running: int64 = handle(u, new event(kind, x, y, button_number, ""))  # Handled.
    return 0

fn drag  # Press at one point, move and release at another.
    in u: ui  # Window.
    in x: int64  # From column.
    in y: int64  # From line.
    in tx: int64  # To column.
    in ty: int64  # To line.
    out int64  # 0.
    let done: int64 = send(u, 6, x, y)  # Pressed.
    done = send(u, 5, tx, ty)
    return send(u, 7, tx, ty)

fn click_middle  # Click the middle of a widget.
    in u: ui  # Window.
    in w: int64  # Widget.
    out int64  # 0.
    let x: int64 = add(bounds(u, w, 0), divide(bounds(u, w, 2), 2))  # Column.
    let y: int64 = add(bounds(u, w, 1), divide(bounds(u, w, 3), 2))  # Line.
    return drag(u, x, y, x, y)

fn hit  # Say which button was clicked.
    in w: int64  # Button.
    out int64  # 0.
    return say("hit", w, 0)

fn main  # Arrange panels, then use them with the pointer.
    out int64  # Status.
    let act: action = &hit  # Callback.
    let u: ui = new_ui("Dock", 600, 400)  # Window.
    let d: int64 = dock(u, 0)  # Dock.
    let files: int64 = panel(u, d, "Files", 0, 150)  # Left.
    let file_button: int64 = button(u, files, "f", act)  # In files.
    let search: int64 = panel(u, d, "Search", 0, 0)  # Left too.
    let search_button: int64 = button(u, search, "s", act)  # In search.
    let output: int64 = panel(u, d, "Output", 3, 100)  # Bottom.
    let editor: int64 = panel(u, d, "Editor", 4, 0)  # Center.
    let text_line: int64 = label(u, editor, "text")  # Content.
    let done: int64 = draw(u)  # Laid out.
    done = place(u, "dock", d)
    done = place(u, "files", files)
    done = place(u, "output", output)
    done = place(u, "editor", editor)
    done = say("ids", file_button, search_button)
    done = click_middle(u, search_button)
    let x: int64 = add(bounds(u, files, 0), 14)  # First title.
    let y: int64 = add(bounds(u, files, 1), 10)  # Title bar.
    done = drag(u, x, y, x, y)
    done = draw(u)
    done = click_middle(u, file_button)
    let edge: int64 = add(bounds(u, files, 0), bounds(u, files, 2))  # Inner edge of the left side.
    done = drag(u, edge, 100, add(edge, 60), 100)
    done = draw(u)
    done = place(u, "wider", search)
    done = drag(u, add(bounds(u, output, 0), 14), add(bounds(u, output, 1), 10), add(bounds(u, d, 0), subtract(bounds(u, d, 2), 20)), add(bounds(u, d, 1), 150))
    done = draw(u)
    done = say("moved", panel_side(u, output), panel_side(u, files))
    done = place(u, "output", output)
    done = drag(u, subtract(add(bounds(u, output, 0), bounds(u, output, 2)), 13), add(bounds(u, output, 1), 13), subtract(add(bounds(u, output, 0), bounds(u, output, 2)), 13), add(bounds(u, output, 1), 13))
    done = draw(u)
    done = say("closed", panel_side(u, output), 0)
    done = place(u, "editor", editor)
    done = move_panel(u, output, 2)
    done = draw(u)
    done = say("opened", panel_side(u, output), 0)
    done = place(u, "output", output)
    done = set_visible(u, search, 0)
    done = draw(u)
    done = click_middle(u, file_button)
    done = say("after", panel_side(u, search), 0)
    return 0

entry main
"""

TABS_CLIENT = """program
use "out/compiled-data/widgets.library.json"
    import new_ui = 1 (_, _, _) -> ui: record
    import value_of = 13 (ui, _) -> _
    import set_value = 14 (ui, _, _) -> _
    import draw = 19 (ui) -> _
    import handle = 20 (ui, event: record) -> _
    import bounds = 23 (ui, _, _) -> _
    import tabs = 52 (ui, _, action: function) -> _
    import tab = 53 (ui, _, _) -> _

fn click  # Click a point, draw again and print the chosen page.
    in u: ui  # Window.
    in t: int64  # Tabs.
    in x: int64  # Column.
    out int64  # 0.
    let y: int64 = add(bounds(u, t, 1), 10)  # Title row.
    let done: int64 = handle(u, new event(6, x, y, 1, ""))  # Pressed.
    done = handle(u, new event(7, x, y, 1, ""))
    done = draw(u)
    print(add(int_to_text(value_of(u, t)), "\\n"))
    return 0

fn turned  # Nothing to do.
    in w: int64  # Tabs.
    out int64  # 0.
    return 0

fn main  # Scroll through more tabs than fit.
    out int64  # Status.
    let act: action = &turned  # Callback.
    let u: ui = new_ui("Tabs", 240, 160)  # Window.
    let t: int64 = tabs(u, 0, act)  # Tabs.
    let page: int64 = tab(u, t, "Chapter one")  # Pages.
    page = tab(u, t, "Chapter two")
    page = tab(u, t, "Chapter three")
    page = tab(u, t, "Chapter four")
    page = tab(u, t, "Chapter five")
    page = tab(u, t, "Chapter six")
    let done: int64 = draw(u)  # Laid out.
    let first: int64 = add(bounds(u, t, 0), 10)  # First shown title.
    let right: int64 = add(bounds(u, t, 0), subtract(bounds(u, t, 2), 10))  # Right arrow.
    let left: int64 = subtract(right, 20)  # Left arrow.
    done = click(u, t, first)
    done = click(u, t, right)
    done = click(u, t, right)
    done = click(u, t, first)
    done = set_value(u, t, 5)
    done = draw(u)
    done = click(u, t, first)
    for turn in range(6):
        done = click(u, t, left)
    done = click(u, t, first)
    return 0

entry main
"""


def var(name):
    return {"var": name}


def arg(name):
    return {"arg": name}


def add(first, second):
    return {"add": [first, second]}


def concat(first, second):
    return call("as_text", call("concat", call("as_bytes", first), call("as_bytes", second)))


class Program:
    """A batch whose `main` statements and helper functions are written in reading order."""

    def __init__(self):
        self.operations = [{"op": "ensure_builtins", "ids": [1, 5, 15, 128]},
                           {"op": "function", "as": "main", "body_as": "body", "return_as": "return",
                            "return_argument_as": "returned", "result_type": 1, "arguments": [],
                            "intention": "Run.", "result_intention": "Status.",
                            "return_argument_intention": "Status."}]
        self.position = 0

    def add(self, **operation):
        self.operations.append(operation)

    def main(self, **operation):
        self.add(**operation, block="body", position=self.position)
        self.position += 1

    def local(self, name, value, type_=1):
        self.main(op="local", **{"as": name}, type=type_, initial=value, intention="Value.")
        return var(name)

    def do(self, value):
        return self.local(f"r{self.position}", value)

    def say(self, value):
        statement = say(f"said{self.position}", value)
        self.main(**statement)
        self.main(**say(f"end{self.position}", {"text": "\n"}))

    def show(self, value):
        self.say({"call": "format", "args": [value]})

    def finish(self):
        self.add(op="return", **{"as": "done"}, ghost="return", definition="returned", value=number(0),
                 block="body", position=self.position)
        self.add(op="entry", node="main")
        return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
                "operations": self.operations}

def add_send(program):
    """`send(ui, kind, x, y, button, key)`: post an event, then handle all that wait."""
    program.add(op="function", **{"as": "send"}, result_type=1, intention="Post an event and handle it.",
                result_intention="1 while running.",
                arguments=[{"as": "s_u", "type": "ui", "intention": "User interface."}] + [
                    {"as": f"s_{name}", "type": 5 if name == "key" else 1, "intention": "Part of the event."}
                    for name in ("kind", "x", "y", "button", "key")],
                body=[
                    {"op": "aggregate_value", "as": "s_made", "type": "event",
                     "values": [arg("s_kind"), arg("s_x"), arg("s_y"), arg("s_button"), arg("s_key")]},
                    {"op": "local", "as": "s_z", "type": 1, "intention": "Posted.",
                     "initial": call("post_event", call("win", arg("s_u")), "s_made")},
                    {"op": "local", "as": "s_run", "type": 1, "intention": "Running.", "initial": number(1)},
                    {"op": "local", "as": "s_e", "type": "event", "intention": "Next.",
                     "initial": call("next_event", call("win", arg("s_u")), number(0))},
                    {"op": "aggregate_get", "as": "s_first", "value": var("s_e"), "index": "event.kind"},
                    {"op": "local", "as": "s_left", "type": 1, "intention": "Kind.", "initial": "s_first"},
                    {"op": "while", "condition": {"not_equal": [var("s_left"), number(0)]}, "body": [
                        {"op": "assign", "variable": "s_run", "value": call("handle", arg("s_u"), var("s_e"))},
                        {"op": "assign", "variable": "s_e",
                         "value": call("next_event", call("win", arg("s_u")), number(0))},
                        {"op": "aggregate_get", "as": "s_next", "value": var("s_e"), "index": "event.kind"},
                        {"op": "assign", "variable": "s_left", "value": "s_next"}]},
                    {"op": "return", "value": var("s_run")}])


def panel_client():
    """A group box holding a scrolling list of buttons, and an image widget."""
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for external, name in enumerate(EXPORTS, 1):
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST, external_id=external,
                    **TYPED.get(name, {}))
    for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                  (4, "post_event", {"parameter_types_as": [None, "event"]})):
        program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external, **typed)
    add_send(program)
    program.add(op="function", **{"as": "hit"}, result_type=1, intention="Say which button.",
                result_intention="0.", arguments=[{"as": "hit_id", "type": 1, "intention": "Widget."}],
                body=[{"op": "call_inferred", "as": "hit_said", "function": "output",
                       "arguments": [{"value": {"call": "format", "args": [arg("hit_id")]}}]},
                      {"op": "call_inferred", "as": "hit_end", "function": "output",
                       "arguments": [{"value": {"text": "\n"}}]},
                      {"op": "return", "value": number(0)}])
    program.add(op="function_value", **{"as": "hit_value"}, function="hit", type="action")

    small = program.local("small", call("new_ui", {"text": "s"}, number(40), number(30)), "ui")
    program.do(call("save_picture", small, {"text": "one.png"}))
    program.do(call("close_ui", small))
    wide = program.local("wide", call("new_ui", {"text": "w"}, number(60), number(20)), "ui")
    program.do(call("save_picture", wide, {"text": "two.png"}))
    program.do(call("close_ui", wide))
    ui = program.local("screen", call("new_ui", {"text": "Panel"}, number(300), number(360)), "ui")
    box = program.local("box", call("group", ui, number(0), {"text": "Box"}))
    area = program.local("area", call("scroll_area", ui, box))
    buttons = [program.local(f"b{index}", call("button", ui, area, {"text": f"B{index}"}, "hit_value"))
               for index in range(12)]
    program.do(call("label", ui, number(0), {"text": "end"}))
    picture = program.local("picture", call("image", ui, number(0), {"text": "one.png"}))

    def bounds(id_, which):
        return call("bounds", ui, id_, number(which))

    def send(kind, x, y, button=number(0), key=""):
        return program.do(call("send", ui, number(kind), x, y, button, {"text": key}))

    def middle(id_, which):
        return add(bounds(id_, which), {"divide": [bounds(id_, which + 2), number(2)]})

    def click(x, y):
        send(6, x, y, number(1))
        send(7, x, y, number(1))

    program.show(bounds(picture, 2))
    program.show(bounds(picture, 3))
    program.do(call("set_image", ui, picture, {"text": "two.png"}))
    program.show(bounds(picture, 3))
    program.show(bounds(area, 1))
    program.show(bounds(area, 3))
    program.show(bounds(box, 3))
    program.show(bounds(buttons[0], 1))
    program.show(bounds(buttons[11], 1))
    program.do(call("save_picture", ui, {"text": "before.png"}))
    program.say({"text": "clicks"})
    click(middle(buttons[0], 0), middle(buttons[0], 1))
    # Below the scroll area, where the last button would be if it were not clipped.
    click(middle(buttons[11], 0), middle(buttons[11], 1))
    program.say({"text": "wheel"})
    send(8, middle(area, 0), middle(area, 1), number(-3))
    program.show(bounds(buttons[0], 1))
    program.do(call("save_picture", ui, {"text": "after.png"}))
    program.do(call("set_focus", ui, buttons[10]))
    send(2, number(0), number(0), key="Tab")
    program.show(bounds(buttons[11], 1))
    program.say({"text": "clicks"})
    click(middle(buttons[11], 0), middle(buttons[11], 1))
    program.do(call("close_ui", ui))
    return program.finish(), [buttons[0], buttons[11]]


def client():
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6), ("as_bytes", 3, 10),
                                    ("as_text", 3, 11), ("concat", 3, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for external, name in enumerate(EXPORTS, 1):
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST, external_id=external,
                    **TYPED.get(name, {}))
    for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                  (4, "post_event", {"parameter_types_as": [None, "event"]}),
                                  (15, "save_png", {}), (26, "set_clipboard", {}),
                                  (27, "get_clipboard", {})):
        program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external, **typed)

    add_send(program)

    shown = ["screen"]

    def send(kind, x=number(0), y=number(0), button=number(0), key=""):
        return program.do(call("send", var(shown[0]), number(kind), x, y, button, {"text": key}))

    def middle(id_, which):
        ui = var(shown[0])
        return add(call("bounds", ui, id_, number(which)),
                   {"divide": [call("bounds", ui, id_, number(which + 2)), number(2)]})

    def click(id_, y=None):
        x, y = middle(id_, 0), y or middle(id_, 1)
        send(6, x, y, number(1))
        return send(7, x, y, number(1))

    ui = program.local("screen", call("new_ui", {"text": "Widgets é"}, number(360), number(380)), "ui")
    ids = {}
    ids["status"] = program.local("w_status", call("label", ui, number(0), {"text": "Ready"}))

    def callback(name, statements):
        program.add(op="function", **{"as": name}, result_type=1, intention="React.",
                    result_intention="0.",
                    arguments=[{"as": f"{name}_id", "type": 1, "intention": "Widget."}],
                    body=statements + [{"op": "return", "value": number(0)}])
        program.add(op="function_value", **{"as": f"{name}_value"}, function=name, type="action")
        return f"{name}_value"

    def said(name, label, value):
        text = concat({"text": label}, value)
        return [{"op": "call_inferred", "as": f"{name}_said", "function": "output",
                 "arguments": [{"value": concat(text, {"text": "\n"})}]}]

    def does(name, value):
        return [{"op": "local", "as": f"{name}_z", "type": 1, "initial": value, "intention": "Done."}]

    own = {name: arg(f"{name}_id") for name in ("on_name", "on_dark", "on_pick", "on_quit")}
    ids["name"] = program.local("w_name", call("field", ui, number(0), {"text": ""},
                                             callback("on_name", said("on_name", "name ",
                                                                      call("get_text", ui, own["on_name"])))))
    ids["greet"] = program.local("w_greet", call("button", ui, number(0), {"text": "Greet"}, callback(
        "on_greet", does("on_greet", call("set_text", ui, var("w_status"),
                                          concat({"text": "Hello "}, call("get_text", ui, var("w_name")))))
        + said("on_greet", "greet", {"text": ""}))))
    ids["row"] = program.local("w_row", call("row", ui, number(0)))
    ids["dark"] = program.local("w_dark", call("checkbox", ui, var("w_row"), {"text": "Dark"}, number(0), callback(
        "on_dark", does("on_dark", call("set_theme", ui, call("get_value", ui, own["on_dark"])))
        + said("on_dark", "dark ", call("format", call("get_value", ui, own["on_dark"]))))))
    program.main(op="list", **{"as": "words_new"}, do="new", type="words", args=[])
    words = program.local("w_words", "words_new", "words")
    for index, word in enumerate(("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta")):
        program.main(op="list", **{"as": f"push{index}"}, do="push", type="words",
                     args=[words, {"text": word}])
    ids["list"] = program.local("w_list", call("listbox", ui, number(0), words, callback(
        "on_pick", said("on_pick", "pick ", call("format", call("get_value", ui, own["on_pick"]))))))
    # Added to the row after the list box: keys follow what is shown, not the order of creation.
    ids["extra"] = program.local("w_extra", call("button", ui, var("w_row"), {"text": "More"}, "on_pick_value"))
    ids["bye"] = program.local("w_bye", call("button", ui, number(0), {"text": "Quit"}, callback(
        "on_quit", does("on_quit", call("quit", ui)) + said("on_quit", "quit", {"text": ""}))))

    program.do(call("draw", ui))
    for id_ in ids.values():
        for which in range(4):
            program.show(call("bounds", ui, id_, number(which)))
    window = call("win", ui)
    program.do(call("save_png", window, {"text": "light.png"}))

    name, greet, status = var("w_name"), var("w_greet"), var("w_status")
    click(name)
    program.show(call("get_focus", ui))
    send(4, key="Bobé")
    send(2, key="Backspace")
    send(2, key="Left")
    send(4, key="-")
    program.say(call("get_text", ui, name))
    send(2, key="Return")
    click(greet)
    program.say(call("get_text", ui, status))
    click(var("w_dark"))
    program.show(call("get_value", ui, var("w_dark")))
    send(2, key="Space")

    row_height = number(24)
    top = add(call("bounds", ui, var("w_list"), number(1)), number(4))
    click(var("w_list"), add(add(top, row_height), number(12)))
    send(2, key="Down")
    send(2, key="End")
    program.show(call("get_value", ui, var("w_list")))
    send(8, middle(var("w_list"), 0), middle(var("w_list"), 1), number(2))
    click(var("w_list"), add(top, number(12)))

    send(2, key="Tab")
    program.show(call("get_focus", ui))
    send(2, key="Left Shift")
    send(2, key="Tab")
    program.show(call("get_focus", ui))
    send(2, key="Tab")
    send(3, key="Left Shift")
    program.show(call("get_focus", ui))

    program.do(call("set_enabled", ui, greet, number(0)))
    click(greet)
    program.do(call("set_visible", ui, status, number(0)))
    program.show(call("bounds", ui, name, number(1)))
    program.do(call("set_theme", ui, number(1)))
    program.do(call("save_picture", ui, {"text": "dark.png"}))
    program.show(click(var("w_bye")))
    program.do(call("close_ui", ui))

    # A window too small for its widgets: fields and lists give way, nothing leaves it.
    small = program.local("small", call("new_ui", {"text": "Small"}, number(360), number(120)), "ui")
    wide = program.local("w_wide", call("row", small, number(0)))
    cramped = [program.local(f"w_c{index}", value) for index, value in enumerate((
        call("label", small, wide, {"text": "Name"}), call("field", small, wide, {"text": ""}, "on_pick_value"),
        call("label", small, wide, {"text": "Quantity"}), call("field", small, wide, {"text": ""}, "on_pick_value"),
        call("button", small, wide, {"text": "Add"}, "on_pick_value"),
        call("listbox", small, number(0), words, "on_pick_value")))]
    program.do(call("draw", small))
    for id_ in cramped:
        for which in range(4):
            program.show(call("bounds", small, id_, number(which)))
    program.do(call("close_ui", small))

    # Radio buttons and a drop-down list with room for only some of its rows.
    program.say({"text": "choices"})
    pick = program.local("choices", call("new_ui", {"text": "Choices"}, number(360), number(200)), "ui")
    shown[0] = "choices"
    sized = callback("on_size", said("on_size", "size ", call("format", arg("on_size_id"))))
    combined = callback("on_combo", said("on_combo", "combo ", call(
        "format", call("get_value", pick, arg("on_combo_id")))))
    first = program.local("w_small", call("radio", pick, number(0), {"text": "Small"}, number(1), sized))
    second = program.local("w_large", call("radio", pick, number(0), {"text": "Large"}, number(0), sized))
    combo = program.local("w_combo", call("combobox", pick, number(0), words, number(1), combined))
    program.local("w_under", call("button", pick, number(0), {"text": "Under"}, callback(
        "on_under", said("on_under", "under", {"text": ""}))))
    program.do(call("draw", pick))

    def chosen(id_):
        program.show(call("get_value", pick, id_))

    def row(at):
        top = add(call("bounds", pick, combo, number(1)), call("bounds", pick, combo, number(3)))
        return add(top, number(18 + 24 * at))

    def open_and_click(at):
        click(combo)
        send(6, middle(combo, 0), row(at), number(1))
        send(7, middle(combo, 0), row(at), number(1))

    click(second)
    chosen(first)
    click(second)
    send(2, key="Tab")
    program.show(call("get_focus", pick))
    send(2, key="Down")
    send(2, key="Space")
    send(2, key="Down")
    send(2, key="Down")
    send(2, key="Return")
    send(2, key="Return")
    send(2, key="Up")
    send(2, key="Escape")
    chosen(combo)
    click(combo)
    program.do(call("save_picture", pick, {"text": "popup.png"}))
    send(2, key="Escape")
    open_and_click(0)
    click(combo)
    click(combo, number(190))
    send(6, number(350), number(190), number(1))
    chosen(combo)
    click(combo)
    send(8, middle(combo, 0), row(0), number(-4))
    send(6, middle(combo, 0), row(1), number(1))
    send(7, middle(combo, 0), row(1), number(1))
    click(combo)
    send(2, key="Home")
    send(2, key="Return")
    click(combo)
    send(5, middle(combo, 0), row(1))
    send(2, key="Return")
    click(combo)
    send(2, key="Tab")
    program.show(call("get_focus", pick))
    program.do(call("set_value", pick, first, number(1)))
    chosen(first)
    chosen(second)
    program.do(call("set_focus", pick, second))
    send(2, key="Space")
    chosen(second)
    program.do(call("close_ui", pick))

    # Selection and clipboard in a field.
    program.say({"text": "editing"})
    edit = program.local("editing", call("new_ui", {"text": "Edit"}, number(360), number(100)), "ui")
    shown[0] = "editing"
    box = program.local("w_box", call("field", edit, number(0), {"text": ""}, "on_pick_value"))
    program.do(call("draw", edit))

    def text():
        program.say(call("get_text", edit, box))

    def clipboard():
        program.say(call("get_clipboard"))

    def key(name, held=0):
        send(2, button=number(held), key=name)

    shift, ctrl, altgr = 1, 2, 6
    click(box)
    send(4, key="hello world")
    key("Home")
    for _ in range(5):
        key("Right", shift)
    key("C", ctrl)
    clipboard()
    key("End")
    key("V", ctrl)
    text()
    key("A", ctrl)
    send(4, key="x")
    text()
    program.do(call("set_clipboard", {"text": "a\tb\r\nc\r\n"}))
    key("V", ctrl)
    text()
    key("Left", shift)
    key("Left", shift)
    key("Backspace")
    text()
    key("X", ctrl)
    text()
    clipboard()
    key("Home", shift)
    key("X", ctrl)
    text()
    clipboard()
    key("V", ctrl)
    key("A", ctrl)
    key("Left")
    send(4, key="<")
    key("A", ctrl)
    key("Right")
    send(4, key=">")
    key("A", altgr)
    send(4, key="@")
    text()

    left = add(call("bounds", edit, box, number(0)), number(8))
    right = add(call("bounds", edit, box, number(0)), number(300))
    line = middle(box, 1)
    program.do(call("set_text", edit, box, {"text": "abcdef"}))
    send(6, left, line, number(1))
    send(5, right, line)
    send(7, right, line, number(1))
    program.do(call("save_picture", edit, {"text": "selected.png"}))
    key("C", ctrl)
    clipboard()
    send(5, left, line)
    send(6, left, line, number(1))
    send(7, left, line, number(1))
    key("Left Shift", shift)
    send(6, right, line, number(1))
    send(7, right, line, number(1))
    send(3, key="Left Shift")
    send(4, key="z")
    text()
    key("A", ctrl)
    program.do(call("set_text", edit, box, {"text": "new"}))
    send(4, key="!")
    text()
    program.do(call("close_ui", edit))

    # A text area: new lines, moves by lines, wrapping, paste, scrolling.
    program.say({"text": "area"})
    note = program.local("noting", call("new_ui", {"text": "Note"}, number(200), number(150)), "ui")
    shown[0] = "noting"
    changed = callback("on_note", said("on_note", "changed", {"text": ""}))
    area = program.local("w_area", call("textarea", note, number(0), {"text": ""}, changed))
    program.do(call("draw", note))

    def content():
        program.say(call("get_text", note, area))

    def cursor():
        program.show(call("get_value", note, area))

    click(area)
    send(4, key="ab")
    key("Return")
    send(4, key="cdef")
    content()
    cursor()
    key("Up")
    cursor()
    key("Down")
    cursor()
    key("Home")
    cursor()
    key("End")
    cursor()
    key("Up", shift)
    key("Delete")
    content()
    program.do(call("set_clipboard", {"text": "\r\nx\ty"}))
    key("V", ctrl)
    content()
    # Thirty numbered lines: End of the text, pages, and the wheel.
    program.do(call("set_text", note, area, {"text": "0\n1\n2\n3\n4\n5\n6\n7\n8\n9\n" * 3}))
    key("End", ctrl)
    cursor()
    key("PageUp")
    cursor()
    key("Home", ctrl)
    cursor()
    middle_x, middle_y = middle(area, 0), middle(area, 1)
    first_line = add(call("bounds", note, area, number(1)), number(14))
    start = add(call("bounds", note, area, number(0)), number(8))
    send(8, middle_x, middle_y, number(-3))
    send(6, start, first_line, number(1))
    send(7, start, first_line, number(1))
    cursor()
    # The scroll bar: dragged to the bottom, then the first line shown is clicked.
    edge = add(add(call("bounds", note, area, number(0)), call("bounds", note, area, number(2))), number(-6))
    send(6, edge, first_line, number(1))
    send(5, edge, number(1000))
    send(7, edge, number(1000), number(1))
    program.do(call("save_picture", note, {"text": "area.png"}))
    send(6, start, first_line, number(1))
    send(7, start, first_line, number(1))
    cursor()
    # Wrapping: one long paragraph occupies several lines.
    program.do(call("set_text", note, area, {"text": "alpha beta gamma delta epsilon zeta eta theta"}))
    key("End")
    cursor()
    key("Down")
    key("Home")
    cursor()
    program.do(call("close_ui", note))

    # A menu bar and a modal dialog.
    program.say({"text": "menus"})
    app = program.local("menus", call("new_ui", {"text": "Menus"}, number(360), number(300)), "ui")
    shown[0] = "menus"

    def words_of(name, *values):
        program.main(op="list", **{"as": f"{name}_new"}, do="new", type="words", args=[])
        made = program.local(name, f"{name}_new", "words")
        for index, value in enumerate(values):
            program.main(op="list", **{"as": f"{name}{index}"}, do="push", type="words",
                         args=[made, {"text": value}])
        return made

    def menu_callback(name, label):
        return callback(name, said(name, label, call("format", call("get_value", app, arg(f"{name}_id")))))

    bar = program.local("w_bar", call("row", app, number(0)))
    file_menu = program.local("w_file", call(
        "menu", app, bar, {"text": "File"}, words_of("w_files", "New", "Open\tCtrl+O", "-", "Quit\tF4"),
        menu_callback("on_file", "file ")))
    edit_menu = program.local("w_edit", call(
        "menu", app, bar, {"text": "Edit"}, words_of("w_edits", "Copy", "Paste\tCtrl+Shift+V"),
        menu_callback("on_edit", "edit ")))
    under = program.local("w_entry", call("field", app, number(0), {"text": ""}, "on_pick_value"))
    about = program.local("w_about", call("dialog", app, {"text": "About"}))
    inner = program.local("w_inner", call("field", app, about, {"text": ""}, "on_pick_value"))
    program.local("w_close", call("button", app, about, {"text": "Close"}, callback(
        "on_close", does("on_close", call("close_dialog", app)) + said("on_close", "closed", {"text": ""}))))
    program.do(call("draw", app))

    def focus():
        program.show(call("get_focus", app))

    def under_menu(menu_id, at):
        x = add(call("bounds", app, menu_id, number(0)), number(20))
        top = add(call("bounds", app, menu_id, number(1)), call("bounds", app, menu_id, number(3)))
        return x, add(top, number(18 + 24 * at))

    def pick_row(menu_id, at):
        x, y = under_menu(menu_id, at)
        send(6, x, y, number(1))
        send(7, x, y, number(1))

    click(under)
    click(file_menu)
    program.do(call("save_picture", app, {"text": "menu.png"}))
    pick_row(file_menu, 0)
    click(file_menu)
    pick_row(file_menu, 0)
    click(file_menu)
    send(5, middle(edit_menu, 0), middle(edit_menu, 1))
    pick_row(edit_menu, 1)
    click(file_menu)
    pick_row(file_menu, 2)
    key("Down")
    key("Down")
    key("Down")
    key("Return")
    key("F10")
    key("Right")
    key("Return")
    key("F10")
    key("Left")
    key("End")
    key("Up")
    key("Return")
    key("F10")
    key("Escape")
    key("O", ctrl)
    key("V", ctrl)
    key("V", ctrl + shift)
    key("F4")
    focus()
    program.do(call("open_dialog", app, about))
    program.do(call("draw", app))
    focus()
    click(under)
    key("O", ctrl)
    key("F10")
    focus()
    key("Tab")
    focus()
    key("Tab")
    focus()
    send(4, key="in")
    program.say(call("get_text", app, inner))
    program.do(call("save_picture", app, {"text": "dialog.png"}))
    key("Escape")
    focus()
    program.do(call("open_dialog", app, about))
    program.do(call("draw", app))
    click(var("w_close"))
    focus()
    program.do(call("close_ui", app))

    # A table: sorting by its titles keeps the selected row, numbers before texts, empty cells last.
    program.say({"text": "tables"})
    sheet = program.local("tables", call("new_ui", {"text": "Table"}, number(360), number(220)), "ui")
    shown[0] = "tables"
    picked = callback("on_row", said("on_row", "row ", call(
        "table_cell", sheet, arg("on_row_id"), call("get_value", sheet, arg("on_row_id")), number(0))))
    grid = program.local("w_table", call(
        "table", sheet, number(0), {"text": "name\tqty\nPear\t10\napple\t9\nfig\t-2.5\nkiwi\t\nBanana\t100\n"},
        picked))
    program.do(call("draw", sheet))

    def order(count=5):
        line = call("table_cell", sheet, grid, number(0), number(0))
        for index in range(1, count):
            line = concat(concat(line, {"text": " "}), call("table_cell", sheet, grid, number(index), number(0)))
        program.say(line)

    table_left = call("bounds", sheet, grid, number(0))
    table_top = call("bounds", sheet, grid, number(1))

    def title(x):
        send(6, add(table_left, number(x)), add(table_top, number(14)), number(1))
        send(7, add(table_left, number(x)), add(table_top, number(14)), number(1))

    def line_of(at):
        click(grid, add(table_top, number(4 + 24 + 12 + 24 * at)))

    order()
    title(100)
    order()
    title(100)
    order()
    line_of(1)
    title(20)
    order()
    program.show(call("get_value", sheet, grid))
    program.do(call("sort_table", sheet, grid, number(0), number(1)))
    order()
    program.show(call("get_value", sheet, grid))
    program.do(call("save_picture", sheet, {"text": "table.png"}))
    # A replaced color applies to its theme only, and -1 brings the usual one back.
    program.do(call("set_color", sheet, number(0), number(0x123456), number(-1)))
    program.do(call("save_picture", sheet, {"text": "colored.png"}))
    program.do(call("set_theme", sheet, number(1)))
    program.do(call("save_picture", sheet, {"text": "colored_dark.png"}))
    program.do(call("set_theme", sheet, number(0)))
    program.do(call("set_color", sheet, number(0), number(-1), number(-1)))
    program.do(call("save_picture", sheet, {"text": "restored.png"}))
    key("Down")
    key("Home")
    # One column to the right (no further than the last): its title is now at the left edge.
    for _ in range(3):
        key("Right")
    title(20)
    order()
    program.do(call("set_text", sheet, grid, {"text": "a\tb\n2\tx\n1\ty"}))
    order(2)
    program.show(call("get_value", sheet, grid))
    program.do(call("set_text", sheet, grid, {"text": "only\nz\nb\n"}))
    order(2)
    program.do(call("set_text", sheet, grid, {"text": ""}))
    program.do(call("draw", sheet))
    program.do(call("set_text", sheet, grid, {"text": "n\n" + "".join(f"{n}\n" for n in range(1, 31))}))
    program.do(call("draw", sheet))
    key("End")
    send(8, middle(grid, 0), middle(grid, 1), number(2))
    line_of(0)
    program.do(call("close_ui", sheet))

    # A tree: arrows open and close nodes, hidden selections move to the shown ancestor.
    program.say({"text": "trees"})
    forest = program.local("trees", call("new_ui", {"text": "Tree"}, number(320), number(260)), "ui")
    shown[0] = "trees"
    chosen = callback("on_node", said("on_node", "node ", call(
        "tree_label", forest, arg("on_node_id"), call("tree_selected", forest, arg("on_node_id")))))
    oak = program.local("w_tree", call(
        "tree", forest, number(0), {"text": "Fruit\n\tApple\n\t\tCox\n\tPear\nVeg\n\tKale\n"}, chosen))
    program.do(call("draw", forest))

    def picked_node():
        program.show(call("tree_selected", forest, oak))

    def arrow(depth, row):
        at = add(call("bounds", forest, oak, number(1)), number(4 + 12 + 24 * row))
        x = add(call("bounds", forest, oak, number(0)), number(14 + 16 * depth))
        send(6, x, at, number(1))
        send(7, x, at, number(1))

    key("Tab")
    key("Down")
    picked_node()
    key("Right")
    key("Right")
    picked_node()
    key("Space")
    key("Down")
    picked_node()
    key("Left")
    picked_node()
    key("Left")
    picked_node()
    key("Left")
    picked_node()
    key("Left")
    picked_node()
    # Rows now: Fruit, Veg. The arrow of Veg opens it without choosing it.
    arrow(0, 1)
    picked_node()
    program.do(call("tree_select", forest, oak, number(2)))
    picked_node()
    program.do(call("draw", forest))
    program.do(call("save_picture", forest, {"text": "tree.png"}))
    program.do(call("tree_open", forest, oak, number(0), number(0)))
    picked_node()
    program.do(call("set_text", forest, oak, {"text": "solo"}))
    picked_node()
    key("Down")
    program.do(call("set_text", forest, oak, {"text": ""}))
    picked_node()
    program.do(call("draw", forest))
    program.do(call("close_ui", forest))

    # Editing cells: a second click, F2, Enter or typing start it; leaving keeps the text, Escape drops it.
    program.say({"text": "cells"})
    book = program.local("cells", call("new_ui", {"text": "Cells"}, number(360), number(220)), "ui")
    shown[0] = "cells"
    moved = callback("on_line", said("on_line", "row ", call(
        "table_cell", book, arg("on_line_id"), call("get_value", book, arg("on_line_id")), number(0))))
    changed = callback("on_cell", said("on_cell", "edit ", concat(
        concat(call("format", call("table_column", book, arg("on_cell_id"))), {"text": " "}),
        call("table_cell", book, arg("on_cell_id"), call("get_value", book, arg("on_cell_id")),
             call("table_column", book, arg("on_cell_id"))))))
    cells = program.local("w_cells", call(
        "table", book, number(0), {"text": "name\tqty\nfig\t3\nkiwi\t5\npear\n"}, moved))
    program.do(call("edit_table", book, cells, changed))
    program.do(call("draw", book))

    def focused():
        program.show(call("get_focus", book))

    def cell(row, column):
        program.say(call("table_cell", book, cells, number(row), number(column)))

    def tap(row):
        x = add(call("bounds", book, cells, number(0)), number(20))
        y = add(call("bounds", book, cells, number(1)), number(4 + 24 + 12 + 24 * row))
        send(6, x, y, number(1))
        send(7, x, y, number(1))

    tap(0)
    focused()
    tap(0)
    focused()
    program.do(call("draw", book))
    program.do(call("save_picture", book, {"text": "cell.png"}))
    send(4, key="Fig")
    key("Return")
    focused()
    key("Right")
    key("F2")
    send(4, key="7")
    key("Escape")
    cell(1, 1)
    send(4, key="8")
    key("Tab")
    key("Up")
    key("Delete")
    program.do(call("set_cell", book, cells, number(2), number(1), {"text": "a\tb"}))
    program.say(call("table_data", book, cells))
    key("Down")
    key("Return")
    send(4, key="9")
    tap(2)
    focused()
    key("Return")
    send(4, key="lost")
    program.do(call("set_text", book, cells, {"text": "n\n1\n"}))
    cell(0, 0)
    focused()
    program.do(call("draw", book))
    program.do(call("close_ui", book))

    # A progress bar takes no input; a slider follows keys and the pointer; tabs show one page.
    program.say({"text": "ranges"})
    gauges = program.local("ranges", call("new_ui", {"text": "Ranges"}, number(360), number(300)), "ui")
    shown[0] = "ranges"

    def value(id_):
        program.show(call("get_value", gauges, id_))

    level = program.local("w_level", call("progress", gauges, number(0), number(40)))
    slid = callback("on_slide", said("on_slide", "slid ", call(
        "format", call("get_value", gauges, arg("on_slide_id")))))
    knob = program.local("w_knob", call("slider", gauges, number(0), number(-10), number(10), number(0), slid))
    turned = callback("on_tab", said("on_tab", "tab ", call(
        "format", call("get_value", gauges, arg("on_tab_id")))))
    book_tabs = program.local("w_tabs", call("tabs", gauges, number(0), turned))
    first = program.local("w_first", call("tab", gauges, book_tabs, {"text": "One"}))
    second = program.local("w_second", call("tab", gauges, book_tabs, {"text": "Two"}))
    left = program.local("w_left_field", call("field", gauges, first, {"text": ""}, slid))
    right = program.local("w_right_button", call("button", gauges, second, {"text": "Go"}, slid))
    program.do(call("draw", gauges))
    value(level)
    program.do(call("set_value", gauges, level, number(100)))
    value(level)
    key("Tab")
    program.show(call("get_focus", gauges))
    key("Right")
    key("End")
    key("Right")
    key("Home")
    key("PageUp")
    x, y = middle(knob, 0), middle(knob, 1)
    end = add(add(call("bounds", gauges, knob, number(0)), call("bounds", gauges, knob, number(2))), number(-2))
    send(6, end, y, number(1))
    send(5, call("bounds", gauges, knob, number(0)), y, number(1))
    send(7, call("bounds", gauges, knob, number(0)), y, number(1))
    send(5, x, y)
    program.do(call("set_value", gauges, knob, number(3)))
    value(knob)
    key("Tab")
    program.show(call("get_focus", gauges))
    key("Right")
    key("Right")
    program.show(call("bounds", gauges, right, number(2)))
    key("Tab")
    program.show(call("get_focus", gauges))
    tab_x = add(call("bounds", gauges, book_tabs, number(0)), number(10))
    send(6, tab_x, middle(book_tabs, 1), number(1))
    send(7, tab_x, middle(book_tabs, 1), number(1))
    program.do(call("draw", gauges))
    program.do(call("save_picture", gauges, {"text": "ranges.png"}))
    program.do(call("set_value", gauges, book_tabs, number(1)))
    value(book_tabs)
    program.do(call("close_ui", gauges))

    # A table over 100000 rows made on demand: only shown rows are asked for; titles store the sort.
    program.say({"text": "model"})
    big = program.local("models", call("new_ui", {"text": "Model"}, number(360), number(220)), "ui")
    shown[0] = "models"
    chosen = callback("on_big", said("on_big", "row ", call(
        "table_cell", big, arg("on_big_id"), call("get_value", big, arg("on_big_id")), number(0))))
    rows = program.local("w_big", call("table", big, number(0), {"text": "x"}, chosen))
    program.add(op="function", **{"as": "big_row"}, result_type=5, intention="One row.", result_intention="Cells.",
                arguments=[{"as": "big_n", "type": 1, "intention": "Row."}],
                body=[{"op": "return", "value": concat(concat({"text": "item"}, call("format", arg("big_n"))),
                                                       concat({"text": "\t"}, call("format", {
                                                           "multiply": [arg("big_n"), arg("big_n")]})))}])
    program.add(op="function_value", **{"as": "big_source"}, function="big_row", type="source")
    sorting = callback("on_sort", said("on_sort", "sort ", call("format", call("get_sort", big, arg("on_sort_id")))))
    program.do(call("set_model", big, rows, {"text": "name\tsquare"}, number(100000), "big_source", sorting))
    program.do(call("draw", big))
    program.say(call("table_cell", big, rows, number(99999), number(1)))
    click(rows, add(call("bounds", big, rows, number(1)), number(4 + 24 + 12)))
    key("End")
    program.do(call("draw", big))
    for _ in range(2):
        left = call("bounds", big, rows, number(0))
        top = add(call("bounds", big, rows, number(1)), number(14))
        send(6, add(left, number(20)), top, number(1))
        send(7, add(left, number(20)), top, number(1))
    program.show(call("get_value", big, rows))
    program.do(call("set_text", big, rows, {"text": "n\n5"}))
    program.say(call("table_cell", big, rows, number(0), number(0)))
    program.do(call("close_ui", big))
    return program.finish(), list(ids)


def extras_client():
    """Spin box, split panes, a tooltip and the calendar library."""
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6), ("as_bytes", 3, 10),
                                    ("as_text", 3, 11), ("concat", 3, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for name in ("new_ui", "close_ui", "column", "label", "button", "get_text", "get_value", "set_value",
                 "draw", "handle", "bounds", "win", "get_focus", "save_picture", "spinbox", "split",
                 "pane", "set_tip"):
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST,
                    external_id=EXPORTS.index(name) + 1, **TYPED.get(name, {}))
    for external, name in enumerate(("calendar", "calendar_date", "calendar_show"), 1):
        program.add(op="library_function", **{"as": name}, manifest="out/compiled-data/calendar.library.json",
                    external_id=external,
                    **({"parameter_types_as": [None, None, None, "action"]} if name == "calendar" else {}))
    for external, name in ((1, "date_of_parts"), (8, "format_date")):
        program.add(op="library_function", **{"as": name}, manifest="out/compiled-data/dates.library.json",
                    external_id=external)
    for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                  (4, "post_event", {"parameter_types_as": [None, "event"]})):
        program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external, **typed)

    ui = program.local("screen", call("new_ui", {"text": "Extras"}, number(420), number(620)), "ui")

    add_send(program)

    def send(kind, x=number(0), y=number(0), button=number(0), key=""):
        program.do(call("send", ui, number(kind), x, y, button, {"text": key}))

    def bounds(id_, which):
        return call("bounds", ui, id_, number(which))

    def middle(id_, which):
        return add(bounds(id_, which), {"divide": [bounds(id_, which + 2), number(2)]})

    def click(id_):
        x, y = middle(id_, 0), middle(id_, 1)
        send(6, x, y, number(1))
        send(7, x, y, number(1))

    def key(name):
        send(2, key=name)

    def value(id_):
        program.show(call("get_value", ui, id_))

    def callback(name, label, shown):
        program.add(op="function", **{"as": name}, result_type=1, intention="React.", result_intention="0.",
                    arguments=[{"as": f"{name}_id", "type": 1, "intention": "Widget."}],
                    body=[{"op": "call_inferred", "as": f"{name}_said", "function": "output",
                           "arguments": [{"value": concat(concat({"text": label}, shown(arg(f"{name}_id"))),
                                                          {"text": "\n"})}]},
                          {"op": "return", "value": number(0)}])
        program.add(op="function_value", **{"as": f"{name}_value"}, function=name, type="action")
        return f"{name}_value"

    spun = callback("on_spin", "spin ", lambda id_: call("format", call("get_value", ui, id_)))
    picked = callback("on_day", "day ", lambda id_: call("format_date", call("calendar_date", ui, id_)))
    box = program.local("w_spin", call("spinbox", ui, number(0), number(-5), number(20), number(3), spun))
    wide = program.local("w_wide", call("split", ui, number(0), number(1), number(120)))
    left = program.local("w_a", call("pane", ui, wide, number(0)))
    right = program.local("w_b", call("pane", ui, wide, number(1)))
    inside = program.local("w_inside", call("label", ui, left, {"text": "Left"}))
    go = program.local("w_go", call("button", ui, right, {"text": "Go"}, spun))
    program.do(call("set_tip", ui, go, {"text": "Runs the search"}))
    tall = program.local("w_tall", call("split", ui, number(0), number(0), number(40)))
    top = program.local("w_top", call("pane", ui, tall, number(0)))
    program.do(call("label", ui, top, {"text": "Top"}))
    cal = program.local("w_cal", call("calendar", ui, number(0),
                                      call("date_of_parts", number(2026), number(3), number(15)), picked))
    program.do(call("draw", ui))

    # Spin box: arrows, wheel, then keys; a value past the end is held and runs nothing.
    arrow = add(add(bounds(box, 0), bounds(box, 2)), number(-10))
    for y in (add(bounds(box, 1), number(3)), add(add(bounds(box, 1), bounds(box, 3)), number(-3))):
        send(6, arrow, y, number(1))
        send(7, arrow, y, number(1))
    send(8, middle(box, 0), middle(box, 1), number(2))
    program.show(call("get_focus", ui))
    for name in ("End", "Right", "Home", "Up"):
        key(name)

    # Split panes: drag, keys, and the limits that keep both sides visible.
    program.say({"text": "split"})
    program.show(bounds(left, 2))
    y = middle(wide, 1)
    send(6, middle(wide, 0), y, number(1))
    send(5, add(bounds(left, 0), number(200)), y, number(1))
    send(7, add(bounds(left, 0), number(200)), y, number(1))
    program.do(call("draw", ui))
    program.show(bounds(left, 2))
    key("Left")
    program.do(call("draw", ui))
    program.show(bounds(left, 2))
    send(6, middle(wide, 0), y, number(1))
    send(5, number(2000), y, number(1))
    send(7, number(2000), y, number(1))
    program.do(call("draw", ui))
    program.show(bounds(right, 2))
    program.show(bounds(top, 3))
    click(tall)
    key("Down")
    program.do(call("draw", ui))
    program.show(bounds(top, 3))

    # Tooltip: hovering the button draws its text under it.
    program.do(call("save_picture", ui, {"text": "plain.png"}))
    send(5, middle(go, 0), middle(go, 1))
    program.do(call("draw", ui))
    program.do(call("save_picture", ui, {"text": "tip.png"}))
    program.show(add(bounds(go, 1), bounds(go, 3)))

    # Calendar: choose a day, turn the months, and show a date from the program.
    program.say({"text": "calendar"})
    title = add(cal, number(3))
    program.say(call("get_text", ui, title))
    program.say(call("get_text", ui, add(cal, number(20))))
    click(add(cal, number(39)))
    click(add(cal, number(4)))
    program.say(call("get_text", ui, title))
    program.say(call("format_date", call("calendar_date", ui, cal)))
    click(add(cal, number(2)))
    click(add(cal, number(2)))
    program.say(call("get_text", ui, title))
    program.do(call("calendar_show", ui, cal, call("date_of_parts", number(2027), number(1), number(1))))
    program.say(call("get_text", ui, title))
    program.do(call("draw", ui))
    program.do(call("save_picture", ui, {"text": "extras.png"}))
    program.do(call("close_ui", ui))
    return program.finish()


def drag_client():
    """Drag and drop, pointer input on a canvas and the rich text library."""
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6), ("as_bytes", 3, 10),
                                    ("as_text", 3, 11), ("concat", 3, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for name in ("new_ui", "close_ui", "label", "listbox", "canvas", "get_value", "draw", "handle", "bounds",
                 "win", "save_picture", "set_draggable", "set_drop", "drop_text", "drop_info", "set_pointer",
                 "pointer"):
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST,
                    external_id=EXPORTS.index(name) + 1, **TYPED.get(name, {}))
    for external, name in enumerate(("richtext", "richtext_set", "richtext_link"), 1):
        program.add(op="library_function", **{"as": name}, manifest="out/compiled-data/richtext.library.json",
                    external_id=external,
                    **({"parameter_types_as": [None, None, None, "action"]} if name == "richtext" else {}))
    for external, name, typed in ((3, "next_event", {"result_type_as": "event"}),
                                  (4, "post_event", {"parameter_types_as": [None, "event"]})):
        program.add(op="library_function", **{"as": name}, manifest=GRAPHICS, external_id=external, **typed)

    ui = program.local("screen", call("new_ui", {"text": "Drag"}, number(420), number(640)), "ui")
    add_send(program)

    def send(kind, x=number(0), y=number(0), button=number(0), key=""):
        program.do(call("send", ui, number(kind), x, y, button, {"text": key}))

    def bounds(id_, which):
        return call("bounds", ui, id_, number(which))

    def middle(id_, which):
        return add(bounds(id_, which), {"divide": [bounds(id_, which + 2), number(2)]})

    def shown(text):
        return {"call": "output", "args": [concat(text, {"text": "\n"})]}

    def callback(name, parts):
        body = []
        for index, part in enumerate(parts(arg(f"{name}_id"))):
            body.append({"op": "call_inferred", "as": f"{name}_{index}", "function": "output",
                         "arguments": [{"value": concat(part, {"text": "\n"})}]})
        program.add(op="function", **{"as": name}, result_type=1, intention="React.", result_intention="0.",
                    arguments=[{"as": f"{name}_id", "type": 1, "intention": "Widget."}],
                    body=body + [{"op": "return", "value": number(0)}])
        program.add(op="function_value", **{"as": f"{name}_value"}, function=name, type="action")
        return f"{name}_value"

    dropped = callback("on_drop", lambda id_: [call("drop_text", ui)] + [
        call("format", call("drop_info", ui, number(which))) for which in range(3)])
    pointed = callback("on_point", lambda id_: [
        call("format", call("pointer", ui, number(which))) for which in (2, 3)])
    linked = callback("on_link", lambda id_: [call("richtext_link", ui, id_)])
    ignored = callback("on_pick", lambda id_: [])

    program.main(op="list", **{"as": "words_new"}, do="new", type="words", args=[])
    words = program.local("w_words", "words_new", "words")
    for index, word in enumerate(("red", "green", "blue")):
        program.main(op="list", **{"as": f"push{index}"}, do="push", type="words",
                     args=[words, {"text": word}])
    source = program.local("w_source", call("listbox", ui, number(0), words, ignored))
    program.do(call("set_draggable", ui, source, number(1)))
    target = program.local("w_target", call("label", ui, number(0), {"text": "Drop here"}))
    program.do(call("set_drop", ui, target, dropped))
    area = program.local("w_area", call("canvas", ui, number(0), ignored))
    program.do(call("set_pointer", ui, area, pointed))
    rich = program.local("w_rich", call("richtext", ui, number(0), {"text": "".join(
        ["[here](page:two) start\n# Title\n## Part\n- a **bold** `code` [more](page:more)\n"]
        + ["- one more line of text that is long enough to be wrapped in the narrow window\n"] * 20)}, linked))
    program.do(call("draw", ui))

    def row(index):
        return add(bounds(source, 1), number(14 + 20 * index))

    def drag(from_y, to_x, to_y):
        send(6, middle(source, 0), from_y, number(1))
        send(5, to_x, to_y, number(1))
        send(7, to_x, to_y, number(1))

    program.say({"text": "drag"})
    drag(row(1), middle(target, 0), middle(target, 1))
    # A click, and a drop outside every target, deliver nothing.
    drag(row(0), middle(source, 0), row(0))
    drag(row(0), middle(area, 0), middle(area, 1))
    program.say({"text": "file"})
    send(10, middle(target, 0), middle(target, 1), key="/tmp/a.csv")
    send(10, middle(area, 0), middle(area, 1), key="/tmp/b.csv")

    program.say({"text": "pointer"})
    send(6, middle(area, 0), middle(area, 1), number(1))
    send(7, middle(area, 0), middle(area, 1), number(1))
    send(8, middle(area, 0), middle(area, 1), number(-2))

    program.say({"text": "rich"})
    first_x, first_y = add(bounds(rich, 0), number(14)), add(bounds(rich, 1), number(14))
    program.do(call("save_picture", ui, {"text": "rich.png"}))
    send(6, first_x, first_y, number(1))
    send(7, first_x, first_y, number(1))
    send(8, middle(rich, 0), middle(rich, 1), number(-2))
    program.show(call("get_value", ui, rich))
    send(8, middle(rich, 0), middle(rich, 1), number(-100))
    program.do(call("draw", ui))
    program.show(call("get_value", ui, rich))
    program.do(call("save_picture", ui, {"text": "scrolled.png"}))
    send(8, middle(rich, 0), middle(rich, 1), number(100))
    program.show(call("get_value", ui, rich))
    program.do(call("richtext_set", ui, rich, {"text": "Short."}))
    send(8, middle(rich, 0), middle(rich, 1), number(-3))
    program.show(call("get_value", ui, rich))
    program.show(bounds(rich, 3))
    program.do(call("close_ui", ui))
    return program.finish()


def selection_client():
    """A list box and a table with several selected rows, and a status line."""
    program = Program()
    for name, library, external in (("output", 84, 3), ("format", 84, 6)):
        program.add(op="standard_function", **{"as": name}, library_id=library, external_id=external)
    for name, external in (("new_ui", 1), ("listbox", 10), ("get_text", 11), ("set_text", 12),
                           ("get_value", 13), ("handle", 20), ("draw", 19), ("bounds", 23), ("win", 25),
                           ("save_picture", 28), ("table", 36), ("sort_table", 38), ("set_multi", 78),
                           ("is_selected", 79), ("select_range", 80), ("status", 81)):
        typed = {"table": {"parameter_types_as": [None, None, None, "action"]}}.get(name, TYPED.get(name, {}))
        program.add(op="library_function", **{"as": name}, manifest=MANIFEST, external_id=external, **typed)
    program.add(op="library_function", **{"as": "next_event"}, manifest=GRAPHICS, external_id=3,
                result_type_as="event")
    program.add(op="library_function", **{"as": "post_event"}, manifest=GRAPHICS, external_id=4,
                parameter_types_as=[None, "event"])
    add_send(program)
    program.add(op="function", **{"as": "act"}, result_type=1, intention="React.", result_intention="0.",
                arguments=[{"as": "act_id", "type": 1, "intention": "Widget."}],
                body=[{"op": "call_inferred", "as": "act_said", "function": "output",
                       "arguments": [{"value": {"text": "act "}}]},
                      {"op": "return", "value": number(0)}])
    program.add(op="function_value", **{"as": "act_value"}, function="act", type="action")
    program.add(op="function", **{"as": "marks"}, result_type=1, intention="Say the selected rows.",
                result_intention="0.",
                arguments=[{"as": "m_u", "type": "ui", "intention": "User interface."},
                           {"as": "m_i", "type": 1, "intention": "Widget."},
                           {"as": "m_n", "type": 1, "intention": "Rows."}],
                body=[{"op": "local", "as": "m_k", "type": 1, "initial": number(0), "intention": "Row."},
                      {"op": "while", "condition": {"less": [var("m_k"), arg("m_n")]}, "body": [
                          {"op": "call_inferred", "as": "m_said", "function": "output", "arguments": [
                              {"value": {"call": "format", "args": [
                                  call("is_selected", arg("m_u"), arg("m_i"), var("m_k"))]}}]},
                          {"op": "assign", "variable": "m_k", "value": add(var("m_k"), number(1))}]},
                      {"op": "call_inferred", "as": "m_end", "function": "output",
                       "arguments": [{"value": {"text": "\n"}}]},
                      {"op": "return", "value": number(0)}])

    def words_of(name, *values):
        program.main(op="list", **{"as": f"{name}_new"}, do="new", type="words", args=[])
        made = program.local(name, f"{name}_new", "words")
        for index, value in enumerate(values):
            program.main(op="list", **{"as": f"{name}{index}"}, do="push", type="words",
                         args=[made, {"text": value}])
        return made

    ui = program.local("screen", call("new_ui", {"text": "Pick"}, number(300), number(420)), "ui")
    rows = words_of("w_rows", "a", "b", "c", "d", "e")
    box = program.local("box", call("listbox", ui, number(0), rows, "act_value"))
    grid = program.local("grid", call("table", ui, number(0), {"text": "N\n5\n3\n4\n1\n2"}, "act_value"))
    bar = program.local("bar", call("status", ui, number(0), {"text": "ready"}))
    program.do(call("set_multi", ui, box, number(1)))
    program.do(call("set_multi", ui, grid, number(1)))
    program.do(call("draw", ui))

    def send(kind, x=number(0), y=number(0), button=number(0), key=""):
        program.do(call("send", ui, number(kind), x, y, button, {"text": key}))

    def click(id_, row, header=0):
        x = add(call("bounds", ui, id_, number(0)), number(20))
        y = add(call("bounds", ui, id_, number(1)), number(4 + header + 24 * row + 12))
        send(6, x, y, number(1))
        send(7, x, y, number(1))

    def said(id_=box):
        program.say({"text": ""})
        program.do(call("marks", ui, id_, number(5)))

    click(box, 1)
    said()
    send(2, key="Left Ctrl")
    click(box, 3)
    send(3, key="Left Ctrl")
    said()
    send(2, key="Left Shift")
    send(2, key="Down")
    send(3, key="Left Shift")
    said()
    send(2, key="Up")
    said()
    send(2, key="A", button=number(2))
    said()
    program.do(call("select_range", ui, box, number(1), number(3), number(0)))
    said()

    click(grid, 0, 24)
    send(2, key="Left Shift")
    click(grid, 1, 24)
    send(3, key="Left Shift")
    said(grid)
    program.do(call("sort_table", ui, grid, number(0), number(0)))
    said(grid)
    program.say(call("format", call("get_value", ui, grid)))
    program.do(call("set_multi", ui, grid, number(0)))
    said(grid)
    program.do(call("set_text", ui, bar, {"text": "2 rows"}))
    program.say(call("get_text", ui, bar))
    program.do(call("save_picture", ui, {"text": "pick.png"}))
    return program.finish()


@unittest.skipUnless(os.environ.get("GUBID_REQUIRE_SDL") or (CC and AR and sdl_works()),
                     "C toolchain and SDL 3.4 required")
class WidgetsLibraryTests(unittest.TestCase):
    def test_several_selected_rows_and_status_line(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            workspace.gubid("store-init", "widgets")
            workspace.apply("widgets", committed("widgets"))
            workspace.gubid("library-build", "widgets", "--name", "widgets", "--output", "out",
                            "--library", GRAPHICS)
            workspace.gubid("store-init", "app")
            workspace.apply("app", selection_client())
            said = " ".join(workspace.run_program("app", [MANIFEST, GRAPHICS]).split())
            # List box: click, Ctrl+click, Shift+Down, Up, Ctrl+A, unselect a range.
            # Table: Shift+click rows 5 and 3, which stay selected when sorted to rows 5 and 3.
            self.assertEqual(said, "act 01000 act 01010 act 00011 act 00010 act 11111 10001 "
                                   "act act 11000 00101 2 00100 2 rows")
            if os.environ.get("GUBID_SHOTS"):
                Path(os.environ["GUBID_SHOTS"], "pick.png").write_bytes(
                    Path(directory, "pick.png").read_bytes())

    def test_group_scroll_area_and_image(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            workspace.gubid("store-init", "widgets")
            workspace.apply("widgets", committed("widgets"))
            workspace.gubid("library-build", "widgets", "--name", "widgets", "--output", "out",
                            "--library", GRAPHICS)
            batch, _ = panel_client()
            workspace.gubid("store-init", "app")
            workspace.apply("app", batch)
            lines = workspace.run_program("app", [MANIFEST, GRAPHICS]).splitlines()
            sizes, lines = lines[:lines.index("clicks")], lines[lines.index("clicks") + 1:]
            width, height, wider, top, tall, box, first, last = map(int, sizes)
            self.assertEqual((height, wider), (30, 20))
            self.assertGreater(width, 40)
            self.assertGreater(box, tall)
            self.assertGreater(last, top + tall)
            clicked, lines = lines[:lines.index("wheel")], lines[lines.index("wheel") + 1:]
            self.assertEqual(len(clicked), 1)
            scrolled, revealed = int(lines[0]), int(lines[1])
            self.assertEqual(scrolled, first - 120)
            self.assertLessEqual(revealed, top + tall)
            self.assertGreaterEqual(revealed, top)
            self.assertEqual(lines[lines.index("clicks") + 1:], [str(int(clicked[0]) + 11)])
            before = png_pixels(Path(directory, "before.png"))
            after = png_pixels(Path(directory, "after.png"))
            self.assertNotEqual(before[top:top + tall], after[top:top + tall])
            # Scrolled buttons are not drawn outside the scroll area.
            self.assertEqual(before[top + tall:], after[top + tall:])
            if os.environ.get("GUBID_SHOTS"):
                Path(os.environ["GUBID_SHOTS"], "panel.png").write_bytes(
                    Path(directory, "before.png").read_bytes())

    def test_drag_pointer_and_rich_text(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            for name, needed in (("widgets", [GRAPHICS]), ("richtext", [MANIFEST, GRAPHICS])):
                workspace.gubid("store-init", name)
                workspace.apply(name, committed(name))
                workspace.gubid("library-build", name, "--name", name, "--output", "out",
                                *[part for manifest in needed for part in ("--library", manifest)])
            workspace.gubid("store-init", "app")
            workspace.apply("app", drag_client())
            lines = workspace.run_program("app", [
                MANIFEST, GRAPHICS, "out/compiled-data/richtext.library.json"]).splitlines()
            self.assertEqual(lines[:lines.index("file")], ["drag", "green", lines[2], "1", "-1"])
            files = lines[lines.index("file") + 1:lines.index("pointer")]
            self.assertEqual(files[0], "/tmp/a.csv")
            self.assertEqual(files[1:], ["0", "-1", "-1"])
            self.assertEqual(lines[lines.index("pointer") + 1:lines.index("rich")], ["1", "0", "0", "-2"])
            link, wheel, end, back, short, height = lines[lines.index("rich") + 1:]
            self.assertEqual(link, "page:two")
            self.assertEqual(int(wheel), 80)
            self.assertGreater(int(end), 100)
            self.assertEqual((back, short), ("0", "0"))
            self.assertGreater(int(height), 100)
            self.assertNotEqual(png_pixels(Path(directory, "rich.png")),
                                png_pixels(Path(directory, "scrolled.png")))
            if os.environ.get("GUBID_SHOTS"):
                for name in ("rich", "scrolled"):
                    Path(os.environ["GUBID_SHOTS"], f"{name}.png").write_bytes(
                        Path(directory, f"{name}.png").read_bytes())

    def test_spin_split_tip_and_calendar(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            for name, needed in (("widgets", [GRAPHICS]), ("dates", []),
                                 ("calendar", [MANIFEST, "out/compiled-data/dates.library.json"])):
                workspace.gubid("store-init", name)
                workspace.apply(name, committed(name))
                workspace.gubid("library-build", name, "--name", name, "--output", "out",
                                *[part for manifest in needed for part in ("--library", manifest)])
            workspace.gubid("store-init", "app")
            workspace.apply("app", extras_client())
            lines = workspace.run_program("app", [
                MANIFEST, GRAPHICS, "out/compiled-data/dates.library.json",
                "out/compiled-data/calendar.library.json"]).splitlines()
            lines, calendar = lines[:lines.index("calendar")], lines[lines.index("calendar") + 1:]
            lines, split = lines[:lines.index("split")], lines[lines.index("split") + 1:]
            self.assertEqual(lines, ["spin 4", "spin 3", "spin 5", "1", "spin 20", "spin -5", "spin -4"])
            first, dragged, nudged, narrow, short, taller, tip_y = map(int, split)
            self.assertEqual(first, 120)
            self.assertGreater(dragged, 180)
            self.assertEqual(nudged, dragged - 10)
            self.assertGreater(narrow, 0)
            self.assertEqual(taller, short + 10)
            plain = png_pixels(Path(directory, "plain.png"))
            tipped = png_pixels(Path(directory, "tip.png"))
            self.assertNotEqual(plain[tip_y + 8:tip_y + 30], tipped[tip_y + 8:tip_y + 30])
            self.assertEqual(calendar, ["March 2026", "1", "day 2026-03-20", "April 2026", "2026-03-20",
                                        "February 2026", "January 2027"])
            if os.environ.get("GUBID_SHOTS"):
                for name in ("tip", "extras"):
                    Path(os.environ["GUBID_SHOTS"], f"{name}.png").write_bytes(
                        Path(directory, f"{name}.png").read_bytes())

    def test_dock_panels_tabs_resize_move_and_close(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            workspace.gubid("store-init", "widgets")
            workspace.apply("widgets", committed("widgets"))
            workspace.gubid("library-build", "widgets", "--name", "widgets", "--output", "out",
                            "--library", GRAPHICS)
            workspace.gubid("store-init", "app")
            workspace.apply("app", DOCK_CLIENT)
            lines = workspace.run_program("app", [MANIFEST, GRAPHICS]).splitlines()
            self.assertEqual(lines, [
                # The window has a 600x400 dock: 150 wide on the left, 100 high at the bottom.
                "dock 12 12", "dock 576 376", "files 12 12", "files 150 276",
                "output 12 288", "output 576 100", "editor 162 12", "editor 426 276", "ids 3 5",
                # The last panel added to a side shows; its title bar picks the other one.
                "hit 5 0", "hit 3 0",
                # Dragging the inner edge 60 pixels widens the side; dragging a title moves a panel.
                "wider 12 12", "wider 210 276", "moved 1 0", "output 368 12", "output 220 376",
                # The close button hides a panel until move_panel opens it again on a side.
                "closed -1 0", "editor 222 12", "editor 366 376", "opened 2 0",
                "output 12 12", "output 576 160",
                # Hiding the shown panel brings the other one back.
                "hit 3 0", "after -1 0"])

    def test_tabs_that_do_not_fit_scroll(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            workspace.gubid("store-init", "widgets")
            workspace.apply("widgets", committed("widgets"))
            workspace.gubid("library-build", "widgets", "--name", "widgets", "--output", "out",
                            "--library", GRAPHICS)
            workspace.gubid("store-init", "app")
            workspace.apply("app", TABS_CLIENT)
            values = list(map(int, workspace.run_program("app", [MANIFEST, GRAPHICS]).split()))
            first, arrow, arrow_again, scrolled, shown_end = values[:5]
            self.assertEqual((first, arrow, arrow_again), (0, 0, 0))  # Arrows do not choose.
            self.assertEqual(scrolled, 2)  # Two arrows: the third title comes first.
            self.assertGreater(shown_end, 2)  # Choosing the last page scrolls to it.
            self.assertEqual(values[5:-1], [shown_end] * 6)  # Arrows back do not choose.
            self.assertEqual(values[-1], 0)

    def test_layout_input_and_callbacks(self):
        environment = {"CPATH": os.pathsep.join(filter(None, [str(ROOT / "libraries"),
                                                               os.environ.get("CPATH")])),
                       "SDL_VIDEO_DRIVER": "dummy", "SDL_RENDER_DRIVER": "software"}
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(os.environ, environment):
            workspace = Workspace(directory, build_gubid(Path(directory, "tool"), cc=CC, ar=AR))
            workspace.library("graphics", committed("graphics"))
            workspace.gubid("store-init", "widgets")
            workspace.apply("widgets", committed("widgets"))
            workspace.gubid("library-build", "widgets", "--name", "widgets", "--output", "out",
                            "--library", GRAPHICS)
            batch, names = client()
            workspace.gubid("store-init", "app")
            workspace.apply("app", batch)
            output = workspace.run_program("app", [MANIFEST, GRAPHICS])
            lines = output.splitlines()
            lines, choices = lines[:lines.index("choices")], lines[lines.index("choices") + 1:]
            choices, editing = choices[:choices.index("editing")], choices[choices.index("editing") + 1:]
            editing, noting = editing[:editing.index("area")], editing[editing.index("area") + 1:]
            noting, menus = noting[:noting.index("menus")], noting[noting.index("menus") + 1:]
            menus, tables = menus[:menus.index("tables")], menus[menus.index("tables") + 1:]
            tables, trees = tables[:tables.index("trees")], tables[tables.index("trees") + 1:]
            trees, cells = trees[:trees.index("cells")], trees[trees.index("cells") + 1:]
            cells, ranges = cells[:cells.index("ranges")], cells[cells.index("ranges") + 1:]
            ranges, model = ranges[:ranges.index("model")], ranges[ranges.index("model") + 1:]
            # Rows of a model table are made when asked for; a title click only stores the sort and runs
            # the sort action, and set_text gives the table its own rows again.
            self.assertEqual(model, ["9999800001", "row item0", "row item99999", "sort 1", "sort -1", "-1", "5"])
            # Keys move the slider within -10..10 and only changes run its action; set_value does not.
            # Right on the tabs shows page Two (its button then has a width and takes focus).
            self.assertEqual(ranges[:10], [
                "40", "100", "2", "slid 1", "slid 10", "slid -10", "slid -8", "slid 10", "slid -10", "3"])
            self.assertEqual(ranges[10:12] + ranges[13:], ["4", "tab 1", "8", "tab 0", "1"])
            self.assertGreater(int(ranges[12]), 0)
            accent = png_pixels(Path(directory, "ranges.png"))
            self.assertGreater(sum(row.count(0x2563EB) for row in accent), 1000)
            # A click selects (focus 1, the table) and a second one edits (2, the editor). Escape keeps 5,
            # typing starts an edit, set_cell pads short rows, and replaced data drops the edit.
            self.assertEqual(cells, [
                "row fig", "1", "2", "edit 0 Fig", "row kiwi", "1", "5", "edit 1 8", "row Fig", "edit 1 ",
                "name\tqty", "Fig\t", "kiwi\t8", "pear\ta b", "", "row kiwi", "edit 1 9", "row pear", "1",
                "1", "1"])
            editor = png_pixels(Path(directory, "cell.png"))
            self.assertGreater(sum(row.count(14542062) for row in editor), 100)
            # Down chooses the first row; Right and Left open, move or close; Space opens Apple.
            self.assertEqual(trees, [
                "node Fruit", "0", "node Apple", "1", "node Cox", "2", "node Apple", "1",
                "1", "node Fruit", "0", "0", "0", "2", "0", "-1", "node solo", "-1"])
            self.assertEqual(tables, [
                "Pear apple fig kiwi Banana", "fig apple Pear Banana kiwi", "Banana Pear apple fig kiwi",
                "row Pear", "Banana Pear apple fig kiwi", "1", "kiwi fig apple Pear Banana", "3",
                "row Banana", "row kiwi", "fig apple Pear Banana kiwi", "2 1", "-1", "z b", "row 30", "row 23"])
            corners = {name: png_pixels(Path(directory, f"{name}.png"))[1][1]
                       for name in ("table", "colored", "colored_dark", "restored")}
            self.assertEqual(corners["colored"], 0x123456)
            self.assertNotEqual(corners["colored_dark"], 0x123456)
            self.assertEqual(corners["restored"], corners["table"])
            # Rows chosen by pointer (again too), the bar followed by the pointer, the keyboard past a
            # separator and from menu to menu, then shortcuts. The field (4) keeps the keys; in the
            # dialog only its field (6) and button (7) take them, and closing gives them back.
            self.assertEqual(menus, [
                "file 0", "file 0", "edit 1", "file 3", "edit 0", "edit 0", "file 1", "edit 1", "file 3",
                "4", "6", "6", "7", "6", "in", "4", "closed", "4"])
            # The dialog dims the window around its panel; the menu shows below its title.
            shade, panel = png_pixels(Path(directory, "dialog.png")), png_pixels(Path(directory, "menu.png"))
            self.assertLess(shade[290][5] & 255, 180)
            self.assertEqual(len(panel), 300)
            # Typing, Enter, moving by lines, deleting and pasting; then thirty short lines moved through
            # by keys, wheel and scroll bar, and a paragraph wrapped into several lines.
            self.assertEqual(noting, [
                "changed", "changed", "changed", "ab", "cdef", "7", "2", "7", "3", "7",
                "changed", "ab", "changed", "ab", "x\ty", "60", "52", "0", "6", "52", "16", "17"])
            # Cutting nothing left the clipboard (a text of two lines) as it was.
            self.assertEqual(editing, [
                "hello", "hello worldhello", "x", "xa b c", "xa b", "xa b", "a\tb", "c", "", "", "xa b",
                "<xa b>@", "abcdef", "z", "new!"])
            # The selected text is drawn on the color of pressed controls.
            selected = png_pixels(Path(directory, "selected.png"))
            self.assertGreater(sum(row.count(14542062) for row in selected), 200)
            self.assertEqual(choices, [
                "size 2", "0", "3", "combo 2", "combo 4", "4", "combo 2", "2", "combo 5", "combo 0",
                "combo 1", "4", "1", "0", "size 2", "1"])
            popup = png_pixels(Path(directory, "popup.png"))
            self.assertEqual((len(popup[0]), len(popup)), (360, 200))
            cramped = [tuple(map(int, lines[at:at + 4])) for at in range(len(lines) - 24, len(lines), 4)]
            lines = lines[:-24]
            for x, y, width, height in cramped:
                self.assertTrue(width > 0 and height > 0 and x + width <= 360 and y + height <= 120, cramped)
            for left, right in zip(cramped[:4], cramped[1:5]):
                self.assertLessEqual(left[0] + left[2], right[0], cramped)
            self.assertEqual(cramped[4][2], 63, "the button keeps its natural width")
            count = len(names) * 4
            bounds = {name: tuple(map(int, lines[at * 4:at * 4 + 4])) for at, name in enumerate(names)}
            status, name, greet, row, dark, listed, _, bye = (bounds[key] for key in names)
            # Widgets stack from top to bottom, inside the window, without overlapping.
            stacked = (status, name, greet, row, listed, bye)
            for above, below in zip(stacked, stacked[1:]):
                self.assertLessEqual(above[1] + above[3], below[1], (above, below))
            for x, y, width, height in bounds.values():
                self.assertTrue(x >= 0 and y >= 0 and x + width <= 360 and y + height <= 380,
                                (x, y, width, height))
            self.assertTrue(row[0] <= dark[0] and row[1] <= dark[1] and dark[1] + dark[3] <= row[1] + row[3])
            self.assertEqual(name[0], greet[0])
            self.assertEqual(name[2], bye[2], "fields and buttons fill the width of a column")

            rest = lines[count:]
            identifiers = {key: index for index, key in enumerate(names, 1)}
            self.assertEqual(rest[:-3], [
                str(identifiers["name"]), "Bo-b", "name Bo-b", "greet", "Hello Bo-b",
                "dark 1", "1", "dark 0",
                "pick 1", "pick 2", "pick 6", "6", "pick 0",
                str(identifiers["bye"]), str(identifiers["list"]), str(identifiers["extra"])])
            # The hidden label gives its room to the field; a click on Quit ends the interface.
            self.assertLess(int(rest[-3]), name[1])
            self.assertEqual(rest[-2:], ["quit", "0"])

            light = png_pixels(Path(directory, "light.png"))
            dark_rows = png_pixels(Path(directory, "dark.png"))
            self.assertEqual((len(light[0]), len(light)), (360, 380))
            self.assertGreater(light[1][1] & 255, 200)
            self.assertLess(dark_rows[1][1] & 255, 80)

            workspace.gubid("store-init", "notes")
            workspace.apply("notes", committed("notes"))
            workspace.gubid("build", "notes", "--name", "notes", "--output", "out",
                            "--library", MANIFEST, "--library", GRAPHICS)
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem == "notes" and p.suffix in ("", ".exe"))
            subprocess.run([executable, "--shot", "notes.png"], cwd=directory, check=True, timeout=60)
            self.assertEqual(len(png_pixels(Path(directory, "notes.png"))[0]), 420)

            # The CSV viewer: a file is read into the table, or the sample is shown without one.
            for name in ("text", "table"):
                workspace.library(name, committed(name))
            workspace.gubid("store-init", "table_view")
            workspace.apply("table_view", committed("table_view"))
            workspace.gubid("build", "table_view", "--name", "table_view", "--output", "out", "--library", MANIFEST,
                            "--library", GRAPHICS, "--library", "out/compiled-data/text.library.json",
                            "--library", "out/compiled-data/table.library.json")
            executable = next(p for p in Path(directory, "out", "test-versions").iterdir()
                              if p.stem == "table_view" and p.suffix in ("", ".exe"))
            Path(directory, "data.csv").write_text("name;qty\nnut;4\nbolt;12\n", encoding="utf-8")
            pictures = []
            for arguments in (["--shot", "sample.png"], ["data.csv", "--shot", "file.png"]):
                subprocess.run([executable, *arguments], cwd=directory, check=True, timeout=60)
                pictures.append(png_pixels(Path(directory, arguments[-1])))
            self.assertEqual(len(pictures[0][0]), 520)
            self.assertNotEqual(pictures[0], pictures[1])


if __name__ == "__main__":
    unittest.main()
