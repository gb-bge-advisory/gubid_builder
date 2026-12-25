"""Generate the experimental GUBID-authored fixed-page I/O library."""

import json

from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


PAGE_SIZE = 4096
MAX_PAGES = (2**63 - 1) // PAGE_SIZE


class Graph:
    def __init__(self):
        self.next_id = RESERVED_NODE_ID_MAX + 1
        self.nodes, self.edges, self.constants, self.exports, self.imports = [], [], [], [], []
        for name in ("int64_type", "bytes_type"):
            self.node(K.BUILTIN_TYPE, node_id=BUILTINS[name])
        for name in ("bounds_exception", "binary_format_exception", "numeric_range_exception"):
            self.node(K.EXCEPTION_TYPE, node_id=BUILTINS[name])
        for name in ("add", "subtract", "multiply", "divide", "remainder", "equal", "less"):
            self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS[f"{name}_int64"])
            for side in ("left", "right"):
                definition = BUILTINS[f"{name}_{side}_argument"]
                self.node(K.ARGUMENT_DEFINITION, node_id=definition)
                self.edge(definition, BUILTINS["int64_type"], 2, 0)
        self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["if_then_else"])
        for name in ("if_condition_argument", "if_then_argument", "if_else_argument"):
            self.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
        self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["while_loop"])
        for name in ("while_condition_argument", "while_body_argument",
                     "while_break_argument", "while_continue_argument"):
            self.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])
        self.native = {}
        for library, external, parameters, result in (
            (3, 3, ("bytes",), "int64"),
            (6, 3, ("int64", "int64", "int64"), "bytes"),
            (6, 4, ("int64", "int64", "bytes"), "int64"),
            (6, 5, ("int64",), "int64"),
            (6, 11, ("int64",), "int64"),
            (6, 12, ("int64", "int64"), "int64"),
            (6, 13, ("int64", "int64", "int64"), "int64"),
            (6, 14, ("int64", "int64", "int64", "int64"), "int64"),
            (6, 18, ("int64", "int64", "int64", "int64", "int64"), "int64"),
            (6, 19, ("int64", "int64", "int64", "int64", "int64"), "int64"),
        ):
            function = self.node(K.EXTERNAL_FUNCTION, f"Call standard function {library}:{external}.")
            prototype, arguments = self.prototype(parameters, result)
            self.edge(function, prototype, 1, 0)
            self.imports.append({"local_node_id": function, "library_id": library,
                                 "external_id": external, "source": 1, "bundle_version": 7})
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

    @staticmethod
    def _prototype_intentions(parameters, result, parameter_intentions, result_intention):
        if parameter_intentions is None:
            parameter_intentions = ("",) * len(parameters)
        if (not isinstance(parameter_intentions, (tuple, list)) or len(parameter_intentions) != len(parameters) or
                any(not isinstance(value, str) for value in parameter_intentions) or
                not isinstance(result_intention, str) or (result is None and result_intention)):
            raise ValueError("Invalid prototype intentions")
        return parameter_intentions

    def prototype(self, parameters, result, *, parameter_intentions=None, result_intention=""):
        parameter_intentions = self._prototype_intentions(parameters, result, parameter_intentions, result_intention)
        prototype = self.node(K.FUNCTION_PROTOTYPE)
        returns, arguments = self.node(K.RETURN_DEFINITIONS_LIST), self.node(K.ARGUMENT_DEFINITIONS_LIST)
        self.edge(prototype, returns, 1, 0)
        self.edge(prototype, arguments, 1, 1)
        if result is not None:
            definition = self.node(K.RETURN_DEFINITION, result_intention)
            self.edge(returns, definition, 1, 0)
            self.edge(definition, BUILTINS[f"{result}_type"], 2, 0)
        definitions = []
        for position, parameter in enumerate(parameters):
            definition = self.node(K.ARGUMENT_DEFINITION, parameter_intentions[position])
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

    def call(self, function, definitions, values, *, kind=K.FUNCTION_CALL):
        assert len(definitions) == len(values)
        node, arguments = self.node(kind), self.node(K.ARGUMENT_LIST)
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

    def checked_native_call(self, library, external, *values):
        function, definitions = self.native[(library, external)]
        return self.call(function, definitions, values, kind=K.CHECKED_FUNCTION_CALL)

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

    def loop(self, condition, body):
        ghosts = []
        for _ in range(2):
            ghost = self.node(K.GHOST_FUNCTION)
            prototype, _ = self.prototype((), None)
            self.edge(ghost, prototype, 1, 0)
            ghosts.append(ghost)
        return self.call(BUILTINS["while_loop"],
                         tuple(BUILTINS[name] for name in (
                             "while_condition_argument", "while_body_argument",
                             "while_break_argument", "while_continue_argument")),
                         (condition, body, *ghosts))

    def function(self, external, parameters, result, intention, body, *, parameter_intentions=None,
                 result_intention="", return_argument_intention=""):
        self._prototype_intentions(parameters, result, parameter_intentions, result_intention)
        self._prototype_intentions((result,), None, (return_argument_intention,), "")
        function = self.node(K.FUNCTION_DEFINITION, intention)
        prototype, arguments = self.prototype(parameters, result, parameter_intentions=parameter_intentions,
                                             result_intention=result_intention)
        block = self.node(K.BLOCK, intention)
        ghost = self.node(K.GHOST_FUNCTION, "Return the completed operation's result.")
        ghost_proto, ghost_args = self.prototype((result,), None, parameter_intentions=(return_argument_intention,))
        self.edge(function, prototype, 1, 0)
        self.edge(function, block, 1, 1)
        self.edge(function, ghost, 1, 2)
        self.edge(ghost, ghost_proto, 1, 0)
        expression, position = body(block, arguments)
        self.edge(block, self.call(ghost, ghost_args, (expression,)), 1, position)
        if external is not None:
            self.exports.append({"node_id": function, "external_id": external})
        return function, arguments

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

    count_fn, count_args = graph.function(
        4, ("int64",), "int64", "Count complete pages, rejecting a file with a partial page.", count)

    def transfer(block, args, operation, *, checked=False):
        native_call = graph.checked_native_call if checked else graph.native_call
        result = graph.declare(block, 0, graph.constant(0), "Retain the page transfer result.")
        then, otherwise = graph.node(K.BLOCK), graph.node(K.BLOCK)
        transferred = native_call(6, operation, value(args, 0), offset(args),
                                  value(args, 2), graph.constant(0), graph.constant(PAGE_SIZE))
        graph.edge(then, graph.assign(result, transferred), 1, 0)
        graph.edge(otherwise, graph.assign(result, graph.fail("bounds_exception")), 1, 0)
        length = native_call(6, 11, value(args, 2))
        condition = graph.binary("equal", length, graph.constant(PAGE_SIZE))
        graph.edge(block, graph.branch(condition, then, otherwise), 1, 1)
        return graph.local_value(result), 2

    read_fn, read_args = graph.function(
        5, ("int64", "int64", "int64"), "int64", "Read a complete page into a reusable byte buffer.",
        lambda block, args: transfer(block, args, 18))
    graph.function(6, ("int64", "int64", "int64"), "int64",
                   "Write a complete page from a reusable byte buffer.",
                   lambda block, args: transfer(block, args, 19))

    def checksum(block, args):
        first = graph.declare(block, 0, graph.constant(1), "Track the Adler-32 first sum.")
        second = graph.declare(block, 1, graph.constant(0), "Track the Adler-32 second sum.")
        cursor = graph.declare(block, 2, graph.constant(0), "Scan page data before its checksum trailer.")
        valid, invalid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(first, graph.fail("bounds_exception")), 1, 0)
        condition = graph.binary("equal", graph.native_call(6, 11, value(args, 0)),
                                 graph.constant(PAGE_SIZE))
        graph.edge(block, graph.branch(condition, valid, invalid), 1, 3)
        loop_body = graph.node(K.BLOCK, "Accumulate a non-cryptographic corruption check.")
        current = graph.native_call(6, 12, value(args, 0), graph.local_value(cursor))
        update_first = graph.binary("remainder",
                                   graph.binary("add", graph.local_value(first), current),
                                   graph.constant(65521))
        graph.edge(loop_body, graph.assign(first, update_first), 1, 0)
        update_second = graph.binary("remainder",
                                    graph.binary("add", graph.local_value(second), graph.local_value(first)),
                                    graph.constant(65521))
        graph.edge(loop_body, graph.assign(second, update_second), 1, 1)
        graph.edge(loop_body, graph.assign(cursor,
                                           graph.binary("add", graph.local_value(cursor), graph.constant(1))), 1, 2)
        condition = graph.binary("less", graph.local_value(cursor), graph.constant(PAGE_SIZE - 4))
        graph.edge(block, graph.loop(condition, loop_body), 1, 4)
        return graph.binary("add", graph.binary("multiply", graph.local_value(second),
                                               graph.constant(65536)), graph.local_value(first)), 5

    checksum_fn, checksum_args = graph.function(
        7, ("int64",), "int64",
        "Compute Adler-32 over a page except its last four bytes, for accidental-corruption detection.",
        checksum)

    def checksum_call(args):
        return graph.call(checksum_fn, checksum_args, (value(args, 0),))

    def seal(block, args):
        checksum_value = graph.declare(block, 0, checksum_call(args), "Compute before updating the trailer.")
        for index in range(4):
            part = graph.binary("remainder",
                                graph.binary("divide", graph.local_value(checksum_value),
                                             graph.constant(256 ** index)), graph.constant(256))
            graph.edge(block, graph.native_call(6, 13, value(args, 0),
                                               graph.constant(PAGE_SIZE - 4 + index), part), 1, index + 1)
        return graph.constant(0), 5

    seal_fn, seal_args = graph.function(
        8, ("int64",), "int64",
        "Store the page corruption check in its final four bytes, little-endian.", seal)

    def verify(block, args):
        expected = graph.declare(block, 0, checksum_call(args), "Compute the check over the page payload.")
        actual = graph.declare(block, 1, graph.constant(0), "Decode the stored little-endian check.")
        for index in range(4):
            byte = graph.native_call(6, 12, value(args, 0), graph.constant(PAGE_SIZE - 4 + index))
            part = graph.binary("multiply", byte, graph.constant(256 ** index))
            graph.edge(block, graph.assign(actual, graph.binary("add", graph.local_value(actual), part)),
                       1, index + 2)
        valid, invalid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(actual, graph.fail("binary_format_exception")), 1, 0)
        condition = graph.binary("equal", graph.local_value(expected), graph.local_value(actual))
        graph.edge(block, graph.branch(condition, valid, invalid), 1, 6)
        return graph.constant(0), 7

    verify_fn, verify_args = graph.function(
        9, ("int64",), "int64", "Validate a page corruption check, rejecting a mismatch.", verify)

    def require(block, position, condition, target, exception):
        valid, invalid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(target, graph.fail(exception)), 1, 0)
        graph.edge(block, graph.branch(condition, valid, invalid), 1, position)

    def field_range(block, args, state):
        length = graph.declare(block, 1, graph.native_call(6, 11, value(args, 0)),
                               "Check the live buffer and its length.")
        not_negative = graph.binary("equal", graph.binary("less", value(args, 1), graph.constant(0)),
                                    graph.constant(0))
        require(block, 2, not_negative, state, "bounds_exception")
        within = graph.binary("equal", graph.binary("less", graph.local_value(length), value(args, 1)),
                              graph.constant(0))
        require(block, 3, within, state, "bounds_exception")
        remaining = graph.binary("subtract", graph.local_value(length), value(args, 1))
        enough = graph.binary("equal", graph.binary("less", remaining, graph.constant(8)), graph.constant(0))
        require(block, 4, enough, state, "bounds_exception")

    def read_field(block, args):
        result = graph.declare(block, 0, graph.constant(0), "Decode a nonnegative little-endian int64.")
        field_range(block, args, result)
        final_index = graph.binary("add", value(args, 1), graph.constant(7))
        final_byte = graph.native_call(6, 12, value(args, 0), final_index)
        require(block, 5, graph.binary("less", final_byte, graph.constant(128)),
                result, "binary_format_exception")
        for index in range(8):
            position = graph.binary("add", value(args, 1), graph.constant(index))
            byte = graph.native_call(6, 12, value(args, 0), position)
            part = graph.binary("multiply", byte, graph.constant(256 ** index))
            graph.edge(block, graph.assign(result, graph.binary("add", graph.local_value(result), part)),
                       1, index + 6)
        return graph.local_value(result), 14

    field_fn, field_args = graph.function(None, ("int64", "int64"), "int64",
                                          "Decode a nonnegative 64-bit header field.", read_field)

    def field(args, offset):
        return graph.call(field_fn, field_args, (value(args, 0), graph.constant(offset)))

    magic = b"GUBIDPG1"
    fixed = (*magic, 0, 16, 0, 0)

    def initialize(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Validate all inputs before changing the buffer.")
        size = graph.native_call(6, 11, value(args, 0))
        require(block, 1, graph.binary("equal", size, graph.constant(PAGE_SIZE)),
                state, "bounds_exception")
        for position in (1, 2):
            require(block, position + 1,
                    graph.binary("less", graph.constant(0), value(args, position)),
                    state, "numeric_range_exception")
        require(block, 4, graph.binary("less", value(args, 2), graph.constant(MAX_PAGES + 1)),
                state, "numeric_range_exception")
        graph.edge(block, graph.native_call(6, 14, value(args, 0), graph.constant(0),
                                           graph.constant(PAGE_SIZE), graph.constant(0)), 1, 5)
        position = 6
        for index, byte in enumerate(fixed):
            graph.edge(block, graph.native_call(6, 13, value(args, 0), graph.constant(index),
                                               graph.constant(byte)), 1, position)
            position += 1
        for argument, offset in ((1, 16), (2, 24)):
            for index in range(8):
                part = graph.binary("remainder",
                                    graph.binary("divide", value(args, argument),
                                                 graph.constant(256 ** index)), graph.constant(256))
                graph.edge(block, graph.native_call(6, 13, value(args, 0),
                                                   graph.constant(offset + index), part), 1, position)
                position += 1
        return graph.call(seal_fn, seal_args, (value(args, 0),)), position

    graph.function(10, ("int64", "int64", "int64"), "int64",
                   "Initialize an experimental header with identity, page count, and corruption check.",
                   initialize)

    def validate_header(block, args):
        state = graph.declare(block, 0, graph.call(verify_fn, verify_args, (value(args, 0),)),
                              "Reject a damaged checksum before interpreting header fields.")
        position = 1
        for index, byte in enumerate(fixed):
            actual = graph.native_call(6, 12, value(args, 0), graph.constant(index))
            require(block, position, graph.binary("equal", actual, graph.constant(byte)),
                    state, "binary_format_exception")
            position += 1
        for start, end in ((12, 16), (32, PAGE_SIZE - 4)):
            cursor = graph.declare(block, position, graph.constant(start), "Scan reserved header bytes.")
            position += 1
            body = graph.node(K.BLOCK, "Reject nonzero reserved bytes.")
            actual = graph.native_call(6, 12, value(args, 0), graph.local_value(cursor))
            require(body, 0, graph.binary("equal", actual, graph.constant(0)),
                    state, "binary_format_exception")
            graph.edge(body, graph.assign(cursor, graph.binary("add", graph.local_value(cursor),
                                                               graph.constant(1))), 1, 1)
            graph.edge(block, graph.loop(graph.binary("less", graph.local_value(cursor),
                                                      graph.constant(end)), body), 1, position)
            position += 1
        identity = graph.declare(block, position, field(args, 16), "Read the database identity.")
        position += 1
        pages = graph.declare(block, position, field(args, 24), "Read the declared page count.")
        position += 1
        for variable in (identity, pages):
            require(block, position, graph.binary("less", graph.constant(0), graph.local_value(variable)),
                    state, "binary_format_exception")
            position += 1
        require(block, position, graph.binary("less", graph.local_value(pages), graph.constant(MAX_PAGES + 1)),
                state, "binary_format_exception")
        position += 1
        return graph.local_value(pages), position

    validate_fn, validate_args = graph.function(
        11, ("int64",), "int64", "Validate the experimental header and return its declared page count.",
        validate_header)

    def header_identity(block, args):
        graph.edge(block, graph.call(validate_fn, validate_args, (value(args, 0),)), 1, 0)
        return field(args, 16), 1

    graph.function(12, ("int64",), "int64",
                   "Validate the experimental header and return its database identity.", header_identity)

    def validate_file(block, args):
        graph.edge(block, graph.call(read_fn, read_args,
                                     (value(args, 0), graph.constant(0), value(args, 1))), 1, 0)
        declared = graph.declare(block, 1, graph.call(validate_fn, validate_args, (value(args, 1),)),
                                 "Validate the header and obtain its declared number of pages.")
        actual = graph.declare(block, 2, graph.call(count_fn, count_args, (value(args, 0),)),
                               "Determine the actual number of complete file pages.")
        require(block, 3, graph.binary("equal", graph.local_value(declared), graph.local_value(actual)),
                actual, "binary_format_exception")
        return graph.local_value(actual), 4

    graph.function(13, ("int64", "int64"), "int64",
                   "Read and validate a header against its file's complete page count.", validate_file)

    graph.function(14, ("int64", "int64"), "int64",
                   "Decode a checked nonnegative little-endian int64 from a byte buffer.",
                   lambda block, args: (graph.call(field_fn, field_args,
                                                   (value(args, 0), value(args, 1))), 0))

    def write_field(block, args):
        state = graph.declare(block, 0, graph.constant(0), "Validate the field before changing the buffer.")
        field_range(block, args, state)
        nonnegative = graph.binary("equal", graph.binary("less", value(args, 2), graph.constant(0)),
                                   graph.constant(0))
        require(block, 5, nonnegative, state, "numeric_range_exception")
        for index in range(8):
            part = graph.binary("remainder",
                                graph.binary("divide", value(args, 2), graph.constant(256 ** index)),
                                graph.constant(256))
            offset = graph.binary("add", value(args, 1), graph.constant(index))
            graph.edge(block, graph.native_call(6, 13, value(args, 0), offset, part), 1, index + 6)
        return graph.constant(0), 14

    graph.function(15, ("int64", "int64", "int64"), "int64",
                   "Encode a checked nonnegative int64 into eight little-endian bytes.", write_field)
    for name in ("positioned_file_handle_type", "byte_buffer_handle_type"):
        graph.node(K.BUILTIN_TYPE, node_id=BUILTINS[name])
    for external, operation, label in ((16, 18, "Read"), (17, 19, "Write")):
        graph.function(external, ("positioned_file_handle", "int64", "byte_buffer_handle"), "int64",
                       f"{label} a complete page using typed file and buffer handles.",
                       lambda block, args, operation=operation: transfer(block, args, operation, checked=True),
                       parameter_intentions=(
                           "Live positioned file handle; writes require a writable file.",
                           "Zero-based page index, converted to a checked byte offset.",
                           f"Live page-sized byte buffer {'receiving' if external == 16 else 'supplying'} the page."),
                       result_intention="Zero after the entire page is transferred; failures raise a checked error.",
                       return_argument_intention="The completed page transfer result.")
    document = graph.document()
    document["metadata"][0]["language_version"] = 22
    return document


def print_document(document, *, compact_rows=False):
    print("{")
    keys = list(document)
    for index, key in enumerate(keys):
        item = document[key]
        suffix = "," if index < len(keys) - 1 else ""
        if isinstance(item, list):
            print(f'  "{key}": [')
            for position, row in enumerate(item):
                print(("" if compact_rows else "    ") +
                      json.dumps(row, sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":") if compact_rows else None)
                      + ("," if position < len(item) - 1 else ""))
            print(f"  ]{suffix}")
        else:
            print(f'  "{key}": {json.dumps(item, ensure_ascii=False)}{suffix}')
    print("}")


if __name__ == "__main__":
    print_document(build())
