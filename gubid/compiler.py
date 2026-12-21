"""Validate a narrow GUBID integer subset and emit portable C99."""

from collections import defaultdict
from contextlib import closing
import sqlite3

from .database import CONTAINMENT, REFERENCE, _check_version, _uri, _validate_connection
from .spec import BUILTINS, NodeKind as K, REGISTRY, RESERVED_NODE_ID_MAX


class CompileError(ValueError):
    """A program cannot be compiled by the supported subset."""


class _Compiler:
    def __init__(self, connection, profile="executable"):
        issues = _validate_connection(connection, profile)
        if issues:
            raise CompileError("; ".join(issues))
        self.exports = list(connection.execute(
            "SELECT node_id, external_id FROM public_functions ORDER BY node_id"
        ))
        self.imports = {
            node: (library_id, external_id, source, bundle_version)
            for node, library_id, external_id, source, bundle_version in connection.execute(
                "SELECT local_node_id, library_id, external_id, source, bundle_version "
                "FROM library_imports"
            )
        }
        if profile == "executable" and self.exports:
            raise CompileError("Exported functions are not supported by the C backend")
        if profile == "library" and self.imports:
            raise CompileError("Libraries depending on other libraries are not yet supported")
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
        self.entry, self.language_version, self.library_id = connection.execute(
            "SELECT entry_function_id, language_version, library_id "
            "FROM metadata WHERE singleton = 1"
        ).fetchone()
        if self.language_version not in (1, REGISTRY["language_version"]):
            raise CompileError(f"Unsupported language registry version: {self.language_version}")
        if self.imports and self.language_version < 2:
            raise CompileError("External functions require language registry version 2")
        for node_id in self.imports:
            if self.nodes[node_id][0] != K.EXTERNAL_FUNCTION:
                raise CompileError(f"Library binding {node_id} is not an external-function node")
        self.imports_used = set()
        self.lines = []
        self.next_temp = 0
        self.uses_add = False
        self.functions = {}
        self.compiling = set()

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
        if function_id == BUILTINS["add_int64"]:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            definitions = [BUILTINS["add_left_argument"], BUILTINS["add_right_argument"]]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
            left, right = self.arguments(argument_list, definitions, depth)
            self.uses_add = True
            call = f"gubid_add({left}, {right}, &{{}})"
        elif self.nodes[function_id][0] == K.EXTERNAL_FUNCTION:
            if self.language_version < 2:
                raise CompileError("External functions require language registry version 2")
            self.leaf(function_id, K.EXTERNAL_FUNCTION)
            if function_id not in self.imports:
                raise CompileError(f"External function {function_id} has no library binding")
            library_id, external_id, source, bundle_version = self.imports[function_id]
            self.imports_used.add((library_id, external_id, source, bundle_version))
            self.arguments(argument_list, [], depth)
            call = f"gubid_lib_{library_id}_fn_{external_id}(&{{}})"
        else:
            self.function(function_id)
            self.arguments(argument_list, [], depth)
            call = f"gubid_fn_{function_id}(&{{}})"
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        self.lines.extend([
            f"    int64_t {temporary};",
            f"    if ({call.format(temporary)}) return 1;",
        ])
        return temporary

    def function(self, function_id):
        if function_id in self.functions:
            return
        if function_id in self.compiling:
            raise CompileError(f"Recursive function call involving node {function_id} is unsupported")
        if len(self.compiling) >= 100:
            raise CompileError("Function call nesting exceeds the prototype limit of 100")
        self.node(function_id, K.FUNCTION_DEFINITION)
        self.compiling.add(function_id)
        prototype, block, ghost = self.children(
            function_id, (CONTAINMENT, CONTAINMENT, CONTAINMENT)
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
        target_id, argument_list = self.children(return_call, (REFERENCE, CONTAINMENT))
        if target_id != ghost:
            raise CompileError(f"Block {block} must call its function's return ghost")
        saved_lines, self.lines = self.lines, []
        result, = self.arguments(argument_list, ghost_arguments, 0)
        statements = "\n".join(self.lines)
        self.lines = saved_lines
        if statements:
            statements += "\n"
        self.functions[function_id] = (
            f"static int gubid_fn_{function_id}(int64_t *result) {{\n"
            + statements
            + f"    *result = {result};\n"
            + "    return 0;\n}\n"
        )
        self.compiling.remove(function_id)

    def render(self):
        helper = ""
        if self.uses_add:
            helper = """
static int gubid_add(int64_t a, int64_t b, int64_t *result) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;
    *result = a + b;
    return 0;
}
"""
        prototypes = "".join(
            f"static int gubid_fn_{node_id}(int64_t *result);\n"
            for node_id in sorted(self.functions)
        )
        external_prototypes = "".join(
            f"extern int gubid_lib_{library_id}_fn_{external_id}(int64_t *result);\n"
            for library_id, external_id in sorted({
                (library_id, external_id) for library_id, external_id, _, _ in self.imports_used
            })
        )
        functions = "\n".join(self.functions[node_id] for node_id in sorted(self.functions))
        return (
            "#include <stdint.h>\n#include <inttypes.h>\n#include <stdio.h>\n"
            + helper + "\n" + external_prototypes + prototypes + "\n" + functions
        )

    def compile(self):
        self.function(self.entry)
        return (
            self.render() + "\nint main(void) {\n"
            + "    int64_t result;\n"
            + f"    if (gubid_fn_{self.entry}(&result)) {{\n"
            + '        fputs("GUBID error: int64 overflow\\n", stderr);\n'
            + "        return 1;\n"
            + "    }\n"
            + '    printf("%" PRId64 "\\n", result);\n'
            + "    return 0;\n}\n"
        )

    def compile_library(self):
        if self.library_id is None:
            raise CompileError("Library ID is required")
        if not self.exports:
            raise CompileError("At least one public function is required")
        for node_id, external_id in self.exports:
            if external_id is None:
                raise CompileError(f"Public function {node_id} has no external ID")
            self.function(node_id)
        wrappers = "".join(
            f"\nint gubid_lib_{self.library_id}_fn_{external_id}(int64_t *result) {{\n"
            f"    return gubid_fn_{node_id}(result);\n}}\n"
            for node_id, external_id in self.exports
        )
        return self.render() + wrappers


def compile_c(path):
    """Compile one consistent database snapshot to portable C source."""
    return compile_executable(path)[0]


def compile_executable(path):
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        compiler = _Compiler(connection)
        source = compiler.compile()
        return source, sorted(compiler.imports_used)


def compile_library(path):
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        compiler = _Compiler(connection, "library")
        source = compiler.compile_library()
        return source, compiler.library_id, sorted(external_id for _, external_id in compiler.exports)
