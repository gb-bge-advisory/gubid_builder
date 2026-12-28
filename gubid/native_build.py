"""Build the experimental native catalog's bundled GUBID libraries."""

import json
from pathlib import Path
import re

from .build import _deploy_shared, _shared_name, _target, build_library
from .stdlib import ROOT, SOURCE_LIBRARIES, import_source


NATIVE_CATALOG_LIBRARIES = (9, 10, 11, 18, 25, 44, 45, 48, 49, 51, 52, 53, 57, 58)
STORE_LIBRARIES = (9, 10, 11, 18, 25, 81)
ROOTED_CATALOG_LIBRARIES = (7, 9, 10, 11, 13, 14, 18, 20, 21, 23, 25, 60, 61, 62, 64, 66, 67, 68,
                            69, 70, 75, 76, 77, 78, 79, 80)


def _source_order(libraries=NATIVE_CATALOG_LIBRARIES):
    order, visited, visiting = [], set(), set()

    def visit(library):
        if library in visiting:
            raise ValueError(f"Cyclic native source dependency: {library}")
        if library in visited:
            return
        filename = SOURCE_LIBRARIES.get(library)
        if filename is None:
            raise ValueError(f"Unknown native source dependency: {library}")
        visiting.add(library)
        document = json.loads((ROOT / filename).read_text(encoding="utf-8"))
        for item in document["library_imports"]:
            if item["source"] == 0:
                visit(item["library_id"])
        visiting.remove(library)
        visited.add(library)
        order.append(library)

    for library in libraries:
        visit(library)
    return order


def build_native_catalog_libraries(output_root, name, *, cc="cc", ar="ar"):
    """Build matching shared libraries under a fresh caller-chosen build name.

    Return library IDs mapped to deployed shared-library paths, including the
    bundled runtimes. Inputs and output directories must be trusted. Failed
    builds can leave partial files; no existing build is overwritten.
    """
    return _build_catalog_libraries(output_root, name, NATIVE_CATALOG_LIBRARIES, cc=cc, ar=ar)


def build_store_libraries(output_root, name, *, cc="cc", ar="ar"):
    """Build the libraries a GUBID database directory uses."""
    return _build_catalog_libraries(output_root, name, STORE_LIBRARIES, cc=cc, ar=ar)


def build_rooted_catalog_libraries(output_root, name, *, cc="cc", ar="ar"):
    """Build matching shared libraries for the experimental multi-bitmap catalog."""
    return _build_catalog_libraries(output_root, name, ROOTED_CATALOG_LIBRARIES, cc=cc, ar=ar)


def _build_catalog_libraries(output_root, name, libraries, *, cc, ar):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    root = Path(output_root)
    compiled = root / "compiled-data"
    deployed = root / "test-versions"
    target = _target(cc)
    order = _source_order(libraries)
    for library in order:
        prefix = f"{name}-{library}"
        candidates = [compiled / f"{prefix}{suffix}" for suffix in
                      (".sqlite", ".c", ".o", ".library.json")]
        candidates.append(deployed / _shared_name(f"gubid-lib-{library}-{prefix}", target))
        if any(path.exists() or path.is_symlink() for path in candidates):
            raise FileExistsError(f"Build version {prefix!r} already exists")

    compiled.mkdir(parents=True, exist_ok=True)
    manifests = {}
    for library in order:
        prefix = f"{name}-{library}"
        database = compiled / f"{prefix}.sqlite"
        import_source(library, database)
        document = json.loads((ROOT / SOURCE_LIBRARIES[library]).read_text(encoding="utf-8"))
        dependencies = sorted({item["library_id"] for item in document["library_imports"]
                               if item["source"] == 0})
        _, _, _, manifests[library] = build_library(
            database, prefix, cc=cc, ar=ar, output_root=root, linkage="shared",
            libraries=[manifests[item] for item in dependencies])

    artifacts, visited = {}, set()

    def deploy(manifest):
        manifest = Path(manifest).resolve()
        if manifest in visited:
            return
        visited.add(manifest)
        document = json.loads(manifest.read_text(encoding="utf-8"))
        for dependency in document.get("dependencies", []):
            deploy(manifest.parent / dependency)
        library = document["library_id"]
        artifact = (manifest.parent / document["archive"]).resolve()
        if library in artifacts and artifacts[library] != deployed / artifact.name:
            raise ValueError(f"Multiple shared artifacts for library {library}")
        _deploy_shared(artifact, deployed)
        artifacts[library] = deployed / artifact.name

    for library in order:
        deploy(manifests[library])
    return artifacts
