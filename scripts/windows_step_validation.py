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
        if parts[0] not in ("bootstrap", "gubid", "scripts", "tests"):
            graph_sources.add(f":(literal){source}")
    git("archive", "--format=zip", f"--output={archive}", revision, "--",
        "bootstrap", "gubid", "scripts", "tests", "knowledge/language-graph.json", "pyproject.toml",
        "Human-AI/AuthoringGuide.md",  # read by the tests
        *sorted(graph_sources), ":(exclude,glob)**/AGENTS.md")
    snapshot = run / "s"
    snapshot.mkdir()
    with zipfile.ZipFile(archive) as source:
        source.extractall(snapshot)
    (run / "step.json").write_text(json.dumps({"revision": revision, "launcher": path}, indent=2) + "\n",
                                   encoding="utf-8")
    return snapshot, revision


def write_autopilot_message(root, step_script, revision, output, exit_code, error=None, launcher_output=None):
    inbox = Path(root) / "autopilot_piloting"
    staging = inbox / ".pending-validation"
    staging.mkdir(parents=True, exist_ok=True)
    name = f"windows-validation-{uuid.uuid4().hex}.txt"
    temporary, destination = staging / name, inbox / name
    lines = ["Windows validation result", f"Launcher: {step_script}",
             f"Snapshot: {revision or 'not prepared'}", f"Exit code: {exit_code}"]
    if error is not None:
        lines.append(f"Launcher error: {error}")
    if launcher_output is not None:
        lines.extend(("\n--- launcher output ---", launcher_output))
    if output is not None:
        lines.append(f"Report directory: {output}")
        for filename in ("report.json", "test-output.txt"):
            path = output / filename
            lines.append(f"\n--- {filename} ---")
            try:
                lines.append(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError) as read_error:
                lines.append(f"Unavailable: {read_error}")
    with temporary.open("x", encoding="utf-8", newline="\n") as message:
        message.write("\n".join(lines) + "\n")
    try:
        if os.name == "nt":
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
            temporary.unlink()
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step-script", required=True)
    parser.add_argument("--toolchain-bin", help="Directory containing the C compiler and ar")
    parser.add_argument("--autopilot-message", action="store_true",
                        help="Write the result and test output to the autopilot inbox")
    args = parser.parse_args(argv)
    snapshot = revision = error_message = launcher_output = console = None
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
        console = snapshot.parent / "launcher-output.txt"
        with console.open("x", encoding="utf-8") as stream:
            exit_code = subprocess.run([sys.executable, str(snapshot / "scripts" / "windows_validation.py"),
                                        "--output", str(snapshot / "w")],
                                       cwd=snapshot, env=environment, check=False,
                                       stdout=stream, stderr=subprocess.STDOUT).returncode
        launcher_output = console.read_text(encoding="utf-8", errors="replace")
        if launcher_output:
            print(launcher_output, end="" if launcher_output.endswith("\n") else "\n")
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        error_message = f"Cannot prepare step validation: {error}"
        print(error_message, file=sys.stderr)
        exit_code = 2
        if console is not None and console.exists():
            try:
                launcher_output = console.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
    if args.autopilot_message:
        try:
            message = write_autopilot_message(ROOT, args.step_script, revision,
                                              snapshot / "w" if snapshot is not None else None,
                                              exit_code, error_message, launcher_output)
            print(f"Autopilot message: {message}")
        except OSError as error:
            print(f"Cannot write autopilot message: {error}", file=sys.stderr)
            return 2
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
