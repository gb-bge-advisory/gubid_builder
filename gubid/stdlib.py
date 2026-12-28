"""Discover and prepare the bundled, database-backed standard libraries."""

from functools import lru_cache
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .build_cache import compile_cached
from .interchange import import_json
from .spec import BUILTINS, REGISTRY


ROOT = Path(__file__).resolve().parent / "data" / "stdlib"
CACHE_VERSION = "toolchain-v11"
SOURCE_LIBRARIES = {7: "int64-vector.json", 9: "page-io.json", 10: "journal.json", 11: "page-cache.json",
                    12: "record-page.json", 13: "page-map.json", 14: "routing-page.json",
                    15: "two-level-reader.json", 16: "two-level-staging.json", 17: "single-tree.json",
                    18: "page-write-set.json", 19: "transactional-tree.json", 20: "overflow-page.json",
                    21: "overflow-reader.json", 22: "overflow-writer.json", 23: "value-envelope.json",
                    24: "value-tree.json", 25: "allocation-bitmap.json", 26: "bitmap-staging.json",
                    27: "graph-records.json", 28: "utf8.json", 29: "node-store.json",
                    30: "edge-store.json", 31: "graph-validation.json", 32: "constant-records.json",
                    33: "integer-constant-store.json", 34: "text-constant-store.json",
                    35: "constant-validation.json", 36: "metadata-records.json", 37: "metadata-store.json",
                    38: "metadata-validation.json", 39: "binding-records.json",
                    40: "export-store.json", 41: "import-store.json", 42: "binding-validation.json",
                    43: "multi-tree.json", 44: "root-directory.json", 45: "directory-tree.json",
                    46: "graph-catalog.json", 47: "catalog-validation.json", 48: "signed-edges.json",
                    49: "signed-graph-validation.json", 50: "shared-splits.json", 51: "growing-catalog.json",
                    52: "shared-growth.json", 53: "validated-growth.json", 54: "shared-overflow.json",
                    55: "bytes-constant-store.json", 56: "byte-catalog-validation.json",
                    57: "byte-graph-validation.json", 58: "byte-validated-growth.json",
                    59: "text.json", 60: "bitmap-range-descriptor.json",
                    61: "bitmap-range-sequence.json", 62: "bitmap-range-verifier.json",
                    63: "int64-bits.json", 64: "multi-bitmap-staging.json", 65: "int64-math.json",
                    66: "bitmap-ownership.json", 67: "tree-inventory.json",
                    68: "multi-bitmap-transaction.json", 69: "bitmap-directory-page.json",
                    70: "bitmap-root-directory.json", 71: "adjacency-keys.json", 72: "adjacency-leaf.json",
                    73: "adjacency-root.json", 74: "adjacency-tree.json", 75: "adjacency-manifest.json",
                    76: "indexed-root-directory.json", 77: "discovered-index-metadata.json",
                    78: "graph-phase-inputs.json", 79: "graph-phase-coordinator.json",
                    80: "indexed-graph-coordinator.json", 81: "deep-tree.json"}


def import_source(library_id, path):
    """Create a code database for an experimental GUBID-authored library."""
    source = SOURCE_LIBRARIES.get(library_id)
    if source is None:
        raise ValueError(f"Unknown source library: {library_id}")
    import_json(path, (ROOT / source).read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def _entries(load, root, version):
    # The arguments are the cache key, so a replaced loader or data root is honoured.
    return {entry["library_id"]: entry for entry in load(version)["libraries"]}


def library_entry(library_id, version=None):
    """Return one shared, read-only catalog entry, or None."""
    return _entries(catalog, ROOT, version).get(library_id)


def catalog(version=None):
    """Return the versioned standard-library catalog."""
    if version is not None and version not in (1, 2, 3, 4, 5, 6, 7):
        raise ValueError(f"Unsupported standard-library bundle version: {version}")
    filename = f"catalog-v{version}.json" if version in (1, 2, 3) else "catalog.json"
    data = json.loads((ROOT / filename).read_text(encoding="utf-8"))
    if version in (None, 5, 6, 7):
        if (not isinstance(data, dict) or type(data.get("bundle_version")) is not int
                or data["bundle_version"] != 4 or not isinstance(data.get("libraries"), list)):
            raise ValueError("Unsupported standard-library catalog")
        data["bundle_version"] = 7 if version is None else version
        data["libraries"].append(json.loads((ROOT / "numeric-buffer.json").read_text(encoding="utf-8")))
        data["libraries"].append(json.loads((ROOT / "positioned-file.json").read_text(encoding="utf-8")))
        if version != 5:
            data["libraries"].append(json.loads((ROOT / "storage-path.json").read_text(encoding="utf-8")))
        if version in (None, 7):
            positioned = next(item for item in data["libraries"] if item["library_id"] == 6)
            positioned["functions"].extend(json.loads(
                (ROOT / "positioned-buffer-functions.json").read_text(encoding="utf-8")))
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
                or external_id in ids
                or not isinstance(function.get("parameters"), list)
                or any(item not in ("int64", "text", "bytes") for item in function["parameters"])
                or function.get("result") not in ("int64", "text", "bytes")
            ):
                raise ValueError("Invalid standard-library function")
            throws = function.get("throws", [])
            known = {BUILTINS[name] for name in REGISTRY["exception_parents"]}
            if (not isinstance(throws, list) or
                    any(type(item) is not int or item not in known for item in throws) or
                    len(throws) != len(set(throws))):
                raise ValueError("Invalid standard-library exception metadata")
            ids.add(external_id)
    return data


def resolve(required, root, cc, ar, linkage="static"):
    """Prepare bundled libraries referenced by a program and return manifests."""
    from .build import ABI, _target, _tool_environment, build_library

    if linkage not in ("static", "shared"):
        raise ValueError("Linkage must be static or shared")

    standard = [(library_id, external_id, version)
                for library_id, external_id, source, version in required if source == 1]
    if not standard:
        return []
    needed = {}
    for library_id, external_id, version in standard:
        data = catalog(version)
        if data["bundle_version"] != version:
            raise ValueError(f"Unsupported standard-library bundle version: {version}")
        by_id = {entry["library_id"]: entry for entry in data["libraries"]}
        if library_id not in by_id or external_id not in {
            entry["external_id"] for entry in by_id[library_id]["functions"]
        }:
            raise ValueError(f"Missing library {library_id} external function {external_id}")
        needed[(version, library_id)] = by_id[library_id]
    target = _target(cc)
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", target):
        raise ValueError("Unsupported compiler target identifier")
    if linkage == "shared":
        return _resolve_shared(needed, root, cc, target)
    manifests = []
    for (version, library_id), entry in sorted(needed.items()):
        source_name = entry["source"]
        abi = entry.get("abi", ABI)
        destination = (
            Path(root) / "compiled-data" / "stdlib" / target / CACHE_VERSION
            / f"bundle-{version}" / f"library-{library_id}"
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
                expected = sorted(item["external_id"] for item in entry["functions"])
                stage = work / "install"
                stage.mkdir()
                if abi == ABI:
                    database = work / "source.sqlite"
                    import_json(database, (ROOT / source_name).read_text(encoding="utf-8"))
                    source, obj, archive, generated_manifest = build_library(
                        database, f"stdlib-{library_id}", cc=cc, ar=ar, output_root=work / "build",
                        bundle_version=version
                    )
                    document = json.loads(generated_manifest.read_text(encoding="utf-8"))
                    if document["library_id"] != library_id or document["exports"] != expected:
                        raise ValueError(f"Standard-library catalog mismatch for {library_id}")
                    for item in (database, source, obj, archive):
                        shutil.copyfile(item, stage / item.name)
                    document["archive"] = archive.name
                elif (library_id, abi) in (
                    (2, "gubid-text-io-v1"), (3, "gubid-bytes-v1"),
                    (4, "gubid-binary-file-v1"),
                    (5, "gubid-numeric-buffer-v1"),
                    (6, "gubid-positioned-file-v1"),
                    (8, "gubid-storage-path-v1"),
                ):
                    source = ROOT / source_name
                    obj = stage / f"stdlib-{library_id}.o"
                    archive = stage / f"libstdlib-{library_id}.a"
                    for index, command in enumerate((
                        [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                         "-c", str(source), "-o", str(obj)],
                        [ar, "rcs", str(archive), str(obj)],
                    )):
                        result = (compile_cached(command, [source], obj, _tool_environment()) if not index else
                                  subprocess.run(command, capture_output=True, text=True, check=False,
                                                 env=_tool_environment()))
                        if result.returncode:
                            raise ValueError(f"Library tool failed:\n{result.stderr or result.stdout}")
                    shutil.copyfile(source, stage / source.name)
                    document = {
                        "format": "gubid-static-library", "format_version": 1,
                        "abi": abi, "target": target, "library_id": library_id,
                        "exports": expected, "archive": archive.name, "bundle_version": version,
                    }
                else:
                    raise ValueError(f"Unsupported standard-library ABI: {abi}")
                (stage / "manifest.json").write_text(
                    json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                stage.rename(destination)
        document = json.loads(manifest.read_text(encoding="utf-8"))
        expected = sorted(item["external_id"] for item in entry["functions"])
        if document != {
            "format": "gubid-static-library",
            "format_version": 1,
            "abi": abi,
            "target": target,
            "library_id": library_id,
            "bundle_version": version,
            "exports": expected,
            "archive": f"libstdlib-{library_id}.a",
        } or not (destination / f"libstdlib-{library_id}.a").is_file():
            raise ValueError(f"Invalid standard-library cache: {destination}")
        manifests.append(manifest)
    return manifests


def _resolve_shared(needed, root, cc, target):
    from .build import ABI, _platform, _shared_link_flags, _shared_name, _tool_environment
    from .compiler import compile_library
    from .intention import metadata_source

    manifests = []
    for (version, library_id), entry in sorted(needed.items()):
        abi = entry.get("abi", ABI)
        if (library_id, abi) not in (
            (1, ABI), (2, "gubid-text-io-v1"), (3, "gubid-bytes-v1"),
            (4, "gubid-binary-file-v1"),
            (5, "gubid-numeric-buffer-v1"),
            (6, "gubid-positioned-file-v1"),
            (8, "gubid-storage-path-v1"),
        ):
            raise ValueError(f"Unsupported standard-library ABI: {abi}")
        name = _shared_name(f"gubid-stdlib-t9-b{version}-l{library_id}", target)
        destination = (Path(root) / "compiled-data" / "stdlib" / target / CACHE_VERSION /
                       f"bundle-{version}" / f"shared-library-{library_id}")
        manifest = destination / "manifest.json"
        expected = sorted(item["external_id"] for item in entry["functions"])
        document = {
            "format": "gubid-shared-library", "format_version": 1, "abi": abi,
            "target": target, "library_id": library_id, "exports": expected, "archive": name,
            "bundle_version": version,
        }
        if destination.is_symlink():
            raise ValueError("Standard-library cache cannot be a symbolic link")
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".gubid-shared-", dir=destination.parent) as temp:
                work = Path(temp)
                stage = work / "install"
                stage.mkdir()
                if abi == ABI:
                    database = work / "source.sqlite"
                    import_json(database, (ROOT / entry["source"]).read_text(encoding="utf-8"))
                    source_text, compiled_id, exports = compile_library(
                        database, bundle_version=version
                    )
                    if compiled_id != library_id or exports != expected:
                        raise ValueError(f"Standard-library catalog mismatch for {library_id}")
                    source = work / "source.c"
                    source.write_text(source_text, encoding="utf-8")
                else:
                    source = ROOT / entry["source"]
                metadata = []
                if abi != ABI and version >= 4:
                    notes = json.loads((ROOT / "native-intentions.json").read_text(encoding="utf-8"))
                    descriptions = notes[str(library_id)]
                    if not {str(item["external_id"]) for item in entry["functions"]} <= set(descriptions):
                        raise ValueError(f"Missing native intentions for library {library_id}")
                    native_document = {
                        "format": "gubid-library-intentions", "version": 1,
                        "library_id": library_id, "language_version": None,
                        "bundle_version": version, "implementation": "native",
                        "exports": [{**item, "local_node_id": None,
                                     "intention": descriptions[str(item["external_id"])]}
                                    for item in entry["functions"]],
                        "nodes": [], "edges": [], "imports": [],
                    }
                    metadata_file = work / "intentions.c"
                    metadata_file.write_text("#include <stddef.h>\n" + metadata_source(native_document),
                                             encoding="utf-8")
                    metadata.append(str(metadata_file))
                pic = [] if _platform(target) == "windows" else ["-fPIC"]
                result = compile_cached(
                    [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", *pic,
                     *_shared_link_flags(target, name), str(source), *metadata,
                     "-o", str(stage / name)],
                    [source, *metadata], stage / name, _tool_environment())
                if result.returncode:
                    raise ValueError(f"Library tool failed:\n{result.stderr or result.stdout}")
                (stage / "manifest.json").write_text(
                    json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                stage.rename(destination)
        if not manifest.is_file():
            raise ValueError(f"Incomplete standard-library cache: {destination}")
        if json.loads(manifest.read_text(encoding="utf-8")) != document or not (destination / name).is_file():
            raise ValueError(f"Invalid standard-library cache: {destination}")
        manifests.append(manifest)
    return manifests
