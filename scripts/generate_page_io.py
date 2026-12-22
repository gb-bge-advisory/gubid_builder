"""Generate the experimental GUBID-authored fixed-page I/O library."""

import json

from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


PAGE_SIZE = 4096


class Graph:
    def __init__(self):
        self.next_id = RESERVED_NODE_ID_MAX + 1
        self.nodes, self.edges, self.constants, self.exports, self.imports = [], [], [], [], []
        for name in ("int64_type", "bytes_type"):
            self.node(K.BUILTIN_TYPE, node_id=BUILTINS[name])
        for name in ("bounds_exception", "binary_format_exception"):
            self.node(K.EXCEPTION_TYPE, node_id=BUILTINS[name])
        for name in ("multiply", "divide", "remainder", "equal"):
            self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS[f"{name}_int64"])
            for side in ("left", "right"):
                definition = BUILTINS[f"{name}_{side}_argument"]
                self.node(K.ARGUMENT_DEFINITION, node_id=definition)
                self.edge(definition, BUILTINS["int64_type"], 2, 0)
        self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["if_then_else"])
        for name in ("if_condition_argument", "if_then_argument", "if_else_argument"):
            self.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
        self.native = {}
        for library, external, parameters, result in (
            (3, 3, ("bytes",), "int64"),
            (6, 3, ("int64", "int64", "int64"), "bytes"),
            (6, 4, ("int64", "int64", "bytes"), "int64"),
            (6, 5, ("int64",), "int64"),
        ):
            function = self.node(K.EXTERNAL_FUNCTION, f"Call standard function {library}:{external}.")
            prototype, arguments = self.prototype(parameters, result)
            self.edge(function, prototype, 1, 0)
            self.imports.append({"local_node_id": function, "library_id": library,
                                 "external_id": external, "source": 1, "bundle_version": 6})
            self.native[(library, external)] = function, arguments

    def node(self, kind, intention="", node_id=None):
        if node_id is None:
            node_id = self.next_id
            self.next_id += 1
        self.nodes.append({"id": node_id, "kind": int(kind), "intention": intention, "activated": 1})
        return node_id

    def edge(self, source, target, kind, position):
        self.edges.append({"id": len(self.edges) + 1, "source_id": source, "target_id": target,
                           "kind": kind, "position": position})

    def prototype(self, parameters, result):
        prototype = self.node(K.FUNCTION_PROTOTYPE)
        returns, arguments = self.node(K.RETURN_DEFINITIONS_LIST), self.node(K.ARGUMENT_DEFINITIONS_LIST)
        self.edge(prototype, returns, 1, 0)
        self.edge(prototype, arguments, 1, 1)
        if result is not None:
            definition = self.node(K.RETURN_DEFINITION)
            self.edge(returns, definition, 1, 0)
            self.edge(definition, BUILTINS[f"{result}_type"], 2, 0)
        definitions = []
        for position, parameter in enumerate(parameters):
            definition = self.node(K.ARGUMENT_DEFINITION)
            self.edge(arguments, definition, 1, position)
            self.edge(definition, BUILTINS[f"{parameter}_type"], 2, 0)
            definitions.append(definition)
        return prototype, definitions

    def constant(self, value):
        node = self.node(K.INTEGER_CONSTANT)
        self.constants.append({"node_id": node, "value": value})
        return node

    def argument_value(self, definition):
        node = self.node(K.ARGUMENT_VALUE)
        self.edge(node, definition, 2, 0)
        return node

    def local_value(self, variable):
        node = self.node(K.VARIABLE_VALUE)
        self.edge(node, variable, 2, 0)
        return node

    def call(self, function, definitions, values):
        assert len(definitions) == len(values)
        node, arguments = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST)
        self.edge(node, function, 2, 0)
        self.edge(node, arguments, 1, 1)
        for position, (definition, value) in enumerate(zip(definitions, values)):
            argument = self.node(K.ARGUMENT)
            self.edge(arguments, argument, 1, position)
            self.edge(argument, definition, 2, 0)
            self.edge(argument, value, 1, 1)
        return node

    def native_call(self, library, external, *values):
        function, definitions = self.native[(library, external)]
        return self.call(function, definitions, values)

    def binary(self, operation, left, right):
        return self.call(BUILTINS[f"{operation}_int64"],
                         (BUILTINS[f"{operation}_left_argument"], BUILTINS[f"{operation}_right_argument"]),
                         (left, right))

    def declare(self, block, position, expression, intention):
        variable = self.node(K.VARIABLE, intention)
        declaration = self.node(K.VARIABLE_DEFINITION)
        self.edge(variable, BUILTINS["int64_type"], 2, 0)
        self.edge(declaration, variable, 1, 0)
        self.edge(declaration, expression, 1, 1)
        self.edge(block, declaration, 1, position)
        return variable

    def assign(self, variable, expression):
        node = self.node(K.VARIABLE_ASSIGNMENT)
        self.edge(node, variable, 2, 0)
        self.edge(node, expression, 1, 1)
        return node

    def fail(self, exception):
        node = self.node(K.THROW)
        self.edge(node, BUILTINS[exception], 2, 0)
        self.edge(node, BUILTINS["int64_type"], 2, 1)
        return node

    def branch(self, condition, then, otherwise):
        return self.call(BUILTINS["if_then_else"],
                         tuple(BUILTINS[name] for name in (
                             "if_condition_argument", "if_then_argument", "if_else_argument")),
                         (condition, then, otherwise))

    def function(self, external, parameters, result, intention, body):
        function = self.node(K.FUNCTION_DEFINITION, intention)
        prototype, arguments = self.prototype(parameters, result)
        block = self.node(K.BLOCK, intention)
        ghost = self.node(K.GHOST_FUNCTION, "Return the completed operation's result.")
        ghost_proto, ghost_args = self.prototype((result,), None)
        self.edge(function, prototype, 1, 0)
        self.edge(function, block, 1, 1)
        self.edge(function, ghost, 1, 2)
        self.edge(ghost, ghost_proto, 1, 0)
        expression, position = body(block, arguments)
        self.edge(block, self.call(ghost, ghost_args, (expression,)), 1, position)
        self.exports.append({"node_id": function, "external_id": external})

    def document(self):
        return {
            "format": "gubid-code-database", "format_version": 1, "schema_version": 6,
            "metadata": [{"singleton": 1, "entry_function_id": None,
                          "language_version": 7, "library_id": 9}],
            "public_functions": self.exports, "raw_nodes": self.nodes, "edges": self.edges,
            "integer_constants": self.constants, "text_constants": [], "library_imports": self.imports,
        }


def build():
    graph = Graph()

    def value(arguments, position):
        return graph.argument_value(arguments[position])

    def offset(arguments):
        return graph.binary("multiply", value(arguments, 1), graph.constant(PAGE_SIZE))

    graph.function(1, (), "int64", "Return the experimental page size.",
                   lambda block, args: (graph.constant(PAGE_SIZE), 0))
    graph.function(2, ("int64", "int64"), "bytes",
                   "Read exactly one page at a checked page index.",
                   lambda block, args: (graph.native_call(6, 3, value(args, 0), offset(args),
                                                          graph.constant(PAGE_SIZE)), 0))

    def write(block, args):
        result = graph.declare(block, 0, graph.constant(0), "Retain the write result.")
        then, otherwise = graph.node(K.BLOCK), graph.node(K.BLOCK)
        written = graph.native_call(6, 4, value(args, 0), offset(args), value(args, 2))
        graph.edge(then, graph.assign(result, written), 1, 0)
        graph.edge(otherwise, graph.assign(result, graph.fail("bounds_exception")), 1, 0)
        length = graph.native_call(3, 3, value(args, 2))
        condition = graph.binary("equal", length, graph.constant(PAGE_SIZE))
        graph.edge(block, graph.branch(condition, then, otherwise), 1, 1)
        return graph.local_value(result), 2

    graph.function(3, ("int64", "int64", "bytes"), "int64",
                   "Write exactly one complete page at a checked page index.", write)

    def count(block, args):
        size = graph.declare(block, 0, graph.native_call(6, 5, value(args, 0)),
                             "Measure the file before checking page alignment.")
        result = graph.declare(block, 1, graph.constant(0), "Retain the validated page count.")
        then, otherwise = graph.node(K.BLOCK), graph.node(K.BLOCK)
        quotient = graph.binary("divide", graph.local_value(size), graph.constant(PAGE_SIZE))
        graph.edge(then, graph.assign(result, quotient), 1, 0)
        graph.edge(otherwise, graph.assign(result, graph.fail("binary_format_exception")), 1, 0)
        remainder = graph.binary("remainder", graph.local_value(size), graph.constant(PAGE_SIZE))
        condition = graph.binary("equal", remainder, graph.constant(0))
        graph.edge(block, graph.branch(condition, then, otherwise), 1, 2)
        return graph.local_value(result), 3

    graph.function(4, ("int64",), "int64",
                   "Count complete pages, rejecting a file with a partial page.", count)
    return graph.document()


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, ensure_ascii=False))
