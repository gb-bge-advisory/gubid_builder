"""Command-line entry point for the experimental structural helper."""

import argparse
from contextlib import redirect_stdout
import io
import json
import os
import sqlite3
import sys

from .database import (GraphReadSnapshot, PROFILES, SCHEMA_VERSION, graph_edges_page, incoming_edges, initialize, migrate,
                       outgoing_edges, validate)
from .build import build, build_library, package_library
from .compiler import compile_c
from .example import (create_binary_example, create_consumer_example, create_control_example,
                      create_example, create_io_example, create_library_example)
from .interchange import export_json, import_json
from .intention import describe_node, read_library, set_intention
from .helper import apply_batch, inspect_function, inspect_node, inspect_nodes, search_nodes
from .library import bind_function, export_function, library_info, manifest_info, set_library_id
from .migration import migration_preflight
from .show import show_functions
from .stdlib import catalog, import_source
from .store import is_store


_STORE_READS = frozenset((
    "compile-c", "function-inspect", "node-inspect", "nodes-inspect", "nodes-search", "validate", "export",
    "edges", "edges-batch", "graph-query-batch", "intention-graph", "intention-gaps", "build", "library-build",
    "function-show", "library-info",
))
_STORE_WRITES = frozenset(("intention-set", "library-id", "library-export", "library-bind"))
_UNIMPLEMENTED_HELP = "Development build: empty function bodies warn and fail only when called"


_COMMAND_HELP = {
    "init": "Create an empty SQLite code database",
    "migrate": "Upgrade an older SQLite database to the current schema",
    "validate": "Check the stored graph",
    "edges": "List the edges of one node, with their positions",
    "edges-batch": "Page through the edges of several nodes",
    "graph-query-batch": "Run several node and edge queries in one snapshot",
    "export": "Print the database as interchange JSON",
    "import": "Load interchange JSON into an empty database",
    "example": "Create the example program",
    "compile-c": "Print the generated C",
    "build": "Build an executable",
    "library-id": "Set the library ID of a database",
    "library-export": "Export a function from a library",
    "library-bind": "Import a library function into a database",
    "library-info": "List the exports of a database or compiled library",
    "library-build": "Build a shared or static library with its C header",
    "example-library": "Create the example library",
    "example-consumer": "Create the example library consumer",
    "example-io": "Create the file example",
    "example-binary": "Create the binary data example",
    "example-control": "Create the control flow example",
    "intention-set": "Set the intention of one node",
    "intention-graph": "Show intentions reachable from a node",
    "library-intentions": "Read the intentions compiled into a library",
    "stdlib-source": "Create the source database of a standard library",
    "graph-apply": "Apply a batch of graph changes as one atomic change",
    "function-inspect": "Print a function graph as JSON",
    "node-inspect": "Print one node and its edges as JSON",
    "nodes-inspect": "Print several nodes and their edges as JSON",
    "nodes-search": "Find nodes by kind, activation or intention",
    "migration-preflight": "Check whether a database can become a directory",
}
_BATCH_HELP = ("Operations: function, local, assign, require, return, call, call_inferred, checked_call, if, "
               "while, for, buffer_scope, file_scope, try, throw, exception_type, standard_function, "
               "library_function, library_id, export, entry, node, ensure_builtins, edge, remove_edge, "
               "update_edge, move_edge, shift_edges, remove_node, intention, signature_intentions, constant, "
               "activation. Fields and examples: Human-AI/AuthoringGuide.md and Human-AI/CodingHelper.md.")


def _warn_unimplemented(functions):
    for function_id, intention in functions or ():
        print(f"Warning: function {function_id} is not implemented: {intention or '(no intention)'}",
              file=sys.stderr)


def _edge_page_requests(document, max_requests, max_total_results):
    from .edge_page import validate_edge_page, validate_edge_scan_limit

    if (not isinstance(document, dict) or set(document) != {"format", "version", "requests"} or
            document["format"] != "gubid-edge-page-requests" or type(document["version"]) is not int or
            document["version"] != 1 or not isinstance(document["requests"], list)):
        raise ValueError("Invalid edge-page request document")
    for label, limit in (("requests", max_requests), ("total results", max_total_results)):
        if type(limit) is not int or not 0 <= limit < 2**63:
            raise ValueError(f"Maximum {label} must be a nonnegative signed 64-bit integer")
    if len(document["requests"]) > max_requests:
        raise ValueError("Edge-page request count exceeds limit")
    requests, total = [], 0
    for request in document["requests"]:
        if (not isinstance(request, dict) or not {"node_id", "max_results"} <= set(request) or
                set(request) - {"node_id", "max_results", "direction", "kind", "cursor", "max_scanned_edges"}):
            raise ValueError("Invalid edge-page request fields")
        direction = request.get("direction", "outgoing")
        if direction not in ("outgoing", "incoming"):
            raise ValueError("Invalid edge-page direction")
        kind, cursor = request.get("kind"), request.get("cursor")
        cursor = validate_edge_page(request["node_id"], direction == "incoming", kind,
                                    request["max_results"], cursor)
        total += request["max_results"]
        if total > max_total_results:
            raise ValueError("Edge-page total requested results exceeds limit")
        normalized = {"node_id": request["node_id"], "direction": direction,
                      "kind": kind, "max_results": request["max_results"], "cursor": cursor}
        if "max_scanned_edges" in request:
            validate_edge_scan_limit(request["max_scanned_edges"])
            normalized["max_scanned_edges"] = request["max_scanned_edges"]
        requests.append(normalized)
    return requests


def _edge_pages(snapshot, requests):
    pages = []
    for request in requests:
        edges, next_cursor = snapshot.edges_page(
            request["node_id"], incoming=request["direction"] == "incoming",
            kind=request["kind"], max_results=request["max_results"], cursor=request["cursor"],
            **({"max_scanned_edges": request["max_scanned_edges"]} if "max_scanned_edges" in request else {}))
        pages.append({**request, "edges": edges, "next_cursor": next_cursor})
    return pages


def _graph_query_requests(document, max_requests, max_total_results):
    from .node_search import validate_node_scan_limit, validate_node_search

    if (not isinstance(document, dict) or set(document) != {"format", "version", "requests"} or
            document["format"] != "gubid-graph-query-requests" or type(document["version"]) is not int or
            document["version"] != 1 or not isinstance(document["requests"], list)):
        raise ValueError("Invalid graph-query request document")
    for label, limit in (("requests", max_requests), ("total results", max_total_results)):
        if type(limit) is not int or not 0 <= limit < 2**63:
            raise ValueError(f"Maximum {label} must be a nonnegative signed 64-bit integer")
    if len(document["requests"]) > max_requests:
        raise ValueError("Graph-query request count exceeds limit")
    requests, total = [], 0
    for request in document["requests"]:
        if not isinstance(request, dict) or request.get("type") not in ("nodes", "edges"):
            raise ValueError("Invalid graph-query request type")
        kind = request["type"]
        fields = {key: value for key, value in request.items() if key != "type"}
        has_previous = "continue_from" in fields
        previous = fields.pop("continue_from", None)
        if has_previous and ("cursor" if kind == "edges" else "lower") in fields:
            raise ValueError("Graph query continuation cannot specify a starting cursor")
        if kind == "edges":
            normalized = _edge_page_requests(
                {"format": "gubid-edge-page-requests", "version": 1, "requests": [fields]},
                1, max_total_results)[0]
        else:
            if "max_results" not in fields or set(fields) - {
                    "lower", "upper", "kind", "activated", "intention", "max_results", "max_scanned_nodes"}:
                raise ValueError("Invalid node-query request fields")
            normalized = {name: fields.get(name) for name in
                          ("lower", "upper", "kind", "activated", "intention", "max_results")}
            validate_node_search(**normalized)
            if "max_scanned_nodes" in fields:
                validate_node_scan_limit(fields["max_scanned_nodes"])
                normalized["max_scanned_nodes"] = fields["max_scanned_nodes"]
        if has_previous:
            if type(previous) is not int or not 0 <= previous < len(requests) or requests[previous]["type"] != kind:
                raise ValueError("Invalid graph query continuation reference")
            filters = (("node_id", "direction", "kind") if kind == "edges"
                       else ("upper", "kind", "activated", "intention"))
            if any(requests[previous][name] != normalized[name] for name in filters):
                raise ValueError("Graph query continuation filters must match")
            normalized["continue_from"] = previous
        total += normalized["max_results"]
        if total > max_total_results:
            raise ValueError("Graph-query total requested results exceeds limit")
        requests.append({"type": kind, **normalized})
    return requests


def _graph_queries(snapshot, requests):
    pages = []
    for request in requests:
        options = {key: value for key, value in request.items() if key != "type"}
        has_previous = "continue_from" in options
        previous = options.pop("continue_from", None)
        if request["type"] == "edges":
            cursor = pages[previous]["next_cursor"] if has_previous else options["cursor"]
            if has_previous and cursor is None:
                rows, next_cursor = [], None
            else:
                rows, next_cursor = snapshot.edges_page(
                    options["node_id"], incoming=options["direction"] == "incoming",
                    kind=options["kind"], max_results=options["max_results"], cursor=cursor,
                    **({"max_scanned_edges": options["max_scanned_edges"]} if "max_scanned_edges" in options else {}))
            pages.append({**request, "cursor": cursor, "edges": rows, "next_cursor": next_cursor})
        else:
            if has_previous:
                options["lower"] = pages[previous]["next_lower"]
            if has_previous and options["lower"] is None:
                rows, next_lower = [], None
            else:
                rows, next_lower = snapshot.nodes_page(**options)
            pages.append({**request, "lower": options["lower"], "nodes": rows, "next_lower": next_lower})
    return pages


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m gubid", description="Experimental GUBID database helper")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("stdlib-list", help="List bundled standard libraries")
    store_create = commands.add_parser("store-create", help="Create a GUBID database directory from SQLite")
    store_create.add_argument("path", help="Path to the SQLite code database")
    store_create.add_argument("directory", help="New GUBID database directory")
    store_create.add_argument("--cc", help="C compiler executable")
    store_create.add_argument("--ar", default="ar", help="Archiver executable")
    store_init = commands.add_parser("store-init", help="Create an empty GUBID database directory")
    store_init.add_argument("directory", help="New GUBID database directory")
    store_init.add_argument("--cc", help="C compiler executable")
    store_init.add_argument("--ar", default="ar", help="Archiver executable")
    store_check = commands.add_parser("store-check", help="Verify a whole GUBID database directory")
    store_check.add_argument("path", help="GUBID database directory")
    store_export = commands.add_parser("store-export", help="Write a GUBID database as a new SQLite database")
    store_export.add_argument("path", help="GUBID database directory")
    store_export.add_argument("output", help="New SQLite code database")
    tool = commands.add_parser(
        "tool-build", help="Build the gubid program written in GUBID (compile, build, inspect, edit)")
    tool.add_argument("--output", default="build", help="Build folder (default: ./build)")
    tool.add_argument("--name", default="gubid", help="New executable name")
    tool.add_argument("--cc", help="C compiler executable")
    tool.add_argument("--ar", default="ar", help="Archiver executable")
    package = commands.add_parser(
        "library-package", help="Copy a built library and its dependencies into a folder, without sources")
    package.add_argument("manifest", help="The .library.json manifest written by library-build")
    package.add_argument("--output", required=True, help="New folder to create")
    gaps = commands.add_parser("intention-gaps",
                               help="List functions, parameters and variables whose intention is missing or unclear")
    gaps.add_argument("path", help="Path to the code database")
    gaps.add_argument("--lower", type=int, help="Inclusive minimum node ID")
    gaps.add_argument("--max-results", type=int, default=100)
    show = commands.add_parser("function-show",
                               help="Show functions and their callees as readable pseudocode with node IDs")
    show.add_argument("path", help="Code database: SQLite file or GUBID directory")
    show.add_argument("node_ids", type=int, nargs="*",
                      help="Function node IDs (default: every exported function and the entry)")
    show.add_argument("--export", type=int, action="append", default=[], help="Exported function by external ID")
    show.add_argument("--ids", action="store_true", help="Append @node_id to every expression, for editing")
    text_batch = commands.add_parser(
        "text-batch", help="Turn code in the compact text form into a graph batch")
    text_batch.add_argument("source", help="Text file, or - for standard input")
    text_batch.add_argument("--directory", help="GUBID directory that the text changes")
    text_batch.add_argument("--gubid", help="Native gubid program, needed with --directory "
                                            "(default: GUBID_TOOL or PATH)")
    text_apply = commands.add_parser(
        "text-apply", help="Change a GUBID directory with code in the compact text form")
    text_apply.add_argument("directory", help="GUBID directory")
    text_apply.add_argument("source", help="Text file, or - for standard input")
    text_apply.add_argument("--gubid", help="Native gubid program (default: GUBID_TOOL or PATH)")
    text_apply.add_argument("--preview", action="store_true", help="Check the change without writing it")
    text_render = commands.add_parser("text-render", help="Write a graph batch in the compact text form")
    text_render.add_argument("batch", help="Graph batch JSON file, or - for standard input")
    for name in ("init", "migrate", "validate", "edges", "edges-batch", "graph-query-batch", "export", "import", "example",
                 "compile-c", "build", "library-id", "library-export", "library-bind",
                 "library-info", "library-build", "example-library", "example-consumer",
                 "example-io", "example-binary", "example-control", "intention-set", "intention-graph",
                 "library-intentions", "stdlib-source", "graph-apply", "function-inspect", "node-inspect", "nodes-inspect", "nodes-search",
                 "migration-preflight"):
        command = commands.add_parser(name, help=_COMMAND_HELP[name], description=_COMMAND_HELP[name])
        if name == "graph-apply":
            command.epilog = _BATCH_HELP
        command.add_argument("path", help=(
            "Path to the compiled library" if name == "library-intentions" else
            "Code database, or the .library.json manifest of a compiled library" if name == "library-info" else
            "Code database: SQLite file or GUBID directory"
            if name in _STORE_READS | _STORE_WRITES | {"graph-apply"} else "Path to the SQLite code database"))
        if name == "migration-preflight":
            command.add_argument("--table-count", type=int, choices=(9, 10), default=9,
                                 help="Database directory layout (default: 9; use 10 for byte constants)")
        if name == "nodes-search":
            command.add_argument("--lower", type=int, help="Inclusive minimum node ID")
            command.add_argument("--upper", type=int, help="Exclusive maximum node ID")
            command.add_argument("--kind", type=int, help="Signed node kind ID")
            command.add_argument("--activated", type=int, choices=(0, 1), help="Activation flag")
            command.add_argument("--intention", help="Case-sensitive intention substring")
            command.add_argument("--max-results", type=int, required=True, help="Maximum number of matching nodes")
            command.add_argument("--max-scanned-nodes", type=int, help="Maximum node records consumed")
        if name in ("edges-batch", "graph-query-batch"):
            command.add_argument("batch", help="Edge-page request JSON path, or - for standard input")
            command.add_argument("--max-requests", type=int, required=True, help="Maximum number of requests")
            command.add_argument("--max-total-results", type=int, required=True, help="Maximum sum of page sizes")
        if name == "validate":
            command.add_argument("--profile", choices=PROFILES, default="draft")
        elif name == "edges":
            command.add_argument("source_id", type=int, help="Node ID (0 for outgoing roots)")
            command.add_argument("--direction", choices=("outgoing", "incoming"), default="outgoing")
            command.add_argument("--kind", type=int, choices=(1, 2), help="Filter by containment (1) or reference (2)")
            command.add_argument("--max-edges", type=int, help="Maximum matching edges; reject excess")
            command.add_argument("--page", action="store_true", help="Return a page with a continuation cursor")
            command.add_argument("--cursor", nargs="+", type=int, help="Inclusive continuation cursor")
            command.add_argument("--max-scanned-edges", type=int, help="Maximum adjacent records consumed with --page")
        elif name == "import":
            command.add_argument("json_path", help="Path to interchange JSON")
        elif name == "compile-c":
            command.add_argument("--allow-unimplemented", action="store_true", help=_UNIMPLEMENTED_HELP)
        elif name == "build":
            command.add_argument("--allow-unimplemented", action="store_true", help=_UNIMPLEMENTED_HELP)
            command.add_argument("--name", required=True, help="Unique test version name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--windows", action="store_true", help="Require a Windows .exe")
            command.add_argument("--library", action="append", default=[], help="Library manifest")
            command.add_argument("--ar", default="ar", help="Archiver for standard libraries")
            command.add_argument("--link", choices=("shared", "static"), default="shared",
                                 help="Standard-library linkage (default: shared)")
            command.add_argument("--output", help="Build folder (default: ./build)")
        elif name == "library-build":
            command.add_argument("--name", required=True, help="Unique library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Static archiver executable")
            command.add_argument("--link", choices=("shared", "static"), default="shared",
                                 help="Library linkage (default: shared)")
            command.add_argument("--library", action="append", default=[], help="Dependency manifest")
            command.add_argument("--output", help="Build folder (default: ./build)")
        elif name == "library-id":
            command.add_argument("library_id", type=int)
        elif name == "stdlib-source":
            command.add_argument("library_id", type=int, help="Experimental source-library ID")
        elif name == "graph-apply":
            command.add_argument("batch", help="Graph-batch JSON path, or - for standard input")
            command.add_argument("--preview", action="store_true",
                                 help="Validate and roll back the batch; returned IDs are provisional")
            command.add_argument("--max-operations", type=int, help="Maximum top-level graph operations")
            command.add_argument("--brief", action="store_true",
                                 help="Print the named IDs, not every created node and edge")
        elif name == "function-inspect":
            command.add_argument("node_id", type=int, help="Function definition node ID")
            command.add_argument("--max-nodes", type=int, help="Maximum distinct nodes visited")
            command.add_argument("--max-edges", type=int, help="Maximum distinct edges read")
            command.epilog = ("Call argument_lists contain ordered argument nodes, their containment "
                              "edge IDs and positions, and definition_ids/value_ids arrays. Arrays "
                              "preserve missing or multiple bindings in draft graphs. "
                              "recursive_groups reports potential local call cycles, including "
                              "inactive calls; external implementations are not inspected.")
        elif name == "node-inspect":
            command.add_argument("node_id", type=int, help="Node ID")
            command.add_argument("--max-edges", type=int, help="Maximum total incoming and outgoing edges")
        elif name == "nodes-inspect":
            command.add_argument("node_ids", type=int, nargs="+", help="Node IDs in request order")
            command.add_argument("--max-nodes", type=int, help="Maximum number of requested nodes")
            command.add_argument("--max-edges", type=int, help="Maximum incoming and outgoing edges per node")
        elif name == "library-export":
            command.add_argument("node_id", type=int, help="Local function node ID")
            command.add_argument("external_id", type=int, help="Public function ID")
        elif name == "library-bind":
            command.add_argument("local_node_id", type=int, help="New local function node ID")
            command.add_argument("library_id", type=int)
            command.add_argument("external_id", type=int)
            origin = command.add_mutually_exclusive_group()
            origin.add_argument("--standard", action="store_true", help="Bind a bundled standard function")
            origin.add_argument("--manifest", help="User-library manifest with the function signature")
        elif name == "intention-set":
            command.add_argument("node_id", type=int)
            command.add_argument("intention", help="Human- or agent-authored intention")
        elif name == "intention-graph":
            command.add_argument("node_id", type=int)
            command.add_argument("--library", action="append", default=[],
                                 help="Shared library containing published intentions")
            command.add_argument("--max-nodes", type=int, help="Maximum reachable local nodes")
            command.add_argument("--max-edges", type=int, help="Maximum outgoing edges of reachable local nodes")
        elif name in ("example-library", "example-consumer"):
            command.add_argument("--library-id", type=int, default=100)
            command.add_argument("--external-id", type=int, default=7)
            if name == "example-consumer":
                command.add_argument("--standard", action="store_true")
        elif name == "example-io":
            command.add_argument("--output", required=True, help="Destination file path")
            content = command.add_mutually_exclusive_group(required=True)
            content.add_argument("--text", help="UTF-8 text to write")
            content.add_argument("--input", help="UTF-8 file to copy")
            command.add_argument("--replace", action="store_true", help="Atomically replace destination")
        elif name == "example-binary":
            command.add_argument("--hex", default="12345678", help="Hex bytes to decode as u32 big-endian")
        elif name == "example":
            command.add_argument(
                "--user-function", action="store_true",
                help="Route the calculation through a user-defined function",
            )
    args = parser.parse_args(argv)
    path = getattr(args, "path", None)
    if path and args.command != "library-intentions" and is_store(path):
        return _run_on_store(args)
    return _dispatch(args)


def _print_batch_result(result, brief):
    if brief:
        result = {key: value for key, value in result.items() if key not in ("nodes", "edges", "shifts")}
        result["aliases"] = {alias: node for alias, node in result["aliases"].items()
                             if not alias.startswith("__gubid_")}
    print(json.dumps(result, indent=2))


def _run_on_store(args):
    """Run an ordinary helper or compiler command on a GUBID database directory."""
    from .store import Store

    try:
        store = Store(args.path)
        if args.command == "store-check":
            print(json.dumps({"format": "gubid-store-check-result", "version": 1, **store.check()}, indent=2))
            return 0
        if args.command == "graph-apply" and not args.preview:
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            _print_batch_result(store.apply(document, max_operations=args.max_operations), args.brief)
            return 0
        if args.command == "store-export":
            store.export(args.output)
            print(f"Exported SQLite database: {args.output}")
            return 0
        if args.command in _STORE_WRITES:
            return _write_store(store, args)
        if args.command not in _STORE_READS and args.command != "graph-apply":
            raise ValueError(f"{args.command} is not supported on a GUBID database; "
                             "export it with store-export")
        with store.snapshot() as snapshot:
            args.path = snapshot
            return _dispatch(args)
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


def _write_store(store, args):
    """Run a SQLite write command as one transaction of a GUBID database."""
    class Rejected(Exception):
        pass

    def edit(connection):
        args.path = connection
        if _dispatch(args):
            raise Rejected

    output = io.StringIO()
    try:
        with redirect_stdout(output):
            store.transact(edit)
    except Rejected:
        return 2
    print(output.getvalue(), end="")
    return 0


def _text_command(args):
    from . import textchange, textconvert, textform

    name = args.batch if args.command == "text-render" else args.source
    if name == "-":
        source = sys.stdin.read()
    else:
        with open(name, encoding="utf-8") as stream:
            source = stream.read()
    if args.command == "text-render":
        sys.stdout.write(textconvert.render(json.loads(source)))
    elif args.command == "text-apply":
        sys.stdout.write(textchange.apply(args.directory, source, tool=args.gubid, preview=args.preview))
    else:
        try:
            batch = (textchange.change(textchange.find_tool(args.gubid), args.directory, source)
                     if args.directory else textform.parse(source))
        except textform.TextError as error:
            raise ValueError(str(error)) from error
        print(json.dumps(batch, indent=1))
    return 0


def _dispatch(args):
    try:
        if args.command == "store-init":
            from .store import Store

            Store.initialize(args.directory, cc=args.cc, ar=args.ar)
            print(f"Created GUBID database: {args.directory}")
            return 0
        if args.command == "store-create":
            from .store import Store

            records = Store.create(args.path, args.directory, cc=args.cc, ar=args.ar)
            print(json.dumps({"format": "gubid-store-result", "version": 1,
                              "directory": args.directory, "records": records}, indent=2))
            return 0
        if args.command in ("store-check", "store-export"):
            raise ValueError("Not a GUBID database directory")
        if args.command == "tool-build":
            from .native_build import build_gubid

            executable = build_gubid(args.output, args.name, cc=args.cc or ("gcc" if os.name == "nt" else "cc"),
                                     ar=args.ar)
            print(f"GUBID program: {executable}")
            return 0
        if args.command == "stdlib-list":
            print(json.dumps(catalog(), indent=2))
            return 0
        if args.command == "stdlib-source":
            import_source(args.library_id, args.path)
            print(f"Imported source library {args.library_id}: {args.path}")
            return 0
        if args.command == "graph-apply":
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            _print_batch_result(apply_batch(args.path, document, preview=args.preview,
                                            max_operations=args.max_operations), args.brief)
            return 0
        if args.command in ("text-batch", "text-apply", "text-render"):
            return _text_command(args)
        if args.command == "function-show":
            sys.stdout.write(show_functions(args.path, args.node_ids, export_ids=args.export, show_ids=args.ids))
            return 0
        if args.command == "function-inspect":
            print(json.dumps(inspect_function(args.path, args.node_id, max_nodes=args.max_nodes,
                                              max_edges=args.max_edges),
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "node-inspect":
            print(json.dumps(inspect_node(args.path, args.node_id, max_edges=args.max_edges),
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "nodes-inspect":
            result = inspect_nodes(args.path, args.node_ids, max_nodes=args.max_nodes, max_edges=args.max_edges)
            print(json.dumps({"format": "gubid-nodes-inspection", "version": 1, "nodes": result},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "intention-gaps":
            from .audit import intention_gaps

            print(json.dumps(intention_gaps(args.path, lower=args.lower, max_results=args.max_results), indent=2))
            return 0
        if args.command == "nodes-search":
            rows, next_lower = search_nodes(args.path, lower=args.lower, upper=args.upper, kind=args.kind,
                                            activated=args.activated, intention=args.intention,
                                            max_results=args.max_results, max_scanned_nodes=args.max_scanned_nodes)
            print(json.dumps({"format": "gubid-nodes-search", "version": 1, "nodes": rows,
                              "next_lower": next_lower}, indent=2, ensure_ascii=True))
            return 0
        if args.command == "migration-preflight":
            report = migration_preflight(args.path, table_count=args.table_count)
            print(json.dumps(report, indent=2, ensure_ascii=True))
            return 1 if report["issues"] else 0
        if args.command in ("edges-batch", "graph-query-batch"):
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            mixed = args.command == "graph-query-batch"
            requests = (_graph_query_requests(document, args.max_requests, args.max_total_results)
                        if mixed else _edge_page_requests(document, args.max_requests, args.max_total_results))
            execute = _graph_queries if mixed else _edge_pages
            with GraphReadSnapshot(args.path) as snapshot:
                pages = execute(snapshot, requests)
            result_format = "gubid-graph-query-results" if mixed else "gubid-edge-pages"
            print(json.dumps({"format": result_format, "version": 1, "pages": pages},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "init":
            initialize(args.path)
            print(f"Created experimental database: {args.path}")
            return 0
        if args.command == "example":
            create_example(args.path, user_function=args.user_function)
            print(f"Created example database: {args.path}")
            return 0
        if args.command == "example-io":
            create_io_example(args.path, args.output, args.text, args.input, args.replace)
            print(f"Created I/O example database: {args.path}")
            return 0
        if args.command == "example-binary":
            create_binary_example(args.path, args.hex)
            print(f"Created binary example database: {args.path}")
            return 0
        if args.command == "example-control":
            create_control_example(args.path)
            print(f"Created control-flow example database: {args.path}")
            return 0
        if args.command in ("compile-c", "build"):
            unimplemented = [] if args.allow_unimplemented else None
        if args.command == "compile-c":
            source = compile_c(args.path, unimplemented)
            _warn_unimplemented(unimplemented)
            print(source, end="")
            return 0
        if args.command == "build":
            source, executable = build(
                args.path, args.name, args.cc, args.windows, libraries=args.library, ar=args.ar,
                linkage=args.link, unimplemented=unimplemented, output_root=args.output
            )
            _warn_unimplemented(unimplemented)
            print(f"Generated data: {source}\nTest executable: {executable}")
            return 0
        if args.command == "library-build":
            source, obj, archive, manifest = build_library(
                args.path, args.name, args.cc, args.ar, linkage=args.link, libraries=args.library,
                output_root=args.output
            )
            print(f"Generated data: {source}, {obj}, {manifest}\nLibrary: {archive}")
            return 0
        if args.command == "library-id":
            set_library_id(args.path, args.library_id)
            print(f"Library ID: {args.library_id}")
            return 0
        if args.command == "library-export":
            export_function(args.path, args.node_id, args.external_id)
            print(f"Exported node {args.node_id} as external ID {args.external_id}")
            return 0
        if args.command == "library-bind":
            bind_function(
                args.path, args.local_node_id, args.library_id, args.external_id, args.standard,
                manifest=args.manifest
            )
            print(f"Bound local node {args.local_node_id} to {args.library_id}:{args.external_id}")
            return 0
        if args.command == "library-package":
            print(f"Manifest for consumers: {package_library(args.manifest, args.output)}")
            return 0
        if args.command == "library-info":
            describe = manifest_info if args.path.endswith(".json") else library_info
            print(json.dumps(describe(args.path), indent=2))
            return 0
        if args.command == "intention-set":
            set_intention(args.path, args.node_id, args.intention)
            print(f"Updated intention for node {args.node_id}")
            return 0
        if args.command == "intention-graph":
            print(json.dumps(describe_node(args.path, args.node_id, args.library,
                                           max_nodes=args.max_nodes, max_edges=args.max_edges),
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "library-intentions":
            print(json.dumps(read_library(args.path), indent=2, ensure_ascii=True))
            return 0
        if args.command in ("example-library", "example-consumer"):
            if args.command == "example-library":
                create_library_example(args.path, args.library_id, args.external_id)
            else:
                create_consumer_example(args.path, args.library_id, args.external_id, args.standard)
            print(f"Created example database: {args.path}")
            return 0
        if args.command == "migrate":
            changed = migrate(args.path)
            print(f"Database {'migrated to' if changed else 'already at'} version {SCHEMA_VERSION}.")
            return 0
        if args.command == "edges":
            if args.cursor is not None and not args.page:
                raise ValueError("A cursor requires --page")
            if args.max_scanned_edges is not None and not args.page:
                raise ValueError("A scanned edge limit requires --page")
            if args.page:
                edges, cursor = graph_edges_page(args.path, args.source_id,
                                                 incoming=args.direction == "incoming", kind=args.kind,
                                                 max_results=args.max_edges, cursor=args.cursor,
                                                 max_scanned_edges=args.max_scanned_edges)
                print(json.dumps({"format": "gubid-edges-page", "version": 1,
                                  "node_id": args.source_id, "direction": args.direction,
                                  "edges": edges, "next_cursor": cursor}, indent=2))
                return 0
            query = incoming_edges if args.direction == "incoming" else outgoing_edges
            print(json.dumps(query(args.path, args.source_id, kind=args.kind, max_edges=args.max_edges), indent=2))
            return 0
        if args.command == "export":
            print(export_json(args.path), end="")
            return 0
        if args.command == "import":
            with open(args.json_path, encoding="utf-8") as source:
                import_json(args.path, source.read())
            print(f"Imported experimental database: {args.path}")
            return 0
        issues = validate(args.path, args.profile)
    except (OSError, sqlite3.Error, ValueError, NotImplementedError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1
    print("Structural checks passed; this is not semantic validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
