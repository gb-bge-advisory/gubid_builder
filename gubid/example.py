"""Create a small GUBID program for the provisional C backend."""

from contextlib import closing
import sqlite3

from .database import CONTAINMENT as C, REFERENCE as R, initialize
from .spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


def create_example(path, left=20, right=22):
    """Create a new database whose entry returns Add(left, right)."""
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
        connection.execute("UPDATE metadata SET entry_function_id = ?", (entry,))
