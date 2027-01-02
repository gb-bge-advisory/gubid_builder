# Graphics library

The user's goal (2026-12-31): a graphic library as wide and complex as Qt, free
to use and to distribute. The user decided (2026-12-31): our own toolkit, as
below; one own modern, themeable look, identical on every system; external C
libraries such as SDL3 are acceptable as long as they are free to use.

## Architecture

The toolkit is written in GUBID: widgets, layouts, styles, events, models and
views. Under it sits a small C layer that only opens windows, reads input, and
draws shapes, images and text:

- [SDL3](https://libsdl.org) (zlib licence) for windows, input and 2D
  drawing. It runs on Linux, Windows, macOS and WebAssembly, which covers
  mandatory requirement 4.
- A permissively licensed font rasterizer (stb_truetype, public domain, or
  FreeType, FTL licence) for text.

Why not bind Qt or GTK: both are LGPL, which adds duties to every program that
ships them, their APIs are C++ or GObject (much glue through our C bindings,
which have no callbacks), and widgets would not be GUBID code that an AI can
read and change with the GUBID tools. Writing the toolkit is far more work; it
is also the best test of GUBID on a large program.

The Tcl/Tk window library (`libraries/window.gub`) stays for simple windows.

## Language and toolkit prerequisites

| Need | For | State |
|---|---|---|
| Function values in library signatures | signals and callbacks | done |
| Events returned by the C layer as values, not C callbacks | input loop | done |
| Records and lists across libraries | widget trees, models | done |
| Variants across libraries | event types | not supported |
| Fast `import` and `build` of large programs | a toolkit much larger than the compiler | first speed-up done: 23 s and 14 s for the compiler program |

## Stages

1. A window, a drawing canvas (rectangles, lines, images, text) and the event
   loop, on the three desktop systems and in CI with a virtual display.
2. Core widgets (label, button, text field, check box, list) with box and grid
   layouts, focus and keyboard use.
3. Application structure: menus, toolbars, dialogs, styles.
4. Model/view tables and trees, scrolling, rich text, clipboard, drag and drop.
5. Charts, 2D graphics scene, animations; printing and accessibility.
6. WebAssembly.

Each stage is usable on its own and ends with a fresh-agent trial.

Stage 1 is built: [libraries/graphics.gub](../libraries/graphics.gub) on
`libraries/gubid_gfx.h` (SDL3 3.4 or newer), checked without a screen in CI on
Linux, Windows and macOS. Its fresh-agent trial (a bar chart viewer) passed.
Text uses an embedded subset of Inter, drawn by stb_truetype.

Stage 2 is built, and menus and dialogs of stage 3:
[libraries/widgets.gub](../libraries/widgets.gub) (label, button, field, check
box, radio button, list box, drop-down list, multi-line text area, progress bar,
slider, spin box, tabs, split panes and tooltips; row, column
and grid layouts; focus, keyboard, mouse; selection and clipboard; draggable
scroll bars; light and dark themes; menu bars with shortcuts; modal dialogs) and
the demo [applications/notes.gub](../applications/notes.gub). Callbacks are
GUBID function values, usually closures over the window. A toolbar is a row of
icon buttons (`tool`), and a status bar is a `status` line. Lists and tables may
select several rows (`set_multi`). Ready-made message, input and color dialogs are in
[libraries/dialogs.gub](../libraries/dialogs.gub). A program may replace any color of both themes (`set_color`); a style
file or per-widget styles are not built.

Stage 4 has started with a table view that sorts by its titles and edits its
cells ([applications/table_view.gub](../applications/table_view.gub)) and a
tree view; a file dialog ([libraries/picker.gub](../libraries/picker.gub), with
[libraries/files.gub](../libraries/files.gub) under it) and a calendar
([libraries/calendar.gub](../libraries/calendar.gub)), drag and drop (rows of
lists, and files from the desktop) and a rich text view with links
([libraries/richtext.gub](../libraries/richtext.gub)). Tables can ask the
program for only the rows they show (model/view);
[applications/explorer.gub](../applications/explorer.gub) explores CSV files
of 100,000 rows this way. Group boxes, scroll areas, images, dock panels and
anti-aliased vector paths (with gradients) are built too. Paths, including
text turned into paths, can be moved, scaled and rotated, and images can be
drawn turned; the showcase's Transforms page animates this.

3D (graphics functions 52-62) runs on the SDL3 GPU interface: Direct3D 12 on
Windows, Vulkan on Linux, Metal on macOS, with one fixed lit and textured shader
that ships precompiled (`libraries/shaders/mesh.hlsl`, rebuilt by
`scripts/build_shaders.py`). A scene is rendered off screen and drawn into the
window, so 2D and 3D mix. The `three` library
([libraries/three.gub](../libraries/three.gub), ID 7223) makes boxes, floors,
balls, cylinders and loads `.obj` files. Not yet: programs' own shaders,
shadows, materials from `.mtl` files and animation of skeletons.
[applications/viewer3d.gub](../applications/viewer3d.gub) shows it; on Windows
run `Windows-Validation\20270101-try-3d\validate.ps1`.

Stage 5 has started with bar, line and pie charts
([libraries/charts.gub](../libraries/charts.gub), ID 7214) and a `canvas`
widget for a program's own drawing
([applications/chart.gub](../applications/chart.gub)) and a 2D scene of items
that can be clicked, dragged and animated
([libraries/scene.gub](../libraries/scene.gub), ID 7219, on the timers of
`widgets`). Printing goes through PDF files
([libraries/pdf.gub](../libraries/pdf.gub), ID 7221), which the system viewer
can print; accessibility is not built.

To see the demo on Windows, run
`Windows-Validation\20261231-try-widgets\validate.ps1` from the project folder,
or `Windows-Validation\20270101-try-showcase\validate.ps1` to try every widget
([applications/showcase.gub](../applications/showcase.gub)).
It needs the MSYS2 UCRT64 compiler, downloads SDL3 into `build\sdl3` when the
compiler has none, opens the window and writes your answers to
`autopilot_piloting\`.
