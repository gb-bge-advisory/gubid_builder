"""Validate the committed snapshot that introduced a step launcher."""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import uuid
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def prepare_snapshot(root, step_script):
    root = Path(root).resolve()
    step_script = Path(step_script).resolve()
    try:
        relative = step_script.relative_to(root)
    except ValueError as error:
        raise ValueError("Step launcher must be inside the repository") from error
    if len(relative.parts) != 3 or relative.parts[0] != "Windows-Validation" or relative.name != "validate.ps1":
        raise ValueError("Invalid step launcher path")
    path = relative.as_posix()
    git = lambda *args: subprocess.run(
        ["git", "-C", str(root), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    revision = git("log", "-1", "--format=%H", "HEAD", "--", path).stdout.decode("ascii").strip()
    if not revision:
        raise ValueError("Commit the step launcher before running validation")
    committed = git("rev-parse", f"{revision}:{path}").stdout.strip()
    current = git("hash-object", f"--path={path}", str(step_script)).stdout.strip()
    if current != committed:
        raise ValueError("Step launcher differs from its committed version")
    parent = root / "build" / "ws"
    parent.mkdir(parents=True, exist_ok=True)
    run = parent / uuid.uuid4().hex
    run.mkdir()
    archive = run / "snapshot.zip"
    graph = json.loads(git("show", f"{revision}:knowledge/language-graph.json").stdout)
    graph_sources = set()
    for node in graph["nodes"]:
        source = node["source"].split("#", 1)[0]
        parts = source.split("/")
        if (not source or "\\" in source or any(part in ("", ".", "..") for part in parts) or
                PurePosixPath(source).is_absolute() or any(part.casefold() == "agents.md" for part in parts)):
            raise ValueError(f"Invalid knowledge graph source for validation: {source!r}")
        if parts[0] not in ("gubid", "scripts", "tests"):
            graph_sources.add(f":(literal){source}")
    git("archive", "--format=zip", f"--output={archive}", revision, "--",
        "gubid", "scripts", "tests", "knowledge/language-graph.json", "pyproject.toml",
        *sorted(graph_sources), ":(exclude,glob)**/AGENTS.md")
    snapshot = run / "s"
    snapshot.mkdir()
    with zipfile.ZipFile(archive) as source:
        source.extractall(snapshot)
    (run / "step.json").write_text(json.dumps({"revision": revision, "launcher": path}, indent=2) + "\n",
                                   encoding="utf-8")
    return snapshot, revision


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step-script", required=True)
    parser.add_argument("--toolchain-bin", help="Directory containing the C compiler and ar")
    args = parser.parse_args(argv)
    try:
        toolchain_bin = args.toolchain_bin or os.environ.get("GUBID_TOOLCHAIN_BIN")
        if toolchain_bin:
            toolchain_bin = Path(toolchain_bin).resolve()
            if not toolchain_bin.is_dir():
                source = "--toolchain-bin" if args.toolchain_bin else "GUBID_TOOLCHAIN_BIN"
                raise ValueError(f"Toolchain bin directory from {source} does not exist: {toolchain_bin}. "
                                 "Use an existing directory, or remove --toolchain-bin and clear "
                                 "GUBID_TOOLCHAIN_BIN to use PATH.")
        snapshot, revision = prepare_snapshot(ROOT, args.step_script)
        launcher_temp = snapshot / "t"
        launcher_temp.mkdir(parents=True)
        environment = os.environ.copy()
        if toolchain_bin:
            environment["PATH"] = str(toolchain_bin) + os.pathsep + environment.get("PATH", "")
        for name in ("TEMP", "TMP", "TMPDIR"):
            environment[name] = str(launcher_temp)
        print(f"Validating committed snapshot {revision} in {snapshot}", flush=True)
        return subprocess.run([sys.executable, str(snapshot / "scripts" / "windows_validation.py"),
                               "--output", str(snapshot / "w")],
                              cwd=snapshot, env=environment, check=False).returncode
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        print(f"Cannot prepare step validation: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
