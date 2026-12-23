"""Generate the portable GUBID int64-vector library interchange document."""

import json
from gubid.spec import BUILTINS, NodeKind as K, RESERVED_NODE_ID_MAX


class Graph:
    def __init__(self):
        self.next_id = RESERVED_NODE_ID_MAX + 1
        self.nodes = []
        self.edges = []
        self.constants = []
        self.exports = []
        self.imports = []
        self.node(K.BUILTIN_TYPE, "Signed 64-bit values.", BUILTINS["int64_type"])
        self.node(K.BUILTIN_FUNCTION, "Checked signed addition.", BUILTINS["add_int64"])
        for name in ("add_left_argument", "add_right_argument"):
            self.node(K.ARGUMENT_DEFINITION, "Operand for checked addition.", BUILTINS[name])
            self.edge(BUILTINS[name], BUILTINS["int64_type"], 2, 0)
        for operation in ("subtract", "divide"):
            self.node(K.BUILTIN_FUNCTION, "Checked signed arithmetic.", BUILTINS[f"{operation}_int64"])
            for side in ("left", "right"):
                name = f"{operation}_{side}_argument"
                self.node(K.ARGUMENT_DEFINITION, "Operand for checked arithmetic.", BUILTINS[name])
                self.edge(BUILTINS[name], BUILTINS["int64_type"], 2, 0)
        for comparison in ("less", "equal"):
            self.node(K.BUILTIN_FUNCTION, "Compare signed integers.", BUILTINS[f"{comparison}_int64"])
            for side in ("left", "right"):
                name = f"{comparison}_{side}_argument"
                self.node(K.ARGUMENT_DEFINITION, "Operand for signed comparison.", BUILTINS[name])
                self.edge(BUILTINS[name], BUILTINS["int64_type"], 2, 0)
        self.node(K.BUILTIN_FUNCTION, "Select a branch from a condition.", BUILTINS["if_then_else"])
        for name in ("if_condition_argument", "if_then_argument", "if_else_argument"):
            self.node(K.ARGUMENT_DEFINITION, "Conditional control argument.", BUILTINS[name])
        self.node(K.BUILTIN_FUNCTION, "Repeat while a condition holds.", BUILTINS["while_loop"])
        for name in ("while_condition_argument", "while_body_argument",
                     "while_break_argument", "while_continue_argument"):
            self.node(K.ARGUMENT_DEFINITION, "Loop control argument.", BUILTINS[name])
        self.native = {}
        for external, count in ((1, 1), (2, 1), (3, 2), (4, 3), (5, 4),
                                (6, 5), (7, 1), (8, 2)):
            function = self.node(K.EXTERNAL_FUNCTION, f"Checked numeric-buffer operation {external}.")
            prototype, arguments = self.prototype(count)
            self.edge(function, prototype, 1, 0)
            self.imports.append({"local_node_id": function, "library_id": 5,
                                 "external_id": external, "source": 1, "bundle_version": 5})
            self.native[external] = function, arguments

    def node(self, kind, intention="", node_id=None):
        if node_id is None:
            node_id = self.next_id
            self.next_id += 1
        self.nodes.append({"id": node_id, "kind": int(kind), "intention": intention, "activated": 1})
        return node_id

    def edge(self, source, target, kind, position):
        self.edges.append({"id": len(self.edges) + 1, "source_id": source, "target_id": target,
                           "kind": kind, "position": position})

    def prototype(self, count, returns=1):
        proto = self.node(K.FUNCTION_PROTOTYPE)
        result_list = self.node(K.RETURN_DEFINITIONS_LIST)
        arg_list = self.node(K.ARGUMENT_DEFINITIONS_LIST)
        self.edge(proto, result_list, 1, 0)
        self.edge(proto, arg_list, 1, 1)
        if returns:
            result = self.node(K.RETURN_DEFINITION)
            self.edge(result_list, result, 1, 0)
            self.edge(result, BUILTINS["int64_type"], 2, 0)
        arguments = []
        for position in range(count):
            definition = self.node(K.ARGUMENT_DEFINITION)
            self.edge(arg_list, definition, 1, position)
            self.edge(definition, BUILTINS["int64_type"], 2, 0)
            arguments.append(definition)
        return proto, arguments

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
        node, arguments = self.node(K.FUNCTION_CALL), self.node(K.ARGUMENT_LIST)
        self.edge(node, function, 2, 0)
        self.edge(node, arguments, 1, 1)
        for position, (definition, value) in enumerate(zip(definitions, values)):
            argument = self.node(K.ARGUMENT)
            self.edge(arguments, argument, 1, position)
            self.edge(argument, definition, 2, 0)
            self.edge(argument, value, 1, 1)
        return node

    def buffer_call(self, external, *values):
        function, definitions = self.native[external]
        assert len(values) == len(definitions)
        return self.call(function, definitions, values)

    def add(self, left, right):
        return self.call(BUILTINS["add_int64"],
                         (BUILTINS["add_left_argument"], BUILTINS["add_right_argument"]),
                         (left, right))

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

    def less(self, left, right):
        return self.call(BUILTINS["less_int64"],
                         (BUILTINS["less_left_argument"], BUILTINS["less_right_argument"]),
                         (left, right))

    def equal(self, left, right):
        return self.call(BUILTINS["equal_int64"],
                         (BUILTINS["equal_left_argument"], BUILTINS["equal_right_argument"]),
                         (left, right))

    def branch(self, condition, then, otherwise=None):
        if otherwise is None:
            otherwise = self.node(K.BLOCK)
        return self.call(BUILTINS["if_then_else"],
                         tuple(BUILTINS[name] for name in (
                             "if_condition_argument", "if_then_argument", "if_else_argument")),
                         (condition, then, otherwise))

    def loop(self, condition, body):
        ghosts = []
        for _ in range(2):
            ghost = self.node(K.GHOST_FUNCTION)
            prototype, _ = self.prototype(0, returns=0)
            self.edge(ghost, prototype, 1, 0)
            ghosts.append(ghost)
        return self.call(BUILTINS["while_loop"],
                         tuple(BUILTINS[name] for name in (
                             "while_condition_argument", "while_body_argument",
                             "while_break_argument", "while_continue_argument")),
                         (condition, body, *ghosts))

    def function(self, external, count, intention, body):
        function = self.node(K.FUNCTION_DEFINITION, intention)
        proto, arguments = self.prototype(count)
        block = self.node(K.BLOCK, intention)
        ghost = self.node(K.GHOST_FUNCTION, "Return the completed operation's result.")
        ghost_proto, ghost_args = self.prototype(1, returns=0)
        self.edge(function, proto, 1, 0)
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
                          "language_version": 7, "library_id": 7}],
            "public_functions": self.exports, "raw_nodes": self.nodes, "edges": self.edges,
            "integer_constants": self.constants, "text_constants": [], "library_imports": self.imports,
        }


def build():
    graph = Graph()

    def value(arguments, position):
        return graph.argument_value(arguments[position])

    for external, native, count, description in (
        (1, 1, 1, "Create a zero-initialized vector of the requested length."),
        (2, 2, 1, "Return the vector length."),
        (3, 3, 2, "Read an element with checked bounds."),
        (4, 4, 3, "Replace an element with checked bounds."),
        (7, 8, 2, "Resize the vector; new elements are zero."),
        (8, 5, 4, "Fill a checked range with a value."),
        (9, 6, 5, "Copy a checked range, including overlapping ranges."),
        (10, 7, 1, "Release a vector handle."),
    ):
        graph.function(external, count, description,
                       lambda block, args, native=native: (
                           graph.buffer_call(native, *(value(args, index) for index in range(len(args)))), 0))

    def push(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Remember the old length before extending the vector.")
        new_length = graph.add(graph.local_value(length), graph.constant(1))
        graph.edge(block, graph.buffer_call(8, value(args, 0), new_length), 1, 1)
        return graph.buffer_call(4, value(args, 0), graph.local_value(length), value(args, 1)), 2

    def pop(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Remember the length to identify the last element.")
        index = graph.declare(block, 1, graph.add(graph.local_value(length), graph.constant(-1)),
                              "The last index is negative when the vector is empty.")
        result = graph.declare(block, 2, graph.buffer_call(3, value(args, 0), graph.local_value(index)),
                               "Read the element before shortening the vector.")
        graph.edge(block, graph.buffer_call(8, value(args, 0), graph.local_value(index)), 1, 3)
        return graph.local_value(result), 4

    graph.function(5, 2, "Append a value after extending the vector.", push)
    graph.function(6, 1, "Remove and return the final value; reject an empty vector.", pop)
    graph.function(11, 1, "Remove all values while retaining the vector handle.",
                   lambda block, args: (graph.buffer_call(8, value(args, 0), graph.constant(0)), 0))

    def insert(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Preserve the old length while shifting elements.")
        graph.edge(block, graph.buffer_call(
            6, value(args, 0), value(args, 1), value(args, 0), value(args, 1), graph.constant(0)), 1, 1)
        graph.edge(block, graph.buffer_call(
            8, value(args, 0), graph.add(graph.local_value(length), graph.constant(1))), 1, 2)
        cursor = graph.declare(block, 3, graph.local_value(length),
                               "Walk backwards so each move preserves the remaining elements.")
        loop_body = graph.node(K.BLOCK, "Shift each existing element right by one.")
        previous = graph.declare(loop_body, 0, graph.add(graph.local_value(cursor), graph.constant(-1)),
                                 "Identify the element before the current position.")
        item = graph.buffer_call(3, value(args, 0), graph.local_value(previous))
        graph.edge(loop_body, graph.buffer_call(4, value(args, 0), graph.local_value(cursor), item), 1, 1)
        graph.edge(loop_body, graph.assign(cursor, graph.local_value(previous)), 1, 2)
        graph.edge(block, graph.loop(graph.less(value(args, 1), graph.local_value(cursor)), loop_body), 1, 4)
        return graph.buffer_call(4, value(args, 0), value(args, 1), value(args, 2)), 5

    def remove(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Capture the original length before removal.")
        result = graph.declare(block, 1, graph.buffer_call(3, value(args, 0), value(args, 1)),
                               "Validate the index and retain the removed value.")
        last = graph.declare(block, 2, graph.add(graph.local_value(length), graph.constant(-1)),
                             "Identify the final original element.")
        cursor = graph.declare(block, 3, value(args, 1),
                               "Walk forwards so each shift preserves unread elements.")
        loop_body = graph.node(K.BLOCK, "Shift subsequent elements left by one.")
        next_index = graph.declare(loop_body, 0, graph.add(graph.local_value(cursor), graph.constant(1)),
                                   "Identify the next element to retain.")
        item = graph.buffer_call(3, value(args, 0), graph.local_value(next_index))
        graph.edge(loop_body, graph.buffer_call(4, value(args, 0), graph.local_value(cursor), item), 1, 1)
        graph.edge(loop_body, graph.assign(cursor, graph.local_value(next_index)), 1, 2)
        graph.edge(block, graph.loop(graph.less(graph.local_value(cursor), graph.local_value(last)), loop_body), 1, 4)
        graph.edge(block, graph.buffer_call(8, value(args, 0), graph.local_value(last)), 1, 5)
        return graph.local_value(result), 6

    graph.function(12, 3, "Insert a value at a checked position, shifting later values.", insert)
    graph.function(13, 2, "Remove and return a checked element, shifting later values.", remove)

    def aggregate(block, args, mode):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Capture the length before scanning.")
        initial = (graph.constant(0) if mode == "sum" else
                   graph.buffer_call(3, value(args, 0), graph.constant(0)))
        result = graph.declare(block, 1, initial, "Keep the aggregate while scanning.")
        cursor = graph.declare(block, 2, graph.constant(0 if mode == "sum" else 1),
                               "Visit the remaining vector elements in order.")
        loop_body = graph.node(K.BLOCK, "Accumulate or compare the next element.")
        item = graph.declare(loop_body, 0, graph.buffer_call(3, value(args, 0), graph.local_value(cursor)),
                             "Read the next element with checked bounds.")
        if mode == "sum":
            graph.edge(loop_body, graph.assign(result, graph.add(graph.local_value(result),
                                                                 graph.local_value(item))), 1, 1)
        else:
            branch_body = graph.node(K.BLOCK)
            graph.edge(branch_body, graph.assign(result, graph.local_value(item)), 1, 0)
            left, right = ((graph.local_value(item), graph.local_value(result)) if mode == "min"
                           else (graph.local_value(result), graph.local_value(item)))
            graph.edge(loop_body, graph.branch(graph.less(left, right), branch_body), 1, 1)
        graph.edge(loop_body, graph.assign(cursor, graph.add(graph.local_value(cursor),
                                                            graph.constant(1))), 1, 2)
        graph.edge(block, graph.loop(graph.less(graph.local_value(cursor), graph.local_value(length)),
                                    loop_body), 1, 3)
        return graph.local_value(result), 4

    for external, mode in ((14, "sum"), (15, "min"), (16, "max")):
        graph.function(external, 1, f"Compute the vector {mode}.",
                       lambda block, args, mode=mode: aggregate(block, args, mode))

    def search(block, args, mode):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                               "Capture the length before scanning.")
        result = graph.declare(block, 1, graph.constant(-1 if mode == "index" else 0),
                               "Track the match result.")
        cursor = graph.declare(block, 2, graph.local_value(length),
                               "Scan backwards so the last recorded index is the first match.")
        loop_body = graph.node(K.BLOCK, "Examine the preceding vector element.")
        graph.edge(loop_body, graph.assign(cursor, graph.add(graph.local_value(cursor),
                                                            graph.constant(-1))), 1, 0)
        branch_body = graph.node(K.BLOCK)
        found = (graph.local_value(cursor) if mode == "index" else
                 graph.add(graph.local_value(result), graph.constant(1)) if mode == "count"
                 else graph.constant(1))
        graph.edge(branch_body, graph.assign(result, found), 1, 0)
        item = graph.buffer_call(3, value(args, 0), graph.local_value(cursor))
        graph.edge(loop_body, graph.branch(graph.equal(item, value(args, 1)), branch_body), 1, 1)
        graph.edge(block, graph.loop(graph.less(graph.constant(0), graph.local_value(cursor)), loop_body), 1, 3)
        return graph.local_value(result), 4

    for external, mode in ((17, "index"), (18, "count"), (19, "contains")):
        graph.function(external, 2, f"Find the vector {mode} for a value.",
                       lambda block, args, mode=mode: search(block, args, mode))

    def reverse(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)), "Capture the vector length.")
        left = graph.declare(block, 1, graph.constant(0), "Advance from the first element.")
        right = graph.declare(block, 2, graph.add(graph.local_value(length), graph.constant(-1)),
                              "Retreat from the last element.")
        loop_body = graph.node(K.BLOCK, "Swap the remaining outer elements.")
        first = graph.declare(loop_body, 0, graph.buffer_call(3, value(args, 0), graph.local_value(left)),
                              "Retain the left element until both values have been read.")
        last = graph.declare(loop_body, 1, graph.buffer_call(3, value(args, 0), graph.local_value(right)),
                             "Retain the right element for the swap.")
        graph.edge(loop_body, graph.buffer_call(4, value(args, 0), graph.local_value(left),
                                                graph.local_value(last)), 1, 2)
        graph.edge(loop_body, graph.buffer_call(4, value(args, 0), graph.local_value(right),
                                                graph.local_value(first)), 1, 3)
        graph.edge(loop_body, graph.assign(left, graph.add(graph.local_value(left), graph.constant(1))), 1, 4)
        graph.edge(loop_body, graph.assign(right, graph.add(graph.local_value(right), graph.constant(-1))), 1, 5)
        graph.edge(block, graph.loop(graph.less(graph.local_value(left), graph.local_value(right)), loop_body), 1, 3)
        return graph.constant(0), 4

    graph.function(20, 1, "Reverse the vector in place.", reverse)

    def sorted_bound(block, args, upper):
        left = graph.declare(block, 0, graph.constant(0), "Track the inclusive search start.")
        right = graph.declare(block, 1, graph.buffer_call(2, value(args, 0)),
                              "Track the exclusive search end.")
        body = graph.node(K.BLOCK, "Narrow the sorted search interval.")
        distance = graph.binary("subtract", graph.local_value(right), graph.local_value(left))
        midpoint = graph.declare(body, 0, graph.add(graph.local_value(left),
                                 graph.binary("divide", distance, graph.constant(2))),
                                 "Compute a midpoint without adding both endpoints.")
        item = graph.buffer_call(3, value(args, 0), graph.local_value(midpoint))
        advance, retreat = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(advance, graph.assign(left, graph.add(graph.local_value(midpoint), graph.constant(1))), 1, 0)
        graph.edge(retreat, graph.assign(right, graph.local_value(midpoint)), 1, 0)
        if upper:
            condition = graph.less(value(args, 1), item)
            graph.edge(body, graph.branch(condition, retreat, advance), 1, 1)
        else:
            condition = graph.less(item, value(args, 1))
            graph.edge(body, graph.branch(condition, advance, retreat), 1, 1)
        graph.edge(block, graph.loop(graph.less(graph.local_value(left), graph.local_value(right)), body), 1, 2)
        return graph.local_value(left), 3

    lower_function, lower_args = graph.function(
        21, 2, "Find the first sorted position not less than a value.",
        lambda block, args: sorted_bound(block, args, False))
    upper_function, upper_args = graph.function(
        22, 2, "Find the first sorted position greater than a value.",
        lambda block, args: sorted_bound(block, args, True))

    def is_sorted(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)), "Capture the vector length.")
        cursor = graph.declare(block, 1, graph.constant(1), "Compare each element with its predecessor.")
        result = graph.declare(block, 2, graph.constant(1), "Assume nondecreasing order until disproved.")
        body = graph.node(K.BLOCK, "Check the next adjacent pair.")
        previous = graph.buffer_call(3, value(args, 0),
                                     graph.add(graph.local_value(cursor), graph.constant(-1)))
        current = graph.buffer_call(3, value(args, 0), graph.local_value(cursor))
        invalid, valid = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(invalid, graph.assign(result, graph.constant(0)), 1, 0)
        graph.edge(invalid, graph.assign(cursor, graph.local_value(length)), 1, 1)
        graph.edge(valid, graph.assign(cursor, graph.add(graph.local_value(cursor), graph.constant(1))), 1, 0)
        graph.edge(body, graph.branch(graph.less(current, previous), invalid, valid), 1, 0)
        graph.edge(block, graph.loop(graph.less(graph.local_value(cursor), graph.local_value(length)), body), 1, 3)
        return graph.local_value(result), 4

    graph.function(23, 1, "Check whether vector elements are in nondecreasing signed order.", is_sorted)

    def sorted_count(block, args):
        upper = graph.call(upper_function, upper_args, (value(args, 0), value(args, 1)))
        lower = graph.call(lower_function, lower_args, (value(args, 0), value(args, 1)))
        return graph.binary("subtract", upper, lower), 0

    def sorted_index(block, args):
        index = graph.declare(
            block, 0, graph.call(lower_function, lower_args, (value(args, 0), value(args, 1))),
            "Find the first position where the value can occur.")
        length = graph.declare(block, 1, graph.buffer_call(2, value(args, 0)), "Capture the vector length.")
        result = graph.declare(block, 2, graph.constant(-1), "Return minus one unless a matching element exists.")
        in_bounds = graph.node(K.BLOCK, "Check the candidate only when it is inside the vector.")
        matches = graph.node(K.BLOCK)
        graph.edge(matches, graph.assign(result, graph.local_value(index)), 1, 0)
        item = graph.buffer_call(3, value(args, 0), graph.local_value(index))
        graph.edge(in_bounds, graph.branch(graph.equal(item, value(args, 1)), matches), 1, 0)
        graph.edge(block, graph.branch(graph.less(graph.local_value(index), graph.local_value(length)),
                                       in_bounds), 1, 3)
        return graph.local_value(result), 4

    graph.function(24, 2, "Count a value in a nondecreasing vector using binary search.", sorted_count)
    graph.function(25, 2, "Find the first matching index in a nondecreasing vector, or minus one.", sorted_index)

    def sift_down(block, args):
        root = graph.declare(block, 0, value(args, 1), "Start at the root of the affected heap.")
        body = graph.node(K.BLOCK, "Restore the max-heap property along one branch.")
        left = graph.declare(body, 0, graph.add(graph.add(graph.local_value(root), graph.local_value(root)),
                                                graph.constant(1)), "Locate the left child.")
        child = graph.declare(body, 1, graph.local_value(left), "Select the larger child.")
        right = graph.declare(body, 2, graph.add(graph.local_value(left), graph.constant(1)),
                              "Locate the possible right child.")
        right_exists, choose_right = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(choose_right, graph.assign(child, graph.local_value(right)), 1, 0)
        left_value = graph.buffer_call(3, value(args, 0), graph.local_value(left))
        right_value = graph.buffer_call(3, value(args, 0), graph.local_value(right))
        graph.edge(right_exists, graph.branch(graph.less(left_value, right_value), choose_right), 1, 0)
        graph.edge(body, graph.branch(graph.less(graph.local_value(right), value(args, 2)), right_exists), 1, 3)
        parent_value = graph.declare(body, 4, graph.buffer_call(3, value(args, 0), graph.local_value(root)),
                                     "Retain the parent value for comparison and swapping.")
        child_value = graph.declare(body, 5, graph.buffer_call(3, value(args, 0), graph.local_value(child)),
                                    "Retain the larger child value.")
        swap, done = graph.node(K.BLOCK), graph.node(K.BLOCK)
        graph.edge(swap, graph.buffer_call(4, value(args, 0), graph.local_value(root),
                                          graph.local_value(child_value)), 1, 0)
        graph.edge(swap, graph.buffer_call(4, value(args, 0), graph.local_value(child),
                                          graph.local_value(parent_value)), 1, 1)
        graph.edge(swap, graph.assign(root, graph.local_value(child)), 1, 2)
        graph.edge(done, graph.assign(root, value(args, 2)), 1, 0)
        graph.edge(body, graph.branch(graph.less(graph.local_value(parent_value), graph.local_value(child_value)),
                                      swap, done), 1, 6)
        half = graph.binary("divide", value(args, 2), graph.constant(2))
        graph.edge(block, graph.loop(graph.less(graph.local_value(root), half), body), 1, 1)
        return graph.constant(0), 2

    sift_function, sift_args = graph.function(None, 3, "Restore one max-heap branch.", sift_down)

    def sort(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)), "Capture the vector length.")
        start = graph.declare(block, 1, graph.binary("divide", graph.local_value(length), graph.constant(2)),
                              "Walk backwards over the heap's internal nodes.")
        heap_body = graph.node(K.BLOCK, "Build the max heap from the leaves upwards.")
        graph.edge(heap_body, graph.assign(start, graph.add(graph.local_value(start), graph.constant(-1))), 1, 0)
        graph.edge(heap_body, graph.call(sift_function, sift_args,
                                        (value(args, 0), graph.local_value(start), graph.local_value(length))), 1, 1)
        graph.edge(block, graph.loop(graph.less(graph.constant(0), graph.local_value(start)), heap_body), 1, 2)
        end = graph.declare(block, 3, graph.local_value(length), "Shrink the unsorted heap from the end.")
        sort_body = graph.node(K.BLOCK, "Move the current maximum to the end and restore the heap.")
        graph.edge(sort_body, graph.assign(end, graph.add(graph.local_value(end), graph.constant(-1))), 1, 0)
        maximum = graph.declare(sort_body, 1, graph.buffer_call(3, value(args, 0), graph.constant(0)),
                                "Retain the maximum while replacing the root.")
        last = graph.declare(sort_body, 2, graph.buffer_call(3, value(args, 0), graph.local_value(end)),
                             "Retain the last unsorted value.")
        graph.edge(sort_body, graph.buffer_call(4, value(args, 0), graph.constant(0), graph.local_value(last)), 1, 3)
        graph.edge(sort_body, graph.buffer_call(4, value(args, 0), graph.local_value(end),
                                               graph.local_value(maximum)), 1, 4)
        graph.edge(sort_body, graph.call(sift_function, sift_args,
                                        (value(args, 0), graph.constant(0), graph.local_value(end))), 1, 5)
        graph.edge(block, graph.loop(graph.less(graph.constant(1), graph.local_value(end)), sort_body), 1, 4)
        return graph.constant(0), 5

    graph.function(26, 1, "Sort a vector in nondecreasing signed order in place.", sort)

    def remove_range(block, args):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)), "Capture the original length.")
        graph.edge(block, graph.buffer_call(6, value(args, 0), value(args, 1),
                                           value(args, 0), value(args, 1), value(args, 2)), 1, 1)
        end = graph.declare(block, 2, graph.add(value(args, 1), value(args, 2)),
                            "Find the end of the validated removal range.")
        nonempty = graph.node(K.BLOCK, "Shift the retained suffix and shorten the vector.")
        tail = graph.binary("subtract", graph.local_value(length), graph.local_value(end))
        graph.edge(nonempty, graph.buffer_call(6, value(args, 0), graph.local_value(end),
                                              value(args, 0), value(args, 1), tail), 1, 0)
        new_length = graph.binary("subtract", graph.local_value(length), value(args, 2))
        graph.edge(nonempty, graph.buffer_call(8, value(args, 0), new_length), 1, 1)
        graph.edge(block, graph.branch(graph.less(graph.constant(0), value(args, 2)), nonempty), 1, 3)
        return graph.constant(0), 4

    def reverse_range(block, args):
        graph.edge(block, graph.buffer_call(6, value(args, 0), value(args, 1),
                                           value(args, 0), value(args, 1), value(args, 2)), 1, 0)
        left = graph.declare(block, 1, value(args, 1), "Walk forward from the start of the validated range.")
        end = graph.add(value(args, 1), value(args, 2))
        right = graph.declare(block, 2, graph.add(end, graph.constant(-1)),
                              "Walk backward from the final element of the range.")
        body = graph.node(K.BLOCK, "Swap the ends of the remaining range.")
        first = graph.declare(body, 0, graph.buffer_call(3, value(args, 0), graph.local_value(left)),
                              "Retain the first element.")
        last = graph.declare(body, 1, graph.buffer_call(3, value(args, 0), graph.local_value(right)),
                             "Retain the final element.")
        graph.edge(body, graph.buffer_call(4, value(args, 0), graph.local_value(left),
                                           graph.local_value(last)), 1, 2)
        graph.edge(body, graph.buffer_call(4, value(args, 0), graph.local_value(right),
                                           graph.local_value(first)), 1, 3)
        graph.edge(body, graph.assign(left, graph.add(graph.local_value(left), graph.constant(1))), 1, 4)
        graph.edge(body, graph.assign(right, graph.add(graph.local_value(right), graph.constant(-1))), 1, 5)
        graph.edge(block, graph.loop(graph.less(graph.local_value(left), graph.local_value(right)), body), 1, 3)
        return graph.constant(0), 4

    graph.function(27, 3, "Remove a checked range of vector elements, preserving the remaining order.", remove_range)
    graph.function(28, 3, "Reverse a checked range of vector elements in place.", reverse_range)

    def swap(block, args):
        first = graph.declare(block, 0, graph.buffer_call(3, value(args, 0), value(args, 1)),
                              "Read and validate the first element.")
        second = graph.declare(block, 1, graph.buffer_call(3, value(args, 0), value(args, 2)),
                               "Read and validate the second element before changing either.")
        graph.edge(block, graph.buffer_call(4, value(args, 0), value(args, 1), graph.local_value(second)), 1, 2)
        return graph.buffer_call(4, value(args, 0), value(args, 2), graph.local_value(first)), 3

    graph.function(29, 3, "Swap two checked vector elements.", swap)

    def compare(block, args):
        left_length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)),
                                    "Validate the first vector and capture its length.")
        right_length = graph.declare(block, 1, graph.buffer_call(2, value(args, 1)),
                                     "Validate the second vector and capture its length.")
        length = graph.declare(block, 2, graph.local_value(left_length), "Compare only their common prefix.")
        shorter = graph.node(K.BLOCK)
        graph.edge(shorter, graph.assign(length, graph.local_value(right_length)), 1, 0)
        graph.edge(block, graph.branch(graph.less(graph.local_value(right_length), graph.local_value(length)),
                                      shorter), 1, 3)
        result = graph.declare(block, 4, graph.constant(0), "Assume equality until a difference is found.")
        index = graph.declare(block, 5, graph.constant(0), "Visit the common prefix in order.")
        body = graph.node(K.BLOCK, "Compare the next pair of signed elements.")
        first = graph.declare(body, 0, graph.buffer_call(3, value(args, 0), graph.local_value(index)),
                              "Read the first vector's element.")
        second = graph.declare(body, 1, graph.buffer_call(3, value(args, 1), graph.local_value(index)),
                               "Read the second vector's element.")
        less, not_less, greater, equal = (graph.node(K.BLOCK) for _ in range(4))
        for branch, order in ((less, -1), (greater, 1)):
            graph.edge(branch, graph.assign(result, graph.constant(order)), 1, 0)
            graph.edge(branch, graph.assign(index, graph.local_value(length)), 1, 1)
        graph.edge(equal, graph.assign(index, graph.add(graph.local_value(index), graph.constant(1))), 1, 0)
        graph.edge(not_less, graph.branch(graph.less(graph.local_value(second), graph.local_value(first)),
                                         greater, equal), 1, 0)
        graph.edge(body, graph.branch(graph.less(graph.local_value(first), graph.local_value(second)),
                                      less, not_less), 1, 2)
        graph.edge(block, graph.loop(graph.less(graph.local_value(index), graph.local_value(length)), body), 1, 6)
        same_prefix, left_shorter, right_shorter = (graph.node(K.BLOCK) for _ in range(3))
        graph.edge(left_shorter, graph.assign(result, graph.constant(-1)), 1, 0)
        graph.edge(right_shorter, graph.assign(result, graph.constant(1)), 1, 0)
        graph.edge(same_prefix, graph.branch(graph.less(graph.local_value(left_length), graph.local_value(right_length)),
                                              left_shorter), 1, 0)
        graph.edge(same_prefix, graph.branch(graph.less(graph.local_value(right_length), graph.local_value(left_length)),
                                              right_shorter), 1, 1)
        graph.edge(block, graph.branch(graph.equal(graph.local_value(result), graph.constant(0)), same_prefix), 1, 7)
        return graph.local_value(result), 8

    compare_function, compare_args = graph.function(
        30, 2, "Compare vectors lexicographically by signed values and then by length.", compare)
    graph.function(31, 2, "Check whether vectors have equal lengths and equal elements.",
                   lambda block, args: (graph.equal(graph.call(compare_function, compare_args,
                                                               (value(args, 0), value(args, 1))),
                                                     graph.constant(0)), 0))

    def compact(block, args, adjacent):
        length = graph.declare(block, 0, graph.buffer_call(2, value(args, 0)), "Capture the original length.")
        read = graph.declare(block, 1, graph.constant(0), "Read each original element once.")
        write = graph.declare(block, 2, graph.constant(0), "Keep retained elements in their original order.")
        previous = graph.declare(block, 3, graph.constant(0), "Remember the last retained value.")
        body = graph.node(K.BLOCK, "Keep or discard the next element.")
        item = graph.declare(body, 0, graph.buffer_call(3, value(args, 0), graph.local_value(read)),
                             "Read before overwriting any earlier element.")
        skip = graph.declare(body, 1, graph.constant(0), "Track whether to discard this element.")
        if adjacent:
            seen = graph.node(K.BLOCK)
            graph.edge(seen, graph.assign(skip, graph.equal(graph.local_value(item),
                                                            graph.local_value(previous))), 1, 0)
            graph.edge(body, graph.branch(graph.less(graph.constant(0), graph.local_value(write)), seen), 1, 2)
        else:
            graph.edge(body, graph.assign(skip, graph.equal(graph.local_value(item), value(args, 1))), 1, 2)
        keep = graph.node(K.BLOCK)
        graph.edge(keep, graph.buffer_call(4, value(args, 0), graph.local_value(write),
                                           graph.local_value(item)), 1, 0)
        graph.edge(keep, graph.assign(previous, graph.local_value(item)), 1, 1)
        graph.edge(keep, graph.assign(write, graph.add(graph.local_value(write), graph.constant(1))), 1, 2)
        graph.edge(body, graph.branch(graph.equal(graph.local_value(skip), graph.constant(0)), keep), 1, 3)
        graph.edge(body, graph.assign(read, graph.add(graph.local_value(read), graph.constant(1))), 1, 4)
        graph.edge(block, graph.loop(graph.less(graph.local_value(read), graph.local_value(length)), body), 1, 4)
        shrink = graph.node(K.BLOCK)
        graph.edge(shrink, graph.buffer_call(8, value(args, 0), graph.local_value(write)), 1, 0)
        graph.edge(block, graph.branch(graph.less(graph.local_value(write), graph.local_value(length)), shrink), 1, 5)
        return graph.binary("subtract", graph.local_value(length), graph.local_value(write)), 6

    graph.function(32, 2, "Remove every occurrence of a value, preserving order; return the number removed.",
                   lambda block, args: compact(block, args, False))
    graph.function(33, 1, "Remove adjacent duplicates, preserving order; return the number removed.",
                   lambda block, args: compact(block, args, True))
    return graph.document()


if __name__ == "__main__":
    document = build()
    print("{")
    keys = list(document)
    for index, key in enumerate(keys):
        item = document[key]
        suffix = "," if index < len(keys) - 1 else ""
        if isinstance(item, list):
            print(f'  "{key}": [')
            for position, row in enumerate(item):
                print("    " + json.dumps(row, sort_keys=True) + ("," if position < len(item) - 1 else ""))
            print(f"  ]{suffix}")
        else:
            print(f'  "{key}": {json.dumps(item)}{suffix}')
    print("}")
