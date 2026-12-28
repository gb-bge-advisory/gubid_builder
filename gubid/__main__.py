"""Command-line entry point for the experimental structural helper."""

import argparse
from contextlib import closing
import json
import os
import sqlite3
import sys

from .database import (GraphReadSnapshot, PROFILES, SCHEMA_VERSION, graph_edges_page, incoming_edges, initialize, migrate,
                       outgoing_edges, validate)
from .build import build, build_library
from .compiler import compile_c
from .example import (create_binary_example, create_consumer_example, create_control_example,
                      create_example, create_io_example, create_library_example)
from .interchange import export_json, import_json
from .intention import describe_node, read_library, set_intention
from .helper import apply_batch, inspect_function, inspect_node, inspect_nodes, search_nodes
from .library import bind_function, export_function, library_info, set_library_id
from .migration import CatalogSnapshot, migration_preflight
from .native_catalog import plan_native_migration
from .stdlib import catalog, import_source
from .store import is_store


_STORE_READS = frozenset((
    "compile-c", "function-inspect", "node-inspect", "nodes-inspect", "nodes-search", "validate", "export",
    "edges", "edges-batch", "graph-query-batch", "intention-graph", "intention-gaps", "build", "library-build",
))


def _native_edits(document, table_count, max_edits, max_record_bytes):
    from .migration import encode_catalog_key, encode_catalog_row

    if (not isinstance(document, dict) or set(document) != {"format", "version", "edits"} or
            document["format"] != "gubid-native-edits" or type(document["version"]) is not int or
            document["version"] != 1 or not isinstance(document["edits"], list)):
        raise ValueError("Invalid native edit document")
    if max_edits is not None and (type(max_edits) is not int or max_edits < 0):
        raise ValueError("Maximum edits must be a nonnegative integer")
    if max_edits is not None and len(document["edits"]) > max_edits:
        raise ValueError("Native catalog edit count exceeds limit")
    result = []
    for edit in document["edits"]:
        if not isinstance(edit, dict):
            raise ValueError("Invalid native catalog edit")
        if edit.get("op") == "put" and set(edit) == {"op", "table", "row"} and isinstance(edit["row"], dict):
            row = dict(edit["row"])
            if edit["table"] == "bytes_constants" and "value" in row:
                value = row["value"]
                if (not isinstance(value, str) or len(value) % 2 or
                        any(c not in "0123456789abcdefABCDEF" for c in value)):
                    raise ValueError("Byte constant value must be an even-length hexadecimal string")
                if max_record_bytes is not None and 16 + len(value) // 2 > max_record_bytes:
                    raise ValueError("Native catalog record exceeds size limit")
                row["value"] = bytes.fromhex(value)
            _, _, data = encode_catalog_row(edit["table"], row, table_count=table_count)
            if max_record_bytes is not None and len(data) > max_record_bytes:
                raise ValueError("Native catalog record exceeds size limit")
            result.append({"op": "put", "table": edit["table"], "row": row})
        elif edit.get("op") == "delete" and set(edit) == {"op", "table", "key"}:
            encode_catalog_key(edit["table"], edit["key"], table_count=table_count)
            result.append(dict(edit))
        else:
            raise ValueError("Invalid native catalog edit fields")
    return result


def _native_lookup_keys(document, table_count, max_requests):
    from .migration import encode_catalog_key

    if (not isinstance(document, dict) or set(document) != {"format", "version", "keys"} or
            document["format"] != "gubid-native-lookup" or type(document["version"]) is not int or
            document["version"] != 1 or not isinstance(document["keys"], list)):
        raise ValueError("Invalid native lookup document")
    if max_requests is not None and (type(max_requests) is not int or max_requests < 0):
        raise ValueError("Maximum requests must be a nonnegative integer")
    if max_requests is not None and len(document["keys"]) > max_requests:
        raise ValueError("Native catalog request count exceeds limit")
    keys = []
    for item in document["keys"]:
        if not isinstance(item, dict) or set(item) != {"table", "key"}:
            raise ValueError("Invalid native catalog lookup fields")
        encode_catalog_key(item["table"], item["key"], table_count=table_count)
        keys.append((item["table"], item["key"]))
    return keys


def _rooted_catalog_query_requests(document, table_count, max_requests, max_total_results,
                                   max_total_scanned_edges=None):
    from .migration import encode_catalog_key
    from .native_bitmap_directory import _validate_rooted_catalog_scan, _validate_rooted_node_inspection

    if (not isinstance(document, dict) or set(document) != {"format", "version", "requests"} or
            document["format"] != "gubid-rooted-catalog-query-requests" or
            type(document["version"]) is not int or document["version"] != 1 or
            not isinstance(document["requests"], list)):
        raise ValueError("Invalid rooted catalog query document")
    if any(type(limit) is not int or not 0 <= limit < 2**63 for limit in (max_requests, max_total_results)):
        raise ValueError("Invalid rooted catalog query limit")
    if max_total_scanned_edges is not None and (
            type(max_total_scanned_edges) is not int or not 0 <= max_total_scanned_edges < 2**63):
        raise ValueError("Invalid rooted catalog total scanned edge limit")
    if len(document["requests"]) > max_requests:
        raise ValueError("Rooted catalog query count exceeds limit")
    result, total, scanned = [], 0, 0
    for request in document["requests"]:
        if not isinstance(request, dict):
            raise ValueError("Invalid rooted catalog query")
        kind = request.get("type")
        if kind == "get" and set(request) == {"type", "table", "key"}:
            encode_catalog_key(request["table"], request["key"], table_count=table_count)
            total += 1
            result.append(dict(request))
        elif (kind == "scan" and {"type", "table", "max_results"} <= set(request) and
              not set(request) - {"type", "table", "max_results", "lower", "upper", "lower_from"}):
            lower, upper = request.get("lower"), request.get("upper")
            if "lower_from" in request:
                previous = request["lower_from"]
                if ("lower" in request or type(previous) is not int or not 0 <= previous < len(result) or
                        result[previous]["type"] != "scan" or result[previous]["table"] != request["table"] or
                        result[previous]["upper"] != upper):
                    raise ValueError("Invalid rooted catalog scan continuation reference")
            _validate_rooted_catalog_scan(request["table"], table_count, request["max_results"], True, lower, upper)
            total += request["max_results"]
            result.append({**request, "lower": lower, "upper": upper})
        elif kind == "edges":
            fields = {key: value for key, value in request.items() if key not in ("type", "continue_from")}
            if "max_scanned_edges" not in fields:
                raise ValueError("Rooted graph edge query requires a scanned edge limit")
            normalized = _edge_page_requests(
                {"format": "gubid-edge-page-requests", "version": 1, "requests": [fields]},
                1, max_total_results)[0]
            if "continue_from" in request:
                previous = request["continue_from"]
                if ("cursor" in fields or type(previous) is not int or not 0 <= previous < len(result)
                        or result[previous]["type"] != "edges"
                        or any(result[previous][field] != normalized[field]
                               for field in ("node_id", "direction", "kind"))):
                    raise ValueError("Invalid rooted graph edge continuation reference")
                normalized["continue_from"] = previous
            total += normalized["max_results"]
            scanned += normalized["max_scanned_edges"]
            if max_total_scanned_edges is not None and scanned > max_total_scanned_edges:
                raise ValueError("Rooted catalog total requested scanned edges exceeds limit")
            result.append({"type": kind, **normalized})
        elif kind == "inspect_nodes" and set(request) == {"type", "node_ids", "max_edges", "max_scanned_edges"}:
            ids = request["node_ids"]
            if not isinstance(ids, list):
                raise ValueError("Invalid rooted node inspection IDs")
            _validate_rooted_node_inspection(ids, len(ids), request["max_edges"], request["max_scanned_edges"])
            total += len(ids)
            scanned += request["max_scanned_edges"]
            if max_total_scanned_edges is not None and scanned > max_total_scanned_edges:
                raise ValueError("Rooted catalog total requested scanned edges exceeds limit")
            result.append({**request, "node_ids": list(ids)})
        else:
            raise ValueError("Invalid rooted catalog query fields")
        if total > max_total_results:
            raise ValueError("Rooted catalog total requested results exceeds limit")
    return result


def _rooted_catalog_queries(view, requests):
    results = []
    for request in requests:
        if request["type"] == "get":
            row = view.get_rows([(request["table"], request["key"])], max_requests=1)[0]
            rows, next_lower = [row], None
        elif request["type"] == "scan":
            lower = request["lower"]
            if "lower_from" in request:
                lower = results[request["lower_from"]]["next_lower"]
            if "lower_from" in request and lower is None:
                rows, next_lower = [], None
            else:
                rows, next_lower = view.scan_rows(
                    request["table"], max_results=request["max_results"], page=True,
                    lower=lower, upper=request["upper"])
        elif request["type"] == "edges":
            has_previous = "continue_from" in request
            cursor = results[request["continue_from"]]["next_cursor"] if has_previous else request["cursor"]
            if has_previous and cursor is None:
                edges, next_cursor = [], None
            else:
                edges, next_cursor = view.edges_page(
                    request["node_id"], incoming=request["direction"] == "incoming", kind=request["kind"],
                    max_results=request["max_results"], cursor=cursor,
                    max_scanned_edges=request["max_scanned_edges"])
            results.append({**request, "cursor": cursor, "edges": edges, "next_cursor": next_cursor})
            continue
        else:
            nodes = view.inspect_nodes(request["node_ids"], max_nodes=len(request["node_ids"]),
                                       max_edges=request["max_edges"],
                                       max_scanned_edges=request["max_scanned_edges"])
            results.append({**request, "nodes": nodes})
            continue
        if request["table"] == "bytes_constants":
            for row in rows:
                if row is not None:
                    row["value"] = row["value"].hex()
        results.append({**request, "rows": rows, **(
            {"lower": lower, "next_lower": next_lower} if request["type"] == "scan" else {})})
    return results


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


def _bounded_native_scan(records, max_results):
    rows = []
    with closing(records):
        for row in records:
            if len(rows) >= max_results:
                raise ValueError("Native catalog result count exceeds limit")
            rows.append(row)
    return rows


def _native_scan_page(records, max_results, key_field):
    rows = []
    with closing(records):
        for row in records:
            if len(rows) == max_results:
                return rows, row[key_field]
            rows.append(row)
    return rows, None


def _build_native_runtime(args):
    import ctypes
    from .native_build import build_native_catalog_libraries
    from .native_catalog import NativeCatalogRuntime

    artifacts = build_native_catalog_libraries(args.build_root, args.build_name, cc=args.cc, ar=args.ar)
    return NativeCatalogRuntime({library: ctypes.CDLL(str(path.resolve()))
                                 for library, path in artifacts.items()})


def _build_rooted_runtime(args):
    import ctypes
    from .native_build import build_rooted_catalog_libraries
    from .native_catalog import NativeCatalogRuntime

    artifacts = build_rooted_catalog_libraries(args.build_root, args.build_name, cc=args.cc, ar=args.ar)
    return NativeCatalogRuntime({library: ctypes.CDLL(str(path.resolve()))
                                 for library, path in artifacts.items()})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Experimental GUBID database helper")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("stdlib-list", help="List bundled standard libraries")
    store_create = commands.add_parser("store-create", help="Create a GUBID database directory from SQLite")
    store_create.add_argument("path", help="Path to the SQLite code database")
    store_create.add_argument("directory", help="New GUBID database directory")
    store_create.add_argument("--cc", default="cc", help="C compiler executable")
    store_create.add_argument("--ar", default="ar", help="Archiver executable")
    store_check = commands.add_parser("store-check", help="Verify a whole GUBID database directory")
    store_check.add_argument("path", help="GUBID database directory")
    gaps = commands.add_parser("intention-gaps",
                               help="List functions, parameters and variables whose intention is missing or unclear")
    gaps.add_argument("path", help="Path to the code database")
    gaps.add_argument("--lower", type=int, help="Inclusive minimum node ID")
    gaps.add_argument("--max-results", type=int, default=100)
    rooted_create = commands.add_parser("rooted-create", help="Create a private empty fixed-size rooted catalog")
    rooted_create.add_argument("path", help="New private native catalog path")
    rooted_create.add_argument("--identity", type=int, required=True)
    rooted_create.add_argument("--transaction", type=int, required=True)
    rooted_create.add_argument("--temporary", required=True, help="New private journal filename")
    rooted_create.add_argument("--journal", required=True, help="New published journal filename")
    rooted_create.add_argument("--page-count", type=int, required=True)
    rooted_create.add_argument("--table-count", type=int, choices=(9, 10), default=9)
    rooted_create.add_argument("--capacity", type=int, required=True)
    rooted_create.add_argument("--cache-capacity", type=int, default=2)
    for option in ("directory-pages", "ranges", "file-pages", "owned-pages", "write-set-bytes", "staged-pages"):
        rooted_create.add_argument(f"--max-{option}", type=int, required=True)
    rooted_create.add_argument("--build-root", required=True)
    rooted_create.add_argument("--build-name", required=True)
    rooted_create.add_argument("--cc", default="cc")
    rooted_create.add_argument("--ar", default="ar")
    rooted_capacity = commands.add_parser("rooted-capacity", help="Inspect rooted bitmap free-page capacity")
    rooted_capacity.add_argument("path", help="Path to the rooted native catalog")
    rooted_capacity.add_argument("--identity", type=int, required=True)
    rooted_capacity.add_argument("--journal", required=True, help="Exact prior recovery journal filename")
    rooted_capacity.add_argument("--capacity", type=int, default=16)
    rooted_capacity.add_argument("--cache-capacity", type=int, default=2)
    rooted_capacity.add_argument("--other-page", type=int, action="append", default=[])
    for option in ("directory-pages", "ranges", "file-pages", "owned-pages"):
        rooted_capacity.add_argument(f"--max-{option}", type=int, required=True)
    rooted_capacity.add_argument("--build-root", required=True)
    rooted_capacity.add_argument("--build-name", required=True)
    rooted_capacity.add_argument("--cc", default="cc")
    rooted_capacity.add_argument("--ar", default="ar")
    rooted_migrate = commands.add_parser("rooted-migrate", help="Migrate a SQLite snapshot to a new rooted catalog")
    rooted_migrate.add_argument("path", help="Source SQLite database")
    rooted_migrate.add_argument("--directory", required=True, help="Trusted destination directory")
    for option in ("private-name", "destination-name", "bootstrap-temporary-name", "bootstrap-journal-name",
                   "import-temporary-name", "import-journal-name"):
        rooted_migrate.add_argument(f"--{option}", required=True)
    for option in ("identity", "bootstrap-transaction", "import-transaction", "page-count", "capacity"):
        rooted_migrate.add_argument(f"--{option}", type=int, required=True)
    rooted_migrate.add_argument("--table-count", type=int, choices=(9, 10), default=9)
    rooted_migrate.add_argument("--cache-capacity", type=int, default=2)
    rooted_migrate.add_argument("--profile", choices=("draft", "executable", "library"), default="draft")
    for option in ("directory-pages", "ranges", "file-pages", "owned-pages", "write-set-bytes", "staged-pages",
                   "value-bytes", "records", "total-bytes"):
        rooted_migrate.add_argument(f"--max-{option}", type=int, required=True)
    rooted_migrate.add_argument("--build-root", required=True)
    rooted_migrate.add_argument("--build-name", required=True)
    rooted_migrate.add_argument("--cc", default="cc")
    rooted_migrate.add_argument("--ar", default="ar")
    for name in ("rooted-validate", "rooted-export", "rooted-compare", "rooted-discovered-compare",
                 "rooted-get", "rooted-scan", "rooted-nodes-inspect",
                 "rooted-function-inspect", "rooted-intention-graph", "rooted-compile-c",
                 "rooted-edges", "rooted-indexed-edges", "rooted-discovered-edges",
                 "rooted-graph-query-batch", "rooted-catalog-query-batch",
                 "rooted-graph-apply", "rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                 "rooted-discovered-graph-apply", "rooted-discovered-graph-preview",
                 "rooted-discovered-migrate-apply", "rooted-discovered-migrate-preview",
                 "rooted-edit-apply", "rooted-edit-preview", "rooted-compact-apply",
                 "rooted-compact-preview",
                 "rooted-graph-preview", "rooted-import"):
        rooted = commands.add_parser(name, help={"rooted-validate": "Recover and validate an experimental rooted catalog",
                                                 "rooted-export": "Recover and export a rooted catalog to SQLite",
                                                 "rooted-compare": "Compare a rooted catalog with a SQLite snapshot",
                                                 "rooted-discovered-compare": "Compare a versioned catalog with SQLite",
                                                 "rooted-get": "Look up structured rooted catalog records",
                                                 "rooted-scan": "Scan structured rooted catalog records",
                                                 "rooted-nodes-inspect": "Inspect rooted nodes and immediate edges",
                                                 "rooted-function-inspect": "Inspect a rooted function through SQLite staging",
                                                 "rooted-intention-graph": "Describe rooted intentions through SQLite staging",
                                                 "rooted-compile-c": "Compile a rooted catalog through SQLite staging",
                                                 "rooted-edges": "Recover and scan rooted graph edges",
                                                 "rooted-indexed-edges": "Recover and page rooted indexed graph edges",
                                                 "rooted-discovered-edges": "Recover and page discovered indexed graph edges",
                                                 "rooted-graph-query-batch": "Query nodes and edges in one rooted snapshot",
                                                 "rooted-catalog-query-batch": "Query rooted catalog rows in one view",
                                                 "rooted-graph-apply": "Recover and apply a rooted graph batch",
                                                 "rooted-graph-preview": "Stage a rooted graph batch without committing",
                                                 "rooted-indexed-graph-apply": "Apply a rooted graph batch with explicit indexes",
                                                 "rooted-indexed-graph-preview": "Preview a rooted graph batch with explicit indexes",
                                                 "rooted-discovered-graph-apply": "Apply a graph batch with discovered indexes",
                                                 "rooted-discovered-graph-preview": "Preview a graph batch with discovered indexes",
                                                 "rooted-discovered-migrate-apply": "Build and commit discoverable indexes",
                                                 "rooted-discovered-migrate-preview": "Preview building discoverable indexes",
                                                 "rooted-edit-apply": "Apply structured rooted catalog edits",
                                                 "rooted-edit-preview": "Stage rooted catalog edits without committing",
                                                 "rooted-compact-apply": "Journal rooted leaf consolidation",
                                                 "rooted-compact-preview": "Preview rooted leaf consolidation",
                                                 "rooted-import": "Import SQLite into an empty rooted catalog"}[name])
        rooted.add_argument("path", help="Path to the rooted native catalog")
        if name == "rooted-export":
            rooted.add_argument("--output", required=True, help="New SQLite destination in a trusted directory")
        if name in ("rooted-compare", "rooted-discovered-compare"):
            rooted.add_argument("sqlite", help="SQLite database to compare")
        if name == "rooted-discovered-compare":
            rooted.add_argument("--max-children", type=int, required=True)
            rooted.add_argument("--max-scanned-edges", type=int, required=True)
            rooted.add_argument("--max-write-set-bytes", type=int, required=True)
        if name == "rooted-get":
            rooted.add_argument("batch", help="Native lookup JSON path, or - for standard input")
            rooted.add_argument("--max-requests", type=int, required=True)
        if name == "rooted-scan":
            rooted.add_argument("table", help="Logical catalog table name")
            rooted.add_argument("--lower", type=int, help="Inclusive logical-key lower bound")
            rooted.add_argument("--upper", type=int, help="Exclusive logical-key upper bound")
            rooted.add_argument("--max-results", type=int, required=True)
            rooted.add_argument("--page", action="store_true")
        if name == "rooted-nodes-inspect":
            rooted.add_argument("node_ids", type=int, nargs="+", help="Node IDs in request order")
            for option in ("nodes", "edges", "scanned-edges"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
        if name in ("rooted-function-inspect", "rooted-intention-graph"):
            rooted.add_argument("node_id", type=int, help="Root node ID")
            for option in ("nodes", "edges"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
        if name == "rooted-intention-graph":
            rooted.add_argument("--library", action="append", default=[], help="Library with published intentions")
        if name == "rooted-compile-c":
            rooted.add_argument("--profile", choices=("executable", "library"), default="executable")
        if name == "rooted-edges":
            rooted.add_argument("node_id", type=int, help="Node ID (0 for outgoing roots)")
            rooted.add_argument("--direction", choices=("outgoing", "incoming"), default="outgoing")
            rooted.add_argument("--kind", type=int, choices=(1, 2))
            rooted.add_argument("--max-scanned-edges", type=int, required=True)
            rooted.add_argument("--max-edges", type=int, required=True)
            rooted.add_argument("--page", action="store_true")
            rooted.add_argument("--cursor", nargs="+", type=int, help="Inclusive continuation cursor")
        if name in ("rooted-indexed-edges", "rooted-discovered-edges"):
            rooted.add_argument("node_id", type=int, help="Node ID (0 for outgoing roots)")
            if name == "rooted-indexed-edges":
                rooted.add_argument("--outgoing-root", type=int, required=True)
                rooted.add_argument("--incoming-root", type=int, required=True)
            else:
                rooted.add_argument("--max-write-set-bytes", type=int, required=True)
            rooted.add_argument("--direction", choices=("outgoing", "incoming"), default="outgoing")
            rooted.add_argument("--kind", type=int, choices=(1, 2))
            rooted.add_argument("--max-children", type=int, required=True)
            rooted.add_argument("--max-scanned-edges", type=int, required=True)
            rooted.add_argument("--max-scanned-index-keys", type=int, required=True)
            rooted.add_argument("--max-results", type=int, required=True)
            rooted.add_argument("--cursor", nargs="+", type=int, help="Inclusive continuation cursor")
        if name in ("rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                    "rooted-discovered-graph-apply", "rooted-discovered-graph-preview",
                    "rooted-discovered-migrate-apply", "rooted-discovered-migrate-preview"):
            if name.startswith("rooted-indexed-"):
                rooted.add_argument("--outgoing-root", type=int, required=True)
                rooted.add_argument("--incoming-root", type=int, required=True)
            rooted.add_argument("--max-children", type=int, required=True)
            rooted.add_argument("--max-scanned-edges", type=int, required=True)
        if name == "rooted-graph-query-batch":
            rooted.add_argument("batch", help="Graph-query JSON path, or - for standard input")
            for option in ("requests", "total-results", "nodes", "edges"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
            rooted.add_argument("--max-node-intention-bytes", type=int)
        if name == "rooted-catalog-query-batch":
            rooted.add_argument("batch", help="Catalog-query JSON path, or - for standard input")
            for option in ("requests", "total-results"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
            rooted.add_argument("--max-total-scanned-edges", type=int)
        if name in ("rooted-graph-apply", "rooted-graph-preview", "rooted-indexed-graph-apply",
                    "rooted-indexed-graph-preview", "rooted-discovered-graph-apply",
                    "rooted-discovered-graph-preview", "rooted-edit-apply", "rooted-edit-preview"):
            rooted.add_argument("batch", help="Edit batch JSON path, or - for standard input")
            for option in ("edits", "edit-bytes"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
            if name in ("rooted-graph-apply", "rooted-graph-preview", "rooted-indexed-graph-apply",
                        "rooted-indexed-graph-preview", "rooted-discovered-graph-apply",
                        "rooted-discovered-graph-preview"):
                for option in ("operations", "touched-rows"):
                    rooted.add_argument(f"--max-{option}", type=int, required=True)
        if name == "rooted-import":
            rooted.add_argument("sqlite", help="Source SQLite database")
        if name in ("rooted-compact-apply", "rooted-compact-preview"):
            rooted.add_argument("table", type=int, help="Physical rooted table ID")
            rooted.add_argument("--start-key", type=int, default=1, help="Inclusive physical-key continuation")
            rooted.add_argument("--max-pairs", type=int, required=True)
            rooted.add_argument("--max-merges", type=int, required=True)
        if name in ("rooted-graph-apply", "rooted-graph-preview", "rooted-indexed-graph-apply",
                    "rooted-indexed-graph-preview", "rooted-discovered-graph-apply",
                    "rooted-discovered-graph-preview", "rooted-discovered-migrate-apply",
                    "rooted-discovered-migrate-preview", "rooted-edit-apply", "rooted-edit-preview",
                    "rooted-compact-apply", "rooted-compact-preview", "rooted-import"):
            for option in ("write-set-bytes", "staged-pages"):
                rooted.add_argument(f"--max-{option}", type=int, required=True)
        if name in ("rooted-graph-apply", "rooted-indexed-graph-apply", "rooted-discovered-graph-apply",
                    "rooted-discovered-migrate-apply", "rooted-edit-apply",
                    "rooted-compact-apply", "rooted-import"):
            rooted.add_argument("--temporary", required=True, help="New private journal filename")
            rooted.add_argument("--commit-journal", required=True, help="New published journal filename")
            rooted.add_argument("--transaction", type=int, required=True)
        rooted.add_argument("--identity", type=int, required=True)
        rooted.add_argument("--journal", required=True, help="Exact prior recovery journal filename")
        rooted.add_argument("--table-count", type=int, choices=(9, 10), default=9)
        if name in ("rooted-validate", "rooted-export", "rooted-compare", "rooted-discovered-compare", "rooted-import",
                    "rooted-edit-apply", "rooted-edit-preview", "rooted-compact-apply", "rooted-compact-preview"):
            rooted.add_argument("--profile", choices=("draft", "executable", "library"), default="draft")
        rooted.add_argument("--capacity", type=int, default=16, help="Read write-set capacity")
        rooted.add_argument("--cache-capacity", type=int, default=2)
        rooted.add_argument("--other-page", type=int, action="append", default=[],
                            help="Additional reserved page ID; repeat for each page")
        for option in ("directory-pages", "ranges", "file-pages", "owned-pages", "value-bytes",
                       "records", "total-bytes"):
            rooted.add_argument(f"--max-{option}", type=int, required=True)
        rooted.add_argument("--build-root", required=True)
        rooted.add_argument("--build-name", required=True)
        rooted.add_argument("--cc", default="cc")
        rooted.add_argument("--ar", default="ar")
    for name in ("init", "migrate", "validate", "edges", "edges-batch", "graph-query-batch", "export", "import", "example",
                 "compile-c", "build", "library-id", "library-export", "library-bind",
                 "library-info", "library-build", "example-library", "example-consumer",
                 "example-io", "example-binary", "example-control", "intention-set", "intention-graph",
                 "library-intentions", "stdlib-source", "graph-apply", "function-inspect", "node-inspect", "nodes-inspect", "nodes-search",
                 "migration-preflight", "migration-plan", "native-migrate", "native-export", "native-compare", "native-apply",
                 "native-get", "native-scan", "native-edges", "native-edges-batch", "native-graph-query-batch", "native-node-inspect", "native-nodes-inspect", "native-nodes-search",
                 "native-graph-apply", "native-graph-preview", "native-edit-preview", "native-graph-plan", "native-edit-plan", "native-resize", "native-capacity", "native-compile-c", "native-validate", "native-function-inspect",
                 "native-intention-graph"):
        command = commands.add_parser(name)
        command.add_argument("path", help=("Path to the compiled library" if name == "library-intentions"
                                           else "Path to the native catalog" if name in ("native-export", "native-compare", "native-apply", "native-get", "native-scan", "native-edges", "native-edges-batch", "native-graph-query-batch", "native-node-inspect", "native-nodes-inspect", "native-nodes-search", "native-graph-apply", "native-graph-preview", "native-edit-preview", "native-graph-plan", "native-edit-plan", "native-resize", "native-capacity", "native-compile-c", "native-validate", "native-function-inspect", "native-intention-graph")
                                           else "Path to the SQLite code database"))
        if name in ("migration-preflight", "migration-plan", "native-migrate", "native-export", "native-compare", "native-apply", "native-get", "native-scan", "native-edges", "native-edges-batch", "native-graph-query-batch", "native-node-inspect", "native-nodes-inspect", "native-nodes-search", "native-graph-apply", "native-graph-preview", "native-edit-preview", "native-resize", "native-capacity", "native-compile-c", "native-validate", "native-function-inspect", "native-intention-graph"):
            command.add_argument("--table-count", type=int, choices=(9, 10), default=9,
                                 help="Native catalog layout (default: 9; use 10 for byte constants)")
        if name in ("nodes-search", "native-nodes-search"):
            command.add_argument("--lower", type=int, help="Inclusive minimum node ID")
            command.add_argument("--upper", type=int, help="Exclusive maximum node ID")
            command.add_argument("--kind", type=int, help="Signed node kind ID")
            command.add_argument("--activated", type=int, choices=(0, 1), help="Activation flag")
            command.add_argument("--intention", help="Case-sensitive intention substring")
            command.add_argument("--max-results", type=int, required=True, help="Maximum number of matching nodes")
            command.add_argument("--max-scanned-nodes", type=int, help="Maximum node records consumed")
        if name in ("edges-batch", "native-edges-batch", "graph-query-batch", "native-graph-query-batch"):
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
        elif name == "build":
            command.add_argument("--name", required=True, help="Unique test version name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--windows", action="store_true", help="Require a Windows .exe")
            command.add_argument("--library", action="append", default=[], help="Library manifest")
            command.add_argument("--ar", default="ar", help="Archiver for standard libraries")
            command.add_argument("--link", choices=("shared", "static"), default="shared",
                                 help="Standard-library linkage (default: shared)")
        elif name == "library-build":
            command.add_argument("--name", required=True, help="Unique library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Static archiver executable")
            command.add_argument("--link", choices=("shared", "static"), default="shared",
                                 help="Library linkage (default: shared)")
            command.add_argument("--library", action="append", default=[], help="Dependency manifest")
        elif name == "library-id":
            command.add_argument("library_id", type=int)
        elif name == "stdlib-source":
            command.add_argument("library_id", type=int, help="Experimental source-library ID")
        elif name == "graph-apply":
            command.add_argument("batch", help="Graph-batch JSON path, or - for standard input")
            command.add_argument("--preview", action="store_true",
                                 help="Validate and roll back the batch; returned IDs are provisional")
            command.add_argument("--max-operations", type=int, help="Maximum top-level graph operations")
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
        elif name in ("migration-plan", "native-migrate"):
            command.add_argument("--directory", required=True, help="Trusted destination directory")
            command.add_argument("--name", required=True, help="New native database filename")
            command.add_argument("--identity", type=int, required=True, help="Positive native database identity")
            command.add_argument("--first-transaction", type=int, required=True,
                                 help="First reserved positive transaction ID")
            command.add_argument("--capacity", type=int,
                                 help="Write-set page capacity (default: scaled to the source size)")
            command.add_argument("--growth-steps", type=int, default=4, help="Maximum growth retries")
            command.add_argument("--cache-capacity", type=int, default=1, help="Page-cache slots")
            command.add_argument("--max-record-bytes", type=int, help="Maximum record allocation")
            if name == "native-migrate":
                command.add_argument("--build-root", required=True, help="Trusted build output directory")
                command.add_argument("--build-name", required=True, help="Fresh native library build name")
                command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                     help="C compiler executable")
                command.add_argument("--ar", default="ar", help="Archiver executable")
        elif name in ("native-export", "native-compare", "native-get", "native-scan", "native-edges", "native-edges-batch", "native-graph-query-batch", "native-node-inspect", "native-nodes-inspect", "native-nodes-search", "native-graph-preview", "native-edit-preview", "native-compile-c", "native-validate", "native-function-inspect", "native-intention-graph"):
            if name == "native-export":
                command.add_argument("--output", required=True, help="New SQLite destination file")
            elif name == "native-compare":
                command.add_argument("--sqlite", required=True, help="SQLite database to compare against")
            elif name == "native-get":
                command.add_argument("batch", help="Native lookup JSON path, or - for standard input")
                command.add_argument("--max-requests", type=int, help="Maximum number of lookup keys")
            elif name == "native-scan":
                command.add_argument("table", help="Logical catalog table name")
                command.add_argument("--lower", type=int, help="Inclusive logical-key lower bound")
                command.add_argument("--upper", type=int, help="Exclusive logical-key upper bound")
                command.add_argument("--max-results", type=int, required=True, help="Maximum number of result rows")
                command.add_argument("--page", action="store_true", help="Return a continuation key instead of rejecting excess rows")
            elif name == "native-edges":
                command.add_argument("node_id", type=int, help="Node ID (0 is valid for outgoing root edges)")
                command.add_argument("--direction", choices=("outgoing", "incoming"), default="outgoing")
                command.add_argument("--kind", type=int, choices=(1, 2), help="Filter by containment (1) or reference (2)")
                command.add_argument("--max-edges", type=int, help="Maximum matching edges; reject excess")
                command.add_argument("--page", action="store_true", help="Return a page with a continuation cursor")
                command.add_argument("--cursor", nargs="+", type=int, help="Inclusive continuation cursor")
            elif name in ("native-edges-batch", "native-graph-query-batch"):
                command.add_argument("--max-nodes", type=int, required=True, help="Maximum indexed node records")
                command.add_argument("--max-edges", type=int, required=True, help="Maximum indexed edge records")
                if name == "native-graph-query-batch":
                    command.add_argument("--max-node-intention-bytes", type=int,
                                         help="Maximum retained UTF-8 bytes in node intentions")
            elif name == "native-graph-preview":
                command.add_argument("batch", help="Graph-batch JSON path, or - for standard input")
                command.add_argument("--max-changes", type=int, help="Maximum changed physical records")
                command.add_argument("--max-operations", type=int, help="Maximum top-level graph operations")
                command.add_argument("--max-touched-rows", type=int, help="Maximum distinct logical rows touched")
                command.add_argument("--max-catalog-records", type=int, help="Maximum original catalog records")
                command.add_argument("--max-catalog-bytes", type=int, help="Maximum original record payload bytes")
                command.add_argument("--stage-native", action="store_true",
                                     help="Stage and validate native pages without publishing them")
            elif name == "native-edit-preview":
                command.add_argument("batch", help="Native edit JSON path, or - for standard input")
                command.add_argument("--max-edits", type=int, help="Maximum number of edits")
                command.add_argument("--semantic-profile", choices=("executable", "library"))
            elif name == "native-node-inspect":
                command.add_argument("node_id", type=int, help="Node ID")
                command.add_argument("--max-edges", type=int, help="Maximum total incoming and outgoing edges")
            elif name == "native-nodes-inspect":
                command.add_argument("node_ids", type=int, nargs="+", help="Node IDs in request order")
                command.add_argument("--max-nodes", type=int, help="Maximum number of requested nodes")
                command.add_argument("--max-edges", type=int, help="Maximum incoming and outgoing edges per node")
            elif name == "native-function-inspect":
                command.add_argument("node_id", type=int, help="Function definition node ID")
                command.add_argument("--max-nodes", type=int, help="Maximum distinct nodes visited")
                command.add_argument("--max-edges", type=int, help="Maximum distinct edges read")
            elif name == "native-intention-graph":
                command.add_argument("node_id", type=int, help="Root node ID")
                command.add_argument("--library", action="append", default=[],
                                     help="Shared library containing published intentions")
                command.add_argument("--max-nodes", type=int, help="Maximum reachable local nodes")
                command.add_argument("--max-edges", type=int, help="Maximum outgoing edges of reachable local nodes")
            elif name in ("native-compile-c", "native-validate"):
                command.add_argument("--profile", choices=("executable", "library"), default="executable")
            if name in ("native-edges", "native-node-inspect", "native-nodes-inspect"):
                command.add_argument("--max-scanned-edges", type=int, help="Maximum edge records scanned")
            command.add_argument("--journal", required=True, help="Exact native catalog journal filename")
            command.add_argument("--identity", type=int, required=True, help="Native database identity")
            command.add_argument("--capacity", type=int, default=16, help="Write-set page capacity")
            command.add_argument("--cache-capacity", type=int, default=1, help="Page-cache slots")
            command.add_argument("--max-record-bytes", type=int, help="Maximum record allocation")
            if name in ("native-compile-c", "native-validate", "native-function-inspect", "native-intention-graph"):
                command.add_argument("--max-catalog-records", type=int, help="Maximum original catalog records")
                command.add_argument("--max-catalog-bytes", type=int, help="Maximum original record payload bytes")
            if name in ("native-export", "native-compare"):
                command.add_argument("--max-catalog-records", type=int, help="Maximum native catalog records")
                command.add_argument("--max-catalog-bytes", type=int, help="Maximum native record payload bytes")
            command.add_argument("--build-root", required=True, help="Trusted build output directory")
            command.add_argument("--build-name", required=True, help="Fresh native library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Archiver executable")
        elif name == "native-capacity":
            command.add_argument("--identity", type=int, required=True, help="Native database identity")
            command.add_argument("--journal", required=True, help="Exact prior journal filename")
            command.add_argument("--routing", action="store_true", help="Include per-table routing entry headroom")
            command.add_argument("--capacity", type=int, default=16, help="Validation write-set page capacity")
            command.add_argument("--cache-capacity", type=int, default=1, help="Page-cache slots")
            command.add_argument("--build-root", required=True, help="Trusted build output directory")
            command.add_argument("--build-name", required=True, help="Fresh native library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc", help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Archiver executable")
        elif name == "native-resize":
            command.add_argument("--identity", type=int, required=True, help="Native database identity")
            command.add_argument("--recovery-journal", help="Exact prior journal filename (default: --journal)")
            command.add_argument("--temporary", required=True, help="New private journal filename")
            command.add_argument("--journal", required=True, help="New published journal filename")
            command.add_argument("--transaction", type=int, required=True, help="Positive transaction ID")
            resize = command.add_mutually_exclusive_group(required=True)
            resize.add_argument("--add-pages", type=int, help="Number of free pages to append")
            resize.add_argument("--remove-pages", type=int, help="Number of free tail pages to remove")
            resize.add_argument("--trim-free-tail", action="store_true", help="Remove currently free tail pages")
            command.add_argument("--max-pages", type=int, help="Maximum pages to remove with --trim-free-tail")
            command.add_argument("--capacity", type=int, default=16, help="Validation write-set page capacity")
            command.add_argument("--cache-capacity", type=int, default=1, help="Page-cache slots")
            command.add_argument("--build-root", required=True, help="Trusted build output directory")
            command.add_argument("--build-name", required=True, help="Fresh native library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc", help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Archiver executable")
        elif name in ("native-graph-plan", "native-edit-plan"):
            command.add_argument("--recovery-journal", required=True, help="Exact prior journal filename")
            command.add_argument("--temporary", required=True, help="First private journal filename")
            command.add_argument("--journal", required=True, help="First published journal filename")
            command.add_argument("--transaction", type=int, required=True, help="First positive transaction ID")
            command.add_argument("--growth-pages", type=int, action="append", required=True,
                                 help="Pages to add per growth step; repeat for further retries")
        elif name in ("native-apply", "native-graph-apply"):
            command.add_argument("batch", help=("Graph batch JSON path, or - for standard input"
                                               if name == "native-graph-apply" else
                                               "Native edit JSON path, or - for standard input"))
            command.add_argument("--identity", type=int, required=True, help="Native database identity")
            command.add_argument("--recovery-journal",
                                 help="Exact prior journal filename (default: --journal)")
            command.add_argument("--temporary", required=True, help="New private journal filename")
            command.add_argument("--journal", required=True, help="New published journal filename")
            command.add_argument("--transaction", type=int, required=True, help="Positive transaction ID")
            command.add_argument("--capacity", type=int, default=16, help="Write-set page capacity")
            command.add_argument("--cache-capacity", type=int, default=1, help="Page-cache slots")
            command.add_argument("--max-record-bytes", type=int, help="Maximum record allocation")
            if name == "native-apply":
                command.add_argument("--max-edits", type=int, help="Maximum number of edits")
                command.add_argument("--semantic-profile", choices=("executable", "library"))
            else:
                command.add_argument("--max-changes", type=int, help="Maximum number of changed physical records")
                command.add_argument("--max-operations", type=int, help="Maximum top-level graph operations")
                command.add_argument("--max-touched-rows", type=int, help="Maximum distinct logical rows touched")
                command.add_argument("--max-catalog-records", type=int, help="Maximum original catalog records")
                command.add_argument("--max-catalog-bytes", type=int, help="Maximum original record payload bytes")
            command.add_argument("--growth-pages", type=int, action="append",
                                 help="Opt in to growth and retry; repeat for further growth steps")
            command.add_argument("--build-root", required=True, help="Trusted build output directory")
            command.add_argument("--build-name", required=True, help="Fresh native library build name")
            command.add_argument("--cc", default="gcc" if os.name == "nt" else "cc",
                                 help="C compiler executable")
            command.add_argument("--ar", default="ar", help="Archiver executable")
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
            print(json.dumps(store.apply(document, max_operations=args.max_operations), indent=2))
            return 0
        if args.command not in _STORE_READS and args.command != "graph-apply":
            raise ValueError(f"{args.command} is not supported on a GUBID database; "
                             "change it with graph-apply")
        with store.snapshot() as snapshot:
            args.path = snapshot
            return _dispatch(args)
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


def _dispatch(args):
    try:
        if args.command == "store-create":
            from .store import Store

            records = Store.create(args.path, args.directory, cc=args.cc, ar=args.ar)
            print(json.dumps({"format": "gubid-store-result", "version": 1,
                              "directory": args.directory, "records": records}, indent=2))
            return 0
        if args.command == "store-check":
            raise ValueError("Not a GUBID database directory")
        if args.command == "rooted-capacity":
            from .native_bitmap_directory import inspect_rooted_bitmap_capacity
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _invoke, _require_posix_publication)

            path = os.path.abspath(args.path)
            directory, database_name = os.path.split(path)
            _catalog_names(directory, (database_name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            for value in (args.capacity, args.max_directory_pages, args.max_ranges,
                          args.max_file_pages, args.max_owned_pages):
                if not 1 <= value < 2**63:
                    raise ValueError("Invalid rooted capacity limit")
            if any(not 2 <= page < 2**63 for page in args.other_page):
                raise ValueError("Invalid reserved page ID")
            _require_posix_publication()
            runtime = _build_rooted_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=database_name,
                                        journal_name=args.journal) as recovered:
                write_set = _invoke(runtime, 18, 1, recovered.cache, args.capacity)
                try:
                    report = inspect_rooted_bitmap_capacity(
                        runtime, write_set, other_pages=args.other_page,
                        max_directory_pages=args.max_directory_pages, max_ranges=args.max_ranges,
                        max_file_pages=args.max_file_pages, max_owned_pages=args.max_owned_pages)
                finally:
                    _invoke(runtime, 18, 2, write_set)
            print(json.dumps({"format": "gubid-rooted-capacity", "version": 1,
                              "source": path, **report}, indent=2, ensure_ascii=True))
            return 0
        if args.command == "rooted-migrate":
            from .native_bitmap_directory import migrate_snapshot_to_rooted_bitmap_catalog
            from .native_catalog import _cache_arguments, _catalog_names, _require_posix_publication

            source = os.path.abspath(args.path)
            directory = os.path.abspath(args.directory)
            names = (args.private_name, args.destination_name, args.bootstrap_temporary_name,
                     args.bootstrap_journal_name, args.import_temporary_name, args.import_journal_name)
            _catalog_names(directory, names)
            _cache_arguments(1, args.cache_capacity, args.identity)
            if os.path.realpath(source) in tuple(os.path.realpath(os.path.join(directory, name)) for name in names):
                raise ValueError("SQLite source must differ from the rooted migration files")
            _require_posix_publication()
            with CatalogSnapshot(source, table_count=args.table_count, multi_bitmap=True) as snapshot:
                runtime = _build_rooted_runtime(args)
                report = migrate_snapshot_to_rooted_bitmap_catalog(
                    runtime, snapshot, directory_path=directory, private_name=args.private_name,
                    destination_name=args.destination_name, bootstrap_temporary_name=args.bootstrap_temporary_name,
                    bootstrap_journal_name=args.bootstrap_journal_name, import_temporary_name=args.import_temporary_name,
                    import_journal_name=args.import_journal_name, identity=args.identity,
                    bootstrap_transaction=args.bootstrap_transaction, import_transaction=args.import_transaction,
                    page_count=args.page_count, capacity=args.capacity, cache_capacity=args.cache_capacity,
                    profile=args.profile, max_directory_pages=args.max_directory_pages, max_ranges=args.max_ranges,
                    max_file_pages=args.max_file_pages, max_owned_pages=args.max_owned_pages,
                    max_write_set_bytes=args.max_write_set_bytes, max_staged_pages=args.max_staged_pages,
                    max_value_bytes=args.max_value_bytes, max_records=args.max_records, max_total_bytes=args.max_total_bytes)
            print(json.dumps({"format": "gubid-rooted-migration-result", "version": 1, "source": source,
                              "destination": os.path.join(directory, args.destination_name),
                              "journal_name": args.import_journal_name, **report}, indent=2, ensure_ascii=True))
            return 0
        if args.command == "rooted-create":
            from .native_bitmap_directory import create_empty_rooted_bitmap_catalog
            from .native_catalog import _cache_arguments, _catalog_names, _require_posix_publication

            path = os.path.abspath(args.path)
            directory, database_name = os.path.split(path)
            _catalog_names(directory, (database_name, args.temporary, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _require_posix_publication()
            runtime = _build_rooted_runtime(args)
            report = create_empty_rooted_bitmap_catalog(
                runtime, directory_path=directory, database_name=database_name, temporary_name=args.temporary,
                journal_name=args.journal, identity=args.identity, transaction=args.transaction,
                page_count=args.page_count, capacity=args.capacity, cache_capacity=args.cache_capacity,
                table_count=args.table_count, max_directory_pages=args.max_directory_pages,
                max_ranges=args.max_ranges, max_file_pages=args.max_file_pages, max_owned_pages=args.max_owned_pages,
                max_write_set_bytes=args.max_write_set_bytes, max_staged_pages=args.max_staged_pages)
            print(json.dumps({"format": "gubid-rooted-create-result", "version": 1,
                              "destination": path, "journal_name": args.journal, **report},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command in ("rooted-validate", "rooted-export", "rooted-compare", "rooted-discovered-compare",
                            "rooted-get", "rooted-scan",
                            "rooted-nodes-inspect", "rooted-function-inspect", "rooted-intention-graph",
                            "rooted-compile-c", "rooted-edges", "rooted-indexed-edges", "rooted-discovered-edges",
                            "rooted-graph-query-batch", "rooted-catalog-query-batch", "rooted-graph-apply",
                            "rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                            "rooted-discovered-graph-apply", "rooted-discovered-graph-preview",
                            "rooted-discovered-migrate-apply", "rooted-discovered-migrate-preview",
                            "rooted-edit-apply", "rooted-edit-preview",
                            "rooted-compact-apply", "rooted-compact-preview",
                            "rooted-graph-preview", "rooted-import"):
            from .native_bitmap_directory import (RootedCatalogReadView, RootedGraphReadSnapshot,
                                                  commit_rooted_bitmap_catalog,
                                                  commit_rooted_bitmap_indexed_catalog,
                                                  commit_discoverable_rooted_bitmap_catalog,
                                                  compact_rooted_bitmap_tree_page,
                                                  compile_rooted_bitmap_executable, compile_rooted_bitmap_library,
                                                  discovered_rooted_bitmap_indexed_graph_edges_page,
                                                  export_rooted_bitmap_catalog_sqlite,
                                                  get_rooted_bitmap_catalog_rows, import_snapshot_to_rooted_bitmap_catalog,
                                                  inspect_rooted_bitmap_function, inspect_rooted_bitmap_intention_graph,
                                                  inspect_rooted_bitmap_nodes,
                                                  rooted_bitmap_graph_edges,
                                                  rooted_bitmap_graph_edges_page,
                                                  rooted_bitmap_indexed_graph_edges_page,
                                                  scan_rooted_bitmap_catalog_rows, stage_rooted_bitmap_catalog_edits,
                                                  stage_rooted_bitmap_graph_batch,
                                                  stage_rooted_bitmap_indexed_graph_batch,
                                                  stage_discoverable_rooted_bitmap_graph_batch,
                                                  stage_discoverable_rooted_bitmap_indexes,
                                                  validate_rooted_bitmap_catalog,
                                                  verify_discovered_rooted_bitmap_catalog_snapshot,
                                                  verify_rooted_bitmap_catalog_snapshot)
            from .native_catalog import (NativeCatalogJournal, RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _invoke, _require_posix_publication)

            path = os.path.abspath(args.path)
            directory, database_name = os.path.split(path)
            _catalog_names(directory, (database_name, args.journal))
            if args.command == "rooted-export":
                output = os.path.abspath(args.output)
                if os.path.realpath(output) in (os.path.realpath(path),
                                               os.path.realpath(os.path.join(directory, args.journal))):
                    raise ValueError("SQLite destination must differ from the catalog and recovery journal")
            if args.command == "rooted-discovered-compare":
                if (not 0 <= args.max_children < 2**63 or not 0 <= args.max_scanned_edges < 2**63 or
                        not 1 <= args.max_write_set_bytes < 2**63):
                    raise ValueError("Invalid versioned catalog comparison limits")
            if args.command == "rooted-edges":
                from .edge_page import validate_edge_page

                incoming = args.direction == "incoming"
                if args.page:
                    validate_edge_page(args.node_id, incoming, args.kind, args.max_edges, args.cursor)
                elif args.cursor is not None:
                    raise ValueError("A cursor requires --page")
                elif not (1 if incoming else 0) <= args.node_id < 2**63:
                    raise ValueError("Invalid graph node ID")
                if not 0 <= args.max_scanned_edges < 2**63 or not 0 <= args.max_edges < 2**63:
                    raise ValueError("Invalid graph edge limit")
            if args.command in ("rooted-indexed-edges", "rooted-discovered-edges"):
                from .edge_page import validate_edge_page

                incoming = args.direction == "incoming"
                validate_edge_page(args.node_id, incoming, args.kind, args.max_results, args.cursor)
                if (args.command == "rooted-indexed-edges" and
                        (not 2 <= args.outgoing_root < 2**63 or not 2 <= args.incoming_root < 2**63 or
                         args.outgoing_root == args.incoming_root)):
                    raise ValueError("Invalid adjacency index root IDs")
                if args.command == "rooted-discovered-edges" and not 1 <= args.max_write_set_bytes < 2**63:
                    raise ValueError("Write-set byte limit must be a positive int64")
                if any(not 0 <= value < 2**63 for value in
                       (args.max_children, args.max_scanned_edges, args.max_scanned_index_keys)):
                    raise ValueError("Invalid indexed graph edge limit")
            if args.command in ("rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                                "rooted-discovered-graph-apply", "rooted-discovered-graph-preview",
                                "rooted-discovered-migrate-apply", "rooted-discovered-migrate-preview"):
                if (args.command.startswith("rooted-indexed-") and
                        (not 2 <= args.outgoing_root < 2**63 or not 2 <= args.incoming_root < 2**63 or
                         args.outgoing_root == args.incoming_root)):
                    raise ValueError("Invalid adjacency index root IDs")
                if any(not 0 <= value < 2**63 for value in (args.max_children, args.max_scanned_edges)):
                    raise ValueError("Invalid indexed graph limit")
            if args.command == "rooted-get":
                if not 0 <= args.max_requests < 2**63:
                    raise ValueError("Invalid rooted catalog request limit")
                if args.batch == "-":
                    lookup_document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        lookup_document = json.load(source)
                keys = _native_lookup_keys(lookup_document, args.table_count, args.max_requests)
            if args.command == "rooted-scan":
                from .migration import encode_catalog_key

                if not (1 if args.page else 0) <= args.max_results < 2**63:
                    raise ValueError("Invalid rooted catalog scan limit")
                encode_catalog_key(args.table, 0 if args.table == "edges" else 1, table_count=args.table_count)
                for bound in (args.lower, args.upper):
                    if bound is not None:
                        encode_catalog_key(args.table, bound, table_count=args.table_count)
            if args.command == "rooted-nodes-inspect":
                if (any(not 0 <= value < 2**63 for value in (args.max_nodes, args.max_edges, args.max_scanned_edges))
                        or len(args.node_ids) > args.max_nodes
                        or any(not 1 <= node_id < 2**63 for node_id in args.node_ids)):
                    raise ValueError("Invalid rooted node inspection request or limits")
            if args.command in ("rooted-function-inspect", "rooted-intention-graph"):
                from .helper import _validate_function_inspection

                _validate_function_inspection(args.node_id, args.max_nodes, args.max_edges)
            if args.command == "rooted-graph-query-batch":
                for value in (args.max_nodes, args.max_edges):
                    if not 0 <= value < 2**63:
                        raise ValueError("Invalid graph snapshot limit")
                if args.max_node_intention_bytes is not None and not 0 <= args.max_node_intention_bytes < 2**63:
                    raise ValueError("Invalid node intention byte limit")
                if args.batch == "-":
                    query_document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        query_document = json.load(source)
                requests = _graph_query_requests(query_document, args.max_requests, args.max_total_results)
            if args.command == "rooted-catalog-query-batch":
                if args.batch == "-":
                    query_document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        query_document = json.load(source)
                requests = _rooted_catalog_query_requests(
                    query_document, args.table_count, args.max_requests, args.max_total_results,
                    args.max_total_scanned_edges)
            if args.command in ("rooted-graph-apply", "rooted-graph-preview", "rooted-indexed-graph-apply",
                                "rooted-indexed-graph-preview", "rooted-discovered-graph-apply",
                                "rooted-discovered-graph-preview", "rooted-discovered-migrate-apply",
                                "rooted-discovered-migrate-preview", "rooted-edit-apply",
                                "rooted-edit-preview", "rooted-compact-apply", "rooted-compact-preview",
                                "rooted-import"):
                if not 1 <= args.max_write_set_bytes < 2**63:
                    raise ValueError("Write-set byte limit must be a positive int64")
                if not 0 <= args.max_staged_pages < 2**63:
                    raise ValueError("Invalid staged-page limit")
            if args.command in ("rooted-graph-apply", "rooted-indexed-graph-apply",
                                "rooted-discovered-graph-apply", "rooted-edit-apply",
                                "rooted-discovered-migrate-apply",
                                "rooted-compact-apply", "rooted-import"):
                _catalog_names(directory, (database_name, args.journal, args.temporary))
                _catalog_names(directory, (database_name, args.temporary, args.commit_journal))
                if not 1 <= args.transaction < 2**63:
                    raise ValueError("Transaction must be a positive int64")
            if args.command in ("rooted-compact-apply", "rooted-compact-preview"):
                if not 1 <= args.table <= args.table_count or any(
                        not 1 <= number < 2**63 for number in (args.start_key, args.max_pairs, args.max_merges)):
                    raise ValueError("Invalid rooted compaction table or limits")
            if args.command in ("rooted-import", "rooted-compare", "rooted-discovered-compare"):
                sqlite_path = os.path.abspath(args.sqlite)
                forbidden_names = (database_name, args.journal)
                if args.command == "rooted-import":
                    forbidden_names += (args.temporary, args.commit_journal)
                if os.path.realpath(sqlite_path) in tuple(
                        os.path.realpath(os.path.join(directory, name))
                        for name in forbidden_names):
                    raise ValueError("SQLite source must differ from the catalog and journal files")
            if args.command in ("rooted-graph-apply", "rooted-graph-preview", "rooted-indexed-graph-apply",
                                "rooted-indexed-graph-preview", "rooted-discovered-graph-apply",
                                "rooted-discovered-graph-preview"):
                from .helper import _validate_batch_document

                for value in (args.max_operations, args.max_touched_rows, args.max_edits, args.max_edit_bytes):
                    if not 0 <= value < 2**63:
                        raise ValueError("Invalid graph batch limit")
                if args.batch == "-":
                    document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        document = json.load(source)
                _validate_batch_document(document, max_operations=args.max_operations)
            if args.command in ("rooted-edit-apply", "rooted-edit-preview"):
                from .migration import encode_catalog_key, encode_catalog_row

                if not 0 <= args.max_edits < 2**63 or not 0 <= args.max_edit_bytes < 2**63:
                    raise ValueError("Invalid rooted edit limit")
                if args.batch == "-":
                    edit_document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        edit_document = json.load(source)
                logical_edits = _native_edits(edit_document, args.table_count, args.max_edits, args.max_value_bytes)
                edits = []
                for edit in logical_edits:
                    if edit["op"] == "put":
                        table, key, data = encode_catalog_row(edit["table"], edit["row"], table_count=args.table_count)
                        edits.append(("put", table, key, data))
                    else:
                        table, key = encode_catalog_key(edit["table"], edit["key"], table_count=args.table_count)
                        edits.append(("delete", table, key))
            _cache_arguments(1, args.cache_capacity, args.identity)
            if type(args.capacity) is not int or not 1 <= args.capacity < 2**63:
                raise ValueError("Write-set capacity must be a positive int64")
            for value, label in ((args.max_directory_pages, "directory pages"), (args.max_ranges, "ranges"),
                                 (args.max_file_pages, "file pages"), (args.max_owned_pages, "owned pages")):
                if type(value) is not int or not 1 <= value < 2**63:
                    raise ValueError(f"Invalid maximum {label}")
            for value, label in ((args.max_value_bytes, "value bytes"), (args.max_records, "records"),
                                 (args.max_total_bytes, "total bytes")):
                if type(value) is not int or not 0 <= value < 2**63:
                    raise ValueError(f"Invalid maximum {label}")
            if any(type(page) is not int or not 2 <= page < 2**63 for page in args.other_page):
                raise ValueError("Invalid reserved page ID")
            _require_posix_publication()
            runtime = _build_rooted_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=database_name,
                                        journal_name=args.journal) as recovered:
                write_set = _invoke(runtime, 18, 1, recovered.cache, args.capacity)
                try:
                    limits = dict(table_count=args.table_count, other_pages=args.other_page,
                                  max_directory_pages=args.max_directory_pages, max_ranges=args.max_ranges,
                                  max_file_pages=args.max_file_pages, max_owned_pages=args.max_owned_pages,
                                  max_value_bytes=args.max_value_bytes, max_records=args.max_records,
                                  max_total_bytes=args.max_total_bytes)
                    if args.command == "rooted-edges":
                        edge_args = dict(incoming=incoming, kind=args.kind, max_scanned_edges=args.max_scanned_edges)
                        if args.page:
                            rows, cursor = rooted_bitmap_graph_edges_page(
                                runtime, write_set, args.node_id, **limits, **edge_args,
                                max_results=args.max_edges, cursor=args.cursor)
                        else:
                            rows = rooted_bitmap_graph_edges(runtime, write_set, args.node_id, **limits,
                                                             **edge_args, max_edges=args.max_edges)
                    elif args.command == "rooted-indexed-edges":
                        rows, cursor = rooted_bitmap_indexed_graph_edges_page(
                            runtime, write_set, args.outgoing_root, args.incoming_root, args.node_id,
                            **limits, incoming=incoming, kind=args.kind, max_results=args.max_results,
                            cursor=args.cursor, max_children=args.max_children,
                            max_scanned_edges=args.max_scanned_edges,
                            max_scanned_index_keys=args.max_scanned_index_keys)
                    elif args.command == "rooted-discovered-edges":
                        rows, cursor = discovered_rooted_bitmap_indexed_graph_edges_page(
                            runtime, write_set, args.node_id, **limits, incoming=incoming, kind=args.kind,
                            max_results=args.max_results, cursor=args.cursor, max_children=args.max_children,
                            max_scanned_edges=args.max_scanned_edges, max_scanned_index_keys=args.max_scanned_index_keys,
                            max_write_set_bytes=args.max_write_set_bytes)
                    elif args.command == "rooted-get":
                        rows = get_rooted_bitmap_catalog_rows(runtime, write_set, keys, **limits,
                                                               max_requests=args.max_requests)
                        for (table, _), row in zip(keys, rows):
                            if table == "bytes_constants" and row is not None:
                                row["value"] = row["value"].hex()
                    elif args.command == "rooted-scan":
                        rows, next_lower = scan_rooted_bitmap_catalog_rows(
                            runtime, write_set, args.table, **limits, max_results=args.max_results,
                            page=args.page, lower=args.lower, upper=args.upper)
                        if args.table == "bytes_constants":
                            for row in rows:
                                row["value"] = row["value"].hex()
                    elif args.command == "rooted-nodes-inspect":
                        nodes = inspect_rooted_bitmap_nodes(runtime, write_set, args.node_ids, **limits,
                                                            max_nodes=args.max_nodes, max_edges=args.max_edges,
                                                            max_scanned_edges=args.max_scanned_edges)
                    elif args.command == "rooted-function-inspect":
                        report = inspect_rooted_bitmap_function(runtime, write_set, args.node_id, **limits,
                                                                max_nodes=args.max_nodes, max_edges=args.max_edges)
                    elif args.command == "rooted-intention-graph":
                        report = inspect_rooted_bitmap_intention_graph(
                            runtime, write_set, args.node_id, args.library, **limits,
                            max_nodes=args.max_nodes, max_edges=args.max_edges)
                    elif args.command == "rooted-compile-c":
                        compiler = (compile_rooted_bitmap_executable if args.profile == "executable"
                                    else compile_rooted_bitmap_library)
                        source = compiler(runtime, write_set, **limits)[0]
                    elif args.command == "rooted-graph-query-batch":
                        with RootedGraphReadSnapshot(
                                runtime, write_set, **limits, max_nodes=args.max_nodes, max_edges=args.max_edges,
                                include_nodes=True, include_edges=any(item["type"] == "edges" for item in requests),
                                max_node_intention_bytes=args.max_node_intention_bytes) as snapshot:
                            pages = _graph_queries(snapshot, requests)
                    elif args.command == "rooted-catalog-query-batch":
                        with RootedCatalogReadView(runtime, write_set, **limits) as view:
                            pages = _rooted_catalog_queries(view, requests)
                    elif args.command in ("rooted-graph-apply", "rooted-graph-preview",
                                          "rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                                          "rooted-discovered-graph-apply", "rooted-discovered-graph-preview"):
                        discovered = args.command.startswith("rooted-discovered-")
                        indexed = args.command.startswith("rooted-indexed-") or discovered
                        index_args = ((args.outgoing_root, args.incoming_root) if indexed and not discovered else ())
                        index_limits = (dict(max_children=args.max_children, max_scanned_edges=args.max_scanned_edges)
                                        if indexed else {})
                        stager = (stage_discoverable_rooted_bitmap_graph_batch if discovered else
                                  stage_rooted_bitmap_indexed_graph_batch if indexed else stage_rooted_bitmap_graph_batch)
                        report = stager(
                            runtime, write_set, *index_args, document, **limits, **index_limits,
                            max_write_set_bytes=args.max_write_set_bytes,
                            max_staged_pages=args.max_staged_pages, max_operations=args.max_operations,
                            max_touched_rows=args.max_touched_rows, max_edits=args.max_edits,
                            max_edit_bytes=args.max_edit_bytes)
                        if args.command.endswith("-preview"):
                            report["staged_pages"] = _invoke(runtime, 18, 3, write_set)
                        else:
                            profile = document.get("profile", "draft") if document.get("semantic", False) else "draft"
                            with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                                committer = (commit_discoverable_rooted_bitmap_catalog if discovered else
                                             commit_rooted_bitmap_indexed_catalog if indexed
                                             else commit_rooted_bitmap_catalog)
                                commit_limits = ({"max_write_set_bytes": args.max_write_set_bytes} if discovered else {})
                                report["committed_pages"] = committer(
                                    runtime, write_set, *index_args, journal.handle, args.transaction,
                                    **limits, **index_limits, profile=profile,
                                    directory_path=directory, database_name=database_name,
                                    temporary_name=args.temporary, journal_name=args.commit_journal,
                                    max_staged_pages=args.max_staged_pages, **commit_limits)
                    elif args.command in ("rooted-discovered-migrate-preview", "rooted-discovered-migrate-apply"):
                        index_limits = dict(max_children=args.max_children, max_scanned_edges=args.max_scanned_edges,
                                            max_write_set_bytes=args.max_write_set_bytes,
                                            max_staged_pages=args.max_staged_pages)
                        report = stage_discoverable_rooted_bitmap_indexes(runtime, write_set, **limits, **index_limits)
                        if args.command.endswith("-preview"):
                            report["staged_pages"] = _invoke(runtime, 18, 3, write_set)
                        else:
                            with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                                report["committed_pages"] = commit_discoverable_rooted_bitmap_catalog(
                                    runtime, write_set, journal.handle, args.transaction, **limits, **index_limits,
                                    directory_path=directory, database_name=database_name,
                                    temporary_name=args.temporary, journal_name=args.commit_journal)
                    elif args.command in ("rooted-edit-apply", "rooted-edit-preview"):
                        changes = stage_rooted_bitmap_catalog_edits(
                            runtime, write_set, edits, **limits, profile=args.profile,
                            max_write_set_bytes=args.max_write_set_bytes, max_staged_pages=args.max_staged_pages,
                            max_edits=args.max_edits, max_edit_bytes=args.max_edit_bytes)
                        report = {"results": changes}
                        if args.command == "rooted-edit-preview":
                            report["staged_pages"] = _invoke(runtime, 18, 3, write_set)
                        else:
                            with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                                report["committed_pages"] = commit_rooted_bitmap_catalog(
                                    runtime, write_set, journal.handle, args.transaction, **limits,
                                    profile=args.profile, directory_path=directory, database_name=database_name,
                                    temporary_name=args.temporary, journal_name=args.commit_journal,
                                    max_staged_pages=args.max_staged_pages)
                    elif args.command in ("rooted-compact-apply", "rooted-compact-preview"):
                        validate_rooted_bitmap_catalog(runtime, write_set, **limits, profile=args.profile)
                        directory_limits = {name: limits[name] for name in
                                            ("other_pages", "max_directory_pages", "max_ranges", "max_file_pages",
                                             "max_owned_pages")}
                        report = compact_rooted_bitmap_tree_page(
                            runtime, write_set, args.table, start_key=args.start_key,
                            max_pairs=args.max_pairs, max_merges=args.max_merges, **directory_limits,
                            max_write_set_bytes=args.max_write_set_bytes, max_staged_pages=args.max_staged_pages)
                        validate_rooted_bitmap_catalog(runtime, write_set, **limits, profile=args.profile)
                        if args.command == "rooted-compact-preview":
                            report["staged_pages"] = _invoke(runtime, 18, 3, write_set)
                        else:
                            with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                                report["committed_pages"] = commit_rooted_bitmap_catalog(
                                    runtime, write_set, journal.handle, args.transaction, **limits,
                                    profile=args.profile, directory_path=directory, database_name=database_name,
                                    temporary_name=args.temporary, journal_name=args.commit_journal,
                                    max_staged_pages=args.max_staged_pages)
                    elif args.command == "rooted-import":
                        import_limits = dict(limits)
                        del import_limits["table_count"]
                        with CatalogSnapshot(sqlite_path, table_count=args.table_count, multi_bitmap=True) as snapshot:
                            report = import_snapshot_to_rooted_bitmap_catalog(
                                runtime, snapshot, write_set, **import_limits, profile=args.profile,
                                max_write_set_bytes=args.max_write_set_bytes, max_staged_pages=args.max_staged_pages)
                        with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                            report["committed_pages"] = commit_rooted_bitmap_catalog(
                                runtime, write_set, journal.handle, args.transaction, **limits, profile=args.profile,
                                directory_path=directory, database_name=database_name,
                                temporary_name=args.temporary, journal_name=args.commit_journal,
                                max_staged_pages=args.max_staged_pages)
                    elif args.command in ("rooted-compare", "rooted-discovered-compare"):
                        compare_limits = dict(limits)
                        del compare_limits["table_count"]
                        with CatalogSnapshot(sqlite_path, table_count=args.table_count, multi_bitmap=True) as snapshot:
                            if args.command == "rooted-discovered-compare":
                                report = verify_discovered_rooted_bitmap_catalog_snapshot(
                                    runtime, snapshot, write_set, **compare_limits, profile=args.profile,
                                    max_children=args.max_children, max_scanned_edges=args.max_scanned_edges,
                                    max_write_set_bytes=args.max_write_set_bytes)
                            else:
                                report = verify_rooted_bitmap_catalog_snapshot(
                                    runtime, snapshot, write_set, **compare_limits, profile=args.profile)
                    elif args.command == "rooted-validate":
                        report = validate_rooted_bitmap_catalog(runtime, write_set, **limits, profile=args.profile)
                    else:
                        report = export_rooted_bitmap_catalog_sqlite(
                            runtime, write_set, output, **limits, profile=args.profile)
                finally:
                    _invoke(runtime, 18, 2, write_set)
            if args.command == "rooted-compile-c":
                sys.stdout.write(source)
                return 0
            if args.command == "rooted-edges":
                result = {"format": "gubid-rooted-edges", "version": 1, "source": path,
                          "node_id": args.node_id, "direction": args.direction, "edges": rows}
                if args.page:
                    result["cursor"] = cursor
            elif args.command == "rooted-indexed-edges":
                result = {"format": "gubid-rooted-indexed-edges", "version": 1, "source": path,
                          "node_id": args.node_id, "direction": args.direction, "edges": rows, "cursor": cursor}
            elif args.command == "rooted-discovered-edges":
                result = {"format": "gubid-rooted-discovered-edges", "version": 1, "source": path,
                          "node_id": args.node_id, "direction": args.direction, "edges": rows, "cursor": cursor}
            elif args.command == "rooted-get":
                result = {"format": "gubid-rooted-lookup-result", "version": 1, "source": path, "rows": rows}
            elif args.command == "rooted-scan":
                result = {"format": "gubid-rooted-scan-result", "version": 1, "source": path, "rows": rows}
                if args.page:
                    result["next_lower"] = next_lower
            elif args.command == "rooted-nodes-inspect":
                result = {"format": "gubid-rooted-nodes-inspection", "version": 1, "source": path, "nodes": nodes}
            elif args.command in ("rooted-function-inspect", "rooted-intention-graph"):
                result = report
            elif args.command == "rooted-graph-query-batch":
                result = {"format": "gubid-rooted-graph-query-results", "version": 1, "source": path, "pages": pages}
            elif args.command == "rooted-catalog-query-batch":
                result = {"format": "gubid-rooted-catalog-query-results", "version": 1,
                          "source": path, "results": pages}
            elif args.command == "rooted-graph-apply":
                result = {"format": "gubid-rooted-graph-batch-result", "version": 1,
                          "source": path, "journal_name": args.commit_journal, **report}
            elif args.command == "rooted-graph-preview":
                result = {"format": "gubid-rooted-graph-preview", "version": 1, "source": path, **report}
            elif args.command in ("rooted-indexed-graph-apply", "rooted-indexed-graph-preview",
                                  "rooted-discovered-graph-apply", "rooted-discovered-graph-preview"):
                prefix = "gubid-rooted-discovered" if args.command.startswith("rooted-discovered-") else "gubid-rooted-indexed"
                result = {"format": (f"{prefix}-graph-batch-result"
                                     if args.command.endswith("-apply") else f"{prefix}-graph-preview"),
                          "version": 1, "source": path, **report}
                if args.command.endswith("-apply"):
                    result["journal_name"] = args.commit_journal
            elif args.command in ("rooted-discovered-migrate-preview", "rooted-discovered-migrate-apply"):
                result = {"format": ("gubid-rooted-discovered-migration-result"
                                     if args.command.endswith("-apply") else
                                     "gubid-rooted-discovered-migration-preview"), "version": 1,
                          "source": path, **report}
                if args.command.endswith("-apply"):
                    result["journal_name"] = args.commit_journal
            elif args.command in ("rooted-edit-apply", "rooted-edit-preview"):
                result = {"format": ("gubid-rooted-edit-result" if args.command == "rooted-edit-apply"
                                     else "gubid-rooted-edit-preview"), "version": 1, "source": path, **report}
                if args.command == "rooted-edit-apply":
                    result["journal_name"] = args.commit_journal
            elif args.command in ("rooted-compact-apply", "rooted-compact-preview"):
                result = {"format": ("gubid-rooted-compact-result" if args.command == "rooted-compact-apply"
                                     else "gubid-rooted-compact-preview"), "version": 1, "source": path,
                          "table": args.table, "start_key": args.start_key, **report}
                if args.command == "rooted-compact-apply":
                    result["journal_name"] = args.commit_journal
            elif args.command == "rooted-import":
                result = {"format": "gubid-rooted-import-result", "version": 1, "source": sqlite_path,
                          "destination": path, "journal_name": args.commit_journal, **report}
            elif args.command in ("rooted-compare", "rooted-discovered-compare"):
                result = {"format": ("gubid-rooted-discovered-comparison" if args.command == "rooted-discovered-compare"
                                     else "gubid-rooted-comparison"), "version": 1, "source": path,
                          "sqlite": sqlite_path, **report}
            else:
                result = {"format": ("gubid-rooted-validation" if args.command == "rooted-validate"
                                     else "gubid-rooted-export"), "version": 1, "source": path, **report}
                if args.command == "rooted-export":
                    result["destination"] = output
            print(json.dumps(result, indent=2, ensure_ascii=True))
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
            print(json.dumps(apply_batch(args.path, document, preview=args.preview,
                                         max_operations=args.max_operations), indent=2))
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
        if args.command in ("native-graph-plan", "native-edit-plan"):
            from .native_catalog import plan_native_graph_growth

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            attempts = plan_native_graph_growth(
                directory_path=directory, database_name=name, recovery_journal_name=args.recovery_journal,
                temporary_name=args.temporary, journal_name=args.journal, first_transaction=args.transaction,
                growth_pages=args.growth_pages,
            )
            plan_format = ("gubid-native-graph-growth-plan" if args.command == "native-graph-plan"
                           else "gubid-native-edit-growth-plan")
            print(json.dumps({"format": plan_format, "version": 1,
                              "source": path, "recovery_journal": args.recovery_journal,
                              "attempts": attempts}, indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-capacity":
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _require_posix_publication, inspect_native_capacity)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Capacity must be a positive int64")
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                result = inspect_native_capacity(runtime, recovered.cache, args.capacity,
                                                 table_count=args.table_count, include_routing=args.routing)
            print(json.dumps({"format": "gubid-native-capacity", "version": 1, "source": path, **result},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-resize":
            from .migration import BITMAP_CAPACITY
            from .native_catalog import (NativeCatalogJournal, RecoveredNativeCatalog, _cache_arguments,
                                         _catalog_names, _require_posix_publication, count_native_catalog_nodes,
                                         grow_native_catalog, inspect_native_capacity, shrink_native_catalog)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            recovery_journal = args.journal if args.recovery_journal is None else args.recovery_journal
            _catalog_names(directory, (name, recovery_journal, args.temporary))
            _catalog_names(directory, (name, args.temporary, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            pages = args.add_pages if args.add_pages is not None else args.remove_pages
            if not args.trim_free_tail and not 1 <= pages <= BITMAP_CAPACITY:
                raise ValueError("Resize pages must fit the native bitmap capacity")
            if args.max_pages is not None and (not args.trim_free_tail or not 1 <= args.max_pages <= BITMAP_CAPACITY):
                raise ValueError("Maximum pages requires --trim-free-tail and must fit the native bitmap capacity")
            if not 1 <= args.capacity < 2**63 or not 1 <= args.transaction < 2**63:
                raise ValueError("Capacity and transaction must be positive int64 values")
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=recovery_journal) as recovered:
                if args.trim_free_tail:
                    stats = inspect_native_capacity(runtime, recovered.cache, args.capacity, table_count=args.table_count)
                    nodes, pages = stats["node_count"], stats["free_tail_pages"]
                    if args.max_pages is not None:
                        pages = min(pages, args.max_pages)
                else:
                    nodes = count_native_catalog_nodes(runtime, recovered.cache, args.capacity, table_count=args.table_count)
                if pages:
                    with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                        operation = grow_native_catalog if args.add_pages is not None else shrink_native_catalog
                        result = operation(runtime, recovered.cache, journal.handle, args.transaction, pages, nodes,
                                           directory_path=directory, database_name=name, temporary_name=args.temporary,
                                           journal_name=args.journal, table_count=args.table_count)
                    final_journal = args.journal
                else:
                    result, final_journal = 0, recovery_journal
            print(json.dumps({"format": "gubid-native-resize-result", "version": 1, "source": path,
                              "operation": "grow" if args.add_pages is not None else "shrink",
                              "pages": result, "journal_name": final_journal}, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("native-apply", "native-graph-apply"):
            from .native_catalog import (NativeCatalogJournal, RecoveredNativeCatalog, _cache_arguments,
                                         _catalog_byte_limit, _catalog_names, _catalog_record_limit, _graph_touch_limit, _limit,
                                         _require_posix_publication,
                                         apply_native_graph_batch, apply_native_graph_batch_with_growth,
                                         apply_structured_native_catalog_edits,
                                         apply_structured_native_catalog_edits_with_growth, plan_native_graph_growth)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            recovery_journal = args.journal if args.recovery_journal is None else args.recovery_journal
            _catalog_names(directory, (name, recovery_journal, args.temporary))
            _catalog_names(directory, (name, args.temporary, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            if not 1 <= args.capacity < 2**63 or not 1 <= args.transaction < 2**63:
                raise ValueError("Capacity and transaction must be positive int64 values")
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            if args.command == "native-apply":
                edits = _native_edits(document, args.table_count, args.max_edits, args.max_record_bytes)
            else:
                from .helper import _validate_batch_document

                _validate_batch_document(document, max_operations=args.max_operations)
                _graph_touch_limit(args.max_touched_rows)
                _catalog_record_limit(args.max_catalog_records)
                _catalog_byte_limit(args.max_catalog_bytes)
                if args.max_changes is not None and not 0 <= args.max_changes < 2**63:
                    raise ValueError("Maximum changes must be a nonnegative signed 64-bit integer")
            if args.growth_pages is not None:
                if args.recovery_journal is None:
                    raise ValueError("Growth retry requires an explicit --recovery-journal")
                attempts = plan_native_graph_growth(
                    directory_path=directory, database_name=name, recovery_journal_name=recovery_journal,
                    temporary_name=args.temporary, journal_name=args.journal,
                    first_transaction=args.transaction, growth_pages=args.growth_pages,
                )
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            if args.growth_pages is not None:
                common = dict(directory_path=directory, database_name=name, recovery_journal_name=recovery_journal,
                              identity=args.identity, attempts=attempts, capacity=args.capacity,
                              cache_capacity=args.cache_capacity, max_record_bytes=args.max_record_bytes,
                              table_count=args.table_count)
                if args.command == "native-apply":
                    summary = apply_structured_native_catalog_edits_with_growth(
                        runtime, edits, max_edits=args.max_edits, semantic_profile=args.semantic_profile, **common)
                else:
                    summary = apply_native_graph_batch_with_growth(
                        runtime, document, max_changes=args.max_changes, max_operations=args.max_operations,
                        max_touched_rows=args.max_touched_rows, max_catalog_records=args.max_catalog_records,
                        max_catalog_bytes=args.max_catalog_bytes, **common)
            else:
                with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=recovery_journal) as recovered:
                    with NativeCatalogJournal(runtime, os.path.join(directory, args.temporary)) as journal:
                        if args.command == "native-apply":
                            summary = apply_structured_native_catalog_edits(
                                runtime, edits, recovered.cache, journal.handle, args.transaction, args.capacity,
                                directory_path=directory, database_name=name, temporary_name=args.temporary,
                                journal_name=args.journal, max_record_bytes=args.max_record_bytes,
                                max_edits=args.max_edits, semantic_profile=args.semantic_profile,
                                table_count=args.table_count,
                            )
                        else:
                            summary = apply_native_graph_batch(
                                runtime, document, recovered.cache, journal.handle, args.transaction, args.capacity,
                                directory_path=directory, database_name=name, temporary_name=args.temporary,
                                journal_name=args.journal, max_record_bytes=args.max_record_bytes,
                                max_changes=args.max_changes, max_operations=args.max_operations,
                                max_touched_rows=args.max_touched_rows,
                                max_catalog_records=args.max_catalog_records, max_catalog_bytes=args.max_catalog_bytes,
                                table_count=args.table_count,
                            )
            result_format = ("gubid-native-graph-batch-result" if args.command == "native-graph-apply"
                             else "gubid-native-edit-result")
            print(json.dumps({"format": result_format, "version": 1,
                              "source": path, **summary}, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("native-graph-preview", "native-edit-preview"):
            from .helper import _validate_batch_document
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _catalog_byte_limit, _catalog_record_limit, _graph_touch_limit, _limit,
                                         _require_posix_publication, preview_native_graph_batch,
                                         preview_structured_native_catalog_edits)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Capacity must be a positive int64")
            if (args.command == "native-graph-preview" and args.max_changes is not None and
                    not 0 <= args.max_changes < 2**63):
                raise ValueError("Maximum changes must be a nonnegative signed 64-bit integer")
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            if args.command == "native-graph-preview":
                _validate_batch_document(document, max_operations=args.max_operations)
                _graph_touch_limit(args.max_touched_rows)
                _catalog_record_limit(args.max_catalog_records)
                _catalog_byte_limit(args.max_catalog_bytes)
            else:
                edits = _native_edits(document, args.table_count, args.max_edits, args.max_record_bytes)
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                if args.command == "native-graph-preview":
                    result = preview_native_graph_batch(
                        runtime, document, recovered.cache, args.capacity, max_record_bytes=args.max_record_bytes,
                        max_changes=args.max_changes, max_operations=args.max_operations,
                        max_touched_rows=args.max_touched_rows, max_catalog_records=args.max_catalog_records,
                        max_catalog_bytes=args.max_catalog_bytes,
                        stage_native=args.stage_native,
                        table_count=args.table_count)
                else:
                    result = preview_structured_native_catalog_edits(
                        runtime, edits, recovered.cache, args.capacity, max_record_bytes=args.max_record_bytes,
                        max_edits=args.max_edits, semantic_profile=args.semantic_profile,
                        table_count=args.table_count)
            result_format = ("gubid-native-graph-preview" if args.command == "native-graph-preview"
                             else "gubid-native-edit-preview")
            print(json.dumps({"format": result_format, "version": 1,
                              "source": path, **result}, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("edges-batch", "native-edges-batch", "graph-query-batch", "native-graph-query-batch"):
            if args.batch == "-":
                document = json.load(sys.stdin)
            else:
                with open(args.batch, encoding="utf-8") as source:
                    document = json.load(source)
            mixed = args.command in ("graph-query-batch", "native-graph-query-batch")
            requests = (_graph_query_requests(document, args.max_requests, args.max_total_results)
                        if mixed else _edge_page_requests(document, args.max_requests, args.max_total_results))
            execute = _graph_queries if mixed else _edge_pages
            if args.command in ("edges-batch", "graph-query-batch"):
                with GraphReadSnapshot(args.path) as snapshot:
                    pages = execute(snapshot, requests)
                result_format = "gubid-graph-query-results" if mixed else "gubid-edge-pages"
            else:
                from .native_catalog import (NativeGraphReadSnapshot, RecoveredNativeCatalog, _cache_arguments,
                                             _catalog_names, _limit, _require_posix_publication,
                                             _scan_native_node_count, _validate_node_intention_limit,
                                             _validate_scanned_limit)

                path = os.path.abspath(args.path)
                directory, name = os.path.split(path)
                _catalog_names(directory, (name, args.journal))
                _cache_arguments(1, args.cache_capacity, args.identity)
                _limit(args.max_record_bytes)
                _validate_scanned_limit(args.max_nodes, "nodes")
                _validate_scanned_limit(args.max_edges, "edges")
                if mixed:
                    _validate_node_intention_limit(args.max_node_intention_bytes)
                if not 1 <= args.capacity < 2**63:
                    raise ValueError("Capacity must be a positive int64")
                _require_posix_publication()
                runtime = _build_native_runtime(args)
                with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                            directory_path=directory, database_name=name,
                                            journal_name=args.journal) as recovered:
                    count, _ = _scan_native_node_count(runtime, recovered.cache, args.capacity, set(),
                                                       table_count=args.table_count)
                    snapshot_options = {"max_nodes": args.max_nodes, "max_edges": args.max_edges,
                                        "max_record_bytes": args.max_record_bytes, "table_count": args.table_count}
                    if mixed:
                        snapshot_options["include_nodes"] = True
                        snapshot_options["max_node_intention_bytes"] = args.max_node_intention_bytes
                        if not any(request["type"] == "edges" for request in requests):
                            snapshot_options["include_edges"] = False
                    with NativeGraphReadSnapshot(runtime, recovered.cache, args.capacity, count,
                                                 **snapshot_options) as snapshot:
                        pages = execute(snapshot, requests)
                result_format = "gubid-native-graph-query-results" if mixed else "gubid-native-edge-pages"
            print(json.dumps({"format": result_format, "version": 1, "pages": pages},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-edges":
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _limit, _require_posix_publication, _scan_native_node_count,
                                         _validate_scanned_limit, native_graph_edges_page,
                                         native_incoming_edges, native_outgoing_edges)
            from .edge_page import validate_edge_page

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _validate_scanned_limit(args.max_scanned_edges, "edges")
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Capacity must be a positive int64")
            if not (1 if args.direction == "incoming" else 0) <= args.node_id < 2**63:
                raise ValueError("Invalid node ID for native edge direction")
            if args.max_edges is not None and not 0 <= args.max_edges < 2**63:
                raise ValueError("Maximum edges must be a nonnegative signed 64-bit integer")
            if args.cursor is not None and not args.page:
                raise ValueError("A cursor requires --page")
            if args.page:
                validate_edge_page(args.node_id, args.direction == "incoming", args.kind,
                                   args.max_edges, args.cursor)
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            query = native_incoming_edges if args.direction == "incoming" else native_outgoing_edges
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                count, _ = _scan_native_node_count(runtime, recovered.cache, args.capacity, set(),
                                                   table_count=args.table_count)
                if args.page:
                    edges, cursor = native_graph_edges_page(
                        runtime, recovered.cache, args.capacity, count, args.node_id,
                        incoming=args.direction == "incoming", kind=args.kind, max_results=args.max_edges,
                        cursor=args.cursor, max_scanned_edges=args.max_scanned_edges,
                        max_record_bytes=args.max_record_bytes, table_count=args.table_count)
                else:
                    edges = query(runtime, recovered.cache, args.capacity, count, args.node_id,
                                  kind=args.kind, max_edges=args.max_edges,
                                  max_scanned_edges=args.max_scanned_edges, max_record_bytes=args.max_record_bytes,
                                  table_count=args.table_count)
            output = {"format": "gubid-native-edges-page" if args.page else "gubid-native-edges",
                      "version": 1, "source": path, "node_id": args.node_id,
                      "direction": args.direction, "edges": edges}
            if args.page:
                output["next_cursor"] = cursor
            print(json.dumps(output, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("native-node-inspect", "native-nodes-inspect"):
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _limit, _require_posix_publication, _validate_scanned_limit,
                                         inspect_native_nodes)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _validate_scanned_limit(args.max_scanned_edges, "edges")
            nodes = [args.node_id] if args.command == "native-node-inspect" else args.node_ids
            max_nodes = None if args.command == "native-node-inspect" else args.max_nodes
            if not 1 <= args.capacity < 2**63 or any(not 1 <= node_id < 2**63 for node_id in nodes):
                raise ValueError("Capacity and node ID must be positive int64 values")
            if max_nodes is not None and not 0 <= max_nodes < 2**63:
                raise ValueError("Maximum nodes must be a nonnegative signed 64-bit integer")
            if max_nodes is not None and len(nodes) > max_nodes:
                raise ValueError("Native node request count exceeds limit")
            if args.max_edges is not None and not 0 <= args.max_edges < 2**63:
                raise ValueError("Maximum edges must be a nonnegative signed 64-bit integer")
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                results = inspect_native_nodes(runtime, recovered.cache, args.capacity, nodes,
                                               max_nodes=max_nodes, max_edges=args.max_edges,
                                               max_scanned_edges=args.max_scanned_edges,
                                               max_record_bytes=args.max_record_bytes, table_count=args.table_count)
            result = (results[0] if args.command == "native-node-inspect" else
                      {"format": "gubid-native-nodes-inspection", "version": 1, "nodes": results})
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-nodes-search":
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _limit, _require_posix_publication, _validate_scanned_limit,
                                         search_native_nodes)
            from .node_search import validate_node_search

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _validate_scanned_limit(args.max_scanned_nodes, "nodes")
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Capacity must be a positive int64")
            options = {"lower": args.lower, "upper": args.upper, "kind": args.kind,
                       "activated": args.activated, "intention": args.intention,
                       "max_results": args.max_results}
            validate_node_search(**options)
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                rows, next_lower = search_native_nodes(runtime, recovered.cache, args.capacity,
                                                       **options, max_scanned_nodes=args.max_scanned_nodes,
                                                       max_record_bytes=args.max_record_bytes,
                                                       table_count=args.table_count)
            print(json.dumps({"format": "gubid-native-nodes-search", "version": 1, "nodes": rows,
                              "next_lower": next_lower}, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("native-compile-c", "native-validate", "native-function-inspect",
                            "native-intention-graph"):
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _catalog_byte_limit, _catalog_record_limit, _limit, _require_posix_publication,
                                         compile_native_executable, compile_native_library,
                                         inspect_native_function, inspect_native_intention_graph,
                                         validate_native_catalog_semantics)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _catalog_record_limit(args.max_catalog_records)
            _catalog_byte_limit(args.max_catalog_bytes)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Capacity must be a positive int64")
            if (args.command in ("native-function-inspect", "native-intention-graph")
                    and not 1 <= args.node_id < 2**63):
                raise ValueError("Node ID must be a positive int64")
            if (args.command in ("native-function-inspect", "native-intention-graph") and args.max_nodes is not None
                    and not 0 <= args.max_nodes < 2**63):
                raise ValueError("Maximum nodes must be a nonnegative signed 64-bit integer")
            if (args.command in ("native-function-inspect", "native-intention-graph") and args.max_edges is not None
                    and not 0 <= args.max_edges < 2**63):
                raise ValueError("Maximum edges must be a nonnegative signed 64-bit integer")
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                if args.command == "native-intention-graph":
                    result = inspect_native_intention_graph(runtime, recovered.cache, args.capacity, args.node_id,
                                                           args.library, max_nodes=args.max_nodes,
                                                           max_edges=args.max_edges, max_record_bytes=args.max_record_bytes,
                                                           max_catalog_records=args.max_catalog_records,
                                                           max_catalog_bytes=args.max_catalog_bytes,
                                                           table_count=args.table_count)
                elif args.command == "native-function-inspect":
                    result = inspect_native_function(runtime, recovered.cache, args.capacity, args.node_id,
                                                     max_nodes=args.max_nodes, max_edges=args.max_edges,
                                                     max_record_bytes=args.max_record_bytes,
                                                     max_catalog_records=args.max_catalog_records,
                                                     max_catalog_bytes=args.max_catalog_bytes,
                                                     table_count=args.table_count)
                elif args.command == "native-validate":
                    validate_native_catalog_semantics(runtime, recovered.cache, args.capacity, profile=args.profile,
                                                      max_record_bytes=args.max_record_bytes,
                                                      max_catalog_records=args.max_catalog_records,
                                                      max_catalog_bytes=args.max_catalog_bytes,
                                                      table_count=args.table_count)
                else:
                    compiler = compile_native_executable if args.profile == "executable" else compile_native_library
                    source = compiler(runtime, recovered.cache, args.capacity, max_record_bytes=args.max_record_bytes,
                                      max_catalog_records=args.max_catalog_records,
                                      max_catalog_bytes=args.max_catalog_bytes,
                                      table_count=args.table_count)[0]
            if args.command in ("native-function-inspect", "native-intention-graph"):
                print(json.dumps(result, indent=2, ensure_ascii=True))
            elif args.command == "native-validate":
                print(json.dumps({"format": "gubid-native-validation", "version": 1,
                                  "source": path, "profile": args.profile}, indent=2, ensure_ascii=True))
            else:
                sys.stdout.write(source)
            return 0
        if args.command in ("native-get", "native-scan"):
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _limit, _require_posix_publication, _scan_native_node_count,
                                         get_native_catalog_rows, iter_native_catalog_rows)
            from .migration import encode_catalog_key

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Write-set capacity must be a positive int64")
            if args.command == "native-get":
                if args.batch == "-":
                    document = json.load(sys.stdin)
                else:
                    with open(args.batch, encoding="utf-8") as source:
                        document = json.load(source)
                keys = _native_lookup_keys(document, args.table_count, args.max_requests)
            else:
                if args.max_results < 0:
                    raise ValueError("Maximum results must be a nonnegative integer")
                if args.page and args.max_results == 0:
                    raise ValueError("Paged scans require a positive maximum result count")
                encode_catalog_key(args.table, 0 if args.table == "edges" else 1, table_count=args.table_count)
                for bound in (args.lower, args.upper):
                    if bound is not None:
                        encode_catalog_key(args.table, bound, table_count=args.table_count)
            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                count, _ = _scan_native_node_count(runtime, recovered.cache, args.capacity, set(),
                                                   table_count=args.table_count)
                if args.command == "native-get":
                    rows = get_native_catalog_rows(runtime, recovered.cache, args.capacity, count, keys,
                                                   max_record_bytes=args.max_record_bytes,
                                                   max_requests=args.max_requests, table_count=args.table_count)
                else:
                    scan = iter_native_catalog_rows(
                        runtime, recovered.cache, args.capacity, count, args.table, lower=args.lower,
                        upper=args.upper, max_record_bytes=args.max_record_bytes, table_count=args.table_count)
                    if args.page:
                        from .interchange import TABLES

                        rows, next_lower = _native_scan_page(scan, args.max_results, TABLES[args.table][0])
                    else:
                        rows = _bounded_native_scan(scan, args.max_results)
            tables = (table for table, _ in keys) if args.command == "native-get" else (args.table for _ in rows)
            for table, row in zip(tables, rows):
                if table == "bytes_constants" and row is not None:
                    row["value"] = row["value"].hex()
            result_format = "gubid-native-lookup-result" if args.command == "native-get" else "gubid-native-scan-result"
            result = {"format": result_format, "version": 1, "source": path, "rows": rows}
            if args.command == "native-scan" and args.page:
                result["next_lower"] = next_lower
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-compare":
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _catalog_byte_limit, _catalog_record_limit, _limit,
                                         _require_posix_publication, verify_native_catalog)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _catalog_record_limit(args.max_catalog_records)
            _catalog_byte_limit(args.max_catalog_bytes)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Write-set capacity must be a positive int64")
            _require_posix_publication()
            with CatalogSnapshot(args.sqlite, table_count=args.table_count) as snapshot:
                runtime = _build_native_runtime(args)
                with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                            directory_path=directory, database_name=name,
                                            journal_name=args.journal) as recovered:
                    count = verify_native_catalog(runtime, snapshot, recovered.cache, args.capacity,
                                                  max_record_bytes=args.max_record_bytes,
                                                  max_catalog_records=args.max_catalog_records,
                                                  max_catalog_bytes=args.max_catalog_bytes)
            print(json.dumps({"format": "gubid-native-comparison-result", "version": 1,
                              "source": path, "sqlite": args.sqlite, "records": count},
                             indent=2, ensure_ascii=True))
            return 0
        if args.command == "native-export":
            from .native_catalog import (RecoveredNativeCatalog, _cache_arguments, _catalog_names,
                                         _catalog_byte_limit, _catalog_record_limit, _limit, _require_posix_publication,
                                         export_native_catalog_sqlite)

            path = os.path.abspath(args.path)
            directory, name = os.path.split(path)
            _catalog_names(directory, (name, args.journal))
            _cache_arguments(1, args.cache_capacity, args.identity)
            _limit(args.max_record_bytes)
            _catalog_record_limit(args.max_catalog_records)
            _catalog_byte_limit(args.max_catalog_bytes)
            if not 1 <= args.capacity < 2**63:
                raise ValueError("Write-set capacity must be a positive int64")
            _require_posix_publication()
            if os.path.lexists(args.output):
                raise FileExistsError(f"Destination already exists: {args.output}")
            runtime = _build_native_runtime(args)
            with RecoveredNativeCatalog(runtime, path, args.cache_capacity, args.identity,
                                        directory_path=directory, database_name=name,
                                        journal_name=args.journal) as recovered:
                export_native_catalog_sqlite(runtime, recovered.cache, args.capacity, args.output,
                                             max_record_bytes=args.max_record_bytes,
                                             max_catalog_records=args.max_catalog_records,
                                             max_catalog_bytes=args.max_catalog_bytes, table_count=args.table_count)
            print(json.dumps({"format": "gubid-native-export-result", "version": 1,
                              "source": path, "destination": args.output}, indent=2, ensure_ascii=True))
            return 0
        if args.command in ("migration-plan", "native-migrate"):
            def migration_plan(snapshot):
                return plan_native_migration(
                    snapshot, directory_path=args.directory, destination_name=args.name,
                    identity=args.identity, first_transaction=args.first_transaction,
                    capacity=args.capacity, growth_steps=args.growth_steps,
                    cache_capacity=args.cache_capacity, max_record_bytes=args.max_record_bytes,
                )
            with CatalogSnapshot(args.path, table_count=args.table_count) as snapshot:
                report = migration_plan(snapshot)
            if args.command == "migration-plan":
                print(json.dumps(report, indent=2, ensure_ascii=True))
                return 0
            from .native_catalog import _require_posix_publication, migrate_snapshot_to_native

            _require_posix_publication()
            runtime = _build_native_runtime(args)
            with CatalogSnapshot(args.path, table_count=args.table_count) as snapshot:
                report = migration_plan(snapshot)
                count = migrate_snapshot_to_native(runtime, snapshot, **report["options"])
            print(json.dumps({"format": "gubid-native-migration-result", "version": 1,
                              "destination": os.path.join(args.directory, args.name),
                              "identity": args.identity, "records": count}, indent=2, ensure_ascii=True))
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
        if args.command == "compile-c":
            print(compile_c(args.path), end="")
            return 0
        if args.command == "build":
            source, executable = build(
                args.path, args.name, args.cc, args.windows, libraries=args.library, ar=args.ar,
                linkage=args.link
            )
            print(f"Generated data: {source}\nTest executable: {executable}")
            return 0
        if args.command == "library-build":
            source, obj, archive, manifest = build_library(
                args.path, args.name, args.cc, args.ar, linkage=args.link, libraries=args.library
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
        if args.command == "library-info":
            print(json.dumps(library_info(args.path), indent=2))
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
