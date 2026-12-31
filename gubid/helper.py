"""Atomic, ID-oriented code-database editing and function inspection."""

from contextlib import closing, nullcontext
import json
import re
import sqlite3

from .database import CONTAINMENT, PROFILES, REFERENCE, _check_version, _uri, _validate_connection
from .spec import BUILTINS, FLOAT64_OPERATIONS, NodeKind as K, REGISTRY, RESERVED_NODE_ID_MAX, float64_bits, float64_value


def _integer(value, label, low=0):
    if type(value) is not int or not low <= value < 2**63:
        raise ValueError(f"{label} must be an integer between {low} and {2**63 - 1}")
    return value


def _fields(item, required, optional=()):
    if not isinstance(item, dict):
        raise ValueError("Invalid graph batch fields: expected an object")
    missing = [name for name in required if name not in item]
    unknown = sorted(set(item) - set(required) - set(optional))
    if missing or unknown:
        problems = [f"{label} {', '.join(map(repr, names))}"
                    for label, names in (("missing", missing), ("unknown", unknown)) if names]
        allowed = f"; optional: {', '.join(optional)}" if optional else ""
        raise ValueError(f"Invalid graph batch fields: {'; '.join(problems)} "
                         f"(required: {', '.join(required)}{allowed})")


def _builtin_kind(node_id):
    name = next((name for name, value in BUILTINS.items() if value == node_id), None)
    if name is None:
        raise ValueError(f"Unknown reserved node ID {node_id}")
    if name in ("int64_type", "text_type", "bytes_type", "numeric_buffer_handle_type",
                "byte_buffer_handle_type", "positioned_file_handle_type", "optional_positioned_file_handle_type",
                "float64_type"):
        return K.BUILTIN_TYPE
    if name in REGISTRY["exception_parents"]:
        return K.EXCEPTION_TYPE
    if name.endswith("_argument"):
        return K.ARGUMENT_DEFINITION
    return K.BUILTIN_FUNCTION


_CONTROL_BUILTIN_ARGUMENTS = {
    "if_then_else": ("if_condition_argument", "if_then_argument", "if_else_argument"),
    "while_loop": ("while_condition_argument", "while_body_argument",
                   "while_break_argument", "while_continue_argument"),
    "for_loop": ("for_before_argument", "for_after_argument", "for_condition_argument",
                 "for_body_argument", "for_break_argument", "for_continue_argument"),
    "scoped_cleanup": ("scoped_body_argument", "scoped_finally_argument"),
    "try_statement": ("try_body_argument", "try_catches_argument", "try_finally_argument"),
    "aggregate_get": ("aggregate_get_value_argument", "aggregate_get_index_argument"),
    "aggregate_set": ("aggregate_set_value_argument", "aggregate_set_index_argument",
                      "aggregate_set_field_argument"),
    "optional_file_present": ("optional_file_present_value_argument",),
    "optional_file_get": ("optional_file_get_value_argument",),
}
_CONTROL_ARGUMENTS = {name for arguments in _CONTROL_BUILTIN_ARGUMENTS.values() for name in arguments}
_BUILTIN_IDS = frozenset(BUILTINS.values())


def _ensure_builtins(connection, requested, created, created_edges):
    if not isinstance(requested, list):
        raise ValueError("Built-in IDs must be a list")
    names = {node_id: name for name, node_id in BUILTINS.items()}
    needed = set()
    for node_id in requested:
        if type(node_id) is not int or node_id not in names:
            raise ValueError("Unknown built-in ID")
        name = names[node_id]
        needed.add(node_id)
        if name in _CONTROL_BUILTIN_ARGUMENTS:
            needed.update(BUILTINS[argument] for argument in _CONTROL_BUILTIN_ARGUMENTS[name])
        elif name in FLOAT64_OPERATIONS:
            needed.update(BUILTINS[argument] for argument in FLOAT64_OPERATIONS[name][0])
        elif name.endswith("_int64"):
            stem = name[:-len("_int64")]
            arguments = [argument for argument in (
                f"{stem}_left_argument", f"{stem}_right_argument", f"{stem}_value_argument"
            ) if argument in BUILTINS]
            if arguments not in ([f"{stem}_left_argument", f"{stem}_right_argument"],
                                 [f"{stem}_value_argument"]):
                raise ValueError(f"Built-in {node_id} has no supported argument shape")
            needed.update(BUILTINS[argument] for argument in arguments)
        elif _builtin_kind(node_id) == K.BUILTIN_FUNCTION:
            raise ValueError(f"Built-in {node_id} has no supported argument shape")
    argument_types = {BUILTINS[argument]: BUILTINS[source]
                      for arguments, source, _ in FLOAT64_OPERATIONS.values() for argument in arguments}
    typed_ids = {node_id for node_id in needed
                 if _builtin_kind(node_id) == K.ARGUMENT_DEFINITION and names[node_id] not in _CONTROL_ARGUMENTS}
    needed.update(argument_types.get(node_id, BUILTINS["int64_type"]) for node_id in typed_ids)
    for node_id in sorted(needed):
        kind, name = _builtin_kind(node_id), names[node_id]
        typed = node_id in typed_ids
        type_id = argument_types.get(node_id, BUILTINS["int64_type"])
        expected = [(type_id, REFERENCE)] if typed else []
        row = connection.execute("SELECT kind, activated FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
        if row is not None:
            actual = connection.execute(
                "SELECT target_id, kind FROM edges WHERE source_id = ? ORDER BY position, id", (node_id,)
            ).fetchall()
            if row != (kind, 1) or actual != expected:
                raise ValueError(f"Existing built-in node {node_id} has an incompatible shape or activation")
            continue
        connection.execute("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", (node_id, kind))
        created.append(node_id)
        if typed:
            edge = connection.execute(
                "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, 0)",
                (node_id, type_id, REFERENCE))
            created_edges.append(edge.lastrowid)


def _call_parameter_definitions(connection, function):
    row = connection.execute("SELECT kind FROM raw_nodes WHERE id = ?", (function,)).fetchone()
    if row is None or row[0] not in (K.FUNCTION_DEFINITION, K.EXTERNAL_FUNCTION, K.GHOST_FUNCTION):
        raise ValueError(f"Node {function} is not a prototype-backed function")

    def children(source):
        rows = connection.execute(
            "SELECT edges.target_id, edges.kind, edges.position, raw_nodes.kind "
            "FROM edges LEFT JOIN raw_nodes ON raw_nodes.id = edges.target_id "
            "WHERE edges.source_id = ? ORDER BY edges.position, edges.id", (source,)
        ).fetchall()
        if len({item[2] for item in rows}) != len(rows):
            raise ValueError(f"Node {source} has ambiguous edge positions")
        return rows

    prototypes = [target for target, edge, _, kind in children(function)
                  if edge == CONTAINMENT and kind == K.FUNCTION_PROTOTYPE]
    if len(prototypes) != 1:
        raise ValueError(f"Function {function} must have exactly one prototype")
    lists = [target for target, edge, _, kind in children(prototypes[0])
             if edge == CONTAINMENT and kind == K.ARGUMENT_DEFINITIONS_LIST]
    if len(lists) != 1:
        raise ValueError(f"Prototype {prototypes[0]} must have exactly one argument definitions list")
    entries = children(lists[0])
    if any(edge != CONTAINMENT or kind != K.ARGUMENT_DEFINITION for _, edge, _, kind in entries):
        raise ValueError(f"Argument definitions list {lists[0]} has invalid entries")
    definitions = [target for target, _, _, _ in entries]
    if len(set(definitions)) != len(definitions):
        raise ValueError(f"Argument definitions list {lists[0]} has duplicate definitions")
    return definitions


def apply_batch(path, document, *, preview=False, max_operations=None):
    """Apply or preview a versioned graph edit atomically."""
    if type(preview) is not bool:
        raise ValueError("Preview must be a boolean")
    return _apply_batch(document, lambda: sqlite3.connect(_uri(path, "rw"), uri=True), True,
                        preview=preview, max_operations=max_operations)


def _apply_batch_connection(connection, document):
    """Apply a batch to an idle caller-owned SQLite connection."""
    if connection.in_transaction:
        raise ValueError("Graph batch requires an idle connection")
    return _apply_batch(document, lambda: connection, False)


class _Aliases(dict):
    """The batch's aliases, remembering the last one found so that a duplicate can be named."""

    hit = None

    def __contains__(self, key):
        found = super().__contains__(key)
        self.hit = key if found else None
        return found


class _Position:
    """Tracks which authored operation is being processed, to name it in errors."""

    def __init__(self, document):
        self.operations = document.get("operations") if isinstance(document, dict) else None
        self.origin, self.index = {}, None

    def expand(self, operations, expanded):
        for index, operation in enumerate(operations):
            self.index, start = index, len(expanded)
            yield operation
            for item in expanded[start:]:
                self.origin[id(item)] = index
        self.index = None

    def track(self, operations):
        for operation in operations:
            self.index = self.origin.get(id(operation))
            yield operation
        self.index = None

    def describe(self, error):
        if self.index is None:
            return None
        operation = self.operations[self.index]
        name = ""
        if isinstance(operation, dict):
            name = str(operation.get("op"))
            if isinstance(operation.get("as"), str):
                name += f", {operation['as']!r}"
        return f"Operation {self.index} ({name}): {error}"


_BINARY_OPERATORS = (
    "add", "subtract", "multiply", "divide", "remainder",
    "less", "less_equal", "equal", "not_equal", "greater", "greater_equal", "and", "or",
    "bit_and", "bit_or", "bit_xor", "bit_shift_left", "bit_shift_right",
    "bit_shift_right_arithmetic", "bit_rotate_left", "bit_rotate_right",
    *(name for name, (arguments, _, _) in FLOAT64_OPERATIONS.items() if len(arguments) == 2),
)
_UNARY_OPERATORS = ("negate", "absolute", "not", "evaluate_bool", "bit_not",
                    *(name for name, (arguments, _, _) in FLOAT64_OPERATIONS.items() if len(arguments) == 1))


def _operator_builtin(operator):
    """Return the built-in of an operator: float64 names are complete, the others are int64."""
    return operator if operator in FLOAT64_OPERATIONS else f"{operator}_int64"


_EXCEPTION_IDS = {node_id for name, node_id in BUILTINS.items()
                  if name == "exception" or name.endswith("_exception")}


# Fields of each operation whose value is an expression, so may be written inline.
_OPERANDS = {
    "binary": ("left", "right"), "unary": ("value",), "return": ("value",), "local": ("initial",),
    "assign": ("value",), "require": ("condition",), "if": ("condition",), "while": ("condition",),
    "for": ("condition",), "try": ("body", "finally"), "aggregate_get": ("value", "index"),
    "aggregate_set": ("value", "index", "field"), "optional_file_present": ("value",),
    "optional_file_get": ("value",), "buffer_scope": ("length",), "file_scope": ("path", "mode"),
    "edge": ("target",), "variant_value": ("value",), "match": ("value",),
}


def _variant_operations(operation, internal_alias):
    """Expand a variant_type, variant_value or match builder into node and edge operations."""
    name = operation["op"]
    expanded = []

    def node(alias, kind, source=None):
        item = {"op": "node", "as": alias, "kind": int(kind)}
        if source and "intention" in source:
            item["intention"] = source["intention"]
        expanded.append(item)

    def edge(source, target, position, kind=REFERENCE):
        expanded.append({"op": "edge", "source": source, "target": target, "kind": kind, "position": position})

    def items(field):
        value = operation[field]
        if not isinstance(value, list) or not value or not all(isinstance(item, dict) for item in value):
            raise ValueError(f"{name} {field} must be a nonempty list of objects")
        return value

    if name == "variant_type":
        _fields(operation, ("op", "as", "cases"), ("intention",))
        node(operation["as"], K.VARIANT_TYPE, operation)
        for index, case in enumerate(items("cases")):
            _fields(case, ("as", "name"), ("type", "intention"))
            node(case["as"], K.RECORD_FIELD, case)
            expanded[-1]["value"] = case["name"]
            if "type" in case:
                edge(case["as"], case["type"], 0)
            edge(operation["as"], case["as"], index)
    elif name == "variant_value":
        _fields(operation, ("op", "as", "type", "case"), ("value", "intention"))
        node(operation["as"], K.VARIANT_VALUE, operation)
        edge(operation["as"], operation["type"], 0)
        edge(operation["as"], operation["case"], 1)
        if "value" in operation:
            edge(operation["as"], operation["value"], 2, CONTAINMENT)
    else:
        _fields(operation, ("op", "as", "value", "cases", "block", "position"), ("intention",))
        node(operation["as"], K.MATCH, operation)
        edge(operation["as"], operation["value"], 0, CONTAINMENT)
        for index, case in enumerate(items("cases")):
            _fields(case, ("case", "body"), ("as", "type", "intention"))
            if ("as" in case) != ("type" in case):
                raise ValueError("A match case needs both 'as' and 'type' to bind its data")
            arm = internal_alias(str(index), f"arm_{operation['as']}")
            node(arm, K.MATCH_ARM)
            edge(operation["as"], arm, index + 1, CONTAINMENT)
            edge(arm, case["case"], 0)
            if "as" in case:
                node(case["as"], K.VARIABLE, case)
                edge(case["as"], case["type"], 0)
                edge(arm, case["as"], 1, CONTAINMENT)
            edge(arm, case["body"], 2 if "as" in case else 1, CONTAINMENT)
        edge(operation["block"], operation["as"], operation["position"], CONTAINMENT)
    return expanded


def _named_field(field, expanded):
    """Add the operations that create a named field of an aggregate type and return its alias."""
    _fields(field, ("as", "name", "type"), ("intention",))
    node = {"op": "node", "as": field["as"], "kind": int(K.RECORD_FIELD), "value": field["name"]}
    if "intention" in field:
        node["intention"] = field["intention"]
    expanded.append(node)
    expanded.append({"op": "edge", "source": field["as"], "target": field["type"], "kind": REFERENCE,
                     "position": 0})
    return field["as"]


def _inline_operands(operation, internal_alias):
    """Return the operation preceded by the operations of its inline expressions."""
    added = []

    def expression(value):
        if not isinstance(value, dict):
            return value
        alias = internal_alias(str(len(added)), "inline")
        keys = sorted(value)
        key = keys[0] if len(keys) == 1 else None
        if key in ("int", "text", "float"):
            if type(value[key]) is not (int if key == "int" else str):
                raise ValueError(f"Inline {key!r} needs a {'number' if key == 'int' else 'string'}")
            added.append({"op": "node", "as": alias, "value": value[key],
                          "kind": int({"int": K.INTEGER_CONSTANT, "text": K.TEXT_CONSTANT,
                                       "float": K.FLOAT64_CONSTANT}[key])})
        elif key == "var":
            added.append({"op": "local_ref", "as": alias, "variable": value[key]})
        elif key == "arg":
            added.append({"op": "argument_ref", "as": alias, "definition": value[key]})
        elif key in _BINARY_OPERATORS:
            operands = value[key]
            if not isinstance(operands, list) or len(operands) != 2:
                raise ValueError(f"Inline {key!r} needs a list of two operands")
            left, right = (expression(item) for item in operands)
            added.append({"op": "ensure_builtins", "ids": [BUILTINS[_operator_builtin(key)]]})
            added.append({"op": "binary", "as": alias, "operator": key, "left": left, "right": right})
        elif key in _UNARY_OPERATORS:
            operand = expression(value[key])
            added.append({"op": "ensure_builtins", "ids": [BUILTINS[_operator_builtin(key)]]})
            added.append({"op": "unary", "as": alias, "operator": key, "value": operand})
        elif keys in (["args", "call"], ["args", "checked_call"]) and isinstance(value["args"], list):
            name = "call_inferred" if keys[1] == "call" else "checked_call"
            arguments = [{"value": expression(item)} for item in value["args"]]
            added.append({"op": name, "as": alias, "function": value[keys[1]], "arguments": arguments})
        elif keys in (["args", "do", "list"], ["args", "do", "map"]):
            name = keys[2]
            if not isinstance(value["args"], list):
                raise ValueError("Inline 'list' or 'map' needs a list of 'args'")
            arguments = [expression(item) for item in value["args"]]
            added.append({"op": name, "as": alias, "do": value["do"], "type": value[name], "args": arguments})
        else:
            raise ValueError(f"Unknown inline expression with keys {', '.join(map(repr, keys))}")
        return alias

    if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
        return [operation]
    name, result = operation["op"], dict(operation)
    for field in _OPERANDS.get(name, ()):
        if field in result:
            result[field] = expression(result[field])
    if name in ("call", "call_inferred", "checked_call") and isinstance(result.get("arguments"), list):
        result["arguments"] = [{**item, "value": expression(item["value"])}
                               if isinstance(item, dict) and "value" in item else item
                               for item in result["arguments"]]
    if name == "try" and isinstance(result.get("catches"), list):
        result["catches"] = [{**item, "value": expression(item["value"])}
                             if isinstance(item, dict) and "value" in item else item
                             for item in result["catches"]]
    if name == "aggregate_value" and isinstance(result.get("values"), list):
        result["values"] = [expression(item) for item in result["values"]]
    return [*added, result]


_NESTED_STATEMENTS = ("local", "assign", "require", "return", "if", "while", "for", "cleanup",
                      "try_statement", "match", "buffer_scope", "file_scope", "owned")


def _uses(value, name):
    """Whether a part of an operation refers to a name."""
    if isinstance(value, dict):
        return any(_uses(item, name) for key, item in value.items()
                   if key not in ("op", "as", "do", "text", "name", "intention"))
    if isinstance(value, list):
        return any(_uses(item, name) for item in value)
    return value == name


def _flatten_statements(operation, internal_alias):
    """Return the operation preceded by the blocks and statements written inside it."""
    flat = []

    def statements(items, block, returns):
        position = 0
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("A nested statement must be an object")
            if "block" in item or "position" in item:
                raise ValueError("A nested statement takes no 'block' or 'position'")
            alias = item.get("as")
            # An item named and used elsewhere in the function is a value, not a statement.
            if (item.get("op") in _NESTED_STATEMENTS or not isinstance(alias, str)
                    or not _uses(operation, alias)):
                item = {**item, "block": block, "position": position}
                position += 1
            else:
                item = dict(item)
            if "as" not in item:
                item["as"] = internal_alias(f"s{len(flat)}", "inline")
            if returns and item.get("op") == "return":
                item = {"ghost": returns[0], "definition": returns[1], **item}
            add(item, returns)

    def inline_block(holder, field, returns):
        items = holder.get(field)
        if isinstance(items, list):
            alias = internal_alias(f"s{len(flat)}", "inline")
            flat.append({"op": "node", "as": alias, "kind": int(K.BLOCK)})
            statements(items, alias, returns)
            holder[field] = alias

    def add(current, returns):
        name = current.get("op") if isinstance(current, dict) else None
        if not isinstance(name, str):
            flat.append(current)
            return
        if name == "function" and isinstance(current.get("body"), list):
            head = {key: value for key, value in current.items() if key != "body"}
            for field in ("body_as", "return_as", "return_argument_as"):
                head.setdefault(field, internal_alias(f"{field}_{len(flat)}", "inline"))
            flat.append(head)
            statements(current["body"], head["body_as"], (head["return_as"], head["return_argument_as"]))
            return
        current = dict(current)
        fields = ()
        if name == "if":
            if isinstance(current.get("then"), list):
                current.setdefault("else", [])
            fields = ("then", "else")
        elif name in ("while", "for"):
            if isinstance(current.get("body"), list):
                if name == "for":
                    current.setdefault("before", [])
                    current.setdefault("after", [])
                for field in ("break_as", "continue_as"):
                    current.setdefault(field, internal_alias(f"{field}_{len(flat)}", "inline"))
            fields = ("before", "after", "body") if name == "for" else ("body",)
        elif name == "cleanup":
            if isinstance(current.get("body"), list):
                current.setdefault("finally", [])
            fields = ("body", "finally")
        elif name == "try_statement":
            inline_block(current, "body", returns)
            if isinstance(current.get("catches"), list):
                current["catches"] = [dict(item) if isinstance(item, dict) else item
                                      for item in current["catches"]]
                for item in current["catches"]:
                    if isinstance(item, dict):
                        inline_block(item, "block", returns)
            fields = ("finally",)
        elif name in ("buffer_scope", "file_scope"):
            fields = ("body",)
        elif name == "match" and isinstance(current.get("cases"), list):
            current["cases"] = [dict(item) if isinstance(item, dict) else item for item in current["cases"]]
            for item in current["cases"]:
                if isinstance(item, dict):
                    inline_block(item, "body", returns)
        for field in fields:
            inline_block(current, field, returns)
        flat.append(current)

    add(operation, None)
    return flat


def _validate_batch_document(document, *, max_operations=None, position=None):
    _fields(document, ("format", "version", "operations"), ("profile", "semantic", "allow_unimplemented"))
    if document["format"] != "gubid-graph-batch" or type(document["version"]) is not int or document["version"] != 1:
        raise ValueError("Unsupported graph batch format")
    operations = document["operations"]
    profile, semantic = document.get("profile", "draft"), document.get("semantic", False)
    if not isinstance(operations, list) or profile not in PROFILES or type(semantic) is not bool:
        raise ValueError("Invalid graph batch options")
    if max_operations is not None:
        _integer(max_operations, "Maximum operations")
        if len(operations) > max_operations:
            raise ValueError("Graph batch operation count exceeds limit")
    if semantic and profile not in ("executable", "library"):
        raise ValueError("Semantic validation requires an executable or library profile")
    allow = document.get("allow_unimplemented", False)
    if type(allow) is not bool or (allow and not (semantic and profile == "executable")):
        raise ValueError("allow_unimplemented requires semantic executable validation")
    used_strings = set()
    pending = [document]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
        elif isinstance(item, str):
            used_strings.add(item)

    def internal_alias(label, scope):
        alias = f"__gubid_{scope}_{label}"
        while alias in used_strings:
            alias += "_"
        used_strings.add(alias)
        return alias

    expanded = []
    position = position or _Position(document)
    # Nested statements and inline expressions become ordinary operations, attributed to the
    # operation holding them.
    flattened = (item for operation in position.expand(operations, expanded)
                 for statement in _flatten_statements(operation, internal_alias)
                 for item in _inline_operands(statement, internal_alias))
    for operation in flattened:
        if isinstance(operation, dict) and operation.get("op") in ("standard_function", "library_function"):
            origin = ("manifest",) if operation["op"] == "library_function" else ("library_id",)
            optional = ("intention", "parameters", "result")
            if operation["op"] == "library_function":
                optional += ("parameter_types_as", "result_type_as")
            _fields(operation, ("op", "as", "external_id", *origin), optional)
            signature = {key: operation[key] for key in ("parameters", "result") if key in operation}
            expanded.append({key: value for key, value in operation.items() if key not in signature})
            if signature:
                expanded.append({"op": "signature_intentions", "function": operation["as"], **signature})
            continue
        if isinstance(operation, dict) and operation.get("op") == "try_statement":
            catches = operation.get("catches")
            caught = [clause["type"] for clause in catches
                      if isinstance(clause, dict) and type(clause.get("type")) is int
                      and clause["type"] in _EXCEPTION_IDS] if isinstance(catches, list) else []
            expanded.append({"op": "ensure_builtins", "ids": [BUILTINS["try_statement"], *caught]})
            if "finally" not in operation:
                empty = internal_alias("finally", "try")
                expanded.append({"op": "node", "as": empty, "kind": int(K.BLOCK)})
                operation = {**operation, "finally": empty}
        if isinstance(operation, dict) and operation.get("op") in ("buffer_scope", "file_scope"):
            scope = operation["op"]
            is_file = scope == "file_scope"
            if is_file:
                _fields(operation, ("op", "as", "resource_as", "value_as", "open", "close",
                                    "path", "mode", "body", "block", "position"), ("intention",))
                type_id = BUILTINS["positioned_file_handle_type"]
                acquire, release_function = operation["open"], operation["close"]
                arguments = [{"value": operation["path"]}, {"value": operation["mode"]}]
            else:
                _fields(operation, ("op", "as", "resource_as", "value_as", "family", "allocate", "free",
                                    "length", "body", "block", "position"), ("intention",))
                family = operation["family"]
                if family not in ("numeric", "bytes"):
                    raise ValueError("Buffer scope family must be numeric or bytes")
                type_id = BUILTINS["numeric_buffer_handle_type" if family == "numeric" else "byte_buffer_handle_type"]
                acquire, release_function = operation["allocate"], operation["free"]
                arguments = [{"value": operation["length"]}]
            scope_body, empty, final, allocate, owner, owner_value, inner, release = (
                internal_alias(name, scope) for name in
                ("body", "empty", "final", "allocate", "owner", "owner_value", "inner", "release"))
            expanded.extend([
                {"op": "ensure_builtins", "ids": [type_id, BUILTINS["scoped_cleanup"]]},
                *({"op": "node", "as": alias, "kind": int(K.BLOCK)} for alias in (scope_body, empty, final)),
                {"op": "checked_call", "as": allocate, "function": acquire, "arguments": arguments},
                {"op": "local", "as": owner, "value_as": owner_value, "type": type_id,
                 "initial": allocate, "block": scope_body, "position": 0,
                 "intention": "Original handle of the scope, kept to release it."},
                {"op": "local", "as": operation["resource_as"], "value_as": operation["value_as"],
                 "type": type_id, "initial": owner_value, "block": scope_body, "position": 1,
                 "intention": "Handle that the scope body uses."},
                {"op": "checked_call", "as": release, "function": release_function,
                 "arguments": [{"value": owner_value}], "block": final, "position": 0},
                {"op": "cleanup", "as": inner, "body": operation["body"], "finally": final,
                 "block": scope_body, "position": 2},
                {"op": "cleanup", "as": operation["as"], "body": scope_body, "finally": empty,
                 "block": operation["block"], "position": operation["position"],
                 **({"intention": operation["intention"]} if "intention" in operation else {})},
            ])
            continue
        if isinstance(operation, dict) and operation.get("op") in ("variant_type", "variant_value", "match"):
            expanded.extend(_variant_operations(operation, internal_alias))
            continue
        if isinstance(operation, dict) and operation.get("op") in ("aggregate_type", "aggregate_value"):
            is_type = operation["op"] == "aggregate_type"
            _fields(operation, ("op", "as", "fields") if is_type else ("op", "as", "type", "values"),
                    ("intention",))
            items = operation["fields" if is_type else "values"]
            if not isinstance(items, list):
                raise ValueError("Aggregate fields or values must be a list")
            node = {"op": "node", "as": operation["as"],
                    "kind": int(K.AGGREGATE_TYPE if is_type else K.AGGREGATE_VALUE)}
            if "intention" in operation:
                node["intention"] = operation["intention"]
            expanded.append(node)
            if not is_type:
                expanded.append({"op": "edge", "source": operation["as"], "target": operation["type"],
                                 "kind": REFERENCE, "position": 0})
            else:
                items = [_named_field(item, expanded) if isinstance(item, dict) else item for item in items]
            expanded.extend({"op": "edge", "source": operation["as"], "target": item,
                             "kind": REFERENCE if is_type else CONTAINMENT,
                             "position": index if is_type else index + 1}
                            for index, item in enumerate(items))
            continue
        if isinstance(operation, dict) and operation.get("op") in ("optional_file_present", "optional_file_get"):
            _fields(operation, ("op", "as", "value"), ("intention", "arguments_as"))
            name = operation["op"]
            call = {"op": "call", "as": operation["as"], "function": BUILTINS[name],
                    "arguments": [{"definition": BUILTINS[f"{name}_value_argument"],
                                   "value": operation["value"]}]}
            for field in ("intention", "arguments_as"):
                if field in operation:
                    call[field] = operation[field]
            expanded.append(call)
            continue
        if isinstance(operation, dict) and operation.get("op") in ("aggregate_get", "aggregate_set"):
            is_set = operation["op"] == "aggregate_set"
            _fields(operation, ("op", "as", "value", "index", "field") if is_set else
                    ("op", "as", "value", "index"), ("intention", "arguments_as"))
            name = operation["op"]
            operands = ("value", "index", "field") if is_set else ("value", "index")
            call = {"op": "call", "as": operation["as"], "function": BUILTINS[name],
                    "arguments": [{"definition": BUILTINS[f"{name}_{item}_argument"],
                                   "value": operation[item]} for item in operands]}
            for field in ("intention", "arguments_as"):
                if field in operation:
                    call[field] = operation[field]
            expanded.append(call)
            continue
        if isinstance(operation, dict) and operation.get("op") == "return":
            _fields(operation, ("op", "as", "ghost", "definition", "value", "block", "position"),
                    ("intention", "arguments_as", "argument_as"))
            call = {
                "op": "return", "as": operation["as"], "function": operation["ghost"],
                "arguments": [{"definition": operation["definition"], "value": operation["value"]}],
                "block": operation["block"], "position": operation["position"],
            }
            if "intention" in operation:
                call["intention"] = operation["intention"]
            if "arguments_as" in operation:
                call["arguments_as"] = operation["arguments_as"]
            if "argument_as" in operation:
                call["arguments"][0]["as"] = operation["argument_as"]
            expanded.append(call)
            continue
        if isinstance(operation, dict) and operation.get("op") == "unary":
            _fields(operation, ("op", "as", "operator", "value"),
                    ("intention", "arguments_as", "argument_as"))
            operator = operation["operator"]
            if not isinstance(operator, str) or operator not in _UNARY_OPERATORS:
                raise ValueError("Unsupported unary operator")
            call = {
                "op": "call", "as": operation["as"], "function": BUILTINS[_operator_builtin(operator)],
                "arguments": [{"definition": BUILTINS[f"{operator}_value_argument"], "value": operation["value"]}],
            }
            if "intention" in operation:
                call["intention"] = operation["intention"]
            if "arguments_as" in operation:
                call["arguments_as"] = operation["arguments_as"]
            if "argument_as" in operation:
                call["arguments"][0]["as"] = operation["argument_as"]
            expanded.append(call)
            continue
        if not isinstance(operation, dict) or operation.get("op") != "binary":
            expanded.append(operation)
            continue
        _fields(operation, ("op", "as", "operator", "left", "right"),
                ("intention", "arguments_as", "left_as", "right_as"))
        operator = operation["operator"]
        if not isinstance(operator, str) or operator not in _BINARY_OPERATORS:
            raise ValueError("Unsupported binary operator")
        call = {
            "op": "call", "as": operation["as"], "function": BUILTINS[_operator_builtin(operator)],
            "arguments": [
                {"definition": BUILTINS[f"{operator}_left_argument"], "value": operation["left"]},
                {"definition": BUILTINS[f"{operator}_right_argument"], "value": operation["right"]},
            ],
        }
        if "intention" in operation:
            call["intention"] = operation["intention"]
        if "arguments_as" in operation:
            call["arguments_as"] = operation["arguments_as"]
        for index, name in enumerate(("left_as", "right_as")):
            if name in operation:
                call["arguments"][index]["as"] = operation[name]
        expanded.append(call)
    return expanded, profile, semantic


def _apply_batch(document, connect, owned, *, preview=False, max_operations=None):
    position = _Position(document)
    try:
        return _apply_positioned(document, connect, owned, position, preview=preview,
                                 max_operations=max_operations)
    except ValueError as error:
        message = position.describe(error)
        if message is None:
            raise
        raise ValueError(message) from error


_BUILDER_VERSIONS = {"throw": 3, "try": 3, "try_statement": 3, "aggregate_type": 14,
                     "checked_call": 16, "buffer_scope": 16, "require": 23}
# Builders that expand into plain nodes are recognized by the kinds they create.
_NODE_KIND_VERSIONS = {int(kind): 26 for kind in (K.VARIANT_TYPE, K.VARIANT_VALUE, K.MATCH, K.MATCH_ARM)}


def _raise_language_version(connection, operations):
    """Upgrade the program when a builder needs a newer language version, as binding does.

    Versions only enable features, so existing code keeps its meaning. Return the new
    version, or None when nothing changed.
    """
    needed = max((_NODE_KIND_VERSIONS.get(operation.get("kind"), 0) if operation["op"] == "node"
                  else _BUILDER_VERSIONS.get(operation["op"], 0) for operation in operations), default=0)
    current = connection.execute("SELECT language_version FROM metadata WHERE singleton = 1").fetchone()
    if current is None or current[0] not in range(1, needed):
        return None
    connection.execute("UPDATE metadata SET language_version = ? WHERE singleton = 1",
                       (REGISTRY["language_version"],))
    return REGISTRY["language_version"]


def _apply_positioned(document, connect, owned, position, *, preview, max_operations):
    operations, profile, semantic = _validate_batch_document(
        document, max_operations=max_operations, position=position)
    with (closing(connect()) if owned else nullcontext(connect())) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            _check_version(connection)
            explicit = set()
            for operation in position.track(operations):
                if not isinstance(operation, dict) or not isinstance(operation.get("op"), str):
                    raise ValueError("Invalid graph operation")
                if operation["op"] == "node" and "id" in operation:
                    node_id = _integer(operation["id"], "Node ID", 1)
                    if node_id in explicit:
                        raise ValueError(f"Duplicate requested node ID {node_id}")
                    explicit.add(node_id)
            maximum = connection.execute("SELECT COALESCE(MAX(id), 0) FROM raw_nodes").fetchone()[0]
            next_id = max(maximum, RESERVED_NODE_ID_MAX) + 1
            aliases, created, ensured_edges = _Aliases(), [], []
            calls, locals_, controls, functions, tries, statement_tries = {}, {}, {}, {}, {}, {}
            inferred_calls = []

            def allocate():
                nonlocal next_id
                while next_id in explicit:
                    next_id += 1
                node_id = _integer(next_id, "Allocated node ID", 1)
                next_id += 1
                return node_id

            def _bind(node, library_id, external_id, signature, bundle_version, intention):
                from .library import _bind_connection

                new = [node]

                def allocate_part():
                    new.append(allocate())
                    return new[-1]

                _bind_connection(connection, node, library_id, external_id, signature, bundle_version,
                                 from_manifest=bundle_version is None, allocate=allocate_part)
                connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?", (intention, node))
                created.extend(new)
                ensured_edges.extend(row[0] for part in new for row in connection.execute(
                    "SELECT id FROM edges WHERE source_id = ? ORDER BY position", (part,)))
                return new

            def _new_alias(operation):
                alias = operation["as"]
                if not isinstance(alias, str) or not alias or alias in aliases:
                    raise ValueError("Node aliases must be unique nonempty strings")
                return alias

            def _bind_standard(operation):
                from .stdlib import ROOT, catalog

                alias = _new_alias(operation)
                library_id = _integer(operation["library_id"], "Library ID", 1)
                external_id = _integer(operation["external_id"], "External function ID", 1)
                texts = json.loads((ROOT / "native-intentions.json").read_text(encoding="utf-8"))
                intention = operation.get("intention", texts.get(str(library_id), {}).get(str(external_id), ""))
                if not isinstance(intention, str):
                    raise ValueError("Invalid node intention")
                data = catalog()
                function = next((
                    function for item in data["libraries"] if item["library_id"] == library_id
                    for function in item["functions"] if function["external_id"] == external_id
                ), None)
                if function is None:
                    raise ValueError(f"Unknown standard library function {library_id}:{external_id}")
                node = allocate()
                _bind(node, library_id, external_id, function, data["bundle_version"], intention)
                aliases[alias] = node

            imported_records = {}

            def _bind_library(operation):
                from .library import (_local_record, _manifest_signature, _published_intentions,
                                      _published_types, _read_manifest, _record_aliases)

                alias = _new_alias(operation)
                external_id = _integer(operation["external_id"], "External function ID", 1)
                manifest = operation["manifest"]
                if not isinstance(manifest, str) or not manifest:
                    raise ValueError("Library manifest must be a path")
                document = _read_manifest(manifest)
                signature = _manifest_signature(document, external_id, aggregates=True)
                published = _published_intentions(manifest, document).get(external_id, {})
                intention = operation.get("intention", published.get("intention", ""))
                if not isinstance(intention, str):
                    raise ValueError("Invalid node intention")
                parameter_names = operation.get("parameter_types_as", [None] * len(signature["parameters"]))
                if (not isinstance(parameter_names, list)
                        or len(parameter_names) != len(signature["parameters"])):
                    raise ValueError("parameter_types_as needs one name or null for each parameter")
                names = [*parameter_names, operation.get("result_type_as")]
                items = [*signature["parameters"], signature["result"]]
                if any(name is not None and not isinstance(item, dict) for name, item in zip(names, items)):
                    raise ValueError("Only a record type of a library can be named")
                if any(isinstance(item, dict) for item in items):
                    parameters, result, nodes, targets = _published_types(manifest, document, external_id)
                    new = []
                    for index, published_id in enumerate((*parameters, result)):
                        if not isinstance(items[index], dict):
                            continue
                        items[index] = _local_record(connection, published_id, nodes, targets,
                                                     imported_records, allocate, new)
                        if names[index] is None:
                            continue
                        for name, value in ((names[index], items[index]),
                                            *_record_aliases(connection, names[index], items[index])):
                            if not isinstance(name, str) or not name or aliases.get(name, value) != value:
                                raise ValueError("Node aliases must be unique nonempty strings")
                            aliases[name] = value
                    created.extend(new)
                    ensured_edges.extend(row[0] for part in new for row in connection.execute(
                        "SELECT id FROM edges WHERE source_id = ? ORDER BY position", (part,)))
                    signature = {"parameters": items[:-1], "result": items[-1]}
                node = allocate()
                parts = _bind(node, document["library_id"], external_id, signature, None, intention)
                # The publisher's parameter and result meanings travel with the prototype.
                for kind, texts in ((K.ARGUMENT_DEFINITION, published.get("parameters", [])),
                                    (K.RETURN_DEFINITION, published.get("results", []))):
                    definitions = [part for part in parts if connection.execute(
                        "SELECT kind FROM raw_nodes WHERE id = ?", (part,)).fetchone()[0] == kind]
                    connection.executemany("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                                           zip(texts, definitions))
                aliases[alias] = node

            for operation in position.track(operations):
                if operation["op"] == "ensure_builtins":
                    _fields(operation, ("op", "ids"))
                    _ensure_builtins(connection, operation["ids"], created, ensured_edges)
                    continue
                if operation["op"] == "standard_function":
                    _fields(operation, ("op", "as", "library_id", "external_id"), ("intention",))
                    _bind_standard(operation)
                    continue
                if operation["op"] == "library_function":
                    _fields(operation, ("op", "as", "manifest", "external_id"),
                            ("intention", "parameter_types_as", "result_type_as"))
                    _bind_library(operation)
                    continue
                if operation["op"] == "exception_type":
                    alias = operation["as"]
                    if not isinstance(alias, str) or not alias or alias in aliases:
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    node = allocate()
                    connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                                       (node, K.EXCEPTION_TYPE, intention))
                    aliases[alias] = node
                    created.append(node)
                    continue
                if operation["op"] in ("throw", "try", "require"):
                    name = operation["op"]
                    required = (("op", "as", "exception", "result_type") if name == "throw" else
                                ("op", "as", "condition", "exception") if name == "require" else
                                ("op", "as", "body", "catches", "finally"))
                    extra = {"require": ("intention", "block", "position"),
                             "try": ("intention", "catch_list_as"), "throw": ("intention",)}[name]
                    _fields(operation, required, extra)
                    if ("block" in operation) != ("position" in operation):
                        raise ValueError("Require statements need both block and position")
                    alias = operation["as"]
                    if not isinstance(alias, str) or not alias or alias in aliases:
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    node = allocate()
                    kind = {"throw": K.THROW, "require": K.REQUIRE, "try": K.TRY_CATCH_FINALLY}[name]
                    nodes = [(node, kind, intention)]
                    if name == "try":
                        clauses = operation["catches"]
                        if not isinstance(clauses, list) or not clauses:
                            raise ValueError("Try catches must be a nonempty list")
                        for clause in clauses:
                            _fields(clause, ("type", "value"), ("as",))
                        names = [alias]
                        if "catch_list_as" in operation:
                            names.append(operation["catch_list_as"])
                        names.extend(clause["as"] for clause in clauses if "as" in clause)
                        if (any(not isinstance(item, str) or not item or item in aliases for item in names)
                                or len(set(names)) != len(names)):
                            raise ValueError("Node aliases must be unique nonempty strings")
                        catch_list = allocate()
                        catch_nodes = [allocate() for _ in clauses]
                        nodes.extend([(catch_list, K.CATCH_LIST, ""),
                                      *((item, K.CATCH, "") for item in catch_nodes)])
                        if "catch_list_as" in operation:
                            aliases[operation["catch_list_as"]] = catch_list
                        for clause, catch in zip(clauses, catch_nodes):
                            if "as" in clause:
                                aliases[clause["as"]] = catch
                        tries[node] = (catch_list, catch_nodes)
                    connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", nodes)
                    aliases[alias] = node
                    created.extend(item[0] for item in nodes)
                    continue
                if operation["op"] == "function":
                    _fields(operation, ("op", "as", "body_as", "return_as", "return_argument_as",
                                        "result_type", "arguments"),
                            ("intention", "result_intention", "return_argument_intention",
                             "prototype_as", "returns_as", "arguments_as",
                             "return_definition_as", "ghost_prototype_as", "ghost_returns_as",
                             "ghost_arguments_as"))
                    arguments = operation["arguments"]
                    if not isinstance(arguments, list):
                        raise ValueError("Function arguments must be a list")
                    for argument in arguments:
                        _fields(argument, ("as", "type"), ("intention",))
                    names = [operation["as"], operation["body_as"], operation["return_as"],
                             operation["return_argument_as"], *(item["as"] for item in arguments)]
                    optional_names = ("prototype_as", "returns_as", "arguments_as", "return_definition_as",
                                      "ghost_prototype_as", "ghost_returns_as", "ghost_arguments_as")
                    all_names = names + [operation[field] for field in optional_names if field in operation]
                    if (any(not isinstance(alias, str) or not alias or alias in aliases for alias in all_names)
                            or len(set(all_names)) != len(all_names)):
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    result_intention = operation.get("result_intention", "")
                    return_argument_intention = operation.get("return_argument_intention", "")
                    if any(not isinstance(text, str) for text in
                           (intention, result_intention, return_argument_intention,
                            *(argument.get("intention", "") for argument in arguments))):
                        raise ValueError("Invalid node intention")
                    function, prototype, returns, argument_list, body, ghost, ghost_prototype, \
                        ghost_returns, ghost_arguments, return_definition, ghost_argument = (
                            allocate() for _ in range(11))
                    definitions = [allocate() for _ in arguments]
                    nodes = [
                        (function, K.FUNCTION_DEFINITION, intention),
                        (prototype, K.FUNCTION_PROTOTYPE, ""), (returns, K.RETURN_DEFINITIONS_LIST, ""),
                        (argument_list, K.ARGUMENT_DEFINITIONS_LIST, ""), (body, K.BLOCK, ""),
                        (ghost, K.GHOST_FUNCTION, ""), (ghost_prototype, K.FUNCTION_PROTOTYPE, ""),
                        (ghost_returns, K.RETURN_DEFINITIONS_LIST, ""),
                        (ghost_arguments, K.ARGUMENT_DEFINITIONS_LIST, ""),
                        (return_definition, K.RETURN_DEFINITION, result_intention),
                        (ghost_argument, K.ARGUMENT_DEFINITION, return_argument_intention),
                        *((node, K.ARGUMENT_DEFINITION, argument.get("intention", ""))
                          for node, argument in zip(definitions, arguments)),
                    ]
                    connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", nodes)
                    for alias, node in zip(names, (function, body, ghost, ghost_argument, *definitions)):
                        aliases[alias] = node
                    for field, node in zip(optional_names, (prototype, returns, argument_list, return_definition,
                                                            ghost_prototype, ghost_returns, ghost_arguments)):
                        if field in operation:
                            aliases[operation[field]] = node
                    created.extend(node[0] for node in nodes)
                    functions[function] = (prototype, returns, argument_list, body, ghost, ghost_prototype,
                                           ghost_returns, ghost_arguments, return_definition,
                                           ghost_argument, definitions)
                    continue
                if operation["op"] == "try_statement":
                    _fields(operation, ("op", "as", "body", "catches", "finally", "block", "position"),
                            ("intention", "catch_list_as"))
                    alias, clauses = operation["as"], operation["catches"]
                    if not isinstance(alias, str) or not alias or alias in aliases:
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    if not isinstance(clauses, list) or not clauses:
                        raise ValueError("Try catches must be a nonempty list")
                    for clause in clauses:
                        _fields(clause, ("type", "block"), ("as",))
                    names = [alias]
                    if "catch_list_as" in operation:
                        names.append(operation["catch_list_as"])
                    names.extend(clause["as"] for clause in clauses if "as" in clause)
                    if (any(not isinstance(item, str) or not item or item in aliases for item in names)
                            or len(set(names)) != len(names)):
                        raise ValueError("Node aliases must be unique nonempty strings")
                    call, argument_list, catch_list = allocate(), allocate(), allocate()
                    argument_nodes = [allocate() for _ in range(3)]
                    catch_nodes = [allocate() for _ in clauses]
                    nodes = [(call, K.FUNCTION_CALL, intention), (argument_list, K.ARGUMENT_LIST, ""),
                             (catch_list, K.CATCH_LIST, ""),
                             *((item, K.ARGUMENT, "") for item in argument_nodes),
                             *((item, K.CATCH, "") for item in catch_nodes)]
                    connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", nodes)
                    aliases[alias] = call
                    if "catch_list_as" in operation:
                        aliases[operation["catch_list_as"]] = catch_list
                    for clause, catch in zip(clauses, catch_nodes):
                        if "as" in clause:
                            aliases[clause["as"]] = catch
                    created.extend(item[0] for item in nodes)
                    statement_tries[call] = (argument_list, argument_nodes, catch_list, catch_nodes)
                    continue
                if operation["op"] in ("if", "while", "for", "cleanup"):
                    name = operation["op"]
                    required = {
                        "if": ("op", "as", "condition", "then", "else", "block", "position"),
                        "while": ("op", "as", "condition", "body", "break_as", "continue_as",
                                  "block", "position"),
                        "for": ("op", "as", "before", "after", "condition", "body", "break_as",
                                "continue_as", "block", "position"),
                        "cleanup": ("op", "as", "body", "finally", "block", "position"),
                    }[name]
                    argument_alias_fields = {
                        "if": ("condition_argument_as", "then_argument_as", "else_argument_as"),
                        "while": ("condition_argument_as", "body_argument_as",
                                  "break_argument_as", "continue_argument_as"),
                        "for": ("before_argument_as", "after_argument_as", "condition_argument_as",
                                "body_argument_as", "break_argument_as", "continue_argument_as"),
                        "cleanup": ("body_argument_as", "finally_argument_as"),
                    }[name]
                    _fields(operation, required, ("intention", "arguments_as", *argument_alias_fields))
                    names = [operation["as"]]
                    if name in ("while", "for"):
                        names.extend((operation["break_as"], operation["continue_as"]))
                    ghosts_names = names[1:]
                    if "arguments_as" in operation:
                        names.append(operation["arguments_as"])
                    names.extend(operation[field] for field in argument_alias_fields if field in operation)
                    if (any(not isinstance(alias, str) or not alias or alias in aliases for alias in names)
                            or len(set(names)) != len(names)):
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    call, argument_list = allocate(), allocate()
                    argument_nodes = [allocate() for _ in range({"if": 3, "while": 4, "for": 6, "cleanup": 2}[name])]
                    nodes = [(call, K.FUNCTION_CALL, intention), (argument_list, K.ARGUMENT_LIST, ""),
                             *((node, K.ARGUMENT, "") for node in argument_nodes)]
                    ghosts = []
                    if name in ("while", "for"):
                        for alias in ghosts_names:
                            ghost, prototype, returns, arguments = (allocate() for _ in range(4))
                            aliases[alias] = ghost
                            ghosts.append((ghost, prototype, returns, arguments))
                            nodes.extend([(ghost, K.GHOST_FUNCTION, ""), (prototype, K.FUNCTION_PROTOTYPE, ""),
                                          (returns, K.RETURN_DEFINITIONS_LIST, ""),
                                          (arguments, K.ARGUMENT_DEFINITIONS_LIST, "")])
                    connection.executemany(
                        "INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", nodes)
                    aliases[names[0]] = call
                    if "arguments_as" in operation:
                        aliases[operation["arguments_as"]] = argument_list
                    for field, argument in zip(argument_alias_fields, argument_nodes):
                        if field in operation:
                            aliases[operation[field]] = argument
                    created.extend(node[0] for node in nodes)
                    controls[call] = (argument_list, argument_nodes, ghosts)
                    continue
                if operation["op"] in ("local_ref", "argument_ref", "assign"):
                    required = {
                        "local_ref": ("op", "as", "variable"),
                        "argument_ref": ("op", "as", "definition"),
                        "assign": ("op", "as", "variable", "value", "block", "position"),
                    }[operation["op"]]
                    _fields(operation, required, ("intention",))
                    alias = operation["as"]
                    if not isinstance(alias, str) or not alias or alias in aliases:
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    node_id = allocate()
                    kind = {"local_ref": K.VARIABLE_VALUE, "argument_ref": K.ARGUMENT_VALUE,
                            "assign": K.VARIABLE_ASSIGNMENT}[operation["op"]]
                    connection.execute("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                                       (node_id, kind, intention))
                    aliases[alias] = node_id
                    created.append(node_id)
                    continue
                if operation["op"] == "local":
                    _fields(operation, ("op", "as", "type", "initial", "block", "position"),
                            ("intention", "value_as", "definition_as"))
                    names = [operation["as"], *(operation[field] for field in ("value_as", "definition_as")
                                                if field in operation)]
                    if (any(not isinstance(alias, str) or not alias or alias in aliases for alias in names)
                            or len(set(names)) != len(names)):
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    variable, declaration = allocate(), allocate()
                    value_node = allocate() if "value_as" in operation else None
                    nodes = [(variable, K.VARIABLE, intention), (declaration, K.VARIABLE_DEFINITION, "")]
                    if value_node is not None:
                        nodes.append((value_node, K.VARIABLE_VALUE, ""))
                        aliases[operation["value_as"]] = value_node
                    connection.executemany("INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)", nodes)
                    aliases[operation["as"]] = variable
                    if "definition_as" in operation:
                        aliases[operation["definition_as"]] = declaration
                    created.extend(node[0] for node in nodes)
                    locals_[variable] = (declaration, value_node)
                    continue
                if operation["op"] in ("call", "return", "call_inferred", "checked_call"):
                    _fields(operation, ("op", "as", "function", "arguments"),
                            ("intention", "block", "position", "arguments_as"))
                    if ("block" in operation) != ("position" in operation):
                        raise ValueError("Call attachment requires both block and position")
                    alias, arguments = operation["as"], operation["arguments"]
                    if not isinstance(alias, str) or not alias or alias in aliases:
                        raise ValueError("Node aliases must be unique nonempty strings")
                    if not isinstance(arguments, list):
                        raise ValueError("Call arguments must be a list")
                    for argument in arguments:
                        required = (("value",) if operation["op"] in ("call_inferred", "checked_call")
                                    else ("definition", "value"))
                        _fields(argument, required, ("as",))
                    names = [alias]
                    if "arguments_as" in operation:
                        names.append(operation["arguments_as"])
                    names.extend(argument["as"] for argument in arguments if "as" in argument)
                    if (any(not isinstance(item, str) or not item or item in aliases for item in names)
                            or len(set(names)) != len(names)):
                        raise ValueError("Node aliases must be unique nonempty strings")
                    intention = operation.get("intention", "")
                    if not isinstance(intention, str):
                        raise ValueError("Invalid node intention")
                    call, argument_list = allocate(), allocate()
                    argument_nodes = [allocate() for _ in arguments]
                    connection.executemany(
                        "INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
                        [(call, K.CHECKED_FUNCTION_CALL if operation["op"] == "checked_call" else K.FUNCTION_CALL,
                          intention), (argument_list, K.ARGUMENT_LIST, ""),
                         *((node, K.ARGUMENT, "") for node in argument_nodes)])
                    aliases[alias] = call
                    if "arguments_as" in operation:
                        aliases[operation["arguments_as"]] = argument_list
                    for argument, node in zip(arguments, argument_nodes):
                        if "as" in argument:
                            aliases[argument["as"]] = node
                    created.extend([call, argument_list, *argument_nodes])
                    calls[call] = (argument_list, argument_nodes)
                    continue
                if operation["op"] != "node":
                    continue
                _fields(operation, ("op", "kind"), ("id", "as", "intention", "activated", "value"))
                alias = operation.get("as")
                if alias is not None and (not isinstance(alias, str) or not alias or alias in aliases):
                    raise ValueError("Node aliases must be unique nonempty strings")
                if "id" not in operation and alias is None:
                    raise ValueError("An automatically allocated node requires an alias")
                node_id = operation.get("id")
                if node_id is None:
                    node_id = allocate()
                if type(operation["kind"]) is not int:
                    raise ValueError("Node kind must be an integer")
                try:
                    kind = K(operation["kind"])
                except ValueError as error:
                    raise ValueError(f"Unknown node kind {operation['kind']}") from error
                if node_id <= RESERVED_NODE_ID_MAX and kind != _builtin_kind(node_id):
                    raise ValueError(f"Node {node_id} uses a reserved ID incorrectly")
                intention = operation.get("intention", "")
                active = operation.get("activated", 1)
                if not isinstance(intention, str) or type(active) is not int or active not in (0, 1):
                    raise ValueError("Invalid node intention or activation")
                connection.execute("INSERT INTO raw_nodes (id, kind, intention, activated) VALUES (?, ?, ?, ?)",
                                   (node_id, kind, intention, active))
                if "value" in operation:
                    _set_constant(connection, node_id, operation["value"])
                if alias is not None:
                    aliases[alias] = node_id
                created.append(node_id)

            def ensure_referenced(node_id):
                # A built-in ID has one meaning, so referring to it creates it.
                if node_id in _BUILTIN_IDS and not connection.execute(
                        "SELECT 1 FROM raw_nodes WHERE id = ?", (node_id,)).fetchone():
                    _ensure_builtins(connection, [node_id], created, ensured_edges)
                return node_id

            def reference(value, allow_root=False):
                if isinstance(value, str):
                    if value not in aliases:
                        raise ValueError(f"Unknown node alias {value!r}")
                    return aliases[value]
                return ensure_referenced(_integer(value, "Node reference", 0 if allow_root else 1))

            def typed_reference(value, kind, description):
                node_id = reference(value)
                row = connection.execute("SELECT kind FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
                if row is None or row[0] != kind:
                    raise ValueError(f"Node {node_id} is not {description}")
                return node_id

            def value_type_reference(value):
                node_id = reference(value)
                row = connection.execute("SELECT kind FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
                if row is None or row[0] not in (K.BUILTIN_TYPE, K.AGGREGATE_TYPE, K.VARIANT_TYPE):
                    raise ValueError(f"Node {node_id} is not a built-in type or aggregate type"
                                     + (" (create built-in nodes with ensure_builtins)"
                                        if node_id <= RESERVED_NODE_ID_MAX and row is None else ""))
                return node_id

            edges, shifts = ensured_edges, []

            def add_edge(source, target, kind, position):
                ensure_referenced(target)
                if connection.execute(
                    "SELECT 1 FROM edges WHERE source_id = ? AND position = ?", (source, position)
                ).fetchone():
                    raise ValueError(f"Node {source} already has an edge at position {position}")
                cursor = connection.execute(
                    "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
                    (source, target, kind, position))
                edges.append(cursor.lastrowid)

            for operation in position.track(operations):
                name = operation["op"]
                if name in ("node", "ensure_builtins", "standard_function", "library_function"):
                    continue
                if name == "exception_type":
                    if "parent" in operation:
                        add_edge(aliases[operation["as"]],
                                 typed_reference(operation["parent"], K.EXCEPTION_TYPE, "an exception type"),
                                 REFERENCE, 0)
                elif name == "throw":
                    node = aliases[operation["as"]]
                    exception = typed_reference(operation["exception"], K.EXCEPTION_TYPE, "an exception type")
                    result = typed_reference(operation["result_type"], K.BUILTIN_TYPE, "a built-in type")
                    add_edge(node, exception, REFERENCE, 0)
                    add_edge(node, result, REFERENCE, 1)
                elif name == "require":
                    node = aliases[operation["as"]]
                    add_edge(node, reference(operation["condition"]), CONTAINMENT, 0)
                    add_edge(node, typed_reference(operation["exception"], K.EXCEPTION_TYPE,
                                                   "an exception type"), REFERENCE, 1)
                    if "block" in operation:
                        position = operation["position"]
                        if type(position) is not int or not -(2**63) <= position < 2**63:
                            raise ValueError("Edge position must be a signed 64-bit integer")
                        add_edge(typed_reference(operation["block"], K.BLOCK, "a block"), node,
                                 CONTAINMENT, position)
                elif name == "try":
                    node = aliases[operation["as"]]
                    catch_list, catch_nodes = tries[node]
                    add_edge(node, reference(operation["body"]), CONTAINMENT, 0)
                    add_edge(node, catch_list, CONTAINMENT, 1)
                    add_edge(node, reference(operation["finally"]), CONTAINMENT, 2)
                    for index, (catch, clause) in enumerate(zip(catch_nodes, operation["catches"])):
                        add_edge(catch_list, catch, CONTAINMENT, index)
                        add_edge(catch, typed_reference(clause["type"], K.EXCEPTION_TYPE,
                                                        "an exception type"), REFERENCE, 0)
                        add_edge(catch, reference(clause["value"]), CONTAINMENT, 1)
                elif name == "try_statement":
                    call = aliases[operation["as"]]
                    argument_list, argument_nodes, catch_list, catch_nodes = statement_tries[call]
                    position = operation["position"]
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    block = typed_reference(operation["block"], K.BLOCK, "a block")
                    body = typed_reference(operation["body"], K.BLOCK, "a block")
                    final = typed_reference(operation["finally"], K.BLOCK, "a block")
                    target = typed_reference(BUILTINS["try_statement"], K.BUILTIN_FUNCTION,
                                             "the try-statement built-in")
                    add_edge(call, target, REFERENCE, 0)
                    add_edge(call, argument_list, CONTAINMENT, 1)
                    for index, (node, definition, value) in enumerate(zip(
                            argument_nodes, ("try_body_argument", "try_catches_argument", "try_finally_argument"),
                            (body, catch_list, final))):
                        add_edge(argument_list, node, CONTAINMENT, index)
                        add_edge(node, typed_reference(BUILTINS[definition], K.ARGUMENT_DEFINITION,
                                                       "a control-flow argument definition"), REFERENCE, 0)
                        add_edge(node, value, CONTAINMENT, 1)
                    for index, (catch, clause) in enumerate(zip(catch_nodes, operation["catches"])):
                        add_edge(catch_list, catch, CONTAINMENT, index)
                        add_edge(catch, typed_reference(clause["type"], K.EXCEPTION_TYPE,
                                                        "an exception type"), REFERENCE, 0)
                        add_edge(catch, typed_reference(clause["block"], K.BLOCK, "a block"), CONTAINMENT, 1)
                    add_edge(block, call, CONTAINMENT, position)
                elif name == "function":
                    function = aliases[operation["as"]]
                    (prototype, returns, argument_list, body, ghost, ghost_prototype,
                     ghost_returns, ghost_arguments, return_definition, ghost_argument,
                     definitions) = functions[function]
                    result_type = value_type_reference(operation["result_type"])
                    add_edge(function, prototype, CONTAINMENT, 0)
                    add_edge(function, body, CONTAINMENT, 1)
                    add_edge(function, ghost, CONTAINMENT, 2)
                    add_edge(prototype, returns, CONTAINMENT, 0)
                    add_edge(prototype, argument_list, CONTAINMENT, 1)
                    add_edge(returns, return_definition, CONTAINMENT, 0)
                    add_edge(return_definition, result_type, REFERENCE, 0)
                    for index, (node, argument) in enumerate(zip(definitions, operation["arguments"])):
                        type_node = value_type_reference(argument["type"])
                        add_edge(argument_list, node, CONTAINMENT, index)
                        add_edge(node, type_node, REFERENCE, 0)
                    add_edge(ghost, ghost_prototype, CONTAINMENT, 0)
                    add_edge(ghost_prototype, ghost_returns, CONTAINMENT, 0)
                    add_edge(ghost_prototype, ghost_arguments, CONTAINMENT, 1)
                    add_edge(ghost_arguments, ghost_argument, CONTAINMENT, 0)
                    add_edge(ghost_argument, result_type, REFERENCE, 0)
                elif name in ("if", "while", "for", "cleanup"):
                    call = aliases[operation["as"]]
                    argument_list, argument_nodes, ghosts = controls[call]
                    position = operation["position"]
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    block = typed_reference(operation["block"], K.BLOCK, "a block")
                    if name == "if":
                        function = "if_then_else"
                        definitions = ("if_condition_argument", "if_then_argument", "if_else_argument")
                        values = (reference(operation["condition"]),
                                  typed_reference(operation["then"], K.BLOCK, "a block"),
                                  typed_reference(operation["else"], K.BLOCK, "a block"))
                    elif name == "while":
                        function = "while_loop"
                        definitions = ("while_condition_argument", "while_body_argument",
                                       "while_break_argument", "while_continue_argument")
                        values = (reference(operation["condition"]),
                                  typed_reference(operation["body"], K.BLOCK, "a block"),
                                  *(ghost[0] for ghost in ghosts))
                    elif name == "for":
                        function = "for_loop"
                        definitions = ("for_before_argument", "for_after_argument", "for_condition_argument",
                                       "for_body_argument", "for_break_argument", "for_continue_argument")
                        values = (typed_reference(operation["before"], K.BLOCK, "a block"),
                                  typed_reference(operation["after"], K.BLOCK, "a block"),
                                  reference(operation["condition"]),
                                  typed_reference(operation["body"], K.BLOCK, "a block"),
                                  *(ghost[0] for ghost in ghosts))
                    else:
                        function = "scoped_cleanup"
                        definitions = ("scoped_body_argument", "scoped_finally_argument")
                        values = (typed_reference(operation["body"], K.BLOCK, "a block"),
                                  typed_reference(operation["finally"], K.BLOCK, "a block"))
                    for ghost, prototype, returns, arguments in ghosts:
                        add_edge(ghost, prototype, CONTAINMENT, 0)
                        add_edge(prototype, returns, CONTAINMENT, 0)
                        add_edge(prototype, arguments, CONTAINMENT, 1)
                    add_edge(call, typed_reference(BUILTINS[function], K.BUILTIN_FUNCTION,
                                                   "the control-flow built-in"), REFERENCE, 0)
                    add_edge(call, argument_list, CONTAINMENT, 1)
                    for index, (node, definition, value) in enumerate(zip(argument_nodes, definitions, values)):
                        add_edge(argument_list, node, CONTAINMENT, index)
                        add_edge(node, typed_reference(BUILTINS[definition], K.ARGUMENT_DEFINITION,
                                                       "a control-flow argument definition"), REFERENCE, 0)
                        add_edge(node, value, CONTAINMENT, 1)
                    add_edge(block, call, CONTAINMENT, position)
                elif name == "local_ref":
                    variable = typed_reference(operation["variable"], K.VARIABLE, "a variable")
                    add_edge(aliases[operation["as"]], variable, REFERENCE, 0)
                elif name == "argument_ref":
                    definition = typed_reference(operation["definition"], K.ARGUMENT_DEFINITION,
                                                 "an argument definition")
                    add_edge(aliases[operation["as"]], definition, REFERENCE, 0)
                elif name == "assign":
                    position = operation["position"]
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    node_id = aliases[operation["as"]]
                    variable = typed_reference(operation["variable"], K.VARIABLE, "a variable")
                    add_edge(node_id, variable, REFERENCE, 0)
                    add_edge(node_id, reference(operation["value"]), CONTAINMENT, 1)
                    add_edge(reference(operation["block"]), node_id, CONTAINMENT, position)
                elif name == "local":
                    variable = aliases[operation["as"]]
                    declaration, value_node = locals_[variable]
                    position = operation["position"]
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    add_edge(variable, reference(operation["type"]), REFERENCE, 0)
                    add_edge(declaration, variable, CONTAINMENT, 0)
                    add_edge(declaration, reference(operation["initial"]), CONTAINMENT, 1)
                    if value_node is not None:
                        add_edge(value_node, variable, REFERENCE, 0)
                    add_edge(reference(operation["block"]), declaration, CONTAINMENT, position)
                elif name in ("call", "return", "call_inferred", "checked_call"):
                    call = aliases[operation["as"]]
                    argument_list, argument_nodes = calls[call]
                    function = (typed_reference(operation["function"], K.GHOST_FUNCTION, "a ghost function")
                                if name == "return" else reference(operation["function"]))
                    add_edge(call, function, REFERENCE, 0)
                    add_edge(call, argument_list, CONTAINMENT, 1)
                    for index, (node, argument) in enumerate(zip(argument_nodes, operation["arguments"])):
                        add_edge(argument_list, node, CONTAINMENT, index)
                        if name not in ("call_inferred", "checked_call"):
                            definition = (typed_reference(argument["definition"], K.ARGUMENT_DEFINITION,
                                                          "an argument definition")
                                          if name == "return" else reference(argument["definition"]))
                            add_edge(node, definition, REFERENCE, 0)
                        add_edge(node, reference(argument["value"]), CONTAINMENT, 1)
                    if name in ("call_inferred", "checked_call"):
                        inferred_calls.append((call, function, argument_nodes))
                    if "block" in operation:
                        position = operation["position"]
                        if type(position) is not int or not -(2**63) <= position < 2**63:
                            raise ValueError("Edge position must be a signed 64-bit integer")
                        add_edge(reference(operation["block"]), call, CONTAINMENT, position)
                elif name == "edge":
                    _fields(operation, ("op", "source", "target", "kind", "position"))
                    source = reference(operation["source"], allow_root=True)
                    target = reference(operation["target"])
                    kind, position = operation["kind"], operation["position"]
                    if type(kind) is not int or kind not in (CONTAINMENT, REFERENCE):
                        raise ValueError("Edge kind must be containment or reference")
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    add_edge(source, target, kind, position)
                elif name == "remove_edge":
                    _fields(operation, ("op", "id"))
                    edge_id = _integer(operation["id"], "Edge ID", -(2**63))
                    if not connection.execute("DELETE FROM edges WHERE id = ?", (edge_id,)).rowcount:
                        raise ValueError(f"Edge {edge_id} does not exist")
                elif name == "update_edge":
                    _fields(operation, ("op", "id"), ("source", "target", "kind", "position"))
                    if not set(operation).intersection(("source", "target", "kind", "position")):
                        raise ValueError("Edge update requires at least one field")
                    edge_id = _integer(operation["id"], "Edge ID", -(2**63))
                    row = connection.execute(
                        "SELECT source_id, target_id, kind, position FROM edges WHERE id = ?", (edge_id,)
                    ).fetchone()
                    if row is None:
                        raise ValueError(f"Edge {edge_id} does not exist")
                    source = reference(operation["source"], allow_root=True) if "source" in operation else row[0]
                    target = reference(operation["target"]) if "target" in operation else row[1]
                    kind = operation.get("kind", row[2])
                    position = operation.get("position", row[3])
                    if type(kind) is not int or kind not in (CONTAINMENT, REFERENCE) or (source == 0 and kind != CONTAINMENT):
                        raise ValueError("Invalid edge kind for source")
                    if type(position) is not int or not -(2**63) <= position < 2**63:
                        raise ValueError("Edge position must be a signed 64-bit integer")
                    if connection.execute(
                        "SELECT 1 FROM edges WHERE source_id = ? AND position = ? AND id != ?",
                        (source, position, edge_id),
                    ).fetchone():
                        raise ValueError(f"Node {source} already has an edge at position {position}")
                    connection.execute(
                        "UPDATE edges SET source_id = ?, target_id = ?, kind = ?, position = ? WHERE id = ?",
                        (source, target, kind, position, edge_id))
                elif name == "move_edge":
                    _fields(operation, ("op", "id", "position"))
                    edge_id = _integer(operation["id"], "Edge ID", -(2**63))
                    position = _integer(operation["position"], "Edge position", -(2**63))
                    row = connection.execute(
                        "SELECT source_id, position FROM edges WHERE id = ?", (edge_id,)
                    ).fetchone()
                    if row is None:
                        raise ValueError(f"Edge {edge_id} does not exist")
                    source, previous = row
                    if connection.execute(
                        "SELECT 1 FROM edges WHERE source_id = ? "
                        "GROUP BY position HAVING COUNT(*) > 1 LIMIT 1", (source,)
                    ).fetchone():
                        raise ValueError(f"Node {source} has tied edge positions")
                    if position < previous:
                        connection.execute(
                            "UPDATE edges SET position = position + 1 "
                            "WHERE source_id = ? AND position >= ? AND position < ?",
                            (source, position, previous))
                    elif position > previous:
                        connection.execute(
                            "UPDATE edges SET position = position - 1 "
                            "WHERE source_id = ? AND position > ? AND position <= ?",
                            (source, previous, position))
                    if position != previous:
                        connection.execute("UPDATE edges SET position = ? WHERE id = ?", (position, edge_id))
                elif name == "remove_node":
                    _fields(operation, ("op", "node"))
                    node = reference(operation["node"])
                    if node <= RESERVED_NODE_ID_MAX:
                        raise ValueError(f"Node {node} uses a reserved ID")
                    if not connection.execute("DELETE FROM raw_nodes WHERE id = ?", (node,)).rowcount:
                        raise ValueError(f"Node {node} does not exist")
                    for table in ("integer_constants", "text_constants", "bytes_constants"):
                        connection.execute(f"DELETE FROM {table} WHERE node_id = ?", (node,))
                elif name in ("remove_export", "remove_import"):
                    _fields(operation, ("op", "node"))
                    node = reference(operation["node"])
                    table, column = (("public_functions", "node_id") if name == "remove_export" else
                                     ("library_imports", "local_node_id"))
                    if not connection.execute(f"DELETE FROM {table} WHERE {column} = ?", (node,)).rowcount:
                        raise ValueError(f"{name.replace('_', ' ').capitalize()} binding for node {node} does not exist")
                elif name == "shift_edges":
                    _fields(operation, ("op", "source", "start", "delta"))
                    source = reference(operation["source"], allow_root=True)
                    start = _integer(operation["start"], "Start position", -(2**63))
                    delta = _integer(operation["delta"], "Shift amount", -(2**63))
                    if delta == 0:
                        raise ValueError("Shift amount must be nonzero")
                    if source and not connection.execute("SELECT 1 FROM raw_nodes WHERE id = ?",
                                                         (source,)).fetchone():
                        raise ValueError(f"Node {source} does not exist")
                    if connection.execute(
                        "SELECT 1 FROM edges WHERE source_id = ? "
                        "GROUP BY position HAVING COUNT(*) > 1 LIMIT 1", (source,)
                    ).fetchone():
                        raise ValueError(f"Node {source} has tied edge positions")
                    count, minimum, maximum = connection.execute(
                        "SELECT COUNT(*), MIN(position), MAX(position) FROM edges "
                        "WHERE source_id = ? AND position >= ?", (source, start)).fetchone()
                    if minimum is not None and (
                        minimum + delta < -(2**63) or maximum + delta >= 2**63
                    ):
                        raise ValueError("Shifted edge position would overflow int64")
                    if delta < 0 and connection.execute(
                        "SELECT 1 FROM edges AS moved JOIN edges AS fixed "
                        "ON fixed.source_id = moved.source_id AND fixed.position = moved.position + ? "
                        "WHERE moved.source_id = ? AND moved.position >= ? AND fixed.position < ? LIMIT 1",
                        (delta, source, start, start),
                    ).fetchone():
                        raise ValueError(f"Shifted edge position collides on node {source}")
                    connection.execute(
                        "UPDATE edges SET position = position + ? WHERE source_id = ? AND position >= ?",
                        (delta, source, start))
                    shifts.append({"source": source, "count": count})
                elif name == "intention":
                    _fields(operation, ("op", "node", "value"))
                    if not isinstance(operation["value"], str):
                        raise ValueError("Intention must be text")
                    node = reference(operation["node"])
                    if not connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                                              (operation["value"], node)).rowcount:
                        raise ValueError(f"Node {node} does not exist")
                elif name == "signature_intentions":
                    _fields(operation, ("op", "function"), ("parameters", "result"))
                    function = reference(operation["function"])

                    def contained(source, kind):
                        return [row[0] for row in connection.execute(
                            "SELECT e.target_id FROM edges e JOIN raw_nodes n ON n.id = e.target_id "
                            "WHERE e.source_id = ? AND e.kind = ? AND n.kind = ? ORDER BY e.position",
                            (source, CONTAINMENT, kind))]

                    prototypes = contained(function, K.FUNCTION_PROTOTYPE)
                    if len(prototypes) != 1:
                        raise ValueError(f"Node {function} does not have exactly one prototype")
                    updates = []
                    for field, listing, definition in (
                        ("parameters", K.ARGUMENT_DEFINITIONS_LIST, K.ARGUMENT_DEFINITION),
                        ("result", K.RETURN_DEFINITIONS_LIST, K.RETURN_DEFINITION),
                    ):
                        if field not in operation:
                            continue
                        texts = operation[field] if field == "parameters" else [operation[field]]
                        definitions = [node for owner in contained(prototypes[0], listing)
                                       for node in contained(owner, definition)]
                        if not isinstance(texts, list) or len(texts) != len(definitions):
                            raise ValueError(f"Function {function} has {len(definitions)} {field} to describe")
                        # A null text keeps the current intention.
                        if any(text is not None and not isinstance(text, str) for text in texts):
                            raise ValueError("Intention must be text")
                        updates.extend((text, node) for text, node in zip(texts, definitions) if text is not None)
                    connection.executemany("UPDATE raw_nodes SET intention = ? WHERE id = ?", updates)
                elif name == "activation":
                    _fields(operation, ("op", "node", "value"))
                    active = operation["value"]
                    if type(active) is not int or active not in (0, 1):
                        raise ValueError("Activation must be 0 or 1")
                    node = reference(operation["node"])
                    if not connection.execute("UPDATE raw_nodes SET activated = ? WHERE id = ?",
                                              (active, node)).rowcount:
                        raise ValueError(f"Node {node} does not exist")
                elif name == "constant":
                    _fields(operation, ("op", "node", "value"))
                    _set_constant(connection, reference(operation["node"]), operation["value"])
                elif name == "library_id":
                    _fields(operation, ("op", "value"))
                    library_id = _integer(operation["value"], "Library ID", 1)
                    if not connection.execute(
                        "UPDATE metadata SET library_id = ? WHERE singleton = 1", (library_id,)
                    ).rowcount:
                        raise ValueError("Missing metadata row")
                elif name == "export":
                    _fields(operation, ("op", "node", "external_id"))
                    node = typed_reference(operation["node"], K.FUNCTION_DEFINITION, "a function definition")
                    external_id = _integer(operation["external_id"], "External function ID", 1)
                    metadata = connection.execute(
                        "SELECT library_id FROM metadata WHERE singleton = 1"
                    ).fetchone()
                    if metadata is None or metadata[0] is None:
                        raise ValueError("Set the library ID before declaring exports")
                    if connection.execute(
                        "SELECT activated FROM raw_nodes WHERE id = ?", (node,)
                    ).fetchone()[0] != 1:
                        raise ValueError(f"Node {node} must be an active function definition")
                    if connection.execute(
                        "SELECT 1 FROM public_functions WHERE external_id = ? AND node_id != ?",
                        (external_id, node),
                    ).fetchone():
                        raise ValueError(f"External function ID {external_id} is already exported")
                    connection.execute(
                        "INSERT INTO public_functions (node_id, external_id) VALUES (?, ?) "
                        "ON CONFLICT(node_id) DO UPDATE SET external_id = excluded.external_id",
                        (node, external_id))
                elif name == "import":
                    _fields(operation, ("op", "node", "library_id", "external_id"), ("standard",))
                    node = typed_reference(operation["node"], K.EXTERNAL_FUNCTION, "an external-function node")
                    if node <= RESERVED_NODE_ID_MAX:
                        raise ValueError("Local node ID is in the reserved range")
                    library_id = _integer(operation["library_id"], "Library ID", 1)
                    external_id = _integer(operation["external_id"], "External function ID", 1)
                    standard = operation.get("standard", False)
                    if type(standard) is not bool:
                        raise ValueError("Standard binding flag must be Boolean")
                    metadata = connection.execute(
                        "SELECT language_version FROM metadata WHERE singleton = 1"
                    ).fetchone()
                    if metadata is None or metadata[0] not in range(1, REGISTRY["language_version"] + 1):
                        raise ValueError("Unknown language version; review the database before binding")
                    bundle_version = None
                    if standard:
                        from .stdlib import catalog

                        data = catalog()
                        if not any(
                            function["external_id"] == external_id
                            for item in data["libraries"] if item["library_id"] == library_id
                            for function in item["functions"]
                        ):
                            raise ValueError(f"Unknown standard library function {library_id}:{external_id}")
                        bundle_version = data["bundle_version"]
                    if connection.execute(
                        "SELECT 1 FROM library_imports WHERE local_node_id = ?", (node,)
                    ).fetchone():
                        raise ValueError(f"Node {node} already has a library binding")
                    connection.execute(
                        "INSERT INTO library_imports "
                        "(local_node_id, library_id, external_id, source, bundle_version) VALUES (?, ?, ?, ?, ?)",
                        (node, library_id, external_id, int(standard), bundle_version))
                    connection.execute(
                        "UPDATE metadata SET language_version = ? WHERE singleton = 1",
                        (REGISTRY["language_version"],))
                elif name == "entry":
                    _fields(operation, ("op", "node"))
                    node = None if operation["node"] is None else reference(operation["node"])
                    connection.execute("UPDATE metadata SET entry_function_id = ? WHERE singleton = 1", (node,))
                else:
                    raise ValueError(f"Unknown graph operation {name!r}")
            for operation in document["operations"]:
                if isinstance(operation, dict) and operation.get("op") in ("buffer_scope", "file_scope"):
                    if operation["op"] == "file_scope":
                        expected, fields = (6, 1, 2), ("open", "close")
                        label = "File scope"
                    else:
                        expected = ((5, 1, 7) if operation["family"] == "numeric" else (6, 10, 17))
                        fields, label = ("allocate", "free"), "Buffer scope"
                    for field, external in zip(fields, expected[1:]):
                        node = typed_reference(operation[field], K.EXTERNAL_FUNCTION, "an external-function node")
                        binding = connection.execute(
                            "SELECT library_id, external_id, source FROM library_imports WHERE local_node_id = ?",
                            (node,)).fetchone()
                        if binding != (expected[0], external, 1):
                            raise ValueError(f"{label} {field} requires standard function {expected[0]}:{external}")
            for call, function, arguments in inferred_calls:
                definitions = _call_parameter_definitions(connection, function)
                if len(definitions) != len(arguments):
                    raise ValueError(f"Call {call} has an incorrect argument count: "
                                     f"expected {len(definitions)}, got {len(arguments)}")
                for argument, definition in zip(arguments, definitions):
                    add_edge(argument, definition, REFERENCE, 0)
            issues = _validate_connection(connection, profile)
            if issues:
                raise ValueError("; ".join(issues))
            raised = _raise_language_version(connection, operations)
            if semantic:
                from .compiler import _Compiler
                compiler = _Compiler(connection, profile)
                compiler.allow_unimplemented = document.get("allow_unimplemented", False)
                compiler.compile() if profile == "executable" else compiler.compile_library()
            result = {"format": "gubid-graph-batch-result", "version": 1,
                      "aliases": {alias: node for alias, node in aliases.items()
                                  if not alias.startswith("__gubid_inline_")},
                      "nodes": created, "edges": edges, "shifts": shifts}
            if raised:
                result["language_version"] = raised
            if document.get("allow_unimplemented", False):
                result["unimplemented"] = sorted(compiler.unimplemented)
            if preview:
                connection.rollback()
                result["preview"] = True
            else:
                connection.commit()
            return result
        except Exception as error:
            connection.rollback()
            if str(error) == "Node aliases must be unique nonempty strings" and aliases.hit is not None:
                raise ValueError(f"Duplicate node alias '{aliases.hit}'; aliases are unique in the whole batch"
                                 ) from error
            raise


def _set_constant(connection, node_id, value):
    node = connection.execute("SELECT kind FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
    if node is None:
        raise ValueError(f"Node {node_id} does not exist")
    if node[0] == K.INTEGER_CONSTANT:
        if type(value) is not int or not -(2**63) <= value < 2**63:
            raise ValueError("Integer constant must be a signed 64-bit integer")
        table = "integer_constants"
    elif node[0] == K.FLOAT64_CONSTANT:
        value = float64_bits(value)
        table = "integer_constants"
    elif node[0] in (K.TEXT_CONSTANT, K.RECORD_FIELD):
        if not isinstance(value, str):
            raise ValueError("Text constant must be a string")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("Text constant must be valid Unicode") from error
        table = "text_constants"
    elif node[0] == K.BYTES_CONSTANT:
        if not isinstance(value, str) or re.fullmatch(r"(?:[0-9a-fA-F]{2})*", value) is None:
            raise ValueError("Bytes constant must be an even-length hexadecimal string")
        value = bytes.fromhex(value)
        table = "bytes_constants"
    else:
        raise ValueError(f"Node {node_id} is not a supported constant")
    connection.execute(f"INSERT INTO {table} (node_id, value) VALUES (?, ?) "
                       "ON CONFLICT(node_id) DO UPDATE SET value = excluded.value", (node_id, value))


def _recursive_groups(functions):
    adjacency = {
        function["node_id"]: {call["target_id"] for call in function["calls"]
                              if call["target_kind"] == K.FUNCTION_DEFINITION}
        for function in functions
    }
    reverse = {node: set() for node in adjacency}
    for source, targets in adjacency.items():
        for target in targets:
            reverse[target].add(source)
    seen, order = set(), []
    for start in sorted(adjacency):
        if start in seen:
            continue
        seen.add(start)
        pending = [(start, iter(sorted(adjacency[start])))]
        while pending:
            node, children = pending[-1]
            child = next(children, None)
            if child is None:
                order.append(node)
                pending.pop()
            elif child not in seen:
                seen.add(child)
                pending.append((child, iter(sorted(adjacency[child]))))
    seen, groups = set(), []
    for start in reversed(order):
        if start in seen:
            continue
        component, pending = [], [start]
        seen.add(start)
        while pending:
            node = pending.pop()
            component.append(node)
            for parent in reverse[node]:
                if parent not in seen:
                    seen.add(parent)
                    pending.append(parent)
        if len(component) > 1 or start in adjacency[start]:
            groups.append(sorted(component))
    return sorted(groups)


def inspect_node(path, node_id, *, max_edges=None):
    """Inspect one node and its immediate references from a single SQLite snapshot."""
    return inspect_nodes(path, [node_id], max_edges=max_edges)[0]


def inspect_nodes(path, node_ids, *, max_nodes=None, max_edges=None):
    """Inspect nodes in request order from one SQLite snapshot.

    Duplicates count toward max_nodes and a self-edge counts twice toward each
    node's max_edges. Missing nodes fail the batch.
    """
    from copy import deepcopy

    if max_nodes is not None:
        _integer(max_nodes, "Maximum nodes")
    if max_edges is not None:
        _integer(max_edges, "Maximum edges")
    requested = []
    for node_id in node_ids:
        if max_nodes is not None and len(requested) >= max_nodes:
            raise ValueError("Node request count exceeds limit")
        requested.append(_integer(node_id, "Node ID", 1))
    if not requested:
        return []
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        entry = connection.execute(
            "SELECT entry_function_id FROM metadata WHERE singleton = 1"
        ).fetchone()
        if entry is None:
            raise ValueError("Missing metadata row")

        def inspect_one(node_id):
            node = connection.execute(
                "SELECT kind, intention, activated FROM raw_nodes WHERE id = ?", (node_id,)
            ).fetchone()
            if node is None:
                raise ValueError(f"Node {node_id} does not exist")
            constants = {}
            for table, name in (("integer_constants", "integer"), ("text_constants", "text"),
                                ("bytes_constants", "bytes")):
                value = connection.execute(f"SELECT value FROM {table} WHERE node_id = ?", (node_id,)).fetchone()
                if value is not None:
                    constants[name] = value[0].hex() if name == "bytes" else value[0]
            row = connection.execute("SELECT kind FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
            if "integer" in constants and row[0] == K.FLOAT64_CONSTANT:
                constants = {"float64": float64_value(constants["integer"])}
            export = connection.execute(
                "SELECT external_id FROM public_functions WHERE node_id = ?", (node_id,)
            ).fetchone()
            binding = connection.execute(
                "SELECT library_id, external_id, source, bundle_version FROM library_imports WHERE local_node_id = ?",
                (node_id,),
            ).fetchone()

            def edge_rows(column, ordering, remaining):
                query = f"SELECT id, source_id, target_id, kind, position FROM edges WHERE {column} = ? ORDER BY {ordering}"
                parameters = [node_id]
                if remaining is not None:
                    query += " LIMIT ?"
                    parameters.append(min(remaining + 1, 2**63 - 1))
                rows = connection.execute(query, parameters).fetchall()
                if remaining is not None and len(rows) > remaining:
                    raise ValueError("Node edge count exceeds limit")
                return [dict(zip(("id", "source_id", "target_id", "kind", "position"), row)) for row in rows]

            outgoing = edge_rows("source_id", "position, id", max_edges)
            incoming = edge_rows("target_id", "source_id, position, id",
                                 None if max_edges is None else max_edges - len(outgoing))
            return {
                "format": "gubid-node-inspection", "version": 1,
                "node": {"id": node_id, "kind": node[0], "intention": node[1], "activated": node[2]},
                "entry": entry[0] == node_id, "constants": constants,
                "export": None if export is None else {"external_id": export[0]},
                "import": None if binding is None else {
                    "library_id": binding[0], "external_id": binding[1],
                    "source": "standard" if binding[2] else "external", "bundle_version": binding[3]},
                "outgoing": outgoing, "incoming": incoming,
            }

        results = {node_id: inspect_one(node_id) for node_id in dict.fromkeys(requested)}
        return [deepcopy(results[node_id]) for node_id in requested]


def search_nodes(path, *, lower=None, upper=None, kind=None, activated=None, intention=None,
                 max_results, max_scanned_nodes=None):
    """Search node summaries in one SQLite snapshot, returning a continuation ID."""
    from .node_search import search_nodes_connection, validate_node_scan_limit, validate_node_search

    validate_node_search(lower=lower, upper=upper, kind=kind, activated=activated,
                         intention=intention, max_results=max_results)
    validate_node_scan_limit(max_scanned_nodes)
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        return search_nodes_connection(connection, lower=lower, upper=upper, kind=kind,
                                       activated=activated, intention=intention, max_results=max_results,
                                       max_scanned_nodes=max_scanned_nodes)


def inspect_function(path, node_id, *, max_nodes=None, max_edges=None):
    """Describe reachable functions, calls and ordered argument bindings from one snapshot.

    Binding IDs are arrays so incomplete or ambiguous draft graphs remain inspectable.
    """
    return _inspect_function_snapshot(node_id, max_nodes, max_edges,
                                      lambda: sqlite3.connect(_uri(path, "ro"), uri=True), True)


def _inspect_function_connection(connection, node_id, *, max_nodes=None, max_edges=None):
    """Inspect a function using an existing stable caller-owned connection."""
    return _inspect_function_snapshot(node_id, max_nodes, max_edges, lambda: connection, False)


def _validate_function_inspection(node_id, max_nodes, max_edges):
    _integer(node_id, "Function node ID", 1)
    for label, value in (("Maximum nodes", max_nodes), ("Maximum edges", max_edges)):
        if value is not None:
            _integer(value, label)


def _inspect_function_snapshot(node_id, max_nodes, max_edges, connect, owned):
    _validate_function_inspection(node_id, max_nodes, max_edges)
    connection = connect()
    with closing(connection) if owned else nullcontext(connection):
        if owned:
            connection.execute("BEGIN")
        _check_version(connection)
        nodes, outgoing = {}, {}
        seen_edges = set() if max_edges is not None else None

        def node(identifier):
            if identifier not in nodes:
                if max_nodes is not None and len(nodes) >= max_nodes:
                    raise ValueError("Function inspection node count exceeds limit")
                row = connection.execute(
                    "SELECT kind, intention, activated FROM raw_nodes WHERE id = ?", (identifier,)
                ).fetchone()
                if row is None:
                    raise ValueError(f"Function inspection references missing node {identifier}")
                nodes[identifier] = {"kind": row[0], "intention": row[1], "activated": row[2]}
            return nodes[identifier]

        def record_edge(identifier):
            if seen_edges is not None and identifier not in seen_edges:
                if len(seen_edges) >= max_edges:
                    raise ValueError("Function inspection edge count exceeds limit")
                seen_edges.add(identifier)

        def children(identifier):
            if identifier not in outgoing:
                rows = []
                with closing(connection.execute(
                    "SELECT id, target_id, kind FROM edges WHERE source_id = ? ORDER BY position, id",
                    (identifier,))) as cursor:
                    for edge, target, kind in cursor:
                        record_edge(edge)
                        rows.append((target, kind))
                outgoing[identifier] = rows
            return outgoing[identifier]

        def contained_edges(identifier):
            with closing(connection.execute(
                "SELECT id, target_id, position FROM edges "
                "WHERE source_id = ? AND kind = ? ORDER BY position, id",
                (identifier, CONTAINMENT),
            )) as cursor:
                for edge, target, position in cursor:
                    record_edge(edge)
                    yield edge, target, position

        def inspection_edges(identifier):
            with closing(connection.execute(
                "SELECT id, target_id, kind, position FROM edges "
                "WHERE source_id = ? ORDER BY position, id", (identifier,)
            )) as cursor:
                for edge, target, kind, position in cursor:
                    record_edge(edge)
                    yield {"edge_id": edge, "target_id": target, "kind": kind, "position": position}

        def prototype_signature(prototype):
            signature = {"parameters": [], "returns": []}
            for listing, kind in children(prototype):
                if kind != CONTAINMENT:
                    continue
                category = {K.ARGUMENT_DEFINITIONS_LIST: "parameters",
                            K.RETURN_DEFINITIONS_LIST: "returns"}.get(node(listing)["kind"])
                if category:
                    for definition, edge_kind in children(listing):
                        if edge_kind == CONTAINMENT:
                            signature[category].append({
                                "definition_id": definition,
                                "intention": node(definition)["intention"],
                                "type_ids": [target for target, role in children(definition) if role == REFERENCE],
                            })
            return signature

        if node(node_id)["kind"] != K.FUNCTION_DEFINITION:
            raise ValueError(f"Node {node_id} is not a function definition")
        functions, imports, pending_functions, seen_functions = [], {}, [node_id], set()
        while pending_functions:
            function = pending_functions.pop()
            if function in seen_functions:
                continue
            seen_functions.add(function)
            blocks = [target for target, kind in children(function)
                      if kind == CONTAINMENT and node(target)["kind"] == K.BLOCK]
            if len(blocks) != 1:
                raise ValueError(f"Function {function} must contain exactly one execution block")
            prototypes = [target for target, kind in children(function)
                          if kind == CONTAINMENT and node(target)["kind"] == K.FUNCTION_PROTOTYPE]
            if len(prototypes) != 1:
                raise ValueError(f"Function {function} must contain exactly one prototype")
            signature = prototype_signature(prototypes[0])
            function_ghosts = {target for target, kind in children(function)
                               if kind == CONTAINMENT and node(target)["kind"] == K.GHOST_FUNCTION}
            visited, pending, calls, exceptions, values = set(), [blocks[0]], [], [], []
            while pending:
                current = pending.pop()
                if current in visited:
                    continue
                visited.add(current)
                item = node(current)
                is_statement_try = False
                if item["kind"] in (K.FUNCTION_CALL, K.CHECKED_FUNCTION_CALL):
                    targets = [target for target, kind in children(current) if kind == REFERENCE]
                    if len(targets) != 1:
                        raise ValueError(f"Function call {current} must reference exactly one target")
                    target = targets[0]
                    target_kind = node(target)["kind"]
                    is_statement_try = target == BUILTINS["try_statement"] and target_kind == K.BUILTIN_FUNCTION
                    if target_kind == K.FUNCTION_DEFINITION:
                        pending_functions.append(target)
                    binding = None
                    if target_kind == K.EXTERNAL_FUNCTION:
                        row = connection.execute(
                            "SELECT library_id, external_id, source, bundle_version "
                            "FROM library_imports WHERE local_node_id = ?", (target,)
                        ).fetchone()
                        if row:
                            binding = {"local_node_id": target, "library_id": row[0],
                                       "external_id": row[1],
                                       "source": "standard" if row[2] else "external",
                                       "bundle_version": row[3]}
                            imports[target] = binding
                    argument_lists = []
                    for list_edge, list_id, list_position in contained_edges(current):
                        if node(list_id)["kind"] != K.ARGUMENT_LIST:
                            continue
                        arguments = []
                        for edge_id, argument_id, position in contained_edges(list_id):
                            arguments.append({
                                "node_id": argument_id, "kind": node(argument_id)["kind"],
                                "edge_id": edge_id, "position": position,
                                "definition_ids": [target for target, role in children(argument_id)
                                                   if role == REFERENCE],
                                "value_ids": [target for target, role in children(argument_id)
                                              if role == CONTAINMENT],
                            })
                        argument_lists.append({"node_id": list_id, "edge_id": list_edge,
                                               "position": list_position, "arguments": arguments})
                    calls.append({"node_id": current, "target_id": target,
                                  "target_kind": target_kind, "intention": item["intention"],
                                  "activated": item["activated"], "import": binding,
                                  "argument_lists": argument_lists})
                is_exception = (item["kind"] in (K.THROW, K.REQUIRE, K.CATCH, K.CATCH_LIST, K.TRY_CATCH_FINALLY)
                                or is_statement_try)
                is_value = item["kind"] in (K.VARIABLE, K.VARIABLE_DEFINITION, K.VARIABLE_ASSIGNMENT,
                                             K.VARIABLE_VALUE, K.ARGUMENT_VALUE)
                if is_exception or is_value:
                    edges = list(inspection_edges(current))
                    construct = {
                        "node_id": current, "kind": item["kind"], "activated": item["activated"],
                        "intention": item["intention"], "edges": edges,
                        "reference_ids": [edge["target_id"] for edge in edges if edge["kind"] == REFERENCE],
                        "contained_ids": [edge["target_id"] for edge in edges if edge["kind"] == CONTAINMENT],
                    }
                    (exceptions if is_exception else values).append(construct)
                if current != blocks[0] and item["kind"] == K.FUNCTION_DEFINITION:
                    continue
                pending.extend(target for target, kind in children(current) if kind == CONTAINMENT)
            body_ghosts = {item for item in visited if node(item)["kind"] == K.GHOST_FUNCTION}
            ghosts = []
            for ghost in sorted(function_ghosts | body_ghosts):
                ghost_prototypes = [target for target, kind in children(ghost)
                                    if kind == CONTAINMENT and node(target)["kind"] == K.FUNCTION_PROTOTYPE]
                ghosts.append({"node_id": ghost, "intention": node(ghost)["intention"],
                               "activated": node(ghost)["activated"],
                               "scope": "function" if ghost in function_ghosts else "body",
                               "prototypes": [{"node_id": prototype, "intention": node(prototype)["intention"],
                                               "activated": node(prototype)["activated"],
                                               **prototype_signature(prototype)}
                                              for prototype in ghost_prototypes]})
            export = connection.execute("SELECT external_id FROM public_functions WHERE node_id = ?",
                                        (function,)).fetchone()
            functions.append({"node_id": function, "external_id": export[0] if export else None,
                              "intention": node(function)["intention"],
                              "activated": node(function)["activated"], "block_id": blocks[0],
                              "signature": signature, "ghosts": ghosts,
                              "calls": sorted(calls, key=lambda item: item["node_id"]),
                              "exception_constructs": sorted(exceptions, key=lambda item: item["node_id"]),
                              "value_constructs": sorted(values, key=lambda item: item["node_id"]),
                              "intentions": [{"node_id": item, "intention": node(item)["intention"],
                                              "activated": node(item)["activated"]}
                                             for item in sorted(visited) if node(item)["intention"]]})
        return {"format": "gubid-function-inspection", "version": 1, "root_node_id": node_id,
                "functions": sorted(functions, key=lambda item: item["node_id"]),
                "imports": [imports[key] for key in sorted(imports)],
                "recursive_groups": _recursive_groups(functions)}
