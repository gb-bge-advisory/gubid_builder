"""Write the C seed that builds the compiler written in GUBID without Python.

The seed is the C generated for the compiler and the libraries it uses. It is
committed in bootstrap/ and built with one command from the repository root:

    cc -std=c99 -O2 -o gubid-compile @bootstrap/sources.txt -lm
"""

from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gubid.native_build import build_compiler  # noqa: E402

SEED = ROOT / "bootstrap"
STDLIB = ("binary-file", "bytes", "numeric-buffer", "positioned-file", "process",
          "storage-path", "text-file")


def seed_files(output_root, *, cc="cc", ar="ar"):
    """Build the compiler and return the seed as a name-to-text mapping."""
    build_compiler(output_root, cc=cc, ar=ar)
    generated = sorted(Path(output_root, "compiled-data").glob("gubid-compile*.c"))
    files = {path.name: path.read_text(encoding="utf-8") for path in generated}
    sources = [f"bootstrap/{name}" for name in files]
    sources += [f"gubid/data/stdlib/{name}.c" for name in STDLIB]
    files["sources.txt"] = "".join(f"{source}\n" for source in sources)
    return files


def main():
    with tempfile.TemporaryDirectory() as temp:
        files = seed_files(temp)
    shutil.rmtree(SEED, ignore_errors=True)
    SEED.mkdir()
    for name, text in files.items():
        (SEED / name).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
