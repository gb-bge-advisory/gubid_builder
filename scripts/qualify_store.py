#!/usr/bin/env python3
"""Randomized, interrupted-write qualification of a GUBID database directory.

Random graph batches go to a database directory and to a SQLite reference. Most
`graph-apply` processes, and some recoveries, are killed. After every round the
directory must export either the old or the new reference state. This covers
process death only, not power loss.
"""
import argparse
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gubid.example import create_example  # noqa: E402
from gubid.helper import apply_batch  # noqa: E402
from gubid.interchange import export_json  # noqa: E402
from gubid.spec import RESERVED_NODE_ID_MAX, NodeKind  # noqa: E402


def _command(*arguments):
    return [sys.executable, "-m", "gubid", *map(str, arguments)]


def _run(*arguments):
    result = subprocess.run(_command(*arguments), cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"{arguments[0]} failed: {result.stderr.strip()}")
    return result.stdout


def _interrupt(arguments, store, rng, duration):
    """Run a command and kill it, either at a random time or while a journal exists.

    Return True when the process was killed before it finished.
    """
    at_journal = rng.random() < 0.5
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(_command(*arguments), cwd=ROOT, stdout=subprocess.DEVNULL,
                                   stderr=errors)
        try:
            if at_journal:
                while process.poll() is None and not any(store.glob("tx-*.journal")):
                    time.sleep(0.0002)
                time.sleep(rng.choice((0, rng.uniform(0, 0.005))))
            else:
                time.sleep(rng.uniform(0, duration))
        finally:
            killed = process.poll() is None
            if killed:
                process.kill()
            process.wait()
        if not killed and process.returncode:
            errors.seek(0)
            raise AssertionError(f"{arguments[0]} failed: {errors.read().decode(errors='replace')}")
    return killed


def _random_batch(rng, live, next_node):
    """Return a batch adding, changing and removing text constants, and the new live list."""
    live, operations = list(live), []
    for _ in range(rng.choice((1, 3, 10, 60))):
        value = "x" * rng.choice((rng.randrange(1, 100), rng.randrange(100, 1500),
                                  rng.randrange(1500, 12000)))
        choice = rng.random()
        if live and choice < 0.2:
            operations.append({"op": "remove_node", "node": live.pop(rng.randrange(len(live)))})
        elif live and choice < 0.45:
            operations.append({"op": "constant", "node": rng.choice(live), "value": value})
        else:
            operations.append({"op": "node", "id": next_node, "kind": int(NodeKind.TEXT_CONSTANT),
                               "value": value})
            live.append(next_node)
            next_node += 1
    return {"format": "gubid-graph-batch", "version": 1, "operations": operations}, live, next_node


def qualify(work, rounds, seed):
    rng = random.Random(seed)
    reference, store = work / "reference.sqlite", work / "program"
    candidate, batch_path = work / "candidate.sqlite", work / "batch.json"
    create_example(reference)
    _run("store-create", reference, store)
    counts = dict.fromkeys(("rounds", "committed", "rolled_back", "killed", "interrupted_commits",
                            "killed_recoveries"), 0)
    live, next_node, duration = [], RESERVED_NODE_ID_MAX + 1_000_000, 1.0
    for number in range(rounds):
        batch, new_live, next_node = _random_batch(rng, live, next_node)
        batch_path.write_text(json.dumps(batch), encoding="utf-8")
        shutil.copyfile(reference, candidate)
        apply_batch(candidate, batch)
        before, after = export_json(reference), export_json(candidate)

        killed = False
        if rng.random() < 0.8:
            killed = _interrupt(("graph-apply", store, batch_path), store, rng, duration)
        else:
            started = time.monotonic()
            _run("graph-apply", store, batch_path)
            duration = time.monotonic() - started
        counts["killed"] += killed
        if any(store.glob("tx-*.journal")):
            counts["interrupted_commits"] += 1
            if rng.random() < 0.5:
                counts["killed_recoveries"] += _interrupt(("export", store), store, rng, duration)

        found = _run("export", store)
        if found == after:
            shutil.copyfile(candidate, reference)
            live = new_live
            counts["committed"] += 1
        elif found == before and killed:
            counts["rolled_back"] += 1
        else:
            raise AssertionError(f"Round {number}: the database matches neither allowed state")
        if number % 10 == 9 or number == rounds - 1:
            _run("store-check", store)
        counts["rounds"] += 1
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--work", type=Path, help="New working directory, kept afterwards")
    arguments = parser.parse_args(argv)
    if arguments.work:
        arguments.work.mkdir()
        work = arguments.work.resolve()
    else:
        work = Path(tempfile.mkdtemp(prefix="gubid-qualify-"))
    try:
        counts = qualify(work, arguments.rounds, arguments.seed)
    except AssertionError as error:
        print(f"FAILED (seed {arguments.seed}, files in {work}): {error}", file=sys.stderr)
        return 1
    print(json.dumps({"seed": arguments.seed, **counts}))
    if not arguments.work:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
