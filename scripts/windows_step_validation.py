"""Validate the committed snapshot that introduced a step launcher."""

import argparse
import json
import os
from pathlib import Path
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
    parent = root / "build" / "windows-step-validation"
    parent.mkdir(parents=True, exist_ok=True)
    run = parent / f"{relative.parts[1]}-{uuid.uuid4().hex}"
    run.mkdir()
    archive = run / "snapshot.zip"
    git("archive", "--format=zip", f"--output={archive}", revision)
    snapshot = run / "snapshot"
    snapshot.mkdir()
    with zipfile.ZipFile(archive) as source:
        source.extractall(snapshot)
    (run / "step.json").write_text(json.dumps({"revision": revision, "launcher": path}, indent=2) + "\n",
                                   encoding="utf-8")
    return snapshot, revision


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step-script", required=True)
    args = parser.parse_args(argv)
    try:
        snapshot, revision = prepare_snapshot(ROOT, args.step_script)
        launcher_temp = snapshot / "build" / "windows-validation" / "launcher-temp"
        launcher_temp.mkdir(parents=True)
        environment = os.environ.copy()
        for name in ("TEMP", "TMP", "TMPDIR"):
            environment[name] = str(launcher_temp)
        print(f"Validating committed snapshot {revision} in {snapshot}", flush=True)
        return subprocess.run([sys.executable, str(snapshot / "scripts" / "windows_validation.py")],
                              cwd=snapshot, env=environment, check=False).returncode
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        print(f"Cannot prepare step validation: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
