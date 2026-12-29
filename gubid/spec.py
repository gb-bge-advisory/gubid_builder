"""Provisional identifiers from the machine-readable language registry."""

from enum import IntEnum
import json
import math
from pathlib import Path
import re
import struct


REGISTRY = json.loads(
    (Path(__file__).resolve().parent / "data" / "node-kinds.json").read_text(
        encoding="utf-8"
    )
)
NodeKind = IntEnum("NodeKind", {item["name"]: item["id"] for item in REGISTRY["kinds"]})
BUILTINS = REGISTRY["builtins"]
RESERVED_NODE_ID_MAX = REGISTRY["reserved_node_id_max"]
# Standard libraries implemented in C, by library ID. The catalog names their sources.
NATIVE_LIBRARY_ABIS = {
    2: "gubid-text-io-v1", 3: "gubid-bytes-v1", 4: "gubid-binary-file-v1",
    5: "gubid-numeric-buffer-v1", 6: "gubid-positioned-file-v1", 8: "gubid-storage-path-v1",
    84: "gubid-process-v1", 85: "gubid-float64-v1",
}


def _float64_operations():
    """Map each built-in float64 operation to (argument names, argument type, result type)."""
    operations = {}
    for name in ("add", "subtract", "multiply", "divide", "negate", "absolute",
                 "less", "equal", "not_equal", "less_equal", "greater", "greater_equal"):
        sides = ("value",) if name in ("negate", "absolute") else ("left", "right")
        result = "int64_type" if "less" in name or "equal" in name or "greater" in name else "float64_type"
        operations[f"{name}_float64"] = (
            tuple(f"{name}_float64_{side}_argument" for side in sides), "float64_type", result)
    for name, source, result in (("int64_to_float64", "int64_type", "float64_type"),
                                 ("float64_to_int64", "float64_type", "int64_type")):
        operations[name] = ((f"{name}_value_argument",), source, result)
    return operations


FLOAT64_OPERATIONS = _float64_operations()


_DECIMAL = re.compile(r"[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?")


def float64_bits(value):
    """Return the signed integer holding the IEEE 754 bits of a finite number or decimal text."""
    number = math.nan
    if type(value) in (int, float) or (type(value) is str and _DECIMAL.fullmatch(value)):
        try:
            number = float(value)
        except OverflowError:
            pass
    if not math.isfinite(number):
        raise ValueError("float64 constant must be a finite number or decimal text")
    return struct.unpack("<q", struct.pack("<d", number))[0]


def float64_value(bits):
    return struct.unpack("<d", struct.pack("<q", bits))[0]
