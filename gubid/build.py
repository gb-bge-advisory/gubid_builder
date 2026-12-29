"""Build a test executable while separating generated data and binaries."""

import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .build_cache import compile_cached
from .compiler import compile_executable, compile_library
from .spec import BUILTINS


ABI = "gubid-int64-noargs-v2"
TYPED_ABI = "gubid-values-v2"
AGGREGATE_ABI = "gubid-aggregate-values-v1"
NESTED_AGGREGATE_ABI = "gubid-aggregate-values-v2"
HANDLE_ABI = "gubid-handle-values-v1"
_SCALAR_TYPE_NAMES = {BUILTINS["int64_type"]: "int64", BUILTINS["text_type"]: "text",
                      BUILTINS["bytes_type"]: "bytes", BUILTINS["float64_type"]: "float64"}
_HANDLE_TYPE_NAMES = {
    BUILTINS["numeric_buffer_handle_type"]: "numeric-buffer-handle",
    BUILTINS["byte_buffer_handle_type"]: "byte-buffer-handle",
    BUILTINS["positioned_file_handle_type"]: "positioned-file-handle",
    BUILTINS["optional_positioned_file_handle_type"]: "optional-positioned-file-handle",
}
_TYPE_NAMES = {**_SCALAR_TYPE_NAMES, **_HANDLE_TYPE_NAMES}


def _signature_document(signature):
    parameters, result = signature
    def encode(item):
        if isinstance(item, tuple) and len(item) == 2 and item[0] == "aggregate":
            return {"aggregate": [encode(field) for field in item[1]]}
        return _TYPE_NAMES[item]
    return {"parameters": [encode(item) for item in parameters], "result": encode(result)}


def _signature_valid(value, *, aggregates=False, nested=False, handles=False):
    def valid_type(item, depth=0, budget=None):
        if isinstance(item, str):
            return item in _SCALAR_TYPE_NAMES.values() or (handles and item in _HANDLE_TYPE_NAMES.values())
        if not (depth < (100 if nested else 1) and aggregates
                and isinstance(item, dict) and set(item) == {"aggregate"}
                and isinstance(item["aggregate"], list)):
            return False
        budget = [100_000] if budget is None else budget
        budget[0] -= len(item["aggregate"])
        return budget[0] >= 0 and all(valid_type(field, depth + 1, budget) for field in item["aggregate"])
    return (isinstance(value, dict) and set(value) == {"parameters", "result"}
            and isinstance(value["parameters"], list)
            and all(valid_type(item) for item in value["parameters"]) and valid_type(value["result"]))


def _signature_has_handles(signature):
    parameters, result = signature
    pending = [*parameters, result]
    while pending:
        item = pending.pop()
        if isinstance(item, tuple):
            pending.extend(item[1])
        elif item in _HANDLE_TYPE_NAMES:
            return True
    return False


def _requirements(imports, signatures):
    return [
        {"library_id": library_id, "external_id": external_id, "source": source,
         "bundle_version": bundle_version,
         "signature": (_signature_document(signatures[(library_id, external_id)])
                       if source == 0 else None)}
        for library_id, external_id, source, bundle_version in imports
    ]


def _tool_environment():
    restore = getattr(sys, "frozen", False) and os.name != "nt"
    if not restore and sys.platform != "darwin":
        return None
    environment = os.environ.copy()
    if sys.platform == "darwin":
        # Apple's ar has no D flag; this zeroes member timestamps instead.
        environment["ZERO_AR_DATE"] = "1"
    if restore:
        original = environment.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            environment.pop("LD_LIBRARY_PATH", None)
        else:
            environment["LD_LIBRARY_PATH"] = original
    return environment


def _platform(target):
    if "mingw" in target or "windows" in target:
        return "windows"
    if "darwin" in target:
        return "macos"
    if "linux" in target:
        return "linux"
    raise ValueError(f"Shared libraries are not supported for target: {target}")


def _shared_name(stem, target):
    return stem + {"windows": ".dll", "linux": ".so", "macos": ".dylib"}[_platform(target)]


def _shared_link_flags(target, name):
    platform = _platform(target)
    if platform == "windows":
        return ["-shared", "-Wl,--export-all-symbols"]
    if platform == "macos":
        return ["-dynamiclib", f"-Wl,-install_name,@loader_path/{name}"]
    return ["-shared", f"-Wl,-soname,{name}"]


def _archive_flags(target):
    # D zeroes member timestamps so identical inputs give identical archives; Apple's ar lacks it.
    return "rcs" if _platform(target) == "macos" else "rcsD"


def _runtime_flags(target):
    platform = _platform(target)
    return [] if platform == "windows" else [
        "-Wl,-rpath,@loader_path" if platform == "macos" else "-Wl,-rpath,$ORIGIN"
    ]


def _identical_files(first, second):
    with first.open("rb") as left, second.open("rb") as right:
        while True:
            data = left.read(1024 * 1024)
            if data != right.read(1024 * 1024):
                return False
            if not data:
                return True


def _deploy_shared(source, directory):
    destination = directory / source.name
    if destination.is_symlink():
        raise ValueError(f"Shared library destination is a symbolic link: {destination}")
    if destination.exists():
        if not destination.is_file() or not _identical_files(source, destination):
            raise ValueError(f"Conflicting shared library: {destination}")
        return
    try:
        with source.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        shutil.copymode(source, destination)
    except FileExistsError:
        raise ValueError(f"Shared library destination appeared during build: {destination}")


def _target(cc):
    result = subprocess.run([cc, "-dumpmachine"], capture_output=True, text=True, check=False,
                            env=_tool_environment())
    if result.returncode or not result.stdout.strip():
        raise ValueError(f"Cannot determine compiler target: {result.stderr.strip()}")
    return result.stdout.strip()


def _libraries(manifests, required, cc, expected_abis=None, expected_signatures=None,
               include_requirements=False, root_requirements=(), own=()):
    """Check a library graph and return its artifacts in link order.

    Each standard library in ``own``, built for this program, replaces the copies
    that other libraries bring along.
    """
    if not manifests and not required:
        return ([], []) if include_requirements else []
    target = _target(cc)
    available = {}
    expected_abis = expected_abis or {}
    expected_signatures = expected_signatures or {}
    requirements = list(root_requirements)
    visiting = set()
    visited = set()
    order = []
    replacements = {}
    for path in own:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        replacements[(document["library_id"], document["bundle_version"])] = (Path(path).resolve(), document)
    manifests = sorted(manifests, key=lambda item: item not in own)

    def visit(path):
        manifest_path = Path(path)
        canonical = manifest_path.resolve()
        if canonical in visiting:
            raise ValueError(f"Cyclic library dependencies: {path}")
        if canonical in visited:
            return
        visiting.add(canonical)
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            not isinstance(document, dict)
            or not {"format", "format_version", "abi", "target",
                    "library_id", "exports", "archive"} <= set(document)
            or set(document) - {"format", "format_version", "abi", "target", "library_id",
                                "exports", "archive", "signatures", "dependencies", "requirements",
                                "bundle_version", "errors"}
            or document["format"] not in ("gubid-static-library", "gubid-shared-library")
            or type(document["format_version"]) is not int
            or document["format_version"] != 1
            or type(document["library_id"]) is not int
            or not 0 < document["library_id"] < 2**63
            or document["abi"] not in (ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI,
                                        "gubid-text-io-v1", "gubid-bytes-v1",
                                        "gubid-binary-file-v1", "gubid-numeric-buffer-v1",
                                        "gubid-positioned-file-v1", "gubid-storage-path-v1",
                                        "gubid-process-v1", "gubid-float64-v1")
            or document["target"] != target
            or not isinstance(document["exports"], list)
            or any(type(item) is not int or not 0 < item < 2**63
                   for item in document["exports"])
            or len(document["exports"]) != len(set(document["exports"]))
            or not isinstance(document["archive"], str)
            or Path(document["archive"]).is_absolute()
            or ("bundle_version" in document and
                (type(document["bundle_version"]) is not int or document["bundle_version"] <= 0))
        ):
            raise ValueError(f"Invalid or incompatible library manifest: {path}")
        signatures = document.get("signatures")
        if document["abi"] in (TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI):
            if (not isinstance(signatures, dict)
                    or set(signatures) != {str(item) for item in document["exports"]}
                    or any(not _signature_valid(value, aggregates=document["abi"] != TYPED_ABI,
                                                nested=document["abi"] in (NESTED_AGGREGATE_ABI, HANDLE_ABI),
                                                handles=document["abi"] == HANDLE_ABI)
                           for value in signatures.values())):
                raise ValueError(f"Invalid or incompatible library manifest: {path}")
        elif signatures is not None:
            raise ValueError(f"Invalid or incompatible library manifest: {path}")
        dependencies = document.get("dependencies", [])
        needed = document.get("requirements", [])
        if (not isinstance(dependencies, list)
                or any(not isinstance(item, str) or not item or Path(item).is_absolute()
                       for item in dependencies)
                or not isinstance(needed, list)):
            raise ValueError(f"Invalid or incompatible library manifest: {path}")
        for item in needed:
            if (not isinstance(item, dict)
                    or set(item) != {"library_id", "external_id", "source", "bundle_version", "signature"}
                    or type(item["library_id"]) is not int or not 0 < item["library_id"] < 2**63
                    or type(item["external_id"]) is not int or not 0 < item["external_id"] < 2**63
                    or type(item["source"]) is not int or item["source"] not in (0, 1)
                    or (item["source"] == 0 and item["bundle_version"] is not None)
                    or (item["source"] == 1 and
                        (type(item["bundle_version"]) is not int or item["bundle_version"] <= 0))
                    or (item["source"] == 1 and item["signature"] is not None)
                    or (item["source"] == 0
                        and not _signature_valid(item["signature"], aggregates=True, nested=True, handles=True))):
                raise ValueError(f"Invalid or incompatible library manifest: {path}")
        library_id = document["library_id"]
        replacement = replacements.get((library_id, document.get("bundle_version")))
        if replacement is not None and replacement[0] != canonical:
            if document["format"] == "gubid-shared-library":
                # A shared library loads this one by its file name.
                if replacement[1]["format"] != "gubid-shared-library":
                    raise ValueError("A shared library needs shared standard libraries; use --link shared")
                if Path(document["archive"]).name != Path(replacement[1]["archive"]).name:
                    raise ValueError(f"Library {path} needs a standard library of another GUBID version")
            visiting.remove(canonical)
            visited.add(canonical)
            return
        archive = manifest_path.parent / document["archive"]
        if not archive.is_file():
            raise ValueError(f"Library archive not found: {archive}")
        if library_id in available:
            previous, previous_archive = available[library_id]
            native = {"gubid-text-io-v1", "gubid-bytes-v1", "gubid-binary-file-v1",
                      "gubid-numeric-buffer-v1", "gubid-positioned-file-v1", "gubid-storage-path-v1",
                      "gubid-process-v1", "gubid-float64-v1"}
            current_metadata = {key: value for key, value in document.items() if key != "archive"}
            previous_metadata = {key: value for key, value in previous.items() if key != "archive"}
            if (document["abi"] in native and document.get("bundle_version") is not None
                    and not dependencies and not needed and current_metadata == previous_metadata
                    and _identical_files(archive, previous_archive)):
                visiting.remove(canonical)
                visited.add(canonical)
                return
            raise ValueError(f"Duplicate library ID: {library_id}")
        available[library_id] = (document, archive)
        requirements.extend(needed)
        for dependency in dependencies:
            visit(manifest_path.parent / dependency)
        visiting.remove(canonical)
        visited.add(canonical)
        order.append(library_id)

    roots = set()
    for path in manifests:
        canonical = Path(path).resolve()
        if canonical in roots:
            raise ValueError(f"Duplicate library ID in manifest: {path}")
        roots.add(canonical)
        visit(path)

    for library_id, external_id in required:
        entry = available.get(library_id)
        if entry is None or external_id not in entry[0]["exports"]:
            raise ValueError(f"Missing library {library_id} external function {external_id}")
        document = entry[0]
        if document["abi"] != expected_abis.get(library_id, document["abi"]):
            raise ValueError(f"Invalid or incompatible library manifest for library {library_id}")
        signatures = document.get("signatures")
        if (library_id, external_id) in expected_signatures:
            if document["abi"] not in (ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI):
                raise ValueError(f"Invalid or incompatible library manifest for library {library_id}")
            actual = ({"parameters": [], "result": "int64"} if signatures is None
                      else signatures[str(external_id)])
            if actual != _signature_document(expected_signatures[(library_id, external_id)]):
                raise ValueError(f"Incompatible signature for library {library_id} external function {external_id}")
    identities = {}
    from .stdlib import library_entry
    for item in requirements:
        library_id, external_id = item["library_id"], item["external_id"]
        identity = (item["source"], item["bundle_version"])
        if library_id in identities and identities[library_id] != identity:
            raise ValueError(f"Conflicting library sources for ID {library_id}")
        identities[library_id] = identity
        entry = available.get(library_id)
        if entry is None or external_id not in entry[0]["exports"]:
            raise ValueError(f"Missing library {library_id} external function {external_id}")
        document = entry[0]
        if item["source"] == 1:
            standard = library_entry(library_id, item["bundle_version"])
            if (standard is None or document["abi"] != standard.get("abi", ABI)
                    or document.get("bundle_version") != item["bundle_version"]):
                raise ValueError(f"Invalid or incompatible library manifest for library {library_id}")
        else:
            if document["abi"] not in (ABI, TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI):
                raise ValueError(f"Invalid or incompatible library manifest for library {library_id}")
            signatures = document.get("signatures")
            actual = ({"parameters": [], "result": "int64"} if signatures is None
                      else signatures[str(external_id)])
            if actual != item["signature"]:
                raise ValueError(f"Incompatible signature for library {library_id} external function {external_id}")
    artifacts = [(available[item][1], available[item][0]["format"] == "gubid-shared-library")
                 for item in reversed(order)]
    return (artifacts, requirements) if include_requirements else artifacts


def _unresolved_standard_imports(imports, manifests):
    if not manifests or not any(source == 1 for _, _, source, _ in imports):
        return imports
    available, visited = {}, set()

    def visit(path):
        path = Path(path).resolve()
        if path in visited:
            return
        visited.add(path)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(document, dict):
            return
        version = document.get("bundle_version")
        library_id, exports = document.get("library_id"), document.get("exports")
        if (type(version) is int and type(library_id) is int and isinstance(exports, list)
                and all(type(item) is int for item in exports)):
            available[(library_id, version)] = set(exports)
        dependencies = document.get("dependencies", [])
        if isinstance(dependencies, list):
            for dependency in dependencies:
                if isinstance(dependency, str) and dependency and not Path(dependency).is_absolute():
                    visit(path.parent / dependency)

    for path in manifests:
        visit(path)
    return [item for item in imports
            if item[2] != 1 or item[1] not in available.get((item[0], item[3]), set())]


def _catalog_provides(library_id, external_id, version):
    from .stdlib import library_entry

    try:
        entry = library_entry(library_id, version)
    except ValueError:
        return False
    return entry is not None and any(item["external_id"] == external_id for item in entry["functions"])


def _standard_imports(imports, manifests):
    """Return the standard functions that this build has to provide itself.

    They are those of the program and of every library it links, so that one
    build of each standard library serves the whole program. A standard library
    supplied directly is used as it is. Also tell whether the graph holds shared
    standard libraries, which only shared ones can replace.
    """
    visited, needed, supplied, shared = set(), list(imports), set(), False

    def visit(path, direct):
        nonlocal shared
        path = Path(path).resolve()
        if path in visited:
            return
        visited.add(path)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(document, dict):
            return
        library_id, version = document.get("library_id"), document.get("bundle_version")
        if type(library_id) is int and type(version) is int:
            if direct:
                supplied.add((library_id, version))
            shared = shared or document.get("format") == "gubid-shared-library"
        requirements, dependencies = document.get("requirements", []), document.get("dependencies", [])
        if isinstance(requirements, list):
            needed.extend((item["library_id"], item["external_id"], 1, item["bundle_version"])
                          for item in requirements
                          if isinstance(item, dict) and item.get("source") == 1
                          and all(type(item.get(key)) is int
                                  for key in ("library_id", "external_id", "bundle_version")))
        if isinstance(dependencies, list):
            for dependency in dependencies:
                if isinstance(dependency, str) and dependency and not Path(dependency).is_absolute():
                    visit(path.parent / dependency, False)

    for path in manifests:
        visit(path, True)
    standard = [item for item in needed if item[2] == 1]
    provided = [item for item in standard
                if (item[0], item[3]) not in supplied and _catalog_provides(item[0], item[1], item[3])]
    # What this toolkit does not build must come with the supplied manifests.
    remaining = [item for item in imports if item[2] == 1 and item not in provided]
    return provided + _unresolved_standard_imports(remaining, manifests), shared


def build(database, name, cc="cc", windows=False, output_root=None, libraries=(), ar="ar",
          linkage="static", unimplemented=None):
    """Generate C and a test executable without replacing previous versions."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    if linkage not in ("static", "shared"):
        raise ValueError("Linkage must be static or shared")
    root = Path(output_root) if output_root is not None else Path.cwd() / "build"
    source = root / "compiled-data" / f"{name}.c"
    executable = root / "test-versions" / f"{name}{'.exe' if windows or os.name == 'nt' else ''}"
    if source.exists() or source.is_symlink() or executable.exists() or executable.is_symlink():
        raise FileExistsError(f"Build version {name!r} already exists")
    generated, imports, signatures = compile_executable(database, include_signatures=True,
                                                        unimplemented=unimplemented)
    identities = {}
    for library_id, _, source_kind, bundle_version in imports:
        identity = (source_kind, bundle_version)
        if library_id in identities and identities[library_id] != identity:
            raise ValueError(f"Conflicting library sources for ID {library_id}")
        identities[library_id] = identity
    from .stdlib import library_entry, resolve
    standard, shared_standard = _standard_imports(imports, libraries)
    automatic = resolve(standard, root, cc, ar, linkage="shared" if shared_standard else linkage)
    expected_abis = {
        library_id: library_entry(library_id, bundle_version).get("abi", ABI)
        for library_id, _, source_kind, bundle_version in imports
        if source_kind == 1
    }
    artifacts, requirements = _libraries(
        [*libraries, *automatic],
        [(library_id, external_id) for library_id, external_id, _, _ in imports],
        cc, expected_abis, signatures, include_requirements=True,
        root_requirements=_requirements(imports, signatures),
        own=automatic,
    )
    cleanup_names = {2: "gubid_io_cleanup", 3: "gubid_bytes_cleanup",
                     4: "gubid_binary_file_cleanup", 5: "gubid_numeric_buffer_cleanup",
                     6: "gubid_positioned_file_cleanup", 84: "gubid_process_cleanup"}
    direct = {library_id for library_id, _, source_kind, _ in imports if source_kind == 1}
    transitive = {item["library_id"] for item in requirements if item["source"] == 1}
    extra_cleanup = [cleanup_names[item] for item in sorted(transitive - direct)
                     if item in cleanup_names]
    if extra_cleanup:
        generated = "".join(f"extern void {name}(void);\n" for name in extra_cleanup) + generated
        generated = generated.replace("/* gubid dependency cleanup */",
                                      " ".join(f"{name}();" for name in extra_cleanup))
    source.parent.mkdir(parents=True, exist_ok=True)
    executable.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf-8", newline="\n") as output:
        output.write(generated)
    with tempfile.TemporaryDirectory(prefix=".gubid-", dir=executable.parent) as temp:
        temporary = Path(temp) / executable.name
        shared = [path for path, is_shared in artifacts if is_shared]
        runtime_flags = _runtime_flags(_target(cc)) if shared else []
        math_flags = ["-lm"] if artifacts and _platform(_target(cc)) != "windows" else []
        result = subprocess.run(
            [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), *map(str, (path for path, _ in artifacts)), *runtime_flags, *math_flags,
             "-o", str(temporary)],
            text=True, capture_output=True, check=False, env=_tool_environment(),
        )
        if result.returncode:
            raise ValueError(f"C compiler failed:\n{result.stderr or result.stdout}")
        if windows or os.name == "nt":
            with temporary.open("rb") as candidate:
                header = candidate.read(64)
                if len(header) != 64 or header[:2] != b"MZ":
                    raise ValueError("C compiler did not produce a Windows PE executable")
                candidate.seek(int.from_bytes(header[60:64], "little"))
                if candidate.read(4) != b"PE\0\0":
                    raise ValueError("C compiler did not produce a Windows PE executable")
        for path in shared:
            _deploy_shared(path, executable.parent)
        with temporary.open("rb") as src, executable.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        shutil.copymode(temporary, executable)
    return source, executable


def package_library(manifest, output):
    """Copy a built library and its dependencies into a new folder, without their sources.

    Takes the manifests, the binaries they name and the C headers, keeping their
    relative places so that the manifests stay valid. Returns the copied manifest.
    """
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError(f"Package folder already exists: {output}")
    root_manifest = Path(manifest).resolve()
    pending, files = [root_manifest], set()
    while pending:
        path = pending.pop()
        if path in files:
            continue
        document = json.loads(path.read_text(encoding="utf-8"))
        names = ([document.get("archive"), *document.get("dependencies", [])]
                 if isinstance(document, dict)
                 and str(document.get("format", "")).endswith("-library")
                 and isinstance(document.get("dependencies", []), list) else [None])
        if any(not isinstance(item, str) or not item or Path(item).is_absolute() for item in names):
            raise ValueError(f"Invalid library manifest: {path}")
        archive = (path.parent / names[0]).resolve()
        if not archive.is_file():
            raise ValueError(f"Library archive not found: {archive}")
        header = archive.parent / f"{path.name[:-len('.library.json')]}.h"
        files.update((path, archive, *([header] if header.is_file() else [])))
        pending.extend((path.parent / item).resolve() for item in names[1:])
    base = Path(os.path.commonpath([item.parent for item in files]))
    for item in sorted(files):
        destination = output / item.relative_to(base)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination)
    return output / root_manifest.relative_to(base)


def build_library(database, name, cc="cc", ar="ar", output_root=None, linkage="static",
                  bundle_version=None, libraries=()):
    """Build a static or shared library and its ABI manifest without overwriting outputs."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    root = Path(output_root) if output_root is not None else Path.cwd() / "build"
    source = root / "compiled-data" / f"{name}.c"
    object_file = root / "compiled-data" / f"{name}.o"
    manifest = root / "compiled-data" / f"{name}.library.json"
    header_file = root / "test-versions" / f"{name}.h"
    if linkage not in ("static", "shared"):
        raise ValueError("Linkage must be static or shared")
    header = []
    generated, library_id, exports, signatures, imports, import_signatures = compile_library(
        database, bundle_version=bundle_version, include_signatures=True, include_dependencies=True,
        header=header)
    if any(item[0] == library_id for item in imports):
        raise ValueError(f"Library {library_id} cannot depend on itself")
    target = _target(cc)
    artifact_name = (f"lib{name}.a" if linkage == "static" else
                     _shared_name(f"gubid-lib-{library_id}-{name}", target))
    archive = root / "test-versions" / artifact_name
    if any(path.exists() or path.is_symlink()
           for path in (source, object_file, manifest, archive, header_file)):
        raise FileExistsError(f"Build version {name!r} already exists")
    from .show import export_errors
    from .stdlib import library_entry, resolve
    standard, shared_standard = _standard_imports(imports, libraries)
    automatic = resolve(standard, root, cc, ar, linkage="shared" if shared_standard else linkage)
    expected_abis = {
        dependency_id: library_entry(dependency_id, version).get("abi", ABI)
        for dependency_id, _, source_kind, version in imports if source_kind == 1
    }
    dependency_manifests = [*libraries, *automatic]
    artifacts = _libraries(
        dependency_manifests,
        [(dependency_id, external_id) for dependency_id, external_id, _, _ in imports],
        cc, expected_abis, import_signatures,
        root_requirements=_requirements(imports, import_signatures),
        own=automatic,
    )
    if linkage == "shared" and any(not shared for _, shared in artifacts):
        raise ValueError("Shared libraries require shared dependencies")
    source.parent.mkdir(parents=True, exist_ok=True)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf-8", newline="\n") as output:
        output.write(generated)
    with tempfile.TemporaryDirectory(prefix=".gubid-", dir=archive.parent) as temp:
        temporary_object = Path(temp) / "library.o"
        temporary_archive = Path(temp) / artifact_name
        pic = ["-fPIC"] if linkage == "shared" and _platform(target) != "windows" else []
        link = ([ar, _archive_flags(target), str(temporary_archive), str(temporary_object)]
                if linkage == "static" else
                [cc, *_shared_link_flags(target, artifact_name), str(temporary_object),
                 *map(str, (path for path, _ in artifacts)),
                 *(_runtime_flags(target) if artifacts else []), "-o", str(temporary_archive)])
        for step in (
            lambda: compile_cached(
                [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", *pic, "-c",
                 str(source), "-o", str(temporary_object)],
                [source], temporary_object, _tool_environment()),
            lambda: subprocess.run(link, capture_output=True, text=True, check=False,
                                   env=_tool_environment()),
        ):
            result = step()
            if result.returncode:
                raise ValueError(f"Library tool failed:\n{result.stderr or result.stdout}")
        for temporary, destination in ((temporary_object, object_file), (temporary_archive, archive)):
            with temporary.open("rb") as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    if linkage == "shared":
        # Dependencies must sit beside the library for the loader to find them.
        for path, _ in artifacts:
            _deploy_shared(path, archive.parent)
    errors = export_errors(database)
    declarations = header[0]
    for external_id, names in errors.items():
        if names:
            declarations = declarations.replace(
                f"/* Export {external_id}. */",
                f"/* Export {external_id}. May raise: {', '.join(names)}. */")
    with header_file.open("x", encoding="utf-8", newline="\n") as output:
        output.write(declarations)
    document = {
        "format": f"gubid-{linkage}-library", "format_version": 1,
        "abi": (HANDLE_ABI if any(_signature_has_handles(signature) for signature in signatures.values()) else
                ABI if all(signature == ((), BUILTINS["int64_type"])
                           for signature in signatures.values()) else
                NESTED_AGGREGATE_ABI if any(isinstance(item, tuple)
                                            and any(isinstance(field, tuple) for field in item[1])
                                            for parameters, result in signatures.values()
                                            for item in (*parameters, result)) else
                AGGREGATE_ABI if any(isinstance(item, tuple) for parameters, result in signatures.values()
                                     for item in (*parameters, result)) else TYPED_ABI),
        "target": target, "library_id": library_id, "exports": exports,
        "archive": f"../test-versions/{archive.name}",
    }
    if document["abi"] in (TYPED_ABI, AGGREGATE_ABI, NESTED_AGGREGATE_ABI, HANDLE_ABI):
        document["signatures"] = {str(key): _signature_document(value)
                                  for key, value in signatures.items()}
    document["errors"] = errors
    if bundle_version is not None:
        document["bundle_version"] = bundle_version
    if dependency_manifests or imports:
        document["dependencies"] = [os.path.relpath(Path(path).resolve(), manifest.parent.resolve())
                                    for path in dependency_manifests]
        document["requirements"] = _requirements(imports, import_signatures)
    with manifest.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(document, output, indent=2, sort_keys=True)
        output.write("\n")
    return source, object_file, archive, manifest
