"""Reuse C compiler outputs for identical inputs.

The cache is used only when GUBID_BUILD_CACHE names a directory. Point it at a
trusted directory: a stored object or shared library is used as it is.
"""

from functools import lru_cache
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


@lru_cache(maxsize=16)
def _compiler_identity(path, size, modified):
    result = subprocess.run([path, "--version"], capture_output=True, text=True, check=False)
    return f"{path}\0{size}\0{modified}\0{result.stdout}" if not result.returncode else None


def _key(command, inputs, output, env):
    compiler = shutil.which(command[0], path=(env or os.environ).get("PATH"))
    if compiler is None:
        return None
    status = os.stat(compiler)
    identity = _compiler_identity(compiler, status.st_size, status.st_mtime_ns)
    if identity is None:
        return None
    names = {str(output): "<output>", **{str(path): f"<input{index}>" for index, path in enumerate(inputs)}}
    digest = hashlib.sha256()
    parts = [identity, *(names.get(str(argument), str(argument)) for argument in command[1:])]
    # A PE shared library records its own file name, which programs then import.
    if "-shared" in command or "-dynamiclib" in command:
        parts.append(Path(output).name)
    for part in parts:
        digest.update(part.encode("utf-8", "surrogateescape") + b"\0")
    for path in inputs:
        content = Path(path).read_bytes()
        digest.update(f"{len(content)}\0".encode() + content)
    return digest.hexdigest()


def compile_cached(command, inputs, output, env=None):
    """Run a compile command, or copy its earlier output for the same inputs.

    inputs are the source files named in the command and output is the file it
    writes. Headers are assumed to belong to the compiler or system toolchain.
    """
    run = lambda: subprocess.run(command, capture_output=True, text=True, check=False, env=env)
    directory = os.environ.get("GUBID_BUILD_CACHE")
    if not directory:
        return run()
    try:
        key = _key(command, inputs, output, env)
    except OSError:
        key = None
    if key is None:
        return run()
    cached = Path(directory) / key[:32]
    try:
        shutil.copy(cached, output)
        os.utime(cached)
    except OSError:
        pass
    else:
        return subprocess.CompletedProcess(command, 0, "", "")
    result = run()
    if not result.returncode:
        temporary = None
        try:
            cached.parent.mkdir(parents=True, exist_ok=True)
            handle, temporary = tempfile.mkstemp(prefix=".new-", dir=cached.parent)
            os.close(handle)
            shutil.copy(output, temporary)
            os.replace(temporary, cached)
        except OSError:
            # A cache that cannot be written only costs a later recompilation.
            if temporary is not None:
                Path(temporary).unlink(missing_ok=True)
    return result
