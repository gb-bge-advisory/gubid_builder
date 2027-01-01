"""Run the tests in parallel, or only the tests affected by current changes.

Each worker process keeps its class fixture and takes one test at a time, so a
large test class is spread over several workers without splitting its file.
"""

import argparse
import json
import multiprocessing
from multiprocessing.connection import wait
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import traceback
import unittest


ROOT = Path(__file__).resolve().parents[1]
HINTS = ROOT / "tests" / "durations.json"
MAX_JOBS = 12


def default_jobs():
    return max(1, min(MAX_JOBS, os.cpu_count() or 1))


def _record_libraries(used):
    """Note which bundled libraries the current test module builds."""
    from gubid import stdlib

    import_source, resolve = stdlib.import_source, stdlib.resolve

    def recorded_import(library_id, path):
        used.add(library_id)
        return import_source(library_id, path)

    def recorded_resolve(required, *args, **kwargs):
        required = list(required)
        used.update(item[0] for item in required if item[2] == 1)
        return resolve(required, *args, **kwargs)

    stdlib.import_source, stdlib.resolve = recorded_import, recorded_resolve


def _entries(items):
    return [(str(test), text) for test, text in items]


def _worker(connection, paths, work, modules):
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = work
    tempfile.tempdir = work
    sys.path[:0] = paths
    used = set()
    _record_libraries(used)
    # As in a serial run, import everything before any test can patch it.
    for name in modules:
        __import__(name)
    current = None

    def leave():
        if current is None or getattr(current, "__unittest_skip__", False):
            return []
        errors = []
        try:
            current.tearDownClass()
        except Exception:
            errors.append((f"tearDownClass ({current.__module__}.{current.__qualname__})",
                           traceback.format_exc()))
        current.doClassCleanups()
        return errors

    while True:
        message = connection.recv()
        if message is None:
            connection.send(("stopped", leave()))
            return
        module_name, class_name, method = message
        used.clear()
        try:
            cls = getattr(__import__(module_name), class_name)
            if cls is not current:
                errors = leave()
                current = None
                if errors:
                    connection.send(("teardown", errors))
                started = time.monotonic()
                if not getattr(cls, "__unittest_skip__", False):
                    try:
                        cls.setUpClass()
                    except BaseException:
                        cls.doClassCleanups()
                        raise
                current = cls
                connection.send(("setup", time.monotonic() - started))
        except unittest.SkipTest as error:
            connection.send(("class-skip", str(error)))
            continue
        except Exception:
            connection.send(("class-error", traceback.format_exc()))
            continue
        test, result = cls(method), unittest.TestResult()
        started = time.monotonic()
        test.run(result)
        connection.send(("done", {
            "name": str(test), "seconds": time.monotonic() - started,
            "errors": _entries(result.errors), "failures": _entries(result.failures),
            "skips": _entries(result.skipped), "unexpected": len(result.unexpectedSuccesses),
            "libraries": sorted(used),
        }))


def _flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten(item)
        else:
            yield item


def _remote_key(test):
    cls = type(test)
    module = sys.modules.get(cls.__module__)
    method = getattr(test, "_testMethodName", "")
    if (module is None or cls.__module__.startswith("unittest.") or
            getattr(module, cls.__qualname__, None) is not cls or
            test.id() != f"{cls.__module__}.{cls.__qualname__}.{method}"):
        return None
    return cls.__module__, cls.__qualname__, method


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}


class _Run:
    def __init__(self, log):
        self.log = log
        self.run = self.unexpected = 0
        self.errors, self.failures, self.skips = [], [], []

    def add(self, done, counted=True):
        self.run += counted
        self.errors += done.get("errors", [])
        self.failures += done.get("failures", [])
        self.skips += done.get("skips", [])
        self.unexpected += done.get("unexpected", 0)
        if done.get("errors"):
            outcome = "ERROR"
        elif done.get("failures"):
            outcome = "FAIL"
        elif done.get("skips"):
            outcome = f"skipped {done['skips'][0][1]!r}"
        else:
            outcome = "ok"
        self.log.write(f"{done['name']} ... {outcome}\n")
        self.log.flush()

    def summary(self, seconds):
        for label, entries in (("ERROR", self.errors), ("FAIL", self.failures)):
            for name, text in entries:
                self.log.write(f"\n{'=' * 70}\n{label}: {name}\n{'-' * 70}\n{text}")
                if os.environ.get("GITHUB_ACTIONS") == "true":
                    # An annotation is readable through the API without downloading the log.
                    tail = text[-3000:].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
                    self.log.write(f"\n::error title={label} {name.split()[0]}::{tail}\n")
        counts = {"failures": len(self.failures), "errors": len(self.errors),
                  "skipped": len(self.skips), "unexpected_successes": self.unexpected}
        successful = not (self.failures or self.errors or self.unexpected)
        details = ", ".join(f"{name}={value}" for name, value in counts.items() if value)
        self.log.write(f"\n{'-' * 70}\nRan {self.run} tests in {seconds:.3f}s\n\n"
                       f"{'OK' if successful else 'FAILED'}{f' ({details})' if details else ''}\n")
        return {"run": self.run, **counts, "successful": successful,
                "skips": [{"test": name, "reason": reason} for name, reason in self.skips]}


def run_suite(suite, jobs, log, work, paths, timings=None):
    """Run a loaded suite and return unittest-compatible counts."""
    started = time.monotonic()
    outcome = _Run(log)
    local, groups = [], {}
    for test in _flatten(suite):
        key = _remote_key(test) if jobs > 1 else None
        if key is None:
            local.append(test)
        else:
            groups.setdefault(key[:2], []).append(key[2])

    hints, history = _read_json(HINTS), _read_json(timings) if timings else {}
    seconds = {**hints.get("tests", {}), **history.get("tests", {})}
    setups = {**hints.get("setup", {}), **history.get("setup", {})}
    libraries = history.get("libraries", {})
    estimate = lambda group, method: seconds.get(".".join((*group, method)), 1.0)
    for group, methods in groups.items():
        methods.sort(key=lambda method: estimate(group, method))

    context = multiprocessing.get_context("spawn")
    modules = sorted({module for module, _ in groups})
    workers = {}
    seen_libraries = {}
    broken = set()
    count = 0

    def start():
        nonlocal count
        directory = Path(work) / str(count)
        directory.mkdir(parents=True, exist_ok=True)
        count += 1
        parent, child = context.Pipe()
        process = context.Process(target=_worker, args=(child, list(paths), str(directory), modules))
        process.start()
        child.close()
        workers[parent] = {"process": process, "group": None, "method": None, "stopping": False}
        assign(parent)

    def remaining(group):
        return sum(estimate(group, method) for method in groups[group])

    def assign(connection):
        state = workers[connection]
        group = state["group"]
        if group is None or not groups.get(group):
            busy = [item["group"] for other, item in workers.items() if other is not connection]
            # Joining a class only pays off if what is left outweighs its setup.
            choices = [item for item, methods in groups.items() if methods and
                       (item not in busy or remaining(item) > setups.get(".".join(item), 30.0))]
            group = max(choices, key=lambda item: (
                (remaining(item) + setups.get(".".join(item), 0.0)) / (busy.count(item) + 1)),
                default=None)
        if group is None:
            state["stopping"] = True
            connection.send(None)
        else:
            state["group"], state["method"] = group, groups[group].pop()
            connection.send((*group, state["method"]))

    pending = sum(map(len, groups.values()))
    for _ in range(min(jobs, pending)):
        start()
    while workers:
        for connection in wait(list(workers)):
            state = workers[connection]
            try:
                kind, data = connection.recv()
            except (EOFError, OSError):
                state["process"].join()
                if not state["stopping"]:
                    name = ".".join((*state["group"], state["method"]))
                    outcome.add({"name": name, "errors": [(name, "Worker process died with exit code "
                                                           f"{state['process'].exitcode}\n")]})
                del workers[connection]
                connection.close()
                if any(groups.values()):
                    start()
                continue
            group = state["group"]
            if kind == "setup":
                name = ".".join(group)
                setups[name] = max(data, history.get("setup", {}).get(name, 0.0) * 0.5)
            elif kind == "done":
                outcome.add(data)
                seconds[".".join((*group, state["method"]))] = data["seconds"]
                seen_libraries.setdefault(group[0], set()).update(data["libraries"])
                assign(connection)
            elif kind in ("class-skip", "class-error"):
                if group not in broken:
                    broken.add(group)
                    name = f"setUpClass ({'.'.join(group)})"
                    key = "skips" if kind == "class-skip" else "errors"
                    outcome.add({"name": name, key: [(name, data)]}, counted=False)
                groups[group] = []
                state["group"] = None
                assign(connection)
            elif kind == "teardown":
                outcome.add({"name": data[0][0], "errors": data}, counted=False)
            elif kind == "stopped":
                if data:
                    outcome.add({"name": data[0][0], "errors": data}, counted=False)
                state["process"].join()
                del workers[connection]
                connection.close()

    if local:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.TestSuite(local))
        outcome.run += result.testsRun
        outcome.errors += _entries(result.errors)
        outcome.failures += _entries(result.failures)
        outcome.skips += _entries(result.skipped)
        outcome.unexpected += len(result.unexpectedSuccesses)
    if timings:
        for module, used in seen_libraries.items():
            libraries[module] = sorted(used | set(libraries.get(module, ())))
        Path(timings).parent.mkdir(parents=True, exist_ok=True)
        Path(timings).write_text(json.dumps(
            {"tests": {**history.get("tests", {}), **seconds}, "setup": setups,
             "libraries": libraries}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return outcome.summary(time.monotonic() - started)


def shard(suite, index, count, hints=None):
    """Return the tests of one of `count` parts, balanced by the committed durations.

    Every part is computed from the same tests and hints, so parts run on
    separate machines cover each test exactly once.
    """
    hints = _read_json(HINTS) if hints is None else hints
    seconds = hints.get("tests", {})
    loads, parts = [0.0] * count, [[] for _ in range(count)]
    for test in sorted(_flatten(suite), key=lambda test: (-seconds.get(test.id(), 1.0), test.id())):
        target = loads.index(min(loads))
        loads[target] += seconds.get(test.id(), 1.0)
        parts[target].append(test)
    return unittest.TestSuite(parts[index - 1])


def _shard_option(text):
    match = re.fullmatch(r"(\d+)/(\d+)", text)
    if not match or not 1 <= int(match[1]) <= int(match[2]):
        raise argparse.ArgumentTypeError("write K/N with 1 <= K <= N")
    return int(match[1]), int(match[2])


def _changed_files(base):
    git = lambda *args: subprocess.run(["git", "-C", str(ROOT), *args], check=True,
                                       capture_output=True, text=True).stdout.splitlines()
    return sorted(set(git("diff", "--name-only", "--relative", base)) |
                  set(git("ls-files", "--others", "--exclude-standard", "tests", "gubid", "scripts")))


def affected_modules(changed, libraries, test_sources):
    """Select test modules for changed files; None means everything is affected.

    libraries maps a module to the bundled libraries it was seen to build.
    test_sources maps every test module to its source text.
    """
    from gubid.stdlib import SOURCE_LIBRARIES

    by_file = {name: library for library, name in SOURCE_LIBRARIES.items()}
    by_file.update({"numeric-buffer.c": 5, "numeric-buffer.json": 5, "positioned-file.c": 6,
                    "positioned-file.json": 6, "positioned-buffer-functions.json": 6,
                    "process.c": 84, "process.json": 84, "float64.c": 85, "float64.json": 85})
    selected, changed_libraries = set(), set()
    for path in changed:
        parts = Path(path).parts
        name = parts[-1]
        if parts[0] == "tests" and name.startswith("test") and name.endswith(".py"):
            module = name[:-3]
            selected.add(module)
            selected.update(other for other, text in test_sources.items()
                            if re.search(rf"\b(from|import) {module}\b", text))
        elif parts[:3] == ("gubid", "data", "stdlib") and name in by_file:
            changed_libraries.add(by_file[name])
        elif parts[0] == "scripts" and name in ("run_tests.py", "windows_validation.py",
                                                "windows_step_validation.py"):
            selected.add("test_windows_validation")
        elif parts[0] in ("bootstrap", "gubid", "tests", "scripts"):
            return None
    if changed_libraries:
        mentions = [name for name, library in by_file.items() if library in changed_libraries]
        for module, text in test_sources.items():
            # Libraries built by a subprocess are not recorded, so those modules always run.
            if (module not in libraries or changed_libraries & set(libraries[module]) or
                    "subprocess" in text or any(name in text for name in mentions)):
                selected.add(module)
    return sorted(selected & set(test_sources))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="Test modules, classes or methods; default: all")
    parser.add_argument("--jobs", type=int, default=default_jobs(), help="Worker processes")
    parser.add_argument("--shard", type=_shard_option, metavar="K/N",
                        help="Run only part K of N, so that N machines share the suite")
    parser.add_argument("--affected", nargs="?", const="HEAD", metavar="REVISION",
                        help="Only tests affected by changes since a revision (default HEAD)")
    parser.add_argument("--write-hints", action="store_true",
                        help="Save the slow durations of earlier runs to tests/durations.json and exit")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    paths = [str(ROOT), str(ROOT / "tests")]
    sys.path[:0] = paths
    timings = ROOT / "build" / "test-timings.json"
    if args.write_hints:
        history = _read_json(timings)
        existing = {test.id() for test in _flatten(unittest.defaultTestLoader.discover(
            str(ROOT / "tests"), top_level_dir=str(ROOT / "tests")))}
        known = existing | {name.rsplit(".", 1)[0] for name in existing}
        hints = {key: {name: round(value) for name, value in history.get(key, {}).items()
                       if value >= 5 and name in known}
                 for key in ("tests", "setup")}
        HINTS.write_text(json.dumps(hints, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        return 0
    cache = ROOT / "build" / "compile-cache"
    os.environ.setdefault("GUBID_BUILD_CACHE", str(cache))
    for entry in cache.glob("*"):
        if time.time() - entry.stat().st_mtime > 7 * 86400:
            entry.unlink(missing_ok=True)
    names = args.names
    if args.affected:
        sources = {path.stem: path.read_text(encoding="utf-8") for path in (ROOT / "tests").glob("test*.py")}
        names = affected_modules(_changed_files(args.affected),
                                 _read_json(timings).get("libraries", {}), sources)
        if names == []:
            print("No affected tests.")
            return 0
        print("Affected modules:", "all" if names is None else " ".join(names), flush=True)
    suite = (unittest.defaultTestLoader.loadTestsFromNames(names) if names else
             unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests")))
    if args.shard:
        suite = shard(suite, *args.shard)
    with tempfile.TemporaryDirectory(prefix="gubid-tests-") as work:
        # CI temporary folders are reached through links or short names; tests compare real paths.
        result = run_suite(suite, args.jobs, sys.stderr, os.path.realpath(work), paths, timings)
    return 0 if result["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
