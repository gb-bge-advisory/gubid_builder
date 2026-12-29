from contextlib import closing, redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from gubid.audit import intention_gaps
from gubid.compiler import compile_c
from gubid.database import initialize
from gubid.example import create_example
from gubid.helper import apply_batch
from gubid.interchange import export_json, import_json
from gubid.spec import RESERVED_NODE_ID_MAX, NodeKind
from gubid.stdlib import catalog
from scripts.export_library import library_document
from scripts.generate_page_io import print_document
from scripts.generate_record_store import build as generate_record_store


ROOT = Path(__file__).resolve().parents[1]
CC, AR = shutil.which("cc"), shutil.which("ar")


def run(*arguments):
    # A separate process: loaded database libraries are shared by name within one.
    result = subprocess.run([sys.executable, "-m", "gubid", *map(str, arguments)],
                            text=True, capture_output=True)
    return result.returncode, result.stdout, result.stderr


@unittest.skipUnless(CC and AR, "C toolchain required")
class StoreTests(unittest.TestCase):
    def test_new_program_is_written_in_the_database_and_exports_to_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, reference, exported = root / "program", root / "reference.sqlite", root / "exported.sqlite"
            code, _, errors = run("store-init", store)
            self.assertEqual(code, 0, errors)
            initialize(reference)
            batch = root / "batch.json"
            document = {"format": "gubid-graph-batch", "version": 1, "operations": [
                {"op": "node", "as": "f", "kind": int(NodeKind.FUNCTION_DEFINITION)}]}
            batch.write_text(json.dumps(document), encoding="utf-8")
            code, output, errors = run("graph-apply", store, batch)
            self.assertEqual(code, 0, errors)
            function = json.loads(output)["aliases"]["f"]
            apply_batch(reference, document)

            imported = next(item for item in catalog()["libraries"] if item["library_id"] == 2)
            for command in (("library-id", 500), ("library-export", function, 1),
                            ("intention-set", function, "Return seven."),
                            ("library-bind", function + 1, 2, imported["functions"][0]["external_id"],
                             "--standard")):
                name, *values = command
                expected = run(name, reference, *values)
                self.assertEqual(expected[0], 0, expected[2])
                self.assertEqual(run(name, store, *values), expected, name)
            # A failing write leaves the database unchanged.
            stored = (store / "code.gubid").read_bytes()
            self.assertEqual(run("library-export", store, function + 999, 2)[0], 2)
            self.assertEqual((store / "code.gubid").read_bytes(), stored)

            self.assertEqual(run("store-check", store)[0], 0)
            code, _, errors = run("store-export", store, exported)
            self.assertEqual(code, 0, errors)
            self.assertEqual(export_json(exported), export_json(reference))
            self.assertEqual(run("store-export", store, exported)[0], 2)
            self.assertEqual(export_json(exported), export_json(reference))

    def test_commands_on_database_directory_match_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, store = root / "source.sqlite", root / "program"
            create_example(source)
            self.assertEqual(run("store-create", source, store)[0], 0)
            self.assertEqual(run("compile-c", store)[:2], (0, compile_c(source)))

            with closing(sqlite3.connect(source)) as connection:
                constant = connection.execute("SELECT node_id FROM integer_constants WHERE value = 20").fetchone()[0]
            batch = root / "batch.json"
            batch.write_text(json.dumps({
                "format": "gubid-graph-batch", "version": 1, "profile": "executable",
                "operations": [{"op": "constant", "node": constant, "value": 100}]}), encoding="utf-8")

            self.assertEqual(run("graph-apply", "--preview", store, batch)[0], 0)
            self.assertEqual(run("export", store)[:2], (0, export_json(source)))

            code, output, errors = run("graph-apply", store, batch)
            self.assertEqual(code, 0, errors)
            self.assertEqual(json.loads(output), apply_batch(source, json.loads(batch.read_text())))
            self.assertEqual(run("export", store)[:2], (0, export_json(source)))
            self.assertEqual(run("compile-c", store)[:2], (0, compile_c(source)))

            # The change was committed without whole-graph validation; a full check still passes.
            code, output, errors = run("store-check", store)
            self.assertEqual(code, 0, errors)
            self.assertGreater(json.loads(output)["keys"], 0)

            # A rejected batch and a command that writes SQLite leave the database unchanged.
            stored = (store / "code.gubid").read_bytes()
            batch.write_text(json.dumps({
                "format": "gubid-graph-batch", "version": 1,
                "operations": [{"op": "constant", "node": 999999999, "value": 1}]}), encoding="utf-8")
            self.assertEqual(run("graph-apply", store, batch)[0], 2)
            code, _, errors = run("migrate", store)
            self.assertEqual(code, 2)
            self.assertIn("store-export", errors)
            self.assertEqual((store / "code.gubid").read_bytes(), stored)

            self.assertEqual(run("store-create", source, store)[0], 2)
            self.assertEqual((store / "code.gubid").read_bytes(), stored)

    def test_killed_batches_and_recoveries_leave_old_or_new_state(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/qualify_store.py"), "--rounds", "8"],
            cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["rounds"], 8)

    def test_removed_records_return_their_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, store = root / "source.sqlite", root / "program"
            create_example(source)
            self.assertEqual(run("store-create", source, store)[0], 0)

            def apply(*operations):
                path = root / "batch.json"
                path.write_text(json.dumps({"format": "gubid-graph-batch", "version": 1,
                                            "operations": list(operations)}), encoding="utf-8")
                code, _, errors = run("graph-apply", store, path)
                self.assertEqual(code, 0, errors)

            free = []
            for cycle in range(3):
                # New IDs and new chunk keys each time, as real authoring does.
                nodes = [RESERVED_NODE_ID_MAX + 1000 * (cycle + 1) + index for index in range(150)]
                apply(*({"op": "node", "id": node, "kind": int(NodeKind.TEXT_CONSTANT), "value": "x" * 3000}
                        for node in nodes))
                apply(*({"op": "remove_node", "node": node} for node in nodes))
                code, output, errors = run("store-check", store)
                self.assertEqual(code, 0, errors)
                checked = json.loads(output)
                free.append((checked["pages"], checked["free_pages"]))
            self.assertEqual(free[1], free[2])

    def test_one_process_can_use_several_databases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite"
            create_example(source)
            script = """
import sys
from gubid.store import Store
for name in ("first", "second"):
    Store.create(sys.argv[1], name := sys.argv[2] + "/" + name)
    assert Store(name).check()["keys"] > 0
"""
            subprocess.run([sys.executable, "-c", script, str(source), str(root)],
                           cwd=ROOT, check=True, capture_output=True, text=True)

    def test_records_of_every_size_are_replaced_and_removed(self):
        # A separate process, so that Windows can delete the loaded libraries afterwards.
        script = """
import sys
from gubid.store import Store
Store.initialize(sys.argv[1])
store = Store(sys.argv[1])
with store._locked():
    state = store._state()
    with store._session(state) as session:
        base = session.check()
        free = session.free_pages()
    model = {}
    # Inline and chunked sizes, growing, shrinking, emptying and removing.
    for step, sizes in enumerate((
            (0, 1, 1023, 1024, 1025, 5000), (5000, 1025, 0, 3000, 1, 1023),
            (1024, 9000, 2048, 0, 2049, 7), (None, None, 1, 4096, None, None))):
        with store._session(state) as session:
            for index, size in enumerate(sizes):
                key = 100 + index
                if size is None:
                    session.delete(2, key)
                    model.pop(key, None)
                else:
                    model[key] = bytes([step * 16 + index]) * size
                    session.put(2, key, model[key])
            store._commit(session, state)
        with store._session(state) as session:
            assert {key: data for table, key, data in session.records() if table == 2} == model, step
    with store._session(state) as session:
        for key in (102, 103, 999):
            session.delete(2, key)
        store._commit(session, state)
    with store._session(state) as session:
        assert session.check() == base
        assert session.free_pages() == free, (session.free_pages(), free)
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-c", script, str(Path(directory) / "program")],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_graph_check_reports_broken_references_and_cycles(self):
        # A separate process, so that Windows can delete the loaded libraries afterwards.
        script = """
import sys
from gubid.migration import encode_catalog_row
from gubid.store import Store

Store.initialize(sys.argv[1])
store = Store(sys.argv[1])

def put(session, table, **row):
    physical, key, data = encode_catalog_row(table, row, table_count=10)
    session.put(physical, key, data)

def node(session, identifier, intention="Node."):
    put(session, "raw_nodes", id=identifier, kind=1, intention=intention, activated=1)

def edge(session, identifier, source, target, kind=1):
    put(session, "edges", id=identifier, source_id=source, target_id=target, kind=kind, position=0)

def expect(change, message):
    with store._locked():
        state = store._state()
        with store._session(state) as session:
            change(session)
            store._commit(session, state)
    try:
        store.check()
    except ValueError as error:
        assert str(error) == message, (str(error), message)
    else:
        assert not message, "expected " + message

def chain(session):
    # Enough nodes and edges to span several leaves; one intention is chunked.
    for identifier in range(1, 301):
        node(session, identifier, "x" * (5000 if identifier == 150 else 40))
    edge(session, -1, 0, 1)
    for identifier in range(1, 300):
        edge(session, identifier, identifier, identifier + 1)
    edge(session, 0, 300, 1, kind=2)

expect(chain, "")
expect(lambda s: edge(s, 500, 300, 200),
       "Containment cycle: node 200 is on or below a cycle")
expect(lambda s: s.delete(3, 500), "")
expect(lambda s: edge(s, -7, 999, 2), "Edge -7 has a missing source")
expect(lambda s: (s.delete(8, 7), edge(s, -(2 ** 63), 2, 999)),
       "Edge -9223372036854775808 has a missing target")
expect(lambda s: (s.delete(9, 1), put(s, "text_constants", node_id=999, value="t")),
       "A text constant record references missing node 999")
expect(lambda s: (s.delete(5, 999), put(s, "metadata", singleton=1, entry_function_id=999,
                                        language_version=7, library_id=None)),
       "Entry function 999 does not exist")
expect(lambda s: s.delete(1, 1), "Missing metadata row")
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-c", script, str(Path(directory) / "program")],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_database_larger_than_one_page_of_every_structure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, store = root / "source.sqlite", root / "program"
            create_example(source)

            def batch(*operations):
                return {"format": "gubid-graph-batch", "version": 1, "operations": list(operations)}

            def text(node, value):
                return {"op": "node", "id": RESERVED_NODE_ID_MAX + node,
                        "kind": int(NodeKind.TEXT_CONSTANT), "value": value}

            # One record spans several chunk values before and after creation.
            apply_batch(source, batch(text(500000, "a" * 5000)))
            self.assertEqual(run("store-create", source, store)[0], 0)
            initial = (store / "code.gubid").stat().st_size

            def apply(document):
                path = root / "batch.json"
                path.write_text(json.dumps(document), encoding="utf-8")
                code, _, errors = run("graph-apply", store, path)
                self.assertEqual(code, 0, errors)
                apply_batch(source, document)
                # Export from the native file, not from the staged SQLite copy.
                shutil.rmtree(store / "snapshot")
                self.assertEqual(run("export", store)[:2], (0, export_json(source)))

            # More nodes than the former two-level catalog could hold.
            apply(batch(*(text(600000 + index, f"{index} " * 20) for index in range(6000))))
            self.assertGreater((store / "code.gubid").stat().st_size, initial)
            for value in ("b" * 9000, "c" * 2000, "short", "d" * 3000):
                apply(batch({"op": "constant", "node": RESERVED_NODE_ID_MAX + 500000, "value": value}))
            code, _, errors = run("store-check", store)
            self.assertEqual(code, 0, errors)

    def test_database_spanning_several_allocation_bitmaps(self):
        # Real segments cover 128 MB, so this process uses 64-page segments.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, store = root / "source.sqlite", root / "program"
            create_example(source)

            def document(start, count):
                return {"format": "gubid-graph-batch", "version": 1, "operations": [
                    {"op": "node", "id": RESERVED_NODE_ID_MAX + start + index,
                     "kind": int(NodeKind.TEXT_CONSTANT), "value": "x" * 900} for index in range(count)]}

            apply_batch(source, document(1000, 200))
            script = (
                "import json, sys\n"
                "from gubid import store\n"
                "store._SEGMENT = 64\n"
                "created = store.Store(sys.argv[2])\n"
                "store.Store.create(sys.argv[1], sys.argv[2])\n"
                "before = created.check()['pages']\n"
                "for batch in json.load(sys.stdin):\n"
                "    created.apply(batch)\n"
                "print(before, created.check()['pages'])\n"
                "with created.snapshot() as snapshot:\n"
                "    from gubid.interchange import export_json\n"
                "    sys.stdout.write(export_json(snapshot))\n")
            batches = [document(2000, 1), document(3000, 300), document(4000, 40)]
            result = subprocess.run(
                [sys.executable, "-c", script, str(source), str(store)], input=json.dumps(batches),
                text=True, capture_output=True, cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            sizes, _, exported = result.stdout.partition("\n")
            before, after = map(int, sizes.split())
            self.assertGreater(before, 14 + 2 * 64)
            self.assertGreater(after, before + 2 * 64)
            for batch in batches:
                apply_batch(source, batch)
            self.assertEqual(exported, export_json(source))


class AuthoredLibraryTests(unittest.TestCase):
    def test_record_store_library_is_generated_and_understandable(self):
        source = ROOT / "gubid/data/stdlib/record-store.json"
        self.assertEqual(json.loads(source.read_text(encoding="utf-8")), generate_record_store())
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "library.sqlite"
            import_json(database, source.read_text(encoding="utf-8"))
            self.assertEqual(intention_gaps(database)["total"], 0)

    def test_authored_library_source_is_its_database_export(self):
        source = ROOT / "gubid/data/stdlib/utf8.json"
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "library.sqlite"
            import_json(database, source.read_text(encoding="utf-8"))
            output = io.StringIO()
            with redirect_stdout(output):
                print_document(library_document(database))
        self.assertEqual(output.getvalue(), source.read_text(encoding="utf-8"))

    def test_intention_gaps_report_what_an_ai_cannot_understand(self):
        source = ROOT / "gubid/data/stdlib/deep-tree.json"
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "library.sqlite"
            import_json(database, source.read_text(encoding="utf-8"))
            self.assertEqual(intention_gaps(database)["total"], 0)

            def change(*operations):
                apply_batch(database, {"format": "gubid-graph-batch", "version": 1, "profile": "library",
                                       "operations": list(operations)})

            # 6:11 length(handle), and two other imports.
            change({"op": "signature_intentions", "function": 1000000, "parameters": [""], "result": ""},
                   {"op": "intention", "node": 1000000, "value": "call library 6 operation 11"},
                   {"op": "intention", "node": 1000006, "value": "Same."},
                   {"op": "intention", "node": 1000013, "value": "same."})
            found = intention_gaps(database)
            self.assertEqual(
                [(gap["kind"], gap["problem"], gap.get("function", {}).get("id"), gap.get("position"))
                 for gap in found["gaps"]],
                [("EXTERNAL_FUNCTION", "opaque", None, None),
                 ("RETURN_DEFINITION", "missing", 1000000, 0),
                 ("ARGUMENT_DEFINITION", "missing", 1000000, 0),
                 ("EXTERNAL_FUNCTION", "duplicate", None, None),
                 ("EXTERNAL_FUNCTION", "duplicate", None, None)])
            first = intention_gaps(database, max_results=4)
            self.assertEqual(first["total"], 5)
            self.assertEqual(intention_gaps(database, lower=first["next_lower"])["gaps"], found["gaps"][4:])

            before = export_json(database)
            with self.assertRaisesRegex(ValueError, "1 parameters"):
                change({"op": "signature_intentions", "function": 1000000, "parameters": ["a", "b"]})
            self.assertEqual(export_json(database), before)


if __name__ == "__main__":
    unittest.main()
