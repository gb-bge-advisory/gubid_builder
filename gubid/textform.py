"""The compact text form of GUBID, turned into a graph batch for `graph-apply`.

The text is only a way to write changes; the database stays the source. Each
line is a declaration or a statement, indentation makes blocks, and everything
is a call (there are no operators). Names are local to their function, and an
inner function also sees the names of the functions around it. A `# comment`
at the end of a line is the intention of what the line defines.

    library 7300
    use "out/compiled-data/widgets.library.json"
        import add_label = 6
        import add_button = 7 (_, _, _, action)
    std format = 84:6 ("Number.") -> "Text."
    type words = list[text]  # Captions.
    type action = fn(int64) -> int64  # Called with the widget.

    fn greet  # Add one label per name.
        in u: ui  # User interface.
        in names: words  # Names.
        out int64  # Count.
        let at: int64 = 0  # Name.
        while less(at, words.length(names)):
            add_label(u, 0, words.get(names, at))
            at = add(at, 1)
        return at

    export 1 greet

Expressions: numbers, "texts" (JSON escapes), names, `f(a, b)`, operations such
as `add` and `less`, `T.push(x, v)` for a list or map type T, `new T(a, b)` for a
record, `x.field` (or `get(x, T.field)`), `set(x, T.field, v)`, `&f:T` for a
function value, `invoke(f, a)` to call one and `c_call<type>(...)`. Statements:
`let`, `x = e`, `owned x: T` (optionally with a `:` body), `if`/`elif`/`else`,
`while`, `break`, `continue`, `return`, `require e else bounds`, `try`/`catch
name`/`finally` and `json {op}` for any other batch operation.

With an existing program (see `textchange`), the text can also change functions
in place, written the way `function-show` prints them: a header `fN` (or
`replace fN`) followed by the parameters, the result and the new body. Existing
nodes are named `fN`, `pN`, `vN`, `typeN` and `L7212:1`; `list_push(x, v)`,
`aggregateN(...)` and `aggregate_get(x, .field)` are accepted.
"""

import json
import re

from .helper import _BINARY_OPERATORS, _UNARY_OPERATORS
from .spec import BUILTINS, NodeKind

_TYPES = {"int64": BUILTINS["int64_type"], "text": BUILTINS["text_type"], "bytes": BUILTINS["bytes_type"],
          "float64": BUILTINS["float64_type"]}
_EXCEPTIONS = {name.removesuffix("_exception"): node for name, node in BUILTINS.items()
               if name.endswith("_exception")} | {"exception": BUILTINS["exception"]}
_TOKEN = re.compile(r"""\s*(?:
    (?P<string>"(?:\\.|[^"\\])*")|
    (?P<float>-?\d+\.\d*(?:[eE][+-]?\d+)?|-?\d+[eE][+-]?\d+)|
    (?P<int>-?\d+)|
    (?P<name>[A-Za-z_]\w*)|
    (?P<punct>->|[()\[\]<>,.:=&{}])
)""", re.X)
# What `function-show` prints around the code: node numbers, what can be raised
# and the imports it lists.
_NODE_SUFFIX = re.compile(r"\s+\[\d+\]$")
_HEADER = re.compile(r"(?:replace )?f(\d+)(?: \(export \d+\))?")


class TextError(ValueError):
    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")


class _Line:
    def __init__(self, number, indent, code, comment):
        self.number, self.indent, self.code, self.comment = number, indent, code, comment
        self.body = []


def _split_comment(text, number):
    """Separate the code from a trailing comment, which starts outside any text."""
    quoted = False
    index = 0
    while index < len(text):
        char = text[index]
        if quoted:
            if char == "\\":
                index += 1
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char == "#":
            return text[:index].rstrip(), text[index + 1:].strip()
        index += 1
    if quoted:
        raise TextError(number, "unterminated text")
    return text.rstrip(), ""


def _tree(source):
    """Group lines into a tree by their indentation."""
    root = _Line(0, -1, "", "")
    stack = [root]
    for number, raw in enumerate(source.split("\n"), 1):
        stripped = raw.lstrip(" ")
        if stripped.startswith("\t"):
            raise TextError(number, "indent with spaces")
        if not stripped.strip() or stripped.startswith("#"):
            continue
        if stripped.startswith("json "):
            code, comment = stripped, ""
        else:
            code, comment = _split_comment(stripped, number)
        line = _Line(number, len(raw) - len(stripped), code, comment)
        while line.indent <= stack[-1].indent:
            stack.pop()
        siblings = stack[-1].body
        if siblings and siblings[-1].indent != line.indent:
            raise TextError(number, "indentation does not match the lines above")
        siblings.append(line)
        stack.append(line)
    return root.body


class _Tokens:
    def __init__(self, line, text):
        self.line, self.items, self.at = line, [], 0
        position = 0
        text = text.rstrip()
        while position < len(text):
            match = _TOKEN.match(text, position)
            if not match:
                raise TextError(line, f"unexpected text {text[position:].strip()!r}")
            kind = match.lastgroup
            self.items.append((kind, match.group(kind)))
            position = match.end()

    def peek(self, offset=0):
        index = self.at + offset
        return self.items[index] if index < len(self.items) else (None, None)

    def next(self):
        item = self.peek()
        if item[0] is None:
            raise TextError(self.line, "the line ends too early")
        self.at += 1
        return item

    def take(self, value):
        if self.peek()[1] == value and self.peek()[0] != "string":
            self.at += 1
            return True
        return False

    def expect(self, value):
        if not self.take(value):
            raise TextError(self.line, f"expected {value!r}, found {self.peek()[1] or 'the end of the line'!r}")

    def name(self):
        kind, value = self.next()
        if kind != "name":
            raise TextError(self.line, f"expected a name, found {value!r}")
        return value

    def number(self):
        kind, value = self.next()
        if kind != "int":
            raise TextError(self.line, f"expected a number, found {value!r}")
        return int(value)

    def text(self):
        kind, value = self.next()
        if kind != "string":
            raise TextError(self.line, f"expected a text, found {value!r}")
        return json.loads(value)

    def done(self):
        if self.at < len(self.items):
            raise TextError(self.line, f"unexpected {self.peek()[1]!r}")


class _Scope:
    """Names of one function: parameters and variables, and the inner functions."""

    def __init__(self, path, parent=None):
        self.path, self.parent = path, parent
        self.values, self.functions = {}, {}

    def find(self, table, name):
        scope = self
        while scope is not None:
            if name in getattr(scope, table):
                return getattr(scope, table)[name]
            scope = scope.parent
        return None


class _Writer:
    def __init__(self, program=None):
        self.program = program
        self.operations, self.builtins, self.types, self.globals = [], set(), {}, {}
        self.functions, self.count = {}, 0
        # Values such as `new` or `&f` become named operations before the statement using them.
        self.pending = []
        self.free, self.makers, self.dropped, self.hints = [], {}, set(), {}
        # Types of variables and named values, signatures of new functions, and
        # function values whose type is still to be found.
        self.var_types, self.value_types, self.signatures, self.untyped = {}, {}, {}, {}

    def alias(self, hint):
        self.count += 1
        return f"{hint}~{self.count}"

    def node(self, name, letter):
        """The existing node that a name such as `f12` refers to, or None."""
        if self.program is None or not re.fullmatch(letter + r"\d+", name):
            return None
        number = int(name[len(letter):])
        return number if number in self.program.kinds and number not in self.dropped else None

    # Types

    def type_ref(self, tokens):
        name = tokens.name()
        if name in _TYPES:
            self.builtins.add(_TYPES[name])
            return _TYPES[name]
        existing = self.node(name, "type")
        return name if existing is None else existing

    def info(self, type_):
        """("list", element), ("map", key, value), ("function", parameters, result),
        ("record", {field: (reference, type)}) or None."""
        if isinstance(type_, int):
            return self.program.type_info(type_) if self.program else None
        operation = self.types.get(type_)
        if operation is None or len(operation) == 1:
            return (operation["op"].removesuffix("_type"), None, None) if operation else None
        if operation["op"] == "list_type":
            return ("list", operation["element"])
        if operation["op"] == "map_type":
            return ("map", operation["key"], operation["value"])
        if operation["op"] == "function_type":
            return ("function", operation["parameters"], operation["result"])
        return ("record", {field["name"]: (field["as"], field["type"]) for field in operation["fields"]})

    def signature(self, function):
        """(parameter types, result type) of a function, or None for a plain import."""
        if not isinstance(function, int):
            return self.signatures.get(function)
        if not self.program or not self.program.is_function(function):
            return None
        parameters, result = self.program.signature(function)
        return [self.program.type_of(node) for node in parameters], self.program.type_of(result)

    def type_of(self, value):
        """The type of an expression where it can be told, else None."""
        if isinstance(value, str):
            return self.value_types.get(value)
        if not isinstance(value, dict):
            return None
        if not value:  # A variable of an enclosing function, not yet resolved.
            return self.hints.get(id(value))
        for key, builtin in (("int", "int64"), ("float", "float64"), ("text", "text")):
            if key in value:
                return _TYPES[builtin]
        for key in ("var", "arg"):
            if key in value:
                target = value[key]
                if isinstance(target, int):
                    return self.program.type_of(target)
                return self.var_types.get(target)
        if "call" in value:
            signature = self.signature(value["call"])
            return signature[1] if signature else None
        for key in ("list", "map"):
            if key in value:
                kind, do = self.info(value[key]), value["do"]
                if do in ("new", "split"):
                    return value[key]
                if do in ("length", "contains"):
                    return _TYPES["int64"]
                if kind and do in ("get", "key_at"):
                    return kind[1] if do == "key_at" or key == "list" else kind[2]
        return None

    def expect_type(self, value, type_):
        """Give a function value without a written type the one its place asks for."""
        if isinstance(value, str) and value in self.untyped and type_ is not None:
            operation = self.untyped.pop(value)
            operation.pop("line")
            operation["type"] = type_
            self.value_types[value] = type_

    def find_function_types(self):
        candidates = [name for name, item in self.types.items() if item["op"] == "function_type"]
        if self.program:
            candidates += self.program.types()
        for operation in self.untyped.values():
            signature, line = self.signature(operation["function"]), operation.pop("line")
            found = [type_ for type_ in candidates
                     if signature and self.info(type_) == ("function", *signature)]
            if len(found) != 1:
                raise TextError(line, f"write the type of this function value as &f:T "
                                f"({'no' if not found else 'more than one'} function type matches)")
            operation["type"] = found[0]

    def type_declaration(self, line, tokens):
        name = tokens.name()
        tokens.expect("=")
        kind = tokens.name()
        operation = {"as": name}
        if kind == "list":
            tokens.expect("[")
            operation.update(op="list_type", element=self.type_ref(tokens))
            tokens.expect("]")
        elif kind == "map":
            tokens.expect("[")
            key = self.type_ref(tokens)
            tokens.expect(",")
            operation.update(op="map_type", key=key, value=self.type_ref(tokens))
            tokens.expect("]")
        elif kind == "fn":
            tokens.expect("(")
            parameters = []
            while not tokens.take(")"):
                parameters.append(self.type_ref(tokens))
                tokens.take(",")
            tokens.expect("->")
            operation.update(op="function_type", parameters=parameters, result=self.type_ref(tokens))
        elif kind == "record":
            fields = []
            for field in line.body:
                parts = _Tokens(field.number, field.code)
                field_name = parts.name()
                parts.expect(":")
                entry = {"as": f"{name}.{field_name}", "name": field_name, "type": self.type_ref(parts)}
                if field.comment:
                    entry["intention"] = field.comment
                fields.append(entry)
                parts.done()
            operation.update(op="aggregate_type", fields=fields)
        else:
            raise TextError(line.number, f"unknown kind of type {kind!r}")
        tokens.done()
        if line.comment:
            operation["intention"] = line.comment
        self.types[name] = operation
        self.operations.append(operation)

    # Imports

    def import_line(self, line, manifest):
        tokens = _Tokens(line.number, line.code)
        tokens.expect("import")
        name = tokens.name()
        tokens.expect("=")
        operation = {"op": "library_function", "as": name, "manifest": manifest, "external_id": tokens.number()}

        def bound():
            # "words: list" also says that the name is a list (or map) type.
            item = tokens.name()
            if tokens.take(":"):
                self.types[item] = {"op": tokens.name() + "_type"}
            return None if item == "_" else item

        if tokens.take("("):
            names = []
            while not tokens.take(")"):
                names.append(bound())
                tokens.take(",")
            operation["parameter_types_as"] = names
        if tokens.take("->"):
            operation["result_type_as"] = bound()
        tokens.done()
        if line.comment:
            operation["intention"] = line.comment
        self.globals[name] = name
        self.operations.append(operation)

    # Functions

    def function(self, line, tokens, scope):
        name = tokens.name()
        tokens.done()
        path = f"{scope.path}.{name}" if scope else name
        inner = _Scope(path, scope)
        arguments, result, result_intention, body, returned = [], None, "", [], None
        for item in line.body:
            head = item.code.split(" ", 1)[0]
            if head == "in" and not body:
                parts = _Tokens(item.number, item.code)
                parts.name()
                parameter = parts.name()
                parts.expect(":")
                type_ = self.type_ref(parts)
                parts.done()
                alias = f"{path}.{parameter}"
                inner.values[parameter] = ("arg", alias, type_)
                self.var_types[alias] = type_
                arguments.append({"as": alias, "type": type_, "intention": item.comment})
            elif head == "out" and not body:
                parts = _Tokens(item.number, item.code)
                parts.name()
                result, result_intention = self.type_ref(parts), item.comment
                if parts.peek()[0] == "string":
                    returned = parts.text()
                parts.done()
            else:
                body.append(item)
        if result is None:
            raise TextError(line.number, f"function {name!r} needs an 'out TYPE' line")
        operation = {"op": "function", "as": path, "result_type": result, "arguments": arguments,
                     "intention": line.comment, "result_intention": result_intention}
        if returned is not None:
            operation["return_argument_intention"] = returned
        self.signatures[path] = ([argument["type"] for argument in arguments], result)
        self.declare_inner(body, inner)
        operation["body"] = self.block(body, inner, [])
        return operation

    def replacement(self, line, node):
        """The operations that give an existing function a new body."""
        if not self.program.is_function(node):
            raise TextError(line.number, f"f{node} is not a function")
        parameters, returned = self.program.signature(node)
        scope = _Scope(node)
        body, changed, seen = [], [(node, line.comment)], 0
        for item in line.body:
            head = item.code.split(" ", 1)[0]
            if head in ("in", "out") and not body:
                parts = _Tokens(item.number, item.code)
                parts.name()
                if head == "in":
                    if seen == len(parameters):
                        raise TextError(item.number, f"f{node} takes {len(parameters)} parameters")
                    target = parameters[seen]
                    seen += 1
                    name = parts.name()
                    parts.expect(":")
                    scope.values[name] = ("arg", target, self.program.type_of(target))
                else:
                    target = returned
                if self.type_ref(parts) != self.program.type_of(target):
                    raise TextError(item.number, "the signature of a function cannot be changed this way")
                parts.done()
                changed.append((target, item.comment))
            else:
                body.append(item)
        if seen != len(parameters):
            raise TextError(line.number, f"f{node} takes {len(parameters)} parameters")
        block, ghost, definition = (self.alias(hint) for hint in ("body", "return", "result"))
        operations = [{"op": "replace_body", "function": node, "body_as": block, "return_as": ghost,
                       "return_argument_as": definition}]
        self.declare_inner(body, scope)
        position = 0
        for statement in self.block(body, scope, []):
            self.target_returns(statement, ghost, definition)
            alias = statement.get("as", "")
            if not alias.startswith(statement["op"] + "~"):  # Not a value of another statement.
                statement = {"as": self.alias("statement"), **statement, "block": block, "position": position}
                position += 1
            operations.append(statement)
        operations.extend({"op": "intention", "node": target, "value": comment}
                          for target, comment in changed
                          if comment and comment != self.program.intentions.get(target))
        return operations

    def target_returns(self, statement, ghost, definition):
        """A `return` outside a `function` operation names its ghost."""
        if statement["op"] == "return":
            statement.update(ghost=ghost, definition=definition)
        if statement["op"] != "function":
            for value in statement.values():
                for item in value if isinstance(value, list) else []:
                    if isinstance(item, dict):
                        if "op" in item:
                            self.target_returns(item, ghost, definition)
                        elif isinstance(item.get("block"), list):
                            for inner in item["block"]:
                                self.target_returns(inner, ghost, definition)

    def declare_inner(self, lines, scope):
        """Make inner functions known before any statement uses them."""
        for item in lines:
            words = item.code.split()
            if words and words[0] == "fn" and len(words) == 2:
                scope.functions[words[1]] = f"{scope.path}.{words[1]}"

    # Expressions

    def arguments(self, tokens, scope):
        tokens.expect("(")
        values = []
        while not tokens.take(")"):
            values.append(self.expression(tokens, scope))
            if not tokens.take(","):
                tokens.expect(")")
                break
        return values

    def field(self, tokens):
        type_name = tokens.name()
        tokens.expect(".")
        return f"{type_name}.{tokens.name()}"

    def expression(self, tokens, scope):
        value = self.primary(tokens, scope)
        while tokens.take("."):
            value = self.get_field(tokens, value, tokens.name())
        return value

    def member(self, record, name, line):
        """The (reference, type) of a field of the type of a value."""
        kind = self.info(self.type_of(record))
        if kind and kind[0] == "record":
            if name not in kind[1]:
                raise TextError(line, f"the record has no field {name!r}")
            return kind[1][name]
        found = [fields[name] for fields in (info[1] for info in map(self.info, self.record_types()) if info)
                 if name in fields]
        if len(found) != 1:
            raise TextError(line, f"type of the value before .{name} is unknown; use get(x, T.{name})")
        return found[0]

    def record_types(self):
        yield from (name for name, item in self.types.items() if item["op"] == "aggregate_type")
        if self.program:
            yield from (node for node, kind in self.program.kinds.items() if kind == NodeKind.AGGREGATE_TYPE)

    def get_field(self, tokens, record, name):
        index, type_ = self.member(record, name, tokens.line)
        value = self.value_op("aggregate_get", value=record, index=index)
        self.value_types[value] = type_
        return value

    def value_op(self, op, **fields):
        alias = self.alias(op)
        self.pending.append({"op": op, "as": alias, **fields})
        if op in ("aggregate_value", "c_call", "function_value") and fields["type"] is not None:
            self.value_types[alias] = fields["type"]
        elif op == "aggregate_set":
            self.value_types[alias] = self.type_of(fields["value"])
        return alias

    def new_record(self, type_, tokens, scope):
        values = self.arguments(tokens, scope)
        kind = self.info(type_)
        if kind and kind[0] == "record":
            for value, (_, field_type) in zip(values, kind[1].values()):
                self.expect_type(value, field_type)
        return self.value_op("aggregate_value", type=type_, values=values)

    def primary(self, tokens, scope):
        kind, value = tokens.next()
        if kind == "int":
            return {"int": int(value)}
        if kind == "float":
            return {"float": value}
        if kind == "string":
            try:
                return {"text": json.loads(value)}
            except ValueError as error:
                raise TextError(tokens.line, f"invalid text {value}") from error
        if value == "&":
            name = tokens.name()
            function = scope.find("functions", name) or self.functions.get(name) or self.node(name, "f")
            if function is None:
                raise TextError(tokens.line, f"unknown function {name!r}")
            self.makers.setdefault(function, []).append(scope)
            type_ = self.type_ref(tokens) if tokens.take(":") else None
            alias = self.value_op("function_value", function=function, type=type_)
            if type_ is None:
                self.untyped[alias] = self.pending[-1]
                self.pending[-1]["line"] = tokens.line
            return alias
        if kind != "name":
            raise TextError(tokens.line, f"unexpected {value!r}")
        if value == "new" and tokens.peek()[0] == "name":
            return self.new_record(self.type_ref(tokens), tokens, scope)
        if value == "c_call" and tokens.peek()[1] == "<":
            tokens.expect("<")
            type_ = self.type_ref(tokens)
            tokens.expect(">")
            return self.value_op("c_call", type=type_, args=self.arguments(tokens, scope))
        if value in self.types and tokens.peek()[1] == ".":
            # `list` operations also apply to other types, such as releasing a closure.
            tokens.expect(".")
            do = tokens.name()
            key = "map" if self.types[value]["op"] == "map_type" else "list"
            return {key: value, "do": do, "args": self.arguments(tokens, scope)}
        if self.program and re.fullmatch(r"L\d+", value) and tokens.peek()[1] == ":":
            tokens.expect(":")
            key = (int(value[1:]), tokens.number())
            if key not in self.program.imports:
                raise TextError(tokens.line, f"the program does not import {value}:{key[1]}; declare it with std")
            return {"call": self.program.imports[key], "args": self.arguments(tokens, scope)}
        if tokens.peek()[1] == "(":
            return self.call(value, tokens, scope)
        found = scope.find("values", value)
        if found is None:
            for letter, key, node_kind in (("v", "var", NodeKind.VARIABLE),
                                           ("p", "arg", NodeKind.ARGUMENT_DEFINITION)):
                node = self.node(value, letter)
                if node is not None and self.program.kinds[node] == node_kind:
                    return {key: node}
            # A closure reads variables of the function that makes its value,
            # known only once every function has been read.
            reference = {}
            self.free.append((reference, value, scope, tokens.line))
            node = re.fullmatch(r"v(\d+)", value) and int(value[1:])
            if self.program and node in self.program.kinds:
                self.hints[id(reference)] = self.program.type_of(node)
            return reference
        return {found[0]: found[1]}

    def resolve_free_names(self):
        for reference, name, scope, line in self.free:
            seen, pending, found = set(), [scope], []
            while pending:
                current = pending.pop()
                if current.path in seen:
                    continue
                seen.add(current.path)
                value = current.find("values", name)
                if value is None:
                    pending.extend(self.makers.get(current.path, []))
                    if current.parent:
                        pending.append(current.parent)
                else:
                    found.append(value)
            if len({value[1] for value in found}) != 1:
                raise TextError(line, f"unknown name {name!r}" if not found else f"ambiguous name {name!r}")
            reference[found[0][0]] = found[0][1]

    def call(self, name, tokens, scope):
        function = (scope.find("functions", name) or self.functions.get(name) or self.globals.get(name)
                    or self.node(name, "f"))
        if function is not None:
            values = self.arguments(tokens, scope)
            signature = self.signature(function)
            if signature:
                for value, type_ in zip(values, signature[0]):
                    self.expect_type(value, type_)
            return {"call": function, "args": values}
        record = self.node(name, "aggregate")
        if record is not None:
            return self.new_record(record, tokens, scope)
        variable = scope.find("values", name)
        if variable is None and self.program:
            for letter, key in (("v", "var"), ("p", "arg")):
                if self.node(name, letter) is not None:
                    variable = (key, self.node(name, letter))
        if name == "invoke" or variable:
            values = self.arguments(tokens, scope)
            if variable:  # A function value called through its variable.
                values.insert(0, {variable[0]: variable[1]})
            if not values:
                raise TextError(tokens.line, "invoke needs the function value")
            kind = self.info(self.type_of(values[0]))
            if kind and kind[0] == "function":
                for value, type_ in zip(values[1:], kind[1]):
                    self.expect_type(value, type_)
            result = self.value_op("call_value", value=values[0], args=values[1:])
            if kind and kind[0] == "function":
                self.value_types[result] = kind[2]
            return result
        if name in ("get", "set", "aggregate_get", "aggregate_set"):
            tokens.expect("(")
            record = self.expression(tokens, scope)
            tokens.expect(",")
            if name.startswith("aggregate_"):  # `.field`, as function-show prints it.
                tokens.expect(".")
                index, field_type = self.member(record, tokens.name(), tokens.line)
            else:
                index = self.field(tokens)
                kind = self.info(index.split(".")[0])
                field_type = kind[1].get(index.split(".")[1], (None, None))[1] if kind else None
            if name.endswith("get"):
                tokens.expect(")")
                value = self.value_op("aggregate_get", value=record, index=index)
                self.value_types[value] = field_type
                return value
            tokens.expect(",")
            new = self.expression(tokens, scope)
            tokens.expect(")")
            self.expect_type(new, field_type)
            return self.value_op("aggregate_set", value=record, index=index, field=new)
        matched = re.fullmatch(r"(list|map)_(new|\w+)", name)
        if self.program and matched:
            return self.collection(*matched.groups(), tokens, scope)
        values = self.arguments(tokens, scope)
        if self.program and name == "float64_to":  # function-show drops the `_int64`.
            name = "float64_to_int64"
        for operators, count in ((_BINARY_OPERATORS, 2), (_UNARY_OPERATORS, 1)):
            if name in operators:
                if len(values) != count:
                    raise TextError(tokens.line, f"{name} takes {count} value{'s' if count > 1 else ''}")
                return {name: values if count == 2 else values[0]}
        raise TextError(tokens.line, f"unknown function {name!r}")

    def collection(self, key, do, tokens, scope):
        """`list_push(x, v)` and the like, whose type comes from the value."""
        if do == "new":
            tokens.expect("(")
            type_ = self.type_ref(tokens)
            tokens.expect(")")
            return {key: type_, "do": do, "args": []}
        values = self.arguments(tokens, scope)
        type_ = self.type_of(values[0]) if values else None
        if do == "split":
            found = [node for node in self.program.types()
                     if self.program.type_info(node) == ("list", _TYPES["text"])]
            type_ = found[0] if found else None
        if type_ is None:
            raise TextError(tokens.line, f"the type of the {key} is unknown; write T.{do}(...)")
        kind = self.info(type_)
        if kind and do in ("push", "set") and kind[0] in ("list", "map"):
            self.expect_type(values[-1], kind[-1])
        return {key: type_, "do": do, "args": values}

    # Statements

    def block(self, lines, scope, loops):
        statements = []
        saved, self.pending = self.pending, []
        index = mark = 0

        def flush():
            nonlocal mark
            # The values a statement names go before it.
            statements[mark:mark] = self.pending
            mark, self.pending = len(statements), []

        while index < len(lines):
            flush()
            line = lines[index]
            index += 1
            if line.code.startswith("json "):
                statements.append(json.loads(line.code[5:]))
                continue
            opens = line.code.endswith(":")
            tokens = _Tokens(line.number, line.code[:-1] if opens else line.code)
            word = tokens.peek()[1] if tokens.peek()[0] == "name" else None
            if line.body and not opens and word != "fn":
                raise TextError(line.body[0].number, "unexpected indentation")
            if word == "fn" and tokens.peek(1)[0] == "name":
                tokens.next()
                statements.append(self.function(line, tokens, scope))
                continue
            if word == "if" and opens:
                tokens.next()
                condition = self.expression(tokens, scope)
                tokens.done()
                statement = {"op": "if", "condition": condition, "then": self.block(line.body, scope, loops)}
                current = statement
                while index < len(lines) and lines[index].code.split(" ")[0] in ("elif", "else:"):
                    branch = lines[index]
                    index += 1
                    if not branch.code.endswith(":"):
                        raise TextError(branch.number, "expected ':'")
                    parts = _Tokens(branch.number, branch.code[:-1])
                    if parts.name() == "else":
                        parts.done()
                        current["else"] = self.block(branch.body, scope, loops)
                        break
                    condition = self.expression(parts, scope)
                    parts.done()
                    nested = {"op": "if", "condition": condition, "then": self.block(branch.body, scope, loops)}
                    current["else"] = [nested]
                    current = nested
                statements.append(statement)
                continue
            if word == "while" and opens:
                tokens.next()
                condition = self.expression(tokens, scope)
                tokens.done()
                names = (self.alias("break"), self.alias("continue"))
                statements.append({"op": "while", "condition": condition, "break_as": names[0],
                                   "continue_as": names[1],
                                   "body": self.block(line.body, scope, [*loops, names])})
                continue
            if word == "try" and opens and len(tokens.items) == 1:
                statement = {"op": "try_statement", "body": self.block(line.body, scope, loops), "catches": []}
                while index < len(lines) and lines[index].code.split(" ")[0] in ("catch", "finally:"):
                    branch = lines[index]
                    index += 1
                    parts = _Tokens(branch.number, branch.code.rstrip(":"))
                    if parts.name() == "finally":
                        statement["finally"] = self.block(branch.body, scope, loops)
                        break
                    statement["catches"].append({"type": self.exception(parts),
                                                 "block": self.block(branch.body, scope, loops)})
                    parts.done()
                statements.append(statement)
                continue
            if word == "owned" and tokens.peek(1)[0] == "name":
                tokens.next()
                name = tokens.name()
                tokens.expect(":")
                type_ = self.type_ref(tokens)
                tokens.done()
                alias = f"{scope.path}.{name}"
                scope.values[name] = ("var", alias, type_)
                self.var_types[alias] = type_
                # Without its own block, the owned value lasts for the rest of this one.
                rest = line.body if opens else lines[index:]
                if not opens:
                    index = len(lines)
                statements.append({"op": "owned", "as": alias, "type": type_, "intention": line.comment,
                                   "body": self.block(rest, scope, loops)})
                continue
            if opens:
                if line.code == "scope:":
                    raise TextError(line.number, "a function with owned lists (scope:) cannot be changed "
                                    "this way yet")
                raise TextError(line.number, "this line cannot open a block")
            statements.append(self.simple(line, tokens, word, scope, loops))
        flush()
        self.pending = saved
        return statements

    def exception(self, tokens):
        name = tokens.name()
        if name in _EXCEPTIONS:
            self.builtins.add(_EXCEPTIONS[name])
            return _EXCEPTIONS[name]
        return name

    def simple(self, line, tokens, word, scope, loops):
        second = tokens.peek(1)
        if word in ("break", "continue") and len(tokens.items) == 1:
            if not loops:
                raise TextError(line.number, f"{word} outside a loop")
            ghost = loops[-1][0 if word == "break" else 1]
            return {"op": "call", "function": ghost, "arguments": []}
        if word == "let" and second[0] == "name":
            tokens.next()
            name = tokens.name()
            tokens.expect(":")
            type_ = self.type_ref(tokens)
            tokens.expect("=")
            initial = self.expression(tokens, scope)
            tokens.done()
            if name in scope.values:
                raise TextError(line.number, f"{name!r} is already defined in this function")
            alias = f"{scope.path}.{name}"
            scope.values[name] = ("var", alias, type_)
            self.var_types[alias] = type_
            self.expect_type(initial, type_)
            return {"op": "local", "as": alias, "type": type_, "initial": initial, "intention": line.comment}
        if word and second[1] == "=":
            name = tokens.name()
            tokens.expect("=")
            found = scope.find("values", name)
            if found is None and self.node(name, "v") is not None:
                found = ("var", self.node(name, "v"), None)
            if found is None or found[0] != "var":
                raise TextError(line.number, f"{name!r} is not a variable")
            value = self.expression(tokens, scope)
            tokens.done()
            self.expect_type(value, self.type_of({"var": found[1]}))
            return {"op": "assign", "variable": found[1], "value": value}
        if word == "return" and second[0] is not None:
            tokens.next()
            value = self.expression(tokens, scope)
            tokens.done()
            return {"op": "return", "value": value}
        if word == "require" and second[0] is not None:
            tokens.next()
            condition = self.expression(tokens, scope)
            tokens.expect("else")
            exception = self.exception(tokens)
            tokens.done()
            return {"op": "require", "condition": condition, "exception": exception}
        value = self.expression(tokens, scope)
        tokens.done()
        if isinstance(value, dict) and "call" in value:
            return {"op": "call_inferred", "function": value["call"],
                    "arguments": [{"value": item} for item in value["args"]]}
        if isinstance(value, dict) and ("list" in value or "map" in value):
            key = "list" if "list" in value else "map"
            return {"op": key, "type": value[key], "do": value["do"], "args": value["args"]}
        if isinstance(value, str):
            operation = next(item for item in reversed(self.pending) if item.get("as") == value)
            if operation["op"] in ("c_call", "call_value"):
                self.pending.remove(operation)
                return {**operation, "as": self.alias("statement")}
        raise TextError(line.number, "a statement needs to be a call")

    # Document

    def unlisted(self, source):
        """Drop what `function-show` prints around the code."""
        lines, listing = [], False
        for line in source.split("\n"):
            listing = bool(re.match(r"L\d+:\d+ \(import", line)) or (listing and line[:1] == " ")
            if listing or line.lstrip().startswith("raises:"):
                lines.append("")
            else:
                lines.append(line if line.lstrip().startswith("json ") else _NODE_SUFFIX.sub("", line))
        return "\n".join(lines)

    def document(self, source):
        lines = _tree(self.unlisted(source) if self.program else source)
        header = None
        functions, replaced = [], []
        if self.program:
            for line in [line for line in lines if _HEADER.fullmatch(line.code)]:
                lines.remove(line)
                replaced.append((line, int(_HEADER.fullmatch(line.code).group(1))))
            self.dropped = self.program.variables({node for _, node in replaced})
        for line in lines:
            words = line.code.split()
            if words[0] == "fn" and len(words) == 2:
                if words[1] in self.functions:
                    raise TextError(line.number, f"function {words[1]!r} is defined twice")
                self.functions[words[1]] = words[1]
            elif words[0] == "std" and len(words) >= 2:
                self.globals[words[1]] = words[1]
            elif words[0] == "use":
                for item in line.body:
                    parts = item.code.split()
                    if len(parts) > 1:
                        self.globals[parts[1]] = parts[1]
        for line in lines:
            if line.code.startswith("json "):
                self.operations.append(json.loads(line.code[5:]))
                continue
            tokens = _Tokens(line.number, line.code)
            word = tokens.name()
            if word in ("library", "program"):
                header = word
                if word == "library":
                    self.operations.append({"op": "library_id", "value": tokens.number()})
                tokens.done()
            elif word == "use":
                manifest = json.loads(tokens.next()[1])
                tokens.done()
                for item in line.body:
                    self.import_line(item, manifest)
                continue
            elif word == "std":
                name = tokens.name()
                tokens.expect("=")
                library = tokens.number()
                tokens.expect(":")
                operation = {"op": "standard_function", "as": name, "library_id": library,
                             "external_id": tokens.number()}
                if tokens.take("("):
                    parameters = []
                    while not tokens.take(")"):
                        parameters.append(tokens.text())
                        tokens.take(",")
                    operation["parameters"] = parameters
                if tokens.take("->"):
                    operation["result"] = tokens.text()
                tokens.done()
                if line.comment:
                    operation["intention"] = line.comment
                self.operations.append(operation)
            elif word == "type":
                self.type_declaration(line, tokens)
                continue
            elif word == "fn":
                functions.append((line, tokens))
                continue
            elif word == "export":
                external = tokens.number()
                name = tokens.name()
                tokens.done()
                self.operations.append({"op": "export", "node": name, "external_id": external})
            elif word == "entry":
                name = tokens.name()
                tokens.done()
                self.operations.append({"op": "entry", "node": name})
            else:
                raise TextError(line.number, f"unknown declaration {word!r}")
            if line.body:
                raise TextError(line.body[0].number, "unexpected indentation")
        for line, tokens in functions:
            tokens.at = 1
            self.operations.append(self.function(line, tokens, None))
        changes = [self.replacement(line, node) for line, node in replaced]
        # Every old body goes first, those reading another's variables before it.
        self.operations.extend(change[0] for change in reversed(changes))
        self.operations.extend(operation for change in changes for operation in change[1:])
        self.resolve_free_names()
        self.find_function_types()
        if self.builtins:
            self.operations.insert(0, {"op": "ensure_builtins", "ids": sorted(self.builtins)})
        batch = {"format": "gubid-graph-batch", "version": 1, "operations": self.operations}
        if header:
            batch["profile"] = "library" if header == "library" else "executable"
            batch["semantic"] = True
        return batch


def parse(source, program=None):
    """Return the graph batch that a text in the compact form describes.

    With a `textchange.Program`, the text may name and replace what it holds.
    """
    return _Writer(program).document(source)
