"""Provisional identifiers from the machine-readable language registry."""

from enum import IntEnum
import json
from pathlib import Path


REGISTRY = json.loads(
    (Path(__file__).resolve().parent.parent / "knowledge" / "node-kinds.json").read_text(
        encoding="utf-8"
    )
)
NodeKind = IntEnum("NodeKind", {item["name"]: item["id"] for item in REGISTRY["kinds"]})
BUILTINS = REGISTRY["builtins"]
RESERVED_NODE_ID_MAX = REGISTRY["reserved_node_id_max"]
