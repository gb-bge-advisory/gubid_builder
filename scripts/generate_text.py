"""Generate a provisional Unicode-scalar text library in GUBID."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


def build():
    g = Graph()
    g.node(K.BUILTIN_TYPE, node_id=BUILTINS["text_type"])
    for external, parameters, result in (
        (4, ("bytes", "int64"), "int64"),
        (5, ("bytes", "int64", "int64"), "bytes"),
        (6, ("bytes", "bytes"), "bytes"),
        (8, ("bytes", "bytes"), "int64"),
        (9, ("bytes", "bytes"), "int64"),
        (10, ("text",), "bytes"),
        (11, ("bytes",), "text"),
    ):
        function = g.node(K.EXTERNAL_FUNCTION, f"Call standard function 3:{external}.")
        prototype, definitions = g.prototype(parameters, result)
        g.edge(function, prototype, 1, 0)
        g.imports.append({"local_node_id": function, "library_id": 3, "external_id": external,
                          "source": 1, "bundle_version": 7})
        g.native[(3, external)] = function, definitions

    def c(number):
        return g.constant(number)

    def a(arguments, index):
        return g.argument_value(arguments[index])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def valid_bytes(text):
        return g.native_call(3, 10, g.native_call(3, 11, g.native_call(3, 10, text)))

    class Steps:
        def __init__(self, block):
            self.block, self.position = block, 0

        def edge(self, expression):
            g.edge(self.block, expression, 1, self.position)
            self.position += 1

        def declare(self, expression, intention, kind="int64"):
            if kind == "int64":
                result = g.declare(self.block, self.position, expression, intention)
            else:
                result = g.node(K.VARIABLE, intention)
                declaration = g.node(K.VARIABLE_DEFINITION)
                g.edge(result, BUILTINS[f"{kind}_type"], 2, 0)
                g.edge(declaration, result, 1, 0)
                g.edge(declaration, expression, 1, 1)
                g.edge(self.block, declaration, 1, self.position)
            self.position += 1
            return result

        def require(self, condition, state):
            yes, no = g.node(K.BLOCK), g.node(K.BLOCK)
            g.edge(no, g.assign(state, g.fail("bounds_exception")), 1, 0)
            self.edge(g.branch(condition, yes, no))

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

        def loop(self, condition):
            body = Steps(g.node(K.BLOCK))
            self.edge(g.loop(condition, body.block))
            return body

    def measure(block, arguments):
        s = Steps(block)
        data = s.declare(valid_bytes(a(arguments, 0)), "Validate the entire UTF-8 text.", "bytes")
        length = s.declare(g.native_call(3, 3, v(data)), "Measure the UTF-8 bytes.")
        cursor = s.declare(c(0), "Track the byte offset.")
        scalars = s.declare(c(0), "Count Unicode scalar values.")
        result = s.declare(c(-1), "Record the requested scalar boundary.")
        loop = s.loop(op("less", v(cursor), v(length)))
        byte = loop.declare(g.native_call(3, 4, v(data), v(cursor)), "Read the next UTF-8 byte.")
        leading = op("add", op("less", v(byte), c(128)), op("equal", op("less", v(byte), c(192)), c(0)))
        first, _ = loop.branch(leading)
        found, _ = first.branch(op("equal", v(scalars), a(arguments, 1)))
        found.edge(g.assign(result, v(cursor)))
        first.edge(g.assign(scalars, op("add", v(scalars), c(1))))
        loop.edge(g.assign(cursor, op("add", v(cursor), c(1))))
        end, _ = s.branch(op("equal", v(scalars), a(arguments, 1)))
        end.edge(g.assign(result, v(length)))
        count, _ = s.branch(op("equal", a(arguments, 1), c(-1)))
        count.edge(g.assign(result, v(scalars)))
        s.require(op("less", c(-1), v(result)), result)
        return v(result), s.position

    measure_fn, measure_args = g.function(
        None, ("text", "int64"), "int64",
        "Count scalars or find a scalar boundary after validating UTF-8.", measure)

    def count(block, args):
        return g.call(measure_fn, measure_args, (a(args, 0), c(-1))), 0

    g.function(1, ("text",), "int64", "Count Unicode scalar values in text.", count)

    def byte_length(block, args):
        return g.native_call(3, 3, valid_bytes(a(args, 0))), 0

    g.function(2, ("text",), "int64", "Count UTF-8 bytes in text.", byte_length)

    def scalar_at(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the scalar index.")
        s.require(op("equal", op("less", a(args, 1), c(0)), c(0)), state)
        data = s.declare(valid_bytes(a(args, 0)), "Validate UTF-8 before decoding.", "bytes")
        offset = s.declare(g.call(measure_fn, measure_args, (a(args, 0), a(args, 1))),
                           "Find the selected scalar boundary.")
        length = s.declare(g.native_call(3, 3, v(data)), "Measure the UTF-8 bytes.")
        s.require(op("less", v(offset), v(length)), state)
        first = s.declare(g.native_call(3, 4, v(data), v(offset)), "Read the first UTF-8 byte.")
        width = s.declare(c(1), "Determine the scalar width.")
        scalar = s.declare(v(first), "Decode the scalar.")
        two, other = s.branch(op("less", v(first), c(224)))
        two_multi, _ = two.branch(op("equal", op("less", v(first), c(128)), c(0)))
        two_multi.edge(g.assign(width, c(2)))
        two_multi.edge(g.assign(scalar, op("subtract", v(first), c(192))))
        three, four = other.branch(op("less", v(first), c(240)))
        three.edge(g.assign(width, c(3)))
        three.edge(g.assign(scalar, op("subtract", v(first), c(224))))
        four.edge(g.assign(width, c(4)))
        four.edge(g.assign(scalar, op("subtract", v(first), c(240))))
        index = s.declare(c(1), "Decode continuation bytes.")
        loop = s.loop(op("less", v(index), v(width)))
        byte = loop.declare(g.native_call(3, 4, v(data), op("add", v(offset), v(index))),
                            "Read a continuation byte.")
        loop.edge(g.assign(scalar, op("add", op("multiply", v(scalar), c(64)),
                                          op("subtract", v(byte), c(128)))))
        loop.edge(g.assign(index, op("add", v(index), c(1))))
        return v(scalar), s.position

    g.function(3, ("text", "int64"), "int64", "Read a Unicode scalar by index.", scalar_at)

    def slice_text(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the scalar range.")
        s.require(op("equal", op("less", a(args, 1), c(0)), c(0)), state)
        s.require(op("equal", op("less", a(args, 2), c(0)), c(0)), state)
        length = s.declare(g.call(measure_fn, measure_args, (a(args, 0), c(-1))), "Count scalars.")
        s.require(op("equal", op("less", v(length), a(args, 1)), c(0)), state)
        s.require(op("equal", op("less", op("subtract", v(length), a(args, 1)), a(args, 2)), c(0)), state)
        start = s.declare(g.call(measure_fn, measure_args, (a(args, 0), a(args, 1))), "Find the first byte.")
        end = s.declare(g.call(measure_fn, measure_args,
                               (a(args, 0), op("add", a(args, 1), a(args, 2)))),
                        "Find the ending byte.")
        data = valid_bytes(a(args, 0))
        return g.native_call(3, 11, g.native_call(3, 5, data, v(start), op("subtract", v(end), v(start)))), s.position

    g.function(4, ("text", "int64", "int64"), "text", "Slice text by Unicode scalar range.", slice_text)

    def binary_text(external):
        def body(block, args):
            result = g.native_call(3, external, valid_bytes(a(args, 0)), valid_bytes(a(args, 1)))
            return (g.native_call(3, 11, result) if external == 6 else result), 0
        return body

    g.function(5, ("text", "text"), "text", "Concatenate two UTF-8 texts.", binary_text(6))
    g.function(6, ("text", "text"), "int64", "Compare two texts for scalar equality.", binary_text(8))
    g.function(7, ("text", "text"), "int64", "Compare two texts by Unicode scalar order.", binary_text(9))

    def find_from(block, args):
        s = Steps(block)
        state = s.declare(c(0), "Check the starting scalar boundary.")
        s.require(op("equal", op("less", a(args, 2), c(0)), c(0)), state)
        data = s.declare(valid_bytes(a(args, 0)), "Validate the searched text.", "bytes")
        needle = s.declare(valid_bytes(a(args, 1)), "Validate the search text.", "bytes")
        length = s.declare(g.native_call(3, 3, v(data)), "Measure searched bytes.")
        needle_length = s.declare(g.native_call(3, 3, v(needle)), "Measure search bytes.")
        cursor = s.declare(g.call(measure_fn, measure_args, (a(args, 0), a(args, 2))),
                           "Find the starting byte boundary.")
        scalar = s.declare(a(args, 2), "Track the scalar index.")
        result = s.declare(c(-1), "Record the first matching scalar index.")
        last = s.declare(op("subtract", v(length), v(needle_length)), "Limit candidate byte offsets.")
        loop = s.loop(op("multiply", op("less", v(result), c(0)),
                         op("equal", op("less", v(last), v(cursor)), c(0))))
        candidate = g.native_call(3, 5, v(data), v(cursor), v(needle_length))
        matches = g.native_call(3, 8, candidate, v(needle))
        found, advance = loop.branch(matches)
        found.edge(g.assign(result, v(scalar)))
        first = advance.declare(g.native_call(3, 4, v(data), v(cursor)), "Read the leading byte.")
        width = advance.declare(c(1), "Determine the next scalar width.")
        multi, _ = advance.branch(op("equal", op("less", v(first), c(128)), c(0)))
        two, other = multi.branch(op("less", v(first), c(224)))
        two.edge(g.assign(width, c(2)))
        three, four = other.branch(op("less", v(first), c(240)))
        three.edge(g.assign(width, c(3)))
        four.edge(g.assign(width, c(4)))
        advance.edge(g.assign(cursor, op("add", v(cursor), v(width))))
        advance.edge(g.assign(scalar, op("add", v(scalar), c(1))))
        return v(result), s.position

    find_fn, find_args = g.function(
        12, ("text", "text", "int64"), "int64",
        "Find the first occurrence at or after a scalar boundary.", find_from)

    def find(block, args):
        return g.call(find_fn, find_args, (a(args, 0), a(args, 1), c(0))), 0

    g.function(11, ("text", "text"), "int64", "Find the first occurrence by scalar index.", find)

    def contains(block, args):
        return op("equal", op("less", g.call(find_fn, find_args, (a(args, 0), a(args, 1), c(0))),
                              c(0)), c(0)), 0

    g.function(10, ("text", "text"), "int64", "Check whether text contains another text.", contains)

    def boundary_match(suffix):
        def body(block, args):
            s = Steps(block)
            data = s.declare(valid_bytes(a(args, 0)), "Validate the searched text.", "bytes")
            needle = s.declare(valid_bytes(a(args, 1)), "Validate the boundary text.", "bytes")
            length = s.declare(g.native_call(3, 3, v(data)), "Measure searched bytes.")
            needle_length = s.declare(g.native_call(3, 3, v(needle)), "Measure boundary bytes.")
            result = s.declare(c(0), "Record whether the boundary matches.")
            fits, _ = s.branch(op("equal", op("less", v(length), v(needle_length)), c(0)))
            start = op("subtract", v(length), v(needle_length)) if suffix else c(0)
            part = g.native_call(3, 5, v(data), start, v(needle_length))
            fits.edge(g.assign(result, g.native_call(3, 8, part, v(needle))))
            return v(result), s.position
        return body

    g.function(8, ("text", "text"), "int64", "Check whether text starts with another text.",
               boundary_match(False))
    g.function(9, ("text", "text"), "int64", "Check whether text ends with another text.",
               boundary_match(True))
    document = g.document()
    document["metadata"][0]["library_id"] = 59
    return document


if __name__ == "__main__":
    print_document(build())
