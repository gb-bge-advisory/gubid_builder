"""Grade the database an evaluation agent worked on.

Run: PYTHONPATH=. python3 evaluation/grade.py DIRECTORY

Builds the inventory library from the database directory and checks the fix and
extension tasks by calling it. Prints one JSON object. The explanation task is
graded by reading the agent's answer.
"""

import ctypes
import json
from pathlib import Path
import shutil
import sys
import tempfile

from gubid.audit import intention_gaps
from gubid.build import build_library
from gubid.store import Store

LIBRARY_ID = 5001


class Failed(Exception):
    """A call into the library reported an error code."""


def load(store, work):
    with store.snapshot() as database:
        _, _, artifact, _ = build_library(database, "inventory", output_root=work, linkage="shared")
        gaps = intention_gaps(database)["total"]
    # A shared build leaves its dependencies in separate directories; the loader needs them beside it.
    for dependency in (work / "compiled-data").rglob(f"*{artifact.suffix}"):
        shutil.copy(dependency, artifact.parent)
    return ctypes.CDLL(str(artifact)), gaps


class Text(ctypes.Structure):
    _fields_ = [("data", ctypes.c_char_p), ("length", ctypes.c_size_t)]


def text(value):
    data = str(value).encode()
    return Text(data, len(data))


def caller(library):
    def call(external, *values):
        function = getattr(library, f"gubid_lib_{LIBRARY_ID}_fn_{external}")
        function.argtypes = [Text if isinstance(value, Text) else ctypes.c_int64
                             for value in values] + [ctypes.POINTER(ctypes.c_int64)]
        function.restype = ctypes.c_int64
        result = ctypes.c_int64()
        if function(*values, ctypes.byref(result)):
            raise Failed(f"function {external}{values} reported an error")
        return result.value
    return call


def expect(actual, wanted, what):
    if actual != wanted:
        raise AssertionError(f"{what}: got {actual}, expected {wanted}")


def rejected(call, external, *values):
    try:
        call(external, *values)
    except Failed:
        return
    raise AssertionError(f"function {external}{values} should report an error")


def stocked(call):
    inventory = call(1, 10)
    for item, quantity, price in ((11, 5, 100), (12, 2, 30), (13, 7, 4)):
        call(2, inventory, item, quantity, price)
    return inventory


def check_existing(call):
    inventory = stocked(call)
    expect(call(5, inventory), 588, "total value")
    expect(call(3, inventory, 12), 2, "quantity")
    expect(call(3, inventory, 99), -1, "quantity of an absent item")
    rejected(call, 2, inventory, 11, 1, 1)
    rejected(call, 2, inventory, 14, -1, 1)
    with tempfile.TemporaryDirectory() as work:
        saved = text(Path(work) / "inventory.bin")
        call(8, inventory, saved)
        rejected(call, 8, inventory, saved)
        rejected(call, 9, text(Path(work) / "missing.bin"))
        loaded = call(9, saved)
    expect(call(5, loaded), 588, "total value after save and load")
    expect(call(6, loaded), 3, "count after save and load")
    call(7, loaded)
    call(7, inventory)


def check_fix(call):
    inventory = stocked(call)
    expect(call(4, inventory, 11), 1, "remove")
    expect(call(4, inventory, 11), 0, "remove again")
    expect(call(6, inventory), 2, "count after removal")
    expect(call(5, inventory), 88, "total value after removing the first item")
    expect(call(4, inventory, 12), 1, "remove the last slot")
    expect(call(5, inventory), 28, "total value after removing the last slot")
    call(7, inventory)


def check_restock(call):
    inventory = stocked(call)
    expect(call(10, inventory, 12, 10), 12, "restock result")
    expect(call(3, inventory, 12), 12, "quantity after restock")
    expect(call(5, inventory), 888, "total value after restock")
    rejected(call, 10, inventory, 99, 1)
    rejected(call, 10, inventory, 12, 0)
    rejected(call, 10, inventory, 12, -3)
    expect(call(3, inventory, 12), 12, "quantity after rejected restocks")
    call(7, inventory)


def check_low_stock(call):
    inventory = stocked(call)
    expect(call(11, inventory, 5), 1, "items below 5")
    expect(call(11, inventory, 6), 2, "items below 6")
    expect(call(11, inventory, 0), 0, "items below 0")
    expect(call(11, inventory, 100), 3, "items below 100")
    expect(call(11, call(1, 3), 100), 0, "empty inventory")
    call(7, inventory)


def grade(directory):
    report = {}
    with tempfile.TemporaryDirectory() as work:
        try:
            store = Store(directory)
            report["store_check"] = "ok" if store.check() else "empty"
            library, report["intention_gaps"] = load(store, Path(work))
        except Exception as error:
            report["build"] = f"failed: {error}"
            return report
        report["build"] = "ok"
        call = caller(library)
        for name, check in (("existing", check_existing), ("fix", check_fix),
                            ("restock", check_restock), ("low_stock", check_low_stock)):
            try:
                check(call)
                report[name] = "pass"
            except (AssertionError, Failed, AttributeError) as error:
                report[name] = f"fail: {error}"
    return report


if __name__ == "__main__":
    print(json.dumps(grade(sys.argv[1]), indent=2))
