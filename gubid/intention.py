"""Inspect and publish intention graphs without executing library code."""

from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import zlib

from .database import _check_version, _uri, _writing
from .spec import NodeKind


MAGIC = b"\x00GUBID.INTENTIONS.V1\x00"
COMPRESSED_MAGIC = b"\x00GUBID.INTENTIONS.V2\x00"
MAX_LEGACY_METADATA = 16 * 1024 * 1024
MAX_METADATA = 64 * 1024 * 1024


def _validate_intention_limits(max_nodes, max_edges):
    for label, limit in (("nodes", max_nodes), ("edges", max_edges)):
        if limit is not None and (type(limit) is not int or not 0 <= limit < 2**63):
            raise ValueError(f"Maximum {label} must be a nonnegative signed 64-bit integer")


def graph(connection, roots, *, max_nodes=None, max_edges=None):
    _validate_intention_limits(max_nodes, max_edges)
    nodes, outgoing, imports, pending = {}, {}, {}, list(roots)
    edge_count = 0
    while pending:
        node_id = pending.pop()
        if node_id in nodes:
            continue
        if max_nodes is not None and len(nodes) >= max_nodes:
            raise ValueError("Intention graph node count exceeds limit")
        row = connection.execute(
            "SELECT id, kind, intention, activated FROM raw_nodes WHERE id = ?", (node_id,)
        ).fetchone()
        if row is None or row[0] != node_id:
            raise ValueError(f"Intention graph references missing node {node_id}")
        node_id, kind, intention, active = row
        nodes[node_id] = {"id": node_id, "kind": kind, "intention": intention, "activated": active}
        if kind == NodeKind.RECORD_FIELD:
            name = connection.execute("SELECT value FROM text_constants WHERE node_id = ?", (node_id,)).fetchone()
            if name is not None:
                nodes[node_id]["name"] = name[0]
        outgoing[node_id] = []
        for edge_id, source, target, kind, position in connection.execute(
            "SELECT id, source_id, target_id, kind, position FROM edges "
            "WHERE source_id = ? ORDER BY position, id", (node_id,)
        ):
            if max_edges is not None and edge_count >= max_edges:
                raise ValueError("Intention graph edge count exceeds limit")
            outgoing[node_id].append(
                {"id": edge_id, "source_id": source, "target_id": target, "kind": kind, "position": position}
            )
            edge_count += 1
        pending.extend(edge["target_id"] for edge in outgoing[node_id])
        binding = connection.execute(
            "SELECT local_node_id, library_id, external_id, source, bundle_version "
            "FROM library_imports WHERE local_node_id = ?", (node_id,)
        ).fetchone()
        if binding is not None:
            node, library, external, source, version = binding
            imports[node_id] = {"local_node_id": node, "library_id": library, "external_id": external,
                                "source": "standard" if source else "external", "bundle_version": version}
    return {
        "nodes": [nodes[node_id] for node_id in sorted(nodes)],
        "edges": [edge for node_id in sorted(nodes) for edge in outgoing[node_id]],
        "imports": [imports[node_id] for node_id in sorted(imports)],
    }


def describe_node(path, node_id, libraries=(), *, max_nodes=None, max_edges=None):
    _validate_intention_limits(max_nodes, max_edges)
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        result = _describe_node_connection(connection, node_id, max_nodes=max_nodes, max_edges=max_edges)
    return _resolve_dependencies(result, libraries)


def _describe_node_connection(connection, node_id, *, max_nodes=None, max_edges=None):
    _check_version(connection)
    metadata = connection.execute(
        "SELECT language_version, library_id FROM metadata WHERE singleton = 1"
    ).fetchone()
    if metadata is None:
        raise ValueError("Missing metadata row")
    language_version, library_id = metadata
    return {"format": "gubid-intention-graph", "version": 1,
            "library_id": library_id, "language_version": language_version,
            "root_node_id": node_id, **graph(connection, [node_id], max_nodes=max_nodes, max_edges=max_edges)}


def _resolve_dependencies(result, libraries):
    available = {}
    for library in libraries:
        document = read_library(library)
        key = (document["library_id"], document.get("bundle_version"))
        if key in available:
            raise ValueError(f"Duplicate intention metadata for library {key}")
        available[key] = document
    result["dependencies"] = []
    for binding in result["imports"]:
        version = binding["bundle_version"] if binding["source"] == "standard" else None
        document = available.get((binding["library_id"], version))
        dependency = {**binding, "status": "unresolved"}
        if document is not None:
            function = next((item for item in document["exports"]
                             if item["external_id"] == binding["external_id"]), None)
            if function is None:
                raise ValueError(f"Library {binding['library_id']} does not publish "
                                 f"function {binding['external_id']}")
            dependency.update(status="resolved", function=function,
                              implementation=document.get("implementation", "gubid"))
            root = function.get("local_node_id")
            if root is not None:
                dependency.update(_published_graph(document, root))
        result["dependencies"].append(dependency)
    return result


def _published_graph(document, root):
    nodes = {item["id"]: item for item in document["nodes"]}
    outgoing = defaultdict(list)
    for edge in document["edges"]:
        outgoing[edge["source_id"]].append(edge)
    visited, pending = set(), [root]
    while pending:
        node = pending.pop()
        if node in visited:
            continue
        if node not in nodes:
            raise ValueError(f"Published intention graph references missing node {node}")
        visited.add(node)
        pending.extend(item["target_id"] for item in outgoing[node])
    return {"nodes": [nodes[node] for node in sorted(visited)],
            "edges": [edge for node in sorted(visited) for edge in outgoing[node]]}


def set_intention(path, node_id, intention):
    with _writing(path) as connection:
        _check_version(connection)
        if not connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                                  (intention, node_id)).rowcount:
            raise ValueError(f"Node {node_id} does not exist")


def library_document(connection, library_id, language_version, exports, bundle_version=None):
    public = [{"local_node_id": node, "external_id": external}
              for node, external in sorted(exports, key=lambda item: item[1])]
    return {"format": "gubid-library-intentions", "version": 1,
            "library_id": library_id, "language_version": language_version,
            "bundle_version": bundle_version, "implementation": "gubid", "exports": public,
            **graph(connection, [item["local_node_id"] for item in public])}


def metadata_source(document):
    payload = json.dumps(document, ensure_ascii=True, sort_keys=True,
                         separators=(",", ":")).encode("ascii")
    if len(payload) > MAX_METADATA:
        raise ValueError("Library intention metadata exceeds 64 MiB")
    if len(payload) > MAX_LEGACY_METADATA:
        payload = zlib.compress(payload)
        if len(payload) > MAX_METADATA:
            raise ValueError("Compressed library intention metadata exceeds 64 MiB")
        magic, version = COMPRESSED_MAGIC, 2
    else:
        magic, version = MAGIC, 1
    data = magic + len(payload).to_bytes(8, "little") + payload
    # 64-bit words compile much faster than a byte list; all supported targets are little-endian.
    padded = data + bytes(-len(data) % 8)
    words = ["0x%016xull" % int.from_bytes(padded[i:i + 8], "little") for i in range(0, len(padded), 8)]
    initializer = ",\n".join(",".join(words[i:i + 4]) for i in range(0, len(words), 4))
    return (f"\nstatic const unsigned long long gubid_intention_words[] = {{\n{initializer}\n}};\n"
            f"const unsigned char *gubid_lib_{document['library_id']}_intentions_v{version}"
            "(size_t *length) {\n"
            f"    if (length) *length = {len(data)};\n"
            "    return (const unsigned char *)gubid_intention_words;\n}\n")


def read_library(path):
    with Path(path).open("rb") as binary:
        previous = b""
        while True:
            chunk = binary.read(1024 * 1024)
            if not chunk:
                raise ValueError("Library has no published GUBID intention metadata")
            data = previous + chunk
            found = [(offset, magic) for magic in (MAGIC, COMPRESSED_MAGIC)
                     if (offset := data.find(magic)) >= 0]
            if found:
                offset, magic = min(found)
                binary.seek(binary.tell() - len(data) + offset + len(magic))
                break
            previous = data[-(max(len(MAGIC), len(COMPRESSED_MAGIC)) - 1):]
        header = binary.read(8)
        if len(header) != 8:
            raise ValueError("Truncated library intention metadata")
        length = int.from_bytes(header, "little")
        if length > (MAX_LEGACY_METADATA if magic == MAGIC else MAX_METADATA):
            raise ValueError("Invalid library intention metadata length")
        payload = binary.read(length)
        if len(payload) != length:
            raise ValueError("Invalid library intention metadata length")
    if magic == COMPRESSED_MAGIC:
        try:
            decoder = zlib.decompressobj()
            payload = decoder.decompress(payload, MAX_METADATA + 1)
            if len(payload) > MAX_METADATA or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError("Invalid compressed library intention metadata")
        except zlib.error as error:
            raise ValueError("Invalid compressed library intention metadata") from error
    try:
        document = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise ValueError("Invalid library intention metadata") from error
    if not isinstance(document, dict) or document.get("format") != "gubid-library-intentions" \
            or type(document.get("version")) is not int or document["version"] != 1 \
            or type(document.get("library_id")) is not int or document["library_id"] <= 0 \
            or document.get("implementation") not in ("gubid", "native") \
            or not all(isinstance(document.get(key), list)
                       for key in ("exports", "nodes", "edges", "imports")):
        raise ValueError("Unsupported library intention metadata")
    bundle = document.get("bundle_version")
    if bundle is not None and (type(bundle) is not int or bundle <= 0):
        raise ValueError("Invalid library intention bundle version")
    node_ids = set()
    for node in document["nodes"]:
        if not isinstance(node, dict) or type(node.get("id")) is not int \
                or node["id"] <= 0 or node["id"] in node_ids \
                or type(node.get("kind")) is not int \
                or not isinstance(node.get("intention"), str) \
                or type(node.get("activated")) is not int or node["activated"] not in (0, 1):
            raise ValueError("Invalid published intention node")
        node_ids.add(node["id"])
    external_ids = set()
    for item in document["exports"]:
        if not isinstance(item, dict) or type(item.get("external_id")) is not int \
                or item["external_id"] <= 0 or item["external_id"] in external_ids:
            raise ValueError("Invalid published intention export")
        local = item.get("local_node_id")
        if (document["implementation"] == "gubid" and
            (type(local) is not int or local not in node_ids)) \
                or (document["implementation"] == "native" and
                    (local is not None or not isinstance(item.get("intention"), str))):
            raise ValueError("Invalid published intention export")
        external_ids.add(item["external_id"])
    for edge in document["edges"]:
        if not isinstance(edge, dict) or any(type(edge.get(key)) is not int
                                            for key in ("id", "source_id", "target_id",
                                                        "kind", "position")) \
                or edge["source_id"] not in node_ids or edge["target_id"] not in node_ids \
                or edge["kind"] not in (1, 2):
            raise ValueError("Invalid published intention edge")
    return document
