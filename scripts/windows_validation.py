"""Run native validation and save an offline, user-reviewable report."""

import argparse
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[1]

if __package__:
    from . import run_tests
else:
    import run_tests


def run(output, pattern="test*.py", allow_non_windows=False, jobs=1):
    output = Path(output).resolve()
    if output == ROOT or not output.is_relative_to(ROOT):
        raise ValueError("The report directory must be inside the repository")
    output.mkdir(parents=True, exist_ok=False)
    work = output / "work"
    work.mkdir()
    tools = {"compiler": bool(shutil.which("cc") or shutil.which("gcc")),
             "archiver": bool(shutil.which("ar"))}
    report = {
        "format": "gubid-native-validation", "version": 1,
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "python": platform.python_version()},
        "native_windows": os.name == "nt",
        "tools_available": tools, "pattern": pattern, "jobs": jobs, "tests": None,
        "status": "failed",
    }
    log = io.StringIO()
    previous_tempdir = tempfile.tempdir
    previous_environment = {name: os.environ.get(name)
                            for name in ("TMPDIR", "TEMP", "TMP", "GUBID_BUILD_CACHE")}
    for name in previous_environment:
        os.environ[name] = str(work)
    # A new cache for each run: validation never relies on an earlier compilation.
    os.environ["GUBID_BUILD_CACHE"] = str(work / "cc")
    tempfile.tempdir = str(work)
    added_path = str(ROOT) not in sys.path
    try:
        if os.name != "nt" and not allow_non_windows:
            log.write("Native Windows is required; cross-compilation is not runtime validation.\n")
        elif not all(tools.values()):
            log.write("A C compiler and ar are required on PATH. For a step launcher, use "
                      "-ToolchainBin with the directory containing them, or set GUBID_TOOLCHAIN_BIN.\n")
        else:
            if added_path:
                sys.path.insert(0, str(ROOT))
            suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern=pattern,
                                                        top_level_dir=str(ROOT / "tests"))
            result = run_tests.run_suite(suite, jobs, log, work,
                                         [str(ROOT), str(ROOT / "tests")])
            successful = result.pop("successful")
            report["tests"] = result
            if result["run"] and successful:
                report["status"] = "passed"
    except Exception as error:
        log.write(f"Harness error: {type(error).__name__}: {error}\n")
    finally:
        if added_path and str(ROOT) in sys.path:
            sys.path.remove(str(ROOT))
        tempfile.tempdir = previous_tempdir
        for name, value in previous_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    (output / "test-output.txt").write_text(log.getvalue(), encoding="utf-8")
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                        encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="New report directory inside the repository")
    parser.add_argument("--pattern", default="test*.py", help="Unittest discovery pattern")
    parser.add_argument("--allow-non-windows", action="store_true",
                        help="Exercise the harness on another OS; does not validate Windows")
    parser.add_argument("--jobs", type=int, default=run_tests.default_jobs(),
                        help="Parallel test processes; 1 runs serially")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    output = (Path(args.output).resolve() if args.output else
              ROOT / "build" / "windows-validation" / f"{stamp}-{uuid.uuid4().hex[:8]}")
    try:
        os.chdir(ROOT)
        report = run(output, args.pattern, args.allow_non_windows, args.jobs)
    except (OSError, ValueError) as error:
        print(f"Cannot create report: {error}", file=sys.stderr)
        return 2
    print(f"Validation {report['status']}: {output}")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
