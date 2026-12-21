"""Build a test executable while separating generated data and binaries."""

import os
import json
import filecmp
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from .compiler import compile_executable, compile_library


ABI = "gubid-int64-noargs-v1"


def _tool_environment():
    if not getattr(sys, "frozen", False) or os.name == "nt":
        return None
    environment = os.environ.copy()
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


def _runtime_flags(target):
    platform = _platform(target)
    return [] if platform == "windows" else [
        "-Wl,-rpath,@loader_path" if platform == "macos" else "-Wl,-rpath,$ORIGIN"
    ]


def _deploy_shared(source, directory):
    destination = directory / source.name
    if destination.is_symlink():
        raise ValueError(f"Shared library destination is a symbolic link: {destination}")
    if destination.exists():
        if not destination.is_file() or not filecmp.cmp(source, destination, shallow=False):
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


def _libraries(manifests, required, cc, expected_abis=None):
    if not manifests and not required:
        return []
    target = _target(cc)
    available = {}
    artifacts = []
    expected_abis = expected_abis or {}
    for path in manifests:
        manifest_path = Path(path)
        document = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            not isinstance(document, dict)
            or set(document) != {"format", "format_version", "abi", "target",
                                 "library_id", "exports", "archive"}
            or document["format"] not in ("gubid-static-library", "gubid-shared-library")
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
        artifacts.append((archive, document["format"] == "gubid-shared-library"))
    for library_id, external_id in required:
        if external_id not in available.get(library_id, set()):
            raise ValueError(f"Missing library {library_id} external function {external_id}")
    return artifacts


def build(database, name, cc="cc", windows=False, output_root=None, libraries=(), ar="ar",
          linkage="static"):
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
    generated, imports = compile_executable(database)
    identities = {}
    for library_id, _, source_kind, bundle_version in imports:
        identity = (source_kind, bundle_version)
        if library_id in identities and identities[library_id] != identity:
            raise ValueError(f"Conflicting library sources for ID {library_id}")
        identities[library_id] = identity
    from .stdlib import catalog, resolve
    automatic = resolve(imports, root, cc, ar, linkage=linkage)
    expected_abis = {
        library_id: next(
            item.get("abi", ABI)
            for item in catalog(bundle_version)["libraries"] if item["library_id"] == library_id
        )
        for library_id, _, source_kind, bundle_version in imports
        if source_kind == 1
    }
    artifacts = _libraries(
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
        shared = [path for path, is_shared in artifacts if is_shared]
        runtime_flags = _runtime_flags(_target(cc)) if shared else []
        result = subprocess.run(
            [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
             str(source), *map(str, (path for path, _ in artifacts)), *runtime_flags,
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


def build_library(database, name, cc="cc", ar="ar", output_root=None, linkage="static",
                  bundle_version=None):
    """Build a static or shared library and its ABI manifest without overwriting outputs."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Build name must use only letters, digits, underscores or hyphens")
    root = Path(output_root) if output_root is not None else Path.cwd() / "build"
    source = root / "compiled-data" / f"{name}.c"
    object_file = root / "compiled-data" / f"{name}.o"
    manifest = root / "compiled-data" / f"{name}.library.json"
    if linkage not in ("static", "shared"):
        raise ValueError("Linkage must be static or shared")
    generated, library_id, exports = compile_library(database, bundle_version=bundle_version)
    target = _target(cc)
    artifact_name = (f"lib{name}.a" if linkage == "static" else
                     _shared_name(f"gubid-lib-{library_id}-{name}", target))
    archive = root / "test-versions" / artifact_name
    if any(path.exists() or path.is_symlink() for path in (source, object_file, manifest, archive)):
        raise FileExistsError(f"Build version {name!r} already exists")
    source.parent.mkdir(parents=True, exist_ok=True)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf-8", newline="\n") as output:
        output.write(generated)
    with tempfile.TemporaryDirectory(prefix=".gubid-", dir=archive.parent) as temp:
        temporary_object = Path(temp) / "library.o"
        temporary_archive = Path(temp) / artifact_name
        pic = ["-fPIC"] if linkage == "shared" and _platform(target) != "windows" else []
        link = ([ar, "rcs", str(temporary_archive), str(temporary_object)]
                if linkage == "static" else
                [cc, *_shared_link_flags(target, artifact_name), str(temporary_object),
                 "-o", str(temporary_archive)])
        for command in (
            [cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", *pic, "-c",
             str(source), "-o", str(temporary_object)],
            link,
        ):
            result = subprocess.run(command, capture_output=True, text=True, check=False,
                                    env=_tool_environment())
            if result.returncode:
                raise ValueError(f"Library tool failed:\n{result.stderr or result.stdout}")
        for temporary, destination in ((temporary_object, object_file), (temporary_archive, archive)):
            with temporary.open("rb") as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    document = {
        "format": f"gubid-{linkage}-library", "format_version": 1, "abi": ABI,
        "target": target, "library_id": library_id, "exports": exports,
        "archive": f"../test-versions/{archive.name}",
    }
    with manifest.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(document, output, indent=2, sort_keys=True)
        output.write("\n")
    return source, object_file, archive, manifest
