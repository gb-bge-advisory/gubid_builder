"""Create a small GUBID program for the provisional C backend."""

from contextlib import closing
import sqlite3

from .database import CONTAINMENT as C, REFERENCE as R, initialize
from .library import bind_function, export_function, set_library_id
from .spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


def create_example(path, left=20, right=22, user_function=False):
    """Create a new database returning Add(left, right), optionally through a function."""
    initialize(path)
    base = RESERVED_NODE_ID_MAX + 1
    (entry, proto, returns, return_def, args_def, block, ghost, ghost_proto,
     ghost_returns, ghost_args, ghost_arg, return_call, return_args, return_arg,
     add_call, add_args, left_arg, right_arg, left_const, right_const) = range(
        base, base + 20
    )
    nodes = [
        (BUILTINS["int64_type"], K.BUILTIN_TYPE),
        (BUILTINS["add_int64"], K.BUILTIN_FUNCTION),
        (BUILTINS["add_left_argument"], K.ARGUMENT_DEFINITION),
        (BUILTINS["add_right_argument"], K.ARGUMENT_DEFINITION),
        (entry, K.FUNCTION_DEFINITION), (proto, K.FUNCTION_PROTOTYPE),
        (returns, K.RETURN_DEFINITIONS_LIST), (return_def, K.RETURN_DEFINITION),
        (args_def, K.ARGUMENT_DEFINITIONS_LIST), (block, K.BLOCK),
        (ghost, K.GHOST_FUNCTION), (ghost_proto, K.FUNCTION_PROTOTYPE),
        (ghost_returns, K.RETURN_DEFINITIONS_LIST),
        (ghost_args, K.ARGUMENT_DEFINITIONS_LIST), (ghost_arg, K.ARGUMENT_DEFINITION),
        (return_call, K.FUNCTION_CALL), (return_args, K.ARGUMENT_LIST),
        (return_arg, K.ARGUMENT), (add_call, K.FUNCTION_CALL),
        (add_args, K.ARGUMENT_LIST), (left_arg, K.ARGUMENT), (right_arg, K.ARGUMENT),
        (left_const, K.INTEGER_CONSTANT), (right_const, K.INTEGER_CONSTANT),
    ]
    edges = [
        (0, entry, C, 0), (entry, proto, C, 0), (entry, block, C, 1),
        (entry, ghost, C, 2), (proto, returns, C, 0), (proto, args_def, C, 1),
        (returns, return_def, C, 0), (return_def, BUILTINS["int64_type"], R, 0),
        (ghost, ghost_proto, C, 0), (ghost_proto, ghost_returns, C, 0),
        (ghost_proto, ghost_args, C, 1), (ghost_args, ghost_arg, C, 0),
        (ghost_arg, BUILTINS["int64_type"], R, 0), (block, return_call, C, 0),
        (return_call, ghost, R, 0), (return_call, return_args, C, 1),
        (return_args, return_arg, C, 0), (return_arg, ghost_arg, R, 0),
        (return_arg, add_call, C, 1), (add_call, BUILTINS["add_int64"], R, 0),
        (add_call, add_args, C, 1), (add_args, left_arg, C, 0),
        (add_args, right_arg, C, 1),
        (left_arg, BUILTINS["add_left_argument"], R, 0), (left_arg, left_const, C, 1),
        (right_arg, BUILTINS["add_right_argument"], R, 0), (right_arg, right_const, C, 1),
        (BUILTINS["add_left_argument"], BUILTINS["int64_type"], R, 0),
        (BUILTINS["add_right_argument"], BUILTINS["int64_type"], R, 0),
    ]
    if user_function:
        (function, proto2, returns2, return_def2, args_def2, block2, ghost2,
         ghost_proto2, ghost_returns2, ghost_args2, ghost_arg2, return_call2,
         return_args2, return_arg2, caller_call, caller_args) = range(base + 20, base + 36)
        nodes.extend([
            (function, K.FUNCTION_DEFINITION), (proto2, K.FUNCTION_PROTOTYPE),
            (returns2, K.RETURN_DEFINITIONS_LIST), (return_def2, K.RETURN_DEFINITION),
            (args_def2, K.ARGUMENT_DEFINITIONS_LIST), (block2, K.BLOCK),
            (ghost2, K.GHOST_FUNCTION), (ghost_proto2, K.FUNCTION_PROTOTYPE),
            (ghost_returns2, K.RETURN_DEFINITIONS_LIST),
            (ghost_args2, K.ARGUMENT_DEFINITIONS_LIST), (ghost_arg2, K.ARGUMENT_DEFINITION),
            (return_call2, K.FUNCTION_CALL), (return_args2, K.ARGUMENT_LIST),
            (return_arg2, K.ARGUMENT), (caller_call, K.FUNCTION_CALL),
            (caller_args, K.ARGUMENT_LIST),
        ])
        edges.remove((return_arg, add_call, C, 1))
        edges.extend([
            (return_arg, caller_call, C, 1), (caller_call, function, R, 0),
            (caller_call, caller_args, C, 1), (function, proto2, C, 0),
            (function, block2, C, 1), (function, ghost2, C, 2),
            (proto2, returns2, C, 0), (proto2, args_def2, C, 1),
            (returns2, return_def2, C, 0), (return_def2, BUILTINS["int64_type"], R, 0),
            (ghost2, ghost_proto2, C, 0), (ghost_proto2, ghost_returns2, C, 0),
            (ghost_proto2, ghost_args2, C, 1), (ghost_args2, ghost_arg2, C, 0),
            (ghost_arg2, BUILTINS["int64_type"], R, 0), (block2, return_call2, C, 0),
            (return_call2, ghost2, R, 0), (return_call2, return_args2, C, 1),
            (return_args2, return_arg2, C, 0), (return_arg2, ghost_arg2, R, 0),
            (return_arg2, add_call, C, 1),
        ])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", nodes)
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
            edges,
        )
        connection.executemany(
            "INSERT INTO integer_constants (node_id, value) VALUES (?, ?)",
            [(left_const, left), (right_const, right)],
        )
        intentions = [
            (entry, "Demonstrate checked int64 addition and return the result."),
            (block, "Return the result of the example calculation."),
            (ghost, "Exit the function with its computed int64 result."),
            (add_call, "Add the example operands, raising an error on overflow."),
        ]
        if user_function:
            intentions.extend([
                (function, "Compute the example sum in a separate function."),
                (block2, "Return the checked sum to the calling function."),
            ])
        connection.executemany("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                               [(text, node_id) for node_id, text in intentions])
        connection.execute("UPDATE metadata SET entry_function_id = ?", (entry,))


def create_library_example(path, library_id=100, external_id=7):
    create_example(path)
    set_library_id(path, library_id)
    export_function(path, RESERVED_NODE_ID_MAX + 1, external_id)


def create_control_example(path):
    """Create a program that increments a local variable until it reaches four."""
    create_example(path)
    base = RESERVED_NODE_ID_MAX + 1
    next_id = base + 100
    nodes, edges, integers = [], [], []

    def node(kind):
        nonlocal next_id
        current = next_id
        next_id += 1
        nodes.append((current, kind))
        return current

    def edge(source, target, kind, position):
        edges.append((source, target, kind, position))

    def integer(value):
        current = node(K.INTEGER_CONSTANT)
        integers.append((current, value))
        return current

    def value(variable):
        current = node(K.VARIABLE_VALUE)
        edge(current, variable, R, 0)
        return current

    def ghost():
        current, proto = node(K.GHOST_FUNCTION), node(K.FUNCTION_PROTOTYPE)
        returns, arguments = node(K.RETURN_DEFINITIONS_LIST), node(K.ARGUMENT_DEFINITIONS_LIST)
        edge(current, proto, C, 0)
        edge(proto, returns, C, 0)
        edge(proto, arguments, C, 1)
        return current

    def call(function, definitions, values):
        current, arguments = node(K.FUNCTION_CALL), node(K.ARGUMENT_LIST)
        edge(current, function, R, 0)
        edge(current, arguments, C, 1)
        for position, (definition, expression) in enumerate(zip(definitions, values)):
            argument = node(K.ARGUMENT)
            edge(arguments, argument, C, position)
            edge(argument, definition, R, 0)
            edge(argument, expression, C, 1)
        return current

    variable = node(K.VARIABLE)
    edge(variable, BUILTINS["int64_type"], R, 0)
    definition = node(K.VARIABLE_DEFINITION)
    edge(definition, variable, C, 0)
    edge(definition, integer(0), C, 1)
    condition = call(BUILTINS["less_int64"],
                     [BUILTINS["less_left_argument"], BUILTINS["less_right_argument"]],
                     [value(variable), integer(4)])
    addition = call(BUILTINS["add_int64"],
                    [BUILTINS["add_left_argument"], BUILTINS["add_right_argument"]],
                    [value(variable), integer(1)])
    assignment = node(K.VARIABLE_ASSIGNMENT)
    edge(assignment, variable, R, 0)
    edge(assignment, addition, C, 1)
    body = node(K.BLOCK)
    edge(body, assignment, C, 0)
    loop = call(BUILTINS["while_loop"],
                [BUILTINS[name] for name in (
                    "while_condition_argument", "while_body_argument",
                    "while_break_argument", "while_continue_argument")],
                [condition, body, ghost(), ghost()])
    result = value(variable)
    builtins = [
        (BUILTINS["less_int64"], K.BUILTIN_FUNCTION),
        (BUILTINS["less_left_argument"], K.ARGUMENT_DEFINITION),
        (BUILTINS["less_right_argument"], K.ARGUMENT_DEFINITION),
        (BUILTINS["while_loop"], K.BUILTIN_FUNCTION),
        *((BUILTINS[name], K.ARGUMENT_DEFINITION) for name in (
            "while_condition_argument", "while_body_argument",
            "while_break_argument", "while_continue_argument")),
    ]
    edge(BUILTINS["less_left_argument"], BUILTINS["int64_type"], R, 0)
    edge(BUILTINS["less_right_argument"], BUILTINS["int64_type"], R, 0)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", nodes + builtins)
        connection.executemany("INSERT INTO integer_constants VALUES (?, ?)", integers)
        connection.execute("UPDATE edges SET position = 2 WHERE source_id = ? AND target_id = ?",
                           (base + 5, base + 11))
        connection.execute("UPDATE edges SET target_id = ? WHERE source_id = ? AND kind = 1",
                           (result, base + 13))
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
            edges + [(base + 5, definition, C, 0), (base + 5, loop, C, 1)],
        )
        connection.executemany("UPDATE raw_nodes SET intention = ? WHERE id = ?", [
            ("Count upward to demonstrate mutable state and a while loop.", base),
            ("Initialize the loop counter to zero.", definition),
            ("Repeat while the counter is less than four.", loop),
            ("Advance the counter with overflow checking.", assignment),
        ])


def create_consumer_example(path, library_id=100, external_id=7, standard=False):
    create_example(path)
    base = RESERVED_NODE_ID_MAX + 1
    local_function, call, argument_list = base + 20, base + 21, base + 22
    bind_function(path, local_function, library_id, external_id, standard=standard)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", [
            (call, K.FUNCTION_CALL), (argument_list, K.ARGUMENT_LIST),
        ])
        connection.execute(
            "UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
            (call, base + 13, base + 14),
        )
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)",
            [(call, local_function, R, 0), (call, argument_list, C, 1)],
        )
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           ("Call the bound library function and return its result.", base))
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           ("Invoke the locally bound external library function.", call))


def create_binary_example(path, hex_value="12345678"):
    """Create a program decoding a big-endian 32-bit value from hex bytes."""
    create_example(path)
    base = RESERVED_NODE_ID_MAX + 1
    decoder, reader = base + 100, base + 150
    bind_function(path, decoder, 3, 1, standard=True)
    bind_function(path, reader, 3, 15, standard=True)
    nodes, edges = [], []
    next_id = base + 200

    def node(kind):
        nonlocal next_id
        current = next_id
        next_id += 1
        nodes.append((current, kind))
        return current

    def call(function, values):
        with closing(sqlite3.connect(path)) as connection:
            definitions = connection.execute(
                "SELECT d.target_id FROM edges p JOIN edges a ON a.source_id = p.target_id "
                "JOIN edges d ON d.source_id = a.target_id "
                "WHERE p.source_id = ? AND p.kind = ? AND a.position = 1 "
                "ORDER BY d.position", (function, C),
            ).fetchall()
        call_id, arguments = node(K.FUNCTION_CALL), node(K.ARGUMENT_LIST)
        edges.extend([(call_id, function, R, 0), (call_id, arguments, C, 1)])
        for position, (value, (definition,)) in enumerate(zip(values, definitions)):
            argument = node(K.ARGUMENT)
            edges.extend([(arguments, argument, C, position), (argument, definition, R, 0),
                          (argument, value, C, 1)])
        return call_id

    text, offset = node(K.TEXT_CONSTANT), node(K.INTEGER_CONSTANT)
    raw = call(decoder, [text])
    expression = call(reader, [raw, offset])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", nodes)
        connection.execute("INSERT INTO text_constants VALUES (?, ?)", (text, hex_value))
        connection.execute("INSERT INTO integer_constants VALUES (?, 0)", (offset,))
        connection.execute(
            "UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
            (expression, base + 13, base + 14),
        )
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)", edges,
        )
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           ("Decode hex bytes and return the first big-endian unsigned 32-bit value.",
                            base))
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           ("Read an unsigned 32-bit integer at offset zero.", expression))


def create_io_example(path, output_path, text=None, input_path=None, replace=False,
                      catch_errors=True):
    """Create a file-writing or file-copying program with optional I/O catch."""
    if (text is None) == (input_path is None):
        raise ValueError("Provide exactly one of text or input_path")
    create_example(path)
    base = RESERVED_NODE_ID_MAX + 1
    reader, writer = base + 100, base + 150
    if input_path is not None:
        bind_function(path, reader, 2, 1, standard=True)
    bind_function(path, writer, 2, 3 if replace else 2, standard=True)
    nodes = []
    if catch_errors:
        nodes.append((BUILTINS["io_exception"], K.EXCEPTION_TYPE))
    edges, texts, integers = [], [], []
    next_id = base + 200

    def node(kind):
        nonlocal next_id
        current = next_id
        next_id += 1
        nodes.append((current, kind))
        return current

    def text_constant(value):
        current = node(K.TEXT_CONSTANT)
        texts.append((current, value))
        return current

    def integer(value):
        current = node(K.INTEGER_CONSTANT)
        integers.append((current, value))
        return current

    def call(function, result_type, arguments):
        with closing(sqlite3.connect(path)) as connection:
            proto = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = ?",
                (function, C),
            ).fetchone()[0]
            definitions = connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = ? AND position = 1",
                (proto, C),
            ).fetchone()[0]
            definition_ids = [row[0] for row in connection.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND kind = ? ORDER BY position",
                (definitions, C),
            )]
        call_id, arguments_id = node(K.FUNCTION_CALL), node(K.ARGUMENT_LIST)
        edges.extend([
            (call_id, function, R, 0), (call_id, arguments_id, C, 1),
        ])
        for position, ((argument_type, value), definition) in enumerate(
            zip(arguments, definition_ids)
        ):
            argument = node(K.ARGUMENT)
            edges.extend([
                (arguments_id, argument, C, position), (argument, definition, R, 0),
                (argument, value, C, 1),
            ])
        return call_id

    target = text_constant(output_path)
    if input_path is None:
        contents = text_constant(text)
    else:
        contents = call(reader, BUILTINS["text_type"], [
            (BUILTINS["text_type"], text_constant(input_path)),
        ])
    writing = call(writer, BUILTINS["int64_type"], [
        (BUILTINS["text_type"], target), (BUILTINS["text_type"], contents),
    ])
    expression = writing
    if catch_errors:
        attempt, catches, clause = node(K.TRY_CATCH_FINALLY), node(K.CATCH_LIST), node(K.CATCH)
        expression = attempt
        edges.extend([
            (attempt, writing, C, 0), (attempt, catches, C, 1), (attempt, integer(0), C, 2),
            (catches, clause, C, 0), (clause, BUILTINS["io_exception"], R, 0),
            (clause, integer(-1), C, 1),
        ])
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executemany("INSERT INTO raw_nodes (id, kind) VALUES (?, ?)", nodes)
        connection.execute(
            "UPDATE edges SET target_id = ? WHERE source_id = ? AND target_id = ?",
            (expression, base + 13, base + 14),
        )
        connection.executemany(
            "INSERT INTO edges (source_id, target_id, kind, position) VALUES (?, ?, ?, ?)", edges,
        )
        connection.executemany("INSERT INTO text_constants VALUES (?, ?)", texts)
        connection.executemany("INSERT INTO integer_constants VALUES (?, ?)", integers)
        operation = "replace" if replace else "create"
        action = "Copy UTF-8 input to" if input_path is not None else "Write UTF-8 text to"
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           (f"{action} a file using {operation} semantics.", base))
        connection.execute("UPDATE raw_nodes SET intention = ? WHERE id = ?",
                           (f"{operation.capitalize()} the destination with UTF-8 text.", writing))
