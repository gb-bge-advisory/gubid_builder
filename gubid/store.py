"""A GUBID database directory the helper and compiler can use directly.

The native catalog is the stored program. Read commands run on a SQLite snapshot
of it, cached by content hash. A graph batch is one native transaction. SQLite
remains the reference implementation. POSIX only, like native publication.

Opening trusts committed pages, and a commit relies on the graph rules checked
on the staged snapshot; `native-validate` still checks the whole stored graph.
"""

from contextlib import closing, contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3

from .migration import CatalogSnapshot
from .native_build import build_native_catalog_libraries
from .native_catalog import (NativeCatalogRuntime, RecoveredNativeCatalog, _require_posix_publication,
                             apply_native_graph_batch_with_growth, export_native_catalog_sqlite,
                             migrate_snapshot_to_native, plan_native_graph_growth, plan_native_migration)

STATE = "gubid-store.json"
DATABASE = "code.gubid"
_WRITE_SET_PAGES = 4096
_GROWTH_PAGES = (64, 256, 1024)
_FIRST_TRANSACTION = 100
# These take no part in building the database libraries.
_NOT_BUILD_INPUTS = ("__main__.py", "audit.py", "helper.py", "store.py")


def is_store(path):
    return os.path.isfile(os.path.join(path, STATE))


def _digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _runtime_key(cc):
    package = Path(__file__).resolve().parent
    digest = hashlib.sha256(f"{cc}\0{shutil.which(cc)}\0".encode())
    for path in sorted(package.rglob("*")):
        if path.suffix in (".py", ".c", ".h", ".json") and path.name not in _NOT_BUILD_INPUTS and path.is_file():
            digest.update(path.relative_to(package).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:16]


class Store:
    def __init__(self, directory, *, cc="cc", ar="ar"):
        self.directory = Path(directory).resolve()
        self.database = self.directory / DATABASE
        self.cc, self.ar = cc, ar
        self._runtime = None

    @classmethod
    def create(cls, source, directory, *, cc="cc", ar="ar"):
        """Migrate a SQLite code database into a new GUBID database directory."""
        _require_posix_publication()
        store = cls(directory, cc=cc, ar=ar)
        store.directory.mkdir()
        try:
            identity = secrets.randbelow(2**62) + 1
            with closing(sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)) as connection:
                has_bytes = connection.execute("SELECT 1 FROM bytes_constants LIMIT 1").fetchone()
            table_count = 10 if has_bytes else 9
            with CatalogSnapshot(source, table_count=table_count) as snapshot:
                options = plan_native_migration(
                    snapshot, directory_path=str(store.directory), destination_name=DATABASE,
                    identity=identity, first_transaction=1)["options"]
                records = migrate_snapshot_to_native(store.runtime(), snapshot, **options)
            store._save({"format": "gubid-store", "version": 1, "identity": identity,
                         "table_count": table_count, "journals": ["none.journal"],
                         "transaction": _FIRST_TRANSACTION})
        except BaseException:
            shutil.rmtree(store.directory, ignore_errors=True)
            raise
        return records

    def runtime(self):
        """Load the database libraries, building them once per toolchain version."""
        if self._runtime is None:
            root = self.directory / "runtime" / _runtime_key(self.cc)
            manifest = root / "libraries.json"
            if not manifest.is_file():
                shutil.rmtree(root.parent, ignore_errors=True)
                artifacts = build_native_catalog_libraries(root, "store", cc=self.cc, ar=self.ar)
                manifest.write_text(json.dumps(
                    {str(library): path.resolve().relative_to(root).as_posix()
                     for library, path in artifacts.items()}), encoding="utf-8")
            paths = json.loads(manifest.read_text(encoding="utf-8"))
            self._runtime = NativeCatalogRuntime(
                {int(library): ctypes.CDLL(str(root / path)) for library, path in paths.items()})
        return self._runtime

    @contextmanager
    def _locked(self):
        _require_posix_publication()
        import fcntl

        with open(self.directory / "lock", "a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def _state(self):
        state = json.loads((self.directory / STATE).read_text(encoding="utf-8"))
        if state.get("format") != "gubid-store" or state.get("version") != 1:
            raise ValueError("Unsupported GUBID database directory")
        return state

    def _save(self, state):
        temporary = self.directory / f"{STATE}.tmp"
        with open(temporary, "w", encoding="utf-8") as output:
            json.dump(state, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, self.directory / STATE)

    def _recovery_journal(self, state):
        return next((name for name in state["journals"] if os.path.lexists(self.directory / name)),
                    state["journals"][0])

    def _interrupted(self, state):
        return any(os.path.lexists(self.directory / name) for name in state["journals"])

    @contextmanager
    def snapshot(self):
        """Yield the path of a read-only SQLite copy of the current database."""
        with self._locked():
            state = self._state()
            cache = self.directory / "snapshot"
            path = cache / f"{_digest(self.database)}.sqlite"
            if self._interrupted(state) or not path.is_file():
                runtime = self.runtime()
                shutil.rmtree(cache, ignore_errors=True)
                cache.mkdir()
                partial = cache / "partial.sqlite"
                with RecoveredNativeCatalog(
                        runtime, str(self.database), 1, state["identity"],
                        directory_path=str(self.directory), database_name=DATABASE,
                        journal_name=self._recovery_journal(state)) as recovered:
                    export_native_catalog_sqlite(runtime, recovered.cache, _WRITE_SET_PAGES, str(partial),
                                                 table_count=state["table_count"], trusted=True)
                path = cache / f"{_digest(self.database)}.sqlite"
                os.replace(partial, path)
            yield str(path)

    def apply(self, document, *, max_operations=None):
        """Commit one graph batch and return the helper's result."""
        with self._locked():
            state = self._state()
            first = state["transaction"]
            recovery = self._recovery_journal(state)
            attempts = plan_native_graph_growth(
                directory_path=str(self.directory), database_name=DATABASE, recovery_journal_name=recovery,
                temporary_name=f"tx-{first}.tmp", journal_name=f"tx-{first}.journal",
                first_transaction=first, growth_pages=_GROWTH_PAGES)
            runtime = self.runtime()
            names = [step["journal_name"] for attempt in attempts
                     for step in (attempt, attempt["growth"]) if step is not None]
            # An interrupted commit must stay recoverable, so keep its journal listed until replaced.
            self._save({**state, "journals": [recovery, *names],
                        "transaction": first + 2 * len(attempts)})
            result = apply_native_graph_batch_with_growth(
                runtime, document, directory_path=str(self.directory), database_name=DATABASE,
                recovery_journal_name=recovery, identity=state["identity"], attempts=attempts,
                capacity=_WRITE_SET_PAGES, max_operations=max_operations, table_count=state["table_count"],
                trusted=True)
            self._save({**state, "journals": [result["journal_name"]],
                        "transaction": first + 2 * len(attempts)})
            return result["graph"]
