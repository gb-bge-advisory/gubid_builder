"""Write the C seed that builds the `gubid` program without Python.

The seed is the C that `gubid` writes for its own program,
gubid/data/tools/gubid.json, and the libraries it uses. It is committed in
bootstrap/ and built with one command from the repository root:

    cc -std=c99 -O2 -o gubid @bootstrap/sources.txt -lm

This script compiles the committed seed and lets that `gubid` compile the
program databases. When the C changes, the new program compiles them again,
until it reproduces its own C. No Python compiler is involved.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gubid.stdlib import SOURCE_LIBRARIES  # noqa: E402

SEED = ROOT / "bootstrap"
STDLIB = ROOT / "gubid/data/stdlib"
PROGRAM = ROOT / "gubid/data/tools/gubid.json"
NATIVE = sorted(path.name for path in STDLIB.glob("*.c"))
SUFFIX = ".exe" if os.name == "nt" else ""


def _dependencies(document):
    return sorted({item["library_id"] for item in document["library_imports"] if item["source"] == 0})


def tool_libraries():
    """Return (library ID, JSON source, dependencies) of each library of the program, dependencies first."""
    sources = {library: STDLIB / name for library, name in SOURCE_LIBRARIES.items()}
    sources |= {1000: PROGRAM.parent / "json.json", 7230: PROGRAM.parent / "textform.json"}
    order = []

    def visit(library):
        if any(item[0] == library for item in order):
            return
        dependencies = _dependencies(json.loads(sources[library].read_text(encoding="utf-8")))
        for dependency in dependencies:
            visit(dependency)
        order.append((library, sources[library], dependencies))

    for library in _dependencies(json.loads(PROGRAM.read_text(encoding="utf-8"))):
        visit(library)
    return order


def compile_seed(directory, *, cc="cc"):
    """Build `gubid` from the committed seed and return the executable."""
    program = Path(directory) / f"seed{SUFFIX}"
    program.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([cc, "-std=c99", "-O1", "-o", str(program), "@bootstrap/sources.txt", "-lm"],
                   cwd=ROOT, check=True)
    return program


def self_build(program, work, *, cc="cc", ar="ar"):
    """Let `program` compile the program databases; return the new executable and seed files."""
    work = Path(work)
    work.mkdir(parents=True)

    def gubid(*arguments):
        subprocess.run([str(program), *map(str, arguments)], cwd=work, check=True, stdout=subprocess.DEVNULL)

    manifests = {}
    for library, source, dependencies in tool_libraries():
        gubid("import", f"library-{library}", source)
        gubid("library-build", f"library-{library}", "--name", f"gubid-{library}", "--link", "shared",
              "--output", "build", "--cc", cc, "--ar", ar,
              *(option for item in dependencies for option in ("--library", manifests[item])))
        manifests[library] = f"build/compiled-data/gubid-{library}.library.json"
    gubid("import", "program", PROGRAM)
    gubid("build", "program", "--name", "gubid", "--output", "build", "--cc", cc,
          *(option for library in manifests for option in ("--library", manifests[library])))
    # gubid.lib-N.c are copies of native sources, which the seed takes from their own files.
    generated = sorted(path for path in (work / "build/compiled-data").glob("gubid*.c")
                       if not path.name.startswith("gubid.lib-"))
    files = {path.name: path.read_text(encoding="utf-8") for path in generated}
    sources = [f"bootstrap/{name}" for name in files]
    sources += [f"gubid/data/stdlib/{name}" for name in NATIVE]
    files["sources.txt"] = "".join(f"{source}\n" for source in sources)
    return work / "build/test-versions" / f"gubid{SUFFIX}", files


def committed_files():
    return {path.name: path.read_text(encoding="utf-8") for path in SEED.iterdir()}


def main():
    cc = os.environ.get("GUBID_CC") or ("gcc" if os.name == "nt" else "cc")
    ar = os.environ.get("GUBID_AR") or "ar"
    with tempfile.TemporaryDirectory() as temp:
        program = compile_seed(temp, cc=cc)
        previous = committed_files()
        for stage in range(1, 4):
            program, files = self_build(program, Path(temp, str(stage)), cc=cc, ar=ar)
            if files == previous:
                break
            previous = files
        else:
            raise SystemExit("gubid does not reproduce its own C after three stages")
    if stage == 1:
        print("bootstrap/ is up to date")
        return
    shutil.rmtree(SEED)
    SEED.mkdir()
    for name, text in files.items():
        (SEED / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {SEED} (fixed point at stage {stage})")


if __name__ == "__main__":
    main()
