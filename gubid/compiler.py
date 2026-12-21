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
        self.text_constants = dict(connection.execute("SELECT node_id, value FROM text_constants"))
        self.entry, self.language_version, self.library_id = connection.execute(
            "SELECT entry_function_id, language_version, library_id "
            "FROM metadata WHERE singleton = 1"
        ).fetchone()
        if self.language_version not in (1, 2, 3, REGISTRY["language_version"]):
            raise CompileError(f"Unsupported language registry version: {self.language_version}")
        if self.imports and self.language_version < 2:
            raise CompileError("External functions require language registry version 2")
        for node_id in self.imports:
            if self.nodes[node_id][0] != K.EXTERNAL_FUNCTION:
                raise CompileError(f"Library binding {node_id} is not an external-function node")
        self.imports_used = set()
        self.external_signatures = {}
        self.uses_io = False
        self.uses_bytes = False
        self.uses_binary_file = False
        self.lines = []
        self.next_temp = 0
        self.uses_add = False
        self.functions = {}
        self.signatures = {}
        self.return_types = {}
        self.definition_types = {}
        self.prototype_returns = {}
        self.parameters = {}
        self.compiling = set()
        self.profile = profile
        self.error_label = None
        self.exception_parents = {
            BUILTINS[child]: BUILTINS[parent] if parent else 0
            for child, parent in REGISTRY["exception_parents"].items()
        }
        self.uses_catch = False

    def node(self, node_id, expected):
        kind, active = self.nodes[node_id]
        if self.language_version < 4 and node_id in {
            BUILTINS["bytes_type"], BUILTINS["bounds_exception"],
            BUILTINS["binary_format_exception"], BUILTINS["numeric_range_exception"],
        }:
            raise CompileError("Byte types and errors require language registry version 4")
        builtin_kinds = {
            BUILTINS["int64_type"]: K.BUILTIN_TYPE,
            BUILTINS["add_int64"]: K.BUILTIN_FUNCTION,
            BUILTINS["add_left_argument"]: K.ARGUMENT_DEFINITION,
            BUILTINS["add_right_argument"]: K.ARGUMENT_DEFINITION,
            BUILTINS["text_type"]: K.BUILTIN_TYPE,
            BUILTINS["bytes_type"]: K.BUILTIN_TYPE,
        }
        builtin_kinds.update({node_id: K.EXCEPTION_TYPE for node_id in self.exception_parents
                              if node_id <= RESERVED_NODE_ID_MAX})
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
        if type_id not in (BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"]):
            raise CompileError(f"Node {node_id} has an unsupported type")
        if type_id == BUILTINS["bytes_type"] and self.language_version < 4:
            raise CompileError("Byte values require language registry version 4")
        if type_id == BUILTINS["text_type"] and self.language_version < 3:
            raise CompileError("Text values require language registry version 3")
        self.leaf(type_id, K.BUILTIN_TYPE)
        self.definition_types[node_id] = type_id

    def prototype(self, node_id, returns, arguments):
        self.node(node_id, K.FUNCTION_PROTOTYPE)
        return_list, argument_list = self.children(node_id, (CONTAINMENT, CONTAINMENT))
        self.node(return_list, K.RETURN_DEFINITIONS_LIST)
        self.node(argument_list, K.ARGUMENT_DEFINITIONS_LIST)
        return_ids = self.children(return_list)
        argument_ids = self.children(argument_list)
        self.children(return_list, (CONTAINMENT,) * len(return_ids))
        self.children(argument_list, (CONTAINMENT,) * len(argument_ids))
        if len(return_ids) != returns or (arguments is not None and len(argument_ids) != arguments):
            raise CompileError(f"Prototype {node_id} has an unsupported signature")
        for child in return_ids:
            self.typed_definition(child, K.RETURN_DEFINITION)
        for child in argument_ids:
            self.typed_definition(child, K.ARGUMENT_DEFINITION)
        self.prototype_returns[node_id] = [self.definition_types[child] for child in return_ids]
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
            value, actual_type = self.expression(expression_id, depth + 1)
            if actual_type != self.definition_types[definition]:
                raise CompileError(f"Argument {argument_id} has an incompatible type")
            values.append(value)
        return values

    def expression(self, node_id, depth=0):
        if depth > 100:
            raise CompileError("Expression nesting exceeds the prototype limit of 100")
        kind = self.nodes[node_id][0]
        if kind in (K.THROW, K.TRY_CATCH_FINALLY):
            if self.profile == "library":
                raise CompileError("Typed exceptions in exported libraries are not yet supported")
            if self.language_version < 3:
                raise CompileError("Typed exceptions require language registry version 3")
            if kind == K.THROW:
                self.node(node_id, K.THROW)
                exception_type, result_type = self.children(node_id, (REFERENCE, REFERENCE))
                self.exception_type(exception_type)
                if result_type not in (BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"]):
                    raise CompileError("Throw expression has an unsupported result type")
                self.leaf(result_type, K.BUILTIN_TYPE)
                self.lines.append(f"    gubid_error = INT64_C({exception_type}); goto {self.error_label};")
                return ("INT64_C(0)" if result_type == BUILTINS["int64_type"]
                        else f"(({self.c_type(result_type)}){{NULL, 0}})"), result_type
            return self.try_expression(node_id, depth)
        if kind == K.ARGUMENT_VALUE:
            if self.language_version < 3:
                raise CompileError("Argument values require language registry version 3")
            self.node(node_id, K.ARGUMENT_VALUE)
            definition, = self.children(node_id, (REFERENCE,))
            if definition not in self.parameters:
                raise CompileError(f"Argument value {node_id} references an out-of-scope definition")
            return self.parameters[definition], self.definition_types[definition]
        if kind == K.INTEGER_CONSTANT:
            self.leaf(node_id, K.INTEGER_CONSTANT)
            if node_id not in self.constants:
                raise CompileError(f"Integer constant {node_id} has no value")
            value = self.constants[node_id]
            if value == -(2**63):
                return "INT64_MIN", BUILTINS["int64_type"]
            if value < 0:
                return f"(-INT64_C({-value}))", BUILTINS["int64_type"]
            return f"INT64_C({value})", BUILTINS["int64_type"]
        if kind == K.TEXT_CONSTANT:
            if self.language_version < 3:
                raise CompileError("Text values require language registry version 3")
            self.leaf(node_id, K.TEXT_CONSTANT)
            if node_id not in self.text_constants:
                raise CompileError(f"Text constant {node_id} has no value")
            try:
                data = self.text_constants[node_id].encode("utf-8")
            except UnicodeEncodeError as error:
                raise CompileError(f"Text constant {node_id} is not valid Unicode") from error
            encoded = "".join(f"\\{byte:03o}" for byte in data)
            return f'((gubid_text){{(const unsigned char *)"{encoded}", {len(data)}}})', BUILTINS["text_type"]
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
            result_type = BUILTINS["int64_type"]
        elif self.nodes[function_id][0] == K.EXTERNAL_FUNCTION:
            if self.language_version < 2:
                raise CompileError("External functions require language registry version 2")
            if function_id not in self.imports:
                raise CompileError(f"External function {function_id} has no library binding")
            library_id, external_id, source, bundle_version = self.imports[function_id]
            self.imports_used.add((library_id, external_id, source, bundle_version))
            entry = None
            if source == 1:
                from .stdlib import catalog
                entry = next((item for item in catalog(bundle_version)["libraries"]
                              if item["library_id"] == library_id), None)
                if entry is None:
                    raise CompileError(f"Unknown standard library {library_id}")
            if entry is not None and entry.get("abi") in (
                "gubid-text-io-v1", "gubid-bytes-v1", "gubid-binary-file-v1"
            ):
                function = next((item for item in entry["functions"]
                                 if item["external_id"] == external_id), None)
                if function is None:
                    raise CompileError(f"Unknown standard function {library_id}:{external_id}")
                self.node(function_id, K.EXTERNAL_FUNCTION)
                prototype, = self.children(function_id, (CONTAINMENT,))
                definitions = self.prototype(prototype, 1, None)
                types = {"int64": BUILTINS["int64_type"], "text": BUILTINS["text_type"],
                         "bytes": BUILTINS["bytes_type"]}
                expected = [types[item] for item in function["parameters"]]
                result_type = types[function["result"]]
                if (len(set(definitions)) != len(definitions)
                        or [self.definition_types[item] for item in definitions] != expected
                        or self.prototype_returns[prototype] != [result_type]):
                    raise CompileError(f"External function {function_id} has an incompatible signature")
                values = self.arguments(argument_list, definitions, depth)
                prefix = ", ".join(values)
                call = f"gubid_lib_{library_id}_fn_{external_id}({prefix}{', ' if prefix else ''}&{{}})"
                self.external_signatures[(library_id, external_id)] = (expected, result_type)
                self.uses_io |= entry["abi"] == "gubid-text-io-v1"
                self.uses_bytes |= entry["abi"] == "gubid-bytes-v1"
                self.uses_binary_file |= entry["abi"] == "gubid-binary-file-v1"
            else:
                self.leaf(function_id, K.EXTERNAL_FUNCTION)
                self.arguments(argument_list, [], depth)
                call = f"gubid_lib_{library_id}_fn_{external_id}(&{{}})"
                result_type = BUILTINS["int64_type"]
        else:
            self.function(function_id)
            values = self.arguments(argument_list, self.signatures[function_id], depth)
            prefix = ", ".join(values)
            call = f"gubid_fn_{function_id}({prefix}{', ' if prefix else ''}&{{}})"
            result_type = self.return_types[function_id]
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        self.lines.extend([
            f"    {self.c_type(result_type)} {temporary};",
            f"    if ((gubid_error = {call.replace('{}', temporary)})) goto {self.error_label};",
        ])
        return temporary, result_type

    @staticmethod
    def c_type(type_id):
        return {BUILTINS["int64_type"]: "int64_t", BUILTINS["text_type"]: "gubid_text",
                BUILTINS["bytes_type"]: "gubid_bytes"}[type_id]

    def exception_type(self, node_id, seen=None):
        seen = set() if seen is None else seen
        if node_id in seen:
            raise CompileError("Cyclic exception type hierarchy")
        self.node(node_id, K.EXCEPTION_TYPE)
        if node_id <= RESERVED_NODE_ID_MAX:
            self.children(node_id, ())
            return
        seen.add(node_id)
        children = self.children(node_id)
        self.children(node_id, (REFERENCE,) * len(children))
        if len(children) > 1:
            raise CompileError("Exception types support at most one parent")
        parent = children[0] if children else BUILTINS["exception"]
        if parent <= RESERVED_NODE_ID_MAX and parent in self.exception_parents:
            if parent in self.nodes:
                self.exception_type(parent, seen)
        else:
            self.exception_type(parent, seen)
        self.exception_parents[node_id] = parent
        seen.remove(node_id)

    def try_expression(self, node_id, depth):
        self.node(node_id, K.TRY_CATCH_FINALLY)
        body, catches, final = self.children(node_id, (CONTAINMENT, CONTAINMENT, CONTAINMENT))
        self.node(catches, K.CATCH_LIST)
        clauses = self.children(catches)
        self.children(catches, (CONTAINMENT,) * len(clauses))
        if not clauses:
            raise CompileError("Try requires at least one catch clause")
        number = self.next_temp
        self.next_temp += 1
        result = f"v{number}"
        handler_label, final_label, after_label = (
            f"catch_{number}", f"finally_{number}", f"after_finally_{number}"
        )
        previous_label = self.error_label
        self.error_label = handler_label
        insertion = len(self.lines)
        value, result_type = self.expression(body, depth + 1)
        initial = "0" if result_type == BUILTINS["int64_type"] else "{NULL, 0}"
        self.lines.insert(insertion, (
            f"    {self.c_type(result_type)} {result} = {initial}; "
            f"if (0) goto {handler_label}; if (0) goto {after_label};"
        ))
        self.lines.extend([f"    {result} = {value};", f"    goto {final_label};",
                           f"    {handler_label}: ;"])
        self.uses_catch = True
        for clause in clauses:
            self.node(clause, K.CATCH)
            caught, handler = self.children(clause, (REFERENCE, CONTAINMENT))
            self.exception_type(caught)
            self.lines.extend([f"    if (gubid_is_a(gubid_error, INT64_C({caught}))) {{",
                               "    gubid_error = 0;"])
            self.error_label = final_label
            value, actual_type = self.expression(handler, depth + 1)
            if actual_type != result_type:
                raise CompileError("Catch result type does not match try expression")
            self.lines.extend([f"    {result} = {value};", f"    goto {final_label};", "    }"])
        self.lines.extend([f"    {final_label}: ;",
                           f"    int64_t previous_{number} = gubid_error;",
                           "    gubid_error = 0;"])
        self.error_label = after_label
        value, _ = self.expression(final, depth + 1)
        self.lines.extend([f"    (void)({value});", f"    {after_label}: ;",
                           f"    if (!gubid_error) gubid_error = previous_{number};",
                           f"    if (gubid_error) goto {previous_label};"])
        self.error_label = previous_label
        return result, result_type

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
        definitions = self.prototype(prototype, 1, None)
        return_type, = self.prototype_returns[prototype]
        self.return_types[function_id] = return_type
        if len(set(definitions)) != len(definitions):
            raise CompileError(f"Prototype {prototype} has duplicate argument definitions")
        if definitions and self.language_version < 3:
            raise CompileError("Function arguments require language registry version 3")
        self.signatures[function_id] = definitions
        self.node(ghost, K.GHOST_FUNCTION)
        ghost_prototype, = self.children(ghost, (CONTAINMENT,))
        ghost_arguments = self.prototype(ghost_prototype, 0, 1)
        if self.definition_types[ghost_arguments[0]] != return_type:
            raise CompileError("Return ghost argument does not match the function result")
        if ghost_arguments[0] <= RESERVED_NODE_ID_MAX:
            raise CompileError("The return ghost must have its own argument definition")
        self.node(block, K.BLOCK)
        return_call, = self.children(block, (CONTAINMENT,))
        self.node(return_call, K.FUNCTION_CALL)
        target_id, argument_list = self.children(return_call, (REFERENCE, CONTAINMENT))
        if target_id != ghost:
            raise CompileError(f"Block {block} must call its function's return ghost")
        saved_lines, self.lines = self.lines, []
        saved_error_label, self.error_label = self.error_label, f"function_error_{function_id}"
        saved_parameters, self.parameters = self.parameters, {
            definition: f"p{index}" for index, definition in enumerate(definitions)
        }
        result, = self.arguments(argument_list, ghost_arguments, 0)
        statements = "\n".join(self.lines)
        self.lines = saved_lines
        self.parameters = saved_parameters
        function_error, self.error_label = self.error_label, saved_error_label
        if statements:
            statements += "\n"
        params = "".join(
            f"{self.c_type(self.definition_types[definition])} p{index}, "
            for index, definition in enumerate(definitions)
        )
        self.functions[function_id] = (
            f"static int64_t gubid_fn_{function_id}({params}{self.c_type(return_type)} *result) {{\n"
            + f"    int64_t gubid_error = 0; if (0) goto {function_error};\n"
            + "".join(f"    (void)p{index};\n" for index in range(len(definitions)))
            + statements
            + f"    *result = {result};\n"
            + f"    return 0;\n    {function_error}: return gubid_error;\n}}\n"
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
            f"static int64_t gubid_fn_{node_id}("
            + "".join(
                f"{self.c_type(self.definition_types[definition])} p{index}, "
                for index, definition in enumerate(self.signatures[node_id])
            )
            + f"{self.c_type(self.return_types[node_id])} *result);\n"
            for node_id in sorted(self.functions)
        )
        external_prototypes = ""
        for library_id, external_id in sorted({
            (library_id, external_id) for library_id, external_id, _, _ in self.imports_used
        }):
            signature = self.external_signatures.get((library_id, external_id))
            if signature:
                arguments, result_type = signature
                params = "".join(f"{self.c_type(item)}, " for item in arguments)
                external_prototypes += (
                    f"extern int64_t gubid_lib_{library_id}_fn_{external_id}"
                    f"({params}{self.c_type(result_type)} *result);\n"
                )
            else:
                external_prototypes += (
                    f"extern int gubid_lib_{library_id}_fn_{external_id}(int64_t *result);\n"
                )
        if self.uses_io:
            external_prototypes += "extern void gubid_io_cleanup(void);\n"
        if self.uses_bytes:
            external_prototypes += "extern void gubid_bytes_cleanup(void);\n"
        if self.uses_binary_file:
            external_prototypes += "extern void gubid_binary_file_cleanup(void);\n"
        functions = "\n".join(self.functions[node_id] for node_id in sorted(self.functions))
        matcher = ""
        if self.uses_catch:
            parents = "".join(
                f"        case INT64_C({child}): value = INT64_C({parent}); break;\n"
                for child, parent in sorted(self.exception_parents.items())
            )
            matcher = (
                "static int gubid_is_a(int64_t value, int64_t expected) {\n"
                f"    if (value == 1) value = INT64_C({BUILTINS['overflow_exception']});\n"
                "    while (value) {\n"
                "        if (value == expected) return 1;\n"
                "        switch (value) {\n" + parents
                + "        default: return 0;\n        }\n    }\n    return 0;\n}\n"
            )
        return (
            "#include <stdint.h>\n#include <stddef.h>\n#include <inttypes.h>\n#include <stdio.h>\n"
            + "typedef struct { const unsigned char *data; size_t length; } gubid_text;\n"
            + "typedef struct { const unsigned char *data; size_t length; } gubid_bytes;\n"
            + helper + matcher + "\n" + external_prototypes + prototypes + "\n" + functions
        )

    def compile(self):
        self.function(self.entry)
        if self.signatures[self.entry] or self.return_types[self.entry] != BUILTINS["int64_type"]:
            raise CompileError("Entry must take no arguments and return int64")
        return (
            self.render() + "\nint main(void) {\n"
            + "    int64_t result;\n"
            + f"    int64_t error = gubid_fn_{self.entry}(&result);\n"
            + "    if (error) {\n"
            + f"        if (error == 1 || error == INT64_C({BUILTINS['overflow_exception']}))\n"
            + '            fputs("GUBID error: int64 overflow\\n", stderr);\n'
            + '        else fprintf(stderr, "GUBID error: exception %" PRId64 "\\n", error);\n'
            + ("        gubid_io_cleanup();\n" if self.uses_io else "")
            + ("        gubid_bytes_cleanup();\n" if self.uses_bytes else "")
            + ("        gubid_binary_file_cleanup();\n" if self.uses_binary_file else "")
            + "        return 1;\n"
            + "    }\n"
            + '    printf("%" PRId64 "\\n", result);\n'
            + ("    gubid_io_cleanup();\n" if self.uses_io else "")
            + ("    gubid_bytes_cleanup();\n" if self.uses_bytes else "")
            + ("    gubid_binary_file_cleanup();\n" if self.uses_binary_file else "")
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
            if self.signatures[node_id] or self.return_types[node_id] != BUILTINS["int64_type"]:
                raise CompileError("Exported function arguments are not supported by the library ABI")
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


def compile_library(path, bundle_version=None):
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        compiler = _Compiler(connection, "library")
        source = compiler.compile_library()
        from .intention import library_document, metadata_source
        source += metadata_source(library_document(
            connection, compiler.library_id, compiler.language_version, compiler.exports,
            bundle_version=bundle_version
        ))
        return source, compiler.library_id, sorted(external_id for _, external_id in compiler.exports)
