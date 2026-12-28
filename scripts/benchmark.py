"""Time create, read, update and delete on native GUBID databases.

Linux only: it uses the POSIX journal publication of the native catalog. Library
compilation is done once and is not part of the measured times.
"""

import argparse
import cProfile
import ctypes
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
from gubid.native_build import build_native_catalog_libraries
from gubid.native_catalog import (NativeCatalogJournal, NativeCatalogRuntime, RecoveredNativeCatalog,
                                  _scan_native_node_count, apply_native_graph_batch,
                                  get_native_catalog_rows, migrate_snapshot_to_native,
                                  plan_native_migration)
from gubid.migration import PAGE_SIZE, CatalogSnapshot
from gubid.spec import NodeKind


IDENTITY = 1234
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


class Database:
    def __init__(self, runtime, directory):
        self.runtime, self.directory, self.name = runtime, str(directory), "bench"
        self.path = os.path.join(self.directory, self.name)
        self.journal = None
        self.transaction = 1000

    def migrate(self, source):
        with CatalogSnapshot(str(source), table_count=9) as snapshot:
            plan = plan_native_migration(snapshot, directory_path=self.directory, destination_name=self.name,
                                         identity=IDENTITY, first_transaction=1)
            # Migration reserves only the minimum; leave room for the inserts.
            plan["options"]["free_pages"] += 8
            migrate_snapshot_to_native(self.runtime, snapshot, **plan["options"])
        # A completed commit removes its journal, so any unused recovery name works.
        self.journal = ".bench.recovery"

    def recovered(self):
        return RecoveredNativeCatalog(self.runtime, self.path, 1, IDENTITY, directory_path=self.directory,
                                      database_name=self.name, journal_name=self.journal)

    def read(self, node):
        with self.recovered() as view:
            count, _ = _scan_native_node_count(self.runtime, view.cache, 16, set(), table_count=9)
            row, = get_native_catalog_rows(self.runtime, view.cache, 16, count,
                                           [("raw_nodes", node)])
        if row is None or row["id"] != node:
            raise AssertionError(f"Node {node} was not read")

    def apply(self, operation):
        self.transaction += 1
        temporary = f".bench.{self.transaction}.tmp"
        journal = f".bench.{self.transaction}.journal"
        document = {"format": "gubid-graph-batch", "version": 1, "operations": [operation]}
        with self.recovered() as view:
            with NativeCatalogJournal(self.runtime, os.path.join(self.directory, temporary)) as handle:
                apply_native_graph_batch(
                    self.runtime, document, view.cache, handle.handle, self.transaction, 64,
                    directory_path=self.directory, database_name=self.name,
                    temporary_name=temporary, journal_name=journal)


def measure(runtime, nodes, directory, profile=False):
    directory = Path(directory)
    source = directory / "source.sqlite"
    create_source(source, nodes)
    database = Database(runtime, directory)
    result = {"nodes": nodes}
    target = FIRST_NODE + nodes // 2
    steps = (
        ("migrate", lambda: database.migrate(source)),
        ("read", lambda: database.read(target)),
        ("create", lambda: database.apply({"op": "node", "kind": int(NodeKind.INTEGER_CONSTANT),
                                           "id": FIRST_NODE + nodes, "value": 1})),
        ("update", lambda: database.apply({"op": "intention", "node": target, "value": "Updated"})),
        ("delete", lambda: database.apply({"op": "remove_node", "node": FIRST_NODE + nodes})),
    )
    for name, step in steps:
        profiler = cProfile.Profile() if profile else None
        if profiler:
            profiler.enable()
        started = time.perf_counter()
        step()
        result[f"{name}_seconds"] = round(time.perf_counter() - started, 3)
        if name == "migrate":
            result["pages"] = os.path.getsize(database.path) // PAGE_SIZE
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
        artifacts = build_native_catalog_libraries(Path(directory) / "libraries", "bench")
        runtime = NativeCatalogRuntime({library: ctypes.CDLL(str(path.resolve()))
                                        for library, path in artifacts.items()})
        for nodes in args.nodes:
            work = Path(directory) / str(nodes)
            work.mkdir()
            results.append(measure(runtime, nodes, work, args.profile))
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
