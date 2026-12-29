"""Manage numeric library identities, exports and local import bindings."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .database import CONTAINMENT, REFERENCE, _check_version, _uri, _writing
from .spec import BUILTINS, NodeKind, REGISTRY, RESERVED_NODE_ID_MAX


def _positive(value, label):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError(f"{label} must be a positive signed 64-bit integer")


def set_library_id(path, library_id):
    _positive(library_id, "Library ID")
    with _writing(path) as connection:
        _check_version(connection)
        if not connection.execute(
            "UPDATE metadata SET library_id = ? WHERE singleton = 1", (library_id,)
        ).rowcount:
            raise ValueError("Missing metadata row")


def export_function(path, node_id, external_id):
    _positive(node_id, "Function node ID")
    _positive(external_id, "External function ID")
    with _writing(path) as connection:
        _check_version(connection)
        metadata = connection.execute(
            "SELECT library_id FROM metadata WHERE singleton = 1"
        ).fetchone()
        if metadata is None or metadata[0] is None:
            raise ValueError("Set the library ID before declaring exports")
        node = connection.execute(
            "SELECT kind, activated FROM raw_nodes WHERE id = ?", (node_id,)
        ).fetchone()
        if node != (NodeKind.FUNCTION_DEFINITION, 1):
            raise ValueError(f"Node {node_id} must be an active function definition")
        connection.execute(
            "INSERT INTO public_functions (node_id, external_id) VALUES (?, ?) "
            "ON CONFLICT(node_id) DO UPDATE SET external_id = excluded.external_id",
            (node_id, external_id),
        )


def _read_manifest(manifest):
    from .build import ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI
    try:
        document = json.loads(Path(manifest).read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError(f"Cannot read library manifest {manifest}: {error.strerror}") from error
    if (not isinstance(document, dict)
            or document.get("format") not in ("gubid-static-library", "gubid-shared-library")
            or type(document.get("format_version")) is not int or document["format_version"] != 1
            or type(document.get("library_id")) is not int or not 0 < document["library_id"] < 2**63
            or not isinstance(document.get("exports"), list)
            or any(type(item) is not int or not 0 < item < 2**63 for item in document["exports"])
            or len(set(document["exports"])) != len(document["exports"])
            or document.get("abi") not in (ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI)):
        raise ValueError(f"Not a user-library manifest: {manifest}")
    errors = document.get("errors", {})
    if (not isinstance(errors, dict)
            or any(not isinstance(names, list) or not all(isinstance(name, str) for name in names)
                   for names in errors.values())):
        raise ValueError(f"Invalid library manifest errors: {manifest}")
    return document


def _manifest_signature(document, external_id, *, aggregates=False):
    """Return the signature a manifest publishes for one export.

    Aggregate types are accepted only for callers that can create them locally."""
    from .build import ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI, _signature_valid
    if external_id not in document["exports"]:
        raise ValueError("Manifest does not describe the requested user-library function: "
                         f"library {document['library_id']} does not export {external_id}")
    if document["abi"] == ABI:
        return {"parameters": [], "result": "int64"}
    signatures = document.get("signatures")
    signature = signatures.get(str(external_id)) if isinstance(signatures, dict) else None
    if (_signature_valid(signature, aggregates=True,
                         nested=document["abi"] in (NESTED_AGGREGATE_ABI, HANDLE_ABI),
                         handles=document["abi"] == HANDLE_ABI)
            and any(isinstance(item, dict) or item not in ("int64", "text", "bytes", "float64")
                    for item in (*signature["parameters"], signature["result"]))):
        items = (*signature["parameters"], signature["result"])
        if aggregates and all(isinstance(item, dict) or item in ("int64", "text", "bytes", "float64")
                              for item in items):
            return signature
        raise ValueError("Aggregate or handle signatures require an explicitly authored local prototype")
    if (not isinstance(signature, dict)
            or set(signature) != {"parameters", "result"}
            or not isinstance(signature["parameters"], list)
            or any(item not in ("int64", "text", "bytes", "float64") for item in signature["parameters"])
            or signature["result"] not in ("int64", "text", "bytes", "float64")):
        raise ValueError("Invalid user-library function signature in manifest")
    return signature


def _published_intentions(manifest, document):
    """Map each external ID to the intentions its publisher compiled into the library."""
    from .intention import read_library

    archive = document.get("archive")
    if not isinstance(archive, str):
        raise ValueError(f"Not a user-library manifest: {manifest}")
    try:
        published = read_library(Path(manifest).parent / archive)
    except OSError as error:
        raise ValueError(f"Cannot read the library of {manifest}: {error.strerror}") from error
    nodes = {node["id"]: node for node in published["nodes"]}
    children = {}
    for edge in sorted(published["edges"], key=lambda item: item["position"]):
        if edge["kind"] == CONTAINMENT:
            children.setdefault(edge["source_id"], []).append(edge["target_id"])

    def contained(owners, kind):
        return [child for owner in owners for child in children.get(owner, ())
                if nodes[child]["kind"] == kind]

    result = {}
    for export in published["exports"]:
        function = export["local_node_id"]
        prototypes = contained([function], NodeKind.FUNCTION_PROTOTYPE)
        result[export["external_id"]] = {
            "intention": nodes[function]["intention"],
            **{field: [nodes[node]["intention"]
                       for node in contained(contained(prototypes, listing), definition)]
               for field, listing, definition in (
                   ("parameters", NodeKind.ARGUMENT_DEFINITIONS_LIST, NodeKind.ARGUMENT_DEFINITION),
                   ("results", NodeKind.RETURN_DEFINITIONS_LIST, NodeKind.RETURN_DEFINITION))},
        }
    return result


def _published_types(manifest, document, external_id):
    """Return the publisher's type IDs of one export, with the graph that defines them."""
    from .intention import read_library

    published = read_library(Path(manifest).parent / document["archive"])
    nodes = {node["id"]: node for node in published["nodes"]}
    targets = {}
    for edge in sorted(published["edges"], key=lambda item: item["position"]):
        targets.setdefault(edge["source_id"], []).append(edge["target_id"])

    def children(owner, kind):
        return [child for child in targets.get(owner, ()) if nodes[child]["kind"] == kind]

    function = next(item["local_node_id"] for item in published["exports"]
                    if item["external_id"] == external_id)
    prototype = children(function, NodeKind.FUNCTION_PROTOTYPE)[0]
    types = [
        [targets[definition][0]
         for definition in children(children(prototype, listing)[0], kind)]
        for listing, kind in (
            (NodeKind.ARGUMENT_DEFINITIONS_LIST, NodeKind.ARGUMENT_DEFINITION),
            (NodeKind.RETURN_DEFINITIONS_LIST, NodeKind.RETURN_DEFINITION))
    ]
    return types[0], types[1][0], nodes, targets


def _local_record(connection, published_id, nodes, targets, records, allocate, created):
    """Return the local aggregate type equal to a published one, creating it when absent.

    Types are nominal within one program, so imports sharing a record must share its node:
    a type with the same field names and types is reused. `records` maps shapes made by
    the current batch, whose edges may include types without fields."""
    if published_id <= RESERVED_NODE_ID_MAX:
        connection.execute("INSERT OR IGNORE INTO raw_nodes (id, kind) VALUES (?, ?)",
                           (published_id, NodeKind.BUILTIN_TYPE))
        return published_id
    members, shape = [], []
    for member in targets.get(published_id, ()):
        name = None
        if nodes[member]["kind"] == NodeKind.RECORD_FIELD:
            name = nodes[member].get("name")
            if not name:
                raise ValueError("The library does not publish its field names; rebuild it")
        field_type = _local_record(connection, targets[member][0] if name else member,
                                   nodes, targets, records, allocate, created)
        members.append((name, field_type, nodes[member]["intention"]))
        shape.append((name, field_type))
    shape = tuple(shape)
    if shape in records:
        return records[shape]
    if shape:
        candidates = connection.execute(
            "SELECT id FROM raw_nodes WHERE kind = ? AND activated = 1 ORDER BY id",
            (NodeKind.AGGREGATE_TYPE,)).fetchall()
        for (candidate,) in candidates:
            existing = connection.execute(
                "SELECT text.value, COALESCE(inner.target_id, edge.target_id) FROM edges AS edge "
                "JOIN raw_nodes AS member ON member.id = edge.target_id "
                "LEFT JOIN text_constants AS text ON text.node_id = member.id AND member.kind = ? "
                "LEFT JOIN edges AS inner ON inner.source_id = member.id AND member.kind = ? "
                "WHERE edge.source_id = ? ORDER BY edge.position",
                (NodeKind.RECORD_FIELD, NodeKind.RECORD_FIELD, candidate)).fetchall()
            if tuple(existing) == shape:
                records[shape] = candidate
                return candidate

    def create(kind, intention):
        node = allocate()
        connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                           (node, kind, intention))
        created.append(node)
        return node

    record = create(NodeKind.AGGREGATE_TYPE, nodes[published_id]["intention"])
    edges = []
    for position, (name, field_type, intention) in enumerate(members):
        if name:
            field = create(NodeKind.RECORD_FIELD, intention)
            connection.execute("INSERT INTO text_constants (node_id, value) VALUES (?, ?)", (field, name))
            edges.extend([(field, field_type, REFERENCE, 0), (record, field, REFERENCE, position)])
        else:
            edges.append((record, field_type, REFERENCE, position))
    connection.executemany(
        "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)", edges)
    records[shape] = record
    return record


def _record_aliases(connection, prefix, record):
    """Name the fields of an imported record `prefix.field`, and nested types `prefix.field:type`."""
    fields = connection.execute(
        "SELECT member.id, text.value, inner.target_id, target.kind FROM edges AS edge "
        "JOIN raw_nodes AS member ON member.id = edge.target_id AND member.kind = ? "
        "JOIN text_constants AS text ON text.node_id = member.id "
        "JOIN edges AS inner ON inner.source_id = member.id "
        "JOIN raw_nodes AS target ON target.id = inner.target_id "
        "WHERE edge.source_id = ? ORDER BY edge.position", (NodeKind.RECORD_FIELD, record)).fetchall()
    for field, name, field_type, kind in fields:
        yield f"{prefix}.{name}", field
        if kind == NodeKind.AGGREGATE_TYPE:
            yield f"{prefix}.{name}:type", field_type
            yield from _record_aliases(connection, f"{prefix}.{name}", field_type)


def manifest_info(manifest):
    """Describe what a compiled user library offers: signatures and intentions."""
    document = _read_manifest(manifest)
    published = _published_intentions(manifest, document)
    signatures = document.get("signatures", {})
    exports = []
    for external_id in document["exports"]:
        texts = published.get(external_id, {"intention": "", "parameters": [], "results": []})
        signature = signatures.get(str(external_id), {"parameters": [], "result": "int64"})
        exports.append({
            "external_id": external_id,
            "intention": texts["intention"],
            "parameters": [
                {"type": kind, "intention": texts["parameters"][index]
                 if index < len(texts["parameters"]) else ""}
                for index, kind in enumerate(signature["parameters"])
            ],
            "result": {"type": signature["result"], "intention": " ".join(texts["results"])},
            # Absent in manifests built before errors were published.
            "raises": document.get("errors", {}).get(str(external_id)),
        })
    return {"library_id": document["library_id"], "target": document.get("target"),
            "format": document["format"], "exports": exports}


def bind_function(path, local_node_id, library_id, external_id, standard=False, manifest=None):
    """Bind a new or existing external-function node to a library's public ID."""
    for value, label in ((local_node_id, "Local node ID"), (library_id, "Library ID"),
                         (external_id, "External function ID")):
        _positive(value, label)
    if local_node_id <= RESERVED_NODE_ID_MAX:
        raise ValueError("Local node ID is in the reserved range")
    bundle_version = None
    standard_function = None
    if standard and manifest is not None:
        raise ValueError("A standard binding cannot use a user-library manifest")
    if standard:
        from .stdlib import catalog
        data = catalog()
        standard_function = next((
            function for item in data["libraries"] if item["library_id"] == library_id
            for function in item["functions"] if function["external_id"] == external_id
        ), None)
        if standard_function is None:
            raise ValueError(f"Unknown standard library function {library_id}:{external_id}")
        bundle_version = data["bundle_version"]
    elif manifest is not None:
        document = _read_manifest(manifest)
        if document["library_id"] != library_id:
            raise ValueError("Manifest does not describe the requested user-library function")
        standard_function = _manifest_signature(document, external_id)
    with _writing(path) as connection:
        _check_version(connection)
        _bind_connection(connection, local_node_id, library_id, external_id, standard_function,
                         bundle_version, from_manifest=manifest is not None)


def _bind_connection(connection, local_node_id, library_id, external_id, standard_function,
                     bundle_version, *, from_manifest=False, allocate=None):
    """Bind within the caller's transaction, creating the local prototype where one is known."""
    metadata = connection.execute(
        "SELECT language_version FROM metadata WHERE singleton = 1"
    ).fetchone()
    if metadata is None or metadata[0] not in range(1, REGISTRY["language_version"] + 1):
        raise ValueError("Unknown language version; review the database before binding")
    existing = connection.execute(
        "SELECT kind FROM raw_nodes WHERE id = ?", (local_node_id,)
    ).fetchone()
    if existing is None:
        connection.execute(
            "INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
            (local_node_id, NodeKind.EXTERNAL_FUNCTION),
        )
    elif existing[0] != NodeKind.EXTERNAL_FUNCTION:
        raise ValueError(f"Node {local_node_id} is not an external-function node")
    if standard_function and (from_manifest or (
            library_id in (2, 3, 4, 5, 6, 8, 84, 85) and bundle_version >= 2)):
        if connection.execute(
            "SELECT 1 FROM edges WHERE source_id = ? LIMIT 1", (local_node_id,)
        ).fetchone():
            raise ValueError("Function node already has a prototype")
        type_ids = {
            "int64": BUILTINS["int64_type"], "text": BUILTINS["text_type"],
            "bytes": BUILTINS["bytes_type"], "float64": BUILTINS["float64_type"],
        }
        used_types = set(standard_function["parameters"]) | {standard_function["result"]}
        # A number is the ID of a local aggregate type.
        for type_id in {type_ids[name] for name in used_types if isinstance(name, str)}:
            row = connection.execute(
                "SELECT kind FROM raw_nodes WHERE id = ?", (type_id,)
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO raw_nodes (id, kind) VALUES (?, ?)",
                    (type_id, NodeKind.BUILTIN_TYPE),
                )
            elif row[0] != NodeKind.BUILTIN_TYPE:
                raise ValueError(f"Reserved type node {type_id} has the wrong kind")
        count = 4 + len(standard_function["parameters"])
        if allocate is None:
            maximum = connection.execute("SELECT MAX(id) FROM raw_nodes").fetchone()[0]
            start = max(maximum, RESERVED_NODE_ID_MAX) + 1
            if start + count - 1 >= 2**63:
                raise ValueError("No node IDs available for standard function prototype")
            allocate = iter(range(start, start + count)).__next__
        prototype, returns, result, arguments = (allocate() for _ in range(4))
        definitions = [allocate() for _ in standard_function["parameters"]]
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
            (prototype, NodeKind.FUNCTION_PROTOTYPE),
            (returns, NodeKind.RETURN_DEFINITIONS_LIST),
            (result, NodeKind.RETURN_DEFINITION),
            (arguments, NodeKind.ARGUMENT_DEFINITIONS_LIST),
            *((item, NodeKind.ARGUMENT_DEFINITION) for item in definitions),
        ])
        edges = [
            (local_node_id, prototype, 1, 0), (prototype, returns, 1, 0),
            (prototype, arguments, 1, 1), (returns, result, 1, 0),
            (result, type_ids.get(standard_function["result"], standard_function["result"]), 2, 0),
        ]
        for position, (definition, type_name) in enumerate(
            zip(definitions, standard_function["parameters"])
        ):
            edges.extend([
                (arguments, definition, 1, position),
                (definition, type_ids.get(type_name, type_name), 2, 0),
            ])
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
            edges,
        )
    connection.execute(
        "INSERT INTO library_imports "
        "(local_node_id, library_id, external_id, source, bundle_version) "
        "VALUES (?, ?, ?, ?, ?)",
        (local_node_id, library_id, external_id, int(bundle_version is not None), bundle_version),
    )
    connection.execute(
        "UPDATE metadata SET language_version = ? WHERE singleton = 1",
        (REGISTRY["language_version"],),
    )


def library_info(path):
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        row = connection.execute(
            "SELECT library_id, language_version FROM metadata WHERE singleton = 1"
        ).fetchone()
        if row is None:
            raise ValueError("Missing metadata row")
        return {
            "library_id": row[0],
            "language_version": row[1],
            "exports": [
                {"local_node_id": node, "external_id": external}
                for node, external in connection.execute(
                    "SELECT node_id, external_id FROM public_functions ORDER BY node_id"
                )
            ],
            "imports": [
                {"local_node_id": node, "library_id": library_id, "external_id": external,
                 "source": "standard" if source else "external", "bundle_version": bundle}
                for node, library_id, external, source, bundle in connection.execute(
                    "SELECT local_node_id, library_id, external_id, source, bundle_version "
                    "FROM library_imports ORDER BY local_node_id"
                )
            ],
        }
