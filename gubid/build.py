"""Build a test executable while separating generated data and binaries."""

import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .compiler import compile_executable, compile_library


ABI = "gubid-int64-noargs-v1"


def _target(cc):
    result = subprocess.run([cc, "-dumpmachine"], capture_output=True, text=True, check=False)
    if result.returncode or not result.stdout.strip():
        raise ValueError(f"Cannot determine compiler target: {result.stderr.strip()}")
    return result.stdout.strip()


def _libraries(manifests, required, cc, expected_abis=None):
    if not manifests and not required:
        return []
    target = _target(cc)
    available = {}
    archives = []
    expected_abis = expected_abis or {}
    for path in manifests:
        manifest_path = Path(path)
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            not isinstance(document, dict)
            or set(document) != {"format", "format_version", "abi", "target",
                                 "library_id", "exports", "archive"}
            or document["format"] != "gubid-static-library"
            or type(document["format_version"]) is not int
            or document["format_version"] != 1
            or type(document["library_id"]) is not int
            or not 0 < document["library_id"] < 2**63
            or document["abi"] != expected_abis.get(document["library_id"], ABI)
            or document["target"] != target
            or not isinstance(document["exports"], list)
            or any(type(item) is not int or not 0 < item < 2**63
                   for item in document["exports"])
            or len(document["exports"]) != len(set(document["exports"]))
            or not isinstance(document["archive"], str)
            or Path(document["archive"]).is_absolute()
        ):
            raise ValueError(f"Invalid or incompatible library manifest: {path}")
        library_id = document["library_id"]
        if library_id in available:
            raise ValueError(f"Duplicate library ID: {library_id}")
        archive = manifest_path.parent / document["archive"]
        if not archive.is_file():
            raise ValueError(f"Library archive not found: {archive}")
        available[library_id] = set(document["exports"])
        archives.append(archive)
    for library_id, external_id in required:
        if external_id not in available.get(library_id, set()):
            raise ValueError(f"Missing library {library_id} external function {external_id}")
    return archives


def build(database, name, cc="cc", windows=False, output_root=None, libraries=(), ar="ar"):
    """Generate C and a test executable without replacing previous versions."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    root = Path(output_root) if output_root is not None else Path.cwd() / "build"
    source = root / "compiled-data" / f"{name}.c"
    executable = root / "test-versions" / f"{name}{'.exe' if windows or os.name == 'nt' else ''}"
    if source.exists() or source.is_symlink() or executable.exists() or executable.is_symlink():
        raise FileExistsError(f"Build version {name!r} already exists")
    generated, imports = compile_executable(database)
    identities = {}
    for library_id, _, source_kind, bundle_version in imports:
        identity = (source_kind, bundle_version)
        if library_id in identities and identities[library_id] != identity:
            raise ValueError(f"Conflicting library sources for ID {library_id}")
        identities[library_id] = identity
    from .stdlib import catalog, resolve
    automatic = resolve(imports, root, cc, ar)
    expected_abis = {
        library_id: next(
            item.get("abi", ABI)
            for item in catalog(bundle_version)["libraries"] if item["library_id"] == library_id
        )
        for library_id, _, source_kind, bundle_version in imports
        if source_kind == 1
    }
    archives = _libraries(
        [*libraries, *automatic],
        [(library_id, external_id) for library_id, external_id, _, _ in imports],
        cc, expected_abis,
    )
    source.parent.mkdir(parents=True, exist_ok=True)
    executable.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf-8", newline="\n") as output:
        output.write(generated)
    with tempfile.TemporaryDirectory(prefix=".gubid-", dir=executable.parent) as temp:
        temporary = Path(temp) / executable.name
        result = subprocess.run(
            [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), *map(str, archives), "-o", str(temporary)],
            text=True, capture_output=True, check=False,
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
        with temporary.open("rb") as src, executable.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        shutil.copymode(temporary, executable)
    return source, executable


def build_library(database, name, cc="cc", ar="ar", output_root=None):
    """Build a static library and its ABI manifest without overwriting outputs."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    root = Path(output_root) if output_root is not None else Path.cwd() / "build"
    source = root / "compiled-data" / f"{name}.c"
    object_file = root / "compiled-data" / f"{name}.o"
    manifest = root / "compiled-data" / f"{name}.library.json"
    archive = root / "test-versions" / f"lib{name}.a"
    if any(path.exists() or path.is_symlink() for path in (source, object_file, manifest, archive)):
        raise FileExistsError(f"Build version {name!r} already exists")
    generated, library_id, exports = compile_library(database)
    target = _target(cc)
    source.parent.mkdir(parents=True, exist_ok=True)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf-8", newline="\n") as output:
        output.write(generated)
    with tempfile.TemporaryDirectory(prefix=".gubid-", dir=archive.parent) as temp:
        temporary_object = Path(temp) / "library.o"
        temporary_archive = Path(temp) / "library.a"
        for command in (
            [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-c",
             str(source), "-o", str(temporary_object)],
            [ar, "rcs", str(temporary_archive), str(temporary_object)],
        ):
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode:
                raise ValueError(f"Library tool failed:\n{result.stderr or result.stdout}")
        for temporary, destination in ((temporary_object, object_file), (temporary_archive, archive)):
            with temporary.open("rb") as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    document = {
        "format": "gubid-static-library", "format_version": 1, "abi": ABI,
        "target": target, "library_id": library_id, "exports": exports,
        "archive": f"../test-versions/{archive.name}",
    }
    with manifest.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(document, output, indent=2, sort_keys=True)
        output.write("\n")
    return source, object_file, archive, manifest
