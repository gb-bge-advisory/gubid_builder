"""Package the current platform's compiler CLI as a standalone application."""

from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    distribution = root / "build" / "distribution"
    work = root / "build" / "compiled-data" / "pyinstaller"
    if (distribution / "gubid").exists() or (distribution / "gubid").is_symlink():
        raise SystemExit("build/distribution/gubid already exists; preserve or move it first")
    distribution.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir",
        "--name", "gubid", "--distpath", str(distribution),
        "--workpath", str(work / "work"), "--specpath", str(work),
        "--paths", str(root), "--add-data", f"{root / 'gubid' / 'data'}:gubid/data",
        str(root / "scripts" / "gubid_entry.py"),
    ]
    subprocess.run(command, cwd=root, check=True)
    executable = distribution / "gubid" / ("gubid.exe" if sys.platform == "win32" else "gubid")
    print(f"Packaged compiler: {executable}")
    print("Keep the entire gubid directory together; a C compiler is still required.")


if __name__ == "__main__":
    main()
