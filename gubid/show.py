"""Render functions as compact read-only pseudocode, so their logic can be understood at a glance.

The text is a view of the database, not a source format: node IDs stay the only names.
Draft or malformed graphs are shown as far as possible, with `?` for unexpected shapes.
"""

from contextlib import closing
import json
import sqlite3

from .compiler import BIT_SHIFTS
from .database import CONTAINMENT, REFERENCE, _check_version, _uri
from .spec import BUILTINS, REGISTRY, NodeKind as K, float64_value
from .stdlib import library_entry

_MAX_DEPTH = 100
_NAMES = {node_id: name for name, node_id in BUILTINS.items()}
# Builtins the compiler checks at run time.
_BUILTIN_RAISES = {
    **{f"{name}_int64": ("overflow_exception",)
       for name in ("add", "subtract", "multiply", "negate", "absolute")},
    "divide_int64": ("division_by_zero_exception", "overflow_exception"),
    "remainder_int64": ("division_by_zero_exception",),
    **{f"{name}_int64": ("numeric_range_exception",) for name in BIT_SHIFTS},
    "optional_file_get": ("bounds_exception",),
    **{f"{name}_float64": ("numeric_range_exception",)
       for name in ("add", "subtract", "multiply", "negate", "absolute")},
    "divide_float64": ("division_by_zero_exception", "numeric_range_exception"),
    "float64_to_int64": ("numeric_range_exception",),
}


class _View:
    def __init__(self, connection, show_ids):
        self.show_ids = show_ids
        self.nodes = {row[0]: row[1:] for row in connection.execute(
            "SELECT id, kind, intention, activated FROM raw_nodes")}
        self.edges, self.positions = {}, {}
        for source, target, kind, position in connection.execute(
                "SELECT source_id, target_id, kind, position FROM edges ORDER BY source_id, position, id"):
            self.edges.setdefault(source, []).append((target, kind))
            self.positions.setdefault(source, []).append(position)
        self.constants = dict(connection.execute("SELECT node_id, value FROM integer_constants"))
        self.texts = dict(connection.execute("SELECT node_id, value FROM text_constants"))
        self.data = dict(connection.execute("SELECT node_id, value FROM bytes_constants"))
        self.exports = dict(connection.execute("SELECT node_id, external_id FROM public_functions"))
        self.imports = {row[0]: row[1:] for row in connection.execute(
            "SELECT local_node_id, library_id, external_id, source, bundle_version FROM library_imports")}
        self.called = []
        self.can_raise = self.errors()

    def kind(self, node):
        return self.nodes[node][0] if node in self.nodes else None

    def intention(self, node):
        return " ".join(self.nodes[node][1].split()) if node in self.nodes else ""

    def all(self, node):
        return [target for target, _ in self.edges.get(node, ())]

    def pair(self, node):
        children = self.all(node)
        return (children + [None, None])[:2]

    def comment(self, node):
        text = self.intention(node)
        return f"  # {text}" if text else ""

    def type_name(self, node):
        name = _NAMES.get(node)
        return name.removesuffix("_type") if name else f"type{node}"

    def exception(self, node):
        name = _NAMES.get(node)
        return name.removesuffix("_exception") if name else f"exception{node}"

    def function_name(self, node):
        if node in self.imports:
            library, external = self.imports[node][:2]
            return f"L{library}:{external}"
        if node in _NAMES:
            return _NAMES[node].removesuffix("_int64")
        return f"f{node}"

    def arguments(self, list_id):
        """Return the value node of each argument in an argument list."""
        return [self.pair(argument)[1] for argument in self.all(list_id)]

    def covers(self, caught, raised):
        """Whether catching one exception type also catches another."""
        seen = set()
        while raised not in seen:
            if raised == caught:
                return True
            seen.add(raised)
            name = _NAMES.get(raised)
            if name is not None:
                parent = REGISTRY["exception_parents"].get(name)
                raised = BUILTINS[parent] if parent else raised
            else:
                raised = self.pair(raised)[0] or BUILTINS["exception"]
        return False

    def import_raises(self, node):
        library, external, source, bundle_version = self.imports[node]
        entry = library_entry(library, bundle_version) if source else None
        function = next((item for item in entry["functions"] if item["external_id"] == external),
                        None) if entry else None
        # A user library does not publish its errors: they are named by their origin.
        return set(function.get("throws", ())) if function else {f"any of library {library}"}

    def caught(self, raised, clauses):
        types = [self.pair(clause)[0] for clause in self.all(clauses)]
        return {error for error in raised
                if not any(caught == BUILTINS["exception"] or
                           not isinstance(error, str) and self.covers(caught, error) for caught in types)}

    def raised(self, node, known, depth=0):
        """Return the exception types a statement or expression can raise."""
        if depth > _MAX_DEPTH or node not in self.nodes:
            return set()
        kind = self.kind(node)

        def inside(child):
            return self.raised(child, known, depth + 1)

        if kind == K.TRY_CATCH_FINALLY:
            body, catches, final = (self.all(node) + [None] * 3)[:3]
            handlers = [self.pair(clause)[1] for clause in self.all(catches)]
            return self.caught(inside(body), catches).union(inside(final), *map(inside, handlers))
        result = set()
        if kind in (K.REQUIRE, K.THROW):
            result.add(self.pair(node)[1 if kind == K.REQUIRE else 0])
        elif kind in (K.FUNCTION_CALL, K.CHECKED_FUNCTION_CALL):
            target, listing = self.pair(node)
            values = self.arguments(listing)
            if target == BUILTINS["try_statement"] and len(values) == 3:
                handlers = [self.pair(clause)[1] for clause in self.all(values[1])]
                return self.caught(inside(values[0]), values[1]).union(
                    inside(values[2]), *map(inside, handlers))
            if target in self.imports:
                result |= self.import_raises(target)
            elif self.kind(target) == K.FUNCTION_DEFINITION:
                result |= known.get(target, set())
            else:
                result.update(BUILTINS[name] for name in _BUILTIN_RAISES.get(_NAMES.get(target), ()))
        for child, edge in self.edges.get(node, ()):
            if edge == CONTAINMENT:
                result |= inside(child)
        return result

    def errors(self):
        """Map every function definition to what it can raise, following calls."""
        bodies = {node: next((child for child in self.all(node) if self.kind(child) == K.BLOCK), None)
                  for node, row in self.nodes.items() if row[0] == K.FUNCTION_DEFINITION}
        known = {}
        changed = True
        while changed:
            changed = False
            for node, body in bodies.items():
                found = self.raised(body, known)
                if found != known.get(node, set()):
                    known[node] = found
                    changed = True
        return known

    def error_names(self, raised):
        return sorted(error if isinstance(error, str) else self.exception(error) for error in raised)

    def raises_line(self, raised):
        names = self.error_names(raised)
        return [f"    raises: {', '.join(names)}"] if names else []

    def expression(self, node, depth=0):
        if depth > _MAX_DEPTH or node not in self.nodes:
            return f"?{node}"
        kind = self.kind(node)
        text = None
        if kind == K.INTEGER_CONSTANT:
            text = str(self.constants.get(node, "?"))
        elif kind == K.FLOAT64_CONSTANT:
            bits = self.constants.get(node)
            text = "?" if bits is None else repr(float64_value(bits))
        elif kind == K.TEXT_CONSTANT:
            text = json.dumps(self.texts.get(node, "?"), ensure_ascii=False)
        elif kind == K.RECORD_FIELD:
            text = f".{self.texts.get(node, '?')}"
        elif kind == K.BYTES_CONSTANT:
            text = f"0x{bytes(self.data.get(node, b'')).hex()}"
        elif kind in (K.VARIABLE_VALUE, K.ARGUMENT_VALUE):
            target = self.pair(node)[0]
            text = f"{'v' if kind == K.VARIABLE_VALUE else 'p'}{target}"
        elif kind in (K.FUNCTION_CALL, K.CHECKED_FUNCTION_CALL):
            target, listing = self.pair(node)
            if self.kind(target) in (K.FUNCTION_DEFINITION, K.EXTERNAL_FUNCTION) and target not in self.called:
                self.called.append(target)
            values = ", ".join(self.expression(value, depth + 1) for value in self.arguments(listing))
            prefix = "checked " if kind == K.CHECKED_FUNCTION_CALL else ""
            text = f"{prefix}{self.function_name(target)}({values})"
        elif kind == K.REQUIRE:
            condition, exception = self.pair(node)
            text = f"require {self.expression(condition, depth + 1)} else {self.exception(exception)}"
        elif kind == K.THROW:
            text = f"throw {self.exception(self.pair(node)[0])}"
        elif kind == K.AGGREGATE_VALUE:
            children = self.all(node)
            values = ", ".join(self.expression(value, depth + 1) for value in children[1:])
            text = f"aggregate{children[0] if children else '?'}({values})"
        elif kind == K.VARIANT_VALUE:
            type_id, case, value = (self.all(node) + [None] * 3)[:3]
            data = "" if value is None else f"({self.expression(value, depth + 1)})"
            text = f"type{type_id}.{self.texts.get(case, '?')}{data}"
        elif kind == K.TRY_CATCH_FINALLY:
            body, catches, final = (self.all(node) + [None] * 3)[:3]
            clauses = "".join(
                f", catch {self.exception(self.pair(clause)[0])}: "
                f"{self.expression(self.pair(clause)[1], depth + 1)}" for clause in self.all(catches))
            text = (f"try({self.expression(body, depth + 1)}{clauses}, "
                    f"finally: {self.expression(final, depth + 1)})")
        if text is None:
            text = f"?{kind}"
        return f"{text}@{node}" if self.show_ids else text

    def block(self, node, indent, ghosts, lines, depth):
        if depth > _MAX_DEPTH or self.kind(node) != K.BLOCK:
            lines.append(f"{indent}?block {node}")
            return
        if self.show_ids:
            lines.append(f"{indent}# block {node}")
        for statement, position in zip(self.all(node), self.positions.get(node, ())):
            self.statement(statement, position, indent, ghosts, lines, depth)

    def statement(self, node, position, indent, ghosts, lines, depth):
        kind = self.kind(node)
        inactive = "" if node not in self.nodes or self.nodes[node][2] else " (inactive)"

        def emit(text, extra=""):
            at = f" at {position}" if self.show_ids else ""
            lines.append(f"{indent}{text}{extra}{inactive}  [{node}{at}]")

        def nested(block, more=None):
            self.block(block, indent + "    ", more or ghosts, lines, depth + 1)

        if kind == K.VARIABLE_DEFINITION:
            variable, value = self.pair(node)
            type_id = self.pair(variable)[0]
            intention = self.intention(variable)
            emit(f"let v{variable}: {self.type_name(type_id)} = {self.expression(value)}",
                 f"  # {intention}" if intention else "")
            return
        if kind == K.VARIABLE_ASSIGNMENT:
            variable, value = self.pair(node)
            emit(f"v{variable} = {self.expression(value)}")
            return
        if kind == K.MATCH:
            value, *arms = self.all(node) or [None]
            emit(f"match {self.expression(value)}:")
            for arm in arms:
                parts = self.all(arm)
                case = self.texts.get(parts[0], "?") if parts else "?"
                variable = f" v{parts[1]}" if len(parts) == 3 else ""
                lines.append(f"{indent}case {case}{variable}:")
                nested(parts[-1] if parts else None)
            return
        if kind != K.FUNCTION_CALL:
            emit(self.expression(node))
            return
        target, listing = self.pair(node)
        values = self.arguments(listing)
        if target in ghosts:
            word = ghosts[target]
            emit(" ".join([word, *(self.expression(value) for value in values)]))
        elif target == BUILTINS["if_then_else"] and len(values) == 3:
            emit(f"if {self.expression(values[0])}:")
            nested(values[1])
            if self.all(values[2]):
                lines.append(f"{indent}else:")
                nested(values[2])
        elif target == BUILTINS["while_loop"] and len(values) == 4:
            condition, body, leave, again = values
            emit(f"while {self.expression(condition)}:")
            nested(body, {**ghosts, leave: "break", again: "continue"})
        elif target == BUILTINS["for_loop"] and len(values) == 6:
            before, after, condition, body, leave, again = values
            emit("for:")
            nested(before)
            lines.append(f"{indent}while {self.expression(condition)}:")
            nested(body, {**ghosts, leave: "break", again: "continue"})
            lines.append(f"{indent}after each iteration:")
            nested(after)
        elif target == BUILTINS["scoped_cleanup"] and len(values) == 2:
            emit("scope:")
            nested(values[0])
            lines.append(f"{indent}cleanup:")
            nested(values[1])
        elif target == BUILTINS["try_statement"] and len(values) == 3:
            emit("try:")
            nested(values[0])
            for clause in self.all(values[1]):
                caught, handler = self.pair(clause)
                lines.append(f"{indent}catch {self.exception(caught)}:")
                nested(handler)
            if self.all(values[2]):
                lines.append(f"{indent}finally:")
                nested(values[2])
        else:
            emit(self.expression(node))

    def function(self, node):
        children = self.all(node)
        of_kind = {kind: next((child for child in children if self.kind(child) == kind), None)
                   for kind in (K.FUNCTION_PROTOTYPE, K.BLOCK, K.GHOST_FUNCTION)}
        returns, arguments = self.pair(of_kind[K.FUNCTION_PROTOTYPE])
        external = self.exports.get(node)
        head = f"f{node}" + (f" (export {external})" if external is not None else "")
        if node in self.imports:
            head = f"{self.function_name(node)} (import, node {node})"
        lines = [head + self.comment(node)]
        for definition in self.all(arguments):
            name = f"p{definition}: " if node not in self.imports else ""
            lines.append(f"    in  {name}{self.type_name(self.pair(definition)[0])}{self.comment(definition)}")
        for definition in self.all(returns):
            lines.append(f"    out {self.type_name(self.pair(definition)[0])}{self.comment(definition)}")
        lines.extend(self.raises_line(self.import_raises(node) if node in self.imports
                                      else self.can_raise.get(node, set())))
        if node not in self.imports:
            block = of_kind[K.BLOCK]
            if block is not None and not self.all(block):
                lines.append("    (unimplemented)")
            else:
                self.block(block, "    ", {of_kind[K.GHOST_FUNCTION]: "return"}, lines, 0)
        return "\n".join(lines)


def export_errors(path):
    """Map each external ID, as text, to the exception types its function can raise."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        view = _View(connection, False)
    return {str(external): view.error_names(view.import_raises(node) if node in view.imports
                                            else view.can_raise.get(node, set()))
            for node, external in view.exports.items()}


def show_functions(path, function_ids=(), *, export_ids=(), show_ids=False):
    """Return pseudocode for the chosen functions and everything they call.

    Without a choice, every exported function and the entry function are shown.
    """
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        view = _View(connection, show_ids)
        entry = connection.execute("SELECT entry_function_id FROM metadata").fetchone()
    by_external = {external: node for node, external in view.exports.items()}
    chosen = list(function_ids)
    for external in export_ids:
        if external not in by_external:
            raise ValueError(f"No exported function has external ID {external}")
        chosen.append(by_external[external])
    if not chosen:
        chosen = [by_external[external] for external in sorted(by_external)]
        if entry and entry[0] is not None and entry[0] not in chosen:
            chosen.insert(0, entry[0])
    for node in chosen:
        if view.kind(node) != K.FUNCTION_DEFINITION:
            raise ValueError(f"Node {node} is not a function definition")
    parts, imports, pending, done = [], [], chosen, set()
    while pending:
        node = pending.pop(0)
        if node in done:
            continue
        done.add(node)
        view.called = []
        if node in view.imports:
            imports.append(view.function(node))
            continue
        parts.append(view.function(node))
        pending.extend(view.called)
    return "\n\n".join(parts + imports) + "\n"
