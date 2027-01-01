"""What the compact text form needs to know about an existing program.

A change written as text names nodes of the database the way `function-show`
does (`f123`, `p456`, `v789`, `type12`, `L7212:1`). This reads their types and
signatures from `gubid export`, and runs the native `gubid` tool.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .spec import NodeKind
from .textform import _HEADER, TextError, parse

_LIST_TYPE, _FUNCTION_TYPE, _MAP_TYPE = 42, 39, 43


def find_tool(path=None):
    tool = path or os.environ.get("GUBID_TOOL") or shutil.which("gubid")
    if not tool:
        raise ValueError("The native gubid tool is needed: give --gubid PATH or set GUBID_TOOL")
    return str(tool)


def run_tool(tool, *arguments, stdin=None):
    done = subprocess.run([tool, *arguments], input=stdin, capture_output=True, text=True, encoding="utf-8",
                          check=False)
    if done.returncode:
        raise ValueError((done.stderr + done.stdout).strip())
    return done.stdout


class Program:
    """Types and signatures of the nodes of an exported program."""

    def __init__(self, document):
        self.kinds = {node["id"]: node["kind"] for node in document["raw_nodes"]}
        self.intentions = {node["id"]: node.get("intention", "") for node in document["raw_nodes"]}
        self.texts = {item["node_id"]: item["value"] for item in document["text_constants"]}
        self.imports = {(item["library_id"], item["external_id"]): item["local_node_id"]
                        for item in document["library_imports"]}
        self.edges = {}
        for edge in sorted(document["edges"], key=lambda edge: edge["position"]):
            self.edges.setdefault((edge["source_id"], edge["kind"]), []).append(edge["target_id"])

    @classmethod
    def read(cls, tool, directory):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary, "program.json")
            run_tool(tool, "export", str(directory), str(output))
            return cls(json.loads(output.read_text(encoding="utf-8")))

    def children(self, node):
        return self.edges.get((node, 1), [])

    def references(self, node):
        return self.edges.get((node, 2), [])

    def type_of(self, node):
        """The type of a variable, parameter, return value or record field."""
        references = self.references(node)
        return references[0] if references else None

    def is_function(self, node):
        return self.kinds.get(node) in (NodeKind.FUNCTION_DEFINITION, NodeKind.EXTERNAL_FUNCTION)

    def signature(self, function):
        """(parameter nodes, return definition node) of a function or import."""
        if not self.is_function(function):
            raise KeyError(function)
        prototype = next(node for node in self.children(function)
                         if self.kinds[node] == NodeKind.FUNCTION_PROTOTYPE)
        returns, parameters = self.children(prototype)[:2]
        return self.children(parameters), self.children(returns)[0]

    def type_info(self, node):
        kind = self.kinds.get(node)
        references = self.references(node)
        if kind == _LIST_TYPE:
            return ("list", references[0])
        if kind == _MAP_TYPE:
            return ("map", references[0], references[1])
        if kind == _FUNCTION_TYPE:
            return ("function", references[1:], references[0])
        if kind == NodeKind.AGGREGATE_TYPE:
            return ("record", {self.texts[field]: (field, self.type_of(field)) for field in references})
        return None

    def types(self):
        return (node for node, kind in self.kinds.items()
                if kind in (_LIST_TYPE, _MAP_TYPE, _FUNCTION_TYPE))

    def variables(self, functions):
        """The variables declared in the bodies of these functions, by node."""
        owner = self.owners()
        return {node for node, function in owner.items()
                if function in functions and self.kinds[node] == NodeKind.VARIABLE}

    def owners(self):
        """The function holding each node of a function body."""
        owner = {}
        for function, kind in self.kinds.items():
            if kind != NodeKind.FUNCTION_DEFINITION:
                continue
            pending = [function]
            while pending:
                node = pending.pop()
                owner[node] = function
                pending.extend(self.children(node))
        return owner

    def closures(self, functions):
        """Functions, not among these, that read variables declared inside them; nearest first."""
        owner = self.owners()
        found, current = [], set(functions)
        while current:
            variables = self.variables(current)
            current = {owner[source] for (source, kind), targets in self.edges.items()
                       if kind == 2 and source in owner and variables.intersection(targets)}
            current -= set(functions) | set(found)
            found.extend(sorted(current))
        return found


def shown(tool, directory, function):
    """The text of one function as `function-show` prints it, without what follows it."""
    lines = []
    for line in run_tool(tool, "function-show", str(directory), str(function)).split("\n"):
        if lines and line and not line.startswith(" "):
            break
        if lines or line.split(" ")[0] == f"f{function}":
            lines.append(line)
    return "\n".join(lines).rstrip() + "\n"


def change(tool, directory, source):
    """Return the graph batch of a text that changes an existing program.

    Functions that read variables of a replaced body are rewritten with it,
    unchanged unless the text holds them too.
    """
    program = Program.read(tool, directory)
    headers = (_HEADER.fullmatch(line.split("#")[0].split("  [")[0].rstrip()) for line in source.split("\n"))
    replaced = [int(header.group(1)) for header in headers if header]
    for function in program.closures(replaced):
        source = source.rstrip("\n") + "\n\n" + shown(tool, directory, function)
    return parse(source, program)


def apply(directory, source, tool=None, preview=False):
    """Apply compact text to a program directory; return the tool's report."""
    tool = find_tool(tool)
    try:
        batch = change(tool, directory, source)
    except TextError as error:
        raise ValueError(str(error)) from error
    options = ["--preview"] if preview else []
    return run_tool(tool, "graph-apply", str(directory), "-", "--brief", *options,
                    stdin=json.dumps(batch))
