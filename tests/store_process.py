"""Create database directories without loading the storage libraries here.

A test worker never unloads them, so later library tests would bind to them by
name, and Windows could not delete the directory holding them.
"""

from pathlib import Path
import json
import subprocess
import sys

_SERVER = """
import json, sys
from gubid.store import Store
for line in sys.stdin:
    Store.create(*json.loads(line))
    print(flush=True)
"""


class StoreCreator:
    """One process that loads the storage libraries once for many databases.

    Use it as a context inside the temporary directory: it holds the libraries in
    that directory until it exits.
    """

    def __init__(self):
        self.process = subprocess.Popen(
            [sys.executable, "-c", _SERVER], cwd=Path(__file__).resolve().parents[1],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.close()

    def create(self, database, directory):
        print(json.dumps([str(database), str(directory)]), file=self.process.stdin, flush=True)
        if self.process.stdout.readline() != "\n":
            raise AssertionError("Cannot create the database directory; see the error above")

    def close(self):
        self.process.stdin.close()
        self.process.wait()
        self.process.stdout.close()
