"""Time create, read, update and delete on native GUBID databases.

Linux only: the database directory uses POSIX journal publication. Library
compilation happens once per database and is not part of the measured times.
"""

import argparse
import cProfile
import json
import os
from pathlib import Path
import platform
import pstats
import sqlite3
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
if __package__ is None:
    sys.path.insert(0, str(ROOT))

from gubid.database import initialize
from gubid.helper import inspect_node
from gubid.migration import PAGE_SIZE
from gubid.spec import NodeKind
from gubid.store import DATABASE, Store


FIRST_NODE = 1_000_000  # IDs below this are reserved


def create_source(path, nodes):
    """A module holding `nodes` integer constants, each with a short intention."""
    initialize(path)
    with sqlite3.connect(path) as connection:
        ids = range(FIRST_NODE, FIRST_NODE + nodes)
        connection.executemany(
            "INSERT INTO raw_nodes (id, kind, intention) VALUES (?, ?, ?)",
            ((node, int(NodeKind.INTEGER_CONSTANT), f"Benchmark constant {node}") for node in ids))
        connection.executemany("INSERT INTO integer_constants VALUES (?, ?)", ((node, node) for node in ids))


def measure(nodes, directory, profile=False):
    directory = Path(directory)
    source = directory / "source.sqlite"
    create_source(source, nodes)
    target_directory = directory / "bench"
    store = Store(target_directory)
    result = {"nodes": nodes}
    target = FIRST_NODE + nodes // 2

    def read():
        with store.snapshot() as path:
            if inspect_node(path, target)["node"]["id"] != target:
                raise AssertionError(f"Node {target} was not read")

    def apply(operation):
        store.apply({"format": "gubid-graph-batch", "version": 1, "operations": [operation]})

    steps = (
        ("import", lambda: Store.create(source, target_directory)),
        ("read", read),
        ("create", lambda: apply({"op": "node", "kind": int(NodeKind.INTEGER_CONSTANT),
                                  "id": FIRST_NODE + nodes, "value": 1})),
        ("update", lambda: apply({"op": "intention", "node": target, "value": "Updated"})),
        ("delete", lambda: apply({"op": "remove_node", "node": FIRST_NODE + nodes})),
    )
    for name, step in steps:
        profiler = cProfile.Profile() if profile else None
        if profiler:
            profiler.enable()
        started = time.perf_counter()
        step()
        result[f"{name}_seconds"] = round(time.perf_counter() - started, 3)
        if name == "import":
            result["pages"] = os.path.getsize(target_directory / DATABASE) // PAGE_SIZE
            store.runtime()  # load the libraries outside the timed steps
        if profiler:
            profiler.disable()
            print(f"\n== {nodes} nodes: {name} ==", file=sys.stderr)
            pstats.Stats(profiler, stream=sys.stderr).sort_stats("tottime").print_stats(12)
        print(json.dumps({"nodes": nodes, "step": name, "seconds": result[f"{name}_seconds"],
                          "pages": result.get("pages")}), file=sys.stderr, flush=True)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes", type=int, nargs="+", required=True, help="Database sizes in nodes")
    parser.add_argument("--profile", action="store_true", help="Print the costliest Python functions")
    parser.add_argument("--output", help="Also write the results to this new JSON file")
    args = parser.parse_args(argv)
    os.environ.setdefault("GUBID_BUILD_CACHE", str(ROOT / "build" / "compile-cache"))
    results = []
    with tempfile.TemporaryDirectory(prefix="gubid-bench-") as directory:
        for nodes in args.nodes:
            work = Path(directory) / str(nodes)
            work.mkdir()
            results.append(measure(nodes, work, args.profile))
    document = {"format": "gubid-benchmark", "version": 1, "machine": platform.machine(),
                "cpus": os.cpu_count(), "python": platform.python_version(), "results": results}
    text = json.dumps(document, indent=2) + "\n"
    if args.output:
        with open(args.output, "x", encoding="utf-8") as output:
            output.write(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
