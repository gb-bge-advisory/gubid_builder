"""Put a changed native library source into the copy that `gubid` embeds.

`gubid build` compiles the native standard libraries from text stored in its own
program. After changing gubid/data/stdlib/NAME.c, run with the library ID:

    python3 scripts/embed_source.py 84 > batch.json
    gubid import work gubid/data/tools/gubid.json
    gubid graph-apply work batch.json
    gubid export work gubid/data/tools/gubid.json
    python3 scripts/make_bootstrap.py
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gubid.stdlib import catalog  # noqa: E402

STDLIB = ROOT / "gubid/data/stdlib"
PROGRAM = ROOT / "gubid/data/tools/gubid.json"
CHUNK = 1000


def native_sources():
    """Return the source file of each native standard library."""
    return {entry["library_id"]: STDLIB / entry["source"] for entry in catalog()["libraries"] if "abi" in entry}


class Program:
    def __init__(self, document=None):
        document = document or json.loads(PROGRAM.read_text(encoding="utf-8"))
        self.nodes = {row["id"]: row for row in document["raw_nodes"]}
        self.text = {row["node_id"]: row["value"] for row in document["text_constants"]}
        self.contains, self.refers = {}, {}
        for edge in sorted(document["edges"], key=lambda row: row["position"]):
            table = self.contains if edge["kind"] == 1 else self.refers
            table.setdefault(edge["source_id"], []).append(edge["target_id"])

    def function(self, library):
        intention = f"Write the C source of standard library {library}."
        found = [node for node, row in self.nodes.items()
                 if row["intention"] == intention and self.refers.get(node) is None
                 and len(self.contains.get(node, ())) == 3]
        if len(found) != 1:
            raise ValueError(f"gubid has no single function writing library {library}")
        return found[0]

    def strings(self, node):
        """Return the string constants used under a node, in order."""
        if node in self.text:
            return [self.text[node]]
        return [value for child in self.contains.get(node, ()) for value in self.strings(child)]

    def embedded(self, library):
        block = self.contains[self.function(library)][1]
        return "".join(self.strings(block))


def batch(program, library, source):
    function = program.function(library)
    first = program.contains[program.contains[function][1]][0]
    put = program.refers[first][0]
    second = program.contains[program.contains[first][0]][1]
    bytes_of = program.refers[program.contains[second][0]][0]
    operations = [{"op": "replace_body", "function": function, "body_as": "body", "return_as": "return",
                   "return_argument_as": "returned", "arguments": ["out"]}]
    chunks = [source[start:start + CHUNK] for start in range(0, len(source), CHUNK)]
    for position, chunk in enumerate(chunks):
        operations.append({"op": "call_inferred", "as": f"put{position}", "function": put, "block": "body",
                           "position": position, "arguments": [
                               {"value": {"arg": "out"}},
                               {"value": {"call": bytes_of, "args": [{"text": chunk}]}}]})
    operations.append({"op": "return", "as": "done", "ghost": "return", "definition": "returned",
                       "block": "body", "position": len(chunks), "value": {"int": 0}})
    return {"format": "gubid-graph-batch", "version": 1, "profile": "executable", "semantic": True,
            "operations": operations}


def main():
    sources = native_sources()
    if len(sys.argv) != 2 or not sys.argv[1].isdigit() or int(sys.argv[1]) not in sources:
        raise SystemExit(f"usage: embed_source.py LIBRARY, one of {', '.join(map(str, sorted(sources)))}")
    library = int(sys.argv[1])
    print(json.dumps(batch(Program(), library, sources[library].read_text(encoding="utf-8"))))


if __name__ == "__main__":
    main()
