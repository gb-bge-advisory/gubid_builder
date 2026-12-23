"""Generate checked and saturating signed-int64 utilities."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph, print_document


MIN = -(2**63)
MAX = 2**63 - 1


def build():
    g = Graph()
    g.node(K.EXCEPTION_TYPE, node_id=BUILTINS["overflow_exception"])

    def c(number):
        return g.constant(number)

    def a(arguments, position):
        return g.argument_value(arguments[position])

    def v(variable):
        return g.local_value(variable)

    def op(name, left, right):
        return g.binary(name, left, right)

    def eq(left, right):
        return op("equal", left, right)

    class Steps:
        def __init__(self, block):
            self.block, self.position = block, 0

        def edge(self, expression):
            g.edge(self.block, expression, 1, self.position)
            self.position += 1

        def declare(self, expression, intention):
            variable = g.declare(self.block, self.position, expression, intention)
            self.position += 1
            return variable

        def branch(self, condition):
            yes, no = Steps(g.node(K.BLOCK)), Steps(g.node(K.BLOCK))
            self.edge(g.branch(condition, yes.block, no.block))
            return yes, no

    def catch_overflow(body, fallback):
        attempt, clauses, clause = (g.node(K.TRY_CATCH_FINALLY), g.node(K.CATCH_LIST), g.node(K.CATCH))
        g.edge(attempt, body, 1, 0)
        g.edge(attempt, clauses, 1, 1)
        g.edge(attempt, c(0), 1, 2)
        g.edge(clauses, clause, 1, 0)
        g.edge(clause, BUILTINS["overflow_exception"], 2, 0)
        g.edge(clause, fallback, 1, 1)
        return attempt

    def extremum(block, arguments, maximum):
        s = Steps(block)
        result = s.declare(a(arguments, 0), "Select the signed extremum.")
        condition = op("less", a(arguments, 0 if maximum else 1), a(arguments, 1 if maximum else 0))
        replace, _ = s.branch(condition)
        replace.edge(g.assign(result, a(arguments, 1)))
        return v(result), s.position

    g.function(1, ("int64",) * 2, "int64", "Return the smaller value.",
               lambda block, args: extremum(block, args, False))
    g.function(2, ("int64",) * 2, "int64", "Return the larger value.",
               lambda block, args: extremum(block, args, True))

    def clamp(block, arguments):
        s = Steps(block)
        result = s.declare(a(arguments, 0), "Clamp to an inclusive ordered interval.")
        invalid, _ = s.branch(op("less", a(arguments, 2), a(arguments, 1)))
        invalid.edge(g.assign(result, g.fail("numeric_range_exception")))
        below, _ = s.branch(op("less", a(arguments, 0), a(arguments, 1)))
        below.edge(g.assign(result, a(arguments, 1)))
        above, _ = s.branch(op("less", a(arguments, 2), a(arguments, 0)))
        above.edge(g.assign(result, a(arguments, 2)))
        return v(result), s.position

    g.function(3, ("int64",) * 3, "int64", "Clamp to an inclusive ordered range.", clamp)

    def sign(block, arguments):
        s = Steps(block)
        result = s.declare(c(0), "Return minus one, zero or one.")
        negative, _ = s.branch(op("less", a(arguments, 0), c(0)))
        negative.edge(g.assign(result, c(-1)))
        positive, _ = s.branch(op("less", c(0), a(arguments, 0)))
        positive.edge(g.assign(result, c(1)))
        return v(result), s.position

    g.function(4, ("int64",), "int64", "Return the sign of a value.", sign)

    def saturating_abs(block, arguments):
        s = Steps(block)
        result = s.declare(a(arguments, 0), "Saturate the minimum signed value.")
        negative, _ = s.branch(op("less", a(arguments, 0), c(0)))
        negative.edge(g.assign(result, catch_overflow(op("subtract", c(0), a(arguments, 0)), c(MAX))))
        return v(result), s.position

    g.function(5, ("int64",), "int64", "Return absolute value, saturating on overflow.", saturating_abs)

    def saturating_binary(block, arguments, operation):
        s = Steps(block)
        fallback = s.declare(c(MAX), "Select the saturation endpoint.")
        negative = op("less", a(arguments, 0), c(0))
        if operation == "multiply":
            negative = eq(eq(negative, op("less", a(arguments, 1), c(0))), c(0))
        lower, _ = s.branch(negative)
        lower.edge(g.assign(fallback, c(MIN)))
        return catch_overflow(op(operation, a(arguments, 0), a(arguments, 1)), v(fallback)), s.position

    for identifier, operation in ((6, "add"), (7, "subtract"), (8, "multiply")):
        g.function(identifier, ("int64",) * 2, "int64", f"Saturating signed {operation}.",
                   lambda block, args, operation=operation: saturating_binary(block, args, operation))

    def rounded_division(block, arguments, ceiling):
        s = Steps(block)
        quotient = s.declare(op("divide", a(arguments, 0), a(arguments, 1)), "Start with truncated division.")
        remainder = s.declare(op("remainder", a(arguments, 0), a(arguments, 1)), "Check for a fraction.")
        fractional, _ = s.branch(eq(eq(v(remainder), c(0)), c(0)))
        same_sign = eq(op("less", a(arguments, 0), c(0)), op("less", a(arguments, 1), c(0)))
        change, _ = fractional.branch(same_sign if ceiling else eq(same_sign, c(0)))
        change.edge(g.assign(quotient, op("add" if ceiling else "subtract", v(quotient), c(1))))
        return v(quotient), s.position

    g.function(9, ("int64",) * 2, "int64", "Divide and round toward negative infinity.",
               lambda block, args: rounded_division(block, args, False))
    g.function(10, ("int64",) * 2, "int64", "Divide and round toward positive infinity.",
               lambda block, args: rounded_division(block, args, True))
    document = g.document()
    document["metadata"][0]["library_id"] = 65
    return document


if __name__ == "__main__":
    print_document(build())
