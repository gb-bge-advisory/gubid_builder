"""Write a graph batch in the compact text form, to convert existing sources.

The converted text builds the same program: names are kept where they are
identifiers, and intentions become comments. Operations the text form has no
syntax for are kept as `json` lines.
"""

import json
import re

from .helper import _BINARY_OPERATORS, _NESTED_STATEMENTS, _UNARY_OPERATORS, _uses
from .spec import BUILTINS
from .textform import _EXCEPTIONS, _TYPES

_TYPE_NAMES = {node: name for name, node in _TYPES.items()}
_EXCEPTION_NAMES = {node: name for name, node in _EXCEPTIONS.items()}
_BUILTIN_NAMES = {node: name for name, node in BUILTINS.items()}
_RESERVED = {*_BINARY_OPERATORS, *_UNARY_OPERATORS, *_TYPES, "if", "elif", "else", "while", "fn", "let",
             "return", "require", "try", "catch", "finally", "owned", "break", "continue", "new", "get",
             "set", "invoke", "c_call", "json", "in", "out", "use", "std", "type", "export", "entry",
             "import", "library", "program"}
_TYPE_OPERATIONS = ("list_type", "map_type", "function_type", "aggregate_type")


def _comment(code, intention):
    text = " ".join((intention or "").split())
    return f"{code}  # {text}" if text else code


class _Renderer:
    def __init__(self, operations):
        self.definitions, self.blocks, self.names, self.used = {}, {}, {}, set(_RESERVED)
        self.fields, self.kinds = {}, {}
        self.collect(operations)

    def collect(self, value):
        if isinstance(value, list):
            for item in value:
                self.collect(item)
        elif isinstance(value, dict):
            # Imported type names need their kind: list and map share operation names.
            for kind in ("list", "map"):
                if kind in value and "do" in value:
                    self.kinds[value[kind]] = kind
            if value.get("op") in ("list", "map"):
                self.kinds[value["type"]] = value["op"]
            op = value.get("op")
            if op:
                alias = value.get("as")
                if isinstance(alias, str):
                    self.definitions[alias] = value
                if "block" in value and op not in ("edge",):
                    self.blocks.setdefault(value["block"], []).append(value)
                if op == "aggregate_type":
                    for field in value["fields"]:
                        if isinstance(field, dict):
                            self.fields[field["as"]] = f"{value['as']}.{field['name']}"
            for item in value.values():
                self.collect(item)

    def name(self, alias):
        if alias not in self.names:
            base = re.sub(r"\W", "_", alias)
            if not re.match(r"[A-Za-z_]", base):
                base = "n_" + base
            name, count = base, 1
            while name in self.used:
                count += 1
                name = f"{base}_{count}"
            self.used.add(name)
            self.names[alias] = name
        return self.names[alias]

    def type_name(self, value):
        if isinstance(value, int):
            return _TYPE_NAMES[value]
        return self.name(value)

    def block(self, value, owner):
        """Return the statements of a block field: a nested list or the name of a block."""
        if isinstance(value, list):
            return [item for item in value
                    if item.get("op") in {*_NESTED_STATEMENTS, "function"} or not isinstance(item.get("as"), str)
                    or not _uses(owner, item["as"])]
        return sorted(self.blocks.get(value, []), key=lambda item: item["position"])

    # Expressions

    def arguments(self, values, owner):
        return ", ".join(self.expression(value, owner) for value in values)

    def expression(self, value, owner):
        if isinstance(value, str):
            operation = self.definitions.get(value)
            if operation is None:
                raise ValueError(f"Unknown alias {value!r}")
            return self.value(operation, owner)
        if not isinstance(value, dict):
            raise ValueError(f"Reference to node {value!r} cannot be written as text")
        ((key, item),) = value.items() if len(value) == 1 else ((None, None),)
        if key == "int":
            return str(item)
        if key == "float":
            text = repr(float(item))
            return text if re.search(r"[.e]", text) else text + ".0"
        if key == "text":
            return json.dumps(item, ensure_ascii=False)
        if key in ("var", "arg"):
            return self.name(item)
        if key in _BINARY_OPERATORS:
            return f"{key}({self.arguments(item, owner)})"
        if key in _UNARY_OPERATORS:
            return f"{key}({self.expression(item, owner)})"
        if "call" in value:
            return f"{self.name(value['call'])}({self.arguments(value['args'], owner)})"
        for key in ("list", "map"):
            if key in value:
                return f"{self.name(value[key])}.{value['do']}({self.arguments(value['args'], owner)})"
        raise ValueError(f"Unknown expression {value!r}")

    def value(self, operation, owner):
        op = operation["op"]
        if op == "node" and "value" in operation:
            kind = operation["kind"]
            key = "float" if kind == 33 else "text" if isinstance(operation["value"], str) else "int"
            return self.expression({key: operation["value"]}, owner)
        if op in ("call", "call_inferred"):
            values = [argument["value"] for argument in operation["arguments"]]
            function = operation["function"]
            function = _BUILTIN_NAMES[function] if isinstance(function, int) else self.name(function)
            return f"{function}({self.arguments(values, owner)})"
        if op in ("list", "map"):
            return f"{self.name(operation['type'])}.{operation['do']}({self.arguments(operation['args'], owner)})"
        if op == "c_call":
            return f"c_call<{self.type_name(operation['type'])}>({self.arguments(operation['args'], owner)})"
        if op == "call_value":
            return f"invoke({self.arguments([operation['value'], *operation['args']], owner)})"
        if op == "function_value":
            return f"&{self.name(operation['function'])}:{self.type_name(operation['type'])}"
        if op == "aggregate_value":
            return f"new {self.type_name(operation['type'])}({self.arguments(operation['values'], owner)})"
        if op in ("aggregate_get", "aggregate_set"):
            index = operation["index"]
            field = self.fields.get(index, index)
            type_name, field_name = field.split(".", 1)
            items = [self.expression(operation["value"], owner), f"{self.name(type_name)}.{field_name}"]
            if op == "aggregate_set":
                items.append(self.expression(operation["field"], owner))
            return f"{op.removeprefix('aggregate_')}({', '.join(items)})"
        if op == "binary":
            values = [operation["left"], operation["right"]]
            return f"{operation['operator']}({self.arguments(values, owner)})"
        if op == "unary":
            return f"{operation['operator']}({self.expression(operation['value'], owner)})"
        if op == "local_ref":
            return self.name(operation["variable"])
        if op == "argument_ref":
            return self.name(operation["definition"])
        raise ValueError(f"Operation {op!r} has no text form as a value")

    # Statements

    def statements(self, items, indent, owner, loops):
        lines = []
        pad = "    " * indent
        for item in items:
            lines.extend(self.statement(item, indent, pad, owner, loops))
        return lines

    def inner(self, value, indent, owner, loops):
        lines = self.statements(self.block(value, owner), indent, owner, loops)
        return lines

    def statement(self, item, indent, pad, owner, loops):
        op = item["op"]
        if op == "function":
            return self.function(item, indent)
        if op == "local":
            head = f"let {self.name(item['as'])}: {self.type_name(item['type'])} = "
            return [_comment(pad + head + self.expression(item["initial"], owner), item.get("intention"))]
        if op == "assign":
            return [f"{pad}{self.name(item['variable'])} = {self.expression(item['value'], owner)}"]
        if op == "return":
            return [f"{pad}return {self.expression(item['value'], owner)}"]
        if op == "require":
            exception = item["exception"]
            exception = _EXCEPTION_NAMES.get(exception) if isinstance(exception, int) else self.name(exception)
            return [f"{pad}require {self.expression(item['condition'], owner)} else {exception}"]
        if op == "if":
            lines = [f"{pad}if {self.expression(item['condition'], owner)}:"]
            lines += self.inner(item["then"], indent + 1, owner, loops)
            other = self.block(item.get("else", []), owner)
            if len(other) == 1 and other[0]["op"] == "if":
                nested = self.statement(other[0], indent, pad, owner, loops)
                nested[0] = f"{pad}elif {nested[0].removeprefix(pad + 'if ')}"
                lines += nested
            elif other:
                lines.append(f"{pad}else:")
                lines += self.statements(other, indent + 1, owner, loops)
            return lines
        if op == "while":
            ghosts = {item.get("break_as"): "break", item.get("continue_as"): "continue"}
            return [f"{pad}while {self.expression(item['condition'], owner)}:",
                    *self.inner(item["body"], indent + 1, owner, {**loops, **ghosts})]
        if op == "call" and item["function"] in loops:
            return [pad + loops[item["function"]]]
        if op == "owned":
            head = f"{pad}owned {self.name(item['as'])}: {self.type_name(item['type'])}:"
            return [_comment(head, item.get("intention")), *self.inner(item["body"], indent + 1, owner, loops)]
        if op == "try_statement":
            lines = [f"{pad}try:", *self.inner(item["body"], indent + 1, owner, loops)]
            for clause in item["catches"]:
                caught = clause["type"]
                caught = _EXCEPTION_NAMES.get(caught) if isinstance(caught, int) else self.name(caught)
                lines.append(f"{pad}catch {caught}:")
                lines += self.inner(clause["block"], indent + 1, owner, loops)
            if "finally" in item:
                lines.append(f"{pad}finally:")
                lines += self.inner(item["finally"], indent + 1, owner, loops)
            return lines
        if op in ("call", "call_inferred", "list", "map", "c_call", "call_value"):
            return [pad + self.value(item, owner)]
        plain = {key: value for key, value in item.items() if key not in ("block", "position")}
        return [f"{pad}json {json.dumps(plain, ensure_ascii=False)}"]

    def function(self, operation, indent):
        pad, inside = "    " * indent, "    " * (indent + 1)
        lines = [_comment(f"{pad}fn {self.name(operation['as'])}", operation.get("intention"))]
        for argument in operation["arguments"]:
            lines.append(_comment(f"{inside}in {self.name(argument['as'])}: {self.type_name(argument['type'])}",
                                  argument.get("intention")))
        head = f"{inside}out {self.type_name(operation['result_type'])}"
        if operation.get("return_argument_intention"):
            head += f" {json.dumps(operation['return_argument_intention'], ensure_ascii=False)}"
        lines.append(_comment(head, operation.get("result_intention")))
        body = operation.get("body", operation.get("body_as"))
        loops = {}
        lines += self.statements(self.block(body, operation), indent + 1, operation, loops)
        return lines


def render(batch):
    """Return the compact text of a graph batch."""
    operations = batch["operations"]
    renderer = _Renderer(operations)
    lines, manifest = [], None
    library = next((item["value"] for item in operations if item["op"] == "library_id"), None)
    if library is not None:
        lines.append(f"library {library}")
    elif batch.get("profile") == "executable":
        lines.append("program")
    for item in operations:
        op = item["op"]
        if op in ("ensure_builtins", "library_id") or "block" in item:
            continue
        if op == "library_function":
            if item["manifest"] != manifest:
                manifest = item["manifest"]
                lines.append(f"use {json.dumps(manifest)}")
            head = f"    import {renderer.name(item['as'])} = {item['external_id']}"

            def bound(alias):
                if alias is None:
                    return "_"
                kind = renderer.kinds.get(alias)
                return f"{renderer.name(alias)}: {kind}" if kind else renderer.name(alias)

            if "parameter_types_as" in item:
                head += f" ({', '.join(map(bound, item['parameter_types_as']))})"
            if item.get("result_type_as"):
                head += f" -> {bound(item['result_type_as'])}"
            lines.append(_comment(head, item.get("intention")))
            continue
        manifest = None
        if op == "standard_function":
            head = f"std {renderer.name(item['as'])} = {item['library_id']}:{item['external_id']}"
            if "parameters" in item:
                parameters = (json.dumps(value, ensure_ascii=False) for value in item["parameters"])
                head += f" ({', '.join(parameters)})"
            if "result" in item:
                head += f" -> {json.dumps(item['result'], ensure_ascii=False)}"
            lines.append(_comment(head, item.get("intention")))
        elif op in _TYPE_OPERATIONS:
            head = f"type {renderer.name(item['as'])} = "
            if op == "list_type":
                head += f"list[{renderer.type_name(item['element'])}]"
            elif op == "map_type":
                head += f"map[{renderer.type_name(item['key'])}, {renderer.type_name(item['value'])}]"
            elif op == "function_type":
                parameters = ", ".join(renderer.type_name(value) for value in item["parameters"])
                head += f"fn({parameters}) -> {renderer.type_name(item['result'])}"
            else:
                head += "record"
            lines.append(_comment(head, item.get("intention")))
            for field in item.get("fields", []):
                lines.append(_comment(f"    {field['name']}: {renderer.type_name(field['type'])}",
                                      field.get("intention")))
        elif op == "function":
            lines.append("")
            lines += renderer.function(item, 0)
        elif op == "export":
            lines.append(f"export {item['external_id']} {renderer.name(item['node'])}")
        elif op == "entry":
            lines.append(f"entry {renderer.name(item['node'])}")
        elif op in ("function_value", "node", "aggregate_value", "list", "map", "c_call", "binary", "unary",
                    "call", "call_inferred", "aggregate_get", "aggregate_set", "call_value") and \
                isinstance(item.get("as"), str):
            continue  # A value: written where it is used.
        else:
            lines.append(f"json {json.dumps(item, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"
