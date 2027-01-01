"""Validate a narrow GUBID integer subset and emit portable C99."""

from collections import defaultdict
from contextlib import closing
import sqlite3

from .database import CONTAINMENT, REFERENCE, _check_version, _uri, _validate_connection
from .spec import (BUILTINS, FLOAT64_OPERATIONS, NATIVE_LIBRARY_ABIS, NodeKind as K, REGISTRY,
                   RESERVED_NODE_ID_MAX)


COMPARISONS = {
    "less": "<", "equal": "==", "not_equal": "!=", "less_equal": "<=",
    "greater": ">", "greater_equal": ">=",
}
BOOLEAN = {
    "and": ("and_left_argument", "and_right_argument"),
    "or": ("or_left_argument", "or_right_argument"),
    "not": ("not_value_argument",),
    "evaluate_bool": ("evaluate_bool_value_argument",),
}
BITWISE = {
    "bit_and": ("&", ("bit_and_left_argument", "bit_and_right_argument")),
    "bit_or": ("|", ("bit_or_left_argument", "bit_or_right_argument")),
    "bit_xor": ("^", ("bit_xor_left_argument", "bit_xor_right_argument")),
    "bit_not": ("~", ("bit_not_value_argument",)),
}
BIT_SHIFTS = (
    "bit_shift_left", "bit_shift_right", "bit_shift_right_arithmetic",
    "bit_rotate_left", "bit_rotate_right",
)
ARITHMETIC = {
    "subtract": ("subtract_left_argument", "subtract_right_argument"),
    "multiply": ("multiply_left_argument", "multiply_right_argument"),
    "divide": ("divide_left_argument", "divide_right_argument"),
    "remainder": ("remainder_left_argument", "remainder_right_argument"),
    "negate": ("negate_value_argument",),
    "absolute": ("absolute_value_argument",),
}
HANDLE_TYPES = {BUILTINS["numeric_buffer_handle_type"], BUILTINS["byte_buffer_handle_type"],
                BUILTINS["positioned_file_handle_type"], BUILTINS["optional_positioned_file_handle_type"]}
CHECKED_BUFFER_OPERATIONS = {
    (5, 1): ("numeric_buffer_handle_type", (), True, 1),
    (5, 2): ("numeric_buffer_handle_type", (0,), False, 1),
    (5, 3): ("numeric_buffer_handle_type", (0,), False, 2),
    (5, 4): ("numeric_buffer_handle_type", (0,), False, 3),
    (5, 5): ("numeric_buffer_handle_type", (0,), False, 4),
    (5, 6): ("numeric_buffer_handle_type", (0, 2), False, 5),
    (5, 7): ("numeric_buffer_handle_type", (0,), False, 1),
    (5, 8): ("numeric_buffer_handle_type", (0,), False, 2),
    (6, 10): ("byte_buffer_handle_type", (), True, 1),
    (6, 11): ("byte_buffer_handle_type", (0,), False, 1),
    (6, 12): ("byte_buffer_handle_type", (0,), False, 2),
    (6, 13): ("byte_buffer_handle_type", (0,), False, 3),
    (6, 14): ("byte_buffer_handle_type", (0,), False, 4),
    (6, 15): ("byte_buffer_handle_type", (0, 2), False, 5),
    (6, 16): ("byte_buffer_handle_type", (0,), False, 2),
    (6, 17): ("byte_buffer_handle_type", (0,), False, 1),
    (6, 20): ("byte_buffer_handle_type", (0,), False, 3),
}
CHECKED_FILE_OPERATIONS = {
    1: (("text", "int64"), "positioned_file_handle"),
    2: (("positioned_file_handle",), "int64"),
    3: (("positioned_file_handle", "int64", "int64"), "bytes"),
    4: (("positioned_file_handle", "int64", "bytes"), "int64"),
    5: (("positioned_file_handle",), "int64"),
    6: (("positioned_file_handle", "int64"), "int64"),
    7: (("positioned_file_handle",), "int64"),
    8: (("positioned_file_handle", "int64"), "int64"),
    9: (("positioned_file_handle",), "int64"),
    18: (("positioned_file_handle", "int64", "byte_buffer_handle", "int64", "int64"), "int64"),
    19: (("positioned_file_handle", "int64", "byte_buffer_handle", "int64", "int64"), "int64"),
    21: (("positioned_file_handle",), "int64"),
    22: (("positioned_file_handle", "positioned_file_handle", "text", "text", "text", "text"), "int64"),
    23: (("positioned_file_handle", "positioned_file_handle", "text", "text", "text"), "int64"),
    24: (("positioned_file_handle", "positioned_file_handle", "text", "text", "text"), "int64"),
    25: (("positioned_file_handle", "text", "text", "text"), "optional_positioned_file_handle"),
}
TRACE_HELPERS = """/* MinGW's __thread needs a runtime DLL, so those builds share one trace. */
#if defined(_MSC_VER)
#define GUBID_LOCAL __declspec(thread)
#elif defined(_WIN32)
#define GUBID_LOCAL
#else
#define GUBID_LOCAL __thread
#endif
static GUBID_LOCAL const char *gubid_trace[8];
static GUBID_LOCAL int gubid_trace_count;
static GUBID_LOCAL const char *gubid_failed;
#if defined(__GNUC__)
__attribute__((unused))
#endif
static inline int gubid_note(int64_t error, const char *call) {
    if (error && !gubid_trace_count) gubid_failed = call;
    return error != 0;
}
#define gubid_try(...) gubid_note(gubid_error = (__VA_ARGS__), #__VA_ARGS__)
static inline int64_t gubid_raised(const char *function, int64_t error) {
    int count = gubid_trace_count;
    if (count < 8) {
        gubid_trace[count] = function;
        gubid_trace_count = count + 1;
    }
    return error;
}
"""
# Only executables report, so libraries carry no unused functions.
REPORT_HELPERS = """static const char *gubid_exception_name(int64_t error) {
    static const char *const names[] = {
        " (any)", "", " (input/output)", " (invalid UTF-8)", " (not found)",
        " (already exists)", " (other input/output)", " (allocation)",
        " (invalid path)", "", " (bounds)", " (binary format)", " (numeric range)"};
    if (error == 49) return " (division by zero)";
    return error >= 6 && error <= 18 ? names[error - 6] : "";
}
static void gubid_print_failed(const char *call) {
    const char *prefix = "gubid_";
    int library, operation;
    if (!call) return;
    while (*prefix)
        if (*call++ != *prefix++) return;
    if (sscanf(call, "lib_%d_fn_%d", &library, &operation) == 2)
        fprintf(stderr, " at library %d operation %d", library, operation);
    else if (!(call[0] == 'f' && call[1] == 'n' && call[2] == '_')) {
        fputs(" at ", stderr);
        while (*call && *call != '(') fputc(*call++, stderr);
    }
}
static void gubid_print_trace(void) {
    int i;
    gubid_print_failed(gubid_failed);
    for (i = 0; i < gubid_trace_count; i++)
        fprintf(stderr, "%s %s", i == 0 ? " in function" : ", called from",
                gubid_trace[i] + sizeof "gubid_fn_" - 1);
    fputc('\\n', stderr);
}
"""

ARITHMETIC_HELPERS = {
    "subtract": """
static int gubid_subtract(int64_t a, int64_t b, int64_t *result) {
    if ((b > 0 && a < INT64_MIN + b) || (b < 0 && a > INT64_MAX + b)) return 1;
    *result = a - b;
    return 0;
}
""",
    "multiply": """
static int gubid_multiply(int64_t a, int64_t b, int64_t *result) {
    if ((a > 0 && b > 0 && a > INT64_MAX / b) ||
        (a > 0 && b < 0 && b < INT64_MIN / a) ||
        (a < 0 && b > 0 && a < INT64_MIN / b) ||
        (a < 0 && b < 0 && a < INT64_MAX / b)) return 1;
    *result = a * b;
    return 0;
}
""",
    "divide": """
static int gubid_divide(int64_t a, int64_t b, int64_t *result) {
    if (!b) return DIVISION_BY_ZERO_ID;
    if (a == INT64_MIN && b == -1) return 1;
    *result = a / b;
    return 0;
}
""",
    "remainder": """
static int gubid_remainder(int64_t a, int64_t b, int64_t *result) {
    if (!b) return DIVISION_BY_ZERO_ID;
    *result = (a == INT64_MIN && b == -1) ? 0 : a % b;
    return 0;
}
""",
    "negate": """
static int gubid_negate(int64_t a, int64_t *result) {
    if (a == INT64_MIN) return 1;
    *result = -a;
    return 0;
}
""",
    "absolute": """
static int gubid_absolute(int64_t a, int64_t *result) {
    if (a == INT64_MIN) return 1;
    *result = a < 0 ? -a : a;
    return 0;
}
""",
}


def _float64_helper(name, parameters, condition, error, value):
    return f"""
static int gubid_{name}({parameters}) {{
    if ({condition}) return {error};
    *result = {value};
    return 0;
}}
"""


# A result that is infinite or not a number is out of range.
FLOAT64_HELPERS = {
    **{name: _float64_helper(name, "double a, double b, double *result",
                             f"({expression}) - ({expression}) != 0", "NUMERIC_RANGE_ID", expression)
       for name, expression in (("add_float64", "a + b"), ("subtract_float64", "a - b"))},
    # Written with a variable because clang fuses `(a * b) - (a * b)` into the rounding error of the product.
    "multiply_float64": """
static int gubid_multiply_float64(double a, double b, double *result) {
    double product = a * b;
    if (product - product != 0) return NUMERIC_RANGE_ID;
    *result = product;
    return 0;
}
""",
    "divide_float64": """
static int gubid_divide_float64(double a, double b, double *result) {
    if (b == 0) return DIVISION_BY_ZERO_ID;
    if (a / b - a / b != 0) return NUMERIC_RANGE_ID;
    *result = a / b;
    return 0;
}
""",
    "negate_float64": _float64_helper("negate_float64", "double a, double *result",
                                      "a - a != 0", "NUMERIC_RANGE_ID", "-a"),
    "absolute_float64": _float64_helper("absolute_float64", "double a, double *result",
                                        "a - a != 0", "NUMERIC_RANGE_ID", "a <= 0 ? 0.0 - a : a"),
    "float64_to_int64": _float64_helper(
        "float64_to_int64", "double a, int64_t *result",
        "!(a >= -9223372036854775808.0 && a < 9223372036854775808.0)", "NUMERIC_RANGE_ID", "(int64_t)a"),
}


def float64_helper(name):
    return (FLOAT64_HELPERS[name]
            .replace("DIVISION_BY_ZERO_ID", str(BUILTINS["division_by_zero_exception"]))
            .replace("NUMERIC_RANGE_ID", str(BUILTINS["numeric_range_exception"])))


def _ids(*names):
    return frozenset(BUILTINS[name] for name in names)


_COMPARISON_NAMES = (*(f"{name}_int64" for name in COMPARISONS),
                     *(f"{name}_{side}_argument" for name in COMPARISONS for side in ("left", "right")))
_ARITHMETIC_NAMES = (*(f"{name}_int64" for name in ARITHMETIC),
                     *(argument for arguments in ARITHMETIC.values() for argument in arguments))
_BOOLEAN_NAMES = (*(f"{name}_int64" for name in BOOLEAN),
                  *(argument for arguments in BOOLEAN.values() for argument in arguments))
_BITWISE_NAMES = (*(f"{name}_int64" for name in BITWISE),
                  *(argument for _, arguments in BITWISE.values() for argument in arguments))
_SHIFT_NAMES = (*(f"{name}_int64" for name in BIT_SHIFTS),
                *(f"{name}_{side}_argument" for name in BIT_SHIFTS for side in ("left", "right")))
_FOR_NAMES = ("for_loop", "for_before_argument", "for_after_argument", "for_condition_argument",
              "for_body_argument", "for_break_argument", "for_continue_argument")
_AGGREGATE_NAMES = ("aggregate_get", "aggregate_get_value_argument", "aggregate_get_index_argument",
                    "aggregate_set", "aggregate_set_value_argument", "aggregate_set_index_argument",
                    "aggregate_set_field_argument")
_OPTIONAL_FILE_NAMES = ("optional_positioned_file_handle_type", "optional_file_present",
                        "optional_file_present_value_argument", "optional_file_get",
                        "optional_file_get_value_argument")
_FLOAT64_NAMES = ("float64_type", *FLOAT64_OPERATIONS,
                  *(argument for arguments, _, _ in FLOAT64_OPERATIONS.values() for argument in arguments))

# Checked in this order; the first violated requirement is reported.
VERSION_REQUIREMENTS = (
    (5, _ids("if_then_else", "while_loop", "if_condition_argument", "if_then_argument",
             "if_else_argument", "while_condition_argument", "while_body_argument",
             "while_break_argument", "while_continue_argument", *_COMPARISON_NAMES),
     "Control flow requires language registry version 5"),
    (6, _ids("scoped_cleanup", "scoped_body_argument", "scoped_finally_argument"),
     "Scoped cleanup requires language registry version 6"),
    (7, _ids("division_by_zero_exception", *_ARITHMETIC_NAMES),
     "Checked arithmetic requires language registry version 7"),
    (9, _ids(*_FOR_NAMES), "For loops require language registry version 9"),
    (10, _ids(*_BOOLEAN_NAMES), "Boolean operations require language registry version 10"),
    (11, _ids(*_BITWISE_NAMES), "Bitwise operations require language registry version 11"),
    (12, _ids(*_SHIFT_NAMES), "Bit shifts and rotations require language registry version 12"),
    (13, _ids("try_statement", "try_body_argument", "try_catches_argument", "try_finally_argument"),
     "Statement try/catch requires language registry version 13"),
    (14, _ids(*_AGGREGATE_NAMES), "Aggregates require language registry version 14"),
    (21, _ids(*_OPTIONAL_FILE_NAMES), "Optional file handles require language registry version 21"),
    (19, _ids("positioned_file_handle_type"),
     "Checked positioned files require language registry version 19"),
    (16, frozenset(HANDLE_TYPES), "Checked buffer handles require language registry version 16"),
    (24, _ids(*_FLOAT64_NAMES), "float64 requires language registry version 24"),
)
_NAMED_FIELD_VERSION = 25
_VARIANT_VERSION = 26
_VARIANT_KINDS = (K.VARIANT_TYPE, K.VARIANT_VALUE, K.MATCH, K.MATCH_ARM)

BUILTIN_KINDS = {
    **dict.fromkeys(_ids("int64_type", "text_type", "bytes_type", "numeric_buffer_handle_type",
                         "byte_buffer_handle_type", "positioned_file_handle_type",
                         "optional_positioned_file_handle_type", "float64_type"), K.BUILTIN_TYPE),
    **dict.fromkeys(_ids(*FLOAT64_OPERATIONS), K.BUILTIN_FUNCTION),
    **dict.fromkeys(_ids(*(argument for arguments, _, _ in FLOAT64_OPERATIONS.values()
                           for argument in arguments)), K.ARGUMENT_DEFINITION),
    **dict.fromkeys(_ids("add_int64", "if_then_else", "while_loop", "for_loop", "scoped_cleanup",
                         "try_statement", "aggregate_get", "aggregate_set",
                         "optional_file_present", "optional_file_get",
                         *(f"{name}_int64" for name in (*COMPARISONS, *BOOLEAN, *BITWISE,
                                                       *BIT_SHIFTS, *ARITHMETIC))),
                    K.BUILTIN_FUNCTION),
    **dict.fromkeys(_ids(
        "add_left_argument", "add_right_argument",
        "if_condition_argument", "if_then_argument", "if_else_argument",
        "while_condition_argument", "while_body_argument",
        "while_break_argument", "while_continue_argument", *_FOR_NAMES[1:],
        "scoped_body_argument", "scoped_finally_argument",
        "try_body_argument", "try_catches_argument", "try_finally_argument",
        *(name for name in (*_AGGREGATE_NAMES, *_OPTIONAL_FILE_NAMES) if name.endswith("_argument")),
        *(argument for arguments in ARITHMETIC.values() for argument in arguments),
        *(argument for arguments in BOOLEAN.values() for argument in arguments),
        *(argument for _, arguments in BITWISE.values() for argument in arguments),
        *(f"{name}_{side}_argument" for name in (*BIT_SHIFTS, *COMPARISONS)
          for side in ("left", "right"))), K.ARGUMENT_DEFINITION),
}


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
        self.bytes_constants = dict(connection.execute("SELECT node_id, value FROM bytes_constants"))
        self.entry, self.language_version, self.library_id = connection.execute(
            "SELECT entry_function_id, language_version, library_id "
            "FROM metadata WHERE singleton = 1"
        ).fetchone()
        if self.language_version not in range(1, REGISTRY["language_version"] + 1):
            raise CompileError(f"Unsupported language registry version: {self.language_version}")
        if self.imports and self.language_version < 2:
            raise CompileError("External functions require language registry version 2")
        for node_id in self.imports:
            if self.nodes[node_id][0] != K.EXTERNAL_FUNCTION:
                raise CompileError(f"Library binding {node_id} is not an external-function node")
        self.imports_used = set()
        self.external_signatures = {}
        self.user_signatures = {}
        self.uses_io = False
        self.uses_bytes = False
        self.uses_binary_file = False
        self.uses_numeric_buffer = False
        self.uses_positioned_file = False
        self.uses_process = False
        self.lines = []
        self.next_temp = 0
        self.uses_add = False
        self.uses_arithmetic = set()
        self.uses_float64 = set()
        self.functions = {}
        self.signatures = {}
        self.return_types = {}
        self.definition_types = {}
        self.prototype_returns = {}
        self.aggregate_types = {}
        self.aggregate_members = {}
        self.aggregate_depths = {}
        self.aggregate_field_counts = {}
        # Variant types are also in the aggregate tables, which hold their case data types.
        self.variant_cases = {}
        self.parameters = {}
        self.locals = {}
        self.declared_locals = set()
        self.loop_ghosts = {}
        self.cleanup_frames = []
        self.in_cleanup = False
        self.compiling = set()
        self.profile = profile
        self.error_label = None
        self.exception_parents = {
            BUILTINS[child]: BUILTINS[parent] if parent else 0
            for child, parent in REGISTRY["exception_parents"].items()
        }
        self.uses_catch = False
        self.allow_unimplemented = False
        self.unimplemented = []

    def node(self, node_id, expected):
        kind, active = self.nodes[node_id]
        if expected == K.RECORD_FIELD and self.language_version < _NAMED_FIELD_VERSION:
            raise CompileError("Named fields require language registry version 25")
        if expected in _VARIANT_KINDS and self.language_version < _VARIANT_VERSION:
            raise CompileError("Variants require language registry version 26")
        if self.language_version < 4 and node_id in {
            BUILTINS["bytes_type"], BUILTINS["bounds_exception"],
            BUILTINS["binary_format_exception"], BUILTINS["numeric_range_exception"],
        }:
            raise CompileError("Byte types and errors require language registry version 4")
        for version, node_ids, message in VERSION_REQUIREMENTS:
            if self.language_version < version and node_id in node_ids:
                raise CompileError(message)
        if node_id <= RESERVED_NODE_ID_MAX:
            reserved_kind = (K.EXCEPTION_TYPE if node_id in self.exception_parents
                             else BUILTIN_KINDS.get(node_id))
            if reserved_kind != expected:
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

    def value_type(self, type_id, visiting=None):
        if type_id not in self.nodes:
            raise CompileError(f"Type node {type_id} does not exist")
        if type_id in HANDLE_TYPES:
            if visiting and self.language_version < 17:
                raise CompileError("Aggregate handle fields require language registry version 17")
            self.leaf(type_id, K.BUILTIN_TYPE)
            return
        kind = self.nodes[type_id][0]
        if kind in (K.AGGREGATE_TYPE, K.VARIANT_TYPE):
            if self.language_version < 14:
                raise CompileError("Aggregates require language registry version 14")
            visiting = set() if visiting is None else visiting
            if visiting and self.language_version < 15:
                raise CompileError("Nested aggregates require language registry version 15")
            if type_id in self.aggregate_types:
                if len(visiting) + self.aggregate_depths[type_id] > 100:
                    raise CompileError("Aggregate type nesting exceeds the prototype limit of 100")
                return
            if type_id in visiting:
                raise CompileError(f"Aggregate type {type_id} has a recursive value definition")
            if len(visiting) >= 100:
                raise CompileError("Aggregate type nesting exceeds the prototype limit of 100")
            self.node(type_id, kind)
            members = self.children(type_id)
            self.children(type_id, (REFERENCE,) * len(members))
            names = set()
            if kind == K.VARIANT_TYPE:
                if not members:
                    raise CompileError(f"Variant type {type_id} has no cases")
                cases = tuple(self.case_type(type_id, member, names) for member in members)
                fields = [case for case in cases if case is not None]
            else:
                fields = [self.field_type(type_id, member, names) for member in members]
            visiting.add(type_id)
            for field in fields:
                self.value_type(field, visiting)
            visiting.remove(type_id)
            expanded = sum(1 + self.aggregate_field_counts.get(field, 0) for field in fields)
            if expanded > 100_000:
                raise CompileError(f"Aggregate type {type_id} exceeds the expanded field limit of 100000")
            self.aggregate_types[type_id] = tuple(fields)
            self.aggregate_members[type_id] = tuple(members)
            self.aggregate_depths[type_id] = 1 + max(
                (self.aggregate_depths.get(field, 0) for field in fields), default=0)
            self.aggregate_field_counts[type_id] = expanded
            if kind == K.VARIANT_TYPE:
                self.variant_cases[type_id] = cases
            return
        if type_id not in (BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"],
                           BUILTINS["float64_type"]):
            raise CompileError(f"Node {type_id} is an unsupported type")
        if type_id == BUILTINS["bytes_type"] and self.language_version < 4:
            raise CompileError("Byte values require language registry version 4")
        if type_id == BUILTINS["text_type"] and self.language_version < 3:
            raise CompileError("Text values require language registry version 3")
        self.leaf(type_id, K.BUILTIN_TYPE)

    def field_type(self, type_id, member, names):
        """Return the type of an aggregate member, which is a type or a named field."""
        if self.nodes.get(member, (None,))[0] != K.RECORD_FIELD:
            return member
        self.node(member, K.RECORD_FIELD)
        (field_type,) = self.children(member, (REFERENCE,))
        name = self.text_constants.get(member)
        if not name:
            raise CompileError(f"Field {member} has no name")
        if name in names:
            raise CompileError(f"Aggregate type {type_id} has two fields named {name!r}")
        names.add(name)
        return field_type

    def case_type(self, type_id, member, names):
        """Return the data type of a variant case, or None for a case without data."""
        self.node(member, K.RECORD_FIELD)
        targets = self.children(member)
        self.children(member, (REFERENCE,) * min(len(targets), 1))
        name = self.text_constants.get(member)
        if not name:
            raise CompileError(f"Case {member} has no name")
        if name in names:
            raise CompileError(f"Variant type {type_id} has two cases named {name!r}")
        names.add(name)
        return targets[0] if targets else None

    def variant_value(self, node_id, depth):
        self.node(node_id, K.VARIANT_VALUE)
        children = self.children(node_id)
        if len(children) not in (2, 3):
            raise CompileError(f"Variant value {node_id} has an unsupported edge shape")
        self.children(node_id, (REFERENCE, REFERENCE, CONTAINMENT)[:len(children)])
        type_id, case = children[:2]
        self.value_type(type_id)
        if type_id not in self.variant_cases:
            raise CompileError(f"Variant value {node_id} requires a variant type")
        members = self.aggregate_members[type_id]
        if case not in members:
            raise CompileError(f"Variant value {node_id}: {case} is not a case of type {type_id}")
        index = members.index(case)
        data_type = self.variant_cases[type_id][index]
        if (data_type is None) != (len(children) == 2):
            raise CompileError(f"Variant value {node_id}: the case "
                               + ("has no data" if data_type is None else "needs a value"))
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        self.lines.append(f"    {self.c_type(type_id)} {temporary} = {{0}};")
        self.lines.append(f"    {temporary}.tag = INT64_C({index});")
        if data_type is not None:
            value, actual_type = self.expression(children[2], depth + 1)
            if actual_type != data_type:
                raise CompileError(f"Variant value {node_id} has an incompatible type: expression {children[2]}, "
                                   f"expected type {data_type}, got {actual_type}")
            self.lines.append(f"    {temporary}.as.f{index} = {value};")
        return temporary, type_id

    def match(self, node_id, ghost, ghost_arguments, depth):
        self.node(node_id, K.MATCH)
        children = self.children(node_id)
        if not children:
            raise CompileError(f"Match {node_id} has no value")
        self.children(node_id, (CONTAINMENT,) * len(children))
        value_node, *arms = children
        value, type_id = self.expression(value_node)
        if type_id not in self.variant_cases:
            raise CompileError(f"Match {node_id} requires a variant value, got type {type_id}")
        members = self.aggregate_members[type_id]
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        self.lines.extend([f"    {self.c_type(type_id)} {temporary} = {value};",
                           f"    switch ({temporary}.tag) {{"])
        handled = set()
        for position, arm in enumerate(arms):
            self.node(arm, K.MATCH_ARM)
            parts = self.children(arm)
            if len(parts) not in (2, 3):
                raise CompileError(f"Match arm {arm} has an unsupported edge shape")
            self.children(arm, (REFERENCE, *(CONTAINMENT,) * (len(parts) - 1)))
            case = parts[0]
            if case not in members:
                raise CompileError(f"Match arm {arm}: {case} is not a case of type {type_id}")
            if case in handled:
                raise CompileError(f"Match {node_id} handles a case twice: {self.text_constants[case]!r}")
            handled.add(case)
            index = members.index(case)
            self.lines.append("    default: {" if position == len(members) - 1
                              else f"    case INT64_C({index}): {{")
            previous_locals = self.locals.copy()
            if len(parts) == 3:
                variable = parts[1]
                self.node(variable, K.VARIABLE)
                variable_type, = self.children(variable, (REFERENCE,))
                if variable_type != self.variant_cases[type_id][index]:
                    raise CompileError(f"Match arm {arm}: variable {variable} must have the type of the case data")
                self.value_type(variable_type)
                if variable in self.declared_locals:
                    raise CompileError(f"Variable {variable} is declared more than once")
                self.declared_locals.add(variable)
                self.locals[variable] = variable_type
                self.lines.extend([f"    {self.c_type(variable_type)} local_{variable} = {temporary}.as.f{index};",
                                   f"    (void)local_{variable};"])
            self.block(parts[-1], ghost, ghost_arguments, depth + 1)
            self.locals = previous_locals
            self.lines.extend(["    } break;"])
        missing = [self.text_constants[case] for case in members if case not in handled]
        if missing:
            raise CompileError(f"Match {node_id} does not handle: {', '.join(missing)}")
        self.lines.append("    }")

    def typedef(self, type_id):
        fields = self.aggregate_types[type_id]
        if type_id in self.variant_cases:
            data = " ".join(f"{self.c_type(field)} f{index};"
                            for index, field in enumerate(self.variant_cases[type_id]) if field is not None)
            body = "int64_t tag;" + (f" union {{ {data} }} as;" if data else "")
        else:
            body = (" ".join(f"{self.c_type(field)} f{index};" for index, field in enumerate(fields))
                    or "unsigned char _empty;")
        return f"typedef struct {{ {body} }} gubid_aggregate_{type_id};\n"

    def typed_definition(self, node_id, kind):
        self.node(node_id, kind)
        type_id, = self.children(node_id, (REFERENCE,))
        self.value_type(type_id)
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

    def arguments(self, list_id, definitions, depth, expected_types=None):
        self.node(list_id, K.ARGUMENT_LIST)
        args = self.children(list_id)
        self.children(list_id, (CONTAINMENT,) * len(args))
        if len(args) != len(definitions):
            raise CompileError(f"Argument list {list_id} has an incorrect argument count: "
                               f"expected {len(definitions)}, got {len(args)}")
        values = []
        for index, (argument_id, definition) in enumerate(zip(args, definitions)):
            self.node(argument_id, K.ARGUMENT)
            definition_id, expression_id = self.children(argument_id, (REFERENCE, CONTAINMENT))
            if definition_id != definition:
                raise CompileError(f"Argument {argument_id} references the wrong definition: "
                                   f"expected {definition}, got {definition_id}")
            value, actual_type = self.expression(expression_id, depth + 1)
            expected = (self.definition_types[definition] if expected_types is None else expected_types[index])
            if actual_type != expected:
                raise CompileError(f"Argument {argument_id} has an incompatible type: expression {expression_id}, "
                                   f"expected type {expected}, got {actual_type}")
            values.append(value)
        return values

    def expression(self, node_id, depth=0):
        if depth > 100:
            raise CompileError("Expression nesting exceeds the prototype limit of 100")
        kind = self.nodes[node_id][0]
        if kind == K.CHECKED_FUNCTION_CALL:
            return self.checked_call(node_id, depth)
        if kind == K.AGGREGATE_VALUE:
            if self.language_version < 14:
                raise CompileError("Aggregates require language registry version 14")
            self.node(node_id, K.AGGREGATE_VALUE)
            children = self.children(node_id)
            if not children:
                raise CompileError(f"Aggregate value {node_id} has no type")
            self.children(node_id, (REFERENCE,) + (CONTAINMENT,) * (len(children) - 1))
            type_id, *expressions = children
            self.value_type(type_id)
            if type_id not in self.aggregate_types or type_id in self.variant_cases:
                raise CompileError(f"Aggregate value {node_id} requires an aggregate type")
            fields = self.aggregate_types[type_id]
            if len(fields) != len(expressions):
                raise CompileError(f"Aggregate value {node_id} has an incorrect field count")
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            self.lines.append(f"    {self.c_type(type_id)} {temporary};")
            if not fields:
                self.lines.append(f"    {temporary}._empty = 0;")
            for index, (expression, field_type) in enumerate(zip(expressions, fields)):
                value, actual_type = self.expression(expression, depth + 1)
                if actual_type != field_type:
                    raise CompileError(f"Aggregate value {node_id} field {index} has an incompatible type: "
                                       f"expression {expression}, expected type {field_type}, got {actual_type}")
                self.lines.append(f"    {temporary}.f{index} = {value};")
            return temporary, type_id
        if kind == K.VARIANT_VALUE:
            return self.variant_value(node_id, depth)
        if kind == K.VARIABLE_VALUE:
            if self.language_version < 5:
                raise CompileError("Variables require language registry version 5")
            self.node(node_id, K.VARIABLE_VALUE)
            variable, = self.children(node_id, (REFERENCE,))
            if variable not in self.locals:
                raise CompileError(f"Variable value {node_id} references an out-of-scope variable {variable}")
            return f"local_{variable}", self.locals[variable]
        if kind == K.REQUIRE:
            if self.language_version < 23:
                raise CompileError("Require nodes require language registry version 23")
            self.node(node_id, K.REQUIRE)
            condition, exception_type = self.children(node_id, (CONTAINMENT, REFERENCE))
            self.exception_type(exception_type)
            value, value_type = self.expression(condition, depth + 1)
            if value_type != BUILTINS["int64_type"]:
                raise CompileError(f"Require condition must be int64: node {condition}")
            self.lines.append(f"    if (!({value})) {{ gubid_error = INT64_C({exception_type}); "
                              f"goto {self.error_label}; }}")
            return "INT64_C(0)", BUILTINS["int64_type"]
        if kind in (K.THROW, K.TRY_CATCH_FINALLY):
            if self.language_version < 3:
                raise CompileError("Typed exceptions require language registry version 3")
            if kind == K.THROW:
                self.node(node_id, K.THROW)
                exception_type, result_type = self.children(node_id, (REFERENCE, REFERENCE))
                self.exception_type(exception_type)
                if result_type not in (BUILTINS["int64_type"], BUILTINS["text_type"], BUILTINS["bytes_type"],
                                       BUILTINS["float64_type"]):
                    raise CompileError("Throw expression has an unsupported result type")
                self.leaf(result_type, K.BUILTIN_TYPE)
                self.lines.append(f"    gubid_error = INT64_C({exception_type}); goto {self.error_label};")
                zeros = {BUILTINS["int64_type"]: "INT64_C(0)", BUILTINS["float64_type"]: "0.0"}
                return (zeros.get(result_type) or f"(({self.c_type(result_type)}){{NULL, 0}})"), result_type
            return self.try_expression(node_id, depth)
        if kind == K.ARGUMENT_VALUE:
            if self.language_version < 3:
                raise CompileError("Argument values require language registry version 3")
            self.node(node_id, K.ARGUMENT_VALUE)
            definition, = self.children(node_id, (REFERENCE,))
            if definition not in self.parameters:
                raise CompileError(f"Argument value {node_id} references an out-of-scope definition {definition}")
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
        if kind == K.FLOAT64_CONSTANT:
            if self.language_version < 24:
                raise CompileError("float64 requires language registry version 24")
            self.leaf(node_id, K.FLOAT64_CONSTANT)
            if node_id not in self.constants:
                raise CompileError(f"float64 constant {node_id} has no value")
            bits = self.constants[node_id]
            if bits & 0x7FF0000000000000 == 0x7FF0000000000000:
                raise CompileError(f"float64 constant {node_id} is not finite")
            text = ("INT64_MIN" if bits == -(2**63) else
                    f"(-INT64_C({-bits}))" if bits < 0 else f"INT64_C({bits})")
            return f"((union {{ int64_t i; double d; }}){{ {text} }}.d)", BUILTINS["float64_type"]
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
        if kind == K.BYTES_CONSTANT:
            if self.language_version < 8:
                raise CompileError("Byte literals require language registry version 8")
            self.leaf(node_id, K.BYTES_CONSTANT)
            if node_id not in self.bytes_constants:
                raise CompileError(f"Bytes constant {node_id} has no value")
            data = self.bytes_constants[node_id]
            encoded = "".join(f"\\{byte:03o}" for byte in data)
            return f'((gubid_bytes){{(const unsigned char *)"{encoded}", {len(data)}}})', BUILTINS["bytes_type"]
        self.node(node_id, K.FUNCTION_CALL)
        function_id, argument_list = self.children(node_id, (REFERENCE, CONTAINMENT))
        if function_id in (BUILTINS["optional_file_present"], BUILTINS["optional_file_get"]):
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name = "optional_file_present" if function_id == BUILTINS["optional_file_present"] else "optional_file_get"
            operand, = self.control_arguments(argument_list, (f"{name}_value_argument",))
            value, actual_type = self.expression(operand, depth + 1)
            expected_type = BUILTINS["optional_positioned_file_handle_type"]
            if actual_type != expected_type:
                raise CompileError(f"Call {node_id} has an incompatible optional file type: "
                                   f"expression {operand}, expected type {expected_type}, got {actual_type}")
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            if name == "optional_file_present":
                self.lines.append(f"    int64_t {temporary} = ({value} != 0);")
                return temporary, BUILTINS["int64_type"]
            self.value_type(BUILTINS["positioned_file_handle_type"])
            self.lines.append(f"    if (!{value}) {{ gubid_error = INT64_C({BUILTINS['bounds_exception']}); "
                              f"goto {self.error_label}; }}")
            self.lines.append(f"    int64_t {temporary} = {value};")
            return temporary, BUILTINS["positioned_file_handle_type"]
        if function_id in {BUILTINS[name] for name in FLOAT64_OPERATIONS}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            return self.float64_operation(function_id, argument_list, depth)
        if function_id in (BUILTINS["aggregate_get"], BUILTINS["aggregate_set"]):
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            is_set = function_id == BUILTINS["aggregate_set"]
            names = (("aggregate_set_value_argument", "aggregate_set_index_argument",
                      "aggregate_set_field_argument") if is_set else
                     ("aggregate_get_value_argument", "aggregate_get_index_argument"))
            operands = self.control_arguments(argument_list, names)
            aggregate, type_id = self.expression(operands[0], depth + 1)
            if type_id not in self.aggregate_types or type_id in self.variant_cases:
                raise CompileError(f"Call {node_id} requires an aggregate value, got type {type_id}")
            index_node = operands[1]
            fields = self.aggregate_types[type_id]
            if self.nodes.get(index_node, (None,))[0] == K.RECORD_FIELD:
                self.node(index_node, K.RECORD_FIELD)
                if index_node not in self.aggregate_members[type_id]:
                    raise CompileError(f"Aggregate type {type_id} has no field {index_node}")
                index = self.aggregate_members[type_id].index(index_node)
            else:
                self.leaf(index_node, K.INTEGER_CONSTANT)
                if index_node not in self.constants:
                    raise CompileError(f"Aggregate index {index_node} has no integer value")
                index = self.constants[index_node]
                if index < 0 or index >= len(fields):
                    raise CompileError(f"Aggregate type {type_id} has no field at index {index}")
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            if is_set:
                self.lines.append(f"    {self.c_type(type_id)} {temporary} = {aggregate};")
                value, actual_type = self.expression(operands[2], depth + 1)
                if actual_type != fields[index]:
                    raise CompileError(f"Aggregate type {type_id} field {index} has an incompatible type: "
                                       f"expression {operands[2]}, expected type {fields[index]}, got {actual_type}")
                self.lines.append(f"    {temporary}.f{index} = {value};")
                return temporary, type_id
            self.lines.append(f"    {self.c_type(fields[index])} {temporary} = {aggregate}.f{index};")
            return temporary, fields[index]
        if function_id == BUILTINS["add_int64"]:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            definitions = [BUILTINS["add_left_argument"], BUILTINS["add_right_argument"]]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
            left, right = self.arguments(argument_list, definitions, depth)
            self.uses_add = True
            call = f"gubid_add({left}, {right}, &{{}})"
            result_type = BUILTINS["int64_type"]
        elif function_id in {BUILTINS[f"{name}_int64"] for name in ARITHMETIC}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name, argument_names = next((name, arguments) for name, arguments in ARITHMETIC.items()
                                        if function_id == BUILTINS[f"{name}_int64"])
            definitions = [BUILTINS[argument] for argument in argument_names]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
                if self.definition_types[definition] != BUILTINS["int64_type"]:
                    raise CompileError("Arithmetic arguments must be int64")
            values = self.arguments(argument_list, definitions, depth)
            self.uses_arithmetic.add(name)
            call = f"gubid_{name}({', '.join(values)}, &{{}})"
            result_type = BUILTINS["int64_type"]
        elif function_id in {BUILTINS[f"{name}_int64"] for name in BIT_SHIFTS}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name = next(name for name in BIT_SHIFTS if function_id == BUILTINS[f"{name}_int64"])
            definitions = [BUILTINS[f"{name}_{side}_argument"] for side in ("left", "right")]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
                if self.definition_types[definition] != BUILTINS["int64_type"]:
                    raise CompileError("Bit shift arguments must be int64")
            value, count = self.arguments(argument_list, definitions, depth)
            number = self.next_temp
            self.next_temp += 1
            bits, shift, temporary = f"bits{number}", f"shift{number}", f"v{number}"
            self.lines.append(f"    uint64_t {bits} = (uint64_t){value};")
            self.lines.append(f"    int64_t {shift} = {count};")
            self.lines.append(
                f"    if ({shift} < 0 || {shift} > 63) "
                f"{{ gubid_error = INT64_C({BUILTINS['numeric_range_exception']}); goto {self.error_label}; }}")
            expression = {
                "bit_shift_left": f"{bits} << {shift}",
                "bit_shift_right": f"{bits} >> {shift}",
                "bit_shift_right_arithmetic": (
                    f"({bits} >> {shift}) | (({bits} & (UINT64_C(1) << 63)) ? "
                    f"(UINT64_MAX << (64 - {shift})) : UINT64_C(0))"),
                "bit_rotate_left": f"({bits} << {shift}) | ({bits} >> (64 - {shift}))",
                "bit_rotate_right": f"({bits} >> {shift}) | ({bits} << (64 - {shift}))",
            }[name]
            self.lines.append(f"    if ({shift} != 0) {bits} = {expression};")
            self.lines.append(
                f"    int64_t {temporary} = {bits} <= (uint64_t)INT64_MAX ? (int64_t){bits} : "
                f"INT64_MIN + (int64_t)({bits} - (UINT64_C(1) << 63));")
            return temporary, BUILTINS["int64_type"]
        elif function_id in {BUILTINS[f"{name}_int64"] for name in BITWISE}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name, (operator, argument_names) = next((name, details) for name, details in BITWISE.items()
                                                    if function_id == BUILTINS[f"{name}_int64"])
            definitions = [BUILTINS[argument] for argument in argument_names]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
                if self.definition_types[definition] != BUILTINS["int64_type"]:
                    raise CompileError("Bitwise arguments must be int64")
            values = self.arguments(argument_list, definitions, depth)
            bits = f"bits{self.next_temp}"
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            expression = (f"~(uint64_t){values[0]}" if len(values) == 1 else
                          f"(uint64_t){values[0]} {operator} (uint64_t){values[1]}")
            self.lines.append(f"    uint64_t {bits} = {expression};")
            self.lines.append(
                f"    int64_t {temporary} = {bits} <= (uint64_t)INT64_MAX ? (int64_t){bits} : "
                f"INT64_MIN + (int64_t)({bits} - (UINT64_C(1) << 63));")
            return temporary, BUILTINS["int64_type"]
        elif function_id in {BUILTINS[f"{name}_int64"] for name in COMPARISONS}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name, operator = next((name, operator) for name, operator in COMPARISONS.items()
                                  if function_id == BUILTINS[f"{name}_int64"])
            definitions = [BUILTINS[f"{name}_left_argument"], BUILTINS[f"{name}_right_argument"]]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
                if self.definition_types[definition] != BUILTINS["int64_type"]:
                    raise CompileError("Comparison arguments must be int64")
            left, right = self.arguments(argument_list, definitions, depth)
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            self.lines.append(f"    int64_t {temporary} = ({left} {operator} {right});")
            return temporary, BUILTINS["int64_type"]
        elif function_id in {BUILTINS[f"{name}_int64"] for name in BOOLEAN}:
            self.leaf(function_id, K.BUILTIN_FUNCTION)
            name, argument_names = next((name, arguments) for name, arguments in BOOLEAN.items()
                                        if function_id == BUILTINS[f"{name}_int64"])
            definitions = [BUILTINS[argument] for argument in argument_names]
            for definition in definitions:
                self.typed_definition(definition, K.ARGUMENT_DEFINITION)
                if self.definition_types[definition] != BUILTINS["int64_type"]:
                    raise CompileError("Boolean arguments must be int64")
            self.node(argument_list, K.ARGUMENT_LIST)
            args = self.children(argument_list)
            self.children(argument_list, (CONTAINMENT,) * len(args))
            if len(args) != len(definitions):
                raise CompileError(f"Argument list {argument_list} has an incorrect argument count: "
                                   f"expected {len(definitions)}, got {len(args)}")
            expressions = []
            for argument, definition in zip(args, definitions):
                self.node(argument, K.ARGUMENT)
                definition_id, expression_id = self.children(argument, (REFERENCE, CONTAINMENT))
                if definition_id != definition:
                    raise CompileError(f"Argument {argument} references the wrong definition: "
                                       f"expected {definition}, got {definition_id}")
                expressions.append((argument, expression_id))
            argument, expression_id = expressions[0]
            left, actual_type = self.expression(expression_id, depth + 1)
            if actual_type != BUILTINS["int64_type"]:
                raise CompileError(f"Argument {argument} has an incompatible type: expression {expression_id}, "
                                   f"expected type {BUILTINS['int64_type']}, got {actual_type}")
            temporary = f"v{self.next_temp}"
            self.next_temp += 1
            comparison = "==" if name == "not" else "!="
            self.lines.append(f"    int64_t {temporary} = ({left} {comparison} 0);")
            if len(expressions) == 2:
                self.lines.append(f"    if ({'!' if name == 'or' else ''}{temporary}) {{")
                argument, expression_id = expressions[1]
                right, actual_type = self.expression(expression_id, depth + 1)
                if actual_type != BUILTINS["int64_type"]:
                    raise CompileError(f"Argument {argument} has an incompatible type: expression {expression_id}, "
                                       f"expected type {BUILTINS['int64_type']}, got {actual_type}")
                self.lines.append(f"    {temporary} = ({right} != 0);")
                self.lines.append("    }")
            return temporary, BUILTINS["int64_type"]
        elif self.nodes[function_id][0] == K.EXTERNAL_FUNCTION:
            if self.language_version < 2:
                raise CompileError("External functions require language registry version 2")
            if function_id not in self.imports:
                raise CompileError(f"External function {function_id} has no library binding")
            library_id, external_id, source, bundle_version = self.imports[function_id]
            self.imports_used.add((library_id, external_id, source, bundle_version))
            entry = None
            if source == 1:
                from .stdlib import library_entry
                entry = library_entry(library_id, bundle_version)
                if entry is None:
                    raise CompileError(f"Unknown standard library {library_id}")
            if entry is not None and entry.get("abi") in NATIVE_LIBRARY_ABIS.values():
                function = next((item for item in entry["functions"]
                                 if item["external_id"] == external_id), None)
                if function is None:
                    raise CompileError(f"Unknown standard function {library_id}:{external_id}")
                self.node(function_id, K.EXTERNAL_FUNCTION)
                prototype, = self.children(function_id, (CONTAINMENT,))
                definitions = self.prototype(prototype, 1, None)
                types = {"int64": BUILTINS["int64_type"], "text": BUILTINS["text_type"],
                         "bytes": BUILTINS["bytes_type"], "float64": BUILTINS["float64_type"]}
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
                self.uses_numeric_buffer |= entry["abi"] == "gubid-numeric-buffer-v1"
                self.uses_positioned_file |= entry["abi"] == "gubid-positioned-file-v1"
                self.uses_process |= entry["abi"] == "gubid-process-v1"
            else:
                self.node(function_id, K.EXTERNAL_FUNCTION)
                children = self.children(function_id)
                if children:
                    if source == 1:
                        raise CompileError("This standard function does not support a typed prototype")
                    prototype, = self.children(function_id, (CONTAINMENT,))
                    definitions = self.prototype(prototype, 1, None)
                    if len(set(definitions)) != len(definitions):
                        raise CompileError(f"External function {function_id} has duplicate arguments")
                    expected = [self.definition_types[item] for item in definitions]
                    result_type, = self.prototype_returns[prototype]
                    if (self.language_version < 22
                            and any(self.contains_handle(item) for item in (*expected, result_type))):
                        raise CompileError("Handle library signatures require language registry version 22")
                    values = self.arguments(argument_list, definitions, depth)
                    prefix = ", ".join(values)
                    call = f"gubid_lib_{library_id}_fn_{external_id}({prefix}{', ' if prefix else ''}&{{}})"
                    self.external_signatures[(library_id, external_id)] = (expected, result_type)
                else:
                    self.arguments(argument_list, [], depth)
                    call = f"gubid_lib_{library_id}_fn_{external_id}(&{{}})"
                    expected, result_type = [], BUILTINS["int64_type"]
                if source == 0:
                    key = (library_id, external_id)
                    signature = (tuple(expected), result_type)
                    if key in self.user_signatures and self.user_signatures[key] != signature:
                        raise CompileError(f"Conflicting signatures for external function {library_id}:{external_id}")
                    self.user_signatures[key] = signature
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
            f"    if (gubid_try({call.replace('{}', temporary)})) goto {self.error_label};",
        ])
        return temporary, result_type

    def float64_operation(self, function_id, argument_list, depth):
        name = next(name for name in FLOAT64_OPERATIONS if BUILTINS[name] == function_id)
        argument_names, source, result = FLOAT64_OPERATIONS[name]
        definitions = [BUILTINS[argument] for argument in argument_names]
        for definition in definitions:
            self.typed_definition(definition, K.ARGUMENT_DEFINITION)
            if self.definition_types[definition] != BUILTINS[source]:
                raise CompileError(f"{name} arguments must be {source.removesuffix('_type')}")
        values = self.arguments(argument_list, definitions, depth)
        result_type = BUILTINS[result]
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        if name in FLOAT64_HELPERS:
            self.uses_float64.add(name)
            self.lines.extend([
                f"    {self.c_type(result_type)} {temporary};",
                f"    if (gubid_try(gubid_{name}({', '.join(values)}, &{temporary}))) "
                f"goto {self.error_label};",
            ])
        elif len(values) == 2:
            operator = COMPARISONS[name.removesuffix("_float64")]
            self.lines.append(f"    int64_t {temporary} = ({values[0]} {operator} {values[1]});")
        else:
            self.lines.append(f"    double {temporary} = (double){values[0]};")
        return temporary, result_type

    def c_type(self, type_id):
        if type_id in self.aggregate_types:
            return f"gubid_aggregate_{type_id}"
        if type_id in HANDLE_TYPES:
            return "int64_t"
        return {BUILTINS["int64_type"]: "int64_t", BUILTINS["text_type"]: "gubid_text",
                BUILTINS["bytes_type"]: "gubid_bytes", BUILTINS["float64_type"]: "double"}[type_id]

    def signature_type(self, type_id):
        if type_id in self.variant_cases:
            raise CompileError("Variant types cannot cross library boundaries yet")
        if type_id in self.aggregate_types:
            return ("aggregate", tuple(self.signature_type(field) for field in self.aggregate_types[type_id]))
        return type_id

    def contains_handle(self, type_id):
        pending, seen = [type_id], set()
        while pending:
            current = pending.pop()
            if current in HANDLE_TYPES:
                return True
            if current not in seen:
                seen.add(current)
                pending.extend(self.aggregate_types.get(current, ()))
        return False

    def external_signature(self, signature):
        parameters, result = signature
        return tuple(self.signature_type(item) for item in parameters), self.signature_type(result)

    def checked_call(self, node_id, depth):
        if self.language_version < 16:
            raise CompileError("Checked buffer calls require language registry version 16")
        self.node(node_id, K.CHECKED_FUNCTION_CALL)
        function_id, argument_list = self.children(node_id, (REFERENCE, CONTAINMENT))
        self.node(function_id, K.EXTERNAL_FUNCTION)
        binding = self.imports.get(function_id)
        if binding is None or binding[2] != 1:
            raise CompileError(f"Checked call {node_id} requires a standard buffer function")
        library_id, external_id, source, bundle_version = binding
        rule = CHECKED_BUFFER_OPERATIONS.get((library_id, external_id))
        file_rule = CHECKED_FILE_OPERATIONS.get(external_id) if library_id == 6 else None
        if rule is None and file_rule is None:
            raise CompileError(f"Checked call {node_id} targets an unsupported buffer function")
        if file_rule is not None:
            if self.language_version < 19:
                raise CompileError("Checked positioned files require language registry version 19")
            if external_id in (22, 23, 24) and self.language_version < 20:
                raise CompileError("Checked journal operations require language registry version 20")
            if external_id == 25 and self.language_version < 21:
                raise CompileError("Optional file handles require language registry version 21")
            typed_names, result_name = file_rule
            expected = [BUILTINS[f"{name}_type"] for name in typed_names]
            result_type = BUILTINS[f"{result_name}_type"]
            parameter_names = ["int64" if item in HANDLE_TYPES else name
                               for item, name in zip(expected, typed_names)]
            result_abi = "int64" if result_type in HANDLE_TYPES else result_name
        else:
            if (library_id, external_id) == (6, 20) and self.language_version < 18:
                raise CompileError("Checked byte-buffer copies require language registry version 18")
            handle_name, positions, returns_handle, count = rule
            parameter_names = ["int64"] * count
            if (library_id, external_id) == (6, 20):
                parameter_names[2] = "bytes"
            handle_type = BUILTINS[handle_name]
            expected = [handle_type if index in positions else BUILTINS[f"{name}_type"]
                        for index, name in enumerate(parameter_names)]
            result_type = handle_type if returns_handle else BUILTINS["int64_type"]
            result_abi = "int64"
        count = len(parameter_names)
        parameter_types = [BUILTINS[f"{name}_type"] for name in parameter_names]
        from .stdlib import library_entry
        entry = library_entry(library_id, bundle_version)
        function = (next((item for item in entry["functions"] if item["external_id"] == external_id), None)
                    if entry is not None else None)
        if (function is None or function["parameters"] != parameter_names
                or function["result"] != result_abi):
            raise CompileError(f"Checked call {node_id} has an incompatible standard signature")
        prototype, = self.children(function_id, (CONTAINMENT,))
        definitions = self.prototype(prototype, 1, count)
        if (len(set(definitions)) != len(definitions)
                or [self.definition_types[item] for item in definitions] != parameter_types
                or self.prototype_returns[prototype] != [BUILTINS[f"{result_abi}_type"]]):
            raise CompileError(f"Checked call {node_id} has an incompatible prototype")
        for type_id in (*expected, result_type):
            if type_id in HANDLE_TYPES:
                if type_id not in self.nodes:
                    raise CompileError(f"Checked call {node_id} takes typed handles (built-in type {type_id}), "
                                       "which this program does not have; for handles kept as int64, "
                                       "use an ordinary call")
                self.value_type(type_id)
        values = self.arguments(argument_list, definitions, depth, expected)
        self.imports_used.add((library_id, external_id, source, bundle_version))
        self.external_signatures[(library_id, external_id)] = (
            parameter_types, BUILTINS[f"{result_abi}_type"])
        self.uses_numeric_buffer |= library_id == 5
        self.uses_positioned_file |= library_id == 6
        temporary = f"v{self.next_temp}"
        self.next_temp += 1
        arguments = ", ".join(values)
        self.lines.extend([
            f"    {self.c_type(result_type)} {temporary};",
            f"    if (gubid_try(gubid_lib_{library_id}_fn_{external_id}"
            f"({arguments}{', ' if arguments else ''}&{temporary}))) goto {self.error_label};",
        ])
        return temporary, result_type

    def exception_type(self, node_id, seen=None):
        if self.profile == "library" and node_id > RESERVED_NODE_ID_MAX:
            raise CompileError("User-defined exception identities across library boundaries are not supported")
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
        initial = (" = 0" if result_type in (BUILTINS["int64_type"], BUILTINS["float64_type"], *HANDLE_TYPES) else
                   "" if result_type in self.aggregate_types else " = {NULL, 0}")
        self.lines.insert(insertion, (
            f"    {self.c_type(result_type)} {result}{initial}; "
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
                               "    gubid_error = 0;", "    gubid_trace_count = 0;", "    gubid_failed = 0;"])
            self.error_label = final_label
            value, actual_type = self.expression(handler, depth + 1)
            if actual_type != result_type:
                raise CompileError(f"Catch result type does not match try expression: handler {handler}, "
                                   f"expected type {result_type}, got {actual_type}")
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

    def control_arguments(self, list_id, names):
        self.node(list_id, K.ARGUMENT_LIST)
        arguments = self.children(list_id)
        self.children(list_id, (CONTAINMENT,) * len(arguments))
        if len(arguments) != len(names):
            raise CompileError(f"Argument list {list_id} has an incorrect argument count: "
                               f"expected {len(names)}, got {len(arguments)}")
        values = []
        for argument, name in zip(arguments, names):
            definition = BUILTINS[name]
            self.leaf(definition, K.ARGUMENT_DEFINITION)
            self.node(argument, K.ARGUMENT)
            actual, value = self.children(argument, (REFERENCE, CONTAINMENT))
            if actual != definition:
                raise CompileError(f"Argument {argument} references the wrong definition: "
                                   f"expected {definition}, got {actual}")
            values.append(value)
        return values

    def transfer(self, statement, target_depth):
        if len(self.cleanup_frames) > target_depth:
            frame = self.cleanup_frames[-1]
            key = (statement, target_depth)
            if key not in frame["actions"]:
                frame["actions"][key] = len(frame["actions"]) + 1
            self.lines.append(
                f"    {frame['flow']} = {frame['actions'][key]}; goto {frame['finish']};"
            )
        else:
            self.lines.append(f"    {statement}")

    def scoped_cleanup(self, argument_list, ghost, ghost_arguments, depth):
        body, final = self.control_arguments(argument_list, (
            "scoped_body_argument", "scoped_finally_argument"))
        number = self.next_temp
        self.next_temp += 1
        body_error = f"scope_body_error_{number}"
        cleanup_error = f"scope_cleanup_error_{number}"
        previous_error = f"scope_previous_error_{number}"
        flow = f"scope_flow_{number}"
        finish = f"scope_finish_{number}"
        previous_label = self.error_label
        frame = {"flow": flow, "finish": finish, "actions": {}}
        self.lines.extend([
            "    {", f"    int64_t {previous_error} = 0; int {flow} = 0;",
            f"    if (0) goto {body_error};", f"    if (0) goto {finish};",
            f"    if (0) goto {cleanup_error};",
            "    {",
        ])
        self.cleanup_frames.append(frame)
        self.error_label = body_error
        self.block(body, ghost, ghost_arguments, depth + 1)
        self.cleanup_frames.pop()
        self.lines.extend([
            "    }", f"    goto {finish};", f"    {body_error}: ;",
            f"    {previous_error} = gubid_error; gubid_error = 0;", f"    {finish}: ;", "    {",
        ])
        self.error_label = cleanup_error
        previous_cleanup, self.in_cleanup = self.in_cleanup, True
        self.block(final, ghost, ghost_arguments, depth + 1)
        self.in_cleanup = previous_cleanup
        self.error_label = previous_label
        self.lines.extend([
            "    }", f"    {cleanup_error}: ;",
            f"    if (gubid_error) goto {previous_label};",
            f"    if ({previous_error}) {{ gubid_error = {previous_error}; goto {previous_label}; }}",
            f"    (void){flow};",
        ])
        for (statement, target_depth), action in frame["actions"].items():
            self.lines.append(f"    if ({flow} == {action}) {{")
            self.transfer(statement, target_depth)
            self.lines.append("    }")
        self.lines.append("    }")

    def try_statement(self, argument_list, ghost, ghost_arguments, depth):
        body, catches, final = self.control_arguments(argument_list, (
            "try_body_argument", "try_catches_argument", "try_finally_argument"))
        self.node(catches, K.CATCH_LIST)
        clauses = self.children(catches)
        self.children(catches, (CONTAINMENT,) * len(clauses))
        if not clauses:
            raise CompileError("Try requires at least one catch clause")
        number = self.next_temp
        self.next_temp += 1
        handler, handler_error = f"statement_catch_{number}", f"statement_catch_error_{number}"
        final_error = f"statement_finally_error_{number}"
        previous_error = f"statement_previous_error_{number}"
        flow, finish = f"statement_flow_{number}", f"statement_finish_{number}"
        previous_label = self.error_label
        frame = {"flow": flow, "finish": finish, "actions": {}}
        self.lines.extend([
            "    {", f"    int64_t {previous_error} = 0; int {flow} = 0;",
            f"    if (0) goto {handler};", f"    if (0) goto {handler_error};",
            f"    if (0) goto {finish};", f"    if (0) goto {final_error};", "    {",
        ])
        self.cleanup_frames.append(frame)
        self.error_label = handler
        self.block(body, ghost, ghost_arguments, depth + 1)
        self.lines.extend(["    }", f"    goto {finish};", f"    {handler}: ;"])
        self.uses_catch = True
        for clause in clauses:
            self.node(clause, K.CATCH)
            caught, block = self.children(clause, (REFERENCE, CONTAINMENT))
            self.exception_type(caught)
            self.lines.extend([f"    if (gubid_is_a(gubid_error, INT64_C({caught}))) {{",
                               "    gubid_error = 0;", "    gubid_trace_count = 0;", "    gubid_failed = 0;", "    {"])
            self.error_label = handler_error
            self.block(block, ghost, ghost_arguments, depth + 1)
            self.lines.extend(["    }", f"    goto {finish};", "    }"])
        self.lines.extend([f"    {handler_error}: ;",
                           f"    {previous_error} = gubid_error; gubid_error = 0;",
                           f"    {finish}: ;", "    {"])
        self.cleanup_frames.pop()
        self.error_label = final_error
        previous_cleanup, self.in_cleanup = self.in_cleanup, True
        self.block(final, ghost, ghost_arguments, depth + 1)
        self.in_cleanup = previous_cleanup
        self.error_label = previous_label
        self.lines.extend([
            "    }", f"    {final_error}: ;",
            f"    if (gubid_error) goto {previous_label};",
            f"    if ({previous_error}) {{ gubid_error = {previous_error}; goto {previous_label}; }}",
            f"    (void){flow};",
        ])
        for (statement, target_depth), action in frame["actions"].items():
            self.lines.append(f"    if ({flow} == {action}) {{")
            self.transfer(statement, target_depth)
            self.lines.append("    }")
        self.lines.append("    }")

    def block(self, node_id, ghost, ghost_arguments, depth=0, function_body=False, preserve_locals=False):
        if depth > 100:
            raise CompileError("Block nesting exceeds the prototype limit of 100")
        self.node(node_id, K.BLOCK)
        statements = self.children(node_id)
        self.children(node_id, (CONTAINMENT,) * len(statements))
        if function_body:
            if self.language_version < 5 and len(statements) != 1:
                raise CompileError("Multiple statements require language registry version 5")
            if not statements:
                raise CompileError(f"Block {node_id} must end with its function's return ghost; "
                                   "an empty body is unimplemented and needs --allow-unimplemented")
            if self.nodes[statements[-1]][0] != K.FUNCTION_CALL:
                raise CompileError(f"Block {node_id} must end with its function's return ghost")
            target, _ = self.children(statements[-1], (REFERENCE, CONTAINMENT))
            if target != ghost:
                raise CompileError(f"Block {node_id} must end with its function's return ghost")
        outer_locals = self.locals.copy()
        for statement in statements:
            kind = self.nodes[statement][0]
            if kind in (K.CHECKED_FUNCTION_CALL, K.REQUIRE):
                value, _ = self.expression(statement)
                self.lines.append(f"    (void)({value});")
                continue
            if kind in (K.VARIABLE_DEFINITION, K.VARIABLE_ASSIGNMENT):
                if self.language_version < 5:
                    raise CompileError("Variables require language registry version 5")
                self.node(statement, kind)
                if kind == K.VARIABLE_DEFINITION:
                    variable, initializer = self.children(statement, (CONTAINMENT, CONTAINMENT))
                    self.node(variable, K.VARIABLE)
                    type_id, = self.children(variable, (REFERENCE,))
                    self.value_type(type_id)
                    if type_id == BUILTINS["text_type"] and self.language_version < 3:
                        raise CompileError("Text values require language registry version 3")
                    if variable in self.declared_locals:
                        raise CompileError(f"Variable {variable} is declared more than once")
                    value, actual_type = self.expression(initializer)
                    if actual_type != type_id:
                        raise CompileError(f"Variable {variable} has an incompatible initializer: "
                                           f"expression {initializer}, expected type {type_id}, got {actual_type}")
                    self.declared_locals.add(variable)
                    self.locals[variable] = type_id
                    self.lines.append(f"    {self.c_type(type_id)} local_{variable} = {value};")
                else:
                    variable, expression = self.children(statement, (REFERENCE, CONTAINMENT))
                    if variable not in self.locals:
                        raise CompileError(f"Assignment {statement} targets an out-of-scope variable {variable}")
                    value, actual_type = self.expression(expression)
                    if actual_type != self.locals[variable]:
                        raise CompileError(f"Assignment {statement} has an incompatible type: expression {expression}, "
                                           f"expected type {self.locals[variable]}, got {actual_type}")
                    self.lines.append(f"    local_{variable} = {value};")
                self.lines.append(f"    (void)local_{variable};")
                continue
            if kind == K.MATCH:
                self.match(statement, ghost, ghost_arguments, depth)
                continue
            self.node(statement, K.FUNCTION_CALL)
            target, argument_list = self.children(statement, (REFERENCE, CONTAINMENT))
            if target == ghost:
                if self.in_cleanup:
                    raise CompileError("Control transfer from a cleanup block is not supported")
                result, = self.arguments(argument_list, ghost_arguments, 0)
                self.lines.append(f"    *result = {result};")
                self.transfer("return 0;", 0)
            elif target in self.loop_ghosts:
                if self.in_cleanup:
                    raise CompileError("Control transfer from a cleanup block is not supported")
                self.arguments(argument_list, [], 0)
                statement, target_depth = self.loop_ghosts[target]
                self.transfer(statement, target_depth)
            elif self.nodes[target][0] == K.GHOST_FUNCTION:
                raise CompileError(f"Ghost function {target} is out of scope")
            elif target in (BUILTINS["if_then_else"], BUILTINS["while_loop"], BUILTINS["for_loop"],
                             BUILTINS["scoped_cleanup"], BUILTINS["try_statement"]):
                self.leaf(target, K.BUILTIN_FUNCTION)
                if target == BUILTINS["scoped_cleanup"]:
                    self.scoped_cleanup(argument_list, ghost, ghost_arguments, depth)
                elif target == BUILTINS["try_statement"]:
                    self.try_statement(argument_list, ghost, ghost_arguments, depth)
                elif target == BUILTINS["if_then_else"]:
                    condition, then, otherwise = self.control_arguments(argument_list, (
                        "if_condition_argument", "if_then_argument", "if_else_argument"))
                    value, value_type = self.expression(condition)
                    if value_type != BUILTINS["int64_type"]:
                        raise CompileError(f"If condition must be int64: expression {condition}, got type {value_type}")
                    self.lines.append(f"    if ({value} != 0) {{")
                    self.block(then, ghost, ghost_arguments, depth + 1)
                    self.lines.append("    } else {")
                    self.block(otherwise, ghost, ghost_arguments, depth + 1)
                    self.lines.append("    }")
                elif target == BUILTINS["for_loop"]:
                    before, after, condition, body, break_ghost, continue_ghost = self.control_arguments(
                        argument_list, ("for_before_argument", "for_after_argument", "for_condition_argument",
                                        "for_body_argument", "for_break_argument", "for_continue_argument"))
                    if (break_ghost == continue_ghost or ghost in (break_ghost, continue_ghost)
                            or break_ghost in self.loop_ghosts or continue_ghost in self.loop_ghosts):
                        raise CompileError("Loop ghost functions must be distinct")
                    for loop_ghost in (break_ghost, continue_ghost):
                        self.node(loop_ghost, K.GHOST_FUNCTION)
                        prototype, = self.children(loop_ghost, (CONTAINMENT,))
                        self.prototype(prototype, 0, 0)
                    number = self.next_temp
                    self.next_temp += 1
                    loop_continue, loop_break = f"loop_continue_{number}", f"loop_break_{number}"
                    previous_locals = self.locals.copy()
                    self.lines.append("    {")
                    self.block(before, ghost, ghost_arguments, depth + 1, preserve_locals=True)
                    self.lines.extend([
                        f"    if (0) goto {loop_continue};", f"    if (0) goto {loop_break};", "    for (;;) {",
                    ])
                    value, value_type = self.expression(condition)
                    if value_type != BUILTINS["int64_type"]:
                        raise CompileError(f"For condition must be int64: expression {condition}, got type {value_type}")
                    self.lines.append(f"    if ({value} == 0) break;")
                    previous_ghosts = self.loop_ghosts
                    target_depth = len(self.cleanup_frames)
                    self.loop_ghosts = {
                        break_ghost: (f"goto {loop_break};", target_depth),
                        continue_ghost: (f"goto {loop_continue};", target_depth),
                    }
                    self.block(body, ghost, ghost_arguments, depth + 1)
                    self.loop_ghosts = {}
                    self.lines.append(f"    {loop_continue}: ;")
                    self.block(after, ghost, ghost_arguments, depth + 1)
                    self.loop_ghosts = previous_ghosts
                    self.lines.extend(["    }", f"    {loop_break}: ;", "    }"])
                    self.locals = previous_locals
                else:
                    condition, body, break_ghost, continue_ghost = self.control_arguments(
                        argument_list, ("while_condition_argument", "while_body_argument",
                                        "while_break_argument", "while_continue_argument"))
                    if (break_ghost == continue_ghost or ghost in (break_ghost, continue_ghost)
                            or break_ghost in self.loop_ghosts or continue_ghost in self.loop_ghosts):
                        raise CompileError("Loop ghost functions must be distinct")
                    for loop_ghost in (break_ghost, continue_ghost):
                        self.node(loop_ghost, K.GHOST_FUNCTION)
                        prototype, = self.children(loop_ghost, (CONTAINMENT,))
                        self.prototype(prototype, 0, 0)
                    number = self.next_temp
                    self.next_temp += 1
                    loop_continue, loop_break = f"loop_continue_{number}", f"loop_break_{number}"
                    self.lines.extend([
                        f"    if (0) goto {loop_continue};", f"    if (0) goto {loop_break};",
                        "    for (;;) {", f"    {loop_continue}: ;",
                    ])
                    value, value_type = self.expression(condition)
                    if value_type != BUILTINS["int64_type"]:
                        raise CompileError(f"While condition must be int64: expression {condition}, got type {value_type}")
                    self.lines.append(f"    if ({value} == 0) break;")
                    previous_ghosts = self.loop_ghosts
                    target_depth = len(self.cleanup_frames)
                    self.loop_ghosts = {
                        break_ghost: (f"goto {loop_break};", target_depth),
                        continue_ghost: (f"goto {loop_continue};", target_depth),
                    }
                    self.block(body, ghost, ghost_arguments, depth + 1)
                    self.loop_ghosts = previous_ghosts
                    self.lines.append("    }")
                    self.lines.append(f"    {loop_break}: ;")
            else:
                value, _ = self.expression(statement)
                self.lines.append(f"    (void)({value});")
        if not preserve_locals:
            self.locals = outer_locals

    def function(self, function_id):
        if function_id in self.functions or function_id in self.compiling:
            return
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
        if self.allow_unimplemented and self.nodes[block][0] == K.BLOCK and not self.children(block):
            self.node(block, K.BLOCK)
            self.unimplemented.append(function_id)
            params = "".join(f"{self.c_type(self.definition_types[definition])} p{index}, "
                             for index, definition in enumerate(definitions))
            unused = "".join(f"    (void)p{index};\n" for index in range(len(definitions)))
            self.functions[function_id] = (
                f"static int64_t gubid_fn_{function_id}({params}{self.c_type(return_type)} *result) {{\n"
                + unused + "    (void)result;\n"
                + f'    fputs("GUBID error: function {function_id} is not implemented\\n", stderr);\n'
                + "    exit(1);\n}\n"
            )
            self.compiling.remove(function_id)
            return
        saved_lines, self.lines = self.lines, []
        saved_error_label, self.error_label = self.error_label, f"function_error_{function_id}"
        saved_parameters, self.parameters = self.parameters, {
            definition: f"p{index}" for index, definition in enumerate(definitions)
        }
        saved_locals, self.locals = self.locals, {}
        saved_declared, self.declared_locals = self.declared_locals, set()
        saved_ghosts, self.loop_ghosts = self.loop_ghosts, {}
        saved_frames, self.cleanup_frames = self.cleanup_frames, []
        saved_cleanup, self.in_cleanup = self.in_cleanup, False
        self.block(block, ghost, ghost_arguments, function_body=True)
        statements = "\n".join(self.lines)
        self.lines = saved_lines
        self.parameters = saved_parameters
        self.locals = saved_locals
        self.declared_locals = saved_declared
        self.loop_ghosts = saved_ghosts
        self.cleanup_frames = saved_frames
        self.in_cleanup = saved_cleanup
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
            + f"    {function_error}: return gubid_raised(__func__, gubid_error);\n}}\n"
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
        helper += "".join(ARITHMETIC_HELPERS[name] for name in sorted(self.uses_arithmetic)).replace(
            "DIVISION_BY_ZERO_ID", str(BUILTINS["division_by_zero_exception"]))
        helper += "".join(float64_helper(name) for name in sorted(self.uses_float64))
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
                    f"extern int64_t gubid_lib_{library_id}_fn_{external_id}(int64_t *result);\n"
                )
        if self.uses_io:
            external_prototypes += "extern void gubid_io_cleanup(void);\n"
        if self.uses_bytes:
            external_prototypes += "extern void gubid_bytes_cleanup(void);\n"
        if self.uses_binary_file:
            external_prototypes += "extern void gubid_binary_file_cleanup(void);\n"
        if self.uses_numeric_buffer:
            external_prototypes += "extern void gubid_numeric_buffer_cleanup(void);\n"
        if self.uses_positioned_file:
            external_prototypes += "extern void gubid_positioned_file_cleanup(void);\n"
        if self.uses_process:
            external_prototypes += "extern void gubid_process_cleanup(void);\n"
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
            + ("#include <stdlib.h>\n" if self.unimplemented else "")
            + "typedef struct { const unsigned char *data; size_t length; } gubid_text;\n"
            + "typedef struct { const unsigned char *data; size_t length; } gubid_bytes;\n"
            + TRACE_HELPERS
            + "".join(self.typedef(type_id) for type_id in self.aggregate_types)
            + helper + matcher + "\n" + external_prototypes + prototypes + "\n" + functions
        )

    def compile(self):
        self.function(self.entry)
        if self.signatures[self.entry] or self.return_types[self.entry] != BUILTINS["int64_type"]:
            raise CompileError("Entry must take no arguments and return int64")
        command = any(library_id == 84 and source == 1
                      for library_id, _, source, _ in self.imports_used)
        return (
            self.render() + "\n" + REPORT_HELPERS + "\nint main(void) {\n"
            + "    int64_t result;\n"
            + f"    int64_t error = gubid_fn_{self.entry}(&result);\n"
            + "    if (error) {\n"
            + f"        if (error == 1 || error == INT64_C({BUILTINS['overflow_exception']}))\n"
            + '            fputs("GUBID error: int64 overflow", stderr);\n'
            + '        else fprintf(stderr, "GUBID error: exception %" PRId64 "%s", error, gubid_exception_name(error));\n'
            + "        gubid_print_trace();\n"
            + ("        gubid_io_cleanup();\n" if self.uses_io else "")
            + ("        gubid_bytes_cleanup();\n" if self.uses_bytes else "")
            + ("        gubid_binary_file_cleanup();\n" if self.uses_binary_file else "")
            + ("        gubid_numeric_buffer_cleanup();\n" if self.uses_numeric_buffer else "")
            + ("        gubid_positioned_file_cleanup();\n" if self.uses_positioned_file else "")
            + ("        gubid_process_cleanup();\n" if self.uses_process else "")
            + "        /* gubid dependency cleanup */\n"
            + "        return 1;\n"
            + "    }\n"
            # A program that imports the process library writes its own output;
            # its result is the exit status instead of being printed.
            + ('    if (result < 0 || result > 255) {\n'
               '        fprintf(stderr, "GUBID error: exit status %" PRId64 " is outside 0..255\\n", result);\n'
               '        result = 1;\n'
               '    }\n' if command else '    printf("%" PRId64 "\\n", result);\n')
            + ("    gubid_io_cleanup();\n" if self.uses_io else "")
            + ("    gubid_bytes_cleanup();\n" if self.uses_bytes else "")
            + ("    gubid_binary_file_cleanup();\n" if self.uses_binary_file else "")
            + ("    gubid_numeric_buffer_cleanup();\n" if self.uses_numeric_buffer else "")
            + ("    gubid_positioned_file_cleanup();\n" if self.uses_positioned_file else "")
            + ("    gubid_process_cleanup();\n" if self.uses_process else "")
            + "    /* gubid dependency cleanup */\n"
            + ("    return (int)result;\n}\n" if command else "    return 0;\n}\n")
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
            signature = [self.definition_types[item] for item in self.signatures[node_id]]
            for item in (*signature, self.return_types[node_id]):
                self.signature_type(item)
            if (self.language_version < 22
                    and any(self.contains_handle(item) for item in (*signature, self.return_types[node_id]))):
                raise CompileError("Handle library signatures require language registry version 22")
        wrappers = "".join(
            f"\nint64_t gubid_lib_{self.library_id}_fn_{external_id}("
            + "".join(f"{self.c_type(self.definition_types[definition])} p{index}, "
                      for index, definition in enumerate(self.signatures[node_id]))
            + f"{self.c_type(self.return_types[node_id])} *result) {{\n"
            + f"    return gubid_fn_{node_id}("
            + "".join(f"p{index}, " for index in range(len(self.signatures[node_id])))
            + "result);\n}\n"
            for node_id, external_id in self.exports
        )
        return self.render() + wrappers

    def c_header(self, connection):
        """C declarations of the exported functions, for callers outside GUBID."""
        def comment(node_id):
            row = connection.execute("SELECT intention FROM raw_nodes WHERE id = ?", (node_id,)).fetchone()
            text = " ".join(((row and row[0]) or "").split()).replace("*/", "* /")
            return f" /* {text} */" if text else ""

        needed = []

        def require(type_id):
            if type_id in self.aggregate_types and type_id not in needed:
                for field in self.aggregate_types[type_id]:
                    require(field)
                needed.append(type_id)

        declarations = []
        for node_id, external_id in sorted(self.exports, key=lambda item: item[1]):
            types = [self.definition_types[item] for item in self.signatures[node_id]]
            for type_id in (*types, self.return_types[node_id]):
                require(type_id)
            parameters = "".join(
                f"\n    {self.c_type(type_id)} p{index},{comment(definition)}"
                for index, (definition, type_id) in enumerate(zip(self.signatures[node_id], types)))
            declarations.append(
                f"\n/* Export {external_id}. */{comment(node_id)}\n"
                f"int64_t gubid_lib_{self.library_id}_fn_{external_id}({parameters}\n"
                f"    {self.c_type(self.return_types[node_id])} *result);\n")
        aggregates = "".join(self.typedef(type_id) for type_id in needed)
        errors = "".join(
            f"     {value} {name.removesuffix('_exception').replace('_', ' ')}\n"
            for value, name in sorted((value, name) for name, value in BUILTINS.items()
                                      if name.endswith("_exception")))
        guard = f"GUBID_LIBRARY_{self.library_id}_H"
        return (
            f"/* C interface of GUBID library {self.library_id}, generated by the build.\n\n"
            "   Every function returns 0 on success and sets *result; any other value is an\n"
            "   error and leaves *result unset. The value is 1 for int64 overflow, otherwise\n"
            "   the ID of the raised exception type:\n" + errors + " */\n"
            f"#ifndef {guard}\n#define {guard}\n\n#include <stddef.h>\n#include <stdint.h>\n\n"
            "#ifdef __cplusplus\nextern \"C\" {\n#endif\n\n"
            "#ifndef GUBID_VALUE_TYPES\n#define GUBID_VALUE_TYPES\n"
            "/* UTF-8 text and raw bytes, passed by value; not NUL-terminated. */\n"
            "typedef struct { const unsigned char *data; size_t length; } gubid_text;\n"
            "typedef struct { const unsigned char *data; size_t length; } gubid_bytes;\n"
            "#endif\n" + aggregates + "".join(declarations)
            + "\n#ifdef __cplusplus\n}\n#endif\n#endif\n"
        )


def compile_c(path, unimplemented=None):
    """Compile one consistent database snapshot to portable C source."""
    return compile_executable(path, unimplemented=unimplemented)[0]


def compile_executable(path, include_signatures=False, unimplemented=None):
    """Compile an executable.

    Passing a list as unimplemented allows empty function bodies, which fail only
    when called, and appends (function ID, intention) for each one.
    """
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        return _compile_executable_connection(connection, include_signatures=include_signatures,
                                              unimplemented=unimplemented)


def _compile_executable_connection(connection, *, include_signatures=False, unimplemented=None):
    compiler = _Compiler(connection)
    compiler.allow_unimplemented = unimplemented is not None
    source = compiler.compile()
    for function_id in sorted(compiler.unimplemented):
        unimplemented.append((function_id, connection.execute(
            "SELECT intention FROM raw_nodes WHERE id = ?", (function_id,)).fetchone()[0]))
    result = source, sorted(compiler.imports_used)
    signatures = {key: compiler.external_signature(value) for key, value in compiler.user_signatures.items()}
    return (*result, signatures) if include_signatures else result


def compile_library(path, bundle_version=None, include_signatures=False, include_dependencies=False,
                    header=None):
    """Passing a list as header appends the C header of the library to it."""
    with closing(sqlite3.connect(_uri(path, "ro"), uri=True)) as connection:
        connection.execute("BEGIN")
        _check_version(connection)
        return _compile_library_connection(connection, bundle_version=bundle_version,
                                           include_signatures=include_signatures,
                                           include_dependencies=include_dependencies, header=header)


def _compile_library_connection(connection, *, bundle_version=None, include_signatures=False,
                                include_dependencies=False, header=None):
    compiler = _Compiler(connection, "library")
    source = compiler.compile_library()
    if header is not None:
        header.append(compiler.c_header(connection))
    from .intention import library_document, metadata_source
    source += metadata_source(library_document(
        connection, compiler.library_id, compiler.language_version, compiler.exports,
        bundle_version=bundle_version
    ))
    result = source, compiler.library_id, sorted(external_id for _, external_id in compiler.exports)
    signatures = {
        external_id: compiler.external_signature((
            tuple(compiler.definition_types[item] for item in compiler.signatures[node_id]),
            compiler.return_types[node_id]))
        for node_id, external_id in compiler.exports
    }
    if include_signatures:
        result = (*result, signatures)
    if include_dependencies:
        imports = {key: compiler.external_signature(value) for key, value in compiler.user_signatures.items()}
        result = (*result, sorted(compiler.imports_used), imports)
    return result
