"""Discover and prepare the bundled, database-backed standard libraries."""

import json
from pathlib import Path
import re
import shutil
import tempfile

from .interchange import import_json


ROOT = Path(__file__).resolve().parent / "data" / "stdlib"


def catalog():
    """Return the versioned standard-library catalog."""
    data = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or type(data.get("format_version")) is not int
        or data["format_version"] != 1
        or type(data.get("bundle_version")) is not int
        or data["bundle_version"] < 1
        or not isinstance(data.get("libraries"), list)
    ):
        raise ValueError("Unsupported standard-library catalog")
    seen = set()
    for entry in data["libraries"]:
        if not isinstance(entry, dict):
            raise ValueError("Invalid standard-library catalog entry")
        library_id = entry.get("library_id")
        source = entry.get("source")
        functions = entry.get("functions")
        if (
            type(library_id) is not int or not 0 < library_id < 2**63
            or library_id in seen
            or type(entry.get("version")) is not int or entry["version"] < 1
            or not isinstance(source, str) or not source or Path(source).name != source
            or not isinstance(functions, list) or not functions
        ):
            raise ValueError("Invalid standard-library catalog entry")
        seen.add(library_id)
        ids = set()
        for function in functions:
            if not isinstance(function, dict):
                raise ValueError("Invalid standard-library function")
            external_id = function.get("external_id")
            if (
                type(external_id) is not int or not 0 < external_id < 2**63
                or external_id in ids or function.get("parameters") != []
                or function.get("result") != "int64"
            ):
                raise ValueError("Invalid standard-library function")
            ids.add(external_id)
    return data


def resolve(required, root, cc, ar):
    """Prepare bundled libraries referenced by a program and return manifests."""
    from .build import ABI, _target, build_library

    standard = [(library_id, external_id, version)
                for library_id, external_id, source, version in required if source == 1]
    if not standard:
        return []
    data = catalog()
    by_id = {entry["library_id"]: entry for entry in data["libraries"]}
    needed = {library_id for library_id, _, _ in standard}
    for library_id, external_id, version in standard:
        if version != data["bundle_version"]:
            raise ValueError(f"Unsupported standard-library bundle version: {version}")
        if library_id not in by_id or external_id not in {
            entry["external_id"] for entry in by_id[library_id]["functions"]
        }:
            raise ValueError(f"Missing library {library_id} external function {external_id}")
    target = _target(cc)
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", target):
        raise ValueError("Unsupported compiler target identifier")
    manifests = []
    for library_id in sorted(needed):
        entry = by_id[library_id]
        source_name = entry["source"]
        destination = (
            Path(root) / "compiled-data" / "stdlib" / target
            / f"bundle-{data['bundle_version']}" / f"library-{library_id}"
        )
        manifest = destination / "manifest.json"
        if destination.is_symlink():
            raise ValueError("Standard-library cache cannot be a symbolic link")
        if destination.exists():
            if not manifest.is_file():
                raise ValueError(f"Incomplete standard-library cache: {destination}")
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".gubid-stdlib-", dir=destination.parent) as temp:
                work = Path(temp)
                database = work / "source.sqlite"
                import_json(database, (ROOT / source_name).read_text(encoding="utf-8"))
                source, obj, archive, generated_manifest = build_library(
                    database, f"stdlib-{library_id}", cc=cc, ar=ar, output_root=work / "build"
                )
                document = json.loads(generated_manifest.read_text(encoding="utf-8"))
                expected = sorted(item["external_id"] for item in entry["functions"])
                if document["library_id"] != library_id or document["exports"] != expected:
                    raise ValueError(f"Standard-library catalog mismatch for {library_id}")
                stage = work / "install"
                stage.mkdir()
                for item in (database, source, obj, archive):
                    shutil.copyfile(item, stage / item.name)
                document["archive"] = archive.name
                (stage / "manifest.json").write_text(
                    json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                stage.rename(destination)
        document = json.loads(manifest.read_text(encoding="utf-8"))
        expected = sorted(item["external_id"] for item in entry["functions"])
        if document != {
            "format": "gubid-static-library",
            "format_version": 1,
            "abi": ABI,
            "target": target,
            "library_id": library_id,
            "exports": expected,
            "archive": f"libstdlib-{library_id}.a",
        } or not (destination / f"libstdlib-{library_id}.a").is_file():
            raise ValueError(f"Invalid standard-library cache: {destination}")
        manifests.append(manifest)
    return manifests
