"""Create the database directory one evaluation agent works on.

Run: PYTHONPATH=. python3 evaluation/prepare.py DIRECTORY [--solved]

The directory must not exist. The agent's program is DIRECTORY/program.
"""

import json
from pathlib import Path
import sys
import tempfile

from evaluation.generate_inventory import build
from gubid.interchange import import_json
from gubid.store import Store


def prepare(directory, solved=False):
    directory = Path(directory)
    directory.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as work:
        legacy = Path(work) / "inventory.sqlite"
        import_json(str(legacy), json.dumps(build(solved)))
        Store.create(legacy, directory / "program")


if __name__ == "__main__":
    prepare(sys.argv[1], "--solved" in sys.argv[2:])
