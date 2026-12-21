"""Validate a narrow GUBID integer subset and emit portable C99."""

from collections import defaultdict
from contextlib import closing
import sqlite3

from .database import CONTAINMENT, REFERENCE, _check_version, _uri, _validate_connection
from .spec import BUILTINS, NodeKind as K, REGISTRY, RESERVED_NODE_ID_MAX


class CompileError(ValueError):
    """A program cannot be compiled by the supported subset."""


class _Compiler:
    def __init__(self, connection):
        issues = _validate_connection(connection, "executable")
        if issues:
            raise CompileError("; ".join(issues))
        if connection.execute("SELECT 1 FROM public_functions LIMIT 1").fetchone():
            raise CompileError("Exported functions are not supported by the C backend")
        self.nodes = {
            node_id: (kind, active)
            for node_id, kind, active in connection.execute(
                "SELECT id, kind, activated FROM raw_nodes"
            )
        }
        self.edges = defaultdict(list)
        for source, target, kind, position in connection.execute(
            "SELECT source_id, target_id, kind, position FROM edges ORDER BY position, id"
        ):
            self.edges[source].append((target, kind, position))
        self.constants = dict(connection.execute("SELECT node_id, value FROM integer_constants"))
        self.entry = connection.execute(
            "SELECT entry_function_id FROM metadata WHERE singleton = 1"
        ).fetchone()[0]
        language_version = connection.execute(
            "SELECT language_version FROM metadata WHERE singleton = 1"
        ).fetchone()[0]
        if language_version != REGISTRY["language_version"]:
            raise CompileError(f"Unsupported language registry version: {language_version}")
        self.lines = []
        self.next_temp = 0
        self.uses_add = False

    def node(self, node_id, expected):
        kind, active = self.nodes[node_id]
        builtin_kinds = {
            BUILTINS["int64_type"]: K.BUILTIN_TYPE,
            BUILTINS["add_int64"]: K.BUILTIN_FUNCTION,
            BUILTINS["add_left_argument"]: K.ARGUMENT_DEFINITION,
            BUILTINS["add_right_argument"]: K.ARGUMENT_DEFINITION,
        }
        if node_id <= RESERVED_NODE_ID_MAX and builtin_kinds.get(node_id) != expected:
            raise CompileError(f"Node {node_id} uses a reserved ID incorrectly")
        if not active:
            raise CompileError(f"Node {node_id} is inactive; activation semantics are not supported")
        if kind != expected:
            raise CompileError(f"Node {node_id} must have kind {expected.name}")

    def children(self, node_id, kinds=None):
        edges = self.edges[node_id]
        if len({position for _, _, position in edges}) != len(edges):
            raise CompileError(f"Node {node_id} has tied edge positions")
        if kinds is not None and [kind for _, kind, _ in edges] != list(kinds):
            raise CompileError(f"Node {node_id} has an unsupported edge shape")
        return [target for target, _, _ in edges]

    def leaf(self, node_id, kind):
        self.node(node_id, kind)
        self.children(node_id, ())

    def typed_definition(self, node_id, kind):
        self.node(node_id, kind)
        type_id, = self.children(node_id, (REFERENCE,))
        if type_id != BUILTINS["int64_type"]:
            raise CompileError(f"Node {node_id} must use the built-in int64 type")
        self.leaf(type_id, K.BUILTIN_TYPE)

    def prototype(self, node_id, returns, arguments):
        self.node(node_id, K.FUNCTION_PROTOTYPE)
        return_list, argument_list = self.children(node_id, (CONTAINMENT, CONTAINMENT))
        self.node(return_list, K.RETURN_DEFINITIONS_LIST)
        self.node(argument_list, K.ARGUMENT_DEFINITIONS_LIST)
        return_ids = self.children(return_list)
        argument_ids = self.children(argument_list)
        self.children(return_list, (CONTAINMENT,) * len(return_ids))
        self.children(argument_list, (CONTAINMENT,) * len(argument_ids))
        if len(return_ids) != returns or len(argument_ids) != arguments:
            raise CompileError(f"Prototype {node_id} has an unsupported signature")
        for child in return_ids:
            self.typed_definition(child, K.RETURN_DEFINITION)
        for child in argument_ids:
            self.typed_definition(child, K.ARGUMENT_DEFINITION)
        return argument_ids

    def arguments(self, list_id, definitions, depth):
        self.node(list_id, K.ARGUMENT_LIST)
        args = self.children(list_id)
        self.children(list_id, (CONTAINMENT,) * len(args))
        if len(args) != len(definitions):
            raise CompileError(f"Argument list {list_id} has an incorrect argument count")
        values = []
        for argument_id, definition in zip(args, definitions):
            self.node(argument_id, K.ARGUMENT)
            definition_id, expression_id = self.children(argument_id, (REFERENCE, CONTAINMENT))
            if definition_id != definition:
                raise CompileError(f"Argument {argument_id} references the wrong definition")
            values.append(self.expression(expression_id, depth + 1))
        return values

    def expression(self, node_id, depth=0):
        if depth > 100:
            raise CompileError("Expression nesting exceeds the prototype limit of 100")
        kind = self.nodes[node_id][0]
        if kind == K.INTEGER_CONSTANT:
            self.leaf(node_id, K.INTEGER_CONSTANT)
            if node_id not in self.constants:
                raise CompileError(f"Integer constant {node_id} has no value")
            value = self.constants[node_id]
            if value == -(2**63):
                return "INT64_MIN"
            if value < 0:
                return f"(-INT64_C({-value}))"
            return f"INT64_C({value})"
        self.node(node_id, K.FUNCTION_CALL)
        function_id, argument_list = self.children(node_id, (REFERENCE, CONTAINMENT))
        if function_id != BUILTINS["add_int64"]:
            raise CompileError(f"Call {node_id} is not the supported int64 Add")
        self.leaf(function_id, K.BUILTIN_FUNCTION)
        definitions = [BUILTINS["add_left_argument"], BUILTINS["add_right_argument"]]
        for definition in definitions:
            self.typed_definition(definition, K.ARGUMENT_DEFINITION)
        left, right = self.arguments(argument_list, definitions, depth)
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        self.uses_add = True
        self.lines.extend([
            f"    int64_t {temporary};",
            f"    if (gubid_add({left}, {right}, &{temporary})) {{",
            '        fputs("GUBID error: int64 overflow\\n", stderr);',
            "        return 1;",
            "    }",
        ])
        return temporary

    def compile(self):
        self.node(self.entry, K.FUNCTION_DEFINITION)
        prototype, block, ghost = self.children(
            self.entry, (CONTAINMENT, CONTAINMENT, CONTAINMENT)
        )
        self.prototype(prototype, 1, 0)
        self.node(ghost, K.GHOST_FUNCTION)
        ghost_prototype, = self.children(ghost, (CONTAINMENT,))
        ghost_arguments = self.prototype(ghost_prototype, 0, 1)
        if ghost_arguments[0] <= RESERVED_NODE_ID_MAX:
            raise CompileError("The return ghost must have its own argument definition")
        self.node(block, K.BLOCK)
        return_call, = self.children(block, (CONTAINMENT,))
        self.node(return_call, K.FUNCTION_CALL)
        function_id, argument_list = self.children(return_call, (REFERENCE, CONTAINMENT))
        if function_id != ghost:
            raise CompileError(f"Block {block} must call its function's return ghost")
        result, = self.arguments(argument_list, ghost_arguments, 0)
        helper = ""
        if self.uses_add:
            helper = """
static int gubid_add(int64_t a, int64_t b, int64_t *result) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;
    *result = a + b;
    return 0;
}
"""
        statements = "\n".join(self.lines)
        if statements:
            statements += "\n"
        return (
            "#include <stdint.h>\n#include <inttypes.h>\n#include <stdio.h>\n"
            + helper + "\nint main(void) {\n"
            + statements
            + f'    printf("%" PRId64 "\\n", (int64_t)({result}));\n'
            + "    return 0;\n}\n"
        )


def compile_c(path):
    """Compile one consistent database snapshot to portable C source."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        return _Compiler(connection).compile()
