"""Shared helpers for authoring GUBID libraries (see Human-AI/CodingInGubid.md)."""

from gubid.spec import BUILTINS, NodeKind as K
from scripts.generate_page_io import Graph


class Block:
    """Append ordered statements to one BLOCK node."""

    def __init__(self, builder, node, position=0):
        self.g, self.block, self.position = builder, node, position

    def edge(self, expression):
        self.g.edge(self.block, expression, 1, self.position)
        self.position += 1

    def declare(self, expression, intention):
        variable = self.g.declare(self.block, self.position, expression, intention)
        self.position += 1
        return variable

    def require(self, condition, exception):
        self.edge(self.g.require_call(condition, exception))

    def when(self, condition):
        yes, no = self.g.new_block(), self.g.new_block()
        self.edge(self.g.branch(condition, yes.block, no.block))
        return yes, no

    def loop(self, condition):
        body = self.g.new_block()
        self.edge(self.g.loop(condition, body.block))
        return body

    def cleanup(self, body, finalizer):
        self.edge(self.g.call(BUILTINS["scoped_cleanup"],
                              (BUILTINS["scoped_body_argument"], BUILTINS["scoped_finally_argument"]),
                              (body.block, finalizer.block)))


class Builder(Graph):
    """A Graph with declared imports and shared internal functions."""

    def __init__(self, *, standard_imports=True):
        self.standard_imports = standard_imports
        super().__init__()
        self.sources = {}
        self._requires = {}

    def scoped_cleanup(self):
        self.node(K.BUILTIN_FUNCTION, node_id=BUILTINS["scoped_cleanup"])
        for name in ("scoped_body_argument", "scoped_finally_argument"):
            self.node(K.ARGUMENT_DEFINITION, node_id=BUILTINS[name])

    def _external(self, intention, library, external, count, source, bundle_version, result=""):
        function = self.node(K.EXTERNAL_FUNCTION, intention)
        names = tuple(count) if not isinstance(count, int) else ("",) * count
        prototype, definitions = self.prototype(("int64",) * len(names), "int64",
                                                parameter_intentions=names, result_intention=result)
        self.edge(function, prototype, 1, 0)
        self.imports.append({"local_node_id": function, "library_id": library,
                             "external_id": external, "source": source,
                             "bundle_version": bundle_version})
        return function, definitions

    def import_buffer(self, operation, count, intention=None, result=""):
        self.native[(6, operation)] = self._external(
            intention or f"Call positioned-buffer operation {operation}.", 6, operation, count, 1, 7, result)

    def import_source(self, library, operation, count, intention=None, result=""):
        self.sources[(library, operation)] = self._external(
            intention or f"Call source library {library}:{operation}.", library, operation, count, 0, None,
            result)

    def source_call(self, library, operation, *values):
        return self.call(*self.sources[(library, operation)], values)

    def c(self, number):
        return self.constant(number)

    def v(self, variable):
        return self.local_value(variable)

    def a(self, arguments, position):
        return self.argument_value(arguments[position])

    def values(self, arguments, *positions):
        return tuple(self.a(arguments, position) for position in positions)

    def eq(self, left, right):
        return self.binary("equal", left, right)

    def differs(self, left, right):
        return self.eq(self.eq(left, right), self.c(0))

    def less(self, left, right):
        return self.binary("less", left, right)

    def new_block(self):
        return Block(self, self.node(K.BLOCK))

    def helper(self, parameters, intention, body, result=""):
        """Add an internal int64 function; body(steps, arguments) returns its result expression."""
        return self.export(None, parameters, intention, body, result)

    def export(self, external, parameters, intention, body, result=""):
        """parameters is a count or one intention per int64 parameter."""
        def build(block, arguments):
            steps = Block(self, block)
            expression = body(steps, arguments)
            return expression, steps.position

        names = tuple(parameters) if not isinstance(parameters, int) else ("",) * parameters
        return self.function(external, ("int64",) * len(names), "int64", intention, build,
                             parameter_intentions=names, result_intention=result,
                             return_argument_intention=result)

    def require_call(self, condition, exception):
        if exception not in self._requires:
            def body(steps, arguments):
                state = steps.declare(self.c(0), "Retain zero unless the requirement fails.")
                yes, no = self.new_block(), self.new_block()
                no.edge(self.assign(state, self.fail(exception)))
                steps.edge(self.branch(self.a(arguments, 0), yes.block, no.block))
                return self.v(state)

            self._requires[exception] = self.helper(
                ("Condition that must hold.",), f"Raise {exception} unless the condition holds.", body, "Always 0.")
        return self.call(*self._requires[exception], (condition,))

    def distinct_handles(self, handles):
        """Add an internal function that rejects any two equal handles (a count or their names)."""
        names = [f"Handle {index + 1} of {handles}." for index in range(handles)] if isinstance(handles, int) else handles
        count = len(names)

        def body(steps, arguments):
            for first in range(count):
                for second in range(first + 1, count):
                    steps.require(self.differs(self.a(arguments, first), self.a(arguments, second)),
                                  "bounds_exception")
            return self.c(0)

        return self.helper(names, "Keep write sets, caches and work buffers isolated.", body, "Always 0.")
