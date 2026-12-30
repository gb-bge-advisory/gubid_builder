"""Generate the `gubid` program written in GUBID and store it as gubid/data/tools/gubid.json.

The program is one executable with sub-commands. It joins the compiler
(`generate_compiler.py`), the inspector (`generate_inspector.py`) and the editor
(`generate_editor.py`), and is authored with graph-apply operations.
"""

from pathlib import Path
import tempfile

from gubid.database import initialize
from gubid.helper import apply_batch
from gubid.interchange import export_json
from gubid.native_build import TOOL_LIBRARIES, _build_catalog_libraries
from gubid.stdlib import ROOT
from scripts.generate_compiler import COMPILER_IMPORTED, COMPILER_STANDARD, compiler_functions
from scripts.generate_editor import IMPORTED as EDITOR_IMPORTED, STANDARD as EDITOR_STANDARD, editor_functions
from scripts.generate_inspector import BYTES, INT, Program, call, i, inspector_functions, shared_functions, t
from scripts.generate_json import json_functions
from scripts.generate_graph_apply import graph_apply_functions
from scripts.graph_apply_common import IMPORTED as APPLY_IMPORTED, STANDARD as APPLY_STANDARD
from scripts.generate_views import VIEW_IMPORTED, VIEW_STANDARD, views_functions
from scripts.generate_linking import linking_functions
from scripts.generate_library_build import library_build_functions
from scripts.generate_interchange import INTERCHANGE_IMPORTED, interchange_functions
from scripts.generate_testing import TESTING_STANDARD, testing_functions

OUTPUT = ROOT.parent / "tools" / "gubid.json"
STANDARD = {**COMPILER_STANDARD, **EDITOR_STANDARD, **APPLY_STANDARD, **VIEW_STANDARD, **TESTING_STANDARD}
IMPORTED = {**COMPILER_IMPORTED, **EDITOR_IMPORTED, **APPLY_IMPORTED, **VIEW_IMPORTED, **INTERCHANGE_IMPORTED}
COMMANDS = (("store-init", "store_init_command"), ("check", "check_command"), ("compile", "compile_command"),
            ("build", "build_command"), ("library-build", "library_build_command"),
            ("inspect", "inspect_command"), ("functions", "functions_command"),
            ("function-show", "function_show_command"), ("edit", "edit_command"),
            ("graph-apply", "graph_apply_command"), ("export", "export_command"), ("import", "import_command"),
            ("test", "test_command"))
USAGE = ("usage: gubid store-init DIRECTORY\n"
         "       gubid check DIRECTORY\n"
         "       gubid compile DIRECTORY OUTPUT.c [HEADER.h]\n"
         "       gubid build DIRECTORY --name NAME [--library MANIFEST] [--output ROOT] [--cc CC]\n"
         "       gubid library-build DIRECTORY --name NAME [--link static|shared] [--library MANIFEST]\n"
         "                            [--output ROOT] [--cc CC] [--ar AR]\n"
         "       gubid inspect DIRECTORY [NODE]\n"
         "       gubid functions DIRECTORY\n"
         "       gubid function-show DIRECTORY [NODE...] [--export N]... [--ids]\n"
         "       gubid export DIRECTORY OUTPUT.json\n"
         "       gubid import DIRECTORY INPUT.json\n"
         "       gubid edit DIRECTORY COMMAND ...\n"
         "       gubid graph-apply DIRECTORY BATCH.json|- [--preview] [--brief] [--max-operations N]\n"
         "       gubid test CASES.json [--output ROOT] [--cc CC]\n")


def functions(p):
    """Author every function of the program; `main` is the entry."""
    shared_functions(p)
    inspector_functions(p)
    editor_functions(p)
    compiler_functions(p)
    json_functions(p, byte_words=True)
    graph_apply_functions(p)
    views_functions(p)
    linking_functions(p)
    library_build_functions(p)
    interchange_functions(p)
    testing_functions(p)

    b = p.function("main", "Run the command named by the first argument.", result_intention="Exit status.")
    status = b.local("status", i(2), "Exit status.")
    known = b.local("known", i(0), "Whether the command exists.")
    given, _ = b.when(call("count"))
    command = given.local("command", call("bytes_of", call("argument", i(0))), "Command name.", BYTES)
    for name, function in COMMANDS:
        chosen, _ = given.when(call("equals", command, call("bytes_of", t(name))))
        chosen.assign(status, call(function))
        chosen.assign(known, i(1))
    wrong, _ = b.when({"not": known})
    wrong.do("error", t(USAGE))
    b.give(status)


def operations(manifests):
    """Return the batch operations of the program; `manifests` maps library IDs to their manifests."""
    p = Program()
    p.op("ensure_builtins", ids=[INT, 10, 16, 17, 18, 19, 23])
    for name, (library, operation, count) in STANDARD.items():
        p.op("standard_function", **{"as": name}, library_id=library, external_id=operation,
             parameters=["Input."] * count, result="Result.")
    p.op("standard_function", **{"as": "length_of_buffer"}, library_id=6, external_id=11,
         parameters=["Buffer handle."], result="Size in bytes.")
    p.op("standard_function", **{"as": "free"}, library_id=6, external_id=17,
         parameters=["Buffer handle."], result="Always 0.")
    for name, (library, operation) in IMPORTED.items():
        p.op("library_function", **{"as": name}, manifest=str(manifests[library]), external_id=operation)
    functions(p)
    p.op("entry", node="main")
    return p.operations


def build(work, *, cc="cc", ar="ar"):
    """Author the program in a new database under `work` and return its interchange JSON."""
    work = Path(work)
    _build_catalog_libraries(work, "tool", TOOL_LIBRARIES, cc=cc, ar=ar)
    manifests = {library: work / "compiled-data" / f"tool-{library}.library.json"
                 for library in (9, *TOOL_LIBRARIES)}
    database = work / "tool.sqlite"
    initialize(database)
    apply_batch(str(database), {"format": "gubid-graph-batch", "version": 1, "profile": "executable",
                                "semantic": True, "operations": operations(manifests)})
    return export_json(str(database))


def main():
    with tempfile.TemporaryDirectory() as temporary:
        document = build(temporary)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(document, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
